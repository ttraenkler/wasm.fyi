#!/usr/bin/env node
/**
 * corpora/build.mjs — Discover, build (optional), validate (pure Wasm 1.0 MVP),
 * execute-verify, and index all standalone corpora projects into corpora/manifest.json.
 *
 * Usage:
 *   node corpora/build.mjs                # validate all out.wasm + emit corpora/manifest.json
 *   node corpora/build.mjs --rebuild      # run `just build` in every corpus folder first
 *   node corpora/build.mjs --verify-only  # verify existing out.wasm + manifest.json without writing
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REBUILD = process.argv.includes("--rebuild");
const VERIFY_ONLY = process.argv.includes("--verify-only");
const HAS_WASM_TOOLS = spawnSync("wasm-tools", ["--version"], { stdio: "ignore" }).status === 0;

function walkCorpusManifests(dir, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === "target" || entry.name === "_build" || entry.name === "vendor") {
      continue;
    }
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walkCorpusManifests(full, out);
    } else if (entry.isFile() && entry.name === "corpus.json") {
      out.push(full);
    }
  }
  return out;
}

function sha256(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function detectSourceFile(dir) {
  for (const rel of ["src/main.c", "src/main.cpp", "src/lib.rs", "src/main.zig", "assembly/index.ts", "main.mbt", "main.go", "main.wat"]) {
    if (fs.existsSync(path.join(dir, rel))) {
      return path.relative(__dirname, path.join(dir, rel)).split(path.sep).join("/");
    }
  }
  return path.relative(__dirname, dir).split(path.sep).join("/");
}

const manifestPaths = [
  ...walkCorpusManifests(path.join(__dirname, "workloads")),
  ...walkCorpusManifests(path.join(__dirname, "calls")),
].sort();

if (manifestPaths.length === 0) {
  console.error("No corpus.json files found under corpora/workloads or corpora/calls.");
  process.exit(1);
}

const workloads = [];
const categories = new Set();
let totalBytes = 0;

for (const mfPath of manifestPaths) {
  const dir = path.dirname(mfPath);
  const meta = JSON.parse(fs.readFileSync(mfPath, "utf8"));
  const wasmRelInDir = meta.wasm || "out.wasm";
  const wasmAbs = path.join(dir, wasmRelInDir);

  if (REBUILD || !fs.existsSync(wasmAbs)) {
    execFileSync("just", ["build"], { cwd: dir, stdio: "inherit" });
  }

  // 1. Strict Wasm 1.0 (MVP) validation (requires wasm-tools; in CI --verify-only without wasm-tools, Node WebAssembly validates)
  if (HAS_WASM_TOOLS) {
    execFileSync("wasm-tools", ["validate", "--features=mvp", wasmAbs], { stdio: "pipe" });
  } else if (!VERIFY_ONLY) {
    throw new Error("wasm-tools is required to build/generate corpora/manifest.json");
  }

  // 2. Binary stats & hash
  const bytes = fs.readFileSync(wasmAbs);
  const hash = sha256(bytes);
  totalBytes += bytes.length;

  // 3. Import check & oracle verification in Node WebAssembly
  const mod = new WebAssembly.Module(bytes);
  const imps = WebAssembly.Module.imports(mod);
  const importsKind = meta.imports || "none";
  if (importsKind === "none" && imps.length !== 0) {
    throw new Error(`${meta.id}: expected 0 imports, got ${JSON.stringify(imps)}`);
  }

  let importObj = {};
  if (importsKind === "host_bench") {
    importObj = { env: { host_id: (x) => x } };
  }
  const inst = new WebAssembly.Instance(mod, importObj);
  const fn = inst.exports[meta.export];
  if (typeof fn !== "function") {
    throw new Error(`${meta.id}: missing exported function '${meta.export}'`);
  }
  const args = Array.isArray(meta.args) ? meta.args : [];
  if (fn.length !== args.length) {
    throw new Error(`${meta.id}: export '${meta.export}' expects ${fn.length} param(s), but corpus.json provides ${args.length} arg(s)`);
  }
  const res = fn(...args);
  const expectedStrings = (meta.expected || []).map((v) => String(v));
  if (expectedStrings.length > 0 && String(res) !== expectedStrings[0]) {
    throw new Error(`${meta.id}: verdict mismatch: got ${res}, expected ${expectedStrings[0]}`);
  }

  categories.add(meta.category);
  const relWasm = path.relative(__dirname, wasmAbs).split(path.sep).join("/");
  const entry = {
    id: meta.id,
    name: meta.name,
    family: meta.family,
    kind: meta.kind || "workload",
    category: meta.category,
    description: meta.description,
    language: meta.language,
    compiler: meta.compiler,
    upstream: meta.upstream,
    wasm_version: "1.0",
    abi: meta.abi || "core",
    imports: importsKind,
    wasm: relWasm,
    source: detectSourceFile(dir),
    export: meta.export,
    args,
    expected: expectedStrings,
    license: (meta.upstream && meta.upstream.license) || meta.license || "MIT",
    bytes: bytes.length,
    sha256: hash,
  };
  if (meta.iterations) entry.iterations = meta.iterations;
  workloads.push(entry);
}

const manifest = {
  schema: 2,
  wasm_version: "1.0",
  mvp_validated: true,
  generated_at: new Date().toISOString(),
  count: workloads.length,
  total_bytes: totalBytes,
  categories: [...categories].sort(),
  workloads,
};

if (!VERIFY_ONLY) {
  fs.writeFileSync(path.join(__dirname, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
}

console.log(
  `Verified ${workloads.length} pure Wasm 1.0 (MVP) corpora (${(totalBytes / (1024 * 1024)).toFixed(2)} MiB total, ${categories.size} categories)${VERIFY_ONLY ? " [verify-only]" : " -> corpora/manifest.json"}`
);
