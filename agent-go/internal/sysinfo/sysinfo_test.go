package sysinfo

import "testing"

func TestCollectSystemBasic(t *testing.T) {
	sys := CollectSystem()
	if sys.MemTotal == 0 {
		t.Fatal("expected non-zero MemTotal on Linux")
	}
	if sys.Procs <= 0 {
		t.Fatal("expected positive process count")
	}
	if sys.Uptime == nil || *sys.Uptime <= 0 {
		t.Fatal("expected positive uptime")
	}
	if len(sys.Disks) == 0 {
		t.Fatal("expected at least one mounted disk")
	}
}

func TestCollectHardwareSpecs(t *testing.T) {
	specs := CollectHardwareSpecs()
	if specs.CPU.Cores <= 0 {
		t.Fatalf("expected positive CPU cores, got %d", specs.CPU.Cores)
	}
	if specs.OS.Hostname == "" {
		t.Fatal("expected non-empty hostname")
	}
}
