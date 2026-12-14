import argparse
import ctypes as c
from datetime import datetime
import importlib.util
import json
from pathlib import Path
from struct import unpack_from

base = Path(__file__).with_name("read-etl-events-20261204.py")
module_spec = importlib.util.spec_from_file_location("etw_base", base)
etw = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(etw)

class EventRecord(c.Structure):
    _fields_ = [
        ("header", etw.EventHeader), ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16), ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p), ("data", c.c_void_p), ("context", c.c_void_p),
    ]

# Packed payloads from the DxgKrnl provider manifest for the event versions below.
PARSERS = {
    (22, 0): ("<QI", ("context", "attempt_result")),
    (175, 1): ("<QQIQI", ("context", "queue_context", "packet_type", "fence", "sequence")),
    (176, 0): ("<QIQII", ("context", "packet_type", "fence", "sequence", "preempted")),
    (177, 1): ("<QIQIIIQI", ("context", "packet_type", "fence", "sequence", "interrupt_type", "quantum_status", "va", "page_fault_flags")),
    (178, 1): ("<QIIQIII", ("context", "packet_type", "sequence", "size", "allocations", "patches", "present")),
    (180, 1): ("<QIIIIQ", ("context", "packet_type", "sequence", "preempted", "timed_out", "queue_packet")),
    (538, 0): ("<QQ", ("adapter", "task_id")),
    (540, 0): ("<QIIQQII", ("adapter", "node", "engine", "completed_fence", "submitted_fence", "pending_suspend", "ready_interactive")),
    (547, 0): ("<QI", ("adapter", "flags")),
    (548, 0): ("<QII", ("adapter", "flags", "status")),
}
WATCHED = {event_id for event_id, _ in PARSERS}

def read_events(path, at):
    limit = int((datetime.fromisoformat(at) - etw.EPOCH).total_seconds() * 10_000_000)
    rows = []
    issues = []

    @etw.RecordCallback
    def callback(pointer):
        header = pointer.contents
        if not limit - 60_000_000 <= header.TimeStamp <= limit + 45_000_000:
            return
        if header.EventId not in WATCHED or bytes(header.ProviderId) != etw.DXG:
            return
        version = header.DescriptorRemainder[0]
        schema = PARSERS.get((header.EventId, version))
        if not schema or not header.Flags & 0x40:
            issues.append((header.EventId, version, header.Flags))
            return
        record = c.cast(pointer, c.POINTER(EventRecord)).contents
        payload = c.string_at(record.data, record.data_size)
        values = unpack_from(schema[0], payload)
        rows.append({
            "id": header.EventId, "version": version, "ticks": header.TimeStamp,
            "at": etw.format_time(header.TimeStamp), "pid": header.ProcessId,
            "tid": header.ThreadId, **dict(zip(schema[1], values)),
        })

    logfile = etw.TraceLogfile()
    logfile.LogFileName = str(path.resolve(strict=True))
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
    if issues:
        raise ValueError(f"Uninterpreted event version or width: {sorted(set(issues))}")
    return sorted(rows, key=lambda row: row["ticks"])

def correlate(rows):
    timeout, = [event for event in rows if event["id"] == 540]
    fence_lo, fence_hi = timeout["completed_fence"], timeout["submitted_fence"]
    packets = [event for event in rows if "fence" in event and fence_lo <= event["fence"] <= fence_hi]
    submits = [event for event in packets if event["id"] == 175]
    contexts = {event["context"] for event in submits if event["fence"] > fence_lo}
    queue_keys = {(event["context"], event["sequence"]) for event in submits}
    start = min(event["ticks"] for event in submits if event["fence"] > fence_lo)
    interval_notifications = [event for event in rows if event["id"] == 177 and start <= event["ticks"] < timeout["ticks"]]
    selected = packets + [
        event for event in rows if event["id"] in (22, 178, 180, 538, 540, 547, 548)
        and (event["id"] in (538, 540, 547, 548) or (event["context"], event.get("sequence")) in queue_keys)
    ]
    selected.extend(event for event in rows if event["id"] == 22 and event["context"] in contexts)
    return {
        "interval_notifications_all_contexts": len(interval_notifications),
        "interval_notifications_target_contexts": [
            event for event in interval_notifications if event["context"] in contexts
        ],
        "first_other_notifications": [event for event in interval_notifications if event["context"] not in contexts][:3],
        "events": sorted(selected, key=lambda event: event["ticks"]),
    }

parser = argparse.ArgumentParser()
parser.add_argument("trace", type=Path)
parser.add_argument("time")
args = parser.parse_args()
print(json.dumps(correlate(read_events(args.trace, args.time)), indent=2))
