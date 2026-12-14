# 10. Диагностика сбоев

Общее: `!analyze -v`, `.bugcheck`, `dx KiBugCheckDriver` (имя виновного драйвера), `k*`, `.trap`, `lm t n`, `!irql`.

| Код | Имя | Параметры (документировано) | Типичная причина для нас |
|---|---|---|---|
| 0xA | IRQL_NOT_LESS_OR_EQUAL | P1 адрес, P2 IRQL, P3 0 R/1 W/8 X, P4 IP | paged/NULL/освобождённое на DISPATCH; pageable код под lock. P1<0x1000 = NULL |
| 0x1E | KMODE_EXCEPTION_NOT_HANDLED | P1 код, P2 адрес; 0x80000002 misalign, 0x80000003 brk без debugger, 0xC0000005 AV | исключение вне __try |
| 0x50 | PAGE_FAULT_IN_NONPAGED_AREA | P1 адрес, P2 (Arm: 0 R/1 W/8 X), P3 IP, P4 тип (0 freed PTE, 2 нет PTE, 4 non-canonical, 0xF user VA) | чтение чужой/выгруженной памяти; try/except НЕ спасает |
| 0x7E | SYSTEM_THREAD_EXCEPTION_NOT_HANDLED | P1 код, P2 адрес, P3 exception record (.exr), P4 context (.cxr) | исключение в нашем системном потоке |
| 0xC4 | DRIVER_VERIFIER_DETECTED_VIOLATION | P1 тип: 0x3B wait на DISPATCH+, 0x32 release spinlock не на DISPATCH, 0x15 free пула с таймером, 0x60/0x62 утечки при unload, 0x61 аллок при unload, 0x73 MmMapIoSpace IRQL>DISPATCH | нарушения IRQL/ресурсов |
| 0xC9 | DRIVER_VERIFIER_IOMANAGER_VIOLATION | P1 типы 0x01–0x12, также 0x2xx/0x3xx сообщения (0x226 IRP не передан/не завершён, 0x23F DO_POWER_PAGABLE, 0x243 DO_DEVICE_INITIALIZING, 0x24A Zw файл не на PASSIVE) | PnP/Power IRP ошибки |
| 0xCE | DRIVER_UNLOADED_WITHOUT_CANCELLING_PENDING_OPERATIONS | P1 адрес, P2 0 R/1 W, P3 адрес обращения | выгрузка с живыми DPC/таймер/поток/worker/lookaside |
| 0xD1 | DRIVER_IRQL_NOT_LESS_OR_EQUAL | P1 память, P2 IRQL, P3 0 R/1 W/2,8 X, P4 IP | вызов функции выгруженного драйвера; указатель-функция |
| 0xFC | ATTEMPTED_EXECUTE_OF_NOEXECUTE_MEMORY | не удалось прочитать страницу (404) | исполнение данных/выгруженного кода |
| 0x109 | CRITICAL_STRUCTURE_CORRUPTION | P4 тип региона (0x0 data, 0x1 function mod, 0x1C driver object, 0x19 module list, 0x27–0x29/0x101 pool) | порча ядра/пула, запись в чужой код/структуры |
| 0x101 | CLOCK_WATCHDOG_TIMEOUT | P1 интервал, P3 PRCB, P4 индекс CPU | CPU завис/дедлок на повышенном IRQL |
| 0x133 | DPC_WATCHDOG_VIOLATION | P1=0 один DPC/ISR превысил лимит (P2 тики, P3 лимит); P1=1 кумулятивно долго на DISPATCH+ (P2 период) | долгий цикл на DISPATCH+; DPC <= 100 мкс, ISR <= 25 мкс (рекомендация) |
| 0x9F | DRIVER_POWER_STATE_FAILURE | P1: 1 device object с висящим power-запросом; 3 IRP заблокирован слишком долго; 4 ждёт PnP lock; 5/6 directed power transition | долгое ожидание в Start/power-обработчике |
| 0x14E | SOC_CRITICAL_DEVICE_REMOVED | P1 ID удалённого устройства (4 символа) если известно; P2–P4 reserved (по результату поиска) | критичное SoC-устройство пропало |
| 0x124 | WHEA_UNCORRECTABLE_ERROR | P1 тип источника, P2 адрес WHEA_ERROR_RECORD (`!errrec`), 0x11 Arm Synchronous External Abort, 0x12 Arm SError | аппаратная ошибка (в т.ч. доступ к MMIO без питания — вывод) |

## Kernel-Power 41, dump
- Event 41 = система перезагрузилась без чистого выключения; бывает после bugcheck, но также после hard reset/потери питания. Для bugcheck ищи Event 1001 (WER-SystemErrorReporting). Если Event 41 без BugcheckCode — вероятно, hard reset/watchdog/PMIC, дампа нет (на основании TechNet wiki и Q&A; официальную troubleshoot-страницу прочитать не удалось).
- CrashControl (HKLM\SYSTEM\CurrentControlSet\Control\CrashControl: CrashDumpEnabled, AutoReboot, DedicatedDumpFile, ...) — в этом сеансе документацию не нашёл. Ограничение для нашего устройства (из CLAUDE.md проекта): BSOD-логи на UFS не пишутся, нужен живой kd.
- 0x124/Arm SEA/SError часто не оставляют дампа (не документировано — вывод).

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xa--irql-not-less-or-equal
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x1e--kmode-exception-not-handled
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x50--page-fault-in-nonpaged-area
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x7e--system-thread-exception-not-handled
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc4--driver-verifier-detected-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc9--driver-verifier-iomanager-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xce--driver-unloaded-without-cancelling-pending-operations
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xd1--driver-irql-not-less-or-equal
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x109---critical-structure-corruption
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x101---clock-watchdog-timeout
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x133-dpc-watchdog-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x9f--driver-power-state-failure
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x124---whea-uncorrectable-error
- https://learn.microsoft.com/en-ie/windows-hardware/drivers/debugger/bug-check-0x14e--soc-critical-device-removed
- https://learn.microsoft.com/en-us/archive/technet-wiki/14246.kernel-power-event-id-41

Не найдено: 0xFC (страница не прочитана), точная страница Kernel-Power 41 (MS Learn), CrashControl.
