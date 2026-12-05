package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"path"
	"sort"
	"strings"
	"sync"
	"time"
)

// CommandRunner runs a vault-rs subcommand and returns raw stdout bytes.
type CommandRunner func(ctx context.Context, args ...string) ([]byte, error)

// IDLookupResult is the JSON payload returned by GET /id.
type IDLookupResult struct {
	OK      bool   `json:"ok"`
	Query   string `json:"query,omitempty"`
	FileID  string `json:"file_id,omitempty"`
	Stem    string `json:"stem,omitempty"`
	RelPath string `json:"rel_path,omitempty"`
	Outlink string `json:"outlink,omitempty"`
	Match   string `json:"match,omitempty"`
	Source  string `json:"source"`
	Error   string `json:"error,omitempty"`
}

// CacheAgesSec reports cache freshness in seconds (-1 means not yet populated).
type CacheAgesSec struct {
	IDs       float64 `json:"ids"`
	AgentsMap float64 `json:"agents_map"`
	HomeStats float64 `json:"home_stats"`
}

// CachedCounts reports in-memory cache sizes.
type CachedCounts struct {
	IDs            int `json:"ids"`
	Stems          int `json:"stems"`
	AgentsMapBytes int `json:"agents_map_bytes"`
	HomeStatsBytes int `json:"home_stats_bytes"`
}

// CacheStats summarizes snapshot ages, item counts, and recent refresh errors.
type CacheStats struct {
	AgesSec    CacheAgesSec      `json:"cache_ages_sec"`
	Counts     CachedCounts      `json:"cached_counts"`
	LastErrors map[string]string `json:"last_errors,omitempty"`
}

// HubCache maintains thread-safe in-memory snapshots backed by vault-rs.exe.
type HubCache struct {
	mu     sync.RWMutex
	runner CommandRunner

	idToRel     map[string]string
	stemToID    map[string]string
	sortedIDs   []string
	idUpdatedAt time.Time

	agentsMapRaw    json.RawMessage
	agentsUpdatedAt time.Time

	homeStatsRaw  json.RawMessage
	homeUpdatedAt time.Time

	lastErrors map[string]string
}

// NewHubCache constructs an empty HubCache bound to runner.
func NewHubCache(runner CommandRunner) *HubCache {
	return &HubCache{
		runner:     runner,
		idToRel:    make(map[string]string),
		stemToID:   make(map[string]string),
		lastErrors: make(map[string]string),
	}
}

// normalizeRelPath standardizes path separators to forward slashes.
func normalizeRelPath(rel string) string {
	return strings.ReplaceAll(strings.TrimSpace(rel), "\\", "/")
}

// extractStem extracts the note stem (filename without .md/.base/.canvas) from a relative path.
func extractStem(relPath string) string {
	norm := normalizeRelPath(relPath)
	base := path.Base(norm)
	if base == "." || base == "/" {
		return ""
	}
	ext := path.Ext(base)
	switch strings.ToLower(ext) {
	case ".md", ".base", ".canvas":
		return base[:len(base)-len(ext)]
	default:
		return base
	}
}

// SetIDs atomically swaps the file_id and stem lookup indexes.
func (c *HubCache) SetIDs(entries map[string]string, at time.Time) {
	nextIDToRel := make(map[string]string, len(entries))
	sortedIDs := make([]string, 0, len(entries))
	for id, rel := range entries {
		cleanID := strings.TrimSpace(id)
		cleanRel := normalizeRelPath(rel)
		if cleanID == "" || cleanRel == "" {
			continue
		}
		nextIDToRel[cleanID] = cleanRel
		sortedIDs = append(sortedIDs, cleanID)
	}
	sort.Strings(sortedIDs)

	nextStemToID := make(map[string]string, len(sortedIDs))
	for _, id := range sortedIDs {
		rel := nextIDToRel[id]
		stem := extractStem(rel)
		if stem == "" {
			continue
		}
		key := strings.ToLower(stem)
		if existingID, exists := nextStemToID[key]; !exists {
			nextStemToID[key] = id
		} else if len(rel) < len(nextIDToRel[existingID]) {
			// Deterministic tie-break: prefer shorter relative path on duplicate stems.
			nextStemToID[key] = id
		}
	}

	c.mu.Lock()
	c.idToRel = nextIDToRel
	c.stemToID = nextStemToID
	c.sortedIDs = sortedIDs
	c.idUpdatedAt = at
	delete(c.lastErrors, "ids")
	c.mu.Unlock()
}

// SetAgentsMap atomically swaps the cached agents-map JSON snapshot.
func (c *HubCache) SetAgentsMap(raw json.RawMessage, at time.Time) {
	cp := append(json.RawMessage(nil), raw...)
	c.mu.Lock()
	c.agentsMapRaw = cp
	c.agentsUpdatedAt = at
	delete(c.lastErrors, "agents_map")
	c.mu.Unlock()
}

// SetHomeStats atomically swaps the cached home-stats JSON snapshot.
func (c *HubCache) SetHomeStats(raw json.RawMessage, at time.Time) {
	cp := append(json.RawMessage(nil), raw...)
	c.mu.Lock()
	c.homeStatsRaw = cp
	c.homeUpdatedAt = at
	delete(c.lastErrors, "home_stats")
	c.mu.Unlock()
}

func (c *HubCache) recordError(key string, err error) {
	if err == nil {
		return
	}
	c.mu.Lock()
	c.lastErrors[key] = err.Error()
	c.mu.Unlock()
}

// RefreshIDs runs `vault-rs scan-ids --json` and atomically replaces the ID index.
// On transient error, the previously valid cache snapshot is preserved.
func (c *HubCache) RefreshIDs(ctx context.Context) error {
	if c.runner == nil {
		return errors.New("command runner not configured")
	}
	out, err := c.runner(ctx, "scan-ids", "--json")
	if err != nil {
		c.recordError("ids", err)
		return err
	}
	var parsed map[string]string
	if err := json.Unmarshal(out, &parsed); err != nil {
		parseErr := fmt.Errorf("invalid scan-ids JSON: %w", err)
		c.recordError("ids", parseErr)
		return parseErr
	}
	c.SetIDs(parsed, time.Now())
	return nil
}

// RefreshAgentsMap runs `vault-rs agents-map --json` and atomically replaces the snapshot.
// On transient error, the previously valid cache snapshot is preserved.
func (c *HubCache) RefreshAgentsMap(ctx context.Context) error {
	if c.runner == nil {
		return errors.New("command runner not configured")
	}
	out, err := c.runner(ctx, "agents-map", "--json")
	if err != nil {
		c.recordError("agents_map", err)
		return err
	}
	if !json.Valid(out) {
		parseErr := errors.New("invalid agents-map JSON")
		c.recordError("agents_map", parseErr)
		return parseErr
	}
	c.SetAgentsMap(json.RawMessage(out), time.Now())
	return nil
}

// RefreshHomeStats runs `vault-rs home-stats --json` and atomically replaces the snapshot.
// On transient error, the previously valid cache snapshot is preserved.
func (c *HubCache) RefreshHomeStats(ctx context.Context) error {
	if c.runner == nil {
		return errors.New("command runner not configured")
	}
	out, err := c.runner(ctx, "home-stats", "--json")
	if err != nil {
		c.recordError("home_stats", err)
		return err
	}
	if !json.Valid(out) {
		parseErr := errors.New("invalid home-stats JSON")
		c.recordError("home_stats", parseErr)
		return parseErr
	}
	c.SetHomeStats(json.RawMessage(out), time.Now())
	return nil
}

// RefreshAll executes all three vault-rs snapshot refreshes concurrently in
// parallel goroutines and atomically swaps each snapshot upon success.
func (c *HubCache) RefreshAll(ctx context.Context) map[string]error {
	var (
		wg   sync.WaitGroup
		mu   sync.Mutex
		errs = make(map[string]error)
	)

	tasks := []struct {
		name string
		fn   func(context.Context) error
	}{
		{"ids", c.RefreshIDs},
		{"agents_map", c.RefreshAgentsMap},
		{"home_stats", c.RefreshHomeStats},
	}

	wg.Add(len(tasks))
	for _, t := range tasks {
		task := t
		go func() {
			defer wg.Done()
			if err := task.fn(ctx); err != nil {
				mu.Lock()
				errs[task.name] = err
				mu.Unlock()
			}
		}()
	}
	wg.Wait()
	return errs
}

// cleanLookupQuery normalizes wikilinks, surrounding quotes, and optional aliases/headings.
func cleanLookupQuery(raw string) string {
	q := strings.TrimSpace(raw)
	if strings.HasPrefix(q, "[[") && strings.HasSuffix(q, "]]") && len(q) >= 4 {
		q = strings.TrimSpace(q[2 : len(q)-2])
		if idx := strings.IndexByte(q, '|'); idx >= 0 {
			q = strings.TrimSpace(q[:idx])
		}
		if idx := strings.IndexByte(q, '#'); idx >= 0 {
			q = strings.TrimSpace(q[:idx])
		}
	}
	q = strings.Trim(q, `"'`)
	return strings.TrimSpace(q)
}

func makeIDResult(id, rel, match string) IDLookupResult {
	stem := extractStem(rel)
	return IDLookupResult{
		OK:      true,
		FileID:  id,
		Stem:    stem,
		RelPath: rel,
		Outlink: fmt.Sprintf("- %q  # %s", id, stem),
		Match:   match,
		Source:  "go-mem-cache",
	}
}

// LookupID resolves a query in sub-millisecond time from the in-memory cache by:
// 1) exact file_id, 2) exact stem (case-insensitive, with [[wikilink]] and .md stripping),
// 3) exact rel_path (case-insensitive), 4) deterministic substring match on stem or rel_path.
func (c *HubCache) LookupID(query string) IDLookupResult {
	q := cleanLookupQuery(query)
	if q == "" {
		return IDLookupResult{
			OK:     false,
			Query:  query,
			Source: "go-mem-cache",
			Error:  "empty query",
		}
	}

	qLower := strings.ToLower(q)
	stemQuery := qLower
	if strings.HasSuffix(stemQuery, ".md") {
		stemQuery = stemQuery[:len(stemQuery)-3]
	}
	normQuery := strings.ToLower(normalizeRelPath(q))

	c.mu.RLock()
	defer c.mu.RUnlock()

	// 1. Exact file_id match.
	if rel, ok := c.idToRel[q]; ok {
		return makeIDResult(q, rel, "exact_id")
	}
	if qLower != q {
		if rel, ok := c.idToRel[qLower]; ok {
			return makeIDResult(qLower, rel, "exact_id")
		}
	}

	// 2. Exact stem match (case-insensitive).
	if id, ok := c.stemToID[stemQuery]; ok {
		if rel, exists := c.idToRel[id]; exists {
			return makeIDResult(id, rel, "exact_stem")
		}
	}

	// 3. Exact relative path match (case-insensitive).
	for _, id := range c.sortedIDs {
		rel := c.idToRel[id]
		if strings.ToLower(rel) == normQuery {
			return makeIDResult(id, rel, "exact_path")
		}
	}

	// 4. Deterministic substring match (prefer shortest stem match, then shortest rel_path match).
	var bestStemID, bestStemRel string
	bestStemLen := math.MaxInt
	var bestPathID, bestPathRel string
	bestPathLen := math.MaxInt

	for _, id := range c.sortedIDs {
		rel := c.idToRel[id]
		stem := extractStem(rel)
		stemLower := strings.ToLower(stem)
		if strings.Contains(stemLower, stemQuery) {
			if len(stem) < bestStemLen {
				bestStemLen = len(stem)
				bestStemID = id
				bestStemRel = rel
			}
			continue
		}
		if strings.Contains(strings.ToLower(rel), normQuery) {
			if len(rel) < bestPathLen {
				bestPathLen = len(rel)
				bestPathID = id
				bestPathRel = rel
			}
		}
	}

	if bestStemID != "" {
		return makeIDResult(bestStemID, bestStemRel, "substring_stem")
	}
	if bestPathID != "" {
		return makeIDResult(bestPathID, bestPathRel, "substring_path")
	}

	return IDLookupResult{
		OK:     false,
		Query:  query,
		Source: "go-mem-cache",
		Error:  "not found",
	}
}

// GetAgentsMap returns a copy of the cached agents-map JSON payload and its timestamp.
func (c *HubCache) GetAgentsMap() (json.RawMessage, time.Time, bool) {
	c.mu.RLock()
	defer c.mu.RUnlock()
	if len(c.agentsMapRaw) == 0 {
		return nil, time.Time{}, false
	}
	cp := append(json.RawMessage(nil), c.agentsMapRaw...)
	return cp, c.agentsUpdatedAt, true
}

// GetHomeStats returns a copy of the cached home-stats JSON payload and its timestamp.
func (c *HubCache) GetHomeStats() (json.RawMessage, time.Time, bool) {
	c.mu.RLock()
	defer c.mu.RUnlock()
	if len(c.homeStatsRaw) == 0 {
		return nil, time.Time{}, false
	}
	cp := append(json.RawMessage(nil), c.homeStatsRaw...)
	return cp, c.homeUpdatedAt, true
}

func ageSec(now, updatedAt time.Time) float64 {
	if updatedAt.IsZero() {
		return -1
	}
	sec := now.Sub(updatedAt).Seconds()
	if sec < 0 {
		sec = 0
	}
	return round1(sec)
}

func round1(v float64) float64 {
	return math.Round(v*10) / 10
}

// SnapshotStats returns thread-safe metrics for GET /health.
func (c *HubCache) SnapshotStats(now time.Time) CacheStats {
	c.mu.RLock()
	defer c.mu.RUnlock()

	var errCopy map[string]string
	if len(c.lastErrors) > 0 {
		errCopy = make(map[string]string, len(c.lastErrors))
		for k, v := range c.lastErrors {
			errCopy[k] = v
		}
	}

	return CacheStats{
		AgesSec: CacheAgesSec{
			IDs:       ageSec(now, c.idUpdatedAt),
			AgentsMap: ageSec(now, c.agentsUpdatedAt),
			HomeStats: ageSec(now, c.homeUpdatedAt),
		},
		Counts: CachedCounts{
			IDs:            len(c.idToRel),
			Stems:          len(c.stemToID),
			AgentsMapBytes: len(c.agentsMapRaw),
			HomeStatsBytes: len(c.homeStatsRaw),
		},
		LastErrors: errCopy,
	}
}
