import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def read_str(rva, wide=True):
    off = pe.get_offset_from_rva(rva)
    if wide:
        end = off
        while end + 1 < len(data) and data[end:end+2] != b'\x00\x00' and end - off < 160:
            end += 2
        return data[off:end].decode('utf-16-le', 'replace')
    else:
        end = data.find(b'\x00', off, off+160)
        return data[off:end].decode('ascii', 'replace')

print("=== STRINGS AT 0x40ab0 / 0x40ad0 ===")
for r in (0x40ab0, 0x40ad0):
    print(f"  {r:#08x}: utf16={read_str(r, True)!r} | ascii={read_str(r, False)!r}")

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

print("\n=== 0x013e38..0x014170 (caller of 0x0090e8) ===")
dis(0x013e38, 40)
print("  ...")
dis(0x0140c0, 45)

print("\n=== 0x0266a8..0x026740 (caller of 0x0090e8) ===")
dis(0x0266a8, 40)

print("\n=== 0x014f10..0x014f68 & 0x015180..0x0151d0 (in 0x014d10) ===")
dis(0x014f10, 22)
print("  ---")
dis(0x015180, 22)
