package controlws

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/coder/websocket"

	"pantau-agent/internal/config"
	"pantau-agent/internal/filemgr"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/interactive"
)

const (
	maxConcurrentFileReqs = 8
	maxConcurrentPTYSess  = 8
)

// BuildWSURL converts an HTTP/HTTPS server base URL into the agent control WebSocket URL.
func BuildWSURL(baseURL string) string {
	trimmed := strings.TrimRight(strings.TrimSpace(baseURL), "/")
	if strings.HasPrefix(trimmed, "https://") {
		return "wss://" + strings.TrimPrefix(trimmed, "https://") + "/api/agent/control/ws"
	}
	if strings.HasPrefix(trimmed, "http://") {
		return "ws://" + strings.TrimPrefix(trimmed, "http://") + "/api/agent/control/ws"
	}
	return "ws://" + trimmed + "/api/agent/control/ws"
}

// RunLoop maintains a persistent multiplexed WebSocket control tunnel to pantau-server.
func RunLoop(ctx context.Context, client *httpclient.Client) {
	backoff := 1 * time.Second
	const maxBackoff = 30 * time.Second

	for {
		if ctx.Err() != nil {
			return
		}
		connectedAt := time.Now()
		authErr := runSession(ctx, client)
		if ctx.Err() != nil {
			return
		}
		if time.Since(connectedAt) > 5*time.Second {
			backoff = 1 * time.Second
		}
		wait := backoff
		if authErr {
			wait = 10 * time.Second
		} else {
			backoff *= 2
			if backoff > maxBackoff {
				backoff = maxBackoff
			}
		}

		select {
		case <-ctx.Done():
			return
		case <-time.After(wait):
		}
	}
}

func runSession(parentCtx context.Context, client *httpclient.Client) bool {
	wsURL := BuildWSURL(client.BaseURL())
	headers := http.Header{}
	headers.Set("User-Agent", "AgentPantau/"+config.AgentVersion)
	headers.Set("X-Agent-Runtime", "go")
	headers.Set("X-Api-Key", client.APIKey())

	dialCtx, dialCancel := context.WithTimeout(parentCtx, 15*time.Second)
	conn, resp, err := websocket.Dial(dialCtx, wsURL, &websocket.DialOptions{
		HTTPHeader: headers,
	})
	dialCancel()
	if err != nil {
		status := 0
		if resp != nil {
			status = resp.StatusCode
		}
		fmt.Printf("[CONTROLWS] dial failed (http=%d): %v\n", status, err)
		if status == http.StatusUnauthorized || status == http.StatusForbidden {
			return true
		}
		return false
	}
	defer conn.CloseNow()
	conn.SetReadLimit(16 << 20)

	sessCtx, sessCancel := context.WithCancel(parentCtx)
	defer sessCancel()

	sendCh := make(chan map[string]any, 256)
	enqueue := func(frame map[string]any) {
		select {
		case <-sessCtx.Done():
		case sendCh <- frame:
		default:
		}
	}
	enqueueCritical := func(frame map[string]any) {
		timer := time.NewTimer(2 * time.Second)
		defer timer.Stop()
		select {
		case <-sessCtx.Done():
		case sendCh <- frame:
		case <-timer.C:
			fmt.Printf("[CONTROLWS] dropped critical frame type=%v (send queue full)\n", frame["type"])
		}
	}

	fileSem := make(chan struct{}, maxConcurrentFileReqs)
	var ptyMu sync.Mutex
	ptySessions := make(map[string]*interactive.PTYSession)
	defer func() {
		ptyMu.Lock()
		for _, s := range ptySessions {
			s.Close()
		}
		ptySessions = map[string]*interactive.PTYSession{}
		ptyMu.Unlock()
	}()

	// Writer goroutine
	errCh := make(chan error, 2)
	go func() {
		ticker := time.NewTicker(20 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-sessCtx.Done():
				errCh <- sessCtx.Err()
				return
			case <-ticker.C:
				wctx, wcancel := context.WithTimeout(sessCtx, 10*time.Second)
				err := conn.Ping(wctx)
				wcancel()
				if err != nil {
					errCh <- err
					return
				}
			case frame := <-sendCh:
				raw, merr := json.Marshal(frame)
				if merr != nil {
					continue
				}
				wctx, wcancel := context.WithTimeout(sessCtx, 10*time.Second)
				werr := conn.Write(wctx, websocket.MessageText, raw)
				wcancel()
				if werr != nil {
					errCh <- werr
					return
				}
			}
		}
	}()

	// Reader goroutine
	go func() {
		for {
			_, raw, rerr := conn.Read(sessCtx)
			if rerr != nil {
				errCh <- rerr
				return
			}
			var frame map[string]any
			if jerr := json.Unmarshal(raw, &frame); jerr != nil || frame == nil {
				continue
			}
			ftype, _ := frame["type"].(string)
			switch ftype {
			case "ping":
				enqueue(map[string]any{"type": "pong", "ts": frame["ts"]})
			case "pong":
			case "file_req":
				reqID, _ := frame["id"].(string)
				action, _ := frame["action"].(string)
				params, _ := frame["params"].(map[string]any)
				if reqID == "" || action == "" {
					continue
				}
				select {
				case fileSem <- struct{}{}:
					go func(id, act string, prm map[string]any) {
						defer func() { <-fileSem }()
						res := filemgr.ExecuteRequest(act, prm)
						enqueueCritical(map[string]any{
							"type":   "file_res",
							"id":     id,
							"result": res,
						})
					}(reqID, action, params)
				default:
					enqueueCritical(map[string]any{
						"type":   "file_res",
						"id":     reqID,
						"result": map[string]any{"ok": false, "error": "Too many concurrent file requests"},
					})
				}
			case "term_open":
				sessionID, _ := frame["session_id"].(string)
				if sessionID == "" {
					continue
				}
				ptyMu.Lock()
				if old, exists := ptySessions[sessionID]; exists {
					old.Close()
					delete(ptySessions, sessionID)
				}
				if len(ptySessions) >= maxConcurrentPTYSess {
					ptyMu.Unlock()
					enqueue(map[string]any{
						"type":       "term_stdout",
						"session_id": sessionID,
						"chunk":      "\r\n[Terminal limit reached]\r\n",
					})
					enqueueCritical(map[string]any{
						"type":       "term_closed",
						"session_id": sessionID,
					})
					continue
				}
				ptyMu.Unlock()

				var sess *interactive.PTYSession
				var serr error
				sess, serr = interactive.StartPTYSession(
					sessionID,
					func(chunk string, busy bool) {
						enqueue(map[string]any{
							"type":       "term_stdout",
							"session_id": sessionID,
							"chunk":      chunk,
							"busy":       busy,
						})
					},
					func() {
						ptyMu.Lock()
						if cur, ok := ptySessions[sessionID]; ok && cur == sess {
							delete(ptySessions, sessionID)
						}
						ptyMu.Unlock()
						enqueueCritical(map[string]any{
							"type":       "term_closed",
							"session_id": sessionID,
						})
					},
				)
				if serr != nil {
					enqueue(map[string]any{
						"type":       "term_stdout",
						"session_id": sessionID,
						"chunk":      "\r\n[Failed to open terminal: " + serr.Error() + "]\r\n",
					})
					enqueueCritical(map[string]any{
						"type":       "term_closed",
						"session_id": sessionID,
					})
					continue
				}
				if sessCtx.Err() != nil {
					sess.Close()
					continue
				}
				ptyMu.Lock()
				if sessCtx.Err() != nil {
					ptyMu.Unlock()
					sess.Close()
					continue
				}
				ptySessions[sessionID] = sess
				ptyMu.Unlock()
			case "term_stdin":
				sessionID, _ := frame["session_id"].(string)
				msg, _ := frame["msg"].(map[string]any)
				if sessionID == "" || msg == nil {
					continue
				}
				ptyMu.Lock()
				sess := ptySessions[sessionID]
				ptyMu.Unlock()
				if sess == nil {
					continue
				}
				mtype, _ := msg["type"].(string)
				switch mtype {
				case "input":
					if text, _ := msg["data"].(string); text != "" {
						sess.WriteInput(text)
					}
				case "resize":
					sess.Resize(asInt(msg["cols"], 80), asInt(msg["rows"], 24))
				}
			case "term_close":
				sessionID, _ := frame["session_id"].(string)
				if sessionID == "" {
					continue
				}
				ptyMu.Lock()
				sess := ptySessions[sessionID]
				delete(ptySessions, sessionID)
				ptyMu.Unlock()
				if sess != nil {
					sess.Close()
				}
			}
		}
	}()

	err = <-errCh
	sessCancel()
	if err != nil && parentCtx.Err() == nil {
		fmt.Printf("[CONTROLWS] session closed: %v\n", err)
	}
	return websocket.CloseStatus(err) == 4401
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
