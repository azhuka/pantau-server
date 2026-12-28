package controlws

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/coder/websocket"

	"pantau-agent/internal/config"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/interactive"
)

func TestBuildWSURL(t *testing.T) {
	if got := BuildWSURL("https://monitor.example.com/"); got != "wss://monitor.example.com/api/agent/control/ws" {
		t.Fatalf("unexpected wss url: %s", got)
	}
	if got := BuildWSURL("http://127.0.0.1:8401"); got != "ws://127.0.0.1:8401/api/agent/control/ws" {
		t.Fatalf("unexpected ws url: %s", got)
	}
}

func TestRunLoopFileReqAndTerminalRoundTrip(t *testing.T) {
	interactive.ShellCommandOverride = []string{"/bin/sh"}
	defer func() { interactive.ShellCommandOverride = nil }()

	receivedKey := make(chan string, 1)
	fileResCh := make(chan map[string]any, 1)
	termOutCh := make(chan string, 16)
	termClosedCh := make(chan string, 1)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/agent/control/ws" {
			http.NotFound(w, r)
			return
		}
		receivedKey <- r.Header.Get("X-Api-Key")
		c, err := websocket.Accept(w, r, nil)
		if err != nil {
			return
		}
		defer c.CloseNow()

		ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
		defer cancel()

		// 1. Send blocked file_req to verify guardrail & fast WS response
		reqFrame, _ := json.Marshal(map[string]any{
			"type":   "file_req",
			"id":     "req-1",
			"action": "ls",
			"params": map[string]any{"path": "/etc/pantau/config.json"},
		})
		if err := c.Write(ctx, websocket.MessageText, reqFrame); err != nil {
			t.Errorf("write file_req failed: %v", err)
			return
		}

		// 2. Open terminal session, send echo command, then close
		openFrame, _ := json.Marshal(map[string]any{
			"type":       "term_open",
			"session_id": "sess-1",
		})
		if err := c.Write(ctx, websocket.MessageText, openFrame); err != nil {
			t.Errorf("write term_open failed: %v", err)
			return
		}

		inFrame, _ := json.Marshal(map[string]any{
			"type":       "term_stdin",
			"session_id": "sess-1",
			"msg":        map[string]any{"type": "input", "data": "echo WS_PTY_OK\r"},
		})
		_ = c.Write(ctx, websocket.MessageText, inFrame)

		go func() {
			time.Sleep(400 * time.Millisecond)
			closeFrame, _ := json.Marshal(map[string]any{
				"type":       "term_close",
				"session_id": "sess-1",
			})
			_ = c.Write(ctx, websocket.MessageText, closeFrame)
		}()

		for {
			_, raw, err := c.Read(ctx)
			if err != nil {
				t.Logf("server Read err: %v", err)
				return
			}
			var msg map[string]any
			if json.Unmarshal(raw, &msg) != nil {
				continue
			}
			t.Logf("server got frame: type=%v", msg["type"])
			switch msg["type"] {
			case "file_res":
				fileResCh <- msg
			case "term_stdout":
				if chunk, _ := msg["chunk"].(string); chunk != "" {
					termOutCh <- chunk
				}
			case "term_closed":
				if sid, _ := msg["session_id"].(string); sid != "" {
					termClosedCh <- sid
					return
				}
			}
		}
	}))
	defer srv.Close()

	client := httpclient.New(config.Config{
		ServerURL: srv.URL,
		APIKey:    "test-agent-key-123",
	})

	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
	defer cancel()
	go RunLoop(ctx, client)

	if key := <-receivedKey; key != "test-agent-key-123" {
		t.Fatalf("expected X-Api-Key test-agent-key-123, got %q", key)
	}

	fres := <-fileResCh
	if fres["id"] != "req-1" {
		t.Fatalf("expected file_res id req-1, got %v", fres["id"])
	}
	resultMap, _ := fres["result"].(map[string]any)
	if okVal, _ := resultMap["ok"].(bool); okVal {
		t.Fatalf("expected protected path to be denied, got ok=true")
	}

	select {
	case sid := <-termClosedCh:
		if sid != "sess-1" {
			t.Fatalf("expected term_closed sess-1, got %q", sid)
		}
	case <-time.After(4 * time.Second):
		t.Fatal("timed out waiting for term_closed")
	}

	var combined strings.Builder
	for {
		select {
		case c := <-termOutCh:
			combined.WriteString(c)
		default:
			if !strings.Contains(combined.String(), "WS_PTY_OK") {
				t.Fatalf("expected PTY output to contain WS_PTY_OK, got %q", combined.String())
			}
			return
		}
	}
}

func TestReopenSameSessionIDDoesNotDeleteNewSession(t *testing.T) {
	interactive.ShellCommandOverride = []string{"/bin/sh"}
	defer func() { interactive.ShellCommandOverride = nil }()

	termOutCh := make(chan string, 32)
	termClosedCh := make(chan string, 4)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/api/agent/control/ws" {
			http.NotFound(w, r)
			return
		}
		c, err := websocket.Accept(w, r, nil)
		if err != nil {
			return
		}
		defer c.CloseNow()

		ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
		defer cancel()

		send := func(m map[string]any) {
			raw, _ := json.Marshal(m)
			_ = c.Write(ctx, websocket.MessageText, raw)
		}

		// Open sess-dup twice back-to-back, then send stdin to the second session.
		send(map[string]any{"type": "term_open", "session_id": "sess-dup"})
		time.Sleep(50 * time.Millisecond)
		send(map[string]any{"type": "term_open", "session_id": "sess-dup"})
		time.Sleep(400 * time.Millisecond) // allow old session's onClose to run
		send(map[string]any{
			"type":       "term_stdin",
			"session_id": "sess-dup",
			"msg":        map[string]any{"type": "input", "data": "echo NEW_SESS_ALIVE\r"},
		})

		go func() {
			time.Sleep(500 * time.Millisecond)
			send(map[string]any{"type": "term_close", "session_id": "sess-dup"})
		}()

		for {
			_, raw, err := c.Read(ctx)
			if err != nil {
				return
			}
			var msg map[string]any
			if json.Unmarshal(raw, &msg) != nil {
				continue
			}
			switch msg["type"] {
			case "term_stdout":
				if chunk, _ := msg["chunk"].(string); chunk != "" {
					termOutCh <- chunk
				}
			case "term_closed":
				if sid, _ := msg["session_id"].(string); sid != "" {
					termClosedCh <- sid
				}
			}
		}
	}))
	defer srv.Close()

	client := httpclient.New(config.Config{
		ServerURL: srv.URL,
		APIKey:    "test-agent-key-reopen",
	})

	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
	defer cancel()
	go RunLoop(ctx, client)

	deadline := time.After(4 * time.Second)
	var combined strings.Builder
	for !strings.Contains(combined.String(), "NEW_SESS_ALIVE") {
		select {
		case c := <-termOutCh:
			combined.WriteString(c)
		case <-deadline:
			t.Fatalf("new session was lost after reopen; output=%q", combined.String())
		}
	}
	<-termClosedCh
}
