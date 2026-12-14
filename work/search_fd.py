import re

with open(r"C:\elish-pc\work\SILICIUM_UEFI.fd-bootshim", 'rb') as f:
    data = f.read()

print("FD size:", len(data))

# Search for strings
pattern = re.compile(b'(?:[\x20-\x7e]\x00){4,}')
found = set()
for m in pattern.finditer(data):
    try:
        s = m.group(0).decode('utf-16le')
        if any(k in s.lower() for k in ['boot', 'efi', 'pcie', 'gpio', 'dsdt', 'acpi', 'reset', 'touch', 'watchdog', 'error', 'fail']):
            found.add(s)
    except:
        pass

print(f"Found {len(found)} matching strings:")
for s in sorted(found)[:50]:
    print(" ", s)
