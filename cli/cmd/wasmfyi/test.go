package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/adapter"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/corpus"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/runner"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/ui"
)

type workloadCheck struct {
	Workload   string   `json:"workload"`
	Status     string   `json:"status"`
	Error      string   `json:"error,omitempty"`
	Mismatch   bool     `json:"mismatch,omitempty"`
	Expected   []string `json:"expected"`
	Received   []string `json:"received"`
	DurationMS float64  `json:"duration_ms"`
}

type engineChecks struct {
	Engine     string          `json:"engine"`
	Status     string          `json:"status"`
	Tests      []workloadCheck `json:"tests"`
	DurationMS float64         `json:"duration_ms"`
}

type workloadTimes struct {
	Min  float64 `json:"min"`
	Mean float64 `json:"mean"`
	Max  float64 `json:"max"`
}

type workloadTestReport struct {
	Suites          []engineChecks `json:"suites"`
	Passed          int            `json:"passed"`
	Failed          int            `json:"failed"`
	Interrupted     bool           `json:"interrupted"`
	DurationMS      float64        `json:"duration_ms"`
	WorkloadTimesMS *workloadTimes `json:"workload_times_ms,omitempty"`
}

func cmdTest(args []string) int {
	fs := flag.NewFlagSet("test", flag.ContinueOnError)
	var engines, selectors string
	fs.StringVar(&engines, "engines", "", "comma-separated adapter/backend selectors")
	fs.StringVar(&engines, "e", "", "alias for --engines")
	fs.StringVar(&selectors, "corpora", "", "comma-separated workload IDs, families, or suites")
	fs.StringVar(&selectors, "c", "", "alias for --corpora")
	adaptersDir := fs.String("adapters", findEnginesDir(), "engines/adapters directory")
	corporaDir := fs.String("corpora-dir", findRepoDir("corpora"), "corpora directory")
	origin := fs.String("origin", "https://wasm.fyi", "origin for missing public artifacts")
	timeout := fs.Duration("timeout", 30*time.Second, "execution timeout per test")
	list := fs.Bool("list", false, "list selected workload IDs without running them")
	verbose := fs.Bool("verbose", false, "print passing workload names")
	jsonOut := fs.Bool("json", false, "emit a machine-readable report")
	fs.Usage = func() {
		fmt.Printf("%s wasmfyi test [flags] [workload ...]\n\n", ui.Bold("Usage:"))
		fmt.Println("Check one invocation per engine and workload against the corpus manifest.")
		fmt.Println("Omit -e to pick engines in a terminal. Workloads default to the public corpus.")
		fmt.Println()
		fs.SetOutput(os.Stdout)
		fs.PrintDefaults()
		fs.SetOutput(os.Stderr)
		fmt.Println("\nExamples:")
		fmt.Println("  wasmfyi test -e v8,wazero -c calls")
		fmt.Println("  wasmfyi test -e v8 --verbose json-as-twitter-parse")
		fmt.Println("  wasmfyi test --list -c text")
	}
	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	ui.JSONMode = *jsonOut
	if *timeout <= 0 {
		ui.Usage("--timeout must be greater than zero")
	}
	corpusRoot, err := filepath.Abs(*corporaDir)
	if err != nil {
		ui.Fatal("resolve corpora path: %v", err)
	}
	if err := corpus.EnsureManifest(corpusRoot, *origin); err != nil {
		ui.Fatal("fetch corpora manifest: %v", err)
	}
	manifest, err := corpus.LoadWithScorp(corpusRoot)
	if err != nil {
		ui.Fatal("load corpora manifest: %v", err)
	}
	selected := fs.Args()
	if selectors != "" {
		selected = append(strings.Split(selectors, ","), selected...)
	}
	workloads, err := manifest.Resolve(selected)
	if err != nil {
		ui.UsageHint("Run `wasmfyi test --list` for workload IDs.", "%v", err)
	}
	if len(workloads) == 0 {
		ui.Usage("no workloads selected")
	}
	if *list {
		ids := make([]string, 0, len(workloads))
		for _, w := range workloads {
			ids = append(ids, w.ID)
		}
		if *jsonOut {
			if err := json.NewEncoder(os.Stdout).Encode(ids); err != nil {
				ui.Fatal("write workload list: %v", err)
			}
		} else {
			fmt.Println(strings.Join(ids, "\n"))
		}
		return 0
	}

	manifests, err := adapter.Discover(*adaptersDir)
	if err != nil {
		ui.Fatal("discover adapters: %v", err)
	}
	engineIDs := strings.Split(engines, ",")
	if engines == "" {
		if *jsonOut {
			ui.Usage("pass -e <adapter> with --json")
		}
		var items []ui.PickItem
		for _, t := range adapter.AllTargets(manifests) {
			items = append(items, ui.PickItem{
				ID: t.CanonicalID, Label: t.CanonicalID, Detail: t.Backend.Kind, Recommended: t.IsReady(),
			})
		}
		engineIDs, err = ui.MultiSelect("Select engines to test", items)
		if err != nil {
			ui.UsageHint("Pass -e <adapter> or run `wasmfyi adapters` for available engines.", "%v", err)
		}
	}
	targets, err := adapter.ResolveSelectors(manifests, engineIDs)
	if err != nil {
		ui.UsageHint("Run `wasmfyi adapters` for available engines.", "%v", err)
	}
	if len(targets) == 0 {
		ui.Usage("no engines selected")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	return runWorkloadTests(ctx, targets, workloads, *origin, *timeout, *verbose, *jsonOut)
}

func runWorkloadTests(ctx context.Context, targets []adapter.Target, workloads []corpus.Workload, origin string, timeout time.Duration, verbose, jsonOut bool) int {
	start := time.Now()
	report := workloadTestReport{Suites: make([]engineChecks, 0, len(targets))}
	passedEngines, failedEngines := 0, 0
	artifacts := make(map[string]error, len(workloads))

	if !jsonOut {
		fmt.Printf("\n%s  %s\n\n", ui.Bold("wasmfyi test"), ui.Dim(fmt.Sprintf("%d engine(s) · %d workload(s)", len(targets), len(workloads))))
	}
	for _, target := range targets {
		if ctx.Err() != nil {
			break
		}
		suiteStart := time.Now()
		suite := engineChecks{Engine: target.CanonicalID, Status: "pass", Tests: make([]workloadCheck, 0, len(workloads))}
		var setupErr error
		if !target.IsReady() {
			setupErr = fmt.Errorf("adapter unavailable (run `wasmfyi adapters build %s`)", target.CanonicalID)
		}
		for _, workload := range workloads {
			if ctx.Err() != nil {
				break
			}
			if !jsonOut && ui.StdoutColor {
				ui.ProgressLine(os.Stdout, fmt.Sprintf(" %s  %s › %s", ui.Cyan("RUN "), target.CanonicalID, workload.ID))
			}
			testStart := time.Now()
			check := workloadCheck{Workload: workload.ID, Status: "pass", Expected: workload.Expected}
			err := setupErr
			if err == nil {
				if _, ok := artifacts[workload.ID]; !ok {
					if workload.Suite == "scorp" {
						artifacts[workload.ID] = corpus.VerifyFile(workload)
					} else {
						artifacts[workload.ID] = corpus.EnsureDownloaded(workload, origin)
					}
				}
				if artifactErr := artifacts[workload.ID]; artifactErr != nil {
					err = fmt.Errorf("artifact: %w", artifactErr)
				} else {
					testCtx, cancel := context.WithTimeout(ctx, timeout)
					check.Received, err = runner.CheckWorkload(testCtx, target, workload)
					cancel()
				}
			}
			check.DurationMS = float64(time.Since(testStart)) / float64(time.Millisecond)
			switch {
			case ctx.Err() != nil:
				check.Status = "interrupted"
				suite.Status = "interrupted"
			case err != nil:
				check.Status = "fail"
				check.Error = err.Error()
				check.Mismatch = errors.Is(err, runner.ErrOutputMismatch)
				suite.Status = "fail"
				report.Failed++
			default:
				report.Passed++
			}
			suite.Tests = append(suite.Tests, check)
		}
		suite.DurationMS = float64(time.Since(suiteStart)) / float64(time.Millisecond)
		report.Suites = append(report.Suites, suite)
		switch suite.Status {
		case "pass":
			passedEngines++
		case "fail":
			failedEngines++
		}
		if !jsonOut {
			ui.FinishProgress(os.Stdout)
			printEngineChecks(suite, verbose)
		}
	}
	report.Interrupted = ctx.Err() != nil
	report.DurationMS = float64(time.Since(start)) / float64(time.Millisecond)
	report.WorkloadTimesMS = summarizeWorkloadTimes(report.Suites)
	if jsonOut {
		encoder := json.NewEncoder(os.Stdout)
		encoder.SetIndent("", "  ")
		if err := encoder.Encode(report); err != nil {
			ui.Fatal("write test report: %v", err)
		}
	} else {
		fmt.Println()
		printTestSummary("Engines", testCounts(passedEngines, failedEngines, len(targets)))
		printTestSummary("Workloads", testCounts(report.Passed, report.Failed, len(targets)*len(workloads)))
		printTestSummary("Time", ui.FormatDurationNs(report.DurationMS*1e6)+" total")
		if times := report.WorkloadTimesMS; times != nil {
			printTestSummary("Workload time", fmt.Sprintf("%s min, %s mean, %s max",
				ui.FormatDurationNs(times.Min*1e6), ui.FormatDurationNs(times.Mean*1e6), ui.FormatDurationNs(times.Max*1e6)))
		}
	}
	if report.Interrupted {
		return 130
	}
	if report.Failed > 0 {
		return 1
	}
	return 0
}

func summarizeWorkloadTimes(suites []engineChecks) *workloadTimes {
	var times workloadTimes
	var sum float64
	count := 0
	for _, suite := range suites {
		for _, check := range suite.Tests {
			if check.Status == "interrupted" {
				continue
			}
			if count == 0 {
				times.Min = check.DurationMS
			}
			times.Min = min(times.Min, check.DurationMS)
			times.Max = max(times.Max, check.DurationMS)
			sum += check.DurationMS
			count++
		}
	}
	if count == 0 {
		return nil
	}
	times.Mean = sum / float64(count)
	return &times
}

func printTestSummary(label, value string) {
	fmt.Printf("%s %s\n", ui.Bold(fmt.Sprintf("%-13s", label)), value)
}

func printEngineChecks(suite engineChecks, verbose bool) {
	badge := ui.TestBadge(suite.Status)
	fmt.Printf("%s %s %s\n", badge, ui.Bold(suite.Engine), ui.Dim("("+ui.FormatDurationNs(suite.DurationMS*1e6)+")"))
	for _, check := range suite.Tests {
		switch check.Status {
		case "pass":
			if verbose {
				fmt.Printf("   %s %s %s\n", ui.Green("✓"), check.Workload, ui.Dim("("+ui.FormatDurationNs(check.DurationMS*1e6)+")"))
			}
		case "interrupted":
			fmt.Printf("   %s %s\n", ui.Yellow("!"), check.Workload)
		case "fail":
			fmt.Printf("   %s %s\n", ui.Red("✗"), check.Workload)
			fmt.Printf("     %s\n", check.Error)
			if check.Mismatch {
				fmt.Printf("     %s %q\n     %s %q\n", ui.Green("Expected"), check.Expected, ui.Red("Received"), check.Received)
			}
		}
	}
}

func testCounts(passed, failed, total int) string {
	var parts []string
	if failed > 0 {
		parts = append(parts, ui.Red(fmt.Sprintf("%d failed", failed)))
	}
	if passed > 0 {
		parts = append(parts, ui.Green(fmt.Sprintf("%d passed", passed)))
	}
	if pending := total - passed - failed; pending > 0 {
		parts = append(parts, ui.Yellow(fmt.Sprintf("%d unfinished", pending)))
	}
	parts = append(parts, fmt.Sprintf("%d total", total))
	return strings.Join(parts, ", ")
}
