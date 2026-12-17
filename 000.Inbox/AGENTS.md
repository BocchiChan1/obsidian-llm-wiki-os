---
title: "000.Inbox AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`000.Inbox`)

Flat, zero-residence temporary intake buffer for incoming research clips, quick notes, and web digests (`digest`). Keep `0` resident files once triaged.

### 1. Do
- Keep `000.Inbox/` strictly flat (only `AGENTS.md` and optional folder note `000.Inbox.md` remain permanently).
- Classify and route incoming items immediately via `hclassify` and `,.code-harness.raw-guard.py` into `900.maintenance/940.llm-wiki/941.raw/<domain>/` or `400.Archive/410.Library/411.Crawls/` (for raw web/chatbot digests).
- Preserve all incoming content losslessly under **GUARDIAN** (`copy-only` when pulling from external/mobile `_inbox` mirrors).
- Route mobile/remote task drops through `900.maintenance/930.agent/931.session/931-001.multi-cli/.remote/pending/`.

### 2. Don't
- Never create subfolders inside `000.Inbox/` (no `move/`, `rename/`, or nested queues).
- Never store permanent canonical notes or long-term digests (`digest`) inside `000.Inbox/`.
- Never move or delete immutable source `_inbox` mirrors — follow **GUARDIAN** lossless copy-only handling.
