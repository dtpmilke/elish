import pefile
import struct

path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
pe = pefile.PE(path)

# Print sections
for s in pe.sections:
    name = s.Name.decode().strip('\x00')
    print(f"Section {name:8s}: Raw=0x{s.PointerToRawData:x}..0x{s.PointerToRawData+s.SizeOfRawData:x}, VA=0x{s.VirtualAddress:x}..0x{s.VirtualAddress+s.Misc_VirtualSize:x}")

def rva_to_file_offset(rva):
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + s.Misc_VirtualSize:
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None

def file_offset_to_rva(offset):
    for s in pe.sections:
        if s.PointerToRawData <= offset < s.PointerToRawData + s.SizeOfRawData:
            return s.VirtualAddress + (offset - s.PointerToRawData)
    return None

dcvs_offset = 0x145f80
dcvs_rva = file_offset_to_rva(dcvs_offset)
dcvs_va = pe.OPTIONAL_HEADER.ImageBase + dcvs_rva
print(f"DisableDCVS: offset=0x{dcvs_offset:x}, RVA=0x{dcvs_rva:x}, VA=0x{dcvs_va:x}")

minclamp_offset = 0x2ae878
minclamp_rva = file_offset_to_rva(minclamp_offset)
minclamp_va = pe.OPTIONAL_HEADER.ImageBase + minclamp_rva
print(f"MinClampPstate: offset=0x{minclamp_offset:x}, RVA=0x{minclamp_rva:x}, VA=0x{minclamp_va:x}")
