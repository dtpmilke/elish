# Гипотезы по зависанию CP после SET_SECURE_MODE 0 — итог офлайн-разведки 2026-11-11 (вечер)

Отчёты скаутов: hyp1-power.md, hyp23-tsb-tables.md, order-ring-zap.md. Ключевые места координатор сверил сам по байтам p1c (sha1 52ad1a14) и исходнику kgsl.

## Главный вывод — порядок ZAP и кольца (ФАКТ, сверено)
- kgsl (adreno_a6xx.c:897-906): ME_INIT submit + ожидание простоя → `a6xx_zap_load` → отдельный submit `CP_SET_SECURE_MODE 0` (adreno.c:1927-1969), без WAIT_FOR_IDLE за ним. ZAP грузится при **работающем** CP.
- qcdx p1c, функция hw-init 0x2b4be0: TSB 0x2b4e8c → ZAP-PRE 0x2b4ec8 → `bl 0x2b9068` (0x2b4ee4, загрузка ZAP) → … → `bl 0x2b4040` (0x2b5444, старт CP). Внутри 0x2b4040: SECURE_MODE `bl 0x1def8` (0x2b4588), запись WPTR `bl 0x1a910` (0x2b45ac; `str w11,[x10,#0x201c]` в 0x1a95c), ожидание `bl 0x1d0b0` (0x2b45d8; таймаут 0x1d194).
- → ZAP грузится **до** запуска CP, затем всё кольцо (ME_INIT … SET_SECURE_MODE 0 + WFI) уходит одной записью WPTR. CP висит на idx29-31.
- Пакет SECURE_MODE пишется только если `[ctx+0x1080]` бит13 и бит14 (ZAP принят).

## Отклонено / ослаблено
- Питание SPTP: у A650 в kgsl нет SPTPRAC GDSC (adreno.h:1775) — ветка неприменима. GX жив (CP исполняет пакеты, REG_TO_MEM пишет память). Регистры GMU/GPUCC и безопасные окна [ctx+0x18]/[ctx+0x58] — в hyp1-power.md.
- TSB: значения отличаются от kgsl (0x88_00000000/0xC0000000 против 0xEC000000/0x10000000), но раскладка VA своя; вероятность низкая.
- Таблицы A690 (форс 0x71): различия GBIF/hwcg/PC_DBG_ECO/protect есть, кандидаты слабые (hyp23).
- RBBM_STATUS 0x00800005 = бит0 CP_AHB_BUSY_CX_MASTER, бит2 CP_BUSY, бит23 GPU_BUSY_IGN_AHB — занят только CP.

## Эксперимент E1 (диагностика, не исправление)
Убрать SET_SECURE_MODE 0 + WFI из первого кольца: RVA 0x2b4588 (file 0x220588) `5c a6 f5 97` (bl 0x1def8) → `e0 03 01 aa` (mov x0,x1).
Перед вызовом: 0x2b457c mov x1,x0; 0x2b4580 mov x0,x21; 0x2b4584 mov w2,#0; после: 0x2b4590 mov x1,x0 — подмена корректна.
Способ: правка **в памяти через kd** (`ed` на входе hw-init 0x2b4be0) — без пересборки/подписи и без изменения DriverStore; пропадает с перезагрузкой. Пресет: preset-e1-nosecmode.kd.
Ожидание: если таймаут 0x1d194 исчезнет / StartDevice не вернёт c0000001 → зависание именно в SECURE_MODE/WFI после ZAP до старта CP; следующий шаг — перенос ZAP после ME_INIT (code cave) или вариант C (только WFI→NOP, литерал 0x1df9c, общий с 0x1c828/0x1ce4c).
Риск: CP остаётся в secure-режиме → возможен сбой позже (рендер/доступ к non-secure памяти). Только первый запуск GPU в загрузке показателен.
