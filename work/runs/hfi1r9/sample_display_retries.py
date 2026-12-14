"""Compare two live retry-counter samples across normal execution, read-only."""
import json
import re
import subprocess
import time
from live_kd import KD, PS, known, state, kd
from inspect_worker_wait import read, vals


def sample():
    pin=known()
    assert state()['State']=='running'
    p=subprocess.run([PS,'-NoProfile','-File','C:/elish-pc/tools/kd-v3/kd-break.ps1','-TimeoutSeconds','25'],
                     capture_output=True,timeout=40,check=True)
    assert json.loads(p.stdout.decode('utf-8-sig'))['ExitCode']==0 and state()['State']=='break'
    try:
        owner,=vals('retry-owner',0xffff9402f1896098+0x28,1)
        assert owner==0xffff9402f1436080
        stack=read('retry-stack',f'!thread {owner:x} 16')
        m=re.search(r'(?m)^([\da-f`]+)\s+[^\n]+ : qcdxkm8250\+0xf4154\s*$',stack,re.I)
        if not m:
            print('outside retry wait',flush=True)
            return
        sp=int(m[1].replace('`',''),16)
        args=vals('retry-locals',sp+0x10,0x12)
        cfg=args[(0x68-0x10)//8]
        assert cfg>>48==0xffff
        result=read('retry-value',f'.printf "R9RETRY remaining=%x limit=%x handle=%p cfg=%p", dwo(0x{sp+0x18:x}), dwo(0x{cfg+0x1d4:x}), poi(0x{sp+0x90:x}), poi(0x{sp+0x68:x})')
        print(result,flush=True)
    finally:
        if known()==pin and state()['State']=='break' and not (KD/'blocked-request.json').exists():
            kd('retry-resume','g')


if __name__=='__main__':
    sample()
    time.sleep(2)
    sample()
