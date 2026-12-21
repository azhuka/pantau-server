package packages

import (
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
