/*
 * cs35l41_fw.h -- разбор прошивки Cirrus HALO (.wmfw) и тюнинга (.bin, WMDR)
 *                 для CS35L41 на Xiaomi Pad 5 Pro (elish).
 *
 * Чистый C без WDK и без libc-аллокаций: вход — байты файла, выход — список
 * блоков {адрес регистра, указатель на данные, длина} для burst-записи по I2C.
 * Данные в блоках — сырые байты файла: это уже 32-битные big-endian слова в
 * том порядке, в каком их ждёт шина (адрес BE32 + данные BE32, автоинкремент).
 * Указатели ссылаются внутрь буфера файла — буфер должен жить, пока блоки
 * пишутся.
 *
 * Источник логики: [K81] ref/xiaomi-k81/wm_adsp.c — wm_adsp_load(),
 * wm_halo_setup_algs(), wm_adsp_load_coeff(), wm_adsp_parse_coeff(),
 * wm_halo_region_to_reg(); структуры — ref/xiaomi-k81/wmfw.h.
 *
 * Отличие от Android: список алгоритмов (база XM/YM каждого алгоритма)
 * Android читает из XM уже после загрузки wmfw. Здесь он восстанавливается
 * из самого wmfw (распаковка packed-XM в памяти) — это даёт адреса .bin до
 * записи на железо. На железе обязательно сверить с чтением XM
 * (см. DSP_PLAN.md, проверка H2).
 */
#ifndef CS35L41_FW_H
#define CS35L41_FW_H

#include "cs35l41_regs.h"   /* CS_U32/CS_U16/CS_U8, адреса памяти DSP, WMFW_* */

/* ------------------------------------------------------------------------ */
/* Лимиты (статические массивы, без аллокаций)                              */
/* ------------------------------------------------------------------------ */
#define CS_FW_MAX_BLOCKS   32     /* spk-prot.wmfw: 7 блоков с данными        */
#define CS_FW_MAX_ALGS     8      /* spk-prot.wmfw: 2 алгоритма + сама fw     */
#define CS_FW_MAX_CTLS     192    /* spk-prot.wmfw: см. сводку fwdump         */

/* Пределы памяти HALO на CS35L41, в 24-битных словах DSP [K81 cs35l41.h]:
 *   XM: XMEM_UNPACK24_0..4093  -> 4094 слова (packed: 0x02000000..0x02002FF0);
 *   YM: YMEM_UNPACK24_0..2045  -> 2046 слов  (packed: 0x02C00000..0x02C017F0);
 *   PM: PMEM_0..0x03804FE8     -> 20460 байт / 5 = 4092 слова. */
#define CS35L41_XM_WORDS   4094u
#define CS35L41_YM_WORDS   2046u
#define CS35L41_PM_WORDS   4092u

/* Тип блока в .bin: для текстовых/служебных — старший байт (WMFW_* << 8) */
#define CS_BIN_TYPE_NAME   (WMFW_NAME_TEXT << 8)    /* 0xFE00 */
#define CS_BIN_TYPE_INFO   (WMFW_INFO_TEXT << 8)    /* 0xFF00 */
#define CS_BIN_TYPE_META   (WMFW_METADATA << 8)     /* 0xFC00 */
#define CS_BIN_TYPE_ABS    (WMFW_ABSOLUTE << 8)     /* 0xF000 */

/* Коды ошибок (отрицательные), 0 = успех */
enum cs_fw_err {
	CS_FW_OK = 0,
	CS_FW_E_SHORT     = -1,   /* файл/регион короче заголовка           */
	CS_FW_E_MAGIC     = -2,   /* не WMFW / не WMDR                      */
	CS_FW_E_VERSION   = -3,   /* не HALO v3 / не WMDR rev 1             */
	CS_FW_E_CORE      = -4,   /* core != 4 (HALO)                       */
	CS_FW_E_HDRLEN    = -5,   /* header.len != 40                       */
	CS_FW_E_REGLEN    = -6,   /* регион вылезает за конец файла         */
	CS_FW_E_ALIGN     = -7,   /* packed-регион не выровнен по группе    */
	CS_FW_E_RANGE     = -8,   /* адрес за пределами памяти DSP          */
	CS_FW_E_TYPE      = -9,   /* неизвестный тип региона с данными      */
	CS_FW_E_TOOMANY   = -10,  /* превышен CS_FW_MAX_*                   */
	CS_FW_E_IDHDR     = -11,  /* нет/битый ID-заголовок в XM            */
	CS_FW_E_ALG       = -12,  /* .bin ссылается на неизвестный алгоритм */
	CS_FW_E_ALGRANGE  = -13,  /* блок .bin выходит за область алгоритма */
	CS_FW_E_COEFF     = -14,  /* битые описания контролов (0xF2)        */
};

/* Флаги блока */
#define CS_FW_BLK_PACKED     0x0001u  /* packed-память: длина кратна burst_multiple */
#define CS_FW_BLK_ABSOLUTE   0x0002u  /* абсолютный адрес регистра (тип 0xF0/0xF000) */

/* Один непрерывный кусок для burst-записи */
typedef struct _CS_FW_BLOCK {
	CS_U32 reg;            /* стартовый адрес регистра (кратен 4)              */
	const CS_U8 *data;     /* сырые байты = BE32-слова для шины                */
	CS_U32 len;            /* байт, кратно 4                                   */
	CS_U16 src_type;       /* тип региона wmfw (0x10/0x11/0x12/5/6/0xF0) или блока .bin */
	CS_U16 flags;          /* CS_FW_BLK_*                                      */
	CS_U32 burst_multiple; /* 4, 12 (XM/YM packed) или 20 (PM packed): длина чанка
	                        * при дроблении должна быть кратна этому числу     */
	CS_U32 alg_id;         /* для .bin: ID алгоритма, иначе 0                  */
	CS_U32 file_off;       /* смещение данных в файле (для отладки)            */
} CS_FW_BLOCK;

/* Алгоритм из ID-заголовка HALO (wmfw_halo_alg_hdr), базы — в словах DSP */
typedef struct _CS_FW_ALG {
	CS_U32 id;
	CS_U32 ver;
	CS_U32 xm_base, xm_size;
	CS_U32 ym_base, ym_size;
} CS_FW_ALG;

/* Описание контрола из региона ALGORITHM_DATA (0xF2), формат fw_ver >= 2 */
typedef struct _CS_FW_CTL {
	CS_U32 alg_id;
	CS_U16 mem_type;       /* 5 = XM (unpacked24), 6 = YM, 0x11/0x12 packed     */
	CS_U16 offset;         /* в словах DSP от базы алгоритма                   */
	CS_U16 ctl_type;       /* 0 нет, 4 BYTES, 0x1000 ACKED, 0x1001 HOSTEVENT…   */
	CS_U16 flags;          /* WMFW_CTL_FLAG_* (0x8000 SYS, 4 VOLATILE, 2 W, 1 R) */
	CS_U32 len;            /* байт                                              */
	const char *name;      /* НЕ нуль-терминирована, длина name_len             */
	CS_U32 name_len;
} CS_FW_CTL;

typedef struct _CS_WMFW {
	/* заголовок */
	CS_U16 rev;
	CS_U8  core;           /* 4 = HALO */
	CS_U8  fw_ver;         /* 3 */
	CS_U32 xm_words, ym_words, pm_words, zm_words; /* размеры из заголовка */
	CS_U32 timestamp_lo, timestamp_hi;
	CS_U32 checksum;
	const char *info;      /* регион 0xFF, не нуль-терминирован */
	CS_U32 info_len;

	/* блоки для записи */
	CS_FW_BLOCK blocks[CS_FW_MAX_BLOCKS];
	CS_U32 n_blocks;
	CS_U32 total_bytes;    /* сумма len по блокам */

	/* ID-заголовок прошивки (восстановлен из packed XM) */
	CS_U32 core_id, block_rev, vendor_id, fw_id, fw_id_ver;
	CS_U32 fw_xm_base, fw_xm_size, fw_ym_base, fw_ym_size;
	CS_U32 n_algs_hdr;     /* как в заголовке */
	/* algs[0] = сама прошивка (id = fw_id, базы из ID-заголовка), как делает
	 * wm_halo_setup_algs(); далее алгоритмы из списка */
	CS_FW_ALG algs[CS_FW_MAX_ALGS];
	CS_U32 n_algs;

	CS_FW_CTL ctls[CS_FW_MAX_CTLS];
	CS_U32 n_ctls;
} CS_WMFW;

typedef struct _CS_BIN {
	CS_U32 rev;            /* be32(hdr.rev) */
	CS_U32 ver;            /* le32(hdr.ver), формат vX.Y.Z */
	CS_U32 core;           /* be32(hdr.core) */
	const char *name;      /* блок 0xFE00 (путь у Cirrus), не нуль-терминирован */
	CS_U32 name_len;
	const char *meta;      /* блок 0xFC00 (JSON), не нуль-терминирован */
	CS_U32 meta_len;
	CS_FW_BLOCK blocks[CS_FW_MAX_BLOCKS];
	CS_U32 n_blocks;
	CS_U32 total_bytes;
	CS_U32 ver_mismatch;   /* число блоков, где (blk.ver >> 8) != alg.ver (предупреждение) */
} CS_BIN;

#ifdef __cplusplus
extern "C" {
#endif

/* Разобрать .wmfw. Возвращает CS_FW_OK или cs_fw_err. */
int cs_wmfw_parse(const CS_U8 *buf, CS_U32 size, CS_WMFW *out);

/* Разобрать .bin относительно уже разобранного wmfw (нужны базы алгоритмов). */
int cs_bin_parse(const CS_U8 *buf, CS_U32 size, const CS_WMFW *fw, CS_BIN *out);

/* Найти алгоритм по ID (NULL, если нет). */
const CS_FW_ALG *cs_wmfw_find_alg(const CS_WMFW *fw, CS_U32 alg_id);

/* Найти контрол по имени (точное совпадение) и, если alg_id != 0, по алгоритму. */
const CS_FW_CTL *cs_wmfw_find_ctl(const CS_WMFW *fw, const char *name, CS_U32 alg_id);

/* Адрес регистра первого слова контрола (как wm_coeff_base_reg()).
 * 0 — контрол/алгоритм не найден. Для XM/YM unpacked: 1 слово DSP = 1 регистр
 * (24 значащих бита в 32-битном BE-регистре). */
CS_U32 cs_wmfw_ctl_reg(const CS_WMFW *fw, const char *name, CS_U32 alg_id);

/* wm_halo_region_to_reg() с базой региона: type — тип памяти wmfw, word — слово DSP. */
CS_U32 cs_fw_mem_to_reg(CS_U32 type, CS_U32 word);

/* Значение 24-битного слова XM (ym = 0) или YM (ym = 1), которое окажется в памяти
 * DSP после записи wmfw и затем bin (bin может быть NULL). Для сверки чтения с
 * железом и для просмотра значений контролов по умолчанию. 1 — найдено. */
int cs_fw_peek_word(const CS_WMFW *fw, const CS_BIN *bin, int ym, CS_U32 word, CS_U32 *val);

/* Текст ошибки для лога. */
const char *cs_fw_strerror(int err);

#ifdef __cplusplus
}
#endif

/* ------------------------------------------------------------------------ */
/* Известные ID и имена контролов для spk-prot (✔ разобрано из 0xF2, см.     */
/* сводку tools/fwdump). Адрес считать через cs_wmfw_ctl_reg().              */
/* ------------------------------------------------------------------------ */
#define CS35L41_ALG_ID_CSPL          0x000000CDu  /* алгоритм защиты (CSPL)     */
#define CS35L41_FW_ID_HALO_CSPL      0x000400A4u  /* ID прошивки spk-prot/cali  */

#define CS35L41_CTL_CSPL_COMMAND     "CSPL_COMMAND"
#define CS35L41_CTL_CSPL_STATE       "CSPL_STATE"
#define CS35L41_CTL_CAL_R            "CAL_R"
#define CS35L41_CTL_CAL_AMBIENT      "CAL_AMBIENT"
#define CS35L41_CTL_CAL_STATUS       "CAL_STATUS"
#define CS35L41_CTL_CAL_CHECKSUM     "CAL_CHECKSUM"
#define CS35L41_CTL_CH_BAL           "CH_BAL"
#define CS35L41_CTL_UPDATE_PARAMS    "CSPL_UPDATE_PARAMS_CONFIG"
#define CS35L41_CTL_HALO_STATE       "HALO_STATE"
#define CS35L41_CTL_HALO_HEARTBEAT   "HALO_HEARTBEAT"

#endif /* CS35L41_FW_H */
