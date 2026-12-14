/*
 * elishobs — read-only observer for SM8250 (Xiaomi Pad 5 Pro, "elish")
 * Windows ARM64, WDM, root-enumerated ROOT\ELISHOBS.
 *
 * Purpose: take ONE safe snapshot of the platform data needed by the future
 * clean PEP (project work\deepseek\*-design-clean-pep.answer.md, S0 observer):
 *
 *   1. cmd-db      0x80860000 / 0x20000   (reserved-memory; Linux cmd-db.c)
 *   2. Apps RSC    0x18220000 (drv-id 2)  (Linux rpmh-rsc.c, TCS offset 0xD00)
 *   3. PDC         0xB220000  / 0x1000    (Linux qcom-pdc.c: enable + IRQ_i_CFG)
 *   4. AOSS QMP    0xC300000  / 0x1000    (Linux qcom_aoss.c: msgram header)
 *
 * STRICTLY READ-ONLY.  The only MMIO primitives used are READ_REGISTER_*;
 * there is no WRITE_REGISTER_* and no pointer store to any mapped window.
 * Every window is explicitly in the allowlist below, with its source.
 *
 * Deliberately NOT touched:
 *   0xB490000 / 0xB290000  — PDC/GMU/XBL region; reading it gave WHEA 0x124
 *                            (docs\SETUP-LOG.md:285-286,
 *                             docs\memory\project-elish-mu-silicium.md:151,
 *                             work\deepseek\20261106-154510-crutch-inventory.answer.md:160).
 *   0x18200000 / 0x18210000 — other RSC DRVs, owned by other firmware/users.
 *   0x17C000F0              — PDC GIC-SPI config block, not needed for a snapshot.
 *   qcpep context           — user-mode/kd task, not MMIO.
 *
 * Safety model:
 *   - Guard=1 is written (with ZwFlushKey) before the first MMIO read and
 *     cleared after the one-shot snapshot.  If the box bugchecks, the next
 *     start sees Guard=1 and refuses to touch MMIO (Code 10, 0xC0000182).
 *   - OneShot=1 by default: exactly one snapshot at Start, no timer, no DPC,
 *     no work item, no IOCTL, no MmMapIoSpace of anything outside the table.
 *   - cmd-db is mapped only if 0x80860000..+0x20000 is covered by
 *     MmGetPhysicalMemoryRanges() (Windows RAM map).  If it is not, we return
 *     a code instead of gambling on an unmapped/reserved window.
 *   - The RSC register layout is selected only after reading the RSC version
 *     at +0x00 (v2.7 vs v3.0); an unknown major version stops all TCS reads.
 *   - PDC: only ID/version words, the five IRQ_ENABLE banks (pins 0..159) and
 *     IRQ_i_CFG for nine known wake pins are read.  No status/clear/write.
 *   - AOSS: only the 0x40-byte QMP header and (if magic/version are sane) the
 *     64-byte mailbox at the firmware-provided offset, bounds-checked.
 *
 * Results go to HKLM\SYSTEM\CurrentControlSet\Services\elishobs\Snap\*.
 * Snapshot values are written WITHOUT ZwFlushKey (task requirement); only
 * Guard is flushed.  Errors are our own codes (0xE00000xx), not NTSTATUS.
 */

#include <ntddk.h>

#define OBS_TAG           0x73626F6Cul   /* 'lobs' */

#define SNAP_SUBKEY       L"Snap"

/* ---------------- allowlist: physical windows ---------------- */
/* cmd-db: live.dts:39945-39950 (reserved-memory@80860000, qcom,cmd-db) */
#define PA_CMDDB          0x80860000ull
#define SZ_CMDDB          0x20000ul
/* Apps RSC DRV2: live.dts:5868-5877 (reg 0x18220000, drv-id 2, tcs-offset 0xD00) */
#define PA_RSC            0x18220000ull
#define SZ_RSC            0x3000ul
/* PDC: live.dts:3627-3634 (0xb220000/0x30000 + 0x17c000f0/0x60) */
#define PA_PDC            0xB220000ull
#define SZ_PDC            0x1000ul
/* AOP QMP msgram: live.dts:7196-7208 (qcom,qmp-aop@c300000, reg 0xc300000/0x1000) */
#define PA_AOSS           0xC300000ull
#define SZ_AOSS           0x1000ul

/* ---------------- cmd-db format (Linux drivers/soc/qcom/cmd-db.c) -------- */
#define CMDDB_HDR_SZ      0x90ul        /* 4+4+8*16+4+4, data[] follows */
#define CMDDB_SLV_N       8
#define CMDDB_SLV_SZ      16
#define CMDDB_ENT_SZ      24
#define CMDDB_MAX_ENT     512
#define CMDDB_MAGIC       0x0C0330DBul  /* bytes db 30 03 0c */
#define CMDDB_TBL_MAGIC   0x444D4345ul  /* 'ECMD' */

/* ---------------- rpmh-rsc (Linux drivers/soc/qcom/rpmh-rsc.c) ---------- */
#define RSC_DRV_ID_REG    0x00          /* RSC_DRV_ID: major<<16 | minor<<8 */
#define RSC_DRV_IRQ_EN    0x00
#define RSC_DRV_IRQ_ST    0x04
#define RSC_DRV_WAIT      0x10          /* v2.7 */
#define RSC_DRV_CTL       0x14          /* v2.7 */
#define RSC_DRV_STATUS    0x18          /* v2.7 */
#define RSC_DRV_CMD_EN    0x1C          /* v2.7 */
#define RSC_DRV_WAIT_V3   0x20
#define RSC_DRV_CTL_V3    0x24
#define RSC_DRV_STATUS_V3 0x28
#define RSC_DRV_CMD_EN_V3 0x2C
#define RSC_TCS_OFF       0xD00ul       /* live.dts qcom,tcs-offset */
#define RSC_TCS_STRIDE    0x2A0ul       /* rpmh_rsc_reg_offset_ver_*[TCS_OFFSET]=672 */
#define RSC_TCS_N         9             /* 2 ACTIVE + 3 SLEEP + 3 WAKE + 1 CONTROL */
#define RSC_TCS_TYPES     2,2,0,0,0,1,1,1,3
#define TCS_AMC_ENABLE    (1ul << 16)
#define TCS_AMC_TRIGGER   (1ul << 24)

/* ---------------- PDC (Linux drivers/irqchip/qcom-pdc.c) ---------------- */
#define PDC_IRQ_EN_BANK   0x10ul
#define PDC_IRQ_CFG       0x110ul
#define PDC_BANKS         5             /* pins 0..159; DT ranges end at 137 */
#define PDC_PIN_MAX       137

/* ---------------- AOSS QMP (Linux drivers/soc/qcom/qcom_aoss.c) --------- */
#define QMP_MAGIC         0x4D41494Cul  /* "mail" */
#define QMP_VERSION       1
#define QMP_MSG_LEN       64

/* ---------------- registry / error codes ---------------- */
#define ERR_NONE            0x00000000ul
#define ERR_GUARD           0xE0000001ul
#define ERR_REG_SNAP        0xE0000003ul
#define ERR_POOL            0xE0000004ul
#define ERR_GUARD_SET       0xE0000005ul
#define ERR_CMDDb_MAP       0xE0000010ul
#define ERR_CMDDb_NOTRAM    0xE0000011ul
#define ERR_CMDDb_MAGIC     0xE0000012ul
#define ERR_CMDDb_BOUNDS    0xE0000013ul
#define ERR_CMDDb_EMPTY     0xE0000014ul
#define ERR_RSC_MAP         0xE0000020ul
#define ERR_RSC_VERSION     0xE0000021ul
#define ERR_RSC_CFG         0xE0000022ul
#define ERR_PDC_MAP         0xE0000030ul
#define ERR_PDC_ID          0xE0000031ul
#define ERR_AOSS_MAP        0xE0000040ul
#define ERR_AOSS_MAGIC      0xE0000041ul
#define ERR_AOSS_VERSION    0xE0000042ul
#define ERR_AOSS_BOUNDS     0xE0000043ul

#define TEXT_CAP          32768ul       /* WCHARs, cmd-db text table */
#define TABLE_CAP         16384ul       /* bytes, binary cmd-db table */

typedef struct {
    PUCHAR  Va;
    ULONG64 Pa;
    ULONG   Size;
} IOMAP, *PIOMAP;

typedef struct {
    WCHAR *Buf;
    ULONG  Cap;
    ULONG  Len;
} WTEXT, *PWTEXT;

#pragma pack(push, 1)
typedef struct {
    UCHAR Id[8];
    ULONG Addr;
    ULONG Len;
    ULONG Off;
    ULONG Slv;       /* rsc_hdr.slv_id */
    ULONG AddrSlv;   /* (addr >> 16) & 7, as cmd_db_read_slave_id() */
} CMDDB_REC;

typedef struct {
    ULONG Magic;
    ULONG Version;
    ULONG Count;
    ULONG Stored;
} CMDDB_TBL_HDR;
#pragma pack(pop)

C_ASSERT(sizeof(CMDDB_TBL_HDR) == 16);
C_ASSERT(sizeof(CMDDB_REC) == 28);
C_ASSERT(RSC_TCS_OFF + RSC_TCS_N * RSC_TCS_STRIDE + 0x30 <= SZ_RSC);
C_ASSERT(PDC_IRQ_CFG + PDC_PIN_MAX * 4 + 4 <= SZ_PDC);

typedef struct {
    PDEVICE_OBJECT Self, Lower, Pdo;
    HANDLE         RegKey;      /* Services\elishobs */
    HANDLE         SnapKey;     /* Services\elishobs\Snap */
    IOMAP          CmdDb, Rsc, Pdc, Aoss;
    WCHAR         *Text;
    CMDDB_REC     *Recs;
    ULONG          ObsErr;
    ULONG          Sections;
    BOOLEAN        GuardOn;
    BOOLEAN        Started;
} EXT, *PEXT;

#define SEC_CMDDb   0x1
#define SEC_RSC     0x2
#define SEC_PDC     0x4
#define SEC_AOSS    0x8
#define SEC_ALL     (SEC_CMDDb | SEC_RSC | SEC_PDC | SEC_AOSS)

DRIVER_INITIALIZE DriverEntry;
static UNICODE_STRING gReg;

/* ================= MMIO helpers (read-only) ================= */

static ULONG Rd32(PIOMAP M, ULONG Off)
{
    return READ_REGISTER_ULONG((volatile ULONG *)(M->Va + Off));
}

static ULONG Rd16(PIOMAP M, ULONG Off)
{
    return (ULONG)READ_REGISTER_USHORT((volatile USHORT *)(M->Va + Off));
}

static NTSTATUS MapIo(PIOMAP M, ULONG64 Pa, ULONG Size)
{
    PHYSICAL_ADDRESS P;

    if (!M || Size == 0 || (Pa & 0xFFFull) != 0) return STATUS_INVALID_PARAMETER;
    RtlZeroMemory(M, sizeof(*M));
    P.QuadPart = (LONGLONG)Pa;
    M->Va = (PUCHAR)MmMapIoSpaceEx(P, Size, PAGE_READONLY | PAGE_NOCACHE);
    if (!M->Va) return STATUS_INSUFFICIENT_RESOURCES;
    M->Pa = Pa;
    M->Size = Size;
    return STATUS_SUCCESS;
}

static VOID UnmapIo(PIOMAP M)
{
    if (!M) return;
    if (M->Va) {
        MmUnmapIoSpace(M->Va, M->Size);
        M->Va = NULL;
    }
    M->Pa = 0;
    M->Size = 0;
}

/* TRUE only if [Pa, Pa+Len) is fully described by Windows as RAM.  Used for
   cmd-db (DRAM reserved-memory), not for device MMIO. */
static BOOLEAN PhysInRam(ULONG64 Pa, ULONG Len)
{
    PPHYSICAL_MEMORY_RANGE R;
    BOOLEAN Ok = FALSE;
    ULONG i;
    ULONG64 Need, End;

    if (Len == 0) return FALSE;
    Need = Pa;
    End = Pa + Len;
    if (End < Pa) return FALSE;              /* overflow */
    R = MmGetPhysicalMemoryRanges();
    if (!R) return FALSE;
    for (i = 0; i < 1024; i++) {
        ULONG64 Base, Bytes, REnd;
        if (R[i].BaseAddress.QuadPart == 0 && R[i].NumberOfBytes.QuadPart == 0)
            break;
        Base = (ULONG64)R[i].BaseAddress.QuadPart;
        Bytes = (ULONG64)R[i].NumberOfBytes.QuadPart;
        if (Bytes == 0 || Base > Need || Need >= Base + Bytes) continue;
        REnd = Base + Bytes;
        if (REnd > End) REnd = End;
        Need = REnd;
        if (Need >= End) { Ok = TRUE; break; }
    }
    ExFreePool(R);
    return Ok;
}

/* ================= small string builder (no CRT) ================= */

static VOID TxtInit(PWTEXT T, WCHAR *Buf, ULONG Cap)
{
    T->Buf = Buf;
    T->Cap = Cap;
    T->Len = 0;
    if (Cap) Buf[0] = 0;
}

static VOID TxtCh(PWTEXT T, WCHAR C)
{
    if (T->Len + 1 < T->Cap) {
        T->Buf[T->Len++] = C;
        T->Buf[T->Len] = 0;
    }
}

static VOID TxtStr(PWTEXT T, const WCHAR *S)
{
    while (*S) TxtCh(T, *S++);
}

static VOID TxtAscii(PWTEXT T, const UCHAR *S, ULONG N)
{
    ULONG i;
    for (i = 0; i < N; i++) {
        UCHAR c = S[i];
        TxtCh(T, (c >= 0x20 && c <= 0x7E) ? (WCHAR)c : L'.');
    }
}

static VOID TxtDec(PWTEXT T, ULONG64 V)
{
    WCHAR tmp[24];
    ULONG n = 0;
    if (V == 0) { TxtCh(T, L'0'); return; }
    while (V && n < 24) { tmp[n++] = (WCHAR)(L'0' + (V % 10)); V /= 10; }
    while (n) TxtCh(T, tmp[--n]);
}

static VOID TxtHex(PWTEXT T, ULONG64 V, ULONG Digits)
{
    static const WCHAR H[] = L"0123456789abcdef";
    WCHAR tmp[16];
    ULONG i;
    if (Digits > 16) Digits = 16;
    for (i = 0; i < Digits; i++) {
        tmp[i] = H[(V >> ((Digits - 1 - i) * 4)) & 0xF];
    }
    for (i = 0; i < Digits; i++) TxtCh(T, tmp[i]);
}

static ULONG StrLenW(const WCHAR *S)
{
    ULONG n = 0;
    while (S[n]) n++;
    return n;
}

static ULONG StrLenA(const char *S)
{
    ULONG n = 0;
    while (S[n]) n++;
    return n;
}

/* ================= registry helpers ================= */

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

static VOID WB(HANDLE H, const WCHAR *Name, const VOID *Data, ULONG Len)
{
    UNICODE_STRING N;
    if (!H || !Data || !Len) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_BINARY, (PVOID)Data, Len);
}

static VOID WS(HANDLE H, const WCHAR *Name, const WCHAR *Str)
{
    UNICODE_STRING N;
    if (!H || !Str) return;
    RtlInitUnicodeString(&N, Name);
    ZwSetValueKey(H, &N, 0, REG_SZ, (PVOID)Str,
                  (StrLenW(Str) + 1) * (ULONG)sizeof(WCHAR));
}

static BOOLEAN RegGetDword(HANDLE H, const WCHAR *Name, PULONG Out)
{
    ULONG64 Buf[16];
    UNICODE_STRING N;
    ULONG Len = 0;
    PKEY_VALUE_PARTIAL_INFORMATION I = (PKEY_VALUE_PARTIAL_INFORMATION)Buf;

    if (!H || !Out) return FALSE;
    RtlInitUnicodeString(&N, Name);
    if (!NT_SUCCESS(ZwQueryValueKey(H, &N, KeyValuePartialInformation,
                                    Buf, (ULONG)sizeof(Buf), &Len)))
        return FALSE;
    if (I->Type != REG_DWORD || I->DataLength < (ULONG)sizeof(ULONG))
        return FALSE;
    *Out = *(ULONG *)I->Data;
    return TRUE;
}

static NTSTATUS OpenReg(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;

    if (!gReg.Buffer) return STATUS_INVALID_PARAMETER;
    InitializeObjectAttributes(&Oa, &gReg,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, NULL, NULL);
    return ZwOpenKey(&E->RegKey,
                     KEY_SET_VALUE | KEY_QUERY_VALUE | KEY_CREATE_SUB_KEY, &Oa);
}

static NTSTATUS CreateSnap(PEXT E)
{
    OBJECT_ATTRIBUTES Oa;
    UNICODE_STRING N;

    if (!E->RegKey) return STATUS_INVALID_HANDLE;
    RtlInitUnicodeString(&N, SNAP_SUBKEY);
    InitializeObjectAttributes(&Oa, &N,
        OBJ_KERNEL_HANDLE | OBJ_CASE_INSENSITIVE, E->RegKey, NULL);
    return ZwCreateKey(&E->SnapKey, KEY_SET_VALUE | KEY_QUERY_VALUE, &Oa,
                       0, NULL, 0, NULL);
}

static VOID CloseReg(PEXT E)
{
    if (E->SnapKey) { ZwClose(E->SnapKey); E->SnapKey = NULL; }
    if (E->RegKey)  { ZwClose(E->RegKey);  E->RegKey = NULL; }
}

/* Guard is the ONLY value written with a flush: it must survive a bugcheck.
   Returns the real status so Start can refuse to touch MMIO if the guard
   could not be persisted. */
static NTSTATUS GuardSet(PEXT E, ULONG V)
{
    UNICODE_STRING N;
    NTSTATUS St;

    if (!E->RegKey) return STATUS_INVALID_HANDLE;
    RtlInitUnicodeString(&N, L"Guard");
    St = ZwSetValueKey(E->RegKey, &N, 0, REG_DWORD, &V,
                       (ULONG)sizeof(V));
    if (!NT_SUCCESS(St)) return St;
    return ZwFlushKey(E->RegKey);
}

/* ================= common helpers ================= */

static ULONG MarkErr(PEXT E, ULONG Err)
{
    if (E->ObsErr == ERR_NONE) E->ObsErr = Err;
    return Err;
}

static VOID WMeta(PEXT E, BOOLEAN Valid, BOOLEAN Partial,
                  BOOLEAN OneShot, BOOLEAN SnapReq)
{
    LARGE_INTEGER T;

    if (!E->SnapKey) return;
    KeQuerySystemTime(&T);
    WQ(E->SnapKey, L"Snap_T", (ULONG64)T.QuadPart);
    WD(E->SnapKey, L"Snap_Valid", Valid ? 1 : 0);
    WD(E->SnapKey, L"Snap_Partial", Partial ? 1 : 0);
    WD(E->SnapKey, L"Obs_Err", E->ObsErr);
    WD(E->SnapKey, L"Snap_Sections", E->Sections);
    WD(E->SnapKey, L"Snap_OneShot", OneShot ? 1 : 0);
    WD(E->SnapKey, L"Snap_Requested", SnapReq ? 1 : 0);
    WD(E->SnapKey, L"Snap_DriverVer", 0x00010000ul);
}

/* rsc_hdr.slv_id -> readable slave type; names from Linux cmd-db debugfs. */
static const WCHAR *SlaveName(ULONG Id)
{
    /* include\soc\qcom\cmd-db.h: CMD_DB_HW_ARC=3, VRM=4, BCM=5. */
    switch (Id) {
    case 3:  return L"ARC";
    case 4:  return L"VRM";
    case 5:  return L"BCM";
    default: return L"Unknown";
    }
}

static BOOLEAN NameEq8(const UCHAR *Id, const char *Name)
{
    UCHAR q[8];
    ULONG i;

    RtlZeroMemory(q, sizeof(q));
    for (i = 0; i < 8 && Name[i]; i++) q[i] = (UCHAR)Name[i];
    for (i = 0; i < 8; i++) if (Id[i] != q[i]) return FALSE;
    return TRUE;
}

static const char *gKnown[] = {
    "MC0", "SH0", "ACV", "ALC", "MM0", "MM1", "MM2", "SH4",
    "cx.lvl", "mx.lvl", "xo.lvl"
};
#define KNOWN_N (sizeof(gKnown) / sizeof(gKnown[0]))

/* ================= 1) cmd-db ================= */

static ULONG SnapCmdDb(PEXT E)
{
    IOMAP m;
    ULONG err = ERR_NONE, ver, magic, i, j, slvN = 0, total = 0, stored = 0;
    ULONG mism = 0, trunc = 0, bounds = 0;
    BOOLEAN valid = FALSE;
    CMDDB_TBL_HDR *H;
    ULONG knownAddr[KNOWN_N];
    BOOLEAN knownFound[KNOWN_N];
    WTEXT T;

    RtlZeroMemory(&m, sizeof(m));
    RtlZeroMemory(knownAddr, sizeof(knownAddr));
    RtlZeroMemory(knownFound, sizeof(knownFound));

    /* Windows must describe the DRAM window; otherwise do not touch it. */
    if (!PhysInRam(PA_CMDDB, SZ_CMDDB)) {
        err = ERR_CMDDb_NOTRAM;
        WD(E->SnapKey, L"CmdDb_InRam", 0);
        WD(E->SnapKey, L"CmdDb_Pa", (ULONG)(PA_CMDDB & 0xFFFFFFFF));
        WD(E->SnapKey, L"CmdDb_Size", SZ_CMDDB);
        WD(E->SnapKey, L"CmdDb_Err", err);
        WD(E->SnapKey, L"CmdDb_Valid", 0);
        return MarkErr(E, err);
    }
    WD(E->SnapKey, L"CmdDb_InRam", 1);

    if (!NT_SUCCESS(MapIo(&m, PA_CMDDB, SZ_CMDDB))) {
        err = ERR_CMDDb_MAP;
        WD(E->SnapKey, L"CmdDb_Err", err);
        WD(E->SnapKey, L"CmdDb_Valid", 0);
        return MarkErr(E, err);
    }

    ver   = Rd32(&m, 0x00);
    magic = Rd32(&m, 0x04);
    WD(E->SnapKey, L"CmdDb_Magic", magic);
    WD(E->SnapKey, L"CmdDb_Version", ver);
    WD(E->SnapKey, L"CmdDb_Checksum", Rd32(&m, 0x88));
    WD(E->SnapKey, L"CmdDb_Reserved", Rd32(&m, 0x8C));
    WD(E->SnapKey, L"CmdDb_Pa", (ULONG)(PA_CMDDB & 0xFFFFFFFF));
    WD(E->SnapKey, L"CmdDb_Size", SZ_CMDDB);

    if (magic != CMDDB_MAGIC) {
        err = ERR_CMDDb_MAGIC;
        WD(E->SnapKey, L"CmdDb_Err", err);
        WD(E->SnapKey, L"CmdDb_Valid", 0);
        UnmapIo(&m);
        return MarkErr(E, err);
    }

    H = (CMDDB_TBL_HDR *)E->Recs;
    RtlZeroMemory(H, sizeof(*H));
    H->Magic = CMDDB_TBL_MAGIC;
    H->Version = ver;

    for (i = 0; i < CMDDB_SLV_N; i++) {
        ULONG off = 8 + i * CMDDB_SLV_SZ;
        ULONG slv = Rd16(&m, off + 0);
        ULONG hdr = Rd16(&m, off + 2);
        ULONG dat = Rd16(&m, off + 4);
        ULONG cnt = Rd16(&m, off + 6);
        ULONG rver = Rd16(&m, off + 8);
        WCHAR n[48];
        WTEXT V;

        if (slv == 0) break;
        slvN++;

        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_Id");
        WD(E->SnapKey, n, slv);
        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_Cnt");
        WD(E->SnapKey, n, cnt);
        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_Ver");
        WD(E->SnapKey, n, rver);
        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_HdrOff");
        WD(E->SnapKey, n, hdr);
        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_DataOff");
        WD(E->SnapKey, n, dat);
        TxtInit(&V, n, 48);
        TxtStr(&V, L"CmdDb_Slv"); TxtDec(&V, i); TxtStr(&V, L"_Name");
        WS(E->SnapKey, n, SlaveName(slv));

        /* header_offset/data_offset are relative to cmd_db_header->data
           (offset 0x90).  Validate before every entry read. */
        if (hdr > (SZ_CMDDB - CMDDB_HDR_SZ) ||
            cnt > (SZ_CMDDB - CMDDB_HDR_SZ - hdr) / CMDDB_ENT_SZ ||
            dat > (SZ_CMDDB - CMDDB_HDR_SZ)) {
            bounds++;
            continue;
        }

        for (j = 0; j < cnt; j++) {
            ULONG eo = CMDDB_HDR_SZ + hdr + j * CMDDB_ENT_SZ;
            CMDDB_REC r;
            ULONG k;

            total++;
            if (stored >= CMDDB_MAX_ENT) { trunc = 1; continue; }
            RtlZeroMemory(&r, sizeof(r));
            RtlCopyMemory(r.Id, m.Va + eo + 0, 8);
            r.Addr = Rd32(&m, eo + 16);
            r.Len  = Rd16(&m, eo + 20);
            r.Off  = Rd16(&m, eo + 22);
            r.Slv  = slv;
            r.AddrSlv = (r.Addr >> 16) & 7;
            if (r.Slv != r.AddrSlv) mism++;
            if (r.Len && (dat + r.Off > (SZ_CMDDB - CMDDB_HDR_SZ) ||
                          r.Len > (SZ_CMDDB - CMDDB_HDR_SZ) - dat - r.Off))
                bounds++;

            for (k = 0; k < KNOWN_N; k++) {
                if (!knownFound[k] && NameEq8(r.Id, gKnown[k])) {
                    knownFound[k] = TRUE;
                    knownAddr[k] = r.Addr;
                }
            }
            RtlCopyMemory(&E->Recs[stored], &r, sizeof(r));
            stored++;
        }
    }

    H->Count = total;
    H->Stored = stored;
    WB(E->SnapKey, L"CmdDb_Table", E->Recs,
       (ULONG)sizeof(*H) + stored * (ULONG)sizeof(CMDDB_REC));
    WD(E->SnapKey, L"CmdDb_Slaves", slvN);
    WD(E->SnapKey, L"CmdDb_Entries", total);
    WD(E->SnapKey, L"CmdDb_Stored", stored);
    WD(E->SnapKey, L"CmdDb_Truncated", trunc);
    WD(E->SnapKey, L"CmdDb_Bounds", bounds);
    WD(E->SnapKey, L"CmdDb_SlvMismatch", mism);

    /* Human-readable table: "0xADDR  id  slv=G/A len=N off=0xNNNN". */
    TxtInit(&T, E->Text, TEXT_CAP);
    for (j = 0; j < stored; j++) {
        CMDDB_REC *r = &E->Recs[j];
        ULONG k, last = 0;
        for (k = 0; k < 8; k++) {
            UCHAR c = r->Id[k];
            if (!c) break;
            TxtCh(&T, (c >= 0x20 && c <= 0x7E) ? (WCHAR)c : L'.');
            if (c != ' ') last = T.Len;
        }
        T.Len = last; T.Buf[T.Len] = 0;
        TxtStr(&T, L"  ");
        TxtStr(&T, L"0x"); TxtHex(&T, r->Addr, 8);
        TxtStr(&T, L"  slv="); TxtDec(&T, r->Slv);
        TxtStr(&T, L"/"); TxtDec(&T, r->AddrSlv);
        TxtStr(&T, L"  len="); TxtDec(&T, r->Len);
        TxtStr(&T, L"  off=0x"); TxtHex(&T, r->Off, 4);
        TxtStr(&T, L"\r\n");
    }
    if (stored == 0) TxtStr(&T, L"(no entries)\r\n");
    WS(E->SnapKey, L"CmdDb_Text", E->Text);

    /* Direct answers for the PEP plan (MC0, SH0, ACV, ALC, MM0..2, levels). */
    for (i = 0; i < KNOWN_N; i++) {
        WCHAR vn[48];
        WTEXT V;
        TxtInit(&V, vn, 48);
        TxtStr(&V, L"CmdDb_");
        TxtAscii(&V, (const UCHAR *)gKnown[i], StrLenA(gKnown[i]));
        TxtStr(&V, L"_Found");
        WD(E->SnapKey, vn, knownFound[i] ? 1 : 0);
        TxtInit(&V, vn, 48);
        TxtStr(&V, L"CmdDb_");
        TxtAscii(&V, (const UCHAR *)gKnown[i], StrLenA(gKnown[i]));
        TxtStr(&V, L"_Addr");
        WD(E->SnapKey, vn, knownAddr[i]);
    }

    valid = (bounds == 0 && stored > 0);
    if (!valid) {
        err = (stored == 0) ? ERR_CMDDb_EMPTY : ERR_CMDDb_BOUNDS;
    } else {
        E->Sections |= SEC_CMDDb;
    }
    WD(E->SnapKey, L"CmdDb_Err", err);
    WD(E->SnapKey, L"CmdDb_Valid", valid ? 1 : 0);

    UnmapIo(&m);
    return err ? MarkErr(E, err) : ERR_NONE;
}

/* ================= 2) Apps RSC DRV2 ================= */

static const ULONG gTcsType[RSC_TCS_N] = { RSC_TCS_TYPES };

static VOID WTcs(PEXT E, ULONG i, const WCHAR *Suffix, ULONG V)
{
    WCHAR n[48];
    WTEXT T;
    TxtInit(&T, n, 48);
    TxtStr(&T, L"Tcs"); TxtDec(&T, i); TxtStr(&T, Suffix);
    WD(E->SnapKey, n, V);
}

static ULONG SnapRsc(PEXT E)
{
    IOMAP m;
    ULONG err = ERR_NONE, id, major, minor, solver, parent, irqen, irqst;
    ULONG wait, ctl, status, maxTcs, ncpt, n, i;
    ULONG regCtl, regStatus, regCmdEn, regWait;
    BOOLEAN valid = FALSE;

    RtlZeroMemory(&m, sizeof(m));
    if (!NT_SUCCESS(MapIo(&m, PA_RSC, SZ_RSC))) {
        err = ERR_RSC_MAP;
        WD(E->SnapKey, L"Rsc_Err", err);
        WD(E->SnapKey, L"Rsc_Valid", 0);
        return MarkErr(E, err);
    }

    id = Rd32(&m, RSC_DRV_ID_REG);
    major = (id >> 16) & 0xFF;
    minor = (id >> 8) & 0xFF;
    WD(E->SnapKey, L"Rsc_Base", (ULONG)(PA_RSC & 0xFFFFFFFF));
    WD(E->SnapKey, L"Rsc_Id", id);
    WD(E->SnapKey, L"Rsc_Major", major);
    WD(E->SnapKey, L"Rsc_Minor", minor);
    WD(E->SnapKey, L"Rsc_TcsOffset", RSC_TCS_OFF);
    WD(E->SnapKey, L"Rsc_TcsStride", RSC_TCS_STRIDE);

    if (major != 2 && major != 3) {
        err = ERR_RSC_VERSION;
        WD(E->SnapKey, L"Rsc_Err", err);
        WD(E->SnapKey, L"Rsc_Valid", 0);
        UnmapIo(&m);
        return MarkErr(E, err);
    }

    if (major == 3) {
        regCtl = RSC_DRV_CTL_V3;
        regStatus = RSC_DRV_STATUS_V3;
        regCmdEn = RSC_DRV_CMD_EN_V3;
        regWait = RSC_DRV_WAIT_V3;
    } else {
        regCtl = RSC_DRV_CTL;
        regStatus = RSC_DRV_STATUS;
        regCmdEn = RSC_DRV_CMD_EN;
        regWait = RSC_DRV_WAIT;
    }

    solver = Rd32(&m, 0x04);
    parent = Rd32(&m, 0x0C);
    irqen  = Rd32(&m, RSC_DRV_IRQ_EN);
    irqst  = Rd32(&m, RSC_DRV_IRQ_ST);
    wait   = Rd32(&m, regWait);
    ctl    = Rd32(&m, regCtl);
    status = Rd32(&m, regStatus);

    maxTcs = (parent >> (6 * 2)) & 0x3F;   /* drv-id 2 */
    ncpt   = (parent >> 27) & 0x1F;

    WD(E->SnapKey, L"Rsc_SolverCfg", solver);
    WD(E->SnapKey, L"Rsc_ParentCfg", parent);
    WD(E->SnapKey, L"Rsc_IrqEnable", irqen);
    WD(E->SnapKey, L"Rsc_IrqStatus", irqst);
    WD(E->SnapKey, L"Rsc_CmdWait", wait);
    WD(E->SnapKey, L"Rsc_Control", ctl);
    WD(E->SnapKey, L"Rsc_Status", status);
    WD(E->SnapKey, L"Rsc_MaxTcs", maxTcs);
    WD(E->SnapKey, L"Rsc_Ncpt", ncpt);
    WD(E->SnapKey, L"Rsc_ActiveCnt", 2);
    WD(E->SnapKey, L"Rsc_SleepCnt", 3);
    WD(E->SnapKey, L"Rsc_WakeCnt", 3);
    WD(E->SnapKey, L"Rsc_ControlCnt", 1);

    if (maxTcs < 8) {
        err = ERR_RSC_CFG;
        n = (maxTcs > 0) ? maxTcs + 1 : 0;
        if (n > RSC_TCS_N) n = RSC_TCS_N;
    } else {
        n = RSC_TCS_N;
    }
    WD(E->SnapKey, L"Rsc_TcsNum", n);

    for (i = 0; i < n; i++) {
        ULONG base = RSC_TCS_OFF + i * RSC_TCS_STRIDE;
        ULONG c = Rd32(&m, base + regCtl);
        ULONG s = Rd32(&m, base + regStatus);
        ULONG e = Rd32(&m, base + regCmdEn);
        ULONG amc = 0;
        if (c & TCS_AMC_ENABLE)  amc |= 1;
        if (c & TCS_AMC_TRIGGER) amc |= 2;
        WTcs(E, i, L"_Type", gTcsType[i]);
        WTcs(E, i, L"_Control", c);
        WTcs(E, i, L"_Status", s);
        WTcs(E, i, L"_CmdEnable", e);
        WTcs(E, i, L"_Amc", amc);
    }

    valid = (err == ERR_NONE);
    if (valid) E->Sections |= SEC_RSC;
    WD(E->SnapKey, L"Rsc_Err", err);
    WD(E->SnapKey, L"Rsc_Valid", valid ? 1 : 0);

    UnmapIo(&m);
    return err ? MarkErr(E, err) : ERR_NONE;
}

/* ================= 3) PDC ================= */

typedef struct {
    ULONG Pin;
    ULONG Gsiv;
    const WCHAR *Name;
} PDC_PIN;

static const PDC_PIN gPdcPins[] = {
    {  1, 0x201, L"power_pon" },
    { 14, 0x20E, L"usb_dp"    },
    { 15, 0x20F, L"usb_dm"    },
    { 17, 0x211, L"usb_ss"    },
    { 51, 0x233, L"hall_121"  },
    { 67, 0x243, L"bt_19"     },
    { 73, 0x249, L"touch_39"  },
    { 91, 0x25B, L"wifi_81"   },
    { 95, 0x282, L"hall_110"  }
};
#define PDC_PIN_N (sizeof(gPdcPins) / sizeof(gPdcPins[0]))

static const WCHAR *PdcCfgName(ULONG Cfg)
{
    switch (Cfg & 7) {
    case 0: return L"LEVEL_LOW";
    case 2: return L"EDGE_FALLING";
    case 4: return L"LEVEL_HIGH";
    case 6: return L"EDGE_RISING";
    case 7: return L"EDGE_DUAL";
    default: return L"RESERVED";
    }
}

static VOID WPdcPin(PEXT E, ULONG Pin, const WCHAR *Suffix, ULONG V)
{
    WCHAR n[48];
    WTEXT T;
    TxtInit(&T, n, 48);
    TxtStr(&T, L"Pdc_Pin"); TxtDec(&T, Pin); TxtStr(&T, Suffix);
    WD(E->SnapKey, n, V);
}

static ULONG SnapPdc(PEXT E)
{
    IOMAP m;
    ULONG err = ERR_NONE, id, ver, en[PDC_BANKS], i, allF = 0xFFFFFFFFul;
    BOOLEAN valid = FALSE;
    WTEXT T;

    RtlZeroMemory(&m, sizeof(m));
    RtlZeroMemory(en, sizeof(en));
    if (!NT_SUCCESS(MapIo(&m, PA_PDC, SZ_PDC))) {
        err = ERR_PDC_MAP;
        WD(E->SnapKey, L"Pdc_Err", err);
        WD(E->SnapKey, L"Pdc_Valid", 0);
        return MarkErr(E, err);
    }

    /* Linux qcom-pdc.c has no ID/version define; these two words are read
       as "raw" (offset hypothesis: Qualcomm block ID/version at +0/+4). */
    id  = Rd32(&m, 0x00);
    ver = Rd32(&m, 0x04);
    WD(E->SnapKey, L"Pdc_Base", (ULONG)(PA_PDC & 0xFFFFFFFF));
    WD(E->SnapKey, L"Pdc_IdRaw", id);
    WD(E->SnapKey, L"Pdc_VerRaw", ver);

    for (i = 0; i < PDC_BANKS; i++) {
        WCHAR n[32];
        WTEXT V;
        en[i] = Rd32(&m, PDC_IRQ_EN_BANK + i * 4);
        TxtInit(&V, n, 32);
        TxtStr(&V, L"Pdc_EnableBank"); TxtDec(&V, i);
        WD(E->SnapKey, n, en[i]);
    }
    WD(E->SnapKey, L"Pdc_PinMax", PDC_PIN_MAX);
    WD(E->SnapKey, L"Pdc_Banks", PDC_BANKS);

    TxtInit(&T, E->Text, TEXT_CAP);
    TxtStr(&T, L"pin  gsiv   en  cfg  type          name\r\n");
    for (i = 0; i < PDC_PIN_N; i++) {
        ULONG pin = gPdcPins[i].Pin;
        ULONG bit = (en[pin / 32] >> (pin % 32)) & 1;
        ULONG cfg = 0;
        if (pin <= PDC_PIN_MAX) cfg = Rd32(&m, PDC_IRQ_CFG + pin * 4);
        else err = ERR_PDC_ID;

        WPdcPin(E, pin, L"_En", bit);
        WPdcPin(E, pin, L"_Cfg", cfg);
        WPdcPin(E, pin, L"_Gsiv", gPdcPins[i].Gsiv);

        TxtDec(&T, pin);
        TxtStr(&T, L"  0x"); TxtHex(&T, gPdcPins[i].Gsiv, 3);
        TxtStr(&T, L"  "); TxtDec(&T, bit);
        TxtStr(&T, L"   "); TxtDec(&T, cfg & 7);
        TxtStr(&T, L"  ");
        TxtStr(&T, PdcCfgName(cfg));
        TxtStr(&T, L"  ");
        TxtStr(&T, gPdcPins[i].Name);
        TxtStr(&T, L"\r\n");
    }
    WS(E->SnapKey, L"Pdc_Text", E->Text);

    if (id == allF && ver == allF && en[0] == allF && en[1] == allF &&
        en[2] == allF && en[3] == allF && en[4] == allF) {
        err = ERR_PDC_ID;
        valid = FALSE;
    } else {
        valid = (err == ERR_NONE);
    }

    if (valid) E->Sections |= SEC_PDC;
    WD(E->SnapKey, L"Pdc_Err", err);
    WD(E->SnapKey, L"Pdc_Valid", valid ? 1 : 0);

    UnmapIo(&m);
    return err ? MarkErr(E, err) : ERR_NONE;
}

/* ================= 4) AOSS / AOP QMP ================= */

static ULONG SnapAoss(PEXT E)
{
    IOMAP m;
    ULONG err = ERR_NONE, magic, ver, feat, off, size, i, len = 0;
    ULONG msg[QMP_MSG_LEN / 4];
    ULONG msg2[QMP_MSG_LEN / 4];
    BOOLEAN valid = FALSE, stable = FALSE, load = FALSE;
    WTEXT T;

    RtlZeroMemory(&m, sizeof(m));
    RtlZeroMemory(msg, sizeof(msg));
    RtlZeroMemory(msg2, sizeof(msg2));

    if (!NT_SUCCESS(MapIo(&m, PA_AOSS, SZ_AOSS))) {
        err = ERR_AOSS_MAP;
        WD(E->SnapKey, L"Aoss_Err", err);
        WD(E->SnapKey, L"Aoss_Valid", 0);
        return MarkErr(E, err);
    }

    magic = Rd32(&m, 0x00);
    ver   = Rd32(&m, 0x04);
    feat  = Rd32(&m, 0x08);
    off   = Rd32(&m, 0x38);   /* QMP_DESC_MCORE_MBOX_OFFSET */
    size  = Rd32(&m, 0x34);   /* QMP_DESC_MCORE_MBOX_SIZE */

    WD(E->SnapKey, L"Aoss_Base", (ULONG)(PA_AOSS & 0xFFFFFFFF));
    WD(E->SnapKey, L"Aoss_Magic", magic);
    WD(E->SnapKey, L"Aoss_Version", ver);
    WD(E->SnapKey, L"Aoss_Features", feat);
    WD(E->SnapKey, L"Aoss_UCoreLinkState",  Rd32(&m, 0x0C));
    WD(E->SnapKey, L"Aoss_UCoreLinkAck",    Rd32(&m, 0x10));
    WD(E->SnapKey, L"Aoss_UCoreChState",    Rd32(&m, 0x14));
    WD(E->SnapKey, L"Aoss_UCoreChAck",      Rd32(&m, 0x18));
    WD(E->SnapKey, L"Aoss_UCoreMboxSize",   Rd32(&m, 0x1C));
    WD(E->SnapKey, L"Aoss_UCoreMboxOff",    Rd32(&m, 0x20));
    WD(E->SnapKey, L"Aoss_MCoreLinkState",  Rd32(&m, 0x24));
    WD(E->SnapKey, L"Aoss_MCoreLinkAck",    Rd32(&m, 0x28));
    WD(E->SnapKey, L"Aoss_MCoreChState",    Rd32(&m, 0x2C));
    WD(E->SnapKey, L"Aoss_MCoreChAck",      Rd32(&m, 0x30));
    WD(E->SnapKey, L"Aoss_MCoreMboxSize",   size);
    WD(E->SnapKey, L"Aoss_MCoreMboxOff",    off);

    if (magic != QMP_MAGIC) {
        err = ERR_AOSS_MAGIC;
    } else if (ver != QMP_VERSION) {
        err = ERR_AOSS_VERSION;
    } else if ((off & 3) != 0 || size < QMP_MSG_LEN ||
               off > SZ_AOSS - QMP_MSG_LEN) {
        err = ERR_AOSS_BOUNDS;
    } else {
        for (i = 0; i < QMP_MSG_LEN / 4; i++)
            msg[i] = Rd32(&m, off + i * 4);
        for (i = 0; i < QMP_MSG_LEN / 4; i++)
            msg2[i] = Rd32(&m, off + i * 4);
        stable = (RtlCompareMemory(msg, msg2, QMP_MSG_LEN) == QMP_MSG_LEN);
        len = msg[0];
        WB(E->SnapKey, L"Aoss_Msg", msg, QMP_MSG_LEN);
        WD(E->SnapKey, L"Aoss_MsgLen", len);
        WD(E->SnapKey, L"Aoss_MsgStable", stable ? 1 : 0);

        TxtInit(&T, E->Text, TEXT_CAP);
        TxtAscii(&T, (const UCHAR *)msg + 4, QMP_MSG_LEN - 4);
        WS(E->SnapKey, L"Aoss_Text", E->Text);

        /* Scan the whole 64-byte mailbox for the PEP "load_state" token. */
        for (i = 0; i + 10 <= QMP_MSG_LEN; i++) {
            const UCHAR *p = (const UCHAR *)msg + i;
            if (RtlCompareMemory(p, "load_state", 10) == 10) {
                load = TRUE;
                break;
            }
        }
        WD(E->SnapKey, L"Aoss_LoadStateSeen", load ? 1 : 0);
        valid = TRUE;
    }

    if (valid) E->Sections |= SEC_AOSS;
    WD(E->SnapKey, L"Aoss_Err", err);
    WD(E->SnapKey, L"Aoss_Valid", valid ? 1 : 0);

    UnmapIo(&m);
    return err ? MarkErr(E, err) : ERR_NONE;
}

/* ================= snapshot orchestration ================= */

static NTSTATUS Start(PEXT E)
{
    NTSTATUS St;
    ULONG oneShot = 1, snap = 0, have;
    BOOLEAN ok = FALSE, partial = FALSE;

    E->ObsErr = ERR_NONE;
    E->Sections = 0;
    E->GuardOn = FALSE;
    E->Started = FALSE;

    St = OpenReg(E);
    if (!NT_SUCCESS(St)) return St;
    St = CreateSnap(E);
    if (!NT_SUCCESS(St)) {
        WD(E->RegKey, L"Obs_Err", ERR_REG_SNAP);   /* root key still open */
        CloseReg(E);
        return St;
    }

    /* Guard blocks MMIO after a previous crash.  Report it, do not read. */
    if (RegGetDword(E->RegKey, L"Guard", &have) && have != 0) {
        WD(E->SnapKey, L"Obs_Err", ERR_GUARD);
        WD(E->SnapKey, L"Snap_Valid", 0);
        WD(E->SnapKey, L"Snap_GuardBlocked", 1);
        WD(E->RegKey, L"Obs_Err", ERR_GUARD);   /* also at service root */
        CloseReg(E);
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    WD(E->SnapKey, L"Snap_GuardBlocked", 0);

    (void)RegGetDword(E->RegKey, L"OneShot", &oneShot);
    (void)RegGetDword(E->RegKey, L"Snap", &snap);
    WD(E->SnapKey, L"Snap_OneShotCfg", oneShot);
    WD(E->SnapKey, L"Snap_Requested", snap ? 1 : 0);

    /* No timer in v1: OneShot=1 -> one snapshot; OneShot=0 -> only Snap=1. */
    if (!oneShot && !snap) {
        WD(E->SnapKey, L"Snap_Skipped", 1);
        WD(E->SnapKey, L"Obs_Err", ERR_NONE);
        CloseReg(E);
        return STATUS_SUCCESS;
    }

    E->Text = (WCHAR *)ExAllocatePool2(POOL_FLAG_PAGED,
                                       TEXT_CAP * sizeof(WCHAR), OBS_TAG);
    E->Recs = (CMDDB_REC *)ExAllocatePool2(POOL_FLAG_PAGED, TABLE_CAP, OBS_TAG);
    if (!E->Text || !E->Recs) {
        if (E->Text) { ExFreePoolWithTag(E->Text, OBS_TAG); E->Text = NULL; }
        if (E->Recs) { ExFreePoolWithTag(E->Recs, OBS_TAG); E->Recs = NULL; }
        WD(E->SnapKey, L"Obs_Err", ERR_POOL);
        WD(E->SnapKey, L"Snap_Valid", 0);
        CloseReg(E);
        return STATUS_INSUFFICIENT_RESOURCES;
    }
    RtlZeroMemory(E->Recs, TABLE_CAP);

    /* From here on the hardware is touched: arm the guard first.  If it
       cannot be persisted, do NOT touch MMIO at all. */
    St = GuardSet(E, 1);
    if (!NT_SUCCESS(St)) {
        WD(E->SnapKey, L"Obs_Err", ERR_GUARD_SET);
        WD(E->SnapKey, L"Snap_Valid", 0);
        ExFreePoolWithTag(E->Text, OBS_TAG); E->Text = NULL;
        ExFreePoolWithTag(E->Recs, OBS_TAG); E->Recs = NULL;
        CloseReg(E);
        return St;
    }
    E->GuardOn = TRUE;
    E->Started = TRUE;

    SnapCmdDb(E);
    SnapRsc(E);
    SnapPdc(E);
    SnapAoss(E);

    if (snap) WD(E->RegKey, L"Snap", 0);   /* request consumed, no flush */

    ok = (E->Sections == SEC_ALL);
    partial = (E->Sections != 0);

    WMeta(E, ok, partial, oneShot ? TRUE : FALSE, snap ? TRUE : FALSE);
    WD(E->RegKey, L"Obs_Err", E->ObsErr);   /* also at service root */
    WD(E->SnapKey, L"Snap_Skipped", 0);

    /* OneShot: clear after the single attempt (like elishsleepst).  Periodic
       (not implemented in v1): keep Guard on failure so the next boot blocks. */
    if (oneShot || E->ObsErr == ERR_NONE) {
        GuardSet(E, 0);
        E->GuardOn = FALSE;
    }

    ExFreePoolWithTag(E->Text, OBS_TAG); E->Text = NULL;
    ExFreePoolWithTag(E->Recs, OBS_TAG); E->Recs = NULL;
    CloseReg(E);
    return STATUS_SUCCESS;
}

static VOID Stop(PEXT E)
{
    E->Started = FALSE;
    UnmapIo(&E->CmdDb);
    UnmapIo(&E->Rsc);
    UnmapIo(&E->Pdc);
    UnmapIo(&E->Aoss);
    if (E->Text) { ExFreePoolWithTag(E->Text, OBS_TAG); E->Text = NULL; }
    if (E->Recs) { ExFreePoolWithTag(E->Recs, OBS_TAG); E->Recs = NULL; }
    if (E->GuardOn) {
        GuardSet(E, 0);      /* clean stop is not a crash */
        E->GuardOn = FALSE;
    }
    CloseReg(E);
}

/* ================= WDM plumbing ================= */

static DRIVER_ADD_DEVICE AddDevice;
static DRIVER_UNLOAD Unload;
static DRIVER_DISPATCH DispPnp, DispPower, DispIoctl, DispCreateClose, DispPass;

static NTSTATUS AddDevice(PDRIVER_OBJECT Drv, PDEVICE_OBJECT Pdo)
{
    PDEVICE_OBJECT Dev;
    PEXT E;
    NTSTATUS St;

    St = IoCreateDevice(Drv, (ULONG)sizeof(EXT), NULL, FILE_DEVICE_UNKNOWN,
                        FILE_DEVICE_SECURE_OPEN, FALSE, &Dev);
    if (!NT_SUCCESS(St)) return St;

    E = (PEXT)Dev->DeviceExtension;
    RtlZeroMemory(E, sizeof(*E));
    E->Self = Dev;
    E->Pdo = Pdo;

    E->Lower = IoAttachDeviceToDeviceStack(Dev, Pdo);
    if (!E->Lower) {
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
    UNREFERENCED_PARAMETER(Dev);
    PoStartNextPowerIrp(Irp);
    IoSkipCurrentIrpStackLocation(Irp);
    return PoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispPass(PDEVICE_OBJECT Dev, PIRP Irp)
{
    PEXT E = (PEXT)Dev->DeviceExtension;
    UNREFERENCED_PARAMETER(Dev);
    IoSkipCurrentIrpStackLocation(Irp);
    return IoCallDriver(E->Lower, Irp);
}

static NTSTATUS DispIoctl(PDEVICE_OBJECT Dev, PIRP Irp)
{
    UNREFERENCED_PARAMETER(Dev);
    return Complete(Irp, STATUS_INVALID_DEVICE_REQUEST);  /* no IOCTL in v1 */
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
    if (gReg.Buffer) ExFreePoolWithTag(gReg.Buffer, OBS_TAG);
    gReg.Buffer = NULL;
    gReg.Length = 0;
    gReg.MaximumLength = 0;
}

NTSTATUS DriverEntry(PDRIVER_OBJECT Drv, PUNICODE_STRING Reg)
{
    if (!Reg || !Reg->Buffer) return STATUS_INVALID_PARAMETER;

    gReg.MaximumLength = (USHORT)(Reg->Length + sizeof(WCHAR));
    gReg.Buffer = (PWCH)ExAllocatePool2(POOL_FLAG_PAGED, gReg.MaximumLength,
                                        OBS_TAG);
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
