#!/usr/bin/env python3
"""D6 (gpu-v2l+): три кумулятивные сборки поверх qcdxkm8250.v2m-cm3reset.unsigned.sys.

s1 = v2m + GMU a650 в слот family 0x71 (RVA 0x171790) + длина 0x2893 dword @0x2bbc24.
     В v2m УЖЕ применено (v2l) — сборка идемпотентна, байты не меняются.
s2 = s1 + chipid 0x06050200 (RVA 0x2bc938/0x2bc940).
     В v2m УЖЕ применено (v2l) — сборка идемпотентна, байты не меняются.
s3 = s2 + SQE a650 вместо встроенного A660 в слоте RVA 0x19e580.
     Раскладка слота (разобрана по v2m, все числа сошлись точно):
       0x000: обёртка (ver 0x016dc079, len 0x26de dword = всего слота 39800 Б)     8 Б
       0x008: образ A (ver 0x016dc057, len 0x1e84 dword) + ucode + хвост-таблица   0x7C18 Б
       0x7C20: образ B (ver 0x016ac049, len 0x756 dword) + ucode + хвост-таблица    0x1F58 Б
     Формат сегмента: [ver][hi=0x0100|len_dword][ucode][хвост-таблица 512 Б];
     len_dword = (ver,hi+ucode) без хвоста. a650_sqe.fw = [0x00000000][сегмент][хвост 512 Б],
     Linux грузит его с offset 4 (adreno_a6xx.c:996: memcpy(&fw->data[4], size-4),
     версия = data[1] = 0x016dd093, adreno.c:3997).
     Замена (s3): образ A <- a650_sqe.fw[4:] (31628 Б = свой сегмент + свой хвост 512 Б),
     зазор до образа B (140 Б) нулями. Обёртка, len 0x26de, образ B и код НЕ меняются —
     правка только данных, длина копии та же. Критерий задачи «a650_sqe.fw длиннее слота»:
     31632 < 39800 — влезает.

Usage: python3 build_s3.py  (в каталоге с qcdxkm8250.v2m-cm3reset.unsigned.sys, a650_gmu.bin, a650_sqe.fw)
"""
import hashlib, struct, sys

V2M = 'qcdxkm8250.v2m-cm3reset.unsigned.sys'
GMU = 'a650_gmu.bin'
SQE = 'a650_sqe.fw'

# --- константы (все адреса — RVA qcdxkm8250.sys, проверены дизассемблером, см. REPORT) ---
GMU_SLOT_RVA, GMU_SLOT_DW = 0x171790, 0x32ed        # слот образа GMU family 0x71 (52148 байт)
GMU_LEN_RVA, GMU_LEN_OLD, GMU_LEN_NEW = 0x2bbc24, 0x52865db7, 0x52851277  # mov w23,#0x32ed -> #0x2893
CHIP_LO_RVA, CHIP_LO_OLD, CHIP_LO_NEW = 0x2bc938, 0x2a0b1109, 0x5280400c  # orr -> mov w12,#0x200
CHIP_HI_RVA, CHIP_HI_OLD, CHIP_HI_NEW = 0x2bc940, 0x53185d2c, 0x72a0c0ac  # lsl -> movk w12,#0x605,lsl#16
SQE_SLOT_RVA = 0x19e580                            # слот SQE family 0x71 (указатель ctx+0x11b8)
SQE_SLOT_DW = 0x26de                               # длина слота в dword (константа 0x2b57e4)
SQE_LEN_RVA, SQE_LEN_OLD = 0x2b57e4, 0x5284dbc9     # movz w9,#0x26de
SQE_WRAP_VER = 0x016dc079                          # версия обёртки слота (сохраняем)
V2M_SHA256 = '946130a83d3a68d42b53a030ad84baa78d1f94b58c766775021c5017c3153b5f'


def pe_sections(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    n = struct.unpack_from('<H', d, pe + 6)[0]
    opt = struct.unpack_from('<H', d, pe + 20)[0]
    return pe, [struct.unpack_from('<8sIIII', d, pe + 24 + opt + 40 * i) for i in range(n)]


def pe_checksum(d, pe):
    co = pe + 24 + 64
    s = 0
    for i in range(0, len(d) - len(d) % 4, 4):
        if i == co:
            continue
        s = (s & 0xffffffff) + struct.unpack_from('<I', d, i)[0] + (s >> 32)
    if len(d) % 4:
        s += int.from_bytes(d[-(len(d) % 4):] + b'\0' * (4 - len(d) % 4), 'little')
    s = (s & 0xffff) + (s >> 16)
    s = (s + (s >> 16)) & 0xffff
    return s + len(d)


class Bin:
    def __init__(self, path):
        self.d = bytearray(open(path, 'rb').read())
        self.pe, self.secs = pe_sections(self.d)

    def off(self, rva):
        for _, vs, va, rs, ra in self.secs:
            if va <= rva < va + min(vs, rs):
                return ra + rva - va
        sys.exit('RVA %#x вне файла' % rva)

    def dw(self, rva):
        return struct.unpack_from('<I', self.d, self.off(rva))[0]

    def get(self, rva, n):
        o = self.off(rva)
        return bytes(self.d[o:o + n])

    def put(self, rva, exp, new, why, changes):
        o = self.off(rva)
        cur = struct.unpack_from('<I', self.d, o)[0]
        if cur == new:
            print('  RVA %#x (файл %#x): %08x -> %08x  УЖЕ (без изменений)  %s' % (rva, o, cur, new, why))
            return
        if cur != exp:
            sys.exit('RVA %#x: ожидалось %08x (или новое %08x), в файле %08x' % (rva, exp, new, cur))
        struct.pack_into('<I', self.d, o, new)
        changes.append((rva, o, cur, new, why))
        print('  RVA %#x (файл %#x): %08x -> %08x  %s' % (rva, o, cur, new, why))

    def put_bytes(self, rva, old_expect, new, why, changes):
        o = self.off(rva)
        cur = bytes(self.d[o:o + len(new)])
        if cur == new:
            print('  RVA %#x (файл %#x, %d байт): УЖЕ (без изменений)  %s' % (rva, o, len(new), why))
            return
        if cur != old_expect:
            sys.exit('RVA %#x: содержимое не совпадает ни со старым, ни с новым' % rva)
        self.d[o:o + len(new)] = new
        changes.append((rva, o, cur[:16].hex(), new[:16].hex(), why))
        print('  RVA %#x (файл %#x, %d байт): содержимое заменено  %s' % (rva, o, len(new), why))

    def fix_checksum(self, changes):
        co = self.pe + 24 + 64
        old = struct.unpack_from('<I', self.d, co)[0]
        new = pe_checksum(self.d, self.pe)
        struct.pack_into('<I', self.d, co, new)
        if old != new:
            changes.append(('PE CheckSum', co, old, new, 'пересчёт checksum'))
            print('  PE CheckSum (файл %#x): %08x -> %08x' % (co, old, new))
        else:
            print('  PE CheckSum (файл %#x): %08x (без изменений)' % (co, old))

    def save(self, path):
        open(path, 'wb').write(self.d)
        h1 = hashlib.sha1(self.d).hexdigest()
        h2 = hashlib.sha256(self.d).hexdigest()
        print('  записан %s  (%d байт)' % (path, len(self.d)))
        print('    sha1   %s' % h1)
        print('    sha256 %s' % h2)
        return h1, h2


def main():
    gmu = open(GMU, 'rb').read()
    sqe = open(SQE, 'rb').read()
    print('a650_gmu.bin: %d байт, sha1 %s' % (len(gmu), hashlib.sha1(gmu).hexdigest()))
    print('a650_sqe.fw : %d байт (%#x), sha1 %s' % (len(sqe), len(sqe), hashlib.sha1(sqe).hexdigest()))
    print('  dword[0..3]:', ' '.join('%08x' % struct.unpack_from('<I', sqe, 4 * i)[0] for i in range(4)))
    img = sqe[4:]                      # offset 4: как Linux (adreno_a6xx.c:996)
    assert len(img) % 4 == 0
    img_dw = len(img) // 4             # 7907 = 0x1ee3
    new_len_dw = 2 + img_dw            # гипотетический len обёртки (не используется — раскладка сохраняется)
    print('образ a650 (file[4:]): %d байт = %d dword (сегмент со своим хвостом 512 Б)' % (len(img), img_dw))
    if 4 + len(img) > SQE_SLOT_DW * 4:
        sys.exit('a650_sqe.fw не влезает в слот %d байт' % (SQE_SLOT_DW * 4))
    new_len_insn = 0x52800000 | (new_len_dw << 5) | 9     # movz w9, #new_len_dw (НЕ патчим — см. ниже)
    print('образ A: %d dword (без хвоста %d dword + хвост 512 Б); регион до образа B = 0x7C18 Б' % (img_dw, img_dw - 128))
    print('константа длины копии 0x26de @0x2b57e4 и обёртка слота НЕ меняются: образ B остаётся на месте')

    base = Bin(V2M)
    if hashlib.sha256(base.d).hexdigest() != V2M_SHA256:
        sys.exit('вход не тот: нужен unsigned v2m (sha256 %s)' % V2M_SHA256)
    print()
    print('=== базовый контроль v2m (должно быть ВСЁ УЖЕ) ===')
    changes0 = []
    base.put(GMU_LEN_RVA, GMU_LEN_OLD, GMU_LEN_NEW, 'длина GMU a650 (dword)', changes0)
    if base.get(GMU_SLOT_RVA, len(gmu)) != gmu:
        sys.exit('слот GMU не содержит a650_gmu.bin — v2m не тот')
    print('  слот GMU %#x: == a650_gmu.bin, хвост %d байт нулевой: %s'
          % (GMU_SLOT_RVA, GMU_SLOT_DW * 4 - len(gmu), set(base.get(GMU_SLOT_RVA + len(gmu), GMU_SLOT_DW * 4 - len(gmu))) == {0}))
    base.put(CHIP_LO_RVA, CHIP_LO_OLD, CHIP_LO_NEW, 'chipid650 младшие', changes0)
    base.put(CHIP_HI_RVA, CHIP_HI_OLD, CHIP_HI_NEW, 'chipid650 старшие', changes0)
    if base.dw(SQE_SLOT_RVA) != SQE_WRAP_VER or base.dw(SQE_SLOT_RVA + 4) != 0x010026de:
        sys.exit('шапка слота SQE неожиданная: %08x %08x' % (base.dw(SQE_SLOT_RVA), base.dw(SQE_SLOT_RVA + 4)))
    print('  слот SQE %#x: обёртка %08x len %08x — как ожидалось' % (SQE_SLOT_RVA, base.dw(SQE_SLOT_RVA), base.dw(SQE_SLOT_RVA + 4)))
    if base.dw(SQE_LEN_RVA) != SQE_LEN_OLD:
        sys.exit('константа длины SQE неожиданная: %08x' % base.dw(SQE_LEN_RVA))

    print()
    print('=== s1 = v2m + GMU a650 (идемпотентно: уже применено в v2l) ===')
    s1 = Bin(V2M)
    ch = []
    s1.put(GMU_LEN_RVA, GMU_LEN_OLD, GMU_LEN_NEW, 'длина GMU a650 (dword)', ch)
    s1.put_bytes(GMU_SLOT_RVA, gmu, gmu, 'слот GMU 0x71 <- a650_gmu.bin', ch)
    s1.fix_checksum(ch)
    s1.save('qcdxkm8250.s1-gmu650.unsigned.sys')

    print()
    print('=== s2 = s1 + chipid 0x06050200 (идемпотентно: уже применено в v2l) ===')
    s2 = Bin('qcdxkm8250.s1-gmu650.unsigned.sys')
    ch = []
    s2.put(CHIP_LO_RVA, CHIP_LO_OLD, CHIP_LO_NEW, 'chipid650: mov w12,#0x200', ch)
    s2.put(CHIP_HI_RVA, CHIP_HI_OLD, CHIP_HI_NEW, 'chipid650: movk w12,#0x605,lsl#16', ch)
    s2.fix_checksum(ch)
    s2.save('qcdxkm8250.s2-chipid650.unsigned.sys')

    print()
    print('=== s3 = s2 + SQE a650 (НОВОЕ: замена образа A, раскладка сохраняется) ===')
    s3 = Bin('qcdxkm8250.s2-chipid650.unsigned.sys')
    ch = []
    # регион образа A: [слот+8, слот+8+0x7C18) = (ver,hi,ucode,хвост 512Б) + зазор 8Б...0x7C18
    imga_rva = SQE_SLOT_RVA + 8
    imga_len = 0x7C18                      # старый регион: сегмент A + хвост + паддинг до образа B
    new_imga = img + b'\0' * (imga_len - len(img))   # a650-сегмент (вкл. свой хвост 512 Б) + нули
    s3.put_bytes(imga_rva, s3.get(imga_rva, imga_len), new_imga,
                 'образ A слота SQE <- a650_sqe.fw[4:] (31628 Б) + нули до образа B', ch)
    if s3.get(SQE_SLOT_RVA, 8) != struct.pack('<II', SQE_WRAP_VER, 0x010026de):
        sys.exit('обёртка слота изменена — не должно быть')
    if s3.get(SQE_SLOT_RVA + 8 + imga_len, SQE_SLOT_DW * 4 - 8 - imga_len) != \
       Bin(V2M).get(SQE_SLOT_RVA + 8 + imga_len, SQE_SLOT_DW * 4 - 8 - imga_len):
        sys.exit('образ B/хвост изменены — не должно быть')
    print('  обёртка и образ B (RVA %#x..%#x) не тронуты' % (SQE_SLOT_RVA + 8 + imga_len, SQE_SLOT_RVA + SQE_SLOT_DW * 4))
    s3.fix_checksum(ch)
    s3.save('qcdxkm8250.s3-sqe650.unsigned.sys')

    print()
    print('=== сводка изменений s3 против v2m ===')
    for rva, o, old, new, why in ch:
        if isinstance(old, str):
            print('  %#x (файл %#x): %s... -> %s...  %s' % (rva, o, old, new, why))
        elif isinstance(rva, str):
            print('  %s (файл %#x): %08x -> %08x  %s' % (rva, o, old, new, why))
        else:
            print('  %#x (файл %#x): %08x -> %08x  %s' % (rva, o, old, new, why))

if __name__ == '__main__':
    main()
