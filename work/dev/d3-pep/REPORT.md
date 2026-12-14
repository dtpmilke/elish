# REPORT.md — БЛОК D3 «pep-v2» (файловый qcpep + данные PLL SM8250)

Песочница: `C:\elish-pc\work\dev\d3-pep\`. Планшет не трогался, ничего не подписывалось, оригиналы в `data\`,
`docs\` не менялись (все правки — только в песочнице). Python 3 на Windows (pefile 2024.8.26, capstone 5.0.7).

Исходные данные (пути на момент работы):
- установленный на планшете файл: `qcpep8250.st1-gpud-adsponly.signed.sys`, sha1 **1216D3CA2B8ABAF065079C6F3CFB5E0F239CE965**
  (копия `data\xe\elish-gpu\out\pep\`, рабочая копия в песочнице `qcpep8250.src1216.sys`);
- уже собранный icb3-b2: `data\xe\elish-gpu\pep\icb3-file\qcpep8250.icb3-b2.signed.sys`, sha1 **ACB46D6F…** (+ unsigned там же, **1EF5962E…**);
- памятные патчи GPU-прогонов (4 группы): icb3 (9 имён BCM), GEM 0x1c5bf8, QoS 0x1315b8, B2 0x12f0b0
  (docs/GPU-RUN12-2026-11-04.md, GPU-RUN15-2026-11-04.md);
- прочие памятные патчи: `data\xe\elish-pep\pepargs.sh`; исходники kona: `data\share\drv\linux-ref\xiaomi-elish-r-oss\drivers\clk\qcom\*-kona.c`
  (копии в `kona\`); live.dts (копия в песочнице).

---

## 1. (a) v2a — база icb3-b2 и состав патчей

### 1.1 ФАКТ: база icb3-b2 = 1216d3ca, diff = ровно 4 группы патчей + CheckSum + подпись

Побайтовый diff `qcpep8250.src1216.sys` (1216d3ca, signed) → `qcpep8250.icb3-b2.signed.sys` (acb46d6f, signed)
по общему префиксу до сертификатов (0x22c400) — **15 участков различий, все ожидаемые** (verify_v2a.py, вывод §1/§1a):

| File-off | RVA | Было | Стало | Что |
|---|---|---|---|---|
| 0x150..0x151 | — | 2 байта | — | PE CheckSum |
| 0x1a4..0x1a5 | — | `e0 08` | `00 09` | Security-dir Size (0x8e0→0x900) |
| 0x12e4b0..0x12e4b3 | 0x12F0B0 | `88 03 00 34` | `1c 00 00 14` | B2: cbz→b 0x12f120 |
| 0x1309b8..0x1309bb | 0x1315B8 | `f3 53 be a9` | `c0 03 5f d6` | QoS: стп→ret |
| 0x17c98e | 0x17EB8E | `32` | `35` | icb3 SH2→SH5 |
| 0x17c996 | 0x17EB96 | `33` | `34` | icb3 SH3→SH4 |
| 0x17c9ac..0x17c9ad | 0x17EBAC | `53 4e` | `43 4f` | icb3 SN3→CO3 |
| 0x17c9b2 | 0x17EBB2 | `34` | `33` | icb3 SN4→SN3 |
| 0x17c9b6 | 0x17EBB6 | `38` | `36` | icb3 SN8→SN6 |
| 0x17c9ba | 0x17EBBA | `39` | `37` | icb3 SN9→SN7 |
| 0x17c9be..0x17c9bf | 0x17EBBE | `31 31` | `38 00` | icb3 SN11→SN8 |
| 0x17c9c7 | 0x17EBC7 | `34` | `32` | icb3 SN14→SN12 |
| 0x17c9cf | 0x17EBCF | `35` | `31` | icb3 SN15→SN11 |
| 0x1c39fa | 0x1C5BF8 | `68` | `10` | GEM qword 0x9680000→0x9100000 |

Хвосты: сертификат 1216d3ca (0x22c400..0x22cce0, 0x8e0 байт) заменён сертификатом acb46d6f (0x22c400..0x22cd00, 0x900).
**Больше различий нет** — база подтверждена, лишних патчей в icb3-b2 нет.

### 1.2 ФАКТ: v2a = снятие подписи с acb46d6f, побайтно = эталонный unsigned 1EF5962E

Снятие подписи (обнуление Security-dir, обрезка до 0x22c400, пересчёт PE CheckSum) с acb46d6f даёт файл,
**байт-в-байт равный** `qcpep8250.icb3-b2.unsigned.sys` (1EF5962E) из icb3-file. Diff signed→unsigned-ref:
только CheckSum и Security-dir + удалённый серт (verify_v2a.py §2).

**Выход (a):** `qcpep8250.v2a.unsigned.sys`, размер 2278400 (0x22c400), sha1
**1EF5962EF7777283E4AC632BA4D18D2C23C24505**, PE CheckSum 0x22f1e7 (сверен с `pefile.generate_checksum()`).

### 1.3 ФАКТ: статус pepargs-патчей (важно для деплоя)

Проверка ВСЕХ RVA из `pepargs.sh` в 1216d3ca (verify_v2a.py §3, слова `ed` — dword LE):

- **уже в файле** (18 из 20 RVA): 0x1dc308, 0x19ff84, 0x117918, 0x1178f0, 0xf5ccc, 0x125ba0, 0x126174, 0x1263b8,
  0x126570, 0x126770, 0x126af0, 0x126e14, 0x127158, 0x12528c (40 байт), 0x20b5d8, 0x101e80, 0x5c50, 0xff7f0;
- **НЕ в файле** (остаются памятными): **0x145938** `d65f03c0` (AOP load_state → ret) и **0x215624** `14000005`
  (пропуск AcceptProcessorNotification);
- 2 записи `!ed [uc] …` — вне qcpep, не проверялись.

**Вывод:** v2a/v2b не включают эти 2 патча (по ТЗ v2a = ровно 4 группы «больше ничего»). После установки
файла памятные pepargs-патчи нужно продолжать накладывать (как минимум эти два), либо влить отдельным блоком —
в FOUNDATION-PLAN «Слой 2, порядок, п.1» есть ожидание «сверить, что включает и pepargs-патчи» — **не выполнено
в этом блоке, это осознанный предел ТЗ** (см. «что не сделано»).

---

## 2. (b) RE: config-writer PLL и источник 9 dword

Все адреса — VA при ImageBase 0x140000000 (= RVA + 0x140000000). Дизассемблирование — capstone (re_tools.py,
re_b1..re_b10.py, выводы в реальном времени; скрипты воспроизводимы).

### 2.1 ФАКТ: сами writer'ы

**FUN_140100770 (Lucid, RVA 0x100770)** — `(x0 = hw, x1 = blob)`, hw[0] = MMIO-база PLL; пишет через
FUN_1400fe898 (mmio-write):

| из blob (x1) | в регистр | регистр Lucid (clk-alpha-pll.h:111-126) |
|---|---|---|
| +0x00 | base+0x18 | CONFIG_CTL |
| +0x04 | base+0x1c | CONFIG_CTL_U |
| +0x08 | base+0x20 | CONFIG_CTL_U1 |
| +0x10 | base+0x24 | TEST_CTL |
| +0x14 | base+0x28 | TEST_CTL_U |
| +0x18 | base+0x2c | TEST_CTL_U1 |
| +0x20 | base+0x0c | USER_CTL |
| +0x24 | base+0x10 | USER_CTL_U |
| +0x28 | base+0x14 | USER_CTL_U1 |

Слоты blob +0x0c и +0x1c **не читаются** (структура 11 dword с двумя дырками = 9 используемых).

**FUN_1401011d0 (Zonda, RVA 0x1011d0)** — та же структура x1; пишет 7 dword по карте ZONDA
(clk-alpha-pll.h:127-139): +0x00/04/08→base+0x10/0x14/0x18 (CONFIG_CTL×3), +0x10/0x14/0x18→base+0x1c/0x20/0x24
(TEST×3), +0x20→base+0x0c (USER_CTL, одиночный).

### 2.2 ФАКТ: ops-таблицы и точка вызова

- ops-lucid @ **0x14019f960**, +0x60 = FUN_140100770; ops-zonda @ **0x14019f9f0**, +0x60 = FUN_1401011d0
  (дамп re_b2.py: слоты подтверждены побайтно; указатели на сами функции в файле есть только в этих слотах).
- Таблица Source** @ **0x1401993d0** (root 0x140189850 + 0x40, 18 указателей) — re_b5.py.
- Вызов config-writer (найден обратным срезом по `blr`, re_b8.py, контекст re_b9.py), **RVA 0xfe468..0xfe4a0**:

```
ldr  x22, [x21, #0xa0]     ; x22 = Source+0xA0 -> 9-dword config blob
cbz  x22, skip
add  x19, x21, #0x28       ; x19 = Source+0x28 (hw-вид: +0 = MMIO VA базы PLL)
ldr  x8,  [x19, #0x18]     ; = Source+0x40 = ops*
ldr  x23, [x8, #0x60]      ; ops[12] = config-writer
mov  x1, x22               ; аргумент: указатель на blob
mov  x0, x19               ; аргумент: hw
blr  x23
```

Тот же паттерн для ops[11] = FUN_140100740 (записывает CAL_L=base+8) с x1 = `[Source+0x78] + 0x10` — RVA
0xfd788..0xfd7c0 (там же видно: `tbnz w8, #0x1d` по Source+8 **пропускает** writer при бите 29 флагов —
это gpll0/gpll7/gpll9).

### 2.3 ФАКТ: где лежат 9 dword — поле Source+0xA0

Дамп всех Source (re_b10.py): поле **Source+0xA0** = указатель на общий Lucid-блоб **0x140171690** у 13 PLL
(cam_cc_pll0/1/3/4/5/6, disp_cc_pll0/1, gpu_cc_pll0/1, npu_cc_pll0/1, video_pll0) и на свой Zonda-блоб
**0x140170590** у cam_cc_pll2. У gpll0/gpll7/gpll9 Source+0xA0 = **NULL** (writer не вызывается вовсе).

Текущее содержимое блобов (8150/Trion-значения) против kona:

**Lucid 0x140171690:** cfg `0x20485699 / 0x00002267 / 0x00000024`, test `0 / 0x2 / 0x20`, user `0 / 0x805 / 0xd0`
**Zonda 0x140170590:** cfg `0x10000927 / 0x00000011 / 0x04300142`, test `0x04000400 / 0x4000 / 0`, user `0 / 0 / 0`

### 2.4 ГИПОТЕЗЫ (по краям разбора)

- Source+0x78, судя по вызову ops[11], — «текущая выбранная PLLConfig-запись» (у большинства стоит 0x140172480,
  у cam_cc_pll2 = её запись 0x14016fd70). Полный жизненный цикл не прослежен — для v2b не требуется.
- Дырки блоба +0x0c/+0x1c — вероятно, проекция kona `struct alpha_pll_config` (clk-alpha-pll.h) без полей
  l/alpha; соответствие «слот → имя kona-поля» установлено по сопоставлению регистров writer'ов с картой
  регистров Lucid/Zonda (§2.1) — оно однозначно.
- Профилирующий пролог `ldr x8,[…,#0x468]; mov x15,xN; blr x8` перед вызовом — не влияет на аргументы.

---

## 3. (c) v2b — config-тройки Lucid/Zonda из kona

(b) дал однозначное место (Source+0xA0 → блобы) → v2b сделан. Генератор `gen_sm8250_v2.py`:

1. Парсит `kona/*-kona.c` (структуры `static (const) struct alpha_pll_config`), формат полей —
   clk-alpha-pll.h (`config_ctl_val/hi/hi1`, `test_ctl_*`, `user_ctl_*`).
2. Флаг v2 подтверждён по live.dts:3688 `qcom,videocc-kona-v2`, :3701 `qcom,camcc-kona-v2` → для cam_cc_pll2
   взят `cam_cc_pll2_config_sm8250_v2` (camcc-kona.c:324-334), а не базовый (:309-322).
3. Локализует блобы в бинаре через таблицу Source** (не хардкод): сверяет ops-таблицу (Lucid/Zonda) и состав
   кластера; gpll0/7/9 пропускаются (NULL).
4. Пишет 9 dword в каждый блоб, пересчитывает PE CheckSum, без подписи.

### 3.1 Значения (перепроверено по исходникам kona — ФАКТ, пути в `kona\`)

**Lucid-тройка единообразна** для cam_cc_pll0/1/3/4 (camcc-kona.c:178-188/254-264/379-389/434-444), disp_cc_pll0/1
(dispcc-kona.c:209-219/243-253), gpu_cc_pll1 (gpucc-kona.c:69-79), video_pll0/1 (videocc-kona.c:123-133/157-167
и v2 :169-179), npu_cc_pll0/1 (npucc-kona.c:122-135/181-191):
`config_ctl = 0x20485699 / 0x00002261 / 0x329A699C`, `test_ctl = 0 / 0 / 0` (в kona не заданы),
`user_ctl_hi = 0x00000805`, `user_ctl_hi1 = 0`.

**Zonda cam_cc_pll2_config_sm8250_v2** (camcc-kona.c:324-334):
`config_ctl = 0x08200920 / 0x05002015 / 0x00000000`, `test_ctl = 0/0/0` (в v2 не заданы),
`user_ctl = 0x00000100`, `user_ctl_hi/hi1 = 0/0`.

**Расхождение user_ctl_val (ФАКТ по исходникам):** kona задаёт per-PLL: 0x3100 (cam_cc_pll0), 0x100
(cam_cc_pll1/3/4), 0 (disp/gpu/video/npu). Блоб в qcpep **общий на 13 PLL** → в v2b записано
`user_ctl_val = 0` (соответствует disp/gpu/video/npu и текущему значению блоба; для cam0/1/3/4 остаётся
расхождение с kona — см. «риски»). Остальные 8 полей единообразны и записаны точно по kona.

### 3.2 Таблица изменений v2a → v2b (полная, v2b_changes.txt)

| Поле | RVA | Было | Стало | Источник |
|---|---|---|---|---|
| config_ctl_val | 0x171690 | 0x20485699 | 0x20485699 (=) | Lucid, все |
| config_ctl_hi_val | 0x171694 | 0x00002267 | **0x00002261** | Lucid |
| config_ctl_hi1_val | 0x171698 | 0x00000024 | **0x329A699C** | Lucid |
| test_ctl_val | 0x1716a0 | 0 | 0 (=) | Lucid |
| test_ctl_hi_val | 0x1716a4 | 0x00000002 | **0** | Lucid |
| test_ctl_hi1_val | 0x1716a8 | 0x00000020 | **0** | Lucid |
| user_ctl_val | 0x1716b0 | 0 | 0 (=) | см. §3.1 |
| user_ctl_hi_val | 0x1716b4 | 0x00000805 | 0x00000805 (=) | Lucid |
| user_ctl_hi1_val | 0x1716b8 | 0x000000d0 | **0** | Lucid |
| config_ctl_val | 0x170590 | 0x10000927 | **0x08200920** | Zonda v2 |
| config_ctl_hi_val | 0x170594 | 0x00000011 | **0x05002015** | Zonda v2 |
| config_ctl_hi1_val | 0x170598 | 0x04300142 | **0** | Zonda v2 |
| test_ctl_val | 0x1705a0 | 0x04000400 | **0** | Zonda v2 |
| test_ctl_hi_val | 0x1705a4 | 0x00004000 | **0** | Zonda v2 |
| test_ctl_hi1_val | 0x1705a8 | 0 | 0 (=) | Zonda v2 |
| user_ctl_val | 0x1705b0 | 0 | **0x00000100** | Zonda v2 |
| user_ctl_hi_val | 0x1705b4 | 0 | 0 (=) | Zonda v2 |
| user_ctl_hi1_val | 0x1705b8 | 0 | 0 (=) | Zonda v2 |

Плюс PE CheckSum (0x150). Верификация `verify_v2b.py` (ИТОГ ДА): diff v2a→v2b — только эти поля и CheckSum;
gpll0/7/9 flags (bit29) не тронуты; L/alpha записи cam_cc_pll2 не тронуты; CheckSum совпадает с
`pefile.generate_checksum()`.

**Выход (c):** `qcpep8250.v2b.unsigned.sys`, размер 2278400 (0x22c400), sha1
**F52C4B62B4A0AF5A18C2C7EE3775B600E029B2E7**, PE CheckSum 0x235dac.

---

## 4. Файлы и sha1 выходов

| Файл | Назначение | sha1 |
|---|---|---|
| `qcpep8250.v2a.unsigned.sys` | **выход (a)** = icb3-b2 без подписи | 1EF5962EF7777283E4AC632BA4D18D2C23C24505 |
| `qcpep8250.v2b.unsigned.sys` | **выход (c)** = v2a + config-тройки | F52C4B62B4A0AF5A18C2C7EE3775B600E029B2E7 |
| `v2b_changes.txt` | таблица изменений v2a→v2b | 19D47C72AA1BDFC865631151FF61D055D1CD4BDE |
| `gen_sm8250_v2.py` | генератор v2b (воспроизводимый) | C28F826D0F49D85A5082D22BAB4B13576DC7905A |
| `verify_v2a.py` | сверка (a): база, 4 группы, pepargs, выпуск v2a | DDF80D27966852E14D87A2519756819FDD19E1EC |
| `verify_v2b.py` | сверка (c): diff v2a→v2b, CheckSum | A85B80269A744E89A1AE7ED725FC9B518AA2E482 |
| `re_tools.py`, `re_b1..re_b11.py` | инструменты RE (воспроизводят §2) | re_tools.py: 69F202296261D9A6BC8206579199A3EA433794DE |
| `qcpep8250.src1216.sys` / `qcpep8250.icb3-b2.*` / `qcpep8250.orig.sys` / `kona\*` / `live.dts` | рабочие копии исходников (не менялись) | 1216D3CA… / ACB46D6F…, 1EF5962E… / 7A245F46… |

**Diff:** оригиналы не изменены (правок в `data\`/`docs\` нет) → diff против оригиналов пуст. Полный дифф
v2a→v2b — `v2b_changes.txt` (таблица §3.2); дифф 1216d3ca→acb46d6f — таблица §1.1 (список RVA→было/стало).
Скрипты — новые файлы песочницы.

---

## 5. Как проверить на планшете (для координатора)

### 5.1 v2a (файловый icb3+GEM+QoS+B2)

1. Подписать `qcpep8250.v2a.unsigned.sys` (sha1 после подписи изменится) → поставить вместо qcpep8250.sys
   (rename + grant на папку). Загрузка **под kd, kd до загрузки, без live-команд icb3/GEM/QoS/B2**.
2. На начальном break (только чтение):
   - `db qcpep8250+0x17eb60 L0x78` — пул BCM уже ремаплен (SH5/SH4/CO3/SN3/SN6/SN7/SN8/SN12/SN11);
   - `dq qcpep8250+0x1c5bf8 L1` — `00000000`09100000`;
   - `u qcpep8250+0x1315b8 L1` — `ret`;
   - `u qcpep8250+0x12f0b0 L1` — `b 0x12f120`.
3. `g` → `[qcpep+1d4ea4]=2`, `[+1d4e74]=4`, батарея/Wi-Fi/USB/тач живы; после живого ICB проверить elishbat
   Guard (ожидаемо: elishbat Code 10 / 0xC0000182 — известная регрессия icb3, не блокер).
4. Памятные pepargs-патчи **продолжить накладывать** (в т.ч. 0x145938, 0x215624 — их в файле нет).

### 5.2 v2b (config-тройки PLL)

1. Ставится **поверх v2a** (v2b = v2a + блобы), подписать → деплой. Только под kd.
2. Проверка содержимого образа (до `g`, чтение): `dd qcpep8250+0x171690 L9` (Lucid-блоб) и
   `dd qcpep8250+0x170590 L9` (Zonda-блоб) = значения из §3.2.
3. После init PLL (живой kd): взять MMIO VA из Source+0x28 (поле переводится из PA в VA при init):
   - cam_cc_pll0: `dq qcpep8250+0x197740+0x28 L1` → VA; затем `dd <VA>+0x18 L6` и `<VA>+0x0c L3`;
   - disp_cc_pll0: Source `qcpep8250+0x196d70`, база 0xaf00000 (live.dts `qcom,dispcc`); 
   - cam_cc_pll2: Source `qcpep8250+0x19b540`, база 0xad02000 (Zonda-карта: `<VA>+0x10 L3`, `+0x1c L3`, `+0x0c L1`).
   Ожидаемо (Lucid): `0x20485699, 0x00002261, 0x329A699C, 0, 0, 0` по base+0x18..0x2c; user: `0, 0x805, 0` по
   base+0x0c..0x14. (Zonda): `0x08200920, 0x05002015, 0` по base+0x10..0x18; test `0,0,0`; USER_CTL=0x100.
   **ГИПОТЕЗА:** чтение MMIO в kd через этот VA доступно; альтернатива — `!dd /p <PA>`.
4. Функционально: дисплей не мигает при modeset (главный риск-сценарий found-pep), Wi-Fi/USB/тач живы,
   `[qcpep+1d4ea4]=2` (арбитр). Одна правка на загрузку: v2a и v2b ставить по-отдельности (сначала v2a прогон,
   затем v2b).

### 5.3 Откат

- v2b → вернуть v2a (или сразу 1216d3ca/acb46d6f); v2a → вернуть текущий 1216d3ca.
- Из kd: одна строка `.reboot` в `C:\kd\in.txt`, затем загрузить старый образ (v8g).
- После загрузки старого образа — снять `startoverride-fix.ps1` (Windows понижает старт драйверов).

---

## 6. Риски

1. **Высокий (v2b):** PLL-конфиги — неверные значения → нет lock / мигание и отказ дисплея/cam/video при
   modeset (found-pep, приоритет «Слой 2» №2). Смягчение: ставить под kd, отдельным прогоном, с готовым
   откатом на v2a. Значения сверены с kona-исходниками и live.dts v2 — но статически; железная проверка
   обязательна (kd read-back §5.2).
2. **Высокий (оба):** это загрузочный PEP-драйвер; BSOD-логи на UFS не пишутся. Первый запуск строго под kd.
3. **Средний:** файлы **неподписаны** — до подписи координатором не грузятся (или требуют test-signing).
4. **Средний (v2b):** общий Lucid-блоб на 13 PLL: user_ctl_val=0 расходится с kona для cam_cc_pll0 (0x3100)
   и cam_cc_pll1/3/4 (0x100). Влияние: потенциально неверная настройка вывода cam-PLL (камера и так не
   работает). Для disp/gpu/video/npu — точно по kona. Исправление в будущем — раздельные блобы per PLL.
5. **Средний (деплой v2a):** pepargs-патчи 0x145938 и 0x215624 остаются памятными (§1.3) — без них поведение
   load_state/AcceptProcessorNotification изменится относительно текущих прогонов.
6. **Низкий:** GEM-поле 0x1c5bf8 — файловое значение; остаточный риск неперезаписи из кода опровергнут
   сканами (icb3-file REPORT §3а) и живыми прогонами.
7. **Низкий:** сохранится регрессия icb3 — elishbat Code 10 / BATTC выгрузка (icb3-file REPORT §7.4).
8. **Низкий:** PE CheckSum пересчитан (сверен pefile), сигнатуры нет; интегральных самопроверок у драйвера нет.

---

## 7. Что не сделано

- **pepargs-патчи 0x145938 / 0x215624 не влиты в файл** (вне ТЗ «v2a = ровно 4 группы») — нужны памятные
  накладки или отдельный блок (в т.ч. для пункта 1 «Слоя 2» FOUNDATION-PLAN «…включает и pepargs-патчи»).
- **ftbl** — не трогали (по ТЗ; отдельный шаг 3 «Слоя 2»).
- **gpll0/gpll9** — не трогали (по ТЗ; подтверждено: Source+0xA0=NULL, bit29 флагов).
- **L/alpha записи** не трогали. Наблюдение (ФАКТ re_b5): запись cam_cc_pll2 (0x14016fd70) несёт L=0x32
  (960 МГц), тогда как kona v2-конфиг задаёт l=0x4B (1440 МГц дефолт v2); вне «config-тройки», но может
  влиять на стартовую частоту cam PLL при v2-кремнии — кандидат на отдельную проверку.
- **video_pll1** в qcpep отсутствует (нет Source) — его v2-конфиг не востребован.
- **npu_cc_pll custom_reg** (crc_reg_offset/crc_reg_val в npucc-kona.c) — не переносили (вне ТЗ).
- **Раздельные блобы PLL** (чтобы cam0 получил user_ctl=0x3100) — не делали (минимальность).
- Реальные регистровые read-back на железе и подпись/деплой — координатор.

---

## 8. Итог

(a) **ДА:** icb3-b2 собран на базе 1216d3ca и содержит ровно 4 группы патчей в памяти (побайтовая сверка,
12/12 пунктов). v2a = снимок подписи acb46d6f, побайтно = 1EF5962E. pepargs: 18/20 RVA уже в базе, 2 — нет.
(b) **ДА:** config-writer берёт 9 dword из блоба по полю **Source+0xA0** (Lucid — общий блоб 0x140171690,
Zonda — 0x140170590; у gpll0/7/9 NULL); вызов через ops[12] с x0=Source+0x28, RVA 0xfe468..0xfe4a0.
(c) **ДА:** gen_sm8250_v2.py записал config-тройки Lucid/Zonda (9 dword × 2 блоба, значения kona с учётом v2);
gpll/ftbl не тронуты. v2b sha1 F52C4B62…. Верификация: diff = ровно блобы + CheckSum.

---

## 9. D3b «v2b-min» — в блобы только НЕНУЛЕВЫЕ поля kona (поверх v2a)

Причина: v2b пишет в блобы все 9 dword, включая нули в поля, которые kona не задаёт. Но Linux пишет
в регистр ТОЛЬКО ненулевое поле config, а при уже включённом PLL — ничего. Значит правильный перенос
kona-конфигов в блобы qcpep = менять только те поля, которые kona задаёт ненулевыми; поля с kona=0
оставлять с текущими значениями блоба (8150/Trion). Так блоб перестаёт «занулять» то, что Linux
сознательно не трогает.

### 9.1 Обоснование по строкам clk-alpha-pll.c (kona/clk-alpha-pll.c, копия в `kona\`) — ФАКТ

- **clk_lucid_pll_configure:2021-2025** — первая же проверка:
  `if (lucid_pll_is_enabled(pll, regmap)) return;` — при уже включённом PLL Linux НЕ ПИШЕТ НИЧЕГО.
  Критерий включённости — **lucid_pll_is_enabled:2006-2019**: читает `PLL_MODE` и `PLL_OPMODE`,
  возвращает `(opmode & PLL_OPMODE_RUN) && (mode & PLL_OUTCTRL)` (OPMODE_RUN=0x1, строка 169; OUTCTRL=BIT(0), строка 18).
- **clk_lucid_pll_configure:2027-2071** — каждый регистр пишется только при ненулевом поле config:
  `if (config->l)` 2027, `if (config->cal_l)` 2030, `if (config->alpha)` 2035,
  `if (config->config_ctl_val)` 2037-2039, `if (config->config_ctl_hi_val)` 2041-2043,
  `if (config->config_ctl_hi1_val)` 2045-2047, `if (config->user_ctl_val)` 2049-2051,
  `if (config->user_ctl_hi_val)` 2053-2055, `if (config->user_ctl_hi1_val)` 2057-2059,
  `if (config->test_ctl_val)` 2061-2063, `if (config->test_ctl_hi_val)` 2065-2067,
  `if (config->test_ctl_hi1_val)` 2069-2071. Поле = 0 → `regmap_write` пропущен → регистр
  сохраняет текущее значение (в т.ч. выставленное загрузчиком).
- **clk_zonda_pll_configure:1132-1193 — перепроверено полностью:**
  - проверки `is_enabled` в НАЧАЛЕ zonda-configure **НЕТ** (в отличие от lucid:2024-2025) — функция
    сразу пишет поля (1135: `if (config->l)`, …, 1175);
  - семантика та же: пишется только ненулевое поле — `config_ctl_val` 1141-1143, `config_ctl_hi_val`
    1145-1147, `config_ctl_hi1_val` 1149-1151, `user_ctl_val` 1153-1155, `user_ctl_hi_val` 1157-1159,
    `user_ctl_hi1_val` 1161-1163, `test_ctl_val` 1165-1167, `test_ctl_hi_val` 1169-1171,
    `test_ctl_hi1_val` 1173-1175;
  - после записи полей zonda-configure ВСЕГДА гасит PLL и ставит STANDBY: BYPASSNL=0 (1177-1178),
    OUTCTRL=0 (1181-1182), `PLL_OPMODE=STANDBY` (1185), RESET_N=1 (1191-1192);
  - **clk_zonda_pll_is_enabled:1115-1130** существует (тот же критерий OPMODE_RUN && OUTCTRL) и
    подключён к ops (строка 1442), но сам configure его НЕ вызывает. Вызовы configure — только из
    probe: camcc-kona.c:2787-2790 (lucid pll0/1/3/4), :2792-2797 (zonda pll2; для v2 — через
    cam_cc_kona_fixup_konav2:2716-2719 с cam_cc_pll2_config_sm8250_v2) — тоже без проверок enabled.
- **Вывод:** min-правило «менять только ненулевые поля kona» = ровно семантика Linux-записи в регистры.
  Зануление полей с kona=0 (как в v2b) Linux не делает никогда — v2b-min от этого отказывается.

### 9.2 Что пишем (только ненулевые поля kona)

**Lucid-блоб общий на 13 PLL** (Source-кластер подтверждён gen'ом: cam_cc_pll0/1/3/4/5/6,
disp_cc_pll0/1, gpu_cc_pll0/1, npu_cc_pll0/1, video_pll0). kona задаёт конфиги для 11 из них
(cam_cc_pll5/6 и gpu_cc_pll0 отдельных kona-конфигов не имеют). Единообразные НЕНУЛЕВЫЕ поля
у всех 11 kona-конфигов (camcc:178-188/254-264/379-389/434-444, dispcc:209-219/243-253,
gpucc:69-79, videocc:123-133/169-179, npucc:122-135/181-191):

| Поле | Значение kona | Действие v2b-min |
|---|---|---|
| config_ctl_val | 0x20485699 | записать (уже равно значению блоба → диффа нет) |
| config_ctl_hi_val | 0x00002261 | записать (меняется) |
| config_ctl_hi1_val | 0x329A699C | записать (меняется) |
| user_ctl_hi_val | 0x00000805 | записать (уже равно значению блоба → диффа нет) |
| user_ctl_val | 0x3100/0x100/0 — разный per PLL | НЕ писать (неединообразно) → остаётся 0 |
| test_ctl_val/hi/hi1 | 0 (не заданы) | НЕ писать → остаются 0 / 0x2 / 0x20 |
| user_ctl_hi1_val | 0 (не задана) | НЕ писать → остаётся 0xd0 |

**Zonda cam_cc_pll2_config_sm8250_v2** (camcc-kona.c:324-334, флаг v2 по live.dts:3701):
ненулевые: `config_ctl_val=0x08200920`, `config_ctl_hi_val=0x05002015`, `user_ctl_val=0x00000100` —
писать. `config_ctl_hi1_val=0`, `test_ctl_* = 0` (в v2 не заданы), `user_ctl_hi/hi1 = 0` — НЕ писать
→ остаются прежние значения блоба (0x04300142 / 0x04000400 / 0x4000 / 0 / 0 / 0).

### 9.3 Таблица изменений v2a → v2b-min (все 5 dword + PE CheckSum)

| Поле | RVA | Было (v2a) | Стало | Источник |
|---|---|---|---|---|
| config_ctl_hi_val (Lucid) | 0x171694 | 0x00002267 | **0x00002261** | Lucid, все |
| config_ctl_hi1_val (Lucid) | 0x171698 | 0x00000024 | **0x329A699C** | Lucid, все |
| config_ctl_val (Zonda) | 0x170590 | 0x10000927 | **0x08200920** | Zonda v2 |
| config_ctl_hi_val (Zonda) | 0x170594 | 0x00000011 | **0x05002015** | Zonda v2 |
| user_ctl_val (Zonda) | 0x1705b0 | 0x00000000 | **0x00000100** | Zonda v2 |

Плюс PE CheckSum (0x150). **Не тронуто (прежние значения блоба = как в v2a и в текущем прошивочном):**
Lucid: config_ctl 0x20485699, test 0 / 0x2 / 0x20, user 0 / 0x805 / 0xd0;
Zonda: config_ctl_hi1 0x04300142, test 0x04000400 / 0x4000 / 0, user_hi 0, user_hi1 0.

**Разница с v2b:** v2b дополнительно занулял 6 dword (Lucid test_ctl_hi 0x2→0, test_ctl_hi1 0x20→0,
user_ctl_hi1 0xd0→0; Zonda config_ctl_hi1 0x04300142→0, test_ctl 0x04000400→0, test_ctl_hi 0x4000→0) —
эти зануления Linux бы не сделал; v2b-min их не делает. Для первого прогона предпочтительнее v2b-min.

Верификация `verify_v2bmin.py` (**ИТОГ ДА**): diff v2a→v2b-min — только эти 5 dword + CheckSum;
вне блобов ничего; gpll-флаги (bit29) и L/alpha-записи cam_cc_pll2 не тронуты;
**PE CheckSum = 0x23ac10 = pefile.generate_checksum()** (и = ручному пересчёту).

**Выход:** `qcpep8250.v2b-min.unsigned.sys`, размер 2278400 (0x22c400), sha1
**34EFABB780D2B594B3CB792A8DC06F896719D7EF**. Таблица изменений: `v2bmin_changes.txt`.
Генератор: `gen_sm8250_v2bmin.py` (воспроизводимый, блобы локализует через Source**, не хардкод).

### 9.4 Что ожидать в kd после init (read-back)

Содержимое образа (до `g`; L0xb — все 11 слотов блоба, включая дырки): `dd qcpep8250+0x171690 L0xb` =
`20485699 00002261 329A699C - 0 00000002 00000020 - 0 00000805 000000d0`;
`dd qcpep8250+0x170590 L0xb` = `08200920 05002015 04300142 - 04000400 00004000 0 - 00000100 0 0` (`-` = дырки +0x0c/+0x1c).

MMIO после init PLL (writer пишет все 9/7 полей блоба, см. §2.1):
- **Lucid: CONFIG_CTL_U = 0x2261, CONFIG_CTL_U1 = 0x329A699C — единственные новые значения**;
  прочие регистры = прежние: CONFIG_CTL=0x20485699, TEST_CTL=0, TEST_CTL_U=0x2, TEST_CTL_U1=0x20,
  USER_CTL=0, USER_CTL_U=0x805, USER_CTL_U1=0xd0.
- **Zonda: CONFIG_CTL=0x08200920, CONFIG_CTL_U=0x05002015, USER_CTL=0x100 — новые**;
  прочие = прежние: CONFIG_CTL_U1=0x04300142, TEST_CTL=0x04000400, TEST_CTL_U=0x4000, TEST_CTL_U1=0,
  USER_CTL_U=0, USER_CTL_U1=0.

### 9.5 Проверка «включён ли PLL» в qcpep (RE бинаря, только чтение) — РИСК

Linux-Lucid не трогает уже включённый загрузчиком PLL (guard lucid:2024-2025). Проверено, делает ли
так qcpep (re_b12.py / re_b13.py, выводы воспроизводимы; бинарь qcpep8250.v2a.unsigned.sys = тот же код):

- **ФАКТ: проверки MODE/OPMODE/STATUS перед вызовом config-writer'а НЕТ.** Функция-вызыватель
  (RVA 0xfe180, вызов writer'а 0xfe468..0xfe4a0) перед `blr ops[12]` читает только структуру Source:
  флаги +8 (бит7 — пропуск всего, бит29 — gpll0/7/9, 0xfe430), +0x48 (бит0 — см. ниже), указатели
  +0x10/+0x78/+0xa0. Ни одного чтения MMIO-базы PLL с офсетами MODE (+0x00) / STATUS (+0x30/+0x38) /
  OPMODE (+0x38/+0x28) в окне функции нет.
- **ФАКТ: сами writer'ы — чистые write-циклы.** FUN_140100770 (Lucid, 0x100770): 9 вызовов
  mmio-write FUN_1400fe898, чтения только из блоба (x1) и hw[0] (x0); FUN_1401011d0 (Zonda, 0x1011d0):
  7 вызовов mmio-write. Проверок enabled внутри нет. В отличие от Linux, qcpep-writer пишет ВСЕ поля
  блоба безусловно (пропустить нулевое нельзя — отсюда и появился v2b-min на стороне данных).
- Единственное похожее: при бите 0 флага Source+0x48 (0xfe454..0xfe464) до writer'а вызывается
  FUN_1400fe7c8(hw, 1) — это диспетчер ops[0x18] (0xfe7c8: `ldr x20,[ops,#0x18]; blr x20` с
  аргументами hw,1), результат игнорируется; это НЕ проверка статуса PLL.
- **Следствие (отдельный риск):** qcpep перепрограммирует работающий PLL, включая дисплейный,
  оставленный UEFI/XBL (включённый = OPMODE_RUN && OUTCTRL). v2b-min смягчает последствия (пишет
  минимум полей, значения согласованы с kona), но не устраняет сам факт записи в живой PLL.
  Смягчение — как и раньше: прогон под kd, откат на v2a, внимание на дисплей при modeset.

### 9.6 Файлы D3b и sha1

| Файл | Назначение | sha1 |
|---|---|---|
| `qcpep8250.v2b-min.unsigned.sys` | **выход D3b** = v2a + только ненулевые поля kona | 34EFABB780D2B594B3CB792A8DC06F896719D7EF |
| `v2bmin_changes.txt` | таблица изменений v2a→v2b-min | 83A0D7EBA22749C5BD7007E7A4599E2C9C9D0294 |
| `gen_sm8250_v2bmin.py` | генератор v2b-min (воспроизводимый) | F1930C2361A5A113DC00EE9287C0A70D3B9CEFCB |
| `verify_v2bmin.py` | сверка: diff, CheckSum=pefile, «не тронуто» | 383AE794A9F7029BD5AC7E7CC9F98ECDD5843C30 |
| `re_b12.py` / `re_b13.py` | RE: проверка enabled в qcpep (§9.5) | 09B3999F00197B5303363E2FBA477265969646C0 / CA0E03966B7915BFF7C51364A035740170BB0284 |

Оригиналы вне песочницы не изменены (diff против `data\`/`docs\` пуст); дифф v2a→v2b-min —
таблица §9.3 (единственные изменения в бинаре + CheckSum).

### 9.7 Как проверить на планшете (добавка к §5.2)

1. Подписать `qcpep8250.v2b-min.unsigned.sys` → поставить поверх v2a (отдельная загрузка, под kd,
   kd до загрузки). Одна правка на загрузку.
2. До `g`: `dd qcpep8250+0x171690 L9` и `dd qcpep8250+0x170590 L9` = значения §9.4.
3. После init (живой kd, MMIO VA из Source+0x28): **CONFIG_CTL_U=0x2261, CONFIG_CTL_U1=0x329A699C**
   (Lucid, base+0x1c/0x20); остальные регистры PLL = прежние значения (§9.4). Zonda (cam_cc_pll2):
   CONFIG_CTL=0x08200920, CONFIG_CTL_U=0x05002015, USER_CTL=0x100, прочие = прежние.
4. Функционально: дисплей не мигает при modeset (риск §9.5 — запись в потенциально работающий PLL),
   Wi-Fi/USB/тач живы, `[qcpep+1d4ea4]=2` (арбитр).
5. Откат: вернуть v2a (или 1216d3ca/acb46d6f); из kd — `.reboot` одной строкой в `C:\kd\in.txt`;
   после загрузки старого образа снять `startoverride-fix.ps1`.
