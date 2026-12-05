package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
)

const (
	grepMaxConcurrency    = 4
	grepTimeout           = 15 * time.Second
	grepDefaultTop        = 30
	grepMaxTop            = 500
	ruskillMaxConcurrency = 2
	ruskillTimeout        = 30 * time.Second
	ruskillDefaultLimit   = 50
	liveRefreshTimeout    = 15 * time.Second
)

// Hub holds runtime state, cache, concurrency limiters, and dependencies for HTTP endpoints.
type Hub struct {
	VaultRoot   string
	VaultRsPath string
	Version     string
	StartedAt   time.Time

	Cache    *HubCache
	Watchers *WatcherManager
	Runner   CommandRunner
	DaemonFn func(ctx context.Context) (*DaemonReport, error)

	grepSem    chan struct{}
	ruskillSem chan struct{}

	refreshMu  sync.Mutex
	refreshing bool
}

// NewHub wires a Hub instance backed by vault-rs.exe and PowerShell daemon inspection.
func NewHub(vaultRoot, vaultRsPath string) *Hub {
	runner := func(ctx context.Context, args ...string) ([]byte, error) {
		return runVaultRs(ctx, vaultRoot, vaultRsPath, args...)
	}
	return &Hub{
		VaultRoot:   vaultRoot,
		VaultRsPath: vaultRsPath,
		Version:     appVersion,
		StartedAt:   time.Now(),
		Cache:       NewHubCache(runner),
		Watchers:    NewWatcherManager(vaultRoot, runner, DefaultWatcherConfig()),
		Runner:      runner,
		DaemonFn: func(ctx context.Context) (*DaemonReport, error) {
			return InspectDaemons(ctx, vaultRoot)
		},
		grepSem:    make(chan struct{}, grepMaxConcurrency),
		ruskillSem: make(chan struct{}, ruskillMaxConcurrency),
	}
}

// TriggerAsyncRefresh starts a non-overlapping background RefreshAll goroutine.
// Returns true if a new refresh was launched, or false if one is already running.
func (h *Hub) TriggerAsyncRefresh(parentCtx context.Context) bool {
	h.refreshMu.Lock()
	if h.refreshing {
		h.refreshMu.Unlock()
		return false
	}
	h.refreshing = true
	h.refreshMu.Unlock()

	go func() {
		defer func() {
			h.refreshMu.Lock()
			h.refreshing = false
			h.refreshMu.Unlock()
		}()
		ctx, cancel := context.WithTimeout(parentCtx, 30*time.Second)
		defer cancel()
		h.Cache.RefreshAll(ctx)
	}()
	return true
}

// NewMux constructs the local HTTP JSON control-plane router.
func NewMux(hub *Hub) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/health", hub.handleHealth)
	mux.HandleFunc("/id", hub.handleID)
	mux.HandleFunc("/agents-map", hub.handleAgentsMap)
	mux.HandleFunc("/home-stats", hub.handleHomeStats)
	mux.HandleFunc("/grep", hub.handleGrep)
	mux.HandleFunc("/ruskill", hub.handleRuskill)
	mux.HandleFunc("/daemons", hub.handleDaemons)
	mux.HandleFunc("/refresh", hub.handleRefresh)
	mux.HandleFunc("/control-tower", hub.handleControlTower)
	mux.HandleFunc("/route", hub.handleRoute)
	mux.HandleFunc("/watchers", hub.handleWatchers)
	mux.HandleFunc("/watchers/raw-guard-sync", hub.handleRawGuardSync)

	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		mux.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(payload)
}

func writeRawJSON(w http.ResponseWriter, status int, raw []byte) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(raw)
	if len(raw) == 0 || raw[len(raw)-1] != '\n' {
		_, _ = w.Write([]byte{'\n'})
	}
}

func writeErrorJSON(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]any{
		"ok":    false,
		"error": msg,
	})
}

func isTruthyParam(v string) bool {
	switch strings.ToLower(strings.TrimSpace(v)) {
	case "1", "true", "yes", "on":
		return true
	default:
		return false
	}
}

func acquireSem(ctx context.Context, sem chan struct{}) error {
	select {
	case sem <- struct{}{}:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func validateSafeScope(scope string) error {
	if scope == "" {
		return nil
	}
	if strings.ContainsRune(scope, 0) {
		return fmt.Errorf("scope contains null byte")
	}
	if strings.HasPrefix(scope, "-") {
		return fmt.Errorf("scope must not start with '-'")
	}
	if filepath.IsAbs(scope) || filepath.VolumeName(scope) != "" {
		return fmt.Errorf("scope must be relative to vault root")
	}
	clean := filepath.Clean(scope)
	if clean == ".." || strings.HasPrefix(clean, ".."+string(filepath.Separator)) {
		return fmt.Errorf("scope must not traverse outside vault root")
	}
	return nil
}

func validateSafeExt(ext string) error {
	if ext == "" {
		return nil
	}
	if strings.HasPrefix(ext, "-") {
		return fmt.Errorf("ext must not start with '-'")
	}
	for _, ch := range ext {
		isAllowed := (ch >= 'a' && ch <= 'z') ||
			(ch >= 'A' && ch <= 'Z') ||
			(ch >= '0' && ch <= '9') ||
			ch == '.' || ch == ',' || ch == '_' || ch == '-'
		if !isAllowed {
			return fmt.Errorf("ext contains disallowed character %q", ch)
		}
	}
	return nil
}

type healthResponse struct {
	OK            bool                  `json:"ok"`
	Version       string                `json:"version"`
	UptimeSec     float64               `json:"uptime_sec"`
	GoMemMB       float64               `json:"go_mem_mb"`
	Goroutines    int                   `json:"goroutines"`
	VaultRoot     string                `json:"vault_root"`
	VaultRsPath   string                `json:"vault_rs_path"`
	CacheAgesSec  CacheAgesSec          `json:"cache_ages_sec"`
	CachedCounts  CachedCounts          `json:"cached_counts"`
	Watchers      WatchersHealthSummary `json:"watchers"`
	RefreshErrors map[string]string     `json:"refresh_errors,omitempty"`
}

func (h *Hub) handleHealth(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	var ms runtime.MemStats
	runtime.ReadMemStats(&ms)

	now := time.Now()
	stats := h.Cache.SnapshotStats(now)
	var watcherSummary WatchersHealthSummary
	if h.Watchers != nil {
		watcherSummary = h.Watchers.HealthSummary()
	}

	writeJSON(w, http.StatusOK, healthResponse{
		OK:            true,
		Version:       h.Version,
		UptimeSec:     round1(now.Sub(h.StartedAt).Seconds()),
		GoMemMB:       round1(float64(ms.Alloc) / (1024.0 * 1024.0)),
		Goroutines:    runtime.NumGoroutine(),
		VaultRoot:     h.VaultRoot,
		VaultRsPath:   h.VaultRsPath,
		CacheAgesSec:  stats.AgesSec,
		CachedCounts:  stats.Counts,
		Watchers:      watcherSummary,
		RefreshErrors: stats.LastErrors,
	})
}

func (h *Hub) handleID(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	q := strings.TrimSpace(r.URL.Query().Get("q"))
	if q == "" {
		writeJSON(w, http.StatusBadRequest, IDLookupResult{
			OK:     false,
			Source: "go-mem-cache",
			Error:  "missing required query parameter 'q'",
		})
		return
	}
	res := h.Cache.LookupID(q)
	if !res.OK {
		writeJSON(w, http.StatusNotFound, res)
		return
	}
	writeJSON(w, http.StatusOK, res)
}

func (h *Hub) handleAgentsMap(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	fresh := isTruthyParam(r.URL.Query().Get("fresh"))
	source := "go-mem-cache"

	if fresh {
		ctx, cancel := context.WithTimeout(r.Context(), liveRefreshTimeout)
		defer cancel()
		if err := h.Cache.RefreshAgentsMap(ctx); err != nil {
			writeErrorJSON(w, http.StatusBadGateway, err.Error())
			return
		}
		source = "vault-rs-live"
	}

	raw, updatedAt, ok := h.Cache.GetAgentsMap()
	if !ok {
		ctx, cancel := context.WithTimeout(r.Context(), liveRefreshTimeout)
		defer cancel()
		if err := h.Cache.RefreshAgentsMap(ctx); err != nil {
			writeErrorJSON(w, http.StatusServiceUnavailable, err.Error())
			return
		}
		source = "vault-rs-live"
		raw, updatedAt, ok = h.Cache.GetAgentsMap()
		if !ok {
			writeErrorJSON(w, http.StatusServiceUnavailable, "agents-map cache unavailable")
			return
		}
	}

	w.Header().Set("X-Cache-Source", source)
	w.Header().Set("X-Cache-Age-Sec", strconv.FormatFloat(ageSec(time.Now(), updatedAt), 'f', 1, 64))
	writeRawJSON(w, http.StatusOK, raw)
}

func (h *Hub) handleHomeStats(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	fresh := isTruthyParam(r.URL.Query().Get("fresh"))
	source := "go-mem-cache"

	if fresh {
		ctx, cancel := context.WithTimeout(r.Context(), liveRefreshTimeout)
		defer cancel()
		if err := h.Cache.RefreshHomeStats(ctx); err != nil {
			writeErrorJSON(w, http.StatusBadGateway, err.Error())
			return
		}
		source = "vault-rs-live"
	}

	raw, updatedAt, ok := h.Cache.GetHomeStats()
	if !ok {
		ctx, cancel := context.WithTimeout(r.Context(), liveRefreshTimeout)
		defer cancel()
		if err := h.Cache.RefreshHomeStats(ctx); err != nil {
			writeErrorJSON(w, http.StatusServiceUnavailable, err.Error())
			return
		}
		source = "vault-rs-live"
		raw, updatedAt, ok = h.Cache.GetHomeStats()
		if !ok {
			writeErrorJSON(w, http.StatusServiceUnavailable, "home-stats cache unavailable")
			return
		}
	}

	w.Header().Set("X-Cache-Source", source)
	w.Header().Set("X-Cache-Age-Sec", strconv.FormatFloat(ageSec(time.Now(), updatedAt), 'f', 1, 64))
	writeRawJSON(w, http.StatusOK, raw)
}

func (h *Hub) handleGrep(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	if h.Runner == nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "vault-rs runner unavailable")
		return
	}

	q := r.URL.Query().Get("q")
	if strings.TrimSpace(q) == "" {
		writeErrorJSON(w, http.StatusBadRequest, "missing required query parameter 'q'")
		return
	}

	top := grepDefaultTop
	if topStr := strings.TrimSpace(r.URL.Query().Get("top")); topStr != "" {
		parsed, err := strconv.Atoi(topStr)
		if err != nil || parsed <= 0 {
			writeErrorJSON(w, http.StatusBadRequest, "invalid 'top' parameter (must be positive integer)")
			return
		}
		if parsed > grepMaxTop {
			parsed = grepMaxTop
		}
		top = parsed
	}

	scope := strings.TrimSpace(r.URL.Query().Get("scope"))
	if err := validateSafeScope(scope); err != nil {
		writeErrorJSON(w, http.StatusBadRequest, err.Error())
		return
	}

	ext := strings.TrimSpace(r.URL.Query().Get("ext"))
	if err := validateSafeExt(ext); err != nil {
		writeErrorJSON(w, http.StatusBadRequest, err.Error())
		return
	}

	useRegex := isTruthyParam(r.URL.Query().Get("regex"))
	caseSensitive := isTruthyParam(r.URL.Query().Get("case_sensitive"))

	ctx, cancel := context.WithTimeout(r.Context(), grepTimeout)
	defer cancel()

	if err := acquireSem(ctx, h.grepSem); err != nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "grep concurrency limit reached")
		return
	}
	defer func() { <-h.grepSem }()

	args := []string{"search-text", "--top", strconv.Itoa(top), "--json"}
	if scope != "" {
		args = append(args, "--scope", scope)
	}
	if ext != "" {
		args = append(args, "--ext", ext)
	}
	if useRegex {
		args = append(args, "--regex")
	}
	if caseSensitive {
		args = append(args, "--case-sensitive")
	}
	args = append(args, "--", q)

	started := time.Now()
	out, err := h.Runner(ctx, args...)
	if err != nil {
		writeErrorJSON(w, http.StatusBadGateway, err.Error())
		return
	}

	var hits []json.RawMessage
	if len(out) > 0 {
		if err := json.Unmarshal(out, &hits); err != nil {
			writeErrorJSON(w, http.StatusBadGateway, fmt.Sprintf("invalid search-text JSON: %v", err))
			return
		}
	}
	if hits == nil {
		hits = []json.RawMessage{}
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"ok":         true,
		"query":      q,
		"count":      len(hits),
		"elapsed_ms": time.Since(started).Milliseconds(),
		"hits":       hits,
	})
}

func (h *Hub) handleRuskill(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	if h.Runner == nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "vault-rs runner unavailable")
		return
	}

	limit := ruskillDefaultLimit
	if limitStr := strings.TrimSpace(r.URL.Query().Get("limit")); limitStr != "" {
		parsed, err := strconv.Atoi(limitStr)
		if err != nil || parsed < 0 {
			writeErrorJSON(w, http.StatusBadRequest, "invalid 'limit' parameter (must be >= 0)")
			return
		}
		limit = parsed
	}

	ctx, cancel := context.WithTimeout(r.Context(), ruskillTimeout)
	defer cancel()

	if err := acquireSem(ctx, h.ruskillSem); err != nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "ruskill concurrency limit reached")
		return
	}
	defer func() { <-h.ruskillSem }()

	started := time.Now()
	out, err := h.Runner(ctx, "audit-ruskill", "--limit", strconv.Itoa(limit), "--json", "--warn-only")
	if err != nil {
		writeErrorJSON(w, http.StatusBadGateway, err.Error())
		return
	}
	if !json.Valid(out) {
		writeErrorJSON(w, http.StatusBadGateway, "invalid audit-ruskill JSON")
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"ok":         true,
		"limit":      limit,
		"elapsed_ms": time.Since(started).Milliseconds(),
		"report":     json.RawMessage(out),
	})
}

func (h *Hub) handleDaemons(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	if h.DaemonFn == nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "daemon inspector unavailable")
		return
	}
	report, err := h.DaemonFn(r.Context())
	if err != nil {
		writeErrorJSON(w, http.StatusBadGateway, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, report)
}

func (h *Hub) handleRefresh(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed (use POST)")
		return
	}
	started := h.TriggerAsyncRefresh(context.Background())
	writeJSON(w, http.StatusAccepted, map[string]any{
		"ok":              true,
		"accepted":        true,
		"already_running": !started,
		"message":         "cache refresh scheduled",
	})
}

const (
	blunderGuardRecentLimit = 10
	blunderGuardMaxScanLine = 4 * 1024 * 1024
)

var controlTowerSkipDirs = map[string]struct{}{
	"target":        {},
	".git":          {},
	"__pycache__":   {},
	"node_modules":  {},
	"audit-wt":      {},
	".pytest_cache": {},
}

type controlTowerZoneCounts struct {
	Py      int `json:"py"`
	Rs      int `json:"rs"`
	Go      int `json:"go"`
	Mjs     int `json:"mjs"`
	Harness int `json:"harness"`
	Total   int `json:"total"`
}

type controlTowerZoneDetail struct {
	RelDir     string `json:"rel_dir"`
	Exists     bool   `json:"exists"`
	CodeFiles  int    `json:"code_files"`
	TotalFiles int    `json:"total_files"`
}

type controlTowerBinaryInfo struct {
	Path      string `json:"path"`
	Exists    bool   `json:"exists"`
	SHA12     string `json:"sha12"`
	SizeBytes int64  `json:"size_bytes"`
	ModTime   string `json:"mod_time,omitempty"`
}

type controlTowerBinaries struct {
	VaultRsExe    controlTowerBinaryInfo `json:"vault_rs_exe"`
	VaultAccelPyd controlTowerBinaryInfo `json:"vault_accel_pyd"`
	VaultHubExe   controlTowerBinaryInfo `json:"vault_hub_exe"`
}

type blunderGuardEventSummary struct {
	Timestamp string `json:"timestamp,omitempty"`
	Rail      string `json:"rail,omitempty"`
	Decision  string `json:"decision,omitempty"`
	Tool      string `json:"tool,omitempty"`
	Target    string `json:"target,omitempty"`
	Reason    string `json:"reason,omitempty"`
}

type blunderGuardStats struct {
	Exists       bool                       `json:"exists"`
	Path         string                     `json:"path,omitempty"`
	TotalEvents  int                        `json:"total_events"`
	BlockedCount int                        `json:"blocked_count"`
	WarnCount    int                        `json:"warn_count"`
	ByRail       map[string]int             `json:"by_rail"`
	Recent       []blunderGuardEventSummary `json:"recent"`
}

type controlTowerResponse struct {
	OK              bool                              `json:"ok"`
	Version         string                            `json:"version"`
	UptimeSec       float64                           `json:"uptime_sec"`
	GoMemMB         float64                           `json:"go_mem_mb"`
	Goroutines      int                               `json:"goroutines"`
	Counts          controlTowerZoneCounts            `json:"counts"`
	CountsBreakdown map[string]controlTowerZoneDetail `json:"counts_breakdown,omitempty"`
	Binaries        controlTowerBinaries              `json:"binaries"`
	BlunderGuard    blunderGuardStats                 `json:"blunder_guard"`
	ElapsedMS       int64                             `json:"elapsed_ms"`
}

func countCodeZone(vaultRoot, relDir string, exts ...string) controlTowerZoneDetail {
	detail := controlTowerZoneDetail{RelDir: relDir}
	if strings.TrimSpace(vaultRoot) == "" {
		return detail
	}
	fullDir := filepath.Join(vaultRoot, filepath.FromSlash(relDir))
	info, err := os.Stat(fullDir)
	if err != nil || !info.IsDir() {
		return detail
	}
	detail.Exists = true

	extSet := make(map[string]struct{}, len(exts))
	for _, e := range exts {
		extSet[strings.ToLower(e)] = struct{}{}
	}

	_ = filepath.WalkDir(fullDir, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			if d != nil && d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if d.IsDir() {
			if p != fullDir {
				if _, skip := controlTowerSkipDirs[strings.ToLower(d.Name())]; skip {
					return filepath.SkipDir
				}
			}
			return nil
		}
		detail.TotalFiles++
		if _, match := extSet[strings.ToLower(filepath.Ext(d.Name()))]; match {
			detail.CodeFiles++
		}
		return nil
	})
	return detail
}

func hashFileSHA12(filePath string) (string, int64, string, bool) {
	f, err := os.Open(filePath)
	if err != nil {
		return "", 0, "", false
	}
	defer f.Close()

	info, err := f.Stat()
	if err != nil || info.IsDir() {
		return "", 0, "", false
	}

	hasher := sha256.New()
	if _, err := io.Copy(hasher, f); err != nil {
		return "", 0, "", false
	}
	sumHex := hex.EncodeToString(hasher.Sum(nil))
	return sumHex[:12], info.Size(), info.ModTime().UTC().Format(time.RFC3339), true
}

func inspectBinarySHA12(candidates []string) controlTowerBinaryInfo {
	seen := make(map[string]struct{}, len(candidates))
	fallbackPath := ""
	for _, raw := range candidates {
		trimmed := strings.TrimSpace(raw)
		if trimmed == "" {
			continue
		}
		clean := filepath.Clean(trimmed)
		key := strings.ToLower(clean)
		if _, dup := seen[key]; dup {
			continue
		}
		seen[key] = struct{}{}
		if fallbackPath == "" {
			fallbackPath = clean
		}
		if sha12, sizeBytes, modTime, ok := hashFileSHA12(clean); ok {
			return controlTowerBinaryInfo{
				Path:      clean,
				Exists:    true,
				SHA12:     sha12,
				SizeBytes: sizeBytes,
				ModTime:   modTime,
			}
		}
	}
	return controlTowerBinaryInfo{
		Path:   fallbackPath,
		Exists: false,
		SHA12:  "",
	}
}

func (h *Hub) inspectPolyglotBinaries() controlTowerBinaries {
	localAppData := strings.TrimSpace(os.Getenv("LOCALAPPDATA"))
	vaultRoot := strings.TrimSpace(h.VaultRoot)
	dataDir := ""
	if vaultRoot != "" {
		dataDir = DirByID(vaultRoot, "8rhnifpzxq", "900.maintenance/910.codey/914.data")
	}

	var rsCandidates []string
	if strings.TrimSpace(h.VaultRsPath) != "" {
		rsCandidates = append(rsCandidates, h.VaultRsPath)
	}
	if vaultRoot != "" {
		rsCandidates = append(rsCandidates,
			filepath.Join(dataDir, "_runtime", "vault-rs", "vault-rs.exe"),
		)
	}
	if localAppData != "" {
		rsCandidates = append(rsCandidates,
			filepath.Join(localAppData, "VaultCli", "bin", "vault-rs.exe"),
		)
	}
	if vaultRoot != "" {
		rsCandidates = append(rsCandidates,
			filepath.Join(DirByID(vaultRoot, "fld912002r", "900.maintenance/910.codey/912.vein/912-002.rs"), "target", "release", "vault-rs.exe"),
		)
	}

	var accelCandidates []string
	if vaultRoot != "" {
		accelCandidates = append(accelCandidates,
			filepath.Join(dataDir, "_runtime", "vault-rs", "vault_accel.pyd"),
			filepath.Join(DirByID(vaultRoot, "jykjezukut", "900.maintenance/910.codey/912.vein/912-001.py"), "vault_accel.pyd"),
		)
	}

	var hubCandidates []string
	if vaultRoot != "" {
		hubCandidates = append(hubCandidates,
			filepath.Join(dataDir, "_runtime", "vault-go", "vault-hub.exe"),
		)
	}
	if localAppData != "" {
		hubCandidates = append(hubCandidates,
			filepath.Join(localAppData, "VaultCli", "bin", "vault-hub.exe"),
		)
	}
	if exePath, err := os.Executable(); err == nil && strings.TrimSpace(exePath) != "" {
		hubCandidates = append(hubCandidates, exePath)
	}

	return controlTowerBinaries{
		VaultRsExe:    inspectBinarySHA12(rsCandidates),
		VaultAccelPyd: inspectBinarySHA12(accelCandidates),
		VaultHubExe:   inspectBinarySHA12(hubCandidates),
	}
}

func firstNonEmptyString(obj map[string]any, keys ...string) string {
	for _, k := range keys {
		raw, ok := obj[k]
		if !ok || raw == nil {
			continue
		}
		if s, ok := raw.(string); ok {
			if trimmed := strings.TrimSpace(s); trimmed != "" {
				return trimmed
			}
		}
	}
	return ""
}

func truncateRunes(s string, maxRunes int) string {
	if maxRunes <= 0 || len(s) <= maxRunes {
		return s
	}
	runes := []rune(s)
	if len(runes) <= maxRunes {
		return s
	}
	return string(runes[:maxRunes]) + "..."
}

func readBlunderGuardStats(vaultRoot string) blunderGuardStats {
	stats := blunderGuardStats{
		Exists: false,
		ByRail: map[string]int{},
		Recent: []blunderGuardEventSummary{},
	}
	if strings.TrimSpace(vaultRoot) == "" {
		return stats
	}

	logPath := filepath.Join(DirByID(vaultRoot, "fncb0becba", "900.maintenance/910.codey/919.logs"), ",.jsonl.blunder-guard-audit.jsonl")
	f, err := os.Open(logPath)
	if err != nil {
		return stats
	}
	defer f.Close()

	info, err := f.Stat()
	if err != nil || info.IsDir() || info.Size() == 0 {
		return stats
	}

	scanner := bufio.NewScanner(f)
	scanner.Buffer(make([]byte, 64*1024), blunderGuardMaxScanLine)

	var (
		ring          [blunderGuardRecentLimit]blunderGuardEventSummary
		ringCount     int
		firstLine     = true
		hasNonEmptyLn = false
	)

	for scanner.Scan() {
		raw := scanner.Bytes()
		if firstLine {
			raw = bytes.TrimPrefix(raw, []byte{0xEF, 0xBB, 0xBF})
			firstLine = false
		}
		raw = bytes.TrimSpace(raw)
		if len(raw) == 0 {
			continue
		}
		hasNonEmptyLn = true

		var obj map[string]any
		if err := json.Unmarshal(raw, &obj); err != nil || obj == nil {
			continue
		}

		stats.TotalEvents++
		decision := firstNonEmptyString(obj, "decision", "action", "verdict", "status")
		switch strings.ToLower(decision) {
		case "deny", "block", "blocked":
			stats.BlockedCount++
		case "warn", "warning":
			stats.WarnCount++
		}

		rail := firstNonEmptyString(obj, "rail", "rule", "rail_id", "rule_id")
		if rail != "" {
			stats.ByRail[rail]++
		}

		ring[ringCount%blunderGuardRecentLimit] = blunderGuardEventSummary{
			Timestamp: truncateRunes(firstNonEmptyString(obj, "ts", "timestamp", "time", "created_at", "at"), 64),
			Rail:      truncateRunes(rail, 64),
			Decision:  truncateRunes(decision, 32),
			Tool:      truncateRunes(firstNonEmptyString(obj, "tool", "tool_name", "hook", "event", "agent"), 64),
			Target:    truncateRunes(firstNonEmptyString(obj, "target", "path", "file", "command", "cmd"), 160),
			Reason:    truncateRunes(firstNonEmptyString(obj, "reason", "message", "msg", "detail"), 200),
		}
		ringCount++
	}

	if !hasNonEmptyLn {
		return stats
	}

	stats.Exists = true
	stats.Path = filepath.Clean(logPath)
	if ringCount > 0 {
		if ringCount <= blunderGuardRecentLimit {
			stats.Recent = append(stats.Recent, ring[:ringCount]...)
		} else {
			start := ringCount % blunderGuardRecentLimit
			for i := 0; i < blunderGuardRecentLimit; i++ {
				stats.Recent = append(stats.Recent, ring[(start+i)%blunderGuardRecentLimit])
			}
		}
	}
	return stats
}

func (h *Hub) handleControlTower(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}

	started := time.Now()

	pyZone := countCodeZone(h.VaultRoot, RelByID(h.VaultRoot, "jykjezukut", "900.maintenance/910.codey/912.vein/912-001.py"), ".py")
	rsZone := countCodeZone(h.VaultRoot, RelByID(h.VaultRoot, "fld912002r", "900.maintenance/910.codey/912.vein/912-002.rs"), ".rs")
	goZone := countCodeZone(h.VaultRoot, RelByID(h.VaultRoot, "fld912003g", "900.maintenance/910.codey/912.vein/912-003.go"), ".go")
	mjsZone := countCodeZone(h.VaultRoot, RelByID(h.VaultRoot, "nodeesm911", "900.maintenance/910.codey/912.vein/912-004.mjs"), ".mjs", ".js")
	harnessZone := countCodeZone(h.VaultRoot, RelByID(h.VaultRoot, "febnhxds", "900.maintenance/910.codey/915.code-harness"), ".py")

	counts := controlTowerZoneCounts{
		Py:      pyZone.CodeFiles,
		Rs:      rsZone.CodeFiles,
		Go:      goZone.CodeFiles,
		Mjs:     mjsZone.CodeFiles,
		Harness: harnessZone.CodeFiles,
		Total:   pyZone.CodeFiles + rsZone.CodeFiles + goZone.CodeFiles + mjsZone.CodeFiles + harnessZone.CodeFiles,
	}

	breakdown := map[string]controlTowerZoneDetail{
		"py":      pyZone,
		"rs":      rsZone,
		"go":      goZone,
		"mjs":     mjsZone,
		"harness": harnessZone,
	}

	binaries := h.inspectPolyglotBinaries()
	blunderGuard := readBlunderGuardStats(h.VaultRoot)

	var ms runtime.MemStats
	runtime.ReadMemStats(&ms)

	now := time.Now()
	uptime := 0.0
	if !h.StartedAt.IsZero() {
		if sec := now.Sub(h.StartedAt).Seconds(); sec > 0 {
			uptime = sec
		}
	}

	writeJSON(w, http.StatusOK, controlTowerResponse{
		OK:              true,
		Version:         h.Version,
		UptimeSec:       round1(uptime),
		GoMemMB:         round1(float64(ms.Alloc) / 1048576.0),
		Goroutines:      runtime.NumGoroutine(),
		Counts:          counts,
		CountsBreakdown: breakdown,
		Binaries:        binaries,
		BlunderGuard:    blunderGuard,
		ElapsedMS:       time.Since(started).Milliseconds(),
	})
}

type routeScores struct {
	Rust   int `json:"rust"`
	Go     int `json:"go"`
	Mjs    int `json:"mjs"`
	Python int `json:"python"`
}

type routeAxes struct {
	Query  string      `json:"query"`
	Files  int         `json:"files"`
	Daemon bool        `json:"daemon"`
	AI     bool        `json:"ai"`
	Scores routeScores `json:"scores"`
}

type routeResponse struct {
	OK             bool      `json:"ok"`
	Language       string    `json:"language"`
	Reason         string    `json:"reason"`
	Confidence     float64   `json:"confidence"`
	Axes           routeAxes `json:"axes"`
	RecommendedDir string    `json:"recommended_dir"`
}

var (
	routeAxis1Keywords = []string{
		"ai", "ml", "llm", "embedding", "embeddings", "reranker", "rerank",
		"torch", "pytorch", "onnx", "whisper", "librosa", "audio",
		"nlm", "notebooklm", "browseros", "playwright", "mcp",
		"pptx", "python-pptx", "xlsx", "openpyxl", "pdf", "pdfs",
		"pandas", "scipy", "numpy", "lancedb", "harrier", "jina", "ollama",
	}
	routeAxis2Keywords = []string{
		"daemon", "daemons", "server", "servers", "http", "https",
		"watcher", "watchers", "proxy", "proxies", "concurrency", "concurrent",
		"cache", "hub", "monitor", "goroutine", "goroutines", "ipc",
		"network", "socket", "sockets", "webhook", "webhooks",
		"control-plane", "control plane",
	}
	routeAxis3Keywords = []string{
		"obsidian plugin", "obsidian plugins", "plugin", "plugins",
		"dom", "css", "js", "javascript", "ts", "typescript", "mjs",
		"node", "nodejs", "electron", "frontend", "ui", "react",
		"extension", "extensions", "browser extension", "browser extensions",
		"chrome extension", "chrome extensions", "canvas ui",
		"popup.js", "main.js",
	}
	routeAxis4Keywords = []string{
		"bulk", "filesystem", "fs", "walk", "regex", "ast",
		"hash", "hashes", "sha", "sha256", "sha12", "grep",
		"audit", "audits", "lint", "linter", "scan", "scans", "scanner",
		"rename", "renames", "graph", "graphs", "frontmatter", "yaml",
		"registry", "drift", "outlink", "outlinks", "benchmark", "benchmarks",
		"hotpath", "hot path", "rust", "pyo3", "simd", "rayon",
	}
)

func isASCIIAlnum(b byte) bool {
	return (b >= 'a' && b <= 'z') || (b >= 'A' && b <= 'Z') || (b >= '0' && b <= '9')
}

func tokenizeRouteQuery(qLower string) map[string]struct{} {
	tokens := make(map[string]struct{})
	if qLower == "" {
		return tokens
	}

	var cur strings.Builder
	curKind := 0 // 0=none, 1=ascii alnum, 2=non-ascii letter/digit
	flush := func() {
		if cur.Len() > 0 {
			tokens[cur.String()] = struct{}{}
			cur.Reset()
		}
		curKind = 0
	}

	for _, r := range qLower {
		var kind int
		switch {
		case (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9'):
			kind = 1
		case r > unicode.MaxASCII && (unicode.IsLetter(r) || unicode.IsDigit(r)):
			kind = 2
		default:
			kind = 0
		}
		if kind == 0 {
			flush()
			continue
		}
		if curKind != 0 && curKind != kind {
			flush()
		}
		cur.WriteRune(r)
		curKind = kind
	}
	flush()
	return tokens
}

func hasBoundedPhrase(s, phrase string) bool {
	if phrase == "" || len(s) < len(phrase) {
		return false
	}
	offset := 0
	for {
		idx := strings.Index(s[offset:], phrase)
		if idx < 0 {
			return false
		}
		start := offset + idx
		end := start + len(phrase)
		leftOK := start == 0 || !isASCIIAlnum(s[start-1])
		rightOK := end == len(s) || !isASCIIAlnum(s[end])
		if leftOK && rightOK {
			return true
		}
		offset = start + 1
	}
}

func countAxisMatches(qLower string, tokens map[string]struct{}, keywords []string) int {
	hits := 0
	for _, kw := range keywords {
		if strings.ContainsAny(kw, " .-") {
			if hasBoundedPhrase(qLower, kw) {
				hits++
			}
		} else if _, ok := tokens[kw]; ok {
			hits++
		}
	}
	return hits
}

func evaluateRoute(q string, files int, daemon, ai bool) routeResponse {
	return evaluateRouteWithRoot("", q, files, daemon, ai)
}

func evaluateRouteWithRoot(vaultRoot, q string, files int, daemon, ai bool) routeResponse {
	qLower := strings.ToLower(strings.TrimSpace(q))
	tokens := tokenizeRouteQuery(qLower)

	isBrowserExt := hasBoundedPhrase(qLower, "browser extension") ||
		hasBoundedPhrase(qLower, "browser extensions") ||
		hasBoundedPhrase(qLower, "chrome extension") ||
		hasBoundedPhrase(qLower, "chrome extensions")

	aiHits := countAxisMatches(qLower, tokens, routeAxis1Keywords)
	if !isBrowserExt {
		if _, ok := tokens["browser"]; ok {
			aiHits++
		} else if _, ok := tokens["browsers"]; ok {
			aiHits++
		}
	}
	goHits := countAxisMatches(qLower, tokens, routeAxis2Keywords)
	mjsHits := countAxisMatches(qLower, tokens, routeAxis3Keywords)
	rustHits := countAxisMatches(qLower, tokens, routeAxis4Keywords)

	scores := routeScores{
		Python: aiHits * 3,
		Go:     goHits * 3,
		Mjs:    mjsHits * 3,
		Rust:   rustHits * 3,
	}
	if ai {
		scores.Python += 10
	}
	if daemon {
		scores.Go += 10
	}
	if files >= 100 {
		scores.Rust += 10
	}

	var (
		lang   string
		reason string
		dir    string
		conf   float64
	)

	switch {
	case ai || aiHits > 0:
		lang = "python"
		reason = "ai_or_ecosystem_python"
		dir = NameByID(vaultRoot, "jykjezukut", "912-001.py")
		conf = 0.95
	case daemon || goHits > 0:
		lang = "go"
		reason = "daemon_control_plane_go"
		dir = NameByID(vaultRoot, "fld912003g", "912-003.go")
		conf = 0.95
	case mjsHits > 0:
		lang = "mjs"
		reason = "obsidian_or_web_runtime_mjs"
		dir = NameByID(vaultRoot, "nodeesm911", "912-004.mjs")
		conf = 0.95
	case files >= 100 || rustHits > 0:
		lang = "rust"
		reason = "bulk_fs_or_hotpath_rust"
		dir = NameByID(vaultRoot, "fld912002r", "912-002.rs")
		conf = 0.95
	default:
		scores.Python = 1
		lang = "python"
		reason = "default_glue_python"
		dir = NameByID(vaultRoot, "jykjezukut", "912-001.py")
		conf = 0.80
	}

	return routeResponse{
		OK:         true,
		Language:   lang,
		Reason:     reason,
		Confidence: conf,
		Axes: routeAxes{
			Query:  q,
			Files:  files,
			Daemon: daemon,
			AI:     ai,
			Scores: scores,
		},
		RecommendedDir: dir,
	}
}

func (h *Hub) handleRoute(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}

	q := strings.TrimSpace(r.URL.Query().Get("q"))
	files := 0
	if filesStr := strings.TrimSpace(r.URL.Query().Get("files")); filesStr != "" {
		parsed, err := strconv.Atoi(filesStr)
		if err != nil || parsed < 0 {
			writeErrorJSON(w, http.StatusBadRequest, "invalid 'files' parameter (must be integer >= 0)")
			return
		}
		files = parsed
	}
	daemon := isTruthyParam(r.URL.Query().Get("daemon"))
	ai := isTruthyParam(r.URL.Query().Get("ai"))

	writeJSON(w, http.StatusOK, evaluateRouteWithRoot(h.VaultRoot, q, files, daemon, ai))
}

func (h *Hub) handleWatchers(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed")
		return
	}
	if h.Watchers == nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "watcher manager unavailable")
		return
	}
	writeJSON(w, http.StatusOK, h.Watchers.Snapshot())
}

func (h *Hub) handleRawGuardSync(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		writeErrorJSON(w, http.StatusMethodNotAllowed, "method not allowed (use POST)")
		return
	}
	if h.Watchers == nil {
		writeErrorJSON(w, http.StatusServiceUnavailable, "watcher manager unavailable")
		return
	}
	force := isTruthyParam(r.URL.Query().Get("force"))
	started := h.Watchers.TriggerRawGuardSync(force)
	writeJSON(w, http.StatusAccepted, map[string]any{
		"ok":              true,
		"accepted":        true,
		"already_running": !started,
		"force":           force,
		"message":         "raw-guard sync check scheduled",
	})
}
