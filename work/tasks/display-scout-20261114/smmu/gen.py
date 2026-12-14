# generic ARM64 PE helper (capstone), read-only. usage: from gen import load
import struct, sys, os, bisect, re
sys.path.append('C:/Users/localuser/AppData/Roaming/Python/Python313/site-packages')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
class PE:
    def __init__(s,path):
        s.path=path; B=s.B=open(path,'rb').read()
        pe=struct.unpack_from('<I',B,0x3c)[0]
        n=struct.unpack_from('<H',B,pe+6)[0]; osz=struct.unpack_from('<H',B,pe+20)[0]
        s.base=struct.unpack_from('<Q',B,pe+48)[0]
        s.secs=[]
        for i in range(n):
            o=pe+24+osz+40*i
            name=B[o:o+8].rstrip(b'\0').decode()
            vsz,va,rsz,rp=struct.unpack_from('<IIII',B,o+8); ch=struct.unpack_from('<I',B,o+36)[0]
            s.secs.append((name,va,vsz,rsz,rp,ch))
        s.md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); s.md.detail=False; s.md.skipdata=True
        s.ins=None
    def sec_of(s,rva):
        for n,va,vsz,rsz,rp,ch in s.secs:
            if va<=rva<va+max(vsz,rsz): return n
    def r2o(s,rva):
        for n,va,vsz,rsz,rp,ch in s.secs:
            if va<=rva<va+min(vsz,rsz): return rp+rva-va
        raise ValueError(hex(rva))
    def rd(s,rva,n): o=s.r2o(rva); return s.B[o:o+n]
    def u32(s,rva): return struct.unpack('<I',s.rd(rva,4))[0]
    def u64(s,rva): return struct.unpack('<Q',s.rd(rva,8))[0]
    def cstr(s,rva,n=200):
        b=s.rd(rva,n); return b.split(b'\0')[0].decode('latin1')
    def disasm_all(s):
        s.ins={}
        for n,va,vsz,rsz,rp,ch in s.secs:
            if ch&0x20000000:
                code=s.B[rp:rp+min(vsz,rsz)]
                for i in s.md.disasm(code,va):
                    if i.mnemonic!='.byte' and len(i.bytes)==4: s.ins[i.address]=(i.mnemonic,i.op_str,struct.unpack('<I',i.bytes)[0])
        s.fs=[]
        for n,va,vsz,rsz,rp,ch in s.secs:
            if n=='.pdata':
                for k in range(min(vsz,rsz)//8):
                    beg,unw=struct.unpack_from('<II',s.B,rp+8*k)
                    if beg: s.fs.append(beg)
        s.fs=sorted(set(s.fs))
    def fn(s,a):
        i=bisect.bisect_right(s.fs,a)-1
        return s.fs[i] if i>=0 else None
    def listing(s,a,b):
        if s.ins is None: s.disasm_all()
        out=[]
        for x in range(a,b,4):
            if x in s.ins:
                m,o,w=s.ins[x]; out.append('%x: %08x  %s %s'%(x,w,m,o))
        return '\n'.join(out)
    def adrp_refs(s):
        """map target -> list of (addr) for adrp+add / adrp+ldr pairs (simple linear tracking)"""
        if s.ins is None: s.disasm_all()
        refs={}; reg={}
        for a in sorted(s.ins):
            m,o,w=s.ins[a]
            if m=='adrp':
                r,t=o.split(', '); reg[r]=int(t.lstrip('#'),16)
            elif m in('add','ldr','ldrb','ldrh','str') :
                mm=re.match(r'(\w+), \[?(\w+)(?:, #(0x[0-9a-f]+|\d+))?\]?$',o) if m!='add' else re.match(r'(\w+), (\w+), #(0x[0-9a-f]+|\d+)$',o)
                if mm and mm.group(2) in reg:
                    imm=int(mm.group(3),0) if mm.group(3) else 0
                    t=reg[mm.group(2)]+imm
                    refs.setdefault(t,[]).append(a)
        return refs
    def bl_map(s):
        if s.ins is None: s.disasm_all()
        bl={}
        for a,(m,o,w) in s.ins.items():
            if m in('bl','b') and o.startswith('#'):
                bl.setdefault(int(o[1:],16),[]).append(a)
        return bl
