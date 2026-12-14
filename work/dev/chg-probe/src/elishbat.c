/*
 * elishbat — батарея Xiaomi Pad 5 Pro (elish) для Windows ARM64 (battery miniclass, WDM, ROOT\ELISHBAT).
 *
 * Две ячейки, у каждой свой TI bq27z561 (I2C 0x55): «master» на GPIO36 SDA / GPIO37 SCL (QUP1 SE13),
 * «slave» на GPIO28 SDA / GPIO29 SCL (QUP0 SE0). QUP без PEP не работает, поэтому I2C программный
 * (open-drain через OE, подтяжки на плате). Из счётчиков только читаем стандартные регистры.
 * Зарядка: PM8150B (SID2) через SPMI observer — USBIN INT_RT_STS (0x1310) бит 4 = кабель,
 * CHGR BATTERY_CHARGER_STATUS_1 (0x1006) биты 2:0: 1..4 заряд, 5 завершён, 7 выключен.
 * Windows видит одну батарею: ёмкости в мВт·ч при номинале 3,87 В на ячейку, мощность — сумма I*V ячеек.
 */
#include <ntddk.h>
#include <batclass.h>

#define TAG_POOL      'tbse'
#define POLL_SEC      15
#define CHG_DUMP_MAX  12          /* проба зарядника: не более 12 проходов после старта */
#define CHG_DUMP_GAP  5           /* проба: не чаще одного прохода в 5 с */
#define NOMINAL_MV    3870
#define TLMM_N        0x0F900000ull
#define TLMM_S        0x0F500000ull
#define SPMI_CORE     0x0C440000ull
#define SPMI_CORE_SZ  0x1100
#define SPMI_OBS      0x0E600000ull
#define SPMI_OBS_SZ   0x100000

typedef struct { volatile ULONG *Sda, *Scl; ULONG SvSda, SvScl; BOOLEAN Err; } BUS;   /* Err: SCL не поднялась — транзакция прервана */

typedef struct {
    BOOLEAN Ok;
    UCHAR   Fail;
    USHORT  Soc, Mv, Rm, Fcc, Dc, Temp, Cycles;
    SHORT   Ma, AvgMa;
} CELL;

typedef struct {
    PDEVICE_OBJECT Self, Lower, Pdo;
    PVOID          Class;
    ULONG          Tag;
    BUS            Bus[2];
    PUCHAR         Map[4];
    PUCHAR         SpCore, SpObs;
    ULONG          ApidChg, ApidUsb;
    FAST_MUTEX     Lock;
    CELL           Cell[2];
    BOOLEAN        Online;
    ULONG          ChgState;
    LARGE_INTEGER  Stamp;
    ULONG          LastState, LastCap;
    KTIMER         Timer;
    KDPC           Dpc;
    PIO_WORKITEM   Work;
    volatile LONG  WorkBusy;
    ULONG          GoodPolls;
    BOOLEAN        Started;
    volatile LONG  DispOff;     /* 1 = дисплей выключен: опрос остановлен, отдаём кэш */
    PVOID          PwrCb;
    ULONG          ChgDump;     /* 1 = проба зарядника: чтение SID2 в таймере опроса */
    ULONG          ChgDumpN;    /* сделано проходов пробы */
    LARGE_INTEGER  ChgDumpLast; /* interrupt time прохода — пауза CHG_DUMP_GAP с */
} EXT, *PEXT;

DRIVER_INITIALIZE DriverEntry;
static UNICODE_STRING gReg;

/* Защита от цикла падений: Guard=1 пишется до запуска железа и снимается после 3 удачных опросов.
   Если при старте Guard уже 1 — прошлый запуск уронил систему, устройство не стартует (сброс: Guard=0). */
static ULONG GuardGet(VOID)
{
    RTL_QUERY_REGISTRY_TABLE Q[2];
    ULONG V = 0, Def = 0;
    RtlZeroMemory(Q, sizeof(Q));
    Q[0].Flags = RTL_QUERY_REGISTRY_DIRECT | RTL_QUERY_REGISTRY_TYPECHECK;
    Q[0].Name = L"Guard"; Q[0].EntryContext = &V;
    Q[0].DefaultType = (REG_DWORD << RTL_QUERY_REGISTRY_TYPECHECK_SHIFT) | REG_DWORD;
    Q[0].DefaultData = &Def; Q[0].DefaultLength = sizeof(ULONG);
    if (!gReg.Buffer || !NT_SUCCESS(RtlQueryRegistryValues(RTL_REGISTRY_ABSOLUTE, gReg.Buffer, Q, NULL, NULL))) return 0;
    return V;
}
static VOID GuardSet(ULONG V)
{
    OBJECT_ATTRIBUTES Oa;
    HANDLE H;
    UNICODE_STRING N = RTL_CONSTANT_STRING(L"Guard");
    if (!gReg.Buffer) return;
    InitializeObjectAttributes(&Oa, &gReg, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    if (!NT_SUCCESS(ZwOpenKey(&H, KEY_SET_VALUE, &Oa))) return;
    ZwSetValueKey(H, &N, 0, REG_DWORD, &V, sizeof(V));
    ZwFlushKey(H);
    ZwClose(H);
}

/* Значения диагностики (ChgDump/ChgDumpN/ChgDumpT/ChgR_*) — в тот же ключ, что Guard. */
static ULONG RegGet(PCWSTR Name, ULONG Def)
{
    RTL_QUERY_REGISTRY_TABLE Q[2];
    ULONG V = 0;
    RtlZeroMemory(Q, sizeof(Q));
    Q[0].Flags = RTL_QUERY_REGISTRY_DIRECT | RTL_QUERY_REGISTRY_TYPECHECK;
    Q[0].Name = (PWSTR)Name; Q[0].EntryContext = &V;
    Q[0].DefaultType = (REG_DWORD << RTL_QUERY_REGISTRY_TYPECHECK_SHIFT) | REG_DWORD;
    Q[0].DefaultData = &Def; Q[0].DefaultLength = sizeof(ULONG);
    if (!gReg.Buffer || !NT_SUCCESS(RtlQueryRegistryValues(RTL_REGISTRY_ABSOLUTE, gReg.Buffer, Q, NULL, NULL))) return Def;
    return V;
}
static VOID RegSetVal(PCWSTR Name, ULONG Type, PVOID Data, ULONG Size)
{
    OBJECT_ATTRIBUTES Oa;
    HANDLE H;
    UNICODE_STRING N;
    if (!gReg.Buffer) return;
    RtlInitUnicodeString(&N, Name);
    InitializeObjectAttributes(&Oa, &gReg, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    if (!NT_SUCCESS(ZwOpenKey(&H, KEY_SET_VALUE, &Oa))) return;
    ZwSetValueKey(H, &N, 0, Type, Data, Size);
    ZwFlushKey(H);
    ZwClose(H);
}

static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;

/* ---------------- программный I2C ---------------- */
#define BB_T 5
static VOID  BbRel(volatile ULONG *P) { P[0] = 3u | (2u << 6); KeStallExecutionProcessor(BB_T); }
static VOID  BbLow(volatile ULONG *P) { P[1] = 0; P[0] = 3u | (2u << 6) | (1u << 9); KeStallExecutionProcessor(BB_T); }
static ULONG BbGet(volatile ULONG *P) { return P[1] & 1; }
static BOOLEAN BbSclHigh(BUS *B)
{
    ULONG i;
    BbRel(B->Scl);
    if (B->Err) return FALSE;
    for (i = 0; i < 200 && !BbGet(B->Scl); i++) KeStallExecutionProcessor(5);   /* жёсткий лимит ~1 мс */
    if (!BbGet(B->Scl)) { B->Err = TRUE; return FALSE; }
    return TRUE;
}
static VOID BbStart(BUS *B) { BbRel(B->Sda); BbSclHigh(B); BbLow(B->Sda); BbLow(B->Scl); }
static VOID BbStop(BUS *B)  { BbLow(B->Sda); BbSclHigh(B); BbRel(B->Sda); B->Err = FALSE; }   /* STOP делаем всегда, Err сбрасываем после */
static BOOLEAN BbTx(BUS *B, UCHAR V)
{
    int i; ULONG Ack;
    if (B->Err) return FALSE;
    for (i = 7; i >= 0; i--) {
        if (V & (1u << i)) BbRel(B->Sda); else BbLow(B->Sda);
        BbSclHigh(B); BbLow(B->Scl);
    }
    BbRel(B->Sda); BbSclHigh(B); Ack = !BbGet(B->Sda); BbLow(B->Scl);
    return (BOOLEAN)Ack;
}
static UCHAR BbRx(BUS *B, BOOLEAN Ack)
{
    int i; UCHAR V = 0;
    if (B->Err) return 0;
    BbRel(B->Sda);
    for (i = 7; i >= 0; i--) { BbSclHigh(B); if (BbGet(B->Sda)) V |= (UCHAR)(1u << i); BbLow(B->Scl); }
    if (Ack) BbLow(B->Sda); else BbRel(B->Sda);
    BbSclHigh(B); BbLow(B->Scl); BbRel(B->Sda);
    return V;
}
static VOID BbRecover(BUS *B)   /* SDA залипла в 0: до 9 тактов SCL, затем STOP */
{
    int i;
    BbRel(B->Sda); BbRel(B->Scl);
    B->Err = FALSE;
    for (i = 0; i < 9 && !BbGet(B->Sda); i++) { BbLow(B->Scl); BbSclHigh(B); if (B->Err) break; }
    B->Err = FALSE;
    BbStop(B);
}
static BOOLEAN ReadWord(BUS *B, UCHAR Cmd, USHORT *Out)
{
    UCHAR Lo, Hi;
    BOOLEAN Ok = FALSE;
    int Try;
    for (Try = 0; Try < 3 && !Ok; Try++) {
        B->Err = FALSE;   /* PASSIVE_LEVEL: вытеснение растягивает паузы SCL=low, допустимо для I2C-мастера */
        if (!BbGet(B->Sda)) BbRecover(B);
        BbStart(B);
        if (BbTx(B, 0x55 << 1) && BbTx(B, Cmd)) {
            BbStart(B);
            if (BbTx(B, (0x55 << 1) | 1)) {
                Lo = BbRx(B, TRUE); Hi = BbRx(B, FALSE);
                if (!B->Err) { *Out = (USHORT)(Lo | (Hi << 8)); Ok = TRUE; }
            }
        }
        {
            BOOLEAN Dead = B->Err;
            BbStop(B);
            if (Dead) break;   /* шина мертва (SCL зажата) — не долбим ретраями */
        }
    }
    return Ok;
}

/* ---------------- SPMI (только чтение) ---------------- */
/* Единственный opcode — EXT_READL 1 байт: (1<<27)|((addr&0xFF)<<4). Записи в регистры PMIC нет. */
static int SpmiReadSt(PEXT E, ULONG Apid, ULONG Addr, ULONG *Out, ULONG *StOut)
{
    ULONG Off = 0x80 * Apid, St = 0, i;
    volatile ULONG *O = (volatile ULONG *)(E->SpObs + Off);
    if (!E->SpObs || Apid == 0xFFFFFFFF || Off + 0x20 > SPMI_OBS_SZ) return -1;
    O[0] = (1u << 27) | ((Addr & 0xFF) << 4);         /* EXT_READL, 1 байт */
    for (i = 0; i < 1000; i++) { St = O[2]; if (St & 1) break; KeStallExecutionProcessor(1); }
    if (StOut) *StOut = St;
    if (!(St & 1) || (St & 0xE)) return -1;
    *Out = O[6] & 0xFF;
    return 0;
}
static int SpmiRead(PEXT E, ULONG Apid, ULONG Addr, ULONG *Out)
{
    return SpmiReadSt(E, Apid, Addr, Out, NULL);
}
static ULONG FindApid(PEXT E, ULONG Ppid)
{
    ULONG A, Mp;
    for (A = 0; 0x900 + 4 * A < SPMI_CORE_SZ; A++) {
        Mp = *(volatile ULONG *)(E->SpCore + 0x900 + 4 * A);
        if (Mp && ((Mp >> 8) & 0xFFF) == Ppid) return A;
    }
    return 0xFFFFFFFF;
}

/* ---------------- опрос ---------------- */
static VOID ReadCell(BUS *B, CELL *C)
{
    USHORT V;
    CELL N = *C;
    BOOLEAN Ok = TRUE;
    Ok &= ReadWord(B, 0x2C, &N.Soc);
    Ok &= ReadWord(B, 0x08, &N.Mv);
    if (ReadWord(B, 0x0C, &V)) N.Ma = (SHORT)V; else Ok = FALSE;
    if (ReadWord(B, 0x14, &V)) N.AvgMa = (SHORT)V; else Ok = FALSE;
    Ok &= ReadWord(B, 0x10, &N.Rm);
    Ok &= ReadWord(B, 0x12, &N.Fcc);
    Ok &= ReadWord(B, 0x06, &N.Temp);
    if (!C->Ok || !C->Dc) { if (ReadWord(B, 0x3C, &V)) N.Dc = V; }
    if (ReadWord(B, 0x2A, &V)) N.Cycles = V;
    if (Ok && N.Soc <= 100 && N.Mv > 2500 && N.Mv < 5000 && N.Fcc) { N.Ok = TRUE; N.Fail = 0; *C = N; }
    else if (++C->Fail >= 4) C->Ok = FALSE;   /* разовый сбой шины — держим прошлые значения */
}
static VOID Refresh(PEXT E, BOOLEAN Force)
{
    LARGE_INTEGER Now;
    ULONG V;
    Now.QuadPart = (LONGLONG)KeQueryInterruptTime();   /* не системное время: NTP его двигает */
    if (!Force && E->DispOff && E->Stamp.QuadPart) return;   /* дисплей выключен — отдаём кэш */
    ExAcquireFastMutex(&E->Lock);
    if (Force || Now.QuadPart - E->Stamp.QuadPart > 2 * 10000000LL) {
        ReadCell(&E->Bus[0], &E->Cell[0]);
        ReadCell(&E->Bus[1], &E->Cell[1]);
        if (!SpmiRead(E, E->ApidUsb, 0x10, &V)) E->Online = (V & 0x10) != 0;
        if (!SpmiRead(E, E->ApidChg, 0x06, &V)) E->ChgState = V & 7;
        E->Stamp = Now;
    }
    ExReleaseFastMutex(&E->Lock);
}
static ULONG MwH(ULONG MaH) { return MaH * NOMINAL_MV / 1000; }

static VOID Totals(PEXT E, ULONG *Design, ULONG *Full, ULONG *Rem, ULONG *Mv, LONG *Mw, LONG *AvgMw, ULONG *TempK10, ULONG *Cycles)
{
    int i, n = 0;
    LONG P = 0, Pa = 0;
    ULONG D = 0, F = 0, R = 0, M = 0, T = 0, Cy = 0;
    for (i = 0; i < 2; i++) {
        CELL *C = &E->Cell[i];
        if (!C->Ok) continue;
        n++;
        D += MwH(C->Dc ? C->Dc : 4300); F += MwH(C->Fcc); R += MwH(C->Rm);
        M += C->Mv; T += C->Temp; Cy = max(Cy, (ULONG)C->Cycles);
        P += (LONG)C->Ma * (LONG)C->Mv / 1000;
        Pa += (LONG)C->AvgMa * (LONG)C->Mv / 1000;
    }
    if (n == 1) { D *= 2; F *= 2; R *= 2; P *= 2; Pa *= 2; }   /* вторая ячейка не ответила — считаем симметрично */
    *Design = D; *Full = F; *Rem = min(R, F); *Mv = n ? M / n : 0; *Mw = P; *AvgMw = Pa; *TempK10 = n ? T / n : 0; *Cycles = Cy;
}
static ULONG PowerState(PEXT E, LONG Mw, ULONG Rem, ULONG Full)
{
    ULONG S = 0;
    if (E->Online) S |= BATTERY_POWER_ON_LINE;
    if (E->Online && E->ChgState >= 1 && E->ChgState <= 4 && Mw > 0) S |= BATTERY_CHARGING;
    else if (!E->Online || Mw < -50) S |= BATTERY_DISCHARGING;
    if (!E->Online && Full && Rem * 100 < Full * 3) S |= BATTERY_CRITICAL;
    return S;
}

/* ---------------- колбэки battc ---------------- */
static NTSTATUS QueryTag(PVOID Ctx, PULONG Tag)
{
    PEXT E = (PEXT)Ctx;
    Refresh(E, FALSE);
    if (!E->Cell[0].Ok && !E->Cell[1].Ok) return STATUS_NO_SUCH_DEVICE;
    *Tag = E->Tag;
    return STATUS_SUCCESS;
}
static NTSTATUS CopyOut(PVOID Buf, ULONG Len, PULONG Ret, const VOID *Src, ULONG Size)
{
    *Ret = Size;
    if (Len < Size) return STATUS_BUFFER_TOO_SMALL;
    RtlCopyMemory(Buf, Src, Size);
    return STATUS_SUCCESS;
}
static NTSTATUS QueryInformation(PVOID Ctx, ULONG Tag, BATTERY_QUERY_INFORMATION_LEVEL Level, LONG AtRate,
                                 PVOID Buf, ULONG Len, PULONG Ret)
{
    PEXT E = (PEXT)Ctx;
    ULONG D, F, R, Mv, T, Cy, V;
    LONG Mw, Amw;
    UNREFERENCED_PARAMETER(AtRate);
    if (Tag != E->Tag) return STATUS_NO_SUCH_DEVICE;
    Refresh(E, FALSE);
    Totals(E, &D, &F, &R, &Mv, &Mw, &Amw, &T, &Cy);
    switch (Level) {
    case BatteryInformation: {
        BATTERY_INFORMATION I;
        RtlZeroMemory(&I, sizeof(I));
        I.Capabilities = BATTERY_SYSTEM_BATTERY;
        I.Technology = 1;
        RtlCopyMemory(I.Chemistry, "LION", 4);
        I.DesignedCapacity = D;
        I.FullChargedCapacity = F;
        I.DefaultAlert1 = F * 7 / 100;
        I.DefaultAlert2 = F * 4 / 100;
        I.CycleCount = Cy;
        return CopyOut(Buf, Len, Ret, &I, sizeof(I));
    }
    case BatteryTemperature:
        return CopyOut(Buf, Len, Ret, &T, sizeof(T));
    case BatteryEstimatedTime:
        V = (Amw < -50 && !E->Online) ? (ULONG)((ULONGLONG)R * 3600 / (ULONG)(-Amw)) : BATTERY_UNKNOWN_TIME;
        return CopyOut(Buf, Len, Ret, &V, sizeof(V));
    case BatteryDeviceName:
        return CopyOut(Buf, Len, Ret, L"elish dual-cell (bq27z561 x2)", sizeof(L"elish dual-cell (bq27z561 x2)"));
    case BatteryManufactureName:
        return CopyOut(Buf, Len, Ret, L"Xiaomi", sizeof(L"Xiaomi"));
    case BatteryUniqueID:
        return CopyOut(Buf, Len, Ret, L"elish-bat0", sizeof(L"elish-bat0"));
    case BatterySerialNumber:
        return CopyOut(Buf, Len, Ret, L"0", sizeof(L"0"));
    default:
        return STATUS_INVALID_DEVICE_REQUEST;
    }
}
static NTSTATUS QueryStatus(PVOID Ctx, ULONG Tag, PBATTERY_STATUS St)
{
    PEXT E = (PEXT)Ctx;
    ULONG D, F, R, Mv, T, Cy;
    LONG Mw, Amw;
    if (Tag != E->Tag) return STATUS_NO_SUCH_DEVICE;
    Refresh(E, FALSE);
    Totals(E, &D, &F, &R, &Mv, &Mw, &Amw, &T, &Cy);
    St->PowerState = PowerState(E, Mw, R, F);
    St->Capacity = R;
    St->Voltage = Mv ? Mv : BATTERY_UNKNOWN_VOLTAGE;
    St->Rate = Mw;
    return STATUS_SUCCESS;
}
static NTSTATUS SetStatusNotify(PVOID Ctx, ULONG Tag, PBATTERY_NOTIFY N)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(N);
    return Tag == E->Tag ? STATUS_SUCCESS : STATUS_NO_SUCH_DEVICE;
}
static NTSTATUS DisableStatusNotify(PVOID Ctx) { UNREFERENCED_PARAMETER(Ctx); return STATUS_SUCCESS; }
static NTSTATUS SetInformation(PVOID Ctx, ULONG Tag, BATTERY_SET_INFORMATION_LEVEL Level, PVOID Buf)
{
    UNREFERENCED_PARAMETER(Ctx); UNREFERENCED_PARAMETER(Tag); UNREFERENCED_PARAMETER(Level); UNREFERENCED_PARAMETER(Buf);
    return STATUS_NOT_SUPPORTED;
}

/* ---------------- проба зарядника (ChgDump, только чтение SID2) ---------------- */
/* Список адресов SMB5 (PM8150B, SID2): CHGR 0x10xx, DCDC 0x11xx, USBIN 0x13xx, TYPEC 0x15xx, MISC 0x16xx.
   APID ищем по PPID = 0x200 | периферия (0x210/0x211/0x213/0x215/0x216) — как ApidChg/ApidUsb.
   APID не найден → 0xFFFF (не читаем); ошибка статуса → 0xFFFF0000|St; иначе байт в DWORD. */
static VOID ChgName(WCHAR *N, USHORT A)
{
    static const WCHAR Hx[] = L"0123456789ABCDEF";
    N[0] = L'C'; N[1] = L'h'; N[2] = L'g'; N[3] = L'R'; N[4] = L'_';
    N[5] = Hx[(A >> 12) & 15]; N[6] = Hx[(A >> 8) & 15]; N[7] = Hx[(A >> 4) & 15]; N[8] = Hx[A & 15];
    N[9] = 0;
}
static VOID ChgDumpPass(PEXT E)
{
    static const USHORT Reg[] = {
        0x1006, 0x1007, 0x100D, 0x1042, 0x1043, 0x1051, 0x1061, 0x1070, 0x1090,
        0x1106, 0x1108, 0x110A, 0x110B,
        0x1307, 0x1308, 0x1310, 0x1340, 0x1342, 0x1362, 0x1365, 0x1366, 0x1370, 0x1380,
        0x1506, 0x150B, 0x1651, 0x1653
    };
    WCHAR N[12];
    ULONG i, Apid, V, St;
    if (!E->SpCore || !E->SpObs) return;
    ExAcquireFastMutex(&E->Lock);
    for (i = 0; i < sizeof(Reg) / sizeof(Reg[0]); i++) {
        Apid = FindApid(E, 0x200 + (Reg[i] >> 8));
        V = 0xFFFF;
        if (Apid != 0xFFFFFFFF) {
            St = 0;
            if (!SpmiReadSt(E, Apid, Reg[i], &V, &St)) V &= 0xFF;
            else V = 0xFFFF0000 | (St & 0xFFFF);
        }
        ChgName(N, Reg[i]);
        RegSetVal(N, REG_DWORD, &V, sizeof(V));
    }
    ExReleaseFastMutex(&E->Lock);
}
static VOID ChgDumpPoll(PEXT E)
{
    LARGE_INTEGER Now, T;
    if (!E->ChgDump || E->ChgDumpN >= CHG_DUMP_MAX) return;
    Now.QuadPart = (LONGLONG)KeQueryInterruptTime();
    if (E->ChgDumpLast.QuadPart && Now.QuadPart - E->ChgDumpLast.QuadPart < (LONGLONG)CHG_DUMP_GAP * 10000000LL) return;
    ChgDumpPass(E);
    E->ChgDumpLast = Now;
    E->ChgDumpN++;
    RegSetVal(L"ChgDumpN", REG_DWORD, &E->ChgDumpN, sizeof(E->ChgDumpN));
    KeQuerySystemTime(&T);
    RegSetVal(L"ChgDumpT", REG_QWORD, &T, sizeof(T));
    if (E->ChgDumpN >= CHG_DUMP_MAX) { E->ChgDump = 0; RegSetVal(L"ChgDump", REG_DWORD, &E->ChgDump, sizeof(E->ChgDump)); }
}

/* ---------------- периодический опрос ---------------- */
static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
{
    PEXT E = (PEXT)Ctx;
    ULONG D, F, R, Mv, T, Cy, S;
    LONG Mw, Amw;
    UNREFERENCED_PARAMETER(Dev);
    Refresh(E, TRUE);
    ChgDumpPoll(E);   /* проба зарядника: чтение SID2 (ChgDump=1), записи в PMIC нет */
    Totals(E, &D, &F, &R, &Mv, &Mw, &Amw, &T, &Cy);
    S = PowerState(E, Mw, R, F);
    if (E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
    if (E->Class && (S != E->LastState || (F && (R * 100 / F) != E->LastCap))) {
        E->LastState = S; E->LastCap = F ? R * 100 / F : 0;
        BatteryClassStatusNotify(E->Class);
    }
    InterlockedExchange(&E->WorkBusy, 0);
}
static VOID PollDpc(PKDPC Dpc, PVOID Ctx, PVOID A1, PVOID A2)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(Dpc); UNREFERENCED_PARAMETER(A1); UNREFERENCED_PARAMETER(A2);
    if (E->Started && !E->DispOff && !InterlockedExchange(&E->WorkBusy, 1)) IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);
}

/* ---------------- состояние дисплея ---------------- */
/* GUID_CONSOLE_DISPLAY_STATE; 0 = выключен, 1 = включён, 2 = притушен. Свой GUID: в ядре без INITGUID определения нет. */
static const GUID kDispGuid = { 0x6fe69556, 0x704a, 0x47a0, { 0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47 } };
static NTSTATUS DispCb(const GUID *Setting, PVOID Value, ULONG Len, PVOID Ctx)
{
    PEXT E = (PEXT)Ctx;
    LARGE_INTEGER Due;
    UNREFERENCED_PARAMETER(Setting);
    if (!E->Started || !Value || Len < sizeof(ULONG)) return STATUS_SUCCESS;
    if (*(PULONG)Value == 0) {
        if (!InterlockedExchange(&E->DispOff, 1)) KeCancelTimer(&E->Timer);   /* без периодики DRIPS не будят */
    } else if (InterlockedExchange(&E->DispOff, 0)) {
        Due.QuadPart = -10000000LL * POLL_SEC;
        KeSetTimerEx(&E->Timer, Due, POLL_SEC * 1000, &E->Dpc);
        if (!InterlockedExchange(&E->WorkBusy, 1)) IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);   /* сразу свежие данные */
    }
    return STATUS_SUCCESS;
}

/* ---------------- железо ---------------- */
static PUCHAR MapPin(ULONG64 Pa)
{
    PHYSICAL_ADDRESS P; P.QuadPart = (LONGLONG)Pa;
    return (PUCHAR)MmMapIoSpaceEx(P, 0x1000, PAGE_READWRITE | PAGE_NOCACHE);
}
static NTSTATUS HwInit(PEXT E)
{
    static const ULONG64 Pin[4] = { TLMM_S + 36 * 0x1000, TLMM_S + 37 * 0x1000, TLMM_N + 28 * 0x1000, TLMM_N + 29 * 0x1000 };
    PHYSICAL_ADDRESS P;
    int i;
    for (i = 0; i < 4; i++) if (!(E->Map[i] = MapPin(Pin[i]))) return STATUS_INSUFFICIENT_RESOURCES;
    for (i = 0; i < 2; i++) {
        BUS *B = &E->Bus[i];
        B->Sda = (volatile ULONG *)E->Map[2 * i]; B->Scl = (volatile ULONG *)E->Map[2 * i + 1];
        B->SvSda = B->Sda[0]; B->SvScl = B->Scl[0];
        BbRel(B->Sda); BbRel(B->Scl);
    }
    P.QuadPart = SPMI_CORE; E->SpCore = (PUCHAR)MmMapIoSpaceEx(P, SPMI_CORE_SZ, PAGE_READWRITE | PAGE_NOCACHE);
    P.QuadPart = SPMI_OBS;  E->SpObs  = (PUCHAR)MmMapIoSpaceEx(P, SPMI_OBS_SZ, PAGE_READWRITE | PAGE_NOCACHE);
    E->ApidChg = E->ApidUsb = 0xFFFFFFFF;
    if (E->SpCore && E->SpObs) {
        E->ApidChg = FindApid(E, 0x210);
        E->ApidUsb = FindApid(E, 0x213);
    }
    return STATUS_SUCCESS;
}
static VOID HwFree(PEXT E)
{
    int i;
    for (i = 0; i < 2; i++) if (E->Map[2 * i] && E->Map[2 * i + 1]) { E->Bus[i].Sda[0] = E->Bus[i].SvSda; E->Bus[i].Scl[0] = E->Bus[i].SvScl; }
    for (i = 0; i < 4; i++) if (E->Map[i]) { MmUnmapIoSpace(E->Map[i], 0x1000); E->Map[i] = NULL; }
    if (E->SpCore) { MmUnmapIoSpace(E->SpCore, SPMI_CORE_SZ); E->SpCore = NULL; }
    if (E->SpObs)  { MmUnmapIoSpace(E->SpObs, SPMI_OBS_SZ); E->SpObs = NULL; }
}
static NTSTATUS Start(PEXT E)
{
    BATTERY_MINIPORT_INFO Mi;
    LARGE_INTEGER Due;
    NTSTATUS St;
    if (GuardGet()) return STATUS_DEVICE_CONFIGURATION_ERROR;
    GuardSet(1);
    E->ChgDump = RegGet(L"ChgDump", 0);   /* 0 = как раньше, проба выключена */
    E->ChgDumpN = 0;
    E->ChgDumpLast.QuadPart = 0;
    St = HwInit(E);
    if (!NT_SUCCESS(St)) { HwFree(E); GuardSet(0); return St; }
    Refresh(E, TRUE);
    RtlZeroMemory(&Mi, sizeof(Mi));
    Mi.MajorVersion = BATTERY_CLASS_MAJOR_VERSION;
    Mi.MinorVersion = BATTERY_CLASS_MINOR_VERSION;
    Mi.Context = E;
    Mi.QueryTag = QueryTag;
    Mi.QueryInformation = QueryInformation;
    Mi.SetInformation = SetInformation;
    Mi.QueryStatus = QueryStatus;
    Mi.SetStatusNotify = SetStatusNotify;
    Mi.DisableStatusNotify = DisableStatusNotify;
    Mi.Pdo = E->Pdo;
    St = BatteryClassInitializeDevice(&Mi, &E->Class);
    if (!NT_SUCCESS(St)) { E->Class = NULL; HwFree(E); GuardSet(0); return St; }
    E->Started = TRUE;
    Due.QuadPart = -10000000LL * POLL_SEC;
    KeSetTimerEx(&E->Timer, Due, POLL_SEC * 1000, &E->Dpc);
    PoRegisterPowerSettingCallback(E->Self, &kDispGuid, DispCb, E, &E->PwrCb);   /* при ошибке просто опрашиваем всегда */
    return STATUS_SUCCESS;
}
static VOID Stop(PEXT E)
{
    LARGE_INTEGER W;
    if (!E->Started) return;
    if (E->PwrCb) { PoUnregisterPowerSettingCallback(E->PwrCb); E->PwrCb = NULL; }
    E->Started = FALSE;
    KeCancelTimer(&E->Timer);
    KeFlushQueuedDpcs();
    W.QuadPart = -10 * 1000 * 20;
    while (E->WorkBusy) KeDelayExecutionThread(KernelMode, FALSE, &W);
    if (E->Class) { BatteryClassUnload(E->Class); E->Class = NULL; }
    HwFree(E);
}

/* ---------------- WDM ---------------- */
static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St = IoCreateDevice(Drv, sizeof(EXT), NULL, FILE_DEVICE_BATTERY, FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;
    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev; E->Pdo = Pdo; E->Tag = 1;
    ExInitializeFastMutex(&E->Lock);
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
static NTSTATUS Complete(PIRP Irp, NTSTATUS St) { Irp->IoStatus.Status = St; IoCompleteRequest(Irp, IO_NO_INCREMENT); return St; }
static NTSTATUS DispPnp(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    PIO_STACK_LOCATION Sp = IoGetCurrentIrpStackLocation(Irp);
    NTSTATUS St;
    switch (Sp->MinorFunction) {
    case IRP_MN_START_DEVICE:
        St = IoForwardIrpSynchronously(E->Lower, Irp) ? Irp->IoStatus.Status : STATUS_UNSUCCESSFUL;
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
    PEXT E = (PEXT)Dev->DeviceExtension;
    NTSTATUS St = STATUS_NOT_SUPPORTED;
    if (E->Class) St = BatteryClassIoctl(E->Class, Irp);
    if (St == STATUS_NOT_SUPPORTED) return Complete(Irp, St);
    return St;
}
static NTSTATUS DispCreateClose(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    Irp->IoStatus.Information = 0;
    return Complete(Irp, STATUS_SUCCESS);
}
static VOID Unload(PDRIVER_OBJECT Drv) { UNREFERENCED_PARAMETER(Drv); if (gReg.Buffer) ExFreePoolWithTag(gReg.Buffer, TAG_POOL); gReg.Buffer = NULL; }

NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    gReg.MaximumLength = Reg->Length + sizeof(WCHAR);
    gReg.Buffer = (PWCH)ExAllocatePool2(POOL_FLAG_PAGED, gReg.MaximumLength, TAG_POOL);
    if (gReg.Buffer) RtlCopyUnicodeString(&gReg, Reg);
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
