# Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`) · v3.4.0 Zero-VRAM `$0` Free-API Cascade · 0-AI Outlink RAG v3 · 21 Zero-Telemetry Plugins & 13 CSS Snippets · YAML/PMEST Gates · 9-Layer Security (`gscan --deep`)

[![Repository](https://img.shields.io/badge/repo-obsidian--llm--wiki--os-24201c?style=flat-square)](https://github.com/BocchiChan1/obsidian-llm-wiki-os)
[![Architecture Version](https://img.shields.io/badge/version-3.4.0-e2b86b?style=flat-square)](VERSION)
[![Release Date](https://img.shields.io/badge/updated-2026--12--29-1c1916?style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-6bbf8a?style=flat-square)](LICENSE)
![Platform: Windows 10/11 · macOS · Linux](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0078d6?style=flat-square)
![Obsidian 1.7+](https://img.shields.io/badge/obsidian-1.7%2B-7c3aed?style=flat-square)
![Zero GPU Required](https://img.shields.io/badge/GPU-0%20VRAM%20%7C%20Free--API%20%2B%200--AI%20RAG-16a34a?style=flat-square)

> 🌐 **Language / 언어**: **🇺🇸 English (`README.md`, Current)** · **[🇰🇷 한국어 (`README.ko.md`)](README.ko.md)**
> 한국어 전체 문서는 [README.ko.md](README.ko.md)에서 확인하실 수 있습니다.

### ✨ Key Highlights (`Obsidian LLM-Wiki OS v3.4.0`)

- **Zero-VRAM `$0` Free-API Cascade & Local-Model Retirement (`v3.4.0` NEW)**: Retired heavy local GPU stacks (`Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`, `ollama-models.json`, `docker-compose.ai.yml`) as the primary architecture! All retrieval runs deterministically on CPU in `<50 ms` via **0-AI Quality-Ranked Outlink RAG v3** (Python + Go `vault-rag`), and all LLM inference + System-1 JSON routing runs via pure-stdlib `915.code-harness/,.code-harness.free-api-cascade.py` (**Groq Zero-Data-Retention `fast`/`balanced`/`deep` → Cerebras → OpenRouter `:free` → Google Gemini**, plus opt-in `CUSTOM_OPENAI_BASE_URL`) with [`packages/ai-stack/free-api-providers.json`](packages/ai-stack/free-api-providers.json) & [`env.free-api.example`](packages/ai-stack/env.free-api.example) ([`docs/11`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.md))
- **21 Zero-Telemetry Obsidian Plugins (`+3` New · `+4` Upgraded) & 13 Refreshed Zero-Blur CSS Snippets (`v3.4.0` NEW)**: Added **`core-perf-engine`** (`v1.2.0`), **`custom-plugin-manager`** (`v1.0.0`), and **`vault-control-center`** (`v2.0.0`); upgraded **`safe-startup-mediator`** (`v1.5.0`), **`vault-freedraw-pdf`** (`v1.1.1`), **`plugin-usage-tracker`** (`v1.2.0`), and **`llm-wiki-chat`** (`v2.0.0`); and refreshed 7 zero-blur CSS snippets under [`packages/obsidian-css/`](packages/obsidian-css/README.md) ([`packages/obsidian-plugins/`](packages/obsidian-plugins/README.md))
- **3 New Deterministic YAML & PMEST Quality Gates (`v3.4.0` NEW)**: Shipped `915.code-harness/,.code-harness.yaml-frontmatter-layout.py` (canonical YAML key order & double-quoted formatting), `912-001.py/,.py.yaml.strict-validator.py` (vault-wide YAML schema & quoting validator), and `912-001.py/,.py.yaml.pmest-master-gate.py` (PMEST v2 filename↔YAML parity & `file_id` consistency gate) — `0` LLM tokens, `0` VRAM
- **9-Layer Multi-Engine Security Gate (`gscan --deep`)**: Layered `git_multi_scanner_pkg.py` (**MongoDB Kingfisher Rust Vectorscan** + **Yelp `detect-secrets`** + **Skyscanner `whispers`** + **Google `osv-scanner`** + **CSS/SVG/Image metadata forensics**) on top of Identity Lock + Engine A (24 detectors) + Gitleaks v8 + TruffleHog v3 + `audit_public_release.py --strict-layer5` ([`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md))
- **Copy-First Shadow Centralization, Beginner Dual Guard & Starter Tier**: Shipped [`scripts/shadow_centralize.py`](scripts/shadow_centralize.py) (`discover` → Copy-Only `stage` → fail-closed `verify-cutover --require-backup`), **Dual-Guard Defense** (`blunder-guard.py` **Rail 13** + `VAULT.md` `CONSERVATIVE-GUARD-01`), **`--tier starter | standard | full`**, machine-local `vault-profile.local.json`, and bilingual [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.md)
- **2-Tier CLI Constitutions & Single Skill Root (`VAULT-SKILL-921-ONLY-01`)**: Tier-1 **[`VAULT.md`](VAULT.md)** + **6 Tier-2 CLI overlays** ([`CLAUDE.md`](CLAUDE.md) · [`GEMINI.md`](GEMINI.md) · [`CURSOR.md`](CURSOR.md) · [`CODEX.md`](CODEX.md) · [`OPENCODE.md`](OPENCODE.md) · [`GROK.md`](GROK.md)) + **7 L1 domain `*/AGENTS.md`**, `R-SKILL-LANG-01`, and `921.skill/` as the single skill root
- **Universal Folder Taxonomy, PMEST v2 Final Operators & Atlas Gates**: **`000.Inbox` · `100.Atlas` (`ATLAS-WORTHINESS-GATE-01` + `ATLAS-ACADEMIC-110-120-GATE-01` + `PURE-KNOWLEDGE-DISTILL-01` + `KOREAN-DISTILL-GATE-01`) · `200.Docket` (`220.Work/{221.Mats → 222.Drafts → 223.Deliverables}`) · `300.Field` · `400.Archive` (`410.Library`/`420.Visuals`/`470.Finals`/`480.Publish`) · `500.Hub` · `900.maintenance`**, with **Capital-First** `R-FOLDER-PARENT-NUM-01/02/03` v2 and **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`** ([`docs/04`](docs/04-pmest-v2-naming-and-bootstrap-guide.md) · [`docs/08`](docs/08-v3-architecture-and-security-gate-guide.md))
- **Non-Destructive Existing-Vault Repatch & Atomic `--rollback`**: Overlay onto fresh or existing Obsidian vaults with zero note deletion, deep-backfilled `vault-profile.json`, `--tier starter`, `--with-css`, non-destructive plugin/gitignore merging, macOS/Linux `.sh` shims, and 1-command atomic `--rollback` ([`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) · [`scripts/repatch_existing_vault.py`](scripts/repatch_existing_vault.py))
- **4-Language Polyglot Kernel & 500.Hub Bento**: Rust (`pyo3 0.29.3`, `serde_json 1.0.157`, 0 CVEs) + Go (`vault-hub :17940` + `vault-rag`) + Python + Node.js polyglot acceleration, `500.Hub/` Bento portals (free WeatherNext 3), **21 zero-telemetry Obsidian plugins**, and **13 zero-blur CSS snippets** *(Sibling privacy/adblock project: [`BocchiChan1/uguard-zero`](https://github.com/BocchiChan1/uguard-zero))*

> **[🏛️ Repository Overview | Universal Open-Source Architecture Blueprint — `obsidian-llm-wiki-os` v3.4.0]**
> A public, ready-to-adopt architecture blueprint and starter kit for turning any fresh or existing Obsidian knowledge vault into a **Zero-VRAM Autonomous LLM-Wiki OS** — combining the **`v3.4.0` Universal Folder Taxonomy (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)**, **0-AI Quality-Ranked Outlink RAG v3 (Python + Go, `<50ms`, `$0`)**, **Zero-VRAM `$0` Free-API Cascade (`Groq ZDR → Cerebras → OpenRouter Free → Gemini`)**, **Copy-First Shadow Centralization (`shadow_centralize.py`)**, **Beginner Dual Guard (`blunder-guard.py` Rail 13 + `CONSERVATIVE-GUARD-01`)**, **2-Tier CLI Constitutions (`VAULT.md` + 6 CLI overlays + 7 L1 `*/AGENTS.md`)**, **9-Layer Multi-Engine Git Security Gate (`gscan --deep` + Engine A 24-detector private-vault `pre-commit`)**, **Deterministic YAML & PMEST v2 Quality Gates**, **4-Language Polyglot Kernel (`Rust` / `Go` / `Node` / `Python` — 26 shipped top-level Python scripts + 20 core harness modules)**, **8-Tier Single Skill Root (`VAULT-SKILL-921-ONLY-01`: 7 universal starter skill cards)**, **`500.Hub/` Zero-Lag Bento Portal**, **21 Bundled Universal Zero-Telemetry Obsidian Plugins**, and **13 Curated Zero-Blur CSS Snippets**.
> - **Fresh Vault Clone**: `git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault`
> - **Repatch Existing Vault (Dry-Run First)**: `python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --with-css --plugins minimal --dry-run`
> - **For Non-Developers & Knowledge Designers**: Start immediately on any ordinary laptop (`0 GB` VRAM) using each section's **architecture diagrams, migration & security guides (`docs/06`–`11`), zero-GPU hardware spec table, and ready-made starter packages (`packages/`)**.
> - **For Engineers & System Architects**: Repatch an existing vault or clone the standard skeleton (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`), 2-tier lazy-loading constitution ([`VAULT.md`](VAULT.md) + 6 CLI overlays + 7 L1 `*/AGENTS.md`), deep-dive specifications (`docs/01`–`11`), and starter packages (`packages/`) directly to build a **self-contained autonomous knowledge vault with zero port or code conflicts (`0%`) against your existing local environment or external servers**.
> - **Release Integrity Gate**: `python -B -X utf8 scripts/audit_public_release.py --strict-layer5` + `python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep` (Kingfisher + detect-secrets + whispers + osv-scanner + Gitleaks + TruffleHog + noreply identity + 5-layer privacy, secret, polyglot syntax, structure, and Windows no-console-flash gate).

> **[📚 Deep-Dive Documentation Index & Starter Packages]**
> *Note: `docs/06`, `docs/08`, `docs/09`, `docs/10`, and `docs/11` are available in both **English** and **Korean**; `docs/01`–`05` are authored in Korean with English technical identifiers, tables, file paths, and CLI commands. Full Korean README: [`README.ko.md`](README.ko.md).*
> - **[`docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.md`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.md)** ([🇰🇷 KO](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md)) — **`v3.4.0` Guide (NEW): Zero-VRAM `$0` Free-API Cascade (Local Ollama/LanceDB Retired), 21 Zero-Telemetry Plugins (`+3` New · `+4` Upgraded), 7 Refreshed CSS Snippets & 3 Deterministic YAML/PMEST Quality Gates**
> - **[`docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)** ([🇰🇷 KO](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)) — **`v3.3.0` Guide: 9-Layer `gscan --deep` Security Stack (Kingfisher + detect-secrets + whispers + osv-scanner + Metadata), 13 Curated CSS Snippets (`packages/obsidian-css/`), 0-AI Outlink RAG v3 (Python + Go) & 1-Line Auto-Rule Nudges**
> - **[`docs/09-safe-centralization-and-beginner-guard-guide.md`](docs/09-safe-centralization-and-beginner-guard-guide.md)** ([🇰🇷 KO](docs/09-safe-centralization-and-beginner-guard-guide.ko.md)) — **`v3.2.0` Safe Centralization, Beginner Dual Guard (`Rail 13` + `CONSERVATIVE-GUARD-01`), Copy-First `shadow_centralize.py`, `--tier starter`, Multi-Contributor Zone A/B/C, Plan A/B & Free Cloud API vs Local LLM Guide**
> - **[`docs/08-v3-architecture-and-security-gate-guide.md`](docs/08-v3-architecture-and-security-gate-guide.md)** ([🇰🇷 KO](docs/08-v3-architecture-and-security-gate-guide.ko.md)) — **`v3.2.0` Architecture Guide: 2-Tier `VAULT.md` Constitutions, Folder Taxonomy (`v2 → v3.2`), Atlas Gates, `R-FOLDER-PARENT-NUM-01/02/03` v2, `gscan` 5-Layer + Engine A Security Gate, Turbo Hybrid RAG & Vault Mission Control v6.0 Blueprint**
> - **[`docs/06-existing-vault-migration-and-repatch-guide.md`](docs/06-existing-vault-migration-and-repatch-guide.md)** ([🇰🇷 KO](docs/06-existing-vault-migration-and-repatch-guide.ko.md)) — **`v3.2.0` Existing-Vault Migration, Non-Destructive Repatch, `--tier starter`, Upgrade (`v2.0.x/v3.0.0/v3.1.0→v3.2.0`), macOS/Linux Portability & Atomic Rollback Guide**
> - **[`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md)** — **Always-On Baseline System Configuration Encyclopedia** (Windows Tier 1–3 specs · `913.shell` windowless daemons · loopback port map including `:17940` Go `vault-hub` & `:17945` Mission Control v6.0 · Spe-chan local **3-Model CoT** & OSK 4-Step benchmarks · 6-panel multi-CLI · **18 shipped / 47-module reference code harness catalog** · 11 bundled universal & 3-tier hard-fork plugins)
> - **[`docs/02-directory-tree-and-domain-catalog.md`](docs/02-directory-tree-and-domain-catalog.md)** — **Complete Domain Folder & Leaf Catalog (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)** (`100.Atlas` 46 academic leaves + Worthiness & Pure Academic Gates · `200.Docket/220.Work` 3-Stage Pipeline · `300.Field` · `400.Archive/{410.Library,420.Visuals,470.Finals,480.Publish}` · `500.Hub` 5 flat portals · **`912.vein` 12 polyglot veins + `916.tools/mobile-plugins`** · **`921-500.utrskill` + `921-800.ruskill`** · `942.wiki` incl. `942-500.deep-atlas`)
> - **[`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md)** — **Universal Polyglot & Python 27 Automation Domains · `VaultCli` Cheat Sheet (incl. `gscan`) · `911.test` 10-Layer `tcheck` · 13-Rail Blunder Guard · `tpoly` & 12-Test Shadow Diff Oracle**
> - **[`docs/04-pmest-v2-naming-and-bootstrap-guide.md`](docs/04-pmest-v2-naming-and-bootstrap-guide.md)** — **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias` Naming · `R-FOLDER-PARENT-NUM-01/02/03` v2 Capital-First · Note & Permanent Folder `file_id` O(1) Resolution (`folder-resolver.py`) · Safe Rename & 8-Target Cascade Update · 4-Step Bootstrap Guide**
> - **[`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md)** — **4-Language Polyglot Acceleration (`Rust` 4-crate · `Go` `:17940` · `Node ESM` · `Python`) · OSK Kernel · Lean-Math Atomic `.canvas` Decomposer · Zero-Lag Hard-Fork Obsidian Plugin Ecosystem & Mission Control v6.0 Blueprint**
> - **[`packages/homepage-hub/README.md`](packages/homepage-hub/README.md)** — **`500.Hub/` Warm Obsidian Bento Homepage & Free Google DeepMind WeatherNext 3 (`WN3→WN2→OM`) Starter Package**
> - **[`packages/ai-stack/README.md`](packages/ai-stack/README.md)** — **Zero-VRAM 0-AI Outlink RAG v3 · `$0` Free-API Cascade (`free-api-providers.json` + `env.free-api.example`) · 10-Layer `tcheck` · 6-Role Multi-CLI One-Click Packaging**
> - **[`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md)**, **[`packages/obsidian-css/README.md`](packages/obsidian-css/README.md)** & **[`packages/spe-chan-obsidian-plugin/README.md`](packages/spe-chan-obsidian-plugin/README.md)** — **Catalog of 21 Universal Practical Obsidian Plugins, 13 Zero-Blur Curated CSS Snippets & Spechan AI Read-Only Wiki Chat Plugin (`v2.0.0`)**
> - **[`scripts/README.md`](scripts/README.md) · [`VAULT.md`](VAULT.md) / [`CLAUDE.md`](CLAUDE.md) / [`GEMINI.md`](GEMINI.md) / [`CURSOR.md`](CURSOR.md) / [`CODEX.md`](CODEX.md) / [`OPENCODE.md`](OPENCODE.md) / [`GROK.md`](GROK.md) · [`CHANGELOG.md`](CHANGELOG.md) · [`VERSION`](VERSION)** — **Repatch CLI, `shadow_centralize.py`, `gscan --deep` & 5-Layer Audit Gate, 2-Tier Root Constitutions + 7 L1 `*/AGENTS.md` & `v3.4.0` release history**

---

## 0. System & Hardware Requirements (3-Tier Deployment — Zero GPU Required)

Choose your adoption tier incrementally on any ordinary Windows, macOS, or Linux machine — **no NVIDIA GPU, Ollama, or LanceDB required across any tier (`0 GB` VRAM)**.

| Deployment Tier | Target Workload | OS · CPU · RAM | GPU · Storage | Required Runtime Stack |
|:---|:---|:---|:---|:---|
| **Tier 1 (Starter · Zero GPU)** | Standard vault skeleton · `500.Hub/` homepage · **21 zero-telemetry Obsidian plugins** & **13 CSS snippets** · 0-AI Outlink RAG v3 · YAML/PMEST quality gates | **Windows 10/11 · macOS · Linux**<br/>4-core CPU · **8GB RAM** | **No GPU required (`0 GB` VRAM)**<br/>**1–2GB SSD** | Python 3.12+ · Node 20+ · Obsidian 1.7+ |
| **Tier 2 (Recommended Standard · Free-API · Zero GPU)** | Tier 1 + **`$0` Free-API Cascade (`fast`/`balanced`/`deep` + System-1 JSON router via Groq ZDR → Cerebras → OpenRouter `:free` → Gemini)** · 10-Layer `tcheck` · 9-Layer `gscan --deep` | **Windows 11 · macOS · Linux**<br/>6–8-core CPU · **16GB RAM** | **No GPU required (`0 GB` VRAM)**<br/>**3GB SSD** | Tier 1 + Free-tier API key (`GROQ_API_KEY` etc. via env var) |
| **Tier 3 (Full Polyglot · Zero GPU)** | Tier 2 + **Rust 4-crate Coarse-FFI acceleration (`21.9x–38.6x`)** + **Go `vault-hub` (`:17940`) & `vault-rag`** + **Multi-CLI orchestration** | **Windows 11 · macOS · Linux**<br/>8–16-core CPU · **16–32GB RAM** | **No GPU required (`0 GB` VRAM)**<br/>**5GB SSD** | Tier 2 + **Rust 1.88+** · **Go 1.24+** |

> **Quick Start A — Fresh Vault (`git clone`)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault
> cd my-vault
> python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
> ```
>
> **Quick Start B — Non-Destructive Repatch onto YOUR Existing Obsidian Vault (`v3.4.0` · `--tier starter` for beginners)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git os-source
> # 1. Preview exact overlay actions (zero disk mutations by default; use --tier starter for beginners)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --tier starter --device-id "main-pc" --raw-mode hybrid_inplace --with-hub --plugins minimal --with-hooks --dry-run
> # 2. Apply safely with the same flags (creates automatic atomic snapshot for 1-command --rollback)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --tier starter --device-id "main-pc" --raw-mode hybrid_inplace --with-hub --plugins minimal --with-hooks --apply
> # 3. Copy-First Shadow Centralization for scattered legacy scripts (zero edits to originals)
> python -B -X utf8 os-source/scripts/shadow_centralize.py discover --roots "/path/to/legacy-scripts"
> # 4. Build & query 0-AI Outlink RAG v3 (<50ms, 0 VRAM, $0 tokens)
> python -B -X utf8 "/path/to/your-vault/900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py" build
> ```
> *(New to terminals or consolidating multiple machines? Start with [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.md) — includes Free Cloud API vs Local LLM matrix (`vault-profile.json` `llm.mode`). macOS / Linux users can also run `./900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh --vault "/path/to/your-vault" --install-shims`. Full walkthrough: [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md) & [`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md).)*

---

## 1. System Architecture at a Glance (`v3.4.0`)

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

    subgraph AI_ENGINE["3. Zero-VRAM 0-AI Outlink RAG v3 + $0 Free-API Cascade Layer (0 GB GPU)"]
        A1["0-AI Quality-Ranked Outlink RAG v3 (Python rag_registry_pkg + Go vault-rag · <50ms · 1-hop Graph Boost · S/A/B/C Ranking)"]
        A2["Zero-VRAM $0 Free-API Cascade (Groq ZDR fast/balanced/deep -> Cerebras -> OpenRouter :free -> Google Gemini)"]
        A3["System-1 JSON Router (decide_systemone_free) & Read-Only Wiki Jail (:18793 · sys.addaudithook · Opt-In CUSTOM_OPENAI_BASE_URL)"]
    end

    subgraph OSK_KERNEL["4. 4-Language Polyglot OSK Kernel (26 Py + 20 Core Harness) · YAML/PMEST Gates · 9-Layer Security (910.codey)"]
        K1["Rust 912-002.rs (vault-rs 4-crate · Coarse-FFI 21.9x-38.6x · 0 CVEs · Instant Rollback via VAULT_NO_RUST=1)"]
        K2["Go 912-003.go (vault-hub :17940 ~4MB heap <2ms + cmd/vault-rag) + Mission Control Blueprint (:17945)"]
        K3["Python 912-001.py (gscan --deep 9-Layer + YAML Strict Validator + PMEST Master Gate) + folder-resolver.py (100% O(1))"]
        K4["911.test 10-Layer tcheck + shadow-staging + 13-Rail Dual Guard (Rail 9 + Rail 13 Beginner/Zone Lock) + sentinel.py"]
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

## 2. Architecture Evolution & Path Consolidation History (`v1.0.0 → v2.0.x → v3.4.0`)

Evolving from `v1.0.0` through `v2.0.x` and `v3.0`–`v3.3` to **`v3.4.0` (2026-12-29)**, the vault hierarchy was distilled into a zero-VRAM, zero-overlap universal PKM operating system backed by 0-AI Outlink RAG v3, `$0` Free-API Cascade, 2-tier CLI constitutions (`VAULT.md` + 6 overlays + 7 L1 `*/AGENTS.md`), 9-layer automated pre-push security (`gscan --deep`), deterministic YAML/PMEST quality gates, and 21 zero-telemetry plugins. Every **retired path** below is guarded by `scripts/audit_public_release.py` Layer 4 and `blunder-guard.py` Rail 2.

| Evolution Axis | Legacy `v1/v2/v3.0–3.3` Path (Retired) | **`v3.4.0` Canonical Path / Architecture (2026-12-29)** | Architectural Rationale & Impact |
|:---|:---|:---|:---|
| **① Knowledge Atlas, Worthiness & Academic Gates** | `100.vault/` (`120.humanity`, `140.nonacademic` 4 zones, `150.occupation`, `160.calendar`) | **`100.Atlas/`** (`110.Science` [46 leaves], `120.Humanities`, `130.Protoscience`, `140.Unproven` [2 zones], `150.Practice` [`151.Expertise`..`154.Peers`]) | Enforces `ATLAS-WORTHINESS-GATE-01` (`REJECT_NON_INFORMATIVE` blocked; `origin_chat:` protection), `ATLAS-ACADEMIC-110-120-GATE-01` (`ACADEMIC_SCHOLARLY` vs `PRACTICAL_NON_ACADEMIC`), `PURE-KNOWLEDGE-DISTILL-01`, and `KOREAN-DISTILL-GATE-01`; `160.calendar` retired into `200.Docket/230.Timeline` |
| **② 3-Stage Work Pipeline & Output Lifecycle** | `200.plan/220.tasks/221.workpaper/` · `400.resource/480.outbox/` | **`200.Docket/220.Work/`** (`221.Mats` → `222.Drafts` → `223.Deliverables`, `RAW_EXEMPT`) → **`400.Archive/470.Finals/471.Submissions`** → **`400.Archive/480.Publish/{481.Deliverables,482.Github}`** | Clear 3-stage output boundary: completed active work (`223.Deliverables`) → read-only archived submission finals (`471.Submissions`) → public/external distribution (`481.Deliverables` external copies & `482.Github` public staging) |
| **③ 2-Tier Constitutions & Single Skill Root** | Root `AGENTS.md` · `.agents/AGENTS.md` · `500.Hub/AGENTS.md` · `.agents/skills/` · `931-001.herdr` · `914.data/mobile-plugins` | **`VAULT.md`** + **6 CLI overlays** (`CLAUDE`..`GROK`) + **7 L1 `*/AGENTS.md`** · **`VAULT-SKILL-921-ONLY-01`** (`921.skill/` only) · `931-001.multi-cli` · `916.tools/mobile-plugins` · `942-500.deep-atlas` | Eliminates duplicated root rules and stale `.agents/skills/` mirrors while enforcing `R-SKILL-LANG-01`, H3+ `PAT-SKILL-12`, and Layer-4 regression checks |
| **④ Umbrella Control Plane · `gscan` 5-Layer Security · Mission Control v6.0** | 6-tier `921.skill/` (`921-700.ruskill`, `921-800.wfskill`) · file-only PII scan · basic BM25 | **8-tier `921.skill/` (`921-500.utrskill` + `921-800.ruskill`)** · **`gscan`** (`Gitleaks` + `TruffleHog` + `noreply` lock + Rail 9) · **Turbo Hybrid (`bm25s`+PPR+RRF)** · **Vault Mission Control v6.0 Blueprint (`:17945`)** | Zero email/secret leak guarantee across every Git push, sub-50ms CPU lexical retrieval, and 14-Theme 1.0x 2D Flowboard supervision (`14-Theme ↔ 18-Utrskill`) |
| **⑤ Top-Level Bento Portal (`500.Hub`)** | `900.maintenance/950.UI/` → `500.hub/` · `500.Hub/AGENTS.md` | **`500.Hub/`** (5 flat English portals only + Blank-Page Root Guard `R-VSH-BLANK-GUARD-01`) | Case-insensitive portal matching + `:has(.vsh-portal-block .vsh-root)` CSS scoping eliminates blank-page rendering regressions |
| **⑥ Zero-VRAM Free-API Transition (`v3.4.0`)** | `packages/ai-stack/{ollama-models.json,docker-compose.ai.yml}` · local `Ollama`/`LanceDB`/`OpenDecider :8000` primary stack | **0-AI Outlink RAG v3** (`912-001.py/,.py.rag.registry-engine.py` + Go `vault-rag`) + **`$0` Free-API Cascade** (`free-api-providers.json`, `,.code-harness.free-api-cascade.py`) + **YAML/PMEST Gates** | Drops NVIDIA GPU requirement to **`0 GB` VRAM** across all 3 tiers, delivering `<50ms` deterministic retrieval + faster free cloud failover (`Groq ZDR → Cerebras → OpenRouter → Gemini`) |

---

## 3. Standard Vault Directory Tree & Domain Encyclopedia (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)

> **[Core Design Philosophy (Open-Source LLM-Wiki Standard v3.1.0)]**
> 1. **Fixed 3-Digit Numeric Prefixes + Capital-First / Lowercase-Fixed Policy (`R-FOLDER-PARENT-NUM-01/02/03` v2)**: Parent folder YAML `child_numbering` (`"001"`, `"000+100"`, `"100+100"`, `"<START>+<STEP>"`, `"decade"`, `"century"`, `"none"`, plus `child_numbering_exclude`) drives child numbering. `NNN.Slug` and `NNN-X00.Slug` folders use **Capital-First** (capitalize ONLY the first Latin letter — e.g., `111.Natural-science`, `422.Ui-assets` — NOT PascalCase); `001`/`002`/`003` unit-step leaves (`111-001.astro`, `912-001.py`) and `log`/`logs` (`490.logs`, `919.logs`) stay strictly lowercase. Kernel base folders (`900.maintenance/910.codey`..`940.llm-wiki`) retain an explicit POSIX cross-platform lowercase exemption for safe `--mode upgrade` across Windows, macOS, and case-sensitive Linux.
> 2. **Physical Separation of Surface Views vs. Raw Content (`RAW_EXEMPT_PREFIXES`)**: Surface folders (`000.Inbox`–`400.Archive`) hold only **folder notes (`{folder}.md`), auto-generated maps (`,.map.*`), database views (`,.base.*`), and L1 `AGENTS.md`**. Regular Markdown (`.md`) notes route into **`900.maintenance/940.llm-wiki/941.raw/<original-path>/`** (`200.Docket/220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `400.Archive/410.Library/411.Crawls/`, `400.Archive/480.Publish/482.Github/`, and `500.Hub/` are exempt).
> 3. **2-Tier Root Constitutions + 7 L1 `*/AGENTS.md` & Permanent Folder `file_id`**: Tier-1 [`VAULT.md`](VAULT.md) + 6 concise Tier-2 CLI overlays stay minimal while domain specifics lazy-load from ONLY the 7 L1 `*/AGENTS.md` files, and code resolves immutable folder `file_id`s in O(1) via `folder-resolver.py` + `vault-profile.json`.

### 3.1. Master Vault Directory Tree (`v3.4.0`)

```text
my-vault/ (<VAULT_ROOT> — Obsidian Autonomous LLM-Wiki OS v3.4.0)
├─ VERSION / CHANGELOG.md / LICENSE / README.md / README.ko.md  ← [Public blueprint metadata, changelog, EN/KO READMEs]
├─ VAULT.md                                      ← [Tier-1 Shared Baseline] Common multi-CLI protocol & 7-domain L1 Load Map (root AGENTS.md retired)
├─ CLAUDE.md / GEMINI.md / CURSOR.md / CODEX.md / OPENCODE.md / GROK.md  ← [Tier-2 CLI Overlays] 6 concise role-specialized CLI overlays
├─ .agents/                                      ← [Native Hook & Fork-Harness Hub — VAULT-SKILL-921-ONLY-01: NO .agents/skills/ or .agents/AGENTS.md]
│  ├─ hooks.json                                 ← Native PreToolUse/PostToolUse hook blueprint (13-Rail · Rail 9/13 Anti-Bypass · model routing)
│  ├─ agents/                                    ← Subagent definitions (leader, builder, worker, drone, search, grep, audit)
│  └─ plugins/decider-fork-harness/              ← 4-Stage Fork Layer (sharp P>=0.85 direct code vs. split session fork via Free-API System-1)
├─ .cursor/ & .obsidian/                         ← [IDE placeholder dirs (.cursor/hooks.json is optional user-created config -> ,.py.intent.constraint-gate.py) & Obsidian Plugin Ecosystem]
├─ docs/                                         ← [11 Deep-Dive Architecture, Repatch, Security, Beginner Guard & v3.4 Free-API Guides: 01–11 (06, 08–11 EN+KO)]
├─ scripts/                                      ← [Repatch CLI (`repatch_existing_vault.py`), Copy-First Shadow Centralize (`shadow_centralize.py`) & 5-Layer Audit Gate]
├─ packages/                                     ← [5 Ready-to-Use Starter, CSS & Plugin Packages]
│  ├─ homepage-hub/                              ← 500.Hub Warm Obsidian Bento CSS + layout schema + free WeatherNext 3 client
│  ├─ ai-stack/                                  ← Zero-VRAM Free-API Cascade (`free-api-providers.json` + `env.free-api.example`) · 10-Layer tcheck · 6-role CLI packaging
│  ├─ spe-chan-obsidian-plugin/                  ← Spechan AI Read-Only Wiki Chat plugin (`v2.0.0`, 0-AI RAG v3 + Free-API Cascade)
│  ├─ obsidian-plugins/                          ← 20 universal zero-telemetry Obsidian plugins (+ `llm-wiki-chat` = 21 total, Zero-GPU Tier 1)
│  └─ obsidian-css/                              ← 13 curated zero-blur scoped CSS snippets (`--with-css`)
│
├─ 000.Inbox/                                    ← [Temporary Intake] Unsorted research & quick notes (0 resident files · Flat · 000.Inbox/AGENTS.md)
│
├─ 100.Atlas/                                    ← [Permanent Knowledge Atlas] Worthiness & Pure Academic Gates (110–120) · Proto (130) · Unproven (140) · Practice (150)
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
│  ├─ 220.Work/                                  ← 3-Stage Work Pipeline (221.Mats -> 222.Drafts -> 223.Deliverables · all 3 RAW_EXEMPT)
│  └─ 230.Timeline/                              ← Daily reflections, schedules & chronological timelines
│
├─ 300.Field/                                    ← [Long-Term Focus & Curated Lounge] (300.Field/AGENTS.md)
│  ├─ 310.Focus/                                 ← Long-term focus areas (311.Projects, 312.Writing, 313.Creative)
│  └─ 320.Lounge/                                ← Curated interests & practice (321.Media, 322.Culture, 323.Hobbies, 324.Practice)
│
├─ 400.Archive/                                  ← [Immutable Archive, Visuals, Finals & Publishing] (400.Archive/AGENTS.md)
│  ├─ 410.Library/                               ← Reference corpus & records (411.Crawls [RAW_EXEMPT], 412.Records, 413.Certificates)
│  ├─ 420.Visuals/                               ← Visual & UI assets (421.Captures, 422.Ui-assets, 423.Gallery)
│  ├─ 470.Finals/                                ← Read-only archived submission finals (471.Submissions)
│  ├─ 480.Publish/                               ← [Unified External Publishing Hub] (400.Archive/480.Publish/AGENTS.md)
│  │  ├─ 481.Deliverables/                       ← Externally released canonical deliverables (separate from active 223.Deliverables)
│  │  └─ 482.Github/                             ← Public GitHub architecture & blueprint release staging (RAW_EXEMPT from 941.raw)
│  └─ 490.logs/                                  ← Unified file-activity audit log for the 400 domain
│
├─ 500.Hub/                                      ← [Top-Level UI Bento Multi-Homepage Hub] 5 flat English portals only (no subfolders/AGENTS.md · RAW_EXEMPT)
│  └─ home.md / today.md / projects.md / spaces.md / knowledge.md
│
└─ 900.maintenance/                              ← [OSK Autonomous Operating System Kernel] (900.maintenance/AGENTS.md · POSIX lowercase exemption)
   ├─ 910.codey/                                 ← 911.test (10-Layer tcheck + shadow-staging) · 912.vein (12 polyglot veins · 26 shipped top-level .py incl. gscan --deep, 0-AI RAG v3 & YAML/PMEST gates) · 913.shell · 914.data (rag-registry/) · 915.code-harness (20 shipped core modules incl. free-api-cascade & yaml-frontmatter-layout) · 916.tools/mobile-plugins · 919.logs
   ├─ 920.prompt/                                ← 921.skill (VAULT-SKILL-921-ONLY-01 8-tier SSOT: 921-500.utrskill + 921-800.ruskill + 921-300.corskill) · 922.baking · 928.custom
   ├─ 930.agent/                                 ← 931.session/931-001.multi-cli (6-role shared state) · 932.tasks · 939.logs (immutable audit log)
   └─ 940.llm-wiki/                              ← 941.raw (lossless raw notes) · 942.wiki (942-100..400 + 942-500.deep-atlas + Turbo Hybrid RAG) · 949.logs
```

---

### 3.2. Top-Level Domain Capabilities & Dedicated Tool Mapping (`000.Inbox` ~ `500.Hub`)

| Domain / Subfolder | Core Role & Operating Rules | Dedicated Tools & CLI Shortcuts |
|:---|:---|:---|
| **`000.Inbox/`**<br/>Temporary Intake | • Flat landing buffer for web crawlers, digests, and quick notes<br/>• `0` resident files invariant: routed automatically to `941.raw` or `410.Library/411.Crawls` upon classification | • `,.code-harness.raw-guard.py` (continuous watch & routing)<br/>• `hclassify "<title>" --body "..."` (auto domain & tag classification) |
| **`100.Atlas/110.Science/`**<br/>46 Canonical Academic Leaves | • Fixed **46 standard academic leaves** across Natural (5), Formal (9), Applied (13), and Social (19) Sciences<br/>• Enforces **Pure Academic Worthiness Gate** (`110`–`120` academic-only; practical/career notes route to `150.Practice`) | • `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`)<br/>• `912-005.yaml/,.yaml.stem-leaf.yaml`<br/>• `truskill` (Rust Coarse-FFI 15-part constitution audit) |
| **`100.Atlas/150.Practice/`**<br/>Applied Skills & Living | • `151.Expertise` (engineering, CLI, Obsidian, research), `152.Career`, `153.Living`, `154.Peers` | • `houtlink <file> --apply` (automatic outlink healing)<br/>• `tid <file_id>` / `vhub query "/id?q=..."` (`<2ms`) |
| **`200.Docket/`**<br/>Routines, 3-Stage Work & Timelines | • `210.Routine`: rest, upkeep, and health routines<br/>• **`220.Work` (3-Stage Pipeline — ALL 3 `RAW_EXEMPT`)**: `221.Mats` (immutable inputs) → `222.Drafts` (active WIP) → `223.Deliverables` (completed active outputs)<br/>• `230.Timeline`: daily retrospectives, calendars, and chronological logs | • `tskeleton` / `tslice` / `tsha` · `,.code-harness.raw-guard.py`<br/>• `,.py.workpaper.modularizer.py` *(blueprint)*<br/>• `,.py.canvas.lean-math-decomposer.py` *(blueprint)* |
| **`300.Field/`**<br/>Long-Term Focus & Curated Lounge | • `310.Focus`: deep projects (`311.Projects`), long-form writing (`312.Writing`), creative work (`313.Creative`)<br/>• `320.Lounge`: curated reusable media (`321`), culture (`322`), hobbies (`323`), and practice (`324`) | • `912-008.json/,.json.entity-canonical-dict.json`<br/>• `,.code-harness.raw-guard.py` (automatic surface/raw separation) |
| **`400.Archive/`**<br/>Immutable Library, Visuals & Publishing | • **`410.Library`**: crawled corpus (`411.Crawls`, `RAW_EXEMPT`), records (`412`), certificates (`413`) — **Copy-Only** immutability<br/>• **`420.Visuals`** (`421.Captures`, `422.Ui-assets`, `423.Gallery`) & **`470.Finals`** (`471.Submissions`)<br/>• **`480.Publish`**: verified external deliverables (`481.Deliverables/`) & public release staging (`482.Github/`, `RAW_EXEMPT`) | • `,.py.git.pre-push-guard.py` (`gscan` 5-layer pre-push security gate)<br/>• `,.py.outbox.map-sync.py` (publishing map sync)<br/>• `tsha <file>` (one-line SHA12 · UTF-8 · line-count proof) |
| **`500.Hub/`**<br/>Top-Level Bento Multi-Homepage | • **5 flat English portals** (`home`, `today`, `projects`, `spaces`, `knowledge` — no subfolders/digits, `RAW_EXEMPT`)<br/>• `vault-site-hub` renders Warm Obsidian Bento UI + Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`) + free **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) | • `packages/homepage-hub/` & `packages/obsidian-plugins/vault-site-hub/` (shipped starter + plugin)<br/>• `,.py.home.sync-dashboard.py` *(blueprint)* |
| **`<EXTERNAL_PRIVATE_VAULT>/`**<br/>External Isolated Security Vault | • Financial records, SSH keys, recovery codes, and personal `~/.config/git/` PII rules live strictly outside the main vault — zero exposure to Git, cloud sync, or AI hooks | • OS ACL lockdown (`icacls` / `chmod 700`)<br/>• `gscan` external `%USERPROFILE%\.config\git\` isolation |

---

### 3.3. Hidden Root System Folders (`.agents` · `.cursor` · `.obsidian`) & 2-Tier Global Constitution Lazy Loading ("Rule Rehabilitation")

> **[⚡ Why 2-Tier "Rule Rehabilitation" & `VAULT-SKILL-921-ONLY-01` Matter]**
> Stuffing thousands of lines of domain rules into one monolithic prompt file causes **Context Rot** before a single task starts, while mirroring skills into `.agents/skills/` creates drift.
> `v3.1.0` solves both in three clean layers: **① Tier-1 [`VAULT.md`](VAULT.md) holds universal invariants & the 7-domain `Load Map`, inherited by 6 concise Tier-2 CLI overlays (`CLAUDE.md`, `GEMINI.md`, `CURSOR.md`, `CODEX.md`, `OPENCODE.md`, `GROK.md`)**, **② domain specifics live strictly in 7 L1 `*/AGENTS.md` files (root `AGENTS.md`, `.agents/AGENTS.md`, and `500.Hub/AGENTS.md` are retired)**, and **③ `900.maintenance/920.prompt/921.skill/` is the single skill root (`VAULT-SKILL-921-ONLY-01` — `.agents/skills/` forbidden) enforced at runtime by native `PreToolUse` hooks (`.agents/hooks.json`)**.

| Layer | File Paths | Core Contents & Runtime Enforcement | Verification & Sync Tools |
|:---|:---|:---|:---|
| **Tier-1 Shared Baseline + 6 Tier-2 CLI Overlays**<br/>(Always auto-loaded) | [`VAULT.md`](VAULT.md) (Shared Tier-1)<br/>[`CLAUDE.md`](CLAUDE.md) · [`GEMINI.md`](GEMINI.md) · [`CURSOR.md`](CURSOR.md)<br/>[`CODEX.md`](CODEX.md) · [`OPENCODE.md`](OPENCODE.md) · [`GROK.md`](GROK.md) | • GUARDIAN, `UTF-8 no BOM + LF`, H3+ `PAT-SKILL-12`, `VAULT-SKILL-921-ONLY-01`, `R-SKILL-LANG-01`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, Atlas gates, `R-FOLDER-PARENT-NUM-01/02/03` v2, 10-Layer `tcheck`, `gscan` 5-Layer Git gate, plus the 7-domain `Load Map` | • `,.py.sync.cli.py sync`<br/>• `,.py.vault.agents-map.py` (`tagents`, `exit 0`)<br/>• `scripts/audit_public_release.py --strict-layer5` |
| **7 Per-Domain L1 Constitutions**<br/>(Loaded only when working in that domain) | `000.Inbox/AGENTS.md` · `100.Atlas/AGENTS.md`<br/>`200.Docket/AGENTS.md` · `300.Field/AGENTS.md`<br/>`400.Archive/AGENTS.md` · `400.Archive/480.Publish/AGENTS.md`<br/>`900.maintenance/AGENTS.md` | • Lazily loads **only the single L1 `AGENTS.md`** relevant to the active task (`<=80` lines, H3+ `### 1. Do` / `### 2. Don't`), slashing initial context token overhead by **90%+** | • `,.py.vault.agents-map.py` (`exit 0`)<br/>• `tests/test_public_smoke.py`<br/>• `,.py.maintenance.autonomous-loop.py` *(blueprint)* |
| **`.agents/` Hooks & 4-Stage Fork Harness** | `.agents/hooks.json`<br/>`.agents/agents/`<br/>`.agents/plugins/decider-fork-harness/`<br/>*(optional user-created `.cursor/hooks.json`)* | • **Native `PreToolUse` / `PostToolUse`**: 13-Rail `blunder-guard.py`, subagent model-routing enforcement (`enforce-hydrogen.py`), `intent.constraint-gate.py` *(Cursor IDE users can optionally create `.cursor/hooks.json` pointing to `,.py.intent.constraint-gate.py` — not pre-populated in `.cursor/`)*<br/>• **4-Stage OpenDecider**: Stage 1 (`:8000` probability $p$) → Stage 2 (`sharp` $p \ge 0.85$ direct code execution vs. `split` session fork) → Stage 3 (`search`/`grep`/`audit` 3-way parallel swarm + Git worktree) → Stage 4 (`Advisor · on call`) | • `,.py.agy.hook.blunder-guard.py --verify-chain` (SHA-256 audit chain)<br/>• `,.py.intent.constraint-gate.py` |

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
| **3-Stage Work Pipeline & Output Lifecycle**<br/>(`220.Work/` → `470.Finals/` → `480.Publish/`) | `200.Docket/220.Work/{221.Mats → 222.Drafts → 223.Deliverables}` (all 3 `RAW_EXEMPT`) → `400.Archive/470.Finals/471.Submissions` → `400.Archive/480.Publish/{481.Deliverables,482.Github}` | Clean 3-stage output boundary: completed active work (`223.Deliverables`) → read-only archived submission finals (`471.Submissions`) → externally released deliverables (`481.Deliverables`) & public GitHub staging (`482.Github`) |
| **Immutable Library & Visuals**<br/>(`400.Archive/`) | • **`410.Library/`**: `411.Crawls/` (`RAW_EXEMPT`), `412.Records/`, `413.Certificates/`<br/>• **`420.Visuals/`**: `421.Captures/`, `422.Ui-assets/`, `423.Gallery/`<br/>• **`490.logs/`**: unified `400`-domain activity logs | Originals stay untouched (`Copy-Only`) while public releases pass through `480.Publish/482.Github` and `gscan` (`Gitleaks` + `TruffleHog` + `audit_public_release.py --strict-layer5`) |

---

## 4. `900.maintenance` Core 4 Subsystems (`910` ~ `940`) · Local AI OSK Kernel · Rust/Go Polyglot · Multi-Agent CLI Spec

> **[💡 `900.maintenance` = OSK (Obsidian Space Kernel)]**
> With the UI hub promoted to top-level `500.Hub/`, `900.maintenance/` is distilled into a pure operating-system kernel of **4 tightly scoped subsystems**: **polyglot code & harness (`910.codey`), 15-part constitution, skills & unified blunders (`920.prompt`), 6-role multi-CLI collaboration (`930.agent`), and the two-layer LLM-Wiki knowledge engine (`940.llm-wiki`)**.

### 4.1. `910.codey/` — 4-Language Polyglot 12 Veins (24 Py) · 10-Layer `tcheck` · 18 Core / 47 Blueprint Code Harness · OSK

| Subfolder | Architectural Role | Core Files, Engines & Tools |
|:---|:---|:---|
| **`911.test/`**<br/>10-Layer Code Inspection & Staging Hub | • Isolated staging ground to verify new or modified scripts before promotion into `912.vein/` (`R-VEIN-01`)<br/>• **10-Layer `tcheck`**: runs `ast`/`encoding`/`ruff`/`pyflakes`/`mypy`/`bandit`/`vulture`/`pytest`/`R-PY-01..24`/`radon` (CC/MI)/`hypothesis` (path fuzzing) before 4-language auto-promotion | • `tcheck <file> [--autofix] [--promote]`<br/>• `912-001.py/,.py.test.protocol-gate.py`<br/>• `.ruff.toml` · `,.test.status.md` (`CLAIM`/`COORD` shared board) |
| **`912.vein/` (`912-001` ~ `912-012`)**<br/>12 Polyglot Code & Data Veins | • **`912-001.py/` (26 shipped top-level Python scripts + subpackages)**: Python orchestration, 0-AI Outlink RAG v3 (`rag.registry-engine.py` + `rag_registry_pkg/`), YAML & PMEST gates (`,.py.yaml.strict-validator.py`, `,.py.yaml.pmest-master-gate.py`), `gscan --deep` + Engine A + 9-layer multi-scanner (`git_multi_scanner_pkg.py`), `VaultCli`, `agents-map`, instant `VAULT_NO_RUST=1` fallback<br/>• **`912-002.rs/`**: **Rust 4-crate workspace** (`vault-core`/`vault-audit`/`vault-cli`/`vault-accel` PyO3 Coarse-FFI delivering **`21.9x–38.6x` speedup**, `pyo3 0.29.3`, `serde_json 1.0.157`, `0` CVEs, external `%TEMP%\vault-rs-target` enforced)<br/>• **`912-003.go/`**: **Zero-dependency Go control plane** (`vault-hub.exe` on `127.0.0.1:17940`, ~4MB heap, `<2ms` cache queries + `cmd/vault-rag/` sub-50ms 0-AI RAG CLI)<br/>• **`912-004.mjs/`**: Node.js ESM workspace *(shipped ESM client in `packages/homepage-hub/weathernext3-client.mjs`; mobile build pipeline blueprint in `docs/05`)*<br/>• **`912-005.yaml/` ~ `912-012.csv/`**: YAML contracts (`agents-map.yaml`, `stem-leaf.yaml`), prompt fragments, HTML, JSON (`vault-profile.template.json`, 4-Ring & 1-line nudge templates, permanent folder `file_id` map), Bases, RAG bundles, NPZ, CSV | • `tpoly build-all --prune-debug` (`912-001.py/,.py.polyglot.build-and-prune.py`)<br/>• `vhub query /health` · `vhub daemons` · `truskill` · `tfastgrep`<br/>• `,.py.git.pre-push-guard.py` (`gscan --deep`) · `,.py.rag.registry-engine.py`<br/>• `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py`<br/>• `,.py.rename.vault.py` · `,.py.rename.folder.py` |
| **`913.shell/`**<br/>Windowless Launchers & Schedulers | • Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` invisible wrappers (and POSIX `sh` in `913-005.sh/`) guaranteeing **`0` console window flashes** | • `913-001.bat/` ~ `913-006.icon/` (`913-004.ps1/,.ps1.bootstrap-windows.ps1`, `913-005.sh/bootstrap-unix.sh`) |
| **`914.data/` & `916.tools/`**<br/>0-AI RAG Shards · Optional Models · 34KB Mobile Plugins | • **`914.data/` dual layout (auto-detected)**: holds 0-AI RAG shards (`rag-registry/`) plus optional local models (`914-009.onnx/` / `onnx/` protected in `.gitignore` + `repatch_existing_vault.py`)<br/>• **`916.tools/mobile-plugins/`**: workspace for Android WebView-ready **34KB native split mobile plugin** (`R-MOBILE-PLUGIN-OVERLAY-01`, relocated from `914.data/mobile-plugins/`) | • `,.py.rag.registry-engine.py build` (0-AI Outlink RAG v3 shards)<br/>• `,.mjs.mobile-plugins.build-and-test.mjs` *(blueprint)* |
| **`915.code-harness/`**<br/>**20 Shipped Core Harness Modules** | • **20 shipped core modules in this repo**: `free-api-cascade.py` (Zero-VRAM `$0` Groq ZDR/Cerebras/OpenRouter/Gemini router + `decide_systemone_free`), `yaml-frontmatter-layout.py` (canonical YAML key order & double-quoted formatting), `folder-resolver.py` (**`100%` O(1)** permanent folder `file_id` resolution, `~1.6µs/call`), `sentinel.py`, `safety-governor.py`, `raw-guard.py`, `yaml.py` (`gen_vault_note_from_title()`), `file-tracker.py`, `file-resolver.py`, `decider-engine.py`, `harrier-decider.py`, `helper.py`, `id.py`, `lookup-paths.py`, `model-lifecycle.py`, `preop-backup.py`, `registry-lock.py`, `registry.py`, `test-gate.py`, `variable.py` | • `,.code-harness.free-api-cascade.py`<br/>• `,.code-harness.yaml-frontmatter-layout.py`<br/>• `,.code-harness.folder-resolver.py`<br/>• `,.code-harness.sentinel.py` · `,.code-harness.safety-governor.py`<br/>• `,.code-harness.raw-guard.py` · `,.code-harness.yaml.py` |
| **`919.logs/`**<br/>Audit, Snapshot & Execution Logs | • Daemon logs, `tcheck` reports, `repatch-snapshots/`, SHA-256 hash-chained `blunder-guard` audit logs, and compliance penalty ledger (excluded via `.gitignore`) | • `,.json.cli-punishment-ledger.json` · `repatch-snapshots/` |

---

### 4.2. `920.prompt/` — 8-Tier Single Skill Root (`921-500.utrskill` Umbrella · `921-800.ruskill` 15-Part Constitution · `921-300.corskill` Blunder SSOT)

Instead of a single bloated prompt, knowledge is split into **8 role-specific skill folders**. Authority flows from **`921-800.ruskill` (15-Part Molecular Constitution)** → **`921-500.utrskill` (Umbrella Control Plane)** → root/CLI instructions → task & command sub-skills (`921-000`–`921-400`).

| Subfolder | Filename Prefix | Role in `v3.1.0` Architecture (`VAULT-SKILL-921-ONLY-01`) |
|:---|:---|:---|
| **`921-000.cskill/`** | `,.cskill.*` | **Tool Protocol Skills**: execution manuals linked 1:1 to `912.vein/` scripts via `code_id` (auto-generated via AST parsing on `tcheck --promote`) |
| **`921-100.txskill/`** | `,.txskill.*` | **Text & Plugin Skills**: Markdown authoring formats, folder note specs, and Obsidian plugin control protocols |
| **`921-200.taskill/`** | `,.taskill.*` | **Task & Domain Skills**: browser automation, document pipelines, plugin history, public-repo sanitization (`git.public-repo-sanitize`), and operational playbooks |
| **`921-300.corskill/`** | `,.corskill.*` | **Core & Unified Blunder SSOT**: GUARDIAN principles, engineering know-how playbooks, and **per-CLI unified mistake & recurrence-prevention ledgers (`*-blunders.md`)** |
| **`921-400.wfskill/`** | `,.wfskill.*` | **Workflow Skills**: multi-step operational runbooks chaining multiple tools (`audit.ruskill-and-py-tools`, `rename`, etc.) |
| **`921-500.utrskill/`** | `,.utrskill.*` | **Umbrella Control Plane**: top-level domain umbrella skills binding each of the 14 Mission Control v6.0 themes (`14-Theme ↔ 18-Utrskill`) to operational playbooks and invariants |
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

### 4.4. `940.llm-wiki/` — Two-Layer Knowledge Engine (`941.raw` · `942.wiki`) · 0-AI Outlink RAG v3 & `$0` Free-API Cascade

| Subfolder | Core Functionality & Automation | Dedicated Tools & Zero-VRAM AI Stack |
|:---|:---|:---|
| **`941.raw/`**<br/>Lossless Original Markdown Quarantine | • Lossless canonical home for all regular Markdown (`.md`) notes across `000.Inbox`–`400.Archive` (`RAW_EXEMPT_PREFIXES`: `220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `411.Crawls`, `500.Hub`, `482.Github`)<br/>• Maintains per-domain inventory manifests (`,.raw.folders-overview.md`, `,.raw.list.<domain>.md`) with zero wikilink pollution | • `,.code-harness.raw-guard.py` (real-time relocation & `,.map.*`/`,.base.*` sync)<br/>• `gen_vault_note_from_title()` · `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py` |
| **`942.wiki/`**<br/>Outlink Wiki Hubs & 0-AI Outlink RAG v3 | • **`942-100.overview/`**: global wiki overview, graph, lint, and synthesis hubs<br/>• **`942-200.entities/`**: auto-classified wikis across 6 PMEST ontology axes (`personality`, `space`, `target`, `matter`, `energy`, `concepts`) + `code-ontology`<br/>• **`942-300.sources/`**: external source mapping hub for `400.Archive`<br/>• **`942-400.refinery/`**: refined outlink hubs per top-level domain<br/>• **`942-500.deep-atlas/`**: deep cross-domain atlas synthesis hub | • **0-AI Outlink RAG v3 (`<50ms`, `$0`, `0` VRAM)**: `,.py.rag.registry-engine.py` + `rag_registry_pkg/` + Go `cmd/vault-rag/` (bilingual S/A/B/C quality ranking, 1-hop graph boost, `similar`/`dupes`/`atlas`)<br/>• **Zero-VRAM `$0` Free-API Cascade**: `,.code-harness.free-api-cascade.py` (**Groq ZDR `fast`/`balanced`/`deep` → Cerebras → OpenRouter `:free` → Google Gemini**, plus `decide_systemone_free` System-1 router & opt-in `CUSTOM_OPENAI_BASE_URL`) |
| **`949.logs/`** | • Records LLM-Wiki compiler build status, latency, and token-savings telemetry | • `,.py.llm-wiki.engine.py status` |

#### Cloud CLI Harness vs. Zero-VRAM 0-AI Outlink RAG v3 · `$0` Free-API Cascade Comparison

| Dimension | ① Coding CLI Harness (`Leader`–`Peon`) | ② 0-AI Outlink RAG v3 · `$0` Free-API Cascade · Polyglot OSK Harness |
|:---|:---|:---|
| **Primary Role** | Complex system design, multi-language implementation, deep fact-checking, long-form reports | **Sub-50ms deterministic retrieval across massive vaults & skills**, YAML/PMEST quality validation, System-1 JSON triage, read-only cited Q&A |
| **Cost & Hardware** | Uses your preferred coding CLI (cut 85–95% via `trag`/`tskeleton`/`tslice`) | **`$0` API cost · `0 GB` VRAM (runs on any CPU-only laptop)** |
| **Core Components** | • `VAULT.md` + 6 CLI overlays + 7 L1 `*/AGENTS.md` & 15-Part Molecular Constitution<br/>• Native `PreToolUse` **13-Rail `blunder-guard.py`** + model-routing enforcement + `intent.constraint-gate.py`<br/>• **`safety-governor.py`** + **`sentinel.py`** + **`tcheck`** (10-Layer promotion gate) | • **0-AI Outlink RAG v3**: `,.py.rag.registry-engine.py` + Go `vault-rag` (`<50ms`, 1-hop boost, `similar`/`dupes`/`atlas`)<br/>• **Zero-VRAM Free-API Cascade**: Groq ZDR (`gpt-oss-20b` / `qwen3.8-27b` / `gpt-oss-120b`) → Cerebras → OpenRouter `:free` → Gemini + opt-in `CUSTOM_OPENAI_BASE_URL`<br/>• **Deterministic YAML/PMEST Gates**: `yaml-frontmatter-layout.py` · `yaml.strict-validator.py` · `yaml.pmest-master-gate.py`<br/>• **Polyglot Acceleration**: Rust `vault-rs` (`21.9x–38.6x`) + Go `vault-hub` (`:17940`, `<2ms`) |

---

## 5. `500.Hub/` WeatherNext 3 Homepage & Zero-Lag Hard-Fork Obsidian Plugin Ecosystem

> **[⚡ Why Hard-Fork Isolation (`R-PLUGIN-FORK-01`) & `500.Hub/` Separation Are Essential]**
> Patching community plugins in place wipes your customizations the moment you click `Update All`, and letting heavy CSS (`backdrop-filter`) or 950KB desktop bundles leak into mobile WebView causes severe rendering jank on large vaults. Full engineering details: [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md).

| Plugin / Subsystem | Tier (`R-PLUGIN-FORK-01`) | Core Architecture & Zero-Lag Invariants |
|:---|:---:|:---|
| **`vault-site-hub`**<br/>(`500.Hub/` Bento Portal) | Tier A (In-House · Bundled) | • Renders `500.Hub/{home,today,projects,spaces,knowledge}.md` as a **Warm Obsidian Bento** 7-Section dashboard<br/>• **Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)**: `:has(.vsh-portal-block .vsh-root)` CSS scoping + `try/catch` render fallback + case-insensitive `500.Hub` matching<br/>• **Free Google DeepMind WeatherNext 3 slim weather strip (~115px)**: `0` API keys, automatic **`WN3 → WN2 → OM`** fallback + 4-tier PM2.5/PM10 AQI + global city swap/search + 20-min SWR `0ms` disk cache ([`packages/homepage-hub/`](packages/homepage-hub/README.md)) |
| **`vault-file-tree` v2** *(blueprint)*<br/>(+ 34KB Mobile Split) | Tier B (Independent Fork) | • $O(\text{Folders})$ bottom-up aggregation (`<0.4ms`), PMEST v2 4-layer redundant facet elision, **`220.Work` pipeline badges**, semantic width guard (`<=29.5` width, `0.00%` overflow), `941.raw` smart mirror drag<br/>• **34KB Native Mobile Split (`R-MOBILE-PLUGIN-OVERLAY-01`)**: persistent scroll-top preservation on folder toggle, folder CRUD menus, `0` Node/Electron dependencies |
| **`safe-startup-mediator`**<br/>(4-Layer Compositor + `:27129`) | Tier A (In-House · Bundled) | • **4-Layer Zero-Lag Firewall**: event throttling (`R-SSM-NO-DROP-01` drops `0` structural events) · `4ms` frame-budget governor · compositor CSS firewall · **Ghost Bridge (`127.0.0.1:27129`)** non-intrusive reload, race-free `data.json` unload (`R-DATA-RACE-01`), and live DOM audit |
| **`llm-wiki-chat`**<br/>(`:18793` Read-Only Jail · `v2.0.0`) | Tier A (In-House · Bundled) | • Runs **0-AI Outlink RAG v3** + **Zero-VRAM `$0` Free-API Cascade** inside a `sys.addaudithook` kernel-level Read-Only Jail, answering strictly with verifiable footnote citations (`[1]`, `[2]`) |
| **`vault-chronology`** & **`vault-freedraw-pdf`** *(blueprint)* | Tier B (Independent Fork) | • Dual-axis vault calendar, automated routine checks, unified right-sidebar view + 60fps PDF ink annotation (`±8` page buffer · 7-Layer `_merged.pdf` lock · 3-Way external disk merge) |
| **`media-studio`** *(bundled)* · **`memory-palace-3d`** & **`rpg-spaced-repetition`** *(blueprint)* | Tier A (In-House) | • RSS/HLS VOD A-B loop & timestamped media note studio (`packages/obsidian-plugins/media-studio/`) + reference blueprints for `.glb` 3D memory palace and PMEST v2 FSRS/RPG spaced repetition |

---

## 6. Ready-to-Use `v3.4.0` Starter Packages (`packages/`) & Catalog of 21 Universal Practical Obsidian Plugins

No need to build everything from scratch — drop in any of the 5 modular starter packages (**21 universal zero-telemetry Obsidian plugins** + **13 curated zero-blur CSS snippets**) right away on any GPU-free machine:

### 6.1. Package Index (`packages/`)

| Package Path | Included Assets | Quick Verification Command |
|:---|:---|:---|
| **[`packages/homepage-hub/`](packages/homepage-hub/README.md)** | `home-layout-schema.json` (7-Section Bento schema) · `styles.warm-obsidian.css` (`R-UI-01`/`R-UI-04` compliant) · `weathernext3-client.mjs` (standalone free `WN3→WN2→OM` + AQI + Geocoding + SWR client) · `manifest.starter.json` | `node --check packages/homepage-hub/weathernext3-client.mjs` |
| **[`packages/ai-stack/`](packages/ai-stack/README.md)** | `free-api-providers.json` · `env.free-api.example` · `pyproject.toml` · `requirements-ai.txt` · `bootstrap-ai-stack.py` · `templates/{hooks.json,cli-roles.yaml,gitleaks.vault-secrets-only.toml}` · `policies/universal_code_guards.json` | `python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only` |
| **[`packages/spe-chan-obsidian-plugin/`](packages/spe-chan-obsidian-plugin/README.md)** | **Spechan AI Read-Only Wiki Chat Obsidian Plugin (`v2.0.0`)** (`manifest.json`, `main.js`, `styles.css` — 0-AI Outlink RAG v3 + Zero-VRAM `$0` Free-API Cascade + Read-Only Jail) | `node --check packages/spe-chan-obsidian-plugin/main.js` |
| **[`packages/obsidian-plugins/`](packages/obsidian-plugins/README.md)** | **Catalog of 21 Universal Practical Obsidian Plugins** (`20` plugins in this directory + `llm-wiki-chat` above = `21` total; Zero-GPU Tier 1 installation guide & Zero-Lag compliance spec) | `node --check <plugin-dir>/main.js` |
| **[`packages/obsidian-css/`](packages/obsidian-css/README.md)** | **13 Curated Zero-Blur CSS Snippets** (`plugin.perf-compositor-guard.css`, `style.home-bento.css`, `theme.color-tone.preset.css`, `style.hide-yaml.css`, etc.) | `python -B -X utf8 scripts/repatch_existing_vault.py --with-css --dry-run` |

### 6.2. Summary of the 21 Universal Practical Obsidian Plugins

*(Full catalog with platform matrix: [`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md))*

| # | Plugin ID | Category | Key Features & Everyday Utility |
|:---:|:---|:---|:---|
| `01` | **`core-perf-engine`** *(NEW `v1.2.0`)* | Performance · Engine | Adaptive idle-frame governor, layout-thrash prevention, and workspace responsiveness optimizer for large vaults |
| `02` | **`custom-plugin-manager`** *(NEW `v1.0.0`)* | Plugin Ops · Profiles | Profile-driven plugin group switcher, batch enable/disable presets, and startup diagnostics |
| `03` | **`vault-control-center`** *(NEW `v2.0.0`)* | Control · Governance | Unified sidebar command center for vault health checks, governance routines, and multi-CLI status |
| `04` | **`safe-startup-mediator`** *(`v1.5.0`)* | Performance · Ops | 4-Layer Zero-Lag compositor firewall, `4ms` frame governor, Split-Brain auto-healer, Ghost Bridge (`:27129`, OFF by default) |
| `05` | **`vault-freedraw-pdf`** *(`v1.1.1`)* | PDF · Ink Studio | All-in-one PDF ink drawing, color-coded callout quotes, vector crops, annotation merging & clean text extraction |
| `06` | **`vault-file-tree`** *(`v3.0.0`)* | Navigation · Tree | High-speed dual-pane folder & file tree with `941.raw` mirror drag routing and adaptive signal-noise filtering |
| `07` | **`vault-chronology`** *(`v2.0.0`)* | Timeline · Schedule | Activity & timeline chronology sidebar with Primary/Feed/Noise tiering and humanized note titles |
| `08` | **`vault-ui-core`** *(`v1.1.0`)* | UI · OS Shield | Unified Windows `CF_HDROP` drag-out, collapsible status bar, and compositor-safe UX guards |
| `09` | **`theme-color-presets`** *(`v1.0.0`)* | Themes · Presets | Instant Dark/Light color tone presets (`Warm Amber`, `Slate Cool Blue`), live CSS preview, opt-in bridge (OFF by default) |
| `10` | **`vault-upstream-patches`** *(`v1.0.0`)* | Safety · Sentinel | Verifies upstream plugin safety patches, fork coexistence, and `plugin.perf-compositor-guard.css` health |
| `11` | **`graph-tag-selector`** *(`v1.0.0`)* | Graph · Filter | Lightweight interactive multi-tag slice filter panel for Obsidian Graph View |
| `12` | **`media-studio`** | Media · Study | Unified RSS video & HLS VOD player, YouTube No-Cookie embed, `#t=start,end` A-B loop, floating PiP & timestamp insertion |
| `13` | **`vault-site-hub`** | Dashboard · UI | Flat 5-portal Warm Obsidian Bento hub (`500.Hub/`) + Blank-Page Root Guard + free **WeatherNext 3** (`WN3→WN2→OM`) weather strip |
| `14` | **`llm-wiki-chat`** *(`v2.0.0`)* | AI Wiki · Chat | **Spechan AI** Read-Only Jail (`:18793`) sidebar chat powered by 0-AI Outlink RAG v3 + Zero-VRAM `$0` Free-API Cascade |
| `15` | **`empty-save-guard`** *(`v1.1.0`)* | Data Protection | Blocks accidental `0B` wipes and `>85%` Markdown body collapses with instant reload-from-disk recovery |
| `16` | **`maintenance-filter`** *(`v1.0.0`)* | Navigation · Filter | Independently hides `900.maintenance` and `941.raw` across Search, Quick Switcher, Link Suggest, Graph & Backlinks |
| `17` | **`plugin-usage-tracker`** *(`v1.2.0`)* | Diagnostics | Locally tracks real plugin usage frequency alongside startup cost to spot unused plugins (zero external telemetry) |
| `18` | **`native-os-file-drag`** | OS Integration | Standalone Windows `CF_HDROP` drag-out helper (also unified inside `vault-ui-core`) |
| `19` | **`pdf-power-enhancer`** | PDF · Research | Standalone 5-color PDF quote palette & vector crops (also expanded inside `vault-freedraw-pdf`) |
| `20` | **`media-speed-controller`** | Media Controls | Standalone precision playback-speed control (`0.5x`–`5.0x`, also integrated in `media-studio`) |
| `21` | **`status-bar-collapse`** | Layout Guard | Standalone collapsible status bar overflow guard (also unified inside `vault-ui-core`) |

---

## 7. Self-Describing `PMEST v2 + UDC` File Naming & Permanent `file_id` Safe Rename

### 7.1. PMEST v2 Filename Formula (`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`)
```text
,{UpperP},,{LowerP}[{Target}][~{Space}][;{Matter}][!{Energy}][={Time}][@{Method_or_InfoKind}][${Alias}].{role_type}.md
```

| Order | Symbol | Facet Name (YAML Property) | Semantics (What Goes Here) | Universal Examples |
|:---:|:---:|:---|:---|:---|
| **1** | **`,`** / **`,,`** | **P (Personality)** · `personality: ["upper", "lower"]` | Top-level discipline/domain and sub-discipline | `,f_sci,,cs` · `,a_sci,,eng` · `,n_sci,,astro` |
| **2** | **`{ }`** | **Target (Named Entity)** · `target: ["..."]` | Technology, project, OSS repo, person, or standard (`entity-canonical-dict.json`) | `{transformer}` · `{linux}` · `{python+rust}` |
| **3** | **`~`** | **S (Space)** · `space: ["..."]` | Country, organization, platform, or source venue | `~arxiv` · `~kernel` · `~github` |
| **4** | **`;`** | **M (Matter)** · `matter: ["..."]` | 1–2 reusable hub concepts (`-` single-concept kebab never split, `&` intersection `∩`, `+` union `∪`; `_` forbidden) | `;attention-mechanism` · `;dyson-swarm&game-model` |
| **5** | **`!`** | **E (Energy)** · `energy: ["..."]` | Action, process, problem resolution, or function (`-` kebab, `&`, `+`; `_` forbidden) | `!benchmark` · `!bug-fix` · `!deploy` |
| **6** | **`=`** | **T (Modular Time)** *(optional)* | Chronological anchor for time-indexed notes | `=2026-12-18` |
| **7** | **`@`** | **Method / Info Kind** · `method: ["..."]` | `@comparative`, `@structural`, `@case_study`, `@spec`, `@guide`, `@review` (omitted on ordinary notes; `theme`/`analysis`/`summary` retired) | `@comparative` · `@spec` · `@guide` |
| **8** | **`$`** | **Alias / Subtitle** (`PMEST-ALIAS-SLOT-01`) | Non-tag descriptive subtitle / disambiguator (`-` kebab-case; **0 pollution** into `matter:`, `energy:`, or `tags:`) | `$mercury-disassembly` · `$bill-progress` |
| **9** | **`.note.md`** | **Role Type** · `type: ["note"]` | Single-element role (`len(type) == 1`); standard literature notes end in `.note.md` | `.note.md` · `.cskill.md` · `.rule.md` |

- **Complete Examples**: `,n_sci,,astro;dyson-swarm&game-model$mercury-disassembly.note.md` · `,f_sci,,cs{transformer}~arxiv;attention-mechanism!benchmark@comparative.note.md` · `,a_sci,,eng{linux}~kernel;scheduler!bug-fix@spec.note.md`
- **4 Intra-Facet Operators (`PMEST-KEBAB-AMP-DOLLAR-01`)**: **`-`** single-concept kebab-case (NEVER split into tokens on YAML parse), **`&`** intersection (`∩`), **`+`** alphabetically sorted union (`∪`), **`_`** reserved strictly for proper-noun entities, domain codes (`,f_sci`), and `@case_study` (`;matter`/`!energy`/`$alias` forbid `_`).
- **Automated Generator**: `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`) generates the compliant filename, YAML frontmatter, outlinks, and `file_id` in one call.

### 7.2. Note & Permanent Folder `file_id` O(1) Safe Rename & 8-Target Cascade Update Matrix

| Safeguard | Core Tools / Mechanism | Integrity Guarantee |
|:---|:---|:---|
| **① 10-Char Immutable Note `file_id`** | `registry.register-path.py` · `file-tracker.py` · `tid` · `vhub` | Tracks the latest path in O(1) via hash table even after sweeping renames or cross-folder moves |
| **② Permanent Folder `file_id` Resolution (`100%`)** | `folder-resolver.py` + `,.json.folder-file-id-map.json` + shared 4-language/plugin API | **`0` hardcoded folder path literals** in code — renaming any folder breaks zero scripts (`~1.6µs/call`) |
| **③ Transactional Safe Rename** | `,.py.rename.folder.py` · `,.py.rename.vault.py` · `,.code-harness.preop-backup.py` *(plus `rename.guardian.py` / `outlink-healer.py` blueprint extensions)* | External pre-op backup → single-pass longest-match rewrite → topologically sorted moves → SHA-256 rollback manifest → `0-stale` verification |

- **8-Target Cascade Update Checklist**: ① `921-300.corskill/*-blunders.md` (pre-record incident/change) → ② `stem-leaf.yaml` & `folder-file-id-map.json` → ③ On-disk & `941.raw` file/folder names → ④ `{folder}.md` / `,.map.*` / `,.base.*` → ⑤ `912.vein/` 4-language code & `915.code-harness` → ⑥ `VAULT.md` / 6 CLI overlays / 7 L1 `*/AGENTS.md` → ⑦ `921.skill` (`VAULT-SKILL-921-ONLY-01`: `921-500.utrskill` + sub-skills) → ⑧ `921-800.ruskill` 15-Part Molecular Constitution.

---

## 8. Dedicated `VaultCli` Shortcut Cheat Sheet (`17 + 5` Tools) & 4 Practical Interfaces

> Rather than loading thousand-line files or entire directories into cloud LLM context, **local AI, Python AST, and native Rust/Go engines surgically extract only the exact lines needed — reducing cloud token consumption by 85–95%**. Full command reference: [`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md).

| Category | Shortcut Commands | Core Behavior & Usage Examples |
|:---|:---|:---|
| **0-AI RAG v3 · Free-API Cascade · YAML/PMEST Gates (`v3.4.0`)** | `trag` (`vault-rag`) · `free-api-cascade` · `yaml.strict-validator` · `yaml.pmest-master-gate` | • `trag search "security gate" --min-grade A` (`<50ms`, `$0` tokens, `0` VRAM)<br/>• `free-api-cascade --ask "..." --tier fast --json-mode` (Groq ZDR → Cerebras → OpenRouter → Gemini)<br/>• `,.py.yaml.strict-validator.py` & `,.py.yaml.pmest-master-gate.py` (deterministic YAML & PMEST parity checks) |
| **Micro-Automation (4)** | `houtlink` · `hspec` · `hclassify` · `hcode` | • `houtlink <file> --apply --fast` (auto-populates `ids_outlink`/`code_id`)<br/>• `hclassify "Lean Math Canvas Audit" --body "..."` (auto PMEST facets & target folder) |
| **90% Token-Saving Inspection & 10-Layer Gate (7)** | `tskeleton` · `tslice` · `tid` · `tlinks` · `tsha` · `tdiff` · **`tcheck`** | • `tskeleton <file> --max-lines 80` → `tslice <file> 100:180`<br/>• `tsha <file>` (one-line SHA12 + UTF-8 no BOM + LF proof)<br/>• `tcheck <file.py> --autofix --promote` (**10-Layer static, dynamic, complexity & fuzzing promotion gate**) |
| **Polyglot, Security & OSK Kernel Shims (5)** | **`tpoly`** · **`vhub`** · **`truskill`** · **`tfastgrep`** · **`gscan`** | • `tpoly build-all --prune-debug` (Rust `%TEMP%\vault-rs-target` + Go build & prune)<br/>• `vhub query /health` · `vhub daemons` (Go `:17940` `<2ms` query & RAM audit)<br/>• `truskill --json` · `tfastgrep "<pattern>"` · **`gscan <repo> --deep`** (5-Layer Git Pre-Push Security Gate: Gitleaks + TruffleHog + `noreply` lock) |

### 4 Practical Interface Patterns
1. **In-Obsidian Read-Only Wiki Chatbot (`llm-wiki-chat` `v2.0.0` · `:18793`)**: Answers strictly with grounded footnote citations (`[1]`, `[2]`) using **0-AI Outlink RAG v3** + **Zero-VRAM `$0` Free-API Cascade** inside a `sys.addaudithook` Read-Only Jail.
2. **Browser Bookmarks ↔ Vault Sync (`Search-First` Sidepanel)**: Vector bookmark search + background page ingestion + 1:1 bidirectional sync with the Obsidian folder tree.
3. **Async Remote Task Queue Bridge (`931.session/.../.remote/`)**: Submit tasks from external devices → execute via the 6-panel multi-CLI swarm → publish verified single-copy deliverables to `400.Archive/480.Publish/`.
4. **Dedicated Isolated Agent Browser (`:9210/mcp` · CDP `:9110`)**: 100% profile and process isolation from your daily browser (`R-SAFE-14`, zero focus stealing).

---

## 9. Always-On Baseline System Configuration · External Infrastructure Loose Coupling · 4-Step Deployment Roadmap

### 9.1. Always-On Baseline Summary (Details: [`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md))

| Layer | Recommended Components (Daemons · Ports · Tools) | Core Operating Invariants |
|:---|:---|:---|
| **OS · Windowless Daemons · Schedulers** | `VaultCli` 17+5 commands · Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` / POSIX `systemd`·`launchd` | `0` console window flashes · kernel named-mutex singletons prevent duplicate launches and Commit Charge exhaustion |
| **0-AI RAG · Free-API Cascade · Go Hub** | **0-AI Outlink RAG v3** (`trag` / Go `vault-rag`) · **`$0` Free-API Cascade** (`Groq ZDR → Cerebras → OpenRouter → Gemini`) · **Go `vault-hub :17940`** · Optional Read-Only Jail `:18793` | `0 GB` VRAM · `$0` cloud cost · `<50ms` deterministic search · Go `~4MB` heap `<2ms` serving *(local Ollama/LanceDB retired as primary stack)* |
| **Multi-CLI · 15-Part Constitution · Hooks** | 6-role panels (`Leader`–`Peon`) · `Alt+M` live steer · `.agents/hooks.json` 13-Rail `blunder-guard` · `sync.cli.py` | Unidirectional sync from `921.skill` SSOT · `COMPLIANCE_BLOCKED` penalty gate enforcing dual `921-300.corskill` + `921.skill` capture on mistakes |
| **Obsidian · 3-Tier Hard-Forks** | `500.Hub/` 5 portals (`vault-site-hub` + free WeatherNext 3) · `vault-file-tree` v2 (+ 34KB mobile in `916.tools/mobile-plugins`) · `safe-startup-mediator` (`:27129`) | `R-PLUGIN-FORK-01` prevents update overwrites · `R-UI-04` enforces `0` `backdrop-filter` · preserves Electron `Partitions` |
| **Sync · Security Vault** | Git singleton daemon + P2P/cloud mirror (`_inbox` Copy-Only) + external `zstd` pre-op snapshots + `<EXTERNAL_PRIVATE_VAULT>` AES-256 | Sensitive keys and certificates stay physically outside the main vault (`0%` Git or AI exposure) |

### 9.2. Loose Coupling Matrix with External Infrastructure (`0%` Port & Code Conflicts)

> **[🤝 Integration Rule: "Never mix code or servers — communicate exclusively through clean Markdown/JSON drop folders (`000.Inbox` ↔ `400.Archive/480.Publish`)"]**

| Boundary Dimension | [Zone A] Obsidian LLM-Wiki Autonomous Vault | [Zone B] Existing External Infra / Production Systems | Conflict-Free Guarantee |
|:---|:---|:---|:---|
| **Install Path** | Standalone local directory `<VAULT_ROOT>/` (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`) | Existing server paths, Docker containers, NAS volumes | **`0%` directory overlap** |
| **Network Ports** | Optional loopback-only (`127.0.0.1`) high ports (`:8000`, `:9110`, `:9210`, `:11434`, `:17940`, `:17945`, `:18793`, `:27129` — all configurable via env vars) | Existing web servers, DBs, and reverse proxies stay untouched | **No public ports exposed · `0%` port conflicts** |
| **Data Exchange Boundary** | **Inbound**: `000.Inbox/` → absorbed into `941.raw` / **Outbound**: **`400.Archive/480.Publish/`** (`481.Deliverables` · `482.Github`) single canonical release | Drop items to index into `000.Inbox/`; consume verified deliverables from `480.Publish/` | **Pure file-drop loose coupling** with zero API lock-in |
| **Fault Isolation** | Stopping Obsidian, local AI, or `vault-hub` has `0%` impact on external servers | External server maintenance or redeploys leave local vault search & editing 100% available | **`0%` cross-boundary fault propagation** |

### 9.3. Fail-Safe 4-Step Deployment Checklist (`v3.4.0`)

- [ ] **Step 1 — Fresh Clone OR Non-Destructive Existing-Vault Repatch / `v2/v3.x → v3.4.0` Upgrade (Immediate)**
  - **Fresh vault**: Clone `v3.4.0` into `<VAULT_ROOT>` for the standard `000.Inbox` ~ `500.Hub` ~ `900.maintenance` skeleton, `VAULT.md` + 6 CLI overlays (`CLAUDE.md`..`GROK.md`) + 7 L1 `*/AGENTS.md`, 7 starter skill cards, and `.agents/hooks.json`.
  - **Existing vault**: Run `scripts/repatch_existing_vault.py --target <YOUR_VAULT> --mode repatch --tier starter --device-id main-pc --raw-mode hybrid_inplace --with-hooks --with-css --dry-run` → `--apply` (or `--mode upgrade` from `v2.0.x`/`v3.x`; atomic snapshot + 1-command `--rollback`; see [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.md), [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.md) & [`docs/11`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.md)).
- [ ] **Step 2 — Enable `500.Hub/` Warm Obsidian Bento Homepage, `vault-profile.json` & `gscan` Pre-Push Gate**
  - Apply [`packages/homepage-hub/`](packages/homepage-hub/README.md) to launch the 5 flat `500.Hub/` portals and free WeatherNext 3 weather strip, and tailor `912-008.json/vault-profile.json`, `921-500.utrskill`, `921-800.ruskill`, `folder-resolver.py`, and `gscan` (`912-001.py/,.py.git.pre-push-guard.py`).
- [ ] **Step 3 — Activate 0-AI Outlink RAG v3 · Zero-VRAM Free-API Cascade · 10-Layer `tcheck`**
  - Use [`packages/ai-stack/`](packages/ai-stack/README.md) (`bootstrap-ai-stack.py --check-only`) and run **0-AI Outlink RAG v3** (`912-001.py/,.py.rag.registry-engine.py build`, see [`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)). On macOS/Linux, run `913-005.sh/bootstrap-unix.sh --install-shims`.
- [ ] **Step 4 — Scale Out to 6-Panel Multi-CLI · Mission Control v6.0 Blueprint (`:17945`) · Zero-Lag Hard-Fork Plugins (Optional)**
  - Wire up the 6-role multi-CLI workspace via [`packages/ai-stack/templates/cli-roles.yaml`](packages/ai-stack/templates/cli-roles.yaml), `llm-wiki-chat` (`:18793`), `safe-startup-mediator` (`:27129`), the isolated agent browser (`:9210`), and the `000.Inbox/` ↔ `400.Archive/480.Publish/` file-drop exchange boundary.
