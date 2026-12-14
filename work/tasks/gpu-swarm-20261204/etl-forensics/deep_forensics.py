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

IMAGE = UUID("2cb15d1d-5fc1-11d2-abe1-00a0c911f518").bytes_le
THREAD = UUID("3d6fa8d1-fe05-11d0-9dda-00c04fd7ba7c").bytes_le
STACK = UUID("def2fe46-7bd6-4b80-bd94-f57fe20d0ce3").bytes_le
PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le

def read_wstr_in_bytes(pl):
    # Image load event: ImageBase(Q), ImageSize(Q), ProcessId(I), ImageChecksum(I), TimeDateStamp(I), Reserved0(I), DefaultBase(Q), Reserved1..4(4I) -> FileName at offset 56? Let's search for :\ or \SystemRoot
    for marker in (b"\\\x00S\x00y\x00s\x00t\x00e\x00m\x00R\x00o\x00o\x00t\x00", b":\x00\\\x00"):
        idx = pl.find(marker)
        if idx != -1:
            s = idx - 2 if marker.startswith(b":") else idx
            e = idx
            while e + 1 < len(pl) and not (pl[e] == 0 and pl[e+1] == 0):
                e += 2
            return pl[s:e].decode("utf-16-le", errors="replace").split("\\")[-1]
    return ""

def inspect_gap_stacks(label, path_str, iso_548, iso_177, tdr_tid):
    lo = to_ticks(iso_548) - 10_000 # -1ms
    hi = to_ticks(iso_177) + 10_000 # +1ms
    mods = []
    ready_for_tdr = []
    stacks_on_tdr = []
    cswitches = []
    thread_starts = {}

    @RecordCallback
    def cb(rec_ptr):
        rec = rec_ptr.contents
        h = rec.header
        ts = h.TimeStamp
        prov = bytes(h.ProviderId)
        if prov == IMAGE and (h.Flags & 0x40) and rec.data and rec.data_size >= 60:
            pl = c.string_at(rec.data, rec.data_size)
            base, sz = unpack_from("<QQ", pl)
            if base >= 0xffff000000000000:
                name = read_wstr_in_bytes(pl)
                if name:
                    mods.append((base, base + sz, name))
            return
        if prov == THREAD:
            op = h.DescriptorRemainder[3]
            if op in (1, 3) and (h.Flags & 0x40) and rec.data and rec.data_size >= 16:
                pl = c.string_at(rec.data, rec.data_size)
                pid, tid = unpack_from("<II", pl)
                thread_starts[tid] = pid
            if not (lo <= ts <= hi):
                return
            if op == 36 and (h.Flags & 0x40) and rec.data and rec.data_size >= 8:
                pl = c.string_at(rec.data, rec.data_size)
                nt, ot = unpack_from("<II", pl)
                if nt == tdr_tid or ot == tdr_tid:
                    cswitches.append((ts, nt, ot))
            elif op == 50 and (h.Flags & 0x40) and rec.data and rec.data_size >= 4:
                pl = c.string_at(rec.data, rec.data_size)
                rtid = unpack_from("<I", pl)[0]
                if rtid == tdr_tid:
                    ready_for_tdr.append((ts, h.ProcessId, h.ThreadId))
        elif prov == STACK and (lo <= ts <= hi):
            if (h.Flags & 0x40) and rec.data and rec.data_size >= 16:
                pl = c.string_at(rec.data, rec.data_size)
                _, _, stid = unpack_from("<QII", pl)
                if stid == tdr_tid:
                    frames = [unpack_from("<Q", pl, off)[0] for off in range(16, len(pl) - 7, 8)]
                    stacks_on_tdr.append((ts, frames))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(path_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
    advapi.CloseTrace(handle)

    def resolve(ip):
        for s, e, n in mods:
            if s <= ip < e:
                return f"{n}+{hex(ip - s)}"
        return hex(ip)

    print(f"\n=== GAP STACKS: {label} (mods={len(mods)}, ready={len(ready_for_tdr)}, stacks={len(stacks_on_tdr)}) ===")
    for ts, wpid, wtid in sorted(ready_for_tdr):
        print(f"  READY +{(ts-to_ticks(iso_548))/10000.0:8.3f}ms woken_by pid={wpid} tid={wtid}")
    resolved_stacks = [(ts, [resolve(frame) for frame in frames]) for ts, frames in sorted(stacks_on_tdr)]
    reset_stacks = [(ts, frames) for ts, frames in resolved_stacks if "qcdxkm8250.sys+0x29a2f4" in frames]
    print(f"  RESETENGINE_CALLER_STACKS={len(reset_stacks)}")
    for ts, frames in (reset_stacks or resolved_stacks)[:10]:
        # The ETW envelope carries the converted timestamp. The payload clock differs.
        print(f"  STACK_RECORD +{(ts - lo) / 10000.0:8.3f}ms: {frames[:12]}")

inspect_gap_stacks("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl",
                   "2026-12-04T19:00:08.972799+04:00", "2026-12-04T19:00:10.869230+04:00", 652)
inspect_gap_stacks("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl",
                   "2026-12-04T19:25:26.222446+04:00", "2026-12-04T19:25:27.078777+04:00", 612)
inspect_gap_stacks("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl",
                   "2026-12-04T19:21:01.170520+04:00", "2026-12-04T19:21:01.177301+04:00", 612)
