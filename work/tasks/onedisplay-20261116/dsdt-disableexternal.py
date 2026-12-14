#!/usr/bin/env python3
"""dsdt-disableexternal.py <DSDT.aml> [--out <new.aml>] - DRAFT of option 2 (ACPI REGR DISPLAY DisableExternal), dry run by default.
Finds the package {"DisableExternal", Zero} and shows the minimal edit. NOTE: DisableExternal=4 is 'BytePrefix 04' (2 bytes) vs
Zero (1 byte) - not an equal-length change; the correct route = iasl recompile of the decompiled DSL (Zero -> 0x04) and a full
image rebuild. The equal-length trick Zero -> Ones (0xFF = all bits set) is shown only as an UNTESTED alternative
(Ones = 0xFFFFFFFFFFFFFFFF in a rev-2 DSDT; the driver reads a DWORD, behaviour not verified).
Checksum byte at offset 9 is recomputed so that sum(all bytes) % 256 == 0."""
import hashlib
import re
import sys

args = sys.argv[1:]
src = args[0]
out = args[args.index("--out") + 1] if "--out" in args else None
d = bytearray(open(src, "rb").read())
print("input sha1", hashlib.sha1(d).hexdigest(), "size", len(d), "sum%256 =", sum(d) % 256)
hits = [m for m in re.finditer(rb"\x0dDisableExternal\x00", d)]
print("DisableExternal packages:", [hex(m.start()) for m in hits])
if len(hits) != 1:
    sys.exit("STOP: expected exactly one occurrence")
v = hits[0].end()
print("value byte @0x%x = 0x%02x (Zero=0x00); preceding bytes %s" % (v, d[v], d[hits[0].start() - 3:hits[0].start()].hex()))
if d[v] != 0x00:
    sys.exit("STOP: value is not Zero")
d[v] = 0xFF
d[9] = (d[9] - (sum(d) % 256)) % 256
print("UNTESTED equal-length variant Zero->Ones: checksum byte now 0x%02x, sum%%256 = %d" % (d[9], sum(d) % 256))
if out:
    open(out, "wb").write(d)
    print("written", out)
else:
    print("dry run: nothing written")
