import sys

with open(r"C:\elish-pc\work\SYSTEM", "rb") as f:
    data = f.read()

# Search for b'{4d36e968-e325-11ce-bfc1-08002be10318}\\0003' as UTF-16LE and ASCII
for target in [b'{4d36e968-e325-11ce-bfc1-08002be10318}\\0003',
               '{4d36e968-e325-11ce-bfc1-08002be10318}\\0003'.encode('utf-16le'),
               '{4d36e968-e325-11ce-bfc1-08002be10318}\\0002'.encode('utf-16le'),
               '{4d36e968-e325-11ce-bfc1-08002be10318}\\0001'.encode('utf-16le'),
               '{4d36e968-e325-11ce-bfc1-08002be10318}\\0000'.encode('utf-16le')]:
    idx = 0
    while True:
        idx = data.find(target, idx)
        if idx == -1: break
        # Try to show context
        s = max(0, idx - 40)
        e = min(len(data), idx + len(target) + 40)
        print(f"Target {target[:15]} found at 0x{idx:X}")
        print("  Snippet:", data[s:e])
        idx += len(target)
