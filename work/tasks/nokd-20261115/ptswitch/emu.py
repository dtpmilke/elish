import sys,struct,re
sys.path.insert(0,r'C:\Users\localuser\AppData\Local\Temp\claude\61877f75a4604995\94947bd1-c483-478d-b342-92cfb01c6602\scratchpad')
import qdis as D, mkpatch as P
md=D.md
M64=(1<<64)-1
class CPU:
    def __init__(s,img,mem):
        s.img=img; s.mem=mem; s.x=[0]*32; s.x30=0; s.trace=[]
    def rv(s,r):
        r=r.strip()
        if r=='xzr' or r=='wzr': return 0
        if r[0]=='x': return s.x[int(r[1:])]
        if r[0]=='w': return s.x[int(r[1:])]&0xffffffff
        raise ValueError(r)
    def wv(s,r,v):
        r=r.strip()
        if r in('xzr','wzr'): return
        if r[0]=='x': s.x[int(r[1:])]=v&M64
        else: s.x[int(r[1:])]=v&0xffffffff
    def rd(s,a,n):
        return int.from_bytes(bytes(s.mem.get(a+i,0) for i in range(n)),'little')
    def wr(s,a,n,v):
        for i,b in enumerate(v.to_bytes(n,'little')): s.mem[a+i]=b
    def word(s,rva):
        off=D.rva2off(rva); return struct.unpack_from('<I',s.img,off)[0]
    def run(s,pc,maxs=300):
        steps=0
        while True:
            assert steps<maxs; steps+=1
            w=s.word(pc)
            i=list(md.disasm(struct.pack('<I',w),0x140000000+pc))[0]
            m=i.mnemonic; ops=i.op_str
            o=[t.strip() for t in re.split(r',(?![^\[]*\])',ops)]
            nxt=pc+4
            def imm(t): return int(t.lstrip('#'),0)
            if m=='ret': return pc
            elif m=='nop': pass
            elif m=='mov' and o[1].startswith('#'): s.wv(o[0],imm(o[1]))
            elif m=='mov': s.wv(o[0],s.rv(o[1]))
            elif m=='movk':
                sh=0
                if len(o)>2: sh=int(o[2].split('#')[1],0)
                old=s.rv(o[0]); v=imm(o[1])
                s.wv(o[0],(old&~(0xffff<<sh))|(v<<sh))
            elif m in('add','sub') and o[2].startswith('#'):
                a=s.rv(o[1]); v=imm(o[2]); s.wv(o[0],a+v if m=='add' else a-v)
            elif m=='sub': s.wv(o[0],s.rv(o[1])-s.rv(o[2]))
            elif m=='asr':
                a=s.rv(o[1]); 
                if a>>63: a-=1<<64
                s.wv(o[0],a>>imm(o[2]))
            elif m=='lsr': s.wv(o[0],s.rv(o[1])>>imm(o[2]))
            elif m=='orr' and o[2].startswith('#'): s.wv(o[0],s.rv(o[1])|imm(o[2]))
            elif m=='cbz':
                if s.rv(o[0])==0: nxt=int(o[1].lstrip('#'),0)-0x140000000
            elif m=='ldr' and o[1].startswith('#'):  # literal
                t=int(o[1].lstrip('#'),0)-0x140000000
                s.wv(o[0],s.word(t))
            elif m in('ldr','str'):
                sz=8 if o[0][0]=='x' else 4
                mm=re.match(r'\[(\w+)(?:, (#?[-\w]+)(?:, (uxtw #2))?)?\](, #(-?\w+))?$',o[1] if len(o)==2 else ', '.join(o[1:]))
                assert mm,(m,ops)
                base=s.rv(mm.group(1)); off=mm.group(2); ext=mm.group(3); post=mm.group(5)
                if off is None: ea=base
                elif off.startswith('#'): ea=base+imm(off)
                else:
                    r2=s.rv(off); ea=base+((r2&0xffffffff)<<2) if ext else base+r2
                if m=='ldr': s.wv(o[0],s.rd(ea&M64,sz))
                else: s.wr(ea&M64,sz,s.rv(o[0]))
                if post is not None: s.wv(mm.group(1),base+imm(post))
            else: raise AssertionError((hex(pc),m,ops))
            pc=nxt
def make_mem(ring_base,H,t1378,reg):
    mem={}
    def w(a,n,v):
        for i,b in enumerate(v.to_bytes(n,'little')): mem[a+i]=b
    w(H+0x12d8,8,ring_base); w(H+0x1378,8,t1378); w(H+0x1370,8,0x8000022000); w(H+0x1b38,8,0x7000); w(0x7000,4,reg)
    return mem
def emit(img,t1378,ttbr,start=0xff000):
    ring=0xffffa00000100000; H=0xffffd18150000000
    mem=make_mem(ring,H,t1378,0x0002a008)
    c=CPU(img,mem); c.x[0]=H; c.x[1]=ring+start*4; c.x[2]=ttbr; c.x[3]=0x70df0001; c.x[10]=0xaa
    p0=c.x[1]
    c.run(0x1dfb8)
    n=(c.x[0]-p0)//4
    words=[c.rd(p0+4*i,4) for i in range(n)]
    return words,c
if __name__=='__main__':
    orig=D.data; new=P.patched_image()
    for t in (0,0xffffc6806873c000):
        for ttbr in (0xb2d4a000,0x1_ffd9d000,0x0001_0000_dead_f000):
            wo,co=emit(orig,t,ttbr); wn,cn=emit(new,t,ttbr)
            print('[1378]=%x ttbr=%x'%(t,ttbr))
            print('  orig',len(wo),' '.join('%08x'%x for x in wo))
            print('  new ',len(wn),' '.join('%08x'%x for x in wn))
            exp=wo[:4]+[0x70138000,0x70460001,0x31]+wo[4:]
            assert wn==exp,'MISMATCH'
            assert cn.x[3]==0x70df0001 and co.x[3]==cn.x[3]
    print('OK: new == orig[0:4] + [70138000,70460001,00000031] + orig[4:] in all cases; x3 preserved')
