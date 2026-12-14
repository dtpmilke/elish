# E1aj (2026-11-12 13:03–13:15) — UEFI Mu-elish-dcvs1-resi14.img (7016174d), preset-e1ai.kd (без эмуляции DCVS и perf-пропусков), ESP esp-fixed-1112-1303.img
- ESP/boot штатно: shutdown /r -> kd-start -> esp-write -> boot-resi14.sh.
- Этап пройден: [DDI-START] x3, [PATCH] встал, [IDLE-RET] w0=1, [SKIP-B3]; XESI/_CRS больше не падают (ERR 381 ушёл — SSDT resi14 верна). StartDevice дошёл до конца с НАСТОЯЩИМ DCVS Enable=1 (из DSDT).
- Итог: BSOD 0x50, pc qcdx+0x284038 (GetNodePerfData -> 0x283f90), arg1 ffffddf60e8193f8 — как в E1aa/E1ac. То есть реальный DCVS=1 + PMCL НЕ заполнил таблицу узла (ctx+0x42c8 / [+0xf0] / [+0xd0]) для этого запроса.
- PMCL в DSDT (live.dsl:69244): RBUF Package{3,2,0x0C, 12 компонентов}; у GRAPHICS (id1) ENGINE_PSTATE_SET лишь ссылки {"ENGINE_PSTATE_SET",2/3}; настоящие наборы P001..P007 подставляются If по SOID/SIDV/SIDT (\_SB.SOID==0x164/0x1E1), иначе P005/P007. Не проверено: дошёл ли 0x27f050 до конца (дамп кольца с замороженной цели не получился — kd-send ExitCode 2).
- Следующие варианты: (a) точки .text на возврате init 0x27e4f0 / в 0x27f050 (статус), (b) возврат к пропускам E1af/E1ah как временный обход, (c) офлайн: разбор ENGINE_PSTATE_SET (0x280258/0x280ce0) на предмет отказов с P005/P007 (SOID/SIDV/SIDT нашего DSDT).

## Поправка (13:30, консультация + проверка на замороженной цели)
- Формулировка «таблица узла не построена/NULL» НЕВЕРНА. Arg1 сбоев минус 0x6FFFFFFF98 даёт валидный адрес пула (E1aj: ffffdd860e819460); `dq` на нём показал реальную запись: +8 = 0x27ef6380 (частота), т.е. таблица PSTATE построена штатно из PMCL.
- Сбой = индекс [запись+0x38] = 0xFFFFFFFF (текущее P-состояние не выставлено): [x10 + 0xFFFFFFFF*0x70 + 8]. Это та же причина во всех прогонах (0x284038 и 0x283f58).
- Гипотеза (не факт): индекс выставляется через runtime-питание/PoFx, а оно не стартует из-за SKIP-RPM (стена №7). Разведчик a5baf933 ищет писателей +0x38.
- Реальный выигрыш: стена №2 (DCVS) закрыта НАСТОЯЩЕЙ сборкой dcvs1-resi14 (DSDT ab391e42 + SSDT resi14 c651f6cd).
- НЕ ГРУЗИТЬ: Mu-elish-dcvs1-pmlc.img, tools/boot/boot-pmlc.sh, work/tasks/gpu-pmlc-20261112/SSDT_ELSHGPU_pmlc.* (SSDT с 16 RESI -> ERR 381; имя PMLC неверно, объект называется PMCL).
