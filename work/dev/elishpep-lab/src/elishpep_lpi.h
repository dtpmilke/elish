/*
 * elishpep_lpi.h — лабораторный слой PPM/LPI для SM8250 (Xiaomi elish).
 *
 * Модуль НЕ трогает MMIO и не реализует RPMh/PDC/ICB. Он только:
 *   - принимает PEP-нотификации 0x22..0x28 (ACPI LPI interface);
 *   - валидирует и сохраняет переданные PoFx списки состояний;
 *   - считает вызовы/статусы/время в глобалах, удобных для kd;
 *   - отдаёт снимок через IOCTL и (опционально) в реестр.
 *
 * Границы: это библиотека обработчиков + экспериментальная регистрация
 * второго PEP. Штатный PEP платформы (qcpep) она не заменяет и не должна
 * устанавливаться как единственный PEP без реализации DPM/ACPI.
 */
#pragma once

#define PEP_KERNEL_INFORMATION_VERSION 3

#include <ntddk.h>
#include <pep_x.h>

#define ELISH_PEP_LPI_MAX_PROCESSOR_STATES   16
#define ELISH_PEP_LPI_MAX_COORDINATED_STATES  8
#define ELISH_PEP_LPI_MAX_DEPENDENCIES       16
#define ELISH_PEP_LPI_MAX_OPTIONS             8
#define ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES  8
#define ELISH_PEP_LPI_NOTIFY_FIRST          0x22
#define ELISH_PEP_LPI_NOTIFY_LAST           0x28
#define ELISH_PEP_LPI_NOTIFY_COUNT          (ELISH_PEP_LPI_NOTIFY_LAST - ELISH_PEP_LPI_NOTIFY_FIRST + 1)

#define ELISH_PEP_LPI_SIGNATURE             0x4349504Cul /* 'LPIC' */

typedef struct _ELISH_PEP_LPI_PROCESSOR_SNAPSHOT {
    ULONG   Index;
    ULONG   MinResidency;
    ULONG   WakeupLatency;
    ULONG   Flags;
    ULONG   ArchContextFlags;
    ULONG   ResidencyCounterFrequency;
    BOOLEAN HasEntryMethod;
    BOOLEAN Enabled;
    UCHAR   EntryAddressSpace;
    UCHAR   EntryBitWidth;
    UCHAR   EntryBitOffset;
    UCHAR   EntryAccessSize;
    ULONG64 EntryAddress;
    ULONG64 StateName;          /* только значение указателя, не разыменовываем */
} ELISH_PEP_LPI_PROCESSOR_SNAPSHOT, *PELISH_PEP_LPI_PROCESSOR_SNAPSHOT;

typedef struct _ELISH_PEP_LPI_DEPENDENCY_SNAPSHOT {
    ULONG   Index;
    ULONG   OptionCount;
    ULONG   FirstOption;
    BOOLEAN HasOptions;
    ULONG64 KernelContext;
    ULONG64 Options;
} ELISH_PEP_LPI_DEPENDENCY_SNAPSHOT, *PELISH_PEP_LPI_DEPENDENCY_SNAPSHOT;

typedef struct _ELISH_PEP_LPI_COORDINATED_SNAPSHOT {
    ULONG   Index;
    ULONG   MinResidency;
    ULONG   WakeupLatency;
    ULONG   Flags;
    ULONG   ArchContextFlags;
    ULONG   ResidencyCounterFrequency;
    BOOLEAN IntegerEntryMethod;
    ULONG64 EntryInteger;
    ULONG   DependencyCount;
    ULONG   DependenciesCopied;
    ULONG64 StateName;
    ELISH_PEP_LPI_DEPENDENCY_SNAPSHOT Dependencies[ELISH_PEP_LPI_MAX_DEPENDENCIES];
} ELISH_PEP_LPI_COORDINATED_SNAPSHOT, *PELISH_PEP_LPI_COORDINATED_SNAPSHOT;

typedef struct _ELISH_PEP_LPI_COUNTERS {
    ULONG   Signature;
    ULONG   Version;
    ULONG   Size;

    volatile LONG64 Calls[ELISH_PEP_LPI_NOTIFY_COUNT];
    volatile LONG64 Handled[ELISH_PEP_LPI_NOTIFY_COUNT];
    volatile LONG64 Failed[ELISH_PEP_LPI_NOTIFY_COUNT];
    volatile LONG64 LastQpc[ELISH_PEP_LPI_NOTIFY_COUNT];

    volatile LONG LastNotification;
    volatile LONG LastStatus;
    volatile LONG LastRejectReason;

    volatile LONG RegisterAttempts;
    volatile LONG RegisterStatus;
    volatile LONG Registered;
    volatile LONG DeviceNotifications;
    volatile LONG AcpiNotifications;
    volatile LONG OtherPpmNotifications;

    volatile LONG ValidationErrors;
    volatile LONG ProcessorStateCount;
    volatile LONG CoordinatedStateCount;

    volatile LONG PreExecuteCount;
    volatile LONG PreExecuteFailures;
    volatile LONG CompleteCount;
    volatile LONG EnterSystemStateCount;
    volatile LONG ResumeCount;

    volatile LONG LastPreExecuteCount;
    volatile ULONG LastPreExecuteStates[ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES];
    volatile LONG64 LastPreExecuteQpc;
    volatile LONG LastCompleteCount;
    volatile ULONG LastCompleteStates[ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES];
    volatile LONG64 LastCompleteQpc;
    volatile LONG LastTargetState;
} ELISH_PEP_LPI_COUNTERS, *PELISH_PEP_LPI_COUNTERS;

typedef struct _ELISH_PEP_LPI_STATE {
    KSPIN_LOCK Lock;
    ULONG   ProcessorStateCount;
    ELISH_PEP_LPI_PROCESSOR_SNAPSHOT ProcessorStates[ELISH_PEP_LPI_MAX_PROCESSOR_STATES];
    ULONG   CoordinatedStateCount;
    ELISH_PEP_LPI_COORDINATED_SNAPSHOT CoordinatedStates[ELISH_PEP_LPI_MAX_COORDINATED_STATES];
    LONG    LastPreExecuteCount;
    ULONG   LastPreExecuteStates[ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES];
    LONG    LastCompleteCount;
    ULONG   LastCompleteStates[ELISH_PEP_LPI_MAX_PRE_EXECUTE_STATES];
    LONG    LastTargetState;
} ELISH_PEP_LPI_STATE, *PELISH_PEP_LPI_STATE;

typedef struct _ELISH_PEP_LPI_CONFIG {
    ULONG RegisterAsPep;        /* 0 = только библиотека/счётчики, 1 = пробовать PoFxRegisterPlugin */
    ULONG OverrideLpiStates;    /* 0x22: FALSE — использовать _LPI из ACPI (как qcpep) */
    ULONG PreExecuteStatus;     /* 0x25: статус, который вернуть (0 = STATUS_SUCCESS) */
    ULONG RegistrySnapshot;     /* писать снимок счётчиков в реестр после 0x23/0x24 */
    ULONG VerboseDebug;         /* DbgPrint в PASSIVE-обработчиках */
} ELISH_PEP_LPI_CONFIG, *PELISH_PEP_LPI_CONFIG;

typedef VOID (*ELISH_PEP_LPI_LOG_CALLBACK)(VOID);

extern ELISH_PEP_LPI_COUNTERS g_ElishPepLpiCounters;
extern ELISH_PEP_LPI_STATE    g_ElishPepLpiState;
extern ELISH_PEP_LPI_CONFIG   g_ElishPepLpiConfig;
extern POHANDLE               g_ElishPepLpiPlugin;

VOID
ElishPepLpiInitialize(VOID);

VOID
ElishPepLpiSetLogCallback(_In_opt_ ELISH_PEP_LPI_LOG_CALLBACK Callback);

NTSTATUS
ElishPepLpiRegister(VOID);

BOOLEAN
ElishPepLpiNotify(
    _In_ ULONG Notification,
    _Inout_opt_ PVOID Data
    );

VOID
ElishPepLpiCopyCounters(_Out_ PELISH_PEP_LPI_COUNTERS Out);

VOID
ElishPepLpiCopyState(_Out_ PELISH_PEP_LPI_STATE Out);

VOID
ElishPepLpiResetCounters(VOID);
