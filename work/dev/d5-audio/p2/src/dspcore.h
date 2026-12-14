/*
 * dspcore.h — логика этапа 3 (DSP защиты Cirrus в CS35L41) без WDK: её же собирает хостовый
 * тест tools/dsptest.c. Здесь нет ввода-вывода: только план записи прошивки чанками, проверки
 * тюнинга, сверка памяти DSP с образом, калибровка R0.
 *
 * Включается из dsp.h (драйвер) и tools/dsptest.c (хост) после cs35l41_fw.h / cs35l41_dsp_seq.h.
 * Порядок усилителей везде = ELISH_AMP_ID = порядок I2C-ресурсов ACPI: BRH BLH BRL BLL TRH TLH TLL TRL.
 */
#pragma once

#include "cs35l41_fw.h"
#include "cs35l41_dsp_seq.h"

/* ------------------------------------------------------------------------ */
/* Калибровка R0 — живой Android этого планшета (tinymix «<PFX> DSP Set CAL_R», */
/* root, 2026-11-02; файлы persist cs35l41_cal_spk1..8.bin, HAL spk1..8 =     */
/* TRH TLH TRL TLL BRH BLH BLL BRL; dmesg «1-0042 put cal_r = 9538» = BRL).   */
/* Ом = CAL_R × 5,85714 / 8192 (cirrus.cfg). CAL_STATUS = 1,                   */
/* CAL_CHECKSUM = CAL_R + 1. Переопределяется реестром CalR_<PFX>.            */
/* ------------------------------------------------------------------------ */
static const CS_U32 ElwCalR[ELISH_AMP_COUNT] = {
	9409,   /* BRH (spk5) 6,73 Ом */
	9437,   /* BLH (spk6) 6,75 Ом */
	9538,   /* BRL (spk8) 6,82 Ом */
	9715,   /* BLL (spk7) 6,95 Ом */
	9291,   /* TRH (spk1) 6,64 Ом */
	8899,   /* TLH (spk2) 6,36 Ом */
	9473,   /* TLL (spk4) 6,77 Ом */
	9346,   /* TRL (spk3) 6,68 Ом */
};
/* допустимый диапазон для значения из реестра (иначе — таблица выше) */
#define ELW_CAL_R_MIN   7000u     /* ≈ 5,0 Ом */
#define ELW_CAL_R_MAX   11000u    /* ≈ 7,9 Ом */

/* ------------------------------------------------------------------------ */
/* Ожидаемые блоки тюнинга [FW, out/fwdump-summary.txt]                     */
/* ------------------------------------------------------------------------ */
#define ELW_TUNE_YMP_REG     0x02C0015Cu   /* YM packed, CSPL 0xCD, offset 0x134       */
#define ELW_TUNE_YMP_LEN_H   3612u
#define ELW_TUNE_YMP_LEN_L   3636u
#define ELW_TUNE_YMU_REG_H   0x034014A0u   /* YM unpacked24, 8 байт: 0x080000, 0x7FFFFF */
#define ELW_TUNE_YMU_REG_L   0x034014C0u
#define ELW_TUNE_YMU_VAL0    0x00080000u   /* проверка H2 из DSP_PLAN.md               */

/* коды ошибок проверки тюнинга (ElwTuningCheck) */
#define ELW_TUNE_OK        0u
#define ELW_TUNE_NOMETA    1u   /* нет JSON / нет client_tuning_name           */
#define ELW_TUNE_PREFIX    2u   /* префикс в имени тюнинга ≠ префикс усилителя */
#define ELW_TUNE_KIND      3u   /* 1507 (твитер) / 2016 (вуфер) ≠ elish_amps[].tweeter */
#define ELW_TUNE_BLOCKS    4u   /* не те блоки / адреса / длины                */
#define ELW_TUNE_VERSION   5u   /* версия bin ≠ версия wmfw                    */

static int ElwMemEq(const char *a, const char *b, CS_U32 n)
{
	CS_U32 i;
	for (i = 0; i < n; i++)
		if (a[i] != b[i]) return 0;
	return 1;
}

/* значение строкового поля "key": "value" из JSON-метаданных bin; 0 = не найдено */
static CS_U32 ElwJsonField(const char *js, CS_U32 n, const char *key, CS_U32 klen,
                           const char **val)
{
	CS_U32 p, q;
	if (!js) return 0;
	for (p = 0; p + klen + 2 <= n; p++) {
		if (js[p] != '"' || !ElwMemEq(js + p + 1, key, klen) || js[p + 1 + klen] != '"')
			continue;
		p += klen + 2;
		while (p < n && (js[p] == ':' || js[p] == ' ' || js[p] == '"')) p++;
		q = p;
		while (q < n && js[q] != '"' && js[q] != ',' && js[q] != '\n') q++;
		*val = js + p;
		return q - p;
	}
	return 0;
}

/*
 * Проверка, что тюнинг принадлежит этому усилителю (DSP_PLAN.md §1, §4.1): иначе L-тюнинг на
 * твитере отдаст ему басы. Имя "1507-D-BRH-PA5": символы 0..3 = тип короба (1507 = H, 2016 = L),
 * 7..9 = префикс. Плюс блоки: YM packed по 0x02C0015C длиной 3612 (H) / 3636 (L) и 8 байт YM
 * unpacked по 0x034014A0 (H) / 0x034014C0 (L).
 */
static CS_U32 ElwTuningCheck(const CS_WMFW *fw, const CS_BIN *bin, const char *prefix, int tweeter)
{
	const char *nm = 0;
	CS_U32 n = ElwJsonField(bin->meta, bin->meta_len, "client_tuning_name", 18, &nm);
	CS_U32 i, okP = 0, okU = 0;
	if (n < 10) return ELW_TUNE_NOMETA;
	if (!ElwMemEq(nm + 7, prefix, 3)) return ELW_TUNE_PREFIX;
	if (!ElwMemEq(nm, tweeter ? "1507" : "2016", 4)) return ELW_TUNE_KIND;
	if ((bin->ver & 0xFFFFFFu) != fw->fw_id_ver) return ELW_TUNE_VERSION;
	if (bin->n_blocks != 2) return ELW_TUNE_BLOCKS;
	for (i = 0; i < bin->n_blocks; i++) {
		const CS_FW_BLOCK *b = &bin->blocks[i];
		if (b->alg_id != CS35L41_ALG_ID_CSPL) return ELW_TUNE_BLOCKS;
		if (b->src_type == WMFW_HALO_YM_PACKED && b->reg == ELW_TUNE_YMP_REG &&
		    b->len == (tweeter ? ELW_TUNE_YMP_LEN_H : ELW_TUNE_YMP_LEN_L))
			okP = 1;
		else if (b->src_type == WMFW_ADSP2_YM && b->len == 8 &&
		         b->reg == (tweeter ? ELW_TUNE_YMU_REG_H : ELW_TUNE_YMU_REG_L))
			okU = 1;
		else
			return ELW_TUNE_BLOCKS;
	}
	return (okP && okU) ? ELW_TUNE_OK : ELW_TUNE_BLOCKS;
}

/*
 * Прошивка та, под которую посчитаны адреса ELISH_CTL_* (cs35l41_dsp_seq.h)? Иначе адреса
 * CAL_R/mailbox-контролов неверны — DSP не запускать. 0 = да.
 */
static CS_U32 ElwFwCheck(const CS_WMFW *fw)
{
	static const struct { const char *name; CS_U32 alg; CS_U32 reg; } k[] = {
		{ "CSPL_COMMAND",     CS35L41_ALG_ID_CSPL,     ELISH_CTL_CSPL_COMMAND },
		{ "CSPL_STATE",       CS35L41_ALG_ID_CSPL,     ELISH_CTL_CSPL_STATE },
		{ "CSPL_ERRORNO",     CS35L41_ALG_ID_CSPL,     ELISH_CTL_CSPL_ERRORNO },
		{ "CSPL_TEMPERATURE", CS35L41_ALG_ID_CSPL,     ELISH_CTL_CSPL_TEMPERATURE },
		{ "CAL_R",            CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_R },
		{ "CAL_STATUS",       CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_STATUS },
		{ "CAL_CHECKSUM",     CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_CHECKSUM },
		{ "CAL_R_SELECTED",   CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_R_SELECTED },
		{ "BDLOG_MAX_TEMP",   CS35L41_ALG_ID_CSPL,     ELISH_CTL_BDLOG_MAX_TEMP },
		{ "CH_BAL",           CS35L41_ALG_ID_CSPL,     ELISH_CTL_CH_BAL },
		{ "ATTENUATION",      CS35L41_ALG_ID_CSPL,     ELISH_CTL_ATTENUATION },
		{ "HALO_HEARTBEAT",   CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_HALO_HEARTBEAT },
		/* этап 3б: адреса диагностики (новые — в конце, коды 0x200+i старых не сдвигаются) */
		{ "BDLOG_MAX_EXC",    CS35L41_ALG_ID_CSPL,     ELISH_CTL_BDLOG_MAX_EXC },
		{ "BDLOG_VMON_LOW_FLAG", CS35L41_ALG_ID_CSPL,  ELISH_CTL_BDLOG_VMON_LOW_FLAG },
		{ "SPK_OUTPUT_POWER", CS35L41_ALG_ID_CSPL,     ELISH_CTL_SPK_OUTPUT_POWER },
		{ "CSPL_ENABLE",      CS35L41_ALG_ID_CSPL,     ELISH_CTL_CSPL_ENABLE },
		{ "UPDT_PRMS",        CS35L41_ALG_ID_CSPL,     ELISH_CTL_UPDT_PRMS },
		{ "CAL_AMBIENT",      CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_AMBIENT },
		{ "CAL_SET_STATUS",   CS35L41_ALG_ID_CSPL,     ELISH_CTL_CAL_SET_STATUS },
		{ "DIAG_F0_STATUS",   CS35L41_ALG_ID_CSPL,     ELISH_CTL_DIAG_F0_STATUS },
		{ "RTLOG_STATE",      CS35L41_ALG_ID_CSPL,     ELISH_CTL_RTLOG_STATE },
		{ "REDUCE_POWER",     CS35L41_ALG_ID_CSPL,     ELISH_CTL_REDUCE_POWER },
		{ "ALGO_FRAME_DELAY", CS35L41_ALG_ID_CSPL,     ELISH_CTL_ALGO_FRAME_DELAY },
		{ "HALO_STATE",       CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_HALO_STATE },
		{ "AUDIO_BLK_SIZE",   CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_AUDIO_BLK_SIZE },
		{ "GLOBAL_SAMPLE_RATE_HW", CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_GLOBAL_FS_HW },
		{ "FIRMWARE_STATE",   CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_FIRMWARE_STATE },
		{ "MAX_LRCLK_DELAY",  CS35L41_FW_ID_HALO_CSPL, ELISH_CTL_MAX_LRCLK_DELAY },
		{ "EVNTLG_ENABLED",   CS35L41_ALG_ID_EVLOG,    ELISH_CTL_EVLOG_ENABLED },
		{ "W_PTR",            CS35L41_ALG_ID_EVLOG,    ELISH_CTL_EVLOG_W_PTR },
	};
	CS_U32 i;
	if (fw->fw_id != CS35L41_FW_ID_HALO_CSPL || fw->fw_id_ver != 0x002100u) return 0x100;
	for (i = 0; i < sizeof(k) / sizeof(k[0]); i++)
		if (cs_wmfw_ctl_reg(fw, k[i].name, k[i].alg) != k[i].reg) return 0x200 + i;
	return 0;
}

/* ------------------------------------------------------------------------ */
/* План записи: блоки → чанки ≤ chunk байт. chunk кратен 60 = НОК(12, 20):     */
/* годится и для XM/YM packed (×12), и для PM packed (×20), и для unpacked (×4).*/
/* Адрес следующего чанка = адрес + длина (у HALO 1 байт = 1 единица адреса).   */
/* ------------------------------------------------------------------------ */
#define ELW_CHUNK_MAX  4080u
#define ELW_CHUNK_DEF  1020u

typedef int (*ELW_WR_FN)(void *ctx, CS_U32 reg, const CS_U8 *data, CS_U32 len);

static CS_U32 ElwChunkNorm(CS_U32 chunk)
{
	if (chunk < 60u) chunk = 60u;
	if (chunk > ELW_CHUNK_MAX) chunk = ELW_CHUNK_MAX;
	return chunk - chunk % 60u;
}

/* 0 = всё записано; иначе 1 + номер блока, на котором fn вернул ошибку */
static CS_U32 ElwWriteBlocks(const CS_FW_BLOCK *b, CS_U32 n, CS_U32 chunk, ELW_WR_FN fn, void *ctx)
{
	CS_U32 i, off;
	chunk = ElwChunkNorm(chunk);
	for (i = 0; i < n; i++) {
		if (b[i].len % b[i].burst_multiple) return 1 + i;    /* парсер такого не пропускает */
		for (off = 0; off < b[i].len; off += chunk) {
			CS_U32 k = b[i].len - off < chunk ? b[i].len - off : chunk;
			if (!fn(ctx, b[i].reg + off, b[i].data + off, k)) return 1 + i;
		}
	}
	return 0;
}

/* ------------------------------------------------------------------------ */
/* Сверка XM/YM: чтение unpacked24-видов памяти пачками и сравнение каждого   */
/* слова, которое образ (wmfw + bin) определяет, с cs_fw_peek_word().         */
/* Слова-дыры между блоками (после reset там мусор) пропускаются.             */
/* ------------------------------------------------------------------------ */
#define ELW_XM_VERIFY_WORDS  1452u     /* размер XM из заголовка wmfw */
#define ELW_YM_VERIFY_WORDS  2044u

typedef struct _ELW_VERIFY {
	CS_U32 checked, bad, first_bad_reg, first_bad_val, first_bad_exp;
} ELW_VERIFY;

/* сверить n слов, прочитанных из unpacked24 (BE32 подряд), начиная со слова w0 */
static void ElwVerifyWords(const CS_WMFW *fw, const CS_BIN *bin, int ym, CS_U32 w0,
                           const CS_U8 *rd, CS_U32 n, ELW_VERIFY *v)
{
	CS_U32 k, exp, got;
	for (k = 0; k < n; k++) {
		if (!cs_fw_peek_word(fw, bin, ym, w0 + k, &exp)) continue;
		got = ((CS_U32)rd[4 * k] << 24 | (CS_U32)rd[4 * k + 1] << 16 |
		       (CS_U32)rd[4 * k + 2] << 8 | rd[4 * k + 3]) & 0x00FFFFFFu;
		v->checked++;
		if (got != (exp & 0x00FFFFFFu)) {
			if (!v->bad) {
				v->first_bad_reg = (ym ? CS35L41_DSP1_YMEM_UNPACK24_0 : CS35L41_DSP1_XMEM_UNPACK24_0) + 4 * (w0 + k);
				v->first_bad_val = got;
				v->first_bad_exp = exp;
			}
			v->bad++;
		}
	}
}

/* ------------------------------------------------------------------------ */
/* Уровни (DSP_PLAN §6, LEVELS.md). Android: AMP_GAIN 18 (18,5 дБ), цифра 0 дБ, */
/* буст Class-H без потолка (VCTRL1 = 0, VCTRL2 = 1).                          */
/* ------------------------------------------------------------------------ */
#define ELW_DSP_GAIN_MAX      CS35L41_AMP_GAIN_ANDROID   /* 18 — выше не пускаем никогда   */
#define ELW_DSP_GAIN_DEF      0u                         /* как этап 1                     */
#define ELW_DSP_ATT_DEF       6u                         /* потолок цифры −6 дБ, как сейчас */
#define ELW_DSP_ATT_MAX       20u                        /* потолок не ниже −20 дБ          */
#define ELW_DSP_BST_DEF_MV    6000u                      /* как этап 1 (0x46)              */
#define ELW_DSP_BST_ANDROID   11000u                     /* ≥ этого = как Android, без LIM  */

/* Режим слотов ASP RX в DSP-режиме (DspRxMode) */
#define ELW_RX_OWN_OWN   0u   /* RX1 = RX2 = свой канал (по stage1_rx1): канал верный при любом Mix */
#define ELW_RX_ANDROID   1u   /* RX1 = слот 0 (L), RX2 = слот 1 (R) у всех 8 — как Android */
#define ELW_RX_STAGE1    2u   /* как этап 1: RX1 = свой, RX2 = чужой */

static CS_U32 ElwRxSlots(CS_U32 mode, CS_U32 own, CS_U32 other)
{
	switch (mode) {
	case ELW_RX_ANDROID: return CS35L41_RX_SLOTS(0, 1);
	case ELW_RX_STAGE1:  return CS35L41_RX_SLOTS(own, other);
	default:             return CS35L41_RX_SLOTS(own, own);
	}
}
