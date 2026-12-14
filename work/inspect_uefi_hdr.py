import struct

with open(r"C:\elish-pc\work\dev\wifi-uefi\backup\Mu-elish-3c130a93.img", 'rb') as f:
    hdr = f.read(2048)

magic = hdr[:8]
print("Magic:", magic)
if magic.startswith(b'ANDROID!'):
    kernel_size, kernel_addr, ramdisk_size, ramdisk_addr = struct.unpack_from('<IIII', hdr, 8)
    print(f"kernel_size={kernel_size}, ramdisk_size={ramdisk_size}")
    page_size = struct.unpack_from('<I', hdr, 36)[0]
    print(f"page_size={page_size}")
