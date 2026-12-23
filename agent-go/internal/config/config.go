package config

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

const (
	AgentVersion = "0.5.49"

	PantauRestartCmd  = "/usr/local/sbin/pantau-restart"
	PantauFirewallCmd = "/usr/local/sbin/pantau-firewall"
	PantauFileCmd     = "/usr/local/sbin/pantau-file"
	PantauUserCmd     = "/usr/local/sbin/pantau-user"
	PantauCronCmd     = "/usr/local/sbin/pantau-cron"
	PantauSSLCmd      = "/usr/local/sbin/pantau-ssl"
	PantauAptCmd      = "/usr/local/sbin/pantau-apt"
	PantauShellCmd    = "/usr/local/sbin/pantau-shell"
	PantauHistoryCmd  = "/usr/local/sbin/pantau-history"
	PantauHostCmd     = "/usr/local/sbin/pantau-host"

	SSBin      = "/usr/bin/ss"
	SyslogFile = "/var/log/syslog"
	AuthFile   = "/var/log/auth.log"
)

// Config holds runtime configuration for pantau-agent.
type Config struct {
	ServerURL       string `json:"server_url"`
	APIKey          string `json:"api_key"`
	IntervalSeconds int    `json:"interval_seconds"`
	ExcludePorts    []int  `json:"exclude_ports"`
}

// Load reads /etc/pantau/config.json (or local fallback) and applies MONITOR_* env overrides.
func Load(customPath string) (Config, error) {
	cfg := Config{
		ServerURL:       "http://127.0.0.1:8400",
		IntervalSeconds: 5,
		ExcludePorts:    []int{},
	}

	candidates := buildConfigCandidates(customPath)
	for _, p := range candidates {
		data, err := os.ReadFile(p)
		if err != nil {
			if !errors.Is(err, os.ErrNotExist) {
				fmt.Fprintf(os.Stderr, "[CONFIG] Failed to read %s: %v\n", p, err)
			}
			continue
		}
		if err := json.Unmarshal(data, &cfg); err != nil {
			fmt.Fprintf(os.Stderr, "[CONFIG] Failed to read %s: %v\n", p, err)
			continue
		}
		break
	}

	if v := strings.TrimSpace(os.Getenv("MONITOR_SERVER_URL")); v != "" {
		cfg.ServerURL = v
	}
	if v := strings.TrimSpace(os.Getenv("MONITOR_API_KEY")); v != "" {
		cfg.APIKey = v
	}
	if v := strings.TrimSpace(os.Getenv("MONITOR_INTERVAL")); v != "" {
		if parsed, err := strconv.Atoi(v); err == nil {
			if parsed < 5 {
				parsed = 5
			}
			cfg.IntervalSeconds = parsed
		}
	}
	if cfg.IntervalSeconds < 5 {
		cfg.IntervalSeconds = 5
	}
	if cfg.ExcludePorts == nil {
		cfg.ExcludePorts = []int{}
	}
	if cfg.APIKey == "" {
		return cfg, errors.New("API Key is not configured (set MONITOR_API_KEY or populate /etc/pantau/config.json)")
	}
	return cfg, nil
}

func buildConfigCandidates(customPath string) []string {
	if customPath != "" {
		return []string{customPath}
	}
	candidates := []string{"/etc/pantau/config.json"}
	if exe, err := os.Executable(); err == nil {
		candidates = append(candidates, filepath.Join(filepath.Dir(exe), "config.json"))
	}
	candidates = append(candidates, "config.json")
	return candidates
}
