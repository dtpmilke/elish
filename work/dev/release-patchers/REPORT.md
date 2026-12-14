# Сводный отчёт: единые патчеры, SIGNED.md, README 1.1 (пп. 8/10 аудита Qwen 17.11)

Дата: 2026-11-17. Основание: work/tasks/qwen-review-20261117/QWEN-SUBSYSTEMS-AUDIT.md §9 пп. 8, 10;
план work/tasks/release-patchers-20261117/PLAN.md. Исполнение: 3 фоновых агента (qcdx, qcpep, dsdt)
+ координатор Qwen (qcwlan, BT, SIGNED.md, README, приёмка). Только офлайн: без устройства,
без подписи, без сети; только stdlib Python.

## Итог: пп. 8 и 10 ЗАКРЫТЫ. Все патчеры приняты независимым прогоном координатора.

| Пatcher | Путь | Цепочка | Финальный sha1 (ожидание = факт, побайтно) |
|---|---|---|---|
| qcdx | qcdx/apply_chain.py | orig→v2a…v2m→s3→s4a→p1b→p1c→p1g…p1l→p1m→p1n→p1q→p1r→**p1v** (25 стадий; +боковая p1e, резерв p1s/p1t через --stop-at) | `3858ca933d6af964390cb3f976257168680e329a` == work/dev/p1v/…p1v.unsigned.sys |
| qcpep | qcpep/patch_qcpep_chain.py | orig→stage1→1216D3CA-body→v2a→**merged** (+LPI);orig→1216D3CA ВОСПРОИЗВОДИТСЯ (конвейер gen_pep_gpu_stages.py найден) | `10aecd0d580ee6ab93134b881e1aac75ef2a6aeb` == work/dev/qcpep-merged/…merged.unsigned.sys |
| DSDT | dsdt/patch_dsdt_chain.py | live→dcvs1 (2 байта: Enable GPU0 @0x61B69 + checksum)→h0on (4 байта: STNX XMPC→DM0H + checksum) | dcvs1 `ab391e4232952489dcd0363ab1b4f6d2244f5142`, h0on `dd20bc307f831eff0db0515e70fdc0f5ea438693` |
| qcwlan | qcwlan/patch_qcwlan.py | 2 байта кода (0x1417f0 a5→1c, 0x1417f3 35→14) + снятие подписи (secdir+усечение) + PE checksum | `a89170aa3c6b81816caee4f280735e40dc3063f8` == data/xe/elish-wifi/qcw-patch/… |
| BT | data/xe/elish-bt/{qcuart,qca6390}-patch/patch_*.py | sha1-гейты входа/выхода добавлены, поведение сохранено | qcuart `9d95b158…`, qca6390 `bb4156cb…`; до/после побайтно идентично, негативный тест пройден |

Приёмка координатора (не по отчётам агентов): каждый патчер запущен заново в
`acceptance/`, финальные sha1 сверены с эталонами, qcdx/qcpep — `cmp` побайтно.
Эталоны после работы агентов не изменились (sha1 перепроверены).

## Прочее по п. 8

- **SIGNED.md** (signed/REPORT.md): UTF-8 (7 строк CP1251 перекодированы, бэкап SIGNED.md.orig
  159ffc31…), всё содержимое сохранено (CRLF нормализованы в LF), добавлены elishtsens-tc3
  7b4fd8ec… и elishbat-chgprobe3 6bcf0899… (хеши сверены по файлам), шапка «НЕ установлено» исправлена.
- Уточнения к плану, зафиксированные в отчётах агентов:
  - qcdx: p1c собирается от unsigned p1b (подписанный только гейтуется); v2h — eventonly-вариант;
    часть RVA таблицы B фактически в PAGE; v2g/p1e/p1g взяты из таблицы B (скриптов нет).
  - qcpep: «232 участка» = 227 RVA + 5 adsp-only; 0x145938 (AOP) в базе отсутствует сознательно;
    signed 1216D3CA = то же тело + тестовая подпись (подпись офлайн не воспроизводится и не нужна).
  - DSDT: RESULT-dcvs.md указывает 0x61b59 — фактический байт Enable на 0x61B69 (+0x10);
    lpi-S3 (24e12712…) — другая линия, «S3→dcvs1» без живого дампа не воспроизводится;
    серийник SoC [216,232) не затронут, охранная область в скрипте.
  - qcwlan: эталон кроме 2 байт кода снимает подпись (secdir RVA 0x2ade00/0x5518 + усечение).

## П. 10: README 1.1 (readme/REPORT.md)

data/xe/elish-release/elish-drivers-1.1/README.txt: ложное «FW не входит» исправлено
(вендорские wlanfw20.mbn/m3.bin/bdwlan внутри msdriver/, Novatek FW внутри nvtbb.sys),
обещание OTG-клавиатуры снято (host/OTG никогда не проверялся), повороты тача помечены
не проверенными, батарея — статус по аудиту, добавлен блок состава/статуса и предупреждение
о серийнике в UEFI v5h. **Zip elish-drivers-1.1.zip НЕ пересобирался** — уже расходился
третьим лицам со старым README; исторический артефакт. Папка «elish-drivers-1.0 2» не тронута.

## Что осталось (вне этой задачи)

1. **П. 9 аудита (bt-d3, гипотеза ключа класса)** — только планшет (bt-d3-inspect + Procmon/DbgPrint), координатору.
2. **Подпись/деплой/публикация** — отдельные решения пользователя (MODULES «Решения пользователя», RELEASE-PREP.md).
3. DSDT-h0on — воспроизведение артефакта, НЕ доказанное на железе решение (PEP GPU0 12 компонентов, линия pep-gpu0-12comp).
4. qcdx out/refs/ и выходы DSDT содержат вендорские бинарники/серийник входа — НЕ публиковать.
5. Мелкая правка смещения в RESULT-dcvs.md (0x61b59→0x61b69) — при случае.
6. Нужность SKIP-B3/QCR/IFPC-off/CM3_CFG на железе не проверялась (устройство не трогали).

## Файлы

- Код и отчёты: work/dev/release-patchers/{qcdx,qcpep,dsdt,qcwlan,bt,signed,readme}/ (в каждой — скрипт/гейты + REPORT.md).
- Приёмочные выходы координатора: acceptance/{qcdx,qcpep,dsdt}/.
- Обновлены: записка аудита §9, docs/MODULES-2026-11-15.md (п. 3 «Работы до релиза», строки патчеры/SIGNED.md), верх work/tasks/NEXT.md.
