#!/usr/bin/env python3
"""ЭКСПЕРИМЕНТ v2. Принудительное семейство 8280/A690 (код 0x71) в qcdxkm8250.sys (= qcdxkm8180 10.5.1).

Почему не хватало v1 (patch_qcdxkm.py, переход на ветку a690 в детекте 0x2b55d8): поле семейства
+0x1198 так и оставалось кодом 8250, а по нему развилок ещё ~150 (выбор GMU-образа FUN_1402bbb90 -> ошибка 0x2d5
и отказ; таблица SQE в детекте; RSCC-последовательность FUN_1402bc1f8; ...). v2 правит само поле: при копировании
24-байтной структуры семейства из конфига движка (+0x218) в адаптер (+0x1198), FUN_1402aebe0:

  2aee94: a9402588  ldp x8,x9,[x12]        -> f2800e28  movk x8,#0x71          (младшие 16 бит = 0x71)
  2aee98: f940098a  ldr x10,[x12,#0x10]    -> f2a00008  movk x8,#0,lsl #16      (биты 16..31 = 0)
  (x8/x9/x10 к этому моменту уже загружены тем же содержимым инструкциями 2aee7c/2aee80, поэтому
   повторная загрузка не нужна; +0x119c (SoC id) и +0x11a0/+0x11a2 (версия) сохраняются — проверка
   0x119c==0x1c1 в ветке 0x71 даёт только запись в лог 0x13e1.)

Итог: детект -> ветка 0x71 (модель 0x5002b2 «A690», core id 0x0065a001), GMU-образ A690 (RVA 0x171790, 0x32ed dword,
карта DTCM 0x10004000 / ICACHE — совпадает с A650), таблица SQE 0x19e580 (семейство 0x016d… как a650_sqe),
RSCC-последовательность a650_family (как Linux), zap = qcdxkmsuc8280.mbn.

Опция --gmu a650_gmu.bin: заменить встроенный образ GMU A690 на андроидный (≤ 0xcbb4 байт), длину (mov w23,#0x32ed
@2bbc24) поправить, хвост слота обнулить. ОСТОРОЖНО: a650_gmu сверяет chipid 6.4/6.5 (в образе есть константы 0x06040000/0x06050000),
а драйвер в ветке 0x71 отдаёт GMU chipid A690 (6.9.0 = 0x06090000) — без правки chipid GMU,
скорее всего, откажется стартовать (HFI timeout). Это вариант Б.

Опция --chipid650 (вариант В, итерация 2): найден код, формирующий chipid для GMU, FUN_1402bc680 @0x2bc904..0x2bc944:
  chipid = (BCD-цифры модели [+0x1140] и версия [+0x1144]) << 8 -> запись в GMU-регистр +0x1e608 (аналог HFI_SFR_ADDR).
  Для модели 690, версия 0 это 0x06090000. Формат тот же, что в Linux (chip_id 0x06050002 -> GMU 0x06050200).
  Патч подставляет константу 0x06050200 (A650 v3, Adreno650v3 chipid 0x06050002 из DT/kgsl elish):
  2bc938: orr w9,w8,w11,lsl#4  ->  mov  w12,#0x200
  2bc940: lsl w12,w9,#8        ->  movk w12,#0x605,lsl#16
  (w12 дальше не читается, w9 перезагружается сразу после store @2bc944). Модель +0x1140 остаётся 690: от неё зависит
  выбор zap/SQE/UBWC, их не трогаем.

Usage: patch_qcdxkm_v2.py in.sys out.sys [--gmu a650_gmu.bin] [--chipid650]
Подпись: osslsigncode в lima (тест-серт ~/nvtbb-cert2), затем переподписать каталог qcdx8250.cat (или inf2cat).
"""
import hashlib, struct, sys

ORIG_SHA256 = 'ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5'
PATCHES = [  # (RVA, ожидалось, новое, комментарий)
    (0x2aee94, 0xa9402588, 0xf2800e28, 'movk x8,#0x71        ; +0x1198 = 0x71 (8280/A690)'),
    (0x2aee98, 0xf940098a, 0xf2a00008, 'movk x8,#0,lsl #16'),
]
GMU_A690_RVA, GMU_A690_DW = 0x171790, 0x32ed
GMU_LEN_SITE, GMU_LEN_INSN = 0x2bbc24, 0x52865db7      # mov w23,#0x32ed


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
    s = (s & 0xffff) + (s >> 16); s = (s + (s >> 16)) & 0xffff
    return s + len(d)


def main():
    a = sys.argv[1:]
    gmu = None
    chip650 = '--chipid650' in a
    if chip650: a.remove('--chipid650')
    if '--gmu' in a:
        i = a.index('--gmu'); gmu = a[i + 1]; del a[i:i + 2]
    if len(a) != 2:
        sys.exit(__doc__)
    src, dst = a
    d = bytearray(open(src, 'rb').read())
    h = hashlib.sha256(d).hexdigest()
    if h != ORIG_SHA256:
        sys.exit('не тот файл (нужен оригинал qcdxkm8250.sys из kona): %s' % h)
    pe, secs = pe_sections(d)

    def off(rva):
        for _, vs, va, rs, ra in secs:
            if va <= rva < va + min(vs, rs):
                return ra + rva - va
        sys.exit('RVA вне файла %x' % rva)

    def put(rva, exp, new, why):
        o = off(rva); cur = struct.unpack_from('<I', d, o)[0]
        if cur != exp:
            sys.exit('RVA %#x: ожидалось %08x, в файле %08x' % (rva, exp, cur))
        struct.pack_into('<I', d, o, new)
        print('RVA %#x (файл %#x): %08x -> %08x  %s' % (rva, o, cur, new, why))

    for p in PATCHES:
        put(*p)
    if chip650:
        put(0x2bc938, 0x2a0b1109, 0x5280400c, 'mov w12,#0x200       ; GMU chipid: младшие 16 бит (patch id 2 << 8)')
        put(0x2bc940, 0x53185d2c, 0x72a0c0ac, 'movk w12,#0x605,lsl#16 ; GMU chipid 0x06050200 (A650 v3)')
    if gmu:
        img = open(gmu, 'rb').read()
        if len(img) % 4 or len(img) > GMU_A690_DW * 4:
            sys.exit('образ GMU %d байт: должен быть кратен 4 и ≤ %d' % (len(img), GMU_A690_DW * 4))
        o = off(GMU_A690_RVA)
        d[o:o + GMU_A690_DW * 4] = img + b'\0' * (GMU_A690_DW * 4 - len(img))
        ndw = len(img) // 4
        put(GMU_LEN_SITE, GMU_LEN_INSN, 0x52800000 | (ndw << 5) | 23, 'mov w23,#%#x  ; длина GMU-образа (dword)' % ndw)
        print('GMU A690 @RVA %#x заменён на %s (%d байт, sha256 %s)' % (GMU_A690_RVA, gmu, len(img), hashlib.sha256(img).hexdigest()[:16]))
    struct.pack_into('<I', d, pe + 24 + 64, pe_checksum(d, pe))
    open(dst, 'wb').write(d)
    print('записан', dst, 'sha256', hashlib.sha256(d).hexdigest())


if __name__ == '__main__':
    main()
