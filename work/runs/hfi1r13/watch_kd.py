"""Arm on a running KD v3 session. Snapshot on a fresh, host-relayed first-gap marker."""
import argparse
import contextlib
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r10'))
from observe import Session, check_receipt, load


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


ADDRESS = r'ffff[\da-f]{4}`?[\da-f]{8}'
WORKER = re.compile(r'\bcdd!PresentWorkerThread\b', re.I)
HEADER = re.compile(r'^\s*(?:\d+: kd>\s*)?(?:THREAD\s+|[0-9a-f]+\.[0-9a-f]+\s+)(' + ADDRESS + r')\b', re.I)


def worker_addresses(output):
    workers = []
    current = None
    for line in output.splitlines():
        if re.match(r'^\s*(?:\d+: kd>\s*)?(?:PROCESS\s+|\[ffff)', line, re.I):
            current = None
        header = HEADER.match(line)
        if header:
            current = header[1].replace('`', '').lower()
        if current and WORKER.search(line) and current not in workers:
            workers.append(current)
    return workers


def wait_objects(output, worker):
    thread = re.search(r'\bTHREAD\s+(' + ADDRESS + r')\s+Cid\s+([a-f0-9.]+).*?\bWAIT:', output, re.I)
    if not thread or thread[1].replace('`', '').lower() != worker or worker not in worker_addresses(output):
        return []
    objects = re.findall(r'^[ \t]*(' + ADDRESS + r')[ \t]+(\w+)(?:[ \t].*)?$', output[thread.end():].split('Not impersonating')[0].split('DeviceMap')[0], re.I | re.M)
    return [(addr.replace('`', '').lower(), kind) for addr, kind in objects
            if kind.lower() in {'notificationevent', 'synchronizationevent', 'semaphore', 'mutant',
                                'queue', 'timer', 'synchronizationtimer', 'notificationtimer', 'thread', 'process'}]


def worker_identity(detail, addr):
    match = re.search(r'\bTHREAD\s+(' + ADDRESS + r')\s+Cid\s+([a-f\d]+\.[a-f\d]+)', detail, re.I)
    if match and match[1].replace('`', '').lower() == addr and addr in worker_addresses(detail):
        return match[2].lower()
    return None


def logger_id(output, name):
    matches = re.findall(r"Logger Id (0x[0-9a-f]+) @ 0x[0-9a-f]+ Named '" + re.escape(name) + r"'\s*$", output, re.I | re.M)
    if len(matches) != 1:
        raise ValueError(f'expected one active logger named {name}, found {len(matches)}')
    return int(matches[0], 16)


def saved_buffers(output, name, ident, destination):
    count = re.search(r'(?m)^Saved (\d+) Buffers\s*$', output)
    if (not count or int(count[1]) == 0 or logger_id(output, name) != ident or
            not destination.is_file() or destination.stat().st_size == 0):
        raise ValueError('resident ETW save unconfirmed')
    return int(count[1])


def signal_state(output):
    value = re.search(r'\bSignalState\s+:\s+(0n-?[0-9]+|0x[0-9a-f]+|-?[0-9]+)\b', output, re.I)
    if value:
        text = value[1].lower()
        return int(text[2:]) if text.startswith('0n') else int(text, 0)
    return None


class Watch:
    def __init__(self, directory, output):
        self.directory = directory
        self.out = output
        self.pin = Session.identity(load(directory / 'status.json'))

    def state(self):
        for attempt in range(10):
            try:
                status = load(self.directory / 'status.json')
                break
            except (OSError, ValueError):
                if attempt == 9:
                    raise
                time.sleep(.025)
        if Session.identity(status) != self.pin:
            raise RuntimeError('KD session changed')
        if status['State'] == 'target_fatal' or status['FatalPhase']:
            save(self.out / 'fatal-status.json', status)
            raise RuntimeError('KD reports a fatal stop; see fatal-status.json and the wrapper fatal collection')
        if status['HeldRequest'] or (self.directory / 'blocked-request.json').exists():
            raise RuntimeError('KD has an unresolved request')
        return status

    def invoke(self, tool, options, name, timeout):
        shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        script = HERE.parents[2] / 'tools/kd-v3' / (tool + '.ps1')
        proc = subprocess.run([shell, '-NoProfile', '-File', script, '-KdDir', self.directory, *options],
                              capture_output=True, timeout=timeout + 75,
                              env={**os.environ, 'PSModulePath': str(shell.parent / 'Modules')})
        try:
            receipt = json.loads(proc.stdout.decode('utf-8-sig'))
        except (UnicodeError, ValueError):
            (self.out / (name + '-stdout.bin')).write_bytes(proc.stdout)
            (self.out / (name + '-stderr.bin')).write_bytes(proc.stderr)
            raise RuntimeError(f'{tool} returned no JSON, exit {proc.returncode}')
        save(self.out / (name + '.json'), receipt)
        return proc.returncode, receipt

    @contextlib.contextmanager
    def stopped(self, name):
        if self.state()['State'] != 'running':
            raise RuntimeError('observer requires an idle, running target')
        request_time = time.monotonic()
        request_utc = utc()
        # The wrapper can use three attempts of 15s helper + 8s stop + 6s prompt.
        # Its full receipt window avoids abandoning an outstanding break request.
        code, receipt = self.invoke('kd-break', ['-TimeoutSeconds', '100'], name + '-break', 100)
        confirmed_utc = utc()
        elapsed_ms = (time.monotonic() - request_time) * 1000
        status = self.state()
        until = time.monotonic() + 3
        while receipt.get('Code') == 'ok' and status['State'] == 'running' and time.monotonic() < until:
            time.sleep(.025)
            status = self.state()
        if code or receipt['Code'] != 'ok' or status['State'] != 'break':
            raise RuntimeError('new observer-owned break not confirmed')
        try:
            save(self.out / (name + '-timing.json'), dict(request_utc=request_utc, confirmed_utc=confirmed_utc,
                 receipt_ms=elapsed_ms, wrapper_event_utc=status['LastEventUtc'], wrapper_event=status['LastEvent']))
            yield
        finally:
            if self.state()['State'] != 'break':
                raise RuntimeError('snapshot stop lost; cannot issue continue')
            code, receipt = self.invoke('kd-send', ['-Continue'], name + '-resume', 30)
            check_receipt(receipt, code, self.pin[0], resume=True)
            until = time.monotonic() + 4
            while self.state()['State'] != 'running':
                if time.monotonic() >= until:
                    raise RuntimeError('running state not confirmed after continue')
                time.sleep(.05)

    def read(self, command, name, timeout=60):
        if self.state()['State'] != 'break':
            raise RuntimeError('snapshot requires stopped target')
        (self.out / (name + '.kd')).write_text(command + '\n', encoding='ascii')
        args = ['-Command', command, '-NoNormalize', '-TimeoutSeconds', str(timeout)]
        code, receipt = self.invoke('kd-send', args, name, timeout)
        check_receipt(receipt, code, self.pin[0])
        self.state()
        return receipt['Output']

    def discover(self):
        with self.stopped('baseline'):
            workers = worker_addresses(self.read('!process 0 6 csrss.exe', 'REDACTED', 300))
            if not workers:
                workers = worker_addresses(self.read('!stacks 2 cdd!PresentWorkerThread', 'worker-search', 720))
            if not workers:
                raise RuntimeError('PresentWorkerThread not found; baseline incomplete')
            bindings = {}
            for addr in workers:
                detail = self.read('!thread ' + addr + ' 16', 'baseline-thread-' + addr)
                bindings[addr] = worker_identity(detail, addr)
                if bindings[addr] is None:
                    raise RuntimeError('worker identity not verified at baseline')
        return bindings

    def snapshot(self, workers, logger):
        result = dict(threads=[], queue='unavailable', errors=[], tdr_timing='unestablished',
                      tdr_stack_evidence=[])
        partial = self.out / 'snapshot-progress.json'
        def read(command, name, timeout=60):
            try:
                output = self.read(command, name, timeout)
            except Exception as exc:
                result['errors'].append(f'{name}: {exc}')
                save(partial, result)
                # Continue independent reads only if wrapper considers the same stop idle.
                if self.state()['State'] != 'break':
                    raise
                return ''
            if name.startswith('gap-thread-') or name == 'running-stacks':
                hits = re.findall(r'\b(?:dxgkrnl|dxgmms2)!\w*(?:TdrBugcheckOnTimeout|TdrResetFromTimeout|TdrCollectDbgInfo|TdrResetEngine|TdrIsRecoveryRequired)\w*', output, re.I)
                if hits:
                    result['tdr_stack_evidence'].extend(sorted(set(hits)))
                    result['tdr_timing'] = 'recovery_stack_at_stop'
                    save(partial, result)
            return output
        with self.stopped('gap'):
            save(partial, result)
            for addr, original_cid in workers.items():
                detail = read('!thread ' + addr + ' 16', 'gap-thread-' + addr)
                current_cid = worker_identity(detail, addr)
                verified = original_cid == current_cid
                objects = wait_objects(detail, addr) if verified else []
                waiting = bool(re.search(r'\bTHREAD\s+' + ADDRESS + r'\s+Cid[^\n]*?\bWAIT:', detail, re.I))
                thread = dict(ethread=addr, original_cid=original_cid, cid=current_cid, confirmed=verified,
                              waiting=waiting, wait_objects=[],
                              dma_buffer_wait='dxgmms2!WaitDmaBufferNotBusy' in detail)
                result['threads'].append(thread)
                if waiting and verified and not objects:
                    result['errors'].append(f'cannot decode wait object for {addr}')
                save(partial, result)
                for obj, kind in dict(objects).items():
                    header = read(f'dt nt!_DISPATCHER_HEADER {obj} Type SignalState WaitListHead', 'wait-' + obj)
                    value = signal_state(header)
                    thread['wait_objects'].append(dict(address=obj, type=kind, signal_state=value))
                    if value is None:
                        result['errors'].append(f'cannot decode SignalState for {obj}')
                save(partial, result)
                if verified and thread['dma_buffer_wait']:
                    for obj, kind in dict(objects).items():
                        read(f'!pool {obj} 2', 'wait-allocation-' + obj)
                        if kind.lower() == 'mutant':
                            read(f'dt nt!_KMUTANT {obj} OwnerThread', 'mutant-owner-' + obj)
                    read('.thread ' + addr, 'dma-thread-context-' + addr)
                    frames = read('kn', 'dma-frames-' + addr)
                    for line in frames.splitlines():
                        frame = re.match(r'^\s*([a-f\d]+)\s+', line, re.I)
                        if frame and any(fn in line for fn in ('WaitDmaBufferNotBusy', 'VidMmAcquireDmaBuffer',
                                                               'VidSchWaitForCompletionEvent', 'DXGCONTEXT::Render')):
                            index = frame[1]
                            read('.frame /r 0x' + index, f'dma-registers-{addr}-{index}')
                            read('dv /t /v', f'dma-locals-{addr}-{index}')
            # Keep CPU stacks and the resident logger in the same stopped instant.
            read('!running -it', 'running-stacks', 240)
            table = read('!wmitrace.strdump', 'loggers')
            try:
                ident = logger_id(table, logger)
                dest = self.out / 'resident.etl'
                text = read(f'!wmitrace.logsave 0x{ident:x} {dest}', 'queue-save', 360)
                result['saved_buffers'] = saved_buffers(text, logger, ident, dest)
                result['queue'] = dest.name
            except ValueError as err:
                result['errors'].append(str(err))
            save(partial, result)
        if not any(t['confirmed'] for t in result['threads']):
            result['errors'].append('baseline worker identities changed')
        return result


def run(args):
    if not re.fullmatch(r'ElishFrame13-[0-9a-f]{32}', args.logger):
        raise ValueError('expected run-specific logger name')
    if any(path.exists() for path in (args.ready, args.done, args.marker)):
        raise ValueError('stale observation marker')
    out = args.out.resolve()
    if not re.fullmatch(r'[A-Za-z]:[\\/][\w.\\/-]+', str(out), re.ASCII):
        raise ValueError('KD logsave output path must use plain path characters')
    out.mkdir(parents=True, exist_ok=False)
    try:
        watcher = Watch(args.kd_dir, out)
        workers = watcher.discover()
        save(args.ready, dict(boot=watcher.pin, workers=workers, logger=args.logger, ready_utc=utc()))
        deadline = time.monotonic() + args.timeout
        while not args.marker.exists():
            if args.done.exists() and not args.marker.exists():
                watcher.state()
                save(out / 'result.json', dict(status='ended_without_marker'))
                return 0
            if time.monotonic() >= deadline:
                raise TimeoutError('marker observation expired')
            watcher.state()
            time.sleep(.035)
        seen = utc()
        payload = args.marker.read_bytes()
        if not payload:
            raise ValueError('empty first-gap marker')
        (out / 'first-gap.txt').write_bytes(payload)
        result = watcher.snapshot(workers, args.logger)
        result.update(status='partial' if result['errors'] else 'captured', marker_seen_utc=seen)
        save(out / 'result.json', result)
        return int(bool(result['errors']))
    except Exception as exc:
        progress = out / 'snapshot-progress.json'
        evidence = load(progress) if progress.exists() else {}
        save(out / 'result.json', dict(evidence, status='incomplete', reason=str(exc)))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True)
    parser.add_argument('--kd-dir', type=Path, default=Path('C:/kd'))
    for field in ('marker', 'out', 'ready', 'done'):
        parser.add_argument('--' + field, required=True, type=Path)
    parser.add_argument('--logger', required=True)
    parser.add_argument('--timeout', type=int, default=600, help='maximum seconds after arming')
    sys.exit(run(parser.parse_args()))
