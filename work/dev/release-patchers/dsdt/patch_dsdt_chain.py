#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_dsdt_chain.py — единый stdlib-патчер ACPI DSDT: live-дамп -> dcvs1 -> h0on.

Реальный путь ( PLAN.md §3, work/tasks/release-patchers-20261117 ):
  live-DSDT.aml (живой дамп планшета, sha1 02609510...)
    -> DSDT-dcvs1.aml (sha1 ab391e42...): DCVS Enable GPU0 Zero->One (2 байта с checksum)
    -> DSDT-h0on.aml  (sha1 dd20bc30...): PEP0.STNX "XMPC"->"DM0H", H0 on (4 байта с checksum)

ВАЖНО:
  - Вход — device-specific живой дамп ПОЛЬЗОВАТЕЛЯ. Эталонные sha1 выходов достижимы
    только для эталонного live-дампа; для иного дампа (--allow-other-dump) выходы
    наследуют его device-specific байты, sha1 будут другими.
  - live-дамп содержит серийник SoC по смещению 216. Ни одна правка этой области
    НЕ касается (проверяется assertions ниже). Байты серийника в скрипте отсутствуют.
  - lpi-S3 (sha1 24e12712...) — ДРУГАЯ линия (d2-zf0-ur20 -> lpi). dcvs1/h0on собраны
    из живого дампа; переход "S3->dcvs1" без дампа не воспроизводится и здесь НЕ делается.
  - Только stdlib. Без устройства, без сети, без подписи.

CLI:
  python patch_dsdt_chain.py --input <live-DSDT.aml> [--outdir out]
                             [--allow-other-dump] [--stop-at {dcvs1,h0on}]

Гейты:
  - sha1 входа == эталонный live (иначе стоп; обход только --allow-other-dump + предупреждение);
  - длина файла == 436203 и поле длины AML-заголовка == длине файла (смещения абсолютные);
  - сигнатура "DSDT", checksum входа валиден (sum всех байтов % 256 == 0);
  - на каждом правимом смещении ожидаемый old-байт (не совпал — стоп, ничего не пишется);
  - правки не задевают область серийника [216, 232);
  - checksum AML пересчитывается вручную после каждой стадии, sum % 256 == 0;
  - для эталонного входа sha1 каждого выхода == эталон стадии (жёсткий гейт).
"""

import argparse
import hashlib
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Эталонные хеши (сверены координатором 17.11)
# ---------------------------------------------------------------------------
LIVE_SHA1 = "026095100669499c200065f63cd64f6d04c0b525"
DCVS1_SHA1 = "ab391e4232952489dcd0363ab1b4f6d2244f5142"
H0ON_SHA1 = "dd20bc307f831eff0db0515e70fdc0f5ea438693"

EXPECTED_LEN = 436203          # длина live-дампа; все смещения абсолютные
AML_CHECKSUM_OFF = 9           # поле Checksum в заголовке DSDT (ACPI spec)

# Серийник SoC в live-дампе: смещение 216 (бриф/PLAN §3, аудит A строка 41).
# Точная длина поля не исследовалась (чтобы не выводить байты серийника);
# охранная область взята с запасом. Ни одна правка сюда не попадает.
SERIAL_GUARD_START = 216
SERIAL_GUARD_END = 232         # [216, 232) — консервативная охранная область

# ---------------------------------------------------------------------------
# Таблицы правок: (offset, old, new). Checksum (offset 9) пересчитывается отдельно.
# ---------------------------------------------------------------------------
# Стадия 1: live -> dcvs1.
# GPU0 REGR: Package(2){ String("DCVS"), Package(2){ String("Enable"), Zero } }
# Байт 0x61b69 — значение ZeroOp (0x00) -> OneOp (0x01) = DCVS Enable GPU0 0->1.
# Документация: RESULT-dcvs.md (вариант 1), таблица B ("2 байта" с checksum).
# Примечание: RESULT-dcvs.md cites 0x61b59 — это начало строки "DCVS", сам байт
# значения Enable находится на 0x61b69 (+0x10); см. REPORT.md, расхождения.
STAGE_DCVS1 = [
    (0x61B69, 0x00, 0x01),   # 400233: DCVS Enable GPU0: Zero -> One
]

# Стадия 2: dcvs1 -> h0on.
# PEP0.STNX: имя компонента "XMPC" (H0 выключен) -> "DM0H" (H0 включён).
# Меняются 3 байта имени (X->D, P->0, C->H); 'M' (13332) не меняется.
# Документация: pep-h0-20261112/RESULT.md ("4 байта: 3 имени + checksum").
STAGE_H0ON = [
    (0x3413, 0x58, 0x44),    # 13331: 'X' -> 'D'
    (0x3415, 0x50, 0x30),    # 13333: 'P' -> '0'
    (0x3416, 0x43, 0x48),    # 13334: 'C' -> 'H'
]

STAGES = [
    ("dcvs1", STAGE_DCVS1, DCVS1_SHA1, "DSDT-dcvs1.aml"),
    ("h0on", STAGE_H0ON, H0ON_SHA1, "DSDT-h0on.aml"),
]


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def die(msg: str) -> None:
    print(f"СТОП: {msg}", file=sys.stderr)
    sys.exit(1)


def aml_checksum_fix(data: bytearray) -> int:
    """Пересчёт AML checksum вручную: сумма всех байтов таблицы % 256 == 0."""
    data[AML_CHECKSUM_OFF] = 0
    ck = (-sum(data)) & 0xFF
    data[AML_CHECKSUM_OFF] = ck
    if sum(data) % 256 != 0:
        die("внутренняя ошибка: checksum не сошёлся после пересчёта")
    return ck


def check_header(data: bytes, label: str) -> None:
    if len(data) != EXPECTED_LEN:
        die(f"{label}: длина {len(data)} != {EXPECTED_LEN}; смещения правок абсолютные, "
            f"другая длина не поддерживается")
    if data[:4] != b"DSDT":
        die(f"{label}: сигнатура {data[:4]!r} != b'DSDT'")
    (fld_len,) = struct.unpack_from("<I", data, 4)
    if fld_len != len(data):
        die(f"{label}: поле длины AML {fld_len} != длина файла {len(data)}")
    if sum(data) % 256 != 0:
        die(f"{label}: невалидный AML checksum (sum % 256 = {sum(data) % 256})")


def apply_stage(data: bytes, edits, stage_name: str) -> bytes:
    out = bytearray(data)
    # Гейты old-байтов ДО записи: не совпал ни один — стадия не применяется.
    for off, old, _new in edits:
        if not (0 <= off < len(out)):
            die(f"{stage_name}: смещение {off} вне файла")
        if SERIAL_GUARD_START <= off < SERIAL_GUARD_END:
            die(f"{stage_name}: правка {off} задевает область серийника SoC — запрещено")
        if out[off] != old:
            die(f"{stage_name}: гейт old-байта на offset {off} (0x{off:x}): "
                f"ожидалось 0x{old:02x}, фактически 0x{out[off]:02x}. "
                f"Дамп не соответствует ожидаемой разметке live-DSDT.")
    for off, _old, new in edits:
        out[off] = new
    ck = aml_checksum_fix(out)
    print(f"  стадия {stage_name}: применено правок {len(edits)} "
          f"(+ checksum offset 9 -> 0x{ck:02x}), sum%256=0 OK")
    return bytes(out)


def main() -> None:
    # Читаемый вывод в консоли Windows независимо от кодовой страницы.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="DSDT live -> dcvs1 -> h0on (stdlib, sha1-гейты)")
    ap.add_argument("--input", required=True,
                    help="живой DSDT-дамп устройства (ожидается live-DSDT.aml)")
    ap.add_argument("--outdir", default=str(Path(__file__).resolve().parent / "out"),
                    help="каталог выходов (по умолчанию out/ рядом со скриптом)")
    ap.add_argument("--allow-other-dump", action="store_true",
                    help="разрешить вход с другим sha1 (device-specific дамп); "
                         "байтовые гейты сохраняются, эталонные sha1 выходов не гарантируются")
    ap.add_argument("--stop-at", choices=["dcvs1", "h0on"], default="h0on",
                    help="остановиться после указанной стадии (по умолчанию h0on)")
    args = ap.parse_args()

    inp = Path(args.input)
    if not inp.is_file():
        die(f"вход не найден: {inp}")
    data = inp.read_bytes()
    in_sha = sha1(data)
    print(f"вход: {inp}")
    print(f"  sha1 = {in_sha}, длина = {len(data)}")

    reference_input = (in_sha == LIVE_SHA1)
    if not reference_input:
        if not args.allow_other_dump:
            die(f"sha1 входа {in_sha} != эталонный live {LIVE_SHA1}.\n"
                f"  Патчер рассчитан на живой дамп этого устройства. Иной дамп — "
                f"только с явным --allow-other-dump (см. предупреждение).")
        print("  ВНИМАНИЕ: вход НЕ эталонный live-дамп (--allow-other-dump).")
        print("  ВНИМАНИЕ: смещения абсолютные для разметки live-DSDT (436203 Б);")
        print("            применение к другому дампу — на риск пользователя, гейты")
        print("            old-байтов проверяются, но совпадение разметки не гарантировано.")
        print("  ВНИМАНИЕ: выходы наследуют device-specific байты входа (включая серийник")
        print("            SoC по смещению 216, который НЕ меняется и НЕ выводится).")
        print("            Эталонные sha1 выходов для такого входа НЕ применимы.")
        print("            Не публикуйте выходы без проверки на приватные данные.")

    check_header(data, "вход")
    print(f"  заголовок OK: DSDT, rev {data[8]}, OEMID {data[10:16].decode('ascii', 'replace')!r}, "
          f"checksum 0x{data[9]:02x} валиден")

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if inp.resolve() in { (outdir / fn).resolve() for _n, _e, _h, fn in STAGES }:
        die("выход совпал бы с входным файлом — укажите другой --outdir")

    cur = data
    results = []
    for name, edits, ref_sha, fname in STAGES:
        cur = apply_stage(cur, edits, name)
        out_sha = sha1(cur)
        if reference_input:
            if out_sha != ref_sha:
                die(f"{name}: sha1 выхода {out_sha} != эталон {ref_sha} "
                    f"(эталонный вход обязан давать эталонный выход)")
            print(f"  гейт sha1 {name}: OK (эталон)")
        else:
            print(f"  sha1 {name}: {out_sha} (эталон {ref_sha} неприменим к неэталонному входу)")
        dst = outdir / fname
        dst.write_bytes(cur)
        print(f"  записано: {dst}")
        results.append((name, out_sha, ref_sha))
        if args.stop_at == name:
            break

    # Защита приватности: ни одна стадия не тронула область серийника.
    for off, _o, _n in STAGE_DCVS1 + STAGE_H0ON:
        assert not (SERIAL_GUARD_START <= off < SERIAL_GUARD_END)
    if cur[SERIAL_GUARD_START:SERIAL_GUARD_END] != data[SERIAL_GUARD_START:SERIAL_GUARD_END]:
        die("область серийника изменилась — это запрещено")
    print("область серийника SoC [216,232): без изменений (байты не выводились)")

    print("\nИТОГ:")
    for name, out_sha, ref_sha in results:
        mark = "СОВПАЛ" if out_sha == ref_sha else ("device-specific" if not reference_input else "НЕ СОВПАЛ")
        print(f"  {name}: {out_sha}  [{mark}]")
    print("Готово. Подпись/установка/публикация — вне этого скрипта.")


if __name__ == "__main__":
    main()
