#include <stdint.h>
#define STB_PERLIN_IMPLEMENTATION
#include "stb_perlin.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

__attribute__((export_name("main")))
int32_t wasm_main(void) {
    double acc = 0.0;
    for (int y = 0; y < 64; y++) {
        for (int x = 0; x < 64; x++) {
            float n = stb_perlin_fbm_noise3((float)x * 0.07f, (float)y * 0.07f, 0.35f, 2.0f, 0.5f, 4);
            acc += (double)n;
        }
    }
    int64_t q = (int64_t)(acc * 10000.0);
    return (int32_t)(fnv1a(&q, sizeof(q), 2166136261u) & 0x7fffffffu);
}
