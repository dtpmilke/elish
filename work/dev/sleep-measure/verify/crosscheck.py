#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Независимая проверка разбора образцов (не часть планшетных скриптов).

Повторяет ту же логику на Python:
  - ss6.html: все сессии, выбор самой длинной > 60 c после метки;
  - elishnt-5.log: доли engaged=1/0 в окне [метка, выход из сессии].

Запуск:
    python verify/crosscheck.py
"""
import datetime as dt
import re
import sys
from pathlib import Path

SS = Path(r"C:\elish-pc\work\runs\sleep-20261106b\ss6.html")
LOG = Path(__file__).resolve().parent.parent / "samples" / "elishnt-5.log"
START = dt.datetime(2026, 11, 6, 20, 0, 0, tzinfo=dt.timezone.utc)


def parse_utc(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def main() -> int:
    text = SS.read_text(encoding="utf-8-sig")
    pat = re.compile(
        r'"Type":(\d+),"SessionId":(\d+),[^{}]*?'
        r'"EntryTimestamp":"([^"]+)","EntryTimestampLocal":"[^"]*",'
        r'"ExitTimestamp":"([^"]+)","ExitTimestampLocal":"[^"]*",'
        r'"Duration":(\d+),"OnAc":(true|false),[^{}]*?'
        r'"EntryRemainingCapacity":(\d+),"EntryFullChargeCapacity":(\d+),'
        r'"ExitRemainingCapacity":(\d+)'
    )
    sessions = []
    for m in pat.finditer(text):
        sessions.append(
            {
                "type": int(m.group(1)),
                "sid": int(m.group(2)),
                "entry": parse_utc(m.group(3)),
                "exit": parse_utc(m.group(4)),
                "dur": int(m.group(5)) / 1_000_000.0,
                "ac": m.group(6) == "true",
                "er": int(m.group(7)),
                "ef": int(m.group(8)),
                "xr": int(m.group(9)),
            }
        )
    after = [s for s in sessions if s["entry"] >= START]
    cand = sorted((s for s in after if s["dur"] > 60), key=lambda s: s["dur"], reverse=True)
    print(f"ss.html: {SS.stat().st_size} bytes, sessions={len(sessions)}, after_mark={len(after)}, over_60s={len(cand)}")
    if not cand:
        print("no session")
        return 1
    b = cand[0]
    used = b["er"] - b["xr"]
    watts = used * 3.6 / b["dur"] if (not b["ac"] and used > 0 and b["dur"] > 0) else None
    print(
        f"selected: type={b['type']} sid={b['sid']} entry={b['entry'].isoformat()} "
        f"exit={b['exit'].isoformat()} dur={b['dur']:.1f}s ac={b['ac']}"
    )
    print(f"capacity: {b['er']} / {b['ef']} / {b['xr']} mWh; used={used} mWh; W={watts:.3f}" if watts else "W=n/a")

    log_text = LOG.read_text(encoding="utf-8-sig")
    tick = re.compile(
        r"^T=(\S+)\s+idx=(-?\d+)\s+mask=(0x[0-9A-Fa-f]+)\s+pdc=(-?\d+)\s+"
        r"engaged=([01])\s+enabled=(\d+)\s+aoac=(\d+)\s+cnt=(\d+)\s+"
        r"ref0=(0x[0-9A-Fa-f]+)\s+ref1=(0x[0-9A-Fa-f]+)\s+ref2=(0x[0-9A-Fa-f]+)\s+"
        r"qpc=(0x[0-9A-Fa-f]+)\s+src=(\S+)",
        re.MULTILINE,
    )
    rows = []
    total_ticks = 0
    for m in tick.finditer(log_text):
        if m.group(13) != "sleeptick":
            continue
        total_ticks += 1
        t = parse_utc(m.group(1))
        if t < START or t > b["exit"]:
            continue
        rows.append({"t": t, "idx": int(m.group(2)), "mask": m.group(3), "pdc": int(m.group(4)),
                     "eng": int(m.group(5)), "ref2": m.group(11)})
    rows.sort(key=lambda r: r["t"])
    e1 = e0 = 0.0
    for a, c in zip(rows, rows[1:]):
        d = (c["t"] - a["t"]).total_seconds()
        if a["eng"] == 1:
            e1 += d
        else:
            e0 += d
    pct = 100.0 * e1 / (e1 + e0) if e1 + e0 else None
    trans = sum(1 for a, c in zip(rows, rows[1:]) if a["eng"] != c["eng"])
    up = sum(1 for a, c in zip(rows, rows[1:]) if a["eng"] == 0 and c["eng"] == 1)
    down = trans - up
    print(f"log: size={LOG.stat().st_size} ticks_total={total_ticks} ticks_window={len(rows)}")
    print(f"engaged=1 {pct:.1f}% ({e1:.1f}s), engaged=0 {100-pct:.1f}% ({e0:.1f}s), transitions={trans} (up={up}, down={down})")
    print(f"RESULT W={watts:.3f} engaged%={pct:.1f}" if watts else f"RESULT W=n/a engaged%={pct:.1f}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
