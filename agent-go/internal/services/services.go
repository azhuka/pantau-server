package services

import (
	"context"
	"crypto/tls"
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"pantau-agent/internal/config"
)

const (
	ephemeralStart      = 32768
	serviceDownAfter    = 3
	httpHealthCacheSecs = 30 * time.Second
)

var (
	portRe      = regexp.MustCompile(`:(\d+)\s`)
	bindAddrRe  = regexp.MustCompile(`(\S+):(\d+)\s`)
	procRe      = regexp.MustCompile(`users:\(\("([^"]+)"`)
	pidRe       = regexp.MustCompile(`pid=(\d+)`)
	svcUnitRe   = regexp.MustCompile(`/([^/]+)\.service`)
	devToolHint = []string{
		"mainthread", "code-", "vscode", "electron", "jupyter",
		"chrome", "chromedriver", "google-chrome", "chromium", "selenium", "playwright", "pytest",
		"opencode", "agy", "antigravity",
	}
	processMap = []struct{ key, val string }{
		{"sshd", "sshd"}, {"ssh", "sshd"}, {"nginx", "nginx"},
		{"apache2", "apache2"}, {"httpd", "httpd"},
		{"mysqld", "mysql"}, {"mariadbd", "mysql"},
		{"postgres", "postgresql"}, {"postgresql", "postgresql"},
		{"redis-server", "redis"}, {"redis", "redis"},
		{"dockerd", "docker"}, {"docker", "docker"},
		{"node", "nodejs"}, {"python3", "python"}, {"uvicorn", "uvicorn"},
		{"gunicorn", "gunicorn"}, {"cron", "cron"}, {"crond", "cron"},
		{"rsyslogd", "rsyslog"}, {"chronyd", "ntp"}, {"ntpd", "ntp"},
		{"mariadb-server", "mariadb"},
		{"master", "smtpd"}, {"postfix", "smtpd"},
		{"zabbix_agent2", "zabbix-agent2"}, {"zabbix_agent", "zabbix-agent"},
		{"zabbix-agent2", "zabbix-agent2"}, {"zabbix-agent", "zabbix-agent"},
	}

	mu              sync.Mutex
	sudoSSWarned    bool
	svcFailStreak   = map[int]int{}
	httpHealthCache = map[string]cachedHealth{}

	healthHTTPClient = &http.Client{
		Timeout: 5 * time.Second,
		Transport: &http.Transport{
			Proxy:           nil, // bypass http_proxy/https_proxy env vars
			TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
			DisableKeepAlives: true,
		},
		CheckRedirect: func(*http.Request, []*http.Request) error {
			return http.ErrUseLastResponse
		},
	}
)

type cachedHealth struct {
	at  time.Time
	res healthResult
}

type healthResult struct {
	ResponseTimeMS int
	HealthMessage  string
	Healthy        bool
}

// ServiceInfo matches the JSON object expected by /api/report `services` array.
type ServiceInfo struct {
	Port              int    `json:"port"`
	ProcessName       string `json:"process_name"`
	ServiceName       string `json:"service_name"`
	BindAddress       string `json:"bind_address"`
	ActiveConnections int    `json:"active_connections"`
	ResponseTimeMS    int    `json:"response_time_ms"`
	HealthMessage     string `json:"health_message"`
	Status            string `json:"status"`
}

func runCmd(timeout time.Duration, name string, args ...string) (string, string, int, error) {
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, name, args...)
	var outBuf, errBuf strings.Builder
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()
	rc := 0
	if err != nil {
		if exitErr, ok := err.(*exec.ExitError); ok {
			rc = exitErr.ExitCode()
		} else {
			rc = -1
		}
	}
	return outBuf.String(), errBuf.String(), rc, err
}

func runSS(args ...string) (string, bool) {
	if os.Geteuid() == 0 {
		out, _, rc, err := runCmd(5*time.Second, config.SSBin, args...)
		return out, err == nil && rc == 0
	}
	sudoArgs := append([]string{"-n", config.SSBin}, args...)
	out, stderr, rc, err := runCmd(5*time.Second, "/usr/bin/sudo", sudoArgs...)
	if err == nil && rc == 0 {
		return out, true
	}
	mu.Lock()
	if !sudoSSWarned && rc != 0 {
		sudoSSWarned = true
		msg := strings.TrimSpace(stderr)
		if len(msg) > 120 {
			msg = msg[:120]
		}
		fmt.Printf("[WARN] sudo ss failed (rc=%d), falling back to unprivileged ss: %s\n", rc, msg)
	}
	mu.Unlock()
	out, _, rc, err = runCmd(5*time.Second, config.SSBin, args...)
	return out, err == nil && rc == 0
}

func getProcessPath(pid int) string {
	if pid <= 0 {
		return ""
	}
	p, err := os.Readlink(fmt.Sprintf("/proc/%d/exe", pid))
	if err != nil {
		return ""
	}
	return p
}

func isDevTool(procName string, pid int) bool {
	if procName == "" {
		return false
	}
	low := strings.ToLower(procName)
	for _, hint := range devToolHint {
		if strings.Contains(low, hint) {
			return true
		}
	}
	if pid > 0 {
		p := getProcessPath(pid)
		if strings.Contains(p, ".vscode") || strings.Contains(p, "vscode-server") {
			return true
		}
		if strings.Contains(p, "node") && !strings.Contains(p, "/usr/bin") {
			return true
		}
		lowP := strings.ToLower(p)
		for _, hint := range []string{"chrome", "chromedriver", "selenium", "playwright"} {
			if strings.Contains(lowP, hint) {
				return true
			}
		}
	}
	return false
}

func getSystemdSocketService(port int) string {
	out, _, rc, err := runCmd(5*time.Second, "systemctl", "list-sockets", "--no-legend")
	if err != nil || rc != 0 {
		return ""
	}
	needle := fmt.Sprintf(":%d", port)
	for _, line := range strings.Split(strings.TrimSpace(out), "\n") {
		fields := strings.Fields(line)
		if len(fields) >= 3 && strings.HasSuffix(fields[0], needle) {
			svc := strings.TrimSuffix(fields[2], ".service")
			if svc != "" && svc != "-" {
				return svc
			}
		}
	}
	return ""
}

func getSystemdUnitFromPID(pid int) string {
	if pid <= 0 {
		return ""
	}
	raw, err := os.ReadFile(fmt.Sprintf("/proc/%d/cgroup", pid))
	if err != nil {
		return ""
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if m := svcUnitRe.FindStringSubmatch(line); len(m) == 2 {
			unit := m[1]
			if !strings.HasPrefix(unit, "session-") && !strings.HasPrefix(unit, "user@") {
				return unit
			}
		}
	}
	return ""
}

func normalizeProcessName(name string) string {
	low := strings.ToLower(name)
	for _, item := range processMap {
		if strings.Contains(low, item.key) {
			return item.val
		}
	}
	return name
}

// ParseSSListening parses `ss -tlnp` output into listening service entries.
func ParseSSListening() []ServiceInfo {
	out, ok := runSS("-tlnp")
	if !ok {
		return []ServiceInfo{}
	}
	return parseSSListeningOutput(out, getSystemdUnitFromPID, getSystemdSocketService, isDevTool)
}

func parseSSListeningOutput(
	out string,
	unitByPID func(int) string,
	socketByPort func(int) string,
	devFilter func(string, int) bool,
) []ServiceInfo {
	lines := strings.Split(strings.TrimSpace(out), "\n")
	if len(lines) <= 1 {
		return []ServiceInfo{}
	}
	services := make([]ServiceInfo, 0, len(lines)-1)
	for _, line := range lines[1:] {
		if strings.TrimSpace(line) == "" {
			continue
		}
		pm := portRe.FindStringSubmatch(line)
		if len(pm) < 2 {
			continue
		}
		port, err := strconv.Atoi(pm[1])
		if err != nil {
			continue
		}

		procName := ""
		if m := procRe.FindStringSubmatch(line); len(m) >= 2 {
			procName = m[1]
		}
		pid := 0
		if m := pidRe.FindStringSubmatch(line); len(m) >= 2 {
			pid, _ = strconv.Atoi(m[1])
		}

		if devFilter(procName, pid) {
			continue
		}

		unitName := unitByPID(pid)
		socketSvc := ""
		if procName == "" {
			socketSvc = socketByPort(port)
			if socketSvc != "" {
				procName = socketSvc
			} else {
				procName = fmt.Sprintf("port-%d", port)
			}
		}

		if port >= ephemeralStart && unitName == "" && socketSvc == "" {
			continue
		}

		if unitName != "" {
			procName = normalizeProcessName(unitName)
		} else {
			procName = normalizeProcessName(procName)
		}

		bindAddr := "0.0.0.0"
		if bm := bindAddrRe.FindStringSubmatch(line); len(bm) >= 3 && bm[2] == strconv.Itoa(port) {
			bindAddr = bm[1]
		}

		services = append(services, ServiceInfo{
			Port:        port,
			ProcessName: procName,
			ServiceName: procName,
			BindAddress: bindAddr,
		})
	}
	return services
}

func countEstablished(port int) int {
	out, ok := runSS("-tn", "state", "established", fmt.Sprintf("( sport = :%d )", port))
	if !ok {
		return 0
	}
	count := 0
	for _, line := range strings.Split(strings.TrimSpace(out), "\n") {
		if strings.TrimSpace(line) != "" {
			count++
		}
	}
	if count <= 1 {
		return 0
	}
	return count - 1
}

func isWebPort(port int) bool {
	switch port {
	case 80, 443, 8080, 8443, 8081, 8082, 3000, 5000:
		return true
	}
	return false
}

func connectHost(addr string) string {
	if addr == "" {
		return "127.0.0.1"
	}
	if idx := strings.IndexByte(addr, '%'); idx >= 0 {
		addr = addr[:idx]
	}
	addr = strings.TrimSpace(addr)
	addr = strings.TrimPrefix(addr, "[")
	addr = strings.TrimSuffix(addr, "]")
	if addr == "0.0.0.0" || addr == "::" || addr == "*" || addr == "" {
		return "127.0.0.1"
	}
	if addr == "::1" {
		return "::1"
	}
	return addr
}

func httpHealthCheck(port int, addr string) healthResult {
	scheme := "http"
	if port == 443 || port == 8443 {
		scheme = "https"
	}
	host := connectHost(addr)
	urlHost := host
	if strings.Contains(host, ":") {
		urlHost = "[" + host + "]"
	}
	targetURL := fmt.Sprintf("%s://%s:%d/", scheme, urlHost, port)

	start := time.Now()
	req, err := http.NewRequest(http.MethodGet, targetURL, nil)
	if err != nil {
		return healthResult{
			ResponseTimeMS: int(time.Since(start).Milliseconds()),
			HealthMessage:  fmt.Sprintf("Connection failed: %v", err),
			Healthy:        false,
		}
	}
	req.Host = fmt.Sprintf("%s:%d", urlHost, port)
	req.Header.Set("User-Agent", "pantau-agent/health-check")
	req.Header.Set("Connection", "close")

	resp, err := healthHTTPClient.Do(req)
	elapsedMS := int(time.Since(start).Milliseconds())
	if err != nil {
		errStr := err.Error()
		if strings.Contains(errStr, "tls:") || strings.Contains(errStr, "x509:") {
			return healthResult{
				ResponseTimeMS: elapsedMS,
				HealthMessage:  fmt.Sprintf("TLS failed (%v), service alive", err),
				Healthy:        true,
			}
		}
		if strings.Contains(errStr, "malformed HTTP") || strings.Contains(errStr, "EOF") {
			return healthResult{
				ResponseTimeMS: elapsedMS,
				HealthMessage:  fmt.Sprintf("Port open, invalid HTTP response: %v", err),
				Healthy:        true,
			}
		}
		return healthResult{
			ResponseTimeMS: elapsedMS,
			HealthMessage:  fmt.Sprintf("Connection refused / unreachable: %v", err),
			Healthy:        false,
		}
	}
	resp.Body.Close()

	note := ""
	switch {
	case resp.StatusCode >= 500:
		note = " (error page, service alive)"
	case resp.StatusCode == 301 || resp.StatusCode == 302 || resp.StatusCode == 307 || resp.StatusCode == 308:
		note = " (redirect, service alive)"
	case resp.StatusCode >= 400:
		note = " (service alive)"
	}
	return healthResult{
		ResponseTimeMS: elapsedMS,
		HealthMessage:  fmt.Sprintf("HTTP %d%s", resp.StatusCode, note),
		Healthy:        true,
	}
}

func runHealthCheck(svc ServiceInfo) healthResult {
	if !isWebPort(svc.Port) {
		return healthResult{
			ResponseTimeMS: 0,
			HealthMessage:  "Socket listening (local)",
			Healthy:        true,
		}
	}
	cacheKey := fmt.Sprintf("%d|%s", svc.Port, svc.BindAddress)
	now := time.Now()
	mu.Lock()
	if cached, ok := httpHealthCache[cacheKey]; ok && cached.res.Healthy && now.Sub(cached.at) < httpHealthCacheSecs {
		mu.Unlock()
		return cached.res
	}
	mu.Unlock()

	res := httpHealthCheck(svc.Port, svc.BindAddress)
	mu.Lock()
	httpHealthCache[cacheKey] = cachedHealth{at: now, res: res}
	mu.Unlock()
	return res
}

// DetectAllServices enumerates listening services, checks health, and applies anti-flapping.
func DetectAllServices() []ServiceInfo {
	listening := ParseSSListening()
	seenPorts := make(map[int]bool, len(listening))
	unique := make([]ServiceInfo, 0, len(listening))

	for _, svc := range listening {
		if seenPorts[svc.Port] {
			continue
		}
		seenPorts[svc.Port] = true

		svc.ActiveConnections = countEstablished(svc.Port)
		health := runHealthCheck(svc)
		svc.ResponseTimeMS = health.ResponseTimeMS
		svc.HealthMessage = health.HealthMessage

		mu.Lock()
		streak := svcFailStreak[svc.Port]
		if health.Healthy {
			svcFailStreak[svc.Port] = 0
			svc.Status = "up"
		} else {
			svcFailStreak[svc.Port] = streak + 1
			if streak+1 >= serviceDownAfter {
				svc.Status = "down"
			} else {
				svc.Status = "up"
			}
		}
		mu.Unlock()

		unique = append(unique, svc)
	}

	mu.Lock()
	for p := range svcFailStreak {
		if !seenPorts[p] {
			delete(svcFailStreak, p)
		}
	}
	for k := range httpHealthCache {
		var p int
		fmt.Sscanf(k, "%d|", &p)
		if !seenPorts[p] {
			delete(httpHealthCache, k)
		}
	}
	mu.Unlock()

	return unique
}
