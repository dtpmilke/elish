with open('/mnt/win/Windows/ntbtlog.txt', 'rb') as f:
    text = f.read().decode('utf-16', errors='ignore')

lines = text.splitlines()
print(f'Total lines: {len(lines)}')

# Find "Service Pack" or date markers to isolate the last boot
boots = []
for i, l in enumerate(lines):
    if 'Microsoft (R) Windows (R)' in l or 'BOOTLOG_LOADED' in l and i == 0:
        boots.append(i)

print('Boot markers at:', boots)
last_boot_idx = boots[-1] if boots else 0
print(f'Last boot starts at line {last_boot_idx}:')
for l in lines[last_boot_idx:][:15]:
    print(' ', l)

print('...\nLast 25 lines of last boot:')
for l in lines[-25:]:
    print(' ', l)
