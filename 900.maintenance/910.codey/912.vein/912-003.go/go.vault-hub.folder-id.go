package main

import (
	"bytes"
	"encoding/json"
	"io"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

type folderMapPayload struct {
	IDToPath map[string]string `json:"id_to_path"`
}

type folderIDCacheEntry struct {
	hasMap   bool
	modTime  time.Time
	size     int64
	idToPath map[string]string
}

type folderIDResolver struct {
	mu      sync.RWMutex
	entries map[string]*folderIDCacheEntry
}

var defaultFolderIDResolver = &folderIDResolver{
	entries: make(map[string]*folderIDCacheEntry),
}

var folderRescanSkipDirs = map[string]struct{}{
	".git":               {},
	".obsidian":          {},
	".trash":             {},
	".smart-env":         {},
	".space":             {},
	".claude":            {},
	".grok":              {},
	".makemd":            {},
	".vscode":            {},
	".pytest_cache":      {},
	"__pycache__":        {},
	"node_modules":       {},
	".node_modules":      {},
	"target":             {},
	"audit-wt":           {},
	"_runtime":           {},
	"localbackup":        {},
	"vault_chunks.lance": {},
	"914-009.onnx":       {},
	"914-010.lance":      {},
}

// folderMapPath returns the canonical cross-language folder file_id map path.
func folderMapPath(vaultRoot string) string {
	return filepath.Join(vaultRoot, "900.maintenance", "910.codey", "912.vein", "912-008.json", ",.json.folder-file-id-map.json") // file-id-bootstrap
}

func cleanRelSlash(raw string) string {
	s := strings.TrimSpace(strings.ReplaceAll(raw, "\\", "/"))
	s = strings.Trim(s, "/")
	if s == "" || s == "." {
		return ""
	}
	cleaned := path.Clean(s)
	if cleaned == "." || cleaned == "/" {
		return ""
	}
	return strings.TrimPrefix(cleaned, "/")
}

func vaultCacheKey(vaultRoot string) string {
	return strings.ToLower(filepath.Clean(strings.TrimSpace(vaultRoot)))
}

func isExistingDir(p string) bool {
	if strings.TrimSpace(p) == "" {
		return false
	}
	info, err := os.Stat(p)
	return err == nil && info.IsDir()
}

func resetFolderIDCache() {
	defaultFolderIDResolver.mu.Lock()
	defaultFolderIDResolver.entries = make(map[string]*folderIDCacheEntry)
	defaultFolderIDResolver.mu.Unlock()
}

func readFolderMapFile(mapPath string) (map[string]string, error) {
	raw, err := os.ReadFile(mapPath)
	if err != nil {
		return nil, err
	}
	raw = bytes.TrimPrefix(bytes.TrimSpace(raw), []byte{0xEF, 0xBB, 0xBF})
	var payload folderMapPayload
	if err := json.Unmarshal(raw, &payload); err != nil {
		return nil, err
	}
	out := make(map[string]string, len(payload.IDToPath))
	for fid, rel := range payload.IDToPath {
		k := strings.TrimSpace(fid)
		v := cleanRelSlash(rel)
		if k != "" && v != "" {
			out[k] = v
		}
	}
	return out, nil
}

func (r *folderIDResolver) lookupCached(cleanRoot, fid string, forceReload bool) (string, bool) {
	key := vaultCacheKey(cleanRoot)
	mapPath := folderMapPath(cleanRoot)
	st, statErr := os.Stat(mapPath)
	hasMap := statErr == nil && !st.IsDir()

	if !forceReload {
		r.mu.RLock()
		entry := r.entries[key]
		if entry != nil {
			upToDate := (!hasMap && !entry.hasMap) ||
				(hasMap && entry.hasMap && entry.modTime.Equal(st.ModTime()) && entry.size == st.Size())
			if upToDate {
				rel, ok := entry.idToPath[fid]
				r.mu.RUnlock()
				return rel, ok
			}
		}
		r.mu.RUnlock()
	}

	var loaded map[string]string
	if hasMap {
		parsed, err := readFolderMapFile(mapPath)
		if err == nil {
			loaded = parsed
		} else {
			hasMap = false
		}
	}
	if loaded == nil {
		loaded = make(map[string]string)
	}

	r.mu.Lock()
	entry := &folderIDCacheEntry{
		hasMap:   hasMap,
		idToPath: loaded,
	}
	if hasMap {
		entry.modTime = st.ModTime()
		entry.size = st.Size()
	}
	r.entries[key] = entry
	rel, ok := entry.idToPath[fid]
	r.mu.Unlock()
	return rel, ok
}

func (r *folderIDResolver) mergeDiscovered(cleanRoot string, discovered map[string]string) {
	if len(discovered) == 0 {
		return
	}
	key := vaultCacheKey(cleanRoot)
	r.mu.Lock()
	defer r.mu.Unlock()

	prev := r.entries[key]
	nextMap := make(map[string]string, len(discovered))
	if prev != nil {
		for k, v := range prev.idToPath {
			nextMap[k] = v
		}
	}
	for k, v := range discovered {
		if k != "" && v != "" {
			nextMap[k] = v
		}
	}

	nextEntry := &folderIDCacheEntry{
		idToPath: nextMap,
	}
	if prev != nil {
		nextEntry.hasMap = prev.hasMap
		nextEntry.modTime = prev.modTime
		nextEntry.size = prev.size
	}
	r.entries[key] = nextEntry
}

func stripYAMLQuotes(v string) string {
	s := strings.TrimSpace(v)
	if len(s) >= 2 {
		if (s[0] == '"' && s[len(s)-1] == '"') || (s[0] == '\'' && s[len(s)-1] == '\'') {
			return strings.TrimSpace(s[1 : len(s)-1])
		}
	}
	return s
}

func parseFolderNoteFrontmatter(notePath string) (fid string, isFolder bool) {
	f, err := os.Open(notePath)
	if err != nil {
		return "", false
	}
	defer f.Close()

	raw, err := io.ReadAll(io.LimitReader(f, 4096))
	if err != nil || len(raw) == 0 {
		return "", false
	}
	raw = bytes.TrimPrefix(raw, []byte{0xEF, 0xBB, 0xBF})
	text := strings.ReplaceAll(string(raw), "\r\n", "\n")
	if !strings.HasPrefix(text, "---\n") {
		return "", false
	}
	rest := text[4:]
	endIdx := strings.Index(rest, "\n---")
	if endIdx < 0 {
		return "", false
	}
	fm := rest[:endIdx]

	var (
		rawSourceID string
		inTypeList  bool
	)
	for _, line := range strings.Split(fm, "\n") {
		trimmed := strings.TrimSpace(line)
		if trimmed == "" || strings.HasPrefix(trimmed, "#") {
			continue
		}
		isIndented := strings.HasPrefix(line, " ") || strings.HasPrefix(line, "\t")
		if inTypeList {
			if isIndented {
				if strings.HasPrefix(trimmed, "-") {
					item := stripYAMLQuotes(strings.TrimSpace(trimmed[1:]))
					if strings.EqualFold(item, "folder") {
						isFolder = true
					}
				}
				continue
			}
			inTypeList = false
		}
		if isIndented {
			continue
		}
		colon := strings.IndexByte(trimmed, ':')
		if colon <= 0 {
			continue
		}
		key := strings.ToLower(strings.TrimSpace(trimmed[:colon]))
		val := strings.TrimSpace(trimmed[colon+1:])
		switch key {
		case "file_id":
			if v := stripYAMLQuotes(val); v != "" {
				fid = v
			}
		case "raw_source_id":
			if v := stripYAMLQuotes(val); v != "" {
				rawSourceID = v
			}
		case "folder_path":
			if val != "" {
				isFolder = true
			}
		case "type":
			if val == "" {
				inTypeList = true
			} else {
				cleanVal := strings.Trim(val, "[]")
				for _, part := range strings.Split(cleanVal, ",") {
					if strings.EqualFold(stripYAMLQuotes(part), "folder") {
						isFolder = true
						break
					}
				}
			}
		}
	}
	if fid == "" {
		fid = rawSourceID
	}
	return fid, isFolder
}

func rescanVaultFolderIDs(cleanRoot, targetFID string) (string, map[string]string) {
	discovered := make(map[string]string)
	foundTarget := ""
	if !isExistingDir(cleanRoot) {
		return "", discovered
	}

	_ = filepath.WalkDir(cleanRoot, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			if d != nil && d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if !d.IsDir() {
			return nil
		}
		if p != cleanRoot {
			name := d.Name()
			if strings.HasPrefix(name, ".") {
				return filepath.SkipDir
			}
			if _, skip := folderRescanSkipDirs[strings.ToLower(name)]; skip {
				return filepath.SkipDir
			}
		}

		rel, relErr := filepath.Rel(cleanRoot, p)
		if relErr != nil || rel == "." {
			return nil
		}
		relSlash := cleanRelSlash(rel)
		if relSlash == "" {
			return nil
		}

		exactNote := filepath.Join(p, d.Name()+".md")
		if isRegularFile(exactNote) {
			if fid, _ := parseFolderNoteFrontmatter(exactNote); fid != "" {
				discovered[fid] = relSlash
				if fid == targetFID {
					foundTarget = relSlash
				}
				return nil
			}
		}

		if targetFID != "" && foundTarget == "" {
			entries, readErr := os.ReadDir(p)
			if readErr == nil {
				for _, ent := range entries {
					if ent.IsDir() {
						continue
					}
					n := ent.Name()
					if !strings.HasSuffix(strings.ToLower(n), ".md") ||
						strings.EqualFold(n, "VAULT.md") ||
						strings.EqualFold(n, "space.md") ||
						strings.EqualFold(n, "AGENTS.md") ||
						strings.EqualFold(n, "README.md") {
						continue
					}
					candPath := filepath.Join(p, n)
					fid, isFolder := parseFolderNoteFrontmatter(candPath)
					if fid != "" && isFolder {
						discovered[fid] = relSlash
						if fid == targetFID {
							foundTarget = relSlash
							break
						}
					}
				}
			}
		}
		return nil
	})
	return foundTarget, discovered
}

// RelByID resolves a permanent folder file_id to its live vault-relative POSIX path
// using O(1) per-vault caching and rename-immune self-heal.
func RelByID(vaultRoot, fid, fallback string) string {
	cleanFID := strings.TrimSpace(fid)
	cleanFB := cleanRelSlash(fallback)
	if cleanFID == "" {
		return cleanFB
	}

	trimmedRoot := strings.TrimSpace(vaultRoot)
	if trimmedRoot == "" {
		return cleanFB
	}
	cleanRoot := filepath.Clean(trimmedRoot)

	if rel, ok := defaultFolderIDResolver.lookupCached(cleanRoot, cleanFID, false); ok && rel != "" {
		if isExistingDir(filepath.Join(cleanRoot, filepath.FromSlash(rel))) {
			return rel
		}
		// Live self-heal step 1: force-reload canonical folder map in case it was updated on disk.
		if rel2, ok2 := defaultFolderIDResolver.lookupCached(cleanRoot, cleanFID, true); ok2 && rel2 != "" {
			if isExistingDir(filepath.Join(cleanRoot, filepath.FromSlash(rel2))) {
				return rel2
			}
			rel = rel2
		}
		// Live self-heal step 2: rescan live folder notes for moved/renamed folder.
		if healed, discovered := rescanVaultFolderIDs(cleanRoot, cleanFID); healed != "" {
			defaultFolderIDResolver.mergeDiscovered(cleanRoot, discovered)
			return healed
		}
		// Live self-heal step 3: fall back gracefully if fallback exists on disk, else return canonical map path.
		if cleanFB != "" && isExistingDir(filepath.Join(cleanRoot, filepath.FromSlash(cleanFB))) {
			return cleanFB
		}
		return rel
	}

	// Not found in map (or map file absent, e.g., isolated unit test temp dirs).
	if cleanFB != "" && isExistingDir(filepath.Join(cleanRoot, filepath.FromSlash(cleanFB))) {
		return cleanFB
	}
	if isExistingDir(cleanRoot) {
		if healed, discovered := rescanVaultFolderIDs(cleanRoot, cleanFID); healed != "" {
			defaultFolderIDResolver.mergeDiscovered(cleanRoot, discovered)
			return healed
		}
	}
	return cleanFB
}

// DirByID resolves a permanent folder file_id to its live absolute filesystem directory path.
func DirByID(vaultRoot, fid, fallback string) string {
	rel := RelByID(vaultRoot, fid, fallback)
	trimmedRoot := strings.TrimSpace(vaultRoot)
	if trimmedRoot == "" {
		return filepath.FromSlash(rel)
	}
	if rel == "" {
		return filepath.Clean(trimmedRoot)
	}
	return filepath.Join(filepath.Clean(trimmedRoot), filepath.FromSlash(rel))
}

// NameByID resolves a permanent folder file_id to its live leaf folder name.
func NameByID(vaultRoot, fid, fallback string) string {
	rel := RelByID(vaultRoot, fid, fallback)
	if rel != "" {
		base := path.Base(rel)
		if base != "" && base != "." && base != "/" {
			return base
		}
	}
	cleanFB := cleanRelSlash(fallback)
	if cleanFB != "" {
		base := path.Base(cleanFB)
		if base != "" && base != "." && base != "/" {
			return base
		}
	}
	return strings.TrimSpace(fallback)
}
