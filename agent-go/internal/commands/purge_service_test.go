package commands

import "testing"

func TestNormalizePurgeUnit(t *testing.T) {
	cases := []struct {
		in   string
		want string
		ok   bool
	}{
		{"nginx", "nginx", true},
		{"nginx.service", "nginx", true},
		{"  redis-server.service ", "redis-server", true},
		{"../etc/passwd", "", false},
		{"foo/bar", "", false},
		{"", "", false},
		{"bad;name", "", false},
	}
	for _, tc := range cases {
		got, ok := normalizePurgeUnit(tc.in)
		if ok != tc.ok || got != tc.want {
			t.Fatalf("normalizePurgeUnit(%q) = (%q, %v), want (%q, %v)", tc.in, got, ok, tc.want, tc.ok)
		}
	}
}

func TestIsProtectedPurgeService(t *testing.T) {
	for _, s := range []string{"sshd", "ssh.service", "pantau-agent", "agent_pantau", "pantau-server", "systemd-resolved", "dbus", "NetworkManager"} {
		if !isProtectedPurgeService(s) {
			t.Fatalf("expected %q to be protected", s)
		}
	}
	for _, s := range []string{"nginx", "apache2", "redis-server", "my-custom-app"} {
		if isProtectedPurgeService(s) {
			t.Fatalf("expected %q NOT to be protected", s)
		}
	}
}

func TestParseDpkgOwner(t *testing.T) {
	if got := parseDpkgOwner("nginx-core: /lib/systemd/system/nginx.service\n"); got != "nginx-core" {
		t.Fatalf("got %q, want nginx-core", got)
	}
	if got := parseDpkgOwner("dpkg-query: no path found matching pattern /etc/systemd/system/custom.service"); got != "" {
		t.Fatalf("expected empty owner for non-package unit, got %q", got)
	}
}

func TestUnitPathVariants(t *testing.T) {
	v1 := unitPathVariants("/usr/lib/systemd/system/zabbix-agent2.service")
	if len(v1) != 2 || v1[1] != "/lib/systemd/system/zabbix-agent2.service" {
		t.Fatalf("unexpected variants for /usr/lib path: %v", v1)
	}
	v2 := unitPathVariants("/lib/systemd/system/nginx.service")
	if len(v2) != 2 || v2[1] != "/usr/lib/systemd/system/nginx.service" {
		t.Fatalf("unexpected variants for /lib path: %v", v2)
	}
}
