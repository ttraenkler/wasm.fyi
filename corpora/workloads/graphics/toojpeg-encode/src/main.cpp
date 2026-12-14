#include <cstdint>
#include <cstddef>
#include "toojpeg.h"
static uint32_t jhash = 2166136261u;
static void jout(unsigned char b) { jhash ^= b; jhash *= 16777619u; }
static unsigned char rgb[64 * 64 * 3];
extern "C" __attribute__((export_name("main")))
int32_t wasm_main(void) {
    for (int y = 0; y < 64; y++)
        for (int x = 0; x < 64; x++) {
            int o = (y * 64 + x) * 3;
            rgb[o] = (unsigned char)(x * 4);
            rgb[o+1] = (unsigned char)(y * 4);
            rgb[o+2] = (unsigned char)((x + y) * 2);
        }
    jhash = 2166136261u;
    for (int iter = 0; iter < 8; iter++) {
        rgb[iter * 3] = (unsigned char)(iter * 23);
        TooJpeg::writeJpeg(jout, rgb, 64, 64, true, 85);
    }
    return (int32_t)(jhash & 0x7fffffffu);
}
