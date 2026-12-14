from dx import *
from funcs import funcs, linear
from capstone.arm64 import *
import sys
M=0xFFFFFFFFFFFFFFFF
# value: ('K',c) const ; ('S',(syms...),c) symbolic sum ; None unknown
def K(c): return ('S',(),c&M)
def add(a,b,sub=False):
    if a is None or b is None: return None
    sa,ca=a[1],a[2]; sb,cb=b[1],b[2]
    if sub:
        if sb: return None
        return ('S',sa,(ca-cb)&M)
    return ('S',tuple(sorted(sa+sb)),(ca+cb)&M)
def vstr(v):
    if v is None: return '?'
    s='+'.join(v[1]); c=v[2]
    if c>=1<<63: c-=1<<64
    if not s: return hex(c)
    return '%s%+#x'%(s,c) if c else s
def regname(i,r):
    return i.reg_name(r)
def norm(n):
    if n in('wzr','xzr'): return 'zr'
    if n.startswith('w'): return 'x'+n[1:]
    return n
class St:
    def __init__(s): s.r={}
    def get(s,n):
        n=norm(n)
        if n=='zr': return K(0)
        return s.r.get(n)
    def set(s,n,v): s.r[norm(n)]=v
def analyze(a,b,init=None,out=None,known_calls=None):
    L=linear(a,b)
    st=St()
    if init:
        for k,v in init.items(): st.set(k,('S',(v,),0))
    for r in range(0,8): st.set('x%d'%r,('S',('A%d'%r,),0))
    res=[]
    for ad,i in L:
        if i is None: continue
        m=i.mnemonic; ops=i.operands; o=i.op_str
        try:
            if m=='adrp':
                st.set(regname(i,ops[0].reg),K(ops[1].imm))
            elif m in('mov','movz') and ops[1].type==ARM64_OP_IMM:
                st.set(regname(i,ops[0].reg),K(ops[1].imm))
            elif m=='mov' and ops[1].type==ARM64_OP_REG:
                st.set(regname(i,ops[0].reg),st.get(regname(i,ops[1].reg)))
            elif m=='movk':
                rn=regname(i,ops[0].reg); cur=st.get(rn)
                sh=0
                if ops[1].shift.type==ARM64_SFT_LSL: sh=ops[1].shift.value
                imm=ops[1].imm
                if cur and not cur[1]:
                    c=cur[2]&~(0xffff<<sh)|(imm<<sh)
                    st.set(rn,K(c))
                else: st.set(rn,None)
            elif m in('add','sub','adds','subs') and len(ops)>=3:
                d=regname(i,ops[0].reg); x=st.get(regname(i,ops[1].reg))
                if ops[2].type==ARM64_OP_IMM:
                    imm=ops[2].imm
                    if ops[2].shift.type==ARM64_SFT_LSL: imm<<=ops[2].shift.value
                    y=K(imm)
                else:
                    y=st.get(regname(i,ops[2].reg))
                    if ops[2].shift.type==ARM64_SFT_LSL and y and not y[1]:
                        y=K(y[2]<<ops[2].shift.value)
                    elif ops[2].shift.type!=0 and ops[2].shift.type!=ARM64_SFT_INVALID: y=None
                if m.startswith('sub'): st.set(d,add(x,y,True))
                else: st.set(d,add(x,y))
            elif m=='orr' and len(ops)>=3:
                d=regname(i,ops[0].reg); x=st.get(regname(i,ops[1].reg))
                if ops[2].type==ARM64_OP_IMM: y=K(ops[2].imm)
                else:
                    y=st.get(regname(i,ops[2].reg))
                    if ops[2].shift.type==ARM64_SFT_LSL and y and not y[1]:
                        y=K(y[2]<<ops[2].shift.value)
                # treat orr as add if either has syms and other const... ambiguous but ok; for both consts do real or
                if x and y and not x[1] and not y[1]: st.set(d,K(x[2]|y[2]))
                else: st.set(d,add(x,y))
            elif m=='and' and len(ops)>=3 and ops[2].type==ARM64_OP_IMM:
                d=regname(i,ops[0].reg); x=st.get(regname(i,ops[1].reg))
                if x and not x[1]: st.set(d,K(x[2]&ops[2].imm))
                else: st.set(d,None)
            elif m=='lsl' and len(ops)>=3 and ops[2].type==ARM64_OP_IMM:
                d=regname(i,ops[0].reg); x=st.get(regname(i,ops[1].reg))
                if x and not x[1]: st.set(d,K(x[2]<<ops[2].imm))
                else: st.set(d,None)
            elif m in('ldr','ldur','ldrb','ldrh','ldp','ldar','ldxr') or m in('str','stur','strb','strh','stp'):
                # find mem operand
                mem=None
                for op in ops:
                    if op.type==ARM64_OP_MEM: mem=op.mem
                isload=m.startswith('ld')
                if mem is not None:
                    bv=st.get(regname(i,mem.base))
                    if mem.index!=0:
                        iv=st.get(regname(i,mem.index)); ea=add(bv,iv)
                    else: ea=add(bv,K(mem.disp))
                    # BASE detection
                    r0=ops[0]; rn=regname(i,r0.reg)
                    if m in('ldr',) and ea and not ea[1] and ea[2]==0x467d0:
                        st.set(rn,('S',('BASE',),0))
                    else:
                        wv=None
                        if not isload:
                            wv=st.get(rn)
                        res.append((ad,m,o,ea,wv,isload,i))
                        if isload:
                            for op in ops:
                                if op.type==ARM64_OP_REG: st.set(regname(i,op.reg),None); 
                            if m=='ldp': pass
                    # post/pre-index writeback ignore
            elif m in('bl','blr'):
                res.append((ad,m,o,None,None,False,i))
                tgt=ops[0].imm if m=='bl' else None
                nm='CTRL' if tgt==0x11320 else ('R@%x'%tgt if tgt else 'R@%x'%ad)
                for r in range(0,18): st.set('x%d'%r,('S',(nm,),0) if r==0 else None)
            elif m in ('ldr',):
                pass
            else:
                # unknown write: kill dest
                if ops and ops[0].type==ARM64_OP_REG and m not in('cmp','tst','cbz','cbnz','b','ret','br','tbz','tbnz','nop','ccmp','cmn','b.eq','b.ne') and not m.startswith('b.') and not m.startswith('st'):
                    st.set(regname(i,ops[0].reg),None)
        except Exception as e:
            res.append((ad,'ERR',str(e)+o,None,None,False,i))
    return res
if __name__=='__main__':
    a=int(sys.argv[1],16); b=int(sys.argv[2],16)
    for ad,m,o,ea,wv,isload,i in analyze(a,b):
        if m in('bl','blr'): print('%x %s %s'%(ad,m,o))
        elif 'sp' in o and ea is None: continue
        elif ea is not None and any(x.startswith('A') and x[1:].isdigit() for x in ea[1]) and False: continue
        elif m=='ERR': print('%x ERR %s'%(ad,o))
        else: print('%x %-4s %-28s ea=%s val=%s'%(ad,m,o,vstr(ea),vstr(wv) if not isload else ''))
