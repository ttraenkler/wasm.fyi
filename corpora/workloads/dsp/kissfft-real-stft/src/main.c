#include <stdint.h>
#include <math.h>
#include "kiss_fftr.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static float pcm[4096], frame[512];
static kiss_fft_cpx spec[257];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int i = 0; i < 4096; i++) pcm[i] = sinf((float)i * 0.13f) * 0.7f + cosf((float)i * 0.37f) * 0.3f;
    kiss_fftr_cfg cfg = kiss_fftr_alloc(512, 0, NULL, NULL);
    if (!cfg) return -1;
    double acc = 0.0;
    for (int off = 0; off + 512 <= 4096; off += 128) {
        for (int i = 0; i < 512; i++) frame[i] = pcm[off + i] * (0.5f - 0.5f * cosf(6.2831853f * (float)i / 511.0f));
        kiss_fftr(cfg, frame, spec);
        for (int k = 0; k < 257; k++) acc += (double)spec[k].r * spec[k].r + (double)spec[k].i * spec[k].i;
    }
    kiss_fftr_free(cfg);
    int64_t q = (int64_t)(acc * 0.1);
    return (int32_t)(fnv1a(&q, sizeof(q), 2166136261u) & 0x7fffffffu);
}
