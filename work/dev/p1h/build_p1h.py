import struct,hashlib,sys
def pe_checksum(b):
    pe=struct.unpack_from('<I',b,0x3c)[0]; ck=pe+0x58
    d=bytearray(b); d[ck:ck+4]=b'\0\0\0\0'
    if len(d)%4: d+=b'\0'*(4-len(d)%4)
    s=0
    for (w,) in struct.iter_unpack('<I',bytes(d)):
        s+=w; s=(s&0xffffffff)+(s>>32)
    s=(s&0xffff)+(s>>16); s=(s&0xffff)+(s>>16)
    return (s+len(b))&0xffffffff, ck
rd=lambda p:open(p,'rb').read()
g=rd('p1g/qcdxkm8250-s4a-p1g.unsigned.sys'); e=rd('p1e/qcdxkm8250-s4a-p1e.unsigned.sys')
# validate checksum function on both inputs
for n,b in (('p1g',g),('p1e',e)):
    c,ck=pe_checksum(b); st=struct.unpack_from('<I',b,ck)[0]
    print(n,'stored',hex(st),'calc',hex(c)); assert st==c
h=bytearray(g)
assert g[0x2270b5]!=e[0x2270b5]; h[0x2270b5]=e[0x2270b5]
c,ck=pe_checksum(bytes(h)); struct.pack_into('<I',h,ck,c)
open('p1h/qcdxkm8250-s4a-p1h.unsigned.sys','wb').write(h)
print('p1h sha1',hashlib.sha1(h).hexdigest(),'checksum',hex(c))
d=[hex(i) for i in range(len(h)) if h[i]!=g[i]]; print('diff vs p1g',d)
d=[hex(i) for i in range(len(h)) if h[i]!=e[i]]; print('diff vs p1e',d)
print('byte 0x2270b4..8: g',g[0x2270b4:0x2270b8].hex(),'h',bytes(h[0x2270b4:0x2270b8]).hex())
