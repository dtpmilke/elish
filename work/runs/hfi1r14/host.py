"""Stage before debug boot, observe that boot, or recover an existing r14 capture."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r13'))
from run import GIT, OPTIONS, PEER, publish

PROBE = HERE.parent / 'hfi1r13/probe/frame-series-arm64.exe'
PROBE_SHA256 = 'adb62a43ea147a180529e6842a34dc914db11871066e085bc65b912afbdd09dd'
SSH = [GIT/'ssh.exe', *OPTIONS, PEER]
SCP = [GIT/'scp.exe', *OPTIONS]


def session(out):
    run = json.loads((out/'session.json').read_text())['run']
    if not re.fullmatch('[0-9a-f]{32}', run):
        raise ValueError('Invalid run ID')
    return run


def remote_package(run, version):
    return f'C:/Program Files/r15-{run}' if version == 15 else f'C:/elish/pkg/r14-{run}'


def target(run, script, extra='', version=14):
    remote = remote_package(run, version)
    return [*SSH, f'powershell -NoProfile -ExecutionPolicy Bypass -File "{remote}/{script}.ps1" -Run {run} {extra}']


def package_files(version):
    source = HERE.parent / f'hfi1r{version}'
    files = [source/'capture.ps1', source/'install.ps1', HERE/'relay.ps1', PROBE]
    if version == 15:
        files.extend([source/'startup.ps1', source/'gate.ps1', source/'etl-proof-arm64.exe'])
    return files


def verify_stage(files, remote):
    expected = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    script = f"$ErrorActionPreference='Stop'\nSet-Location -LiteralPath '{remote}'\n"
    for name, digest in expected.items():
        script += f"if ((Get-FileHash -LiteralPath '{name}').Hash -ne '{digest}') {{throw 'Hash mismatch: {name}'}}\n"
    script += "Write-Output 'PACKAGE_VERIFIED'"
    encoded = base64.b64encode(script.encode('utf-16le')).decode('ascii')
    output = subprocess.check_output([*SSH, f'powershell -NoProfile -EncodedCommand {encoded}'])
    if b'PACKAGE_VERIFIED' not in output.split():
        raise RuntimeError('Missing remote hash verification receipt')
    return expected


def stage(out, version=14):
    digest = hashlib.sha256(PROBE.read_bytes()).hexdigest()
    if digest != PROBE_SHA256:
        raise ValueError('Unverified series probe')
    files = package_files(version)
    for file in files:
        if not file.is_file():
            raise FileNotFoundError(file)
    out.mkdir(parents=True)
    run = uuid.uuid4().hex
    publish(out/'session.json', json.dumps(dict(run=run, probe_sha256=digest)).encode())
    remote = remote_package(run, version)
    create_dir = f"""New-Item -ItemType Directory -ErrorAction Stop '{remote}' | Out-Null"""
    subprocess.run([*SSH, f'powershell -NoProfile -Command "{create_dir}"'], check=True)
    subprocess.run([*SCP, *files,
                    f'{PEER}:{remote[2:]}/'], check=True)
    if version == 15:
        hashes = verify_stage(files, remote)
        publish(out/'package-sha256.json', json.dumps(hashes, indent=2).encode())
    receipt = subprocess.check_output(target(run, 'install', '-ProbeSHA256 ' + digest, version))
    if f'READY_TASK Elish-R{version}-{run} '.encode() not in receipt:
        raise RuntimeError('Missing logon-task receipt')
    publish(out/'installed.txt', receipt)


def record_identity(out, run, payload, version=14):
    identity = json.loads(payload.decode('utf-8-sig'))
    if identity.get('run') != run or identity.get('logger') != f'ElishFrame{version}-{run}' or not identity.get('desktop_session'):
        raise ValueError('Incorrect logon recorder identity')
    if version == 15:
        proof = json.loads((out/'disk-proof.json').read_bytes())
        if (identity.get('boot_utc') != proof['boot_utc'] or identity.get('event_id') != proof['event_id']
                or identity.get('etl') != proof['source_etl'] or identity.get('disk_proof') != 'disk-proof.json'):
            raise ValueError('Startup and disk proof refer to different recordings')
    receipt = out/'started.json'
    if receipt.exists() and json.loads(receipt.read_bytes()) != identity:
        raise ValueError('Recorder identity changed on reconnect')
    publish(receipt, payload)


def snapshot(out, run, kd, fatal=False, version=14):
    dest = out/('fatal' if fatal else 'gap')
    options = ['--generation', str(version), '--live', '--run', run, '--kd-dir', kd, '--out', dest]
    if fatal:
        options.append('--fatal')
    if (out/'started.json').exists():
        options.extend(['--identity', out/'started.json'])
    subprocess.run([sys.executable, HERE/'worker.py', *options], check=False)
    receipt = dest/'result.json'
    return json.loads(receipt.read_text(encoding='utf-8-sig')) if receipt.exists() else {}


def handle(line, out, run, take_snapshot, version=14):
    kind, _, contents = line.partition(' ')
    if kind == 'PROOF' and version == 15:
        payload = base64.b64decode(contents, validate=True)
        proof = json.loads(payload)
        if (proof.get('run') != run or proof.get('logger') != f'ElishFrame15-{run}'
                or proof.get('provider') != '802ec45a-1e99-4b83-9920-87c98277ba9d'
                or not isinstance(proof.get('event_id'), int) or proof['event_id'] <= 0
                or not proof.get('boot_utc') or not proof.get('source_etl')
                or not re.fullmatch(r'[a-fA-F0-9]{64}', proof.get('proof_sha256', ''))):
            raise ValueError('Invalid disk proof')
        dest = out/'disk-proof.json'
        if dest.exists() and dest.read_bytes() != payload:
            raise ValueError('Disk proof changed on reconnect')
        publish(dest, payload)
        return None, None
    if kind == 'NO_SERIES' and version == 15:
        return None, 1
    if kind == 'END':
        if not (out/'started.json').exists():
            raise ValueError('Completion without ETW startup receipt')
        return None, int(contents)
    if kind not in ('STARTED', 'GAP', 'LATE'):
        return None, None
    payload = base64.b64decode(contents, validate=True)
    if kind == 'STARTED':
        record_identity(out, run, payload, version)
        return None, None
    if not (out/'started.json').exists() or not payload.strip():
        raise ValueError('Gap without verified ETW identity or frame marker')
    if (out/'first-gap.txt').exists():
        if (out/'first-gap.txt').read_bytes() != payload:
            raise ValueError('Conflicting first-gap markers')
        # A reconnect can replay the same marker after the debugger has resumed.
        return ('INCOMPLETE' if kind == 'GAP' else None), None
    publish(out/'first-gap.txt', payload)
    if kind == 'LATE':
        return None, None
    receipt = take_snapshot()
    return ('RELEASE' if receipt.get('target_disposition') == 'resumed' else 'INCOMPLETE'), None


def state(kd):
    for attempt in range(20):
        try:
            return json.loads((kd/'status.json').read_text(encoding='utf-8-sig'))
        except (PermissionError, FileNotFoundError, json.JSONDecodeError):
            if attempt == 19:
                raise
            time.sleep(.05)


def boot(s):
    return tuple(s[k] for k in ('BootId', 'WrapperPid', 'WrapperStartTicks', 'KdPid'))


def observe(out, run, kd, version=14):
    if (out/'observer.json').exists():
        raise ValueError('This capture already has an observer; use collect for recovery')
    first = state(kd)
    if first['State'] not in ('running','target_fatal'):
        raise ValueError('Attach after initial debug boot continue')
    pin = boot(first)
    publish(out/'observer.json', json.dumps(dict(boot=pin)).encode())
    deadline = time.monotonic() + (1000 if version == 15 else 600)
    relay = None
    events = queue.Queue()

    def pump(proc):
        try:
            for line in proc.stdout:
                events.put(line.strip())
        finally:
            events.put(None)

    try:
        while time.monotonic() < deadline:
            s = state(kd)
            if boot(s) != pin:
                raise RuntimeError('Debug boot changed')
            if s['State'] == 'target_fatal' or s.get('FatalPhase'):
                if s.get('FatalCollected'):
                    snapshot(out, run, kd, fatal=True, version=version)
                    return 'fatal'
                time.sleep(.15)
                continue
            if relay is None:
                relay = subprocess.Popen(target(run, 'relay', version=version), text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                threading.Thread(target=pump, args=(relay,), daemon=True).start()
            try:
                line = events.get(timeout=.1)
            except queue.Empty:
                continue
            if line is None:
                rc = relay.wait(timeout=10)
                relay.stdout.close()
                relay.stdin.close()
                relay = None
                if rc != 255:
                    raise RuntimeError(f'Relay ended without result, exit {rc}')
                time.sleep(1)
                continue
            with (out/'relay.log').open('a', encoding='utf-8') as stream:
                print(line, file=stream)
            response, code = handle(line, out, run, lambda: snapshot(out, run, kd, version=version), version)
            if response:
                try:
                    relay.stdin.write(response + '\n')
                    relay.stdin.flush()
                except BrokenPipeError:
                    if state(kd)['State'] != 'target_fatal':
                        raise
            if code is not None:
                publish(out/'probe-exit.txt', str(code).encode())
                if relay.wait(timeout=10):
                    raise RuntimeError('Relay failed after reporting completion')
                return 'end'
        raise TimeoutError('Observer window expired')
    finally:
        if relay is not None:
            if relay.poll() is None:
                relay.terminate()
            relay.wait(timeout=10)
            relay.stdout.close()
            relay.stdin.close()


def collect(out, run, version=14):
    # Preserve each acquisition separately (e.g. incomplete live and later offline copy).
    dest = out/('disk-' + uuid.uuid4().hex[:8])
    dest.mkdir()
    path = remote_package(run, version)[2:]
    subprocess.run([*SCP, '-r', f'{PEER}:{path}/result', dest], check=True, timeout=240)
    result = dest/'result'
    proof = result/'disk-proof.json'
    relayed = out/'disk-proof.json'
    if version == 15 and relayed.exists() and not proof.is_file():
        raise ValueError('Collected directory lacks the previously relayed disk proof')
    if version == 15 and proof.is_file():
        evidence = json.loads(proof.read_bytes())
        snapshot = result/'disk-proof.etl'
        if evidence.get('run') != run or evidence.get('logger') != f'ElishFrame15-{run}':
            raise ValueError('Collected proof refers to another recording')
        with snapshot.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != evidence['proof_sha256'].lower() or snapshot.stat().st_size != evidence['proof_bytes']:
            raise ValueError('Collected ETL prefix differs from the verified prefix on the tablet')
        if relayed.exists() and json.loads(relayed.read_bytes()) != evidence:
            raise ValueError('Collected and relayed receipts disagree')
    print(result)


def main(version=14):
    parser = argparse.ArgumentParser(description=f'Stage, observe or recover the r{version} ETW capture.')
    parser.add_argument('--live', required=True, action='store_true')
    parser.add_argument('action', choices=['stage','observe','collect','remove'])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--kd-dir', type=Path, default=Path('C:/kd'))
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == 'stage':
        stage(out, version)
    else:
        run = session(out)
        if args.action == 'collect':
            collect(out, run, version)
        elif args.action == 'remove':
            subprocess.run(target(run, 'install', '-Remove', version), check=True)
        else:
            status = observe(out, run, args.kd_dir, version)
            if status == 'end':
                collect(out, run, version)
                sys.exit(int((out/'probe-exit.txt').read_text()))
            else:
                sys.exit('Windows fatal stop. KD result saved where available.')


if __name__ == '__main__':
    main()
