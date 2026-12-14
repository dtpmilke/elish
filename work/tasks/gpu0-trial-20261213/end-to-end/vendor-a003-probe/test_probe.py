"""Interpret the exact emitted instruction subset; no target executes."""
from pathlib import Path
import re, struct
import pefile, capstone
D=Path(__file__).resolve().parent
p=pefile.PE(str(D/'qcdx-elish-a003-probe.unsigned.offline.sys'),fast_load=True)
cs=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
ctx=0x5000000
packet=(D/'expected-archive.bin').read_bytes()

def check(entry,ready,chip=0x65a001,family=0x71,rows=0,aux=0,success=1):
    regs={'x20':ctx,'x8':ready,'x19':success}
    mem=bytearray(b'\x7b'*0x3000)
    for off,value,fmt in ((0x15dc,ready,'I'),(0x1130,chip,'I'),(0x1198,family,'I'),(0x15d8,rows,'I'),(0x1868,aux,'Q')):
        struct.pack_into('<'+fmt,mem,off,value)
    before=bytes(mem)
    def arg(v):
        v=v.strip()
        if v[0]=='#':return int(v[1:],0)
        n=regs.get('x'+v[1:],0)
        return n&0xffffffff if v.startswith('w') else n
    def wr(reg,value):
        regs['x'+reg[1:]]=value&(0xffffffff if reg[0]=='w' else 0xffffffffffffffff)
    pc=entry
    equal=False
    limit=350
    in_probe=False
    while limit:
        if in_probe and pc<0x35b000:break
        # A diagnostic exit branches into the old cave, which is the end here.
        if in_probe and 0x35b000<=pc<probe:break
        i,=cs.disasm(p.get_data(pc,4),pc)
        if pc>=probe:in_probe=True
        op=i.mnemonic; s=i.op_str
        parts=s.split(', ')
        nxt=pc+4
        if op=='b':nxt=arg(parts[0])
        elif op in ('b.ne','b.eq'):
            if equal==(op=='b.eq'):nxt=arg(parts[0])
        elif op in ('cbz','cbnz'):
            if (arg(parts[0])==0)==(op=='cbz'):nxt=arg(parts[1])
        elif op=='ldr':
            rr,br,off=re.fullmatch(r'([wx]\d+), \[(x\d+), (#.*?)\]',s).groups()
            wr(rr,struct.unpack_from('<I' if rr[0]=='w' else '<Q',mem,arg(br)-ctx+arg(off))[0])
        elif op in ('mov','movz'):wr(parts[0],arg(parts[1]))
        elif op=='movk':
            shift=arg(parts[2].split()[-1]) if len(parts)==3 else 0
            wr(parts[0],(arg(parts[0])&~(0xffff<<shift)) | arg(parts[1])<<shift)
        elif op=='cmp':equal=arg(parts[0])==arg(parts[1])
        elif op=='adr':wr(parts[0],arg(parts[1]))
        elif op in ('add','subs'):
            rhs=arg(parts[2]) << (arg(parts[3].split()[-1]) if len(parts)==4 else 0)
            val=arg(parts[1])+rhs if op=='add' else arg(parts[1])-rhs
            wr(parts[0],val)
            if op=='subs':equal=not arg(parts[0])
        elif op in ('ldp','stp'):
            rr,rr2,base,inc=re.fullmatch(r'(x\d+), (x\d+), \[(x\d+)\], (#.*?)',s).groups()
            a=arg(base)
            if op=='ldp':
                wr(rr,struct.unpack('<Q',p.get_data(a,8))[0])
                wr(rr2,struct.unpack('<Q',p.get_data(a+8,8))[0])
            else:
                assert ctx+0x15e0<=a<=ctx+0x1850
                struct.pack_into('<QQ',mem,a-ctx,arg(rr),arg(rr2))
            wr(base,a+arg(inc))
        else:raise AssertionError((i.mnemonic,s))
        pc=nxt
        limit-=1
    assert limit and in_probe
    return pc,regs,bytes(mem),before

di,=cs.disasm(p.get_data(0x2bcd98,4),0x2bcd98)
probe=int(di.op_str[1:],16)
a,r,m,b=check(0x2bcd98,0)
assert a==0x2bcda4 and r['x2']==ctx+0x15e0
assert m==b[:0x15e0]+packet+b[0x1860:]
for kwargs in [dict(ready=0,chip=1),dict(ready=0,family=0x70),dict(ready=0,aux=4),dict(ready=0,rows=11)]:
    a,r,m,b=check(0x2bcd98,**kwargs)
    assert 0x35b000<=a<probe and m==b
a,r,m,b=check(0x2bcd98,1)
assert a==0x2bcd9c and m==b
a,r,m,b=check(0x2bce14,0,success=1)
assert a==0x2bd0d4 and r['x19']==0xe1a10100 and m==b
a,r,m,b=check(0x2bce14,1,success=1)
assert a==0x2bce18 and r['x19']==1 and m==b
a,r,m,b=check(0x2bce14,0,success=0)
assert 0x35b000<=a<probe and r['x19']==0 and m==b
print('PASS: nine executed branch cases on emitted bytes; exact 640-byte buffer; guard and stock paths unchanged; marked original cleanup')
