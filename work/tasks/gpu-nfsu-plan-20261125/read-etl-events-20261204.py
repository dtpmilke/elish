import argparse
import ctypes as c
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
from uuid import UUID

class EventHeader(c.Structure):
    _fields_ = [
        ("Size", c.c_uint16), ("HeaderType", c.c_uint16),
        ("Flags", c.c_uint16), ("EventProperty", c.c_uint16),
        ("ThreadId", c.c_uint32), ("ProcessId", c.c_uint32),
        ("TimeStamp", c.c_int64), ("ProviderId", c.c_ubyte * 16),
        ("EventId", c.c_uint16), ("DescriptorRemainder", c.c_ubyte * 14),
        ("ProcessorTime", c.c_uint64), ("ActivityId", c.c_ubyte * 16),
    ]

# EVENT_RECORD begins with EVENT_HEADER. Only its header is read.
RecordCallback = c.WINFUNCTYPE(None, c.POINTER(EventHeader))

class TraceLogfile(c.Structure):
    _fields_ = [
        ("LogFileName", c.c_wchar_p), ("LoggerName", c.c_wchar_p),
        ("CurrentTime", c.c_int64), ("BuffersRead", c.c_uint32),
        ("ProcessTraceMode", c.c_uint32),
        ("CurrentEvent", c.c_uint64 * 11), ("LogfileHeader", c.c_uint64 * 35),
        ("BufferCallback", c.c_void_p), ("BufferSize", c.c_uint32),
        ("Filled", c.c_uint32), ("EventsLost", c.c_uint32),
        ("EventRecordCallback", RecordCallback), ("IsKernelTrace", c.c_uint32),
        ("Context", c.c_void_p),
    ]

assert c.sizeof(EventHeader) == 80
assert TraceLogfile.EventRecordCallback.offset == 424
assert c.sizeof(TraceLogfile) == 448

DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le
DXGI = UUID("ca11c036-0102-4a2d-a6ad-f03cfed5d3c9").bytes_le
TDR = {540, 541, 547, 548}
EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)

api = c.WinDLL("advapi32", use_last_error=True)
api.OpenTraceW.argtypes = [c.POINTER(TraceLogfile)]
api.OpenTraceW.restype = c.c_uint64
api.ProcessTrace.argtypes = [c.POINTER(c.c_uint64), c.c_uint32, c.c_void_p, c.c_void_p]
api.ProcessTrace.restype = c.c_uint32
api.CloseTrace.argtypes = [c.c_uint64]
api.CloseTrace.restype = c.c_uint32

def format_time(ticks):
    return (EPOCH + timedelta(microseconds=ticks // 10)).astimezone(timezone(timedelta(hours=4))).isoformat()

def read_trace(path, game_pid):
    dxg_events = 0
    game_events = Counter()
    tdr_events = []
    first_game = None
    last_game = None

    @RecordCallback
    def callback(record):
        nonlocal dxg_events, first_game, last_game
        entry = record.contents
        provider = bytes(entry.ProviderId)
        if provider == DXG:
            dxg_events += 1
            if entry.EventId in TDR:
                tdr_events.append({"id": entry.EventId, "at": format_time(entry.TimeStamp)})
        if entry.ProcessId == game_pid and provider == DXGI:
            game_events[entry.EventId] += 1
            if first_game is None:
                first_game = entry.TimeStamp
            last_game = entry.TimeStamp

    logfile = TraceLogfile()
    logfile.LogFileName = str(path.resolve(strict=True))
    logfile.ProcessTraceMode = 0x10000000  # PROCESS_TRACE_MODE_EVENT_RECORD
    logfile.EventRecordCallback = callback
    handle = api.OpenTraceW(c.byref(logfile))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        status = api.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if status:
            raise c.WinError(status)
    finally:
        api.CloseTrace(handle)
    header = c.string_at(c.addressof(logfile) + TraceLogfile.LogfileHeader.offset, 280)
    return {
        "file": path.name,
        "dxgkrnl_events": dxg_events,
        "lost_events": int.from_bytes(header[48:52], "little"),
        "lost_buffers": int.from_bytes(header[276:280], "little"),
        "tdr_events": tdr_events,
        "game_pid": game_pid,
        "game_dxgi_events": dict(sorted(game_events.items())),
        "first_game_dxgi": format_time(first_game) if first_game else None,
        "last_game_dxgi": format_time(last_game) if last_game else None,
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    parser.add_argument("game_pid", type=int)
    args = parser.parse_args()
    print(json.dumps(read_trace(args.trace, args.game_pid)))
