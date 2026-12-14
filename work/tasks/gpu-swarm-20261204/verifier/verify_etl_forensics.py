import ctypes as c
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

class EventHeader(c.Structure):
    _fields_ = [
        ("Size", c.c_uint16), ("HeaderType", c.c_uint16),
        ("Flags", c.c_uint16), ("EventProperty", c.c_uint16),
        ("ThreadId", c.c_uint32), ("ProcessId", c.c_uint32),
        ("TimeStamp", c.c_int64), ("ProviderId", c.c_ubyte * 16),
        ("EventId", c.c_uint16), ("Version", c.c_uint8), ("Channel", c.c_uint8),
        ("Level", c.c_uint8), ("Opcode", c.c_uint8), ("Task", c.c_uint16),
        ("Keyword", c.c_uint64), ("TimeSpec", c.c_uint64),
        ("ActivityId", c.c_ubyte * 16),
    ]

class EventRecord(c.Structure):
    _fields_ = [
        ("EventHeader", EventHeader),
        ("BufferContext", c.c_uint32),
        ("ExtendedDataCount", c.c_uint16),
        ("UserDataLength", c.c_uint16),
        ("ExtendedData", c.c_void_p),
        ("UserData", c.c_void_p),
        ("UserContext", c.c_void_p),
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

api = c.WinDLL("advapi32", use_last_error=True)
api.OpenTraceW.argtypes = [c.POINTER(TraceLogfile)]
api.OpenTraceW.restype = c.c_uint64
api.ProcessTrace.argtypes = [c.POINTER(c.c_uint64), c.c_uint32, c.c_void_p, c.c_void_p]
api.ProcessTrace.restype = c.c_uint32
api.CloseTrace.argtypes = [c.c_uint64]
api.CloseTrace.restype = c.c_uint32

DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le
EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
def fmt_ts(ticks):
    return (EPOCH + timedelta(microseconds=ticks // 10)).astimezone(timezone(timedelta(hours=4))).strftime("%H:%M:%S.%f")

ETLS = [
    ("desktop_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl"),
    ("desktop_manual_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-20261204.etl"),
    ("nfsu_full_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl"),
    ("nfsu_borderless_dec4", r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl"),
    ("explorer_focus_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-focus-20261125.etl"),
    ("explorer_ab_driven_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl"),
    ("explorer_ab_clean_nov25", r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-20261125.etl"),
]

def analyze(tag, path):
    ctx_node = {}  # hContext -> NodeOrdinal
    ctx_dev = {}
    dev_pid = {}
    n_175_node0 = 0
    ev175_node0 = []  # (ts, hctx, pt, fence, seq)
    tdr_list = []
    ev177_list = []
    ev467_list = []
    ev182_list = []
    ev309_ts = []
    ev310_ts = []

    @RecordCallback
    def cb(rec):
        nonlocal n_175_node0
        r = rec.contents
        hdr = r.EventHeader
        if bytes(hdr.ProviderId) != DXG:
            return
        eid = hdr.EventId
        ud = c.string_at(r.UserData, r.UserDataLength) if r.UserData and r.UserDataLength else b""
        if eid in (27, 29) and len(ud) >= 24:
            pid = int.from_bytes(ud[0:4], "little")
            hdev = int.from_bytes(ud[16:24], "little")
            dev_pid[hdev] = pid
        elif eid in (30, 32) and len(ud) >= 48:
            # hDevice(8), NodeOrdinal(4), EngineAffinity(4), DmaBufferSize(4), DmaBufferSeg(4), Priv(4), Alloc(4), Patch(4), Flags(4), hContext(8)
            hdev = int.from_bytes(ud[0:8], "little")
            node = int.from_bytes(ud[8:12], "little")
            hctx = int.from_bytes(ud[40:48], "little")
            ctx_node[hctx] = node
            ctx_dev[hctx] = hdev
        elif eid == 175 and len(ud) >= 32:
            hctx = int.from_bytes(ud[0:8], "little")
            pt = int.from_bytes(ud[16:20], "little")
            fence = int.from_bytes(ud[20:28], "little")
            seq = int.from_bytes(ud[28:32], "little")
            ev175_node0.append((hdr.TimeStamp, hctx, pt, fence, seq))
        elif eid in (540, 547, 548):
            tdr_list.append((eid, hdr.TimeStamp, hdr.ThreadId, ud))
        elif eid == 177 and len(ud) >= 28:
            fence = int.from_bytes(ud[12:20], "little")
            seq = int.from_bytes(ud[20:24], "little")
            it = int.from_bytes(ud[24:28], "little")
            qs = int.from_bytes(ud[28:32], "little") if len(ud) >= 32 else -1
            ev177_list.append((hdr.TimeStamp, hdr.ProcessId, hdr.ThreadId, fence, seq, it, qs))
        elif eid == 467:
            ev467_list.append((hdr.TimeStamp, hdr.ProcessId, hdr.ThreadId, ud))
        elif eid == 182 and len(ud) >= 12:
            ev182_list.append((hdr.TimeStamp, hdr.ProcessId, int.from_bytes(ud[8:12], "little")))
        elif eid == 309:
            ev309_ts.append(hdr.TimeStamp)
        elif eid == 310:
            ev310_ts.append(hdr.TimeStamp)

    lf = TraceLogfile()
    lf.LogFileName = path
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    h = api.OpenTraceW(c.byref(lf))
    api.ProcessTrace(c.byref(c.c_uint64(h)), 1, None, None)
    api.CloseTrace(h)
    hdr_bytes = c.string_at(c.addressof(lf) + TraceLogfile.LogfileHeader.offset, 280)
    lost = int.from_bytes(hdr_bytes[48:52], "little")

    # Filter 175s to Node 0
    n0 = [x for x in ev175_node0 if ctx_node.get(x[1], -1) == 0]
    sw_ok = 0
    same_ok = 0
    sw_hung = 0
    same_hung = 0
    stuck_fences = set()
    for eid, ts540, _, b in tdr_list:
        if eid == 540 and len(b) >= 24:
            comp = int.from_bytes(b[16:20], "little")
            stuck_fences.add(comp + 1)
            stuck_fences.add(comp + 2)

    prev = None
    for ts, hctx, pt, fence, seq in n0:
        if prev is not None:
            is_sw = (hctx != prev)
            if fence in stuck_fences:
                if is_sw: sw_hung += 1
                else: same_hung += 1
            else:
                if is_sw: sw_ok += 1
                else: same_ok += 1
        prev = hctx

    speed_175 = sum(1 for ts, hctx, pt, fence, seq in n0 if dev_pid.get(ctx_dev.get(hctx, 0), 0) in (10248, 6136))
    print(f"\n[{tag}] lost={lost} node0_175={len(n0)} sw_ok={sw_ok} sw_hung={sw_hung} same_ok={same_ok} same_hung={same_hung} speed_175={speed_175} 540s={sum(1 for x in tdr_list if x[0]==540)}")
    for eid, ts, tid, b in tdr_list:
        extra = ""
        if eid == 540 and len(b) >= 24:
            comp = int.from_bytes(b[16:20], "little")
            sub = int.from_bytes(b[20:24], "little")
            extra = f" comp={comp} sub={sub}"
        elif eid == 548 and len(b) >= 16:
            st = int.from_bytes(b[12:16], "little")
            extra = f" status={st:#x} raw={b.hex()}"
        print(f"  TDR {eid} @ {fmt_ts(ts)} tid={tid}{extra}")
    for eid, ts540, _, b in [x for x in tdr_list if x[0] == 540]:
        comp = int.from_bytes(b[16:20], "little")
        # find stuck fence comp+1 in n0
        matches = [(i, x) for i, x in enumerate(n0) if x[3] == comp + 1 and x[0] < ts540]
        if matches:
            idx, st = matches[-1]
            prev_ctx = n0[idx-1][1] if idx > 0 else 0
            pid = dev_pid.get(ctx_dev.get(st[1], 0), 0)
            c309 = sum(1 for t in ev309_ts if st[0] - 500_000 <= t <= st[0])
            c310 = sum(1 for t in ev310_ts if st[0] - 500_000 <= t <= st[0])
            print(f"  stuck {comp+1} seq={st[4]} dt=-{(ts540-st[0])/10000.0:.3f}ms hctx={st[1]:#x}<-{prev_ctx:#x} sw={st[1]!=prev_ctx} pid={pid} 309_50ms={c309} 310_50ms={c310}")
        else:
            print(f"  stuck {comp+1}: NOT IN CAPTURE (pre-window)")
        near177 = [x for x in ev177_list if 0 <= (x[0] - ts540) <= 30_000_000]
        if near177:
            print(f"  first 177 after 540: +{(near177[0][0]-ts540)/10000.0:.3f}ms fence={near177[0][3]} it={near177[0][5]} qs={near177[0][6]}")
        near467 = [x for x in ev467_list if 0 <= (x[0] - ts540) <= 30_000_000]
        for x in near467[:2]:
            print(f"  467: +{(x[0]-ts540)/10000.0:.3f}ms pid={x[1]} raw={x[3].hex()}")
        near182 = [x for x in ev182_list if 0 <= (x[0] - ts540) <= 30_000_000]
        for x in near182[:2]:
            print(f"  182: +{(x[0]-ts540)/10000.0:.3f}ms pid={x[1]} devstate={x[2]}")

for tag, path in ETLS:
    analyze(tag, path)
