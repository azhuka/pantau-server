package security

import (
	"testing"
	"time"
)

func TestParseAuthLineUTCAcceptsSpaceSeparatedUTC(t *testing.T) {
	now := time.Date(2026, 12, 23, 16, 0, 0, 0, time.UTC)
	got, ok := parseAuthLineUTC("2026-12-23 08:40:00", now)
	if !ok {
		t.Fatal("expected space-separated UTC timestamp to parse cleanly")
	}
	want := time.Date(2026, 12, 23, 8, 40, 0, 0, time.UTC)
	if !got.Equal(want) {
		t.Fatalf("expected %v, got %v", want, got)
	}
}
