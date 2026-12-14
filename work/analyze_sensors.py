import pefile, struct, capstone

pe_path = r"C:\elish-pc\data\xe\elish-sensors\pep\qcpep8250.icb3-slpi.signed.sys"

with open(pe_path, "rb") as f:
    data = f.read()

# Search for "Sensors" string:
idx = 0
s_offsets = []
while True:
    idx = data.find(b"Sensors\x00", idx)
    if idx == -1: break
    s_offsets.append(idx)
    idx += 8

print(f"Sensors offsets: {[hex(x) for x in s_offsets]}")

# PE RVA mapping
pe = pefile.PE(pe_path)
for section in pe.sections:
    name = section.Name.decode().strip('\x00')
    print(f"Section {name}: Raw {hex(section.PointerToRawData)}..{hex(section.PointerToRawData + section.SizeOfRawData)}, Virt {hex(section.VirtualAddress)}..{hex(section.VirtualAddress + section.Misc_VirtualSize)}")

# Let's see what references 0x1668a4 or the RVA of Sensors
# In file, offset 0x1668a4 is in .rdata.
# Let's find section for 0x1668a4
rdata_sec = None
for s in pe.sections:
    if s.PointerToRawData <= 0x1668a4 < s.PointerToRawData + s.SizeOfRawData:
        rdata_sec = s
        break

if rdata_sec:
    rva = 0x1668a4 - rdata_sec.PointerToRawData + rdata_sec.VirtualAddress
    print(f"Sensors file offset 0x1668a4 -> RVA {hex(rva)}")
    
    # Search for pointers to this RVA in data/rdata/text
    ptr_val = pe.OPTIONAL_HEADER.ImageBase + rva
    print(f"VA: {hex(ptr_val)}")
    ptr_bytes = struct.pack("<Q", ptr_val)
    ptr_idx = 0
    while True:
        ptr_idx = data.find(ptr_bytes, ptr_idx)
        if ptr_idx == -1: break
        print(f"Pointer to Sensors at file offset {hex(ptr_idx)}")
        ptr_idx += 8
