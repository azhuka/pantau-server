package packages

import (
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestNeedsIndexRefresh(t *testing.T) {
	now := time.Date(2026, 12, 21, 14, 0, 0, 0, time.UTC)
	maxAge := 6 * time.Hour

	if !NeedsIndexRefresh(time.Time{}, now, maxAge) {
		t.Fatal("expected zero lastUpdate to require refresh")
	}
	if NeedsIndexRefresh(now.Add(-5*time.Hour), now, maxAge) {
		t.Fatal("expected 5h-old index not to require refresh")
	}
	if !NeedsIndexRefresh(now.Add(-6*time.Hour), now, maxAge) {
		t.Fatal("expected 6h-old index to require refresh")
	}
}

func TestLastAptUpdateTimeIgnoresLockAndPartial(t *testing.T) {
	dir := t.TempDir()
	pkgFile := filepath.Join(dir, "archive_InRelease")
	lockFile := filepath.Join(dir, "lock")
	if err := os.WriteFile(pkgFile, []byte("ok"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(lockFile, []byte(""), 0o644); err != nil {
		t.Fatal(err)
	}
	oldTime := time.Date(2026, 12, 20, 10, 0, 0, 0, time.UTC)
	newTime := time.Date(2026, 12, 21, 12, 0, 0, 0, time.UTC)
	_ = os.Chtimes(pkgFile, oldTime, oldTime)
	_ = os.Chtimes(lockFile, newTime, newTime)

	got := lastAptUpdateTimeFromDirs([]string{dir})
	if !got.Equal(oldTime) {
		t.Fatalf("expected %v (ignoring lock), got %v", oldTime, got)
	}
}

func TestParseAptUpgradableLine(t *testing.T) {
	pkg, ok := parseAptUpgradableLine("bind9-libs/noble-updates,noble-security 1:9.18.39-0ubuntu0.24.04.9 amd64 [upgradable from: 1:9.18.39-0ubuntu0.24.04.8]")
	if !ok {
		t.Fatal("expected upgradable line to parse")
	}
	if pkg.Name != "bind9-libs" || pkg.Version != "1:9.18.39-0ubuntu0.24.04.9" || pkg.CurrentVersion != "1:9.18.39-0ubuntu0.24.04.8" {
		t.Fatalf("unexpected parsed package: %+v", pkg)
	}
}
