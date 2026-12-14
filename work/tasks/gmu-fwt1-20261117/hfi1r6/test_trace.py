"""Pure state-machine tests. All runtime events here are synthetic."""
from dataclasses import replace
import unittest
from unittest.mock import Mock

from trace import Observation, Stop, TraceError, trace_logger

BASE = 0xfffff803db3c0000
OWNER = 'a' * 32
TARGET = BASE + 0x2bec5c
BP = dict(id=17, owner=OWNER, size=4, kind='hardware', access='execute',
          address=TARGET, one_shot=True, flags=20, data_access=4,
          engine_type=1, processor_type=43620,
          command_string=f'.echo [HFI-TIMEOUT-STOP:{OWNER}]; r pc')


class ReturnTrace(unittest.TestCase):
    def setUp(self):
        self.s0 = Stop(1, 'session', 'epoch', '0', 'logger', f'[HFI-LOGGER-STOP:{OWNER}]')
        self.s1 = replace(self.s0, event='1', reason='step', marker='')
        self.s2 = replace(self.s1, event='2')
        self.o0 = Observation(self.s0, BASE + 0x10920, TARGET, 0x497, 0x102,
                              4, BASE + 0xaa8, BASE + 0xbb8, 0xa9bf7bfd, (BP,))
        self.o1 = replace(self.o0, stop=self.s1, pc=BASE + 0x10958, opcode=0xd65f03c0, w0=0)
        self.o2 = replace(self.o1, stop=self.s2, pc=TARGET, opcode=0x90fff468, cpu=6)
        self.io = Mock()
        self.io.step.side_effect = [self.s1, self.s2]
        self.io.inspect.side_effect = [self.o0, self.o1, self.o2]

    def trace(self, **kwargs):
        return trace_logger(self.io, module_base=BASE, owner=OWNER, logger_stop=self.s0, **kwargs)

    def test_service_step_at_exact_return(self):
        self.assertEqual(self.trace().status, 'STEP_AT_RETURN')
        self.assertEqual([c.args[0] for c in self.io.step.call_args_list], ['pt','t'])

    def test_event_authenticated_hardware_hit(self):
        marker = f'[HFI-TIMEOUT-STOP:{OWNER}]'
        stop = replace(self.s2, reason='id17', marker=marker)
        hit = replace(self.o2, stop=stop, breakpoints=(), hit_owner=OWNER, consumed_owner=OWNER)
        self.io.step.side_effect = [self.s1, stop]
        self.io.inspect.side_effect = [self.o0, self.o1, hit]
        self.assertEqual(self.trace().status, 'ID17_HIT')

    def test_reused_foreign_or_new_epoch_stops_end_before_inspect(self):
        for stop in (self.s0, replace(self.s1, reason='foreign'), replace(self.s1, epoch='later')):
            self.io.reset_mock()
            self.io.step.side_effect = [stop]
            self.io.inspect.side_effect = [self.o0]
            with self.assertRaises(TraceError):
                self.trace()
            self.assertEqual(self.io.inspect.call_count, 1)

    def test_thread_switch_or_bad_ret_ends_before_second_step(self):
        for obs in (replace(self.o1, thread=BASE + 16), replace(self.o1, opcode=0)):
            self.io.reset_mock()
            self.io.step.side_effect = [self.s1]
            self.io.inspect.side_effect = [self.o0, obs]
            with self.assertRaises(TraceError):
                self.trace()
            self.assertEqual(self.io.step.call_count, 1)

    def test_no_step_on_missing_id17(self):
        self.io.inspect.side_effect = [replace(self.o0, breakpoints=())]
        with self.assertRaises(TraceError):
            self.trace()
        self.io.step.assert_not_called()

    def test_no_step_after_deadline(self):
        with self.assertRaises(TraceError):
            self.trace(budget=1, now=Mock(side_effect=[0., .5, 1.]))
        self.io.step.assert_not_called()
