from audit import *
for t in [0x178500,0x17aa60,0x1573d0,0x1573e8,0x154940,0x1675f8,0x16d3b0,0x16d3b8]:
    pointers=[m.start() for m in re.finditer(re.escape(struct.pack("<Q",p.OPTIONAL_HEADER.ImageBase+t)),b)]
    print("lit",hex(t),b[t:t+36],list(map(hex,pointers)))
    for x,y,z in refs(p,b,[t]+pointers):print("ref",hex(x),hex(y),hex(z))
