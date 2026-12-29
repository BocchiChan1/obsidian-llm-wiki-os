# 08. Obsidian LLM-Wiki OS `v3.2.0` Architecture, 2-Tier Constitutions, Atlas Gates, Security Gate (`gscan` + Engine A), Turbo Hybrid & Mission Control v6.0 Guide

> **Language / 언어**: **English (`08-v3-architecture-and-security-gate-guide.md`, Current)** · **[한국어 (`08-v3-architecture-and-security-gate-guide.ko.md`)](08-v3-architecture-and-security-gate-guide.ko.md)**
>
> This guide documents the architectural pillars of **Obsidian LLM-Wiki OS `v3.2.0`**: the **2-Tier CLI Constitution (`VAULT.md` + 6 CLI overlays + 7 L1 `*/AGENTS.md` + `VAULT-SKILL-921-ONLY-01`)**, the **`v2.0.x → v3.2.0` Universal Folder Taxonomy & 3-Stage Output Boundary**, the **Atlas Worthiness, Pure Academic & Distillation Gates**, **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`**, **`R-FOLDER-PARENT-NUM-01/02/03` v2**, the **`gscan` 5-layer Git security gate + Engine A (`git_secret_guard_pkg.py`) + Rail 13 Dual Guard**, **Turbo Hybrid retrieval (`bm25s` + Hub-Damped PPR + 3-Way RRF)**, the **Vault Mission Control v6.0 Architecture Blueprint (`:17945`)**, and the **zero-loss `v2.0.x / v3.0.0 / v3.1.0 → v3.2.0` upgrade checklist**. (For beginner centralization, Plan A/B, and `shadow_centralize.py`, see [`docs/09`](09-safe-centralization-and-beginner-guard-guide.md).)

---

## 1. `v2.0.x → v3.1.0` Universal Folder Taxonomy, 2-Tier Constitutions & Governance Gates

`v3.1.0` replaces the legacy `v2.0.x` lowercase top-level taxonomy and retires duplicated root/hub/skill-mirror files (`AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `.agents/skills/`) — while remaining **100% backward compatible** during `--mode upgrade` via `vault-profile.json` and dual-recognition in [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py).

### 1.1. Complete `v2.0.x → v3.1.0` Domain Migration Map & 3-Stage Output Boundary

| Tier | Legacy `v2.0.x` / `v3.0` Path | Canonical `v3.1.0` Path | Core Architectural Upgrade |
|:---:|:---|:---|:---|
| **Root** | `AGENTS.md` · `.agents/AGENTS.md` · `.agents/skills/` | **`VAULT.md`** + **6 Tier-2 CLI overlays** (`CLAUDE`..`GROK`) + **7 L1 `*/AGENTS.md`** | 2-tier inheritance eliminates root duplication; **`VAULT-SKILL-921-ONLY-01`** establishes `921.skill/` as the single skill root; **`R-SKILL-LANG-01`** standardizes Protocol English + bilingual `aliases:` + `translate_policy: "keep-ko"`. |
| **`000`** | `000.inbox/` | **`000.Inbox/`** | Flat, zero-residence intake buffer (`000.Inbox/AGENTS.md`); routes immediately to `941.raw/` or `400.Archive/410.Library/411.Crawls/`. |
| **`100`** | `100.vault/` (`110.science` .. `160.calendar`) | **`100.Atlas/`** (`110.Science`, `120.Humanities`, `130.Protoscience`, `140.Unproven`, `150.Practice`) | Enforces `ATLAS-WORTHINESS-GATE-01`, `ATLAS-ACADEMIC-110-120-GATE-01`, `PURE-KNOWLEDGE-DISTILL-01`, and `KOREAN-DISTILL-GATE-01`; `160.calendar` permanently retired into `200.Docket/230.Timeline/`. |
| **`200`** | `200.plan/` (`220.tasks/221.workpaper`) | **`200.Docket/`** (`210.Routine`, **`220.Work`**, `230.Timeline`) | **3-Stage Work Pipeline** under `220.Work/` (all 3 `RAW_EXEMPT`): **`221.Mats`** (immutable inputs) → **`222.Drafts`** (active WIP, 9-Kind modularizer) → **`223.Deliverables`** (**Output Stage 1**: completed active work). `230.Timeline/` owns daily reflections, schedules, and chronological timelines. |
| **`300`** | `300.areas/` (`310.projects`, `320.domains`) | **`300.Field/`** (`310.Focus`, `320.Lounge`) | Separates active creative/project focus (`310.Focus/{311.Projects,312.Writing,313.Creative}`) from curated long-term interests (`320.Lounge/{321.Media,322.Culture,323.Hobbies,324.Practice}`). Operational troubleshooting routes to `921-200.taskill/`. |
| **`400`** | `400.resource/` (`410.documents`, `420.source`, `430.assets`, `480.outbox`, `490.log`) | **`400.Archive/`** (`410.Library`, `420.Visuals`, `470.Finals`, **`480.Publish`**, `490.logs`) | Copy-Only source libraries (`411.Crawls` `RAW_EXEMPT`), visuals (`420.Visuals`), **Output Stage 2** (`470.Finals/471.Submissions`: read-only archived submission finals), and **Output Stage 3** (`480.Publish/{481.Deliverables,482.Github}`: external release deliverables & public GitHub staging, `482.Github` `RAW_EXEMPT`). |
| **`500`** | `500.hub/` · `500.Hub/AGENTS.md` | **`500.Hub/`** | Flat 5-portal Warm Obsidian Bento hub (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` ONLY — `500.Hub/AGENTS.md` retired) with **Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`)** and case-insensitive `500.Hub`/`500.hub` matching. |
| **`900`** | `900.maintenance/` (`914.data/mobile-plugins`, `921-700.ruskill`, `921-800.wfskill`, `931-001.herdr`) | **`900.maintenance/`** (`912-001.py/` 24 shipped scripts, `915.code-harness/` 18 shipped core modules / 47-module blueprint, `914.data/` dual `{914-009.onnx,914-010.lance}` & `{onnx,lance}` auto-detect, `916.tools/mobile-plugins`, `921-400.wfskill`, `921-500.utrskill`, `921-800.ruskill`, `931-001.multi-cli`, `942-500.deep-atlas`) | Relocates mobile plugin staging to `916.tools/mobile-plugins/`, deduplicates `931-001.herdr` into `931-001.multi-cli/`, adds `942-500.deep-atlas/`, auto-detects both numbered and unnumbered `914.data/{onnx,lance}`, and keeps kernel roots (`910.codey`..`940.llm-wiki`) lowercase under an explicit POSIX cross-platform exemption. |

- **3-Stage Output Lifecycle Boundary**:
  1. **Stage 1 — `200.Docket/220.Work/223.Deliverables/`**: Completed active work outputs finished inside the working pipeline (still editable/iterated while the work stream is open).
  2. **Stage 2 — `400.Archive/470.Finals/471.Submissions/`**: Read-only archived submission finals frozen for historical audit once formally submitted.
  3. **Stage 3 — `400.Archive/480.Publish/`**: External & public distribution hub — `481.Deliverables/` holds verified externally released canonical deliverables (distinct from active internal `223.Deliverables/`), and `482.Github/` stages public open-source GitHub repositories gated by `gscan`.

### 1.2. 2-Tier CLI Constitutions, `VAULT-SKILL-921-ONLY-01` & Authority Hierarchy

Rather than duplicating rules across root files or mirroring skills into `.agents/skills/`, `v3.1.0` enforces a clean 4-level authority chain and H3+ heading floor (`PAT-SKILL-12`):

```mermaid
flowchart TD
    R["Tier 1 Authority: 921-800.ruskill<br/>15-Part Molecular Constitution (SSOT)"]
    U["Tier 2 Authority: 921-500.utrskill<br/>Umbrella Control Plane (18 Ultra Skills &amp; Pre-Task Policy)"]
    G["Tier 3 Authority: 2-Tier Root Constitutions<br/>VAULT.md (Shared Baseline) -&gt; 6 Overlays (CLAUDE · GEMINI · CURSOR · CODEX · OPENCODE · GROK)"]
    S["Tier 4 Authority: 7 L1 Domain AGENTS.md &amp; Sub-Skills<br/>000..400/480.Publish/900 AGENTS.md · 921-000..400 (Single Root: VAULT-SKILL-921-ONLY-01) · 922.baking"]

    R --> U --> G --> S
```

### 1.3. Atlas Worthiness, Pure Academic & Distillation Gates + `PMEST-KEBAB-AMP-DOLLAR-01`

1. **Atlas Quality & Routing Gates**:
   - **`ATLAS-WORTHINESS-GATE-01`**: Classifies incoming knowledge into `REJECT_NON_INFORMATIVE` (blocked across ALL of `100.Atlas/`, including `150.Practice/` — rejects chat banter, AI refusals, one-off price/availability queries, and ephemeral CSS/debug roundtrips), `PRACTICAL_NON_ACADEMIC`, and `ACADEMIC_SCHOLARLY`. Automated quarantine applies strictly to `origin_chat:` ingested notes so user-authored notes and `@catalog` entries are always protected.
   - **`ATLAS-ACADEMIC-110-120-GATE-01`**: Admits only `ACADEMIC_SCHOLARLY` theory, proofs, algorithms, mechanisms, and scholarly criticism into `110.Science/` and `120.Humanities/`; routes `PRACTICAL_NON_ACADEMIC` guides (exam logistics, OS/CLI tips, daily/hobby playbooks) to `150.Practice/` or `300.Field/320.Lounge/`.
   - **`PURE-KNOWLEDGE-DISTILL-01` & `KOREAN-DISTILL-GATE-01`**: Strips conversational debate turns, speaker names, and AI meta-critique into clean encyclopedic H3/H4 knowledge (and distills English-heavy dumps into natural Korean knowledge notes when configured), leveraging `$0` Groq S0 ZDR synthesis (`0 MiB` local GPU).
2. **`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`**:
   - Formula: `,{P1},,{P2}[{target}][~{space}][;{matter}][!{energy}][={time}][@{method}][${alias}].{role_type}.md`
   - **`-`** = single-concept kebab-case NEVER split into tokens (`;national-security-law` → `matter: ["national-security-law"]`, `!bug-fix` → `energy: ["bug-fix"]`).
   - **`&`** = intersection (`∩`, `;dyson-swarm&game-model` → `matter: ["∩", "dyson-swarm", "game-model"]`).
   - **`+`** = alphabetically sorted union (`∪`, `{python+rust}`).
   - **`_`** = proper-noun entities, domain codes (`,f_sci`), and `@case_study` only (`;matter`/`!energy`/`$alias` forbid `_`).
   - **`$alias`** (`PMEST-ALIAS-SLOT-01`): non-tag subtitle/disambiguator slot placed after `@method` (`$mercury-disassembly`, `$bill-progress`) with **zero pollution** into `matter:`, `energy:`, or `tags:`.

### 1.4. Parent-Driven YAML `child_numbering` & Capital-First v2 Policy (`R-FOLDER-PARENT-NUM-01/02/03` v2)

`v3.1.0` codifies deterministic folder naming and numbering inside parent folder-note YAML frontmatter so automation scripts never guess child numbering or casing:

- **Capital-First & Lowercase-Fixed Contract (`R-FOLDER-PARENT-NUM-03` v2)**:
  - **Capital-First (Single First Latin Letter ONLY — NOT PascalCase)**: 3-digit domain/section folders (`NNN.Slug`) and 100-step hyphenated folders (`NNN-X00.Slug`, `sub_num % 100 == 0`) capitalize **only the first Latin letter** of the slug — e.g., `000.Inbox`, `100.Atlas`, `111.Natural-science`, `200.Docket`, `220.Work`, `422.Ui-assets`, `480.Publish`, `500.Hub`.
  - **Lowercase-Fixed**: All `001`/`002`/`003` unit-step hyphen leaf folders (`NNN-MMM.slug`, `sub_num % 100 != 0` — e.g., `111-001.astro`, `151-001.engineering`, `912-001.py`) and ALL `log`/`logs` folders (`490.logs`, `919.logs`, `921-900.logs`, `939.logs`, `949.logs`) stay strictly lowercase.
  - **Explicit POSIX Cross-Platform Lowercase Exemption**: Kernel base folders under `900.maintenance/` (`910.codey`, `911.test`, `912.vein`, `913.shell`, `914.data`, `915.code-harness`, `916.tools`, `920.prompt`, `921.skill`, `930.agent`, `940.llm-wiki`, `941.raw`, `942.wiki`) remain lowercase on disk for seamless `--mode upgrade` parity across Windows, macOS, and case-sensitive Linux.
- **Complete Parent YAML `child_numbering` Specification (`R-FOLDER-PARENT-NUM-02`)**:
  - `"001"`: 3-digit sequential leaves (`PPP-001`, `PPP-002`, `PPP-003` — e.g., `111`–`114`, `151.Expertise`, `912.vein`).
  - `"000+100"`: 100-step zero-indexed tiers (`PPP-000`, `PPP-100`, `PPP-200` — e.g., `921.skill`).
  - `"100+100"`: 100-step one-indexed tiers (`PPP-100`, `PPP-200`, `PPP-300` — e.g., `942.wiki`).
  - `"<START>+<STEP>"`: custom start and step (e.g., `"101+1"`, `"201+1"`, `"000+1"`).
  - `"decade"` (`XX1..XX9`, e.g., `220.Work`, `910.codey`) & `"century"` (`X10..X90`, e.g., `200.Docket`, `900.maintenance`).
  - `"none"` + optional `child_numbering_exclude: [...]`: explicitly disables automatic child numbering or excludes specific helper directories.

---

## 2. `gscan` — 5-Layer Open-Source Git Pre-Push Security Gate

Publishing an open-source blueprint from a workstation that also hosts a private Obsidian vault carries two existential risks: (1) accidentally pushing the private vault itself or leaking personal metadata/secrets, and (2) committing with a consumer personal email instead of a GitHub `noreply` address.

`v3.1.0` (introduced in `v3.0.0`) ships a universal, workstation-wide **5-Layer Git Security Gate** at `900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py` (CLI shim: **`gscan`**), keeping all personal denylists strictly outside any repository under `%USERPROFILE%/.config/git/` (Windows) or `~/.config/git/` (macOS/Linux).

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
| **Engine A — Private-Vault `pre-commit` & `audit-tracked` (`git_secret_guard_pkg.py`)** | 24 deterministic secret detectors + forbidden secret filenames (`.env*`, `*.pem`, `*.key`, `vault-profile.local.json`) + `packages/ai-stack/templates/gitleaks.vault-secrets-only.toml` | Closes the private-vault `pre-commit` gap fail-closed: blocks actual API keys, tokens, and secret files from entering local vault Git history without false-blocking ordinary private notes or local paths (`audit-tracked` audits every tracked file). |
| **Rail 9 & Rail 13 — AI Anti-Bypass & Beginner Dual Guard (`blunder-guard.py`)** | Native `PreToolUse` hook (`.agents/hooks.json`, cross-CLI: Claude/Gemini/Cursor/Codex/OpenCode) | Blocks `git --no-verify` / `core.hooksPath` tampering (Rail 9) AND enforces `protected_zones`, `contributor_zones` (Zone A/B/C), destructive commands (`rm -rf`, `schtasks`, `robocopy /MIR`, `rsync --delete`), and plaintext secret writes (`MultiEdit` included) with bilingual Plan A/B guidance (Rail 13). |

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

# 5) Audit every tracked file in the repository with Engine A (24 secret detectors)
python3 -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py audit-tracked .
```

*(On Windows PowerShell, substitute `python` for `python3`, or run the installed shim `gscan status` / `gscan .`.)*

---

## 3. Retrieval Architecture (`v3.4.0` 0-AI Outlink RAG v3 Default & Legacy Turbo Hybrid Reference)

> **v3.4.0 Update (`2026-12-29`)**: Local heavy model / vector DB dependencies (`Ollama`, `LanceDB`, `Harrier-OSS-v1-0.6B`, `Jina-Reranker-v3.5`, `OpenDecider :8000`) are **retired as the primary stack**. Everyday search runs deterministically on CPU in `<50 ms` at **0 VRAM / $0 tokens** via **0-AI Outlink RAG v3** (`912-001.py/,.py.rag.registry-engine.py` + Go `912-003.go/cmd/vault-rag/`), paired with the **Zero-VRAM `$0` Free-API Cascade** (`915.code-harness/,.code-harness.free-api-cascade.py`). See [`docs/11`](11-v34-free-api-architecture-21plugins-and-yaml-gates.md) for full details. The section below is retained as historical design reference for hybrid lexical+graph fusion.

Large knowledge vaults suffer from two opposing retrieval failure modes: pure dense embeddings miss exact acronyms/identifiers, while standard PageRank over-promotes hub/MOC index pages that link to hundreds of notes.

`v3.1.0` (introduced in `v3.0.0`) provides the **Turbo Hybrid Retrieval Architecture**, fusing three complementary signals with sub-second responsiveness and a **1-second environment rollback switch**:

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

## 4. Unified Domain Supervisor Fleet & Vault Mission Control v6.0 (`:17945`) *(Architecture Blueprint / Local App)*

As an autonomous vault grows across local AI daemons, vector sync loops, multi-CLI sessions, and Obsidian plugins, ad-hoc terminal windows quickly become opaque. `v3.1.0` specifies **Vault Mission Control v6.0** as a strictly loopback-isolated observability and supervision **architecture blueprint / local desktop app** (note: this repository documents the architectural contract and does not bundle a compiled desktop binary):

```mermaid
flowchart TD
    subgraph FLEET["Unified Domain Supervisor Fleet (tfleet / tmaster · 14-Theme &lt;-&gt; 18-Utrskill)"]
        F1["Knowledge &amp; Wiki Supervisors<br/>(941.raw · 942.wiki · 942-500.deep-atlas · Turbo Hybrid)"]
        F2["Code &amp; Gate Supervisors<br/>(911.test · tcheck · gscan)"]
        F3["Sync &amp; Backup Supervisors<br/>(Git singleton · preop-backup · 490.logs)"]
        F4["Multi-CLI &amp; Hub Supervisors<br/>(vault-hub :17940 · RAM watchdog)"]
    end

    MC["Vault Mission Control v6.0 (Local App / Blueprint)<br/>127.0.0.1:17945 (Loopback HTTP + SSE)<br/>Per-Session X-VMC-Token CSRF · POST /api/action/cancel"]
    FB["14-Theme 1.0x Obsidian Native 2D Flowboard<br/>Zero-Lag CSS Hover Spotlight · Zero backdrop-filter (R-UI-04)<br/>14-Theme &lt;-&gt; 18-Utrskill Live Binding"]
    VCC["vault-control-center Plugin Blueprint<br/>In-Vault Obsidian Control Surface<br/>+ Ghost Bridge (:27129)"]

    FLEET --> MC
    MC --> FB
    MC <--> VCC
```

### 4.1. Vault Mission Control v6.0 Architectural Contracts *(Blueprint / Local App)*

| Component | Port / Endpoint / Command | Security & Performance Contract |
|:---|:---|:---|
| **Unified Domain Supervisor Fleet** | `tfleet` / `tmaster` | Orchestrates domain-scoped health workers across **14 Themes ↔ 18 Umbrella Skills (`921-500.utrskill`)** with bounded concurrency, unified JSON status snapshots, and `vault-hub` (`127.0.0.1:17940/daemons`) RAM alerts (`>250 MB`). |
| **Loopback Mission Control v6.0 Server** | **`127.0.0.1:17945`**<br/>`POST /api/action/cancel` | Binds strictly to `127.0.0.1` (zero LAN/WAN exposure). Every state-mutating request enforces a fail-closed per-session **`X-VMC-Token` CSRF header** and supports deterministic job cancellation via `POST /api/action/cancel`. |
| **14-Theme 1.0x Obsidian Native 2D Flowboard** | Mission Control Canvas | Renders live daemon, retrieval, and supervisor topology across 14 domain themes at crisp native `1.0x` scale with a **zero-lag CSS hover spotlight** and **`0` `backdrop-filter`** (`R-UI-04`). |
| **`vault-control-center` Blueprint** | Obsidian Plugin Surface | Pairs Mission Control v6.0 (`:17945`) with `safe-startup-mediator` Ghost Bridge (`:27129`) to inspect fleet status, cancel runaway runs, and trigger safe hot reloads inside Obsidian without stealing OS window focus. |

---

## 5. Safe `v2.0.x / v3.0.0 / v3.1.0 → v3.2.0` Upgrade Checklist (`repatch_existing_vault.py`)

Existing `v2.0.x`, `v3.0.0`, and `v3.1.0` vaults can upgrade to `v3.2.0` in-place **without moving a single note or renaming legacy folders prematurely**. `scripts/repatch_existing_vault.py` (`ENGINE_VERSION = "3.2.0"`) recognizes both `v3.x` (`000.Inbox`..`500.Hub`) and legacy `v2.0.x` (`000.inbox`..`500.hub`) top-level directories, deep-backfills new `v3.2.0` `vault-profile.json` keys (`zones`, `safety`, `device`, `display_aliases`, `llm`) while preserving every user override, creates machine-local `vault-profile.local.json`, non-destructively installs any missing `VAULT.md` + 6 CLI overlays + 7 canonical L1 `*/AGENTS.md` + 3 starter skill cards (`allow_overwrite=False`), refreshes `912-005.yaml/,.yaml.vault.agents-map.yaml`, protects both `914.data/{914-009.onnx,914-010.lance}` and unnumbered `914.data/{onnx,lance}`, detects `500.Hub`/`500.hub` case-insensitively, flags retired legacy artifacts via actionable `warnings` (without auto-deleting user files), and creates an atomic SHA-256 rollback snapshot before modifying any file.

### Step 1 — Pull `v3.2.0` & Run a Read-Only Upgrade Dry-Run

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
- Existing `.obsidian/plugins/*/data.json`, `vault-profile.json` overrides, `941.raw/`, `942.wiki/`, and local models (`914-009.onnx`/`onnx`, `914-010.lance`/`lance`) remain untouched.
- Any retired `v2/v3.0` artifacts (`AGENTS.md`, `.agents/skills/`, `100.vault/160.calendar/`, etc.) are flagged in `warnings` for safe manual cleanup (never deleted automatically).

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

### Step 3 — Run the 4-Point `v3.2.0` Verification Suite

```bash
# 1) Full 11/11 mock-vault, gscan, Shadow Centralize & Rail 13 smoke suite (from cloned source repo)
python3 -B -X utf8 tests/test_public_smoke.py

# 2) 5-Layer public release & syntax gate (from cloned source repo)
python3 -B -X utf8 scripts/audit_public_release.py --strict-layer5

# 3) Global Git Pre-Push Security Gate health check
python3 -B -X utf8 "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py" status

# 4) Vault VAULT.md & 7 L1 */AGENTS.md contract verification
VAULT_ROOT="$OBSIDIAN_VAULT_ROOT" python3 -B -X utf8 \
  "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.vault.agents-map.py"
```

### Step 4 — Optional Gradual Taxonomy Migration & 1-Command Rollback

- **Stay on `hybrid_inplace` (Zero Friction)**: Keep your existing `v2.0.x` or PARA folders as-is by pointing `vault-profile.json` `domains.*` to them while enjoying the full `v3.1.0` kernel, 2-tier constitutions, `gscan`, Turbo Hybrid, and plugin upgrades.
- **Adopt `v3.1.0` Folder Names Gradually**: When you are ready to rename `100.vault → 100.Atlas`, `200.plan → 200.Docket`, `300.areas → 300.Field`, `400.resource → 400.Archive`, or `500.hub → 500.Hub`, use `,.py.rename.folder.py` after an off-vault backup so `file_id` mappings and `941.raw` stay synchronized.
- **1-Command Byte-for-Byte Rollback**:
  ```bash
  python3 -B -X utf8 scripts/repatch_existing_vault.py \
    --target "$OBSIDIAN_VAULT_ROOT" \
    --rollback <SNAPSHOT_ID>
  ```

---

## 6. Related Documentation

- **[`02. Complete Directory Tree & Domain Catalog`](02-directory-tree-and-domain-catalog.md)** — Full `v3.1.0` folder leaf catalog (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`).
- **[`03. Automation Domains, 10-Layer tcheck & gscan`](03-python-automation-and-7layer-gate.md)** — `VaultCli` shims, 13-Rail Blunder Guard, and 27 automation domains.
- **[`04. PMEST v2 Naming & Bootstrap Guide`](04-pmest-v2-naming-and-bootstrap-guide.md)** — `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias` & `R-FOLDER-PARENT-NUM-01/02/03` v2.
- **[`06. Existing Vault Migration & Non-Destructive Repatch Guide`](06-existing-vault-migration-and-repatch-guide.md)** — Deep-dive repatch, `vault-profile.json`, and rollback manual.
- **[`09. Safe Centralization & Beginner Dual Guard Playbook`](09-safe-centralization-and-beginner-guard-guide.md)** — `--tier starter`, Copy-First `shadow_centralize.py`, Plan A/B, Rail 13 Dual Guard, and Free Cloud API vs Local LLM matrix.
- **[`10. v3.3 Zero-AI RAG v3, CSS, Plugins & 9-Layer Security Guide`](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)** — 9-layer `gscan --deep`, 13 CSS snippets, 18 plugins, 0-AI RAG v3, and Free-API Cascade.
- **[`scripts/README.md`](../scripts/README.md)** & **[`CHANGELOG.md`](../CHANGELOG.md)** — Release verification commands and complete `v3.2.0` release notes.
