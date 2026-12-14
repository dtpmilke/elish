import re
with open(r'C:\elish-pc\work\dev\sleep-verify\out\sleepstudy-report-20261123-140026.html', 'r', encoding='utf-8', errors='ignore') as f:
    txt = f.read()
for m in re.finditer(r'("EntryTimestampLocal":"2026-11-2[23][^"]+.*?)(?="EntryTimestampLocal"|$)', txt, re.S):
    chunk = m.group(1)[:600]
    if '"Type":1' in chunk or 'Connected' in chunk or 'Sleep' in chunk or 'SwDrips' in chunk or 'HwDrips' in chunk:
        ts = re.search(r'"EntryTimestampLocal":"([^"]+)"', chunk)
        dur = re.search(r'"Duration":(\d+)', chunk)
        en = re.search(r'"EnergyChange":(-?\d+)', chunk)
        sw = re.search(r'"SwDrips":(\d+)', chunk)
        hw = re.search(r'"HwDrips":(\d+)', chunk)
        tp = re.search(r'"Type":(\d+)', chunk)
        print(f"ts={ts.group(1) if ts else '?'} type={tp.group(1) if tp else '?'} dur={dur.group(1) if dur else '?'} energy={en.group(1) if en else '?'} sw={sw.group(1) if sw else '?'} hw={hw.group(1) if hw else '?'}")
