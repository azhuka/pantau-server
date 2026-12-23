package security

import (
	"context"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"pantau-agent/internal/config"
)

var (
	reOOMKernel  = regexp.MustCompile(`(?i)(?:Out of memory:\s*Kill(?:ed)?\s*process\s*(\d+)\s*\(([^)]+)\)|oom-kill:.*?task=([^\s,]+),\s*pid=(\d+))`)
	reOOMSystemd = regexp.MustCompile(`(?i)(\S+\.service):\s*A process of this unit has been killed by the OOM killer`)
	reDiskIO     = regexp.MustCompile(`(?i)(?:blk_update_request:\s*I/O error,\s*dev\s*([a-zA-Z0-9_/]+)|Buffer I/O error on (?:dev|device)\s*([a-zA-Z0-9_/]+)|(?:EXT4|XFS|BTRFS)[- ](?:fs )?error.*?device\s*([a-zA-Z0-9_/]+)|Remounting filesystem read-only)`)
	reSegfault   = regexp.MustCompile(`(?i)(\S+)\[(\d+)\]:\s*segfault at [0-9a-fA-F]+\s+ip\s+[0-9a-fA-F]+\s+sp\s+[0-9a-fA-F]+`)
	rePanic      = regexp.MustCompile(`(?i)(?:Kernel panic - not syncing:\s*(.*)|\[Hardware Error\]:\s*(Machine check events logged.*))`)

	logMu          sync.Mutex
	syslogCacheAt  time.Time
	syslogCacheVal []SystemLogEvent

	availLogsAt  time.Time
	availLogsVal []AvailableLog

	kernelCacheAt  time.Time
	kernelCacheVal *KernelEventsResult
)

// SystemLogEvent matches `system_logs[]`.
type SystemLogEvent struct {
	Time     string `json:"time"`
	Unit     string `json:"unit"`
	Message  string `json:"message"`
	Priority int    `json:"priority"`
}

// AvailableLog matches `available_logs[]`.
type AvailableLog struct {
	ID    string `json:"id"`
	Group string `json:"group"`
	Name  string `json:"name"`
	Desc  string `json:"desc"`
}

// KernelEvent matches `kernel_events.events[]`.
type KernelEvent struct {
	Type    string  `json:"type"`
	Time    string  `json:"time"`
	Epoch   float64 `json:"epoch"`
	Proc    string  `json:"proc,omitempty"`
	PID     int     `json:"pid,omitempty"`
	Dev     string  `json:"dev,omitempty"`
	Detail  string  `json:"detail,omitempty"`
	Unit    string  `json:"unit"`
	Message string  `json:"message"`
}

// KernelEventsResult matches `kernel_events`.
type KernelEventsResult struct {
	OOMKillCount int           `json:"oom_kill_count"`
	Events       []KernelEvent `json:"events"`
}

// CollectSystemLogs runs `journalctl -p 3` (30s cache).
func CollectSystemLogs(lines int) []SystemLogEvent {
	if lines <= 0 {
		lines = 25
	}
	now := time.Now()
	logMu.Lock()
	if syslogCacheVal != nil && now.Sub(syslogCacheAt) < 30*time.Second {
		c := append([]SystemLogEvent{}, syslogCacheVal...)
		logMu.Unlock()
		return c
	}
	logMu.Unlock()

	events := []SystemLogEvent{}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	out, err := exec.CommandContext(ctx, "journalctl", "-p", "3", "-n", strconv.Itoa(lines), "-r", "--no-pager", "-o", "json").Output()
	cancel()
	if err == nil {
		for _, ln := range strings.Split(string(out), "\n") {
			ln = strings.TrimSpace(ln)
			if ln == "" {
				continue
			}
			var d map[string]any
			if json.Unmarshal([]byte(ln), &d) != nil {
				continue
			}
			timeStr := ""
			if tsStr, ok := d["__REALTIME_TIMESTAMP"].(string); ok {
				if us, err := strconv.ParseInt(tsStr, 10, 64); err == nil {
					timeStr = time.UnixMicro(us).UTC().Format("2006-01-02 15:04:05")
				}
			}
			unit, _ := d["_SYSTEMD_UNIT"].(string)
			if unit == "" {
				unit, _ = d["SYSLOG_IDENTIFIER"].(string)
			}
			if unit == "" {
				unit = "-"
			}
			msg, _ := d["MESSAGE"].(string)
			msg = strings.TrimSpace(msg)
			if len(msg) > 400 {
				msg = msg[:400]
			}
			prio := 3
			if ps, ok := d["PRIORITY"].(string); ok {
				if p, err := strconv.Atoi(ps); err == nil {
					prio = p
				}
			}
			events = append(events, SystemLogEvent{
				Time:     timeStr,
				Unit:     unit,
				Message:  msg,
				Priority: prio,
			})
		}
	}

	logMu.Lock()
	syslogCacheVal = events
	syslogCacheAt = now
	logMu.Unlock()
	return events
}

// CollectAvailableLogs discovers standard and /var/log/*/*.log files (45s cache).
func CollectAvailableLogs() []AvailableLog {
	now := time.Now()
	logMu.Lock()
	if len(availLogsVal) > 0 && now.Sub(availLogsAt) < 45*time.Second {
		c := append([]AvailableLog{}, availLogsVal...)
		logMu.Unlock()
		return c
	}
	logMu.Unlock()

	avail := []AvailableLog{}
	seen := map[string]bool{}
	add := func(id, group, name, path string) {
		if path == "" || seen[path] {
			return
		}
		if info, err := os.Stat(path); err == nil && !info.IsDir() {
			seen[path] = true
			avail = append(avail, AvailableLog{ID: id, Group: group, Name: name, Desc: path})
		}
	}

	if _, err := os.Stat(config.AuthFile); err == nil {
		add("AUTH", "Security & System", "SSH & Sudo Authentication Log", config.AuthFile)
	} else if _, err := os.Stat("/var/log/secure"); err == nil {
		add("AUTH", "Security & System", "SSH & Sudo Authentication Log", "/var/log/secure")
	}

	if _, err := os.Stat(config.SyslogFile); err == nil {
		add("SYSLOG", "Security & System", "System Syslog", config.SyslogFile)
	} else if _, err := os.Stat("/var/log/messages"); err == nil {
		add("SYSLOG", "Security & System", "System Syslog", "/var/log/messages")
	}

	for _, cand := range [][2]string{
		{"/var/log/dpkg.log", "Package History (dpkg.log)"},
		{"/var/log/apt/history.log", "APT History (history.log)"},
		{"/var/log/dnf.log", "DNF History (dnf.log)"},
		{"/var/log/yum.log", "YUM History (yum.log)"},
		{"/var/log/pacman.log", "Pacman History (pacman.log)"},
	} {
		if info, err := os.Stat(cand[0]); err == nil && !info.IsDir() {
			add("DPKG", "Security & System", cand[1], cand[0])
			break
		}
	}

	if entries, err := os.ReadDir("/var/log"); err == nil {
		for _, e := range entries {
			if !e.IsDir() || strings.HasPrefix(e.Name(), ".") {
				continue
			}
			sub := strings.ToLower(e.Name())
			grp := "Service (" + e.Name() + ")"
			switch {
			case containsAny(sub, "nginx", "apache", "httpd", "caddy", "lighttpd", "traefik"):
				grp = "Web Server"
			case containsAny(sub, "mysql", "mariadb", "postgres", "redis", "mongo"):
				grp = "Database"
			case containsAny(sub, "mail", "postfix", "exim"):
				grp = "Mail Server"
			}
			subDir := filepath.Join("/var/log", e.Name())
			if subFiles, err := os.ReadDir(subDir); err == nil {
				for _, sf := range subFiles {
					if sf.IsDir() || !strings.HasSuffix(sf.Name(), ".log") || strings.HasPrefix(sf.Name(), ".") {
						continue
					}
					low := strings.ToLower(sf.Name())
					if strings.HasSuffix(low, ".gz") || strings.HasSuffix(low, ".1") || strings.HasSuffix(low, ".2") || strings.HasSuffix(low, ".old") || strings.HasSuffix(low, ".bak") {
						continue
					}
					stem := strings.TrimSuffix(sf.Name(), ".log")
					logID := strings.ToUpper(e.Name()) + "_" + strings.ToUpper(strings.ReplaceAll(stem, "-", "_"))
					disp := strings.Title(e.Name()) + " " + strings.Title(stem) + " Log"
					add(logID, grp, disp, filepath.Join(subDir, sf.Name()))
				}
			}
		}
	}

	avail = append(avail, AvailableLog{
		ID:    "SYSTEM_ERRORS",
		Group: "Security & System",
		Name:  "Critical System Error Journal",
		Desc:  "journalctl -p 0..3",
	})

	logMu.Lock()
	availLogsVal = avail
	availLogsAt = now
	logMu.Unlock()
	return avail
}

func containsAny(s string, subs ...string) bool {
	for _, sub := range subs {
		if strings.Contains(s, sub) {
			return true
		}
	}
	return false
}

func readVMStatOOM() int {
	raw, err := os.ReadFile("/proc/vmstat")
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if strings.HasPrefix(line, "oom_kill ") {
			parts := strings.Fields(line)
			if len(parts) >= 2 {
				v, _ := strconv.Atoi(parts[1])
				return v
			}
		}
	}
	return 0
}

// CollectKernelEvents scans kernel journal and syslogs for OOM/IO/segfault/panic (25s cache).
func CollectKernelEvents(syslogs []SystemLogEvent) KernelEventsResult {
	now := time.Now()
	logMu.Lock()
	if kernelCacheVal != nil && now.Sub(kernelCacheAt) < 25*time.Second {
		c := *kernelCacheVal
		logMu.Unlock()
		return c
	}
	logMu.Unlock()

	oomCount := readVMStatOOM()
	events := []KernelEvent{}
	seenKeys := map[string]bool{}

	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Second)
	out, err := exec.CommandContext(ctx, "journalctl", "-k", "-b", "0", "-n", "80", "-r", "--no-pager", "-o", "json").Output()
	cancel()
	if err == nil {
		for _, ln := range strings.Split(string(out), "\n") {
			ln = strings.TrimSpace(ln)
			if ln == "" {
				continue
			}
			var d map[string]any
			if json.Unmarshal([]byte(ln), &d) != nil {
				continue
			}
			msg, _ := d["MESSAGE"].(string)
			msg = strings.TrimSpace(msg)
			if msg == "" {
				continue
			}
			var epoch float64
			timeStr := ""
			if tsStr, ok := d["__REALTIME_TIMESTAMP"].(string); ok {
				if us, err := strconv.ParseInt(tsStr, 10, 64); err == nil {
					epoch = float64(us) / 1e6
					timeStr = time.UnixMicro(us).UTC().Format("2006-01-02 15:04:05")
				}
			}
			unit, _ := d["_SYSTEMD_UNIT"].(string)
			if unit == "" {
				unit, _ = d["SYSLOG_IDENTIFIER"].(string)
			}
			if unit == "" {
				unit = "kernel"
			}
			truncMsg := msg
			if len(truncMsg) > 300 {
				truncMsg = truncMsg[:300]
			}
			tsPrefix := timeStr
			if len(tsPrefix) > 16 {
				tsPrefix = tsPrefix[:16]
			}

			if m := reOOMKernel.FindStringSubmatch(msg); len(m) >= 5 {
				pidStr := m[1]
				if pidStr == "" {
					pidStr = m[4]
				}
				proc := m[2]
				if proc == "" {
					proc = m[3]
				}
				if proc == "" {
					proc = "process"
				}
				key := "oom:" + proc + ":" + pidStr + ":" + tsPrefix
				if !seenKeys[key] {
					seenKeys[key] = true
					pid, _ := strconv.Atoi(pidStr)
					events = append(events, KernelEvent{
						Type: "oom_kill", Time: timeStr, Epoch: epoch, Proc: proc, PID: pid, Unit: unit, Message: truncMsg,
					})
				}
				continue
			}
			if m := reDiskIO.FindStringSubmatch(msg); len(m) >= 4 {
				dev := m[1]
				if dev == "" {
					dev = m[2]
				}
				if dev == "" {
					dev = m[3]
				}
				if dev == "" {
					dev = "storage"
				}
				key := "disk_io:" + dev + ":" + tsPrefix
				if !seenKeys[key] {
					seenKeys[key] = true
					events = append(events, KernelEvent{
						Type: "disk_io_error", Time: timeStr, Epoch: epoch, Dev: dev, Unit: unit, Message: truncMsg,
					})
				}
				continue
			}
			if m := reSegfault.FindStringSubmatch(msg); len(m) >= 3 {
				key := "segfault:" + m[1] + ":" + m[2] + ":" + tsPrefix
				if !seenKeys[key] {
					seenKeys[key] = true
					pid, _ := strconv.Atoi(m[2])
					events = append(events, KernelEvent{
						Type: "segfault", Time: timeStr, Epoch: epoch, Proc: m[1], PID: pid, Unit: unit, Message: truncMsg,
					})
				}
				continue
			}
			if m := rePanic.FindStringSubmatch(msg); len(m) >= 3 {
				det := m[1]
				if det == "" {
					det = m[2]
				}
				if det == "" {
					det = "Kernel Panic"
				}
				if len(det) > 100 {
					det = det[:100]
				}
				key := "panic:" + tsPrefix
				if !seenKeys[key] {
					seenKeys[key] = true
					events = append(events, KernelEvent{
						Type: "kernel_panic", Time: timeStr, Epoch: epoch, Detail: det, Unit: unit, Message: truncMsg,
					})
				}
			}
		}
	}

	for _, log := range syslogs {
		if m := reOOMSystemd.FindStringSubmatch(log.Message); len(m) >= 2 {
			uName := m[1]
			procName := strings.TrimSuffix(uName, ".service")
			tsPrefix := log.Time
			if len(tsPrefix) > 16 {
				tsPrefix = tsPrefix[:16]
			}
			key := "oom:" + procName + ":0:" + tsPrefix
			if !seenKeys[key] {
				seenKeys[key] = true
				trunc := log.Message
				if len(trunc) > 300 {
					trunc = trunc[:300]
				}
				ep := float64(0)
				if parsedT, ok := parseAuthLineUTC(log.Time, time.Now()); ok {
					ep = float64(parsedT.Unix())
				} else {
					continue
				}
				events = append(events, KernelEvent{
					Type: "oom_kill", Time: log.Time, Epoch: ep, Proc: procName, PID: 0, Unit: uName, Message: trunc,
				})
			}
		}
	}

	if len(events) > 30 {
		events = events[:30]
	}
	res := KernelEventsResult{OOMKillCount: oomCount, Events: events}
	logMu.Lock()
	kernelCacheVal = &res
	kernelCacheAt = now
	logMu.Unlock()
	return res
}
