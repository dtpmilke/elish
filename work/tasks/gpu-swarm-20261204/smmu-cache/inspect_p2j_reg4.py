import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P2J_PATH = r"c:\elish-pc\work\dev\p2j\qcdxkm8250-s4a-p2j.unsigned.sys"
data = open(P2J_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def read_str(rva):
    off = pe.get_offset_from_rva(rva)
    # try utf16 if byte 1 is 0
    if data[off+1:off+2] == b'\x00' and data[off:off+1] != b'\x00':
        end = off
        while end+1 < len(data) and data[end:end+2] != b'\x00\x00' and end-off < 240:
            end += 2
        return "u16:" + repr(data[off:end].decode('utf-16-le', 'replace'))
    end = data.find(b'\x00', off, off+200)
    return "asc:" + repr(data[off:end].decode('ascii', 'replace'))

for r in (0x342b38, 0x342b98, 0x342c00, 0x3426a0, 0x342550, 0x342d50):
    print(f"  {r:#08x}: {read_str(r)}")

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("\n=== 0x26f8b8..0x26f990 (end of 0x26f778) ===")
dis(0x26f8b8, 54)

print("\n=== 0x286178..0x286280 (registry key in 0x286088) ===")
dis(0x286178, 60)

print("\n=== 0x293700..0x293754 (who calls 0x293750 / passes x1 to 0x26e470?) ===")
dis(0x293680, 50)
