import struct

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Search for b'ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250'
idx = 0
while True:
    idx = data.find(b'SUBSYS_MTP08250', idx)
    if idx == -1: break
    print(f"Found SUBSYS_MTP08250 at 0x{idx:X}")
    # Inspect nearby
    s = max(0, idx - 0x50)
    e = min(len(data), idx + 0x100)
    print("  Bytes:", data[s:e].decode('latin1', 'ignore'))
    idx += 10
