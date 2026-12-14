import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
data = open(P2J_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def read_ascii(rva):
    off = pe.get_offset_from_rva(rva)
    end = data.find(b'\x00', off, off+200)
    return data[off:end].decode('ascii', 'replace')

print("0x34b118:", repr(read_ascii(0x34b118)))
print("0x34b138:", repr(read_ascii(0x34b138)))
print("0x34b190:", repr(read_ascii(0x34b190)))
print("0x34b1c8:", repr(read_ascii(0x34b1c8)))
print("0x34b1f0:", repr(read_ascii(0x34b1f0)))
print("0x34b228:", repr(read_ascii(0x34b228)))

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("\n=== 0x26ff50 (section lookup in 0x270240) ===")
dis(0x26ff50, 65)

print("\n=== 0x0e0380..0x0e0410 & 0x0e6a80..0x0e6b00 (#0x1938) ===")
dis(0x0e0380, 25)
print("  ---")
dis(0x0e6a80, 25)

print("\n=== 0x261700..0x261980 (per-engine EnableSystemCache & others) ===")
dis(0x261700, 75)
