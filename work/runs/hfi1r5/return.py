from pathlib import Path
import json,subprocess as sp,time
R=Path(__file__).resolve().parent
T=Path('C:/elish-pc/work/tasks/gmu-fwt1-20261117')
def remote(action):
    p=sp.run(['C:/Program Files/Git/bin/bash.exe','-lc','bash C:/elish-pc/work/tasks/gmu-fwt1-20261117/remote-early1.sh '+action],capture_output=True)
    with (R/('return-'+action+'.log')).open('ab') as f:f.write(p.stdout+p.stderr)
    print(action,p.returncode,p.stdout[-400:],flush=True)
    return p
end=time.monotonic()+360
while True:
    p=remote('cancel')
    if p.returncode==0:break
    if b'Connection timed out' not in p.stderr and b'Connection refused' not in p.stderr:raise RuntimeError('cancel uncertain')
    if time.monotonic()>end:raise TimeoutError()
    time.sleep(8)
assert all(x in p.stdout for x in [b'Start=4',b'FLUSH: ok',b'STARTOVERRIDE: absent'])
p=remote('state')
assert b'ARMED=False' in p.stdout and b'START=4' in p.stdout and b'OVERRIDE=False' in p.stdout
assert remote('end').returncode==0
p=sp.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(T/'wait-android-fwt4.ps1'),'-Seconds','180'],capture_output=True)
(R/'android-final.log').write_bytes(p.stdout)
print(p.stdout,flush=True)
assert p.returncode==0 and b'ANDROID_BOOT_COMPLETED=1' in p.stdout


