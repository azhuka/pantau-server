package security

import (
	"testing"
	"time"
)

func TestParseAuthLineUTCAndCollectSecurity(t *testing.T) {
	now := time.Date(2026, 12, 19, 10, 0, 0, 0, time.UTC)
	dt, ok := parseAuthLineUTC("2026-12-19T09:55:00Z sshd[123]: Failed password for root from 1.2.3.4", now)
	if !ok || dt.Hour() != 9 || dt.Minute() != 55 {
		t.Fatalf("unexpected ISO parse: ok=%v dt=%v", ok, dt)
	}

	dt2, ok2 := parseAuthLineUTC("Dec 19 09:50:00 host sshd[123]: Invalid user test", now)
	if !ok2 || dt2.Minute() != 50 {
		t.Fatalf("unexpected syslog parse: ok=%v dt=%v", ok2, dt2)
	}

	sec := CollectSecurity()
	if sec.PermitRootLogin == "" {
		t.Fatal("expected non-empty PermitRootLogin")
	}
}
