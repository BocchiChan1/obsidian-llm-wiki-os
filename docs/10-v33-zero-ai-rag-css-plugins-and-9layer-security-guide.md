# Obsidian LLM-Wiki OS v3.3.0 — 0-AI Outlink RAG v3, 18 Plugins, 13 CSS Snippets, Free-API Cascade & 9-Layer Security Gate

> 🌐 **Language / 언어**: **🇺🇸 English (`Current`)** · **[🇰🇷 한국어](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)**

---

### 1. What Is New in `v3.3.0` (`2026-12-24`)

`v3.3.0` promotes the strongest universal systems validated in daily production into clean, zero-PII, cross-platform building blocks anyone can adopt in minutes:

1. **9-Layer Multi-Engine Public Security Gate (`gscan --deep`)**:
   - Upgrades `912-001.py/,.py.git.pre-push-guard.py` with the new orthogonal scanner orchestrator **`git_multi_scanner_pkg.py`**, layering **5 extra defense-in-depth scanners** on top of the existing Identity + Engine A + Gitleaks v8 + TruffleHog v3 + `audit_public_release.py` pipeline:
     1. **MongoDB Kingfisher** (Rust Vectorscan high-speed secret engine)
     2. **Yelp `detect-secrets`** (Python entropy + 28+ plugin detectors)
     3. **Skyscanner `whispers`** (structured JSON/YAML/TOML/Python AST credential scanner)
     4. **Google `osv-scanner`** (open-source dependency vulnerability audit)
     5. **Binary / CSS / SVG / Image Metadata Forensics** (raw byte inspection for embedded local user paths or private LAN/Tailscale IPs)
   - Expands `scripts/audit_public_release.py` with additional zero-plaintext salted SHA-256 PII signatures, `packages/obsidian-css/` privacy protection, and explicit allowance for `backdrop-filter: none !important` compositor-guard overrides while still blocking any active blur.
2. **Curated Obsidian CSS Snippets Pack (`packages/obsidian-css/`, 13 Universal Snippets)**:
   - Ships 13 strictly scoped, zero-blur CSS snippets (`plugin.perf-compositor-guard.css`, `style.home-bento.css`, `theme.color-tone.preset.css`, `style.hide-yaml.css`, `style.hide-title-bar.css`, `style.hide-file-explorer.css`, `image.alignment.css`, and 6 plugin polish sheets).
   - Install non-destructively into any vault with `repatch_existing_vault.py --with-css --apply`.
3. **18 Curated Zero-Telemetry Obsidian Plugins (`packages/obsidian-plugins/` + `packages/spe-chan-obsidian-plugin/`)**:
   - Adds **7 newly sanitized flagship/utility plugins**: `vault-file-tree` (`Side File Tree v3.0.0`), `vault-freedraw-pdf` (`InkPDF Studio v1.0.0`), `vault-chronology` (`Schedule Axis v2.0.0`), `vault-ui-core` (`UI Shield v1.1.0`), `theme-color-presets` (`v1.0.0`), `vault-upstream-patches` (`Safe Patch Guard v1.0.0`), and `graph-tag-selector` (`Graph Tag Hub v1.0.0`).
   - Refreshes `safe-startup-mediator` (`v1.3.5` Split-Brain auto-healer), `maintenance-filter`, `plugin-usage-tracker`, `empty-save-guard`, and `llm-wiki-chat` (`Spechan AI Chat v1.2.0` with English-default UI).
   - Every localhost diagnostic bridge (`:27129`, `:27131`) defaults to **OFF (opt-in only)**, and zero `data.json` or personal assets are bundled.
4. **0-AI Quality-Ranked Outlink RAG v3 (`trag` / `vault-rag` — Python + Go)**:
   - Ships `912-001.py/,.py.rag.registry-engine.py` + 9 modular `rag_registry_pkg/` files AND the ultra-fast Go CLI `912-003.go/cmd/vault-rag/main.go` (+ unit tests) for sub-50ms bilingual search, S/A/B/C quality ranking, 1-hop outlink graph boost, similarity/near-duplicate detection, and 1-shot `atlas` architecture inspection — with **$0 LLM tokens and 0 VRAM**.
5. **Zero-VRAM Free-API Cascade Client (`915.code-harness/,.code-harness.free-api-cascade.py`)**:
   - Pure Python standard-library failover router (`Groq ZDR → Cerebras → OpenRouter Free → Google Gemini`, plus opt-in `CUSTOM_OPENAI_BASE_URL` in `v3.4.0`) driven strictly by standard environment variables (`GROQ_API_KEY`, `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`) with `--tier fast|balanced|deep`, `--status`, `--dry-run`, `--json-mode`, and zero hardcoded secrets. *(See [`docs/11`](11-v34-free-api-architecture-21plugins-and-yaml-gates.md) for the `v3.4.0` Free-API architecture & 21-plugin upgrade.)*
6. **Non-Blocking 1-Line Auto-Rule Nudges + Task-Unit Thread-Split Hook + 4-Ring Core Blueprint**:
   - Ships `912-001.py/intent_trigger_pkg/{one_line_nudges.py,thread_split_nudge.py}`, `912-008.json/,.json.one-line-rule-nudges.template.json`, `912-008.json/,.json.system-core-rings.template.json`, and `packages/ai-stack/policies/universal_code_guards.json`.

---

### 2. Quick Start Commands (`v3.3.0`)

```bash
# 1. Non-destructively overlay plugins + 13 CSS snippets onto an existing vault (dry-run first!)
python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --plugins minimal --with-css --dry-run

# 2. Build & search the 0-AI Outlink RAG v3 index (Python or compiled Go binary)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py build
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py search "security gate" --min-grade A

# 3. Inspect Free-API cascade readiness without exposing keys
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --status

# 4. Run the full 9-layer security & PII audit before publishing
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep
```

---

### 3. Installing Optional Orthogonal OSS Scanners (Recommended for Public Publishers)

`gscan --deep` automatically detects and executes any installed orthogonal scanner without failing on machines that only have Gitleaks + TruffleHog:

| Engine | Organization | Language / Detection Mechanism | Install Reference |
|:---|:---|:---|:---|
| **Gitleaks v8** | Gitleaks | Go regex + custom `~/.config/git/gitleaks.personal.toml` | Official GitHub release binary |
| **TruffleHog v3** | Truffle Security | Go 800+ credential detectors (git + filesystem) | Official GitHub release binary |
| **Kingfisher** | MongoDB | Rust Vectorscan multi-pattern engine | Official MongoDB GitHub release (`kingfisher`) |
| **detect-secrets** | Yelp | Python Shannon entropy + 28+ specialized plugins | Isolated venv (`pip install detect-secrets`) |
| **whispers** | Skyscanner | Structured JSON/YAML/TOML/XML/Python AST scanner | Isolated venv (`pip install whispers`) |
| **osv-scanner** | Google | Dependency lockfile & manifest CVE scanner | Official Google GitHub release (`osv-scanner`) |
