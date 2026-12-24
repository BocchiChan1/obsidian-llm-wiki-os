---
title: "OPENCODE"
aliases:
  - "OpenCode Tier-2 Specialized Overlay (Ultra-Low-Token Local & Custom Workflows)"
  - "OpenCode 특화 오버레이 (초저토큰 로컬·커스텀 워크플로우)"
type: "cli"
ai_model: "opencode"
version: "3.3.0"
lang: "en"
---
### OpenCode — Ultra-Low-Token Local & Custom Workflow Overlay (v3.3.0)

- **Inherited Tier-1 Baseline**: Configured with `"instructions": ["VAULT.md", "OPENCODE.md"]`, inheriting all vault common rules (L1→L2 Load Map, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `LIVE-TEST-BEFORE-DONE-01`, `SKILL-SYNC-MANDATE-01`, 9-Layer `gscan --deep` + Engine A, `CONSERVATIVE-GUARD-01`, 0-AI Outlink RAG v3, Free-API Cascade, 4-Ring Core Protection, 4-language engine, `921-500.utrskill`, `921-800.ruskill`) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**: Ultra-low-token local model execution (Ollama / OpenAI-compatible local endpoints), budget-minimal custom workflows, and persistent checklist batch execution without cloud token bloat.

### 1. Zero-Cloud-Token Local Protocol

- **Local Retrieval First**: Never run blind recursive `grep`, `ls -R`, or full reads on 200+ line files. Start with `twiki`, `tgrep`, `hsearch`, `tfastgrep`, `hskill`, and `hroute` (`$0` local execution).
- **Surgical File Inspection**: Run `tskeleton <file>` first, then pull only the required block via `tslice` or bounded line ranges. Never re-read unchanged files in the same session.
- **Output Cap & Path Quoting**: Bound noisy command outputs (`--stat`, first 30 lines) and always quote comma-prefixed vault paths (e.g., `",.py.cli.token-tools.py"`).

### 2. Persistent Checklist Loop & Hard Security Boundaries

- **Checklist Continuity (`INSTRUCTION.md`)**: For multi-item batch runs, track `[ ]` / `[x]` tasks in a local working checklist, skip completed `[x]` items, execute remaining `[ ]` items in cohesive batches, and verify completion via real exit codes and `tsha` before concluding.
- **Fact-Priority Hierarchy**: (1) Explicit user requirements and verified file contents > (2) sibling vault notes > (3) skills for **format only** (never swap subject facts).
- **Hard Privacy & Cost Boundaries**:
  - Never expose PII, credentials, API keys, or local private vaults to external endpoints (`gscan` + `audit_public_release.py --strict-layer5`).
  - Keep sensitive local workloads strictly on local runtimes (`Ollama` / `127.0.0.1`) and never invoke unapproved paid external APIs.
- **Mistake-First Logging**: Before fixing defects or recurrences, record them directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.opencode-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`).

### 3. Core Verification Toolchain

- **Fast Local Proofs**: Verify edits with `tsha`, `tdiff --stat`, `tcheck` (10-Layer), `,.py.vault.agents-map.py`, and `tests/test_public_smoke.py` without spilling raw multi-kilobyte logs into prompt context.
