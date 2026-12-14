from trace import *
for a in range(0x101000,0x109000,4):
    w=struct.unpack_from("<I",b,a)[0]
    if w&0xfffffc00 ==0xf9004400:
        window(a-12,a+8)
for s in p.sections:
    if not s.Characteristics&0x20000000: continue
    for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
        w=struct.unpack_from("<I",b,a)[0]
        if w&0xfffffc00 in (0xb90e7000,0xb94e7000,0x9139c000):
            window(a,a+4)
