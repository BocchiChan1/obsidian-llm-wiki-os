# Spe-chan (LLM Wiki Read-Only Chat) — Obsidian Plugin

Local AI sidebar chatbot and knowledge-graph controller for **Obsidian LLM-Wiki OS**, backed by `Harrier-OSS-v1-0.6B` (1024d LanceDB hybrid search), `Jina-Reranker-v3.5`, and a 3-Model Local CoT pipeline with a **strict Read-Only Jail**.

## Key Features
- **Zero-Cloud Local RAG**: Queries `900.maintenance/940.llm-wiki/942.wiki/` + 1-hop outlink graph + `921.skill/` locally via Ollama / ONNX without sending vault notes to cloud APIs.
- **Read-Only Jail**: Physically blocks note deletion or arbitrary vault writes from chat turns.
- **Windows Zero-Flash Subprocess Spawn**: Resolves Python dynamically via `VAULT_PYTHON`, `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`, or `PATH`, spawning child processes with `windowsHide: true`.
- **Zero-Lag 3-Tier Rendering**: Pure CSS without `backdrop-filter` (`0` occurrences in `styles.css`), lightweight DOM updates, and interactive local graph filtering.

## Installation
1. Copy `manifest.json`, `main.js`, and `styles.css` into your vault at:
   `<VAULT_ROOT>/.obsidian/plugins/llm-wiki-chat/`
2. Ensure Windows x64, Python 3.12+, Node.js 20+ and the `900.maintenance/910.codey/912.vein/912-001.py/,.py.plugin.llm-wiki-readonly-chat.py` backend bridge are available (or set the `VAULT_PYTHON` environment variable).
3. Restart Obsidian (or reload Community Plugins) and enable **스페짱 · LLM Wiki Read-Only Chat**.

## Verification
```powershell
node --check packages/spe-chan-obsidian-plugin/main.js
```
