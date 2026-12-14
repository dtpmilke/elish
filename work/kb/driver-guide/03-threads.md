# 03. Системные потоки

## Факты
- PsCreateSystemThread: IRQL PASSIVE_LEVEL. ThreadHandle нужно закрыть ZwClose, когда не нужен. Для создающего вне контекста system process задай OBJ_KERNEL_HANDLE; ProcessHandle = NULL, ClientId = NULL для драйверного потока.
- Поток работает на PASSIVE_LEVEL внутри critical region с отключёнными normal kernel APC. Без TEB/user-mode.
- Поток с ProcessHandle NULL живёт, пока не завершится сам вызовом PsTerminateSystemThread или не выключится система.
- PsTerminateSystemThread: вызывается потоком для самого себя; драйвер обязан обеспечить завершение каждого своего потока и не должен завершать чужие. Не возвращается при успехе.
- KeWaitForSingleObject принимает объект потока (dispatcher object): ожидание завершения потока.
- Verifier/0xCE: драйвер выгружен без отмены lookaside lists, DPC, worker threads и т.п.

## Делай (образцовый порядок остановки)
1. Start: KeClearEvent(StopEvent); PsCreateSystemThread -> handle; ObReferenceObjectByHandle(handle, THREAD_ALL_ACCESS, *PsThreadType, KernelMode, &pThread, NULL); ZwClose(handle).
2. Поток: цикл ожидает KeWaitForSingleObject(&StopEvent, ..., &timeout) ИЛИ KeWaitForMultipleObjects; проверяет флаг остановки после каждого wait/IO; в конце PsTerminateSystemThread(STATUS_SUCCESS).
3. Stop/Remove/Unload: KeSetEvent(&StopEvent); KeWaitForSingleObject(pThread, Executive, KernelMode, FALSE, NULL); ObDereferenceObject(pThread); pThread = NULL.
4. События/структуры, к которым обращается поток, живут в nonpaged памяти и освобождаются ТОЛЬКО после завершения ожидания по pThread.
5. Ожидания внутри потока — ограниченные (таймаут), чтобы остановка не зависла; блокирующий I/O (Zw*) может не прерываться — учитывай в остановке (не стартуй длительный Zw* перед остановкой, проверяй флаг).

## Не делай
- Не выгружай драйвер (возврат из Unload/Remove), пока поток исполняет код драйвера: после unload образ освобождён — 0x50/0x7E/0xD1/0xCE.
- Не вызывай PsTerminateSystemThread из чужого/произвольного потока.
- Не завершай поток через PsTerminateSystemThread, держа ресурс/lock/mutex и не освободив его.
- Не полагайся, что поток "просто доживёт" — нужно синхронное ожидание.
- Не вызывай KeWait для себя из своего же потока (самоблокировка при остановке из потока).
- Необработанное SEH-исключение в системном потоке = 0x7E SYSTEM_THREAD_EXCEPTION_NOT_HANDLED (P1 код, P2 адрес, P3 exception record, P4 context record).

## Образец
```c
VOID Worker(PVOID c) {
  PCTX x = c; LARGE_INTEGER t; t.QuadPart = -10000LL*500;
  while (KeWaitForSingleObject(&x->Stop, Executive, KernelMode, FALSE, &t) == STATUS_TIMEOUT) {
     DoPoll(x);     // короткая работа, под __try при чтении чужой памяти
  }
  PsTerminateSystemThread(STATUS_SUCCESS);
}
VOID StopWorker(PCTX x) {
  if (!x->Thread) return;
  KeSetEvent(&x->Stop, IO_NO_INCREMENT, FALSE);
  KeWaitForSingleObject(x->Thread, Executive, KernelMode, FALSE, NULL);
  ObDereferenceObject(x->Thread); x->Thread = NULL;
}
```

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-pscreatesystemthread
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-psterminatesystemthread
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-kewaitforsingleobject
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xce--driver-unloaded-without-cancelling-pending-operations
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x7e--system-thread-exception-not-handled

Не найдено: отдельной страницы с каноническим порядком "Set event + wait on thread + ObDereference" не нашёл; порядок выведен из описаний KeWaitForSingleObject (thread — допустимый dispatcher object), PsCreateSystemThread (закрыть handle) и 0xCE.
