from audit import *
base=p.OPTIONAL_HEADER.ImageBase
print("multiplier",struct.unpack_from("<II",b,0x1ee580))
for at in [0x1bd850,0x1c0530,0x1c0950]:
    for i in range(at-64,at+40,8):
        x=struct.unpack_from("<Q",b,i)[0]
        r=x-base
        print(hex(i),hex(r) if 0<r<len(b) else hex(x),b[r:r+36].split(b"\0")[0] if 0<r<len(b) else "")
    for pc,y,t in refs(p,b,range(at-64,at+8,8)):print("table_ref",hex(pc),hex(y),hex(t))
for x in [0x1ede28,0x1ede30]:
    print("parser",hex(x),[hex(m.start()) for m in re.finditer(re.escape(struct.pack("<Q",base+x)),b)])
