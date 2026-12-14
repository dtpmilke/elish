"""Validate the historical 0x101 case using offline KD virtual reads and the pinned bitmap dump."""
from pathlib import Path
from hashlib import sha256
import mmap, re, struct

here=Path(__file__).resolve().parent
old=here.parent/'gpu-wddm-from-scratch-20261206/render-only-arm64/qcpep-icb-ab'
def check(ok,label):
    if not ok: raise ValueError(label)
memory={}
for name in ('guard','queue','packets'):
    lines=(here/(name+'.log')).read_text().splitlines()
    for line in lines[lines.index('STARTREAD')+1:lines.index('ENDREAD')]:
        if not re.match(r'^ffff[0-9a-f]{4}`',line):continue
        addr,*values=line.replace('`','').split()
        addr=int(addr,16)
        for value in values:
            check(len(value) in (8,16),'width')
            for byte in int(value,16).to_bytes(len(value)//2,'little'):
                check(memory.setdefault(addr,byte)==byte,'KD reads disagree')
                addr+=1
def data(addr,n):return bytes(memory[addr+i] for i in range(n))
def read(addr,n=4):return int.from_bytes(data(addr,n),'little')
def ptr(addr):return read(addr,8)
with (old/'bugcheck-guarded-101-ffff8080a4492980.dmp').open('rb') as file, mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as dump:
    check(sha256(dump).hexdigest()=='16e92cf5b05456c2aa402905fb0adc84db9875bc558ffe9da9d7be02c2ed5b91','dump')
    candidate=0xd136000
    H=struct.unpack_from('<Q',dump,candidate+0x15a0)[0]-0x15b0
    check(H==struct.unpack_from('<Q',dump,candidate+0x1a58)[0]-0x1a68,'H anchors')
    check(ptr(H+0x15a0)==H+0x15b0 and data(H+0xea0,12)==b'GpuInternal\0','virtual H')
    check(data(H+0x15c0,672)==dump[candidate+0x15c0:candidate+0x1860],'H bytes')
    obj=ptr(H+0x1580)
    table=ptr(obj+0xc8)
    check(table==ptr(obj+0x108) and ptr(obj+0x118)==table+24,'Q pointers')
    check(ptr(obj+0xf8)==0x60005000 and read(obj+0xc0)==0x30b8,'queue region')
    check(data(table,176+232*4)==dump[0xb264000:0xb264000+176+232*4],'raw Q0')
    check(data(table+0x10b0,80)==dump[0xb2650b0:0xb265100],'raw Q1')
check(read(H+0x15dc)==1 and read(H+0x15c8)==1,'ready, cold initialization')
check(ptr(H+0x15c0)==0x60009000 and read(H+0x1588)==0x1000,'last GMU buffer')
check(ptr(H+0x1a78)==0x60001000 and read(H+0x1a40)==0x4000,'GMU buffer')
check(read(H+0x1080)&0x1000,'bit 12')
print('H+15C8=1 H+15DC=1 H+15C0=60009000, queue allocation 60005000')
for i,words in enumerate([232,20]):
    desc=table+24+i*48
    check(read(desc+4)==0x600050b0+i*4096 and read(desc+12)==1024,'queue')
    check(read(desc+40)==read(desc+44)==words,'cursors')
q0=table+176
check(data(q0,640)==data(H+0x15e0,640),'full table')
offset=0
for seq in range(5):
    cmd=read(q0+offset*4)
    length=(cmd>>8)&255
    ack=q0+4096+seq*16
    check(cmd>>20==seq and 0<length<=232-offset,'request')
    check(read(ack)==(seq<<20 | 0x10300 | (cmd&255)) and read(ack+4)==cmd and read(ack+8)==0,'response')
    print('seq',seq,'header',hex(cmd),'length',length,'status',read(ack+8))
    offset+=(length+3)&~3
check(offset==232,'complete commands')
print('PASS: five acknowledged packets in guarded 101 dump only')
