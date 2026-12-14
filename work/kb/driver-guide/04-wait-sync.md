# 04. Ожидания и синхронизация

## Факты (KeWaitForSingleObject)
- Вызывающий на IRQL <= DISPATCH_LEVEL. Если Timeout = NULL или *Timeout != 0 — вызывающий должен быть на IRQL <= APC_LEVEL И в nonarbitrary thread context. Timeout != NULL и *Timeout == 0 — допустимо на IRQL <= DISPATCH_LEVEL (проверка без ожидания).
- Только ожидание в безопасных контекстах: драйверные потоки, DriverEntry, Reinitialize, dispatch-рутины синхронных операций (напр. большинство DeviceIoControl) — на PASSIVE_LEVEL, не в произвольном потоке.
- Timeout: положительное = абсолютное время (от 1601), отрицательное = относительное (100 нс). Точность ограничена гранулярностью системных часов.
- WaitMode: драйверы нижнего/среднего уровня — KernelMode. Для mutex обязательно KernelMode. Alertable = FALSE, где можно. UserMode wait: стек может быть выгружен, нельзя передавать параметры на стеке.
- Проверяй возвращаемое значение: STATUS_USER_APC/STATUS_ALERTED при UserMode/Alertable; STATUS_TIMEOUT.
- Dispatcher object (event, mutex, semaphore, thread, timer) обязан быть в nonpaged памяти.
- KMUTEX можно рекурсивно захватить MINLONG раз, иначе исключение STATUS_MUTANT_LIMIT_EXCEEDED. Для производительности — fast mutex / guarded mutex.
- KeSetEvent/KeReleaseSemaphore/KeReleaseMutex с Wait=TRUE из pageable кода — возможен фатальный page fault.
- KeDelayExecutionThread: ожидание на PASSIVE_LEVEL (в документации не проверял — см. раздел "Не найдено").

## Делай
- Для остановки/пробуждения используй KEVENT + ожидание с таймаутом; цикл while(wait==STATUS_TIMEOUT).
- Fast mutex: IRQL <= APC_LEVEL при захвате (Verifier 0x33), освобождай на APC_LEVEL (0x34).
- Spin lock: короткие секции, nonpaged данные; освобождай на DISPATCH_LEVEL (0x32).
- Фиксируй порядок захвата нескольких lock'ов (иначе deadlock; Verifier Deadlock Detection ловит потенциальные).
- Ожидание готовности чужого драйвера/устройства — с верхней границей времени и повторной проверкой флага остановки.

## Не делай
- Не жди (Timeout != 0) в DPC, ISR, под spin lock, в power-callback на повышенном IRQL: Verifier 0xC4/0x3B.
- Не жди бесконечно в обработчике PnP/Power IRP (удерживает PnP/power-машину: 0x9F).
- Не держи spin lock/mutex во время Zw*I/O.
- Не освобождай KEVENT/структуру, пока другой поток может в ней ждать/сигналить.
- Не ждать на событии, которое сигналит тот же поток после ожидания.

## Допустимое по контексту
| Контекст | Wait с таймаутом |
|---|---|
| Рабочий системный поток PASSIVE | да |
| IRP Dispatch PASSIVE (синхронная операция) | да, в осторожности |
| Start/Stop/Remove | технически да, но блокирует PnP — избегать |
| DPC / timer DPC / ISR | нет (только Timeout=0) |
| Под spin lock | нет |
| APC_LEVEL | да |

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-kewaitforsingleobject
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/managing-hardware-priorities
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc4--driver-verifier-detected-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/driver-verifier-options

Не найдено/не проверено: страница KeDelayExecutionThread, Mutex/FastMutex "Alternatives to Mutex Objects" детально не читались.
