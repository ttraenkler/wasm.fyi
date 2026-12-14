#include <stdint.h>
#include "monocypher.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint8_t sk1[32], pk1[32], sk2[32], pk2[32], sh1[32], sh2[32];
    for (int i = 0; i < 32; i++) { sk1[i] = (uint8_t)(i + 1); sk2[i] = (uint8_t)(i * 3 + 7); }
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 8; iter++) {
        sk1[0] = (uint8_t)(iter + 1);
        crypto_x25519_public_key(pk1, sk1);
        crypto_x25519_public_key(pk2, sk2);
        crypto_x25519(sh1, sk1, pk2);
        crypto_x25519(sh2, sk2, pk1);
        if (crypto_verify32(sh1, sh2) != 0) return -1;
        h = fnv1a(sh1, 32, h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
