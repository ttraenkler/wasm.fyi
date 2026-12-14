package machine

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// Owner identifies the maintainer or organization hosting a physical benchmark machine.
type Owner struct {
	GitHub string `json:"github"`
	Name   string `json:"name,omitempty"`
}

// CacheSpec describes CPU cache sizes in bytes.
type CacheSpec struct {
	L1IBytes int64 `json:"l1i_bytes,omitempty"`
	L1DBytes int64 `json:"l1d_bytes,omitempty"`
	L2Bytes  int64 `json:"l2_bytes,omitempty"`
	L3Bytes  int64 `json:"l3_bytes,omitempty"`
}

// HardwareSpec describes the physical hardware of a declared benchmark machine.
type HardwareSpec struct {
	Model             string    `json:"model,omitempty"`
	CPU               string    `json:"cpu"`
	Microarchitecture string    `json:"microarchitecture,omitempty"`
	CoresTotal        int       `json:"cores_total"`
	CoresPerformance  int       `json:"cores_performance,omitempty"`
	CoresEfficiency   int       `json:"cores_efficiency,omitempty"`
	Threads           int       `json:"threads,omitempty"`
	SMT               string    `json:"smt,omitempty"`
	Cache             CacheSpec `json:"cache,omitempty"`
	MemoryBytes       int64     `json:"memory_bytes,omitempty"`
	MemoryType        string    `json:"memory_type,omitempty"`
}

// BenchmarkPolicy describes how benchmarks are executed on this host.
type BenchmarkPolicy struct {
	PinnedCPU        string `json:"pinned_cpu,omitempty"`
	Governor         string `json:"governor,omitempty"`
	Turbo            string `json:"turbo,omitempty"`
	PerfAvailable    bool   `json:"perf_available"`
	PowerRequirement string `json:"power_requirement,omitempty"`
}

// Declaration is a canonical machine definition loaded from machines/<tier>/*.json.
type Declaration struct {
	ID              string          `json:"id"`
	Slug            string          `json:"slug"`
	Tier            string          `json:"tier"`
	Name            string          `json:"name"`
	Label           string          `json:"label"`
	Owner           Owner           `json:"owner"`
	Type            string          `json:"type"`
	Status          string          `json:"status"`
	Default         bool            `json:"default,omitempty"`
	OS              string          `json:"os"`
	Arch            string          `json:"arch"`
	Kernel          string          `json:"kernel,omitempty"`
	Hardware        HardwareSpec    `json:"hardware"`
	BenchmarkPolicy BenchmarkPolicy `json:"benchmark_policy"`
	Notes           []string        `json:"notes,omitempty"`
	SourceFile      string          `json:"-"`
}

// ToInfo converts a Declaration into a runtime Info record, optionally merging over probed values.
func (d Declaration) ToInfo(base Info) Info {
	info := base
	if d.ID != "" {
		info.ID = d.ID
	}
	if d.Label != "" {
		info.Label = d.Label
	} else if info.Label == "" && d.Name != "" {
		info.Label = fmt.Sprintf("%s · %s/%s", d.Name, d.OS, d.Arch)
	}
	if d.OS != "" {
		info.OS = d.OS
	}
	if d.Arch != "" {
		info.Arch = d.Arch
	}
	if d.Kernel != "" && info.Kernel == "" {
		info.Kernel = d.Kernel
	}
	if d.Hardware.CPU != "" {
		info.CPU = d.Hardware.CPU
	}
	if d.Hardware.CoresTotal > 0 {
		info.Cores = d.Hardware.CoresTotal
	}
	if d.BenchmarkPolicy.PinnedCPU != "" && info.PinnedCPU == "" {
		info.PinnedCPU = d.BenchmarkPolicy.PinnedCPU
	}
	if d.BenchmarkPolicy.Governor != "" && info.Governor == "" {
		info.Governor = d.BenchmarkPolicy.Governor
	}
	if d.BenchmarkPolicy.Turbo != "" && info.Turbo == "" {
		info.Turbo = d.BenchmarkPolicy.Turbo
	}
	if d.Hardware.SMT != "" && info.SMT == "" {
		info.SMT = d.Hardware.SMT
	}
	return info
}

func tierRank(tier string) int {
	switch tier {
	case "official":
		return 0
	case "author":
		return 1
	case "community":
		return 2
	default:
		return 3
	}
}

// Discover loads all machine declarations from machines/<tier>/*.json, skipping schema.json.
func Discover(dir string) ([]Declaration, error) {
	if dir == "" {
		return nil, nil
	}
	st, err := os.Stat(dir)
	if err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, err
	}
	if !st.IsDir() {
		return nil, fmt.Errorf("machines path %s is not a directory", dir)
	}

	var out []Declaration
	seen := map[string]string{}
	err = filepath.WalkDir(dir, func(path string, entry fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() {
			return nil
		}
		name := entry.Name()
		if !strings.HasSuffix(name, ".json") || name == "schema.json" {
			return nil
		}
		raw, err := os.ReadFile(path)
		if err != nil {
			return fmt.Errorf("read %s: %w", path, err)
		}
		var decl Declaration
		if err := json.Unmarshal(raw, &decl); err != nil {
			return fmt.Errorf("parse %s: %w", path, err)
		}
		if decl.ID == "" {
			return fmt.Errorf("%s: missing required field \"id\"", path)
		}
		if prev, dup := seen[decl.ID]; dup {
			return fmt.Errorf("duplicate machine id %q in %s and %s", decl.ID, prev, path)
		}
		seen[decl.ID] = path
		rel, _ := filepath.Rel(dir, path)
		parts := strings.Split(filepath.ToSlash(rel), "/")
		if decl.Tier == "" && len(parts) > 1 {
			decl.Tier = parts[0]
		}
		if decl.Slug == "" {
			if decl.Tier != "" {
				decl.Slug = slugify(decl.Tier + "-" + decl.ID)
			} else {
				decl.Slug = slugify(decl.ID)
			}
		}
		decl.SourceFile = filepath.ToSlash(rel)
		out = append(out, decl)
		return nil
	})
	if err != nil {
		return nil, err
	}

	sort.Slice(out, func(i, j int) bool {
		if out[i].Default != out[j].Default {
			return out[i].Default
		}
		if ti, tj := tierRank(out[i].Tier), tierRank(out[j].Tier); ti != tj {
			return ti < tj
		}
		if out[i].Status != out[j].Status {
			return out[i].Status == "active"
		}
		return out[i].ID < out[j].ID
	})
	return out, nil
}
