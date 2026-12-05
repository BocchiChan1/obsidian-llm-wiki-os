# `vault-go` (`vault-hub.exe`)

Zero-dependency Go unified local control plane & in-memory cache hub (`127.0.0.1:17940`) for the Obsidian vault, backed by `vault-rs.exe` (Rust) for fast disk/CPU scanning.

## Platform Support

- **Windows x64 Only (`GOOS=windows GOARCH=amd64`)**: `go.vault-hub.root.go` uses Windows-specific `syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}` (`CREATE_NO_WINDOW`) to guarantee zero console flashes, and `go.vault-hub.daemons.go` queries `Win32_Process` via Windows CIM. Building on Linux/macOS requires cross-compiling with `GOOS=windows GOARCH=amd64 CGO_ENABLED=0`.

## Architecture

| Layer | Runtime | Role |
|---|---|---|
| Control Plane & Cache Hub | **Go (`vault-hub.exe`)** | 100% Go stdlib, ~2s build, single binary, ~12 MB RAM, `< 2 ms` in-memory HTTP JSON queries, bounded concurrency, daemon RAM supervision |
| Parallel Disk/CPU Engine | **Rust (`vault-rs.exe`)** | Rayon parallel `scan-ids`, `agents-map`, `home-stats`, `search-text`, `audit-ruskill` |

All Windows subprocesses are spawned with `HideWindow: true` and `CREATE_NO_WINDOW (0x08000000)` so zero console flashes ever appear.

## Endpoints (`127.0.0.1:17940` loopback-only)

- `GET /health` — hub status, uptime, Go heap MB, goroutine count, vault paths, cache ages & item counts
- `GET /id?q=<query>` — sub-millisecond in-memory lookup by `file_id`, case-insensitive stem, `[[wikilink]]`, or substring
- `GET /agents-map` — cached `vault-rs agents-map --json` (`?fresh=1` for live refresh)
- `GET /home-stats` — cached `vault-rs home-stats --json` (`?fresh=1` for live refresh)
- `GET /grep?q=<query>&top=30&scope=...&ext=...&regex=0` — bounded concurrency (`cap=4`, `15s` timeout) `vault-rs search-text --json`
- `GET /ruskill?limit=50` — bounded concurrency (`cap=2`, `30s` timeout) `vault-rs audit-ruskill --json`
- `GET /daemons` — live hidden-window Windows CIM audit of vault `pythonw.exe`/`python.exe`/`vault-hub.exe`/`node.exe` processes (`high_ram_alert` when `> 250 MB`)
- `POST /refresh` — triggers coalesced async cache refresh (`202 Accepted`)

## CLI Usage

```powershell
# Run control plane daemon
vault-hub.exe serve --addr 127.0.0.1:17940 --refresh-sec 60

# Query local hub (returns clean JSON {ok:false, hub_running:false} + exit 1 if offline)
vault-hub.exe query /health
vault-hub.exe query "/id?q=gh2tj6tq7o"
vault-hub.exe query /refresh

# Standalone daemon RAM audit
vault-hub.exe daemons
vault-hub.exe daemons --json

# Version info
vault-hub.exe version
```

## Canonical Vault Filename Convention (2026-11-27)

- **All 6 Go source files** follow `go.vault-hub.<module>.go` (`go.vault-hub.main.go`, `go.vault-hub.handlers.go`, `go.vault-hub.cache.go`, `go.vault-hub.daemons.go`, `go.vault-hub.root.go`, `go.vault-hub.main_test.go`).
- **Why `go.vault-hub.*.go` instead of `,.go.*.go`?**: Empirically verified against Go 1.24 `cmd/go`: `cmd/go`'s `SafeName` filter strictly allows only `[A-Za-z0-9_.\-+/@:]` (hard-rejecting `,` with `invalid input file name`) and ignores files starting with `.` or `_`. Thus `go.vault-hub.<module>.go` (with `_test.go` suffix for tests) is the closest compiler-legal canonical vault convention (`go vet`, `go test`, `go build` all `EXIT=0`).

## Build & Verify

```powershell
cd %VAULT_ROOT%\900.maintenance\910.codey\912.vein\912-003.go
gofmt -w .
go vet ./...
go test -v ./...
go build -ldflags="-s -w" -o %TEMP%\vault-go-build\vault-hub.exe .
```
