# verify-as6.py — офлайн-сверка preset-as6.kd с work/dev/signed/qcdxkm8250-s4a-p1x.sys (только чтение).
# Проверяет: entry 0x1335f0; все bu RVA в .text; венир 0x21e18..0x21e24 не трогает x0;
# 0x2b86e0 = ldr w9,[x0,#0x1874]; callers 0x21e18/0x21e24; .text p1x == p1w.
import struct, hashlib, sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

P1X = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1x.sys"
P1W = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1w.sys"

def load(path):
    b = open(path, "rb").read()
    pe = struct.unpack_from("<I", b, 0x3c)[0]
    assert b[pe:pe+4] == b"PE\x00\x00"
    nsec = struct.unpack_from("<H", b, pe+6)[0]
    opt = pe + 24
    entry = struct.unpack_from("<I", b, opt+16)[0]
    secs = []
    sh = opt + struct.unpack_from("<H", b, pe+20)[0]
    for i in range(nsec):
        o = sh + 40*i
        name = b[o:o+8].rstrip(b"\x00").decode()
        vs, va, rs, rp = struct.unpack_from("<IIII", b, o+8)
        secs.append((name, va, vs, rp, rs))
    return b, entry, secs

def rva2off(secs, rva):
    for name, va, vs, rp, rs in secs:
        if va <= rva < va + max(vs, rs):
            return rp + (rva - va)
    return None

b, entry, secs = load(P1X)
print("sha1 p1x:", hashlib.sha1(b).hexdigest())
print("sections:", [(n, hex(va), hex(vs)) for n, va, vs, rp, rs in secs])
text = next(s for s in secs if s[0] == ".text")
tname, tva, tvs, trp, trs = text
print(f".text RVA {hex(tva)}..{hex(tva+tvs)}")

ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: ok = False

check(entry == 0x1335f0, f"AddressOfEntryPoint = {hex(entry)} (ожидание 0x1335f0)")

BU = {0: None, 2: None, 3: None,  # dxgkrnl — вне модуля
      4: 0x1cd10, 5: 0x22040, 6: 0x22080, 7: 0x22060, 8: 0x78d0,
      9: 0x1b6b4, 11: 0x21e24, 12: 0x3bac, 13: 0x1335f0}
for n, rva in BU.items():
    if rva is None: continue
    check(tva <= rva < tva+tvs, f"bu{n} RVA {hex(rva)} в .text")

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True
def dis(rva, count):
    o = rva2off(secs, rva)
    out = []
    for i in md.disasm(b[o:o+4*count], rva):
        out.append(i)
    return out

print("\n--- венир 0x21e00..0x21e40 ---")
veneer = dis(0x21e00, 16)
for i in veneer:
    print(f"{i.address:#x}: {i.mnemonic} {i.op_str}")
#.instructions до 0x21e24 включительно не должны писать x0/w0
writes_x0 = []
for i in veneer:
    if i.address > 0x21e24: break
    for op in i.operands:
        if op.type == 1 and i.reg_name(op.reg) in ("x0", "w0") and op.access & 2:  # CS_AC_WRITE
            writes_x0.append((i.address, i.mnemonic, i.op_str))
check(not writes_x0, f"венир 0x21e00..0x21e24 не пишет x0/w0: {writes_x0}")

print("\n--- 0x2b86c0..0x2b8740 (caller) ---")
for i in dis(0x2b86c0, 32):
    print(f"{i.address:#x}: {i.mnemonic} {i.op_str}")
w = struct.unpack_from("<I", b, rva2off(secs, 0x2b86e0))[0]
# ldr w9,[x0,#0x1874]: LDR immediate unsigned offset 32-bit: 0xB9400000 | (imm12<<10) | (Rn<<5) | Rt
# imm12 = 0x1874/4 = 0x61D; Rn=0; Rt=9 -> 0xB9400000 | (0x61D<<10) | 9 = 0xB9587409
expect = 0xB9400000 | ((0x1874//4) << 10) | (0 << 5) | 9
check(w == expect, f"0x2b86e0 = {w:#010x} (ожидание ldr w9,[x0,#0x1874] = {expect:#010x})")

print("\n--- callers 0x21e18/0x21e24 (точный dword-скан BL/B по .text + PAGE + INIT) ---")
# линейный дизассемблер сбивается на литеральных пулах; BL/B — фиксированные 4 байта,
# скан каждого выровненного dword точен независимо от синхронизации.
# caller 0x2b8728 лежит в PAGE (врезка p1v), не в .text — сканировать все кодовые секции.
callers = []
for name, va, vs, rp, rs in secs:
    if name not in (".text", "PAGE", "INIT"): continue
    for off in range(rp, rp + rs, 4):
        w = struct.unpack_from("<I", b, off)[0]
        if (w & 0x7C000000) != 0x14000000: continue  # B=0x14000000, BL=0x94000000
        imm = w & 0x03FFFFFF
        if imm & 0x02000000: imm -= 0x04000000
        addr = va + (off - rp)
        tgt = addr + imm*4
        if tgt in (0x21e18, 0x21e24):
            callers.append((addr, "bl" if w & 0x80000000 else "b", tgt))
for a, m, t in callers:
    print(f"{a:#x}: {m} {t:#x}")
    for j in dis(a-16, 5):
        print(f"   {j.address:#x}: {j.mnemonic} {j.op_str}")
check(any(a == 0x2b8728 for a, m, t in callers), "caller 0x2b8728 (путь 0x2b86e0, x0=H) найден")
# контекст каждого caller-а — для ручной сверки x0=H (запись x0 может быть загрузкой H, не ошибкой)
for a, m, t in callers:
    if a == 0x2b8728: continue
    print(f"   контекст caller {a:#x}:")
    for j in dis(a-32, 9):
        print(f"   {j.address:#x}: {j.mnemonic} {j.op_str}")

bw, ew, sw = load(P1W)
txw = next(s for s in sw if s[0] == ".text")
text_x = b[rva2off(secs, tva):rva2off(secs, tva)+tvs]
text_w = bw[rva2off(sw, txw[1]):rva2off(sw, txw[1])+txw[2]]
check(text_x == text_w, ".text p1x == .text p1w (п1x правит только PAGE)")

print("\nRESULT:", "OK" if ok else "FAIL")
sys.exit(0 if ok else 1)
