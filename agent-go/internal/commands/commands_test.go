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

func TestReplaceBinaryWithRunnerAtomic(t *testing.T) {
	var actions []string
	runner := func(action string, params map[string]any) error {
		actions = append(actions, action)
		return nil
	}
	if err := replaceBinaryWithRunner("/opt/pantau/agent/pantau-agent.new", "/opt/pantau/agent/pantau-agent", []byte("ELF"), runner); err != nil {
		t.Fatalf("expected atomic replace_binary to succeed, got: %v", err)
	}
	if len(actions) != 1 || actions[0] != "replace_binary" {
		t.Fatalf("expected single replace_binary call, got: %v", actions)
	}
}

func TestReplaceBinaryWithRunnerLegacyFallback(t *testing.T) {
	var actions []string
	files := map[string]bool{"/opt/pantau/agent/pantau-agent": true}
	runner := func(action string, params map[string]any) error {
		actions = append(actions, action)
		switch action {
		case "replace_binary":
			return &osErr{msg: "wrapper replace_binary rejected: unknown action"}
		case "write_binary":
			files[params["path"].(string)] = true
		case "rename":
			oldP := params["old_path"].(string)
			newP := params["new_path"].(string)
			if files[newP] {
				return &osErr{msg: "Target already exists"}
			}
			delete(files, oldP)
			files[newP] = true
		case "delete":
			delete(files, params["path"].(string))
		}
		return nil
	}

	if err := replaceBinaryWithRunner("/opt/pantau/agent/pantau-agent.new", "/opt/pantau/agent/pantau-agent", []byte("ELF"), runner); err != nil {
		t.Fatalf("expected legacy fallback swap to succeed, got: %v", err)
	}
	if !files["/opt/pantau/agent/pantau-agent"] || len(files) != 1 {
		t.Fatalf("unexpected files state after swap: %v", files)
	}
	if len(actions) != 6 {
		t.Fatalf("expected 6 calls (replace_binary + 5 fallback steps), got %d: %v", len(actions), actions)
	}
}

type osErr struct{ msg string }

func (e *osErr) Error() string { return e.msg }
