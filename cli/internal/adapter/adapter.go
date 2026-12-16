// Package adapter handles discovery, building, spawning, and NDJSON-over-stdio
// communication with wasm.fyi runtime adapters in adapters/.
package adapter

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"syscall"
	"time"
)

// FeatureState captures self-declared feature support, including flags, plugins, and tracking links.
type FeatureState struct {
	Status   string `json:"status"`             // default | flag | plugin | partial | in-progress | unsupported | not-planned | na
	Flag     string `json:"flag,omitempty"`     // exact CLI/API flag when status == "flag"
	Plugin   string `json:"plugin,omitempty"`   // plugin/extension name when status == "plugin"
	Tracking string `json:"tracking,omitempty"` // tracking issue/PR URL when status == "in-progress"
	Since    string `json:"since,omitempty"`    // optional release version
	Note     string `json:"note,omitempty"`     // human-readable caveat
}

// Backend describes one selectable backend configuration of a runtime adapter.
// Backends live at engines/<id>/backends/<backend>/backend.json and are linked from
// engines/<id>/manifest.json. An optional sibling adapter/ directory under the backend
// folder overrides the engine's default engines/<id>/adapter/.
type Backend struct {
	ID          string                  `json:"id"`
	Name        string                  `json:"name"`
	Kind        string                  `json:"kind"`                // jit | baseline-jit | tiered-jit | aot | interpreter
	Toolchain   string                  `json:"toolchain,omitempty"` // go | tinygo | gcc | clang | cc | llvm | rustc | zig
	Default     bool                    `json:"default,omitempty"`
	Args        []string                `json:"args,omitempty"`
	NodeFlags   []string                `json:"node_flags,omitempty"`
	ShellFlags  []string                `json:"shell_flags,omitempty"`
	Build       []string                `json:"build,omitempty"`
	Run         []string                `json:"run,omitempty"`
	Description string                  `json:"description,omitempty"`
	Platforms   []string                `json:"platforms,omitempty"`
	Features    map[string]FeatureState `json:"features,omitempty"`
	Interfaces  map[string]FeatureState `json:"interfaces,omitempty"`
	Notes       []string                `json:"notes,omitempty"`
	Dir         string                  `json:"-"` // non-empty when backend has its own adapter/ override
}

// Binding describes an official or well-known host language binding for an engine.
type Binding struct {
	Ecosystem string `json:"ecosystem"`
	Name      string `json:"name"`
	Mechanism string `json:"mechanism,omitempty"`
	URL       string `json:"url,omitempty"`
}

// Manifest mirrors engines/<id>/{engine.json,adapter/adapter.json}
// or legacy adapters/<id>/adapter.json.
type Manifest struct {
	Schema             int                     `json:"schema"`
	ID                 string                  `json:"id"`
	Enabled            *bool                   `json:"enabled,omitempty"`
	Name               string                  `json:"name"`
	WebAssemblyOrgName string                  `json:"webassembly_org_name,omitempty"`
	Ecosystem          string                  `json:"ecosystem,omitempty"`
	Language           string                  `json:"language"`
	License            string                  `json:"license"`
	Repository         string                  `json:"repository"`
	Website            string                  `json:"website,omitempty"`
	Color              string                  `json:"color"`
	Platforms          []string                `json:"platforms"`
	Backends           []Backend               `json:"backends"`
	Bindings           []Binding               `json:"bindings,omitempty"`
	Build              []string                `json:"build,omitempty"`
	Run                []string                `json:"run"`
	Notes              []string                `json:"notes,omitempty"`
	Features           map[string]FeatureState `json:"features"`
	Interfaces         map[string]FeatureState `json:"interfaces,omitempty"`
	Dir                string                  `json:"-"`
}

// IsEnabled reports whether this adapter is active (defaults to true when omitted).
func (m *Manifest) IsEnabled() bool {
	return m.Enabled == nil || *m.Enabled
}

// EffectiveFeatures returns the merged declared feature + interface map for a specific
// backend (layering engines/<id>/backends/<backend>.json overrides on top of manifest.json).
func (m *Manifest) EffectiveFeatures(backendID string) map[string]FeatureState {
	out := make(map[string]FeatureState, len(m.Features)+len(m.Interfaces))
	for k, v := range m.Features {
		out[k] = v
	}
	for k, v := range m.Interfaces {
		out[k] = v
	}
	if backendID != "" {
		for _, b := range m.Backends {
			if b.ID == backendID {
				for k, v := range b.Features {
					out[k] = v
				}
				for k, v := range b.Interfaces {
					out[k] = v
				}
				break
			}
		}
	}
	return out
}

// EffectivePlatforms returns the supported platforms for a specific backend,
// falling back to manifest.json platforms when the backend does not override them.
func (m *Manifest) EffectivePlatforms(backendID string) []string {
	if backendID != "" {
		for _, b := range m.Backends {
			if b.ID == backendID && len(b.Platforms) > 0 {
				return b.Platforms
			}
		}
	}
	return m.Platforms
}

// Target is a resolved (adapter, backend) pair identified by canonical ID (e.g. "wasmtime-cranelift").
type Target struct {
	CanonicalID string
	Manifest    *Manifest
	Backend     Backend
}

// loadBackendFile parses engines/<id>/backends/<be>/backend.json and detects
// any per-backend adapter/ override directory next to it.
func loadBackendFile(bp, defaultID string) (Backend, error) {
	braw, err := os.ReadFile(bp)
	if err != nil {
		return Backend{}, err
	}
	var b Backend
	if err := json.Unmarshal(braw, &b); err != nil {
		return Backend{}, fmt.Errorf("parse %s: %w", bp, err)
	}
	if b.ID == "" {
		b.ID = defaultID
	}
	// Check for optional per-backend adapter override: engines/<id>/backends/<be>/adapter/
	beAdapterDir := filepath.Join(filepath.Dir(bp), "adapter")
	if st, serr := os.Stat(beAdapterDir); serr == nil && st.IsDir() {
		b.Dir = beAdapterDir
		adJSON := filepath.Join(beAdapterDir, "adapter.json")
		if araw, aerr := os.ReadFile(adJSON); aerr == nil {
			var am struct {
				Build []string `json:"build,omitempty"`
				Run   []string `json:"run,omitempty"`
			}
			if uerr := json.Unmarshal(araw, &am); uerr != nil {
				return Backend{}, fmt.Errorf("parse %s: %w", adJSON, uerr)
			}
			if len(b.Build) == 0 {
				b.Build = am.Build
			}
			if len(b.Run) == 0 {
				b.Run = am.Run
			}
		} else {
			if len(b.Build) == 0 {
				if _, err := os.Stat(filepath.Join(beAdapterDir, "build.sh")); err == nil {
					b.Build = []string{"./build.sh"}
				}
			}
			if len(b.Run) == 0 {
				if _, err := os.Stat(filepath.Join(beAdapterDir, "run.sh")); err == nil {
					b.Run = []string{"./run.sh"}
				}
			}
		}
	}
	return b, nil
}

func mergeBackendInto(list []Backend, ov Backend) []Backend {
	for i := range list {
		if list[i].ID == ov.ID {
			if ov.Name != "" {
				list[i].Name = ov.Name
			}
			if ov.Kind != "" {
				list[i].Kind = ov.Kind
			}
			if ov.Toolchain != "" {
				list[i].Toolchain = ov.Toolchain
			}
			if ov.Default {
				list[i].Default = true
			}
			if ov.Description != "" {
				list[i].Description = ov.Description
			}
			if len(ov.Args) > 0 {
				list[i].Args = ov.Args
			}
			if len(ov.NodeFlags) > 0 {
				list[i].NodeFlags = ov.NodeFlags
			}
			if len(ov.ShellFlags) > 0 {
				list[i].ShellFlags = ov.ShellFlags
			}
			if len(ov.Build) > 0 {
				list[i].Build = ov.Build
			}
			if len(ov.Run) > 0 {
				list[i].Run = ov.Run
			}
			if ov.Dir != "" {
				list[i].Dir = ov.Dir
			}
			if len(ov.Platforms) > 0 {
				list[i].Platforms = ov.Platforms
			}
			if len(ov.Features) > 0 {
				list[i].Features = ov.Features
			}
			if len(ov.Interfaces) > 0 {
				list[i].Interfaces = ov.Interfaces
			}
			if len(ov.Notes) > 0 {
				list[i].Notes = ov.Notes
			}
			return list
		}
	}
	return append(list, ov)
}

// Discover loads every engine/adapter manifest under root, sorted by ID.
// Supports engines/<id>/manifest.json (with linked backend.json paths or inline backends)
// and legacy engine.json / adapters/<id>/adapter.json layouts.
func Discover(adaptersRoot string) ([]*Manifest, error) {
	if abs, err := filepath.Abs(adaptersRoot); err == nil {
		adaptersRoot = abs
	}
	entries, err := os.ReadDir(adaptersRoot)
	if err != nil {
		return nil, err
	}
	var out []*Manifest
	for _, e := range entries {
		if !e.IsDir() || strings.HasPrefix(e.Name(), "_") || strings.HasPrefix(e.Name(), ".") {
			continue
		}
		subDir := filepath.Join(adaptersRoot, e.Name())
		manifestPath := filepath.Join(subDir, "manifest.json")
		raw, err := os.ReadFile(manifestPath)
		if err != nil {
			// Legacy fallback for historical temp build dirs still using engine.json.
			manifestPath = filepath.Join(subDir, "engine.json")
			raw, err = os.ReadFile(manifestPath)
		}
		if err == nil {
			// Decode with flexible Backends (either string file paths or inline Backend objects).
			type manifestAlias Manifest
			var aux struct {
				manifestAlias
				RawBackends []json.RawMessage `json:"backends"`
			}
			if err := json.Unmarshal(raw, &aux); err != nil {
				return nil, fmt.Errorf("parse %s: %w", manifestPath, err)
			}
			m := Manifest(aux.manifestAlias)
			if !m.IsEnabled() {
				continue
			}
			m.Backends = nil
			explicitOrder := false
			for _, rb := range aux.RawBackends {
				trimmed := strings.TrimSpace(string(rb))
				if strings.HasPrefix(trimmed, "\"") {
					var rel string
					if err := json.Unmarshal(rb, &rel); err != nil {
						return nil, fmt.Errorf("parse backend path in %s: %w", manifestPath, err)
					}
					bp := filepath.Clean(filepath.Join(subDir, rel))
					defID := filepath.Base(filepath.Dir(bp))
					if defID == "backends" || defID == "." {
						defID = strings.TrimSuffix(filepath.Base(bp), ".json")
					}
					b, berr := loadBackendFile(bp, defID)
					if berr != nil {
						return nil, berr
					}
					m.Backends = mergeBackendInto(m.Backends, b)
					explicitOrder = true
				} else if strings.HasPrefix(trimmed, "{") {
					var b Backend
					if err := json.Unmarshal(rb, &b); err != nil {
						return nil, fmt.Errorf("parse inline backend in %s: %w", manifestPath, err)
					}
					m.Backends = mergeBackendInto(m.Backends, b)
				}
			}
			// Load legacy engines/<id>/features.json if still present.
			featJSON := filepath.Join(subDir, "features.json")
			if fraw, ferr := os.ReadFile(featJSON); ferr == nil {
				var doc struct {
					Features map[string]FeatureState `json:"features"`
				}
				if err := json.Unmarshal(fraw, &doc); err != nil {
					return nil, fmt.Errorf("parse %s: %w", featJSON, err)
				}
				if len(doc.Features) > 0 && len(m.Features) == 0 {
					m.Features = doc.Features
				}
			}
			// Auto-discover any unlinked backends in engines/<id>/backends/<be>/backend.json.
			beDir := filepath.Join(subDir, "backends")
			if beEntries, berr := os.ReadDir(beDir); berr == nil {
				for _, be := range beEntries {
					var bp, defaultID string
					if be.IsDir() {
						bp = filepath.Join(beDir, be.Name(), "backend.json")
						defaultID = be.Name()
					} else if strings.HasSuffix(be.Name(), ".json") {
						bp = filepath.Join(beDir, be.Name())
						defaultID = strings.TrimSuffix(be.Name(), ".json")
					} else {
						continue
					}
					b, rerr := loadBackendFile(bp, defaultID)
					if rerr != nil {
						if os.IsNotExist(rerr) {
							continue
						}
						return nil, rerr
					}
					m.Backends = mergeBackendInto(m.Backends, b)
				}
				if !explicitOrder {
					sort.Slice(m.Backends, func(i, j int) bool {
						if m.Backends[i].Default != m.Backends[j].Default {
							return m.Backends[i].Default
						}
						return m.Backends[i].ID < m.Backends[j].ID
					})
				}
			}
			// Derive engine-level defaults from the default backend when manifest.json delegates them to backend.json.
			if len(m.Backends) > 0 {
				def := m.Backends[0]
				for _, b := range m.Backends {
					if b.Default {
						def = b
						break
					}
				}
				if len(m.Platforms) == 0 && len(def.Platforms) > 0 {
					m.Platforms = append([]string(nil), def.Platforms...)
				}
				if len(m.Notes) == 0 && len(def.Notes) > 0 {
					m.Notes = append([]string(nil), def.Notes...)
				}
				if len(m.Features) == 0 && len(def.Features) > 0 {
					m.Features = make(map[string]FeatureState, len(def.Features))
					for k, v := range def.Features {
						m.Features[k] = v
					}
				}
				if len(m.Interfaces) == 0 && len(def.Interfaces) > 0 {
					m.Interfaces = make(map[string]FeatureState, len(def.Interfaces))
					for k, v := range def.Interfaces {
						m.Interfaces[k] = v
					}
				}
			}
			// Merge declared interfaces (WASI, Component Model) into Features map so
			// unified feature API consumers (/api/v1/features.json, /api/summary) see both.
			if len(m.Interfaces) > 0 {
				if m.Features == nil {
					m.Features = make(map[string]FeatureState, len(m.Interfaces))
				}
				for k, v := range m.Interfaces {
					m.Features[k] = v
				}
			}
			// Load engines/<id>/adapter/adapter.json for default build/run commands if present.
			adDir := filepath.Join(subDir, "adapter")
			adJSON := filepath.Join(adDir, "adapter.json")
			if araw, aerr := os.ReadFile(adJSON); aerr == nil {
				var am Manifest
				if err := json.Unmarshal(araw, &am); err != nil {
					return nil, fmt.Errorf("parse %s: %w", adJSON, err)
				}
				if len(m.Build) == 0 {
					m.Build = am.Build
				}
				if len(m.Run) == 0 {
					m.Run = am.Run
				}
				if len(m.Backends) == 0 {
					m.Backends = am.Backends
				}
				m.Dir = adDir
			} else {
				m.Dir = subDir
			}
			if m.Features == nil {
				m.Features = map[string]FeatureState{}
			}
			out = append(out, &m)
			continue
		}

		// Legacy adapters/<id>/adapter.json fallback.
		p := filepath.Join(subDir, "adapter.json")
		raw, err = os.ReadFile(p)
		if err != nil {
			continue
		}
		var m Manifest
		if err := json.Unmarshal(raw, &m); err != nil {
			return nil, fmt.Errorf("parse %s: %w", p, err)
		}
		if !m.IsEnabled() {
			continue
		}
		if m.Features == nil {
			m.Features = map[string]FeatureState{}
		}
		m.Dir = subDir
		out = append(out, &m)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out, nil
}

// AllTargets expands all manifests into canonical (adapter-backend) targets.
func AllTargets(manifests []*Manifest) []Target {
	var out []Target
	for _, m := range manifests {
		for _, b := range m.Backends {
			out = append(out, Target{
				CanonicalID: m.ID + "-" + b.ID,
				Manifest:    m,
				Backend:     b,
			})
		}
	}
	return out
}

// ResolveSelectors maps selectors like "v8", "wasmtime-winch", "wago-go" to Targets.
func ResolveSelectors(manifests []*Manifest, selectors []string) ([]Target, error) {
	legacySelectorAlias := map[string]string{
		"wago-railshot": "wago-go",
	}
	byCanonical := map[string]Target{}
	byAdapter := map[string]*Manifest{}
	for _, m := range manifests {
		byAdapter[m.ID] = m
		for _, b := range m.Backends {
			t := Target{CanonicalID: m.ID + "-" + b.ID, Manifest: m, Backend: b}
			byCanonical[t.CanonicalID] = t
		}
	}
	seen := map[string]bool{}
	var resolved []Target
	for _, raw := range selectors {
		sel := strings.TrimSpace(strings.ToLower(raw))
		if sel == "" {
			continue
		}
		if _, ok := byCanonical[sel]; !ok {
			if aliased, hasAlias := legacySelectorAlias[sel]; hasAlias {
				sel = aliased
			}
		}
		if sel == "all" {
			for _, t := range AllTargets(manifests) {
				if !seen[t.CanonicalID] {
					seen[t.CanonicalID] = true
					resolved = append(resolved, t)
				}
			}
			continue
		}
		if t, ok := byCanonical[sel]; ok {
			if !seen[t.CanonicalID] {
				seen[t.CanonicalID] = true
				resolved = append(resolved, t)
			}
			continue
		}
		if m, ok := byAdapter[sel]; ok {
			var def Backend
			found := false
			for _, b := range m.Backends {
				if b.Default {
					def = b
					found = true
					break
				}
			}
			if !found && len(m.Backends) > 0 {
				def = m.Backends[0]
				found = true
			}
			if found {
				cid := m.ID + "-" + def.ID
				if !seen[cid] {
					seen[cid] = true
					resolved = append(resolved, Target{CanonicalID: cid, Manifest: m, Backend: def})
				}
				continue
			}
		}
		return nil, fmt.Errorf("unknown adapter %q", raw)
	}
	return resolved, nil
}

func isRunReady(dir string, run []string) bool {
	if len(run) == 0 {
		return false
	}
	cmd := run[0]
	if strings.HasPrefix(cmd, "./") || strings.HasPrefix(cmd, "/") {
		p := cmd
		if !filepath.IsAbs(p) {
			p = filepath.Join(dir, p)
		}
		st, err := os.Stat(p)
		return err == nil && !st.IsDir()
	}
	if _, err := exec.LookPath(cmd); err != nil {
		return false
	}
	if len(run) > 1 && !strings.HasPrefix(run[1], "-") {
		script := filepath.Join(dir, run[1])
		if _, err := os.Stat(script); err == nil {
			return true
		}
	}
	return true
}

// EffectiveDir returns the backend's override adapter directory when present,
// otherwise falling back to the engine's default adapter directory.
func (t Target) EffectiveDir() string {
	if t.Backend.Dir != "" {
		return t.Backend.Dir
	}
	return t.Manifest.Dir
}

// EffectiveBuild returns the backend's build command when overridden, else the engine's default.
func (t Target) EffectiveBuild() []string {
	if len(t.Backend.Build) > 0 {
		return t.Backend.Build
	}
	return t.Manifest.Build
}

// EffectiveRun returns the backend's run command when overridden, else the engine's default.
func (t Target) EffectiveRun() []string {
	if len(t.Backend.Run) > 0 {
		return t.Backend.Run
	}
	return t.Manifest.Run
}

// IsReady reports whether this target's effective adapter binary/script exists locally.
func (t Target) IsReady() bool {
	return isRunReady(t.EffectiveDir(), t.EffectiveRun())
}

// IsReady reports whether the adapter's runnable binary/script exists locally.
func (m *Manifest) IsReady() bool {
	return isRunReady(m.Dir, m.Run)
}

// BuildAdapter runs the adapter's declared build command inside its directory.
func BuildAdapter(ctx context.Context, m *Manifest, stdout, stderr io.Writer) error {
	if len(m.Build) == 0 {
		return nil
	}
	cmd := exec.CommandContext(ctx, m.Build[0], m.Build[1:]...)
	cmd.Dir = m.Dir
	cmd.Stdout = stdout
	cmd.Stderr = stderr
	return cmd.Run()
}

// BuildTarget runs the target's effective build command (per-backend adapter override if present).
func BuildTarget(ctx context.Context, t Target, stdout, stderr io.Writer) error {
	build := t.EffectiveBuild()
	if len(build) == 0 {
		return nil
	}
	cmd := exec.CommandContext(ctx, build[0], build[1:]...)
	cmd.Dir = t.EffectiveDir()
	cmd.Stdout = stdout
	cmd.Stderr = stderr
	return cmd.Run()
}

// CommandLine builds the full executable + arguments for a Target.
func (t Target) CommandLine() (string, []string) {
	run := t.EffectiveRun()
	if len(run) == 0 {
		return "", nil
	}
	dir := t.EffectiveDir()
	bin := run[0]
	if strings.HasPrefix(bin, "./") {
		bin = filepath.Join(dir, bin)
	}
	var args []string
	// For Node / JS shells, runtime flags go BEFORE the script path.
	if len(t.Backend.NodeFlags) > 0 {
		args = append(args, t.Backend.NodeFlags...)
	}
	if len(t.Backend.ShellFlags) > 0 {
		args = append(args, t.Backend.ShellFlags...)
	}
	args = append(args, run[1:]...)
	args = append(args, t.Backend.Args...)
	return bin, args
}

// Session represents one live NDJSON-over-stdio adapter process.
type Session struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	reader *bufio.Reader
	Target Target
}

// Response is a decoded NDJSON message from an adapter.
type Response struct {
	OK           bool     `json:"ok"`
	Status       string   `json:"status,omitempty"`
	Error        string   `json:"error,omitempty"`
	ID           string   `json:"id,omitempty"`
	Version      string   `json:"version,omitempty"`
	HostVersion  string   `json:"host_version,omitempty"`
	Backend      string   `json:"backend,omitempty"`
	Kind         string   `json:"kind,omitempty"`
	Capabilities []string `json:"capabilities,omitempty"`
	ModuleID     string   `json:"module_id,omitempty"`
	InstanceID   string   `json:"instance_id,omitempty"`
	TimeNs       int64    `json:"time_ns,omitempty"`
	ValidateNs   int64    `json:"validate_ns,omitempty"`
	InstNs       int64    `json:"inst_ns,omitempty"`
	FirstNs      int64    `json:"first_ns,omitempty"`
	SamplesNs    []int64  `json:"samples_ns,omitempty"`
	RSSBytes     int64    `json:"rss_bytes,omitempty"`
	Results      []string `json:"results,omitempty"`
}

// Start launches a fresh adapter process (optionally pinned to a Linux CPU via taskset).
func Start(ctx context.Context, t Target, pinCPU int) (*Session, error) {
	bin, args := t.CommandLine()
	if bin == "" {
		return nil, fmt.Errorf("adapter %s has empty run command", t.CanonicalID)
	}
	var cmd *exec.Cmd
	if runtime.GOOS == "linux" && pinCPU >= 0 {
		if taskset, err := exec.LookPath("taskset"); err == nil {
			pinArgs := append([]string{"-c", strconv.Itoa(pinCPU), bin}, args...)
			cmd = exec.CommandContext(ctx, taskset, pinArgs...)
		}
	}
	if cmd == nil {
		cmd = exec.CommandContext(ctx, bin, args...)
	}
	cmd.Dir = t.EffectiveDir()
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	cmd.Stderr = io.Discard
	if err := cmd.Start(); err != nil {
		return nil, err
	}
	return &Session{
		cmd:    cmd,
		stdin:  stdin,
		reader: bufio.NewReaderSize(stdout, 256*1024),
		Target: t,
	}, nil
}

// Send writes one NDJSON request and reads one NDJSON response.
func (s *Session) Send(req map[string]any) (Response, error) {
	data, err := json.Marshal(req)
	if err != nil {
		return Response{}, err
	}
	data = append(data, '\n')
	if _, err := s.stdin.Write(data); err != nil {
		return Response{}, err
	}
	line, err := s.reader.ReadBytes('\n')
	if err != nil {
		return Response{}, fmt.Errorf("read adapter response: %w", err)
	}
	var resp Response
	if err := json.Unmarshal(line, &resp); err != nil {
		return Response{}, fmt.Errorf("decode adapter JSON %q: %w", strings.TrimSpace(string(line)), err)
	}
	return resp, nil
}

// probeProcStatusKB reads a KiB field (e.g. "VmSize:" or "VmHWM:") from /proc/<pid>/status on Linux.
func probeProcStatusKB(pid int, prefix string) int64 {
	raw, err := os.ReadFile(fmt.Sprintf("/proc/%d/status", pid))
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if strings.HasPrefix(line, prefix) {
			fields := strings.Fields(line)
			if len(fields) >= 2 {
				if kb, err := strconv.ParseInt(fields[1], 10, 64); err == nil {
					return kb * 1024
				}
			}
		}
	}
	return 0
}

// ProbeVMBytes reads the live process's reserved virtual memory (VmSize on Linux, VSZ on macOS).
func (s *Session) ProbeVMBytes() int64 {
	if s.cmd == nil || s.cmd.Process == nil {
		return 0
	}
	pid := s.cmd.Process.Pid
	if runtime.GOOS == "linux" {
		return probeProcStatusKB(pid, "VmSize:")
	}
	// macOS fallback: ps -o vsz= -p <pid> (KiB)
	out, err := exec.Command("ps", "-o", "vsz=", "-p", strconv.Itoa(pid)).Output()
	if err != nil {
		return 0
	}
	kb, err := strconv.ParseInt(strings.TrimSpace(string(out)), 10, 64)
	if err != nil {
		return 0
	}
	return kb * 1024
}

// Close gracefully terminates the adapter process and returns its OS kernel peak RSS.
// On Linux, /proc/<pid>/status VmHWM is sampled before quit because wait4/getrusage
// ru_maxrss inherits the parent wasmfyi process's hiwater_rss across fork()+execve().
func (s *Session) Close() (peakRSSBytes int64, err error) {
	if s.cmd == nil {
		return 0, nil
	}
	var linuxVmHWM int64
	if runtime.GOOS == "linux" && s.cmd.Process != nil {
		linuxVmHWM = probeProcStatusKB(s.cmd.Process.Pid, "VmHWM:")
	}
	_, _ = s.Send(map[string]any{"op": "quit"})
	_ = s.stdin.Close()

	done := make(chan error, 1)
	go func() { done <- s.cmd.Wait() }()
	select {
	case err = <-done:
	case <-time.After(3 * time.Second):
		_ = s.cmd.Process.Kill()
		err = <-done
	}
	if linuxVmHWM > 0 {
		return linuxVmHWM, err
	}
	if s.cmd.ProcessState != nil {
		if ru, ok := s.cmd.ProcessState.SysUsage().(*syscall.Rusage); ok && ru != nil {
			if runtime.GOOS == "darwin" {
				peakRSSBytes = int64(ru.Maxrss)
			} else {
				peakRSSBytes = int64(ru.Maxrss) * 1024
			}
		}
	}
	return peakRSSBytes, err
}

// Scaffold creates a minimal new engine directory under engines/<name>/ with
// engine.json, features.json, and adapter/.
func Scaffold(adaptersRoot, name, lang string) (string, error) {
	id := strings.ToLower(strings.TrimSpace(name))
	if id == "" || strings.ContainsAny(id, "/\\ ") {
		return "", fmt.Errorf("invalid engine name %q", name)
	}
	dir := filepath.Join(adaptersRoot, id)
	if _, err := os.Stat(dir); err == nil {
		return "", fmt.Errorf("engine directory %s already exists", dir)
	}
	adDir := filepath.Join(dir, "adapter")
	if err := os.MkdirAll(adDir, 0o755); err != nil {
		return "", err
	}

	var runCmd, buildCmd []string
	var langLabel string
	switch strings.ToLower(lang) {
	case "go":
		langLabel = "Go"
		buildCmd = []string{"go", "build", "-trimpath", "-ldflags=-s -w", "-o", "bin/wasmfyi-" + id, "."}
		runCmd = []string{"./bin/wasmfyi-" + id}
		_ = os.WriteFile(filepath.Join(adDir, "go.mod"), []byte(fmt.Sprintf("module wasmfyi-%s\n\ngo 1.24\n", id)), 0o644)
		_ = os.WriteFile(filepath.Join(adDir, "main.go"), []byte(goTemplate(id)), 0o644)
	case "node", "js":
		langLabel = "JavaScript"
		runCmd = []string{"node", "adapter.mjs"}
		_ = os.WriteFile(filepath.Join(adDir, "adapter.mjs"), []byte(nodeTemplate(id)), 0o755)
	default:
		langLabel = "Python"
		runCmd = []string{"python3", "adapter.py"}
		tmpl, err := os.ReadFile(filepath.Join(adaptersRoot, "_template", "python", "adapter.py"))
		if err != nil {
			tmpl = []byte("#!/usr/bin/env python3\n# Implement NDJSON-over-stdio protocol (see engines/PROTOCOL.md)\n")
		}
		_ = os.WriteFile(filepath.Join(adDir, "adapter.py"), []byte(strings.ReplaceAll(string(tmpl), "my-runtime", id)), 0o755)
	}

	engineDoc := map[string]any{
		"$schema":    "../manifest.schema.json",
		"schema":     1,
		"id":         id,
		"name":       strings.ToUpper(id[:1]) + id[1:],
		"language":   langLabel,
		"license":    "MIT",
		"repository": "https://github.com/example/" + id,
		"color":      "oklch(0.74 0.13 210)",
		"platforms":  []string{"darwin/arm64", "darwin/amd64", "linux/arm64", "linux/amd64"},
		"features": map[string]FeatureState{
			"simd": {Status: "unsupported"},
		},
		"interfaces": map[string]FeatureState{
			"wasi-p1": {Status: "unsupported"},
		},
	}
	rawEngine, _ := json.MarshalIndent(engineDoc, "", "  ")
	if err := os.WriteFile(filepath.Join(dir, "manifest.json"), append(rawEngine, '\n'), 0o644); err != nil {
		return "", err
	}

	beDir := filepath.Join(dir, "backends", "default")
	if err := os.MkdirAll(beDir, 0o755); err != nil {
		return "", err
	}
	beDoc := map[string]any{
		"$schema":     "../../../backend.schema.json",
		"id":          "default",
		"name":        "Default",
		"kind":        "interpreter",
		"default":     true,
		"description": "Default backend",
	}
	rawBe, _ := json.MarshalIndent(beDoc, "", "  ")
	if err := os.WriteFile(filepath.Join(beDir, "backend.json"), append(rawBe, '\n'), 0o644); err != nil {
		return "", err
	}

	adDoc := map[string]any{
		"schema": 1,
		"id":     id,
		"build":  buildCmd,
		"run":    runCmd,
	}
	rawAd, _ := json.MarshalIndent(adDoc, "", "  ")
	if err := os.WriteFile(filepath.Join(adDir, "adapter.json"), append(rawAd, '\n'), 0o644); err != nil {
		return "", err
	}
	return dir, nil
}

func goTemplate(id string) string {
	return fmt.Sprintf(`package main

import (
	"bufio"
	"encoding/json"
	"os"
	"runtime"
	"syscall"
	"time"
)

func maxRSS() int64 {
	var ru syscall.Rusage
	if syscall.Getrusage(syscall.RUSAGE_SELF, &ru) != nil {
		return 0
	}
	if runtime.GOOS == "darwin" {
		return int64(ru.Maxrss)
	}
	return int64(ru.Maxrss) * 1024
}

func main() {
	sc := bufio.NewScanner(os.Stdin)
	enc := json.NewEncoder(os.Stdout)
	for sc.Scan() {
		var req map[string]any
		if json.Unmarshal(sc.Bytes(), &req) != nil {
			continue
		}
		switch req["op"] {
		case "info":
			_ = enc.Encode(map[string]any{"ok": true, "id": %q, "version": "0.1.0", "backend": "default", "kind": "interpreter", "rss_bytes": maxRSS()})
		case "compile":
			t0 := time.Now()
			// TODO: compile req["path"].(string)
			_ = enc.Encode(map[string]any{"ok": true, "module_id": "m1", "time_ns": time.Since(t0).Nanoseconds(), "rss_bytes": maxRSS()})
		case "instantiate":
			t0 := time.Now()
			// TODO: instantiate module
			_ = enc.Encode(map[string]any{"ok": true, "instance_id": "i1", "time_ns": time.Since(t0).Nanoseconds(), "rss_bytes": maxRSS()})
		case "call":
			t0 := time.Now()
			// TODO: invoke export
			dt := time.Since(t0).Nanoseconds()
			_ = enc.Encode(map[string]any{"ok": true, "first_ns": dt, "samples_ns": []int64{dt}, "rss_bytes": maxRSS(), "results": []string{"0"}})
		case "drop":
			_ = enc.Encode(map[string]any{"ok": true})
		case "quit":
			_ = enc.Encode(map[string]any{"ok": true})
			return
		}
	}
}
`, id)
}

func nodeTemplate(id string) string {
	return fmt.Sprintf(`#!/usr/bin/env node
import readline from 'node:readline';
const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', (line) => {
  if (!line.trim()) return;
  const req = JSON.parse(line);
  if (req.op === 'info') console.log(JSON.stringify({ ok: true, id: %q, version: '0.1.0', backend: 'default', kind: 'interpreter', rss_bytes: process.resourceUsage().maxRSS * 1024 }));
  else if (req.op === 'quit') { console.log('{"ok":true}'); process.exit(0); }
  else console.log(JSON.stringify({ ok: false, status: 'unsupported', error: 'implement ' + req.op }));
});
`, id)
}
