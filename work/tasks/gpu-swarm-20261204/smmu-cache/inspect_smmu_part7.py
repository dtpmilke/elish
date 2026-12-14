import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")
        else:
            w = struct.unpack_from("<I", data, off+i*4)[0]
            print(f"  {rva:#08x}: {w:#010x}  .word")

print("=== TCR V8L (0x0177c4..0x017940) ===")
dis(0x0177c4, 90)

print("\n=== 0x016270..0x016310 (caller of KeFlushIoBuffers 0x013838) ===")
dis(0x016270, 35)

print("\n=== 0x01a9c0..0x01aae0 (caller of KeFlushIoBuffers 0x013838) ===")
dis(0x01a9c0, 60)

# Also check all writes to offset 0x38 of req or where 0x033760 is called
print("\n=== CALLERS OF 0x033760 AND 0x015e58/0x016430/0x016938/0x01a5f0 ===")
pdata_sec = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata'][0]
pdata_raw = data[pdata_sec.PointerToRawData:pdata_sec.PointerToRawData + pdata_sec.Misc_VirtualSize]
funcs = sorted(set(struct.unpack_from("<I", pdata_raw, off)[0] for off in range(0, len(pdata_raw), 8) if struct.unpack_from("<I", pdata_raw, off)[0] != 0))
def find_func(rva):
    idx = 0
    for i, f in enumerate(funcs):
        if f <= rva: idx = i
        else: break
    return funcs[idx]

targets = {0x033760, 0x015e58, 0x016430, 0x016938, 0x01a5f0}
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
