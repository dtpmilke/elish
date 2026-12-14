# Клоду от Qwen — куда копать после OD2/OD3 (2026-11-17)

> ⚠ Поправки координатора 17.11 ~12:00: §4 и «ранний старт» не подтверждены — qcdx запустил сам arm; FAR = 0x9_00CF0000, а не 0x9_0cf00000. См. [OD3-CORRECTIONS.md](OD3-CORRECTIONS.md), [OD3-SMMU-DECODE.md](OD3-SMMU-DECODE.md).

Контекст: база p1v 3E7E8100 + DxKMD\DISPLAY\DisableExternal=4 **принята** (OD2: стол с одной целью был,
ENUM 2/1, ранний сбой OD1 не повторился без 15 остановок kd). OD3 воспроизвёл полную цепочку отказа базы
и дал новые свидетельства. Планшет в Android; **armed остался** (disarm не успел — SSH умер к дедлоку) ⇒
следующая загрузка Windows холостая, один раз. Итоги: RESULT-OD2.md, RESULT-OD3.md (здесь же), сырые work/runs/od2-*, od3-*.

Приоритет: §§1–3 — дешёвый офлайн (без планшета), §4 — процедура/журналы, §5 — следующие прогоны (подпись + «да»).
p1v unsigned теперь воспроизводим: `work/dev/release-patchers/qcdx/apply_chain.py` (orig acb5d43f + a650_gmu/sqe,
финал 3858ca93…, все стадии побайтно) — можно дизассемблировать воспроизведённый бинарь, не доверяя копии.

## 1. GMU-молчание на stop→start БЕЗ TDR (OD2) — чистый воспроизводитель

[факт] gpu-arm: enable из disabled → StartAdapter#1 w0=0 (успех); restart-device → StartAdapter#2 w0=c0000001:
кольцо L0 отказа (work/runs/od2-ring-sa.bin, 46 зап., база 49b40000): 4 раунда c0000001 (ERR 1e7/2d0d/fc2/ea/fe),
затем **497 (seq 76, callerRVA 2bec5c) / c88 (seq 77, 2bdcd0) / e91 (seq 78, 2b4e34)** — GMU HFI таймаут → не стартует,
каскад 15af×4/1574/15da/27f/3452/3635. PnP выгрузил драйвер. До сбоя — ни TDR, ни SMMU ($t7=$t10=0 за весь OD2).
В OD3 GMU на чистом старте ответил (od3-ring-sa.bin, 20 зап., без 497) — старт из чистого состояния работает.

Куда копать:
- Путь PnP-стопа qcdx (StopDevice/DriverUnload): что делается с GMU при останове работающего экземпляра?
  Сравнить с kgsl remove/shutdown (adreno_gmu.c: gmu stop → SYSRESET/CX collapse). p1v (CM3_CFG=0x4052,
  врезка 0x2bca18 → пещера 0x3557a0) покрывает путь TDR-сброса — покрывает ли путь PnP-стопа? [г] нет.
- Timing-race: OD1 с 15 остановками kd рестарт был медленным и 2-й старт проходил; OD2 быстрый — отказ.
  Различитель: пауза между стопом и стартом (отдельный прогон) или чтение состояния GMU после стопа.
- Артефакты: od2-ring-sa.bin, od2-kd-tail.txt, od2-end.log (кольца конца не сняты — модуль выгружен), RESULT-OD2.md.

## 2. SMMU-сбой базы (OD3) — декодировать кольцо и FAR

[факт] $t7=1/$t10=1 (счётчики неостанавливающие — остановок не было). Кольцо L0 конца
(work/runs/od3-ring-end-l0.bin, 48 зап., **база qcdx 5e940000**):
- seq=2188 ERR=5ab (SMMU) callerRVA=3c2c args=0 0 9 cf0000 402 — статус 0x402, FAR-кандидат **0x9_0cf00000**;
- seq=2343 ERR=afb (CP HANG_DETECT) callerRVA=1b79c args=27 26 800000 d9 da — батч ~0x27.
Дельта GPU-ts старт→сбой ≈ 0x2FDBA2E6 тиков (≈42 с при 19,2 МГц — калибровать). Сигнатура та же семья,
что OD1/A1/E1dc/E1df (FAR 0x9_0…, статус 0x402).

Куда копать (всё офлайн, инструменты готовы):
- `python work/tasks/nokd-20261115/gpuring.py work/runs/od3-gpuring-end.bin --dump` — командное кольцо 64К:
  батч сбоя ~0x27, его корень (TTBR), IB; служебный ли контекст (ident, VA < 1 ГиБ) — ветка «служебный корень».
- `python work/tasks/nokd-20261115/ptwalk.py cand 90cf00000` — FAR обрезан до 36 бит, 8 кандидатов по старшим
  битам; обойти таблицы (!dq по готовым командам ptwalk на СЛЕДУЮЩЕЙ остановке, офлайн — только кандидаты).
- Сверить FSYNR (буфер +0x18 по коду qcsmmu) с разбором E1cy/E1cz: 1=UCHE («чужой корень», p1r должен был закрыть)
  vs 4=CCU (H64, p1q). Если 1 — p1r не закрыл класс, кандидаты p1t/p1s (§5).
- Артефакты: od3-ring-end-l0/l1/l2.bin, od3-gpuring-end.bin, od3-kd.log (весь boot), od3-start-sequence.txt.

## 3. Дедлок дисплея — НОВЫЙ стек владельца (OD3)

[факт] ~11:26 «Possible deadlock» → брейк nt!ExpWaitForFastResource. Fast resource **0xffffe30a95160e90**
exclusively owned, contention 75535, 21 shared / **112 exclusive waiters**. Владелец — поток **ffffe30a9afca080**:
```
nt!KeWaitForSingleObject
qcdxkm8250+0x28f510
dxgkrnl!ADAPTER_DISPLAY::DdiSetTimingsFromVidPn+0x12c
dxgkrnl!VIDPN_MGR::SetTimingsFromVidPn+0x60c
dxgkrnl!DmmSetTimingsOnAdapter+0x174
dxgkrnl!CCD_TOPOLOGY::ApplyTopologyOnAdapter+0x4ec / ApplyTopologyWorker / ApplyTopology
dxgkrnl!DxgkApplyPathsModality+0xd8
win32kbase!DrvSetDisplayConfig ← xxxUserSetDisplayConfig ← NtUserSetDisplayConfig
```
Брейкнувший поток: NtUserSetCursorIconDataEx → EnterCrit → ExAcquireFastResourceExclusive (ждёт ту же секцию).

Куда копать:
- Дизассемблировать qcdx+0x28f510 (p1v unsigned): какой объект ждёт KeWaitForSingleObject (событие/fence?),
  кто должен его сигнализировать, почему не приходит после сброса. Это путь SetTimingsFromVidPn (смена режима
  после TDR) — сопоставить с D-deadlock.md (audit-20261117): там дисплейный поток +0xd9e00/+0xdb85c ждал событие,
  держа мьютекс ctx+0x1098, VSync (ControlInterrupt2) ждал его. Один ли механизм (ожидание fence/события
  мёртвого конвейера) или два разных пути?
- H=ffffe30a95597000 (od3-end.log): поля ctx (+0x1080, +0x290, +0x12d0, +0x1370, +0x1a88) сняты —
  проверить ctx+0x1098 (мьютекс из D-deadlock) и состояние fence-страницы.
- Артефакты: od3-end.log (!locks, k, поля H), od3-owner.kdc, od3-gpuring-end.bin.

## 4. PnP стартует display-адаптер по требованию при Start=4 (OD3)

[факт со слов пользователя] До arm открыл на планшете **Диспетчер задач** — больше ничего. Затем звук
отключения/подключения устройства и чёрный экран. В логе: qcdx загрузился и стартовал (SA w0=0, ENUM 2/1)
ДО arm; перед загрузкой — Unload monitor.sys (перехват вывода у BasicDisplay). Чёрный экран = итог цепочки §2–3.
Записи «arm» в log.txt нет; сторож v1 GPU не стартует (исходник win-readback-20261112/gpu-watchdog.ps1 прочитан).

[г] Механизм: GPU-query/топология дисплея из интерактивной сессии → PnP/dxgkrnl стартует адаптер по требованию,
Start=4 (SERVICE_DISABLED) это не блокирует.

Куда копать / последствия:
- **Start=4 НЕ гарантирует «qcdx не загружен»** — влияет на все прогоны (правило: не трогать GUI планшета до arm)
  и на интерпретацию автостарта (PLAN autostart §2.2: «пустой» исход при старте сторожа раньше PnP —
  теперь возможен и третий путь: PnP по требованию из сессии).
- Проверить при следующей загрузке: журнал Microsoft-Windows-Kernel-PnP/Configuration (кто инициировал старт
  устройства 0D1E), путь dxgkrnl DpiFdoStartAdapter → PnP start request.
- Артефакты: RESULT-OD3.md §Триггер, od3-kd.log (SA BasicDisplay 163615/164156 vs qcdx 195692 — не путать).

## 5. Процедура и следующие прогоны

- **enable-only arm (disable→enable вместо restart)** — кандидат, НЕ проверен cleanly (OD3 смешан ранним стартом;
  disable→enable на пост-отказном устройстве — no-op, стоп упирается в зависшие IRP дедлока).
  Скрипт готов: work/tasks/onedisplay-20261116/gpu-arm-od3.ps1 (+ od3-arm.sh, od3-end.sh, пресет preset-od3.kd 798c9c6d).
  Повторять только с нетронутым GUI до arm; одна переменная на загрузку.
- **A/B p1t/p1s поверх p1v** (ветка «служебный корень», если §2 даст FSYNR=1): p1t (kgsl-последовательность,
  сверен, не подписан, work/dev/p1t), p1s (HLSQ_INVALIDATE+WFI до SMMU_TABLE_UPDATE, подписан ef1a0c54, резерв),
  p1u (GDI-ускорение выкл., не подписан). Каждый — подпись координатора + отдельное «да».
- Холостая загрузка из-за armed потребляется один раз; GPU0 после отказа OD3 — состояние проверить
  (gpu-arm сам enable). Откат значения DisableExternal: OD1_GO=1 od1-reg.sh rollback (если понадобится).
- Грабли OD3 (не повторять): съём/disarm до T0+8 даже при аномалиях (disarm упущен — SSH умер к дедлоку);
  неостанавливающие счётчики $t7/$t10 means «сбой был» ≠ «остановок не было» — читать их на каждом съёме.
