"""Supervisor tests use objects only; no KD, subprocess or target files."""
from dataclasses import dataclass
import unittest
from deadline import run_control, WatchState


@dataclass
class Result:
    status: str
    reason: str = 'simulated'


class Fixture:
    def __init__(self):
        self.t = 0.; self.events = []; self.state = WatchState(False, False, True, True)
        self.clock = self; self.store = self; self.install_result = 'INSTALLED'
        self.cleanup_result = 'CLEARED'; self.poll_cost = 0.; self.cleanup_cost = 0.
        self.break_cost = 0.; self.change_clock = False; self.break_works = True
        self.has_record = True; self.config = None
    def configure_deadline(self, **kwargs):
        self.config = kwargs
    def begin_cleanup(self, timeout):
        self.events.append(('cleanup-budget', timeout))
    def end_cleanup(self):
        self.events.append('cleanup-budget-end')
    def read(self):
        if self is self.store:
            if not self.has_record: raise FileNotFoundError('no intent')
            # Both interfaces use read(); clock is a separate shim below.
            return dict(start=0., deadline=90., clock_source='test')
    def install(self):
        self.events.append('install'); return Result(self.install_result)
    def cleanup(self):
        self.events.append('cleanup'); self.t += self.cleanup_cost
        return Result(self.cleanup_result)
    def poll_state(self):
        self.events.append('poll'); self.t += self.poll_cost; return self.state
    def request_break(self, timeout):
        self.events.append(('break', timeout)); self.t += self.break_cost
        if self.break_works: self.state = WatchState(True, False, True, True)
    def sleep(self, interval):
        self.events.append(('sleep', interval)); self.t += interval
    def prepare(self):
        fixture = self
        class Clock:
            def read(self):
                return ('other' if fixture.change_clock else 'test', fixture.t)
        self.clock = Clock()
        return self


class DeadlineTests(unittest.TestCase):
    def test_timeout_breaks_early_and_clears_without_resume(self):
        f = Fixture().prepare(); r = run_control(f, f, poll_interval=1, sleep=f.sleep)
        self.assertEqual(r.status, 'TIMEOUT_CLEANED'); self.assertTrue(r.deadline_met)
        self.assertEqual(f.t, 60); self.assertEqual(f.events.count('cleanup'), 1)
        self.assertEqual(f.config, dict(deadline=90., install_cutoff=60.))
        self.assertEqual([e for e in f.events if isinstance(e, tuple) and e[0] == 'break'], [('break', 5.)])
    def test_hit_consumed_stays_stopped_for_capture(self):
        f = Fixture().prepare(); f.state = WatchState(True, False, True, True, True)
        f.cleanup_result = 'CONSUMED'; r = run_control(f, f, sleep=f.sleep)
        self.assertEqual(r.status, 'HIT_CAPTURE_REQUIRED'); self.assertNotIn('break', str(f.events))
    def test_hit_without_consumption_is_not_capture_success(self):
        f = Fixture().prepare(); f.state = WatchState(True, False, True, True, True)
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
    def test_pending_never_sends_cleanup_or_break(self):
        f = Fixture().prepare(); f.state = WatchState(False, True, True, True)
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
        self.assertEqual(f.events.count('install'), 1)
        self.assertNotIn('cleanup', f.events); self.assertNotIn('break', str(f.events))
        self.assertEqual(f.t, 60)
    def test_changed_session_or_module_no_mutation(self):
        for state in (WatchState(False, False, False, True), WatchState(False, False, True, False)):
            f = Fixture().prepare(); f.state = state
            self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
            self.assertNotIn('cleanup', f.events)
    def test_unconfirmed_install_no_second_install_or_mutation(self):
        f = Fixture().prepare(); f.install_result = 'HOLD'; f.has_record = False
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
        self.assertEqual(f.events, ['install'])
    def test_uncertain_install_with_intent_reconciles_owned_hook_once(self):
        f = Fixture().prepare(); f.install_result = 'HOLD'; f.state = WatchState(True, False, True, True)
        r = run_control(f, f, sleep=f.sleep)
        self.assertEqual(r.status, 'UNCERTAIN_INSTALL_CLEANED')
        self.assertEqual(f.events.count('install'), 1); self.assertEqual(f.events.count('cleanup'), 1)
    def test_uncertain_pending_install_never_competes_with_sender(self):
        f = Fixture().prepare(); f.install_result = 'HOLD'; f.state = WatchState(True, True, True, True)
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
        self.assertNotIn('cleanup', f.events)
    def test_unrelated_stop_cleaned_without_continue(self):
        f = Fixture().prepare(); f.state = WatchState(True, False, True, True)
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'EARLY_STOP_CLEANED')
    def test_unconfirmed_break_no_cleanup(self):
        f = Fixture().prepare(); f.break_works = False
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
        self.assertNotIn('cleanup', f.events)
    def test_slow_poll_exhaustion_does_not_claim_deadline(self):
        f = Fixture().prepare(); f.poll_cost = 95
        r = run_control(f, f, sleep=f.sleep)
        self.assertEqual(r.status, 'HOLD'); self.assertFalse(r.deadline_met)
        self.assertNotIn('cleanup', f.events)
    def test_late_cleanup_detected(self):
        f = Fixture().prepare(); f.state = WatchState(True, False, True, True); f.cleanup_cost = 91
        r = run_control(f, f, sleep=f.sleep)
        self.assertEqual(r.status, 'HOLD'); self.assertFalse(r.deadline_met)
    def test_clock_change_holds(self):
        f = Fixture().prepare(); f.change_clock = True
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
        self.assertNotIn('cleanup', f.events)
    def test_bad_budgets_refuse_before_install(self):
        for args in (dict(cleanup_reserve=5), dict(poll_interval=float('nan')), dict(poll_interval=2)):
            f = Fixture().prepare(); self.assertEqual(run_control(f, f, sleep=f.sleep, **args).status, 'HOLD')
            self.assertEqual(f.events, [])
    def test_missing_typed_watch_facts_refused(self):
        f = Fixture().prepare(); f.state = dict(stopped=1, pending=False, same_session=True, same_module=True)
        self.assertEqual(run_control(f, f, sleep=f.sleep).status, 'HOLD')
    def test_install_entry_waits_for_separate_resume_then_clears(self):
        f = Fixture().prepare(); f.state = WatchState(True, False, True, True, at_entry=True)
        r = run_control(f, f, poll_interval=1, sleep=f.sleep)
        self.assertEqual(r.status, 'WAIT_RESUME_TIMEOUT_CLEANED'); self.assertEqual(f.t, 60)
        self.assertNotIn('break', str(f.events))
    def test_preconstruction_time_counts_toward_admission(self):
        f = Fixture().prepare(); f.t = 65
        r = run_control(f, f, started=('test', 0.), sleep=f.sleep)
        self.assertEqual(r.status, 'HOLD'); self.assertEqual(f.events, [])
    def test_transient_coordinator_continue_pending_does_not_end_watch(self):
        f = Fixture().prepare(); f.cleanup_result = 'CONSUMED'; count = [0]
        def poll():
            count[0] += 1; f.events.append('poll')
            if count[0] == 1: return WatchState(True, False, True, True, at_entry=True)
            if count[0] == 2: return WatchState(False, True, False, False)
            if count[0] == 3: return WatchState(False, False, True, True)
            return WatchState(True, False, True, True, hit=True)
        f.poll_state = poll
        r = run_control(f, f, sleep=f.sleep)
        self.assertEqual(r.status, 'HIT_CAPTURE_REQUIRED')
        self.assertEqual(f.events.count('cleanup'), 1); self.assertNotIn('break', str(f.events))


if __name__ == '__main__': unittest.main()
