---
title: "900.maintenance AGENTS"
type: "cli"
version: "3.4.0"
lang: "en"
---
### 0. Domain Scope (`900.maintenance`)

Autonomous Vault Engine Kernel (OSK `v3.4.0`): `910.codey/`, `920.prompt/`, `930.agent/`, and `940.llm-wiki/` (lowercase on disk under an explicit POSIX cross-platform exemption for `--mode upgrade` safety).

### 1. Do
- **`910.codey/`**:
  - `911.test/`: 10-Layer `tcheck` staging gate (`911.test` → `912.vein` → `921-000.cskill`).
  - `912.vein/`: 12 polyglot code & data veins — **`912-001.py/`** (`VaultCli`, 9-Layer `gscan --deep` + `git_multi_scanner_pkg.py` + `git_secret_guard_pkg.py`, 0-AI RAG v3 `,.py.rag.registry-engine.py` + `rag_registry_pkg/`, YAML & PMEST gates `,.py.yaml.strict-validator.py` + `,.py.yaml.pmest-master-gate.py`, `intent_trigger_pkg/` 1-line nudges & thread-split, `,.py.vault.agents-map.py`, `,.py.test.protocol-gate.py`, `,.py.rename.vault.py`), `912-002.rs/` (Rust 4-crate, `pyo3 0.29.3` / `serde_json 1.0.157`, 0 CVEs), `912-003.go/` (Go `vault-hub :17940` + `cmd/vault-rag/`), `912-004.mjs/` (Node ESM), `912-005.yaml/`..`912-012.csv/` (incl. `912-008.json/` 4-Ring & 1-line nudge templates).
  - `913.shell/` (windowless `.ps1`/`.sh`/`.bat`/`.vbs`), `914.data/` (`rag-registry/` 0-AI RAG v3 shards + optional local caches), `915.code-harness/` (core harness modules incl. Zero-VRAM `$0` `,.code-harness.free-api-cascade.py` & `,.code-harness.yaml-frontmatter-layout.py`), **`916.tools/`** (`mobile-plugins/` 34KB split & control-plane workspaces), `919.logs/`.
- **`920.prompt/` (`VAULT-SKILL-921-ONLY-01`)**: 8-tier single skill root `921.skill/` (7 shipped universal starter cards across `921-000.cskill`, `921-200.taskill`, `921-500.utrskill`, `921-800.ruskill`, plus `921-300.corskill` unified blunder SSOT & `921-900.logs`), `922.baking/`, `928.custom/`.
- **`930.agent/`**: `931.session/931-001.multi-cli/` (6-role shared snapshots, `,.session.share.md` index first), `932.tasks/` (task boards & agent QA reports), `939.logs/` (append-only immutable audit logs).
- **`940.llm-wiki/`**: `941.raw/` (lossless raw note warehouse), `942.wiki/` (`942-100.overview`..`942-400.refinery` + `942-500.deep-atlas/`), `949.logs/`. UI portals live exclusively in top-level `500.Hub/`.

### 2. Don't
- Never create or mirror `.agents/skills/` (`VAULT-SKILL-921-ONLY-01`), and never install forbidden loop CLIs (`letitloop`, `loopd`, `agentsge`, `loop-guard`).
- Never recreate retired kernel paths (`950.UI`, `948.mistake`, `921-700.ruskill`, `921-800.wfskill`, `931-001.herdr`, `914.data/mobile-plugins`).
- Never tamper with immutable `939.logs/`, never sync `940.llm-wiki/` to CLI local memory folders, and never run blind full-tree `grep` or full-file reads before `twiki`/`tgrep`/`tskeleton`/`tslice`.
