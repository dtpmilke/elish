"""Exercise the fixed transport with raw KD-style transcripts; no target access."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

from logger import RETURN_RVA
from test_trace import BASE, BP, OWNER
from trace import Stop, TraceError, trace_logger
from trace_transport import CONTEXT_COMMAND, TraceIO


class WireFixture:
    def __init__(self):
        self.cursor = '1:5:100'
        self.probe = self.probe_at('start')
        self.step_index = 0
        self.n = 5
        self.hit = False
        self.inject = ''
        self.stale = False
        self.commands = []
        self.opcodes = (0xa9bf7bfd, 0xd65f03c0, 0x90fff468)

    @staticmethod
    def probe_at(since):
        return {'Status':{'EffectiveState':'break', 'Raw':{'BreakSinceUtc':since}}, 'Pending':False}

    @property
    def pc(self):
        return BASE + (0x10920, 0x10958, RETURN_RVA)[self.step_index]

    def advance(self):
        self.n += 1
        self.cursor = f'1:{self.n}:100'

    def command(self, command, timeout):
        assert timeout > 0
        self.commands.append(command)
        if command == CONTEXT_COMMAND:
            output = (f'6: kd> R6CTX pc={self.pc:x} lr={BASE+RETURN_RVA:x} w0=497 w23=102 '
                      f'thread={BASE+8:x} process={BASE+16:x} op={self.opcodes[self.step_index]:08x}')
        else:
            assert command == ('pt', 't')[self.step_index]
            self.step_index += 1
            if not self.stale:
                self.probe = self.probe_at(f'step{self.step_index}')
            marker = (f'[HFI-TIMEOUT-STOP:{OWNER}]\npc={self.pc:x}\n'
                      if self.hit and self.step_index==2 else '')
            output = (f'6: kd> {self.inject}{marker}qcdxkm8250+0x{self.pc-BASE:x}:\n'
                      f'{self.pc:x} {self.opcodes[self.step_index]:08x} '
                      + ('ret' if self.step_index == 1 else 'adrp x8, target'))
        ack = '__KD_ACK_' + 'b' * 32 + '_END__'
        raw = f'>>> {command}\n>>> .echo {ack}\n{output}\n6: kd> {ack}\n'
        self.advance()
        return SimpleNamespace(raw=raw, output=output, cursor=self.cursor, probe=self.probe)

    def native(self, timeout):
        assert timeout > 0
        self.advance()
        hit = self.hit and self.step_index == 2
        return dict(pc=self.pc,breakpoints=[] if hit else [BP]), OWNER if hit else '', OWNER if hit else ''


class TraceWireTests(unittest.TestCase):
    def setUp(self):
        self.wire = WireFixture()
        self.start = Stop(1, 'session', 'epoch', self.wire.cursor, 'logger', f'[HFI-LOGGER-STOP:{OWNER}]')
        self.io = TraceIO(self.wire, module_base=BASE, owner=OWNER, logger_stop=self.start)

    def run_trace(self):
        return trace_logger(self.io, module_base=BASE, owner=OWNER, logger_stop=self.start)

    def test_registers_and_two_resolved_step_intervals(self):
        trace = self.run_trace()
        self.assertEqual(trace.status, 'STEP_AT_RETURN')
        self.assertEqual([o.cpu for o in trace.observations], [6,6,6])
        self.assertEqual(self.wire.commands,[CONTEXT_COMMAND,'pt',CONTEXT_COMMAND,'t',CONTEXT_COMMAND])

    def test_id17_with_marker_during_final_step(self):
        self.wire.hit = True
        self.assertEqual(self.run_trace().status, 'ID17_HIT')

    def test_unrelated_stop_preempts_return_trace(self):
        self.wire.inject = 'Breakpoint 9 hit\n'
        with self.assertRaisesRegex(TraceError, 'unexpected event'):
            self.run_trace()
        self.assertEqual(self.wire.commands,[CONTEXT_COMMAND,'pt'])

    def test_old_logger_handoff_is_refused_before_dispatch(self):
        self.wire.advance()
        with self.assertRaisesRegex(TraceError, 'latest confirmed'):
            TraceIO(self.wire, module_base=BASE, owner=OWNER, logger_stop=self.start)
        self.assertEqual(self.wire.commands, [])

    def test_stale_ack_or_foreign_intervening_observation(self):
        self.wire.stale = True
        with self.assertRaisesRegex(TraceError, 'fresh stopped'):
            self.run_trace()
        self.wire.advance()
        with self.assertRaisesRegex(TraceError, 'lost its original'):
            self.io.inspect(self.start, 5)
