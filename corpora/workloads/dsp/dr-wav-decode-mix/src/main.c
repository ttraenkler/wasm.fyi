#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#define DR_WAV_IMPLEMENTATION
#define DR_WAV_NO_STDIO
#include "dr_wav.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static int16_t src_pcm[4096], dec_pcm[4096];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int i = 0; i < 4096; i++) src_pcm[i] = (int16_t)(sinf((float)i * 0.09f) * 28000.0f);
    void *wav_mem = NULL; size_t wav_sz = 0;
    drwav_data_format fmt = { drwav_container_riff, DR_WAVE_FORMAT_PCM, 1, 44100, 16 };
    drwav w;
    if (!drwav_init_memory_write(&w, &wav_mem, &wav_sz, &fmt, NULL)) return -1;
    drwav_write_pcm_frames(&w, 4096, src_pcm);
    drwav_uninit(&w);
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 20; iter++) {
        drwav r;
        if (!drwav_init_memory(&r, wav_mem, wav_sz, NULL)) return -2;
        drwav_uint64 n = drwav_read_pcm_frames_s16(&r, 4096, dec_pcm);
        drwav_uninit(&r);
        h = fnv1a(dec_pcm, (size_t)n * sizeof(int16_t), h);
    }
    drwav_free(wav_mem, NULL);
    return (int32_t)(h & 0x7fffffffu);
}
