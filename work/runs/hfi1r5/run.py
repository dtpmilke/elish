import json,subprocess as sp,time,sys,os
from pathlib import Path
R=Path(__file__).resolve().parent
T=Path('C:/elish-pc/work/tasks/gmu-fwt1-20261117')
A=T/'hfi-kd-adapter'
K=Path('C:/kd')
ps=['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File']
send=ps+['C:/elish-pc/tools/kd-v3/kd-send.ps1']
ssh=['C:/Program Files/Git/bin/bash.exe','-lc']
os.environ['PSModulePath']=r'C:\Windows\System32\WindowsPowerShell\v1.0\Modules'
def run(name,args,allowed=(0,)):
    p=sp.run(list(map(str,args)),capture_output=True)
    out=p.stdout.decode('utf-8','replace')
    (R/name).write_bytes(p.stdout)
    (R/(name+'.err')).write_bytes(p.stderr)
    print(name,p.returncode,out[-350:],flush=True)
    if p.returncode not in allowed:raise RuntimeError(name)
    return out
def wait(check,seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            if check():return
        except (FileNotFoundError,json.JSONDecodeError):
            pass
        time.sleep(.5)
    raise TimeoutError()
def state():return json.loads((K/'status.json').read_text(encoding='utf-8-sig'))
def remote(action):return ssh+['bash C:/elish-pc/work/tasks/gmu-fwt1-20261117/remote-early1.sh '+action]
def main():
    wait(lambda:sp.run(ssh+['ssh -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=4 -o BatchMode=yes -i C:/elish-pc/secrets/elish_ed25519 user@192.0.2.1 whoami'],capture_output=True).returncode==0,240)
    s=run('baseline',remote('state'))
    assert all(x in s for x in ['SERVICE_GATE_OK_P1X','BATTERY_GUARD=0','BUILD=26100.4349'])
    old=state()['WrapperPid']
    prep=sp.Popen(ps+[str(T/'kd-initial-review/kd-prep-boot.candidate.ps1'),'-Preset',str(A/'preset-hfi-entry.kd'),'-Fresh','-NoGo','-FirstStopTimeoutSeconds','240'],stdout=(R/'prep.log').open('wb'),stderr=sp.STDOUT)
    wait(lambda:state()['WrapperPid']!=old and state()['State']=='no_debuggee',60)
    run('arm.log',ps+[T/'arm-boot-fast.ps1','-Tag','hfi1r5'])
    assert prep.wait(180)==0
    prepinfo=json.loads((K/'prep-report.json').read_text(encoding='utf-8-sig'))
    assert prepinfo['Outcome']=='ready_no_go' and prepinfo['Accepted']==3 and prepinfo['Rejected']==0
    g=json.loads(run('entry-go.json',send+['-Continue'],(3,)))
    pos=int(g['LogPos'].split(':')[1])
    wait(lambda:state()['State']=='break' and b'[HFI-ENTRY-STOP]' in (K/'out.log').read_bytes()[pos:],240)
    run('runtime-probe.json',ps+[A/'runtime_probe.ps1','-KdDir',K,'-Library','C:/elish-pc/tools/kd-v3/kdv3-lib.ps1'])
    run('pins.log',[sys.executable,R/'make-runtime.py'])
    cli=[sys.executable,str(A/'adapter_cli.py')]
    args=['--manifest',str(R/'runtime.json'),'--execute']
    run('bootstrap.json',cli+['bootstrap']+args+['--journal-dir',R/'bootstrap'])
    owner=R/'ownership.json'
    ctrl=sp.Popen(cli+['control']+args+['--journal-dir',str(R/'control'),'--ownership-record',str(owner)],stdout=(R/'control-result.json').open('wb'),stderr=(R/'control.err').open('wb'))
    def installed():
        if ctrl.poll() is not None:return True
        if not owner.exists():return False
        data=json.loads(owner.read_text())
        return data['state']=='installed' and bool(data.get('real_event_baseline'))
    wait(installed,95)
    if ctrl.poll() is None:run('hfi-go.json',send+['-Continue'],(3,))
    ctrl.wait(100)
    outcome=json.loads((R/'control-result.json').read_text())
    print(outcome,flush=True)
    if outcome['status']=='HIT_CAPTURE_REQUIRED':run('capture.json',[sys.executable,R/'capture-live.py'])
main()


