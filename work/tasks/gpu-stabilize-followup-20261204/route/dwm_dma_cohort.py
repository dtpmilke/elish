"""Count DWM data submits on node 0 and match the 3900-byte cases to TDR heads."""

from collections import defaultdict
import json
from pathlib import Path
import sys

from compare_first_submit import load


QUEUE_WINDOW = 20_000_000  # FILETIME ticks, two seconds
TIMEOUT_WINDOW = 35_000_000
DMA_BYTES = 3900
EXPECTED_TDH = {
    175: [8, 8, 4, 8, 4, 8, 4],
    178: [8, 4, 4, 8, 4, 4, 4, 8, 8, 8],
    180: [8, 4, 4, 4, 4, 8],
}


def summarize(path):
    events, lengths, _, modules, image_verified, lost = load(path)
    if lost or not image_verified or lengths != EXPECTED_TDH:
        raise ValueError(f"Trace coverage or field layout check failed for {path}")

    dwm_pids = {pid for pid, _, _, image in modules if image == "dwm.exe"}
    devices = defaultdict(set)
    for _, _, _, values, _ in events[27] + events[29]:
        devices[values[1]].add(values[0])
    contexts = defaultdict(set)
    for _, _, _, values, _ in events[30] + events[32]:
        contexts[values[-1]].add(values[:2])
    owners = {}
    for ctx, links in contexts.items():
        if len(links) != 1:
            continue
        (device, node), = links
        pids = devices.get(device, set())
        if node == 0 and len(pids) == 1 and pids <= dwm_pids:
            owners[ctx], = pids

    queues = defaultdict(list)
    for row in events[178]:
        at, pid, _, data, _ = row
        if owners.get(data[0]) == pid and data[1] == 0:
            queues[data[:3]].append((at, pid, data))

    submits = {}
    duplicates = 0
    ambiguous_queues = 0
    for at, _, _, data, _ in sorted(events[175]):
        ctx, _, kind, fence, sequence, _, _ = data
        if ctx not in owners or kind != 0:
            continue
        candidates = [q for q in queues[ctx, kind, sequence] if 0 <= at - q[0] <= QUEUE_WINDOW]
        if not candidates:
            continue
        latest = max(q[0] for q in candidates)
        matches = {q for q in candidates if q[0] == latest}
        if len(matches) != 1:
            ambiguous_queues += 1
            continue
        queue, = matches
        key = (ctx, kind, fence, sequence)
        duplicates += key in submits
        submits[key] = (at, queue)

    timeout_pairs = defaultdict(list)
    for at, _, _, data, _ in events[540]:
        _, node, engine, done, sent, _, _ = data
        if (node, engine) == (0, 0) and sent - done == 2:
            timeout_pairs[done + 1].append(at)

    matching_size = []
    for (ctx, _, fence, sequence), (at, (_, owner, queue_data)) in submits.items():
        if queue_data[3] != DMA_BYTES:
            continue
        timeout_times = [timeout for timeout in timeout_pairs[fence] if 0 < timeout - at < TIMEOUT_WINDOW]
        matching_size.append({
            "fence": fence, "sequence": sequence, "context": hex(ctx), "owner": owner,
            "tdr_head_matches": len(timeout_times),
        })

    return {
        "trace": path.parent.name,
        "events_lost": lost,
        "dwm_submits_matched": len(submits),
        "duplicate_submit_keys": duplicates,
        "ambiguous_queue_matches": ambiguous_queues,
        "matching_size": sorted(matching_size, key=lambda row: row["fence"]),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: dwm_dma_cohort.py <gpu.etl> [...]")
    print(json.dumps([summarize(Path(arg)) for arg in sys.argv[1:]], indent=2))
