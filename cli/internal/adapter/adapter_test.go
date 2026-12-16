package adapter

import (
	"os"
	"path/filepath"
	"testing"
)

func TestDiscoverLinkedBackendsAndPerBackendAdapterOverride(t *testing.T) {
	root := t.TempDir()
	eng := filepath.Join(root, "demo")
	mustWrite := func(rel, body string) {
		t.Helper()
		p := filepath.Join(eng, rel)
		if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, []byte(body), 0o755); err != nil {
			t.Fatal(err)
		}
	}

	mustWrite("manifest.json", `{
		"schema": 1,
		"id": "demo",
		"name": "Demo",
		"language": "Go",
		"license": "MIT",
		"repository": "https://example.com/demo",
		"backends": [
			"./backends/go/backend.json",
			"./backends/tinygo/backend.json"
		]
	}`)
	mustWrite("adapter/adapter.json", `{"build":["./build.sh"],"run":["./run.sh"]}`)
	mustWrite("adapter/run.sh", "#!/bin/sh\n")

	mustWrite("backends/go/backend.json", `{
		"id": "go",
		"name": "Go",
		"kind": "jit",
		"toolchain": "go",
		"default": true,
		"args": ["--backend=go"],
		"platforms": ["darwin/arm64", "linux/amd64"],
		"notes": ["Default Go backend"],
		"features": {"simd": {"status": "default"}},
		"interfaces": {"wasi-p1": {"status": "plugin", "plugin": "demo-wasi"}}
	}`)
	mustWrite("backends/tinygo/backend.json", `{
		"id": "tinygo",
		"name": "TinyGo",
		"kind": "jit",
		"toolchain": "tinygo",
		"args": ["--backend=tinygo"],
		"platforms": ["linux/amd64"],
		"notes": ["TinyGo override backend"],
		"features": {"simd": {"status": "unsupported"}},
		"interfaces": {"wasi-p1": {"status": "unsupported"}}
	}`)
	mustWrite("backends/tinygo/adapter/adapter.json", `{"build":["./build-tiny.sh"],"run":["./run-tiny.sh"]}`)
	mustWrite("backends/tinygo/adapter/run-tiny.sh", "#!/bin/sh\n")

	manifests, err := Discover(root)
	if err != nil {
		t.Fatalf("Discover: %v", err)
	}
	if len(manifests) != 1 {
		t.Fatalf("got %d manifests, want 1", len(manifests))
	}
	m := manifests[0]
	if len(m.Backends) != 2 || m.Backends[0].ID != "go" || m.Backends[1].ID != "tinygo" {
		t.Fatalf("unexpected backend order: %+v", m.Backends)
	}
	if m.Backends[0].Toolchain != "go" || m.Backends[1].Toolchain != "tinygo" {
		t.Fatalf("unexpected toolchains: %q, %q", m.Backends[0].Toolchain, m.Backends[1].Toolchain)
	}
	if got := m.EffectiveFeatures("go")["simd"].Status; got != "default" {
		t.Fatalf("go simd = %q, want default", got)
	}
	if got := m.EffectiveFeatures("tinygo")["simd"].Status; got != "unsupported" {
		t.Fatalf("tinygo simd = %q, want unsupported", got)
	}
	if got := m.EffectiveFeatures("go")["wasi-p1"].Status; got != "plugin" {
		t.Fatalf("go wasi-p1 = %q, want plugin", got)
	}
	if got := m.EffectivePlatforms("tinygo"); len(got) != 1 || got[0] != "linux/amd64" {
		t.Fatalf("tinygo platforms = %v, want [linux/amd64]", got)
	}

	targets, err := ResolveSelectors(manifests, []string{"demo-go", "demo-tinygo"})
	if err != nil {
		t.Fatalf("ResolveSelectors: %v", err)
	}
	goTarget, tinyTarget := targets[0], targets[1]
	if goTarget.EffectiveDir() != filepath.Join(eng, "adapter") {
		t.Fatalf("go EffectiveDir = %q, want default adapter dir", goTarget.EffectiveDir())
	}
	if tinyTarget.EffectiveDir() != filepath.Join(eng, "backends", "tinygo", "adapter") {
		t.Fatalf("tinygo EffectiveDir = %q, want backend adapter override dir", tinyTarget.EffectiveDir())
	}
	if bin, _ := goTarget.CommandLine(); bin != filepath.Join(eng, "adapter", "run.sh") {
		t.Fatalf("go CommandLine bin = %q", bin)
	}
	if bin, _ := tinyTarget.CommandLine(); bin != filepath.Join(eng, "backends", "tinygo", "adapter", "run-tiny.sh") {
		t.Fatalf("tinygo CommandLine bin = %q", bin)
	}
	if !goTarget.IsReady() || !tinyTarget.IsReady() {
		t.Fatalf("expected both targets ready")
	}
}

func TestDiscoverRepoEngines(t *testing.T) {
	manifests, err := Discover(filepath.Join("..", "..", "..", "engines"))
	if err != nil {
		t.Fatalf("Discover repo engines: %v", err)
	}
	if len(manifests) < 20 {
		t.Fatalf("expected >= 20 enabled engines, got %d", len(manifests))
	}
	targets, err := ResolveSelectors(manifests, []string{"wago-railshot", "wago-tinygo"})
	if err != nil {
		t.Fatalf("ResolveSelectors legacy alias: %v", err)
	}
	if len(targets) != 2 || targets[0].CanonicalID != "wago-go" || targets[1].CanonicalID != "wago-tinygo" {
		t.Fatalf("unexpected resolved targets: %+v", targets)
	}
}
