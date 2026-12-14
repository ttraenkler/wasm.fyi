#include <stdint.h>
#include <stdlib.h>
#define STB_IMAGE_IMPLEMENTATION
#define STBI_NO_STDIO
#define STBI_ONLY_PNG
#include "stb_image.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#define STBI_WRITE_NO_STDIO
#include "stb_image_write.h"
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
            img[o] = (uint8_t)(x * 4); img[o+1] = (uint8_t)(y * 3 + x);
            img[o+2] = (uint8_t)(255 - x * 2); img[o+3] = 255;
        }
    int png_len = 0;
    unsigned char *png = stbi_write_png_to_mem(img, 64 * 4, 64, 64, 4, &png_len);
    if (!png) return -1;
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 12; iter++) {
        int w = 0, ht = 0, ch = 0;
        unsigned char *dec = stbi_load_from_memory(png, png_len, &w, &ht, &ch, 4);
        if (!dec) return -2;
        h = fnv1a(dec, (size_t)w * ht * 4, h);
        stbi_image_free(dec);
    }
    STBIW_FREE(png);
    return (int32_t)(h & 0x7fffffffu);
}
