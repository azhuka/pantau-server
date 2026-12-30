package security

import (
	"os"
	"path/filepath"
	"testing"
)

func TestClassifyPHPContent(t *testing.T) {
	risk, pat, _, _ := classifyPHPContent("/home/dprd/public_html/uploads/wp-srk.php", "<?php $APP_TITLE = 'aasasasa';")
	if risk != "high" || pat == "" {
		t.Fatalf("expected high risk for wp-srk, got %s (%s)", risk, pat)
	}

	risk2, _, _, _ := classifyPHPContent("/var/www/app/index.php", "<?php eval(base64_decode($_POST['x'])); ?>")
	if risk2 != "high" {
		t.Fatalf("expected high risk for eval(base64_decode), got %s", risk2)
	}

	risk3, _, _, _ := classifyPHPContent("/var/www/wp-content/uploads/2026/shell.php", "<?php echo 'hi'; ?>")
	if risk3 != "medium" {
		t.Fatalf("expected medium risk for php in uploads, got %s", risk3)
	}

	risk4, _, _, _ := classifyPHPContent("/var/www/wp-includes/version.php", "<?php $wp_version = '6.7'; ?>")
	if risk4 != "" {
		t.Fatalf("did not expect clean wp file to be flagged, got %s", risk4)
	}
}

func TestRunWebshellScanOnTempDir(t *testing.T) {
	dir := t.TempDir()
	cleanFile := filepath.Join(dir, "index.php")
	badFile := filepath.Join(dir, "evil.php")
	_ = os.WriteFile(cleanFile, []byte("<?php echo 'hello'; ?>"), 0644)
	_ = os.WriteFile(badFile, []byte("<?php system($_GET['cmd']); ?>"), 0644)

	rep := RunWebshellScan([]string{dir})
	if rep.ScannedFiles != 2 {
		t.Fatalf("expected 2 scanned files, got %d", rep.ScannedFiles)
	}
	if len(rep.Findings) != 1 || rep.Findings[0].FilePath != badFile {
		t.Fatalf("unexpected findings: %+v", rep.Findings)
	}
}

func TestExtractWebrootsFromConfig(t *testing.T) {
	nginxCfg := `
server {
    listen 80;
    # root /var/www/ignored;
    root /opt/myapp/public;
}
`
	apacheCfg := `
<VirtualHost *:80>
    DocumentRoot "/srv/portal/web"
</VirtualHost>
`
	olsCfg := `
docRoot                   $VH_ROOT/public_html
`
	gotNginx := extractWebrootsFromConfig(nginxCfg, "")
	if len(gotNginx) != 1 || gotNginx[0] != "/opt/myapp/public" {
		t.Fatalf("unexpected nginx roots: %+v", gotNginx)
	}
	gotApache := extractWebrootsFromConfig(apacheCfg, "")
	if len(gotApache) != 1 || gotApache[0] != "/srv/portal/web" {
		t.Fatalf("unexpected apache roots: %+v", gotApache)
	}
	gotOLS := extractWebrootsFromConfig(olsCfg, "/home/example.com")
	if len(gotOLS) != 1 || gotOLS[0] != "/home/example.com/public_html" {
		t.Fatalf("unexpected OLS roots: %+v", gotOLS)
	}
}
