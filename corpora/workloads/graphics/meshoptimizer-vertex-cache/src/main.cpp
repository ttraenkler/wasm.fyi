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
            verts[j * N + i] = {(float)i, (float)j, std::sin((float)(i + j) * 0.25f)};
    std::vector<unsigned int> idx;
    for (int j = 0; j < N - 1; j++)
        for (int i = 0; i < N - 1; i++) {
            unsigned int v0 = j * N + i, v1 = v0 + 1, v2 = v0 + N, v3 = v2 + 1;
            idx.push_back(v0); idx.push_back(v1); idx.push_back(v2);
            idx.push_back(v1); idx.push_back(v3); idx.push_back(v2);
        }
    std::vector<unsigned int> tmp(idx.size()), dst(idx.size());
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 5; iter++) {
        meshopt_optimizeVertexCache(tmp.data(), idx.data(), idx.size(), verts.size());
        meshopt_optimizeOverdraw(dst.data(), tmp.data(), idx.size(), &verts[0].x, verts.size(), sizeof(Vert), 1.05f);
        for (size_t k = 0; k < dst.size(); k++) { h ^= dst[k]; h *= 16777619u; }
    }
    return (int32_t)(h & 0x7fffffffu);
}
