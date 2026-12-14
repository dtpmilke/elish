import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

iat = {}
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode('ascii', 'ignore')
    for imp in entry.imports:
        name = imp.name.decode('ascii', 'ignore') if imp.name else f"ord_{imp.ordinal}"
        iat[imp.address - pe.OPTIONAL_HEADER.ImageBase] = f"{dll}!{name}"

def disasm_all(raw, base):
    res = []
    for off in range(0, len(raw) - 3, 4):
        rva = base + off
        ins = list(md.disasm(raw[off:off+4], rva))
        if ins:
            res.append(ins[0])
        else:
            res.append(None)
    return res

thunks = {}
all_insns = {}
for s in pe.sections:
    if not (s.Characteristics & 0x20000000):
        continue
    raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    base = s.VirtualAddress
    for off in range(0, len(raw) - 3, 4):
        w = struct.unpack_from("<I", raw, off)[0]
        rva = base + off
        if (w & 0xFFF80000) == 0xD5080000:
            ins = list(md.disasm(raw[off:off+4], rva))
            if ins:
                print(f"  [SYS/DC] {rva:#08x}: {w:#010x}  {ins[0].mnemonic} {ins[0].op_str}")
        elif (w & 0xFFFFF000) == 0xD5033000:
            # DSB/DMB/ISB
            ins = list(md.disasm(raw[off:off+4], rva))
            if ins and ins[0].mnemonic in ("dsb", "dmb"):
                pass
    insns = disasm_all(raw, base)
    all_insns[s.Name.rstrip(b'\0').decode()] = insns
    pages = {}
    for i, insn in enumerate(insns):
        if insn is None:
            pages.clear()
            continue
        if insn.mnemonic == "adrp":
            reg, imm = [x.strip() for x in insn.op_str.split(",")]
            pages[reg] = (insn.address, int(imm.lstrip("#"), 0))
        elif insn.mnemonic == "ldr" and "[" in insn.op_str:
            parts = insn.op_str.split(",", 1)
            dst = parts[0].strip()
            mem = parts[1].strip()
            if mem.startswith("[") and mem.endswith("]"):
                inner = mem[1:-1].split(",")
                base_reg = inner[0].strip()
                off_val = 0
                if len(inner) > 1:
                    s_off = inner[1].strip()
                    if s_off.startswith("#"):
                        off_val = int(s_off.lstrip("#"), 0)
                    else:
                        continue
                if base_reg in pages and (insn.address - pages[base_reg][0]) <= 32:
                    target = pages[base_reg][1] + off_val
                    if target in iat:
                        print(f"  [IAT-LDR] {insn.address:#08x} (adrp {pages[base_reg][0]:#08x}): {iat[target]}")
                        if i + 1 < len(insns) and insns[i+1] and insns[i+1].mnemonic == "br" and insns[i+1].op_str.strip() == dst:
                            thunks[pages[base_reg][0]] = iat[target]
        elif insn.mnemonic in ("b", "bl", "ret", "br", "blr"):
            pages.clear()

print("\n=== THUNKS ===")
for rva, name in sorted(thunks.items()):
    print(f"  {rva:#08x}: {name}")

print("\n=== CALLS TO INTERESTING THUNKS ===")
interesting = {"MmAllocateContiguousMemorySpecifyCache", "KeFlushIoBuffers", "MmAllocatePagesForMdlEx", "MmFreeNonCachedMemory", "MmMapIoSpaceEx", "MmGetPhysicalAddress", "IoAllocateMdl", "MmBuildMdlForNonPagedPool", "IoGetIommuInterface"}
for sec, insns in all_insns.items():
    for insn in insns:
        if insn and insn.mnemonic in ("bl", "b"):
            tgt = int(insn.op_str.lstrip("#"), 0)
            if tgt in thunks:
                fn = thunks[tgt].split("!")[-1]
                if fn in interesting:
                    print(f"  {insn.address:#08x}: {insn.mnemonic} {tgt:#08x} -> {thunks[tgt]}")
