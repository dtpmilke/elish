import struct
p = r'C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys'
d = open(p,'rb').read()
# PE sections
pe = struct.unpack_from('<I', d, 0x3c)[0]
nsec = struct.unpack_from('<H', d, pe+6)[0]
opt = pe+24
sec = opt + struct.unpack_from('<H', d, opt-24+20)[0] if False else opt + struct.unpack_from('<H', d, pe+22)[0]
imgbase = struct.unpack_from('<Q', d, opt+24)[0]
print('imagebase', hex(imgbase))
secs=[]
o = opt + struct.unpack_from('<H', d, pe+20)[0]
for i in range(nsec):
    name = d[o:o+8].rstrip(b'\0').decode()
    vsz, va, rsz, rptr = struct.unpack_from('<IIII', d, o+8)
    secs.append((name, va, vsz, rptr, rsz))
    print(name, hex(va), hex(vsz), 'file', hex(rptr), hex(rsz))
    o += 40
def rva2file(rva):
    for name, va, vsz, rptr, rsz in secs:
        if va <= rva < va+max(vsz,rsz):
            return rptr + (rva-va), name
    return None, None
def q(rva):
    fo, name = rva2file(rva)
    if fo is None: return None
    v = struct.unpack_from('<Q', d, fo)[0]
    return v, name, fo
for rva in (0x1bbe88, 0x1bbe98):
    print(hex(rva), q(rva))
print('--- context 1bbe60..1bbee0')
for rva in range(0x1bbe60, 0x1bbee0, 8):
    r = q(rva)
    if r: print(hex(rva), hex(r[0]), r[1])
# search binary for 0x65a001 LE dword and word patterns
import re
needle = struct.pack('<I', 0x65a001)
idx=0
while True:
    i = d.find(needle, idx)
    if i<0: break
    print('dword 65a001 at file', hex(i))
    idx=i+1
