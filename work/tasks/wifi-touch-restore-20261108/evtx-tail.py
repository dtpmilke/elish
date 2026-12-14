#!/usr/bin/env python3
"""Print the LAST N records of an evtx file (any provider/id), compact, with local time."""
import sys
import datetime as dt
import xml.etree.ElementTree as ET
from collections import deque
from Evtx.Evtx import Evtx

NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
path = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 15
tail = deque(maxlen=n)
total = 0
last_ts = None
with Evtx(path) as log:
    for rec in log.records():
        total += 1
        try:
            root = ET.fromstring(rec.xml())
        except Exception:
            continue
        s = root.find(f"{NS}System")
        p = s.find(f"{NS}Provider")
        prov = p.get("Name") if p is not None else "?"
        eid = s.findtext(f"{NS}EventID")
        t = s.find(f"{NS}TimeCreated")
        ts = t.get("SystemTime") if t is not None else None
        if ts:
            last_ts = ts
        data = [e.text or "" for e in root.iter(f"{NS}Data")]
        tail.append((ts, prov, eid, " | ".join(data)[:220]))
print(f"# {path}: total records {total}, newest timestamp {last_ts}")
for ts, prov, eid, text in tail:
    print(f"{ts} | {prov} | {eid} | {text}")
