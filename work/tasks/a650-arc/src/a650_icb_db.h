#ifndef ELISH_A650_ICB_DB_H
#define ELISH_A650_ICB_DB_H
#include <stddef.h>
#include <stdint.h>
enum { A650_DB_HEADER = 144, A650_DB_ENTRY = 24, A650_DB_MAX = 4096 };
static inline uint32_t a650_db_le(const uint8_t *p, size_t n)
{
    uint32_t value = 0;
    for (size_t i = 0; i < n; ++i) value |= (uint32_t)p[i] << (i * 8u);
    return value;
}
static inline int a650_db_equal(const uint8_t *a, const uint8_t *b)
{
    for (size_t i = 0; i < 8; ++i) if (a[i] != b[i]) return 0;
    return 1;
}
/* This validates identity only: not the source, clocks, votes, or MMIO.
   Only a trusted board provider may supply an immutable kernel snapshot. */
static inline int a650_icb_validate_elish(const uint8_t *p, size_t size)
{
    static const struct { uint8_t name[8]; uint32_t addr; } required[] = {
        {{'S','N','1','1'}, 0x500a4u}, {{'C','N','0'}, 0x50074u},
        {{'S','H','0'}, 0x50004u}, {{'M','C','0'}, 0x50000u}, {{'A','C','V'}, 0x5007cu}};
    static const uint8_t old[2][8] = {{'S','N','1','4'}, {'S','N','1','5'}};
    if (!p || size < A650_DB_HEADER || size > A650_DB_MAX ||
        a650_db_le(p, 4) != 1u || a650_db_le(p + 4, 4) != 0x0c0330dbu)
        return 0;
    size_t begin = 0, count = 0;
    for (size_t j = 0; j < 8; ++j) {
        const uint8_t *hdr = p + 8 + 16 * j;
        if (a650_db_le(hdr, 2) != 5u) continue;
        if (begin) return 0;
        begin = A650_DB_HEADER + (size_t)a650_db_le(hdr + 2, 2);
        const size_t aux = A650_DB_HEADER + (size_t)a650_db_le(hdr + 4, 2);
        count = a650_db_le(hdr + 6, 2);
        if (!count || count > 64u || begin > size ||
            count > (size - begin) / A650_DB_ENTRY ||
            aux < begin + count * A650_DB_ENTRY) return 0;
    }
    if (!begin) return 0;
    unsigned seen = 0;
    for (size_t i = 0; i < count; ++i) {
        const uint8_t *e = p + begin + i * A650_DB_ENTRY;
        const uint32_t addr = a650_db_le(e + 16, 4);
        if (!e[0] || (addr & 0xffff0003u) != 0x50000u) return 0;
        int ended = 0;
        for (size_t j = 0; j < 8; ++j) {
            if (!e[j]) ended = 1;
            else if (ended || e[j] < 0x21u || e[j] > 0x7eu) return 0;
        }
        for (size_t j = 0; j < i; ++j) {
            const uint8_t *o = p + begin + j * A650_DB_ENTRY;
            if (a650_db_equal(o, e) || a650_db_le(o + 16, 4) == addr) return 0;
        }
        if (a650_db_equal(e, old[0]) || a650_db_equal(e, old[1])) return 0;
        for (size_t j = 0; j < sizeof required / sizeof required[0]; ++j) {
            const int match = a650_db_equal(e, required[j].name);
            if (match != (addr == required[j].addr)) return 0;
            if (match) seen |= 1u << j;
        }
    }
    return seen == 31u;
}
#endif
