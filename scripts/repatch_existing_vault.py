#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Obsidian LLM-Wiki OS — Non-Destructive Vault Repatch, Fresh Setup, Upgrade & Rollback Engine.

Pure Python 3.10+ standard library (Windows / macOS / Linux). Zero third-party dependencies.

Safety Guarantees:
  1. Defaults to `--dry-run` (zero disk mutations unless `--apply` or `--rollback <id>` is explicitly given).
  2. Never deletes, moves, or renames existing user folders or Markdown notes.
  3. Never overwrites existing `.obsidian/plugins/*/data.json` user settings.
  4. Non-destructively merges `.obsidian/community-plugins.json`, `.gitignore`, and `.agents/hooks.json`.
  5. Creates an atomic pre-operation snapshot before `--apply` (`919.logs/repatch-snapshots/<id>/`)
     so `--rollback <id>` restores every touched file byte-for-byte and removes only newly created files.
  6. In `--mode upgrade` (e.g. v2.0.x / v3.0.0 -> v3.1.0), refreshes managed kernel code & plugin bundles while
     strictly preserving user `vault-profile.json`, `data.json`, `941.raw/`, `942.wiki/`, and local models.
"""
from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import sys
from typing import Any

ENGINE_VERSION = "3.3.0"
SNAPSHOTS_REL = "900.maintenance/910.codey/919.logs/repatch-snapshots"
PROFILE_REL = "900.maintenance/910.codey/912.vein/912-008.json/vault-profile.json"
LOCAL_PROFILE_REL = "900.maintenance/910.codey/912.vein/912-008.json/vault-profile.local.json"
PROFILE_TEMPLATE_REL = "900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json"
STARTER_SKIP_PREFIXES: tuple[str, ...] = (
    "900.maintenance/910.codey/912.vein/912-002.rs/",
    "900.maintenance/910.codey/912.vein/912-003.go/",
    "900.maintenance/910.codey/912.vein/912-004.mjs/",
)
COMMUNITY_PLUGINS_REL = ".obsidian/community-plugins.json"
HOOKS_REL = ".agents/hooks.json"

GITIGNORE_BEGIN = "# >>> obsidian-llm-wiki-os managed block >>>"
GITIGNORE_END = "# <<< obsidian-llm-wiki-os managed block <<<"

OS_MANAGED_TOP_DIRS: frozenset[str] = frozenset({
    # v3.0.0 canonical top-level domains
    "000.Inbox",
    "100.Atlas",
    "200.Docket",
    "300.Field",
    "400.Archive",
    "500.Hub",
    # v2.0.x legacy top-level domains (preserved during v2 -> v3 upgrade)
    "000.inbox",
    "100.vault",
    "200.plan",
    "300.areas",
    "400.resource",
    "500.hub",
    # Kernel & repository system directories
    "900.maintenance",
    ".obsidian",
    ".agents",
    ".cursor",
    ".git",
    "scripts",
    "tests",
    "packages",
    "docs",
})
_OS_MANAGED_TOP_DIRS_LOWER: frozenset[str] = frozenset(d.lower() for d in OS_MANAGED_TOP_DIRS)

SKIP_SOURCE_DIR_NAMES: frozenset[str] = frozenset({
    ".git",
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "target",
    "node_modules",
    "repatch-snapshots",
})

SKIP_SOURCE_FILE_NAMES: frozenset[str] = frozenset({
    "desktop.ini",
    "thumbs.db",
    ".ds_store",
    ".env",
    ".env.local",
    "data.json",
})

SKIP_SOURCE_EXTS: frozenset[str] = frozenset({".pyc", ".pyo", ".pyd"})

MINIMAL_PLUGIN_IDS: tuple[str, ...] = (
    "empty-save-guard",
    "maintenance-filter",
    "safe-startup-mediator",
    "status-bar-collapse",
)

PLUGIN_CODE_FILES: tuple[str, ...] = (
    "manifest.json",
    "main.js",
    "styles.css",
    "data.example.json",
)

# Relative subtrees that hold managed kernel code safe to update during --mode upgrade
UPGRADE_MANAGED_SUBTREES: tuple[str, ...] = (
    "900.maintenance/910.codey/912.vein/912-001.py",
    "900.maintenance/910.codey/912.vein/912-002.rs",
    "900.maintenance/910.codey/912.vein/912-003.go",
    "900.maintenance/910.codey/912.vein/912-004.mjs",
    "900.maintenance/910.codey/913.shell",
    "900.maintenance/910.codey/915.code-harness",
    "900.maintenance/910.codey/916.tools/mobile-plugins",
)

UPGRADE_MANAGED_FILES: tuple[str, ...] = (
    PROFILE_TEMPLATE_REL,
    "900.maintenance/910.codey/912.vein/912-005.yaml/,.yaml.vault.agents-map.yaml",
    "packages/ai-stack/templates/gitleaks.vault-secrets-only.toml",
    "scripts/repatch_existing_vault.py",
    "scripts/shadow_centralize.py",
    "scripts/audit_public_release.py",
)

STARTER_SKILL_FILES: tuple[str, ...] = (
    "900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md",
    "900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.zero-ai-rag-and-gscan.md",
    "900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md",
    "900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.obsidian-plugins-and-css-suite.md",
    "900.maintenance/920.prompt/921.skill/921-500.utrskill/,.utrskill.vault-core-governance.md",
    "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md",
    "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.live-test-and-zero-pii-gate.md",
)

# Relative prefixes that MUST NEVER be overwritten once present in target during repatch/upgrade
USER_DATA_PROTECTED_PREFIXES: tuple[str, ...] = (
    "900.maintenance/940.llm-wiki/941.raw/",
    "900.maintenance/940.llm-wiki/942.wiki/",
    "900.maintenance/910.codey/911.test/shadow-staging/",
    "900.maintenance/910.codey/914.data/914-009.onnx/",
    "900.maintenance/910.codey/914.data/914-010.lance/",
    "900.maintenance/910.codey/914.data/onnx/",
    "900.maintenance/910.codey/914.data/lance/",
    "900.maintenance/910.codey/912.vein/912-011.npz/",
)

FRESH_TOP_SKELETON_DIRS: tuple[str, ...] = (
    "000.Inbox",
    "100.Atlas",
    "200.Docket",
    "300.Field",
    "400.Archive",
)

ROOT_CONSTITUTION_FILES: tuple[str, ...] = (
    "VAULT.md",
    "CLAUDE.md",
    "GEMINI.md",
    "CURSOR.md",
    "CODEX.md",
    "OPENCODE.md",
    "GROK.md",
)

CANONICAL_L1_AGENTS_FILES: tuple[str, ...] = (
    "000.Inbox/AGENTS.md",
    "100.Atlas/AGENTS.md",
    "200.Docket/AGENTS.md",
    "300.Field/AGENTS.md",
    "400.Archive/AGENTS.md",
    "400.Archive/480.Publish/AGENTS.md",
    "900.maintenance/AGENTS.md",
)

# Retired v2/v3.0 artifacts surfaced as non-destructive cleanup warnings during upgrade/repatch
RETIRED_UPGRADE_ARTIFACTS: tuple[tuple[str, str], ...] = (
    (
        "AGENTS.md",
        "Superseded by VAULT.md + 6 Tier-2 CLI overlays. Back up any custom instructions, then remove root AGENTS.md.",
    ),
    (
        ".agents/AGENTS.md",
        "Superseded by VAULT.md + 7 L1 */AGENTS.md. Migrate custom lines and remove .agents/AGENTS.md.",
    ),
    (
        "500.Hub/AGENTS.md",
        "500.Hub holds only 5 flat portal pages in v3.1.0. Remove 500.Hub/AGENTS.md safely after review.",
    ),
    (
        "500.hub/AGENTS.md",
        "500.Hub holds only 5 flat portal pages in v3.1.0. Remove 500.hub/AGENTS.md safely after review.",
    ),
    (
        ".agents/skills",
        "Retired mirror (VAULT-SKILL-921-ONLY-01). Keep all skills under 900.maintenance/920.prompt/921.skill/ and remove .agents/skills/ after merging any custom skills.",
    ),
    (
        "100.vault/160.calendar",
        "Retired v2 calendar folder; timelines live under 200.Docket/230.Timeline/. Migrate notes before removing.",
    ),
    (
        "100.Atlas/160.Calendar",
        "Retired 160.Calendar folder; timelines live under 200.Docket/230.Timeline/. Migrate notes before removing.",
    ),
    (
        "900.maintenance/930.agent/931.session/931-001." + "herdr",
        "Deduplicated into 900.maintenance/930.agent/931.session/931-001.multi-cli/. Archive or remove the old session dir safely.",
    ),
    (
        "900.maintenance/910.codey/914.data/mobile-plugins",
        "Relocated to 900.maintenance/910.codey/916.tools/mobile-plugins/. Remove the old folder after verifying.",
    ),
)

DEFAULT_GITIGNORE_LINES: tuple[str, ...] = (
    "__pycache__/",
    "**/__pycache__/",
    "*.py[cod]",
    ".ruff_cache/",
    ".pytest_cache/",
    ".mypy_cache/",
    ".venv/",
    "**/target/",
    "*.lance/*",
    "!*.lance/.gitkeep",
    "900.maintenance/910.codey/914.data/914-009.onnx/*",
    "!900.maintenance/910.codey/914.data/914-009.onnx/.gitkeep",
    "900.maintenance/910.codey/914.data/914-010.lance/*",
    "!900.maintenance/910.codey/914.data/914-010.lance/.gitkeep",
    "900.maintenance/910.codey/914.data/onnx/*",
    "!900.maintenance/910.codey/914.data/onnx/.gitkeep",
    "900.maintenance/910.codey/914.data/lance/*",
    "!900.maintenance/910.codey/914.data/lance/.gitkeep",
    "900.maintenance/910.codey/916.tools/mobile-plugins/node_modules/",
    "900.maintenance/910.codey/912.vein/912-011.npz/*",
    "!900.maintenance/910.codey/912.vein/912-011.npz/.gitkeep",
    ".env",
    ".env.*",
    "!.env.example",
    "!.env.sample",
    "!.env.template",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "900.maintenance/910.codey/911.test/shadow-staging/",
    "900.maintenance/910.codey/912.vein/912-008.json/vault-profile.local.json",
    "900.maintenance/930.agent/939.logs/chatbot/",
    "900.maintenance/910.codey/919.logs/chatbot/",
    "desktop.ini",
    "**/desktop.ini",
    "Thumbs.db",
    ".DS_Store",
    ".obsidian/workspace*.json",
    "900.maintenance/910.codey/919.logs/*",
    "!900.maintenance/910.codey/919.logs/.gitkeep",
)


@dataclass
class PlannedAction:
    kind: str  # create_file | update_file | merge_file | ensure_dir | skip_preserved
    rel_path: str
    reason: str
    source_path: Path | None = None
    content_bytes: bytes | None = None


@dataclass
class ExecutionPlan:
    mode: str
    raw_mode: str
    source_root: Path
    target_root: Path
    os_version: str
    with_hub: bool
    with_hooks: bool
    plugins_requested: list[str]
    with_css: bool = False
    actions: list[PlannedAction] = field(default_factory=list)
    existing_top_level_dirs: list[str] = field(default_factory=list)
    preserved_user_dirs: list[str] = field(default_factory=list)
    existing_plugins: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _read_bytes_raw_fd(fp: Path) -> bytes:
    """Read exact on-disk bytes via OS FD to avoid interference from Python open() site hooks."""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    fd = os.open(os.fspath(fp), flags)
    chunks: list[bytes] = []
    try:
        while True:
            buf = os.read(fd, 65536)
            if not buf:
                break
            chunks.append(buf)
    finally:
        os.close(fd)
    return b"".join(chunks)


def _write_bytes_raw_fd(fp: Path, data: bytes) -> None:
    """Write exact bytes via OS FD (atomic directory creation + binary write, LF preserved)."""
    fp.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
    fd = os.open(os.fspath(fp), flags, 0o644)
    try:
        view = memoryview(data)
        total = 0
        while total < len(view):
            written = os.write(fd, view[total:])
            if written <= 0:
                raise OSError(f"short write while writing {fp}")
            total += written
    finally:
        os.close(fd)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_snapshot_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"repatch-{stamp}-{secrets.token_hex(3)}"


def _detect_source_version(source_root: Path) -> str:
    ver_file = source_root / "VERSION"
    if ver_file.is_file():
        try:
            txt = _read_bytes_raw_fd(ver_file).decode("utf-8", errors="replace").strip()
            if txt:
                return txt
        except OSError:
            pass
    return ENGINE_VERSION


def _discover_plugin_catalog(source_root: Path) -> dict[str, Path]:
    """Return mapping of plugin_id -> source plugin directory for all bundled plugins."""
    catalog: dict[str, Path] = {}
    plugins_dir = source_root / "packages" / "obsidian-plugins"
    if plugins_dir.is_dir():
        for entry in sorted(plugins_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            mf = entry / "manifest.json"
            if not mf.is_file():
                continue
            pid = entry.name
            try:
                meta = json.loads(_read_bytes_raw_fd(mf).decode("utf-8-sig"))
                if isinstance(meta, dict) and isinstance(meta.get("id"), str) and meta["id"].strip():
                    pid = meta["id"].strip()
            except (OSError, json.JSONDecodeError):
                pass
            catalog[pid] = entry

    spe_dir = source_root / "packages" / "spe-chan-obsidian-plugin"
    if spe_dir.is_dir() and (spe_dir / "manifest.json").is_file():
        pid = "llm-wiki-chat"
        try:
            meta = json.loads(_read_bytes_raw_fd(spe_dir / "manifest.json").decode("utf-8-sig"))
            if isinstance(meta, dict) and isinstance(meta.get("id"), str) and meta["id"].strip():
                pid = meta["id"].strip()
        except (OSError, json.JSONDecodeError):
            pass
        catalog[pid] = spe_dir

    return catalog


def _resolve_requested_plugins(
    spec: str,
    catalog: dict[str, Path],
    *,
    with_hub: bool,
    mode: str,
    existing_plugins: list[str],
) -> list[str]:
    raw = (spec or "").strip()
    low = raw.lower()
    if low == "none":
        return []
    if low == "all":
        return sorted(catalog.keys())
    if low == "minimal":
        chosen = [pid for pid in MINIMAL_PLUGIN_IDS if pid in catalog]
        if with_hub and "vault-site-hub" in catalog and "vault-site-hub" not in chosen:
            chosen.append("vault-site-hub")
        if mode == "upgrade":
            for pid in existing_plugins:
                if pid in catalog and pid not in chosen:
                    chosen.append(pid)
        return chosen
    if low == "installed" and mode == "upgrade":
        return [pid for pid in existing_plugins if pid in catalog]

    requested = [tok.strip() for tok in raw.split(",") if tok.strip()]
    unknown = [tok for tok in requested if tok not in catalog]
    if unknown:
        avail = ", ".join(sorted(catalog.keys()))
        raise ValueError(f"Unknown plugin ID(s): {', '.join(unknown)}. Available: {avail}")
    deduped: list[str] = []
    for pid in requested:
        if pid not in deduped:
            deduped.append(pid)
    return deduped


def _read_existing_community_plugins(target_root: Path) -> list[str]:
    fp = target_root / COMMUNITY_PLUGINS_REL
    if not fp.is_file():
        return []
    try:
        parsed = json.loads(_read_bytes_raw_fd(fp).decode("utf-8-sig"))
        if isinstance(parsed, list):
            return [str(item) for item in parsed if isinstance(item, str) and item.strip()]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _merge_community_plugins(existing: list[str], to_add: list[str]) -> list[str]:
    merged: list[str] = []
    for pid in existing:
        if pid not in merged:
            merged.append(pid)
    for pid in to_add:
        if pid not in merged:
            merged.append(pid)
    return merged


def _merge_gitignore(existing_text: str | None, source_gitignore: Path) -> str:
    """Append or refresh only the managed obsidian-llm-wiki-os block; keep user lines 100% intact."""
    managed_lines: list[str] = []
    if source_gitignore.is_file():
        raw_src = _read_bytes_raw_fd(source_gitignore).decode("utf-8-sig", errors="replace")
        for ln in raw_src.splitlines():
            s = ln.strip()
            if s and not s.startswith("#"):
                managed_lines.append(s)
    if not managed_lines:
        managed_lines = list(DEFAULT_GITIGNORE_LINES)

    block = "\n".join([GITIGNORE_BEGIN, *managed_lines, GITIGNORE_END]) + "\n"
    if existing_text is None:
        return block

    norm = existing_text.replace("\r\n", "\n").replace("\r", "\n")
    if GITIGNORE_BEGIN in norm and GITIGNORE_END in norm:
        head, rest = norm.split(GITIGNORE_BEGIN, 1)
        _, tail = rest.split(GITIGNORE_END, 1)
        tail = tail.lstrip("\n")
        combined = head.rstrip("\n")
        if combined:
            combined += "\n\n"
        combined += block
        if tail:
            combined += "\n" + tail
        return combined if combined.endswith("\n") else combined + "\n"

    existing_nonempty = {ln.strip() for ln in norm.splitlines() if ln.strip()}
    missing = [ln for ln in managed_lines if ln not in existing_nonempty]
    if not missing:
        return norm if norm.endswith("\n") else norm + "\n"

    partial_block = "\n".join([GITIGNORE_BEGIN, *missing, GITIGNORE_END]) + "\n"
    sep = "" if not norm.strip() else ("\n" if norm.endswith("\n") else "\n\n")
    if sep == "\n" and not norm.endswith("\n\n"):
        sep = "\n"
    return norm + sep + partial_block


def _merge_hooks_json(existing_raw: bytes | None, source_raw: bytes) -> bytes:
    """Merge .agents/hooks.json without dropping any existing user-defined hook entries."""
    src_obj = json.loads(source_raw.decode("utf-8-sig"))
    if existing_raw is None:
        return (json.dumps(src_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        dst_obj = json.loads(existing_raw.decode("utf-8-sig"))
    except json.JSONDecodeError:
        return existing_raw
    if not isinstance(dst_obj, dict) or not isinstance(src_obj, dict):
        return existing_raw

    merged = copy.deepcopy(dst_obj)
    src_hooks = src_obj.get("hooks")
    if isinstance(src_hooks, dict):
        dst_hooks = merged.setdefault("hooks", {})
        if isinstance(dst_hooks, dict):
            for phase, entries in src_hooks.items():
                if not isinstance(entries, list):
                    continue
                cur_list = dst_hooks.setdefault(phase, [])
                if not isinstance(cur_list, list):
                    continue
                existing_sigs = {json.dumps(item, sort_keys=True, ensure_ascii=False) for item in cur_list}
                for item in entries:
                    sig = json.dumps(item, sort_keys=True, ensure_ascii=False)
                    if sig not in existing_sigs:
                        cur_list.append(copy.deepcopy(item))
                        existing_sigs.add(sig)
    return (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _load_profile_template(source_root: Path) -> dict[str, Any]:
    tpl_path = source_root / PROFILE_TEMPLATE_REL
    if tpl_path.is_file():
        try:
            data = json.loads(_read_bytes_raw_fd(tpl_path).decode("utf-8-sig"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "schema_version": "1.0.0",
        "os_version": ENGINE_VERSION,
        "mode": "repatch",
        "raw_mode": "hybrid_inplace",
        "created_at": "",
        "updated_at": "",
        "vault": {
            "root": "",
            "name": "",
            "platform": "",
            "existing_top_level_dirs": [],
            "preserved_user_dirs": [],
        },
        "domains": {
            "inbox": "000.Inbox",
            "atlas": "100.Atlas",
            "vault": "100.Atlas",
            "docket": "200.Docket",
            "plan": "200.Docket",
            "field": "300.Field",
            "areas": "300.Field",
            "archive": "400.Archive",
            "resource": "400.Archive",
            "publish": "400.Archive/480.Publish",
            "outbox": "400.Archive/480.Publish",
            "hub": "500.Hub",
            "maintenance": "900.maintenance",
            "raw": "900.maintenance/940.llm-wiki/941.raw",
            "wiki": "900.maintenance/940.llm-wiki/942.wiki",
        },
        "features": {
            "with_hub": False,
            "with_hooks": False,
            "plugins_preset": "minimal",
            "installed_plugins": [],
            "preserved_existing_plugins": [],
        },
        "ports": {
            "ollama": 11434,
            "opendecider": 8000,
            "vault_hub": 17940,
            "mission_control": 17945,
            "llm_wiki_chat": 18793,
            "ghost_bridge": 27129,
        },
        "rollback": {
            "last_snapshot_id": "",
            "snapshots_root": SNAPSHOTS_REL,
        },
    }


def _deep_backfill(target: dict[str, Any], defaults: dict[str, Any]) -> None:
    """Recursively populate missing keys from defaults without overwriting user values."""
    for k, v in defaults.items():
        if k not in target:
            target[k] = copy.deepcopy(v)
        elif isinstance(target[k], dict) and isinstance(v, dict):
            _deep_backfill(target[k], v)


def _build_local_profile(
    *,
    target_root: Path,
    device_id: str,
    snapshot_id: str,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "updated_at": _utc_iso(),
        "device_id": device_id or "main-pc",
        "vault_root": str(target_root),
        "platform": platform.system().lower(),
        "last_snapshot_id": snapshot_id,
    }


def _build_vault_profile(
    *,
    source_root: Path,
    target_root: Path,
    mode: str,
    raw_mode: str,
    os_version: str,
    with_hub: bool,
    with_hooks: bool,
    plugins_preset: str,
    installed_plugins: list[str],
    existing_plugins: list[str],
    existing_top_dirs: list[str],
    preserved_user_dirs: list[str],
    snapshot_id: str,
    tier: str = "full",
    device_id: str = "main-pc",
) -> dict[str, Any]:
    existing_profile: dict[str, Any] | None = None
    prof_path = target_root / PROFILE_REL
    if prof_path.is_file():
        try:
            loaded = json.loads(_read_bytes_raw_fd(prof_path).decode("utf-8-sig"))
            if isinstance(loaded, dict):
                existing_profile = loaded
        except (OSError, json.JSONDecodeError):
            existing_profile = None

    template = _load_profile_template(source_root)
    now = _utc_iso()
    if existing_profile is not None:
        profile = copy.deepcopy(existing_profile)
        _deep_backfill(profile, template)
        profile["schema_version"] = template.get("schema_version", "1.1.0")
        profile["os_version"] = os_version
        profile["updated_at"] = now
        if not profile.get("created_at"):
            profile["created_at"] = now
        if mode != "upgrade":
            profile["mode"] = mode
            profile["raw_mode"] = raw_mode
            profile["tier"] = tier
        elif raw_mode:
            profile.setdefault("raw_mode", raw_mode)

        vinfo = profile.setdefault("vault", {})
        if isinstance(vinfo, dict):
            # Keep machine-specific root/platform strictly in vault-profile.local.json for safe multi-device sync.
            vinfo["root"] = ""
            vinfo["name"] = target_root.name
            vinfo["platform"] = ""
            vinfo["existing_top_level_dirs"] = existing_top_dirs
            if not vinfo.get("preserved_user_dirs"):
                vinfo["preserved_user_dirs"] = preserved_user_dirs

        dev = profile.setdefault("device", {})
        if isinstance(dev, dict):
            dev.setdefault("device_id", "local-override")

        feats = profile.setdefault("features", {})
        if isinstance(feats, dict):
            feats["with_hub"] = bool(feats.get("with_hub")) or with_hub
            feats["with_hooks"] = bool(feats.get("with_hooks")) or with_hooks
            prev_inst = feats.get("installed_plugins") if isinstance(feats.get("installed_plugins"), list) else []
            feats["installed_plugins"] = _merge_community_plugins([str(x) for x in prev_inst], installed_plugins)
            if not feats.get("preserved_existing_plugins"):
                feats["preserved_existing_plugins"] = existing_plugins

        rb = profile.setdefault("rollback", {})
        if isinstance(rb, dict):
            rb["last_snapshot_id"] = snapshot_id
            rb.setdefault("snapshots_root", SNAPSHOTS_REL)
        return profile

    profile = template
    profile["os_version"] = os_version
    profile["mode"] = mode
    profile["tier"] = tier
    profile["raw_mode"] = raw_mode
    profile["created_at"] = now
    profile["updated_at"] = now
    if isinstance(profile.get("device"), dict):
        profile["device"]["device_id"] = "local-override"
    profile["vault"] = {
        "root": "",
        "name": target_root.name,
        "platform": "",
        "existing_top_level_dirs": existing_top_dirs,
        "preserved_user_dirs": preserved_user_dirs,
    }
    profile["features"] = {
        "with_hub": with_hub,
        "with_hooks": with_hooks,
        "plugins_preset": plugins_preset,
        "installed_plugins": installed_plugins,
        "preserved_existing_plugins": existing_plugins,
    }
    profile["rollback"] = {
        "last_snapshot_id": snapshot_id,
        "snapshots_root": SNAPSHOTS_REL,
    }
    return profile


def _iter_clean_source_files(source_root: Path, rel_subtree: str) -> list[tuple[str, Path]]:
    """Yield (posix_rel_path, abs_source_path) under rel_subtree, excluding junk/caches/data.json."""
    base = source_root / rel_subtree
    if not base.is_dir():
        return []
    out: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_SOURCE_DIR_NAMES)
        cur = Path(dirpath)
        for fname in sorted(filenames):
            low = fname.lower()
            if low in SKIP_SOURCE_FILE_NAMES:
                continue
            fpath = cur / fname
            if fpath.suffix.lower() in SKIP_SOURCE_EXTS:
                continue
            rel = fpath.relative_to(source_root).as_posix()
            out.append((rel, fpath))
    return out


def _is_protected_user_data_rel(rel: str) -> bool:
    norm = rel.replace("\\", "/").lstrip("/")
    if any(norm.startswith(pfx) for pfx in USER_DATA_PROTECTED_PREFIXES):
        return True
    if norm.startswith(".obsidian/plugins/") and norm.lower().endswith("/data.json"):
        return True
    return False


def _queue_file_copy(
    actions: list[PlannedAction],
    seen_rels: set[str],
    rel: str,
    src_path: Path,
    target_root: Path,
    *,
    allow_overwrite: bool,
    reason: str,
) -> None:
    if rel in seen_rels or not src_path.is_file():
        return
    seen_rels.add(rel)
    dst_path = target_root / rel
    if dst_path.is_file():
        if _is_protected_user_data_rel(rel) or not allow_overwrite:
            actions.append(PlannedAction("skip_preserved", rel, f"preserved existing ({reason})"))
            return
        try:
            if _read_bytes_raw_fd(dst_path) == _read_bytes_raw_fd(src_path):
                actions.append(PlannedAction("skip_preserved", rel, "identical content (unchanged)"))
                return
        except OSError:
            pass
        actions.append(PlannedAction("update_file", rel, reason, source_path=src_path))
    else:
        actions.append(PlannedAction("create_file", rel, reason, source_path=src_path))


def _detect_retired_artifacts(target_root: Path) -> list[str]:
    """Detect retired v2/v3.0 artifacts in target_root and return actionable cleanup warnings (zero deletions)."""
    if not target_root.is_dir():
        return []
    warnings: list[str] = []
    seen_real: set[str] = set()
    for rel, advice in RETIRED_UPGRADE_ARTIFACTS:
        cand = target_root / rel
        if not cand.exists():
            continue
        key = os.path.normcase(os.path.abspath(str(cand)))
        if key in seen_real:
            continue
        seen_real.add(key)
        actual_rel = rel
        try:
            cur = target_root
            actual_parts: list[str] = []
            for part in Path(rel).parts:
                matched = part
                if cur.is_dir():
                    for child in cur.iterdir():
                        if child.name.lower() == part.lower():
                            matched = child.name
                            break
                actual_parts.append(matched)
                cur = cur / matched
            actual_rel = "/".join(actual_parts)
        except OSError:
            actual_rel = rel
        warnings.append(f"Retired legacy artifact detected: '{actual_rel}' — {advice}")
    return warnings


def _resolve_hub_dir_names(source_root: Path, target_root: Path) -> tuple[str, str]:
    """Return (source_hub_dir_name, target_hub_dir_name) with case-insensitive 500.Hub/500.hub detection."""
    if (source_root / "500.Hub").is_dir():
        src_hub = "500.Hub"
    elif (source_root / "500.hub").is_dir():
        src_hub = "500.hub"
    else:
        src_hub = "500.Hub"

    dst_hub = "500.Hub"
    if target_root.is_dir():
        for entry in sorted(target_root.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_dir() and entry.name.lower() == "500.hub":
                dst_hub = entry.name
                break
    return src_hub, dst_hub


def build_plan(
    *,
    source_root: Path,
    target_root: Path,
    mode: str,
    raw_mode: str,
    with_hub: bool,
    with_hooks: bool,
    plugins_spec: str,
    with_css: bool = False,
    snapshot_id_preview: str = "<generated-on-apply>",
    tier: str = "standard",
    device_id: str = "main-pc",
) -> ExecutionPlan:
    source_root = source_root.resolve()
    target_root = target_root.resolve()
    os_version = _detect_source_version(source_root)

    existing_top_dirs: list[str] = []
    preserved_user_dirs: list[str] = []
    if target_root.is_dir():
        for entry in sorted(target_root.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_dir():
                existing_top_dirs.append(entry.name)
                if entry.name.lower() not in _OS_MANAGED_TOP_DIRS_LOWER:
                    preserved_user_dirs.append(entry.name)

    existing_plugins = _read_existing_community_plugins(target_root)
    catalog = _discover_plugin_catalog(source_root)
    effective_with_hub = with_hub or (mode == "fresh") or (tier == "full" and mode == "repatch")
    effective_with_hooks = with_hooks or (tier in ("starter", "full") and mode in ("fresh", "repatch"))
    plugins_to_install = _resolve_requested_plugins(
        plugins_spec,
        catalog,
        with_hub=effective_with_hub,
        mode=mode,
        existing_plugins=existing_plugins,
    )

    plan = ExecutionPlan(
        mode=mode,
        raw_mode=raw_mode,
        source_root=source_root,
        target_root=target_root,
        os_version=os_version,
        with_hub=effective_with_hub,
        with_hooks=effective_with_hooks,
        plugins_requested=plugins_to_install,
        with_css=with_css or (tier == "full" and mode in ("fresh", "repatch")),
        existing_top_level_dirs=existing_top_dirs,
        preserved_user_dirs=preserved_user_dirs,
        existing_plugins=existing_plugins,
    )
    seen_rels: set[str] = set()

    # 1. Core directory & kernel file staging
    if mode == "fresh":
        for d in FRESH_TOP_SKELETON_DIRS:
            for rel, src_p in _iter_clean_source_files(source_root, d):
                _queue_file_copy(
                    plan.actions, seen_rels, rel, src_p, target_root,
                    allow_overwrite=False, reason="fresh vault domain skeleton",
                )
        for rel, src_p in _iter_clean_source_files(source_root, "900.maintenance"):
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason="fresh kernel tree",
            )
        for rel, src_p in _iter_clean_source_files(source_root, "scripts"):
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason="fresh management scripts",
            )
        for rel in UPGRADE_MANAGED_FILES:
            src_p = source_root / rel
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason="fresh management tool",
            )
        for root_doc in ROOT_CONSTITUTION_FILES:
            src_doc = source_root / root_doc
            _queue_file_copy(
                plan.actions, seen_rels, root_doc, src_doc, target_root,
                allow_overwrite=False, reason="fresh root constitution",
            )

    elif mode == "repatch":
        # Non-destructive overlay: install 900.maintenance kernel + scripts without touching user folders
        for rel, src_p in _iter_clean_source_files(source_root, "900.maintenance"):
            if tier == "starter" and rel.startswith(STARTER_SKIP_PREFIXES):
                continue
            allow_ow = False
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=allow_ow, reason="repatch kernel overlay",
            )
        for rel in UPGRADE_MANAGED_FILES:
            src_p = source_root / rel
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason="repatch management tool",
            )
        root_docs = ("VAULT.md", "CLAUDE.md", "GEMINI.md") if tier == "starter" else ROOT_CONSTITUTION_FILES
        for root_doc in root_docs:
            src_doc = source_root / root_doc
            _queue_file_copy(
                plan.actions, seen_rels, root_doc, src_doc, target_root,
                allow_overwrite=False, reason="root constitution (preserve existing)",
            )

    elif mode == "upgrade":
        # In-place kernel & script refresh; preserve user data, 941.raw, 942.wiki, data.json, vault-profile.json
        for subtree in UPGRADE_MANAGED_SUBTREES:
            for rel, src_p in _iter_clean_source_files(source_root, subtree):
                if tier == "starter" and rel.startswith(STARTER_SKIP_PREFIXES):
                    continue
                _queue_file_copy(
                    plan.actions, seen_rels, rel, src_p, target_root,
                    allow_overwrite=True, reason="upgrade managed kernel code",
                )
        for rel in UPGRADE_MANAGED_FILES:
            src_p = source_root / rel
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=True, reason="upgrade management tool",
            )
        for rel in STARTER_SKILL_FILES:
            src_p = source_root / rel
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason="upgrade starter skill card (preserve existing)",
            )
        # Non-destructively install missing v3.2 root constitutions & canonical L1 */AGENTS.md (respecting starter tier)
        upg_root_docs = ("VAULT.md", "CLAUDE.md", "GEMINI.md") if tier == "starter" else ROOT_CONSTITUTION_FILES
        for root_doc in upg_root_docs:
            src_doc = source_root / root_doc
            _queue_file_copy(
                plan.actions, seen_rels, root_doc, src_doc, target_root,
                allow_overwrite=False, reason="upgrade root constitution (preserve existing)",
            )
        upg_l1_docs = ("900.maintenance/AGENTS.md",) if tier == "starter" else CANONICAL_L1_AGENTS_FILES
        for l1_doc in upg_l1_docs:
            src_l1 = source_root / l1_doc
            _queue_file_copy(
                plan.actions, seen_rels, l1_doc, src_l1, target_root,
                allow_overwrite=False, reason="upgrade L1 domain AGENTS.md (preserve existing)",
            )
        # Ensure 940.llm-wiki skeleton dirs exist without touching any existing files inside 941.raw/942.wiki
        for keep_dir in (
            "900.maintenance/940.llm-wiki/941.raw",
            "900.maintenance/940.llm-wiki/942.wiki",
            "900.maintenance/940.llm-wiki/949.logs",
            "900.maintenance/910.codey/919.logs",
        ):
            if not (target_root / keep_dir).is_dir():
                plan.actions.append(PlannedAction("ensure_dir", keep_dir, "ensure kernel runtime dir"))

    if mode in ("repatch", "upgrade"):
        plan.warnings.extend(_detect_retired_artifacts(target_root))

    # 2. Optional 500.Hub Bento portals (detect existing 500.Hub/500.hub case-insensitively; never overwrite; skip retired AGENTS.md)
    if effective_with_hub:
        src_hub_name, dst_hub_name = _resolve_hub_dir_names(source_root, target_root)
        src_hub_prefix = f"{src_hub_name}/"
        for src_rel, src_p in _iter_clean_source_files(source_root, src_hub_name):
            if src_p.name.lower() == "agents.md":
                continue
            suffix = src_rel[len(src_hub_prefix):] if src_rel.startswith(src_hub_prefix) else src_p.name
            dst_rel = f"{dst_hub_name}/{suffix}"
            _queue_file_copy(
                plan.actions, seen_rels, dst_rel, src_p, target_root,
                allow_overwrite=False, reason=f"{dst_hub_name} Bento portal (preserve existing)",
            )

    # 3. Optional .agents hooks & agent/plugin blueprints (VAULT-SKILL-921-ONLY-01: never sync .agents/skills or .agents/AGENTS.md)
    if effective_with_hooks:
        for rel, src_p in _iter_clean_source_files(source_root, ".agents"):
            if (
                rel == HOOKS_REL
                or rel == ".agents/AGENTS.md"
                or rel == ".agents/skills"
                or rel.startswith(".agents/skills/")
            ):
                continue
            _queue_file_copy(
                plan.actions, seen_rels, rel, src_p, target_root,
                allow_overwrite=False, reason=".agents blueprint (preserve existing)",
            )
        src_hooks = source_root / HOOKS_REL
        if src_hooks.is_file():
            dst_hooks = target_root / HOOKS_REL
            existing_raw = _read_bytes_raw_fd(dst_hooks) if dst_hooks.is_file() else None
            merged_hooks = _merge_hooks_json(existing_raw, _read_bytes_raw_fd(src_hooks))
            seen_rels.add(HOOKS_REL)
            if existing_raw is None:
                plan.actions.append(
                    PlannedAction("create_file", HOOKS_REL, "install .agents/hooks.json", content_bytes=merged_hooks)
                )
            elif merged_hooks == existing_raw:
                plan.actions.append(PlannedAction("skip_preserved", HOOKS_REL, "hooks already up to date"))
            else:
                plan.actions.append(
                    PlannedAction("merge_file", HOOKS_REL, "non-destructive hook merge", content_bytes=merged_hooks)
                )

    # 4. Plugins install / upgrade (ONLY code files; NEVER touch data.json; merge community-plugins.json)
    if plugins_to_install:
        allow_plugin_code_ow = mode == "upgrade"
        for pid in plugins_to_install:
            p_src_dir = catalog[pid]
            for fname in PLUGIN_CODE_FILES:
                sf = p_src_dir / fname
                if sf.is_file():
                    rel = f".obsidian/plugins/{pid}/{fname}"
                    _queue_file_copy(
                        plan.actions, seen_rels, rel, sf, target_root,
                        allow_overwrite=allow_plugin_code_ow,
                        reason=f"plugin bundle ({pid}; data.json preserved)",
                    )
            user_data_rel = f".obsidian/plugins/{pid}/data.json"
            if (target_root / user_data_rel).is_file():
                plan.actions.append(
                    PlannedAction("skip_preserved", user_data_rel, "user plugin data.json preserved")
                )

        merged_plugins = _merge_community_plugins(existing_plugins, plugins_to_install)
        cp_path = target_root / COMMUNITY_PLUGINS_REL
        cp_bytes = (json.dumps(merged_plugins, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        seen_rels.add(COMMUNITY_PLUGINS_REL)
        if not cp_path.is_file():
            plan.actions.append(
                PlannedAction("create_file", COMMUNITY_PLUGINS_REL, "create community-plugins.json", content_bytes=cp_bytes)
            )
        elif merged_plugins == existing_plugins:
            plan.actions.append(
                PlannedAction("skip_preserved", COMMUNITY_PLUGINS_REL, "all requested plugins already registered")
            )
        else:
            plan.actions.append(
                PlannedAction(
                    "merge_file",
                    COMMUNITY_PLUGINS_REL,
                    f"merge {len(merged_plugins) - len(existing_plugins)} plugin(s); preserved {len(existing_plugins)} existing",
                    content_bytes=cp_bytes,
                )
            )

    # 4B. Optional curated zero-blur CSS snippets (.obsidian/snippets/*.css)
    if plan.with_css:
        css_src_dir = source_root / "packages" / "obsidian-css"
        if css_src_dir.is_dir():
            allow_css_ow = mode == "upgrade"
            for css_p in sorted(css_src_dir.glob("*.css"), key=lambda p: p.name.lower()):
                rel = f".obsidian/snippets/{css_p.name}"
                _queue_file_copy(
                    plan.actions, seen_rels, rel, css_p, target_root,
                    allow_overwrite=allow_css_ow,
                    reason="curated zero-blur CSS snippet (preserve existing on repatch)",
                )

    # 5. Non-destructive .gitignore merge
    gi_path = target_root / ".gitignore"
    existing_gi = _read_bytes_raw_fd(gi_path).decode("utf-8-sig", errors="replace") if gi_path.is_file() else None
    merged_gi = _merge_gitignore(existing_gi, source_root / ".gitignore")
    gi_bytes = merged_gi.encode("utf-8")
    seen_rels.add(".gitignore")
    if existing_gi is None:
        plan.actions.append(PlannedAction("create_file", ".gitignore", "create managed .gitignore", content_bytes=gi_bytes))
    elif _read_bytes_raw_fd(gi_path) == gi_bytes:
        plan.actions.append(PlannedAction("skip_preserved", ".gitignore", ".gitignore already contains managed entries"))
    else:
        plan.actions.append(
            PlannedAction("merge_file", ".gitignore", "append managed ignore block (user lines preserved)", content_bytes=gi_bytes)
        )

    # 6. Auto-generate / update portable vault-profile.json & machine-local vault-profile.local.json
    profile_obj = _build_vault_profile(
        source_root=source_root,
        target_root=target_root,
        mode=mode,
        raw_mode=raw_mode,
        os_version=os_version,
        with_hub=effective_with_hub,
        with_hooks=with_hooks,
        plugins_preset=plugins_spec,
        installed_plugins=plugins_to_install,
        existing_plugins=existing_plugins,
        existing_top_dirs=existing_top_dirs,
        preserved_user_dirs=preserved_user_dirs,
        snapshot_id=snapshot_id_preview,
        tier=tier,
        device_id=device_id,
    )
    prof_bytes = (json.dumps(profile_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    prof_dst = target_root / PROFILE_REL
    seen_rels.add(PROFILE_REL)
    if prof_dst.is_file():
        plan.actions.append(
            PlannedAction("merge_file", PROFILE_REL, "update vault-profile.json (preserve user overrides)", content_bytes=prof_bytes)
        )
    else:
        plan.actions.append(
            PlannedAction("create_file", PROFILE_REL, "generate vault-profile.json", content_bytes=prof_bytes)
        )

    local_prof = _build_local_profile(
        target_root=target_root,
        device_id=device_id,
        snapshot_id=snapshot_id_preview,
    )
    local_prof_bytes = (json.dumps(local_prof, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    local_prof_dst = target_root / LOCAL_PROFILE_REL
    seen_rels.add(LOCAL_PROFILE_REL)
    if local_prof_dst.is_file():
        plan.actions.append(
            PlannedAction("merge_file", LOCAL_PROFILE_REL, "update machine-local vault-profile.local.json", content_bytes=local_prof_bytes)
        )
    else:
        plan.actions.append(
            PlannedAction("create_file", LOCAL_PROFILE_REL, "generate machine-local vault-profile.local.json", content_bytes=local_prof_bytes)
        )

    return plan


def _record_missing_ancestor_dirs(target_root: Path, target_dir: Path, created_dirs: list[str], seen_dirs: set[str]) -> None:
    """Record every ancestor directory between target_root and target_dir (inclusive) that does not yet exist."""
    missing: list[str] = []
    cur = target_dir
    while cur != target_root and target_root in cur.parents:
        rel_d = cur.relative_to(target_root).as_posix()
        if not cur.exists() and rel_d not in seen_dirs:
            missing.append(rel_d)
            seen_dirs.add(rel_d)
        cur = cur.parent
    for rel_d in reversed(missing):
        created_dirs.append(rel_d)


def apply_plan(plan: ExecutionPlan) -> dict[str, Any]:
    """Execute planned changes with pre-operation snapshot backup for atomic rollback."""
    target_root = plan.target_root
    target_root.mkdir(parents=True, exist_ok=True)

    snapshot_id = _new_snapshot_id()
    snap_dir = target_root / SNAPSHOTS_REL / snapshot_id
    snap_files_dir = snap_dir / "files"
    snap_files_dir.mkdir(parents=True, exist_ok=True)

    # Refresh vault-profile.json & vault-profile.local.json bytes with real snapshot_id before writing
    for act in plan.actions:
        if act.rel_path == PROFILE_REL and act.content_bytes is not None:
            prof = json.loads(act.content_bytes.decode("utf-8"))
            prof.setdefault("rollback", {})["last_snapshot_id"] = snapshot_id
            act.content_bytes = (json.dumps(prof, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        elif act.rel_path == LOCAL_PROFILE_REL and act.content_bytes is not None:
            lprof = json.loads(act.content_bytes.decode("utf-8"))
            lprof["last_snapshot_id"] = snapshot_id
            act.content_bytes = (json.dumps(lprof, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    overwritten_files: list[dict[str, str]] = []
    created_files: list[str] = []
    created_dirs: list[str] = []
    seen_dirs: set[str] = set()

    # Step 1: Pre-op snapshot backup of every existing file that will be modified
    for act in plan.actions:
        if act.kind in ("update_file", "merge_file"):
            dst = target_root / act.rel_path
            if dst.is_file():
                orig_bytes = _read_bytes_raw_fd(dst)
                backup_rel = f"files/{act.rel_path}"
                _write_bytes_raw_fd(snap_dir / backup_rel, orig_bytes)
                overwritten_files.append({
                    "rel_path": act.rel_path,
                    "backup_rel": backup_rel,
                    "sha256_before": _sha256_bytes(orig_bytes),
                })

    # Write in-progress manifest BEFORE Step 2 mutations so even mid-apply failures stay rollbackable
    pre_manifest = {
        "schema_version": "1.1.0",
        "status": "in_progress",
        "snapshot_id": snapshot_id,
        "created_at": _utc_iso(),
        "mode": plan.mode,
        "raw_mode": plan.raw_mode,
        "os_version": plan.os_version,
        "target_root": str(target_root),
        "overwritten_files": overwritten_files,
        "created_files": [],
        "created_dirs": [],
        "counts": {},
        "rolled_back_at": "",
    }
    _write_bytes_raw_fd(
        snap_dir / "manifest.json",
        (json.dumps(pre_manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    )

    # Step 2: Apply mutations while recording newly created files & directories
    applied_counts = {"create_file": 0, "update_file": 0, "merge_file": 0, "ensure_dir": 0, "skip_preserved": 0}
    for act in plan.actions:
        if act.kind == "skip_preserved":
            applied_counts["skip_preserved"] += 1
            continue
        dst = target_root / act.rel_path
        if act.kind == "ensure_dir":
            _record_missing_ancestor_dirs(target_root, dst, created_dirs, seen_dirs)
            dst.mkdir(parents=True, exist_ok=True)
            applied_counts["ensure_dir"] += 1
            continue

        if act.kind == "create_file":
            _record_missing_ancestor_dirs(target_root, dst.parent, created_dirs, seen_dirs)
            created_files.append(act.rel_path)
        else:
            _record_missing_ancestor_dirs(target_root, dst.parent, created_dirs, seen_dirs)

        payload = act.content_bytes if act.content_bytes is not None else _read_bytes_raw_fd(act.source_path)  # type: ignore[arg-type]
        _write_bytes_raw_fd(dst, payload)
        applied_counts[act.kind] += 1

    # Deepest-first ordering for safe empty-only directory cleanup during rollback
    created_dirs_deepest = sorted(set(created_dirs), key=lambda s: (s.count("/"), len(s)), reverse=True)

    manifest = {
        "schema_version": "1.1.0",
        "status": "completed",
        "snapshot_id": snapshot_id,
        "created_at": _utc_iso(),
        "mode": plan.mode,
        "raw_mode": plan.raw_mode,
        "os_version": plan.os_version,
        "target_root": str(target_root),
        "overwritten_files": overwritten_files,
        "created_files": created_files,
        "created_dirs": created_dirs_deepest,
        "counts": applied_counts,
        "rolled_back_at": "",
    }
    _write_bytes_raw_fd(
        snap_dir / "manifest.json",
        (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    )

    return {
        "ok": True,
        "action": "apply",
        "snapshot_id": snapshot_id,
        "snapshot_dir": str(snap_dir),
        "mode": plan.mode,
        "raw_mode": plan.raw_mode,
        "os_version": plan.os_version,
        "counts": applied_counts,
        "backed_up_files": len(overwritten_files),
        "created_files": len(created_files),
        "preserved_user_dirs": plan.preserved_user_dirs,
        "warnings": list(plan.warnings),
    }


def rollback_snapshot(target_root: Path, snapshot_id: str, *, dry_run: bool = False) -> dict[str, Any]:
    """Restore overwritten/merged files byte-for-byte and remove only files/empty dirs created by snapshot_id."""
    target_root = target_root.resolve()
    snaps_root = (target_root / SNAPSHOTS_REL).resolve()
    snap_dir = (snaps_root / snapshot_id).resolve()
    if not snap_dir.is_relative_to(snaps_root) or snap_dir == snaps_root:
        raise ValueError(f"Invalid snapshot_id path traversal blocked: {snapshot_id!r}")
    manifest_path = snap_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Snapshot manifest not found: {manifest_path}")

    manifest = json.loads(_read_bytes_raw_fd(manifest_path).decode("utf-8-sig"))
    overwritten = manifest.get("overwritten_files", [])
    created_files = manifest.get("created_files", [])
    created_dirs = manifest.get("created_dirs", [])

    if dry_run:
        return {
            "ok": True,
            "action": "rollback_dry_run",
            "snapshot_id": snapshot_id,
            "would_restore_files": len(overwritten),
            "would_remove_created_files": len(created_files),
            "would_prune_empty_dirs": len(created_dirs),
        }

    restored = 0
    for rec in overwritten:
        rel_path = rec["rel_path"]
        backup_path = snap_dir / rec["backup_rel"]
        if not backup_path.is_file():
            raise FileNotFoundError(f"Backup payload missing for {rel_path}: {backup_path}")
        payload = _read_bytes_raw_fd(backup_path)
        expected_sha = rec.get("sha256_before", "")
        if expected_sha and _sha256_bytes(payload) != expected_sha:
            raise ValueError(f"Snapshot integrity mismatch for {rel_path}")
        _write_bytes_raw_fd(target_root / rel_path, payload)
        restored += 1

    removed_files = 0
    for rel_path in created_files:
        fp = target_root / rel_path
        if fp.is_file():
            fp.unlink()
            removed_files += 1

    pruned_dirs = 0
    skipped_nonempty_dirs = 0
    for rel_dir in created_dirs:
        dp = target_root / rel_dir
        if dp.is_dir():
            try:
                if not any(dp.iterdir()):
                    dp.rmdir()
                    pruned_dirs += 1
                else:
                    skipped_nonempty_dirs += 1
            except OSError:
                skipped_nonempty_dirs += 1

    manifest["rolled_back_at"] = _utc_iso()
    _write_bytes_raw_fd(
        manifest_path,
        (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    )

    return {
        "ok": True,
        "action": "rollback",
        "snapshot_id": snapshot_id,
        "restored_files": restored,
        "removed_created_files": removed_files,
        "pruned_empty_dirs": pruned_dirs,
        "skipped_nonempty_dirs": skipped_nonempty_dirs,
    }


def list_snapshots(target_root: Path) -> list[dict[str, Any]]:
    base = target_root.resolve() / SNAPSHOTS_REL
    if not base.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for entry in sorted(base.iterdir(), key=lambda p: p.name, reverse=True):
        mf = entry / "manifest.json"
        if entry.is_dir() and mf.is_file():
            try:
                data = json.loads(_read_bytes_raw_fd(mf).decode("utf-8-sig"))
                out.append({
                    "snapshot_id": data.get("snapshot_id", entry.name),
                    "created_at": data.get("created_at", ""),
                    "mode": data.get("mode", ""),
                    "os_version": data.get("os_version", ""),
                    "rolled_back_at": data.get("rolled_back_at", ""),
                })
            except (OSError, json.JSONDecodeError):
                continue
    return out


def _plan_summary(plan: ExecutionPlan) -> dict[str, Any]:
    counts: dict[str, int] = {
        "create_file": 0,
        "update_file": 0,
        "merge_file": 0,
        "ensure_dir": 0,
        "skip_preserved": 0,
    }
    for act in plan.actions:
        counts[act.kind] = counts.get(act.kind, 0) + 1
    return {
        "ok": True,
        "action": "dry_run",
        "mode": plan.mode,
        "raw_mode": plan.raw_mode,
        "os_version": plan.os_version,
        "source_root": str(plan.source_root),
        "target_root": str(plan.target_root),
        "with_hub": plan.with_hub,
        "with_hooks": plan.with_hooks,
        "with_css": plan.with_css,
        "plugins_requested": plan.plugins_requested,
        "existing_plugins": plan.existing_plugins,
        "preserved_user_dirs": plan.preserved_user_dirs,
        "warnings": list(plan.warnings),
        "counts": counts,
        "actions": [
            {"kind": a.kind, "rel_path": a.rel_path, "reason": a.reason}
            for a in plan.actions
        ],
    }


def _format_plan_text(summary: dict[str, Any]) -> str:
    c = summary["counts"]
    lines = [
        "=== Obsidian LLM-Wiki OS :: Non-Destructive Repatch Engine ===",
        f"Action      : {summary['action'].upper()} (pass --apply to execute)",
        f"Mode        : {summary['mode']} | Raw Mode: {summary['raw_mode']} | OS Version: {summary['os_version']}",
        f"Target      : {summary['target_root']}",
        f"Hub / Hooks : with_hub={summary['with_hub']} | with_hooks={summary['with_hooks']}",
        f"Plugins     : requested={summary['plugins_requested']} | preserved_existing={summary['existing_plugins']}",
        f"User Dirs   : preserved={summary['preserved_user_dirs']}",
        (
            f"Summary     : create={c['create_file']}, update={c['update_file']}, "
            f"merge={c['merge_file']}, dirs={c['ensure_dir']}, preserved/skip={c['skip_preserved']}"
        ),
    ]
    warnings = summary.get("warnings") or []
    if warnings:
        lines.append("")
        lines.append(f"Warnings ({len(warnings)} — manual cleanup recommended; zero user files deleted automatically):")
        for w in warnings:
            lines.append(f"  [WARN] {w}")
    non_skip = [a for a in summary["actions"] if a["kind"] != "skip_preserved"]
    if non_skip:
        lines.append("")
        lines.append("Planned Mutations (first 40):")
        for item in non_skip[:40]:
            lines.append(f"  [{item['kind']:<11}] {item['rel_path']}  ({item['reason']})")
        if len(non_skip) > 40:
            lines.append(f"  ... ({len(non_skip) - 40} more planned mutations)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Non-destructive Obsidian vault repatch, fresh install, upgrade, and rollback engine."
    )
    parser.add_argument(
        "--target",
        default="",
        help="Path to the target Obsidian vault (fallback: OBSIDIAN_VAULT_ROOT or VAULT_ROOT).",
    )
    parser.add_argument(
        "--source",
        default="",
        help="Path to obsidian-llm-wiki-os source repository (default: parent of scripts/).",
    )
    parser.add_argument(
        "--mode",
        choices=("fresh", "repatch", "upgrade"),
        default="repatch",
        help="Operation mode: fresh (new vault), repatch (non-destructive overlay), upgrade (kernel/plugins refresh).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview all actions with zero disk mutations (default when --apply is omitted).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes after creating an atomic pre-operation snapshot.",
    )
    parser.add_argument(
        "--rollback",
        default="",
        metavar="SNAPSHOT_ID",
        help="Roll back a previous --apply snapshot by ID.",
    )
    parser.add_argument(
        "--list-snapshots",
        action="store_true",
        help="List available rollback snapshots in the target vault.",
    )
    parser.add_argument(
        "--with-hub",
        action="store_true",
        help="Also install 500.Hub/ flat 5-portal Bento pages (detects existing 500.Hub/500.hub; never overwrites).",
    )
    parser.add_argument(
        "--plugins",
        default="minimal",
        help="Plugins to install/merge: all | minimal | none | comma-separated IDs (default: minimal).",
    )
    parser.add_argument(
        "--with-hooks",
        action="store_true",
        help="Also install/merge .agents/hooks.json and .agents/{agents,plugins} blueprints non-destructively (VAULT-SKILL-921-ONLY-01: never syncs .agents/skills).",
    )
    parser.add_argument(
        "--with-css",
        action="store_true",
        help="Also install the 13 curated zero-blur Obsidian CSS snippets into .obsidian/snippets/ (preserves existing files on repatch).",
    )
    parser.add_argument(
        "--raw-mode",
        choices=("hybrid_inplace", "strict_941_raw"),
        default="",
        help="Markdown storage policy recorded in vault-profile.json (default: hybrid_inplace for repatch, strict_941_raw for fresh).",
    )
    parser.add_argument(
        "--tier",
        choices=("starter", "standard", "full"),
        default="",
        help="Deployment tier: starter (beginner minimal Python core + auto Dual Guard hooks), standard (default), or full (auto hub + hooks).",
    )
    parser.add_argument(
        "--device-id",
        default="main-pc",
        help="Device identifier recorded in vault-profile.local.json (e.g. main-pc, nas, cloud, laptop).",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)

    source_root = Path(args.source).resolve() if args.source else Path(__file__).resolve().parents[1]
    raw_target = args.target or os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip() or os.environ.get("VAULT_ROOT", "").strip()
    if not raw_target:
        print("[ERROR] --target <vault_path> is required (or set OBSIDIAN_VAULT_ROOT / VAULT_ROOT).", file=sys.stderr)
        return 2
    target_root = Path(raw_target).resolve()

    if args.list_snapshots:
        snaps = list_snapshots(target_root)
        if args.json:
            print(json.dumps({"ok": True, "target_root": str(target_root), "snapshots": snaps}, indent=2, ensure_ascii=False))
        else:
            if not snaps:
                print(f"No snapshots found under {target_root / SNAPSHOTS_REL}")
            for s in snaps:
                rb = f" [rolled_back={s['rolled_back_at']}]" if s["rolled_back_at"] else ""
                print(f"  {s['snapshot_id']}  mode={s['mode']}  v={s['os_version']}  at={s['created_at']}{rb}")
        return 0

    if args.rollback:
        try:
            res = rollback_snapshot(target_root, args.rollback, dry_run=bool(args.dry_run))
        except (FileNotFoundError, ValueError, OSError) as exc:
            print(f"[ERROR] Rollback failed: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(
                f"[OK] {res['action']} snapshot={res['snapshot_id']} "
                + (
                    f"(would_restore={res['would_restore_files']}, would_remove={res['would_remove_created_files']})"
                    if args.dry_run
                    else f"(restored={res['restored_files']}, removed_created={res['removed_created_files']}, pruned_dirs={res['pruned_empty_dirs']})"
                )
            )
        return 0

    if target_root == source_root:
        print("[ERROR] --target must not be the same directory as --source repository.", file=sys.stderr)
        return 2
    if args.mode in ("repatch", "upgrade") and not target_root.is_dir():
        print(f"[ERROR] Target vault directory does not exist for --mode {args.mode}: {target_root}", file=sys.stderr)
        return 2

    raw_mode = args.raw_mode or ("strict_941_raw" if args.mode == "fresh" else "hybrid_inplace")
    resolved_tier = args.tier
    if not resolved_tier and args.mode == "upgrade":
        prof_file = target_root / PROFILE_REL
        if prof_file.is_file():
            try:
                existing_p = json.loads(_read_bytes_raw_fd(prof_file).decode("utf-8-sig"))
                if isinstance(existing_p, dict) and existing_p.get("tier") in ("starter", "standard", "full"):
                    resolved_tier = str(existing_p["tier"])
            except (OSError, json.JSONDecodeError):
                pass
    resolved_tier = resolved_tier or "standard"
    try:
        plan = build_plan(
            source_root=source_root,
            target_root=target_root,
            mode=args.mode,
            raw_mode=raw_mode,
            with_hub=bool(args.with_hub),
            with_hooks=bool(args.with_hooks),
            plugins_spec=args.plugins,
            with_css=bool(args.with_css),
            tier=resolved_tier,
            device_id=args.device_id,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if not args.apply or args.dry_run:
        summary = _plan_summary(plan)
        if args.json:
            print(json.dumps(summary, indent=2, ensure_ascii=False))
        else:
            print(_format_plan_text(summary))
        return 0

    result = apply_plan(plan)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        c = result["counts"]
        print(
            f"[OK] Applied mode={result['mode']} (raw_mode={result['raw_mode']}) -> {target_root}\n"
            f"     Snapshot ID : {result['snapshot_id']}\n"
            f"     Changes     : create={c['create_file']}, update={c['update_file']}, "
            f"merge={c['merge_file']}, preserved/skip={c['skip_preserved']}\n"
            f"     Rollback    : python -B -X utf8 scripts/repatch_existing_vault.py --target \"{target_root}\" --rollback {result['snapshot_id']}"
        )
        for w in result.get("warnings") or []:
            print(f"     [WARN] {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
