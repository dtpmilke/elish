#ifndef ELISH_A650_BW_H
#define ELISH_A650_BW_H
#include <stdint.h>
#include <stddef.h>

enum { A650_BW_WORDS = 160 };
typedef enum {
    A650_BW_POLICY_UNSET = 0,
    A650_BW_POLICY_ARCHIVE_EXPERIMENT = 1,
    A650_BW_POLICY_OEM_LINUX_EXPERIMENT = 2
} A650BwPolicy;
/* Offline candidate. No MMIO, power transition or GMU submission.
 * A policy selects a known encoding, not evidence of firmware support.
 * Zero indicates rejection; on rejection the output is unchanged.
 * Input archive words have already been authenticated by the caller.
 */
int a650_bw_candidate(uint32_t *out, size_t out_words,
    const uint32_t *ref, size_t ref_words, const uint8_t *db, size_t db_bytes,
    unsigned sequence, A650BwPolicy policy);
#endif
