# 09. Driver Verifier, статический анализ

## Driver Verifier: опции (decimal rule class IDs, /rc)
Стандартный набор: Special pool (1), Force IRQL checking (2), Pool tracking (4), I/O verification (5), Deadlock detection (6), DMA checking (8), Security checks (9), Miscellaneous checks (12), DDI compliance checking (18), WDF verification (34).
Дополнительные: Randomized low resources simulation (3), Force pending I/O (10), IRP logging (11), Invariant MDL stack (14)/driver (15), Power framework delay fuzzing (16), Port/miniport (17), Systematic low resources simulation (19), DDI compliance additional (20), Kernel synchronization delay fuzzing (24), Code integrity (26), Driver isolation (33, требует 36), Additional IRQL checking (35), Enable DIF (36). Опции 10, 11, 14, 15 требуют включённой I/O verification.
Синтаксис: `verifier /standard /driver name.sys` или `/rc <id>...` (Win10 17627+).

## Что даёт
- Special pool: переполнение/недозапись/использование после освобождения.
- Force IRQL checking: инвалидирует pageable код — находит доступ к paged памяти на неверном IRQL или под spin lock.
- Pool tracking: проверка, что при выгрузке освобождены все выделения (0xC4/0x60,0x62; 0x61 — аллокация во время выгрузки).
- I/O verification: IRP из special pool, контроль PnP/Power/WMI IRP (стресс). Даёт 0xC9 с кодами 0x2xx.
- Deadlock detection: spin lock, mutex, fast mutex — потенциальные взаимоблокировки.
- DDI compliance checking: те же правила использования DDI, что у SDV (IRQL для вызываемых функций и т.д.). Additional IRQL checking: IrqlIoRtlZwPassive (Zw*/Io*/Rtl* только PASSIVE) и IrqlNtifsApcPassive.
- Low resources simulation (случайный/систематический отказ аллокаций): проверка путей ошибок и cleanup — идеально для нашей проблемы "ресурсы не освобождены на всех путях".
- Power framework delay fuzzing: только для драйверов, использующих PoFx; для чисто WDM-наблюдателя не рекомендуется.
- Kernel synchronization delay fuzzing: рандомизация потоков для гонок.
- Всегда активные автоматические проверки: память на неверном IRQL, неправильные spin lock/освобождение пула, смена стеков, free пула с активным таймером; при выгрузке проверка освобождения ресурсов.

## Как проверять жизненный цикл без железа
1. На любой тестовой Win11 ARM64/x64-ВМ (тот же код, макросы по архитектуре) — загрузи драйвер как root-enumerated device (devcon/pnputil /add-driver /install).
2. `verifier /standard /driver mydrv.sys` + `/rc 3 19 24` (low resources, delay fuzzing); перезагрузка.
3. Циклы: `pnputil /disable-device` + `/enable-device`, `/restart-device`, `/remove-device` + `/scan-devices`, sleep/resume (если доступно) — минимум 50–100 итераций; смотри отсутствие 0xC4/0xC9/0xCE/0x133.
4. `!verifier 3 mydrv.sys` в отладчике: незавершённые выделения (0xC4 / 0x62).
5. Ошибки I/O Verification в kd: можно b/i/z/r/d (break/ignore/zap/remove/disable) — только для 0xC9-класса и только с подключённым отладчиком.

## Static Driver Verifier / CodeQL / Code Analysis
- SDV: WDM, KMDF, NDIS, Storport; DDI compliance rules. В WDK/EWDK >= 24H2 (build 26017+) SDV НЕ поставляется и не поддерживается; для legacy — EWDK Win11 22H2 (10.0.22621, окт. 2023) + VS Build Tools 17.1.5.
- CodeQL — основной статический инструмент для драйверов (страница "CodeQL and the Static Tools Logo Test"); содержимое не читалось подробно.
- Code Analysis for Drivers (/analyze, Microsoft.Windows.Driver.* rulesets): страницу конкретно не читал (упомянута в доке PoRegisterPowerSettingCallback: объявляй функции типами ролей + _Use_decl_annotations_, иначе анализ не видит ошибок). Рекомендация из этой доки: использовать тип роли (POWER_SETTING_CALLBACK, DRIVER_UNLOAD, KSTART_ROUTINE, DRIVER_DISPATCH и т.д.).

## Не найдено / не проверено
- Деталей /analyze и ruleset-имён, команды CodeQL для драйверов.
- Совместимости Driver Verifier на ARM64 для Snapdragon-устройства с тест-подписью (verifier есть в Windows, но особенности не проверялись).

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/driver-verifier-options
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/static-driver-verifier-concepts
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/static-driver-verifier
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc4--driver-verifier-detected-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc9--driver-verifier-iomanager-violation
