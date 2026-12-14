import shutil
import struct

orig = r"C:\elish-pc\work\FlatOut2.exe"
bak = r"C:\elish-pc\work\FlatOut2.exe.orig"
out = r"C:\elish-pc\work\FlatOut2_patched.exe"

shutil.copy2(orig, bak)
d = bytearray(open(orig, "rb").read())

imgbase = 0x00400000
# Check exact target bytes at 0x152860 (VA 0x00552860)
assert bytes(d[0x152860:0x152865]) == bytes.fromhex("8b0e8b5104"), d[0x152860:0x152865].hex()

# Increase .text VirtualSize to cover cave at file offset 0x251DE0 (VA 0x00651DE0)
e = struct.unpack_from("<I", d, 0x3C)[0]
optsz = struct.unpack_from("<H", d, e + 0x14)[0]
sec_off = e + 0x18 + optsz
vsz, va, rsz, roff = struct.unpack_from("<IIII", d, sec_off + 8)
assert va == 0x1000 and roff == 0x1000
new_vsz = 0x250E20  # covers up to 0x251E20 < 0x252000
struct.pack_into("<I", d, sec_off + 8, new_vsz)

cave_foff = 0x251DE0
cave_va = imgbase + cave_foff  # 0x00651DE0

# Build cave code:
#   8B 0E                 mov ecx, [esi]
#   81 F9 00 00 01 00     cmp ecx, 0x10000
#   0F 82 <rel32>         jb 0x00552875
#   8B 51 04              mov edx, [ecx+4]
#   E9 <rel32>            jmp 0x00552865

code = bytearray()
code += bytes.fromhex("8B0E")
code += bytes.fromhex("81F900000100")
jb_next_va = cave_va + len(code) + 6
rel_skip = 0x00552875 - jb_next_va
code += b"\x0F\x82" + struct.pack("<i", rel_skip)
code += bytes.fromhex("8B5104")
jmp_next_va = cave_va + len(code) + 5
rel_back = 0x00552865 - jmp_next_va
code += b"\xE9" + struct.pack("<i", rel_back)

d[cave_foff:cave_foff + len(code)] = code

# Patch 0x00552860: E9 <rel32 to cave_va>
rel_to_cave = cave_va - (0x00552860 + 5)
d[0x152860:0x152865] = b"\xE9" + struct.pack("<i", rel_to_cave)

open(out, "wb").write(d)
print(f"Patched successfully! Cave at 0x{cave_va:08X} ({len(code)} bytes)")
