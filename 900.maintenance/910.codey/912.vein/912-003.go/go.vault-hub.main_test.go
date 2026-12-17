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
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestFindVaultRootAndVaultRs(t *testing.T) {
	t.Setenv("VAULT_ROOT", "")
	t.Setenv("VAULT_RS_BIN", "")

	tmp := t.TempDir()
	// 1. Primary v3 anchor: VAULT.md in any vault directory name (ignoring nested L1 AGENTS.md).
	vaultDir := filepath.Join(tmp, "my-wiki-vault")
	nestedDir := DirByID(vaultDir, "fld912003g", "900.maintenance/910.codey/912.vein/912-003.go")
	if err := os.MkdirAll(nestedDir, 0o755); err != nil {
		t.Fatalf("mkdir nested: %v", err)
	}
	if err := os.WriteFile(filepath.Join(vaultDir, "VAULT.md"), []byte("# VAULT\n"), 0o644); err != nil {
		t.Fatalf("write VAULT.md: %v", err)
	}
	maintDir := DirByID(vaultDir, "q0xak1fez2", "900.maintenance")
	if err := os.WriteFile(filepath.Join(maintDir, "AGENTS.md"), []byte("# L1 maint\n"), 0o644); err != nil {
		t.Fatalf("write nested L1 AGENTS.md: %v", err)
	}

	gotRoot, err := findVaultRoot(nestedDir)
	if err != nil {
		t.Fatalf("findVaultRoot (VAULT.md) failed: %v", err)
	}
	if filepath.Clean(gotRoot) != filepath.Clean(vaultDir) {
		t.Fatalf("findVaultRoot (VAULT.md) = %q, want %q", gotRoot, vaultDir)
	}

	// 2. Live vault anchor: space.md
	spaceDir := filepath.Join(tmp, "obsidian", "vault", "space")
	spaceNested := DirByID(spaceDir, "fld912003g", "900.maintenance/910.codey/912.vein/912-003.go")
	if err := os.MkdirAll(spaceNested, 0o755); err != nil {
		t.Fatalf("mkdir space nested: %v", err)
	}
	if err := os.WriteFile(filepath.Join(spaceDir, "space.md"), []byte("# space\n"), 0o644); err != nil {
		t.Fatalf("write space.md: %v", err)
	}
	gotSpace, err := findVaultRoot(spaceNested)
	if err != nil {
		t.Fatalf("findVaultRoot (space.md) failed: %v", err)
	}
	if filepath.Clean(gotSpace) != filepath.Clean(spaceDir) {
		t.Fatalf("findVaultRoot (space.md) = %q, want %q", gotSpace, spaceDir)
	}

	// 3. Obsidian directory anchor: .obsidian/
	obsDir := filepath.Join(tmp, "obsidian-only")
	obsSub := filepath.Join(obsDir, "notes", "sub")
	if err := os.MkdirAll(filepath.Join(obsDir, ".obsidian"), 0o755); err != nil {
		t.Fatalf("mkdir .obsidian: %v", err)
	}
	if err := os.MkdirAll(obsSub, 0o755); err != nil {
		t.Fatalf("mkdir obsSub: %v", err)
	}
	gotObs, err := findVaultRoot(obsSub)
	if err != nil || filepath.Clean(gotObs) != filepath.Clean(obsDir) {
		t.Fatalf("findVaultRoot (.obsidian) = (%q, %v), want %q", gotObs, err, obsDir)
	}

	// 4. Legacy AGENTS.md fallback (both space/AGENTS.md and custom dir with AGENTS.md + maintenance dir).
	legacySpace := filepath.Join(tmp, "legacy", "space")
	legacyNested := DirByID(legacySpace, "fld912003g", "900.maintenance/910.codey/912.vein/912-003.go")
	if err := os.MkdirAll(legacyNested, 0o755); err != nil {
		t.Fatalf("mkdir legacy nested: %v", err)
	}
	if err := os.WriteFile(filepath.Join(legacySpace, "AGENTS.md"), []byte("# AGENTS\n"), 0o644); err != nil {
		t.Fatalf("write legacy AGENTS.md: %v", err)
	}
	gotLegacy, err := findVaultRoot(legacyNested)
	if err != nil || filepath.Clean(gotLegacy) != filepath.Clean(legacySpace) {
		t.Fatalf("findVaultRoot (legacy AGENTS.md) = (%q, %v), want %q", gotLegacy, err, legacySpace)
	}

	// 5. VAULT_ROOT env override accepts VAULT.md / space.md / legacy AGENTS.md roots.
	t.Setenv("VAULT_ROOT", vaultDir)
	gotEnv, err := findVaultRoot(tmp)
	if err != nil || filepath.Clean(gotEnv) != filepath.Clean(vaultDir) {
		t.Fatalf("findVaultRoot (VAULT_ROOT env) = (%q, %v), want %q", gotEnv, err, vaultDir)
	}
	t.Setenv("VAULT_ROOT", "")

	rsBin := filepath.Join(DirByID(spaceDir, "8rhnifpzxq", "900.maintenance/910.codey/914.data"), "_runtime", "vault-rs", "vault-rs.exe")
	if err := os.MkdirAll(filepath.Dir(rsBin), 0o755); err != nil {
		t.Fatalf("mkdir runtime: %v", err)
	}
	if err := os.WriteFile(rsBin, []byte("stub"), 0o644); err != nil {
		t.Fatalf("write stub vault-rs.exe: %v", err)
	}

	gotRs, err := findVaultRs(spaceDir)
	if err != nil {
		t.Fatalf("findVaultRs failed: %v", err)
	}
	if filepath.Clean(gotRs) != filepath.Clean(rsBin) {
		t.Fatalf("findVaultRs = %q, want %q", gotRs, rsBin)
	}

	// Verify env override works cleanly too.
	altBin := filepath.Join(tmp, "custom-vault-rs.exe")
	if err := os.WriteFile(altBin, []byte("alt"), 0o644); err != nil {
		t.Fatalf("write alt bin: %v", err)
	}
	t.Setenv("VAULT_RS_BIN", altBin)
	gotAlt, err := findVaultRs(spaceDir)
	if err != nil || filepath.Clean(gotAlt) != filepath.Clean(altBin) {
		t.Fatalf("findVaultRs env override = (%q, %v), want %q", gotAlt, err, altBin)
	}
}

func TestLookupID(t *testing.T) {
	cache := NewHubCache(nil)
	cache.SetIDs(map[string]string{
		"gh2tj6tq7o": "VAULT.md",
		"abc1234567": "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.name.file.vault.symbol.md",
		"xyz9876543": "900.maintenance/940.llm-wiki/941.raw/300.Field/320.Lounge/,f_sci,,cs{graph_theory};spanning-tree-notes.note.md",
	}, time.Now())

	// 1. Exact file_id lookup.
	res := cache.LookupID("gh2tj6tq7o")
	if !res.OK || res.FileID != "gh2tj6tq7o" || res.Stem != "VAULT" || res.RelPath != "VAULT.md" {
		t.Fatalf("exact id mismatch: %+v", res)
	}
	if res.Outlink != `- "gh2tj6tq7o"  # VAULT` {
		t.Fatalf("outlink = %q", res.Outlink)
	}
	if res.Source != "go-mem-cache" {
		t.Fatalf("source = %q, want go-mem-cache", res.Source)
	}

	// 2. Exact stem lookup (case-insensitive).
	res = cache.LookupID("vault")
	if !res.OK || res.FileID != "gh2tj6tq7o" || res.Match != "exact_stem" {
		t.Fatalf("exact stem mismatch: %+v", res)
	}

	// 3. Wikilink stripping with alias/heading.
	res = cache.LookupID("[[,.ruskill.name.file.vault.symbol|PMEST Rule]]")
	if !res.OK || res.FileID != "abc1234567" || res.Stem != ",.ruskill.name.file.vault.symbol" {
		t.Fatalf("wikilink lookup mismatch: %+v", res)
	}
	res = cache.LookupID("[[,.ruskill.name.file.vault.symbol#section-1]]")
	if !res.OK || res.FileID != "abc1234567" {
		t.Fatalf("wikilink heading lookup mismatch: %+v", res)
	}

	// 4. Substring match on stem.
	res = cache.LookupID("spanning-tree")
	if !res.OK || res.FileID != "xyz9876543" || res.Match != "substring_stem" {
		t.Fatalf("substring lookup mismatch: %+v", res)
	}

	// 5. Miss.
	res = cache.LookupID("does-not-exist-999")
	if res.OK || res.Source != "go-mem-cache" {
		t.Fatalf("expected miss, got %+v", res)
	}
}

func TestCacheRefreshAllPreservesSnapshotOnError(t *testing.T) {
	vault100 := NameByID("", "dttqnjmvhe", "100.Atlas")
	var fail atomic.Bool
	runner := func(ctx context.Context, args ...string) ([]byte, error) {
		if fail.Load() {
			return nil, errors.New("simulated transient error")
		}
		switch args[0] {
		case "scan-ids":
			return []byte(`{"id1":"VAULT.md"}`), nil
		case "agents-map":
			return []byte(fmt.Sprintf(`{"ok":true,"l1":[%q],"errors":[]}`, vault100)), nil
		case "home-stats":
			return []byte(`{"vault_100":10,"total_raw":20}`), nil
		default:
			return nil, errors.New("unexpected command")
		}
	}

	cache := NewHubCache(runner)
	errs := cache.RefreshAll(context.Background())
	if len(errs) != 0 {
		t.Fatalf("initial RefreshAll errors: %v", errs)
	}
	if res := cache.LookupID("id1"); !res.OK {
		t.Fatalf("expected id1 cached")
	}

	// Subsequent transient failure must NOT wipe previously valid snapshots.
	fail.Store(true)
	errs = cache.RefreshAll(context.Background())
	if len(errs) != 3 {
		t.Fatalf("expected 3 transient errors, got %v", errs)
	}
	if res := cache.LookupID("id1"); !res.OK {
		t.Fatalf("valid ID cache was wiped on transient error")
	}
	if raw, _, ok := cache.GetAgentsMap(); !ok || !strings.Contains(string(raw), vault100) {
		t.Fatalf("valid agents-map cache was wiped on transient error")
	}
	if raw, _, ok := cache.GetHomeStats(); !ok || !strings.Contains(string(raw), "vault_100") {
		t.Fatalf("valid home-stats cache was wiped on transient error")
	}
}

func TestHTTPHandlers(t *testing.T) {
	vault100 := NameByID("", "dttqnjmvhe", "100.Atlas")
	var (
		agentsCalls atomic.Int32
		homeCalls   atomic.Int32
		lastGrep    []string
		lastRuskill []string
	)

	runner := func(ctx context.Context, args ...string) ([]byte, error) {
		switch args[0] {
		case "scan-ids":
			return []byte(`{"gh2tj6tq7o":"VAULT.md","sk001":"900.maintenance/920.prompt/921.skill/,.cskill.demo.md"}`), nil
		case "agents-map":
			n := agentsCalls.Add(1)
			return json.Marshal(map[string]any{"ok": true, "l1": []string{vault100}, "call": n})
		case "home-stats":
			n := homeCalls.Add(1)
			return json.Marshal(map[string]any{"vault_100": 2300 + int(n)})
		case "search-text":
			lastGrep = append([]string(nil), args...)
			return []byte(`[{"rel_path":"VAULT.md","line_no":5,"line_text":"file_id: \"gh2tj6tq7o\""}]`), nil
		case "audit-ruskill":
			lastRuskill = append([]string(nil), args...)
			return []byte(`{"scanned_files":100,"total_issues":2}`), nil
		default:
			return nil, errors.New("unexpected vault-rs command: " + args[0])
		}
	}

	hub := &Hub{
		VaultRoot:   `C:\vault\space`,
		VaultRsPath: `C:\vault\space\vault-rs.exe`,
		Version:     appVersion,
		StartedAt:   time.Now().Add(-10 * time.Second),
		Cache:       NewHubCache(runner),
		Runner:      runner,
		DaemonFn: func(ctx context.Context) (*DaemonReport, error) {
			return &DaemonReport{
				OK:               true,
				ThresholdMB:      250,
				Count:            1,
				PythonCount:      1,
				TotalPythonRAMMB: 64.5,
				TotalRAMMB:       64.5,
				Processes: []DaemonProcess{
					{PID: 1234, Name: "pythonw.exe", RAMMB: 64.5, Script: ",.py.sync.gdrive.py"},
				},
			}, nil
		},
		grepSem:    make(chan struct{}, grepMaxConcurrency),
		ruskillSem: make(chan struct{}, ruskillMaxConcurrency),
	}
	if errs := hub.Cache.RefreshAll(context.Background()); len(errs) != 0 {
		t.Fatalf("seed RefreshAll failed: %v", errs)
	}

	srv := httptest.NewServer(NewMux(hub))
	defer srv.Close()

	// GET /health
	resp, err := http.Get(srv.URL + "/health")
	if err != nil {
		t.Fatalf("GET /health: %v", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("/health status = %d", resp.StatusCode)
	}
	if ct := resp.Header.Get("Content-Type"); !strings.Contains(ct, "application/json") {
		t.Fatalf("/health Content-Type = %q", ct)
	}
	var health healthResponse
	if err := json.NewDecoder(resp.Body).Decode(&health); err != nil {
		t.Fatalf("decode /health: %v", err)
	}
	if !health.OK || health.CachedCounts.IDs != 2 || health.VaultRoot != `C:\vault\space` {
		t.Fatalf("unexpected /health payload: %+v", health)
	}

	// GET /id hit + miss + bad request
	respID, err := http.Get(srv.URL + "/id?q=gh2tj6tq7o")
	if err != nil {
		t.Fatalf("GET /id: %v", err)
	}
	defer respID.Body.Close()
	if respID.StatusCode != http.StatusOK {
		t.Fatalf("/id status = %d", respID.StatusCode)
	}
	var idRes IDLookupResult
	if err := json.NewDecoder(respID.Body).Decode(&idRes); err != nil {
		t.Fatalf("decode /id: %v", err)
	}
	if !idRes.OK || idRes.Stem != "VAULT" || idRes.Source != "go-mem-cache" {
		t.Fatalf("unexpected /id payload: %+v", idRes)
	}

	respMiss, err := http.Get(srv.URL + "/id?q=nope-not-found")
	if err != nil {
		t.Fatalf("GET /id miss: %v", err)
	}
	respMiss.Body.Close()
	if respMiss.StatusCode != http.StatusNotFound {
		t.Fatalf("/id miss status = %d, want 404", respMiss.StatusCode)
	}

	respEmpty, err := http.Get(srv.URL + "/id")
	if err != nil {
		t.Fatalf("GET /id empty: %v", err)
	}
	respEmpty.Body.Close()
	if respEmpty.StatusCode != http.StatusBadRequest {
		t.Fatalf("/id empty status = %d, want 400", respEmpty.StatusCode)
	}

	// GET /agents-map cached vs ?fresh=1
	beforeAgents := agentsCalls.Load()
	rAgentsCached, err := http.Get(srv.URL + "/agents-map")
	if err != nil {
		t.Fatalf("GET /agents-map: %v", err)
	}
	rAgentsCached.Body.Close()
	if agentsCalls.Load() != beforeAgents {
		t.Fatalf("cached /agents-map unexpectedly called runner")
	}

	rAgentsFresh, err := http.Get(srv.URL + "/agents-map?fresh=1")
	if err != nil {
		t.Fatalf("GET /agents-map?fresh=1: %v", err)
	}
	rAgentsFresh.Body.Close()
	if agentsCalls.Load() != beforeAgents+1 {
		t.Fatalf("fresh /agents-map did not invoke runner")
	}

	// GET /home-stats cached vs ?fresh=1
	beforeHome := homeCalls.Load()
	rHomeCached, err := http.Get(srv.URL + "/home-stats")
	if err != nil {
		t.Fatalf("GET /home-stats: %v", err)
	}
	rHomeCached.Body.Close()
	if homeCalls.Load() != beforeHome {
		t.Fatalf("cached /home-stats unexpectedly called runner")
	}

	rHomeFresh, err := http.Get(srv.URL + "/home-stats?fresh=1")
	if err != nil {
		t.Fatalf("GET /home-stats?fresh=1: %v", err)
	}
	rHomeFresh.Body.Close()
	if homeCalls.Load() != beforeHome+1 {
		t.Fatalf("fresh /home-stats did not invoke runner")
	}

	// GET /grep valid + traversal rejection
	rGrep, err := http.Get(srv.URL + "/grep?q=gh2tj6tq7o&top=10&scope=100.Atlas&ext=.md,.py&regex=1")
	if err != nil {
		t.Fatalf("GET /grep: %v", err)
	}
	defer rGrep.Body.Close()
	if rGrep.StatusCode != http.StatusOK {
		t.Fatalf("/grep status = %d", rGrep.StatusCode)
	}
	joinedGrep := strings.Join(lastGrep, " ")
	for _, want := range []string{"search-text", "--top 10", "--scope 100.Atlas", "--ext .md,.py", "--regex", "-- gh2tj6tq7o"} {
		if !strings.Contains(joinedGrep, want) {
			t.Fatalf("grep args %q missing %q", joinedGrep, want)
		}
	}

	rGrepBad, err := http.Get(srv.URL + "/grep?q=abc&scope=../../Windows")
	if err != nil {
		t.Fatalf("GET /grep bad scope: %v", err)
	}
	rGrepBad.Body.Close()
	if rGrepBad.StatusCode != http.StatusBadRequest {
		t.Fatalf("path traversal scope status = %d, want 400", rGrepBad.StatusCode)
	}

	// GET /ruskill
	rRuskill, err := http.Get(srv.URL + "/ruskill?limit=25")
	if err != nil {
		t.Fatalf("GET /ruskill: %v", err)
	}
	defer rRuskill.Body.Close()
	if rRuskill.StatusCode != http.StatusOK {
		t.Fatalf("/ruskill status = %d", rRuskill.StatusCode)
	}
	if strings.Join(lastRuskill, " ") != "audit-ruskill --limit 25 --json --warn-only" {
		t.Fatalf("ruskill args = %v", lastRuskill)
	}

	// GET /daemons
	rDaemons, err := http.Get(srv.URL + "/daemons")
	if err != nil {
		t.Fatalf("GET /daemons: %v", err)
	}
	defer rDaemons.Body.Close()
	if rDaemons.StatusCode != http.StatusOK {
		t.Fatalf("/daemons status = %d", rDaemons.StatusCode)
	}

	// POST /refresh -> 202 Accepted; GET /refresh -> 405
	rRefGet, err := http.Get(srv.URL + "/refresh")
	if err != nil {
		t.Fatalf("GET /refresh: %v", err)
	}
	rRefGet.Body.Close()
	if rRefGet.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("GET /refresh status = %d, want 405", rRefGet.StatusCode)
	}

	rRefPost, err := http.Post(srv.URL+"/refresh", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /refresh: %v", err)
	}
	defer rRefPost.Body.Close()
	if rRefPost.StatusCode != http.StatusAccepted {
		t.Fatalf("POST /refresh status = %d, want 202", rRefPost.StatusCode)
	}
}

func TestParseDaemonProcessesJSON(t *testing.T) {
	vaultRoot := `C:\Users\example\ObsidianVault\space`

	// Array payload with mixed vault processes + unrelated node.exe + high RAM alert.
	sample := `[
		{"ProcessId":101,"Name":"pythonw.exe","WorkingSetSize":62914560,"CommandLine":"\"C:\\Python312\\pythonw.exe\" -B -X utf8 \"C:\\Users\\example\\ObsidianVault\\space\\900.maintenance\\910.codey\\912.vein\\912-001.py\\,.py.sync.gdrive.py\" --detached"},
		{"ProcessId":102,"Name":"pythonw.exe","WorkingSetSize":377487360,"CommandLine":"C:\\Python312\\pythonw.exe -B -X utf8 -m opendecider.cli serve --port 8000"},
		{"ProcessId":103,"Name":"node.exe","WorkingSetSize":209715200,"CommandLine":"\"C:\\Users\\example\\AppData\\Local\\cursor-agent\\versions\\1.0\\node.exe\" C:\\Users\\example\\AppData\\Local\\cursor-agent\\versions\\1.0\\index.js --system-prompt C:\\Users\\example\\AppData\\Local\\VaultCli\\prompts\\cursor-minion.prompt.md"},
		{"ProcessId":104,"Name":"node.exe","WorkingSetSize":104857600,"CommandLine":"C:\\Program Files\\SomeOtherApp\\node.exe unrelated.js"},
		{"ProcessId":105,"Name":"vault-hub.exe","WorkingSetSize":12582912,"CommandLine":"vault-hub.exe serve --addr 127.0.0.1:17940"}
	]`

	rep, err := ParseDaemonProcessesJSON([]byte(sample), vaultRoot)
	if err != nil {
		t.Fatalf("ParseDaemonProcessesJSON array: %v", err)
	}
	if !rep.OK {
		t.Fatalf("expected rep.OK=true")
	}
	if rep.Count != 4 {
		t.Fatalf("count = %d, want 4 (unrelated node.exe should be excluded)", rep.Count)
	}
	if rep.PythonCount != 2 {
		t.Fatalf("python_count = %d, want 2", rep.PythonCount)
	}
	if rep.TotalPythonRAMMB != 420.0 {
		t.Fatalf("total_python_ram_mb = %.1f, want 420.0", rep.TotalPythonRAMMB)
	}
	if rep.HighRAMCount != 1 {
		t.Fatalf("high_ram_count = %d, want 1", rep.HighRAMCount)
	}
	// Sorted descending by RAM: PID 102 (360MB) first.
	if rep.Processes[0].PID != 102 || !rep.Processes[0].HighRAMAlert || rep.Processes[0].Script != "-m opendecider.cli" {
		t.Fatalf("first process unexpected: %+v", rep.Processes[0])
	}
	if rep.Processes[1].Script != "cursor-agent:cursor-minion" {
		t.Fatalf("second process script = %q, want cursor-agent:cursor-minion", rep.Processes[1].Script)
	}
	if rep.Processes[2].Script != ",.py.sync.gdrive.py" {
		t.Fatalf("third process script = %q, want ,.py.sync.gdrive.py", rep.Processes[2].Script)
	}
	if rep.Processes[3].Script != "vault-hub serve" {
		t.Fatalf("fourth process script = %q, want vault-hub serve", rep.Processes[3].Script)
	}

	// Single object edge case (PowerShell ConvertTo-Json with 1 item).
	single := `{"ProcessId":201,"Name":"vault-hub.exe","WorkingSetSize":10485760,"CommandLine":"vault-hub.exe serve"}`
	repSingle, err := ParseDaemonProcessesJSON([]byte(single), vaultRoot)
	if err != nil || repSingle.Count != 1 || repSingle.Processes[0].RAMMB != 10.0 {
		t.Fatalf("single object parse failed: (%+v, %v)", repSingle, err)
	}

	// Empty / null edge case.
	repEmpty, err := ParseDaemonProcessesJSON([]byte("null"), vaultRoot)
	if err != nil || repEmpty.Count != 0 || len(repEmpty.Processes) != 0 {
		t.Fatalf("null parse failed: (%+v, %v)", repEmpty, err)
	}
}

func TestInspectDaemonsLiveSmoke(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()

	vaultRoot, _ := findVaultRoot("")
	rep, err := InspectDaemons(ctx, vaultRoot)
	if err != nil {
		t.Fatalf("InspectDaemons live smoke failed: %v", err)
	}
	if !rep.OK || rep.ThresholdMB != 250.0 {
		t.Fatalf("unexpected live report header: %+v", rep)
	}
	if rep.PythonCount > rep.Count {
		t.Fatalf("python_count (%d) > count (%d)", rep.PythonCount, rep.Count)
	}
}

func TestIsLoopbackAddr(t *testing.T) {
	valid := []string{"127.0.0.1:17940", "localhost:17940", "[::1]:17940"}
	for _, a := range valid {
		if !isLoopbackAddr(a) {
			t.Fatalf("expected %q to be valid loopback addr", a)
		}
	}
	invalid := []string{"0.0.0.0:17940", ":17940", "192.168.1.10:17940", "example.com:80", "bad"}
	for _, a := range invalid {
		if isLoopbackAddr(a) {
			t.Fatalf("expected %q to be rejected as non-loopback", a)
		}
	}
}

func TestQuerySubcommandWhenHubNotRunning(t *testing.T) {
	// Pick an ephemeral unused loopback port by binding and closing immediately.
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listen ephemeral: %v", err)
	}
	unusedAddr := ln.Addr().String()
	_ = ln.Close()

	var stdout, stderr bytes.Buffer
	code := runCLI([]string{"query", "--addr", unusedAddr, "--timeout-ms", "1500", "/health"}, &stdout, &stderr)
	if code != 1 {
		t.Fatalf("exit code = %d, want 1 (stdout=%s stderr=%s)", code, stdout.String(), stderr.String())
	}
	var payload map[string]any
	if err := json.Unmarshal(stdout.Bytes(), &payload); err != nil {
		t.Fatalf("invalid JSON from offline query: %v (raw=%q)", err, stdout.String())
	}
	if payload["ok"] != false || payload["hub_running"] != false {
		t.Fatalf("unexpected offline query payload: %v", payload)
	}
}

func testSHA12Bytes(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])[:12]
}

func mustWriteFile(t *testing.T, p string, data []byte) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
		t.Fatalf("mkdir %s: %v", filepath.Dir(p), err)
	}
	if err := os.WriteFile(p, data, 0o644); err != nil {
		t.Fatalf("write %s: %v", p, err)
	}
}

func TestControlTowerEndpoint(t *testing.T) {
	tmpVault := t.TempDir()
	tmpLocalAppData := t.TempDir()
	t.Setenv("LOCALAPPDATA", tmpLocalAppData)

	pyDir := DirByID(tmpVault, "jykjezukut", "900.maintenance/910.codey/912.vein/912-001.py")
	rsDir := DirByID(tmpVault, "fld912002r", "900.maintenance/910.codey/912.vein/912-002.rs")
	goDir := DirByID(tmpVault, "fld912003g", "900.maintenance/910.codey/912.vein/912-003.go")
	mjsDir := DirByID(tmpVault, "nodeesm911", "900.maintenance/910.codey/912.vein/912-004.mjs")
	harnessDir := DirByID(tmpVault, "febnhxds", "900.maintenance/910.codey/915.code-harness")
	dataDir := DirByID(tmpVault, "8rhnifpzxq", "900.maintenance/910.codey/914.data")
	logsDir := DirByID(tmpVault, "fncb0becba", "900.maintenance/910.codey/919.logs")

	// 1. Seed all 5 canonical code zones + skipped directories that MUST be ignored.
	mustWriteFile(t, filepath.Join(pyDir, ",.py.a.py"), []byte("print(1)\n"))
	mustWriteFile(t, filepath.Join(pyDir, "sub", "b.py"), []byte("print(2)\n"))
	mustWriteFile(t, filepath.Join(pyDir, "README.md"), []byte("# py\n"))
	mustWriteFile(t, filepath.Join(pyDir, "__pycache__", "cached.py"), []byte("# skip\n"))
	mustWriteFile(t, filepath.Join(pyDir, ".pytest_cache", "x.py"), []byte("# skip\n"))
	mustWriteFile(t, filepath.Join(pyDir, ".git", "hook.py"), []byte("# skip\n"))
	mustWriteFile(t, filepath.Join(pyDir, "audit-wt", "wt.py"), []byte("# skip\n"))

	mustWriteFile(t, filepath.Join(rsDir, "src", "main.rs"), []byte("fn main() {}\n"))
	mustWriteFile(t, filepath.Join(rsDir, "src", "lib.rs"), []byte("pub fn ok() {}\n"))
	mustWriteFile(t, filepath.Join(rsDir, "target", "debug", "gen.rs"), []byte("// skip\n"))

	mustWriteFile(t, filepath.Join(goDir, "main.go"), []byte("package main\n"))
	mustWriteFile(t, filepath.Join(goDir, "handlers.go"), []byte("package main\n"))
	mustWriteFile(t, filepath.Join(goDir, "main_test.go"), []byte("package main\n"))

	mustWriteFile(t, filepath.Join(mjsDir, "a.mjs"), []byte("export const a = 1;\n"))
	mustWriteFile(t, filepath.Join(mjsDir, "b.js"), []byte("module.exports = 2;\n"))
	mustWriteFile(t, filepath.Join(mjsDir, "node_modules", "dep", "index.js"), []byte("// skip\n"))

	mustWriteFile(t, filepath.Join(harnessDir, "sentinel.py"), []byte("ok = True\n"))
	mustWriteFile(t, filepath.Join(harnessDir, "__pycache__", "s.py"), []byte("# skip\n"))

	// 2. Seed all 3 polyglot runtime binaries with known payloads.
	rsBytes := []byte("stub-vault-rs-exe-payload-v1")
	accelBytes := []byte("stub-vault-accel-pyd-runtime-v1")
	hubBytes := []byte("stub-vault-hub-exe-runtime-v1")

	rsRuntimePath := filepath.Join(dataDir, "_runtime", "vault-rs", "vault-rs.exe")
	accelRuntimePath := filepath.Join(dataDir, "_runtime", "vault-rs", "vault_accel.pyd")
	hubRuntimePath := filepath.Join(dataDir, "_runtime", "vault-go", "vault-hub.exe")
	mustWriteFile(t, rsRuntimePath, rsBytes)
	mustWriteFile(t, accelRuntimePath, accelBytes)
	mustWriteFile(t, hubRuntimePath, hubBytes)

	hub := &Hub{
		VaultRoot:  tmpVault,
		Version:    appVersion,
		StartedAt:  time.Now().Add(-5 * time.Second),
		Cache:      NewHubCache(nil),
		grepSem:    make(chan struct{}, grepMaxConcurrency),
		ruskillSem: make(chan struct{}, ruskillMaxConcurrency),
	}

	srv := httptest.NewServer(NewMux(hub))
	defer srv.Close()

	// Case A: Missing blunder-guard JSONL + live runtime binaries.
	resp, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower: %v", err)
	}
	rawBody, err := io.ReadAll(resp.Body)
	resp.Body.Close()
	if err != nil {
		t.Fatalf("read /control-tower body: %v", err)
	}
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("/control-tower status = %d, want 200 (body=%s)", resp.StatusCode, string(rawBody))
	}
	if !strings.Contains(string(rawBody), `"by_rail":{}`) || !strings.Contains(string(rawBody), `"recent":[]`) {
		t.Fatalf("expected non-null empty by_rail and recent in JSON: %s", string(rawBody))
	}

	var ct controlTowerResponse
	if err := json.Unmarshal(rawBody, &ct); err != nil {
		t.Fatalf("decode /control-tower: %v", err)
	}
	if !ct.OK || ct.Version != appVersion {
		t.Fatalf("unexpected header: ok=%v version=%q", ct.OK, ct.Version)
	}
	if ct.UptimeSec < 4.0 || ct.GoMemMB < 0 || ct.Goroutines < 1 {
		t.Fatalf("unexpected runtime stats: uptime=%.1f mem=%.1f goroutines=%d", ct.UptimeSec, ct.GoMemMB, ct.Goroutines)
	}
	if ct.Counts.Py != 2 || ct.Counts.Rs != 2 || ct.Counts.Go != 3 || ct.Counts.Mjs != 2 || ct.Counts.Harness != 1 || ct.Counts.Total != 10 {
		t.Fatalf("unexpected counts: %+v", ct.Counts)
	}
	if pyDetail := ct.CountsBreakdown["py"]; pyDetail.CodeFiles != 2 || pyDetail.TotalFiles != 3 || !pyDetail.Exists {
		t.Fatalf("unexpected py breakdown: %+v", pyDetail)
	}

	wantRsSHA := testSHA12Bytes(rsBytes)
	wantAccelSHA := testSHA12Bytes(accelBytes)
	wantHubSHA := testSHA12Bytes(hubBytes)

	if !ct.Binaries.VaultRsExe.Exists || ct.Binaries.VaultRsExe.SHA12 != wantRsSHA {
		t.Fatalf("vault_rs_exe mismatch: got %+v, want sha12=%s", ct.Binaries.VaultRsExe, wantRsSHA)
	}
	if !ct.Binaries.VaultAccelPyd.Exists || ct.Binaries.VaultAccelPyd.SHA12 != wantAccelSHA {
		t.Fatalf("vault_accel_pyd mismatch: got %+v, want sha12=%s", ct.Binaries.VaultAccelPyd, wantAccelSHA)
	}
	if !ct.Binaries.VaultHubExe.Exists || ct.Binaries.VaultHubExe.SHA12 != wantHubSHA {
		t.Fatalf("vault_hub_exe mismatch: got %+v, want sha12=%s", ct.Binaries.VaultHubExe, wantHubSHA)
	}
	if ct.BlunderGuard.Exists || ct.BlunderGuard.TotalEvents != 0 || ct.BlunderGuard.BlockedCount != 0 || ct.BlunderGuard.WarnCount != 0 || len(ct.BlunderGuard.ByRail) != 0 || len(ct.BlunderGuard.Recent) != 0 {
		t.Fatalf("expected empty blunder_guard stats when JSONL missing, got %+v", ct.BlunderGuard)
	}

	// Case B: Verify vault_accel.pyd fallback to 912-001.py/vault_accel.pyd and absent state.
	if err := os.Remove(accelRuntimePath); err != nil {
		t.Fatalf("remove runtime accel: %v", err)
	}
	fallbackAccelBytes := []byte("stub-fallback-912-001-py-vault-accel")
	fallbackAccelPath := filepath.Join(pyDir, "vault_accel.pyd")
	mustWriteFile(t, fallbackAccelPath, fallbackAccelBytes)

	respFB, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower fallback: %v", err)
	}
	var ctFB controlTowerResponse
	if err := json.NewDecoder(respFB.Body).Decode(&ctFB); err != nil {
		respFB.Body.Close()
		t.Fatalf("decode fallback /control-tower: %v", err)
	}
	respFB.Body.Close()
	if !ctFB.Binaries.VaultAccelPyd.Exists || ctFB.Binaries.VaultAccelPyd.SHA12 != testSHA12Bytes(fallbackAccelBytes) {
		t.Fatalf("vault_accel_pyd fallback mismatch: %+v", ctFB.Binaries.VaultAccelPyd)
	}

	if err := os.Remove(fallbackAccelPath); err != nil {
		t.Fatalf("remove fallback accel: %v", err)
	}
	respAbs, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower absent accel: %v", err)
	}
	var ctAbs controlTowerResponse
	if err := json.NewDecoder(respAbs.Body).Decode(&ctAbs); err != nil {
		respAbs.Body.Close()
		t.Fatalf("decode absent /control-tower: %v", err)
	}
	respAbs.Body.Close()
	if ctAbs.Binaries.VaultAccelPyd.Exists || ctAbs.Binaries.VaultAccelPyd.SHA12 != "" {
		t.Fatalf("expected absent vault_accel_pyd, got %+v", ctAbs.Binaries.VaultAccelPyd)
	}

	// Case C: Populated blunder-guard JSONL (UTF-8 BOM + 12 valid events + 2 malformed lines + blank line).
	jsonlPath := filepath.Join(logsDir, ",.jsonl.blunder-guard-audit.jsonl")
	var buf bytes.Buffer
	buf.Write([]byte{0xEF, 0xBB, 0xBF})
	lines := []string{
		`{"ts":"2026-11-27T00:00:01Z","rail":"R-PY-01","decision":"deny","tool":"write_file","reason":"ev1"}`,
		`not valid json at all`,
		`{"ts":"2026-11-27T00:00:02Z","rule":"R-NO-FLASH","action":"block","tool":"invoke_subagent","reason":"ev2"}`,
		``,
		`{"ts":"2026-11-27T00:00:03Z","rail":"R-PY-01","decision":"warn","tool":"edit_file","reason":"ev3"}`,
		`{"ts":"2026-11-27T00:00:04Z","rail":"R-GIT-01","decision":"blocked","tool":"run_command","reason":"ev4"}`,
		`{"ts":"2026-11-27T00:00:05Z","rule":"R-GIT-01","action":"warning","tool":"run_command","reason":"ev5"}`,
		`{truncated-json`,
		`{"ts":"2026-11-27T00:00:06Z","rail":"R-PY-01","decision":"allow","tool":"read_file","reason":"ev6"}`,
		`{"ts":"2026-11-27T00:00:07Z","rail":"R-NO-FLASH","decision":"deny","tool":"invoke_subagent","reason":"ev7"}`,
		`{"ts":"2026-11-27T00:00:08Z","rail":"R-ENC-01","decision":"warn","tool":"write_file","reason":"ev8"}`,
		`{"ts":"2026-11-27T00:00:09Z","rail":"R-ENC-01","decision":"allow","tool":"write_file","reason":"ev9"}`,
		`{"ts":"2026-11-27T00:00:10Z","rail":"R-VEIN-01","decision":"block","tool":"write_file","reason":"ev10"}`,
		`{"ts":"2026-11-27T00:00:11Z","rail":"R-VEIN-01","decision":"allow","tool":"write_file","reason":"ev11"}`,
		`{"ts":"2026-11-27T00:00:12Z","rail":"R-VEIN-01","decision":"allow","tool":"write_file","reason":"ev12"}`,
	}
	for _, ln := range lines {
		buf.WriteString(ln)
		buf.WriteByte('\n')
	}
	mustWriteFile(t, jsonlPath, buf.Bytes())

	respPop, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower populated JSONL: %v", err)
	}
	var ctPop controlTowerResponse
	if err := json.NewDecoder(respPop.Body).Decode(&ctPop); err != nil {
		respPop.Body.Close()
		t.Fatalf("decode populated /control-tower: %v", err)
	}
	respPop.Body.Close()

	bg := ctPop.BlunderGuard
	if !bg.Exists {
		t.Fatalf("expected blunder_guard.exists=true")
	}
	if bg.TotalEvents != 12 {
		t.Fatalf("total_events = %d, want 12", bg.TotalEvents)
	}
	if bg.BlockedCount != 5 {
		t.Fatalf("blocked_count = %d, want 5", bg.BlockedCount)
	}
	if bg.WarnCount != 3 {
		t.Fatalf("warn_count = %d, want 3", bg.WarnCount)
	}
	wantByRail := map[string]int{
		"R-PY-01":    3,
		"R-NO-FLASH": 2,
		"R-GIT-01":   2,
		"R-ENC-01":   2,
		"R-VEIN-01":  3,
	}
	for rail, wantCnt := range wantByRail {
		if bg.ByRail[rail] != wantCnt {
			t.Fatalf("by_rail[%q] = %d, want %d (full=%v)", rail, bg.ByRail[rail], wantCnt, bg.ByRail)
		}
	}
	if len(bg.Recent) != 10 {
		t.Fatalf("len(recent) = %d, want 10", len(bg.Recent))
	}
	if bg.Recent[0].Reason != "ev3" || bg.Recent[9].Reason != "ev12" {
		t.Fatalf("recent window mismatch: first=%+v last=%+v", bg.Recent[0], bg.Recent[9])
	}

	// Case D: Empty 0-byte blunder-guard JSONL returns clean empty stats.
	mustWriteFile(t, jsonlPath, []byte{})
	respEmptyLog, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower empty JSONL: %v", err)
	}
	var ctEmptyLog controlTowerResponse
	if err := json.NewDecoder(respEmptyLog.Body).Decode(&ctEmptyLog); err != nil {
		respEmptyLog.Body.Close()
		t.Fatalf("decode empty JSONL /control-tower: %v", err)
	}
	respEmptyLog.Body.Close()
	if ctEmptyLog.BlunderGuard.Exists || ctEmptyLog.BlunderGuard.TotalEvents != 0 {
		t.Fatalf("expected exists=false on 0-byte JSONL, got %+v", ctEmptyLog.BlunderGuard)
	}

	// Case E: POST /control-tower -> 405 Method Not Allowed.
	respPost, err := http.Post(srv.URL+"/control-tower", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /control-tower: %v", err)
	}
	respPost.Body.Close()
	if respPost.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("POST /control-tower status = %d, want 405", respPost.StatusCode)
	}
}

func TestRouteEndpoint(t *testing.T) {
	hub := &Hub{
		VaultRoot:  t.TempDir(),
		Version:    appVersion,
		StartedAt:  time.Now(),
		Cache:      NewHubCache(nil),
		grepSem:    make(chan struct{}, grepMaxConcurrency),
		ruskillSem: make(chan struct{}, ruskillMaxConcurrency),
	}

	srv := httptest.NewServer(NewMux(hub))
	defer srv.Close()

	pyName := NameByID(hub.VaultRoot, "jykjezukut", "912-001.py")
	rsName := NameByID(hub.VaultRoot, "fld912002r", "912-002.rs")
	goName := NameByID(hub.VaultRoot, "fld912003g", "912-003.go")
	mjsName := NameByID(hub.VaultRoot, "nodeesm911", "912-004.mjs")

	cases := []struct {
		name       string
		params     url.Values
		wantLang   string
		wantReason string
		wantDir    string
		wantFiles  int
		wantDaemon bool
		wantAI     bool
	}{
		{
			name:       "axis1_ai_flag_overrides_bulk_files",
			params:     url.Values{"ai": {"1"}, "files": {"500"}, "q": {"embed vault notes"}},
			wantLang:   "python",
			wantReason: "ai_or_ecosystem_python",
			wantDir:    pyName,
			wantFiles:  500,
			wantAI:     true,
		},
		{
			name:       "axis1_ai_keywords_onnx_torch",
			params:     url.Values{"q": {"onnx embedding reranker with torch and pdf export"}},
			wantLang:   "python",
			wantReason: "ai_or_ecosystem_python",
			wantDir:    pyName,
		},
		{
			name:       "axis1_browseros_playwright_mcp",
			params:     url.Values{"q": {"browseros playwright mcp scraper"}},
			wantLang:   "python",
			wantReason: "ai_or_ecosystem_python",
			wantDir:    pyName,
		},
		{
			name:       "axis2_daemon_flag",
			params:     url.Values{"daemon": {"1"}, "files": {"500"}},
			wantLang:   "go",
			wantReason: "daemon_control_plane_go",
			wantDir:    goName,
			wantFiles:  500,
			wantDaemon: true,
		},
		{
			name:       "axis2_http_watcher_proxy_keywords",
			params:     url.Values{"q": {"http proxy watcher server with goroutine ipc"}},
			wantLang:   "go",
			wantReason: "daemon_control_plane_go",
			wantDir:    goName,
		},
		{
			name:       "axis3_obsidian_plugin_main_js",
			params:     url.Values{"q": {"obsidian plugin canvas ui css main.js"}},
			wantLang:   "mjs",
			wantReason: "obsidian_or_web_runtime_mjs",
			wantDir:    mjsName,
		},
		{
			name:       "axis3_browser_extension_popup_js",
			params:     url.Values{"q": {"chrome browser extension popup.js dom"}},
			wantLang:   "mjs",
			wantReason: "obsidian_or_web_runtime_mjs",
			wantDir:    mjsName,
		},
		{
			name:       "axis4_files_500_threshold",
			params:     url.Values{"files": {"500"}, "q": {"process notes"}},
			wantLang:   "rust",
			wantReason: "bulk_fs_or_hotpath_rust",
			wantDir:    rsName,
			wantFiles:  500,
		},
		{
			name:       "axis4_bulk_yaml_audit_grep_no_false_ml_or_ui",
			params:     url.Values{"q": {"bulk yaml frontmatter grep audit sha256 outlink"}},
			wantLang:   "rust",
			wantReason: "bulk_fs_or_hotpath_rust",
			wantDir:    rsName,
		},
		{
			name:       "axis5_default_small_glue_python",
			params:     url.Values{"q": {"small helper glue script"}, "files": {"12"}, "daemon": {"0"}, "ai": {"0"}},
			wantLang:   "python",
			wantReason: "default_glue_python",
			wantDir:    pyName,
			wantFiles:  12,
		},
		{
			name:       "axis5_empty_query_default_python",
			params:     url.Values{},
			wantLang:   "python",
			wantReason: "default_glue_python",
			wantDir:    pyName,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			u := srv.URL + "/route"
			if enc := tc.params.Encode(); enc != "" {
				u += "?" + enc
			}
			resp, err := http.Get(u)
			if err != nil {
				t.Fatalf("GET %s: %v", u, err)
			}
			defer resp.Body.Close()
			if resp.StatusCode != http.StatusOK {
				t.Fatalf("status = %d, want 200", resp.StatusCode)
			}
			var got routeResponse
			if err := json.NewDecoder(resp.Body).Decode(&got); err != nil {
				t.Fatalf("decode /route: %v", err)
			}
			if !got.OK {
				t.Fatalf("expected ok=true: %+v", got)
			}
			if got.Language != tc.wantLang || got.Reason != tc.wantReason || got.RecommendedDir != tc.wantDir {
				t.Fatalf("got (lang=%q reason=%q dir=%q), want (lang=%q reason=%q dir=%q) full=%+v",
					got.Language, got.Reason, got.RecommendedDir, tc.wantLang, tc.wantReason, tc.wantDir, got)
			}
			if got.Confidence <= 0 || got.Confidence > 1.0 {
				t.Fatalf("invalid confidence %.2f", got.Confidence)
			}
			if got.Axes.Files != tc.wantFiles || got.Axes.Daemon != tc.wantDaemon || got.Axes.AI != tc.wantAI {
				t.Fatalf("axes mismatch: got %+v", got.Axes)
			}
		})
	}

	// Invalid files parameters -> 400 Bad Request.
	for _, bad := range []string{"-1", "abc", "1.5"} {
		resp, err := http.Get(fmt.Sprintf("%s/route?files=%s", srv.URL, url.QueryEscape(bad)))
		if err != nil {
			t.Fatalf("GET /route?files=%s: %v", bad, err)
		}
		resp.Body.Close()
		if resp.StatusCode != http.StatusBadRequest {
			t.Fatalf("GET /route?files=%s status = %d, want 400", bad, resp.StatusCode)
		}
	}

	// POST /route -> 405 Method Not Allowed.
	respPost, err := http.Post(srv.URL+"/route?q=audit", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /route: %v", err)
	}
	respPost.Body.Close()
	if respPost.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("POST /route status = %d, want 405", respPost.StatusCode)
	}
}

func TestRawGuardFingerprintInt64Precision(t *testing.T) {
	vaultDir := NameByID("", "dttqnjmvhe", "100.Atlas")
	rawA := []byte(fmt.Sprintf(`{"folder_fp":{%q:[10,1795709675903264400]},"stray_dirs":[]}`, vaultDir))
	rawB := []byte(fmt.Sprintf(`{"folder_fp":{%q:[10,1795709675903264401]},"stray_dirs":[]}`, vaultDir))

	fpA, err := ParseRawGuardFingerprint(rawA)
	if err != nil {
		t.Fatalf("ParseRawGuardFingerprint A: %v", err)
	}
	fpB, err := ParseRawGuardFingerprint(rawB)
	if err != nil {
		t.Fatalf("ParseRawGuardFingerprint B: %v", err)
	}

	_, _, hashA := canonicalizeRawGuardFP(fpA)
	_, _, hashB := canonicalizeRawGuardFP(fpB)
	if hashA == hashB {
		t.Fatalf("expected distinct hashes for 1ns int64 mtime difference, both got %s", hashA)
	}
}

func TestRawGuardWatcherLifecycleAndActivityRing(t *testing.T) {
	cfg := DefaultWatcherConfig()
	cfg.EnableSyncthing = false

	wm := NewWatcherManager(t.TempDir(), nil, cfg)
	vaultDir := NameByID("", "dttqnjmvhe", "100.Atlas")
	planDir := NameByID("", "mtaxz5crmo", "200.Docket")
	areasDir := NameByID("", "sybellfmak", "300.Field")

	var (
		mu        sync.Mutex
		fpQueue   []*RawGuardFingerprint
		fpCalls   int
		syncCalls int
	)
	enqueueFP := func(fps ...*RawGuardFingerprint) {
		mu.Lock()
		defer mu.Unlock()
		fpQueue = append(fpQueue, fps...)
	}

	wm.runRawGuardFP = func(ctx context.Context) (*RawGuardFingerprint, error) {
		mu.Lock()
		defer mu.Unlock()
		fpCalls++
		if len(fpQueue) == 0 {
			return nil, errors.New("unexpected empty fpQueue")
		}
		next := fpQueue[0]
		fpQueue = fpQueue[1:]
		return next, nil
	}
	wm.runRawGuardSync = func(ctx context.Context) (int, error) {
		mu.Lock()
		defer mu.Unlock()
		syncCalls++
		return 0, nil
	}

	// 1. Baseline quiet poll -> records baseline, 0 sync spawns, 0 activity events.
	enqueueFP(&RawGuardFingerprint{
		FolderFP: map[string][2]any{
			vaultDir: {json.Number("10"), json.Number("1795709675903264400")},
			areasDir: {json.Number("4"), json.Number("1795709675903264500")},
		},
		StrayDirs: []string{},
	})
	wm.PollRawGuardOnce(context.Background(), false)

	snap := wm.Snapshot()
	if !snap.RawGuard.HasBaseline || snap.RawGuard.PollCount != 1 || snap.RawGuard.FolderCount != 2 {
		t.Fatalf("baseline state mismatch: %+v", snap.RawGuard)
	}
	if snap.RawGuard.FingerprintHash == "" || snap.RawGuard.LastPollAt == "" {
		t.Fatalf("expected hash and last_poll_at populated: %+v", snap.RawGuard)
	}
	if syncCalls != 0 || snap.RawGuard.SyncTriggeredCount != 0 {
		t.Fatalf("expected 0 sync spawns on baseline poll, got calls=%d count=%d", syncCalls, snap.RawGuard.SyncTriggeredCount)
	}
	if len(snap.FolderActivityRecent) != 0 {
		t.Fatalf("expected 0 activity events on baseline poll, got %+v", snap.FolderActivityRecent)
	}

	// 2. Stray detected -> triggers 1 sync spawn, then re-reads clean post-sync fingerprint.
	enqueueFP(
		&RawGuardFingerprint{
			FolderFP: map[string][2]any{
				vaultDir: {json.Number("10"), json.Number("1795709675903264400")},
				areasDir: {json.Number("4"), json.Number("1795709675903264500")},
			},
			StrayDirs: []string{vaultDir},
		},
		// Post-sync re-read: stray moved & cleaned.
		&RawGuardFingerprint{
			FolderFP: map[string][2]any{
				vaultDir: {json.Number("10"), json.Number("1795709675903264400")},
				areasDir: {json.Number("4"), json.Number("1795709675903264500")},
			},
			StrayDirs: []string{},
		},
	)
	wm.PollRawGuardOnce(context.Background(), false)

	snap = wm.Snapshot()
	if syncCalls != 1 || snap.RawGuard.SyncTriggeredCount != 1 {
		t.Fatalf("expected 1 sync spawn on stray detection, got calls=%d count=%d", syncCalls, snap.RawGuard.SyncTriggeredCount)
	}
	if snap.RawGuard.LastSyncRC != 0 || snap.RawGuard.LastSyncAt == "" || snap.RawGuard.LastError != "" {
		t.Fatalf("unexpected sync metadata: %+v", snap.RawGuard)
	}
	if len(snap.RawGuard.StrayDirs) != 0 {
		t.Fatalf("expected post-sync stray_dirs cleared, got %v", snap.RawGuard.StrayDirs)
	}
	if fpCalls != 3 {
		t.Fatalf("expected 3 fp calls (1 baseline + 1 stray + 1 post-sync), got %d", fpCalls)
	}

	// 3. Fingerprint change (changed + added + removed) -> triggers 1 sync spawn + logs 3 folder-activity events.
	changedFP := &RawGuardFingerprint{
		FolderFP: map[string][2]any{
			vaultDir: {json.Number("12"), json.Number("1795709675999999999")},
			planDir:  {json.Number("3"), json.Number("1795709675999999998")},
		},
		StrayDirs: []string{},
	}
	enqueueFP(changedFP, changedFP)
	wm.PollRawGuardOnce(context.Background(), false)

	snap = wm.Snapshot()
	if syncCalls != 2 || snap.RawGuard.SyncTriggeredCount != 2 {
		t.Fatalf("expected 2 total sync spawns after fp change, got calls=%d count=%d", syncCalls, snap.RawGuard.SyncTriggeredCount)
	}
	if len(snap.FolderActivityRecent) != 3 {
		t.Fatalf("expected 3 folder activity events (changed/added/removed), got %+v", snap.FolderActivityRecent)
	}
	if snap.FolderActivityRecent[0].Folder != vaultDir || snap.FolderActivityRecent[0].Kind != "changed" ||
		snap.FolderActivityRecent[0].PrevCount != 10 || snap.FolderActivityRecent[0].CurrCount != 12 {
		t.Fatalf("event[0] mismatch: %+v", snap.FolderActivityRecent[0])
	}
	if snap.FolderActivityRecent[1].Folder != planDir || snap.FolderActivityRecent[1].Kind != "added" ||
		snap.FolderActivityRecent[1].PrevCount != 0 || snap.FolderActivityRecent[1].CurrCount != 3 {
		t.Fatalf("event[1] mismatch: %+v", snap.FolderActivityRecent[1])
	}
	if snap.FolderActivityRecent[2].Folder != areasDir || snap.FolderActivityRecent[2].Kind != "removed" ||
		snap.FolderActivityRecent[2].PrevCount != 4 || snap.FolderActivityRecent[2].CurrCount != 0 {
		t.Fatalf("event[2] mismatch: %+v", snap.FolderActivityRecent[2])
	}

	// 4. Identical next poll -> 0 additional sync spawns, 0 new activity events.
	enqueueFP(changedFP)
	wm.PollRawGuardOnce(context.Background(), false)

	snap = wm.Snapshot()
	if syncCalls != 2 || snap.RawGuard.SyncTriggeredCount != 2 {
		t.Fatalf("identical poll should NOT spawn sync, got calls=%d count=%d", syncCalls, snap.RawGuard.SyncTriggeredCount)
	}
	if len(snap.FolderActivityRecent) != 3 {
		t.Fatalf("identical poll should NOT emit activity events, got %d", len(snap.FolderActivityRecent))
	}

	// 5. Ring buffer overflow -> stays bounded at 50 entries in chronological order.
	for i := 1; i <= 55; i++ {
		fpStep := &RawGuardFingerprint{
			FolderFP: map[string][2]any{
				vaultDir: {json.Number(fmt.Sprintf("%d", 12+i)), json.Number(fmt.Sprintf("%d", 1795709676000000000+int64(i)))},
				planDir:  {json.Number("3"), json.Number("1795709675999999998")},
			},
			StrayDirs: []string{},
		}
		enqueueFP(fpStep, fpStep)
		wm.PollRawGuardOnce(context.Background(), false)
	}

	snap = wm.Snapshot()
	if len(snap.FolderActivityRecent) != folderActivityRingSize {
		t.Fatalf("ring buffer len = %d, want %d", len(snap.FolderActivityRecent), folderActivityRingSize)
	}
	if snap.FolderActivityTotal != 58 {
		t.Fatalf("activity total = %d, want 58", snap.FolderActivityTotal)
	}
	// Last event should correspond to i=55 (PrevCount=66, CurrCount=67), first of 50 to i=6 (PrevCount=17, CurrCount=18).
	lastEv := snap.FolderActivityRecent[folderActivityRingSize-1]
	firstEv := snap.FolderActivityRecent[0]
	if lastEv.PrevCount != 66 || lastEv.CurrCount != 67 || firstEv.PrevCount != 17 || firstEv.CurrCount != 18 {
		t.Fatalf("ring window mismatch: first=%+v last=%+v", firstEv, lastEv)
	}
}

func TestSyncthingHealthWatcher(t *testing.T) {
	tmpVault := t.TempDir()
	stignoreContent := []byte("(?d).git\n900.maintenance/910.codey/914.data/\n")
	stignorePath := filepath.Join(tmpVault, ".stignore")
	mustWriteFile(t, stignorePath, stignoreContent)

	var statusCode atomic.Int32
	statusCode.Store(http.StatusOK)

	stSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/rest/noauth/health" {
			http.NotFound(w, r)
			return
		}
		code := int(statusCode.Load())
		w.WriteHeader(code)
		if code == http.StatusOK {
			_, _ = w.Write([]byte(`{"status":"OK"}`))
		} else {
			_, _ = w.Write([]byte(`{"status":"DOWN"}`))
		}
	}))
	defer stSrv.Close()

	cfg := DefaultWatcherConfig()
	cfg.EnableRawGuard = false
	cfg.SyncthingHealthURL = stSrv.URL + "/rest/noauth/health"

	wm := NewWatcherManager(tmpVault, nil, cfg)

	// 1. Online (HTTP 200) + .stignore exists.
	wm.PollSyncthingOnce(context.Background())
	snap := wm.Snapshot()
	st := snap.Syncthing
	if !st.Online || st.StatusCode != http.StatusOK || st.LastError != "" {
		t.Fatalf("expected syncthing online: %+v", st)
	}
	if !st.StignoreExists || st.StignoreBytes != int64(len(stignoreContent)) || st.StignoreMtime == "" {
		t.Fatalf("expected .stignore metadata populated: %+v", st)
	}
	if st.LastPollAt == "" || st.PollCount != 1 {
		t.Fatalf("expected poll timestamp/count populated: %+v", st)
	}

	// 2. Non-200 status (HTTP 503) -> online=false, status_code=503, .stignore still intact.
	statusCode.Store(http.StatusServiceUnavailable)
	wm.PollSyncthingOnce(context.Background())
	st = wm.Snapshot().Syncthing
	if st.Online || st.StatusCode != http.StatusServiceUnavailable || st.LastError == "" {
		t.Fatalf("expected syncthing unhealthy on 503: %+v", st)
	}
	if !st.StignoreExists || st.StignoreBytes != int64(len(stignoreContent)) {
		t.Fatalf("expected .stignore still detected on 503: %+v", st)
	}

	// 3. Offline server + missing .stignore.
	stSrv.Close()
	if err := os.Remove(stignorePath); err != nil {
		t.Fatalf("remove .stignore: %v", err)
	}
	wm.PollSyncthingOnce(context.Background())
	st = wm.Snapshot().Syncthing
	if st.Online || st.StatusCode != 0 || st.LastError == "" {
		t.Fatalf("expected syncthing offline after server close: %+v", st)
	}
	if st.StignoreExists || st.StignoreBytes != 0 || st.StignoreMtime != "" {
		t.Fatalf("expected .stignore cleared after removal: %+v", st)
	}
}

func TestWatchersHTTPEndpointsAndHealthBackwardsCompat(t *testing.T) {
	tmpVault := t.TempDir()
	mustWriteFile(t, filepath.Join(tmpVault, ".stignore"), []byte(".git\n"))

	stSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"OK"}`))
	}))
	defer stSrv.Close()

	cfg := WatcherConfig{
		EnableRawGuard:     true,
		RawGuardInterval:   15 * time.Second,
		EnableSyncthing:    true,
		SyncthingInterval:  60 * time.Second,
		SyncthingHealthURL: stSrv.URL + "/rest/noauth/health",
	}

	runner := func(ctx context.Context, args ...string) ([]byte, error) {
		switch args[0] {
		case "scan-ids":
			return []byte(`{"id001":"VAULT.md"}`), nil
		case "agents-map":
			return []byte(`{"ok":true}`), nil
		case "home-stats":
			return []byte(`{"total_raw":1}`), nil
		default:
			return nil, errors.New("unexpected command: " + args[0])
		}
	}

	wm := NewWatcherManager(tmpVault, runner, cfg)
	var (
		syncBlockCh   = make(chan struct{})
		syncStartedCh = make(chan struct{}, 4)
		syncCount     atomic.Int32
	)
	vaultDir := NameByID(tmpVault, "dttqnjmvhe", "100.Atlas")
	wm.runRawGuardFP = func(ctx context.Context) (*RawGuardFingerprint, error) {
		return &RawGuardFingerprint{
			FolderFP: map[string][2]any{
				vaultDir: {json.Number("5"), json.Number("1795709675903264400")},
			},
			StrayDirs: []string{},
		}, nil
	}
	wm.runRawGuardSync = func(ctx context.Context) (int, error) {
		syncCount.Add(1)
		select {
		case syncStartedCh <- struct{}{}:
		default:
		}
		<-syncBlockCh
		return 0, nil
	}

	// Seed one quiet poll on both watchers.
	wm.PollRawGuardOnce(context.Background(), false)
	wm.PollSyncthingOnce(context.Background())

	hub := &Hub{
		VaultRoot:   tmpVault,
		VaultRsPath: filepath.Join(tmpVault, "vault-rs.exe"),
		Version:     appVersion,
		StartedAt:   time.Now().Add(-3 * time.Second),
		Cache:       NewHubCache(runner),
		Watchers:    wm,
		Runner:      runner,
		grepSem:     make(chan struct{}, grepMaxConcurrency),
		ruskillSem:  make(chan struct{}, ruskillMaxConcurrency),
	}
	if errs := hub.Cache.RefreshAll(context.Background()); len(errs) != 0 {
		t.Fatalf("seed cache failed: %v", errs)
	}

	srv := httptest.NewServer(NewMux(hub))
	defer srv.Close()

	// 1. GET /watchers -> 200 OK with expected structure and non-null slices.
	respW, err := http.Get(srv.URL + "/watchers")
	if err != nil {
		t.Fatalf("GET /watchers: %v", err)
	}
	rawW, err := io.ReadAll(respW.Body)
	respW.Body.Close()
	if err != nil {
		t.Fatalf("read /watchers: %v", err)
	}
	if respW.StatusCode != http.StatusOK {
		t.Fatalf("GET /watchers status = %d, want 200 (body=%s)", respW.StatusCode, string(rawW))
	}
	if !strings.Contains(string(rawW), `"folder_activity_recent":[]`) || !strings.Contains(string(rawW), `"stray_dirs":[]`) {
		t.Fatalf("expected non-null empty arrays in /watchers JSON: %s", string(rawW))
	}
	var snap WatchersSnapshot
	if err := json.Unmarshal(rawW, &snap); err != nil {
		t.Fatalf("decode /watchers: %v", err)
	}
	if !snap.OK || !snap.Enabled.RawGuard || !snap.Enabled.Syncthing || !snap.Enabled.FolderActivity {
		t.Fatalf("unexpected enabled flags: %+v", snap)
	}
	if !snap.Syncthing.Online || !snap.Syncthing.StignoreExists || snap.RawGuard.PollCount != 1 {
		t.Fatalf("unexpected watcher snapshot: %+v", snap)
	}

	// 2. Method enforcement (405 on wrong methods).
	respWPost, err := http.Post(srv.URL+"/watchers", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /watchers: %v", err)
	}
	respWPost.Body.Close()
	if respWPost.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("POST /watchers status = %d, want 405", respWPost.StatusCode)
	}

	respSyncGet, err := http.Get(srv.URL + "/watchers/raw-guard-sync")
	if err != nil {
		t.Fatalf("GET /watchers/raw-guard-sync: %v", err)
	}
	respSyncGet.Body.Close()
	if respSyncGet.StatusCode != http.StatusMethodNotAllowed {
		t.Fatalf("GET /watchers/raw-guard-sync status = %d, want 405", respSyncGet.StatusCode)
	}

	// 3. POST /watchers/raw-guard-sync?force=1 -> 202 Accepted + coalescing while in flight.
	respSync1, err := http.Post(srv.URL+"/watchers/raw-guard-sync?force=1", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /watchers/raw-guard-sync #1: %v", err)
	}
	var syncPayload1 map[string]any
	if err := json.NewDecoder(respSync1.Body).Decode(&syncPayload1); err != nil {
		respSync1.Body.Close()
		t.Fatalf("decode sync #1: %v", err)
	}
	respSync1.Body.Close()
	if respSync1.StatusCode != http.StatusAccepted {
		t.Fatalf("POST /watchers/raw-guard-sync #1 status = %d, want 202", respSync1.StatusCode)
	}
	if syncPayload1["ok"] != true || syncPayload1["accepted"] != true || syncPayload1["already_running"] != false {
		t.Fatalf("unexpected sync #1 payload: %v", syncPayload1)
	}

	select {
	case <-syncStartedCh:
	case <-time.After(2 * time.Second):
		t.Fatalf("timed out waiting for async raw-guard sync to start")
	}

	// Second concurrent POST must coalesce (already_running=true, no duplicate sync spawn).
	respSync2, err := http.Post(srv.URL+"/watchers/raw-guard-sync?force=1", "application/json", nil)
	if err != nil {
		t.Fatalf("POST /watchers/raw-guard-sync #2: %v", err)
	}
	var syncPayload2 map[string]any
	if err := json.NewDecoder(respSync2.Body).Decode(&syncPayload2); err != nil {
		respSync2.Body.Close()
		t.Fatalf("decode sync #2: %v", err)
	}
	respSync2.Body.Close()
	if respSync2.StatusCode != http.StatusAccepted || syncPayload2["already_running"] != true {
		t.Fatalf("expected coalesced 202 with already_running=true, got status=%d payload=%v", respSync2.StatusCode, syncPayload2)
	}

	close(syncBlockCh)
	wm.Wait()

	if syncCount.Load() != 1 {
		t.Fatalf("expected exactly 1 coalesced sync execution, got %d", syncCount.Load())
	}

	// 4. GET /health backwards compatibility + new watchers summary.
	respH, err := http.Get(srv.URL + "/health")
	if err != nil {
		t.Fatalf("GET /health: %v", err)
	}
	rawH, err := io.ReadAll(respH.Body)
	respH.Body.Close()
	if err != nil {
		t.Fatalf("read /health: %v", err)
	}
	if respH.StatusCode != http.StatusOK {
		t.Fatalf("GET /health status = %d, want 200", respH.StatusCode)
	}

	var rawMap map[string]any
	if err := json.Unmarshal(rawH, &rawMap); err != nil {
		t.Fatalf("decode raw /health map: %v", err)
	}
	for _, key := range []string{
		"ok", "version", "uptime_sec", "go_mem_mb", "goroutines",
		"vault_root", "vault_rs_path", "cache_ages_sec", "cached_counts", "watchers",
	} {
		if _, exists := rawMap[key]; !exists {
			t.Fatalf("/health missing required key %q in payload: %s", key, string(rawH))
		}
	}

	var health healthResponse
	if err := json.Unmarshal(rawH, &health); err != nil {
		t.Fatalf("decode /health struct: %v", err)
	}
	if !health.OK || health.CachedCounts.IDs != 1 || health.VaultRoot != tmpVault {
		t.Fatalf("existing /health fields regressed: %+v", health)
	}
	if health.Watchers.EnabledCount != 2 || !health.Watchers.RawGuardEnabled || !health.Watchers.SyncthingEnabled ||
		!health.Watchers.SyncthingOnline || !health.Watchers.StignoreExists || health.Watchers.RawGuardSyncs != 1 {
		t.Fatalf("unexpected /health watchers summary: %+v", health.Watchers)
	}
}

func TestWatcherManagerStartAndGracefulStop(t *testing.T) {
	stSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer stSrv.Close()

	cfg := WatcherConfig{
		EnableRawGuard:     true,
		RawGuardInterval:   25 * time.Millisecond,
		EnableSyncthing:    true,
		SyncthingInterval:  25 * time.Millisecond,
		SyncthingHealthURL: stSrv.URL + "/rest/noauth/health",
	}
	vaultDir := NameByID("", "dttqnjmvhe", "100.Atlas")
	wm := NewWatcherManager(t.TempDir(), nil, cfg)
	wm.runRawGuardFP = func(ctx context.Context) (*RawGuardFingerprint, error) {
		return &RawGuardFingerprint{
			FolderFP:  map[string][2]any{vaultDir: {json.Number("1"), json.Number("100")}},
			StrayDirs: []string{},
		}, nil
	}
	wm.runRawGuardSync = func(ctx context.Context) (int, error) {
		return 0, nil
	}

	ctx, cancel := context.WithCancel(context.Background())
	wm.Start(ctx)
	wm.Start(ctx) // idempotent second Start must be a safe no-op

	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		snap := wm.Snapshot()
		if snap.RawGuard.PollCount >= 2 && snap.Syncthing.PollCount >= 2 {
			break
		}
		time.Sleep(15 * time.Millisecond)
	}

	cancel()
	waitCtx, waitCancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer waitCancel()
	wm.WaitWithContext(waitCtx)

	snap := wm.Snapshot()
	if snap.RawGuard.PollCount < 2 || snap.Syncthing.PollCount < 2 {
		t.Fatalf("expected periodic ticks before shutdown, got rg=%d st=%d", snap.RawGuard.PollCount, snap.Syncthing.PollCount)
	}
	if snap.RawGuard.SyncTriggeredCount != 0 {
		t.Fatalf("quiet periodic ticks should spawn 0 syncs, got %d", snap.RawGuard.SyncTriggeredCount)
	}
}

func TestSecondsFlagParsing(t *testing.T) {
	f := newSecondsFlag(15 * time.Second)
	if f.String() != "15" {
		t.Fatalf("default String() = %q, want 15", f.String())
	}
	if err := f.Set("30"); err != nil || f.d != 30*time.Second {
		t.Fatalf("Set(30) = (%v, %v)", f.d, err)
	}
	if err := f.Set("45s"); err != nil || f.d != 45*time.Second {
		t.Fatalf("Set(45s) = (%v, %v)", f.d, err)
	}
	if err := f.Set("2m"); err != nil || f.d != 2*time.Minute {
		t.Fatalf("Set(2m) = (%v, %v)", f.d, err)
	}
	if err := f.Set("0"); err != nil || f.d != 0 {
		t.Fatalf("Set(0) = (%v, %v)", f.d, err)
	}
	for _, bad := range []string{"-1", "-5s", "", "abc"} {
		if err := f.Set(bad); err == nil {
			t.Fatalf("Set(%q) expected error, got nil", bad)
		}
	}
}

func TestFolderIDResolutionAndRenameSelfHeal(t *testing.T) {
	resetFolderIDCache()

	// 1. Live vault smoke check: every core folder ID resolves from ,.json.folder-file-id-map.json without fallback.
	if liveRoot, err := findVaultRoot(""); err == nil && isRegularFile(folderMapPath(liveRoot)) {
		liveFIDs := []string{
			"jykjezukut",
			"fld912002r",
			"fld912003g",
			"nodeesm911",
			"8rhnifpzxq",
			"febnhxds",
			"fncb0becba",
		}
		for _, fid := range liveFIDs {
			rel := RelByID(liveRoot, fid, "")
			if rel == "" {
				t.Fatalf("live RelByID(%s) returned empty", fid)
			}
			absDir := DirByID(liveRoot, fid, "")
			if !isExistingDir(absDir) {
				t.Fatalf("live DirByID(%s) = %q does not exist on disk", fid, absDir)
			}
			name := NameByID(liveRoot, fid, "")
			if name != filepath.Base(absDir) {
				t.Fatalf("live NameByID(%s) = %q, want %q", fid, name, filepath.Base(absDir))
			}
		}
	}

	// 2. Synthetic vault: map-driven resolution + rename via updated map + /control-tower & /route integration.
	tmpVault := t.TempDir()
	renamedPyRel := "custom-vein/py-zone-v2"
	renamedPyDir := filepath.Join(tmpVault, filepath.FromSlash(renamedPyRel))
	mustWriteFile(t, filepath.Join(renamedPyDir, "sample.py"), []byte("print('ok')\n"))
	mustWriteFile(t, filepath.Join(renamedPyDir, "py-zone-v2.md"), []byte("---\ntitle: \"py-zone-v2\"\nfile_id: \"jykjezukut\"\ntype:\n  - \"folder\"\n---\n"))

	mapJSON, err := json.Marshal(map[string]any{
		"schema_version": 1,
		"id_to_path": map[string]string{
			"jykjezukut": renamedPyRel,
		},
	})
	if err != nil {
		t.Fatalf("marshal map: %v", err)
	}
	mustWriteFile(t, folderMapPath(tmpVault), mapJSON)

	if got := RelByID(tmpVault, "jykjezukut", "900.maintenance/910.codey/912.vein/912-001.py"); got != renamedPyRel {
		t.Fatalf("RelByID(renamed map) = %q, want %q", got, renamedPyRel)
	}
	if got := NameByID(tmpVault, "jykjezukut", "912-001.py"); got != "py-zone-v2" {
		t.Fatalf("NameByID(renamed map) = %q, want py-zone-v2", got)
	}

	hub := &Hub{
		VaultRoot:  tmpVault,
		Version:    appVersion,
		StartedAt:  time.Now(),
		Cache:      NewHubCache(nil),
		grepSem:    make(chan struct{}, grepMaxConcurrency),
		ruskillSem: make(chan struct{}, ruskillMaxConcurrency),
	}
	srv := httptest.NewServer(NewMux(hub))
	defer srv.Close()

	respRoute, err := http.Get(srv.URL + "/route?ai=1")
	if err != nil {
		t.Fatalf("GET /route?ai=1: %v", err)
	}
	var routeRes routeResponse
	if err := json.NewDecoder(respRoute.Body).Decode(&routeRes); err != nil {
		respRoute.Body.Close()
		t.Fatalf("decode /route: %v", err)
	}
	respRoute.Body.Close()
	if routeRes.RecommendedDir != "py-zone-v2" {
		t.Fatalf("/route recommended_dir = %q, want py-zone-v2", routeRes.RecommendedDir)
	}

	respCT, err := http.Get(srv.URL + "/control-tower")
	if err != nil {
		t.Fatalf("GET /control-tower: %v", err)
	}
	var ctRes controlTowerResponse
	if err := json.NewDecoder(respCT.Body).Decode(&ctRes); err != nil {
		respCT.Body.Close()
		t.Fatalf("decode /control-tower: %v", err)
	}
	respCT.Body.Close()
	if ctRes.Counts.Py != 1 || ctRes.CountsBreakdown["py"].RelDir != renamedPyRel {
		t.Fatalf("/control-tower did not follow renamed folder: counts=%+v py=%+v", ctRes.Counts, ctRes.CountsBreakdown["py"])
	}

	// 3. Rename-immune live self-heal: rename directory on disk WITHOUT updating the JSON map.
	movedPyRel := "custom-vein/py-zone-v3-moved"
	movedPyDir := filepath.Join(tmpVault, filepath.FromSlash(movedPyRel))
	if err := os.Rename(renamedPyDir, movedPyDir); err != nil {
		t.Fatalf("os.Rename: %v", err)
	}

	if got := RelByID(tmpVault, "jykjezukut", "900.maintenance/910.codey/912.vein/912-001.py"); got != movedPyRel {
		t.Fatalf("RelByID(stale map self-heal) = %q, want %q", got, movedPyRel)
	}
	if got := NameByID(tmpVault, "jykjezukut", "912-001.py"); got != "py-zone-v3-moved" {
		t.Fatalf("NameByID(stale map self-heal) = %q, want py-zone-v3-moved", got)
	}

	// 4. Graceful fallback when neither map nor directory exists.
	emptyVault := t.TempDir()
	wantFallbackRel := "synthetic/fallback-logs"
	if got := RelByID(emptyVault, "nonexistent99", wantFallbackRel); got != wantFallbackRel {
		t.Fatalf("RelByID(fallback) = %q, want %q", got, wantFallbackRel)
	}
	if got := NameByID(emptyVault, "nonexistent99", "fallback-logs"); got != "fallback-logs" {
		t.Fatalf("NameByID(fallback) = %q, want fallback-logs", got)
	}
}
