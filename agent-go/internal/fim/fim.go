package fim

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"pantau-agent/internal/config"
)

const (
	FIMCustomPathsFile = "/etc/pantau/fim_paths.json"
	FIMBaselineFile    = "/etc/pantau/fim_baseline.json"
	FIMLastStateFile   = "/etc/pantau/fim_last_state.json"
)

var (
	fimMu        sync.Mutex
	fimCacheAt   time.Time
	fimCacheData *FIMResult

	defaultFIMPaths = []FIMPathSpec{
		{Path: "/etc/sudoers", Scope: "single_file", Category: "system"},
		{Path: "/etc/passwd", Scope: "single_file", Category: "system"},
		{Path: "/etc/shadow", Scope: "single_file", Category: "system"},
		{Path: "/etc/ssh/sshd_config", Scope: "single_file", Category: "system"},
		{Path: "/root/.ssh/authorized_keys", Scope: "single_file", Category: "system"},
		{Path: "/etc/systemd/system", Scope: "dir_shallow", Category: "system"},
		{Path: "/etc/crontab", Scope: "single_file", Category: "system"},
	}
)

// FIMPathSpec describes a monitored path.
type FIMPathSpec struct {
	Path     string   `json:"path"`
	Scope    string   `json:"scope"`
	Category string   `json:"category"`
	Excludes []string `json:"excludes,omitempty"`
}

// FIMPathStatus matches `fim.paths[]`.
type FIMPathStatus struct {
	Path           string   `json:"path"`
	Category       string   `json:"category"`
	Scope          string   `json:"scope"`
	Status         string   `json:"status"`
	SizeBytes      int64    `json:"size_bytes"`
	SizeHuman      string   `json:"size_human"`
	SizeDetail     string   `json:"size_detail"`
	IsDir          bool     `json:"is_dir"`
	DirCount       int      `json:"dir_count"`
	FileCount      int      `json:"file_count"`
	SHA256Hash     string   `json:"sha256_hash"`
	LastSHA256Hash string   `json:"last_sha256_hash"`
	Permissions    string   `json:"permissions"`
	OwnerGroup     string   `json:"owner_group"`
	Excludes       []string `json:"excludes"`
	LastCheckedAt  string   `json:"last_checked_at"`
}

// FIMEvent matches `fim.events[]`.
type FIMEvent struct {
	Path       string `json:"path"`
	EventType  string `json:"event_type"`
	Severity   string `json:"severity"`
	Details    string `json:"details"`
	DetectedAt string `json:"detected_at"`
}

// FIMResult matches `fim` in /api/report.
type FIMResult struct {
	Paths     []FIMPathStatus `json:"paths"`
	Events    []FIMEvent      `json:"events"`
	CheckedAt string          `json:"checked_at"`
}

type targetInfo struct {
	Exists      bool
	IsDir       bool
	Size        int64
	Count       int
	DirCount    int
	FileCount   int
	MTime       int64
	Permissions string
	OwnerGroup  string
	SHA256      string
	Files       map[string]fileMeta
}

type fileMeta struct {
	SHA256      string `json:"sha256"`
	Size        int64  `json:"size"`
	MTime       int64  `json:"mtime"`
	Permissions string `json:"permissions"`
	OwnerGroup  string `json:"owner_group"`
}

// LoadCustomPaths reads /etc/pantau/fim_paths.json.
func LoadCustomPaths() []FIMPathSpec {
	raw, err := os.ReadFile(FIMCustomPathsFile)
	if err != nil {
		return nil
	}
	var out []FIMPathSpec
	if json.Unmarshal(raw, &out) != nil {
		return nil
	}
	return out
}

// SaveCustomPaths writes /etc/pantau/fim_paths.json.
func SaveCustomPaths(paths []FIMPathSpec) bool {
	b, err := json.MarshalIndent(paths, "", "  ")
	if err != nil {
		return false
	}
	return writeFileWithWrapperFallback(FIMCustomPathsFile, b)
}

func loadBaselineMap(path string) map[string]any {
	raw, err := os.ReadFile(path)
	if err != nil {
		return map[string]any{}
	}
	var out map[string]any
	if json.Unmarshal(raw, &out) != nil || out == nil {
		return map[string]any{}
	}
	return out
}

func saveJSONMap(path string, data map[string]any) bool {
	b, err := json.MarshalIndent(data, "", "  ")
	if err != nil {
		return false
	}
	return writeFileWithWrapperFallback(path, b)
}

func writeFileWithWrapperFallback(path string, b []byte) bool {
	if err := os.WriteFile(path, b, 0o644); err == nil {
		return true
	}
	if os.Geteuid() != 0 {
		payload, _ := json.Marshal(map[string]any{
			"action": "write",
			"params": map[string]any{
				"path":        path,
				"content":     string(b),
				"make_backup": false,
			},
		})
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		cmd := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
		cmd.Stdin = strings.NewReader(string(payload))
		out, err := cmd.Output()
		if err == nil {
			var res map[string]any
			if json.Unmarshal(out, &res) == nil {
				if ok, _ := res["ok"].(bool); ok {
					return true
				}
			}
		}
	}
	return false
}

func isVolatileFIMFile(relPath, filename string) bool {
	low := strings.ToLower(filename)
	relLow := strings.ToLower(relPath)
	if strings.HasSuffix(low, ".log") || strings.HasSuffix(low, ".pid") || strings.HasSuffix(low, ".sock") ||
		strings.HasSuffix(low, ".tmp") || strings.HasSuffix(low, ".swp") || strings.HasSuffix(low, ".bak") ||
		strings.Contains(low, ".log.") {
		return true
	}
	for _, seg := range []string{"/logs/", "/log/", "/tmp/", "/cache/", "/sessions/", "__pycache__/"} {
		if strings.Contains(relLow, seg) {
			return true
		}
	}
	return false
}

func isFIMExcluded(relPath, name string, excludes []string) bool {
	for _, pat := range excludes {
		pat = strings.TrimSpace(pat)
		if pat == "" {
			continue
		}
		if matched, _ := filepath.Match(pat, name); matched {
			return true
		}
		if matched, _ := filepath.Match(pat, relPath); matched {
			return true
		}
		if strings.Contains(relPath, pat) {
			return true
		}
	}
	return false
}

func statOwnerGroup(info os.FileInfo) (string, string) {
	perm := fmt.Sprintf("%04o", info.Mode().Perm())
	og := ""
	if st, ok := info.Sys().(*syscall.Stat_t); ok {
		uidStr := strconv.FormatUint(uint64(st.Uid), 10)
		gidStr := strconv.FormatUint(uint64(st.Gid), 10)
		owner := uidStr
		group := gidStr
		if u, err := user.LookupId(uidStr); err == nil {
			owner = u.Username
		}
		if g, err := user.LookupGroupId(gidStr); err == nil {
			group = g.Name
		}
		og = owner + ":" + group
	}
	return perm, og
}

func hashFile(path string, perm string, size, mtime int64) string {
	f, err := os.Open(path)
	if err == nil {
		defer f.Close()
		h := sha256.New()
		if _, err := io.Copy(h, f); err == nil {
			return hex.EncodeToString(h.Sum(nil))
		}
	}
	// Fallback to pantau-file hash if non-root cannot read protected file (e.g. /etc/shadow)
	if os.Geteuid() != 0 {
		payload, _ := json.Marshal(map[string]any{
			"action": "hash",
			"params": map[string]any{"path": path},
		})
		ctx, cancel := context.WithTimeout(context.Background(), 4*time.Second)
		cmd := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
		cmd.Stdin = strings.NewReader(string(payload))
		out, err := cmd.Output()
		cancel()
		if err == nil {
			var res map[string]any
			if json.Unmarshal(out, &res) == nil {
				if ok, _ := res["ok"].(bool); ok {
					if s, _ := res["sha256"].(string); s != "" {
						return s
					}
				}
			}
		}
	}
	return fmt.Sprintf("meta:%s:%d:%d", perm, size, mtime)
}

func isVirtualFSPath(p string) bool {
	clean := filepath.Clean(p)
	return clean == "/proc" || strings.HasPrefix(clean, "/proc/") ||
		clean == "/sys" || strings.HasPrefix(clean, "/sys/")
}

func inspectTarget(path string, scope string, excludes []string) targetInfo {
	if path == "" || isVirtualFSPath(path) {
		return targetInfo{}
	}
	info, err := os.Stat(path)
	if err != nil {
		return targetInfo{}
	}
	perm, og := statOwnerGroup(info)
	if !info.IsDir() {
		if !info.Mode().IsRegular() {
			return targetInfo{}
		}
		mtime := info.ModTime().Unix()
		return targetInfo{
			Exists:      true,
			IsDir:       false,
			Size:        info.Size(),
			MTime:       mtime,
			Permissions: perm,
			OwnerGroup:  og,
			SHA256:      hashFile(path, perm, info.Size(), mtime),
			Files:       map[string]fileMeta{},
		}
	}

	files := map[string]fileMeta{}
	var totalSize int64
	var dirCount, fileCount int

	maxDepth := 10
	if scope == "dir_shallow" {
		maxDepth = 1
	}

	const maxFileHashSize = 5 * 1024 * 1024
	_ = filepath.WalkDir(path, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if p == path {
			return nil
		}
		rel, err := filepath.Rel(path, p)
		if err != nil {
			return nil
		}
		depth := strings.Count(rel, string(filepath.Separator)) + 1
		if depth > maxDepth {
			if d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if isVolatileFIMFile(rel, d.Name()) || isFIMExcluded(rel, d.Name(), excludes) {
			if d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if d.IsDir() {
			if scope == "dir_shallow" {
				dirCount++
				return filepath.SkipDir
			}
			dirCount++
			return nil
		}
		if fileCount >= 5000 {
			return nil
		}
		fi, err := d.Info()
		if err != nil || !fi.Mode().IsRegular() {
			return nil
		}
		fileCount++
		totalSize += fi.Size()
		fp, fog := statOwnerGroup(fi)
		fm := fi.ModTime().Unix()
		fHash := fmt.Sprintf("meta:%s:%d:%d", fp, fi.Size(), fm)
		if fi.Size() <= maxFileHashSize {
			fHash = hashFile(p, fp, fi.Size(), fm)
		}
		files[rel] = fileMeta{
			SHA256:      fHash,
			Size:        fi.Size(),
			MTime:       fm,
			Permissions: fp,
			OwnerGroup:  fog,
		}
		return nil
	})

	keys := make([]string, 0, len(files))
	for k := range files {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	manifestItems := make([]string, 0, len(keys))
	for _, k := range keys {
		fm := files[k]
		owner, _, _ := strings.Cut(fm.OwnerGroup, ":")
		manifestItems = append(manifestItems, fmt.Sprintf("%s:%s:%d:%s:%s", k, fm.SHA256, fm.Size, fm.Permissions, owner))
	}
	manifestStr := fmt.Sprintf("cnt:%d|dirs:%d|files:%d|%s", fileCount, dirCount, fileCount, strings.Join(manifestItems, ";;"))
	h := sha256.Sum256([]byte(manifestStr))

	return targetInfo{
		Exists:      true,
		IsDir:       true,
		Size:        totalSize,
		Count:       fileCount + dirCount,
		DirCount:    dirCount,
		FileCount:   fileCount,
		MTime:       info.ModTime().Unix(),
		Permissions: perm,
		OwnerGroup:  og,
		SHA256:      hex.EncodeToString(h[:]),
		Files:       files,
	}
}

func formatSizeHuman(b int64) string {
	switch {
	case b >= 1024*1024*1024:
		return fmt.Sprintf("%.1f GB", float64(b)/(1024*1024*1024))
	case b >= 1024*1024:
		return fmt.Sprintf("%.1f MB", float64(b)/(1024*1024))
	case b >= 1024:
		return fmt.Sprintf("%.1f KB", float64(b)/1024)
	default:
		return fmt.Sprintf("%d B", b)
	}
}

func shortHash(h string) string {
	if len(h) > 8 {
		return h[:8]
	}
	return h
}

func formatPathList(paths []string, limit int) string {
	sort.Strings(paths)
	if len(paths) <= limit {
		return strings.Join(paths, ", ")
	}
	return fmt.Sprintf("%s (+%d more)", strings.Join(paths[:limit], ", "), len(paths)-limit)
}

func extractFileHashes(prevMap map[string]any) map[string]string {
	out := map[string]string{}
	raw, ok := prevMap["files"].(map[string]any)
	if !ok {
		return out
	}
	for k, v := range raw {
		if m, ok := v.(map[string]any); ok {
			if h, _ := m["sha256"].(string); h != "" {
				out[k] = h
			}
		}
	}
	return out
}

func describeChanges(prevMap map[string]any, cur targetInfo) string {
	var parts []string
	prevPerm, _ := prevMap["permissions"].(string)
	prevOwner, _ := prevMap["owner_group"].(string)
	prevHash, _ := prevMap["sha256"].(string)
	prevSize := int64(0)
	if f, ok := prevMap["size"].(float64); ok {
		prevSize = int64(f)
	}

	if cur.IsDir {
		prevFiles := extractFileHashes(prevMap)
		if len(prevFiles) > 0 {
			var added, modified, deleted []string
			for rel, fm := range cur.Files {
				oldHash, existed := prevFiles[rel]
				if !existed {
					added = append(added, rel)
				} else if oldHash != fm.SHA256 {
					modified = append(modified, rel)
				}
			}
			for rel := range prevFiles {
				if _, exists := cur.Files[rel]; !exists {
					deleted = append(deleted, rel)
				}
			}
			if len(modified) > 0 {
				parts = append(parts, "Modified: "+formatPathList(modified, 5))
			}
			if len(added) > 0 {
				parts = append(parts, "Added: "+formatPathList(added, 5))
			}
			if len(deleted) > 0 {
				parts = append(parts, "Deleted: "+formatPathList(deleted, 5))
			}
		}
		if prevSize != cur.Size {
			parts = append(parts, fmt.Sprintf("Size %s -> %s", formatSizeHuman(prevSize), formatSizeHuman(cur.Size)))
		}
	} else {
		if prevHash != "" && prevHash != cur.SHA256 {
			detail := fmt.Sprintf("SHA256 %s -> %s", shortHash(prevHash), shortHash(cur.SHA256))
			if prevSize != cur.Size {
				detail = fmt.Sprintf("Size %s -> %s, %s", formatSizeHuman(prevSize), formatSizeHuman(cur.Size), detail)
			}
			parts = append(parts, detail)
		}
	}

	if prevPerm != "" && cur.Permissions != "" && prevPerm != cur.Permissions {
		parts = append(parts, fmt.Sprintf("Permissions %s -> %s", prevPerm, cur.Permissions))
	}
	if prevOwner != "" && cur.OwnerGroup != "" && prevOwner != cur.OwnerGroup {
		parts = append(parts, fmt.Sprintf("Owner %s -> %s", prevOwner, cur.OwnerGroup))
	}

	if len(parts) == 0 {
		if prevHash != "" && prevHash != cur.SHA256 {
			return fmt.Sprintf("Checksum changed (%s -> %s)", shortHash(prevHash), shortHash(cur.SHA256))
		}
		return "Content/checksum changed since last scan"
	}
	return strings.Join(parts, " | ")
}

// RebaselinePath resets the FIM baseline for a target path (or all if empty).
func RebaselinePath(targetPath string) {
	fimMu.Lock()
	defer fimMu.Unlock()
	baseline := loadBaselineMap(FIMBaselineFile)
	if targetPath == "" {
		baseline = map[string]any{"_meta_agent_version": config.AgentVersion}
	} else {
		delete(baseline, targetPath)
	}
	saveJSONMap(FIMBaselineFile, baseline)
	fimCacheData = nil
}

// RemoveBaseline removes a path from FIM baseline and last_state.
func RemoveBaseline(targetPath string) {
	fimMu.Lock()
	defer fimMu.Unlock()
	baseline := loadBaselineMap(FIMBaselineFile)
	lastState := loadBaselineMap(FIMLastStateFile)
	delete(baseline, targetPath)
	delete(lastState, targetPath)
	saveJSONMap(FIMBaselineFile, baseline)
	saveJSONMap(FIMLastStateFile, lastState)
	fimCacheData = nil
}

// CollectFIM scans monitored paths against baseline and returns FIMResult (60s cache unless force=true).
func CollectFIM(force bool) FIMResult {
	now := time.Now()
	fimMu.Lock()
	defer fimMu.Unlock()
	if !force && fimCacheData != nil && now.Sub(fimCacheAt) < 60*time.Second {
		// Return cached path statuses without replaying events on every 5s report tick.
		c := *fimCacheData
		c.Events = []FIMEvent{}
		return c
	}

	allSpecs := append([]FIMPathSpec{}, defaultFIMPaths...)
	allSpecs = append(allSpecs, LoadCustomPaths()...)

	baseline := loadBaselineMap(FIMBaselineFile)
	lastState := loadBaselineMap(FIMLastStateFile)
	needsSaveBase := false
	needsSaveLast := false

	lastAgentVer, _ := baseline["_meta_agent_version"].(string)
	var curExeMtime int64
	if exe, err := os.Executable(); err == nil {
		if fi, err := os.Stat(exe); err == nil {
			curExeMtime = fi.ModTime().Unix()
		}
	}
	var lastExeMtime int64
	if f, ok := baseline["_meta_binary_mtime"].(float64); ok {
		lastExeMtime = int64(f)
	}

	if lastAgentVer != config.AgentVersion || (curExeMtime > 0 && lastExeMtime != curExeMtime) {
		baseline["_meta_agent_version"] = config.AgentVersion
		if curExeMtime > 0 {
			baseline["_meta_binary_mtime"] = curExeMtime
		}
		for _, spec := range allSpecs {
			if spec.Path == "/etc/systemd/system" || strings.HasPrefix(spec.Path, "/etc/pantau") || strings.HasPrefix(spec.Path, "/etc/sudoers.d") {
				infoSync := inspectTarget(spec.Path, spec.Scope, spec.Excludes)
				if infoSync.Exists {
					syncEntry := map[string]any{
						"is_dir":      infoSync.IsDir,
						"sha256":      infoSync.SHA256,
						"size":        infoSync.Size,
						"mtime":       infoSync.MTime,
						"permissions": infoSync.Permissions,
						"owner_group": infoSync.OwnerGroup,
						"count":       infoSync.Count,
						"dir_count":   infoSync.DirCount,
						"file_count":  infoSync.FileCount,
						"files":       infoSync.Files,
					}
					baseline[spec.Path] = syncEntry
					lastState[spec.Path] = syncEntry
					needsSaveLast = true
				}
			}
		}
		needsSaveBase = true
	}

	pathsOut := make([]FIMPathStatus, 0, len(allSpecs))
	eventsOut := []FIMEvent{}
	nowISO := now.UTC().Format(time.RFC3339)

	for _, spec := range allSpecs {
		if spec.Path == "" {
			continue
		}
		if spec.Scope == "" {
			spec.Scope = "single_file"
		}
		if spec.Category == "" {
			spec.Category = "custom"
		}
		excludes := spec.Excludes
		if excludes == nil {
			excludes = []string{}
		}

		info := inspectTarget(spec.Path, spec.Scope, excludes)
		sizeHuman := formatSizeHuman(info.Size)
		sizeDetail := sizeHuman
		if info.IsDir {
			sizeDetail = fmt.Sprintf("%d files, %d dirs (%s)", info.FileCount, info.DirCount, sizeHuman)
		}

		baseMap, hasBase := baseline[spec.Path].(map[string]any)
		lastMap, hasLast := lastState[spec.Path].(map[string]any)

		status := "VALID"
		baseHash := info.SHA256

		if !info.Exists {
			if hasBase {
				if bh, _ := baseMap["sha256"].(string); bh != "" {
					status = "MISSING"
					baseHash = bh
				} else {
					status = "NOT_CONFIGURED"
					baseHash = ""
				}
			} else {
				status = "NOT_CONFIGURED"
				baseHash = ""
			}
			if hasLast {
				if ex, _ := lastMap["exists"].(bool); ex {
					eventsOut = append(eventsOut, FIMEvent{
						Path: spec.Path, EventType: "DELETED", Severity: "critical",
						Details: "Monitored target missing/deleted", DetectedAt: nowISO,
					})
					lastState[spec.Path] = map[string]any{"exists": false}
					needsSaveLast = true
				}
			}
		} else {
			prevHash, _ := lastMap["sha256"].(string)
			prevPerm, _ := lastMap["permissions"].(string)
			prevOwner, _ := lastMap["owner_group"].(string)
			metaChanged := (prevPerm != "" && prevPerm != info.Permissions) || (prevOwner != "" && prevOwner != info.OwnerGroup)
			changed := !hasLast || (prevHash != "" && prevHash != info.SHA256) || metaChanged
			if hasLast && ((prevHash != "" && prevHash != info.SHA256) || metaChanged) {
				eventsOut = append(eventsOut, FIMEvent{
					Path: spec.Path, EventType: "MODIFIED", Severity: "warning",
					Details: describeChanges(lastMap, info), DetectedAt: nowISO,
				})
			}
			// Only rewrite lastState when something actually changed (or first scan),
			// keeping per-file map available for exact file-level diffs without unnecessary disk churn.
			if changed || !hasLast {
				nextLast := map[string]any{
					"exists":      true,
					"is_dir":      info.IsDir,
					"sha256":      info.SHA256,
					"size":        info.Size,
					"mtime":       info.MTime,
					"permissions": info.Permissions,
					"owner_group": info.OwnerGroup,
				}
				if info.IsDir {
					nextLast["files"] = info.Files
				}
				lastState[spec.Path] = nextLast
				needsSaveLast = true
			} else if info.IsDir {
				if _, hasFiles := lastMap["files"]; !hasFiles {
					lastMap["files"] = info.Files
					lastState[spec.Path] = lastMap
					needsSaveLast = true
				}
			}

			if !hasBase {
				baseline[spec.Path] = map[string]any{
					"is_dir":      info.IsDir,
					"sha256":      info.SHA256,
					"size":        info.Size,
					"mtime":       info.MTime,
					"permissions": info.Permissions,
					"owner_group": info.OwnerGroup,
					"count":       info.Count,
					"dir_count":   info.DirCount,
					"file_count":  info.FileCount,
					"files":       info.Files,
				}
				needsSaveBase = true
			} else {
				bh, _ := baseMap["sha256"].(string)
				bp, _ := baseMap["permissions"].(string)
				bog, _ := baseMap["owner_group"].(string)
				bsz := int64(0)
				if f, ok := baseMap["size"].(float64); ok {
					bsz = int64(f)
				}
				baseHash = bh
				if (info.SHA256 != "" && bh != "" && info.SHA256 != bh) ||
					(!info.IsDir && info.Size != bsz) ||
					(info.Permissions != "" && bp != "" && info.Permissions != bp) ||
					(info.OwnerGroup != "" && bog != "" && info.OwnerGroup != bog) {
					status = "CHANGED"
				}
			}
		}

		pathsOut = append(pathsOut, FIMPathStatus{
			Path:           spec.Path,
			Category:       spec.Category,
			Scope:          spec.Scope,
			Status:         status,
			SizeBytes:      info.Size,
			SizeHuman:      sizeHuman,
			SizeDetail:     sizeDetail,
			IsDir:          info.IsDir,
			DirCount:       info.DirCount,
			FileCount:      info.FileCount,
			SHA256Hash:     baseHash,
			LastSHA256Hash: info.SHA256,
			Permissions:    info.Permissions,
			OwnerGroup:     info.OwnerGroup,
			Excludes:       excludes,
			LastCheckedAt:  nowISO,
		})
	}

	if needsSaveBase {
		saveJSONMap(FIMBaselineFile, baseline)
	}
	if needsSaveLast {
		saveJSONMap(FIMLastStateFile, lastState)
	}

	res := FIMResult{
		Paths:     pathsOut,
		Events:    eventsOut,
		CheckedAt: nowISO,
	}
	fimCacheData = &res
	fimCacheAt = now
	return res
}
