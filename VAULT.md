---
title: "VAULT"
aliases:
  - "Obsidian LLM-Wiki OS Tier-1 Shared Common Baseline (All CLIs)"
  - "볼트 전 CLI 공통 기준선 SSOT (Tier-1 Shared Common Baseline)"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Load map (L1 Folder Structure)

Keep the vault root protocol-only. When inspecting or modifying a specific domain, lazily open **only the single relevant L1 `AGENTS.md`** below. Never dump full directory trees or unrequested logs into context.

| Scope | L1 Constitution File |
|:---|:---|
| Temporary intake / digest / remote staging | [`000.Inbox/AGENTS.md`](000.Inbox/AGENTS.md) |
| Permanent knowledge atlas (`110`–`120` pure academic · `130`–`150`) | [`100.Atlas/AGENTS.md`](100.Atlas/AGENTS.md) |
| Routines · 3-stage work pipeline (`220.Work`) · timelines (`230.Timeline`) | [`200.Docket/AGENTS.md`](200.Docket/AGENTS.md) |
| Long-term focus (`310.Focus`) · curated lounge (`320.Lounge`) | [`300.Field/AGENTS.md`](300.Field/AGENTS.md) |
| Immutable library (`410`) · visuals (`420`) · finals (`470`) · logs (`490`) | [`400.Archive/AGENTS.md`](400.Archive/AGENTS.md) |
| Outbound deliverables (`481.Deliverables`) · public GitHub (`482.Github`) | [`400.Archive/480.Publish/AGENTS.md`](400.Archive/480.Publish/AGENTS.md) |
| 4-language kernel · `921.skill` SSOT · `930.agent` · `940.llm-wiki` | [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md) |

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
- **5-Layer Git Security Gate (`gscan`)**: Before any public commit or push, run `912-001.py/,.py.git.pre-push-guard.py` (`gscan`: Private Vault Kill-Switch · GitHub `noreply` lock · Gitleaks v8 · TruffleHog v3 · auto-chained `scripts/audit_public_release.py --strict-layer5`, protected by Rail 9 anti-bypass).
- **4-Language Polyglot Engine & Local-First Tools**: Rust (`912-002.rs`, `VAULT_NO_RUST=1` fallback) · Go `vault-hub` (`912-003.go`, `:17940`) · Node ESM (`912-004.mjs`) · Python (`912-001.py/` 23 shipped scripts · `915.code-harness/` 18 shipped core modules out of the 47-module blueprint in `docs/01` · `CREATE_NO_WINDOW = 0x08000000` on Windows) · O(1) `folder-resolver.py` · `,.py.rename.vault.py` / `,.py.rename.folder.py` · `VaultCli` (`twiki`, `tgrep`, `hsearch`, `hsolve`, `hskill`, `hroute`, `tskeleton`, `tslice`, `tid`, `tlinks`, `tsha`, `tdiff`, `tcheck` 10-Layer, `tpoly`, `vhub`, `truskill`, `tfastgrep`, `gscan`).

### 3. Top-Level Umbrella Skill Router & Mission Control v6.0

- **Umbrella Control Plane (`900.maintenance/920.prompt/921.skill/921-500.utrskill/`)**: Centralizes cross-domain operational gates, pre-task checklists, safety invariants, and domain supervisor bindings across all 18 umbrella skill domains.
- **Vault Mission Control v6.0 *(Architecture Blueprint / Local Loopback App — `127.0.0.1:17945`)***: Unified **14-Theme 1.0x Obsidian Native 2D Flowboard** binding `14-Theme ↔ 18-Utrskill` supervision with per-session fail-closed `X-VMC-Token` CSRF protection, `POST /api/action/cancel`, zero-lag CSS hover spotlight (`0` `backdrop-filter`, `R-UI-04`), and `vault-control-center` / Ghost Bridge (`:27129`) integration.
