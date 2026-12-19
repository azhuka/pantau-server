package httpclient

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"pantau-agent/internal/config"
)

func TestDoJSONHeadersAndDecode(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Api-Key") != "secret-key" {
			t.Errorf("missing X-Api-Key: %q", r.Header.Get("X-Api-Key"))
		}
		if r.Header.Get("User-Agent") != "AgentPantau/"+config.AgentVersion {
			t.Errorf("unexpected User-Agent: %q", r.Header.Get("User-Agent"))
		}
		var body map[string]any
		_ = json.NewDecoder(r.Body).Decode(&body)
		w.WriteHeader(http.StatusOK)
		_ = json.NewEncoder(w).Encode(map[string]any{"ok": true, "echo": body["hello"]})
	}))
	defer srv.Close()

	c := New(config.Config{ServerURL: srv.URL, APIKey: "secret-key"})
	code, resp := c.DoJSON(http.MethodPost, "/api/test", map[string]any{"hello": "world"}, 5*time.Second)
	if code != 200 {
		t.Fatalf("expected 200, got %d", code)
	}
	if resp["ok"] != true || resp["echo"] != "world" {
		t.Fatalf("unexpected response: %v", resp)
	}
}
