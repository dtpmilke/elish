"""One gap-triggered desktop worker snapshot, or read-only collection from a fatal stop."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r13'))
from watch_kd import ADDRESS, Session, check_receipt, load, logger_id, save, saved_buffers, signal_state, utc, wait_objects, worker_identity

HEADER = re.compile(r'^\s*(?:\d+: kd>\s*)?THREAD\s+(' + ADDRESS +
                    r')\s+Cid\s+([0-9a-f]+)\.([0-9a-f]+)\s+Teb:\s*([0-9a-f`]+)', re.I | re.M)
START = re.compile(r'Win32 Start Address\s+cdd!PresentWorkerThread\b', re.I)


def process_candidates(output, pid, desktop):
    headers = list(re.finditer(r'(?m)^\s*(?:\d+: kd>\s*)?PROCESS\s+(' + ADDRESS + r')\b', output, re.I))
    if len(headers) != 1:
        raise ValueError('expected one process header')
    first = HEADER.search(output)
    process = output[headers[0].start():first.start() if first else len(output)]
    cid = re.search(r'\bCid:\s*([\da-f]+)\b', process, re.I)
    session = re.search(r'\bSessionId:\s*(\d+)\b', process, re.I)
    if (not cid or int(cid[1], 16) != pid or not re.search(r'(?im)^\s*Image:\s*csrss\.exe\s*$', process)
            or (session and int(session[1]) != desktop)):
        raise ValueError('process identity differs from logon snapshot')
    threads = list(HEADER.finditer(output))
    named, kernel = [], []
    for n, thread in enumerate(threads):
        if int(thread[2], 16) != pid:
            raise ValueError('thread PID mismatch')
        addr = thread[1].replace('`', '').lower()
        end = threads[n+1].start() if n+1 < len(threads) else len(output)
        if START.search(output[thread.end():end]):
            named.append(addr)
        elif int(thread[4].replace('`', ''), 16) == 0:
            kernel.append(addr)
    candidates = named or kernel
    if not candidates or len(candidates) > 3:
        raise ValueError(f'found {len(candidates)} worker candidates within one process')
    return candidates


def classify_thread(output, addr, pid):
    cid = worker_identity(output, addr)
    if (not cid or int(cid.split('.')[0], 16) != pid or
            not re.search(r'(?mi)^Owning Process\s+' + ADDRESS + r'\s+Image:\s+csrss\.exe\s*$', output)):
        return None
    switches = re.search(r'Context Switch Count\s+(\d+)', output)
    return dict(ethread=addr, cid=cid, context_switches=int(switches[1]) if switches else None,
                dma_buffer_wait='dxgmms2!WaitDmaBufferNotBusy' in output,
                wait_objects=[dict(address=a, type=t) for a,t in wait_objects(output, addr)])


def full_output(directory, receipt, cmd):
    if '...[cut]' not in receipt['Output']:
        return receipt['Output']
    gen, start, created = map(int, receipt['LogPos'].split(':'))
    end_gen, end, end_created = map(int, receipt['LogPosEnd'].split(':'))
    generation = directory / 'out.gen'
    if ((gen, created) != (end_gen, end_created) or int(generation.read_bytes()) != gen or
            not 0 < end-start < 4*1024*1024):
        raise ValueError('rotated or invalid KD receipt range')
    with (directory/'out.log').open('rb') as log:
        log.seek(start)
        raw = log.read(end-start)
    text = raw.decode('utf-8', errors='replace').replace('\r\n','\n')
    ack = '__KD_ACK_' + receipt['RequestId'] + '_END__'
    head = '>>> ' + cmd + '\n>>> .echo ' + ack + '\n'
    end_ack = re.search(r'(?m)^\s*[\da-f]+: kd> ' + re.escape(ack) + r'\s*\Z', text, re.I)
    if (len(raw) != end-start or int(generation.read_bytes()) != gen or receipt['Ack'] != ack or
            not text.startswith(head) or not end_ack):
        raise ValueError('incomplete or mismatched KD transcript')
    return text[len(head):end_ack.start()]


class KD:
    def __init__(self, directory, out, fatal):
        self.directory, self.out, self.fatal = directory, out, fatal
        self.started = time.monotonic()
        self.deadline = self.started + (180 if fatal else 30)
        self.pin = Session.identity(load(directory / 'status.json'))

    def state(self):
        state = load(self.directory / 'status.json')
        if Session.identity(state) != self.pin:
            raise RuntimeError('KD boot or wrapper changed')
        if state['HeldRequest'] or (self.directory / 'blocked-request.json').exists():
            raise RuntimeError('KD request unresolved')
        return state

    def call(self, tool, args, name, limit, cleanup=False):
        reserve = 0 if cleanup or self.fatal else 8
        remaining = self.deadline - reserve - time.monotonic()
        if remaining < 2:
            raise TimeoutError('KD observation budget reached')
        timeout = min(limit, int(remaining) - 1)
        shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        script = HERE.parents[2] / 'tools/kd-v3' / (tool + '.ps1')
        command = [shell,'-NoProfile','-File',script,'-KdDir',self.directory,*args,'-TimeoutSeconds',str(timeout)]
        if tool == 'kd-send':
            command.extend(['-LockWaitSeconds','1'])
        proc = subprocess.run(command, capture_output=True, timeout=remaining,
                              env={**os.environ, 'PSModulePath': str(shell.parent / 'Modules')})
        try:
            receipt = json.loads(proc.stdout.decode('utf-8-sig'))
        except (UnicodeError, ValueError):
            (self.out / (name + '-stdout.bin')).write_bytes(proc.stdout)
            (self.out / (name + '-stderr.bin')).write_bytes(proc.stderr)
            raise RuntimeError(f'{name}: missing KD receipt')
        save(self.out / (name + '.json'), receipt)
        return proc.returncode, receipt

    def read(self, cmd, name, limit=8):
        state = self.state()
        expected = 'target_fatal' if self.fatal else 'break'
        if state['State'] != expected or (self.fatal and not state['FatalCollected']):
            raise RuntimeError('required stop no longer current')
        (self.out / (name + '.kd')).write_text(cmd + '\n', encoding='ascii')
        code, reply = self.call('kd-send', ['-Command', cmd, '-NoNormalize'], name, limit)
        if (code or reply['BootId'] != self.pin[0] or reply['TargetState'] != expected or
                not reply['Consumed'] or reply['Errors'] or reply['State'] != 'acknowledged' or
                reply['Ack'] != f"__KD_ACK_{reply['RequestId']}_END__"):
            raise RuntimeError(f'{name}: {reply["State"]} (exit {code})')
        output = full_output(self.directory, reply, cmd)
        if output != reply['Output']:
            (self.out/(name+'-full.txt')).write_text(output,encoding='utf-8')
        return output


def collect(kd, identity, run, result, generation=14):
    logger = f'ElishFrame{generation}-' + run
    names = kd.read('!wmitrace.strdump', 'loggers')
    ident = logger_id(names, logger)
    result['logger_id'] = hex(ident)
    if kd.fatal:
        destination = kd.out / 'resident.etl'
        text = kd.read(f'!wmitrace.logsave 0x{ident:x} {destination}', 'resident-save', 100)
        buffers = saved_buffers(text, logger, ident, destination)
        result['queue'] = dict(source=destination.name, buffers=buffers)
    if not identity or not identity.get('csrss_pid'):
        raise ValueError('interactive csrss PID unavailable')
    pid = identity['csrss_pid']
    # Flags 2 enumerate wait states, without unwinding every thread's stack.
    listing = kd.read(f'!process 0n{pid} 2', 'desktop')
    candidates = process_candidates(listing, pid, identity['desktop_session'])
    found = []
    for addr in candidates:
        detail = kd.read(f'!thread {addr} 16', 'candidate-' + addr)
        worker = classify_thread(detail, addr, pid)
        if worker:
            found.append(worker)
    if len(found) != 1:
        raise ValueError(f'{len(found)} confirmed workers')
    result['worker'] = worker = found[0]
    for obj in worker['wait_objects'][:4]:
        hdr = kd.read('dt nt!_DISPATCHER_HEADER ' + obj['address'] + ' SignalState', 'wait-' + obj['address'])
        obj['signal_state'] = signal_state(hdr)
        if obj['signal_state'] is None:
            raise ValueError('dispatcher SignalState unavailable')


def observe(kd, identity, run, generation=14):
    result = dict(status='incomplete', target_disposition='untouched', run=run, boot=kd.pin,
                  worker=None, queue={'source':'disk ETW'}, started_utc=utc(), errors=[])
    own_stop = False
    try:
        state = kd.state()
        if kd.fatal:
            if state['State'] != 'target_fatal' or not state['FatalCollected']:
                raise ValueError('completed fatal collection required')
            result['target_disposition'] = 'fatal_held'
            save(kd.out / 'fatal-status.json', state)
            source = Path(state.get('FatalFile') or '').name
            if source and (kd.directory / source).is_file():
                shutil.copyfile(kd.directory / source, kd.out / 'fatal.txt')
        else:
            if not identity or not identity.get('csrss_pid'):
                raise ValueError('interactive csrss PID unavailable; keep recording ETW')
            if state['State'] != 'running' or state['FatalPhase'] or state.get('BreakPending'):
                raise ValueError('running idle KD required')
            result['target_disposition'] = 'unconfirmed'
            code, reply = kd.call('kd-break', [], 'break', 5)
            if code or reply['Code'] != 'ok':
                raise RuntimeError('observer-owned break unconfirmed')
            own_stop = True
            result['stopped_utc'] = utc()
        collect(kd, identity, run, result, generation)
        result['status'] = 'captured'
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        result['errors'].append(str(exc))
        result['status'] = 'partial' if result.get('logger_id') else 'incomplete'
    finally:
        if own_stop:
            try:
                state = kd.state()
                if state['State'] != 'break' or state['FatalPhase']:
                    raise RuntimeError('original break unavailable for continue')
                code, reply = kd.call('kd-send', ['-Continue'], 'resume', 5, cleanup=True)
                check_receipt(reply, code, kd.pin[0], resume=True)
                while kd.state()['State'] != 'running':
                    if time.monotonic() >= kd.deadline:
                        raise TimeoutError('running state unconfirmed')
                    time.sleep(.04)
                result['target_disposition'] = 'resumed'
            except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
                result['errors'].append('resume: ' + str(exc))
                result['status'] = 'incomplete'
        result.update(finished_utc=utc(), elapsed_ms=round(1000*(time.monotonic()-kd.started)))
        save(kd.out / 'result.json', result)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--live', required=True, action='store_true')
    ap.add_argument('--generation', type=int, choices=(14, 15), default=14)
    ap.add_argument('--fatal', action='store_true')
    ap.add_argument('--identity', type=Path)
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--kd-dir', default=Path('C:/kd'), type=Path)
    args = ap.parse_args()
    out = args.out.resolve()
    if not re.fullmatch(r'[a-f0-9]{32}', args.run):
        ap.error('invalid run ID')
    if args.fatal and not re.fullmatch(r'[A-Za-z]:[\\/][\w.\\/-]+', str(out), re.ASCII):
        ap.error('resident ETL destination must be a plain KD path')
    identity = load(args.identity) if args.identity else None
    if identity is not None and (identity['run'] != args.run or identity['logger'] != f'ElishFrame{args.generation}-'+args.run or
            type(identity['desktop_session']) is not int or identity['desktop_session'] <= 0 or
            (identity['csrss_pid'] is not None and
             (type(identity['csrss_pid']) is not int or not 0 < identity['csrss_pid'] < 2**32))):
        ap.error('invalid capture identity')
    out.mkdir(parents=True, exist_ok=False)
    result = observe(KD(args.kd_dir, out, args.fatal), identity, args.run, args.generation)
    return 0 if result['status'] == 'captured' else 2


if __name__ == '__main__':
    sys.exit(main())
