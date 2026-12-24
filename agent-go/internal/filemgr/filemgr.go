package filemgr

import (
	"context"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
)

// RunLoop long-polls /api/agent/file-requests and executes file operations via pantau-file or native Go.
func RunLoop(client *httpclient.Client) {
	for {
		code, data := client.DoJSON("GET", "/api/agent/file-requests", nil, 25*time.Second)
		if code == 200 && data != nil {
			if reqs, ok := data["requests"].([]any); ok {
				for _, item := range reqs {
					req, ok := item.(map[string]any)
					if !ok {
						continue
					}
					reqID := strVal(req["id"])
					action, _ := req["action"].(string)
					if reqID == "" || action == "" {
						continue
					}
					params, _ := req["params"].(map[string]any)
					res := ExecuteRequest(action, params)
					client.DoJSON("POST", "/api/agent/file-requests/"+reqID+"/result", res, 20*time.Second)
				}
			}
			continue
		}
		if code == 401 || code == 403 {
			time.Sleep(10 * time.Second)
			continue
		}
		if code == 0 {
			time.Sleep(2 * time.Second)
			continue
		}
		time.Sleep(500 * time.Millisecond)
	}
}

// ExecuteRequest validates protected paths and executes a single File Manager RPC action.
func ExecuteRequest(action string, params map[string]any) map[string]any {
	if params == nil {
		params = map[string]any{}
	}
	if hasBlockedPath(params) {
		return map[string]any{"ok": false, "error": "Action denied: protected Pantau agent path."}
	}
	return runFileOp(action, params)
}

func runFileOp(action string, params map[string]any) map[string]any {
	if os.Geteuid() == 0 {
		if _, err := os.Stat(config.PantauFileCmd); err != nil {
			return runNativeFileOp(action, params)
		}
	}
	payload, _ := json.Marshal(map[string]any{"action": action, "params": params})
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()

	var cmd *exec.Cmd
	if os.Geteuid() == 0 {
		cmd = exec.CommandContext(ctx, config.PantauFileCmd)
	} else {
		cmd = exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
	}
	cmd.Stdin = strings.NewReader(string(payload))
	var outBuf, errBuf strings.Builder
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()

	if outStr := strings.TrimSpace(outBuf.String()); outStr != "" {
		var parsed map[string]any
		if json.Unmarshal([]byte(outStr), &parsed) == nil && parsed != nil {
			return parsed
		}
	}
	if errStr := strings.TrimSpace(errBuf.String()); errStr != "" {
		return map[string]any{"ok": false, "error": "[pantau-file error] " + errStr}
	}
	if err != nil {
		return map[string]any{"ok": false, "error": "pantau-file execution failed: " + err.Error()}
	}
	return map[string]any{"ok": false, "error": "pantau-file returned empty response"}
}

func hasBlockedPath(params map[string]any) bool {
	var paths []string
	for _, k := range []string{"path", "old_path", "new_path", "source_path", "destination"} {
		if v := strVal(params[k]); v != "" {
			paths = append(paths, v)
		}
	}
	for _, listKey := range []string{"sources", "paths"} {
		if srcs, ok := params[listKey].([]any); ok {
			for _, s := range srcs {
				if v := strVal(s); v != "" {
					paths = append(paths, v)
				}
			}
		}
	}
	for _, p := range paths {
		if isBlockedPath(p) {
			return true
		}
	}
	return false
}

func resolveRealPath(p string) string {
	absP, err := filepath.Abs(p)
	if err != nil {
		absP = p
	}
	if realP, err := filepath.EvalSymlinks(absP); err == nil {
		return realP
	}
	// Walk up to the nearest existing parent directory to resolve symlinks on new destinations.
	cur := absP
	var tail []string
	for {
		parent := filepath.Dir(cur)
		if parent == cur {
			return absP
		}
		tail = append([]string{filepath.Base(cur)}, tail...)
		if resolved, err := filepath.EvalSymlinks(parent); err == nil {
			parts := append([]string{resolved}, tail...)
			return filepath.Join(parts...)
		}
		cur = parent
	}
}

func isBlockedPath(p string) bool {
	if p == "" {
		return false
	}
	absP, err := filepath.Abs(p)
	if err != nil {
		absP = p
	}
	realP := resolveRealPath(absP)
	for _, cand := range []string{absP, realP} {
		if cand == "/usr/local/sbin" || strings.HasPrefix(cand, "/usr/local/sbin/pantau-") {
			return true
		}
		if cand == "/etc/pantau" || strings.HasPrefix(cand, "/etc/pantau/") {
			return true
		}
		if cand == "/opt/pantau" || strings.HasPrefix(cand, "/opt/pantau/") {
			return true
		}
		if cand == "/etc/systemd/system/agent_pantau.service" || cand == "/etc/sudoers.d/pantau-agent" {
			return true
		}
	}
	return false
}

func strVal(v any) string {
	if v == nil {
		return ""
	}
	if s, ok := v.(string); ok {
		return s
	}
	b, _ := json.Marshal(v)
	return strings.Trim(string(b), `"`)
}
