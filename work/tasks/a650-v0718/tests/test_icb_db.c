#include "../src/a650_icb_db.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d\n", __LINE__); return 1; } } while (0)
int main(int argc, char **argv)
{
    uint8_t p[4096], q[4096];
    CHECK(argc == 2);
    FILE *f = NULL;
    CHECK(fopen_s(&f, argv[1], "rb") == 0 && f);
    CHECK(fread(p, 1, sizeof p, f) == sizeof p && fgetc(f) == EOF && fclose(f) == 0);
    CHECK(a650_icb_validate_elish(p, sizeof p));
    CHECK(!a650_icb_validate_elish(NULL, sizeof p));
    CHECK(!a650_icb_validate_elish(p, sizeof p + 1));
    size_t h = 8 + 2 * 16, start = 144 + a650_db_le(p + h + 2, 2);
    size_t count = a650_db_le(p + h + 6, 2), end = start + count * 24, sn = 0;
    CHECK(p[h] == 5 && count == 37 && end < sizeof p);
    for (size_t n = 0; n < end; ++n) CHECK(!a650_icb_validate_elish(p, n));
    CHECK(a650_icb_validate_elish(p, end));
    for (size_t i = start; i < end; i += 24)
        if (!memcmp(p + i, "SN11\0\0\0\0", 8)) sn = i;
    CHECK(sn);
    for (unsigned i = 0; i < 10; ++i) {
        memcpy(q, p, sizeof q);
        switch (i) {
        case 0: q[0] = 2; break;
        case 1: q[4] ^= 1; break;
        case 2: q[h+3] = 255; break;
        case 3: q[h+7] = 255; break;
        case 4: memcpy(q+8, q+h, 16); break;
        case 5: q[h+4] = q[h+5] = 0; break;
        case 6: memcpy(q+start, q+sn, 24); break;
        case 7: q[sn+16] = 0x88; break;
        case 8: q[sn+3] = '5'; break;
        case 9: q[sn+6] = 'X'; break;
        }
        CHECK(!a650_icb_validate_elish(q, sizeof q));
    }
    puts("PASS: live elish ICB page, all truncated prefixes, 10 invalid profiles");
    return 0;
}

