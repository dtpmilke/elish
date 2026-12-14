"""Read-only KD queries for the captured r9 0x9f fatal stop; keep the target halted."""
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid
from live_kd import KD, LIVE, PS, known, state

def pinned():
    known()
    s=state()
    if (s['FatalFile']!='fatal-20261119-114249-boot1.txt' or not s['FatalCollected']
            or s['State']!='target_fatal' or (KD/'blocked-request.json').exists()):
        raise RuntimeError('r9 fatal stop unavailable')

def query(cmd):
    pinned()
    if not re.fullmatch(r'(?:!thread|!irp|!stacks|!locks|!object|!process|!poaction|!devstack|dt|dq|dd|db|du|u|uf|x|ln|kn|\.frame|\.thread|\.bugcheck)(?: [\w!+/.:?*\s`-]+)?',cmd):
        raise ValueError(cmd)
    folder=LIVE/'coresync'
    folder.mkdir(exist_ok=True)
    stem=folder/(re.sub(r'[^A-Za-z0-9_-]+','-',cmd).strip('-')[:90]+'-'+uuid.uuid4().hex[:6])
    script=stem.with_suffix('.kd')
    script.write_text(cmd+'\n',encoding='ascii')
    p=subprocess.run([PS,'-NoProfile','-File','C:/elish-pc/tools/kd-v3/kd-send.ps1','-CommandFile',str(script),
                      '-NoNormalize','-TimeoutSeconds','65'],capture_output=True,timeout=100)
    rec=json.loads(p.stdout.decode('utf-8-sig'))
    if isinstance(rec,list):rec,=rec
    stem.with_suffix('.json').write_text(json.dumps(rec,indent=2))
    if rec['Ack']!=f"__KD_ACK_{rec['RequestId']}_END__" or rec['TargetState']!='target_fatal' or rec['BootId']!=1:
        raise RuntimeError(rec)
    pinned()
    start=rec['LogPos'].split(':'); end=rec['LogPosEnd'].split(':')
    assert start[0]==end[0]=='101' and start[2]==end[2]
    with (KD/'out.log').open('rb') as f:
        f.seek(int(start[1]))
        raw=f.read(int(end[1])-int(start[1]))
    stem.with_suffix('.txt').write_bytes(raw)
    print(stem.name,rec['ExitCode'],rec['Output'][:450],flush=True)

if __name__=='__main__':
    for command in sys.argv[1:]:query(command)
