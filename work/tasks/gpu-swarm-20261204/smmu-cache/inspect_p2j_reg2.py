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

print("0x3428b8:", repr(read_ascii(0x3428b8)))

print("\n=== 0x26e638 (registry init?) ===")
dis(0x26e638, 130)

print("\n=== 0x270058 (registry lookup?) ===")
dis(0x270058, 100)

# Find XREFs to target strings ONLY
str_rvas = {
    0x342838: "EnableSystemCache(1)",
    0x34f3e8: "EnableSystemCache(2)",
    0x343950: "EnableSysCacheForGpuhtw",
    0x343b30: "FlushTLBOnEverySubmit",
    0x343a70: "GmemSize",
    0x3428e0: "DxKMD(1)",
    0x3437b0: "DxKMD(2)",
    0x1487f8: "DxKMD(w1)",
    0x342b88: "DxKMD(w2)",
    0x342b20: "GRAPHICS(a)",
}
print("\n=== STRING XREFS & #0x46e0 REFS ===")
for s in pe.sections:
    if not (s.Characteristics & 0x20000000): continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    pages = {}
    for off in range(0, len(raw)-3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if not ins:
            pages.clear(); continue
        i = ins[0]
        if "#0x46e0" in i.op_str:
            print(f"  [#0x46e0] {rva:#08x}: {i.mnemonic} {i.op_str}")
        if i.mnemonic == "adrp":
            reg, imm = [x.strip() for x in i.op_str.split(",")]
            pages[reg] = (rva, int(imm.lstrip("#"), 0))
        elif i.mnemonic == "add" and "#" in i.op_str:
            parts = [x.strip() for x in i.op_str.split(",")]
            if len(parts) == 3 and parts[1] in pages and (rva - pages[parts[1]][0]) <= 32:
                try:
                    t = pages[parts[1]][1] + int(parts[2].lstrip("#"), 0)
                    if t in str_rvas:
                        print(f"  [STR] {rva:#08x}: {str_rvas[t]} ({t:#x})")
                except ValueError:
                    pass
        elif i.mnemonic in ("b", "ret", "br", "blr"):
            pages.clear()
