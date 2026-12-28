package security

import (
	"context"
	"crypto/x509"
	"encoding/pem"
	"math"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"pantau-agent/internal/config"
)

var (
	envAssignRe = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*\s*=`)
	procPIDRe   = regexp.MustCompile(`"([^"]+)",pid=(\d+)`)

	cfCacheMu    sync.Mutex
	cronCacheAt  time.Time
	cronCacheVal *CronResult

	fwCacheAt  time.Time
	fwCacheVal *FirewallInfo

	portsCacheAt  time.Time
	portsCacheVal []ListeningPort

	sslCacheAt  time.Time
	sslCacheVal []SSLCertInfo
)

// CronItem matches an item in `cron_jobs.crons`.
type CronItem struct {
	Type      string `json:"type"`
	Source    string `json:"source"`
	Line      int    `json:"line"`
	Schedule  string `json:"schedule"`
	User      string `json:"user"`
	Command   string `json:"command"`
	IsManaged bool   `json:"is_managed"`
	Ident     string `json:"ident"`
	IsEnabled bool   `json:"is_enabled"`
}

// SystemdTimer matches an item in `cron_jobs.timers`.
type SystemdTimer struct {
	Unit     string `json:"unit"`
	Next     string `json:"next"`
	Left     string `json:"left"`
	Last     string `json:"last"`
	Passed   string `json:"passed"`
	Activates string `json:"activates"`
}

// CronResult matches `cron_jobs` in /api/report.
type CronResult struct {
	Crons  []CronItem     `json:"jobs"`
	Timers []SystemdTimer `json:"timers"`
}

// BlockedIP matches `firewall.blocked_ips[]`.
type BlockedIP struct {
	Num    string `json:"num"`
	Pkts   string `json:"pkts"`
	Bytes  string `json:"bytes"`
	Source string `json:"source"`
}

// FirewallInfo matches `firewall` in /api/report.
type FirewallInfo struct {
	Backend    string      `json:"backend"`
	Status     string      `json:"status"`
	Rules      []string    `json:"rules"`
	BlockedIPs []BlockedIP `json:"blocked_ips"`
}

// ListeningPort matches `listening_ports[]`.
type ListeningPort struct {
	Proto      string `json:"proto"`
	IP         string `json:"ip"`
	Port       int    `json:"port"`
	Proc       string `json:"proc"`
	PID        *int   `json:"pid"`
	PName      string `json:"pname"`
	IsLoopback bool   `json:"is_loopback"`
	IsPublic   bool   `json:"is_public"`
}

// SSLCertInfo matches `ssl_certs[]`.
type SSLCertInfo struct {
	Path       string   `json:"path"`
	Subject    string   `json:"subject"`
	Domains    []string `json:"domains"`
	Issuer     string   `json:"issuer"`
	NotAfter   string   `json:"not_after"`
	DaysLeft   int      `json:"days_left"`
	IsExpired  bool     `json:"is_expired"`
	IsCritical bool     `json:"is_critical"`
	IsWarning  bool     `json:"is_warning"`
	IsCustom   bool     `json:"is_custom"`
}

// CollectCronJobs parses /etc/crontab, /etc/cron.d/*, and systemd timers (30s cache).
func CollectCronJobs() CronResult {
	now := time.Now()
	cfCacheMu.Lock()
	if cronCacheVal != nil && now.Sub(cronCacheAt) < 30*time.Second {
		c := *cronCacheVal
		cfCacheMu.Unlock()
		return c
	}
	cfCacheMu.Unlock()

	items := []CronItem{}
	parseCronFile("/etc/crontab", false, &items)
	if matches, err := filepath.Glob("/etc/cron.d/*"); err == nil {
		sort.Strings(matches)
		for _, p := range matches {
			if strings.HasPrefix(filepath.Base(p), ".") {
				continue
			}
			parseCronFile(p, true, &items)
		}
	}

	timers := []SystemdTimer{}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	out, err := exec.CommandContext(ctx, "systemctl", "list-timers", "--all", "--no-pager", "--no-legend").Output()
	cancel()
	if err == nil {
		for _, line := range strings.Split(string(out), "\n") {
			fields := strings.Fields(line)
			if len(fields) >= 2 {
				unit := ""
				activates := ""
				for _, f := range fields {
					if strings.HasSuffix(f, ".timer") {
						unit = f
					} else if strings.HasSuffix(f, ".service") {
						activates = f
					}
				}
				if unit != "" {
					timers = append(timers, SystemdTimer{
						Unit:      unit,
						Activates: activates,
					})
				}
			}
		}
	}

	res := CronResult{Crons: items, Timers: timers}
	cfCacheMu.Lock()
	cronCacheVal = &res
	cronCacheAt = now
	cfCacheMu.Unlock()
	return res
}

func parseCronFile(path string, checkManaged bool, items *[]CronItem) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return
	}
	bname := filepath.Base(path)
	isManaged := checkManaged && strings.HasPrefix(bname, "pantau-")
	ident := ""
	if isManaged {
		ident = strings.TrimPrefix(bname, "pantau-")
	}
	for idx, line := range strings.Split(string(raw), "\n") {
		s := strings.TrimSpace(line)
		isEnabled := true
		if strings.HasPrefix(s, "# DISABLED_BY_PANTAU") {
			isEnabled = false
			s = strings.TrimSpace(strings.TrimPrefix(s, "# DISABLED_BY_PANTAU"))
		} else if s == "" || strings.HasPrefix(s, "#") {
			continue
		}
		if envAssignRe.MatchString(s) {
			continue
		}
		parts := strings.Fields(s)
		if len(parts) >= 7 {
			*items = append(*items, CronItem{
				Type:      "cron",
				Source:    path,
				Line:      idx + 1,
				Schedule:  strings.Join(parts[0:5], " "),
				User:      parts[5],
				Command:   strings.Join(parts[6:], " "),
				IsManaged: isManaged,
				Ident:     ident,
				IsEnabled: isEnabled,
			})
		}
	}
}

// InvalidateFirewallCache clears the cached firewall snapshot so the next CollectFirewall call refreshes immediately.
func InvalidateFirewallCache() {
	cfCacheMu.Lock()
	fwCacheVal = nil
	fwCacheAt = time.Time{}
	cfCacheMu.Unlock()
}

// CollectFirewall inspects UFW / iptables status and blocked IPs (20s cache).
func CollectFirewall() FirewallInfo {
	now := time.Now()
	cfCacheMu.Lock()
	if fwCacheVal != nil && now.Sub(fwCacheAt) < 20*time.Second {
		c := *fwCacheVal
		cfCacheMu.Unlock()
		return c
	}
	cfCacheMu.Unlock()

	fw := FirewallInfo{
		Backend:    "unknown",
		Status:     "inactive",
		Rules:      []string{},
		BlockedIPs: []BlockedIP{},
	}

	var rawOutput string
	if os.Geteuid() != 0 {
		ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
		out, err := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFirewallCmd, "status").Output()
		cancel()
		if err == nil {
			rawOutput = string(out)
		}
	} else {
		ctx1, c1 := context.WithTimeout(context.Background(), 5*time.Second)
		uOut, _ := exec.CommandContext(ctx1, "ufw", "status", "verbose").Output()
		c1()
		ctx2, c2 := context.WithTimeout(context.Background(), 5*time.Second)
		iOut, _ := exec.CommandContext(ctx2, "iptables", "-L", "INPUT", "-n", "-v", "--line-numbers").Output()
		c2()
		rawOutput = string(uOut) + "\n--- IPTABLES\n" + string(iOut)
	}

	if rawOutput != "" {
		lines := []string{}
		hasUFW := false
		for _, l := range strings.Split(rawOutput, "\n") {
			l = strings.TrimSpace(l)
			if l == "" {
				continue
			}
			lines = append(lines, l)
			low := strings.ToLower(l)
			if strings.Contains(low, "ufw status") || strings.Contains(low, "status: ") {
				hasUFW = true
			}
		}
		if hasUFW {
			fw.Backend = "ufw"
			for _, l := range lines {
				low := strings.ToLower(l)
				if strings.HasPrefix(low, "status:") {
					if strings.Contains(low, "active") && !strings.Contains(low, "inactive") {
						fw.Status = "active"
					} else {
						fw.Status = "inactive"
					}
					break
				}
			}
		} else {
			fw.Backend = "iptables"
			fw.Status = "active"
		}

		inRules, inIptables := false, false
		for _, l := range lines {
			if strings.HasPrefix(l, "--- IPTABLES") {
				inIptables = true
				inRules = false
				continue
			}
			if !inIptables {
				if strings.HasPrefix(l, "--") {
					inRules = true
					continue
				}
				if inRules {
					if len(l) > 120 {
						l = l[:120]
					}
					fw.Rules = append(fw.Rules, l)
				}
			} else {
				parts := strings.Fields(l)
				if len(parts) >= 9 && parts[3] == "DROP" {
					fw.BlockedIPs = append(fw.BlockedIPs, BlockedIP{
						Num:    parts[0],
						Pkts:   parts[1],
						Bytes:  parts[2],
						Source: parts[8],
					})
				}
			}
		}
	}

	if rawOutput == "" || fw.Backend == "unknown" {
		if b, err := os.ReadFile("/etc/ufw/ufw.conf"); err == nil {
			fw.Backend = "ufw"
			for _, line := range strings.Split(string(b), "\n") {
				s := strings.TrimSpace(line)
				if strings.HasPrefix(s, "ENABLED=") {
					val := strings.Trim(strings.ToLower(strings.TrimPrefix(s, "ENABLED=")), `"' `)
					if val == "yes" {
						fw.Status = "active"
					} else {
						fw.Status = "inactive"
					}
					break
				}
			}
		} else if _, err := exec.LookPath("ufw"); err == nil {
			fw.Backend = "ufw"
			ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
			out, _ := exec.CommandContext(ctx, "systemctl", "is-active", "ufw").Output()
			cancel()
			if strings.TrimSpace(strings.ToLower(string(out))) == "active" {
				fw.Status = "active"
			}
		} else if _, err := exec.LookPath("iptables"); err == nil {
			fw.Backend = "iptables"
			fw.Status = "active"
		}
	}

	if len(fw.Rules) > 100 {
		fw.Rules = fw.Rules[:100]
	}
	if len(fw.BlockedIPs) > 100 {
		fw.BlockedIPs = fw.BlockedIPs[:100]
	}

	cfCacheMu.Lock()
	fwCacheVal = &fw
	fwCacheAt = now
	cfCacheMu.Unlock()
	return fw
}

// CollectListeningPorts runs `ss -tulpn` (with sudo fallback) with 15s cache.
func CollectListeningPorts() []ListeningPort {
	now := time.Now()
	cfCacheMu.Lock()
	if portsCacheVal != nil && now.Sub(portsCacheAt) < 15*time.Second {
		c := append([]ListeningPort{}, portsCacheVal...)
		cfCacheMu.Unlock()
		return c
	}
	cfCacheMu.Unlock()

	var out []byte
	var err error
	if os.Geteuid() == 0 {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		out, err = exec.CommandContext(ctx, config.SSBin, "-tulpn").Output()
		cancel()
	} else {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		out, err = exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.SSBin, "-tulpn").Output()
		cancel()
		if err != nil {
			ctx2, cancel2 := context.WithTimeout(context.Background(), 5*time.Second)
			out, err = exec.CommandContext(ctx2, config.SSBin, "-tulpn").Output()
			cancel2()
		}
	}

	ports := []ListeningPort{}
	if err == nil {
		ports = parseListeningPorts(string(out))
	}

	cfCacheMu.Lock()
	portsCacheVal = ports
	portsCacheAt = now
	cfCacheMu.Unlock()
	return ports
}

func parseListeningPorts(output string) []ListeningPort {
	ports := []ListeningPort{}
	seen := map[string]bool{}
	lines := strings.Split(output, "\n")
	if len(lines) <= 1 {
		return ports
	}
	for _, line := range lines[1:] {
		parts := strings.Fields(line)
		if len(parts) < 5 {
			continue
		}
		proto := strings.ToLower(parts[0])
		local := parts[4]
		idx := strings.LastIndex(local, ":")
		if idx < 0 {
			continue
		}
		ip := local[:idx]
		port, err := strconv.Atoi(local[idx+1:])
		if err != nil {
			continue
		}
		var pidPtr *int
		pname := ""
		proc := ""
		if len(parts) > 5 {
			tail := strings.Join(parts[5:], " ")
			if m := procPIDRe.FindStringSubmatch(tail); len(m) == 3 {
				pname = m[1]
				if p, err := strconv.Atoi(m[2]); err == nil {
					pidPtr = &p
					proc = pname + " (PID " + strconv.Itoa(p) + ")"
				}
			} else if len(parts) >= 7 {
				proc = parts[6]
			}
		}
		dedupKey := proto + "|" + ip + "|" + strconv.Itoa(port) + "|" + pname
		if seen[dedupKey] {
			continue
		}
		seen[dedupKey] = true
		cleanIP := strings.Trim(ip, "[]")
		isLB := cleanIP == "127.0.0.1" || cleanIP == "::1" || cleanIP == "127.0.0.53" || cleanIP == "127.0.0.54" ||
			strings.HasPrefix(cleanIP, "127.0.0.") || strings.HasSuffix(cleanIP, "%lo")
		ports = append(ports, ListeningPort{
			Proto:      proto,
			IP:         ip,
			Port:       port,
			Proc:       proc,
			PID:        pidPtr,
			PName:      pname,
			IsLoopback: isLB,
			IsPublic:   !isLB,
		})
		if len(ports) >= 120 {
			break
		}
	}
	return ports
}

// CollectSSLCerts inspects PEM certificates in standard and custom paths (300s cache).
func CollectSSLCerts() []SSLCertInfo {
	now := time.Now()
	cfCacheMu.Lock()
	if sslCacheVal != nil && now.Sub(sslCacheAt) < 300*time.Second {
		c := append([]SSLCertInfo{}, sslCacheVal...)
		cfCacheMu.Unlock()
		return c
	}
	cfCacheMu.Unlock()

	seenFiles := map[string]bool{}
	customReals := map[string]bool{}
	foundPaths := []string{}

	if raw, err := os.ReadFile("/etc/pantau/custom_ssl.conf"); err == nil {
		for _, line := range strings.Split(string(raw), "\n") {
			cpath := strings.TrimSpace(line)
			if cpath == "" || strings.HasPrefix(cpath, "#") {
				continue
			}
			if info, err := os.Stat(cpath); err == nil && !info.IsDir() {
				if real, err := filepath.EvalSymlinks(cpath); err == nil {
					customReals[real] = true
					if !seenFiles[real] {
						seenFiles[real] = true
						foundPaths = append(foundPaths, cpath)
					}
				}
			}
		}
	}

	patterns := []string{
		"/etc/letsencrypt/live/*/fullchain.pem",
		"/etc/ssl/certs/*.crt",
		"/etc/nginx/ssl/*.crt",
		"/etc/apache2/ssl/*.crt",
	}
	for _, pat := range patterns {
		matches, _ := filepath.Glob(pat)
		sort.Strings(matches)
		for _, p := range matches {
			if real, err := filepath.EvalSymlinks(p); err == nil {
				if !seenFiles[real] {
					seenFiles[real] = true
					foundPaths = append(foundPaths, p)
				}
			}
		}
	}

	certs := []SSLCertInfo{}
	utcNow := now.UTC()
	for i, p := range foundPaths {
		if i >= 50 {
			break
		}
		raw, err := os.ReadFile(p)
		if err != nil {
			continue
		}
		block, _ := pem.Decode(raw)
		if block == nil {
			continue
		}
		cert, err := x509.ParseCertificate(block.Bytes)
		if err != nil {
			continue
		}
		daysLeft := int(math.Floor(cert.NotAfter.UTC().Sub(utcNow).Hours() / 24))
		isCustom := false
		if real, err := filepath.EvalSymlinks(p); err == nil {
			isCustom = customReals[real]
		}
		domains := cert.DNSNames
		if len(domains) == 0 {
			if cert.Subject.CommonName != "" {
				domains = []string{cert.Subject.CommonName}
			} else if cert.Subject.String() != "" {
				domains = []string{cert.Subject.String()}
			} else {
				domains = []string{}
			}
		}
		certs = append(certs, SSLCertInfo{
			Path:       p,
			Subject:    cert.Subject.String(),
			Domains:    domains,
			Issuer:     cert.Issuer.String(),
			NotAfter:   cert.NotAfter.UTC().Format(time.RFC3339),
			DaysLeft:   daysLeft,
			IsExpired:  daysLeft < 0,
			IsCritical: daysLeft >= 0 && daysLeft <= 14,
			IsWarning:  daysLeft > 14 && daysLeft <= 30,
			IsCustom:   isCustom,
		})
	}

	cfCacheMu.Lock()
	sslCacheVal = certs
	sslCacheAt = now
	cfCacheMu.Unlock()
	return certs
}
