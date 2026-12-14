# E1ai (2026-11-12 12:29–12:35) — UEFI Mu-elish-dcvs1-pmlc.img (cd4813dc; DSDT DCVS Enable=One + SSDT с PMLC), preset-e1ai.kd (без эмуляции DCVS и perf-пропусков)
- Сборка проверена: DSDT/SSDT в образе совпали по sha1. ESP esp-fixed-1112-1226.img записана агентом (допуск пользователя).
- ВАЖНО: точки bu qcdxkm8250+… НЕ сработали ([PATCH]/[IDLE-RET] нет) — модуль не успел получить точки; значит прогон БЕЗ правок qcdx (секьюр-режим, SKIP-B3 не применены).
- qcdx StartDevice -> c000000d (SA-DDI-RET w0=c000000d), Code 43, без BSOD. Кольцо уровня 0 (e1ad-ring.bin, 6 записей): seq9 args c0000100 (log 0x3df8?), seq12/13 c000000d (log 0x765 и 0x998, оба DDI 0x293c5c/0x2947f4). Первичный источник — запись seq9 c0000100 (STATUS_VARIABLE_NOT_FOUND?) — не расшифрована.
- Гейт SSDT/PMLC на планшете не проверен (мои пути реестра не нашли таблицу). Нужно: убедиться, что PMLC видна (ACPI eval), и разобрать seq9.

## Поправки (2026-11-12 12:50, после консультации)
- ОШИБКА разведчика: имя объекта в qcdx 0x27f0bc — "PMCL" (байты P,M,C,L), не "PMLC". Метод \_SB.GPU0.PMCL есть в живом DSDT (строка 69244 live.dsl, Package{3,2,0x0C,12 узлов}). Мой SSDT-метод PMLC лишний/безвреден; E1ai НЕ проверял «таблицу из PMLC».
- Гейт: DSDT в реестре планшета = DSDT-dcvs1.aml (sha1 ab391e42…, 436203 б) — DCVS Enable=One доехал. SSDT в HKLM\HARDWARE\ACPI не найден моим перечислением (не доказано ни за, ни против).
- seq9 c0000100 (caller 0x29eee4) — ложный след: сразу после лога w20 обнуляется. Реальная цепочка: seq10 (0x25f084), seq11 (0x25e46c) -> c000000d в DDI 0x293c5c (log 0x765) ДО hw-init -> точки hw-init не могли сработать. Новый путь открыт именно реальным DCVS=1.
- Базa модуля в этом прогоне 0xaf4a0000.

## Причина найдена (12:58): RESI
- Отчёт разведчика + диф SSDT: образ E1ai был собран со SSDT на 16 записей RESI (с DSI_PANEL_RESET/MODE_SELECT), а в _CRS 14 ресурсов -> qcdx 0x25ee08: index>=numRes -> ERR 0x381 -> c000000d в DDI 0x293c5c ДО hw-init. Нужна SSDT `data/xe/elish-gpu/next/step6/b3/SSDT_ELSHGPU.resi14.aml` (как у u1, образ zf0-resi14!). build_pepoff.sh по умолчанию берёт НЕ ту SSDT — всегда передавать третьим аргументом resi14.
- Собран `Mu-elish-dcvs1-resi14.img` (sha1 7016174d…; DSDT ab391e42, SSDT c651f6cd — совпали). Загрузка: tools/boot/boot-resi14.sh. Пресет для прогона: preset-e1ai.kd (без perf-пропусков).
