"""Offline checking of the r6 return trace. No debugger transport is constructed here.

The coordinator supplies verified Stop objects and an exclusive io adapter:
  inspect(stop, timeout) -> Observation: a stopped, same-epoch, no-pending
    observation on that exact stop. Use the register read plus the native ID17 inspect.
    Store the authenticated command interval and receipt with the observation.
  step(command, stop, timeout) -> Stop: submit exactly that single KD step
    from the specified stop, wait for acknowledged completion and a fresh
    attributable stopped event, retain the transcript, and return its identity.
    An ambiguous/transient/foreign event must raise or be marked foreign.
Neither method may continue, switch processor/thread context, or retry a
possibly dispatched operation. Timeouts are wall-clock seconds for the whole
method. The outer controller owns cleanup. This module never captures blobs.
"""
from dataclasses import dataclass
import math
import re
import time

from logger import LOGGER_RVA, RETURN_RVA

RET_RVA = 0x10958


class TraceError(ValueError):
    """Stop tracing. A step may already have run; reconcile via the controller."""


@dataclass(frozen=True)
class Stop:
    # boot/session/epoch from the pinned runtime. event identifies a fresh stop,
    # e.g. break_since + raw event cursor. Do not use a later inspect cursor.
    boot: int
    session: str
    epoch: str
    event: str
    reason: str                 # logger, step, id17, foreign
    marker: str = ''            # one exact anchored output line in event interval


@dataclass(frozen=True)
class Observation:
    stop: Stop
    pc: int
    lr: int
    w0: int
    w23: int
    cpu: int                    # prompt at the event, before any CPU selection
    thread: int                 # @$thread (ETHREAD)
    process: int                # @$proc (EPROCESS)
    opcode: int                 # little-endian instruction word at PC
    breakpoints: tuple          # native inspect snapshot, full ID17 dictionary
    hit_owner: str = ''         # native callback only when hit_confirmed is true
    consumed_owner: str = ''    # native+raw authenticated one-shot consumption


@dataclass(frozen=True)
class TraceResult:
    status: str
    observations: tuple


def _owned(owner, address):
    return dict(id=17, kind='hardware', access='execute', size=4, address=address,
                one_shot=True, owner=owner, engine_type=1, processor_type=0xaa64,
                flags=20, data_access=4,
                command_string=f'.echo [HFI-TIMEOUT-STOP:{owner}]; r pc')


def trace_logger(io, *, module_base, owner, logger_stop, budget=15., now=time.monotonic):
    """Return ID17_HIT or STEP_AT_RETURN. Raise TraceError on a mismatched stop.

    STEP_AT_RETURN means only that the step reached the caller PC with ID17
    still armed. Single-step can affect debugger behavior. It does not certify
    ordinary execution at that PC, consume ID17, or authorize the six files.
    """
    if (type(module_base) is not int or module_base % 4096 or
            not 0xffff000000000000 <= module_base <= 2**64 - 0x35b001 or
            not re.fullmatch(r'[a-f0-9]{32}', owner) or
            not math.isfinite(budget) or not 0 < budget <= 90):
        raise TraceError('invalid image, owner or trace interval')
    if (not isinstance(logger_stop, Stop) or not logger_stop.event or
            not logger_stop.session or not logger_stop.epoch or
            logger_stop.reason != 'logger' or
            logger_stop.marker != f'[HFI-LOGGER-STOP:{owner}]'):
        raise TraceError('no confirmed owned logger stop')
    deadline = now() + budget
    observations = []
    seen_events = {logger_stop.event}
    target = module_base + RETURN_RVA
    owned = _owned(owner, target)

    def remaining():
        left = deadline - now()
        if left <= 0:
            raise TraceError('trace deadline exhausted')
        return left

    def observe(stop):
        obs = io.inspect(stop, remaining())
        remaining()
        if (not isinstance(obs, Observation) or obs.stop != stop or
                type(obs.cpu) is not int or obs.cpu < 0 or
                any(type(ptr) is not int or not 0xffff000000000000 <= ptr < 2**64
                    for ptr in (obs.thread, obs.process)) or obs.w23 != 0x102):
            raise TraceError('stop identity, context or timeout status mismatch')
        if observations and (obs.thread, obs.process) != (observations[0].thread, observations[0].process):
            raise TraceError('thread/process changed during trace')
        observations.append(obs)
        return obs

    def require_armed(obs):
        bps = [bp for bp in obs.breakpoints if bp['id'] == 17]
        if bps != [owned] or obs.hit_owner or obs.consumed_owner:
            raise TraceError('owned enabled ID17 not independently confirmed')

    obs = observe(logger_stop)
    if obs.pc != module_base + LOGGER_RVA or obs.lr != target or obs.w0 != 0x497:
        raise TraceError('logger PC, LR or event ID mismatch')
    require_armed(obs)
    # The installed software logger breakpoint can obscure the original entry
    # word. Verify the actual RET word before executing the second step.
    for cmd, expected_pc, opcode in (('pt', module_base + RET_RVA, 0xd65f03c0),
                                      ('t', target, 0x90fff468)):
        stop = io.step(cmd, obs.stop, remaining())
        remaining()
        if (not isinstance(stop, Stop) or not stop.event or stop.event in seen_events or
                (stop.boot, stop.session, stop.epoch) !=
                (logger_stop.boot, logger_stop.session, logger_stop.epoch)):
            raise TraceError('no fresh stopped event in original session and module epoch')
        seen_events.add(stop.event)
        if stop.reason == 'id17' and stop.marker == f'[HFI-TIMEOUT-STOP:{owner}]':
            hit = observe(stop)
            if (hit.pc != target or hit.opcode != 0x90fff468 or
                    hit.hit_owner != owner or hit.consumed_owner != owner or
                    any(bp['id'] == 17 for bp in hit.breakpoints)):
                raise TraceError('hardware hit lacks exact one-shot consumption evidence')
            return TraceResult('ID17_HIT', tuple(observations))
        if stop.reason != 'step' or stop.marker:
            raise TraceError('step preempted by an unrelated stop')
        obs = observe(stop)
        require_armed(obs)
        if obs.pc != expected_pc or obs.opcode != opcode or obs.lr != target:
            raise TraceError('step did not reach the verified RET or caller instruction')
    return TraceResult('STEP_AT_RETURN', tuple(observations))
