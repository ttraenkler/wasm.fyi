#!/usr/bin/env bash
set -euo pipefail
JSC_BIN="${WASMFYI_JSC:-}"
if [ -z "$JSC_BIN" ]; then
  if command -v jsc >/dev/null 2>&1; then
    JSC_BIN="$(command -v jsc)"
  elif [ -x "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc" ]; then
    JSC_BIN="/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
  else
    echo '{"ok":false,"status":"unsupported","error":"jsc binary not found"}'
    exit 1
  fi
fi
# Detect official Safari / WebKitGTK release version when not explicitly pinned by run-history.py.
VER_ARG=()
if [ -n "${WASMFYI_JSC_VERSION:-}" ]; then
  VER_ARG=("--version=${WASMFYI_JSC_VERSION}")
elif [ -z "${WASMFYI_JSC:-}" ]; then
  if [ "$(uname -s)" = "Darwin" ]; then
    SAFARI_VER=""
    for p in "/System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app/Contents/Info.plist" "/Applications/Safari.app/Contents/Info.plist"; do
      if [ -f "$p" ]; then
        SAFARI_VER="$(defaults read "$p" CFBundleShortVersionString 2>/dev/null || true)"
        [ -n "$SAFARI_VER" ] && break
      fi
    done
    [ -n "$SAFARI_VER" ] && VER_ARG=("--version=Safari ${SAFARI_VER}")
  elif [ -f "/opt/wasmfyi-tools/jsc/RELEASE.json" ]; then
    REL="$(sed -n 's/.*"release":[[:space:]]*"\([^"]*\)".*/\1/p' /opt/wasmfyi-tools/jsc/RELEASE.json | head -n 1)"
    [ -n "$REL" ] && VER_ARG=("--version=${REL}")
  fi
fi
FLAGS=(--useWasmFastMemory=true --useWasmFaultSignalHandler=true --useConcurrentJIT=false --numberOfWasmCompilerThreads=1)
for arg in "$@"; do
  case "$arg" in
    --backend=ipint) FLAGS+=(--useBBQJIT=false --useOMGJIT=false) ;;
    --backend=omg)   FLAGS+=(--useWasmIPInt=false --thresholdForOMGOptimizeAfterWarmUp=0 --useOMGInlining=true) ;;
  esac
done
exec "$JSC_BIN" ${FLAGS[@]+"${FLAGS[@]}"} "$(dirname "$0")/adapter.js" -- ${VER_ARG[@]+"${VER_ARG[@]}"} "$@"
