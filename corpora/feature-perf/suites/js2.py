"""
JavaScript programs compiled to linear memory by js2wasm (feature `exceptions`, 6 workloads).

Each one runs the same algorithm as an AssemblyScript or MoonBit workload in the
Wasm 1.0 corpus (`counterpart`) and must return the same checksum. The compiler is
an unmerged snapshot (suites/js2/restore-linear.sh). Its modules use exception
handling, multi-value and SIMD, so they cannot join the MVP corpus.
suites/js2/run-i32.wat converts the f64 result of `run` to the i32 this suite expects.
"""
import os

JS2_SNAPSHOT = "f0b69f05cc"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js2")

JUSTFILE_TEMPLATE = """\
# Standalone js2wasm build & verification for feature-perf/{fid}/{cid}
set quiet

suite := "../../suites/js2"
js2 := env("JS2_ROOT", env("HOME") / ".cache/wasmfyi/js2-linear")
features := "--enable-reference-types --enable-exception-handling --enable-nontrapping-float-to-int --enable-sign-ext --enable-multivalue --enable-bulk-memory --enable-mutable-globals --enable-simd"

install:
    {{{{suite}}}}/restore-linear.sh "{{{{js2}}}}"

build:
    #!/usr/bin/env bash
    set -euo pipefail
    export PATH="{{{{js2}}}}/node_modules/.bin:$PATH" # tsx, wasm-opt, wasm-merge
    OUT=$(mktemp -d)
    trap 'rm -rf "$OUT"' EXIT
    tsx {{{{suite}}}}/compile-linear.mjs "{{{{js2}}}}" main.js "$OUT/main.wasm"
    wasm-tools parse {{{{suite}}}}/run-i32.wat -o "$OUT/run.wasm"
    wasm-merge "$OUT/run.wasm" run "$OUT/main.wasm" js --rename-export-conflicts {{{{features}}}} -o out.wasm
    wasm-tools validate --features={vfeats} out.wasm

test: build
    @echo "OK: feature-perf/{fid}/{cid}"

clean:
    rm -f out.wasm
"""


def workload(case, name, counterpart, expected, description):
    with open(os.path.join(SRC, f"{case}.js")) as f:
        source = f.read()
    return {
        "feature": "exceptions",
        "case": case,
        "name": name,
        "kind": "real-world-kernel",
        "description": f"{description} Same algorithm and checksum as {counterpart}.",
        "language": "JavaScript",
        "compiler": f"js2wasm linear-memory snapshot ({JS2_SNAPSHOT}) + wasm-opt -O4",
        "validate_features": "exceptions",
        "spec_ops": ["throw", "try_table"],
        "license": "Apache-2.0",  # as declared by the counterparts these programs are ported from
        "expected": expected,
        "js": source,
    }


WORKLOADS = [
    workload(
        "js2-btree-index",
        "B-Tree Index (js2wasm)",
        "engines/as-btree-index",
        "893033925",
        "Inserts and looks up 4,096 keys, four times over, in a B-tree stored in typed arrays.",
    ),
    workload(
        "js2-expr-eval",
        "Expression Parser & Evaluator (js2wasm)",
        "text/moonbit-expr-eval",
        "1504306117",
        "Recursive-descent parser that builds a tree of plain objects for arithmetic expressions and evaluates it.",
    ),
    workload(
        "js2-lz77-codec",
        "LZ77 Codec (js2wasm)",
        "compression/as-lz77-codec",
        "699252029",
        "LZ77 sliding-window compression and decompression of a JSON document.",
    ),
    workload(
        "js2-nbody-sim",
        "5-Body Simulation (js2wasm)",
        "compute/moonbit-nbody-sim",
        "169071265",
        "25,000 steps of a 5-body orbital simulation over plain number arrays.",
    ),
    workload(
        "js2-raytracer",
        "Sphere Raytracer (js2wasm)",
        "graphics/moonbit-raytracer",
        "1368594",
        "Renders a 64x64 multi-sphere scene with recursive reflections.",
    ),
    workload(
        "js2-sha256-merkle",
        "SHA-256 Merkle Tree (js2wasm)",
        "crypto/as-sha256-merkle",
        "1125811324",
        "Computes a 256-leaf SHA-256 Merkle root six times over typed arrays.",
    ),
]
