from bisect import bisect_left
import ctypes as c
from pathlib import Path
from struct import Struct
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gpu-swarm-20261204" / "etl-forensics"))
from exact_forensics_report_data import DXG, RecordCallback, TraceLogfile, advapi, fmt


LAYOUTS = {
    (22, 0): Struct("<QI"),
    (105, 0): Struct("<I"),
    (106, 0): Struct("<I"),
    (175, 1): Struct("<Q8xIQI"),
    (176, 0): Struct("<QIQIB"),
    (177, 1): Struct("<QIQIIIQI"),
    (178, 1): Struct("<QII"),
    (467, 0): Struct("<QII"),
    (540, 0): Struct("<QIIQQ"),
    (547, 0): Struct("<QI"),
    (548, 0): Struct("<QII"),
}


def load(path):
    events = []

    @RecordCallback
    def on_record(reference):
        record = reference.contents
        header = record.header
        if bytes(header.ProviderId) != DXG or not record.data or not header.Flags & 0x40:
            return
        layout = LAYOUTS.get((header.EventId, header.DescriptorRemainder[0]))
        if layout and record.data_size >= layout.size:
            fields = layout.unpack(c.string_at(record.data, layout.size))
            events.append((header.TimeStamp, header.EventId, header.ProcessId, header.ThreadId, fields))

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
    return sorted(events), trace.EventsLost


def summarize(path):
    events, lost = load(path)
    stamps = [event[0] for event in events]
    print(path.name, "lost", lost)
    for timeout, event_id, pid, thread, payload in events:
        if event_id != 540:
            continue
        adapter, node, engine, completed, submitted = payload
        start = bisect_left(stamps, timeout - 22_000_000)
        end = bisect_left(stamps, timeout + 3_000_000)
        window = events[start:end]
        print(fmt(timeout), f"PID/TID={pid}/{thread} Node={node} Engine={engine}", "fences", completed, submitted)
        contexts = {values[0] for when, kind, proc, tid, values in window
                    if kind == 177 and (proc, tid) == (pid, thread) and when >= timeout
                    and completed < values[2] <= submitted and values[1] == 0}
        for when, kind, proc, tid, values in window:
            if kind in (547, 548) and values[0] == adapter:
                match = True
            elif kind in (105, 106, 467) and (proc, tid) == (pid, thread):
                match = True
            elif kind in (22, 178) and values[0] in contexts:
                match = True
            elif kind in (175, 176, 177):
                match = values[0] in contexts and completed < values[2] <= submitted
                match |= values[1] != 0 and (when >= timeout or values[0] in contexts)
                match |= kind == 177 and values[4] == 2
            else:
                match = False
            if match:
                rendered = tuple(hex(val) if val > 0xFFFF else val for val in values)
                print(f"{fmt(when)} {((when-timeout)/10000):+12.4f} ms {kind:3d} {proc:5d}/{tid:<5d} {rendered}")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
