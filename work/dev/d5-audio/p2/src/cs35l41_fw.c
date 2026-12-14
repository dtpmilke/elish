/*
 * cs35l41_fw.c -- разбор .wmfw (HALO) и .bin (WMDR) для CS35L41, см. cs35l41_fw.h.
 *
 * Без libc (только свои memcmp/strlen), без аллокаций и без плавающей точки:
 * файл можно собрать и в KMDF-драйвере, и на хосте (tools/fwdump.c).
 * Все чтения из буфера — с проверкой границ.
 */
#include "cs35l41_fw.h"

/* packed-регионы: последний регистр XMEM_PACK_3068 (0x02002FF0) и
 * YMEM_PACK_1532 (0x02C017F0) [K81 cs35l41.h] -> 12276 и 6132 байт */
#define CS35L41_XM_PACKED_WORDS  (12276u / 3u)  /* 4092 */
#define CS35L41_YM_PACKED_WORDS  (6132u / 3u)   /* 2044 */

#define HALO_ID_HDR_WORDS   10u   /* wmfw_halo_id_hdr: 5 (v3 id) + 4 базы/размера + n_algs */
#define HALO_ALG_HDR_WORDS  6u    /* wmfw_halo_alg_hdr: id, ver, xm_base, xm_size, ym_base, ym_size */
#define HALO_ALG_LIST_END   0x00BEDEADu

/* ------------------------------------------------------------------------ */
/* мелочи                                                                   */
/* ------------------------------------------------------------------------ */
static CS_U32 rd_le16(const CS_U8 *p) { return (CS_U32)p[0] | ((CS_U32)p[1] << 8); }
static CS_U32 rd_le32(const CS_U8 *p)
{
	return (CS_U32)p[0] | ((CS_U32)p[1] << 8) | ((CS_U32)p[2] << 16) | ((CS_U32)p[3] << 24);
}
static CS_U32 rd_be32(const CS_U8 *p)
{
	return ((CS_U32)p[0] << 24) | ((CS_U32)p[1] << 16) | ((CS_U32)p[2] << 8) | (CS_U32)p[3];
}
static int mem_eq(const void *a, const void *b, CS_U32 n)
{
	const CS_U8 *x = (const CS_U8 *)a, *y = (const CS_U8 *)b;
	while (n--) if (*x++ != *y++) return 0;
	return 1;
}
static CS_U32 str_len(const char *s) { CS_U32 n = 0; while (s[n]) n++; return n; }

const char *cs_fw_strerror(int err)
{
	switch (err) {
	case CS_FW_OK:         return "ok";
	case CS_FW_E_SHORT:    return "file too short";
	case CS_FW_E_MAGIC:    return "bad magic";
	case CS_FW_E_VERSION:  return "unsupported format version";
	case CS_FW_E_CORE:     return "not a HALO core file";
	case CS_FW_E_HDRLEN:   return "unexpected header length";
	case CS_FW_E_REGLEN:   return "region exceeds file";
	case CS_FW_E_ALIGN:    return "packed region misaligned";
	case CS_FW_E_RANGE:    return "address outside DSP memory";
	case CS_FW_E_TYPE:     return "unknown region type with data";
	case CS_FW_E_TOOMANY:  return "too many blocks/algs/ctls";
	case CS_FW_E_IDHDR:    return "bad HALO ID header in XM";
	case CS_FW_E_ALG:      return "bin references unknown algorithm";
	case CS_FW_E_ALGRANGE: return "bin block outside algorithm region";
	case CS_FW_E_COEFF:    return "bad coefficient descriptors";
	default:               return "?";
	}
}

/* wm_halo_region_to_reg() [K81] с базами CS35L41 (cs35l41_dsp1_regions[]) */
CS_U32 cs_fw_mem_to_reg(CS_U32 type, CS_U32 word)
{
	return cs35l41_halo_region_to_reg(type, word);
}

static int is_mem_type(CS_U32 t)
{
	return t == WMFW_HALO_PM_PACKED || t == WMFW_HALO_XM_PACKED || t == WMFW_HALO_YM_PACKED ||
	       t == WMFW_ADSP2_XM || t == WMFW_ADSP2_YM;
}

/* байт на слово DSP в адресном пространстве шины */
static CS_U32 bytes_per_word(CS_U32 t)
{
	switch (t) {
	case WMFW_HALO_PM_PACKED: return 5;
	case WMFW_HALO_XM_PACKED:
	case WMFW_HALO_YM_PACKED: return 3;
	default:                  return 4;   /* unpacked24 */
	}
}

/* burst_multiple как в wm_adsp_load()/wm_adsp_load_coeff() [K81] */
static CS_U32 burst_multiple(CS_U32 t)
{
	switch (t) {
	case WMFW_HALO_PM_PACKED: return 20;
	case WMFW_HALO_XM_PACKED:
	case WMFW_HALO_YM_PACKED: return 12;
	default:                  return 4;
	}
}

static CS_U32 mem_limit_words(CS_U32 t)
{
	switch (t) {
	case WMFW_HALO_PM_PACKED: return CS35L41_PM_WORDS;
	case WMFW_HALO_XM_PACKED: return CS35L41_XM_PACKED_WORDS;
	case WMFW_HALO_YM_PACKED: return CS35L41_YM_PACKED_WORDS;
	case WMFW_ADSP2_XM:       return CS35L41_XM_WORDS;
	case WMFW_ADSP2_YM:       return CS35L41_YM_WORDS;
	default:                  return 0;
	}
}

static CS_U32 mem_base_reg(CS_U32 t) { return cs35l41_halo_region_to_reg(t, 0); }

/*
 * Проверка куска памяти DSP: стартовый регистр reg, длина len байт.
 * Возвращает 0 и первое слово/число слов DSP, либо код ошибки.
 *
 * Packed: 4 слова по 24 бита = 3 регистра (12 байт), PM: 4 слова по 40 бит =
 * 5 регистров (20 байт). Регион обязан начинаться на границе такой группы и
 * занимать целое число групп, иначе (base + off*3) & ~3 из wm_halo_region_to_reg
 * сдвинет данные.
 */
static int check_mem_span(CS_U32 type, CS_U32 reg, CS_U32 len, CS_U32 *first_word, CS_U32 *n_words)
{
	CS_U32 base = mem_base_reg(type), rel, bpw = bytes_per_word(type), bm = burst_multiple(type);

	if (reg < base || (reg & 3u) || (len & 3u))
		return CS_FW_E_ALIGN;
	rel = reg - base;
	if ((rel % bm) || (len % bm))
		return CS_FW_E_ALIGN;
	*first_word = rel / bpw;
	*n_words = len / bpw;
	if (*first_word + *n_words > mem_limit_words(type))
		return CS_FW_E_RANGE;
	return CS_FW_OK;
}

/* ------------------------------------------------------------------------ */
/* Чтение 24-битного слова XM из образа wmfw (то, что окажется в XM после   */
/* загрузки).                                                               */
/*                                                                          */
/* Packed-формат (✔ проверено на spk-prot.wmfw: block_rev = 3, vendor = 2,  */
/* fw_id = 0x400A4, терминатор 0xBEDEAD встают на свои места): группа из     */
/* трёх BE32-регистров r0, r1, r2 несёт 4 слова:                            */
/*   w0 = r0[23:0]                                                          */
/*   w1 = r0[31:24] | r1[15:0] << 8                                         */
/*   w2 = r1[31:16] | r2[7:0]  << 16                                        */
/*   w3 = r2[31:8]                                                          */
/* То есть память — поток little-endian 24-битных слов, а каждый регистр    */
/* шины — 4 байта этого потока в обратном (BE) порядке.                      */
/* ------------------------------------------------------------------------ */
static int blocks_word(const CS_FW_BLOCK *blk, CS_U32 nblk, int ym, CS_U32 word, CS_U32 *val)
{
	CS_U32 i, tp = ym ? WMFW_HALO_YM_PACKED : WMFW_HALO_XM_PACKED, tu = ym ? WMFW_ADSP2_YM : WMFW_ADSP2_XM;
	int found = 0;

	/* последний записанный блок побеждает — как на железе */
	for (i = 0; i < nblk; i++) {
		const CS_FW_BLOCK *b = &blk[i];
		CS_U32 first, n;

		if (b->src_type != tp && b->src_type != tu)
			continue;
		if (check_mem_span(b->src_type, b->reg, b->len, &first, &n))
			continue;
		if (word < first || word >= first + n)
			continue;

		if (b->src_type == tu) {
			*val = rd_be32(b->data + (word - first) * 4u) & 0x00FFFFFFu;
		} else {
			CS_U32 k = word - first, g = k / 4u, j = k % 4u;
			const CS_U8 *p = b->data + g * 12u;
			CS_U32 r0 = rd_be32(p), r1 = rd_be32(p + 4), r2 = rd_be32(p + 8);
			switch (j) {
			case 0:  *val = r0 & 0x00FFFFFFu; break;
			case 1:  *val = (r0 >> 24) | ((r1 & 0xFFFFu) << 8); break;
			case 2:  *val = (r1 >> 16) | ((r2 & 0xFFu) << 16); break;
			default: *val = r2 >> 8; break;
			}
		}
		found = 1;
	}
	return found;
}

static int xm_word(const CS_WMFW *fw, CS_U32 word, CS_U32 *val)
{
	return blocks_word(fw->blocks, fw->n_blocks, 0, word, val);
}

int cs_fw_peek_word(const CS_WMFW *fw, const CS_BIN *bin, int ym, CS_U32 word, CS_U32 *val)
{
	int f = blocks_word(fw->blocks, fw->n_blocks, ym, word, val);
	if (bin && blocks_word(bin->blocks, bin->n_blocks, ym, word, val))
		f = 1;
	return f;
}

/* ------------------------------------------------------------------------ */
/* ALGORITHM_DATA (0xF2), формат fw_ver >= 2 [K81 wm_coeff_parse_alg/coeff]  */
/* ------------------------------------------------------------------------ */
typedef struct { const CS_U8 *p, *end; int bad; } rdr_t;

static CS_U32 r_int(rdr_t *r, CS_U32 bytes)
{
	CS_U32 v = 0;
	if (r->bad || (CS_U32)(r->end - r->p) < bytes) { r->bad = 1; return 0; }
	v = (bytes == 2) ? rd_le16(r->p) : rd_le32(r->p);
	r->p += bytes;
	return v;
}

/* строка: длина 1 или 2 байта, затем текст, всё выровнено до 4 (wm_coeff_parse_string) */
static CS_U32 r_str(rdr_t *r, CS_U32 lbytes, const char **s)
{
	CS_U32 len, adv;
	if (r->bad || (CS_U32)(r->end - r->p) < lbytes) { r->bad = 1; return 0; }
	len = (lbytes == 1) ? r->p[0] : rd_le16(r->p);
	adv = (len + lbytes + 3u) & ~3u;
	if ((CS_U32)(r->end - r->p) < len + lbytes) { r->bad = 1; return 0; }
	if (s) *s = (const char *)(r->p + lbytes);
	/* выравнивающие байты могут отсутствовать только в самом конце региона */
	r->p = ((CS_U32)(r->end - r->p) < adv) ? r->end : r->p + adv;
	return len;
}

static int parse_alg_data(CS_WMFW *fw, const CS_U8 *data, CS_U32 len)
{
	rdr_t r = { data, data + len, 0 };
	CS_U32 alg_id, ncoeff, i;

	alg_id = r_int(&r, 4);
	r_str(&r, 1, 0);           /* имя алгоритма */
	r_str(&r, 2, 0);           /* описание      */
	ncoeff = r_int(&r, 4);
	if (r.bad)
		return CS_FW_E_COEFF;

	for (i = 0; i < ncoeff; i++) {
		const CS_U8 *start = r.p;
		rdr_t t;
		CS_U32 size;
		CS_FW_CTL *c;

		if ((CS_U32)(r.end - r.p) < 8u)
			return CS_FW_E_COEFF;
		size = rd_le32(r.p + 4);
		if ((CS_U32)(r.end - r.p) - 8u < size)
			return CS_FW_E_COEFF;
		if (fw->n_ctls >= CS_FW_MAX_CTLS)
			return CS_FW_E_TOOMANY;

		c = &fw->ctls[fw->n_ctls];
		t.p = start; t.end = start + 8u + size; t.bad = 0;
		c->alg_id   = alg_id;
		c->offset   = (CS_U16)r_int(&t, 2);
		c->mem_type = (CS_U16)r_int(&t, 2);
		(void)r_int(&t, 4);                     /* size */
		c->name_len = r_str(&t, 1, &c->name);   /* короткое имя */
		r_str(&t, 1, 0);                        /* полное имя   */
		r_str(&t, 2, 0);                        /* описание     */
		c->ctl_type = (CS_U16)r_int(&t, 2);
		c->flags    = (CS_U16)r_int(&t, 2);
		c->len      = r_int(&t, 4);
		if (t.bad)
			return CS_FW_E_COEFF;
		fw->n_ctls++;
		r.p = start + 8u + size;
	}
	return CS_FW_OK;
}

/* ------------------------------------------------------------------------ */
/* WMFW                                                                     */
/* ------------------------------------------------------------------------ */
static void zero(void *p, CS_U32 n) { CS_U8 *q = (CS_U8 *)p; while (n--) *q++ = 0; }

static int add_block(CS_FW_BLOCK *arr, CS_U32 *n, CS_U32 *total, CS_U32 reg, const CS_U8 *data,
                     CS_U32 len, CS_U32 type, CS_U32 flags, CS_U32 alg, CS_U32 file_off)
{
	CS_FW_BLOCK *b;
	if (*n >= CS_FW_MAX_BLOCKS)
		return CS_FW_E_TOOMANY;
	b = &arr[(*n)++];
	b->reg = reg; b->data = data; b->len = len;
	b->src_type = (CS_U16)type; b->flags = (CS_U16)flags;
	b->burst_multiple = (flags & CS_FW_BLK_ABSOLUTE) ? 4u : burst_multiple(type);
	b->alg_id = alg; b->file_off = file_off;
	*total += len;
	return CS_FW_OK;
}

static int setup_algs(CS_WMFW *fw)
{
	CS_U32 w[HALO_ID_HDR_WORDS], i, n, end;

	for (i = 0; i < HALO_ID_HDR_WORDS; i++)
		if (!xm_word(fw, i, &w[i]))
			return CS_FW_E_IDHDR;

	fw->core_id = w[0]; fw->block_rev = w[1]; fw->vendor_id = w[2];
	fw->fw_id = w[3]; fw->fw_id_ver = w[4];
	fw->fw_xm_base = w[5]; fw->fw_xm_size = w[6];
	fw->fw_ym_base = w[7]; fw->fw_ym_size = w[8];
	fw->n_algs_hdr = n = w[9];

	if ((fw->block_rev >> 16) != 3u)        /* wm_halo_setup_algs: block_rev 3 */
		return CS_FW_E_IDHDR;
	if (n == 0 || n > 1024u)
		return CS_FW_E_IDHDR;
	if (n + 1u > CS_FW_MAX_ALGS)
		return CS_FW_E_TOOMANY;
	if (!xm_word(fw, HALO_ID_HDR_WORDS + n * HALO_ALG_HDR_WORDS, &end) || end != HALO_ALG_LIST_END)
		return CS_FW_E_IDHDR;

	/* algs[0] — регион самой прошивки (wm_halo_create_regions(fw.id, ...)) */
	fw->algs[0].id = fw->fw_id; fw->algs[0].ver = fw->fw_id_ver;
	fw->algs[0].xm_base = fw->fw_xm_base; fw->algs[0].xm_size = fw->fw_xm_size;
	fw->algs[0].ym_base = fw->fw_ym_base; fw->algs[0].ym_size = fw->fw_ym_size;
	fw->n_algs = 1;

	for (i = 0; i < n; i++) {
		CS_U32 a[HALO_ALG_HDR_WORDS], k;
		CS_FW_ALG *alg;
		for (k = 0; k < HALO_ALG_HDR_WORDS; k++)
			if (!xm_word(fw, HALO_ID_HDR_WORDS + i * HALO_ALG_HDR_WORDS + k, &a[k]))
				return CS_FW_E_IDHDR;
		alg = &fw->algs[fw->n_algs++];
		alg->id = a[0]; alg->ver = a[1];
		alg->xm_base = a[2]; alg->xm_size = a[3];
		alg->ym_base = a[4]; alg->ym_size = a[5];
		if (alg->xm_base + alg->xm_size > CS35L41_XM_WORDS ||
		    alg->ym_base + alg->ym_size > CS35L41_YM_WORDS)
			return CS_FW_E_IDHDR;
	}
	return CS_FW_OK;
}

int cs_wmfw_parse(const CS_U8 *buf, CS_U32 size, CS_WMFW *fw)
{
	CS_U32 pos;
	int ret;

	zero(fw, sizeof(*fw));

	/* header(12) + adsp2/halo sizes(16) + footer(12) = 40 [K81 wm_adsp_load] */
	if (!buf || size <= 40u)
		return CS_FW_E_SHORT;
	if (!mem_eq(buf, "WMFW", 4))
		return CS_FW_E_MAGIC;
	fw->rev = (CS_U16)rd_le16(buf + 8);
	fw->core = buf[10];
	fw->fw_ver = buf[11];
	if (fw->fw_ver != 3u)                    /* wm_halo_validate_version */
		return CS_FW_E_VERSION;
	if (fw->core != WMFW_HALO)
		return CS_FW_E_CORE;
	if (rd_le32(buf + 4) != 40u)
		return CS_FW_E_HDRLEN;
	fw->xm_words = rd_le32(buf + 12); fw->ym_words = rd_le32(buf + 16);
	fw->pm_words = rd_le32(buf + 20); fw->zm_words = rd_le32(buf + 24);
	fw->timestamp_lo = rd_le32(buf + 28); fw->timestamp_hi = rd_le32(buf + 32);
	fw->checksum = rd_le32(buf + 36);

	pos = 40;
	while (pos < size && size - pos > 8u) {
		const CS_U8 *rg = buf + pos;
		CS_U32 off  = rd_le32(rg) & 0x00FFFFFFu;   /* le32 offset, 24 бита     */
		CS_U32 type = rg[3];                       /* be32(type) & 0xff        */
		CS_U32 len  = rd_le32(rg + 4);
		const CS_U8 *data = rg + 8;

		if (len > size - pos - 8u)
			return CS_FW_E_REGLEN;

		switch (type) {
		case WMFW_INFO_TEXT:
			fw->info = (const char *)data; fw->info_len = len;
			break;
		case WMFW_NAME_TEXT:
		case WMFW_METADATA:
			break;
		case WMFW_ALGORITHM_DATA:
			ret = parse_alg_data(fw, data, len);
			if (ret)
				return ret;
			break;
		case WMFW_ABSOLUTE:
			if ((off & 3u) || (len & 3u))
				return CS_FW_E_ALIGN;
			if (len) {
				ret = add_block(fw->blocks, &fw->n_blocks, &fw->total_bytes, off, data, len,
				                type, CS_FW_BLK_ABSOLUTE, 0, pos + 8u);
				if (ret)
					return ret;
			}
			break;
		default:
			if (is_mem_type(type)) {
				CS_U32 reg = cs_fw_mem_to_reg(type, off), w0, nw;
				/* packed: смещение слова обязано быть кратно 4 (иначе &~3 потеряет байты) */
				if (type != WMFW_ADSP2_XM && type != WMFW_ADSP2_YM && (off & 3u))
					return CS_FW_E_ALIGN;
				ret = check_mem_span(type, reg, len, &w0, &nw);
				if (ret)
					return ret;
				ret = add_block(fw->blocks, &fw->n_blocks, &fw->total_bytes, reg, data, len, type,
				                (type >= WMFW_HALO_PM_PACKED) ? CS_FW_BLK_PACKED : 0, 0, pos + 8u);
				if (ret)
					return ret;
			} else if (len) {
				/* wm_adsp_load() лишь предупреждает и пропускает; мы — строже */
				return CS_FW_E_TYPE;
			}
			break;
		}
		pos += len + 8u;
	}

	return setup_algs(fw);
}

const CS_FW_ALG *cs_wmfw_find_alg(const CS_WMFW *fw, CS_U32 alg_id)
{
	CS_U32 i;
	for (i = 0; i < fw->n_algs; i++)
		if (fw->algs[i].id == alg_id)
			return &fw->algs[i];
	return 0;
}

const CS_FW_CTL *cs_wmfw_find_ctl(const CS_WMFW *fw, const char *name, CS_U32 alg_id)
{
	CS_U32 i, n = str_len(name);
	for (i = 0; i < fw->n_ctls; i++) {
		const CS_FW_CTL *c = &fw->ctls[i];
		if (c->name_len == n && mem_eq(c->name, name, n) && (!alg_id || c->alg_id == alg_id))
			return c;
	}
	return 0;
}

CS_U32 cs_wmfw_ctl_reg(const CS_WMFW *fw, const char *name, CS_U32 alg_id)
{
	const CS_FW_CTL *c = cs_wmfw_find_ctl(fw, name, alg_id);
	const CS_FW_ALG *a;
	CS_U32 base;

	if (!c)
		return 0;
	a = cs_wmfw_find_alg(fw, c->alg_id);
	if (!a)
		return 0;
	switch (c->mem_type) {
	case WMFW_ADSP2_XM: case WMFW_HALO_XM_PACKED: base = a->xm_base; break;
	case WMFW_ADSP2_YM: case WMFW_HALO_YM_PACKED: base = a->ym_base; break;
	default: return 0;
	}
	return cs_fw_mem_to_reg(c->mem_type, base + c->offset);   /* wm_coeff_base_reg() */
}

/* ------------------------------------------------------------------------ */
/* BIN (WMDR)                                                               */
/* ------------------------------------------------------------------------ */
int cs_bin_parse(const CS_U8 *buf, CS_U32 size, const CS_WMFW *fw, CS_BIN *bin)
{
	CS_U32 pos;
	int ret;

	zero(bin, sizeof(*bin));

	if (!buf || size <= 16u)                 /* wmfw_coeff_hdr = 16 байт */
		return CS_FW_E_SHORT;
	if (!mem_eq(buf, "WMDR", 4))
		return CS_FW_E_MAGIC;
	bin->rev  = rd_be32(buf + 8);
	bin->ver  = rd_le32(buf + 8);
	bin->core = rd_be32(buf + 12);
	if ((bin->rev & 0xFFu) != 1u)
		return CS_FW_E_VERSION;

	pos = rd_le32(buf + 4);
	if (pos < 16u || pos > size)
		return CS_FW_E_SHORT;

	/* wmfw_coeff_item = 20 байт; шаг (len + 20 + 3) & ~3 [K81 wm_adsp_load_coeff] */
	while (pos < size && size - pos > 20u) {
		const CS_U8 *b = buf + pos;
		CS_U32 offset = rd_le16(b), type = rd_le16(b + 2);
		CS_U32 id = rd_le32(b + 4), ver = rd_le32(b + 8);
		CS_U32 len = rd_le32(b + 16);
		const CS_U8 *data = b + 20;

		if (len > size - pos - 20u)
			return CS_FW_E_REGLEN;

		switch (type) {
		case CS_BIN_TYPE_NAME:
			bin->name = (const char *)data; bin->name_len = len;
			break;
		case CS_BIN_TYPE_INFO:
			break;
		case CS_BIN_TYPE_META:
			bin->meta = (const char *)data; bin->meta_len = len;
			break;
		case CS_BIN_TYPE_ABS:
			/* id == fw_id && offset == 0 — «global coefficients» в ZM; у HALO ZM нет,
			 * [K81] пишет ошибку и пропускает блок. Повторяем, но громко. */
			if (id == fw->fw_id && offset == 0)
				return CS_FW_E_TYPE;
			if ((offset & 3u) || (len & 3u))
				return CS_FW_E_ALIGN;
			if (len) {
				ret = add_block(bin->blocks, &bin->n_blocks, &bin->total_bytes, offset, data, len,
				                type, CS_FW_BLK_ABSOLUTE, id, pos + 20u);
				if (ret)
					return ret;
			}
			break;
		case WMFW_HALO_XM_PACKED:
		case WMFW_HALO_YM_PACKED:
		case WMFW_ADSP2_XM:
		case WMFW_ADSP2_YM: {
			const CS_FW_ALG *a = cs_wmfw_find_alg(fw, id);
			CS_U32 is_x = (type == WMFW_HALO_XM_PACKED || type == WMFW_ADSP2_XM);
			CS_U32 abase, asize, reg, w0, nw;

			if (!a)
				return CS_FW_E_ALG;
			abase = is_x ? a->xm_base : a->ym_base;
			asize = is_x ? a->xm_size : a->ym_size;
			/* reg = region_to_reg(mem, alg_base) + offset(байты) [K81] */
			reg = cs_fw_mem_to_reg(type, abase) + offset;
			ret = check_mem_span(type, reg, len, &w0, &nw);
			if (ret)
				return ret;
			/* блок должен лежать внутри области своего алгоритма */
			if (w0 < abase || w0 + nw > abase + asize)
				return CS_FW_E_ALGRANGE;
			if ((ver >> 8) != a->ver)
				bin->ver_mismatch++;
			ret = add_block(bin->blocks, &bin->n_blocks, &bin->total_bytes, reg, data, len, type,
			                (type >= WMFW_HALO_PM_PACKED) ? CS_FW_BLK_PACKED : 0, id, pos + 20u);
			if (ret)
				return ret;
			break;
		}
		default:
			/* PM в .bin [K81] не поддерживает (нет alg-региона PM); прочее неизвестно */
			if (len)
				return CS_FW_E_TYPE;
			break;
		}
		pos += (len + 20u + 3u) & ~3u;
	}
	return CS_FW_OK;
}
