import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def read_wstr(rva):
    off = pe.get_offset_from_rva(rva)
    end = off
    while end + 1 < len(data) and data[end:end+2] != b'\x00\x00' and end - off < 200:
        end += 2
    return data[off:end].decode('utf-16-le', 'replace')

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

print("0x040af8:", repr(read_wstr(0x040af8)))
for r in range(0x040a60, 0x040c00, 2):
    pass

print("\n=== 0x0264f0 (reads DSDT _CCA? or registry?) ===")
dis(0x0264f0, 50)

print("\n=== 0x025698 (reads registry?) ===")
dis(0x025698, 90)

# Find callers of 0x013e38, 0x0265e8, 0x024158, 0x014d10
pdata_sec = [s for s in pe.sections if s.Name.rstrip(b'\0') == b'.pdata'][0]
pdata_raw = data[pdata_sec.PointerToRawData:pdata_sec.PointerToRawData + pdata_sec.Misc_VirtualSize]
funcs = sorted(set(struct.unpack_from("<I", pdata_raw, off)[0] for off in range(0, len(pdata_raw), 8) if struct.unpack_from("<I", pdata_raw, off)[0] != 0))
def find_func(rva):
    idx = 0
    for i, f in enumerate(funcs):
        if f <= rva: idx = i
        else: break
    return funcs[idx]

targets = {0x013e38, 0x0265e8, 0x024158, 0x014d10, 0x013838, 0x008388}
print("\n=== CALLERS ===")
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
        if ins and "#0x120" in ins[0].op_str:
            print(f"  [#0x120] {rva:#08x} (in {find_func(rva):#08x}): {ins[0].mnemonic} {ins[0].op_str}")
        if ins and "#0x28" in ins[0].op_str and "strb" in ins[0].mnemonic:
            print(f"  [strb #0x28] {rva:#08x} (in {find_func(rva):#08x}): {ins[0].mnemonic} {ins[0].op_str}")
