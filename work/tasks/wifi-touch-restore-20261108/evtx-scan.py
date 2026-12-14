#!/usr/bin/env python3
"""Print recent Windows event-log records of interest from System.evtx copies.
Usage: python3 evtx-scan.py <file.evtx> [hours_back] [--grep WORD]
Output is compact: time, provider, event id, first N data fields."""
import sys
import datetime as dt
from Evtx.Evtx import Evtx
import xml.etree.ElementTree as ET

NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
path = sys.argv[1]
hours = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
grep = None
if "--grep" in sys.argv:
    grep = sys.argv[sys.argv.index("--grep") + 1]
cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)

INTEREST = {"7000", "7001", "7009", "7026", "7045", "219", "411", "430", "400",
            "7023", "7024", "7031", "7034", "41", "1001", "6008", "161", "440"}

rows = []
with Evtx(path) as log:
    for rec in log.records():
        try:
            root = ET.fromstring(rec.xml())
        except Exception:
            continue
        sysnode = root.find(f"{NS}System")
        if sysnode is None:
            continue
        prov = sysnode.find(f"{NS}Provider")
        prov = prov.get("Name") if prov is not None else "?"
        eid = sysnode.findtext(f"{NS}EventID") or "?"
        t = sysnode.find(f"{NS}TimeCreated")
        ts = t.get("SystemTime") if t is not None else None
        if not ts:
            continue
        when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if when < cutoff:
            continue
        data = [e.text or "" for e in root.iter(f"{NS}Data")]
        text = " | ".join(data)
        if grep and grep.lower() not in (prov + text).lower():
            continue
        if not grep and eid not in INTEREST:
            continue
        rows.append((when, prov, eid, text[:400]))

rows.sort()
print(f"# {path}: {len(rows)} matching records since {cutoff.isoformat(timespec='seconds')}")
for when, prov, eid, text in rows:
    print(f"{when.astimezone():%Y-%m-%d %H:%M:%S} | {prov} | {eid} | {text}")
