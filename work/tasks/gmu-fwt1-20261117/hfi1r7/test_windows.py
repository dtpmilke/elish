"""Exercise r7 scheduling with simulated clocks and the two archived phase outcomes."""
from dataclasses import asdict
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import run_r7
from host_adapter import model
from test_phase import RUNS


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.profile = run_r7.R7Profile()
        self.clock = 21.
        self.adapter = Mock(now=lambda:self.clock, clock_source='test-clock')
        self.plan = Mock(base=0xfffff804059e0000, owner='0'*32)
        self.out = {}
        self.bp = model.Breakpoint(**json.loads((RUNS/'hfi1r6/diagnostic/ownership.json').read_text())['breakpoint'])
        self.adapter._expected_bp.return_value = self.bp
        self.wire = Mock()
        self.wire.native.return_value = ({'breakpoints':[asdict(self.bp)]}, '', '')
        self.wire.go.side_effect = self.go

    def go(self, timeout):
        self.clock += 2.
        return f'cursor-{self.clock}'

    def expire(self, adapter, wire, plan, cursor, cutoff, name):
        self.assertEqual(cutoff-self.clock, 90.)
        self.clock = cutoff+5.
        return SimpleNamespace(reason='foreign'), True

    def simulate(self, cases, end=360.):
        def phase(wire, base, timeout):
            source = json.loads((RUNS/next(cases)/'l0-analysis.json').read_text())
            return {'status':'TIMEOUT_RECORDED' if source['matched'] else 'NO_TIMEOUT',
                    'matched_slots':[r['slot'] for r in source['matched']]}
        with (patch.object(run_r7,'wait_after_go',side_effect=self.expire),
              patch.object(run_r7,'read_phase',side_effect=phase)):
            return self.profile.observe(self.adapter,self.wire,self.plan,end,self.out)

    def test_r6_early_snapshot_extends_then_r5_phase_stops(self):
        self.simulate(iter(['hfi1r6','hfi1r5']))
        a,b = self.out['segments']
        self.assertEqual((a['disposition'], b['phase']['matched_slots']), ('BOTH_POINTS_VERIFIED_CONTINUE',[28]))
        self.assertEqual(self.wire.go.call_count,2)
        self.assertEqual(self.wire.native.call_count,1)
        self.assertLess(self.clock,360.-30.)

    def test_r5_matching_snapshot_finishes_first_segment(self):
        self.simulate(iter(['hfi1r5']))
        self.assertEqual(self.wire.go.call_count,1)
        self.wire.native.assert_not_called()

    def test_early_twice_ends_without_claiming_late_phase(self):
        self.simulate(iter(['hfi1r6','hfi1r6']))
        self.assertEqual(self.out['segments'][1]['disposition'],'WINDOW_EXHAUSTED_WITHOUT_TIMEOUT_RECORD')

    def test_lost_ownership_does_not_resume(self):
        self.wire.native.return_value = ({'breakpoints':[]}, '', '')
        with self.assertRaisesRegex(ValueError,'ID17 unresolved'):
            self.simulate(iter(['hfi1r6']))
        self.assertEqual(self.wire.go.call_count,1)

    def test_hit_at_old_cutoff_transfers_to_trace(self):
        def logger(adapter,wire,plan,cursor,cutoff,name):
            self.clock += 69.
            self.assertLess(self.clock,cutoff)
            return SimpleNamespace(reason='logger'), False
        with patch.object(run_r7,'wait_after_go',side_effect=logger):
            stop, timed = self.profile.observe(self.adapter,self.wire,self.plan,360.,self.out)
        self.assertEqual((stop.reason,timed),('logger',False))
        self.wire.native.assert_not_called()

    def test_insufficient_reserve_denies_go(self):
        with self.assertRaisesRegex(ValueError,'no longer fit'):
            self.simulate(iter([]),end=180.)
        self.wire.go.assert_not_called()

    def test_outer_deadline_and_legacy_limits(self):
        lc = object.__new__(run_r7.R7Lifecycle)
        lc.deadline_seconds = 360.
        lc.transport = SimpleNamespace(deadline=400.)
        self.assertEqual(lc.installation_deadline(65.),400.)
        self.assertEqual(run_r7.RealKdAdapter.max_deadline_seconds,90.)
        self.assertEqual(run_r7.RealBreakpointLifecycle.max_deadline_seconds,90.)

    def test_r7_ownership_can_be_reconciled_only_at_original_deadline(self):
        rec = json.loads((RUNS/'hfi1r6/diagnostic/ownership.json').read_text())
        rec['deadline'] = rec['start'] + 350.
        lc = object.__new__(run_r7.R7Lifecycle)
        lc.identity = model.Identity(**rec['identity'])
        lc.store = Mock()
        lc.store.read.return_value = rec
        lc.transport = SimpleNamespace(deadline=rec['deadline'])
        with self.assertRaisesRegex(ValueError, 'profile or absolute deadline'):
            lc._record()
        rec['installation_blueprint']['observation_profile'] = run_r7.PROFILE
        self.assertEqual(lc._record()[0]['deadline'],rec['deadline'])
        lc.transport.deadline += 1.
        with self.assertRaisesRegex(ValueError, 'profile or absolute deadline'):
            lc._record()
        legacy = object.__new__(run_r7.RealBreakpointLifecycle)
        legacy.identity, legacy.store = lc.identity, lc.store
        with self.assertRaisesRegex(model.Refusal, 'outside bounded interval'):
            legacy._record()
