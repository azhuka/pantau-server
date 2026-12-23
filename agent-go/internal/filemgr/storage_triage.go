package filemgr

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"time"

	"golang.org/x/sys/unix"
)

var rotatedLogRe = regexp.MustCompile(`\.[0-9]+(\.gz)?$`)

func fmtBytes(b uint64) string {
	switch {
	case b >= 1024*1024*1024*1024:
		return fmt.Sprintf("%.1f TB", float64(b)/(1024*1024*1024*1024))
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

func runStorageTriage(mountPath string) map[string]any {
	absMount, err := filepath.Abs(mountPath)
	if err != nil {
		absMount = "/"
	}
	var st unix.Statfs_t
	if err := unix.Statfs(absMount, &st); err != nil {
		return errRes(err.Error())
	}
	totalB := st.Blocks * uint64(st.Frsize)
	freeB := st.Bavail * uint64(st.Frsize)
	usedB := uint64(0)
	if totalB >= freeB {
		usedB = totalB - freeB
	}
	usedPct := 0.0
	if totalB > 0 {
		usedPct = float64(int(float64(usedB)*1000.0/float64(totalB)+0.5)) / 10.0
	}

	var rootStat unix.Stat_t
	_ = unix.Stat(absMount, &rootStat)
	rootDev := rootStat.Dev

	type dirEntry struct {
		Path      string `json:"path"`
		Bytes     uint64 `json:"bytes"`
		Human     string `json:"human"`
		HumanSize string `json:"human_size"`
	}
	type fileEntry struct {
		Path      string `json:"path"`
		Bytes     uint64 `json:"bytes"`
		Human     string `json:"human"`
		HumanSize string `json:"human_size"`
	}

	dirTotals := map[string]uint64{}
	var largest []fileEntry
	deadline := time.Now().Add(14 * time.Second)

	_ = filepath.WalkDir(absMount, func(p string, d fs.DirEntry, err error) error {
		if time.Now().After(deadline) {
			return filepath.SkipAll
		}
		if err != nil {
			return nil
		}
		if p != absMount && (p == "/proc" || p == "/sys" || p == "/dev" || p == "/run") {
			if d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if d.IsDir() {
			var ds unix.Stat_t
			if unix.Lstat(p, &ds) == nil && ds.Dev != rootDev {
				return filepath.SkipDir
			}
			return nil
		}
		fi, err := d.Info()
		if err != nil || !fi.Mode().IsRegular() {
			return nil
		}
		sz := uint64(fi.Size())
		rel, _ := filepath.Rel(absMount, p)
		top := strings.Split(rel, string(filepath.Separator))[0]
		if top != "" && top != "." {
			topPath := filepath.Join(absMount, top)
			dirTotals[topPath] += sz
		}
		if sz >= 10*1024*1024 {
			h := fmtBytes(sz)
			largest = append(largest, fileEntry{Path: p, Bytes: sz, Human: h, HumanSize: h})
		}
		return nil
	})

	hogs := make([]dirEntry, 0, len(dirTotals))
	for k, v := range dirTotals {
		h := fmtBytes(v)
		hogs = append(hogs, dirEntry{Path: k, Bytes: v, Human: h, HumanSize: h})
	}
	sort.Slice(hogs, func(i, j int) bool { return hogs[i].Bytes > hogs[j].Bytes })
	if len(hogs) > 15 {
		hogs = hogs[:15]
	}

	sort.Slice(largest, func(i, j int) bool { return largest[i].Bytes > largest[j].Bytes })
	if len(largest) > 20 {
		largest = largest[:20]
	}

	reclaimables := []map[string]any{}
	var aptBytes uint64
	if entries, err := os.ReadDir("/var/cache/apt/archives"); err == nil {
		for _, e := range entries {
			if !e.IsDir() && strings.HasSuffix(e.Name(), ".deb") {
				if fi, err := e.Info(); err == nil {
					aptBytes += uint64(fi.Size())
				}
			}
		}
	}
	if aptBytes > 0 {
		reclaimables = append(reclaimables, map[string]any{
			"key":             "apt_cache",
			"name":            "APT Package Cache",
			"description":     "Cached .deb installer packages from OS updates/installations.",
			"estimated_bytes": aptBytes,
			"human_size":      fmtBytes(aptBytes),
			"command":         "apt-get clean",
			"available":       true,
		})
	}

	var rotatedBytes uint64
	_ = filepath.WalkDir("/var/log", func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return nil
		}
		if strings.HasSuffix(d.Name(), ".gz") || rotatedLogRe.MatchString(d.Name()) {
			if fi, err := d.Info(); err == nil {
				rotatedBytes += uint64(fi.Size())
			}
		}
		return nil
	})
	if rotatedBytes > 0 {
		reclaimables = append(reclaimables, map[string]any{
			"key":             "rotated_logs",
			"name":            "Rotated Log Archives",
			"description":     "Compressed rotated log archives (.gz / .1) in /var/log.",
			"estimated_bytes": rotatedBytes,
			"human_size":      fmtBytes(rotatedBytes),
			"command":         "find /var/log -type f ( -name '*.gz' -o -name '*.[0-9].gz' -o -name '*.[0-9]' ) -delete",
			"available":       true,
		})
	}

	totalReclaim := aptBytes + rotatedBytes
	return map[string]any{
		"ok":         true,
		"mount_path": absMount,
		"partition": map[string]any{
			"mount_point":  absMount,
			"total_bytes":  totalB,
			"used_bytes":   usedB,
			"free_bytes":   freeB,
			"used_percent": usedPct,
			"total_human":  fmtBytes(totalB),
			"used_human":   fmtBytes(usedB),
			"free_human":   fmtBytes(freeB),
		},
		"space_hogs":          hogs,
		"largest_files":       largest,
		"runaway_files":       []any{},
		"ghost_files":         []any{},
		"reclaimables":        reclaimables,
		"total_reclaim_bytes": totalReclaim,
		"total_reclaim_human": fmtBytes(totalReclaim),
	}
}
