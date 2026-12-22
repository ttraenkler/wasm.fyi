// Package features loads the fast spec-conformance feature test suite
// (corpora/features/manifest.json) and executes single-shot pass/fail/unsupported
// checks against WebAssembly runtime adapters without performance timing loops.
package features

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/adapter"
)

// TestCase describes one self-contained Wasm spec feature test in corpora/features/manifest.json.
type TestCase struct {
	ID               string   `json:"id"`
	Feature          string   `json:"feature"`
	Case             string   `json:"case"`
	Title            string   `json:"title"`
	Wasm             string   `json:"wasm"`
	Wat              string   `json:"wat,omitempty"`
	Export           string   `json:"export"`
	Args             []uint64 `json:"args"`
	Expected         []string `json:"expected"`
	ExpectTrap       bool     `json:"expect_trap,omitempty"`
	SanityExport     string   `json:"sanity_export,omitempty"`
	SanityExpected   []string `json:"sanity_expected,omitempty"`
	ValidateFeatures string   `json:"validate_features,omitempty"`
	SpecOps          []string `json:"spec_ops,omitempty"`
	Bytes            int      `json:"bytes"`
	SHA256           string   `json:"sha256"`
	Oracle           string   `json:"oracle,omitempty"`
}

// TestManifest mirrors corpora/features/manifest.json.
type TestManifest struct {
	Schema      int        `json:"schema"`
	GeneratedAt string     `json:"generated_at"`
	Count       int        `json:"count"`
	Tests       []TestCase `json:"tests"`
}

// CaseResult records the outcome of a single feature test on one engine.
type CaseResult struct {
	Status     string   `json:"status"` // pass | fail | unsupported | error
	Got        []string `json:"got,omitempty"`
	Expected   []string `json:"expected,omitempty"`
	ExpectTrap bool     `json:"expect_trap,omitempty"`
	Error      string   `json:"error,omitempty"`
}

// EngineFeatureReport stores all feature test outcomes for one engine on one machine.
type EngineFeatureReport struct {
	Schema      int                   `json:"schema"`
	GeneratedAt string                `json:"generated_at"`
	MachineID   string                `json:"machine_id"`
	Engine      string                `json:"engine"`
	AdapterID   string                `json:"adapter"`
	Backend     string                `json:"backend"`
	Version     string                `json:"version"`
	Total       int                   `json:"total"`
	Passed      int                   `json:"passed"`
	Failed      int                   `json:"failed"`
	Unsupported int                   `json:"unsupported"`
	DurationMs  int64                 `json:"duration_ms"`
	Cases       map[string]CaseResult `json:"cases"`
}

// LoadManifest reads corpora/features/manifest.json relative to corporaDir.
func LoadManifest(corporaDir string) (*TestManifest, error) {
	p := filepath.Join(corporaDir, "features", "manifest.json")
	raw, err := os.ReadFile(p)
	if err != nil {
		return nil, err
	}
	var m TestManifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, fmt.Errorf("parse %s: %w", p, err)
	}
	return &m, nil
}

// matchesExpected compares adapter result strings against expected unsigned values,
// tolerating signed i32 formatting (e.g. "-41386" == "4294925910").
func matchesExpected(got, exp []string) bool {
	if len(got) != len(exp) {
		return false
	}
	for i := range exp {
		g := strings.TrimSpace(got[i])
		e := strings.TrimSpace(exp[i])
		if g == e {
			continue
		}
		if gi, err1 := strconv.ParseInt(g, 10, 64); err1 == nil {
			if eu, err2 := strconv.ParseUint(e, 10, 64); err2 == nil {
				if uint64(uint32(gi)) == eu || uint64(gi) == eu {
					continue
				}
			}
		}
		return false
	}
	return true
}

// RunTarget runs every test case in manifest against a single adapter target
// using one reused session (restarting only if a test crashes the runtime).
// Single-shot execution (no warmup or timing loops) completes in < 1s per engine.
func RunTarget(ctx context.Context, t adapter.Target, machineID, corporaDir string, manifest *TestManifest) (*EngineFeatureReport, error) {
	absCorpora, err := filepath.Abs(corporaDir)
	if err != nil {
		absCorpora = corporaDir
	}
	start := time.Now()
	rep := &EngineFeatureReport{
		Schema:      1,
		GeneratedAt: start.UTC().Format(time.RFC3339),
		MachineID:   machineID,
		Engine:      t.CanonicalID,
		AdapterID:   t.Manifest.ID,
		Backend:     t.Backend.ID,
		Total:       len(manifest.Tests),
		Cases:       make(map[string]CaseResult, len(manifest.Tests)),
	}

	var sess *adapter.Session
	ensureSession := func() error {
		if sess != nil {
			return nil
		}
		s, err := adapter.Start(ctx, t, -1)
		if err != nil {
			return err
		}
		info, err := s.Send(map[string]any{"op": "info"})
		if err != nil {
			_, _ = s.Close()
			return err
		}
		if !info.OK {
			_, _ = s.Close()
			return fmt.Errorf("adapter rejected info: %s", trimErr(info.Error))
		}
		if rep.Version == "" && info.Version != "" {
			rep.Version = info.Version
		}
		sess = s
		return nil
	}
	resetSession := func() {
		if sess != nil {
			_, _ = sess.Close()
			sess = nil
		}
	}
	defer resetSession()

	if err := ensureSession(); err != nil {
		return nil, fmt.Errorf("start %s: %w", t.CanonicalID, err)
	}

	for _, tc := range manifest.Tests {
		if err := ensureSession(); err != nil {
			rep.Cases[tc.ID] = CaseResult{Status: "error", Error: err.Error()}
			rep.Failed++
			continue
		}
		wasmPath := filepath.Join(absCorpora, tc.Wasm)
		comp, err := sess.Send(map[string]any{"op": "compile", "path": wasmPath})
		if err != nil {
			// Protocol/crash error: restart session for subsequent tests.
			resetSession()
			rep.Cases[tc.ID] = CaseResult{Status: "error", Error: trimErr(err.Error())}
			rep.Failed++
			continue
		}
		if !comp.OK {
			rep.Cases[tc.ID] = CaseResult{Status: "unsupported", Error: trimErr(comp.Error)}
			rep.Unsupported++
			continue
		}
		inst, err := sess.Send(map[string]any{"op": "instantiate", "module_id": comp.ModuleID})
		if err != nil {
			resetSession()
			rep.Cases[tc.ID] = CaseResult{Status: "error", Error: trimErr(err.Error())}
			rep.Failed++
			continue
		}
		if !inst.OK {
			_, _ = sess.Send(map[string]any{"op": "drop", "module_id": comp.ModuleID})
			rep.Cases[tc.ID] = CaseResult{Status: "unsupported", Error: trimErr(inst.Error)}
			rep.Unsupported++
			continue
		}
		args := tc.Args
		if args == nil {
			args = []uint64{}
		}
		// For trap tests, first call tc.SanityExport (default "sanity") and validate tc.SanityExpected
		// to prove the module genuinely compiled, instantiated, and executed the feature before
		// asserting that "test" traps. Prevents false passes on unsupported/missing exports.
		if tc.ExpectTrap {
			sanityExp := tc.SanityExport
			if sanityExp == "" {
				sanityExp = "sanity"
			}
			sanityWant := tc.SanityExpected
			if len(sanityWant) == 0 {
				sanityWant = []string{"12345"}
			}
			sanityResp, serr := sess.Send(map[string]any{
				"op":          "call",
				"instance_id": inst.InstanceID,
				"export":      sanityExp,
				"args":        []uint64{},
				"samples":     1,
				"warmup":      0,
				"repeat":      1,
				"iters":       1,
			})
			if serr != nil {
				resetSession()
				rep.Cases[tc.ID] = CaseResult{Status: "error", ExpectTrap: true, Error: "sanity check transport error: " + trimErr(serr.Error())}
				rep.Failed++
				continue
			}
			if !sanityResp.OK || !matchesExpected(sanityResp.Results, sanityWant) {
				_, _ = sess.Send(map[string]any{"op": "drop", "module_id": comp.ModuleID, "instance_id": inst.InstanceID})
				rep.Cases[tc.ID] = CaseResult{
					Status:     "unsupported",
					ExpectTrap: true,
					Got:        sanityResp.Results,
					Expected:   sanityWant,
					Error:      "sanity export failed before trap check: " + trimErr(sanityResp.Error),
				}
				rep.Unsupported++
				continue
			}
		}

		callResp, err := sess.Send(map[string]any{
			"op":          "call",
			"instance_id": inst.InstanceID,
			"export":      tc.Export,
			"args":        args,
			"samples":     1,
			"warmup":      0,
			"repeat":      1,
			"iters":       1,
		})
		if err != nil {
			resetSession()
			rep.Cases[tc.ID] = CaseResult{Status: "error", ExpectTrap: tc.ExpectTrap, Error: trimErr(err.Error())}
			rep.Failed++
			continue
		}
		_, _ = sess.Send(map[string]any{"op": "drop", "module_id": comp.ModuleID, "instance_id": inst.InstanceID})

		if !callResp.OK && callResp.Status == "timeout" {
			rep.Cases[tc.ID] = CaseResult{Status: "error", ExpectTrap: tc.ExpectTrap, Error: "call timed out: " + trimErr(callResp.Error)}
			rep.Failed++
			continue
		}

		if tc.ExpectTrap {
			if !callResp.OK {
				errLow := strings.ToLower(callResp.Error)
				if callResp.Status == "unsupported" || strings.Contains(errLow, "export not found") || strings.Contains(errLow, "unknown export") || strings.Contains(errLow, "not supported") {
					rep.Cases[tc.ID] = CaseResult{Status: "unsupported", ExpectTrap: true, Error: trimErr(callResp.Error)}
					rep.Unsupported++
				} else {
					rep.Cases[tc.ID] = CaseResult{Status: "pass", ExpectTrap: true}
					rep.Passed++
				}
			} else {
				rep.Cases[tc.ID] = CaseResult{
					Status:     "fail",
					ExpectTrap: true,
					Got:        callResp.Results,
					Error:      "expected trap, but call succeeded",
				}
				rep.Failed++
			}
			continue
		}

		if !callResp.OK {
			errLow := strings.ToLower(callResp.Error)
			if callResp.Status == "unsupported" || strings.Contains(errLow, "export not found") || strings.Contains(errLow, "not supported") {
				rep.Cases[tc.ID] = CaseResult{
					Status:   "unsupported",
					Expected: tc.Expected,
					Error:    trimErr(callResp.Error),
				}
				rep.Unsupported++
			} else {
				rep.Cases[tc.ID] = CaseResult{
					Status:   "fail",
					Expected: tc.Expected,
					Error:    trimErr(callResp.Error),
				}
				rep.Failed++
			}
			continue
		}

		if matchesExpected(callResp.Results, tc.Expected) {
			rep.Cases[tc.ID] = CaseResult{Status: "pass", Got: callResp.Results, Expected: tc.Expected}
			rep.Passed++
		} else {
			rep.Cases[tc.ID] = CaseResult{
				Status:   "fail",
				Got:      callResp.Results,
				Expected: tc.Expected,
				Error:    fmt.Sprintf("mismatch: got %v, want %v", callResp.Results, tc.Expected),
			}
			rep.Failed++
		}
	}

	rep.DurationMs = time.Since(start).Milliseconds()
	return rep, nil
}

func trimErr(s string) string {
	s = strings.TrimSpace(s)
	if idx := strings.IndexByte(s, '\n'); idx > 0 {
		s = s[:idx]
	}
	if len(s) > 200 {
		return s[:200] + "..."
	}
	return s
}
