#!/usr/bin/env python3
# ldr [reg,#0x84x..0x86x] после adrp 0x14014c000 + что за таблица: дамп слотов 0x14014c810..0x14014c8a0
import re, struct
DIS = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
data = open(BIN, "rb").read()
lines = open(DIS, encoding="utf-8", errors="replace").read().splitlines()
adrp_re = re.compile(r"^(140[0-9a-f]+): [0-9a-f]{8} +\tadrp\tx(\d+), 0x14014c000")
ldr_re = re.compile(r"^(140[0-9a-f]+):.*\tldr\tx(\d+), \[x(\d+), #0x([0-9a-f]+)\]")
pending = {}
print("== adrp->ldr [,#0x84x-0x87x] ==")
for i, line in enumerate(lines):
    m = adrp_re.match(line)
    if m: pending[int(m.group(2))] = i; continue
    a = ldr_re.match(line)
    if a and int(a.group(3)) in pending:
        off = int(a.group(4), 16)
        if 0x840 <= off <= 0x878:
            print(f"  {a.group(1)}: ldr x{a.group(2)}, [x{a.group(3)}, #0x{off:x}] (adrp line {pending[int(a.group(3))]+1})")
        pending.pop(int(a.group(3)), None)

# дамп таблицы .rdata VA 0x14014c810..0x14014c8a8 -> file off
print("== слоты таблицы ==")
fo = 0x148400 + (0x14c810 - 0x14a000)
secs = [(".text",0x2000,0x147e00),(".rdata",0x14a000,0x53400),("PAGE",0x25e000,0xf7800)]
for k in range(20):
    v = struct.unpack("<Q", data[fo+k*8:fo+k*8+8])[0]
    va = 0x14014c810 + k*8
    tag = ""
    r = v - 0x140000000
    for nm, base, sz in secs:
        if base <= r < base+sz: tag = nm
    mark = " <== 2c9eb0" if v == 0x1402c9eb0 else ""
    print(f"  {hex(va)}: {hex(v)} {tag}{mark}")
