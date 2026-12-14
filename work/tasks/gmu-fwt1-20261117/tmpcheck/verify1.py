# Независимая проверка (1): контекст IRQ-пути и (2)-часть: xref-скан
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_MEM, CS_OP_REG
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
P = open("a650_gmu.fwt1.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
    return None
# линейный проход обоих сегментов
INS={}
for lo,hi,d in SEGS:
    b=P[lo+d:hi+d+1]; i=0
    while i+2<=len(b):
        x=next(md.disasm(b[i:],lo+i,count=1),None)
        if x: INS[x.address]=x; i+=x.size
        else: i+=2
print("инструкций:",len(INS))
def tgt_of(x):
    out=[]
    for op in x.operands:
        if op.type==CS_OP_IMM: out.append(op.imm)
    return out
# --- все branch-цели на 0x1c84..0x1c92 и на пещеру ---
print("=== edges в хук/пещеру/окрестности ===")
for a,x in sorted(INS.items()):
    if x.mnemonic.startswith("b") or x.mnemonic in ("cbz","cbnz"):
        for t in tgt_of(x):
            tb=t&~1
            if tb in (0x1c84,0x1c86,0x1c88,0x1c8a) or 0x9e00<=tb<0x9e18:
                print(f"  {a:#06x}: {x.mnemonic} {x.op_str}   (tgt {t:#x})")
# --- DFS по пути 0x1c88 -> ... -> выход ---
WRITES_FLAGS={"movs","adds","subs","adcs","sbcs","rsbs","muls","cmp","cmn","tst","ands","orrs","eors","bics","lsls","lsrs","asrs","rors","uxtb","uxth","sxtb","sxth","mov","add","sub","and","orr","eor","bic","lsl","lsr","asr","ror","neg","rev"}
COND={"beq","bne","bcs","bcc","bmi","bpl","bvs","bvc","bhi","bls","bge","blt","bgt","ble","cbz","cbnz"}
EXIT=[]
viol=[]
def reg_read(x,r):
    for op in x.operands:
        if op.type==CS_OP_REG:
            if op.reg==r and op.access & 1: return True
        if op.type==CS_OP_MEM and op.mem.index==r and op.mem.base!=r:  # [rx, ry]
            pass
    return False
def mem_reads(x,r):
    for op in x.operands:
        if op.type==CS_OP_MEM and op.mem.base==r and (op.access & 1): return True
    return False
def mem_writes(x,r):
    for op in x.operands:
        if op.type==CS_OP_MEM and op.mem.base==r and (op.access & 2): return True
    return False
def reg_written(x,r):
    for op in x.operands:
        if op.type==CS_OP_REG and op.reg==r and (op.access & 2): return True
    return False
import sys
sys.setrecursionlimit(100000)
visited={}
def step(a, st, path):
    st=frozenset(st)
    if a in visited:
        if visited[a]==st: return
        if visited[a].issuperset(st): return
        visited[a]=visited[a]|st
    else:
        visited[a]=st
    if a not in INS: viol.append((a,"нет инструкции")); return
    x=INS[a]; m=x.mnemonic
    S=set(st)
    # нарушения чтения до записи
    if m in COND and "FLAGS" not in S:
        viol.append((a,f"условный переход {m} при неопределённых флагах: {x.op_str}"))
    for r in ("r2","r3"):
        Ri={"r2":7,"r3":8}[r]
        if (mem_reads(x,Ri) or any(op.type==CS_OP_REG and op.reg==Ri and op.access&1 for op in x.operands)) and r not in S:
            viol.append((a,f"чтение {r} до записи: {m} {x.op_str}"))
    # обновление состояния
    if m in WRITES_FLAGS or (x.mnemonic=="mov" and len(x.operands)>1) or m.startswith("lsls"):
        S.add("FLAGS")
    if m=="bl" or m=="blx":
        for r in ("r2","r3","r0","r1","r12"): S.discard(r)
        S.discard("FLAGS")
    for r in ("r2","r3"):
        Ri={"r2":7,"r3":8}[r]
        if reg_written(x,Ri) or mem_writes(x,Ri): S.add(r)
    nxt=x.address+x.size
    if m=="tbb" or m=="tbh":
        base=x.address+4  # tbb [pc,rx]: таблица сразу после инструкции
        n=(16 if m=="tbb" else 8)
        for k in range(n):
            if m=="tbb": off=P[foff(base)+k]*2
            else: off=struct.unpack_from("<H",P,foff(base)+2*k)[0]*2
            t=base+off
            if foff(t) is not None and t in INS: step(t,S,path+[a])
        return
    if m=="pop" and any(op.reg==14 for op in x.operands if op.type==CS_OP_REG):
        EXIT.append((a,x)); return
    if m=="bx" and any(op.reg==14 for op in x.operands if op.type==CS_OP_REG):
        EXIT.append((a,x)); return
    if m in ("b","b.w","beq","bne","bcs","bcc","bmi","bpl","bvs","bvc","bhi","bls","bge","blt","bgt","ble","cbz","cbnz"):
        for t in tgt_of(x):
            if foff(t&~1) is not None: step(t&~1,S,path+[a])
        if m not in ("b","b.w"):  # условный — ещё fallthrough
            step(nxt,S,path+[a])
        return
    step(nxt,S,path+[a])
step(0x1c88, set(), [])
print("=== нарушения (чтение r2/r3/флагов до записи) ===")
for v in viol: print("  VIOL", hex(v[0]), v[1])
if not viol: print("  нет")
print("=== выходы пути ===")
for a,x in EXIT: print(f"  {a:#06x}: {x.mnemonic} {x.op_str}")
print("=== охват: посещено инструкций с 0x1c88 ===", len(visited))
