#ifndef ELISH_BW_H
#define ELISH_BW_H
#include "a650_icb_db.h"

/* Captured elish CMD DB. Units, width and VCD are contract checks,
   not authority to vote on APSS or publish firmware tables. */
static inline int ElishBandwidthDb(const uint8_t *db, size_t size)
{
    static const struct { uint32_t addr, unit, width, vcd; } known[] = {
        {0x500a4,530000,16,3}, {0x50074,20000,4,5}, {0x50000,2700000,16,0},
        {0x50004,4000000,64,1}, {0x5007c,1,0,11}
    };
    if (!a650_icb_validate_elish(db, size)) return 0;
    for (size_t j = 0; j < 8; ++j) {
        const uint8_t *h = db + 8 + 16*j;
        if (a650_db_le(h,2) != 5) continue;
        size_t base = A650_DB_HEADER + a650_db_le(h+2,2);
        size_t aux = A650_DB_HEADER + a650_db_le(h+4,2);
        size_t entries = a650_db_le(h+6,2);
        unsigned seen = 0;
        for (size_t i = 0; i < entries; ++i) {
            const uint8_t *e = db + base + A650_DB_ENTRY*i;
            size_t pos = aux + a650_db_le(e+22,2);
            if (a650_db_le(e+20,2) != 8 || pos > size || size-pos < 8) return 0;
            for (size_t k = 0; k < sizeof known / sizeof known[0]; ++k) {
                if (a650_db_le(e+16,4) != known[k].addr) continue;
                if (a650_db_le(db+pos,4) != known[k].unit ||
                    a650_db_le(db+pos+4,2) != known[k].width ||
                    db[pos+6] != known[k].vcd || db[pos+7]) return 0;
                seen |= 1u << k;
            }
        }
        return seen == 31u;
    }
    return 0;
}

/* Match every word of the old four-route A003 except the sequence.
   The provider authorizes the endpoint conversion with an explicit policy.
   All unrelated command payloads remain owned by the provider. */
enum { ELISH_QNS_CNOC = 0x2734, ELISH_GPUSS_CFG = 0x256 };
/* A650 fixed boot profile, Linux msm a650_build_bw_table and elish CMD DB.
   No GMU scaling levels. APSS must keep its independent DDR vote active. */
static inline int ElishBuildHostDdrBandwidth(uint32_t *out, size_t words, uint32_t sequence,
                                             uint32_t endpoint, uint32_t wait_mask)
{
    if (!out || words!=160 || sequence>0xfffu || endpoint!=ELISH_QNS_CNOC || wait_mask!=1)
        return 0;
    for (size_t i=0;i<words;++i) out[i]=0;
    out[0]=(sequence<<20)|0xa003u;
    out[1]=1; /* Only the off row. */
    out[2]=1;
    out[3]=3;
    out[4]=out[5]=1;
    out[6]=0x500a4u;
    out[12]=0x40000000u;
    out[18]=0x60000001u;
    out[24]=0x50000u;
    out[25]=0x50004u;
    out[26]=0x5007cu;
    out[32]=out[33]=out[34]=0x40000000u;
    return 1;
}
static inline int ElishBuildBandwidth(uint32_t out[160], const uint32_t *in,
                                      size_t words, uint32_t sequence, uint32_t endpoint, uint32_t wait_mask)
{
    static const uint32_t header[] = {
        11,4,3,1,1, 0x500cc,0x500a4,0x50074,0x50064,0,0,
        0x40000000,0x40000000,0x40000000,0x40000000,0,0,
        0x60000001,0x60000001,0x60000001,0x60000001,0,0,
        0x50000,0x50004,0x5007c,0,0,0,0,0
    };
    static const uint16_t levels[11][2] = {
        {0,0},{0x6ef,0x4ae},{0xa6e,0x70a},{0xca7,0x88a},{0xfc4,0xaa4},
        {0x11c5,0xbfe},{0x178b,0xfe4},{0x1f52,0x1524},{0x23fc,0x184a},
        {0x29c4,0x1c31},{0x306f,0x20b1}
    };
    uint32_t routes = endpoint == ELISH_QNS_CNOC ? 1u : endpoint == ELISH_GPUSS_CFG ? 2u : 0u;
    if (!out || !in || out == in || words != 160 || sequence > 0xfff || !routes ||
        wait_mask >= (1u << routes) || in[0] != ((sequence << 20) | 0xa003u)) return 0;
    for (size_t i = 1; i < 32; ++i)
        if (in[i] != header[i-1]) return 0;
    for (size_t r = 0; r < 16; ++r) {
        for (size_t c = 0; c < 8; ++c) {
            uint32_t expected = 0;
            if (r < 11 && c < 3)
                expected = !r ? 0x40000000u : (0x60000000u | (c == 2 ? 8u : levels[r][c]));
            if (in[32 + r*8 + c] != expected) return 0;
        }
    }
    for (size_t i = 0; i < 160; ++i) out[i] = in[i];
    out[2] = routes;
    out[4] = wait_mask;
    for (size_t row = 6; row <= 18; row += 6) {
        out[row] = in[row+1];
        if (routes == 2) out[row+1] = in[row+2];
        for (size_t j = routes; j < 6; ++j) out[row+j] = 0;
    }
    return 1;
}
#endif
