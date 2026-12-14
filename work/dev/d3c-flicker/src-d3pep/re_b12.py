#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
re_b12.py — (D3b) проверка: есть ли в qcpep проверка «PLL включён» (MODE/OPMODE/STATUS)
перед вызовом config-writer'а (ops[12]) и внутри самих writer'ов.

Читаем бинарь ТОЛЬКО на чтение (qcpep8250.v2a.unsigned.sys = тот же код, что и orig).
Области:
  1) функция-вызыватель вокруг RVA 0xfe468..0xfe4a0 (место blr ops[12]) — полное окно,
     поиск чтений MMIO-базы (hw[0]) с офсетами MODE/OPMODE/STATUS;
  2) FUN_140100770 (Lucid writer, RVA 0x100770) и FUN_1401011d0 (Zonda writer, RVA 0x1011d0)
     — полный дамп, классификация ldr (чтения) vs str (записи);
  3) карта регистров Lucid/Zonda для сопоставления офсетов (kona clk_alpha_pll_regs).
"""
import sys
sys.path.insert(0, r"C:\elish-pc\work\dev\d3-pep")
from re_tools import load, rva2off, fmt
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

BIN = r"C:\elish-pc\work\dev\d3-pep\qcpep8250.v2a.unsigned.sys"
mod = load(BIN)
base = mod['base']
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

# Карта регистров (kona clk-alpha-pll.c:65-148):
# LUCID:  MODE=+0x00, L=+0x04, ALPHA=+0x08(?), USER=+0x0c/0x10/0x14,
#         CONFIG=+0x18/0x1c/0x20, TEST=+0x24/0x28/0x2c, STATUS=+0x30, OPMODE=+0x38
# ZONDA:  MODE=+0x00, L=+0x04, ALPHA=+0x08, USER=+0x0c, CONFIG=+0x10/0x14/0x18,
#         TEST=+0x1c/0x20/0x24, OPMODE=+0x28, STATUS=+0x38
LUCID_MAP = {0x00: "MODE", 0x04: "L_VAL", 0x08: "CAL_L", 0x0c: "USER_CTL",
             0x10: "USER_CTL_U", 0x14: "USER_CTL_U1", 0x18: "CONFIG_CTL",
             0x1c: "CONFIG_CTL_U", 0x20: "CONFIG_CTL_U1", 0x24: "TEST_CTL",
             0x28: "TEST_CTL_U", 0x2c: "TEST_CTL_U1", 0x30: "STATUS", 0x38: "OPMODE"}
ZONDA_MAP = {0x00: "MODE", 0x04: "L_VAL", 0x08: "ALPHA", 0x0c: "USER_CTL",
             0x10: "CONFIG_CTL", 0x14: "CONFIG_CTL_U", 0x18: "CONFIG_CTL_U1",
             0x1c: "TEST_CTL", 0x20: "TEST_CTL_U", 0x24: "TEST_CTL_U1",
             0x28: "OPMODE", 0x38: "STATUS"}
STATUS_OFFSETS = {0x00, 0x30, 0x38, 0x28}  # MODE/STATUS/OPMODE-кандидаты


def disasm_window(rva, size):
    off = rva2off(mod['secs'], rva, size)
    code = mod['data'][off:off + size]
    return list(md.disasm(code, base + rva))


def find_func_start(call_rva, max_back=0x1000):
    """Ищем пролог функции: stp x29,x30,[sp,#-imm]! или sub sp,sp,#imm — назад от call."""
    insns = disasm_window(call_rva - max_back, max_back)
    prologs = []
    for ins in insns:
        if ins.mnemonic == 'stp' and 'x29' in ins.op_str and 'x30' in ins.op_str and '[sp' in ins.op_str:
            prologs.append(ins.address - base)
        elif ins.mnemonic == 'sub' and ins.op_str.startswith('sp, sp'):
            prologs.append(ins.address - base)
    return prologs, insns


print("=" * 70)
print("1) Функция-вызыватель вокруг blr ops[12] (config-writer), RVA 0xfe468..0xfe4a0")
print("=" * 70)
prologs, win = find_func_start(0xfe468, 0x1000)
# берём ближайший пролог до call
before = [p for p in prologs if p <= 0xfe468]
fstart = max(before) if before else 0xfe468 - 0x100
print(f"кандидаты прологов (RVA): {[hex(p) for p in prologs]}")
print(f"начало функции (ближайший пролог до call): {fstart:#x}")

# дамп функции: от fstart до ~0x80 после call
fins = disasm_window(fstart, 0xfe4e0 - fstart)
print(f"\n--- дамп функции {fstart:#x}..{0xfe4e0:#x} ({len(fins)} инстр) ---")
mmio_reads = []
for ins in fins:
    print(fmt(ins))
    if ins.mnemonic in ('ldr', 'ldrb', 'ldrh', 'ldrsw'):
        mmio_reads.append(ins)

print("\n--- чтения памяти (ldr*) в функции-вызывателе ---")
for ins in mmio_reads:
    print(f"  {fmt(ins)}")

print("\n--- анализ: есть ли разыменование hw[0] (MMIO-база) с офсетами MODE/OPMODE/STATUS ---")
# паттерн: ldr xN, [x19] (или другая база) ; ldr wM, [xN, #off]
found_status_check = False
for i, ins in enumerate(fins):
    if ins.mnemonic != 'ldr':
        continue
    # ldr xN, [xM] без офсета или [xM,#0] -> загрузка MMIO-базы из hw[0]
    import re as _re
    m = _re.match(r'(\w+), \[(\w+)(?:, #0)?\]$', ins.op_str)
    if not m:
        continue
    dst, src = m.group(1), m.group(2)
    # ищем следующие 8 инстр: ldr wK, [dst, #off]
    for nx in fins[i + 1:i + 9]:
        m2 = _re.match(r'(\w+), \[(\w+), #(0x[0-9a-f]+|\d+)\]$', nx.op_str)
        if m2 and m2.group(2) == dst:
            offv = int(m2.group(3), 0)
            tag = ""
            if offv in STATUS_OFFSETS:
                tag = "  <-- MODE/OPMODE/STATUS!"
                found_status_check = True
            print(f"  база {dst} из [{src}] -> {fmt(nx)}  off={offv:#x}{tag}")
        if nx.mnemonic in ('blr', 'ret', 'b'):
            break

print(f"\nИТОГ п.1: проверка MODE/OPMODE/STATUS перед writer'ом "
      f"{'НАЙДЕНА' if found_status_check else 'НЕ НАЙДЕНА'}")

print()
print("=" * 70)
print("2) FUN_140100770 (Lucid writer) — полный дамп")
print("=" * 70)
lucid = disasm_window(0x100770, 0x120)
for ins in lucid:
    print(fmt(ins))
print("\nчтения/записи Lucid writer:")
for ins in lucid:
    if ins.mnemonic.startswith('ldr'):
        print(f"  READ  {fmt(ins)}")
    elif ins.mnemonic.startswith('str'):
        print(f"  WRITE {fmt(ins)}")

print()
print("=" * 70)
print("3) FUN_1401011d0 (Zonda writer) — полный дамп")
print("=" * 70)
zonda = disasm_window(0x1011d0, 0x120)
for ins in zonda:
    print(fmt(ins))
print("\nчтения/записи Zonda writer:")
for ins in zonda:
    if ins.mnemonic.startswith('ldr'):
        print(f"  READ  {fmt(ins)}")
    elif ins.mnemonic.startswith('str'):
        print(f"  WRITE {fmt(ins)}")

print()
print("=" * 70)
print("4) Все blr на ops[0x60] в образе (кто ещё вызывает writer)")
print("=" * 70)
# повторяем поиск find_ldr_off_blr с offset 0x60
from re_tools import find_ldr_off_blr
hits = find_ldr_off_blr(mod, 0x60)
for h in hits:
    print(f"  ldr@{h[0]:#x} -> blr@{h[1]:#x}: {h[2]}")
print(f"всего blr-паттернов ops[0x60]: {len(hits)}")

print()
print("=" * 70)
print("5) Проверка чтений STATUS-регистров в обоих writer'ах (по картам)")
print("=" * 70)
for name, insns, mp in (("Lucid", lucid, LUCID_MAP), ("Zonda", zonda, ZONDA_MAP)):
    for ins in insns:
        if ins.mnemonic.startswith('ldr'):
            m = _re.search(r'#(0x[0-9a-f]+)\]', ins.op_str)
            if m:
                offv = int(m.group(1), 0)
                tag = mp.get(offv, "?")
                print(f"  {name}: {fmt(ins)}  -> {tag}")
print("готово.")
