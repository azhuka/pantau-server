package commands

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"

	"golang.org/x/sys/unix"

	"pantau-agent/internal/config"
	"pantau-agent/internal/fim"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/security"
	"pantau-agent/internal/sysinfo"
)

var (
	cmdMu            sync.Mutex
	validProcessRe   = regexp.MustCompile(`^[a-zA-Z0-9@_][a-zA-Z0-9@._:\-]{0,63}$`)
	allowedSystemctl = map[string]bool{
		"restart": true, "start": true, "stop": true,
		"reload": true, "enable": true, "disable": true,
	}
)

// Result matches command execution result sent to `/api/commands/{id}/result`.
type Result struct {
	OK       bool                   `json:"-"`
	Output   string                 `json:"-"`
	Firewall *security.FirewallInfo `json:"firewall,omitempty"`
}

// PollAndExecute fetches pending commands, executes them sequentially, and reports results.
func PollAndExecute(client *httpclient.Client) bool {
	cmdMu.Lock()
	defer cmdMu.Unlock()

	code, data := client.DoJSON("GET", "/api/commands", nil, 10*time.Second)
	if code != 200 || data == nil {
		return false
	}
	rawCmds, _ := data["commands"].([]any)
	if len(rawCmds) == 0 {
		return false
	}

	executed := false
	for _, item := range rawCmds {
		cmdMap, ok := item.(map[string]any)
		if !ok {
			continue
		}
		cmdID := asInt(cmdMap["id"])
		action, _ := cmdMap["action"].(string)
		if action == "" {
			action = "restart"
		}
		fmt.Printf("[CMD] Executing '%s' (id=%d)\n", action, cmdID)
		client.DoJSON("POST", fmt.Sprintf("/api/commands/%d/status", cmdID), map[string]any{"status": "executing"}, 10*time.Second)

		res := execute(client, cmdMap)
		fmt.Printf("[CMD] Result: %s\n", res.Output)

		status := "failed"
		if res.OK {
			status = "success"
		}
		maxOut := 2000
		if action == "purge_service" || action == "purge_service_preview" {
			maxOut = 16384
		}
		out := res.Output
		if len(out) > maxOut {
			out = out[:maxOut]
		}
		payload := map[string]any{"status": status, "result": out}
		if res.Firewall != nil {
			payload["firewall"] = res.Firewall
		}
		client.DoJSON("POST", fmt.Sprintf("/api/commands/%d/result", cmdID), payload, 10*time.Second)
		executed = true
	}
	return executed
}

func execute(client *httpclient.Client, cmd map[string]any) Result {
	action, _ := cmd["action"].(string)
	params := extractParams(cmd["params"])

	switch action {
	case "block_ip":
		return execBlockIP(params)
	case "unblock_ip":
		return execUnblockIP(params)
	case "firewall_enable", "firewall_disable", "firewall_reload", "ufw_enable", "ufw_disable", "ufw_reload":
		return execFirewallToggle(strings.Replace(action, "ufw_", "firewall_", 1))
	case "firewall_port_rule":
		return execFirewallPortRule(params)
	case "kill_process":
		return execKillProcess(params)
	case "user_create", "user_lock", "user_unlock", "user_delete",
		"create_user", "lock_user", "unlock_user", "delete_user",
		"session_terminate", "terminate_session":
		uMap := map[string]string{
			"create_user": "user_create",
			"lock_user":   "user_lock",
			"unlock_user": "user_unlock",
			"delete_user": "user_delete",
		}
		if mapped, ok := uMap[action]; ok {
			action = mapped
		}
		return execUserAction(action, params)
	case "cron_add", "cron_toggle", "cron_delete", "cron_run_now":
		return execCronAction(action, params)
	case "ssl_path_add", "ssl_path_remove":
		return execSSLAction(action, params)
	case "fim_path_add", "fim_path_update", "fim_path_remove", "fim_scan", "fim_rebaseline":
		return execFIMAction(action, params)
	case "security_scan":
		rep := security.CollectHostPosture(true)
		_ = security.CollectWebExposure(true)
		return Result{OK: true, Output: fmt.Sprintf("Host posture scan completed: %d/%d passed (score %d%%).", rep.PassedCount, rep.TotalCount, rep.Score)}
	case "web_security_scan":
		var paths []string
		if rawPaths, ok := params["paths"].([]any); ok {
			for _, item := range rawPaths {
				if s := strings.TrimSpace(strVal(item)); s != "" {
					paths = append(paths, s)
				}
			}
		} else if pStr := strings.TrimSpace(strVal(params["path"])); pStr != "" {
			for _, part := range strings.Split(pStr, ",") {
				if s := strings.TrimSpace(part); s != "" {
					paths = append(paths, s)
				}
			}
		}
		rep := security.RunWebshellScan(paths)
		b, _ := json.Marshal(rep)
		return Result{OK: true, Output: string(b)}
	case "web_file_preview":
		target := strVal(params["path"])
		content, err := security.PreviewWebFile(target)
		if err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Preview failed: %v", err)}
		}
		return Result{OK: true, Output: content}
	case "web_file_quarantine":
		target := strVal(params["path"])
		pat := strVal(params["pattern"])
		item, err := security.QuarantineWebFile(target, pat)
		if err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Quarantine failed: %v", err)}
		}
		b, _ := json.Marshal(item)
		return Result{OK: true, Output: string(b)}
	case "web_file_restore":
		id := strVal(params["id"])
		restored, err := security.RestoreQuarantinedFile(id)
		if err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Restore failed: %v", err)}
		}
		return Result{OK: true, Output: fmt.Sprintf("Restored file to %s", restored)}
	case "web_file_delete":
		id := strVal(params["id"])
		if err := security.DeleteQuarantinedFile(id); err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Delete failed: %v", err)}
		}
		return Result{OK: true, Output: "Quarantined file permanently deleted."}
	case "webroot_add":
		target := strVal(params["path"])
		if err := security.AddCustomWebroot(target); err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Failed to add custom webroot: %v", err)}
		}
		_ = security.CollectWebExposure(true)
		return Result{OK: true, Output: fmt.Sprintf("Custom webroot '%s' added.", target)}
	case "webroot_remove":
		target := strVal(params["path"])
		if err := security.RemoveCustomWebroot(target); err != nil {
			return Result{OK: false, Output: fmt.Sprintf("Failed to remove custom webroot: %v", err)}
		}
		_ = security.CollectWebExposure(true)
		return Result{OK: true, Output: fmt.Sprintf("Custom webroot '%s' removed.", target)}
	case "restart_agent":
		return execRestartAgent()
	case "cleanup_disk_safe":
		return execCleanupDiskSafe(params)
	case "update_agent":
		return execUpdateAgent(client, params)
	case "reboot_host", "poweroff_host":
		return execHostControl(action)
	case "purge_service_preview":
		return execPurgeServicePreview(cmd, params)
	case "purge_service":
		return execPurgeService(cmd, params)
	case "restart", "start", "stop", "reload", "enable", "disable",
		"restart_service", "start_service", "stop_service",
		"reload_service", "enable_service", "disable_service":
		return execServiceAction(strings.TrimSuffix(action, "_service"), cmd, params)
	default:
		return Result{
			OK:     false,
			Output: fmt.Sprintf("Unknown action for this agent ('%s') — outdated agent detected.", action),
		}
	}
}

func runNative(label string, name string, args ...string) Result {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, name, args...)
	var outBuf, errBuf strings.Builder
	cmd.Stdout = &outBuf
	cmd.Stderr = &errBuf
	err := cmd.Run()
	if ctx.Err() == context.DeadlineExceeded {
		return Result{OK: false, Output: "Execution timeout: " + label}
	}
	rc := 0
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			rc = ee.ExitCode()
		} else {
			return Result{OK: false, Output: fmt.Sprintf("Failed to execute %s: %v", label, err)}
		}
	}
	ok := rc == 0
	stdout := strings.TrimSpace(outBuf.String())
	stderr := strings.TrimSpace(errBuf.String())
	out := stdout
	if !ok && stderr != "" {
		if stdout != "" {
			out = stderr + "\n" + stdout
		} else {
			out = stderr
		}
	} else if out == "" {
		out = stderr
	}
	if out == "" {
		out = fmt.Sprintf("%s rc=%d", label, rc)
	}
	return Result{OK: ok, Output: out}
}

func runWrapper(wrapper string, args ...string) Result {
	label := wrapper + " " + strings.Join(args, " ")
	return runWrapperRedacted(label, wrapper, args...)
}

func runWrapperRedacted(label, wrapper string, args ...string) Result {
	if os.Geteuid() == 0 {
		if _, err := os.Stat(wrapper); err == nil {
			return runNative(label, wrapper, args...)
		}
		if res, ok := runNativeFallback(wrapper, args...); ok {
			return res
		}
		return Result{OK: false, Output: "Wrapper not found: " + wrapper}
	}
	sudoArgs := append([]string{"-n", wrapper}, args...)
	return runNative("sudo -n "+label, "/usr/bin/sudo", sudoArgs...)
}

func runNativeFallback(wrapper string, args ...string) (Result, bool) {
	switch wrapper {
	case config.PantauRestartCmd:
		if len(args) >= 2 && args[0] != "kill" {
			return runNative("systemctl "+args[0]+" "+args[1], "systemctl", args[0], args[1]), true
		}
		if len(args) >= 3 && args[0] == "kill" {
			return runNative("kill -"+args[2]+" "+args[1], "kill", "-"+args[2], args[1]), true
		}
	case config.PantauHostCmd:
		if len(args) >= 1 {
			switch args[0] {
			case "check":
				return Result{OK: true, Output: "systemd OK (root native)"}, true
			case "reboot", "poweroff":
				return runNative("systemctl "+args[0], "systemctl", args[0]), true
			}
		}
	}
	return Result{}, false
}

func validateIPv4(ipStr string) bool {
	ip := net.ParseIP(strings.TrimSpace(ipStr))
	if ip == nil || ip.To4() == nil {
		return false
	}
	return !ip.IsLoopback() && !ip.IsLinkLocalUnicast() && !ip.IsMulticast() && !ip.IsUnspecified()
}

func execBlockIP(params map[string]any) Result {
	ips := extractStringSlice(params, "ips", "ip", 10)
	if len(ips) == 0 {
		return Result{OK: false, Output: "No IP addresses provided to block."}
	}
	myIP := sysinfo.GetLocalIP()
	okAll := true
	anySuccess := false
	outs := make([]string, 0, len(ips))
	for _, ip := range ips {
		if !validateIPv4(ip) {
			outs = append(outs, ip+": Invalid or forbidden IP format")
			okAll = false
			continue
		}
		if ip == myIP {
			outs = append(outs, ip+": Rejected (cannot block the server's own IP address)")
			okAll = false
			continue
		}
		var res Result
		if os.Geteuid() == 0 {
			res = runNative("iptables -I INPUT 1 -s "+ip+" -j DROP", "iptables", "-I", "INPUT", "1", "-s", ip, "-j", "DROP")
			if _, err := exec.LookPath("ufw"); err == nil {
				_, _ = exec.Command("ufw", "insert", "1", "deny", "from", ip, "to", "any").Output()
			}
		} else {
			res = runWrapper(config.PantauFirewallCmd, "block", ip)
		}
		if !res.OK {
			okAll = false
		} else {
			anySuccess = true
		}
		outs = append(outs, ip+": "+res.Output)
	}
	note := ""
	if anySuccess {
		note = " | rules applied"
	}
	security.InvalidateFirewallCache()
	fw := security.CollectFirewall()
	return Result{OK: okAll, Output: strings.Join(outs, "; ") + note, Firewall: &fw}
}

func execUnblockIP(params map[string]any) Result {
	ips := extractStringSlice(params, "ips", "ip", 10)
	if len(ips) == 0 {
		return Result{OK: false, Output: "No IP addresses provided to unblock."}
	}
	okAll := true
	outs := make([]string, 0, len(ips))
	for _, ip := range ips {
		if !validateIPv4(ip) {
			outs = append(outs, ip+": Invalid IP format")
			okAll = false
			continue
		}
		var res Result
		if os.Geteuid() == 0 {
			res = runNative("iptables -D INPUT -s "+ip+" -j DROP", "iptables", "-D", "INPUT", "-s", ip, "-j", "DROP")
			for i := 0; i < 10; i++ {
				if err := exec.Command("iptables", "-D", "INPUT", "-s", ip, "-j", "DROP").Run(); err != nil {
					break
				}
			}
			if _, err := exec.LookPath("ufw"); err == nil {
				_, _ = exec.Command("ufw", "delete", "deny", "from", ip, "to", "any").Output()
			}
		} else {
			res = runWrapper(config.PantauFirewallCmd, "unblock", ip)
		}
		if !res.OK {
			okAll = false
		}
		outs = append(outs, ip+": "+res.Output)
	}
	security.InvalidateFirewallCache()
	fw := security.CollectFirewall()
	return Result{OK: okAll, Output: strings.Join(outs, "; "), Firewall: &fw}
}

func execFirewallToggle(action string) Result {
	subMap := map[string]string{
		"firewall_enable":  "enable",
		"firewall_disable": "disable",
		"firewall_reload":  "reload",
	}
	sub := subMap[action]
	if sub == "" {
		return Result{OK: false, Output: "Invalid firewall action: " + action}
	}
	res := runWrapper(config.PantauFirewallCmd, sub)
	security.InvalidateFirewallCache()
	fw := security.CollectFirewall()
	res.Firewall = &fw
	return res
}

func execFirewallPortRule(params map[string]any) Result {
	mode := strings.ToLower(strings.TrimSpace(strVal(params["rule"])))
	if mode == "" {
		mode = strings.ToLower(strings.TrimSpace(strVal(params["mode"])))
	}
	port := strings.TrimSpace(strVal(params["port"]))
	proto := strings.ToLower(strings.TrimSpace(strVal(params["proto"])))
	if port == "" {
		return Result{OK: false, Output: "Port is required."}
	}
	if strings.Contains(port, "/") {
		parts := strings.SplitN(port, "/", 2)
		port = strings.TrimSpace(parts[0])
		if proto == "" && len(parts) == 2 {
			proto = strings.ToLower(strings.TrimSpace(parts[1]))
		}
	}
	portNum, err := strconv.Atoi(port)
	if err != nil || portNum < 1 || portNum > 65535 {
		return Result{OK: false, Output: "Invalid port number (must be 1-65535)."}
	}
	port = strconv.Itoa(portNum)
	if proto == "" {
		proto = "tcp"
	}
	if proto != "tcp" && proto != "udp" {
		return Result{OK: false, Output: "Invalid protocol (must be tcp or udp)."}
	}
	sub := "deny-port"
	switch mode {
	case "allow", "allow-port":
		sub = "allow-port"
	case "deny", "block", "reject", "deny-port":
		sub = "deny-port"
	default:
		return Result{OK: false, Output: "Invalid firewall rule mode: " + mode}
	}
	res := runWrapper(config.PantauFirewallCmd, sub, port+"/"+proto)
	security.InvalidateFirewallCache()
	fw := security.CollectFirewall()
	res.Firewall = &fw
	return res
}

func execKillProcess(params map[string]any) Result {
	pidStr := strVal(params["pid"])
	sig := strings.ToUpper(strVal(params["signal"]))
	if sig == "" {
		sig = "TERM"
	}
	sig = strings.TrimPrefix(sig, "SIG")
	switch sig {
	case "TERM", "15", "KILL", "9", "STOP", "19", "CONT", "18":
	default:
		sig = "TERM"
	}
	pid, err := strconv.Atoi(pidStr)
	if err != nil || pid <= 1 {
		return Result{OK: false, Output: "Invalid or protected PID: " + pidStr}
	}
	if pid == os.Getpid() {
		return Result{OK: false, Output: "Cannot terminate the monitor agent's own process!"}
	}
	return runWrapper(config.PantauRestartCmd, "kill", pidStr, sig)
}

func execUserAction(action string, params map[string]any) Result {
	username := strVal(params["username"])
	if username == "" {
		username = strVal(params["user"])
	}
	switch action {
	case "user_create":
		shell := strVal(params["shell"])
		if shell == "" {
			shell = "/bin/bash"
		}
		isSudo := "0"
		if b, ok := params["is_sudo"].(bool); ok && b {
			isSudo = "1"
		}
		comment := strVal(params["comment"])
		if comment == "" {
			comment = "Created via Pantau Server"
		}
		password := strVal(params["password"])
		return runWrapperRedacted(config.PantauUserCmd+" create "+username, config.PantauUserCmd, "create", username, shell, isSudo, comment, password)
	case "user_lock":
		return runWrapper(config.PantauUserCmd, "lock", username)
	case "user_unlock":
		return runWrapper(config.PantauUserCmd, "unlock", username)
	case "user_delete":
		return runWrapper(config.PantauUserCmd, "delete", username)
	case "session_terminate", "terminate_session":
		tty := strVal(params["tty"])
		pid := strVal(params["pid"])
		return runWrapper(config.PantauUserCmd, "kill-session", tty, pid)
	default:
		return Result{OK: false, Output: "Unknown user action: " + action}
	}
}

func execCronAction(action string, params map[string]any) Result {
	switch action {
	case "cron_add":
		sched := strings.TrimSpace(strVal(params["schedule"]))
		if sched == "" {
			min := strVal(params["minute"])
			hr := strVal(params["hour"])
			dom := strVal(params["dom"])
			mon := strVal(params["month"])
			dow := strVal(params["dow"])
			if min != "" || hr != "" || dom != "" || mon != "" || dow != "" {
				if min == "" {
					min = "*"
				}
				if hr == "" {
					hr = "*"
				}
				if dom == "" {
					dom = "*"
				}
				if mon == "" {
					mon = "*"
				}
				if dow == "" {
					dow = "*"
				}
				sched = strings.Join([]string{min, hr, dom, mon, dow}, " ")
			}
		}
		return runWrapper(config.PantauCronCmd, "add", strVal(params["ident"]), sched, strVal(params["user"]), strVal(params["command"]))
	case "cron_toggle":
		src := strVal(params["source"])
		if src == "" {
			src = strVal(params["ident"])
		}
		mode := strVal(params["mode"])
		if mode != "" {
			return runWrapper(config.PantauCronCmd, "toggle", src, mode)
		}
		return runWrapper(config.PantauCronCmd, "toggle", src)
	case "cron_delete":
		src := strVal(params["source"])
		if src == "" {
			src = strVal(params["ident"])
		}
		return runWrapper(config.PantauCronCmd, "delete", src)
	case "cron_run_now":
		return runWrapper(config.PantauCronCmd, "run-now", strVal(params["user"]), strVal(params["command"]))
	default:
		return Result{OK: false, Output: "Unknown cron action: " + action}
	}
}

func execSSLAction(action string, params map[string]any) Result {
	certPath := strVal(params["path"])
	if certPath == "" {
		return Result{OK: false, Output: "SSL certificate file path is required."}
	}
	sub := "remove-path"
	if action == "ssl_path_add" {
		sub = "add-path"
	}
	return runWrapper(config.PantauSSLCmd, sub, certPath)
}

func execFIMAction(action string, params map[string]any) Result {
	targetPath := strVal(params["path"])
	switch action {
	case "fim_path_add":
		if targetPath == "" {
			return Result{OK: false, Output: "File/directory path is required."}
		}
		scope := strVal(params["scope"])
		if scope == "" {
			scope = "single_file"
		}
		excludes := extractStringSlice(params, "excludes", "", 100)
		custom := fim.LoadCustomPaths()
		found := false
		for i := range custom {
			if custom[i].Path == targetPath {
				custom[i].Excludes = excludes
				found = true
				break
			}
		}
		if !found {
			custom = append(custom, fim.FIMPathSpec{Path: targetPath, Scope: scope, Category: "custom", Excludes: excludes})
		}
		if !fim.SaveCustomPaths(custom) {
			return Result{OK: false, Output: fmt.Sprintf("Failed to persist FIM path '%s'.", targetPath)}
		}
		fim.RebaselinePath(targetPath)
		fim.CollectFIM(true)
		return Result{OK: true, Output: fmt.Sprintf("Path '%s' added to FIM monitoring.", targetPath)}
	case "fim_path_update":
		if targetPath == "" {
			return Result{OK: false, Output: "File/directory path is required."}
		}
		excludes := extractStringSlice(params, "excludes", "", 100)
		custom := fim.LoadCustomPaths()
		found := false
		for i := range custom {
			if custom[i].Path == targetPath {
				custom[i].Excludes = excludes
				found = true
				break
			}
		}
		if !found {
			return Result{OK: false, Output: fmt.Sprintf("Custom path '%s' not found.", targetPath)}
		}
		if !fim.SaveCustomPaths(custom) {
			return Result{OK: false, Output: fmt.Sprintf("Failed to persist FIM exclusions for '%s'.", targetPath)}
		}
		fim.RebaselinePath(targetPath)
		fim.CollectFIM(true)
		return Result{OK: true, Output: fmt.Sprintf("Exclusions updated and baseline refreshed for '%s'.", targetPath)}
	case "fim_path_remove":
		if targetPath == "" {
			return Result{OK: false, Output: "File/directory path is required."}
		}
		custom := fim.LoadCustomPaths()
		filtered := make([]fim.FIMPathSpec, 0, len(custom))
		for _, p := range custom {
			if p.Path != targetPath {
				filtered = append(filtered, p)
			}
		}
		if !fim.SaveCustomPaths(filtered) {
			return Result{OK: false, Output: fmt.Sprintf("Failed to remove FIM path '%s'.", targetPath)}
		}
		fim.RemoveBaseline(targetPath)
		fim.CollectFIM(true)
		return Result{OK: true, Output: fmt.Sprintf("Path '%s' removed from FIM monitoring.", targetPath)}
	case "fim_scan":
		data := fim.CollectFIM(true)
		return Result{OK: true, Output: fmt.Sprintf("Integrity scan completed. %d path(s) checked.", len(data.Paths))}
	case "fim_rebaseline":
		fim.RebaselinePath(targetPath)
		fim.CollectFIM(true)
		disp := targetPath
		if disp == "" {
			disp = "all paths"
		}
		return Result{OK: true, Output: fmt.Sprintf("Baseline updated for %s.", disp)}
	default:
		return Result{OK: false, Output: "Unknown FIM action: " + action}
	}
}

func execRestartAgent() Result {
	cmd := exec.Command("/bin/sh", "-c", fmt.Sprintf("sleep 4; kill -TERM %d", os.Getpid()))
	cmd.SysProcAttr = &unix.SysProcAttr{Setsid: true}
	if err := cmd.Start(); err != nil {
		return Result{OK: false, Output: fmt.Sprintf("Failed to schedule agent restart: %v", err)}
	}
	_ = cmd.Process.Release()
	return Result{OK: true, Output: "Agent restart (agent_pantau) scheduled automatically (systemd will restart it)."}
}

func execUpdateAgent(client *httpclient.Client, params map[string]any) Result {
	mode := strVal(params["mode"])
	binaryURL := strVal(params["binary_url"])
	expectedSHA := strings.ToLower(strVal(params["binary_sha256"]))
	if mode != "binary" && binaryURL == "" && expectedSHA == "" {
		return Result{
			OK:     false,
			Output: "OTA skipped: pantau-agent is running as a Go binary (Python source OTA ignored safely).",
		}
	}

	arch := runtime.GOARCH
	if binaryURL == "" || !strings.HasPrefix(binaryURL, "/api/agent/binary") || strings.Contains(binaryURL, "..") {
		binaryURL = "/api/agent/binary?arch=" + arch
	}
	data, code, err := client.DownloadBytes(binaryURL, 60*time.Second)
	if err != nil || code != 200 || len(data) < 100_000 {
		return Result{OK: false, Output: fmt.Sprintf("Binary OTA download failed (http=%d, err=%v)", code, err)}
	}
	// Verify ELF magic header and CPU architecture (e_machine, little-endian bytes 18..19)
	if len(data) < 20 || string(data[:4]) != "\x7fELF" {
		return Result{OK: false, Output: "Binary OTA rejected: downloaded payload is not a valid Linux ELF binary."}
	}
	eMachine := uint16(data[18]) | uint16(data[19])<<8
	expectedMachine := uint16(0)
	switch arch {
	case "amd64":
		expectedMachine = 0x3e
	case "arm64":
		expectedMachine = 0xb7
	}
	if expectedMachine != 0 && eMachine != expectedMachine {
		return Result{OK: false, Output: fmt.Sprintf("Binary OTA rejected: ELF architecture mismatch (expected=%s, e_machine=0x%x).", arch, eMachine)}
	}

	sum := sha256.Sum256(data)
	actualSHA := hex.EncodeToString(sum[:])
	if expectedSHA == "" {
		if shaBytes, sCode, sErr := client.DownloadBytes("/api/agent/binary/sha256?arch="+arch, 10*time.Second); sErr == nil && sCode == 200 {
			fields := strings.Fields(string(shaBytes))
			if len(fields) > 0 {
				expectedSHA = strings.ToLower(fields[0])
			}
		}
	}
	if expectedSHA == "" {
		return Result{OK: false, Output: "Binary OTA aborted: unable to verify expected SHA-256 checksum."}
	}
	if expectedSHA != actualSHA {
		return Result{OK: false, Output: fmt.Sprintf("Binary OTA SHA-256 mismatch (expected=%s, actual=%s)", expectedSHA, actualSHA)}
	}

	exePath, err := os.Executable()
	if err != nil {
		return Result{OK: false, Output: "Failed to resolve executable path: " + err.Error()}
	}
	exePath = cleanExePath(exePath)
	tmpPath := exePath + ".new"

	if os.Geteuid() == 0 {
		f, err := os.OpenFile(tmpPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o755)
		if err != nil {
			return Result{OK: false, Output: "Failed to write staged binary: " + err.Error()}
		}
		if _, err := f.Write(data); err != nil {
			_ = f.Close()
			_ = os.Remove(tmpPath)
			return Result{OK: false, Output: "Failed to write staged binary: " + err.Error()}
		}
		if err := f.Sync(); err != nil {
			_ = f.Close()
			_ = os.Remove(tmpPath)
			return Result{OK: false, Output: "Failed to fsync staged binary: " + err.Error()}
		}
		_ = f.Close()
		if err := smokeCheckBinary(tmpPath); err != nil {
			_ = os.Remove(tmpPath)
			return Result{OK: false, Output: "Binary OTA rejected: smoke check failed: " + err.Error()}
		}
		if err := os.Rename(tmpPath, exePath); err != nil {
			_ = os.Remove(tmpPath)
			return Result{OK: false, Output: "Failed to replace binary atomically: " + err.Error()}
		}
	} else {
		if err := replaceBinaryViaWrapper(tmpPath, exePath, data); err != nil {
			return Result{OK: false, Output: err.Error()}
		}
	}
	restartRes := execRestartAgent()
	if !restartRes.OK {
		return Result{OK: false, Output: fmt.Sprintf("Go binary OTA staged (%s) but restart failed: %s", actualSHA[:12], restartRes.Output)}
	}
	return Result{OK: true, Output: fmt.Sprintf("Go binary OTA staged (%s) and restart scheduled.", actualSHA[:12])}
}

func smokeCheckBinary(path string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, path, "-h")
	out, err := cmd.CombinedOutput()
	if ctx.Err() == context.DeadlineExceeded {
		return fmt.Errorf("timed out after 3s")
	}
	if err == nil {
		return nil
	}
	if ee, ok := err.(*exec.ExitError); ok {
		// Go flag.Parse() exits 0 or 2 on -h depending on Go version/usage handler.
		if ee.ExitCode() == 0 || ee.ExitCode() == 2 {
			return nil
		}
		detail := strings.TrimSpace(string(out))
		if len(detail) > 200 {
			detail = detail[:200]
		}
		if detail != "" {
			return fmt.Errorf("exit=%d (%s)", ee.ExitCode(), detail)
		}
		return fmt.Errorf("exit=%d", ee.ExitCode())
	}
	return err
}

func cleanExePath(exePath string) string {
	exePath = strings.TrimSuffix(exePath, " (deleted)")
	if resolved, err := filepath.EvalSymlinks(exePath); err == nil && resolved != "" {
		return strings.TrimSuffix(resolved, " (deleted)")
	}
	return exePath
}

func replaceBinaryViaWrapper(tmpPath, exePath string, data []byte) error {
	return replaceBinaryWithRunner(tmpPath, exePath, data, runFileWrapper)
}

func replaceBinaryWithRunner(tmpPath, exePath string, data []byte, runner func(string, map[string]any) error) error {
	b64 := base64.StdEncoding.EncodeToString(data)

	// Prefer single-step atomic replace_binary when pantau-file supports it.
	if err := runner("replace_binary", map[string]any{"path": exePath, "data_b64": b64}); err == nil {
		return nil
	} else if !isUnsupportedWrapperAction(err) {
		return err
	}

	bakPath := fmt.Sprintf("%s.bak.%d", exePath, time.Now().UnixNano())
	if err := runner("write_binary", map[string]any{"path": tmpPath, "data_b64": b64}); err != nil {
		return err
	}
	if err := runner("chmod", map[string]any{"path": tmpPath, "mode": "0755"}); err != nil {
		_ = runner("delete", map[string]any{"path": tmpPath})
		return err
	}
	// Legacy pantau-file rejects rename when target exists, so move exePath aside first.
	if err := runner("rename", map[string]any{"old_path": exePath, "new_path": bakPath}); err != nil {
		_ = runner("delete", map[string]any{"path": tmpPath})
		return err
	}
	if err := runner("rename", map[string]any{"old_path": tmpPath, "new_path": exePath}); err != nil {
		if rbErr := runner("rename", map[string]any{"old_path": bakPath, "new_path": exePath}); rbErr != nil {
			return fmt.Errorf("%v (rollback rename %s -> %s failed: %v)", err, bakPath, exePath, rbErr)
		}
		return err
	}
	_ = runner("delete", map[string]any{"path": bakPath})
	return nil
}

func isUnsupportedWrapperAction(err error) bool {
	msg := strings.ToLower(err.Error())
	return strings.Contains(msg, "unknown action") || strings.Contains(msg, "unsupported") || strings.Contains(msg, "invalid action")
}

func runFileWrapper(action string, params map[string]any) error {
	payload, _ := json.Marshal(map[string]any{"action": action, "params": params})
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauFileCmd)
	cmd.Stdin = strings.NewReader(string(payload))
	out, err := cmd.CombinedOutput()
	if err != nil {
		detail := strings.TrimSpace(string(out))
		if detail != "" {
			return fmt.Errorf("wrapper %s failed: %v (%s)", action, err, detail)
		}
		return fmt.Errorf("wrapper %s failed: %v", action, err)
	}
	var res map[string]any
	if json.Unmarshal(out, &res) != nil || res["ok"] != true {
		return fmt.Errorf("wrapper %s rejected: %s", action, strings.TrimSpace(string(out)))
	}
	return nil
}

func execHostControl(action string) Result {
	sub := "poweroff"
	verb := "power off"
	if action == "reboot_host" {
		sub = "reboot"
		verb = "reboot"
	}
	chk := runWrapper(config.PantauHostCmd, "check")
	if !chk.OK {
		return Result{
			OK:     false,
			Output: fmt.Sprintf("Command %s CANCELLED: pantau-host wrapper is not installed/authorized. %s", sub, chk.Output),
		}
	}
	label := config.PantauHostCmd + " " + sub
	if os.Geteuid() != 0 {
		label = "/usr/bin/sudo -n " + label
	}
	cmd := exec.Command("/bin/sh", "-c", "sleep 4; "+label)
	cmd.SysProcAttr = &unix.SysProcAttr{Setsid: true}
	if err := cmd.Start(); err != nil {
		return Result{OK: false, Output: fmt.Sprintf("Failed to schedule %s: %v", sub, err)}
	}
	_ = cmd.Process.Release()
	return Result{
		OK:     true,
		Output: fmt.Sprintf("Command accepted: server will %s in ~4 seconds. Dashboard connection to this host will be interrupted.", verb),
	}
}

func execCleanupDiskSafe(params map[string]any) Result {
	mount := strVal(params["mount"])
	if mount == "" {
		mount = "/"
	}
	if _, err := os.Stat(mount); err != nil {
		mount = "/"
	}
	freeBytes := func(p string) uint64 {
		var st unix.Statfs_t
		if unix.Statfs(p, &st) != nil {
			return 0
		}
		return st.Bavail * uint64(st.Frsize)
	}
	before := freeBytes(mount)
	var steps []string
	var errs []string
	if _, err := exec.LookPath("journalctl"); err == nil {
		if err := exec.Command("journalctl", "--vacuum-size=200M").Run(); err != nil {
			errs = append(errs, "journal_vacuum:"+err.Error())
		} else {
			steps = append(steps, "journal_vacuum")
		}
	}
	if _, err := exec.LookPath("apt-get"); err == nil {
		if err := exec.Command("apt-get", "clean").Run(); err != nil {
			errs = append(errs, "apt_clean:"+err.Error())
		} else {
			steps = append(steps, "apt_clean")
		}
	} else if _, err := exec.LookPath("dnf"); err == nil {
		if err := exec.Command("dnf", "clean", "all").Run(); err != nil {
			errs = append(errs, "dnf_clean:"+err.Error())
		} else {
			steps = append(steps, "dnf_clean")
		}
	}
	if _, err := os.Stat("/tmp"); err == nil {
		if err := exec.Command("find", "/tmp", "-xdev", "-type", "f", "-atime", "+7", "-delete").Run(); err != nil {
			errs = append(errs, "tmp_prune:"+err.Error())
		} else {
			steps = append(steps, "tmp_prune")
		}
	}
	after := freeBytes(mount)
	freedMB := 0.0
	if after > before {
		freedMB = float64(after-before) / (1024 * 1024)
	}
	stepStr := strings.Join(steps, ",")
	if stepStr == "" {
		stepStr = "none"
	}
	if len(steps) == 0 && len(errs) > 0 {
		return Result{
			OK:     false,
			Output: fmt.Sprintf("Safe disk cleanup failed on %s: %s", mount, strings.Join(errs, "; ")),
		}
	}
	return Result{
		OK:     true,
		Output: fmt.Sprintf("Safe disk cleanup completed on %s: freed %.1f MB (steps=%s).", mount, freedMB, stepStr),
	}
}

func execServiceAction(action string, cmdMap, params map[string]any) Result {
	if !allowedSystemctl[action] {
		return Result{OK: false, Output: "Action not allowed: " + action}
	}
	procName := strVal(cmdMap["process_name"])
	if procName == "" {
		procName = strVal(params["process_name"])
	}
	svcName := strVal(cmdMap["service_name"])
	for _, k := range []string{"service_name", "name", "unit"} {
		if svcName == "" {
			svcName = strVal(params[k])
		}
	}

	var candidates []string
	seen := map[string]bool{}
	addCand := func(n string) {
		if n != "" && validProcessRe.MatchString(n) && !seen[n] {
			seen[n] = true
			candidates = append(candidates, n)
		}
	}
	for _, n := range []string{procName, svcName} {
		addCand(n)
		if strings.Contains(n, "_") {
			addCand(strings.ReplaceAll(n, "_", "-"))
		}
	}
	if len(candidates) == 0 {
		return Result{OK: false, Output: "Process/service name is empty or invalid"}
	}

	var last Result
	for _, cand := range candidates {
		last = runWrapper(config.PantauRestartCmd, action, cand)
		if last.OK {
			return last
		}
	}
	return last
}

func extractParams(raw any) map[string]any {
	switch v := raw.(type) {
	case map[string]any:
		return v
	case string:
		var m map[string]any
		if json.Unmarshal([]byte(v), &m) == nil && m != nil {
			return m
		}
	}
	return map[string]any{}
}

func extractStringSlice(params map[string]any, listKey, singleKey string, max int) []string {
	var out []string
	if arr, ok := params[listKey].([]any); ok {
		for _, item := range arr {
			s := strings.TrimSpace(strVal(item))
			if s != "" {
				out = append(out, s)
				if len(out) >= max {
					return out
				}
			}
		}
	}
	if len(out) == 0 && singleKey != "" {
		if s := strings.TrimSpace(strVal(params[singleKey])); s != "" {
			out = append(out, s)
		}
	}
	return out
}

func strVal(v any) string {
	if v == nil {
		return ""
	}
	switch s := v.(type) {
	case string:
		return s
	case float64:
		return strconv.FormatInt(int64(s), 10)
	case int:
		return strconv.Itoa(s)
	case bool:
		if s {
			return "true"
		}
		return "false"
	default:
		return fmt.Sprintf("%v", v)
	}
}

func asInt(v any) int {
	switch n := v.(type) {
	case float64:
		return int(n)
	case int:
		return n
	}
	return 0
}
