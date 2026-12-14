with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/live_dsdt.aml', 'rb') as f:
    data = f.read()

idx = 0
while True:
    idx = data.find(b'PSUB', idx)
    if idx == -1: break
    print(f'PSUB at {hex(idx)}: {data[idx-10:idx+40]}')
    idx += 4
