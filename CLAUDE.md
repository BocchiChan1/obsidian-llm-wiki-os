---
title: "CLAUDE"
aliases:
  - "Claude Code Tier-2 Specialized Overlay (Architecture, Critique & High-Craft Prose)"
  - "Claude Code 특화 오버레이 (심층 아키텍처·비평·고품질 서술)"
type: "cli"
ai_model: "claude"
version: "3.1.0"
lang: "en"
---
### Claude Code — Deep Architecture, Critique & High-Craft Prose Overlay (v3.1.0)

- **Inherited Tier-1 Baseline**: Inherits all vault common rules (7-domain L1 Load Map, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01` + `ATLAS-ACADEMIC-110-120-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `gscan`, 4-language engine, `921-500.utrskill`, `921-800.ruskill`) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**:
  1. **Deep Architectural Design & Trade-Off Analysis**: Cross-layer system specifications, schema boundaries, failure-mode reviews, and migration invariants.
  2. **Rigorous Code, Skill & Document Critique**: Adversarial multi-round audits verifying consistency between docs, tests, code harnesses, and constitutional rules.
  3. **High-Craft Natural Prose & Editorial Synthesis**: Publication-grade bilingual documentation, distilled encyclopedic knowledge (`PURE-KNOWLEDGE-DISTILL-01`), and natural non-robotic prose without lossy truncation.

### 1. Verification, Blunder Prevention & Execution Discipline

- **Verify Before Declaring Done**: Never assume an edit succeeded from memory. Validate with real commands (`py_compile`, `tcheck`, `audit_public_release.py --strict-layer5`, `test_public_smoke.py`, `tsha`) and concrete exit codes.
- **Full-Context Precision**: Inspect target sections via `tskeleton` → `tslice` before editing; author complete prose without ellipsis stubs or premature pauses.
- **Mistake-First Logging**: Before fixing a defect, recurrence, or user correction, record it directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.claude-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`; never edit retired `948.mistake/` or immutable `939.logs/`).
- **Work Routing & Artifact Boundary**:
  - Own architectural design, critique, and long-form authoring; delegate deterministic bulk tasks to Python/Rust scripts and mechanical multi-file refactoring to Codex/Cursor lanes.
  - Place agent review/audit reports under `900.maintenance/930.agent/932.tasks/` — never write agent QA reports into `400.Archive/480.Publish/`.

### 2. Sync Boundary & Core Toolchain

- **Single Skill Root (`VAULT-SKILL-921-ONLY-01`)**: Vault skill SSOT lives strictly under `900.maintenance/920.prompt/921.skill/` (never create or mirror `.agents/skills/`; keep CLI local memory sync disabled).
- **Primary Tools**: `tskeleton` · `tslice` · `twiki` · `tgrep` · `tsha` · `tcheck` (10-Layer) · `truskill` · `gscan` · `,.py.rename.vault.py` · `,.py.rename.folder.py` · `,.py.vault.agents-map.py`.
