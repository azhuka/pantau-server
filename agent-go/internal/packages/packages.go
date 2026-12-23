package packages

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"pantau-agent/internal/config"
)

// UpgradablePkg matches an item in `apt.packages`.
type UpgradablePkg struct {
	Name           string `json:"name"`
	Version        string `json:"version"`
	CurrentVersion string `json:"current_version,omitempty"`
}

// AptStatus matches `apt` in /api/report.
type AptStatus struct {
	Upgradable int             `json:"upgradable"`
	Packages   []UpgradablePkg `json:"packages"`
	LastUpdate *string         `json:"last_update"`
}

// InstalledPkg matches an item in `INSTALLED_PACKAGES` log request.
type InstalledPkg struct {
	Name        string `json:"name"`
	Version     string `json:"version"`
	Arch        string `json:"arch"`
	SizeKB      int    `json:"size_kb"`
	Section     string `json:"section"`
	Description string `json:"description"`
}

var (
	indexRefreshMu     sync.Mutex
	lastRefreshAttempt time.Time
)

func lastAptUpdateTime() time.Time {
	return lastAptUpdateTimeFromDirs([]string{
		"/var/lib/apt/lists",
		"/var/cache/dnf", "/var/cache/yum", "/var/lib/dnf",
		"/var/lib/pacman/sync",
	})
}

func lastAptUpdateTimeFromDirs(dirs []string) time.Time {
	var latest time.Time
	for _, base := range dirs {
		entries, err := os.ReadDir(base)
		if err != nil {
			continue
		}
		for _, e := range entries {
			name := e.Name()
			if name == "lock" || name == "partial" || name == "auxfiles" {
				continue
			}
			info, err := os.Stat(filepath.Join(base, name))
			if err != nil || info.IsDir() {
				continue
			}
			if info.ModTime().After(latest) {
				latest = info.ModTime()
			}
		}
	}
	return latest
}

func lastAptUpdateISO() *string {
	latest := lastAptUpdateTime()
	if latest.IsZero() {
		return nil
	}
	s := latest.Format("2006-01-02T15:04:05")
	return &s
}

// NeedsIndexRefresh reports whether the local package index is missing or older than maxAge.
func NeedsIndexRefresh(lastUpdate, now time.Time, maxAge time.Duration) bool {
	if lastUpdate.IsZero() {
		return true
	}
	return now.Sub(lastUpdate) >= maxAge
}

// RefreshIndexIfStale runs a non-destructive package index refresh when the local index is older than maxAge.
func RefreshIndexIfStale(maxAge time.Duration) bool {
	indexRefreshMu.Lock()
	now := time.Now()
	if !lastRefreshAttempt.IsZero() && now.Sub(lastRefreshAttempt) < maxAge {
		indexRefreshMu.Unlock()
		return false
	}
	if !NeedsIndexRefresh(lastAptUpdateTime(), now, maxAge) {
		indexRefreshMu.Unlock()
		return false
	}
	lastRefreshAttempt = now
	indexRefreshMu.Unlock()

	ctx, cancel := context.WithTimeout(context.Background(), 120*time.Second)
	defer cancel()

	var cmd *exec.Cmd
	if _, err := os.Stat(config.PantauAptCmd); err == nil {
		if os.Geteuid() == 0 {
			cmd = exec.CommandContext(ctx, config.PantauAptCmd, "update")
		} else {
			cmd = exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauAptCmd, "update")
		}
	} else if os.Geteuid() == 0 {
		if binApt := findBin("/usr/bin/apt-get", "apt-get"); binApt != "" {
			cmd = exec.CommandContext(ctx, binApt, "update", "-qq")
		} else if binDNF := findBin("/usr/bin/dnf", "dnf"); binDNF != "" {
			cmd = exec.CommandContext(ctx, binDNF, "makecache", "-q")
		}
	}
	if cmd == nil {
		return false
	}
	return cmd.Run() == nil
}

func parseAptUpgradableLine(line string) (UpgradablePkg, bool) {
	line = strings.TrimSpace(line)
	low := strings.ToLower(line)
	if line == "" || !strings.Contains(line, "/") || strings.HasPrefix(low, "listing") {
		return UpgradablePkg{}, false
	}
	if !strings.Contains(low, "upgradable") && !strings.Contains(low, "upgradeable") {
		return UpgradablePkg{}, false
	}
	fields := strings.Fields(line)
	if len(fields) == 0 {
		return UpgradablePkg{}, false
	}
	name, _, _ := strings.Cut(fields[0], "/")
	if name == "" {
		return UpgradablePkg{}, false
	}
	ver := ""
	if len(fields) > 1 {
		ver = fields[1]
	}
	curVer := ""
	if idx := strings.Index(low, "upgradable from:"); idx >= 0 {
		rest := strings.TrimSpace(line[idx+len("upgradable from:"):])
		rest, _, _ = strings.Cut(rest, "]")
		curVer = strings.TrimSpace(rest)
	}
	return UpgradablePkg{Name: name, Version: ver, CurrentVersion: curVer}, true
}

func findBin(preferred, fallback string) string {
	if _, err := os.Stat(preferred); err == nil {
		return preferred
	}
	if p, err := exec.LookPath(fallback); err == nil {
		return p
	}
	return ""
}

// CollectAPT returns upgradable package counts (apt, dnf/yum, or checkupdates).
func CollectAPT() *AptStatus {
	apt := &AptStatus{
		Upgradable: 0,
		Packages:   []UpgradablePkg{},
		LastUpdate: lastAptUpdateISO(),
	}

	binApt := findBin("/usr/bin/apt", "apt")
	if binApt == "" {
		binApt = findBin("/usr/bin/apt-get", "apt-get")
	}
	if binApt != "" {
		ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		out, _ := exec.CommandContext(ctx, binApt, "list", "--upgradable", "-qq").Output()
		cancel()
		for _, line := range strings.Split(string(out), "\n") {
			if pkg, ok := parseAptUpgradableLine(line); ok {
				apt.Upgradable++
				apt.Packages = append(apt.Packages, pkg)
			}
		}
		return apt
	}

	for _, pm := range []string{"dnf", "yum"} {
		if binRPM := findBin("/usr/bin/"+pm, pm); binRPM != "" {
			ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
			cmd := exec.CommandContext(ctx, binRPM, "check-update", "-q")
			out, err := cmd.Output()
			cancel()
			rc := 0
			if err != nil {
				if ee, ok := err.(*exec.ExitError); ok {
					rc = ee.ExitCode()
				} else {
					rc = -1
				}
			}
			if rc == 0 || rc == 100 {
				for _, line := range strings.Split(string(out), "\n") {
					line = strings.TrimSpace(line)
					if line == "" || strings.HasPrefix(line, "Last metadata") || strings.HasPrefix(line, "Obsoleting") || strings.Contains(line, "Security:") {
						continue
					}
					fields := strings.Fields(line)
					if len(fields) >= 2 {
						name := fields[0]
						if dot := strings.LastIndex(name, "."); dot > 0 {
							name = name[:dot]
						}
						apt.Upgradable++
						apt.Packages = append(apt.Packages, UpgradablePkg{Name: name, Version: fields[1]})
					}
				}
			}
			return apt
		}
	}

	if binArch := findBin("/usr/bin/checkupdates", "checkupdates"); binArch != "" {
		ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		out, _ := exec.CommandContext(ctx, binArch).Output()
		cancel()
		for _, line := range strings.Split(string(out), "\n") {
			fields := strings.Fields(strings.TrimSpace(line))
			if len(fields) == 0 {
				continue
			}
			ver := ""
			if len(fields) >= 4 && fields[2] == "->" {
				ver = fields[3]
			} else if len(fields) > 1 {
				ver = fields[1]
			}
			apt.Upgradable++
			apt.Packages = append(apt.Packages, UpgradablePkg{Name: fields[0], Version: ver})
		}
		return apt
	}

	return nil
}

// PackageStateSignature returns mtime/size signature of package DB files for change detection.
func PackageStateSignature() string {
	paths := []string{
		"/var/lib/dpkg/status",
		"/var/lib/apt/extended_states",
		"/var/lib/rpm/rpmdb.sqlite",
		"/var/lib/rpm/Packages",
		"/var/lib/pacman/local",
	}
	var b strings.Builder
	for _, p := range paths {
		if info, err := os.Stat(p); err == nil {
			b.WriteString(p)
			b.WriteByte(':')
			b.WriteString(info.ModTime().String())
			b.WriteByte(':')
			b.WriteString(strconv.FormatInt(info.Size(), 10))
			b.WriteByte(';')
		}
	}
	return b.String()
}
