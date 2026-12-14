# 05. Реестр и файловый ввод-вывод в ядре

## Факты (ZwCreateFile / ZwWriteFile)
- IRQL = PASSIVE_LEVEL и special kernel APC включены (не внутри critical region/guarded region/под FastMutex-захватом, блокирующим APC).
- Оба вызова (ZwCreateFile, ZwWriteFile) помечены DDI-правилом PowerIrpDDis: нельзя вызывать их из power-IRP обработчиков (DDI compliance Verifier). Verifier 0xC9 код 0x24A — файловая функция вызвана не на PASSIVE_LEVEL.
- Не в контексте system thread: ставь OBJ_KERNEL_HANDLE в InitializeObjectAttributes. Handle действует только в контексте процесса-создателя. Файл/event handle создавай в контексте system process; ZwWriteFile тоже вызывай в system process, если уведомление через event/APC. APC в чужом контексте может задержаться бесконечно.
- Путь к файлу: \DosDevices\C:\... или \??\C:\...
- CreateOptions: FILE_SYNCHRONOUS_IO_NONALERT (+ SYNCHRONIZE в DesiredAccess) — синхронные операции, I/O manager ведёт позицию. FILE_WRITE_THROUGH — данные реально передаются в файл до завершения записи (не сбрасывает метаданные в смысле гарантий питания — в документации сказано только это). FILE_NO_INTERMEDIATE_BUFFERING: Length и ByteOffset кратны размеру сектора, выровненный буфер.
- FILE_APPEND_DATA без FILE_WRITE_DATA: пишет только в конец, ByteOffset игнорируется. ByteOffset NULL или FILE_USE_FILE_POINTER_POSITION при synchronous I/O — текущая позиция; FILE_WRITE_TO_END_OF_FILE — в конец.
- Handle закрыть ZwClose. ShareAccess=0 даёт эксклюзивный доступ.
- Ключевые ошибки: STATUS_FILE_LOCK_CONFLICT при полном NTFS log.

## Делай
- Делай всю запись журнала в ОДНОМ рабочем потоке; сообщения копируй в nonpaged кольцевой буфер из любых контекстов (даже DISPATCH), а поток сбрасывает буфер в файл.
- Открывай файл на каждую порцию (или держи handle) — но при любой ошибке (STATUS_*) закрывай handle и перекрывай позднее; не бросай поток.
- Проверяй готовность: путь \SystemRoot / том может быть недоступен очень рано; ретраи с ограниченным числом/таймаутом; не циклься бесконечно в Start.
- Журнал после sleep: подожди отработки power-перехода (флаг "resumed", задержка в потоке, не в callback), пиши с обработкой STATUS_DEVICE_NOT_READY/IO ошибок и повтором.
- Для реестра используй ZwOpenKey/ZwQueryValueKey/ZwClose (PASSIVE_LEVEL), OBJ_KERNEL_HANDLE; проверяй тип и длину значения (KEY_VALUE_PARTIAL_INFORMATION); не доверяй размеру.

## Не делай
- Не пиши в файл из power callback/ DISPATCH_LEVEL/ DPC / из обработчика power IRP.
- Не ожидай готовности storage в обработчике Start.
- Не вызывай Zw* под spin lock или при поднятом IRQL.
- Не считай, что SOFTWARE/SYSTEM-кусты и файловая система доступны на раннем boot (см. ниже).
- Не рассчитывай на FILE_WRITE_THROUGH как на гарантию сохранности при внезапной потере питания/BSOD (в документации такой гарантии нет); для журнала при отладке пиши + ZwFlushBuffersFile (см. "не найдено").

## Риски зависаний
- ZwWriteFile на том, лежащий на storage в low-power (UFS после выхода из сна): запрос уходит в I/O стек и ждёт power-up; поток блокируется синхронно. Если этот поток держит PnP/power lock — зависание. Поэтому I/O только из собственного потока, без lock'ов, с флагом остановки.
- Синхронная запись из потока, которого ждёт Remove: Remove ждёт поток -> поток ждёт I/O -> deadlock. Используй флаг остановки и не стартуй новую запись после него.

## Не найдено в документации
- Явного описания готовности кустов SYSTEM/SOFTWARE на раннем boot и поведения Zw* на storage при resume (Modern Standby). Выводы выше о рисках — инженерные, не цитаты.
- Страница ZwFlushBuffersFile вернула 404 (ntifs/nf-ntifs-ntflushbuffersfile); URL для поиска: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-ntflushbuffersfile (содержимое не верифицировано).

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-zwcreatefile
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-ntwritefile
- https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/using-files-in-a-driver
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc9--driver-verifier-iomanager-violation
