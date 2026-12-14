# 08. SEH в драйверах

## Факты ("Handling Exceptions")
- Система ловит исключения: аппаратные (access violation, misalignment, illegal/privileged instruction, деление на ноль, breakpoint/single step) и программные (guard-page violation, page-read error — I/O ошибка при подкачке страницы).
- Операции, которые могут бросить исключение, оборачиваются в try/except. Типичные: доступ к user-mode буферам; ProbeForRead/ProbeForWrite (бросают STATUS_ACCESS_VIOLATION); MmProbeAndLockPages; MmMapLockedPages. Любой доступ к буферу после Probe тоже внутри try/except.
- Необработанное исключение = bugcheck. Драйвер, который вызвал исключение, обязан сам его обработать; нижний драйвер не может надеяться на верхний.
- Драйвер может сам бросать: ExRaiseStatus, ExRaiseAccessViolation, ExRaiseDatatypeMisalignment — и обязан обработать.
- SEH != C++ исключения; ядро не поддерживает C++ исключения.
- 0x1E KMODE_EXCEPTION_NOT_HANDLED (P1 код исключения, P2 адрес): 0x80000002 misalignment, 0x80000003 breakpoint/ASSERT без отладчика, 0xC0000005 access violation. В системном потоке — 0x7E (P3 exception record, P4 context).
- 0x50: "Invalid system memory was referenced. This cannot be protected by try-except." Неверный/освобождённый kernel VA в nonpaged области -> bugcheck даже внутри __try.
- WHEA_UNCORRECTABLE_ERROR 0x124 содержит ARM-источники: P1 = 0x11 "Arm Synchronous External Abort", P1 = 0x12 "Arm SError Interrupt" (P2 = WHEA_ERROR_RECORD). Это аппаратные ошибки платформы, приводящие к краху, не к SEH-исключению в драйвере.

## Что SEH ловит / не ловит (итог по документации + вывод)
Ловит: STATUS_ACCESS_VIOLATION и т.п. при доступе к user VA/некорректным paged страницам (если ядро вернуло исключение), ProbeFor*, ExRaise*, STATUS_IN_PAGE_ERROR при чтении отображённых данных.
НЕ ловит (документировано): неверный kernel VA в nonpaged (0x50); нет гарантии для доступа на IRQL >= DISPATCH (страницы не подкачиваются — 0xA/0xD1).
НЕ ловит (вывод из 0x124, прямой цитаты "SEH не ловит SError" в документации не нашёл): Arm Synchronous External Abort и SError от обращения к MMIO/блоку без питания — такой доступ может закончиться WHEA 0x124 (P1=0x11/0x12), т.е. крахом. Не опирайся на __try для чтения регистров IP-блока, у которого может быть выключен clock/power domain.

## Делай
- __try вокруг чтения чужих структур; в __except фильтр EXCEPTION_EXECUTE_HANDLER (или GetExceptionCode()), вернуть статус.
- __finally для освобождения (учти: не срабатывает при PsTerminateSystemThread/выходе потока? — не проверено).
- Внутри __try только простой код; без возврата из середины (return/goto из __try допустимы, но понизят читаемость); не вызывай ExRaiseStatus без обработчика.
- Копируй данные в локальный буфер внутри __try, парси снаружи.
- Все чтения MMIO условно по питанию (см. 06, 07).

## Не делай
- Не используй try/except как замену валидации указателей kernel-режима.
- Не глотай исключение молча в цикле (иначе бесконечный цикл ошибок и диск журнала); считай ошибки и выходи.
- Не бросай исключения на IRQL >= DISPATCH, не имея обработчика в том же кадре.

## ARM64 особенности
- Документация MS по SEH на ARM64 в этом поиске не найдена (раздел обработки исключений ARM64 существует в docs по ABI, не читалось). Известно из 0x50: коды параметров на Arm: P2 = 0 read / 1 write / 8 execute (на x64: 0/2/10).
- На ARM64 неверное выравнивание (STATUS_DATATYPE_MISALIGNMENT 0x80000002) возможно для Device memory (MMIO) — требования выравнивания для device memory, обращайся naturally aligned 32/64-битно. (Это общее знание об ARM, в Learn не проверено.)

## Образец
```c
NTSTATUS SafeCopy(PVOID dst, const VOID *src, SIZE_T n) {
  NTSTATUS st = STATUS_SUCCESS;
  __try { RtlCopyMemory(dst, src, n); }
  __except (EXCEPTION_EXECUTE_HANDLER) { st = GetExceptionCode(); }
  return st;
}
```

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/handling-exceptions
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x50--page-fault-in-nonpaged-area
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x1e--kmode-exception-not-handled
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x7e--system-thread-exception-not-handled
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x124---whea-uncorrectable-error
