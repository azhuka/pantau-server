package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"strings"
	"sync"
	"syscall"
	"time"

	"pantau-agent/internal/commands"
	"pantau-agent/internal/config"
	"pantau-agent/internal/controlws"
	"pantau-agent/internal/httpclient"
	"pantau-agent/internal/interactive"
	"pantau-agent/internal/logs"
	"pantau-agent/internal/packages"
	"pantau-agent/internal/report"
)

var (
	runOnceMu sync.Mutex
	stateMu   sync.Mutex
	prevSvcs  = map[int]string{}
	lastPkgSig string
	tickCount  int
)

func runOnce(client *httpclient.Client, forceSlow bool) bool {
	runOnceMu.Lock()
	defer runOnceMu.Unlock()

	curSig := packages.PackageStateSignature()
	stateMu.Lock()
	pkgChanged := lastPkgSig != "" && curSig != lastPkgSig
	if pkgChanged || lastPkgSig == "" {
		lastPkgSig = curSig
	}
	refreshApt := forceSlow || pkgChanged || (tickCount%6 == 2)
	tickCount++
	stateMu.Unlock()

	payload := report.Build(refreshApt, pkgChanged)

	stateMu.Lock()
	for _, svc := range payload.Services {
		if prev, ok := prevSvcs[svc.Port]; ok && prev != svc.Status {
			fmt.Printf("[CHANGE] %s:%d %s -> %s\n", svc.ServiceName, svc.Port, prev, svc.Status)
		}
		prevSvcs[svc.Port] = svc.Status
	}
	stateMu.Unlock()

	return report.Send(client, payload)
}

func main() {
	once := flag.Bool("once", false, "Run a single telemetry cycle and exit")
	dryRun := flag.Bool("dry-run", false, "Print /api/report JSON payload to stdout without sending")
	cfgPath := flag.String("config", "", "Path to config.json (default: /etc/pantau/config.json)")
	flag.Parse()

	if *dryRun {
		payload := report.Build(true, false)
		enc := json.NewEncoder(os.Stdout)
		enc.SetIndent("", "  ")
		if err := enc.Encode(payload); err != nil {
			fmt.Fprintf(os.Stderr, "[FATAL] Failed to encode payload: %v\n", err)
			os.Exit(1)
		}
		return
	}

	fmt.Println("============================================================")
	fmt.Printf("  Pantau Agent (Go) v%s\n", config.AgentVersion)
	fmt.Println("============================================================")

	cfg, err := config.Load(*cfgPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "[FATAL] %v\n", err)
		os.Exit(1)
	}

	if strings.HasPrefix(cfg.ServerURL, "http://") &&
		!strings.Contains(cfg.ServerURL, "127.0.0.1") &&
		!strings.Contains(cfg.ServerURL, "localhost") {
		fmt.Printf("[SECURITY WARNING] server_url uses HTTP (not HTTPS): %s\n", cfg.ServerURL)
	}

	client := httpclient.New(cfg)
	if *once {
		if !runOnce(client, true) {
			os.Exit(1)
		}
		fmt.Println("[OK] Single report sent")
		return
	}

	logHandlers := logs.Handlers{
		RunAPT:   interactive.RunAPT,
		RunShell: interactive.RunShell,
	}

	// Background workers
	go func() {
		for {
			if commands.PollAndExecute(client) {
				time.Sleep(300 * time.Millisecond)
				runOnce(client, false)
			}
			time.Sleep(1 * time.Second)
		}
	}()

	go func() {
		for {
			logs.PollAndExecute(client, logHandlers)
			time.Sleep(1 * time.Second)
		}
	}()

	controlCtx, controlCancel := context.WithCancel(context.Background())
	defer controlCancel()
	go controlws.RunLoop(controlCtx, client)

	go func() {
		time.Sleep(15 * time.Second)
		for {
			if packages.RefreshIndexIfStale(6 * time.Hour) {
				runOnce(client, true)
			}
			time.Sleep(30 * time.Minute)
		}
	}()

	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, syscall.SIGINT, syscall.SIGTERM)

	// Initial report immediately
	runOnce(client, true)

	ticker := time.NewTicker(time.Duration(cfg.IntervalSeconds) * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-ticker.C:
			runOnce(client, false)
		case sig := <-sigCh:
			fmt.Printf("\n[INFO] Received %s, shutting down pantau-agent...\n", sig)
			controlCancel()
			return
		}
	}
}
