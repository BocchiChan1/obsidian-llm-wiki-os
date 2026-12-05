# Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`) · Local AI OSK · Personal Spe-chan RSI · Existing-Vault Repatch · Rust/Go/Node/Python Polyglot · WeatherNext 3 Hub (`v2.0.2`)

[![Repository](https://img.shields.io/badge/repo-obsidian--llm--wiki--os-24201c?style=flat-square)](https://github.com/BocchiChan1/obsidian-llm-wiki-os)
[![Architecture Version](https://img.shields.io/badge/version-2.0.2-e2b86b?style=flat-square)](VERSION)
[![Release Date](https://img.shields.io/badge/updated-2026--12--05-1c1916?style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-6bbf8a?style=flat-square)](LICENSE)
![Platform: Windows 10/11 · macOS · Linux](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0078d6?style=flat-square)
![Obsidian 1.7+](https://img.shields.io/badge/obsidian-1.7%2B-7c3aed?style=flat-square)

> 🌐 **Language / 언어**: **🇺🇸 English (`README.md`, Current)** · **[🇰🇷 한국어 (`README.ko.md`)](README.ko.md)**
> 한국어 전체 문서는 [README.ko.md](README.ko.md)에서 확인하실 수 있습니다.

### ✨ Key Highlights (`Obsidian LLM-Wiki OS v2.0.2`)

- **Non-Destructive Existing-Vault Repatch (`v2.0.2` NEW)**: Overlay this OS onto **your already-populated Obsidian vault** with zero note deletion, non-destructive plugin/gitignore merging, `vault-profile.json` customization, cross-platform macOS/Linux `.sh` shims, and 1-command atomic `--rollback` ([`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) · [`scripts/repatch_existing_vault.py`](scripts/repatch_existing_vault.py))
- **Personal Spe-chan RSI Engine (`v2.0.2` NEW)**: Grow **YOUR OWN** local Spe-chan AI organically from your own notes, telemetry, blunders, and script ASTs — zero hardcoded domains, Before/After goldset + 0-FP negative control + SHA-256 ledger + 1-command rollback ([`docs/07`](docs/07-personal-spe-chan-rsi-guide.md))
- **Local AI Wiki (Zero API Cost)**: Automatically search, organize, and Q&A over your Obsidian notes locally on your PC (starting from `8GB VRAM` via `airq` scheduling)
- **Ultra-Fast 4-Language Engine**: Rust + Go + Python + Node.js polyglot kernel keeps 10,000+ note vaults lag-free, verified, and automated
- **Portal-Style Home Dashboard**: Flat 5-portal Warm Obsidian Bento hub (`500.hub/`) turning your vault into a personal web portal (with free Google DeepMind WeatherNext 3 weather)
- **11 Zero-Telemetry Obsidian Plugins**: Bundled suite of custom practical plugins — local AI chat, media/PDF enhancers, startup crash stabilizer, and more

> **[🏛️ Repository Overview | Universal Open-Source Architecture Blueprint — `obsidian-llm-wiki-os` v2.0.2]**
> A public, ready-to-adopt architecture blueprint and starter kit for turning any fresh or existing Obsidian knowledge vault into an **Autonomous LLM-Wiki OS** — combining **Non-Destructive Existing-Vault Repatching**, **Personal Spe-chan RSI (Recursive Self-Improvement)**, **Spe-chan Local AI OSK 4-Step engine**, **4-Language Polyglot Kernel (`Rust` / `Go` / `Node` / `Python`)**, **PMEST v2 Naming Constitution**, **15-Part Molecular Constitution**, **47-Module Code Harness**, **6-Panel Multi-CLI Orchestration**, **`500.hub/` Zero-Lag Bento Portal**, and **11 Universal Obsidian Plugins**.
> - **Fresh Vault Clone**: `git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault`
> - **Repatch Existing Vault (Dry-Run First)**: `python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --dry-run`
> - **For Non-Developers & Knowledge Designers**: Understand the entire architecture and knowledge taxonomy right away using each section's **architecture diagrams, Windows/Unix setup guides (`docs/06`–`07`), hardware spec table, and ready-made starter packages (`packages/`)**.
> - **For Engineers & System Architects**: Repatch an existing vault or clone the standard skeleton (`000.inbox` ~ `500.hub` ~ `900.maintenance`), lazy-loading constitution (`AGENTS.md`), deep-dive specifications (`docs/01`–`07`), and starter packages (`packages/`) directly to build a **self-contained autonomous knowledge vault with zero port or code conflicts (`0%`) against your existing local environment or external servers**.
> - **Release Integrity Gate**: `python -B -X utf8 scripts/audit_public_release.py --strict-layer5` (5-layer privacy, secret, polyglot syntax, structure, and Windows no-console-flash gate).

> **[📚 Deep-Dive Documentation Index & Starter Packages]**
> *Note: `docs/06` & `docs/07` are available in both **English** and **Korean**; `docs/01`–`05` are authored in Korean with English technical identifiers, tables, file paths, and CLI commands. Full Korean README: [`README.ko.md`](README.ko.md).*
> - **[`docs/06-existing-vault-migration-and-repatch-guide.md`](docs/06-existing-vault-migration-and-repatch-guide.md)** ([🇰🇷 KO](docs/06-existing-vault-migration-and-repatch-guide.ko.md)) — **`v2.0.2` Existing-Vault Migration, Non-Destructive Repatch, Upgrade (`v2.0.0→v2.0.2`), macOS/Linux Portability & Atomic Rollback Guide**
> - **[`docs/07-personal-spe-chan-rsi-guide.md`](docs/07-personal-spe-chan-rsi-guide.md)** ([🇰🇷 KO](docs/07-personal-spe-chan-rsi-guide.ko.md)) — **`v2.0.2` Personal Spe-chan RSI (Recursive Self-Improvement) Guide — Growing Your Own Domain-Specific Local AI Safely**
> - **[`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md)** — **Always-On Baseline System Configuration Encyclopedia** (Windows Tier 1–3 specs · `913.shell` windowless daemons · loopback port map including `:17940` Go `vault-hub` · Spe-chan local **3-Model CoT** & OSK 4-Step benchmarks · 6-panel multi-CLI · **`47`-module code harness catalog** · 11 universal & 3-tier hard-fork plugins)
> - **[`docs/02-directory-tree-and-domain-catalog.md`](docs/02-directory-tree-and-domain-catalog.md)** — **Complete Domain Folder & Leaf Catalog (`000.inbox` ~ `500.hub` ~ `900.maintenance`)** (`110.science` 46 academic leaves · `221.workpaper` 9-Kind · `400.resource/480.outbox/{481.deliverables,482.github}` · `500.hub` 5 flat portals · **`912.vein` 12 polyglot veins** · **15-Part Molecular Constitution** · `942.wiki` ontology hub)
> - **[`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md)** — **Universal Polyglot & Python 26 Automation Domains · `VaultCli` 17+4 Cheat Sheet · `911.test` 10-Layer `tcheck` · 13-Rail Blunder Guard · `tpoly` & 12-Test Shadow Diff Oracle**
> - **[`docs/04-pmest-v2-naming-and-bootstrap-guide.md`](docs/04-pmest-v2-naming-and-bootstrap-guide.md)** — **PMEST v2 + UDC Single-Symbol Naming · Note & Permanent Folder `file_id` O(1) Resolution (`folder-resolver.py`) · Safe Rename & 8-Target Cascade Update · 4-Step Bootstrap Guide**
> - **[`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md)** — **4-Language Polyglot Acceleration (`Rust` 4-crate · `Go` `:17940` · `Node ESM` · `Python`) · OSK Kernel · Lean-Math Atomic `.canvas` Decomposer · Zero-Lag Hard-Fork Obsidian Plugin Ecosystem**
> - **[`packages/homepage-hub/README.md`](packages/homepage-hub/README.md)** — **`500.hub/` Warm Obsidian Bento Homepage & Free Google DeepMind WeatherNext 3 (`WN3→WN2→OM`) Starter Package**
> - **[`packages/ai-stack/README.md`](packages/ai-stack/README.md)** — **Spe-chan Local 3-Model CoT · Personal Spe-chan RSI · OSK 4-Step · `LanceDB` · `OpenDecider` · 10-Layer `tcheck` · 6-Role Multi-CLI One-Click Packaging**
> - **[`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md)** & **[`packages/spe-chan-obsidian-plugin/README.md`](packages/spe-chan-obsidian-plugin/README.md)** — **Catalog of 11 Universal Practical Obsidian Plugins & Spe-chan Read-Only Wiki Chat Plugin Package**
> - **[`scripts/README.md`](scripts/README.md) · [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md) / [`GEMINI.md`](GEMINI.md) · [`CHANGELOG.md`](CHANGELOG.md) · [`VERSION`](VERSION)** — **Repatch CLI, 5-Layer Audit Gate, Global Constitution + L1 Lazy Load Map & `v2.0.2` release history**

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
> **Quick Start B — Non-Destructive Repatch onto YOUR Existing Obsidian Vault (`v2.0.2`)**:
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

## 1. System Architecture at a Glance (`v2.0.2`)

```mermaid
flowchart TD
    subgraph IN["1. Input Layer (Ingestion · Read-Only Source Preservation)"]
        I1["000.inbox (Temporary Buffer for Web Research, Digests & Notes · 0 Resident Files, Flat)"]
        I2["400.resource (Original PDFs, Docs, Audio & Images · Copy-Only Archive)"]
    end

    subgraph RAW_WIKI["2. 940.llm-wiki Two-Layer Knowledge Engine (Lossless Isolation + Ontology Compilation)"]
        R1["941.raw (Lossless Original Markdown Quarantine Vault)<br/>PMEST v2 Filenames · Canonical YAML · Auto 10-Char Immutable file_id"]
        R2["942.wiki (Domain Outlink Wiki Hubs & 6 Ontology Axes)<br/>Compiled by llm-wiki.engine.py · Status Recorded in 949.logs"]
    end

    subgraph AI_ENGINE["3. Zero-Cost Local 3-Model CoT + Vector DB Decision Layer ($0 Cloud Tokens)"]
        A1["Harrier-OSS-v1-0.6B (1024d ONNX) + LanceDB Hybrid + Jina-Reranker-v3.5"]
        A2["3-Model CoT Wiki Manager: Qwen3.8-4B -> ImaJev-2B (ThinkBooster/CePO) -> Spark-X2.6-1.7B (Pi-Wiki)"]
        A3["OpenDecider-small (:8000 · P>=0.85 Direct Code Path) & Read-Only Wiki Jail (:18793 · sys.addaudithook)"]
    end

    subgraph OSK_KERNEL["4. 4-Language Polyglot OSK Kernel & 47-Module Harness (910.codey)"]
        K1["Rust 912-002.rs (vault-rs 4-crate · Coarse-FFI 21.9x-38.6x · Instant Rollback via VAULT_NO_RUST=1)"]
        K2["Go 912-003.go (vault-hub :17940 · ~4MB heap · <2ms Cache & Daemon RAM Watchdog)"]
        K3["Python 912-001.py + Node ESM 912-004.mjs + folder-resolver.py (Permanent Folder file_id 100% O(1))"]
        K4["911.test 10-Layer tcheck + 13-Rail Blunder Guard (PreToolUse Hook) + sentinel.py"]
    end

    subgraph CLI_PROMPT["5. 6-Panel Multi-CLI Orchestration & 920.prompt Constitution Layer"]
        C1["921-700.ruskill 15-Part Molecular Constitution (00-index..14 · 124 Legacy Rules O(1) Compatible)"]
        C2["921-300.corskill Unified Blunder SSOT (*-blunders.md · 768d NPZ Recall)"]
        C3["6-Role Multi-CLI (Leader · Builder · Worker · Drone · Minion · Peon) + Alt+M Live Steer"]
    end

    subgraph LIVE_SURFACE["6. 500.hub Bento UI · Zero-Lag Hard-Fork Plugins · Loosely Coupled Outbox"]
        S1["500.hub/ Flat 5 Portals (vault-site-hub Warm Obsidian Bento + Free WeatherNext 3 WN3->WN2->OM)"]
        S2["Zero-Lag Hard-Fork Plugins (vault-file-tree v2 + 34KB Mobile · safe-startup-mediator :27129 · llm-wiki-chat :18793)"]
        S3["400.resource/480.outbox (481.deliverables Single Canonical Copy + 482.github Public Staging)"]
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

## 2. Architecture Evolution & Path Consolidation History (`2026-11 ~ 2026-12`)

Evolving from `v1.0.0` to `v2.0.0`, fragmented UI hubs, mistake ledgers, deliverable outboxes, and standalone rule files were unified through **4 major structural consolidations**. Every **retired path** below is permanently removed, and `blunder-guard.py` Rail 2 blocks accidental recreation at runtime.

| Evolution Axis | Retired Path / Legacy Layout (Permanently Removed) | `v2.0.0` Canonical Path / New Structure (2026-12-04) | Architectural Rationale & Impact |
|:---|:---|:---|:---|
| **① Top-Level UI Hub Independence** | `900.maintenance/950.UI/` (`951.map`, `952.homepage`) | **`500.hub/`** (5 flat English portals: `home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` + `AGENTS.md`) | Promoted the dashboard out of the system kernel (`900`) into a dedicated top-level portal tier (`500.hub/`) powered by `vault-site-hub` Warm Obsidian Bento + free WeatherNext 3 weather strip (exempt from `941.raw` relocation) |
| **② Unified AI Mistake & Blunder SSOT** | `900.maintenance/940.llm-wiki/948.mistake/` | **`900.maintenance/920.prompt/921.skill/921-300.corskill/*-blunders.md`** | Eliminated split drift between incident logs and prevention rules by consolidating into per-CLI `921-300.corskill` blunder SSOTs + 768d NPZ recall + 13-Rail `blunder-guard` |
| **③ Unified Final Deliverable Outbox** | Top-level `800.outbox/` & `200.plan/220.tasks/222.output/` | **`400.resource/480.outbox/`** (`481.deliverables/` + `482.github/`) | Consolidated scattered delivery folders into a single canonical outbox (`400.resource/480.outbox/`), keeping `220.tasks/` strictly for live workspace `221.workpaper/` (9-Kind modularizer) |
| **④ 15-Part Molecular Constitution · 4-Language Polyglot · Permanent Folder IDs** | 124 fragmented rules · pure Python execution · 10-vein `912.vein` · 7-Layer `tcheck` | **15-Part Molecular Constitution (`00-index`–`14`)** · **12-vein 4-language polyglot (`Rust`/`Go`/`Node`/`Python`)** · **`folder-resolver.py` (100% O(1))** · **10-Layer `tcheck` + 13-Rail Blunder Guard** | **`21.9x–38.6x` audit speedup**, `<2ms` Go control plane (`:17940`), **`0` broken scripts** on folder renames, and 100% O(1) backward compatibility for all 124 legacy rule `aliases` |
| **⑤ Simplified Public Repository Name** | Legacy `obsidian-llm-wiki-architecture` | **`obsidian-llm-wiki-os`** (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`) | Reflects the shift from a static architecture diagram to an executable local AI OSK, Bento homepage hub, and 11-plugin distribution |

---

## 3. Standard Vault Directory Tree & Domain Encyclopedia (`000` ~ `500` ~ `900`)

> **[Core Design Philosophy (Open-Source LLM-Wiki Standard v2.0.0)]**
> 1. **Fixed 3-Digit Numeric Prefixes (`000`–`500`, `900`)**: Every top-level and child folder carries a 3-digit prefix to lock sort order permanently and enforce **Single Responsibility** per folder.
> 2. **Physical Separation of Surface Views vs. Raw Content**: Surface folders (`000`–`400`) opened in your file explorer hold only **folder notes (`{folder}.md`), auto-generated maps (`,.map.*`), database views (`,.base.*`), and `AGENTS.md`**. All regular Markdown (`.md`) notes are continuously routed and synced by `raw-guard.py` into **`900.maintenance/940.llm-wiki/941.raw/<original-path>/`** (`221.workpaper/`, `500.hub/`, and `482.github/` are exempt).
> 3. **Per-Folder `AGENTS.md` Lazy Load Map & Permanent Folder `file_id`**: The root `AGENTS.md` stores only universal safety protocols, while domain-specific rules are lazily loaded from L1 `AGENTS.md` files. Code never hardcodes folder path literals — it resolves immutable folder `file_id`s in O(1) via `folder-resolver.py`.

### 3.1. Master Vault Directory Tree (`v2.0.0`)

```text
my-vault/ (<VAULT_ROOT> — Obsidian Autonomous LLM-Wiki Architecture Blueprint v2.0.0)
├─ VERSION / CHANGELOG.md / LICENSE / README.md / README.ko.md  ← [Public blueprint metadata, changelog, EN/KO READMEs]
├─ AGENTS.md / CLAUDE.md / GEMINI.md             ← [Global Constitution] Shared multi-CLI protocol & L1 Load Map router ("Rule Rehabilitation")
├─ .agents/                                      ← [CLI Plugins, Skills & Native Hook Mirror Hub]
│  ├─ AGENTS.md                                  ← .agents CLI skill & hook loading contract
│  ├─ hooks.json                                 ← Native PreToolUse/PostToolUse hook blueprint (13-Rail · model routing · constraint gate)
│  ├─ agents/                                    ← Subagent definitions (leader, builder, worker, drone, search, grep, audit)
│  ├─ plugins/decider-fork-harness/              ← 4-Stage OpenDecider Fork Layer (sharp P>=0.85 direct code vs. split session fork)
│  └─ skills/                                    ← 7 universal CLI skills (agent-desktop, bases, browser-automation, canvas.json, loop, markdown, test-code-inspector)
├─ .cursor/ & .obsidian/                         ← [IDE Rule/Hook Mirror & 3-Tier Hard-Fork Obsidian Plugin Ecosystem]
├─ docs/                                         ← [7 Deep-Dive Architecture, Repatch & Personal RSI Specifications: 01–07 (06–07 EN+KO)]
├─ scripts/                                      ← [Non-Destructive Existing-Vault Repatch CLI (`repatch_existing_vault.py`) & 5-Layer Audit Gate]
├─ packages/                                     ← [4 Ready-to-Use Starter & Plugin Packages]
│  ├─ homepage-hub/                              ← 500.hub Warm Obsidian Bento CSS + layout schema + free WeatherNext 3 client
│  ├─ ai-stack/                                  ← Local 3-Model CoT · LanceDB · OpenDecider · 10-Layer tcheck · 6-role CLI packaging
│  ├─ spe-chan-obsidian-plugin/                  ← Spe-chan Read-Only Wiki Chat Obsidian plugin (Harrier 1024d + Jina + 3-Model CoT)
│  └─ obsidian-plugins/                          ← 11 universal zero-telemetry practical Obsidian plugins catalog (Tier 1 GPU-free)
│
├─ 000.inbox/                                    ← [Temporary Intake] Unsorted research & quick notes (0 resident files · Flat · 000.inbox/AGENTS.md)
│
├─ 100.vault/                                    ← [Permanent Knowledge Library] Science(110) · Humanity(120) · Proto(130) · Nonacademic(140) · Occupation(150)
│  ├─ 110.science/                               ← PMEST v2 46 canonical academic leaves (ASCII-sorted English abbreviations)
│  │  ├─ 111.natural-science/                    ← 5 Natural Science leaves (111-001.astro .. 111-005.phys)
│  │  ├─ 112.formal-science/                     ← 9 Formal Science leaves (112-001.cs .. 112-009.syst)
│  │  ├─ 113.applied-science/                    ← 13 Applied Science leaves (113-001.actuar .. 113-013.mil)
│  │  └─ 114.social-science/                     ← 19 Social Science leaves (114-001.anthro .. 114-019.socwk)
│  ├─ 120.humanity/                              ← Humanities (121.arts Arts & Culture / 122.thought Philosophy & Thought)
│  ├─ 130.protoscience/ & 140.nonacademic/       ← Protoscience & 4-zone non-academic quarantine (141.pathological · 142.junk · 143.pseudo · 144.anti)
│  ├─ 150.occupation/                            ← Specialized skills, work & learning (151.specialized, 152.work, 153.learning — bare 150 forbidden)
│  └─ 160.calendar/                              ← Annual & quarterly calendar master
│
├─ 200.plan/                                     ← [Routines, Live Workpapers & Timelines] (200.plan/AGENTS.md)
│  ├─ 210.routine/                               ← Automated routines (211.daily, 212.weekly, 213.health)
│  ├─ 220.tasks/221.workpaper/                   ← Sole live surface workspace (9-Kind modularizer wp-hub..wp-archive · _VerNN)
│  └─ 230.timeline/                              ← Daily retrospectives (daily-feedback) & chronological timelines
│
├─ 300.areas/                                    ← [Long-Term Projects & Ongoing Domains] (300.areas/AGENTS.md)
│  ├─ 310.projects/                              ← Long-term project areas (311.active, 312.writing)
│  └─ 320.domains/                               ← Ongoing interests & practice (321.media, 322.hobbies, 323.practice)
│
├─ 400.resource/                                 ← [Non-Markdown Source Archive & Unified Outbox] (400.resource/AGENTS.md)
│  ├─ 410.documents/                             ← Originals by extension (_inbox Copy-Only, .extracted text cache, 410-001.pdf .. 410-006.notebooks)
│  ├─ 420.source/                                ← 5 external source leaves (articles, books, media, digests, references)
│  ├─ 430.assets/                                ← Images & diagram assets (_inbox, _plugin/excalidraw)
│  ├─ 480.outbox/                                ← [Unified Final Deliverable Outbox] (400.resource/480.outbox/AGENTS.md)
│  │  ├─ 481.deliverables/                       ← Single canonical external submissions (481-001.pdf .. 481-005.notebooks, 481-999.log, _superseded)
│  │  └─ 482.github/                             ← Public GitHub architecture & blueprint release staging (exempt from 941.raw)
│  └─ 490.log/                                   ← Unified file-activity audit log for the 400 domain
│
├─ 500.hub/                                      ← [Top-Level UI Bento Multi-Homepage Hub] 5 flat English portals (no subfolders/digits · 941.raw exempt)
│  ├─ AGENTS.md                                  ← 500.hub portal governance contract
│  └─ home.md / today.md / projects.md / spaces.md / knowledge.md
│
└─ 900.maintenance/                              ← [OSK Autonomous Operating System Kernel] (900.maintenance/AGENTS.md · Detailed in §4)
   ├─ 910.codey/                                 ← 911.test (10-Layer tcheck) · 912.vein (12 polyglot veins) · 913.shell · 914.data (+ mobile-plugins/) · 915.code-harness (47 modules) · 919.logs
   ├─ 920.prompt/                                ← 921.skill (6 SSOT categories: 921-700.ruskill 15-Part Constitution · 921-300.corskill Blunder SSOT) · 922.baking · 928.custom
   ├─ 930.agent/                                 ← 931.session (6-role shared state) · 932.tasks · 939.logs (immutable audit log)
   └─ 940.llm-wiki/                              ← 941.raw (lossless raw notes) · 942.wiki (4 ontology & refinery hubs) · 949.logs
```

---

### 3.2. Top-Level Domain Capabilities & Dedicated Tool Mapping (`000` ~ `500.hub`)

| Domain / Subfolder | Core Role & Operating Rules | Dedicated Tools & CLI Shortcuts |
|:---|:---|:---|
| **`000.inbox/`**<br/>Temporary Intake | • Flat landing buffer for web crawlers, digests, and quick notes<br/>• `0` resident files invariant: routed automatically to `941.raw` or `420-004.digests` upon classification | • `,.code-harness.raw-guard.py` (continuous watch & routing)<br/>• `hclassify "<title>" --body "..."` (auto domain & tag classification) |
| **`100.vault/110.science/`**<br/>46 Canonical Academic Leaves | • Fixed **46 standard academic leaves** across Natural (5), Formal (9), Applied (13), and Social (19) Sciences<br/>• Mapped 1:1 to PMEST v2 symbols such as `,n_sci,,phys`, `,f_sci,,cs` | • `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`)<br/>• `912-005.yaml/,.yaml.stem-leaf.yaml`<br/>• `truskill` (Rust Coarse-FFI full 15-part constitution audit) |
| **`100.vault/150.occupation/`**<br/>Skills, Work & Learning | • `151.specialized` (engineering, CLI, Obsidian, research)<br/>• `152.work` (canonical work & architecture notes), `153.learning` (self-directed study) | • `houtlink <file> --apply` (automatic outlink healing)<br/>• `tid <file_id>` / `vhub query "/id?q=..."` (`<2ms`) |
| **`200.plan/`**<br/>Routines, Workpapers & Timelines | • `210.routine`: daily, weekly, and health routines<br/>• **`221.workpaper`**: sole live surface workspace (**9-Kind modularizer `wp-hub`–`wp-archive`**, `_VerNN` versioning, integrated with Lean-Math atomic `.canvas` decomposer)<br/>• `230.timeline`: daily retrospectives and chronological logs | • `,.py.workpaper.modularizer.py` (9-Kind · handwriting protection)<br/>• `,.py.canvas.lean-math-decomposer.py` (4-engine atomic math decomposer)<br/>• `tskeleton` / `tslice` / `tsha` |
| **`300.areas/`**<br/>Long-Term Projects & Domains | • `310.projects`: active projects (`311.active`) and long-form writing (`312.writing`)<br/>• `320.domains`: media (`321`), hobbies (`322`), practice logs (`323`) | • `912-008.json/,.json.entity-canonical-dict.json`<br/>• `,.code-harness.raw-guard.py` (automatic surface/raw separation) |
| **`400.resource/`**<br/>Source Archive & Unified Outbox | • **`410.documents`**: original PDFs, slides, docs, audio, notebooks (`_inbox` **Copy-Only** immutability)<br/>• **`420.source`**: 5 fixed source types (articles, books, media, digests, references)<br/>• **`480.outbox`**: unified outbox for verified final deliverables (`481.deliverables/` + `_superseded/` archival) & public release staging (`482.github/`, exempt from `941.raw`) | • `,.code-harness.outcome-verifier.py` (integrity contract check)<br/>• `,.py.outbox.map-sync.py` (outbox map synchronization)<br/>• `,.py.log.folder-activity.py --profile all` (`490.log`)<br/>• `tsha <file>` (one-line SHA12 · UTF-8 · line-count proof) |
| **`500.hub/`**<br/>Top-Level Bento Multi-Homepage | • **5 flat English portals** (`home`, `today`, `projects`, `spaces`, `knowledge` — no subfolders/digits, exempt from `941.raw`)<br/>• `vault-site-hub` renders the Warm Obsidian Bento UI + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) slim weather strip | • `,.py.home.sync-dashboard.py` (KPI synchronization)<br/>• `,.py.graph.color-and-map.py` (graph colors & maps)<br/>• `packages/homepage-hub/` (ready-to-use starter kit) |
| **`<EXTERNAL_PRIVATE_VAULT>/`**<br/>External Isolated Security Vault | • Financial records, SSH keys, recovery codes, and certificates live strictly outside the main vault — zero exposure to Git, cloud sync, or AI hooks | • OS ACL lockdown (`icacls` / `chmod 700`)<br/>• AES-256 header-encrypted snapshots (`Kopia` / `7-Zip -mhe=on`) |

---

### 3.3. Hidden Root System Folders (`.agents` · `.cursor` · `.obsidian`) & Global Constitution Lazy Loading ("Rule Rehabilitation")

> **[⚡ Why "Rule Rehabilitation" Matters]**
> Stuffing thousands of lines of domain rules into one monolithic prompt file causes **Context Rot** before a single task even starts.
> This architecture solves it in three layers: **① root constitutions hold only universal safety invariants and a 9-domain `Load Map`**, **② domain specifics live in per-domain L1 `AGENTS.md` files loaded on demand**, and **③ `921.skill` serves as the single source of truth synced to every CLI mirror and physically enforced at runtime by native `PreToolUse` hooks (`.agents/hooks.json`)**.

| Layer | File Paths | Core Contents & Runtime Enforcement | Verification & Sync Tools |
|:---|:---|:---|:---|
| **Root Global Constitutions**<br/>(Always auto-loaded) | `AGENTS.md` (Codex / Shared)<br/>`CLAUDE.md` (Claude Code)<br/>`GEMINI.md` (Gemini / CLI) | • GUARDIAN no-delete invariant, `UTF-8 no BOM + LF`, 4-language polyglot + `folder-resolver.py`, 15-Part Molecular Constitution, 10-Layer `tcheck`, 13-Rail Blunder Guard & `921-300.corskill` unified blunder SSOT, plus the concise 9-domain `Load Map` | • `,.py.sync.cli.py sync`<br/>• `,.py.vault.agents-map.py` (`tagents`, `exit 0`) |
| **Per-Domain L1 Constitutions**<br/>(Loaded only when working in that domain) | `000.inbox/AGENTS.md` · `100.vault/AGENTS.md`<br/>`200.plan/AGENTS.md` · `300.areas/AGENTS.md`<br/>`400.resource/AGENTS.md` · `400.resource/480.outbox/AGENTS.md`<br/>**`500.hub/AGENTS.md`** · `900.maintenance/AGENTS.md` · `.agents/AGENTS.md` | • Lazily loads **only the single L1 `AGENTS.md`** relevant to the active task, slashing initial context token overhead by **90%+** | • `,.py.maintenance.autonomous-loop.py` |
| **`.agents/` Hooks & 4-Stage Fork Harness** | `.agents/hooks.json`<br/>`.agents/skills/` (7 skills incl. `agent-desktop`)<br/>`.agents/plugins/decider-fork-harness/` | • **Native `PreToolUse` / `PostToolUse`**: 13-Rail `blunder-guard.py`, subagent model-routing enforcement (`enforce-hydrogen.py`), `intent.constraint-gate.py`<br/>• **4-Stage OpenDecider**: Stage 1 (`:8000` probability $p$) → Stage 2 (`sharp` $p \ge 0.85$ direct code execution vs. `split` session fork) → Stage 3 (`search`/`grep`/`audit` 3-way parallel swarm + Git worktree) → Stage 4 (`Advisor · on call`) | • `blunder-guard.py --verify-chain` (SHA-256 audit chain) |

---

### 3.4. Standard Taxonomy Reference (`110.science` 46 Academic Leaves · `140.nonacademic` · `410` ↔ `481` Symmetry)

#### 3.4.1. `100.vault/110.science/` — Complete Table of `46` Canonical PMEST v2 Academic Leaves

| Upper Academic Branch (PMEST `P`) | Leaf Count | Canonical Leaf Folders (`{parent}-{seq}.{abbr}` : Discipline) |
|:---|---:|:---|
| **`111.natural-science/`**<br/>Natural Sciences (`,n_sci`) · `n_sci/<abbr>` | **`5`** | `111-001.astro` (Astronomy) · `111-002.biol` (Biology) · `111-003.chem` (Chemistry) · `111-004.earth` (Earth Science) · `111-005.phys` (Physics) |
| **`112.formal-science/`**<br/>Formal Sciences (`,f_sci`) · `f_sci/<abbr>` | **`9`** | `112-001.cs` (Computer Science) · `112-002.dec` (Decision Theory) · `112-003.dsci` (Data Science) · `112-004.gt` (Game Theory) · `112-005.info` (Information Theory) · `112-006.logic` (Logic) · `112-007.math` (Mathematics) · `112-008.stat` (Statistics) · `112-009.syst` (Systems Science) |
| **`113.applied-science/`**<br/>Applied Sciences (`,a_sci`) · `a_sci/<abbr>` | **`13`** | `113-001.actuar` (Actuarial Science) · `113-002.agri` (Agriculture) · `113-003.arch` (Architecture) · `113-004.dent` (Dentistry) · `113-005.eng` (Engineering) · `113-006.envsci` (Environmental Science) · `113-007.ergon` (Ergonomics) · `113-008.foodsci` (Food Science) · `113-009.forens` (Forensic Science) · `113-010.hsci` (Health Sciences) · `113-011.lis` (Library & Information Science) · `113-012.med` (Medicine) · `113-013.mil` (Military Science) |
| **`114.social-science/`**<br/>Social Sciences (`,s_sci`) · `s_sci/<abbr>` | **`19`** | `114-001.anthro` (Anthropology) · `114-002.archaeo` (Archaeology) · `114-003.busadm` (Public Administration) · `114-004.comm` (Communication Studies) · `114-005.crim` (Criminology) · `114-006.cultst` (Cultural Studies) · `114-007.demo` (Demography) · `114-008.devst` (Development Studies) · `114-009.econ` (Economics) · `114-010.edsci` (Education Science) · `114-011.geog` (Human Geography) · `114-012.hist` (History) · `114-013.juris` (Jurisprudence / Law) · `114-014.ling` (Linguistics) · `114-015.mgmt` (Management) · `114-016.polisci` (Political Science) · `114-017.psych` (Psychology) · `114-018.soc` (Sociology) · `114-019.socwk` (Social Work) |

#### 3.4.2. `140.nonacademic/` 4-Zone Quarantine & `410.documents/` ↔ `480.outbox/` Symmetric Architecture

| Category | Directory Path & Substructure | Data Integrity & Operating Invariants |
|:---|:---|:---|
| **Non-Academic Quarantine**<br/>(`100.vault/140.nonacademic/`) | `141.pathological-science/` · `142.junk-science/` · `143.pseudoscience/` · `144.antiscience/` | Physically isolates non-scientific claims by category so AI reasoning and RAG retrieval over `110.science` are never contaminated |
| **Immutable Binary Archive**<br/>(`400.resource/410.documents/`) | `_inbox/` (external sync mirror), `.extracted/` (OCR/STT text cache), `410-001.pdf/` .. `410-006.notebooks/` | **Copy-Only Immutability**: never move or delete synced external files in `_inbox/` — always copy into canonical slots. Binary originals are never duplicated into `941.raw` |
| **Unified Deliverable Outbox**<br/>(`400.resource/480.outbox/`) | • **`481.deliverables/`**: `481-001.pdf/`, `481-002.slides/`, `481-003.docs/`, `481-004.md/`, `481-005.notebooks/`, `481-999.log/`, `_superseded/`<br/>• **`482.github/`**: Public GitHub architecture & blueprint staging (exempt from `941.raw`) | Originals in `410` stay untouched while exactly **one verified canonical deliverable** is placed in `481`; older revisions auto-move to `_superseded/`, ensuring `0%` wrong-version dispatch |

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

### 4.2. `920.prompt/` — 15-Part Molecular Constitution (`921-700.ruskill`) · Unified Blunder SSOT (`921-300.corskill`) · 6 Skill Tiers

Instead of a single bloated prompt, knowledge is split into **6 role-specific skill folders**. In particular, `921-700.ruskill` consolidates **124 legacy standalone rules losslessly into a 15-Part Molecular Constitution (`00-index` + `01..14`)**, maximizing both context efficiency and retrieval precision.

| Subfolder | Filename Prefix | Role in `v2.0.0` Architecture |
|:---|:---|:---|
| **`921-000.cskill/`** | `,.cskill.*` | **Tool Protocol Skills**: execution manuals linked 1:1 to `912.vein/` scripts via `code_id` (auto-generated via AST parsing on `tcheck --promote`) |
| **`921-100.txskill/`** | `,.txskill.*` | **Text & Plugin Skills**: Markdown authoring formats, folder note specs, and Obsidian plugin control protocols |
| **`921-200.taskill/`** | `,.taskill.*` | **Task & Domain Skills**: browser automation, document pipelines, plugin history, public-repo sanitization (`git.public-repo-sanitize`), and operational playbooks |
| **`921-300.corskill/`** | `,.corskill.*` | **Core & Unified Blunder SSOT**: GUARDIAN principles, engineering know-how playbooks, and **per-CLI unified mistake & recurrence-prevention ledgers (`*-blunders.md`)** |
| **`921-700.ruskill/`** | `,.ruskill.constitution.00..14` | **15-Part Molecular Constitution (SSOT)**: Master Index (`00-index`) + Parts 01–14 consolidating 124 legacy rules with 100% lossless content and O(1) wikilink backward compatibility via `aliases` |
| **`921-800.wfskill/`** | `,.wfskill.*` | **Workflow Skills**: multi-step operational runbooks chaining multiple tools (`audit.ruskill-and-py-tools`, `rename`, etc.) |
| **`922.baking/` & `928.custom/`** | `,.baking.*` / `,.custom.*` | Session-entry composite prompts (`hroute` routing) and per-CLI custom system prompt mirrors |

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
| **`941.raw/`**<br/>Lossless Original Markdown Quarantine | • Lossless canonical home for all regular Markdown (`.md`) notes across `000.inbox`–`400.resource` (`221.workpaper`, `500.hub`, and `482.github` exempt)<br/>• Maintains per-domain inventory manifests (`,.raw.folders-overview.md`, `,.raw.list.<domain>.md`) with zero wikilink pollution | • `,.code-harness.raw-guard.py` (real-time relocation & `,.map.*`/`,.base.*` sync)<br/>• `gen_vault_note_from_title()` (one-click canonical note generator) |
| **`942.wiki/`**<br/>Outlink Wiki Hubs & 6 Ontology Axes | • **`942-100.overview/`**: global wiki overview, graph, lint, and synthesis hubs<br/>• **`942-200.entities/`**: auto-classified wikis across 6 PMEST ontology axes (`personality`, `space`, `target`, `matter`, `energy`, `concepts`, `code-ontology`)<br/>• **`942-300.sources/`**: external source mapping hub for `400.resource`<br/>• **`942-400.refinery/`**: refined outlink hubs per top-level domain | • **Local 3-Model CoT Wiki Manager ($0 cloud tokens)**:<br/>  1) **`Qwen3.8-4B`** (ThinkBooster DeepConf/MUR deep reasoning)<br/>  2) **`ImaJev-2B`** (ThinkBooster PRM + CePO reflective critique)<br/>  3) **`Spark-X2.6-1.7B`** (Pi-Wiki high-speed cited synthesis)<br/>• **`Harrier-OSS-v1-0.6B` (1024d) + `LanceDB` + `Jina-Reranker-v3.5` + `OpenDecider-small`**<br/>• `twiki "<query>" --top 6` · `tgrep "<query>" --top 6` |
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

## 5. `500.hub/` WeatherNext 3 Homepage & Zero-Lag Hard-Fork Obsidian Plugin Ecosystem

> **[⚡ Why Hard-Fork Isolation (`R-PLUGIN-FORK-01`) & `500.hub/` Separation Are Essential]**
> Patching community plugins in place wipes your customizations the moment you click `Update All`, and letting heavy CSS (`backdrop-filter`) or 950KB desktop bundles leak into mobile WebView causes severe rendering jank on large vaults. Full engineering details: [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md).

| Plugin / Subsystem | Tier (`R-PLUGIN-FORK-01`) | Core Architecture & Zero-Lag Invariants |
|:---|:---:|:---|
| **`vault-site-hub`**<br/>(`500.hub/` Bento Portal) | Tier A (In-House) | • Renders `500.hub/{home,today,projects,spaces,knowledge}.md` as a **Warm Obsidian Bento** 7-Section dashboard<br/>• **Free Google DeepMind WeatherNext 3 slim weather strip (~115px)**: `0` API keys, automatic **`WN3 → WN2 → OM`** fallback + 4-tier PM2.5/PM10 AQI + global city swap/search (`Seoul`, `Tokyo`, `New York`, `London`, `Paris`, `Sydney`, etc.) + `utc_offset_seconds` local-time slicing + 20-min SWR `0ms` disk cache<br/>• Strictly complies with `R-UI-01` (explicit button resets), `R-UI-04` (`0` `backdrop-filter`), `R-VSH-SCROLL-01` (no scroll jump), `R-VSH-STARTUP-01` ([`packages/homepage-hub/`](packages/homepage-hub/README.md)) |
| **`vault-file-tree` v2**<br/>(+ 34KB Mobile Split) | Tier B (Independent Fork) | • $O(\text{Folders})$ bottom-up aggregation (`<0.4ms`), PMEST v2 4-layer redundant facet elision, **`221.workpaper` 9-Kind badges (`wp-hub`–`wp-archive`)**, semantic width guard (`<=29.5` width, `0.00%` overflow), `941.raw` smart mirror drag<br/>• **34KB Native Mobile Split (`R-MOBILE-PLUGIN-OVERLAY-01`)**: permanently isolates `914.data/mobile-plugins/vault-file-tree/main.js` as a lightweight 34KB build with `0` Node/Electron dependencies |
| **`safe-startup-mediator`**<br/>(4-Layer Compositor + `:27129`) | Tier A (In-House) | • **4-Layer Zero-Lag Firewall**: event throttling (`R-SSM-NO-DROP-01` drops `0` structural events) · `4ms` frame-budget governor · compositor CSS firewall · **Ghost Bridge (`127.0.0.1:27129`)** non-intrusive reload, race-free `data.json` unload (`R-DATA-RACE-01`), and live DOM audit |
| **`llm-wiki-chat`**<br/>(`:18793` Read-Only Jail) | Tier A (In-House) | • Runs local **3-Model CoT** + `Harrier 1024d` + `Jina Reranker` inside a `sys.addaudithook` kernel-level Read-Only Jail, answering strictly with verifiable footnote citations (`[1]`, `[2]`) |
| **`vault-chronology`** & **`vault-freedraw-pdf`** | Tier B (Independent Fork) | • Dual-axis vault calendar, automated routine checks, unified right-sidebar view + 60fps PDF ink annotation (`±8` page buffer · 7-Layer `_merged.pdf` lock · 3-Way external disk merge) |
| **`memory-palace-3d`** · **`media-studio`** · **`rpg-spaced-repetition`** | Tier A (In-House) | • `.glb` 3D memory palace + RSS/HLS VOD A-B loop & timestamped media note studio + PMEST v2 FSRS/RPG spaced repetition (local AI grading + 3D palace integration) |

---

## 6. Ready-to-Use `v2.0.2` Starter Packages (`packages/`) & Catalog of 11 Universal Practical Obsidian Plugins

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
| `03` | **`vault-site-hub`** | Dashboard · UI | Flat 5-portal Warm Obsidian Bento hub (`500.hub/`) + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) slim weather strip |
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

- **8-Target Cascade Update Checklist**: ① `921-300.corskill/*-blunders.md` (pre-record incident/change) → ② `stem-leaf.yaml` & `folder-file-id-map.json` → ③ On-disk & `941.raw` file/folder names → ④ `{folder}.md` / `,.map.*` / `,.base.*` → ⑤ `912.vein/` 4-language code & `915.code-harness` → ⑥ Root/L1 `AGENTS.md` → ⑦ `921.skill` & `.agents/skills` mirrors → ⑧ `921-700.ruskill` 15-Part Molecular Constitution.

---

## 8. Dedicated `VaultCli` Shortcut Cheat Sheet (`17 + 4` Tools) & 4 Practical Interfaces

> Rather than loading thousand-line files or entire directories into cloud LLM context, **local AI, Python AST, and native Rust/Go engines surgically extract only the exact lines needed — reducing cloud token consumption by 85–95%**. Full command reference: [`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md).

| Category | Shortcut Commands | Core Behavior & Usage Examples |
|:---|:---|:---|
| **Local 3-Model CoT & Vector Search (6)** | `twiki` · `tgrep` · `hsearch` · `hsolve` · `hskill` · `hroute` | • `twiki "how 941.raw and 500.hub separation works" --top 6` ($0 local 3-Model CoT briefing)<br/>• `tgrep "dir_by_id" --top 6` (AST + LanceDB exact line-range lookup)<br/>• `hsolve "auto-heal broken outlinks" --execute` (`OpenDecider` $P \ge 0.85$ direct execution) |
| **Micro-Automation (4)** | `houtlink` · `hspec` · `hclassify` · `hcode` | • `houtlink <file> --apply --fast` (auto-populates `ids_outlink`/`code_id`)<br/>• `hclassify "Lean Math Canvas Audit" --body "..."` (auto PMEST facets & target folder) |
| **90% Token-Saving Inspection & 10-Layer Gate (7)** | `tskeleton` · `tslice` · `tid` · `tlinks` · `tsha` · `tdiff` · **`tcheck`** | • `tskeleton <file> --max-lines 80` → `tslice <file> 100:180`<br/>• `tsha <file>` (one-line SHA12 + UTF-8 no BOM + LF proof)<br/>• `tcheck <file.py> --autofix --promote` (**10-Layer static, dynamic, complexity & fuzzing promotion gate**) |
| **Polyglot & OSK Kernel Shims (4)** | **`tpoly`** · **`vhub`** · **`truskill`** · **`tfastgrep`** | • `tpoly build-all --prune-debug` (Rust `%TEMP%\vault-rs-target` + Go build & prune)<br/>• `vhub query /health` · `vhub daemons` (Go `:17940` `<2ms` query & RAM audit)<br/>• `truskill --json` (`~470ms` full Rust 15-part constitution audit) · `tfastgrep "<pattern>"` |

### 4 Practical Interface Patterns
1. **In-Obsidian Read-Only Wiki Chatbot (`llm-wiki-chat` · `:18793`)**: Answers strictly with grounded footnote citations (`[1]`, `[2]`) using local 3-Model CoT + BM25F + `LanceDB` + `Jina Reranker` inside a `sys.addaudithook` Read-Only Jail.
2. **Browser Bookmarks ↔ Vault Sync (`Search-First` Sidepanel)**: Vector bookmark search + background page ingestion + 1:1 bidirectional sync with the Obsidian folder tree.
3. **Async Remote Task Queue Bridge (`931.session/.../.remote/`)**: Submit tasks from external devices → execute via the 6-panel multi-CLI swarm → publish verified single-copy deliverables to `400.resource/480.outbox/`.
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

> **[🤝 Integration Rule: "Never mix code or servers — communicate exclusively through clean Markdown/JSON drop folders (`000.inbox` ↔ `400.resource/480.outbox`)"]**

| Boundary Dimension | [Zone A] Obsidian LLM-Wiki Autonomous Vault | [Zone B] Existing External Infra / Production Systems | Conflict-Free Guarantee |
|:---|:---|:---|:---|
| **Install Path** | Standalone local directory `<VAULT_ROOT>/` (`000.inbox` ~ `500.hub` ~ `900.maintenance`) | Existing server paths, Docker containers, NAS volumes | **`0%` directory overlap** |
| **Network Ports** | Optional loopback-only (`127.0.0.1`) high ports (`:8000`, `:9110`, `:9210`, `:11434`, `:17940`, `:18793`, `:27129` — all configurable via env vars) | Existing web servers, DBs, and reverse proxies stay untouched | **No public ports exposed · `0%` port conflicts** |
| **Data Exchange Boundary** | **Inbound**: `000.inbox/` → absorbed into `941.raw` / **Outbound**: **`400.resource/480.outbox/`** (`481.deliverables` · `482.github`) single canonical release | Drop items to index into `000.inbox/`; consume verified deliverables from `480.outbox/` | **Pure file-drop loose coupling** with zero API lock-in |
| **Fault Isolation** | Stopping Obsidian, local AI, or `vault-hub` has `0%` impact on external servers | External server maintenance or redeploys leave local vault search & editing 100% available | **`0%` cross-boundary fault propagation** |

### 9.3. Fail-Safe 4-Step Deployment Checklist (`v2.0.2`)

- [ ] **Step 1 — Fresh Clone OR Non-Destructive Existing-Vault Repatch (Immediate)**
  - **Fresh vault**: Clone `v2.0.2` into `<VAULT_ROOT>` for the standard `000.inbox` ~ `500.hub` ~ `900.maintenance` skeleton, `AGENTS.md`/`CLAUDE.md`/`GEMINI.md`, and `.agents/hooks.json`.
  - **Existing vault**: Run `scripts/repatch_existing_vault.py --target <YOUR_VAULT> --mode repatch --raw-mode hybrid_inplace --dry-run` → `--apply` (atomic snapshot + 1-command `--rollback`; see [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md)).
- [ ] **Step 2 — Enable `500.hub/` Warm Obsidian Bento Homepage & `vault-profile.json` Routing**
  - Apply [`packages/homepage-hub/`](packages/homepage-hub/README.md) to launch the 5 flat `500.hub/` portals and free WeatherNext 3 weather strip, and tailor `912-008.json/vault-profile.json` (`hybrid_inplace` or `strict_941_raw`), `921-700.ruskill`, `gen_vault_note_from_title()`, and `folder-resolver.py`.
- [ ] **Step 3 — Activate Local 3-Model CoT · Personal Spe-chan RSI · `LanceDB` · 10-Layer `tcheck`**
  - Use [`packages/ai-stack/`](packages/ai-stack/README.md) (`bootstrap-ai-stack.py --check-only`) and run **Personal Spe-chan RSI** (`912-001.py/,.py.spe-chan.personal-rsi.py --offline cycle`, see [`docs/07`](docs/07-personal-spe-chan-rsi-guide.md)) so Spe-chan learns your own vault organically with zero negative regressions. On macOS/Linux, run `913-005.sh/bootstrap-unix.sh --install-shims`.
- [ ] **Step 4 — Scale Out to 6-Panel Multi-CLI · Zero-Lag Hard-Fork Plugins · External File Pipelines (Optional)**
  - Wire up the 6-role multi-CLI workspace via [`packages/ai-stack/templates/cli-roles.yaml`](packages/ai-stack/templates/cli-roles.yaml), `llm-wiki-chat` (`:18793`), `safe-startup-mediator` (`:27129`), the isolated agent browser (`:9210`), and the `000.inbox/` ↔ `400.resource/480.outbox/` file-drop exchange boundary.
