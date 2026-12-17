---
title: "400.Archive AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`400.Archive`)

Immutable reference library (`410.Library`), visual assets (`420.Visuals`), archived submission finals (`470.Finals`), outbound publishing (`480.Publish`), and unified archive logs (`490.logs`).

### 1. Do
- **`410.Library/` (Copy-Only Immutability)**:
  - `411.Crawls/`: web/chatbot crawled corpora and digests (`RAW_EXEMPT` surface storage — never auto-relocated by `raw-guard.py`).
  - `412.Records/`: immutable audio/video/document source records (`copy-only` from any `_inbox` drop).
  - `413.Certificates/`: verified original certificates and official records.
- **`420.Visuals/`**: store captures (`421.Captures/`), UI/diagram assets (`422.Ui-assets/`), and galleries (`423.Gallery/`).
- **`470.Finals/`**: preserve read-only archived submission finals (`471.Submissions/`) after work completes in `200.Docket/220.Work/223.Deliverables/`.
- **`480.Publish/`**: follow [`400.Archive/480.Publish/AGENTS.md`](480.Publish/AGENTS.md) for external deliverables (`481.Deliverables/`) and public GitHub staging (`482.Github/`).
- **`490.logs/`**: record unified file-activity audit logs across the `400` domain.

### 2. Don't
- Never move or delete original `_inbox` source mirrors or mutate originals in `410.Library/` (`Copy-Only` invariant).
- Never recreate retired v2 archive folders (`400.resource`, `410.documents`, `420.source`, `430.assets`, `480.outbox`).
- Never store credentials, private keys, or personal recovery codes inside `400.Archive/` — keep sensitive secrets strictly in an off-vault encrypted directory.
