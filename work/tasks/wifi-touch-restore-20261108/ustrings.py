#!/usr/bin/env python3
"""Extract UTF-16LE strings from a registry hive and report device-description-ish hits."""
import re
import sys

path = sys.argv[1]
pat = re.compile(r"[ -~]{4,}")
data = open(path, "rb").read()
text = data.decode("utf-16-le", errors="ignore")
hits = []
for m in pat.finditer(text):
    s = m.group(0)
    if re.search(r"(?i)(touch|wlan|wifi|qca|ath1|i2c|gpio|ELSH|elish|QCOM05|17CB)", s):
        hits.append(s)
seen = set()
for s in hits:
    if s in seen:
        continue
    seen.add(s)
    print(s)
print(f"# {len(seen)} unique hits", file=sys.stderr)
