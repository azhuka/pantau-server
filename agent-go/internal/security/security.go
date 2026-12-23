package security

import (
	"context"
	"os"
	"os/exec"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"pantau-agent/internal/config"
)

const securityWindow = 15 * time.Minute

var (
	acceptedRe = regexp.MustCompile(`Accepted\s+(password|publickey|keyboard-interactive(?:/pam)?)\s+for\s+(\S+)\s+from\s+([\da-fA-F:.]+)`)
	fromIPRe   = regexp.MustCompile(`from ([\da-fA-F:.]+)`)
	syslogTSRe = regexp.MustCompile(`^([A-Z][a-z]{2}\s+\d+\s+\d{2}:\d{2}:\d{2})\s`)
	isoTSRe    = regexp.MustCompile(`^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)`)

	secMu        sync.Mutex
	secCacheAt   time.Time
	secCacheData *SecuritySummary
)

// AcceptedLogin matches `security.accepted_logins[]`.
type AcceptedLogin struct {
	Method string  `json:"method"`
	User   string  `json:"user"`
	IP     string  `json:"ip"`
	Time   *string `json:"time"`
}

// SecuritySummary matches `security` in /api/report.
type SecuritySummary struct {
	Failed          int             `json:"failed"`
	InvalidUsers    int             `json:"invalid_users"`
	SourceIPs       map[string]int  `json:"source_ips"`
	AcceptedLogins  []AcceptedLogin `json:"accepted_logins"`
	PermitRootLogin string          `json:"permit_root_login"`
	Window          [2]string       `json:"window"`
	LastSeen        string          `json:"last_seen,omitempty"`
}

func collectSSHDPolicy() string {
	// OpenSSH uses first-match-wins; Ubuntu/Debian include sshd_config.d/*.conf at the top.
	var candidates []string
	if matches, err := os.ReadDir("/etc/ssh/sshd_config.d"); err == nil {
		var names []string
		for _, e := range matches {
			if strings.HasSuffix(e.Name(), ".conf") {
				names = append(names, "/etc/ssh/sshd_config.d/"+e.Name())
			}
		}
		sort.Strings(names)
		candidates = append(candidates, names...)
	}
	candidates = append(candidates, "/etc/ssh/sshd_config")
	for _, p := range candidates {
		raw, err := os.ReadFile(p)
		if err != nil {
			continue
		}
		for _, line := range strings.Split(string(raw), "\n") {
			line = strings.TrimSpace(line)
			if line == "" || strings.HasPrefix(line, "#") {
				continue
			}
			fields := strings.Fields(line)
			if len(fields) >= 1 && strings.EqualFold(fields[0], "Match") {
				break
			}
			if len(fields) >= 2 && strings.EqualFold(fields[0], "PermitRootLogin") {
				return strings.ToLower(fields[1])
			}
		}
	}
	return "prohibit-password"
}

func parseAuthLineUTC(line string, nowLocal time.Time) (time.Time, bool) {
	if m := isoTSRe.FindStringSubmatch(line); len(m) == 2 {
		s := m[1]
		for _, layout := range []string{time.RFC3339Nano, time.RFC3339, "2006-01-02T15:04:05"} {
			if t, err := time.Parse(layout, s); err == nil {
				return t.UTC(), true
			}
		}
	}
	if t, err := time.Parse("2006-01-02 15:04:05", strings.TrimSpace(line)); err == nil {
		return t.UTC(), true
	}
	if m := syslogTSRe.FindStringSubmatch(line); len(m) == 2 {
		t, err := time.ParseInLocation("Jan _2 15:04:05 2006", m[1]+" "+strconv.Itoa(nowLocal.Year()), nowLocal.Location())
		if err == nil {
			if t.After(nowLocal.Add(24 * time.Hour)) {
				t = t.AddDate(-1, 0, 0)
			}
			return t.UTC(), true
		}
	}
	return time.Time{}, false
}

// CollectSecurity gathers SSH auth failure/success summary over the last 15 minutes (60s cache).
func CollectSecurity() SecuritySummary {
	now := time.Now()
	secMu.Lock()
	if secCacheData != nil && now.Sub(secCacheAt) < 60*time.Second {
		cached := *secCacheData
		secMu.Unlock()
		return cached
	}
	secMu.Unlock()

	nowUTC := now.UTC()
	cutoffUTC := nowUTC.Add(-securityWindow)
	out := SecuritySummary{
		SourceIPs:       map[string]int{},
		AcceptedLogins:  []AcceptedLogin{},
		PermitRootLogin: collectSSHDPolicy(),
		Window: [2]string{
			cutoffUTC.Format("2006-01-02T15:04:05"),
			nowUTC.Format("2006-01-02T15:04:05"),
		},
	}

	var data string
	for _, cand := range []string{config.AuthFile, "/var/log/secure"} {
		f, err := os.Open(cand)
		if err != nil {
			continue
		}
		info, err := f.Stat()
		if err == nil {
			size := info.Size()
			const maxChunk = 4 * 1024 * 1024
			if size > maxChunk {
				_, _ = f.Seek(size-maxChunk, 0)
			}
			buf := make([]byte, minInt64(size, maxChunk))
			n, _ := f.Read(buf)
			data = string(buf[:n])
		}
		_ = f.Close()
		if data != "" {
			break
		}
	}

	if data == "" {
		ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
		b, _ := exec.CommandContext(ctx, "journalctl", "-u", "ssh", "-u", "sshd", "--since", "15 minutes ago", "-n", "300", "--no-pager").Output()
		cancel()
		data = string(b)
	}

	var lastDT time.Time
	for _, line := range strings.Split(data, "\n") {
		isInvalid := strings.Contains(line, "Invalid user")
		isFailed := strings.Contains(line, "Failed password") || strings.Contains(line, "Maximum authentication attempts")
		mAcc := acceptedRe.FindStringSubmatch(line)
		if !isInvalid && !isFailed && len(mAcc) == 0 {
			continue
		}
		lineDT, hasDT := parseAuthLineUTC(line, now)
		if hasDT && lineDT.Before(cutoffUTC) {
			continue
		}
		if len(mAcc) == 4 {
			var tPtr *string
			if hasDT {
				ts := lineDT.Format("2006-01-02T15:04:05")
				tPtr = &ts
				lastDT = lineDT
			}
			out.AcceptedLogins = append(out.AcceptedLogins, AcceptedLogin{
				Method: mAcc[1],
				User:   mAcc[2],
				IP:     mAcc[3],
				Time:   tPtr,
			})
			continue
		}
		if isFailed {
			out.Failed++
		}
		if isInvalid {
			out.InvalidUsers++
		}
		ip := "?"
		if m := fromIPRe.FindStringSubmatch(line); len(m) == 2 {
			ip = m[1]
		}
		out.SourceIPs[ip]++
		if hasDT {
			lastDT = lineDT
		}
	}

	if len(out.AcceptedLogins) > 20 {
		out.AcceptedLogins = out.AcceptedLogins[len(out.AcceptedLogins)-20:]
	}
	if !lastDT.IsZero() {
		out.LastSeen = lastDT.Format("2006-01-02T15:04:05")
	}
	if len(out.SourceIPs) > 15 {
		type kv struct {
			k string
			v int
		}
		var list []kv
		for k, v := range out.SourceIPs {
			list = append(list, kv{k, v})
		}
		sort.Slice(list, func(i, j int) bool { return list[i].v > list[j].v })
		top := map[string]int{}
		for _, item := range list[:15] {
			top[item.k] = item.v
		}
		out.SourceIPs = top
	}

	secMu.Lock()
	secCacheData = &out
	secCacheAt = now
	secMu.Unlock()
	return out
}

func minInt64(a, b int64) int64 {
	if a < b {
		return a
	}
	return b
}
