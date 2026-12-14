with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/live_dsdt.aml', 'rb') as f:
    data = f.read()

idx = data.find(b'SCSS')
print('SCSS offset:', hex(idx))

# Search backwards for ScopeOp (0x10) or DeviceOp (0x5b, 0x82)
for i in range(idx - 1, max(0, idx - 500), -1):
    if data[i] == 0x10: # ScopeOp
        name = data[i+2:i+10]
        print(f'Possible ScopeOp at {hex(i)}: {name}')
    elif data[i] == 0x5b and data[i+1] == 0x82: # DeviceOp
        name = data[i+3:i+12]
        print(f'Possible DeviceOp at {hex(i)}: {name}')
