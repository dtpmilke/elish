import re

path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
with open(path, 'rb') as f:
    data = f.read()

for term in [b'DisableDCVS', b'MinClampPstate', b'MaxClampPstate', b'ForceActive', b'PreventPowerCollapse', b'StablePowerPstate']:
    pos_asc = data.find(term)
    pos_uni = data.find(term.decode().encode('utf-16le'))
    print(f"{term.decode()}: ASCII=0x{pos_asc:x} if found ({pos_asc}), Uni=0x{pos_uni:x} if found ({pos_uni})")
