#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dis_b2qos.py — d3c-flicker: дизассемблирование QoS-функции (RVA 0x1315b8)
и контекста B2 (RVA 0x12f0b0): что пропускается.
"""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep")
import re_tools as rt

SRC = r"C:\elish-pc\work\dev\d3c-flicker\src-d3pep\qcpep8250.src1216.sys"

def show(m, rva, size, label):
    print(f"\n===== {label}: RVA {rva:#x} .. +{size:#x} =====")
    for ins in rt.disasm(m, rva, size):
        print("  " + rt.fmt(ins))

def find_func_start(m, rva_hint, back=0x200):
    """Ищет начало функции (stp x29,x30 / pacibsp) назад от rva_hint."""
    start = max(0x1000, rva_hint - back)
    insns = rt.disasm(m, start, back + 16)
    cands = []
    for ins in insns:
        if ins.address - m['base'] >= rva_hint:
            break
        if ins.mnemonic == 'stp' and ('x29' in ins.op_str and 'x30' in ins.op_str) or ins.mnemonic == 'pacibsp':
            cands.append(ins.address - m['base'])
    return cands

def main():
    m = rt.load(SRC)
    # QoS-функция: начало — 0x1315b8 (там стп в оригинале = prologue)
    show(m, 0x1315B8, 0x200, "QoS function from 0x1315b8 (orig prologue)")
    # B2: контекст функции вокруг 0x12f0b0
    show(m, 0x12F040, 0x180, "B2 context 0x12f040..0x12f1c0")

if __name__ == '__main__':
    main()
