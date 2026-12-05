package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/signal"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const (
	appVersion       = "0.1.0"
	defaultHubAddr   = "127.0.0.1:17940"
	defaultRefreshS  = 60
	defaultQueryMs   = 2500
	defaultDialMs    = 500
	shutdownWaitTime = 5 * time.Second
)

func main() {
	os.Exit(runCLI(os.Args[1:], os.Stdout, os.Stderr))
}

func runCLI(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printUsage(stderr)
		return 2
	}

	switch args[0] {
	case "serve":
		return runServe(args[1:], stdout, stderr)
	case "query":
		return runQuery(args[1:], stdout, stderr)
	case "daemons":
		return runDaemons(args[1:], stdout, stderr)
	case "version", "-v", "--version":
		fmt.Fprintf(stdout, "vault-hub %s (%s %s/%s)\n", appVersion, runtime.Version(), runtime.GOOS, runtime.GOARCH)
		return 0
	case "help", "-h", "--help":
		printUsage(stdout)
		return 0
	default:
		fmt.Fprintf(stderr, "unknown subcommand: %q\n\n", args[0])
		printUsage(stderr)
		return 2
	}
}

func printUsage(w io.Writer) {
	fmt.Fprintln(w, "vault-hub — Zero-dependency Go unified control-plane & cache hub for Obsidian vault")
	fmt.Fprintln(w)
	fmt.Fprintln(w, "Usage:")
	fmt.Fprintln(w, "  vault-hub serve   [--addr 127.0.0.1:17940] [--refresh-sec 60] [--watch-raw-guard=true] [--raw-guard-interval 15] [--watch-syncthing=true] [--syncthing-interval 60]")
	fmt.Fprintln(w, "  vault-hub query   [--addr 127.0.0.1:17940] [--timeout-ms 2500] [--method GET|POST] <path-and-query>")
	fmt.Fprintln(w, "  vault-hub daemons [--json]")
	fmt.Fprintln(w, "  vault-hub version")
}

// secondsFlag parses either integer seconds (e.g. "15") or a Go duration (e.g. "15s").
type secondsFlag struct {
	d time.Duration
}

func newSecondsFlag(def time.Duration) secondsFlag {
	return secondsFlag{d: def}
}

func (f *secondsFlag) String() string {
	if f.d%time.Second == 0 {
		return strconv.FormatInt(int64(f.d/time.Second), 10)
	}
	return f.d.String()
}

func (f *secondsFlag) Set(raw string) error {
	s := strings.TrimSpace(raw)
	if s == "" {
		return errors.New("interval must not be empty")
	}
	if secs, err := strconv.Atoi(s); err == nil {
		if secs < 0 {
			return errors.New("interval must be >= 0")
		}
		f.d = time.Duration(secs) * time.Second
		return nil
	}
	d, err := time.ParseDuration(s)
	if err != nil {
		return fmt.Errorf("invalid interval %q: %w", raw, err)
	}
	if d < 0 {
		return errors.New("interval must be >= 0")
	}
	f.d = d
	return nil
}

// isLoopbackAddr validates that addr explicitly binds to a loopback interface
// (127.0.0.1, localhost, or ::1) so the control plane is never exposed externally.
func isLoopbackAddr(addr string) bool {
	host, port, err := net.SplitHostPort(strings.TrimSpace(addr))
	if err != nil || host == "" || port == "" {
		return false
	}
	if strings.EqualFold(host, "localhost") {
		return true
	}
	ip := net.ParseIP(host)
	return ip != nil && ip.IsLoopback()
}

func runServe(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("serve", flag.ContinueOnError)
	fs.SetOutput(stderr)
	addr := fs.String("addr", defaultHubAddr, "loopback listen address")
	refreshSec := fs.Int("refresh-sec", defaultRefreshS, "background cache refresh interval in seconds (0 disables ticker)")
	watchRawGuard := fs.Bool("watch-raw-guard", true, "enable embedded raw-guard background watcher")
	rawGuardInterval := newSecondsFlag(defaultRawGuardIntervalSec * time.Second)
	fs.Var(&rawGuardInterval, "raw-guard-interval", "raw-guard poll interval in seconds (or duration e.g. 15s)")
	watchSyncthing := fs.Bool("watch-syncthing", true, "enable embedded Syncthing health & .stignore watcher")
	syncthingInterval := newSecondsFlag(defaultSyncthingIntervalSec * time.Second)
	fs.Var(&syncthingInterval, "syncthing-interval", "Syncthing health poll interval in seconds (or duration e.g. 60s)")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if !isLoopbackAddr(*addr) {
		fmt.Fprintf(stderr, "error: --addr %q must be a loopback address (e.g. 127.0.0.1:17940)\n", *addr)
		return 2
	}
	if *refreshSec < 0 {
		fmt.Fprintln(stderr, "error: --refresh-sec must be >= 0")
		return 2
	}

	vaultRoot, err := findVaultRoot("")
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}
	vaultRsPath, err := findVaultRs(vaultRoot)
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	watcherCfg := WatcherConfig{
		EnableRawGuard:     *watchRawGuard,
		RawGuardInterval:   rawGuardInterval.d,
		EnableSyncthing:    *watchSyncthing,
		SyncthingInterval:  syncthingInterval.d,
		SyncthingHealthURL: defaultSyncthingHealthURL,
	}

	hub := NewHub(vaultRoot, vaultRsPath)
	hub.Watchers = NewWatcherManager(vaultRoot, hub.Runner, watcherCfg)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	// Kick off initial parallel snapshot load and embedded watchers immediately
	// without blocking listener bind.
	hub.TriggerAsyncRefresh(ctx)
	hub.Watchers.Start(ctx)

	if *refreshSec > 0 {
		interval := time.Duration(*refreshSec) * time.Second
		go func() {
			ticker := time.NewTicker(interval)
			defer ticker.Stop()
			for {
				select {
				case <-ctx.Done():
					return
				case <-ticker.C:
					hub.TriggerAsyncRefresh(ctx)
				}
			}
		}()
	}

	ln, err := net.Listen("tcp", *addr)
	if err != nil {
		stop()
		shutCtx, cancel := context.WithTimeout(context.Background(), shutdownWaitTime)
		defer cancel()
		hub.Watchers.WaitWithContext(shutCtx)
		fmt.Fprintf(stderr, "error: failed to bind %s: %v\n", *addr, err)
		return 1
	}

	srv := &http.Server{
		Handler:           NewMux(hub),
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       60 * time.Second,
		MaxHeaderBytes:    1 << 20,
	}

	fmt.Fprintf(stdout, "vault-hub %s listening on http://%s (vault=%s, refresh=%ds, raw_guard=%v/%s, syncthing=%v/%s)\n",
		appVersion, ln.Addr().String(), vaultRoot, *refreshSec,
		watcherCfg.EnableRawGuard, watcherCfg.RawGuardInterval,
		watcherCfg.EnableSyncthing, watcherCfg.SyncthingInterval)

	errCh := make(chan error, 1)
	go func() {
		if err := srv.Serve(ln); err != nil && !errors.Is(err, http.ErrServerClosed) {
			errCh <- err
		}
		close(errCh)
	}()

	select {
	case <-ctx.Done():
		shutCtx, cancel := context.WithTimeout(context.Background(), shutdownWaitTime)
		defer cancel()
		_ = srv.Shutdown(shutCtx)
		hub.Watchers.WaitWithContext(shutCtx)
		return 0
	case serveErr := <-errCh:
		stop()
		shutCtx, cancel := context.WithTimeout(context.Background(), shutdownWaitTime)
		defer cancel()
		hub.Watchers.WaitWithContext(shutCtx)
		if serveErr != nil {
			fmt.Fprintf(stderr, "error: server stopped: %v\n", serveErr)
			return 1
		}
		return 0
	}
}

// normalizeQueryArgs allows flags like --addr to appear either before or after <path>.
func normalizeQueryArgs(args []string) []string {
	var flags, positional []string
	for i := 0; i < len(args); i++ {
		tok := args[i]
		if strings.HasPrefix(tok, "-") {
			flags = append(flags, tok)
			if !strings.Contains(tok, "=") && i+1 < len(args) {
				flags = append(flags, args[i+1])
				i++
			}
		} else {
			positional = append(positional, tok)
		}
	}
	return append(flags, positional...)
}

func runQuery(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("query", flag.ContinueOnError)
	fs.SetOutput(stderr)
	addr := fs.String("addr", defaultHubAddr, "hub listen address")
	timeoutMs := fs.Int("timeout-ms", defaultQueryMs, "HTTP request timeout in milliseconds")
	method := fs.String("method", "", "HTTP method override (defaults to POST for /refresh and /watchers/raw-guard-sync, else GET)")
	if err := fs.Parse(normalizeQueryArgs(args)); err != nil {
		return 2
	}
	if fs.NArg() < 1 {
		fmt.Fprintln(stderr, "usage: vault-hub query [--addr 127.0.0.1:17940] <path-and-query>")
		return 2
	}
	if *timeoutMs <= 0 {
		*timeoutMs = defaultQueryMs
	}

	targetPath := strings.TrimSpace(fs.Arg(0))
	if !strings.HasPrefix(targetPath, "/") {
		targetPath = "/" + targetPath
	}

	httpMethod := strings.ToUpper(strings.TrimSpace(*method))
	if httpMethod == "" {
		if targetPath == "/refresh" ||
			strings.HasPrefix(targetPath, "/refresh?") ||
			targetPath == "/watchers/raw-guard-sync" ||
			strings.HasPrefix(targetPath, "/watchers/raw-guard-sync?") {
			httpMethod = http.MethodPost
		} else {
			httpMethod = http.MethodGet
		}
	}

	dialTimeout := time.Duration(defaultDialMs) * time.Millisecond
	reqTimeout := time.Duration(*timeoutMs) * time.Millisecond
	if reqTimeout < dialTimeout {
		dialTimeout = reqTimeout
	}

	client := &http.Client{
		Timeout: reqTimeout,
		Transport: &http.Transport{
			DialContext: (&net.Dialer{Timeout: dialTimeout}).DialContext,
		},
	}

	urlStr := "http://" + strings.TrimSpace(*addr) + targetPath
	req, err := http.NewRequest(httpMethod, urlStr, nil)
	if err != nil {
		_ = json.NewEncoder(stdout).Encode(map[string]any{
			"ok":          false,
			"hub_running": false,
			"error":       err.Error(),
		})
		return 1
	}

	resp, err := client.Do(req)
	if err != nil {
		_ = json.NewEncoder(stdout).Encode(map[string]any{
			"ok":          false,
			"hub_running": false,
			"addr":        *addr,
			"error":       err.Error(),
		})
		return 1
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		_ = json.NewEncoder(stdout).Encode(map[string]any{
			"ok":          false,
			"hub_running": true,
			"error":       err.Error(),
		})
		return 1
	}

	_, _ = stdout.Write(body)
	if len(body) == 0 || body[len(body)-1] != '\n' {
		_, _ = stdout.Write([]byte{'\n'})
	}
	if resp.StatusCode >= 200 && resp.StatusCode < 300 {
		return 0
	}
	return 1
}

func runDaemons(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("daemons", flag.ContinueOnError)
	fs.SetOutput(stderr)
	asJSON := fs.Bool("json", false, "output JSON report")
	if err := fs.Parse(args); err != nil {
		return 2
	}

	vaultRoot, _ := findVaultRoot("")
	report, err := InspectDaemons(context.Background(), vaultRoot)
	if err != nil {
		if *asJSON {
			_ = json.NewEncoder(stdout).Encode(map[string]any{
				"ok":    false,
				"error": err.Error(),
			})
		} else {
			fmt.Fprintf(stderr, "error: %v\n", err)
		}
		return 1
	}

	if *asJSON {
		enc := json.NewEncoder(stdout)
		enc.SetEscapeHTML(false)
		enc.SetIndent("", "  ")
		_ = enc.Encode(report)
		return 0
	}

	fmt.Fprintf(stdout, "Vault Daemons (%d total | python=%d (%.1f MB) | total=%.1f MB | alerts(>%.0f MB)=%d)\n",
		report.Count, report.PythonCount, report.TotalPythonRAMMB, report.TotalRAMMB, report.ThresholdMB, report.HighRAMCount)
	fmt.Fprintf(stdout, "%-7s %-14s %8s  %-6s  %s\n", "PID", "NAME", "RAM(MB)", "ALERT", "SCRIPT")
	for _, p := range report.Processes {
		alertStr := "-"
		if p.HighRAMAlert {
			alertStr = "HIGH!"
		}
		fmt.Fprintf(stdout, "%-7d %-14s %8.1f  %-6s  %s\n", p.PID, p.Name, p.RAMMB, alertStr, p.Script)
	}
	return 0
}
