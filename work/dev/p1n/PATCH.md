# p1n = p1m + умолчание A6x\SleepMode 3 → 0 (IFPC выкл.), 2026-11-15

Вход: p1m unsigned `8a4871ab7b23de0ce5f18848e82fbbd286c7ccc2` (подписанный p1m A6F4CBF7).
Выход: `qcdxkm8250-s4a-p1n.unsigned.sys` sha1 `64bc9507e8886f76a976a0392ce584d3917b4811`, 2905088 б, PE checksum 0x2c6f58 → 0x2c6ef8.
Сборка: `python work/dev/p1n/build_p1n.py` (нужен capstone в user site, без `-I`).

## Правка (одна)
| RVA | файл | было | стало |
|---|---|---|---|
| 0x2b6e2c (PAGE) | 0x222e2c | `5280006a` mov w10,#3 | `5280000a` mov w10,#0 |
Байтовый diff с p1m: 0x150–0x151 (checksum) и 0x222e2c.

## Почему здесь
0x2b6de0: `blr [H+0x198]`(=qcdx+0x26c770 по E1cu) с ("A6x","SleepMode",&out) → w8; `csel w9,w10,w8,lt` (ошибка чтения → w10); `cmp w9,#6; csel w8,w10,w9,hi` (>6 → w10); `bfxil [H+0x1080] нибл0 ← w8`. w10 после 0x2b6e40 не читается (переопределён на 0x2b6e98). Ключа нет ни в ACPI (live DSDT A6x: DisableICG/GmuCG/GmuACD/EnableFallback…/DisableCPCrashDump), ни реестр не берётся (E1cu: [H+0x1080]=146bfe73 ниббл 3 при SleepMode=0 в DxKMD\A6x).
Ожидание: ниббл 0 ⇒ GMU+0x1e300 (PWR_COL_INTER_FRAME_CTRL) = 0x09c40400 вместо 0x09c40407 (статика p1l, PLAN.md раздел IFPC).

## Риски (сверка)
- При ниббле ≤2 не пишется GPUCC+0x100c=0x00778001 (0x2bd150..0x2bd160) — поведение старта GMU не проверено.
- Все потребители ниббла [H+0x1080]&0xf (0x2b55d8, 0x2bc830..0x2bc85c и др.) — проверить, что 0 — штатное значение, а не «не инициализировано».

## Приёмка
Под kd, preset-e1cu.kd без записи реестра: [SLEEP-OBS] [H+0x1080]&0xf == 0, SA-DDI-RET 0, картинка K81. Затем NODEBUG при условиях B1 + D3D11-тест, 30 мин.
