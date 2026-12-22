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

func TestParseListeningPortsDeduplicatesReusePortWorkers(t *testing.T) {
	sample := `Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process
udp UNCONN 0 0 0.0.0.0:443 0.0.0.0:* users:(("nginx",pid=100,fd=10))
udp UNCONN 0 0 0.0.0.0:443 0.0.0.0:* users:(("nginx",pid=100,fd=11))
udp UNCONN 0 0 0.0.0.0:443 0.0.0.0:* users:(("nginx",pid=101,fd=12))
tcp LISTEN 0 511 0.0.0.0:443 0.0.0.0:* users:(("nginx",pid=100,fd=13))
tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=200,fd=3))`
	ports := parseListeningPorts(sample)
	if len(ports) != 3 {
		t.Fatalf("expected 3 unique listening ports, got %d: %+v", len(ports), ports)
	}

	v6 := `Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process
tcp LISTEN 0 128 [::1]:8400 [::]:* users:(("uvicorn",pid=300,fd=5))
tcp LISTEN 0 128 [::1%lo]:53 [::]:* users:(("systemd-resolve",pid=301,fd=6))`
	v6Ports := parseListeningPorts(v6)
	for _, p := range v6Ports {
		if !p.IsLoopback || p.IsPublic {
			t.Fatalf("expected IPv6 loopback %s to be IsLoopback=true IsPublic=false, got %+v", p.IP, p)
		}
	}
}
