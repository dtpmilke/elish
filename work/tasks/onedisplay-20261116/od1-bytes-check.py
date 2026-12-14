
import sys, struct
d = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]
opt = struct.unpack_from('<H', d, pe + 20)[0]
secs = []
o = pe + 24 + opt
for i in range(nsec):
    name = d[o:o+8].rstrip(b'\0').decode()
    vsz, va, rsz, raw = struct.unpack_from('<IIII', d, o + 8)
    secs.append((name, va, vsz, raw)); o += 40
def rd(rva):
    for n, va, vsz, raw in secs:
        if va <= rva < va + vsz:
            return n, d[raw + rva - va: raw + rva - va + 4].hex()
for rva, exp in ((0xd6998, '931a00b9'), (0xd699c, 'ff830291'), (0xd673c, 'e97640f9'), (0xd6728, '880300d0'), (0xd66e0, 'fa1500b4')):
    n, b = rd(rva)
    print(hex(rva), n, b, 'OK' if b == exp else 'MISMATCH exp ' + exp)
