import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

pdata_sec = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata'][0]
pdata_raw = data[pdata_sec.PointerToRawData:pdata_sec.PointerToRawData + pdata_sec.Misc_VirtualSize]
funcs = sorted(set(struct.unpack_from("<I", pdata_raw, off)[0] for off in range(0, len(pdata_raw), 8) if struct.unpack_from("<I", pdata_raw, off)[0] != 0))
def find_func(rva):
    idx = 0
    for i, f in enumerate(funcs):
        if f <= rva: idx = i
        else: break
    return funcs[idx]

# Check all register helper functions in 0x011a00..0x013000
print("=== REGISTER HELPERS IN 0x011c00..0x013000 ===")
for f in funcs:
    if 0x011c00 <= f <= 0x013000:
        off = pe.get_offset_from_rva(f)
        # look for mov w2, #imm before bl
        regs = []
        for i in range(60):
            rva = f + i*4
            ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
            if not ins: break
            if ins[0].mnemonic == "ret": break
            if ins[0].mnemonic == "mov" and ins[0].op_str.startswith("w2,"):
                regs.append(ins[0].op_str)
            if ins[0].mnemonic == "bl":
                regs.append(f"bl {ins[0].op_str}")
        print(f"  {f:#08x}: {regs}")

# Find callers of 0x02bd28, 0x028470, 0x012800 (TCR), 0x012920 (MAIR0?), 0x012980 (MAIR1), 0x012520 (TTBR0), 0x0126e0..
targets = {0x02bd28, 0x028470, 0x012800, 0x012920, 0x012980, 0x012520, 0x0128c0, 0x0127a0, 0x0125f0}
print("\n=== CALLERS OF KEY FUNCS ===")
for sec in pe.sections:
    if not (sec.Characteristics & 0x20000000): continue
    raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.SizeOfRawData]
    base = sec.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins and ins[0].mnemonic == "bl":
            tgt = int(ins[0].op_str.lstrip("#"), 0)
            if tgt in targets:
                print(f"  {rva:#08x} (in {find_func(rva):#08x}) -> bl {tgt:#08x}")
