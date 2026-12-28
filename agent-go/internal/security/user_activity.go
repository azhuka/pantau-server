package security

import (
	"context"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"

	"pantau-agent/internal/config"
)

var (
	sudoRe = regexp.MustCompile(`sudo:\s+(\S+)\s*:.*COMMAND=(.+)$`)
	suRe   = regexp.MustCompile(`su(?:\[\d+\])?:.*\(to\s+(\S+)\)\s+(\S+)`)
)

// UserLoginEvent matches `logins[]` returned for `USER_ACTIVITY`.
type UserLoginEvent struct {
	TS     string `json:"ts"`
	User   string `json:"user"`
	Type   string `json:"type"`
	From   string `json:"from"`
	TTY    string `json:"tty"`
	Detail string `json:"detail"`
}

// CollectUserLogins gathers login, sudo, su, and shell history events for a target user.
func CollectUserLogins(maxEvents int, targetUser string) []UserLoginEvent {
	if maxEvents <= 0 {
		maxEvents = 100
	}
	events := []UserLoginEvent{}
	seen := map[string]bool{}
	add := func(ev UserLoginEvent) {
		if targetUser != "" && ev.User != targetUser && !strings.HasSuffix(ev.User, " "+targetUser) {
			return
		}
		key := ev.TS + "|" + ev.User + "|" + ev.Type + "|" + ev.TTY + "|" + ev.Detail
		if seen[key] {
			return
		}
		seen[key] = true
		events = append(events, ev)
	}

	now := time.Now()
	// 1. Active sessions from `who -u`
	ctxW, cancelW := context.WithTimeout(context.Background(), 4*time.Second)
	whoOut, err := exec.CommandContext(ctxW, "who", "-u").Output()
	cancelW()
	if err == nil {
		for _, ln := range strings.Split(string(whoOut), "\n") {
			fields := strings.Fields(ln)
			if len(fields) < 4 {
				continue
			}
			u, tty := fields[0], fields[1]
			tStr := fields[2] + " " + fields[3]
			src := "(local)"
			for _, f := range fields[4:] {
				if strings.HasPrefix(f, "(") && strings.HasSuffix(f, ")") {
					src = strings.Trim(f, "()")
				}
			}
			add(UserLoginEvent{
				TS:     tStr,
				User:   u,
				Type:   "login",
				From:   src,
				TTY:    tty,
				Detail: "Active session",
			})
		}
	}

	// 2. Auth log / journalctl SSH & sudo/su events
	var authRaw string
	for _, cand := range []string{config.AuthFile, "/var/log/secure"} {
		f, err := os.Open(cand)
		if err != nil {
			continue
		}
		if info, err := f.Stat(); err == nil && info.Size() > 0 {
			size := info.Size()
			const maxChunk = 2 * 1024 * 1024
			if size > maxChunk {
				_, _ = f.Seek(size-maxChunk, 0)
			}
			buf := make([]byte, minInt64(size, maxChunk))
			n, _ := f.Read(buf)
			authRaw = string(buf[:n])
		}
		_ = f.Close()
		if authRaw != "" {
			break
		}
	}
	if authRaw == "" {
		ctxJ, cancelJ := context.WithTimeout(context.Background(), 5*time.Second)
		b, _ := exec.CommandContext(ctxJ, "journalctl", "-n", "400", "--no-pager").Output()
		cancelJ()
		authRaw = string(b)
	}

	for _, line := range strings.Split(authRaw, "\n") {
		if line == "" {
			continue
		}
		dt, hasDT := parseAuthLineUTC(line, now)
		tsStr := ""
		if hasDT {
			tsStr = dt.Local().Format("2006-01-02 15:04:05")
		}
		if m := acceptedRe.FindStringSubmatch(line); len(m) == 4 {
			add(UserLoginEvent{
				TS:     tsStr,
				User:   m[2],
				Type:   "login",
				From:   m[3],
				TTY:    "ssh",
				Detail: "SSH " + m[1],
			})
			continue
		}
		if m := sudoRe.FindStringSubmatch(line); len(m) == 3 {
			add(UserLoginEvent{
				TS:     tsStr,
				User:   m[1],
				Type:   "sudo",
				From:   "local",
				TTY:    "sudo",
				Detail: strings.TrimSpace(m[2]),
			})
			continue
		}
		if m := suRe.FindStringSubmatch(line); len(m) == 3 {
			add(UserLoginEvent{
				TS:     tsStr,
				User:   m[2],
				Type:   "su",
				From:   "local",
				TTY:    "su",
				Detail: "su to " + m[1],
			})
		}
	}

	// 3. Shell command history if targetUser is specified
	if targetUser != "" {
		for _, h := range readUserShellHistory(targetUser, 100) {
			add(UserLoginEvent{
				TS:     h[0],
				User:   targetUser,
				Type:   "shell",
				From:   "history",
				TTY:    "bash",
				Detail: h[1],
			})
		}
	}

	sort.Slice(events, func(i, j int) bool {
		return events[i].TS > events[j].TS
	})
	if len(events) > maxEvents {
		events = events[:maxEvents]
	}
	return events
}

func readUserShellHistory(username string, maxLines int) [][2]string {
	var raw string
	if os.Geteuid() == 0 {
		u, err := user.Lookup(username)
		if err == nil && u.HomeDir != "" {
			for _, rel := range []string{".bash_history", ".zsh_history"} {
				if b, err := os.ReadFile(filepath.Join(u.HomeDir, rel)); err == nil && len(b) > 0 {
					raw = string(b)
					break
				}
			}
		}
	} else if _, err := os.Stat(config.PantauHistoryCmd); err == nil {
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		out, err := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauHistoryCmd, username).Output()
		cancel()
		if err == nil {
			raw = string(out)
		}
	}
	if raw == "" {
		return nil
	}

	lines := strings.Split(strings.TrimSpace(raw), "\n")
	var out [][2]string
	var pendingTS string
	for _, ln := range lines {
		ln = strings.TrimSpace(ln)
		if ln == "" || strings.HasPrefix(ln, "#PANTAU_MTIME:") {
			continue
		}
		if strings.HasPrefix(ln, "#") && len(ln) > 1 {
			if ep, err := strconv.ParseInt(ln[1:], 10, 64); err == nil && ep > 1000000000 {
				pendingTS = time.Unix(ep, 0).Format("2006-01-02 15:04:05")
				continue
			}
		}
		out = append(out, [2]string{pendingTS, ln})
		pendingTS = ""
	}
	if len(out) > maxLines {
		out = out[len(out)-maxLines:]
	}
	return out
}
