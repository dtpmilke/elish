import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
pe = pefile.PE(path)
data = open(path, 'rb').read()

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
sec = next(s for s in pe.sections if s.Name.decode().strip('\x00') == 'PAGE')
raw = data[sec.PointerToRawData : sec.PointerToRawData + sec.SizeOfRawData]
base_va = pe.OPTIONAL_HEADER.ImageBase + sec.VirtualAddress

# 0x140262000 is at offset
start_va = 0x140262040
end_va = 0x140262160
start_off = start_va - base_va
length = end_va - start_va

for ins in md.disasm(raw[start_off : start_off + length], start_va):
    print(f"0x{ins.address:x}: {ins.mnemonic:8s} {ins.op_str}")
