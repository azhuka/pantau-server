package interactive

import (
	"errors"
	"io"
	"os"
	"os/exec"
	"regexp"
	"sync"
	"time"

	"github.com/creack/pty"
	"golang.org/x/sys/unix"

	"pantau-agent/internal/accounts"
	"pantau-agent/internal/config"
)

var (
	daQueryRe = regexp.MustCompile(`\x1b\[c|\x1b\[0c|\x1b\[>c|\x1b\[>0c|\x1b\[>q|\x1b\]1[01];\?(?:\x07|\x1b\\)`)
	daRespRe  = regexp.MustCompile(`\x1b\[[?>!][0-9;]*c|\x1b\[\??[0-9]+;[0-9]+R|\x1b\[[0-9]+n|\x1b\](?:10|11);[^\x07\x1b]*(?:\x07|\x1b\\)`)
)

// PTYSession represents an active interactive PTY shell session.
type PTYSession struct {
	sessionID string
	cmd       *exec.Cmd
	ptmx      *os.File
	stopCh    chan struct{}
	stopOnce  sync.Once
}

// ShellCommandOverride allows tests to run a local shell without invoking sudo pantau-shell.
var ShellCommandOverride []string

// StartPTYSession spawns a PTY shell and streams stdout/busy updates until closed.
func StartPTYSession(sessionID string, onStdout func(chunk string, busy bool), onClose func()) (*PTYSession, error) {
	var cmd *exec.Cmd
	if len(ShellCommandOverride) > 0 {
		cmd = exec.Command(ShellCommandOverride[0], ShellCommandOverride[1:]...)
	} else if _, err := os.Stat(config.PantauShellCmd); err == nil {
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
		return nil, err
	}

	accounts.RegisterWebTerminal(sessionID, accounts.WebTermSession{
		User: "operator",
		TTY:  ptmx.Name(),
		Time: time.Now().Format("2006-01-02 15:04:05"),
		PID:  cmd.Process.Pid,
	})

	sess := &PTYSession{
		sessionID: sessionID,
		cmd:       cmd,
		ptmx:      ptmx,
		stopCh:    make(chan struct{}),
	}

	// Reader goroutine: PTY -> callback
	go func() {
		defer sess.Close()
		defer func() {
			accounts.UnregisterWebTerminal(sessionID)
			if cmd.Process != nil {
				if pgid, gerr := unix.Getpgid(cmd.Process.Pid); gerr == nil {
					_ = unix.Kill(-pgid, unix.SIGTERM)
					time.Sleep(300 * time.Millisecond)
					_ = unix.Kill(-pgid, unix.SIGKILL)
				} else {
					_ = cmd.Process.Kill()
				}
				_, _ = cmd.Process.Wait()
			}
			_ = ptmx.Close()
			if onClose != nil {
				onClose()
			}
		}()

		buf := make([]byte, 4096)
		shellPGID, _ := unix.Getpgid(cmd.Process.Pid)
		lastBusy := false
		lastBusyCheck := time.Now()
		for {
			select {
			case <-sess.stopCh:
				return
			default:
			}
			_ = ptmx.SetReadDeadline(time.Now().Add(200 * time.Millisecond))
			n, rerr := ptmx.Read(buf)
			if n > 0 {
				chunk := daQueryRe.ReplaceAllString(string(buf[:n]), "")
				if chunk != "" {
					currBusy := isTerminalBusy(ptmx, shellPGID)
					lastBusy = currBusy
					lastBusyCheck = time.Now()
					if onStdout != nil {
						onStdout(chunk, currBusy)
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
							if onStdout != nil {
								onStdout("", currBusy)
							}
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

	return sess, nil
}

// WriteInput filters terminal DA responses and writes operator input to the PTY.
func (s *PTYSession) WriteInput(text string) {
	if s == nil || text == "" {
		return
	}
	cleaned := daRespRe.ReplaceAllString(text, "")
	if cleaned != "" {
		_, _ = s.ptmx.Write([]byte(cleaned))
	}
}

// Resize updates the PTY window dimensions.
func (s *PTYSession) Resize(cols, rows int) {
	if s == nil {
		return
	}
	if cols <= 0 {
		cols = 80
	}
	if rows <= 0 {
		rows = 24
	}
	_ = pty.Setsize(s.ptmx, &pty.Winsize{
		Rows: uint16(rows),
		Cols: uint16(cols),
	})
}

// Close signals the PTY session to terminate and stops the child process group so PTY Read unblocks.
func (s *PTYSession) Close() {
	if s == nil {
		return
	}
	s.stopOnce.Do(func() {
		close(s.stopCh)
		if s.cmd != nil && s.cmd.Process != nil {
			if pgid, err := unix.Getpgid(s.cmd.Process.Pid); err == nil {
				_ = unix.Kill(-pgid, unix.SIGTERM)
				go func(p int) {
					time.Sleep(150 * time.Millisecond)
					_ = unix.Kill(-p, unix.SIGKILL)
				}(pgid)
			} else {
				_ = s.cmd.Process.Kill()
			}
		}
	})
}

// Done returns a channel closed when the PTY session stops.
func (s *PTYSession) Done() <-chan struct{} {
	return s.stopCh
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
