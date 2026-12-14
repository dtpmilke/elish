#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b11.py — (c) извлечение alpha_pll_config из kona *-kona.c."""
import re
import glob

for p in sorted(glob.glob(r'C:\elish-pc\work\dev\d3-pep\kona\*-kona.c')):
    t = open(p, encoding='utf-8', errors='replace').read()
    print(f"\n########## {p.split(chr(92))[-1]} ##########")
    for m in re.finditer(r'static const struct alpha_pll_config (\w+)\s*=\s*\{', t):
        j = t.find('};', m.end())
        print(t[m.start():j + 2])
