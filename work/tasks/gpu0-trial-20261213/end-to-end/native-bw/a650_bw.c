#include "a650_bw.h"
#include "a650_icb_db.h"

enum { COMMIT = 1u << 30, VALID = 1u << 29, VOTE_BITS = (1u << 28) - 1u };
enum { CNOC_START=6, CNOC_DATA=12, DDR_ADDR=24, DDR_DATA=32 };
typedef struct {
    const uint8_t name[8];
    uint32_t addr, unit;
    uint16_t width;
    uint8_t vcd;
} Bcm;
static const Bcm expected[] = {
    {{'S','N','1','1'},0x500a4u,530000,16,3},
    {{'C','N','0'},0x50074u,20000,4,5},
    {{'M','C','0'},0x50000u,2700000,16,0},
    {{'S','H','0'},0x50004u,4000000,64,1},
    {{'A','C','V'},0x5007cu,1,0,11}
};

static int board_aux(const uint8_t *db, size_t n)
{
    if (!a650_icb_validate_elish(db, n)) return 0;
    for (size_t i=0; i<8; ++i) {
        const uint8_t *h=db+8+16*i;
        if (a650_db_le(h,2)!=5) continue;
        const size_t first=A650_DB_HEADER+a650_db_le(h+2,2);
        const size_t aux=A650_DB_HEADER+a650_db_le(h+4,2);
        const size_t count=a650_db_le(h+6,2);
        if (aux>n) return 0;
        unsigned found=0;
        for (size_t j=0; j<count; ++j) {
            const uint8_t *e=db+first+A650_DB_ENTRY*j;
            for (size_t k=0; k<sizeof expected/sizeof *expected; ++k) {
                const Bcm *b=expected+k;
                if (!a650_db_equal(e,b->name)) continue;
                size_t rel=a650_db_le(e+22,2);
                if (a650_db_le(e+20,2)!=8 || rel>n-aux || n-aux-rel<8) return 0;
                const uint8_t *a=db+aux+rel;
                if (a650_db_le(e+16,4)!=b->addr || a650_db_le(a,4)!=b->unit ||
                    a650_db_le(a+4,2)!=b->width || a[6]!=b->vcd || a[7]) return 0;
                found|=1u<<k;
            }
        }
        return found==31;
    }
    return 0;
}
static int ddr_entry(uint32_t v)
{
    const uint32_t vote=v & VOTE_BITS;
    return !(v & 0x90000000u) && (v & COMMIT) &&
           ((v & VALID)!=0)==(vote!=0);
}

int a650_bw_candidate(uint32_t *out, size_t out_words,
    const uint32_t *ref, size_t ref_words, const uint8_t *db, size_t db_bytes,
    unsigned sequence, A650BwPolicy policy)
{
    if (!out || !ref || out_words<A650_BW_WORDS || ref_words!=A650_BW_WORDS ||
        sequence>0xfffu ||
        (policy!=A650_BW_POLICY_ARCHIVE_EXPERIMENT && policy!=A650_BW_POLICY_OEM_LINUX_EXPERIMENT) ||
        !board_aux(db,db_bytes)) return 0;
    if ((ref[0]&0xfffffu)!=0xa003u || ref[1]!=11 || ref[2]!=4 ||
        ref[3]!=3 || ref[4]!=1 || ref[5]!=1) return 0;
    const uint32_t archived_cnoc[6]={0x500ccu,0x500a4u,0x50074u,0x50064u,0,0};
    for (size_t i=0; i<6; ++i)
        if (ref[CNOC_START+i]!=archived_cnoc[i]) return 0;
    for (size_t row=0; row<2; ++row) {
        const uint32_t *r=ref+CNOC_DATA+6*row;
        uint32_t native=COMMIT | (row ? VALID|1u : 0u);
        if (r[1]!=native || r[2]!=native || r[4] || r[5]) return 0;
    }
    for (size_t i=0; i<8; ++i)
        if (ref[DDR_ADDR+i]!=(i<3 ? expected[2+i].addr : 0u)) return 0;
    for (size_t row=0; row<16; ++row)
        for (size_t i=0; i<8; ++i) {
            uint32_t w=ref[DDR_DATA+8*row+i];
            if (row<11 && i<3 ? !ddr_entry(w) : w!=0) return 0;
        }

    for (size_t i=0; i<A650_BW_WORDS; ++i) out[i]=ref[i];
    out[0]=(sequence<<20)|0xa003u;
    out[2]=2;
    out[4]=policy==A650_BW_POLICY_ARCHIVE_EXPERIMENT ? 1u : 0u;
    for (size_t i=0; i<6; ++i)
        out[CNOC_START+i]=i<2 ? expected[i].addr : 0u;
    for (size_t row=0; row<2; ++row)
        for (size_t i=0; i<6; ++i)
            out[CNOC_DATA+6*row+i]=i<2 ? COMMIT|(row ? VALID|1u : 0u) : 0u;
    return 1;
}

