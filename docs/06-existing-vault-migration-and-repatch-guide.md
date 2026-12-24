# 06. Existing Obsidian Vault Migration & Non-Destructive Repatch Guide (`v3.2.0`)

> **Language / 언어**: **English (`06-existing-vault-migration-and-repatch-guide.md`, Current)** · **[한국어 (`06-existing-vault-migration-and-repatch-guide.ko.md`)](06-existing-vault-migration-and-repatch-guide.ko.md)**
>
> This guide shows how any existing Obsidian user — whether your vault uses **PARA**, **Zettelkasten**, **Johnny.Decimal**, **flat folders**, a **`v2.0.x` / `v3.0.0` / `v3.1.0` obsidian-llm-wiki-os layout**, or a **custom layout** on **Windows, macOS, or Linux** — can non-destructively graft (**"repatch"**) or upgrade to **Obsidian LLM-Wiki OS v3.2.0** without moving a single note, breaking a single wikilink, or disabling an existing plugin. (For beginner `--tier starter`, per-device centralization, Copy-First `shadow_centralize.py`, and Rail 13 Dual Guard, also see **[`09. Safe Centralization & Beginner Dual Guard Playbook`](09-safe-centralization-and-beginner-guard-guide.md)**.)

---

## 1. Core Philosophy: Graft First, Never Force a Rewrite

Most vault templates expect you to abandon years of notes and start from an empty folder. **Obsidian LLM-Wiki OS v3.2.0** is designed around the opposite contract via [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py) (pure Python 3.10+ standard library — **zero third-party dependencies**):

| Safety Guarantee | How It Is Enforced in `repatch_existing_vault.py` |
|:---|:---|
| **1. Zero Mutations by Default** | Running without `--apply` (or with `--dry-run`) performs a read-only inspection and prints the exact mutation plan (`create_file`, `update_file`, `merge_file`, `ensure_dir`, `skip_preserved`). |
| **2. Zero User Note Relocation** | `--raw-mode hybrid_inplace` (the default for `repatch` and `upgrade`) leaves every existing top-level folder and Markdown note **exactly where it lives**. No notes are moved into `941.raw/`. |
| **3. Zero Plugin Setting Loss** | Existing plugins in `.obsidian/community-plugins.json` are preserved and merged additively; existing `.obsidian/plugins/<id>/data.json` files are **never overwritten**. |
| **4. Atomic Pre-Op Snapshot & SHA-256 Rollback** | Before `--apply` touches disk, every file scheduled for `update_file` or `merge_file` is backed up with its `sha256_before` digest under `900.maintenance/910.codey/919.logs/repatch-snapshots/<snapshot_id>/`. One command restores everything byte-for-byte. |
| **5. Clean Upgrade Boundary (`v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0`)** | `--mode upgrade` refreshes only managed kernel subtrees and plugin code bundles while strictly preserving `vault-profile.json` overrides (with deep backfill of new schema keys), machine-local `vault-profile.local.json`, `data.json`, legacy v2 top-level folders (`000.inbox`..`500.hub`), custom `921.skill/`, `941.raw/`, `942.wiki/`, local models, and personal calibration data. |

### End-to-End Repatch & Lifecycle Decision Flow

```mermaid
flowchart TD
    START["Existing Obsidian Vault<br/>(PARA / Zettelkasten / Johnny.Decimal / Flat / Custom)"]
    CLONE["Clone obsidian-llm-wiki-os repo<br/>into a separate directory (NOT inside your vault)"]
    DRY["Path A: Pre-Flight Dry-Run<br/>repatch_existing_vault.py --target &lt;YOUR_VAULT&gt; --mode repatch --dry-run"]
    REVIEW{"Inspect Plan:<br/>Preserved dirs &amp; plugins OK?"}
    APPLY["Path B: Non-Destructive Graft (--apply)<br/>Creates atomic snapshot + installs 900.maintenance<br/>+ generates vault-profile.json (hybrid_inplace)"]
    MAP["Customize domains/ports in<br/>912-008.json/vault-profile.json (optional)"]
    BOOT["Cross-Platform Bootstrap<br/>Windows: ,.ps1.bootstrap-windows.ps1<br/>macOS/Linux: bootstrap-unix.sh + vaultcli.sh"]
    VERIFY["Post-Repatch Verification<br/>test_public_smoke.py · audit_public_release.py · vault.agents-map.py"]
    LATER{"Future Event"}
    UPGRADE["Path C: Safe Upgrade (--mode upgrade --apply)<br/>Refreshes kernel &amp; plugins, keeps user data"]
    ROLLBACK["Path D: 1-Command Rollback<br/>--rollback &lt;snapshot_id&gt;<br/>SHA-256 verified byte-for-byte restore"]

    START --> CLONE --> DRY --> REVIEW
    REVIEW -->|Adjust flags: --with-hub / --plugins / --with-hooks| DRY
    REVIEW -->|Approved| APPLY --> MAP --> BOOT --> VERIFY --> LATER
    LATER -->|New OS release| UPGRADE --> VERIFY
    LATER -->|Undo any repatch/upgrade| ROLLBACK
```

---

## 2. Prerequisites & Cloning the Source Repository

Keep the `obsidian-llm-wiki-os` source repository **outside** your existing vault (`repatch_existing_vault.py` intentionally rejects `--target == --source` with exit code `2`).

### Windows (PowerShell 5.1+ / Windows Terminal)

```powershell
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git "C:\Users\<USER>\src\obsidian-llm-wiki-os"
cd "C:\Users\<USER>\src\obsidian-llm-wiki-os"
python --version   # Python 3.10+ required (3.12+ recommended)
```

### macOS / Linux (`bash` / `zsh`)

```bash
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git "$HOME/src/obsidian-llm-wiki-os"
cd "$HOME/src/obsidian-llm-wiki-os"
python3 --version  # Python 3.10+ required (3.12+ recommended)
```

> **Vault Root Environment Variable**: You can omit `--target` on subsequent commands by exporting `OBSIDIAN_VAULT_ROOT` (preferred) or `VAULT_ROOT`. Resolution order is `--target` → `OBSIDIAN_VAULT_ROOT` → `VAULT_ROOT`.

---

## 3. Path A — Pre-Flight & Dry-Run Inspection (Zero Mutations)

Always begin with a dry-run against your real vault path. Nothing is written, renamed, or created on disk.

### Windows (PowerShell)

```powershell
$env:OBSIDIAN_VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"

python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "$env:OBSIDIAN_VAULT_ROOT" `
  --mode repatch `
  --dry-run
```

### macOS / Linux (`bash` / `zsh`)

```bash
export OBSIDIAN_VAULT_ROOT="$HOME/Documents/<YOUR_VAULT>"

python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode repatch \
  --dry-run
```

Add `--json` to inspect the full action array programmatically (useful in CI or before writing a custom script):

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode repatch \
  --dry-run \
  --json
```

### What Pre-Flight Inspects

1. **Existing Top-Level Folder Tree**: Scans `<YOUR_VAULT>` and classifies every existing user folder (e.g., `1_Projects`, `2_Areas`, `3_Resources`, `4_Archives`, `Slipbox`, `Daily Notes`, `Attachments`) under `preserved_user_dirs`. None of these directories are touched.
2. **Obsidian Community Plugins**: Reads `.obsidian/community-plugins.json` (UTF-8 / UTF-8-BOM safe) to list `existing_plugins` and verify that zero user plugins will be dropped.
3. **OS & Target Sanity**: Detects `platform.system()` (`windows`, `darwin`, `linux`), verifies `--target != --source`, and ensures `--target` exists for `repatch` / `upgrade`.
4. **Conflict & Preservation Plan**: Categorizes every planned item into five transparent buckets:
   - `create_file` — new kernel, script, plugin, or profile file that does not exist in `<YOUR_VAULT>` yet.
   - `merge_file` — non-destructive additive merge (`.obsidian/community-plugins.json`, `.gitignore`, `.agents/hooks.json`, or `vault-profile.json`).
   - `update_file` — only appears in `--mode upgrade` for managed kernel code and plugin code files.
   - `ensure_dir` — ensures required runtime directories exist.
   - `skip_preserved` — existing files untouched (including any existing `VAULT.md`, `CLAUDE.md`, `GEMINI.md`, `CURSOR.md`, `CODEX.md`, `OPENCODE.md`, `GROK.md`, plugin `data.json`, or `500.Hub/` / `500.hub/` pages).

---

## 4. Path B — Non-Destructive Graft (`--apply`) & Custom Folder Mapping

Once the dry-run summary matches your expectations, execute the graft with `--apply`.

### 4.1. Choosing `--raw-mode`: `hybrid_inplace` vs `strict_941_raw`

| Raw Mode | Default For | Where Your Notes Live | Best Fit |
|:---|:---|:---|:---|
| **`hybrid_inplace`** *(Recommended)* | `--mode repatch`, `--mode upgrade` | **Right where they already live** (PARA, Zettelkasten, Johnny.Decimal, flat folders, etc.). `941.raw/` is available only for newly routed automation notes if you opt in. | **All existing vaults.** Preserves 100% of existing paths, relative links, Obsidian Sync history, and Dataview queries. |
| **`strict_941_raw`** | `--mode fresh` | Surface folders (`000.Inbox`–`400.Archive`) act as views/maps while all regular Markdown notes are quarantined under `900.maintenance/940.llm-wiki/941.raw/<domain>/` (`RAW_EXEMPT_PREFIXES`: `220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `410.Library/411.Crawls/`, `480.Publish/482.Github/`, `500.Hub/`). | Brand-new vaults built from scratch for maximum automated map/base rendering. |

### 4.2. Recommended `--apply` Commands

#### Minimal Safe Repatch (Kernel + 4 Core Safety Plugins + `hybrid_inplace`)

**Windows (PowerShell):**

```powershell
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --raw-mode hybrid_inplace `
  --plugins minimal `
  --apply
```

**macOS / Linux:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$HOME/Documents/<YOUR_VAULT>" \
  --mode repatch \
  --raw-mode hybrid_inplace \
  --plugins minimal \
  --apply
```

#### Full Feature Repatch (Adds `500.Hub/` 5-Portal Bento Homepage + All 11 Plugins + `.agents/hooks.json`)

**Windows (PowerShell):**

```powershell
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --raw-mode hybrid_inplace `
  --with-hub `
  --plugins all `
  --with-hooks `
  --apply
```

**macOS / Linux:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$HOME/Documents/<YOUR_VAULT>" \
  --mode repatch \
  --raw-mode hybrid_inplace \
  --with-hub \
  --plugins all \
  --with-hooks \
  --apply
```

### 4.3. Exact Flag & Option Reference

| Flag | Values | Behavior |
|:---|:---|:---|
| `--tier` | `starter` · `standard` (default) · `full` | Beginners and single-device starters can use `--tier starter` to install the minimal safe surface (`minimal` plugins + Dual Guard + 3 starter skill cards) and expand to `standard`/`full` later. |
| `--device-id` | device label (e.g., `main-pc`, `nas`) | Writes machine-specific root paths and overrides to `912-008.json/vault-profile.local.json` (excluded from Git & Syncthing) so multi-device sync never clobbers another machine. |
| `--with-hub` | boolean switch (opt-in for `repatch`, auto-on for `fresh`) | Installs the flat 5-portal `500.Hub/` pages (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` — no `500.Hub/AGENTS.md`), detecting existing `500.Hub` or legacy `500.hub` case-insensitively and never overwriting existing files. When paired with `--plugins minimal`, automatically adds `vault-site-hub`. |
| `--plugins` | `minimal` (default) · `all` · `none` · `<csv>` · `installed` (`upgrade` only) | • **`minimal`**: installs `empty-save-guard`, `maintenance-filter`, `safe-startup-mediator`, `status-bar-collapse` (+ `vault-site-hub` if `--with-hub`).<br/>• **`all`**: installs all 11 bundled zero-telemetry plugins (`packages/obsidian-plugins/*` + `llm-wiki-chat`).<br/>• **`<csv>`**: pick exact IDs, e.g. `--plugins empty-save-guard,pdf-power-enhancer,vault-site-hub`.<br/>• **`none`**: installs zero plugins.<br/>Always merges into `.obsidian/community-plugins.json` **without disabling any existing plugins** and **never writes `data.json`**. |
| `--with-hooks` | boolean switch (opt-in) | Copies `.agents/{agents,plugins}` blueprints (preserving existing files; per `VAULT-SKILL-921-ONLY-01`, never creates `.agents/skills/` or `.agents/AGENTS.md`) and non-destructively merges `.agents/hooks.json` entries by canonical JSON deduplication without dropping your custom hooks. |
| `.gitignore` auto-merge | automatic on every `--apply` | Appends or updates only the idempotent marker block `# >>> obsidian-llm-wiki-os managed block >>>` ... `# <<< obsidian-llm-wiki-os managed block <<<`. Every line you wrote outside those markers remains untouched. |

> **Syncthing Users (`.stignore`)**: While `repatch_existing_vault.py` automatically manages `.gitignore`, Syncthing's `.stignore` is left under your control so device-specific sync rules are never disturbed. See [Section 7.2](#72-sync-coexistence-obsidian-sync-syncthing-icloud-onedrive-git) for the recommended `.stignore` block to append manually.

### 4.4. Customizing `vault-profile.json` for Your Existing Folder Taxonomy

During `--apply`, the engine creates your per-vault portability profile at:

```text
<YOUR_VAULT>/900.maintenance/910.codey/912.vein/912-008.json/vault-profile.json
```

(seeded from [`900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json`](../900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json); if you maintain an alias symlink or legacy profile name such as `,.json.vault-profile.json`, keep `vault-profile.json` as the primary file that `repatch_existing_vault.py` reads and preserves on upgrade).

Edit the `domains` and `ports` sections to map **your existing folders** directly — no folder renames needed:

#### Example: Mapping a PARA Vault in `vault-profile.json`

```json
{
  "schema_version": "1.1.0",
  "os_version": "3.2.0",
  "mode": "repatch",
  "raw_mode": "hybrid_inplace",
  "vault": {
    "root": "/Users/<USER>/Documents/<YOUR_VAULT>",
    "name": "<YOUR_VAULT>",
    "platform": "darwin",
    "existing_top_level_dirs": ["0_Inbox", "1_Projects", "2_Areas", "3_Resources", "4_Archives"],
    "preserved_user_dirs": ["0_Inbox", "1_Projects", "2_Areas", "3_Resources", "4_Archives"]
  },
  "domains": {
    "inbox": "0_Inbox",
    "atlas": "3_Resources/Permanent-Notes",
    "vault": "3_Resources/Permanent-Notes",
    "docket": "1_Projects",
    "plan": "1_Projects",
    "field": "2_Areas",
    "areas": "2_Areas",
    "archive": "3_Resources",
    "resource": "3_Resources",
    "publish": "4_Archives/Exports",
    "outbox": "4_Archives/Exports",
    "hub": "500.Hub",
    "maintenance": "900.maintenance",
    "raw": "900.maintenance/940.llm-wiki/941.raw",
    "wiki": "900.maintenance/940.llm-wiki/942.wiki"
  },
  "ports": {
    "ollama": 11434,
    "opendecider": 8000,
    "vault_hub": 17940,
    "mission_control": 17945,
    "llm_wiki_chat": 18793,
    "ghost_bridge": 27129
  }
}
```

#### Quick Mapping Reference by Vault Methodology

| Your Existing Methodology | `domains.inbox` | `domains.vault` | `domains.plan` | `domains.areas` | `domains.resource` |
|:---|:---|:---|:---|:---|:---|
| **PARA** | `0_Inbox` | `3_Resources/Notes` | `1_Projects` | `2_Areas` | `3_Resources` |
| **Zettelkasten** | `00-Fleeting` | `20-Permanent` | `30-Projects` | `40-MOCs` | `10-Literature` |
| **Johnny.Decimal** | `00-09 Meta/01 Inbox` | `10-19 Knowledge` | `20-29 Projects` | `30-39 Operations` | `40-49 Reference` |
| **Flat Vault** | `Inbox` | `.` (vault root) | `Daily` | `Topics` | `Attachments` |

### 4.5. Cross-Platform Bootstrap & CLI Shim Installation

After repatching, run the OS-appropriate bootstrapper to check your toolchain, optionally compile the Rust native accelerator, and install user-level CLI shims.

#### Windows (PowerShell 5.1+)

Script: [`900.maintenance/910.codey/913.shell/913-004.ps1/,.ps1.bootstrap-windows.ps1`](../900.maintenance/910.codey/913.shell/913-004.ps1/,.ps1.bootstrap-windows.ps1)

```powershell
# 1) Toolchain check only (Python, Rust, Go, Node.js, Ollama)
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>"

# 2) Install shims (tcheck, token-tools) into %LOCALAPPDATA%\VaultCli\bin + User PATH
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  -InstallShims

# 3) (Optional Tier 3) Also build Rust vault-rs.exe (external %TEMP% target) & Go vault-hub.exe
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  -BuildNative -InstallShims
```

#### macOS / Linux (`bash` / `zsh`)

Scripts: [`900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh) and [`900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh)

```bash
chmod +x "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
         "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh"

# 1) Toolchain check + AI stack probe
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --check-ai

# 2) Install shims (vaultcli, tcheck, token-tools, tsha, tskeleton, tslice, tid, tlinks)
#    into ${XDG_BIN_HOME:-$HOME/.local/bin}
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --install-shims

# 3) (Optional) Also build native Rust vault-rs binary into external ${TMPDIR:-/tmp}/pub-vault-rs-target
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --build-native \
  --install-shims

# Test the Unix wrapper directly:
vaultcli list
```

> **Cross-Platform Parity Note**: On macOS and Linux, Rust `vault-rs` compiles natively and accelerates `tsha`, `tid`, `tlinks`, `tskeleton`, and `tslice` (with instant fallback via `VAULT_NO_RUST=1`). Go `vault-hub` (`912-003.go`) uses Windows Win32 CIM APIs (Windows x64 only), so `bootstrap-unix.sh` gracefully skips it while Python and Rust tools provide full functionality.

---

## 5. Path C — Safe Version Upgrade (`v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0`)

When a new release of `obsidian-llm-wiki-os` lands, pull the latest source repository and run `--mode upgrade`:

### Step 1 — Update Source Repo & Preview Upgrade (`--dry-run`)

```bash
# In your cloned obsidian-llm-wiki-os source repo:
git pull --ff-only

python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --dry-run
```

*(On Windows PowerShell, use `python -B -X utf8` and `"C:\Users\<USER>\Documents\<YOUR_VAULT>"`.)*

### Step 2 — Apply Upgrade with Atomic Pre-Op Snapshot

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --plugins installed \
  --apply
```

### Exactly What `--mode upgrade` Updates vs. Preserves

| Refreshed Cleanly (`update_file`) / Installed If Missing (`create_file`) | Strictly Preserved (`skip_preserved` / Merged) |
|:---|:---|
| `912-001.py/` (24 scripts) · `912-002.rs/` · `912-003.go/` · `912-004.mjs/` | **`vault-profile.json`** (user overrides preserved + new keys backfilled) · **`vault-profile.local.json`** |
| `913.shell/` · `915.code-harness/` (18 core modules) · `916.tools/mobile-plugins/` | **`.obsidian/plugins/<id>/data.json`** (all user plugin settings) |
| `,.json.vault-profile.template.json` · `912-005.yaml/,.yaml.vault.agents-map.yaml` · `scripts/repatch_existing_vault.py` · `scripts/audit_public_release.py` | **All user notes & top-level folders**, **`941.raw/`**, **`942.wiki/`**, and any **existing** user-customized root/L1 constitution files |
| Missing `VAULT.md`, 6 CLI overlays (`CLAUDE`..`GROK`), and 7 canonical L1 `*/AGENTS.md` (installed non-destructively with `allow_overwrite=False`) + bundled plugin code files (`manifest.json`, `main.js`, `styles.css`, `data.example.json`) | Custom **`921.skill/`** prompts, **`914-009.onnx/` & `onnx/`**, **`914-010.lance/` & `lance/`** (dual layout auto-detected), **`912-011.npz/`**, and personal RSI calibration JSONs (`912-008.json/,.json.spe-chan-rsi-*.json`) |

> **Retired Legacy Artifact Warnings (Zero Automatic Deletions)**: If `--mode upgrade` detects retired `v2/v3.0` artifacts in your vault (`AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `500.hub/AGENTS.md`, `.agents/skills`, `100.vault/160.calendar`, `100.Atlas/160.Calendar`, `931-001.herdr`, `914.data/mobile-plugins`), it **never deletes them automatically** — instead it surfaces actionable `warnings` explaining how to clean them safely after migrating custom notes.

---

## 6. Path D — 1-Command Snapshot Backup, Rollback & Post-Repatch Verification

### 6.1. Listing Snapshots & Rolling Back

Every `--apply` run writes a timestamped snapshot manifest under:

```text
<YOUR_VAULT>/900.maintenance/910.codey/919.logs/repatch-snapshots/<snapshot_id>/
├─ manifest.json   # mode, os_version, overwritten_files (+ sha256_before), created_files, created_dirs
└─ files/          # exact pre-operation bytes of every updated/merged file
```

**List all snapshots in your vault:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --list-snapshots
```

**Preview a rollback (`--dry-run`):**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --rollback repatch-20261204T090000Z-a1b2c3 \
  --dry-run
```

**Execute 1-command byte-for-byte rollback:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --rollback repatch-20261204T090000Z-a1b2c3
```

Rollback guarantees:
1. Verifies the `sha256_before` checksum of every backed-up file before writing it back.
2. Deletes **only** files recorded in `created_files` by that specific snapshot.
3. Prunes **only** empty directories recorded in `created_dirs` (if you added any personal note inside a directory after repatching, that directory is safely skipped and reported under `skipped_nonempty_dirs`).

### 6.2. Post-Repatch Verification Checklist

Run these three verification commands after any repatch or upgrade:

```powershell
# 1) Source-repo E2E mock-vault smoke suite (run from cloned obsidian-llm-wiki-os repo)
python -B -X utf8 tests/test_public_smoke.py

# 2) Source-repo 5-Layer public release & syntax gate (run from cloned repo)
python -B -X utf8 scripts/audit_public_release.py

# 3) Target-vault VAULT.md & 7 L1 */AGENTS.md contract check (for --tier standard / full 7-domain vaults)
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
python -B -X utf8 "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.vault.agents-map.py"
```

```bash
# macOS / Linux equivalent:
python3 -B -X utf8 tests/test_public_smoke.py
python3 -B -X utf8 scripts/audit_public_release.py
VAULT_ROOT="$OBSIDIAN_VAULT_ROOT" python3 -B -X utf8 \
  "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.vault.agents-map.py"
```

Finally, restart Obsidian (or open **Settings → Community plugins → Reload plugins**), verify your existing plugins remain enabled, and check **Maintenance Filter** so `900.maintenance` stays out of your everyday Search/Quick Switcher noise.

---

## 7. Platform Notes, Sync Coexistence & Troubleshooting

### 7.1. Windows vs. macOS / Linux Comparison

| Component | Windows 10/11 x64 | macOS / Linux |
|:---|:---|:---|
| `repatch_existing_vault.py` | Full support (`python -B -X utf8`) | Full support (`python3 -B -X utf8`) |
| Bootstrap & Shims | `913-004.ps1/,.ps1.bootstrap-windows.ps1` → `%LOCALAPPDATA%\VaultCli\bin` | `913-005.sh/bootstrap-unix.sh` + `vaultcli.sh` → `~/.local/bin` |
| Rust `vault-rs` accelerator | Supported (`%TEMP%\pub-vault-rs-target`) | Supported (`${TMPDIR:-/tmp}/pub-vault-rs-target`) |
| Go `vault-hub` (`:17940`) | Supported (`CGO_ENABLED=0`) | Skipped gracefully (Win32 CIM APIs — Windows x64 only) |
| `native-os-file-drag` plugin | Full Windows `CF_HDROP` native drag-out | Desktop-only Windows plugin; omit on macOS/Linux via `--plugins minimal` or CSV |
| All other 10 Obsidian plugins | Full support | Full support (`vault-site-hub`, `media-studio`, `empty-save-guard`, `maintenance-filter`, `pdf-power-enhancer`, `safe-startup-mediator`, etc.) |

### 7.2. Sync Coexistence (Obsidian Sync, Syncthing, iCloud Drive, OneDrive, Git)

Heavy local caches and vector indexes should **never** sync across mobile or cloud storage:

- **Git**: Automatically handled by the managed `.gitignore` block injected by `repatch_existing_vault.py`.
- **Syncthing (`.stignore`)**: Append the following patterns to `<YOUR_VAULT>/.stignore` so only Markdown notes, profiles, and lightweight plugins sync:
  ```gitignore
  (?d)__pycache__
  (?d).venv
  (?d)*.pyc
  (?d)900.maintenance/910.codey/914.data/914-009.onnx
  (?d)900.maintenance/910.codey/914.data/914-010.lance
  (?d)900.maintenance/910.codey/914.data/onnx
  (?d)900.maintenance/910.codey/914.data/lance
  (?d)900.maintenance/910.codey/914.data/_runtime
  (?d)900.maintenance/910.codey/919.logs
  (?d)900.maintenance/910.codey/911.test/shadow-staging
  (?d)900.maintenance/910.codey/912.vein/912-008.json/vault-profile.local.json
  (?d).obsidian/workspace*.json
  ```
- **Obsidian Sync**: Add `900.maintenance/910.codey/914.data/914-009.onnx`, `900.maintenance/910.codey/914.data/914-010.lance` (plus unnumbered `914.data/onnx`, `914.data/lance` if used), `900.maintenance/910.codey/914.data/_runtime`, and `900.maintenance/910.codey/919.logs` to **Settings → Sync → Excluded folders**.
- **iCloud Drive / OneDrive**: Keep ONNX models and LanceDB indexes outside cloud-synced folders (or mark `914.data/` as local-only) to prevent file-locking conflicts during vector updates.

### 7.3. Troubleshooting Table

| Symptom | Root Cause | Resolution |
|:---|:---|:---|
| `[ERROR] --target must not be the same directory as --source repository.` | You pointed `--target` at the cloned `obsidian-llm-wiki-os` repo itself. | Clone `obsidian-llm-wiki-os` into a separate folder (e.g., `~/src/obsidian-llm-wiki-os`) and pass your real vault to `--target`. |
| `900.maintenance` notes clutter Quick Switcher or Graph View | `maintenance-filter` plugin is installed but not yet enabled in Obsidian. | Open **Settings → Community plugins**, reload plugins, and enable **Maintenance Filter** (defaults to hiding `900.maintenance` and `941.raw`). |
| Existing community plugin stopped working after repatch | Rare CSS or startup timing overlap with another performance plugin. | Toggle off `safe-startup-mediator` or disable only the conflicting plugin in **Settings → Community plugins**; your original plugin's `data.json` is untouched. To undo completely, run `--rollback <snapshot_id>`. |
| `vault-site-hub` renders raw codeblock text on `500.Hub/home.md` | `--with-hub` was used with `--plugins none`, or Obsidian hasn't reloaded plugins yet. | Re-run with `--plugins vault-site-hub --apply` (or copy `packages/obsidian-plugins/vault-site-hub/`), reload plugins in Obsidian, and enable **Vault Site Hub**. |
| `tcheck` or `vaultcli` command not found after bootstrap | Shell `PATH` has not refreshed yet. | Restart your terminal (Windows: `%LOCALAPPDATA%\VaultCli\bin`; macOS/Linux: add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` or `~/.bashrc`). |
| Want to bypass Rust binaries immediately | Native binary mismatch or debugging Python behavior. | Set `VAULT_NO_RUST=1` (`$env:VAULT_NO_RUST="1"` on PowerShell) for instant pure-Python fallback. |

---

## 8. Next Steps

- **Beginner Safe Centralization & Dual Guard (`v3.2.0` NEW)**: Read **[`09. Safe Centralization & Beginner Dual Guard Playbook`](09-safe-centralization-and-beginner-guard-guide.md)** for `--tier starter`, Copy-First `shadow_centralize.py`, Plan A/B, Rail 13 Dual Guard, and Free Cloud API vs Local LLM guidance.
- **Explore `v3.2.0` architecture & `gscan` security gate**: Read **[`08. v3.2.0 Architecture & Security Gate Guide`](08-v3-architecture-and-security-gate-guide.md)** for the 2-tier `VAULT.md` constitutions, `v2.0.x → v3.2.0` folder taxonomy, Atlas gates, `gscan` 5-layer Git security gate (with Engine A), Turbo Hybrid retrieval, and Vault Mission Control v6.0 blueprint.
- **Train your own local self-improving assistant**: Read **[`07. Personal Spe-chan RSI Guide`](07-personal-spe-chan-rsi-guide.md)** to wire the zero-hardcoding Personal Spe-chan RSI engine to your own vault notes and hardware.
- **Explore the 11 bundled plugins**: See [`packages/obsidian-plugins/README.md`](../packages/obsidian-plugins/README.md) and [`packages/homepage-hub/README.md`](../packages/homepage-hub/README.md).
- **Adopt PMEST v2 naming selectively**: See [`04. PMEST v2 Naming & Bootstrap Guide`](04-pmest-v2-naming-and-bootstrap-guide.md) (completely optional under `hybrid_inplace`).
