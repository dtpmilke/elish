"""Correlate the window control's phase marks with a bounded DxgKrnl trace."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

from compare_first_submit import fmt, load


EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
TRIAL = re.compile(r"^CONTEXT_TRIAL_(START|END)=(\S+) AT=(\S+)$", re.M)
MARK = re.compile(r"^(\w+) frame=0x[\da-f]+ slot=([AB]) filetime_utc=0x([\da-f]+)$", re.M)


def ticks(stamp):
    delta = datetime.fromisoformat(stamp) - EPOCH
    return (delta.days * 86400 + delta.seconds) * 10_000_000 + delta.microseconds * 10


def summarize(directory):
    events, lengths, _, _, _, lost = load(directory / "gpu.etl")
    log = (directory / "run.log").read_text(encoding="utf-8-sig")
    runs = {trial: {} for _, trial, _ in TRIAL.findall(log)}
    for edge, trial, at in TRIAL.findall(log):
        runs[trial][edge] = ticks(at)
    idle = re.search(r"^LAUNCHER_IDLE_BEGIN=(\S+).*?^LAUNCHER_IDLE_END=(\S+)", log, re.M | re.S)
    if idle:
        runs = {"idle": {"START": ticks(idle[1]), "END": ticks(idle[2])}, **runs}

    dwm_pids = {int(pid) for match in re.findall(r"^DWM_PIDS_(?:BEFORE|AFTER)=([\d,]+)$", log, re.M)
                for pid in match.split(",")}
    if lost or not dwm_pids or lengths.get(178) != [8, 4, 4, 8, 4, 4, 4, 8, 8, 8]:
        raise ValueError("DxgKrnl queue layout, trace loss or DWM ownership could not be verified")

    timeouts = [(at, data) for at, _, _, data, _ in events[540] if data[1:3] == (0, 0)]
    submit_rows = [(at, data) for at, _, _, data, _ in events[175] if data[2] == 0]
    result = {"dwm_pids": sorted(dwm_pids), "events_lost": lost, "trials": {}}
    for trial, bounds in runs.items():
        start, end = bounds["START"], bounds["END"]
        trial_text = "" if trial == "idle" else (directory / f"{trial}.txt").read_text(encoding="utf-8-sig")
        marks = [(int(at, 16), f"{phase} {slot}") for phase, slot, at in MARK.findall(trial_text)]
        marks.sort()
        queues = [(at, data) for at, pid, _, data, _ in events[178]
                  if start <= at <= end and pid in dwm_pids and data[1] == 0]
        matches = []
        for queued_at, data in queues:
            if data[3] != 3900:
                continue
            ctx, kind, seq = data[:3]
            submits = {(row[3], at) for at, row in submit_rows
                       if 0 <= at - queued_at <= 20_000_000 and (row[0], row[2], row[4]) == (ctx, kind, seq)}
            heads = sorted({fence for fence, submitted_at in submits for timeout_at, row in timeouts
                            if row[3] + 1 == fence and row[4] - row[3] == 2
                            and 0 < timeout_at - submitted_at < 35_000_000})
            previous = [phase for at, phase in marks if at <= queued_at]
            following = [phase for at, phase in marks if at > queued_at]
            matches.append({"queued": fmt(queued_at), "sequence": seq, "tdr_head_fences": heads,
                            "previous_phase": previous[-1] if previous else None,
                            "next_phase": following[0] if following else None})
        result["trials"][trial] = {
            "phase_marks": [[fmt(at), phase] for at, phase in marks if not phase.startswith("FRAME_")],
            "dwm_data_queues": len(queues),
            "3900_byte_matches": matches,
            "node0_engine0_timeouts": [{"time": fmt(at), "completed": row[3], "submitted": row[4]}
                                       for at, row in timeouts if start <= at <= end],
        }
    return result


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
