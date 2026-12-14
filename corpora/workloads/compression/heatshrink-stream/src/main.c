#include <stdint.h>
#include <string.h>
#include "heatshrink_encoder.h"
#include "heatshrink_decoder.h"
static const char TWITTER_JSON[] =
"{\"statuses\":["
"{\"created_at\":\"Sun Dec 13 22:14:05 +0000 2026\",\"id\":186741290011223344,"
"\"text\":\"Just benchmarked 150 real WebAssembly 1.0 workloads across 30 runtimes! #wasm #perf #compilers\","
"\"truncated\":false,\"retweet_count\":418,\"favorite_count\":2391,\"lang\":\"en\","
"\"user\":{\"id\":10421,\"name\":\"Wasm Perf Lab\",\"screen_name\":\"wasmfyi\",\"followers_count\":48210,\"verified\":true},"
"\"entities\":{\"hashtags\":[{\"text\":\"wasm\"},{\"text\":\"perf\"},{\"text\":\"compilers\"}],\"urls\":[{\"url\":\"https://wasm.fyi\"}]}},"
"{\"created_at\":\"Sun Dec 13 22:15:19 +0000 2026\",\"id\":186741290011223345,"
"\"text\":\"Zero-WASI pure MVP modules built from yyjson, lz4, Monocypher, SQLite, and PolyBench/C 4.2.1. #webassembly\","
"\"truncated\":false,\"retweet_count\":129,\"favorite_count\":912,\"lang\":\"en\","
"\"user\":{\"id\":20911,\"name\":\"Systems Dev\",\"screen_name\":\"sysdev\",\"followers_count\":19402,\"verified\":false},"
"\"entities\":{\"hashtags\":[{\"text\":\"webassembly\"}],\"urls\":[]}},"
"{\"created_at\":\"Sun Dec 13 22:16:42 +0000 2026\",\"id\":186741290011223346,"
"\"text\":\"RT @wasmfyi: Register allocation and guard pages make a huge difference on ARM64 and x86-64. #jit #aot\","
"\"truncated\":false,\"retweet_count\":87,\"favorite_count\":0,\"lang\":\"en\","
"\"user\":{\"id\":30194,\"name\":\"Compiler Fan\",\"screen_name\":\"ir_opt\",\"followers_count\":5810,\"verified\":false},"
"\"entities\":{\"hashtags\":[{\"text\":\"jit\"},{\"text\":\"aot\"}],\"urls\":[]}},"
"{\"created_at\":\"Sun Dec 13 22:18:03 +0000 2026\",\"id\":186741290011223347,"
"\"text\":\"Comparing yyjson, cJSON, serde_json, std.json, and MoonBit on real timeline serialization. #json #benchmarks\","
"\"truncated\":true,\"retweet_count\":612,\"favorite_count\":4088,\"lang\":\"en\","
"\"user\":{\"id\":44102,\"name\":\"Data Eng\",\"screen_name\":\"dataeng\",\"followers_count\":83120,\"verified\":true},"
"\"entities\":{\"hashtags\":[{\"text\":\"json\"},{\"text\":\"benchmarks\"}],\"urls\":[{\"url\":\"https://stage.wasm.fyi\"}]}}"
"],\"search_metadata\":{\"completed_in\":0.035,\"max_id\":186741290011223347,\"count\":4,\"query\":\"wasm\"}}";

static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static uint8_t cmp[4096], dec[4096];
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint32_t h = 2166136261u;
    size_t in_len = sizeof(TWITTER_JSON) - 1;
    for (int iter = 0; iter < 8; iter++) {
        heatshrink_encoder *enc = heatshrink_encoder_alloc(8, 4);
        size_t sunk = 0, cpos = 0, sz = 0;
        while (sunk < in_len) {
            heatshrink_encoder_sink(enc, (uint8_t *)TWITTER_JSON + sunk, in_len - sunk, &sz);
            sunk += sz;
            while (heatshrink_encoder_poll(enc, cmp + cpos, sizeof(cmp) - cpos, &sz) == HSER_POLL_MORE) cpos += sz;
            cpos += sz;
        }
        while (heatshrink_encoder_finish(enc) == HSER_FINISH_MORE) {
            heatshrink_encoder_poll(enc, cmp + cpos, sizeof(cmp) - cpos, &sz);
            cpos += sz;
        }
        heatshrink_encoder_free(enc);

        heatshrink_decoder *d = heatshrink_decoder_alloc(256, 8, 4);
        size_t dsunk = 0, dpos = 0;
        while (dsunk < cpos) {
            heatshrink_decoder_sink(d, cmp + dsunk, cpos - dsunk, &sz);
            dsunk += sz;
            while (heatshrink_decoder_poll(d, dec + dpos, sizeof(dec) - dpos, &sz) == HSDR_POLL_MORE) dpos += sz;
            dpos += sz;
        }
        while (heatshrink_decoder_finish(d) == HSDR_FINISH_MORE) {
            heatshrink_decoder_poll(d, dec + dpos, sizeof(dec) - dpos, &sz);
            dpos += sz;
        }
        heatshrink_decoder_free(d);
        if (dpos != in_len) return -1;
        h = fnv1a(dec, dpos, h);
    }
    return (int32_t)(h & 0x7fffffffu);
}
