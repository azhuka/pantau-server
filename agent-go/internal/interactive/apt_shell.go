package interactive

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"regexp"
	"strings"
	"sync"
	"time"

	"golang.org/x/sys/unix"

	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/packages"
	"pantau-agent/internal/report"
)

var validPkgRe = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9.+_-]{0,127}$`)

// RunAPT executes APT/PKG streaming tasks in the background and streams output to /api/logs/{rid}/progress.
func RunAPT(client *httpclient.Client, rid int, kind, detail string) {
	args, timeout, err := buildAPTArgs(kind, detail)
	if err != nil {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": err.Error(),
		}, 10*time.Second)
		return
	}

	var cmd *exec.Cmd
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()

	if _, err := os.Stat(config.PantauAptCmd); err == nil {
		if os.Geteuid() == 0 {
			cmd = exec.CommandContext(ctx, config.PantauAptCmd, args...)
		} else {
			sudoArgs := append([]string{"-n", config.PantauAptCmd}, args...)
			cmd = exec.CommandContext(ctx, "/usr/bin/sudo", sudoArgs...)
		}
	} else if os.Geteuid() == 0 {
		nativeBin, nativeArgs := buildNativeAPTArgs(kind, detail)
		cmd = exec.CommandContext(ctx, nativeBin, nativeArgs...)
		cmd.Env = append(os.Environ(), "DEBIAN_FRONTEND=noninteractive")
	} else {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": "pantau-apt wrapper not found and agent is not running as root",
		}, 10*time.Second)
		return
	}

	cmd.WaitDelay = 2 * time.Second
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": err.Error(),
		}, 10*time.Second)
		return
	}
	cmd.Stderr = cmd.Stdout
	stdin, _ := cmd.StdinPipe()

	if err := cmd.Start(); err != nil {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": err.Error(),
		}, 10*time.Second)
		return
	}

	doneCh := make(chan struct{})
	if stdin != nil && (kind == "APT_UPGRADE_INTERACT" || kind == "APT_DIST_UPGRADE" || kind == "APT_FIX") {
		go pollLogStdin(client, rid, stdin, doneCh, 500*time.Millisecond)
	}

	var mu sync.Mutex
	var outBuf []byte
	readDone := make(chan struct{})
	go func() {
		defer close(readDone)
		buf := make([]byte, 4096)
		for {
			n, rerr := stdout.Read(buf)
			if n > 0 {
				mu.Lock()
				if len(outBuf) < 4_000_000 {
					outBuf = append(outBuf, buf[:n]...)
				}
				mu.Unlock()
			}
			if rerr != nil {
				if rerr != io.EOF {
					mu.Lock()
					outBuf = append(outBuf, []byte("\n[read error: "+rerr.Error()+"]")...)
					mu.Unlock()
				}
				return
			}
		}
	}()

	ticker := time.NewTicker(1200 * time.Millisecond)
	lastLen := 0
waitLoop:
	for {
		select {
		case <-readDone:
			break waitLoop
		case <-ctx.Done():
			_ = stdout.Close()
			<-readDone
			break waitLoop
		case <-ticker.C:
			mu.Lock()
			curLen := len(outBuf)
			var tail string
			if curLen != lastLen {
				lastLen = curLen
				tail = tailString(outBuf, 200_000)
			}
			mu.Unlock()
			if tail != "" {
				client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/progress", rid), map[string]any{"chunk": tail, "replace": true}, 10*time.Second)
			}
		}
	}
	ticker.Stop()
	close(doneCh)

	waitErr := cmd.Wait()
	mu.Lock()
	finalOut := string(outBuf)
	mu.Unlock()
	if len(finalOut) > 4_000_000 {
		finalOut = finalOut[len(finalOut)-4_000_000:]
	}

	rc := 0
	status := "success"
	if waitErr != nil {
		status = "failed"
		rc = 1
		if ee, ok := waitErr.(*exec.ExitError); ok {
			rc = ee.ExitCode()
		}
		if ctx.Err() == context.DeadlineExceeded {
			finalOut += "\n[timeout reached, process terminated]"
		}
	}

	aptData := collectAPTWithReboot()
	envelope := map[string]any{
		"type":   kind,
		"output": finalOut,
		"apt":    aptData,
		"rc":     rc,
	}
	if status == "failed" {
		envelope["error"] = fmt.Sprintf("apt process exited with failure code (rc=%d)", rc)
	}
	msgBytes, _ := json.Marshal(envelope)

	client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
		"status": status,
		"result": string(msgBytes),
	}, 20*time.Second)
}

func collectAPTWithReboot() map[string]any {
	aptStatus := packages.CollectAPT()
	report.UpdateAptCache(aptStatus)
	res := map[string]any{
		"upgradable":      0,
		"packages":        []packages.UpgradablePkg{},
		"last_update":     nil,
		"reboot_required": false,
		"reboot_pkgs":     []string{},
	}
	if aptStatus != nil {
		res["upgradable"] = aptStatus.Upgradable
		res["packages"] = aptStatus.Packages
		res["last_update"] = aptStatus.LastUpdate
	}
	if _, err := os.Stat("/var/run/reboot-required"); err == nil {
		res["reboot_required"] = true
	}
	if b, err := os.ReadFile("/var/run/reboot-required.pkgs"); err == nil {
		var pkgs []string
		for _, ln := range strings.Split(string(b), "\n") {
			ln = strings.TrimSpace(ln)
			if ln != "" {
				pkgs = append(pkgs, ln)
			}
		}
		res["reboot_pkgs"] = pkgs
	}
	return res
}

// RunShell executes interactive SHELL log request via pantau-shell.
func RunShell(client *httpclient.Client, rid int) {
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Hour)
	defer cancel()

	var cmd *exec.Cmd
	if os.Geteuid() == 0 {
		cmd = exec.CommandContext(ctx, config.PantauShellCmd)
	} else {
		cmd = exec.CommandContext(ctx, "/usr/bin/sudo", "-n", config.PantauShellCmd)
	}
	cmd.SysProcAttr = &unix.SysProcAttr{Setsid: true}
	cmd.Cancel = func() error {
		if cmd.Process == nil {
			return nil
		}
		return unix.Kill(-cmd.Process.Pid, unix.SIGKILL)
	}
	cmd.WaitDelay = 2 * time.Second
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": err.Error(),
		}, 10*time.Second)
		return
	}
	cmd.Stderr = cmd.Stdout
	stdin, _ := cmd.StdinPipe()

	if err := cmd.Start(); err != nil {
		client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
			"status": "failed",
			"result": err.Error(),
		}, 10*time.Second)
		return
	}

	doneCh := make(chan struct{})
	if stdin != nil {
		go pollLogStdin(client, rid, stdin, doneCh, 150*time.Millisecond)
	}

	var mu sync.Mutex
	var outBuf []byte
	readDone := make(chan struct{})
	go func() {
		defer close(readDone)
		buf := make([]byte, 4096)
		for {
			n, rerr := stdout.Read(buf)
			if n > 0 {
				mu.Lock()
				if len(outBuf) < 8_000_000 {
					outBuf = append(outBuf, buf[:n]...)
				}
				mu.Unlock()
			}
			if rerr != nil {
				return
			}
		}
	}()

	ticker := time.NewTicker(150 * time.Millisecond)
	lastLen := 0
waitLoop:
	for {
		select {
		case <-readDone:
			break waitLoop
		case <-ctx.Done():
			_ = stdout.Close()
			<-readDone
			break waitLoop
		case <-ticker.C:
			mu.Lock()
			curLen := len(outBuf)
			var tail string
			if curLen != lastLen {
				lastLen = curLen
				tail = tailString(outBuf, 250_000)
			}
			mu.Unlock()
			if tail != "" {
				client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/progress", rid), map[string]any{"chunk": tail, "replace": true}, 10*time.Second)
			}
		}
	}
	ticker.Stop()
	close(doneCh)

	waitErr := cmd.Wait()
	mu.Lock()
	finalOut := string(outBuf)
	mu.Unlock()
	status := "success"
	if waitErr != nil {
		status = "failed"
	}
	client.DoJSON("POST", fmt.Sprintf("/api/logs/%d/result", rid), map[string]any{
		"status": status,
		"result": finalOut,
	}, 20*time.Second)
}

func pollLogStdin(client *httpclient.Client, rid int, stdin io.WriteCloser, doneCh <-chan struct{}, interval time.Duration) {
	for {
		select {
		case <-doneCh:
			return
		case <-time.After(interval):
		}
		code, data := client.DoJSON("GET", fmt.Sprintf("/api/logs/%d/input", rid), nil, 10*time.Second)
		if code == 404 || code == 410 {
			return
		}
		if code != 200 || data == nil {
			continue
		}
		if input, _ := data["data"].(string); input != "" {
			_, _ = io.WriteString(stdin, input)
		}
	}
}

func tailString(buf []byte, maxBytes int) string {
	if maxBytes <= 0 || len(buf) == 0 {
		return ""
	}
	if len(buf) > maxBytes {
		return string(buf[len(buf)-maxBytes:])
	}
	return string(buf)
}

func buildAPTArgs(kind, detail string) ([]string, time.Duration, error) {
	switch kind {
	case "APT_UPDATE":
		return []string{"update"}, 300 * time.Second, nil
	case "APT_UPGRADE":
		return []string{"upgrade"}, 900 * time.Second, nil
	case "APT_UPGRADE_INTERACT":
		return []string{"upgrade-interact"}, 900 * time.Second, nil
	case "APT_DIST_UPGRADE":
		return []string{"dist-upgrade"}, 1200 * time.Second, nil
	case "APT_FIX":
		return []string{"fix"}, 600 * time.Second, nil
	case "PKG_UPGRADE":
		if detail != "" {
			if !validPkgRe.MatchString(detail) {
				return nil, 0, fmt.Errorf("invalid package name: %q", detail)
			}
			return []string{"pkg-upgrade", detail}, 900 * time.Second, nil
		}
		return []string{"pkg-upgrade"}, 900 * time.Second, nil
	case "PKG_CLEAN":
		return []string{"pkg-clean"}, 300 * time.Second, nil
	default:
		return nil, 0, fmt.Errorf("unsupported APT task: %s", kind)
	}
}

func buildNativeAPTArgs(kind, detail string) (string, []string) {
	switch kind {
	case "APT_UPDATE":
		return "apt-get", []string{"update"}
	case "APT_UPGRADE", "APT_UPGRADE_INTERACT":
		return "apt-get", []string{"upgrade", "-y"}
	case "APT_DIST_UPGRADE":
		return "apt-get", []string{"dist-upgrade", "-y"}
	case "APT_FIX":
		return "sh", []string{"-c", "dpkg --configure -a && apt-get install -f -y"}
	case "PKG_UPGRADE":
		if detail != "" {
			return "apt-get", []string{"install", "--only-upgrade", "-y", detail}
		}
		return "apt-get", []string{"upgrade", "-y"}
	case "PKG_CLEAN":
		return "apt-get", []string{"autoremove", "-y"}
	default:
		return "apt-get", []string{"update"}
	}
}
