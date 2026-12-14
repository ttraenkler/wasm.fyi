#include <stdint.h>
#include <string.h>
#include "monocypher.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t leaves[64][64];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint8_t blk[256];
    for (int i = 0; i < 256; i++) blk[i] = (uint8_t)(i * 13 + 7);
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 15; iter++) {
        for (int i = 0; i < 64; i++) {
            blk[0] = (uint8_t)(i ^ iter);
            crypto_blake2b(leaves[i], 64, blk, sizeof(blk));
        }
        int n = 64;
        while (n > 1) {
            for (int i = 0; i < n / 2; i++) {
                uint8_t pair[128];
                memcpy(pair, leaves[2 * i], 64);
                memcpy(pair + 64, leaves[2 * i + 1], 64);
                crypto_blake2b(leaves[i], 64, pair, 128);
            }
            n /= 2;
        }
        h = fnv1a(leaves[0], 64, h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
