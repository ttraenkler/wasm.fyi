# `engines/`

Each WebAssembly runtime lives in `engines/<engine-name>/` with three cleanly separated pieces:

```text
engines/
  features-catalog.json        # Canonical feature list cross-referenced with webassembly.org/features
  engine.schema.json           # JSON Schema for engine.json
  features.schema.json         # JSON Schema for features.json
  <engine-name>/
    engine.json                # Runtime metadata, backends, platforms, license, repository, notes
    features.json              # Self-declared proposal/feature support
    adapter/                   # Local NDJSON-over-stdio adapter source, build & run scripts
      adapter.json             # Build/run execution contract
      ...
```

## Declaring Feature Support (`features.json`)

Every feature ID from `engines/features-catalog.json` can declare one of:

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
