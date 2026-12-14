"""r6 fixed diagnostic commands over a pinned, exclusive KD wire.

The wire authenticates raw command/ACK boundaries, queue ownership, boot and
module generation. It pins BreakSinceUtc across reads and requires a fresh
stop after each step. TraceIO additionally correlates step disassembly, CPU,
registers, thread, native ownership and the original logger event.
"""
from dataclasses import replace
import re
import time

from logger import RETURN_RVA
from trace import Observation, RET_RVA, TraceError

CONTEXT_COMMAND = (
    r'.printf "R6CTX pc=%p lr=%p w0=%x w23=%x thread=%p process=%p op=%08x\n", '
    r'@pc, @lr, @w0, @w23, @$thread, @$proc, dwo(@pc)'
)
POINTER = r'[a-fA-F0-9]{8}`?[a-fA-F0-9]{8}'
CONTEXT_ROW = re.compile(
    rf'R6CTX pc=({POINTER}) lr=({POINTER}) w0=([0-9a-fA-F]{{1,8}}) '
    rf'w23=([0-9a-fA-F]{{1,8}}) thread=({POINTER}) process=({POINTER}) op=([0-9a-fA-F]{{8}})'
)
PROMPT = re.compile(r'^\s*(\d+):\s*kd>\s*', re.I)
ACK = re.compile(r'__KD_ACK_[a-f0-9]{32}_END__')
INSTRUCTION = re.compile(rf'({POINTER})\s+([0-9a-fA-F]{{8}})\s+(.+)')
SYMBOL = re.compile(r'qcdxkm8250\+0x[0-9a-f]+:', re.I)


def _hex(word):
    return int(word.replace('`', ''), 16)


def _lines(text):
    """Keep only output; preserve engine errors, foreign events and markers."""
    rows = []
    cpus = []
    for line in text.splitlines():
        if line.startswith('>>> '):
            continue
        line = line.strip()
        while (prompt := PROMPT.match(line)):
            cpus.append(int(prompt[1]))
            line = line[prompt.end():]
        if line and not ACK.fullmatch(line):
            rows.append(line)
    return rows, cpus


def _since(probe):
    status = probe['Status']
    value = status['Raw']['BreakSinceUtc']
    if not value or probe['Pending'] or status['EffectiveState'] != 'break':
        raise TraceError('KD is not in a confirmed idle break')
    return value


def _step_event(raw, *, command, module_base, owner):
    rows, _ = _lines(raw)
    marker = f'[HFI-TIMEOUT-STOP:{owner}]'
    hit = rows.count(marker) == 1
    expected_pc = module_base + (RET_RVA if command == 'pt' and not hit else RETURN_RVA)
    if hit:
        expected_opcode = 0x90fff468
    else:
        expected_opcode = 0xd65f03c0 if command == 'pt' else 0x90fff468
    instructions = []
    for line in rows:
        if (match := INSTRUCTION.fullmatch(line)):
            instructions.append((_hex(match[1]), _hex(match[2])))
        elif SYMBOL.fullmatch(line):
            if int(line.split('+')[1][:-1], 16) != expected_pc - module_base:
                raise TraceError('unexpected symbol at step completion')
        elif hit and line in (marker, 'Breakpoint 17 hit'):
            continue
        elif hit and (match := re.fullmatch(rf'pc=({POINTER})', line, re.I)) and _hex(match[1]) == expected_pc:
            continue
        else:
            raise TraceError('unexpected event or output during KD step: ' + line[:120])
    if instructions != [(expected_pc, expected_opcode)]:
        raise TraceError('step lacks one exact stopped PC and instruction')
    return ('id17', marker) if hit else ('step', '')


class TraceIO:
    def __init__(self, wire, *, module_base, owner, logger_stop, on_observation=None):
        if logger_stop.event != wire.cursor:
            raise TraceError('logger event is no longer the latest confirmed wire cursor')
        self.wire = wire
        self.base = module_base
        self.owner = owner
        self.stop = logger_stop
        self.cursor = wire.cursor
        self.break_since = _since(wire.probe)
        self.on_observation = on_observation
        self.used_steps = 0
        self.inspected = False

    def _check(self, stop):
        if (self.stop != stop or self.cursor != self.wire.cursor or
                self.break_since != _since(self.wire.probe)):
            raise TraceError('trace lost its original stop, history cursor or wire ownership')

    def inspect(self, stop, timeout):
        self._check(stop)
        deadline = time.monotonic() + timeout
        receipt = self.wire.command(CONTEXT_COMMAND, timeout)
        if _since(receipt.probe) != self.break_since or receipt.cursor != self.wire.cursor:
            raise TraceError('stop changed while reading CPU and registers')
        rows, cpus = _lines(receipt.raw)
        if len(rows) != 1 or not (ctx := CONTEXT_ROW.fullmatch(rows[0])) or len(set(cpus)) != 1:
            raise TraceError('one complete register row and an unambiguous KD processor are required')
        pc, lr, w0, w23, thread, process, opcode = map(_hex, ctx.groups())
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TraceError('no time left for native ownership inspect')
        snapshot, hit_owner, consumed_owner = self.wire.native(remaining)
        if _since(self.wire.probe) != self.break_since or pc != snapshot['pc']:
            raise TraceError('register and native observations disagree on stop or PC')
        self.cursor = self.wire.cursor
        self.inspected = True
        obs = Observation(stop, pc, lr, w0, w23, cpus[0], thread, process, opcode,
                          tuple(snapshot['breakpoints']), hit_owner, consumed_owner)
        if self.on_observation is not None:
            self.on_observation(obs)
        return obs

    def step(self, command, stop, timeout):
        self._check(stop)
        commands = ('pt', 't')
        if not self.inspected or self.used_steps == len(commands) or command != commands[self.used_steps]:
            raise TraceError('step is out of order or stop is uninspected')
        self.inspected = False
        self.used_steps += 1              # Never retry an uncertain dispatch.
        receipt = self.wire.command(command, timeout)
        new_since = _since(receipt.probe)
        if (self.break_since == new_since or self.cursor == receipt.cursor or
                receipt.cursor != self.wire.cursor):
            raise TraceError('step did not establish a fresh stopped interval')
        reason, marker = _step_event(receipt.raw, command=command, module_base=self.base, owner=self.owner)
        self.cursor = receipt.cursor
        self.break_since = new_since
        self.stop = replace(stop, event=receipt.cursor, reason=reason, marker=marker)
        return self.stop
