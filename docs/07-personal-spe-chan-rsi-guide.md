# 07. Personal Spe-chan RSI (Recursive Self-Improvement) Engine Guide (`v3.1.0`)

> **Language / 언어**: **English (`07-personal-spe-chan-rsi-guide.md`, Current)** · **[한국어 (`07-personal-spe-chan-rsi-guide.ko.md`)](07-personal-spe-chan-rsi-guide.ko.md)**
>
> This guide teaches any Obsidian user how to initialize, train, evaluate, and safely operate **their own Personal Spe-chan RSI (Recursive Self-Improvement) Engine** — tailored exclusively to **your vault, your language, your topics, and your local hardware**, with **zero hardcoded author domains**, **zero cloud API cost**, and **five hard safety invariants**.

---

## 1. Philosophy: Zero-Hardcoding Organic Discovery

A local AI assistant trained on someone else's vocabulary is fragile: it over-indexes on the author's hobbies, courses, or language while missing your terminology, abbreviations, and note structure.

**Personal Spe-chan RSI** ([`900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py)) is built with Python 3.12+ standard library first (zero third-party runtime requirements) around **Zero-Hardcoding Organic Discovery**:

- **Blank Slate by Default**: Your starter profile ([`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json)) ships with completely empty `organicSeeds` (`domainSeeds: []`, `customAliases: {}`, `queryExpansions: {}`, `extraNegativeQueries: []`). Zero pre-baked author domains exist anywhere in the engine.
- **Four Purely Local Learning Signals**: Every improvement proposal is mined exclusively from **your own vault**:
  1. **Your Notes (`paths.notesRoots`)**: YAML frontmatter (`title`, `aliases`, `tags`, `target`, `matter`), Markdown headings, and recurring `[[wikilinks]]` — whether your vault uses `hybrid_inplace` (PARA, Zettelkasten, Johnny.Decimal, flat folders) or `strict_941_raw` (`941.raw/`, `100.Atlas/`, `300.Field/`).
  2. **Your Query Telemetry (`paths.telemetryJsonl`)**: Real local search misses and low-confidence queries (`score < lowScoreTelemetryCutoff`, default `0.62`) from `twiki`, `tgrep`, `hsearch`, and the Read-Only Wiki Chat daemon (`127.0.0.1:18793`).
  3. **Your Blunder Logs (`paths.blunderDirs`)**: Recurring failure patterns and unguarded blunder entries recorded in `900.maintenance/920.prompt/921.skill/921-300.corskill/*-blunders.md`.
  4. **Your Local Script & Skill ASTs (`paths.scriptsDirs`, `paths.cskillDir`)**: Local Python tool ASTs and `.cskill` contracts so RSI surfaces silent exception blocks, missing `.cskill` protocol docs, and unregistered `file_id` metadata.
- **100% Local & Language-Agnostic**: Works on English, Korean, Japanese, European, or mixed-language vaults, on CPU-only laptops (Tier 1, `--offline`) up through multi-model GPU workstations (Tier 3), with `$0` cloud token cost.

---

## 2. Architecture & Closed-Loop RSI Pipeline

The engine executes a strictly bounded, inspectable, reversible **7-stage closed loop** (plus `dashboard` reporting and a unified `cycle` orchestrator):

```mermaid
flowchart TD
    INIT["1. init<br/>Bootstrap ,.json.spe-chan-rsi-profile.json &amp; empty calibration<br/>from spe_chan_rsi_profile.template.json"]
    OBS["2. observe<br/>Scan notesRoots + telemetryJsonl +<br/>blunderDirs + scriptsDirs AST -&gt; stateJson"]
    MINE["3. mine-gaps<br/>Organically mine missing aliases, low-score queries (&lt;0.62),<br/>blunder gaps &amp; AST gaps"]
    PROP["4. propose [--use-llm]<br/>Rank bounded lossless proposals -&gt; proposalsJson<br/>(Deterministic offline + optional OpenDecider/Ollama critic)"]
    EVAL["5. evaluate<br/>Before/After positive goldset recall +<br/>Negative-control 0-FP + Overfitting + GUARDIAN checks"]
    GATE{"Verdict == PASS_PROMOTABLE<br/>&amp; All 5 Invariants PASS?"}
    REJECT["Hold / Reject (NO_NET_GAIN or REJECTED)<br/>Log rationale to dashboardMd<br/>(Calibration untouched)"]
    PROM["6. promote --auto-apply<br/>Pre-op snapshot -&gt; update calibrationJson -&gt;<br/>append SHA-256 ledger -&gt; optional :18793/reload"]
    DASH["dashboard<br/>Render human audit board<br/>911.test/,.test.personal-rsi-status.md"]
    ROLL["7. rollback --cycle-id &lt;id&gt; | --latest<br/>1-command SHA-256 verified restore<br/>from 919.logs/rsi-backups/"]

    INIT --> OBS --> MINE --> PROP --> EVAL --> GATE
    GATE -->|FAIL, NO_NET_GAIN, or dry-run| REJECT --> DASH
    GATE -->|PASS_PROMOTABLE + explicit --auto-apply| PROM --> DASH
    PROM -.->|Any unexpected regression| ROLL --> DASH
```

### Engine Artifacts & State Files (Strictly Scoped)

All RSI configuration, state, backup, and dashboard files live exclusively inside `900.maintenance/`:

| File / Profile Key (`paths.*`) | Default Relative Path Inside `<YOUR_VAULT>` | Role |
|:---|:---|:---|
| Personal Profile (`--profile`) | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-profile.json` | User-owned RSI profile seeded from `spe_chan_rsi_profile.template.json` |
| `telemetryJsonl` | `900.maintenance/910.codey/919.logs/,.jsonl.spe-chan-rsi-telemetry.jsonl` | Append-only local query/score telemetry stream |
| `stateJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-state.json` | Latest vault observation snapshot (corpus stats, telemetry, blunders, AST opportunities) |
| `proposalsJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-proposals.json` | Staged ranked proposals awaiting review/evaluation |
| `calibrationJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-calibration.json` | Active promoted personal calibration (`aliases`, `query_expansions`, `metadata`) |
| `ledgerJsonl` | `900.maintenance/910.codey/919.logs/,.jsonl.spe-chan-rsi-ledger.jsonl` | Immutable SHA-256 promotion & rollback audit ledger |
| `backupsDir` | `900.maintenance/910.codey/919.logs/rsi-backups` | Pre-promotion calibration snapshots keyed by `<cycle_id>` |
| `dashboardMd` | `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md` | Human-readable Markdown RSI status & diff report openable directly in Obsidian |

---

## 3. Profile & Hardware Customization (3 Deployment Tiers)

Personal Spe-chan RSI scales cleanly from a GPU-free laptop to a dedicated 16GB+ VRAM workstation by editing `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-profile.json` (initialized from [`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json)) alongside [`packages/ai-stack/ollama-models.json`](../packages/ai-stack/ollama-models.json).

### 3.1. Three Hardware Tiers at a Glance

| Tier | Hardware Profile | Local LLM Configuration (`ollamaSlots` & CLI Flag) | Capabilities & Trade-Offs |
|:---|:---|:---|:---|
| **Tier 1 — CPU / Offline Deterministic** | Any Windows / macOS / Linux laptop · 4-core CPU · 8GB RAM · **No GPU, No Ollama required** | `"useLocalLlmOptional": false` (or pass global `--offline`) | Runs 100% deterministic entity/alias mining, telemetry gap detection, before/after goldset evaluation, negative-control `0`-FP gating, SHA-256 ledger, and rollback in seconds with zero VRAM and zero HTTP calls. |
| **Tier 2 — 8GB VRAM (`airq` Swap Profile)** *(Recommended)* | 8-core CPU · 16–32GB RAM · **NVIDIA 8GB VRAM (RTX 3060/4060+)** or Apple Silicon 16GB Unified | `"plannerModel": "qwen3.8-4b:latest"` (or `qwen2.5:3b` / `llama3.2:3b`)<br/>`"criticModel": "imajev-2b-gguf-cpu:latest"` (`"criticNumGpu": 0`)<br/>`"synthesisModel": "spark-x2.6-1.7b:latest"`<br/>`"plannerKeepAlive": 0`, `"synthesisKeepAlive": 0` | Full 3-Model CoT + optional `--use-llm` critic scoring on 8GB VRAM! Critic stays pinned to system RAM (`num_gpu=0`, 0 MiB VRAM), while Planner and Synthesis alternate GPU residency via `keep_alive=0`. |
| **Tier 3 — 12–16GB+ VRAM Full Production** | 12–16-core CPU · 32–64GB RAM · **NVIDIA 12–16GB+ VRAM (RTX 4070 Ti/4080+)** or Apple Silicon 32GB+ | Same 3-Model CoT models with `"plannerKeepAlive": -1`, `"synthesisKeepAlive": -1` + `OpenDecider-small` (`127.0.0.1:8000/v1/systemone`, `opendeciderSharpThreshold: 0.85`) | Zero model swap latency; concurrent 3-Model CoT + `Harrier-OSS-v1-0.6B` (1024d ONNX) + `Jina-Reranker-v3.5` + calibrated `OpenDecider-small` System-1 routing (`--use-llm`). |

### 3.2. Example Profile Customizations

#### A. Tier 1 (Pure CPU / Offline, Custom PARA Vault + Private Folder Exclusion)

```json
{
  "schemaVersion": "2.0.1",
  "profileId": "personal-cpu-para",
  "ollamaSlots": {
    "useLocalLlmOptional": false
  },
  "paths": {
    "notesRoots": [
      "1_Projects",
      "2_Areas",
      "3_Resources"
    ]
  },
  "safetyGuards": {
    "defaultDryRun": true,
    "guardianLosslessInvariant": true,
    "requireZeroNegativeRegression": true,
    "requireSnapshotBeforePromote": true,
    "requireSha256Ledger": true,
    "triggerWarmDaemonReload": false,
    "forbidDomains": [
      "4_Archives/Private-Journal",
      "2_Areas/Tax-And-Banking"
    ]
  }
}
```

#### B. Tier 2 (8GB VRAM Using Standard Public Ollama Models)

If you prefer off-the-shelf Ollama registry models instead of custom GGUF imports, swap the model slots directly in `,.json.spe-chan-rsi-profile.json`:

```json
{
  "ollamaSlots": {
    "plannerModel": "qwen2.5:3b",
    "criticModel": "llama3.2:3b",
    "synthesisModel": "qwen2.5:1.5b",
    "criticNumGpu": 0,
    "plannerKeepAlive": 0,
    "synthesisKeepAlive": 0,
    "criticTemperature": 1.646,
    "useLocalLlmOptional": true,
    "httpTimeoutSec": 8
  }
}
```

Pull those models in one step on Windows, macOS, or Linux:

```bash
ollama pull qwen2.5:3b
ollama pull llama3.2:3b
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text
```

---

## 4. The Five Hard Safety Invariants

Self-improving loops are only trustworthy when failure is structurally bounded. Personal Spe-chan RSI enforces **five hard invariants** directly in Python — none of them rely on "asking the LLM to be careful":

| # | Hard Invariant | Profile Guard / Threshold Keys | What It Enforces |
|:-:|:---|:---|:---|
| **1** | **Default `--dry-run` (Human-in-the-Loop)** | `safetyGuards.defaultDryRun: true` | `promote` and `cycle` run in **dry-run mode by default** — zero writes to `calibrationJson` unless you explicitly pass `--auto-apply`. |
| **2** | **`GUARDIAN` Lossless Invariant** | `safetyGuards.guardianLosslessInvariant: true`<br/>`maxAliasesPerCycle: 30` · `maxExpansionsPerCycle: 20` · `maxAliasFanoutPerEntity: 8` | Guarantees **0 content deletion** (`lost_aliases == []`, `lost_expansions == []`) and blocks lossy markers (`delete_existing_aliases`, `truncate_calibration`, `disable_readonly_jail`, `drop_user_notes`, etc.). Every cycle is strictly additive and fanout-capped. |
| **3** | **Anti-Overfitting & Negative-Control `0`-Regression Gate** | `minNoteSupportForExpansion: 2` · `minAliasLength: 2`<br/>`minRecallGainForPromotion: 0.0`<br/>`maxNegativeFalsePositives: 0`<br/>`requireZeroNegativeRegression: true` | Rejects single-character noise and under-supported terms (`support < 2`), measures before/after positive recall (`recall_before` → `recall_after`, `recall_gain >= minRecallGainForPromotion`), and probes synthetic out-of-vault queries plus your `extraNegativeQueries` where **even 1 false positive (`negative_fp_after > 0`) forces `verdict: "REJECTED"`**. |
| **4** | **Pre-Promotion Snapshot + SHA-256 Ledger + 1-Command Rollback** | `requireSnapshotBeforePromote: true`<br/>`requireSha256Ledger: true`<br/>`backupsDir` · `ledgerJsonl` | Before writing `calibrationJson`, atomically backs up the previous calibration into `919.logs/rsi-backups/<cycle_id>/`, writes before/after SHA-256 digests and evaluation metrics to `ledgerJsonl`, and supports instant `rollback --cycle-id <id>` (or `--latest`). |
| **5** | **Strict Scope Isolation (Never Mutates User Prose)** | `paths.*` allowlist + `safetyGuards.forbidDomains` | RSI **only** writes its structured JSON state/proposal/calibration files (`912-008.json/`), logs/snapshots (`919.logs/`), and the status Markdown dashboard (`911.test/,.test.personal-rsi-status.md`). It **never** silently edits, renames, reformats, or deletes any user prose Markdown note. |

---

## 5. Complete CLI Recipes (All 9 Subcommands)

All 9 subcommands are executed through `900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py`.

> **Important CLI Syntax Rule**: Global options (`--vault <path>`, `--profile <path>`, `--offline`) are placed **BEFORE** the subcommand name. Every subcommand automatically prints structured UTF-8 JSON to stdout.

### Shell Setup

**Windows (PowerShell 5.1+):**

```powershell
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
$RSI = "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.spe-chan.personal-rsi.py"
```

**macOS / Linux (`bash` / `zsh`):**

```bash
export VAULT_ROOT="$HOME/Documents/<YOUR_VAULT>"
RSI="$VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py"
```

### 5.1. All 9 Subcommands Quick Reference

| # | Subcommand & Options | Mutates `calibrationJson`? | Primary Purpose |
|:-:|:---|:---:|:---|
| 1 | `init [--force]` | Initializes empty file | Bootstraps `,.json.spe-chan-rsi-profile.json`, empty calibration & runtime dirs |
| 2 | `observe` | No (writes `stateJson`) | Inspects OS/endpoint health, `notesRoots`, `telemetryJsonl`, `blunderDirs`, script ASTs |
| 3 | `mine-gaps` | No (stdout JSON) | Organically mines grounded alias, expansion, blunder, and AST gaps |
| 4 | `propose [--use-llm]` | No (writes `proposalsJson`) | Ranks lossless RSI proposals (deterministic offline + optional local LLM critic) |
| 5 | `evaluate` | No (read-only benchmark) | Runs before/after goldset recall, `0`-FP negative control, overfitting & GUARDIAN checks |
| 6 | `promote [--auto-apply]` | Only with `--auto-apply` | Dry-run by default; with `--auto-apply` snapshots, updates `calibrationJson`, logs SHA-256 ledger |
| 7 | `rollback [--cycle-id <id>] [--latest]` | Restores previous snapshot | 1-command SHA-256 verified restore of a `PROMOTED` cycle (defaults to `--latest`) |
| 8 | `dashboard` | No (writes `dashboardMd`) | Renders Obsidian-ready Markdown status board at `911.test/,.test.personal-rsi-status.md` |
| 9 | `cycle [--auto-apply] [--use-llm]` | Only with `--auto-apply` | Runs full closed loop: `init -> observe -> mine-gaps -> propose -> evaluate -> promote -> dashboard` |

### 5.2. Runnable Subcommand Recipes

*(Examples below show bash/zsh; on Windows PowerShell, substitute `python` for `python3` and `"$env:VAULT_ROOT"` for `"$VAULT_ROOT"`.)*

#### 1) `init` — Bootstrap Your Personal RSI Profile (Zero Pre-Baked Domains)

```powershell
# Windows (PowerShell)
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" init
```

```bash
# macOS / Linux
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" init

# Reset profile & calibration back to a clean template (explicit opt-in):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" init --force
```

#### 2) `observe` — Discover Your Vault Vocabulary, Telemetry, Blunders & ASTs

```bash
# Standard probe (checks local endpoints if reachable):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" observe

# Tier 1 strict offline mode (skips all loopback HTTP probes):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline observe
```

#### 3) `mine-gaps` — Locate Retrieval Blind Spots & Coverage Gaps

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline mine-gaps
```

Cross-references observed frontmatter/tags/headings against active `calibrationJson` and low-score telemetry (`< 0.62`) to emit grounded `candidate_aliases`, `candidate_expansions`, `blunder_gaps`, and `ast_gaps`.

#### 4) `propose` — Rank Bounded Lossless Self-Improvement Candidates

```bash
# Pure deterministic offline proposals (Tier 1):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline propose

# Enable optional local OpenDecider / Ollama critic scoring (Tier 2 / Tier 3):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" propose --use-llm
```

Every proposal is checked against `FORBIDDEN_LOSSY_MARKERS` and `GUARDIAN` invariants (`invariant_ok: true`) before being staged into `proposalsJson`.

#### 5) `evaluate` — Before/After Goldset Recall & Negative-Control Gate

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline evaluate
```

Simulates applying the mined additions in memory and prints the full verification JSON:
- `verdict`: `"PASS_PROMOTABLE"` · `"NO_NET_GAIN"` · `"REJECTED"` (exits `1` if `"REJECTED"`, `0` otherwise)
- `recall_before`, `recall_after`, `recall_gain`
- `negative_probes_total`, `negative_fp_before`, `negative_fp_after`, `negative_abstention_ok`
- `overfitting_guard_ok`, `guardian_lossless_ok`, `lost_aliases`, `lost_expansions`

#### 6) `promote` — Dry-Run Preview & Explicit `--auto-apply` Promotion

```bash
# Default safe preview (zero changes to calibrationJson):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline promote

# Apply ONLY after reviewing the evaluation gate & diff:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" promote --auto-apply
```

When `--auto-apply` succeeds and `verdict == "PASS_PROMOTABLE"`, the engine:
1. Saves a pre-promotion backup under `900.maintenance/910.codey/919.logs/rsi-backups/<cycle_id>/`.
2. Atomically writes the updated `calibrationJson` (UTF-8 no BOM, LF, `fsync` + `os.replace`).
3. Appends a SHA-256 ledger record (`cycle_id`, `sha256_before`, `sha256_after`, evaluation metrics) to `,.jsonl.spe-chan-rsi-ledger.jsonl`.
4. If `triggerWarmDaemonReload: true` and `127.0.0.1:18793` is reachable (and `--offline` was not set), sends `POST /reload` so the Read-Only Wiki Chat plugin picks up the new calibration immediately.

#### 7) `rollback` — 1-Command Restore to Any Prior Promoted Cycle

```bash
# Roll back the most recent PROMOTED cycle:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" rollback --latest

# Or roll back a specific cycle_id from ,.jsonl.spe-chan-rsi-ledger.jsonl:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" rollback --cycle-id rsi-personal-20261204-090000-a1b2c3
```

Verifies the snapshot's pre-promotion SHA-256 checksum, atomically restores `calibrationJson`, appends a `ROLLED_BACK` record to `ledgerJsonl`, and reloads `:18793` if running.

#### 8) `dashboard` — Render the Obsidian Markdown Audit Board

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline dashboard
```

Writes `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md` (UTF-8 no BOM, LF) summarizing vault coverage, discovered entities, ranked proposals, before/after recall & negative-control scores, and SHA-256 ledger history.

#### 9) `cycle` — Full Closed-Loop Orchestrator (Safe Dry-Run by Default)

```powershell
# Windows (PowerShell) — Recommended weekly human-in-the-loop review (dry-run by default):
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" --offline cycle

# Windows (PowerShell) — Auto-promote ONLY if all 5 safety invariants & 0-FP gate PASS:
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" cycle --use-llm --auto-apply
```

```bash
# macOS / Linux — Dry-run offline review:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline cycle

# macOS / Linux — Full Tier 2/3 closed-loop with local LLM critic & gated promotion:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" cycle --use-llm --auto-apply
```

---

## 6. Recommended Operating Cadence & Seeding Tips

1. **First Week (Observation Only)**: Run `init`, customize `paths.notesRoots` (if using `hybrid_inplace` folders like PARA) and `safetyGuards.forbidDomains` inside `,.json.spe-chan-rsi-profile.json`, then run `--offline cycle` (dry-run) and open `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md` in Obsidian.
2. **Weekly Human-in-the-Loop Loop**:
   - Review newly discovered aliases and query expansions in `,.test.personal-rsi-status.md`.
   - Add domain-specific bilingual shorthand you want prioritized under `organicSeeds.customAliases`, and add tricky false-friend queries under `organicSeeds.extraNegativeQueries` to harden the negative-control gate.
   - Approve with `promote --auto-apply` once you are happy with the diff.
3. **1-Second Environment Variable Escape Hatches**: To compare raw search against OSK/RSI calibration during debugging without touching any files on disk:
   - `VAULT_NO_TURBO_HYBRID=1` — bypasses v3.1.0 Turbo Hybrid (`bm25s` + Hub-Damped PPR + 3-Way RRF)
   - `VAULT_NO_OSK_FUSION=1` — disables OSK fusion scoring
   - `VAULT_NO_LEXICAL_SQLITE=1` — bypasses the external SQLite BM25 sidecar
   - `VAULT_NO_STALENESS_LINT=1` — disables SHA-256 staleness tracking
   - `VAULT_NO_RUST=1` — forces pure-Python path for `vault-rs` tools

---

## 7. Troubleshooting

| Symptom | Likely Cause | Fix |
|:---|:---|:---|
| `unrecognized arguments: --vault` | `--vault` / `--profile` / `--offline` was placed *after* the subcommand name. | Place global options **before** the subcommand: `python -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline cycle`. |
| `propose --use-llm` reports Ollama / OpenDecider unreachable | Local model server is stopped or you are on a Tier 1 CPU-only laptop. | Pass global `--offline` (or set `"useLocalLlmOptional": false` in `,.json.spe-chan-rsi-profile.json`) for zero-network deterministic mode, or start `ollama serve` for Tier 2/3. |
| `evaluate` returns `verdict: "REJECTED"` with `negative_fp_after > 0` | A proposed alias is too short or overly generic and triggered a negative-control probe. | Increase `thresholds.minAliasLength` (`2 -> 3`) or `minNoteSupportForExpansion` (`2 -> 3`), remove the overly broad term from `organicSeeds.customAliases`, and re-run `evaluate`. |
| `observe` finds `0` notes in a repatched existing vault | Your notes live in custom folders (e.g., `1_Projects`, `Slipbox`) not listed in default `paths.notesRoots`. | Add your existing top-level note folders to `paths.notesRoots` inside `912-008.json/,.json.spe-chan-rsi-profile.json`. |
| Want to exclude diaries or sensitive folders from RSI completely | Folder sits inside one of `paths.notesRoots`. | Add its relative path prefix to `safetyGuards.forbidDomains` (e.g., `["Journal/Private"]`) and re-run `observe`. |
| Search quality regressed after a promotion | An accepted expansion drifted ranking on a subtle personal query. | Run `rollback --latest` (or `--cycle-id <cycle_id>`), then add that query to `organicSeeds.extraNegativeQueries` so the regression is permanently blocked. |

---

## 8. Related Documentation

- **[`08. v3.1.0 Architecture & Security Gate Guide`](08-v3-architecture-and-security-gate-guide.md)** — 2-tier `VAULT.md` constitutions, `v2.0.x → v3.1.0` folder taxonomy, Atlas gates, `gscan` 5-layer Git pre-push gate, Turbo Hybrid retrieval, and Vault Mission Control v6.0 blueprint.
- **[`06. Existing Vault Migration & Repatch Guide`](06-existing-vault-migration-and-repatch-guide.md)** — Graft Obsidian LLM-Wiki OS onto any existing vault non-destructively before initializing Personal Spe-chan RSI.
- **[`packages/ai-stack/README.md`](../packages/ai-stack/README.md)** — Full local AI stack setup (`requirements-ai.txt`, `docker-compose.ai.yml`, `bootstrap-ai-stack.py`).
- **[`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json)** & **[`packages/ai-stack/ollama-models.json`](../packages/ai-stack/ollama-models.json)** — Canonical schema templates.
- **[`packages/spe-chan-obsidian-plugin/README.md`](../packages/spe-chan-obsidian-plugin/README.md)** — Read-Only Wiki Chat sidebar plugin (`127.0.0.1:18793`).
