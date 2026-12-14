"""Read the display worker's current wait frames and event tables in the pinned r9 boot."""
import json
import re
import subprocess
from pathlib import Path
from live_kd import KD, PS, known, state, kd


def read(label, cmd):
    raw = kd('worker-'+label,cmd)['Output']
    print(label,raw[:140],flush=True)
    return raw


def vals(label, address, n):
    raw = read(label,f'dq 0x{address:x} L0x{n:x}')
    values = []
    for line in raw.replace('`','').splitlines():
        m=re.search(r'(?:^|kd>\s*)([0-9a-f]{16})\s+((?:[0-9a-f]{16}\s*)+)$',line.strip(),re.I)
        if m:
            assert int(m[1],16)==address+len(values)*8
            values.extend(int(v,16) for v in m[2].split())
    assert len(values)==n, raw
    return values


def main():
    pin=known()
    assert state()['State']=='running'
    r=subprocess.run([PS,'-NoProfile','-File','C:/elish-pc/tools/kd-v3/kd-break.ps1','-TimeoutSeconds','25'],
                     capture_output=True,timeout=40,check=True)
    assert json.loads(r.stdout.decode('utf-8-sig'))['ExitCode']==0 and state()['State']=='break'
    try:
        owner,=vals('owner',0xffff9402f1895000+0x1098+0x28,1)
        assert owner==0xffff9402f1436080
        stack=read('stack',f'!thread {owner:x} 16')
        m=re.search(r'(?m)^([\da-f`]+)\s+[^\n]+ : qcdxkm8250\+0xdb85c\s*$',stack,re.I)
        assert m, 'worker outside wait routine'
        sp=int(m[1].replace('`',''),16)
        q=vals('frame-memory',sp,10)
        ev=q[3]
        assert f'{ev:016x}  SynchronizationEvent' in stack
        read('event-header',f'dt nt!_DISPATCHER_HEADER {ev:x}')
        read('event-wrapper',f'dq {ev:x} L0xc')
        read('thread-reg-context',f'.thread 0x{owner:x}')
        backtrace=read('frame-numbers','kn')
        for suffix in ('db85c','1058f8','f4154'):
            match=re.search(r'(?m)^\s*([\da-f]+)\s+[^\n]*qcdxkm8250\+0x'+suffix+r'\b',backtrace,re.I)
            if match:
                read('regs-'+suffix,f'.frame /r {match[1]}')
        base=pin['base']
        table=vals('controllers',base+0x21e380,11)
        for i,ptr in enumerate(table):
            if ptr and ptr>>48==0xffff:
                vals(f'controller-{i}',ptr+0xb30,6)
        helpers=vals('helper-table',base+0x1d3e00,8)
        for i,ptr in enumerate(helpers):
            if ptr and ptr>>48==0xffff:
                vals(f'helper-{i}',ptr+0x68,1)
    finally:
        if known()==pin and state()['State']=='break' and not (KD/'blocked-request.json').exists():
            kd('worker-resume','g')


if __name__=='__main__':
    main()
