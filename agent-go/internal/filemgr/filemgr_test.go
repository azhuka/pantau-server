package filemgr

import (
	"encoding/base64"
	"path/filepath"
	"testing"
)

func TestBlockedPathsAndNativeFileOps(t *testing.T) {
	if !isBlockedPath("/etc/pantau/config.json") {
		t.Error("expected /etc/pantau/config.json to be blocked")
	}
	if !isBlockedPath("/usr/local/sbin/pantau-restart") {
		t.Error("expected /usr/local/sbin/pantau-restart to be blocked")
	}
	if isBlockedPath("/var/log/syslog") {
		t.Error("expected /var/log/syslog not to be blocked")
	}

	dir := t.TempDir()
	fp := filepath.Join(dir, "hello.txt")
	if res := runNativeFileOp("write", map[string]any{"path": fp, "content": "abc"}); res["ok"] != true {
		t.Fatalf("write failed: %v", res)
	}
	if res := runNativeFileOp("hash", map[string]any{"path": fp}); res["ok"] != true || len(res["sha256"].(string)) != 64 {
		t.Fatalf("hash failed: %v", res)
	}
	binPath := filepath.Join(dir, "bin.dat")
	b64 := base64.StdEncoding.EncodeToString([]byte{1, 2, 3, 4})
	if res := runNativeFileOp("write_binary", map[string]any{"path": binPath, "data_b64": b64}); res["ok"] != true {
		t.Fatalf("write_binary failed: %v", res)
	}
	if res := runNativeFileOp("read_binary", map[string]any{"path": binPath}); res["ok"] != true || res["data_b64"] != b64 {
		t.Fatalf("read_binary failed: %v", res)
	}
}
