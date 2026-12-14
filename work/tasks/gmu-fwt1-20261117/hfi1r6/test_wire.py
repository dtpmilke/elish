"""Offline wire checks using r5 records and an in-memory KD sender."""
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from types import SimpleNamespace

from wire import Wire
from host_adapter import RealKdAdapter, cursor, model
from replay import DEFAULT_RUN, read_json


class RecordedAdapter:
    _expected_bp = RealKdAdapter._expected_bp
    _confirmed = RealKdAdapter._confirmed

    def __init__(self, path):
        archive = DEFAULT_RUN
        self.archive = archive
        self.pins = SimpleNamespace(**read_json(archive / 'runtime.json'))
        self.journal = path
        install, = [p for p in (archive/'control').glob('*-confirmed.json')
                    if read_json(p).get('bridge', {}).get('mutation') == 'installed']
        shutil.copyfile(install, self.journal/install.name)
        record = read_json(install)
        self.owner = record['bridge']['owner']
        self._owned_bp = self._expected_bp(self.owner)
        self._module_incarnation = record['bridge']['facts']['module_incarnation']
        self._install_cursor = record['sender']['LogPos']
        self.pos = record['sender']['LogPosEnd']
        self.original = (archive/'kd-before-return.log').read_bytes()
        self.log = self.original[:cursor(self.pos)[1]]
        self.stop = 'entry'
        self.pending = False
        self.sender = SimpleNamespace(_run=self.send)
        self.bad_ack = False
        self.advance = False
        self.ack_running = False

    def now(self):
        return 0.

    _stage_budget = staticmethod(float)

    def _raw_interval(self, start, end):
        a, b = cursor(start), cursor(end)
        assert a[0::2] == b[0::2] and a[1] <= b[1] <= len(self.log)
        return self.log[a[1]:b[1]].decode()

    def _write(self, name, obj):
        with (self.journal/name).open('x') as out:
            json.dump(obj, out)

    def _probe(self, **kwargs):
        return dict(Status=dict(EffectiveState='break', Raw=dict(BreakSinceUtc=self.stop)),
                    Pending=False, LogPos=self.pos)

    def append(self, text):
        self.log += text.encode()
        gen, _, creation = cursor(self.pos)
        self.pos = f'{gen}:{len(self.log)}:{creation}'

    def send(self, args, seconds):
        config = read_json(Path(args[-1]))
        assert config['cursor'] == self.pos and config['break_since'] == self.stop
        cmd = config['command']
        if cmd == 'g':
            result = read_json(self.archive/'hfi-go.json')
            assert result['LogPos'] == self.pos
            self.pos = result['LogPosEnd']
            self.log = self.original[:cursor(self.pos)[1]]
            return result
        start = self.pos
        request = 'a'*32
        ack = f'__KD_ACK_{request}_END__'
        self.append(f'>>> {cmd}\n>>> .echo {ack}\n4: kd> {ack}\n')
        if self.advance:
            self.stop += '+1'
        return dict(State='acknowledged', Consumed=True, ExitCode=0, TargetState='running' if self.ack_running else 'break', Errors=[],
                    BootId=1, RequestId=request, Ack='wrong' if self.bad_ack else ack,
                    LogPos=start, LogPosEnd=self.pos, Output='')


class WireTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = RecordedAdapter(Path(tmp.name))
        self.w = Wire(self.a, self.a.owner)

    def test_recorded_go_break_and_adoption(self):
        start = self.w.go(5.)
        raw = self.a.original
        first = raw.index(b'>>> !hfi_bridge.hfi inspect ', cursor(start)[1])
        self.a.append(raw[len(self.a.log):first].decode())
        self.a.stop = 'manual break'
        text = self.w.adopt_stop(self.a._probe(), start)
        self.assertIn('>>> [break-in result: ok attempts=1]', text)
        self.assertFalse(self.w.running)

    def test_changed_step_and_same_stop_bl(self):
        self.assertEqual(self.w.command('bl', 5.).output, '')
        self.a.advance = True
        result = self.w.command('pt', 5.)
        self.assertEqual(result.probe['Status']['Raw']['BreakSinceUtc'], 'entry+1')

    def test_step_running_at_ack_then_late_bare_prompt(self):
        self.a.ack_running = True
        probe = self.a._probe
        def delayed(**kwargs):
            value = probe()
            if kwargs.get("allow_running") and self.a.stop == "entry":
                value["Status"]["EffectiveState"] = "running"
                self.a.stop = "step"
            return value
        self.a._probe = delayed
        reply = self.w.command("pt", 5.)
        self.assertEqual(reply.probe["Status"]["Raw"]["BreakSinceUtc"], "step")
        self.assertEqual(reply.raw.count(">>> pt"), 1)

    def test_missing_step_event_remains_pending(self):
        with self.assertRaisesRegex(model.Refusal, 'fresh confirmed stop'):
            self.w.command('t', 1.)
        self.assertTrue(self.w.pending)

    def test_foreign_history_refuses_before_dispatch(self):
        self.a.append('>>> g\n')
        with self.assertRaisesRegex(model.Refusal, 'foreign request before'):
            self.w.command('bl', 5.)
        self.assertFalse(self.w.pending)

    def test_native_checks_nonce_and_preserves_software_bp(self):
        self.a.clock_source = "test monotonic"
        self.a._context_from = lambda probe: object()
        def inspect(req):
            cmd = f"!hfi_bridge.hfi inspect req={req.request_id} owner={self.a.owner} version=1"
            ack = "__KD_ACK_" + "a" * 32 + "_END__"
            self.a.append(f">>> {cmd}\n>>> .echo {ack}\n6: kd> {ack}\n")
            self.a._write(req.request_id + "-confirmed.json", dict(sender=dict(Ack=ack),
                bridge=dict(facts=dict(module_incarnation=self.a._module_incarnation,
                                       module_epoch_verified=True, hit_confirmed=False, hit_owner=""))))
            sw = model.Breakpoint(18, "software", "execute", 0, self.w.plan.address, False, "",
                                  0, 0xaa64, 4, 0, self.w.plan.body)
            snapshot = model.Snapshot(self.w.plan.address, 0x90fff468, 1,
                                      (self.a._owned_bp, sw), ())
            model.BreakpointLifecycle._snapshot(snapshot)
            return SimpleNamespace(snapshot=snapshot)
        self.a.exchange = inspect
        snapshot, hit, consumed = self.w.native(5.)
        self.assertEqual(snapshot["breakpoints"][0], asdict(self.a._owned_bp))
        self.assertEqual(snapshot["breakpoints"][1]["command_string"], self.w.plan.body)
        self.assertEqual((hit, consumed), ("", ""))

    def test_bad_ack_remains_pending(self):
        self.a.bad_ack = True
        with self.assertRaisesRegex(model.Refusal, 'ACK'):
            self.w.command('bl', 5.)
        self.assertTrue(self.w.pending)

