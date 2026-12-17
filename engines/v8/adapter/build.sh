#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
D8_DIR="${DIR}/.d8"

# Map OS/arch to official Google chromium-v8 prebuilt archive naming (same feed as jsvu).
OS_NAME="$(uname -s)"
ARCH_NAME="$(uname -m)"
case "${OS_NAME}:${ARCH_NAME}" in
  Darwin:arm64)  V8_OS="mac-arm64" ;;
  Darwin:x86_64) V8_OS="mac64" ;;
  Linux:x86_64)  V8_OS="linux64" ;;
  *)
    echo "Unsupported platform for official V8 d8 prebuilt: ${OS_NAME}/${ARCH_NAME}" >&2
    exit 1
    ;;
esac

BASE_URL="https://storage.googleapis.com/chromium-v8/official/canary"
VER="${WASMFYI_V8_VERSION:-}"
if [ -z "$VER" ]; then
  VER="$(curl -fsSL "${BASE_URL}/v8-${V8_OS}-rel-latest.json" | sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
fi
if [ -z "$VER" ]; then
  echo "Failed to resolve latest V8 release version from ${BASE_URL}" >&2
  exit 1
fi

# Skip re-download if the exact version is already installed.
if [ -x "${D8_DIR}/d8" ] && [ -f "${D8_DIR}/VERSION" ] && [ "$(cat "${D8_DIR}/VERSION")" = "$VER" ]; then
  echo "V8 d8 ${VER} already installed at ${D8_DIR}/d8"
  exit 0
fi

TMP_ZIP="$(mktemp -t v8-d8.XXXXXX.zip)"
trap 'rm -f "$TMP_ZIP"' EXIT

ZIP_URL="${BASE_URL}/v8-${V8_OS}-rel-${VER}.zip"
echo "Downloading V8 d8 ${VER} (${V8_OS}) from ${ZIP_URL}..."
curl -fsSL "$ZIP_URL" -o "$TMP_ZIP"

rm -rf "$D8_DIR"
mkdir -p "$D8_DIR"
unzip -qo "$TMP_ZIP" -d "$D8_DIR"
chmod +x "${D8_DIR}/d8"
printf '%s\n' "$VER" > "${D8_DIR}/VERSION"
echo "Installed V8 d8 $("${D8_DIR}/d8" -e 'print(version())') at ${D8_DIR}/d8"
