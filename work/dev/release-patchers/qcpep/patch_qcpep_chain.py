#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_qcpep_chain.py — единый stdlib-патчер qcpep8250.sys (Windows ARM64, Xiaomi Pad 5 Pro).

Цепочка (все стадии unsigned, подпись НЕ делается):
  vendor orig (7a245f46)
    -> stage1            (b2fb15c7)  = patch_qcpep.py: P + sm8250_fix_stage1.json
    -> base1216-adsponly (934de258)  = + sm8250_fix_gpu_d.json + patch_qcpep_adsp.py --adsp-only
                                       (вендорский сертификат ещё в файле; это unsigned-вариант
                                        установленного signed 1216D3CA, тело идентично)
    -> 1216-body         (без серт.) = снятие вендорского сертификата + PE CheckSum
    -> v2a               (1ef5962e)  = icb3 (9 имён BCM) + GEM + QoS ret + B2
    -> merged            (10aecd0d)  = v2a + LPI (nop 0x215624, 16 handler=0 + reloc ABSOLUTE, gate 0x80b54)
  побочный выход lpi (99474ee8) = 1216-body + LPI (без icb3) — отдельный гейт логики LPI.

Подпись 1216D3CA (osslsigncode, тестовый сертификат) офлайн не воспроизводится и не нужна:
тело signed 1216D3CA побайтно равно телу 934de258 (различаются только CheckSum, Size Security-dir
и сам сертификат) — это проверяется гейтом против эталона work/dev/qcpep-icb/qcpep8250.src.sys.

Источники логики (только читались, не запускались):
  data/xe/elish-pep/patch_qcpep.py            (stage1, словарь P)
  data/xe/elish-audio/qcpep/patch_qcpep_adsp.py (--adsp-only)
  data/xe/elish-gpu/tools/gen_pep_gpu_stages.py (конвейер etapa d: P+stage1+gpu_d -> adsp-only)
  work/dev/qcpep-icb/patch_qcpep.py           (icb3+GEM+QoS+B2, снятие подписи)
  work/dev/qcpep-lpi/patch_qcpep_lpi.py       (LPI: таблица 0x187250, релокации, gate 0x80b54)
  work/dev/qcpep-merged/merge.py              (склейка ICB+LPI; здесь = v2a + LPI, диффы не пересекаются)

Только stdlib. Все выходы — в каталог --out (по умолчанию <каталог скрипта>/out).
Входы и эталоны только читаются. Гейт не совпал — остановка с байтовым диффом, без подгонки.

Запуск:
  python patch_qcpep_chain.py [--orig PATH] [--out DIR] [--stop-at stage1|base1216|v2a|lpi|merged]
"""
import argparse
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "C:/elish-pc"

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

# ---------------------------------------------------------------------------
# ожидаемые sha1 (гейты). Несовпадение = остановка.
# ---------------------------------------------------------------------------
SHA_ORIG = "7a245f4608d1cc866b5ebdf6609661eac72db9d7"   # вендорский оригинал
SHA_STAGE1 = "b2fb15c7d06c7b60a66a599ef6e12dc5e8b43c4c"  # = data/xe/elish-pep/qcpep8250.patched-st1.sys
SHA_BASE1216 = "934de2582bf214202ec4ca6842ea58ccfeb346c1"  # = out/pep/qcpep8250.st1-gpud-adsponly.unsigned.sys
SHA_SIGNED1216 = "1216d3ca2b8abaf065079c6f3cfb5e0f239ce965"  # эталон signed (тело сверяется отдельно)
SHA_V2A = "1ef5962ef7777283e4ac632ba4d18d2c23c24505"
SHA_LPI = "99474ee8c5ef468904cb40d1c843a2576f54ddfa"
SHA_MERGED = "10aecd0d580ee6ab93134b881e1aac75ef2a6aeb"  # ПРИЁМКА

# эталоны для побайтовой сверки (не обязательны; sha1-гейты выше — обязательны)
REFS = {
    "stage1": ROOT + "/data/xe/elish-pep/qcpep8250.patched-st1.sys",
    "base1216": ROOT + "/data/xe/elish-gpu/out/pep/qcpep8250.st1-gpud-adsponly.unsigned.sys",
    "signed1216": ROOT + "/work/dev/qcpep-icb/qcpep8250.src.sys",
    "v2a": ROOT + "/work/dev/qcpep-icb/qcpep8250.icb3-b2.unsigned.sys",
    "lpi": ROOT + "/work/dev/qcpep-lpi/out/qcpep8250-lpi.unsigned.sys",
    "merged": ROOT + "/work/dev/qcpep-merged/qcpep8250-merged.unsigned.sys",
}
JSON_STAGE1 = ROOT + "/data/xe/elish-pep/sm8250_fix_stage1.json"
JSON_GPUD = ROOT + "/data/xe/elish-gpu/pep/stages/sm8250_fix_gpu_d.json"

IMAGE_BASE = 0x140000000


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def hx(b):
    return " ".join(f"{x:02x}" for x in b)


def diff_runs(a, b, limit=40):
    """Максимальные участки различий двух буферов (по общему префиксу + хвосты)."""
    n = min(len(a), len(b))
    runs = []
    i = 0
    while i < n:
        if a[i] != b[i]:
            j = i + 1
            while j < n and a[j] != b[j]:
                j += 1
            runs.append((i, a[i:j], b[i:j]))
            i = j
        else:
            i += 1
    if len(a) != len(b):
        runs.append((n, a[n:n + 16], b[n:n + 16]))
    return runs


def report_diff(label, got, want, limit=40):
    runs = diff_runs(got, want)
    print(f"  ДИФФ {label}: {len(runs)} участков (первые {min(limit, len(runs))}):")
    for off, g, w in runs[:limit]:
        print(f"    off {off:#08x}: получилось {hx(g)}  ожидалось {hx(w)}")
    if len(runs) > limit:
        print(f"    ... ещё {len(runs) - limit} участков")


def gate_sha1(label, data, expected):
    got = sha1(data)
    print(f"  sha1 {label}: {got} (ожидание {expected})")
    if got != expected:
        raise Fail(f"гейт {label}: sha1 {got} != {expected}")


def gate_bytes(label, data, ref_path):
    """Побайтовая сверка с эталоном (если файл есть). Сам sha1 эталона тоже гейтуется."""
    if not os.path.isfile(ref_path):
        print(f"  эталон {label} не найден ({ref_path}) — побайтовая сверка пропущена")
        return
    ref = open(ref_path, "rb").read()
    if data == ref:
        print(f"  побайтно == эталон {label} ({os.path.basename(ref_path)})")
        return
    report_diff(label, data, ref)
    raise Fail(f"гейт {label}: побайтовое несовпадение с эталоном {ref_path}")


# ---------------------------------------------------------------------------
# PE (stdlib)
# ---------------------------------------------------------------------------
class PE:
    def __init__(self, data, label="<mem>"):
        self.data = bytes(data)
        check(self.data[:2] == b"MZ", f"{label}: нет MZ")
        self.pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        check(self.data[self.pe:self.pe + 4] == b"PE\0\0", f"{label}: нет PE")
        self.nsec = struct.unpack_from("<H", self.data, self.pe + 6)[0]
        self.opt_size = struct.unpack_from("<H", self.data, self.pe + 20)[0]
        self.opt = self.pe + 24
        check(struct.unpack_from("<H", self.data, self.opt)[0] == 0x20B, f"{label}: не PE32+")
        check(struct.unpack_from("<H", self.data, self.pe + 4)[0] == 0xAA64, f"{label}: не ARM64")
        check(struct.unpack_from("<Q", self.data, self.opt + 24)[0] == IMAGE_BASE,
              f"{label}: ImageBase != {IMAGE_BASE:#x}")
        self.cks_off = self.opt + 64
        self.cks = struct.unpack_from("<I", self.data, self.cks_off)[0]
        self.sec_dir_off = self.opt + 112 + 4 * 8
        self.sec_off, self.sec_size = struct.unpack_from("<II", self.data, self.sec_dir_off)
        self.secs = []
        so = self.opt + self.opt_size
        for k in range(self.nsec):
            o = so + 40 * k
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vs, va, rs, ro = struct.unpack_from("<4I", self.data, o + 8)
            self.secs.append(dict(name=name, vs=vs, va=va, rs=rs, ro=ro))

    def rva2off(self, rva, n=1):
        for s in self.secs:
            if s["va"] <= rva and (rva - s["va"]) + n <= s["rs"]:
                return s["ro"] + (rva - s["va"])
        return None

    def off(self, rva, n=1):
        o = self.rva2off(rva, n)
        check(o is not None, f"RVA {rva:#x} вне raw-данных секций")
        return o

    def checksum(self, data=None):
        d = bytearray(self.data if data is None else data)
        n = len(d)
        struct.pack_into("<I", d, self.cks_off, 0)
        if n % 2:
            d += b"\0"
        s = 0
        for i in range(0, len(d), 2):
            s += d[i] | (d[i + 1] << 8)
            s = (s & 0xFFFF) + (s >> 16)
        s = (s & 0xFFFF) + (s >> 16)
        return (s + n) & 0xFFFFFFFF

    def relocs(self):
        """[(rva, type, entry_file_offset)] по .reloc (DIR64 и пр.)."""
        rva, size = struct.unpack_from("<II", self.data, self.opt + 112 + 5 * 8)
        if not rva or not size:
            return []
        o = self.off(rva, size)
        end = o + size
        out = []
        while o < end:
            page, bs = struct.unpack_from("<II", self.data, o)
            check(bs >= 8 and bs % 4 == 0 and o + bs <= end, "reloc: битый блок")
            for k in range((bs - 8) // 2):
                eo = o + 8 + 2 * k
                w = struct.unpack_from("<H", self.data, eo)[0]
                out.append((page + (w & 0xFFF), w >> 12, eo))
            o += bs
        return out


def strip_signature(pe, data, label):
    """Обнулить Security-dir, обрезать сертификат, пересчитать CheckSum. Возвращает bytearray."""
    check(pe.sec_off != 0 and pe.sec_size != 0, f"{label}: нет сертификата для снятия")
    last_end = max(s["ro"] + s["rs"] for s in pe.secs)
    check(pe.sec_off == last_end, f"{label}: серт не сразу за секциями")
    check(pe.sec_off + pe.sec_size == len(data), f"{label}: серт не в конце файла")
    out = bytearray(data[:pe.sec_off])
    out[pe.sec_dir_off:pe.sec_dir_off + 8] = b"\0" * 8
    cks = pe.checksum(out)
    struct.pack_into("<I", out, pe.cks_off, cks)
    print(f"  {label}: серт {pe.sec_off:#x}..{pe.sec_off + pe.sec_size:#x} снят, "
          f"размер {len(out):#x}, CheckSum {cks:#x}")
    return out


# ---------------------------------------------------------------------------
# Стадия 1: словарь P из data/xe/elish-pep/patch_qcpep.py (дословно) + json
# ---------------------------------------------------------------------------
P_STAGE1 = {
    0x1dc308: [0xd503201f], 0x19ff84: [0x00000002], 0x117918: [0x37f80374],
    0x1178f0: [0x37f804b4], 0xf5ccc: [0x52800000],
    # 8 точек отправки QMP: enable сигнала 0 (+0x14), clear (+0x1c), dsb, send (+0xc)
    **{a - 4: [0xb900153f, 0xb9001d3f, 0xd5033f9f, 0xb9000d3f]
       for a in (0x125ba0, 0x126174, 0x1263b8, 0x126570, 0x126770, 0x126af0, 0x126e14, 0x127158)},
    0x12528c: [0xf0000548, 0xf9452108, 0xb4000048, 0xb9001d1f] + [0xd503201f] * 6,  # QMP DPC
    0x20b5d8: [0x2a0903e8],   # LDCV: chip id 0x164 как известный
    0x101e80: [0xd65f03c0],   # assert фреймворка не фатальны (TSENS)
    0x145938: [0xd65f03c0],   # не слать AOP load_state (снимается обратно в --adsp-only)
    0x5c50:   [0xd65f03c0],   # без LMh DCVS init
    0xff7f0:  [0xd503201f],   # не ждать бесконечно UPDATE у RCG
    # UART QUP0 SE6 (Bluetooth) по gcc-sm8250.c
    0x192738: [0x11772C], 0x192748: [0x152008], 0x199b68: [0x117730],
    0x190648: [0x152008], 0x1910c8: [0x152008], 0x19b0c0: [0x152018],
}


def apply_rva_patches(pe, data, patches, label):
    """patches: {rva: [dword,...]}. Проверка релокаций в зоне патча (как patch_qcpep.py)."""
    rel = {r for r, t, eo in pe.relocs() if t != 0}
    out = bytearray(data)
    for rva in sorted(patches):
        ws = patches[rva]
        for r in rel:
            if rva - 8 < r < rva + 4 * len(ws):
                raise Fail(f"{label}: релокация {r:#x} в патче {rva:#x}")
        o = pe.off(rva, 4 * len(ws))
        struct.pack_into("<%dI" % len(ws), out, o, *ws)
    print(f"  {label}: применено {len(patches)} RVA-патчей (релокаций всего {len(rel)})")
    return out


def load_json_patches(path, into, label):
    j = json.load(open(path, encoding="utf-8"))
    for k, ws in j.items():
        r = int(k, 16)
        if r in into and into[r] != ws:
            raise Fail(f"{label}: конфликт {r:#x}: {into[r]} vs {ws}")
        into[r] = ws
    print(f"  {label}: +{len(j)} записей из {os.path.basename(path)}")
    return into


# ---------------------------------------------------------------------------
# Стадия 2: --adsp-only из patch_qcpep_adsp.py
# ---------------------------------------------------------------------------
ADSP_REVERT = {0x145938: (0xd65f03c0, 0xa9bf53f3)}  # ret -> оригинальный пролог
ADSP_STR = {  # RVA: (было, стало) — порча имён подключей HWDRIPS (UTF-16 в .text)
    "ComputeDSP":      (0x1674b8, 0x00500053, 0x00580053),
    "Modem":           (0x167480, 0x0000006d, 0x00000058),
    "Sensors":         (0x1674a4, 0x00000073, 0x00000058),
    "SecureProcessor": (0x1674dc, 0x00000072, 0x00000058),
}


def apply_adsp_only(pe, data, orig):
    out = bytearray(data)
    op = PE(orig, "orig")
    check(struct.unpack_from("<I", orig, op.off(0x145938))[0] == 0xa9bf53f3,
          "adsp-only: orig.sys не тот (0x145938)")
    todo = dict(ADSP_REVERT)
    for name, (r, old, new) in ADSP_STR.items():
        check(struct.unpack_from("<I", orig, op.off(r))[0] == old, f"adsp-only: orig {name}")
        todo[r] = (old, new)
    rel = {r for r, t, eo in pe.relocs() if t != 0}
    for rva, (old, new) in sorted(todo.items()):
        for r in rel:
            if rva - 8 < r < rva + 4:
                raise Fail(f"adsp-only: релокация в патче {rva:#x}")
        o = pe.off(rva)
        cur = struct.unpack_from("<I", out, o)[0]
        if cur == new:
            continue
        check(cur == old, f"adsp-only RVA {rva:#x}: там {cur:#010x}, ожидали {old:#010x}")
        struct.pack_into("<I", out, o, new)
    print(f"  adsp-only: {len(todo)} правок (0x145938 возвращён, 4 имени HWDRIPS испорчены)")
    return out


# ---------------------------------------------------------------------------
# Стадия 3: icb3 + GEM + QoS + B2 (work/dev/qcpep-icb/patch_qcpep.py)
# ---------------------------------------------------------------------------
ICB_PATCHES = [
    (0x17EB8E, "32", "35", "icb3: SH2->SH5"),
    (0x17EB96, "33", "34", "icb3: SH3->SH4"),
    (0x17EBAC, "53 4e", "43 4f", "icb3: SN3->CO3"),
    (0x17EBB2, "34", "33", "icb3: SN4->SN3"),
    (0x17EBB6, "38", "36", "icb3: SN8->SN6"),
    (0x17EBBA, "39", "37", "icb3: SN9->SN7"),
    (0x17EBBE, "31 31", "38 00", "icb3: SN11->SN8"),
    (0x17EBC7, "34", "32", "icb3: SN14->SN12"),
    (0x17EBCF, "35", "31", "icb3: SN15->SN11"),
    (0x1C5BF8, "00 00 68 09 00 00 00 00", "00 00 10 09 00 00 00 00", "GEM 0x9680000->0x9100000"),
    (0x1315B8, "f3 53 be a9", "c0 03 5f d6", "QoS ret"),
    (0x12F0B0, "88 03 00 34", "1c 00 00 14", "B2 cbz->b 0x12f120"),
]


def apply_icb(pe, data):
    out = bytearray(data)
    for rva, old_h, new_h, desc in ICB_PATCHES:
        old, new = bytes.fromhex(old_h), bytes.fromhex(new_h)
        o = pe.off(rva, len(old))
        cur = bytes(out[o:o + len(old)])
        check(cur == old, f"icb RVA {rva:#x} (off {o:#x}): там {hx(cur)}, ожидалось {hx(old)} — {desc}")
        out[o:o + len(new)] = new
    print(f"  icb3+GEM+QoS+B2: {len(ICB_PATCHES)} правок, все «было» сверены")
    return out


# ---------------------------------------------------------------------------
# Стадия 4: LPI (work/dev/qcpep-lpi/patch_qcpep_lpi.py, без llvm-objdump/pefile)
# ---------------------------------------------------------------------------
LPI_NOP_RVA = 0x215624
LPI_NOP_OLD = bytes.fromhex("a0 00 00 54")   # b.eq 0x215638
LPI_NOP_NEW = bytes.fromhex("1f 20 03 d5")   # nop
LPI_GATE_RVA = 0x80B54
LPI_GATE_OLD = bytes.fromhex("60 15 00 54")  # b.eq 0x80e00
LPI_GATE_NEW = bytes.fromhex("ab 00 00 14")  # b 0x80e00
LPI_TABLE_RVA = 0x187250
LPI_TABLE_ENTRIES = 0x2C
LPI_KEEP_IDS = [0x01] + list(range(0x22, 0x29))
LPI_ZERO_IDS = [0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x11, 0x17, 0x18, 0x19, 0x1A,
                0x1F, 0x20, 0x21, 0x29, 0x2A, 0x2B]
LPI_EXPECTED_HANDLERS = {
    0x01: 0x140080AE0, 0x09: 0x1400ED5D0, 0x0A: 0x1400ED300, 0x0B: 0x1400ECAE0,
    0x0C: 0x1400ECB20, 0x0E: 0x1400EEE60, 0x11: 0x140080E80, 0x17: 0x140035D30,
    0x18: 0x14002A750, 0x19: 0x14002AA10, 0x1A: 0x14002AB90, 0x1F: 0x1400ED870,
    0x20: 0x1400ED780, 0x21: 0x1400ED8F0, 0x22: 0x14007FEB0, 0x23: 0x14007FEE0,
    0x24: 0x1400801D0, 0x25: 0x140080750, 0x26: 0x140080920, 0x27: 0x140080450,
    0x28: 0x1400805D0, 0x29: 0x1400ED9A0, 0x2A: 0x1400EDBE0, 0x2B: 0x1400EDCF0,
}


def apply_lpi(pe, data, label):
    out = bytearray(data)
    # A: nop ветки EPM==0
    o = pe.off(LPI_NOP_RVA, 4)
    check(bytes(out[o:o + 4]) == LPI_NOP_OLD,
          f"LPI {label}: RVA {LPI_NOP_RVA:#x} там {hx(out[o:o+4])}, ожидалось {hx(LPI_NOP_OLD)}")
    out[o:o + 4] = LPI_NOP_NEW
    # B: таблица уведомлений — сверка всей таблицы, затем 16 handler=0
    toff = pe.off(LPI_TABLE_RVA, LPI_TABLE_ENTRIES * 16)
    for nid in range(LPI_TABLE_ENTRIES):
        eo = toff + nid * 16
        eid, res, handler = struct.unpack_from("<IIQ", out, eo)
        check(eid == nid, f"LPI {label}: таблица id {nid:#x}: id_field {eid:#x}")
        if nid in LPI_EXPECTED_HANDLERS:
            check(handler == LPI_EXPECTED_HANDLERS[nid],
                  f"LPI {label}: id {nid:#x} handler {handler:#x} != {LPI_EXPECTED_HANDLERS[nid]:#x}")
        else:
            check(handler == 0, f"LPI {label}: id {nid:#x}: неожиданный handler {handler:#x}")
    # релокации handler-qword: DIR64 -> ABSOLUTE у обнуляемых
    rel_by_rva = {}
    for rva, typ, eo in pe.relocs():
        if rva not in rel_by_rva or (rel_by_rva[rva][0] == 0 and typ != 0):
            rel_by_rva[rva] = (typ, eo)
    for nid in LPI_ZERO_IDS + LPI_KEEP_IDS:
        hrva = LPI_TABLE_RVA + nid * 16 + 8
        check(hrva in rel_by_rva, f"LPI {label}: нет релокации handler {hrva:#x}")
        check(rel_by_rva[hrva][0] == 0xA, f"LPI {label}: id {nid:#x} reloc не DIR64")
    for nid in LPI_ZERO_IDS:
        eo = toff + nid * 16 + 8
        out[eo:eo + 8] = b"\0" * 8
        typ, reo = rel_by_rva[LPI_TABLE_RVA + nid * 16 + 8]
        w = struct.unpack_from("<H", out, reo)[0]
        check(w >> 12 == 0xA, f"LPI {label}: reloc word {w:#06x} не DIR64")
        struct.pack_into("<H", out, reo, w & 0x0FFF)
    # C: gate 0x01 handler (capability-only)
    go = pe.off(LPI_GATE_RVA, 4)
    check(bytes(out[go:go + 4]) == LPI_GATE_OLD,
          f"LPI {label}: gate {LPI_GATE_RVA:#x} там {hx(out[go:go+4])}, ожидалось {hx(LPI_GATE_OLD)}")
    out[go:go + 4] = LPI_GATE_NEW
    print(f"  LPI {label}: nop {LPI_NOP_RVA:#x}, {len(LPI_ZERO_IDS)} handler=0 + reloc ABSOLUTE, "
          f"gate {LPI_GATE_RVA:#x}; KEEP {len(LPI_KEEP_IDS)} (0x01 + 0x22..0x28)")
    return out


def finish_unsigned(pe, data, label):
    """Пересчёт CheckSum после правок (файл уже без сертификата)."""
    out = bytearray(data)
    cks = pe.checksum(out)
    struct.pack_into("<I", out, pe.cks_off, cks)
    check(struct.unpack_from("<II", out, pe.sec_dir_off) == (0, 0),
          f"{label}: Security-dir не обнулён")
    print(f"  {label}: CheckSum {cks:#x}, размер {len(out):#x}")
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="qcpep8250: orig -> stage1 -> 1216D3CA-body -> v2a -> merged")
    ap.add_argument("--orig", default=ROOT + "/data/xe/elish-pep/qcpep8250.orig.sys")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--stop-at", choices=["stage1", "base1216", "v2a", "lpi", "merged"], default="merged")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def save(name, data):
        p = os.path.join(args.out, name)
        with open(p, "wb") as f:
            f.write(data)
        print(f"  -> {p} ({len(data)} Б, sha1 {sha1(data)})")
        return p

    print("== вход: вендорский оригинал ==")
    orig = open(args.orig, "rb").read()
    gate_sha1("orig", orig, SHA_ORIG)
    ope = PE(orig, "orig")
    check(ope.cks == ope.checksum(orig), "orig: PE CheckSum не сходится")
    print(f"  размер {len(orig):#x}, серт {ope.sec_off:#x}+{ope.sec_size:#x}, CheckSum {ope.cks:#x}")

    print("== стадия 1: stage1 (P + sm8250_fix_stage1.json) ==")
    p1 = load_json_patches(JSON_STAGE1, dict(P_STAGE1), "stage1")
    st1 = apply_rva_patches(ope, orig, p1, "stage1")
    gate_sha1("stage1", st1, SHA_STAGE1)
    gate_bytes("stage1", st1, REFS["stage1"])
    save("qcpep8250.stage1.sys", st1)
    if args.stop_at == "stage1":
        print("STOP stage1: OK")
        return

    print("== стадия 2: base1216-adsponly (+ gpu_d.json, --adsp-only) ==")
    p2 = load_json_patches(JSON_GPUD, dict(p1), "gpu_d")
    gpud = apply_rva_patches(ope, orig, p2, "gpu_d")
    gpud = apply_adsp_only(ope, gpud, orig)
    gate_sha1("base1216", gpud, SHA_BASE1216)
    gate_bytes("base1216", gpud, REFS["base1216"])
    save("qcpep8250.base1216-adsponly.sys", gpud)

    # гейт против signed-эталона 1216D3CA: тело (до 0x22c400) идентично,
    # кроме CheckSum (0x150..0x153) и Security-dir (0x1a0..0x1a7); хвост = сертификат.
    ref1216_path = REFS["signed1216"]
    if os.path.isfile(ref1216_path):
        ref1216 = open(ref1216_path, "rb").read()
        gate_sha1("signed1216-эталон", ref1216, SHA_SIGNED1216)
        n = ope.sec_off  # 0x22c400 — конец raw-секций
        a, b = bytearray(gpud[:n]), bytearray(ref1216[:n])
        a[ope.cks_off:ope.cks_off + 4] = b[ope.cks_off:ope.cks_off + 4] = b"\0" * 4
        a[ope.sec_dir_off:ope.sec_dir_off + 8] = b[ope.sec_dir_off:ope.sec_dir_off + 8] = b"\0" * 8
        check(a == b, "тело 934de258 != тело signed 1216D3CA (вне CheckSum/Security-dir)")
        print("  тело воспроизведено == тело signed 1216D3CA (кроме CheckSum/Security-dir); "
              "подпись не воспроизводится (вне ТЗ)")
    else:
        print(f"  эталон signed1216 не найден ({ref1216_path}) — сверка тела пропущена")
    if args.stop_at == "base1216":
        print("STOP base1216: OK")
        return

    print("== стадия 2b: снятие вендорского сертификата (1216-body) ==")
    gpe = PE(gpud, "base1216")
    body = strip_signature(gpe, gpud, "1216-body")
    save("qcpep8250.1216-body.unsigned.sys", body)
    bpe = PE(body, "1216-body")

    print("== стадия 3: v2a = 1216-body + icb3 + GEM + QoS + B2 ==")
    v2a = finish_unsigned(bpe, apply_icb(bpe, body), "v2a")
    gate_sha1("v2a", v2a, SHA_V2A)
    gate_bytes("v2a", v2a, REFS["v2a"])
    save("qcpep8250.v2a.unsigned.sys", v2a)
    if args.stop_at == "v2a":
        print("STOP v2a: OK")
        return

    print("== стадия 4a: lpi = 1216-body + LPI (побочный гейт логики LPI) ==")
    lpi = finish_unsigned(bpe, apply_lpi(bpe, body, "lpi"), "lpi")
    gate_sha1("lpi", lpi, SHA_LPI)
    gate_bytes("lpi", lpi, REFS["lpi"])
    save("qcpep8250.lpi.unsigned.sys", lpi)
    if args.stop_at == "lpi":
        print("STOP lpi: OK")
        return

    print("== стадия 4: merged = v2a + LPI ==")
    vpe = PE(v2a, "v2a")
    merged = finish_unsigned(vpe, apply_lpi(vpe, v2a, "merged"), "merged")
    gate_sha1("merged", merged, SHA_MERGED)
    gate_bytes("merged", merged, REFS["merged"])
    save("qcpep8250-merged.unsigned.sys", merged)

    # дополнительная сверка: merged == склейка merge.py (base[:N] + диффы ICB + диффы LPI)
    if os.path.isfile(REFS["signed1216"]) and os.path.isfile(REFS["v2a"]) and os.path.isfile(REFS["lpi"]):
        base = open(REFS["signed1216"], "rb").read()
        icb = open(REFS["v2a"], "rb").read()
        lp = open(REFS["lpi"], "rb").read()
        N = len(icb)
        m = bytearray(base[:N])
        for src in (icb, lp):
            for off, g, w in diff_runs(base[:N], src):
                m[off:off + len(w)] = w
        m[bpe.sec_dir_off:bpe.sec_dir_off + 8] = icb[bpe.sec_dir_off:bpe.sec_dir_off + 8]
        cks = bpe.checksum(m)
        struct.pack_into("<I", m, bpe.cks_off, cks)
        check(bytes(m) == merged, "merged != результат склейки по логике merge.py")
        print("  merged == склейка по логике qcpep-merged/merge.py (побайтно)")

    print("\nИТОГ: OK, финальный sha1", sha1(merged))


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        print(f"\nFAIL: {e}", file=sys.stderr)
        sys.exit(1)
