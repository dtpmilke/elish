# OD3 — дедлок дисплея: qcdx+0x28f510 (§3), офлайн по p1v 3858ca93 (агент elish-research a44ef74f, записал координатор; ключевые RVA сверены координатором)

## Вывод
- [факт] qcdx+0x28f510 — возврат из бесконечного KeWaitForSingleObject на **KEVENT A+0x4040** («ворота»), A = hAdapter (x0 DDI), на входе DDI
  **SetTimingsFromVidPn = 0x28f450** (слот +0x3b8 таблицы DriverEntry 0x132e8; имя по стеку dxgkrnl).
  Сверено координатором: 0x28f4e0 mov x15,#0x4040; 0x28f4f4 ldr x8,[x8,#0x370] → IAT 0x14a370 = KeWaitForSingleObject; x1..x4 = 0 (Timeout NULL);
  0x28f508 add x0,x22,x15; 0x28f50c blr x8. Инициализация 0x29a814..0x29a82c: KeInitializeEvent(A+0x4040, Synchronization, signaled) (IAT 0x14a380).
- [факт] Отпускают (KeSetEvent, IAT 0x14a330): 0x290c5c — сам SetTimings ТОЛЬКО при ошибке; 0x28e7d0 — CommitVidPn (0x28da40, синхронный);
  0x26df90 — колбэк 0x26dc80 (сверено: 0x26df74 cbz x21 → KeSetEvent(A+0x4040)). При успехе SetTimings ставит задание потоку дисплея 0x238c0
  (очередь D+0x1188, KeSetEvent D+0x1108, мьютекс очереди D+0x1138), а ворота отпускает колбэк 0x26dc80, который поток зовёт ПОСЛЕ возврата 2c5028
  (0x23b50 ldr x19,[x20,#0x1c8]; 0x23b68 blr x19). D = [A+0x3ba0].
- [факт] Объект D-deadlock (мьютекс D+0x1098, ожидание 0x2c7728, освобождение 0x2c3264, IAT 0x14a390 KeReleaseMutex) — другой объект, раскладка 11.11 в p1v сохранена.
  Задание в 2c5028 держит D+0x1098 всё время между 2c56c8 и 2c5f08 (CFG, единственный ret 2c6180).
- [г, высокая] Общий корень: задание потока дисплея висит в 2c5028 → … → db85c (KeWaitForMultipleObjects, IAT 0x14a150) после TDR ⇒ колбэк 0x26dc80 не зовётся ⇒
  ворота A+0x4040 не отпущены ⇒ следующий SetTimings (dwm после TDR) висит в 0x28f510, держа fast resource win32k (112 waiters). Стек потока дисплея в OD3 не снят —
  перенос из E1cx/E1da/OD1. Чего ждёт db7d0 (объект из таблицы 0x1d3e00) и кто его сигналит — НЕ установлено («DSI CMD_DMA_DONE» из PLAN:266 из p1v не подтверждено).
- [г] Второй путь к тому же симптому: 0x290924 b.eq 0x29099c — при пустом списке D+0x1178 задание не ставится, ворота остаются взятыми (маловероятно).

## На следующем стопе дедлока снять (только RAM, H из [SLEEP-OBS])
`dq H+0x3bb0 L1` (= H ⇒ H это A); `dq H+0x3ba0 L1` (= D); `dt nt!_KEVENT H+0x4040` (SignalState 0 = ворота заняты); `dt nt!_KMUTANT D+0x1098` (владелец) и D+0x1138;
списки D+0x1178 / D+0x1188; поток со стартом 0x238c0: `.thread` + `k`.

## Связь с планом
Дедлок — следствие TDR, а не первопричина. Если p1w уберёт сбой SMMU → HANG → TDR, дедлок не наступит; иначе — отдельная ветка (что ждёт db7d0 после сброса).

## Подтверждение на живой цели — AS4 (2026-11-17 ~14:30, «Possible deadlock», сырые work/runs/as4-deadlock.log)
- [факт] Владелец fast resource 0xffffdc0a6555f610 (56 excl. waiters) — поток ffffdc0a69f6d080: KeWaitForSingleObject ← qcdx+0x28f510 ← DdiSetTimingsFromVidPn ← … ← NtUserSetDisplayConfig (как OD3). В кадре 04 x22 = A = ffffdc0a623d7000; [A+0x3bb0] = A (подтверждает A).
- [факт] **KEVENT A+0x4040 = 00060001 / SignalState 0** (Synchronization, занят), список ожидания → ffffdc0a69f6d1b8 (блок ожидания владельца).
- [факт] D = [A+0x3ba0] = ffffdc0a66abf000 (H этой загрузки = ffffdc0a66ac1000 = D+0x2000). **KMUTANT D+0x1098: SignalState 0, OwnerThread = ffffdc0a644a9100**, ожидающих нет. Мьютекс очереди D+0x1138 свободен (SignalState 1). Список D+0x1178 — одна запись; очередь заданий D+0x1188 пуста ⇒ задание забрано потоком дисплея.
- [факт] Поток ffffdc0a644a9100 (системный, старт qcdx+0x23a90): KeWaitForMultipleObjects ← **qcdx+0xdb85c** ← 0xd9e00 ← 0x1058f8 ← 0xf4154 ← 0xf50d0 ← 0xf3b7c ← 0x9a39c ← 0x98904 ← 0xb2510 ← 0x2ce34c ← **0x2c59a8** (задание 0x2c5028) ← 0x23a90.
- ⇒ [факт] Модель агента подтверждена: задание потока дисплея висит в 0xdb85c, держа D+0x1098; колбэк 0x26dc80 не вызван; ворота A+0x4040 не отпущены; SetTimings висит. Чего ждёт 0xdb85c (объекты KeWaitForMultipleObjects) — следующий шаг (на такой же остановке: `.thread <поток дисплея>; .frame /r 4` и объекты из x0/x1 вызова).
