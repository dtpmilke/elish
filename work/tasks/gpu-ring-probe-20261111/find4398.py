import re,struct,sys
p='C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys'
d=open(p,'rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]; so=struct.unpack_from('<H',d,pe+20)[0]
S=[struct.unpack_from('<4I',d,pe+24+so+40*k+8) for k in range(ns)]
def rva(o):
    for vs,va,rs,ro in S:
        if ro<=o<ro+rs: return va+o-ro
for m in re.finditer(rb'[\x00-\x1f]\x73\x88\xd2',d):
    o=m.start()
    if o%4: continue
    print(hex(rva(o)), 'reg x%d'%d[o])
