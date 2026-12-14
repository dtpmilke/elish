#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
re_tools.py — инструменты RE для блока D3 (только чтение бинаря).

Позиционирование: VA = ImageBase + RVA (ImageBase = 0x140000000, проверяется по PE).
Функции: загрузка PE, RVA<->file-off, дизассемблирование (capstone), поиск
прямых BL-вызовов, поиск ADRP/ADD/LDR-литералов на адрес, паттернов ldr+blr.
"""
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

BIN = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.orig.sys"


def load(path=BIN):
    data = open(path, 'rb').read()
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    ns = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    so = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    assert struct.unpack_from('<H', data, opt)[0] == 0x20B
    imagebase = struct.unpack_from('<Q', data, opt + 24)[0]
    secs = []
    for k in range(ns):
        o = opt + so + 40 * k
        name = data[o:o + 8].rstrip(b'\x00').decode()
        vs, va, rs, ro = struct.unpack_from('<4I', data, o + 8)
        secs.append({'name': name, 'va': va, 'vs': vs, 'ro': ro, 'rs': rs})
    return {'data': data, 'base': imagebase, 'secs': secs}


def rva2off(secs, rva, n=4):
    for s in secs:
        if s['va'] <= rva and (rva - s['va']) + n <= s['rs']:
            return s['ro'] + (rva - s['va'])
    return None


def off2rva(secs, off):
    for s in secs:
        if s['ro'] <= off < s['ro'] + s['rs']:
            return s['va'] + (off - s['ro'])
    return None


def disasm(mod, rva, size, md=None):
    if md is None:
        md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
        md.detail = False
        md.skipdata = True
    off = rva2off(mod['secs'], rva, size)
    if off is None:
        return []
    code = mod['data'][off:off + size]
    return list(md.disasm(code, mod['base'] + rva))


def fmt(ins):
    return f"{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}"


def find_bl_to(mod, target_rva, section='.text'):
    """Прямые BL на target (VA). Возвращает RVA вызывающих инструкций."""
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    md.skipdata = True
    out = []
    for s in mod['secs']:
        if s['name'] != section:
            continue
        code = mod['data'][s['ro']:s['ro'] + s['rs']]
        for ins in md.disasm(code, mod['base'] + s['va']):
            if ins.mnemonic == 'bl':
                try:
                    dest = int(ins.op_str, 16)
                except ValueError:
                    continue
                if dest == mod['base'] + target_rva:
                    out.append(ins.address - mod['base'])
    return out


def find_b_to(mod, target_rva, section='.text'):
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    out = []
    for s in mod['secs']:
        if s['name'] != section:
            continue
        code = mod['data'][s['ro']:s['ro'] + s['rs']]
        for ins in md.disasm(code, mod['base'] + s['va']):
            if ins.mnemonic in ('b', 'b.eq', 'b.ne', 'cbz', 'cbnz', 'tbz', 'tbnz'):
                try:
                    dest = int(ins.op_str.split(',')[-1].strip(), 16)
                except ValueError:
                    continue
                if dest == mod['base'] + target_rva:
                    out.append((ins.address - mod['base'], ins.mnemonic, ins.op_str))
    return out


def find_literal_refs(mod, target_va, section='.text'):
    """
    Поиск обращений к 64-битной константе target_va:
    - LDR (literal) xN, [pc, #imm] -> 8-байтовая константа
    - ADRP xN, page + ADD xN, xN, #off / LDR xN, [xN, #off]
    Возвращает [(rva, форма, строка)].
    """
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    md.skipdata = True
    hits = []
    page = target_va & ~0xFFF
    for s in mod['secs']:
        if s['name'] != section:
            continue
        code = mod['data'][s['ro']:s['ro'] + s['rs']]
        insns = list(md.disasm(code, mod['base'] + s['va']))
        for ins in insns:
            if ins.mnemonic == 'ldr' and '[' in ins.op_str and 'pc' in ins.op_str:
                # ldr xN, literal
                try:
                    dest = int(ins.op_str.split('#')[-1].rstrip(']').strip(), 16)
                except ValueError:
                    continue
                loff = rva2off(mod['secs'], dest - mod['base'], 8)
                if loff is not None:
                    val = struct.unpack_from('<Q', mod['data'], loff)[0]
                    if val == target_va:
                        hits.append((ins.address - mod['base'], 'ldr-literal',
                                     f"{ins.mnemonic} {ins.op_str} -> [{val:#x}]"))
            if ins.mnemonic == 'adrp':
                try:
                    dest = int(ins.op_str.split(',')[-1].strip(), 16)
                except ValueError:
                    continue
                if dest != page:
                    continue
                # смотрим ближайшие 6 инструкций
                idx = insns.index(ins)
                reg = ins.op_str.split(',')[0].strip()
                for nx in insns[idx + 1:idx + 7]:
                    if nx.mnemonic in ('add', 'ldr', 'str') and reg in nx.op_str:
                        # вычислить смещение
                        if nx.mnemonic == 'add':
                            try:
                                offv = int(nx.op_str.split('#')[-1].strip(), 16)
                            except ValueError:
                                offv = None
                            if offv is not None and (page + offv) == target_va:
                                hits.append((ins.address - mod['base'], 'adrp+add',
                                             f"{ins.mnemonic} {ins.op_str} ; {nx.mnemonic} {nx.op_str}"))
                        else:
                            try:
                                offv = int(nx.op_str.split('#')[-1].rstrip(']').strip(), 16)
                            except ValueError:
                                offv = None
                            if offv is not None and (page + offv) == target_va:
                                hits.append((ins.address - mod['base'], 'adrp+ldr/str',
                                             f"{ins.mnemonic} {ins.op_str} ; {nx.mnemonic} {nx.op_str}"))
    return hits


def find_ldr_off_blr(mod, offset=0x60, section='.text'):
    """Паттерн: ldr xN, [xM, #off] ; ... ; blr xN (косвенный вызов через ops)."""
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    md.skipdata = True
    hits = []
    for s in mod['secs']:
        if s['name'] != section:
            continue
        code = mod['data'][s['ro']:s['ro'] + s['rs']]
        insns = list(md.disasm(code, mod['base'] + s['va']))
        for i, ins in enumerate(insns):
            if ins.mnemonic != 'ldr':
                continue
            op = ins.op_str
            if f'#0x{offset:x}]' not in op and f'#{offset}]' not in op:
                continue
            dst = op.split(',')[0].strip()
            for nx in insns[i + 1:i + 6]:
                if nx.mnemonic == 'blr' and dst in nx.op_str:
                    hits.append((ins.address - mod['base'], nx.address - mod['base'],
                                 f"{ins.mnemonic} {ins.op_str} -> {nx.mnemonic} {nx.op_str}"))
                    break
                if nx.mnemonic == 'ldr' and nx.op_str.split(',')[0].strip() == dst:
                    break  # перезаписан
    return hits
