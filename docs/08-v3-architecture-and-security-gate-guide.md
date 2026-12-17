# 08. Obsidian LLM-Wiki OS `v3.0.0` Architecture, Security Gate (`gscan`), Turbo Hybrid & Mission Control Guide

> **Language / 언어**: **English (`08-v3-architecture-and-security-gate-guide.md`, Current)** · **[한국어 (`08-v3-architecture-and-security-gate-guide.ko.md`)](08-v3-architecture-and-security-gate-guide.ko.md)**
>
> This guide documents the five flagship architectural pillars introduced in **Obsidian LLM-Wiki OS `v3.0.0`**: the universal **`v2.0.x → v3.0.0` folder taxonomy redesign**, the **`gscan` 5-layer open-source Git pre-push security gate**, **Turbo Hybrid retrieval (`bm25s` + Hub-Damped PPR + 3-Way RRF)**, the **Unified Domain Supervisor Fleet & Native Desktop Mission Control (`:17945`) blueprint**, and the **zero-loss `v2.0.x → v3.0.0` upgrade checklist**.

---

## 1. `v2.0.x → v3.0.0` Universal Folder Taxonomy Redesign

`v3.0.0` replaces the legacy `v2.0.x` lowercase top-level taxonomy with a sharper, single-responsibility domain structure built for both human clarity and deterministic AI routing — while remaining **100% backward compatible** during `--mode upgrade` via `vault-profile.json` and dual-recognition in [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py).

### 1.1. Complete `v2.0.x → v3.0.0` Domain Migration Map

| Tier | Legacy `v2.0.x` Path | Canonical `v3.0.0` Path | Core Architectural Upgrade |
|:---:|:---|:---|:---|
| **`000`** | `000.inbox/` | **`000.Inbox/`** | Flat, zero-residence intake buffer (`000.Inbox/AGENTS.md`); routes immediately to `941.raw/` or `400.Archive/410.Library/411.Crawls/`. |
| **`100`** | `100.vault/` (`110.science` .. `160.calendar`) | **`100.Atlas/`** (`110.Science`, `120.Humanities`, `130.Protoscience`, `140.Unproven`, `150.Practice`) | Enforces the **Pure Academic Worthiness Gate** (`110.Science` + `120.Humanities` strictly for verifiable theory/scholarship; applied/career/living/peer knowledge routes to `150.Practice/`; `140.Unproven/` consolidates into `141.Pseudo` + `142.Myths`; `160.calendar` retires into `200.Docket/230.Timeline/`). |
| **`200`** | `200.plan/` (`220.tasks/221.workpaper`) | **`200.Docket/`** (`210.Routine`, **`220.Work`**, `230.Timeline`) | Introduces the **3-Stage Work Pipeline** under `220.Work/`: **`221.Mats`** (immutable inputs) → **`222.Drafts`** (active WIP, `941.raw` surface-exempt, 9-Kind modularizer) → **`223.Deliverables`** (finished internal builds), alongside `210.Routine/{211.Rest,212.Upkeep,213.Health}` and `230.Timeline/`. |
| **`300`** | `300.areas/` (`310.projects`, `320.domains`) | **`300.Field/`** (`310.Focus`, `320.Lounge`) | Separates active creative/project focus (`310.Focus/{311.Projects,312.Writing,313.Creative}`) from curated long-term interests (`320.Lounge/{321.Media,322.Culture,323.Hobbies,324.Practice}`). Operational troubleshooting routes to `921-200.taskill/`. |
| **`400`** | `400.resource/` (`410.documents`, `420.source`, `430.assets`, `480.outbox`, `490.log`) | **`400.Archive/`** (`410.Library`, `420.Visuals`, `470.Finals`, **`480.Publish`**, `490.logs`) | Separates Copy-Only source libraries (`410.Library/{411.Crawls,412.Records,413.Certificates}`; `411.Crawls` surface-exempt), visual assets (`420.Visuals/{421.Captures,422.Ui-assets,423.Gallery}`), immutable final archives (`470.Finals/471.Submissions`), outbound publishing (`480.Publish/{481.Deliverables,482.Github}`; `482.Github` surface-exempt), and `490.logs/`. |
| **`500`** | `500.hub/` | **`500.Hub/`** | Flat 5-portal Warm Obsidian Bento hub (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`, `AGENTS.md`) with **Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)** and case-insensitive `500.Hub`/`500.hub` matching. |
| **`900`** | `900.maintenance/` (`921-700.ruskill`, `921-800.wfskill`) | **`900.maintenance/`** (`+ 916.tools/`, **`921-400.wfskill`**, **`921-500.utrskill`**, **`921-800.ruskill`**, `921-900.logs`) | Adds `916.tools/` plugin/UI workspace and elevates `921.skill/` to an 8-tier single skill root with **`921-500.utrskill` Umbrella Control Plane** and **`921-800.ruskill` 15-Part Molecular Constitution**. Kernel roots (`910.codey`..`940.llm-wiki`) stay lowercase on disk for seamless cross-OS `--mode upgrade`. |

### 1.2. `921-500.utrskill` Umbrella Control Plane & Governance Hierarchy

Rather than scattering pre-flight safety checklists across dozens of leaf skills, `v3.0.0` introduces **`921-500.utrskill/`** as an upper-tier umbrella control plane governing cross-cutting operational policies (pre-task verification, tool-routing boundaries, security gates, and domain supervision):

```mermaid
flowchart TD
    R["Tier 1: 921-800.ruskill<br/>15-Part Molecular Constitution (SSOT)"]
    U["Tier 2: 921-500.utrskill<br/>Umbrella Control Plane (Pre-Task &amp; Cross-Domain Policy)"]
    G["Tier 3: Root &amp; L1 Constitutions<br/>AGENTS.md · CLAUDE.md · GEMINI.md · Domain AGENTS.md"]
    S["Tier 4: Leaf Skills &amp; Entry Prompts<br/>921-000.cskill · 921-100.txskill · 921-200.taskill<br/>921-300.corskill (Blunders) · 921-400.wfskill · 922.baking"]

    R --> U --> G --> S
```

### 1.3. Parent-Driven YAML `child_numbering` & Casing Policy (`R-FOLDER-PARENT-NUM-03`)

`v3.0.0` codifies deterministic folder naming and numbering inside parent folder-note YAML frontmatter so automation scripts never guess child numbering conventions:

- **PascalCase-Parent / Lowercase-Leaf Contract**:
  - **Parent categories** (`000.Inbox`, `100.Atlas`, `110.Science`, `111.Natural-science`, `200.Docket`, `220.Work`, `221.Mats`, `300.Field`, `310.Focus`, `400.Archive`, `480.Publish`, `500.Hub`) use **PascalCase** (`First-letter-capitalized`).
  - **Numbered leaves** (`111-001.astro` .. `114-019.socwk`, `151-001.engineering` .. `151-004.research`), **`logs`** directories (`490.logs`, `919.logs`, `921-900.logs`, `939.logs`, `949.logs`), and **kernel base folders** (`900.maintenance`, `910.codey`, `920.prompt`, `930.agent`, `940.llm-wiki`) remain strictly **lowercase** for cross-platform safety on case-sensitive Linux/macOS filesystems.
- **YAML `child_numbering` Property**:
  - Category parents declare `child_numbering: "000+100"` or `"100+100"` (for coarse 100-step or 10-step structural branches).
  - Leaf containers declare `child_numbering: "001"` (for 3-digit zero-padded sequential leaves `{parent}-{seq}.{slug}`, e.g., `112-001.cs`).

---

## 2. `gscan` — 5-Layer Open-Source Git Pre-Push Security Gate

Publishing an open-source blueprint from a workstation that also hosts a private Obsidian vault carries two existential risks: (1) accidentally pushing the private vault itself or leaking personal metadata/secrets, and (2) committing with a consumer personal email instead of a GitHub `noreply` address.

`v3.0.0` ships a universal, workstation-wide **5-Layer Git Security Gate** at `900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py` (CLI shim: **`gscan`**), keeping all personal denylists strictly outside any repository under `%USERPROFILE%/.config/git/` (Windows) or `~/.config/git/` (macOS/Linux).

```mermaid
flowchart LR
    PUSH["git push / git commit / gscan ."]
    G1["Gate 1: Private Vault Kill-Switch<br/>Dynamic vault anchor check<br/>(blocks external push from personal vault)"]
    G2["Gate 2: Noreply Identity Lock<br/>Validates git config + every commit<br/>(*@users.noreply.github.com only)"]
    G3["Gate 3: Gitleaks v8<br/>Secrets + external gitleaks.personal.toml<br/>(--redact --no-banner)"]
    G4["Gate 4: TruffleHog v3<br/>Deep Git history &amp; filesystem<br/>secret verification (--fail)"]
    G5["Gate 5: Repo Public Audit<br/>Auto-chains scripts/audit_public_release.py<br/>--strict-layer5 when present"]
    PASS["PASS (exit 0) — Push Allowed"]
    BLOCK["BLOCK (exit 1) — Push Aborted<br/>+ Remediation Footer"]

    PUSH --> G1 --> G2 --> G3 --> G4 --> G5 --> PASS
    G1 -.->|violation| BLOCK
    G2 -.->|violation| BLOCK
    G3 -.->|leak| BLOCK
    G4 -.->|secret| BLOCK
    G5 -.->|audit fail| BLOCK
```

### 2.1. The 5 Enforcement Layers + Rail 9 AI Anti-Bypass

| Layer / Control | Mechanism | What It Blocks |
|:---|:---|:---|
| **Gate 1 — Private Vault Kill-Switch** | Dynamic anchor discovery (zero hardcoded usernames) | Hard-blocks any outbound push to a network remote (`https://`, `ssh://`, `git@`, `github.com`, etc.) executed from inside a private vault while still allowing local isolated TEMP test remotes. |
| **Gate 2 — Git Identity `noreply` Lock** | `_load_identity_policy()` + `_validate_identity_pair()` | Enforces `^(?:[0-9]+\+)?[A-Za-z0-9_-]+@users\.noreply\.github\.com$` on effective `git config`, `GIT_AUTHOR_*`/`GIT_COMMITTER_*` env vars, and **every outgoing commit**; blocks personal consumer email domains and banned names loaded from `~/.config/git/identity-policy.json`. |
| **Gate 3 — Gitleaks v8** | `gitleaks git/dir --config ~/.config/git/gitleaks.personal.toml --redact` | Catches API keys, tokens, PEM keys, and workstation-specific personal terms stored outside Git. |
| **Gate 4 — TruffleHog v3** | `trufflehog git/filesystem --json --fail --no-verification` | Performs deep multi-detector secret scanning across outgoing commit ranges or full repository history. |
| **Gate 5 — Auto-Chained Public Release Audit** | `scripts/audit_public_release.py --strict-layer5` | Automatically runs Layers 1, 1B, 1C, 2, 3, 4, and strict Layer 5 (`CREATE_NO_WINDOW`) whenever the target repository contains `scripts/audit_public_release.py`. |
| **Rail 9 — AI Anti-Bypass (`blunder-guard.py`)** | Native `PreToolUse` hook (`.agents/hooks.json`) | Physically denies AI agents from running `git commit/push --no-verify`, overriding `-c core.hooksPath=...`, disabling hooks, or setting personal emails in `git config`. |

### 2.2. Setup & Daily `gscan` Commands

Configure external workstation policies outside any repository (`~/.config/git/identity-policy.json` and `~/.config/git/gitleaks.personal.toml`), set a GitHub `noreply` identity, and run `gscan` before every release:

```bash
# 1) Configure safe public GitHub noreply identity (example synthetic placeholder)
git config --local user.name "YourHandle"
git config --local user.email "123456+YourHandle@users.noreply.github.com"

# 2) Check global security gate health (Gitleaks, TruffleHog, hooks, noreply identity)
python3 -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py status

# 3) Run full manual audit against the current repository (history + working tree + public audit)
python3 -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan .

# 4) Include deep TruffleHog filesystem scan
python3 -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep
```

*(On Windows PowerShell, substitute `python` for `python3`, or run the installed shim `gscan status` / `gscan .`.)*

---

## 3. Turbo Hybrid Retrieval Architecture (`bm25s` + Hub-Damped PPR + 3-Way RRF)

Large knowledge vaults suffer from two opposing retrieval failure modes: pure dense embeddings miss exact acronyms/identifiers, while standard PageRank over-promotes hub/MOC index pages that link to hundreds of notes.

`v3.0.0` introduces the **Turbo Hybrid Retrieval Architecture**, fusing three complementary signals with sub-second responsiveness and a **1-second environment rollback switch**:

```mermaid
flowchart LR
    Q["User / Agent Query"]
    T1["Track A: bm25s (mmap)<br/>Fast exact lexical &amp; acronym BM25<br/>+ mtime invalidation cache"]
    T2["Track B: Dense Vector<br/>Harrier-OSS-v1-0.6B (1024d ONNX)<br/>+ LanceDB cosine floor"]
    T3["Track C: Graph Structure<br/>SciPy CSR Hub-Damped PPR<br/>(dampens ultra-high-degree hubs)"]
    RRF["3-Way Reciprocal Rank Fusion<br/>score(d) = sum 1 / (k + rank_i(d)), k = 30"]
    RR["Cross-Encoder Rerank<br/>Jina-Reranker-v3.5"]
    OUT["Grounded Top-K Context<br/>(Zero Cloud Tokens)"]

    Q --> T1 --> RRF
    Q --> T2 --> RRF
    Q --> T3 --> RRF
    RRF --> RR --> OUT
```

### 3.1. Core Components & Mathematical Guarantees

1. **`bm25s` Memory-Mapped Lexical Index**: Replaces slow full-corpus token scans with a memory-mapped (`mmap`) sparse BM25 index cached outside the vault and invalidated deterministically via file `mtime`/size fingerprints.
2. **SciPy CSR Hub-Damped Personalized PageRank (PPR)**: Builds a Compressed Sparse Row (CSR) adjacency matrix from vault `[[wikilinks]]` and `ids_outlink` edges, seeded from lexical + dense anchor hits. Out-degree hub damping attenuates mega-hubs (like folder maps and top-level MOCs) so concrete atomic leaf notes surface cleanly.
3. **3-Way Reciprocal Rank Fusion (`RRF`, `k = 30`)**: Combines lexical (`bm25s`), dense (`Harrier-OSS-v1-0.6B` / `LanceDB`), and structural (`Hub-Damped PPR`) rankings on a scale-invariant reciprocal rank basis before optional `Jina-Reranker-v3.5` cross-encoding.
4. **Instant 1-Second Rollback Switches**:
   - `VAULT_NO_TURBO_HYBRID=1` — bypasses Turbo Hybrid (`bm25s` + Hub-Damped PPR + 3-Way RRF) immediately and falls back to the baseline OSK retrieval path.
   - Composes cleanly with `VAULT_NO_LEXICAL_SQLITE=1`, `VAULT_NO_OSK_FUSION=1`, `VAULT_NO_STALENESS_LINT=1`, and `VAULT_NO_RUST=1`.

---

## 4. Unified Domain Supervisor Fleet & Native Desktop Mission Control (`:17945`)

As an autonomous vault grows across local AI daemons, vector sync loops, multi-CLI sessions, and Obsidian plugins, ad-hoc terminal windows quickly become opaque. `v3.0.0` defines a clean, strictly loopback-isolated observability and supervision architecture:

```mermaid
flowchart TD
    subgraph FLEET["Unified Domain Supervisor Fleet (tfleet / tmaster)"]
        F1["Knowledge &amp; Wiki Supervisor<br/>(941.raw · 942.wiki · Turbo Hybrid)"]
        F2["Code &amp; Gate Supervisor<br/>(911.test · tcheck · gscan)"]
        F3["Sync &amp; Backup Supervisor<br/>(Git singleton · preop-backup · 490.logs)"]
        F4["Multi-CLI &amp; Hub Supervisor<br/>(vault-hub :17940 · RAM watchdog)"]
    end

    MC["Native Desktop Mission Control<br/>127.0.0.1:17945 (Loopback HTTP + SSE)<br/>Per-Session X-VMC-Token CSRF Guard"]
    FB["1.0x Native 2D Flowboard<br/>Zero backdrop-filter (R-UI-04)<br/>Crisp Node/Edge Live Topology"]
    VCC["vault-control-center Plugin Blueprint<br/>In-Vault Obsidian Control Surface<br/>+ Ghost Bridge (:27129)"]

    FLEET --> MC
    MC --> FB
    MC <--> VCC
```

### 4.1. Key Architectural Contracts

| Component | Port / Command | Security & Performance Contract |
|:---|:---|:---|
| **Unified Domain Supervisor Fleet** | `tfleet` / `tmaster` | Orchestrates domain-scoped health workers with bounded concurrency, unified JSON status reports, and `vault-hub` (`127.0.0.1:17940/daemons`) RAM threshold alerts (`>250 MB`). |
| **Loopback Mission Control Server** | **`127.0.0.1:17945`** | Binds strictly to `127.0.0.1` (zero LAN/WAN exposure). Every state-mutating request requires a fail-closed per-session **`X-VMC-Token` CSRF header** and validates same-origin loopback callers. |
| **1.0x Native 2D Flowboard** | Mission Control Canvas | Renders live daemon, retrieval, and supervisor topology at native `1.0x` crispness with **`0` `backdrop-filter`** (`R-UI-04`) and zero GPU compositor thrashing. |
| **`vault-control-center` Blueprint** | Obsidian Plugin Surface | Pairs Mission Control (`:17945`) with `safe-startup-mediator` Ghost Bridge (`:27129`) to inspect fleet status, trigger safe hot reloads, and monitor local AI stacks inside Obsidian without stealing OS window focus. |

---

## 5. Safe `v2.0.x → v3.0.0` Upgrade Checklist (`repatch_existing_vault.py`)

Existing `v2.0.x` vaults can upgrade to `v3.0.0` in-place **without moving a single note or renaming legacy folders prematurely**. `scripts/repatch_existing_vault.py` (`ENGINE_VERSION = "3.0.0"`) recognizes both `v3.0.0` (`000.Inbox`..`500.Hub`) and legacy `v2.0.x` (`000.inbox`..`500.hub`) top-level directories, detects `500.Hub`/`500.hub` case-insensitively, and creates an atomic SHA-256 rollback snapshot before modifying any file.

### Step 1 — Pull `v3.0.0` & Run a Read-Only Upgrade Dry-Run

```bash
# Inside your separately cloned obsidian-llm-wiki-os source repo:
git pull --ff-only

python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --with-hub \
  --plugins installed \
  --dry-run
```

*(Windows PowerShell: use `python -B -X utf8` and `"C:\Users\<USER>\Documents\<YOUR_VAULT>"`.)*

Verify in the dry-run summary:
- Legacy `v2.0.x` folders (`100.vault`, `200.plan`, `300.areas`, `400.resource`) are recognized cleanly (never deleted or moved).
- Existing `500.hub/` or `500.Hub/` user pages show `skip_preserved`.
- Existing `.obsidian/plugins/*/data.json`, `vault-profile.json` overrides, `941.raw/`, `942.wiki/`, and local models remain untouched.

### Step 2 — Apply the Upgrade (Atomic Snapshot Created Automatically)

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --with-hub \
  --plugins installed \
  --apply
```

Record the printed `Snapshot ID` (e.g., `repatch-20261218T000000Z-xxxxxx`).

### Step 3 — Run the 4-Point `v3.0.0` Verification Suite

```bash
# 1) Full 9/9 mock-vault & gscan smoke suite (from cloned source repo)
python3 -B -X utf8 tests/test_public_smoke.py

# 2) 5-Layer public release & syntax gate (from cloned source repo)
python3 -B -X utf8 scripts/audit_public_release.py --strict-layer5

# 3) Global Git Pre-Push Security Gate health check
python3 -B -X utf8 "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py" status

# 4) Vault AGENTS.md contract verification
VAULT_ROOT="$OBSIDIAN_VAULT_ROOT" python3 -B -X utf8 \
  "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.vault.agents-map.py"
```

### Step 4 — Optional Gradual Taxonomy Migration & 1-Command Rollback

- **Stay on `hybrid_inplace` (Zero Friction)**: Keep your existing `v2.0.x` or PARA folders as-is by pointing `vault-profile.json` `domains.*` to them while enjoying the full `v3.0.0` kernel, `gscan`, Turbo Hybrid, and plugin upgrades.
- **Adopt `v3.0.0` Folder Names Gradually**: When you are ready to rename `100.vault → 100.Atlas`, `200.plan → 200.Docket`, `300.areas → 300.Field`, `400.resource → 400.Archive`, or `500.hub → 500.Hub`, use `,.py.rename.folder.py` after an off-vault backup so `file_id` mappings and `941.raw` stay synchronized.
- **1-Command Byte-for-Byte Rollback**:
  ```bash
  python3 -B -X utf8 scripts/repatch_existing_vault.py \
    --target "$OBSIDIAN_VAULT_ROOT" \
    --rollback <SNAPSHOT_ID>
  ```

---

## 6. Related Documentation

- **[`02. Complete Directory Tree & Domain Catalog`](02-directory-tree-and-domain-catalog.md)** — Full `v3.0.0` folder leaf catalog (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`).
- **[`03. Automation Domains, 10-Layer tcheck & gscan`](03-python-automation-and-7layer-gate.md)** — `VaultCli` shims, 13-Rail Blunder Guard, and 27 automation domains.
- **[`06. Existing Vault Migration & Non-Destructive Repatch Guide`](06-existing-vault-migration-and-repatch-guide.md)** — Deep-dive repatch, `vault-profile.json`, and rollback manual.
- **[`07. Personal Spe-chan RSI Guide`](07-personal-spe-chan-rsi-guide.md)** — Zero-hardcoding personal recursive self-improvement engine.
- **[`scripts/README.md`](../scripts/README.md)** & **[`CHANGELOG.md`](../CHANGELOG.md)** — Release verification commands and complete `v3.0.0` release notes.
