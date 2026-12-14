"""Check flip command registration and field decoding on a local synthetic dump."""
import os
from pathlib import Path
import re
import struct
import tempfile

from flip import make_points
from verify_engine import BASE, CDB, DUMP, OWNER, debug


def run():
    points = make_points(BASE, OWNER)
    original = bytearray(DUMP.read_bytes())
    n, offset = struct.unpack_from("<II", original, 8)
    streams = {k: p for k, _, p in struct.iter_unpack("<III", original[offset:offset+n*12])}
    thread = streams[3] + 4
    context, = struct.unpack_from("<I", original, thread + 44)
    mem, size, raw = struct.unpack_from("<QII", original, streams[5] + 20)
    if size < 0x1300:
        raise ValueError("archived ARM64 fixture layout changed")
    for reg in (1, 9, 14, 19, 20, 22, 23, 31):
        struct.pack_into("<Q", original, context+8+8*reg, mem)
    for reg, value in ((8, 0x100000002), (30, BASE+0xbc84)):
        struct.pack_into("<Q", original, context+8+8*reg, value)
    struct.pack_into("<Q", original, thread + 16, mem)
    struct.pack_into("<II", original, raw, 10, 0x23)
    struct.pack_into("<Q", original, raw + 8, 0x100000002)
    struct.pack_into("<I", original, raw + 0x98, 10)
    struct.pack_into("<I", original, raw + 0x1290, 1)
    struct.pack_into("<Q", original, raw + 0x1298, mem)
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        folder = Path(tmp).resolve()
        commands = [p.install() for p in points] + ["bl", "bc *", "q"]
        listing = debug(CDB, folder, "inventory", commands, [os.environ["ComSpec"], "/d", "/c", "exit"])
        rows = "\n".join(s for s in listing.splitlines() if re.match(r"^\s*\d+ [ed] ", s))
        if not all(point.matches(rows) for point in points):
            raise ValueError("CDB breakpoint inventory mismatch")
        for label, count in (("covered", 7), ("unmatched", 4)):
            if label == "unmatched":
                for off in (0, 0x98, 0x1290):
                    struct.pack_into("<I", original, raw + off, 3)
            dump = folder / (label+".dmp")
            dump.write_bytes(original)
            commands = [".ecxr", *[p.body.removesuffix("; gc") for p in points], "q"]
            out = debug(CDB, folder, label, commands, ["-z", str(dump)])
            events = [line for line in out.splitlines() if line.startswith("R11-")]
            if len(events) != count:
                raise ValueError(out[-6000:])
            if label == "covered" and not any("target=23 " in line and "R11-FLIP_ROUTE" in line for line in events):
                raise ValueError("single-target route incorrectly decoded")
            if not any("present=0000000100000002" in line and "R11-FLIP_NOTIFY_ITEM" in line for line in events):
                raise ValueError("64-bit notification PresentId incorrectly decoded")
            print(f"{label}: {len(events)} decoded records")


if __name__ == "__main__":
    run()
