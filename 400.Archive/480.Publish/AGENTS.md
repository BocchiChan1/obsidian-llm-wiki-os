---
title: "400.Archive/480.Publish AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`400.Archive/480.Publish`)

Unified external distribution & public release hub — Stage 3 of the 3-stage output boundary: `200.Docket/220.Work/223.Deliverables` (completed active work) → `400.Archive/470.Finals/471.Submissions` (read-only archived submission finals) → `400.Archive/480.Publish` (public & external release).

### 1. Do
- **`481.Deliverables/`**: hold verified single-copy external release deliverables prepared for outside recipients (separate from active internal completion copies in `223.Deliverables/` and read-only submission records in `470.Finals/471.Submissions/`). Isolate superseded revisions cleanly when republishing.
- **`482.Github/`**: stage sanitized public GitHub open-source blueprints (`RAW_EXEMPT` from `941.raw`). Before any commit or push, pass both `gscan` (`912-001.py/,.py.git.pre-push-guard.py`) and `python -B -X utf8 scripts/audit_public_release.py --strict-layer5` with `0` blocking findings.

### 2. Don't
- Never mix in-progress drafts (`222.Drafts/`), raw source inputs (`221.Mats/`), or AI agent QA/audit reports (`900.maintenance/930.agent/932.tasks/`) into `480.Publish/`.
- Never push from `482.Github/` with a personal email, nested `.git/` artifact, plugin `data.json`, or `--no-verify` bypass.
- Never recreate retired legacy outbox paths (`230.output`, `222.output`, `480.outbox`, `800.outbox`).
