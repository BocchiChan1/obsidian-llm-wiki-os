### Public Release Verification, Existing-Vault Repatch & Cross-Platform Scripts (`scripts/`)

This directory contains the zero-tolerance public release gate, global Git pre-push/pre-commit security integration (`gscan --deep` + Engine A), Copy-First shadow centralization engine (`shadow_centralize.py`), and non-destructive existing-vault repatch engine for **`obsidian-llm-wiki-os` (v3.4.0)**. Run these tools before any commit, pull request, vault migration, or public tag release on Windows (PowerShell 5.1+ / Windows Terminal), macOS, or Linux.

---

### 1. Included Tools

| File | Purpose | Exit Contract |
|:---|:---|:---|
| [`repatch_existing_vault.py`](repatch_existing_vault.py) | **Non-Destructive Existing-Vault Repatch, Fresh Setup, Starter Tier (`--tier starter\|standard\|full`), Upgrade (`v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0`) & Atomic Rollback Engine** (`--mode fresh\|repatch\|upgrade`, `--raw-mode hybrid_inplace\|strict_941_raw`, `--device-id`, `--dry-run` default, `--apply`, `--rollback <id>`, pure Python 3.10+ stdlib, Windows/macOS/Linux; generates machine-local `vault-profile.local.json`, deep-backfills `vault-profile.json`, installs missing `VAULT.md` + 6 CLI overlays + 7 L1 `*/AGENTS.md` + 3 starter skill cards, updates `,.yaml.vault.agents-map.yaml`, protects dual `914.data/{onnx,lance}`, warns on retired v2/v3.0 artifacts without auto-deleting, never creates `.agents/skills/`) | `0` = PASS, `1` = FAIL |
| [`shadow_centralize.py`](shadow_centralize.py) | **Copy-First Shadow Centralization CLI (`v3.2.0`)** (`discover` read-only path/UTF-16/secret/prod-risk scan · `stage --dry-run\|--apply` Copy-Only staging into `911.test/shadow-staging/<device>/<zone>/` with SHA-256 origin immutability proof, `.env`/key exclusion & paired H3+ skill card drafting · `verify-cutover --require-backup` fail-closed cutover gate) | `0` = PASS, `1` = BLOCKED |
| [`audit_public_release.py`](audit_public_release.py) | **5-Layer Nuclear Public Release Gate (`v3.2.0`)** (Zero-Leak PII hash scan, Layer 1B Plugin/Media Privacy, Layer 1C Git Noreply Identity, Secrets, Polyglot Syntax/Encoding/Link check, Retired v1/v2/v3.0 paths + Required 2-Tier Constitutions + Stale Code Regression scan, Windows `CREATE_NO_WINDOW` guard) | `0` = PASS (`0` blocking findings), `1` = FAIL |
| [`../900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py) (`gscan`) | **5-Layer Global Git Pre-Push / Pre-Commit Security Gate + Engine A (`git_secret_guard_pkg.py`)** (Private Vault Kill-Switch + Private-Vault `pre-commit` 24-detector secret gate · `audit-tracked` · `noreply` Author/Committer lock · **Gitleaks v8** + `gitleaks.vault-secrets-only.toml` · **TruffleHog v3** · auto-chained `audit_public_release.py --strict-layer5` + Rail 9/13 anti-bypass) | `0` = PASS, `1` = BLOCKED |
| [`../tests/test_public_smoke.py`](../tests/test_public_smoke.py) | **Clean Mock-Vault E2E Smoke Suite (`v3.4.0`)** (Mock 2-Tier vault skeleton, WeatherNext 3 Node ESM client, Zero-VRAM Free-API Stack bootstrap, Core Harness import, Auditor 5-Layer & Layer 1B/Layer 4 regression self-tests, Existing-Vault Repatch/Upgrade/Rollback E2E, Retired RSI/Legacy Absence regression guard, `gscan` CLI & `noreply` identity gate, Copy-First Shadow Centralization E2E, Dual-Guard Rail 13 & Private-Vault Engine A `pre-commit` E2E, v3.3/v3.4 21 Plugins + 13 CSS + 0-AI RAG + Multi-Scanner + Free-API Tiers + YAML/PMEST Gates E2E) | `0` = 13/13 PASS, `1` = FAIL |
| [`../900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py) | **0-AI Quality-Ranked Outlink RAG v3 Engine** (`build` · `search` · `atlas` · `similar` · `dupes` — sub-50ms deterministic retrieval replacing retired legacy RSI/LanceDB sync) | `0` = PASS, `1` = FAIL |
| [`../900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.strict-validator.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.strict-validator.py) & [`,.py.yaml.pmest-master-gate.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.pmest-master-gate.py) | **Deterministic YAML Frontmatter & PMEST v2 Parity Gates (`v3.4.0` NEW)** (validates canonical YAML key order, double-quoted strings, and PMEST filename-to-YAML parity at 0 VRAM) | `0` = PASS, `1` = FAIL |
| [`../900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh) | **macOS / Linux Bootstrap & Unix VaultCli Shim Installer** (pairs with [`vaultcli.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh)) | `0` = PASS |
| [`../packages/ai-stack/bootstrap-ai-stack.py`](../packages/ai-stack/bootstrap-ai-stack.py) | Zero-VRAM Free-API stack, 0-AI RAG, runtime, and skeleton verifier (`--check --json`) | `0` = Healthy |

---

### 2. Cross-Platform One-Click Commands (Windows PowerShell 5.1+ · macOS/Linux)

Run from the repository root (`C:\Users\<USER>\obsidian-llm-wiki-os` or `~/obsidian-llm-wiki-os`):

```powershell
# 0A) Preview non-destructive repatch onto YOUR existing Obsidian vault (zero disk mutations)
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --dry-run

# 0B) Apply non-destructive repatch (creates automatic rollback snapshot first)
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --plugins minimal --apply

# 0C) Upgrade an existing obsidian-llm-wiki-os vault (e.g. v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0) while preserving user data
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --mode upgrade --apply

# 0C-bis) Beginner Starter Tier + Per-Device ID (minimal surface + Dual Guard + local profile)
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --mode repatch --tier starter --device-id "main-pc" --with-hooks --dry-run

# 0F) Copy-First Shadow Centralization (discover -> stage -> verify-cutover)
python -B -X utf8 scripts/shadow_centralize.py discover --roots "C:\Users\<USER>\Documents\legacy-scripts"
python -B -X utf8 scripts/shadow_centralize.py stage --source "C:\Users\<USER>\Documents\legacy-scripts" --vault "C:\Users\<USER>\my-obsidian-vault" --device "main-pc" --zone "legacy-scripts" --dry-run
python -B -X utf8 scripts/shadow_centralize.py verify-cutover --staging "C:\Users\<USER>\my-obsidian-vault\900.maintenance\910.codey\911.test\shadow-staging\main-pc\legacy-scripts" --require-backup "C:\Users\<USER>\Backups\legacy-scripts.zip"

# 0D) Roll back a repatch snapshot byte-for-byte if needed
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --list-snapshots
python -B -X utf8 scripts/repatch_existing_vault.py --target "C:\Users\<USER>\my-obsidian-vault" --rollback <SNAPSHOT_ID>

# 0E) Build and query 0-AI Outlink RAG v3 (<50ms, 0 VRAM)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py build

# 1) 5-Layer Public Release Gate (human-readable table)
python -B -X utf8 scripts/audit_public_release.py

# 2) Machine-readable JSON output (or write UTF-8 LF JSON file directly via --json-out)
python -B -X utf8 scripts/audit_public_release.py --json
python -B -X utf8 scripts/audit_public_release.py --json-out audit-report.json

# 3) Strict mode (also treat Layer 5 missing CREATE_NO_WINDOW warnings as blocking FAIL)
python -B -X utf8 scripts/audit_public_release.py --strict-layer5

# 4) Clean Mock-Vault E2E Smoke Suite (standalone Python — zero pytest cache pollution)
python -B -X utf8 tests/test_public_smoke.py

# 5) Clean Mock-Vault E2E Smoke Suite (via pytest without writing cache into repo)
python -B -X utf8 -m pytest -p no:cacheprovider tests/test_public_smoke.py -v

# 6) Dump all unique https?:// URLs across the repo (for Loop 07 entropy sweep)
python -B -X utf8 scripts/audit_public_release.py --dump-urls
python -B -X utf8 scripts/audit_public_release.py --dump-urls --json-out urls.json

# 7) AI Stack & Runtime Health Check
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check

# 8) Global Git Pre-Push / Pre-Commit Security Gate (gscan + Engine A: 24-detector + Gitleaks + TruffleHog + noreply + audit_public_release.py)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py status
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan .
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py audit-tracked .
```

> **Why `-B` and `-p no:cacheprovider`?**
> Using `python -B` (`PYTHONDONTWRITEBYTECODE=1`) and `-p no:cacheprovider` guarantees that neither `__pycache__/` nor `.pytest_cache/` is written into the repository tree, keeping **Layer 4** (`0` build/cache artifacts) clean at all times.

---

### 3. Five Verification Layers

1. **Layer 1 — Zero-Leak PII & Personal Path Scan (`L1_PII`)**
   - Uses a salted SHA-256 75-signature bank (zero plaintext personal strings stored in the public repository) plus a structural Windows user-path detector (`C:\Users\<real_user>` fails while explicit placeholders such as `C:\Users\<USER>` pass).
   - Optional local private blocklist: pass `--extra-blocklist C:\Users\<USER>\private-denylist.txt` (kept outside the repo).
1B. **Layer 1B — Plugin & Media Privacy Gate (`L1B_PLUGIN_MEDIA_PRIVACY`)**
   - Blocks personal `data.json` inside `packages/obsidian-plugins/`, `packages/spe-chan-obsidian-plugin/`, and `.obsidian/plugins/` (allowing `manifest.json` and `data.example.json`).
   - Blocks leaked personal binary images (`.webp`/`.png`/`.jpg`/`.jpeg` outside `docs/assets/`), hardcoded YouTube channel/playlist IDs (`UC...` / `PL...`), 32-hex streaming channel hashes, and personal custom launch URIs.
1C. **Layer 1C — Git Identity Privacy Gate (`L1C_GIT_IDENTITY_PRIVACY`)**
   - Verifies local `git config user.email` and every commit across `git log --all` use a GitHub `noreply` address (`*@users.noreply.github.com`), paired with `gscan` (`912-001.py/,.py.git.pre-push-guard.py`) on `pre-commit` and `pre-push`.
2. **Layer 2 — Secret & Credential Scan (`L2_SECRET`)**
   - Blocks GitHub tokens, API keys, AWS keys, PEM private keys, Bearer tokens, and personal email domains.
3. **Layer 3 — Polyglot Syntax, Encoding, Lint & Relative Link Gate (`L3_SYNTAX`)**
   - `.py`: UTF-8 (no BOM) + LF + temp-dir `py_compile` + `ruff check --select E9,F821 --no-cache`
   - `.js` / `.mjs`: UTF-8 (no BOM) + `node --check` + zero `backdrop-filter`
   - `.css`: UTF-8 (no BOM) + zero `backdrop-filter` (`R-UI-04`)
   - `.json` / `.yaml` / `.yml` / `.toml`: UTF-8 (no BOM) + strict parser validation
   - `.bat`: 100% 7-bit ASCII + CRLF
   - `.md`: UTF-8 (no BOM) + every relative link `[text](rel/path)` verified against real files on disk
4. **Layer 4 — Retired Paths, 2-Tier Constitution Gate, Stale Code Regressions, Nested `.git` & Build Artifacts (`L4_STRUCTURE`)**
   - Blocks retired directories & files (`AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `.agents/skills`, `100.Atlas/160.Calendar`, `100.vault/160.calendar`, `921-800.wfskill`, `931-001.herdr`, `914.data/mobile-plugins`, plus legacy v1/v2 `800.outbox`, `950.UI`, `948.mistake`, `200.plan/220.tasks/222.output`, `100.vault`, `200.plan`, `300.areas`, `400.resource`, `921-700.ruskill`), nested `.git`, `target/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `node_modules/`, `*.pyc`, `desktop.ini`, and `.env`.
   - Verifies all required `v3.1.0` root constitutions (`VAULT.md` + `CLAUDE.md`/`GEMINI.md`/`CURSOR.md`/`CODEX.md`/`OPENCODE.md`/`GROK.md`) and 7 L1 `*/AGENTS.md` files exist, and scans active `.py`/`.rs`/`.go` sources for stale `160-calendar`, `100.Atlas/160.Calendar`, `wikisub160`, root `AGENTS.md` assertion, `931-001.herdr`, `.agents/skills/loop/SKILL.md`, hardcoded pane ID (`w\d+:p...`), or private token regressions.
5. **Layer 5 — Windows `No-Console-Flash` Guard (`L5_NO_CONSOLE_FLASH`)**
   - Inspects Python `subprocess` calls in `915.code-harness/`, `912-001.py/`, `scripts/`, and `packages/` via AST to verify `creationflags=CREATE_NO_WINDOW` (`0x08000000`) protection. Reports warnings by default and enforces blocking exit `1` under `--strict-layer5`.

---

### 4. Repository Reference

- Main overview: [`../README.md`](../README.md)
- `v3.2.0` safe centralization & beginner Dual Guard guide: [`../docs/09-safe-centralization-and-beginner-guard-guide.md`](../docs/09-safe-centralization-and-beginner-guard-guide.md)
- `v3.2.0` architecture & `gscan` security gate guide: [`../docs/08-v3-architecture-and-security-gate-guide.md`](../docs/08-v3-architecture-and-security-gate-guide.md)
- Public repository URL: `https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`
