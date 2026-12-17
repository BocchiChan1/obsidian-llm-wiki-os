# vault-rs — Obsidian LLM-Wiki OS Rust Native Acceleration Workspace

Multi-crate Rust workspace (`vault-core`, `vault-audit`, `vault-cli`, `vault-accel`) accelerating high-frequency Obsidian Vault CLI tools and multi-thousand-file Python maintenance hot loops with **100% Shadow-Diff parity** and **instant `VAULT_NO_RUST=1` Python rollback**.

## Crates
- `crates/vault-core`: Vault root discovery (`VAULT_ROOT` / `VAULT.md` / `space.md` / `.obsidian` anchor), `file_id` / stem maps, SHA-256/BOM/EOL inspector, parallel `file_id` index scanner, YAML frontmatter splitter.
- `crates/vault-audit`: Multi-core Rayon engines (`graph_scan`, `raw_guard_fp`, `yaml_check`, `ruskill_audit`, `agents_map`, `rename_vault`, `home_stats`, `registry_scan`, `fast_grep`, `outlink_scan`, `path_heal_scan`, `recovery_scan`, `spe_chan_scan`, `yaml_drift`).
- `crates/vault-cli`: Standalone native binary `vault-rs.exe` powering direct CLI shims (`tsha`, `tid`, `tlinks`, `tskeleton`, `tslice`, `tdiff`, `tagents`, `truskill`, `tfastgrep`, `trbench`).
- `crates/vault-accel`: PyO3 Python 3.12 native extension (`vault_accel.pyd`) releasing the GIL (`py.allow_threads`) across exported functions wired into core Python maintenance scripts.

## Build & Test (External Target Directory Recommended)
Keep build artifacts outside the Obsidian vault to avoid unnecessary file-watcher churn:

```powershell
# Run full workspace unit test suite (Windows PowerShell)
cargo test --manifest-path "900.maintenance/910.codey/912.vein/912-002.rs/Cargo.toml" --target-dir "$env:TEMP\pub-vault-rs-target"

# Build optimized release binary & PyO3 wheel
cargo build --release --manifest-path "900.maintenance/910.codey/912.vein/912-002.rs/Cargo.toml" --target-dir "$env:TEMP\pub-vault-rs-target"
```

## Runtime Rollback
Set `VAULT_NO_RUST=1` to bypass `vault-rs.exe` / `vault_accel.pyd` and fall back to pure Python immediately.
