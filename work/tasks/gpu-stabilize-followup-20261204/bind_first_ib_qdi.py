"""Bind a preempt-time QDI dump to the first active packet, offline."""

import argparse
import json
from pathlib import Path
import re

from read_kd_capture import values
from read_preempt_capture import parse
from read_qdi_context import read_contexts


MARKER = re.compile(
    r"(?m)^[ \t]*(?:\d+:\s*kd>[ \t]*)?"
    r"\[ELISH-P2J-(PREEMPT-RAM-BEGIN|QDI-RING-BEGIN|QDI-RING-END)\][ \t]*\r?$"
)
WRITE_COMPLETE = re.compile(r"(?mi)^[ \t]*Writing 8000 bytes\.*[ \t]*\r?$")
DWORD = 0xFFFFFFFF


def find_capture(log):
    preempt = None
    pending = None
    captures = []
    for marker in MARKER.finditer(log):
        name = marker[1]
        if name == "PREEMPT-RAM-BEGIN":
            preempt = marker.start()
            pending = None
        elif name == "QDI-RING-BEGIN":
            pending = (preempt, marker.start(), marker.end()) if preempt is not None else None
        elif pending is not None:
            start, qdi_marker, qdi_body = pending
            pending = None
            body = log[qdi_body:marker.start()]
            if WRITE_COMPLETE.search(body):
                cursors = values(body, 8)
                if len(cursors) != 1:
                    raise ValueError("Expected one DWORD reservation cursor for the QDI dump")
                captures.append((log[start:qdi_marker], cursors[0]))
    if len(captures) != 1:
        raise ValueError("Expected exactly one successful QDI dump tied to a preempt snapshot")
    preempt_log, cursor = captures[0]
    return parse(preempt_log)[0], cursor


def bind_capture(snapshot, ring, cursor):
    started = snapshot["started"]
    completed = snapshot["completed"]
    submitted = snapshot["submitted"]
    if ((started - completed) & DWORD) != 1 or ((submitted - completed) & DWORD) != 2:
        raise ValueError("Preempt snapshot does not identify the first of two pending packets")
    contexts = read_contexts(ring, cursor, started)
    candidates = {entry["context_cpu_va"] for entry in contexts}
    if len(candidates) != 1:
        raise ValueError(f"Expected one QDI context for token {started}, found {len(candidates)}")

    markers = snapshot.get("started_packet_markers", {})
    records = markers.get("pseudo_id1_gpu_records_before_ib", [])
    if len(records) != 1 or not int(records[0], 0):
        raise ValueError(f"Complete first-packet ring evidence with one pseudo id1 is missing for token {started}")
    if "device_cpu_va" not in snapshot or "preempt_fence" not in snapshot:
        raise ValueError("Preempt device identity or fence is missing")

    return {
        "device_cpu_va": snapshot["device_cpu_va"],
        "context_cpu_va": candidates.pop(),
        "preempt_fence": snapshot["preempt_fence"],
        "started": started,
        "completed": completed,
        "submitted": submitted,
        "qdi_cursor": hex(cursor),
        "qdi_records": contexts,
        "gpu_save_record": records[0],
        "first_ib_gpu_va": markers["first_ib_gpu_va"],
        "first_ib_dwords": markers["first_ib_dwords"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kd_log", type=Path)
    parser.add_argument("qdi_ring", type=Path)
    args = parser.parse_args()
    try:
        snapshot, cursor = find_capture(args.kd_log.read_text(encoding="utf-8", errors="replace"))
        print(json.dumps(bind_capture(snapshot, args.qdi_ring.read_bytes(), cursor), indent=2))
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
