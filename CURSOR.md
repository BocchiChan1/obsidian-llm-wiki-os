---
title: "CURSOR"
aliases:
  - "Cursor Agent Tier-2 Specialized Overlay (Rapid Multi-File Edits & /loop Self-Verification)"
  - "Cursor Agent 특화 오버레이 (고속 다중 파일 편집·/loop 자가검증)"
type: "cli"
ai_model: "cursor"
version: "3.3.0"
lang: "en"
---
### Cursor Agent — Rapid Multi-File Edits & `/loop` Self-Verification Overlay (v3.3.0)

- **Inherited Tier-1 Baseline**: Inherits all vault common rules (L1→L2 Load Map, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `LIVE-TEST-BEFORE-DONE-01`, `SKILL-SYNC-MANDATE-01`, 9-Layer `gscan --deep` + Engine A, `CONSERVATIVE-GUARD-01`, 0-AI Outlink RAG v3, 4-Ring Core Protection, 4-language engine, `921-500.utrskill`, `921-800.ruskill`) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**: High-speed IDE implementation (`Minion` / `Peon` lanes), targeted repetitive multi-file edits, `.cursor/rules/*.mdc` guarded execution, and explicit `/loop` self-verify iterations until tests pass.

### 1. `/loop`, Hooks & Execution Integrity

- **Explicit `/loop` Discipline**: Activate the test + log + rework loop (using shipped gates `tests/test_public_smoke.py`, `scripts/audit_public_release.py --strict-layer5`, `,.py.vault.agents-map.py`, `,.py.test.protocol-gate.py`, or an optional user-extended loop runner) only when explicitly invoked via `/loop`; never auto-start infinite background loops and never install `letitloop`/`loopd`/`agentsge`/`loop-guard`.
- **Intent Constraint Gate**: Optionally create a user-managed Cursor IDE hook config at `.cursor/hooks.json` (not pre-populated in `.cursor/`) pointing to shipped `900.maintenance/910.codey/912.vein/912-001.py/,.py.intent.constraint-gate.py` so forbidden replacements or out-of-scope edits fail fast before disk writes.
- **End-to-End Real Edits Only**: Complete real implementations and run actual verification (`py_compile`, `node --check`, `tcheck`, `test_public_smoke.py`). Never stage empty placeholder stubs or fake YAML shells.
- **Preserve Working Fast-Paths**: Never strip working authentication/direct HTTP fast-paths or break existing test suites; on unexpected regressions, revert cleanly via `git restore`.

### 2. Blunder Prevention & Vault Hygiene

- **Mistake-First Logging**: Before fixing defects or recurrences, record them directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.cursor-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`; single skill root `921.skill/` only; never create `.agents/skills/`).
- **Low-Token Inspection**: Use `tskeleton` → `tslice` and `tgrep` / `tfastgrep` instead of loading full multi-thousand-line files into IDE context; keep `.cursor/rules/*.mdc` concise without dumping full rule bodies into `alwaysApply`.
- **Registry & Clean Writes**: Register newly created vault notes via `,.py.registry.register-path.py --path <file>` and verify encoding/hashes with `tsha`.

### 3. Core Verification & Editing Discipline

- **Read Before Edit & Zero Mojibake**: Inspect target lines via `tskeleton` / `tslice` prior to editing, verify UTF-8 (no BOM) + LF encoding with `tsha`, and run `tdiff --stat` plus `tcheck` before promoting code from `911.test/` to `912.vein/`.
