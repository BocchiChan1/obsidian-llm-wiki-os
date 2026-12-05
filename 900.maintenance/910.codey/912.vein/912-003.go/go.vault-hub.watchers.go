package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	defaultRawGuardIntervalSec  = 15
	defaultSyncthingIntervalSec = 60
	defaultSyncthingHealthURL   = "http://127.0.0.1:8384/rest/noauth/health"

	rawGuardFPTimeout      = 10 * time.Second
	rawGuardSyncTimeout    = 30 * time.Second
	rawGuardTriggerTimeout = 45 * time.Second
	syncthingHTTPTimeout   = 2 * time.Second
	folderActivityRingSize = 50
)

// WatcherConfig controls embedded background watcher behavior inside vault-hub.
type WatcherConfig struct {
	EnableRawGuard     bool
	RawGuardInterval   time.Duration
	EnableSyncthing    bool
	SyncthingInterval  time.Duration
	SyncthingHealthURL string
}

// DefaultWatcherConfig returns the standard production watcher configuration.
func DefaultWatcherConfig() WatcherConfig {
	return WatcherConfig{
		EnableRawGuard:     true,
		RawGuardInterval:   defaultRawGuardIntervalSec * time.Second,
		EnableSyncthing:    true,
		SyncthingInterval:  defaultSyncthingIntervalSec * time.Second,
		SyncthingHealthURL: defaultSyncthingHealthURL,
	}
}

// RawGuardFingerprint is the parsed JSON output of `vault-rs.exe raw-guard-fp --json`.
type RawGuardFingerprint struct {
	FolderFP  map[string][2]any `json:"folder_fp"`
	StrayDirs []string          `json:"stray_dirs"`
}

type folderFPState struct {
	Count int64
	Mtime string
}

// ActivityEvent records a folder addition, removal, or fingerprint change observed between polls.
type ActivityEvent struct {
	At        string `json:"at"`
	Folder    string `json:"folder"`
	Kind      string `json:"kind"` // "added", "removed", "changed"
	PrevCount int64  `json:"prev_count"`
	CurrCount int64  `json:"curr_count"`
}

// RawGuardStatus holds the current observable state of the embedded raw-guard watcher.
type RawGuardStatus struct {
	Enabled            bool     `json:"enabled"`
	IntervalSec        float64  `json:"interval_sec"`
	Running            bool     `json:"running"`
	HasBaseline        bool     `json:"has_baseline"`
	LastPollAt         string   `json:"last_poll_at"`
	LastPollMS         int64    `json:"last_poll_ms"`
	PollCount          int64    `json:"poll_count"`
	FolderCount        int      `json:"folder_count"`
	StrayDirs          []string `json:"stray_dirs"`
	FingerprintHash    string   `json:"fingerprint_hash"`
	SyncTriggeredCount int64    `json:"sync_triggered_count"`
	LastSyncAt         string   `json:"last_sync_at"`
	LastSyncRC         int      `json:"last_sync_rc"`
	LastError          string   `json:"last_error"`
}

// SyncthingStatus holds the current observable state of the Syncthing health & .stignore watcher.
type SyncthingStatus struct {
	Enabled        bool    `json:"enabled"`
	IntervalSec    float64 `json:"interval_sec"`
	HealthURL      string  `json:"health_url"`
	Online         bool    `json:"online"`
	StatusCode     int     `json:"status_code"`
	StignoreExists bool    `json:"stignore_exists"`
	StignoreBytes  int64   `json:"stignore_bytes"`
	StignoreMtime  string  `json:"stignore_mtime"`
	PollCount      int64   `json:"poll_count"`
	LastPollAt     string  `json:"last_poll_at"`
	LastError      string  `json:"last_error"`
}

// WatchersEnabled reports which embedded watchers are enabled.
type WatchersEnabled struct {
	RawGuard       bool `json:"raw_guard"`
	Syncthing      bool `json:"syncthing"`
	FolderActivity bool `json:"folder_activity"`
}

// WatchersSnapshot is the JSON payload returned by GET /watchers.
type WatchersSnapshot struct {
	OK                   bool            `json:"ok"`
	Enabled              WatchersEnabled `json:"enabled"`
	RawGuard             RawGuardStatus  `json:"raw_guard"`
	Syncthing            SyncthingStatus `json:"syncthing"`
	FolderActivityCount  int             `json:"folder_activity_count"`
	FolderActivityTotal  int64           `json:"folder_activity_total"`
	FolderActivityRecent []ActivityEvent `json:"folder_activity_recent"`
}

// WatchersHealthSummary is embedded in GET /health without altering existing keys.
type WatchersHealthSummary struct {
	EnabledCount       int   `json:"enabled_count"`
	RawGuardEnabled    bool  `json:"raw_guard_enabled"`
	RawGuardPolls      int64 `json:"raw_guard_polls"`
	RawGuardSyncs      int64 `json:"raw_guard_syncs"`
	RawGuardStrayCount int   `json:"raw_guard_stray_count"`
	SyncthingEnabled   bool  `json:"syncthing_enabled"`
	SyncthingOnline    bool  `json:"syncthing_online"`
	StignoreExists     bool  `json:"stignore_exists"`
	ActivityEvents     int   `json:"activity_events"`
}

// WatcherManager supervises lightweight embedded background watchers inside vault-hub.
type WatcherManager struct {
	vaultRoot  string
	runner     CommandRunner
	cfg        WatcherConfig
	httpClient *http.Client

	// Testable hooks (defaulting to real vault-rs / pythonw.exe subprocesses).
	runRawGuardFP   func(ctx context.Context) (*RawGuardFingerprint, error)
	runRawGuardSync func(ctx context.Context) (int, error)

	// Non-overlapping operational mutexes per watcher.
	rawGuardOpMu  sync.Mutex
	syncthingOpMu sync.Mutex

	// Coalescing state for manual async POST /watchers/raw-guard-sync requests.
	triggerMu       sync.Mutex
	rawGuardPending bool

	// Lifecycle management.
	startMu sync.Mutex
	started bool
	baseCtx context.Context
	wg      sync.WaitGroup

	// Thread-safe observable state.
	mu          sync.RWMutex
	rawGuard    RawGuardStatus
	prevFolders map[string]folderFPState
	syncthing   SyncthingStatus

	activityRing  [folderActivityRingSize]ActivityEvent
	activityHead  int
	activityCount int
	activityTotal int64
}

// NewWatcherManager constructs a WatcherManager wired to vaultRoot and runner.
func NewWatcherManager(vaultRoot string, runner CommandRunner, cfg WatcherConfig) *WatcherManager {
	if strings.TrimSpace(cfg.SyncthingHealthURL) == "" {
		cfg.SyncthingHealthURL = defaultSyncthingHealthURL
	}
	wm := &WatcherManager{
		vaultRoot: vaultRoot,
		runner:    runner,
		cfg:       cfg,
		httpClient: &http.Client{
			Timeout: syncthingHTTPTimeout,
			Transport: &http.Transport{
				DialContext:       (&net.Dialer{Timeout: 1 * time.Second}).DialContext,
				DisableKeepAlives: true,
			},
		},
		baseCtx: context.Background(),
		rawGuard: RawGuardStatus{
			Enabled:     cfg.EnableRawGuard,
			IntervalSec: round1(cfg.RawGuardInterval.Seconds()),
			StrayDirs:   []string{},
		},
		syncthing: SyncthingStatus{
			Enabled:     cfg.EnableSyncthing,
			IntervalSec: round1(cfg.SyncthingInterval.Seconds()),
			HealthURL:   cfg.SyncthingHealthURL,
		},
	}
	wm.runRawGuardFP = wm.defaultRunRawGuardFP
	wm.runRawGuardSync = wm.defaultRunRawGuardSync
	return wm
}

// Start launches the configured background watcher goroutines until ctx is cancelled.
// Calling Start more than once is a safe no-op.
func (m *WatcherManager) Start(ctx context.Context) {
	if ctx == nil {
		ctx = context.Background()
	}
	m.startMu.Lock()
	if m.started {
		m.startMu.Unlock()
		return
	}
	m.started = true
	m.baseCtx = ctx
	m.startMu.Unlock()

	if m.cfg.EnableRawGuard {
		m.wg.Add(1)
		go func() {
			defer m.wg.Done()
			m.PollRawGuardOnce(ctx, false)
			if m.cfg.RawGuardInterval <= 0 {
				return
			}
			ticker := time.NewTicker(m.cfg.RawGuardInterval)
			defer ticker.Stop()
			for {
				select {
				case <-ctx.Done():
					return
				case <-ticker.C:
					m.PollRawGuardOnce(ctx, false)
				}
			}
		}()
	}

	if m.cfg.EnableSyncthing {
		m.wg.Add(1)
		go func() {
			defer m.wg.Done()
			m.PollSyncthingOnce(ctx)
			if m.cfg.SyncthingInterval <= 0 {
				return
			}
			ticker := time.NewTicker(m.cfg.SyncthingInterval)
			defer ticker.Stop()
			for {
				select {
				case <-ctx.Done():
					return
				case <-ticker.C:
					m.PollSyncthingOnce(ctx)
				}
			}
		}()
	}
}

// Wait blocks until all watcher goroutines exit.
func (m *WatcherManager) Wait() {
	m.wg.Wait()
}

// WaitWithContext waits for all watcher goroutines to exit or until ctx expires.
func (m *WatcherManager) WaitWithContext(ctx context.Context) {
	done := make(chan struct{})
	go func() {
		m.wg.Wait()
		close(done)
	}()
	select {
	case <-done:
	case <-ctx.Done():
	}
}

// TriggerRawGuardSync schedules an immediate non-overlapping coalesced raw-guard check.
// Returns true if a new background check was launched, or false if one is already pending/running.
func (m *WatcherManager) TriggerRawGuardSync(force bool) bool {
	m.triggerMu.Lock()
	if m.rawGuardPending {
		m.triggerMu.Unlock()
		return false
	}
	m.rawGuardPending = true
	m.triggerMu.Unlock()

	m.startMu.Lock()
	parentCtx := m.baseCtx
	m.startMu.Unlock()
	if parentCtx == nil {
		parentCtx = context.Background()
	}

	m.wg.Add(1)
	go func() {
		defer m.wg.Done()
		defer func() {
			m.triggerMu.Lock()
			m.rawGuardPending = false
			m.triggerMu.Unlock()
		}()
		ctx, cancel := context.WithTimeout(parentCtx, rawGuardTriggerTimeout)
		defer cancel()
		m.PollRawGuardOnce(ctx, force)
	}()
	return true
}

// ParseRawGuardFingerprint decodes `vault-rs.exe raw-guard-fp --json` output while
// preserving 64-bit integer nanosecond precision via json.Number.
func ParseRawGuardFingerprint(raw []byte) (*RawGuardFingerprint, error) {
	trimmed := bytes.TrimSpace(raw)
	trimmed = bytes.TrimPrefix(trimmed, []byte{0xEF, 0xBB, 0xBF})
	if len(trimmed) == 0 {
		return nil, errors.New("empty raw-guard-fp JSON")
	}

	var fp RawGuardFingerprint
	dec := json.NewDecoder(bytes.NewReader(trimmed))
	dec.UseNumber()
	if err := dec.Decode(&fp); err != nil {
		return nil, fmt.Errorf("invalid raw-guard-fp JSON: %w", err)
	}
	if fp.FolderFP == nil {
		fp.FolderFP = make(map[string][2]any)
	}
	if fp.StrayDirs == nil {
		fp.StrayDirs = []string{}
	}
	return &fp, nil
}

func extractFPCount(v any) int64 {
	switch n := v.(type) {
	case json.Number:
		if i, err := n.Int64(); err == nil {
			return i
		}
		if f, err := n.Float64(); err == nil {
			return int64(f)
		}
		return 0
	case int:
		return int64(n)
	case int64:
		return n
	case int32:
		return int64(n)
	case uint:
		return int64(n)
	case uint64:
		return int64(n)
	case float64:
		return int64(n)
	case string:
		if i, err := strconv.ParseInt(strings.TrimSpace(n), 10, 64); err == nil {
			return i
		}
		return 0
	default:
		return 0
	}
}

func canonicalizeFPValue(v any) string {
	switch n := v.(type) {
	case nil:
		return ""
	case json.Number:
		return strings.TrimSpace(n.String())
	case int:
		return strconv.Itoa(n)
	case int64:
		return strconv.FormatInt(n, 10)
	case int32:
		return strconv.FormatInt(int64(n), 10)
	case uint:
		return strconv.FormatUint(uint64(n), 10)
	case uint64:
		return strconv.FormatUint(n, 10)
	case float64:
		if math.Trunc(n) == n && math.Abs(n) < 1e15 {
			return strconv.FormatInt(int64(n), 10)
		}
		return strconv.FormatFloat(n, 'f', -1, 64)
	case string:
		return strings.TrimSpace(n)
	default:
		return fmt.Sprint(n)
	}
}

// canonicalizeRawGuardFP normalizes folder_fp + stray_dirs and returns
// (folderStateMap, sortedStrays, deterministicSHA256Hex).
func canonicalizeRawGuardFP(fp *RawGuardFingerprint) (map[string]folderFPState, []string, string) {
	folders := make(map[string]folderFPState, len(fp.FolderFP))
	keys := make([]string, 0, len(fp.FolderFP))
	for rawKey, tuple := range fp.FolderFP {
		key := normalizeRelPath(rawKey)
		if key == "" {
			continue
		}
		folders[key] = folderFPState{
			Count: extractFPCount(tuple[0]),
			Mtime: canonicalizeFPValue(tuple[1]),
		}
		keys = append(keys, key)
	}
	sort.Strings(keys)

	strays := make([]string, 0, len(fp.StrayDirs))
	for _, s := range fp.StrayDirs {
		clean := normalizeRelPath(s)
		if clean != "" {
			strays = append(strays, clean)
		}
	}
	sort.Strings(strays)

	h := sha256.New()
	for _, k := range keys {
		st := folders[k]
		fmt.Fprintf(h, "F:%s\t%d\t%s\n", k, st.Count, st.Mtime)
	}
	for _, s := range strays {
		fmt.Fprintf(h, "S:%s\n", s)
	}
	return folders, strays, hex.EncodeToString(h.Sum(nil))
}

func diffFolderActivity(prev, curr map[string]folderFPState, at string) []ActivityEvent {
	keySet := make(map[string]struct{}, len(prev)+len(curr))
	for k := range prev {
		keySet[k] = struct{}{}
	}
	for k := range curr {
		keySet[k] = struct{}{}
	}
	allKeys := make([]string, 0, len(keySet))
	for k := range keySet {
		allKeys = append(allKeys, k)
	}
	sort.Strings(allKeys)

	var events []ActivityEvent
	for _, folder := range allKeys {
		pState, inPrev := prev[folder]
		cState, inCurr := curr[folder]
		switch {
		case !inPrev && inCurr:
			events = append(events, ActivityEvent{
				At:        at,
				Folder:    folder,
				Kind:      "added",
				PrevCount: 0,
				CurrCount: cState.Count,
			})
		case inPrev && !inCurr:
			events = append(events, ActivityEvent{
				At:        at,
				Folder:    folder,
				Kind:      "removed",
				PrevCount: pState.Count,
				CurrCount: 0,
			})
		case pState.Count != cState.Count || pState.Mtime != cState.Mtime:
			events = append(events, ActivityEvent{
				At:        at,
				Folder:    folder,
				Kind:      "changed",
				PrevCount: pState.Count,
				CurrCount: cState.Count,
			})
		}
	}
	return events
}

// appendActivityLocked pushes events into the bounded 50-entry ring buffer.
// Caller must hold m.mu.Lock().
func (m *WatcherManager) appendActivityLocked(events []ActivityEvent) {
	for _, ev := range events {
		m.activityRing[m.activityHead] = ev
		m.activityHead = (m.activityHead + 1) % folderActivityRingSize
		if m.activityCount < folderActivityRingSize {
			m.activityCount++
		}
		m.activityTotal++
	}
}

// PollRawGuardOnce executes one raw-guard fingerprint check and, when stray dirs are
// present or the fingerprint changes after baseline (or force is true), spawns a single
// hidden raw-guard sync and refreshes the post-sync fingerprint so it never loops.
func (m *WatcherManager) PollRawGuardOnce(ctx context.Context, force bool) {
	m.rawGuardOpMu.Lock()
	defer m.rawGuardOpMu.Unlock()

	if ctx == nil {
		ctx = context.Background()
	}

	m.mu.Lock()
	m.rawGuard.Running = true
	hasBaseline := m.rawGuard.HasBaseline
	prevHash := m.rawGuard.FingerprintHash
	prevFolders := m.prevFolders
	m.mu.Unlock()

	defer func() {
		m.mu.Lock()
		m.rawGuard.Running = false
		m.mu.Unlock()
	}()

	started := time.Now()
	fpCtx, fpCancel := context.WithTimeout(ctx, rawGuardFPTimeout)
	fp, fpErr := m.runRawGuardFP(fpCtx)
	fpCancel()

	now := time.Now()
	nowStr := now.UTC().Format(time.RFC3339)

	if fpErr != nil {
		m.mu.Lock()
		m.rawGuard.LastPollAt = nowStr
		m.rawGuard.LastPollMS = time.Since(started).Milliseconds()
		m.rawGuard.PollCount++
		m.rawGuard.LastError = fpErr.Error()
		m.mu.Unlock()
		return
	}

	currFolders, currStrays, newHash := canonicalizeRawGuardFP(fp)
	var activityEvents []ActivityEvent
	if hasBaseline {
		activityEvents = diffFolderActivity(prevFolders, currFolders, nowStr)
	}

	needSync := force || len(currStrays) > 0 || (hasBaseline && newHash != prevHash)

	finalFolders := currFolders
	finalStrays := currStrays
	finalHash := newHash
	lastErr := ""

	var (
		syncRan bool
		syncAt  string
		syncRC  int
	)

	if needSync {
		syncRan = true
		syncCtx, syncCancel := context.WithTimeout(ctx, rawGuardSyncTimeout)
		rc, syncErr := m.runRawGuardSync(syncCtx)
		syncCancel()

		syncAt = time.Now().UTC().Format(time.RFC3339)
		syncRC = rc
		if syncErr != nil {
			lastErr = syncErr.Error()
		}

		// Re-read fingerprint after sync so the post-sync state becomes the new baseline
		// and does not trigger an immediate repeat sync on the next poll.
		postCtx, postCancel := context.WithTimeout(ctx, rawGuardFPTimeout)
		postFP, postErr := m.runRawGuardFP(postCtx)
		postCancel()

		if postErr == nil {
			postFolders, postStrays, postHash := canonicalizeRawGuardFP(postFP)
			if hasBaseline {
				postDiffs := diffFolderActivity(currFolders, postFolders, time.Now().UTC().Format(time.RFC3339))
				activityEvents = append(activityEvents, postDiffs...)
			}
			finalFolders = postFolders
			finalStrays = postStrays
			finalHash = postHash
		} else if lastErr == "" {
			lastErr = fmt.Sprintf("post-sync raw-guard-fp failed: %v", postErr)
		}
	}

	m.mu.Lock()
	if len(activityEvents) > 0 {
		m.appendActivityLocked(activityEvents)
	}
	m.prevFolders = finalFolders
	m.rawGuard.HasBaseline = true
	m.rawGuard.LastPollAt = time.Now().UTC().Format(time.RFC3339)
	m.rawGuard.LastPollMS = time.Since(started).Milliseconds()
	m.rawGuard.PollCount++
	m.rawGuard.FolderCount = len(finalFolders)
	m.rawGuard.StrayDirs = append([]string{}, finalStrays...)
	m.rawGuard.FingerprintHash = finalHash
	if syncRan {
		m.rawGuard.SyncTriggeredCount++
		m.rawGuard.LastSyncAt = syncAt
		m.rawGuard.LastSyncRC = syncRC
	}
	m.rawGuard.LastError = lastErr
	m.mu.Unlock()
}

func (m *WatcherManager) defaultRunRawGuardFP(ctx context.Context) (*RawGuardFingerprint, error) {
	if m.runner == nil {
		return nil, errors.New("vault-rs runner unavailable")
	}
	out, err := m.runner(ctx, "raw-guard-fp", "--json")
	if err != nil {
		return nil, err
	}
	return ParseRawGuardFingerprint(out)
}

func (m *WatcherManager) defaultRunRawGuardSync(ctx context.Context) (int, error) {
	pyExe, err := findPythonExe()
	if err != nil {
		return -1, err
	}
	scriptPath := filepath.Join(DirByID(m.vaultRoot, "febnhxds", "900.maintenance/910.codey/915.code-harness"), ",.code-harness.raw-guard.py")
	if !isRegularFile(scriptPath) {
		return -1, fmt.Errorf("raw-guard script not found: %s", scriptPath)
	}

	cmd := execCommandHidden(ctx, pyExe, "-B", "-X", "utf8", scriptPath, "sync", "--json")
	if m.vaultRoot != "" {
		cmd.Dir = m.vaultRoot
	}
	envOverrides := map[string]string{
		"VAULT_SAFETY_GOVERNOR": "0",
		"PYTHONIOENCODING":      "utf-8",
		"PYTHONUTF8":            "1",
	}
	if strings.TrimSpace(m.vaultRoot) != "" {
		cleanRoot := filepath.Clean(m.vaultRoot)
		envOverrides["VAULT_ROOT"] = cleanRoot
		envOverrides["OBSIDIAN_VAULT_ROOT"] = cleanRoot
	}
	cmd.Env = withEnvOverrides(os.Environ(), envOverrides)

	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if runErr := cmd.Run(); runErr != nil {
		rc := 1
		var exitErr *exec.ExitError
		if errors.As(runErr, &exitErr) {
			rc = exitErr.ExitCode()
		}
		errMsg := strings.TrimSpace(stderr.String())
		if len(errMsg) > 400 {
			errMsg = errMsg[:400] + "..."
		}
		if errMsg != "" {
			return rc, fmt.Errorf("raw-guard sync failed (rc=%d): %w (%s)", rc, runErr, errMsg)
		}
		return rc, fmt.Errorf("raw-guard sync failed (rc=%d): %w", rc, runErr)
	}
	return 0, nil
}

// PollSyncthingOnce checks local Syncthing health endpoint and vaultRoot/.stignore metadata.
func (m *WatcherManager) PollSyncthingOnce(ctx context.Context) {
	m.syncthingOpMu.Lock()
	defer m.syncthingOpMu.Unlock()

	if ctx == nil {
		ctx = context.Background()
	}

	var (
		stignoreExists bool
		stignoreBytes  int64
		stignoreMtime  string
		stignoreErr    string
	)
	if strings.TrimSpace(m.vaultRoot) != "" {
		stignorePath := filepath.Join(m.vaultRoot, ".stignore")
		info, err := os.Stat(stignorePath)
		if err == nil && !info.IsDir() {
			stignoreExists = true
			stignoreBytes = info.Size()
			stignoreMtime = info.ModTime().UTC().Format(time.RFC3339)
		} else if err != nil && !errors.Is(err, os.ErrNotExist) {
			stignoreErr = err.Error()
		}
	}

	var (
		online     bool
		statusCode int
		lastErr    string
	)

	reqCtx, cancel := context.WithTimeout(ctx, syncthingHTTPTimeout)
	defer cancel()

	req, err := http.NewRequestWithContext(reqCtx, http.MethodGet, m.cfg.SyncthingHealthURL, nil)
	if err != nil {
		lastErr = err.Error()
	} else {
		resp, doErr := m.httpClient.Do(req)
		if doErr != nil {
			lastErr = doErr.Error()
		} else {
			statusCode = resp.StatusCode
			_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
			_ = resp.Body.Close()
			if statusCode >= 200 && statusCode < 300 {
				online = true
			} else {
				lastErr = fmt.Sprintf("syncthing health HTTP %d", statusCode)
			}
		}
	}

	if lastErr == "" && stignoreErr != "" {
		lastErr = stignoreErr
	}

	nowStr := time.Now().UTC().Format(time.RFC3339)

	m.mu.Lock()
	m.syncthing.Online = online
	m.syncthing.StatusCode = statusCode
	m.syncthing.StignoreExists = stignoreExists
	m.syncthing.StignoreBytes = stignoreBytes
	m.syncthing.StignoreMtime = stignoreMtime
	m.syncthing.PollCount++
	m.syncthing.LastPollAt = nowStr
	m.syncthing.LastError = lastErr
	m.mu.Unlock()
}

// Snapshot returns a thread-safe deep copy of all watcher states and recent folder activity.
func (m *WatcherManager) Snapshot() WatchersSnapshot {
	m.mu.RLock()
	defer m.mu.RUnlock()

	rg := m.rawGuard
	rg.StrayDirs = append([]string{}, m.rawGuard.StrayDirs...)

	recent := make([]ActivityEvent, 0, m.activityCount)
	if m.activityCount > 0 {
		if m.activityCount < folderActivityRingSize {
			recent = append(recent, m.activityRing[:m.activityCount]...)
		} else {
			start := m.activityHead
			for i := 0; i < folderActivityRingSize; i++ {
				recent = append(recent, m.activityRing[(start+i)%folderActivityRingSize])
			}
		}
	}

	return WatchersSnapshot{
		OK: true,
		Enabled: WatchersEnabled{
			RawGuard:       m.cfg.EnableRawGuard,
			Syncthing:      m.cfg.EnableSyncthing,
			FolderActivity: m.cfg.EnableRawGuard,
		},
		RawGuard:             rg,
		Syncthing:            m.syncthing,
		FolderActivityCount:  len(recent),
		FolderActivityTotal:  m.activityTotal,
		FolderActivityRecent: recent,
	}
}

// HealthSummary returns a compact thread-safe summary for GET /health.
func (m *WatcherManager) HealthSummary() WatchersHealthSummary {
	m.mu.RLock()
	defer m.mu.RUnlock()

	enabledCount := 0
	if m.cfg.EnableRawGuard {
		enabledCount++
	}
	if m.cfg.EnableSyncthing {
		enabledCount++
	}

	return WatchersHealthSummary{
		EnabledCount:       enabledCount,
		RawGuardEnabled:    m.cfg.EnableRawGuard,
		RawGuardPolls:      m.rawGuard.PollCount,
		RawGuardSyncs:      m.rawGuard.SyncTriggeredCount,
		RawGuardStrayCount: len(m.rawGuard.StrayDirs),
		SyncthingEnabled:   m.cfg.EnableSyncthing,
		SyncthingOnline:    m.syncthing.Online,
		StignoreExists:     m.syncthing.StignoreExists,
		ActivityEvents:     m.activityCount,
	}
}

func isWindowsAppsStub(p string) bool {
	lower := strings.ToLower(strings.ReplaceAll(p, "/", "\\"))
	return strings.Contains(lower, `\microsoft\windowsapps\`)
}

func searchExecutableInPath(names ...string) string {
	pathEntries := filepath.SplitList(os.Getenv("PATH"))
	for _, name := range names {
		var stubFallback string
		for _, dir := range pathEntries {
			dir = strings.Trim(strings.TrimSpace(dir), `"`)
			if dir == "" {
				continue
			}
			cand := filepath.Join(dir, name)
			if !isRegularFile(cand) {
				continue
			}
			if isWindowsAppsStub(cand) {
				if stubFallback == "" {
					stubFallback = cand
				}
				continue
			}
			return filepath.Clean(cand)
		}
		if stubFallback != "" {
			return filepath.Clean(stubFallback)
		}
	}
	return ""
}

// findPythonExe locates a Python interpreter across platforms:
// honors VAULT_PYTHONW_BIN / VAULT_PYTHON_BIN / VAULT_PYTHON first, prefers python3 on
// non-Windows, and prefers non-WindowsApps pythonw.exe / python.exe (with python/py fallback) on Windows.
func findPythonExe() (string, error) {
	for _, envKey := range []string{"VAULT_PYTHONW_BIN", "VAULT_PYTHON_BIN", "VAULT_PYTHON"} {
		if envBin := strings.TrimSpace(os.Getenv(envKey)); envBin != "" {
			if isRegularFile(envBin) {
				return filepath.Clean(envBin), nil
			}
		}
	}

	if runtime.GOOS != "windows" {
		if p := searchExecutableInPath("python3", "python"); p != "" {
			return p, nil
		}
		for _, name := range []string{"python3", "python"} {
			if looked, err := exec.LookPath(name); err == nil && isRegularFile(looked) {
				return filepath.Clean(looked), nil
			}
		}
		return "", errors.New("python3 / python not found in PATH")
	}

	if p := searchExecutableInPath("pythonw.exe"); p != "" && !isWindowsAppsStub(p) {
		return p, nil
	}

	// Check standard per-user Python installations under %LOCALAPPDATA%\Programs\Python.
	if localAppData := strings.TrimSpace(os.Getenv("LOCALAPPDATA")); localAppData != "" {
		pyDirs, _ := filepath.Glob(filepath.Join(localAppData, "Programs", "Python", "Python3*"))
		sort.Sort(sort.Reverse(sort.StringSlice(pyDirs)))
		for _, dir := range pyDirs {
			for _, exe := range []string{"pythonw.exe", "python.exe"} {
				cand := filepath.Join(dir, exe)
				if isRegularFile(cand) {
					return filepath.Clean(cand), nil
				}
			}
		}
	}

	if p := searchExecutableInPath("python.exe"); p != "" && !isWindowsAppsStub(p) {
		// If pythonw.exe sits alongside python.exe, prefer pythonw.exe.
		siblingW := filepath.Join(filepath.Dir(p), "pythonw.exe")
		if isRegularFile(siblingW) {
			return filepath.Clean(siblingW), nil
		}
		return p, nil
	}

	for _, name := range []string{"pythonw.exe", "python.exe", "python", "python3", "py"} {
		if looked, err := exec.LookPath(name); err == nil && isRegularFile(looked) {
			return filepath.Clean(looked), nil
		}
	}

	return "", errors.New("pythonw.exe / python.exe / py not found in PATH or %LOCALAPPDATA%\\Programs\\Python")
}

// withEnvOverrides returns a copy of base env with case-insensitive key replacement.
func withEnvOverrides(base []string, overrides map[string]string) []string {
	lowerOverrides := make(map[string]string, len(overrides))
	for k := range overrides {
		lowerOverrides[strings.ToLower(k)] = k
	}

	out := make([]string, 0, len(base)+len(overrides))
	for _, entry := range base {
		eq := strings.IndexByte(entry, '=')
		if eq > 0 {
			if _, replaced := lowerOverrides[strings.ToLower(entry[:eq])]; replaced {
				continue
			}
		}
		out = append(out, entry)
	}

	keys := make([]string, 0, len(overrides))
	for k := range overrides {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		out = append(out, k+"="+overrides[k])
	}
	return out
}
