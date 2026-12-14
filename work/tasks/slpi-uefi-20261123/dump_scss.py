import re

with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/DSDT-h0on-slpi.aml', 'rb') as f:
    data = f.read()

for offset in [0x44d30, 0x44dd0, 0x62c90]:
    print(f'=== Offset {hex(offset)} ===')
    sub = data[offset:offset+100]
    for m in re.finditer(b'[A-Za-z0-9_\\\\.&]{3,}', sub):
        print(f'  {hex(offset + m.start())}: {m.group().decode("latin1")}')
