#!/bin/sh
# Install the prebuilt wasmfyi CLI (zero-CGO static binary) into ~/.wasmfyi/bin.
# Uninstall anytime with: wasmfyi uninstall
set -eu
umask 077

fail() { printf 'wasmfyi: %s\n' "$*" >&2; exit 1; }
for tool in curl tar awk uname mktemp tr; do command -v "$tool" >/dev/null 2>&1 || fail "$tool is required"; done
if command -v sha256sum >/dev/null 2>&1; then
  checksum() { sha256sum "$1"; }
elif command -v shasum >/dev/null 2>&1; then
  checksum() { shasum -a 256 "$1"; }
else
  fail 'sha256sum or shasum is required'
fi

case "$(uname -s)" in
  Linux)  os=linux ;;
  Darwin) os=darwin ;;
  *)      fail 'Supported systems: Linux and macOS' ;;
esac

case "$(uname -m)" in
  x86_64|amd64)  arch=amd64 ;;
  arm64|aarch64) arch=arm64 ;;
  *)             fail 'Supported architectures: amd64 and arm64' ;;
esac

base=${WASMFYI_DOWNLOAD_BASE:-https://wasm.fyi/cli}
install_root=${WASMFYI_INSTALL_DIR:-"$HOME/.wasmfyi"}
mkdir -p "$install_root/bin"

work=$(mktemp -d "$install_root/.install.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM

fetch() { curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 --retry 3 "$1" -o "$2"; }

fetch "$base/latest.txt" "$work/latest.txt"
rev=$(tr -d '\r\n' < "$work/latest.txt")
case "$rev" in *[!0-9a-f]*|'') fail 'Invalid release revision' ;; esac
[ "${#rev}" -eq 40 ] || fail 'Invalid release revision'

fetch "$base/$rev/SHA256SUMS" "$work/SHA256SUMS"
pkg="wasmfyi-${os}-${arch}.tar.gz"
expected=$(awk -v name="$pkg" '$2 == name {print $1}' "$work/SHA256SUMS")
[ -n "$expected" ] || fail "Checksum entry missing for $pkg"
fetch "$base/$rev/$pkg" "$work/$pkg"
actual=$(checksum "$work/$pkg" | awk '{print $1}')
[ "$actual" = "$expected" ] || fail "Checksum mismatch for $pkg"

tar -xzf "$work/$pkg" -C "$work" bin/wasmfyi
chmod 755 "$work/bin/wasmfyi"
mv -f "$work/bin/wasmfyi" "$install_root/bin/wasmfyi"

printf '\nInstalled wasmfyi (%s)\n\n' "$("$install_root/bin/wasmfyi" version)"
printf "Add to your PATH:\n  export PATH=\"%s/bin:\$PATH\"\n\n" "$install_root"
printf 'Get started:\n  wasmfyi --help\n  wasmfyi doctor\n'
printf 'Uninstall anytime:\n  wasmfyi uninstall\n'
