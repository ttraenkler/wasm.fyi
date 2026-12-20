// Package corpus loads, verifies, filters, and optionally downloads pure Wasm 1.0 corpora.
package corpus

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// Workload mirrors one entry in corpora/manifest.json.
type Workload struct {
	ID                 string   `json:"id"`
	Name               string   `json:"name"`
	Family             string   `json:"family"`
	Kind               string   `json:"kind"`
	Category           string   `json:"category"`
	Description        string   `json:"description"`
	WasmVersion        string   `json:"wasm_version"`
	ABI                string   `json:"abi"`
	Imports            string   `json:"imports"`
	Wasm               string   `json:"wasm"`
	Source             string   `json:"source"`
	SourceDefine       string   `json:"source_define,omitempty"`
	Export             string   `json:"export"`
	Args               []uint64 `json:"args"`
	Expected           []string `json:"expected"`
	ResultType         string   `json:"result_type,omitempty"`
	WorkUnit           string   `json:"work_unit,omitempty"`
	UnitsPerInvocation int64    `json:"units_per_invocation,omitempty"`
	Iterations         int64    `json:"iterations,omitempty"`
	Bytes              int64    `json:"bytes"`
	SHA256             string   `json:"sha256"`
	License            string   `json:"license"`
	Suite              string   `json:"suite,omitempty"`
	AbsPath            string   `json:"-"`
}

// Manifest mirrors corpora/manifest.json.
type Manifest struct {
	Schema       int        `json:"schema"`
	Suite        string     `json:"suite,omitempty"`
	WasmVersion  string     `json:"wasm_version"`
	MVPValidated bool       `json:"mvp_validated"`
	GeneratedAt  string     `json:"generated_at"`
	Count        int        `json:"count"`
	TotalBytes   int64      `json:"total_bytes"`
	Categories   []string   `json:"categories"`
	Workloads    []Workload `json:"workloads"`
	RootDir      string     `json:"-"`
	SHA256       string     `json:"-"`
}

// MatchesExpected compares the ordered return values in the adapter wire format.
func (w Workload) MatchesExpected(results []string) bool {
	if len(results) != len(w.Expected) {
		return false
	}
	for i, expected := range w.Expected {
		if strings.TrimSpace(results[i]) != strings.TrimSpace(expected) {
			return false
		}
	}
	return true
}

// EnsureManifest downloads corpora/manifest.json from origin if it does not exist locally.
func EnsureManifest(corporaRoot, origin string) error {
	p := filepath.Join(corporaRoot, "manifest.json")
	if _, err := os.Stat(p); err == nil {
		return nil
	}
	if origin == "" {
		origin = "https://wasm.fyi"
	}
	url := strings.TrimRight(origin, "/") + "/corpora/manifest.json"
	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Get(url)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("fetch %s: HTTP %d", url, resp.StatusCode)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(corporaRoot, 0o755); err != nil {
		return err
	}
	return os.WriteFile(p, body, 0o644)
}

// Load reads corpora/manifest.json from corporaRoot.
func Load(corporaRoot string) (*Manifest, error) {
	p := filepath.Join(corporaRoot, "manifest.json")
	raw, err := os.ReadFile(p)
	if err != nil {
		return nil, err
	}
	var m Manifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	sum := sha256.Sum256(raw)
	m.SHA256 = hex.EncodeToString(sum[:])
	m.RootDir = corporaRoot
	for i := range m.Workloads {
		if m.Workloads[i].Suite == "" {
			if m.Suite != "" {
				m.Workloads[i].Suite = m.Suite
			} else {
				m.Workloads[i].Suite = "public"
			}
		}
		m.Workloads[i].AbsPath = filepath.Join(corporaRoot, m.Workloads[i].Wasm)
	}
	return &m, nil
}

// FindScorpDir locates a local scorp checkout containing manifest.json,
// checking corpora/scorp/repo, corpora/scorp, and ../scorp in order.
func FindScorpDir(corporaRoot string) string {
	candidates := []string{
		filepath.Join(corporaRoot, "scorp", "repo"),
		filepath.Join(corporaRoot, "scorp"),
		filepath.Join(filepath.Dir(corporaRoot), "scorp"),
	}
	for _, dir := range candidates {
		if _, err := os.Stat(filepath.Join(dir, "manifest.json")); err == nil {
			return dir
		}
	}
	return ""
}

// LoadWithScorp loads the public corpora manifest and, if a local scorp checkout
// exists under corpora/scorp/repo (or corpora/scorp / ../scorp), merges its
// workloads under the "scorp/" ID prefix with Suite="scorp".
func LoadWithScorp(corporaRoot string) (*Manifest, error) {
	m, err := Load(corporaRoot)
	if err != nil {
		return nil, err
	}
	scorpDir := FindScorpDir(corporaRoot)
	if scorpDir == "" {
		return m, nil
	}
	sm, err := Load(scorpDir)
	if err != nil {
		return m, nil
	}
	seenCats := map[string]bool{}
	for _, c := range m.Categories {
		seenCats[c] = true
	}
	for _, w := range sm.Workloads {
		w.Suite = "scorp"
		if !strings.HasPrefix(w.ID, "scorp/") {
			w.ID = "scorp/" + w.ID
		}
		m.Workloads = append(m.Workloads, w)
		m.Count++
		m.TotalBytes += w.Bytes
		if w.Category != "" && !seenCats[w.Category] {
			seenCats[w.Category] = true
			m.Categories = append(m.Categories, w.Category)
		}
	}
	return m, nil
}

// Resolve selects workloads matching selectors ("public", "scorp"/"private", "all",
// "kernels", "micro", "calls", exact id "text/wasmparser-module-walk" or
// "scorp/as/astar-jps-grid", short name, or category name).
// Empty selectors default to all public workloads.
func (m *Manifest) Resolve(selectors []string) ([]Workload, error) {
	if len(selectors) == 0 {
		var pub []Workload
		for _, w := range m.Workloads {
			if w.Suite != "scorp" {
				pub = append(pub, w)
			}
		}
		if len(pub) > 0 {
			return pub, nil
		}
		return append([]Workload(nil), m.Workloads...), nil
	}
	seen := map[string]bool{}
	var out []Workload
	hasScorp := false
	for _, w := range m.Workloads {
		if w.Suite == "scorp" {
			hasScorp = true
			break
		}
	}
	for _, raw := range selectors {
		sel := strings.TrimSpace(raw)
		if sel == "" {
			continue
		}
		low := strings.ToLower(sel)
		if (low == "scorp" || low == "private") && !hasScorp {
			return nil, fmt.Errorf("scorp corpus not found (run `just scorp-clone` to clone into corpora/scorp/repo)")
		}
		matched := false
		for _, w := range m.Workloads {
			isScorp := w.Suite == "scorp"
			var ok bool
			switch low {
			case "all":
				ok = true
			case "public", "main":
				ok = !isScorp
			case "scorp", "private":
				ok = isScorp
			default:
				idLow := strings.ToLower(w.ID)
				ok = idLow == low ||
					strings.ToLower(w.Name) == low ||
					strings.ToLower(w.Family) == low ||
					strings.HasPrefix(idLow, low+"/") ||
					strings.ToLower(w.Category) == low
			}
			if ok {
				matched = true
				if !seen[w.ID] {
					seen[w.ID] = true
					out = append(out, w)
				}
			}
		}
		if !matched {
			return nil, fmt.Errorf("unknown corpus selector %q", raw)
		}
	}
	return out, nil
}

// VerifyFile checks that the workload's .wasm exists and matches its declared SHA-256.
func VerifyFile(w Workload) error {
	raw, err := os.ReadFile(w.AbsPath)
	if err != nil {
		return err
	}
	if w.SHA256 == "" {
		return nil
	}
	sum := sha256.Sum256(raw)
	got := hex.EncodeToString(sum[:])
	if got != w.SHA256 {
		return fmt.Errorf("sha256 mismatch for %s: expected %s, got %s", w.ID, w.SHA256, got)
	}
	return nil
}

// EnsureDownloaded fetches a missing .wasm artifact from origin (e.g. https://wasm.fyi) and verifies its SHA-256.
func EnsureDownloaded(w Workload, origin string) error {
	if err := VerifyFile(w); err == nil {
		return nil
	}
	if origin == "" {
		origin = "https://wasm.fyi"
	}
	url := strings.TrimRight(origin, "/") + "/corpora/" + w.Wasm
	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Get(url)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("fetch %s: HTTP %d", url, resp.StatusCode)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}
	if w.SHA256 != "" {
		sum := sha256.Sum256(body)
		if hex.EncodeToString(sum[:]) != w.SHA256 {
			return fmt.Errorf("downloaded %s failed sha256 verification", w.ID)
		}
	}
	if err := os.MkdirAll(filepath.Dir(w.AbsPath), 0o755); err != nil {
		return err
	}
	return os.WriteFile(w.AbsPath, body, 0o644)
}
