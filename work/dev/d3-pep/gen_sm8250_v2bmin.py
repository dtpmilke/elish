#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_sm8250_v2bmin.py — (D3b) «v2b-min»: минимальная запись config-блобов PLL.

Правило (ТЗ D3b): в блобы писать ТОЛЬКО те поля struct alpha_pll_config,
которые kona задаёт НЕНУЛЕВЫМИ. Поля, которые kona не задаёт (=0),
НЕ трогать — остаются текущие значения блоба (8150/Trion, как в v2a).
Это соответствует clk-alpha-pll.c: обе configure-функции пишут регистр
только при ненулевом поле (`if (config->X) regmap_write(...)`):
  - clk_lucid_pll_configure, строки 2037-2071 ( + guard 2024-2025 );
  - clk_zonda_pll_configure, строки 1141-1175 (guard is_enabled НЕТ).

Lucid-блоб общий на 13 PLL -> пишем только поля, одинаково ненулевые
у всех kona-конфигов блоба:
  config_ctl_val=0x20485699, config_ctl_hi_val=0x00002261,
  config_ctl_hi1_val=0x329A699C, user_ctl_hi_val=0x00000805.
  (user_ctl_val у kona разный per PLL: 0x3100/0x100/0 -> НЕ пишем.)
Zonda (cam_cc_pll2_config_sm8250_v2) — все ненулевые поля:
  config_ctl_val=0x08200920, config_ctl_hi_val=0x05002015,
  user_ctl_val=0x00000100.

Вход : qcpep8250.v2a.unsigned.sys (sha1 1EF5962EF7777283E4AC632BA4D18D2C23C24505)
Выход: qcpep8250.v2b-min.unsigned.sys (PE CheckSum пересчитан, без подписи)
       + v2bmin_changes.txt
"""
import glob
import hashlib
import re
import struct
import sys

HERE = r"C:\elish-pc\work\dev\d3-pep"
KONA = HERE + r"\kona"
LIVE_DTS = HERE + r"\live.dts"
SRC = HERE + r"\qcpep8250.v2a.unsigned.sys"
OUT = HERE + r"\qcpep8250.v2b-min.unsigned.sys"
CHANGES = HERE + r"\v2bmin_changes.txt"
EXPECTED_V2A_SHA1 = "1EF5962EF7777283E4AC632BA4D18D2C23C24505"

IB = 0x140000000
SRCS_TABLE = 0x1401993d0          # Source** (root 0x140189850 +0x40), 18 указателей
OPS_LUCID = 0x14019f960
OPS_ZONDA = 0x14019f9f0
OFF_BLOB = 0xA0                   # Source+0xA0 -> 9-dword config blob
BLOB_LUCID = 0x140171690
BLOB_ZONDA = 0x140170590

# поля struct alpha_pll_config -> слоты блоба (11 dword, дырки +0x0c/+0x1c)
CFG_FIELDS = [
    ("config_ctl_val", 0x00), ("config_ctl_hi_val", 0x04), ("config_ctl_hi1_val", 0x08),
    ("test_ctl_val", 0x10), ("test_ctl_hi_val", 0x14), ("test_ctl_hi1_val", 0x18),
    ("user_ctl_val", 0x20), ("user_ctl_hi_val", 0x24), ("user_ctl_hi1_val", 0x28),
]

# ожидаемый выбор (assert — защита от расхождения парсера с ТЗ)
EXPECT_LUCID = {
    "config_ctl_val": 0x20485699,
    "config_ctl_hi_val": 0x00002261,
    "config_ctl_hi1_val": 0x329A699C,
    "user_ctl_hi_val": 0x00000805,
}
EXPECT_ZONDA = {
    "config_ctl_val": 0x08200920,
    "config_ctl_hi_val": 0x05002015,
    "user_ctl_val": 0x00000100,
}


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
    """{имя_конфига: {поле: значение}} из kona/*-kona.c (все поля, по умолчанию 0)."""
    out = {}
    for p in sorted(glob.glob(KONA + r"\*-kona.c")):
        t = open(p, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'static (?:const )?struct alpha_pll_config (\w+)\s*=\s*\{', t):
            j = t.find('};', m.end())
            body = t[m.start():j]
            vals = {f: 0 for f, _ in CFG_FIELDS}
            for fm in re.finditer(r'\.(\w+)\s*=\s*(0x[0-9a-fA-F]+|\d+)', body):
                if fm.group(1) in vals:
                    vals[fm.group(1)] = int(fm.group(2), 0)
            out[m.group(1)] = vals
    return out


def main():
    cfgs = parse_kona_configs()
    print(f"kona: разобрано {len(cfgs)} alpha_pll_config")

    dts = open(LIVE_DTS, encoding='utf-8', errors='replace').read()
    cam_v2 = 'qcom,camcc-kona-v2' in dts
    vid_v2 = 'qcom,videocc-kona-v2' in dts
    print(f"live.dts: camcc-kona-v2={cam_v2}, videocc-kona-v2={vid_v2}")
    assert cam_v2 and vid_v2

    # --- Lucid: какие конфиги кормят общий блоб ---
    # в qcpep блоб общий на 13 PLL; kona задаёт конфиги для 11 из них
    # (cam_cc_pll5/6 и gpu_cc_pll0 в kona отдельных конфигов не имеют)
    lucid_names = ["cam_cc_pll0_config", "cam_cc_pll1_config", "cam_cc_pll3_config",
                   "cam_cc_pll4_config", "disp_cc_pll0_config", "disp_cc_pll1_config",
                   "gpu_cc_pll1_config", "video_pll0_config", "video_pll1_config",
                   "npu_cc_pll0_config", "npu_cc_pll1_config"]
    if vid_v2 and "video_pll1_config_sm8250_v2" in cfgs:
        lucid_names = [("video_pll1_config_sm8250_v2" if n == "video_pll1_config" else n)
                       for n in lucid_names]
    for n in lucid_names:
        assert n in cfgs, f"нет {n} в kona"

    # правило min: поле пишется, только если оно НЕНУЛЕВОЕ и одинаковое у всех
    lucid_sel = {}
    for f, off in CFG_FIELDS:
        vals = {cfgs[n][f] for n in lucid_names}
        if len(vals) == 1:
            v = vals.pop()
            if v != 0:
                lucid_sel[f] = v
                print(f"  Lucid ПИШЕМ {f:22s} = {v:#010x} (едино ненулевое у {len(lucid_names)} конфигов)")
            else:
                print(f"  Lucid пропуск {f:22s} = 0 (kona не задаёт) -> остаётся значение блоба")
        else:
            print(f"  Lucid пропуск {f:22s} = разный per PLL: "
                  f"{sorted(hex(x) for x in vals)} -> остаётся значение блоба")

    # --- Zonda: cam_cc_pll2 v2 — все ненулевые поля ---
    zonda_name = "cam_cc_pll2_config_sm8250_v2" if cam_v2 else "cam_cc_pll2_config"
    assert zonda_name in cfgs, f"нет {zonda_name}"
    print(f"Zonda конфиг: {zonda_name}")
    zonda_sel = {}
    for f, off in CFG_FIELDS:
        v = cfgs[zonda_name][f]
        if v != 0:
            zonda_sel[f] = v
            print(f"  Zonda ПИШЕМ  {f:22s} = {v:#010x}")
        else:
            print(f"  Zonda пропуск {f:22s} = 0 (kona не задаёт) -> остаётся значение блоба")

    assert lucid_sel == EXPECT_LUCID, f"выбор Lucid не совпал с ТЗ: {lucid_sel}"
    assert zonda_sel == EXPECT_ZONDA, f"выбор Zonda не совпал с ТЗ: {zonda_sel}"

    # ---------- работа с бинарём ----------
    data = bytearray(open(SRC, 'rb').read())
    h = hashlib.sha1(data).hexdigest().upper()
    print(f"\nv2a: {SRC} sha1 {h}")
    assert h == EXPECTED_V2A_SHA1, f"v2a не тот: {h}"
    secs, cks_off = pe_map(data)

    # локализация блобов через таблицу Source** (не хардкод)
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

    # ---------- патч: только ненулевые поля kona ----------
    snapshot = {}  # RVA -> значение до патча (все 18 слотов)
    for blob in (BLOB_LUCID, BLOB_ZONDA):
        for f, off in CFG_FIELDS:
            rva = (blob + off) - IB
            snapshot[rva] = struct.unpack_from('<I', data, rva2off(secs, rva, 4))[0]

    changes = []
    for blob, sel in ((BLOB_LUCID, lucid_sel), (BLOB_ZONDA, zonda_sel)):
        for f, off in CFG_FIELDS:
            if f not in sel:
                continue
            val = sel[f]
            rva = (blob + off) - IB
            fo = rva2off(secs, rva, 4)
            old = struct.unpack_from('<I', data, fo)[0]
            struct.pack_into('<I', data, fo, val & 0xFFFFFFFF)
            tag = "  =" if old == val else " ->"
            changes.append((rva, f, old, val, blob))
            print(f"  {tag} {blob:#x}+{off:#04x} {f:22s} {old:#010x} -> {val:#010x} (RVA {rva:#x})")

    # контроль: поля вне выбора не тронуты (сверка со снимком до патча)
    untouched = []
    for blob in (BLOB_LUCID, BLOB_ZONDA):
        sel = lucid_sel if blob == BLOB_LUCID else zonda_sel
        for f, off in CFG_FIELDS:
            rva = (blob + off) - IB
            fo = rva2off(secs, rva, 4)
            cur = struct.unpack_from('<I', data, fo)[0]
            if f not in sel:
                assert cur == snapshot[rva], f"поле {f} RVA {rva:#x} неожиданно изменено"
                untouched.append((rva, f, cur))
    print(f"\nполей оставлено как было (kona=0 или неединообразно): {len(untouched)}")
    for rva, f, cur in untouched:
        print(f"  = {f:22s} RVA {rva:#x} = {cur:#010x} (прежнее значение блоба)")

    cks, _ = pe_checksum(bytes(data))
    struct.pack_into('<I', data, cks_off, cks)
    print(f"\nCheckSum пересчитан = {cks:#x}")
    open(OUT, 'wb').write(bytes(data))
    h2 = hashlib.sha1(data).hexdigest().upper()
    print(f"выход: {OUT}")
    print(f"размер: {len(data):#x}  sha1: {h2}")

    with open(CHANGES, 'w', encoding='utf-8') as fh:
        fh.write("# v2b-min: только ненулевые поля kona (gen_sm8250_v2bmin.py)\n")
        fh.write(f"# v2a sha1 {EXPECTED_V2A_SHA1} -> v2b-min sha1 {h2}\n")
        fh.write(f"# Lucid blob {BLOB_LUCID:#x} (общий, 13 PLL); Zonda blob {BLOB_ZONDA:#x} (cam_cc_pll2 v2)\n")
        fh.write("# правило: if (config->X) regmap_write(...) — clk-alpha-pll.c lucid:2037-2071, zonda:1141-1175\n")
        fh.write("# поле | RVA | было | стало | источник kona\n")
        for rva, f, old, val, blob in changes:
            fh.write(f"{f} {rva:#x} {old:#010x} {val:#010x} blob={blob:#x}\n")
        fh.write("# НЕ тронуто (kona=0 / неединообразно), прежние значения блоба:\n")
        for rva, f, cur in untouched:
            fh.write(f"# untouched {f} {rva:#x} = {cur:#010x}\n")
    print(f"таблица изменений: {CHANGES}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
