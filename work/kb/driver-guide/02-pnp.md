# 02. PnP: Start / Stop / Remove

## Факты из документации
- IRP_MN_START_DEVICE шлётся для нового устройства или для перезапуска после остановки (resource rebalancing).
- Function/filter драйвер: поставь IoCompletion routine, передай Start вниз и ОТЛОЖИ свои start-операции до завершения нижними драйверами. Шина стартует первой.
- Пока Start не завершён, PnP отклоняет create-запросы и не публикует device interfaces.
- Если какой-либо драйвер провалил Start: PnP шлёт IRP_MN_REMOVE_DEVICE всему стеку; драйверы откатывают Start (если успели) и AddDevice, отсоединяются. Устройство помечается "failed start".
- DispatchPnP работает в контексте системного потока на PASSIVE_LEVEL; временная память для инициализации может быть paged, но должна быть освобождена до возврата из DispatchPnP (если драйвер не управляет устройством со страничным файлом).
- ISR может быть вызван сразу после IoConnectInterrupt в ветке Start — ISR должен отличать спуриозное прерывание.
- IRP_MN_STOP_DEVICE на Windows 2000+ — только пауза для перераспределения ресурсов, это не шаг к удалению; Remove может прийти без Stop.
- QUERY_REMOVE: если все драйверы вернули success — состояние remove-pending, нельзя начинать операции, мешающие удалению. CANCEL_REMOVE возвращает в started.
- SURPRISE_REMOVAL: все драйверы обязаны обработать, статус STATUS_SUCCESS; отменить нельзя; провалить outstanding I/O, освободить аппаратные ресурсы, не допускать обращений к устройству. Затем после закрытия всех handle — REMOVE_DEVICE.
- REMOVE_DEVICE: драйверы обязаны успешно обработать; cleanup, detach, delete device objects. Драйвер должен быть готов к Remove в любой момент после AddDevice.
- После повторного обнаружения устройства снова вызываются AddDevice и Start.

## Делай
- Start: быстро (миллисекунды). Долгие/ожидающие операции (поллинг, ожидание готовности чужого драйвера, файловый I/O) — в системный поток, запущенный из Start (или лучше отложенно), с событием остановки.
- В Start инициализируй ВСЁ состояние заново (событие остановки, флаги, счётчики): он может выполниться повторно после Stop и restart-device.
- Парно: что создано в Start — освобождается в Stop; что в AddDevice — в Remove.
- Завершай Start со статусом; при ошибке освободи уже взятое сам (Remove придёт, но будь идемпотентным: проверяй NULL/флаги).
- На Remove/Surprise: останови поток (см. 03), отмени колбэки (см. 06), unmap MMIO, затем IoDetachDevice и IoDeleteDevice.

## Не делай
- Не блокируй Start циклом ожидания: PnP lock держится, остальные PnP/power операции встают (грозит 0x9F параметр 4 — power transition timed out waiting for PnP lock).
- Не публикуй указатели на память, которую освободишь в Stop, без синхронизации.
- Не провали Remove; не завершай PnP IRP, которого не понимаешь (передай вниз).
- Не освобождай device object, пока есть outstanding IRP/поток (Verifier: 0x21D/0x21E, 0x240).

## Каркас (идея)
```c
case IRP_MN_START_DEVICE:
    IoCopyCurrentIrpStackLocationToNext(Irp);
    KeInitializeEvent(&ev, NotificationEvent, FALSE);
    IoSetCompletionRoutine(Irp, OnLowerDone, &ev, TRUE, TRUE, TRUE);
    st = IoCallDriver(ext->Lower, Irp);
    if (st == STATUS_PENDING) { KeWaitForSingleObject(&ev, Executive, KernelMode, FALSE, NULL); st = Irp->IoStatus.Status; }
    if (NT_SUCCESS(st)) st = DoQuickStart(ext);   // без ожиданий; поток стартует асинхронно
    Irp->IoStatus.Status = st; IoCompleteRequest(Irp, IO_NO_INCREMENT); return st;
```

## Коды
- 0x9F (параметр 4): power transition timed out waiting to synchronize with PnP.
- Verifier 0xC9: 0x243 — не снят DO_DEVICE_INITIALIZING в AddDevice; 0x241/0x242 — detach/delete во время surprise remove; 0x226 — IRP не передан и не завершён.

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/starting-a-device
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/design-guidelines-for-starting-devices
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/understanding-when-remove-irps-are-issued
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x9f--driver-power-state-failure
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc9--driver-verifier-iomanager-violation

Не найдено: явного лимита времени на Start в документации нет (вывод про "быстро" — следствие PnP lock/0x9F, не цитата).
