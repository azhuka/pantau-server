package logs

import (
	"os"
	"path/filepath"
	"testing"
)

func TestTailFileAndUnitRegex(t *testing.T) {
	if !validUnitRe.MatchString("nginx.service") || validUnitRe.MatchString("bad;rm -rf") {
		t.Fatal("unit validation regex failed")
	}
	dir := t.TempDir()
	fp := filepath.Join(dir, "test.log")
	if err := os.WriteFile(fp, []byte("l1\nl2\nl3\nl4\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	out := tailFile(fp, 2)
	if out != "l3\nl4" {
		t.Fatalf("expected 'l3\\nl4', got %q", out)
	}
}
