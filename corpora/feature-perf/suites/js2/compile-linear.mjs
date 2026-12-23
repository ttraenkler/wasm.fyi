// Usage: tsx compile-linear.mjs <js2 checkout> <input.js> <output.wasm>
import { readFileSync, writeFileSync } from "node:fs";
import { basename, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [js2, input, output] = process.argv.slice(2);
const load = (file) => import(pathToFileURL(resolve(js2, ".tmp/linear/src", file)).href);
const { compileMulti, requiredPreparedAbortBodies } = await load("test262/test262-prepared-entry.ts");
const { optimizeBinaryAsync } = await load("optimize.ts");

const entry = basename(input);
const result = await compileMulti({ [entry]: readFileSync(input, "utf8") }, entry, {
  backend: "linear",
  target: "linear",
  allowJs: true,
  optimize: false,
  skipSemanticDiagnostics: true,
  wholeProgram: { kind: "prepared-program-required", version: 1 },
});
if (!result.success) throw new Error(result.errors.map((e) => e.message).join("\n"));
// A function the compiler could not translate would trap at run time.
const aborts = requiredPreparedAbortBodies(result) ?? [];
if (aborts.length > 0) throw new Error(aborts.map((a) => `${a.name}: ${a.detail}`).join("\n"));
const optimized = await optimizeBinaryAsync(result.binary, { level: 4, passes: 2 });
if (!optimized.optimized) throw new Error(optimized.warning);
writeFileSync(output, optimized.binary);
