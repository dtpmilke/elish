# OD3 — итог (2026-11-17, цикл 11:06, arm 11:17:15, дедлок-брейк ~11:26, съём 11:30, .reboot ~11:32)

> **ПОПРАВКА 17.11 ~11:55 (Claude): п.2/«Триггер» неверны — qcdx запустил сам arm (байт monitor.sys-unload = смещение arm 197121, загрузка qcdx после него; в 11:16:26 GPU0 Error/32). FAR = 0x9_00CF0000. См. [OD3-CORRECTIONS.md](OD3-CORRECTIONS.md), [OD3-SMMU-DECODE.md](OD3-SMMU-DECODE.md).**

Вопрос плана: стартует ли qcdx и остаётся ли работать при arm через disable→enable БЕЗ restart-device?
База: p1v 3E7E8100 + DisableExternal=4, пресет preset-od3.kd (798c9c6d, =od2, validate 32/0).
Arm-скрипт: gpu-arm-od3.ps1 (копия текущего gpu-arm.ps1 с планшета, отличие — disable→enable вместо restart, гард от стопа работающего).

## Ход и факты

1. Цикл чистый: SSH t+174 с, VERIFY OK (p1v, Start=4, DisableExternal 0x4), t0: GPU0 CM_PROB_DISABLED_SERVICE (32),
   ELISHDOD disabled (штатно), armed/gpu-ok нет. fw SOID 0x164 / DM0H True.
2. **[факт] qcdx стартовал ДО arm-once (триггер НЕ установлен):** в out.log (весь лог = этот boot, wrapper 11:06:03)
   загрузка qcdx и SA-DDI-RET w0=0 на байтах ~195575–196290, т.е. ДО offset 197121 (снят 11:17:13).
   ENUM-RET w0=0, 2/1 (одна цель, как OD1/OD2); SKIP-B3-OBS w9=0; кольцо старта (od3-ring-sa.bin, 20 записей)
   БЕЗ 497/c88 — GMU стартовал чисто; FST-маркеры (fence) шли, POLL-1E3B0 OK.
   В log.txt планшета записи «arm» между boot и arm-od3 НЕТ (оригинальный gpu-arm не запускался);
   сторож v1 GPU не стартует (прочитан исходник win-readback-20261112/gpu-watchdog.ps1).
   Первые два SA в логе (байты 163615/164156, кольцо не резолвится, ENUM 1/1) — BasicDisplay, не qcdx.
3. **[факт] od3-arm (11:17:19 по log.txt): устройство показало Error/CM_PROB_DISABLED_SERVICE**, скрипт сделал
   disable→enable; **Unload/Load qcdx в логе НЕТ** (единственная загрузка — ранняя), т.е. disable/enable,
   вероятно, не перезапустили драйвер (pnputil-ошибки скрыты Out-Null; либо чтение PnP-статуса было устаревшим).
   Статус после arm (11:17:40): OK, Problem 0. GPU продолжал работать (FST шли).
4. **[факт] Цепочка отказа базы воспроизведена:** $t7=1 (SMMU), $t10=1 (CP-ERR) — счётчики неостанавливающие,
   поэтому остановок в логе не было. Кольцо L0 конца (od3-ring-end-l0.bin, 48 записей):
   - seq=2188 ERR=5ab (SMMU translation fault) args=0 0 9 cf0000 402 — статус 0x402, FAR-кандидат 0x9_0cf00000 (уточнить ptwalk);
   - seq=2343 ERR=afb (CP HANG_DETECT) args=27 26 800000 d9 da — батч ~0x27.
   GPU-ts дельта старт→сбой ≈ 0x2FDBA2E6 тиков (≈42 с при 19,2 МГц; калибровку уточнить) — позже OD1 (1,3 с), ближе к A1 (~2 мин).
5. **[факт] Дедлок дисплея после сброса — тот же механизм (D-deadlock.md):** ~11:26 «Possible deadlock» → брейк
   nt!ExpWaitForFastResource. Владелец fast resource 0xffffe30a95160e90 — поток ffffe30a9afca080 (<*>),
   contention 75535, 21 shared / 112 exclusive waiters. Стек владельца:
   KeWaitForSingleObject ← **qcdxkm8250+0x28f510** ← dxgkrnl!ADAPTER_DISPLAY::DdiSetTimingsFromVidPn ←
   VIDPN_MGR::SetTimingsFromVidPn ← DmmSetTimingsOnAdapter ← CCD_TOPOLOGY::ApplyTopology* ←
   DxgkApplyPathsModality ← win32kbase!DrvSetDisplayConfig ← NtUserSetDisplayConfig.
   Брейкнувший поток: NtUserSetCursorIconDataEx → EnterCrit → ExAcquireFastResourceExclusive (ждёт ту же секцию).
6. Съём od3-end.sh: 16 команд, 0 ошибок; H=ffffe30a95597000 (SLEEP-OBS был), кольца L0/L1/L2 + командное кольцо 64К сняты.
   .reboot ~11:32 → Android (boot_completed=1). armed остался (disarm не сделан — SSH умер к дедлоку) ⇒
   следующая загрузка Windows холостая (сторож потребует armed, штатно).

## Выводы

- **Процедура enable-only arm НЕ проверена cleanly:** ранний старт qcdx (триггер неизвестен) смешал переменную;
   disable→enable, судя по отсутствию unload/load, не перезапустил драйвер. Вопрос плана открыт.
- **[факт] GMU на раннем (чистом) старте ответил** (нет 497 в кольце старта) — согласуется с гипотезой OD2
   «старт из чистого состояния работает, restart работающего — нет».
- **[факт] База p1v+DisableExternal=4 по-прежнему ловит цепочку SMMU→CP HANG→TDR→дедлок дисплея**
   (~40–80 с после старта, батч ~0x27, FAR-кандидат 0x9_0cf00000, статус 0x402). Дедлок — qcdx+0x28f510
   в DdiSetTimingsFromVidPn (подтверждён стеком владельца, 112 waiters).
- Осмотр панели пользователем: вопрос задан сразу после arm (11:18), ответа не было — [открыто].

## Триггер раннего старта — РАЗРЕШЁН (ответ пользователя ~11:40)

**[факт со слов пользователя] До arm открыл на планшете Диспетчер задач — и больше ничего.
Затем — звук отключения/подключения устройства и чёрный экран.**

Согласованная картина:
1. Открытие Диспетчера задач (запрос GPU/топологии дисплея в интерактивной сессии) → PnP/dxgkrnl
   стартовал GPU-адаптер по требованию → qcdx загрузился (SA w0=0, ENUM 2/1, GMU чисто) → перехват вывода
   (звук отключения/подключения = стоп BasicDisplay-монитора + старт GPU; в логе Unload monitor.sys перед загрузкой qcdx).
2. Через ~40–80 с: SMMU-сбой → CP HANG → TDR → дедлок дисплея → **чёрный экран (его и видел пользователь)**.
3. od3-arm (11:17:19) застал устройство уже после отказа (problem 32 — поствосстановительное состояние PnP);
   disable→enable не перезапустил драйвер: стоп упирается в зависшие IRP дедлока → no-op (unload/load в логе нет).
   [г] Механизм автозапуска: PnP-старт display-адаптера по требованию (SetDisplayConfig/GPU-query) обходит
   Start=4 — уточнить по Kernel-PnP при случае. **Важно для всех будущих прогонов: Start=4 НЕ гарантирует,
   что qcdx не загрузится — интерактивный запрос GPU может стартовать его сам.**

## Открытые вопросы (офлайн)

1. FAR/корень сбоя: ptwalk по 0x9_0cf00000 (8 кандидатов L1), gpuring.py по od3-gpuring-end.bin (батч/корень/IB).
2. Калибровка GPU-ts (тики→секунды) для точного времени до сбоя.
3. Механизм PnP-старта по требованию при Start=4 (Kernel-PnP журнал) — влияет на процедуру всех прогонов.

## Артефакты

work/runs/: od3-kd.log (весь лог boot), od3-start-sequence.txt (кусок 155000+), od3-cycle.log,
od3-gpu-arm-current.ps1 (оригинал с планшета), od3-fw.log, od3-arm.log, od3-offset.txt,
od3-ring-sa.bin (старт, 20 зап.), od3-ring-end-l0/l1/l2.bin (48 зап., 5ab/afb), od3-gpuring-end.bin (64К),
od3-end.log/.kdc, od3-owner.kdc. Скрипт: work/tasks/onedisplay-20261116/gpu-arm-od3.ps1.

## Дальше

1. Офлайн: разбор сбоя (gpuring/ptwalk по od3-gpuring-end.bin, FAR 0x9_0cf00000); триггер разрешён (Диспетчер задач).
2. Повтор enable-only arm cleanly: триггер известен — не трогать GUI планшета до arm (или закрыть сессию);
   процедура всё ещё кандидат (disable→enable не проверен на чистом состоянии).
3. Дедлок: стек владельца подтверждает D-deadlock; ветка разбора qcdx+0x28f510 (ждёт событие, не приходит после сброса).
4. A/B p1t/p1s поверх p1v — по плану, после решения по процедуре arm.
