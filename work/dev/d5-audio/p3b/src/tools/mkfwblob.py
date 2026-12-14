#!/usr/bin/env python3
# Генератор fwblob.h: встраивает прошивку защиты Cirrus (spk-prot.wmfw) и 8 тюнингов
# <PFX>-cs35l41-dsp1-spk-prot.bin в драйвер. Порядок тюнингов = порядок I2C-ресурсов
# (BRH BLH BRL BLL TRH TLH TLL TRL). Перед записью сверяет md5 wmfw с DSP_PLAN.md
# и размеры bin (H = 4532, BRL = 4544, прочие L = 4556 байт).
# Запуск: python3 -I tools/mkfwblob.py ~/Documents/xe/elish-fw/audio/aud/firmware > fwblob.h
import hashlib, os, sys

PFX = ["BRH", "BLH", "BRL", "BLL", "TRH", "TLH", "TLL", "TRL"]
WMFW = "cs35l41-dsp1-spk-prot.wmfw"
WMFW_MD5 = "5ec29f32dd384ed0e21038edb6672e20"
BIN_LEN = {"BRH": 4532, "BLH": 4532, "TRH": 4532, "TLH": 4532,
           "BRL": 4544, "BLL": 4556, "TLL": 4556, "TRL": 4556}

def arr(name, data):
    out = ["static const unsigned char %s[%d] = {" % (name, len(data))]
    for i in range(0, len(data), 24):
        out.append("    " + ",".join("0x%02X" % b for b in data[i:i + 24]) + ",")
    out.append("};")
    return "\n".join(out)

def crc32(data):
    import zlib
    return zlib.crc32(data) & 0xFFFFFFFF

def main():
    d = sys.argv[1]
    w = open(os.path.join(d, WMFW), "rb").read()
    if hashlib.md5(w).hexdigest() != WMFW_MD5:
        sys.exit("md5 wmfw не совпадает с DSP_PLAN.md")
    print("/* fwblob.h — СГЕНЕРИРОВАН tools/mkfwblob.py, не править руками.")
    print(" * Источник: elish-fw/audio/aud/firmware (побайтно = /vendor/firmware живого Android, сверено cmp).")
    print(" * %s: %d байт, md5 %s, crc32 0x%08X */" % (WMFW, len(w), WMFW_MD5, crc32(w)))
    print("#pragma once")
    print(arr("ElwFwWmfw", w))
    bins = []
    for p in PFX:
        fn = "%s-cs35l41-dsp1-spk-prot.bin" % p
        b = open(os.path.join(d, fn), "rb").read()
        if len(b) != BIN_LEN[p]:
            sys.exit("%s: размер %d, ожидалось %d" % (fn, len(b), BIN_LEN[p]))
        print("/* %s: %d байт, md5 %s, crc32 0x%08X */" % (fn, len(b), hashlib.md5(b).hexdigest(), crc32(b)))
        print(arr("ElwFwBin_" + p, b))
        bins.append(p)
    print("static const unsigned char *const ElwFwBin[8] = { %s };" % ", ".join("ElwFwBin_" + p for p in bins))
    print("static const unsigned long ElwFwBinLen[8] = { %s };" % ", ".join("sizeof(ElwFwBin_%s)" % p for p in bins))
    print("static const unsigned long ElwFwWmfwCrc = 0x%08Xu;" % crc32(w))
    print("static const unsigned long ElwFwBinCrc[8] = { %s };" %
          ", ".join("0x%08Xu" % crc32(open(os.path.join(d, "%s-cs35l41-dsp1-spk-prot.bin" % p), "rb").read()) for p in bins))

main()
