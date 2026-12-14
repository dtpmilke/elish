from trace import *
def data(a,n):
    base=p.OPTIONAL_HEADER.ImageBase
    for i in range(a,a+n,8):
        v=struct.unpack_from("<Q",b,i)[0]
        print(hex(i),hex(v-base) if base<=v<base+len(b) else hex(v))
data(0x18a6a8,0x38)
a=struct.unpack_from("<Q",b,0x18a6c8)[0]-p.OPTIONAL_HEADER.ImageBase
if 0<a<len(b):data(a,0x140)
data(0x18a5c8,0xe0)
print("branches", [hex(0x112a5c+4*x) for x in struct.unpack_from("<4b",b,0x112a5c)])
