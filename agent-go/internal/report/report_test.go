package report

import "testing"

func TestBuildIncludesUnitsAndAccountsOnEveryTick(t *testing.T) {
	p := Build(false, false)
	if p.Hostname == "" || p.AgentVersion == "" {
		t.Fatal("expected hostname and agent_version")
	}
	if p.Accounts == nil {
		t.Fatal("expected accounts to be included on every report cycle")
	}
	if p.Units == nil {
		t.Fatal("expected units to be included on every report cycle")
	}
	for _, u := range p.Units {
		if u.Name == "" || u.Active == "" {
			t.Fatalf("expected non-empty name and active state for unit %+v", u)
		}
	}
}
