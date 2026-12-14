/* Zero-WASI deterministic checksum collector for upstream PolyBench/C 4.2.1. */
#include <stdarg.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "polybench.h"

static uint32_t pb_hash = 2166136261u;

static void pb_mix_bytes(const uint8_t *p, size_t n) {
    uint32_t h = pb_hash;
    for (size_t i = 0; i < n; i++) {
        h ^= p[i];
        h *= 16777619u;
    }
    pb_hash = h;
}

void pb_hash_reset(void) { pb_hash = 2166136261u; }
int32_t pb_hash_finish(void) { return (int32_t)(pb_hash & 0x7fffffffu); }

int pb_wasm_fprintf(void *stream, const char *fmt, ...) {
    (void)stream;
    va_list ap;
    va_start(ap, fmt);
    for (const char *p = fmt; *p; p++) {
        if (*p != '%') continue;
        p++;
        while (*p == '-' || *p == '+' || *p == ' ' || *p == '#' || *p == '0' ||
               (*p >= '0' && *p <= '9') || *p == '.') p++;
        if (*p == 'l') p++;
        if (*p == 'f' || *p == 'e' || *p == 'g' || *p == 'F' || *p == 'E' || *p == 'G') {
            double v = va_arg(ap, double);
            /* Quantize to 1e-6 to match DATA_PRINTF_MODIFIER while staying pure arithmetic. */
            int64_t q = (int64_t)(v * 1000000.0 + (v >= 0.0 ? 0.5 : -0.5));
            pb_mix_bytes((const uint8_t *)&q, sizeof(q));
        } else if (*p == 'd' || *p == 'i' || *p == 'u') {
            int v = va_arg(ap, int);
            pb_mix_bytes((const uint8_t *)&v, sizeof(v));
        } else if (*p == 's') {
            const char *s = va_arg(ap, const char *);
            if (s) pb_mix_bytes((const uint8_t *)s, strlen(s));
        }
    }
    va_end(ap);
    return 0;
}

void *polybench_alloc_data(unsigned long long int n, int elt_size) {
    size_t sz = (size_t)n * (size_t)elt_size;
    void *p = calloc(1, sz ? sz : 1);
    return p;
}

void polybench_free_data(void *ptr) {
    free(ptr);
}

void polybench_flush_cache(void) {}
void polybench_prepare_instruments(void) {}
void polybench_timer_start(void) {}
void polybench_timer_stop(void) {}
void polybench_timer_print(void) {}

extern int polybench_orig_main(int argc, char **argv);

__attribute__((export_name("main")))
int32_t wasm_main(void) {
    pb_hash_reset();
    char *argv[2] = { "polybench", NULL };
    polybench_orig_main(1, argv);
    return pb_hash_finish();
}
