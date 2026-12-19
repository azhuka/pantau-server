package services

import "testing"

func TestParseSSListeningOutput(t *testing.T) {
	sample := `State      Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess
LISTEN     0      128          0.0.0.0:22          0.0.0.0:*    users:(("sshd",pid=101,fd=3))
LISTEN     0      511          0.0.0.0:80          0.0.0.0:*    users:(("nginx",pid=202,fd=6))
LISTEN     0      128        127.0.0.1:45123       0.0.0.0:*    users:(("unknown-ephem",pid=999,fd=4))`

	svcs := parseSSListeningOutput(
		sample,
		func(pid int) string {
			if pid == 101 {
				return "ssh"
			}
			return ""
		},
		func(int) string { return "" },
		func(string, int) bool { return false },
	)

	if len(svcs) != 2 {
		t.Fatalf("expected 2 services (ephemeral filtered), got %d: %+v", len(svcs), svcs)
	}
	if svcs[0].Port != 22 || svcs[0].ServiceName != "sshd" || svcs[0].BindAddress != "0.0.0.0" {
		t.Fatalf("unexpected svc[0]: %+v", svcs[0])
	}
	if svcs[1].Port != 80 || svcs[1].ServiceName != "nginx" {
		t.Fatalf("unexpected svc[1]: %+v", svcs[1])
	}
}

func TestConnectHostNormalization(t *testing.T) {
	cases := map[string]string{
		"":              "127.0.0.1",
		"0.0.0.0":       "127.0.0.1",
		"[::]":          "127.0.0.1",
		"[::1]":         "::1",
		"127.0.0.53%lo": "127.0.0.53",
	}
	for in, want := range cases {
		if got := connectHost(in); got != want {
			t.Errorf("connectHost(%q) = %q, want %q", in, got, want)
		}
	}
}
