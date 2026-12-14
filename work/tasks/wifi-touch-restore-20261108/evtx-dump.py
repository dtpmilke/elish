#!/usr/bin/env python3
"""One-pass dump of an .evtx to TSV: time, level, provider, eventid, data-joined.
Usage: python3 evtx-dump.py <file.evtx> <out.tsv> [hours_back]
Keeps the whole log by default (hours_back=0 means no cutoff)."""
import sys
import datetime as dt
import xml.etree.ElementTree as ET
from Evtx.Evtx import Evtx

NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
path, out = sys.argv[1], sys.argv[2]
hours = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
cutoff = None
if hours > 0:
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).astimezone()

n = kept = 0
with open(out, "w", encoding="utf-8", newline="") as fh, Evtx(path) as log:
    for rec in log.records():
        n += 1
        try:
            root = ET.fromstring(rec.xml())
        except Exception:
            continue
        s = root.find(f"{NS}System")
        if s is None:
            continue
        p = s.find(f"{NS}Provider")
        prov = p.get("Name") if p is not None else "?"
        eid = s.findtext(f"{NS}EventID") or "?"
        lv = s.findtext(f"{NS}Level") or ""
        t = s.find(f"{NS}TimeCreated")
        ts = t.get("SystemTime") if t is not None else ""
        if not ts:
            continue
        try:
            when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
        except ValueError:
            continue
        if cutoff and when < cutoff:
            continue
        data = [e.text.replace("\t", " ").replace("\n", " ").strip()
                for e in root.iter(f"{NS}Data") if e.text]
        kept += 1
        fh.write(f"{when:%Y-%m-%d %H:%M:%S}\tL{lv}\t{prov}\t{eid}\t{' | '.join(data)[:600]}\n")
print(f"# {path}: {n} records, kept {kept} -> {out}")
