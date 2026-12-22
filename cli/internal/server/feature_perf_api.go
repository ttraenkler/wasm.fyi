package server

import (
	"math"
	"net/http"
	"sort"
	"strings"
)

type featurePerfWorkloadMeta struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Kind        string `json:"kind"`
	Description string `json:"description,omitempty"`
	Bytes       int64  `json:"bytes"`
}

type featurePerfFeatureGroup struct {
	ID        string                    `json:"id"`
	Name      string                    `json:"name"`
	Spec      string                    `json:"spec"`
	Workloads []featurePerfWorkloadMeta `json:"workloads"`
}

type featurePerfWorkloadCell struct {
	Status    string   `json:"status"`
	SteadyMs  *float64 `json:"steady_ms,omitempty"`
	CompileMs *float64 `json:"compile_ms,omitempty"`
}

type featurePerfSummaryCell struct {
	Passed    int                                `json:"passed"`
	Total     int                                `json:"total"`
	SteadyMs  *float64                           `json:"steady_ms,omitempty"`
	Workloads map[string]featurePerfWorkloadCell `json:"workloads"`
}

type featurePerfEngineRow struct {
	ID       string                            `json:"id"`
	Engine   string                            `json:"engine"`
	Backend  string                            `json:"backend"`
	Version  string                            `json:"version"`
	Passed   int                               `json:"passed"`
	Total    int                               `json:"total"`
	Features map[string]featurePerfSummaryCell `json:"features"`
}

func (s *Server) handleFeaturePerf(w http.ResponseWriter, r *http.Request) {
	ds := s.snap.Load().dataset
	param := r.URL.Query().Get("platform")
	if param == "" {
		param = r.URL.Query().Get("m")
	}
	mid := s.resolveMachineFromPlatformParam(ds, param)
	if _, ok := ds.FeaturePerf[mid]; !ok {
		// Fall back to any machine that has feature-perf data.
		for _, cand := range ds.OrderedMachines() {
			if len(ds.FeaturePerf[cand]) > 0 {
				mid = cand
				break
			}
		}
	}

	// Group workloads by feature ID in manifest order.
	var groups []featurePerfFeatureGroup
	groupIdx := map[string]int{}
	totalWorkloads := 0
	if ds.FeaturePerfCorpus != nil {
		for _, wl := range ds.FeaturePerfCorpus.Workloads {
			fid := wl.Family
			if fid == "" {
				parts := strings.Split(wl.ID, "/")
				if len(parts) >= 2 {
					fid = parts[1]
				}
			}
			gi, ok := groupIdx[fid]
			if !ok {
				gi = len(groups)
				groupIdx[fid] = gi
				groups = append(groups, featurePerfFeatureGroup{
					ID:   fid,
					Name: fid,
					Spec: wl.WasmVersion,
				})
			}
			groups[gi].Workloads = append(groups[gi].Workloads, featurePerfWorkloadMeta{
				ID:          wl.ID,
				Name:        wl.Name,
				Kind:        wl.Kind,
				Description: wl.Description,
				Bytes:       wl.Bytes,
			})
			totalWorkloads++
		}
	}

	reports := ds.FeaturePerf[mid]
	engIDs := make([]string, 0, len(reports))
	for id := range reports {
		engIDs = append(engIDs, id)
	}
	sort.Strings(engIDs)

	engines := make([]featurePerfEngineRow, 0, len(engIDs))
	for _, eid := range engIDs {
		rep := reports[eid]
		row := featurePerfEngineRow{
			ID:       eid,
			Engine:   mapEngineToUI(eid),
			Backend:  mapBackendToUI(eid, rep.Engine.Backend),
			Version:  rep.Engine.Version,
			Total:    totalWorkloads,
			Features: make(map[string]featurePerfSummaryCell, len(groups)),
		}
		for _, g := range groups {
			cell := featurePerfSummaryCell{
				Total:     len(g.Workloads),
				Workloads: make(map[string]featurePerfWorkloadCell, len(g.Workloads)),
			}
			var logSum float64
			var okCount int
			for _, wl := range g.Workloads {
				res, found := rep.Results[wl.ID]
				if !found {
					cell.Workloads[wl.ID] = featurePerfWorkloadCell{Status: "missing"}
					continue
				}
				wc := featurePerfWorkloadCell{Status: res.Status}
				if res.Status == "ok" && res.Steady != nil && res.Steady.Median > 0 {
					ms := res.Steady.Median / 1e6
					wc.SteadyMs = &ms
					logSum += math.Log(ms)
					okCount++
					cell.Passed++
					row.Passed++
				}
				if res.Compile != nil && res.Compile.Median > 0 {
					cms := res.Compile.Median / 1e6
					wc.CompileMs = &cms
				}
				cell.Workloads[wl.ID] = wc
			}
			if okCount == len(g.Workloads) && okCount > 0 {
				gm := math.Exp(logSum / float64(okCount))
				cell.SteadyMs = &gm
			}
			row.Features[g.ID] = cell
		}
		engines = append(engines, row)
	}

	writeCompatJSON(w, ds.Revision, map[string]any{
		"schema":   1,
		"revision": ds.Revision,
		"machine":  mid,
		"features": groups,
		"engines":  engines,
	})
}
