"""Offline bounded ordering; never calls the inferred cut a hardware head."""
from pathlib import Path
import struct, json, hashlib, collections, sys
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

here=Path(__file__).resolve().parent
root=here.parents[3]
runs=root/'work/runs'
prefix=sys.argv[1] if len(sys.argv)>1 else 'fwt4a-20261118'
def read(name):
    data=(runs/f'{prefix}-{name}.bin').read_bytes()
    print('INPUT',name,len(data),hashlib.sha256(data).hexdigest())
    return data
h=read('H');q=read('hfi-q118');d=read('hfi-qdata');g=read('gmu-log');obj=read('hfi-q120obj')
u32=lambda b,o:struct.unpack_from('<I',b,o)[0]
print('HCOUNTERS',u32(h,0x196c),u32(h,0x1970))
print('LOG_DESCRIPTOR_H')
for o in range(0x1a40,0x1a88,8): print(hex(o),*(f'{x:08x}' for x in struct.unpack_from('<2I',h,o)))
print('Q120OBJ')
for o in range(0,len(obj),16):print(hex(o),*(f'{x:08x}' for x in struct.unpack_from('<4I',obj,o)))
for n in range(3):
    a=struct.unpack_from('<12I',q,n*0x30);rd,wr=a[10:12]
    print('QUEUE',n,'read',hex(rd),'write',hex(wr),'pending',(wr-rd)%a[3])
    if n==0:
        for k in range(0,(wr-rd)%a[3],4):
            i=(rd+k)%a[3];v=struct.unpack_from('<4I',d,i*4)
            print('PENDING',hex(i),*(f'{x:08x}' for x in v))
    if n==1:
        for delta_ack in [12,8,4]:
            i=(rd-delta_ack)%a[3]
            print('Q1_PREVIOUS_SLOT',hex(i),*(f'{v:08x}' for v in struct.unpack_from('<4I',d,0x1000+i*4)))
rows=[(i//16,*struct.unpack_from('<4I',g,i)) for i in range(0,len(g),16)]
assert len(rows)==1024
print('NONZERO',sum(any(x[1:]) for x in rows))
print('TYPES',dict(sorted(collections.Counter(x[1] for x in rows).items())))
def delta(i):return (rows[(i+1)%1024][2]-rows[i][2])&0xffffffff
back=[(i,(i+1)%1024,delta(i)) for i in range(1024) if delta(i)>=0x80000000]
print('BACK_EDGES_MOD_HALF',[(a,b,hex(c)) for a,b,c in back])
print('LARGEST_MODULAR_EDGES',[(i,(i+1)%1024,hex(delta(i)),delta(i)/19200000) for i in sorted(range(1024),key=delta,reverse=True)[:10]])
if len(back)==1:
    cut=back[0][1];ordered=rows[cut:]+rows[:cut]
    elapsed=sum((ordered[i+1][2]-ordered[i][2])&0xffffffff for i in range(1023))
    print('INFERRED_CYCLIC_CUT_NOT_RUNTIME_HEAD',cut,'elapsed_ticks',hex(elapsed),'seconds',elapsed/19200000)
    print('INFERRED_FIRST_LAST',ordered[0],ordered[-1])
    for title,selected in [('BOOT',[x for x in ordered if x[1]==0x21 and x[4]==0xabababa0]),('HFI_RX',[x for x in ordered if x[1]==0x21 and x[3]==2]),('RSC',[x for x in ordered if x[1]==0x23 and x[3]&0xff==0x0d]),('TAIL',ordered[-32:])]:
        print(title,'COUNT',len(selected))
        for x in (selected if title!='HFI_RX' else selected[-16:]):print(x[0],*(f'{v:08x}' for v in x[1:]))
else:
    print('NO_UNIQUE_CUT_UNDER_HALF_RANGE_MODEL')
print('PHYSICAL_BOOT_MARKERS',[(x[0],hex(x[2])) for x in rows if x[1]==0x21 and x[4]==0xabababa0])
print('PHYSICAL_HFI_RX_LAST20',[(x[0],hex(x[2]),hex(x[4])) for x in rows if x[1]==0x21 and x[3]==2][-20:])
print('PHYSICAL_FIRST90')
for x in rows[:90]:print(x[0],*(f'{v:08x}' for v in x[1:]))
print('ALL_HFI_RX_PHYSICAL',[(x[0],hex(x[2]),hex(x[4]>>20),hex(x[4]&0xfffff)) for x in rows if x[1]==0x21 and x[3]==2])
print('TOTAL_CYCLIC_DELTA',sum(delta(i) for i in range(1024)),sum(delta(i) for i in range(1024))/19200000)
print('CANDIDATE_CUT78_NOT_RUNTIME_HEAD')
candidate=rows[78:]+rows[:78]
print('candidate_span_seconds',sum((candidate[i+1][2]-candidate[i][2])&0xffffffff for i in range(1023))/19200000)
for title,selected in [('candidate_boot',[x for x in candidate if x[1]==0x21 and x[4]==0xabababa0]),('candidate_last_rsc',[x for x in candidate if x[1]==0x23 and x[3]&0xff==0xd][-12:]),('candidate_tail',candidate[-14:])]:
    print(title)
    for x in selected:print(x[0],*(f'{v:08x}' for v in x[1:]))
# Check actual p1x (not an old disassembly) log descriptor initialization.
driver=(root/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys').read_bytes()
assert hashlib.sha256(driver).hexdigest()=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce'
pe=pefile.PE(data=driver); md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
print('P1X_LOG_DESCRIPTOR_INIT')
start,end=0x2bc520,0x2bc648;o=pe.get_offset_from_rva(start)
for i in md.disasm(driver[o:o+end-start],start):print(f'{i.address:#x}: {i.mnemonic} {i.op_str}')
