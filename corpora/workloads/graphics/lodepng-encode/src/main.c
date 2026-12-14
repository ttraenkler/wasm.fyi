#include <stdint.h>
#include <stdlib.h>
#include "lodepng.h"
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
            img[o] = (uint8_t)(x * 4 + y); img[o+1] = (uint8_t)(y * 3);
            img[o+2] = (uint8_t)((x + y) * 2); img[o+3] = 255;
        }
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 4; iter++) {
        img[iter * 4] = (uint8_t)(iter * 19);
        unsigned char *png = NULL;
        size_t pngsize = 0;
        if (lodepng_encode32(&png, &pngsize, img, 64, 64) != 0) return -1;
        h = fnv1a(png, pngsize, h);
        free(png);
    }
    return (int32_t)(h & 0x7fffffffu);
}
