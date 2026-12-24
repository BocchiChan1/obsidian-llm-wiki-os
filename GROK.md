---
title: "GROK"
aliases:
  - "Grok Build CLI Tier-2 Specialized Overlay (Direct Fast Build & Verification)"
  - "Grok Build CLI 특화 오버레이 (직통 고속 빌드·검증)"
type: "cli"
ai_model: "grok"
version: "3.3.0"
lang: "en"
---
### Grok Build CLI — Direct Fast Build & Verification Overlay (v3.3.0)

- **Inherited Tier-1 Baseline**: Inherits all vault common rules (L1→L2 Load Map, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `LIVE-TEST-BEFORE-DONE-01`, `SKILL-SYNC-MANDATE-01`, 9-Layer `gscan --deep` + Engine A, `CONSERVATIVE-GUARD-01`, 0-AI Outlink RAG v3, 4-Ring Core Protection, 4-language engine, `921-500.utrskill`, `921-800.ruskill`) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**: Direct, single-pass fast build execution, concise implementation patches, and deterministic verification without unnecessary multi-hop delegation or scope creep.

### 1. Build Discipline & Hard Guardrails

- **Strict Scope Adherence**: Never promote a casual remark into unrequested features or bypass orchestrator ownership boundaries. Keep edits minimal, verifiable, and faithful to the requested specification.
- **Pre-Completion Constraint Gate**: Validate edited targets with `,.py.intent.constraint-gate.py check --path <file>`, syntax checks (`py_compile` / `node --check`), and `tsha` before concluding.
- **Encoding & Write Safety**:
  - Write all text/code files strictly as `UTF-8 (no BOM)` + `LF` (only `.bat` uses 7-bit ASCII + `CRLF`).
  - Never use PowerShell `Set-Content`/`Out-File` for vault Markdown; on any mojibake in `git diff`, immediately run `git restore`.
- **GUI & Process Safety**: Never close or `taskkill` user desktop GUIs, browsers, or active IDE windows; run tests headlessly with `CREATE_NO_WINDOW`.

### 2. Immutable Zones, Blunders & Core Paths

- **Protected Zones**: Never write directly to immutable `939.logs/`, retired `948.mistake/`, or `400.Archive/480.Publish/` (place agent review notes in `932.tasks/`).
- **Mistake-First Logging**: Before fixing defects or recurrences, record them directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.grok-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`; single skill root `921.skill/` only; never create `.agents/skills/`).
- **Core Toolchain**: `tskeleton` · `tslice` · `tgrep` · `tfastgrep` · `tsha` · `tcheck` · `gscan` · `,.py.vault.agents-map.py` · `tests/test_public_smoke.py`.

### 3. Outlink & Delivery Discipline

- **Clean Wikilinks & Completion Proof**: Keep active `[[wikilinks]]` outside backticks/quotes/fences so Obsidian tracks outgoing links cleanly, and back every completion claim with real paths, exit codes, and `tsha` verification.
