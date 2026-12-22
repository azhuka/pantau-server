package accounts

import "testing"

func TestParseSystemdUnitsEnrichesMetadataAndStoppedServices(t *testing.T) {
	listOut := `nginx.service loaded active running A high performance web server
● zabbix-agent2.service loaded failed failed Zabbix Agent 2
ghost.service not-found inactive dead ghost.service
systemd-journald.service loaded active running Journal Service`

	unitFiles := `nginx.service enabled enabled
zabbix-agent2.service enabled enabled
proftpd.service disabled disabled
getty@.service enabled enabled`

	showOut := `Id=nginx.service
MemoryCurrent=18874368
NRestarts=0

Id=zabbix-agent2.service
MemoryCurrent=[not set]
NRestarts=3`

	bootMap := parseUnitFilesOutput(unitFiles)
	units := parseSystemdUnits(listOut, bootMap, showOut)

	if len(units) != 4 {
		t.Fatalf("expected 4 units (failed + running + stopped unit-file, skipping ghost & template), got %d: %+v", len(units), units)
	}
	if units[0].Name != "zabbix-agent2" || units[0].Active != "failed" || units[0].Boot != "enabled" || units[0].NRestarts != 3 {
		t.Fatalf("expected failed unit ranked first with metadata, got %+v", units[0])
	}
	byName := map[string]SystemdUnitInfo{}
	for _, u := range units {
		byName[u.Name] = u
	}
	if byName["nginx"].Memory != "18.0 MB" || byName["nginx"].Description != "A high performance web server" {
		t.Fatalf("unexpected nginx unit metadata: %+v", byName["nginx"])
	}
	if byName["proftpd"].Active != "inactive" || byName["proftpd"].Boot != "disabled" {
		t.Fatalf("expected disabled stopped unit from unit-files, got %+v", byName["proftpd"])
	}
}
