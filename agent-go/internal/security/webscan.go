package security

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"pantau-agent/internal/config"
	"pantau-agent/internal/filemgr"
)

// PortExposureItem represents a sensitive listening port correlated with firewall status.
type PortExposureItem struct {
	Port           int    `json:"port"`
	Service        string `json:"service"`
	BindAddress    string `json:"bind_address"`
	FirewallStatus string `json:"firewall_status"`
	Severity       string `json:"severity"` // "high" | "average" | "warning" | "info"
	Detail         string `json:"detail"`
}

// SensitiveFileExposure represents an exposed sensitive file in a webroot.
type SensitiveFileExposure struct {
	Path       string `json:"path"`
	Category   string `json:"category"` // "env" | "git" | "db_dump" | "backup" | "php_in_uploads"
	Severity   string `json:"severity"`
	SizeBytes  int64  `json:"size_bytes"`
	ModifiedAt string `json:"modified_at"`
}

// WebExposureReport holds network/DB exposure and webroot sensitive file findings.
type WebExposureReport struct {
	ScannedAt      string                  `json:"scanned_at"`
	Webroots       []string                `json:"webroots"`
	CustomWebroots []string                `json:"custom_webroots,omitempty"`
	PortExposures  []PortExposureItem      `json:"port_exposures"`
	SensitiveFiles []SensitiveFileExposure `json:"sensitive_files"`
}

// WebshellFinding represents a suspicious PHP/web file found during webshell scanning.
type WebshellFinding struct {
	FilePath   string `json:"file_path"`
	Risk       string `json:"risk"` // "high" | "medium" | "low"
	Pattern    string `json:"pattern"`
	Owner      string `json:"owner"`
	ModifiedAt string `json:"modified_at"`
	SizeBytes  int64  `json:"size_bytes"`
	SHA256     string `json:"sha256"`
	LineNumber int    `json:"line_number"`
	Snippet    string `json:"snippet"`
}

// WebshellScanReport holds the latest on-demand webshell scan results.
type WebshellScanReport struct {
	ScannedAt    string            `json:"scanned_at"`
	DurationMs   int64             `json:"duration_ms"`
	ScannedFiles int               `json:"scanned_files"`
	Roots        []string          `json:"roots"`
	Findings     []WebshellFinding `json:"findings"`
	Truncated    bool              `json:"truncated"`
}

// QuarantinedFile represents a file moved into agent quarantine.
type QuarantinedFile struct {
	ID            string `json:"id"`
	OriginalPath  string `json:"original_path"`
	OriginalMode  uint32 `json:"original_mode"`
	SHA256        string `json:"sha256"`
	SizeBytes     int64  `json:"size_bytes"`
	Pattern       string `json:"pattern"`
	QuarantinedAt string `json:"quarantined_at"`
}

const (
	quarantineDir      = "/etc/pantau/quarantine"
	customWebrootsFile = "/etc/pantau/custom_webroots.json"
)

var (
	webExpMu        sync.Mutex
	webExpCacheAt   time.Time
	webExpCacheVal  *WebExposureReport

	wsScanMu       sync.Mutex
	wsScanCacheVal *WebshellScanReport

	sensitivePorts = map[int]struct {
		name string
		sev  string
	}{
		3306:  {name: "MySQL / MariaDB", sev: "high"},
		5432:  {name: "PostgreSQL", sev: "high"},
		6379:  {name: "Redis", sev: "high"},
		27017: {name: "MongoDB", sev: "high"},
		9200:  {name: "Elasticsearch", sev: "high"},
		8090:  {name: "CyberPanel Admin", sev: "average"},
		7080:  {name: "OpenLiteSpeed WebAdmin", sev: "average"},
		10050: {name: "Zabbix Agent", sev: "warning"},
		45876: {name: "Beszel Agent", sev: "warning"},
	}

	reEvalObfuscated = regexp.MustCompile(`(?i)\b(eval|assert)\s*\(\s*(base64_decode|gzinflate|gzuncompress|str_rot13|hex2bin)\s*\(`)
	reCmdExecInput   = regexp.MustCompile(`(?i)\b(system|exec|shell_exec|passthru|proc_open|popen)\s*\([^;\n]*(\$_(?:GET|POST|REQUEST|COOKIE)|php://input)`)
	reSeoCloak       = regexp.MustCompile(`(?i)(isGoogleBot|HTTP_USER_AGENT.*Googlebot)`)
	rePregReplaceE   = regexp.MustCompile(`(?i)preg_replace\s*\(\s*['"][^'"]*\/e['"]`)
)

// LoadCustomWebroots returns operator-configured custom webroot paths.
func LoadCustomWebroots() []string {
	b, err := os.ReadFile(customWebrootsFile)
	if err != nil {
		return nil
	}
	var out []string
	if err := json.Unmarshal(b, &out); err != nil {
		return nil
	}
	seen := make(map[string]bool)
	var clean []string
	for _, p := range out {
		cp := filepath.Clean(strings.TrimSpace(p))
		if cp != "" && cp != "." && filepath.IsAbs(cp) && !seen[cp] {
			seen[cp] = true
			clean = append(clean, cp)
		}
	}
	sort.Strings(clean)
	return clean
}

// SaveCustomWebroots persists operator-configured custom webroot paths.
func SaveCustomWebroots(paths []string) error {
	seen := make(map[string]bool)
	var clean []string
	for _, p := range paths {
		cp := filepath.Clean(strings.TrimSpace(p))
		if cp != "" && cp != "." && filepath.IsAbs(cp) && !seen[cp] {
			seen[cp] = true
			clean = append(clean, cp)
		}
	}
	sort.Strings(clean)
	b, err := json.MarshalIndent(clean, "", "  ")
	if err != nil {
		return err
	}
	if err := os.WriteFile(customWebrootsFile, b, 0644); err == nil {
		return nil
	} else if os.Geteuid() == 0 {
		return err
	} else {
		payload, _ := json.Marshal(map[string]any{
			"action": "write",
			"params": map[string]any{
				"path":        customWebrootsFile,
				"content":     string(b),
				"make_backup": false,
			},
		})
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		cmd := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
		cmd.Stdin = strings.NewReader(string(payload))
		out, werr := cmd.Output()
		if werr != nil {
			return fmt.Errorf("%v (pantau-file: %v)", err, werr)
		}
		var res map[string]any
		if json.Unmarshal(out, &res) == nil {
			if ok, _ := res["ok"].(bool); ok {
				return nil
			}
			if em, _ := res["error"].(string); em != "" {
				return fmt.Errorf("%s", em)
			}
		}
		return err
	}
}

// dirReadableOrRoot returns true if p is an existing directory, falling back to root-elevated pantau-file ls on permission denied.
func dirReadableOrRoot(p string) bool {
	if info, err := os.Stat(p); err == nil {
		return info.IsDir()
	} else if !os.IsPermission(err) || os.Geteuid() == 0 {
		return false
	}
	res := filemgr.ExecuteRequest("ls", map[string]any{"path": p})
	ok, _ := res["ok"].(bool)
	return ok
}

// readFileWithRootFallback reads a file directly, falling back to pantau-file cat on permission denied.
func readFileWithRootFallback(p string) ([]byte, error) {
	b, err := os.ReadFile(p)
	if err == nil {
		return b, nil
	}
	if !os.IsPermission(err) || os.Geteuid() == 0 {
		return nil, err
	}
	res := filemgr.ExecuteRequest("cat", map[string]any{"path": p})
	if ok, _ := res["ok"].(bool); ok {
		content, _ := res["content"].(string)
		return []byte(content), nil
	}
	if errMsg, _ := res["error"].(string); errMsg != "" {
		return nil, fmt.Errorf("%s", errMsg)
	}
	return nil, err
}

type walkedEntry struct {
	path  string
	name  string
	isDir bool
	size  int64
	mtime time.Time
	info  fs.FileInfo
}

// walkWebrootDir traverses root using os.ReadDir and falls back to pantau-file ls when permission is denied.
func walkWebrootDir(root string, maxDepth int, deadline time.Time, maxItems int, skipDirs map[string]bool, onEntry func(e walkedEntry) bool) bool {
	type queueItem struct {
		dir   string
		depth int
	}
	q := []queueItem{{dir: filepath.Clean(root), depth: 0}}
	visited := 0

	for len(q) > 0 {
		if time.Now().After(deadline) || visited >= maxItems {
			return true
		}
		cur := q[0]
		q = q[1:]

		entries, err := os.ReadDir(cur.dir)
		if err == nil {
			for _, d := range entries {
				if d.Type()&os.ModeSymlink != 0 {
					continue
				}
				visited++
				if visited > maxItems || time.Now().After(deadline) {
					return true
				}
				full := filepath.Join(cur.dir, d.Name())
				info, ierr := d.Info()
				var sz int64
				var mt time.Time
				if ierr == nil {
					sz = info.Size()
					mt = info.ModTime()
				}
				we := walkedEntry{path: full, name: d.Name(), isDir: d.IsDir(), size: sz, mtime: mt, info: info}
				cont := onEntry(we)
				if d.IsDir() && cont && !skipDirs[d.Name()] && (maxDepth <= 0 || cur.depth+1 < maxDepth) {
					q = append(q, queueItem{dir: full, depth: cur.depth + 1})
				}
			}
			continue
		}

		if !os.IsPermission(err) || os.Geteuid() == 0 {
			continue
		}
		res := filemgr.ExecuteRequest("ls", map[string]any{"path": cur.dir})
		ok, _ := res["ok"].(bool)
		if !ok {
			continue
		}
		rawEntries, _ := res["entries"].([]any)
		if len(rawEntries) == 0 {
			rawEntries, _ = res["items"].([]any)
		}
		for _, raw := range rawEntries {
			m, ok := raw.(map[string]any)
			if !ok {
				continue
			}
			visited++
			if visited > maxItems || time.Now().After(deadline) {
				return true
			}
			name, _ := m["name"].(string)
			full, _ := m["path"].(string)
			if full == "" {
				full = filepath.Join(cur.dir, name)
			}
			isDir, hasIsDir := m["is_dir"].(bool)
			if !hasIsDir {
				if typ, _ := m["type"].(string); typ == "dir" || typ == "directory" {
					isDir = true
				}
			}
			var sz int64
			if fsz, ok := m["size"].(float64); ok {
				sz = int64(fsz)
			}
			var mt time.Time
			if fmtime, ok := m["mtime"].(float64); ok && fmtime > 0 {
				mt = time.Unix(int64(fmtime), 0)
			}
			we := walkedEntry{path: full, name: name, isDir: isDir, size: sz, mtime: mt}
			cont := onEntry(we)
			if isDir && cont && !skipDirs[name] && (maxDepth <= 0 || cur.depth+1 < maxDepth) {
				q = append(q, queueItem{dir: full, depth: cur.depth + 1})
			}
		}
	}
	return false
}

// AddCustomWebroot validates and saves an operator-defined webroot directory.
func AddCustomWebroot(path string) error {
	cp := filepath.Clean(strings.TrimSpace(path))
	if cp == "" || !filepath.IsAbs(cp) || cp == "/" {
		return fmt.Errorf("absolute non-root directory path is required")
	}
	if !dirReadableOrRoot(cp) {
		return fmt.Errorf("directory does not exist or is unreadable: %s", cp)
	}
	cur := LoadCustomWebroots()
	for _, existing := range cur {
		if existing == cp {
			return nil
		}
	}
	cur = append(cur, cp)
	if err := SaveCustomWebroots(cur); err != nil {
		return fmt.Errorf("failed to persist custom webroot: %w", err)
	}
	return nil
}

// RemoveCustomWebroot removes an operator-defined webroot directory.
func RemoveCustomWebroot(path string) error {
	cp := filepath.Clean(strings.TrimSpace(path))
	cur := LoadCustomWebroots()
	var next []string
	for _, existing := range cur {
		if existing != cp {
			next = append(next, existing)
		}
	}
	if err := SaveCustomWebroots(next); err != nil {
		return fmt.Errorf("failed to persist custom webroot: %w", err)
	}
	return nil
}

func extractWebrootsFromConfig(content string, defaultVHRoot string) []string {
	var found []string
	vhRoot := defaultVHRoot
	lines := strings.Split(content, "\n")
	for _, raw := range lines {
		line := strings.TrimSpace(raw)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		// Strip inline comments only outside quotes (simple heuristic: split on " #")
		if idx := strings.Index(line, " #"); idx >= 0 {
			line = strings.TrimSpace(line[:idx])
		}
		fields := strings.Fields(line)
		if len(fields) < 2 {
			continue
		}
		key := strings.ToLower(fields[0])
		val := strings.TrimSpace(strings.TrimSuffix(fields[1], ";"))
		val = strings.Trim(val, `"'`)
		if key == "vhroot" && val != "" {
			vhRoot = strings.TrimSuffix(val, "/")
			continue
		}
		if key == "root" || key == "documentroot" || key == "docroot" {
			if strings.Contains(val, "$VH_ROOT") && vhRoot != "" {
				val = strings.ReplaceAll(val, "$VH_ROOT", vhRoot)
			}
			if strings.Contains(val, "$") || val == "" {
				continue
			}
			if filepath.IsAbs(val) && val != "/" {
				found = append(found, filepath.Clean(val))
			}
		}
	}
	return found
}

func discoverWebrootsFromConfigs() []string {
	globs := []string{
		"/etc/nginx/nginx.conf",
		"/etc/nginx/conf.d/*.conf",
		"/etc/nginx/sites-enabled/*",
		"/etc/apache2/sites-enabled/*",
		"/etc/httpd/conf/httpd.conf",
		"/etc/httpd/conf.d/*.conf",
	}
	var out []string
	for _, g := range globs {
		matches, _ := filepath.Glob(g)
		for _, m := range matches {
			b, err := os.ReadFile(m)
			if err != nil {
				continue
			}
			out = append(out, extractWebrootsFromConfig(string(b), "")...)
		}
	}
	olsMatches, _ := filepath.Glob("/usr/local/lsws/conf/vhosts/*/vhconf.conf")
	for _, m := range olsMatches {
		b, err := os.ReadFile(m)
		if err != nil {
			continue
		}
		vhostName := filepath.Base(filepath.Dir(m))
		defaultVH := ""
		if vhostName != "" && vhostName != "." {
			defaultVH = "/home/" + vhostName
		}
		out = append(out, extractWebrootsFromConfig(string(b), defaultVH)...)
	}
	return out
}

// DiscoverWebroots returns existing standard Linux, vhost-configured, and custom webroot directories.
func DiscoverWebroots() []string {
	seen := make(map[string]bool)
	var roots []string
	addIfDir := func(p string) {
		p = filepath.Clean(p)
		if p == "" || p == "/" || seen[p] {
			return
		}
		if dirReadableOrRoot(p) {
			seen[p] = true
			roots = append(roots, p)
		}
	}

	if entries, err := os.ReadDir("/var/www"); err == nil {
		for _, e := range entries {
			if e.IsDir() && e.Name() != "html" {
				addIfDir(filepath.Join("/var/www", e.Name()))
			}
		}
		addIfDir("/var/www/html")
	}
	if srvEntries, err := os.ReadDir("/srv/www"); err == nil {
		for _, e := range srvEntries {
			if e.IsDir() {
				addIfDir(filepath.Join("/srv/www", e.Name()))
			}
		}
	}
	if pleskEntries, err := filepath.Glob("/var/www/vhosts/*/httpdocs"); err == nil {
		for _, p := range pleskEntries {
			addIfDir(p)
		}
	}
	if daEntries, err := filepath.Glob("/home/*/domains/*/public_html"); err == nil {
		for _, p := range daEntries {
			addIfDir(p)
		}
	}
	if homes, err := os.ReadDir("/home"); err == nil {
		for _, h := range homes {
			if !h.IsDir() {
				continue
			}
			base := filepath.Join("/home", h.Name())
			addIfDir(filepath.Join(base, "public_html"))
			addIfDir(filepath.Join(base, "public"))
			if subs, err := os.ReadDir(base); err == nil {
				for _, sub := range subs {
					if sub.IsDir() && (strings.HasPrefix(sub.Name(), "dev_") || strings.Contains(sub.Name(), ".")) {
						addIfDir(filepath.Join(base, sub.Name(), "public"))
						addIfDir(filepath.Join(base, sub.Name(), "public_html"))
					}
				}
			}
		}
	}
	for _, cfgRoot := range discoverWebrootsFromConfigs() {
		addIfDir(cfgRoot)
	}
	for _, customRoot := range LoadCustomWebroots() {
		addIfDir(customRoot)
	}
	sort.Strings(roots)
	return roots
}

// CollectWebExposure correlates listening ports vs firewall and checks shallow webroot sensitive files (120s cache).
func CollectWebExposure(force bool) WebExposureReport {
	now := time.Now()
	webExpMu.Lock()
	if !force && webExpCacheVal != nil && now.Sub(webExpCacheAt) < 120*time.Second {
		cp := *webExpCacheVal
		webExpMu.Unlock()
		return cp
	}
	webExpMu.Unlock()

	fw := CollectFirewall()
	ports := CollectListeningPorts()
	fwActive := strings.ToLower(fw.Status) == "active"

	var exposures []PortExposureItem
	seenPort := make(map[int]bool)
	for _, p := range ports {
		if seenPort[p.Port] {
			continue
		}
		spec, ok := sensitivePorts[p.Port]
		if !ok {
			continue
		}
		addr := strings.TrimSpace(p.IP)
		if addr != "0.0.0.0" && addr != "::" && addr != "*" && addr != "[::]" {
			continue
		}
		seenPort[p.Port] = true

		fwState := "Firewall Inactive (Public)"
		sev := spec.sev
		detail := fmt.Sprintf("%s bound to %s:%d while host firewall (%s) is %s.", spec.name, addr, p.Port, fw.Backend, fw.Status)
		if fwActive {
			// Check if port is explicitly allowed without source restriction in firewall rules
			openRule := false
			pStr := strconv.Itoa(p.Port)
			for _, r := range fw.Rules {
				lr := strings.ToLower(r)
				if strings.Contains(lr, pStr) && (strings.Contains(lr, "allow") || strings.Contains(lr, "accept")) {
					if strings.Contains(lr, "anywhere") || strings.Contains(lr, "0.0.0.0/0") || strings.Contains(lr, "::/0") {
						openRule = true
						break
					}
				}
			}
			if !openRule {
				continue
			}
			fwState = "Open to Anywhere in Firewall"
			detail = fmt.Sprintf("%s bound to %s:%d and allowed from Anywhere in %s.", spec.name, addr, p.Port, fw.Backend)
		}

		exposures = append(exposures, PortExposureItem{
			Port:           p.Port,
			Service:        spec.name,
			BindAddress:    addr,
			FirewallStatus: fwState,
			Severity:       sev,
			Detail:         detail,
		})
	}

	roots := DiscoverWebroots()
	var sensFiles []SensitiveFileExposure
	deadline := time.Now().Add(4 * time.Second)
	skipDirs := map[string]bool{"node_modules": true, "vendor": true, ".git": true}

	for _, root := range roots {
		walkWebrootDir(root, 3, deadline, 6000, skipDirs, func(e walkedEntry) bool {
			if e.isDir {
				if e.name == ".git" {
					sensFiles = append(sensFiles, SensitiveFileExposure{
						Path:       e.path,
						Category:   "git",
						Severity:   "high",
						SizeBytes:  e.size,
						ModifiedAt: e.mtime.UTC().Format(time.RFC3339),
					})
					return false
				}
				return true
			}
			lname := strings.ToLower(e.name)
			lpath := strings.ToLower(e.path)
			cat, sev := classifySensitiveFile(lname, lpath)
			if cat != "" {
				sensFiles = append(sensFiles, SensitiveFileExposure{
					Path:       e.path,
					Category:   cat,
					Severity:   sev,
					SizeBytes:  e.size,
					ModifiedAt: e.mtime.UTC().Format(time.RFC3339),
				})
			}
			return true
		})
	}

	res := WebExposureReport{
		ScannedAt:      now.UTC().Format(time.RFC3339),
		Webroots:       roots,
		CustomWebroots: LoadCustomWebroots(),
		PortExposures:  exposures,
		SensitiveFiles: sensFiles,
	}

	webExpMu.Lock()
	webExpCacheVal = &res
	webExpCacheAt = now
	webExpMu.Unlock()
	return res
}

func classifySensitiveFile(lname string, lpath string) (string, string) {
	if lname == ".env" || strings.HasPrefix(lname, ".env.") && lname != ".env.example" {
		return "env", "high"
	}
	if strings.HasSuffix(lname, ".sql") || strings.HasSuffix(lname, ".sql.gz") || strings.HasSuffix(lname, ".sql.zip") {
		return "db_dump", "high"
	}
	if lname == "wp-config.php.bak" || lname == "wp-config.php~" || strings.HasSuffix(lname, ".bak") {
		return "backup", "average"
	}
	if strings.HasSuffix(lname, ".php") && (strings.Contains(lpath, "/uploads/") || strings.Contains(lpath, "/storage/app/public/")) {
		return "php_in_uploads", "average"
	}
	return "", ""
}

// GetCachedWebshellScan returns the latest on-demand webshell scan report (if any).
func GetCachedWebshellScan() *WebshellScanReport {
	wsScanMu.Lock()
	defer wsScanMu.Unlock()
	if wsScanCacheVal == nil {
		return nil
	}
	cp := *wsScanCacheVal
	cp.Findings = append([]WebshellFinding{}, wsScanCacheVal.Findings...)
	return &cp
}

// RunWebshellScan scans discovered or specified webroot paths for PHP webshells, Adminer, and SEO cloaking.
func RunWebshellScan(targetPaths []string) WebshellScanReport {
	start := time.Now()
	roots := targetPaths
	if len(roots) == 0 {
		roots = DiscoverWebroots()
	}

	var findings []WebshellFinding
	scannedFiles := 0
	truncated := false
	deadline := start.Add(15 * time.Second)
	skipDirs := map[string]bool{"node_modules": true, ".git": true}

	for _, root := range roots {
		hitLimit := walkWebrootDir(root, 0, deadline, 50000, skipDirs, func(e walkedEntry) bool {
			if e.isDir {
				return true
			}
			ext := strings.ToLower(filepath.Ext(e.name))
			if ext != ".php" && ext != ".phtml" && ext != ".php5" && ext != ".phar" {
				return true
			}
			if e.size > 2*1024*1024 {
				return true
			}
			scannedFiles++
			if f, ok := inspectPHPEntry(e); ok {
				findings = append(findings, f)
			}
			return true
		})
		if hitLimit {
			truncated = true
		}
	}

	rep := WebshellScanReport{
		ScannedAt:    time.Now().UTC().Format(time.RFC3339),
		DurationMs:   time.Since(start).Milliseconds(),
		ScannedFiles: scannedFiles,
		Roots:        roots,
		Findings:     findings,
		Truncated:    truncated,
	}

	wsScanMu.Lock()
	wsScanCacheVal = &rep
	wsScanMu.Unlock()
	return rep
}

func inspectPHPEntry(e walkedEntry) (WebshellFinding, bool) {
	raw, err := readFileWithRootFallback(e.path)
	if err != nil {
		return WebshellFinding{}, false
	}
	content := string(raw)
	risk, pattern, lineNo, snippet := classifyPHPContent(e.path, content)
	if risk == "" {
		return WebshellFinding{}, false
	}

	sum := sha256.Sum256(raw)
	owner := "-"
	if e.info != nil {
		if st, ok := e.info.Sys().(*syscall.Stat_t); ok {
			if u, err := user.LookupId(strconv.Itoa(int(st.Uid))); err == nil {
				owner = u.Username
			} else {
				owner = strconv.Itoa(int(st.Uid))
			}
		}
	}

	return WebshellFinding{
		FilePath:   e.path,
		Risk:       risk,
		Pattern:    pattern,
		Owner:      owner,
		ModifiedAt: e.mtime.UTC().Format(time.RFC3339),
		SizeBytes:  e.size,
		SHA256:     hex.EncodeToString(sum[:]),
		LineNumber: lineNo,
		Snippet:    snippet,
	}, true
}

func classifyPHPContent(path string, content string) (string, string, int, string) {
	lpath := strings.ToLower(path)
	inUploads := strings.Contains(lpath, "/uploads/") || strings.Contains(lpath, "/storage/app/public/") || strings.Contains(lpath, "/images/")

	// Known high-confidence webshell markers
	markers := []struct {
		token string
		label string
	}{
		{"DAM-BEC5-b5946eb3", "DAM File Manager Webshell"},
		{"D0R4H4X0R", "D0R4H4X0R Webshell"},
		{"ALFA_DATA", "ALFA Shell Marker"},
		{"APP_TITLE = 'aasasasa'", "Unauthenticated File Manager Shell (wp-srk)"},
		{"Gel4y", "Gel4y Mini Shell"},
	}
	for _, m := range markers {
		if strings.Contains(content, m.token) {
			ln, snip := findLineSnippet(content, m.token)
			return "high", m.label, ln, snip
		}
	}

	if strings.Contains(content, "Adminer") && (strings.Contains(lpath, "wp-content") || strings.Contains(lpath, "wp-admin") || strings.Contains(lpath, "uploads")) {
		ln, snip := findLineSnippet(content, "Adminer")
		return "high", "Hidden Adminer Database Tool in Webroot", ln, snip
	}

	if loc := reCmdExecInput.FindStringIndex(content); loc != nil {
		ln, snip := lineAtOffset(content, loc[0])
		return "high", "OS Command Execution from User Input", ln, snip
	}

	if loc := reEvalObfuscated.FindStringIndex(content); loc != nil {
		ln, snip := lineAtOffset(content, loc[0])
		return "high", "Obfuscated Code Execution (eval/base64/gzinflate)", ln, snip
	}

	if loc := reSeoCloak.FindStringIndex(content); loc != nil && strings.Contains(content, "curl_exec") {
		ln, snip := lineAtOffset(content, loc[0])
		return "high", "SEO Cloaking Injection (Googlebot Redirect)", ln, snip
	}

	if loc := rePregReplaceE.FindStringIndex(content); loc != nil {
		ln, snip := lineAtOffset(content, loc[0])
		return "medium", "Deprecated preg_replace /e Code Execution", ln, snip
	}

	if inUploads {
		return "medium", "PHP Executable Inside Upload/Public Storage Directory", 1, firstNonEmptyLine(content)
	}

	return "", "", 0, ""
}

func findLineSnippet(content string, token string) (int, string) {
	idx := strings.Index(content, token)
	if idx < 0 {
		return 1, ""
	}
	return lineAtOffset(content, idx)
}

func lineAtOffset(content string, offset int) (int, string) {
	if offset < 0 || offset > len(content) {
		return 1, ""
	}
	lineNo := 1 + strings.Count(content[:offset], "\n")
	lines := strings.Split(content, "\n")
	snip := ""
	if lineNo-1 >= 0 && lineNo-1 < len(lines) {
		snip = strings.TrimSpace(lines[lineNo-1])
		if len(snip) > 180 {
			snip = snip[:180] + "..."
		}
	}
	return lineNo, snip
}

func firstNonEmptyLine(content string) string {
	for _, ln := range strings.Split(content, "\n") {
		t := strings.TrimSpace(ln)
		if t != "" {
			if len(t) > 180 {
				return t[:180] + "..."
			}
			return t
		}
	}
	return ""
}

// PreviewWebFile reads up to 150 lines of a suspicious file safely (max 64KB).
func PreviewWebFile(path string) (string, error) {
	clean := filepath.Clean(path)
	if !filepath.IsAbs(clean) {
		return "", fmt.Errorf("absolute path required")
	}
	raw, err := readFileWithRootFallback(clean)
	if err != nil {
		return "", err
	}
	if len(raw) > 64*1024 {
		raw = raw[:64*1024]
	}
	lines := strings.Split(string(raw), "\n")
	if len(lines) > 150 {
		lines = append(lines[:150], "... (truncated at 150 lines)")
	}
	return strings.Join(lines, "\n"), nil
}

// QuarantineWebFile moves a suspicious file into quarantineDir with mode 0000 and records metadata.
func QuarantineWebFile(path string, pattern string) (QuarantinedFile, error) {
	clean := filepath.Clean(path)
	info, err := os.Stat(clean)
	if err != nil {
		return QuarantinedFile{}, err
	}
	if !info.Mode().IsRegular() {
		return QuarantinedFile{}, fmt.Errorf("target is not a regular file")
	}
	raw, err := os.ReadFile(clean)
	if err != nil {
		return QuarantinedFile{}, err
	}
	sum := sha256.Sum256(raw)
	sha := hex.EncodeToString(sum[:])

	if err := os.MkdirAll(quarantineDir, 0700); err != nil {
		return QuarantinedFile{}, err
	}

	id := fmt.Sprintf("%s_%d", sha[:12], time.Now().Unix())
	quarPath := filepath.Join(quarantineDir, id+".quar")
	metaPath := filepath.Join(quarantineDir, id+".json")

	if err := os.WriteFile(quarPath, raw, 0000); err != nil {
		return QuarantinedFile{}, err
	}
	item := QuarantinedFile{
		ID:            id,
		OriginalPath:  clean,
		OriginalMode:  uint32(info.Mode().Perm()),
		SHA256:        sha,
		SizeBytes:     info.Size(),
		Pattern:       pattern,
		QuarantinedAt: time.Now().UTC().Format(time.RFC3339),
	}
	metaBytes, _ := json.MarshalIndent(item, "", "  ")
	if err := os.WriteFile(metaPath, metaBytes, 0600); err != nil {
		_ = os.Remove(quarPath)
		return QuarantinedFile{}, err
	}
	if err := os.Remove(clean); err != nil {
		_ = os.Remove(quarPath)
		_ = os.Remove(metaPath)
		return QuarantinedFile{}, err
	}

	// Remove from cached webshell scan findings
	wsScanMu.Lock()
	if wsScanCacheVal != nil {
		var kept []WebshellFinding
		for _, f := range wsScanCacheVal.Findings {
			if f.FilePath != clean {
				kept = append(kept, f)
			}
		}
		wsScanCacheVal.Findings = kept
	}
	wsScanMu.Unlock()

	return item, nil
}

// ListQuarantinedFiles lists all files currently held in agent quarantine.
func ListQuarantinedFiles() []QuarantinedFile {
	entries, err := os.ReadDir(quarantineDir)
	if err != nil {
		return []QuarantinedFile{}
	}
	var out []QuarantinedFile
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".json") {
			continue
		}
		raw, err := os.ReadFile(filepath.Join(quarantineDir, e.Name()))
		if err != nil {
			continue
		}
		var item QuarantinedFile
		if json.Unmarshal(raw, &item) == nil && item.ID != "" {
			out = append(out, item)
		}
	}
	sort.Slice(out, func(i, j int) bool {
		return out[i].QuarantinedAt > out[j].QuarantinedAt
	})
	return out
}

// RestoreQuarantinedFile restores a quarantined file back to its original path and permissions.
func RestoreQuarantinedFile(id string) (string, error) {
	id = filepath.Base(strings.TrimSpace(id))
	metaPath := filepath.Join(quarantineDir, id+".json")
	quarPath := filepath.Join(quarantineDir, id+".quar")
	rawMeta, err := os.ReadFile(metaPath)
	if err != nil {
		return "", err
	}
	var item QuarantinedFile
	if err := json.Unmarshal(rawMeta, &item); err != nil {
		return "", err
	}
	_ = os.Chmod(quarPath, 0600)
	data, err := os.ReadFile(quarPath)
	if err != nil {
		return "", err
	}
	if err := os.MkdirAll(filepath.Dir(item.OriginalPath), 0755); err != nil {
		return "", err
	}
	mode := os.FileMode(item.OriginalMode)
	if mode == 0 {
		mode = 0644
	}
	if err := os.WriteFile(item.OriginalPath, data, mode); err != nil {
		return "", err
	}
	_ = os.Remove(quarPath)
	_ = os.Remove(metaPath)
	return item.OriginalPath, nil
}

// DeleteQuarantinedFile permanently deletes a file from quarantine.
func DeleteQuarantinedFile(id string) error {
	id = filepath.Base(strings.TrimSpace(id))
	_ = os.Remove(filepath.Join(quarantineDir, id+".quar"))
	return os.Remove(filepath.Join(quarantineDir, id+".json"))
}
