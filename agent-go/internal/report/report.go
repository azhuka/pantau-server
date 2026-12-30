package report

import (
	"fmt"
	"math/rand"
	"sync"
	"time"

	"pantau-agent/internal/accounts"
	"pantau-agent/internal/config"
	"pantau-agent/internal/fim"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/packages"
	"pantau-agent/internal/security"
	"pantau-agent/internal/services"
	"pantau-agent/internal/sysinfo"
)

var (
	aptMu   sync.Mutex
	lastApt *packages.AptStatus
)

// Payload matches the exact JSON body expected by POST /api/report.
type Payload struct {
	Hostname        string                      `json:"hostname"`
	IPAddress       string                      `json:"ip_address"`
	Services        []services.ServiceInfo      `json:"services"`
	System          sysinfo.SystemTelemetry     `json:"system"`
	Kernel          string                      `json:"kernel"`
	OSLabel         string                      `json:"os_label"`
	Arch            string                      `json:"arch"`
	AgentVersion    string                      `json:"agent_version"`
	Accounts        []accounts.AccountInfo      `json:"accounts,omitempty"`
	Units           []accounts.SystemdUnitInfo    `json:"units,omitempty"`
	Apt             *packages.AptStatus         `json:"apt,omitempty"`
	PackagesChanged bool                        `json:"packages_changed,omitempty"`
	Security        security.SecuritySummary    `json:"security"`
	HostPosture     security.HostPostureReport  `json:"host_posture"`
	WebExposure     security.WebExposureReport  `json:"web_exposure"`
	WebshellScan    *security.WebshellScanReport `json:"webshell_scan,omitempty"`
	Quarantined     []security.QuarantinedFile  `json:"quarantined_files,omitempty"`
	FailedExcerpts  map[string]string           `json:"failed_excerpts"`
	CronJobs        security.CronResult         `json:"cron_jobs"`
	Firewall        security.FirewallInfo       `json:"firewall"`
	ListeningPorts  []security.ListeningPort    `json:"listening_ports"`
	SSLCerts        []security.SSLCertInfo      `json:"ssl_certs"`
	FIM             fim.FIMResult               `json:"fim"`
	SystemLogs      []security.SystemLogEvent   `json:"system_logs"`
	AvailableLogs   []security.AvailableLog     `json:"available_logs"`
	KernelEvents    security.KernelEventsResult `json:"kernel_events"`
	HardwareSpecs   sysinfo.HardwareSpecs       `json:"hardware_specs"`
	Groups          []accounts.GroupInfo        `json:"groups"`
}

// UpdateAptCache refreshes the cached APT snapshot immediately after an interactive APT task.
func UpdateAptCache(apt *packages.AptStatus) {
	if apt == nil {
		return
	}
	aptMu.Lock()
	lastApt = apt
	aptMu.Unlock()
}

// Build constructs a full /api/report payload.
// Accounts and units are always included on every cycle; APT scan is cached and refreshed when refreshApt is true.
func Build(refreshApt bool, pkgChanged bool) Payload {
	svcs := services.DetectAllServices()
	if len(svcs) > 100 {
		svcs = svcs[:100]
	}
	sysLogs := security.CollectSystemLogs(25)

	aptMu.Lock()
	if lastApt == nil || refreshApt || pkgChanged {
		lastApt = packages.CollectAPT()
	}
	aptSnapshot := lastApt
	aptMu.Unlock()

	p := Payload{
		Hostname:        sysinfo.GetHostname(),
		IPAddress:       sysinfo.GetLocalIP(),
		Services:        svcs,
		System:          sysinfo.CollectSystem(),
		Kernel:          sysinfo.KernelRelease(),
		OSLabel:         sysinfo.OSPretty(),
		Arch:            sysinfo.Arch(),
		AgentVersion:    config.AgentVersion,
		Accounts:        accounts.CollectAccounts(),
		Units:           accounts.CollectUnits(),
		Apt:             aptSnapshot,
		PackagesChanged: pkgChanged,
		Security:        security.CollectSecurity(),
		HostPosture:     security.CollectHostPosture(false),
		WebExposure:     security.CollectWebExposure(false),
		WebshellScan:    security.GetCachedWebshellScan(),
		Quarantined:     security.ListQuarantinedFiles(),
		FailedExcerpts:  accounts.CollectFailedUnitsExcerpts(),
		CronJobs:        security.CollectCronJobs(),
		Firewall:        security.CollectFirewall(),
		ListeningPorts:  security.CollectListeningPorts(),
		SSLCerts:        security.CollectSSLCerts(),
		FIM:             fim.CollectFIM(false),
		SystemLogs:      sysLogs,
		AvailableLogs:   security.CollectAvailableLogs(),
		KernelEvents:    security.CollectKernelEvents(sysLogs),
		HardwareSpecs:   sysinfo.CollectHardwareSpecs(),
		Groups:          accounts.CollectGroups(),
	}
	return p
}

// Send posts the payload to /api/report with up to 3 attempts.
func Send(client *httpclient.Client, payload Payload) bool {
	for attempt := 1; attempt <= 3; attempt++ {
		code, _ := client.DoJSON("POST", "/api/report", payload, 10*time.Second)
		if code == 200 {
			return true
		}
		if code == 401 || code == 403 {
			fmt.Printf("[ERROR] Failed to send report (HTTP %d, unauthorized)\n", code)
			return false
		}
		if attempt == 3 {
			fmt.Printf("[ERROR] Failed to send report (HTTP %d)\n", code)
			break
		}
		jitter := time.Duration(rand.Intn(1500)) * time.Millisecond
		time.Sleep(time.Duration(2*attempt)*time.Second + jitter)
	}
	return false
}
