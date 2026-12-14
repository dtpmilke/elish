import zlib

with open(r"C:\elish-pc\work\dev\wifi-uefi\backup\Mu-elish-3c130a93.img", 'rb') as f:
    data = f.read()

idx = 2048
d = zlib.decompressobj(wbits=31)
decomp1 = d.decompress(data[idx:])
tail = d.unused_data
print("Tail length:", len(tail))
print("Tail header:", tail[:32].hex(), tail[:32])

# Try decompress tail
if tail.startswith(b'\x1f\x8b'):
    d2 = zlib.decompressobj(wbits=31)
    decomp2 = d2.decompress(tail)
    print("Decompressed tail length:", len(decomp2))
