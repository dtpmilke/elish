"""Read only the r9 display-adapter and its worker from the confirmed break."""
import re
from live_kd import known, state, kd

known()
assert state()['State']=='break'

def read(name,command):
    reply=kd('display-'+name,command)['Output']
    print(name,reply[:320],flush=True)
    return reply

def fields(name,fmt,args,count):
    raw=read(name, f'.printf "{fmt}", {args}')
    m=re.search(r'R9D '+r' '.join([r'([0-9a-f]{1,16})']*count)+r'\s*$',raw.strip(),re.I)
    if not m:
        raise ValueError(raw)
    return [int(v,16) for v in m.groups()]

a=0xffff9402f1618000
try:
    aa,d,signal=fields('adapter','R9D %p %p %x',
                       f'poi(0x{a+0x3bb0:x}), poi(0x{a+0x3ba0:x}), dwo(0x{a+0x4044:x})',3)
    assert aa==a and d>>48==0xffff and not d%8
    description=read('mutant',f'dt nt!_KMUTANT 0x{d+0x1098:x}')
    owner_offset=int(re.search(r'\+0x([0-9a-f]+) OwnerThread',description,re.I)[1],16)
    owner,held,free,queued=fields('owner','R9D %p %x %p %p',
        f'poi(0x{d+0x1098+owner_offset:x}), dwo(0x{d+0x1098+4:x}), poi(0x{d+0x1178:x}), poi(0x{d+0x1188:x})',4)
    if owner>>48==0xffff and not owner%8:
        read('worker',f'!thread 0x{owner:x} 16')
    read('power','!poaction')
finally:
    from live_kd import KD
    if state()['State']=='break' and not (KD/'blocked-request.json').exists():
        kd('display-resume','g')
