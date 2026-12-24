---
title: "CODEX"
aliases:
  - "Codex CLI Tier-2 Specialized Overlay (Structural Refactoring, TDD & Modularization)"
  - "Codex CLI 특화 오버레이 (구조 리팩터링·복잡 알고리즘·TDD·모듈 분해)"
type: "cli"
ai_model: "codex"
version: "3.3.0"
lang: "en"
---
### Codex CLI — Structural Refactoring, Algorithms, TDD & Modularization Overlay (v3.3.0)

- **Inherited Tier-1 Baseline**: Loaded with `VAULT.md` fallback, inheriting all vault common rules (L1→L2 Load Map, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `LIVE-TEST-BEFORE-DONE-01`, `SKILL-SYNC-MANDATE-01`, 9-Layer `gscan --deep` + Engine A, `CONSERVATIVE-GUARD-01`, 0-AI Outlink RAG v3, 4-Ring Core Protection, 4-language engine, `921-500.utrskill`, `921-800.ruskill`) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**: Large-scale structural refactoring, polyglot algorithms (`Python`/`Rust`/`Go`/`Node ESM`), TDD (`911.test/` → 10-Layer `tcheck` → `912.vein/` promotion), and splitting 500+ line code into focused `<=450`-line responsibility modules plus a thin entrypoint (`R-MOD-01`).

### 1. Encoding, Editing & TDD Safety Contract

| Area | Mandatory Constraint |
|:---|:---|
| **Encoding** | Strictly `UTF-8 (no BOM)` + `LF`; always pass explicit `encoding="utf-8", newline="\n"` in Python |
| **Batch Files (`.bat`)** | Strictly 7-bit ASCII + `CRLF` (zero non-ASCII echo strings) |
| **Safe Bulk Edits** | Use structured edit tools or UTF-8 Python scripts; never run `sed -i`, `awk`, or lossy shell redirection |
| **TDD & Promotion Gate** | Stage in `911.test/`, pass 10-Layer `tcheck <file.py>` + `test_public_smoke.py`, verify `0` mojibake in `git diff` |
| **Polyglot Parity** | Verify Rust/Go changes with `tpoly build-all --prune-debug` and Shadow Diff Oracle (`VAULT_NO_RUST=1` fallback) |
| **Windows No-Flash** | Pass `creationflags=CREATE_NO_WINDOW` (`0x08000000`) on every `subprocess` call |
| **Preserve Zones** | Never mutate immutable `939.logs/`, retired `948.mistake/`, or originals inside `400.Archive/410.Library/` |

### 2. Outlink Formatting & Blunder Discipline

- **Obsidian Outlink Integrity**: Never wrap active `[[wikilinks]]` inside inline backticks, quotes, or fenced code blocks when they are intended to participate in Obsidian's outgoing-link graph.
- **Mistake-First Logging**: Before fixing defects or recurrences, record them directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.codex-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`).
- **Core Verification Commands**: `tcheck` · `tpoly` · `truskill` · `tsha` · `tdiff --stat` · `gscan` · `python -B -X utf8 tests/test_public_smoke.py`.
