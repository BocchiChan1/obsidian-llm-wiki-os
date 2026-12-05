package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"
)

const (
	highRAMThresholdMB = 250.0
	daemonQueryTimeout = 15 * time.Second
)

// DaemonProcess describes a single running vault-related daemon or runtime process.
type DaemonProcess struct {
	PID          int     `json:"pid"`
	Name         string  `json:"name"`
	RAMMB        float64 `json:"ram_mb"`
	Script       string  `json:"script"`
	HighRAMAlert bool    `json:"high_ram_alert"`
}

// DaemonReport is the structured JSON output of InspectDaemons and GET /daemons.
type DaemonReport struct {
	OK               bool            `json:"ok"`
	CheckedAt        string          `json:"checked_at"`
	ThresholdMB      float64         `json:"threshold_mb"`
	Count            int             `json:"count"`
	PythonCount      int             `json:"python_count"`
	TotalPythonRAMMB float64         `json:"total_python_ram_mb"`
	TotalRAMMB       float64         `json:"total_ram_mb"`
	HighRAMCount     int             `json:"high_ram_count"`
	Processes        []DaemonProcess `json:"processes"`
}

type win32ProcessRow struct {
	ProcessId      int    `json:"ProcessId"`
	Name           string `json:"Name"`
	WorkingSetSize uint64 `json:"WorkingSetSize"`
	CommandLine    string `json:"CommandLine"`
}

// InspectDaemons lists live vault python, vault-hub, and node processes.
// On Windows it runs a hidden-window PowerShell CIM query; on macOS/Linux it uses POSIX `ps`.
func InspectDaemons(ctx context.Context, vaultRoot string) (*DaemonReport, error) {
	queryCtx, cancel := context.WithTimeout(ctx, daemonQueryTimeout)
	defer cancel()

	if runtime.GOOS != "windows" {
		cmd := exec.CommandContext(queryCtx, "ps", "-eo", "pid=,rss=,args=")
		var stdout, stderr bytes.Buffer
		cmd.Stdout = &stdout
		cmd.Stderr = &stderr

		if err := cmd.Run(); err != nil {
			errMsg := strings.TrimSpace(stderr.String())
			if len(errMsg) > 400 {
				errMsg = errMsg[:400] + "..."
			}
			if errMsg != "" {
				return nil, fmt.Errorf("daemon inspection failed: %w (%s)", err, errMsg)
			}
			return nil, fmt.Errorf("daemon inspection failed: %w", err)
		}

		return ParseDaemonProcessesPS(stdout.Bytes(), vaultRoot)
	}

	psScript := strings.Join([]string{
		"[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)",
		"$procs = Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' OR Name='python.exe' OR Name='vault-hub.exe' OR Name='node.exe'\" | Select-Object ProcessId, Name, WorkingSetSize, CommandLine",
		"if ($null -eq $procs) { '[]' } else { $procs | ConvertTo-Json -Compress }",
	}, "; ")

	cmd := execCommandHidden(
		queryCtx,
		"powershell.exe",
		"-NoProfile",
		"-NonInteractive",
		"-ExecutionPolicy", "Bypass",
		"-Command", psScript,
	)

	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Run(); err != nil {
		errMsg := strings.TrimSpace(stderr.String())
		if len(errMsg) > 400 {
			errMsg = errMsg[:400] + "..."
		}
		if errMsg != "" {
			return nil, fmt.Errorf("daemon inspection failed: %w (%s)", err, errMsg)
		}
		return nil, fmt.Errorf("daemon inspection failed: %w", err)
	}

	return ParseDaemonProcessesJSON(stdout.Bytes(), vaultRoot)
}

// ParseDaemonProcessesPS parses POSIX `ps -eo pid=,rss=,args=` output into a filtered, sorted DaemonReport.
func ParseDaemonProcessesPS(raw []byte, vaultRoot string) (*DaemonReport, error) {
	lines := strings.Split(string(raw), "\n")
	rows := make([]win32ProcessRow, 0, len(lines))
	for _, rawLine := range lines {
		line := strings.TrimSpace(rawLine)
		if line == "" {
			continue
		}
		pidStr, rest, ok := cutWhitespaceToken(line)
		if !ok {
			continue
		}
		rssStr, cmdLine, ok := cutWhitespaceToken(rest)
		if !ok || cmdLine == "" {
			continue
		}
		pid, err := strconv.Atoi(pidStr)
		if err != nil {
			continue
		}
		rssKB, err := strconv.ParseUint(rssStr, 10, 64)
		if err != nil {
			continue
		}
		args := splitWinArgs(cmdLine)
		if len(args) == 0 {
			continue
		}
		name := baseNameAnySlash(args[0])
		if !isTrackedDaemonRuntime(name) {
			continue
		}
		rows = append(rows, win32ProcessRow{
			ProcessId:      pid,
			Name:           name,
			WorkingSetSize: rssKB * 1024,
			CommandLine:    cmdLine,
		})
	}
	return buildDaemonReport(rows, vaultRoot), nil
}

func cutWhitespaceToken(s string) (string, string, bool) {
	s = strings.TrimLeft(s, " \t")
	if s == "" {
		return "", "", false
	}
	idx := strings.IndexAny(s, " \t")
	if idx < 0 {
		return s, "", true
	}
	return s[:idx], strings.TrimLeft(s[idx:], " \t"), true
}

func baseNameAnySlash(p string) string {
	clean := strings.TrimRight(strings.ReplaceAll(p, "\\", "/"), "/")
	if idx := strings.LastIndexByte(clean, '/'); idx >= 0 {
		return clean[idx+1:]
	}
	return clean
}

func isTrackedDaemonRuntime(name string) bool {
	return isPythonProcessName(name) ||
		strings.EqualFold(name, "vault-hub.exe") ||
		strings.EqualFold(name, "vault-hub") ||
		strings.EqualFold(name, "node.exe") ||
		strings.EqualFold(name, "node")
}

// ParseDaemonProcessesJSON parses PowerShell ConvertTo-Json output (array, single object,
// or empty/null) into a filtered, sorted DaemonReport.
func ParseDaemonProcessesJSON(raw []byte, vaultRoot string) (*DaemonReport, error) {
	trimmed := bytes.TrimSpace(raw)
	// Strip UTF-8 BOM if present.
	trimmed = bytes.TrimPrefix(trimmed, []byte{0xEF, 0xBB, 0xBF})

	var rows []win32ProcessRow
	if len(trimmed) > 0 && !bytes.Equal(trimmed, []byte("null")) {
		switch trimmed[0] {
		case '[':
			if err := json.Unmarshal(trimmed, &rows); err != nil {
				return nil, fmt.Errorf("parse daemon array JSON: %w", err)
			}
		case '{':
			var single win32ProcessRow
			if err := json.Unmarshal(trimmed, &single); err != nil {
				return nil, fmt.Errorf("parse daemon object JSON: %w", err)
			}
			rows = []win32ProcessRow{single}
		default:
			return nil, fmt.Errorf("unexpected daemon JSON payload: %.80s", string(trimmed))
		}
	}

	return buildDaemonReport(rows, vaultRoot), nil
}

func buildDaemonReport(rows []win32ProcessRow, vaultRoot string) *DaemonReport {
	procs := make([]DaemonProcess, 0, len(rows))
	var (
		pythonCount    int
		totalPythonRAM float64
		totalRAM       float64
		highRAMCount   int
	)

	for _, row := range rows {
		name := strings.TrimSpace(row.Name)
		if !isVaultDaemonProcess(name, row.CommandLine, vaultRoot) {
			continue
		}
		ramMB := round1(float64(row.WorkingSetSize) / (1024.0 * 1024.0))
		alert := ramMB > highRAMThresholdMB
		script := extractScriptName(name, row.CommandLine)

		procs = append(procs, DaemonProcess{
			PID:          row.ProcessId,
			Name:         name,
			RAMMB:        ramMB,
			Script:       script,
			HighRAMAlert: alert,
		})

		totalRAM += ramMB
		if isPythonProcessName(name) {
			pythonCount++
			totalPythonRAM += ramMB
		}
		if alert {
			highRAMCount++
		}
	}

	sort.Slice(procs, func(i, j int) bool {
		if procs[i].RAMMB != procs[j].RAMMB {
			return procs[i].RAMMB > procs[j].RAMMB
		}
		return procs[i].PID < procs[j].PID
	})

	return &DaemonReport{
		OK:               true,
		CheckedAt:        time.Now().UTC().Format(time.RFC3339),
		ThresholdMB:      highRAMThresholdMB,
		Count:            len(procs),
		PythonCount:      pythonCount,
		TotalPythonRAMMB: round1(totalPythonRAM),
		TotalRAMMB:       round1(totalRAM),
		HighRAMCount:     highRAMCount,
		Processes:        procs,
	}
}

func isPythonProcessName(name string) bool {
	lower := strings.ToLower(strings.TrimSpace(name))
	if lower == "pythonw.exe" || lower == "python.exe" || lower == "python" || lower == "python3" {
		return true
	}
	return strings.HasPrefix(lower, "python3.")
}

func isVaultDaemonProcess(name, cmdLine, vaultRoot string) bool {
	if strings.EqualFold(name, "vault-hub.exe") || strings.EqualFold(name, "vault-hub") {
		return true
	}
	lowerCmd := strings.ToLower(strings.ReplaceAll(cmdLine, "/", "\\"))
	if lowerCmd == "" {
		return false
	}

	if vaultRoot != "" {
		normRoot := strings.ToLower(strings.ReplaceAll(filepath.Clean(vaultRoot), "/", "\\"))
		if normRoot != "" && strings.Contains(lowerCmd, normRoot) {
			return true
		}
	}

	markers := []string{
		`obsidian-llm-wiki`,
		`900.maintenance`,
		`vaultcli`,
		`opendecider`,
		`herdr`,
		`,.py.`,
		`,.code-harness.`,
		`,.mjs.`,
		`cursor-agent`,
	}
	for _, m := range markers {
		if strings.Contains(lowerCmd, m) {
			return true
		}
	}
	return false
}

// splitWinArgs splits a Windows CommandLine into tokens while respecting double quotes.
func splitWinArgs(cmdLine string) []string {
	var args []string
	var cur strings.Builder
	inQuote := false
	hasToken := false

	for i := 0; i < len(cmdLine); i++ {
		ch := cmdLine[i]
		switch ch {
		case '"':
			inQuote = !inQuote
			hasToken = true
		case ' ', '\t', '\r', '\n':
			if inQuote {
				cur.WriteByte(ch)
			} else if hasToken {
				args = append(args, cur.String())
				cur.Reset()
				hasToken = false
			}
		default:
			cur.WriteByte(ch)
			hasToken = true
		}
	}
	if hasToken {
		args = append(args, cur.String())
	}
	return args
}

// extractScriptName extracts a concise, human-readable script or module identifier
// from a Windows process CommandLine.
func extractScriptName(name, cmdLine string) string {
	args := splitWinArgs(cmdLine)
	if len(args) <= 1 {
		return name
	}

	if strings.EqualFold(name, "vault-hub.exe") || strings.EqualFold(name, "vault-hub") {
		return "vault-hub " + args[1]
	}

	if isPythonProcessName(name) {
		for i := 1; i < len(args); i++ {
			tok := args[i]
			switch tok {
			case "-m":
				if i+1 < len(args) {
					return "-m " + args[i+1]
				}
				return "-m"
			case "-c":
				return "-c"
			case "-X", "-W":
				i++ // skip option value (e.g., -X utf8)
				continue
			}
			if strings.HasPrefix(tok, "-") {
				continue
			}
			return filepath.Base(tok)
		}
		return name
	}

	if strings.EqualFold(name, "node.exe") || strings.EqualFold(name, "node") {
		script := ""
		promptTag := ""
		for i := 1; i < len(args); i++ {
			tok := args[i]
			if tok == "--system-prompt" && i+1 < len(args) {
				promptBase := filepath.Base(args[i+1])
				promptTag = strings.TrimSuffix(promptBase, ".prompt.md")
				i++
				continue
			}
			if script == "" && !strings.HasPrefix(tok, "-") {
				script = tok
			}
		}
		if script != "" {
			lowerScript := strings.ToLower(strings.ReplaceAll(script, "/", "\\"))
			if strings.Contains(lowerScript, "cursor-agent") && promptTag != "" {
				return "cursor-agent:" + promptTag
			}
			return filepath.Base(script)
		}
		return name
	}

	return filepath.Base(args[1])
}
