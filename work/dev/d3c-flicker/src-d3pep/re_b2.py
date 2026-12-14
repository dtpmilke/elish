#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""re_b2.py — (b) продолжение: ops-таблицы, xrefs на них, поиск косвенных вызовов."""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, rva2off, off2rva
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

mod = load()
data = mod['data']
base = mod['base']

LUCID = 0x100770
ZONDA = 0x1011d0
OPS_L = 0x19f960   # RVA ops-lucid
OPS_Z = 0x19f9f0   # RVA ops-zonda


def dump_qwords(rva, n, label):
    off = rva2off(mod['secs'], rva, 8 * n)
    print(f"\n=== {label} @ VA {base + rva:#x} (RVA {rva:#x}, file {off:#x}) ===")
    vals = []
    for i in range(n):
        v = struct.unpack_from('<Q', data, off + 8 * i)[0]
        vals.append(v)
        mark = ""
        if v == base + LUCID:
            mark = "  <= FUN_140100770 (Lucid writer)"
        elif v == base + ZONDA:
            mark = "  <= FUN_1401011d0 (Zonda writer)"
        print(f"  +{i * 8:#06x}: {v:#018x}{mark}")
    return vals


ops_l = dump_qwords(OPS_L, 20, "ops-lucid")
ops_z = dump_qwords(OPS_Z, 20, "ops-zonda")

# кто хранит указатели на сами ops-таблицы (qword = VA таблицы)
print("\n=== поиск qword-указателей на ops-таблицы по всем raw-секциям ===")
for name, va in (("ops-lucid", base + OPS_L), ("ops-zonda", base + OPS_Z)):
    pat = struct.pack('<Q', va)
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        rva = off2rva(mod['secs'], i)
        print(f"  {name}: file {i:#x} rva {rva:#x} (sec?)")
        start = i + 1

# кто хранит указатели на функции writer (qword = VA функции)
print("\n=== поиск qword-указателей на функции writer ===")
for fname, fva in (("FUN_140100770", base + LUCID), ("FUN_1401011d0", base + ZONDA)):
    pat = struct.pack('<Q', fva)
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        rva = off2rva(mod['secs'], i)
        print(f"  {fname}: file {i:#x} rva {rva:#x}")
        start = i + 1

# расширенный поиск ldr [x,#0x60] ... blr (до 20 инструкций)
print("\n=== ldr [x,#0x60] -> blr (окно 20 инструкций), все exec-секции ===")
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
for s in mod['secs']:
    if s['name'] not in ('.text', 'INIT', 'PAGE'):
        continue
    code = data[s['ro']:s['ro'] + s['rs']]
    insns = list(md.disasm(code, base + s['va']))
    idx_map = {}
    for i, ins in enumerate(insns):
        if ins.mnemonic == 'ldr':
            op = ins.op_str
            if '#0x60]' in op:
                dst = op.split(',')[0].strip()
                idx_map[i] = (ins, dst)
    for i, (ins, dst) in idx_map.items():
        for nx in insns[i + 1:i + 21]:
            if nx.mnemonic == 'blr' and dst in nx.op_str.split(','):
                print(f"  {s['name']} ldr@{ins.address - base:#x}: {ins.mnemonic} {ins.op_str} -> blr@{nx.address - base:#x}: {nx.mnemonic} {nx.op_str}")
                break
            # регистр перезаписан?
            if nx.operands and nx.operands[0].type == 1 and nx.operands[0].reg == ins.operands[0].reg and nx.mnemonic != 'ldr':
                pass
