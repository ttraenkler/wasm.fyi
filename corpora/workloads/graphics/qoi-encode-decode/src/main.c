#include <stdint.h>
#include <stdlib.h>
#define QOI_IMPLEMENTATION
#define QOI_NO_STDIO
#include "qoi.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t img[64 * 64 * 4];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int y = 0; y < 64; y++)
        for (int x = 0; x < 64; x++) {
            int o = (y * 64 + x) * 4;
            img[o] = (uint8_t)(x * 4); img[o+1] = (uint8_t)(y * 4);
            img[o+2] = (uint8_t)((x ^ y) * 3); img[o+3] = 255;
        }
    qoi_desc desc = { 64, 64, 4, QOI_SRGB };
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 25; iter++) {
        img[iter * 4] = (uint8_t)iter;
        int len = 0;
        void *enc = qoi_encode(img, &desc, &len);
        if (!enc) return -1;
        qoi_desc out_desc;
        void *dec = qoi_decode(enc, len, &out_desc, 4);
        if (!dec) return -2;
        h = fnv1a(enc, (size_t)len, h);
        free(enc);
        free(dec);
    }
    return (int32_t)(h & 0x7fffffffu);
}
