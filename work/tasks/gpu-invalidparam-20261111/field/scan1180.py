#!/usr/bin/env python3
# scan1180.py - офлайн RE qcdxkm8250-s4a-p1c.sys: все обращения к [.., #0x1180]
# Читает PE, дизассемблирует .text через llvm-objdump, ищет ldr/str с imm 0x1180.
# Только чтение бинарника. Вывод: hits-1180.txt в эту же папку.
import re, struct, subprocess, sys, os

BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
OBJDUMP = r"C:/Program Files/LLVM/bin/llvm-objdump.exe"
OUTDIR = os.path.dirname(os.path.abspath(__file__))

data = open(BIN, "rb").read()
peoff = struct.unpack_from("<I", data, 0x3C)[0]
assert data[peoff:peoff+4] == b"PE\x00\x00"
nsec = struct.unpack_from("<H", data, peoff+6)[0]
seco = peoff + 0x18 + struct.unpack_from("<H", data, peoff+0x14)[0]
imgbase = struct.unpack_from("<Q", data, peoff+0x30)[0]
secs = {}
for i in range(nsec):
    o = seco + i*40
    name = data[o:o+8].rstrip(b"\x00").decode()
    vsz, va, rsz, rptr = struct.unpack_from("<IIII", data, o+8)
    secs[name] = (va, vsz, rptr, rsz)
print("image base %#x" % imgbase)
for n,(va,vsz,rp,rsz) in secs.items():
    print(f"  {n:8s} RVA {va:#x} vsz {vsz:#x} file {rp:#x} rsz {rsz:#x}")

text = secs[".text"]
va, vsz, rp, rsz = text
asm_file = os.path.join(OUTDIR, "text-disasm.txt")
# дизасм всей .text одним прогоном, сохранить для повторного анализа
with open(asm_file, "w", encoding="utf-8") as f:
    r = subprocess.run([OBJDUMP, "-d", "--no-show-raw-insn",
                        f"--start-address={imgbase+va:#x}",
                        f"--stop-address={imgbase+va+rsz:#x}", BIN],
                       stdout=f, stderr=subprocess.PIPE, text=True)
print("objdump rc", r.returncode, r.stderr[:300])

hits = []
pat = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s+(.*)$")
for line in open(asm_file, encoding="utf-8"):
    m = pat.match(line)
    if not m: continue
    addr, op, rest = m.group(1), m.group(2), m.group(3)
    if "#0x1180" in rest and op in ("ldr","str","ldrb","strb","ldrh","strh","ldrsb","ldrsh","ldrsw"):
        hits.append((int(addr,16)-imgbase, op, rest.strip()))
with open(os.path.join(OUTDIR, "hits-1180.txt"), "w", encoding="utf-8") as f:
    for rva, op, rest in hits:
        f.write(f"RVA {rva:#08x}  {op}  {rest}\n")
print(f"hits: {len(hits)}")
for h in hits[:80]:
    print(f"RVA {h[0]:#08x}  {h[1]}  {h[2]}")
