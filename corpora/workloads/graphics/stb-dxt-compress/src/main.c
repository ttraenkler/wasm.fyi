#include <stdint.h>
#define STB_DXT_IMPLEMENTATION
#include "stb_dxt.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t blk[64];
static uint8_t out[16];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 300; iter++) {
        for (int i = 0; i < 64; i++) blk[i] = (uint8_t)((iter * 17 + i * 11) & 0xff);
        stb_compress_dxt_block(out, blk, 1, STB_DXT_HIGHQUAL);
        h = fnv1a(out, 16, h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
