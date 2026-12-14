import ctypes as c
from pathlib import Path
from struct import Struct
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gpu-swarm-20261204" / "etl-forensics"))
from exact_forensics_report_data import DXG, RecordCallback, TraceLogfile, advapi, fmt
from inspect_isr import property_bytes


STACK = UUID("def2fe46-7bd6-4b80-bd94-f57fe20d0ce3").bytes_le
IMAGE = UUID("2cb15d1d-5fc1-11d2-abe1-00a0c911f518").bytes_le
LAYOUTS = {
    (27, 2): Struct("<Q12xQ"), (29, 2): Struct("<Q12xQ"),
    (30, 0): Struct("<QI28xQ"), (32, 0): Struct("<QI28xQ"),
    (175, 1): Struct("<QQIQIQI"), (176, 0): Struct("<QIQII"),
    (177, 1): Struct("<QIQIIIQIQ"), (178, 1): Struct("<QIIQIIIQQQ"),
    (180, 1): Struct("<QIIIIQ"), (540, 0): Struct("<QIIQQII"),
}
TDH_FIELDS = {
    175: ("hContext", "hQueuePacketContext", "PacketType", "uliSubmissionId", "ulQueueSubmitSequence",
          "pDmaBuffer", "QuantumStatus"),
    178: ("hContext", "PacketType", "SubmitSequence", "DmaBufferSize", "AllocationListSize",
          "PatchLocationListSize", "bPresent", "hDmaBuffer", "pQueuePacket", "ProgressFenceValue"),
    180: ("hContext", "PacketType", "SubmitSequence", "bPreempted", "bTimeouted", "pQueuePacket"),
}


class ExtendedDataItem(c.Structure):
    _fields_ = [("Reserved", c.c_uint16), ("Type", c.c_uint16), ("Linkage", c.c_uint16),
                ("Size", c.c_uint16), ("DataPtr", c.c_uint64)]


def load(path):
    events = {event_id: [] for event_id, _ in LAYOUTS}
    wire_lengths = {}
    nearby_stacks = []
    modules = set()
    image_name_offset_ok = None

    @RecordCallback
    def on_record(reference):
        nonlocal image_name_offset_ok
        record = reference.contents
        header = record.header
        provider = bytes(header.ProviderId)
        if provider == STACK and record.data and record.data_size >= 16 and header.DescriptorRemainder[3] == 32:
            event_clock, pid, tid = Struct("<QII").unpack(c.string_at(record.data, 16))
            nearby_stacks.append((header.TimeStamp, event_clock, pid, tid))
        if (provider == IMAGE and header.Flags & 0x40 and record.data and record.data_size > 56
                and header.DescriptorRemainder[0] == 3 and header.DescriptorRemainder[3] in (2, 3, 4, 10)):
            raw = c.string_at(record.data, record.data_size)
            base, size, module_pid = Struct("<QQI").unpack_from(raw)
            name = raw[56:].decode("utf-16le", errors="replace").split("\0")[0]
            if image_name_offset_ok is None:
                tdh_name = property_bytes(reference, "FileName")
                if not tdh_name.startswith("TDH"):
                    image_name_offset_ok = bytes.fromhex(tdh_name).decode("utf-16le").rstrip("\0") == name
            if name:
                modules.add((module_pid, base, size, Path(name).name.lower()))
        if provider != DXG or not record.data or not header.Flags & 0x40:
            return
        layout = LAYOUTS.get((header.EventId, header.DescriptorRemainder[0]))
        if layout and record.data_size >= layout.size:
            values = layout.unpack(c.string_at(record.data, layout.size))
            attached = []
            if record.extended_count and record.extended_data:
                data = c.cast(record.extended_data, c.POINTER(ExtendedDataItem))
                for i in range(record.extended_count):
                    item = data[i]
                    pcs = ()
                    if item.Type == 6 and item.DataPtr and item.Size >= 16 and item.Size % 8 == 0:
                        pcs = Struct(f"<{(item.Size - 8) // 8}Q").unpack(c.string_at(item.DataPtr + 8, item.Size - 8))
                    attached.append((item.Type, item.Size, pcs))
            events[header.EventId].append((header.TimeStamp, header.ProcessId, header.ThreadId, values, attached))
            if header.EventId in TDH_FIELDS and header.EventId not in wire_lengths:
                fields = TDH_FIELDS[header.EventId]
                wire_lengths[header.EventId] = [len(bytes.fromhex(value)) if not value.startswith("TDH") else value
                                                for value in (property_bytes(reference, name) for name in fields)]

    trace = TraceLogfile()
    trace.LogFileName = str(path.resolve(strict=True))
    trace.ProcessTraceMode = 0x10000000
    trace.EventRecordCallback = on_record
    handle = advapi.OpenTraceW(c.byref(trace))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise c.WinError(c.get_last_error())
    try:
        status = advapi.ProcessTrace(c.byref(c.c_uint64(handle)), 1, None, None)
        if status:
            raise c.WinError(status)
    finally:
        advapi.CloseTrace(handle)
    return events, wire_lengths, nearby_stacks, modules, image_name_offset_ok, trace.EventsLost


def stack_text(attached, modules, pid):
    result = []
    for _, _, pcs in attached:
        for pc in pcs:
            candidates = {(module, base) for mpid, base, size, module in modules
                          if (pc >= 0xFFFF000000000000 or pid == mpid) and base <= pc < base + size}
            if len(candidates) == 1:
                module, base = next(iter(candidates))
                result.append(f"{module}+{pc-base:#x}")
            elif pc:
                result.append(hex(pc))
    return " -> ".join(result)


def summarize(path):
    e, lengths, stacks, modules, name_ok, lost = load(path)
    td = [event for event in e[540] if event[3][1:3] == (0, 0) and event[3][4] - event[3][3] == 2]
    print(path.name, "lost", lost, "TDH lengths", lengths, "standalone StackWalk records", len(stacks),
          "image filename offset TDH verified", name_ok)
    for timeout, tpid, ttid, (_, _, _, done, sent, _, _), _ in td:
        print("  timeout", fmt(timeout), done, sent, f"{tpid}/{ttid}")
        contexts = {v[-1]: (v[0], v[1]) for _, _, _, v, _ in e[30] + e[32]}
        devices = {v[1]: v[0] for _, _, _, v, _ in e[27] + e[29]}
        notices = [row for row in e[177] if row[3][1] == 0 and done <= row[3][2] <= sent
                   and timeout - 35_000_000 < row[0] < timeout + 30_000_000
                   and contexts.get(row[3][0], (0, -1))[1] == 0]
        wanted = {row[3][:4] for row in notices if (row[3][2] == done and row[0] < timeout)
                  or (row[3][2] > done and (row[1], row[2]) == (tpid, ttid) and row[0] >= timeout)}
        for at, pid, tid, (ctx, qctx, kind, fence, seq, dma, qs), attached in sorted(e[175]):
            if (ctx, kind, fence, seq) not in wanted or not timeout - 35_000_000 < at < timeout:
                continue
            dev, node = contexts[ctx]
            owner = devices.get(dev)
            queue = max((row for row in e[178] if row[3][:3] == (ctx, kind, seq) and row[0] <= at), default=None)
            print(f"  175 {fence} seq={seq} at={fmt(at)} pid/tid={pid}/{tid} owner={owner} kind={kind} node={node}",
                  f"ctx={ctx:#x} qctx={qctx:#x} dma={dma:#x} qs={qs} ext={[(t, n) for t, n, _ in attached]}")
            print("    175 attached stack", stack_text(attached, modules, pid))
            if queue:
                qstamp, qpid, qtid, (_, _, _, size, alloc, patch, present, qdma, qptr, progress), qext = queue
                stacks_here = [(fmt(t), raw) for t, raw, spid, stid in stacks
                               if (spid, stid) == (qpid, qtid) and abs(t - qstamp) <= 1000]
                print(f"    178 at={fmt(qstamp)} pid/tid={qpid}/{qtid} size={size} allocs={alloc} patches={patch}",
                      f"present={present} hDmaBuffer={qdma:#x} pQueuePacket={qptr:#x} progress={progress}",
                      f"ext={[(t, n) for t, n, _ in qext]}",
                      "same-thread StackWalk within 0.1 ms", stacks_here[:4])
                print("    178 attached stack", stack_text(qext, modules, qpid))
                for when, qproc, qthread, closed, _ in e[180]:
                    if qstamp <= when < timeout + 30_000_000 and closed[:3] == (ctx, kind, seq) and closed[-1] == qptr:
                        print(f"    180 at={fmt(when)} {qproc}/{qthread} preempted={closed[3]} timeouted={closed[4]}")
            stacks_here = [(fmt(t), raw) for t, raw, spid, stid in stacks
                           if (spid, stid) == (pid, tid) and abs(t - at) <= 1000]
            print("    submit same-thread StackWalk within 0.1 ms", stacks_here[:4])
            for notice in notices:
                if notice[3][:4] == (ctx, kind, fence, seq):
                    print(f"    177 at={fmt(notice[0])} {notice[1]}/{notice[2]} irq={notice[3][4]} qs={notice[3][5]}")
            for completion in e[176]:
                if completion[3][:4] == (ctx, kind, fence, seq):
                    print(f"    176 at={fmt(completion[0])} {completion[1]}/{completion[2]} preempted={completion[3][4]}")


if __name__ == "__main__":
    for source in sys.argv[1:]:
        summarize(Path(source))
