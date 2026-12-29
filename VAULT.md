---
title: "VAULT"
aliases:
  - "Obsidian LLM-Wiki OS Tier-1 Shared Common Baseline (All CLIs)"
  - "볼트 전 CLI 공통 기준선 SSOT (Tier-1 Shared Common Baseline)"
type: "cli"
version: "3.4.0"
lang: "en"
---
### 0. Load map (L1→L2 Vault Folder Architecture & 5-Plane Blueprint)

Keep the vault root protocol-only. L1→L2 folder structure and the 5-Plane system blueprint are anchored here as the zero-turn mental model; when inspecting or modifying a specific domain, lazily open **only the single relevant L1 `AGENTS.md`** below or query **0-AI Outlink RAG v3** (`vault-rag` / `,.py.rag.registry-engine.py atlas --compact`). Never dump full directory trees or unrequested logs into context.

| Scope | L1 Constitution File |
|:---|:---|
| Temporary intake / digest / remote staging | [`000.Inbox/AGENTS.md`](000.Inbox/AGENTS.md) |
| Permanent knowledge atlas (`110`–`120` pure academic · `130`–`150`) | [`100.Atlas/AGENTS.md`](100.Atlas/AGENTS.md) |
| Routines · 3-stage work pipeline (`220.Work`) · timelines (`230.Timeline`) | [`200.Docket/AGENTS.md`](200.Docket/AGENTS.md) |
| Long-term focus (`310.Focus`) · curated lounge (`320.Lounge`) | [`300.Field/AGENTS.md`](300.Field/AGENTS.md) |
| Immutable library (`410`) · visuals (`420`) · finals (`470`) · logs (`490`) | [`400.Archive/AGENTS.md`](400.Archive/AGENTS.md) |
| Outbound deliverables (`481.Deliverables`) · public GitHub (`482.Github`) | [`400.Archive/480.Publish/AGENTS.md`](400.Archive/480.Publish/AGENTS.md) |
| 4-language kernel · `921.skill` SSOT · `930.agent` · `940.llm-wiki` | [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md) |

- **5-Plane Blueprint (`912-008.json/,.json.system-core-rings.template.json`)**: `P1` 9-Layer Security, YAML/PMEST & Code Gates (`gscan --deep` · `audit_public_release.py` · `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py`) · `P2` 0-AI Outlink RAG v3 (`vault-rag` / `rag_registry_pkg/`) · `P3` Zero-VRAM `$0` Free-API Cascade (`,.code-harness.free-api-cascade.py`, Groq ZDR → Cerebras → OpenRouter → Gemini) · `P4` Non-Destructive Repatch & Copy-First Shadow Centralization (`repatch_existing_vault.py --with-css` · `shadow_centralize.py`) · `P5` Obsidian 21 Zero-Telemetry Plugins & 13 Zero-Blur CSS Snippets (`packages/obsidian-plugins/` · `packages/obsidian-css/`).

- **Deterministic Structure Gate (`exit 0`)**: `python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.vault.agents-map.py`
- **Verification Gates & Forbidden OSS**: Verify changes with shipped gates (`scripts/audit_public_release.py --strict-layer5`, `tests/test_public_smoke.py`, `,.py.vault.agents-map.py`, `,.py.test.protocol-gate.py`) or an optional user-extended `/loop` runner. **NEVER install `letitloop`, `loopd`, `agentsge`, or `loop-guard`**.
- **Permanently Retired Constitution Files**: Root `AGENTS.md`, `.agents/AGENTS.md`, and `500.Hub/AGENTS.md` are **permanently retired** in `v3.1.0` and physically blocked by `scripts/audit_public_release.py` Layer 4.

### 1. Vault Entrypoint & 2-Tier CLI Instruction Architecture

`VAULT.md` (or `space.md` in personal custom-anchored vaults) is the **Tier-1 Shared Common Baseline** inherited by all AI CLIs without duplicating common rules.

- **Tier-2 CLI-Specialized Overlays (6 Files)**: [`CLAUDE.md`](CLAUDE.md) (deep architecture, critique & prose) · [`GEMINI.md`](GEMINI.md) (multi-agent orchestration, isolated browser & HUD) · [`CURSOR.md`](CURSOR.md) (rapid multi-file edits & `/loop`) · [`CODEX.md`](CODEX.md) (structural refactoring, algorithms, TDD & modularization) · [`OPENCODE.md`](OPENCODE.md) (ultra-low-token local & custom workflows) · [`GROK.md`](GROK.md) (direct fast build CLI).
- **Main UI Hub (`500.Hub/`)**: 5 flat English portals (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` — `941.raw`-exempt, zero subfolders, no `500.Hub/AGENTS.md`, protected by Blank-Page Root Guard `R-VSH-BLANK-GUARD-01`).
- **Authority Hierarchy**: `921-800.ruskill/` (15-Part Molecular Constitution SSOT) > `921-500.utrskill/` (Umbrella Control Plane) > `VAULT.md` & 6 Tier-2 CLI overlays > 7 L1 `*/AGENTS.md` & sub-skills (`921-000.cskill`..`921-400.wfskill`, `922.baking/`).
- **Language Policy (`R-SKILL-LANG-01`)**: Write operational rules, skills, and baking prompts in concise **Protocol English** (`lang: "en"`) with bilingual `aliases:` for cross-lingual recall; preserve native-language domains marked `translate_policy: "keep-ko"` (e.g., mnemonics, native editorial rubrics, localized naming rules) in their native language.

### 2. Core Common Protocol (All CLIs — Non-Negotiable)

- **GUARDIAN (Lossless Invariant)**: Never delete, truncate, or lossily summarize existing knowledge. Always inspect structure first (`tskeleton` → `tslice`) and prefer targeted edits over blind full-file rewrites.
- **Encoding Standard**: All `.md`, `.py`, `.rs`, `.go`, `.mjs`, `.json`, `.yaml`, and `.toml` files MUST be **`UTF-8 (no BOM)` + `LF`** (`tsha <file>` verifies). Only `.bat` scripts use **7-bit ASCII + CRLF**.
- **Single Skill Root (`VAULT-SKILL-921-ONLY-01`)**: Author and maintain all skills, rules, and blunder ledgers **exclusively under `900.maintenance/920.prompt/921.skill/`**. Creating, duplicating, or syncing `.agents/skills/` is strictly forbidden.
- **H3+ Heading Floor (`PAT-SKILL-12`)**: Forbid `# ` (H1) and `## ` (H2) outside fenced code blocks across vault Markdown notes, skills, `VAULT.md`, all 6 Tier-2 CLI overlays, and all 7 L1 `*/AGENTS.md` — start headings at `### ` → `#### ` → `##### `.
- **Mistake-First & Unified Blunder SSOT**: Before fixing any defect, recurrence, or user correction, record it directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.<cli>-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`). (`948.mistake/` is permanently retired; `939.logs/` is append-only immutable; never sync `940.llm-wiki/` into CLI local memory directories.)
- **Surface vs. `941.raw` Separation**: Surface domains (`000.Inbox`–`400.Archive`) hold only `{folder}.md`, `,.map.*`, `,.base.*`, and L1 `AGENTS.md`. Regular `.md` notes route into `900.maintenance/940.llm-wiki/941.raw/<orig-path>/` under `strict_941_raw` (`RAW_EXEMPT_PREFIXES`: `200.Docket/220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `400.Archive/410.Library/411.Crawls`, `400.Archive/480.Publish/482.Github`, `500.Hub/`). Existing vaults repatched in `hybrid_inplace` keep user notes in place.
- **PMEST v2 Naming (`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`)**:
  - Canonical formula: `,{P1},,{P2}[{target}][~{space}][;{matter}][!{energy}][={time}][@{method}][${alias}].{role_type}.md` (single `type`, `.note.md`; `theme`/`analysis`/`summary` permanently retired).
  - Four intra-facet operators: **`-`** single-concept kebab-case (NEVER split into tokens on parse, e.g. `;national-security-law`, `!bug-fix`), **`&`** intersection (`∩`, e.g. `;dyson-swarm&game-model`), **`+`** alphabetically sorted union (`∪`, e.g. `{python+rust}`), **`_`** reserved strictly for proper-noun entities, domain codes, and `@case_study` (`;matter`/`!energy`/`$alias` forbid `_`).
  - **`$alias` Non-Tag Subtitle Slot (`PMEST-ALIAS-SLOT-01`)**: Keeps `;matter` concise (1–2 reusable hub concepts) by placing specific subtitles/disambiguators after `@method` (`$mercury-disassembly`, `$bill-progress`) with **zero pollution** into `matter:`, `energy:`, or `tags:`.
- **Atlas Worthiness, Pure Academic & Distillation Gates**:
  - `ATLAS-WORTHINESS-GATE-01`: Block `REJECT_NON_INFORMATIVE` chat logs, ephemeral checks, and personal debugging roundtrips from entering `100.Atlas/` anywhere; enforce `origin_chat:` scoping so manually authored notes and `@catalog` entries are never auto-quarantined.
  - `ATLAS-ACADEMIC-110-120-GATE-01`: Admit only `ACADEMIC_SCHOLARLY` theory, proofs, algorithms, and scholarship into `110.Science/` and `120.Humanities/`; route `PRACTICAL_NON_ACADEMIC` guides to `150.Practice/` or `300.Field/320.Lounge/`.
  - `PURE-KNOWLEDGE-DISTILL-01` + `KOREAN-DISTILL-GATE-01`: Strip conversational turns and meta-critique into clean encyclopedic H3/H4 knowledge (supporting optional `$0` Groq S0 ZDR distillation).
- **Parent-Driven Auto-Numbering & Casing (`R-FOLDER-PARENT-NUM-01/02/03` v2)**:
  - Parent folder YAML `child_numbering` controls child sequences (`"001"`, `"000+100"`, `"100+100"`, `"<START>+<STEP>"`, `"decade"`, `"century"`, `"none"`, plus `child_numbering_exclude`).
  - **Capital-First** (capitalize ONLY the first Latin letter of `NNN.Slug` and `NNN-X00.Slug`, e.g., `111.Natural-science`, `422.Ui-assets` — NOT PascalCase); **`001`/`002`/`003` unit-step leaves** and **`log`/`logs`** stay lowercase-fixed; **`900.maintenance/910.codey`..`940.llm-wiki`** retain an explicit POSIX cross-platform lowercase exemption.
- **Test Live Before Done (`LIVE-TEST-BEFORE-DONE-01`)**: Never declare PASS/DONE on synthetic mocks or `exit 0` alone — verify real live outputs, syntax checks (`py_compile`, `node --check`, `cargo test`, `go test`), negative guard cases (`0` false positives), and reloaded runtime behavior before finishing (`921-800.ruskill/,.ruskill.live-test-and-zero-pii-gate.md`).
- **Post-Work Skill Sync & Supply-Chain Vetting (`SKILL-SYNC-MANDATE-01` · `OSS-TRUST-VETTING-01`)**: After code/ops/bugfix/workflow upgrades, update or add the paired `921.skill/` card (never `.agents/skills/`). Vet every third-party OSS tool for official release provenance, SHA-256 checksum, and CVE cleanliness (`osv-scanner`) before adoption.
- **9-Layer Multi-Engine Git Security Gate (`gscan --deep` + Engine A + `git_multi_scanner_pkg.py`)**: Every private-vault and public-repo commit runs zero-dep Engine A (24 secret detectors + forbidden path guard: `.env*`, `*.pem`, `*.key`, `vault-profile.local.json`, `939.logs/chatbot/`) + Gitleaks v8 (`pre-commit`), plus Private Vault Kill-Switch, GitHub `noreply` lock, TruffleHog v3, `scripts/audit_public_release.py --strict-layer5`, and `--deep` orthogonal engines (**MongoDB Kingfisher** Rust Vectorscan, **Yelp `detect-secrets`**, **Skyscanner `whispers`**, **Google `osv-scanner`**, and **CSS/SVG/Image metadata forensics**), protected by Rail 9 anti-bypass.
- **Non-Blocking 1-Line Auto-Rule Nudges & Task-Unit Thread-Split (`intent_trigger_pkg/`)**: Surface concise (`<=130`-char) per-session cooldown reminders (`912-008.json/,.json.one-line-rule-nudges.template.json`) and suggest `/context` + `/new` on task topic shifts or heavy context saturation without ever blocking execution.
- **0-AI Outlink RAG v3 & Zero-VRAM `$0` Free-API Cascade (`v3.4.0`)**: Query the sub-50ms bilingual outlink registry (`912-001.py/,.py.rag.registry-engine.py` / Go `912-003.go/cmd/vault-rag/`, `$0` tokens, 0 VRAM) before broad filesystem scans, and route lightweight LLM calls & System-1 JSON routing through pure-stdlib `915.code-harness/,.code-harness.free-api-cascade.py` (Groq ZDR `fast`/`balanced`/`deep` → Cerebras → OpenRouter Free → Google Gemini, plus opt-in `CUSTOM_OPENAI_BASE_URL`; local Ollama/LanceDB retired as primary stack).
- **4-Ring Core Protection & Universal Declarative Code Guards**: Protect Ring 0A security gates and Ring 0B kernel files via `912-008.json/,.json.system-core-rings.template.json` and `packages/ai-stack/policies/universal_code_guards.json` while keeping Rings 2–3 open for rapid experimentation.
- **Conservative Dual-Guard & Copy-First Centralization (`CONSERVATIVE-GUARD-01`)**:
  - **Dual Enforcement (Code + Rule)**: When any prompt risks breaking live production scripts, backup/sync pipelines, OS schedulers, or another contributor's zone, **push back conservatively**, explain the blast radius in plain language, and offer **Plan A** (read-only audit + maintainer handoff) or **Plan B** (isolated `911.test/` sandbox / Copy-First staging) — backed physically by `blunder-guard.py` Rail 13.
  - **Per-Device & Multi-Contributor Centralization**: Consolidate scattered systems **per device first** (`main-pc`, `nas`, `cloud`) inside one vault root even before cross-device wiring; divide work strictly by `zones.contributor_zones` (Zone A / B / C); sync only sanitized `921.skill/` docs and portable `vault-profile.json` across devices (keep `vault-profile.local.json` and `shadow-staging/` local).
  - **Copy-First Shadow Migration (NEVER Move First)**: Always run `scripts/shadow_centralize.py discover` (read-only) -> `stage` (Copy-First into `911.test/shadow-staging/`, source SHA-256 verified untouched) -> iteratively fix hardcoded paths (`folder-resolver.py`) & externalize secrets -> pass `verify-cutover --require-backup` -> archive original backup BEFORE retiring the old path.
  - **Mandatory Code-Skill Pairing & Critical Loop (`R-CODE-SKILL-PAIR-01`)**: Every centralized subsystem MUST have a paired skill card in `921.skill/` (purpose, inputs, failure history, rollback). Run **3-5 Critical Loop rounds** (implement -> independent adversarial critique -> fix -> test) before promoting major structural upgrades.
- **4-Language Polyglot Engine & Zero-VRAM Tools**: Rust (`912-002.rs`, `pyo3 0.29.3`, `serde_json 1.0.157`, `VAULT_NO_RUST=1` fallback) · Go (`912-003.go`, `vault-hub :17940` + `cmd/vault-rag/`) · Node ESM (`912-004.mjs`) · Python (`912-001.py/` + `rag_registry_pkg/` + `intent_trigger_pkg/` + `git_multi_scanner_pkg.py` + `,.py.yaml.strict-validator.py` + `,.py.yaml.pmest-master-gate.py` · `915.code-harness/` incl. `free-api-cascade.py` + `yaml-frontmatter-layout.py` · `CREATE_NO_WINDOW = 0x08000000` on Windows) · O(1) `folder-resolver.py` · `packages/obsidian-plugins/` (21 zero-telemetry plugins) · `packages/obsidian-css/` (13 zero-blur CSS snippets, `repatch_existing_vault.py --with-css`).

### 3. Top-Level Umbrella Skill Router & Mission Control v6.0

- **Umbrella Control Plane (`900.maintenance/920.prompt/921.skill/921-500.utrskill/`)**: Centralizes cross-domain operational gates, pre-task checklists, safety invariants, and domain supervisor bindings across all 18 umbrella skill domains.
- **Vault Mission Control v6.0 *(Architecture Blueprint / Local Loopback App — `127.0.0.1:17945`)***: Unified **14-Theme 1.0x Obsidian Native 2D Flowboard** binding `14-Theme ↔ 18-Utrskill` supervision with per-session fail-closed `X-VMC-Token` CSRF protection, `POST /api/action/cancel`, zero-lag CSS hover spotlight (`0` `backdrop-filter`, `R-UI-04`), and `vault-control-center` / Ghost Bridge (`:27129`) integration.
