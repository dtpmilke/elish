# 01. IRQL

## Таблица (источник: Managing Hardware Priorities)
| IRQL | Где вызываются | Что можно / нельзя |
|---|---|---|
| PASSIVE_LEVEL | DriverEntry, AddDevice, Reinitialize, Unload, большинство dispatch-рутин, системные потоки драйвера, worker-callback | Всё: ожидания (nonarbitrary thread context), Zw*, paged pool, pageable код. |
| APC_LEVEL | часть dispatch-рутин (напр. путь page-fault файловой системы) | Пейджинг допустим (код/данные могут быть paged out), но не получает APC. Ожидание с таймаутом != 0 допустимо (<= APC_LEVEL). |
| DISPATCH_LEVEL | StartIo, IoTimer, DPC (DpcForIsr, CustomDpc, CustomTimerDpc), Cancel (под cancel spin lock) | Нельзя ожидать с ненулевым интервалом (фатально); нельзя paged pool и pageable код (page fault = фатально); spin lock можно. |
| DIRQL | ISR, SynchCritSection | Всё как DISPATCH, плюс как можно короче; spin lock Ke*SpinLock нельзя при IRQL > DISPATCH. |

## Делай
- Пиши код >DISPATCH_LEVEL максимально коротко.
- Код, исполняющийся под spin lock/в DPC, не помечай pageable; данные — nonpaged pool.
- KeRaiseIrql: NewIrql >= текущего; KeLowerIrql только для восстановления после KeRaiseIrql, иначе фатально.
- KeAcquireSpinLock снимай KeReleaseSpinLock (не FromDpcLevel).
- ExAllocatePool2: на DISPATCH_LEVEL только POOL_FLAG_NON_PAGED(_EXECUTABLE).
- Zw*/Nt* файловые и реестровые вызовы вызывай только на PASSIVE_LEVEL (и APC включены).

## Не делай
- KeWaitForSingleObject/MultipleObjects с интервалом != 0 на IRQL >= DISPATCH_LEVEL.
- KeSetEvent(..., Wait=TRUE) из pageable кода (даже на PASSIVE) — возможен фатальный page fault.
- Доступ к paged pool на IRQL > APC_LEVEL.

## Коды останова
- 0xA IRQL_NOT_LESS_OR_EQUAL: P1 = адрес, P2 = IRQL, P3 = 0 read/1 write/8 execute, P4 = IP. P1 < 0x1000 — вероятно NULL. P1 в paged pool — слишком высокий IRQL. Причины: забытый spin lock, pageable код под lock, use-after-free.
- 0xD1 DRIVER_IRQL_NOT_LESS_OR_EQUAL: то же; частая причина — вызов функции выгруженного драйвера или неверный function pointer. Имя драйвера: `dx KiBugCheckDriver`.
- 0xC4 (Verifier) параметры: 0x3B — KeWait* на DISPATCH+; 0x32 — ReleaseSpinLock не на DISPATCH (возможно двойной release); 0x30/0x31 — неверный KeRaise/LowerIrql; 0x73 — MmMapIoSpace на IRQL > DISPATCH; 0x33 — fast mutex на IRQL > APC; 0x12 — free nonpaged pool на IRQL > DISPATCH.

## Образец
```c
KIRQL old;
KeAcquireSpinLock(&ctx->Lock, &old);   // IRQL -> DISPATCH
ctx->Counter++;                         // только nonpaged данные
KeReleaseSpinLock(&ctx->Lock, old);
NT_ASSERT(KeGetCurrentIrql() == PASSIVE_LEVEL); // перед Zw*
```

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/managing-hardware-priorities
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xa--irql-not-less-or-equal
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xd1--driver-irql-not-less-or-equal
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc4--driver-verifier-detected-violation
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-exallocatepool2
