package interactive

import (
	"errors"
	"io"
	"os"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/creack/pty"
	"golang.org/x/sys/unix"

	"pantau-agent/internal/accounts"
	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
)

var (
	daQueryRe = regexp.MustCompile(`\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q|\x1b\]1[01];\?(?:\x07|\x1b\\)`)
	daRespRe  = regexp.MustCompile(`\x1b\[[?>!][0-9;]*c|\x1b\[\??[0-9]+;[0-9]+R|\x1b\[[0-9]+n|\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)`)
)

// RunTerminalWorkerLoop long-polls /api/agent/terminal-requests and spawns PTY sessions.
func RunTerminalWorkerLoop(client *httpclient.Client) {
	for {
		code, data := client.DoJSON("GET", "/api/agent/terminal-requests", nil, 25*time.Second)
		if code == 200 && data != nil {
			if sessID, _ := data["session_id"].(string); sessID != "" {
				go runTerminalSession(client, sessID)
			}
			continue
		}
		if code == 401 || code == 403 {
			time.Sleep(10 * time.Second)
			continue
		}
		if code == 0 {
			time.Sleep(2 * time.Second)
			continue
		}
		time.Sleep(300 * time.Millisecond)
	}
}

func runTerminalSession(client *httpclient.Client, sessionID string) {
	var cmd *exec.Cmd
	if _, err := os.Stat(config.PantauShellCmd); err == nil {
		if os.Geteuid() == 0 {
			cmd = exec.Command(config.PantauShellCmd)
		} else {
			cmd = exec.Command("/usr/bin/sudo", "-n", config.PantauShellCmd)
		}
	} else {
		cmd = exec.Command("/bin/bash", "-i")
	}

	ptmx, err := pty.StartWithSize(cmd, &pty.Winsize{Rows: 24, Cols: 80})
	if err != nil {
		client.DoJSON("POST", "/api/agent/terminal/"+sessionID+"/stdout", map[string]any{
			"chunk": "\r\n[Failed to open terminal: " + err.Error() + "]\r\n",
		}, 5*time.Second)
		client.DoJSON("POST", "/api/agent/terminal/"+sessionID+"/close", nil, 5*time.Second)
		return
	}
	defer ptmx.Close()

	accounts.RegisterWebTerminal(sessionID, accounts.WebTermSession{
		User: "operator",
		TTY:  ptmx.Name(),
		Time: time.Now().Format("2006-01-02 15:04:05"),
		PID:  cmd.Process.Pid,
	})
	defer accounts.UnregisterWebTerminal(sessionID)

	stopCh := make(chan struct{})
	var stopOnce sync.Once
	signalStop := func() {
		stopOnce.Do(func() { close(stopCh) })
	}

	// Reader goroutine: PTY -> /stdout
	go func() {
		defer signalStop()
		buf := make([]byte, 4096)
		var pending []string
		shellPGID, _ := unix.Getpgid(cmd.Process.Pid)
		lastBusy := false
		lastBusyCheck := time.Now()
		for {
			select {
			case <-stopCh:
				return
			default:
			}
			_ = ptmx.SetReadDeadline(time.Now().Add(200 * time.Millisecond))
			n, rerr := ptmx.Read(buf)
			if n > 0 {
				chunk := daQueryRe.ReplaceAllString(string(buf[:n]), "")
				if chunk != "" {
					if len(pending) > 0 {
						chunk = strings.Join(pending, "") + chunk
						pending = nil
					}
					currBusy := isTerminalBusy(ptmx, shellPGID)
					lastBusy = currBusy
					lastBusyCheck = time.Now()
					code, _ := client.DoJSON("POST", "/api/agent/terminal/"+sessionID+"/stdout", map[string]any{
						"chunk": chunk,
						"busy":  currBusy,
					}, 10*time.Second)
					if code == 410 {
						return
					}
					if code == 0 {
						pending = append(pending, chunk)
						const maxPendingBytes = 256 * 1024
						joined := strings.Join(pending, "")
						if len(joined) > maxPendingBytes {
							joined = joined[len(joined)-maxPendingBytes:]
						}
						pending = []string{joined}
						time.Sleep(500 * time.Millisecond)
					}
				}
			}
			if rerr != nil {
				if os.IsTimeout(rerr) {
					if time.Since(lastBusyCheck) >= 250*time.Millisecond {
						lastBusyCheck = time.Now()
						currBusy := isTerminalBusy(ptmx, shellPGID)
						if currBusy != lastBusy {
							lastBusy = currBusy
							client.DoJSON("POST", "/api/agent/terminal/"+sessionID+"/stdout", map[string]any{
								"chunk": "",
								"busy":  currBusy,
							}, 5*time.Second)
						}
					}
					continue
				}
				if errors.Is(rerr, io.EOF) {
					return
				}
				return
			}
		}
	}()

	// Stdin poller goroutine: /stdin -> PTY
	go func() {
		defer signalStop()
		for {
			select {
			case <-stopCh:
				return
			default:
			}
			code, data := client.DoJSON("GET", "/api/agent/terminal/"+sessionID+"/stdin", nil, 20*time.Second)
			if code == 404 || code == 410 {
				return
			}
			if code != 200 || data == nil {
				time.Sleep(500 * time.Millisecond)
				continue
			}
			mtype, _ := data["type"].(string)
			switch mtype {
			case "input":
				if text, _ := data["data"].(string); text != "" {
					cleaned := daRespRe.ReplaceAllString(text, "")
					if cleaned != "" {
						_, _ = ptmx.Write([]byte(cleaned))
					}
				}
			case "resize":
				cols := asInt(data["cols"], 80)
				rows := asInt(data["rows"], 24)
				_ = pty.Setsize(ptmx, &pty.Winsize{
					Rows: uint16(rows),
					Cols: uint16(cols),
				})
			}
		}
	}()

	<-stopCh

	if cmd.Process != nil {
		if pgid, err := unix.Getpgid(cmd.Process.Pid); err == nil {
			_ = unix.Kill(-pgid, unix.SIGTERM)
			time.Sleep(300 * time.Millisecond)
			_ = unix.Kill(-pgid, unix.SIGKILL)
		} else {
			_ = cmd.Process.Kill()
		}
		_, _ = cmd.Process.Wait()
	}

	client.DoJSON("POST", "/api/agent/terminal/"+sessionID+"/close", nil, 5*time.Second)
}

func asInt(v any, def int) int {
	switch n := v.(type) {
	case float64:
		return int(n)
	case int:
		return n
	case string:
		if x, err := strconv.Atoi(n); err == nil {
			return x
		}
	}
	return def
}

func isTerminalBusy(ptmx *os.File, shellPGID int) bool {
	if shellPGID <= 0 {
		return false
	}
	raw, err := ptmx.SyscallConn()
	if err != nil {
		return false
	}
	var fgPGID int
	var ioctlErr error
	if ctrlErr := raw.Control(func(fd uintptr) {
		fgPGID, ioctlErr = unix.IoctlGetInt(int(fd), unix.TIOCGPGRP)
	}); ctrlErr != nil || ioctlErr != nil {
		return false
	}
	return fgPGID > 0 && fgPGID != shellPGID
}
