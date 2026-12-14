from audit import *
for at in (0x183428,0x1882a0):
    for i in range(at-96,at+104,8):
        x=struct.unpack_from("<Q",b,i)[0]
        r=x-p.OPTIONAL_HEADER.ImageBase
        print(hex(i),hex(r) if 0<r<len(b) else hex(x),b[r:r+52].replace(b"\0",b"") if 0<r<len(b) else "")
