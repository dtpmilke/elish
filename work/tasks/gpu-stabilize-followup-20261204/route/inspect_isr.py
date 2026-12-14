import argparse
import ctypes as c
from collections import Counter
from pathlib import Path
from struct import unpack_from
import sys
from uuid import UUID

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "gpu-swarm-20261204" / "etl-forensics"))
from exact_forensics_report_data import DXG, EventRecord, RecordCallback, TraceLogfile, advapi, fmt


PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
IMAGE = UUID("2cb15d1d-5fc1-11d2-abe1-00a0c911f518").bytes_le
MODULES = ("qcdxkm8250.sys", "dxgkrnl.sys", "dxgmms2.sys", "ntoskrnl.exe")


class PropertyDescriptor(c.Structure):
    _fields_ = [("Name", c.c_uint64), ("Index", c.c_uint32), ("Reserved", c.c_uint32)]


tdh = c.WinDLL("tdh")
tdh.TdhGetPropertySize.argtypes = [c.POINTER(EventRecord), c.c_uint32, c.c_void_p, c.c_uint32,
                                 c.POINTER(PropertyDescriptor), c.POINTER(c.c_uint32)]
tdh.TdhGetProperty.argtypes = [c.POINTER(EventRecord), c.c_uint32, c.c_void_p, c.c_uint32,
                             c.POINTER(PropertyDescriptor), c.c_uint32, c.c_void_p]


def property_bytes(record, field):
    name = c.create_unicode_buffer(field)
    descriptor = PropertyDescriptor(c.addressof(name), 0xFFFFFFFF, 0)
    size = c.c_uint32()
    status = tdh.TdhGetPropertySize(record, 0, None, 1, c.byref(descriptor), c.byref(size))
    if status:
        return f"TDH error {status}"
    data = (c.c_ubyte * size.value)()
    status = tdh.TdhGetProperty(record, 0, None, 1, c.byref(descriptor), size, data)
    return f"TDH error {status}" if status else bytes(data).hex()


def inspect(path, lead_ms):
    ranges = set()
    image_evidence = {}
    isrs = []
    timeouts = []
    isr_shapes = Counter()
    examples = {}

    @RecordCallback
    def on_record(pointer):
        record = pointer.contents
        header = record.header
        provider = bytes(header.ProviderId)
        opcode = header.DescriptorRemainder[3]
        version = header.DescriptorRemainder[0]
        if provider == PERF and opcode == 67:
            isr_shapes[(version, record.data_size, bool(header.Flags & 0x40))] += 1
            if not header.Flags & 0x40 or not record.data or version != 2 or record.data_size != 20:
                return
            raw = c.string_at(record.data, record.data_size)
            _, routine, claimed, vector, _ = unpack_from("<QQBHB", raw)
            isrs.append((header.TimeStamp, routine, claimed, vector))
            key = (version, record.data_size)
            if key not in examples:
                fields = ("InitialTime", "Routine", "ReturnValue", "Vector", "Reserved")
                examples[key] = (raw.hex(), {name: property_bytes(pointer, name) for name in fields})
        elif (provider == IMAGE and opcode in (2, 3, 4, 10) and header.Flags & 0x40
              and record.data and record.data_size >= 16):
            raw = c.string_at(record.data, record.data_size)
            for module in MODULES:
                if module in raw.decode("utf-16le", errors="ignore").lower():
                    base, size = unpack_from("<QQ", raw)
                    key = (module, base, size)
                    ranges.add(key)
                    if key not in image_evidence and module in ("dxgkrnl.sys", "qcdxkm8250.sys"):
                        fields = ("ImageChecksum", "TimeDateStamp")
                        image_evidence[key] = (version, {name: property_bytes(pointer, name) for name in fields})
        elif (provider == DXG and header.EventId == 540 and version == 0 and header.Flags & 0x40
              and record.data and record.data_size >= 32):
            _, node, engine, done, sent = unpack_from("<QIIQQ", c.string_at(record.data, 32))
            if (node, engine) == (0, 0):
                timeouts.append((header.TimeStamp, done, sent))

    trace = TraceLogfile()
    trace.LogFileName = str(path.resolve(strict=True))
    trace.ProcessTraceMode = 0x10000000
    trace.EventRecordCallback = on_record
    handle = advapi.OpenTraceW(c.byref(trace))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        status = advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if status:
            raise c.WinError(status)
    finally:
        advapi.CloseTrace(handle)

    print(path.name, "lost", trace.EventsLost, "ISR67 decoded", len(isrs), "shapes", dict(isr_shapes))
    for key, example in examples.items():
        print("ISR schema", key, example)
    print("Image ranges", [(module, hex(base), hex(size)) for module, base, size in sorted(ranges)])
    print("Image evidence", image_evidence)
    for stamp, done, sent in timeouts:
        counts = Counter()
        for at, routine, claimed, vector in isrs:
            if not stamp - lead_ms * 10_000 <= at < stamp:
                continue
            matches = [(module, hex(routine - base)) for module, base, size in ranges if base <= routine < base + size]
            tag = matches[0] if len(matches) == 1 else ("unresolved", hex(routine))
            counts[tag, claimed, vector] += 1
        print(fmt(stamp), "fence", done, sent, "pre-ms", lead_ms, "total", counts.total())
        print("  graphics:", [(key, count) for key, count in counts.most_common() if key[0][0].startswith(("qcdx", "dxg"))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--lead-ms", type=float, default=2050)
    args = parser.parse_args()
    inspect(args.path, args.lead_ms)
