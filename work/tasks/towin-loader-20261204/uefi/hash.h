#ifndef ELISH_BOOT_B_HASH_H
#define ELISH_BOOT_B_HASH_H

#include <stddef.h>
#include <stdint.h>

enum { SHA256_BYTES = 32 };

void Sha256(const uint8_t *data, size_t length, uint8_t digest[SHA256_BYTES]);

#endif
