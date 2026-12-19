package config

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadFromFileAndEnvOverride(t *testing.T) {
	dir := t.TempDir()
	cfgPath := filepath.Join(dir, "config.json")
	content := `{"server_url":"http://10.0.0.1:8401","api_key":"file-key","interval_seconds":10,"exclude_ports":[22,80]}`
	if err := os.WriteFile(cfgPath, []byte(content), 0o600); err != nil {
		t.Fatal(err)
	}

	t.Setenv("MONITOR_SERVER_URL", "http://127.0.0.1:8401")
	t.Setenv("MONITOR_INTERVAL", "2") // clamped to 5

	cfg, err := Load(cfgPath)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if cfg.ServerURL != "http://127.0.0.1:8401" {
		t.Fatalf("got ServerURL=%q", cfg.ServerURL)
	}
	if cfg.APIKey != "file-key" {
		t.Fatalf("got APIKey=%q", cfg.APIKey)
	}
	if cfg.IntervalSeconds != 5 {
		t.Fatalf("expected clamped IntervalSeconds=5, got %d", cfg.IntervalSeconds)
	}
	if len(cfg.ExcludePorts) != 2 || cfg.ExcludePorts[0] != 22 {
		t.Fatalf("unexpected ExcludePorts=%v", cfg.ExcludePorts)
	}
}

func TestLoadMissingAPIKey(t *testing.T) {
	dir := t.TempDir()
	cfgPath := filepath.Join(dir, "config.json")
	if err := os.WriteFile(cfgPath, []byte(`{"server_url":"http://127.0.0.1:8401"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("MONITOR_API_KEY", "")
	if _, err := Load(cfgPath); err == nil {
		t.Fatal("expected error when api_key is missing")
	}
}
