package fim

import (
	"os"
	"path/filepath"
	"testing"
)

func TestInspectTargetAndVolatility(t *testing.T) {
	if !isVolatileFIMFile("nginx/access.log", "access.log") {
		t.Error("expected .log file to be volatile")
	}
	if isVolatileFIMFile("etc/ssh/sshd_config", "sshd_config") {
		t.Error("expected sshd_config not to be volatile")
	}

	dir := t.TempDir()
	fp := filepath.Join(dir, "sample.conf")
	if err := os.WriteFile(fp, []byte("hello-fim"), 0o644); err != nil {
		t.Fatal(err)
	}
	info := inspectTarget(fp, "single_file", nil)
	if !info.Exists || info.IsDir || info.Size != 9 || len(info.SHA256) != 64 {
		t.Fatalf("unexpected inspectTarget result: %+v", info)
	}
}
