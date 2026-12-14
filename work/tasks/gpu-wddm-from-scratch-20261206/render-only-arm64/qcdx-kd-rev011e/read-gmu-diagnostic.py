"""Decode the QCDX event used to mark a GMU failure branch."""

import csv
import struct
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[2] / "gpu-stabilize-followup-20261204"))
from correlate_nfsu_etw import records


path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "qcdx-gmu.etl"
with (ROOT / "qcdx-gmu-etw-tags.tsv").open() as stream:
    tags = {int(row["marker"], 16): row["branch_rva"] for row in csv.DictReader(stream, delimiter="\t")}
events = records(path, 0, 1 << 64)
print(f"QCDX_EVENTS={len(events)}")
for timestamp, provider, event_id, process, thread, payload in events:
    if provider != "QCDX ETW" or event_id != 2423:
        continue
    print(f"EVENT_2423={timestamp} PID={process} TID={thread} PAYLOAD={payload.hex()}")
    if len(payload) != 12:
        continue
    _, marker, _ = struct.unpack("<III", payload)
    if marker in tags:
        print(f"GMU_FIRST_FAILURE={tags[marker]} MARKER=0x{marker:08x}")
