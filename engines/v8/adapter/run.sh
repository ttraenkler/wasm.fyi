#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
D8_BIN="${WASMFYI_D8:-}"
if [ -z "$D8_BIN" ]; then
  if [ -x "${DIR}/.d8/d8" ]; then
    D8_BIN="${DIR}/.d8/d8"
  elif [ -x "${HOME}/.jsvu/bin/v8" ]; then
    D8_BIN="${HOME}/.jsvu/bin/v8"
  elif command -v d8 >/dev/null 2>&1; then
    D8_BIN="$(command -v d8)"
  else
    echo '{"ok":false,"status":"unsupported","error":"d8 binary not found (run `wasmfyi adapters build v8` or install via jsvu)"}'
    exit 1
  fi
fi

BACKEND="default"
for arg in "$@"; do
  case "$arg" in
    --backend=*) BACKEND="${arg#--backend=}" ;;
  esac
done

FLAGS=(--wasm-num-compilation-tasks=1 --no-wasm-async-compilation)
case "$BACKEND" in
  liftoff)
    FLAGS+=(--liftoff-only --no-wasm-lazy-compilation)
    ;;
  turbofan)
    FLAGS+=(--no-liftoff --no-wasm-tier-up --no-wasm-lazy-compilation --wasm-inlining --wasm-loop-unrolling)
    ;;
  default|*)
    FLAGS+=(--wasm-inlining --wasm-loop-unrolling)
    ;;
esac

exec "$D8_BIN" "${FLAGS[@]}" "${DIR}/adapter.js" -- "$@"
