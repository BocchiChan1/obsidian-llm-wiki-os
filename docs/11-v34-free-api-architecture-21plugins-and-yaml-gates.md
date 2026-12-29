# Obsidian LLM-Wiki OS v3.4.0 — Zero-VRAM Free-API Architecture, 21 Zero-Telemetry Plugins, Updated CSS & YAML/PMEST Quality Gates

> 🌐 **Language / 언어**: **🇺🇸 English (`Current`)** · **[🇰🇷 한국어](11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md)**

---

### 1. Why `v3.4.0` Retires Local Models as the Primary Stack (`2026-12-29`)

Earlier releases (`v2.0`–`v3.2`) required an 8–16 GB NVIDIA GPU, local Ollama weights (`Qwen3.8-4B` / `ImaJev-2B` / `Spark-X2.6-1.7B`), `OpenDecider :8000`, and `LanceDB` vector tables for daily AI features. In real-world vault operation:
- **Deterministic CPU 0-AI Outlink RAG v3** (`trag` / Go `vault-rag`) retrieves ranked notes, skills, and 1-hop graph neighbors in **`<50 ms` at `0` VRAM and `$0` tokens**, eliminating heavy vector-DB rebuilds.
- **Zero-VRAM `$0` Free-API Cascade** (`915.code-harness/,.code-harness.free-api-cascade.py`) delivers faster, higher-quality reasoning via free cloud tiers (**Groq Zero-Data-Retention `fast`/`balanced`/`deep` → Cerebras → OpenRouter `:free` → Google Gemini**) on any ordinary laptop without consuming VRAM or local disk space.

Consequently, **`v3.4.0` formally retires `Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`, `packages/ai-stack/ollama-models.json`, and `packages/ai-stack/docker-compose.ai.yml`** from the primary architecture. Users who still want a private self-hosted gateway can opt in anytime via `CUSTOM_OPENAI_BASE_URL`.

---

### 2. Core Upgrades in `v3.4.0`

1. **Zero-VRAM `$0` Free-API Stack (`packages/ai-stack/` & `915.code-harness/`)**:
   - Replaced `ollama-models.json` and `docker-compose.ai.yml` with [`packages/ai-stack/free-api-providers.json`](../packages/ai-stack/free-api-providers.json) and [`packages/ai-stack/env.free-api.example`](../packages/ai-stack/env.free-api.example).
   - Stripped heavy `lancedb`/`onnxruntime`/`pyarrow` dependencies from `packages/ai-stack/pyproject.toml` and `requirements-ai.txt`.
   - Upgraded `915.code-harness/,.code-harness.free-api-cascade.py` with **3-tier model routing (`--tier fast|balanced|deep`)**, `strip_think_tags()`, `extract_json_object()`, `decide_systemone_free()` (pure-stdlib replacement for retired OpenDecider `:8000`), in-memory cooldown circuit breaker, and opt-in `CUSTOM_OPENAI_BASE_URL` (removing `ollama-local` from `DEFAULT_CASCADE`).
   - Updated `912-008.json/,.json.vault-profile.template.json` (`os_version: "3.4.0"`, `llm.mode: "free_api"`) and `packages/ai-stack/bootstrap-ai-stack.py` (`v3.4.0`) so health verification requires **0 GB VRAM**.
2. **21 Zero-Telemetry Obsidian Plugins (`18 → 21`, +3 New & +4 Upgraded)**:
   - **3 Newly Added Universal Plugins**:
     - `core-perf-engine` (**Core Performance Engine `v1.2.0`**): Adaptive idle-frame governor, layout-thrash prevention, and workspace performance optimizer.
     - `custom-plugin-manager` (**Custom Plugin Manager `v1.0.0`**): Profile-driven plugin preset manager with instant toggle groups and startup diagnostics.
     - `vault-control-center` (**System Control Center `v2.0.0`**): Unified Obsidian sidebar panel for vault governance commands, health checks, and multi-CLI status.
   - **4 Upgraded Plugins**:
     - `safe-startup-mediator` (`v1.3.5 → v1.5.0`): Hardened startup firewall, event coalescing, and zero-PII cleanup (preserves `enableGhostBridge: false` and `disableCoreFileExplorer: false`).
     - `vault-freedraw-pdf` (`v1.0.0 → v1.1.1`): Enhanced InkPDF annotation workflow with dynamic `process.env.LOCALAPPDATA` Python discovery (zero hardcoded user paths).
     - `plugin-usage-tracker` (`v1.1.0 → v1.2.0`): Improved real-usage instrumentation and reporting clarity.
     - `llm-wiki-chat` (`v1.2.0 → v2.0.0`): Updated manifest and docs for 0-AI Outlink RAG v3 + `$0` Free-API Cascade.
3. **7 Refreshed Zero-Blur CSS Snippets (`packages/obsidian-css/`, 13 Total)**:
   - Refreshed `image.alignment.css`, `plugin.tabs.css`, `style.hide-title-bar.css`, `style.hide-yaml.css`, `style.home-bento.css`, `plugin.perf-compositor-guard.css`, and `theme.color-tone.preset.css` (all UTF-8 LF, zero active `backdrop-filter: blur(...)`, zero personal references).
4. **3 New Deterministic YAML & PMEST Quality-Gate Tools (`915.code-harness/` & `912-001.py/`)**:
   - `915.code-harness/,.code-harness.yaml-frontmatter-layout.py`: Single source of truth for canonical YAML key order, double-quoted string normalization, blank-line boundaries, and lossless frontmatter reformatting.
   - `912-001.py/,.py.yaml.strict-validator.py`: Strict vault-wide YAML frontmatter schema, quoting, and integrity validator (`--check` / `--json`).
   - `912-001.py/,.py.yaml.pmest-master-gate.py`: Deterministic PMEST v2 filename-to-YAML parity and `file_id`/facet consistency gate.

---

### 3. Quick Start Commands (`v3.4.0`)

```bash
# 1. Verify Zero-VRAM Free-API & 0-AI RAG readiness
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only

# 2. Check Free-API cascade tiers (0 network calls, 0 keys printed)
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --status --tier fast
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --ask "Hello" --tier balanced --dry-run

# 3. Validate YAML frontmatter & PMEST parity deterministically
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.strict-validator.py --help
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.pmest-master-gate.py --help

# 4. Install or upgrade all 21 universal plugins + 13 zero-blur CSS snippets (dry-run first!)
python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode upgrade --plugins all --with-css --dry-run
```
