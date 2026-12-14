import sys,pickle,re; sys.path.insert(0,'.')
from pex import *
# data xrefs via adrp tracking. XR: target addr -> list of (insn addr, kind)
XR={}
def regn(s): return s
rx_adrp=re.compile(r'^(x\d+), #0x([0-9a-f]+)$')
rx_add=re.compile(r'^(x\d+|sp), (x\d+|sp), #0x([0-9a-f]+)(, lsl #(\d+))?$')
rx_mem=re.compile(r'^(\w+), \[(x\d+)(, #(-?0x[0-9a-f]+|-?\d+))?\]!?$')
rx_mem2=re.compile(r'^(\w+), (\w+), \[(x\d+)(, #(-?0x[0-9a-f]+|-?\d+))?\]!?$')
addrs=sorted(INS)
st={}  # reg -> (val, age)
for a in addrs:
    m,o,w=INS[a]
    # expire
    if m=='adrp':
        mm=rx_adrp.match(o)
        if mm: st[mm.group(1)]=[int(mm.group(2),16),0]
        continue
    # age
    for r in list(st):
        st[r][1]+=1
        if st[r][1]>40: del st[r]
    if m=='add':
        mm=rx_add.match(o)
        if mm and mm.group(2) in st:
            imm=int(mm.group(3),16)<<(int(mm.group(5)) if mm.group(5) else 0)
            v=st[mm.group(2)][0]+imm
            XR.setdefault(v,[]).append((a,'add'))
            st[mm.group(1)]=[v,0]; continue
    if m in('ldr','str','ldrb','strb','ldrh','strh','ldrsw','ldrsb','ldrsh'):
        mm=rx_mem.match(o)
        if mm and mm.group(2) in st:
            imm=int(mm.group(4),0) if mm.group(4) else 0
            XR.setdefault(st[mm.group(2)][0]+imm,[]).append((a,m)); 
    elif m in('ldp','stp'):
        mm=rx_mem2.match(o)
        if mm and mm.group(3) in st:
            imm=int(mm.group(5),0) if mm.group(5) else 0
            XR.setdefault(st[mm.group(3)][0]+imm,[]).append((a,m))
    # invalidate dest reg of other writes
    mm=re.match(r'^(x\d+),',o)
    if mm and m not in('str','stp','cmp','cmn','tst','b','cbz','cbnz','tbz','tbnz','ccmp') and mm.group(1) in st and m not in('add','ldr') :
        del st[mm.group(1)]
    if m=='ldr':
        mm=re.match(r'^(x\d+),',o)
        if mm and mm.group(1) in st:
            # ldr overwrites base maybe; only delete if dest is not the same used
            del st[mm.group(1)]
    if m in('bl','blr','ret'):
        for r in ('x0','x1','x2','x3','x4','x5','x6','x7','x8','x9','x10','x11','x12','x13','x14','x15','x16','x17'):
            st.pop(r,None)
pickle.dump(XR,open('xr.pkl','wb'))
print(len(XR))
