import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# Parse .pdata (ARM64 RUNTIME_FUNCTION: BeginAddress, UnwindData)
pdata_sec = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata'][0]
pdata_raw = data[pdata_sec.PointerToRawData:pdata_sec.PointerToRawData + pdata_sec.Misc_VirtualSize]
funcs = []
for off in range(0, len(pdata_raw), 8):
    begin_rva, unwind = struct.unpack_from("<II", pdata_raw, off)
    if begin_rva == 0:
        break
    # Note: ARM64 .pdata packed unwind has length in bits 2..12 if flag != 0, else XDATA
    funcs.append(begin_rva)
funcs = sorted(set(funcs))

def find_func(rva):
    idx = 0
    for i, f in enumerate(funcs):
        if f <= rva:
            idx = i
        else:
            break
    start = funcs[idx]
    end = funcs[idx+1] if idx+1 < len(funcs) else start + 0x200
    return start, end

targets = [0x00934c, 0x013aac, 0x014f58, 0x0151c0, 0x015310, 0x0155dc, 0x0156d4, 0x023f2c, 0x025608, 0x00a5f8, 0x012470, 0x0124c8]
print("=== FUNCTION RANGES ===")
target_funcs = set()
for t in targets:
    s, e = find_func(t)
    target_funcs.add(s)
    print(f"  RVA {t:#08x} -> func {s:#08x}..{e:#08x}")

# Find all BL callers to target_funcs and also references to 0x47fc0
print("\n=== BL CALLERS & 0x47fc0 REFS ===")
for sec in pe.sections:
    if not (sec.Characteristics & 0x20000000):
        continue
    raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
    base = sec.VirtualAddress
    pages = {}
    for off in range(0, len(raw) - 3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if not ins:
            pages.clear()
            continue
        insn = ins[0]
        if insn.mnemonic == "bl":
            tgt = int(insn.op_str.lstrip("#"), 0)
            if tgt in target_funcs:
                cs, _ = find_func(rva)
                print(f"  [BL] {rva:#08x} (in {cs:#08x}) -> {tgt:#08x}")
        if insn.mnemonic == "adrp":
            reg, imm = [x.strip() for x in insn.op_str.split(",")]
            pages[reg] = (rva, int(imm.lstrip("#"), 0))
        elif insn.mnemonic in ("ldr", "str", "add") and "[" in insn.op_str or (insn.mnemonic == "add" and "#" in insn.op_str):
            if "0x47" in repr(pages):
                for reg, (prva, pval) in list(pages.items()):
                    if pval == 0x47000 and reg in insn.op_str and (rva - prva) <= 16:
                        if "fc0" in insn.op_str:
                            cs, _ = find_func(rva)
                            print(f"  [0x47fc0] {rva:#08x} (in {cs:#08x}): {insn.mnemonic} {insn.op_str}")
        if insn.mnemonic in ("b", "bl", "ret", "br", "blr"):
            pages.clear()
