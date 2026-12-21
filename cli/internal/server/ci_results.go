package server

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/analytics"
)

const (
	ciPath      = "/api/v1/ci-results"
	ciSigner    = "https://github.com/wasm-fyi/wasm.fyi/.github/workflows/submit-results.yml@refs/heads/main"
	ciMaxBody   = 16 << 20
	ciMaxStored = 2 << 30
)

var (
	ciRepoName     = regexp.MustCompile("^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}$")
	ciRepositoryID = regexp.MustCompile("^[1-9][0-9]{0,19}$")
	ciCommit       = regexp.MustCompile("^[a-f0-9]{40}$")
	ciDigest       = regexp.MustCompile("^[a-f0-9]{64}$")
)

type ciResultReport struct {
	Schema         int             `json:"schema"`
	Repository     string          `json:"repository"`
	RepositoryID   string          `json:"repository_id"`
	Commit         string          `json:"commit"`
	Ref            string          `json:"ref"`
	Adapter        string          `json:"adapter"`
	RegistryCommit string          `json:"registry_commit"`
	CorpusCommit   string          `json:"corpus_commit"`
	ManifestSHA256 string          `json:"manifest_sha256"`
	Results        json.RawMessage `json:"results"`
}

type ciEnvelope struct {
	Report      []byte          `json:"report"`
	Attestation json.RawMessage `json:"attestation"`
}

type ciResults struct {
	dir      string
	verify   func(context.Context, ciResultReport, ciEnvelope) error
	capacity chan struct{}
	mu       sync.Mutex
}

func newCIResults(dir, trustedRoot string) (*ciResults, error) {
	gh, err := exec.LookPath("gh")
	if err != nil {
		return nil, fmt.Errorf("CI submissions require GitHub CLI: %w", err)
	}
	root, err := os.Stat(trustedRoot)
	if err != nil || !root.Mode().IsRegular() {
		return nil, errors.New("CI submissions require a local gh attestation trusted root")
	}
	if err := os.MkdirAll(dir, 0700); err != nil {
		return nil, err
	}
	return &ciResults{dir: dir, capacity: make(chan struct{}, 4),
		verify: func(ctx context.Context, report ciResultReport, envelope ciEnvelope) error {
			return verifyCIAttestation(ctx, gh, trustedRoot, report, envelope)
		}}, nil
}

func verifyCIAttestation(ctx context.Context, gh, trustedRoot string, report ciResultReport, envelope ciEnvelope) error {
	dir, err := os.MkdirTemp("", "wasmfyi-ci-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(dir)
	reportPath, bundlePath := filepath.Join(dir, "report.json"), filepath.Join(dir, "attestation.json")
	if err := os.WriteFile(reportPath, envelope.Report, 0600); err != nil {
		return err
	}
	if err := os.WriteFile(bundlePath, envelope.Attestation, 0600); err != nil {
		return err
	}
	cmd := exec.CommandContext(ctx, gh, "attestation", "verify", reportPath,
		"--bundle", bundlePath, "--custom-trusted-root", trustedRoot, "--hostname", "github.com",
		"--repo", report.Repository, "--source-digest", report.Commit, "--source-ref", report.Ref,
		"--cert-identity", ciSigner, "--deny-self-hosted-runners", "--format", "json")
	cmd.Env = []string{"PATH=" + os.Getenv("PATH"), "GH_PROMPT_DISABLED=1", "GH_NO_UPDATE_NOTIFIER=1", "GH_CONFIG_DIR=" + dir}
	output, err := cmd.Output()
	if err != nil {
		return err
	}
	var verified []struct {
		VerificationResult struct {
			Signature struct {
				Certificate struct {
					Extensions struct {
						RepositoryID string `json:"sourceRepositoryIdentifier"`
					} `json:"extensions"`
				} `json:"certificate"`
			} `json:"signature"`
		} `json:"verificationResult"`
	}
	if err := json.Unmarshal(output, &verified); err != nil {
		return err
	}
	for _, item := range verified {
		if item.VerificationResult.Signature.Certificate.Extensions.RepositoryID == report.RepositoryID {
			return nil
		}
	}
	return errors.New("attestation repository ID did not match")
}

func (s *Server) handleCIResults(w http.ResponseWriter, r *http.Request) {
	ci := s.ci
	if ci == nil || s.dash == nil {
		adminJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "CI submission intake is unavailable"})
		return
	}
	if r.URL.Path != ciPath {
		digest := strings.TrimPrefix(r.URL.Path, ciPath+"/")
		if !ciDigest.MatchString(digest) {
			http.NotFound(w, r)
			return
		}
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			w.Header().Set("Allow", "GET, HEAD")
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		http.ServeFile(w, r, filepath.Join(ci.dir, digest+".json"))
		return
	}
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	select {
	case ci.capacity <- struct{}{}:
		defer func() { <-ci.capacity }()
	default:
		w.Header().Set("Retry-After", "10")
		adminJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "CI submission intake is busy"})
		return
	}
	controller := http.NewResponseController(w)
	_ = controller.SetReadDeadline(time.Now().Add(30 * time.Second))
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, ciMaxBody))
	_ = controller.SetReadDeadline(time.Time{})
	if err != nil {
		var limit *http.MaxBytesError
		if errors.As(err, &limit) {
			adminJSON(w, http.StatusRequestEntityTooLarge, map[string]string{"error": "CI submission exceeds 16 MiB"})
		} else {
			adminJSON(w, http.StatusBadRequest, map[string]string{"error": "could not read CI submission"})
		}
		return
	}
	var envelope ciEnvelope
	var report ciResultReport
	if json.Unmarshal(body, &envelope) != nil || len(envelope.Attestation) == 0 || envelope.Attestation[0] != '{' ||
		json.Unmarshal(envelope.Report, &report) != nil || report.Schema != 1 ||
		!ciRepoName.MatchString(report.Repository) || !ciRepositoryID.MatchString(report.RepositoryID) ||
		!ciCommit.MatchString(report.Commit) || !ciCommit.MatchString(report.RegistryCommit) ||
		!ciCommit.MatchString(report.CorpusCommit) || !ciDigest.MatchString(report.ManifestSHA256) ||
		!strings.HasPrefix(report.Ref, "refs/heads/") || report.Adapter == "" ||
		len(report.Results) == 0 || report.Results[0] != '{' {
		adminJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid CI report or attestation envelope"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 45*time.Second)
	defer cancel()
	allowed := func() bool {
		id, err := s.dash.analytics.CIRepositoryID(ctx, report.Repository)
		if err != nil && !errors.Is(err, sql.ErrNoRows) {
			log.Printf("lookup CI repository: %v", err)
		}
		if err == nil && id == report.RepositoryID {
			return true
		}
		adminJSON(w, http.StatusForbidden, map[string]string{"error": "repository is not approved", "apply": "https://github.com/wasm-fyi/glorp/issues/new?template=ci-submission.yml"})
		return false
	}
	if !allowed() {
		return
	}
	if err := ci.verify(ctx, report, envelope); err != nil {
		adminJSON(w, http.StatusUnprocessableEntity, map[string]string{"error": "CI provenance verification failed"})
		return
	}

	ci.mu.Lock()
	defer ci.mu.Unlock()
	if !allowed() {
		return
	}
	hash := sha256.Sum256(envelope.Report)
	digest := hex.EncodeToString(hash[:])
	created, err := ci.retain(digest, body)
	if err != nil {
		log.Printf("retain CI report: %v", err)
		adminJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "CI receipt storage unavailable"})
		return
	}
	status := http.StatusOK
	if created {
		status = http.StatusCreated
	}
	path := ciPath + "/" + digest
	w.Header().Set("Location", path)
	adminJSON(w, status, map[string]any{"verified": true, "sha256": digest, "receipt_path": path})
}

func (ci *ciResults) retain(digest string, body []byte) (bool, error) {
	file := filepath.Join(ci.dir, digest+".json")
	if _, err := os.Stat(file); err == nil {
		return false, nil
	} else if !errors.Is(err, os.ErrNotExist) {
		return false, err
	}
	entries, err := os.ReadDir(ci.dir)
	if err != nil {
		return false, err
	}
	size := int64(len(body))
	for _, entry := range entries {
		meta, err := entry.Info()
		if err != nil {
			return false, err
		}
		size += meta.Size()
	}
	if size > ciMaxStored {
		return false, errors.New("CI report storage limit")
	}
	temp, err := os.CreateTemp(ci.dir, ".submission-")
	if err != nil {
		return false, err
	}
	defer os.Remove(temp.Name())
	_, err = temp.Write(body)
	if closeErr := temp.Close(); err == nil {
		err = closeErr
	}
	if err != nil {
		return false, err
	}
	if err := os.Link(temp.Name(), file); errors.Is(err, os.ErrExist) {
		return false, nil
	} else if err != nil {
		return false, err
	}
	return true, nil
}

func lookupCIRepository(ctx context.Context, client *http.Client, repository string) (string, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, "https://api.github.com/repos/"+repository, nil)
	if err != nil {
		return "", err
	}
	req.Header.Set("Accept", "application/vnd.github+json")
	res, err := client.Do(req)
	if err != nil {
		return "", err
	}
	defer res.Body.Close()
	var repo struct {
		Name    string      `json:"full_name"`
		ID      json.Number `json:"id"`
		Private bool        `json:"private"`
	}
	if res.StatusCode != http.StatusOK || json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(&repo) != nil ||
		!strings.EqualFold(repo.Name, repository) || repo.Private || !ciRepositoryID.MatchString(string(repo.ID)) {
		return "", errors.New("public GitHub repository could not be verified")
	}
	return string(repo.ID), nil
}

func (s *Server) handleCIAllowlist(w http.ResponseWriter, r *http.Request, sess adminSession) {
	d := s.dash
	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	if r.Method == http.MethodGet {
		repos, err := d.analytics.CIRepositories(ctx)
		if err != nil {
			adminJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "allowlist unavailable"})
			return
		}
		adminJSON(w, http.StatusOK, map[string]any{"enabled": s.ci != nil, "repositories": repos})
		return
	}
	if r.Method != http.MethodPost && r.Method != http.MethodDelete {
		w.Header().Set("Allow", "GET, POST, DELETE")
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	if !d.sameOrigin(r) {
		adminJSON(w, http.StatusForbidden, map[string]string{"error": "same-origin request required"})
		return
	}
	var input struct {
		Repository string `json:"repository"`
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1024))
	if err != nil || json.Unmarshal(body, &input) != nil {
		adminJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid repository request"})
		return
	}
	repository := strings.TrimSpace(input.Repository)
	if !ciRepoName.MatchString(repository) {
		adminJSON(w, http.StatusBadRequest, map[string]string{"error": "enter a repository as owner/name"})
		return
	}
	var id string
	if r.Method == http.MethodPost {
		id, err = lookupCIRepository(ctx, d.client, repository)
		if err != nil {
			adminJSON(w, http.StatusUnprocessableEntity, map[string]string{"error": "could not verify that public GitHub repository"})
			return
		}
	}
	if s.ci != nil {
		s.ci.mu.Lock()
		defer s.ci.mu.Unlock()
	}
	if r.Method == http.MethodPost {
		err = d.analytics.ApproveCIRepository(ctx, analytics.CIRepository{Repository: repository, ID: id, ApprovedBy: sess.Login})
	} else {
		err = d.analytics.RevokeCIRepository(ctx, repository)
	}
	if err != nil {
		adminJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "allowlist could not be updated"})
		return
	}
	adminJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
