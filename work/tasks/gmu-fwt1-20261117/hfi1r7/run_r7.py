"""HFI1r7. The default operation is a local comparison of archived runs."""
import argparse
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r6'))
from prepare import Pins, RealBreakpointLifecycle, RealKdAdapter, run_at_entry, wait_after_go
from phase import PhaseWire, read_phase

PROFILE = 'HFI1r7'
SEGMENT_SECONDS = 90.
TOTAL_SECONDS = 360.
# Each stop can require polling, an explicit break, status probes and negotiation.
STOP_SECONDS = 25.
PHASE_READ_SECONDS = 12.
CLEANUP_SECONDS = 30.
TRACE_SECONDS = 30.


class R7Adapter(RealKdAdapter):
    max_deadline_seconds = TOTAL_SECONDS


class R7Lifecycle(RealBreakpointLifecycle):
    max_deadline_seconds = TOTAL_SECONDS

    def installation_deadline(self, start):
        return min(super().installation_deadline(start), self.transport.deadline)

    def installation_blueprint(self, owner):
        blueprint = super().installation_blueprint(owner)
        blueprint['observation_profile'] = PROFILE
        return blueprint

    def _record(self):
        record, bp = super()._record()
        if (record['installation_blueprint'].get('observation_profile') != PROFILE or
                self.transport.deadline != record['deadline']):
            raise ValueError('r7 ownership profile or absolute deadline mismatch')
        return record, bp


class R7Profile:
    total_seconds = TOTAL_SECONDS
    arm_seconds = 40.
    cleanup_seconds = CLEANUP_SECONDS
    adapter_type = R7Adapter
    lifecycle_type = R7Lifecycle
    wire_type = PhaseWire

    def observe(self, adapter, wire, plan, end, outcome):
        segments = []
        outcome.update(profile=PROFILE, hard_deadline=end, segments=segments)
        for ordinal in (1, 2):
            # Reserve the full post-go interval and worst-case observation at
            # the end of it; never shorten an admitted interval to pay for setup.
            reserve = STOP_SECONDS + max(PHASE_READ_SECONDS, TRACE_SECONDS) + CLEANUP_SECONDS
            if end - adapter.now() < 5. + SEGMENT_SECONDS + reserve:
                raise ValueError('full observation segment and reconciliation no longer fit')
            start_cursor = wire.go(5.)
            confirmed = adapter.now()
            cutoff = confirmed + SEGMENT_SECONDS
            row = dict(segment=ordinal, go_cursor=start_cursor, go_confirmed=confirmed,
                       observation_cutoff=cutoff, hard_deadline=end, clock=adapter.clock_source)
            segments.append(row)
            adapter._write(f'r7-window-{ordinal}.json', dict(row))
            stop, interrupted = wait_after_go(adapter, wire, plan, start_cursor, cutoff,
                                             f'r7-stop-{ordinal}.json')
            if stop.reason in ('logger','id17') or not interrupted:
                return stop, interrupted
            phase = read_phase(wire, plan.base, timeout=PHASE_READ_SECONDS)
            row['phase'] = phase
            if phase['status'] == 'TIMEOUT_RECORDED':
                row['disposition'] = 'TIMEOUT_IN_L0_WITHOUT_CONFIRMED_HIT'
                return stop, True
            if phase['status'] != 'NO_TIMEOUT':
                raise ValueError('unrecognized L0 phase response')
            if ordinal == 2:
                row['disposition'] = 'WINDOW_EXHAUSTED_WITHOUT_TIMEOUT_RECORD'
                return stop, True
            snapshot, hit, consumed = wire.native(7.)
            owned = asdict(adapter._expected_bp(plan.owner))
            if [bp for bp in snapshot['breakpoints'] if bp['id'] == 17] != [owned] or hit or consumed:
                raise ValueError('ID17 unresolved at intermediate stop')
            if not plan.check(wire.command('bl', 5.).output):
                raise ValueError('ID18 missing at intermediate stop')
            row['disposition'] = 'BOTH_POINTS_VERIFIED_CONTINUE'
        raise AssertionError('unreachable')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--run-dir', type=Path)
    args = parser.parse_args()
    if args.execute:
        if not args.manifest or not args.run_dir or not args.run_dir.is_absolute():
            parser.error('fresh entry manifest and absolute new run directory required')
        pins = Pins(**json.loads(args.manifest.read_text(encoding='utf-8-sig')))
        result = run_at_entry(pins, args.run_dir, profile=R7Profile())
    else:
        if args.manifest or args.run_dir:
            parser.error('archive replay takes no live manifest or output directory')
        spec = importlib.util.spec_from_file_location('r7_archives', HERE/'replay.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.replay()
    print(json.dumps(result, indent=2))
    return 2 if result.get('status') == 'HOLD' else 0


if __name__ == '__main__':
    sys.exit(main())
