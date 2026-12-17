---
title: "200.Docket AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`200.Docket`)

Operational execution hub covering recurring routines (`210.Routine`), the 3-stage work pipeline (`220.Work`), and chronological timelines (`230.Timeline`).

### 1. Do
- **`210.Routine/`**: maintain daily, recovery, maintenance, and health routines under `211.Rest/`, `212.Upkeep/`, and `213.Health/`.
- **`220.Work/` (3-Stage Work Pipeline — `RAW_EXEMPT` surface workspace)**:
  - `221.Mats/`: immutable reference inputs, source materials, and original briefs (read-only originals).
  - `222.Drafts/`: active work-in-progress drafts, calculations, and 9-kind modular workpapers (`wp-hub`..`wp-archive`, `_VerNN` versioning, `.pdf.annot.json` sidecar protection).
  - `223.Deliverables/`: completed active work outputs ready for review, archiving to `400.Archive/470.Finals/471.Submissions/`, or external publishing via `400.Archive/480.Publish/`.
- **`230.Timeline/`**: maintain daily reflections, schedules, and chronological timelines (with clean TaskNote metadata).
- Route non-work regular `.md` notes in `210.Routine/` and `230.Timeline/` to `900.maintenance/940.llm-wiki/941.raw/200.Docket/` under `strict_941_raw` mode.

### 2. Don't
- Never mix schedules or daily timeline clutter into `220.Work/`.
- Never overwrite immutable inputs in `221.Mats/` or orphan `.pdf.annot.json` annotation sidecars during renames inside `222.Drafts/`.
- Never recreate retired legacy work paths (`200.plan`, `221.workpaper`, `222.output`, `410.task-file`) — use `220.Work/{221.Mats,222.Drafts,223.Deliverables}` exclusively.
- Never place unverified or cancelled schedule times on active calendar entries.
