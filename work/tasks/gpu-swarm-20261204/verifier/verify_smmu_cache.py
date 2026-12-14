from pathlib import Path
from hashlib import sha256
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def disasm_at(pe, data, rva, count=12):
    off = pe.get_offset_from_rva(rva)
    chunk = data[off:off + count * 4]
    return list(md.disasm(chunk, rva))

def read_cstr(pe, data, rva, maxlen=80):
    off = pe.get_offset_from_rva(rva)
    b = data[off:off+maxlen]
    return b.split(b'\x00', 1)[0].decode('ascii', errors='replace')

def read_wstr(pe, data, rva, maxlen=80):
    off = pe.get_offset_from_rva(rva)
    b = data[off:off+maxlen*2]
    s = []
    for i in range(0, len(b)-1, 2):
        ch = int.from_bytes(b[i:i+2], 'little')
        if ch == 0:
            break
        s.append(chr(ch))
    return ''.join(s)

p2j_path = Path(r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys")
p2j_data = p2j_path.read_bytes()
print("p2j sha256:", sha256(p2j_data).hexdigest())
p2j = pefile.PE(data=p2j_data, fast_load=False)

smmu_stock_path = Path(r"c:\elish-pc\data\share\gpu\qcsmmu8250.xblfix.unsigned.sys")
smmu_hupcf_path = Path(r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys")
smmu_stock = smmu_stock_path.read_bytes()
smmu_hupcf = smmu_hupcf_path.read_bytes()
smmu = pefile.PE(data=smmu_hupcf, fast_load=False)
smmu_s = pefile.PE(data=smmu_stock, fast_load=False)

print("=== SMMU Checks ===")
# Check HUPCF diff
off_a784 = smmu.get_offset_from_rva(0x00a784)
print(f"SMMU 0x00a784 file={off_a784:#x}: stock={smmu_stock[off_a784:off_a784+4].hex()} hupcf={smmu_hupcf[off_a784:off_a784+4].hex()}")
for insn in disasm_at(smmu, smmu_hupcf, 0x00a780, 38):
    print(f"  0x{insn.address:06x}: {insn.bytes.hex()} {insn.mnemonic} {insn.op_str}")

# Check dc/ic/sys instructions in qcsmmu8250
dc_count = 0
for sec in smmu.sections:
    if sec.Characteristics & 0x20000000:
        raw = smmu_hupcf[sec.PointerToRawData:sec.PointerToRawData+sec.SizeOfRawData]
        for i in range(0, len(raw)-3, 4):
            w = int.from_bytes(raw[i:i+4], 'little')
            if (w & 0xFFF80000) == 0xD5080000:
                dc_count += 1
print("SMMU SYS/DC/IC count:", dc_count)

# Check EnablePtCaching string and 0x026638, 0x013838, 0x02c170, 0x00932c, 0x014d10, 0x025608
print("SMMU string 0x040ab0:", read_wstr(smmu, smmu_hupcf, 0x040ab0))
for rva in [0x013a5c, 0x013a94, 0x013adc, 0x02c170, 0x00932c, 0x014f54, 0x025600, 0x023484, 0x023564, 0x0177e4, 0x021188, 0x0211f8]:
    print(f"SMMU @ {rva:#x}:")
    for insn in disasm_at(smmu, smmu_hupcf, rva, 12):
        print(f"  0x{insn.address:06x}: {insn.bytes.hex()} {insn.mnemonic} {insn.op_str}")

print("\n=== p2j Checks ===")
for srva in [0x3428b8, 0x342b38, 0x342838, 0x34f3e8, 0x343950, 0x343b30, 0x343a70, 0x3426a0]:
    print(f"str @ {srva:#x}: ascii={read_cstr(p2j, p2j_data, srva)!r} utf16={read_wstr(p2j, p2j_data, srva)!r}")

for rva, cnt in [
    (0x26e3d0, 18), (0x270094, 10), (0x2701b4, 14),
    (0x2619e4, 10), (0x261c24, 10),
    (0x2ac864, 16), (0x2af188, 14), (0x2aef20, 14),
    (0x287a38, 12), (0x287aac, 10),
    (0x291f78, 12), (0x291ff0, 10),
    (0x2a4880, 10),
    (0x2da0c4, 16), (0x2da420, 16),
    (0x263480, 30), (0x263618, 10),
]:
    print(f"p2j @ {rva:#x} (file {p2j.get_offset_from_rva(rva):#x}):")
    for insn in disasm_at(p2j, p2j_data, rva, cnt):
        print(f"  0x{insn.address:06x}: {insn.bytes.hex()} {insn.mnemonic} {insn.op_str}")
