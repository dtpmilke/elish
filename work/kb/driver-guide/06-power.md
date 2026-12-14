# 06. Питание, Modern Standby

## PoRegisterPowerSettingCallback (документировано)
- Регистрирует callback; IRQL = PASSIVE_LEVEL. Параметры: DeviceObject (optional, только для отладки), SettingGuid, Callback, Context, Handle.
- Power manager СРАЗУ вызывает callback с текущим значением настройки (даже если не менялась); первый вызов может произойти ДО возврата из PoRegisterPowerSettingCallback.
- Рекомендация MS: регистрировать в DriverEntry (WDM); KMDF — в EvtDeviceSelfManagedIoInit, снимать в EvtDeviceSelfManagedIoCleanup; не в EvtDriverDeviceAdd (стек может быть не построен).
- Callback вызывается на PASSIVE_LEVEL при смене настройки (по переходу состояния или изменению менеджером). Прототип: NTSTATUS POWER_SETTING_CALLBACK(LPCGUID SettingGuid, PVOID Value, ULONG ValueLength, PVOID Context). Объявляй через тип POWER_SETTING_CALLBACK + _Use_decl_annotations_ (для Code Analysis/SDV).
- Снятие: PoUnregisterPowerSettingCallback(Handle) — обязательно до освобождения Context/выгрузки.
- GUID_CONSOLE_DISPLAY_STATE (6FE69556-704A-47A0-8F24-C28D936FDA47): kernel-режим; значения монитора (on/off/dimmed — см. Wdm.h). Доступно с Windows 8. Для kernel вместо GUID_SESSION_DISPLAY_STATUS.

## Делай
- В callback только: проверить размер Value == sizeof(ULONG) (ValueLength!), сохранить значение в nonpaged поле, KeSetEvent для рабочего потока. Работа — в потоке.
- Register в точке, где контекст уже полностью инициализирован (учти немедленный вызов).
- Unregister при Stop/Remove/Unload ДО остановки/освобождения структур, на которые смотрит callback; затем останови поток.
- Для устройства без политики питания: передавай power IRP вниз (IoSkipCurrentIrpStackLocation + PoCallDriver; на Vista+ PoStartNextPowerIrp не обязателен и ничего не делает, до Vista — обязателен); сам IRP не завершай, если не PDO.
- Наследуй DO_POWER_PAGABLE от нижележащего устройства (Verifier 0x23F fatal, если нет). Если драйвер будет вызван на DISPATCH для power — флаг не ставь; для pageable-пути флаг должен совпадать со стеком.
- В power IRP не выполняй Zw*-файловые операции (PowerIrpDDis).

## Не делай
- Не делай ожиданий/файлового I/O/MMIO-доступа в самом callback и в обработчике SET_POWER.
- Не используй Context после PoUnregister.
- Не обращайся к устройству/MMIO, пока питание D0 не подтверждено; после выхода из сна подожди завершения возобновления (PoFx/D0Entry, либо флаг по GUID).
- Не держи систему "занятой": непрерывный поллинг, короткие таймеры, постоянный I/O мешают Modern Standby/DRIPS (в документации: после остановки софта драйверы должны быть подготовлены к low-power; устройства, блокирующие SW DRIPS, переводятся в low power принудительно — Directed Deepest Runtime Idle).
- Не завершай power IRP со статусом, которого не понимаешь (Verifier 0x230–0x232, 0x219/0x21A).

## Коды
- 0x9F DRIVER_POWER_STATE_FAILURE: P1=1 — удаляется device object с незавершённым power-запросом; 2/0x500 — IRP завершён, но не вызван PoStartNextPowerIrp (старые ОС); 3 — устройство держит power IRP слишком долго (P2 PDO, P3 nt!_TRIAGE_9F_POWER, P4 IRP; таймаут обычно 10 минут); 4 — power-переход ждёт PnP lock; 5/6 — directed power transition (DFx) не завершён.
- 0x133: см. 10.

## Образец
```c
NTSTATUS PowCb(LPCGUID g, PVOID v, ULONG len, PVOID c) {
  PCTX x = c;
  if (IsEqualGUID(g, &GUID_CONSOLE_DISPLAY_STATE) && len == sizeof(ULONG)) {
     InterlockedExchange(&x->DisplayState, *(PULONG)v);
     KeSetEvent(&x->Wake, IO_NO_INCREMENT, FALSE);
  }
  return STATUS_SUCCESS;
}
```

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-poregisterpowersettingcallback
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-postartnextpowerirp
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x9f--driver-power-state-failure
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc9--driver-verifier-iomanager-violation
- https://learn.microsoft.com/en-us/windows/win32/power/power-setting-guids (по результатам поиска; страница не читалась целиком)
- https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/prepare-software-for-modern-standby (по результатам поиска)

Не найдено: PoRegisterDeviceNotify (не искал/не нашёл страницы); точный перечень значений GUID_CONSOLE_DISPLAY_STATE (смотреть Wdm.h); отдельной страницы "что драйвер не должен делать в Modern Standby" — только общее описание; handling IRP_MN_SET_POWER (URL handling-irp-mn-set-power-for-a-device-power-state вернул 404).
