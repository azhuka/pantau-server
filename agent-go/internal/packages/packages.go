package packages

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

// UpgradablePkg matches an item in `apt.packages`.
type UpgradablePkg struct {
	Name    string `json:"name"`
	Version string `json:"version"`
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

func lastAptUpdateISO() *string {
	dirs := []string{
		"/var/lib/apt/lists", "/var/cache/apt",
		"/var/cache/dnf", "/var/cache/yum", "/var/lib/dnf",
		"/var/lib/pacman/sync",
	}
	var latest time.Time
	for _, base := range dirs {
		entries, err := os.ReadDir(base)
		if err != nil {
			continue
		}
		for _, e := range entries {
			info, err := os.Stat(filepath.Join(base, e.Name()))
			if err != nil {
				continue
			}
			if info.ModTime().After(latest) {
				latest = info.ModTime()
			}
		}
	}
	if latest.IsZero() {
		return nil
	}
	s := latest.Format("2006-01-02T15:04:05")
	return &s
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
			line = strings.TrimSpace(line)
			low := strings.ToLower(line)
			if line == "" || !strings.Contains(line, "/") || strings.HasPrefix(low, "listing") {
				continue
			}
			if strings.Contains(low, "upgradable") || strings.Contains(low, "upgradeable") {
				fields := strings.Fields(line)
				if len(fields) > 0 {
					name, _, _ := strings.Cut(fields[0], "/")
					ver := ""
					if len(fields) > 1 {
						ver = fields[1]
					}
					if name != "" {
						apt.Upgradable++
						apt.Packages = append(apt.Packages, UpgradablePkg{Name: name, Version: ver})
					}
				}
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
					if len(fields) >= 2 && strings.Contains(fields[0], ".") {
						name, _, _ := strings.Cut(fields[0], ".")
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
			b.WriteString(string(rune(info.Size())))
			b.WriteByte(';')
		}
	}
	return b.String()
}
