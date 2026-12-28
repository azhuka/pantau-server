package fim

import (
	"os"
	"path/filepath"
	"strings"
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

func TestDescribeChangesDirectoryAndFile(t *testing.T) {
	prevDir := map[string]any{
		"size":        float64(100),
		"permissions": "0755",
		"owner_group": "www-data:www-data",
		"files": map[string]any{
			"index.php": map[string]any{"sha256": "11111111aaaaaaaa"},
			"old.php":   map[string]any{"sha256": "22222222bbbbbbbb"},
		},
	}
	curDir := targetInfo{
		IsDir:       true,
		Size:        250,
		Permissions: "0755",
		OwnerGroup:  "www-data:www-data",
		Files: map[string]fileMeta{
			"index.php": {SHA256: "99999999cccccccc"},
			"new.php":   {SHA256: "33333333dddddddd"},
		},
	}
	gotDir := describeChanges(prevDir, curDir)
	for _, want := range []string{"Modified: index.php", "Added: new.php", "Deleted: old.php", "Size 100 B -> 250 B"} {
		if !strings.Contains(gotDir, want) {
			t.Errorf("expected %q in directory diff %q", want, gotDir)
		}
	}

	prevFile := map[string]any{
		"sha256":      "aaaabbbb11112222",
		"size":        float64(10),
		"permissions": "0644",
		"owner_group": "root:root",
	}
	curFile := targetInfo{
		IsDir:       false,
		SHA256:      "ccccdddd33334444",
		Size:        42,
		Permissions: "0600",
		OwnerGroup:  "www-data:www-data",
	}
	gotFile := describeChanges(prevFile, curFile)
	for _, want := range []string{"Size 10 B -> 42 B", "SHA256 aaaabbbb -> ccccdddd", "Permissions 0644 -> 0600", "Owner root:root -> www-data:www-data"} {
		if !strings.Contains(gotFile, want) {
			t.Errorf("expected %q in file diff %q", want, gotFile)
		}
	}
}

func TestInspectTargetDirShallowAndVirtualFSBlock(t *testing.T) {
	if info := inspectTarget("/proc", "dir_shallow", nil); info.Exists {
		t.Fatalf("expected /proc to be blocked from FIM inspection, got %+v", info)
	}
	if info := inspectTarget("/sys/kernel", "single_file", nil); info.Exists {
		t.Fatalf("expected /sys/kernel to be blocked from FIM inspection, got %+v", info)
	}

	root := t.TempDir()
	sub := filepath.Join(root, "nested")
	if err := os.MkdirAll(sub, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "top.conf"), []byte("top"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(sub, "deep.conf"), []byte("deep"), 0o644); err != nil {
		t.Fatal(err)
	}

	shallow := inspectTarget(root, "dir_shallow", nil)
	if !shallow.Exists || !shallow.IsDir {
		t.Fatalf("expected shallow dir to exist: %+v", shallow)
	}
	if shallow.FileCount != 1 {
		t.Fatalf("expected dir_shallow to index only 1 top-level file, got %d (%v)", shallow.FileCount, shallow.Files)
	}
	if _, ok := shallow.Files["nested/deep.conf"]; ok {
		t.Fatalf("dir_shallow must not recurse into nested/deep.conf")
	}

	deep := inspectTarget(root, "dir_recursive", nil)
	if deep.FileCount != 2 {
		t.Fatalf("expected recursive scope to index 2 files, got %d", deep.FileCount)
	}
}
