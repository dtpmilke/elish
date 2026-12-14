#!/usr/bin/env python3
"""build-onedisp-driver.py <in.sys> [--out <out.sys>] - DRAFT of option 3 (driver patch), NOT signed, NOT applied.
Patch: .data dword at RVA 0x1b5d18 (file offset 0x1b3518) 2 -> 1 = MDP 6.2 platform descriptor display count
(entry 1 = type 6 'external' is dropped; entry 0 = type 1 panel stays first). Same end state as DisableExternal=4
but independent of registry/ACPI. Default = dry run (prints, writes nothing). --out writes the file.
Gate: pass --sha1 <hex> of the expected input build (the script stops on mismatch).
Review by arm64-reviewer + signing by the coordinator are required before any use (CLAUDE.md rule 4)."""
import hashlib
import struct
import sys

args = sys.argv[1:]
src = args[0]
out = args[args.index("--out") + 1] if "--out" in args else None
want = args[args.index("--sha1") + 1].lower() if "--sha1" in args else None
b = bytearray(open(src, "rb").read())
sha = hashlib.sha1(b).hexdigest()
print("input sha1", sha, "size", len(b))
if want and want != sha:
    sys.exit("STOP: sha1 gate failed, expected " + want)
OFF, OLD, NEW = 0x1B3518, 2, 1
cur = struct.unpack_from("<I", b, OFF)[0]
print("dword @0x%x = %d (expected %d)" % (OFF, cur, OLD))
if cur != OLD:
    sys.exit("STOP: unexpected current value")
lst = struct.unpack_from("<Q", b, OFF + 8)[0] - 0x140000000
print("list pointer rva 0x%x (expect 0x1b1e48)" % lst)


def pe_checksum(buf):
    pe = struct.unpack_from("<I", buf, 0x3C)[0]
    ck = pe + 0x58
    d = bytearray(buf)
    d[ck:ck + 4] = b"\0\0\0\0"
    if len(d) % 4:
        d += b"\0" * (4 - len(d) % 4)
    s = 0
    for (w,) in struct.iter_unpack("<I", bytes(d)):
        s += w
        s = (s & 0xFFFFFFFF) + (s >> 32)
    s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + len(buf)) & 0xFFFFFFFF, ck


struct.pack_into("<I", b, OFF, NEW)
csum, ck = pe_checksum(bytes(b))
print("PE checksum field @0x%x: old 0x%08x new 0x%08x" % (ck, struct.unpack_from("<I", b, ck)[0], csum))
struct.pack_into("<I", b, ck, csum)
print("output sha1", hashlib.sha1(b).hexdigest())
if out:
    open(out, "wb").write(b)
    print("written", out, "(UNSIGNED - needs review and signing)")
else:
    print("dry run: nothing written")
