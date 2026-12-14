/*
 * elishsleepst — аппаратные счётчики сна SM8250 (AOSS / RPMh stats)
 * для Windows ARM64, Xiaomi Pad 5 Pro (elish). ТОЛЬКО ЧТЕНИЕ.
 *
 * Что читаем (адреса — из live.dts, формат — из Linux rpm_stats.c /
 * rpmh_master_stat.c, см. REPORT.md):
 *
 *   0x0C3F0000   страница управления: +0x04 — offset блока RPM stats,
 *                +0x1C — offset блока DDR stats (только пишем в реестр,
 *                сам DDR-блок не разбираем);
 *   0x0C300000 + offset  3 записи RPM stats по 32 байта:
 *                { u32 stat_type; u32 count; u64 last_entered;
 *                  u64 last_exited; u64 accumulated; }
 *                AOP пишет имена aosd / cxsd / ddr;
 *   0x0B221200  RPMh master stats APSS, блок 0x60, юнит i по +0x14*i:
 *                +0 valid, +4 data_lo, +8 data_hi. Юнит 2 = POWER_DOWN_END
 *                (last_entered), юнит 3 = POWER_UP_START (last_exited).
 *
 * 0xB490000 не трогаем: по журналу чтение даёт WHEA 0x124
 * (work\map\map-sleep.report.md:151).
 *
 * Ни одной записи в MMIO. Регистры только читаются через
 * MmMapIoSpaceEx(PAGE_READONLY | PAGE_NOCACHE). Раз в 30 с (coalescable
 * timer, допуск 5 с) и один раз при старте снимок пишется в
 * HKLM\SYSTEM\CurrentControlSet\Services\elishsleepst. Без ZwFlushKey
 * для счётчиков: свежесть показывает Sleep_T (FILETIME).
 *
 * Guard — как в elishtsens: Guard=1 до первого чтения MMIO, снимается
 * после 3 удачных опросов; если при старте Guard уже 1, драйвер не
 * стартует (Code 10, 0xC0000182). Сброс: Guard=0 в ключе службы.
 */
#include <ntddk.h>

#define TAG_POOL          0x6C737473ul  /* 'stsl' */

#define POLL_SEC          30
#define POLL_TOLERANCE_MS 5000

#define MAP_PAGE          0x1000
#define CTL_PA            0xC3F0000ull   /* live.dts:31448-31453 */
#define RPM_WINDOW_PA     0xC300000ull   /* live.dts:31450 (res->start) */
#define RPM_OFF_REG       0x04           /* 0xC3F0004 */
#define DDR_OFF_REG       0x1C           /* 0xC3F001C, только для отчёта */
#define RPM_OFF_MAX       0x100000ul     /* эвристика: блок в пределах 1 МБ */
#define RPM_REC_N         3
#define RPM_REC_SZ        32
#define RPM_BLOCK_SZ      (RPM_REC_N * RPM_REC_SZ)

#define MASTER_PA         0xB221200ull   /* live.dts:31461-31464 */
#define MASTER_BLOCK_SZ   0x60
#define MASTER_UNIT_DIST  0x14           /* rpmh_master_stat.c:25 */
#define MASTER_PD_END     2              /* POWER_DOWN_END */
#define MASTER_PU_START   3              /* POWER_UP_START */
#define MASTER_VALID_BIT  0x1            /* BIT(0) */

#define TICKS_PER_SEC     19200000ull    /* rpm_stats.c:22 */
#define TICKS_PER_MS      (TICKS_PER_SEC / 1000ull)

/* Коды Sleep_Err / Sleep_apss_Err (наши, не NTSTATUS). */
#define ERR_NONE          0x00000000ul
#define ERR_CTL_MAP       0xE0000001ul   /* не удалось замапить 0xC3F0000 */
#define ERR_OFF_BAD       0xE0000002ul   /* offset >1 МБ / не выровнен */
#define ERR_RPM_MAP       0xE0000003ul   /* не удалось замапить 0xC300000+off */
#define ERR_REC_BAD       0xE0000004ul   /* запись нестабильна/имя/мусор */
#define ERR_MASTER_MAP    0xE0000005ul   /* не удалось замапить 0xB221200 */

typedef struct {
    PUCHAR  Va;      /* начало замапленной страницы */
    ULONG64 Pa;      /* запрошенный физический адрес (не выровненный) */
    ULONG   Off;     /* смещение запрошенного адреса внутри страницы */
    ULONG   Size;    /* сколько замаплено (страницы) */
} IOMAP, *PIOMAP;

typedef struct {
    ULONG   Type;    /* stat_type, 4 ASCII-символа */
    ULONG   Count;
    ULONG64 Entered; /* тики 19.2 МГц */
    ULONG64 Exited;
    ULONG64 Accum;
    WCHAR   Name[8]; /* aosd / cxsd / ddr / recN */
} SLEEPREC, *PSLEEPREC;

typedef struct {
    PDEVICE_OBJECT Self, Lower, Pdo;
    IOMAP          Ctl, Rpm, Master;
    HANDLE         RegKey;
    KTIMER         Timer;
    KDPC           Dpc;
    PIO_WORKITEM   Work;
    volatile LONG  WorkBusy;
    ULONG          GoodPolls;
    BOOLEAN        Started, OneShot, GuardOn;
} EXT, *PEXT;

DRIVER_INITIALIZE DriverEntry;
static UNICODE_STRING gReg;

/* ---------------- MMIO ---------------- */

static ULONG Rd32(PUCHAR P)
{
    return *(volatile ULONG *)P;
}

static ULONG Mr32(PIOMAP M, ULONG Off)
{
    return Rd32(M->Va + M->Off + Off);
}

/* 64-битное поле читаем двумя 32-битными доступами; ReadRecStable
   перечитывает запись и отбрасывает порванный снимок. */
static ULONG64 Mr64(PIOMAP M, ULONG Off)
{
    ULONG Lo = Mr32(M, Off);
    ULONG Hi = Mr32(M, Off + 4);
    return ((ULONG64)Hi << 32) | Lo;
}

static NTSTATUS MapIo(PIOMAP M, ULONG64 Pa, ULONG Len)
{
    PHYSICAL_ADDRESS P;
    ULONG64 Page;
    ULONG Delta, Total;

    if (Len == 0 || Len > MAP_PAGE) return STATUS_INVALID_PARAMETER;
    Page = Pa & ~(ULONG64)0xFFF;
    Delta = (ULONG)(Pa - Page);
    if (Delta >= MAP_PAGE) return STATUS_INVALID_PARAMETER;
    Total = (Delta + Len + (MAP_PAGE - 1)) & ~(ULONG)(MAP_PAGE - 1);

    P.QuadPart = (LONGLONG)Page;
    M->Va = (PUCHAR)MmMapIoSpaceEx(P, Total, PAGE_READONLY | PAGE_NOCACHE);
    if (!M->Va) return STATUS_INSUFFICIENT_RESOURCES;
    M->Pa = Pa;
    M->Off = Delta;
    M->Size = Total;
    return STATUS_SUCCESS;
}

static VOID UnmapIo(PIOMAP M)
{
    if (M->Va) {
        MmUnmapIoSpace(M->Va, M->Size);
        M->Va = NULL;
    }
    M->Pa = 0;
    M->Off = 0;
    M->Size = 0;
}

/* ---------------- реестр ---------------- */

static ULONG NameOf(WCHAR *Dst, ULONG Cap, const WCHAR *Rec, const WCHAR *Suffix)
{
    ULONG n = 0;
    const WCHAR *p;

    for (p = L"Sleep_"; *p && n + 1 < Cap; p++) Dst[n++] = *p;
    for (p = Rec; *p && n + 1 < Cap; p++) Dst[n++] = *p;
    for (p = Suffix; *p && n + 1 < Cap; p++) Dst[n++] = *p;
    Dst[n] = 0;
    return n;
}

static VOID WD(HANDLE H, const WCHAR *Name, ULONG V)
{
    UNICODE_STRING N;
    if (!H) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_DWORD, &V, (ULONG)sizeof(V));
}

static VOID WQ(HANDLE H, const WCHAR *Name, ULONG64 V)
{
    UNICODE_STRING N;
    if (!H) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_QWORD, &V, (ULONG)sizeof(V));
}

static ULONG RegGetDword(HANDLE H, const WCHAR *Name)
{
    UNICODE_STRING N;
    ULONG Buf[16];
    ULONG Len = 0;
    PKEY_VALUE_PARTIAL_INFORMATION I;

    if (!H) return 0;
    RtlInitUnicodeString(&N, Name);
    if (!NT_SUCCESS(ZwQueryValueKey(H, &N, KeyValuePartialInformation,
                                    Buf, (ULONG)sizeof(Buf), &Len))) return 0;
    I = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;
    if (I->Type != REG_DWORD || I->DataLength < (ULONG)sizeof(ULONG)) return 0;
    return *(ULONG *)I->Data;
}

/* Guard — единственное место с ZwFlushKey: он должен пережить bugcheck.
   Счётчики сна пишутся без flush (требование ТЗ). */
static VOID GuardSet(PEXT E, ULONG V)
{
    if (!E->RegKey) return;
    WD(E->RegKey, L"Guard", V);
    ZwFlushKey(E->RegKey);
}

static NTSTATUS OpenReg(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;
    if (!gReg.Buffer) return STATUS_INVALID_PARAMETER;
    InitializeObjectAttributes(&Oa, &gReg,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    return ZwOpenKey(&E->RegKey, KEY_SET_VALUE | KEY_QUERY_VALUE, &Oa);
}

static VOID CloseReg(PEXT E)
{
    if (E->RegKey) {
        ZwClose(E->RegKey);
        E->RegKey = NULL;
    }
}

/* ---------------- разбор записи ---------------- */

static BOOLEAN DecodeName(ULONG Type, WCHAR *Out, ULONG Cap)
{
    UCHAR b[4];
    ULONG n = 0, i;

    b[0] = (UCHAR)Type;
    b[1] = (UCHAR)(Type >> 8);
    b[2] = (UCHAR)(Type >> 16);
    b[3] = (UCHAR)(Type >> 24);

    while (n < 4 && b[n] != 0) n++;
    while (n > 0 && b[n - 1] == ' ') n--;
    if (n == 0 || n + 1 > Cap) return FALSE;

    for (i = 0; i < n; i++) {
        UCHAR c = b[i];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '-' || c == '_'))
            return FALSE;
    }
    for (i = 0; i < n; i++) Out[i] = (WCHAR)b[i];
    Out[n] = 0;
    return TRUE;
}

static BOOLEAN EqName(const WCHAR *A, const WCHAR *B)
{
    while (*A && *B) {
        if (*A != *B) return FALSE;
        A++;
        B++;
    }
    return *A == *B;
}

static BOOLEAN Plausible(const SLEEPREC *R)
{
    if (R->Type == 0 || R->Type == 0xFFFFFFFFu) return FALSE;
    if (R->Count == 0xFFFFFFFFu) return FALSE;
    if (R->Entered == ~(ULONG64)0 ||
        R->Exited  == ~(ULONG64)0 ||
        R->Accum   == ~(ULONG64)0) return FALSE;
    return TRUE;
}

static VOID ReadRec(PIOMAP M, ULONG Idx, PSLEEPREC R)
{
    ULONG B = Idx * RPM_REC_SZ;
    R->Type    = Mr32(M, B + 0);
    R->Count   = Mr32(M, B + 4);
    R->Entered = Mr64(M, B + 8);
    R->Exited  = Mr64(M, B + 16);
    R->Accum   = Mr64(M, B + 24);
    RtlZeroMemory(R->Name, sizeof(R->Name));
}

static BOOLEAN SameRec(const SLEEPREC *A, const SLEEPREC *B)
{
    return A->Type == B->Type && A->Count == B->Count &&
           A->Entered == B->Entered && A->Exited == B->Exited &&
           A->Accum == B->Accum;
}

static BOOLEAN ReadRecStable(PIOMAP M, ULONG Idx, PSLEEPREC Out)
{
    SLEEPREC A, B;
    ULONG i;
    for (i = 0; i < 3; i++) {
        ReadRec(M, Idx, &A);
        ReadRec(M, Idx, &B);
        if (SameRec(&A, &B)) {
            *Out = A;
            return TRUE;
        }
    }
    *Out = B;
    return FALSE;
}

/* 0 — допустимый offset: Linux rpm_stats.c не отвергает его (база тогда
   0xC300000); ddr_stats.c, наоборот, считает 0 = ENODEV, но DDR мы не читаем.
   Мусор отсекается проверкой имён записей (ERR_REC_BAD). */
static BOOLEAN OffsetOk(ULONG Off)
{
    return Off <= RPM_OFF_MAX && (Off & 3) == 0;
}

static NTSTATUS EnsureRpm(PEXT E, ULONG Off)
{
    ULONG64 Pa = RPM_WINDOW_PA + Off;
    if (E->Rpm.Va && E->Rpm.Pa == Pa) return STATUS_SUCCESS;
    UnmapIo(&E->Rpm);
    return MapIo(&E->Rpm, Pa, RPM_BLOCK_SZ);
}

static NTSTATUS EnsureMaster(PEXT E)
{
    if (E->Master.Va) return STATUS_SUCCESS;
    return MapIo(&E->Master, MASTER_PA, MASTER_BLOCK_SZ);
}

/* ---------------- запись снимка ---------------- */

static VOID WriteMeta(PEXT E, ULONG Err, BOOLEAN Valid)
{
    LARGE_INTEGER T;
    if (!E->RegKey) return;
    KeQuerySystemTime(&T);
    WQ(E->RegKey, L"Sleep_T", (ULONG64)T.QuadPart);
    WD(E->RegKey, L"Sleep_Err", Err);
    WD(E->RegKey, L"Sleep_Valid", Valid ? 1 : 0);
}

static VOID WriteRec(PEXT E, PSLEEPREC R)
{
    WCHAR N[48];

    NameOf(N, 48, R->Name, L"_Count");
    WD(E->RegKey, N, R->Count);

    NameOf(N, 48, R->Name, L"_AccMs");
    WQ(E->RegKey, N, R->Accum / TICKS_PER_MS);

    NameOf(N, 48, R->Name, L"_LastMs");
    WQ(E->RegKey, N, (R->Exited >= R->Entered) ?
        (R->Exited - R->Entered) / TICKS_PER_MS : 0);

    NameOf(N, 48, R->Name, L"_Entered");
    WQ(E->RegKey, N, R->Entered);

    NameOf(N, 48, R->Name, L"_Exited");
    WQ(E->RegKey, N, R->Exited);

    NameOf(N, 48, R->Name, L"_Type");
    WD(E->RegKey, N, R->Type);
}

/* APSS: в MMIO только последний переход (valid + две метки времени);
   count/accumulated Linux держит в RAM, из Windows их не взять. */
static VOID WriteApss(PEXT E, NTSTATUS St)
{
    ULONG v2, v3;
    ULONG64 e2, e3;

    if (!NT_SUCCESS(St)) {
        WD(E->RegKey, L"Sleep_apss_Valid", 0);
        WD(E->RegKey, L"Sleep_apss_Err", ERR_MASTER_MAP);
        return;
    }

    v2 = Mr32(&E->Master, MASTER_UNIT_DIST * MASTER_PD_END);
    v3 = Mr32(&E->Master, MASTER_UNIT_DIST * MASTER_PU_START);
    if ((v2 & MASTER_VALID_BIT) && (v3 & MASTER_VALID_BIT)) {
        e2 = Mr64(&E->Master, MASTER_UNIT_DIST * MASTER_PD_END + 4);
        e3 = Mr64(&E->Master, MASTER_UNIT_DIST * MASTER_PU_START + 4);
        WD(E->RegKey, L"Sleep_apss_Valid", 1);
        WD(E->RegKey, L"Sleep_apss_Err", ERR_NONE);
        WQ(E->RegKey, L"Sleep_apss_Entered", e2);
        WQ(E->RegKey, L"Sleep_apss_Exited", e3);
        WQ(E->RegKey, L"Sleep_apss_LastMs", (e3 >= e2) ?
            (e3 - e2) / TICKS_PER_MS : 0);
    } else {
        /* valid=0: APSS не выполнял cx-off sequence (rpmh_master_stat.c:220-226) */
        WD(E->RegKey, L"Sleep_apss_Valid", 0);
        WD(E->RegKey, L"Sleep_apss_Err", ERR_NONE);
        WQ(E->RegKey, L"Sleep_apss_Entered", 0);
        WQ(E->RegKey, L"Sleep_apss_Exited", 0);
        WQ(E->RegKey, L"Sleep_apss_LastMs", 0);
    }
}

/* ---------------- опрос ---------------- */

/* Возвращает TRUE только если все 3 записи RPM stats прочитаны,
   стабильны и их имена правдоподобны — по этому счётчику снимается Guard. */
static BOOLEAN DoPoll(PEXT E)
{
    ULONG Off = 0, DdrOff = 0, Err = ERR_NONE, i, j;
    BOOLEAN RpmOk = FALSE, All;
    SLEEPREC R[3];
    NTSTATUS St;

    if (!E->RegKey) return FALSE;

    if (!E->Ctl.Va) {
        Err = ERR_CTL_MAP;
    } else {
        Off = Mr32(&E->Ctl, RPM_OFF_REG);
        DdrOff = Mr32(&E->Ctl, DDR_OFF_REG);
        WD(E->RegKey, L"Sleep_RpmOff", Off);
        WD(E->RegKey, L"Sleep_DdrOff", DdrOff);

        if (!OffsetOk(Off)) {
            Err = ERR_OFF_BAD;          /* дальше не читаем */
        } else {
            St = EnsureRpm(E, Off);
            if (!NT_SUCCESS(St)) {
                Err = ERR_RPM_MAP;
            } else {
                All = TRUE;
                for (i = 0; i < RPM_REC_N; i++) {
                    if (!ReadRecStable(&E->Rpm, i, &R[i]) ||
                        !DecodeName(R[i].Type, R[i].Name, 8) ||
                        !Plausible(&R[i])) {
                        All = FALSE;
                        break;
                    }
                }
                if (All) {
                    for (i = 0; i < RPM_REC_N; i++)
                        for (j = i + 1; j < RPM_REC_N; j++)
                            if (EqName(R[i].Name, R[j].Name)) All = FALSE;
                }
                if (All) {
                    RpmOk = TRUE;
                    for (i = 0; i < RPM_REC_N; i++) WriteRec(E, &R[i]);
                } else {
                    Err = ERR_REC_BAD;
                }
            }
        }
    }

    /* APSS читаем независимо от RPM: это другой блок. */
    St = EnsureMaster(E);
    WriteApss(E, St);
    WriteMeta(E, Err, RpmOk);
    return RpmOk;
}

static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(Dev);

    if (E->Started) {
        if (DoPoll(E) && E->GoodPolls < 3 && ++E->GoodPolls == 3) {
            GuardSet(E, 0);
            E->GuardOn = FALSE;
        }
    }
    InterlockedExchange(&E->WorkBusy, 0);
}

static VOID PollDpc(PKDPC Dpc, PVOID Ctx, PVOID A1, PVOID A2)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(Dpc);
    UNREFERENCED_PARAMETER(A1);
    UNREFERENCED_PARAMETER(A2);

    /* Сначала захват WorkBusy, потом проверка Started — порядок из D4b. */
    if (InterlockedCompareExchange(&E->WorkBusy, 1, 0) != 0) return;
    if (!E->Started) {
        InterlockedExchange(&E->WorkBusy, 0);
        return;
    }
    IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);
}

/* ---------------- старт/стоп ---------------- */

static NTSTATUS Start(PEXT E)
{
    NTSTATUS St;
    LARGE_INTEGER Due;
    BOOLEAN Ok;

    E->GoodPolls = 0;
    E->OneShot = FALSE;
    E->GuardOn = FALSE;
    E->Started = FALSE;

    St = OpenReg(E);
    if (!NT_SUCCESS(St)) return St;

    if (RegGetDword(E->RegKey, L"Guard") != 0) {
        CloseReg(E);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    GuardSet(E, 1);
    E->GuardOn = TRUE;

    St = MapIo(&E->Ctl, CTL_PA, MAP_PAGE);
    if (!NT_SUCCESS(St)) {
        WriteMeta(E, ERR_CTL_MAP, FALSE);
        GuardSet(E, 0);
        E->GuardOn = FALSE;
        CloseReg(E);
        return St;
    }

    E->OneShot = RegGetDword(E->RegKey, L"OneShot") != 0;
    E->Started = TRUE;
    Ok = DoPoll(E);

    if (E->OneShot) {
        /* «шаг 0»: один снимок, таймер не запускаем; Guard снимаем,
           чтобы даже плохой offset не заблокировал следующую загрузку. */
        GuardSet(E, 0);
        E->GuardOn = FALSE;
        return STATUS_SUCCESS;
    }

    if (Ok && ++E->GoodPolls >= 3) {
        GuardSet(E, 0);
        E->GuardOn = FALSE;
    }

    Due.QuadPart = -(LONGLONG)10000000 * POLL_SEC;
    KeSetCoalescableTimer(&E->Timer, Due, POLL_SEC * 1000,
                          POLL_TOLERANCE_MS, &E->Dpc);
    return STATUS_SUCCESS;
}

static VOID Stop(PEXT E)
{
    LARGE_INTEGER W;

    if (E->Started) {
        E->Started = FALSE;
        KeCancelTimer(&E->Timer);
        KeFlushQueuedDpcs();
        W.QuadPart = -10 * 1000 * 20;
        while (E->WorkBusy) KeDelayExecutionThread(KernelMode, FALSE, &W);
    }

    UnmapIo(&E->Rpm);
    UnmapIo(&E->Master);
    UnmapIo(&E->Ctl);

    if (E->GuardOn) {
        GuardSet(E, 0);       /* чистый Stop — не авария */
        E->GuardOn = FALSE;
    }
    CloseReg(E);
}

/* ---------------- WDM ---------------- */

static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St = IoCreateDevice(Drv, (ULONG)sizeof(EXT), NULL, FILE_DEVICE_UNKNOWN,
                                 FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;

    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev;
    E->Pdo = Pdo;
    KeInitializeTimerEx(&E->Timer, NotificationTimer);
    KeInitializeDpc(&E->Dpc, PollDpc, E);
    E->Work = IoAllocateWorkItem(Dev);
    E->Lower = IoAttachDeviceToDeviceStack(Dev, Pdo);
    if (!E->Lower || !E->Work) {
        if (E->Work) IoFreeWorkItem(E->Work);
        if (E->Lower) IoDetachDevice(E->Lower);
        IoDeleteDevice(Dev);
        return STATUS_NO_SUCH_DEVICE;
    }

    Dev->Flags |= DO_BUFFERED_IO | DO_POWER_PAGABLE;
    Dev->Flags &= ~DO_DEVICE_INITIALIZING;
    return STATUS_SUCCESS;
}

static NTSTATUS Complete(PIRP Irp, NTSTATUS St)
{
    Irp->IoStatus.Status = St;
    IoCompleteRequest(Irp, IO_NO_INCREMENT);
    return St;
}

static NTSTATUS DispPnp(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    PIO_STACK_LOCATION Sp = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS St;

    switch (Sp->MinorFunction) {
    case IRP_MN_START_DEVICE:
        St = IoForwardIrpSynchronously(E->Lower, Irp) ?
             Irp->IoStatus.Status : STATUS_UNSUCCESSFUL;
        if (NT_SUCCESS(St)) St = Start(E);
        return Complete(Irp, St);

    case IRP_MN_SURPRISE_REMOVAL:
    case IRP_MN_STOP_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    case IRP_MN_REMOVE_DEVICE:
        Stop(E);
        Irp->IoStatus.Status = STATUS_SUCCESS;
        IoSkipCurrentIrpStackLocation(Irp);
        St = IoCallDriver(E->Lower, Irp);
        IoFreeWorkItem(E->Work);
        IoDetachDevice(E->Lower);
        IoDeleteDevice(Dev);
        return St;

    case IRP_MN_QUERY_STOP_DEVICE:
    case IRP_MN_QUERY_REMOVE_DEVICE:
    case IRP_MN_CANCEL_STOP_DEVICE:
    case IRP_MN_CANCEL_REMOVE_DEVICE:
        Irp->IoStatus.Status = STATUS_SUCCESS;
        break;

    default:
        break;
    }

    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPower(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    PoStartNextPowerIrp(Irp);
    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPass(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispIoctl(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    return Complete(Irp, STATUS_INVALID_DEVICE_REQUEST); /* IOCTL не нужен */
}

static NTSTATUS DispCreateClose(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    Irp->IoStatus.Information = 0;
    return Complete(Irp, STATUS_SUCCESS);
}

static VOID Unload(PDRIVER_OBJECT Drv)
{
    UNREFERENCED_PARAMETER(Drv);
    if (gReg.Buffer) ExFreePoolWithTag(gReg.Buffer, TAG_POOL);
    gReg.Buffer = NULL;
    gReg.Length = 0;
    gReg.MaximumLength = 0;
}

NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    if (!Reg || !Reg->Buffer) return STATUS_INVALID_PARAMETER;

    gReg.MaximumLength = (USHORT)(Reg->Length + sizeof(WCHAR));
    gReg.Buffer = (PWCH)ExAllocatePool2(POOL_FLAG_PAGED, gReg.MaximumLength,
                                        TAG_POOL);
    if (gReg.Buffer) {
        RtlCopyUnicodeString(&gReg, Reg);
        gReg.Buffer[Reg->Length / sizeof(WCHAR)] = 0;
    }

    Drv->DriverExtension->AddDevice = AddDevice;
    Drv->DriverUnload = Unload;
    Drv->MajorFunction[IRP_MJ_PNP] = DispPnp;
    Drv->MajorFunction[IRP_MJ_POWER] = DispPower;
    Drv->MajorFunction[IRP_MJ_DEVICE_CONTROL] = DispIoctl;
    Drv->MajorFunction[IRP_MJ_SYSTEM_CONTROL] = DispPass;
    Drv->MajorFunction[IRP_MJ_CREATE] = DispCreateClose;
    Drv->MajorFunction[IRP_MJ_CLOSE] = DispCreateClose;
    return STATUS_SUCCESS;
}
