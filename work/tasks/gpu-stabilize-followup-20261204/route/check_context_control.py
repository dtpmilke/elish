from collections import Counter
from pathlib import Path
import re
import sys

from compare_first_submit import load, fmt


def summarize(directory):
    events, _, _, _, _, lost = load(directory / "gpu.etl")
    node_by_context = {values[-1]: values[1] for _, _, _, values, _ in events[30] + events[32]}
    completed = {(values[0], values[2], values[3]) for _, _, _, values, _ in events[177]
                 if values[1] == 0 and values[4] == 1}
    print("trace lost", lost)
    for event in events[540]:
        print("540", fmt(event[0]), "node, engine, finished, sent", event[3][1:5])

    for log_path in sorted(directory.glob("*.txt")):
        log = log_path.read_text(encoding="utf-8-sig")
        owner = re.search(r"^PID=0x([0-9a-f]+)$", log, re.MULTILINE)
        frames = re.findall(r"^FRAME_(BEGIN|OK) frame=0x[0-9a-f]+ slot=[AB] filetime_utc=0x([0-9a-f]+)$", log, re.MULTILINE)
        if not owner or not frames:
            print(log_path.name, "no measured frame range")
            continue
        pid = int(owner.group(1), 16)
        begin = int(frames[0][1], 16)
        end = int(frames[-1][1], 16)
        queued = {(values[0], values[2]) for when, proc, _, values, _ in events[178]
                  if proc == pid and values[1] == 0 and begin <= when <= end
                  and node_by_context.get(values[0]) == 0}
        submitted = [(values[0], values[3], values[4]) for when, _, _, values, _ in sorted(events[175])
                     if values[2] == 0 and (values[0], values[4]) in queued]
        counts = Counter(context for context, _, _ in submitted)
        changes = sum(a[0] != b[0] for a, b in zip(submitted, submitted[1:]))
        notified = sum(packet in completed for packet in submitted)
        print(log_path.name, f"PID={pid}", f"ok_frames={sum(kind == 'OK' for kind, _ in frames)}",
              f"node0_submits={len(submitted)}", f"context_changes={changes}", f"completed={notified}",
              {hex(context): count for context, count in counts.items()})


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
