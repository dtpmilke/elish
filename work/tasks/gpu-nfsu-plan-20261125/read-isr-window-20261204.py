import ctypes as c
from collections import Counter
import importlib.util
import json
from pathlib import Path
from struct import unpack_from
import sys
from uuid import UUID

spec = importlib.util.spec_from_file_location("etw_base", Path(__file__).with_name("read-etl-events-20261204.py"))
etw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etw)
PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
IMAGE = UUID("2cb15d1d-5fc1-11d2-abe1-00a0c911f518").bytes_le
MODULES = {name.encode("utf-16-le"): name for name in ("qcdxkm8250.sys", "dxgkrnl.sys", "dxgmms2.sys", "qcpep.sys")}

class EventRecord(c.Structure):
    _fields_ = [
        ("header", etw.EventHeader), ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16), ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p), ("data", c.c_void_p), ("context", c.c_void_p),
    ]

def main(path, low, high):
    perf_all = Counter()
    perf_interval = Counter()
    dxg_interval = Counter()
    modules = {}
    interrupts = []

    @etw.RecordCallback
    def callback(pointer):
        event = pointer.contents
        provider = bytes(event.ProviderId)
        descriptor = event.DescriptorRemainder
        opcode = descriptor[3]
        in_window = low <= event.TimeStamp < high
        if provider == PERF:
            perf_all[opcode] += 1
            if in_window:
                perf_interval[opcode] += 1
            if opcode != 67 or not low - 3_000_000 <= event.TimeStamp <= high + 25_000_000:
                return
            record = c.cast(pointer, c.POINTER(EventRecord)).contents
            if not (event.Flags & 0x40 and record.data_size >= 18):
                return
            data = c.string_at(record.data, record.data_size)
            _, routine, claimed, vector = unpack_from("<QQBB", data)
            interrupts.append((event.TimeStamp, routine, claimed, vector))
        elif provider == IMAGE and event.Flags & 0x40:
            record = c.cast(pointer, c.POINTER(EventRecord)).contents
            data = c.string_at(record.data, record.data_size)
            for encoded, module in MODULES.items():
                if encoded in data.lower() and len(data) >= 16:
                    image_base, image_size = unpack_from("<QQ", data)
                    modules[module] = (image_base, image_size)
        elif provider == etw.DXG and in_window:
            if event.EventId in (177, 181, 381, 420):
                dxg_interval[event.EventId] += 1

    logfile = etw.TraceLogfile()
    logfile.LogFileName = str(Path(path).resolve(strict=True))
    logfile.ProcessTraceMode = 0x10000000
    logfile.EventRecordCallback = callback
    handle = etw.api.OpenTraceW(c.byref(logfile))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        status = etw.api.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if status:
            raise c.WinError(status)
    finally:
        etw.api.CloseTrace(handle)

    gpu_isrs = []
    summary = Counter()
    for ticks, routine, claimed, vector in interrupts:
        names = [name for name, (start, size) in modules.items() if start <= routine < start + size]
        if names:
            name = names[0]
            bucket = "during" if low <= ticks < high else "before" if ticks < low else "after"
            summary[f"{bucket}:{name}:{hex(routine - modules[name][0])}"] += 1
            gpu_isrs.append({"at": etw.format_time(ticks), "module": name, "rva": hex(routine - modules[name][0]), "claimed": claimed, "vector": vector})
    return {
        "perf_opcodes_in_trace": dict(sorted(perf_all.items())),
        "perf_opcodes_in_interval": dict(sorted(perf_interval.items())),
        "dxg_interrupt_related_events_in_interval": dict(dxg_interval),
        "module_ranges": {name: [hex(start), hex(size)] for name, (start, size) in modules.items()},
        "gpu_isrs": gpu_isrs, "gpu_isr_summary": dict(summary),
    }

if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])), indent=2))
