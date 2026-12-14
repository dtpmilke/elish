"""Read-only check for the archived QCDX image, ACPI and separate KD runs."""
from pathlib import Path
from uuid import UUID
import re
import struct
import sys

tasks = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(tasks / "a650-pep-id"))
from inspect_pep import cs, load, pages

def check(ok, label):
    if not ok:
        raise ValueError(label)

def read(path):
    return path.read_bytes().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")

p, b, digest = load("QCDX")
check(digest == "30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6", "revision")
print("QCDX", digest)

def ins(pc, expected):
    _, _, op, args = next(cs.disasm_lite(b[pc:pc+4],pc))
    check(op+" "+args == expected, (hex(pc), op, args))
    print(hex(pc),expected)

def addr(pc, dst, src, target):
    check(pages(b,pc) == (target & ~4095,src),hex(pc))
    ins(pc+4, f"add x{dst}, x{src}, #{target & 4095:#x}")

h = read(Path("C:/Program Files (x86)/Windows Kits/10/Include/10.0.26100.0/shared/d3dkmddi.h"))
for name, pc, target in [("PREPARE_TO_START",0x7130,0x194e00),
                         ("STARTED",0x734c,0x194d60),("STOPPED",0x7638,0x194d80)]:
    addr(pc,1,8,target)
    uid = str(UUID(bytes_le=b[target:target+16])).upper()
    check("{"+uid+"}\nDEFINE_GUID(GUID_DXGKDDI_POWER_MANAGEMENT_"+name+"," in h, name)
    print(name,uid)

acpi = read(tasks/"clean-install-20261206/gpu-ssh/live-dsdt.dsl")
pmcl = acpi.split("Method (PMCL,",1)[1].split('"COMPONENT"')[2]
check(re.search(r'^\s*,\s*One,',pmcl) and '"HW_BLOCK_GRAPHICS"' in pmcl and
      re.search(r'"ENGINE",\s*"GRAPHICS"',pmcl), "component 1")
for index, label, code in [(0,"ALL_ON",0),(1,"PWR_OFF",2)]:
    check(re.search(r'"FSTATE",\s*'+("Zero","One")[index]+r',\s*"'+label+'"',pmcl),label)
    ptr, val = struct.unpack_from("<QI",b,0x14cf80+16*code)
    off = ptr-p.OPTIONAL_HEADER.ImageBase
    check(b[off:off+len(label)+1] == label.encode()+b"\0" and val==code,label)
    print("PMCL GRAPHICS",index,label,"QCDX enum",val)
addr(0x27fc1c,1,13,0x14cf80)
addr(0x2aece8,9,9,0x2ad3a0)
addr(0x2aed58,8,8,0x2ae7b0)
for pc, expected in {
    0x71dc:"str w8, [x20, x9]",0x7244:"bl #0x7f28",0x7260:"bl #0x7f28",
    0x7490:"bl #0x7f28",0x7590:"bl #0x76d8",0x765c:"str wzr, [x20, x8]",
    0x77d4:"ldr x19, [x20, #0xd0]",0x7fec:"ldr x19, [x21, #0xc8]",
    0x27ee48:"str wzr, [x20, #0xc8]",0x27ee4c:"ldr w8, [x19, #0x40]",
    0x27ee50:"str w8, [x20, #0xcc]",0x27fadc:"add x9, x20, x8, lsl #5",
    0x27fae8:"add x1, x9, #0x50",0x27fc24:"add x3, x21, #4",0x2bb0:"str w9, [x22]",
    0x281600:"ldr w25, [x9, #0x54]",0x281648:"stp w25, w26, [sp, #0x50]",
    0x281650:"stp w10, w19, [sp, #0x48]",0x281718:"ldr w23, [x22, #0x40]",
    0x28172c:"sub w8, w23, #1",0x281730:"cmp w8, #1",0x281734:"b.ls #0x2817a8",
    0x28184c:"ldr x19, [x27, #0x6f8]",0x281868:"add x1, sp, #0x48",
    0x28186c:"blr x19",0x281874:"cbnz w20, #0x281d90",
    0x2818a4:"sub w8, w23, #1",0x2818ac:"b.ls #0x281920",
    0x2aecf0:"stp x8, x9, [x19, #0x30]",0x2aed68:"str x8, [x19, #0xb8]",
    0x2ae7ec:"ldr w9, [x21]",0x2ae7f4:"cmp w9, #2",0x2ae7f8:"b.ne #0x2ae8ec",
    0x2ae814:"ldr x19, [x20, #0x11f8]",0x2ae838:"cmp w23, #4",
    0x2ae8d8:"mov w0, #0xe17",0x2ae914:"ldr x19, [x20, #0x1200]",
    0x2ae948:"mov w0, #0xe40",0x29a338:"ldr x19, [x21, #0x678]",
    0x29a350:"blr x19",0x2ad4fc:"mov w0, #0x79f",0x2ad508:"bl #0x9bd8",
}.items():
    ins(pc,expected)

probe = tasks/"gpu-ring-probe-20261111"
runs = tasks.parent/"runs"
table = read(probe/"e1y/kd-arm.log").split("[DPM]\n",1)[1].split("[STP]",1)[0]
rows = re.findall(r"^([a-f0-9`]+) +([0-9a-f]{8}) ([0-9a-f]{8})$",table,re.M)
check(len(rows)==12 and rows[1][1:]==("00000000","00000000"), "E1y")
check(re.search(r"DXGK_POWER_COMPONENT_ENGINE\s*= 0,",h),"WDK")
print("E1y component 1 ENGINE NodeIndex 0")
cw = read(runs/"e1cw-kd.log")
calls = re.findall(r"^\[CA\]\nw1=(\w+)\nlr=(\w+)\n[^\n]+\n\S+ +(\w+)",cw,re.M)
check(len(calls)==10 and ("00000001","fffff800cb6b7264","00000001") in calls,"E1cw CA")
print("E1cw CA (index, LR suffix, gate)",[(int(i,16),lr[-4:],int(g,16)) for i,lr,g in calls])
stack = read(runs/"e1cw-brk.log")
check(re.search(r"qcdxkm8250\+0x2ad50c\n.*qcdxkm8250\+0x29a354\n.*DdiResetEngine",stack),"E1cw reset")
print("E1cw reset stack confirmed")
print("PASS offline only")
