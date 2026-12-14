#include <stdint.h>
#include "xxhash.h"
static uint8_t buf[32768];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int i = 0; i < 32768; i++) buf[i] = (uint8_t)((i * 73 + 19) & 0xff);
    uint64_t acc = 0;
    for (int iter = 0; iter < 80; iter++) {
        buf[iter * 97 & 32767] ^= (uint8_t)iter;
        acc ^= XXH3_64bits_withSeed(buf, sizeof(buf), (XXH64_hash_t)iter);
    }
    return (int32_t)((acc ^ (acc >> 32)) & 0x7fffffffu);
}
