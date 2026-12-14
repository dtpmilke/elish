import ctypes
import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "gpu-swarm-20261204" / "etl-forensics"))
from verify_recovery import fmt, load_events
from exact_forensics_report_data import RecordCallback, TraceLogfile, advapi


PROVIDERS = {
    UUID(guid).bytes_le: label
    for guid, label in (
        ("be491bba-e5b9-4ec1-bbc3-d439deb7df48", "QCDX ETW"),
        ("90e295fa-3deb-350a-fe79-acfa9e7b03e1", "WPP 195e70"),
        ("7bd40cf9-628e-3285-6f03-d062aab50cbc", "WPP 195ea8"),
    )
}


def records(path, start, end):
    result = []

    @RecordCallback
    def callback(pointer):
        record = pointer.contents
        event = record.header
        provider = bytes(event.ProviderId)
        if provider not in PROVIDERS or not start <= event.TimeStamp < end:
            return
        payload = ctypes.string_at(record.data, record.data_size) if record.data else b""
        result.append((event.TimeStamp, PROVIDERS[provider], event.EventId, event.ProcessId, event.ThreadId, payload))

    log = TraceLogfile()
    log.LogFileName = str(path.resolve(strict=True))
    log.ProcessTraceMode = 0x10000000
    log.EventRecordCallback = callback
    handle = advapi.OpenTraceW(ctypes.byref(log))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        status = advapi.ProcessTrace(ctypes.byref(ctypes.c_uint64(handle)), 1, None, None)
        if status:
            raise ctypes.WinError(status)
    finally:
        advapi.CloseTrace(handle)
    if log.EventsLost:
        raise ValueError(f"Lost {log.EventsLost} events in {path.name}")
    return sorted(result)


def main():
    events, _, lost = load_events(ROOT / "nfsu-gpu.etl")
    if lost or len(events[540]) != 1:
        raise ValueError("Expected one timeout in an intact GPU trace")
    stamp, pid, thread, _, node, engine, done, sent = events[540][0]
    notifications = [e for e in events[177] if stamp < e[0] < stamp + 8_000_000 and e[1:3] == (pid, thread)
                     and e[4] == 0 and done < e[5] <= sent]
    first = next(e for e in notifications if e[5] == done + 1)
    submit = max(e[0] for e in events[175] if e[3:7] == first[3:7] and e[0] < stamp)

    rows = records(ROOT / "nfsu-qcdx.etl", submit - 5_000_000, stamp + 8_000_000)
    print(json.dumps({"timeout": fmt(stamp), "submit": fmt(submit), "node_engine": [node, engine], "fences": [done, sent]}))
    for label, lower, upper in (("before-submit", submit - 5_000_000, submit), ("pending", submit, stamp),
                                ("recovery", stamp, stamp + 8_000_000)):
        selected = [r for r in rows if lower <= r[0] < upper]
        counts = Counter(f"{r[1]}:{r[2]}" for r in selected)
        print(json.dumps({"phase": label, "counts": counts, "collect_thread": sum(r[4] == thread for r in selected)}))
        for when, provider, event, process, tid, payload in selected:
            print(f"  {(when - stamp) / 10000:9.3f} ms  {provider:12s} {event:5d} {process}/{tid}  {len(payload):2d}B {payload[:48].hex()}")


if __name__ == "__main__":
    main()
