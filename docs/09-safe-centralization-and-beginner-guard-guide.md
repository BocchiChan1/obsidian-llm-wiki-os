# 09. Safe Centralization, Beginner Dual Guard & Multi-Contributor Playbook (`v3.2.0`)

> **Language / 언어**: **English (`09-safe-centralization-and-beginner-guard-guide.md`, Current)** · **[한국어 (`09-safe-centralization-and-beginner-guard-guide.ko.md`)](09-safe-centralization-and-beginner-guard-guide.ko.md)**
>
> A practical safety playbook for **non-developers**, **users consolidating scattered scripts/notes across multiple devices (main PC, NAS, cloud)**, and **teams with multiple human specialists or AI CLIs** adopting **Obsidian LLM-Wiki OS `v3.2.0`** with zero downtime and zero accidental data loss.

---

## 1. 3-Minute Plain-Language Folder Map & Jargon Glossary

You do not need an engineering background to navigate this vault. Start with this plain-language translation table.

### 1.1. What Each Top-Level Folder Does

| Folder | Plain-Language Analogy | What Lives Here | Safe for Everyday Editing? |
|:---|:---|:---|:---|
| **`000.Inbox/`** | **Entryway Basket** | Fresh clippings, quick notes, unsorted ideas | Yes — drop items freely and classify later. |
| **`100.Atlas/`** | **Personal Encyclopedia** | Verified long-term reference knowledge and practical playbooks | Yes — build durable knowledge notes here. |
| **`200.Docket/`** | **Active Desk** | Work inputs (`221.Mats`), drafts (`222.Drafts`), completed outputs (`223.Deliverables`), routines & timeline | Yes — your daily workspace. |
| **`300.Field/`** | **Long-Term Projects & Lounge** | Ongoing multi-month projects, long-form writing, hobbies | Yes — organize personal passions here. |
| **`400.Archive/`** | **Immutable Vault & Publishing Shelf** | Read-only originals (`410.Library`), archived finals (`470.Finals`), public exports (`480.Publish`) | Caution — treat originals as **Copy-Only**. |
| **`500.Hub/`** | **Home Dashboard** | Clean Obsidian portals (`home.md`, `today.md`, etc.) | Yes — click to navigate your vault. |
| **`900.maintenance/`** | **Engine Room** | Automation scripts (`910.codey`), AI manuals & rules (`920.prompt`), agent logs (`930.agent`), wiki engine (`940.llm-wiki`) | **Protected (`protected_zones`)** — test inside `911.test/` only. |

> **Tip (`display_aliases`)**: Edit `display_aliases` inside `912-008.json/vault-profile.json` to pair technical kernel slugs (`codey`, `vein`) with plain names you prefer so AI assistants explain locations in everyday language.

### 1.2. One-Line Beginner Glossary

| Term | Plain-Language Meaning |
|:---|:---|
| **`.md` (Markdown)** | Lightweight plain-text notes that open in Obsidian or any basic text editor. |
| **`codey` (`910.codey`)** | The automation workshop containing both the sandbox (`911.test`) and production scripts (`912.vein`). |
| **`vein` (`912.vein`)** | Production automation scripts that already passed inspection and testing. |
| **`911.test/` (Sandbox)** | Safe practice ground where you copy, edit, and test scripts without touching live workflows. |
| **`skill` (`921.skill/`)** | Short instruction cards telling both humans and AI assistants what a tool does and how to run it safely. |
| **`hook` (`.agents/hooks.json`)** | Automatic circuit breaker that inspects AI edits and shell commands **before** they execute. |
| **`outlink` / `file_id`** | Links connecting notes (`[[note]]`) plus permanent 10-character IDs that survive folder renames. |
| **`941.raw/`** | Internal storage for raw Markdown notes when using `strict_941_raw` (`hybrid_inplace` keeps existing folders untouched). |

---

## 2. Incremental Adoption: Start Light with `--tier starter`

You never need to install every plugin, GPU model, or compiler on day one. `v3.2.0` adds **`--tier starter | standard | full`**:

| Tier (`--tier`) | What Gets Installed | Best For |
|:---|:---|:---|
| **`starter`** *(Recommended for beginners / first device)* | Core safety guards (`blunder-guard`, `gscan`, `shadow_centralize`), native hooks auto-enabled, `vault-profile.json`, minimal Obsidian plugins, 3 starter skill cards (preserves PARA layout; skips Rust/Go) | Non-developers and first-time adopters organizing one machine safely |
| **`standard`** *(Default)* | `starter` + `500.Hub/` portals + full repatch/upgrade harness + 0-AI Outlink RAG v3 & `$0` Free-API Cascade | Daily Obsidian + AI CLI users (Claude, Gemini, Codex, Cursor, OpenCode) |
| **`full`** | `standard` + all 21 plugins + 13 CSS snippets + native hooks + Rust & Go polyglot acceleration | Power users, engineers, and multi-agent automation workstations |

```powershell
# Beginner-safe first run: preview with --dry-run (0 disk mutations) before --apply
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --tier starter `
  --device-id "main-pc" `
  --with-hooks `
  --dry-run
```

---

## 3. Per-Device Centralization & Multi-Contributor Zones (Zone A / B / C)

When multiple machines (main PC, NAS, cloud) and multiple specialists or AI tools touch the same setup, two disasters happen most often: **trying to merge every device at once** and **contributors silently overwriting each other's work**.

`v3.2.0` prevents both structurally:

```mermaid
flowchart TD
    subgraph DEV1["Device 1: main-pc (Primary First)"]
        P1["Shared vault-profile.json<br/>(domains · zones · safety policy)"]
        L1["Machine-local vault-profile.local.json<br/>(excluded from Git &amp; Syncthing)"]
        S1["921.skill/ (Shared Skill &amp; Rule SSOT)"]
    end

    subgraph DEV2["Device 2: nas / secondary-pc"]
        P2["Shared vault-profile.json"]
        L2["Machine-local vault-profile.local.json<br/>(independent local paths &amp; ports)"]
        S2["921.skill/ (Synced Copy)"]
    end

    subgraph ZONES["Multi-Contributor Zones (zones)"]
        ZA["Zone A: Backup &amp; Infrastructure"]
        ZB["Zone B: Automation &amp; Pipelines"]
        ZC["Zone C: UI &amp; Knowledge Wiki"]
        ZP["Protected Zones (Locked)<br/>912.vein · 921-800.ruskill · .agents/hooks.json"]
    end

    S1 <-->|"Sync Markdown &amp; Skills Only"| S2
    DEV1 --> ZONES
```

1. **Centralize Per Device First**: Stabilize one primary device (for example `main-pc`) into a single organized vault before connecting a NAS or secondary laptop.
2. **Split Shared Profile vs Machine-Local Overrides**:
   - `912-008.json/vault-profile.json`: portable domain map, contributor zones, and safety toggles.
   - `912-008.json/vault-profile.local.json`: machine-specific root paths, `device_id`, and port overrides — automatically gitignored and listed in the recommended `.stignore` so syncing never clobbers another machine.
   - **Sync Boundary (`device.sync_boundary`)**: sync Markdown notes and `921.skill/` across devices; keep caches, logs, `911.test/shadow-staging/`, and `vault-profile.local.json` local.
3. **Partition Multi-Contributor Work (`Zone A / B / C`)**:
   - Declare upfront that separate specialists will eventually integrate into one hub, and assign each person or AI session an explicit directory slice under `zones.contributor_zones` in `vault-profile.json`.
   - When `VAULT_ACTIVE_ZONE=zone_a` (or `zones.active_zone`) is set, **Rail 13 physically blocks writes into `zone_b` / `zone_c`** as well as `protected_zones`.

---

## 4. Copy-First Shadow Centralization (`scripts/shadow_centralize.py`)

Never cut-and-move live scripts or scheduled jobs directly into a new folder — broken hardcoded paths immediately take down working workflows. Use [`scripts/shadow_centralize.py`](../scripts/shadow_centralize.py) to migrate via **Copy-First Shadow Staging**:

```mermaid
flowchart LR
    S1["Step 1: discover<br/>(Read-Only Scan)<br/>Hardcoded paths · secrets · prod-risk hooks"]
    S2["Step 2: stage --apply<br/>(Copy-Only Staging)<br/>911.test/shadow-staging/&lt;device&gt;/&lt;zone&gt;/<br/>+ SHA-256 origin proof + paired skill draft"]
    S3["Step 3: Fix &amp; Test in Shadow<br/>(Original Keeps Running)<br/>Replace hardcoded paths &amp; verify"]
    S4["Step 4: verify-cutover<br/>(Deterministic Gate)<br/>0 hardcoded paths · 0 secrets · 0 conflicts · backup ok"]
    S5["Step 5: Backup &amp; Retire<br/>Verify archive backup, switch runtime,<br/>retire legacy folder"]

    S1 --> S2 --> S3 --> S4 --> S5
    S4 -.->|"Blocked (exit 1)"| S3
```

### 5-Step Copy-First Workflow

```powershell
# Step 1: Read-only discovery (0 disk mutations; supports --roots or --source)
python -B -X utf8 scripts/shadow_centralize.py discover `
  --roots "C:\Users\<USER>\Documents\legacy-scripts" `
  --json

# Step 2: Preview and execute Copy-Only shadow staging (supports --zone or --name)
python -B -X utf8 scripts/shadow_centralize.py stage `
  --source "C:\Users\<USER>\Documents\legacy-scripts" `
  --vault "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --device "main-pc" `
  --zone "legacy-scripts" `
  --dry-run

python -B -X utf8 scripts/shadow_centralize.py stage `
  --source "C:\Users\<USER>\Documents\legacy-scripts" `
  --vault "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --device "main-pc" `
  --zone "legacy-scripts" `
  --apply
```

Built-in safety guarantees during `stage --apply`:
- **Origin Immutability Proof**: verifies source SHA-256 before and after copy and records every digest in `shadow-manifest.json`.
- **Automatic Secret File Exclusion**: skips `.env`, `.env.*`, `*.pem`, `*.key`, `credentials.json`, and SSH keys while reporting them under `excluded_secret_files`.
- **Symlink / Junction Safety**: skips symlinks and Windows junctions so staging never traverses outside the intended source tree.
- **Paired Skill Card Drafting**: writes an H3+ starter skill card under `921.skill/921-000.cskill/,.cskill.zone.<device>.<zone>.md` (with `file_id`) so future sessions know how the staged tool works.

```powershell
# Step 3: Fix hardcoded paths inside 911.test/shadow-staging/main-pc/legacy-scripts/files/ and run tests.
#         Your original legacy-scripts folder stays untouched and running throughout.

# Step 4: Deterministic cutover gate (supports --staging or --vault + --zone; requires verified backup outside staging/source)
python -B -X utf8 scripts/shadow_centralize.py verify-cutover `
  --staging "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\911.test\shadow-staging\main-pc\legacy-scripts" `
  --require-backup "C:\Users\<USER>\Backups\legacy-scripts-20261220.zip"
```

Only proceed to Step 5 (switch runtime and retire the legacy copy) after `verify-cutover` returns `exit 0` (`0` hardcoded paths, `0` inline secrets, `0` conflicting AI configs or `sync-conflict` artifacts, `0` symlinks in staging, zero unreviewed source drift, and a verified non-empty backup file outside both staging and source).

---

## 5. Operating Posture: Plan A (Conservative Handoff) vs Plan B (Isolated Sandbox)

| Posture | **Plan A — Conservative Operation & Maintainer Handoff** | **Plan B — Safe Sandbox Learning (`911.test/`)** |
|:---|:---|:---|
| **Rule** | Keep working production systems untouched. Learn what each folder and tool is for, and hand real system repairs or integrations to a designated maintainer (or verified playbook). | Learn CLI tools and AI prompting by creating small, fun, self-contained prototypes **inside `900.maintenance/910.codey/911.test/`** with zero risk to live files. |
| **Best For** | Backups, sync engines, scheduled tasks, NAS sync, live business workflows | Hobby scripts, note formatters, prompt experiments, UI styling trials |
| **Guardrail** | `protected_zones` lock + pre-op snapshots + Copy-First `shadow_centralize.py` | No writes outside `911.test/` |
| **Worst-Case Impact** | Instant 1-command `--rollback` | Delete the scratch folder — **0% production impact** |

---

## 6. Dual-Guard Defense (`Code + Rule`) & 5-Layer Git Secret Gate (`Engine A`)

Rules alone drift over long conversations; silent code blocks confuse beginners. `v3.2.0` combines both:

1. **Layer 1 — Physical Code Enforcement (`blunder-guard.py` Rail 13)**:
   - Hooks `Write`/`Edit`/`MultiEdit`/`StrReplace` and `Bash`/`Shell`/`run_command` across Claude Code, Gemini CLI, Antigravity, Cursor, Codex, and OpenCode.
   - Physically blocks (`exit 2`) and prints a clear bilingual explanation + Plan A / Plan B redirect for:
     1. Direct writes or deletes inside `protected_zones` (unless explicitly approved by a human operator via `VAULT_ALLOW_PROTECTED_EDIT=1`; AI attempts to self-disable `beginner_safe_mode` in `vault-profile.json` are also blocked),
     2. Cross-contributor writes outside the active zone (`VAULT_ACTIVE_ZONE` / `zones.active_zone`),
     3. Destructive commands regardless of flag order (`rm -rf`, `Remove-Item -Recurse`, `rd /s`, `schtasks /delete`, `schtasks /change`, `robocopy /MIR`, `robocopy /MOVE`, `rsync --delete`, `rclone sync`),
     4. Plaintext API keys, tokens, or private keys in file edits (`MultiEdit` included) or shell commands — with automatic redaction in the audit JSONL ledger.
2. **Layer 2 — Constitutional Rule Awareness (`VAULT.md` `CONSERVATIVE-GUARD-01` & `,.ruskill.beginner-safe-dual-guard.md`)**:
   - Instructs every AI CLI from turn 1 to halt on ambiguous or destructive prompts and propose Plan A or Plan B before mutating protected areas.
3. **Layer 3 — Git Secret Guard (`git_secret_guard_pkg.py` Engine A · 24 Detectors + `gscan`)**:
   - Closes the private-vault `pre-commit` gap: blocks `.env`/`.pem`/`.key`/`vault-profile.local.json` and 24 high-confidence secret signatures fail-closed even inside private vaults (paired with `packages/ai-stack/templates/gitleaks.vault-secrets-only.toml` so normal private notes and local paths are never false-blocked).
   - Audit all tracked files in any repo at any time:

```powershell
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py audit-tracked .
```

---

## 7. Mandatory Code-Skill Pairing (`R-CODE-SKILL-PAIR-01`) & 3–5× Critical Loop

1. **Every Production Script Gets a Skill Card (`R-CODE-SKILL-PAIR-01`)**:
   - Pair every script promoted to `912.vein/` with a concise skill card under `921.skill/921-000.cskill/` so future sessions never guess how a tool works.
   - Included starter cards:
     - [`900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md`](../900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md)
     - [`900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md`](../900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md)
     - [`900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md`](../900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md)
2. **3–5× Critical Loop Verification**:
   - Never ship structural, migration, or guard changes after a single pass. Run at least 3 independent **Build → Critic Audit → Fix → Automated Verification** rounds (5 rounds for security-critical workflows) until blocking findings reach `0`.

---

## 8. Zero-VRAM Free Cloud API vs Custom Gateway Matrix (`vault-profile.json` `llm.mode` — `v3.4.0`)

You do not need any GPU workstation to run Obsidian LLM-Wiki OS. Starting in `v3.4.0`, **0-AI Outlink RAG v3 + `$0` Free-API Cascade** is the default across all tiers (local Ollama/LanceDB retired as primary stack):

| `llm.mode` | Hardware Needed | Trade-Offs | Recommended When |
|:---|:---|:---|:---|
| **`free_api`** *(Default, `v3.4.0`)* | **No GPU required (0 GB VRAM)** (Tier 1–3 laptop, 8GB RAM) | `$0` hardware investment, `<50ms` local 0-AI RAG v3 search, and Groq Zero-Data-Retention (`fast`/`balanced`/`deep`) → Cerebras → OpenRouter `:free` → Gemini failover. Never send secrets/credentials. | Default for all users — research, learning, coding, and daily PKM |
| **`custom_openai`** *(Opt-in)* | Depends on your own gateway/server | Set `CUSTOM_OPENAI_BASE_URL` to route through a private enterprise gateway or self-hosted OpenAI-compatible server. | Strictly air-gapped or private enterprise gateway requirements |

---

## 9. Related Guides

- **Existing-Vault Non-Destructive Repatch & `.stignore`**: [`06. Existing Vault Migration & Repatch Guide`](06-existing-vault-migration-and-repatch-guide.md)
- **v3 Architecture & `gscan` 5-Layer Security Gate**: [`08. v3 Architecture & Security Gate Guide`](08-v3-architecture-and-security-gate-guide.md)
- **0-AI RAG v3, CSS & 9-Layer Security (`v3.3.x`)**: [`10. v3.3 Zero-AI RAG, CSS, Plugins & 9-Layer Security Guide`](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)
- **Zero-VRAM Free-API, 21 Plugins & YAML/PMEST Gates (`v3.4.0`)**: [`11. v3.4 Free-API Architecture, 21 Plugins & YAML Gates`](11-v34-free-api-architecture-21plugins-and-yaml-gates.md)
- **Script CLI Cheat Sheet**: [`scripts/README.md`](../scripts/README.md)
