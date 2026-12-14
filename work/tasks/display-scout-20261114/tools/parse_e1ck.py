# parse_e1ck.py - сводка меток пресета E1ck из kd out.log (только чтение).
# Запуск: python work/tasks/display-scout-20261114/tools/parse_e1ck.py C:/kd/out.log [start_line] [qcdx_base_hex]
import re, sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else 'C:/kd/out.log'
start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
base = int(sys.argv[3], 16) if len(sys.argv) > 3 else None
L = open(path, 'rb').read().decode('utf-8', 'replace').splitlines()
LABEL = re.compile(r'^\[([A-Z0-9-]+)\]$')
SKIP = {'FIX-IDX'}
REG = re.compile(r'\b(w\d+|x\d+|lr)=([0-9a-f]+)')
MEM = re.compile(r'^([0-9a-f`]{8,17})\s+((?:[0-9a-f]{8,16}\s*)+)$')
STK = re.compile(r'^[0-9a-f]{2}\s+(\S+!\S+|\S+\+0x[0-9a-f]+|qcdxkm8250\S*)')

def rva(v):
    try:
        x = int(v, 16)
    except ValueError:
        return v
    if base and base <= x < base + 0x400000:
        return 'q+%x' % (x - base)
    return v.lstrip('0') or '0'

events = []
i = max(start - 1, 0)
while i < len(L):
    m = LABEL.match(L[i].strip())
    if not m or m.group(1) in SKIP:
        i += 1
        continue
    lab = m.group(1)
    parts = []
    j = i + 1
    while j < len(L) and j < i + 40:
        t = L[j].strip()
        if LABEL.match(t):
            break
        for a, b in REG.findall(t):
            parts.append('%s=%s' % (a, rva(b)))
        mm = MEM.match(t)
        if mm:
            parts.append('[' + ' '.join(mm.group(2).split()[:8]) + ']')
        sm = STK.match(t)
        if sm:
            parts.append('<' + sm.group(1) + '>')
        j += 1
    events.append((i + 1, lab, ' '.join(parts)))
    i = j

c = Counter(e[1] for e in events)
print('counts:', dict(c))
prev = None
rep = 0
for n, lab, txt in events:
    key = (lab, txt)
    if key == prev:
        rep += 1
        continue
    if rep:
        print('      (повтор x%d)' % rep)
        rep = 0
    print(n, '[%s]' % lab, txt[:400])
    prev = key
if rep:
    print('      (повтор x%d)' % rep)
