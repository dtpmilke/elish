# 07. Память

## ExAllocatePool2 (Win10 2004+)
- Сигнатура: ExAllocatePool2(POOL_FLAGS Flags, SIZE_T NumberOfBytes, ULONG Tag). Память обнуляется, если не задан POOL_FLAG_UNINITIALIZED. Не NULL по умолчанию — NULL при нехватке памяти; с POOL_FLAG_RAISE_ON_FAILURE бросает исключение.
- Tag ненулевой, 1–4 символа 0x20..0x7E, лучше уникальный на путь кода; в дампе отображается задом наперёд ('Fred' -> 'derF').
- IRQL <= DISPATCH_LEVEL. На DISPATCH_LEVEL — только POOL_FLAG_NON_PAGED или NON_PAGED_EXECUTABLE. POOL_FLAG_PAGED — IRQL <= APC_LEVEL, и если память трогается на DISPATCH — всё равно NonPaged.
- Размер >= PAGE_SIZE — выравнивание на страницу; < PAGE_SIZE — внутри страницы, 16-байт выравнивание на 64-bit. За NumberOfBytes писать/читать нельзя (повреждение пула).
- Освобождение: ExFreePool или ExFreePoolWithTag. Verifier 0x12/0x11 — free на слишком высоком IRQL; 0x13/0x14 — double free; 0x15 — free пула с активным таймером; 0x51–0x59 — запись за границу при free.
- Не отключай zeroing для данных, уходящих в user-mode/сеть.
- Для ранее собранных драйверов под Win10<2004 есть ExAllocatePoolZero и т.п.

## Paged vs NonPaged
- Всё, что используется на DISPATCH+/под spin lock/в DPC/ISR/в power-callback при выключенной подсистеме, — NonPaged. Dispatcher objects (KEVENT/KTIMER/KMUTEX/KSPIN_LOCK) — NonPaged.
- Paged pool/pageable код доступны только на <= APC_LEVEL.

## MmIsAddressValid (ntddk.h)
- Предупреждение MS: "We do not recommend using this function."
- TRUE = при чтении/записи по VA не будет page fault ПРЯМО СЕЙЧАС. Адрес должен быть nonpaged и не может быть выгружен/удалён на время вызова и после — иначе результат ненадёжен и возможен краш. Даже при TRUE доступ может дать page fault, если память не заблокирована или не valid nonpaged pool.
- IRQL <= DISPATCH_LEVEL. Не проверяет права на чтение/запись (отличается от ProbeFor*).
- Вывод для нас: это не защита чужой памяти. TOCTOU: страницу могут выгрузить/освободить между проверкой и чтением; выгрузка чужого драйвера уничтожит образ.

## MmMapIoSpaceEx
- Отображает физический диапазон в nonpaged system space. IRQL <= DISPATCH_LEVEL. Windows 10+.
- NumberOfBytes > 0. Protect: ровно один из PAGE_READONLY / PAGE_READWRITE / PAGE_EXECUTE* и опционально один из PAGE_NOCACHE или PAGE_WRITECOMBINE.
- Возвращает базовый VA или NULL.
- Драйвер должен вызывать при Start, если получил CmResourceTypeMemory в translated resources.
- Освобождение: MmUnmapIoSpace(VA, NumberOfBytes) (с теми же размером/адресом) на всех путях Stop/Remove/ошибки. Verifier 0x73: MmMapIoSpace на IRQL > DISPATCH.
- Для регистров устройства используй PAGE_NOCACHE (device memory), для RAM другого драйвера — это НЕ устройство; нет цитаты из документации о выборе кэширования для чтения чужого RAM (см. "не найдено").

## Безопасное чтение чужой памяти (практика, документировано частично)
- SEH защищает от исключений при доступе к user-VA / неверным страницам, которые ядро диспетчеризует как исключение. НЕ защищает от 0x50 PAGE_FAULT_IN_NONPAGED_AREA по неверному kernel VA (прямая цитата: "cannot be protected by try-except... only by a probe or similar programming techniques").
- Поэтому: валидируй указатель (диапазон образа драйвера из PsLoadedModuleList под lock/ZwQuerySystemInformation, а не догадки), храни ссылку на объект драйвера (ObReferenceObject), копируй данные в локальный буфер за один раз, затем разбирай копию.
- Не найдено: официальной страницы про MmCopyMemory в этом поиске (функция существует, но я её страницу не читал).

## Источники
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-exallocatepool2
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/nf-ntddk-mmisaddressvalid
- https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-mmmapiospaceex
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0x50--page-fault-in-nonpaged-area
- https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/bug-check-0xc4--driver-verifier-detected-violation
