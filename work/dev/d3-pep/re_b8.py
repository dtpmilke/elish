#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b8.py — (b) обратный срез по всем blr: кто определяет регистр вызова."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
import re

mod = load()
base = mod['base']
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

hits_out = []
for s in mod['secs']:
    if s['name'] not in ('.text', 'INIT', 'PAGE'):
        continue
    code = mod['data'][s['ro']:s['ro'] + s['rs']]
    insns = list(md.disasm(code, base + s['va']))
    # индекс по адресу
    for i, ins in enumerate(insns):
        if ins.mnemonic != 'blr':
            continue
        reg = ins.op_str.strip()
        # назад: ищем определение reg
        defs = []
        cur = reg
        for j in range(i - 1, max(i - 30, -1), -1):
            p = insns[j]
            if p.mnemonic == 'ldr' and p.op_str.split(',')[0].strip() == cur:
                defs.append((j, p, cur))
                break
            if p.mnemonic in ('mov', 'add', 'orr', 'adrp', 'adr') and p.op_str.split(',')[0].strip() == cur:
                # mov xN, xM -> продолжаем за xM
                defs.append((j, p, cur))
                m = re.match(r'x\d+', p.op_str.split(',')[-1].strip())
                if p.mnemonic == 'mov' and m:
                    cur = m.group(0)
                    continue
                break
            if p.mnemonic in ('ldp',) and cur in p.op_str.split(',')[0:2]:
                defs.append((j, p, cur))
                break
        if not defs:
            continue
        j, p, _ = defs[0]
        op = p.op_str
        # интересны не-стековые загрузки
        if '[sp' in op:
            continue
        # фильтр: ldr из структуры по малому офсету (vtable) или mov-цепочка
        interesting = False
        if p.mnemonic == 'ldr':
            m = re.search(r'\[(\w+)(?:,\s*(#0x[0-9a-f]+|#\d+))?\]', op)
            if m and m.group(2) and m.group(2) not in ('#0', '#0x0'):
                off = int(m.group(2).lstrip('#'), 0)
                if off in (0x58, 0x60, 0x68, 0x40, 0x48, 0x70, 0x78, 0x80):
                    interesting = True
            if re.search(r'\[\w+,\s*\w+', op):  # register offset
                interesting = True
        elif p.mnemonic in ('mov', 'add'):
            interesting = True
        if interesting:
            ctx = "; ".join(f"{insns[k].mnemonic} {insns[k].op_str}" for k in range(max(j - 2, 0), i + 1))
            hits_out.append((ins.address - base, reg, p.mnemonic, op, ctx))

print(f"интересных blr-срезов: {len(hits_out)}")
for a, reg, mn, op, ctx in hits_out:
    print(f"\n--- blr @{a:#x} ({reg}) def: {mn} {op}")
    print(f"    {ctx}")
