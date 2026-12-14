# 11. Чек-лист самопроверки (по убыванию серьёзности)

Критично (BSOD / зависание)
1. Ни одного Wait с таймаутом != 0 в Start/Stop/power-обработчиках/DPC; Start возвращается быстро, работа в потоке.
2. Поток драйвера всегда останавливается синхронно (Set event -> Wait по PETHREAD -> ObDereference) ДО выхода из Remove/Unload.
3. Нет использования данных/кода после выгрузки: чужой драйвер защищён ссылкой (ObReference) либо читается копированием под проверками; указатели функций чужого драйвера не хранятся.
4. Все DPC, таймеры, work items, power-callback, потоки отменены в Stop/Remove; PoUnregisterPowerSettingCallback вызван до освобождения Context.
5. IRQL: нет Zw*/paged/ожиданий на DISPATCH+; spin lock под nonpaged данными; нет pageable кода под lock.
6. Чтение чужого kernel VA: не только try/except — валидация диапазона + ссылка на объект; результат копируется.
7. MMIO читается только при подтверждённом питании/clock; SEH не считается защитой от SError/SEA (0x124).
8. Нет файлового I/O из power callback / power IRP / DISPATCH; запись журнала только из потока, после resume — с задержкой и повторами.
9. Нет бесконечных циклов/ожиданий без флага остановки; все ожидания ограничены.
10. Нет double free, free с активным таймером, записи за границу (Verifier special pool/pool tracking чисты).

Важно (корректность жизненного цикла)
11. Повторный Start после Stop/restart-device корректен: всё состояние (события, флаги, счётчики, handles) заново инициализируется в Start.
12. Каждый ресурс освобождается на всех путях ошибки (единый cleanup), включая MmUnmapIoSpace, ZwClose, ExFreePool, IoDetachDevice, IoDeleteDevice.
13. Start не освобождает/не удаляет то, что принадлежит AddDevice; Remove идемпотентен и всегда успешен.
14. SURPRISE_REMOVAL, REMOVE_DEVICE, QUERY_REMOVE/CANCEL_REMOVE обработаны; неизвестные PnP/Power IRP передаются вниз.
15. DO_POWER_PAGABLE/DO_BUFFERED_IO/DeviceType унаследованы от нижнего устройства; DO_DEVICE_INITIALIZING снят в AddDevice.
16. Все NTSTATUS проверяются; при ошибке нет использования невалидных указателей.
17. Все диспетчерские объекты в nonpaged памяти; события на стеке только при KernelMode wait.

Хорошая практика
18. Пул: ExAllocatePool2, ненулевой уникальный тег, проверка NULL, NonPaged где нужно.
19. Журнал: кольцевой буфер в nonpaged, ограничение размера/частоты (не будить систему постоянно в Modern Standby).
20. Callback'и объявлены типами ролей + _Use_decl_annotations_; Code Analysis/CodeQL без предупреждений.
21. Нет MmIsAddressValid как единственной проверки.
22. SEH: фильтры простые, счётчик ошибок, выход при повторяющихся исключениях.
23. Нет опроса в тугом цикле; период >= сотен мс; при экране off (GUID_CONSOLE_DISPLAY_STATE) — тишина.
24. Реестр: проверка типа/длины значения, OBJ_KERNEL_HANDLE, ZwClose.

Верификация
25. Driver Verifier standard + low resources (3/19) + delay fuzzing (24) + DDI compliance — без нарушений.
26. 50+ циклов pnputil /restart-device и disable/enable/remove — без утечек (`!verifier 3`), без 0xC4/0xC9/0xCE.
27. Тест Remove/Unload во время работающего потока и во время записи журнала.
28. Тест выхода из сна: первая запись журнала не раньше стабилизации storage; нет зависания.

## Источники
См. файлы 01–10; сводно:
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/driver-verifier-options
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/managing-hardware-priorities
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/understanding-when-remove-irps-are-issued
