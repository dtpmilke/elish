# verify1b: DFS с классификацией терминаторов путей
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_REG
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
P = open("a650_gmu.fwt1.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
INS={}
for lo,hi,d in SEGS:
    b=P[lo+d:hi+d+1]; i=0
    while i+2<=len(b):
        x=next(md.disasm(b[i:],lo+i,count=1),None)
        if x: INS[x.address]=x; i+=x.size
        else: i+=2
WRITES_FLAGS={"movs","adds","subs","adcs","sbcs","rsbs","muls","cmp","cmn","tst","ands","orrs","eors","bics","lsls","lsrs","asrs","rors","uxtb","uxth","sxtb","sxth","mov","add","sub","and","orr","eor","bic","lsl","lsr","asr","ror","neg","rev"}
COND={"beq","bne","bcs","bcc","bmi","bpl","bvs","bvc","bhi","bls","bge","blt","bgt","ble","cbz","cbnz"}
viol=[]; terms=[]
visited={}
def tgt_of(x):
    return [op.imm for op in x.operands if op.type==CS_OP_IMM]
def step(a,st):
    st=frozenset(st)
    if a in visited:
        if visited[a].issuperset(st): return
        visited[a]=visited[a]|st
    else: visited[a]=st
    x=INS.get(a)
    if x is None: terms.append((a,"нет инструкции",None)); return
    S=set(st); m=x.mnemonic
    if m in COND and "FLAGS" not in S: viol.append((a,f"cond {m} {x.op_str}"))
    for r,Ri in (("r2",7),("r3",8)):
        rd=any(op.type==CS_OP_REG and op.reg==Ri and op.access&1 for op in x.operands)
        if rd and r not in S: viol.append((a,f"read {r}: {m} {x.op_str}"))
    if m in WRITES_FLAGS or m=="mov": S.add("FLAGS")
    if m in ("bl","blx"):
        for r in ("r2","r3","r0","r1","r12"): S.discard(r)
        S.discard("FLAGS")
    for r,Ri in (("r2",7),("r3",8)):
        wr=any(op.type==CS_OP_REG and op.reg==Ri and op.access&2 for op in x.operands)
        if wr: S.add(r)
    nxt=x.address+x.size
    if m in ("tbb","tbh"):
        base=x.address+4; n=16 if m=="tbb" else 8; cnt=0
        for k in range(n):
            off=(P[foff(base)+k]*2) if m=="tbb" else (struct.unpack_from("<H",P,foff(base)+2*k)[0]*2)
            t=base+off
            if foff(t) is not None and t in INS: step(t,S); cnt+=1
        if cnt==0: terms.append((a,f"{m} без валидных целей",x))
        return
    if m=="pop" and any(op.type==CS_OP_REG and op.reg==14 for op in x.operands):
        terms.append((a,"pop{pc}",x)); return
    if m=="bx":
        terms.append((a,f"bx {x.op_str}",x)); return
    if m.startswith("b") and m not in ("bl","blx"):
        for t in tgt_of(x):
            if foff(t&~1) is not None: step(t&~1,S)
        if m not in ("b","b.w"): step(nxt,S)
        return
    step(nxt,S)
step(0x1c88,set())
print("посещено:",len(visited))
print("=== терминаторы ===")
for a,why,x in sorted(set((a,w) for a,w,_ in terms)):
    xs=f"  {INS[a].mnemonic} {INS[a].op_str}" if a in INS else ""
    print(f"  {a:#06x}: {why}{xs}")
print("=== нарушения ===")
for v in viol: print("  VIOL",hex(v[0]),v[1])
print("всего терминаторов:",len(terms),"нарушений:",len(viol))
