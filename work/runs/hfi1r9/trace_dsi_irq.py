"""Bounded, register-only tracing on the pinned r9 boot."""
import json
import re
import subprocess
import time
import uuid
from live_kd import KD, LIVE, PS, kd, known, rows, state

def stop():
    result = subprocess.run([PS, '-NoProfile', '-File', 'C:/elish-pc/tools/kd-v3/kd-break.ps1',
                             '-TimeoutSeconds', '25'], capture_output=True, timeout=40, check=True)
    assert json.loads(result.stdout.decode('utf-8-sig'))['ExitCode'] == 0
    assert state()['State'] == 'break'

def run(top=False):
    tag = 'D9' + uuid.uuid4().hex[:6]
    pin = known()
    base = pin['base']
    sites = [
        ('ENABLE',0x100c14,'port=%x raw=%x classes=%x','@w20,@w11,@w13'),
        ('TRIGGER',0xf40f8,'port=%x flags=%x index=%x','@w23,@w19,@w26'),
        ('WAIT',0xf4154,'handle=%p result=%x left=%x','@x20,@w0,dwo(@sp+0x18)'),
        ('DISABLE',0x1272e0,'port=%x raw=%x classes=%x','@w0,@w10,@w1'),
        ('ISRREAD',0x101574,'port=%x raw=%x enables=%x','@w0,@w11,@w12'),
        ('CALLBACK',0xf4e84,'display=%x mask=%x','@w0,@w1'),
        ('EVENT',0x101160,'handle=%p class=%x obj=%p','@x25,@w19,@x0'),
        ('SET',0xda12c,'obj=%p callee=%p','@x0,@x8'),
        ('SETALT',0xd9c8c,'obj=%p callee=%p','@x0,@x8'),
    ]
    if top:
        sites = [
            ('TOP',0x14100,'adapter=%p msg=%x lr=%p','@x0,@w1,@lr'),
            ('SUMMARY',0x141b8,'adapter=%p bits=%x','@x20,@w14'),
            ('SUBISR',0x14248,'slot=%x callee=%p','@w22,@x19'),
            ('DPC',0x14d30,'adapter=%p','@x0'),
            ('DSICB',0xf4b40,'display=%x lr=%p','@w0,@lr'),
            ('READ',0x101574,'port=%x raw=%x enables=%x','@w0,@w11,@w12'),
            ('NOTIFY',0xf4e84,'display=%x mask=%x','@w0,@w1'),
            ('SET',0xda12c,'obj=%p callee=%p','@x0,@x8'),
            ('WAIT',0xf4154,'handle=%p result=%x left=%x','@x20,@w0,dwo(@sp+0x18)'),
        ]
    assert state()['State']=='running' and not (KD/'blocked-request.json').exists()
    stop()
    marked={}
    try:
        proof=kd('dsi-identity',f'.printf "DSIIDENT %p %p %p", poi(0xffff9402f18960c0),poi(poi(0x{base+0x21e388:x})+0xb58),poi(0x{base+0x1c6fb0:x})')['Output'].lower()
        print(proof,flush=True)
        assert 'ffff9402f1436080 ffff9402f9a8e730' in proof
        listing=kd('dsi-before','bl')['Output']
        assert not rows(listing),listing
        for n,(name,rva,fmt,args) in enumerate(sites,21):
            marker=f'{tag}-{name}'
            text=f'.printf "{marker} {fmt}", {args}; .echo; gc'
            marked[n]=(marker,base+rva)
            kd('dsi-install',f'bp{n} 0x{base+rva:x} "'+text.replace('"',r'\"')+'"')
        listing=rows(kd('dsi-armed','bl')['Output'])
        def owned(n,row):
            marker,addr=marked[n]
            return marker in row and f'{addr:x}' in row.replace('`','').lower()
        assert all(n in listing and owned(n,listing[n][1]) for n in marked),listing
        log=KD/'out.log'
        start=log.stat().st_size
        kd('dsi-start','g')
        time.sleep(10)
        if state()['State']=='running':
            stop()
        assert known()==pin and state()['State']=='break'
        with log.open('rb') as file:
            file.seek(start)
            raw=file.read()
        (LIVE/(tag+'.log')).write_bytes(raw)
        print(tag,len(raw),raw[-500:],flush=True)
    finally:
        if known()==pin and state()['State']=='break' and not (KD/'blocked-request.json').exists():
            listing=rows(kd('dsi-clean-inventory','bl')['Output'])
            for n,(marker,addr) in marked.items():
                if n in listing and marker in listing[n][1] and f'{addr:x}' in listing[n][1].lower().replace('`',''):
                    kd('dsi-remove',f'bc {n}')
            final=kd('dsi-final-inventory','bl')['Output']
            print('final inventory',final,flush=True)
            kd('dsi-resume','g')
if __name__=='__main__':
    import sys
    run('--top' in sys.argv)

