/*
  elishusb.sys — помощник режима USB device (function) для Xiaomi Pad 5 Pro (SM8250) под Windows.

  Роль контроллера переключает штатный стек (UrsCx + urssynopsys, RoleSwitchMode=2),
  контроллер device-режима — штатный ufxsynopsys. Но на Qualcomm VBUS видит PMIC, а не PHY,
  и без QcUsbFnSsFilter (ему нужен PEP) DWC3 не считает сессию валидной. Как Linux dwc3-qcom
  (dwc3_qcom_vbus_override_enable), когда GCTL.PRTCAPDIR = device, ставим в qscratch:
    HS_PHY_CTRL (0x10): UTMI_OTG_VBUS_VALID (bit20) | SW_SESSVLD_SEL (bit28)
    SS_PHY_CTRL (0x30): LANE0_PWR_PRESENT (bit24)
  и пишем в \SystemRoot\elishusb.log изменения ключевых регистров DWC3.

  Не-PnP драйвер (Services\elishusb, Type=1), работает системным потоком всё время.
  Параметры (DWORD в ключе службы): VbusOverride (1 — по умолчанию), PollMs (200).
*/
#include <ntddk.h>
#include <ntstrsafe.h>

#define DWC3_PA      0x0A600000ULL
#define DWC3_LEN     0x10000
#define QSCRATCH_PA  0x0A6F8800ULL
#define QSCRATCH_LEN 0x400

#define GCTL         0xC110
#define GSTS         0xC118
#define GSNPSID      0xC120
#define GUSB2PHYCFG  0xC200
#define GUSB3PIPECTL 0xC2C0
#define DCFG         0xC700
#define DCTL         0xC704
#define DEVTEN       0xC708
#define DSTS         0xC70C

#define QS_HS_PHY_CTRL 0x10
#define QS_SS_PHY_CTRL 0x30
#define HS_VBUS_BITS   ((1u << 20) | (1u << 28))
#define SS_PWR_PRESENT (1u << 24)

static volatile UCHAR *gDwc;
static volatile UCHAR *gQs;
static WCHAR           gRegPathBuf[256];
static UNICODE_STRING  gRegPath;
static ULONG           gLines;
static volatile LONG   gQuiet;      /* !=0: дисплей погашен / система уходит из S0 — MMIO не трогаем */
static volatile LONG   gDispOff;
static volatile LONG   gSysOff;
static PVOID           gPwrReg1, gPwrReg2;
static PCALLBACK_OBJECT gPsObj;
static PVOID           gPsReg;

/* GUID_CONSOLE_DISPLAY_STATE (0 выкл, 1 вкл, 2 приглушён) и GUID_MONITOR_POWER_ON (0/1) */
static const GUID gGuidDisp = { 0x6fe69556, 0x704a, 0x47a0, { 0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47 } };
static const GUID gGuidMon  = { 0x02731015, 0x4510, 0x4526, { 0x99, 0xe6, 0xe5, 0xa1, 0x7e, 0xbd, 0x1a, 0xea } };

static VOID
QuietUpdate(VOID)
{
    InterlockedExchange(&gQuiet, (gDispOff || gSysOff) ? 1 : 0);
}

static NTSTATUS
PwrSettingCb(_In_ LPCGUID Setting, _In_reads_bytes_(Len) PVOID Value, _In_ ULONG Len, _In_opt_ PVOID Ctx)
{
    UNREFERENCED_PARAMETER(Ctx);
    if (Value != NULL && Len >= sizeof(ULONG) &&
        (RtlCompareMemory(Setting, &gGuidDisp, sizeof(GUID)) == sizeof(GUID) ||
         RtlCompareMemory(Setting, &gGuidMon, sizeof(GUID)) == sizeof(GUID))) {
        InterlockedExchange(&gDispOff, *(PULONG)Value == 0 ? 1 : 0);
        QuietUpdate();
    }
    return STATUS_SUCCESS;
}

static VOID
PsCb(_In_opt_ PVOID Ctx, _In_opt_ PVOID Arg1, _In_opt_ PVOID Arg2)
{
    UNREFERENCED_PARAMETER(Ctx);
    if ((ULONG_PTR)Arg1 == PO_CB_SYSTEM_STATE_LOCK) {
        /* Arg2: 0 — система покидает S0, 1 — вернулась в S0 */
        InterlockedExchange(&gSysOff, (ULONG_PTR)Arg2 == 0 ? 1 : 0);
        QuietUpdate();
    }
}

static VOID
ULog(_In_z_ PCSTR Fmt, ...)
{
    CHAR              Line[256];
    va_list           Args;
    UNICODE_STRING    Path = RTL_CONSTANT_STRING(L"\\SystemRoot\\elishusb.log");
    OBJECT_ATTRIBUTES Oa;
    IO_STATUS_BLOCK   Iosb;
    HANDLE            File;
    LARGE_INTEGER     Now;
    TIME_FIELDS       Tf;
    size_t            Len, Pre;

    if (KeGetCurrentIrql() != PASSIVE_LEVEL || gLines > 20000) {
        return;
    }
    gLines++;

    KeQuerySystemTime(&Now);
    ExSystemTimeToLocalTime(&Now, &Now);
    RtlTimeToTimeFields(&Now, &Tf);
    RtlStringCbPrintfA(Line, sizeof(Line), "%02d:%02d:%02d.%03d ", Tf.Hour, Tf.Minute, Tf.Second, Tf.Milliseconds);
    RtlStringCbLengthA(Line, sizeof(Line), &Pre);
    va_start(Args, Fmt);
    RtlStringCbVPrintfA(Line + Pre, sizeof(Line) - Pre, Fmt, Args);
    va_end(Args);
    RtlStringCbLengthA(Line, sizeof(Line), &Len);

    InitializeObjectAttributes(&Oa, &Path, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    if (NT_SUCCESS(ZwCreateFile(&File, FILE_APPEND_DATA | SYNCHRONIZE, &Oa, &Iosb, NULL, FILE_ATTRIBUTE_NORMAL,
                                FILE_SHARE_READ, FILE_OPEN_IF, FILE_SYNCHRONOUS_IO_NONALERT | FILE_WRITE_THROUGH, NULL, 0))) {
        ZwWriteFile(File, NULL, NULL, NULL, &Iosb, Line, (ULONG)Len, NULL, NULL);
        ZwClose(File);
    }
}

static ULONG
RegReadDword(_In_z_ PCWSTR Name, ULONG Default)
{
    OBJECT_ATTRIBUTES Oa;
    UNICODE_STRING    N;
    HANDLE            Key;
    UCHAR             Buf[sizeof(KEY_VALUE_PARTIAL_INFORMATION) + sizeof(ULONG)];
    PKEY_VALUE_PARTIAL_INFORMATION Info = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;
    ULONG             Len, Val = Default;

    InitializeObjectAttributes(&Oa, &gRegPath, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    if (NT_SUCCESS(ZwOpenKey(&Key, KEY_QUERY_VALUE, &Oa))) {
        RtlInitUnicodeString(&N, Name);
        if (NT_SUCCESS(ZwQueryValueKey(Key, &N, KeyValuePartialInformation, Info, sizeof(Buf), &Len)) &&
            Info->Type == REG_DWORD && Info->DataLength == sizeof(ULONG)) {
            Val = *(ULONG *)Info->Data;
        }
        ZwClose(Key);
    }
    return Val;
}

static VOID
RegMark(_In_z_ PCWSTR Name, ULONG Val)
{
    OBJECT_ATTRIBUTES Oa;
    UNICODE_STRING    N;
    HANDLE            Key;

    InitializeObjectAttributes(&Oa, &gRegPath, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    if (NT_SUCCESS(ZwOpenKey(&Key, KEY_SET_VALUE, &Oa))) {
        RtlInitUnicodeString(&N, Name);
        ZwSetValueKey(Key, &N, 0, REG_DWORD, &Val, sizeof(Val));
        ZwFlushKey(Key);
        ZwClose(Key);
    }
}

static __forceinline ULONG Rd(volatile UCHAR *B, ULONG Off) { return READ_REGISTER_ULONG((PULONG)(B + Off)); }
static __forceinline VOID  Wr(volatile UCHAR *B, ULONG Off, ULONG V) { WRITE_REGISTER_ULONG((PULONG)(B + Off), V); }

typedef struct _SNAP {
    ULONG Gctl, Gsts, U2, U3, Dcfg, Dctl, Dsts, Hs, Ss;
} SNAP;

static VOID
Snap(SNAP *S)
{
    S->Gctl = Rd(gDwc, GCTL);
    S->Gsts = Rd(gDwc, GSTS);
    S->U2   = Rd(gDwc, GUSB2PHYCFG);
    S->U3   = Rd(gDwc, GUSB3PIPECTL);
    S->Dcfg = Rd(gDwc, DCFG);
    S->Dctl = Rd(gDwc, DCTL);
    S->Dsts = Rd(gDwc, DSTS);
    S->Hs   = Rd(gQs, QS_HS_PHY_CTRL);
    S->Ss   = Rd(gQs, QS_SS_PHY_CTRL);
}

static VOID
LogSnap(PCSTR Tag, const SNAP *S)
{
    /* DSTS: [2:0] скорость (0 HS, 1 FS, 4 SS), [21:18] USBLNKST, bit22 DEVCTRLHLT; DCTL bit31 RunStop */
    ULog("%s: gctl %08x (prtcap %u) gsts %08x u2 %08x u3 %08x dcfg %08x dctl %08x (run %u) "
         "dsts %08x (spd %u lnk %u hlt %u) qs.hs %08x qs.ss %08x\r\n",
         Tag, S->Gctl, (S->Gctl >> 12) & 3, S->Gsts, S->U2, S->U3, S->Dcfg, S->Dctl, S->Dctl >> 31,
         S->Dsts, S->Dsts & 7, (S->Dsts >> 18) & 0xF, (S->Dsts >> 22) & 1, S->Hs, S->Ss);
}

static VOID
Worker(_In_ PVOID Ctx)
{
    LARGE_INTEGER Delay;
    SNAP          Prev, Cur;
    ULONG         Override, PollMs, Tick = 0, Sets = 0;

    UNREFERENCED_PARAMETER(Ctx);

    Override = RegReadDword(L"VbusOverride", 1);
    PollMs   = RegReadDword(L"PollMs", 200);
    if (PollMs < 20 || PollMs > 10000) {
        PollMs = 200;
    }
    RegMark(L"WorkerUp", 1);
    ULog("elishusb start: snpsid %08x override %u poll %u ms\r\n", Rd(gDwc, GSNPSID), Override, PollMs);

    ULONG Chg = 0;

    Snap(&Prev);
    LogSnap("init", &Prev);
    Prev.Dsts &= ~0x1FFF8u;
    Delay.QuadPart = -(LONGLONG)PollMs * 10000;

    for (;;) {
        if (gQuiet) {
            /* дисплей выключен / сон / Modern Standby: PEP может снять питание USB-блока — MMIO не читаем */
            KeDelayExecutionThread(KernelMode, FALSE, &Delay);
            continue;
        }
        Snap(&Cur);

        if (Override && ((Cur.Gctl >> 12) & 3) == 2) {
            if ((Cur.Hs & HS_VBUS_BITS) != HS_VBUS_BITS || !(Cur.Ss & SS_PWR_PRESENT)) {
                Wr(gQs, QS_HS_PHY_CTRL, Cur.Hs | HS_VBUS_BITS);
                Wr(gQs, QS_SS_PHY_CTRL, Cur.Ss | SS_PWR_PRESENT);
                if (++Sets <= 20) {
                    ULog("vbus override set (#%u)\r\n", Sets);
                }
                Snap(&Cur);
            }
        }

        /* SOFFN (DSTS[16:3]) тикает сам по себе — в сравнении не учитываем */
        Cur.Dsts &= ~0x1FFF8u;
        if (RtlCompareMemory(&Cur, &Prev, sizeof(Cur)) != sizeof(Cur) && ++Chg <= 2000) {
            RegMark(L"LastGctl", Cur.Gctl);
            RegMark(L"LastDsts", Cur.Dsts);
            RegMark(L"LastDctl", Cur.Dctl);
            RegMark(L"LastHsPhyCtrl", Cur.Hs);
            LogSnap("chg", &Cur);
            Prev = Cur;
        } else if ((++Tick % (60000 / PollMs)) == 0 && Tick <= 30 * (60000 / PollMs)) {
            LogSnap("alive", &Cur);
        }

        KeDelayExecutionThread(KernelMode, FALSE, &Delay);
    }
}

DRIVER_INITIALIZE DriverEntry;

NTSTATUS
DriverEntry(_In_ PDRIVER_OBJECT DriverObject, _In_ PUNICODE_STRING RegistryPath)
{
    PHYSICAL_ADDRESS Pa;
    HANDLE           Thread;
    NTSTATUS         Status;

    UNREFERENCED_PARAMETER(DriverObject);

    RtlInitEmptyUnicodeString(&gRegPath, gRegPathBuf, sizeof(gRegPathBuf));
    RtlCopyUnicodeString(&gRegPath, RegistryPath);
    RegMark(L"EntryCalled", 1);
    ULog("DriverEntry\r\n");

    Pa.QuadPart = DWC3_PA;
    gDwc = (volatile UCHAR *)MmMapIoSpaceEx(Pa, DWC3_LEN, PAGE_READWRITE | PAGE_NOCACHE);
    Pa.QuadPart = QSCRATCH_PA & ~0xFFFULL;
    gQs = (volatile UCHAR *)MmMapIoSpaceEx(Pa, 0x1000, PAGE_READWRITE | PAGE_NOCACHE);
    if (gDwc == NULL || gQs == NULL) {
        ULog("map failed\r\n");
        if (gDwc != NULL) { MmUnmapIoSpace((PVOID)gDwc, DWC3_LEN); gDwc = NULL; }
        if (gQs != NULL)  { MmUnmapIoSpace((PVOID)gQs, 0x1000); gQs = NULL; }   /* gQs ещё база: смещение не добавлено */
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    gQs += QSCRATCH_PA & 0xFFF;

    RegMark(L"Mapped", 1);
    {
        OBJECT_ATTRIBUTES Oa;
        UNICODE_STRING    Cn = RTL_CONSTANT_STRING(L"\\Callback\\PowerState");

        InitializeObjectAttributes(&Oa, &Cn, OBJ_CASE_INSENSITIVE | OBJ_PERMANENT, NULL, NULL);
        if (NT_SUCCESS(ExCreateCallback(&gPsObj, &Oa, FALSE, TRUE))) {
            gPsReg = ExRegisterCallback(gPsObj, PsCb, NULL);
        }
        PoRegisterPowerSettingCallback(NULL, &gGuidDisp, PwrSettingCb, NULL, &gPwrReg1);
        PoRegisterPowerSettingCallback(NULL, &gGuidMon, PwrSettingCb, NULL, &gPwrReg2);
        ULog("pwr callbacks: ps %p disp %p mon %p\r\n", gPsReg, gPwrReg1, gPwrReg2);
    }
    Status = PsCreateSystemThread(&Thread, THREAD_ALL_ACCESS, NULL, NULL, NULL, Worker, NULL);
    if (!NT_SUCCESS(Status)) {
        ULog("thread failed %08x\r\n", Status);
        return Status;
    }
    ZwClose(Thread);
    /* без DriverUnload: драйвер не выгружается, поток и колбэки живут до выключения (снимать нечего) */
    return STATUS_SUCCESS;
}
