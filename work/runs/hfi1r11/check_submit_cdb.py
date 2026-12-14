"""Execute the optional r11 format strings on a copy of a local ARM64 minidump."""
import struct
import sys
import tempfile
from pathlib import Path

from submission import commands

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "hfi1r10"))
from verify_engine import CDB, DUMP, debug


def run():
    data = bytearray(DUMP.read_bytes())
    count, directory = struct.unpack_from("<II", data, 8)
    streams = {kind: rva for kind, _, rva in (
        struct.unpack_from("<III", data, directory + 12 * i) for i in range(count))}
    thread = streams[3] + 4
    context, = struct.unpack_from("<I", data, thread + 44)
    memory, size, raw = struct.unpack_from("<QII", data, streams[5] + 20)
    if size < 0x40:
        raise ValueError("fixture no longer contains the argument buffer")
    for reg in (1, 23, 31):  # x1, x23 and sp
        struct.pack_into("<Q", data, context + 8 + 8 * reg, memory)
    struct.pack_into("<Q", data, thread + 16, memory)
    struct.pack_into("<IIIII", data, raw + 0x28, 0x223, 1, 0, 0x12, 0)
    struct.pack_into("<I", data, raw, 1)
    struct.pack_into("<III", data, raw + 8, 0x223, 0, 0)
    lines = [cmd.partition(' "')[2][:-1].replace(r'\"', '"').removesuffix("; gc")
             for cmd in commands(0)]
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        folder = Path(temp)
        for label, expected in (("match", 5), ("other", 0)):
            if label == "other":
                struct.pack_into("<I", data, raw, 2)
                struct.pack_into("<I", data, raw + 0x34, 1)
            dump = folder / (label + ".dmp")
            dump.write_bytes(data)
            output = debug(CDB, folder, label, [".ecxr", *lines, "q"], ["-z", str(dump)])
            rows = [line for line in output.splitlines() if line.startswith("R11-")]
            if len(rows) != expected or any("fence=223" not in line for line in rows):
                raise ValueError(output[-4500:])
            print(f"{label}: {len(rows)} rows")


if __name__ == "__main__":
    run()
