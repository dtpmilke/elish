"""Replay archived attach text into the real kdwrap using a local pipe peer."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
WRAPPER = HERE.parents[2]/'tools/kd-v3/kdwrap.ps1'
EVIDENCE = json.loads((HERE/'attach-evidence.json').read_bytes())['attempts']


def wait_for(read, timeout=18):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        answer = read()
        if answer:
            return answer
        time.sleep(.05)
    raise TimeoutError('Replay condition timed out')


def peer(folder, case):
    # This process has only local stdin/stdout pipes. It never launches kd.exe.
    print('Waiting to reconnect...', flush=True)
    wait_for(lambda: (folder/'attach').exists())
    initial = list(EVIDENCE[0 if case=='prompt' else 1]['initial_lines'])
    if case=='wrong_opcode':
        initial[-1]=initial[-1].replace('d43e0000','d503201f')
    for line in initial:
        print(line,flush=True)
    if case=='prompt':
        print('kd> ',end='',flush=True)
    slots={}
    for line in sys.stdin:
        if not line.strip('\ufeff\r\n '):
            continue  # kdwrap's initial empty stdin write
        match=re.fullmatch(r'\.if \(@pc == nt!DebugService2\+0x8\) \{ \.echo (__KD_INITIAL_\w+__) \}',line.strip())
        if match:
            (folder/'probe').write_text(line)
            if case in ('responsive','full'):
                print('kd> '+match[1],flush=True)
            elif case=='silent':
                print('kd> '+line.strip(),flush=True)  # Input echo only
                print('kd> __KD_INITIAL_999_old__',flush=True)
        elif case=='full':
            command=line.strip()
            slot=re.fullmatch(r'bu(\d+) (\S+) (".*")',command)
            if slot:
                slots[int(slot[1])]=(slot[2],slot[3])
            elif command=='bl':
                for number,(addr,action) in sorted(slots.items()):
                    print(f'    {number} e Disable Clear u 0001 (0001) ({addr}) {action}',flush=True)
            elif command.startswith('.echo '):
                print('kd> '+command[6:],flush=True)
            elif command=='g':
                assert set(slots)=={14,15,16,17,21,22,23}
                (folder/'go').touch()
        else:
            raise AssertionError(line)


def replay(case):
    with tempfile.TemporaryDirectory(prefix='r19-attach-') as tmp:
        folder=Path(tmp)
        env=dict(os.environ, ELISH_KD_EXE=sys.executable+' -u "'+str(Path(__file__).resolve())+'" --peer "'+tmp+'" '+case)
        env['PSMODULEPATH']=str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/Modules')+os.pathsep+os.environ.get('PSModulePath','')
        proc=subprocess.Popen(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(WRAPPER),
            '-KdDir',tmp,'-KdArgs','offline','-KdProcName','unused_r19_replay_stub','-RivalPattern','^never-match-r19-offline$',
            '-HeartbeatSeconds','1'], env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def status():
            f=folder/'status.json'
            try:
                return json.loads(f.read_bytes()).get('State')
            except (FileNotFoundError, PermissionError, json.JSONDecodeError):
                return None
        try:
            wait_for(lambda: status()=='no_debuggee')
            if case=='full':
                preset=HERE/'kd-03/preset.kd'
                with subprocess.Popen(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                        str(WRAPPER.with_name('kd-prep-boot.ps1')),'-Preset',str(preset),'-KdDir',tmp,
                        '-FirstStopTimeoutSeconds','12'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as prep:
                    ready=prep.stdout.readline()
                    assert 'no_debuggee confirmed' in ready,ready
                    (folder/'attach').touch()
                    out=prep.communicate(timeout=75)[0]
                    assert prep.returncode==0,out
                receipt=json.loads((folder/'prep-report.json').read_bytes())
                assert receipt['Accepted']==11 and receipt['Outcome']=='go_sent'
                wait_for(lambda: (folder/'go').exists())
                return case,'11 commands verified; g received'
            (folder/'attach').touch()
            if case in ('prompt','responsive'):
                wait_for(lambda: status()=='break')
                assert (folder/'probe').exists()==(case=='responsive')
            else:
                wait_for(lambda: status()=='connected')
                if case=='silent':
                    wait_for(lambda: (folder/'probe').exists())
                time.sleep(2)
                assert status()=='connected'
                assert (folder/'probe').exists()==(case=='silent')
            return case,status()
        except Exception as exc:
            log=folder/'out.log'
            raise RuntimeError(f"{case}: {status()}\n{log.read_text(errors='replace')[-1300:] if log.exists() else 'no log'}") from exc
        finally:
            # This is our private Python peer. Terminate the wrapper we created;
            # the peer exits on stdin EOF, or times out waiting for our fixture.
            proc.terminate()
            proc.wait(timeout=5)


if __name__=='__main__':
    if sys.argv[1:2]==['--peer']:
        peer(Path(sys.argv[2]),sys.argv[3])
    else:
        with ThreadPoolExecutor(max_workers=5) as pool:
            for result in pool.map(replay,['prompt','responsive','silent','wrong_opcode','full']):
                print(*result)
