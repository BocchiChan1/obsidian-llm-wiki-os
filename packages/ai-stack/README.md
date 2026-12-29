# `packages/ai-stack` — Zero-VRAM 0-AI Outlink RAG v3 · `$0` Free-API Cascade · 10-Layer `tcheck` · 9-Layer `gscan --deep` (`obsidian-llm-wiki-os` v3.4.0)

> **Obsidian LLM-Wiki OS (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`)**에서 **로컬 GPU/VRAM `0GB` · API 비용 `$0`**으로 동작하는 **0-AI 품질 랭킹 아웃링크 RAG v3 (`trag` / `vault-rag`) + 멀티 프로바이더 무료 API 캐스케이드 (`Groq ZDR → Cerebras → OpenRouter Free → Google Gemini`) + 10-Layer `tcheck` 코드 검수 게이트 + 9-Layer `gscan --deep` Pre-Push 보안 가드**를 원클릭으로 부트스트랩하기 위한 보편 패키징 키트입니다.

> **Architecture Update (`v3.4.0`)**: Local heavy model stacks (`Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`, `docker-compose.ai.yml`, `ollama-models.json`) are **retired as the primary stack**. All retrieval runs deterministically on CPU in `<50ms` via **0-AI Outlink RAG v3** (Python + Go), and all LLM inference routes through the **Zero-VRAM `$0` Free-API Cascade** (`915.code-harness/,.code-harness.free-api-cascade.py`). If you still prefer a private gateway or self-hosted OpenAI-compatible server, you can opt in anytime via `CUSTOM_OPENAI_BASE_URL`.

---

## 0. Hardware Requirements (Zero GPU Required Across All 3 Tiers)

| Tier | Hardware Requirements (Windows / macOS / Linux) | Supported Scope |
|:---|:---|:---|
| **Tier 1 (Starter · Zero GPU)** | 4-core CPU · **8GB RAM** · 1GB SSD · Python 3.12+ · Node 20+ · Obsidian 1.7+ | v3.4.0 vault skeleton · `500.Hub/` Bento portal · 21 zero-telemetry plugins & 13 CSS snippets · 0-AI RAG v3 · YAML/PMEST quality gates |
| **Tier 2 (Standard Free-API · Zero GPU)** | 6–8-core CPU · **16GB RAM** · 3GB SSD · Python 3.12+ · Node 20+ · Free-tier API key (`GROQ_API_KEY` etc.) | Tier 1 + **`$0` Free-API Cascade (`fast`/`balanced`/`deep` + System-1 JSON router)** · 10-Layer `tcheck` · 9-Layer `gscan --deep` security gate |
| **Tier 3 (Full Polyglot · Zero GPU)** | 8–16-core CPU · **16–32GB RAM** · 5GB SSD · Tier 2 + **Rust 1.88+** · **Go 1.24+** | Tier 2 + Rust 4-crate Coarse-FFI acceleration (`21.9x–38.6x`) + Go `vault-hub` (`:17940`) & `vault-rag` + multi-CLI orchestration |

---

## 1. Included Package Files

| File | Role | Key Contents |
|:---|:---|:---|
| [`free-api-providers.json`](free-api-providers.json) | Canonical `$0` Free-API provider & tier manifest | `groq` (`fast=openai/gpt-oss-20b`, `balanced=qwen/qwen3.8-27b`, `deep=openai/gpt-oss-120b`, ZDR capable), `cerebras`, `openrouter` (`:free`), `gemini`, plus opt-in `custom-openai` |
| [`env.free-api.example`](env.free-api.example) | Safe zero-secret environment variable template | Placeholder env keys (`GROQ_API_KEY`, `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`) — copy locally, never commit secrets |
| [`pyproject.toml`](pyproject.toml) | Python 3.12+ lightweight dependency manifest | Pure Zero-VRAM core (`httpx`, `pydantic`, `pyyaml`) + 10-Layer `tcheck` static/security/fuzzing gate (`ruff`, `pyflakes`, `mypy`, `bandit`, `vulture`, `pytest`, `radon`, `hypothesis`) |
| [`requirements-ai.txt`](requirements-ai.txt) | Flat `pip install -r` dependency list | Zero CUDA/ONNX/LanceDB bloat — installs in seconds on any laptop |
| [`bootstrap-ai-stack.py`](bootstrap-ai-stack.py) | Read-only environment & Free-API readiness verifier (`v3.4.0`) | Checks Python 3.12+, core/gate packages, canonical v3.4.0 directories, Free-API env readiness (without printing secrets), Go `vault-hub` (`:17940`), 0-AI RAG v3, and `gscan --deep` |
| [`templates/hooks.json`](templates/hooks.json) | Native `PreToolUse` / `PostToolUse` hook template | 13-Rail `blunder-guard`, Rail 9/13 anti-bypass, `intent.constraint-gate` |
| [`templates/cli-roles.yaml`](templates/cli-roles.yaml) | Multi-CLI role & `Alt+M` live steer template | Role boundaries & `CLAIM`/`COORD` board contract |
| [`templates/gitleaks.vault-secrets-only.toml`](templates/gitleaks.vault-secrets-only.toml) | Private-vault `pre-commit` secret-only ruleset | Zero false positives on personal notes while hard-blocking live credentials |
| [`policies/universal_code_guards.json`](policies/universal_code_guards.json) | Declarative Ring 0A/0B universal code guards | Declarative safety policy pack for `gscan` & core governance |

---

## 2. 3-Step Quickstart (Zero GPU, Under 2 Minutes)

### Step 1 — Install Lightweight Python Dependencies
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r packages/ai-stack/requirements-ai.txt
```

### Step 2 — Set One or More `$0` Free-API Keys (Environment Variables Only)
```powershell
# Windows PowerShell (current session — or store via OS user env vars)
$env:GROQ_API_KEY = "replace_with_your_groq_key"
# Optional failover keys:
# $env:CEREBRAS_API_KEY = "..."
# $env:OPENROUTER_API_KEY = "..."
# $env:GEMINI_API_KEY = "..."
```

### Step 3 — Build 0-AI Outlink RAG v3 & Verify Stack Readiness
```bash
# 1. Build & search 0-AI Outlink RAG v3 (<50ms, $0 tokens, 0 VRAM)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py build
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py search "security gate" --top 5

# 2. Verify Free-API cascade status & dry-run route (zero network calls, zero secret output)
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --status
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --ask "Summarize this vault" --tier balanced --dry-run

# 3. Run full stack health check
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
```

---

## 3. Optional Loopback (`127.0.0.1`) Services

| Port | Service | Role |
|:---|:---|:---|
| `127.0.0.1:17940` | `vault-hub` (Go, optional) | Zero-dependency resident cache & daemon monitor (`<2ms` query) |
| `127.0.0.1:17945` | Mission Control Blueprint (optional) | Local 14-Theme 2D Flowboard UI blueprint |
| `127.0.0.1:18793` | `llm-wiki-chat` bridge (optional) | `sys.addaudithook` Read-Only Jail wiki sidebar assistant |
| `127.0.0.1:27129` | `safe-startup-mediator` Ghost Bridge (OFF by default) | Opt-in non-intrusive plugin reload & DOM QA bridge |

> **Windows No-Console-Flash Standard**: `bootstrap-ai-stack.py` and all shipped Python subprocess calls enforce `CREATE_NO_WINDOW (0x08000000)` on Windows so background verification causes zero terminal flashes.
