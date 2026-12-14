import struct, sys, os, re
sys.path.append('C:/Users/localuser/AppData/Roaming/Python/Python313/site-packages')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import *
P='C:/elish-pc/work/dev/p1k/qcdxkm8250-s4a-p1k.unsigned.sys'
B=open(P,'rb').read()
pe=struct.unpack_from('<I',B,0x3c)[0]
nsec=struct.unpack_from('<H',B,pe+6)[0]; osz=struct.unpack_from('<H',B,pe+20)[0]
IMGBASE=struct.unpack_from('<Q',B,pe+24+24)[0]
SECS=[]
for i in range(nsec):
    s=pe+24+osz+40*i
    name=B[s:s+8].rstrip(b'\0').decode()
    vsz,va,rsz,rp=struct.unpack_from('<IIII',B,s+8)
    ch=struct.unpack_from('<I',B,s+36)[0]
    SECS.append((name,va,vsz,rsz,rp,ch))
def sec_of(rva):
    for n,va,vsz,rsz,rp,ch in SECS:
        if va<=rva<va+max(vsz,rsz): return n
    return None
def r2o(rva):
    for n,va,vsz,rsz,rp,ch in SECS:
        if va<=rva<va+min(vsz,rsz): return rp+rva-va
    raise ValueError(hex(rva))
def rd(rva,n): 
    o=r2o(rva); return B[o:o+n]
def u32(rva): return struct.unpack('<I',rd(rva,4))[0]
def u64(rva): return struct.unpack('<Q',rd(rva,8))[0]
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
def dis(start,end=None,n=None):
    if end is None: end=start+4*n
    code=rd(start,end-start)
    return list(md.disasm(code,start))
def fmt(i): return '%x: %08x  %s %s'%(i.address,struct.unpack('<I',i.bytes)[0],i.mnemonic,i.op_str)
def show(start,end=None,n=None):
    for i in dis(start,end,n): print(fmt(i))

# .pdata function table
def build_funcs():
    pd=[s for s in SECS if s[0]=='.pdata'][0]
    off=pd[4]; n=pd[2]//8
    fs=[]
    for k in range(n):
        beg,unw=struct.unpack_from('<II',B,off+8*k)
        if beg==0: continue
        flag=unw&3
        if flag in(1,2):
            ln=((unw>>2)&0x7ff)*4
        else:
            try:
                x=struct.unpack_from('<I',B,r2o(unw))[0]
                ln=(x&0x3ffff)*4
            except Exception: ln=0
        fs.append((beg,ln))
    fs.sort()
    return fs
FUNCS=build_funcs()
import bisect
FS=[f[0] for f in FUNCS]
def func_of(rva):
    i=bisect.bisect_right(FS,rva)-1
    if i<0: return None
    b,l=FUNCS[i]
    return b if rva<b+max(l,4) else (b)  # approx
def fend(b):
    i=bisect.bisect_left(FS,b)
    if i<len(FS) and FS[i]==b:
        return b+FUNCS[i][1]
    return None

import pickle
_P=pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'scan.pkl'),'rb')) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),'scan.pkl')) else None
if _P: INS,BL,TB=_P
def sh(start,end):
    a=start
    while a<end:
        if a in INS:
            m,o,w=INS[a]; print('%x: %08x  %s %s'%(a,w,m,o))
        a+=4

XR=pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'xr.pkl'),'rb'))
def xrefs(lo,hi=None):
    hi=hi or lo+1
    out=[]
    for t in sorted(XR):
        if lo<=t<hi:
            for a,k in XR[t]: out.append((t,a,k))
    return out
def fn(a):
    f=func_of(a); return f
def callers(t):
    return sorted(BL.get(t,[]))

PR=pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'pr.pkl'),'rb'))
# function starts: pdata + bl targets
ALLF=set(FS)|set(BL.keys())|{t for t,l in XR.items() if sec_of(t) in ('.text','PAGE') and t%4==0 and any(k=='add' for a,k in l)}|{0xe2730,0xe2790,0xf84b0,0x128bf8,0xe2610}
ALLFS=sorted(ALLF)
def fstart(a):
    i=bisect.bisect_right(ALLFS,a)-1
    return ALLFS[i] if i>=0 else None
def callers_all(t):
    """return list of (kind, addr, funcstart)"""
    out=[]
    for a in BL.get(t,[]): out.append(('bl',a,fstart(a)))
    for a in TB.get(t,[]):
        if fstart(a)!=t: out.append(('b',a,fstart(a)))
    for a,k in XR.get(t,[]): out.append(('adr-'+k,a,fstart(a)))
    for loc in PR.get(t,[]): out.append(('ptr',loc,None))
    return out
def tree(t,depth=3,ind=0,seen=None):
    seen=seen if seen is not None else set()
    cs=callers_all(t)
    for k,a,f in cs:
        line=' '*ind+'%s@%x'%(k,a)+('  in f_%x (%s)'%(f,sec_of(f)) if f else '')
        print(line)
        if f and f not in seen and depth>0:
            seen.add(f); tree(f,depth-1,ind+3,seen)

WRAP={0x9ef70:'W+20(power e2490)',0x9e570:'W+40(e2610)',0x9e640:'W+48(modeset e26c0->f3668)',0x9e880:'W+58(e2790)',0x9eb60:'W+28',0x9f760:'W+30(e2f30)',0x9ea68:'W+38(e28f0)',0x9f2b8:'W+10',0x9f378:'W+18(f2d50)',0x9f060:'W+60(e2bd0)',0x9f0f8:'W+68',0x9f188:'W+78(f4cd0)',0x9f220:'W+80',0x9f4c8:'W+98(e4310->f59a8)',0xe11a8:'DispStage(e11a8)',0x9fb98:'W9fb98',0x9faa0:'W9faa0'}
def calls(f,end=None):
    end=end or fend(f) or f+0x800
    out=[]
    a=f
    while a<end:
        m,o,w=INS.get(a,('','',0))
        if m=='bl': out.append((a,'bl',int(o.lstrip('#'),16)))
        elif m=='blr': out.append((a,'blr',o))
        elif m=='b':
            t=int(o.lstrip('#'),16)
            if not(f<=t<end): out.append((a,'b',t))
        a+=4
    return out
def prcalls(f,skip=(0x2000,0x2020,0x10920,0x10960,0xdab38,0xdad80,0xdaca8,0x103e58,0x2080)):
    for a,k,t in calls(f):
        if isinstance(t,int) and t in skip: continue
        print('  %x %s %s %s'%(a,k,hex(t) if isinstance(t,int) else t, WRAP.get(t,'') if isinstance(t,int) else ''))
