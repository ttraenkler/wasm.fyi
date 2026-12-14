#include <stdint.h>
#include <math.h>
#include "kiss_fft.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static kiss_fft_cpx in_buf[1024], out_buf[1024];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    kiss_fft_cfg cfg = kiss_fft_alloc(1024, 0, NULL, NULL);
    if (!cfg) return -1;
    double energy = 0.0;
    for (int iter = 0; iter < 25; iter++) {
        for (int i = 0; i < 1024; i++) {
            float t = (float)i * 0.01f + (float)iter * 0.1f;
            in_buf[i].r = sinf(t * 7.0f) + 0.5f * cosf(t * 19.0f);
            in_buf[i].i = 0.0f;
        }
        kiss_fft(cfg, in_buf, out_buf);
        for (int i = 0; i < 512; i++)
            energy += (double)out_buf[i].r * out_buf[i].r + (double)out_buf[i].i * out_buf[i].i;
    }
    kiss_fft_free(cfg);
    int64_t q = (int64_t)(energy * 0.01);
    return (int32_t)(fnv1a(&q, sizeof(q), 2166136261u) & 0x7fffffffu);
}
