import ctypes as c
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import unpack_from
from uuid import UUID

EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TZ = timezone(timedelta(hours=4))
def fmt(t): return (EPOCH + timedelta(microseconds=t // 10)).astimezone(TZ).isoformat()
def to_ticks(iso): return int((datetime.fromisoformat(iso) - EPOCH).total_seconds() * 10_000_000)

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
OUT_DIR = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics")
schemas = json.loads((OUT_DIR / "dxg_schemas.json").read_text())

TARGETS = [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl",
     "2026-12-04T19:00:08.723263+04:00", "2026-12-04T19:00:10.875000+04:00", 652),
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl",
     "2026-12-04T19:21:00.964505+04:00", "2026-12-04T19:21:01.185000+04:00", 612),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261204-etl", "", "", 0),
]
TARGETS[2] = (
    "nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl",
    "2026-12-04T19:25:25.987948+04:00", "2026-12-04T19:25:27.085000+04:00", 612
)
TARGETS.append((
    "explorer_focus_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-focus-20261125.etl",
    "2026-11-25T20:23:48.514893+04:00", "2026-11-25T20:23:48.795000+04:00", 264
))
TARGETS.append((
    "explorer_ab_driven_h2", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl",
    "2026-11-25T20:38:27.785168+04:00", "2026-11-25T20:38:28.060000+04:00", 264
))
TARGETS.append((
    "explorer_ab_driven_h3", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl",
    "2026-11-25T20:39:06.749076+04:00", "2026-11-25T20:39:07.015000+04:00", 264
))

for label, p_str, iso_lo, iso_hi, tdr_tid in TARGETS:
    lo = to_ticks(iso_lo)
    hi = to_ticks(iso_hi)
    evts = []
    @RecordCallback
    def cb(rec_ptr):
        rec = rec_ptr.contents
        h = rec.header
        if not (lo <= h.TimeStamp <= hi):
            return
        if bytes(h.ProviderId) != DXG:
            return
        # Keep events on tdr_tid OR key global events (540,547,548,467,177,176,175,18,19,103,360,428,429)
        if h.ThreadId != tdr_tid and h.EventId not in (540, 547, 548, 467, 177, 176, 175, 18, 19, 103, 360, 428, 429):
            return
        if h.EventId in (551, 552, 181, 17, 273, 319, 179, 180, 238, 359, 553):
            return
        pl = c.string_at(rec.data, rec.data_size) if (h.Flags & 0x40 and rec.data) else b""
        ver = h.DescriptorRemainder[0]
        extra = ""
        if h.EventId in (105, 106, 343) and len(pl) >= 4:
            fn = unpack_from("<I", pl)[0]
            extra = f" fn={fn} (0x{fn:x})"
        elif h.EventId in (18, 19) and len(pl) >= 12:
            adp, ev_v = unpack_from("<QI", pl)
            extra = f" ev={ev_v}"
        elif h.EventId == 547 and len(pl) >= 12:
            adp, fl = unpack_from("<QI", pl)
            extra = f" flags={fl}"
        elif h.EventId == 548 and len(pl) >= 16:
            adp, fl, st = unpack_from("<QII", pl)
            extra = f" flags={fl} status={hex(st)}"
        elif h.EventId == 467 and len(pl) >= 16:
            dev, um, rsn = unpack_from("<QII", pl)
            extra = f" dev={hex(dev)} um={um} reason={rsn}"
        elif h.EventId == 175 and len(pl) >= 32:
            hctx, q, pt, fid, seq = unpack_from("<QQIQI", pl)
            extra = f" hctx={hex(hctx)} pt={pt} fence={fid} seq={seq}"
        elif h.EventId == 177 and len(pl) >= 32:
            hctx, pt, fid, seq, it, qs = unpack_from("<QIQIII", pl)
            extra = f" hctx={hex(hctx)} pt={pt} fence={fid} seq={seq} it={it} qs={qs}"
        elif h.EventId == 176 and len(pl) >= 28:
            hctx, pt, fid, seq, pre = unpack_from("<QIQII", pl)
            extra = f" hctx={hex(hctx)} fence={fid} seq={seq} pre={pre}"
        elif h.EventId == 22 and len(pl) >= 12:
            hctx, res = unpack_from("<QI", pl)
            extra = f" hctx={hex(hctx)} res={res}"
        elif h.EventId in (203, 209, 257) and len(pl) >= 16:
            adp, ci, st = unpack_from("<QII", pl)
            extra = f" comp={ci} st={st}"
        elif h.EventId == 228 and len(pl) >= 20:
            adp, ci, lat = unpack_from("<QIQ", pl)
            extra = f" comp={ci} lat={lat}"
        evts.append((h.TimeStamp, h.ProcessId, h.ThreadId, h.EventId, ver, extra))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(p_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
    advapi.CloseTrace(handle)

    print(f"\n=== {label} (tdr_tid={tdr_tid}) events={len(evts)} ===")
    for ts, pid, tid, eid, ver, extra in sorted(evts):
        tname = schemas.get(f"{eid}_v{ver}", {}).get("task", "?")
        opname = schemas.get(f"{eid}_v{ver}", {}).get("opcode", "")
        dt = (ts - lo) / 10000.0
        print(f"  +{dt:8.3f}ms pid={pid:5d} tid={tid:5d} {eid:4d} {tname} {opname}{extra}")
