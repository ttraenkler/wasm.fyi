#include <stdint.h>
#include <string.h>
#include "monocypher.h"
static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t pt[4096], ct[4096], dec[4096];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint8_t key[32], nonce[24], mac[16];
    for (int i = 0; i < 32; i++) key[i] = (uint8_t)(i * 7 + 3);
    for (int i = 0; i < 24; i++) nonce[i] = (uint8_t)(i * 11 + 5);
    for (int i = 0; i < 4096; i++) pt[i] = (uint8_t)(i * 31 + 17);
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 40; iter++) {
        nonce[0] = (uint8_t)iter;
        crypto_aead_lock(ct, mac, key, nonce, NULL, 0, pt, sizeof(pt));
        if (crypto_aead_unlock(dec, mac, key, nonce, NULL, 0, ct, sizeof(ct)) != 0) return -1;
        h = fnv1a(mac, sizeof(mac), h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
