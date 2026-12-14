#!/usr/bin/env python3
# scan_page.py - поиск #0x1180 в PAGE-секции + контекст +-40 инструкций вокруг хитов .text
# Вход: text-disasm.txt (от scan1180.py) + PAGE дизасм свежий. Только чтение бинарника.
import re, struct, subprocess, os

BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
OBJDUMP = r"C:/Program Files/LLVM/bin/llvm-objdump.exe"
OUTDIR = os.path.dirname(os.path.abspath(__file__))

data = open(BIN, "rb").read()
peoff = struct.unpack_from("<I", data, 0x3C)[0]
imgbase = struct.unpack_from("<Q", data, peoff+0x30)[0]
nsec = struct.unpack_from("<H", data, peoff+6)[0]
seco = peoff + 0x18 + struct.unpack_from("<H", data, peoff+0x14)[0]
secs = {}
for i in range(nsec):
    o = seco + i*40
    name = data[o:o+8].rstrip(b"\x00").decode()
    vsz, va, rsz, rptr = struct.unpack_from("<IIII", data, o+8)
    secs[name] = (va, vsz, rptr, rsz)

def disasm(name, fname):
    va, vsz, rp, rsz = secs[name]
    with open(os.path.join(OUTDIR, fname), "w", encoding="utf-8") as f:
        r = subprocess.run([OBJDUMP, "-d", "--no-show-raw-insn",
                            f"--start-address={imgbase+va:#x}",
                            f"--stop-address={imgbase+va+rsz:#x}", BIN],
                           stdout=f, stderr=subprocess.PIPE, text=True)
    print(name, "rc", r.returncode, r.stderr[:200])

disasm("PAGE", "page-disasm.txt")

pat = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s+(.*)$")
def load(fname):
    ins = []
    for line in open(os.path.join(OUTDIR, fname), encoding="utf-8"):
        m = pat.match(line)
        if m:
            ins.append((int(m.group(1),16)-imgbase, m.group(2), m.group(3).strip()))
    return ins

page = load("page-disasm.txt")
phits = [i for i in page if "#0x1180" in i[2] and i[1] in ("ldr","str","ldrb","strb","ldrh","strh")]
with open(os.path.join(OUTDIR, "hits-1180-page.txt"), "w", encoding="utf-8") as f:
    for rva,op,rest in phits:
        f.write(f"RVA {rva:#08x}  {op}  {rest}\n")
print("PAGE hits:", len(phits))
for h in phits: print(f"RVA {h[0]:#08x}  {h[1]}  {h[2]}")

# контекст вокруг .text-хитов
text = load("text-disasm.txt")
idx = {rva: i for i,(rva,_,_) in enumerate(text)}
targets = [0x01b218, 0x01c32c, 0x01c5b0, 0x01c7f0, 0x01df60]
with open(os.path.join(OUTDIR, "ctx-windows.txt"), "w", encoding="utf-8") as f:
    for t in targets:
        i = idx[t]
        f.write(f"\n===== контекст RVA {t:#x} =====\n")
        for rva,op,rest in text[max(0,i-45):i+15]:
            mark = ">>" if rva==t else "  "
            f.write(f"{mark} {rva:08x}  {op:8s} {rest}\n")
print("ctx-windows.txt записан")
