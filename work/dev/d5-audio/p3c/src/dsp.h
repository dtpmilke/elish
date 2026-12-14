/*
 * dsp.h — этап 3: прошивка защиты Cirrus (HALO DSP, CSPL) в каждый из 8 CS35L41.
 * Включается из plat.c после amp.h (нужны AmpOpen/AmpRd/AmpWr/AmpUpd/AmpReset/AmpDown/AmpUp).
 *
 * Порядок на усилитель (DSP_PLAN.md §3; сверено с K81 wm_adsp_event/cs35l41_dsp_load_ev):
 *   A  reset, OTP boot, errata B2, OTP trim, статика, IRQ-маска, ASP, PLL от SCLK — как этап 1;
 *   B  ядро стоит: wmfw-блоки (5×XM, YM, PM), затем bin-блоки (YM packed, YM unpacked) чанками;
 *   C  проверка: ID-заголовок XM (11 слов), контрольное слово YM, полная сверка XM/YM unpacked24;
 *   D  калибровка CAL_AMBIENT = 23 / CAL_R / CAL_STATUS = 1 / CAL_CHECKSUM = R + 1 (ядро ещё стоит);
 *   E  MPU, скорости RX/TX, CORE_EN; ожидание HALO_STATE == RUN (2), опрос 1 мс, таймаут 15 мс
 *      [HDA cs35l41_hda.c:947-951 read_poll_timeout(...,1000,15000,...) = сон 1 мс, таймаут 15000 мкс];
 *      при таймауте — отказ загрузки усилителя (fallback, как goto clean_dsp);
 *   F  маршрут DSP (DAC ← DSPTX1, DSP RX1/2 ← ASPRX1/2), AMP_GAIN, цифра = MUTE, буст;
 *   G  DspLife=1: mailbox PAUSE — прошивка после загрузки стоит в PAUSE [HDA init_dsp :959];
 *      DspLife=0 (p2): mailbox RESUME (или REINIT) — ACK от прошивки = ядро живое;
 *   H  питание с мониторами VMON/IMON/VPMON/VBSTMON/TEMPMON (PWR_CTRL2 = 0x3721), GLOBAL_EN, PUP_DONE;
 *   I  (после всех усилителей) CSPL_STATE ≠ ERROR, MPU VIO = 0, MBOX = PAUSED (DspLife=1) / RUNNING.
 * Только после I усилитель получает режим ELW_AM_DSP и громкость из ползунка; до этого цифра = MUTE.
 *
 * Отказ на любом шаге: твитер (H) — выключен и остаётся выключенным (без DSP-кроссовера ему нельзя
 * полосу), вуфер (L) — заново поднимается путём этапа 1 (AmpUp: reset, ASPRX1 → ЦАП, −6 дБ потолок).
 * Во время работы (монитор в VolWorker): heartbeat встал / CSPL_STATE = ERROR / MPU VIO →
 * твитер выключается, вуфер глушится (ELW_AM_MUTED). Всё — в Device Parameters (Dsp*).
 *
 * Жизненный цикл потока (DspLife=1, «как cs35l41_hda»; audio-from-kernel.report.md §4): после I
 * прошивка в PAUSE, цифра = MUTE. На фронте старта потока Worker зовёт DspPlayStart (маршрут +
 * SP_ENABLES RX1/2 + VMON/IMON + RESUME/REINIT + AMP_EN + GLOBAL_EN; уровни — только ApplyVolumes), на
 * фронте стопа — DspPlayStop (mute, GLOBAL_EN=0, AMP_EN=0, PAUSE, VMON/IMON=0, release ошибок защиты).
 * DspLife=0 —
 * без фронтов, RESUME один раз на загрузке (поведение p2, откат без замены драйвера).
 *
 * Ядро между потоками не останавливается (как DSP1 Preload Switch = 1 в Android): усилители и DSP
 * работают всё время работы драйвера, по TDM идёт тишина. Остановка ядра (DspCoreStop) — только
 * при выгрузке (AmpsDown) и в DspFallback/DspAmpDown.
 */
#include "dspcore.h"
#include "fwblob.h"
#include "rawlist.h"      /* ElwRawRegs[]: список регистров «сырого дампа» (tools/gen_rawlist.py) */

/* коды Dsp<PFX>_Result: 0 = DSP работает, иначе 0xEEEE02<шаг> */
#define DSP_ERR(step)      (0xEEEE0200u | (step))
#define DSP_S_PREP         0x01u   /* этап 1 до PLL (Amp<PFX>_Result — подробности)    */
#define DSP_S_FW           0x10u   /* разбор wmfw / адреса контролов не те               */
#define DSP_S_BIN          0x11u   /* разбор bin                                         */
#define DSP_S_TUNE         0x12u   /* тюнинг не этого усилителя (Dsp<PFX>_Tune — причина) */
#define DSP_S_WR_FW        0x20u   /* I2C запись wmfw                                    */
#define DSP_S_WR_BIN       0x21u   /* I2C запись bin                                     */
#define DSP_S_IDHDR        0x30u   /* ID-заголовок XM не совпал                          */
#define DSP_S_YMCHK        0x31u   /* контрольное слово YM тюнинга                       */
#define DSP_S_VERIFY       0x32u   /* сверка XM/YM: есть несовпадения                    */
#define DSP_S_RDIO         0x33u   /* I2C чтение при сверке                              */
#define DSP_S_CAL          0x40u   /* запись/чтение CAL_*                                */
#define DSP_S_CORE         0x50u   /* MPU / скорости / CORE_EN                           */
#define DSP_S_HALO         0x51u   /* HALO_STATE != RUN за 15 мс [HDA goto clean_dsp]    */
#define DSP_S_PATH         0x60u   /* маршрут / уровни                                   */
#define DSP_S_MBOX_ACK     0x70u   /* нет ACK на команду mailbox                         */
#define DSP_S_MBOX_STS     0x71u   /* статус после команды не тот (DspLife: PAUSE→PAUSED) */
#define DSP_S_PUP          0x78u   /* I2C при включении / нет PUP_DONE                   */
#define DSP_S_HB           0x80u   /* heartbeat не растёт                                */
#define DSP_S_CSPL         0x81u   /* CSPL_STATE = ERROR                                 */
#define DSP_S_MPU          0x82u   /* MPU VIO ≠ 0                                        */
#define DSP_S_STS          0x83u   /* MBOX_2 ≠ PAUSED (DspLife=1) / RUNNING после запуска */
#define DSP_S_NOTRY        0xFFu   /* не пробовали: глобальная ошибка (DspFwCheck)       */

/* причины DspFault<PFX> (монитор во время работы), битами */
#define DSP_F_HB      1u
#define DSP_F_CSPL    2u
#define DSP_F_MPU     4u
#define DSP_F_IO      8u

/* HALO_STATE: RUN = 2 — по Android-дампам (brl_play/brl_rawplay/tll_play = 2, brl_idle = 0);
 * в дереве v6.6 НЕТ cs35l41_hda.h с HALO_STATE_CODE_RUN (нет и в include/sound/cs35l41.h,
 * нет в xiaomi-elish-r-oss) — считаем 2, контроль HaloState в логе */
#define ELW_HALO_STATE_RUN          2u
#define CS35L41_HALO_BOOT_POLL_US   1000u    /* опрос HALO_STATE: [HDA :949] sleep_us = 1000 */
#define ELW_HALO_BOOT_TIMEOUT_US    15000u   /* таймаут: [HDA :949] timeout_us = 15000 мкс = 15 мс
                                              * (не 15 с: 15000 — микросекунды) */
/* release ошибок защиты [HDA cs35l41_error_release :522: PROTECT_REL_ERR_IGN 0 → mask → 0];
 * накопителя irq_errors у нас нет — крутим все биты RLS (mask = 0x7E) */
#define CS35L41_PROTECT_REL_ALL     (CS35L41_AMP_SHORT_ERR_RLS | CS35L41_BST_SHORT_ERR_RLS | \
                                     CS35L41_BST_OVP_ERR_RLS | CS35L41_BST_UVP_ERR_RLS | \
                                     CS35L41_TEMP_WARN_ERR_RLS | CS35L41_TEMP_ERR_RLS)

static const ULONG DspMuteReg = CS35L41_DIG_VOL_MUTE_REG(CS35L41_AMP_SFT_RAMP_4MS);

/* ---------- burst I2C (буфер c->Burst, NonPaged, в контексте платформы) ---------- */
static BOOLEAN AmpBurstWr(PELISH_PLAT c, WDFIOTARGET t, ULONG reg, const UCHAR *data, ULONG len)
{
    WDF_REQUEST_SEND_OPTIONS opt;
    WDF_MEMORY_DESCRIPTOR md;
    ULONG_PTR bytes = 0;
    NTSTATUS st;
    if (len > ELW_CHUNK_MAX) return FALSE;
    Be32(c->Burst, reg);
    RtlCopyMemory(c->Burst + 4, data, len);
    WDF_REQUEST_SEND_OPTIONS_INIT(&opt, WDF_REQUEST_SEND_OPTION_TIMEOUT);
    WDF_REQUEST_SEND_OPTIONS_SET_TIMEOUT(&opt, WDF_REL_TIMEOUT_IN_MS(1000));
    WDF_MEMORY_DESCRIPTOR_INIT_BUFFER(&md, c->Burst, 4 + len);
    st = WdfIoTargetSendWriteSynchronously(t, NULL, &md, NULL, &opt, &bytes);
    if (!NT_SUCCESS(st) || bytes != 4 + len) { c->AmpIoErr++; return FALSE; }
    return TRUE;
}
/* len байт с адреса reg (автоинкремент) → c->Burst + 8 */
static BOOLEAN AmpBurstRd(PELISH_PLAT c, WDFIOTARGET t, ULONG reg, ULONG len)
{
    WDF_REQUEST_SEND_OPTIONS opt;
    WDF_MEMORY_DESCRIPTOR md;
    ULONG_PTR bytes = 0;
    NTSTATUS st;
    SPB_TRANSFER_LIST_AND_ENTRIES(2) seq;
    if (len > ELW_CHUNK_MAX) return FALSE;
    Be32(c->Burst, reg);
    SPB_TRANSFER_LIST_INIT(&seq.List, 2);
    seq.List.Transfers[0] = SPB_TRANSFER_LIST_ENTRY_INIT_SIMPLE(SpbTransferDirectionToDevice, 0, c->Burst, 4);
    seq.List.Transfers[1] = SPB_TRANSFER_LIST_ENTRY_INIT_SIMPLE(SpbTransferDirectionFromDevice, 0, c->Burst + 8, len);
    WDF_REQUEST_SEND_OPTIONS_INIT(&opt, WDF_REQUEST_SEND_OPTION_TIMEOUT);
    WDF_REQUEST_SEND_OPTIONS_SET_TIMEOUT(&opt, WDF_REL_TIMEOUT_IN_MS(1000));
    WDF_MEMORY_DESCRIPTOR_INIT_BUFFER(&md, &seq, sizeof(seq));
    st = WdfIoTargetSendIoctlSynchronously(t, NULL, IOCTL_SPB_EXECUTE_SEQUENCE, &md, NULL, &opt, &bytes);
    if (!NT_SUCCESS(st) || bytes != 4 + len) { c->AmpIoErr++; return FALSE; }
    return TRUE;
}

typedef struct _DSP_IO { PELISH_PLAT c; WDFIOTARGET t; } DSP_IO;
static int DspWrCb(void *ctx, CS_U32 reg, const CS_U8 *d, CS_U32 len)
{
    DSP_IO *io = (DSP_IO *)ctx;
    return AmpBurstWr(io->c, io->t, reg, d, len) ? 1 : 0;
}

static VOID DspRes(PELISH_PLAT c, ULONG i, PCWSTR what, ULONG v)
{
    WCHAR nm[32];
    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_%s", AmpTag[i], what);
    RegDw(c, nm, v);
}

static ULONG MsSince(PELISH_PLAT c, LONGLONG t0)
{
    LARGE_INTEGER n = KeQueryPerformanceCounter(NULL);
    return (ULONG)((n.QuadPart - t0) * 1000 / c->Freq);
}
/* D4: длительность в микросекундах (KeQueryPerformanceCounter) */
static ULONG UsSince(PELISH_PLAT c, LONGLONG t0)
{
    LARGE_INTEGER n = KeQueryPerformanceCounter(NULL);
    return (ULONG)((n.QuadPart - t0) * 1000000 / c->Freq);
}

/* ---------- этап 3б: пробы и диагностика «DSP работает, звука нет» ---------- */
/* DspDacSrc: источник ЦАП в DSP-режиме. 1 и 2 — только вуферы (твитер всегда DSPTX1: без
 * кроссовера ему нельзя полосу). 1 = ASPRX1 мимо DSP, ядро при этом работает и видит VMON/IMON. */
#define ELW_DAC_DSPTX1   0u
#define ELW_DAC_ASPRX1   1u
#define ELW_DAC_DSPTX2   2u
/* DspDiag: бит0 = Route/FwSt в мониторе, бит1 = сброс BDLOG_MAX_EXC/VMON_LOW_FLAG после чтения
 * (значение = «за тик»), бит2 = сброс IRQ1_STATUS2..4 после чтения (биты = «за тик») */
#define ELW_DIAG_ROUTE   1u
#define ELW_DIAG_BDCLR   2u
#define ELW_DIAG_IRQCLR  4u
#define ELW_DIAG_DEF     7u

#define CS35L41_VOL_STATUS_TO_DSP       0x00006450u /* [ML] cs35l41.h                     */
#define CS35L41_DSP1_CCM_CLK_OVERRIDE   0x02BC1008u /* [K81][ML]                          */
#define CS35L41_DSP1_STRMARB_ERR_STATUS 0x02BC5A08u /* [K81] stream arbiter: ошибки потоков DSP */
#define CS35L41_DSP1_WDT_STATUS         0x02BC7008u
/* [K81 dai_set_sysclk][AL]: SCLK > 6 МГц → FS1 = 3*4+4, FS2 = 8*4+4; FS2_WINDOW_SHIFT 12 */
#define CS35L41_FS_MON0_SCLK_GT_6M      (16u | (36u << 12))      /* 0x24010; сброс [ML] 0x20016 */
#define CS35L41_SP_RATE_12288K          0x33u                    /* [K81] cs35l41_pll_sysclk   */
#define CS35L41_SP_RATE_MASK            0x3Fu
#define CS35L41_NG_CFG_RESET            0x33u /* [ML] сброс: HW_NG_SEL = 0, гейт выключен (= этап 1) */
#define CS35L41_NG_CFG_MASK             0x3FFFu

/* раскладка Dsp<PFX>_Route (REG_BINARY, ULONG[]; 0xDEADBEEF = не прочиталось) — DESIGN.md §9.6 */
static const ULONG DspRouteRegs[] = {
    /*  0 */ CS35L41_DAC_PCM1_SRC, CS35L41_ASP_TX1_SRC, CS35L41_ASP_TX2_SRC, CS35L41_ASP_TX3_SRC, CS35L41_ASP_TX4_SRC,
    /*  5 */ CS35L41_DSP1_RX1_SRC, CS35L41_DSP1_RX1_SRC + 0x04, CS35L41_DSP1_RX1_SRC + 0x08, CS35L41_DSP1_RX1_SRC + 0x0C,
             CS35L41_DSP1_RX1_SRC + 0x10, CS35L41_DSP1_RX1_SRC + 0x14, CS35L41_DSP1_RX1_SRC + 0x18, CS35L41_DSP1_RX1_SRC + 0x1C,
    /* 13 */ CS35L41_NGATE1_SRC, CS35L41_NGATE2_SRC,
    /* 15 */ CS35L41_DSP1_RX1_RATE, CS35L41_DSP1_RX1_RATE + 8, CS35L41_DSP1_RX1_RATE + 16, CS35L41_DSP1_RX1_RATE + 24,
             CS35L41_DSP1_RX1_RATE + 32, CS35L41_DSP1_RX1_RATE + 40, CS35L41_DSP1_RX1_RATE + 48, CS35L41_DSP1_RX1_RATE + 56,
    /* 23 */ CS35L41_DSP1_TX1_RATE, CS35L41_DSP1_TX1_RATE + 8, CS35L41_DSP1_TX1_RATE + 16, CS35L41_DSP1_TX1_RATE + 24,
             CS35L41_DSP1_TX1_RATE + 32, CS35L41_DSP1_TX1_RATE + 40, CS35L41_DSP1_TX1_RATE + 48, CS35L41_DSP1_TX1_RATE + 56,
    /* 31 */ CS35L41_GLOBAL_CLK_CTRL, CS35L41_DSP_CLK_CTRL, CS35L41_PLL_CLK_CTRL, CS35L41_DATA_FS_SEL,
             CS35L41_TST_FS_MON0, CS35L41_CLOCK_DETECT_1,
    /* 37 */ CS35L41_SP_ENABLES, CS35L41_SP_RATE_CTRL, CS35L41_SP_FORMAT, CS35L41_SP_HIZ_CTRL,
             CS35L41_SP_FRAME_TX_SLOT, CS35L41_SP_FRAME_RX_SLOT, CS35L41_SP_TX_WL, CS35L41_SP_RX_WL,
    /* 45 */ CS35L41_PWR_CTRL1, CS35L41_PWR_CTRL2, CS35L41_PWR_CTRL3, CS35L41_PWRMGT_STS, CS35L41_AMP_OUT_MUTE,
             CS35L41_CTRL_OVRRIDE,
    /* 51 */ CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_GAIN_CTRL, CS35L41_VOL_STATUS_TO_DSP, CS35L41_AMP_ERR_VOL,
             CS35L41_VI_VOL_POL, CS35L41_VIMON_SPKMON_RESYNC, CS35L41_VPVBST_FS_SEL, CS35L41_DTEMP_EN,
    /* 59 */ CS35L41_NG_CFG, CS35L41_MIXER_NGATE_CFG, CS35L41_MIXER_NGATE_CH1_CFG, CS35L41_MIXER_NGATE_CH2_CFG,
             CS35L41_CLASSH_CFG, CS35L41_VPBR_CFG, CS35L41_VPBR_STATUS, CS35L41_VBBR_STATUS,
    /* 67 */ CS35L41_BSTCVRT_VCTRL1, CS35L41_BSTCVRT_VCTRL2,
    /* 69 */ CS35L41_IRQ1_RAW_STATUS1, CS35L41_IRQ1_RAW_STATUS2, CS35L41_IRQ1_RAW_STATUS3, CS35L41_IRQ1_RAW_STATUS4,
    /* 73 */ CS35L41_DSP1_CCM_CORE_CTRL, CS35L41_DSP1_CCM_CLK_OVERRIDE, CS35L41_DSP1_STRMARB_ERR_STATUS,
             CS35L41_DSP1_WDT_STATUS,
    /* 77 */ CS35L41_DSP1_SCRATCH1, CS35L41_DSP1_SCRATCH2, CS35L41_DSP1_SCRATCH3, CS35L41_DSP1_SCRATCH4,
    /* 81 */ CS35L41_DIE_STS1, CS35L41_DIE_STS2,
};
/* раскладка Dsp<PFX>_FwSt (REG_BINARY, ULONG[]): контролы прошивки (XM, 24 бита) + mailbox */
static const ULONG DspFwRegs[] = {
    /*  0 */ ELISH_CTL_HALO_STATE, ELISH_CTL_HALO_HEARTBEAT, ELISH_CTL_AUDIO_BLK_SIZE, ELISH_CTL_GLOBAL_FS_HW,
             ELISH_CTL_MULTIRATE_BANDS, ELISH_CTL_FIRMWARE_STATE, ELISH_CTL_EVENT_TIMEOUT, ELISH_CTL_FULL_US_BYPASS,
             ELISH_CTL_MAX_LRCLK_DELAY,
    /*  9 */ ELISH_CTL_CSPL_ENABLE, ELISH_CTL_CSPL_COMMAND, ELISH_CTL_CSPL_STATE, ELISH_CTL_CSPL_ERRORNO,
             ELISH_CTL_CSPL_TEMPERATURE, ELISH_CTL_UPDT_PRMS,
    /* 15 */ ELISH_CTL_CAL_R, ELISH_CTL_CAL_AMBIENT, ELISH_CTL_CAL_STATUS, ELISH_CTL_CAL_CHECKSUM,
             ELISH_CTL_CAL_R_SELECTED, ELISH_CTL_CAL_SET_STATUS,
    /* 21 */ ELISH_CTL_DIAG_F0, ELISH_CTL_DIAG_Z_LOW_DIFF, ELISH_CTL_DIAG_F0_STATUS,
             ELISH_CTL_RTLOG_ENABLE, ELISH_CTL_RTLOG_STATE, ELISH_CTL_RTLOG_COUNT,
    /* 27 */ ELISH_CTL_BDLOG_MAX_TEMP, ELISH_CTL_BDLOG_MAX_EXC, ELISH_CTL_BDLOG_OVER_TEMP_CNT,
             ELISH_CTL_BDLOG_OVER_EXC_CNT, ELISH_CTL_BDLOG_ABNORMAL_MUTE, ELISH_CTL_BDLOG_VMON_LOW_FLAG,
    /* 33 */ ELISH_CTL_REDUCE_POWER, ELISH_CTL_CH_BAL, ELISH_CTL_ATTENUATION, ELISH_CTL_SPK_OUTPUT_POWER,
             ELISH_CTL_ALGO_FRAME_DELAY,
    /* 38 */ ELISH_CTL_EVLOG_ENABLED, ELISH_CTL_EVLOG_WAS_DISABLED, ELISH_CTL_EVLOG_LOST,
             ELISH_CTL_EVLOG_BUF_COUNT, ELISH_CTL_EVLOG_FREE_SLOTS, ELISH_CTL_EVLOG_W_PTR,
    /* 44 */ CS35L41_CSPL_MBOX_STS, CS35L41_CSPL_MBOX_CMD_DRV,
};
#define DSP_ROUTE_N  RTL_NUMBER_OF(DspRouteRegs)
#define DSP_FWST_N   RTL_NUMBER_OF(DspFwRegs)

/* прочитать список регистров в buf и положить REG_BINARY Dsp<PFX>_<what> (h = NULL → открыть ключ) */
static VOID DspDumpRegs(PELISH_PLAT c, WDFIOTARGET t, HANDLE h, ULONG i, PCWSTR what,
                        const ULONG *regs, ULONG n, ULONG *buf)
{
    WCHAR nm[40];
    ULONG k;
    for (k = 0; k < n; k++) if (!AmpRd(c, t, regs[k], &buf[k])) buf[k] = 0xDEADBEEF;
    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_%s", AmpTag[i], what);
    if (h) RegSetH(h, nm, REG_BINARY, buf, n * sizeof(ULONG));
    else RegBin(c, nm, buf, n * sizeof(ULONG));
}
static VOID DspDumpAll(PELISH_PLAT c, WDFIOTARGET t, HANDLE h, ULONG i, PCWSTR route, PCWSTR fwst)
{
    ULONG buf[DSP_ROUTE_N > DSP_FWST_N ? DSP_ROUTE_N : DSP_FWST_N];
    DspDumpRegs(c, t, h, i, route, DspRouteRegs, DSP_ROUTE_N, buf);
    DspDumpRegs(c, t, h, i, fwst, DspFwRegs, DSP_FWST_N, buf);
}

/* ---------- настройки (Device Parameters; читаются в PlatStart) ---------- */
static VOID DspReadCfg(PELISH_PLAT c)
{
    ULONG i, v;
    c->DspEnable = RegGet(c, L"DspEnable", 0) ? 1 : 0;
    c->DspMask   = RegGet(c, L"DspMask", 0xFF) & 0xFF;
    c->DspGain   = RegGet(c, L"DspAmpGain", ELW_DSP_GAIN_DEF);
    if (c->DspGain > ELW_DSP_GAIN_MAX) c->DspGain = ELW_DSP_GAIN_MAX;     /* выше Android — никогда */
    c->DspAtt    = RegGet(c, L"DspVolCeilAttDb", ELW_DSP_ATT_DEF);
    if (c->DspAtt > ELW_DSP_ATT_MAX) c->DspAtt = ELW_DSP_ATT_MAX;
    c->DspBstMv  = RegGet(c, L"DspBoostMv", ELW_DSP_BST_DEF_MV);
    if (c->DspBstMv < 3000) c->DspBstMv = 3000;
    if (c->DspBstMv > ELW_DSP_BST_ANDROID) c->DspBstMv = ELW_DSP_BST_ANDROID;
    c->DspRxMode = RegGet(c, L"DspRxMode", ELW_RX_OWN_OWN);
    if (c->DspRxMode > ELW_RX_STAGE1) c->DspRxMode = ELW_RX_OWN_OWN;
    c->DspChunk  = ElwChunkNorm(RegGet(c, L"DspChunk", ELW_CHUNK_DEF));
    c->DspVerify = RegGet(c, L"DspVerify", 3);        /* бит1 = сверка PM (только диагностика) */
    c->DspMonMs  = RegGet(c, L"DspMonMs", 2000);
    if (c->DspMonMs && c->DspMonMs < 500) c->DspMonMs = 500;
    c->DspHbGate = RegGet(c, L"DspHbGate", 1);
    /* жизненный цикл DSP «как cs35l41_hda»: 1 — PAUSE после загрузки + фронты потока (DspPlayStart/
     * DspPlayStop), 0 — поведение p2 (RESUME один раз на загрузке) для отката без замены драйвера */
    c->DspLife = RegGet(c, L"DspLife", 1) ? 1 : 0;
    /* этап 3б: пробы для локализации «DSP работает, звука нет» (DESIGN.md §9.6) */
    c->DspDacSrc = RegGet(c, L"DspDacSrc", ELW_DAC_DSPTX1);
    if (c->DspDacSrc > ELW_DAC_DSPTX2) c->DspDacSrc = ELW_DAC_DSPTX1;
    c->DspAspTx  = RegGet(c, L"DspAspTx", 0) ? 1 : 0;
    c->DspNg     = RegGet(c, L"DspNoiseGate", 1) ? 1 : 0;
    c->DspFsMon  = RegGet(c, L"DspFsMon", 0) ? 1 : 0;
    c->DspDiag   = RegGet(c, L"DspDiag", ELW_DIAG_DEF) & 7;
    /* этап 3в: «сырой дамп» всей карты регистров (только чтение; DESIGN.md §9.7) */
    c->DspRaw      = RegGet(c, L"DspRawDump", 0) ? 1 : 0;
    c->DspRawDelay = RegGet(c, L"DspRawDelayMs", 2000);
    if (c->DspRawDelay > 60000) c->DspRawDelay = 60000;
    c->DspRawPh = 0; c->DspRawIdle = FALSE; c->DspRawRuns = 0; c->DspRawT0 = 0; c->DspMonLast = 0;
    for (i = 0; i < 8; i++) {
        WCHAR nm[16];
        RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"CalR_%s", AmpTag[i]);
        v = RegGet(c, nm, 0);
        c->CalR[i] = (v >= ELW_CAL_R_MIN && v <= ELW_CAL_R_MAX) ? v : ElwCalR[i];
    }
    /* потолок узла громкости Windows: с DSP — из реестра, без — −6 дБ как раньше */
    c->VolMaxDb = c->DspEnable ? -(LONG)c->DspAtt : ELW_VOL_MAX_DB;
}

/* ---------- mailbox CSPL [K81 cs35l41_set_csplmboxcmd]; 0 = ок ---------- */
static ULONG DspMbox(PELISH_PLAT c, WDFIOTARGET t, ULONG cmd, ULONG *sts)
{
    ULONG k, v = 0;
    BOOLEAN ack = FALSE;
    int exp = cs35l41_mbox_expect(cmd);
    *sts = 0xFFFFFFFF;
    if (!WRSEQ(cs35l41_mbox_pre)) return DSP_S_MBOX_ACK;
    if (!AmpUpd(c, t, CS35L41_IRQ2_MASK2, CS35L41_CSPL_MBOX_DRV_IRQ, 0)) return DSP_S_MBOX_ACK;
    if (!AmpWr(c, t, CS35L41_CSPL_MBOX_CMD_DRV, cmd)) return DSP_S_MBOX_ACK;
    for (k = 0; k < 10 && !ack; k++) {          /* K81 — 5 × 1 мс; у нас таймер грубее, ждём дольше */
        UsDelay(CS35L41_MBOX_POLL_US);
        if (AmpRd(c, t, CS35L41_IRQ1_STATUS2, &v) && (v & CS35L41_CSPL_MBOX_ACK)) {
            AmpWr(c, t, CS35L41_IRQ1_STATUS2, CS35L41_CSPL_MBOX_ACK);
            ack = TRUE;
        }
    }
    AmpUpd(c, t, CS35L41_IRQ2_MASK2, CS35L41_CSPL_MBOX_DRV_IRQ, CS35L41_CSPL_MBOX_DRV_IRQ);
    AmpRd(c, t, CS35L41_CSPL_MBOX_STS, sts);
    if (!ack) return DSP_S_MBOX_ACK;
    if (exp >= 0 && *sts != (ULONG)exp) return DSP_S_MBOX_STS;
    return 0;
}

/* этап 1 до PLL включительно (копия начала AmpUp из amp.h — amp.h не меняем) */
static ULONG DspPrep(PELISH_PLAT c, WDFIOTARGET t, ULONG i)
{
    ULONG v, id, rev, otpid, devotp, k, n;
    const CS35L41_OTP_MAP *m;
    AmpReset(AmpResetPa[i]);
    for (k = 0; k < CS35L41_OTP_BOOT_POLL_TRIES; k++) {
        if (AmpRd(c, t, CS35L41_IRQ1_STATUS4, &v) && (v & CS35L41_OTP_BOOT_DONE)) break;
        UsDelay(CS35L41_OTP_BOOT_POLL_US);
    }
    AmpRes(c, i, L"BootPolls", k);
    if (k == CS35L41_OTP_BOOT_POLL_TRIES) return AMP_ERR_BOOT;
    AmpRd(c, t, CS35L41_IRQ1_STATUS3, &v);
    if (v & CS35L41_OTP_BOOT_ERR) return AMP_ERR_BOOT;
    AmpRd(c, t, CS35L41_DEVID, &id); AmpRd(c, t, CS35L41_REVID, &rev);
    AmpRd(c, t, CS35L41_OTPID, &otpid); AmpRd(c, t, CS35L41_DEVID_OTP, &devotp);
    AmpRes(c, i, L"OtpId", otpid); AmpRes(c, i, L"DevIdOtp", devotp);
    if (id != CS35L41_CHIP_ID || rev != CS35L41_REVID_B2) return AMP_ERR_ID;
    if (!AmpWrSeq(c, t, cs35l41_revb2_errata_k81, 8)) return AMP_ERR_IO;
    if (!WRSEQ(cs35l41_revb2_errata_ml_extra)) return AMP_ERR_IO;
    if (!AmpWrSeq(c, t, cs35l41_revb2_errata_k81 + 8, 2)) return AMP_ERR_IO;
    m = cs35l41_find_otp_map(otpid, devotp);
    if (!m) return AMP_ERR_OTPMAP;
    if (!WRSEQ(cs35l41_test_key_unlock)) return AMP_ERR_IO;
    for (k = 0; k < CS35L41_OTP_SIZE_WORDS; k++)
        if (!AmpRd(c, t, CS35L41_OTP_MEM0 + 4 * k, &c->Otp[k])) return AMP_ERR_IO;
    n = cs35l41_otp_compute((const CS_U32 *)c->Otp, m, c->OtpOps, RTL_NUMBER_OF(c->OtpOps));
    AmpRes(c, i, L"OtpOps", n);
    if (n >= RTL_NUMBER_OF(c->OtpOps)) return AMP_ERR_OTPMAP;
    if (!AmpUpdSeq(c, t, c->OtpOps, n)) return AMP_ERR_IO;
    if (!WRSEQ(cs35l41_test_key_lock)) return AMP_ERR_IO;
    if (!UPDSEQ(cs35l41_elish_static_cfg)) return AMP_ERR_IO;   /* в т.ч. CCM_CORE_CTRL = 0 */
    if (!WRSEQ(cs35l41_irq_mask_cfg)) return AMP_ERR_IO;
    if (!UPDSEQ(cs35l41_elish_asp_cfg)) return AMP_ERR_IO;
    if (!UPDSEQ(cs35l41_elish_pll_seq)) return AMP_ERR_IO;
    return 0;
}

/* C: сверка памяти DSP с образом; 0 = ок */
static ULONG DspVerify(PELISH_PLAT c, WDFIOTARGET t, ULONG i, const CS_BIN *bin)
{
    ULONG k, v, bad = 0, w, n, perRd = c->DspChunk / 4;
    ELW_VERIFY vr;
    for (k = 0; k < RTL_NUMBER_OF(cs35l41_dsp_verify_xm); k++) {
        const CS35L41_REG_EXPECT *e = &cs35l41_dsp_verify_xm[k];
        if (!AmpRd(c, t, e->reg, &v) || (v & e->mask) != e->val) {
            if (!bad) { DspRes(c, i, L"IdBadReg", e->reg); DspRes(c, i, L"IdBadVal", v); }
            bad++;
        }
    }
    DspRes(c, i, L"IdBad", bad);
    if (bad) return DSP_S_IDHDR;
    AmpRd(c, t, elish_amps[i].tweeter ? ELW_TUNE_YMU_REG_H : ELW_TUNE_YMU_REG_L, &v);
    DspRes(c, i, L"YmChk", v);
    if ((v & 0xFFFFFF) != ELW_TUNE_YMU_VAL0) return DSP_S_YMCHK;
    if (!(c->DspVerify & 1)) return 0;
    RtlZeroMemory(&vr, sizeof(vr));
    for (w = 0; w < ELW_XM_VERIFY_WORDS; w += n) {
        n = ELW_XM_VERIFY_WORDS - w < perRd ? ELW_XM_VERIFY_WORDS - w : perRd;
        if (!AmpBurstRd(c, t, CS35L41_DSP1_XMEM_UNPACK24_0 + 4 * w, 4 * n)) return DSP_S_RDIO;
        ElwVerifyWords(c->Fw, bin, 0, w, c->Burst + 8, n, &vr);
    }
    for (w = 0; w < ELW_YM_VERIFY_WORDS; w += n) {
        n = ELW_YM_VERIFY_WORDS - w < perRd ? ELW_YM_VERIFY_WORDS - w : perRd;
        if (!AmpBurstRd(c, t, CS35L41_DSP1_YMEM_UNPACK24_0 + 4 * w, 4 * n)) return DSP_S_RDIO;
        ElwVerifyWords(c->Fw, bin, 1, w, c->Burst + 8, n, &vr);
    }
    DspRes(c, i, L"VerChecked", vr.checked);
    DspRes(c, i, L"VerBad", vr.bad);
    if (vr.bad) {
        DspRes(c, i, L"VerBadReg", vr.first_bad_reg);
        DspRes(c, i, L"VerBadVal", vr.first_bad_val);
        DspRes(c, i, L"VerBadExp", vr.first_bad_exp);
        return DSP_S_VERIFY;
    }
    /* PM (packed) — только диагностика: сырые байты, как записаны (DspVerify бит1) */
    if (c->DspVerify & 2) {
        const CS_FW_BLOCK *pm = &c->Fw->blocks[c->Fw->n_blocks - 1];
        ULONG off, len, pmBad = 0;
        for (off = 0; off < pm->len; off += len) {
            len = pm->len - off < c->DspChunk ? pm->len - off : c->DspChunk;
            if (!AmpBurstRd(c, t, pm->reg + off, len)) { pmBad = 0xFFFFFFFF; break; }
            for (k = 0; k < len; k++) if (c->Burst[8 + k] != pm->data[off + k]) pmBad++;
        }
        DspRes(c, i, L"VerPmBad", pmBad);
    }
    return 0;
}

/* F: маршрут и уровни DSP-режима (усилитель ещё выключен), цифра = MUTE */
static BOOLEAN DspPath(PELISH_PLAT c, WDFIOTARGET t, ULONG i)
{
    ULONG own = elish_amps[i].stage1_rx1, other = elish_amps[i].stage1_rx2;
    ULONG dac = CS35L41_INPUT_DSP_TX1;
    if (!UPDSEQ(cs35l41_dsp_path)) return FALSE;
    /* VMON/IMON в DSP — явно (сброс и так 0x18/0x19 [ML]; mainline HDA пишет явно) */
    if (!AmpUpd(c, t, CS35L41_DSP1_RX1_SRC + 0x08, CS35L41_SRC_MASK, CS35L41_INPUT_SRC_VMON) ||
        !AmpUpd(c, t, CS35L41_DSP1_RX1_SRC + 0x0C, CS35L41_SRC_MASK, CS35L41_INPUT_SRC_IMON)) return FALSE;
    /* проба DspDacSrc (только вуферы) */
    if (!elish_amps[i].tweeter) {
        if (c->DspDacSrc == ELW_DAC_ASPRX1) dac = CS35L41_INPUT_SRC_ASPRX1;
        else if (c->DspDacSrc == ELW_DAC_DSPTX2) dac = CS35L41_INPUT_DSP_TX2;
    }
    if (!AmpUpd(c, t, CS35L41_DAC_PCM1_SRC, CS35L41_SRC_MASK, dac)) return FALSE;
    DspRes(c, i, L"DacSrc", dac);
    /* проба DspNoiseGate = 0: шумовой гейт как в этапе 1 (выключен) вместо Android 16245 */
    if (!c->DspNg && !AmpUpd(c, t, CS35L41_NG_CFG, CS35L41_NG_CFG_MASK, CS35L41_NG_CFG_RESET)) return FALSE;
    /* проба DspFsMon = 1: окна FS-монитора и частота SCLK, как [AL] (K81 на elish их не пишет) */
    if (c->DspFsMon) {
        if (!WRSEQ(cs35l41_test_key_unlock) || !AmpWr(c, t, CS35L41_TST_FS_MON0, CS35L41_FS_MON0_SCLK_GT_6M) ||
            !WRSEQ(cs35l41_test_key_lock)) return FALSE;
        if (!AmpUpd(c, t, CS35L41_SP_RATE_CTRL, CS35L41_SP_RATE_MASK, CS35L41_SP_RATE_12288K)) return FALSE;
    }
    /* проба DspAspTx = 1: как Android «ASPTX Ref = Ref» — ASPTX1 ← DSPTX1 в свой слот (только у
     * усилителей с android_tx_ref; включение бита TX1 — в DspFwLoad после power_up_pre) */
    if (c->DspAspTx && elish_amps[i].android_tx_ref) {
        if (!AmpUpd(c, t, CS35L41_ASP_TX1_SRC, CS35L41_SRC_MASK, CS35L41_INPUT_DSP_TX1) ||
            !AmpUpd(c, t, CS35L41_SP_FRAME_TX_SLOT, 0x3Fu, elish_amps[i].android_tx_slot)) return FALSE;
    }
    if (!AmpUpd(c, t, CS35L41_SP_FRAME_RX_SLOT, CS35L41_ASP_RX1_SLOT_MASK | CS35L41_ASP_RX2_SLOT_MASK,
                ElwRxSlots(c->DspRxMode, own, other))) return FALSE;
    if (!AmpUpd(c, t, CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_GAIN_PCM_MASK, c->DspGain << CS35L41_AMP_GAIN_PCM_SHIFT)) return FALSE;
    if (!AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg)) return FALSE;
    if (c->DspBstMv >= ELW_DSP_BST_ANDROID) {
        /* как Android: Boost Target Voltage = 0, Class-H tracking без потолка (VCTRL2 = 1) */
        if (!AmpUpd(c, t, CS35L41_BSTCVRT_VCTRL1, CS35L41_BST_CTL_MASK, 0)) return FALSE;
        if (!AmpUpd(c, t, CS35L41_BSTCVRT_VCTRL2, CS35L41_BST_CTL_SEL_MASK | CS35L41_BST_CTL_LIM_EN,
                    CS35L41_BST_CTL_SEL_CLASSH)) return FALSE;
    } else {
        if (!AmpUpd(c, t, CS35L41_BSTCVRT_VCTRL1, CS35L41_BST_CTL_MASK, CS35L41_BST_CTL_CODE(c->DspBstMv))) return FALSE;
        if (!AmpUpd(c, t, CS35L41_BSTCVRT_VCTRL2, CS35L41_BST_CTL_SEL_MASK | CS35L41_BST_CTL_LIM_EN,
                    CS35L41_BST_CTL_SEL_CLASSH | CS35L41_BST_CTL_LIM_EN)) return FALSE;
    }
    return TRUE;
}

/* остановить ядро (усилитель уже выключен или не включался) */
static VOID DspCoreStop(PELISH_PLAT c, WDFIOTARGET t)
{
    UPDSEQ(cs35l41_dsp_post_stop);
    UPDSEQ(cs35l41_halo_stop);
}

/* D1: GLOBAL_EN через логику cs35l41_global_enable [cs35l41-lib.c:1195-1349; наш буст —
 * ветка INT_BOOST :1272-1288: PWR_CTRL1 GLOBAL_EN → ожидание PUP_DONE/PDN_DONE (опрос 1 мс,
 * таймаут 1000 мкс×100 = 100 мс [CS35L41_PUP_PDN_POLL_*]) → очистка статуса IRQ1_STATUS1].
 * Ранний выход, если бит уже в нужном состоянии [:1218-1224]. Патчи pup/pdn вокруг GLOBAL_EN —
 * как этап 1 (AmpUp/AmpDown, K81/ML: TEST_2084 = 0x002F1AA0/0x002F1AA3).
 * on=1: pup_patch → GLOBAL_EN=1 → PUP_DONE; on=0: GLOBAL_EN=0 → PDN_DONE → pdn_patch.
 * 0 = ок; в stop-направлении таймаут PDN_DONE не останавливает последовательность (лог). */
static ULONG DspGlobalEn(PELISH_PLAT c, WDFIOTARGET t, ULONG i, BOOLEAN on)
{
    ULONG v = 0, k;
    if (!AmpRd(c, t, CS35L41_PWR_CTRL1, &v)) return DSP_ERR(DSP_S_PUP);
    if (on ? (v & CS35L41_GLOBAL_EN) : !(v & CS35L41_GLOBAL_EN)) return 0;  /* уже в нужном состоянии */
    if (on) {
        if (!WRSEQ(cs35l41_pup_patch) ||
            !AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, CS35L41_GLOBAL_EN)) return DSP_ERR(DSP_S_PUP);
        for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
            if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PUP_DONE)) break;
            UsDelay(CS35L41_PUP_PDN_POLL_US);
        }
        DspRes(c, i, L"PupPolls", k);
        if (k == CS35L41_PUP_PDN_POLL_TRIES) return DSP_ERR(DSP_S_PUP);
        AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PUP_DONE);
    } else {
        if (!AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, 0)) return DSP_ERR(DSP_S_PUP);
        for (k = 0; k < CS35L41_PUP_PDN_POLL_TRIES; k++) {
            if (AmpRd(c, t, CS35L41_IRQ1_STATUS1, &v) && (v & CS35L41_PDN_DONE)) break;
            UsDelay(CS35L41_PUP_PDN_POLL_US);
        }
        DspRes(c, i, L"PdnPolls", k);
        AmpWr(c, t, CS35L41_IRQ1_STATUS1, CS35L41_PDN_DONE);   /* очистка и при таймауте, как AmpDown */
        WRSEQ(cs35l41_pdn_patch);                              /* power-down patch [AmpDown:239] */
    }
    return 0;
}

/* A–H для усилителя i — загрузка прошивки (DspFwLoad): DspLife=1 финализируется в PAUSE,
 * RESUME/REINIT — в DspPlayStart на фронте потока. 0 = DSP запущен и усилитель включён
 * (режим ещё не DSP: ждёт шага I). */
static ULONG DspFwLoad(PELISH_PLAT c, ULONG i)
{
    WDFIOTARGET t = AmpOpen(c, i);
    DSP_IO io;
    ULONG st, r, v, k, sts = 0, pre = 0, mb = 0, cal = c->CalR[i];
    BOOLEAN core = FALSE;
    LARGE_INTEGER t0 = KeQueryPerformanceCounter(NULL);

    if (!t) { AmpRes(c, i, L"Result", AMP_ERR_OPEN); return DSP_ERR(DSP_S_PREP); }
    c->AmpIoErr = 0;
    io.c = c; io.t = t;

    r = DspPrep(c, t, i);
    AmpRes(c, i, L"Result", r);
    if (r) { st = DSP_ERR(DSP_S_PREP); goto out; }

    /* B: тюнинг этого усилителя (привязка только по префиксу, см. ElwTuningCheck) */
    r = (ULONG)cs_bin_parse(ElwFwBin[i], (CS_U32)ElwFwBinLen[i], c->Fw, c->Bin);
    if (r) { DspRes(c, i, L"BinParse", r); st = DSP_ERR(DSP_S_BIN); goto out; }
    r = ElwTuningCheck(c->Fw, c->Bin, elish_amps[i].prefix, elish_amps[i].tweeter);
    DspRes(c, i, L"Tune", r);
    if (r) { st = DSP_ERR(DSP_S_TUNE); goto out; }
    if (ElwWriteBlocks(c->Fw->blocks, c->Fw->n_blocks, c->DspChunk, DspWrCb, &io)) { st = DSP_ERR(DSP_S_WR_FW); goto out; }
    if (ElwWriteBlocks(c->Bin->blocks, c->Bin->n_blocks, c->DspChunk, DspWrCb, &io)) { st = DSP_ERR(DSP_S_WR_BIN); goto out; }
    DspRes(c, i, L"WriteMs", MsSince(c, t0.QuadPart));

    /* C */
    r = DspVerify(c, t, i, c->Bin);
    if (r) { st = DSP_ERR(r); goto out; }

    /* D: калибровка при остановленном ядре [HDA apply_calibration :361-391: AMBIENT, R, STATUS,
     * CHECKSUM = R + 1; CAL_AMBIENT = 23 — значение в образе wmfw, как пишет Linux из EFI] */
    if (!AmpWr(c, t, ELISH_CTL_CAL_AMBIENT, 23u) ||
        !AmpWr(c, t, ELISH_CTL_CAL_R, cal) ||
        !AmpWr(c, t, ELISH_CTL_CAL_STATUS, CS35L41_CAL_STATUS_OK) ||
        !AmpWr(c, t, ELISH_CTL_CAL_CHECKSUM, CS35L41_CAL_CHECKSUM(cal, CS35L41_CAL_STATUS_OK))) {
        st = DSP_ERR(DSP_S_CAL); goto out;
    }
    DspRes(c, i, L"CalR", cal);
    AmpRd(c, t, ELISH_CTL_CAL_R, &v);
    DspRes(c, i, L"CalRRb", v);
    if ((v & 0xFFFFFF) != cal) { st = DSP_ERR(DSP_S_CAL); goto out; }
    AmpRd(c, t, ELISH_CTL_CAL_STATUS, &v);
    AmpRd(c, t, ELISH_CTL_CAL_CHECKSUM, &k);
    DspRes(c, i, L"CalStRb", v);
    DspRes(c, i, L"CalCkRb", k);
    if ((v & 0xFFFFFF) != CS35L41_CAL_STATUS_OK || (k & 0xFFFFFF) != CS35L41_CAL_CHECKSUM(cal, CS35L41_CAL_STATUS_OK)) {
        st = DSP_ERR(DSP_S_CAL); goto out;
    }

    /* E: входы DSP включаются ДО запуска ядра — порядок DAPM K81: ASPRX (AIF_IN, SP_ENABLES
     * биты 16/17) и VMON/IMON/... (ADC, PWR_CTRL2_DSP_MONITORS) раньше "DSP1" (OUT_DRV,
     * POST_PMU = wm_adsp_event) [K81:1914-1925, 2021-2035] */
    if (!AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN,
                CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN) ||
        !AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_PWR_CTRL2_DSP_MONITORS, CS35L41_PWR_CTRL2_DSP_MONITORS)) {
        st = DSP_ERR(DSP_S_PATH); goto out;
    }
    /* MPU → скорости → CORE_EN [K81 wm_adsp_event POST_PMU] */
    if (!WRSEQ(cs35l41_halo_mpu_cfg) || !UPDSEQ(cs35l41_halo_rates)) { st = DSP_ERR(DSP_S_CORE); goto out; }
    UsDelay(CS35L41_HALO_RATE_SETTLE_US);
    if (!UPDSEQ(cs35l41_halo_start)) { st = DSP_ERR(DSP_S_CORE); goto out; }
    core = TRUE;
    UsDelay(5000);

    /* D5 [HDA smart_amp :947-957]: дождаться HALO_STATE == RUN (2), опрос 1 мс, таймаут 15 мс
     * (read_poll_timeout(...,1000,15000,...) = sleep 1000 мкс, timeout 15000 мкс). При таймауте —
     * отказ загрузки этого усилителя: как goto clean_dsp [HDA :969] — уходит в fallback, не в
     * DspOkMask. Без 15-секундных ожиданий (p3 ждал 15 с — ошибка чтения единиц). */
    {
        v = 0xFFFFFFFF;
        for (k = 0; k * CS35L41_HALO_BOOT_POLL_US < ELW_HALO_BOOT_TIMEOUT_US; k++) {
            if (AmpRd(c, t, ELISH_CTL_HALO_STATE, &v) && (v & 0xFFFFFF) == ELW_HALO_STATE_RUN) break;
            UsDelay(CS35L41_HALO_BOOT_POLL_US);
        }
        DspRes(c, i, L"HaloPolls", k);
        DspRes(c, i, L"HaloState", v);
        if ((v & 0xFFFFFF) != ELW_HALO_STATE_RUN) { st = DSP_ERR(DSP_S_HALO); goto out; }
    }

    /* F */
    if (!DspPath(c, t, i)) { st = DSP_ERR(DSP_S_PATH); goto out; }

    /* G: Class-H (PWR_CTRL3) остаётся здесь (порядок не меняли); AMP_EN ("Main AMP") —
     * в H, после mailbox [K81 main_amp_event POST_PMU]; GLOBAL_EN: DspLife=0 — в H,
     * DspLife=1 — в DspPlayStart/DspPlayStop (как HDA play_done/pause_start).
     * DspLife=1: mailbox PAUSE — прошивка после загрузки стоит в PAUSE [HDA init_dsp :959],
     * RESUME/REINIT переехали в DspPlayStart (фронт потока). DspLife=0: как p2 — RDY_FOR_REINIT →
     * REINIT, иначе RESUME [K81 cs35l41_dsp_load_ev]; если ACK нет до GLOBAL_EN — повтор после
     * PUP_DONE (цифра всё ещё MUTE, так что это безопасно). */
    if (!AmpUpd(c, t, CS35L41_PWR_CTRL3, CS35L41_CLASSH_EN, CS35L41_CLASSH_EN)) {
        st = DSP_ERR(DSP_S_PATH); goto out;
    }
    if (c->DspLife) {
        mb = DspMbox(c, t, CS35L41_MBOX_CMD_PAUSE, &sts);
        DspRes(c, i, L"Mbox", sts);            /* ожидание DspFinalCheck: PAUSED (1) */
    } else {
        AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &pre);
        DspRes(c, i, L"MboxPre", pre);
        mb = DspMbox(c, t, pre == CS35L41_MBOX_STS_RDY_FOR_REINIT ? CS35L41_MBOX_CMD_REINIT : CS35L41_MBOX_CMD_RESUME, &sts);
        DspRes(c, i, L"Mbox", sts);
        DspRes(c, i, L"MboxEarly", mb);        /* 0 = ACK до GLOBAL_EN (как K81) */
    }

    /* H: питание с мониторами; GLOBAL_EN: DspLife=0 — сразу (как p2), DspLife=1 — НЕ включаем
     * до play [HDA: после smart_amp GLOBAL_EN=0, play_done :573-577 включает на первом play] */
    AmpDump(c, t, i, L"Pre");
    if (!UPDSEQ(cs35l41_dsp_power_up_pre) ||
        (c->DspAspTx && elish_amps[i].android_tx_ref &&
         !AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_TX1_EN, CS35L41_ASP_TX1_EN))) {
        c->AmpOn |= 1u << i;           /* что-то могло включиться: выключать через AmpDown */
        st = DSP_ERR(DSP_S_PUP); goto out;
    }
    c->AmpOn |= 1u << i;
    if (!c->DspLife) {
        r = DspGlobalEn(c, t, i, TRUE);            /* pup_patch → GLOBAL_EN → PUP_DONE [как этап 1] */
        if (r) { st = r; goto out; }
    }
    if (mb && !c->DspLife) {           /* DspLife=1: повтора RESUME нет — он per-stream */
        AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &pre);
        r = DspMbox(c, t, pre == CS35L41_MBOX_STS_RDY_FOR_REINIT ? CS35L41_MBOX_CMD_REINIT : CS35L41_MBOX_CMD_RESUME, &sts);
        DspRes(c, i, L"MboxLate", r);          /* повтор после PUP_DONE */
        DspRes(c, i, L"Mbox", sts);
        if (r) { st = DSP_ERR(r); goto out; }
    }
    AmpRd(c, t, ELISH_CTL_HALO_HEARTBEAT, &c->DspHb[i]);
    DspRes(c, i, L"Hb0", c->DspHb[i]);
    c->DspCoreMask |= 1u << i;
    st = 0;
out:
    AmpDump(c, t, i, L"Post");
    AmpRes(c, i, L"IoErr", c->AmpIoErr);
    DspRes(c, i, L"LoadMs", MsSince(c, t0.QuadPart));
    if (st && core && !(c->AmpOn & (1u << i))) DspCoreStop(c, t);   /* включённый — остановит DspAmpDown */
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
    return st;
}

/* ---------- жизненный цикл потока (DspLife=1) [HDA play_start :536 / play_done :566 /
 * pause_start :584 / pause_done :596] ---------- */
/* Старт потока: маршрут DSP + ASPRX1/2 + VMON/IMON + RESUME (REINIT при RDY_FOR_REINIT) + AMP_EN
 * + GLOBAL_EN [HDA play_done :573-577: global_enable(1) после AMP_EN].
 * D6: AMP_EN/GLOBAL_EN=1 не ставим без ACK на RESUME (лог + счётчик ошибок).
 * Уровни не трогаем: цифра остаётся MUTE из DspPath, реальную громкость пишет ApplyVolumes. */
static VOID DspPlayStart(PELISH_PLAT c, ULONG i)
{
    WDFIOTARGET t = AmpOpen(c, i);
    ULONG pre = 0, sts = 0, mb;
    if (!t) { DspRes(c, i, L"PlayIo", 1); return; }
    c->DspStopMask &= ~(1u << i);      /* [2] старт снимает маску «остановлен» */
    c->AmpVolCur[i] = DspMuteReg;      /* DspPath ставит MUTE: ApplyVolumes после нас перепишет */
    if (!DspPath(c, t, i) ||           /* DAC=0x32, RX1/2=ASPRX1/2, RX3=VMON, RX4=IMON, слоты */
        !AmpUpd(c, t, CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN,
                CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN) ||
        !AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_VMON_EN | CS35L41_IMON_EN,
                CS35L41_VMON_EN | CS35L41_IMON_EN)) {          /* [HDA :553-555] */
        DspRes(c, i, L"PlayPath", 1);
        goto out;
    }
    AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &pre);
    DspRes(c, i, L"MboxPre", pre);
    mb = DspMbox(c, t, pre == CS35L41_MBOX_STS_RDY_FOR_REINIT ? CS35L41_MBOX_CMD_REINIT
                                                             : CS35L41_MBOX_CMD_RESUME, &sts);
    DspRes(c, i, L"Mbox", sts);
    DspRes(c, i, L"MboxRun", sts);     /* [4E] на старте потока: 0 = RUNNING */
    DspRes(c, i, L"MboxRc", mb);       /* 0 = ACK; 0x70 = нет ACK; 0x71 = не тот статус */
    if (mb) {                          /* D6: без ACK на RESUME питание не поднимаем */
        c->DspMboxErr[i]++;
        DspRes(c, i, L"MboxErr", c->DspMboxErr[i]);
        goto out;
    }
    /* [4] оба результата проверяем: без поднятого питания игра не идёт — счётчик ошибок
     * и fallback-глушение этого усилителя (MUTE + AmpMode=MUTED: ApplyVolumes больше его
     * не тронет [D2], монитор тоже пропустит). GLOBAL_EN при отказе AMP_EN не поднимаем. */
    if (!AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, CS35L41_AMP_EN) ||   /* [HDA :559] */
        DspGlobalEn(c, t, i, TRUE)) {    /* D1: GLOBAL_EN после AMP_EN [HDA play_done :573-577] */
        c->DspEnErr[i]++;
        DspRes(c, i, L"EnErr", c->DspEnErr[i]);
        AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg);
        c->AmpVolCur[i] = DspMuteReg;
        c->AmpMode[i] = ELW_AM_MUTED;
        goto out;
    }
    c->DspPlayStarts[i]++;
    DspRes(c, i, L"PlayStarts", c->DspPlayStarts[i]);
out:
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
}

/* Стоп потока [HDA pause_start :584-594 + pause_done :596-613]: mute → GLOBAL_EN=0 → AMP_EN=0 →
 * PAUSE → VMON/IMON=0 → release; release строго после GLOBAL_EN=0 [HDA :528 «Global Enable must
 * be cleared first»]. D6: ответ mailbox проверяем (лог + счётчик), но стоп продолжаем. */
static VOID DspPlayStop(PELISH_PLAT c, ULONG i)
{
    WDFIOTARGET t;
    ULONG sts = 0, mb;
    if (c->DspStopMask & (1u << i)) { DspRes(c, i, L"StopSkip", 1); return; }  /* [2] уже остановлен */
    t = AmpOpen(c, i);
    if (!t) { DspRes(c, i, L"PlayIo", 2); return; }
    c->DspStopMask |= 1u << i;   /* [2] стоп закреплён: повторный Stop (Worker/монитор) пропустится */
    AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg);
    c->AmpVolCur[i] = DspMuteReg;
    DspGlobalEn(c, t, i, FALSE);       /* D1: GLOBAL_EN=0 + PDN_DONE + pdn_patch [HDA pause_start :592-593] */
    AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, 0);               /* [HDA :605] */
    mb = DspMbox(c, t, CS35L41_MBOX_CMD_PAUSE, &sts);                 /* [HDA :607] */
    DspRes(c, i, L"Mbox", sts);
    DspRes(c, i, L"MboxRun", sts);     /* [4E] на стопе потока: 1 = PAUSED */
    DspRes(c, i, L"MboxRc", mb);
    if (mb) {                          /* D6: счётчик ошибок mailbox */
        c->DspMboxErr[i]++;
        DspRes(c, i, L"MboxErr", c->DspMboxErr[i]);
    }
    AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_VMON_EN | CS35L41_IMON_EN, 0);   /* [HDA :608-610] */
    /* release ошибок защиты [HDA error_release :522-527: PROTECT_REL_ERR_IGN 0 → mask → 0] */
    AmpWr(c, t, CS35L41_PROTECT_REL_ERR_IGN, 0);
    AmpWr(c, t, CS35L41_PROTECT_REL_ERR_IGN, CS35L41_PROTECT_REL_ALL);
    AmpWr(c, t, CS35L41_PROTECT_REL_ERR_IGN, 0);
    c->DspPlayStops[i]++;
    DspRes(c, i, L"PlayStops", c->DspPlayStops[i]);
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
}

/* [3] мёртвый DSP (heartbeat/mbox не отвечают): PAUSE с опросами (10 × 1 мс) не шлём —
 * сразу mute + GLOBAL_EN=0 + AMP_EN=0, без ожидания ответа [HDA pause_start :584-594 укороченно].
 * В отличие от DspPlayStop: без DspMbox/VMON/release, стоп закрепляется той же маской. */
static VOID DspQuickOff(PELISH_PLAT c, ULONG i)
{
    WDFIOTARGET t;
    if (c->DspStopMask & (1u << i)) { DspRes(c, i, L"StopSkip", 2); return; }  /* [2] уже остановлен */
    t = AmpOpen(c, i);
    if (!t) { DspRes(c, i, L"PlayIo", 3); return; }
    c->DspStopMask |= 1u << i;
    AmpUpd(c, t, CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK, DspMuteReg);
    c->AmpVolCur[i] = DspMuteReg;
    AmpUpd(c, t, CS35L41_PWR_CTRL1, CS35L41_GLOBAL_EN, 0);   /* без ожидания PDN_DONE */
    AmpUpd(c, t, CS35L41_PWR_CTRL2, CS35L41_AMP_EN, 0);
    c->DspPlayStops[i]++;
    DspRes(c, i, L"PlayStops", c->DspPlayStops[i]);
    DspRes(c, i, L"QuickOff", 1);
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
}

/* выключение усилителя в DSP-режиме: PAUSE → power-down этапа 1 → CTRL_OVRRIDE → стоп ядра */
static VOID DspAmpDown(PELISH_PLAT c, ULONG i)
{
    WDFIOTARGET t = AmpOpen(c, i);
    ULONG sts;
    if (t) { DspMbox(c, t, CS35L41_MBOX_CMD_PAUSE, &sts); WdfIoTargetClose(t); WdfObjectDelete(t); }
    if (c->AmpOn & (1u << i)) AmpDown(c, i);
    t = AmpOpen(c, i);
    if (t) { DspCoreStop(c, t); WdfIoTargetClose(t); WdfObjectDelete(t); }
    c->DspCoreMask &= ~(1u << i);
}

/* отказ DSP у усилителя i: твитер — выключить и оставить выключенным, вуфер — путь этапа 1 */
static VOID DspFallback(PELISH_PLAT c, ULONG i)
{
    if (c->AmpOn & (1u << i)) DspAmpDown(c, i);
    c->DspFailMask |= 1u << i;
    if (elish_amps[i].tweeter) {
        AmpReset(AmpResetPa[i]);               /* чип в сбросе по умолчанию: GLOBAL_EN = 0, DSP стоит */
        c->AmpMode[i] = ELW_AM_OFF;
        DspRes(c, i, L"Fallback", 2);          /* 2 = выключен */
        return;
    }
    c->AmpMode[i] = ELW_AM_STAGE1;
    if (AmpUp(c, i, VolRegAmp(c, i), ELISH_STAGE1_AMP_GAIN) == 0) {
        c->AmpVolCur[i] = VolRegAmp(c, i);
        DspRes(c, i, L"Fallback", 1);          /* 1 = этап 1 */
    } else {
        c->AmpMode[i] = ELW_AM_OFF;
        DspRes(c, i, L"Fallback", 3);          /* 3 = и этап 1 не поднялся */
    }
}

/* Шаг I для всех запущенных: CSPL не в ошибке, MPU VIO = 0; DspLife=1 — MBOX = PAUSED (heartbeat
 * при PAUSE может стоять — его рост проверяет монитор на потоке), DspLife=0 — HB растёт, MBOX = RUNNING */
static VOID DspFinalCheck(PELISH_PLAT c, ULONG pending)
{
    ULONG i, hb, cs, ce, mx, my, mp, mb, sel, sst;
    SleepMs(c, 300);
    for (i = 0; i < 8; i++) {
        WDFIOTARGET t;
        ULONG st = 0;
        if (!(pending & (1u << i))) continue;
        t = AmpOpen(c, i);
        if (!t) { DspRes(c, i, L"Result", DSP_ERR(DSP_S_HB)); DspFallback(c, i); continue; }
        hb = cs = ce = mx = my = mp = mb = sel = sst = 0xFFFFFFFF;
        AmpRd(c, t, ELISH_CTL_HALO_HEARTBEAT, &hb);
        AmpRd(c, t, ELISH_CTL_CSPL_STATE, &cs);
        AmpRd(c, t, ELISH_CTL_CSPL_ERRORNO, &ce);
        AmpRd(c, t, CS35L41_HALO_MPU_XM_VIO_STATUS, &mx);
        AmpRd(c, t, CS35L41_HALO_MPU_YM_VIO_STATUS, &my);
        AmpRd(c, t, CS35L41_HALO_MPU_PM_VIO_STATUS, &mp);
        AmpRd(c, t, CS35L41_CSPL_MBOX_STS, &mb);
        AmpRd(c, t, ELISH_CTL_CAL_R_SELECTED, &sel);
        AmpRd(c, t, ELISH_CTL_CAL_SET_STATUS, &sst);
        DspDumpAll(c, t, NULL, i, L"Route0", L"FwSt0");   /* снимок до первого потока */
        WdfIoTargetClose(t);
        WdfObjectDelete(t);
        DspRes(c, i, L"Hb1", hb);
        DspRes(c, i, L"CsplState", cs);
        DspRes(c, i, L"CsplErr", ce);
        DspRes(c, i, L"MpuVio", (mx ? 1u : 0) | (my ? 2u : 0) | (mp ? 4u : 0));
        DspRes(c, i, L"MboxRun", mb);
        DspRes(c, i, L"CalSelected", sel);
        DspRes(c, i, L"CalSetStatus", sst);
        if (c->DspLife) {
            /* ядро живое подтверждает ACK PAUSE и статус PAUSED [4E]; HB — в мониторе на потоке */
            if ((cs & 0xFFFFFF) == CS35L41_CSPL_ST_ERROR || cs == 0xFFFFFFFF) st = DSP_ERR(DSP_S_CSPL);
            else if (mx || my || mp) st = DSP_ERR(DSP_S_MPU);
            else if (mb != CS35L41_MBOX_STS_PAUSED) st = DSP_ERR(DSP_S_STS);
        } else {
            if (c->DspHbGate && (hb == c->DspHb[i] || hb == 0xFFFFFFFF)) st = DSP_ERR(DSP_S_HB);
            else if ((cs & 0xFFFFFF) == CS35L41_CSPL_ST_ERROR || cs == 0xFFFFFFFF) st = DSP_ERR(DSP_S_CSPL);
            else if (mx || my || mp) st = DSP_ERR(DSP_S_MPU);
            else if (mb != CS35L41_MBOX_STS_RUNNING) st = DSP_ERR(DSP_S_STS);
        }
        DspRes(c, i, L"Result", st);
        if (st) { DspFallback(c, i); continue; }
        c->DspHb[i] = hb;
        c->DspHbStall[i] = 0;
        c->AmpMode[i] = ELW_AM_DSP;            /* громкость придёт из ApplyVolumes (сейчас MUTE) */
        c->AmpVolCur[i] = DspMuteReg;
        c->DspOkMask |= 1u << i;
    }
}

/*
 * Подъём всех усилителей с DSP (вызывается из AmpsUp под AmpLock). mask — AmpMask.
 * Усилители вне DspMask — ровно этап 1.
 */
static VOID DspAmpsUp(PELISH_PLAT c, ULONG mask, PULONG okOut)
{
    ULONG i, r, pending = 0, ok = 0;
    LARGE_INTEGER t0 = KeQueryPerformanceCounter(NULL);
    int pr;

    c->DspOkMask = c->DspFailMask = c->DspFaultMask = 0;
    c->Fw = (CS_WMFW *)ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(CS_WMFW), TAG);
    c->Bin = (CS_BIN *)ExAllocatePool2(POOL_FLAG_NON_PAGED, sizeof(CS_BIN), TAG);
    r = 0xEEEE0001u;
    if (c->Fw && c->Bin) {
        pr = cs_wmfw_parse(ElwFwWmfw, sizeof(ElwFwWmfw), c->Fw);
        r = pr ? (0xEEEE1000u | (ULONG)(-pr)) : ElwFwCheck(c->Fw);
    }
    RegDw(c, L"DspFwCheck", r);

    for (i = 0; i < 8; i++) {
        if (!(mask & (1u << i))) continue;
        if (!(c->DspMask & (1u << i))) {
            c->AmpMode[i] = ELW_AM_STAGE1;
            if (AmpUp(c, i, VolRegAmp(c, i), ELISH_STAGE1_AMP_GAIN) == 0) {
                ok |= 1u << i;
                c->AmpVolCur[i] = VolRegAmp(c, i);
            } else {
                c->AmpMode[i] = ELW_AM_OFF;
            }
            continue;
        }
        if (r) { DspRes(c, i, L"Result", DSP_ERR(DSP_S_NOTRY)); DspFallback(c, i); }
        else {
            ULONG st = DspFwLoad(c, i);
            DspRes(c, i, L"Result", st);
            if (st) DspFallback(c, i);
            else pending |= 1u << i;
        }
        if (c->AmpMode[i] == ELW_AM_STAGE1) ok |= 1u << i;
    }
    if (pending) DspFinalCheck(c, pending);
    for (i = 0; i < 8; i++)
        if ((pending & (1u << i)) && (c->AmpMode[i] == ELW_AM_DSP || c->AmpMode[i] == ELW_AM_STAGE1)) ok |= 1u << i;

    if (c->Fw) { ExFreePoolWithTag(c->Fw, TAG); c->Fw = NULL; }
    if (c->Bin) { ExFreePoolWithTag(c->Bin, TAG); c->Bin = NULL; }
    RegDw(c, L"DspOkMask", c->DspOkMask);
    RegDw(c, L"DspFailMask", c->DspFailMask);
    RegDw(c, L"DspLoadMs", MsSince(c, t0.QuadPart));
    *okOut = ok;
}

/* ---------- монитор во время работы (VolWorker, раз в DspMonMs, под AmpLock) ---------- */
/* раскладка Dsp<PFX>_Mon (REG_BINARY, ULONG[]) — см. DESIGN.md §9 */
static const ULONG DspMonRegs[] = {
    CS35L41_IRQ1_STATUS1, CS35L41_IRQ1_STATUS2, CS35L41_IRQ1_STATUS3, CS35L41_IRQ1_STATUS4,
    CS35L41_CSPL_MBOX_STS, ELISH_CTL_CSPL_STATE, ELISH_CTL_CSPL_ERRORNO, ELISH_CTL_CSPL_TEMPERATURE,
    ELISH_CTL_HALO_HEARTBEAT, ELISH_CTL_BDLOG_MAX_TEMP, ELISH_CTL_BDLOG_MAX_EXC, ELISH_CTL_BDLOG_OVER_TEMP_CNT,
    ELISH_CTL_BDLOG_OVER_EXC_CNT, ELISH_CTL_BDLOG_ABNORMAL_MUTE, ELISH_CTL_BDLOG_VMON_LOW_FLAG, ELISH_CTL_CAL_R_SELECTED,
    ELISH_CTL_SPK_OUTPUT_POWER, ELISH_CTL_ATTENUATION, CS35L41_HALO_MPU_XM_VIO_STATUS, CS35L41_HALO_MPU_YM_VIO_STATUS,
    CS35L41_HALO_MPU_PM_VIO_STATUS, CS35L41_CTRL_OVRRIDE, CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_DIG_VOL_CTRL,
};
#define DSPMON_N    RTL_NUMBER_OF(DspMonRegs)
#define DSPMON_IRQ1 0
#define DSPMON_CS   5
#define DSPMON_TEMP 7
#define DSPMON_HB   8
#define DSPMON_BDMT 9
#define DSPMON_BDEX 10
#define DSPMON_BDOT 11
#define DSPMON_BDAM 13
#define DSPMON_VLOW 14
#define DSPMON_PWR  16
#define DSPMON_MPU  18

/* «индикатор уровня» за тик монитора (DspDiag бит1): BDLOG_MAX_EXC и BDLOG_VMON_LOW_FLAG —
 * удержание максимума в прошивке; после чтения обнуляем, и следующее чтение = «за тик».
 * Счётчики — с начала запуска драйвера. */
static VOID DspLevel(PELISH_PLAT c, WDFIOTARGET t, HANDLE h, ULONG i, const ULONG *v)
{
    WCHAR nm[40];
    ULONG exc = v[DSPMON_BDEX] & 0xFFFFFF, pwr = v[DSPMON_PWR] & 0xFFFFFF, vl = v[DSPMON_VLOW] & 0xFFFFFF;
    if (exc > c->DspExcMax[i]) c->DspExcMax[i] = exc;
    if (pwr && pwr < 0x800000) { c->DspPwrNz[i]++; if (pwr > c->DspPwrMax[i]) c->DspPwrMax[i] = pwr; }
    if (vl) c->DspVlowTicks[i]++;
    if (v[DSPMON_TEMP] != c->DspTempPrev[i]) { c->DspTempChg[i]++; c->DspTempPrev[i] = v[DSPMON_TEMP]; }
    if (c->DspDiag & ELW_DIAG_BDCLR) {
        AmpWr(c, t, ELISH_CTL_BDLOG_MAX_EXC, 0);
        AmpWr(c, t, ELISH_CTL_BDLOG_VMON_LOW_FLAG, 0);
    }
    if (c->DspDiag & ELW_DIAG_IRQCLR) {            /* W1C: в следующем Mon будут только новые биты */
        AmpWr(c, t, CS35L41_IRQ1_STATUS2, v[1]);
        AmpWr(c, t, CS35L41_IRQ1_STATUS3, v[2]);
        AmpWr(c, t, CS35L41_IRQ1_STATUS4, v[3]);
    }
    if (!h) return;
#define DSP_LVL(nmx, val) RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_" nmx, AmpTag[i]); RegDwH(h, nm, (val))
    DSP_LVL(L"ExcTick", exc);
    DSP_LVL(L"ExcMax", c->DspExcMax[i]);
    DSP_LVL(L"PwrTick", pwr);
    DSP_LVL(L"PwrMax", c->DspPwrMax[i]);
    DSP_LVL(L"PwrNzTicks", c->DspPwrNz[i]);
    DSP_LVL(L"VmonLowTicks", c->DspVlowTicks[i]);
    DSP_LVL(L"TempChg", c->DspTempChg[i]);
#undef DSP_LVL
}

static VOID DspMonitor(PELISH_PLAT c)
{
    ULONG i, k, v[DSPMON_N], fault;
    HANDLE h;
    AmpLock(c);
    if (!c->AmpsReady) { AmpUnlock(c); return; }
    c->DspMonCount++;
    h = RegOpen(c, KEY_WRITE);
    for (i = 0; i < 8; i++) {
        WDFIOTARGET t;
        WCHAR nm[32];
        if (c->AmpMode[i] != ELW_AM_DSP) continue;
        fault = 0;
        t = AmpOpen(c, i);
        if (!t) { if (++c->DspIoFail[i] >= 3) fault |= DSP_F_IO; }
        else {
            BOOLEAN io = TRUE;
            for (k = 0; k < DSPMON_N; k++) if (!AmpRd(c, t, DspMonRegs[k], &v[k])) io = FALSE;
            if (io) {
                DspLevel(c, t, h, i, v);
                /* 129 чтений на усилитель: при ≤ 2 DSP-усилителях — каждый тик, иначе каждый 4-й (не держать AmpLock) */
                if ((c->DspDiag & ELW_DIAG_ROUTE) &&
                    (((c->DspCoreMask & (c->DspCoreMask - 1)) & ((c->DspCoreMask & (c->DspCoreMask - 1)) - 1)) == 0 ||
                     (c->DspMonCount & 3) == 1))
                    DspDumpAll(c, t, h, i, L"Route", L"FwSt");
            }
            WdfIoTargetClose(t);
            WdfObjectDelete(t);
            if (!io) { if (++c->DspIoFail[i] >= 3) fault |= DSP_F_IO; }
            else {
                c->DspIoFail[i] = 0;
                /* HB — только при активном фронте потока: при PAUSE (DspLife=1, поток стоит)
                 * heartbeat может стоять — это не отказ [4E «на стопе Fault не растёт»] */
                if (v[DSPMON_HB] == c->DspHb[i]) {
                    if (!c->DspLife || c->DspPlayOn) {
                        if (++c->DspHbStall[i] >= 2) fault |= DSP_F_HB;
                    } else {
                        c->DspHbStall[i] = 0;
                    }
                } else c->DspHbStall[i] = 0;
                c->DspHb[i] = v[DSPMON_HB];
                if ((v[DSPMON_CS] & 0xFFFFFF) == CS35L41_CSPL_ST_ERROR) fault |= DSP_F_CSPL;
                if (v[DSPMON_MPU] | v[DSPMON_MPU + 1] | v[DSPMON_MPU + 2]) fault |= DSP_F_MPU;
                if (v[DSPMON_TEMP] > c->DspTempMax[i] && v[DSPMON_TEMP] < 0x800000) c->DspTempMax[i] = v[DSPMON_TEMP];
                if (h) {
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_Mon", AmpTag[i]);
                    RegSetH(h, nm, REG_BINARY, v, sizeof(v));
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_Irq1", AmpTag[i]);
                    RegDwH(h, nm, v[DSPMON_IRQ1]);
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_Temp", AmpTag[i]);
                    RegDwH(h, nm, v[DSPMON_TEMP]);
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_TempMax", AmpTag[i]);
                    RegDwH(h, nm, c->DspTempMax[i]);
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_BdMaxTemp", AmpTag[i]);
                    RegDwH(h, nm, v[DSPMON_BDMT]);
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_BdOverTemp", AmpTag[i]);
                    RegDwH(h, nm, v[DSPMON_BDOT]);
                    RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_BdAbnMute", AmpTag[i]);
                    RegDwH(h, nm, v[DSPMON_BDAM]);
                }
            }
        }
        if (fault) {
            /* DSP умер/в ошибке: твитер — выключить совсем, вуфер — заглушить */
            c->DspFaultMask |= 1u << i;
            c->DspOkMask &= ~(1u << i);
            if (h) {
                RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_Fault", AmpTag[i]);
                RegDwH(h, nm, fault);
            }
            if (elish_amps[i].tweeter) {
                DspAmpDown(c, i);
                c->AmpMode[i] = ELW_AM_OFF;
            } else {
                /* D3: вуфер с отказом DSP: полный стоп «как DspPlayStop» — только при AmpOn и живом DSP;
                 * мёртвый (heartbeat/mbox fail) — PAUSE не шлём (DspMbox ждал бы 10 опросов): сразу
                 * mute + GLOBAL_EN=0 + AMP_EN=0 [HDA pause_start :584-594 укороченно]. Обе ветки
                 * закрепляют стоп маской DspStopMask [2] — повторный Stop (Worker/монитор) пропускается. */
                c->AmpMode[i] = ELW_AM_MUTED;
                if (c->AmpOn & (1u << i)) {
                    if ((fault & (DSP_F_HB | DSP_F_IO)) || c->DspMboxErr[i])
                        DspQuickOff(c, i);      /* DSP мёртв: без PAUSE */
                    else
                        DspPlayStop(c, i);      /* DSP отвечает: полный стоп */
                }
            }
        }
    }
    if (h) {
        RegDwH(h, L"DspMonCount", c->DspMonCount);
        RegDwH(h, L"DspOkMask", c->DspOkMask);
        RegDwH(h, L"DspFaultMask", c->DspFaultMask);
        ZwClose(h);
    }
    AmpUnlock(c);
}

/* ---------- «сырой дамп» (DspRawDump = 1): вся карта CS35L41 без памяти DSP, только чтение ----------
 * Список — ElwRawRegs[] (633 регистра: карта 0..0x17FFF, IRQ, mailbox, DSP-контролы, окна XM-контролов
 * прошивки). Результат — Dsp<PFX>_<what>: REG_BINARY, пары ULONG {адрес, значение} (little-endian,
 * как в Windows), 0xDEADBEEF в значении = не прочиталось. Подряд идущие адреса читаются одним burst
 * (тот же набор адресов, что и по одному); при ошибке burst — по одному. */
#define ELW_RAW_BURST_WORDS  32u
#define ELW_RAW_BAD          0xDEADBEEFu

static ULONG DspRawDumpAmp(PELISH_PLAT c, ULONG i, PCWSTR what)
{
    WDFIOTARGET t = AmpOpen(c, i);
    ULONG *pr;
    ULONG k = 0, j, n, bad = 0;
    HANDLE h;
    WCHAR nm[40];
    if (!t) return 0xFFFFFFFFu;
    pr = (ULONG *)ExAllocatePool2(POOL_FLAG_NON_PAGED, ELW_RAW_N * 2 * sizeof(ULONG), TAG);
    if (!pr) { WdfIoTargetClose(t); WdfObjectDelete(t); return 0xFFFFFFFEu; }
    while (k < ELW_RAW_N) {
        n = 1;
        while (k + n < ELW_RAW_N && n < ELW_RAW_BURST_WORDS && ElwRawRegs[k + n] == ElwRawRegs[k] + 4 * n) n++;
        if (n > 1 && AmpBurstRd(c, t, ElwRawRegs[k], 4 * n)) {
            for (j = 0; j < n; j++) {
                const UCHAR *p = c->Burst + 8 + 4 * j;
                pr[2 * (k + j)]     = ElwRawRegs[k + j];
                pr[2 * (k + j) + 1] = (ULONG)p[0] << 24 | (ULONG)p[1] << 16 | (ULONG)p[2] << 8 | p[3];
            }
        } else {
            for (j = 0; j < n; j++) {
                pr[2 * (k + j)] = ElwRawRegs[k + j];
                if (!AmpRd(c, t, ElwRawRegs[k + j], &pr[2 * (k + j) + 1])) { pr[2 * (k + j) + 1] = ELW_RAW_BAD; bad++; }
            }
        }
        k += n;
    }
    WdfIoTargetClose(t);
    WdfObjectDelete(t);
    h = RegOpen(c, KEY_WRITE);
    if (h) {
        RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_%s", AmpTag[i], what);
        RegSetH(h, nm, REG_BINARY, pr, ELW_RAW_N * 2 * sizeof(ULONG));
        RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"Dsp%s_%sBad", AmpTag[i], what);
        RegDwH(h, nm, bad);
        ZwClose(h);
    }
    ExFreePoolWithTag(pr, TAG);
    return bad;
}

/* всем усилителям в DSP-режиме; AmpLock берётся на каждый усилитель отдельно (громкость не ждёт весь дамп) */
static VOID DspRawDumpAll(PELISH_PLAT c, PCWSTR what, const LONGLONG *t0)
{
    ULONG i;
    for (i = 0; i < 8; i++) {
        WCHAR nm[40];
        BOOLEAN dsp;
        AmpLock(c);
        dsp = c->AmpsReady && c->AmpMode[i] == ELW_AM_DSP;
        if (dsp) {
            LARGE_INTEGER a = KeQueryPerformanceCounter(NULL);
            ULONG bad = DspRawDumpAmp(c, i, what), ms;
            LARGE_INTEGER b = KeQueryPerformanceCounter(NULL);
            ms = t0 ? (ULONG)((a.QuadPart - *t0) * 1000 / c->Freq) : 0;   /* мс от старта потока до начала дампа */
            RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"%sMs", what);
            DspRes(c, i, nm, ms);
            RtlStringCchPrintfW(nm, RTL_NUMBER_OF(nm), L"%sDurMs", what);
            DspRes(c, i, nm, (ULONG)((b.QuadPart - a.QuadPart) * 1000 / c->Freq));
            if (bad >= 0xFFFFFFFEu) DspRes(c, i, L"RawErr", bad);
        }
        AmpUnlock(c);
    }
}

/* вызывается из VolWorker по таймауту (раз в ≤ 250 мс при DspRawDump = 1).
 *  поток не идёт:   один раз за запуск драйвера — RawIdle (эталон «тишина»);
 *  поток стартовал: сразу — Raw0; через DspRawDelayMs — Raw (то, что сравнивать с Android «во время тона»);
 *  поток остановился: ждём следующего старта (Raw0/Raw перезапишутся). */
static VOID DspRawTick(PELISH_PLAT c)
{
    BOOLEAN run = (c->State == ELW_ST_RUN);
    LARGE_INTEGER now;
    if (!c->AmpsReady || !c->DspOkMask) return;
    if (!run) {
        if (c->DspRawPh) c->DspRawPh = 0;
        if (!c->DspRawIdle) {
            c->DspRawIdle = TRUE;
            DspRawDumpAll(c, L"RawIdle", NULL);
        }
        return;
    }
    now = KeQueryPerformanceCounter(NULL);
    if (c->DspRawPh == 0) {
        c->DspRawT0 = now.QuadPart;
        c->DspRawRuns++;
        c->DspRawPh = 1;
        RegDw(c, L"DspRawRuns", c->DspRawRuns);
        DspRawDumpAll(c, L"Raw0", &c->DspRawT0);
    } else if (c->DspRawPh == 1 && (ULONG)((now.QuadPart - c->DspRawT0) * 1000 / c->Freq) >= c->DspRawDelay) {
        c->DspRawPh = 2;
        DspRawDumpAll(c, L"Raw", &c->DspRawT0);
    }
}
