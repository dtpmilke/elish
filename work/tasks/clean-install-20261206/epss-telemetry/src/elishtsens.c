/*
 * elishtsens — температура TSENS Xiaomi Pad 5 Pro (elish) для Windows ARM64 (WDM, ROOT\ELISHTSENS).
 *
 * Два контроллера TSENS v2.4 (qcom,tsens24xx, live.dts:8002-8021):
 *   tsens0: SROT 0xC222000, TM 0xC263000 (gpuss-0 = ch 0x0f);
 *   tsens1: SROT 0xC223000, TM 0xC265000 (gpuss-1 = ch 0x08, ddr = ch 0x03).
 * Только чтение: никаких записей в регистры TSENS, прерываний и SCM (reinit делает TZ,
 * work\mimo\src-tsens.report.md). Формат: Sn_STATUS [11:0] — знаковый код 0.1 °C,
 * милли°C = code*100 (tsens2xxx.c:55-56, 73-83); бит21 VALID; TRDY бит3 — первый обход готов.
 * Значения пишутся в HKLM\SYSTEM\CurrentControlSet\Services\elishtsens\Readings:
 * DWORD на включённый сенсор (милли°C, со знаком), ValidMask (бит n = канал n: 0-15 tsens0,
 * 16-31 tsens1), Status ("ok"/"no-valid"/"not-ready"/"not-initialized").
 * Опрос TSENS раз в 2 с (work item на PASSIVE); параметры службы: OneShot=1 — «шаг 0»
 * (один опрос и стоп), Guard=1 — защита от цикла падений (как elishbat).
 *
 * Блок «температура → ограничение» (thermal-ctl2): при ThermCtl=1 elishtsens ПОЛНОСТЬЮ
 * заменяет elishepss (тот отключается службой, Start=4): раз в 1 с БЕЗУСЛОВНОЙ перезаписью
 * держит min(база, потолок) в EPSS_PERF_STATE (+0x320) — прошивка сбрасывает ступени при
 * включении кластеров (elishepss.c:6-8), поэтому «записал, если отличается» недостаточно.
 * База — elishepss\Parameters Silver/Gold/Prime (нет ключа → дефолты 16/13/12,
 * elishepss.c:30-32; 0xFFFFFFFF — домен не трогаем, elishepss.c:53). Потолок — ступени по
 * Tmax кластера: Silver 85/95 °C (НАШИ пороги: в DT cpufreq-trip для silver нет),
 * Gold/Prime 75/95 °C (DT cpufreq-1x-config 0x124f8 = 75, pop/gpu-trip 0x17318 = 95),
 * мин-частота при 110 °C. Порог 115 °C (0x1c138) — passive-trip зон *-usr (в DT trips
 * critical/hot НЕТ), возврат −5 °C. Температура принимается только −20..150 °C; ступень
 * вверх — подтверждение двумя проходами подряд, при быстром нагреве (≥ T2 сразу) —
 * прыжок сразу на нужную ступень (не по одной).
 * Защита от двух писателей: Start elishepss ≠ 4 → EPSS не трогаем, ThermState =
 * 0xFFFFFFFF («elishepss активен»); перед записью читаем PERF_STATE: чужое значение при
 * интервале <1 с с прошлой НАШЕЙ записи → счётчик ThermOverrides (Readings).
 * Владелец +0x320: ThermCtl=1 — только elishtsens; ThermCtl=0 — EPSS не трогается вовсе
 * (elishepss как есть). Журнал раз за проход (2 с) в Readings, без ZwFlushKey, вне замков:
 * ThermTmax (макс. температура кластеров, милли°C), ThermCap (глобальная ступень 0..3),
 * ThermState (Silver | Gold<<4 | Prime<<8; 0xFFFFFFFF = elishepss активен), ThermOverrides.
 * Таймер KTIMER+DPC→work не гасится при погашенном экране (как и раньше): тик 1 с —
 * удержание EPSS; чтение TSENS и журнал — каждый 2-й тик (раз в 2 с, как d4-tsens).
 *
 * thermal-ctl3 (исправление ложных ступеней): в StageUpdate отсутствовал case 0, поэтому
 * ступень 0 попадала в default (ветку 3→2) и на холодном CPU сразу становилась 2 —
 * отсюда Cap=2/State=0x222 при 36-48 °C и цикл 0→2→1→0 каждые 3 прохода (6 с). Case 0
 * восстановлен. Big-маска исправлена на 0x7f80 (cpu-1-0..7, без gpuss-0). В Readings
 * добавлена диагностика StageT_/StageRaw_/StageSrc_ (Silver/Gold/Prime): температура,
 * из которой считался Stage, StageRaw и канал-источник максимума.
 */
#include <ntddk.h>

#define TAG_POOL      'stse'
#define POLL_SEC      2       /* чтение TSENS и журнал (как d4-tsens) */
#define TICK_SEC      1       /* тик удержания EPSS при ThermCtl=1 (как elishepss.c:122-123) */
#define MAP_SZ        0x1000
#define NCH           16

#define TSENS0_SROT   0xC222000ull
#define TM0_BASE      0xC263000ull
#define TSENS1_SROT   0xC223000ull
#define TM1_BASE      0xC265000ull

/* EPSS (qcom,cpufreq-hw-epss, live.dts:350-361): enable +0x0, LUT +0x100 (шаг 4),
   perf state +0x320 (qcom-cpufreq-hw.c:110-119 cpufreq_qcom_epss_std_offsets;
   elishepss.c:15-17). Домены: Silver 0x18591000, Gold 0x18592000, Prime 0x18593000
   (elishepss.c:29-33, EpssPerfDxe.c:26-30). */
#define EPSS_PHYS0    0x18591000ull
#define EPSS_PHYS1    0x18592000ull
#define EPSS_PHYS2    0x18593000ull
#define EPSS_ENABLE   0x000
#define EPSS_LUT      0x100
#define EPSS_PERF     0x320
#define EPSS_LUT_MAX  40
#define EPSS_LUT_ROW  4

/* защита от двух писателей (thermal-ctl2): elishepss должен быть отключён службой */
#define ELISHEPSS_START_DISABLED  4u      /* SERVICE_DISABLED: только тогда +0x320 наш */
#define THERMSTATE_EPSS_ACTIVE    0xFFFFFFFFu   /* ThermState: «elishepss активен» */

/* кластерные маски каналов tsens0 (live.dts): silver cpu-0-0..3 = ch1..4 (0x1e),
   big (gold+prime) cpu-1-0..7 = ch7..14 (0x7f80). gpuss-0 (ch15) в big НЕ входит:
   это GPU-канал, а не CPU big-кластер (thermal-ctl3; было 0xff00 — ch8..15). */
#define CLS_SILVER_MASK   0x1eu
#define CLS_BIG_MASK      0x7f80u

/* пороги ступеней (милли°C) и гистерезис; в DT trips critical/hot НЕТ (все passive),
   115 °C = passive-trip 0x1c138; пороги silver 85/95 — НАШИ (не DT) */
#define T1_SILVER   85000L    /* НАШ порог (не DT): cpufreq-trip для silver в DT нет */
#define T2_SILVER   95000L    /* НАШ порог (не DT) */
#define T1_BIG      75000L    /* DT cpufreq-1x-config 0x124f8 = 75 °C (live.dts:1209-1214) */
#define T2_BIG      95000L    /* второй DT-уровень pop/gpu-trip 0x17318 = 95 °C (live.dts:1017) */
#define T_CRIT     115000L    /* DT passive-trip 0x1c138 = 115 °C (live.dts:563-566);
                                 имя «CRIT» историческое — critical/hot в DT нет */
#define T_MINFREQ  (T_CRIT - 5000L)   /* наша метка «мин-частота»: 110 °C = DT isolate-trip */
#define T_HYST      5000L     /* возврат −5 °C (DT hysteresis 0x1388 = 5000, live.dts:1211) */
/* правдоподобие температуры (thermal-ctl2): только −20..150 °C участвует в ступенях */
#define T_MIN_VALID (-20000L)
#define T_MAX_VALID 150000L

/* регистры (tsens2xxx.c:15-72 = mainline tsens-v2.c:11-27) */
#define REG_CTRL      0x4       /* SROT: бит0 TSENS_EN, биты 3..18 маска сенсоров */
#define REG_TRDY      0xe4      /* TM: бит3 «first round complete» (Xiaomi) */
#define REG_SN        0xa0      /* TM+0xa0+4n: Sn_STATUS */
#define TSENS_EN_BIT  (1u << 0)
#define SENSOR_SHIFT  3
#define SENSOR_MASK   0xffffu
#define TRDY_BIT      (1u << 3)
#define SN_VALID_BIT  (1u << 21)
#define SN_CODE_MASK  0xfffu
#define SN_SIGN_BIT   0x800u

/* имена каналов — thermal-zones live.dts:430-1010 (без -usr): tsens0 = phandle 0x19, tsens1 = 0x1a */
static const WCHAR *const kName[2][NCH] = {
    { L"aoss0", L"cpu-0-0", L"cpu-0-1", L"cpu-0-2", L"cpu-0-3", L"cpuss-0", L"cpuss-1",
      L"cpu-1-0", L"cpu-1-1", L"cpu-1-2", L"cpu-1-3", L"cpu-1-4", L"cpu-1-5", L"cpu-1-6",
      L"cpu-1-7", L"gpuss-0" },
    { L"aoss-1", L"cwlan", L"video", L"ddr", L"q6-hvx", L"camera", L"cmpss", L"npu",
      L"gpuss-1", L"ts1-ch09", L"ts1-ch0a", L"ts1-ch0b", L"ts1-ch0c", L"ts1-ch0d",
      L"ts1-ch0e", L"ts1-ch0f" }
};

typedef struct {
    PUCHAR  Srot, Tm;
    BOOLEAN Online;   /* TSENS_EN = 1 */
    BOOLEAN Ready;    /* TRDY бит3 */
    ULONG   Mask;     /* включённые сенсоры: бит n = канал n */
} TCTRL;

typedef struct {
    PDEVICE_OBJECT Self, Lower, Pdo;
    TCTRL          Tc[2];
    HANDLE         RdKey;
    KTIMER         Timer;
    KDPC           Dpc;
    PIO_WORKITEM   Work;
    volatile LONG  WorkBusy;
    ULONG          GoodPolls;
    BOOLEAN        Started, OneShot;
    /* thermal-ctl */
    ULONG          ThermCtl;            /* 0 = только чтение; 1 = полная замена elishepss */
    LONG           TmaxS, TmaxB;        /* максимумы кластеров за проход, милли°C */
    BOOLEAN        TvalidS, TvalidB;
    ULONG          Stage[3];            /* ступень домена 0..3: Silver, Gold, Prime */
    PUCHAR         Epss[3];             /* окна EPSS (только при ThermCtl=1) */
    ULONG          Base[3];             /* базовая ступень из elishepss\Parameters */
    ULONG          Levels[3];           /* ступеней в LUT */
    /* thermal-ctl2: удержание EPSS и защита от двух писателей */
    ULONG          Tick;                /* счётчик тиков 1 с (TSENS/журнал — каждый 2-й) */
    ULONG          UpPend[3];           /* подтверждение ступени вверх (2 прохода подряд) */
    ULONG          LastWr[3];           /* прошлое НАШЕ значение PERF_STATE */
    ULONGLONG      LastWrT[3];          /* момент прошлой нашей записи (KeQueryInterruptTime) */
    ULONG          ThermOvr;            /* счётчик ThermOverrides: чужая запись в +0x320 */
    BOOLEAN        EpssBlocked;         /* elishepss Start ≠ 4 — EPSS не трогаем */
} EXT, *PEXT;

DRIVER_INITIALIZE DriverEntry;
static UNICODE_STRING gReg;

/* ---------------- реестр ---------------- */
static ULONG RegGetDword(const WCHAR *Name)   /* запрос DWORD из ключа службы */
{
    RTL_QUERY_REGISTRY_TABLE Q[2];
    ULONG V = 0, Def = 0;
    RtlZeroMemory(Q, sizeof(Q));
    Q[0].Flags = RTL_QUERY_REGISTRY_DIRECT | RTL_QUERY_REGISTRY_TYPECHECK;
    Q[0].Name = (PWSTR)Name; Q[0].EntryContext = &V;
    Q[0].DefaultType = (REG_DWORD << RTL_QUERY_REGISTRY_TYPECHECK_SHIFT) | REG_DWORD;
    Q[0].DefaultData = &Def; Q[0].DefaultLength = sizeof(ULONG);
    if (!gReg.Buffer || !NT_SUCCESS(RtlQueryRegistryValues(RTL_REGISTRY_ABSOLUTE, gReg.Buffer, Q, NULL, NULL))) return 0;
    return V;
}

/* базовые ступени elishepss (тот же источник конфигурации, что у elishepss.c:66-88);
   Def — значение при отсутствии ключа (дефолты 16/13/12 — elishepss.c:30-32) */
static ULONG RegGetDwordPath(const WCHAR *Path, const WCHAR *Name, ULONG Def)
{
    RTL_QUERY_REGISTRY_TABLE Q[2];
    ULONG V = Def;
    RtlZeroMemory(Q, sizeof(Q));
    Q[0].Flags = RTL_QUERY_REGISTRY_DIRECT | RTL_QUERY_REGISTRY_TYPECHECK;
    Q[0].Name = (PWSTR)Name; Q[0].EntryContext = &V;
    Q[0].DefaultType = (REG_DWORD << RTL_QUERY_REGISTRY_TYPECHECK_SHIFT) | REG_DWORD;
    Q[0].DefaultData = &Def; Q[0].DefaultLength = sizeof(ULONG);
    if (!NT_SUCCESS(RtlQueryRegistryValues(RTL_REGISTRY_ABSOLUTE, (PWSTR)Path, Q, NULL, NULL))) return Def;
    return V;
}

/* Защита от цикла падений: Guard=1 пишется до чтения железа и снимается после 3 удачных опросов.
   Если при старте Guard уже 1 — прошлый запуск уронил систему, устройство не стартует (сброс: Guard=0). */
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

static VOID WriteDword(HANDLE H, const WCHAR *Name, ULONG V)
{
    UNICODE_STRING N;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_DWORD, &V, sizeof(V));
}
static VOID WriteSz(HANDLE H, const WCHAR *Name, const WCHAR *Val)
{
    UNICODE_STRING N, S;
    RtlInitUnicodeString(&N, Name);
    RtlInitUnicodeString(&S, Val);
    ZwSetValueKey(H, &N, 0, REG_SZ, S.Buffer, S.Length + sizeof(WCHAR));
}

/* ---------------- железо (только чтение) ---------------- */
static PUCHAR MapWin(ULONG64 Pa)
{
    PHYSICAL_ADDRESS P;
    P.QuadPart = (LONGLONG)Pa;
    return (PUCHAR)MmMapIoSpaceEx(P, MAP_SZ, PAGE_READONLY | PAGE_NOCACHE);
}
static PUCHAR MapWinRw(ULONG64 Pa)   /* EPSS: запись perf state (как elishepss.c:111) */
{
    PHYSICAL_ADDRESS P;
    P.QuadPart = (LONGLONG)Pa;
    return (PUCHAR)MmMapIoSpaceEx(P, MAP_SZ, PAGE_READWRITE | PAGE_NOCACHE);
}
static ULONG Rd32(PUCHAR Base, ULONG Off)
{
    return *(volatile ULONG *)(Base + Off);
}
static ULONG EpssRd32(PUCHAR Base, ULONG Off)   /* как READ_REGISTER_ULONG у elishepss */
{
    return READ_REGISTER_ULONG((PULONG)(Base + Off));
}
static VOID EpssWr32(PUCHAR Base, ULONG Off, ULONG V)   /* как WRITE_REGISTER_ULONG у elishepss */
{
    WRITE_REGISTER_ULONG((PULONG)(Base + Off), V);
}
static ULONG EpssLevels(PUCHAR Va)   /* ступеней в LUT до повтора L_VAL (elishepss.c:37-46) */
{
    ULONG i, prev = 0;
    for (i = 0; i < EPSS_LUT_MAX; i++) {
        ULONG lval = EpssRd32(Va, EPSS_LUT + EPSS_LUT_ROW * i) & 0xFF;
        if (i > 0 && lval == prev) break;
        prev = lval;
    }
    return i;
}
static LONG CodeToMilli(ULONG Code)   /* 12 бит со знаком (0x800), деци°C → милли°C */
{
    LONG C = (LONG)(Code & SN_CODE_MASK);
    if (C & SN_SIGN_BIT) C |= ~(LONG)SN_CODE_MASK;
    return C * 100;
}
static VOID HwFree(PEXT E)
{
    int t, d;
    for (t = 0; t < 2; t++) {
        if (E->Tc[t].Srot) { MmUnmapIoSpace(E->Tc[t].Srot, MAP_SZ); E->Tc[t].Srot = NULL; }
        if (E->Tc[t].Tm)   { MmUnmapIoSpace(E->Tc[t].Tm, MAP_SZ);   E->Tc[t].Tm = NULL; }
    }
    for (d = 0; d < 3; d++) {
        if (E->Epss[d]) { MmUnmapIoSpace(E->Epss[d], MAP_SZ); E->Epss[d] = NULL; }
    }
}

/* ---------------- опрос ---------------- */
/* Целевая ступень по порогам входа (без гистерезиса). */
static ULONG StageRaw(LONG T, LONG T1, LONG T2)
{
    if (T >= T_MINFREQ) return 3;
    if (T >= T2) return 2;
    if (T >= T1) return 1;
    return 0;
}
/* Ступень потолка по температуре с гистерезисом (возврат −T_HYST).
   0 = нет потолка, 1 = 2/3 базы, 2 = база/2, 3 = минимальная ступень LUT.
   Вверх: ≥ T2 сразу — прыжок на нужную ступень (не по одной); T1..T2 — подтверждение
   двумя проходами подряд (*Pend=1 на первом, применяем на втором). Вниз — по одной
   ступени, только ниже порога−T_HYST (как в thermal-ctl). Возвращает StageRaw этого
   прохода — ровно то значение, по которому принималось решение (для диагностики). */
static ULONG StageUpdate(ULONG *St, ULONG *Pend, LONG T, LONG T1, LONG T2)
{
    ULONG raw = StageRaw(T, T1, T2);
    if (raw > *St) {
        if (raw >= 2) {              /* быстрый нагрев: сразу на нужную ступень */
            *St = raw;
            *Pend = 0;
        } else if (*Pend == 1) {     /* второй проход подряд — подтверждено */
            *St = 1;
            *Pend = 0;
        } else {
            *Pend = 1;               /* первый проход — ждём подтверждения */
        }
        return raw;
    }
    *Pend = 0;                       /* вверх не идём — цепочка подтверждения сброшена */
    switch (*St) {
    case 0:
        /* thermal-ctl3: ступени нет — снижать нечего. Без этого case 0 попадал
           в default (ветку 3→2) и на холодном CPU ставил *St=2: ложный Cap=2
           при 36-48 °C, далее 2→1→0 и повтор — цикл ~6 с. */
        break;
    case 1:
        if (T < T1 - T_HYST) *St = 0;
        break;
    case 2:
        if (T < T2 - T_HYST) *St = 1;
        break;
    case 3:   /* минимальная частота */
        if (T < T_MINFREQ - T_HYST) *St = 2;
        break;
    default:  /* вне 0..3 — состояние не трогаем */
        break;
    }
    return raw;
}
static ULONG CapIndex(ULONG Stage, ULONG Base)
{
    switch (Stage) {
    case 1:  return Base - Base / 3;
    case 2:  return Base / 2;
    case 3:  return 0;
    default: return Base;
    }
}

/* Start службы elishepss: 4 = SERVICE_DISABLED — только тогда наш писатель единственный.
   Нет ключа/не читается → не 4 → EPSS не трогаем (безопасный дефолт). */
static ULONG EpssStartVal(void)
{
    static const WCHAR path[] = L"\\Registry\\Machine\\SYSTEM\\CurrentControlSet\\Services\\elishepss";
    return RegGetDwordPath(path, L"Start", 0xFFFFFFFF);
}

/* Удержание EPSS при ThermCtl=1 (полная замена elishepss): min(база, потолок) в +0x320
   каждую секунду БЕЗУСЛОВНОЙ записью (прошивка сбрасывает ступени при включении
   кластеров — elishepss.c:6-8). Контроль двух писателей: Start elishepss ≠ 4 — не пишем;
   перед записью читаем PERF_STATE, чужое значение при интервале <1 с с прошлой нашей
   записи → ThermOverrides++. */
static VOID EpssRewrite(PEXT E)
{
    int d;
    ULONGLONG now;
    if (!E->ThermCtl) return;
    if (EpssStartVal() != ELISHEPSS_START_DISABLED) {
        E->EpssBlocked = TRUE;      /* elishepss активен — +0x320 не наш */
        return;
    }
    E->EpssBlocked = FALSE;
    now = KeQueryInterruptTime();
    for (d = 0; d < 3; d++) {
        ULONG cap;
        if (!E->Epss[d] || E->Base[d] == 0xFFFFFFFF || E->Levels[d] == 0) continue;
        cap = CapIndex(E->Stage[d], E->Base[d]);   /* min(база, потолок) по построению */
        if (cap >= E->Levels[d]) cap = E->Levels[d] - 1;
        if (E->LastWrT[d] != 0) {
            ULONG cur = EpssRd32(E->Epss[d], EPSS_PERF);
            if (cur != E->LastWr[d] && (now - E->LastWrT[d]) < 10000000ull)   /* <1 с */
                WriteDword(E->RdKey, L"ThermOverrides", ++E->ThermOvr);
        }
        EpssWr32(E->Epss[d], EPSS_PERF, cap);      /* безусловная перезапись */
        E->LastWr[d] = cap;
        E->LastWrT[d] = now;
    }
}

/* Один проход: DWORD на каждый включённый сенсор + ValidMask + Status (всё в Readings),
   максимумы кластеров → ступени → журнал ThermTmax/ThermCap/ThermState/ThermOverrides.
   Запись в EPSS — отдельно, каждый тик (EpssRewrite). Возвращает AnyValid. */
static BOOLEAN DoPoll(PEXT E)
{
    ULONG t, ch, n, code, vm = 0;
    BOOLEAN AnyValid = FALSE, AnyReady = FALSE;
    LONG ts = -273000, tb = -273000, gmax;
    ULONG gstate;
    BOOLEAN vs = FALSE, vb = FALSE;
    LONG cs = -1, cb = -1;                        /* канал-источник максимума (tsens0) */
    ULONG rawS = 0xFFFFFFFFu, rawB = 0xFFFFFFFFu; /* StageRaw прохода; 0xFFFFFFFF = нет данных */
    for (t = 0; t < 2; t++) {
        TCTRL *T = &E->Tc[t];
        if (!T->Online) continue;
        T->Ready = (Rd32(T->Tm, REG_TRDY) & TRDY_BIT) != 0;   /* Xiaomi: TRDY перед чтением */
        if (!T->Ready) continue;
        AnyReady = TRUE;
        for (ch = 0; ch < NCH; ch++) {
            BOOLEAN Valid = FALSE;
            LONG milli;
            if (!(T->Mask & (1u << ch))) continue;            /* только включённые CTRL */
            code = 0;
            for (n = 0; n < 3; n++) {                          /* до 3 перечитываний */
                code = Rd32(T->Tm, REG_SN + 4 * ch);
                if (code & SN_VALID_BIT) { Valid = TRUE; break; }
            }
            milli = CodeToMilli(code);
            WriteDword(E->RdKey, kName[t][ch], (ULONG)milli);
            if (Valid) {
                vm |= 1u << (ch + NCH * t); AnyValid = TRUE;
                /* правдоподобие: в ступени/ThermTmax берём только −20..150 °C;
                   сырые DWORD каналов и ValidMask — как есть (диагностика) */
                if (milli < T_MIN_VALID || milli > T_MAX_VALID) continue;
                /* максимумы кластеров tsens0: silver cpu-0-0..3, big cpu-1-0..7 */
                if (t == 0 && (CLS_SILVER_MASK & (1u << ch))) {
                    if (!vs || milli > ts) { ts = milli; cs = (LONG)ch; }
                    vs = TRUE;
                }
                if (t == 0 && (CLS_BIG_MASK & (1u << ch))) {
                    if (!vb || milli > tb) { tb = milli; cb = (LONG)ch; }
                    vb = TRUE;
                }
            }
        }
    }
    WriteDword(E->RdKey, L"ValidMask", vm);
    WriteSz(E->RdKey, L"Status", AnyValid ? L"ok" : (AnyReady ? L"no-valid" : L"not-ready"));
    E->TmaxS = ts; E->TmaxB = tb; E->TvalidS = vs; E->TvalidB = vb;

    /* ступени: без валидной температуры состояние не меняем (нет данных о нагреве) */
    if (vs) rawS = StageUpdate(&E->Stage[0], &E->UpPend[0], ts, T1_SILVER, T2_SILVER);
    if (vb) {
        rawB = StageUpdate(&E->Stage[1], &E->UpPend[1], tb, T1_BIG, T2_BIG);
        E->Stage[2] = E->Stage[1];   /* gold и prime греются одним кластером (DT cpu-1-*) */
    }

    /* диагностика thermal-ctl3: что именно пошло в Stage и от какого канала.
       Пишем раз в проход (2 с), как остальной журнал, без ZwFlushKey.
       StageT — милли°C (0 = нет валидных данных), StageRaw — 0..3
       (0xFFFFFFFF = нет данных), StageSrc — индекс канала tsens0 0..15
       (0xFFFFFFFF = нет данных). Gold/Prime идут от одного big-кластера. */
    WriteDword(E->RdKey, L"StageT_Silver",   vs ? (ULONG)ts : 0);
    WriteDword(E->RdKey, L"StageT_Gold",     vb ? (ULONG)tb : 0);
    WriteDword(E->RdKey, L"StageT_Prime",    vb ? (ULONG)tb : 0);
    WriteDword(E->RdKey, L"StageRaw_Silver", rawS);
    WriteDword(E->RdKey, L"StageRaw_Gold",   rawB);
    WriteDword(E->RdKey, L"StageRaw_Prime",  rawB);
    WriteDword(E->RdKey, L"StageSrc_Silver", vs ? (ULONG)cs : 0xFFFFFFFFu);
    WriteDword(E->RdKey, L"StageSrc_Gold",   vb ? (ULONG)cb : 0xFFFFFFFFu);
    WriteDword(E->RdKey, L"StageSrc_Prime",  vb ? (ULONG)cb : 0xFFFFFFFFu);

    /* журнал раз за проход, без ZwFlushKey; EPSS пишет EpssRewrite (каждый тик) */
    gmax = -273000;
    if (vs && ts > gmax) gmax = ts;
    if (vb && tb > gmax) gmax = tb;
    if (!vs && !vb) gmax = 0;   /* нет валидных данных за проход */
    gstate = E->Stage[0] > E->Stage[1] ? E->Stage[0] : E->Stage[1];
    if (E->Stage[2] > gstate) gstate = E->Stage[2];
    WriteDword(E->RdKey, L"ThermTmax", (ULONG)gmax);
    WriteDword(E->RdKey, L"ThermCap", gstate);
    if (E->ThermCtl && E->EpssBlocked)
        WriteDword(E->RdKey, L"ThermState", THERMSTATE_EPSS_ACTIVE);   /* elishepss активен */
    else
        WriteDword(E->RdKey, L"ThermState", E->Stage[0] | (E->Stage[1] << 4) | (E->Stage[2] << 8));
    WriteDword(E->RdKey, L"ThermOverrides", E->ThermOvr);
    if (E->ThermCtl) {
        static const WCHAR *const indexName[3] = {L"EpssIndexSilver", L"EpssIndexGold", L"EpssIndexPrime"};
        static const WCHAR *const targetName[3] = {L"EpssTargetKHzSilver", L"EpssTargetKHzGold", L"EpssTargetKHzPrime"};
        ULONG d;
        for (d = 0; d < 3; d++) {
            ULONG index = 0xFFFFFFFFu;
            ULONG targetKHz = 0;
            if (E->Epss[d] && E->Levels[d]) {
                index = EpssRd32(E->Epss[d], EPSS_PERF) & 0xFFu;
                if (index < E->Levels[d]) {
                    ULONG row = EpssRd32(E->Epss[d], EPSS_LUT + EPSS_LUT_ROW * index);
                    targetKHz = (row & 0xFFu) * 19200u;
                }
            }
            WriteDword(E->RdKey, indexName[d], index);
            WriteDword(E->RdKey, targetName[d], targetKHz);
        }
    }
    return AnyValid;
}

static VOID PollWork(PDEVICE_OBJECT Dev, PVOID Ctx)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(Dev);
    if (E->Started) {                                        /* остановлен — железо не трогаем */
        if (E->ThermCtl) {
            EpssRewrite(E);                                  /* удержание EPSS каждый тик (1 с) */
            if (++E->Tick & 1) {                             /* TSENS/журнал — каждый 2-й тик */
                InterlockedExchange(&E->WorkBusy, 0);
                return;
            }
        }
        if (DoPoll(E) && E->GoodPolls < 3 && ++E->GoodPolls == 3) GuardSet(0);
    }
    InterlockedExchange(&E->WorkBusy, 0);
}
static VOID PollDpc(PKDPC Dpc, PVOID Ctx, PVOID A1, PVOID A2)
{
    PEXT E = (PEXT)Ctx;
    UNREFERENCED_PARAMETER(Dpc); UNREFERENCED_PARAMETER(A1); UNREFERENCED_PARAMETER(A2);
    if (InterlockedCompareExchange(&E->WorkBusy, 1, 0) != 0) return;   /* work уже идёт */
    if (!E->Started) { InterlockedExchange(&E->WorkBusy, 0); return; } /* Stop: не ставим work */
    IoQueueWorkItem(E->Work, PollWork, DelayedWorkQueue, E);
}

/* ---------------- старт/стоп ---------------- */
/* EPSS (только при ThermCtl=1): три домена, базовые ступени — из elishepss\Parameters
   (тот же конфиг, что читает elishepss.c:66-88; нет ключа → дефолты 16/13/12,
   elishepss.c:30-32). Домен без включённого ENABLE или с базой 0xFFFFFFFF не трогаем
   (как elishepss.c:53,113); базу жмём к числу ступеней LUT (elishepss.c:117). */
static VOID EpssInit(PEXT E)
{
    static const ULONGLONG phys[3] = { EPSS_PHYS0, EPSS_PHYS1, EPSS_PHYS2 };
    static const WCHAR *const nm[3] = { L"Silver", L"Gold", L"Prime" };
    static const ULONG def[3] = { 16, 13, 12 };   /* elishepss.c:30-32 */
    static const WCHAR path[] = L"\\Registry\\Machine\\SYSTEM\\CurrentControlSet\\Services\\elishepss\\Parameters";
    int d;
    for (d = 0; d < 3; d++) {
        E->Epss[d] = MapWinRw(phys[d]);
        if (!E->Epss[d]) continue;
        if ((EpssRd32(E->Epss[d], EPSS_ENABLE) & 1) == 0) {   /* домен не включён прошивкой */
            MmUnmapIoSpace(E->Epss[d], MAP_SZ);
            E->Epss[d] = NULL;
            continue;
        }
        E->Levels[d] = EpssLevels(E->Epss[d]);
        E->Base[d] = RegGetDwordPath(path, nm[d], def[d]);
        if (E->Base[d] != 0xFFFFFFFF && E->Levels[d] != 0 && E->Base[d] >= E->Levels[d])
            E->Base[d] = E->Levels[d] - 1;
    }
}

static NTSTATUS Start(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;
    UNICODE_STRING Rd = RTL_CONSTANT_STRING(L"Readings");
    LARGE_INTEGER Due;
    HANDLE Sv = NULL;
    NTSTATUS St;
    int i;

    if (RegGetDword(L"Guard")) return STATUS_DEVICE_CONFIGURATION_ERROR;
    GuardSet(1);
    E->Tc[0].Srot = MapWin(TSENS0_SROT); E->Tc[0].Tm = MapWin(TM0_BASE);
    E->Tc[1].Srot = MapWin(TSENS1_SROT); E->Tc[1].Tm = MapWin(TM1_BASE);
    if (!E->Tc[0].Srot || !E->Tc[0].Tm || !E->Tc[1].Srot || !E->Tc[1].Tm) {
        HwFree(E); GuardSet(0);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    /* при старте: SROT+0x4 (TSENS_EN, маска сенсоров) и TM+0xe4 TRDY; TM читаем только при Online */
    for (i = 0; i < 2; i++) {
        ULONG Ctl = Rd32(E->Tc[i].Srot, REG_CTRL);
        E->Tc[i].Online = (Ctl & TSENS_EN_BIT) != 0;
        E->Tc[i].Mask = (Ctl >> SENSOR_SHIFT) & SENSOR_MASK;
        E->Tc[i].Ready = E->Tc[i].Online && (Rd32(E->Tc[i].Tm, REG_TRDY) & TRDY_BIT) != 0;
    }

    /* подключный ключ Readings */
    if (!gReg.Buffer) { HwFree(E); GuardSet(0); return STATUS_INVALID_PARAMETER; }
    InitializeObjectAttributes(&Oa, &gReg, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    St = ZwOpenKey(&Sv, KEY_CREATE_SUB_KEY, &Oa);
    if (NT_SUCCESS(St)) {
        InitializeObjectAttributes(&Oa, &Rd, OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, Sv, NULL);
        St = ZwCreateKey(&E->RdKey, KEY_SET_VALUE, &Oa, 0, NULL, REG_OPTION_NON_VOLATILE, NULL);
        ZwClose(Sv);
    }
    if (!NT_SUCCESS(St)) { HwFree(E); GuardSet(0); return St; }

    E->OneShot = RegGetDword(L"OneShot") != 0;
    E->ThermCtl = RegGetDword(L"ThermCtl");
    if (E->ThermCtl) EpssInit(E);   /* ThermCtl=0: EPSS не трогаем вообще */

    if (!E->Tc[0].Online && !E->Tc[1].Online) {
        /* TSENS_EN=0: без чтения TM, без таймера — честно «not-initialized» (SCM-reinit не делаем) */
        WriteDword(E->RdKey, L"ValidMask", 0);
        WriteSz(E->RdKey, L"Status", L"not-initialized");
        ZwClose(E->RdKey); E->RdKey = NULL;
        HwFree(E);
        GuardSet(0);
        return STATUS_SUCCESS;
    }

    if (E->ThermCtl) EpssRewrite(E);   /* первое удержание (как EpssApply в elishepss.c:119) */
    DoPoll(E);
    if (E->OneShot) {
        /* «шаг 0»: один опрос, таймер не запускаем */
        GuardSet(0);
        E->Started = TRUE;
        return STATUS_SUCCESS;
    }
    E->Started = TRUE;
    {
        ULONG period = E->ThermCtl ? TICK_SEC : POLL_SEC;   /* удержание 1 с, TSENS 2 с */
        Due.QuadPart = -10000000LL * period;
        KeSetTimerEx(&E->Timer, Due, period * 1000, &E->Dpc);
    }
    return STATUS_SUCCESS;
}
static VOID Stop(PEXT E)
{
    LARGE_INTEGER W;
    if (!E->Started) return;
    E->Started = FALSE;
    KeCancelTimer(&E->Timer);
    KeFlushQueuedDpcs();
    W.QuadPart = -10 * 1000 * 20;
    while (E->WorkBusy) KeDelayExecutionThread(KernelMode, FALSE, &W);
    HwFree(E);
    if (E->RdKey) { ZwClose(E->RdKey); E->RdKey = NULL; }
}

/* ---------------- WDM ---------------- */
static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St = IoCreateDevice(Drv, sizeof(EXT), NULL, FILE_DEVICE_UNKNOWN, FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;
    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev; E->Pdo = Pdo;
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
    UNREFERENCED_PARAMETER(Dev);
    return Complete(Irp, STATUS_INVALID_DEVICE_REQUEST);   /* IOCTL нет — только реестр */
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
