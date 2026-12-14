#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_chain.py - единый stdlib-патчер qcdxkm8250.sys: вендорский оригинал -> p1v (unsigned).

Воспроизводит цепочку бинарных правок orig -> v2a -> v2d -> v2e -> v2g -> v2h -> v2i ->
v2j -> v2k -> v2l -> v2m -> s3 -> s4a -> p1b -> p1c -> p1g -> p1h -> p1i -> p1j -> p1k ->
p1l -> p1m -> p1n -> p1q -> p1r -> p1v по скриптам стадий (work/dev/p1*/build_p1*.py,
data/xe/elish-gpu/work/*, d6-gpu/build_s3.py, d6-gpu-s4/tools/patch.py) и таблице правок
work/tasks/modules-audit-20261115/B-gpu-display-kd.md (раздел «Цепочка p1l»).
Стадии без скриптов (v2g, p1e, p1g) взяты из таблицы B и сверены с unsigned-эталонами.

Боковые/резервные цели --stop-at: p1e (от p1c), p1s/p1t (от p1r).

Только stdlib (struct/hashlib/argparse). Без устройства, сети, подписи.
PE checksum пересчитывается вручную (16-битная LE-сумма с обнулённым полем + размер файла,
как pefile.generate_checksum и все скрипты стадий).

Гейты (остановка с сообщением, без «подгонки»):
  * sha1 (+sha256/размер) оригинала и sha1 прошивок на входе;
  * sha256 базы стадии там, где его проверял исходный скрипт;
  * старые байты/слова каждой правки (+ контекстные слова и хвосты PAGE для p1m/p1n/p1q/p1r/p1v);
  * stored PE checksum == calc на входе каждой стадии;
  * sha1 результата каждой стадии == эталонный (таблица EXPECTED_SHA1, сверена с файлами);
  * при --verify-dir - побайтная сверка с файлом-эталоном; при расхождении печатается
    точный дифф (offset / ожидалось / получилось).

CLI:
  python apply_chain.py --orig <sys> --gmu <bin> --sqe <fw> --out <sys>
                        [--stop-at <стадия>] [--verify-dir <каталог эталонов>]
  --verify-dir можно повторять; каталоги ищутся по именам файлов REF_NAMES.

Выход UNSIGNED. Подпись/установка/публикация в задачу не входят.
"""
import argparse
import hashlib
import os
import struct
import sys

# ---------------------------------------------------------------------------
# Входные гейты (сверены координатором 17.11 и пересчитаны при разработке)
# ---------------------------------------------------------------------------
ORIG_SHA1 = 'acb5d43fdae36840f0950489ef55ef20cdd33b5e'
ORIG_SHA256 = 'ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5'
ORIG_SIZE = 2912864            # 0x2c7260
ORIG_CHECKSUM = 0x2c83ef
GMU_SHA1 = 'c744acb10afb7c980d333c5b6521e2a18993ff14'
GMU_SIZE = 41548               # 0x2893 dword
SQE_SHA1 = '130a0df5c562e69ab717867ebc0b7abf6f3bcb3f'
SQE_SIZE = 31632               # fw[4:] = 31628 байт

# Эталонные sha1 unsigned-результатов каждой стадии (пересчитаны из файлов-эталонов).
EXPECTED_SHA1 = {
    'v2a': 'e0ae8c1e766233365ed2c35a2134fb2eb558d691',
    'v2d': 'e34ca721096148edf0fdeac0c5e69fe645300fee',
    'v2e': '4685d7ede5edb409c8666acf558cb561d7c26564',
    'v2g': '8d38410a351a839e8d24b0858e4363921daf2ff2',
    'v2h': '575ffd2f400c11d2df603bad2b0a2c1c3079c34e',
    'v2i': '74eee9a0872174c32f5524fe485c43212804d2fe',
    'v2j': 'fe7d6b157c4724caa9f6ec5d2fcc957ab5b2eefd',
    'v2k': '9e39d88275ac3066869cbe6d99d0919d6b433f2f',
    'v2l': 'b64fd3985310c079d404334be92182b84ecbb7a6',
    'v2m': 'd747f5f9ea92df4dfee4e06b8478ee5c35c091da',
    's3':  '6924c4adea5fa5664dc94fa364e08eb50f70d1e2',
    's4a': 'ca149837c143a4177421ebd315c02228cef2cd2a',
    'p1b': '73720fb0c02d3419ec368e3eecd220af2127a256',
    'p1c': '64d18f2be7de0dc33b9e1720515bcf82cdd01b70',
    'p1e': '5f400a98339d621c050243dc5df8098bd2f44c5a',   # боковая от p1c
    'p1g': 'b7c3ea50f0318f28b0dd3db461df6cdc49b16712',
    'p1h': '3efc8dc92e7e0918d9d78a54852cf943b559930d',
    'p1i': '7f168f051c360abbaca6fe2c06ff99142cc61776',
    'p1j': 'f50780246c6ef632c2e532597a4d7d7baca3b62f',
    'p1k': '4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76',
    'p1l': '2be0ee242c9a8bd6da7640ce17f7e28603efddbb',
    'p1m': '8a4871ab7b23de0ce5f18848e82fbbd286c7ccc2',
    'p1n': '64bc9507e8886f76a976a0392ce584d3917b4811',
    'p1q': '442b5889b833021bffd41fd372b186b8ea520214',
    'p1r': 'a5d2903e7e0881ee756410f0229ac0b6e35bc871',
    'p1s': 'a86d4a57c5bb6c8fdacf84da6a0751e1ad15bc5a',   # резерв, от p1r
    'p1t': '0d3929f717da8ddde3e889bd8085e513a49667d5',   # резерв, от p1r
    'p1v': '3858ca933d6af964390cb3f976257168680e329a',
}

# Имена файлов-эталонов для --verify-dir.
REF_NAMES = {
    'v2a': 'qcdxkm8250.v2a.unsigned.sys',
    'v2d': 'qcdxkm8250.v2d-nowinsec.unsigned.sys',
    'v2e': 'qcdxkm8250.v2e-cleanup.unsigned.sys',
    'v2g': 'qcdxkm8250.v2g-cleanup-minor2.unsigned.sys',
    'v2h': 'qcdxkm8250.v2h-eventonly.unsigned.sys',
    'v2i': 'qcdxkm8250.v2i-norpmhwake.unsigned.sys',
    'v2j': 'qcdxkm8250.v2j-interfacezero.unsigned.sys',
    'v2k': 'qcdxkm8250.v2k-gmusize.unsigned.sys',
    'v2l': 'qcdxkm8250.v2l-gmu650.unsigned.sys',
    'v2m': 'qcdxkm8250.v2m-cm3reset.unsigned.sys',
    's3':  'qcdxkm8250.s3-sqe650.unsigned.sys',
    's4a': 'qcdxkm8250.s4a-unsigned.sys',
    'p1b': 'qcdxkm8250-s4a-p1b.unsigned.sys',
    'p1c': 'qcdxkm8250-s4a-p1c.unsigned.sys',
    'p1e': 'qcdxkm8250-s4a-p1e.unsigned.sys',
    'p1g': 'qcdxkm8250-s4a-p1g.unsigned.sys',
    'p1h': 'qcdxkm8250-s4a-p1h.unsigned.sys',
    'p1i': 'qcdxkm8250-s4a-p1i.unsigned.sys',
    'p1j': 'qcdxkm8250-s4a-p1j.unsigned.sys',
    'p1k': 'qcdxkm8250-s4a-p1k.unsigned.sys',
    'p1l': 'qcdxkm8250-s4a-p1l.unsigned.sys',
    'p1m': 'qcdxkm8250-s4a-p1m.unsigned.sys',
    'p1n': 'qcdxkm8250-s4a-p1n.unsigned.sys',
    'p1q': 'qcdxkm8250-s4a-p1q.unsigned.sys',
    'p1r': 'qcdxkm8250-s4a-p1r.unsigned.sys',
    'p1s': 'qcdxkm8250-s4a-p1s.unsigned.sys',
    'p1t': 'qcdxkm8250-s4a-p1t.unsigned.sys',
    'p1v': 'qcdxkm8250-s4a-p1v.unsigned.sys',
}

# sha256 базы, которые проверяли исходные скрипты стадий (происхождение гейтов).
SRC_SHA256 = {
    'v2d': '5caedb44daae0fed0ea7ba2368eb68ee8afd75372ba0d356420442c49b6f5e58',  # v2a
    'v2e': '4a0f2567e986a2bfd348561e7e8d5861b0aa754613fdace0c979d5b00b79a897',  # v2d
    'v2h': '5a5159198c3f1452d7b8b2abfffe2684172fd20af551e5e30460c31440790d54',  # v2g
    'v2i': 'b78e796392d75192509e9bd21d80cb5bd200158429f81fcb2f0238791c4803b5',  # v2h-eventonly
    'v2j': '50463b96f86bce96cd8b8ea45eba26f2cb88c33a5c1cf32c109f784aed7d8493',  # v2i
    'v2k': '3e80467cc1042b067a621c9ede779c00b8cba5c7305aaebaa0d3fb978d3c5e1d',  # v2j
    'v2l': 'e5cafd4542d90adca957008e5b9c7486b4e09390d69058f86b056c99697083f7',  # v2k
    'v2m': '8a7d887b9de4c44ab91328b8942b5dd761f1a41919eb937a3798e7225a27624b',  # v2l
    's3':  '946130a83d3a68d42b53a030ad84baa78d1f94b58c766775021c5017c3153b5f',  # v2m
    'p1b': 'c8023b71b15ac15dedc4293139ff68d1d132edf3416eed606b415f6ee0ee9f3c',  # s4a
}

MAIN_CHAIN = ['v2a', 'v2d', 'v2e', 'v2g', 'v2h', 'v2i', 'v2j', 'v2k', 'v2l', 'v2m',
              's3', 's4a', 'p1b', 'p1c', 'p1g', 'p1h', 'p1i', 'p1j', 'p1k', 'p1l',
              'p1m', 'p1n', 'p1q', 'p1r', 'p1v']
BRANCHES = {'p1e': 'p1c', 'p1s': 'p1r', 'p1t': 'p1r'}   # стадия -> база

NOP = 0xd503201f


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def sha256(b):
    return hashlib.sha256(b).hexdigest()


class GateError(Exception):
    pass


def gate(cond, msg):
    if not cond:
        raise GateError(msg)


# ---------------------------------------------------------------------------
# Минимальный PE32+ (stdlib struct)
# ---------------------------------------------------------------------------
class PE:
    def __init__(self, d):
        self.d = d
        gate(d[:2] == b'MZ', 'нет сигнатуры MZ')
        self.pe = struct.unpack_from('<I', d, 0x3c)[0]
        gate(d[self.pe:self.pe + 4] == b'PE\0\0', 'нет сигнатуры PE')
        self.machine = struct.unpack_from('<H', d, self.pe + 4)[0]
        gate(self.machine == 0xaa64, 'machine %#x != ARM64' % self.machine)
        nsec = struct.unpack_from('<H', d, self.pe + 6)[0]
        optsz = struct.unpack_from('<H', d, self.pe + 20)[0]
        self.opt = self.pe + 24
        gate(struct.unpack_from('<H', d, self.opt)[0] == 0x20b, 'не PE32+')
        self.cks_off = self.opt + 64
        self.sec_dir_off = self.opt + 112 + 4 * 8
        self.secs = []
        so = self.opt + optsz
        for i in range(nsec):
            o = so + 40 * i
            name = d[o:o + 8].rstrip(b'\0').decode('latin1')
            vs, va, rs, rp = struct.unpack_from('<4I', d, o + 8)
            self.secs.append({'name': name, 'hdr': o, 'vsz': vs, 'va': va,
                              'rsz': rs, 'raw': rp})

    def sec(self, name):
        for s in self.secs:
            if s['name'] == name:
                return s
        raise GateError('нет секции ' + name)

    def off(self, rva, n=1, raw=False):
        """RVA -> файловое смещение. raw=True: в пределах SizeOfRawData
        (хвост PAGE за VirtualSize, пещеры p1m/p1q/p1v)."""
        for s in self.secs:
            lim = s['rsz'] if raw else min(s['vsz'], s['rsz'])
            if s['va'] <= rva and (rva - s['va']) + n <= lim:
                return s['name'], s['raw'] + rva - s['va']
        raise GateError('RVA %#x вне секций (raw=%s)' % (rva, raw))

    def word(self, rva, raw=False):
        return struct.unpack_from('<I', self.d, self.off(rva, 4, raw)[1])[0]

    def stored_checksum(self):
        return struct.unpack_from('<I', self.d, self.cks_off)[0]

    def calc_checksum(self, d=None):
        """PE image checksum: 16-битная LE-сумма с обнулённым полем CheckSum + размер.
        Совпадает с pefile.generate_checksum (сверено на всех эталонах)."""
        b = bytearray(self.d if d is None else d)
        b[self.cks_off:self.cks_off + 4] = b'\0' * 4
        if len(b) % 2:
            b.append(0)
        s = 0
        for i in range(0, len(b), 2):
            s += b[i] | (b[i + 1] << 8)
            s = (s & 0xffff) + (s >> 16)
        s = (s & 0xffff) + (s >> 16)
        return (s + len(b)) & 0xffffffff

    def reloc_hits(self):
        r = self.sec('.reloc')
        p, end = r['raw'], r['raw'] + r['vsz']
        hits = []
        while p < end:
            va, sz = struct.unpack_from('<II', self.d, p)
            if sz == 0:
                break
            for k in range((sz - 8) // 2):
                e = struct.unpack_from('<H', self.d, p + 8 + 2 * k)[0]
                if e >> 12:
                    hits.append((e >> 12, va + (e & 0xfff)))
            p += sz
        return hits


def fix_checksum(h):
    pe = PE(h)
    struct.pack_into('<I', h, pe.cks_off, pe.calc_checksum(h))


def put_word(h, rva, old, new, why, sec=None, raw=False):
    pe = PE(h)
    name, off = pe.off(rva, 4, raw)
    if sec:
        gate(name == sec, 'RVA %#x: секция %s, ожидалась %s' % (rva, name, sec))
    cur = struct.unpack_from('<I', h, off)[0]
    gate(cur == old, 'RVA %#x (файл %#x): ожидалось %08x, в файле %08x (%s)'
         % (rva, off, old, cur, why))
    struct.pack_into('<I', h, off, new)


def put_bytes(h, rva, old, new, why, sec=None):
    pe = PE(h)
    name, off = pe.off(rva, len(new))
    if sec:
        gate(name == sec, 'RVA %#x: секция %s, ожидалась %s' % (rva, name, sec))
    cur = bytes(h[off:off + len(new)])
    gate(cur == old, 'RVA %#x (файл %#x, %d Б): ожидалось %s, в файле %s (%s)'
         % (rva, off, len(new), old[:16].hex(), cur[:16].hex(), why))
    h[off:off + len(new)] = new


def check_words(pe, items, sec=None):
    for rva, w in items:
        name, off = pe.off(rva, 4)
        if sec:
            gate(name == sec, 'context RVA %#x: секция %s != %s' % (rva, name, sec))
        cur = struct.unpack_from('<I', pe.d, off)[0]
        gate(cur == w, 'context RVA %#x: ожидалось %08x, в файле %08x' % (rva, w, cur))


def check_zero_tail(pe, lo_rva, hi_rva):
    name, off = pe.off(lo_rva, hi_rva - lo_rva, raw=True)
    gate(name == 'PAGE', 'хвост %#x не в PAGE' % lo_rva)
    gate(bytes(pe.d[off:off + (hi_rva - lo_rva)]) == bytes(hi_rva - lo_rva),
         'хвост PAGE %#x..%#x не нулевой' % (lo_rva, hi_rva))


def check_reloc_clear(pe, rvas):
    for t, a in pe.reloc_hits():
        for r in rvas:
            gate(not (a - 7 <= r <= a + 7), '.reloc запись %#x рядом с правкой %#x' % (a, r))


def B(pc, t):
    d = t - pc
    assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x14000000 | ((d >> 2) & 0x3ffffff)


def BL(pc, t):
    d = t - pc
    assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x94000000 | ((d >> 2) & 0x3ffffff)


def CBNZW(pc, t, rt):
    return 0x35000000 | ((((t - pc) >> 2) & 0x7ffff) << 5) | rt


# ---------------------------------------------------------------------------
# Данные стадий (источник: скрипты стадий + таблица B; сверено с эталонами)
# ---------------------------------------------------------------------------
GMU_SLOT_RVA, GMU_SLOT_DW = 0x171790, 0x32ED
GMU_LEN_RVA = 0x2bbc24
SQE_SLOT_RVA, SQE_SLOT_LEN = 0x19e580, 0x26de * 4      # 39800 Б
SQE_WRAP = struct.pack('<II', 0x016dc079, 0x010026de)

# p1m: пещеры в хвосте PAGE (слова сверены с build_p1m.py / P1M_BLOCKS build_p1v.py)
P1M_CAVE = {
    0x355720: [0x51000e89, 0x35000049, 0xb90632df, 0xb94632c9, 0x17fd1bb6],
    0x355740: [0x350000b7, 0x52800030, 0x528000b1, 0x29004690, 0x17fcfe39,
               0xb9000288, 0x17fcfe37],
    0x355760: [0x35000057, 0x17fcfe3e, 0xb9000699, 0x17fcfe3c],
}
P1M_CODE = [(0x29c604, 0xb94632c9, 0x355720),   # ldr w9,[x22,#0x630] -> b cave (SKIP-B3)
            (0x295030, 0xb9000288, 0x355740),   # str w8,[x20]        -> b cave (QCR child0)
            (0x295058, 0xb9000699, 0x355760)]   # str w25,[x20,#4]    -> b cave (QCR +4)
P1M_CONTEXT = [(0x29c600, 0x9b095516), (0x29c608, 0x34000329), (0x29c66c, 0x11000694),
               (0x29c670, 0x7100229f), (0x295028, 0x52800068), (0x29502c, 0xb90013ff),
               (0x295034, 0xf95dd2a0), (0x295040, 0x9400b388), (0x295054, 0x1101f028),
               (0x29505c, 0x79001288), (0x295060, 0x2902da9f)]
PAGE_VSZ_OLD, PAGE_VSZ_NEW = 0xf7714, 0xf7800

P1N_CONTEXT = [(0x2b6de0, 0xa9bd53f3), (0x2b6df8, 0xf940ce93), (0x2b6e0c, 0xf9404280),
               (0x2b6e18, 0x913382c1), (0x2b6e20, 0x91334102), (0x2b6e24, 0xd63f0260),
               (0x2b6e28, 0xb94013e8), (0x2b6e30, 0xf940ce93), (0x2b6e34, 0x7100001f),
               (0x2b6e38, 0x1a88b149), (0x2b6e3c, 0x7100193f), (0x2b6e40, 0x1a898148),
               (0x2b6e44, 0xf9484289), (0x2b6e48, 0xb90013e8), (0x2b6e50, 0xb3400d09),
               (0x2b6e54, 0xf9084289)]

P1Q_CAVE_RVA = 0x355780
P1Q_CAVE_WORDS = [0x51000508, 0x32003d08, 0x11000508, 0xb9002a88, 0xd65f03c0]
P1Q_HOOK, P1Q_BL = 0x26316c, 0x9403c985
P1Q_CONTEXT = [(0x2630b0, 0xb9401ab8), (0x263100, 0xb9400a89), (0x263104, 0x367001a9),
               (0x263138, 0x52800009), (0x26313c, 0xf140071f), (0x263140, 0x540000e9),
               (0x263144, 0x52800009), (0x263148, 0x5282000a), (0x26314c, 0x11000529),
               (0x263150, 0x1ac92148), (0x263154, 0xeb28431f), (0x263158, 0x54ffffa8),
               (0x26315c, 0x52820008), (0x263160, 0xf900029a), (0x263164, 0x1ac92108),
               (0x263168, 0xf9004e9b), (0x26316c, 0xb9002a88), (0x263170, 0x11003139),
               (0x263174, 0xd2bf8008), (0x263178, 0xb9012a99), (0x263208, 0x32100128),
               (0x263230, 0x17ffffc5), (0x2633fc, 0xb9402a88), (0x263410, 0xb81b42c8),
               (0x263af8, 0xa8c47bfd), (0x263b10, 0xd65f03c0)]

# p1r: переписанный хвост эмиттера 0x1dfb8 (28 слов @0x1e014..0x1e080)
P1R_E_LO, P1R_E_HI = 0x1e014, 0x1e084
P1R_OLD_EMIT = [0xf949bce8, 0xb4000368, 0xf9496ceb, 0x1800036c, 0xf949b8ef, 0x9100100d,
                0xcb0b0008, 0x9342fd09, 0xb829596c, 0xf94d9ce8, 0xf9496cec, 0xb9400109,
                0xcb0c01aa, 0x9342fd48, 0x910011ad, 0x3202012b, 0xb828598b, 0xf9496cec,
                0x910011ae, 0x910011c0, 0xcb0c01a8, 0x9342fd09, 0xb829598f, 0xf9496ced,
                0xd360fde8, 0xcb0d01c9, 0x9342fd2a, 0xb82a59a8]
P1R_NEW_EMIT = [0x52900008, 0x72ae0268, 0xb8004408, 0x52800029, 0x72ae08c9, 0xb8004409,
                0x5280062a, 0xb800440a, 0xf949bce8, 0xb4000268, 0x1800028c, 0xf949b8ef,
                0xb800440c, 0xf94d9ce8, 0xb9400109, 0x3202012b, 0xb800440b, 0xb800440f,
                0xd360fde8, 0xb8004408] + [NOP] * 8
P1R_CONTEXT = {0x1dfb8: 0xaa0003e7, 0x1dfbc: 0xf9496ceb, 0x1dfc0: 0x1800064c,
               0x1e010: 0xb829599f, 0x1e084: 0xd65f03c0, 0x1e088: 0x70d38003,
               0x1e08c: 0x703e8003, 0x1e090: 0x52800180, 0x1e094: 0xd65f03c0,
               0x1c708: 0xa90aaff7, 0x1c70c: 0xf100013f, 0x1c710: 0x1a880156,
               0x1c764: 0x110022c8, 0x1c918: 0x940005a8, 0x1c910: 0x3400016a,
               0x1c8bc: 0x18002203, 0x1c940: 0xf9496eab, 0x1c950: 0xb8295963,
               0x1c6ec: 0xf949bea9, 0x1ccfc: 0x70df0001, 0x1cd00: 0x70268000}

# p1v: CM3_CFG=0x4052 перед снятием сброса CM3; пещера 0x3557a0 (сдвинута с 0x355780 из p1o)
P1V_HOOK, P1V_OLD_HOOK, P1V_NEW_HOOK = 0x2bca18, 0xb900013f, 0x14026362
P1V_CAVE_RVA = 0x3557a0
P1V_CAVE_WORDS = [0x52880a48, 0xb900b528, 0xb900013f, 0x17fd9c9c]
P1V_FREE_LO, P1V_FREE_HI = 0x355794, 0x355800
P1V_CONTEXT = {0x2bc69c: 0xaa0003f4, 0x2bc9c4: 0xb9464aa8, 0x2bc9d0: 0x340001e9,
               0x2bca04: 0x97f54fc7, 0x2bca08: 0x17ffffe9, 0x2bca0c: 0xf9400e88,
               0x2bca10: 0x5280000a, 0x2bca14: 0x91407909, 0x2bca1c: 0xb9513a88,
               0x2bca20: 0x18003769, 0x2bca24: 0x6b09011f, 0x2bca28: 0x54000080,
               0x2bca2c: 0x18003729, 0x2bca30: 0x6b09011f, 0x2bca34: 0x54000041,
               0x2bca38: 0x5280002a, 0x2bca3c: 0x180036c8, 0x2bca40: 0x7100015f,
               0x2bca44: 0x52802018, 0x2bca48: 0x1a880315, 0x2bca4c: 0xf9400e88,
               0x2bca50: 0x52800013, 0x2bca54: 0xd0fff479, 0x2bca58: 0x1800361a,
               0x2bca5c: 0x91407916, 0x2bca60: 0xb94072c8,
               0x2b6820: 0xaa0003f4, 0x2b68c8: 0x91407908, 0x2b68cc: 0xb940b509,
               0x2b68d0: 0xb90017e9, 0x2b68d4: 0xf9400e89, 0x2b68d8: 0xb94017e8,
               0x2b68dc: 0x9140792a, 0x2b68e0: 0x3217010b, 0x2b68e4: 0xb900b54b,
               0x2b4bfc: 0xaa0003f5, 0x2b4e08: 0xaa1503e0, 0x2b4e0c: 0x94001e1d,
               0x2b54cc: 0xaa1503e0, 0x2b54d0: 0x940004ce}

# p1s/p1t (резерв, от p1r): переписанное НАЧАЛО эмиттера
P1S_OLD_PRE = [0xaa0003e7, 0xf9496ceb, 0x1800064c, 0x9100102d, 0x910011ae, 0xcb0b0028,
               0x9342fd09, 0xb829596c, 0xf9496cec, 0xcb0c01a8, 0x9342fd09, 0xb8295982,
               0xf9496ced, 0xd360fc48, 0xcb0d01c9, 0x9342fd2a, 0xb82a59a8, 0xf9496cec,
               0x910011ce, 0x910011c0, 0xcb0c01c8, 0x9342fd09, 0xb829599f]
P1S_NEW_PRE = [0xaa0003e7, 0xaa0103e0, 0x52810028, 0x72a81768, 0xb8004408, 0x529fffe9,
               0x72a000e9, 0xb8004409, 0x5290000a, 0x72ae04ca, 0xb800440a, 0x1800052c,
               0xb800440c, 0xb8004402, 0xd360fc48, 0xb8004408, 0xb800441f] + [NOP] * 6
P1T_OLD_REGION = P1S_OLD_PRE + P1R_NEW_EMIT[:3]      # 26 слов @0x1dfb8..0x1e01c
P1T_NEW_PRE = [0xaa0003e7, 0xaa0103e0, 0x52900008, 0x72ae0268, 0xb8004408, 0x180005ec,
               0xb800440c, 0xb8004402, 0xd360fc49, 0xb8004409, 0xb800441f, 0xb8004408,
               0x5290000a, 0x72ae04ca, 0xb800440a, 0x5290006b, 0x72ae086b, 0xb800440b,
               0x52a0008b, 0xb800440b, 0xb800441f, 0xb800441f] + [NOP] * 4


# ---------------------------------------------------------------------------
# Стадии
# ---------------------------------------------------------------------------
def st_v2a(h, gmu, sqe):
    # patch_qcdxkm_v2.py: семейство 0x71 (A690) в поле +0x1198
    put_word(h, 0x2aee94, 0xa9402588, 0xf2800e28, 'movk x8,#0x71', 'PAGE')
    put_word(h, 0x2aee98, 0xf940098a, 0xf2a00008, 'movk x8,#0,lsl#16', 'PAGE')


def st_v2d(h, gmu, sqe):
    # patch_qcdxkm_v2d.py: обход WinSec
    put_word(h, 0x29b008, 0x1400002e, 0x14000002, 'b 0x29b0c0 -> b 0x29b010', 'PAGE')
    put_word(h, 0x29b014, 0xb8286a95, NOP, 'str w21,[x20,x8] -> nop', 'PAGE')


def st_v2e(h, gmu, sqe):
    # patch_qcdxkm_v2e_cleanup.py: guard cleanup 2c1370 при display+0xf10==0
    for rva, old, new in [
            (0x2c13a0, 0x52801d85, 0x14000007),
            (0x2c13a4, 0x52801d64, 0xf9478aa8),
            (0x2c13a8, 0x52801d43, 0x52800017),
            (0x2c13ac, 0x52801d22, 0xb40014a8),
            (0x2c13b0, 0x52801d01, 0x52800661),
            (0x2c13b4, 0x52810e00, 0x14000052),
            (0x2c14f8, 0x52800661, 0x17ffffab)]:
        put_word(h, rva, old, new, 'v2e detour', 'PAGE')


def st_v2g(h, gmu, sqe):
    # скрипта нет; таблица B: MDP major6 -> таблица minor2 (сверено с эталоном v2g)
    put_word(h, 0xacb88, 0x52800033, 0x52800053, 'mov w19,#1 -> #2', '.text')


def st_v2h(h, gmu, sqe):
    # patch_qcdxkm_v2h.py --event-only: guard KeSetEvent(ctx+0x1430)
    for rva, old, new in [
            (0x2b9a7c, 0x52808cc5, 0x14000033),
            (0x2b9a80, 0x52808ca4, 0xf94a1e88),
            (0x2b9a84, 0x52808c83, 0xb4000628),
            (0x2b9a88, 0x52808c62, 0xd2828608),
            (0x2b9a8c, 0x52808c41, 0x14000029),
            (0x2b9b2c, 0xd2828608, 0x17ffffd5)]:
        put_word(h, rva, old, new, 'v2h event guard', 'PAGE')


def st_v2i(h, gmu, sqe):
    # patch_qcdxkm_v2i.py: не будить RSC на холодном старте (PAGE RVA 0x2bc214)
    put_word(h, 0x2bc214, 0xb915cc0c, NOP, 'str w12,[x0,#0x15cc] -> nop', 'PAGE')


def st_v2j(h, gmu, sqe):
    # patch_qcdxkm_v2j.py: зануляющий аллокатор вместо ExAllocatePoolWithTag
    new = 0x94000000 | (((0x9c20 - 0x2c8010) // 4) & 0x3ffffff)
    gate(new == 0x97f50704, 'v2j: код bl не сошёлся')
    put_word(h, 0x2c8010, 0xd63f0100, new, 'blr x8 -> bl 0x9c20', 'PAGE')


def st_v2k(h, gmu, sqe):
    # patch_gmu_family57.py: пара размеров GMU-региона
    for rva in (0x29b614, 0x29b6a4):
        put_word(h, rva, 0x9a881122, 0xaa0903e2, 'csel x2,x9,x8,ne -> mov x2,x9', 'PAGE')


def st_v2l(h, gmu, sqe):
    # patch_v2l.py: GMU a650 в слот family 0x71 + длина + chipid 0x06050200
    put_word(h, 0x2bc938, 0x2a0b1109, 0x5280400c, 'mov w12,#0x200', 'PAGE')
    put_word(h, 0x2bc940, 0x53185d2c, 0x72a0c0ac, 'movk w12,#0x605,lsl#16', 'PAGE')
    ndw = len(gmu) // 4
    put_word(h, GMU_LEN_RVA, 0x52865db7, 0x52800000 | (ndw << 5) | 23,
             'mov w23,#0x32ed -> #%#x' % ndw, 'PAGE')
    pe = PE(h)
    name, off = pe.off(GMU_SLOT_RVA, GMU_SLOT_DW * 4)
    gate(name == '.rdata', 'GMU слот не в .rdata')
    h[off:off + GMU_SLOT_DW * 4] = gmu + b'\0' * (GMU_SLOT_DW * 4 - len(gmu))


def st_v2m(h, gmu, sqe):
    # patch_v2m.py: CM3 GMU в reset до FW
    put_word(h, 0x2bc6b8, 0xb903c137, 0xb9000137, 'str w23,[x9,#0x3c0] -> [x9]', 'PAGE')


def st_s3(h, gmu, sqe):
    # build_s3.py: s1/s2 идемпотентны (уже в v2m); s3 = образ A SQE <- a650_sqe.fw[4:]
    pe = PE(h)
    gate(pe.word(GMU_LEN_RVA) == 0x52851277, 's3: длина GMU не 0x2893 (v2m не тот)')
    _, goff = pe.off(GMU_SLOT_RVA, GMU_SLOT_DW * 4)
    gate(bytes(h[goff:goff + len(gmu)]) == gmu, 's3: слот GMU != a650_gmu.bin')
    gate(bytes(h[goff + len(gmu):goff + GMU_SLOT_DW * 4]) == b'\0' * (GMU_SLOT_DW * 4 - len(gmu)),
         's3: хвост слота GMU не нулевой')
    gate(pe.word(0x2bc938) == 0x5280400c and pe.word(0x2bc940) == 0x72a0c0ac,
         's3: chipid650 не применён')
    _, soff = pe.off(SQE_SLOT_RVA, SQE_SLOT_LEN)
    gate(bytes(h[soff:soff + 8]) == SQE_WRAP, 's3: обёртка слота SQE неожиданная')
    gate(pe.word(0x2b57e4) == 0x5284dbc9, 's3: константа длины SQE 0x26de неожиданная')
    img = sqe[4:]
    imga_len = 0x7C18
    gate(len(img) <= imga_len, 's3: a650_sqe.fw[4:] не влезает в регион образа A')
    name, aoff = pe.off(SQE_SLOT_RVA + 8, imga_len)
    gate(name == '.data', 'SQE слот не в .data')
    h[aoff:aoff + imga_len] = img + b'\0' * (imga_len - len(img))
    gate(bytes(h[soff:soff + 8]) == SQE_WRAP, 's3: обёртка изменилась')


def st_s4a(h, gmu, sqe):
    # d6-gpu-s4/tools/patch.py: пропуск str w8,[x19,#0x1130] на отказе
    put_word(h, 0x2b5594, 0x14000008, 0x14000009, 'b 0x2b55b4 -> b 0x2b55b8', 'PAGE')


def st_p1b(h, gmu, sqe):
    # patch_me_init.py: ME_INIT как kgsl A650 + снятие подписи (secdir=0, усечение)
    pe = PE(h)
    gate(len(h) == 0x2c7260, 'p1b: размер базы %#x != 0x2c7260' % len(h))
    gate(pe.cks_off == 0x150 and pe.sec_dir_off == 0x1a0, 'p1b: неожиданные смещения заголовка')
    cert_off, cert_size = struct.unpack_from('<II', h, pe.sec_dir_off)
    last_end = max(s['raw'] + s['rsz'] for s in pe.secs)
    gate((cert_off, cert_size) == (0x2c5400, 0x1e60), 'p1b: сертификат не (0x2c5400,0x1e60)')
    gate(cert_off == last_end and cert_off + cert_size == len(h),
         'p1b: сертификат не хвостовой overlay')
    put_word(h, 0x2b9818, 0x70c8800c, 0x70c8000b, 'E1 литерал ME_INIT', 'PAGE')
    put_word(h, 0x2b96c8, 0x5280adeb, 0x52802deb, 'E2 mov w11,#0x56f -> #0x16f', 'PAGE')
    put_word(h, 0x2b97f8, 0x910011c0, 0x910001c0, 'E3 add x0,x14,#4 -> #0', 'PAGE')
    h[pe.sec_dir_off:pe.sec_dir_off + 8] = b'\0' * 8
    del h[0x2c5400:]


def st_p1c(h, gmu, sqe):
    # build_p1c.py: SQE слот = fw[4:] с начала слота (обёртка снята).
    # ВНИМАНИЕ: исходный скрипт гейтовал и подписанный p1b, но базой брал UNSIGNED
    # (base = rd(P1B_UNS)); байтовые правки применимы к unsigned - сверено с эталоном.
    pe = PE(h)
    name, off = pe.off(SQE_SLOT_RVA, SQE_SLOT_LEN)
    gate(name == '.data' and off == 0x19bd80, 'p1c: слот SQE не по адресу')
    gate(bytes(h[off:off + 8]) == SQE_WRAP, 'p1c: обёртка слота неожиданная')
    img = sqe[4:]
    gate(bytes(h[off + 8:off + 8 + len(img)]) == img, 'p1c: slot[8:] != fw[4:] (s3 не тот)')
    h[off:off + SQE_SLOT_LEN] = img + b'\0' * (SQE_SLOT_LEN - len(img))


def st_p1e(h, gmu, sqe):
    # скрипта нет; таблица B (боковая от p1c): chip id -> таблица B
    put_word(h, 0x2bb0b4, 0x00650001, 0x0065a001, 'литерал chipid (из p1e)', 'PAGE')


def st_p1g(h, gmu, sqe):
    # скрипта нет; таблица B: CP_CHICKEN_DBG=0 (сверено с эталоном p1g)
    put_word(h, 0x2b42a4, 0xb9210509, 0xb921051f, 'str w9,[x8,#0x2104] -> str wzr', 'PAGE')


def st_p1h(h, gmu, sqe):
    # build_p1h.py: байт 0x2270b5 из p1e (литерал 0x2bb0b4)
    put_word(h, 0x2bb0b4, 0x00650001, 0x0065a001, 'литерал chipid (перенос из p1e)', 'PAGE')


def st_p1i(h, gmu, sqe):
    # build_p1i.py: CP_PROTECT_CNTL=0
    put_word(h, 0x2b5434, 0x52800169, 0x52800009, 'mov w9,#0xb -> #0', 'PAGE')


def st_p1j(h, gmu, sqe):
    # build_p1j.py: SupportsCacheCoherency=0 (RVA в PAGE, не .text)
    put_word(h, 0x261820, 0x34000040, NOP, 'cbz w0,+8 -> nop', 'PAGE')


def st_p1k(h, gmu, sqe):
    # build_p1k.py: INTF index 3 (второй DSI) в major6-наборе MDP6
    put_word(h, 0xcefa8, 0xa9027d3f, 0x8b0600ca, 'stp xzr,xzr -> add x10,x6,x6', '.text')
    put_word(h, 0xcefac, 0xf900193f, 0xf9000d2a, 'str xzr,[x9,#0x30] -> str x10,[x9,#0x18]', '.text')
    put_word(h, 0xcf114, 0x2906b80e, 0x2906b807, 'stp w14,w14 -> stp w7,w14 (INTF 2->3)', '.text')


def st_p1l(h, gmu, sqe):
    # build_p1l.py: второй LM дисплею + UBWC как в Android
    for rva, old, new in [(0xc9268, 0x54000061, NOP), (0xad590, 0x54000061, NOP),
                          (0xcf30c, 0xb9030c2e, 0xb9030c25), (0xcf310, 0xb9031025, 0xb903102f)]:
        put_word(h, rva, old, new, 'p1l UBWC', '.text')
    put_bytes(h, 0x1b6ee0, bytes(16), struct.pack('<4I', 1, 2, 2, 2), '2-й LM дисплею', '.data')
    put_bytes(h, 0x191a10, bytes(4), struct.pack('<I', 3), 'INTF второго пути', '.rdata')


def st_p1m(h, gmu, sqe):
    # build_p1m.py: SKIP-B3 + QCR-подмена, пещеры в хвосте PAGE, VirtualSize += 0xec
    pe = PE(h)
    page = pe.sec('PAGE')
    gate(page['vsz'] == PAGE_VSZ_OLD and page['rsz'] >= PAGE_VSZ_NEW,
         'p1m: PAGE vsz/rsz не (%#x,%#x)' % (PAGE_VSZ_OLD, PAGE_VSZ_NEW))
    nxt = min(s['va'] for s in pe.secs if s['va'] > page['va'])
    gate(page['va'] + PAGE_VSZ_NEW <= nxt, 'p1m: PAGE end перекрывает следующую секцию')
    check_zero_tail(pe, page['va'] + PAGE_VSZ_OLD, page['va'] + PAGE_VSZ_NEW)
    check_words(pe, P1M_CONTEXT, 'PAGE')
    touched = [r for r, _, _ in P1M_CODE] + [r for base, ws in P1M_CAVE.items()
                                             for r in range(base, base + 4 * len(ws), 4)]
    check_reloc_clear(pe, touched)
    for rva, old, cave in P1M_CODE:
        put_word(h, rva, old, B(rva, cave), 'детур в пещеру %#x' % cave, 'PAGE')
    for base, ws in P1M_CAVE.items():
        for k, w in enumerate(ws):
            put_word(h, base + 4 * k, 0, w, 'пещера p1m', 'PAGE', raw=True)
    struct.pack_into('<I', h, page['hdr'] + 8, PAGE_VSZ_NEW)


def st_p1n(h, gmu, sqe):
    # build_p1n.py: IFPC выкл. (умолчание A6x\SleepMode 3 -> 0)
    pe = PE(h)
    check_words(pe, P1N_CONTEXT, 'PAGE')
    check_reloc_clear(pe, [0x2b6e2c])
    put_word(h, 0x2b6e2c, 0x5280006a, 0x5280000a, 'mov w10,#3 -> #0', 'PAGE')


def st_p1q(h, gmu, sqe):
    # build_p1q.py: Alignment >= 64 КиБ (H64/CCU), bl в пещеру 0x355780
    pe = PE(h)
    page = pe.sec('PAGE')
    gate((page['va'], page['raw'], page['vsz'], page['rsz']) ==
         (0x25e000, 0x1ca000, PAGE_VSZ_NEW, PAGE_VSZ_NEW), 'p1q: раскладка PAGE не та')
    check_zero_tail(pe, 0x355770, page['va'] + page['vsz'])
    check_words(pe, P1Q_CONTEXT, 'PAGE')
    check_reloc_clear(pe, [P1Q_HOOK] + [P1Q_CAVE_RVA + 4 * k for k in range(5)])
    put_word(h, P1Q_HOOK, 0xb9002a88, BL(P1Q_HOOK, P1Q_CAVE_RVA), 'str w8,[x20,#0x28] -> bl cave', 'PAGE')
    gate(BL(P1Q_HOOK, P1Q_CAVE_RVA) == P1Q_BL, 'p1q: код bl != 0x9403c985')
    for k, w in enumerate(P1Q_CAVE_WORDS):
        put_word(h, P1Q_CAVE_RVA + 4 * k, 0, w, 'пещера p1q', 'PAGE')


def st_p1r(h, gmu, sqe):
    # build_p1r.py: WAIT_FOR_ME + CACHE_INVALIDATE после смены корня; резерв +3 слова
    pe = PE(h)
    check_words(pe, list(P1R_CONTEXT.items()))
    for k, w in enumerate(P1R_OLD_EMIT):
        rva = P1R_E_LO + 4 * k
        name, off = pe.off(rva, 4)
        gate(name == '.text' and off == rva - 0x1a00, 'p1r: эмиттер не в .text по RVA-0x1a00')
        gate(struct.unpack_from('<I', h, off)[0] == w, 'p1r: старое слово эмиттера @%#x' % rva)
    for rva, old in ((0x1c6fc, 0x110026ca), (0x1c704, 0x110036c8)):
        gate(pe.word(rva) == old, 'p1r: старый резерв @%#x' % rva)
    check_reloc_clear(pe, list(range(P1R_E_LO, P1R_E_HI, 4)) + [0x1c6fc, 0x1c704])
    for k, w in enumerate(P1R_NEW_EMIT):
        put_word(h, P1R_E_LO + 4 * k, P1R_OLD_EMIT[k], w, 'эмиттер p1r', '.text')
    put_word(h, 0x1c6fc, 0x110026ca, 0x110032ca, 'резерв +9 -> +12', '.text')
    put_word(h, 0x1c704, 0x110036c8, 0x110042c8, 'резерв +13 -> +16', '.text')


def st_p1v(h, gmu, sqe):
    # build_p1v.py: CM3_CFG=0x4052 перед снятием сброса CM3; пещера 0x3557a0
    pe = PE(h)
    page = pe.sec('PAGE')
    gate((page['va'], page['raw'], page['vsz']) == (0x25e000, 0x1ca000, PAGE_VSZ_NEW),
         'p1v: раскладка PAGE не та')
    check_words(pe, list(P1V_CONTEXT.items()), 'PAGE')
    gate([pe.word(r) for r in (0x2bd10c, 0x2bd110, 0x2bd114, 0x2bd118)] ==
         [0x00500276, 0x0050026a, 0xbabeface, 0x000186a0], 'p1v: литералы chipid не те')
    # прежние правки на месте (earlier_patches_ok из build_p1v.py)
    for base, ws in P1M_CAVE.items():
        for k, w in enumerate(ws):
            gate(pe.word(base + 4 * k) == w, 'p1v: блок p1m изменён @%#x' % (base + 4 * k))
    for r in (0x355734, 0x355738, 0x35573c, 0x35575c, 0x355770, 0x355774, 0x355778, 0x35577c):
        gate(pe.word(r) == 0, 'p1v: зазор p1m не нулевой @%#x' % r)
    for k, w in enumerate(P1Q_CAVE_WORDS):
        gate(pe.word(P1Q_CAVE_RVA + 4 * k) == w, 'p1v: пещера p1q изменена')
    gate(pe.word(P1Q_HOOK) == P1Q_BL, 'p1v: bl p1q изменён')
    check_zero_tail(pe, P1V_FREE_LO, P1V_FREE_HI)
    check_reloc_clear(pe, [P1V_HOOK] + [P1V_CAVE_RVA + 4 * k for k in range(4)])
    put_word(h, P1V_HOOK, P1V_OLD_HOOK, B(P1V_HOOK, P1V_CAVE_RVA), 'str wzr,[x9] -> b cave', 'PAGE')
    gate(B(P1V_HOOK, P1V_CAVE_RVA) == P1V_NEW_HOOK, 'p1v: код b != 0x14026362')
    for k, w in enumerate(P1V_CAVE_WORDS):
        put_word(h, P1V_CAVE_RVA + 4 * k, 0, w, 'пещера p1v', 'PAGE')


def st_p1s(h, gmu, sqe):
    # build_p1s.py (резерв): HLSQ_INVALIDATE_CMD + WFI ПЕРЕД SMMU_TABLE_UPDATE
    pe = PE(h)
    for k, w in enumerate(P1S_OLD_PRE):
        gate(pe.word(0x1dfb8 + 4 * k) == w, 'p1s: старое слово начала эмиттера @%#x' % (0x1dfb8 + 4 * k))
    for k, w in enumerate(P1R_NEW_EMIT):
        gate(pe.word(P1R_E_LO + 4 * k) == w, 'p1s: хвост p1r изменён @%#x' % (P1R_E_LO + 4 * k))
    check_reloc_clear(pe, list(range(0x1dfb8, 0x1e014, 4)) + [0x1c6fc, 0x1c704])
    for k, w in enumerate(P1S_NEW_PRE):
        put_word(h, 0x1dfb8 + 4 * k, P1S_OLD_PRE[k], w, 'начало эмиттера p1s', '.text')
    put_word(h, 0x1c6fc, 0x110032ca, 0x11003eca, 'резерв +12 -> +15', '.text')
    put_word(h, 0x1c704, 0x110042c8, 0x11004ec8, 'резерв +16 -> +19', '.text')


def st_p1t(h, gmu, sqe):
    # build_p1t.py (резерв): последовательность kgsl WFM/SMMU/WFM/WFI/SET_DRAW_STATE
    pe = PE(h)
    for k, w in enumerate(P1T_OLD_REGION):
        gate(pe.word(0x1dfb8 + 4 * k) == w, 'p1t: старое слово @%#x' % (0x1dfb8 + 4 * k))
    for k, w in enumerate(P1R_NEW_EMIT[3:]):
        gate(pe.word(0x1e020 + 4 * k) == w, 'p1t: хвост p1r изменён @%#x' % (0x1e020 + 4 * k))
    check_reloc_clear(pe, list(range(0x1dfb8, 0x1e020, 4)) + [0x1c6fc, 0x1c704, 0x1dfa4, 0x1dfa8])
    for k, w in enumerate(P1T_NEW_PRE):
        put_word(h, 0x1dfb8 + 4 * k, P1T_OLD_REGION[k], w, 'начало эмиттера p1t', '.text')
    put_word(h, 0x1c6fc, 0x110032ca, 0x11004aca, 'резерв +12 -> +18', '.text')
    put_word(h, 0x1c704, 0x110042c8, 0x11005ac8, 'резерв +16 -> +22', '.text')
    put_word(h, 0x1dfa4, 0x5280008a, 0x5280014a, 'бюджет D 4 -> 10', '.text')
    put_word(h, 0x1dfa8, 0x52800109, 0x528001c9, 'бюджет D 8 -> 14', '.text')


STAGE_FN = {'v2a': st_v2a, 'v2d': st_v2d, 'v2e': st_v2e, 'v2g': st_v2g, 'v2h': st_v2h,
            'v2i': st_v2i, 'v2j': st_v2j, 'v2k': st_v2k, 'v2l': st_v2l, 'v2m': st_v2m,
            's3': st_s3, 's4a': st_s4a, 'p1b': st_p1b, 'p1c': st_p1c, 'p1e': st_p1e,
            'p1g': st_p1g, 'p1h': st_p1h, 'p1i': st_p1i, 'p1j': st_p1j, 'p1k': st_p1k,
            'p1l': st_p1l, 'p1m': st_p1m, 'p1n': st_p1n, 'p1q': st_p1q, 'p1r': st_p1r,
            'p1s': st_p1s, 'p1t': st_p1t, 'p1v': st_p1v}


# ---------------------------------------------------------------------------
# Сверка с эталоном / дифф
# ---------------------------------------------------------------------------
def find_ref(stage, verify_dirs):
    name = REF_NAMES[stage]
    for d in verify_dirs:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def byte_diff_report(got, ref, pe, limit=40):
    lines = []
    n = min(len(got), len(ref))
    diffs = [i for i in range(n) if got[i] != ref[i]]
    if len(got) != len(ref):
        lines.append('  размер: получилось %d (%#x), эталон %d (%#x)'
                     % (len(got), len(got), len(ref), len(ref)))
    words = sorted(set(i & ~3 for i in diffs))
    lines.append('  различающихся байт: %d в %d dword (первые %d):'
                 % (len(diffs), len(words), min(limit, len(words))))
    for w in words[:limit]:
        try:
            rva, secname = pe.off_rva_of(w)
            rva_s = 'RVA %#x (%s)' % (rva, secname)
        except Exception:
            rva_s = 'вне секций'
        lines.append('  файл %#x [%s]: эталон %08x, получилось %08x'
                     % (w, rva_s, struct.unpack_from('<I', ref, w)[0],
                        struct.unpack_from('<I', got, w)[0]))
    return '\n'.join(lines)


def _off_rva_of(self, foff):
    for s in self.secs:
        if s['raw'] <= foff < s['raw'] + s['rsz']:
            return s['va'] + foff - s['raw'], s['name']
    raise GateError('file offset %#x вне секций' % foff)


PE.off_rva_of = _off_rva_of


# ---------------------------------------------------------------------------
# Прогон цепочки
# ---------------------------------------------------------------------------
def run_chain(orig, gmu, sqe, stop_at, verify_dirs, log=print):
    gate(len(orig) == ORIG_SIZE, 'оригинал: размер %d != %d' % (len(orig), ORIG_SIZE))
    gate(sha1(orig) == ORIG_SHA1, 'оригинал: sha1 %s != %s' % (sha1(orig), ORIG_SHA1))
    gate(sha256(orig) == ORIG_SHA256, 'оригинал: sha256 не совпал')
    pe = PE(orig)
    gate(pe.stored_checksum() == ORIG_CHECKSUM == pe.calc_checksum(),
         'оригинал: PE checksum %#x != %#x' % (pe.stored_checksum(), ORIG_CHECKSUM))
    gate(len(gmu) == GMU_SIZE and sha1(gmu) == GMU_SHA1, 'a650_gmu.bin: sha1/размер не совпали')
    gate(len(gmu) % 4 == 0 and len(gmu) <= GMU_SLOT_DW * 4, 'a650_gmu.bin: размер не кратен 4 / велик')
    gate(len(sqe) == SQE_SIZE and sha1(sqe) == SQE_SHA1, 'a650_sqe.fw: sha1/размер не совпали')
    log('вход: orig sha1 %s OK; gmu/sqe sha1 OK' % ORIG_SHA1)

    if stop_at in BRANCHES:
        base = BRANCHES[stop_at]
        stages = MAIN_CHAIN[:MAIN_CHAIN.index(base) + 1] + [stop_at]
    else:
        gate(stop_at in MAIN_CHAIN, 'неизвестная стадия --stop-at: ' + stop_at)
        stages = MAIN_CHAIN[:MAIN_CHAIN.index(stop_at) + 1]

    h = bytearray(orig)
    results = []
    for name in stages:
        pe = PE(h)
        gate(pe.stored_checksum() == pe.calc_checksum(),
             '%s: входной PE checksum %#x != calc %#x'
             % (name, pe.stored_checksum(), pe.calc_checksum()))
        if name in SRC_SHA256:
            gate(sha256(h) == SRC_SHA256[name],
                 '%s: sha256 базы не совпал с гейтом исходного скрипта' % name)
        STAGE_FN[name](h, gmu, sqe)
        fix_checksum(h)
        got = sha1(h)
        exp = EXPECTED_SHA1[name]
        ref_path = find_ref(name, verify_dirs)
        ref = open(ref_path, 'rb').read() if ref_path else None
        if ref is not None:
            gate(sha1(ref) == exp, '%s: файл-эталон %s имеет sha1 %s != ожидаемый %s'
                 % (name, ref_path, sha1(ref), exp))
        if got != exp:
            msg = ('СТАДИЯ %s НЕ ВОСПРОИЗВЕДЕНА: sha1 %s != эталон %s' % (name, got, exp))
            if ref is not None:
                msg += '\nбайтовый дифф к эталону:\n' + byte_diff_report(bytes(h), ref, PE(h))
            raise GateError(msg)
        if ref is not None:
            gate(bytes(h) == ref, '%s: sha1 совпал, но байты отличаются от эталона (коллизия?)' % name)
        pe2 = PE(h)
        gate(pe2.stored_checksum() == pe2.calc_checksum(), '%s: выходной checksum невалиден' % name)
        results.append((name, got, exp, ref_path))
        log('%-4s OK  sha1 %s  checksum %#010x  %s'
            % (name, got, pe2.stored_checksum(),
               ('эталон ' + os.path.basename(ref_path)) if ref_path else '(гейт по таблице sha1)'))
    return bytes(h), results


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description='единый патчер qcdxkm8250 orig -> p1v (unsigned, stdlib)')
    ap.add_argument('--orig', required=True, help='вендорский qcdxkm8250.sys (kona)')
    ap.add_argument('--gmu', required=True, help='a650_gmu.bin')
    ap.add_argument('--sqe', required=True, help='a650_sqe.fw')
    ap.add_argument('--out', required=True, help='выходной .sys (unsigned)')
    ap.add_argument('--stop-at', default='p1v',
                    choices=MAIN_CHAIN + sorted(BRANCHES),
                    help='остановиться на стадии (по умолчанию p1v; p1e/p1s/p1t - боковые/резерв)')
    ap.add_argument('--verify-dir', action='append', default=[],
                    help='каталог с unsigned-эталонами (можно повторять); побайтная сверка каждой стадии')
    a = ap.parse_args(argv)

    try:
        orig = open(a.orig, 'rb').read()
        gmu = open(a.gmu, 'rb').read()
        sqe = open(a.sqe, 'rb').read()
        out, results = run_chain(orig, gmu, sqe, a.stop_at, a.verify_dir)
    except GateError as e:
        print('ОСТАНОВКА (гейт не пройден): %s' % e, file=sys.stderr)
        return 2
    except OSError as e:
        print('ОСТАНОВКА (файловая ошибка): %s' % e, file=sys.stderr)
        return 2

    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(a.out, 'wb') as f:
        f.write(out)
    print('записан %s (%d байт), стадия %s, sha1 %s' % (a.out, len(out), a.stop_at, sha1(out)))
    print('UNSIGNED: подпись/установка/публикация не выполнялись.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
