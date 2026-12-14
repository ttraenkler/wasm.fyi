#include <stdint.h>
#include "tinyexpr.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static const char *EXPRS[] = {
    "sin(x)*cos(y) + sqrt(x*x + y*y + 1)",
    "(x^2 + 3*y - 1.5) / (abs(x) + 2.0)",
    "exp(-0.1*x) * log(y + 2.0) + atan2(y, x + 1.0)",
    "((x + y) * (x - y) + 4.25) / (1.0 + x*x)"
};
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    double x = 1.0, y = 2.0;
    te_variable vars[] = { {"x", &x}, {"y", &y} };
    te_expr *compiled[4];
    int err = 0;
    for (int k = 0; k < 4; k++) {
        compiled[k] = te_compile(EXPRS[k], vars, 2, &err);
        if (!compiled[k]) return -1 - k;
    }
    double acc = 0.0;
    for (int i = 0; i < 400; i++) {
        x = 0.05 * (double)(i + 1);
        y = 0.03 * (double)((i * 7) % 100 + 1);
        for (int k = 0; k < 4; k++) acc += te_eval(compiled[k]);
    }
    for (int k = 0; k < 4; k++) te_free(compiled[k]);
    int64_t q = (int64_t)(acc * 1000.0);
    return (int32_t)(fnv1a(&q, sizeof(q), 2166136261u) & 0x7fffffffu);
}
