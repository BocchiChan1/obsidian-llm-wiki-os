#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Obsidian LLM-Wiki OS — Read-Only Discovery & Copy-First Shadow Centralization Engine (v3.2.0).

Pure Python 3.10+ standard library (Windows / macOS / Linux). Zero third-party dependencies.

Safety Contract:
  1. `discover` is 100% READ-ONLY on scanned source roots (zero writes to source dirs).
  2. `stage` is STRICT COPY-FIRST: never moves, renames, or deletes any original file.
     Verifies SHA-256 of every original file before and after copying into
     `900.maintenance/910.codey/911.test/shadow-staging/<device_id>/<zone_id>/`,
     and NEVER copies forbidden secret files (`.env*`, `*.pem`, `*.key`, `id_rsa*`) or >2MiB unscanned blobs.
     Defaults to `--dry-run` unless `--apply` is explicitly passed.
  3. Automatically scans UTF-8, UTF-8-BOM, CP949, and UTF-16LE/BE files for hardcoded absolute
     paths (Windows drives, UNC & JSON-escaped UNC, POSIX/macOS/NAS/WSL mounts), plaintext
     secrets (always masked), conflicting AI config files, and high-risk backup/sync/scheduler keywords.
  4. Auto-drafts a paired H3+ Skill Card under `921.skill/921-000.cskill/` (non-destructive).
  5. `verify-cutover` enforces a deterministic multi-check gate across BOTH manifest entries and all
     on-disk files under `files/`, blocking traversal, empty manifests, unresolved hardcoded paths,
     secrets, syntax errors, conflicting configs, source drift, missing skill docs, or missing backups.
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

ENGINE_VERSION = "3.2.0"
STAGING_REL = "900.maintenance/910.codey/911.test/shadow-staging"
SKILL_CSKILL_REL = "900.maintenance/920.prompt/921.skill/921-000.cskill"
MAX_SCAN_BYTES = 2 * 1024 * 1024

SKIP_DIR_NAMES: frozenset[str] = frozenset({
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    "target",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".stfolder",
    ".stversions",
    "repatch-snapshots",
})

CODE_EXTS: frozenset[str] = frozenset({
    ".py",
    ".ps1",
    ".psm1",
    ".bat",
    ".cmd",
    ".sh",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".md",
    ".vbs",
})

CONFLICT_CONFIG_NAMES: frozenset[str] = frozenset({
    "claude.md",
    "gemini.md",
    "codex.md",
    "cursor.md",
    "agents.md",
    "vault.md",
    "hooks.json",
    "settings.json",
    ".mcp.json",
})

FORBIDDEN_BINARY_KEYSTORE_EXTS: tuple[str, ...] = (".p12", ".pfx", ".jks", ".keystore")
FORBIDDEN_SECRET_EXTS: tuple[str, ...] = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")
FORBIDDEN_SECRET_EXACT: frozenset[str] = frozenset({
    ".env",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "secrets.toml",
    "credentials.json",
    "grok.local.json",
    "auth.local.json",
    "vault-profile.local.json",
})
SAFE_EXAMPLE_SUFFIXES: tuple[str, ...] = (".example", ".sample", ".template", ".dist", ".schema")

PROD_RISK_KEYWORDS: tuple[str, ...] = (
    "schtasks",
    "register-scheduledtask",
    "unregister-scheduledtask",
    "robocopy",
    "rclone",
    "rsync",
    "restic",
    "kopia",
    "syncthing",
    "crontab",
    "systemctl",
    "launchctl",
)

# Built cleanly with split prefix strings so Layer-2 release scanners never self-trigger.
_SECRET_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ANTHROPIC_KEY", re.compile(r"\b" + "sk" + r"-ant-(?:api\d+-)?[A-Za-z0-9_-]{20,}\b")),
    ("OPENROUTER_KEY", re.compile(r"\b" + "sk" + r"-or-v1-[A-Za-z0-9]{32,}\b")),
    ("OPENAI_KEY", re.compile(r"\b" + "sk" + r"-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}\b")),
    ("OPENAI_LEGACY_KEY", re.compile(r"\b" + "sk" + r"-[A-Za-z0-9]{44,}\b")),
    ("XAI_KEY", re.compile(r"\b" + "xai" + r"-[A-Za-z0-9_-]{20,}\b")),
    ("GOOGLE_KEY", re.compile(r"\b" + "AI" + r"zaSy[A-Za-z0-9_-]{28,}\b")),
    ("GROQ_KEY", re.compile(r"\b" + "gsk" + r"_[A-Za-z0-9]{24,}\b")),
    ("HF_TOKEN", re.compile(r"\b" + "hf" + r"_[A-Za-z0-9]{28,}\b")),
    ("GITHUB_PAT", re.compile(r"\b(?:" + "gh" + r"[pousr]_|" + "github_" + r"pat_)[A-Za-z0-9_]{24,}\b")),
    ("DISCORD_TOKEN", re.compile(r"\b[MN][A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b")),
    ("SLACK_TOKEN", re.compile(r"\b" + "xox" + r"[baprs]-[0-9A-Za-z-]{16,}\b")),
    ("STRIPE_LIVE_KEY", re.compile(r"\b(?:" + "sk" + r"|" + "rk" + r")_live_[A-Za-z0-9]{20,}\b")),
    ("AWS_KEY", re.compile(r"\b(?:" + "AK" + r"IA|" + "AS" + r"IA)[0-9A-Z]{16}\b")),
    ("PRIVATE_KEY", re.compile("-----BEGIN [A-Z ]*PRIVATE " + "KEY-----")),
    (
        "DB_URL_PASSWORD",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|amqp)://"
            r"[^:\s/\"'`<>]+:[^@\s\"'`<>]{8,}@[^\s\"'`<>]+"
        ),
    ),
)

_PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "example",
    "placeholder",
    "your_",
    "your-",
    "redacted",
    "changeme",
    "dummy",
    "xxxx",
    "<user>",
    "<username>",
)

_HARDCODED_WIN_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_:\\])[A-Za-z]:(?:\\+|/)[A-Za-z0-9._\-\uAC00-\uD7A3][^\r\n\"'`<>|;,\)\]]*",
)
_HARDCODED_UNC_PATH_RE = re.compile(
    r"(?:^|[\s\"'=(])((?:\\\\){1,2}[A-Za-z0-9._-]+(?:\\+)[A-Za-z0-9._$\uAC00-\uD7A3-]+(?:\\+[^\s\"'`<>|;,\)\]]*)?)"
)
_HARDCODED_POSIX_PATH_RE = re.compile(
    r"(?<!://)(?:/Users/|/home/|/mnt/[A-Za-z0-9._-]+/|/Volumes/|/volume\d+/|/opt/|/srv/|/root/|/var/backups/)[A-Za-z0-9._\-\uAC00-\uD7A3][^\s\"'`<>|;,\)\]]*"
)
_SAFE_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sanitize_slug(raw: str, fallback: str) -> str:
    cleaned = _SAFE_SLUG_RE.sub("-", (raw or "").strip().lower()).strip("-_")
    return cleaned or fallback


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    isj = getattr(os.path, "isjunction", None)
    if callable(isj):
        try:
            return bool(isj(path))
        except OSError:
            return False
    return False


def _is_explicit_example_filename(low: str) -> bool:
    if low.endswith(FORBIDDEN_BINARY_KEYSTORE_EXTS):
        return False
    if low.endswith(SAFE_EXAMPLE_SUFFIXES):
        return True
    for sfx in SAFE_EXAMPLE_SUFFIXES:
        if low.endswith(sfx + ".json") or low.endswith(sfx + ".yaml") or low.endswith(sfx + ".yml") or low.endswith(sfx + ".toml"):
            return True
    return False


def _is_secret_filename(name: str) -> bool:
    low = name.lower()
    if low.endswith("variable.api.md"):
        return True
    if low.endswith(FORBIDDEN_BINARY_KEYSTORE_EXTS):
        return True
    if _is_explicit_example_filename(low):
        return False
    if low == ".env" or (low.startswith(".env.") and not low.endswith(".md")):
        return True
    if low in FORBIDDEN_SECRET_EXACT:
        return True
    if low.endswith(FORBIDDEN_SECRET_EXTS) and low not in {"cacert.pem", "ca-bundle.pem", "roots.pem"}:
        return True
    return False


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _is_utf16_bom(raw: bytes) -> bool:
    return raw.startswith((b"\xff\xfe", b"\xfe\xff"))


def _is_binary_bytes(raw: bytes) -> bool:
    if _is_utf16_bom(raw):
        return False
    return b"\x00" in raw[:8192]


def _decode_text_bytes(raw: bytes) -> tuple[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace"), "utf-8-bom"
    if _is_utf16_bom(raw):
        return raw.decode("utf-16", errors="replace"), "utf-16"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        try:
            return raw.decode("cp949"), "cp949"
        except UnicodeDecodeError:
            return raw.decode("utf-8", errors="replace"), "mixed-lossy"


def _is_placeholder(val: str) -> bool:
    low = val.lower()
    if any(m in low for m in _PLACEHOLDER_MARKERS):
        return True
    if "${" in val or "{{" in val or "<" in val:
        return True
    return False


def _mask_token(val: str, rule: str) -> str:
    if rule == "PRIVATE_KEY":
        return "<REDACTED:PRIVATE_KEY>"
    return f"<REDACTED:{rule}:{val[:5]}...len={len(val)}>"


def _extract_hardcoded_paths(text: str) -> list[str]:
    hits: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        scan_line = re.sub(r"https?://\S+", " ", line) if ("http://" in line or "https://" in line) else line
        for rx, grp in ((_HARDCODED_WIN_PATH_RE, 0), (_HARDCODED_UNC_PATH_RE, 1), (_HARDCODED_POSIX_PATH_RE, 0)):
            for m in rx.finditer(scan_line):
                cand = m.group(grp).strip().rstrip(".,;:")
                # Trim trailing prose after double spaces while keeping single-space Windows folder names like "Program Files"
                cand = re.split(r"\s{2,}", cand)[0].strip()
                low = cand.lower()
                if any(
                    ph in low
                    for ph in (
                        "<user>",
                        "<username>",
                        "<your_",
                        "\\users\\example\\",
                        "/users/example/",
                        "/home/example/",
                        "example.com",
                        "placeholder",
                        "%userprofile%",
                        "%username%",
                    )
                ):
                    continue
                if cand and cand not in seen:
                    seen.add(cand)
                    hits.append(cand)
                if len(hits) >= 40:
                    return hits
    return hits


def _scan_secrets_masked(text: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if len(line) < 12:
            continue
        for rule, rx in _SECRET_RULES:
            for m in rx.finditer(line):
                raw_val = m.group(0)
                if rule != "PRIVATE_KEY" and _is_placeholder(raw_val):
                    continue
                findings.append({
                    "rule": rule,
                    "line": line_no,
                    "masked": _mask_token(raw_val, rule),
                })
                if len(findings) >= 20:
                    return findings
    return findings


def _detect_prod_risks(text: str) -> list[str]:
    low = text.lower()
    return [kw for kw in PROD_RISK_KEYWORDS if kw in low]


def _paths_overlap(a: Path, b: Path) -> bool:
    ra, rb = a.resolve(), b.resolve()
    try:
        ra.relative_to(rb)
        return True
    except ValueError:
        pass
    try:
        rb.relative_to(ra)
        return True
    except ValueError:
        return False


def _inspect_single_file(fpath: Path, root: Path) -> dict[str, Any]:
    rel = fpath.relative_to(root).as_posix()
    ext = fpath.suffix.lower()
    is_secret_file = _is_secret_filename(fpath.name)
    try:
        size = fpath.stat().st_size
        sha_orig = _sha256_file(fpath)
    except OSError as exc:
        return {
            "rel_path": rel,
            "origin_abs_path": str(fpath.resolve()),
            "ext": ext,
            "size_bytes": 0,
            "sha256_origin": "",
            "encoding": "unreadable",
            "read_error": str(exc),
            "is_conflict_config": fpath.name.lower() in CONFLICT_CONFIG_NAMES,
            "secret_file_excluded": is_secret_file,
            "oversized_unscanned": False,
            "hardcoded_paths": [],
            "secret_findings": [],
            "prod_risk_keywords": [],
        }
    oversized = size > MAX_SCAN_BYTES
    rec: dict[str, Any] = {
        "rel_path": rel,
        "origin_abs_path": str(fpath.resolve()),
        "ext": ext,
        "size_bytes": size,
        "sha256_origin": sha_orig,
        "encoding": "binary",
        "is_conflict_config": fpath.name.lower() in CONFLICT_CONFIG_NAMES,
        "secret_file_excluded": is_secret_file,
        "oversized_unscanned": oversized,
        "hardcoded_paths": [],
        "secret_findings": (
            [{"rule": "SECRET_FILE", "line": 0, "masked": f"<EXCLUDED_SECRET_FILE:{fpath.name}>"}]
            if is_secret_file
            else []
        ),
        "prod_risk_keywords": [],
    }
    if is_secret_file or size == 0 or oversized:
        return rec
    try:
        raw = fpath.read_bytes()
    except OSError:
        return rec
    if _is_binary_bytes(raw):
        return rec
    text, enc = _decode_text_bytes(raw)
    rec["encoding"] = enc
    rec["hardcoded_paths"] = _extract_hardcoded_paths(text)
    rec["secret_findings"] = _scan_secrets_masked(text)
    rec["prod_risk_keywords"] = _detect_prod_risks(text)
    return rec


def discover_roots(
    roots: list[Path],
    *,
    vault_root: Path | None = None,
    max_files: int = 5000,
) -> dict[str, Any]:
    """100% Read-Only inventory of scattered external scripts/configs."""
    files: list[dict[str, Any]] = []
    skipped_roots: list[str] = []
    ext_counts: dict[str, int] = {}
    truncated = False

    for raw_root in roots:
        if len(files) >= max_files:
            truncated = True
            break
        root = raw_root.resolve()
        if not root.is_dir():
            skipped_roots.append(f"missing:{root}")
            continue
        if vault_root is not None and _paths_overlap(root, vault_root):
            skipped_roots.append(f"overlaps_vault:{root}")
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if len(files) >= max_files:
                truncated = True
                break
            cur = Path(dirpath)
            pruned: list[str] = []
            for d in sorted(dirnames):
                cand = cur / d
                if d in SKIP_DIR_NAMES or _is_link_or_junction(cand):
                    continue
                if vault_root is not None and _paths_overlap(cand, vault_root):
                    continue
                pruned.append(d)
            dirnames[:] = pruned

            for fname in sorted(filenames):
                if len(files) >= max_files:
                    truncated = True
                    break
                fpath = cur / fname
                if _is_link_or_junction(fpath) or not fpath.is_file():
                    continue
                ext = fpath.suffix.lower()
                if (
                    ext not in CODE_EXTS
                    and fname.lower() not in CONFLICT_CONFIG_NAMES
                    and not _is_secret_filename(fname)
                    and not _is_explicit_example_filename(fname.lower())
                ):
                    continue
                rec = _inspect_single_file(fpath, root)
                rec["source_root"] = str(root)
                files.append(rec)
                ext_counts[ext or "<none>"] = ext_counts.get(ext or "<none>", 0) + 1

    hardcoded_files = [f for f in files if f["hardcoded_paths"]]
    secret_files = [f for f in files if f["secret_findings"] or f["secret_file_excluded"]]
    conflict_files = [f for f in files if f["is_conflict_config"]]
    prod_risk_files = [f for f in files if f["prod_risk_keywords"]]
    oversized_files = [f for f in files if f["oversized_unscanned"]]

    return {
        "schema_version": "1.1.0",
        "engine_version": ENGINE_VERSION,
        "action": "discover",
        "read_only": True,
        "truncated": truncated,
        "generated_at": _utc_iso(),
        "scanned_roots": [str(r.resolve()) for r in roots],
        "skipped_roots": skipped_roots,
        "summary": {
            "total_files": len(files),
            "by_extension": ext_counts,
            "files_with_hardcoded_paths": len(hardcoded_files),
            "files_with_secrets": len(secret_files),
            "conflicting_ai_configs": len(conflict_files),
            "high_risk_prod_files": len(prod_risk_files),
            "oversized_unscanned_files": len(oversized_files),
        },
        "files": files,
    }


def render_discovery_markdown(report: dict[str, Any]) -> str:
    """Render an H3+ compliant Markdown handoff report (strictly masked secrets)."""
    s = report["summary"]
    lines = [
        "### Read-Only External System Discovery Report",
        "",
        f"- **Generated (UTC)**: `{report['generated_at']}`",
        "- **Mode**: `read_only=true` (zero source files modified or moved)",
        f"- **Scanned Roots**: {len(report['scanned_roots'])}",
        f"- **Total Relevant Files**: `{s['total_files']}` (truncated=`{report.get('truncated', False)}`)",
        f"- **Files with Hardcoded Absolute Paths**: `{s['files_with_hardcoded_paths']}`",
        f"- **Files with Masked Secret Findings / Secret Files**: `{s['files_with_secrets']}`",
        f"- **Conflicting AI Config Files**: `{s['conflicting_ai_configs']}`",
        f"- **High-Risk Production (Backup/Sync/Scheduler) Files**: `{s['high_risk_prod_files']}`",
        f"- **Oversized Unscanned Files (>2 MiB)**: `{s['oversized_unscanned_files']}`",
        "",
        "#### Recommended Next Steps (Copy-First Shadow Centralization)",
        "",
        "1. Do **NOT** move or delete original files yet.",
        "2. Assign each subsystem to its maintainer zone (`zone-a`, `zone-b`, `zone-c`) and device (`main-pc`, `nas`, `cloud`).",
        "3. Run `scripts/shadow_centralize.py stage --source <dir> --vault <vault> --zone <zone> --dry-run` first, then `--apply`.",
        "4. Fix hardcoded paths to use `folder-resolver.py` / `vault-profile.json`, externalize secrets to `.env`, and run `verify-cutover`.",
        "",
    ]
    flagged = [
        f
        for f in report["files"]
        if f["hardcoded_paths"]
        or f["secret_findings"]
        or f["secret_file_excluded"]
        or f["is_conflict_config"]
        or f["prod_risk_keywords"]
        or f["oversized_unscanned"]
    ]
    if flagged:
        lines.append("#### Flagged Files Requiring Review")
        lines.append("")
        lines.append("| File | Hardcoded Paths | Secrets (Masked) | Conflict Config | Prod Risk |")
        lines.append("|:---|:---:|:---:|:---:|:---|")
        for f in flagged[:100]:
            risks = ", ".join(f["prod_risk_keywords"][:4]) if f["prod_risk_keywords"] else "-"
            if f["secret_file_excluded"]:
                risks = f"SECRET_FILE_EXCLUDED; {risks}" if risks != "-" else "SECRET_FILE_EXCLUDED"
            if f["oversized_unscanned"]:
                risks = f"OVERSIZED; {risks}" if risks != "-" else "OVERSIZED"
            lines.append(
                f"| `{f['rel_path']}` | {len(f['hardcoded_paths'])} | {len(f['secret_findings'])} "
                f"| {'YES' if f['is_conflict_config'] else 'no'} | {risks} |"
            )
    return "\n".join(lines) + "\n"


def _build_paired_skill_markdown(
    *,
    zone_id: str,
    device_id: str,
    staged_rel_dir: str,
    manifest_entries: list[dict[str, Any]],
    excluded_secret_files: list[str],
) -> str:
    """Generate an H3+ compliant paired Skill Card for a newly staged contributor zone."""
    hc_count = sum(1 for e in manifest_entries if e["hardcoded_paths"])
    sec_count = sum(1 for e in manifest_entries if e["secret_findings"])
    fid = hashlib.sha256(f"shadow-skill:{device_id}:{zone_id}".encode("utf-8")).hexdigest()[:10]
    lines = [
        "---",
        f'title: "Zone Skill Card: {zone_id} ({device_id})"',
        f'file_id: "{fid}"',
        'type: "cskill"',
        'lang: "en"',
        f'zone_id: "{zone_id}"',
        f'device_id: "{device_id}"',
        "---",
        f"### Zone Skill Card: `{zone_id}` (Device: `{device_id}`)",
        "",
        "#### 1. Plain-Language Purpose & Ownership",
        "",
        f"- **Contributor / Maintainer Zone**: `{zone_id}` (do not overwrite files owned by other zones without handoff).",
        f"- **Device Scope**: `{device_id}` (centralize per device first; share only sanitized skill docs across devices).",
        f"- **Copy-First Shadow Staging Path**: `{staged_rel_dir}` (original source stays untouched until cutover passes).",
        f"- **Staged File Count**: `{len(manifest_entries)}` (`hardcoded_path_files={hc_count}`, `secret_flagged_files={sec_count}`, `excluded_secret_files={len(excluded_secret_files)}`).",
        "",
        "#### 2. Staged Inventory & Migration Checklist",
        "",
        "- [ ] Replace all hardcoded absolute paths with `folder-resolver.py` or `vault-profile.json` domain keys.",
        "- [ ] Externalize any detected API keys/tokens into gitignored `.env` or environment variables.",
        "- [ ] Resolve or merge any conflicting AI config files (`CLAUDE.md`, `AGENTS.md`, `hooks.json`).",
        "- [ ] Run `scripts/shadow_centralize.py verify-cutover` until `exit 0`.",
        "- [ ] Archive a SHA-256 backup of the original folder before retiring it.",
        "",
        "#### 3. Failure History & Rollback",
        "",
        f"- **Original Source Reference**: recorded in `{staged_rel_dir}/shadow-manifest.json` (source SHA-256 verified immutable on copy).",
        "- **Rollback**: Because centralization is Copy-First, reverting simply means keeping the original production folder active and ignoring the shadow staging copy.",
        "",
    ]
    return "\n".join(lines)


def stage_shadow_copy(
    *,
    source_root: Path,
    vault_root: Path,
    zone_id: str,
    device_id: str,
    apply: bool,
) -> dict[str, Any]:
    """Copy-First Shadow Staging: copies safe code files into 911.test/shadow-staging/ without touching originals."""
    source_root = source_root.resolve()
    vault_root = vault_root.resolve()
    if not source_root.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source_root}")
    if not vault_root.is_dir():
        raise FileNotFoundError(f"Vault directory does not exist: {vault_root}")
    if _paths_overlap(source_root, vault_root):
        raise ValueError("Source directory must not overlap target vault directory (prevents recursive self-copy).")

    z_slug = _sanitize_slug(zone_id, "zone-default")
    d_slug = _sanitize_slug(device_id, "main-pc")
    discovery = discover_roots([source_root], vault_root=vault_root)
    staged_rel_dir = f"{STAGING_REL}/{d_slug}/{z_slug}"
    staged_abs_dir = vault_root / staged_rel_dir
    skill_rel = f"{SKILL_CSKILL_REL}/,.cskill.zone.{d_slug}.{z_slug}.md"
    skill_abs = vault_root / skill_rel

    entries: list[dict[str, Any]] = []
    excluded_secret_files: list[str] = []
    excluded_oversized_files: list[str] = []
    for rec in discovery["files"]:
        rel = rec["rel_path"]
        if rec["secret_file_excluded"]:
            excluded_secret_files.append(rel)
            continue
        if rec["oversized_unscanned"]:
            excluded_oversized_files.append(rel)
            continue
        dst_rel = f"{staged_rel_dir}/files/{rel}"
        entries.append({
            "rel_path": rel,
            "staged_rel_path": dst_rel,
            "origin_abs_path": rec["origin_abs_path"],
            "sha256_origin": rec["sha256_origin"],
            "encoding": rec["encoding"],
            "is_conflict_config": rec["is_conflict_config"],
            "hardcoded_paths": rec["hardcoded_paths"],
            "secret_findings": rec["secret_findings"],
            "prod_risk_keywords": rec["prod_risk_keywords"],
            "status": "staged",
        })

    if not apply:
        return {
            "ok": True,
            "action": "stage_dry_run",
            "copy_only": True,
            "device_id": d_slug,
            "zone_id": z_slug,
            "staged_rel_dir": staged_rel_dir,
            "paired_skill_rel": skill_rel,
            "file_count": len(entries),
            "excluded_secret_files": excluded_secret_files,
            "excluded_oversized_files": excluded_oversized_files,
            "files_with_hardcoded_paths": sum(1 for e in entries if e["hardcoded_paths"]),
            "files_with_secrets": sum(1 for e in entries if e["secret_findings"]),
        }

    copied = 0
    for entry in entries:
        src = Path(entry["origin_abs_path"])
        dst = (vault_root / entry["staged_rel_path"]).resolve()
        if not dst.is_relative_to((staged_abs_dir / "files").resolve()):
            raise ValueError(f"Unsafe staged path rejected: {entry['staged_rel_path']}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        raw = src.read_bytes()
        dst.write_bytes(raw)
        if _sha256_file(src) != entry["sha256_origin"] or _sha256_file(dst) != entry["sha256_origin"]:
            raise RuntimeError(f"Copy integrity mismatch for {src}")
        copied += 1

    # Preserve existing user whitelist & backup receipt on re-staging
    manifest_path = staged_abs_dir / "shadow-manifest.json"
    prev_whitelist: list[str] = []
    prev_backup = ""
    if manifest_path.is_file():
        try:
            prev = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            if isinstance(prev, dict):
                prev_whitelist = [str(x) for x in (prev.get("whitelisted_paths") or [])]
                prev_backup = str(prev.get("backup_receipt_path") or "")
        except (OSError, json.JSONDecodeError):
            pass

    manifest = {
        "schema_version": "1.1.0",
        "engine_version": ENGINE_VERSION,
        "copy_only": True,
        "created_at": _utc_iso(),
        "device_id": d_slug,
        "zone_id": z_slug,
        "source_root": str(source_root),
        "staged_rel_dir": staged_rel_dir,
        "paired_skill_rel": skill_rel,
        "whitelisted_paths": prev_whitelist,
        "backup_receipt_path": prev_backup,
        "excluded_secret_files": excluded_secret_files,
        "excluded_oversized_files": excluded_oversized_files,
        "entries": entries,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    skill_created = False
    if not skill_abs.is_file():
        skill_abs.parent.mkdir(parents=True, exist_ok=True)
        skill_md = _build_paired_skill_markdown(
            zone_id=z_slug,
            device_id=d_slug,
            staged_rel_dir=staged_rel_dir,
            manifest_entries=entries,
            excluded_secret_files=excluded_secret_files,
        )
        skill_abs.write_text(skill_md, encoding="utf-8", newline="\n")
        skill_created = True

    return {
        "ok": True,
        "action": "stage_apply",
        "copy_only": True,
        "source_untouched_verified": True,
        "device_id": d_slug,
        "zone_id": z_slug,
        "staged_rel_dir": staged_rel_dir,
        "manifest_path": str(manifest_path),
        "paired_skill_rel": skill_rel,
        "paired_skill_created": skill_created,
        "copied_files": copied,
        "excluded_secret_files": excluded_secret_files,
        "excluded_oversized_files": excluded_oversized_files,
        "files_with_hardcoded_paths": sum(1 for e in entries if e["hardcoded_paths"]),
        "files_with_secrets": sum(1 for e in entries if e["secret_findings"]),
    }


def verify_cutover(
    *,
    vault_root: Path | None = None,
    zone_id: str = "",
    device_id: str = "main-pc",
    staging_dir: Path | None = None,
    require_backup: bool = False,
    backup_path: str = "",
) -> dict[str, Any]:
    """Deterministic cutover readiness gate checking manifest, all disk files under files/, secrets, paths, syntax, symlinks, conflicts, skill, and backup."""
    if staging_dir is not None:
        staged_abs_dir = staging_dir.resolve()
        manifest_path = staged_abs_dir / "shadow-manifest.json"
        if not manifest_path.is_file():
            return {
                "ok": False,
                "ready_for_cutover": False,
                "blockers": [f"shadow-manifest.json missing: {manifest_path}"],
            }
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            if not isinstance(manifest, dict):
                raise ValueError("manifest root must be JSON object")
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "ok": False,
                "ready_for_cutover": False,
                "blockers": [f"Invalid shadow-manifest.json: {exc}"],
            }
        d_slug = _sanitize_slug(str(manifest.get("device_id") or device_id), "main-pc")
        z_slug = _sanitize_slug(str(manifest.get("zone_id") or zone_id), "zone-default")
        staged_rel_dir = str(manifest.get("staged_rel_dir") or f"{STAGING_REL}/{d_slug}/{z_slug}")
        if vault_root is None:
            depth = len(Path(staged_rel_dir).parts)
            vault_root = staged_abs_dir.parents[depth - 1].resolve() if depth > 0 and len(staged_abs_dir.parents) >= depth else staged_abs_dir.parent.resolve()
        else:
            vault_root = vault_root.resolve()
    else:
        if vault_root is None:
            return {"ok": False, "ready_for_cutover": False, "blockers": ["Either --staging or (--vault and --zone) is required."]}
        vault_root = vault_root.resolve()
        z_slug = _sanitize_slug(zone_id, "zone-default")
        d_slug = _sanitize_slug(device_id, "main-pc")
        staged_rel_dir = f"{STAGING_REL}/{d_slug}/{z_slug}"
        staged_abs_dir = (vault_root / staged_rel_dir).resolve()
        manifest_path = staged_abs_dir / "shadow-manifest.json"
        if not manifest_path.is_file():
            return {
                "ok": False,
                "ready_for_cutover": False,
                "blockers": [f"shadow-manifest.json missing: {manifest_path}"],
            }
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            if not isinstance(manifest, dict):
                raise ValueError("manifest root must be JSON object")
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "ok": False,
                "ready_for_cutover": False,
                "blockers": [f"Invalid shadow-manifest.json: {exc}"],
            }

    files_root = (staged_abs_dir / "files").resolve()
    blockers: list[str] = []

    whitelist = {str(x).lower() for x in (manifest.get("whitelisted_paths") or [])}
    entries = manifest.get("entries") or []
    if not entries:
        blockers.append("Manifest has 0 staged entries; nothing verified for cutover.")

    missing_files = 0
    hardcoded_remaining: list[dict[str, Any]] = []
    secrets_remaining: list[dict[str, Any]] = []
    syntax_errors: list[str] = []
    conflict_configs_remaining: list[str] = []
    sync_conflicts_remaining: list[str] = []
    symlinks_remaining: list[str] = []
    source_drifted: list[str] = []
    scanned_paths: set[Path] = set()

    def _scan_staged_file(fpath: Path, label: str) -> None:
        if fpath in scanned_paths:
            return
        scanned_paths.add(fpath)
        if ".sync-conflict-" in fpath.name.lower():
            sync_conflicts_remaining.append(label)
        if _is_secret_filename(fpath.name):
            secrets_remaining.append({"file": label, "findings": [{"rule": "SECRET_FILE", "line": 0, "masked": f"<SECRET_FILE:{fpath.name}>"}]})
            return
        if fpath.name.lower() in CONFLICT_CONFIG_NAMES:
            conflict_configs_remaining.append(label)
        try:
            size = fpath.stat().st_size
            if size > MAX_SCAN_BYTES:
                blockers.append(f"Oversized unscanned file (>2 MiB) inside staging: {label}")
                return
            raw = fpath.read_bytes()
        except OSError as exc:
            blockers.append(f"Unreadable staged file ({exc}): {label}")
            return
        if _is_binary_bytes(raw):
            return
        text, _enc = _decode_text_bytes(raw)
        hc = [p for p in _extract_hardcoded_paths(text) if p.lower() not in whitelist]
        if hc:
            hardcoded_remaining.append({"file": label, "paths": hc[:5]})
        secs = _scan_secrets_masked(text)
        if secs:
            secrets_remaining.append({"file": label, "findings": secs[:5]})

        ext = fpath.suffix.lower()
        if ext == ".py":
            try:
                ast.parse(text, filename=fpath.name)
            except SyntaxError as exc:
                syntax_errors.append(f"{label}:L{exc.lineno}: {exc.msg}")
        elif ext == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                syntax_errors.append(f"{label}:L{exc.lineno}: {exc.msg}")

    for entry in entries:
        rel_staged = str(entry.get("staged_rel_path") or "")
        raw_fp = vault_root / rel_staged
        if _is_link_or_junction(raw_fp):
            symlinks_remaining.append(rel_staged)
            continue
        fpath = raw_fp.resolve()
        if not fpath.is_relative_to(files_root):
            blockers.append(f"Path traversal blocked in manifest entry: {rel_staged}")
            continue
        if not fpath.is_file():
            missing_files += 1
            blockers.append(f"Missing staged file: {rel_staged}")
            continue
        _scan_staged_file(fpath, rel_staged)

        origin_raw = str(entry.get("origin_abs_path") or "")
        origin_sha = str(entry.get("sha256_origin") or "")
        if origin_raw and origin_sha:
            op = Path(origin_raw)
            if op.is_file():
                try:
                    if _sha256_file(op) != origin_sha:
                        source_drifted.append(str(entry.get("rel_path") or rel_staged))
                except OSError:
                    pass

    # Also scan any untracked files AND detect symlinks/junctions inside shadow-staging/<dev>/<zone>/files/
    if files_root.is_dir():
        for dirpath, dirnames, filenames in os.walk(files_root, followlinks=False):
            kept_dirs: list[str] = []
            for d in sorted(dirnames):
                if d in SKIP_DIR_NAMES:
                    continue
                dp = Path(dirpath) / d
                if _is_link_or_junction(dp):
                    symlinks_remaining.append(dp.relative_to(vault_root).as_posix())
                    continue
                kept_dirs.append(d)
            dirnames[:] = kept_dirs
            for fname in sorted(filenames):
                raw_fp = Path(dirpath) / fname
                if _is_link_or_junction(raw_fp):
                    symlinks_remaining.append(raw_fp.relative_to(vault_root).as_posix())
                    continue
                fp = raw_fp.resolve()
                if not fp.is_relative_to(files_root):
                    symlinks_remaining.append(raw_fp.relative_to(vault_root).as_posix())
                    continue
                if fp.is_file():
                    rel_lbl = fp.relative_to(vault_root).as_posix()
                    _scan_staged_file(fp, rel_lbl)

    if hardcoded_remaining:
        blockers.append(f"{len(hardcoded_remaining)} file(s) still contain unresolved hardcoded absolute paths.")
    if secrets_remaining:
        blockers.append(f"{len(secrets_remaining)} file(s) still contain plaintext secrets or secret files.")
    if syntax_errors:
        blockers.append(f"{len(syntax_errors)} file(s) failed syntax verification.")
    if conflict_configs_remaining:
        blockers.append(f"{len(conflict_configs_remaining)} conflicting AI config file(s) must be merged into VAULT.md/921.skill first.")
    if sync_conflicts_remaining:
        blockers.append(f"{len(sync_conflicts_remaining)} sync-conflict file(s) must be resolved before cutover.")
    if symlinks_remaining:
        blockers.append(f"{len(symlinks_remaining)} symlink/junction entry(ies) blocked inside shadow staging.")
    if source_drifted:
        blockers.append(f"{len(source_drifted)} original source file(s) changed since staging (re-stage before retiring).")

    skill_rel = str(manifest.get("paired_skill_rel") or "")
    skill_root = (vault_root / SKILL_CSKILL_REL).resolve()
    skill_path = (vault_root / skill_rel).resolve() if skill_rel else None
    skill_ok = bool(skill_path and skill_path.is_relative_to(skill_root) and skill_path.is_file())
    if not skill_ok:
        blockers.append(f"Paired skill documentation missing or outside {SKILL_CSKILL_REL}: {skill_rel}")

    backup_raw = (backup_path or str(manifest.get("backup_receipt_path") or "")).strip()
    backup_ok = True
    if require_backup:
        bp_raw = Path(backup_raw) if backup_raw else None
        source_raw = str(manifest.get("source_root") or "").strip()
        src_root_p = Path(source_raw).resolve() if source_raw else None
        if not bp_raw or _is_link_or_junction(bp_raw) or not bp_raw.is_file():
            backup_ok = False
            blockers.append("Original backup receipt missing or invalid (pass --require-backup <archive> or set backup_receipt_path to a non-empty file outside staging/source).")
        else:
            bp_res = bp_raw.resolve()
            if bp_res.stat().st_size <= 0:
                backup_ok = False
                blockers.append(f"Original backup receipt is empty (0 bytes): {bp_res}")
            elif _paths_overlap(bp_res, staged_abs_dir):
                backup_ok = False
                blockers.append(f"Self-referential backup inside shadow-staging rejected: {bp_res}")
            elif src_root_p is not None and _paths_overlap(bp_res, src_root_p):
                backup_ok = False
                blockers.append(f"Backup inside original source folder (about to be retired) rejected: {bp_res}")

    ready = len(blockers) == 0
    return {
        "ok": ready,
        "ready_for_cutover": ready,
        "device_id": d_slug,
        "zone_id": z_slug,
        "checked_files": len(scanned_paths),
        "missing_files": missing_files,
        "hardcoded_remaining": hardcoded_remaining,
        "secrets_remaining": secrets_remaining,
        "syntax_errors": syntax_errors,
        "conflict_configs_remaining": conflict_configs_remaining,
        "sync_conflicts_remaining": sync_conflicts_remaining,
        "symlinks_remaining": symlinks_remaining,
        "source_drifted": source_drifted,
        "paired_skill_ok": skill_ok,
        "backup_receipt_ok": backup_ok,
        "blockers": blockers,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Read-Only External Discovery & Copy-First Shadow Centralization Engine (v3.2.0)."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    p_disc = sub.add_parser("discover", help="100% read-only audit of scattered external folders.")
    p_disc.add_argument("--roots", "--source", dest="roots", nargs="+", required=True, help="One or more external folders to inspect read-only.")
    p_disc.add_argument("--vault", default="", help="Optional vault root to exclude from scanning.")
    p_disc.add_argument("--out-json", default="", help="Optional path to write JSON discovery report.")
    p_disc.add_argument("--out-md", default="", help="Optional path to write H3+ Markdown discovery report.")
    p_disc.add_argument("--json", action="store_true", help="Emit JSON summary to stdout.")

    p_stage = sub.add_parser("stage", help="Copy-First shadow staging into vault 911.test/shadow-staging/ (never moves originals).")
    p_stage.add_argument("--source", required=True, help="External source directory to copy from (remains untouched).")
    p_stage.add_argument("--vault", required=True, help="Target Obsidian vault root.")
    p_stage.add_argument("--zone", "--name", dest="zone", required=True, help="Contributor/subsystem zone ID (e.g. zone-a, backup, legacy-scripts).")
    p_stage.add_argument("--device", default="main-pc", help="Device ID (e.g. main-pc, nas, cloud, laptop).")
    p_stage.add_argument("--dry-run", action="store_true", help="Preview copy plan without writing (default).")
    p_stage.add_argument("--apply", action="store_true", help="Execute verified Copy-First shadow copy + draft skill card.")
    p_stage.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_ver = sub.add_parser("verify-cutover", help="Verify staged copy is clean and ready before retiring original.")
    p_ver.add_argument("--staging", default="", help="Direct path to shadow-staging/<device>/<zone> directory (alternative to --vault + --zone).")
    p_ver.add_argument("--vault", default="", help="Target Obsidian vault root (when not using --staging).")
    p_ver.add_argument("--zone", "--name", dest="zone", default="", help="Contributor/subsystem zone ID (when not using --staging).")
    p_ver.add_argument("--device", default="main-pc", help="Device ID.")
    p_ver.add_argument(
        "--require-backup",
        nargs="?",
        const="__MANIFEST__",
        default="",
        help="Require non-empty backup archive outside staging/source (optionally pass the backup file path directly).",
    )
    p_ver.add_argument("--json", action="store_true", help="Emit JSON output.")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)

    if args.cmd == "discover":
        vroot = Path(args.vault).resolve() if args.vault else None
        report = discover_roots([Path(r) for r in args.roots], vault_root=vroot)
        if args.out_json:
            op = Path(args.out_json).resolve()
            op.parent.mkdir(parents=True, exist_ok=True)
            op.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if args.out_md:
            om = Path(args.out_md).resolve()
            om.parent.mkdir(parents=True, exist_ok=True)
            om.write_text(render_discovery_markdown(report), encoding="utf-8", newline="\n")
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(render_discovery_markdown(report))
        return 0

    if args.cmd == "stage":
        apply_flag = bool(args.apply) and not bool(args.dry_run)
        try:
            res = stage_shadow_copy(
                source_root=Path(args.source),
                vault_root=Path(args.vault),
                zone_id=args.zone,
                device_id=args.device,
                apply=apply_flag,
            )
        except (FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
            print(f"[ERROR] stage failed: {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(
                f"[OK] {res['action']} (copy_only=True) | device={res['device_id']} zone={res['zone_id']} "
                f"| staged={res['staged_rel_dir']} | skill={res['paired_skill_rel']}"
            )
        return 0

    if args.cmd == "verify-cutover":
        req_bak = bool(args.require_backup)
        bak_path = "" if args.require_backup in ("", "__MANIFEST__") else str(args.require_backup)
        if not args.staging and (not args.vault or not args.zone):
            print("[ERROR] verify-cutover requires either --staging <dir> or both --vault <dir> and --zone <id>.", file=sys.stderr)
            return 2
        res = verify_cutover(
            vault_root=Path(args.vault) if args.vault else None,
            zone_id=args.zone,
            device_id=args.device,
            staging_dir=Path(args.staging) if args.staging else None,
            require_backup=req_bak,
            backup_path=bak_path,
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            tag = "READY" if res["ready_for_cutover"] else "BLOCKED"
            print(f"[{tag}] verify-cutover device={res.get('device_id')} zone={res.get('zone_id')} checked={res.get('checked_files', 0)}")
            for b in res.get("blockers") or []:
                print(f"  - {b}")
        return 0 if res["ready_for_cutover"] else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
