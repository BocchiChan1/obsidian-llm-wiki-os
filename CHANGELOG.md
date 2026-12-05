# Changelog — Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`)

All notable structural, kernel, AI-stack, and packaging changes to this public repository (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning (`VERSION`).

---

## [2.0.2] - 2026-12-05

### Security & Release Hygiene
- **Mandatory Git Identity Privacy Gate (`L1C_GIT_IDENTITY_PRIVACY` in `scripts/audit_public_release.py`)**:
  - Automatically rejects any public release if local `git config user.email` or any commit across `git log --all` uses a personal email address instead of a GitHub `noreply` address (`*@users.noreply.github.com`).
- **Fresh Zero-Cache Clean Repository Republish (`v2.0.2`)**:
  - Republished from a brand-new single-commit git history authored exclusively with GitHub `noreply` identity (`BocchiChan1 <118061395+BocchiChan1@users.noreply.github.com>`) so zero prior commit objects or caches remain on GitHub.
  - Synchronized version metadata (`VERSION`, `ENGINE_VERSION`, `vault-profile.template.json`, `README.md`, `README.ko.md`) to `2.0.2`.

---

## [2.0.1] - 2026-12-04

### Added
- **Non-Destructive Existing-Vault Repatch, Upgrade & Atomic Rollback Engine (`scripts/repatch_existing_vault.py`)**:
  - Pure Python 3.10+ stdlib cross-platform engine (`Windows` / `macOS` / `Linux`) supporting `--mode fresh|repatch|upgrade`, `--raw-mode hybrid_inplace|strict_941_raw`, `--with-hub`, `--plugins all|minimal|none|<csv>`, `--with-hooks`, `--list-snapshots`, and 1-command `--rollback <snapshot_id>`.
  - Defaults to `--dry-run` (zero disk mutations); never deletes/moves existing user notes or overwrites `.obsidian/plugins/*/data.json`; non-destructively merges `.obsidian/community-plugins.json`, `.gitignore` managed block, and `.agents/hooks.json`; creates an atomic pre-operation snapshot under `919.logs/repatch-snapshots/<id>/`.
  - In `--mode upgrade` (`v2.0.0` → `v2.0.1+`), updates managed kernel/plugin code while preserving user `vault-profile.json`, `data.json`, `941.raw/`, `942.wiki/`, local models, and Personal RSI calibration.
- **Per-Vault Portability Profile & Unix Bootstrap (`912-008.json` & `913-005.sh`)**:
  - Added `900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json` so existing PARA / Zettelkasten / Johnny.Decimal / custom vaults map their own domains, `raw_mode`, and loopback ports without code edits.
  - Added `900.maintenance/910.codey/913.shell/913-005.sh/{bootstrap-unix.sh,vaultcli.sh}` providing native macOS/Linux environment probing, external-target Rust `vault-rs` builds, and `~/.local/bin` VaultCli shim installation.
- **Personal Spe-chan RSI (Recursive Self-Improvement) Engine (`912-001.py/,.py.spe-chan.personal-rsi.py` & `packages/ai-stack/spe_chan_rsi_profile.template.json`)**:
  - Universal, zero-hardcoding, PII-free closed-loop RSI engine (`init`, `observe`, `mine-gaps`, `propose`, `evaluate`, `promote`, `rollback`, `dashboard`, `cycle`) that grows organically from **each user's own vault notes, query telemetry, blunder logs, and script ASTs**.
  - Runs 100% deterministically offline (`--offline`) on Tier 1 CPU or with optional local Ollama (`Qwen3.8-4B` / `ImaJev-2B` / `Spark-X2.6-1.7B`) & OpenDecider critic; enforces Before/After dynamic goldset recall, 0-FP synthetic negative control, GUARDIAN lossless invariant, snapshot backup, SHA-256 audit ledger, and 1-command rollback.
- **Bilingual (EN + KO) Migration/Repatch & Personal Spe-chan RSI Guides**:
  - Added [`docs/06-existing-vault-migration-and-repatch-guide.md`](docs/06-existing-vault-migration-and-repatch-guide.md) & [`.ko.md`](docs/06-existing-vault-migration-and-repatch-guide.ko.md).
  - Added [`docs/07-personal-spe-chan-rsi-guide.md`](docs/07-personal-spe-chan-rsi-guide.md) & [`.ko.md`](docs/07-personal-spe-chan-rsi-guide.ko.md).
  - Split top-level documentation into English [`README.md`](README.md) and Korean [`README.ko.md`](README.ko.md).
- **Expanded E2E Smoke Suite (`tests/test_public_smoke.py` — 8/8 PASS)**:
  - Added `test_07_repatch_existing_vault_e2e` (verifying dry-run, apply, user-note/plugin preservation, upgrade preservation, and byte-for-byte rollback) and `test_08_personal_spe_chan_rsi_closed_loop` (verifying organic alias/expansion discovery, 0-FP negative control, SHA-256 ledger promotion, dashboard rendering, and atomic rollback).

### Fixed / Hardened (Cross-Platform Portability & Safety Audit)
- **Code-Harness Portability & Safety (`915.code-harness/`)**:
  - `sentinel.py`: defaulted `auto_heal=False` in `status`, blocked `shutil.rmtree()` outside `CANONICAL_SPACE_ROOT` unless explicitly requested, unified `OBSIDIAN_VAULT_ROOT`/`VAULT_ROOT`, aligned `REQUIRED_HUB_500_PAGES` to `spaces.md` (excluding `AGENTS.md`), supported `{"version": 1, "hooks": ...}` schema, gated import-time monkey-patching behind `VAULT_SENTINEL_AUTOINSTALL=1`, and added `.pyd`/`.so` check.
  - `safety-governor.py`: fixed Linux mixed-case path handling, fixed dead retired-path uppercase check, honored `OBSIDIAN_VAULT_ROOT`/`VAULT_ROOT`, isolated `--self-test` in `TemporaryDirectory` without mutating global `site-packages`, and supported `dist-packages` + `repr()` path serialization.
  - `file-tracker.py` & `registry-lock.py`: anchored `.file-id-index.cache.json` and `.registry.lock` under `VAULT_ROOT/900.maintenance/910.codey/919.logs` (eliminating repo pollution during external-vault tests).
  - `variable.py`: added `load_vault_profile()` (`VAULT_DOMAINS`/`VAULT_PORTS`/`VAULT_RAW_MODE`), silenced import-time stdout `[WARN]` spam for optional unbundled skill IDs, added `912-008.json` direct fallback, and honored `OBSIDIAN_VAULT_ROOT`/`VAULT_ROOT`.
  - `raw-guard.py`: added POSIX `os.kill(pid, 0)` PID liveness check, POSIX `start_new_session=True`, and `.pyd`/`.so` check.
- **Hooks, CLI, Tier-1 Deps & Cross-Platform Installers (`912-001.py/`, `.agents/hooks.json`, `913-004.ps1/`)**:
  - Fixed broken `PostToolUse` `--post` flag in `.agents/hooks.json` & `packages/ai-stack/templates/hooks.json` (`--phase post`) and added `--post` compatibility alias plus `gemini.md`/`changelog.md`/`docs/`/`500.hub/`/`482.github/`/`README*.md` exemptions in `blunder-guard.py`.
  - Guarded optional modules (`stack.py`, `numpy`, `yaml`, `ruff`, `pyflakes`, `mypy`, `bandit`, `vulture`, `pytest`, `cargo`, `go`) cleanly across `token-tools.py`, `llm-wiki.engine.py`, `spe-chan.maintenance-governor.py`, and `test.protocol-gate.py`; replaced `$TEMP` fallback with `tempfile.gettempdir()` so macOS/Linux never dumps Rust build artifacts into `919.logs/`.
  - Made `install-vaultcli-shims.py`, `polyglot.build-and-prune.py`, and `,.ps1.bootstrap-windows.ps1` cross-platform (`~/.local/bin` POSIX shims, UTF-8/non-ASCII Windows path safety, `.exe`/`.dll`/`.pyd` vs POSIX binary resolution).
- **Obsidian Plugins, AI Stack & Rust/Go Portability (`packages/`, `912-002.rs/`, `912-003.go/`)**:
  - `maintenance-filter/main.js`: moved `require('fs')`/`require('path')` behind desktop guard so Obsidian Mobile (iOS/Android) runs crash-free.
  - `spe-chan-obsidian-plugin/main.js`: inherited full `process.env` + `VAULT_ROOT`/`OBSIDIAN_VAULT_ROOT`, added `python3` probe on macOS/Linux, and gated `evictOllamaStartupShortcut` behind explicit opt-in (default off).
  - `status-bar-collapse/main.js` & `native-os-file-drag/main.js`: capped Mobile retries and guarded Windows PowerShell clipboard calls behind `process.platform === 'win32'`.
  - `packages/ai-stack/{ollama-models.json,bootstrap-ai-stack.py}`: added `:latest`/alias matching and `required` vs `optional` distinction.
  - `912-002.rs` (`vault-core`) & `912-003.go` (`vault-hub`): honored `OBSIDIAN_VAULT_ROOT`/`VAULT_ROOT`, added `python3` & `VAULT_ROOT` propagation, and added POSIX `ps` branch in `InspectDaemons`.

---

## [2.0.0] - 2026-12-04

### Added
- **Repository Branding & Windows Hardware Tier Guide**:
  - Standardized repository identity to **`obsidian-llm-wiki-os`** (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`).
  - Added 3-Tier Windows System & Hardware Specifications (`Tier 1` CPU-only 8GB RAM · `Tier 2` Recommended 16–32GB RAM + RTX 3060/4060 8GB VRAM CUDA 12 · `Tier 3` Full Production 32–64GB RAM + RTX 4070 Ti/4080 12–16GB+ VRAM).
- **Spe-chan (스페짱) AI OSK 4-Step Measured Optimization & Instant Env Rollbacks**:
  - Documented Windows NTFS WAL concurrent read stress proof (`14,034` reads / `0` errors), external `%LOCALAPPDATA%` SQLite BM25 sidecar (`1.11–3.52 ms` cold = `25x` speedup, `8.39 ms` 1-file incremental), OSK Fusion + Harrier empirical cosine floor `0.624` (`MRR +0.0347`, negative-control abstention `10/10`), SHA-256 `recheck-tracker`, and 3 instant 1-second env rollbacks (`VAULT_NO_LEXICAL_SQLITE=1`, `VAULT_NO_OSK_FUSION=1`, `VAULT_NO_STALENESS_LINT=1`).
- **11 Universal Practical Obsidian Plugins Catalog**:
  - Added `packages/obsidian-plugins/README.md` and linked `packages/spe-chan-obsidian-plugin/README.md` (`media-studio`, `llm-wiki-chat`, `vault-site-hub`, `safe-startup-mediator`, `empty-save-guard`, `maintenance-filter`, `native-os-file-drag`, `pdf-power-enhancer`, `media-speed-controller`, `plugin-usage-tracker`, `status-bar-collapse`).
- **Top-Level `500.hub/` Flat 5-Portal Bento Homepage Hub**:
  - Replaced legacy nested UI directories with 5 flat English-word portals (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` + `500.hub/AGENTS.md`, `941.raw`-exempt).
- **4-Language Polyglot Acceleration (`912.vein/` 12-Vein Standard)**:
  - Added `912-002.rs/` (Rust 4-crate `vault-core`/`vault-audit`/`vault-cli`/`vault-accel` PyO3 Coarse-FFI workspace with `21.9x–38.6x` speedups and `VAULT_NO_RUST=1` instant rollback).
  - Added `912-003.go/` (Go zero-dependency stdlib `vault-hub` cache & daemon control plane on `127.0.0.1:17940`, `<2ms` queries, ~4MB heap).
  - Shifted data veins cleanly to `912-004.mjs/` .. `912-012.csv/`.
  - Added `915.code-harness/,.code-harness.control-tower.py` (47th module) for 5-axis polyglot dispatch & runtime health auditing.
- **Permanent Folder `file_id` Resolution (`folder-resolver.py`)**:
  - Zero-hardcoding O(1) folder resolution across Python, Rust, Go, Node ESM, and Obsidian plugins (`100%` folder coverage via `,.json.folder-file-id-map.json`).
- **15-Article Modularized Constitution (`921-700.ruskill/,.ruskill.constitution.00..14`)**:
  - Consolidated 124 legacy rule files into 1 master index (`00-index`) + 14 cohesive constitutional articles (`01..14`) with O(1) `aliases` backward compatibility.
- **Local 3-Model CoT Wiki Manager & Hybrid RAG Upgrade**:
  - `Qwen3.8-4B` (deep reasoning & JSON) → `ImaJev-2B` (ThinkBooster DeepConf/MUR + CePO PRM critic) → `Spark-X2.6-1.7B` (fast synthesis + Pi-Wiki citation discipline) + `Harrier-OSS-v1-0.6B` (1024d) + `LanceDB` + `Jina-Reranker-v3.5` + `OpenDecider-small` (`:8000`).
- **10-Layer `tcheck`, 13-Rail Blunder Guard & OSK (Obsidian Space Kernel)**:
  - Upgraded `911.test` code promotion gate from 7-Layer to **10-Layer `tcheck`** (adding AST taint/loop guards, Radon CC/MI, and Hypothesis adversarial path fuzzing).
  - Added native `.agents/hooks.json` blueprint for **13-Rail `blunder-guard.py`**, subagent model-routing enforcement, and `intent.constraint-gate.py`.
- **Zero-Lag Hard-Forked Obsidian Plugin Ecosystem & Deep-Dive `docs/05`**:
  - Added [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md) covering 4-language polyglot acceleration, OSK, 221.workpaper 9-Kind Modularizer, Lean-Math Atomic `.canvas` Decomposer, Hard-Fork Policy (`R-PLUGIN-FORK-01`), `vault-site-hub` + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) strip, `vault-file-tree` v2 + 34KB Mobile Native split (`914.data/mobile-plugins/`), `safe-startup-mediator` 4-layer compositor + Ghost Bridge (`:27129`), `llm-wiki-chat` (`:18793`), `vault-chronology`, `vault-freedraw-pdf`, `memory-palace-3d`, `media-studio`, and `rpg-spaced-repetition` (reference architecture; only the 11 plugins under `packages/` are bundled in this repository).
- **6-Panel Multi-CLI Orchestration**:
  - Expanded role topology to 6 roles (`Leader`, `Builder`, `Worker`, `Drone`, `Minion`, `Peon`), real-time `Alt+M` live steer, and `.agents/skills/agent-desktop/`.
- **Ready-to-Use Starter Packages (`packages/`)**:
  - `packages/homepage-hub/`: `500.hub` Warm Obsidian Bento layout schema, zero-lag CSS starter (`R-UI-01`/`R-UI-04`), standalone WeatherNext 3 (`WN3→WN2→OM`) client (`weathernext3-client.mjs`), and starter plugin manifest.
  - `packages/ai-stack/`: `pyproject.toml`, `requirements-ai.txt`, `ollama-models.json`, optional `docker-compose.ai.yml`, Windows x64 read-only `bootstrap-ai-stack.py` verifier, and `templates/{hooks.json,cli-roles.yaml}`.
- **Public Release Gate (`scripts/audit_public_release.py` + `tests/test_public_smoke.py`)**:
  - 5-layer audit (PII, secrets, syntax, retired paths/build artifacts, Windows no-console-flash) run with `python -B -X utf8 scripts/audit_public_release.py --strict-layer5`, plus a mock-vault end-to-end smoke suite. See [`scripts/README.md`](scripts/README.md).
- **Unified Outbox (`400.resource/480.outbox/`)**:
  - Aligned `481.deliverables/` (`481-001.pdf`..`481-005.notebooks`, `481-999.log`, `_superseded`) and added `482.github/` for public open-source release staging.

### Changed / Consolidated (Directory Retirements & Repo Rename)
- **Repository Rename**: Simplified the public repository name to **`obsidian-llm-wiki-os`** (former name: see the migration note in `README.md` §2) (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`).
- **UI Hub Migration**: Retired `900.maintenance/950.UI/` → replaced by top-level **`500.hub/`**.
- **Blunder SSOT Consolidation**: Retired `900.maintenance/940.llm-wiki/948.mistake/` → unified into **`900.maintenance/920.prompt/921.skill/921-300.corskill/*-blunders.md`**.
- **Outbox Consolidation**: Retired top-level `800.outbox/` and `200.plan/220.tasks/222.output/` → unified into **`400.resource/480.outbox/`** (`481.deliverables/` + `482.github/`).
- **Root & L1 Constitutions**: Synchronized `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, and all L1 `AGENTS.md` files (including `500.hub/AGENTS.md`).

### Removed
- Retired folders (`800.outbox/`, `200.plan/220.tasks/222.output/`, `900.maintenance/940.llm-wiki/948.mistake/`, `900.maintenance/950.UI/`), stray non-universal skill stubs, redundant parent `.gitkeep` files, and OS shell artifacts (`desktop.ini`).

---

## [1.0.0] - 2026-11-21

### Added
- Initial public release of the **Obsidian Autonomous LLM-Wiki · PMEST v2 · 46-Module Code Harness & Baseline System Architecture** blueprint (`000.inbox` ~ `900.maintenance`, `AGENTS.md` Lazy Load Map, `README.md`, and `docs/01`~`docs/04`).
