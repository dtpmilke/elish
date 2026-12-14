import ctypes as c
import ctypes.wintypes as w
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from struct import unpack_from
from uuid import UUID

EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TZ = timezone(timedelta(hours=4))

def fmt(ticks):
    return (EPOCH + timedelta(microseconds=ticks // 10)).astimezone(TZ).isoformat()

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
        ("header", EventHeader),
        ("buffer_context", c.c_uint32),
        ("extended_count", c.c_uint16),
        ("data_size", c.c_uint16),
        ("extended_data", c.c_void_p),
        ("data", c.c_void_p),
        ("context", c.c_void_p),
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

tdh = c.WinDLL("tdh", use_last_error=True)
tdh.TdhGetEventInformation.argtypes = [c.POINTER(EventRecord), c.c_uint32, c.c_void_p, c.c_void_p, c.POINTER(c.c_uint32)]
tdh.TdhGetEventInformation.restype = c.c_uint32

class TRACE_EVENT_INFO(c.Structure):
    _fields_ = [
        ("ProviderGuid", c.c_ubyte * 16),
        ("EventGuid", c.c_ubyte * 16),
        ("EventDescriptor", c.c_ubyte * 16),
        ("DecodingSource", c.c_uint32),
        ("ProviderNameOffset", c.c_uint32),
        ("LevelNameOffset", c.c_uint32),
        ("ChannelNameOffset", c.c_uint32),
        ("KeywordsNameOffset", c.c_uint32),
        ("TaskNameOffset", c.c_uint32),
        ("OpcodeNameOffset", c.c_uint32),
        ("EventMessageOffset", c.c_uint32),
        ("ProviderMessageOffset", c.c_uint32),
        ("BinaryXMLOffset", c.c_uint32),
        ("BinaryXMLSize", c.c_uint32),
        ("EventNameOffset", c.c_uint32),
        ("EventAttributesOffset", c.c_uint32),
        ("PropertyCount", c.c_uint32),
        ("TopLevelPropertyCount", c.c_uint32),
        ("Flags", c.c_uint32),
    ]

class EVENT_PROPERTY_INFO(c.Structure):
    _fields_ = [
        ("Flags", c.c_uint32),
        ("NameOffset", c.c_uint32),
        ("NonStructType_InType", c.c_uint16),
        ("NonStructType_OutType", c.c_uint16),
        ("NonStructType_MapNameOffset", c.c_uint32),
        ("Count", c.c_uint16),
        ("Length", c.c_uint16),
        ("Reserved", c.c_uint32),
    ]

DXG = UUID("802ec45a-1e99-4b83-9920-87c98277ba9d").bytes_le

def read_wstr(buf, off):
    if off == 0 or off >= len(buf):
        return ""
    return c.wstring_at(c.addressof(buf) + off)

def decode_tdh_schema(rec_ptr):
    sz = c.c_uint32(0)
    err = tdh.TdhGetEventInformation(rec_ptr, 0, None, None, c.byref(sz))
    if err != 122 or sz.value == 0:
        return None
    buf = (c.c_ubyte * sz.value)()
    err = tdh.TdhGetEventInformation(rec_ptr, 0, None, buf, c.byref(sz))
    if err != 0:
        return None
    tei = c.cast(buf, c.POINTER(TRACE_EVENT_INFO)).contents
    props = []
    arr_off = c.sizeof(TRACE_EVENT_INFO)
    for i in range(tei.TopLevelPropertyCount):
        pi = c.cast(c.addressof(buf) + arr_off + i * c.sizeof(EVENT_PROPERTY_INFO), c.POINTER(EVENT_PROPERTY_INFO)).contents
        props.append((read_wstr(buf, pi.NameOffset), pi.NonStructType_InType, pi.NonStructType_OutType, pi.Length, pi.Flags))
    return {
        "provider": read_wstr(buf, tei.ProviderNameOffset),
        "task": read_wstr(buf, tei.TaskNameOffset),
        "opcode": read_wstr(buf, tei.OpcodeNameOffset),
        "event_name": read_wstr(buf, tei.EventNameOffset),
        "props": props,
    }

ETLS = [
    r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-185547.etl",
    r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-REDACTED-20261204.etl",
    r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-gpu-20261204.etl",
    r"c:\elish-pc\work\tasks\gpu-nfsu-plan-20261125\elish-nfsu-borderless-gpu-20261204.etl",
    r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-focus-20261125.etl",
    r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-driven-20261125.etl",
    r"c:\elish-pc\work\tasks\explorer-lag-20261125\elish-explorer-animation-ab-20261125.etl",
]

dxg_schemas = {}

def scan_one(p_str):
    p = Path(p_str)
    if not p.exists():
        print(f"MISSING: {p}")
        return
    providers = Counter()
    dxg_counts = Counter()
    interesting = []
    first_ts = None
    last_ts = None

    @RecordCallback
    def cb(rec_ptr):
        nonlocal first_ts, last_ts
        rec = rec_ptr.contents
        h = rec.header
        ts = h.TimeStamp
        if first_ts is None or ts < first_ts:
            first_ts = ts
        if last_ts is None or ts > last_ts:
            last_ts = ts
        prov = bytes(h.ProviderId)
        providers[prov] += 1
        if prov == DXG:
            ver = h.DescriptorRemainder[0]
            eid = h.EventId
            key = (eid, ver)
            dxg_counts[key] += 1
            if key not in dxg_schemas:
                sch = decode_tdh_schema(rec_ptr)
                if sch:
                    dxg_schemas[key] = sch
            if eid in (540, 541, 547, 548, 538):
                payload = c.string_at(rec.data, rec.data_size) if (h.Flags & 0x40 and rec.data) else b""
                if eid == 540 and len(payload) >= 36:
                    adapter, node, eng, comp, sub, psusp, rint = unpack_from("<QIIQQII", payload)
                    interesting.append((ts, eid, f"node={node} eng={eng} comp={comp} sub={sub}"))
                else:
                    interesting.append((ts, eid, payload.hex()))

    lf = TraceLogfile()
    lf.LogFileName = str(p.resolve())
    lf.ProcessTraceMode = 0x10000000
    lf.EventRecordCallback = cb
    handle = advapi.OpenTraceW(c.byref(lf))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        st = advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if st:
            raise c.WinError(st)
    finally:
        advapi.CloseTrace(handle)

    hdr = c.string_at(c.addressof(lf) + TraceLogfile.LogfileHeader.offset, 280)
    lost = int.from_bytes(hdr[48:52], "little")
    prov_named = {str(UUID(bytes_le=k)): v for k, v in providers.most_common(12)}
    print(f"=== {p.name} === dur={(last_ts-first_ts)/1e7:.3f}s lost={lost} dxg_total={sum(dxg_counts.values())}", flush=True)
    print("  providers:", prov_named, flush=True)
    for ts, eid, info in sorted(interesting):
        print(f"  {fmt(ts)} id={eid} {info}", flush=True)
    return {
        "file": p.name,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "dur_s": (last_ts - first_ts) / 1e7,
        "lost": lost,
        "dxg_counts": {f"{k[0]}_v{k[1]}": v for k, v in sorted(dxg_counts.items())},
        "interesting": [{"ts": ts, "at": fmt(ts), "id": eid, "info": info} for ts, eid, info in sorted(interesting)],
    }

summary = []
for p_str in ETLS:
    res = scan_one(p_str)
    if res:
        summary.append(res)

Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics\scan_summary.json").write_text(json.dumps(summary, indent=2))

print("\n=== DXG SCHEMAS (selected) ===")
out_path = Path(r"c:\elish-pc\work\tasks\gpu-swarm-20261204\etl-forensics\dxg_schemas.json")
out_data = {f"{k[0]}_v{k[1]}": v for k, v in sorted(dxg_schemas.items())}
out_path.write_text(json.dumps(out_data, indent=2))
print(f"Saved {len(out_data)} DxgKrnl schemas to {out_path}")
