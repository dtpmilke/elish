import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "etl-forensics"))
from verify_recovery import fmt, load_events


def inspect(path):
    events, _, lost = load_events(path)
    nodes = defaultdict(set)
    for event in events[30] + events[32]:
        nodes[event[5]].add(event[4])

    submits = [row for row in events[175] if row[4] == 0]
    slots = defaultdict(list)
    for index, row in enumerate(submits):
        slots[row[3:7]].append(index)

    timeouts = [row for row in events[540] if row[4:6] == (0, 0) and row[7] - row[6] == 2]
    rows = []
    for index, (stamp, pid, thread, _, _, _, done, sent) in enumerate(timeouts):
        end = min(stamp + 30_000_000, timeouts[index + 1][0]) if index + 1 < len(timeouts) else stamp + 30_000_000
        matches = defaultdict(set)
        for notice in events[177]:
            at, proc, tid, context, kind, fence, sequence, irq_type, *_ = notice
            if (stamp <= at < end and (proc, tid) == (pid, thread) and kind == 0
                    and irq_type in (1, 2) and done < fence <= sent and nodes[context] == {0}):
                indexes = [i for i in slots[context, kind, fence, sequence] if submits[i][0] < stamp]
                if indexes:
                    matches[fence].add(indexes[-1])

        result = {"at": fmt(stamp), "first_fence": done + 1, "previous_data_submit": "unresolved"}
        if len(matches[done + 1]) == len(matches[sent]) == 1:
            first = next(iter(matches[done + 1]))
            second = next(iter(matches[sent]))
            if first < second and first > 0:
                before, current = submits[first - 1], submits[first]
                if nodes[before[3]] == {0}:
                    result["previous_data_submit"] = "same_context" if before[3] == current[3] else "different_context"
                    result["context"] = hex(current[3])
                    result["previous_fence"] = before[5]
                else:
                    result["previous_data_submit"] = "previous_node_not_confirmed_zero"
        rows.append(result)

    return {"phase": path.stem, "lost": lost, "counts": dict(Counter(row["previous_data_submit"] for row in rows)), "episodes": rows}


if __name__ == "__main__":
    for phase in ("A", "B", "R"):
        print(json.dumps(inspect(ROOT / f"{phase}.etl")))
