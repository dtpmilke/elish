"""HFI1r6 from a prepared entry stop. Default invocation only replays archived files."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys
import time

from logger import make_logger
from replay import DEFAULT_RUN, replay

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'hfi-kd-adapter'))
from host_adapter import Pins, RealBreakpointLifecycle, RealKdAdapter, kd_output_lines, model


def event_kind(raw, plan):
    lines = kd_output_lines(raw)
    markers = [line for line in lines if re.fullmatch(r'\[HFI-(?:LOGGER|TIMEOUT)-STOP:[0-9a-f]{32}\]', line)]
    if markers == [plan.marker]:
        return 'logger', markers[0]
    timeout_marker = f'[HFI-TIMEOUT-STOP:{plan.owner}]'
    if markers == [timeout_marker]:
        return 'id17', timeout_marker
    return 'foreign', ''


def check_run_history(raw, receipt=None):
    commands = [s.strip() for s in raw.splitlines() if s.startswith('>>>')]
    if receipt is None:
        if commands != ['>>> g']:
            raise ValueError('unowned dispatch in the running interval')
        return
    if receipt.get('ExitCode') != 0:
        raise ValueError('break-in was not confirmed')
    if receipt['Code'] == 'already_break':
        if commands not in (['>>> g'], ['>>> g', '>>> [break-in requested]',
                            '>>> [break-in result: already_break attempts=0]']):
            raise ValueError('unrecognized already-stopped transcript')
        return
    token = re.fullmatch(r'stop event \+ prompt answered \((__KD_BRK_[0-9a-f]{12}__)\)',
                         receipt['Evidence'] or '')
    attempts = receipt['Attempts']
    methods = ('ctrl-break-grp0', 'ctrl-c-grp0', 'ctrl-break-pid')
    if (receipt['Code'] != 'ok' or not token or type(attempts) is not int or
            not 1 <= attempts <= len(methods) or receipt['Method'] != methods[attempts - 1]):
        raise ValueError('unrecognized break confirmation')
    expected = ['>>> g', '>>> [break-in requested]']
    for number, method in enumerate(methods[:attempts], start=1):
        expected.append(f'>>> [break-in attempt {number}/3 method={method}]')
        if number < attempts and len(commands) > len(expected):
            probe_cmd = commands[len(expected)]
            if re.fullmatch(r'>>> \.echo __KD_BRK_[0-9a-f]{12}__', probe_cmd):
                expected.append(probe_cmd)
    expected.extend(['>>> .echo '+token[1], f'>>> [break-in result: ok attempts={attempts}]'])
    if commands != expected:
        raise ValueError('unconfirmed or foreign break transcript')
    if kd_output_lines(raw).count(token[1]) != 1:
        raise ValueError('missing or duplicate break ACK')


def wait_for_stop(adapter, wire, plan, cutoff):
    # go returns the pre-dispatch cursor even if the stop arrives immediately.
    start = wire.go(5.)
    return wait_after_go(adapter, wire, plan, start, cutoff, 'observed-stop.json')


def wait_after_go(adapter, wire, plan, start, cutoff, journal_name):
    interrupted = False
    receipt = None
    while True:
        probe = adapter._probe(allow_running=True)
        if probe['Status']['EffectiveState'] == 'break':
            break
        if adapter.now() >= cutoff:
            prior = set(adapter.journal.glob('*-break-confirmed.json'))
            adapter.request_break(5.)
            receipts = set(adapter.journal.glob('*-break-confirmed.json')) - prior
            if receipts:
                confirmed, = receipts
                receipt = json.loads(confirmed.read_text())
            interrupted = True
            probe = adapter._probe()
            break
        time.sleep(.25)
    raw = wire.adopt_stop(probe, start)
    check_run_history(raw, receipt)
    kind, marker = event_kind(raw, plan)
    from trace import Stop
    stop = Stop(adapter.pins.boot_id, adapter.pins.session, adapter._module_incarnation,
                probe['LogPos'], kind, marker)
    adapter._write(journal_name, dict(stop=asdict(stop), raw=raw, interrupted=interrupted))
    return stop, bool(receipt and receipt['Code'] == 'ok')


def run_at_entry(pins, directory, *, profile=None):
    from trace import trace_logger
    from trace_transport import TraceIO
    from wire import Wire

    directory.mkdir(parents=True, exist_ok=False)
    adapter_type = profile.adapter_type if profile else RealKdAdapter
    lifecycle_type = profile.lifecycle_type if profile else RealBreakpointLifecycle
    wire_type = profile.wire_type if profile else Wire
    total = profile.total_seconds if profile else 90.
    adapter = adapter_type(pins, directory / 'control', execute=True)
    started = adapter.now()
    end = started + total
    admission = started + profile.arm_seconds if profile else end - 30.
    adapter.configure_deadline(end, admission)
    store = model.FileStore(directory / 'ownership.json')
    lifecycle = lifecycle_type(store=store, transport=adapter,
        clock=model.EpochClock(lambda: adapter.clock_source, adapter.now),
        identity=adapter.identity, context=adapter.context, evidence=model.ENGINE_SIZE4_EVIDENCE,
        deadline_seconds=min(total, end - adapter.now()) if profile else total)
    outcome = {'status':'HOLD', 'cleanup17':'UNCONFIRMED', 'cleanup18':'UNCONFIRMED'}
    wire = plan = None
    logger_attempted = False
    try:
        installed = lifecycle.install()
        if installed.status != 'INSTALLED':
            raise ValueError(installed.reason)
        owner = store.read()['owner']
        plan = make_logger(pins.module_base, owner, pins.driver_path)
        wire = wire_type(adapter, owner)
        listing = wire.command('bl', 5.).output
        install = plan.install(listing)
        adapter._write('logger-intent.json', dict(owner=owner, command=install, address=plan.address))
        logger_attempted = True
        wire.command(install, 5.)
        if not plan.check(wire.command('bl', 5.).output):
            raise ValueError('logger installation unconfirmed')
        if adapter.now() >= admission:
            raise ValueError('entry preparation exhausted observation window')
        if profile:
            stop, interrupted = profile.observe(adapter, wire, plan, end, outcome)
        else:
            stop, interrupted = wait_for_stop(adapter, wire, plan, end - 30.)
        if stop.reason == 'logger':
            observations = []
            outcome['observations'] = observations

            def save_observation(observation):
                row = asdict(observation)
                adapter._write(f'trace-{len(observations) + 1:02d}.json', row)
                observations.append(row)

            io = TraceIO(wire, module_base=pins.module_base, owner=owner, logger_stop=stop,
                         on_observation=save_observation)
            result = trace_logger(io, module_base=pins.module_base, owner=owner, logger_stop=stop,
                                  budget=min(30., end - (profile.cleanup_seconds if profile else 22.) - adapter.now()))
            outcome['status'] = result.status
        elif stop.reason == 'id17':
            _, hit, consumed = wire.native(7.)
            if hit != owner or consumed != owner:
                raise ValueError('unconfirmed native ID17 consumption')
            outcome['status'] = 'ID17_HIT'
        elif interrupted:
            outcome['status'] = (outcome['segments'][-1]['disposition'] if profile
                                 else 'OBSERVATION_WINDOW_ENDED')
        else:
            raise ValueError('unrecognized stop before logger')
    except Exception as exc:
        outcome['reason'] = str(exc)
    finally:
        # Keep cleanup independent. In particular, a parser failure on bl must
        # not prevent the existing typed reconciliation of an owned ID17.
        if logger_attempted:
            try:
                listing = wire.command('bl', 5.).output
                clear = plan.clear(listing)
                if not clear:
                    raise ValueError('installed ID18 disappeared')
                wire.command(clear, 5.)
                if plan.check(wire.command('bl', 5.).output):
                    raise ValueError('ID18 still present')
                outcome['cleanup18'] = 'CLEARED'
            except Exception as exc:
                outcome['logger_cleanup_error'] = str(exc)
        else:
            outcome['cleanup18'] = 'NOT_INSTALLED'
        if store.path.exists() and not adapter.pending and not getattr(wire, 'pending', False):
            try:
                adapter.begin_cleanup()
                try:
                    result = lifecycle.cleanup()
                finally:
                    adapter.end_cleanup()
                outcome['cleanup17'] = result.status
                if result.status not in ('CLEARED','CONSUMED'):
                    outcome['id17_cleanup_error'] = result.reason
            except Exception as exc:
                outcome['id17_cleanup_error'] = str(exc)
        outcome['deadline_met'] = adapter.now() <= end
        expected = 'CONSUMED' if outcome['status'] == 'ID17_HIT' else 'CLEARED'
        if (outcome['cleanup17'] != expected or outcome['cleanup18'] not in ('CLEARED','NOT_INSTALLED')
                or not outcome['deadline_met']):
            outcome['observation_status'] = outcome['status']
            outcome['status'] = 'HOLD'
        (directory / 'result.json').write_text(json.dumps(outcome, indent=2))
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--run-dir', type=Path)
    args = parser.parse_args()
    if args.execute:
        if not args.manifest or not args.run_dir or not args.run_dir.is_absolute():
            parser.error('execution requires a fresh entry manifest and absolute new --run-dir')
        result = run_at_entry(Pins(**json.loads(args.manifest.read_text(encoding='utf-8-sig'))), args.run_dir)
    else:
        if args.manifest or args.run_dir:
            parser.error('default replay uses only the HFI1r5 archive')
        result = replay(DEFAULT_RUN)
    print(json.dumps(result, indent=2))
    return 2 if result.get('status') == 'HOLD' else 0


if __name__ == '__main__':
    sys.exit(main())
