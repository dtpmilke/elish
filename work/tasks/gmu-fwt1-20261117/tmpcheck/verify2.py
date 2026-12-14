# Независимая проверка (2): xref-скан на диапазон 0x10004400..0x10004600
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS, CS_OP_IMM, CS_OP_MEM, CS_OP_REG
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
D = open(r"C:\elish-pc\work\dev\d6-gpu\a650_gmu.bin","rb").read()   # ОРИГИНАЛ
P = open("a650_gmu.fwt1.bin","rb").read()
SEGS=[(0x400,0x3BFF,-0x140),(0x4000,0xA86F,-0x624)]
def foff(a):
    for lo,hi,d in SEGS:
        if lo<=a<=hi: return a+d
    return None
LO,HI=0x10004400,0x10004600
def scan(buf,tag):
    INS=[]
    for lo,hi,d in SEGS:
        b=buf[lo+d:hi+d+1]; i=0
        while i+2<=len(b):
            x=next(md.disasm(b[i:],lo+i,count=1),None)
            if x: INS.append(x); i+=x.size
            else: i+=2
    lit_targets=set()
    hits=[]
    vals=set()
    # movw/movt склейка
    pending={}
    for x in INS:
        m=x.mnemonic
        if m=="movw" or m=="movt":
            r=None;v=None
            for op in x.operands:
                if op.type==CS_OP_REG: r=op.reg
                elif op.type==CS_OP_IMM: v=op.imm
            if r is not None and v is not None:
                key=r
                cur=pending.get(key)
                if m=="movw": pending[key]=v&0xffff
                else:
                    if cur is not None:
                        full=(v<<16)|cur
                        vals.add(full)
                        if LO<=full<=HI: hits.append((x.address,f"movt-> {full:#x}",x))
                        pending[key]=None
        # pc-relative literal loads
        for op in x.operands:
            if op.type==CS_OP_MEM and op.mem.base==11 and op.mem.index==0:
                t=((x.address+4)&~3)+op.mem.disp
                lit_targets.add(t)
        # imm операнды
        for op in x.operands:
            if op.type==CS_OP_IMM and LO<=op.imm<=HI:
                hits.append((x.address,f"imm {op.imm:#x}",x))
        # branch цели
        if m.startswith("b") or m in ("cbz","cbnz"):
            for op in x.operands:
                if op.type==CS_OP_IMM and LO<=op.imm<=HI:
                    hits.append((x.address,f"branch tgt {op.imm:#x}",x))
    # значения в литеральных пулах
    vhits=[]
    for t in sorted(lit_targets):
        f=foff(t)
        if f is not None and f+4<=len(buf):
            v=struct.unpack_from("<I",buf,f)[0]
            if LO<=v<=HI: vhits.append((t,v))
    # также: raw words образа в диапазоне (вдруг указатель в данных, не в пуле)
    raw=[]
    for off in range(0,len(buf)-4,4):
        v=struct.unpack_from("<I",buf,off)[0]
        if LO<=v<=HI:
            # в какой addr это попадает?
            a=None
            for lo,hi,d in SEGS:
                if lo+d<=off<=hi+d: a=off-d; break
            raw.append((a if a is not None else off,v))
    print(f"--- {tag}: инструкций {len(INS)}, литеральных слотов {len(lit_targets)}")
    print(f"  imm/movw-movt hits: {len(hits)}")
    for a,w,x in hits: print(f"    {a:#06x}: {w}   [{x.mnemonic} {x.op_str}]")
    print(f"  значения пулов в диапазоне: {len(vhits)}")
    for t,v in vhits: print(f"    слот {t:#x} = {v:#x}")
    print(f"  raw words образа в диапазоне: {len(raw)}")
    for a,v in raw[:20]: print(f"    addr {a if a is not None else -1:#x} (file {foff(a) if a else '?'}) = {v:#x}")
    return lit_targets
lt=scan(D,"ОРИГИНАЛ")
# проверка пещеры в ПРОПАТЧЕННОМ: чужих литеральных ссылок в 0x9e00..0x9e18 нет
litP=scan(P,"FWT1")
print("--- ссылки в пещеру 0x9e00..0x9e18 (пуловые), кроме L1/L2:")
bad=[t for t in litP if 0x9e00<=t<0x9e18 and t not in (0x9e10,0x9e14)]
print("   ",bad if bad else "нет")
# --- динамическая индексация: какие таблицы с известной базой могут перекрыть диапазон ---
print("--- анализ динамической индексации ---")
bases=set()
for t in sorted(lt):
    f=foff(t)
    if f is not None and f+4<=len(D):
        v=struct.unpack_from("<I",D,f)[0]
        if 0x10000000<=v<=0x10010000: bases.add(v)
print(f"  базовых указателей в окне 0x1000xxxx: {len(bases)}")
for L in sorted(bases):
    for S in (1,2,4,8,16,32,64,128):
        # таблица из N элементов, N разумно < 4096; проверим пересечение спана
        for N in (16,64,256,1024,4096):
            if L <= HI and L+N*S >= LO and L < HI:
                # конкретное попадание элементом?
                k0=(LO-L+S-1)//S; k1=(HI-L)//S
                if k0<=k1 and k0<N and L+k0*S<=HI:
                    print(f"    база {L:#x} scale {S} N={N}: элементы k={k0}..{min(k1,N-1)} попадают в {LO:#x}..{HI:#x}")
                    break
