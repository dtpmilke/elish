"""RO helper v4: max 'Date:' per dump file in out2, so dump freshness == journal freshness."""
import re
from pathlib import Path

OUT2 = Path('C:/elish-pc/work/runs/boot2-20261108/out2')
pat = re.compile(r'Date:\s*(\d{4}-\d{2}-\d{2}T[\d:.]+Z)')
boot = re.compile(r'Event ID:\s*(12|13|27|20|32|100)\b')
for p in sorted(OUT2.glob('*.txt')):
    if p.stat().st_size == 0:
        print(f'{p.name:34s} EMPTY (0 bytes)')
        continue
    raw = p.read_bytes()
    txt = raw.decode('utf-8', errors='replace')
    ds = pat.findall(txt)
    if not ds:
        txt = raw.decode('utf-16', errors='replace')
        ds = pat.findall(txt)
    print(f'{p.name:34s} {p.stat().st_size:8d} dates={len(ds):6d} '
          f'min={min(ds) if ds else "-"} max={max(ds) if ds else "-"}')
