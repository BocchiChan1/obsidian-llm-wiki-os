#!/usr/bin/env python3
"""Spe-Chan AI Markdown Heading & YAML Rule Healer + Multi-Source Trainer.
file_id: "py74b5ac40"

Harvests historical & live Markdown heading/YAML rule violations from:
  1. Live vault `.md` corpus (all domains + protected negative canaries)
  2. Git backup commit history (pre-fix historical violation snapshots)
  3. 921-300.corskill blunder catalogs (recurring AI defect weight priors)

Trains a 3-head sign-constrained L2 Logistic Regression ensemble (`p_safe_to_heal`,
`p_heal_yaml`, `p_heal_heading`) with Leave-One-Zone-Out Cross-Validation (LOZO-CV)
and optional local Ollama Spe-Chan (`qwen3.8-4b`) boundary adjudication.

Performs surgical, specification-only repairs (headings H3~H5 + hierarchical
numbering + YAML double-quoting / list style / dates / deprecated keys / key order /
facet tag atomization) guarded by a mathematical Zero-Content-Loss GUARDIAN gate
and idempotency check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = next(
        (
            p
            for p in _fid_Path(__file__).resolve().parents
            if (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
        ),
        _fid_Path(__file__).resolve().parents[4],
    )
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    _m = _fid_iu.module_from_spec(_sp)
    _fid_sys.modules[_sp.name] = _m
    _sp.loader.exec_module(_m)
    return _m


def _fid_rel(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().rel_dir_by_id(fid, fallback=fallback, vault=vault)


def _fid_name(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().folder_name_by_id(fid, fallback=fallback, vault=vault)


# === [H1: CONSTANTS & SSOT POLICIES] ===

def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def find_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir() or (ep / ".obsidian").is_dir()):  # file-id-bootstrap
                return ep
    here = Path(__file__).resolve()
    for p in (here, *here.parents):
        if _is_vault_root(p):
            return p
    for p in (here, *here.parents):
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path.cwd()


VAULT_ROOT = find_vault_root()
MODEL_OUT_PATH = (
    VAULT_ROOT
    / "900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan.md-rule-healer-model.json"
)
BLUNDERS_DIR = VAULT_ROOT / _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill")
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "qwen3.8-4b:latest"

SKIP_DIRS = frozenset({
    ".git", ".obsidian", ".trash", "node_modules", "__pycache__",
    ".stversions", "localbackup", ".smart-env", ".antigravitycli",
    ".codegraph", ".cursor", ".gemini", ".grok", ".vscode",
    "audit-wt", "_backups", _fid_name("8rhnifpzxq", fallback="914.data"), _fid_name("5tewnjdbnu", fallback="939.logs"), _fid_name("llmwikilog", fallback="949.logs"), _fid_name("fncb0becba", fallback="919.logs"),
})

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

ROOT_PROTECTED_NAMES = frozenset({
    "VAULT.md", "space.md", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "GROK.md", "CODEX.md",
    "CURSOR.md", "OPENCODE.md", "README.md", "SKILL.md",
})

DEPRECATED_REMOVE_KEYS = frozenset({"spaced-repetition", "heading_id"})
DEPRECATED_MIGRATE_TYPE_KEYS = frozenset({"form", "info"})

QUOTE_EXEMPT_SCALAR_KEYS = frozenset({
    "calender", "created_date", "modified_date", "incident_date", "date",
    "created", "updated", "deadline", "due", "scheduled", "last_viewed",
    "view_count", "rating", "priority", "week", "page", "order",
    "pinned", "draft", "publish", "completed", "archived", "zoommap",
    "confidence", "score", "duration", "estimated_min",
})

DATE_ONLY_KEYS = frozenset({"calender"})
DATETIME_KEYS = frozenset({"created_date", "modified_date"})

LIST_KEYS = frozenset({
    "aliases", "type", "tags", "personality", "target", "space",
    "matter", "energy", "method", "ids_outlink", "sources", "cssclasses",
})

EMPTY_OMIT_KEYS = frozenset({
    "type", "category", "target", "space", "personality", "matter",
    "energy", "method", "form", "info", "aliases", "tags", "ids_outlink",
    "sources", "cssclasses",
})

BANNED_TYPES_MAP: dict[str, tuple[str, str | None]] = {
    "theme": ("note", None),
    "analysis": ("note", None),
    "summary": ("note", None),
    "map": ("moc", None),
}

VALID_METHODS = frozenset({
    "comparative", "structural", "causal", "case_study", "empirical",
    "chronological", "critical", "taxonomic", "statistical", "deductive",
    "inductive", "news", "profile", "term", "dic", "spec", "guide",
    "data", "catalog", "qa", "checklist", "lecture", "solution", "review",
})

CANONICAL_YAML_KEY_ORDER_VAULT = (
    "title", "aliases", "description", "file_id", "folder_path",
    "ai_model", "model", "ai-id", "calender", "created_date", "modified_date",
    "incident_date", "type", "personality", "target", "space", "matter", "energy",
    "method", "tags", "status", "priority", "scheduled", "due", "deadline",
    "course", "week", "author", "page", "rating", "date", "period", "subject",
    "cssclasses", "image_url", "sources", "origin_chat", "ids_outlink",
    "view_count", "last_viewed", "digest_write",
)
CANONICAL_YAML_KEY_ORDER_SYSTEM = (
    "title", "aliases", "description", "file_id", "folder_path", "type",
    "ai_model", "model", "ai-id", "calender", "created_date", "modified_date",
    "incident_date", "personality", "target", "space", "matter", "energy",
    "method", "tags", "status", "priority", "scheduled", "due", "deadline",
    "course", "week", "author", "page", "rating", "date", "period", "subject",
    "cssclasses", "image_url", "sources", "origin_chat", "ids_outlink",
    "view_count", "last_viewed", "digest_write",
)
CANONICAL_KEY_RANK_VAULT = {k: i for i, k in enumerate(CANONICAL_YAML_KEY_ORDER_VAULT)}
CANONICAL_KEY_RANK_SYSTEM = {k: i for i, k in enumerate(CANONICAL_YAML_KEY_ORDER_SYSTEM)}
# Core order check keys (ignoring dual-valid placement of `type` before/after dates)
CORE_ORDER_KEYS = (
    "title", "aliases", "file_id", "calender", "created_date", "modified_date",
    "personality", "target", "space", "matter", "energy", "method", "tags",
)
CORE_ORDER_RANK = {k: i for i, k in enumerate(CORE_ORDER_KEYS)}

# Regexes
RE_FENCE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
RE_HEADING = re.compile(r"^(#{1,6})([ \t]+)(.+?)[ \t]*$")
RE_HEADING_NO_SPACE = re.compile(r"^(#{2,6})([^#\s].*?)[ \t]*$")
RE_HEADING_NUM = re.compile(r"^([0-9]+(?:\.[0-9]+)*)\.\s+(.+)$")
RE_HEADING_ID = re.compile(r"\s+\^[A-Za-z0-9_-]+\s*$")
RE_EMOJI_NUM = re.compile(r"^([0-9])\ufe0f?\u20e3\s*(.+)$")
RE_BOLD_WRAP = re.compile(r"^\*\*([^*].*?[^*]|[^*])\*\*$")
RE_YAML_KEY = re.compile(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$")
RE_NUM_OR_BOOL = re.compile(r"^(?:true|false|-?\d+(?:\.\d+)?)$", re.IGNORECASE)
RE_ISO_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})$")
RE_ISO_DATETIME = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2}))?$")
RE_GUARDIAN_HEADING = re.compile(r"보존\s*색인\s*\(GUARDIAN\)", re.IGNORECASE)

FEATURE_NAMES: tuple[str, ...] = (
    # Protection / exemption features
    "f_is_root_agent_ssot",
    "f_is_template_or_hub",
    "f_is_constitution_or_blunder",
    "f_is_oa_location_exempt",
    "f_is_archive_or_session",
    "f_has_syntax_hazard",
    "f_is_daily_or_tasknote",
    "f_is_folder_note",
    "f_code_fence_density",
    # YAML violation features
    "f_yaml_unquoted_scalar",
    "f_yaml_unquoted_list",
    "f_yaml_deprecated_keys",
    "f_yaml_empty_keys",
    "f_yaml_date_bad",
    "f_yaml_scalar_for_list",
    "f_yaml_key_order_drift",
    "f_yaml_facet_or_type_defect",
    # Heading violation features
    "f_heading_forbidden_level",
    "f_heading_numbering_defect",
    "f_heading_skipped_level",
    "f_heading_decoration_defect",
    "f_has_guardian_section",
)

# Prior sign constraints per head (+1 positive, -1 negative, 0 unconstrained)
HEAD_SIGNS: dict[str, dict[str, int]] = {
    "safe_to_heal": {
        "f_is_root_agent_ssot": -1,
        "f_is_template_or_hub": -1,
        "f_is_constitution_or_blunder": -1,
        "f_is_oa_location_exempt": 0,
        "f_is_archive_or_session": -1,
        "f_has_syntax_hazard": -1,
        "f_is_daily_or_tasknote": 0,
        "f_is_folder_note": 0,
        "f_code_fence_density": 0,
        "f_yaml_unquoted_scalar": 1,
        "f_yaml_unquoted_list": 1,
        "f_yaml_deprecated_keys": 1,
        "f_yaml_empty_keys": 1,
        "f_yaml_date_bad": 1,
        "f_yaml_scalar_for_list": 1,
        "f_yaml_key_order_drift": 1,
        "f_yaml_facet_or_type_defect": 1,
        "f_heading_forbidden_level": 1,
        "f_heading_numbering_defect": 1,
        "f_heading_skipped_level": 1,
        "f_heading_decoration_defect": 1,
        "f_has_guardian_section": 0,
    },
    "heal_yaml": {
        "f_is_root_agent_ssot": -1,
        "f_is_template_or_hub": -1,
        "f_is_constitution_or_blunder": -1,
        "f_is_oa_location_exempt": 0,
        "f_is_archive_or_session": -1,
        "f_has_syntax_hazard": -1,
        "f_is_daily_or_tasknote": 0,
        "f_is_folder_note": 0,
        "f_code_fence_density": 0,
        "f_yaml_unquoted_scalar": 1,
        "f_yaml_unquoted_list": 1,
        "f_yaml_deprecated_keys": 1,
        "f_yaml_empty_keys": 1,
        "f_yaml_date_bad": 1,
        "f_yaml_scalar_for_list": 1,
        "f_yaml_key_order_drift": 1,
        "f_yaml_facet_or_type_defect": 1,
        "f_heading_forbidden_level": 0,
        "f_heading_numbering_defect": 0,
        "f_heading_skipped_level": 0,
        "f_heading_decoration_defect": 0,
        "f_has_guardian_section": 0,
    },
    "heal_heading": {
        "f_is_root_agent_ssot": -1,
        "f_is_template_or_hub": -1,
        "f_is_constitution_or_blunder": -1,
        "f_is_oa_location_exempt": -1,
        "f_is_archive_or_session": -1,
        "f_has_syntax_hazard": -1,
        "f_is_daily_or_tasknote": 0,
        "f_is_folder_note": 0,
        "f_code_fence_density": 0,
        "f_yaml_unquoted_scalar": 0,
        "f_yaml_unquoted_list": 0,
        "f_yaml_deprecated_keys": 0,
        "f_yaml_empty_keys": 0,
        "f_yaml_date_bad": 0,
        "f_yaml_scalar_for_list": 0,
        "f_yaml_key_order_drift": 0,
        "f_yaml_facet_or_type_defect": 0,
        "f_heading_forbidden_level": 1,
        "f_heading_numbering_defect": 1,
        "f_heading_skipped_level": 1,
        "f_heading_decoration_defect": 1,
        "f_has_guardian_section": 0,
    },
}


# === [H2: LOW-LEVEL PARSING & HELPER UTILITIES] ===

def sigmoid(z: float) -> float:
    if z >= 35.0:
        return 1.0
    if z <= -35.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def split_inline_comment(raw: str) -> tuple[str, str]:
    """Split a YAML value into (value_part, trailing_comment_with_leading_spaces)."""
    in_s = False
    in_d = False
    esc = False
    for idx, ch in enumerate(raw):
        if esc:
            esc = False
            continue
        if ch == "\\" and in_d:
            esc = True
            continue
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        elif ch == "#" and not in_s and not in_d and (idx == 0 or raw[idx - 1].isspace()):
            val_part = raw[:idx].rstrip()
            ws_start = len(val_part)
            return val_part, raw[ws_start:]
    return raw.rstrip(), ""


def is_double_quoted(raw: str) -> bool:
    val, _ = split_inline_comment(raw.strip())
    if len(val) < 2 or not (val.startswith('"') and val.endswith('"')):
        return False
    inner = val[1:-1]
    escaped = inner.replace('\\"', "")
    return '"' not in escaped and not inner.endswith("\\")


def unquote_yaml_scalar(raw: str) -> str:
    v = raw.strip()
    if len(v) >= 2 and v.startswith('"') and v.endswith('"'):
        return v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(v) >= 2 and v.startswith("'") and v.endswith("'"):
        return v[1:-1].replace("''", "'")
    return v


def double_quote_yaml(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def split_inline_yaml_list(val: str) -> list[str]:
    """Safely split `[a, "b, c", 'd']` respecting quotes."""
    inner = val.strip()[1:-1]
    items: list[str] = []
    cur: list[str] = []
    in_s = False
    in_d = False
    esc = False
    for ch in inner:
        if esc:
            cur.append(ch)
            esc = False
            continue
        if ch == "\\" and in_d:
            cur.append(ch)
            esc = True
            continue
        if ch == "'" and not in_d:
            in_s = not in_s
            cur.append(ch)
        elif ch == '"' and not in_s:
            in_d = not in_d
            cur.append(ch)
        elif ch == "," and not in_s and not in_d:
            tok = "".join(cur).strip()
            if tok:
                items.append(tok)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        items.append(tail)
    return items


def split_frontmatter(text: str) -> tuple[str | None, str, bool]:
    """Return (frontmatter_body_or_None, rest_of_doc, has_unclosed_fm)."""
    norm = text.replace("\r\n", "\n")
    if not norm.startswith("---\n"):
        if norm.strip() == "---":
            return None, norm, True
        return None, norm, False
    lines = norm.split("\n")
    close_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            close_idx = i
            break
    if close_idx is None:
        return None, norm, True
    fm_body = "\n".join(lines[1:close_idx])
    rest = "\n".join(lines[close_idx + 1 :])
    return fm_body, rest, False


def detect_zone(rel_path: str) -> str:
    rel = rel_path.replace("\\", "/")
    if rel.startswith((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/")):
        sub = rel[len((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/")) :]
        return sub.split("/", 1)[0]
    if rel.startswith((_fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill") + "/")):
        return _fid_name("vxfigvmar0", fallback="921.skill")
    if rel.startswith((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/")):
        return _fid_name("llmwikikb1", fallback="942.wiki")
    if rel.startswith((_fid_rel("q0xak1fez2", fallback="900.maintenance") + "/")):
        return _fid_rel("q0xak1fez2", fallback="900.maintenance")
    return rel.split("/", 1)[0]


def classify_protection(rel_path: str) -> dict[str, float]:
    rel = rel_path.replace("\\", "/")
    parts = rel.split("/")
    name = parts[-1]
    low_rel = f"/{rel.lower()}"

    is_root_agent = 1.0 if (name in ROOT_PROTECTED_NAMES or "/.agents/" in low_rel) else 0.0
    is_tmpl_hub = 1.0 if (
        low_rel.startswith("/" + _fid_rel("2qyjuircti", fallback="500.Hub").lower() + "/")
        or low_rel.startswith("/500.hub/")
        or name.startswith(",.tmpl.")
        or name.startswith(",.herdr.share")
        or name.startswith(",.test.")
        or name.startswith(",.tasks.")
    ) else 0.0
    is_const_blunder = 1.0 if (
        "/921-800.ruskill/" in low_rel
        or "/921-500.utrskill/" in low_rel
        or "blunders.md" in name.lower()
    ) else 0.0
    is_oa_loc = 1.0 if ("/312.writing/" in low_rel and name.endswith(".location.md")) else 0.0
    is_archive = 1.0 if (
        any(
            d.lower() in {"archive", "_backups", _fid_name("s7m8k2px4e", fallback="931.session"), _fid_name("laa62tqohp", fallback="932.tasks"), _fid_name("wgw68p7akm", fallback="911.test")}
            or d.lower().startswith(",.past")
            or d.lower().endswith(".past-thing")
            for d in parts[:-1]
        )
        or name.startswith(",.past.")
        or name.startswith(",.past;")
        or "/948.mistake/" in low_rel  # R-FID-EXEMPT: retired-bulkhead-guard
    ) else 0.0
    is_daily_tn = 1.0 if (
        ("/" + _fid_name("0zt7zez7qr", fallback="230.Timeline").lower() + "/") in low_rel
        or ("/" + _fid_name("cknpytvscg", fallback="220.Work").lower() + "/") in low_rel
        or "/220.tasks/" in low_rel
        or name.startswith(",.task.")
        or name.startswith(",tasks")
    ) else 0.0
    parent_name = parts[-2] if len(parts) >= 2 else ""
    is_folder = 1.0 if (parent_name and name == f"{parent_name}.md") else 0.0

    return {
        "f_is_root_agent_ssot": is_root_agent,
        "f_is_template_or_hub": is_tmpl_hub,
        "f_is_constitution_or_blunder": is_const_blunder,
        "f_is_oa_location_exempt": is_oa_loc,
        "f_is_archive_or_session": is_archive,
        "f_is_daily_or_tasknote": is_daily_tn,
        "f_is_folder_note": is_folder,
    }


# === [H3: STRUCTURAL YAML & HEADING AUDIT + FEATURE EXTRACTOR] ===

@dataclass
class YamlBlock:
    key: str
    raw_lines: list[str]
    kind: str  # "scalar", "list", "multiline", "empty", "nested", "comment"
    scalar_val: str = ""
    scalar_comment: str = ""
    list_items: list[tuple[str, str]] = field(default_factory=list)  # (raw_val, trailing_comment)


def parse_yaml_blocks(fm: str) -> list[YamlBlock]:
    """Lossless block parser preserving comments, multiline scalars, and nested maps."""
    lines = fm.split("\n")
    blocks: list[YamlBlock] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            blocks.append(YamlBlock(key="", raw_lines=[line], kind="comment"))
            i += 1
            continue
        if line.startswith((" ", "\t")):
            # Orphan indented line — attach verbatim to previous block if present
            if blocks:
                blocks[-1].raw_lines.append(line)
                blocks[-1].kind = "nested"
            else:
                blocks.append(YamlBlock(key="", raw_lines=[line], kind="comment"))
            i += 1
            continue
        m = RE_YAML_KEY.match(line)
        if not m:
            blocks.append(YamlBlock(key="", raw_lines=[line], kind="comment"))
            i += 1
            continue

        key = m.group(1)
        rhs = m.group(2).strip()
        val_part, comment_part = split_inline_comment(rhs)

        # Multiline block scalar (| or >)
        if val_part in {"|", ">", "|-", ">-", "|+", ">+"}:
            raw_chunk = [line]
            j = i + 1
            while j < n and (not lines[j].strip() or lines[j].startswith((" ", "\t"))):
                raw_chunk.append(lines[j])
                j += 1
            blocks.append(YamlBlock(key=key, raw_lines=raw_chunk, kind="multiline", scalar_val=val_part))
            i = j
            continue

        # Empty RHS -> check following indented lines (list or nested dict)
        if val_part == "":
            raw_chunk = [line]
            j = i + 1
            child_lines: list[str] = []
            while j < n:
                lj = lines[j]
                sj = lj.strip()
                if not sj:
                    # Blank line inside FM: stop if next non-blank is top-level key
                    k = j + 1
                    while k < n and not lines[k].strip():
                        k += 1
                    if k < n and (lines[k].startswith((" ", "\t")) or lines[k].lstrip().startswith("-")):
                        raw_chunk.append(lj)
                        j += 1
                        continue
                    break
                if lj.startswith((" ", "\t")) or sj.startswith("-"):
                    raw_chunk.append(lj)
                    child_lines.append(lj)
                    j += 1
                else:
                    break

            non_comment_children = [c for c in child_lines if c.strip() and not c.strip().startswith("#")]
            if not non_comment_children:
                blocks.append(YamlBlock(key=key, raw_lines=raw_chunk, kind="empty"))
                i = j
                continue

            # Check if every non-comment child is a flat list item `- ...` (and not a nested list-of-dicts `- k: v`)
            all_flat_list = True
            parsed_items: list[tuple[str, str]] = []
            for ch in child_lines:
                sch = ch.strip()
                if not sch or sch.startswith("#"):
                    all_flat_list = False
                    break
                if not sch.startswith("-"):
                    all_flat_list = False
                    break
                after_dash = sch[1:].strip()
                # List of nested maps like `- name: foo` (not wikilinks/URLs/quoted)
                if (
                    after_dash
                    and not after_dash.startswith(('"', "'", "[[", "http"))
                    and re.match(r"^[A-Za-z0-9_-]+\s*:\s*", after_dash)
                ):
                    all_flat_list = False
                    break
                iv, ic = split_inline_comment(after_dash)
                parsed_items.append((iv, ic))

            if all_flat_list:
                blocks.append(
                    YamlBlock(
                        key=key,
                        raw_lines=raw_chunk,
                        kind="list",
                        scalar_comment=comment_part,
                        list_items=parsed_items,
                    )
                )
            else:
                blocks.append(YamlBlock(key=key, raw_lines=raw_chunk, kind="nested"))
            i = j
            continue

        # Inline list `[a, b]`
        if val_part.startswith("[") and val_part.endswith("]"):
            inner_items = split_inline_yaml_list(val_part)
            if not inner_items:
                blocks.append(YamlBlock(key=key, raw_lines=[line], kind="empty", scalar_val="[]"))
            else:
                blocks.append(
                    YamlBlock(
                        key=key,
                        raw_lines=[line],
                        kind="list",
                        scalar_val="__inline__",
                        scalar_comment=comment_part,
                        list_items=[(it, "") for it in inner_items],
                    )
                )
            i += 1
            continue

        # Inline dict `{a: b}`
        if val_part.startswith("{") and val_part.endswith("}"):
            blocks.append(YamlBlock(key=key, raw_lines=[line], kind="nested"))
            i += 1
            continue

        # Plain scalar
        blocks.append(
            YamlBlock(
                key=key,
                raw_lines=[line],
                kind="scalar",
                scalar_val=val_part,
                scalar_comment=comment_part,
            )
        )
        i += 1

    return blocks


def scan_body_structure(body: str) -> tuple[list[dict[str, Any]], bool, int, int]:
    """Scan body lines outside fenced code blocks & HTML comments.

    Returns (headings_list, has_unclosed_fence, fenced_line_count, total_line_count).
    """
    lines = body.split("\n")
    in_fence = False
    fence_char = ""
    fence_len = 0
    in_comment = False
    fenced_lines = 0
    headings: list[dict[str, Any]] = []

    for idx, line in enumerate(lines):
        if in_comment:
            if "-->" in line:
                in_comment = False
            continue

        fm = RE_FENCE.match(line)
        if fm:
            tok = fm.group(2)
            rest = fm.group(3).strip()
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
                fenced_lines += 1
                continue
            if tok[0] == fence_char and len(tok) >= fence_len and not rest:
                in_fence = False
                fenced_lines += 1
                continue

        if in_fence:
            fenced_lines += 1
            continue

        if "<!--" in line:
            after_open = line.split("<!--", 1)[1]
            if "-->" not in after_open:
                in_comment = True
            if line.strip().startswith("<!--"):
                continue

        hm = RE_HEADING.match(line)
        if hm:
            headings.append({
                "idx": idx,
                "level": len(hm.group(1)),
                "spaces": hm.group(2),
                "raw_title": hm.group(3),
                "missing_space": False,
                "raw_line": line,
            })
            continue
        hm_ns = RE_HEADING_NO_SPACE.match(line)
        if hm_ns:
            headings.append({
                "idx": idx,
                "level": len(hm_ns.group(1)),
                "spaces": "",
                "raw_title": hm_ns.group(2),
                "missing_space": True,
                "raw_line": line,
            })

    return headings, in_fence, fenced_lines, max(1, len(lines))


def extract_heading_core_title(raw_title: str) -> tuple[str, list[int] | None, dict[str, bool]]:
    """Extract (core_text, parsed_number_parts_or_None, decoration_flags)."""
    flags = {
        "has_block_id": False,
        "has_bold_wrap": False,
        "has_emoji_num": False,
    }
    t = raw_title.strip()
    if RE_HEADING_ID.search(t):
        flags["has_block_id"] = True
        t = RE_HEADING_ID.sub("", t).strip()
    bm = RE_BOLD_WRAP.match(t)
    if bm:
        flags["has_bold_wrap"] = True
        t = bm.group(1).strip()
    em = RE_EMOJI_NUM.match(t)
    if em:
        flags["has_emoji_num"] = True
        num_digit = int(em.group(1))
        rest = em.group(2).strip()
        # Strip duplicate leading `1. ` if present after emoji
        nm_dup = RE_HEADING_NUM.match(rest)
        if nm_dup:
            return nm_dup.group(2).strip(), [int(x) for x in nm_dup.group(1).split(".")], flags
        return rest, [num_digit], flags

    nm = RE_HEADING_NUM.match(t)
    if nm:
        parts = [int(x) for x in nm.group(1).split(".")]
        return nm.group(2).strip(), parts, flags
    return t, None, flags


def audit_document(text: str, rel_path: str) -> dict[str, Any]:
    """Run full SSOT YAML + Heading violation audit & extract 22 Spe-Chan features."""
    prot = classify_protection(rel_path)
    fm, body, unclosed_fm = split_frontmatter(text)
    headings, unclosed_fence, fenced_lines, total_lines = scan_body_structure(body)

    violations: list[str] = []
    yaml_viols: list[str] = []
    heading_viols: list[str] = []

    has_syntax_hazard = 1.0 if (unclosed_fm or unclosed_fence or "\ufffd" in text) else 0.0

    # --- YAML audit ---
    f_unq_scalar = 0.0
    f_unq_list = 0.0
    f_dep_keys = 0.0
    f_empty_keys = 0.0
    f_date_bad = 0.0
    f_scalar_list = 0.0
    f_key_order = 0.0
    f_facet_type = 0.0

    if fm is not None:
        blocks = parse_yaml_blocks(fm)
        top_keys = [b.key for b in blocks if b.key]
        key_set = set(top_keys)
        core_ranks = [CORE_ORDER_RANK[k] for k in top_keys if k in CORE_ORDER_RANK]
        if core_ranks != sorted(core_ranks):
            yaml_viols.append("yaml:key_order_drift")
            f_key_order = 1.0

        for b in blocks:
            if not b.key:
                continue
            k = b.key
            if k in DEPRECATED_REMOVE_KEYS:
                yaml_viols.append(f"yaml:deprecated_{k}")
                f_dep_keys = 1.0
            elif k in DEPRECATED_MIGRATE_TYPE_KEYS:
                yaml_viols.append(f"yaml:deprecated_{k}")
                f_dep_keys = 1.0
            elif k == "category" and "personality" in key_set:
                yaml_viols.append("yaml:deprecated_category")
                f_dep_keys = 1.0

            if b.kind == "empty":
                if k in EMPTY_OMIT_KEYS:
                    yaml_viols.append("yaml:empty_key")
                    f_empty_keys = 1.0
                continue

            if b.kind == "scalar":
                v = b.scalar_val
                if v in {'""', "''"} and k in EMPTY_OMIT_KEYS:
                    yaml_viols.append("yaml:empty_key")
                    f_empty_keys = 1.0
                    continue
                if k in LIST_KEYS:
                    yaml_viols.append("yaml:scalar_for_list")
                    f_scalar_list = 1.0
                if k in DATE_ONLY_KEYS:
                    uv = unquote_yaml_scalar(v)
                    if is_double_quoted(v) or not RE_ISO_DATE.match(uv):
                        yaml_viols.append("yaml:date_bad_format")
                        f_date_bad = 1.0
                elif k in DATETIME_KEYS:
                    uv = unquote_yaml_scalar(v)
                    if is_double_quoted(v) or RE_ISO_DATE.match(uv) or (" " in uv and RE_ISO_DATETIME.match(uv)):
                        yaml_viols.append("yaml:datetime_bad_format")
                        f_date_bad = 1.0
                elif k in {"title", "file_id"}:
                    if not is_double_quoted(v):
                        yaml_viols.append(f"yaml:{k}_unquoted")
                        f_unq_scalar = 1.0
                elif k not in QUOTE_EXEMPT_SCALAR_KEYS:
                    if (
                        not is_double_quoted(v)
                        and not RE_NUM_OR_BOOL.match(v)
                        and not RE_ISO_DATE.match(v)
                        and not RE_ISO_DATETIME.match(v)
                    ):
                        yaml_viols.append("yaml:scalar_unquoted")
                        f_unq_scalar = 1.0
            elif b.kind == "list":
                if b.scalar_val == "__inline__":
                    yaml_viols.append("yaml:inline_list_style")
                    f_unq_list = 1.0
                seen_vals: set[str] = set()
                for iv, _ic in b.list_items:
                    if iv and not is_double_quoted(iv) and not RE_NUM_OR_BOOL.match(iv):
                        yaml_viols.append("yaml:list_item_unquoted")
                        f_unq_list = 1.0
                    uv = unquote_yaml_scalar(iv)
                    if uv in seen_vals and k in {"tags", "aliases", "ids_outlink"}:
                        yaml_viols.append("yaml:duplicate_list_item")
                        f_facet_type = 1.0
                    seen_vals.add(uv)
                    if k == "tags":
                        if (uv.startswith("matter/") or uv.startswith("energy/")) and "_" in uv.split("/", 1)[1]:
                            yaml_viols.append("yaml:facet_tag_underscore")
                            f_facet_type = 1.0
                if k == "type":
                    raw_types = [unquote_yaml_scalar(iv).lower() for iv, _ in b.list_items if iv]
                    if len(raw_types) > 1:
                        yaml_viols.append("yaml:multi_type")
                        f_facet_type = 1.0
                    if any(tv in BANNED_TYPES_MAP for tv in raw_types):
                        yaml_viols.append("yaml:banned_type_value")
                        f_facet_type = 1.0

    # --- Heading audit ---
    f_h_forbid = 0.0
    f_h_num = 0.0
    f_h_skip = 0.0
    f_h_deco = 0.0
    f_has_guardian = 0.0

    is_oa_exempt = prot["f_is_oa_location_exempt"] > 0.5
    last_level: int | None = None
    last_h3 = 0
    cur_h3: int | None = None
    cur_h4: int | None = None
    last_h4 = 0
    last_h5 = 0

    for h in headings:
        lvl = h["level"]
        if RE_GUARDIAN_HEADING.search(h["raw_title"]):
            f_has_guardian = 1.0

        if h["missing_space"] or len(h["spaces"]) > 1 or "\t" in h["spaces"]:
            heading_viols.append("heading:space_defect")
            f_h_deco = 1.0

        _core, parts, dflags = extract_heading_core_title(h["raw_title"])
        if any(dflags.values()):
            heading_viols.append("heading:decoration_defect")
            f_h_deco = 1.0

        if (lvl == 1 and not is_oa_exempt) or lvl == 2 or lvl == 6:
            heading_viols.append(f"heading:forbidden_h{lvl}")
            f_h_forbid = 1.0

        if last_level is not None and lvl > last_level + 1 and lvl >= 4:
            heading_viols.append("heading:skipped_level")
            f_h_skip = 1.0
        last_level = lvl

        if parts is not None and not RE_GUARDIAN_HEADING.search(h["raw_title"]):
            if lvl == 3:
                if len(parts) != 1 or parts[0] == 0 or (last_h3 > 0 and parts[0] != last_h3 + 1):
                    heading_viols.append("heading:h3_num_defect")
                    f_h_num = 1.0
                cur_h3 = parts[0]
                last_h3 = parts[0]
                cur_h4 = None
                last_h4 = 0
                last_h5 = 0
            elif lvl == 4 and cur_h3 is not None:
                if len(parts) != 2 or parts[0] != cur_h3 or (last_h4 > 0 and parts[1] != last_h4 + 1):
                    heading_viols.append("heading:h4_num_defect")
                    f_h_num = 1.0
                if len(parts) >= 2:
                    cur_h4 = parts[1]
                    last_h4 = parts[1]
                    last_h5 = 0
            elif lvl == 5 and cur_h3 is not None and cur_h4 is not None:
                if (
                    len(parts) != 3
                    or parts[0] != cur_h3
                    or parts[1] != cur_h4
                    or (last_h5 > 0 and parts[2] != last_h5 + 1)
                ):
                    heading_viols.append("heading:h5_num_defect")
                    f_h_num = 1.0
                if len(parts) >= 3:
                    last_h5 = parts[2]

    violations = sorted(set(yaml_viols + heading_viols))
    feats: dict[str, float] = {
        **prot,
        "f_has_syntax_hazard": has_syntax_hazard,
        "f_code_fence_density": round(min(1.0, fenced_lines / float(total_lines)), 4),
        "f_yaml_unquoted_scalar": f_unq_scalar,
        "f_yaml_unquoted_list": f_unq_list,
        "f_yaml_deprecated_keys": f_dep_keys,
        "f_yaml_empty_keys": f_empty_keys,
        "f_yaml_date_bad": f_date_bad,
        "f_yaml_scalar_for_list": f_scalar_list,
        "f_yaml_key_order_drift": f_key_order,
        "f_yaml_facet_or_type_defect": f_facet_type,
        "f_heading_forbidden_level": f_h_forbid,
        "f_heading_numbering_defect": f_h_num,
        "f_heading_skipped_level": f_h_skip,
        "f_heading_decoration_defect": f_h_deco,
        "f_has_guardian_section": f_has_guardian,
    }
    return {
        "rel": rel_path.replace("\\", "/"),
        "zone": detect_zone(rel_path),
        "features": feats,
        "violations": violations,
        "yaml_violations": sorted(set(yaml_viols)),
        "heading_violations": sorted(set(heading_viols)),
        "has_frontmatter": fm is not None,
        "heading_count": len(headings),
    }


# === [H4: SURGICAL ZERO-CONTENT-LOSS RULE HEALER] ===

def _format_scalar_value(key: str, raw_val: str) -> str:
    v = raw_val.strip()
    uv = unquote_yaml_scalar(v)

    if key in DATE_ONLY_KEYS:
        dm = RE_ISO_DATETIME.match(uv)
        if dm:
            return dm.group(1)
        if RE_ISO_DATE.match(uv):
            return uv
        return uv if not any(c in uv for c in ':#[]{},') else double_quote_yaml(uv)

    if key in DATETIME_KEYS:
        if RE_ISO_DATE.match(uv):
            return f"{uv}T00:00"
        dm = RE_ISO_DATETIME.match(uv)
        if dm:
            return f"{dm.group(1)}T{dm.group(2)}"
        return uv

    if key in {"title", "file_id"}:
        return double_quote_yaml(uv)

    if key in QUOTE_EXEMPT_SCALAR_KEYS:
        if RE_NUM_OR_BOOL.match(uv) or RE_ISO_DATE.match(uv) or RE_ISO_DATETIME.match(uv):
            return uv
        return double_quote_yaml(uv)

    if RE_NUM_OR_BOOL.match(v) or RE_ISO_DATE.match(v) or RE_ISO_DATETIME.match(v):
        return v
    return double_quote_yaml(uv)


def _format_list_item(key: str, raw_val: str) -> list[str]:
    uv = unquote_yaml_scalar(raw_val)
    if not uv:
        return []
    if key == "tags":
        # Atomize matter/a_b and energy/a_b per M-05.04 / M-05.08 (preserve target/* underscores!)
        for prefix in ("matter/", "energy/"):
            if uv.startswith(prefix):
                slug = uv[len(prefix) :]
                if "_" in slug:
                    parts = [p for p in re.split(r"[_-]+", slug) if p]
                    if parts:
                        return [double_quote_yaml(f"{prefix}{p}") for p in parts]
    if RE_NUM_OR_BOOL.match(raw_val.strip()) and key not in LIST_KEYS:
        return [raw_val.strip()]
    return [double_quote_yaml(uv)]


def heal_yaml_frontmatter(fm: str, *, is_daily_or_tasknote: bool = False) -> tuple[str, list[str]]:
    """Surgically normalize YAML frontmatter rules while preserving all user data."""
    blocks = parse_yaml_blocks(fm)
    actions: list[str] = []

    present_keys = {b.key for b in blocks if b.key}
    extra_methods: list[str] = []
    migrated_types: list[str] = []

    rebuilt: list[tuple[str, list[str]]] = []
    leading_comments: list[str] = []

    for b in blocks:
        if b.kind == "comment":
            if not rebuilt:
                leading_comments.extend(b.raw_lines)
            else:
                rebuilt[-1][1].extend(b.raw_lines)
            continue

        k = b.key
        # Remove deprecated keys safely
        if k in DEPRECATED_REMOVE_KEYS:
            actions.append(f"yaml:removed_{k}")
            continue

        if k in DEPRECATED_MIGRATE_TYPE_KEYS:
            vals: list[str] = []
            if b.kind == "scalar" and b.scalar_val not in {'""', "''", "[]"}:
                vals = [unquote_yaml_scalar(b.scalar_val)]
            elif b.kind == "list":
                vals = [unquote_yaml_scalar(iv) for iv, _ in b.list_items if iv]
            for v in vals:
                vl = v.lower()
                if vl in VALID_METHODS:
                    extra_methods.append(vl)
                    migrated_types.append("note")
                elif vl in BANNED_TYPES_MAP:
                    mt, mm = BANNED_TYPES_MAP[vl]
                    migrated_types.append(mt)
                    if mm:
                        extra_methods.append(mm)
                elif v:
                    migrated_types.append(v)
            actions.append(f"yaml:migrated_{k}")
            continue

        if k == "category" and "personality" in present_keys:
            actions.append("yaml:removed_retired_category")
            continue

        if b.kind == "empty":
            if k in EMPTY_OMIT_KEYS and not (is_daily_or_tasknote and k in {"tags", "aliases"}):
                actions.append(f"yaml:omitted_empty_{k}")
                continue
            rebuilt.append((k, list(b.raw_lines)))
            continue

        if b.kind in {"multiline", "nested"}:
            rebuilt.append((k, list(b.raw_lines)))
            continue

        if b.kind == "scalar":
            if b.scalar_val in {'""', "''"} and k in EMPTY_OMIT_KEYS:
                actions.append(f"yaml:omitted_empty_{k}")
                continue
            if k in LIST_KEYS:
                items = _format_list_item(k, b.scalar_val)
                if k == "type":
                    items, add_m = _normalize_type_items([unquote_yaml_scalar(x) for x in items])
                    extra_methods.extend(add_m)
                out_lines = [f"{k}:"] + [f"  - {it}" for it in items]
                rebuilt.append((k, out_lines))
                actions.append(f"yaml:wrapped_list_{k}")
                continue
            new_val = _format_scalar_value(k, b.scalar_val)
            new_line = f"{k}: {new_val}{b.scalar_comment}"
            if new_line != b.raw_lines[0]:
                actions.append(f"yaml:normalized_scalar_{k}")
            rebuilt.append((k, [new_line]))
            continue

        if b.kind == "list":
            out_items: list[tuple[str, str]] = []
            seen_dedup: set[str] = set()
            for iv, ic in b.list_items:
                if not iv:
                    continue
                expanded = _format_list_item(k, iv)
                for fmt_val in expanded:
                    dedup_key = unquote_yaml_scalar(fmt_val)
                    if k in {"tags", "aliases", "ids_outlink"} and dedup_key in seen_dedup:
                        actions.append(f"yaml:dedup_{k}")
                        continue
                    seen_dedup.add(dedup_key)
                    out_items.append((fmt_val, ic))
            if not out_items:
                if k in EMPTY_OMIT_KEYS:
                    actions.append(f"yaml:omitted_empty_{k}")
                    continue
                rebuilt.append((k, list(b.raw_lines)))
                continue
            if k == "type":
                raw_type_vals = [unquote_yaml_scalar(x) for x, _ in out_items]
                norm_types, add_m = _normalize_type_items(raw_type_vals)
                extra_methods.extend(add_m)
                out_items = [(t, "") for t in norm_types]

            header = f"{k}:{b.scalar_comment}" if b.scalar_comment else f"{k}:"
            out_lines = [header] + [f"  - {val}{ic}" for val, ic in out_items]
            if out_lines != b.raw_lines:
                actions.append(f"yaml:normalized_list_{k}")
            rebuilt.append((k, out_lines))

    # Inject migrated type if `type` did not exist yet
    rebuilt_keys = {k for k, _ in rebuilt}
    if migrated_types and "type" not in rebuilt_keys:
        norm_t, add_m = _normalize_type_items(migrated_types)
        extra_methods.extend(add_m)
        rebuilt.append(("type", ["type:"] + [f"  - {t}" for t in norm_t]))
        rebuilt_keys.add("type")

    # Preserve extracted valid methods into `method:` so zero metadata is lost!
    if extra_methods:
        dedup_m: list[str] = []
        for m in extra_methods:
            if m not in dedup_m:
                dedup_m.append(m)
        if "method" in rebuilt_keys:
            for idx, (k, lines) in enumerate(rebuilt):
                if k == "method":
                    existing_vals = {
                        unquote_yaml_scalar(split_inline_comment(ln.strip()[1:].strip())[0])
                        for ln in lines[1:]
                        if ln.strip().startswith("-")
                    }
                    new_lines = list(lines)
                    for m in dedup_m:
                        if m not in existing_vals:
                            new_lines.append(f"  - {double_quote_yaml(m)}")
                    rebuilt[idx] = (k, new_lines)
                    break
        else:
            rebuilt.append(("method", ["method:"] + [f"  - {double_quote_yaml(m)}" for m in dedup_m]))

    # Canonical key order sort ONLY when core order drifted (preserves valid vault/system dual placement of `type`)
    before_order = [k for k, _ in rebuilt]
    core_before = [CORE_ORDER_RANK[k] for k in before_order if k in CORE_ORDER_RANK]
    if core_before != sorted(core_before):
        # Preserve system frame placement if `type` was already before `calender`, else use vault frame order
        use_system_rank = (
            "type" in before_order
            and "calender" in before_order
            and before_order.index("type") < before_order.index("calender")
        )
        rank_map = CANONICAL_KEY_RANK_SYSTEM if use_system_rank else CANONICAL_KEY_RANK_VAULT
        indexed = list(enumerate(rebuilt))
        indexed.sort(
            key=lambda pair: (
                rank_map.get(pair[1][0], 10000 + pair[0]),
                pair[0],
            )
        )
        ordered = [pair[1] for pair in indexed]
        if [k for k, _ in ordered] != before_order:
            actions.append("yaml:reordered_keys")
    else:
        ordered = rebuilt

    final_lines: list[str] = list(leading_comments)
    for _k, lines in ordered:
        final_lines.extend(lines)
    return "\n".join(final_lines), sorted(set(actions))


def _normalize_type_items(vals: list[str]) -> tuple[list[str], list[str]]:
    """Enforce single canonical `type:` value without losing method/role metadata."""
    cleaned: list[str] = []
    extracted_methods: list[str] = []
    for raw in vals:
        v = raw.strip()
        if not v:
            continue
        vl = v.lower()
        if vl in BANNED_TYPES_MAP:
            mapped_t, mapped_m = BANNED_TYPES_MAP[vl]
            cleaned.append(mapped_t)
            if mapped_m:
                extracted_methods.append(mapped_m)
        elif vl in VALID_METHODS and len(vals) > 1:
            extracted_methods.append(vl)
        else:
            cleaned.append(v)

    if not cleaned:
        cleaned = ["note"]
    # Keep single canonical type (dedup, preferring non-'note' system roles only if single, else 'note')
    uniq: list[str] = []
    for c in cleaned:
        if c not in uniq:
            uniq.append(c)
    if len(uniq) > 1:
        if "note" in uniq:
            chosen = "note"
            for other in uniq:
                if other != "note" and other.lower() in VALID_METHODS:
                    extracted_methods.append(other.lower())
        else:
            chosen = uniq[0]
        uniq = [chosen]
    return [double_quote_yaml(uniq[0])], extracted_methods


def heal_markdown_headings(body: str, *, is_oa_location: bool = False) -> tuple[str, list[str]]:
    """Surgically fix heading levels (H3~H5), skipped levels, decorations, and numbering.

    NEVER modifies any non-heading line, fenced code block, HTML comment, or heading prose text.
    """
    headings, unclosed_fence, _, _ = scan_body_structure(body)
    if unclosed_fence or not headings:
        return body, []

    actions: list[str] = []
    lines = body.split("\n")

    # Step 1: Compute safe level mapping into [3, 4, 5] (keeping OA location's first H1 exempt)
    active_headings = [
        h for h in headings
        if not (is_oa_location and h["level"] == 1 and h["idx"] == headings[0]["idx"])
    ]
    if not active_headings:
        return body, []

    distinct_levels = sorted({h["level"] for h in active_headings})
    min_lv = distinct_levels[0]
    max_lv = distinct_levels[-1]

    level_map: dict[int, int] = {lv: lv for lv in distinct_levels}
    if min_lv < 3 or max_lv > 5:
        shift = max(0, 3 - min_lv)
        if max_lv + shift <= 5:
            for lv in distinct_levels:
                level_map[lv] = min(5, max(3, lv + shift))
        else:
            # Smoothly compress ordered levels into [3, 4, 5] preserving parent/child order
            for rank, lv in enumerate(distinct_levels):
                level_map[lv] = min(5, 3 + rank)
        actions.append("heading:level_normalized_h3_h5")

    # Step 2: Apply mapped levels + eliminate skipped levels (H3 -> H5 becomes H3 -> H4)
    planned_levels: list[int] = []
    prev_lvl: int | None = None
    for h in headings:
        if is_oa_location and h["level"] == 1 and h["idx"] == headings[0]["idx"]:
            planned_levels.append(1)
            prev_lvl = 1
            continue
        new_lv = level_map[h["level"]]
        if prev_lvl is not None and prev_lvl >= 3 and new_lv > prev_lvl + 1:
            new_lv = prev_lvl + 1
            actions.append("heading:fixed_skipped_level")
        planned_levels.append(new_lv)
        prev_lvl = new_lv

    # Step 3: Determine whether document uses numbered headings at each level
    parsed_info = [extract_heading_core_title(h["raw_title"]) for h in headings]
    numbered_h3_count = sum(
        1
        for lv, (core, parts, _) in zip(planned_levels, parsed_info)
        if lv == 3 and parts is not None and not RE_GUARDIAN_HEADING.search(core)
    )
    h3_uses_numbers = numbered_h3_count >= 1

    # Step 4: Reconstruct heading lines with strict title-text preservation
    cur_h3 = 0
    cur_h4 = 0
    cur_h5 = 0

    for h, new_lv, (core_text, orig_parts, dflags) in zip(headings, planned_levels, parsed_info):
        idx = h["idx"]
        is_guardian = bool(RE_GUARDIAN_HEADING.search(h["raw_title"]))

        if is_oa_location and new_lv == 1:
            continue

        if h["missing_space"] or len(h["spaces"]) > 1 or "\t" in h["spaces"]:
            actions.append("heading:fixed_space")
        if dflags["has_block_id"]:
            actions.append("heading:removed_block_id")
        if dflags["has_bold_wrap"]:
            actions.append("heading:removed_bold_wrap")
        if dflags["has_emoji_num"]:
            actions.append("heading:replaced_emoji_num")

        if is_guardian:
            # GUARDIAN section heading: keep exact title, only ensure legal level (H4) & clean space
            new_line = f"{'#' * new_lv} {core_text}"
        elif new_lv == 3:
            if orig_parts is not None or (h3_uses_numbers and orig_parts is not None):
                cur_h3 += 1
                cur_h4 = 0
                cur_h5 = 0
                new_line = f"### {cur_h3}. {core_text}"
                if orig_parts != [cur_h3]:
                    actions.append("heading:fixed_h3_numbering")
            else:
                cur_h4 = 0
                cur_h5 = 0
                new_line = f"### {core_text}"
        elif new_lv == 4:
            if orig_parts is not None and cur_h3 > 0:
                cur_h4 += 1
                cur_h5 = 0
                new_line = f"#### {cur_h3}.{cur_h4}. {core_text}"
                if orig_parts != [cur_h3, cur_h4]:
                    actions.append("heading:fixed_h4_numbering")
            elif orig_parts is not None:
                cur_h4 += 1
                cur_h5 = 0
                new_line = f"#### {cur_h4}. {core_text}"
            else:
                new_line = f"#### {core_text}"
        else:  # new_lv == 5
            if orig_parts is not None and cur_h3 > 0 and cur_h4 > 0:
                cur_h5 += 1
                new_line = f"##### {cur_h3}.{cur_h4}.{cur_h5}. {core_text}"
                if orig_parts != [cur_h3, cur_h4, cur_h5]:
                    actions.append("heading:fixed_h5_numbering")
            elif orig_parts is not None:
                cur_h5 += 1
                num_str = ".".join(str(x) for x in orig_parts)
                new_line = f"##### {num_str}. {core_text}"
            else:
                new_line = f"##### {core_text}"

        if new_line != lines[idx]:
            lines[idx] = new_line

    return "\n".join(lines), sorted(set(actions))


RE_SOURCES_HEADING = re.compile(r"^#{3,5}\s+(?:\d+\.\s+)?(?:출처|sources|참고\s*자료|references)\b", re.IGNORECASE)
RE_NUMBERED_URL_ITEM = re.compile(r"^([ \t]*)\d+\.[ \t]+(\[.+?\]\(https?://.+)$")
RE_TABLE_SEP_ROW = re.compile(r"^([ \t]*\|)([ \t:|-]+)(\|[ \t]*)$")


def heal_ruskill_extended_format(body: str) -> tuple[str, list[str]]:
    """Extended ruskill surgical formatters (zero prose change, outside fences/comments):
      - E1 (M-06.11 ,.ruskill.format.table): `|---|---|` -> `|:---|:---|` (preserves `:---:` / `---:`)
      - E2 (M-06.01 §2.6 출처/sources): `1. [Title](https://...)` -> `- [Title](https://...)`
    """
    lines = body.split("\n")
    in_fence = False
    fence_char = ""
    fence_len = 0
    in_comment = False
    in_sources = False
    actions: list[str] = []

    for idx, line in enumerate(lines):
        if in_comment:
            if "-->" in line:
                in_comment = False
            continue
        fm = RE_FENCE.match(line)
        if fm:
            tok = fm.group(2)
            rest = fm.group(3).strip()
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
                continue
            if tok[0] == fence_char and len(tok) >= fence_len and not rest:
                in_fence = False
                continue
        if in_fence:
            continue
        if "<!--" in line:
            after_open = line.split("<!--", 1)[1]
            if "-->" not in after_open:
                in_comment = True
            if line.strip().startswith("<!--"):
                continue

        if RE_SOURCES_HEADING.match(line):
            in_sources = True
            continue
        if line.startswith("###"):
            in_sources = False

        # E2: Sources numbered URL -> bullet URL
        if in_sources:
            um = RE_NUMBERED_URL_ITEM.match(line)
            if um:
                lines[idx] = f"{um.group(1)}- {um.group(2)}"
                actions.append("ruskill:sources_numbered_to_bullet")
                continue

        # E1: Unaligned table separator row directly below a pipe-header row
        if idx > 0 and "|" in lines[idx - 1]:
            tm = RE_TABLE_SEP_ROW.match(line)
            if tm:
                cells = tm.group(2).split("|")
                if all(re.match(r"^[ \t]*:?-{3,}:?[ \t]*$", c) for c in cells):
                    new_cells: list[str] = []
                    changed_row = False
                    for c in cells:
                        sc = c.strip()
                        if sc.startswith(":") or sc.endswith(":"):
                            new_cells.append(sc)
                        else:
                            new_cells.append(f":{sc}")
                            changed_row = True
                    if changed_row:
                        lines[idx] = f"{tm.group(1)}{'|'.join(new_cells)}{tm.group(3)}"
                        actions.append("ruskill:table_align_left_colon")

    return "\n".join(lines), sorted(set(actions))


def _is_safe_extended_line_pair(line_b: str, line_a: str) -> bool:
    """Verify a non-heading line changed ONLY via legal E1 table-colon or E2 sources-bullet."""
    um = RE_NUMBERED_URL_ITEM.match(line_b)
    if um and line_a == f"{um.group(1)}- {um.group(2)}":
        return True
    tb = RE_TABLE_SEP_ROW.match(line_b)
    ta = RE_TABLE_SEP_ROW.match(line_a)
    if tb and ta:
        cb = [c.strip().lstrip(":") for c in tb.group(2).split("|")]
        ca = [c.strip().lstrip(":") for c in ta.group(2).split("|")]
        if len(cb) == len(ca) and all(re.match(r"^-{3,}:?$", x) for x in cb) and cb == ca:
            return True
    return False


def verify_zero_content_loss(
    before: str,
    after: str,
    *,
    allow_extended_ruskill: bool = False,
) -> tuple[bool, list[str]]:
    """Hard mathematical GUARDIAN verifier proving 0 bytes of content/prose were lost."""
    reasons: list[str] = []
    fm_b, body_b, _ = split_frontmatter(before)
    fm_a, body_a, _ = split_frontmatter(after)

    # G1: Every non-heading body line must be 100% byte-for-byte identical!
    hb, _, _, _ = scan_body_structure(body_b)
    ha, _, _, _ = scan_body_structure(body_a)
    lines_b = body_b.split("\n")
    lines_a = body_a.split("\n")

    if len(lines_b) != len(lines_a):
        reasons.append(f"G1_line_count_mismatch:{len(lines_b)}!={len(lines_a)}")
    else:
        hb_idx = {h["idx"] for h in hb}
        ha_idx = {h["idx"] for h in ha}
        if hb_idx != ha_idx:
            reasons.append("G1_heading_line_indices_shifted")
        else:
            for i in range(len(lines_b)):
                if i not in hb_idx and lines_b[i] != lines_a[i]:
                    if allow_extended_ruskill and _is_safe_extended_line_pair(lines_b[i], lines_a[i]):
                        continue
                    reasons.append(f"G1_body_prose_modified_line_{i + 1}")
                    break

    # G2: Every heading's core prose title must be 100% identical!
    if len(hb) != len(ha):
        reasons.append(f"G2_heading_count_mismatch:{len(hb)}!={len(ha)}")
    else:
        for h1, h2 in zip(hb, ha):
            c1, _, _ = extract_heading_core_title(h1["raw_title"])
            c2, _, _ = extract_heading_core_title(h2["raw_title"])
            if c1 != c2:
                reasons.append(f"G2_heading_text_altered:'{c1}'!='{c2}'")
                break

    # G3: GUARDIAN index section preserved verbatim
    if "보존 색인 (GUARDIAN)" in body_b and "보존 색인 (GUARDIAN)" not in body_a:
        reasons.append("G3_guardian_index_lost")

    # G4: Non-deprecated, non-empty YAML custom keys preserved
    if fm_b is not None and fm_a is not None:
        kb = {
            b.key
            for b in parse_yaml_blocks(fm_b)
            if b.key
            and b.kind != "empty"
            and b.scalar_val not in {'""', "''", "[]"}
            and b.key not in DEPRECATED_REMOVE_KEYS
            and b.key not in DEPRECATED_MIGRATE_TYPE_KEYS
            and b.key != "category"
        }
        ka = {b.key for b in parse_yaml_blocks(fm_a) if b.key}
        missing_keys = sorted(kb - ka)
        if missing_keys:
            reasons.append(f"G4_yaml_keys_lost:{','.join(missing_keys)}")
    elif fm_b is not None and fm_a is None:
        reasons.append("G4_frontmatter_destroyed")

    # G5: Zero replacement corruption characters introduced
    if "\ufffd" in after and "\ufffd" not in before:
        reasons.append("G5_utf8_corruption_introduced")

    return len(reasons) == 0, reasons


# === [H5: SPE-CHAN AI 3-HEAD L2 LOGISTIC MODEL & OPTIONAL OLLAMA JUDGE] ===

def fit_l2_logistic(
    samples: list[tuple[dict[str, float], int, float]],
    signs: dict[str, int],
    l2_lambda: float = 0.25,
    lr: float = 0.45,
    epochs: int = 520,
) -> tuple[dict[str, float], float]:
    """Train sign-constrained L2-regularized logistic regression head with inverse-frequency
    rare-violation balancing and exact sufficient-statistics compaction.
    """
    n_feats = len(FEATURE_NAMES)
    sign_vec = [signs.get(n, 0) for n in FEATURE_NAMES]
    w_vec = [
        3.2 if s > 0 else (-12.0 if s < 0 else 0.0)
        for s in sign_vec
    ]
    bias = -2.0

    # Pass 1: Compute per-feature positive support so rare 100%-definite rule violations
    # (e.g., skipped_level [8 files], datetime_bad [33 files]) are never crushed below |bias|!
    pos_support = [0.0] * n_feats
    for feats, y, _sw in samples:
        if y:
            for idx, n in enumerate(FEATURE_NAMES):
                if sign_vec[idx] > 0 and feats.get(n, 0.0) > 0.0:
                    pos_support[idx] += 1.0

    bucket_pos: dict[tuple[float, ...], float] = {}
    bucket_neg: dict[tuple[float, ...], float] = {}
    feat_mass = [0.0] * n_feats
    total_sw = 0.0
    for feats, y, base_sw in samples:
        sig = tuple(round(feats.get(n, 0.0), 2) for n in FEATURE_NAMES)
        sw = base_sw
        if y:
            active_pos_supports = [
                pos_support[idx]
                for idx, fv in enumerate(sig)
                if sign_vec[idx] > 0 and fv > 0.0
            ]
            if active_pos_supports:
                rarest = min(active_pos_supports)
                sw *= min(18.0, math.sqrt(1200.0 / max(1.0, rarest)))
        else:
            # Also upweight protected-negative signatures so safety shields dominate!
            if any(sign_vec[idx] < 0 and fv > 0.0 for idx, fv in enumerate(sig)):
                sw *= 4.0
        total_sw += sw
        if y:
            bucket_pos[sig] = bucket_pos.get(sig, 0.0) + sw
        else:
            bucket_neg[sig] = bucket_neg.get(sig, 0.0) + sw
        for idx, fv in enumerate(sig):
            if fv > 0.0:
                feat_mass[idx] += sw * fv
    total_sw = total_sw or 1.0

    unique_sigs = sorted(set(bucket_pos.keys()) | set(bucket_neg.keys()))
    compact: list[tuple[list[tuple[int, float]], float, float]] = []
    for sig in unique_sigs:
        nz = [(idx, fv) for idx, fv in enumerate(sig) if fv != 0.0 and sign_vec[idx] != 0]
        w_pos = bucket_pos.get(sig, 0.0)
        w_neg = bucket_neg.get(sig, 0.0)
        compact.append((nz, w_pos, w_pos + w_neg))

    eff_denoms = [max(8.0, min(total_sw, m * 1.8 + 8.0)) for m in feat_mass]
    reg_denoms = [max(60.0, d * 2.5) for d in eff_denoms]

    for _ in range(epochs):
        grad_w = [0.0] * n_feats
        grad_b = 0.0
        for nz, w_pos, w_tot in compact:
            z = bias
            for idx, fv in nz:
                z += w_vec[idx] * fv
            p = sigmoid(z)
            err = p * w_tot - w_pos
            grad_b += err
            for idx, fv in nz:
                grad_w[idx] += err * fv
        bias -= lr * (grad_b / total_sw)
        bias = max(-2.6, min(-1.4, bias))
        for idx in range(n_feats):
            s = sign_vec[idx]
            if s == 0:
                w_vec[idx] = 0.0
                continue
            step = (grad_w[idx] / eff_denoms[idx]) + (l2_lambda * w_vec[idx] / reg_denoms[idx])
            nv = w_vec[idx] - lr * step
            if s > 0:
                nv = min(5.5, max(2.8, nv))
            else:
                nv = max(-18.0, min(-8.0, nv))
            w_vec[idx] = nv

    return {FEATURE_NAMES[i]: round(w_vec[i], 4) for i in range(n_feats)}, round(bias, 4)


def predict_head(feats: dict[str, float], head_model: dict[str, Any]) -> float:
    weights = head_model.get("weights", {})
    bias = float(head_model.get("bias", 0.0))
    z = bias + sum(float(weights.get(n, 0.0)) * float(feats.get(n, 0.0)) for n in FEATURE_NAMES)
    return sigmoid(z)


def load_model(path: Path = MODEL_OUT_PATH) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def query_ollama_spe_chan_boundary(rel_path: str, audit: dict[str, Any], timeout_sec: float = 12.0) -> bool | None:
    """Ask local Ollama Spe-Chan (`qwen3.8-4b`) ONLY for borderline safety cases."""
    prompt = (
        "You are Spe-Chan, an Obsidian vault rule-safety adjudicator. "
        "Decide whether it is SAFE to apply formatting-only YAML/heading fixes (zero prose edits) "
        f"to file `{rel_path}` (zone={audit['zone']}, violations={audit['violations'][:8]}). "
        'Reply strictly in JSON: {"safe": true} or {"safe": false}.'
    )
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "format": "json",
        "options": {"temperature": 0.0, "num_predict": 64},
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
            txt = str(data.get("response", ""))
            m = re.search(r'"safe"\s*:\s*(true|false)', txt, re.IGNORECASE)
            if m:
                return m.group(1).lower() == "true"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    return None


def heal_document(
    text: str,
    rel_path: str,
    model: dict[str, Any] | None = None,
    *,
    use_ollama_boundary: bool = False,
    extended_ruskill: bool = False,
    safe_threshold: float = 0.55,
    action_threshold: float = 0.50,
) -> dict[str, Any]:
    """Classify via Spe-Chan AI model, apply surgical rule-only fixes, verify GUARDIAN."""
    audit_before = audit_document(text, rel_path)
    feats = audit_before["features"]

    # Hard safety rail for unclosed fences/frontmatter or protected files
    hard_exempt = (
        feats["f_has_syntax_hazard"] > 0.5
        or feats["f_is_root_agent_ssot"] > 0.5
        or feats["f_is_template_or_hub"] > 0.5
        or feats["f_is_constitution_or_blunder"] > 0.5
        or feats["f_is_archive_or_session"] > 0.5
    )

    if model and "heads" in model:
        p_safe = predict_head(feats, model["heads"]["safe_to_heal"])
        p_yaml = predict_head(feats, model["heads"]["heal_yaml"])
        p_head = predict_head(feats, model["heads"]["heal_heading"])
    else:
        p_safe = 0.05 if hard_exempt else 0.95
        p_yaml = 0.95 if audit_before["yaml_violations"] else 0.05
        p_head = 0.95 if audit_before["heading_violations"] else 0.05

    if hard_exempt:
        return {
            "status": "exempt_protected",
            "changed": False,
            "healed_text": text,
            "actions": [],
            "probs": {"safe": round(p_safe, 4), "yaml": round(p_yaml, 4), "heading": round(p_head, 4)},
            "audit_before": audit_before,
            "audit_after": audit_before,
            "guardian_ok": True,
            "guardian_errors": [],
        }

    if use_ollama_boundary and 0.40 <= p_safe < safe_threshold:
        llm_ok = query_ollama_spe_chan_boundary(rel_path, audit_before)
        if llm_ok is True:
            p_safe = max(p_safe, safe_threshold)

    if not extended_ruskill and (p_safe < safe_threshold or (p_yaml < action_threshold and p_head < action_threshold)):
        return {
            "status": "skip_clean_or_low_conf",
            "changed": False,
            "healed_text": text,
            "actions": [],
            "probs": {"safe": round(p_safe, 4), "yaml": round(p_yaml, 4), "heading": round(p_head, 4)},
            "audit_before": audit_before,
            "audit_after": audit_before,
            "guardian_ok": True,
            "guardian_errors": [],
        }

    had_crlf = "\r\n" in text
    fm, body, _ = split_frontmatter(text)
    actions: list[str] = []

    new_fm = fm
    if fm is not None and p_safe >= safe_threshold and p_yaml >= action_threshold and audit_before["yaml_violations"]:
        new_fm, y_acts = heal_yaml_frontmatter(
            fm,
            is_daily_or_tasknote=feats["f_is_daily_or_tasknote"] > 0.5,
        )
        actions.extend(y_acts)

    new_body = body
    if p_safe >= safe_threshold and p_head >= action_threshold and audit_before["heading_violations"]:
        new_body, h_acts = heal_markdown_headings(
            body,
            is_oa_location=feats["f_is_oa_location_exempt"] > 0.5,
        )
        actions.extend(h_acts)

    if extended_ruskill:
        new_body, ext_acts = heal_ruskill_extended_format(new_body)
        actions.extend(ext_acts)

    if new_fm is not None:
        healed_lf = f"---\n{new_fm}\n---\n{new_body}" if new_body else f"---\n{new_fm}\n---\n"
    else:
        healed_lf = new_body

    # Preserve original trailing newline convention & CRLF if present
    norm_before = text.replace("\r\n", "\n")
    if norm_before.endswith("\n") and not healed_lf.endswith("\n"):
        healed_lf += "\n"
    elif not norm_before.endswith("\n") and healed_lf.endswith("\n") and fm is None:
        healed_lf = healed_lf[:-1]

    healed_out = healed_lf.replace("\n", "\r\n") if had_crlf else healed_lf

    guardian_ok, guardian_errs = verify_zero_content_loss(
        text, healed_out, allow_extended_ruskill=extended_ruskill
    )
    if not guardian_ok:
        return {
            "status": "rejected_guardian",
            "changed": False,
            "healed_text": text,
            "actions": actions,
            "probs": {"safe": round(p_safe, 4), "yaml": round(p_yaml, 4), "heading": round(p_head, 4)},
            "audit_before": audit_before,
            "audit_after": audit_before,
            "guardian_ok": False,
            "guardian_errors": guardian_errs,
        }

    changed = healed_out != text
    audit_after = audit_document(healed_out, rel_path) if changed else audit_before
    return {
        "status": "healed" if changed else "unchanged",
        "changed": changed,
        "healed_text": healed_out,
        "actions": sorted(set(actions)),
        "probs": {"safe": round(p_safe, 4), "yaml": round(p_yaml, 4), "heading": round(p_head, 4)},
        "audit_before": audit_before,
        "audit_after": audit_after,
        "guardian_ok": True,
        "guardian_errors": [],
    }


# === [H6: MULTI-SOURCE CORPUS HARVESTER (LIVE VAULT + GIT HISTORY + BLUNDERS)] ===

def mine_blunder_priors() -> dict[str, int]:
    """Count historical heading/YAML blunder mentions across 921-300.corskill/*blunders*.md."""
    counts: Counter[str] = Counter()
    if not BLUNDERS_DIR.is_dir():
        return {}
    patterns = {
        "heading_h1_h2": re.compile(r"H1|H2|헤딩\s*레벨|헤딩\s*규칙", re.I),
        "heading_numbering": re.compile(r"헤딩\s*번호|계층\s*번호|heading_id", re.I),
        "yaml_quoting": re.compile(r"큰따옴표|double.?quote|따옴표", re.I),
        "yaml_deprecated": re.compile(r"category:|form:|info:|spaced-repetition|filmo/", re.I),
        "yaml_type_single": re.compile(r"type:|단일\s*type|multi.?type", re.I),
        "yaml_tags_atom": re.compile(r"matter/|energy/|언더스코어|원자화", re.I),
    }
    for bp in BLUNDERS_DIR.glob("*blunder*.md"):
        try:
            txt = bp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for k, rx in patterns.items():
            counts[k] += len(rx.findall(txt))
    return dict(counts)


def harvest_git_historical_records(max_commits: int = 8, max_files_per_commit: int = 120) -> list[dict[str, Any]]:
    """Sample diverse historical git backup commits (Apr~Nov 2026) to collect pre-fix violations."""
    records: list[dict[str, Any]] = []
    try:
        res = subprocess.run(
            ["git", "-C", str(VAULT_ROOT), "rev-list", "--max-count=3000", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20, creationflags=NO_WINDOW,
        )
        if res.returncode != 0:
            return records
        shas = [s.strip() for s in res.stdout.splitlines() if s.strip()]
    except (OSError, subprocess.SubprocessError):
        return records

    if len(shas) < 20:
        return records

    # Pick evenly spaced historical commits from older eras (where legacy violations lived!)
    step = max(1, len(shas) // (max_commits + 1))
    picked = [shas[min(len(shas) - 1, step * i)] for i in range(1, max_commits + 1)]

    seen_hashes: set[str] = set()
    for sha in picked:
        try:
            ls = subprocess.run(
                ["git", "-C", str(VAULT_ROOT), "ls-tree", "-r", "--name-only", sha],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=20, creationflags=NO_WINDOW,
            )
            if ls.returncode != 0:
                continue
        except (OSError, subprocess.SubprocessError):
            continue

        md_paths = [
            p for p in ls.stdout.splitlines()
            if p.endswith(".md")
            and not any(seg in SKIP_DIRS for seg in p.split("/"))
            and (p.lower().startswith(((_fid_rel("dttqnjmvhe", fallback="100.Atlas").lower() + "/"), (_fid_rel("mtaxz5crmo", fallback="200.Docket").lower() + "/"), (_fid_rel("sybellfmak", fallback="300.Field").lower() + "/"), (_fid_rel("ibfhlxj8se", fallback="400.Archive").lower() + "/"), "100.vault/", "200.plan/", "300.areas/", "400.resource/", (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw").lower() + "/"), (_fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill").lower() + "/"))))
        ]
        if not md_paths:
            continue
        stride = max(1, len(md_paths) // max_files_per_commit)
        sampled = md_paths[::stride][:max_files_per_commit]

        batch_input = "\n".join(f"{sha}:{p}" for p in sampled) + "\n"
        try:
            cat = subprocess.run(
                ["git", "-C", str(VAULT_ROOT), "cat-file", "--batch"],
                input=batch_input.encode("utf-8"),
                capture_output=True, timeout=30, creationflags=NO_WINDOW,
            )
            if cat.returncode != 0:
                continue
        except (OSError, subprocess.SubprocessError):
            continue

        buf = cat.stdout
        pos = 0
        for rel in sampled:
            nl = buf.find(b"\n", pos)
            if nl < 0:
                break
            hdr = buf[pos:nl].decode("utf-8", errors="replace").strip()
            pos = nl + 1
            parts = hdr.split()
            if len(parts) < 3 or parts[1] != "blob":
                continue
            size = int(parts[2])
            blob = buf[pos : pos + size]
            pos += size + 1
            h12 = hashlib.sha256(blob).hexdigest()[:12]
            if h12 in seen_hashes:
                continue
            seen_hashes.add(h12)
            txt = blob.decode("utf-8", errors="replace")
            aud = audit_document(txt, rel)
            if aud["violations"]:
                aud["source"] = f"git:{sha[:9]}"
                records.append(aud)

    return records


def harvest_live_vault_records(vault_root: Path = VAULT_ROOT) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(vault_root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            p = Path(dirpath) / fn
            try:
                rel = p.relative_to(vault_root).as_posix()
                txt = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            aud = audit_document(txt, rel)
            aud["source"] = "live_vault"
            records.append(aud)
    return records


def _assign_ground_truth(rec: dict[str, Any]) -> tuple[int, int, int, float]:
    """Assign (y_safe, y_yaml, y_heading, sample_weight) cleanly from SSOT structure."""
    f = rec["features"]
    hard_exempt = (
        f["f_has_syntax_hazard"] > 0.5
        or f["f_is_root_agent_ssot"] > 0.5
        or f["f_is_template_or_hub"] > 0.5
        or f["f_is_constitution_or_blunder"] > 0.5
        or f["f_is_archive_or_session"] > 0.5
    )
    has_y = bool(rec["yaml_violations"])
    has_h = bool(rec["heading_violations"])
    y_safe = 0 if hard_exempt else (1 if (has_y or has_h) else 0)
    y_yaml = 0 if hard_exempt else (1 if has_y else 0)
    y_head = 0 if (hard_exempt or f["f_is_oa_location_exempt"] > 0.5) else (1 if has_h else 0)
    # Up-weight protected negative canaries & historical git records for sharp decision boundaries
    weight = 3.0 if hard_exempt else (1.5 if str(rec.get("source", "")).startswith("git:") else 1.0)
    return y_safe, y_yaml, y_head, weight


def _eval_binary(preds: list[tuple[float, int]], threshold: float = 0.5) -> dict[str, float]:
    tp = fp = tn = fn = 0
    for p, y in preds:
        pred = 1 if p >= threshold else 0
        if pred == 1 and y == 1:
            tp += 1
        elif pred == 1 and y == 0:
            fp += 1
        elif pred == 0 and y == 0:
            tn += 1
        else:
            fn += 1
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = (2 * prec * rec) / max(1e-9, prec + rec)
    acc = (tp + tn) / max(1, tp + fp + tn + fn)
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "accuracy": round(acc, 4),
    }


def train_spe_chan_model(
    *,
    include_git: bool = True,
    extra_hard_records: list[dict[str, Any]] | None = None,
    save_path: Path = MODEL_OUT_PATH,
) -> dict[str, Any]:
    """Harvest Live + Git + Blunder priors, run LOZO-CV, fit final 3-head model & save JSON."""
    t0 = time.perf_counter()
    live_recs = harvest_live_vault_records(VAULT_ROOT)
    git_recs = harvest_git_historical_records() if include_git else []
    blunder_priors = mine_blunder_priors()

    all_recs = live_recs + git_recs + (extra_hard_records or [])
    viol_counter: Counter[str] = Counter()
    for r in all_recs:
        for v in r["violations"]:
            viol_counter[v] += 1

    # Prepare datasets for 3 heads
    head_datasets: dict[str, list[tuple[dict[str, float], int, float, str]]] = {
        "safe_to_heal": [],
        "heal_yaml": [],
        "heal_heading": [],
    }
    for r in all_recs:
        y_safe, y_yaml, y_head, sw = _assign_ground_truth(r)
        zone = r["zone"]
        head_datasets["safe_to_heal"].append((r["features"], y_safe, sw, zone))
        head_datasets["heal_yaml"].append((r["features"], y_yaml, sw, zone))
        head_datasets["heal_heading"].append((r["features"], y_head, sw, zone))

    # Leave-One-Zone-Out Cross-Validation across major zones
    cv_zones = [_fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), _fid_rel("sybellfmak", fallback="300.Field"), _fid_rel("ibfhlxj8se", fallback="400.Archive"), _fid_name("vxfigvmar0", fallback="921.skill")]
    lozo_metrics: dict[str, dict[str, Any]] = {}
    for head_name in ("safe_to_heal", "heal_yaml", "heal_heading"):
        ds = head_datasets[head_name]
        zone_scores: dict[str, Any] = {}
        all_preds: list[tuple[float, int]] = []
        for hold_zone in cv_zones:
            tr = [(f, y, sw) for f, y, sw, z in ds if z != hold_zone]
            te = [(f, y) for f, y, _sw, z in ds if z == hold_zone]
            if not te or not tr:
                continue
            w, b = fit_l2_logistic(tr, HEAD_SIGNS[head_name], epochs=220)
            hm = {"weights": w, "bias": b}
            preds = [(predict_head(f, hm), y) for f, y in te]
            all_preds.extend(preds)
            zone_scores[hold_zone] = _eval_binary(preds)
        lozo_metrics[head_name] = {
            "overall": _eval_binary(all_preds),
            "by_zone": zone_scores,
        }

    # Fit final production 3-head model on full corpus
    final_heads: dict[str, Any] = {}
    for head_name in ("safe_to_heal", "heal_yaml", "heal_heading"):
        tr_full = [(f, y, sw) for f, y, sw, _z in head_datasets[head_name]]
        w, b = fit_l2_logistic(tr_full, HEAD_SIGNS[head_name], epochs=340)
        final_heads[head_name] = {"weights": w, "bias": b}

    model_payload = {
        "schema_version": 1,
        "model_name": "spe-chan.md-rule-healer",
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "feature_names": list(FEATURE_NAMES),
        "thresholds": {"safe_to_heal": 0.55, "heal_yaml": 0.50, "heal_heading": 0.50},
        "corpus_stats": {
            "live_vault_files": len(live_recs),
            "git_historical_files": len(git_recs),
            "extra_hard_files": len(extra_hard_records or []),
            "total_records": len(all_recs),
            "total_violating_records": sum(1 for r in all_recs if r["violations"]),
            "top_violations": viol_counter.most_common(25),
            "blunder_priors": blunder_priors,
        },
        "lozo_cv": lozo_metrics,
        "heads": final_heads,
    }

    save_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = save_path.with_suffix(save_path.suffix + ".tmp")
    tmp.write_text(json.dumps(model_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, save_path)
    return model_payload


# === [H7: CLI ENTRYPOINT] ===

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Spe-Chan AI MD Heading & YAML Rule Healer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_train = sub.add_parser("train", help="Harvest live + git violations and train Spe-Chan 3-head model")
    p_train.add_argument("--no-git", action="store_true", help="Skip git history mining")

    p_heal = sub.add_parser("heal", help="Audit or surgically heal one file or directory")
    p_heal.add_argument("target", help="Target .md file or folder")
    p_heal.add_argument("--apply", action="store_true", help="Write verified zero-loss heals atomically")
    p_heal.add_argument("--ollama", action="store_true", help="Enable local Ollama Spe-Chan boundary judge")
    p_heal.add_argument("--extended-ruskill", action="store_true", help="Also apply extended ruskill E1(table-colon) + E2(sources-bullet) formatters")
    p_heal.add_argument("--limit", type=int, default=0, help="Max files to process (0=all)")

    p_audit = sub.add_parser("audit", help="Audit a file or folder and print JSON report")
    p_audit.add_argument("target", help="Target .md file or folder")

    args = ap.parse_args(argv)

    if args.cmd == "train":
        payload = train_spe_chan_model(include_git=not args.no_git)
        summary = {
            "ok": True,
            "model_path": str(MODEL_OUT_PATH.relative_to(VAULT_ROOT).as_posix()),
            "corpus_stats": payload["corpus_stats"],
            "lozo_cv_overall": {k: v["overall"] for k, v in payload["lozo_cv"].items()},
            "elapsed_sec": payload["elapsed_sec"],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    target = Path(args.target)
    if not target.is_absolute():
        target = VAULT_ROOT / target
    if not target.exists():
        print(json.dumps({"ok": False, "error": f"target not found: {target}"}))
        return 2

    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    if args.cmd == "audit":
        out = []
        for fp in files:
            rel = fp.relative_to(VAULT_ROOT).as_posix() if fp.is_relative_to(VAULT_ROOT) else fp.name
            aud = audit_document(fp.read_text(encoding="utf-8", errors="replace"), rel)
            if aud["violations"]:
                out.append({"rel": aud["rel"], "violations": aud["violations"]})
        print(json.dumps({"ok": True, "checked": len(files), "violating": len(out), "items": out[:50]}, ensure_ascii=False, indent=2))
        return 0

    model = load_model()
    if args.limit > 0:
        files = files[: args.limit]
    stats: Counter[str] = Counter()
    repaired_paths: list[str] = []
    for fp in files:
        rel = fp.relative_to(VAULT_ROOT).as_posix() if fp.is_relative_to(VAULT_ROOT) else fp.name
        raw = fp.read_text(encoding="utf-8", errors="replace")
        res = heal_document(
            raw,
            rel,
            model=model,
            use_ollama_boundary=args.ollama,
            extended_ruskill=args.extended_ruskill,
        )
        stats[res["status"]] += 1
        if res["changed"]:
            repaired_paths.append(rel)
            if args.apply and res["guardian_ok"]:
                tmp = fp.with_suffix(fp.suffix + ".vsh_heal_tmp")
                tmp.write_text(res["healed_text"], encoding="utf-8", newline="")
                os.replace(tmp, fp)
    print(json.dumps({"ok": True, "apply": args.apply, "stats": dict(stats), "repaired_sample": repaired_paths[:20]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
