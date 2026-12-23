# WebAssembly Feature Performance Benchmark Suite (`corpora/feature-perf`)

Original, source-built, strictly feature-gated performance suite covering **19 WebAssembly features** and **107 workloads**.

## Design Principles
- **Hybrid coverage**: Each feature pairs targeted **instruction-stress** kernels with **real-world mini-workloads**.
- **Built from source**: Every workload directory contains `main.wat` (or `main.js`, compiled by js2wasm), `corpus.json`, `justfile`, and `out.wasm`.
- **Strict feature gating**: Every binary passes `wasm-tools validate --features=<minimal>` and **fails** `wasm-tools validate --features=all,-<feature>`.
- **Pure core Wasm & idempotent**: Zero host imports; repeated `run()` calls in the same instance return the exact same data-dependent `i32` checksum (preventing DCE and constant-folding).
- **Dual-oracle verified**: Exact `i32` output verified across V8 (Node) and Wasmtime.

## Feature Summary

| Feature | Spec | Workloads | Stress / Real-world | V8 Median Range |
| --- | --- | ---: | --- | --- |
| `mutable-globals` (Import/Export Mutable Globals) | Wasm 2.0 | 4 | 1 / 3 | 0.16–1.64 ms |
| `sign-extension` (Sign-Extension Operators) | Wasm 2.0 | 4 | 2 / 2 | 0.13–0.47 ms |
| `saturating-float-to-int` (Non-trapping Float-to-Int) | Wasm 2.0 | 4 | 2 / 2 | 0.28–0.50 ms |
| `multi-value` (Multi-Value) | Wasm 2.0 | 5 | 2 / 3 | 0.11–1.45 ms |
| `bulk-memory` (Bulk Memory Operations) | Wasm 2.0 | 6 | 4 / 2 | 0.17–1.81 ms |
| `reference-types` (Reference Types) | Wasm 2.0 | 5 | 3 / 2 | 0.20–2.02 ms |
| `simd` (Fixed-Width SIMD (128-bit)) | Wasm 2.0 | 12 | 2 / 10 | 0.05–0.53 ms |
| `tail-call` (Tail Call) | Wasm 3.0 | 5 | 2 / 3 | 0.10–0.27 ms |
| `extended-const` (Extended Constant Expressions) | Wasm 3.0 | 3 | 1 / 2 | 0.13–0.23 ms |
| `multi-memory` (Multiple Memories) | Wasm 3.0 | 5 | 2 / 3 | 0.17–0.29 ms |
| `relaxed-simd` (Relaxed SIMD) | Wasm 3.0 | 6 | 1 / 5 | 0.08–0.17 ms |
| `gc` (Garbage Collection (WasmGC)) | Wasm 3.0 | 16 | 3 / 13 | 0.10–88.30 ms |
| `typed-function-references` (Typed Function References) | Wasm 3.0 | 5 | 2 / 3 | 0.12–0.28 ms |
| `memory64` (Memory64) | Wasm 3.0 | 6 | 4 / 2 | 0.10–0.48 ms |
| `exceptions` (Exception Handling (exnref)) | Wasm 3.0 | 5 | 2 / 3 | 0.25–2.64 ms |
| `threads` (Threads & Atomics) | Proposal (Phase 4) | 5 | 2 / 3 | 0.12–0.26 ms |
| `wide-arithmetic` (Wide Arithmetic) | Proposal (Phase 4) | 4 | 2 / 2 | wasmtime-only |
| `custom-page-sizes` (Custom Page Sizes) | Proposal (Phase 3) | 3 | 1 / 2 | wasmtime-only |
| `stack-switching` (Stack Switching) | Proposal (Phase 3) | 4 | 2 / 2 | 0.38–1.13 ms |

## Building & Verifying
```sh
python3 corpora/feature-perf/build.py
# or build a single workload:
just -f corpora/feature-perf/simd/f32x4-matmul-4x4/justfile build
```
