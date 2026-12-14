# Прогон W1: p1w (= p1v + p1t) вместо p1v (подготовлен 2026-11-17 ~12:10, НЕ опробован; ждёт «да» пользователя)

Вопрос: уйдёт ли сбой SMMU класса UCHE «служебный корень» (FSYNR1=1, TTBR0 = корень служебного контекста; OD3 — fence 39 за 42 с, OD1 — fence 38 за 1,3 с,
A1/E1da/E1dc) и следующая за ним цепочка CP HANG → TDR → дедлок дисплея, если смена корня в кольце идёт по образцу kgsl (p1t)?
Основание: OD3-SMMU-DECODE.md (слова p1r в кольце есть, класс не закрыт), PLAN nokd:501/592 (следующий кандидат — p1t), REVIEW p1w PASS.

**Одна переменная: драйвер** p1v 3E7E8100 → **p1w 3E4720DB1033D1994E46D105FA410D3D973D037A** (unsigned 801658aa…, work/dev/p1w, SIGNED.md 12:01).
Остальное как OD3: DxKMD\DISPLAY\DisableExternal=4 (стоит), arm = gpu-arm-od3.ps1 (enable-only, в OD3 запустил qcdx чисто — OD3-CORRECTIONS.md),
точки пресета = OD3. Откат: rollback-p1w.ps1 (ставит p1v 3E7E8100).

## Пресет и проверка
- preset-w1.kd sha1 **f7417e288a30cfeddcc38594f14693012bdae7eb** = preset-od3.kd (фактический 13a720c4) + заголовок + путь кольца bu0 → w1-ring-sa.bin (diff: 6 строк).
- Проверка: `powershell -NoProfile -ExecutionPolicy Bypass -File C:/elish-pc/work/tasks/nokd-20261115/validate-preset.ps1 -Preset C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-w1.kd`
  → ожидание **TOTAL commands=32 not_ok=0** — получено 12:05.
- Скрипты: w1-apply.sh, w1-arm.sh, w1-end.sh, work/dev/p1w/apply-p1w.ps1, rollback-p1w.ps1 — `python tools/check-script.py …` OK (12:05).

## Порядок
0. Явное «да» пользователя (новый драйвер + загрузка).
1. adb ELISH_SERIAL в Android (ANDROID_SERIAL=ELISH_SERIAL, WinGet adb первым в PATH) → `bash tools/boot/debug-cycle.sh C:/elish-pc/work/tasks/gpu-ring-probe-20261111/preset/preset-w1.kd C:/elish-pc/tools/boot/boot-pep12c.sh`.
   **Ожидаемо холостая загрузка** (armed с OD3): сторож отключит GPU0 и уйдёт в Android. Затем второй debug-cycle тем же пресетом → CYCLE_READY_FOR_ARM.
2. `bash work/tasks/onedisplay-20261116/od1-obs.sh w1-t0` (чтение → work/runs/od1-obs-w1-t0.log; ожидание: GPU0 не запущен — Error/32 или Disabled; armed нет) и
   `bash work/tasks/onedisplay-20261116/od1-reg.sh verify` → VERIFY OK (p1v, Start=4, DisableExternal 0x4); сразу `cp work/runs/od1-reg-verify.out work/runs/w1-reg-verify.out`
   (od1-reg пишет в общий файл; копии OD3 сохранены как work/runs/od3-obs-t0.log, od3-reg-verify.out, od3-pre.txt). Если armed есть — сначала od1-disarm.sh. verify идёт ДО apply (гейт verify = p1v).
3. `bash work/tasks/onedisplay-20261116/w1-apply.sh` → «APPLY P1W OK» (гейт: текущий p1v; Start=4; SIGSTATUS Valid). Драйвер не загружен — замена безопасна.
4. Пользователь смотрит на панель, GUI планшета до arm не трогает (дешёвая предосторожность). Подтвердить явно.
   `bash work/tasks/onedisplay-20261116/w1-arm.sh` (гейты: sha1 gpu-arm-od3.ps1 = work/runs/w1-gpuarm-sha1.txt, [RING-DONE]=0 до arm; один вызов).
   **Если в w1-arm.log исключение гарда** («GPU0 уже работает»): скрипт выходит между Start=3 и Start=4 с armed ⇒ сразу `od1-disarm.sh` и проверить Start=4 в его выводе; прогон не считать.
5. Наблюдение до T0+7 мин без снимков экрана: фаза A T0..T0+3 — планшет не трогать (сравнение с OD3: сбой на fence 39 за 42 с без нагрузки);
   фаза B T0+3..T0+7 — пользователь обычным образом открывает «Пуск»/«Параметры» (спусковые крючки A1/E1dc). Маркеры в out.log: [SA-DDI-RET] w0, [ENUM-RET],
   [CP-ERR], [SMMU-FLT] (печать буфера: +0x18 FSYNR1, +0x28 TTBR0), [SLEEP-OBS].
6. До T0+8 (сторож): `bash work/tasks/onedisplay-20261116/od1-disarm.sh` (пока жив SSH) → `bash work/tasks/onedisplay-20261116/w1-end.sh` → `cp /c/kd/out.log work/runs/w1-kd.log` → `.reboot` (kd-send -AllowDanger).
   w1-end.sh дополнительно снимает (только ОЗУ, под .catch и гейтом poi(H+0x3bb0)==H): ворота A+0x4040, мьютекс D+0x1098, списки D+0x1178/0x1188 — для ветки дедлока (OD3-DEADLOCK-28f510.md).
   Даже при аномалиях disarm/съём не откладывать (урок OD3).

## Ответ эксперимента — какие наблюдения
Приёмка p1w на цели (w1-end.log): dd +0x1c6fc = 11004aca, +0x1c704 = 11005ac8, +0x1dfa4 L2 = 5280014a 528001c9, +0x3557a0 L4 = 52880a48 b900b528 b900013f 17fd9c9c
(PAGE может быть нерезидентна — тогда ????, не ошибка). В командном кольце (`python work/tasks/nokd-20261115/gpuring.py work/runs/w1-gpuring-end.bin --dump`) у батча со сменой корня
слова эмиттера по REVIEW §3 (эмуляция p1w): `70138000 70d38003 <ttbr lo> <ttbr hi> 0 70138000 70268000 70438003 00040000 0 0 70460001 00000031 [703e8003 reg|0x40000000 lo hi]`
(WFM, SMMU_TABLE_UPDATE, WFM, WFI, SET_DRAW_STATE 0x40000, EVENT_WRITE 0x31; без 0x40bbxxxx), ident 0x0066xxxx, NOP 0x7010005e. Без приёмки вывод не делать.

| Наблюдение | Вывод |
|---|---|
| SA w0≠0 или нет SA после arm | не про p1t; процедура/старт (n=2 по enable-only) — разбор, откат p1w по решению |
| CP-ERR/afb HANG вскоре после старта БЕЗ 5ab, в кольце слова p1t | p1t подвешивает CP (класс E1dd/p1s) → откат rollback-p1w |
| 5ab FSYNR1=1, TTBR0 = служебный корень, слова p1t в кольце | **p1t опровергнут**; следующий кандидат — по kgsl IB_PFE-пустышка/4-е слово SMMU_TABLE_UPDATE (cb_num) |
| 5ab FSYNR1=4 (CCU) | другой класс (H64), p1t этим не проверен |
| $t7=$t10=0 до T0+7, fence ушли далеко за 39 (сотни), рабочий стол есть | **положительно, n=1** — база падала от 1,3 с до 20 мин; нужен повтор/длинный прогон, затем автостарт |

## Панель
Отдельно записать ответ пользователя: сразу после arm (рабочий стол/касание), на T0+3 и на T0+7. Если чёрный экран — время.

## Сторож
gpu-arm-od3 пишет armed и стартует задачу сторожа (10 мин) ⇒ конец до T0+8. Если SSH умрёт до disarm — следующая загрузка холостая (штатно, один раз).
