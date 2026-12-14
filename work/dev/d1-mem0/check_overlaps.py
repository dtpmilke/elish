#!/usr/bin/env python3
"""check_overlaps.py — проверка таблицы MemoryMapLib.c на пересечения диапазонов.

Запуск: python3 check_overlaps.py [MemoryMapLib.c]
Если файл не указан — берётся MemoryMapLib.c в том же каталоге.

Проверяет:
  1. Нет пересечений между DDR-записями (AddMem).
  2. DXE Heap / UEFI FD / UEFI Stack / Display Reserved не задеты (адреса и размеры).
  3. 0xB0400000 не используется самим UEFI (нет других записей на этот адрес).
  4. GPU PRR покрывает весь res_xbl_uefi_log 0x80880000/0x14000.
  5. XBL AOP покрывает весь xbl_aop_region 0x80600000/0x260000.
  6. Disp RDump покрывает весь disp_rdump_region 0xB0400000/0x1000000.

Выход: 0 = OK, 1 = найдены проблемы.
"""
import re
import sys
import os

# --- Ожидаемые константы (из live.dts / ddr-map.report.md) ---
XBL_AOP   = (0x80600000, 0x260000)
DISP_RDUMP = (0xB0400000, 0x1000000)
UEFI_LOG  = (0x80880000, 0x14000)

# Критические регионы UEFI, которые НЕ должны измениться
PROTECTED = {
    "DXE Heap":         (0x92F00000, 0x09100000),
    "Display Reserved": (0x9C000000, 0x02400000),
    "UEFI FD":          (0x9FC00000, 0x00300000),
    "UEFI Stack":       (0x9FF90000, 0x00040000),
}

def parse_map(path):
    """Извлечь записи из gMemoryDescriptor[]."""
    with open(path, "r") as f:
        text = f.read()

    # Паттерн: {"Name", 0xADDR, 0xLEN, ...}
    pat = re.compile(
        r'\{\s*"([^"]+)"\s*,\s*(0x[0-9A-Fa-f]+)\s*,\s*(0x[0-9A-Fa-f]+)\s*,'
        r'\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\}'
    )
    entries = []
    for m in pat.finditer(text):
        name = m.group(1)
        addr = int(m.group(2), 16)
        length = int(m.group(3), 16)
        hob = m.group(4)
        restype = m.group(5)
        entries.append({
            "name": name,
            "addr": addr,
            "len": length,
            "end": addr + length,
            "hob": hob,
            "restype": restype,
        })
    return entries

def check(entries):
    errors = []
    warnings = []

    # 1. Пересечения (только AddMem / DDR-записи)
    ddr = [e for e in entries if e["hob"] == "AddMem"]
    ddr_sorted = sorted(ddr, key=lambda e: e["addr"])
    for i in range(len(ddr_sorted) - 1):
        a, b = ddr_sorted[i], ddr_sorted[i + 1]
        if a["end"] > b["addr"]:
            errors.append(
                f"ПЕРЕСЕЧЕНИЕ: '{a['name']}' 0x{a['addr']:08X}-0x{a['end']:08X} "
                f"× '{b['name']}' 0x{b['addr']:08X}-0x{b['end']:08X}"
            )

    # 2. Защищённые регионы не изменились
    for name, (addr, length) in PROTECTED.items():
        found = [e for e in ddr if e["name"] == name]
        if not found:
            errors.append(f"ЗАЩИЩЁННЫЙ '{name}' НЕ НАЙДЕН в таблице!")
        else:
            e = found[0]
            if e["addr"] != addr or e["len"] != length:
                errors.append(
                    f"ЗАЩИЩЁННЫЙ '{name}' ИЗМЕНЁН: "
                    f"ожидалось 0x{addr:08X}/0x{length:X}, "
                    f"фактически 0x{e['addr']:08X}/0x{e['len']:X}"
                )

    # 3. 0xB0400000 не используется другими записями
    disp_base = DISP_RDUMP[0]
    disp_end = disp_base + DISP_RDUMP[1]
    for e in entries:
        if e["name"] == "Disp RDump":
            continue
        if e["addr"] < disp_end and e["end"] > disp_base:
            errors.append(
                f"КОНФЛИКТ с Disp RDump: '{e['name']}' "
                f"0x{e['addr']:08X}-0x{e['end']:08X} пересекается с "
                f"0x{disp_base:08X}-0x{disp_end:08X}"
            )

    # 4. GPU PRR покрывает res_xbl_uefi_log
    log_base, log_len = UEFI_LOG
    log_end = log_base + log_len
    prr = [e for e in ddr if e["name"] == "GPU PRR"]
    if not prr:
        errors.append("'GPU PRR' НЕ НАЙДЕН!")
    else:
        p = prr[0]
        if p["addr"] > log_base or p["end"] < log_end:
            errors.append(
                f"GPU PRR 0x{p['addr']:08X}-0x{p['end']:08X} "
                f"НЕ покрывает res_xbl_uefi_log 0x{log_base:08X}-0x{log_end:08X}"
            )

    # 5. XBL AOP покрывает xbl_aop_region
    aop_base, aop_len = XBL_AOP
    aop_end = aop_base + aop_len
    xbl = [e for e in ddr if e["name"] == "XBL AOP"]
    if not xbl:
        errors.append("'XBL AOP' НЕ НАЙДЕН!")
    else:
        x = xbl[0]
        if x["addr"] != aop_base or x["len"] != aop_len:
            errors.append(
                f"XBL AOP: ожидалось 0x{aop_base:08X}/0x{aop_len:X}, "
                f"фактически 0x{x['addr']:08X}/0x{x['len']:X}"
            )

    # 6. Disp RDump покрывает disp_rdump_region
    dr = [e for e in ddr if e["name"] == "Disp RDump"]
    if not dr:
        errors.append("'Disp RDump' НЕ НАЙДЕН!")
    else:
        d = dr[0]
        if d["addr"] != disp_base or d["len"] != DISP_RDUMP[1]:
            errors.append(
                f"Disp RDump: ожидалось 0x{disp_base:08X}/0x{DISP_RDUMP[1]:X}, "
                f"фактически 0x{d['addr']:08X}/0x{d['len']:X}"
            )

    # 7. Сортировка по адресу в DDR-секции
    addrs = [e["addr"] for e in ddr_sorted]
    if addrs != sorted(addrs):
        warnings.append("DDR-записи НЕ отсортированы по адресу (в файле порядок другой)")

    return errors, warnings, ddr_sorted

def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "MemoryMapLib.c")

    if not os.path.exists(path):
        print(f"ОШИБКА: файл не найден: {path}")
        return 1

    print(f"Файл: {path}")
    entries = parse_map(path)
    print(f"Всего записей: {len(entries)} (AddMem: {sum(1 for e in entries if e['hob']=='AddMem')})")

    errors, warnings, ddr_sorted = check(entries)

    print("\n--- DDR-записи (AddMem) по адресу ---")
    for e in ddr_sorted:
        print(f"  0x{e['addr']:08X} - 0x{e['end']:08X}  {e['len']:>10}  {e['name']}")

    if warnings:
        print("\n--- ПРЕДУПРЕЖДЕНИЯ ---")
        for w in warnings:
            print(f"  ! {w}")

    if errors:
        print(f"\n--- ОШИБКИ ({len(errors)}) ---")
        for e in errors:
            print(f"  X {e}")
        return 1
    else:
        print("\n=== OK: пересечений нет, защищённые регионы целы, покрытие верно ===")
        return 0

if __name__ == "__main__":
    sys.exit(main())
