"""Run the entry coordinator against archived r5 identity/receipts and simulated stops."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import prepare
from logger import make_logger

RUN = prepare.DEFAULT_RUN

def archived(name):
    return json.loads((RUN/name).read_text(encoding='utf-8-sig'))


class EntryCoordinator(TestCase):
    def test_window_expiry_reconciles_both_owned_breakpoints(self):
        pins = prepare.Pins(**archived('runtime.json'))
        record = archived('ownership.json')
        plan = make_logger(pins.module_base, record['owner'])
        cpu = '6: kd> '
        fake_row = f'18 e {plan.address:016x} 0001 (0001) qcdxkm8250+0x10920 "{plan.body}"'
        wire = Mock()
        wire.pending = False
        wire.command.side_effect = [SimpleNamespace(output=txt) for txt in (
            '', '', cpu+fake_row, cpu+fake_row, '', cpu)]
        wire.go.return_value = 'cursor-before-g'
        log = (RUN/'kd-before-return.log').read_bytes()
        start = int(archived('hfi-go.json')['LogPos'].split(':')[1])
        end = log.index(b'>>> !hfi_bridge.hfi inspect',start)
        wire.adopt_stop.return_value = log[start:end].decode()
        adapter = Mock()
        adapter.pins, adapter.pending = pins, False
        adapter._module_incarnation = record['identity']['module_incarnation']
        adapter.now.side_effect = [0., 15., 60., 74.]
        adapter._probe.side_effect = [
            {'Status':{'EffectiveState':'running'}},
            {'Status':{'EffectiveState':'break'}, 'LogPos':'simulated-stop'}]
        controller = Mock()
        controller.install.return_value = SimpleNamespace(status='INSTALLED')
        controller.cleanup.return_value = SimpleNamespace(status='CLEARED')
        with TemporaryDirectory() as tmp:
            adapter.journal = Path(tmp)
            saved, = (RUN/'control').glob('*-break-confirmed.json')
            adapter.request_break.side_effect = lambda timeout: (adapter.journal/saved.name).write_bytes(saved.read_bytes())
            out = Path(tmp)/'r6'
            def install():
                (out/'ownership.json').write_text(json.dumps(record))
                return SimpleNamespace(status='INSTALLED')
            controller.install.side_effect = install
            with (patch.object(prepare, 'RealKdAdapter', return_value=adapter),
                  patch.object(prepare, 'RealBreakpointLifecycle', return_value=controller),
                  patch('wire.Wire', return_value=wire)):
                got = prepare.run_at_entry(pins, out)
        self.assertEqual((got['status'], got['cleanup17'], got['cleanup18']),
                         ('OBSERVATION_WINDOW_ENDED','CLEARED','CLEARED'))
        self.assertEqual([c.args[0] for c in wire.command.call_args_list],
                         ['bl', plan.install(''), 'bl','bl','bc 18','bl'])
        adapter.request_break.assert_called_once()
        controller.cleanup.assert_called_once()

    def test_marker_identity_from_go_interval(self):
        pins = archived('runtime.json')
        plan = make_logger(pins['module_base'], archived('ownership.json')['owner'])
        raw = (RUN/'kd-before-return.log').read_text(encoding='utf-8')
        self.assertEqual(prepare.event_kind(raw,plan), ('foreign',''))
        self.assertEqual(prepare.event_kind('4: kd> '+plan.marker,plan), ('logger',plan.marker))
        self.assertEqual(prepare.event_kind(plan.marker+'\n'+plan.marker,plan), ('foreign',''))
        self.assertEqual(prepare.event_kind('>>> .echo '+plan.marker,plan), ('foreign',''))

    def test_logger_path_persists_observations_and_both_cleanups(self):
        from test_trace import OWNER
        from test_trace_transport import WireFixture
        pins = prepare.Pins(**archived('runtime.json'))
        plan = make_logger(pins.module_base, OWNER)
        path = WireFixture()
        path.pending = False
        # The class factory returns the concrete fixture, so changing stop and
        # cursor are observed by TraceIO in exactly the same way as on Wire.
        dispatch = path.command
        active = False
        def command(cmd, timeout):
            nonlocal active
            if cmd == 'bl':
                row = f'18 e {plan.address:016x} 0001 (0001) qcdxkm8250+0x10920 "{plan.body}"' if active else ''
                return SimpleNamespace(output=row)
            if cmd == plan.install('') or cmd == 'bc 18':
                active = cmd.startswith('bp18')
                return SimpleNamespace(output='')
            return dispatch(cmd, timeout)
        path.command = command
        path.go = lambda timeout: 'go'
        path.adopt_stop = lambda probe, start: '>>> g\n4: kd> ' + plan.marker
        adapter, controller = Mock(), Mock()
        adapter.pins, adapter.pending = pins, False
        adapter._module_incarnation = 'epoch'
        adapter.now.return_value = 0.
        adapter._probe.return_value = {'Status':{'EffectiveState':'break'}, 'LogPos':path.cursor}
        for hit in (False, True):
            with self.subTest(hit=hit), TemporaryDirectory() as tmp:
                path.__init__()
                path.hit = hit
                out = Path(tmp)/'r6'
                def install():
                    (out/'ownership.json').write_text(json.dumps({'owner':OWNER}))
                    return SimpleNamespace(status='INSTALLED')
                controller.install.side_effect = install
                clean = 'CONSUMED' if hit else 'CLEARED'
                controller.cleanup.return_value = SimpleNamespace(status=clean)
                with (patch.object(prepare, 'RealKdAdapter', return_value=adapter),
                      patch.object(prepare, 'RealBreakpointLifecycle', return_value=controller),
                      patch('wire.Wire', return_value=path)):
                    result = prepare.run_at_entry(pins, out)
                self.assertEqual(result['status'], 'ID17_HIT' if hit else 'STEP_AT_RETURN', result)
                self.assertEqual([row['cpu'] for row in result['observations']], [6,6,6])
                self.assertEqual((result['cleanup17'], result['cleanup18']), (clean,'CLEARED'))
                self.assertFalse(active)
