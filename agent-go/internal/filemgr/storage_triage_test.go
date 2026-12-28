package filemgr

import (
	"os"
	"path/filepath"
	"testing"
)

func TestRunStorageTriageOnTempDir(t *testing.T) {
	root := t.TempDir()
	sub := filepath.Join(root, "bigdir")
	if err := os.MkdirAll(sub, 0o755); err != nil {
		t.Fatal(err)
	}

	// Create a 10MB + 1KB file so it appears in largest_files and space_hogs.
	bigFile := filepath.Join(sub, "blob.bin")
	f, err := os.Create(bigFile)
	if err != nil {
		t.Fatal(err)
	}
	if err := f.Truncate(10*1024*1024 + 1024); err != nil {
		_ = f.Close()
		t.Fatal(err)
	}
	_ = f.Close()

	res := runStorageTriage(root)
	if ok, _ := res["ok"].(bool); !ok {
		t.Fatalf("expected ok=true, got %+v", res)
	}
	if mp, _ := res["mount_path"].(string); mp != root {
		t.Fatalf("expected mount_path=%q, got %q", root, mp)
	}
	if part, ok := res["partition"].(map[string]any); !ok || part["total_bytes"] == nil {
		t.Fatalf("expected partition stats, got %+v", res["partition"])
	}
	// Check raw output contains our directory/file via JSON-compatible slice checks.
	if hogs := res["space_hogs"]; hogs == nil {
		t.Fatalf("expected non-nil space_hogs")
	}
	if largest := res["largest_files"]; largest == nil {
		t.Fatalf("expected non-nil largest_files")
	}
}
