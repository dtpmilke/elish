#!/usr/bin/env python3
# analyze2.py - границы функций, вызывающие, поиск c000000d в .text+PAGE
# Вход: text-disasm.txt, page-disasm.txt. Только чтение.
import re, os

OUTDIR = os.path.dirname(os.path.abspath(__file__))
pat = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$")

def load(fname):
    ins = []
    for line in open(os.path.join(OUTDIR, fname), encoding="utf-8"):
        m = pat.match(line)
        if m:
            ins.append((int(m.group(1),16)-0x140000000, m.group(2), m.group(3).strip()))
    return ins

text = load("text-disasm.txt")
page = load("page-disasm.txt")
allins = text + page

# 1. поиск c000000d: movz/movk пара или лог
cand = []
for i,(rva,op,rest) in enumerate(allins):
    if "0xc000" in rest and op in ("movk","mov"):
        cand.append((rva,op,rest))
with open(os.path.join(OUTDIR,"c000000d-cands.txt"),"w",encoding="utf-8") as f:
    for c in cand: f.write(f"RVA {c[0]:#08x}  {c[1]}  {c[2]}\n")
print("movk 0xc000:", len(cand))
for c in cand[:20]: print(f"RVA {c[0]:#08x}  {c[1]}  {c[2]}")

# 2. границы функций для точек: назад до 'sub sp'/'stp ... pre-index' после ret/nop-стыка
def find_start(ins, rva):
    idx = next(i for i,x in enumerate(ins) if x[0]==rva)
    for j in range(idx, max(0,idx-400), -1):
        r,o,t = ins[j]
        if o=="ret" or o=="nop":
            # пропускаем стык, ищем пролог
            for k in range(j+1, min(idx+1, j+8)):
                r2,o2,t2 = ins[k]
                if o2 in ("stp","sub","str") and ("sp" in t2):
                    return ins[k][0]
            return ins[j+1][0] if j+1 < len(ins) else None
    return None

# 3. кто вызывает: bl target
def callers(ins, target):
    out=[]
    for rva,op,rest in ins:
        if op=="bl" and rest.startswith(f"0x{0x140000000+target:x}"):
            out.append(rva)
    return out

targets = {
 "init_1180_str": 0x1b218,
 "bigfn_1c32c": 0x1c32c,
 "fn_1def8": 0x1def8,
}
with open(os.path.join(OUTDIR,"func-map.txt"),"w",encoding="utf-8") as f:
    for name,t in targets.items():
        st = find_start(text,t)
        f.write(f"{name}: точка {t:#x}, старт функции ~{st:#x}\n")
        print(name, hex(st))
        if name=="fn_1def8":
            cs = callers(allins, 0x1def8)
            f.write(f"  вызовы 0x1def8: {[hex(c) for c in cs]}\n")
            print("callers 1def8:", [hex(c) for c in cs])
    # вызывающие функции-хозяева хитов
    for t in (0x1b218, 0x1c32c):
        st = find_start(text,t)
        cs = callers(allins, st)
        f.write(f"вызывающие функции {st:#x} (хозяин {t:#x}): {[hex(c) for c in cs]}\n")
        print(f"callers of {st:#x}:", [hex(c) for c in cs])
