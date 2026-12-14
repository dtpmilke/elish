# MUST: правила WDM-драйвера (ARM64, Win11 26100)
1. Start/AddDevice: возвращай быстро; никаких ожиданий/опроса/Zw* в Start. Долгое - в системный поток.
2. Start: сначала передай IRP вниз и дождись completion, потом свои операции.
3. Повторный Start (restart-device) должен работать: всё состояние инициализируй в Start, освобождай в Stop/Remove.
4. Remove/Surprise: сначала останови поток и колбэки, потом unmap MMIO, detach, delete. Remove всегда успешен.
5. Поток: PsCreateSystemThread, ObReferenceObjectByHandle, ZwClose(handle). Стоп: KeSetEvent, KeWaitForSingleObject(PETHREAD), ObDereferenceObject.
6. Поток заканчивай PsTerminateSystemThread; не выходи из Unload/Remove, пока он жив (0xCE/0x50/0xD1).
7. Wait с таймаутом != 0 только на IRQL <= APC_LEVEL; на DISPATCH+ запрещено (0xC4/0x3B). Все ожидания с таймаутом и флагом остановки.
8. Выше APC_LEVEL: нет paged pool, pageable кода, Zw*, ожиданий. Данные под spin lock/DPC - NonPaged.
9. Zw*File/ZwCreateFile только PASSIVE_LEVEL, не из power callback/power IRP/DPC, OBJ_KERNEL_HANDLE.
10. Журнал: сообщения в NonPaged кольцевой буфер, запись в файл только из рабочего потока, после resume с задержкой, повтором и без lock'ов.
11. PoRegisterPowerSettingCallback (PASSIVE): первый вызов бывает до возврата Register; в callback только запомнить значение и KeSetEvent. Unregister ДО освобождения Context.
12. Power IRP: чужие не завершай, передавай вниз; наследуй DO_POWER_PAGABLE.
13. Modern Standby: никакого поллинга/частых таймеров; при display off (GUID_CONSOLE_DISPLAY_STATE) молчи.
14. MMIO: MmMapIoSpaceEx(PAGE_NOCACHE), MmUnmapIoSpace на всех путях; читай только при подтверждённом питании блока.
15. SEH не ловит неверный kernel VA (0x50), SError/Synchronous External Abort (WHEA 0x124 P1=0x11/0x12). try/except не защита MMIO.
16. MmIsAddressValid не гарантия (TOCTOU, MS не рекомендует). Чужую память: ссылка на объект драйвера + копия в локальный буфер под __try.
17. ExAllocatePool2: ненулевой тег, проверка NULL, NonPaged для DISPATCH+, не выходи за размер.
18. Освобождай всё на всех путях ошибки (единый cleanup), обнуляй указатели; проверяй каждый NTSTATUS.
19. DPC <= 100 мкс, ISR <= 25 мкс; длинные циклы на DISPATCH+ дают 0x133/0x101.
20. KEVENT/KTIMER/KMUTEX только в NonPaged; не освобождай, пока кто-то ждёт на них.
21. Перед сдачей: Verifier (special pool, IRQL, pool tracking, deadlock, DDI, low resources) + 50 циклов pnputil /restart-device.
