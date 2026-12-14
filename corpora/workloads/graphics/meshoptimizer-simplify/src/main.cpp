#include <cmath>
#include <cstdint>
#include <vector>
#include "meshoptimizer.h"
struct Vert { float x, y, z; };
extern "C" __attribute__((export_name("main")))
int32_t wasm_main(void) {
    const int N = 24;
    std::vector<Vert> verts(N * N);
    for (int j = 0; j < N; j++)
        for (int i = 0; i < N; i++)
            verts[j * N + i] = {(float)i, (float)j, std::sin((float)i * 0.3f) * std::cos((float)j * 0.3f)};
    std::vector<unsigned int> idx;
    idx.reserve((N - 1) * (N - 1) * 6);
    for (int j = 0; j < N - 1; j++)
        for (int i = 0; i < N - 1; i++) {
            unsigned int v0 = j * N + i, v1 = v0 + 1, v2 = v0 + N, v3 = v2 + 1;
            idx.push_back(v0); idx.push_back(v1); idx.push_back(v2);
            idx.push_back(v1); idx.push_back(v3); idx.push_back(v2);
        }
    std::vector<unsigned int> dst(idx.size());
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 4; iter++) {
        size_t out_n = meshopt_simplify(dst.data(), idx.data(), idx.size(), &verts[0].x, verts.size(), sizeof(Vert), idx.size() / 4, 0.05f);
        h ^= (uint32_t)out_n; h *= 16777619u;
        for (size_t k = 0; k < out_n; k++) { h ^= dst[k]; h *= 16777619u; }
    }
    return (int32_t)(h & 0x7fffffffu);
}
