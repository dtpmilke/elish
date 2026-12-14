# Точный анализ индексированных доступов с литеральной базой + kd-данные AS6
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_MEM, CS_OP_REG
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
D = open(r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
INS=[]
for lo,hi,d in SEGS:
    b=D[lo+d:hi+d+1]; i=0
    while i+2<=len(b):
        x=next(md.disasm(b[i:],lo+i,count=1),None)
        if x: INS.append(x); i+=x.size
        else: i+=2
byaddr={x.address:x for x in INS}
def litval(x):
    # если x = ldr rt,[pc,#d] -> значение из пула
    if x.mnemonic=="ldr" and x.operands[-1].type==CS_OP_MEM:
        m=x.operands[-1].mem
        if m.base==11 and m.index==0:
            t=((x.address+4)&~3)+m.disp
            f=foff(t)
            if f is not None and f+4<=len(D):
                return struct.unpack_from("<I",D,f)[0]
    return None
# индексированные доступы
print("=== индексированные доступы [base + idx*scale] ===")
rows=[]
for x in INS:
    for op in x.operands:
        if op.type==CS_OP_MEM and op.mem.index!=0:
            base=op.mem.base; idx=op.mem.index
            # найти литерал для base: пройти назад до 40 инструкций
            bv=None
            for k in range(1,42):
                a=x.address-2*k
                # адресация назад по карте неточна (размеры 2/4) — ищем по списку
            # проще: пройти по списку INS назад
            pos=INS.index(x)
            for j in range(pos-1, max(0,pos-45), -1):
                y=INS[j]
                if y.mnemonic=="ldr" and y.operands[0].type==CS_OP_REG and y.operands[0].reg==base:
                    bv=litval(y); break
                if y.mnemonic in ("mov","movs","movw") and y.operands[0].type==CS_OP_REG and y.operands[0].reg==base:
                    for o2 in y.operands[1:]:
                        if o2.type==CS_OP_IMM: bv=o2.imm
                    break
            scale=op.mem.scale if op.mem.scale else 1
            # bound для idx: ищем cmp idx,#imm в пределах 30 инструкций назад/вперёд
            bound=None
            pos2=INS.index(x)
            for j in range(max(0,pos2-30), min(len(INS),pos2+30)):
                y=INS[j]
                if y.mnemonic=="cmp" and y.operands[0].type==CS_OP_REG and y.operands[0].reg==idx:
                    for o2 in y.operands[1:]:
                        if o2.type==CS_OP_IMM: bound=o2.imm
            if bv is not None and 0x10000000<=bv<=0x10008000:
                span = (bound*scale if bound else None)
                hit = span is not None and bv<=0x10004600 and bv+span>=0x10004400
                rows.append((x.address,x.mnemonic,x.op_str,bv,scale,bound,hit))
for r in rows:
    print(f"  {r[0]:#06x}: {r[1]} {r[2]:<28} base={r[3]:#x} scale={r[4]} bound={r[5]} {'<<< ДОСТАЁТ ДО ЗОНЫ' if r[6] else ''}")
print(f"всего индексных доступов с литеральной базой в окне 0x1000xxxx: {len(rows)}")
print("опасных:",sum(1 for r in rows if r[6]))
