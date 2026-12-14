#include <stdint.h>
#include <string.h>
#include "md4c-html.h"
static const char MD_DOC[] =
"# WebAssembly Runtime Evaluation\n\n"
"Benchmarking **real libraries** compiled to pure *Wasm 1.0 (MVP)* across `x86-64` and `ARM64`.\n\n"
"## Key Properties\n\n"
"- Deterministic native oracle verification\n"
"- Production-safe sandboxing with guard pages\n"
"- Zero WASI imports and strict IEEE-754 math\n\n"
"| Runtime | Tier | Language | Status |\n"
"| --- | --- | --- | --- |\n"
"| Wasmtime | Cranelift | Rust | Pass |\n"
"| V8 | TurboFan | C++ | Pass |\n"
"| Wago | Railshot | Go | Pass |\n"
"| Wasmi | Interpreter | Rust | Pass |\n\n"
"```c\nint main(void) { return 42; }\n```\n\n"
"> Trust comes from open adapters, public raw samples, and [reproducible corpora](https://wasm.fyi).\n";

static inline uint32_t fnv1a(const void *data, size_t n, uint32_t h) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static void out_cb(const MD_CHAR *text, MD_SIZE size, void *ud) {
    uint32_t *h = (uint32_t *)ud;
    *h = fnv1a(text, size, *h);
}
__attribute__((export_name("main")))
int32_t wasm_main(void) {
    uint32_t h = 2166136261u;
    for (int iter = 0; iter < 80; iter++) {
        if (md_html(MD_DOC, (MD_SIZE)(sizeof(MD_DOC) - 1), out_cb, &h, MD_DIALECT_COMMONMARK, 0) != 0) return -1;
    }
    return (int32_t)(h & 0x7fffffffu);
}
