#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
#include "mapbox/earcut.hpp"
extern "C" __attribute__((export_name("main")))
int32_t wasm_main(void) {
    using Point = std::array<double, 2>;
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 40; iter++) {
        std::vector<std::vector<Point>> poly(2);
        for (int i = 0; i < 48; i++) {
            double a = (double)i * (6.283185307179586 / 48.0);
            double r = 10.0 + 2.5 * std::sin(a * 5.0 + (double)iter * 0.1);
            poly[0].push_back({r * std::cos(a), r * std::sin(a)});
        }
        for (int i = 0; i < 16; i++) {
            double a = -(double)i * (6.283185307179586 / 16.0);
            double r = 3.0 + 0.5 * std::cos(a * 3.0);
            poly[1].push_back({r * std::cos(a), r * std::sin(a)});
        }
        auto indices = mapbox::earcut<uint32_t>(poly);
        for (uint32_t idx : indices) { h ^= idx; h *= 16777619u; }
    }
    return (int32_t)(h & 0x7fffffffu);
}
