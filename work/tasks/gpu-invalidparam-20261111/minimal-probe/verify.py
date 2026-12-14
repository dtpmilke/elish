#!/usr/bin/env python3
"""verify.py - офлайн-проверка minimal-probe observe.kd. НЕ проверяет kd-парсер и не запускает kd.

Проверяет:
 1. sha1 бинарника qcdxkm8250-s4a-p1c.sys == 52ad1a141e7b3409f662d7148b90b241e48d2328.
 2. PE section mapping: каждая qcdx-точка (RVA 0x1d13c/0x1d198/0x1d1b4) лежит внутри
    секции .text (VirtualAddress=0x2000, PointerToRawData=0x600) по заголовкам PE.
 3. Точный opcode каждой точки, прочитанный из бинарника по file offset:
    0x1d13c = 97ffcdf9 (bl), 0x1d198 = 97ffcde2 (bl), 0x1d1b4 = d65f03c0 (ret).
    Дополнительно сверка со строками trace/full.disasm.txt.
 4. observe.kd содержит РОВНО утверждённые строки команд; нет write/управляющих команд
    (ed/eb/ea, ba, bc, sxd, bu без символа-запрета нет - bu вообще отсутствует, .reboot, sleep и т.п.).
"""
import hashlib
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
TASK = os.path.dirname(ROOT)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(TASK)))
SYS = os.path.join(REPO, "work", "dev", "signed", "qcdxkm8250-s4a-p1c.sys")
DIS = os.path.join(TASK, "trace", "full.disasm.txt")
KD = os.path.join(ROOT, "observe.kd")

EXPECTED_SHA1 = "52ad1a141e7b3409f662d7148b90b241e48d2328"
POINTS = {0x1D13C: 0x97FFCDF9, 0x1D198: 0x97FFCDE2, 0x1D1B4: 0xD65F03C0}
TEXT_RVA, TEXT_RAW = 0x2000, 0x600

ALLOWED_ACTIONS = ['.echo [DDI-RET]; r; g', '.echo [FIRST-TIMEOUT]; r; g',
                   '.echo [SECOND-TIMEOUT]; r; g', '.echo [IDLE-RET]; r; g']
EXPECTED_BP = ['bp dxgkrnl!DpiFdoStartAdapter+0x900 "%s"' % ALLOWED_ACTIONS[0],
               'bp qcdxkm8250+0x1d13c "%s"' % ALLOWED_ACTIONS[1],
               'bp qcdxkm8250+0x1d198 "%s"' % ALLOWED_ACTIONS[2],
               'bp qcdxkm8250+0x1d1b4 "%s"' % ALLOWED_ACTIONS[3], 'bl']
BANNED = re.compile(r'(?i)\b(e[bdafquwz]\b|ba\s|bc\b|sxd|sx[eid]|\.reboot|\.restart|!for_each|wt\b|pt?\b)')

fails = []


def ok(name, cond, detail=""):
    print(("PASS" if cond else "FAIL"), "-", name, ("| " + detail if detail else ""))
    if not cond:
        fails.append(name)


# 1. sha1
h = hashlib.sha1(open(SYS, "rb").read()).hexdigest()
ok("sha1 бинарника", h == EXPECTED_SHA1, h)
blob = open(SYS, "rb").read()

# 2. PE parsing
e_lfanew = struct.unpack_from("<I", blob, 0x3C)[0]
assert blob[e_lfanew:e_lfanew + 4] == b"PE\0\0"
coff = e_lfanew + 4
nsec = struct.unpack_from("<H", blob, coff + 2)[0]
optsz = struct.unpack_from("<H", blob, coff + 16)[0]
opt = coff + 20
magic = struct.unpack_from("<H", blob, opt)[0]
assert magic == 0x20B, "not PE32+"
image_base = struct.unpack_from("<Q", blob, opt + 24)[0]
ok("ImageBase == 0x140000000", image_base == 0x140000000, hex(image_base))
secs = {}
for i in range(nsec):
    s = opt + optsz + 40 * i
    name = blob[s:s + 8].rstrip(b"\0").decode("ascii", "replace")
    vsz, va, rawsz, raw = struct.unpack_from("<IIII", blob, s + 8)
    secs[name] = (va, vsz, raw, rawsz)
print("   секции:", {k: hex(v[0]) for k, v in secs.items()})
va, vsz, raw, rawsz = secs[".text"]
ok(".text RVA=0x2000 raw=0x600", va == TEXT_RVA and raw == TEXT_RAW,
   "VA=%#x raw=%#x" % (va, raw))
for rva in POINTS:
    in_text = va <= rva < va + max(vsz, rawsz)
    ok("RVA %#x внутри .text" % rva, in_text, "file_off=%#x" % (rva - va + raw))

# 3. opcodes из бинарника
for rva, want in POINTS.items():
    off = rva - va + raw
    got = struct.unpack_from("<I", blob, off)[0]
    ok("opcode @%#x == %08x" % (rva, want), got == want, "file %#x -> %08x" % (off, got))

# 3b. сверка с дизасмом
dis = open(DIS, encoding="utf-8", errors="replace").read()
for rva, want in POINTS.items():
    m = re.search(r"^140%06x:\s+([0-9a-f]{8})" % rva, dis, re.M)
    ok("дизасм @140%06x совпадает" % rva, bool(m) and int(m.group(1), 16) == want,
       m.group(0) if m else "строка не найдена")

# 4. observe.kd - ровно утверждённые строки
lines = [l.strip() for l in open(KD, encoding="utf-8").read().splitlines()]
cmds = [l for l in lines if l and not l.startswith("#")]
ok("набор команд ровно совпадает с утверждённым", cmds == EXPECTED_BP,
   "%d строк: %s" % (len(cmds), cmds))
for l in cmds:
    ok("нет запрещённых команд в %r" % l[:40], not BANNED.search(l))
    ok("действие bp = echo+r+g" if l.startswith("bp ") else "строка bl/без действия",
       not l.startswith("bp ") or ('".echo [' in l and l.endswith('; r; g"')))
ok("в файле нет 'bu '", not any(l.startswith("bu ") for l in cmds))
ok("в файле нет условий j (", not any(re.search(r'"\s*j\s*\(', l) for l in cmds))

print()
if fails:
    print("ИТОГ: FAIL (%d)" % len(fails))
    sys.exit(1)
print("ИТОГ: PASS - офлайн-проверка пройдена (kd-парсер и сессия НЕ проверялись).")
