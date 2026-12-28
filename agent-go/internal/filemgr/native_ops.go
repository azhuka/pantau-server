package filemgr

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"
)

const (
	maxTextBytes     = 2 * 1024 * 1024
	maxDownloadBytes = 25 * 1024 * 1024
)

func runNativeFileOp(action string, params map[string]any) map[string]any {
	p := strVal(params["path"])
	switch action {
	case "ls":
		return nativeLS(p)
	case "cat":
		return nativeCat(p)
	case "write":
		return nativeWrite(p, strVal(params["content"]))
	case "mkdir":
		if err := os.MkdirAll(p, 0o755); err != nil {
			return errRes(err.Error())
		}
		return map[string]any{"ok": true, "path": p}
	case "touch":
		f, err := os.OpenFile(p, os.O_CREATE|os.O_WRONLY, 0o644)
		if err != nil {
			return errRes(err.Error())
		}
		_ = f.Close()
		return map[string]any{"ok": true, "path": p}
	case "rm":
		if p == "" || p == "/" {
			return errRes("Refusing to delete root path")
		}
		if err := os.RemoveAll(p); err != nil {
			return errRes(err.Error())
		}
		return map[string]any{"ok": true, "path": p}
	case "rename":
		oldP, newP := strVal(params["old_path"]), strVal(params["new_path"])
		if err := os.Rename(oldP, newP); err != nil {
			return errRes(err.Error())
		}
		return map[string]any{"ok": true}
	case "chmod":
		m, err := strconv.ParseUint(strVal(params["mode"]), 8, 32)
		if err != nil {
			return errRes("Invalid mode")
		}
		if err := os.Chmod(p, os.FileMode(m)); err != nil {
			return errRes(err.Error())
		}
		return map[string]any{"ok": true}
	case "chown":
		return nativeChown(p, strVal(params["owner"]), strVal(params["group"]))
	case "hash":
		return nativeHash(p)
	case "read_binary":
		return nativeReadBinary(p)
	case "write_binary":
		return nativeWriteBinary(p, strVal(params["data_b64"]))
	case "copy":
		return nativeCopyMove(extractList(params["sources"]), strVal(params["destination"]), false)
	case "move":
		return nativeCopyMove(extractList(params["sources"]), strVal(params["destination"]), true)
	case "duplicate":
		return nativeDuplicate(strVal(params["source_path"]), strVal(params["target_name"]))
	case "batch_rm":
		return nativeBatchRm(extractList(params["paths"]))
	case "batch_chmod":
		return nativeBatchChmod(extractList(params["paths"]), strVal(params["mode"]))
	case "tail":
		lines := intVal(params["lines"], 200)
		return nativeTail(p, lines)
	case "truncate_log":
		return nativeTruncateLog(p)
	case "storage_triage":
		mp := strVal(params["mount_path"])
		if mp == "" {
			mp = "/"
		}
		return runStorageTriage(mp)
	case "storage_reclaim":
		return nativeStorageReclaim(strVal(params["target"]))
	case "test_webserver_config":
		return nativeTestWebserver(strVal(params["webserver"]))
	case "reload_webserver":
		return nativeReloadWebserver(strVal(params["webserver"]), strVal(params["action"]))
	case "scan_vhosts":
		return nativeScanVhosts()
	default:
		return errRes("Unsupported file operation: " + action)
	}
}

func errRes(msg string) map[string]any {
	return map[string]any{"ok": false, "error": msg}
}

func nativeLS(p string) map[string]any {
	if p == "" {
		p = "/"
	}
	entries, err := os.ReadDir(p)
	if err != nil {
		return errRes(err.Error())
	}
	items := make([]map[string]any, 0, len(entries))
	for _, e := range entries {
		fi, err := e.Info()
		if err != nil {
			continue
		}
		items = append(items, map[string]any{
			"name":   e.Name(),
			"path":   filepath.Join(p, e.Name()),
			"is_dir": e.IsDir(),
			"size":   fi.Size(),
			"mode":   fmt.Sprintf("%04o", fi.Mode().Perm()),
			"mtime":  fi.ModTime().Unix(),
		})
	}
	sort.Slice(items, func(i, j int) bool {
		di, _ := items[i]["is_dir"].(bool)
		dj, _ := items[j]["is_dir"].(bool)
		if di != dj {
			return di
		}
		ni, _ := items[i]["name"].(string)
		nj, _ := items[j]["name"].(string)
		return ni < nj
	})
	return map[string]any{"ok": true, "path": p, "entries": items}
}

func nativeCat(p string) map[string]any {
	f, err := os.Open(p)
	if err != nil {
		return errRes(err.Error())
	}
	defer f.Close()
	b, err := io.ReadAll(io.LimitReader(f, maxTextBytes))
	if err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": p, "content": string(b)}
}

func nativeWrite(p, content string) map[string]any {
	if err := os.WriteFile(p, []byte(content), 0o644); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": p}
}

func nativeChown(p, owner, group string) map[string]any {
	uid, gid := -1, -1
	if owner != "" {
		if u, err := user.Lookup(owner); err == nil {
			uid, _ = strconv.Atoi(u.Uid)
		} else if n, err := strconv.Atoi(owner); err == nil {
			uid = n
		}
	}
	if group != "" {
		if g, err := user.LookupGroup(group); err == nil {
			gid, _ = strconv.Atoi(g.Gid)
		} else if n, err := strconv.Atoi(group); err == nil {
			gid = n
		}
	}
	if err := os.Chown(p, uid, gid); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true}
}

func nativeHash(p string) map[string]any {
	f, err := os.Open(p)
	if err != nil {
		return errRes(err.Error())
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": p, "sha256": hex.EncodeToString(h.Sum(nil))}
}

func nativeReadBinary(p string) map[string]any {
	fi, err := os.Stat(p)
	if err != nil {
		return errRes(err.Error())
	}
	if fi.Size() > maxDownloadBytes {
		return errRes("File exceeds 25 MB download limit")
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return errRes(err.Error())
	}
	return map[string]any{
		"ok":       true,
		"path":     p,
		"filename": filepath.Base(p),
		"size":     len(b),
		"data_b64": base64.StdEncoding.EncodeToString(b),
	}
}

func nativeWriteBinary(p, dataB64 string) map[string]any {
	raw, err := base64.StdEncoding.DecodeString(dataB64)
	if err != nil {
		return errRes("Invalid base64 payload")
	}
	if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
		return errRes(err.Error())
	}
	if err := os.WriteFile(p, raw, 0o644); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": p, "size": len(raw)}
}

func nativeCopyMove(sources []string, dest string, isMove bool) map[string]any {
	if len(sources) == 0 || dest == "" {
		return errRes("sources and destination are required")
	}
	for _, src := range sources {
		target := filepath.Join(dest, filepath.Base(src))
		if isMove {
			if err := os.Rename(src, target); err == nil {
				continue
			}
		}
		if err := copyRecursive(src, target); err != nil {
			return errRes(err.Error())
		}
		if isMove {
			_ = os.RemoveAll(src)
		}
	}
	return map[string]any{"ok": true}
}

func copyRecursive(src, dst string) error {
	fi, err := os.Lstat(src)
	if err != nil {
		return err
	}
	if fi.Mode()&os.ModeSymlink != 0 {
		return fmt.Errorf("refusing to follow symlink during copy: %s", src)
	}
	if fi.IsDir() {
		if err := os.MkdirAll(dst, fi.Mode().Perm()); err != nil {
			return err
		}
		entries, err := os.ReadDir(src)
		if err != nil {
			return err
		}
		for _, e := range entries {
			if err := copyRecursive(filepath.Join(src, e.Name()), filepath.Join(dst, e.Name())); err != nil {
				return err
			}
		}
		return nil
	}
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(dst, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, fi.Mode().Perm())
	if err != nil {
		return err
	}
	defer out.Close()
	_, err = io.Copy(out, in)
	return err
}

func nativeDuplicate(src, targetName string) map[string]any {
	if src == "" {
		return errRes("source_path is required")
	}
	if targetName == "" {
		targetName = filepath.Base(src) + ".copy"
	} else {
		targetName = filepath.Base(targetName)
	}
	if targetName == "." || targetName == ".." || targetName == "" {
		return errRes("Invalid target name")
	}
	dst := filepath.Join(filepath.Dir(src), targetName)
	if err := copyRecursive(src, dst); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": dst}
}

func nativeBatchRm(paths []string) map[string]any {
	for _, p := range paths {
		if p == "" || p == "/" {
			continue
		}
		if err := os.RemoveAll(p); err != nil {
			return errRes(err.Error())
		}
	}
	return map[string]any{"ok": true}
}

func nativeBatchChmod(paths []string, modeStr string) map[string]any {
	m, err := strconv.ParseUint(modeStr, 8, 32)
	if err != nil {
		return errRes("Invalid mode")
	}
	for _, p := range paths {
		if err := os.Chmod(p, os.FileMode(m)); err != nil {
			return errRes(err.Error())
		}
	}
	return map[string]any{"ok": true}
}

func nativeTail(p string, lines int) map[string]any {
	if lines <= 0 {
		lines = 200
	}
	f, err := os.Open(p)
	if err != nil {
		return errRes(err.Error())
	}
	defer f.Close()
	fi, err := f.Stat()
	if err != nil {
		return errRes(err.Error())
	}
	size := fi.Size()
	chunk := int64(lines * 512)
	if chunk < 65536 {
		chunk = 65536
	}
	if chunk > maxTextBytes {
		chunk = maxTextBytes
	}
	if chunk > size {
		chunk = size
	}
	if size > chunk {
		_, _ = f.Seek(size-chunk, io.SeekStart)
	}
	b, err := io.ReadAll(io.LimitReader(f, chunk))
	if err != nil {
		return errRes(err.Error())
	}
	all := strings.Split(strings.TrimRight(string(b), "\r\n"), "\n")
	if len(all) > lines {
		all = all[len(all)-lines:]
	}
	return map[string]any{"ok": true, "content": strings.Join(all, "\n")}
}

func nativeTruncateLog(p string) map[string]any {
	cleanP := filepath.Clean(p)
	if cleanP == "" || !strings.HasPrefix(cleanP, "/var/log/") {
		return errRes("Only /var/log/* files can be truncated")
	}
	realP, err := filepath.EvalSymlinks(cleanP)
	if err != nil {
		return errRes(err.Error())
	}
	if !strings.HasPrefix(realP, "/var/log/") {
		return errRes("Symlink target outside /var/log/ cannot be truncated")
	}
	if err := os.Truncate(realP, 0); err != nil {
		return errRes(err.Error())
	}
	return map[string]any{"ok": true, "path": realP}
}

func nativeStorageReclaim(target string) map[string]any {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	switch target {
	case "journal", "journal_vacuum":
		out, err := exec.CommandContext(ctx, "journalctl", "--vacuum-size=200M").CombinedOutput()
		if err != nil {
			return errRes(string(out))
		}
		return map[string]any{"ok": true, "output": string(out)}
	case "apt_cache":
		out, err := exec.CommandContext(ctx, "apt-get", "clean").CombinedOutput()
		if err != nil {
			return errRes(string(out))
		}
		return map[string]any{"ok": true, "output": "APT cache cleaned"}
	case "rotated_logs":
		_ = exec.CommandContext(ctx, "find", "/var/log", "-type", "f", "(", "-name", "*.gz", "-o", "-name", "*.[0-9].gz", "-o", "-name", "*.[0-9]", ")", "-delete").Run()
		return map[string]any{"ok": true, "output": "Rotated log archives removed"}
	default:
		return errRes("Unknown reclaim target: " + target)
	}
}

func nativeTestWebserver(ws string) map[string]any {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if ws == "" || ws == "nginx" {
		if _, err := exec.LookPath("nginx"); err == nil {
			out, err := exec.CommandContext(ctx, "nginx", "-t").CombinedOutput()
			return map[string]any{"ok": err == nil, "output": string(out)}
		}
	}
	if ws == "" || ws == "apache2" || ws == "httpd" {
		for _, bin := range []string{"apachectl", "apache2ctl", "httpd"} {
			if _, err := exec.LookPath(bin); err == nil {
				out, err := exec.CommandContext(ctx, bin, "-t").CombinedOutput()
				return map[string]any{"ok": err == nil, "output": string(out)}
			}
		}
	}
	return errRes("No supported web server found")
}

var allowedWebservers = map[string]bool{
	"nginx": true, "apache2": true, "httpd": true,
	"caddy": true, "openresty": true, "lsws": true, "lshttpd": true,
}

func nativeReloadWebserver(ws, act string) map[string]any {
	if act != "restart" {
		act = "reload"
	}
	if ws == "" {
		ws = "nginx"
	}
	ws = strings.TrimSuffix(strings.TrimSpace(ws), ".service")
	if !allowedWebservers[ws] {
		return errRes("Unsupported web server unit: " + ws)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "systemctl", act, ws).CombinedOutput()
	return map[string]any{"ok": err == nil, "output": string(out)}
}

func nativeScanVhosts() map[string]any {
	vhosts := []map[string]any{}
	for _, dir := range []string{"/etc/nginx/sites-enabled", "/etc/nginx/conf.d", "/etc/apache2/sites-enabled"} {
		entries, err := os.ReadDir(dir)
		if err != nil {
			continue
		}
		for _, e := range entries {
			if !e.IsDir() {
				vhosts = append(vhosts, map[string]any{
					"name": e.Name(),
					"path": filepath.Join(dir, e.Name()),
				})
			}
		}
	}
	return map[string]any{"ok": true, "vhosts": vhosts}
}

func extractList(v any) []string {
	arr, ok := v.([]any)
	if !ok {
		return nil
	}
	out := make([]string, 0, len(arr))
	for _, item := range arr {
		if s := strVal(item); s != "" {
			out = append(out, s)
		}
	}
	return out
}

func intVal(v any, def int) int {
	switch n := v.(type) {
	case float64:
		return int(n)
	case int:
		return n
	case string:
		if x, err := strconv.Atoi(n); err == nil {
			return x
		}
	}
	return def
}
