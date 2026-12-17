# Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`) · v3.0.0 Universal Folder Taxonomy · Local AI OSK · Turbo Hybrid RAG · 5-Layer Git Security Gate (`gscan`) · Personal Spe-chan RSI · Polyglot Kernel (`v3.0.0`)

[![Repository](https://img.shields.io/badge/repo-obsidian--llm--wiki--os-24201c?style=flat-square)](https://github.com/BocchiChan1/obsidian-llm-wiki-os)
[![Architecture Version](https://img.shields.io/badge/version-3.0.0-e2b86b?style=flat-square)](VERSION)
[![Release Date](https://img.shields.io/badge/updated-2026--12--18-1c1916?style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-6bbf8a?style=flat-square)](LICENSE)
![Platform: Windows 10/11 · macOS · Linux](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0078d6?style=flat-square)
![Obsidian 1.7+](https://img.shields.io/badge/obsidian-1.7%2B-7c3aed?style=flat-square)

> 🌐 **Language / 언어**: **🇺🇸 English (`README.md`, Current)** · **[🇰🇷 한국어 (`README.ko.md`)](README.ko.md)**
> 한국어 전체 문서는 [README.ko.md](README.ko.md)에서 확인하실 수 있습니다.

### ✨ Key Highlights (`Obsidian LLM-Wiki OS v3.0.0`)

- **`v3.0.0` Universal Folder Taxonomy & 3-Stage Work Pipeline (NEW)**: Upgraded from `v2.0.x` to **`000.Inbox` · `100.Atlas` (Pure Academic Gate) · `200.Docket` (`220.Work/{221.Mats → 222.Drafts → 223.Deliverables}`) · `300.Field` (`310.Focus` / `320.Lounge`) · `400.Archive` (`410.Library` / `420.Visuals` / `470.Finals` / `480.Publish`) · `500.Hub` · `900.maintenance` (`921-500.utrskill` + `921-800.ruskill`)**, with PascalCase-parent / lowercase-leaf naming & YAML `child_numbering` ([`docs/08`](docs/08-v3-architecture-and-security-gate-guide.md))
- **5-Layer Open-Source Git Pre-Push Security Gate (`gscan`, NEW)**: Bundled `912-001.py/,.py.git.pre-push-guard.py` enforcing Private Vault Kill-Switch → `noreply` Git identity lock → **Gitleaks v8** → **TruffleHog v3** → `audit_public_release.py --strict-layer5` + Rail 9 hook anti-bypass so personal emails and secrets never leak ([`docs/08`](docs/08-v3-architecture-and-security-gate-guide.md))
- **Turbo Hybrid Retrieval & Unified Mission Control Blueprint (`v3.0.0` NEW)**: `bm25s` mmap + SciPy CSR Hub-Damped PPR + 3-Way RRF (`VAULT_NO_TURBO_HYBRID=1` instant rollback) + loopback-only Domain Supervisor Fleet & Mission Control (`:17945` + `X-VMC-Token` CSRF) + `vault-site-hub` Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)
- **Non-Destructive Existing-Vault Repatch & `v2 → v3` Upgrade**: Overlay onto fresh or existing Obsidian vaults with zero note deletion, non-destructive plugin/gitignore merging, `vault-profile.json`, macOS/Linux `.sh` shims, and 1-command atomic `--rollback` ([`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) · [`scripts/repatch_existing_vault.py`](scripts/repatch_existing_vault.py))
- **Personal Spe-chan RSI Engine**: Grow **YOUR OWN** local Spe-chan AI organically from your own notes, telemetry, blunders, and script ASTs — zero hardcoded domains, Before/After goldset + 0-FP negative control + SHA-256 ledger + 1-command rollback ([`docs/07`](docs/07-personal-spe-chan-rsi-guide.md))
- **Ultra-Fast 4-Language Engine & 11 Zero-Telemetry Plugins**: Rust + Go + Python + Node.js polyglot kernel + flat 5-portal Warm Obsidian Bento hub (`500.Hub/` with free Google DeepMind WeatherNext 3) + 11 practical Obsidian plugins

> **[🏛️ Repository Overview | Universal Open-Source Architecture Blueprint — `obsidian-llm-wiki-os` v3.0.0]**
> A public, ready-to-adopt architecture blueprint and starter kit for turning any fresh or existing Obsidian knowledge vault into an **Autonomous LLM-Wiki OS** — combining the **`v3.0.0` Universal Folder Taxonomy (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)**, **5-Layer Git Pre-Push Security Gate (`gscan`)**, **Non-Destructive Existing-Vault Repatching**, **Personal Spe-chan RSI**, **Turbo Hybrid RAG + Local 3-Model CoT**, **4-Language Polyglot Kernel (`Rust` / `Go` / `Node` / `Python`)**, **PMEST v2 Naming Constitution**, **8-Tier Single Skill Root (`921-500.utrskill` + `921-800.ruskill`)**, **47+ Module Code Harness**, **`500.Hub/` Zero-Lag Bento Portal**, and **11 Universal Obsidian Plugins**.
> - **Fresh Vault Clone**: `git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault`
> - **Repatch Existing Vault (Dry-Run First)**: `python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --dry-run`
> - **For Non-Developers & Knowledge Designers**: Understand the entire architecture and knowledge taxonomy right away using each section's **architecture diagrams, Windows/Unix setup guides (`docs/06`–`08`), hardware spec table, and ready-made starter packages (`packages/`)**.
> - **For Engineers & System Architects**: Repatch an existing vault or clone the standard skeleton (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`), lazy-loading constitution (`AGENTS.md`), deep-dive specifications (`docs/01`–`08`), and starter packages (`packages/`) directly to build a **self-contained autonomous knowledge vault with zero port or code conflicts (`0%`) against your existing local environment or external servers**.
> - **Release Integrity Gate**: `python -B -X utf8 scripts/audit_public_release.py --strict-layer5` + `python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan .` (Gitleaks + TruffleHog + noreply identity + 5-layer privacy, secret, polyglot syntax, structure, and Windows no-console-flash gate).

> **[📚 Deep-Dive Documentation Index & Starter Packages]**
> *Note: `docs/06`, `docs/07`, and `docs/08` are available in both **English** and **Korean**; `docs/01`–`05` are authored in Korean with English technical identifiers, tables, file paths, and CLI commands. Full Korean README: [`README.ko.md`](README.ko.md).*
> - **[`docs/08-v3-architecture-and-security-gate-guide.md`](docs/08-v3-architecture-and-security-gate-guide.md)** ([🇰🇷 KO](docs/08-v3-architecture-and-security-gate-guide.ko.md)) — **`v3.0.0` NEW: Folder Taxonomy Redesign (`v2 → v3`), `gscan` 5-Layer Git Pre-Push Security Gate, Turbo Hybrid RAG (`bm25s`+PPR+RRF) & Unified Mission Control Architecture**
> - **[`docs/06-existing-vault-migration-and-repatch-guide.md`](docs/06-existing-vault-migration-and-repatch-guide.md)** ([🇰🇷 KO](docs/06-existing-vault-migration-and-repatch-guide.ko.md)) — **`v3.0.0` Existing-Vault Migration, Non-Destructive Repatch, Upgrade (`v2.0.x→v3.0.0`), macOS/Linux Portability & Atomic Rollback Guide**
> - **[`docs/07-personal-spe-chan-rsi-guide.md`](docs/07-personal-spe-chan-rsi-guide.md)** ([🇰🇷 KO](docs/07-personal-spe-chan-rsi-guide.ko.md)) — **`v3.0.0` Personal Spe-chan RSI (Recursive Self-Improvement) Guide — Growing Your Own Domain-Specific Local AI Safely**
> - **[`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md)** — **Always-On Baseline System Configuration Encyclopedia** (Windows Tier 1–3 specs · `913.shell` windowless daemons · loopback port map including `:17940` Go `vault-hub` & `:17945` Mission Control · Spe-chan local **3-Model CoT** & OSK 4-Step benchmarks · 6-panel multi-CLI · **`47+`-module code harness catalog** · 11 universal & 3-tier hard-fork plugins)
> - **[`docs/02-directory-tree-and-domain-catalog.md`](docs/02-directory-tree-and-domain-catalog.md)** — **Complete Domain Folder & Leaf Catalog (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)** (`100.Atlas` 46 academic leaves + Pure Academic Gate · `200.Docket/220.Work` 3-Stage Pipeline · `300.Field` · `400.Archive/{410.Library,420.Visuals,470.Finals,480.Publish}` · `500.Hub` 5 flat portals · **`912.vein` 12 polyglot veins** · **`921-500.utrskill` + `921-800.ruskill`** · `942.wiki` ontology hub)
> - **[`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md)** — **Universal Polyglot & Python 26 Automation Domains · `VaultCli` Cheat Sheet (incl. `gscan`) · `911.test` 10-Layer `tcheck` · 13-Rail Blunder Guard · `tpoly` & 12-Test Shadow Diff Oracle**
> - **[`docs/04-pmest-v2-naming-and-bootstrap-guide.md`](docs/04-pmest-v2-naming-and-bootstrap-guide.md)** — **PMEST v2 + UDC Single-Symbol Naming · Note & Permanent Folder `file_id` O(1) Resolution (`folder-resolver.py`) · Safe Rename & 8-Target Cascade Update · 4-Step Bootstrap Guide**
> - **[`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md)** — **4-Language Polyglot Acceleration (`Rust` 4-crate · `Go` `:17940` · `Node ESM` · `Python`) · OSK Kernel · Lean-Math Atomic `.canvas` Decomposer · Zero-Lag Hard-Fork Obsidian Plugin Ecosystem**
> - **[`packages/homepage-hub/README.md`](packages/homepage-hub/README.md)** — **`500.Hub/` Warm Obsidian Bento Homepage & Free Google DeepMind WeatherNext 3 (`WN3→WN2→OM`) Starter Package**
> - **[`packages/ai-stack/README.md`](packages/ai-stack/README.md)** — **Spe-chan Local 3-Model CoT · Personal Spe-chan RSI · Turbo Hybrid RAG · `LanceDB` · `OpenDecider` · 10-Layer `tcheck` · 6-Role Multi-CLI One-Click Packaging**
> - **[`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md)** & **[`packages/spe-chan-obsidian-plugin/README.md`](packages/spe-chan-obsidian-plugin/README.md)** — **Catalog of 11 Universal Practical Obsidian Plugins & Spe-chan Read-Only Wiki Chat Plugin Package**
> - **[`scripts/README.md`](scripts/README.md) · [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md) / [`GEMINI.md`](GEMINI.md) · [`CHANGELOG.md`](CHANGELOG.md) · [`VERSION`](VERSION)** — **Repatch CLI, `gscan` & 5-Layer Audit Gate, Global Constitution + L1 Lazy Load Map & `v3.0.0` release history**

---

## 0. Windows System & Hardware Requirements (3-Tier Deployment)

Choose your adoption tier incrementally based on your workload and hardware — from a **GPU-free lightweight vault (Tier 1)**, to **Spe-chan Local AI (Tier 2)**, up to **full-production concurrent 3-Model CoT + 6-panel multi-CLI + local Rust/Go builds (Tier 3)**.

| Deployment Tier | Target Workload | OS · CPU · RAM | GPU · Storage | Required Runtime Stack |
|:---|:---|:---|:---|:---|
| **Tier 1 (Lightweight · No GPU Required)** | Standard vault skeleton · `500.hub/` homepage · 11 Obsidian plugins · Python/Node scripts (no Rust/Go build required — prebuilt binaries are not bundled) | **Windows 10/11 64-bit**<br/>4-core CPU · **8GB RAM** | No GPU required<br/>**2GB SSD** | Python 3.12+ · Node 20+ · Obsidian 1.7+ |
| **Tier 2 (Recommended Standard)** | **Spe-chan Local AI** · `Harrier-OSS-v1-0.6B` / `Jina-Reranker-v3.5` CUDA · `LanceDB` · `OpenDecider-small` · **Runs 3-Model CoT even on 8GB VRAM via the `airq` profile** (`ImaJev-2B` on CPU via `num_gpu=0`; `Qwen3.8-4B` & `Spark-X2.6-1.7B` alternate GPU loading via `keep_alive=0`) | **Windows 11 64-bit**<br/>8-core CPU (Ryzen 5 / Core i5+) · **16–32GB RAM** | **NVIDIA GPU 8GB VRAM** (RTX 3060 / 4060+ CUDA 12)<br/>**15GB NVMe SSD** | Tier 1 + Ollama + ONNX CUDA 12 |
| **Tier 3 (Full Production)** | **Spe-chan 3-Model CoT** (`Qwen3.8-4B` → `ImaJev-2B` → `Spark-X2.6-1.7B`) **concurrently resident** (no model swap latency) · **6-Panel Multi-CLI** · Fast local Rust/Go compilation (`tpoly`) | **Windows 11 64-bit**<br/>12–16-core CPU · **32–64GB RAM** | **NVIDIA GPU 12–16GB+ VRAM** (RTX 4070 Ti / 4080+)<br/>**30GB NVMe SSD** | Tier 2 + **Rust 1.88+** · **Go 1.24+ (Windows x64 only)** · Ollama |

> **Quick Start A — Fresh Vault (`git clone`)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault
> cd my-vault
> python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
> ```
>
> **Quick Start B — Non-Destructive Repatch onto YOUR Existing Obsidian Vault (`v3.0.0`)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git os-source
> # 1. Preview exact overlay actions (zero disk mutations by default)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --dry-run
> # 2. Apply safely (creates automatic atomic snapshot for 1-command --rollback)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --apply
> # 3. Train YOUR OWN Personal Spe-chan RSI offline dry-run cycle (zero hardcoded domains)
> python -B -X utf8 "/path/to/your-vault/900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py" --vault "/path/to/your-vault" --offline cycle
> ```
> *(macOS / Linux users can also run `./900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh --vault "/path/to/your-vault" --install-shims`. Full walkthrough: [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) & [`docs/07`](docs/07-personal-spe-chan-rsi-guide.md).)*

---

## 1. System Architecture at a Glance (`v3.0.0`)

```mermaid
flowchart TD
    subgraph IN["1. Input Layer (Ingestion · Read-Only Source Preservation)"]
        I1["000.Inbox (Temporary Buffer for Web Research, Digests & Notes · 0 Resident Files, Flat)"]
        I2["400.Archive (410.Library · 420.Visuals · 470.Finals · 480.Publish · 490.logs · Copy-Only Archive)"]
    end

    subgraph RAW_WIKI["2. 940.llm-wiki Two-Layer Knowledge Engine (Lossless Isolation + Ontology Compilation)"]
        R1["941.raw (Lossless Original Markdown Quarantine Vault)<br/>PMEST v2 Filenames · Canonical YAML · Auto 10-Char Immutable file_id"]
        R2["942.wiki (Domain Outlink Wiki Hubs & 6 Ontology Axes)<br/>Compiled by llm-wiki.engine.py · Status Recorded in 949.logs"]
    end

    subgraph AI_ENGINE["3. Zero-Cost Local Turbo Hybrid RAG + 3-Model CoT Decision Layer ($0 Cloud Tokens)"]
        A1["Turbo Hybrid (bm25s mmap + SciPy CSR Hub-Damped PPR + 3-Way RRF) + Harrier-OSS-v1-0.6B (1024d) + LanceDB + Jina-Reranker"]
        A2["3-Model CoT Wiki Manager: Qwen3.8-4B -> ImaJev-2B (ThinkBooster/CePO) -> Spark-X2.6-1.7B (Pi-Wiki)"]
        A3["OpenDecider-small (:8000 · P>=0.85 Direct Code Path) & Read-Only Wiki Jail (:18793 · sys.addaudithook)"]
    end

    subgraph OSK_KERNEL["4. 4-Language Polyglot OSK Kernel, 47+ Harness & 5-Layer Git Security Gate (910.codey)"]
        K1["Rust 912-002.rs (vault-rs 4-crate · Coarse-FFI 21.9x-38.6x · Instant Rollback via VAULT_NO_RUST=1)"]
        K2["Go 912-003.go (vault-hub :17940 · ~4MB heap · <2ms Cache & Daemon RAM Watchdog) + Mission Control (:17945)"]
        K3["Python 912-001.py (incl. gscan 5-Layer Git Pre-Push Gate) + Node ESM 912-004.mjs + folder-resolver.py (100% O(1))"]
        K4["911.test 10-Layer tcheck + 13-Rail Blunder Guard (PreToolUse Hook + Rail 9 Anti-Bypass) + sentinel.py"]
    end

    subgraph CLI_PROMPT["5. 6-Panel Multi-CLI Orchestration & 8-Tier Single Skill Root (920.prompt)"]
        C1["921-800.ruskill 15-Part Constitution > 921-500.utrskill Umbrella Control Plane > 921-000..400 Sub-Skills"]
        C2["921-300.corskill Unified Blunder SSOT (*-blunders.md · 768d NPZ Recall)"]
        C3["6-Role Multi-CLI (Leader · Builder · Worker · Drone · Minion · Peon) + Alt+M Live Steer"]
    end

    subgraph LIVE_SURFACE["6. 500.Hub Bento UI · 200.Docket 3-Stage Work Pipeline · Loosely Coupled Publishing"]
        S1["500.Hub/ Flat 5 Portals (vault-site-hub Warm Obsidian Bento + Blank-Page Guard + WeatherNext 3)"]
        S2["200.Docket/220.Work (221.Mats -> 222.Drafts -> 223.Deliverables) + Zero-Lag Hard-Fork Plugins"]
        S3["400.Archive/480.Publish (481.Deliverables Single Canonical Copy + 482.Github Public Staging)"]
    end

    IN --> R1
    R1 --> R2
    R2 <--> AI_ENGINE
    OSK_KERNEL <--> R1
    OSK_KERNEL <--> AI_ENGINE
    CLI_PROMPT <--> OSK_KERNEL
    AI_ENGINE <--> LIVE_SURFACE
    OSK_KERNEL <--> LIVE_SURFACE
    CLI_PROMPT --> S3
```

---

## 2. Architecture Evolution & Path Consolidation History (`v1.0.0 → v2.0.x → v3.0.0`)

Evolving from `v1.0.0` through `v2.0.x` to **`v3.0.0` (2026-12-18)**, the vault hierarchy was distilled into an intuitive, zero-overlap universal PKM taxonomy backed by automated pre-push security (`gscan`) and Turbo Hybrid retrieval. Every **retired path** below is guarded by `scripts/audit_public_release.py` and `blunder-guard.py` Rail 2.

| Evolution Axis | Legacy `v1/v2` Path (Retired) | **`v3.0.0` Canonical Path / New Architecture (2026-12-18)** | Architectural Rationale & Impact |
|:---|:---|:---|:---|
| **① Knowledge Atlas & Pure Academic Gate** | `100.vault/` (`120.humanity`, `140.nonacademic` 4 zones, `150.occupation`, `160.calendar`) | **`100.Atlas/`** (`110.Science` [46 leaves], `120.Humanities`, `130.Protoscience`, `140.Unproven` [2 zones], `150.Practice` [`151.Expertise`..`154.Peers`]) | Strictly separates pure academic disciplines (`110`–`120`) from applied skills (`150.Practice`) and unverified claims (`140.Unproven`); merged `160.calendar` into `200.Docket/230.Timeline` |
| **② 3-Stage Work Pipeline (`200.Docket`)** | `200.plan/220.tasks/221.workpaper/` | **`200.Docket/220.Work/`** (**`221.Mats` → `222.Drafts` → `223.Deliverables`**) + `210.Routine` + `230.Timeline` | Eliminates confusion between reference materials (`221.Mats`), active WIP (`222.Drafts`, surface-exempt), and completed work (`223.Deliverables`) |
| **③ Focus & Lounge (`300.Field`) + Clean Archive (`400.Archive`)** | `300.areas/` · `400.resource/` (`410.documents`, `420.source`, `430.assets`, `480.outbox`, `490.log`) | **`300.Field/`** (`310.Focus`, `320.Lounge`) · **`400.Archive/`** (`410.Library`, `420.Visuals`, `470.Finals`, `480.Publish`, `490.logs`) | Clean single-responsibility archive separating crawled corpus (`411.Crawls`), visuals (`420.Visuals`), immutable submissions (`470.Finals`), and publishing (`480.Publish`) |
| **④ Umbrella Control Plane · `gscan` 5-Layer Security · Turbo Hybrid** | 6-tier `921.skill/` (`921-700.ruskill`) · file-only PII scan · basic BM25 | **8-tier `921.skill/` (`921-500.utrskill` + `921-800.ruskill`)** · **`gscan` (`Gitleaks` + `TruffleHog` + `noreply` lock + Rail 9)** · **Turbo Hybrid (`bm25s`+PPR+RRF)** · **Mission Control (`:17945`)** | Zero email/secret leak guarantee across every Git push, sub-50ms CPU lexical retrieval, and unified multi-theme observability |
| **⑤ Top-Level Bento Portal (`500.Hub`)** | `900.maintenance/950.UI/` → `500.hub/` | **`500.Hub/`** (5 flat English portals + Blank-Page Root Guard `R-VSH-BLANK-GUARD-01`) | Case-insensitive portal matching + `:has(.vsh-portal-block .vsh-root)` CSS scoping eliminates blank-page rendering regressions |

---

## 3. Standard Vault Directory Tree & Domain Encyclopedia (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)

> **[Core Design Philosophy (Open-Source LLM-Wiki Standard v3.0.0)]**
> 1. **Fixed 3-Digit Numeric Prefixes + PascalCase Parent / Lowercase Leaf Policy (`R-FOLDER-PARENT-NUM-03`)**: Every domain and category folder uses a 3-digit prefix (`000`–`500`, `900`) with PascalCase parent categories (`100.Atlas`, `220.Work`) and lowercase numbered leaves (`111-001.astro`, `912-001.py`) & `logs` (`490.logs`, `919.logs`). Kernel base dirs (`910.codey`, `920.prompt`, `930.agent`, `940.llm-wiki`) stay lowercase on disk for cross-platform Linux/macOS upgrade safety.
> 2. **Physical Separation of Surface Views vs. Raw Content**: Surface folders (`000.Inbox`–`400.Archive`) hold only **folder notes (`{folder}.md`), auto-generated maps (`,.map.*`), database views (`,.base.*`), and `AGENTS.md`**. Regular Markdown (`.md`) notes route into **`900.maintenance/940.llm-wiki/941.raw/<original-path>/`** (`222.Drafts/`, `411.Crawls/`, `482.Github/`, and `500.Hub/` are exempt).
> 3. **Per-Folder `AGENTS.md` Lazy Load Map & Permanent Folder `file_id`**: Root constitutions stay minimal while domain specifics lazy-load from L1 `AGENTS.md` files, and code resolves immutable folder `file_id`s in O(1) via `folder-resolver.py` + `vault-profile.json`.

### 3.1. Master Vault Directory Tree (`v3.0.0`)

```text
my-vault/ (<VAULT_ROOT> — Obsidian Autonomous LLM-Wiki OS v3.0.0)
├─ VERSION / CHANGELOG.md / LICENSE / README.md / README.ko.md  ← [Public blueprint metadata, changelog, EN/KO READMEs]
├─ AGENTS.md / CLAUDE.md / GEMINI.md             ← [Global Constitution] Shared multi-CLI protocol & L1 Load Map router ("Rule Rehabilitation")
├─ .agents/                                      ← [CLI Plugins, Skills & Native Hook Mirror Hub]
│  ├─ AGENTS.md                                  ← .agents CLI skill & hook loading contract
│  ├─ hooks.json                                 ← Native PreToolUse/PostToolUse hook blueprint (13-Rail · Rail 9 Git Anti-Bypass · model routing)
│  ├─ agents/                                    ← Subagent definitions (leader, builder, worker, drone, search, grep, audit)
│  ├─ plugins/decider-fork-harness/              ← 4-Stage OpenDecider Fork Layer (sharp P>=0.85 direct code vs. split session fork)
│  └─ skills/                                    ← 7 universal CLI skills (agent-desktop, bases, browser-automation, canvas.json, loop, markdown, test-code-inspector)
├─ .cursor/ & .obsidian/                         ← [IDE Rule/Hook Mirror & 3-Tier Hard-Fork Obsidian Plugin Ecosystem]
├─ docs/                                         ← [8 Deep-Dive Architecture, Repatch, Personal RSI & v3 Security Specifications: 01–08 (06–08 EN+KO)]
├─ scripts/                                      ← [Non-Destructive Existing-Vault Repatch CLI (`repatch_existing_vault.py`) & 5-Layer Audit Gate]
├─ packages/                                     ← [4 Ready-to-Use Starter & Plugin Packages]
│  ├─ homepage-hub/                              ← 500.Hub Warm Obsidian Bento CSS + layout schema + free WeatherNext 3 client
│  ├─ ai-stack/                                  ← Local 3-Model CoT · Turbo Hybrid RAG · LanceDB · OpenDecider · 10-Layer tcheck · 6-role CLI packaging
│  ├─ spe-chan-obsidian-plugin/                  ← Spe-chan Read-Only Wiki Chat Obsidian plugin (Harrier 1024d + Jina + 3-Model CoT)
│  └─ obsidian-plugins/                          ← 11 universal zero-telemetry practical Obsidian plugins catalog (Tier 1 GPU-free)
│
├─ 000.Inbox/                                    ← [Temporary Intake] Unsorted research & quick notes (0 resident files · Flat · 000.Inbox/AGENTS.md)
│
├─ 100.Atlas/                                    ← [Permanent Knowledge Atlas] Pure Academic (110–120) · Proto (130) · Unproven (140) · Practice (150)
│  ├─ 110.Science/                               ← PMEST v2 46 canonical academic leaves (ASCII-sorted English abbreviations)
│  │  ├─ 111.Natural-science/                    ← 5 Natural Science leaves (111-001.astro .. 111-005.phys)
│  │  ├─ 112.Formal-science/                     ← 9 Formal Science leaves (112-001.cs .. 112-009.syst)
│  │  ├─ 113.Applied-science/                    ← 13 Applied Science leaves (113-001.actuar .. 113-013.mil)
│  │  └─ 114.Social-science/                     ← 19 Social Science leaves (114-001.anthro .. 114-019.socwk)
│  ├─ 120.Humanities/                            ← Humanities (121.Arts / 122.Thought)
│  ├─ 130.Protoscience/ & 140.Unproven/          ← Protoscience & 2-zone quarantine (141.Pseudo · 142.Myths)
│  └─ 150.Practice/                              ← Applied skills & living (151.Expertise/{151-001..004}, 152.Career, 153.Living, 154.Peers)
│
├─ 200.Docket/                                   ← [Routines, 3-Stage Work Pipeline & Timelines] (200.Docket/AGENTS.md)
│  ├─ 210.Routine/                               ← Automated routines (211.Rest, 212.Upkeep, 213.Health)
│  ├─ 220.Work/                                  ← 3-Stage Work Pipeline (221.Mats -> 222.Drafts [surface-exempt] -> 223.Deliverables)
│  └─ 230.Timeline/                              ← Daily retrospectives, calendars & chronological timelines
│
├─ 300.Field/                                    ← [Long-Term Focus & Curated Lounge] (300.Field/AGENTS.md)
│  ├─ 310.Focus/                                 ← Long-term focus areas (311.Projects, 312.Writing, 313.Creative)
│  └─ 320.Lounge/                                ← Curated interests & practice (321.Media, 322.Culture, 323.Hobbies, 324.Practice)
│
├─ 400.Archive/                                  ← [Immutable Archive, Visuals, Finals & Publishing] (400.Archive/AGENTS.md)
│  ├─ 410.Library/                               ← Reference corpus & records (411.Crawls [surface-exempt], 412.Records, 413.Certificates)
│  ├─ 420.Visuals/                               ← Visual & UI assets (421.Captures, 422.Ui-assets, 423.Gallery)
│  ├─ 470.Finals/                                ← Immutable completed submissions (471.Submissions)
│  ├─ 480.Publish/                               ← [Unified Outbound Publishing Hub] (400.Archive/480.Publish/AGENTS.md)
│  │  ├─ 481.Deliverables/                       ← Single canonical external deliverables
│  │  └─ 482.Github/                             ← Public GitHub architecture & blueprint release staging (exempt from 941.raw)
│  └─ 490.logs/                                  ← Unified file-activity audit log for the 400 domain
│
├─ 500.Hub/                                      ← [Top-Level UI Bento Multi-Homepage Hub] 5 flat English portals (no subfolders/digits · 941.raw exempt)
│  ├─ AGENTS.md                                  ← 500.Hub portal governance contract
│  └─ home.md / today.md / projects.md / spaces.md / knowledge.md
│
└─ 900.maintenance/                              ← [OSK Autonomous Operating System Kernel] (900.maintenance/AGENTS.md · Detailed in §4)
   ├─ 910.codey/                                 ← 911.test (10-Layer tcheck) · 912.vein (12 polyglot veins + gscan) · 913.shell · 914.data (+ mobile-plugins/) · 915.code-harness (47+ modules) · 916.tools · 919.logs
   ├─ 920.prompt/                                ← 921.skill (8-tier SSOT: 921-500.utrskill Umbrella + 921-800.ruskill 15-Part Constitution + 921-300.corskill Blunder SSOT) · 922.baking · 928.custom
   ├─ 930.agent/                                 ← 931.session (6-role shared state) · 932.tasks · 939.logs (immutable audit log)
   └─ 940.llm-wiki/                              ← 941.raw (lossless raw notes) · 942.wiki (4 ontology hubs + Turbo Hybrid RAG) · 949.logs
```

---

### 3.2. Top-Level Domain Capabilities & Dedicated Tool Mapping (`000.Inbox` ~ `500.Hub`)

| Domain / Subfolder | Core Role & Operating Rules | Dedicated Tools & CLI Shortcuts |
|:---|:---|:---|
| **`000.Inbox/`**<br/>Temporary Intake | • Flat landing buffer for web crawlers, digests, and quick notes<br/>• `0` resident files invariant: routed automatically to `941.raw` or `410.Library/411.Crawls` upon classification | • `,.code-harness.raw-guard.py` (continuous watch & routing)<br/>• `hclassify "<title>" --body "..."` (auto domain & tag classification) |
| **`100.Atlas/110.Science/`**<br/>46 Canonical Academic Leaves | • Fixed **46 standard academic leaves** across Natural (5), Formal (9), Applied (13), and Social (19) Sciences<br/>• Enforces **Pure Academic Worthiness Gate** (`110`–`120` academic-only; practical/career notes route to `150.Practice`) | • `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`)<br/>• `912-005.yaml/,.yaml.stem-leaf.yaml`<br/>• `truskill` (Rust Coarse-FFI 15-part constitution audit) |
| **`100.Atlas/150.Practice/`**<br/>Applied Skills & Living | • `151.Expertise` (engineering, CLI, Obsidian, research), `152.Career`, `153.Living`, `154.Peers` | • `houtlink <file> --apply` (automatic outlink healing)<br/>• `tid <file_id>` / `vhub query "/id?q=..."` (`<2ms`) |
| **`200.Docket/`**<br/>Routines, 3-Stage Work & Timelines | • `210.Routine`: rest, upkeep, and health routines<br/>• **`220.Work` (3-Stage Pipeline)**: `221.Mats` (source materials) → **`222.Drafts`** (active WIP, surface-exempt) → `223.Deliverables` (completed outputs)<br/>• `230.Timeline`: daily retrospectives, calendars, and chronological logs | • `,.py.workpaper.modularizer.py` (modular drafting)<br/>• `,.py.canvas.lean-math-decomposer.py` (atomic math decomposer)<br/>• `tskeleton` / `tslice` / `tsha` |
| **`300.Field/`**<br/>Long-Term Focus & Curated Lounge | • `310.Focus`: deep projects (`311.Projects`), long-form writing (`312.Writing`), creative work (`313.Creative`)<br/>• `320.Lounge`: curated reusable media (`321`), culture (`322`), hobbies (`323`), and practice (`324`) | • `912-008.json/,.json.entity-canonical-dict.json`<br/>• `,.code-harness.raw-guard.py` (automatic surface/raw separation) |
| **`400.Archive/`**<br/>Immutable Library, Visuals & Publishing | • **`410.Library`**: crawled corpus (`411.Crawls`, surface-exempt), records (`412`), certificates (`413`) — **Copy-Only** immutability<br/>• **`420.Visuals`** (`421.Captures`, `422.Ui-assets`, `423.Gallery`) & **`470.Finals`** (`471.Submissions`)<br/>• **`480.Publish`**: verified external deliverables (`481.Deliverables/`) & public release staging (`482.Github/`, exempt from `941.raw`) | • `,.py.git.pre-push-guard.py` (`gscan` 5-layer pre-push security gate)<br/>• `,.py.outbox.map-sync.py` (publishing map sync)<br/>• `tsha <file>` (one-line SHA12 · UTF-8 · line-count proof) |
| **`500.Hub/`**<br/>Top-Level Bento Multi-Homepage | • **5 flat English portals** (`home`, `today`, `projects`, `spaces`, `knowledge` — no subfolders/digits, exempt from `941.raw`)<br/>• `vault-site-hub` renders Warm Obsidian Bento UI + Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`) + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) | • `,.py.home.sync-dashboard.py` (KPI synchronization)<br/>• `packages/homepage-hub/` (ready-to-use starter kit) |
| **`<EXTERNAL_PRIVATE_VAULT>/`**<br/>External Isolated Security Vault | • Financial records, SSH keys, recovery codes, and personal `~/.config/git/` PII rules live strictly outside the main vault — zero exposure to Git, cloud sync, or AI hooks | • OS ACL lockdown (`icacls` / `chmod 700`)<br/>• `gscan` external `%USERPROFILE%\.config\git\` isolation |

---

### 3.3. Hidden Root System Folders (`.agents` · `.cursor` · `.obsidian`) & Global Constitution Lazy Loading ("Rule Rehabilitation")

> **[⚡ Why "Rule Rehabilitation" Matters]**
> Stuffing thousands of lines of domain rules into one monolithic prompt file causes **Context Rot** before a single task even starts.
> This architecture solves it in three layers: **① root constitutions hold only universal safety invariants and a 9-domain `Load Map`**, **② domain specifics live in per-domain L1 `AGENTS.md` files loaded on demand**, and **③ `921.skill` serves as the single source of truth synced to every CLI mirror and physically enforced at runtime by native `PreToolUse` hooks (`.agents/hooks.json`)**.

| Layer | File Paths | Core Contents & Runtime Enforcement | Verification & Sync Tools |
|:---|:---|:---|:---|
| **Root Global Constitutions**<br/>(Always auto-loaded) | `AGENTS.md` (Codex / Shared)<br/>`CLAUDE.md` (Claude Code)<br/>`GEMINI.md` (Gemini / CLI) | • GUARDIAN no-delete invariant, `UTF-8 no BOM + LF`, 4-language polyglot + `folder-resolver.py`, 15-Part Molecular Constitution, 10-Layer `tcheck`, 13-Rail Blunder Guard & `921-300.corskill` unified blunder SSOT, plus the concise 9-domain `Load Map` | • `,.py.sync.cli.py sync`<br/>• `,.py.vault.agents-map.py` (`tagents`, `exit 0`) |
| **Per-Domain L1 Constitutions**<br/>(Loaded only when working in that domain) | `000.Inbox/AGENTS.md` · `100.Atlas/AGENTS.md`<br/>`200.Docket/AGENTS.md` · `300.Field/AGENTS.md`<br/>`400.Archive/AGENTS.md` · `400.Archive/480.Publish/AGENTS.md`<br/>**`500.Hub/AGENTS.md`** · `900.maintenance/AGENTS.md` · `.agents/AGENTS.md` | • Lazily loads **only the single L1 `AGENTS.md`** relevant to the active task, slashing initial context token overhead by **90%+** | • `,.py.maintenance.autonomous-loop.py` |
| **`.agents/` Hooks & 4-Stage Fork Harness** | `.agents/hooks.json`<br/>`.agents/skills/` (7 skills incl. `agent-desktop`)<br/>`.agents/plugins/decider-fork-harness/` | • **Native `PreToolUse` / `PostToolUse`**: 13-Rail `blunder-guard.py`, subagent model-routing enforcement (`enforce-hydrogen.py`), `intent.constraint-gate.py`<br/>• **4-Stage OpenDecider**: Stage 1 (`:8000` probability $p$) → Stage 2 (`sharp` $p \ge 0.85$ direct code execution vs. `split` session fork) → Stage 3 (`search`/`grep`/`audit` 3-way parallel swarm + Git worktree) → Stage 4 (`Advisor · on call`) | • `blunder-guard.py --verify-chain` (SHA-256 audit chain) |

---

### 3.4. Standard Taxonomy Reference (`110.Science` 46 Academic Leaves · `140.Unproven` · `220.Work` ↔ `480.Publish`)

#### 3.4.1. `100.Atlas/110.Science/` — Complete Table of `46` Canonical PMEST v2 Academic Leaves

| Upper Academic Branch (PMEST `P`) | Leaf Count | Canonical Leaf Folders (`{parent}-{seq}.{abbr}` : Discipline) |
|:---|---:|:---|
| **`111.Natural-science/`**<br/>Natural Sciences (`,n_sci`) · `n_sci/<abbr>` | **`5`** | `111-001.astro` (Astronomy) · `111-002.biol` (Biology) · `111-003.chem` (Chemistry) · `111-004.earth` (Earth Science) · `111-005.phys` (Physics) |
| **`112.Formal-science/`**<br/>Formal Sciences (`,f_sci`) · `f_sci/<abbr>` | **`9`** | `112-001.cs` (Computer Science) · `112-002.dec` (Decision Theory) · `112-003.dsci` (Data Science) · `112-004.gt` (Game Theory) · `112-005.info` (Information Theory) · `112-006.logic` (Logic) · `112-007.math` (Mathematics) · `112-008.stat` (Statistics) · `112-009.syst` (Systems Science) |
| **`113.Applied-science/`**<br/>Applied Sciences (`,a_sci`) · `a_sci/<abbr>` | **`13`** | `113-001.actuar` (Actuarial Science) · `113-002.agri` (Agriculture) · `113-003.arch` (Architecture) · `113-004.dent` (Dentistry) · `113-005.eng` (Engineering) · `113-006.envsci` (Environmental Science) · `113-007.ergon` (Ergonomics) · `113-008.foodsci` (Food Science) · `113-009.forens` (Forensic Science) · `113-010.hsci` (Health Sciences) · `113-011.lis` (Library & Information Science) · `113-012.med` (Medicine) · `113-013.mil` (Military Science) |
| **`114.Social-science/`**<br/>Social Sciences (`,s_sci`) · `s_sci/<abbr>` | **`19`** | `114-001.anthro` (Anthropology) · `114-002.archaeo` (Archaeology) · `114-003.busadm` (Public Administration) · `114-004.comm` (Communication Studies) · `114-005.crim` (Criminology) · `114-006.cultst` (Cultural Studies) · `114-007.demo` (Demography) · `114-008.devst` (Development Studies) · `114-009.econ` (Economics) · `114-010.edsci` (Education Science) · `114-011.geog` (Human Geography) · `114-012.hist` (History) · `114-013.juris` (Jurisprudence / Law) · `114-014.ling` (Linguistics) · `114-015.mgmt` (Management) · `114-016.polisci` (Political Science) · `114-017.psych` (Psychology) · `114-018.soc` (Sociology) · `114-019.socwk` (Social Work) |

#### 3.4.2. `140.Unproven/` Quarantine · `220.Work/` 3-Stage Pipeline · `400.Archive/` Publishing Boundary

| Category | Directory Path & Substructure | Data Integrity & Operating Invariants |
|:---|:---|:---|
| **Unproven Quarantine**<br/>(`100.Atlas/140.Unproven/`) | `141.Pseudo/` · `142.Myths/` | Physically isolates unverified or non-scientific claims so AI reasoning and RAG retrieval over `110.Science` and `120.Humanities` remain uncontaminated |
| **3-Stage Work Pipeline**<br/>(`200.Docket/220.Work/`) | `221.Mats/` (immutable source materials) → `222.Drafts/` (active WIP, surface-exempt) → `223.Deliverables/` (completed outputs) | Clean directional lifecycle from source material to draft to verified deliverable |
| **Immutable Archive & Publishing**<br/>(`400.Archive/`) | • **`410.Library/`**: `411.Crawls/` (surface-exempt), `412.Records/`, `413.Certificates/`<br/>• **`420.Visuals/`** & **`470.Finals/`** (`471.Submissions/`)<br/>• **`480.Publish/`**: `481.Deliverables/` & `482.Github/` (exempt from `941.raw`) | Originals stay untouched while verified external deliverables and public releases pass through `480.Publish/` and `gscan` (`Gitleaks` + `TruffleHog` + `audit_public_release.py`) |

---

## 4. `900.maintenance` Core 4 Subsystems (`910` ~ `940`) · Local AI OSK Kernel · Rust/Go Polyglot · Multi-Agent CLI Spec

> **[💡 `900.maintenance` = OSK (Obsidian Space Kernel)]**
> With the UI hub promoted to top-level `500.hub/`, `900.maintenance/` is distilled into a pure operating-system kernel of **4 tightly scoped subsystems**: **polyglot code & harness (`910.codey`), 15-part constitution, skills & unified blunders (`920.prompt`), 6-role multi-CLI collaboration (`930.agent`), and the two-layer LLM-Wiki knowledge engine (`940.llm-wiki`)**.

### 4.1. `910.codey/` — 4-Language Polyglot 12 Veins · 10-Layer `tcheck` · 47-Module Code Harness · OSK

| Subfolder | Architectural Role | Core Files, Engines & Tools |
|:---|:---|:---|
| **`911.test/`**<br/>10-Layer Code Inspection & Staging Hub | • Isolated staging ground to verify new or modified scripts before promotion into `912.vein/` (`R-VEIN-01`)<br/>• **10-Layer `tcheck`**: runs `ast`/`encoding`/`ruff`/`pyflakes`/`mypy`/`bandit`/`vulture`/`pytest`/`R-PY-01..24`/`radon` (CC/MI)/`hypothesis` (path fuzzing) before 4-language auto-promotion | • `tcheck <file> [--autofix] [--promote]`<br/>• `912-001.py/,.py.test.protocol-gate.py`<br/>• `.ruff.toml` · `,.test.status.md` (`CLAIM`/`COORD` shared board) |
| **`912.vein/` (`912-001` ~ `912-012`)**<br/>12 Polyglot Code & Data Veins | • **`912-001.py/`**: Python orchestration, AI/ML/ONNX/LanceDB glue, 12-Test Shadow Diff Oracle, instant `VAULT_NO_RUST=1` fallback<br/>• **`912-002.rs/`**: **Rust 4-crate workspace** (`vault-core`/`vault-audit`/`vault-cli`/`vault-accel` PyO3 Coarse-FFI delivering **`21.9x–38.6x` speedup**, external `%TEMP%\vault-rs-target` enforced)<br/>• **`912-003.go/`**: **Zero-dependency Go control plane** (`vault-hub.exe` on `127.0.0.1:17940`, ~4MB heap, `<2ms` cache queries & `/daemons` RAM watchdog)<br/>• **`912-004.mjs/`**: Node.js ESM plugin regression tests & 34KB mobile builds<br/>• **`912-005.yaml/` ~ `912-012.csv/`**: YAML frames (`stem-leaf.yaml`), prompt fragments, HTML, JSON (**permanent folder `file_id` map** & canonical entity dictionary), Bases, RAG bundles, 768d NPZ, CSV | • `tpoly build-all --prune-debug` (unified Rust+Go build & cleanup)<br/>• `vhub query /health` · `vhub daemons`<br/>• `truskill` · `tfastgrep`<br/>• `,.py.workpaper.modularizer.py` (9-Kind)<br/>• `,.py.canvas.lean-math-decomposer.py` (4-engine atomic math decomposer)<br/>• `,.py.rename.guardian.py` (SHA-256 rollback batch rename) |
| **`913.shell/`**<br/>Windowless Launchers & Schedulers | • Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` invisible wrappers (and POSIX `sh`) guaranteeing **`0` console window flashes** | • `913-001.bat/` ~ `913-006.icon/` |
| **`914.data/`**<br/>Local Models · LanceDB · 34KB Mobile Plugins | • `914-009.onnx/`: `Harrier-OSS-v1-0.6B` (1024d) · `Jina-Reranker-v3.5` ONNX weights<br/>• `914-010.lance/`: `llm_wiki.lance`, `skills_compact.lance`, `selective_docs.lance` hybrid vector DBs<br/>• **`mobile-plugins/`**: Android WebView-ready **34KB native split mobile plugin** (`R-MOBILE-PLUGIN-OVERLAY-01` protected) | • `,.py.embedding.auto-sync.py` (30-min incremental sync + `:18793/reload`)<br/>• `,.mjs.mobile-plugins.build-and-test.mjs` |
| **`915.code-harness/`**<br/>**`47`-Module Autonomous Defense & Control Center** | • **`control-tower.py`** (47th module): 5-axis central control plane across all 4 languages<br/>• **`folder-resolver.py`**: **`100%` O(1)** permanent folder `file_id` resolution (`~1.6µs/call`, `0` hardcoded path literals)<br/>• **`sentinel.py` + `blunder-guard.py`**: **13-Rail** live firewall + `COMPLIANCE_BLOCKED` enforcement if dual `921-300.corskill` + `921.skill` capture is skipped<br/>• `raw-guard.py`, `safety-governor.py` (+ `.shadow.py`), `yaml.py` (`gen_vault_note_from_title()`), `file-tracker.py`, `outlink-healer.py`, `preop-backup.py`, and 38 more modules (full catalog: [`docs/01`](docs/01-baseline-system-configuration.md)) | • `,.code-harness.control-tower.py`<br/>• `,.code-harness.folder-resolver.py`<br/>• `,.code-harness.sentinel.py`<br/>• `,.code-harness.safety-governor.py` |
| **`919.logs/`**<br/>Audit, Penalty & Execution Logs | • Daemon logs, `tcheck` reports, `autonomous-loop` traces, SHA-256 hash-chained audit logs, and compliance penalty ledger (excluded via `.gitignore`) | • `,.json.cli-punishment-ledger.json` |

---

### 4.2. `920.prompt/` — 8-Tier Single Skill Root (`921-500.utrskill` Umbrella · `921-800.ruskill` 15-Part Constitution · `921-300.corskill` Blunder SSOT)

Instead of a single bloated prompt, knowledge is split into **8 role-specific skill folders**. Authority flows from **`921-800.ruskill` (15-Part Molecular Constitution)** → **`921-500.utrskill` (Umbrella Control Plane)** → root/CLI instructions → task & command sub-skills (`921-000`–`921-400`).

| Subfolder | Filename Prefix | Role in `v3.0.0` Architecture |
|:---|:---|:---|
| **`921-000.cskill/`** | `,.cskill.*` | **Tool Protocol Skills**: execution manuals linked 1:1 to `912.vein/` scripts via `code_id` (auto-generated via AST parsing on `tcheck --promote`) |
| **`921-100.txskill/`** | `,.txskill.*` | **Text & Plugin Skills**: Markdown authoring formats, folder note specs, and Obsidian plugin control protocols |
| **`921-200.taskill/`** | `,.taskill.*` | **Task & Domain Skills**: browser automation, document pipelines, plugin history, public-repo sanitization (`git.public-repo-sanitize`), and operational playbooks |
| **`921-300.corskill/`** | `,.corskill.*` | **Core & Unified Blunder SSOT**: GUARDIAN principles, engineering know-how playbooks, and **per-CLI unified mistake & recurrence-prevention ledgers (`*-blunders.md`)** |
| **`921-400.wfskill/`** | `,.wfskill.*` | **Workflow Skills**: multi-step operational runbooks chaining multiple tools (`audit.ruskill-and-py-tools`, `rename`, etc.) |
| **`921-500.utrskill/`** | `,.utrskill.*` | **Umbrella Control Plane (`v3.0.0` NEW)**: top-level domain umbrella skills binding each Mission Control theme 1:1 to its operational playbooks and invariants |
| **`921-800.ruskill/`** | `,.ruskill.constitution.00..14` | **15-Part Molecular Constitution (SSOT)**: Master Index (`00-index`) + Parts 01–14 consolidating 124 legacy rules with 100% lossless content and O(1) wikilink backward compatibility via `aliases` |
| **`921-900.logs/` & `922.baking/` & `928.custom/`** | `,.baking.*` / `,.custom.*` | Skill audit logs, session-entry composite prompts (`hroute` routing), and per-CLI custom system prompt mirrors |

---

### 4.3. `930.agent/` — 6-Role Multi-CLI Live Collaboration · `Alt+M` Live Steer · Immutable Audit Logs

| Subfolder | Core Functionality & Mechanics | Key Files & Protocols |
|:---|:---|:---|
| **`931.session/931-001.multi-cli/`** | • Shares lightweight output snapshots across **6-role panels (`Leader`, `Builder`, `Worker`, `Drone`, `Minion`, `Peon`)**<br/>• **`Alt+M` live steer**: injects live course corrections into active panes (payloads `>350` chars or multiline non-ASCII spill cleanly to `dispatch/,.steer.*.md` with a short pointer — `0` ConPTY drops)<br/>• Native `PreToolUse` hooks (`.agents/hooks.json`) enforce the 13-Rail guard and subagent model routing at runtime | • `,.session.share.md` (cross-panel summary index — always read first)<br/>• `,.session.share.<role>.md`<br/>• `packages/ai-stack/templates/cli-roles.yaml` |
| **`932.tasks/932-001.multi-cli/`** | • Multi-agent task assignment board and machine-verified completion log (`## Auto log` auto-appended by harness; strict `CLAIM`/`COORD` write boundaries) | • `,.tasks.board.md` |
| **`939.logs/`** | • Append-only immutable blackbox preserving full CLI session transcripts and audit snapshots | • `,.log.<cli>.<timestamp>.md` |

---

### 4.4. `940.llm-wiki/` — Two-Layer Knowledge Engine (`941.raw` · `942.wiki`) & Local 3-Model CoT Wiki Manager

| Subfolder | Core Functionality & Automation | Dedicated Tools & Local AI Stack |
|:---|:---|:---|
| **`941.raw/`**<br/>Lossless Original Markdown Quarantine | • Lossless canonical home for all regular Markdown (`.md`) notes across `000.Inbox`–`400.Archive` (`222.Drafts`, `411.Crawls`, `500.Hub`, and `482.Github` exempt)<br/>• Maintains per-domain inventory manifests (`,.raw.folders-overview.md`, `,.raw.list.<domain>.md`) with zero wikilink pollution | • `,.code-harness.raw-guard.py` (real-time relocation & `,.map.*`/`,.base.*` sync)<br/>• `gen_vault_note_from_title()` (one-click canonical note generator) |
| **`942.wiki/`**<br/>Outlink Wiki Hubs & Turbo Hybrid RAG | • **`942-100.overview/`**: global wiki overview, graph, lint, and synthesis hubs<br/>• **`942-200.entities/`**: auto-classified wikis across 6 PMEST ontology axes (`personality`, `space`, `target`, `matter`, `energy`, `concepts`, `code-ontology`)<br/>• **`942-300.sources/`**: external source mapping hub for `400.Archive`<br/>• **`942-400.refinery/`**: refined outlink hubs per top-level domain | • **Turbo Hybrid Retrieval (`v3.0.0`)**: `bm25s` mmap + SciPy CSR Hub-Damped PPR + 3-Way RRF (`VAULT_NO_TURBO_HYBRID=1` rollback)<br/>• **Local 3-Model CoT Wiki Manager ($0 cloud tokens)**: `Qwen3.8-4B` → `ImaJev-2B` → `Spark-X2.6-1.7B` + **`Harrier-OSS-v1-0.6B` (1024d) + `LanceDB` + `Jina-Reranker-v3.5` + `OpenDecider-small`**<br/>• `twiki "<query>" --top 6` · `tgrep "<query>" --top 6` |
| **`949.logs/`** | • Records LLM-Wiki compiler build status, latency, and token-savings telemetry | • `,.py.llm-wiki.engine.py status` |

#### Spe-chan AI OSK 4-Step Empirical Benchmarks & Instant 1-Second Rollback Switches

Stress-tested on a live large-scale Windows NTFS vault, these **OSK 4-Step optimizations** power local hybrid retrieval and normative staleness checks. Every layer supports **1-second instant rollback** via a single environment variable.

| OSK Step | Core Optimization Mechanism | Measured Benchmark (Windows NTFS) | 1-Second Rollback Env Var |
|:---:|:---|:---|:---|
| **Step 1** | Windows NTFS SQLite WAL concurrency tuning | **`14,034` concurrent reads, `0` errors** (`0.00%` lock contention) | Default SQLite WAL enabled |
| **Step 2** | External `%LOCALAPPDATA%` SQLite BM25 sidecar index | Cold query **`1.11–3.52 ms`** (**`25×` speedup**) · Single-file incremental update **`8.39 ms`** | `VAULT_NO_LEXICAL_SQLITE=1` |
| **Step 3** | OSK Fusion + empirically calibrated `Harrier-OSS-v1-0.6B` cosine floor (`0.624`) | **`Hit@1` `20→22/30`** · **`MRR` `0.7242→0.7589`** (`+0.0347`) · Negative Control abstention **`10/10`** (`100%` hallucination block) | `VAULT_NO_OSK_FUSION=1` |
| **Step 4** | SHA-256 normative staleness tracker (`recheck-tracker`) | Immediately flags stale dependent docs when constitution, skills, or code change (**`1,434`** normative edges tracked, **`0` false positives**) | `VAULT_NO_STALENESS_LINT=1` |

#### Cloud CLI Harness vs. Zero-Cost Local 3-Model CoT · Vector DB Harness Comparison

| Dimension | ① Cloud CLI Harness (`Leader`–`Peon`) | ② Local 3-Model CoT · Vector DB · OSK Polyglot Harness |
|:---|:---|:---|
| **Primary Role** | Complex system design, multi-language implementation, deep fact-checking, long-form reports | **Millisecond retrieval across massive vaults & skills**, note classification, outlink suggestions, direct execution of high-confidence ops, read-only cited Q&A |
| **Token Cost** | Consumes API/subscription quota (cut by 85–95% via `tskeleton`/`tslice`) | **`$0` cloud token spend (100% local inference & native execution)** |
| **Core Components** | • `AGENTS.md` L1 lazy-load map & 15-Part Molecular Constitution<br/>• Native `PreToolUse` **13-Rail `blunder-guard.py`** + model-routing enforcement + `intent.constraint-gate.py`<br/>• **`safety-governor.py`**: kernel-level guard against unauthorized `file_id` deletion<br/>• **`sentinel.py`**: blocks completion (`COMPLIANCE_BLOCKED`) if dual `921-300.corskill` + `921.skill` capture is omitted<br/>• **`tcheck`**: `911.test` **10-Layer** promotion gate | • **Local 3-Model CoT**: `Qwen3.8-4B` → `ImaJev-2B` (ThinkBooster/CePO) → `Spark-X2.6-1.7B` (Pi-Wiki)<br/>• **Hybrid RAG**: `Harrier-OSS-v1-0.6B` (1024d) + `LanceDB` (`914-010.lance`) + `Jina-Reranker-v3.5` + `OpenDecider-small` (`:8000`, $P \ge 0.85$ `sharp`)<br/>• **Read-Only Jail (`:18793`)**: `sys.addaudithook` kernel sandbox<br/>• **Polyglot Acceleration**: Rust `vault-rs` (`21.9x–38.6x`) + Go `vault-hub` (`:17940`, `<2ms`) |

---

## 5. `500.Hub/` WeatherNext 3 Homepage & Zero-Lag Hard-Fork Obsidian Plugin Ecosystem

> **[⚡ Why Hard-Fork Isolation (`R-PLUGIN-FORK-01`) & `500.Hub/` Separation Are Essential]**
> Patching community plugins in place wipes your customizations the moment you click `Update All`, and letting heavy CSS (`backdrop-filter`) or 950KB desktop bundles leak into mobile WebView causes severe rendering jank on large vaults. Full engineering details: [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md).

| Plugin / Subsystem | Tier (`R-PLUGIN-FORK-01`) | Core Architecture & Zero-Lag Invariants |
|:---|:---:|:---|
| **`vault-site-hub`**<br/>(`500.Hub/` Bento Portal) | Tier A (In-House) | • Renders `500.Hub/{home,today,projects,spaces,knowledge}.md` as a **Warm Obsidian Bento** 7-Section dashboard<br/>• **Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)**: `:has(.vsh-portal-block .vsh-root)` CSS scoping + `try/catch` render fallback + case-insensitive `500.Hub` matching<br/>• **Free Google DeepMind WeatherNext 3 slim weather strip (~115px)**: `0` API keys, automatic **`WN3 → WN2 → OM`** fallback + 4-tier PM2.5/PM10 AQI + global city swap/search + 20-min SWR `0ms` disk cache ([`packages/homepage-hub/`](packages/homepage-hub/README.md)) |
| **`vault-file-tree` v2**<br/>(+ 34KB Mobile Split) | Tier B (Independent Fork) | • $O(\text{Folders})$ bottom-up aggregation (`<0.4ms`), PMEST v2 4-layer redundant facet elision, **`220.Work` pipeline badges**, semantic width guard (`<=29.5` width, `0.00%` overflow), `941.raw` smart mirror drag<br/>• **34KB Native Mobile Split (`R-MOBILE-PLUGIN-OVERLAY-01`)**: persistent scroll-top preservation on folder toggle, folder CRUD menus, `0` Node/Electron dependencies |
| **`safe-startup-mediator`**<br/>(4-Layer Compositor + `:27129`) | Tier A (In-House) | • **4-Layer Zero-Lag Firewall**: event throttling (`R-SSM-NO-DROP-01` drops `0` structural events) · `4ms` frame-budget governor · compositor CSS firewall · **Ghost Bridge (`127.0.0.1:27129`)** non-intrusive reload, race-free `data.json` unload (`R-DATA-RACE-01`), and live DOM audit |
| **`llm-wiki-chat`**<br/>(`:18793` Read-Only Jail) | Tier A (In-House) | • Runs local **3-Model CoT** + `Harrier 1024d` + `Jina Reranker` inside a `sys.addaudithook` kernel-level Read-Only Jail, answering strictly with verifiable footnote citations (`[1]`, `[2]`) |
| **`vault-chronology`** & **`vault-freedraw-pdf`** | Tier B (Independent Fork) | • Dual-axis vault calendar, automated routine checks, unified right-sidebar view + 60fps PDF ink annotation (`±8` page buffer · 7-Layer `_merged.pdf` lock · 3-Way external disk merge) |
| **`memory-palace-3d`** · **`media-studio`** · **`rpg-spaced-repetition`** | Tier A (In-House) | • `.glb` 3D memory palace + RSS/HLS VOD A-B loop & timestamped media note studio + PMEST v2 FSRS/RPG spaced repetition (local AI grading + 3D palace integration) |

---

## 6. Ready-to-Use `v3.0.0` Starter Packages (`packages/`) & Catalog of 11 Universal Practical Obsidian Plugins

No need to build everything from scratch — drop in any of the 4 modular starter packages, **Personal Spe-chan RSI template**, and **11 universal zero-telemetry Obsidian plugins** right away:

### 6.1. Package Index (`packages/`)

| Package Path | Included Assets | Quick Verification Command |
|:---|:---|:---|
| **[`packages/homepage-hub/`](packages/homepage-hub/README.md)** | `home-layout-schema.json` (7-Section Bento schema) · `styles.warm-obsidian.css` (`R-UI-01`/`R-UI-04` compliant) · `weathernext3-client.mjs` (standalone free `WN3→WN2→OM` + AQI + Geocoding + SWR client) · `manifest.starter.json` | `node --check packages/homepage-hub/weathernext3-client.mjs` |
| **[`packages/ai-stack/`](packages/ai-stack/README.md)** | `pyproject.toml` · `requirements-ai.txt` · `ollama-models.json` · **`spe_chan_rsi_profile.template.json`** (Personal Spe-chan RSI config) · `docker-compose.ai.yml` · `bootstrap-ai-stack.py` · `templates/{hooks.json,cli-roles.yaml}` | `python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only` |
| **[`packages/spe-chan-obsidian-plugin/`](packages/spe-chan-obsidian-plugin/README.md)** | **Spe-chan Read-Only Wiki Chat Obsidian Plugin** (`manifest.json`, `main.js`, `styles.css` — `Harrier 1024d` + `Jina Reranker v3.5` + 3-Model CoT + Read-Only Jail) | `node --check packages/spe-chan-obsidian-plugin/main.js` |
| **[`packages/obsidian-plugins/`](packages/obsidian-plugins/README.md)** | **Catalog of 11 Universal Practical Obsidian Plugins** (Tier 1 GPU-free installation guide & Zero-Lag compliance spec) | `node --check <plugin-dir>/main.js` |

### 6.2. Summary of the 11 Universal Practical Obsidian Plugins

| # | Plugin ID | Category | Key Features & Everyday Utility |
|:---:|:---|:---|:---|
| `01` | **`media-studio`** | Media · Study | Unified RSS video & HLS VOD player, Live Preview inline seek, `#t=start,end` A-B loop playback, and one-click timestamp/screenshot insertion |
| `02` | **`llm-wiki-chat`** | Local AI Wiki | **Spe-chan** Read-Only Jail (`:18793`) sidebar chat — grounded footnote Q&A powered by `Harrier 1024d` + `Jina Reranker v3.5` + 3-Model CoT |
| `03` | **`vault-site-hub`** | Dashboard · UI | Flat 5-portal Warm Obsidian Bento hub (`500.Hub/`) + Blank-Page Root Guard + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) slim weather strip |
| `04` | **`safe-startup-mediator`** | Performance · Ops | 4-Layer Zero-Lag compositor firewall, `4ms` frame governor, zero structural event drops (`R-SSM-NO-DROP-01`), Ghost Bridge (`:27129`) |
| `05` | **`empty-save-guard`** | Data Protection | Prevents editor race conditions from overwriting non-empty Markdown notes with `0B` blank files |
| `06` | **`maintenance-filter`** | Navigation · Filter | Independently hides `900.maintenance` and `941.raw` system zones across Search, Quick Switcher, Link Suggest, Graph, and Backlinks |
| `07` | **`native-os-file-drag`** | OS Integration | Native drag-and-drop file exchange between Obsidian's explorer/editor and Windows Explorer or external desktop apps |
| `08` | **`pdf-power-enhancer`** | PDF · Research | High-speed large-PDF navigation, zoom, quote citation extraction, and enhanced annotation workflow |
| `09` | **`media-speed-controller`** | Media Controls | Precision hotkey playback-speed control (`0.5x`–`5.0x`) for embedded audio and video inside notes |
| `10` | **`plugin-usage-tracker`** | Diagnostics · Telemetry | Locally tracks actual plugin usage frequency alongside startup and memory cost to help prune unused plugins (zero external telemetry) |
| `11` | **`status-bar-collapse`** | Layout Guard | One-click collapsible status bar guard preventing crowded status items from overlapping note content |

---

## 7. Self-Describing `PMEST v2 + UDC` File Naming & Permanent `file_id` Safe Rename

### 7.1. PMEST v2 Filename Formula
```text
,{UpperP},,{LowerP}[{Target}][~{Space}][;{Matter}][!{Energy}][@{Method_or_InfoKind}].{role_type}.md
```

| Order | Symbol | Facet Name (YAML Property) | Semantics (What Goes Here) | Universal Examples |
|:---:|:---:|:---|:---|:---|
| **1** | **`,`** / **`,,`** | **P (Personality)** · `personality: ["upper", "lower"]` | Top-level discipline/domain and sub-discipline | `,f_sci,,cs` · `,a_sci,,eng` · `,occ,,dev` |
| **2** | **`{ }`** | **Target (Named Entity)** · `target: ["..."]` | Technology, project, OSS repo, person, or standard (`entity-canonical-dict.json`) | `{transformer}` · `{linux}` · `{python+rust}` |
| **3** | **`~`** | **S (Space)** · `space: ["..."]` | Country, organization, platform, or source venue | `~arxiv` · `~kernel` · `~github` |
| **4** | **`;`** | **M (Matter)** · `matter: ["..."]` | Core material, atomic concept, or object of action | `;attention-mechanism` · `;scheduler` · `;ci-pipeline` |
| **5** | **`!`** | **E (Energy)** · `energy: ["..."]` | Action, process, problem resolution, or function | `!benchmark` · `!bug-fix` · `!deploy` |
| **6** | **`@`** | **Method / Info Kind** · `method: ["..."]` | `@comparative`, `@structural`, `@spec`, `@guide`, `@review` (omitted on ordinary notes) | `@comparative` · `@spec` · `@guide` |
| **7** | **`.note.md`** | **Role Type** · `type: ["note"]` | Single-element role (`len(type) == 1`); standard literature notes end in `.note.md` | `.note.md` · `.cskill.md` · `.rule.md` |

- **Complete Examples**: `,f_sci,,cs{transformer}~arxiv;attention-mechanism!benchmark@comparative.note.md` · `,a_sci,,eng{linux}~kernel;scheduler!bug-fix@spec.note.md`
- **3 Intra-Facet Join Symbols**: `_` (multi-word compound), `-` (whole-part / wall-picture nesting), `+` (coordinate parallel terms sorted alphabetically)
- **Automated Generator**: `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`) generates the compliant filename, YAML frontmatter, outlinks, and `file_id` in one call.

### 7.2. Note & Permanent Folder `file_id` O(1) Safe Rename & 8-Target Cascade Update Matrix

| Safeguard | Core Tools / Mechanism | Integrity Guarantee |
|:---|:---|:---|
| **① 10-Char Immutable Note `file_id`** | `registry.register-path.py` · `file-tracker.py` · `tid` · `vhub` | Tracks the latest path in O(1) via hash table even after sweeping renames or cross-folder moves |
| **② Permanent Folder `file_id` Resolution (`100%`)** | `folder-resolver.py` + `,.json.folder-file-id-map.json` + shared 4-language/plugin API | **`0` hardcoded folder path literals** in code — renaming any folder breaks zero scripts (`~1.6µs/call`) |
| **③ Transactional Safe Rename** | `,.py.rename.guardian.py` · `rename.folder.py` · `rename.vault.py` · `outlink-healer.py` | External pre-op backup → single-pass longest-match rewrite → topologically sorted moves → SHA-256 rollback manifest → `0-stale` verification |

- **8-Target Cascade Update Checklist**: ① `921-300.corskill/*-blunders.md` (pre-record incident/change) → ② `stem-leaf.yaml` & `folder-file-id-map.json` → ③ On-disk & `941.raw` file/folder names → ④ `{folder}.md` / `,.map.*` / `,.base.*` → ⑤ `912.vein/` 4-language code & `915.code-harness` → ⑥ Root/L1 `AGENTS.md` → ⑦ `921.skill` (`921-500.utrskill` + sub-skills) → ⑧ `921-800.ruskill` 15-Part Molecular Constitution.

---

## 8. Dedicated `VaultCli` Shortcut Cheat Sheet (`17 + 4` Tools) & 4 Practical Interfaces

> Rather than loading thousand-line files or entire directories into cloud LLM context, **local AI, Python AST, and native Rust/Go engines surgically extract only the exact lines needed — reducing cloud token consumption by 85–95%**. Full command reference: [`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md).

| Category | Shortcut Commands | Core Behavior & Usage Examples |
|:---|:---|:---|
| **Local 3-Model CoT & Vector Search (6)** | `twiki` · `tgrep` · `hsearch` · `hsolve` · `hskill` · `hroute` | • `twiki "how 941.raw and 500.hub separation works" --top 6` ($0 local 3-Model CoT briefing)<br/>• `tgrep "dir_by_id" --top 6` (AST + LanceDB exact line-range lookup)<br/>• `hsolve "auto-heal broken outlinks" --execute` (`OpenDecider` $P \ge 0.85$ direct execution) |
| **Micro-Automation (4)** | `houtlink` · `hspec` · `hclassify` · `hcode` | • `houtlink <file> --apply --fast` (auto-populates `ids_outlink`/`code_id`)<br/>• `hclassify "Lean Math Canvas Audit" --body "..."` (auto PMEST facets & target folder) |
| **90% Token-Saving Inspection & 10-Layer Gate (7)** | `tskeleton` · `tslice` · `tid` · `tlinks` · `tsha` · `tdiff` · **`tcheck`** | • `tskeleton <file> --max-lines 80` → `tslice <file> 100:180`<br/>• `tsha <file>` (one-line SHA12 + UTF-8 no BOM + LF proof)<br/>• `tcheck <file.py> --autofix --promote` (**10-Layer static, dynamic, complexity & fuzzing promotion gate**) |
| **Polyglot, Security & OSK Kernel Shims (5)** | **`tpoly`** · **`vhub`** · **`truskill`** · **`tfastgrep`** · **`gscan`** | • `tpoly build-all --prune-debug` (Rust `%TEMP%\vault-rs-target` + Go build & prune)<br/>• `vhub query /health` · `vhub daemons` (Go `:17940` `<2ms` query & RAM audit)<br/>• `truskill --json` · `tfastgrep "<pattern>"` · **`gscan <repo> --deep`** (5-Layer Git Pre-Push Security Gate: Gitleaks + TruffleHog + `noreply` lock) |

### 4 Practical Interface Patterns
1. **In-Obsidian Read-Only Wiki Chatbot (`llm-wiki-chat` · `:18793`)**: Answers strictly with grounded footnote citations (`[1]`, `[2]`) using local 3-Model CoT + BM25F + `LanceDB` + `Jina Reranker` inside a `sys.addaudithook` Read-Only Jail.
2. **Browser Bookmarks ↔ Vault Sync (`Search-First` Sidepanel)**: Vector bookmark search + background page ingestion + 1:1 bidirectional sync with the Obsidian folder tree.
3. **Async Remote Task Queue Bridge (`931.session/.../.remote/`)**: Submit tasks from external devices → execute via the 6-panel multi-CLI swarm → publish verified single-copy deliverables to `400.Archive/480.Publish/`.
4. **Dedicated Isolated Agent Browser (`:9210/mcp` · CDP `:9110`)**: 100% profile and process isolation from your daily browser (`R-SAFE-14`, zero focus stealing).

---

## 9. Always-On Baseline System Configuration · External Infrastructure Loose Coupling · 4-Step Deployment Roadmap

### 9.1. Always-On Baseline Summary (Details: [`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md))

| Layer | Recommended Components (Daemons · Ports · Tools) | Core Operating Invariants |
|:---|:---|:---|
| **OS · Windowless Daemons · Schedulers** | `VaultCli` 17+4 commands · Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` / POSIX `systemd`·`launchd` | `0` console window flashes · kernel named-mutex singletons prevent duplicate launches and Commit Charge exhaustion |
| **Local AI · Vector DB · Go Hub** | `Ollama :11434` (3-Model CoT · `opendecider-small` · `nomic`) · `OpenDecider :8000` · **Go `vault-hub :17940`** · Read-Only Jail `:18793` · ONNX (`Harrier 1024d` · `Jina Reranker`) · `LanceDB` | `$0` cloud tokens · 30-min windowless incremental embedding sync followed by zero-downtime `:18793/reload` · Go `~4MB` heap `<2ms` serving |
| **Multi-CLI · 15-Part Constitution · Hooks** | 6-role panels (`Leader`–`Peon`) · `Alt+M` live steer · `.agents/hooks.json` 13-Rail `blunder-guard` · `sync.cli.py` | Unidirectional sync from `921.skill` SSOT · `COMPLIANCE_BLOCKED` penalty gate enforcing dual `921-300.corskill` + `921.skill` capture on mistakes |
| **Obsidian · 3-Tier Hard-Forks** | `500.hub/` 5 portals (`vault-site-hub` + free WeatherNext 3) · `vault-file-tree` v2 (+ 34KB mobile) · `safe-startup-mediator` (`:27129`) | `R-PLUGIN-FORK-01` prevents update overwrites · `R-UI-04` enforces `0` `backdrop-filter` · preserves Electron `Partitions` |
| **Sync · Security Vault** | Git singleton daemon + P2P/cloud mirror (`_inbox` Copy-Only) + external `zstd` pre-op snapshots + `<EXTERNAL_PRIVATE_VAULT>` AES-256 | Sensitive keys and certificates stay physically outside the main vault (`0%` Git or AI exposure) |

### 9.2. Loose Coupling Matrix with External Infrastructure (`0%` Port & Code Conflicts)

> **[🤝 Integration Rule: "Never mix code or servers — communicate exclusively through clean Markdown/JSON drop folders (`000.Inbox` ↔ `400.Archive/480.Publish`)"]**

| Boundary Dimension | [Zone A] Obsidian LLM-Wiki Autonomous Vault | [Zone B] Existing External Infra / Production Systems | Conflict-Free Guarantee |
|:---|:---|:---|:---|
| **Install Path** | Standalone local directory `<VAULT_ROOT>/` (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`) | Existing server paths, Docker containers, NAS volumes | **`0%` directory overlap** |
| **Network Ports** | Optional loopback-only (`127.0.0.1`) high ports (`:8000`, `:9110`, `:9210`, `:11434`, `:17940`, `:17945`, `:18793`, `:27129` — all configurable via env vars) | Existing web servers, DBs, and reverse proxies stay untouched | **No public ports exposed · `0%` port conflicts** |
| **Data Exchange Boundary** | **Inbound**: `000.Inbox/` → absorbed into `941.raw` / **Outbound**: **`400.Archive/480.Publish/`** (`481.Deliverables` · `482.Github`) single canonical release | Drop items to index into `000.Inbox/`; consume verified deliverables from `480.Publish/` | **Pure file-drop loose coupling** with zero API lock-in |
| **Fault Isolation** | Stopping Obsidian, local AI, or `vault-hub` has `0%` impact on external servers | External server maintenance or redeploys leave local vault search & editing 100% available | **`0%` cross-boundary fault propagation** |

### 9.3. Fail-Safe 4-Step Deployment Checklist (`v3.0.0`)

- [ ] **Step 1 — Fresh Clone OR Non-Destructive Existing-Vault Repatch / `v2 → v3` Upgrade (Immediate)**
  - **Fresh vault**: Clone `v3.0.0` into `<VAULT_ROOT>` for the standard `000.Inbox` ~ `500.Hub` ~ `900.maintenance` skeleton, `AGENTS.md`/`CLAUDE.md`/`GEMINI.md`, and `.agents/hooks.json`.
  - **Existing vault**: Run `scripts/repatch_existing_vault.py --target <YOUR_VAULT> --mode repatch --raw-mode hybrid_inplace --dry-run` → `--apply` (or `--mode upgrade` from `v2.0.x`; atomic snapshot + 1-command `--rollback`; see [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) & [`docs/08`](docs/08-v3-architecture-and-security-gate-guide.md)).
- [ ] **Step 2 — Enable `500.Hub/` Warm Obsidian Bento Homepage, `vault-profile.json` & `gscan` Pre-Push Gate**
  - Apply [`packages/homepage-hub/`](packages/homepage-hub/README.md) to launch the 5 flat `500.Hub/` portals and free WeatherNext 3 weather strip, and tailor `912-008.json/vault-profile.json`, `921-500.utrskill`, `921-800.ruskill`, `folder-resolver.py`, and `gscan` (`912-001.py/,.py.git.pre-push-guard.py`).
- [ ] **Step 3 — Activate Local 3-Model CoT · Turbo Hybrid RAG · Personal Spe-chan RSI · `LanceDB` · 10-Layer `tcheck`**
  - Use [`packages/ai-stack/`](packages/ai-stack/README.md) (`bootstrap-ai-stack.py --check-only`) and run **Personal Spe-chan RSI** (`912-001.py/,.py.spe-chan.personal-rsi.py --offline cycle`, see [`docs/07`](docs/07-personal-spe-chan-rsi-guide.md)) so Spe-chan learns your own vault organically with zero negative regressions. On macOS/Linux, run `913-005.sh/bootstrap-unix.sh --install-shims`.
- [ ] **Step 4 — Scale Out to 6-Panel Multi-CLI · Mission Control (`:17945`) · Zero-Lag Hard-Fork Plugins (Optional)**
  - Wire up the 6-role multi-CLI workspace via [`packages/ai-stack/templates/cli-roles.yaml`](packages/ai-stack/templates/cli-roles.yaml), `llm-wiki-chat` (`:18793`), `safe-startup-mediator` (`:27129`), the isolated agent browser (`:9210`), and the `000.Inbox/` ↔ `400.Archive/480.Publish/` file-drop exchange boundary.
