#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
export WAGO_GC_PROFILE="${WAGO_GC_PROFILE:-sluice}"
for arg in "$@"; do
  if [ "$arg" = "--backend=tinygo" ]; then
    exec "$DIR/bin/wasmfyi-wago-tinygo" "$@"
  fi
done
GOMAXPROCS="${GOMAXPROCS:-1}" exec "$DIR/bin/wasmfyi-wago" "$@"
