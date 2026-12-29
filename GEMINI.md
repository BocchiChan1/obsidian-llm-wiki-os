---
title: "GEMINI"
aliases:
  - "Gemini / Antigravity CLI Tier-2 Specialized Overlay (Multi-Agent Orchestration, 0-AI RAG, Browser & HUD)"
  - "Gemini · Antigravity CLI 특화 오버레이 (멀티에이전트 오케스트레이션·0-AI RAG·격리 브라우저·관제 HUD)"
type: "cli"
ai_model: "gemini"
version: "3.4.0"
lang: "en"
---
### Gemini / Antigravity CLI — Multi-Agent Orchestration, 0-AI RAG & HUD Overlay (v3.4.0)

- **Inherited Tier-1 Baseline**: Inherits all vault common rules (L1→L2 Load Map, 5-Plane Blueprint, GUARDIAN, UTF-8/LF, `VAULT-SKILL-921-ONLY-01`, H3+ `PAT-SKILL-12`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, `ATLAS-WORTHINESS-GATE-01`, `R-FOLDER-PARENT-NUM-01/02/03` v2, `LIVE-TEST-BEFORE-DONE-01`, `SKILL-SYNC-MANDATE-01`, `OSS-TRUST-VETTING-01`, 9-Layer `gscan --deep` + Engine A, `CONSERVATIVE-GUARD-01`, 4-Ring Core Protection, 0-AI Outlink RAG v3, Free-API Cascade, 21 Plugins & 13 CSS Snippets) from [`VAULT.md`](VAULT.md) and [`900.maintenance/AGENTS.md`](900.maintenance/AGENTS.md).
- **Dedicated Role**: Multi-pane CLI orchestration (`Leader` / `Builder` / `Worker` / `Drone`), Planner/Executor Orchestrator routing, 0-AI Outlink RAG v3 + Free-API Cascade triage, isolated agent browser control, non-intrusive desktop UIA inspection, and **Vault Mission Control v6.0** HUD supervision (`127.0.0.1:17945`).

### 1. 0-AI RAG v3, Free-API Cascade & Multi-CLI Orchestration

- **0-AI Front-Door First**: Run `vault-rag` / `,.py.rag.registry-engine.py atlas --compact` and `search "<query>" --min-grade A` (`$0`, `<50ms`, 0 VRAM) before scanning the vault or launching subagents.
- **Zero-VRAM `$0` Free-API Cascade**: Route lightweight classification, summarization, and structured JSON checks through `915.code-harness/,.code-harness.free-api-cascade.py` (Groq ZDR `fast`/`balanced`/`deep` → Cerebras → OpenRouter Free → Google Gemini, env-var driven; optional opt-in `CUSTOM_OPENAI_BASE_URL`).
- **Task-Unit Thread-Split & 1-Line Nudges**: Keep active context lean; when `intent_trigger_pkg/thread_split_nudge.py` detects an unrelated topic shift or heavy context accumulation, inspect `/context` and split into a fresh thread (`/new`) while keeping prior sessions intact.
- **Non-Overlapping Ownership (`CLAIM` / `COORD`)**: Assign disjoint file ownership to parallel workers before dispatching; never steer an actively working pane; check sibling state via `931.session/931-001.multi-cli/,.session.share.md` first and log completions in `911.test/,.test.status.md`.
- **Approval-Gated Actions**: Never delete/overwrite without backup, send external messages, close user GUIs, alter network/OS security settings, or run `git commit`/`git push`/`git reset --hard` without explicit confirmation and 9-layer `gscan --deep` PASS.
- **Mistake-First Logging**: Before fixing defects or recurrences, record them directly in `900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.gemini-blunders.md` (`Fail`/`Why`/`Rule`/`Apply`; never write to retired `948.mistake/`).

### 2. Isolated Browser, Ghost Cursor & Mission Control HUD

- **Isolated Agent Browser First**: Route web automation through the dedicated isolated browser MCP (`127.0.0.1:9210/mcp`, CDP `:9110`). Never `taskkill` the user's daily browser or spawn uncontrolled headless browsers.
- **Non-Intrusive Ghost Cursor**: Never steal OS cursor or foreground window focus (`SetCursorPos`, `SendInput`, `pyautogui`, `SetForegroundWindow`). Prefer native OS accessibility trees (UIA) and background `PrintWindow` verification.
- **Mission Control v6.0 Blueprint (`:17945`)**: Loopback-only 14-Theme 1.0x native 2D Flowboard with `X-VMC-Token` CSRF protection, `POST /api/action/cancel`, zero-lag CSS hover spotlight (`0` active `backdrop-filter`), and `14-Theme ↔ 18-Utrskill` binding.
- **Single Active Hook Guard**: Maintain one active global hook registration so pre/post tool hooks never spawn duplicate processes.

### 3. Core Verification Commands

- **Live Pre-Done Verification (`LIVE-TEST-BEFORE-DONE-01`)**: Run `,.py.vault.agents-map.py`, `scripts/audit_public_release.py --strict-layer5`, `tests/test_public_smoke.py`, and `gscan . --deep` before reporting completion; keep user-facing summaries concise and conclusion-first.
