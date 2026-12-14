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

def read_wstr_at(buf, off):
    end = off
    while end + 1 < len(buf):
        if buf[end] == 0 and buf[end + 1] == 0:
            break
        end += 2
    return buf[off:end].decode("utf-16-le", errors="replace")

# 1. Check 222_v0 power components & fstate on all switches in nfsu_full_dec4 and nfsu_borderless_dec4
for name, p_str in [
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl"),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl"),
]:
    comps = {}
    pw = []
    subs = []
    ctxs = {}
    @RecordCallback
    def cb(rec_ptr):
        rec = rec_ptr.contents
        h = rec.header
        if bytes(h.ProviderId) != DXG or not (h.Flags & 0x40) or not rec.data:
            return
        pl = c.string_at(rec.data, rec.data_size)
        eid = h.EventId
        if eid == 222 and len(pl) >= 44:
            adp, ci, ct, ctid, ns = unpack_from("<QIIII", pl)
            nm = read_wstr_at(pl, 40)
            after = 40 + (len(nm) + 1) * 2
            fl, cf, cl = unpack_from("<IIQ", pl, after) if after + 16 <= len(pl) else (0, 0, 0)
            comps[ci] = (nm, ct, ns, cf)
        elif eid in (203, 209, 257) and len(pl) >= 16:
            adp, ci, st = unpack_from("<QII", pl)
            pw.append((h.TimeStamp, ci, st))
        elif eid in (30, 32) and len(pl) >= 64:
            hdev, node = unpack_from("<QI", pl)
            hctx = unpack_from("<Q", pl, 40)[0]
            ctxs[hctx] = node
        elif eid == 175 and len(pl) >= 40:
            hctx, hq, pt, fid, seq = unpack_from("<QQIQI", pl)
            subs.append((h.TimeStamp, hctx, pt, fid))
    lf = TraceLogfile()
    lf.LogFileName = str(Path(p_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    h = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(h)), 1, None, None)
    advapi.CloseTrace(h)

    pw.sort()
    subs.sort()
    n0 = [s for s in subs if ctxs.get(s[1]) == 0]
    pwi = 0
    fst = {}
    sw_fst = Counter()
    prev_c = None
    for ts, hctx, pt, fid in n0:
        while pwi < len(pw) and pw[pwi][0] <= ts:
            fst[pw[pwi][1]] = pw[pwi][2]
            pwi += 1
        if prev_c is not None and hctx != prev_c:
            sw_fst[fst.get(1)] += 1
        prev_c = hctx
    print(f"=== {name} ===")
    print("  Power components (222):", comps)
    print("  Node 0 switch fstate[1] counts:", dict(sw_fst))

# 2. Check explorer_ab_driven_nov25 earliest timestamps per event category
first_dxg = None
first_175 = None
first_32 = 0
first_30 = 0
cnt_before_h1 = Counter()
@RecordCallback
def cb2(rec_ptr):
    global first_dxg, first_175, first_32, first_30
    rec = rec_ptr.contents
    h = rec.header
    if bytes(h.ProviderId) != DXG:
        return
    if first_dxg is None or h.TimeStamp < first_dxg:
        first_dxg = h.TimeStamp
    if h.EventId == 175 and (first_175 is None or h.TimeStamp < first_175):
        first_175 = h.TimeStamp
    if h.EventId == 32: first_32 += 1
    if h.EventId == 30: first_30 += 1
    if h.TimeStamp < 134085622965693977: # 20:38:16.569397
        cnt_before_h1[h.EventId] += 1

lf = TraceLogfile()
lf.LogFileName = str(Path(r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl").resolve())
lf.ProcessTraceMode = 0x10000000
lf.EventRecordCallback = cb2
h = advapi.OpenTraceW(c.byref(lf))
advapi.ProcessTrace(c.byref(c.c_uint64(h)), 1, None, None)
advapi.CloseTrace(h)
print(f"\n=== explorer_ab_driven_nov25 start ===")
print(f"  first_dxg={fmt(first_dxg)}, first_175={fmt(first_175)}, 32_cnt={first_32}, 30_cnt={first_30}")
print("  DxgKrnl counts before Hang #1 (20:38:16.569):", dict(cnt_before_h1.most_common(15)))

# 3. Check 309.hProcess correlation + multi-submit context alloc/paging in desktop_dec4 & explorer_ab_driven_nov25
def check_ctx_hist(tag, p_str, target_hctx):
    subs = []
    pg309 = []
    pg322 = []
    al = []
    hdev_for_ctx = None
    hproc_for_dev = None
    @RecordCallback
    def cb3(rec_ptr):
        nonlocal hdev_for_ctx, hproc_for_dev
        rec = rec_ptr.contents
        h = rec.header
        if bytes(h.ProviderId) != DXG or not (h.Flags & 0x40) or not rec.data:
            return
        pl = c.string_at(rec.data, rec.data_size)
        eid = h.EventId
        if eid in (30, 32) and len(pl) >= 64:
            hdev = unpack_from("<Q", pl)[0]
            hctx = unpack_from("<Q", pl, 40)[0]
            if hctx == target_hctx:
                hdev_for_ctx = hdev
        elif eid in (27, 29) and len(pl) >= 60:
            hp = unpack_from("<Q", pl)[0]
            hdev = unpack_from("<Q", pl, 20)[0]
            if hdev == hdev_for_ctx:
                hproc_for_dev = hp
        elif eid == 175 and len(pl) >= 40:
            hctx, hq, pt, fid, seq = unpack_from("<QQIQI", pl)
            if hctx == target_hctx:
                subs.append((h.TimeStamp, fid, seq))
        elif eid == 309 and len(pl) >= 104:
            hp, um, va = unpack_from("<QIQ", pl, 84)
            pg309.append((h.TimeStamp, h.ProcessId, hp))
        elif eid == 322 and len(pl) >= 40:
            dev, pq, pqp, seq, op = unpack_from("<QQQQI", pl)
            if dev == hdev_for_ctx:
                pg322.append((h.TimeStamp, op))
        elif eid == 33 and len(pl) >= 32:
            hp, hd = unpack_from("<QQ", pl)
            if hd == hdev_for_ctx:
                al.append((h.TimeStamp, hp, hd))

    lf = TraceLogfile()
    lf.LogFileName = str(Path(p_str).resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb3
    h = advapi.OpenTraceW(c.byref(lf))
    advapi.ProcessTrace(c.byref(c.c_uint64(h)), 1, None, None)
    advapi.CloseTrace(h)

    subs.sort()
    print(f"\n=== Multi-submit context {hex(target_hctx)} in {tag} (hdev={hdev_for_ctx and hex(hdev_for_ctx)}) ===")
    for i, (ts, fid, seq) in enumerate(subs, 1):
        c309 = sum(1 for t, _, _ in pg309 if ts - 500_000 <= t <= ts)
        c322 = sum(1 for t, _ in pg322 if ts - 500_000 <= t <= ts)
        cal = sum(1 for t, _, _ in al if ts - 500_000 <= t <= ts)
        print(f"  cidx={i} {fmt(ts)} fence={fid} seq={seq} | 50ms: all_309={c309} self_322={c322} self_alloc33={cal}")

for tag, p_str, target_hctx in [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl", 0xffff8400971edde0),
    ("explorer_ab_driven_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl", 0xffff8705ea4dade0),
]:
    check_ctx_hist(tag, p_str, target_hctx)
