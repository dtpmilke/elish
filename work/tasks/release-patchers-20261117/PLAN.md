# План: закрытие пп. 8 и 10 аудита Qwen (единые патчеры, SIGNED.md, README релиза)

Статус на 2026-11-17 ~01:00: **разведка входов завершена, исполнение НЕ начато** (агенты не запущены, файлы не менялись). Продолжить 18.11. Основание: work/tasks/qwen-review-20261117/QWEN-SUBSYSTEMS-AUDIT.md §9 пп. 8, 10 (пп. 1–7 уже закрыты 17.11). П. 9 (bt-d3: гипотеза ключа класса) закрывается ТОЛЬКО на планшете (bt-d3-inspect + Procmon boot log/DbgPrint) — остаётся координатору, в этот план не входит.

Правила: только stdlib Python (на ПК python 3.13.7); без подписи, без устройства (adb/fastboot/ssh), без сети; новые файлы — только в выделенных папках; персональные данные (серийник планшета/SoC, MAC, IP, ключи) в новые скрипты/отчёты не писать; существующие скрипты не менять, кроме BT-гейтов (там это сама задача, поведение сохранить, воспроизведение сверить до/после). Терминал Git Bash, нативным программам пути C:/...

## Организация

- Код: `work/dev/release-patchers/{qcdx,qcpep,dsdt,qcwlan,bt}/`, в каждой — скрипт + REPORT.md (вывод, хеши ожидание/факт по стадиям, расхождения, открытые вопросы — формат docs/TASK-WORKFLOW.md).
- Исполнение: 3 фоновых агента (qcdx, qcpep, dsdt — брифы ниже, запускать ОДНИМ сообщением, mode=acceptEdits, run_in_background=true); координатор (я) параллельно делает qcwlan + BT-гейты + SIGNED.md + README.
- Приёмка: запустить каждый патчер самому, сверить финальные sha1 с эталонами (trust but verify), сводный REPORT.md в корне release-patchers/, затем обновить: записку §9 (закрыть 8/10), MODULES «Работы до релиза» п.3 и строку SIGNED.md, верх NEXT.md.
- Задачи в трекере сессии 17.11: #5 qcdx, #6 qcpep, #7 DSDT, #8 qcwlan+BT, #9 SIGNED.md, #10 README, #11 приёмка (все pending).

## 1. qcdx apply_chain.py (агент; самое большое)

Цель: один stdlib-патчер `work/dev/release-patchers/qcdx/apply_chain.py`, воспроизводящий unsigned-цепочку от оригинала до **p1v**, с sha1-гейтами входа и каждой стадии.

Входы (проверены 17.11):
- Оригинал: `data/share/drv/kona/Drivers/Graphics/DXKM/qcdxkm8250.sys`, sha1 `acb5d43fdae36840f0950489ef55ef20cdd33b5e`, sha256 `ff4846e4533708e4efd3a18971eefcd2ea438b10d31f266d569c65d9eae70ed5`, 2 912 864 Б, PE checksum 0x2c83ef. Копии: data/share/drv/signed/qcdx/, data/xe/elish-gpu/ref/, work/bin/.
- Прошивки: `work/dev/d6-gpu/a650_gmu.bin` (sha1 c744acb1…), `work/dev/d6-gpu/a650_sqe.fw` (130a0df5…).
- **Таблица правок orig→p1l**: work/tasks/modules-audit-20261115/B-gpu-display-kd.md §«Цепочка p1l» (RVA, было→стало, итерация). Смещения секций: .text file=RVA−0x1A00, PAGE RVA−0x94000, .rdata RVA−0x1C00, .data RVA−0x2800.
- Цепочка: orig → v2a → v2d → v2e → v2g → v2h → v2i → v2j → v2k → v2l → v2m (d747f5f9) → s3 (6924c4ad) → s4a (ca149837) → p1b (73720fb0) → p1c (64d18f2b) → p1g (b7c3ea50) → p1h (3efc8dc9) → p1i (7f168f05) → p1j (f5078024) → p1k (4db6951e) → p1l (2be0ee24) → **p1m → p1n → p1q → p1r → p1v** (хеши unsigned p1m+ брать из файлов). p1e (5f400a98) — боковая от p1c, её байт перенесён в p1h; p1s/p1t — резерв, опциональные цели (--stop-at).
- Скрипты стадий: `work/dev/p1{b,c,g,h,i,j,k,l,m,n,q,r,v}/build_p1*.py` + `PATCH.md` + эталоны `qcdxkm8250-s4a-p1X.unsigned.sys` (лежат прямо в папках p1m/p1n/p1q/p1r/p1v; у ранних — искать в out/). v2a–v2m: `data/xe/elish-gpu/work/` (patch_qcdxkm_v2.py и др.; часть требует pefile/capstone — в едином патчере НЕ использовать, брать байты из таблицы B и скриптов). s3: `work/dev/d6-gpu/build_s3.py`; s4a: `work/dev/d6-gpu-s4/tools/patch.py`. Подписанные эталоны: work/dev/signed/qcdxkm8250-s4a-p1X.sys + SIGNED.md.
- Подводные камни (из B): **v2g/p1e/p1g скриптов нет** — правки в таблице B (v2g: 0xacb88 mov w19,#1→#2; p1e/p1h: литерал 0x2bb0b4 0x00650001→0x0065A001; p1g: 0x2b42a4 str w9,[x8,#0x2104]→str wzr). p1b: secdir=0 + усечение до 0x2c5400 + PE checksum. **p1c собирался из ПОДПИСАННОГО p1b** — проверить, что байтовые правки применимы к unsigned (сверить с эталоном p1c unsigned). p1k/p1l скрипты используют capstone — брать готовые слова из таблицы B. Прошивки: v2l GMU 0x171790 (0x32ED dw, a650_gmu.bin+нули), 0x2bbc24 длина 0x32ed→0x2893, chipid 0x2bc938/0x2bc940; s3 SQE 0x19e580+8 (0x7C18 Б, fw[4:]); p1c SQE 0x19e580 (39800 Б, снять обёртку 016dc079/010026de, fw[4:] с начала слота).
- Стадии p1m+ (брать из build_p1*.py/PATCH.md, сверено по NEXT): p1m = p1l + SKIP-B3 + QCR-подмена (4 инструкции @0x295028..); p1n = p1m + `mov w10,#0` @0x2b6e2c (IFPC выкл.); p1q = p1n + Alignment ≥64 КиБ (H64/CCU); p1r = p1q + WAIT_FOR_ME + CACHE_INVALIDATE после смены корня (эмиттер 0x1dfb8, пакет 3 слова→4); p1v = p1r + p1o (CM3_CFG=0x4052 перед стартом GMU; пещера сдвинута с 0x355780 из-за конфликта с p1q).
- CLI: `python apply_chain.py --orig <sys> --gmu <bin> --sqe <fw> --out <sys> [--stop-at <стадия>] [--verify-dir <каталог эталонов>]`. Гейты: sha1 оригинала и FW на входе; sha1 каждой стадии при наличии эталона; PE checksum пересчитывать вручную (stdlib).
- **Приёмка**: финальный sha1 == sha1(`work/dev/p1v/qcdxkm8250-s4a-p1v.unsigned.sys`); по стадиям — совпадение с unsigned-эталонами. Если стадия не воспроизводится — честный REPORT с точным байтовым диффом к эталону и причиной, НЕ подгонять гейты.

## 2. qcpep единый патчер (агент)

Цель: `work/dev/release-patchers/qcpep/patch_qcpep_chain.py`: вендорский оригинал → stage1 → 1216D3CA → v2a (icb3+GEM+QoS+B2) → merged (+LPI), stdlib, sha1-гейты.

Входы (проверены):
- `data/xe/elish-pep/`: qcpep8250.orig.sys, patch_qcpep.py (stage1), gen_sm8250_fix.py, sm8250_fix*.json, варианты patched-st1/full/proc.
- `work/dev/qcpep-icb/`: patch_qcpep.py, qcpep8250.src.sys, REPORT.md, verify_out.py.
- `work/dev/qcpep-lpi/`: patch_qcpep_lpi.py, out/, REPORT.md, verify_qcpep_lpi.py.
- `work/dev/qcpep-merged/`: merge.py, verify.py, **эталон qcpep8250-merged.unsigned.sys (sha1 10aecd0d…; signed E5048729)**.
- Каталог правок с RVA: work/tasks/audit-20261116/S1-qcpep-power.md §1: база 1216D3CA = 232 участка к вендору 934DE258 (GPUCC 0x02c9→0x03d9, 0xff7f0 nop, 0xf5ccc ret0, 0x5c50 ret, 0x101e80 ret); icb3 — 9 имён BCM (SH2→SH5, SH3→SH4, SN3→CO3, SN4→SN3, SN8→SN6, SN9→SN7, SN11→SN8, SN14→SN12, SN15→SN11); GEM 0x1c5bf8 0x9680000→0x9100000; QoS ret 0x1315b8; B2 0x12f0b0 cbz→b; LPI 0x215624 nop, 16 handler=0, 0x80b54.
- Открытый вопрос агенту: где патчер вендор→1216D3CA (искать work/dev/d3-pep/gen_sm8250_v2*.py, data/xe/elish-gpu/pep/). Если от orig не воспроизводится — гейтовать существующим бинарём 1216D3CA как входом и честно записать в REPORT.
- **Приёмка**: финал == sha1(qcpep-merged/qcpep8250-merged.unsigned.sys). Существующие merge.py/verify.py можно переиспользовать вызовом, но единая точка входа с гейтами обязательна.

## 3. DSDT live→dcvs1→h0on (агент)

Цель: `work/dev/release-patchers/dsdt/patch_dsdt_chain.py`, stdlib, sha1-гейты.

Входы (проверены):
- `work/tasks/gpu-ring-probe-20261111/dcvs/live-DSDT.aml` (живой дамп, содержит серийник SoC по смещению 216 — НЕ публиковать, в скрипт/отчёт байты серийника не тащить).
- `work/tasks/gpu-ring-probe-20261111/dcvs/DSDT-dcvs1.aml` (sha1 ab391e42…; по B — «2 байта» от live: DCVS Enable GPU0 0→1).
- `work/tasks/pep-h0-20261112/DSDT-h0on.aml` (sha1 dd20bc30…; документация рядом + data/xe/elish-gpu/next/build_pepoff.sh).
- Метод: вычислить байтовые диффы live→dcvs1 и dcvs1→h0on, закодировать таблицей offset+old+new с гейтами; сверить с документацией (RESULT-pep12c.md, pep-h0 REPORT). Если дифф задевает область серийника — параметризовать.
- Честно зафиксировать: lpi-S3 (24e12712) — другая линия; dcvs1/h0on собраны из живого дампа, «S3→dcvs1» без дампа не воспроизводится; патчер покрывает реальный путь live→dcvs1→h0on, вход — device-specific дамп пользователя.
- **Приёмка**: запуск на live-DSDT.aml → оба выхода совпадают с эталонными sha1 (dcvs1 ab391e42…, h0on dd20bc30…).

## 4. qcwlan патчер (координатор, сам)

- Оригинал-кандидат: `data/xe/elish-wifi/msupd/b5e721f8/qcwlan6800sc81.sys` — **сначала сверить sha1 = 6f1f2f18…** (полный хеш взять из C-отчёта/файла).
- Эталон unsigned-патча: `data/xe/elish-wifi/qcw-patch/qcwlan6800sc81.sys` (a89170aa…). Подписанный установленный 0300fd24 (снимок 08.11).
- Правка (C-отчёт): файловые смещения 0x1417f0 a5→1c, 0x1417f3 35→14 (VA 0x1401423f0 cbnz→b) + пересчёт PE checksum.
- Написать `work/dev/release-patchers/qcwlan/patch_qcwlan.py` с гейтами sha1 входа/выхода; **приёмка**: выход == a89170aa… (побайтно,checksum Included). Подпись — не делать (координатор/WSL отдельно).

## 5. BT: sha1-гейты входа (координатор, сам)

- `data/xe/elish-bt/qcuart-patch/patch_qcuart.py`: вход оригинал UART/qcuart8250.sys sha1 661d2d2a…; выход qcuart8250.p.sys (9d95b158) = signed-16x (4701eed9) минус checksum/подпись.
- `data/xe/elish-bt/qca6390-patch/patch_qca6390.py`: вход e14122ec…; выход bb4156cb vs signed-qca 6a17caed. Рядом patch_ibs.py (NVM baud) + patch_nvm.py (0x48:11→0E, 0xCD:01→00; htnv20.bin c05e57f8 → crnv20.bin 9874090b; TLV crbtfw20 88e1a04c = Android htbtfw20).
- Задача: добавить гейт sha1 входа (и выхода, где эталон есть), поведение не менять; **приёмка**: воспроизведение до и после правки даёт те же хеши. originals искать в data/xe/elish-bt/UART/, BTFMUART/ (пути уточнить по скриптам).

## 6. SIGNED.md (координатор, сам)

- `work/dev/signed/SIGNED.md`: смешанная кодировка UTF-8/CP1251 (невалидный байт ~4610; блоки elishnt r2–r4, nvtbb-atomic), CRLF/LF. Перекодировать в UTF-8 с сохранением ВСЕГО содержимого (сначала декодировать cp1251-куски, сверить глазами).
- Добавить недостающие записи (хеши сверить по файлам!): `elishtsens-tc3.sys` (7b4fd8ec…), `elishbat-chgprobe3.sys` (6bcf0899…).
- Шапка «НЕ установлено» устарела (C-отчёт) — поправить формулировку.
- Приёмка: файл валидный UTF-8, все прежние строки на месте, новые записи с проверенными sha1.

## 7. README релиза 1.1 (координатор, сам)

- `data/xe/elish-release/elish-drivers-1.1/README.txt`: «FW не входит» — ЛОЖЬ (внутри вендорские прошивки и образ UEFI v5h a5390083 с серийником); обещание OTG-клавиатуры не подтверждено (host/OTG не проверялся ни разу).
- Правка: честные статусы по MODULES (что работает/не проверено/не работает), убрать ложные обещания, добавить предупреждение о составе (вендорское, серийник — не публиковать). Zip `elish-drivers-1.1.zip` НЕ пересобирать (решение координатора/пользователя; он уже расходился третьим лицам — зафиксировать в отчёте как исторический артефакт с ложным README).
- Папку «elish-drivers-1.0 2» (дубль Finder) не трогать.

## 8. Завершение (координатор)

1. Запустить все патчеры, сверить хеши с эталонами (не верить отчётам агентов без проверки).
2. Сводный `work/dev/release-patchers/REPORT.md`: что закрыто, хеши, что осталось (например, если 1216D3CA не воспроизводится от orig).
3. Обновить записку QWEN-SUBSYSTEMS-AUDIT.md §9 (пп. 8/10 закрыты, п. 9 — планшет), MODULES «Работы до релиза» п.3 + строку про SIGNED.md, верх NEXT.md (строка передачи).
4. Подпись/деплой/публикация — НЕ делать: это отдельные решения пользователя (MODULES «Решения пользователя», RELEASE-PREP.md).
