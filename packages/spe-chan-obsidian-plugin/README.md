# Spechan AI Chat (LLM Wiki Read-Only Chat) — Obsidian Plugin (`v2.0.0`)

Read-only AI sidebar chatbot and knowledge-graph controller for **Obsidian LLM-Wiki OS v3.4.0**, powered by **0-AI Quality-Ranked Outlink RAG v3** (`940.llm-wiki` + `921.skill`) and the **Zero-VRAM `$0` Free-API Cascade** (`Groq ZDR → Cerebras → OpenRouter Free → Google Gemini`) with a **strict Read-Only Jail**.

## Key Features
- **Zero-VRAM Retrieval & `$0` Free-API Cascade**: Combines sub-50ms CPU **0-AI Outlink RAG v3** (`940.llm-wiki/942.wiki/` + 1-hop outlink graph + `921.skill/`) with `$0` Free Cloud API inference (no local GPU, Ollama, or LanceDB required; optional custom OpenAI-compatible gateway via `CUSTOM_OPENAI_BASE_URL`).
- **Read-Only Jail**: Physically blocks note deletion or arbitrary vault writes from chat turns via `sys.addaudithook`.
- **Windows Zero-Flash Subprocess Spawn**: Resolves Python dynamically via `VAULT_PYTHON`, `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`, or `PATH`, spawning child processes with `windowsHide: true`.
- **Zero-Lag 3-Tier Rendering**: Pure CSS without `backdrop-filter` (`0` occurrences in `styles.css`), lightweight DOM updates, and interactive local graph filtering.

## Installation
1. Copy `manifest.json`, `main.js`, and `styles.css` into your vault at:
   `<VAULT_ROOT>/.obsidian/plugins/llm-wiki-chat/`
2. Ensure Python 3.12+ and Node.js 20+ are available (or set `VAULT_PYTHON`) and configure at least one free-tier API key (`GROQ_API_KEY`, `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY`, or `GEMINI_API_KEY` — see `packages/ai-stack/env.free-api.example`).
3. Restart Obsidian (or reload Community Plugins) and enable **Spechan AI Chat · LLM Wiki Read-Only Chat**.

## Verification
```powershell
node --check packages/spe-chan-obsidian-plugin/main.js
```
