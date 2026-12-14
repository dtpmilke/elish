import ctypes as c
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import unpack_from
from uuid import UUID

EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TZ = timezone(timedelta(hours=4))
def fmt(t): return (EPOCH + timedelta(microseconds=t // 10)).astimezone(TZ).isoformat()

class EventHeader(c.Structure):
    _fields_ = [
        ("Size", c.c_uint16), ("HeaderType", c.c_uint16),
        ("Flags", c.c_uint16), ("EventProperty", c.c_uint16),
        ("ThreadId", c.c_uint32), ("ProcessId", c.c_uint32),
        ("TimeStamp", c.c_int64), ("ProviderId", c.c_ubyte * 16),
        ("EventId", c.c_uint16), ("DescriptorRemainder", c.c_ubyte * 14),
        ("ProcessorTime", c.c_uint64), ("ActivityId", c.c_ubyte * 16),
    ]

class EventRecord(c.Structure):
    _fields_ = [
        ("header", EventHeader), ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16), ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p), ("data", c.c_void_p), ("context", c.c_void_p),
    ]

RecordCallback = c.WINFUNCTYPE(None, c.POINTER(EventRecord))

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

advapi = c.WinDLL("advapi32", use_last_error=True)
advapi.OpenTraceW.argtypes = [c.POINTER(TraceLogfile)]
advapi.OpenTraceW.restype = c.c_uint64
advapi.ProcessTrace.argtypes = [c.POINTER(c.c_uint64), c.c_uint32, c.c_void_p, c.c_void_p]
advapi.ProcessTrace.restype = c.c_uint32
advapi.CloseTrace.argtypes = [c.c_uint64]
advapi.CloseTrace.restype = c.c_uint32

DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le
PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
OUT_DIR = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics")

# 1) Check ALL DxgKrnl EventIds and Thread/ISR activity inside [540 .. 177+5ms] for each hang
HANG_WINDOWS = [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl",
     "2026-12-04T19:00:08.723263+04:00", "2026-12-04T19:00:10.875000+04:00"),
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl",
     "2026-12-04T19:21:00.964505+04:00", "2026-12-04T19:21:01.185000+04:00"),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl",
     "2026-12-04T19:25:25.987948+04:00", "2026-12-04T19:25:27.085000+04:00"),
    ("explorer_focus_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-focus-20261125.etl",
     "2026-11-25T20:23:48.514893+04:00", "2026-11-25T20:23:48.795000+04:00"),
    ("explorer_ab_driven_h2", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl",
     "2026-11-25T20:38:27.785168+04:00", "2026-11-25T20:38:28.060000+04:00"),
]

def to_ticks(iso):
    return int((datetime.fromisoformat(iso) - EPOCH).total_seconds() * 10_000_000)

schemas = json.loads((OUT_DIR / "dxg_schemas.json").read_text())

def dump_gap(label, path_str, iso_lo, iso_hi):
    lo = to_ticks(iso_lo)
    hi = to_ticks(iso_hi)
    dxg_ev_counts = Counter()
    dxg_non_noisy = []
    # Also track any DxgKrnl event on pid=4 tid=652/612/264 (the TDR / scheduler thread!)
    tdr_tid = None
    tdr_thread_evts = []
    first_ts = None

    @RecordCallback
    def cb(rec_ptr):
        nonlocal tdr_tid, first_ts
        rec = rec_ptr.contents
        h = rec.header
        ts = h.TimeStamp
        if first_ts is None or ts < first_ts:
            first_ts = ts
        if not (lo <= ts <= hi):
            return
        prov = bytes(h.ProviderId)
        if prov == DXG:
            ver = h.DescriptorRemainder[0]
            dxg_ev_counts[(h.EventId, ver)] += 1
            if h.EventId == 540 and tdr_tid is None:
                tdr_tid = h.ThreadId
            pl = c.string_at(rec.data, rec.data_size) if (h.Flags & 0x40 and rec.data) else b""
            # Skip high-frequency VSync/Wait/Signal/GetDeviceState noise in timeline, keep everything else
            if h.EventId not in (181, 182, 247, 248, 294, 295, 297, 300, 318, 319, 496, 514, 551, 552, 259, 273, 386, 215, 171, 172, 173, 252, 251, 527, 528):
                dxg_non_noisy.append((ts, h.EventId, ver, h.ProcessId, h.ThreadId, pl[:32].hex()))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(path_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
    advapi.CloseTrace(handle)

    print(f"\n=== GAP {label} (trace_start={fmt(first_ts)}, tdr_tid={tdr_tid}) ===")
    print("  DxgKrnl event counts in [540 .. 177+5ms]:")
    for (eid, ver), cnt in sorted(dxg_ev_counts.items()):
        tname = schemas.get(f"{eid}_v{ver}", {}).get("task", "?")
        opname = schemas.get(f"{eid}_v{ver}", {}).get("opcode", "")
        print(f"    {eid:4d}_v{ver} ({tname} {opname}): {cnt}")
    print(f"  Filtered non-VSync/non-Sync DxgKrnl events ({len(dxg_non_noisy)}):")
    for ts, eid, ver, pid, tid, hx in sorted(dxg_non_noisy)[:90]:
        tname = schemas.get(f"{eid}_v{ver}", {}).get("task", "?")
        opname = schemas.get(f"{eid}_v{ver}", {}).get("opcode", "")
        dt = (ts - lo) / 10000.0
        extra = ""
        if eid in (18, 19) and len(hx) >= 24:
            adp, ev_val = unpack_from("<QI", bytes.fromhex(hx))
            extra = f" EventId={ev_val}"
        elif eid == 547 and len(hx) >= 24:
            adp, fl = unpack_from("<QI", bytes.fromhex(hx))
            extra = f" flags={fl}"
        elif eid == 548 and len(hx) >= 32:
            adp, fl, st = unpack_from("<QII", bytes.fromhex(hx))
            extra = f" flags={fl} status={hex(st)}"
        elif eid == 467 and len(hx) >= 32:
            dev, fum, rsn = unpack_from("<QII", bytes.fromhex(hx))
            extra = f" dev={hex(dev)} um={fum} reason={rsn}"
        elif eid in (175, 176, 177) and len(hx) >= 56:
            hctx, q, pt, fid = unpack_from("<QQIQ", bytes.fromhex(hx)[:28]) if eid == 175 else (0,0,0,0)
            if eid == 175:
                extra = f" hctx={hex(hctx)} ptype={pt} fence={fid}"
        print(f"    +{dt:8.3f}ms pid={pid:5d} tid={tid:5d} {eid:4d} {tname} {opname}{extra}")

for row in HANG_WINDOWS:
    dump_gap(*row)
