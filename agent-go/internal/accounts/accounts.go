package accounts

import (
	"context"
	"fmt"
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
	whoRe = regexp.MustCompile(`^(\S+)\s+(\S+)\s+(.+?)(?:\s+(\.|\?|\d+:\d+|old))?\s*(?:(\d+))?\s*(?:\((.*?)\))?$`)

	mu               sync.Mutex
	activeWebTerms   = map[string]WebTermSession{}
	lastSeenUserLog  = map[string]string{}
	privilegedGroups = map[string]bool{
		"root": true, "sudo": true, "wheel": true, "admin": true,
		"docker": true, "adm": true, "shadow": true, "disk": true, "lxd": true, "kvm": true,
	}
	sudoPrivGroups = map[string]bool{"sudo": true, "wheel": true, "root": true, "admin": true}
	protectedUsers = map[string]bool{
		"root": true, "pantau": true, "daemon": true, "bin": true, "sys": true, "sync": true,
		"games": true, "man": true, "lp": true, "mail": true, "news": true, "uucp": true,
		"proxy": true, "www-data": true, "backup": true, "list": true, "irc": true,
		"gnats": true, "nobody": true, "_apt": true, "messagebus": true, "sshd": true,
	}
)

// WebTermSession tracks an active Web Terminal session for `who` augmentation.
type WebTermSession struct {
	User string
	TTY  string
	Time string
	PID  int
}

// RegisterWebTerminal records an active web terminal session.
func RegisterWebTerminal(id string, sess WebTermSession) {
	mu.Lock()
	activeWebTerms[id] = sess
	mu.Unlock()
}

// UnregisterWebTerminal removes a web terminal session.
func UnregisterWebTerminal(id string) {
	mu.Lock()
	delete(activeWebTerms, id)
	mu.Unlock()
}

// GroupInfo matches an item in `/api/report` `groups`.
type GroupInfo struct {
	Group        string   `json:"group"`
	GID          int      `json:"gid"`
	IsSystem     bool     `json:"is_system"`
	IsPrivileged bool     `json:"is_privileged"`
	Members      []string `json:"members"`
	MemberCount  int      `json:"member_count"`
}

// SessionInfo matches a session item in `accounts[].sessions`.
type SessionInfo struct {
	User string `json:"user"`
	TTY  string `json:"tty"`
	Time string `json:"time"`
	Idle string `json:"idle"`
	PID  string `json:"pid"`
	From string `json:"from"`
}

// AccountProc matches a process item in `accounts[].procs`.
type AccountProc struct {
	PID  int     `json:"pid"`
	Comm string  `json:"comm"`
	Stat string  `json:"stat"`
	CPU  float64 `json:"cpu"`
	Mem  float64 `json:"mem"`
	Args string  `json:"args"`
}

// AccountInfo matches an item in `/api/report` `accounts`.
type AccountInfo struct {
	User        string        `json:"user"`
	UID         int           `json:"uid"`
	GID         int           `json:"gid"`
	Group       string        `json:"group"`
	Groups      []string      `json:"groups"`
	Home        string        `json:"home"`
	Shell       string        `json:"shell"`
	LastLogin   string        `json:"last_login"`
	Sessions    []SessionInfo `json:"sessions"`
	ProcsCount  int           `json:"procs_count"`
	PrimaryProc string        `json:"primary_proc"`
	Procs       []AccountProc `json:"procs"`
	IsSystem    bool          `json:"is_system"`
	IsSudo      bool          `json:"is_sudo"`
	IsProtected bool          `json:"is_protected"`
	IsLocked    bool          `json:"is_locked"`
}

type passwdEntry struct {
	name, home, shell string
	uid, gid          int
}

type groupEntry struct {
	name    string
	gid     int
	members []string
}

func readPasswd() []passwdEntry {
	raw, err := os.ReadFile("/etc/passwd")
	if err != nil {
		return nil
	}
	var out []passwdEntry
	for _, line := range strings.Split(string(raw), "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		parts := strings.Split(line, ":")
		if len(parts) < 7 {
			continue
		}
		uid, _ := strconv.Atoi(parts[2])
		gid, _ := strconv.Atoi(parts[3])
		out = append(out, passwdEntry{
			name:  parts[0],
			uid:   uid,
			gid:   gid,
			home:  parts[5],
			shell: parts[6],
		})
	}
	return out
}

func readGroup() []groupEntry {
	raw, err := os.ReadFile("/etc/group")
	if err != nil {
		return nil
	}
	var out []groupEntry
	for _, line := range strings.Split(string(raw), "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		parts := strings.Split(line, ":")
		if len(parts) < 4 {
			continue
		}
		gid, _ := strconv.Atoi(parts[2])
		var mems []string
		for _, m := range strings.Split(parts[3], ",") {
			m = strings.TrimSpace(m)
			if m != "" {
				mems = append(mems, m)
			}
		}
		out = append(out, groupEntry{name: parts[0], gid: gid, members: mems})
	}
	return out
}

// CollectGroups gathers Linux groups from /etc/group + primary /etc/passwd groups.
func CollectGroups() []GroupInfo {
	grs := readGroup()
	pws := readPasswd()
	primaryMems := map[int]map[string]bool{}
	for _, pw := range pws {
		if primaryMems[pw.gid] == nil {
			primaryMems[pw.gid] = map[string]bool{}
		}
		primaryMems[pw.gid][pw.name] = true
	}

	out := make([]GroupInfo, 0, len(grs))
	for _, gr := range grs {
		memSet := map[string]bool{}
		for _, m := range gr.members {
			memSet[m] = true
		}
		for m := range primaryMems[gr.gid] {
			memSet[m] = true
		}
		sortedMems := make([]string, 0, len(memSet))
		for m := range memSet {
			sortedMems = append(sortedMems, m)
		}
		sort.Strings(sortedMems)
		total := len(sortedMems)
		if len(sortedMems) > 50 {
			sortedMems = sortedMems[:50]
		}
		out = append(out, GroupInfo{
			Group:        gr.name,
			GID:          gr.gid,
			IsSystem:     gr.gid < 1000 && gr.gid != 0,
			IsPrivileged: privilegedGroups[gr.name],
			Members:      sortedMems,
			MemberCount:  total,
		})
	}

	sort.Slice(out, func(i, j int) bool {
		if out[i].IsPrivileged != out[j].IsPrivileged {
			return out[i].IsPrivileged
		}
		if out[i].IsSystem != out[j].IsSystem {
			return !out[i].IsSystem
		}
		return out[i].GID < out[j].GID
	})
	if len(out) > 250 {
		out = out[:250]
	}
	return out
}

func runOut(timeout time.Duration, name string, args ...string) (string, int) {
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, name, args...)
	out, err := cmd.Output()
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			return string(out), ee.ExitCode()
		}
		return string(out), -1
	}
	return string(out), 0
}

func parseLastlog() map[string]string {
	res := map[string]string{}
	out, rc := runOut(10*time.Second, "lastlog")
	if rc != 0 && out == "" {
		return res
	}
	lines := strings.Split(out, "\n")
	if len(lines) <= 1 {
		return res
	}
	for _, line := range lines[1:] {
		fields := strings.Fields(line)
		if len(fields) == 0 {
			continue
		}
		user := fields[0]
		rest := strings.TrimSpace(strings.TrimPrefix(strings.TrimSpace(line), user))
		res[user] = rest
	}
	return res
}

func parseWho() []SessionInfo {
	var sessions []SessionInfo
	out, rc := runOut(5*time.Second, "who", "-u")
	if rc != 0 {
		out, _ = runOut(5*time.Second, "who")
	}
	for _, line := range strings.Split(out, "\n") {
		line = strings.TrimSpace(line)
		if line == "" {
			continue
		}
		if m := whoRe.FindStringSubmatch(line); len(m) == 7 {
			t := strings.Join(strings.Fields(m[3]), " ")
			sessions = append(sessions, SessionInfo{
				User: m[1],
				TTY:  m[2],
				Time: t,
				Idle: m[4],
				PID:  m[5],
				From: strings.TrimSpace(m[6]),
			})
		}
	}

	seenTTYs := map[string]bool{}
	for _, s := range sessions {
		if s.TTY != "" {
			seenTTYs[s.TTY] = true
		}
	}

	mu.Lock()
	for _, wt := range activeWebTerms {
		ttyName := strings.TrimPrefix(wt.TTY, "/dev/")
		if ttyName != "" && !seenTTYs[ttyName] {
			seenTTYs[ttyName] = true
			u := wt.User
			if u == "" {
				u = "operator"
			}
			sessions = append(sessions, SessionInfo{
				User: u,
				TTY:  ttyName,
				Time: wt.Time,
				Idle: ".",
				PID:  strconv.Itoa(wt.PID),
				From: "Web Terminal",
			})
		}
	}
	mu.Unlock()

	return sessions
}

func getLockedUsers() map[string]bool {
	locked := map[string]bool{}
	var out string
	var rc int
	if os.Geteuid() == 0 {
		out, rc = runOut(3*time.Second, config.PantauUserCmd, "list-locked")
	} else {
		out, rc = runOut(3*time.Second, "/usr/bin/sudo", "-n", config.PantauUserCmd, "list-locked")
	}
	if rc == 0 {
		for _, u := range strings.Fields(out) {
			locked[u] = true
		}
	}
	return locked
}

// CollectAccounts gathers Linux user accounts, sessions, and active processes.
func CollectAccounts() []AccountInfo {
	lastlog := parseLastlog()
	who := parseWho()
	lockedSet := getLockedUsers()

	sessionsByUser := map[string][]SessionInfo{}
	for _, s := range who {
		if s.User == "pantau" {
			continue
		}
		sessionsByUser[s.User] = append(sessionsByUser[s.User], s)
	}

	gidToName := map[int]string{}
	userSuppGroups := map[string][]string{}
	for _, gr := range readGroup() {
		gidToName[gr.gid] = gr.name
		for _, m := range gr.members {
			userSuppGroups[m] = append(userSuppGroups[m], gr.name)
		}
	}

	procsByUser := map[string][]AccountProc{}
	if psOut, _ := runOut(4*time.Second, "ps", "-eo", "user:32,pid,stat,%cpu,%mem,comm,args", "--no-headers"); psOut != "" {
		for _, pline := range strings.Split(psOut, "\n") {
			fields := strings.Fields(pline)
			if len(fields) < 6 {
				continue
			}
			u := fields[0]
			if u == "pantau" {
				continue
			}
			pid, err := strconv.Atoi(fields[1])
			if err != nil {
				continue
			}
			cpuV, _ := strconv.ParseFloat(fields[3], 64)
			memV, _ := strconv.ParseFloat(fields[4], 64)
			comm := fields[5]
			args := comm
			if len(fields) > 6 {
				args = strings.Join(fields[6:], " ")
			}
			if len(args) > 120 {
				args = args[:120]
			}
			procsByUser[u] = append(procsByUser[u], AccountProc{
				PID: pid, Comm: comm, Stat: fields[2], CPU: cpuV, Mem: memV, Args: args,
			})
		}
	}

	pws := readPasswd()
	accounts := make([]AccountInfo, 0, len(pws))
	for _, pw := range pws {
		sess := sessionsByUser[pw.name]
		if sess == nil {
			sess = []SessionInfo{}
		}
		pGrp := gidToName[pw.gid]
		if pGrp == "" {
			pGrp = strconv.Itoa(pw.gid)
		}
		supp := append([]string{}, userSuppGroups[pw.name]...)
		sort.Strings(supp)

		isSys := (pw.uid < 1000 && pw.uid != 0) || pw.uid == 65534 || pw.name == "nobody"
		isSudo := pw.uid == 0 || sudoPrivGroups[pGrp]
		if !isSudo {
			for _, g := range supp {
				if sudoPrivGroups[g] {
					isSudo = true
					break
				}
			}
		}
		isProt := isSys || protectedUsers[pw.name]
		isLocked := lockedSet[pw.name]

		uProcs := procsByUser[pw.name]
		procsCount := len(uProcs)
		primaryProc := ""
		if procsCount > 0 {
			sortedP := append([]AccountProc{}, uProcs...)
			sort.Slice(sortedP, func(i, j int) bool {
				if sortedP[i].CPU != sortedP[j].CPU {
					return sortedP[i].CPU > sortedP[j].CPU
				}
				return sortedP[i].Mem > sortedP[j].Mem
			})
			primaryProc = sortedP[0].Comm
		}

		lastLogin := lastlog[pw.name]
		if lastLogin == "" || strings.Contains(lastLogin, "Never logged in") {
			if len(sess) > 0 && sess[0].Time != "" {
				from := sess[0].From
				if from == "" {
					from = "Web Terminal"
				}
				lastLogin = fmt.Sprintf("%s (%s)", sess[0].Time, from)
				mu.Lock()
				lastSeenUserLog[pw.name] = lastLogin
				mu.Unlock()
			} else {
				mu.Lock()
				cached := lastSeenUserLog[pw.name]
				mu.Unlock()
				if cached != "" {
					lastLogin = cached
				} else if pw.name == "operator" || pw.uid >= 1000 {
					homeDir := pw.home
					if homeDir == "" {
						homeDir = "/home/" + pw.name
					}
					if info, err := os.Stat(filepath.Join(homeDir, ".bash_history")); err == nil && info.Size() > 0 {
						lastLogin = info.ModTime().Format("2006-01-02 15:04:05") + " (Web Terminal)"
					}
				} else if isSys && procsCount > 0 {
					lastLogin = fmt.Sprintf("%d active processes (%s)", procsCount, primaryProc)
				}
			}
		} else {
			mu.Lock()
			lastSeenUserLog[pw.name] = lastLogin
			mu.Unlock()
		}

		if len(supp) > 20 {
			supp = supp[:20]
		}
		if len(sess) > 5 {
			sess = sess[:5]
		}
		procSlice := uProcs
		if procSlice == nil {
			procSlice = []AccountProc{}
		} else if len(procSlice) > 5 {
			procSlice = procSlice[:5]
		}

		accounts = append(accounts, AccountInfo{
			User:        pw.name,
			UID:         pw.uid,
			GID:         pw.gid,
			Group:       pGrp,
			Groups:      supp,
			Home:        pw.home,
			Shell:       pw.shell,
			LastLogin:   lastLogin,
			Sessions:    sess,
			ProcsCount:  procsCount,
			PrimaryProc: primaryProc,
			Procs:       procSlice,
			IsSystem:    isSys,
			IsSudo:      isSudo,
			IsProtected: isProt,
			IsLocked:    isLocked,
		})
	}

	sort.Slice(accounts, func(i, j int) bool {
		ai := len(sessionsByUser[accounts[i].User]) > 0
		aj := len(sessionsByUser[accounts[j].User]) > 0
		if ai != aj {
			return ai
		}
		if accounts[i].IsSystem != accounts[j].IsSystem {
			return !accounts[i].IsSystem
		}
		pi := accounts[i].ProcsCount > 0
		pj := accounts[j].ProcsCount > 0
		if pi != pj {
			return pi
		}
		return accounts[i].UID < accounts[j].UID
	})

	if len(accounts) > 250 {
		accounts = accounts[:250]
	}
	return accounts
}

// SystemdUnitInfo matches a normalized unit entry in `/api/report` `units`.
type SystemdUnitInfo struct {
	Name        string `json:"name"`
	Active      string `json:"active"`
	Sub         string `json:"sub"`
	Status      string `json:"status"`
	Boot        string `json:"boot"`
	Memory      string `json:"memory,omitempty"`
	Description string `json:"description,omitempty"`
	NRestarts   int    `json:"n_restarts,omitempty"`
}

var (
	unitFilesMu      sync.Mutex
	unitFilesCache   map[string]string
	unitFilesCachedAt time.Time
)

func formatUnitMemBytes(b uint64) string {
	if b == 0 {
		return ""
	}
	const (
		kb = 1024
		mb = 1024 * kb
		gb = 1024 * mb
	)
	switch {
	case b >= gb:
		return fmt.Sprintf("%.1f GB", float64(b)/float64(gb))
	case b >= mb:
		return fmt.Sprintf("%.1f MB", float64(b)/float64(mb))
	case b >= kb:
		return fmt.Sprintf("%d KB", b/kb)
	default:
		return fmt.Sprintf("%d B", b)
	}
}

func parseUnitFilesOutput(raw string) map[string]string {
	bootMap := map[string]string{}
	for _, line := range strings.Split(raw, "\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 || !strings.HasSuffix(fields[0], ".service") {
			continue
		}
		name := strings.TrimSuffix(fields[0], ".service")
		if name != "" {
			bootMap[name] = fields[1]
		}
	}
	return bootMap
}

func getUnitFilesBootMap() map[string]string {
	unitFilesMu.Lock()
	if unitFilesCache != nil && time.Since(unitFilesCachedAt) < 5*time.Minute {
		cached := unitFilesCache
		unitFilesMu.Unlock()
		return cached
	}
	unitFilesMu.Unlock()

	out, _ := runOut(8*time.Second, "systemctl", "list-unit-files", "--type=service", "--no-pager", "--no-legend")
	parsed := parseUnitFilesOutput(out)

	unitFilesMu.Lock()
	unitFilesCache = parsed
	unitFilesCachedAt = time.Now()
	unitFilesMu.Unlock()
	return parsed
}

type unitShowProps struct {
	memory    string
	nRestarts int
}

func parseUnitShowOutput(raw string) map[string]unitShowProps {
	props := map[string]unitShowProps{}
	for _, block := range strings.Split(strings.TrimSpace(raw), "\n\n") {
		var id string
		var mem string
		var restarts int
		for _, line := range strings.Split(block, "\n") {
			k, v, ok := strings.Cut(strings.TrimSpace(line), "=")
			if !ok {
				continue
			}
			switch k {
			case "Id":
				id = strings.TrimSuffix(v, ".service")
			case "MemoryCurrent":
				if v != "" && v != "[not set]" {
					if n, err := strconv.ParseUint(v, 10, 64); err == nil && n > 0 && n < (1<<60) {
						mem = formatUnitMemBytes(n)
					}
				}
			case "NRestarts":
				if n, err := strconv.Atoi(v); err == nil && n > 0 {
					restarts = n
				}
			}
		}
		if id != "" {
			props[id] = unitShowProps{memory: mem, nRestarts: restarts}
		}
	}
	return props
}

// parseSystemdUnits combines `systemctl list-units`, `list-unit-files`, and `systemctl show` into rich metadata.
func parseSystemdUnits(listOut string, bootMap map[string]string, showOut string) []SystemdUnitInfo {
	showMap := parseUnitShowOutput(showOut)
	seen := map[string]bool{}
	units := make([]SystemdUnitInfo, 0, 128)

	for _, line := range strings.Split(listOut, "\n") {
		fields := strings.Fields(line)
		if len(fields) > 0 && strings.HasPrefix(fields[0], "●") {
			fields = fields[1:]
		}
		if len(fields) < 4 || !strings.HasSuffix(fields[0], ".service") {
			continue
		}
		loadState := strings.ToLower(fields[1])
		activeState := strings.ToLower(fields[2])
		subState := strings.ToLower(fields[3])
		if loadState == "not-found" && activeState != "failed" {
			continue
		}
		name := strings.TrimSuffix(fields[0], ".service")
		if name == "" || seen[name] {
			continue
		}
		seen[name] = true
		desc := ""
		if len(fields) > 4 {
			desc = strings.Join(fields[4:], " ")
		}
		boot := bootMap[name]
		if boot == "" {
			boot = "unknown"
		}
		sp := showMap[name]
		units = append(units, SystemdUnitInfo{
			Name:        name,
			Active:      activeState,
			Sub:         subState,
			Status:      subState,
			Boot:        boot,
			Memory:      sp.memory,
			Description: desc,
			NRestarts:   sp.nRestarts,
		})
	}

	// Include manually stopped/disabled/enabled units from unit-files absent from list-units --all.
	for name, boot := range bootMap {
		if seen[name] || strings.HasSuffix(name, "@") {
			continue
		}
		if boot != "enabled" && boot != "disabled" && boot != "masked" {
			continue
		}
		seen[name] = true
		units = append(units, SystemdUnitInfo{
			Name:   name,
			Active: "inactive",
			Sub:    "dead",
			Status: "dead",
			Boot:   boot,
		})
	}

	sort.Slice(units, func(i, j int) bool {
		ri := unitSortRank(units[i])
		rj := unitSortRank(units[j])
		if ri != rj {
			return ri < rj
		}
		return units[i].Name < units[j].Name
	})
	if len(units) > 400 {
		units = units[:400]
	}
	return units
}

func unitSortRank(u SystemdUnitInfo) int {
	if u.Active == "failed" || u.Sub == "failed" {
		return 0
	}
	if u.Sub == "running" {
		return 1
	}
	if u.Active == "active" {
		return 2
	}
	return 3
}

// CollectUnits returns normalized systemd service units with runtime status, boot mode, memory, and description.
func CollectUnits() []SystemdUnitInfo {
	out, rc := runOut(10*time.Second, "systemctl", "list-units", "--type=service", "--all", "--no-pager", "--no-legend", "--plain")
	if rc != 0 && out == "" {
		return []SystemdUnitInfo{}
	}
	bootMap := getUnitFilesBootMap()
	showOut, _ := runOut(6*time.Second, "systemctl", "show", "*.service", "--property=Id,MemoryCurrent,NRestarts", "--no-pager")
	return parseSystemdUnits(out, bootMap, showOut)
}

// CollectFailedUnitsExcerpts returns journal/status excerpts for up to 5 failed systemd units.
func CollectFailedUnitsExcerpts() map[string]string {
	excerpts := map[string]string{}
	out, rc := runOut(5*time.Second, "systemctl", "--failed", "--type=service", "--no-pager", "--no-legend", "--plain")
	if rc != 0 || out == "" {
		return excerpts
	}
	for _, line := range strings.Split(strings.TrimSpace(out), "\n") {
		fields := strings.Fields(line)
		if len(fields) == 0 {
			continue
		}
		if strings.HasPrefix(fields[0], "●") {
			fields = fields[1:]
			if len(fields) == 0 {
				continue
			}
		}
		unit := fields[0]
		if !strings.HasSuffix(unit, ".service") {
			continue
		}
		if len(excerpts) >= 5 {
			break
		}
		unitName := strings.TrimSuffix(unit, ".service")
		jOut, _ := runOut(3*time.Second, "journalctl", "-u", unit, "-n", "12", "--no-pager", "--output=cat")
		jOut = strings.TrimSpace(jOut)
		if jOut != "" {
			if len(jOut) > 2000 {
				jOut = jOut[:2000]
			}
			excerpts[unitName] = jOut
			continue
		}
		sOut, _ := runOut(3*time.Second, "systemctl", "status", unit, "-n", "8", "--no-pager")
		sOut = strings.TrimSpace(sOut)
		if sOut != "" {
			if len(sOut) > 2000 {
				sOut = sOut[:2000]
			}
			excerpts[unitName] = sOut
		}
	}
	return excerpts
}
