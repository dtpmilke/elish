# E1k — E1j + гашение блока 3 (видео) в памяти, 2026-11-12 00:42–01:10

ESP 9868a8ff… → 9d8a3f05… (esp-live/fixed-1112-0042), ESP_WRITE_VERIFIED (пользователь). Пресет preset-e1k.kd: в действии [PATCH] ставится bp 0x29c604 (цикл блоков 0x29ba78: x21=ctx, w20=i, x22=блок) — при w20==3 `ed @x22+0x630 0`.
Грабли: initial-stop отдал все строки с rc=1 (обёртка держала зависший запрос ~60 с после начальной остановки); пресет переотправлен вручную (все rc=0), затем g. Цель стояла в начальной остановке ~10 мин без вреда.
gpu-arm 01:01:09. Сырые: e1k/kd-arm.log, e1k/uf-DpiFdoStartAdapter.txt.

## Факты
1. [DDI-ADD] → [DDI-START] → [PATCH] (обе правки) → [IDLE-RET] w0=1 → **[SKIP-B3]** ([ctx+0x1a28] 1→0) → **[SA-DDI-RET] w0=0** → **BSOD НЕТ**.
2. [SA-TELEM] x2=c00000bb x3=0xf → [DDI-REMOVE] (кольца уже пустые) → выгрузка qcdx. Цель жива.
3. uf DpiFdoStartAdapter: FailureReason 0xf ставится на +0xaec после `bl DpiFdoEnumChildDevices` (+0xac4) с отрицательным статусом (WdLog 0x3B71). Т.е. **перечисление детей (DxgkDdiQueryChildRelations qcdx = .text 0x50d0) → c00000bb**.
4. Значит E1g (DisableVideo) тоже доходил до этой стадии (reason 15) — там StartDevice, видимо, был успешен.

## Вывод
Видео-блок 3 = источник SError (подтверждено: без него BSOD нет). Следующая стена — QueryChildRelations/перечисление дисплейных детей → NOT_SUPPORTED.
QCR 0x50d0: x0 ctx, x1 массив детей, x2 размер; 0x5350 выбирает индекс; для типа ≠1/2 берёт [ctx + i*0x6a8 + 0xbf0] (тот же массив блоков). Логи отказов: 4e5, 4f2, далее 0x51b0…
E1l: bu 0x50d0 + bp /1 на lr → статус и кольца (qcdx ещё загружен).

## Состояние
Windows под kd (running), qcdx выгружен, Start=4, DxKMD\VIDEO пуст.

## Второй arm в той же загрузке (вариант A, допуск «го А»), 01:05
- Точка на qcdx 0x50d0 сработала ВНУТРИ StartDevice (x1=7f020000) → 0x50d0 не QueryChildRelations (разбор DDI-таблицы 0x26e140 неверен по смещениям).
- StartDevice c0000001: GMU HFI таймаут, кольцо = E1i один в один (497/c88/e91/15af×4/…/3e8) → после первого старта/остановки GMU в плохом состоянии; второй arm в загрузке непоказателен (подтверждено). Кольцо: e1l/e1l-ring.bin, e1l/ring.txt.
- Завершено shutdown /r → Android 01:07.
- E1l (новая загрузка): preset-e1l.kd = E1k + dxgkrnl!DpiDxgkDdiQueryChildRelations (+возврат), QueryChildStatus, DpiFdoStartAdapter+0xac8 (возврат DpiFdoEnumChildDevices; кольца при ошибке).

## E1l (свежая загрузка, 01:13–01:25)
- ESP 8804dc4c… → a0d36af4… (пользователь). Пресет preset-e1l.kd, rc=0 все. gpu-arm 01:18:41.
- [PATCH] → [IDLE-RET] w0=1 → [SKIP-B3] → [SA-DDI-RET] w0=0 → [QCR] (dxgkrnl!DpiDxgkDdiQueryChildRelations) → [QCR-RET] **w0=0** → [ENUM-RET] **c00000bb** → [SA-TELEM] c00000bb/0xf. QueryChildStatus не вызывался. Кольца на ENUM-RET пустые (dd poi в действии не печатает — не разобрано).
- Вывод: qcdx отдаёт список детей успешно, NOT_SUPPORTED возвращает сам dxgkrnl!DpiFdoEnumChildDevices при проверке дескрипторов (uf: e1l2/uf-EnumChild.txt; коды строк WdLog 0x152B…0x1708 пишутся в [x22]).
- E1m: дамп массива детей на возврате QCR + точка на ветке отказа +0x7e0 с чтением [x22].
