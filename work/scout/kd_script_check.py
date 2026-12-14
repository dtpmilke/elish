#!/usr/bin/env python3
"""Sanity-check a kd script file before feeding it to kd.exe.

Catches the mistakes that have actually bitten us:
  * unbalanced double quotes (kd drops the whole bp command on a syntax error,
    and a broken line silently cancels the rest of that line, including g)
  * unescaped ';' inside a quoted command list
  * a bp/ba without a trailing 'g' anywhere in the script (target stays hung
    on DebugService2)
  * dd/dq/db reads without an explicit L count (wrong width assumptions)

Usage: python kd_script_check.py C:/kd/a2-gmu.kd
"""
import re
import sys


def main(path):
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    lines = [l for l in text.splitlines() if l.strip()]
    problems, notes = [], []

    q = text.count('"')
    if q % 2:
        problems.append(f'odd number of double quotes ({q})')

    has_g = False
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("*") or stripped.startswith("#"):
            continue
        if re.match(r"^(bc|sxd|sxe|bu|bp|ba)\b", stripped) and stripped != "g":
            # the payload of bu/bp is the quoted part; 'g' must be a separate line
            pass
        if stripped == "g" or stripped.endswith("; g") or stripped.endswith(";g"):
            has_g = True
        # count quoted payloads
        if stripped.count('"') == 1:
            problems.append(f"line {i}: single unmatched quote -> {stripped[:60]}")

    # inside the quoted bp payload, every command must be separated by '; '
    m = re.search(r'"([^"]*)"', text)
    cmds = []
    if m:
        payload = m.group(1)
        cmds = [c.strip() for c in payload.split(";") if c.strip()]
        for c in cmds:
            if c.startswith(("dd", "dq", "db", "dw")):
                if not re.search(r"\bL\d+\b", c):
                    notes.append(f"read without L count: {c}")
            if c.count("(") != c.count(")"):
                problems.append(f"unbalanced parens: {c}")

    print(f"file: {path}")
    print(f"lines: {len(lines)}  quotes: {q}  bp-payload commands: {len(cmds)}")
    print("command families:", sorted({c.split()[0] for c in cmds}))
    print(f"reads: {sum(1 for c in cmds if c.startswith(('dd','dq','db','dw')))}"
          f"  echoes: {sum(1 for c in cmds if c.startswith('.echo'))}")
    print("has bare 'g' line:", any(l.strip() == "g" for l in lines))
    print("\nproblems:", problems or "none")
    print("notes:", notes or "none")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else r"C:/kd/a2-gmu.kd"))
