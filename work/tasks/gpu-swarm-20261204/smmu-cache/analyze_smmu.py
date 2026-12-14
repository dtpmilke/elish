import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

print("=== SECTIONS ===")
for s in pe.sections:
    name = s.Name.rstrip(b'\0').decode('ascii', 'ignore')
    print(f"  {name:<10} VA={s.VirtualAddress:#08x} VSize={s.Misc_VirtualSize:#08x} Raw={s.PointerToRawData:#08x} RSize={s.SizeOfRawData:#08x} Char={s.Characteristics:#010x}")

# Map IAT slots
iat = {}
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('ascii', 'ignore')
    for imp in entry.imports:
        name = imp.name.decode('ascii', 'ignore') if imp.name else f"ord_{imp.ordinal}"
        iat[imp.address - pe.OPTIONAL_HEADER.ImageBase] = f"{dll}!{name}"

# Find strings
print("\n=== KEY STRINGS ===")
for pat in ["GraphicsPerProcessPT", "GraphicsGlobalPT", "CCA", "SCTLR", "TCR", "MAIR", "CBA2R", "TTBR", "HUPCF", "CFCFG", "IRGN", "ORGN", "PAGETABLE", "IoGetIommu", "Flush", "Cache", "Coheren", "NonCached", "Contiguous"]:
    for enc in ("ascii", "utf-16-le"):
        b = pat.encode(enc)
        idx = 0
        while True:
            idx = data.find(b, idx)
            if idx == -1:
                break
            try:
                rva = pe.get_rva_from_offset(idx)
                # read surrounding string
                end = idx
                step = 1 if enc == "ascii" else 2
                while end < len(data) and data[end:end+step] != b'\x00'*step and (end - idx) < 120:
                    end += step
                val = data[idx:end].decode(enc, 'replace')
                print(f"  [{enc:<8}] {rva:#08x}: {val!r}")
            except Exception:
                pass
            idx += 1

# Scan executable sections for adrp+ldr/add resolving to interesting IAT slots or strings, and dc instructions
print("\n=== SCAN EXECUTABLE SECTIONS ===")
target_iat = {rva: name for rva, name in iat.items() if any(k in name for k in ("Allocate", "Flush", "Map", "Cache", "Contiguous", "Mdl", "Iommu", "Physical"))}
for s in pe.sections:
    if not (s.Characteristics & 0x20000000):
        continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base_rva = s.VirtualAddress
    insns = list(md.disasm(raw, base_rva))
    for i, insn in enumerate(insns):
        if insn.mnemonic == "dc" or (insn.mnemonic == "sys" and "0x" in insn.op_str):
            print(f"  [CACHE-OP] {insn.address:#08x}: {insn.mnemonic} {insn.op_str}")
        if insn.mnemonic == "adrp" and i + 1 < len(insns):
            # parse page
            page = int(insn.op_str.split("#")[-1], 0)
            nxt = insns[i+1]
            reg = insn.op_str.split(",")[0].strip()
            if nxt.mnemonic == "ldr" and f"[{reg}" in nxt.op_str:
                if "#" in nxt.op_str:
                    off_str = nxt.op_str.split("#")[-1].rstrip("]")
                    try:
                        target = page + int(off_str, 0)
                        if target in target_iat:
                            print(f"  [IAT-REF] {insn.address:#08x}: {target_iat[target]} (via {nxt.mnemonic} {nxt.op_str})")
                    except ValueError:
                        pass
