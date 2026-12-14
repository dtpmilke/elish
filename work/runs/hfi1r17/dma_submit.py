"""Find the scheduler-side DMA packets at the first engine-0 TDR of a recorded boot."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def read_events(path):
    output = subprocess.check_output([HERE / "dma-events-x64.exe", path.resolve()], text=True)
    first, *lines = output.splitlines()
    clock, kind, freq, lost, count = first.split()
    if clock != "clock" or kind != "1" or int(freq) <= 0 or lost != "lost":
        raise ValueError(f"Unsupported trace header {first}")
    rows = []
    for line in lines:
        event, version, qpc, pid, tid, *payload = line.split()
        fields = {k: int(v) for k, v in (field.split("=", 1) for field in payload)}
        rows.append(dict(id=int(event), version=int(version), qpc=int(qpc), pid=int(pid),
                         tid=int(tid), fields=fields))
    rows.sort(key=lambda r: r["qpc"])
    return int(freq), int(count), rows


def analyze(rows, frequency):
    devices, contexts = {}, {}
    context_rows, context_ends, queues, packets = {}, {}, {}, []
    active_dma = {}
    timeout = None
    for i, r in enumerate(rows):
        event, d = r["id"], r["fields"]
        if event in (27, 29):
            devices[d["hDevice"]] = d["pDxgAdapter"]
        elif event == 28:
            devices.pop(d["hDevice"], None)
        elif event in (30, 32):
            if d["hContext"] in contexts:
                context_ends[contexts[d["hContext"]]] = i
            contexts[d["hContext"]] = i
            context_rows[i] = (r, devices.get(d["hDevice"]))
        elif event == 31:
            previous = contexts.pop(d["hContext"], None)
            if previous is not None:
                context_ends[previous] = i
        elif event == 540 and d["EngineOrdinal"] == 0 and timeout is None:
            timeout = (i, r)
        elif event in (178, 244, 245, 180, 179, 175, 176, 177):
            life = contexts.get(d["hContext"])
            if life is None:
                continue
            seq = d.get("SubmitSequence", d.get("ulQueueSubmitSequence"))
            lane = queues.setdefault((life, seq), {})
            if event in (178, 244, 245):
                lane.setdefault(d["pQueuePacket"], []).append(dict(start=r, sequence_info=[]))
            elif event == 179:
                if len(lane) == 1:
                    current = next(iter(lane.values()))
                    if len(current) == 1:
                        current[0]["sequence_info"].append(r)
            elif event == 180:
                queue = lane.get(d["pQueuePacket"], [])
                if len(queue) == 1 and (not d["bPreempted"] or d["bTimeouted"]):
                    queue[0]["end"] = r
                    lane.pop(d["pQueuePacket"])
            else:
                fence = d.get("uliSubmissionId", d.get("uliCompletionId"))
                key = life, seq, d["PacketType"], fence
                if event == 175:
                    packet = dict(start=r, queue_candidates=[q for group in lane.values() for q in group],
                                  interrupts=[], life=life, index=i)
                    packets.append(packet)
                    active_dma.setdefault(key, []).append(packet)
                elif len(active_dma.get(key, [])) == 1:
                    packet = active_dma[key][0]
                    if event == 177:
                        packet["interrupts"].append(r)
                    elif event == 176:
                        packet["end"] = r
                        packet["end_index"] = i
                        del active_dma[key]
    if timeout is None:
        raise ValueError("No engine-0 timeout in this recording")
    cut_index, cut = timeout
    cd = cut["fields"]
    lo, hi = cd["LastHwCompletedFenceId"], cd["LastHwSubmittedFenceId"]
    if lo > hi:
        raise ValueError("Fence reset/wrap at TDR requires separate epoch reconstruction")
    candidates = []
    for packet in packets:
        start = packet["start"]
        if packet["index"] >= cut_index or packet.get("end_index", cut_index) < cut_index:
            continue
        if context_ends.get(packet["life"], cut_index) < cut_index:
            continue
        if not lo < start["fields"]["uliSubmissionId"] <= hi:
            continue
        ctx, adapter = context_rows[packet["life"]]
        if adapter != cd["pDxgAdapter"] or ctx["fields"]["NodeOrdinal"] != cd["NodeOrdinal"]:
            continue
        queues_for_packet = packet["queue_candidates"]
        item = dict(context_create=ctx, adapter=hex(adapter), dma_start=start,
                    queue_candidates=queues_for_packet, dma_interrupts=packet["interrupts"],
                    dma_stop=packet.get("end"))
        if len(queues_for_packet) == 1:
            q = queues_for_packet[0]["start"]
            item["queue_to_dma_ms"] = (start["qpc"] - q["qpc"]) * 1000 / frequency
        candidates.append(item)
    return dict(first_engine0_timeout=cut, candidates=candidates,
                attribution="Same live context/device, adapter and node; DMA events omit engine ordinal.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etl", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    frequency, lost, rows = read_events(args.etl)
    report = analyze(rows, frequency)
    with args.etl.open("rb") as f:
        report.update(etl_sha256=hashlib.file_digest(f, "sha256").hexdigest(),
                      qpc_frequency=frequency, header_events_lost=lost)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
