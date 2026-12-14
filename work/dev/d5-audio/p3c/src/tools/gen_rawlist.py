#!/usr/bin/env python3
"""gen_rawlist.py — собирает список регистров «сырого дампа» CS35L41 (DspRawDump).

Источники:
  1. K81 cs35l41_readable_reg() (cs35l41-tables.c) + #define из cs35l41.h — все читаемые регистры
     КРОМЕ памяти DSP (XM/YM/PM, packed/unpacked): 0x0..0x1FFFF (рег. карта, IRQ, mailbox,
     таймеры, DIE_STS) и DSP-контролы 0x25C0000..0x27FFFFF, 0x2B80000..0x2BC7FFF;
  2. все адреса из android-regs/list.txt (83 регистра маршрута + 46 слов прошивки);
  3. окна XM-контролов прошивки Protection (CSPL / BDLOG / EVLOG / HALO).

Выход:
  raw-list.txt  строки "0xADDR NAME", по возрастанию адреса (это же addrs.txt для rd.sh на Android)
  rawlist.h     массив ElwRawRegs[] для elishwav (dsp.h)

Запуск (python3 -I, из любого каталога):
  python3 -I gen_rawlist.py <каталог xiaomi-k81> <android-regs/list.txt> <raw-list.txt> <rawlist.h>
"""
import re, sys

def main(k81, listtxt, out_txt, out_h):
    h = open(k81 + '/cs35l41.h').read()
    defs = {m.group(1): int(m.group(2), 16)
            for m in re.finditer(r'#define\s+(CS35L41_\w+)\s+(0x[0-9A-Fa-f]+)\b', h)}
    t = open(k81 + '/cs35l41-tables.c').read()
    a = t.index('bool cs35l41_readable_reg')
    body = t[a:t.index('bool ', a + 10)]
    regs = {}

    def keep(x):
        return x < 0x20000 or 0x25C0000 <= x < 0x2800000 or 0x2B80000 <= x <= 0x2BC7FFF

    for m in re.finditer(r'case\s+(\w+)(?:\s*\.\.\.\s*(\w+))?\s*:', body):
        n1, n2 = m.group(1), m.group(2)
        if n1 not in defs or (n2 and n2 not in defs):
            sys.exit('нет #define: %s %s' % (n1, n2))
        lo, hi = defs[n1], defs[n2] if n2 else defs[n1]
        for x in range(lo, hi + 1, 4):
            if keep(x):
                regs.setdefault(x, n1 if x == lo else '%s+0x%x' % (n1, x - lo))

    for line in open(listtxt):
        p = line.split()
        if len(p) >= 4:                      # "Rou 0 0x4c00 NAME" / "FwR 0 0x2800780 NAME"
            regs[int(p[2], 16)] = ' '.join(p[3:])
    for lo, hi in ((0x2800250, 0x28003A0), (0x28005C0, 0x2800600), (0x2800780, 0x28007C0)):
        for x in range(lo, hi, 4):
            regs.setdefault(x, 'XM_CTL+0x%x' % (x - 0x2800000))

    rs = sorted(regs.items())
    with open(out_txt, 'w') as f:
        for x, n in rs:
            f.write('0x%x %s\n' % (x, n.replace(' ', '_')))
    with open(out_h, 'w') as f:
        f.write('/* СГЕНЕРИРОВАНО tools/gen_rawlist.py — не править руками. %d регистров CS35L41 (без памяти DSP). */\n' % len(rs))
        f.write('static const ULONG ElwRawRegs[] = {\n')
        for i in range(0, len(rs), 6):
            f.write('    ' + ' '.join('0x%08Xu,' % x for x, _ in rs[i:i + 6]) + '\n')
        f.write('};\n#define ELW_RAW_N  RTL_NUMBER_OF(ElwRawRegs)\n')
    print('%d регистров' % len(rs))

if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
