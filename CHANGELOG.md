# Changelog — Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`)

All notable structural, kernel, AI-stack, and packaging changes to this public repository (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning (`VERSION`).

---

## [3.1.0] - 2026-12-18

### Breaking / Major Governance & Architecture Refinement (`v3.0.0 → v3.1.0`)
- **2-Tier Root CLI Instruction Architecture (`VAULT.md` + 6 CLI Overlays + 7 L1 `*/AGENTS.md`)**:
  - Permanently retired root `AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, and `.agents/skills/` (enforcing **`VAULT-SKILL-921-ONLY-01`**: `900.maintenance/920.prompt/921.skill/` is the single skill root; `.agents/skills/` mirroring is strictly forbidden).
  - Introduced **`VAULT.md`** as the universal Tier-1 Shared Common Baseline inherited by **6 concise Tier-2 CLI-specialized overlays** (`CLAUDE.md`, `GEMINI.md`, `CURSOR.md`, `CODEX.md`, `OPENCODE.md`, `GROK.md`), plus upgraded all **7 L1 domain `*/AGENTS.md`** files (`000.Inbox`, `100.Atlas`, `200.Docket`, `300.Field`, `400.Archive`, `400.Archive/480.Publish`, `900.maintenance`) strictly adhering to the H3+ heading floor (`PAT-SKILL-12`).
  - Codified **`R-SKILL-LANG-01`** (Protocol English default `lang: "en"` with bilingual `aliases:` + `translate_policy: "keep-ko"` for native-language domains).
- **PMEST v2 Final Operator & Anti-Bloat Slot Standard (`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`)**:
  - Preserved `-` strictly as single-concept kebab-case (never split into tokens on parse), isolated `&` for intersection (`∩`), `+` for alphabetically sorted union (`∪`), `_` strictly for proper-noun entities / domain codes / `@case_study`, and added the **`$alias` non-tag subtitle/disambiguator slot** (`0` pollution into `matter:`, `energy:`, or `tags:`).
- **Atlas Worthiness, Pure Academic & Distillation Gates**:
  - Formalized **`ATLAS-WORTHINESS-GATE-01`** (`REJECT_NON_INFORMATIVE` blocked across all of `100.Atlas`, `origin_chat:` scoping protecting manually authored & `@catalog` notes), **`ATLAS-ACADEMIC-110-120-GATE-01`** (`ACADEMIC_SCHOLARLY` strictly for `110.Science`/`120.Humanities`; `PRACTICAL_NON_ACADEMIC` routed to `150.Practice/` or `320.Lounge/`), **`PURE-KNOWLEDGE-DISTILL-01`**, and **`KOREAN-DISTILL-GATE-01`** (`$0` Groq S0 ZDR synthesis).
- **Parent-Driven Numbering & Capital-First v2 Clarification (`R-FOLDER-PARENT-NUM-01/02/03` v2)**:
  - Documented full parent YAML `child_numbering` options (`"001"`, `"000+100"`, `"100+100"`, `"<START>+<STEP>"`, `"decade"`, `"century"`, `"none"`, `child_numbering_exclude`), **Capital-First single Latin letter** casing (NOT PascalCase), lowercase-fixed `001`/`002`/`003` unit-step leaves and `log`/`logs`, plus the explicit POSIX cross-platform lowercase exemption for `900.maintenance/910.codey`..`940.llm-wiki`.

### Added
- **Vault Mission Control v6.0 Architecture Blueprint (`127.0.0.1:17945`)**:
  - Expanded Mission Control documentation to v6.0: **14-Theme 1.0x Obsidian Native 2D Flowboard**, per-session `X-VMC-Token` CSRF guard, `POST /api/action/cancel`, zero-lag CSS hover spotlight (`0` `backdrop-filter`, `R-UI-04`), and `14-Theme ↔ 18-Utrskill` control binding (explicitly scoped as architecture blueprint / local app).
- **`942.wiki/942-500.deep-atlas/` Ontology Hub**:
  - Added the `942-500.deep-atlas/` hub tier under `900.maintenance/940.llm-wiki/942.wiki/` for deep cross-domain atlas synthesis.
- **3-Stage Output Boundary Clarification**:
  - Explicitly defined the lifecycle boundary across `200.Docket/220.Work/223.Deliverables` (completed active work) → `400.Archive/470.Finals/471.Submissions` (read-only archived submission finals) → `400.Archive/480.Publish/{481.Deliverables, 482.Github}` (external deliverables & public GitHub staging).

### Fixed / Hardened
- **Purged Stale `160.Calendar` / `160-calendar` & Legacy v2 Drift**:
  - Removed all active `160.Calendar` / `160-calendar` / `wikisub160` references across engine scripts, harnesses, and docs, and hardened `RAW_EXEMPT_PREFIXES` (`220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `410.Library/411.Crawls`, `480.Publish/482.Github`, `500.Hub`).
- **Directory Hygiene & Deduplication**:
  - Deduplicated `931.session/931-001.herdr/` into canonical `931.session/931-001.multi-cli/`.
  - Relocated mobile plugin staging from `914.data/mobile-plugins/` to `916.tools/mobile-plugins/`.
  - Fixed stray lowercase `500.hub/` references in `README.md` and `README.ko.md` → `500.Hub/`.
- **Hardened Release Gate, Repatch Engine, `.gitattributes` & Smoke Suite (`v3.1.0`)**:
  - Upgraded `scripts/audit_public_release.py` Layer 4 to explicitly block retired `AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `.agents/skills`, `100.Atlas/160.Calendar`, `100.vault/160.calendar`, `921-800.wfskill`, and `931-001.herdr`; added Layer-4 active code regression scanning against `160-calendar`, `wikisub160`, root `AGENTS.md` assertions, `931-001.herdr`, `.agents/skills/loop/SKILL.md`, hardcoded pane IDs (`w\d+:p...`), and private tokens; and enforced presence of `VAULT.md` + 6 CLI overlays + 7 L1 `*/AGENTS.md`.
  - Updated `scripts/repatch_existing_vault.py` (`ENGINE_VERSION = "3.1.0"`) so `--mode upgrade` non-destructively installs missing `VAULT.md` + 6 CLI overlays + 7 canonical L1 `*/AGENTS.md` (`allow_overwrite=False`), refreshes `912-005.yaml/,.yaml.vault.agents-map.yaml`, protects both numbered `914.data/{914-009.onnx,914-010.lance}` and unnumbered `914.data/{onnx,lance}`, and surfaces non-destructive cleanup `warnings` for retired v2/v3.0 artifacts; standardized `.gitattributes` LF/CRLF rules; and expanded `tests/test_public_smoke.py` (`9/9 PASS`) with real v2-upgrade E2E and Layer-4 regression traps.
  - Synchronized truthful shipped counts (`912-001.py/`: 23 shipped Python scripts; `915.code-harness/`: 18 shipped core modules vs 47-module full production reference blueprint in `docs/01`), explicit blueprint annotations, dual `914.data/{onnx,lance}` layout docs, and `PAT-SKILL-12` compliance across `README.md`, `README.ko.md`, `VAULT.md`, 6 CLI overlays, 7 L1 `*/AGENTS.md`, and `docs/01`–`08`.

---

## [3.0.0] - 2026-12-18

### Breaking / Major Structural Architecture (`v2.0.x → v3.0.0`)
- **Complete Top-Level Universal Folder Taxonomy Redesign (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)**:
  - **`000.Inbox/`** (was `000.inbox/`): Flat zero-residence intake buffer.
  - **`100.Atlas/`** (was `100.vault/`): Enforces the **Pure Academic Worthiness Gate** separating academic knowledge (`110.Science` 46 canonical leaves + `120.Humanities` [`121.Arts`, `122.Thought`]) from `130.Protoscience/`, streamlined 2-zone `140.Unproven/` (`141.Pseudo`, `142.Myths`), and applied `150.Practice/` (`151.Expertise`, `152.Career`, `153.Living`, `154.Peers`). Retired `160.calendar/` into `200.Docket/230.Timeline/`.
  - **`200.Docket/`** (was `200.plan/`): Introduces the **3-Stage Work Pipeline** under `220.Work/` (`221.Mats` [immutable source materials] → `222.Drafts` [active WIP, `941.raw` surface-exempt] → `223.Deliverables` [completed outputs]), alongside `210.Routine/` (`211.Rest`, `212.Upkeep`, `213.Health`) and `230.Timeline/`.
  - **`300.Field/`** (was `300.areas/`): Reorganized into `310.Focus/` (`311.Projects`, `312.Writing`, `313.Creative`) and `320.Lounge/` (`321.Media`, `322.Culture`, `323.Hobbies`, `324.Practice`).
  - **`400.Archive/`** (was `400.resource/`): Streamlined into `410.Library/` (`411.Crawls` [`raw-guard` surface-exempt], `412.Records`, `413.Certificates`), `420.Visuals/` (`421.Captures`, `422.Ui-assets`, `423.Gallery`), `470.Finals/` (`471.Submissions`), `480.Publish/` (`481.Deliverables`, `482.Github`), and `490.logs/`.
  - **`500.Hub/`** (was `500.hub/`): Flat 5-portal Warm Obsidian Bento homepage hub with case-insensitive matching and Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`).
  - **`900.maintenance/` Kernel Upgrade**: Added `916.tools/` workspace and promoted `921.skill/` to an 8-tier single skill root (`921-000.cskill` .. `921-400.wfskill`, **`921-500.utrskill` Umbrella Control Plane**, **`921-800.ruskill` 15-Part Molecular Constitution**, `921-900.logs`). Kernel base segments (`910.codey`, `920.prompt`, `930.agent`, `940.llm-wiki`) stay lowercase on disk for seamless `--mode upgrade` across Windows, macOS, and case-sensitive Linux.
- **Parent-Driven Auto-Numbering & Casing Standard (`R-FOLDER-PARENT-NUM-03`)**:
  - Standardized YAML `child_numbering` rules (`001` sequential leaves vs `000+100` / `100+100` categories) with PascalCase parent categories and lowercase `001`/`002`/`003` leaf folders and `logs`.

### Added
- **Bundled 5-Layer Open-Source Git Pre-Push Security Gate (`912-001.py/,.py.git.pre-push-guard.py` · `gscan`)**:
  - Universal workstation-wide Git `pre-push` / `pre-commit` / manual `scan` / `status` gate enforcing: (1) Private Vault outbound push kill-switch, (2) `noreply` Author/Committer identity lock across all commits, (3) **Gitleaks v8** secret & external personal-PII scanning, (4) **TruffleHog v3** deep secret scanning, and (5) auto-chained `scripts/audit_public_release.py --strict-layer5`.
  - Paired with **Rail 9 Anti-Bypass** in `blunder-guard.py` blocking `--no-verify`, `core.hooksPath` tampering, and personal email `git config` overrides.
- **Turbo Hybrid Retrieval Architecture (`bm25s` + SciPy CSR Hub-Damped PPR + 3-Way RRF)**:
  - Documented and integrated `v3.0.0` hybrid retrieval blueprint combining `bm25s` mmap lexical search, Hub-Damped Personalized PageRank, 3-Way Reciprocal Rank Fusion (`k=30`), mtime caching, and 1-second rollback (`VAULT_NO_TURBO_HYBRID=1`).
- **Unified Domain Supervisor Fleet & Native Desktop Mission Control Blueprint (`:17945`)**:
  - Documented the multi-theme domain supervisor fleet (`tfleet`/`tmaster`), loopback-only Mission Control desktop architecture (`127.0.0.1:17945` + `X-VMC-Token` CSRF protection + 1.0x native 2D Flowboard), and `vault-control-center` plugin blueprint.
- **Bilingual `v3.0.0` Architecture & Security Gate Guide**:
  - Added [`docs/08-v3-architecture-and-security-gate-guide.md`](docs/08-v3-architecture-and-security-gate-guide.md) & [`.ko.md`](docs/08-v3-architecture-and-security-gate-guide.ko.md).
- **Expanded E2E Smoke Suite (`tests/test_public_smoke.py` — 9/9 PASS)**:
  - Updated `test_01`–`test_08` to validate the `v3.0.0` domain layout and backward-compatible `v2 → v3` repatch/upgrade flows, and added `test_09_git_pre_push_guard_identity_and_cli` verifying `gscan` CLI and `noreply` identity enforcement.

### Fixed / Hardened
- **`vault-site-hub` Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)**:
  - Scoped portal CSS visibility selectors with `:has(.vsh-portal-block .vsh-root)` and wrapped portal rendering in `try/catch` fallback so non-portal notes never render blank, plus case-insensitive `500.Hub` / `v3.0.0` domain matching.
- **Cross-Language `v3.0.0` Alignment & `v2.0.x` Compatibility**:
  - Synchronized `912-001.py/`, `912-002.rs/` (Rust 4-crate), `912-003.go/` (Go `vault-hub`), `915.code-harness/`, `912-008.json/,.json.vault-profile.template.json`, `scripts/repatch_existing_vault.py` (`ENGINE_VERSION = "3.0.0"`), `scripts/audit_public_release.py`, `packages/`, and `docs/01`–`08`.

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
