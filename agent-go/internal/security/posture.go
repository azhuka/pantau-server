package security

import (
	"encoding/hex"
	"fmt"
	"io/fs"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

// PostureCheck represents a single deterministic host security check (SCA-style).
type PostureCheck struct {
	ID          string `json:"id"`
	Category    string `json:"category"`
	Title       string `json:"title"`
	Status      string `json:"status"`   // "passed" | "failed"
	Severity    string `json:"severity"` // "high" | "average" | "warning" | "info"
	Target      string `json:"target"`
	Evidence    string `json:"evidence"`
	Remediation string `json:"remediation"`
}

// HostPostureReport is the aggregated host posture assessment sent in /api/report.
type HostPostureReport struct {
	Score       int            `json:"score"`
	PassedCount int            `json:"passed_count"`
	FailedCount int            `json:"failed_count"`
	TotalCount  int            `json:"total_count"`
	ScannedAt   string         `json:"scanned_at"`
	Checks      []PostureCheck `json:"checks"`
}

var (
	postureMu       sync.Mutex
	postureCacheAt  time.Time
	postureCacheVal *HostPostureReport

	reDropperLine = regexp.MustCompile(`(?i)(curl\s+[^|\n]+\|\s*(?:ba)?sh|wget\s+[^|\n]+\|\s*(?:ba)?sh|wget\s+[^\n]*-[a-zA-Z]*[oO]\s*[^\s]*\.php|base64\s+-d\s*\|\s*(?:ba)?sh|#defunct-kernel)`)
)

// CollectHostPosture runs deterministic Linux host intrusion & hardening checks (60s cache unless force=true).
func CollectHostPosture(force bool) HostPostureReport {
	now := time.Now()
	postureMu.Lock()
	if !force && postureCacheVal != nil && now.Sub(postureCacheAt) < 60*time.Second {
		cp := *postureCacheVal
		cp.Checks = append([]PostureCheck{}, postureCacheVal.Checks...)
		postureMu.Unlock()
		return cp
	}
	postureMu.Unlock()

	checks := []PostureCheck{
		// Accounts & SUID
		checkUID0Accounts(),
		checkSUIDWritablePaths(),
		checkDockerGroupEscape(),
		// SSH & Sudo
		checkSSHRootLogin(),
		checkSSHPasswordAuth(),
		checkSSHDirOwnership(),
		checkSudoNopasswd(),
		checkCriticalFilePermissions(),
		// Process & C2
		checkMasqueradingProcesses(),
		checkDeletedOrTmpOutbound(),
		// Cron & Shell
		checkSuspiciousCronAndProfiles(),
		checkRootAuthorizedKeys(),
		// Kernel & Mounts
		checkTmpNoexecMount(),
		checkKernelPtrDmesgRestrict(),
		checkKernelASLRAndSuidDump(),
		// Defense Health
		checkFirewallActive(),
		checkAuditdActive(),
		checkMailboxAndLogDisk(),
		checkPendingReboot(),
	}
	if emptyChk := checkEmptyPasswordAccounts(); emptyChk.Status != "skipped" {
		checks = append([]PostureCheck{checks[0], emptyChk}, checks[1:]...)
	}

	passed, failed := 0, 0
	for _, c := range checks {
		if c.Status == "passed" {
			passed++
		} else if c.Status == "failed" {
			failed++
		}
	}
	total := passed + failed
	score := 100
	if total > 0 {
		score = (passed * 100) / total
	}

	res := HostPostureReport{
		Score:       score,
		PassedCount: passed,
		FailedCount: failed,
		TotalCount:  total,
		ScannedAt:   now.UTC().Format(time.RFC3339),
		Checks:      checks,
	}

	postureMu.Lock()
	postureCacheVal = &res
	postureCacheAt = now
	postureMu.Unlock()
	return res
}

func parsePasswdUsers(raw string) map[string]int {
	users := make(map[string]int)
	for _, line := range strings.Split(raw, "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		parts := strings.Split(line, ":")
		if len(parts) < 3 {
			continue
		}
		if uid, err := strconv.Atoi(parts[2]); err == nil {
			users[parts[0]] = uid
		}
	}
	return users
}

func checkUID0Accounts() PostureCheck {
	c := PostureCheck{
		ID:          "uid0_accounts",
		Category:    "Accounts & SUID",
		Title:       "No unauthorized UID 0 accounts",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/passwd",
		Evidence:    "Only 'root' has UID 0.",
		Remediation: "Lock and remove any non-root UID 0 account (usermod -L -s /sbin/nologin <user> && userdel <user>).",
	}
	raw, err := os.ReadFile("/etc/passwd")
	if err != nil {
		c.Evidence = "Unable to read /etc/passwd."
		return c
	}
	var rogue []string
	for name, uid := range parsePasswdUsers(string(raw)) {
		if uid == 0 && name != "root" {
			rogue = append(rogue, name)
		}
	}
	sort.Strings(rogue)
	if len(rogue) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = fmt.Sprintf("Non-root account(s) with UID 0 detected: %s", strings.Join(rogue, ", "))
	}
	return c
}

func checkEmptyPasswordAccounts() PostureCheck {
	c := PostureCheck{
		ID:          "empty_password_accounts",
		Category:    "Accounts & SUID",
		Title:       "No accounts with empty passwords",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/shadow",
		Evidence:    "No account has an empty password field.",
		Remediation: "Lock accounts without passwords using 'passwd -l <user>'.",
	}
	raw, err := os.ReadFile("/etc/shadow")
	if err != nil {
		c.Status = "skipped"
		c.Severity = "info"
		c.Evidence = "Skipped: agent user lacks read permission on /etc/shadow."
		return c
	}
	var empty []string
	for _, ln := range strings.Split(string(raw), "\n") {
		ln = strings.TrimSpace(ln)
		if ln == "" || strings.HasPrefix(ln, "#") {
			continue
		}
		parts := strings.Split(ln, ":")
		if len(parts) >= 2 && parts[1] == "" {
			empty = append(empty, parts[0])
		}
	}
	if len(empty) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = fmt.Sprintf("Empty password field for user(s): %s", strings.Join(empty, ", "))
	}
	return c
}

func checkDockerGroupEscape() PostureCheck {
	c := PostureCheck{
		ID:          "privileged_docker_group",
		Category:    "Accounts & SUID",
		Title:       "No non-root users in docker group",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/group",
		Evidence:    "Docker group has no non-root members.",
		Remediation: "Remove non-admin users from the 'docker' group (docker group grants root-equivalent host access).",
	}
	raw, err := os.ReadFile("/etc/group")
	if err != nil {
		return c
	}
	for _, ln := range strings.Split(string(raw), "\n") {
		parts := strings.Split(strings.TrimSpace(ln), ":")
		if len(parts) >= 4 && parts[0] == "docker" && strings.TrimSpace(parts[3]) != "" {
			c.Status = "failed"
			c.Severity = "warning"
			c.Evidence = fmt.Sprintf("Users in docker group (root-equivalent): %s", parts[3])
			break
		}
	}
	return c
}

func checkSSHRootLogin() PostureCheck {
	policy := collectSSHDPolicy()
	c := PostureCheck{
		ID:          "ssh_root_login",
		Category:    "SSH & Sudo",
		Title:       "SSH root password login disabled",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/ssh/sshd_config",
		Evidence:    fmt.Sprintf("Effective PermitRootLogin is '%s'.", policy),
		Remediation: "Set 'PermitRootLogin no' in /etc/ssh/sshd_config and remove rogue drop-ins in /etc/ssh/sshd_config.d/.",
	}
	if policy == "yes" {
		c.Status = "failed"
		c.Severity = "average"
		c.Evidence = "PermitRootLogin is set to 'yes' (password root SSH allowed)."
	}
	return c
}

func collectSSHDDirective(directive string, defaultVal string) (string, string) {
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
			if len(fields) >= 2 && strings.EqualFold(fields[0], directive) {
				return strings.ToLower(fields[1]), p
			}
		}
	}
	return defaultVal, "/etc/ssh/sshd_config"
}

func checkSSHPasswordAuth() PostureCheck {
	val, src := collectSSHDDirective("PasswordAuthentication", "yes")
	c := PostureCheck{
		ID:          "ssh_password_auth",
		Category:    "SSH & Sudo",
		Title:       "SSH password authentication disabled",
		Status:      "passed",
		Severity:    "info",
		Target:      src,
		Evidence:    fmt.Sprintf("Effective PasswordAuthentication is '%s' (%s).", val, src),
		Remediation: "Set 'PasswordAuthentication no' in sshd_config and enforce SSH public key authentication.",
	}
	if val == "yes" {
		c.Status = "failed"
		c.Severity = "average"
		c.Evidence = fmt.Sprintf("PasswordAuthentication is 'yes' in %s.", src)
	}
	return c
}

func checkSSHDirOwnership() PostureCheck {
	c := PostureCheck{
		ID:          "ssh_dir_ownership",
		Category:    "SSH & Sudo",
		Title:       "SSH config & drop-in directory ownership intact",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/ssh/sshd_config.d",
		Evidence:    "SSH configuration files and directories are owned by root:root without group/world write.",
		Remediation: "Restore ownership (chown -R root:root /etc/ssh/sshd_config* && chmod 755 /etc/ssh/sshd_config.d) and audit drop-in files.",
	}
	paths := []string{"/etc/ssh/sshd_config", "/etc/ssh/sshd_config.d"}
	if entries, err := os.ReadDir("/etc/ssh/sshd_config.d"); err == nil {
		for _, e := range entries {
			if strings.HasSuffix(e.Name(), ".conf") {
				paths = append(paths, filepath.Join("/etc/ssh/sshd_config.d", e.Name()))
			}
		}
	}
	var issues []string
	for _, p := range paths {
		info, err := os.Stat(p)
		if err != nil {
			continue
		}
		st, ok := info.Sys().(*syscall.Stat_t)
		if ok && (st.Uid != 0 || st.Gid != 0) {
			issues = append(issues, fmt.Sprintf("%s owned by uid=%d gid=%d", p, st.Uid, st.Gid))
		}
		if info.Mode().Perm()&0022 != 0 {
			issues = append(issues, fmt.Sprintf("%s has group/world write (%o)", p, info.Mode().Perm()))
		}
	}
	if len(issues) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(issues, " | ")
	}
	return c
}

func isUnrestrictedSudoLine(ln string) bool {
	idx := strings.Index(ln, "NOPASSWD:")
	if idx < 0 {
		return false
	}
	rhs := strings.TrimSpace(ln[idx+len("NOPASSWD:"):])
	for _, cmd := range strings.Split(rhs, ",") {
		if strings.TrimSpace(cmd) == "ALL" {
			return true
		}
	}
	return false
}

func checkSudoNopasswd() PostureCheck {
	c := PostureCheck{
		ID:          "sudo_nopasswd",
		Category:    "SSH & Sudo",
		Title:       "No unrestricted NOPASSWD: ALL sudo rules",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/sudoers",
		Evidence:    "No unrestricted NOPASSWD: ALL rule found.",
		Remediation: "Remove NOPASSWD: ALL or restrict sudo to specific commands.",
	}
	files := []string{"/etc/sudoers"}
	if entries, err := os.ReadDir("/etc/sudoers.d"); err == nil {
		for _, e := range entries {
			if !e.IsDir() && !strings.HasPrefix(e.Name(), ".") {
				files = append(files, filepath.Join("/etc/sudoers.d", e.Name()))
			}
		}
	}
	var hits []string
	for _, f := range files {
		raw, err := os.ReadFile(f)
		if err != nil {
			continue
		}
		for _, ln := range strings.Split(string(raw), "\n") {
			ln = strings.TrimSpace(ln)
			if ln == "" || strings.HasPrefix(ln, "#") || strings.HasPrefix(ln, "Defaults") {
				continue
			}
			if isUnrestrictedSudoLine(ln) {
				hits = append(hits, fmt.Sprintf("%s: %s", f, ln))
			}
		}
	}
	if len(hits) > 0 {
		c.Status = "failed"
		c.Severity = "warning"
		if len(hits) > 3 {
			hits = hits[:3]
		}
		c.Evidence = strings.Join(hits, " | ")
	}
	return c
}

func checkCriticalFilePermissions() PostureCheck {
	c := PostureCheck{
		ID:          "critical_file_perms",
		Category:    "SSH & Sudo",
		Title:       "Critical identity file permissions hardened",
		Status:      "passed",
		Severity:    "info",
		Target:      "/etc/passwd, /etc/shadow, /etc/sudoers",
		Evidence:    "Permissions and ownership on /etc/passwd, /etc/shadow, and /etc/sudoers are secure.",
		Remediation: "Run: chmod 644 /etc/passwd && chmod 640 /etc/shadow && chmod 440 /etc/sudoers && chown root:root /etc/passwd /etc/sudoers",
	}
	type permRule struct {
		path      string
		maxPerm   os.FileMode
		checkRoot bool
	}
	rules := []permRule{
		{path: "/etc/passwd", maxPerm: 0644, checkRoot: true},
		{path: "/etc/shadow", maxPerm: 0640, checkRoot: false}, // group may be shadow on Debian
		{path: "/etc/sudoers", maxPerm: 0440, checkRoot: true},
	}
	var issues []string
	for _, r := range rules {
		info, err := os.Stat(r.path)
		if err != nil {
			continue
		}
		perm := info.Mode().Perm()
		if perm&^r.maxPerm != 0 {
			issues = append(issues, fmt.Sprintf("%s mode %o exceeds %o", r.path, perm, r.maxPerm))
		}
		if st, ok := info.Sys().(*syscall.Stat_t); ok && st.Uid != 0 {
			issues = append(issues, fmt.Sprintf("%s uid=%d (expected 0)", r.path, st.Uid))
		} else if r.checkRoot && ok && st.Gid != 0 {
			issues = append(issues, fmt.Sprintf("%s gid=%d (expected 0)", r.path, st.Gid))
		}
	}
	if len(issues) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(issues, " | ")
	}
	return c
}

func checkSUIDWritablePaths() PostureCheck {
	c := PostureCheck{
		ID:          "suid_writable_paths",
		Category:    "Accounts & SUID",
		Title:       "No SUID/SGID binaries in writable paths",
		Status:      "passed",
		Severity:    "info",
		Target:      "/tmp, /var/tmp, /dev/shm, /home",
		Evidence:    "No SUID/SGID binaries found in monitored writable directories.",
		Remediation: "Inspect and remove SUID bit (chmod 000 <file>) after capturing forensic copy.",
	}

	type scanRoot struct {
		path     string
		maxDepth int
		highRisk bool
	}
	roots := []scanRoot{
		{path: "/tmp", maxDepth: 3, highRisk: true},
		{path: "/var/tmp", maxDepth: 3, highRisk: true},
		{path: "/dev/shm", maxDepth: 3, highRisk: true},
		{path: "/home", maxDepth: 2, highRisk: false},
	}

	var highHits, medHits []string
	deadline := time.Now().Add(2 * time.Second)
	visited := 0

	for _, r := range roots {
		baseDepth := strings.Count(filepath.Clean(r.path), string(os.PathSeparator))
		_ = filepath.WalkDir(r.path, func(p string, d fs.DirEntry, err error) error {
			if err != nil {
				return nil
			}
			visited++
			if visited > 4000 || time.Now().After(deadline) {
				return fs.SkipAll
			}
			if d.IsDir() {
				depth := strings.Count(filepath.Clean(p), string(os.PathSeparator)) - baseDepth
				if depth >= r.maxDepth {
					return fs.SkipDir
				}
				return nil
			}
			if d.Type()&os.ModeSymlink != 0 {
				return nil
			}
			info, err := d.Info()
			if err != nil || !info.Mode().IsRegular() {
				return nil
			}
			if info.Mode()&(os.ModeSetuid|os.ModeSetgid) != 0 {
				entry := fmt.Sprintf("%s (%s)", p, info.Mode().String())
				if r.highRisk {
					highHits = append(highHits, entry)
				} else {
					medHits = append(medHits, entry)
				}
			}
			return nil
		})
	}

	if len(highHits) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(highHits, ", ")
	} else if len(medHits) > 0 {
		c.Status = "failed"
		c.Severity = "average"
		c.Evidence = strings.Join(medHits, ", ")
	}
	return c
}

func checkMasqueradingProcesses() PostureCheck {
	c := PostureCheck{
		ID:          "masquerading_processes",
		Category:    "Process & C2",
		Title:       "No processes masquerading as kernel threads",
		Status:      "passed",
		Severity:    "info",
		Target:      "/proc/*/comm",
		Evidence:    "No user-space binary masquerading with [kernel] comm name.",
		Remediation: "Capture /proc/<pid>/exe copy for forensics, then terminate PID and remove persistence.",
	}
	entries, err := os.ReadDir("/proc")
	if err != nil {
		return c
	}
	var hits []string
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		if _, err := strconv.Atoi(e.Name()); err != nil {
			continue
		}
		commBytes, err := os.ReadFile(filepath.Join("/proc", e.Name(), "comm"))
		if err != nil {
			continue
		}
		comm := strings.TrimSpace(string(commBytes))
		if !strings.HasPrefix(comm, "[") || !strings.HasSuffix(comm, "]") {
			continue
		}
		if exe, err := os.Readlink(filepath.Join("/proc", e.Name(), "exe")); err == nil && exe != "" {
			hits = append(hits, fmt.Sprintf("PID %s comm=%s exe=%s", e.Name(), comm, exe))
		}
	}
	if len(hits) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(hits, " | ")
	}
	return c
}

func parseProcNetEstablishedInodes(path string, isV6 bool) map[string]string {
	res := make(map[string]string)
	raw, err := os.ReadFile(path)
	if err != nil {
		return res
	}
	for i, ln := range strings.Split(string(raw), "\n") {
		if i == 0 {
			continue
		}
		fields := strings.Fields(ln)
		if len(fields) < 10 || fields[3] != "01" {
			continue
		}
		remParts := strings.Split(fields[2], ":")
		if len(remParts) != 2 {
			continue
		}
		ipStr := decodeProcHexIP(remParts[0], isV6)
		if ipStr == "" || isLoopbackOrAny(ipStr) {
			continue
		}
		portNum, _ := strconv.ParseInt(remParts[1], 16, 32)
		res[fields[9]] = fmt.Sprintf("%s:%d", ipStr, portNum)
	}
	return res
}

func decodeProcHexIP(hexIP string, isV6 bool) string {
	b, err := hex.DecodeString(hexIP)
	if err != nil {
		return ""
	}
	if !isV6 && len(b) == 4 {
		ip := net.IPv4(b[3], b[2], b[1], b[0])
		return ip.String()
	}
	if isV6 && len(b) == 16 {
		var out [16]byte
		for w := 0; w < 4; w++ {
			off := w * 4
			out[off] = b[off+3]
			out[off+1] = b[off+2]
			out[off+2] = b[off+1]
			out[off+3] = b[off]
		}
		ip := net.IP(out[:])
		return ip.String()
	}
	return ""
}

func isLoopbackOrAny(ipStr string) bool {
	ip := net.ParseIP(ipStr)
	if ip == nil {
		return true
	}
	return ip.IsLoopback() || ip.IsUnspecified()
}

func isSuspiciousExePath(exe string) bool {
	if strings.HasSuffix(exe, " (deleted)") {
		return true
	}
	for _, prefix := range []string{"/tmp/", "/var/tmp/", "/dev/shm/"} {
		if strings.HasPrefix(exe, prefix) {
			return true
		}
	}
	return strings.Contains(exe, "/.config/")
}

func checkDeletedOrTmpOutbound() PostureCheck {
	c := PostureCheck{
		ID:          "deleted_or_tmp_outbound",
		Category:    "Process & C2",
		Title:       "No deleted or /tmp binaries with outbound connections",
		Status:      "passed",
		Severity:    "info",
		Target:      "/proc/net/tcp*",
		Evidence:    "No suspicious deleted/temp binary holds an outbound ESTABLISHED socket.",
		Remediation: "Isolate host egress to remote IP, capture /proc/<pid>/exe, and terminate process.",
	}

	inodes := parseProcNetEstablishedInodes("/proc/net/tcp", false)
	for k, v := range parseProcNetEstablishedInodes("/proc/net/tcp6", true) {
		inodes[k] = v
	}
	if len(inodes) == 0 {
		return c
	}

	entries, err := os.ReadDir("/proc")
	if err != nil {
		return c
	}
	var hits []string
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		if _, err := strconv.Atoi(e.Name()); err != nil {
			continue
		}
		exe, err := os.Readlink(filepath.Join("/proc", e.Name(), "exe"))
		if err != nil || !isSuspiciousExePath(exe) {
			continue
		}
		fdDir := filepath.Join("/proc", e.Name(), "fd")
		fds, err := os.ReadDir(fdDir)
		if err != nil {
			continue
		}
		for _, fd := range fds {
			link, err := os.Readlink(filepath.Join(fdDir, fd.Name()))
			if err != nil || !strings.HasPrefix(link, "socket:[") {
				continue
			}
			inode := strings.TrimSuffix(strings.TrimPrefix(link, "socket:["), "]")
			if remote, ok := inodes[inode]; ok {
				hits = append(hits, fmt.Sprintf("PID %s exe=%s -> %s", e.Name(), exe, remote))
				break
			}
		}
	}
	if len(hits) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(hits, " | ")
	}
	return c
}

func checkSuspiciousCronAndProfiles() PostureCheck {
	c := PostureCheck{
		ID:          "suspicious_cron_profile",
		Category:    "Cron & Shell",
		Title:       "No dropper patterns in crontabs or shell profiles",
		Status:      "passed",
		Severity:    "info",
		Target:      "/var/spool/cron, /etc/cron.d, ~/.profile",
		Evidence:    "No remote dropper or orphan crontab anomalies detected.",
		Remediation: "Inspect and clean malicious cron entries or .profile lines; remove orphan crontabs.",
	}

	passwdUsers := map[string]int{}
	if raw, err := os.ReadFile("/etc/passwd"); err == nil {
		passwdUsers = parsePasswdUsers(string(raw))
	}

	var highHits, warnHits []string
	checkFile := func(path string) {
		raw, err := os.ReadFile(path)
		if err != nil {
			return
		}
		for _, ln := range strings.Split(string(raw), "\n") {
			t := strings.TrimSpace(ln)
			if t == "" {
				continue
			}
			if strings.HasPrefix(t, "#") && !strings.Contains(t, "#defunct-kernel") {
				continue
			}
			if reDropperLine.MatchString(t) {
				if len(t) > 120 {
					t = t[:120] + "..."
				}
				highHits = append(highHits, fmt.Sprintf("%s: %s", path, t))
			}
		}
	}

	for _, spoolDir := range []string{"/var/spool/cron", "/var/spool/cron/crontabs"} {
		if entries, err := os.ReadDir(spoolDir); err == nil {
			for _, e := range entries {
				if e.IsDir() || strings.HasPrefix(e.Name(), ".") {
					continue
				}
				p := filepath.Join(spoolDir, e.Name())
				checkFile(p)
				if len(passwdUsers) > 0 {
					if _, ok := passwdUsers[e.Name()]; !ok {
						warnHits = append(warnHits, fmt.Sprintf("Orphan crontab for deleted user: %s", p))
					}
				}
			}
		}
	}
	if entries, err := os.ReadDir("/etc/cron.d"); err == nil {
		for _, e := range entries {
			if !e.IsDir() && !strings.HasPrefix(e.Name(), ".") {
				checkFile(filepath.Join("/etc/cron.d", e.Name()))
			}
		}
	}
	for _, p := range []string{"/root/.profile", "/root/.bashrc"} {
		checkFile(p)
	}
	if homes, err := os.ReadDir("/home"); err == nil {
		for _, h := range homes {
			if !h.IsDir() {
				continue
			}
			checkFile(filepath.Join("/home", h.Name(), ".profile"))
			checkFile(filepath.Join("/home", h.Name(), ".bashrc"))
		}
	}

	if len(highHits) > 0 {
		c.Status = "failed"
		c.Severity = "high"
		c.Evidence = strings.Join(append(highHits, warnHits...), " | ")
	} else if len(warnHits) > 0 {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = strings.Join(warnHits, " | ")
	}
	return c
}

func checkRootAuthorizedKeys() PostureCheck {
	p := "/root/.ssh/authorized_keys"
	c := PostureCheck{
		ID:          "root_authorized_keys",
		Category:    "Cron & Shell",
		Title:       "Root authorized_keys permissions & key count audited",
		Status:      "passed",
		Severity:    "info",
		Target:      p,
		Evidence:    "No /root/.ssh/authorized_keys file present.",
		Remediation: "Audit /root/.ssh/authorized_keys for unknown SSH keys and enforce chmod 600.",
	}
	info, err := os.Stat(p)
	if err != nil {
		return c
	}
	raw, _ := os.ReadFile(p)
	keyCount := 0
	for _, ln := range strings.Split(string(raw), "\n") {
		ln = strings.TrimSpace(ln)
		if ln != "" && !strings.HasPrefix(ln, "#") {
			keyCount++
		}
	}
	c.Evidence = fmt.Sprintf("%d SSH key(s) in %s (mode %o).", keyCount, p, info.Mode().Perm())
	if info.Mode().Perm()&0077 != 0 {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = fmt.Sprintf("%s has loose permissions %o (expected 600); %d key(s) present.", p, info.Mode().Perm(), keyCount)
	}
	return c
}

func checkTmpNoexecMount() PostureCheck {
	c := PostureCheck{
		ID:          "tmp_noexec_mount",
		Category:    "Kernel & Mounts",
		Title:       "/tmp mounted with noexec and nosuid",
		Status:      "passed",
		Severity:    "info",
		Target:      "/proc/mounts",
		Evidence:    "/tmp is mounted with noexec,nosuid.",
		Remediation: "Mount /tmp and /dev/shm with 'noexec,nosuid,nodev' in /etc/fstab to block SUID/LPE binary execution from /tmp.",
	}
	raw, err := os.ReadFile("/proc/mounts")
	if err != nil {
		return c
	}
	foundTmp := false
	for _, ln := range strings.Split(string(raw), "\n") {
		fields := strings.Fields(ln)
		if len(fields) >= 4 && fields[1] == "/tmp" {
			foundTmp = true
			opts := "," + fields[3] + ","
			if !strings.Contains(opts, ",noexec,") || !strings.Contains(opts, ",nosuid,") {
				c.Status = "failed"
				c.Severity = "average"
				c.Evidence = fmt.Sprintf("/tmp mount options (%s) lack noexec/nosuid.", fields[3])
			}
			break
		}
	}
	if !foundTmp {
		c.Status = "failed"
		c.Severity = "average"
		c.Evidence = "/tmp is not a separate noexec/nosuid mount (shares root filesystem)."
	}
	return c
}

func readSysctlInt(path string) (int, bool) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return 0, false
	}
	v, err := strconv.Atoi(strings.TrimSpace(string(raw)))
	return v, err == nil
}

func checkKernelPtrDmesgRestrict() PostureCheck {
	c := PostureCheck{
		ID:          "kernel_ptr_dmesg",
		Category:    "Kernel & Mounts",
		Title:       "Kernel pointer & dmesg access restricted",
		Status:      "passed",
		Severity:    "info",
		Target:      "/proc/sys/kernel/{kptr_restrict,dmesg_restrict}",
		Evidence:    "kptr_restrict >= 1 and dmesg_restrict = 1.",
		Remediation: "Set 'kernel.kptr_restrict = 1' and 'kernel.dmesg_restrict = 1' in /etc/sysctl.d/99-hardening.conf.",
	}
	kptr, ok1 := readSysctlInt("/proc/sys/kernel/kptr_restrict")
	dmesg, ok2 := readSysctlInt("/proc/sys/kernel/dmesg_restrict")
	var issues []string
	if ok1 && kptr < 1 {
		issues = append(issues, fmt.Sprintf("kptr_restrict=%d (want >=1)", kptr))
	}
	if ok2 && dmesg != 1 {
		issues = append(issues, fmt.Sprintf("dmesg_restrict=%d (want 1)", dmesg))
	}
	if len(issues) > 0 {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = strings.Join(issues, " | ")
	}
	return c
}

func checkKernelASLRAndSuidDump() PostureCheck {
	c := PostureCheck{
		ID:          "kernel_aslr_suid_dump",
		Category:    "Kernel & Mounts",
		Title:       "Kernel ASLR enabled & SUID core dumps disabled",
		Status:      "passed",
		Severity:    "info",
		Target:      "/proc/sys/{kernel/randomize_va_space,fs/suid_dumpable}",
		Evidence:    "ASLR is full (2) and fs.suid_dumpable is 0.",
		Remediation: "Set 'kernel.randomize_va_space = 2' and 'fs.suid_dumpable = 0' via sysctl.",
	}
	aslr, ok1 := readSysctlInt("/proc/sys/kernel/randomize_va_space")
	suidDump, ok2 := readSysctlInt("/proc/sys/fs/suid_dumpable")
	var issues []string
	if ok1 && aslr != 2 {
		issues = append(issues, fmt.Sprintf("randomize_va_space=%d (want 2)", aslr))
	}
	if ok2 && suidDump != 0 {
		issues = append(issues, fmt.Sprintf("fs.suid_dumpable=%d (want 0)", suidDump))
	}
	if len(issues) > 0 {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = strings.Join(issues, " | ")
	}
	return c
}

func checkMailboxAndLogDisk() PostureCheck {
	c := PostureCheck{
		ID:          "defense_health_alerts",
		Category:    "Defense Health",
		Title:       "Local alert mailbox & /var/log storage healthy",
		Status:      "passed",
		Severity:    "info",
		Target:      "/var/mail/root, /var/log",
		Evidence:    "Root mailbox size and /var/log disk usage are healthy.",
		Remediation: "Truncate oversized /var/mail/root and verify logrotate / alert forwarding.",
	}
	var issues []string
	sev := "info"
	for _, mbox := range []string{"/var/mail/root", "/var/spool/mail/root"} {
		if info, err := os.Stat(mbox); err == nil && info.Size() > 20*1024*1024 {
			issues = append(issues, fmt.Sprintf("%s is %d MB (may block local alerts)", mbox, info.Size()/(1024*1024)))
			sev = "warning"
		}
	}
	var st syscall.Statfs_t
	if err := syscall.Statfs("/var/log", &st); err == nil && st.Blocks > 0 {
		usedPct := int(((st.Blocks - st.Bfree) * 100) / st.Blocks)
		if usedPct >= 90 {
			issues = append(issues, fmt.Sprintf("/var/log filesystem at %d%% capacity", usedPct))
			sev = "average"
		}
	}
	if len(issues) > 0 {
		c.Status = "failed"
		c.Severity = sev
		c.Evidence = strings.Join(issues, " | ")
	}
	return c
}

func checkFirewallActive() PostureCheck {
	fw := CollectFirewall()
	c := PostureCheck{
		ID:          "defense_health_firewall",
		Category:    "Defense Health",
		Title:       "Host firewall is active",
		Status:      "passed",
		Severity:    "info",
		Target:      fw.Backend,
		Evidence:    fmt.Sprintf("Firewall backend '%s' is active.", fw.Backend),
		Remediation: "Enable host firewall (ufw, firewalld, or csf) and restrict management ports.",
	}
	if strings.ToLower(fw.Status) != "active" {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = fmt.Sprintf("Firewall (%s) status is '%s'.", fw.Backend, fw.Status)
	}
	return c
}

func checkAuditdActive() PostureCheck {
	c := PostureCheck{
		ID:          "defense_health_auditd",
		Category:    "Defense Health",
		Title:       "Linux audit daemon (auditd) is active",
		Status:      "passed",
		Severity:    "info",
		Target:      "auditd.service",
		Evidence:    "auditd service is active.",
		Remediation: "Install and enable auditd (systemctl enable --now auditd) with execve & /etc/passwd watch rules.",
	}
	out, err := exec.Command("systemctl", "is-active", "auditd").Output()
	if err != nil || strings.TrimSpace(string(out)) != "active" {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = "auditd is not active (kernel/execve forensic trail unavailable)."
	}
	return c
}

func checkPendingReboot() PostureCheck {
	c := PostureCheck{
		ID:          "defense_health_reboot",
		Category:    "Defense Health",
		Title:       "No pending kernel/system security reboot",
		Status:      "passed",
		Severity:    "info",
		Target:      "/var/run/reboot-required",
		Evidence:    "No pending reboot flag detected.",
		Remediation: "Schedule maintenance window and reboot host to activate patched kernel.",
	}
	if _, err := os.Stat("/var/run/reboot-required"); err == nil {
		c.Status = "failed"
		c.Severity = "warning"
		c.Evidence = "/var/run/reboot-required is present (pending kernel/library update)."
	}
	return c
}
