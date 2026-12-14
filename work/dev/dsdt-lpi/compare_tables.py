#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compact comparison of _LPI Flags across DSDT images."""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lpi_tool


def main():
    rows = []
    for path in sys.argv[1:]:
        d = open(path, "rb").read()
        lpis = lpi_tool.find_lpis(d)
        states = [st for lpi in lpis for st in lpi["states"]]
        by_short = {}
        for st in states:
            by_short.setdefault(st["name"].rsplit(".", 1)[-1], []).append(st)
        row = {"file": os.path.basename(path), "sha1": hashlib.sha1(d).hexdigest(),
               "size": len(d), "states": len(states)}
        for short in ("C1", "C2", "C3", "C4", "D2", "D4", "DRIPS"):
            vals = by_short.get(short, [])
            row[short] = ",".join(str(x["flags"]) for x in vals) if vals else "-"
            row[short + "_p"] = ",".join(str(x["parent"]) for x in vals) if vals else "-"
        # latency of CPU0 and CPU7 representative states
        cpu0 = by_short.get("C1", [])
        row["c3_min"] = ",".join(str(x["min_residency"]) for x in by_short.get("C3", []))
        row["c3_wake"] = ",".join(str(x["wake_latency"]) for x in by_short.get("C3", []))
        row["c4_min"] = ",".join(str(x["min_residency"]) for x in by_short.get("C4", []))
        row["c4_wake"] = ",".join(str(x["wake_latency"]) for x in by_short.get("C4", []))
        rows.append(row)
    keys = ("file", "size", "sha1", "states", "C1", "C2", "C3", "C4", "D2", "D4", "DRIPS",
            "c3_min", "c3_wake", "c4_min", "c4_wake")
    for r in rows:
        print("")
        print("## %s" % r["file"])
        print("size=%d sha1=%s states=%d" % (r["size"], r["sha1"], r["states"]))
        print("flags: C1=%s C2=%s C3=%s C4=%s D2=%s D4=%s DRIPS=%s" % tuple(
            r[k] for k in ("C1", "C2", "C3", "C4", "D2", "D4", "DRIPS")))
        print("parent: C1=%s C2=%s C3=%s C4=%s D2=%s D4=%s DRIPS=%s" % tuple(
            r[k + "_p"] for k in ("C1", "C2", "C3", "C4", "D2", "D4", "DRIPS")))
        print("C3 min/wake: %s / %s" % (r["c3_min"], r["c3_wake"]))
        print("C4 min/wake: %s / %s" % (r["c4_min"], r["c4_wake"]))


if __name__ == "__main__":
    main()
