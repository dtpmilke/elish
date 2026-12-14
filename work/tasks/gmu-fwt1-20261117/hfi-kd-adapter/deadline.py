"""Single-owner HFI deadline supervisor. Importing this module performs no I/O.

The real adapter must bound each poll/break/exchange itself; Python cannot stop
an arbitrary blocking callback or guarantee CPU debug-register lifetime.
"""
from dataclasses import dataclass, asdict
import math
import time


@dataclass(frozen=True)
class WatchState:
    stopped: bool
    pending: bool
    same_session: bool
    same_module: bool
    hit: bool = False
    at_entry: bool = False

    @classmethod
    def checked(cls, value):
        if isinstance(value, dict):
            value = cls(**value)
        if not isinstance(value, cls) or any(type(v) is not bool for v in asdict(value).values()):
            raise ValueError('exact watch facts required')
        return value


@dataclass(frozen=True)
class Outcome:
    status: str
    reason: str
    cleanup_status: str | None = None
    deadline_met: bool = False
    elapsed: float | None = None


def run_control(lifecycle, adapter, *, poll_interval=.25, cleanup_reserve=30.,
                break_budget=5., cleanup_budget=15., sleep=time.sleep, started=None):
    """Install once, then capture-stop or remove owned hook before the deadline.

    No continue, reboot, rearm, wildcard clear, concurrent sender or implicit
    retry. A valid hit ends in break for a separately reviewed capture step.
    Pending requests are observed read-only until the cleanup cutoff; no
    competing break/cleanup send is issued. Identity uncertainty is HOLD.
    """
    try:
        values = (poll_interval, cleanup_reserve, break_budget, cleanup_budget)
        if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError('finite positive supervisor budgets required')
        if poll_interval > 1 or break_budget > 10 or cleanup_budget > 15:
            raise ValueError('unbounded poll/break/cleanup budget')
        if cleanup_reserve < break_budget + cleanup_budget + 2 * poll_interval:
            raise ValueError('cleanup reserve must cover break, cleanup and polling')
        current_source, current_start = lifecycle.clock.read()
        outer_source, outer_start = (current_source, current_start) if started is None else started
        if (outer_source != current_source or type(outer_start) not in (int, float)
                or not math.isfinite(outer_start) or outer_start > current_start):
            raise ValueError('invalid preconstruction deadline anchor')
        adapter.configure_deadline(deadline=outer_start + 90.,
                                   install_cutoff=outer_start + 90. - cleanup_reserve)
        if current_start >= outer_start + 90. - cleanup_reserve:
            return Outcome('HOLD', 'preinstallation preparation exhausted admission budget')
        initial = lifecycle.install()
        uncertain_install = initial.status != 'INSTALLED'
        try:
            record = lifecycle.store.read()
        except Exception:
            return Outcome('HOLD', 'installation not confirmed and no durable intent: ' + initial.reason)
        journal_start, journal_deadline, source = record['start'], record['deadline'], record['clock_source']
        start, deadline = outer_start, min(journal_deadline, outer_start + 90.)
        if (source != outer_source or journal_start < outer_start
                or not 0 < journal_deadline - journal_start <= 90
                or cleanup_reserve >= deadline - start):
            return Outcome('HOLD', 'invalid persisted deadline/reserve; owned hook needs reconciliation')

        def clock():
            current_source, current = lifecycle.clock.read()
            if current_source != source or current < start:
                raise ValueError('supervisor clock identity changed')
            return current

        def poll():
            state = WatchState.checked(adapter.poll_state())
            if state.pending:
                # Runtime probes may be unable to confirm identity while a
                # request is in flight. Only read-only bounded waiting is
                # allowed; fresh identity is required once pending clears.
                return state
            if not state.same_session or not state.same_module:
                raise ValueError('session/module changed: no cleanup mutation')
            return state

        def finish(state, reason):
            if (not state.stopped or state.pending or not state.same_session
                    or not state.same_module):
                return Outcome('HOLD', 'confirmed stopped state required for cleanup')
            adapter.begin_cleanup(timeout=cleanup_budget)
            try:
                result = lifecycle.cleanup()
            finally:
                adapter.end_cleanup()
            current = clock()
            ontime = current <= deadline
            if result.status not in ('CLEARED', 'CONSUMED') or not ontime:
                return Outcome('HOLD', reason + ': ' + result.reason,
                               result.status, False, current - start)
            if state.hit and result.status != 'CONSUMED':
                return Outcome('HOLD', 'hit was not proved consumed; hook cleared, capture not claimed',
                               result.status, True, current - start)
            status = 'HIT_CAPTURE_REQUIRED' if state.hit else reason
            return Outcome(status, 'owned hook reconciled; target remains stopped',
                           result.status, True, current - start)

        while True:
            current = clock()
            state = poll()
            current = clock()  # Include potentially slow status reads.
            if state.pending:
                if current >= deadline - cleanup_reserve:
                    return Outcome('HOLD', 'pending transport at cleanup cutoff; no competing command',
                                   elapsed=current-start)
                sleep(min(poll_interval, deadline-cleanup_reserve-current))
                continue
            if (state.stopped and state.at_entry and not state.hit and not uncertain_install
                    and current < deadline - cleanup_reserve):
                # Installation never resumes the CPU. Allow a separately issued
                # coordinator continue, while retaining the original deadline.
                sleep(min(poll_interval, deadline - cleanup_reserve - current))
                continue
            if state.stopped:
                return finish(state, 'UNCERTAIN_INSTALL_CLEANED' if uncertain_install else
                              'WAIT_RESUME_TIMEOUT_CLEANED' if state.at_entry else 'EARLY_STOP_CLEANED')
            if uncertain_install or current >= deadline - cleanup_reserve:
                remaining = deadline - current
                if remaining <= cleanup_budget:
                    return Outcome('HOLD', 'deadline reserve exhausted before break; reconciliation required',
                                   elapsed=current - start)
                adapter.request_break(timeout=min(break_budget, remaining - cleanup_budget))
                state = poll()
                return finish(state, 'UNCERTAIN_INSTALL_CLEANED' if uncertain_install else 'TIMEOUT_CLEANED')
            pause = min(poll_interval, deadline - cleanup_reserve - current)
            sleep(pause)
    except Exception as exc:
        return Outcome('HOLD', str(exc))
