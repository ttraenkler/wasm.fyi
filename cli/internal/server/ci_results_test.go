package server

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/analytics"
)

type ciTestTransport func(*http.Request) (*http.Response, error)

func (f ciTestTransport) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestCIIntakeApprovalVerificationAndRevocation(t *testing.T) {
	store, err := analytics.Open(t.TempDir(), "")
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	verifyCalls := 0
	verified := true
	ci := &ciResults{dir: t.TempDir(), capacity: make(chan struct{}, 1), verify: func(
		_ context.Context, report ciResultReport, envelope ciEnvelope,
	) error {
		verifyCalls++
		if !verified {
			return errors.New("invalid proof")
		}
		if report.RepositoryID != "12345" || !json.Valid(envelope.Report) {
			t.Fatal("unexpected verification input")
		}
		return nil
	}}
	srv := &Server{ci: ci, dash: &dashboard{
		analytics: store, development: true, origin: "http://localhost",
		client: &http.Client{Transport: ciTestTransport(func(r *http.Request) (*http.Response, error) {
			if r.URL.String() != "https://api.github.com/repos/example/glorp-checks" {
				t.Fatalf("unexpected GitHub lookup %s", r.URL)
			}
			return &http.Response{StatusCode: 200, Body: io.NopCloser(strings.NewReader(
				`{"id":12345,"full_name":"example/glorp-checks","private":false}`,
			))}, nil
		})},
	}}
	handler := srv.Handler()
	call := func(method, path, origin, peer string, body []byte, expected int) *httptest.ResponseRecorder {
		t.Helper()
		req := httptest.NewRequest(method, path, bytes.NewReader(body))
		req.RemoteAddr = peer + ":12345"
		req.Header.Set("Origin", origin)
		rec := httptest.NewRecorder()
		handler.ServeHTTP(rec, req)
		if rec.Code != expected {
			t.Fatalf("%s %s = %d, want %d: %s", method, path, rec.Code, expected, rec.Body)
		}
		return rec
	}

	const submitPath = ciPath
	const (
		adminPath = "/api/admin/ci-allowlist"
		local     = "http://localhost"
		loopback  = "127.0.0.1"
		public    = "192.0.2.1"
	)
	report := ciResultReport{
		Schema: 1, Repository: "Example/glorp-checks", RepositoryID: "12345",
		Commit: strings.Repeat("a", 40), Ref: "refs/heads/main", Adapter: "wazero-compiler",
		RegistryCommit: strings.Repeat("b", 40), CorpusCommit: strings.Repeat("c", 40),
		ManifestSHA256: strings.Repeat("d", 64), Results: json.RawMessage(`{"passed":1,"failed":0}`),
	}
	payload := func() []byte {
		raw, err := json.Marshal(report)
		if err != nil {
			t.Fatal(err)
		}
		encoded, err := json.Marshal(ciEnvelope{Report: raw, Attestation: json.RawMessage(`{"test_bundle":true}`)})
		if err != nil {
			t.Fatal(err)
		}
		return encoded
	}
	approval := []byte(`{"repository":"example/glorp-checks"}`)
	call(http.MethodPost, submitPath, "", public, payload(), http.StatusForbidden)
	call(http.MethodPost, adminPath, local, public, approval, http.StatusUnauthorized)
	call(http.MethodPost, adminPath, "https://example.net", loopback, approval, http.StatusForbidden)
	call(http.MethodPost, adminPath, local, loopback, approval, http.StatusOK)
	listed := call(http.MethodGet, adminPath, "", loopback, nil, http.StatusOK)
	if !strings.Contains(listed.Body.String(), `"repository":"example/glorp-checks"`) {
		t.Fatalf("approval not listed: %s", listed.Body)
	}
	report.RepositoryID = "99999"
	call(http.MethodPost, submitPath, "", public, payload(), http.StatusForbidden)
	if verifyCalls != 0 {
		t.Fatal("unapproved repository reached verifier")
	}
	report.RepositoryID = "12345"
	verified = false
	call(http.MethodPost, submitPath, "", public, payload(), http.StatusUnprocessableEntity)
	verified = true
	envelope := payload()
	accepted := call(http.MethodPost, submitPath, "", public, envelope, http.StatusCreated)
	location := accepted.Header().Get("Location")
	if location == "" {
		t.Fatal("missing receipt URL")
	}
	retrieved := call(http.MethodGet, location, "", public, nil, http.StatusOK)
	if !bytes.Equal(retrieved.Body.Bytes(), envelope) {
		t.Fatal("retained report bytes changed")
	}
	retry := call(http.MethodPost, submitPath, "", public, envelope, http.StatusOK)
	if retry.Header().Get("Location") != location {
		t.Fatal("duplicate upload issued a different receipt")
	}
	call(http.MethodDelete, adminPath, local, loopback, approval, http.StatusOK)
	call(http.MethodPost, submitPath, "", public, envelope, http.StatusForbidden)
	call(http.MethodGet, location, "", public, nil, http.StatusOK)
}
