import binascii, hashlib

with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/live_dsdt.reg', 'rb') as f:
    text = f.read().decode('utf-16', errors='ignore')

lines = text.splitlines()
hex_str = ''
capturing = False
for line in lines:
    if '"00000000"=hex:' in line:
        capturing = True
        hex_str += line.split('hex:')[1].replace('\\', '').replace(',', '').strip()
    elif capturing:
        if line.startswith('  '):
            hex_str += line.strip().replace('\\', '').replace(',', '').strip()
        else:
            break

raw = binascii.unhexlify(hex_str)
print('Live DSDT Length:', len(raw))
h = hashlib.sha1(raw).hexdigest()
print('Live DSDT SHA1:', h)

with open('/mnt/c/elish-pc/work/tasks/slpi-uefi-20261123/live_dsdt.aml', 'wb') as f:
    f.write(raw)

idx = raw.find(b'SCSS')
print('SCSS index in live DSDT:', hex(idx))
sub = raw[idx:idx+150]
sta = sub.find(b'_STA')
print('_STA offset from SCSS:', hex(sta))
print('Around _STA:', sub[sta:sta+15].hex())
