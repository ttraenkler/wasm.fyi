#include <stdint.h>
#define STB_IMAGE_RESIZE_IMPLEMENTATION
#include "stb_image_resize.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t src_img[64 * 64 * 4];
static uint8_t dst_img[48 * 48 * 4];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int i = 0; i < 64 * 64 * 4; i++) src_img[i] = (uint8_t)((i * 37 + 13) & 0xff);
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 12; iter++) {
        src_img[iter * 4] = (uint8_t)iter;
        stbir_resize_uint8(src_img, 64, 64, 0, dst_img, 48, 48, 0, 4);
        h = fnv1a(dst_img, sizeof(dst_img), h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
