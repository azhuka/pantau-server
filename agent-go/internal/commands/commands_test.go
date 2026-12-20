package commands

import (
	"testing"

	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
)

func TestValidateIPv4AndSafeOTA(t *testing.T) {
	if validateIPv4("127.0.0.1") {
		t.Error("loopback must not be blockable")
	}
	if validateIPv4("169.254.1.1") {
		t.Error("link-local must not be blockable")
	}
	if !validateIPv4("203.0.113.10") {
		t.Error("public IPv4 should be valid")
	}

	c := httpclient.New(config.Config{ServerURL: "http://127.0.0.1:8400", APIKey: "k"})
	res := execute(c, map[string]any{"action": "update_agent", "params": map[string]any{"version": "0.4.47"}})
	if res.OK {
		t.Fatal("expected non-binary update_agent to be safely skipped")
	}

	if got := cleanExePath("/opt/pantau/agent/pantau-agent (deleted)"); got != "/opt/pantau/agent/pantau-agent" {
		t.Fatalf("cleanExePath failed: got %q", got)
	}
}
