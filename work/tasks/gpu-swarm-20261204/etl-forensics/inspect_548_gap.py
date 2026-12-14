import ctypes as c
import json
from collections import Counter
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
PERF = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
THREAD = UUID("3d6fa8d1-fe05-11d0-9dda-00c04fd7ba7c").bytes_le
STACK = UUID("def2fe46-7bd6-4b80-bd94-f57fe20d0ce3").bytes_le

CASES = [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl",
     "2026-12-04T19:00:08.972799+04:00", "2026-12-04T19:00:10.869230+04:00", 652),
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl",
     "2026-12-04T19:21:01.170520+04:00", "2026-12-04T19:21:01.177301+04:00", 612),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl",
     "2026-12-04T19:25:26.222446+04:00", "2026-12-04T19:25:27.078777+04:00", 612),
]

for label, p_str, iso_lo, iso_hi, tdr_tid in CASES:
    lo = to_ticks(iso_lo)
    hi = to_ticks(iso_hi)
    mods = []
    perf_ops = Counter()
    thread_ops = Counter()
    cswitch_on_tdr = []
    samples_on_tdr = []
    isrs_in_gap = []

    @RecordCallback
    def cb(rec_ptr):
        rec = rec_ptr.contents
        h = rec.header
        ts = h.TimeStamp
        prov = bytes(h.ProviderId)
        if prov == IMAGE and (h.Flags & 0x40) and rec.data and rec.data_size >= 24:
            pl = c.string_at(rec.data, rec.data_size)
            base, sz = unpack_from("<QQ", pl)
            if base >= 0xffff000000000000:
                # find .sys in utf-16
                idx = pl.lower().find(b".\x00s\x00y\x00s\x00")
                if idx != -1:
                    s = idx
                    while s >= 2 and pl[s-2:s] != b"\x00\x00" and pl[s-2:s] != b"\\\x00":
                        s -= 2
                    name = pl[s:idx+8].decode("utf-16-le", errors="replace")
                    mods.append((base, base + sz, name))
            return
        if not (lo <= ts <= hi):
            return
        op = h.DescriptorRemainder[3]
        if prov == PERF:
            perf_ops[op] += 1
            if op == 46 and (h.Flags & 0x40) and rec.data and rec.data_size >= 16:
                pl = c.string_at(rec.data, rec.data_size)
                ip, tid = unpack_from("<QI", pl)
                if tid == tdr_tid:
                    samples_on_tdr.append((ts, ip))
            elif op == 67 and (h.Flags & 0x40) and rec.data and rec.data_size >= 18:
                pl = c.string_at(rec.data, rec.data_size)
                _, rout, cl, vec = unpack_from("<QQBB", pl)
                isrs_in_gap.append((ts, rout, cl, vec))
        elif prov == THREAD:
            thread_ops[op] += 1
            if op == 36 and (h.Flags & 0x40) and rec.data and rec.data_size >= 8:
                pl = c.string_at(rec.data, rec.data_size)
                new_tid, old_tid = unpack_from("<II", pl)
                if new_tid == tdr_tid or old_tid == tdr_tid:
                    cswitch_on_tdr.append((ts, new_tid, old_tid))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(p_str).resolve())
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

    print(f"\n=== {label} [548 .. 177] (tdr_tid={tdr_tid}) ===")
    print("  perf_ops:", dict(perf_ops), "thread_ops:", dict(thread_ops))
    print(f"  samples_on_tdr={len(samples_on_tdr)} cswitch_on_tdr={len(cswitch_on_tdr)} isrs={len(isrs_in_gap)}")
    ip_cnt = Counter(resolve(ip) for _, ip in samples_on_tdr)
    print("  top sample IPs on tdr_tid:", ip_cnt.most_common(15))
    isr_cnt = Counter(resolve(r) for _, r, _, _ in isrs_in_gap)
    print("  top ISRs in gap:", isr_cnt.most_common(10))
    # Compute total time tdr_tid was switched IN vs OUT
    if cswitch_on_tdr:
        print("  first 10 cswitches on tdr_tid:")
        for ts, nt, ot in cswitch_on_tdr[:10]:
            print(f"    +{(ts-lo)/10000.0:8.3f}ms new={nt} old={ot}")
        print("  last 10 cswitches on tdr_tid:")
        for ts, nt, ot in cswitch_on_tdr[-10:]:
            print(f"    +{(ts-lo)/10000.0:8.3f}ms new={nt} old={ot}")
