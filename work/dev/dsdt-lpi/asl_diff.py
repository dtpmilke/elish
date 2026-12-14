#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diff iasl -d output while ignoring the leading table header comment."""
import difflib
import sys


def body(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    start = 0
    if lines and lines[0].startswith("/*"):
        for i, line in enumerate(lines):
            if line.strip() == "*/":
                start = i + 1
                break
    return lines[start:]


def main():
    base, other, out = sys.argv[1:4]
    a, b = body(base), body(other)
    diff = list(difflib.unified_diff(
        a, b, fromfile=base, tofile=other, n=2, lineterm=""))
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(diff) + ("\n" if diff else ""))
    plus = sum(1 for x in diff if x.startswith("+") and not x.startswith("+++"))
    minus = sum(1 for x in diff if x.startswith("-") and not x.startswith("---"))
    print("%s: -%d +%d lines, diff lines=%d" % (other, minus, plus, len(diff)))
    for line in diff[:40]:
        print(line)


if __name__ == "__main__":
    main()
