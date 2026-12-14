#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_sm8250_v2.py — (c) БЛОК D3: config-тройки Lucid/Zonda для PLL из kona *-kona.c.

Источники (копии в ./kona/): camcc-kona.c, dispcc-kona.c, videocc-kona.c, gpucc-kona.c,
npucc-kona.c (+ clk-alpha-pll.h для формата struct alpha_pll_config).
Флаг v2: live.dts:3688 "qcom,videocc-kona-v2", :3701 "qcom,camcc-kona-v2"
  -> для cam_cc_pll2 используется cam_cc_pll2_config_sm8250_v2, для video_pll1 — *_sm8250_v2.

Что пишем: 9 dword config-блобов (config_ctl×3, test_ctl×3, user_ctl×3), куда их берёт
config-writer PLL (ops+0x60 = FUN_140100770 Lucid / FUN_1401011d0 Zonda) — аргумент x1,
указатель лежит в поле Source+0xA0 (см. REPORT.md, re_b*.py).

НЕ трогаем: gpll0/gpll7/gpll9 (Source+0xA0 = NULL, флаги bit29), ftbl, L/alpha записей.

Вход : qcpep8250.v2a.unsigned.sys (sha1 1EF5962EF7777283E4AC632BA4D18D2C23C24505)
Выход: qcpep8250.v2b.unsigned.sys (PE CheckSum пересчитан, без подписи) + v2b_changes.txt
"""
import hashlib
import re
import struct
import sys

HERE = r"C:\elish-pc\work\dev\d3-pep"
KONA = HERE + r"\kona"
LIVE_DTS = HERE + r"\live.dts"
SRC = HERE + r"\qcpep8250.v2a.unsigned.sys"
OUT = HERE + r"\qcpep8250.v2b.unsigned.sys"
CHANGES = HERE + r"\v2b_changes.txt"
EXPECTED_V2A_SHA1 = "1EF5962EF7777283E4AC632BA4D18D2C23C24505"

IB = 0x140000000
SRCS_TABLE = 0x1401993d0          # Source** (root 0x140189850 +0x40), 18 указателей
OPS_LUCID = 0x14019f960
OPS_ZONDA = 0x14019f9f0
OFF_BLOB = 0xA0                   # Source+0xA0 -> 9-dword config blob
# ожидаемые blob-адреса (подтверждены RE, re_b10.py)
BLOB_LUCID = 0x140171690
BLOB_ZONDA = 0x140170590

# поля struct alpha_pll_config (clk-alpha-pll.h) -> слоты блоба (11 dword, дырки +0x0c/+0x1c)
# блоб: +0x00 cfg, +0x04 cfg_hi, +0x08 cfg_hi1, +0x0c пропуск, +0x10 test, +0x14 test_hi,
#       +0x18 test_hi1, +0x1c пропуск, +0x20 user, +0x24 user_hi, +0x28 user_hi1
CFG_FIELDS = [
    ("config_ctl_val", 0x00), ("config_ctl_hi_val", 0x04), ("config_ctl_hi1_val", 0x08),
    ("test_ctl_val", 0x10), ("test_ctl_hi_val", 0x14), ("test_ctl_hi1_val", 0x18),
    ("user_ctl_val", 0x20), ("user_ctl_hi_val", 0x24), ("user_ctl_hi1_val", 0x28),
]


def pe_map(data):
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    ns = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    so = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    assert struct.unpack_from('<H', data, opt)[0] == 0x20B
    secs = []
    for k in range(ns):
        o = opt + so + 40 * k
        vs, va, rs, ro = struct.unpack_from('<4I', data, o + 8)
        secs.append((va, ro, rs))
    return secs, opt + 64


def rva2off(secs, rva, n=4):
    for va, ro, rs in secs:
        if va <= rva and (rva - va) + n <= rs:
            return ro + (rva - va)
    raise ValueError(f"RVA {rva:#x} вне raw-данных")


def pe_checksum(data):
    e_lfanew = struct.unpack_from('<I', data, 0x3c)[0]
    cks_off = e_lfanew + 24 + 64
    d = bytearray(data)
    struct.pack_into('<I', d, cks_off, 0)
    if len(d) % 2:
        d += b'\x00'
    s = 0
    for i in range(0, len(d), 2):
        s += (d[i] | (d[i + 1] << 8))
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return s + len(data), cks_off


def parse_kona_configs():
    """{имя_конфига: {поле: значение}} из kona/*-kona.c (все9 полей, по умолчанию 0)."""
    out = {}
    import glob
    for p in sorted(glob.glob(KONA + r"\*-kona.c")):
        t = open(p, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'static (?:const )?struct alpha_pll_config (\w+)\s*=\s*\{', t):
            j = t.find('};', m.end())
            body = t[m.start():j]
            vals = {f: 0 for f, _ in CFG_FIELDS}
            vals["l"] = 0
            vals["alpha"] = 0
            for fm in re.finditer(r'\.(\w+)\s*=\s*(0x[0-9a-fA-F]+|\d+)', body):
                vals[fm.group(1)] = int(fm.group(2), 0)
            out[m.group(1)] = vals
    return out


def main():
    cfgs = parse_kona_configs()
    print(f"kona: разобрано {len(cfgs)} alpha_pll_config")

    # флаг v2 из live.dts
    dts = open(LIVE_DTS, encoding='utf-8', errors='replace').read()
    cam_v2 = 'qcom,camcc-kona-v2' in dts
    vid_v2 = 'qcom,videocc-kona-v2' in dts
    print(f"live.dts: camcc-kona-v2={cam_v2} (строка 3701), videocc-kona-v2={vid_v2} (строка 3688)")
    assert cam_v2 and vid_v2, "ожидались v2-совместимости camcc/videocc"

    # --- Lucid: все конфиги с ops-Lucid (кроме Zonda) должны делить один блоб ---
    lucid_names = ["cam_cc_pll0_config", "cam_cc_pll1_config", "cam_cc_pll3_config",
                   "cam_cc_pll4_config", "disp_cc_pll0_config", "disp_cc_pll1_config",
                   "gpu_cc_pll1_config", "video_pll0_config", "video_pll1_config",
                   "npu_cc_pll0_config", "npu_cc_pll1_config"]
    if vid_v2:
        lucid_names = [("video_pll1_config_sm8250_v2" if "video_pll1_config" == n and
                        "video_pll1_config_sm8250_v2" in cfgs else n) for n in lucid_names]
    for n in lucid_names:
        assert n in cfgs, f"нет {n} в kona"

    def field(name, f):
        return cfgs[name][f]

    # единообразие Lucid-полей (кроме user_ctl_val — он разный, см. REPORT)
    uniform = []
    for f, off in CFG_FIELDS:
        vals = {field(n, f) for n in lucid_names}
        if f == "user_ctl_val":
            shown = {n: hex(field(n, f)) for n in lucid_names}
            print(f"  ! Lucid user_ctl_val НЕ единообразен: {shown}")
            continue
        if len(vals) == 1:
            uniform.append((f, off, vals.pop()))
        else:
            print(f"  ! Lucid {f} разный по PLL: {vals} — ошибка")
            sys.exit(1)
    # user_ctl_val: kona 0x3100 (cam0), 0x100 (cam1/3/4), 0 (disp/gpu/video/npu)
    # общий блоб на 14 PLL -> берём 0 (kona для disp/gpu/video/npu; расхождение cam — в REPORT)
    user_ctl_lucid = 0x00000000
    for f, off in CFG_FIELDS:
        if f == "user_ctl_val":
            uniform.append((f, off, user_ctl_lucid))
            continue

    # --- Zonda: cam_cc_pll2 v2 ---
    zonda_name = "cam_cc_pll2_config_sm8250_v2" if cam_v2 else "cam_cc_pll2_config"
    assert zonda_name in cfgs, f"нет {zonda_name}"
    print(f"Zonda конфиг: {zonda_name}")
    zonda9 = [(f, off, cfgs[zonda_name][f]) for f, off in CFG_FIELDS]

    lucid9 = sorted(uniform, key=lambda x: x[1])
    print("\nLucid 9-dword (куда пишем в общий блоб):")
    for f, off, v in lucid9:
        print(f"  +{off:#04x} {f:22s} = {v:#010x}")
    print("Zonda 9-dword (cam_cc_pll2):")
    for f, off, v in zonda9:
        print(f"  +{off:#04x} {f:22s} = {v:#010x}")

    # ---------- работа с бинарём ----------
    data = bytearray(open(SRC, 'rb').read())
    h = hashlib.sha1(data).hexdigest().upper()
    print(f"\nv2a: {SRC} sha1 {h}")
    assert h == EXPECTED_V2A_SHA1, f"v2a не тот: {h}"
    secs, cks_off = pe_map(data)

    # локализация блобов через таблицу Source** (не хардкодим вслепую)
    found = {}
    for i in range(18):
        o = rva2off(secs, SRCS_TABLE - IB + 8 * i, 8)
        src = struct.unpack_from('<Q', data, o)[0]
        if not src:
            continue
        o_ops = rva2off(secs, src - IB + 0x40, 8)
        ops = struct.unpack_from('<Q', data, o_ops)[0]
        o_blob = rva2off(secs, src - IB + OFF_BLOB, 8)
        blob = struct.unpack_from('<Q', data, o_blob)[0]
        o_name = rva2off(secs, src - IB, 8)
        name_va = struct.unpack_from('<Q', data, o_name)[0]
        no = rva2off(secs, name_va - IB, 1)
        name = data[no:data.index(b'\0', no)].decode('latin1')
        if blob:
            found.setdefault(blob, {"ops": ops, "names": []})["names"].append(name)

    print("\nкластеры Source+0xA0:")
    for blob, inf in sorted(found.items()):
        kind = "Lucid" if inf["ops"] == OPS_LUCID else ("Zonda" if inf["ops"] == OPS_ZONDA else hex(inf["ops"]))
        print(f"  blob {blob:#x} ops={kind}: {', '.join(inf['names'])}")

    assert set(found) == {BLOB_LUCID, BLOB_ZONDA}, f"неожиданный набор блобов: {sorted(found)}"
    assert found[BLOB_LUCID]["ops"] == OPS_LUCID
    assert found[BLOB_ZONDA]["ops"] == OPS_ZONDA
    assert len(found[BLOB_ZONDA]["names"]) == 1 and found[BLOB_ZONDA]["names"][0] == "cam_cc_pll2"

    # ---------- патч ----------
    changes = []
    for blob, nine in ((BLOB_LUCID, lucid9), (BLOB_ZONDA, zonda9)):
        for f, off, val in nine:
            rva = (blob + off) - IB
            fo = rva2off(secs, rva, 4)
            old = struct.unpack_from('<I', data, fo)[0]
            struct.pack_into('<I', data, fo, val & 0xFFFFFFFF)
            tag = "  =" if old == val else " ->"
            changes.append((rva, f, old, val, blob))
            print(f"  {tag} {blob:#x}+{off:#04x} {f:22s} {old:#010x} -> {val:#010x} (RVA {rva:#x})")

    cks, _ = pe_checksum(bytes(data))
    struct.pack_into('<I', data, cks_off, cks)
    print(f"\nCheckSum пересчитан = {cks:#x}")
    open(OUT, 'wb').write(bytes(data))
    h2 = hashlib.sha1(data).hexdigest().upper()
    print(f"выход: {OUT}")
    print(f"размер: {len(data):#x}  sha1: {h2}")

    with open(CHANGES, 'w', encoding='utf-8') as fh:
        fh.write("# v2b: config-тройки Lucid/Zonda (9 dword × 2 блоба), gen_sm8250_v2.py\n")
        fh.write(f"# v2a sha1 {EXPECTED_V2A_SHA1} -> v2b sha1 {h2}\n")
        fh.write(f"# Lucid blob {BLOB_LUCID:#x} (общий, 14 PLL); Zonda blob {BLOB_ZONDA:#x} (cam_cc_pll2)\n")
        fh.write("# поле | RVA | было | стало | источник kona\n")
        for rva, f, old, val, blob in changes:
            fh.write(f"{f} {rva:#x} {old:#010x} {val:#010x} blob={blob:#x}\n")
    print(f"таблица изменений: {CHANGES}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
