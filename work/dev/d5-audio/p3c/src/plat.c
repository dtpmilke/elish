/*
 * plat.c — платформенная часть elishwav.sys: GLINK → APR → ADSP (AFE/ASM/ADM) → TDM → 8× CS35L41.
 *
 * Код протокола взят из elishaud (share/src/elishaud, проверен на железе 2026-11-02): callback'и GLINK,
 * AprCmd/AprPost, AfeBringUp, PinsSetup, amp.h, smmu.h, aud_pkts.h — без изменений логики.
 * Новое здесь — только «насос» потока WaveRT:
 *
 *   буфер WaveRT (кэшируемый, его пишет audiodg)
 *        │  копия «за позицией»: всё, что позиция уже прошла, переносится в кольцо
 *        ▼
 *   кольцо ADSP (непрерывное, некэшируемое, < 4 ГБ, ASM mmap один раз; R слотов по L байт)
 *        │  WRITE_V2 по слоту, следующий — по мере заполнения; слот свободен после WRITE_DONE
 *        ▼
 *   ASM (сессия 1) → ADM (COPP) → AFE 0x9020 → TDM → усилители
 *
 * Позиция для Windows = часы QPC от момента RUN (байты = время × 192000), подстраиваемые по
 * заполнению очереди ADSP (trim). Данные, которые позиция прошла, считаются потреблёнными и
 * копируются в кольцо — та же семантика, что у SysVad (WriteBytes за позицией). Зачем копия, а
 * не zero-copy — см. DESIGN.md §4.
 *
 * Потоки:
 *   Worker    — bring-up платформы, затем цикл сессии (открыть/закрыть ASM/ADM, тик раз в период:
 *               догнать позицию, подстроить часы, отправить готовые периоды). Весь GLINK Tx — здесь.
 *   VolWorker — запись AMP_DIG_VOL_CTRL усилителей при изменении громкости/mute (I2C, PASSIVE).
 * Callback'и GLINK — DISPATCH_LEVEL: только копирование, счётчики, rx_done, KeSetEvent.
 */
#include <ntddk.h>
#include <wdf.h>
#include <initguid.h>
#include <spb.h>
#define RESHUB_USE_HELPER_ROUTINES
#include <reshub.h>
#include <ntstrsafe.h>
#define GLINK_CLIENT_NO_APR
#include "glink_client.h"
#include "aud_pkts.h"
#undef ELISH_TDM_SLOTS
#undef ELISH_TDM_RATE
#include "cs35l41_regs.h"
#include "cs35l41_fw.h"
#include "plat.h"

#define TAG 'vawE'
#define RX_SLOTS 12
#define RX_SAVE 64
#define RSP_MAX 1024

/* коды «не дошли до ответа» в значениях реестра */
#define ST_TX_FAIL   0xEEEE0001u
#define ST_TXDONE_TO 0xEEEE0002u
#define ST_RSP_TO    0xEEEE0003u
#define ST_BAD_RSP   0xEEEE0004u

/* кольцо ADSP */
#define RING_BYTES       0x8000u      /* 32 КБ: до 20 мс × 8 слотов; mmap кратен 4 КБ */
#define DEF_PERIOD_MS    10u
#define DEF_QUEUE        4u           /* целевое заполнение очереди ADSP, периодов */
#define DEF_TRIM_US      50u          /* шаг подстройки часов за тик (0.5 % при 10 мс) */

struct _ELISH_PLAT {
    /* --- поля, которые ожидают amp.h / smmu.h (как в ELISHAUD_CTX) --- */
    WDFDEVICE           Device;
    ULONG               NConn;
    LARGE_INTEGER       ConnId[8];
    DECLSPEC_ALIGN(8) UCHAR I2c[16];
    ULONG               AmpIoErr, AmpOn;
    ULONG               Otp[32];
    CS35L41_REG_UPDATE  OtpOps[128];     /* карты K81: до 99 элементов */

    PDEVICE_OBJECT      Pdo;
    /* --- GLINK/APR --- */
    WDFIOTARGET         GlinkTarget;
    GLINK_API_INTERFACE Glink;
    glink_link_id_type  LinkId;
    glink_handle_type   Ch;
    PETHREAD            Thread, VolThread;
    KEVENT              EvStop, EvLinkUp, EvConnected, EvTxDone, EvRsp;
    KEVENT              EvCmd;           /* Synchronization: изменилось состояние потока */
    KEVENT              EvDisc;          /* Notification: канал GLINK закрыт (LOCAL_DISCONNECTED) */
    BOOLEAN             Leak;            /* закрытие канала не подтвердилось: память не освобождать */
    KEVENT              EvVol;           /* Synchronization: изменилась громкость */
    volatile LONG       ChState;
    volatile LONG       RxCount, EvtCount;
    UCHAR               Rx[RX_SLOTS][RX_SAVE];
    ULONG               RxLen[RX_SLOTS];
    volatile ULONG      WaitToken;
    ULONG               RspOpcode, RspLen;
    UCHAR               Rsp[RSP_MAX];
    ULONG               Token;
    BOOLEAN             Stopping;        /* teardown: ожидания без EvStop */
    BOOLEAN             Running;         /* потоки запущены */
    BOOLEAN             Ready;           /* bring-up завершён, ASM mmap есть */
    ULONG               Started;         /* AFE: 1 clk, 2 group, 4 port */
    DECLSPEC_ALIGN(8) UCHAR TxBuf[256];
    ULONG               Stage;

    /* --- усилители / громкость --- */
    KMUTEX              AmpLock;         /* I2C-скретч I2c[] и AmpOn — только под ним */
    volatile BOOLEAN    AmpsReady;
    volatile LONG       Vol[2];          /* 1/65536 дБ */
    volatile LONG       Mute[2];
    ULONG               AmpVolCur[8];    /* последнее записанное значение AMP_DIG_VOL_CTRL */
    ULONG               VolWrites, VolErr;

    /* --- кольцо ADSP --- */
    PUCHAR              Ring;
    PHYSICAL_ADDRESS    RingPa;
    ULONG               MapHandle;
    ULONG               L;               /* байт в периоде */
    ULONG               PeriodMs;
    ULONG               Q;               /* целевая очередь, периодов */
    ULONG               RingSlots, RingCap;
    LONGLONG            TrimTicks;

    /* --- сессия ASM/ADM (только Worker) --- */
    BOOLEAN             SessOpen, SessFailed, TimerRes, TopUp;
    ULONG               IdleTicks, IdleMax;  /* PAUSE: сессия держится (кормится тишиной) IdleMax тиков */
    ULONG               SessBits;        /* 2 asm open, 4 adm open */
    USHORT              Copp;
    ULONGLONG           Submitted;       /* периодов отдано ADSP в этой сессии */
    volatile LONG       WrDone, Underflow, WrErr;
    volatile ULONG      WrStatus;

    /* --- общее с PortCls (под Lock) --- */
    KSPIN_LOCK          Lock;
    PUCHAR              Buf;             /* буфер WaveRT */
    ULONG               BufSize;
    ULONG               State;           /* ELW_ST_* */
    ULONGLONG           Pos;             /* байт «проиграно» (= скопировано/выброшено) */
    LONGLONG            T0;              /* QPC, при котором Pos было бы 0 */
    LONGLONG            Freq;
    BOOLEAN             RingOn;          /* сессия принимает данные */
    ULONGLONG           RingWr;          /* байт записано в кольцо за сессию (с тишиной) */

    /* --- статистика (отчёт в Device Parameters) --- */
    ULONG               SessRuns, SessErr;
    ULONGLONG           Discarded, Dropped;
    ULONG               SilenceIns, TrimUp, TrimDown, PostErr, Ticks;
    ULONG               HeldMin, HeldMax;

    /* --- этап 3: DSP усилителей (dsp.h); настройки читаются в PlatStart --- */
    ULONG               DspEnable, DspMask, DspGain, DspAtt, DspBstMv, DspRxMode;
    ULONG               DspChunk, DspVerify, DspMonMs, DspHbGate;
    LONG                VolMaxDb;        /* потолок узла громкости Windows, дБ */
    ULONG               CalR[8];
    UCHAR               AmpMode[8];      /* ELW_AM_* */
    ULONG               DspHb[8], DspHbStall[8], DspTempMax[8], DspIoFail[8];
    ULONG               DspOkMask, DspFailMask, DspFaultMask, DspMonCount;
    ULONG               DspCoreMask;     /* ядро HALO запущено и усилитель включён (выключать через DspAmpDown) */
    /* этап 3б: пробы и диагностика «DSP работает, звука нет» (dsp.h, DESIGN.md §9.6) */
    ULONG               DspDacSrc, DspAspTx, DspNg, DspFsMon, DspDiag;
    /* этап 3в: сырой дамп регистров (dsp.h, DESIGN.md §9.7) */
    ULONG               DspRaw, DspRawDelay, DspRawPh, DspRawRuns;
    BOOLEAN             DspRawIdle;
    LONGLONG            DspRawT0, DspMonLast;
    ULONG               DspExcMax[8], DspPwrMax[8], DspPwrNz[8], DspVlowTicks[8], DspTempChg[8], DspTempPrev[8];
    /* жизненный цикл DSP «как cs35l41_hda» (dsp.h): DspLife=1 — PAUSE после загрузки и
     * DspPlayStart/DspPlayStop на фронтах потока в Worker; DspLife=0 — поведение p2 */
    ULONG               DspLife;
    BOOLEAN             DspPlayOn;       /* фронт потока: PlayStart отправлен, ждём PlayStop */
    ULONG               DspStopMask;     /* [2] бит = усилитель остановлен: стоп не повторяем (Worker+монитор) */
    ULONG               DspPlayStarts[8], DspPlayStops[8];
    ULONG               DspMboxErr[8];   /* D6: ошибки ответа mailbox в PlayStart/PlayStop */
    ULONG               DspEnErr[8];     /* [4] ошибки AMP_EN/GLOBAL_EN в DspPlayStart */
    ULONG               DspPlayStartUs, DspPlayStopUs;   /* D4: максимум, мкс (весь фронт, все усилители) */
    CS_WMFW            *Fw;              /* только на время AmpsUp */
    CS_BIN             *Bin;
    DECLSPEC_ALIGN(8) UCHAR Burst[8 + 4080 + 8];   /* burst I2C: BE32 адрес + чанк / чтение с +8 */
};

/* режим усилителя */
#define ELW_AM_OFF     0   /* не включён (в т.ч. твитер без DSP при DspEnable — намеренно) */
#define ELW_AM_STAGE1  1   /* этап 1: ASPRX1 → ЦАП, потолок −6 дБ, AMP_GAIN 0 */
#define ELW_AM_DSP     2   /* DSP защиты работает: потолок VolMaxDb, AMP_GAIN = DspAmpGain */
#define ELW_AM_MUTED   3   /* включён, но заглушён (DSP отказал во время работы) */

/* amp.h/smmu.h написаны под тип ELISHAUD_CTX — даём ему наше имя */
typedef struct _ELISH_PLAT ELISHAUD_CTX, *PELISHAUD_CTX;

/* ---------- Device Parameters (через PDO; PASSIVE) ---------- */
static HANDLE RegOpen(PELISH_PLAT c, ACCESS_MASK acc)
{
    HANDLE h = NULL;
    if (!c->Pdo || !NT_SUCCESS(IoOpenDeviceRegistryKey(c->Pdo, PLUGPLAY_REGKEY_DEVICE, acc, &h)))
        return NULL;
    return h;
}
static VOID RegSetH(HANDLE h, PCWSTR name, ULONG type, PVOID data, ULONG len)
{
    UNICODE_STRING n;
    RtlInitUnicodeString(&n, name);
    ZwSetValueKey(h, &n, 0, type, data, len);
}
static VOID RegDwH(HANDLE h, PCWSTR name, ULONG v) { RegSetH(h, name, REG_DWORD, &v, sizeof(v)); }
static VOID RegDw(PELISH_PLAT c, PCWSTR name, ULONG v)
{
    HANDLE h = RegOpen(c, KEY_WRITE);
    if (!h) return;
    RegDwH(h, name, v);
    ZwClose(h);
}
static VOID RegBin(PELISH_PLAT c, PCWSTR name, PVOID p, ULONG len)
{
    HANDLE h = RegOpen(c, KEY_WRITE);
    if (!h) return;
    RegSetH(h, name, REG_BINARY, p, len);
    ZwClose(h);
}
static ULONG RegGet(PELISH_PLAT c, PCWSTR name, ULONG def)
{
    HANDLE h = RegOpen(c, KEY_READ);
    UNICODE_STRING n;
    ULONG len = 0, v = def;
    UCHAR b[sizeof(KEY_VALUE_PARTIAL_INFORMATION) + sizeof(ULONG)];
    PKEY_VALUE_PARTIAL_INFORMATION pi = (PKEY_VALUE_PARTIAL_INFORMATION)b;
    if (!h) return def;
    RtlInitUnicodeString(&n, name);
    if (NT_SUCCESS(ZwQueryValueKey(h, &n, KeyValuePartialInformation, pi, sizeof(b), &len)) &&
        pi->Type == REG_DWORD && pi->DataLength == sizeof(ULONG))
        v = *(ULONG *)pi->Data;
    ZwClose(h);
    return v;
}
static VOID SetStage(PELISH_PLAT c, ULONG s)
{
    c->Stage = s;
    RegDw(c, L"Stage", s);
    DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL, "elishwav: stage %u\n", s);
}

/* ---------- callback'и GLINK (DISPATCH_LEVEL) ---------- */
static VOID CbLink(glink_link_info_type *li, PVOID priv)
{
    PELISH_PLAT c = (PELISH_PLAT)priv;
    if (li && li->link_state == GLINK_LINK_STATE_UP)
        KeSetEvent(&c->EvLinkUp, IO_NO_INCREMENT, FALSE);
}
static VOID CbRx(glink_handle_type h, PVOID priv, PVOID pkt_priv, PVOID ptr, SIZE_T size, SIZE_T intent_used)
{
    PELISH_PLAT c = (PELISH_PLAT)priv;
    ULONG i = (ULONG)InterlockedIncrement(&c->RxCount) - 1;
    UNREFERENCED_PARAMETER(pkt_priv); UNREFERENCED_PARAMETER(intent_used);
    if (i < RX_SLOTS) {
        ULONG n = (ULONG)(size < RX_SAVE ? size : RX_SAVE);
        RtlCopyMemory(c->Rx[i], ptr, n);
        c->RxLen[i] = (ULONG)size;
    }
    if (size >= sizeof(apr_hdr_t)) {
        apr_hdr_t *a = (apr_hdr_t *)ptr;
        ULONG hl = ((a->hdr_field >> 4) & 0xF) * 4;      /* ADSP шлёт 0x0081 → 32 байта */
        if (hl < sizeof(apr_hdr_t) || hl > size) hl = sizeof(apr_hdr_t);
        if (a->opcode == ASM_DATA_EVENT_WRITE_DONE_V2) {
            /* payload {addr_lsw, addr_msw, handle, status} */
            if (size >= hl + 16) {
                ULONG s = ((ULONG *)((PUCHAR)ptr + hl))[3];
                c->WrStatus = s;
                if (s) InterlockedIncrement(&c->WrErr);
            }
            InterlockedIncrement(&c->WrDone);
            c->Glink.RxDone(h, ptr, TRUE);
            return;
        }
        if (a->opcode == ASM_SESSION_EVENT_RX_UNDERFLOW) {
            InterlockedIncrement(&c->Underflow);
            c->Glink.RxDone(h, ptr, TRUE);
            return;
        }
        /* ответ узнаём только по token: ADSP ставит в hdr_field 0x0081 (тип 0, ver 1, hdr 32 байта) */
        if (c->WaitToken && a->token == c->WaitToken) {
            ULONG n = (ULONG)size - hl;
            if (n > RSP_MAX) n = RSP_MAX;
            RtlCopyMemory(c->Rsp, (PUCHAR)ptr + hl, n);
            c->RspLen = n;
            c->RspOpcode = a->opcode;
            c->WaitToken = 0;
            c->Glink.RxDone(h, ptr, TRUE);
            KeSetEvent(&c->EvRsp, IO_NO_INCREMENT, FALSE);
            return;
        }
        InterlockedIncrement(&c->EvtCount);
    }
    c->Glink.RxDone(h, ptr, TRUE);
}
static VOID CbTxDone(glink_handle_type h, PVOID priv, PVOID pkt_priv, PVOID ptr, SIZE_T size)
{
    UNREFERENCED_PARAMETER(h); UNREFERENCED_PARAMETER(pkt_priv); UNREFERENCED_PARAMETER(ptr); UNREFERENCED_PARAMETER(size);
    KeSetEvent(&((PELISH_PLAT)priv)->EvTxDone, IO_NO_INCREMENT, FALSE);
}
static VOID CbState(glink_handle_type h, PVOID priv, glink_channel_event_type ev)
{
    PELISH_PLAT c = (PELISH_PLAT)priv;
    UNREFERENCED_PARAMETER(h);
    InterlockedExchange(&c->ChState, (LONG)ev);
    if (ev == GLINK_LOCAL_DISCONNECTED)
        KeSetEvent(&c->EvDisc, IO_NO_INCREMENT, FALSE);
    if (ev == GLINK_CONNECTED)
        KeSetEvent(&c->EvConnected, IO_NO_INCREMENT, FALSE);
}
static BOOLEAN CbIntentReq(glink_handle_type h, PVOID priv, SIZE_T req)
{
    PELISH_PLAT c = (PELISH_PLAT)priv;
    return c->Glink.QueueRxIntent(h, NULL, req) == GLINK_STATUS_SUCCESS;
}
static VOID CbRxAbort(glink_handle_type h, PVOID priv, PVOID pkt_priv)
{
    UNREFERENCED_PARAMETER(h); UNREFERENCED_PARAMETER(priv); UNREFERENCED_PARAMETER(pkt_priv);
}
static VOID CbTxAbort(glink_handle_type h, PVOID priv, PVOID pkt_priv)
{
    UNREFERENCED_PARAMETER(h); UNREFERENCED_PARAMETER(pkt_priv);
    KeSetEvent(&((PELISH_PLAT)priv)->EvTxDone, IO_NO_INCREMENT, FALSE);
}

/* ожидание события (или остановки, если не teardown); TRUE = событие */
static BOOLEAN WaitEv(PELISH_PLAT c, PKEVENT ev, LONG ms)
{
    PVOID objs[2];
    LARGE_INTEGER to;
    NTSTATUS s;
    objs[0] = ev; objs[1] = &c->EvStop;
    to.QuadPart = -10000LL * ms;
    s = KeWaitForMultipleObjects(c->Stopping ? 1 : 2, objs, WaitAny, Executive, KernelMode, FALSE,
                                 ms ? &to : NULL, NULL);
    return s == STATUS_WAIT_0;
}
static BOOLEAN SleepMs(PELISH_PLAT c, LONG ms)    /* FALSE = пришёл стоп */
{
    LARGE_INTEGER d; d.QuadPart = -10000LL * ms;
    if (c->Stopping) { KeDelayExecutionThread(KernelMode, FALSE, &d); return TRUE; }
    return KeWaitForSingleObject(&c->EvStop, Executive, KernelMode, FALSE, &d) != STATUS_WAIT_0;
}

/*
 * Отправить APR-команду из TxBuf (len байт) и дождаться ответа с тем же token (как в elishaud).
 * Возврат: для APR_BASIC_RSP_RESULT — status ADSP (0 = EOK); для ответа с данными — 0, данные в c->Rsp;
 * иначе ST_*. Если name != NULL, результат пишется в реестр под этим именем.
 */
static ULONG AprCmd(PELISH_PLAT c, ULONG len, PCWSTR name, LONG ms)
{
    apr_hdr_t *a = (apr_hdr_t *)c->TxBuf;
    apr_u32 opc = a->opcode;
    ULONG st;
    glink_err_type ge;

    a->token = ++c->Token;
    a->pkt_size = (apr_u16)len;
    c->RspOpcode = 0; c->RspLen = 0;
    KeClearEvent(&c->EvTxDone); KeClearEvent(&c->EvRsp);
    c->WaitToken = a->token;
    ge = c->Glink.Tx(c->Ch, NULL, c->TxBuf, len, GLINK_TX_REQ_INTENT);
    if (ge != GLINK_STATUS_SUCCESS) { c->WaitToken = 0; st = ST_TX_FAIL; goto done; }
    if (!WaitEv(c, &c->EvTxDone, 2000)) { c->WaitToken = 0; st = ST_TXDONE_TO; goto done; }
    if (!WaitEv(c, &c->EvRsp, ms)) { c->WaitToken = 0; st = ST_RSP_TO; goto done; }
    if (c->RspOpcode == APR_BASIC_RSP_RESULT) {
        ULONG *pl = (ULONG *)c->Rsp;
        st = (c->RspLen >= 8 && pl[0] == opc) ? pl[1] : ST_BAD_RSP;
    } else {
        st = 0;
    }
done:
    DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL, "elishwav: cmd %x -> rsp %x st %x (ge %d)\n",
               opc, c->RspOpcode, st, (int)ge);
    if (name) RegDw(c, name, st);
    return st;
}

/* отправить без ожидания ответа (WRITE): только tx_done */
static BOOLEAN AprPost(PELISH_PLAT c, ULONG len)
{
    apr_hdr_t *a = (apr_hdr_t *)c->TxBuf;
    a->token = 0x40000000u | (++c->Token & 0xFFFFFF);
    a->pkt_size = (apr_u16)len;
    KeClearEvent(&c->EvTxDone);
    if (c->Glink.Tx(c->Ch, NULL, c->TxBuf, len, GLINK_TX_REQ_INTENT) != GLINK_STATUS_SUCCESS) return FALSE;
    return WaitEv(c, &c->EvTxDone, 2000);
}

#include "amp.h"
#include "smmu.h"

/* ---------- пины TERT TDM (TLMM WEST, прямая запись — qcgpio эти пины не трогает) ---------- */
static VOID PinsSetup(PELISH_PLAT c)
{
    static const struct { ULONG gpio, cfg, io; } pins[] = {
        { 133, 0x2C4, 0x2 },   /* SCK  mi2s2_sck   func1, 8 мА, OE, high */
        { 134, 0x0C4, 0x0 },   /* DIN  mi2s2_data0 func1, 8 мА */
        { 135, 0x2C4, 0x2 },   /* WS   mi2s2_ws    func1, 8 мА, OE, high */
        { 137, 0x0CC, 0x0 },   /* DOUT mi2s2_data1 func3, 8 мА */
    };
    PHYSICAL_ADDRESS pa;
    PUCHAR base;
    ULONG before[10], after[10], i;
    pa.QuadPart = ELISH_TLMM_GPIO_CFG(133);
    base = (PUCHAR)MmMapIoSpaceEx(pa, 0x5000, PAGE_READWRITE | PAGE_NOCACHE);
    if (!base) { RegDw(c, L"PinStatus", 0xEEEE0010u); return; }
    for (i = 0; i < 5; i++) {
        before[2 * i]     = READ_REGISTER_ULONG((PULONG)(base + 0x1000 * i));
        before[2 * i + 1] = READ_REGISTER_ULONG((PULONG)(base + 0x1000 * i + 4));
    }
    for (i = 0; i < RTL_NUMBER_OF(pins); i++) {
        PUCHAR r = base + 0x1000 * (pins[i].gpio - 133);
        WRITE_REGISTER_ULONG((PULONG)(r + 4), pins[i].io);
        WRITE_REGISTER_ULONG((PULONG)r, pins[i].cfg);
    }
    for (i = 0; i < 5; i++) {
        after[2 * i]     = READ_REGISTER_ULONG((PULONG)(base + 0x1000 * i));
        after[2 * i + 1] = READ_REGISTER_ULONG((PULONG)(base + 0x1000 * i + 4));
    }
    MmUnmapIoSpace(base, 0x5000);
    RegBin(c, L"PinsBefore", before, sizeof(before));   /* gpio133..137: {cfg, io} */
    RegBin(c, L"PinsAfter", after, sizeof(after));
    RegDw(c, L"PinStatus", 0);
}

/* ---------- AFE: этап 1a (как в elishaud) ---------- */
static BOOLEAN AfeBringUp(PELISH_PLAT c)
{
    ULONG st, afeApi = 0, i;

    /* A1: GET_STATE до готовности (3 с) */
    for (i = 0; i < 30; i++) {
        aud_hdr_only(c->TxBuf, APR_SVC_ADSP_CORE, AVCS_CMD_ADSP_EVENT_GET_STATE);
        st = AprCmd(c, sizeof(apr_hdr_t), NULL, 500);
        if (st == 0 && c->RspOpcode == AVCS_CMDRSP_ADSP_EVENT_GET_STATE && c->RspLen >= 4 && *(ULONG *)c->Rsp == 1)
            break;
        if (!SleepMs(c, 100)) return FALSE;
    }
    RegDw(c, L"AvcsState", c->RspLen >= 4 ? *(ULONG *)c->Rsp : st);
    if (i == 30) return FALSE;
    SetStage(c, 10);

    /* A2: версии API */
    aud_hdr_only(c->TxBuf, APR_SVC_ADSP_CORE, AVCS_CMD_GET_FWK_VERSION);
    st = AprCmd(c, sizeof(apr_hdr_t), L"R_FwkVer", 1000);
    if (st == 0 && c->RspOpcode == AVCS_CMDRSP_GET_FWK_VERSION && c->RspLen >= sizeof(avcs_get_fwk_version_t)) {
        avcs_get_fwk_version_t *v = (avcs_get_fwk_version_t *)c->Rsp;
        avs_svc_api_info_t *si = (avs_svc_api_info_t *)(v + 1);
        RegBin(c, L"FwkVersion", c->Rsp, c->RspLen);
        for (i = 0; i < v->num_services && (PUCHAR)(si + i + 1) <= c->Rsp + c->RspLen; i++)
            if (si[i].service_id == APRV2_IDS_SERVICE_ID_ADSP_AFE_V) afeApi = si[i].api_version;
    }
    RegDw(c, L"AfeApi", afeApi);
    SetStage(c, 11);

    PinsSetup(c);
    SetStage(c, 12);

    /* B1 клок → B2 группа → B4 включить группу → B5 порт → B6 слоты → B8 старт */
    st = AprCmd(c, aud_clock_set(c->TxBuf, ELISH_TDM_BCLK_HZ, 1), L"R_ClockSet", 2000);
    if (st) return FALSE;
    c->Started |= 1;
    SetStage(c, 13);
    st = AprCmd(c, aud_group_cfg(c->TxBuf), L"R_GroupCfg", 2000);
    if (st) return FALSE;
    SetStage(c, 14);
    st = AprCmd(c, aud_group_enable(c->TxBuf, 1), L"R_GroupEnable", 2000);
    if (st) return FALSE;
    c->Started |= 2;
    SetStage(c, 15);
    st = AprCmd(c, aud_port_tdm_cfg(c->TxBuf), L"R_PortTdmCfg", 2000);
    if (st) return FALSE;
    SetStage(c, 16);
    st = AprCmd(c, aud_slot_map(c->TxBuf, afeApi >= AFE_API_VERSION_V3), L"R_SlotMap", 2000);
    RegDw(c, L"SlotMapVer", afeApi >= AFE_API_VERSION_V3 ? 2 : 1);
    if (st) return FALSE;
    SetStage(c, 17);
    st = AprCmd(c, aud_port_cmd(c->TxBuf, AFE_PORT_CMD_DEVICE_START), L"R_DevStart", 2000);
    if (st) return FALSE;
    c->Started |= 4;
    SetStage(c, 18);
    return TRUE;
}

static VOID AfeTeardown(PELISH_PLAT c)
{
    if (c->Started & 4) AprCmd(c, aud_port_cmd(c->TxBuf, AFE_PORT_CMD_DEVICE_STOP), NULL, 1000);
    if (c->Started & 2) AprCmd(c, aud_group_enable(c->TxBuf, 0), NULL, 1000);
    if (c->Started & 1) AprCmd(c, aud_clock_set(c->TxBuf, ELISH_TDM_BCLK_HZ, 0), NULL, 1000);
    c->Started = 0;
}

/* ---------- громкость ---------- */
static VOID AmpLock(PELISH_PLAT c)   { KeWaitForSingleObject(&c->AmpLock, Executive, KernelMode, FALSE, NULL); }
static VOID AmpUnlock(PELISH_PLAT c) { KeReleaseMutex(&c->AmpLock, FALSE); }

/* значение AMP_DIG_VOL_CTRL для канала (0 = левый, 1 = правый) */
static ULONG VolReg(PELISH_PLAT c, ULONG ch)
{
    LONG v = c->Vol[ch];
    if (c->Mute[ch]) return CS35L41_DIG_VOL_MUTE_REG(CS35L41_AMP_SFT_RAMP_4MS);
    if (v > ELW_VOL_MAX_DB * 65536) v = ELW_VOL_MAX_DB * 65536;   /* повторная страховка потолка */
    if (v < ELW_VOL_MIN_DB * 65536) v = ELW_VOL_MIN_DB * 65536;
    return CS35L41_DIG_VOL_REG(v / 8192, CS35L41_AMP_SFT_RAMP_4MS);  /* 1/65536 дБ → 1/8 дБ */
}
/* канал усилителя: RX1-слот из исправленной таблицы (B* = 1 правый, T* = 0 левый) */
static ULONG AmpChannel(ULONG i) { return elish_amps[i].stage1_rx1 ? 1u : 0u; }

/* AMP_DIG_VOL_CTRL для усилителя i с учётом его режима: этап 1 — потолок −6 дБ (как раньше),
 * DSP — потолок VolMaxDb (DspVolCeilAttDb), MUTED — всегда mute */
static ULONG VolRegAmp(PELISH_PLAT c, ULONG i)
{
    ULONG ch = AmpChannel(i);
    LONG v = c->Vol[ch], mx;
    if (c->AmpMode[i] == ELW_AM_MUTED) return CS35L41_DIG_VOL_MUTE_REG(CS35L41_AMP_SFT_RAMP_4MS);
    if (c->AmpMode[i] != ELW_AM_DSP) return VolReg(c, ch);
    if (c->Mute[ch]) return CS35L41_DIG_VOL_MUTE_REG(CS35L41_AMP_SFT_RAMP_4MS);
    mx = c->VolMaxDb > 0 ? 0 : c->VolMaxDb;            /* выше 0 дБ цифры — никогда */
    if (v > mx * 65536) v = mx * 65536;
    if (v < ELW_VOL_MIN_DB * 65536) v = ELW_VOL_MIN_DB * 65536;
    return CS35L41_DIG_VOL_REG(v / 8192, CS35L41_AMP_SFT_RAMP_4MS);
}

#include "dsp.h"

/* под AmpLock: записать громкость во все включённые усилители, где она изменилась.
 * D2: усилители с AmpMode MUTED/OFF не трогаем и громкость на заглушенных не поднимаем —
 * mute после DspPlayStop (DspLife, поток стоит) и после отказа монитора (MUTED) держится до
 * легитимного старта: run-фронт зовёт DspPlayStart (AmpVolCur=MUTE) и затем ApplyVolumes. */
static VOID ApplyVolumes(PELISH_PLAT c)
{
    ULONG i;
    for (i = 0; i < 8; i++) {
        ULONG reg;
        WDFIOTARGET t;
        if (!(c->AmpOn & (1u << i))) continue;
        if (c->AmpMode[i] == ELW_AM_MUTED || c->AmpMode[i] == ELW_AM_OFF) continue;   /* [D2] */
        if (c->DspLife && !c->DspPlayOn && c->AmpMode[i] == ELW_AM_DSP) continue;      /* [D2] */
        reg = VolRegAmp(c, i);
        if (reg == c->AmpVolCur[i]) continue;
        t = AmpOpen(c, i);
        if (!t) { c->VolErr++; continue; }
        if (AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, reg)) {
            c->AmpVolCur[i] = reg;
            c->VolWrites++;
        } else {
            c->VolErr++;
        }
        WdfIoTargetClose(t);
        WdfObjectDelete(t);
    }
}

static VOID VolWorker(PVOID ctx)
{
    PELISH_PLAT c = (PELISH_PLAT)ctx;
    for (;;) {
        PVOID objs[2];
        NTSTATUS s;
        LARGE_INTEGER to;
        /* монитор DSP (DspMonMs) — только если хоть один усилитель в DSP-режиме */
        BOOLEAN mon = c->DspEnable && (c->DspMonMs || c->DspRaw) && c->DspOkMask;
        /* DspRawDump = 1: просыпаемся чаще (≤ 250 мс), монитор при этом идёт по-прежнему раз в DspMonMs */
        ULONG waitMs = c->DspRaw ? ((c->DspMonMs && c->DspMonMs < 250) ? c->DspMonMs : 250) : c->DspMonMs;
        objs[0] = &c->EvStop; objs[1] = &c->EvVol;
        to.QuadPart = -10000LL * (LONGLONG)waitMs;
        s = KeWaitForMultipleObjects(2, objs, WaitAny, Executive, KernelMode, FALSE, mon ? &to : NULL, NULL);
        if (s == STATUS_TIMEOUT) {
            if (!c->DspRaw) { DspMonitor(c); continue; }          /* как раньше */
            DspRawTick(c);
            if (c->DspMonMs) {
                LARGE_INTEGER now = KeQueryPerformanceCounter(NULL);
                if (!c->DspMonLast || (ULONG)((now.QuadPart - c->DspMonLast) * 1000 / c->Freq) >= c->DspMonMs) {
                    c->DspMonLast = now.QuadPart;
                    DspMonitor(c);
                }
            }
            continue;
        }
        if (s != STATUS_WAIT_1) break;
        if (!c->AmpsReady) continue;
        AmpLock(c);
        if (c->AmpsReady) ApplyVolumes(c);
        AmpUnlock(c);
        RegDw(c, L"VolWrites", c->VolWrites);
        RegDw(c, L"VolErr", c->VolErr);
        RegDw(c, L"VolRegL", VolReg(c, 0));
        RegDw(c, L"VolRegR", VolReg(c, 1));
        if (c->DspOkMask) {
            ULONG i;
            for (i = 0; i < 8; i++)
                if (c->AmpMode[i] == ELW_AM_DSP) { RegDw(c, AmpChannel(i) ? L"VolRegDspR" : L"VolRegDspL", VolRegAmp(c, i)); }
        }
    }
    PsTerminateSystemThread(STATUS_SUCCESS);
}

/* все усилители по AmpMask (по умолчанию все 8), громкость — текущая по каналу; AMP_GAIN = 0 */
static VOID AmpsUp(PELISH_PLAT c)
{
    ULONG mask = RegGet(c, L"AmpMask", 0xFF);
    ULONG i, ok = 0;
    RegDw(c, L"AmpConn", c->NConn);
    AmpLock(c);
    if (c->DspEnable) {
        DspAmpsUp(c, mask, &ok);               /* этап 3 (dsp.h); вне DspMask — ровно этап 1 */
    } else {
        for (i = 0; i < 8; i++) {
            ULONG reg = VolReg(c, AmpChannel(i));
            if ((mask & (1u << i)) && AmpUp(c, i, reg, ELISH_STAGE1_AMP_GAIN) == 0) {
                ok |= 1u << i;
                c->AmpVolCur[i] = reg;
                c->AmpMode[i] = ELW_AM_STAGE1;
            }
        }
    }
    c->AmpsReady = TRUE;
    AmpUnlock(c);
    KeSetEvent(&c->EvVol, IO_NO_INCREMENT, FALSE);   /* догнать изменения, пришедшие во время bring-up */
    RegDw(c, L"AmpUpMask", ok);
    RegDw(c, L"AmpOnMask", c->AmpOn);
    SetStage(c, 19);
}
static VOID AmpsDown(PELISH_PLAT c)
{
    ULONG i;
    AmpLock(c);
    c->AmpsReady = FALSE;
    for (i = 0; i < 8; i++) {
        if (!(c->AmpOn & (1u << i))) continue;
        if (c->DspCoreMask & (1u << i)) DspAmpDown(c, i);   /* PAUSE, power-down, стоп ядра */
        else AmpDown(c, i);
    }
    c->DspCoreMask = 0;
    AmpUnlock(c);
}

/* ---------- кольцо ---------- */
/* Копирование 32-битными выровненными записями: кольцо некэшируемое (на ARM64 может быть Device-
 * памятью, где memcpy с невыровненными хвостами/DC ZVA недопустим). volatile — чтобы компилятор
 * не превратил цикл в memcpy/memset. Все смещения и длины кратны 4. */
static VOID Copy32(volatile ULONG *d, const ULONG *s, ULONG n)
{
    while (n--) *d++ = *s++;
}
static VOID Zero32(volatile ULONG *d, ULONG n)
{
    while (n--) *d++ = 0;
}

/* под Lock: n байт из буфера WaveRT (с позиции src) в кольцо (с RingWr) */
static VOID RingAppendLocked(PELISH_PLAT c, ULONGLONG src, ULONG n, BOOLEAN silence)
{
    ULONG so = silence ? 0 : (ULONG)(src % c->BufSize);
    ULONG ro = (ULONG)(c->RingWr % c->RingCap);
    c->RingWr += n;
    while (n) {
        ULONG k = n;
        if (k > c->RingCap - ro) k = c->RingCap - ro;
        if (!silence && k > c->BufSize - so) k = c->BufSize - so;
        if (silence) Zero32((volatile ULONG *)(c->Ring + ro), k / 4);
        else         Copy32((volatile ULONG *)(c->Ring + ro), (const ULONG *)(c->Buf + so), k / 4);
        n -= k;
        ro += k; if (ro == c->RingCap) ro = 0;
        if (!silence) { so += k; if (so == c->BufSize) so = 0; }
    }
}

/* время → байты потока (кратно кадру) без переполнения */
static ULONGLONG TicksToBytes(PELISH_PLAT c, LONGLONG dt)
{
    ULONGLONG q = (ULONGLONG)dt / (ULONGLONG)c->Freq, r = (ULONGLONG)dt % (ULONGLONG)c->Freq;
    return (q * ELW_RATE + r * ELW_RATE / (ULONGLONG)c->Freq) * ELW_FRAME_BYTES;
}
static LONGLONG BytesToTicks(PELISH_PLAT c, ULONGLONG b)
{
    ULONGLONG f = b / ELW_FRAME_BYTES;
    return (LONGLONG)((f / ELW_RATE) * (ULONGLONG)c->Freq + (f % ELW_RATE) * (ULONGLONG)c->Freq / ELW_RATE);
}

/* завершённые периоды, не больше отправленных (лишний/повторный WRITE_DONE не должен освобождать чужой слот) */
static ULONGLONG DoneBytes(PELISH_PLAT c)
{
    ULONGLONG d = (ULONG)c->WrDone;
    if (d > c->Submitted) d = c->Submitted;
    return d * c->L;
}

/* под Lock: довести Pos до часов; всё, что позиция прошла, — в кольцо (или выбросить) */
static VOID CatchUpLocked(PELISH_PLAT c, LONGLONG now)
{
    ULONGLONG target, n;
    if (c->State != ELW_ST_RUN || !c->Buf || now <= c->T0) return;
    target = TicksToBytes(c, now - c->T0);
    if (target <= c->Pos) return;
    n = target - c->Pos;
    if (n > c->BufSize) {
        /* догоняем больше целого буфера (поток стоял): старое уже перезаписано, берём хвост */
        c->Discarded += n - c->BufSize;
        c->Pos = target - c->BufSize;
        n = c->BufSize;
    }
    if (c->RingOn) {
        ULONGLONG doneB = DoneBytes(c);
        ULONGLONG used = c->RingWr > doneB ? c->RingWr - doneB : 0;
        ULONGLONG room = used < c->RingCap ? c->RingCap - used : 0;
        ULONG take = (ULONG)(n < room ? n : room);
        if (take) RingAppendLocked(c, c->Pos, take, FALSE);
        if (take < n) c->Dropped += n - take;
    } else {
        c->Discarded += n;
    }
    c->Pos = target;
}

/* ---------- сессия ASM/ADM (только Worker, PASSIVE) ---------- */
/* FALSE = WRITE не ушёл: учёт слотов больше не надёжен, сессию нужно переоткрыть */
static BOOLEAN Submit(PELISH_PLAT c)
{
    ULONGLONG wr;
    KIRQL irql;
    KeAcquireSpinLock(&c->Lock, &irql);
    wr = c->RingWr;
    KeReleaseSpinLock(&c->Lock, irql);
    if ((c->Submitted + 1) * c->L > wr) return TRUE;
    _DataSynchronizationBarrier();     /* NC-записи кольца видны ADSP до команды WRITE */
    while ((c->Submitted + 1) * c->L <= wr) {
        ULONG slot = (ULONG)(c->Submitted % c->RingSlots);
        if (!AprPost(c, aud_asm_write(c->TxBuf, c->RingPa.LowPart + slot * c->L, ELISH_AUDIO_SID_BITS_MSW,
                                      c->MapHandle, c->L, (apr_u32)c->Submitted))) {
            c->PostErr++;
            return FALSE;
        }
        c->Submitted++;
    }
    return TRUE;
}

static VOID SessClose(PELISH_PLAT c)
{
    KIRQL irql;
    KeAcquireSpinLock(&c->Lock, &irql);
    c->RingOn = FALSE;
    KeReleaseSpinLock(&c->Lock, irql);
    if (c->SessBits & 2) AprCmd(c, aud_asm_close(c->TxBuf), L"R_AsmClose", 1000);
    if (c->SessBits & 4) AprCmd(c, aud_adm_close(c->TxBuf, c->Copp), L"R_AdmClose", 1000);
    c->SessBits = 0;
    c->SessOpen = FALSE;
    if (c->TimerRes) { ExSetTimerResolution(0, FALSE); c->TimerRes = FALSE; }
}

static BOOLEAN SessOpenNow(PELISH_PLAT c)
{
    ULONG st;
    KIRQL irql;
    c->SessRuns++;
    RegDw(c, L"SessRuns", c->SessRuns);
    st = AprCmd(c, aud_asm_open_write(c->TxBuf, ELW_BITS, ASM_STREAM_POSTPROCOPO_ID_NONE), L"R_AsmOpen", 2000);
    if (st) goto fail;
    c->SessBits |= 2;
    st = AprCmd(c, aud_adm_open(c->TxBuf), L"R_AdmOpen", 2000);
    if (st || c->RspOpcode != ADM_CMDRSP_DEVICE_OPEN_V5 || c->RspLen < 8) { RegDw(c, L"R_AdmOpenOp", c->RspOpcode); goto fail; }
    RegDw(c, L"R_AdmOpenSt", ((ULONG *)c->Rsp)[0]);
    if (((ULONG *)c->Rsp)[0]) goto fail;
    c->Copp = *(USHORT *)(c->Rsp + 4);
    c->SessBits |= 4;
    RegDw(c, L"CoppId", c->Copp);
    if (AprCmd(c, aud_adm_map(c->TxBuf, c->Copp), L"R_AdmMap", 2000)) goto fail;
    if (AprCmd(c, aud_asm_fmt(c->TxBuf, ELW_BITS), L"R_AsmFmt", 2000)) goto fail;
    if (AprCmd(c, aud_asm_run(c->TxBuf), L"R_AsmRun", 2000)) goto fail;

    /* новое кольцо: Q периодов тишины вперёд (ADSP заполняет свой конвейер ими, а не данными) */
    c->Submitted = 0;
    InterlockedExchange(&c->WrDone, 0);
    InterlockedExchange(&c->Underflow, 0);
    InterlockedExchange(&c->WrErr, 0);
    c->HeldMin = 0xFFFFFFFF; c->HeldMax = 0;
    KeAcquireSpinLock(&c->Lock, &irql);
    c->RingWr = 0;
    RingAppendLocked(c, 0, c->Q * c->L, TRUE);
    c->RingOn = TRUE;
    KeReleaseSpinLock(&c->Lock, irql);
    c->SessOpen = TRUE;
    if (!c->TimerRes) { ExSetTimerResolution(10000, TRUE); c->TimerRes = TRUE; }   /* 1 мс для тиков */
    if (!Submit(c)) goto fail;
    SetStage(c, 41);
    return TRUE;
fail:
    c->SessErr++;
    RegDw(c, L"SessErr", c->SessErr);
    SessClose(c);
    SetStage(c, 49);
    return FALSE;
}

/* тик сессии: догнать позицию, подстраховать/подстроить очередь ADSP, отправить готовые периоды */
static BOOLEAN Tick(PELISH_PLAT c)
{
    KIRQL irql;
    ULONGLONG doneB, held, infl;
    LARGE_INTEGER now = KeQueryPerformanceCounter(NULL);
    KeAcquireSpinLock(&c->Lock, &irql);
    CatchUpLocked(c, now.QuadPart);
    doneB = DoneBytes(c);
    held = (c->RingWr / c->L) * c->L;                       /* целые периоды: будут у ADSP после Submit */
    held = held > doneB ? held - doneB : 0;
    infl = c->RingWr > doneB ? c->RingWr - doneB : 0;       /* + недособранный период */
    if (c->TopUp) {
        /* после паузы у ADSP ~1 период тишины: дополнить до Q, чтобы не жить на грани underflow */
        while (infl + c->L <= (ULONGLONG)c->Q * c->L && c->RingCap - infl >= c->L) {
            RingAppendLocked(c, 0, c->L, TRUE);
            infl += c->L; held += c->L;
            c->SilenceIns++;
        }
        c->TopUp = FALSE;
    }
    if (held < c->L) {
        /* ADSP почти пуст: вставить период тишины, иначе underflow */
        if (c->RingCap - infl >= c->L) { RingAppendLocked(c, 0, c->L, TRUE); c->SilenceIns++; }
    } else if (c->State != ELW_ST_RUN) {
        /* пауза: только тишина по мере надобности, часы не трогаем */
    } else if (infl < (ULONGLONG)(c->Q - 1) * c->L) {
        c->T0 -= c->TrimTicks; c->TrimUp++;        /* часы чуть вперёд — audiodg даст данные раньше */
    } else if (infl > (ULONGLONG)(c->Q + 1) * c->L) {
        c->T0 += c->TrimTicks; c->TrimDown++;      /* часы чуть назад */
    }
    KeReleaseSpinLock(&c->Lock, irql);
    if (held < c->HeldMin) c->HeldMin = (ULONG)held;
    if (held > c->HeldMax) c->HeldMax = (ULONG)held;
    c->Ticks++;
    return Submit(c);
}

static VOID StreamReport(PELISH_PLAT c)
{
    HANDLE h = RegOpen(c, KEY_WRITE);
    if (!h) return;
    RegDwH(h, L"StrSubmitted", (ULONG)c->Submitted);
    RegDwH(h, L"StrWrDone", (ULONG)c->WrDone);
    RegDwH(h, L"StrWrErr", (ULONG)c->WrErr);
    RegDwH(h, L"StrWrStatus", c->WrStatus);
    RegDwH(h, L"StrUnderflow", (ULONG)c->Underflow);
    RegDwH(h, L"StrSilenceIns", c->SilenceIns);
    RegDwH(h, L"StrTrimUp", c->TrimUp);
    RegDwH(h, L"StrTrimDown", c->TrimDown);
    RegDwH(h, L"StrDropped", (ULONG)c->Dropped);
    RegDwH(h, L"StrDiscarded", (ULONG)c->Discarded);
    RegDwH(h, L"StrPostErr", c->PostErr);
    RegDwH(h, L"StrHeldMin", c->HeldMin);
    RegDwH(h, L"StrHeldMax", c->HeldMax);
    RegDwH(h, L"StrPos", (ULONG)c->Pos);
    RegDwH(h, L"StrTicks", c->Ticks);
    RegDwH(h, L"StrBufSize", c->BufSize);
    ZwClose(h);
}

/* ---------- bring-up ---------- */
static BOOLEAN BringUp(PELISH_PLAT c)
{
    NTSTATUS st = STATUS_UNSUCCESSFUL;
    glink_err_type ge;
    glink_open_config_type cfg;
    PHYSICAL_ADDRESS lo, hi, bd;
    ULONG i, smr, r;

    SetStage(c, 1);
    for (i = 0; i < 120; i++) {
        st = GlinkAcquireApiInterface(c->Device, &c->GlinkTarget, &c->Glink);
        if (NT_SUCCESS(st)) break;
        if (!SleepMs(c, 1000)) return FALSE;
    }
    RegDw(c, L"GlinkIfStatus", (ULONG)st);
    if (!NT_SUCCESS(st)) return FALSE;
    SetStage(c, 2);

    RtlZeroMemory(&c->LinkId, sizeof(c->LinkId));
    c->LinkId.version = GLINK_LINK_ID_VER;
    c->LinkId.xport = APR_GLINK_XPORT;
    c->LinkId.remote_ss = APR_GLINK_EDGE;
    c->LinkId.link_notifier = CbLink;
    ge = c->Glink.RegisterLinkStateCb(&c->LinkId, c);
    RegDw(c, L"GlinkErrLink", (ULONG)ge);
    if (ge != GLINK_STATUS_SUCCESS) return FALSE;
    if (!WaitEv(c, &c->EvLinkUp, 60000)) return FALSE;
    SetStage(c, 3);

    RtlZeroMemory(&cfg, sizeof(cfg));
    cfg.transport = APR_GLINK_XPORT;
    cfg.remote_ss = APR_GLINK_EDGE;
    cfg.name = APR_GLINK_CHANNEL;
    cfg.priv = c;
    cfg.notify_rx = CbRx;
    cfg.notify_tx_done = CbTxDone;
    cfg.notify_state = CbState;
    cfg.notify_rx_intent_req = CbIntentReq;
    cfg.notify_rx_abort = CbRxAbort;
    cfg.notify_tx_abort = CbTxAbort;
    cfg.rx_intent_req_timeout_ms = 2000;
    ge = c->Glink.Open(&cfg, &c->Ch);
    RegDw(c, L"GlinkErrOpen", (ULONG)ge);
    if (ge != GLINK_STATUS_SUCCESS) { c->Ch = NULL; return FALSE; }
    if (!WaitEv(c, &c->EvConnected, 30000)) return FALSE;
    SetStage(c, 4);
    for (i = 0; i < APR_RX_INTENT_COUNT; i++) {
        ge = c->Glink.QueueRxIntent(c->Ch, NULL, APR_RX_INTENT_SIZE);
        if (ge != GLINK_STATUS_SUCCESS) { RegDw(c, L"GlinkErrIntent", (ULONG)ge); break; }
    }
    SetStage(c, 5);

    if (!AfeBringUp(c)) return FALSE;
    AmpsUp(c);          /* TDM уже идёт: PLL усилителей ловит SCLK */

    /* SMMU для SID 0x1801, затем кольцо и ASM mmap (один раз на всё время работы) */
    smr = SmmuAdspRule(c);
    RegDw(c, L"SmmuRule", smr);
    if (smr >= 0x1000) return FALSE;
    SetStage(c, 30);

    lo.QuadPart = 0; hi.QuadPart = 0xFFFFFFFFLL; bd.QuadPart = 0;
    c->Ring = (PUCHAR)MmAllocateContiguousNodeMemory(RING_BYTES, lo, hi, bd, PAGE_READWRITE | PAGE_NOCACHE, MM_ANY_NODE_OK);
    if (!c->Ring) { RegDw(c, L"RingAlloc", 0xEEEE0300); return FALSE; }
    c->RingPa = MmGetPhysicalAddress(c->Ring);
    RegDw(c, L"RingPa", c->RingPa.LowPart);
    Zero32((volatile ULONG *)c->Ring, RING_BYTES / 4);
    c->RingSlots = RING_BYTES / c->L;
    c->RingCap = c->RingSlots * c->L;
    RegDw(c, L"RingSlots", c->RingSlots);

    r = AprCmd(c, aud_asm_mmap(c->TxBuf, c->RingPa.LowPart, ELISH_AUDIO_SID_BITS_MSW, RING_BYTES), L"R_AsmMmap", 2000);
    if (r || c->RspOpcode != ASM_CMDRSP_SHARED_MEM_MAP_REGIONS || c->RspLen < 4) return FALSE;
    c->MapHandle = *(ULONG *)c->Rsp;
    RegDw(c, L"MapHandle", c->MapHandle);
    SetStage(c, 31);
    return TRUE;
}

static VOID BringUpLog(PELISH_PLAT c)
{
    LONG i;
    RegDw(c, L"RxCount", (ULONG)c->RxCount);
    RegDw(c, L"EvtCount", (ULONG)c->EvtCount);
    RegDw(c, L"ChState", (ULONG)c->ChState);
    for (i = 0; i < RX_SLOTS && i < c->RxCount; i++) {
        WCHAR nm[8] = L"Rx00";
        nm[2] = (WCHAR)(L'0' + i / 10); nm[3] = (WCHAR)(L'0' + i % 10);
        RegBin(c, nm, c->Rx[i], c->RxLen[i] < RX_SAVE ? c->RxLen[i] : RX_SAVE);
    }
}

/* ---------- рабочий поток ---------- */
static VOID Worker(PVOID ctx)
{
    PELISH_PLAT c = (PELISH_PLAT)ctx;
    ULONG lastRep = 0, repTicks;

    c->PeriodMs = RegGet(c, L"PeriodMs", DEF_PERIOD_MS);
    if (c->PeriodMs < 5) c->PeriodMs = 5;
    if (c->PeriodMs > 20) c->PeriodMs = 20;
    c->L = c->PeriodMs * (ELW_RATE / 1000) * ELW_FRAME_BYTES;
    c->Q = RegGet(c, L"QueuePeriods", DEF_QUEUE);
    if (c->Q < 2) c->Q = 2;
    if (c->Q > 6) c->Q = 6;                   /* Q+2 слотов должно влезать в кольцо (≥ 8 при 20 мс) */
    c->TrimTicks = c->Freq * (LONGLONG)RegGet(c, L"TrimUs", DEF_TRIM_US) / 1000000;
    c->IdleMax = RegGet(c, L"PauseKeepMs", 10000) / c->PeriodMs;
    repTicks = RegGet(c, L"ReportMs", 1000) / c->PeriodMs;   /* 0 = отчёт Str* только при закрытии сессии */
    RegDw(c, L"CfgPeriodMs", c->PeriodMs);
    RegDw(c, L"CfgQueue", c->Q);

    if (BringUp(c)) {
        c->Ready = TRUE;
        SetStage(c, 40);
    }
    BringUpLog(c);
    DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL, "elishwav: bring-up stage %u\n", c->Stage);

    if (c->Ready) {
        KeSetPriorityThread(KeGetCurrentThread(), LOW_REALTIME_PRIORITY + 4);
        for (;;) {
            PVOID objs[2];
            LARGE_INTEGER to;
            NTSTATUS s;
            BOOLEAN run;
            objs[0] = &c->EvStop; objs[1] = &c->EvCmd;
            to.QuadPart = -10000LL * (LONGLONG)c->PeriodMs;
            s = KeWaitForMultipleObjects(2, objs, WaitAny, Executive, KernelMode, FALSE,
                                         c->SessOpen ? &to : NULL, NULL);
            if (s == STATUS_WAIT_0) break;
            run = (c->State == ELW_ST_RUN) && c->Buf != NULL;
            /* фронт потока → жизненный цикл DSP (DspLife=1) [HDA play_start/pause_done]: под AmpLock,
             * не под спинлоком и не в StateChange (mailbox/I2C занимают мс); только биты DspOkMask;
             * возврат из PAUSE (TopUp) — тот же фронт !run→run. Уровни — только ApplyVolumes. */
            if (c->DspLife && run != c->DspPlayOn) {
                ULONG i, us;
                LARGE_INTEGER pt0;
                AmpLock(c);
                if (c->AmpsReady) {
                    pt0 = KeQueryPerformanceCounter(NULL);          /* D4: замер фронта */
                    for (i = 0; i < 8; i++) {
                        if (!(c->DspOkMask & (1u << i)) || c->AmpMode[i] != ELW_AM_DSP) continue;
                        if (run) DspPlayStart(c, i);
                        else     DspPlayStop(c, i);
                    }
                    us = UsSince(c, pt0.QuadPart);
                    if (run) {
                        if (us > c->DspPlayStartUs) c->DspPlayStartUs = us;
                        RegDw(c, L"DspPlayStartUs", c->DspPlayStartUs);
                    } else {
                        if (us > c->DspPlayStopUs) c->DspPlayStopUs = us;
                        RegDw(c, L"DspPlayStopUs", c->DspPlayStopUs);
                    }
                    /* [1] флаг строго ДО ApplyVolumes: иначе [D2] пропускает DSP-усилители при !DspPlayOn
                     * и после DspPlayStart размьюта не происходит. Стоп-фронт: ApplyVolumes не зовём
                     * вовсе — громкость на стопе не поднимаем. */
                    c->DspPlayOn = run;
                    if (run) ApplyVolumes(c);
                } else {
                    c->DspPlayOn = run;
                }
                AmpUnlock(c);
            }
            if (run) {
                if (!c->SessOpen && !c->SessFailed) {
                    if (!SessOpenNow(c)) c->SessFailed = TRUE;
                } else if (c->SessOpen && c->IdleTicks) {
                    c->TopUp = TRUE;                 /* возврат из PAUSE: очередь снова до Q */
                }
                c->IdleTicks = 0;
            } else {
                c->SessFailed = FALSE;
                if (c->SessOpen) {
                    /* PAUSE держит сессию (быстрый повторный RUN), STOP/закрытие/долгая пауза — закрывают */
                    BOOLEAN keep = c->State == ELW_ST_PAUSE && c->Buf != NULL && c->IdleTicks < c->IdleMax;
                    c->IdleTicks++;
                    if (!keep) {
                        SessClose(c); StreamReport(c); SmmuReport(c); SetStage(c, 42);
                        c->IdleTicks = 0;
                    }
                }
            }
            if (c->SessOpen) {
                if (!Tick(c)) {
                    /* WRITE не ушёл — переоткрыть сессию на следующем проходе (если и это не выйдет — SessFailed) */
                    SessClose(c); StreamReport(c); SetStage(c, 43);
                    KeSetEvent(&c->EvCmd, IO_NO_INCREMENT, FALSE);
                } else if (repTicks && c->Ticks - lastRep >= repTicks) {
                    lastRep = c->Ticks;
                    StreamReport(c);
                }
            }
        }
    } else {
        KeWaitForSingleObject(&c->EvStop, Executive, KernelMode, FALSE, NULL);
    }

    /* teardown: ожидания уже без EvStop */
    c->Stopping = TRUE;
    c->Ready = FALSE;
    if (c->SessOpen) { SessClose(c); StreamReport(c); }
    AmpsDown(c);
    if (c->Ch && c->MapHandle) { AprCmd(c, aud_asm_unmap(c->TxBuf, c->MapHandle), NULL, 1000); c->MapHandle = 0; }
    if (c->Ch && c->Started) AfeTeardown(c);
    PsTerminateSystemThread(STATUS_SUCCESS);
}

/* ---------- API для PortCls ---------- */
NTSTATUS PlatCreate(PELISH_PLAT *Out)
{
    PELISH_PLAT c = (PELISH_PLAT)ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(ELISH_PLAT), TAG);
    LARGE_INTEGER f;
    *Out = NULL;
    if (!c) return STATUS_INSUFFICIENT_RESOURCES;
    KeInitializeEvent(&c->EvStop, NotificationEvent, FALSE);
    KeInitializeEvent(&c->EvLinkUp, NotificationEvent, FALSE);
    KeInitializeEvent(&c->EvConnected, NotificationEvent, FALSE);
    KeInitializeEvent(&c->EvTxDone, NotificationEvent, FALSE);
    KeInitializeEvent(&c->EvRsp, NotificationEvent, FALSE);
    KeInitializeEvent(&c->EvCmd, SynchronizationEvent, FALSE);
    KeInitializeEvent(&c->EvDisc, NotificationEvent, FALSE);
    c->ChState = -1;
    KeInitializeEvent(&c->EvVol, SynchronizationEvent, FALSE);
    KeInitializeMutex(&c->AmpLock, 0);
    KeInitializeSpinLock(&c->Lock);
    KeQueryPerformanceCounter(&f);
    c->Freq = f.QuadPart ? f.QuadPart : 1;
    c->Vol[0] = c->Vol[1] = ELW_VOL_DEF_DB * 65536;
    c->VolMaxDb = ELW_VOL_MAX_DB;
    c->PeriodMs = DEF_PERIOD_MS;
    c->L = DEF_PERIOD_MS * (ELW_RATE / 1000) * ELW_FRAME_BYTES;
    c->Q = DEF_QUEUE;
    *Out = c;
    return STATUS_SUCCESS;
}

VOID PlatSetDevice(PELISH_PLAT c, PVOID WdfDevice, PDEVICE_OBJECT Pdo)
{
    c->Device = (WDFDEVICE)WdfDevice;
    c->Pdo = Pdo;
}

VOID PlatSetConnections(PELISH_PLAT c, ULONG Count, const LARGE_INTEGER *Ids)
{
    ULONG i;
    if (c->Running) return;
    c->NConn = Count > 8 ? 8 : Count;
    for (i = 0; i < c->NConn; i++) c->ConnId[i] = Ids[i];
}

static NTSTATUS StartThread(PELISH_PLAT c, PKSTART_ROUTINE fn, PETHREAD *out)
{
    HANDLE th;
    NTSTATUS st = PsCreateSystemThread(&th, THREAD_ALL_ACCESS, NULL, NULL, NULL, fn, c);
    if (!NT_SUCCESS(st)) return st;
    st = ObReferenceObjectByHandle(th, THREAD_ALL_ACCESS, *PsThreadType, KernelMode, (PVOID *)out, NULL);
    ZwClose(th);
    return st;
}

NTSTATUS PlatStart(PELISH_PLAT c)
{
    NTSTATUS st;
    if (c->Running) return STATUS_SUCCESS;
    if (!c->Device) return STATUS_INVALID_DEVICE_STATE;
    /* состояние предыдущего запуска (после STOP_DEVICE) */
    KeClearEvent(&c->EvStop); KeClearEvent(&c->EvLinkUp); KeClearEvent(&c->EvConnected);
    c->Stopping = FALSE; c->Ready = FALSE; c->Started = 0; c->Stage = 0;
    c->Ch = NULL; c->MapHandle = 0; c->SessOpen = FALSE; c->SessFailed = FALSE; c->SessBits = 0;
    c->RxCount = 0; c->EvtCount = 0; c->AmpOn = 0; c->AmpsReady = FALSE;
    c->ChState = -1; KeClearEvent(&c->EvDisc);
    RtlZeroMemory(c->AmpVolCur, sizeof(c->AmpVolCur));
    RtlZeroMemory(c->AmpMode, sizeof(c->AmpMode));
    RtlZeroMemory(c->DspTempMax, sizeof(c->DspTempMax));
    RtlZeroMemory(c->DspIoFail, sizeof(c->DspIoFail));
    RtlZeroMemory(c->DspExcMax, sizeof(c->DspExcMax));
    RtlZeroMemory(c->DspPwrMax, sizeof(c->DspPwrMax));
    RtlZeroMemory(c->DspPwrNz, sizeof(c->DspPwrNz));
    RtlZeroMemory(c->DspVlowTicks, sizeof(c->DspVlowTicks));
    RtlZeroMemory(c->DspTempChg, sizeof(c->DspTempChg));
    RtlZeroMemory(c->DspTempPrev, sizeof(c->DspTempPrev));
    RtlZeroMemory(c->DspPlayStarts, sizeof(c->DspPlayStarts));
    RtlZeroMemory(c->DspPlayStops, sizeof(c->DspPlayStops));
    RtlZeroMemory(c->DspMboxErr, sizeof(c->DspMboxErr));
    RtlZeroMemory(c->DspEnErr, sizeof(c->DspEnErr));
    c->DspPlayStartUs = c->DspPlayStopUs = 0;
    c->DspPlayOn = FALSE;
    c->DspStopMask = 0;   /* [2] ни один усилитель ещё не остановлен */
    c->DspOkMask = c->DspFailMask = c->DspFaultMask = c->DspCoreMask = 0;
    DspReadCfg(c);                     /* до создания Topology: от неё зависит диапазон громкости */
    RegDw(c, L"DrvVersion", 0x00010302);   /* 1.3.2: этап 3 + диагностика «нет звука» + DspRawDump; при DspEnable = 0 поведение 1.0 */
    RegDw(c, L"DspCfgEnable", c->DspEnable);
    if (c->DspEnable) {
        RegDw(c, L"DspCfgMask", c->DspMask);
        RegDw(c, L"DspCfgGain", c->DspGain);
        RegDw(c, L"DspCfgCeilAttDb", c->DspAtt);
        RegDw(c, L"DspCfgBoostMv", c->DspBstMv);
        RegDw(c, L"DspCfgRxMode", c->DspRxMode);
        RegDw(c, L"DspCfgChunk", c->DspChunk);
        RegDw(c, L"DspCfgVerify", c->DspVerify);
        RegDw(c, L"DspCfgDacSrc", c->DspDacSrc);
        RegDw(c, L"DspCfgAspTx", c->DspAspTx);
        RegDw(c, L"DspCfgNoiseGate", c->DspNg);
        RegDw(c, L"DspCfgFsMon", c->DspFsMon);
        RegDw(c, L"DspCfgDiag", c->DspDiag);
        RegDw(c, L"DspCfgRawDump", c->DspRaw);
        RegDw(c, L"DspCfgRawDelayMs", c->DspRawDelay);
        RegDw(c, L"DspCfgLife", c->DspLife);
        RegBin(c, L"DspCfgCalR", c->CalR, sizeof(c->CalR));
    }
    if (c->Vol[0] > c->VolMaxDb * 65536) c->Vol[0] = c->VolMaxDb * 65536;
    if (c->Vol[1] > c->VolMaxDb * 65536) c->Vol[1] = c->VolMaxDb * 65536;
    st = StartThread(c, Worker, &c->Thread);
    if (!NT_SUCCESS(st)) { c->Thread = NULL; return st; }
    st = StartThread(c, VolWorker, &c->VolThread);
    if (!NT_SUCCESS(st)) c->VolThread = NULL;      /* без него громкость не меняется, но звук есть */
    c->Running = TRUE;
    return STATUS_SUCCESS;
}

VOID PlatStop(PELISH_PLAT c)
{
    if (!c->Running) return;
    KeSetEvent(&c->EvStop, IO_NO_INCREMENT, FALSE);
    if (c->VolThread) {
        KeWaitForSingleObject(c->VolThread, Executive, KernelMode, FALSE, NULL);
        ObDereferenceObject(c->VolThread);
        c->VolThread = NULL;
    }
    if (c->Thread) {
        KeWaitForSingleObject(c->Thread, Executive, KernelMode, FALSE, NULL);
        ObDereferenceObject(c->Thread);
        c->Thread = NULL;
    }
    if (c->Ch) {
        /* close асинхронный: ждём LOCAL_DISCONNECTED не дольше 2 с */
        LARGE_INTEGER d; d.QuadPart = -10000LL * 100;
        /* close асинхронный: ждём LOCAL_DISCONNECTED (событие) до 2 с; без подтверждения — не освобождать c */
        LARGE_INTEGER to; to.QuadPart = -10000LL * 2000;
        glink_err_type ge;
        InterlockedExchange(&c->ChState, -1);
        KeClearEvent(&c->EvDisc);
        ge = c->Glink.Close(c->Ch);
        if (ge != GLINK_STATUS_SUCCESS ||
            KeWaitForSingleObject(&c->EvDisc, Executive, KernelMode, FALSE, &to) != STATUS_SUCCESS) {
            c->Leak = TRUE;
            DbgPrintEx(DPFLTR_IHVDRIVER_ID, DPFLTR_ERROR_LEVEL, "elishwav: glink close not confirmed (%d)\n", (int)ge);
        }
        c->Ch = NULL;
    }
    if (c->LinkId.handle && c->Glink.DeregisterLinkStateCb) {
        c->Glink.DeregisterLinkStateCb(c->LinkId.handle);
        c->LinkId.handle = NULL;
    }
    if (c->GlinkTarget) { WdfObjectDelete(c->GlinkTarget); c->GlinkTarget = NULL; }
    if (c->Ring) { MmFreeContiguousMemory(c->Ring); c->Ring = NULL; }
    if (c->TimerRes) { ExSetTimerResolution(0, FALSE); c->TimerRes = FALSE; }
    c->Running = FALSE;
}

VOID PlatDestroy(PELISH_PLAT c)
{
    if (!c) return;
    PlatStop(c);
    if (c->Leak) return;      /* GLINK может ещё звать callback'и с priv = c: лучше утечка, чем use-after-free */
    ExFreePoolWithTag(c, TAG);
}

VOID PlatStreamAttach(PELISH_PLAT c, PVOID Va, ULONG Size)
{
    KIRQL irql;
    KeAcquireSpinLock(&c->Lock, &irql);
    c->Buf = (PUCHAR)Va;
    c->BufSize = Size & ~(ELW_FRAME_BYTES - 1);
    KeReleaseSpinLock(&c->Lock, irql);
}

VOID PlatStreamDetach(PELISH_PLAT c)
{
    KIRQL irql;
    KeAcquireSpinLock(&c->Lock, &irql);
    c->Buf = NULL;
    c->BufSize = 0;
    c->State = ELW_ST_STOP;
    c->Pos = 0;
    KeReleaseSpinLock(&c->Lock, irql);
    KeSetEvent(&c->EvCmd, IO_NO_INCREMENT, FALSE);
}

VOID PlatStreamSetState(PELISH_PLAT c, ULONG State)
{
    KIRQL irql;
    LARGE_INTEGER now = KeQueryPerformanceCounter(NULL);
    KeAcquireSpinLock(&c->Lock, &irql);
    if (State == ELW_ST_RUN && c->State != ELW_ST_RUN)
        c->T0 = now.QuadPart - BytesToTicks(c, c->Pos);     /* продолжить с замороженной позиции */
    if (State != ELW_ST_RUN && c->State == ELW_ST_RUN)
        CatchUpLocked(c, now.QuadPart);                     /* заморозить позицию на текущем времени */
    if (State == ELW_ST_STOP) c->Pos = 0;
    c->State = State;
    KeReleaseSpinLock(&c->Lock, irql);
    KeSetEvent(&c->EvCmd, IO_NO_INCREMENT, FALSE);
}

ULONGLONG PlatStreamPosition(PELISH_PLAT c)
{
    KIRQL irql;
    ULONGLONG p;
    LARGE_INTEGER now = KeQueryPerformanceCounter(NULL);
    KeAcquireSpinLock(&c->Lock, &irql);
    CatchUpLocked(c, now.QuadPart);
    p = c->Pos;
    KeReleaseSpinLock(&c->Lock, irql);
    return p;
}

ULONG PlatStreamFifoBytes(PELISH_PLAT c) { return c->Q * c->L; }
ULONG PlatStreamPeriodBytes(PELISH_PLAT c) { return c->L; }

LONG PlatGetVolume(PELISH_PLAT c, ULONG ch) { return c->Vol[ch ? 1 : 0]; }
BOOLEAN PlatGetMute(PELISH_PLAT c, ULONG ch) { return c->Mute[ch ? 1 : 0] ? TRUE : FALSE; }

LONG PlatGetVolumeMaxDb(PELISH_PLAT c) { return c->VolMaxDb; }

VOID PlatSetVolume(PELISH_PLAT c, ULONG ch, LONG v)
{
    if (v > c->VolMaxDb * 65536) v = c->VolMaxDb * 65536;   /* без DSP = ELW_VOL_MAX_DB (−6) */
    if (v < ELW_VOL_MIN_DB * 65536) v = ELW_VOL_MIN_DB * 65536;
    InterlockedExchange(&c->Vol[ch ? 1 : 0], v);
    KeSetEvent(&c->EvVol, IO_NO_INCREMENT, FALSE);
}

VOID PlatSetMute(PELISH_PLAT c, ULONG ch, BOOLEAN m)
{
    InterlockedExchange(&c->Mute[ch ? 1 : 0], m ? 1 : 0);
    KeSetEvent(&c->EvVol, IO_NO_INCREMENT, FALSE);
}
