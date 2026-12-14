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

for r in (0x3426a0, 0x342690, 0x3426a8, 0x342828, 0x343a70, 0x343a80, 0x343a90, 0x343aa0, 0x343ab0, 0x34f408):
    print(f"  {r:#08x}: {read_ascii(r)!r}")

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")

print("\n=== 0x2af048..0x2af180 (after DSDT GmemSize) ===")
dis(0x2af048, 78)

print("\n=== SCAN FOR #0x1290, #0x1938, #0x3fc0, #0x7528, AND 0x286088(w3=1) ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if not ins: continue
        i = ins[0]
        for pat in ("#0x1290", "#0x1938", "#0x3fc0", "#0x7528", "#0x1154"):
            if pat in i.op_str:
                print(f"  [{pat}] {rva:#08x}: {i.mnemonic} {i.op_str}")
