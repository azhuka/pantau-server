package commands

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"pantau-agent/internal/config"
)

var protectedPurgeTokens = []string{
	"agent_pantau",
	"agent-pantau",
	"pantau-agent",
	"pantau-server",
	"sshd",
	"ssh",
	"systemd",
	"dbus",
	"networkmanager",
	"networking",
	"udev",
	"journald",
	"polkit",
	"getty",
	"logind",
	"cloudflared",
	"ufw",
	"firewalld",
}

type serviceOrigin struct {
	Kind     string `json:"kind"` // package_apt | package_rpm | custom_unit | unsupported
	Unit     string `json:"unit"`
	Package  string `json:"package,omitempty"`
	UnitPath string `json:"unit_path,omitempty"`
	Reason   string `json:"reason,omitempty"`
}

type purgePreviewPayload struct {
	serviceOrigin
	Supported bool   `json:"supported"`
	DryRun    string `json:"dry_run,omitempty"`
}

func normalizePurgeUnit(raw string) (string, bool) {
	s := strings.TrimSpace(raw)
	s = strings.TrimSuffix(s, ".service")
	if s == "" || strings.Contains(s, "/") || strings.Contains(s, "..") {
		return "", false
	}
	if !validProcessRe.MatchString(s) {
		return "", false
	}
	return s, true
}

func isProtectedPurgeService(unit string) bool {
	n := strings.ToLower(strings.TrimSuffix(strings.TrimSpace(unit), ".service"))
	if n == "" {
		return true
	}
	for _, tok := range protectedPurgeTokens {
		if n == tok || strings.Contains(n, tok) {
			return true
		}
	}
	return false
}

func runTimedCmd(timeout time.Duration, env []string, name string, args ...string) (string, int, error) {
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, name, args...)
	if len(env) > 0 {
		cmd.Env = append(os.Environ(), env...)
	}
	var outBuf, errBuf strings.Builder
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()
	if ctx.Err() == context.DeadlineExceeded {
		return "Execution timeout", -1, ctx.Err()
	}
	rc := 0
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			rc = ee.ExitCode()
		} else {
			return err.Error(), -1, err
		}
	}
	stdout := strings.TrimSpace(outBuf.String())
	stderr := strings.TrimSpace(errBuf.String())
	if stdout != "" && stderr != "" {
		return stdout + "\n" + stderr, rc, nil
	}
	if stdout != "" {
		return stdout, rc, nil
	}
	return stderr, rc, nil
}

func findUnitFragmentPath(unit string) string {
	out, rc, err := runTimedCmd(10*time.Second, nil, "systemctl", "show", "-p", "FragmentPath", "--value", unit+".service")
	if err == nil && rc == 0 {
		p := strings.TrimSpace(out)
		if p != "" && strings.HasPrefix(p, "/") {
			if _, statErr := os.Stat(p); statErr == nil {
				return p
			}
		}
	}
	candidates := []string{
		filepath.Join("/etc/systemd/system", unit+".service"),
		filepath.Join("/lib/systemd/system", unit+".service"),
		filepath.Join("/usr/lib/systemd/system", unit+".service"),
	}
	for _, c := range candidates {
		if _, statErr := os.Stat(c); statErr == nil {
			return c
		}
	}
	return ""
}

func parseDpkgOwner(out string) string {
	for _, line := range strings.Split(out, "\n") {
		line = strings.TrimSpace(line)
		if strings.HasPrefix(line, "dpkg-query:") || !strings.Contains(line, ": /") {
			continue
		}
		if idx := strings.Index(line, ":"); idx > 0 {
			pkg := strings.TrimSpace(line[:idx])
			if pkg != "" && !strings.Contains(pkg, " ") {
				return pkg
			}
		}
	}
	return ""
}

func unitPathVariants(p string) []string {
	clean := filepath.Clean(p)
	out := []string{clean}
	if strings.HasPrefix(clean, "/usr/lib/") {
		out = append(out, "/lib/"+strings.TrimPrefix(clean, "/usr/lib/"))
	} else if strings.HasPrefix(clean, "/lib/") {
		out = append(out, "/usr/lib/"+strings.TrimPrefix(clean, "/lib/"))
	}
	return out
}

func detectServiceOrigin(unit string) serviceOrigin {
	if isProtectedPurgeService(unit) {
		return serviceOrigin{
			Kind:   "unsupported",
			Unit:   unit,
			Reason: fmt.Sprintf("Protected critical system service '%s' cannot be purged.", unit),
		}
	}

	fragPath := findUnitFragmentPath(unit)
	if fragPath == "" {
		return serviceOrigin{
			Kind:   "unsupported",
			Unit:   unit,
			Reason: fmt.Sprintf("No systemd unit file found for '%s' (standalone process cannot be auto-purged).", unit),
		}
	}

	pathVariants := unitPathVariants(fragPath)

	// Check dpkg ownership (Debian/Ubuntu, handling usrmerge /lib vs /usr/lib)
	if _, err := exec.LookPath("dpkg-query"); err == nil {
		for _, cand := range pathVariants {
			out, rc, _ := runTimedCmd(10*time.Second, nil, "dpkg-query", "-S", cand)
			if rc == 0 {
				if pkg := parseDpkgOwner(out); pkg != "" {
					return serviceOrigin{Kind: "package_apt", Unit: unit, Package: pkg, UnitPath: fragPath}
				}
			}
		}
	}

	// Check rpm ownership (RHEL/CentOS/Alma/Rocky)
	if _, err := exec.LookPath("rpm"); err == nil {
		for _, cand := range pathVariants {
			out, rc, _ := runTimedCmd(10*time.Second, nil, "rpm", "-qf", "--qf", "%{NAME}", cand)
			if rc == 0 {
				pkg := strings.TrimSpace(out)
				if pkg != "" && !strings.Contains(pkg, " ") {
					return serviceOrigin{Kind: "package_rpm", Unit: unit, Package: pkg, UnitPath: fragPath}
				}
			}
		}
	}

	// Custom systemd unit strictly under /etc/systemd/system/
	cleanPath := filepath.Clean(fragPath)
	if strings.HasPrefix(cleanPath, "/etc/systemd/system/") && strings.HasSuffix(cleanPath, ".service") {
		return serviceOrigin{Kind: "custom_unit", Unit: unit, UnitPath: cleanPath}
	}

	return serviceOrigin{
		Kind:     "unsupported",
		Unit:     unit,
		UnitPath: cleanPath,
		Reason:   fmt.Sprintf("Unit '%s' (%s) is not owned by a known package and is outside /etc/systemd/system/.", unit, cleanPath),
	}
}

func extractPurgeUnitParam(cmdMap, params map[string]any) (string, bool) {
	for _, k := range []string{"unit", "service_name", "name", "process_name"} {
		if v := strVal(params[k]); v != "" {
			return normalizePurgeUnit(v)
		}
		if v := strVal(cmdMap[k]); v != "" {
			return normalizePurgeUnit(v)
		}
	}
	return "", false
}

func truncateStr(s string, maxLen int) string {
	if len(s) <= maxLen {
		return s
	}
	return s[:maxLen] + "\n... (truncated)"
}

func execPurgeServicePreview(cmdMap, params map[string]any) Result {
	unit, ok := extractPurgeUnitParam(cmdMap, params)
	if !ok {
		return Result{OK: false, Output: "Invalid or missing service unit name."}
	}

	origin := detectServiceOrigin(unit)
	payload := purgePreviewPayload{
		serviceOrigin: origin,
		Supported:     origin.Kind != "unsupported",
	}

	switch origin.Kind {
	case "package_apt":
		out, _, _ := runTimedCmd(30*time.Second, []string{"DEBIAN_FRONTEND=noninteractive"}, "apt-get", "-s", "purge", origin.Package)
		payload.DryRun = truncateStr(out, 6000)
	case "package_rpm":
		mgr := "dnf"
		if _, err := exec.LookPath("dnf"); err != nil {
			mgr = "yum"
		}
		out, _, _ := runTimedCmd(30*time.Second, nil, mgr, "remove", "--assumeno", origin.Package)
		payload.DryRun = truncateStr(out, 6000)
	case "custom_unit":
		payload.DryRun = fmt.Sprintf("Will stop, disable, and delete custom unit file:\n%s\nThen run: systemctl daemon-reload", origin.UnitPath)
	}

	raw, err := json.Marshal(payload)
	if err != nil {
		return Result{OK: false, Output: "Failed to serialize purge preview."}
	}
	return Result{OK: true, Output: string(raw)}
}

func execPurgeService(cmdMap, params map[string]any) Result {
	unit, ok := extractPurgeUnitParam(cmdMap, params)
	if !ok {
		return Result{OK: false, Output: "Invalid or missing service unit name."}
	}
	if isProtectedPurgeService(unit) {
		return Result{OK: false, Output: fmt.Sprintf("Protected critical system service '%s' cannot be purged.", unit)}
	}

	origin := detectServiceOrigin(unit)
	if origin.Kind == "unsupported" {
		return Result{OK: false, Output: origin.Reason}
	}

	isRoot := os.Geteuid() == 0
	var logParts []string

	if isRoot {
		stopOut, _, _ := runTimedCmd(30*time.Second, nil, "systemctl", "stop", unit+".service")
		if stopOut != "" {
			logParts = append(logParts, "[stop] "+stopOut)
		}
		disOut, _, _ := runTimedCmd(20*time.Second, nil, "systemctl", "disable", unit+".service")
		if disOut != "" {
			logParts = append(logParts, "[disable] "+disOut)
		}
	} else {
		stopRes := runWrapper(config.PantauRestartCmd, "stop", unit)
		if stopRes.Output != "" {
			logParts = append(logParts, "[stop] "+stopRes.Output)
		}
		disRes := runWrapper(config.PantauRestartCmd, "disable", unit)
		if disRes.Output != "" {
			logParts = append(logParts, "[disable] "+disRes.Output)
		}
	}

	switch origin.Kind {
	case "package_apt":
		if !isRoot {
			res := runWrapper(config.PantauAptCmd, "purge-pkg", origin.Package)
			if strings.Contains(res.Output, "unknown argument") && strings.Contains(res.Output, "purge-pkg") {
				return Result{
					OK: false,
					Output: fmt.Sprintf(
						"Wrapper %s on this host does not support 'purge-pkg' yet. Update /usr/local/sbin/pantau-apt as root to enable non-root package purging.\n%s",
						config.PantauAptCmd,
						res.Output,
					),
				}
			}
			logParts = append(logParts, fmt.Sprintf("[pantau-apt purge-pkg %s] %s", origin.Package, truncateStr(res.Output, 4000)))
			if !res.OK {
				return Result{OK: false, Output: strings.Join(logParts, "\n")}
			}
		} else {
			out, rc, err := runTimedCmd(120*time.Second, []string{"DEBIAN_FRONTEND=noninteractive"}, "apt-get", "purge", "-y", origin.Package)
			logParts = append(logParts, fmt.Sprintf("[apt-get purge %s] %s", origin.Package, truncateStr(out, 4000)))
			if err != nil || rc != 0 {
				return Result{OK: false, Output: strings.Join(logParts, "\n")}
			}
		}
	case "package_rpm":
		if !isRoot {
			res := runWrapper(config.PantauAptCmd, "purge-pkg", origin.Package)
			if strings.Contains(res.Output, "unknown argument") && strings.Contains(res.Output, "purge-pkg") {
				return Result{
					OK: false,
					Output: fmt.Sprintf(
						"Wrapper %s on this host does not support 'purge-pkg' yet. Update /usr/local/sbin/pantau-apt as root to enable non-root package purging.\n%s",
						config.PantauAptCmd,
						res.Output,
					),
				}
			}
			logParts = append(logParts, fmt.Sprintf("[pantau-apt purge-pkg %s] %s", origin.Package, truncateStr(res.Output, 4000)))
			if !res.OK {
				return Result{OK: false, Output: strings.Join(logParts, "\n")}
			}
		} else {
			mgr := "dnf"
			if _, err := exec.LookPath("dnf"); err != nil {
				mgr = "yum"
			}
			out, rc, err := runTimedCmd(120*time.Second, nil, mgr, "remove", "-y", origin.Package)
			logParts = append(logParts, fmt.Sprintf("[%s remove %s] %s", mgr, origin.Package, truncateStr(out, 4000)))
			if err != nil || rc != 0 {
				return Result{OK: false, Output: strings.Join(logParts, "\n")}
			}
		}
	case "custom_unit":
		if !isRoot {
			return Result{
				OK:     false,
				Output: fmt.Sprintf("Removing custom unit file '%s' requires root privileges. Delete it manually via Terminal with sudo.", origin.UnitPath),
			}
		}
		if !strings.HasPrefix(filepath.Clean(origin.UnitPath), "/etc/systemd/system/") {
			return Result{OK: false, Output: "Refused to delete unit file outside /etc/systemd/system/."}
		}
		if err := os.Remove(origin.UnitPath); err != nil && !os.IsNotExist(err) {
			return Result{OK: false, Output: fmt.Sprintf("Failed to remove unit file %s: %v", origin.UnitPath, err)}
		}
		logParts = append(logParts, fmt.Sprintf("[rm] Deleted %s", origin.UnitPath))
	}

	if isRoot {
		reloadOut, _, _ := runTimedCmd(20*time.Second, nil, "systemctl", "daemon-reload")
		if reloadOut != "" {
			logParts = append(logParts, "[daemon-reload] "+reloadOut)
		}
	}
	return Result{OK: true, Output: fmt.Sprintf("Service '%s' purged (%s).\n%s", unit, origin.Kind, strings.Join(logParts, "\n"))}
}
