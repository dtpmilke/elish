import sys
import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def load_pe(path):
    data = open(path, 'rb').read()
    pe = pefile.PE(data=data, fast_load=False)
    return data, pe

def dump_imports(pe):
    for entry in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
        dll = entry.dll.decode('ascii', 'ignore')
        print(f"=== {dll} ===")
        for imp in entry.imports:
            name = imp.name.decode('ascii', 'ignore') if imp.name else f"ord_{imp.ordinal}"
            rva = imp.address - pe.OPTIONAL_HEADER.ImageBase
            print(f"  {rva:#08x}  {name}")

def disasm_rva(data, pe, start_rva, count=80):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = False
    off = pe.get_offset_from_rva(start_rva)
    code = data[off:off + count * 4]
    base = pe.OPTIONAL_HEADER.ImageBase
    for insn in md.disasm(code, start_rva):
        raw = insn.bytes.hex()
        extra = ""
        if insn.mnemonic in ("adrp",):
            pass
        print(f"  {insn.address:#08x} ({off + (insn.address - start_rva):#08x}): {raw}  {insn.mnemonic:<8} {insn.op_str}{extra}")

def find_strings(data, pe, substrs):
    for s in substrs:
        for enc in ('ascii', 'utf-16-le'):
            pat = s.encode(enc)
            idx = 0
            while True:
                idx = data.find(pat, idx)
                if idx == -1:
                    break
                rva = pe.get_rva_from_offset(idx)
                print(f"  [{enc}] {rva:#08x} (file {idx:#08x}): {s!r}")
                idx += 1

if __name__ == '__main__':
    cmd = sys.argv[1]
    path = sys.argv[2]
    data, pe = load_pe(path)
    if cmd == 'imports':
        dump_imports(pe)
    elif cmd == 'dis':
        rva = int(sys.argv[3], 0)
        cnt = int(sys.argv[4]) if len(sys.argv) > 4 else 80
        disasm_rva(data, pe, rva, cnt)
    elif cmd == 'str':
        find_strings(data, pe, sys.argv[3:])
