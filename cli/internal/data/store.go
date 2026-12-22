// Package data manages the compact JSON benchmark database (wasm-fyi/data),
// shallow git sync, raw sample storage, and live statistical aggregations.
package data

import (
	"compress/gzip"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/adapter"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/corpus"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/features"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/machine"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/runner"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/stats"
)

const DefaultDataRepoSSH = "git@github.com:wasm-fyi/data.git"
const DefaultDataRepoHTTPS = "https://github.com/wasm-fyi/data.git"

// Store represents a local checkout or directory of compact JSON benchmark reports.
type Store struct {
	Dir string
}

// Open returns a Store rooted at dir, creating it if needed.
func Open(dir string) *Store {
	return &Store{Dir: dir}
}

// SyncGit performs a shallow non-deep clone (--depth 1) or shallow pull of wasm-fyi/data.
func (s *Store) SyncGit(repoURL string, stdout, stderr io.Writer) error {
	if repoURL == "" {
		repoURL = DefaultDataRepoSSH
	}
	gitDir := filepath.Join(s.Dir, ".git")
	if _, err := os.Stat(gitDir); err == nil {
		fetch := exec.Command("git", "-C", s.Dir, "fetch", "--depth=1", "origin")
		fetch.Stdout = stdout
		fetch.Stderr = stderr
		if err := fetch.Run(); err != nil {
			return err
		}
		reset := exec.Command("git", "-C", s.Dir, "reset", "--hard", "FETCH_HEAD")
		reset.Stdout = stdout
		reset.Stderr = stderr
		return reset.Run()
	}
	if err := os.MkdirAll(filepath.Dir(s.Dir), 0o755); err != nil {
		return err
	}
	cmd := exec.Command("git", "clone", "--depth=1", repoURL, s.Dir)
	cmd.Stdout = stdout
	cmd.Stderr = stderr
	return cmd.Run()
}

// SyncHTTP pulls the public index and compact latest JSON reports from a live wasm.fyi origin.
func (s *Store) SyncHTTP(origin string) (int, error) {
	if origin == "" {
		origin = "https://wasm.fyi"
	}
	origin = strings.TrimRight(origin, "/")
	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Get(origin + "/api/v1/index.json")
	if err != nil {
		return 0, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return 0, fmt.Errorf("fetch index: HTTP %d", resp.StatusCode)
	}
	var idx struct {
		Machines []struct {
			ID      string   `json:"id"`
			Engines []string `json:"engines"`
		} `json:"machines"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&idx); err != nil {
		return 0, err
	}
	count := 0
	for _, m := range idx.Machines {
		for _, eng := range m.Engines {
			r, err := client.Get(fmt.Sprintf("%s/api/v1/results/%s/%s.json", origin, m.ID, eng))
			if err != nil || r.StatusCode != 200 {
				if r != nil {
					r.Body.Close()
				}
				continue
			}
			body, err := io.ReadAll(r.Body)
			r.Body.Close()
			if err != nil {
				continue
			}
			dst := filepath.Join(s.Dir, "results", m.ID, "latest", eng+".json")
			if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
				return count, err
			}
			if err := os.WriteFile(dst, body, 0o644); err != nil {
				return count, err
			}
			count++
		}
	}
	return count, nil
}

// MergeHistoryReport merges rep.Results into existing gzipped dated history snapshots
// (preserving all other workloads and metadata) or creates them if absent.
func (s *Store) MergeHistoryReport(rep *runner.EngineReport, dates []string) ([]string, error) {
	mid := rep.Machine.ID
	eid := rep.Engine.ID
	var written []string
	for _, dateTag := range dates {
		dateTag = strings.TrimSpace(dateTag)
		if dateTag == "" {
			continue
		}
		histPath := filepath.Join(s.Dir, "results", mid, "history", dateTag, eid+".json.gz")
		var merged runner.EngineReport
		if existing, err := readGzipReport(histPath); err == nil && existing != nil {
			merged = *existing
			if merged.Results == nil {
				merged.Results = map[string]runner.WorkloadResult{}
			}
			for k, v := range rep.Results {
				merged.Results[k] = v
			}
			if rep.Scorp != nil {
				merged.Scorp = rep.Scorp
			}
		} else {
			merged = *rep
			merged.GeneratedAt = dateTag + "T00:00:00Z"
		}
		compact, err := json.Marshal(&merged)
		if err != nil {
			return written, err
		}
		compact = append(compact, '\n')
		if err := os.MkdirAll(filepath.Dir(histPath), 0o755); err != nil {
			return written, err
		}
		hf, err := os.Create(histPath)
		if err != nil {
			return written, err
		}
		gz, _ := gzip.NewWriterLevel(hf, gzip.BestCompression)
		if _, err := gz.Write(compact); err != nil {
			_ = gz.Close()
			_ = hf.Close()
			return written, err
		}
		_ = gz.Close()
		_ = hf.Close()
		written = append(written, histPath)
	}
	return written, nil
}

// MergeReport merges rep.Results into an existing latest report (and raw samples)
// without overwriting other workloads.
func (s *Store) MergeReport(rep *runner.EngineReport, raw *runner.RawReport) (summaryPath, rawPath string, err error) {
	mid := rep.Machine.ID
	eid := rep.Engine.ID
	latestPath := filepath.Join(s.Dir, "results", mid, "latest", eid+".json")

	var merged runner.EngineReport
	if rawBytes, rerr := os.ReadFile(latestPath); rerr == nil {
		if jerr := json.Unmarshal(rawBytes, &merged); jerr == nil && merged.Results != nil {
			for k, v := range rep.Results {
				merged.Results[k] = v
			}
			if rep.Scorp != nil {
				merged.Scorp = rep.Scorp
			}
		} else {
			merged = *rep
		}
	} else {
		merged = *rep
	}

	compact, err := json.Marshal(&merged)
	if err != nil {
		return "", "", err
	}
	compact = append(compact, '\n')
	if err := os.MkdirAll(filepath.Dir(latestPath), 0o755); err != nil {
		return "", "", err
	}
	if err := os.WriteFile(latestPath, compact, 0o644); err != nil {
		return "", "", err
	}

	// If today's history snapshot already exists, merge into it too (do not create a partial one).
	dateTag := time.Now().UTC().Format("2006-01-02")
	histPath := filepath.Join(s.Dir, "results", mid, "history", dateTag, eid+".json.gz")
	if _, serr := os.Stat(histPath); serr == nil {
		_, _ = s.MergeHistoryReport(rep, []string{dateTag})
	}

	if raw != nil {
		rawPath = filepath.Join(s.Dir, "raw", mid, eid+".json.gz")
		var mergedRaw runner.RawReport
		if existingRaw, rerr := readGzipRawReport(rawPath); rerr == nil && existingRaw != nil && existingRaw.Samples != nil {
			mergedRaw = *existingRaw
			for k, v := range raw.Samples {
				mergedRaw.Samples[k] = v
			}
		} else {
			mergedRaw = *raw
		}
		if err := os.MkdirAll(filepath.Dir(rawPath), 0o755); err != nil {
			return latestPath, "", err
		}
		f, err := os.Create(rawPath)
		if err != nil {
			return latestPath, "", err
		}
		gz, _ := gzip.NewWriterLevel(f, gzip.BestCompression)
		if err := json.NewEncoder(gz).Encode(&mergedRaw); err != nil {
			_ = gz.Close()
			_ = f.Close()
			return latestPath, "", err
		}
		_ = gz.Close()
		_ = f.Close()
	}

	return latestPath, rawPath, nil
}

func readGzipReport(path string) (*runner.EngineReport, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	gz, err := gzip.NewReader(f)
	if err != nil {
		return nil, err
	}
	defer gz.Close()
	var rep runner.EngineReport
	if err := json.NewDecoder(gz).Decode(&rep); err != nil {
		return nil, err
	}
	return &rep, nil
}

func readGzipRawReport(path string) (*runner.RawReport, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	gz, err := gzip.NewReader(f)
	if err != nil {
		return nil, err
	}
	defer gz.Close()
	var rep runner.RawReport
	if err := json.NewDecoder(gz).Decode(&rep); err != nil {
		return nil, err
	}
	return &rep, nil
}

// SaveHistoryReport writes gzipped dated history snapshots for one or more YYYY-MM-DD dates without overwriting latest/.
func (s *Store) SaveHistoryReport(rep *runner.EngineReport, dates []string) ([]string, error) {
	mid := rep.Machine.ID
	eid := rep.Engine.ID
	var written []string
	for _, dateTag := range dates {
		dateTag = strings.TrimSpace(dateTag)
		if dateTag == "" {
			continue
		}
		clone := *rep
		clone.GeneratedAt = dateTag + "T00:00:00Z"
		compact, err := json.Marshal(&clone)
		if err != nil {
			return written, err
		}
		compact = append(compact, '\n')
		histPath := filepath.Join(s.Dir, "results", mid, "history", dateTag, eid+".json.gz")
		if err := os.MkdirAll(filepath.Dir(histPath), 0o755); err != nil {
			return written, err
		}
		hf, err := os.Create(histPath)
		if err != nil {
			return written, err
		}
		gz, _ := gzip.NewWriterLevel(hf, gzip.BestCompression)
		if _, err := gz.Write(compact); err != nil {
			_ = gz.Close()
			_ = hf.Close()
			return written, err
		}
		_ = gz.Close()
		_ = hf.Close()
		written = append(written, histPath)
	}
	return written, nil
}

// SaveReport writes a compact JSON report (latest + dated history snapshot) and gzipped raw samples.
func (s *Store) SaveReport(rep *runner.EngineReport, raw *runner.RawReport) (summaryPath, rawPath string, err error) {
	mid := rep.Machine.ID
	eid := rep.Engine.ID
	dateTag := time.Now().UTC().Format("2006-01-02")

	// Compact JSON (no unnecessary indentation whitespace -> tiny repo footprint).
	compact, err := json.Marshal(rep)
	if err != nil {
		return "", "", err
	}
	compact = append(compact, '\n')

	latestPath := filepath.Join(s.Dir, "results", mid, "latest", eid+".json")
	if err := os.MkdirAll(filepath.Dir(latestPath), 0o755); err != nil {
		return "", "", err
	}
	if err := os.WriteFile(latestPath, compact, 0o644); err != nil {
		return "", "", err
	}

	histPath := filepath.Join(s.Dir, "results", mid, "history", dateTag, eid+".json.gz")
	if err := os.MkdirAll(filepath.Dir(histPath), 0o755); err != nil {
		return latestPath, "", err
	}
	if hf, err := os.Create(histPath); err == nil {
		gz, _ := gzip.NewWriterLevel(hf, gzip.BestCompression)
		_, _ = gz.Write(compact)
		_ = gz.Close()
		_ = hf.Close()
	}

	if raw != nil {
		rawPath = filepath.Join(s.Dir, "raw", mid, eid+".json.gz")
		if err := os.MkdirAll(filepath.Dir(rawPath), 0o755); err != nil {
			return latestPath, "", err
		}
		f, err := os.Create(rawPath)
		if err != nil {
			return latestPath, "", err
		}
		gz, _ := gzip.NewWriterLevel(f, gzip.BestCompression)
		if err := json.NewEncoder(gz).Encode(raw); err != nil {
			_ = gz.Close()
			_ = f.Close()
			return latestPath, "", err
		}
		_ = gz.Close()
		_ = f.Close()
	}

	return latestPath, rawPath, nil
}

// SaveFeatureReport writes a compact single-shot feature test report to data/features/<machine>/<engine>.json.
func (s *Store) SaveFeatureReport(rep *features.EngineFeatureReport) (string, error) {
	compact, err := json.Marshal(rep)
	if err != nil {
		return "", err
	}
	compact = append(compact, '\n')
	dst := filepath.Join(s.Dir, "features", rep.MachineID, rep.Engine+".json")
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return "", err
	}
	if err := os.WriteFile(dst, compact, 0o644); err != nil {
		return "", err
	}
	return dst, nil
}

// Dataset holds all loaded reports, adapters, corpora, and a deterministic revision digest.
type Dataset struct {
	Revision       string
	LoadedAt       string
	Adapters       []*adapter.Manifest
	Corpus            *corpus.Manifest
	FeatureCorpus     *features.TestManifest
	FeaturePerfCorpus *corpus.Manifest
	Machines          map[string]machine.Info
	MachineSpecs      map[string]machine.Declaration
	MachineOrder      []string
	Latest            map[string]map[string]*runner.EngineReport            // machineID -> engineID -> report
	History           map[string]map[string]map[string]*runner.EngineReport // machineID -> date -> engineID -> report
	FeatureReports    map[string]map[string]*features.EngineFeatureReport   // machineID -> engineID -> report
	FeaturePerf       map[string]map[string]*runner.EngineReport            // machineID -> engineID -> report
}

// LoadMachineSpecs loads canonical machine declarations from machines/<tier>/*.json
// and overlays them onto ds.Machines while establishing canonical machine ordering.
func (ds *Dataset) LoadMachineSpecs(dir string) error {
	if ds.MachineSpecs == nil {
		ds.MachineSpecs = map[string]machine.Declaration{}
	}
	decls, err := machine.Discover(dir)
	if err != nil {
		return err
	}
	seen := map[string]bool{}
	ds.MachineOrder = ds.MachineOrder[:0]
	for _, d := range decls {
		ds.MachineSpecs[d.ID] = d
		ds.Machines[d.ID] = d.ToInfo(ds.Machines[d.ID])
		ds.MachineOrder = append(ds.MachineOrder, d.ID)
		seen[d.ID] = true
	}
	extra := make([]string, 0)
	for mid := range ds.Latest {
		if !seen[mid] {
			extra = append(extra, mid)
		}
	}
	sort.Strings(extra)
	ds.MachineOrder = append(ds.MachineOrder, extra...)
	return nil
}

// OrderedMachines returns machine IDs that have Latest results, in canonical declared order.
func (ds *Dataset) OrderedMachines() []string {
	out := make([]string, 0, len(ds.Latest))
	seen := map[string]bool{}
	for _, mid := range ds.MachineOrder {
		if _, ok := ds.Latest[mid]; ok {
			out = append(out, mid)
			seen[mid] = true
		}
	}
	extra := make([]string, 0)
	for mid := range ds.Latest {
		if !seen[mid] {
			extra = append(extra, mid)
		}
	}
	sort.Strings(extra)
	return append(out, extra...)
}

// DefaultMachineID returns the declared default machine with Latest results, else the first ordered machine.
func (ds *Dataset) DefaultMachineID() string {
	for _, mid := range ds.OrderedMachines() {
		if spec, ok := ds.MachineSpecs[mid]; ok && spec.Default {
			return mid
		}
	}
	if ordered := ds.OrderedMachines(); len(ordered) > 0 {
		return ordered[0]
	}
	return ""
}

// LoadAll reads every latest and historical JSON report from Store, along with adapters and corpora.
func (s *Store) LoadAll(adaptersDir, corporaDir string) (*Dataset, error) {
	ds := &Dataset{
		LoadedAt:       time.Now().UTC().Format(time.RFC3339),
		Machines:       map[string]machine.Info{},
		MachineSpecs:   map[string]machine.Declaration{},
		Latest:         map[string]map[string]*runner.EngineReport{},
		History:        map[string]map[string]map[string]*runner.EngineReport{},
		FeatureReports: map[string]map[string]*features.EngineFeatureReport{},
		FeaturePerf:    map[string]map[string]*runner.EngineReport{},
	}
	enabledAdapters := map[string]bool{}
	if adaptersDir != "" {
		if list, err := adapter.Discover(adaptersDir); err == nil {
			ds.Adapters = list
			for _, a := range list {
				enabledAdapters[a.ID] = true
			}
		}
	}
	reportEnabled := func(rep *runner.EngineReport) bool {
		if len(enabledAdapters) == 0 {
			return true
		}
		aid := rep.Engine.Adapter
		if aid == "" {
			aid = strings.SplitN(rep.Engine.ID, "-", 2)[0]
		}
		return enabledAdapters[aid]
	}
	if corporaDir != "" {
		if cm, err := corpus.Load(corporaDir); err == nil {
			ds.Corpus = cm
		}
		if fm, err := features.LoadManifest(corporaDir); err == nil {
			ds.FeatureCorpus = fm
		}
		if fpm, err := corpus.Load(filepath.Join(corporaDir, "feature-perf")); err == nil {
			ds.FeaturePerfCorpus = fpm
		}
	}

	h := sha256.New()
	resultsRoot := filepath.Join(s.Dir, "results")
	machEntries, _ := os.ReadDir(resultsRoot)
	for _, me := range machEntries {
		if !me.IsDir() || strings.HasPrefix(me.Name(), ".") {
			continue
		}
		mid := me.Name()
		ds.Latest[mid] = map[string]*runner.EngineReport{}
		ds.History[mid] = map[string]map[string]*runner.EngineReport{}

		latestDir := filepath.Join(resultsRoot, mid, "latest")
		files, _ := os.ReadDir(latestDir)
		for _, fe := range files {
			if fe.IsDir() || (!strings.HasSuffix(fe.Name(), ".json") && !strings.HasSuffix(fe.Name(), ".json.gz")) {
				continue
			}
			b, err := readMaybeGzip(filepath.Join(latestDir, fe.Name()))
			if err != nil {
				continue
			}
			var rep runner.EngineReport
			if err := json.Unmarshal(b, &rep); err != nil {
				continue
			}
			if !reportEnabled(&rep) {
				continue
			}
			h.Write(b)
			ds.Latest[mid][rep.Engine.ID] = &rep
			if _, exists := ds.Machines[mid]; !exists {
				ds.Machines[mid] = rep.Machine
			}
		}

		histDir := filepath.Join(resultsRoot, mid, "history")
		dates, _ := os.ReadDir(histDir)
		for _, de := range dates {
			if !de.IsDir() {
				continue
			}
			date := de.Name()
			ds.History[mid][date] = map[string]*runner.EngineReport{}
			hfiles, _ := os.ReadDir(filepath.Join(histDir, date))
			for _, fe := range hfiles {
				if fe.IsDir() || (!strings.HasSuffix(fe.Name(), ".json") && !strings.HasSuffix(fe.Name(), ".json.gz")) {
					continue
				}
				b, err := readMaybeGzip(filepath.Join(histDir, date, fe.Name()))
				if err != nil {
					continue
				}
				var rep runner.EngineReport
				if err := json.Unmarshal(b, &rep); err != nil {
					continue
				}
				if !reportEnabled(&rep) {
					continue
				}
				ds.History[mid][date][rep.Engine.ID] = &rep
			}
		}
	}

	// Load feature performance benchmark reports from data/feature-perf/results/<machine>/latest/*.json.
	fpRoot := filepath.Join(s.Dir, "feature-perf", "results")
	fpMachs, _ := os.ReadDir(fpRoot)
	for _, me := range fpMachs {
		if !me.IsDir() || strings.HasPrefix(me.Name(), ".") {
			continue
		}
		mid := me.Name()
		ds.FeaturePerf[mid] = map[string]*runner.EngineReport{}
		files, _ := os.ReadDir(filepath.Join(fpRoot, mid, "latest"))
		for _, fe := range files {
			if fe.IsDir() || (!strings.HasSuffix(fe.Name(), ".json") && !strings.HasSuffix(fe.Name(), ".json.gz")) {
				continue
			}
			b, err := readMaybeGzip(filepath.Join(fpRoot, mid, "latest", fe.Name()))
			if err != nil {
				continue
			}
			var rep runner.EngineReport
			if err := json.Unmarshal(b, &rep); err != nil {
				continue
			}
			if !reportEnabled(&rep) {
				continue
			}
			h.Write(b)
			ds.FeaturePerf[mid][rep.Engine.ID] = &rep
		}
	}

	// Load fast single-shot feature test reports from data/features/<machine>/*.json.
	featRoot := filepath.Join(s.Dir, "features")
	featMachs, _ := os.ReadDir(featRoot)
	for _, me := range featMachs {
		if !me.IsDir() || strings.HasPrefix(me.Name(), ".") {
			continue
		}
		mid := me.Name()
		ds.FeatureReports[mid] = map[string]*features.EngineFeatureReport{}
		files, _ := os.ReadDir(filepath.Join(featRoot, mid))
		for _, fe := range files {
			if fe.IsDir() || !strings.HasSuffix(fe.Name(), ".json") {
				continue
			}
			b, err := os.ReadFile(filepath.Join(featRoot, mid, fe.Name()))
			if err != nil {
				continue
			}
			var rep features.EngineFeatureReport
			if err := json.Unmarshal(b, &rep); err != nil {
				continue
			}
			if len(enabledAdapters) > 0 && rep.AdapterID != "" && !enabledAdapters[rep.AdapterID] {
				continue
			}
			h.Write(b)
			ds.FeatureReports[mid][rep.Engine] = &rep
		}
	}

	ds.Revision = hex.EncodeToString(h.Sum(nil))[:16]
	return ds, nil
}

func readMaybeGzip(path string) ([]byte, error) {
	if !strings.HasSuffix(path, ".gz") {
		return os.ReadFile(path)
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	gr, err := gzip.NewReader(f)
	if err != nil {
		return nil, err
	}
	defer gr.Close()
	return io.ReadAll(gr)
}

// EngineRanking is one ranked row in a machine summary for a chosen metric and baseline.
type EngineRanking struct {
	Engine              runner.EngineMetadata `json:"engine"`
	Color               string                `json:"color"`
	Metric              string                `json:"metric"`
	GeomeanRatio        float64               `json:"geomean_ratio"`
	GeomeanCI95         [2]float64            `json:"geomean_ci95"`
	CatWeightedRatio    float64               `json:"cat_weighted_ratio"`
	CatWeightedCI95     [2]float64            `json:"cat_weighted_ci95"`
	PerCategory         map[string]float64    `json:"per_category"`
	Rank                int                   `json:"rank"`
	RankLow             int                   `json:"rank_low"`
	RankHigh            int                   `json:"rank_high"`
	Wins                int                   `json:"wins"`
	Losses              int                   `json:"losses"`
	Ties                int                   `json:"ties"`
	MedianValue         float64               `json:"median_value"`
	Measured             int                   `json:"measured"`
	Failed               int                   `json:"failed"`
	Unstable             int                   `json:"unstable"`
	Total                int                   `json:"total"`
	PairedBaselineCount  int                   `json:"paired_baseline_count"`
	ExcludedHashMismatch int                   `json:"excluded_hash_mismatch,omitempty"`
	InvocationMismatch   bool                  `json:"invocation_mismatch,omitempty"`
	WarmupCounts         map[string]int        `json:"warmup_counts,omitempty"`
	AvgCompileUsPerKB   float64               `json:"avg_compile_us_per_kb,omitempty"`
	AvgPeakRSSBytes     int64                 `json:"avg_peak_rss_bytes,omitempty"`
	AvgExecRSSDelta     int64                 `json:"avg_exec_rss_delta,omitempty"`
	HostToWasmNs        float64               `json:"host_to_wasm_ns,omitempty"`
	WasmToHostNs        float64               `json:"wasm_to_host_ns,omitempty"`
}

// SummaryScope documents the exact benchmark scope, cohort rules, and units of a summary response.
type SummaryScope struct {
	Corpora                 string `json:"corpora"`
	PublicAppWorkloads      int    `json:"public_app_workloads"`
	CallWorkloads           int    `json:"call_workloads"`
	PrivateHoldoutWorkloads int    `json:"private_holdout_workloads,omitempty"`
	HashMatched             bool   `json:"hash_matched"`
	BaselineInvocation      string `json:"baseline_invocation,omitempty"`
	Aggregation             string `json:"aggregation"`
	PassFilter              string `json:"pass_filter"`
	Units                   string `json:"units"`
	Notes                   string `json:"notes"`
}

// MachineSummary is the complete statistically computed leaderboard + matrix summary for one machine.
type MachineSummary struct {
	Revision    string                            `json:"revision,omitempty"`
	MachineID   string                            `json:"machine_id,omitempty"`
	MachineSlug string                            `json:"machine_slug,omitempty"`
	Machine     machine.Info                      `json:"machine"`
	Metric      string                            `json:"metric"`
	Baseline    string                            `json:"baseline"`
	Scope       SummaryScope                      `json:"scope"`
	Rankings    []EngineRanking                   `json:"rankings"`
	Workloads   map[string]map[string]WorkloadCell `json:"workloads"` // workloadID -> engineID -> cell
}

// WorkloadCell is a compact matrix cell for frontend rendering & API consumers.
type WorkloadCell struct {
	Status       string             `json:"status"`
	Value        float64            `json:"v"`
	Min          float64            `json:"min,omitempty"`
	IQR          float64            `json:"iqr,omitempty"`
	P95          float64            `json:"p95,omitempty"`
	CI95         [2]float64         `json:"ci95,omitempty"`
	CV           float64            `json:"cv,omitempty"`
	Unstable     bool               `json:"unstable,omitempty"`
	Warmup       string             `json:"warmup,omitempty"`
	Ratio        float64            `json:"ratio,omitempty"`
	RatioCI95    [2]float64         `json:"ratio_ci95,omitempty"`
	Verdict      string             `json:"verdict,omitempty"`
	PeakRSS      int64              `json:"peak_rss,omitempty"`
	RSSDelta     int64              `json:"rss_delta,omitempty"`
	Instructions int64              `json:"instructions,omitempty"`
	IPC          float64            `json:"ipc,omitempty"`
	Error        string             `json:"error,omitempty"`
}

// ExtractMetric extracts the primary CellSummary and scalar value for a metric key.
// Supported metrics: steady, first, compile, compile_us_per_kb, inst, e2e, rss, rss_delta.
func ExtractMetric(r runner.WorkloadResult, metric string) (val float64, cell *stats.CellSummary) {
	if r.Status != "ok" || !r.ChecksumOK {
		return 0, nil
	}
	switch metric {
	case "compile":
		if r.Compile != nil {
			return r.Compile.Median, r.Compile
		}
	case "compile_us_per_kb":
		return r.CompileUsPerKB, r.Compile
	case "inst":
		if r.Instantiate != nil {
			return r.Instantiate.Median, r.Instantiate
		}
	case "first":
		if r.FirstCall != nil {
			return r.FirstCall.Median, r.FirstCall
		}
	case "startup":
		if r.Compile != nil && r.Instantiate != nil && r.Compile.Median > 0 && r.Instantiate.Median > 0 {
			return r.Compile.Median + r.Instantiate.Median, nil
		}
	case "e2e":
		if r.EndToEnd != nil && r.EndToEnd.Median > 0 {
			return r.EndToEnd.Median, r.EndToEnd
		}
		if r.Compile != nil && r.Instantiate != nil && r.FirstCall != nil && r.Steady != nil &&
			r.Compile.Median > 0 && r.Instantiate.Median > 0 && r.FirstCall.Median > 0 && r.Steady.Median > 0 {
			return r.Compile.Median + r.Instantiate.Median + r.FirstCall.Median + r.Steady.Median, nil
		}
	case "rss":
		if r.PeakRSS > 0 {
			return float64(r.PeakRSS), nil
		}
	case "rss_delta":
		if r.ExecRSSDelta > 0 {
			return float64(r.ExecRSSDelta), nil
		}
		if r.BaselineRSS > 0 && r.PeakRSS > r.BaselineRSS {
			return float64(r.PeakRSS - r.BaselineRSS), nil
		}
		if r.BaselineRSS == 0 && r.PeakRSS > 0 {
			return float64(r.PeakRSS), nil
		}
	default: // "steady"
		if r.Steady != nil {
			return r.Steady.Median, r.Steady
		}
	}
	return 0, nil
}

// ComputeSummary computes rankings, Kalibera & Jones ratios, win/loss/tie counts,
// category-weighted geomeans, and bootstrapped rank intervals for one machine + metric.
func (ds *Dataset) ComputeSummary(machineID, metric, baselineID string) *MachineSummary {
	if metric == "" {
		metric = "steady"
	}
	reports := ds.Latest[machineID]
	if len(reports) == 0 {
		return &MachineSummary{Machine: ds.Machines[machineID], Metric: metric, Baseline: baselineID, Workloads: map[string]map[string]WorkloadCell{}}
	}

	// Build color lookup and workload category lookup.
	colors := map[string]string{}
	for _, a := range ds.Adapters {
		colors[a.ID] = a.Color
	}
	wlCats := map[string]string{}
	wlOrder := []string{}
	if ds.Corpus != nil {
		for _, w := range ds.Corpus.Workloads {
			if strings.HasPrefix(w.ID, "calls/") {
				continue
			}
			wlCats[w.ID] = w.Category
			wlOrder = append(wlOrder, w.ID)
		}
	}
	// Include any custom application workloads present in reports (never FFI call tests).
	seenWL := map[string]bool{}
	for _, id := range wlOrder {
		seenWL[id] = true
	}
	for _, rep := range reports {
		for wid := range rep.Results {
			if strings.HasPrefix(wid, "calls/") {
				continue
			}
			if !seenWL[wid] {
				seenWL[wid] = true
				wlOrder = append(wlOrder, wid)
				wlCats[wid] = "Other"
			}
		}
	}

	// Select baseline engine (prefer user-specified, then v8-default, then first sorted engine).
	engineIDs := make([]string, 0, len(reports))
	for eid := range reports {
		engineIDs = append(engineIDs, eid)
	}
	sort.Strings(engineIDs)
	if baselineID == "" || reports[baselineID] == nil {
		if reports["v8-default"] != nil {
			baselineID = "v8-default"
		} else if reports["v8-turbofan"] != nil {
			baselineID = "v8-turbofan"
		} else {
			baselineID = engineIDs[0]
		}
	}
	baseRep := reports[baselineID]
	normInv := func(inv string) string {
		inv = strings.ToLower(strings.TrimSpace(inv))
		if inv == "" {
			return "embedded"
		}
		return inv
	}
	baseInv := normInv(baseRep.Engine.Invocation)

	matrix := make(map[string]map[string]WorkloadCell, len(wlOrder))
	engineWorkloadRatios := make(map[string]map[string]float64, len(engineIDs))
	rankings := make([]EngineRanking, 0, len(engineIDs))

	for _, eid := range engineIDs {
		rep := reports[eid]
		engineWorkloadRatios[eid] = map[string]float64{}
		var ratios []float64
		var rawVals []float64
		byCat := map[string][]float64{}
		wins, losses, ties, measured, failed, unstable := 0, 0, 0, 0, 0, 0
		pairedBase, hashMismatch := 0, 0
		invMismatch := normInv(rep.Engine.Invocation) != baseInv
		warmupCounts := map[string]int{}
		var sumCompKB float64
		var cntCompKB int
		var sumRSS, sumDelta int64
		var cntRSS, cntDelta int
		var hostToWasm, wasmToHost float64
		if r, ok := rep.Results["calls/host-to-wasm"]; ok && r.Status == "ok" && r.ChecksumOK && r.CallPerOpNs > 0 {
			hostToWasm = r.CallPerOpNs
		}
		if r, ok := rep.Results["calls/wasm-to-host"]; ok && r.Status == "ok" && r.ChecksumOK && r.CallPerOpNs > 0 {
			wasmToHost = r.CallPerOpNs
		}

		for _, wid := range wlOrder {
			r, ok := rep.Results[wid]
			if !ok {
				continue
			}
			if matrix[wid] == nil {
				matrix[wid] = map[string]WorkloadCell{}
			}
			if r.Status != "ok" || !r.ChecksumOK {
				failed++
				matrix[wid][eid] = WorkloadCell{Status: r.Status, Error: r.Error}
				continue
			}
			if r.CompileUsPerKB > 0 {
				sumCompKB += r.CompileUsPerKB
				cntCompKB++
			}
			if r.PeakRSS > 0 {
				sumRSS += r.PeakRSS
				cntRSS++
			}
			if r.ExecRSSDelta > 0 {
				sumDelta += r.ExecRSSDelta
				cntDelta++
			}

			val, cs := ExtractMetric(r, metric)
			if val <= 0 {
				matrix[wid][eid] = WorkloadCell{Status: "na"}
				continue
			}

			cell := WorkloadCell{
				Status:   "ok",
				Value:    val,
				PeakRSS:  r.PeakRSS,
				RSSDelta: r.ExecRSSDelta,
			}
			if r.Perf != nil {
				cell.Instructions = r.Perf.Instructions
				cell.IPC = r.Perf.IPC
			}
			if cs != nil {
				cell.Min = cs.Min
				cell.IQR = cs.IQR
				cell.P95 = cs.P95
				cell.CI95 = cs.CI95
				cell.CV = cs.CV
				cell.Unstable = cs.Unstable
				cell.Warmup = string(cs.Warmup)
				if cs.Warmup != "" {
					warmupCounts[string(cs.Warmup)]++
				}
			}
			if cell.Unstable {
				unstable++
			}
			measured++
			rawVals = append(rawVals, val)

			// Ratio vs baseline (require identical non-empty Wasm SHA-256 hashes; skip unstable cells from headline ratios/rankings).
			if baseR, hasBase := baseRep.Results[wid]; hasBase {
				baseVal, baseCS := ExtractMetric(baseR, metric)
				if baseVal > 0 {
					if r.WasmSHA256 == "" || baseR.WasmSHA256 == "" || r.WasmSHA256 != baseR.WasmSHA256 {
						hashMismatch++
					} else {
						pairedBase++
						var cmp stats.RatioComparison
						if cs != nil && baseCS != nil {
							cmp = stats.CompareSummaryRatio(*cs, *baseCS)
						} else {
							ratio := val / baseVal
							verdict := "tie"
							if ratio < 1.0-stats.TieBand {
								verdict = "win"
							} else if ratio > 1.0+stats.TieBand {
								verdict = "loss"
							}
							cmp = stats.RatioComparison{
								Ratio:   math.Round(ratio*10000) / 10000,
								CI95:    [2]float64{math.Round(ratio*10000) / 10000, math.Round(ratio*10000) / 10000},
								Verdict: verdict,
							}
						}
						cell.Ratio = cmp.Ratio
						cell.RatioCI95 = cmp.CI95
						cell.Verdict = cmp.Verdict
						if !cell.Unstable {
							ratios = append(ratios, cmp.Ratio)
							cat := wlCats[wid]
							if cat == "" {
								cat = "Other"
							}
							byCat[cat] = append(byCat[cat], cmp.Ratio)
							engineWorkloadRatios[eid][wid] = cmp.Ratio
							switch cmp.Verdict {
							case "win":
								wins++
							case "loss":
								losses++
							default:
								ties++
							}
						}
					}
				}
			}

			matrix[wid][eid] = cell
		}

		gm, gmCI := stats.GeomeanCI(ratios, 1000, 42)
		catGM, catCI, perCat := stats.CategoryWeightedGeomean(byCat, 1000, 42)

		row := EngineRanking{
			Engine:            rep.Engine,
			Color:             colors[rep.Engine.Adapter],
			Metric:            metric,
			GeomeanRatio:      gm,
			GeomeanCI95:       gmCI,
			CatWeightedRatio:  catGM,
			CatWeightedCI95:   catCI,
			PerCategory:       perCat,
			Wins:              wins,
			Losses:            losses,
			Ties:              ties,
			MedianValue:       math.Round(stats.Median(rawVals)*100) / 100,
			Measured:             measured,
			Failed:               failed,
			Unstable:             unstable,
			Total:                len(wlOrder),
			PairedBaselineCount:  pairedBase,
			ExcludedHashMismatch: hashMismatch,
			InvocationMismatch:   invMismatch,
			WarmupCounts:         warmupCounts,
			HostToWasmNs:      hostToWasm,
			WasmToHostNs:      wasmToHost,
		}
		if cntCompKB > 0 {
			row.AvgCompileUsPerKB = math.Round((sumCompKB/float64(cntCompKB))*100) / 100
		}
		if cntRSS > 0 {
			row.AvgPeakRSSBytes = sumRSS / int64(cntRSS)
		}
		if cntDelta > 0 {
			row.AvgExecRSSDelta = sumDelta / int64(cntDelta)
		}
		rankings = append(rankings, row)
	}

	// Bootstrap rank intervals across workloads.
	rankIntervals := stats.BootstrapRankIntervals(engineWorkloadRatios, 1000, 42)
	for i := range rankings {
		if ri, ok := rankIntervals[rankings[i].Engine.ID]; ok {
			rankings[i].Rank = ri.Point
			rankings[i].RankLow = ri.RankLow
			rankings[i].RankHigh = ri.RankHi
		}
	}
	sort.Slice(rankings, func(i, j int) bool {
		a, b := rankings[i], rankings[j]
		if a.CatWeightedRatio == 0 && b.CatWeightedRatio == 0 {
			return a.Engine.ID < b.Engine.ID
		}
		if a.CatWeightedRatio == 0 {
			return false
		}
		if b.CatWeightedRatio == 0 {
			return true
		}
		return a.CatWeightedRatio < b.CatWeightedRatio
	})

	slug := machineID
	if spec, ok := ds.MachineSpecs[machineID]; ok && spec.Slug != "" {
		slug = spec.Slug
	}
	pubApp, privCnt := len(wlOrder), 0
	for _, rep := range reports {
		if rep.Scorp != nil && rep.Scorp.CorpusCount > privCnt {
			privCnt = rep.Scorp.CorpusCount
		}
	}
	unit := "ns"
	switch metric {
	case "rss", "rss_delta":
		unit = "bytes"
	case "compile_us_per_kb":
		unit = "us/KiB"
	}

	return &MachineSummary{
		Revision:    ds.Revision,
		MachineID:   machineID,
		MachineSlug: slug,
		Machine:     ds.Machines[machineID],
		Metric:      metric,
		Baseline:    baselineID,
		Scope: SummaryScope{
			Corpora:                 "public",
			PublicAppWorkloads:      pubApp,
			PrivateHoldoutWorkloads: privCnt,
			HashMatched:             true,
			BaselineInvocation:      baseInv,
			Aggregation:             "category_weighted_geomean_vs_baseline",
			PassFilter:              "per_engine_all_passing",
			Units:                   unit,
			Notes:                   "Public application workload summary (150 standalone pure Wasm 1.0 MVP workloads; host-call FFI tests are excluded from corpus counts and geomeans and reported separately in host_to_wasm_ns/wasm_to_host_ns). Paired baseline ratios require identical non-empty Wasm SHA-256 hashes (mismatches are excluded and reported in excluded_hash_mismatch); engines with a different invocation contract from the baseline are flagged with invocation_mismatch. Use /api/v1/compare for strict paired intersection rankings enforcing both Wasm SHA-256 and invocation contract matching.",
		},
		Rankings:  rankings,
		Workloads: matrix,
	}
}
