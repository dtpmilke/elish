/*
 * dsptest.c — хостовый тест dspcore.h: запись wmfw + bin чанками в эмулятор памяти HALO,
 * обратное чтение unpacked24 и сверка (то же, что делает драйвер на железе), проверки
 * тюнинга/прошивки, ID-заголовок (cs35l41_dsp_verify_xm), контрольное слово YM, и
 * негативные тесты (сдвиг адреса чанка, чужой тюнинг).
 *
 * Сборка и запуск на Mac (из каталога elishwav):
 *   clang -std=c99 -Wall -Wextra -Wno-unused-function -Wno-unused-const-variable -O1 -I. \
 *         -o /tmp/dsptest tools/dsptest.c cs35l41_fw.c && /tmp/dsptest
 * Код возврата 0 = все проверки прошли.
 */
#include <stdio.h>
#include <string.h>
#include "dspcore.h"
#include "fwblob.h"

static const char *Pfx[8] = { "BRH", "BLH", "BRL", "BLL", "TRH", "TLH", "TLL", "TRL" };

/* эмулятор: слова XM/YM (24 бита) и сырые байты PM */
typedef struct {
	CS_U32 xm[4096], ym[2048];
	CS_U8 pm[20480];
	CS_U32 shift_bug;          /* для негативного теста: сдвиг адреса чанков с номера ≥ 1 */
	CS_U32 nchunks, maxlen, bad_align;
} MOCK;

static CS_U32 be32(const CS_U8 *p) { return (CS_U32)p[0] << 24 | (CS_U32)p[1] << 16 | (CS_U32)p[2] << 8 | p[3]; }

static void packed_store(CS_U32 *words, CS_U32 nwords, CS_U32 off, const CS_U8 *d, CS_U32 len, MOCK *m)
{
	CS_U32 g;
	if (off % 12 || len % 12) { m->bad_align++; return; }
	for (g = 0; g < len / 12; g++) {
		CS_U32 r0 = be32(d + 12 * g), r1 = be32(d + 12 * g + 4), r2 = be32(d + 12 * g + 8);
		CS_U32 w = (off / 12 + g) * 4;
		if (w + 3 >= nwords) { m->bad_align++; return; }
		words[w]     = r0 & 0xFFFFFF;
		words[w + 1] = (r0 >> 24) | ((r1 & 0xFFFF) << 8);
		words[w + 2] = (r1 >> 16) | ((r2 & 0xFF) << 16);
		words[w + 3] = r2 >> 8;
	}
}

static int mock_wr(void *ctx, CS_U32 reg, const CS_U8 *d, CS_U32 len)
{
	MOCK *m = (MOCK *)ctx;
	CS_U32 k;
	if (m->shift_bug && m->nchunks >= 1) reg += 12;
	m->nchunks++;
	if (len > m->maxlen) m->maxlen = len;
	if (reg >= 0x02000000 && reg < 0x02003000) packed_store(m->xm, 4096, reg - 0x02000000, d, len, m);
	else if (reg >= 0x02C00000 && reg < 0x02C01800) packed_store(m->ym, 2048, reg - 0x02C00000, d, len, m);
	else if (reg >= 0x03400000 && reg < 0x03402000) {
		for (k = 0; k < len; k += 4) m->ym[(reg - 0x03400000 + k) / 4] = be32(d + k) & 0xFFFFFF;
	} else if (reg >= 0x02800000 && reg < 0x02804000) {
		for (k = 0; k < len; k += 4) m->xm[(reg - 0x02800000 + k) / 4] = be32(d + k) & 0xFFFFFF;
	} else if (reg >= 0x03800000 && reg + len <= 0x03800000 + sizeof(m->pm)) {
		if ((reg - 0x03800000) % 20 || len % 20) m->bad_align++;
		memcpy(m->pm + (reg - 0x03800000), d, len);
	} else {
		m->bad_align++;
	}
	return 1;
}

/* чтение unpacked24 как его делает драйвер: BE32 подряд */
static void mock_rd(MOCK *m, int ym, CS_U32 w0, CS_U32 n, CS_U8 *out)
{
	CS_U32 k, v;
	for (k = 0; k < n; k++) {
		v = ym ? m->ym[w0 + k] : m->xm[w0 + k];
		out[4 * k] = 0; out[4 * k + 1] = (CS_U8)(v >> 16); out[4 * k + 2] = (CS_U8)(v >> 8); out[4 * k + 3] = (CS_U8)v;
	}
}

static int fails;
#define CHECK(cond, ...) do { if (!(cond)) { fails++; printf("FAIL: " __VA_ARGS__); printf("\n"); } } while (0)

static void verify_all(MOCK *m, const CS_WMFW *fw, const CS_BIN *bin, ELW_VERIFY *v)
{
	CS_U8 rd[1020];
	CS_U32 w, n;
	memset(v, 0, sizeof(*v));
	for (w = 0; w < ELW_XM_VERIFY_WORDS; w += n) {
		n = ELW_XM_VERIFY_WORDS - w < 255 ? ELW_XM_VERIFY_WORDS - w : 255;
		mock_rd(m, 0, w, n, rd);
		ElwVerifyWords(fw, bin, 0, w, rd, n, v);
	}
	for (w = 0; w < ELW_YM_VERIFY_WORDS; w += n) {
		n = ELW_YM_VERIFY_WORDS - w < 255 ? ELW_YM_VERIFY_WORDS - w : 255;
		mock_rd(m, 1, w, n, rd);
		ElwVerifyWords(fw, bin, 1, w, rd, n, v);
	}
}

int main(void)
{
	static CS_WMFW fw;
	static CS_BIN bin;
	static MOCK m;
	static const CS_U32 chunks[] = { ELW_CHUNK_DEF, ELW_CHUNK_MAX, 60, 4000, 100 };
	ELW_VERIFY v;
	CS_U32 i, c, k, r;
	int ret;

	ret = cs_wmfw_parse(ElwFwWmfw, sizeof(ElwFwWmfw), &fw);
	CHECK(ret == 0, "wmfw parse %d", ret);
	r = ElwFwCheck(&fw);
	CHECK(r == 0, "ElwFwCheck 0x%X", r);
	CHECK(ElwChunkNorm(4000) == 3960 && ElwChunkNorm(100) == 60 && ElwChunkNorm(0) == 60 &&
	      ElwChunkNorm(99999) == 4080, "ElwChunkNorm");

	for (i = 0; i < 8; i++) {
		int tw = elish_amps[i].tweeter;
		ret = cs_bin_parse(ElwFwBin[i], (CS_U32)ElwFwBinLen[i], &fw, &bin);
		CHECK(ret == 0, "%s bin parse %d", Pfx[i], ret);
		CHECK(!strcmp(elish_amps[i].prefix, Pfx[i]), "порядок префиксов");
		r = ElwTuningCheck(&fw, &bin, Pfx[i], tw);
		CHECK(r == 0, "%s ElwTuningCheck %u", Pfx[i], r);
		/* чужой тюнинг: соседний (H ↔ L) и тот же тип, другой префикс */
		r = ElwTuningCheck(&fw, &bin, Pfx[(i + 1) % 8], elish_amps[(i + 1) % 8].tweeter);
		CHECK(r != 0, "%s: чужой префикс не пойман", Pfx[i]);
		r = ElwTuningCheck(&fw, &bin, Pfx[i], !tw);
		CHECK(r != 0, "%s: чужой тип не пойман", Pfx[i]);

		for (c = 0; c < sizeof(chunks) / sizeof(chunks[0]); c++) {
			memset(&m, 0, sizeof(m));
			r = ElwWriteBlocks(fw.blocks, fw.n_blocks, chunks[c], mock_wr, &m);
			r |= ElwWriteBlocks(bin.blocks, bin.n_blocks, chunks[c], mock_wr, &m);
			CHECK(r == 0 && m.bad_align == 0, "%s chunk %u: запись r=%u align=%u", Pfx[i], chunks[c], r, m.bad_align);
			CHECK(m.maxlen <= ElwChunkNorm(chunks[c]), "%s chunk %u: длина %u", Pfx[i], chunks[c], m.maxlen);
			verify_all(&m, &fw, &bin, &v);
			CHECK(v.bad == 0 && v.checked > 3000, "%s chunk %u: сверка bad=%u checked=%u (0x%08X: 0x%06X ≠ 0x%06X)",
			      Pfx[i], chunks[c], v.bad, v.checked, v.first_bad_reg, v.first_bad_val, v.first_bad_exp);
			/* ID-заголовок, как его читает драйвер (unpacked24) */
			for (k = 0; k < sizeof(cs35l41_dsp_verify_xm) / sizeof(cs35l41_dsp_verify_xm[0]); k++) {
				const CS35L41_REG_EXPECT *e = &cs35l41_dsp_verify_xm[k];
				CS_U32 w = m.xm[(e->reg - 0x02800000) / 4];
				CHECK((w & e->mask) == e->val, "%s ID[%u] 0x%08X = 0x%06X", Pfx[i], k, e->reg, w);
			}
			k = m.ym[((tw ? ELW_TUNE_YMU_REG_H : ELW_TUNE_YMU_REG_L) - 0x03400000) / 4];
			CHECK(k == ELW_TUNE_YMU_VAL0, "%s контрольное слово YM 0x%06X", Pfx[i], k);
			/* PM: сырые байты образа на месте */
			CHECK(!memcmp(m.pm, fw.blocks[fw.n_blocks - 1].data, fw.blocks[fw.n_blocks - 1].len), "%s PM", Pfx[i]);
			/* CAL_* в образе = 0, CAL_AMBIENT = 23 */
			CHECK(m.xm[(ELISH_CTL_CAL_R - 0x02800000) / 4] == 0 &&
			      m.xm[(ELISH_CTL_CAL_AMBIENT - 0x02800000) / 4] == 23, "%s CAL в образе", Pfx[i]);
		}
		/* негативный тест: адрес чанков съехал на одну группу — сверка обязана заметить */
		memset(&m, 0, sizeof(m));
		m.shift_bug = 1;
		ElwWriteBlocks(fw.blocks, fw.n_blocks, ELW_CHUNK_DEF, mock_wr, &m);
		ElwWriteBlocks(bin.blocks, bin.n_blocks, ELW_CHUNK_DEF, mock_wr, &m);
		verify_all(&m, &fw, &bin, &v);
		CHECK(v.bad > 0, "%s: сдвиг адреса не пойман", Pfx[i]);
		printf("%s: ok (%s, R0 %u = %u.%02u Ом, блоков bin %u, сверено слов %u)\n", Pfx[i], tw ? "твитер" : "вуфер",
		       ElwCalR[i], (unsigned)((unsigned long long)ElwCalR[i] * 585714u / 819200000u),
		       (unsigned)(((unsigned long long)ElwCalR[i] * 585714u / 8192000u) % 100u),
		       bin.n_blocks, v.checked);
	}
	/* слоты RX */
	CHECK(ElwRxSlots(ELW_RX_OWN_OWN, 1, 0) == 0x0101 && ElwRxSlots(ELW_RX_ANDROID, 1, 0) == 0x0100 &&
	      ElwRxSlots(ELW_RX_STAGE1, 1, 0) == 0x0001, "ElwRxSlots");
	printf(fails ? "ИТОГ: %d ошибок\n" : "ИТОГ: все проверки прошли\n", fails);
	return fails ? 1 : 0;
}
