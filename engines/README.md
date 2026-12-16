# `engines/`

Each WebAssembly runtime lives in `engines/<engine-name>/` with clean, data-driven manifests:

```text
engines/
  features-catalog.json        # Canonical feature list cross-referenced with webassembly.org/features
  manifest.schema.json         # JSON Schema for engines/<engine>/manifest.json
  backend.schema.json          # JSON Schema for engines/<engine>/backends/<backend>/backend.json
  <engine-name>/
    manifest.json              # General engine info: metadata, bindings, and "backends": ["./backends/<be>/backend.json"]
    backends/
      <backend-id>/
        backend.json           # Self-contained backend details (name, kind, toolchain, args, platforms, notes, features, interfaces)
        adapter/               # Optional per-backend adapter override (falls back to engines/<engine>/adapter/)
    adapter/                   # Default NDJSON-over-stdio adapter source, build & run scripts
      adapter.json             # Build/run execution contract
      ...
```

## Declaring Feature & Interface Support (`manifest.json` + `backends/<be>/backend.json`)

`manifest.json` holds general engine metadata and links its backends via relative paths (`"backends": ["./backends/go/backend.json", "./backends/tinygo/backend.json"]`). Each `backend.json` declares its own `platforms`, `notes`, core WebAssembly proposals under `"features"`, and system interfaces (`wasi-p1`, `wasi-p2`, `wasi-p3`, `component-model`) under `"interfaces"`, plus an optional `"toolchain"` (`go`, `tinygo`, `gcc`, `clang`, `cc`, etc.). If a backend folder includes an `adapter/` directory (e.g. `engines/wago/backends/tinygo/adapter/`), the CLI automatically uses it instead of the engine's default `engines/<engine>/adapter/`. Every ID from `engines/features-catalog.json` can declare one of:

| Status | Meaning | Optional Fields |
| --- | --- | --- |
| `default` | Enabled by default in stable releases | `since`, `note` |
| `flag` | Implemented behind an explicit CLI/API flag | `flag`, `since`, `note` |
| `plugin` | Provided via an official/optional plugin | `plugin`, `note` |
| `partial` | Subset of the specification implemented | `note`, `tracking` |
| `in-progress` | Actively being implemented | `tracking`, `note` |
| `unsupported` | Not currently supported | `note` |
| `not-planned` | Explicitly out of scope / not planned | `note` |
| `na` | Not applicable to this runtime (e.g. JS-only proposals on non-JS hosts) | `note` |
