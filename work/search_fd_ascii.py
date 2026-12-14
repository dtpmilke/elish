import re

with open(r"C:\elish-pc\work\SILICIUM_UEFI.fd-bootshim", 'rb') as f:
    data = f.read()

pattern = re.compile(b'[\x20-\x7e]{5,}')
found = set()
for m in pattern.finditer(data):
    s = m.group(0).decode('latin1')
    if any(k in s.lower() for k in ['boot', 'efi', 'pcie', 'gpio', 'dsdt', 'acpi', 'reset', 'touch', 'watchdog', 'error', 'fail']):
        found.add(s)

print(f"Found {len(found)} matching ASCII strings:")
for s in sorted(found)[:50]:
    print(" ", s)
