#!/usr/bin/env bash
# Restores the js2wasm linear-memory snapshot archived in https://github.com/loopdive/js2/pull/8714 into $1.
set -euo pipefail
dir=$1
base=f0aaa674405b4a46361160c72338cdab5e02ac70
archive=f0b69f05ccc8cd75bd1f0d32912620585d2dfe3c
handoff=plan/handoffs/acorn-linear
test -d "$dir" || git clone --no-checkout https://github.com/loopdive/js2 "$dir"
cd "$dir"
git fetch origin "$base" "$archive"
git checkout "$archive"
pnpm install --frozen-lockfile
rm -rf .tmp/linear && mkdir -p .tmp/linear
git ls-tree -r --name-only "$base" > .tmp/base-files
cut -c67- "$handoff/source-287.sha256" | grep -v '^src/' | grep -Fxf .tmp/base-files > .tmp/extras
git archive "$base" src $(cat .tmp/extras) | tar -x -C .tmp/linear
git apply --no-index --whitespace=nowarn --directory=.tmp/linear "$handoff/linear-287.patch"
(cd .tmp/linear && sha256sum --quiet -c "../../$handoff/source-287.sha256")
