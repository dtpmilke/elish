"""Read the seven local ETLs and cross-check DxgKrnl packet/TDR correlation."""

import ctypes
from collections import defaultdict
from pathlib import Path
from struct import Struct
from uuid import UUID

from exact_forensics_report_data import DXG, ETLS, RecordCallback, TraceLogfile, advapi, fmt


PERFINFO = UUID("ce1dbfb4-137e-4da6-87b0-3f59aa102cbc").bytes_le
LAYOUTS = {
    (27, 2): Struct("<Q12xQ"),  # hProcessId, hDevice
    (29, 2): Struct("<Q12xQ"),
    (30, 0): Struct("<QI28xQ"),  # hDevice, NodeOrdinal, hContext
    (32, 0): Struct("<QI28xQ"),
    (175, 1): Struct("<Q8xIQI"),  # hContext, PacketType, SubmissionId, Sequence
    (177, 1): Struct("<QIQIIIQI"),  # hContext, PacketType, CompletionId, Sequence, InterruptType, QuantumStatus, VA, Flags
    (178, 1): Struct("<Q"),  # hContext, to cross-check the owner in the ETW header
    (467, 0): Struct("<QII"),
    (540, 0): Struct("<QIIQQ"),
    (548, 0): Struct("<QII"),
}


def load_events(path):
    events = defaultdict(list)
    isr = []

    @RecordCallback
    def callback(pointer):
        event = pointer.contents
        header = event.header
        provider = bytes(header.ProviderId)
        version = header.DescriptorRemainder[0]
        if not header.Flags & 0x40 or not event.data:
            return
        if provider == PERFINFO and header.DescriptorRemainder[3] == 67:
            isr.append(header.TimeStamp)
        if provider != DXG:
            return
        layout = LAYOUTS.get((header.EventId, version))
        if layout and event.data_size >= layout.size:
            payload = ctypes.string_at(event.data, layout.size)
            values = layout.unpack(payload)
            events[header.EventId].append((header.TimeStamp, header.ProcessId, header.ThreadId, *values))

    logfile = TraceLogfile()
    logfile.LogFileName = str(Path(path).resolve(strict=True))
    logfile.ProcessTraceMode = 0x10000000
    logfile.EventRecordCallback = callback
    handle = advapi.OpenTraceW(ctypes.byref(logfile))
    if handle == 0xFFFFFFFFFFFFFFFF:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        status = advapi.ProcessTrace(ctypes.byref(ctypes.c_uint64(handle)), 1, None, None)
        if status:
            raise ctypes.WinError(status)
    finally:
        advapi.CloseTrace(handle)
    for rows in events.values():
        rows.sort()
    return events, isr, logfile.EventsLost


def switches_with_completion(events, contexts, matches):
    timed_out = {(thread, done + 1, sent) for _, _, thread, _, _, _, done, sent in events[540]}
    previous_context = None
    switches = 0
    ordinary = 0
    for submitted, _, _, context, kind, fence, sequence in events[175]:
        if kind != 0 or contexts.get(context, (0, None))[1] != 0:
            continue
        changed = previous_context is not None and previous_context != context
        previous_context = context
        if not changed:
            continue
        switches += 1
        key = context, kind, fence, sequence
        ordinary += any(
            notice[0] >= submitted and notice[7:9] == (1, 3)
            and not any(notice[2] == thread and lo <= fence <= hi for thread, lo, hi in timed_out)
            for notice in matches[key]
        )
    return switches, ordinary


def summarize(tag, path, game_pid):
    events, isr, lost = load_events(path)
    contexts = {context: (device, node) for eid in (30, 32) for _, _, _, device, node, context in events[eid]}
    owners = {device: pid for eid in (27, 29) for _, _, _, pid, device in events[eid]}
    enqueuers = {context: pid for _, pid, _, context in events[178]}
    matches = defaultdict(list)
    for notice in events[177]:
        matches[tuple(notice[3:7])].append(notice)
    transitions, ordinary = switches_with_completion(events, contexts, matches)
    print(f"{tag}: lost={lost} 540={len(events[540])} ISR67_trace={len(isr)} known_node0_data_switches={transitions} with_ordinary_177={ordinary}")
    for tdr, pid, tid, adapter, node, engine, done, sent in events[540]:
        assert (pid, node, engine, sent - done) == (4, 0, 0, 2)
        print(f"  540 {fmt(tdr)} {pid}/{tid} {node}/{engine} completed={done} submitted={sent}")
        statuses = [(ts, status) for ts, _, thread, adp, _, status in events[548] if thread == tid and adp == adapter and tdr <= ts < tdr + 5_000_000]
        print(f"    548: {[(round((ts - tdr) / 10000, 4), hex(status)) for ts, status in statuses]}")
        for fence in range(done + 1, sent + 1):
            submits = [row for row in events[175] if row[5] == fence and row[0] < tdr and row[4] == 0]
            before = submits[-1] if submits else None
            if before:
                submitted, _, _, context, kind, _, sequence = before
                dev, recorded_node = contexts.get(context, (0, None))
                owner = owners.get(dev) or enqueuers.get(context)
                prev = next((r[3] for r in reversed(events[175]) if r[0] < submitted and r[4] == 0 and contexts.get(r[3], (0, None))[1] in (0, None)), None)
                notices = matches[context, kind, fence, sequence]
                marks = [row for row in events[467] if tdr <= row[0] < tdr + 30_000_000 and row[2] == tid and row[3] == dev and row[4] == 0]
                print(f"    {fence}: submit={fmt(submitted)} seq={sequence} context={context:#x} prev={prev and hex(prev)} node={recorded_node} owner={owner} matching_467_ms={[round((row[0] - tdr) / 10000, 4) for row in marks]} ISR67_pre540={sum(submitted <= ts < tdr for ts in isr)}")
            else:
                notices = [row for row in events[177] if row[5] == fence and row[4] == 0 and row[2] == tid]
                print(f"    {fence}: prior 175 missing")
            print(f"      177: {[(round((ts - tdr) / 10000, 4), p, t, hex(ctx), it, qs, hex(va), flags) for ts, p, t, ctx, _, _, _, it, qs, va, flags in notices if tdr - 120_000_000 <= ts <= tdr + 30_000_000]}")
        if game_pid:
            owned = [row for row in events[175] if owners.get(contexts.get(row[3], (0, None))[0]) == game_pid and row[4] == 0]
            print(f"    PID {game_pid} data submits: {[(fmt(row[0]), row[5], row[6]) for row in owned]}")


if __name__ == "__main__":
    for trace in ETLS:
        summarize(*trace)
