package logs

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"time"

	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/security"
)

var validUnitRe = regexp.MustCompile(`^[A-Za-z0-9@_.:+-]{1,100}$`)

// Handlers allows injecting interactive APT and Shell runners without import cycles.
type Handlers struct {
	RunAPT   func(client *httpclient.Client, rid int, kind, detail string)
	RunShell func(client *httpclient.Client, rid int)
}

// PollAndExecute fetches pending log/task requests from /api/logs/pending and executes them.
func PollAndExecute(client *httpclient.Client, h Handlers) {
	code, data := client.DoJSON("GET", "/api/logs/pending", nil, 10*time.Second)
	if code != 200 || data == nil {
		return
	}
	rawReqs, _ := data["requests"].([]any)
	if len(rawReqs) > 5 {
		rawReqs = rawReqs[:5]
	}

	for _, item := range rawReqs {
		req, ok := item.(map[string]any)
		if !ok {
			continue
		}
		rid := asInt(req["id"])
		if rid <= 0 {
			continue
		}
		unit, _ := req["unit"].(string)
		lines := asInt(req["lines"])
		if lines <= 0 {
			lines = 200
		}
		if lines < 10 {
			lines = 10
		}
		if lines > 2000 {
			lines = 2000
		}
		detail, _ := req["detail"].(string)

		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/status", rid), map[string]any{"status": "executing"}, 10*time.Second)

		if !validUnitRe.MatchString(unit) {
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "failed", "result": "Invalid unit name"}, 10*time.Second)
			continue
		}

		switch unit {
		case "APT_UPDATE", "APT_UPGRADE", "APT_UPGRADE_INTERACT", "APT_DIST_UPGRADE", "APT_FIX", "PKG_UPGRADE", "PKG_CLEAN":
			if h.RunAPT != nil {
				go h.RunAPT(client, rid, unit, detail)
				continue
			}
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "failed", "result": "APT handler not initialized"}, 10*time.Second)
		case "SHELL":
			if h.RunShell != nil {
				go h.RunShell(client, rid)
				continue
			}
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "failed", "result": "Shell handler not initialized"}, 10*time.Second)
		case "PKG_LIST":
			pkgs := collectInstalledPackages(5000)
			b, _ := json.Marshal(pkgs)
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "success", "result": string(b)}, 15*time.Second)
		case "SYSTEMD_LIST":
			units := collectSystemdUnits(2000)
			b, _ := json.Marshal(units)
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "success", "result": string(b)}, 15*time.Second)
		case "PKG_CLEAR_CACHE":
			msg, err := clearPackageCache(detail)
			status := "success"
			if err != nil {
				status = "failed"
			}
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": status, "result": msg}, 15*time.Second)
		case "PKG_LOGS":
			out := getPackageLogs(detail, lines)
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "success", "result": out}, 15*time.Second)
		case "USER_ACTIVITY":
			logins := security.CollectUserLogins(500, detail)
			b, _ := json.Marshal(map[string]any{"logins": logins})
			for len(b) > 60000 && len(logins) > 0 {
				step := len(logins) / 5
				if step < 1 {
					step = 1
				}
				logins = logins[:len(logins)-step]
				b, _ = json.Marshal(map[string]any{"logins": logins})
			}
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "success", "result": string(b)}, 15*time.Second)
		default:
			text := fetchLogLines(unit, lines)
			if len(text) > 120000 {
				text = text[len(text)-120000:]
			}
			client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{"status": "success", "result": text}, 15*time.Second)
		}
	}
}

func tailFile(path string, lines int) string {
	f, err := os.Open(path)
	if err != nil {
		if os.IsPermission(err) && os.Geteuid() != 0 && strings.HasPrefix(path, "/var/log/") {
			payload, _ := json.Marshal(map[string]any{
				"action": "tail",
				"params": map[string]any{"path": path, "lines": lines},
			})
			ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
			cmd := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
			cmd.Stdin = strings.NewReader(string(payload))
			out, err2 := cmd.Output()
			cancel()
			if err2 == nil {
				var res map[string]any
				if json.Unmarshal(out, &res) == nil {
					if ok, _ := res["ok"].(bool); ok {
						if c, _ := res["content"].(string); c != "" {
							return c
						}
					}
				}
			}
		}
		return fmt.Sprintf("[failed to read %s: %v]", path, err)
	}
	defer f.Close()

	info, err := f.Stat()
	if err != nil {
		return ""
	}
	size := info.Size()
	chunk := int64(lines * 512)
	if chunk < 65536 {
		chunk = 65536
	}
	if chunk > size {
		chunk = size
	}
	if size > chunk {
		_, _ = f.Seek(size-chunk, 0)
	}
	buf := make([]byte, chunk)
	n, _ := f.Read(buf)
	allLines := strings.Split(strings.TrimRight(string(buf[:n]), "\r\n"), "\n")
	if len(allLines) > lines {
		allLines = allLines[len(allLines)-lines:]
	}
	return strings.Join(allLines, "\n")
}

func fetchLogLines(unit string, lines int) string {
	switch unit {
	case "AUTH":
		if _, err := os.Stat(config.AuthFile); err == nil {
			if out := tailFile(config.AuthFile, lines); strings.TrimSpace(out) != "" {
				return out
			}
		}
		if _, err := os.Stat("/var/log/secure"); err == nil {
			if out := tailFile("/var/log/secure", lines); strings.TrimSpace(out) != "" {
				return out
			}
		}
		return runJournal("-u", "ssh", "-u", "sshd", "-n", strconv.Itoa(lines), "--no-pager")
	case "SYSLOG":
		if _, err := os.Stat(config.SyslogFile); err == nil {
			if out := tailFile(config.SyslogFile, lines); strings.TrimSpace(out) != "" {
				return out
			}
		}
		if _, err := os.Stat("/var/log/messages"); err == nil {
			if out := tailFile("/var/log/messages", lines); strings.TrimSpace(out) != "" {
				return out
			}
		}
		return runJournal("-n", strconv.Itoa(lines), "--no-pager")
	case "DPKG":
		for _, p := range []string{"/var/log/dpkg.log", "/var/log/apt/history.log", "/var/log/dnf.log", "/var/log/yum.log", "/var/log/pacman.log"} {
			if _, err := os.Stat(p); err == nil {
				return tailFile(p, lines)
			}
		}
		return "(no package log found)"
	case "SYSTEM_ERRORS":
		return runJournal("-p", "0..3", "-n", strconv.Itoa(lines), "--no-pager")
	default:
		if strings.HasPrefix(unit, "/") {
			return tailFile(unit, lines)
		}
		return runJournal("-u", unit, "-n", strconv.Itoa(lines), "--no-pager")
	}
}

func runJournal(args ...string) string {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "journalctl", args...).CombinedOutput()
	s := strings.TrimSpace(string(out))
	if err != nil && s == "" {
		return fmt.Sprintf("[journalctl error: %v]", err)
	}
	return s
}

func collectInstalledPackages(limit int) []map[string]any {
	out := []map[string]any{}
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	raw, err := exec.CommandContext(ctx, "dpkg-query", "-W", "-f=${Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${Section}\t${binary:Summary}\n").Output()
	if err != nil {
		return out
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if len(out) >= limit {
			break
		}
		parts := strings.SplitN(line, "\t", 6)
		if len(parts) < 2 || parts[0] == "" {
			continue
		}
		sz := 0
		if len(parts) > 3 {
			sz, _ = strconv.Atoi(parts[3])
		}
		arch, sec, desc := "", "", ""
		if len(parts) > 2 {
			arch = parts[2]
		}
		if len(parts) > 4 {
			sec = parts[4]
		}
		if len(parts) > 5 {
			desc = parts[5]
		}
		out = append(out, map[string]any{
			"name":        parts[0],
			"version":     parts[1],
			"arch":        arch,
			"size_kb":     sz,
			"section":     sec,
			"description": desc,
		})
	}
	return out
}

func collectSystemdUnits(limit int) []map[string]any {
	out := []map[string]any{}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	raw, err := exec.CommandContext(ctx, "systemctl", "list-units", "--type=service", "--all", "--no-pager", "--no-legend", "--plain").Output()
	if err != nil {
		return out
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if len(out) >= limit {
			break
		}
		fields := strings.Fields(line)
		if len(fields) < 4 {
			continue
		}
		unit := strings.TrimSuffix(fields[0], ".service")
		desc := ""
		if len(fields) > 4 {
			desc = strings.Join(fields[4:], " ")
		}
		out = append(out, map[string]any{
			"name":        unit,
			"load":        fields[1],
			"active":      fields[2],
			"sub":         fields[3],
			"description": desc,
		})
	}
	return out
}

func clearPackageCache(pkg string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	var cmd *exec.Cmd
	if _, err := os.Stat(config.PantauAptCmd); err == nil {
		if os.Geteuid() == 0 {
			cmd = exec.CommandContext(ctx, config.PantauAptCmd, "pkg-clean")
		} else {
			cmd = exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauAptCmd, "pkg-clean")
		}
	} else if _, err := exec.LookPath("apt-get"); err == nil {
		cmd = exec.CommandContext(ctx, "apt-get", "clean")
	} else {
		return "apt-get not available on this host", fmt.Errorf("apt-get not available")
	}
	out, err := cmd.CombinedOutput()
	msg := strings.TrimSpace(string(out))
	if err != nil {
		if msg == "" {
			msg = fmt.Sprintf("Failed to clear package cache: %v", err)
		}
		return msg, err
	}
	if msg == "" {
		msg = "Package cache cleared."
	}
	return msg, nil
}

func getPackageLogs(pkg string, lines int) string {
	for _, p := range []string{"/var/log/dpkg.log", "/var/log/apt/history.log"} {
		if _, err := os.Stat(p); err == nil {
			txt := tailFile(p, lines)
			if pkg == "" {
				return txt
			}
			var matched []string
			for _, ln := range strings.Split(txt, "\n") {
				if strings.Contains(ln, pkg) {
					matched = append(matched, ln)
				}
			}
			return strings.Join(matched, "\n")
		}
	}
	return ""
}

func asInt(v any) int {
	switch n := v.(type) {
	case float64:
		return int(n)
	case int:
		return n
	}
	return 0
}
