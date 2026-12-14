/*
 * cs35l41_dsp_seq.h -- этап 2: последовательности для DSP HALO усилителя CS35L41
 *                      (защита динамика Cirrus CSPL) на elish.
 *
 * Дополняет cs35l41_regs.h (адреса, CS35L41_REG_WRITE/UPDATE, MPU-таблица,
 * pup/pdn-патчи) и cs35l41_fw.h (разбор wmfw/bin). Чистый C, без WDK.
 *
 * Метки как в cs35l41_regs.h: [K81] — сверено с ref/xiaomi-k81 (wm_adsp.c,
 * cs35l41.c), [AL] — сверено с Windows-драйвером nabu (Project-Aloha,
 * /tmp/elish-audio-rs/web/cs35l41*.c), [FW] — выведено из разбора файлов
 * прошивки (tools/fwdump), [ASSUMPTION] — не проверено.
 *
 * Порядок применения — DSP_PLAN.md §3. Кратко на один усилитель:
 *   A. probe этапа 1 (reset, OTP, errata, буст, ASP, PLL) — как сейчас;
 *   B. ядро стоит: запись wmfw-блоков, затем bin-блоков (cs35l41_fw.c);
 *   C. проверка чтением: ID-заголовок XM (cs35l41_dsp_verify_xm[]);
 *   D. калибровка CAL_R/CAL_STATUS/CAL_CHECKSUM (ядро ещё стоит!);
 *   E. MPU (cs35l41_halo_mpu_cfg[] из regs.h), скорости, CORE_EN;
 *   F. маршрут DSP (cs35l41_dsp_path[]), затем power-up с мониторами;
 *   G. mailbox RESUME (cs35l41_cspl_mbox_cmd()), проверка статуса;
 *   стоп: PAUSE -> power-down этапа 1 -> CTRL_OVRRIDE.FILT_GLOBAL_OVR = 0.
 */
#ifndef CS35L41_DSP_SEQ_H
#define CS35L41_DSP_SEQ_H

#include "cs35l41_regs.h"

/* ------------------------------------------------------------------------ */
/* Поля HALO [K81 wm_adsp.c]                                               */
/* ------------------------------------------------------------------------ */
#define CS35L41_HALO_CORE_EN           0x00000001u /* CCM_CORE_CTRL bit0           */
#define CS35L41_HALO_CORE_RESET        0x00000200u /* [AL]/mainline cs_dsp; [K81] не трогает */
#define CS35L41_HALO_CORE_SOFT_RESET   0x00000001u /* DSP1_CORE_SOFT_RESET bit0     */
#define CS35L41_HALO_WDT_EN            0x00000001u /* DSP1_WDT_CONTROL bit0         */
#define CS35L41_HALO_DSP_RATE_MASK     0x0000001Fu /* DSP1_RXn/TXn_RATE [4:0]       */
#define CS35L41_HALO_RATE_48K          0x01u       /* [K81] rx/tx_rate_cache = 1, [AL] fs_errata = 1 */
#define CS35L41_HALO_RATE_STEP         8u          /* RXn = RX1 + 8*(n-1)           */
#define CS35L41_HALO_N_RATES           8u          /* CS35L41_DSP_N_RX/TX_RATES     */
#define CS35L41_HALO_RATE_SETTLE_US    300u        /* udelay(300) в wm_halo_set_rate_block */

#define CS35L41_DSP1_SCRATCH2          0x02B805C8u /* show_fw_status: SCRATCH1..4  */
#define CS35L41_DSP1_SCRATCH3          0x02B805D0u
#define CS35L41_DSP1_SCRATCH4          0x02B805D8u
#define CS35L41_HALO_MPU_XM_VIO_STATUS 0x02BC3104u /* base + 0x43104, для отладки  */
#define CS35L41_HALO_MPU_YM_VIO_STATUS 0x02BC310Cu
#define CS35L41_HALO_MPU_PM_VIO_STATUS 0x02BC3114u
#define CS35L41_HALO_AHBM_WIN_DBG0     0x02BC2040u /* base + 0x42040                */
#define CS35L41_HALO_AHBM_WIN_DBG1     0x02BC2044u

/* CTRL_OVRRIDE bit2: [K81] обход PB 5.41.6 — прошивка ставит бит, драйвер
 * сбрасывает его при каждом PRE_PMD виджета DSP1 (лишнее потребление). */
#define CS35L41_FILT_GLOBAL_OVR        0x00000004u

/* CSPL_COMMAND / CSPL_STATE (XM-контролы алгоритма 0xCD) [K81 cs35l41.h] */
#define CS35L41_CSPL_CMD_NONE          0u
#define CS35L41_CSPL_CMD_MUTE          1u
#define CS35L41_CSPL_CMD_UNMUTE        2u
#define CS35L41_CSPL_CMD_UPDATE_PARAM  8u
#define CS35L41_CSPL_ST_RUNNING        0u
#define CS35L41_CSPL_ST_ERROR          1u
#define CS35L41_CSPL_ST_MUTED          2u
#define CS35L41_CSPL_ST_REINITING      3u
#define CS35L41_CSPL_ST_DIAGNOSING     6u

/* ------------------------------------------------------------------------ */
/* Адреса контролов spk-prot.wmfw v0.33.0 [FW] (fwdump; формула              */
/* wm_coeff_base_reg: XM = 0x02800000 + (alg.xm_base + off)*4,               */
/* YM = 0x03400000 + (alg.ym_base + off)*4).  Алгоритм CSPL 0xCD:            */
/* xm_base 0x94, ym_base 0x0E; прошивка 0x400A4: xm_base 0x1E0.              */
/* Если wmfw другой версии — считать через cs_wmfw_ctl_reg(), а не отсюда.   */
/* Все значения — 24 бита в младших разрядах BE32-регистра.                  */
/* ------------------------------------------------------------------------ */
#define ELISH_CTL_CSPL_ENABLE          0x02800250u /* =1 по умолчанию               */
#define ELISH_CTL_CSPL_COMMAND         0x02800254u
#define ELISH_CTL_CSPL_STATE           0x02800258u
#define ELISH_CTL_CSPL_ERRORNO         0x0280025Cu
#define ELISH_CTL_CSPL_TEMPERATURE     0x02800260u /* оценка температуры катушки     */
#define ELISH_CTL_CAL_R                0x02800268u /* =0 в образе wmfw!             */
#define ELISH_CTL_CAL_AMBIENT          0x0280026Cu /* =23 (°C) в образе wmfw         */
#define ELISH_CTL_CAL_STATUS           0x02800270u
#define ELISH_CTL_CAL_CHECKSUM         0x02800274u
#define ELISH_CTL_CAL_R_SELECTED       0x02800278u /* какое R0 реально взял алгоритм */
#define ELISH_CTL_CAL_SET_STATUS       0x0280027Cu /* [ASSUMPTION] статус приёма CAL */
#define ELISH_CTL_BDLOG_MAX_TEMP       0x02800358u /* off 66 */
#define ELISH_CTL_BDLOG_MAX_EXC        0x0280035Cu
#define ELISH_CTL_BDLOG_OVER_TEMP_CNT  0x02800360u
#define ELISH_CTL_BDLOG_OVER_EXC_CNT   0x02800364u
#define ELISH_CTL_BDLOG_ABNORMAL_MUTE  0x02800368u
#define ELISH_CTL_BDLOG_VMON_LOW_FLAG  0x0280036Cu
#define ELISH_CTL_CH_BAL               0x02800374u /* 0 = Off, 0x400000 = Swap On [K81] */
#define ELISH_CTL_ATTENUATION          0x02800378u /* 0x7FFFFF = 1.0                 */
#define ELISH_CTL_SPK_OUTPUT_POWER     0x0280037Cu
#define ELISH_CTL_UPDATE_PARAMS_CONFIG 0x03400038u /* YM, 400 байт = 100 слов        */
#define ELISH_CTL_HALO_STATE           0x02800780u
#define ELISH_CTL_HALO_HEARTBEAT       0x02800784u /* должен расти при CORE_EN       */
#define ELISH_CTL_FIRMWARE_STATE       0x028007A4u /* off 9 */
/* диагностика «нет звука» (адреса из wmfw; сверяются ElwFwCheck и tools/dsptest.c) */
#define ELISH_CTL_AUDIO_BLK_SIZE       0x02800788u /* 400a4 off 2, =32 в образе     */
#define ELISH_CTL_GLOBAL_FS_HW         0x0280079Cu /* 400a4 GLOBAL_SAMPLE_RATE_HW   */
#define ELISH_CTL_MULTIRATE_BANDS      0x028007A0u
#define ELISH_CTL_EVENT_TIMEOUT        0x028007A8u
#define ELISH_CTL_FULL_US_BYPASS       0x028007B0u
#define ELISH_CTL_MAX_LRCLK_DELAY      0x028007B4u
#define ELISH_CTL_UPDT_PRMS            0x02800264u
#define ELISH_CTL_DIAG_F0              0x02800280u
#define ELISH_CTL_DIAG_Z_LOW_DIFF      0x02800284u
#define ELISH_CTL_DIAG_F0_STATUS       0x02800288u
#define ELISH_CTL_RTLOG_ENABLE         0x0280028Cu
#define ELISH_CTL_RTLOG_STATE          0x02800290u
#define ELISH_CTL_RTLOG_COUNT          0x02800294u
#define ELISH_CTL_REDUCE_POWER         0x02800370u
#define ELISH_CTL_ALGO_FRAME_DELAY     0x02800380u
#define CS35L41_ALG_ID_EVLOG           0x0000F20Bu
#define ELISH_CTL_EVLOG_ENABLED        0x028005C0u /* f20b off 0 */
#define ELISH_CTL_EVLOG_WAS_DISABLED   0x028005C4u
#define ELISH_CTL_EVLOG_LOST           0x028005D4u /* NUM_LOST_EVENTS */
#define ELISH_CTL_EVLOG_BUF_COUNT      0x028005E0u
#define ELISH_CTL_EVLOG_FREE_SLOTS     0x028005E4u
#define ELISH_CTL_EVLOG_W_PTR          0x028005E8u

/* ------------------------------------------------------------------------ */
/* C. Проверка после загрузки wmfw: ID-заголовок в XM (unpacked24 чтение)    */
/*    Ожидания выведены из packed-XM файла [FW] и совпадают с тем, что       */
/*    wm_halo_setup_algs() [K81] читает с железа. Несовпадение = ошибка      */
/*    записи (порядок байт, burst, адресация) — DSP не запускать.            */
/* ------------------------------------------------------------------------ */
typedef struct _CS35L41_REG_EXPECT {
	CS_U32 reg;
	CS_U32 mask;
	CS_U32 val;
} CS35L41_REG_EXPECT;

static const CS35L41_REG_EXPECT cs35l41_dsp_verify_xm[] = {
	{ 0x02800000u, 0x00FFFFFFu, 0x00040000u }, /* core_id                     */
	{ 0x02800004u, 0x00FF0000u, 0x00030000u }, /* block_rev = 3 (>>16)        */
	{ 0x02800008u, 0x00FFFFFFu, 0x00000002u }, /* vendor_id = Cirrus          */
	{ 0x0280000Cu, 0x00FFFFFFu, 0x000400A4u }, /* fw_id HALO CSPL             */
	{ 0x02800010u, 0x00FFFFFFu, 0x00002100u }, /* fw v0.33.0 = версия .bin    */
	{ 0x02800024u, 0x00FFFFFFu, 0x00000002u }, /* n_algs                      */
	{ 0x02800028u, 0x00FFFFFFu, 0x000000CDu }, /* alg[0].id = CSPL            */
	{ 0x02800030u, 0x00FFFFFFu, 0x00000094u }, /* alg[0].xm_base              */
	{ 0x02800038u, 0x00FFFFFFu, 0x0000000Eu }, /* alg[0].ym_base              */
	{ 0x02800040u, 0x00FFFFFFu, 0x0000F20Bu }, /* alg[1].id (event log)       */
	{ 0x02800058u, 0x00FFFFFFu, 0x00BEDEADu }, /* терминатор списка           */
};
/* После bin: YM unpacked слово 1320 (H) / 1328 (L) = 0x080000 — проверка, что
 * тюнинг лёг по нужному адресу (H: 0x034014A0, L: 0x034014C0). */

/* ------------------------------------------------------------------------ */
/* D. Калибровка (ядро должно стоять — «calibration can only be applied      */
/*    whilst the DSP is not running», mainline cs35l41_hda; [K81] пишет её   */
/*    в POST_PMU до start_core).                                             */
/* ------------------------------------------------------------------------ */
#define CS35L41_CAL_STATUS_OK          1u   /* [K81] CAL_STATUS_DEFAULT = 1         */
#define CS35L41_CAL_AMBIENT_DEFAULT_C  30u  /* [K81] AMBIENT_DEFAULT (режим Calibration) */
/* CAL_CHECKSUM = CAL_R + CAL_STATUS [K81 wm_adsp_cal_r_put] */
#define CS35L41_CAL_CHECKSUM(r, st)    ((CS_U32)(((r) + (st)) & 0x00FFFFFFu))

typedef struct _ELISH_AMP_CAL {
	CS_U32 cal_r;       /* 0 = нет данных -> см. DSP_PLAN.md §5, не запускать на высоком уровне */
	CS_U32 cal_status;  /* 1 = откалибровано                                    */
	CS_U32 cal_checksum;
} ELISH_AMP_CAL;

/* elishwav: НЕ используется — настоящие значения R0 этого планшета (живой tinymix)
 * в dspcore.h, ElwCalR[], с переопределением из реестра CalR_<PFX>. */
static const ELISH_AMP_CAL elish_amp_cal[ELISH_AMP_COUNT] = {
	{ 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 },
	{ 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 },
};

/* ------------------------------------------------------------------------ */
/* E. Запуск ядра [K81 wm_adsp_event POST_PMU -> wm_halo_configure_mpu ->    */
/*    wm_halo_start_core]. Перед этим: cs35l41_halo_mpu_cfg[] (regs.h).      */
/* ------------------------------------------------------------------------ */
static const CS35L41_REG_UPDATE cs35l41_halo_rates[] = {
	{ CS35L41_DSP1_RX1_RATE + 0 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 1 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 2 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 3 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 4 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 5 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 6 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_RX1_RATE + 7 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 0 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 1 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 2 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 3 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 4 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 5 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 6 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
	{ CS35L41_DSP1_TX1_RATE + 7 * 8u, CS35L41_HALO_DSP_RATE_MASK, CS35L41_HALO_RATE_48K },
};
/* затем пауза CS35L41_HALO_RATE_SETTLE_US, затем: */
static const CS35L41_REG_UPDATE cs35l41_halo_start[] = {
	/* [K81] только CORE_EN. [AL]/mainline: сначала RESET|EN, затем RESET=0 —
	 * держим вариант K81 (это то, что работает на elish в Android). */
	{ CS35L41_DSP1_CCM_CORE_CTRL, CS35L41_HALO_CORE_EN, CS35L41_HALO_CORE_EN },
};
/* Проверка: через 1–5 мс HALO_HEARTBEAT меняется между двумя чтениями,
 * MPU *_VIO_STATUS = 0, DSP_MBOX_2 = 0 (RUNNING) или 1 (PAUSED). */

/* Остановка ядра (выгрузка драйвера / смена прошивки) [K81 PRE_PMD]:
 * WDT off -> CORE_EN = 0 -> CORE_SOFT_RESET = 1 */
static const CS35L41_REG_UPDATE cs35l41_halo_stop[] = {
	{ CS35L41_DSP1_WDT_CONTROL,    CS35L41_HALO_WDT_EN,         0 },
	{ CS35L41_DSP1_CCM_CORE_CTRL,  CS35L41_HALO_CORE_EN,        0 },
	{ CS35L41_DSP1_CORE_SOFT_RESET, CS35L41_HALO_CORE_SOFT_RESET, CS35L41_HALO_CORE_SOFT_RESET },
};

/* ------------------------------------------------------------------------ */
/* F. Маршрут с DSP. Отличие от cs35l41_android_path[] (regs.h): ASP TX     */
/*    НЕ включаем (эхо-референс для AEC нам не нужен; общий SDOUT на 8       */
/*    чипов — лишний риск), громкость/усиление — безопасные, не Android.     */
/* ------------------------------------------------------------------------ */
#define ELISH_STAGE2_AMP_GAIN       0u          /* стартуем с 0.5 дБ, Android = 18 (18.5 дБ) */
#define ELISH_STAGE2_DIG_VOL_X8     (-20 * 8)   /* -20 дБ, как этап 1                       */

static const CS35L41_REG_UPDATE cs35l41_dsp_path[] = {
	{ CS35L41_DAC_PCM1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_DSP_TX1 },      /* PCM Source = DSP  */
	{ CS35L41_DSP1_RX1_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX1 },   /* DSP RX1 = ASPRX1  */
	{ CS35L41_DSP1_RX2_SRC,  CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ASPRX2 },   /* DSP RX2 = ASPRX2  */
	/* RX5..RX8 = VPMON/CLASSH/TEMPMON/RSVD — уже в статической конфигурации этапа 1 */
	{ CS35L41_ASP_TX1_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },     /* Android: DSPTX1   */
	{ CS35L41_ASP_TX2_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX3_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	{ CS35L41_ASP_TX4_SRC,   CS35L41_SRC_MASK, CS35L41_INPUT_SRC_ZERO },
	/* Android: у всех 8 ASPRX1 = слот 0 (L), ASPRX2 = слот 1 (R); кого из них
	 * слышит динамик, решает блок Mix тюнинга + CH_BAL. Проверить на слух (H5). */
	{ CS35L41_SP_FRAME_RX_SLOT, CS35L41_ASP_RX1_SLOT_MASK | CS35L41_ASP_RX2_SLOT_MASK, CS35L41_RX_SLOTS(0, 1) },
	{ CS35L41_AMP_GAIN_CTRL, CS35L41_AMP_GAIN_PCM_MASK, ELISH_STAGE2_AMP_GAIN << CS35L41_AMP_GAIN_PCM_SHIFT },
	{ CS35L41_AMP_DIG_VOL_CTRL, CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK,
	  CS35L41_DIG_VOL_REG(ELISH_STAGE2_DIG_VOL_X8, CS35L41_AMP_SFT_RAMP_4MS) &
	  (CS35L41_AMP_PCM_VOL_MASK | CS35L41_AMP_SFT_RAMP_MASK) },
	/* как Android [MIX]: DRE, шумовой гейт, VPBR */
	{ CS35L41_PWR_CTRL3,     CS35L41_DRE_EN, CS35L41_DRE_EN },
	{ CS35L41_NG_CFG,        0x00003FFFu, 16245u },
	{ CS35L41_VPBR_CFG,      0x07FFFFFFu, 33575688u },
};

/* Power-up с DSP (вместо cs35l41_stage1_power_up_pre[]): мониторы VMON/IMON/
 * VPMON/VBSTMON/TEMPMON обязательны — без IMON/VMON защита слепая [K81 DAPM:
 * "DSP1" <- IMON/VMON/VBSTMON/VPMON/TEMPMON ADC]. PWR_CTRL2 = 0x3721 ([AL] то же). */
static const CS35L41_REG_UPDATE cs35l41_dsp_power_up_pre[] = {
	{ CS35L41_SP_ENABLES, CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN |
	                      CS35L41_ASP_TX1_EN | CS35L41_ASP_TX2_EN | CS35L41_ASP_TX3_EN | CS35L41_ASP_TX4_EN,
	                      CS35L41_ASP_RX1_EN | CS35L41_ASP_RX2_EN },          /* TX выкл.           */
	{ CS35L41_PWR_CTRL3,  CS35L41_CLASSH_EN, CS35L41_CLASSH_EN },
	{ CS35L41_PWR_CTRL2,  CS35L41_AMP_EN | CS35L41_BST_EN_MASK | CS35L41_PWR_CTRL2_DSP_MONITORS,
	                      CS35L41_AMP_EN | (CS35L41_BST_EN_DEFAULT << CS35L41_BST_EN_SHIFT) |
	                      CS35L41_PWR_CTRL2_DSP_MONITORS },                   /* 0x3721             */
};
/* затем cs35l41_pup_patch[], GLOBAL_EN, PUP_DONE (как этап 1) */

/* Стоп: mailbox PAUSE -> power-down этапа 1 -> этот патч [K81 PRE_PMD DSP1] */
static const CS35L41_REG_UPDATE cs35l41_dsp_post_stop[] = {
	{ CS35L41_CTRL_OVRRIDE, CS35L41_FILT_GLOBAL_OVR, 0 },
};

/* ------------------------------------------------------------------------ */
/* G. Mailbox CSPL [K81 cs35l41_set_csplmboxcmd], на каждую команду:         */
/*  1. IRQ2_STATUS2 = 1<<20 (W1C, «DSP sticky»)                              */
/*  2. IRQ1_STATUS2 = 1<<21 (W1C, «AP sticky»)                               */
/*  3. IRQ2_MASK2 &= ~(1<<20)                                                */
/*  4. DSP_VIRT1_MBOX_1 = cmd                                                */
/*  5. до 5 раз: ждать 1 мс, читать IRQ1_STATUS2; бит21 -> W1C, ack          */
/*  6. IRQ2_MASK2 |= 1<<20                                                   */
/*  7. DSP_MBOX_2 -> статус, сверить cs35l41_mbox_expect()                   */
/* При старте воспроизведения [K81 dsp_load_ev POST_PMU]: прочитать MBOX_2:  */
/*  RDY_FOR_REINIT -> REINIT; PAUSED или RUNNING -> RESUME.                  */
/* При стопе [K81 main_amp_event POST_PMD]: PAUSE (или STOP_PRE_REINIT, если */
/* надо перечитать тюнинг). Команды и статусы — enum в cs35l41_regs.h.       */
/* ------------------------------------------------------------------------ */
#define CS35L41_MBOX_POLL_US     1000u
#define CS35L41_MBOX_POLL_TRIES  5u

static const CS35L41_REG_WRITE cs35l41_mbox_pre[] = {
	{ CS35L41_IRQ2_STATUS2, CS35L41_CSPL_MBOX_DRV_IRQ, 0 },
	{ CS35L41_IRQ1_STATUS2, CS35L41_CSPL_MBOX_ACK,     0 },
};
/* + RMW IRQ2_MASK2 (бит20 = 0), запись команды, опрос, RMW IRQ2_MASK2 (бит20 = 1) */

/* ожидаемый статус после команды; -1 = любой */
static __inline int cs35l41_mbox_expect(CS_U32 cmd)
{
	switch (cmd) {
	case CS35L41_MBOX_CMD_PAUSE:           return CS35L41_MBOX_STS_PAUSED;
	case CS35L41_MBOX_CMD_RESUME:          return CS35L41_MBOX_STS_RUNNING;
	case CS35L41_MBOX_CMD_REINIT:          return CS35L41_MBOX_STS_RUNNING;
	case CS35L41_MBOX_CMD_STOP_PRE_REINIT: return CS35L41_MBOX_STS_RDY_FOR_REINIT;
	default:                               return -1;
	}
}

/* ------------------------------------------------------------------------ */
/* Fast use case (необязательно для музыки) [K81 cs35l41_do_fast_switch]:    */
/*  CSV "<N>,v1,...,v(N-1)" -> BE32[N] (первое слово = N) в                  */
/*  CSPL_UPDATE_PARAMS_CONFIG, затем CSPL_COMMAND = 8, ждать CSPL_STATE == 0  */
/*  (5 × 100 мкс). Ядро должно работать.                                     */
/* С FAST_SWITCH_WORKAROUND (он включён в K81) файл применяется только при    */
/* СМЕНЕ индекса (music -> voice -> music), т.е. при обычной музыке Android  */
/* играет с «голым» .bin. *-music.txt у B* — это +1 дБ (H, 0x47CF26 = 1.122) */
/* и +2 дБ (L, 0x50923B = 1.259) к 0x400000 = 1.0; у T* файлы пустые.        */
/* ------------------------------------------------------------------------ */

#endif /* CS35L41_DSP_SEQ_H */
