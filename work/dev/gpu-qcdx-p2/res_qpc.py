#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only: derive QPC frequency from a local log that prints both an ISO-8601
timestamp (T=...) and a qpc=0x... value. Prints first/last pairs and median freq.
Usage: res_qpc.py <logfile>
"""
import re, sys, datetime, statistics

path = sys.argv[1]
rx = re.compile(r'T=(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z).*?qpc=(0x[0-9a-fA-F]+)')
pairs = []
with open(path, 'r', encoding='utf-8', errors='replace') as f:
    for line in f:
        m = rx.search(line)
        if m:
            ts = datetime.datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S.%fZ')
            qpc = int(m.group(2), 16)
            pairs.append((ts, qpc))
print(path, 'pairs:', len(pairs))
if len(pairs) < 2:
    sys.exit(0)
t0, q0 = pairs[0]
t1, q1 = pairs[-1]
dt = (t1 - t0).total_seconds()
dq = q1 - q0
print('first', t0, hex(q0), 'last', t1, hex(q1))
print('dt=%.6f s  dqpc=%d  => implied freq=%.3f Hz' % (dt, dq, dq / dt))
freqs = []
for (ta, qa), (tb, qb) in zip(pairs, pairs[1:]):
    dt2 = (tb - ta).total_seconds()
    if dt2 > 0.05:
        freqs.append((qb - qa) / dt2)
if freqs:
    print('per-interval freq median=%.3f mean=%.3f min=%.3f max=%.3f (n=%d)' %
          (statistics.median(freqs), statistics.fmean(freqs), min(freqs), max(freqs), len(freqs)))
    for name, guess in [('10MHz', 10e6), ('19.2MHz', 19.2e6), ('24MHz', 24e6), ('1GHz', 1e9)]:
        pass
