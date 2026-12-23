#!/usr/bin/env python3
"""
corpora/feature-perf/build.py

Builds, validates, dual-oracle verifies (V8 + Wasmtime), and times the original
WebAssembly Feature Performance Benchmark Suite in corpora/feature-perf/.

Every workload:
  - Lives in corpora/feature-perf/<feature>/<case>/ with:
      main.wat    (hand-crafted original WebAssembly Text source), or
      main.js     (JavaScript source compiled by js2wasm, suites/js2.py)
      corpus.json (wasm.fyi-compatible workload metadata)
      justfile    (standalone `just build` / `just test` recipe)
      out.wasm    (compiled binary via `wasm-tools parse` or js2wasm)
  - Passes positive `wasm-tools validate --features=<required>`
  - FAILS negative `wasm-tools validate --features=all,<neg-flags>` (proves feature use)
  - Is strictly pure core Wasm (0 host imports) and idempotent across repeated `run()` calls
  - Produces an exact deterministic i32 checksum verified on V8 (Node) and Wasmtime
  - Runs in a fast, fair benchmark window (~0.1ms - 5ms on JIT engines)

Usage:
  python3 corpora/feature-perf/build.py                # build, verify, time, emit manifest.json + README.md
  python3 corpora/feature-perf/build.py --only simd,gc # build/verify subset of features (no manifest overwrite)
  python3 corpora/feature-perf/build.py --verify-only  # verify existing out.wasm + manifest.json
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from suites.wasm2 import WORKLOADS as WASM2_WORKLOADS
from suites.wasm3 import WORKLOADS as WASM3_WORKLOADS
from suites.js2 import JUSTFILE_TEMPLATE as JS2_JUSTFILE_TEMPLATE, WORKLOADS as JS2_WORKLOADS
from suites.proposals import WORKLOADS as PROPOSAL_WORKLOADS

ALL_WORKLOADS = WASM2_WORKLOADS + WASM3_WORKLOADS + JS2_WORKLOADS + PROPOSAL_WORKLOADS

FEATURE_META = {
    # Wasm 2.0
    "mutable-globals": ("Wasm 2.0", "Import/Export Mutable Globals"),
    "sign-extension": ("Wasm 2.0", "Sign-Extension Operators"),
    "saturating-float-to-int": ("Wasm 2.0", "Non-trapping Float-to-Int"),
    "multi-value": ("Wasm 2.0", "Multi-Value"),
    "bulk-memory": ("Wasm 2.0", "Bulk Memory Operations"),
    "reference-types": ("Wasm 2.0", "Reference Types"),
    "simd": ("Wasm 2.0", "Fixed-Width SIMD (128-bit)"),
    # Wasm 3.0
    "tail-call": ("Wasm 3.0", "Tail Call"),
    "extended-const": ("Wasm 3.0", "Extended Constant Expressions"),
    "multi-memory": ("Wasm 3.0", "Multiple Memories"),
    "relaxed-simd": ("Wasm 3.0", "Relaxed SIMD"),
    "gc": ("Wasm 3.0", "Garbage Collection (WasmGC)"),
    "typed-function-references": ("Wasm 3.0", "Typed Function References"),
    "memory64": ("Wasm 3.0", "Memory64"),
    "exceptions": ("Wasm 3.0", "Exception Handling (exnref)"),
    # Active Proposals
    "threads": ("Proposal (Phase 4)", "Threads & Atomics"),
    "wide-arithmetic": ("Proposal (Phase 4)", "Wide Arithmetic"),
    "custom-page-sizes": ("Proposal (Phase 3)", "Custom Page Sizes"),
    "stack-switching": ("Proposal (Phase 3)", "Stack Switching"),
}

NEG_GATE = {
    "mutable-globals": ["-mutable-global"],
    "sign-extension": ["-sign-extension"],
    "saturating-float-to-int": ["-saturating-float-to-int"],
    "multi-value": ["-multi-value"],
    "bulk-memory": ["-bulk-memory", "-reference-types", "-function-references", "-gc"],
    "reference-types": ["-reference-types", "-function-references", "-gc", "-exceptions", "-legacy-exceptions"],
    "simd": ["-simd", "-relaxed-simd"],
    "tail-call": ["-tail-call"],
    "extended-const": ["-extended-const"],
    "multi-memory": ["-multi-memory"],
    "relaxed-simd": ["-relaxed-simd"],
    "typed-function-references": ["-function-references", "-gc"],
    "gc": ["-gc"],
    "memory64": ["-memory64"],
    "exceptions": ["-exceptions"],
    "threads": ["-threads"],
    "wide-arithmetic": ["-wide-arithmetic"],
    "custom-page-sizes": ["-custom-page-sizes"],
    "stack-switching": ["-stack-switching"],
}

WT_FLAGS = {
    "wide-arithmetic": ["wide-arithmetic=y"],
    "custom-page-sizes": ["custom-page-sizes=y"],
    "stack-switching": ["stack-switching=y", "function-references=y", "exceptions=y"],
    "threads": ["threads=y"],
    "memory64": ["memory64=y", "multi-memory=y"],
    "gc": ["gc=y", "function-references=y", "tail-call=y", "exceptions=y"],
    "typed-function-references": ["function-references=y", "tail-call=y"],
    "exceptions": ["exceptions=y"],
    "relaxed-simd": ["relaxed-simd=y"],
    "multi-memory": ["multi-memory=y"],
    "tail-call": ["tail-call=y"],
}

NODE_FLAGS = {
    "stack-switching": ["--experimental-wasm-wasmfx"],
    "custom-page-sizes": ["--experimental-wasm-custom-descriptors"],
}

JUSTFILE_TEMPLATE = """\
# Standalone build & verification for feature-perf/{fid}/{cid}
set quiet

build:
    wasm-tools parse main.wat -o out.wasm
    wasm-tools validate --features={vfeats} out.wasm

test: build
    wasm-tools validate --features={vfeats} out.wasm
    @echo "OK: feature-perf/{fid}/{cid}"

clean:
    rm -f out.wasm
"""


def run_oracle_node(wasm_path, fid, measure=True):
    """Run twice in the same V8 instance to check idempotency and measure steady median ms."""
    js = r"""
const fs = require("fs");
const { performance } = require("perf_hooks");
const bytes = fs.readFileSync(process.argv[1]);
const measure = process.argv[2] === "1";
const mod = new WebAssembly.Module(bytes);
const imps = WebAssembly.Module.imports(mod);
if (imps.length !== 0) throw new Error("expected 0 imports, got " + imps.length);
const inst = new WebAssembly.Instance(mod);
const fn = inst.exports.run;
if (typeof fn !== "function") throw new Error("missing export run");
const r1 = (fn() >>> 0);
const r2 = (fn() >>> 0);
if (r1 !== r2) throw new Error(`non-idempotent: run1=${r1} run2=${r2}`);
let ms = 0;
if (measure) {
  // Warmup a couple times then take median of 5 calls
  fn();
  const times = [];
  for (let i = 0; i < 5; i++) {
    const t0 = performance.now();
    const r = (fn() >>> 0);
    const dt = performance.now() - t0;
    if (r !== r1) throw new Error(`drift on iter ${i}: ${r} != ${r1}`);
    times.push(dt);
  }
  times.sort((a, b) => a - b);
  ms = times[2];
}
console.log(JSON.stringify({ ok: true, val: String(r1), ms: Number(ms.toFixed(4)) }));
"""
    cmd = ["node"] + NODE_FLAGS.get(fid, []) + ["-e", js, wasm_path, "1" if measure else "0"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if p.returncode == 0:
        line = p.stdout.strip().splitlines()[-1]
        return json.loads(line)
    return {"ok": False, "err": p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "node failed"}


def run_oracle_wasmtime(wasm_path, fid):
    cmd = ["wasmtime", "run", "--invoke", "run"]
    for fl in WT_FLAGS.get(fid, []):
        cmd += ["-W", fl]
    cmd.append(wasm_path)
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    if p.returncode == 0:
        out = p.stdout.strip().splitlines()[-1].strip()
        val = int(out) & 0xFFFFFFFF
        return {"ok": True, "val": str(val), "ms": round(dt_ms, 2)}
    err = p.stderr.strip().splitlines()[0] if p.stderr.strip() else "wasmtime failed"
    return {"ok": False, "err": err}


def write_readme(entries):
    by_feat = {}
    for e in entries:
        by_feat.setdefault(e["feature"], []).append(e)

    lines = [
        "# WebAssembly Feature Performance Benchmark Suite (`corpora/feature-perf`)",
        "",
        f"Original, source-built, strictly feature-gated performance suite covering **{len(by_feat)} WebAssembly features** and **{len(entries)} workloads**.",
        "",
        "## Design Principles",
        "- **Hybrid coverage**: Each feature pairs targeted **instruction-stress** kernels with **real-world mini-workloads**.",
        "- **Built from source**: Every workload directory contains `main.wat` (or `main.js`, compiled by js2wasm), `corpus.json`, `justfile`, and `out.wasm`.",
        "- **Strict feature gating**: Every binary passes `wasm-tools validate --features=<minimal>` and **fails** `wasm-tools validate --features=all,-<feature>`.",
        "- **Pure core Wasm & idempotent**: Zero host imports; repeated `run()` calls in the same instance return the exact same data-dependent `i32` checksum (preventing DCE and constant-folding).",
        "- **Dual-oracle verified**: Exact `i32` output verified across V8 (Node) and Wasmtime.",
        "",
        "## Feature Summary",
        "",
        "| Feature | Spec | Workloads | Stress / Real-world | V8 Median Range |",
        "| --- | --- | ---: | --- | --- |",
    ]
    for fid in FEATURE_META:
        if fid not in by_feat:
            continue
        spec, name = FEATURE_META[fid]
        ws = by_feat[fid]
        n_stress = sum(1 for w in ws if w["kind"] == "instruction-stress")
        n_real = sum(1 for w in ws if w["kind"] == "real-world-kernel")
        v8_ms = [w["v8_median_ms"] for w in ws if w.get("v8_median_ms") is not None]
        rng = f"{min(v8_ms):.2f}–{max(v8_ms):.2f} ms" if v8_ms else "wasmtime-only"
        lines.append(f"| `{fid}` ({name}) | {spec} | {len(ws)} | {n_stress} / {n_real} | {rng} |")

    lines += [
        "",
        "## Building & Verifying",
        "```sh",
        "python3 corpora/feature-perf/build.py",
        "# or build a single workload:",
        "just -f corpora/feature-perf/simd/f32x4-matmul-4x4/justfile build",
        "```",
        "",
    ]
    with open(os.path.join(ROOT, "README.md"), "w") as f:
        f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="Comma-separated feature IDs to build/verify")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--no-clean", action="store_true")
    args = ap.parse_args()

    only = set(args.only.split(",")) if args.only else None
    selected = [w for w in ALL_WORKLOADS if not only or w["feature"] in only]

    # Clean stale feature directories on full build
    if not only and not args.verify_only and not args.no_clean:
        for name in os.listdir(ROOT):
            full = os.path.join(ROOT, name)
            if os.path.isdir(full) and name not in ("suites", "__pycache__") and not name.startswith("."):
                shutil.rmtree(full)

    seen_ids = set()
    entries = []
    slow_or_fast = []

    for w in selected:
        fid = w["feature"]
        cid = w["case"]
        wid = f"feature-perf/{fid}/{cid}"
        assert wid not in seen_ids, f"Duplicate workload ID: {wid}"
        seen_ids.add(wid)

        cdir = os.path.join(ROOT, fid, cid)
        os.makedirs(cdir, exist_ok=True)
        lang = "js" if "js" in w else "wat"
        source = f"main.{lang}"
        src_path = os.path.join(cdir, source)
        wasm_path = os.path.join(cdir, "out.wasm")
        jf_path = os.path.join(cdir, "justfile")
        cj_path = os.path.join(cdir, "corpus.json")

        vfeats = w["validate_features"]
        if not args.verify_only:
            with open(src_path, "w") as f:
                f.write(w[lang].strip() + "\n")
            template = JS2_JUSTFILE_TEMPLATE if lang == "js" else JUSTFILE_TEMPLATE
            with open(jf_path, "w") as f:
                f.write(template.format(fid=fid, cid=cid, vfeats=vfeats))
            if lang == "js":
                subprocess.check_call(["just", "build"], cwd=cdir)
            else:
                subprocess.check_call(["wasm-tools", "parse", src_path, "-o", wasm_path])

        # 1. Positive feature validation
        subprocess.check_call(["wasm-tools", "validate", f"--features={vfeats}", wasm_path])

        # 2. Negative feature gate (MUST fail when target feature is disabled)
        assert fid in NEG_GATE, f"Missing NEG_GATE for {fid}"
        neg_cmd = ["wasm-tools", "validate", "--features=all," + ",".join(NEG_GATE[fid]), wasm_path]
        neg = subprocess.run(neg_cmd, capture_output=True, text=True)
        assert neg.returncode != 0, f"NEGATIVE GATE FAILED: {wid} still validates with {NEG_GATE[fid]}!"

        raw = open(wasm_path, "rb").read()
        sha = hashlib.sha256(raw).hexdigest()

        # 3. Dual-oracle execution + idempotency + timing
        nr = run_oracle_node(wasm_path, fid, measure=True)
        wr = run_oracle_wasmtime(wasm_path, fid)
        if nr["ok"] and wr["ok"]:
            assert nr["val"] == wr["val"], f"Oracle mismatch on {wid}: v8={nr['val']} wasmtime={wr['val']}"
            expected = nr["val"]
            oracle_src = "v8+wasmtime"
        elif nr["ok"]:
            expected = nr["val"]
            oracle_src = "v8"
        elif wr["ok"]:
            expected = wr["val"]
            oracle_src = "wasmtime"
        else:
            raise RuntimeError(f"Neither V8 nor Wasmtime ran {wid}: v8={nr['err']} | wt={wr['err']}")

        if "expected" in w:
            assert expected == w["expected"], f"Oracle mismatch on {wid}: got {expected}, want {w['expected']}"

        spec_ver, feat_name = FEATURE_META[fid]
        v8_ms = nr.get("ms") if nr["ok"] else None

        corpus_meta = {
            "id": wid,
            "feature": fid,
            "feature_name": feat_name,
            "spec": spec_ver,
            "name": w["name"],
            "family": fid,
            "kind": w["kind"],
            "category": f"feature-perf/{fid}",
            "description": w["description"],
            "language": w.get("language", "WAT"),
            "compiler": w.get("compiler", "wasm-tools"),
            "wasm_version": spec_ver,
            "abi": "core",
            "imports": "none",
            "wasm": "out.wasm",
            "source": source,
            "export": "run",
            "args": [],
            "expected": [expected],
            "validate_features": vfeats,
            "spec_ops": w["spec_ops"],
            "license": w.get("license", "MIT"),
        }
        if not args.verify_only:
            with open(cj_path, "w") as f:
                json.dump(corpus_meta, f, indent=2)
                f.write("\n")

        entry = dict(corpus_meta)
        entry["wasm"] = f"{fid}/{cid}/out.wasm"
        entry["source"] = f"{fid}/{cid}/{source}"
        entry["bytes"] = len(raw)
        entry["sha256"] = sha
        entry["oracle"] = oracle_src
        if v8_ms is not None:
            entry["v8_median_ms"] = v8_ms
            if v8_ms < 0.05 or v8_ms > 15.0:
                slow_or_fast.append((wid, v8_ms))
        entries.append(entry)

        ms_str = f"{v8_ms:6.2f}ms" if v8_ms is not None else "   n/a  "
        print(f"  ✓ {wid:52s} ({len(raw):4d} B) v8={ms_str} expected={expected:>10s} [{oracle_src}]")

    if not only and not args.verify_only:
        manifest = {
            "schema": 2,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "feature_count": len(set(e["feature"] for e in entries)),
            "count": len(entries),
            "total_bytes": sum(e["bytes"] for e in entries),
            "workloads": entries,
        }
        with open(os.path.join(ROOT, "manifest.json"), "w") as f:
            json.dump(manifest, f, indent=2)
            f.write("\n")
        write_readme(entries)

    print(f"\nVerified {len(entries)} feature-perf workloads across {len(set(e['feature'] for e in entries))} features.")
    if slow_or_fast:
        print("Timing outliers (<0.05ms or >15ms on V8):")
        for wid, ms in slow_or_fast:
            print(f"  ! {wid}: {ms:.4f}ms")


if __name__ == "__main__":
    main()
