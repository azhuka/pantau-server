package httpclient

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strings"
	"time"

	"pantau-agent/internal/config"
)

func noCrossOriginRedirect(req *http.Request, via []*http.Request) error {
	if len(via) >= 5 {
		return errors.New("stopped after 5 redirects")
	}
	if len(via) > 0 && !strings.EqualFold(req.URL.Host, via[0].URL.Host) {
		return errors.New("refusing cross-origin redirect with API key")
	}
	return nil
}

// Client wraps HTTP JSON communication with pantau-server.
type Client struct {
	baseURL string
	apiKey  string
	http    *http.Client
}

// BaseURL returns the configured server base URL without trailing slash.
func (c *Client) BaseURL() string {
	return c.baseURL
}

// APIKey returns the configured agent API key.
func (c *Client) APIKey() string {
	return c.apiKey
}

// New creates a new Client from agent Config.
func New(cfg config.Config) *Client {
	return &Client{
		baseURL: strings.TrimRight(cfg.ServerURL, "/"),
		apiKey:  cfg.APIKey,
		http: &http.Client{
			Timeout:       10 * time.Second,
			CheckRedirect: noCrossOriginRedirect,
		},
	}
}

// DoJSON performs an HTTP JSON request with API key and returns (statusCode, decodedBody).
// On network/transport failure, statusCode is 0.
func (c *Client) DoJSON(method, path string, data any, timeout time.Duration) (int, map[string]any) {
	var bodyReader io.Reader
	if data != nil {
		raw, err := json.Marshal(data)
		if err != nil {
			return 0, map[string]any{}
		}
		bodyReader = bytes.NewReader(raw)
	}

	req, err := http.NewRequest(method, c.baseURL+path, bodyReader)
	if err != nil {
		return 0, map[string]any{}
	}
	req.Header.Set("User-Agent", "AgentPantau/"+config.AgentVersion)
	req.Header.Set("X-Agent-Runtime", "go")
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Api-Key", c.apiKey)

	client := c.http
	if timeout > 0 && timeout != c.http.Timeout {
		client = &http.Client{Timeout: timeout, CheckRedirect: noCrossOriginRedirect}
	}

	resp, err := client.Do(req)
	if err != nil {
		return 0, map[string]any{}
	}
	defer resp.Body.Close()

	rawResp, err := io.ReadAll(io.LimitReader(resp.Body, 80<<20))
	if err != nil || len(bytes.TrimSpace(rawResp)) == 0 {
		return resp.StatusCode, map[string]any{}
	}

	var out map[string]any
	if err := json.Unmarshal(rawResp, &out); err != nil || out == nil {
		return resp.StatusCode, map[string]any{}
	}
	return resp.StatusCode, out
}

// DownloadBytes performs an authenticated GET request and returns raw response bytes and status code.
func (c *Client) DownloadBytes(path string, timeout time.Duration) ([]byte, int, error) {
	req, err := http.NewRequest(http.MethodGet, c.baseURL+path, nil)
	if err != nil {
		return nil, 0, err
	}
	req.Header.Set("User-Agent", "AgentPantau/"+config.AgentVersion)
	req.Header.Set("X-Agent-Runtime", "go")
	req.Header.Set("X-Api-Key", c.apiKey)

	client := c.http
	if timeout > 0 && timeout != c.http.Timeout {
		client = &http.Client{Timeout: timeout, CheckRedirect: noCrossOriginRedirect}
	}
	resp, err := client.Do(req)
	if err != nil {
		return nil, 0, err
	}
	defer resp.Body.Close()

	data, err := io.ReadAll(io.LimitReader(resp.Body, 64<<20))
	return data, resp.StatusCode, err
}
