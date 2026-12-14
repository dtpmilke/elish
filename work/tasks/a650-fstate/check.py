"""Offline QCDX F-state evidence. Read only saved files."""
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "a650-pep-id"))
from inspect_pep import cs, load, refs

def require(ok, where):
    if not ok:
        raise ValueError(where)

pe, buf, digest = load("QCDX")
print("QCDX", digest)
require(digest == "30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6", "revision")
asm = (here / "layout.asm").read_text(encoding="ascii", errors="replace")
layout = [int(x, 16) for x in re.findall(r"DCD\s+0x([0-9a-fA-F]+)", asm)]
require(layout == [0x238, 0xc8, 0xd0, 0xf8], layout)
print("WDK FState Active Idle Complete", *map(hex, layout))
require((0x13b54, 0x13b58, 0x78d0) in refs(pe, buf, [0x78d0]), "DDI")
for pc, expected in {
    0x13b64:"str x8, [sp, #0x288]", 0x13dac:"add x2, sp, #0x50",
    0x7f98:"ldr w8, [x21, x8]", 0x7f9c:"cbnz w8, #0x7fb0",
    0x7fa8:"str w9, [x19, #0xf8]", 0x7fac:"b #0x800c",
    0x7fec:"ldr x19, [x21, #0xc8]", 0x8004:"mov w1, w22", 0x8008:"blr x19",
    0x7adc:"stp w21, w19, [x9, #-8]", 0x86d0:"ldp w23, w24, [x9, #-8]",
    0x8700:"mov w2, w24", 0x8704:"mov w1, w23", 0x870c:"bl #0x281570",
    0x281598:"ubfx x26, x2, #0, #0x20", 0x2815f8:"ldr w19, [x22, #0xd0]",
    0x281970:"bl #0x7bb8", 0x28197c:"mov w20, w0", 0x28198c:"cbz w20, #0x281d8c",
    0x2819b4:"mov w0, #0x143d", 0x2819bc:"b #0x281d90",
    0x281d8c:"str w26, [x22, #0xd0]", 0x281d90:"ldr x19, [x21, #0xf8]",
    0x281da4:"ldr w1, [sp, #0x30]", 0x281dac:"blr x19", 0x281db0:"mov w0, w20",
    0x8710:"ldr x8, [x22]",
}.items():
    _, _, op, args = next(cs.disasm_lite(buf[pc:pc+4], pc))
    print(hex(pc), op, args)
    require(op+" "+args == expected, hex(pc))

probe = here.parent / "gpu-ring-probe-20261111"
for name in ("e1cx-kd.log", "fwt4a-20261118-kd.log"):
    log = (here.parents[1] / "runs" / name).read_bytes().replace(b"\r\n", b"\n").decode(errors="replace")
    preset = (probe / "preset/preset-e1cx.kd").read_text(errors="replace") if name.startswith("e1") else log
    require(re.search(r"qcdxkm8250\+0x78d0 .*\[FST\]; r w1; r w2;",preset), name)
    if name.startswith("fwt"):
        require(re.search(r"qcdxkm8250\+0x78d0\n.*PowerRuntimeComponentIdleStateCallback_Worker",log), "stack")
    states = [(log.count("\n",0,m.start())+1, int(m[1],16)) for m in
              re.finditer(r"^\[FST\]\nw1=00000001\nw2=([\da-fA-F]{8})$",log,re.M)]
    print(name, "component 1", states)
    require({0,1} <= {s for _,s in states}, name)

for f in sorted(probe.rglob("*ring*.bin")):
    data = f.read_bytes()
    print(f.relative_to(probe),len(data),"literal LE16 hits",
          [hex(n) for n in (0x13a6,0x143d,0x1469,0x1516) if n.to_bytes(2,"little") in data])
print("PASS static layout, instructions and archived requests only")
