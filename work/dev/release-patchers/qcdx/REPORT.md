# qcdx apply_chain.py — отчёт (2026-11-17, offline, stdlib)

## Вывод

**Все стадии воспроизведены побайтно.** Единый патчер `apply_chain.py` (только stdlib:
struct/hashlib/argparse/os/sys) воспроизводит unsigned-цепочку вендорский оригинал → p1v
(25 стадий основной цепи) и боковые/резервные цели p1e (от p1c), p1s/p1t (от p1r).
Каждая стадия совпала с unsigned-эталоном по sha1 **и побайтно** (`--verify-dir out/refs`,
копии эталонов). Финальный sha1 == приёмочный:

```
3858ca933d6af964390cb3f976257168680e329a  (== work/dev/p1v/qcdxkm8250-s4a-p1v.unsigned.sys)
```

Устройство, подпись, сеть не использовались; существующие файлы не менялись;
персональные данные в скрипт/отчёт не вносились. Выходы — в `out/`.

## Запуск (приёмка выполнена самим агентом)

```
cd C:/elish-pc/work/dev/release-patchers/qcdx
python apply_chain.py \
  --orig C:/elish-pc/data/share/drv/kona/Drivers/Graphics/DXKM/qcdxkm8250.sys \
  --gmu  C:/elish-pc/work/dev/d6-gpu/a650_gmu.bin \
  --sqe  C:/elish-pc/work/dev/d6-gpu/a650_sqe.fw \
  --out  out/qcdxkm8250-s4a-p1v.unsigned.sys --verify-dir out/refs
```

Результат: 25/25 стадий OK, выход 2 905 088 Б (0x2c5400), sha1 3858ca93…, PE checksum
0x002d2ef0 (stored == calc). Дополнительно проверены `--stop-at p1e/p1s/p1t/p1l/v2m`
(все совпали с эталонами), прогон без `--verify-dir` (гейты по встроенной таблице sha1,
тот же финальный хеш).

## Хеши ожидание/факт по стадиям (все совпали)

Вход: orig sha1 `acb5d43fdae36840f0950489ef55ef20cdd33b5e` (2 912 864 Б, checksum 0x2c83ef),
sha256 `ff4846e4…`; a650_gmu.bin `c744acb1…` (41 548 Б = 0x2893 dw); a650_sqe.fw `130a0df5…` (31 632 Б).

| Стадия | sha1 ожидание = факт | PE checksum | Эталон (источник копии в out/refs) |
|---|---|---|---|
| v2a | e0ae8c1e766233365ed2c35a2134fb2eb558d691 | 0x002ca5ad | data/xe/elish-gpu/out/qcdxkm8250.v2a.unsigned.sys |
| v2d | e34ca721096148edf0fdeac0c5e69fe645300fee | 0x002c77e6 | …v2d-nowinsec.unsigned.sys |
| v2e | 4685d7ede5edb409c8666acf558cb561d7c26564 | 0x002cc7c8 | …v2e-cleanup.unsigned.sys |
| v2g | 8d38410a351a839e8d24b0858e4363921daf2ff2 | 0x002cc7e8 | …v2g-cleanup-minor2.unsigned.sys |
| v2h | 575ffd2f400c11d2df603bad2b0a2c1c3079c34e | 0x002c7f02 | …v2h-eventonly.unsigned.sys |
| v2i | 74eee9a0872174c32f5524fe485c43212804d2fe | 0x002cef02 | …v2i-norpmhwake.unsigned.sys |
| v2j | fe7d6b157c4724caa9f6ec5d2fcc957ab5b2eefd | 0x002cb6bc | …v2j-interfacezero.unsigned.sys |
| v2k | 9e39d88275ac3066869cbe6d99d0919d6b433f2f | 0x002cbb3e | …v2k-gmusize.unsigned.sys |
| v2l | b64fd3985310c079d404334be92182b84ecbb7a6 | 0x002ce818 | …v2l-gmu650.unsigned.sys |
| v2m | d747f5f9ea92df4dfee4e06b8478ee5c35c091da | 0x002d2814 | …v2m-cm3reset.unsigned.sys (== d6-gpu копия) |
| s3  | 6924c4adea5fa5664dc94fa364e08eb50f70d1e2 | 0x002cd1da | work/dev/d6-gpu/qcdxkm8250.s3-sqe650.unsigned.sys |
| s4a | ca149837c143a4177421ebd315c02228cef2cd2a | 0x002cd1db | work/dev/d6-gpu-s4/out/qcdxkm8250.s4a-unsigned.sys |
| p1b | 73720fb0c02d3419ec368e3eecd220af2127a256 | 0x002d39ea | work/dev/gpu-qcdx-p1b/out/…p1b.unsigned.sys |
| p1c | 64d18f2be7de0dc33b9e1720515bcf82cdd01b70 | 0x002cc231 | work/dev/gpu-qcdx-p1c/out/…p1c.unsigned.sys |
| p1g | b7c3ea50f0318f28b0dd3db461df6cdc49b16712 | 0x002cc247 | work/dev/p1g/…p1g.unsigned.sys |
| p1h | 3efc8dc92e7e0918d9d78a54852cf943b559930d | 0x002c6248 | work/dev/p1h/… |
| p1i | 7f168f051c360abbaca6fe2c06ff99142cc61776 | 0x002c60e8 | work/dev/p1i/… |
| p1j | f50780246c6ef632c2e532597a4d7d7baca3b62f | 0x002d21ca | work/dev/p1j/… |
| p1k | 4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76 | 0x002c7b3d | work/dev/p1k/… |
| p1l | 2be0ee242c9a8bd6da7640ce17f7e28603efddbb | 0x002cbccb | work/dev/p1l/… |
| p1m | 8a4871ab7b23de0ce5f18848e82fbbd286c7ccc2 | 0x002c6f58 | work/dev/p1m/… |
| p1n | 64bc9507e8886f76a976a0392ce584d3917b4811 | 0x002c6ef8 | work/dev/p1n/… |
| p1q | 442b5889b833021bffd41fd372b186b8ea520214 | 0x002c81ba | work/dev/p1q/… |
| p1r | a5d2903e7e0881ee756410f0229ac0b6e35bc871 | 0x002d37f8 | work/dev/p1r/… |
| p1v | 3858ca933d6af964390cb3f976257168680e329a | 0x002d2ef0 | work/dev/p1v/… |
| p1e (боковая от p1c) | 5f400a98339d621c050243dc5df8098bd2f44c5a | — | work/dev/p1e/… |
| p1s (резерв от p1r) | a86d4a57c5bb6c8fdacf84da6a0751e1ad15bc5a | — | work/dev/p1s/… |
| p1t (резерв от p1r) | 0d3929f717da8ddde3e889bd8085e513a49667d5 | — | work/dev/p1t/… |

Расхождений с эталонами нет (0 байт диффа на каждой стадии).

## Методика и источники правок

Правки взяты из скриптов стадий и таблицы B (work/tasks/modules-audit-20261115/B-gpu-display-kd.md
§«Цепочка p1l»), НЕ из диффов эталонов; диффы использовались только для сверки полноты
набора правок (каждая пара соседних эталонов отличается ровно документированными словами
+ checksum). Источники по стадиям:

- v2a: data/xe/elish-gpu/work (копия d6-gpu/patch_qcdxkm_v2.py), 2 слова + checksum.
- v2d: tools/patch_qcdxkm_v2d.py; v2e: work/cleanup-20261103/patch_qcdxkm_v2e_cleanup.py (7 слов).
- **v2g: скрипта нет** — таблица B: RVA 0xacb88 `52800033→52800053` (mov w19,#1→#2); сверено диффом v2e→v2g.
- v2h: work/v2g-fail-20261103/patch_qcdxkm_v2h.py в режиме **--event-only** (6 слов; SKIP2020
  @0x2b6504 НЕ применяется — эталон цепи именно eventonly).
- v2i: work/v2i-20261103/patch_qcdxkm_v2i.py (nop @PAGE 0x2bc214); v2j: work/v2j-20261103/… (bl 0x9c20 = 0x97f50704).
- v2k: work/v2k-20261104/patch_gmu_family57.py (2× csel→mov); v2l: work/v2l-20261104/patch_v2l.py
  (GMU слот RVA 0x171790, 0x32ED dw = gmu+нули; длина 0x2bbc24 → mov w23,#0x2893; chipid 0x2bc938/0x2bc940).
- v2m: work/v2m-20261104/patch_v2m.py (str w23,[x9,#0x3c0]→[x9]).
- s3: d6-gpu/build_s3.py (s1/s2 идемпотентны — уже в v2m; SQE образ A @RVA 0x19e588, 0x7C18 Б =
  a650_sqe.fw[4:]+нули; обёртка 016dc079/010026de и образ B не трогаются).
- s4a: d6-gpu-s4/tools/patch.py (1 байт: b 0x2b55b4→0x2b55b8 @0x2b5594).
- p1b: gpu-qcdx-p1b/patch_me_init.py (E1/E2/E3 + secdir=0 + усечение до 0x2c5400 + checksum;
  документированное отклонение E3: слова 0x9100D020 в образе нет, реальная инструкция 0x910011C0).
- p1c: gpu-qcdx-p1c/build_p1c.py (SQE слот целиком с начала: fw[4:]+нули, 39 800 Б, обёртка снята).
- **p1e/p1g: скриптов нет** — таблица B: p1g RVA 0x2b42a4 `b9210509→b921051f` (str w9→str wzr,
  CP_CHICKEN_DBG=0); p1e/p1h литерал RVA 0x2bb0b4 `00650001→0065A001` (байт файла 0x2270b5).
  p1h: build_p1h.py (перенос байта из p1e). Сверено диффами p1c→p1g, p1c→p1e, p1g→p1h.
- p1i/p1j: build_p1i.py (CP_PROTECT_CNTL=0), build_p1j.py (SupportsCacheCoherency=0).
- p1k/p1l: build_p1k.py/build_p1l.py — capstone в оригиналах только для проверки текста
  инструкций; готовые слова взяты из скриптов/таблицы B (старые слова p1k сверены с эталоном p1j:
  a9027d3f / f900193f / 2906b80e).
- p1m: build_p1m.py (SKIP-B3 + QCR: 3 детура @0x29c604/0x295030/0x295058, пещеры
  0x355720/0x355740/0x355760, PAGE VirtualSize 0xf7714→0xf7800, контекст + .reloc-гейты).
- p1n: build_p1n.py (mov w10,#3→#0 @0x2b6e2c, IFPC выкл.; контекст 16 слов).
- p1q: build_p1q.py (Alignment ≥64 КиБ: bl 0x9403c985 @0x26316c → пещера 0x355780, 5 слов;
  контекст 26 слов, нулевой хвост PAGE с 0x355770).
- p1r: build_p1r.py (эмиттер 0x1dfb8: 28 слов @0x1e014..0x1e080 = WAIT_FOR_ME +
  EVENT_WRITE CACHE_INVALIDATE + прежний REG_TO_MEM + 8 nop; резерв кольца 0x1c6fc/0x1c704 +9/+13→+12/+16).
- p1v: build_p1v.py (CM3_CFG=0x4052 перед снятием сброса CM3: hook 0x2bca18 → b 0x3557a0,
  пещера 0x3557a0 4 слова; **сдвинута с 0x355780 из p1o из-за конфликта с пещерой p1q**;
  контекст 40 слов + литералы + earlier_patches_ok + нулевой хвост 0x355794..0x355800).
- p1s/p1t (резерв): build_p1s.py/build_p1t.py — переписанное начало эмиттера (23/26 слов),
  резерв +15/+19 и +18/+22, у p1t ещё бюджет D @0x1dfa4/0x1dfa8 (4/8→10/14).

PE checksum пересчитывается вручную (16-битная LE-сумма с обнулённым полем + размер файла) —
совпадает с pefile.generate_checksum на всех 28 эталонах (stored == calc проверено гейтом).
RVA→файл отображается по таблице секций PE (не хардкодом): .text file=RVA−0x1A00,
PAGE RVA−0x94000, .rdata RVA−0x1C00, .data RVA−0x2800 — правила из брифа подтверждены,
но применяются только в пределах своих секций (см. ниже).

## Гейты и негативные проверки (выполнены)

- sha1+sha256+размер оригинала, sha1+размер прошивок на входе;
- sha256 базы стадии там, где его проверял исходный скрипт (v2d…s3, p1b — константы из скриптов);
- старые слова/байты каждой правки, контекстные слова, нулевые хвосты PAGE, близость .reloc;
- stored PE checksum == calc на входе и выходе каждой стадии;
- sha1 результата == эталон (встроенная таблица) + побайтная сверка при --verify-dir;
  при расхождении — остановка и точный дифф (файловый offset, RVA/секция, эталон/получилось).

Негативные тесты (все остановились с exit 2, выход не записан):
1. оригинал с flipped-битом → «оригинал: sha1 … != acb5d43f…»;
2. a650_sqe.fw вместо a650_gmu.bin → «a650_gmu.bin: sha1/размер не совпали»;
3. испорченный эталон p1v в --verify-dir → «файл-эталон … имеет sha1 … != ожидаемый 3858ca93…»;
4. unit-проверка byte_diff_report: корректно печатает offset/RVA/эталон/получилось.

## Расхождения и уточнения к брифу/таблице B

1. **p1c НЕ требует подписанного p1b.** build_p1c.py читает оба файла, но базой берёт
   unsigned (`base = rd(P1B_UNS)`); подписанный только гейтуется. Байтовые правки полностью
   применимы к unsigned p1b — воспроизведено, sha1/p1c-эталон совпал.
2. **Атрибуция секций в таблице B неточна для части RVA**: правило «.text file=RVA−0x1A00»
   верно только для RVA < 0x14a000. Сайты v2a (0x2aee94/98), v2d (0x29b008/014),
   v2k (0x29b614/6a4), p1j (0x261820) лежат в **PAGE** (file=RVA−0x94000). В патчере
   маппинг через таблицу секций, поэтому это не влияет на результат.
3. v2h цепи — именно **eventonly**-вариант (без SKIP2020 @0x2b6504); полный вариант v2h
   скрипта в цепочку не входит.
4. Семантические проверки оригинальных скриптов (capstone-эмуляция p1q/p1r/p1v, CFG-анализ,
   отрицательные контроли) в едином патчере **не воспроизводятся** — они требуют capstone и
   нужны для обоснования правок, а не для сборки. Байтовая идентичность всем эталонам
   доказана sha1 + побайтной сверкой; контекстные слова/хвосты/reloc-гейты перенесены.
5. s3-base в d6-gpu-s4/out побайтно равен s3-эталону d6-gpu (sha1 6924c4ad…) — расхождения нет.

## Открытые вопросы

- Нужность SKIP-B3/QCR (p1m), IFPC-off (p1n), CM3_CFG (p1v) на железе не проверялась
  (B §«Не проверено»; устройство вне задачи). Статус GPU «частично, TDR 4–12 мин» не менялся.
- p1o/p1p/p1u/p1d/p1f/p2 — мёртвые/боковые ветки, в цепь не входят (p1o реализован внутри
  p1v со сдвигом пещеры; отдельные стадии не делались — вне брифа).
- out/refs/ содержит копии вендорских unsigned-бинарников (~80 МБ) — **не публиковать**
  (B §«Блокеры публикации»: вендорские бинарники). При публикации патчера папку refs исключить.
- Подпись/деплой/публикация — отдельные решения пользователя (вне задачи).

## Файлы

- `apply_chain.py` — единый патчер (CLI: --orig --gmu --sqe --out [--stop-at] [--verify-dir]).
- `out/qcdxkm8250-s4a-p1v.unsigned.sys` — финальный выход приёмки (sha1 3858ca93…).
- `out/stop-p1e.sys`, `out/stop-p1s.sys`, `out/stop-p1t.sys` — выходы боковых/резервных целей.
- `out/refs/` — копии 28 unsigned-эталонов для побайтной сверки (не публиковать).
- `REPORT.md` — этот отчёт.
