import ctypes
import json
import sys
from collections import Counter
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parent
SWARM = ROOT.parent / "gpu-swarm-20261204"
sys.path.insert(0, str(SWARM / "etl-forensics"))
from exact_forensics_report_data import DXG, RecordCallback, TraceLogfile, advapi


QCDX = {
    UUID(guid).bytes_le: guid
    for guid in (
        "57e95397-c84e-4f53-9473-56207aaa5938",
        "be491bba-e5b9-4ec1-bbc3-d439deb7df48",
        "5412704e-b2e1-4624-8ffd-55777b8f7373",
        "e2433fce-972c-4f46-89e1-afdb45cdce66",
        "310a912a-008e-4148-bb92-3db5037b8ca5",
        "a77e292c-44cf-4821-907a-93ac09231a2d",
        "af531841-da56-4e11-87ee-1d4f673bc873",
        "e55d560e-55fa-47c3-a3ec-2aa0c319c2ef",
    )
}
PERFINFO = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le


def audit(path):
    qcdx = Counter()
    dxg = Counter()
    other_providers = Counter()
    trace_messages = Counter()
    isr = 0

    @RecordCallback
    def callback(pointer):
        nonlocal isr
        event = pointer.contents.header
        provider = bytes(event.ProviderId)
        if event.Flags & 0x8:
            trace_messages[provider] += 1
        if provider in QCDX:
            qcdx[QCDX[provider]] += 1
        elif provider == DXG and event.EventId in (175, 177, 540):
            dxg[event.EventId] += 1
        elif provider == PERFINFO and event.DescriptorRemainder[3] == 67:
            isr += 1
        else:
            other_providers[provider] += 1

    log = TraceLogfile()
    log.LogFileName = str(path.resolve(strict=True))
    log.ProcessTraceMode = 0x10000000
    log.EventRecordCallback = callback
    handle = advapi.OpenTraceW(ctypes.byref(log))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = advapi.ProcessTrace(ctypes.byref(ctypes.c_uint64(handle)), 1, None, None)
        if result:
            raise ctypes.WinError(result)
    finally:
        advapi.CloseTrace(handle)

    return {"trace": path.name, "events_lost": log.EventsLost, "dxg": dxg, "kernel_isr": isr, "qcdx": qcdx,
            "trace_messages": {str(UUID(bytes_le=provider)): n for provider, n in trace_messages.most_common(12)},
            "other_providers": {str(UUID(bytes_le=provider)): n for provider, n in other_providers.most_common(12)}}


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(audit(Path(name))))
