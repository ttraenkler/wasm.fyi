"""
JavaScript programs compiled to WasmGC by js2wasm (feature `gc`, 6 workloads).

Each one runs the same algorithm as an AssemblyScript or MoonBit workload in the
Wasm 1.0 corpus (`counterpart`) and must return the same checksum. js2wasm keeps
JavaScript semantics (numbers are doubles, objects live on the GC heap), so the
modules need WasmGC and exception handling and cannot join the MVP corpus.
The only non-JavaScript part is suites/js2/run-i32.wat, which converts the f64
result of `run` to the i32 this suite expects.
"""
import os

JS2_VERSION = "0.71.0"
JS2_COMMIT = "97c609c97b76f72659765af0a9e8551260c9cabf"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js2")

JUSTFILE_TEMPLATE = """\
# Standalone js2wasm build & verification for feature-perf/{fid}/{cid}
set quiet

# Checkout of https://github.com/loopdive/js2 at @JS2_COMMIT@
js2 := env("JS2_ROOT", env("HOME") / ".cache/wasmfyi/js2")
features := "--enable-gc --enable-reference-types --enable-exception-handling --enable-tail-call --enable-nontrapping-float-to-int --enable-sign-ext --enable-multivalue --enable-bulk-memory --enable-mutable-globals"

install:
    test -d "{{{{js2}}}}" || git clone https://github.com/loopdive/js2 "{{{{js2}}}}"
    git -C "{{{{js2}}}}" checkout @JS2_COMMIT@
    cd "{{{{js2}}}}" && pnpm install --frozen-lockfile

build:
    #!/usr/bin/env bash
    set -euo pipefail
    export PATH="{{{{js2}}}}/node_modules/.bin:$PATH" # tsx, wasm-opt, wasm-merge
    OUT=$(mktemp -d)
    trap 'rm -rf "$OUT"' EXIT
    tsx "{{{{js2}}}}/src/cli.ts" main.js --target standalone -O3 --no-wat --no-dts -o "$OUT"
    wasm-tools parse ../../suites/js2/run-i32.wat -o "$OUT/run.wasm"
    wasm-merge "$OUT/run.wasm" run "$OUT/main.wasm" js --rename-export-conflicts {{{{features}}}} -o out.wasm
    wasm-tools validate --features={vfeats} out.wasm

test: build
    @echo "OK: feature-perf/{fid}/{cid}"

clean:
    rm -f out.wasm
""".replace("@JS2_COMMIT@", JS2_COMMIT)


def workload(case, name, counterpart, expected, description, spec_ops):
    with open(os.path.join(SRC, f"{case}.js")) as f:
        source = f.read()
    return {
        "feature": "gc",
        "case": case,
        "name": name,
        "kind": "real-world-kernel",
        "description": f"{description} Same algorithm and checksum as {counterpart}.",
        "language": "JavaScript",
        "compiler": f"js2wasm {JS2_VERSION} ({JS2_COMMIT[:10]}) --target standalone -O3",
        "validate_features": "gc",
        "spec_ops": spec_ops,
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
        ["array.get", "array.set"],
    ),
    workload(
        "js2-expr-eval",
        "Expression Parser & Evaluator (js2wasm)",
        "text/moonbit-expr-eval",
        "1504306117",
        "Recursive-descent parser that allocates a class-based AST for arithmetic expressions and evaluates it.",
        ["struct.new", "struct.get", "struct.set"],
    ),
    workload(
        "js2-lz77-codec",
        "LZ77 Codec (js2wasm)",
        "compression/as-lz77-codec",
        "699252029",
        "LZ77 sliding-window compression and decompression of a JSON document.",
        ["array.get", "array.set"],
    ),
    workload(
        "js2-nbody-sim",
        "5-Body Simulation (js2wasm)",
        "compute/moonbit-nbody-sim",
        "169071265",
        "25,000 steps of a 5-body orbital simulation over plain number arrays.",
        ["array.get", "array.set"],
    ),
    workload(
        "js2-raytracer",
        "Sphere Raytracer (js2wasm)",
        "graphics/moonbit-raytracer",
        "1368594",
        "Renders a 64x64 multi-sphere scene with recursive reflections.",
        ["array.get"],
    ),
    workload(
        "js2-sha256-merkle",
        "SHA-256 Merkle Tree (js2wasm)",
        "crypto/as-sha256-merkle",
        "1125811324",
        "Computes a 256-leaf SHA-256 Merkle root six times over typed arrays.",
        ["array.get", "array.set"],
    ),
]
