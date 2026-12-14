#include <stdint.h>
#include "monocypher.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint8_t seed[32], sk[64], pk[32], sig[64], msg[128];
    for (int i = 0; i < 32; i++) seed[i] = (uint8_t)(i * 5 + 9);
    for (int i = 0; i < 128; i++) msg[i] = (uint8_t)(i ^ 0x5a);
    crypto_eddsa_key_pair(sk, pk, seed);
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 6; iter++) {
        msg[0] = (uint8_t)iter;
        crypto_eddsa_sign(sig, sk, msg, sizeof(msg));
        if (crypto_eddsa_check(sig, pk, msg, sizeof(msg)) != 0) return -1;
        h = fnv1a(sig, 64, h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
