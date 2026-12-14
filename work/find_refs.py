import pefile

try:
    import capstone
    print("capstone available")
except ImportError:
    print("capstone not available")

path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
with open(path, 'rb') as f:
    data = f.read()

# Let's search for ADRP/ADD pairs targeting RVA 0x147980
# RVA 0x147980 page is 0x147000, page offset is 0x980
print("Target RVA: 0x147980")

# In ARM64, adrp xd, #page; add xd, xd, #offset (or ldr)
# Let's check relocations or scan for page offset 0x980
import struct

# Check relocations in PE
pe = pefile.PE(path)
matches = []
for base_reloc in pe.DIRECTORY_ENTRY_BASERELOC:
    for entry in base_reloc.entries:
        if entry.rva:
            # check what 8-byte pointer is at entry.rva
            # or if it's DIR64
            pass

# Direct 64-bit pointer search in entire binary:
va_bytes = struct.pack('<Q', 0x140147980)
idx = 0
while True:
    pos = data.find(va_bytes, idx)
    if pos == -1: break
    print(f"Direct pointer to DisableDCVS at file offset 0x{pos:x}")
    idx = pos + 1

va_bytes_clamp = struct.pack('<Q', 0x140342878)
idx = 0
while True:
    pos = data.find(va_bytes_clamp, idx)
    if pos == -1: break
    print(f"Direct pointer to MinClampPstate at file offset 0x{pos:x}")
    idx = pos + 1
