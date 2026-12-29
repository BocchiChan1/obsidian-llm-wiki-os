#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
5-Layer Nuclear Public Release Gate v3.1 for `obsidian-llm-wiki-os` (v3.1.0).

Layers:
  Layer 1  — PII & Personal Data Scan (Zero-Leak Salted SHA-256 84-Signature Bank + Real User Path Regex)
  Layer 1B — Plugin & Media Privacy Gate (Plugin data.json, Binary Images, YouTube Channel/Playlist IDs,
             32-hex Stream Channel Hashes, Personal Custom Launch URIs)
  Layer 2  — Secret & Credential Scan (Tokens, Keys, Private Keys, Personal Email Domains)
  Layer 3  — Polyglot Syntax, Encoding, Lint & Markdown Relative-Link Verification
  Layer 4  — Retired Paths, Required v3.1.0 2-Tier Constitutions, Stale Code Regressions,
             Nested `.git`, `*.pyc` Bytecode Binaries & Build/Cache Artifact Scan
  Layer 5  — Windows `No-Console-Flash` (`CREATE_NO_WINDOW`) Guard Report

Extra Modes:
  `--dump-urls` — Extract sorted unique `https?://` URLs across the repo (for Loop 07 entropy sweep).

Exit Codes:
  0 — PASS (0 blocking findings across Layers 1–4; plus Layer 5 if `--strict-layer5`; or `--dump-urls`)
  1 — FAIL (1+ blocking findings; detailed `FILE:LINE | LAYER | SEVERITY | RULE | MATCH` output)
"""
from __future__ import annotations

import argparse
import ast
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from typing import Any
from urllib.parse import unquote

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover
    yaml = None

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
HASH_SALT = "obsidian-llm-wiki-os::v2::layer1-pii-v1"

# Salted SHA-256 (16-hex) Layer-1 denylist signatures (75 terms) — zero plaintext PII in public source.
HANGUL_HASH_INDEX: dict[int, dict[str, str]] = {
    2: {
        "1addb425c77ff7a9": "PII_IDENT_10",
        "1c02f00f677e2d57": "PII_DOM_25",
        "4830707455cc08a0": "PII_KO_22",
        "781956b598203064": "PII_IDENT_12",
        "9fb1592df4e8a0cb": "PII_IDENT_03",
        "e33963c7cf96a49c": "PII_KO_17",
    },
    3: {
        "306d20f466adbb4f": "PII_KO_26",
        "3f0ebd9b4432ba81": "PII_IDENT_13",
        "4a5dbb2f78828344": "PII_KO_07",
        "628991e14506ccdd": "PII_IDENT_02",
        "9fd59e1df4cd37e4": "PII_IDENT_11",
        "a0d9d9c7a0b66765": "PII_DOM_17",
        "b0fbe3188b7762a5": "PII_KO_03",
        "bb07dbcdc8b59435": "PII_KO_20",
        "caacf8bfe42c52f9": "PII_DOM_18",
        "e6b715990d0c1d82": "PII_IDENT_15",
        "ebf66d10a8e3a03e": "PII_KO_21",
    },
    4: {
        "0f2e695afcde0f4c": "PII_KO_25",
        "133c290aab5dc5c2": "PII_KO_24",
        "188e3a2aa0b7db77": "PII_DOM_11",
        "40e39b01550f5145": "PII_KO_01",
        "557b8c9c080f73b9": "PII_KO_27",
        "789dc26c9f7e4653": "PII_KO_28",
        "7f42a0e423f0a188": "PII_DOM_28",
        "85be6b84df2d6b78": "PII_KO_12",
        "9304bf72cd0378c9": "PII_KO_23",
        "b66ddbd1074458fd": "PII_KO_18",
        "c6c895692fc397c4": "PII_IDENT_07",
    },
    5: {
        "1c83dd3344302966": "PII_KO_13",
        "81afb1b377eaf628": "PII_KO_14",
        "c1a4d6dc43d0cea9": "PII_DOM_10",
        "f22c9b35c94eedf1": "PII_KO_08",
    },
    6: {
        "1c4c49b49ce5968f": "PII_PATH_01",
        "396dacd667395ac2": "PII_KO_04",
    },
    7: {
        "7970dbec9e11fda2": "PII_KO_15",
        "8f7202148cb66faf": "PII_KO_16",
        "ee043e71ed9cfe8e": "PII_KO_02",
        "f6fb7aa94c4c23b5": "PII_KO_06",
    },
    8: {
        "16fcb0de86ee9fe3": "PII_KO_05",
    },
}

MIXED_HASH_INDEX: dict[int, dict[str, str]] = {
    4: {
        "cd01b1017a3c6e9e": "PII_KO_10",
    },
    5: {
        "93cf7092a5cea668": "PII_KO_11",
    },
    6: {
        "75caae52f90aea7a": "PII_KO_09",
    },
    8: {
        "43b871c098f95cc9": "PII_GB_09",
    },
}

ASCII_HASH_INDEX: dict[int, dict[str, str]] = {
    5: {
        "52e59616c45bb652": "PII_IDENT_08",
        "6e4833b33a830ba6": "PII_DOM_15",
        "70e9dcaed54b6b2e": "PII_DOM_16",
    },
    6: {
        "4f4ef8d7306c386c": "PII_DOM_01",
        "d6dbd08b83a6b7c1": "PII_DOM_27",
        "f5d62cf9ba69e1ae": "PII_DOM_08",
    },
    7: {
        "bb4c65bfb1a3050f": "PII_DOM_07",
        "bef2c81bb0e0e88f": "PII_GB_01",
        "c73a79f41823adf5": "PII_IDENT_06",
    },
    8: {
        "2f78cac4a9cb205c": "PII_DOM_02",
        "3cead316f3de1312": "PII_IDENT_05",
        "5c41a731ea31c254": "PII_DOM_09",
        "63cdfed97abe910a": "PII_GB_03",
        "68205fe8704dcfa6": "PII_IDENT_04",
        "7f2eaf095882d4bc": "PII_DOM_12",
        "94bb73b3a935e124": "PII_DOM_03",
        "9e6b4c69c85c1058": "PII_IDENT_01",
        "a41041df5ac14cbc": "PII_DOM_06",
    },
    9: {
        "3d2b04d27402367d": "PII_DOM_29",
        "796c0266b3e8d2f4": "PII_DOM_04",
        "95dc76165eb0afaf": "PII_KO_19",
        "be725023b54b80c4": "PII_DOM_26",
        "dc340eab5b6bc3e8": "PII_IDENT_09",
        "e4d0e967a9d83b16": "PII_DOM_23",
    },
    10: {
        "af55bcbb515552d4": "PII_DOM_13",
        "f26f915a444c30c0": "PII_IDENT_14",
    },
    11: {
        "13813283a83696e9": "PII_DOM_24",
        "7e06bcca90d3bb6d": "PII_DOM_05",
        "ad701691f0ae6199": "PII_DOM_14",
        "b9918be783496132": "PII_GB_06",
    },
    12: {
        "1999816fb7ceb534": "PII_DOM_20",
        "2e77515fb1bcce27": "PII_GB_08",
        "393ea91c1fadac95": "PII_DOM_21",
    },
    13: {
        "0a5aad18ac234ce5": "PII_DOM_19",
        "dd72b325a39e3c78": "PII_DOM_22",
    },
    14: {
        "5ce3b876b0cdf7a9": "PII_GB_04",
        "e688fdaeae2db661": "PII_GB_07",
    },
    15: {
        "51f275a16639b895": "PII_GB_02",
    },
    18: {
        "4dd929751a37d7b5": "PII_GB_05",
    },
    28: {
        "e27c539b0f3433fe": "PII_PATH_03",
        "ffb97c5fd382d980": "PII_PATH_02",
    },
}


# v3.3.0 expanded zero-leak salted SHA-256 signatures (zero plaintext in repo)
HANGUL_HASH_INDEX.setdefault(3, {})["dfdf6448e2e92459"] = "PII_V33_KO_31"
HANGUL_HASH_INDEX.setdefault(3, {})["31661c666f3943b8"] = "PII_V33_KO_32"
HANGUL_HASH_INDEX.setdefault(3, {})["a078b66c57a5923e"] = "PII_V33_KO_33"
HANGUL_HASH_INDEX.setdefault(2, {})["b87468fed2494fd8"] = "PII_V33_KO_34"
HANGUL_HASH_INDEX.setdefault(5, {})["cd11998aa4505f59"] = "PII_V33_KO_35"
HANGUL_HASH_INDEX.setdefault(4, {})["209d2008e14ecdb1"] = "PII_V33_KO_36"
HANGUL_HASH_INDEX.setdefault(3, {})["9810123c1e4e886d"] = "PII_V33_KO_37"
HANGUL_HASH_INDEX.setdefault(3, {})["43eb4f73c3e09fe0"] = "PII_V33_KO_38"
HANGUL_HASH_INDEX.setdefault(3, {})["d8864b369b65b8b0"] = "PII_V33_KO_39"
HANGUL_HASH_INDEX.setdefault(3, {})["e3fe6d345ceccc2c"] = "PII_V33_KO_40"
HANGUL_HASH_INDEX.setdefault(5, {})["593ec9735324b83c"] = "PII_V33_KO_41"
HANGUL_HASH_INDEX.setdefault(3, {})["61b156f74f44b19f"] = "PII_V33_KO_42"
HANGUL_HASH_INDEX.setdefault(3, {})["5f1248fe00447ee5"] = "PII_V33_KO_43"
HANGUL_HASH_INDEX.setdefault(3, {})["6438d33611d9d2b5"] = "PII_V33_KO_44"
HANGUL_HASH_INDEX.setdefault(5, {})["eeb7b44455ebdf3e"] = "PII_V33_KO_45"
HANGUL_HASH_INDEX.setdefault(4, {})["f161e77c657a0201"] = "PII_V33_KO_46"
ASCII_HASH_INDEX.setdefault(8, {})["feb2304bfe23d030"] = "PII_V33_ASC_31"
ASCII_HASH_INDEX.setdefault(8, {})["bf0f364f85dc4b58"] = "PII_V33_ASC_32"
ASCII_HASH_INDEX.setdefault(9, {})["2427784b9bb5dcd7"] = "PII_V33_ASC_33"
ASCII_HASH_INDEX.setdefault(19, {})["878201763f672b26"] = "PII_V33_ASC_34"
ASCII_HASH_INDEX.setdefault(9, {})["07e233e8d189d543"] = "PII_V33_ASC_35"
ASCII_HASH_INDEX.setdefault(9, {})["c652bbd4f07d198f"] = "PII_V33_ASC_36"
ASCII_HASH_INDEX.setdefault(5, {})["1a4c8f9455e44a89"] = "PII_V33_ASC_37"
ASCII_HASH_INDEX.setdefault(6, {})["65a235b28f40fefa"] = "PII_V33_ASC_38"

HANGUL_SPAN_RE = re.compile(r"[가-힣]+(?: [가-힣]+)*")
MIXED_SPAN_RE = re.compile(r"[a-z0-9가-힣]{4,}")
ASCII_SPAN_RE = re.compile(r"[a-z0-9._\\/-]{5,}")
WIN_USER_PATH_RE = re.compile(
    r"(?i)(?:^|[^A-Za-z0-9_])C:(?:\\+|/)Users(?:\\+|/)([A-Za-z0-9._<>%{}$-]+)"
)
SAFE_USER_PLACEHOLDERS: frozenset[str] = frozenset({
    "user",
    "username",
    "your_user",
    "your-user",
    "yourname",
    "your_username",
    "your-username",
    "example",
    "demo",
    "default",
    "public",
    "%username%",
    "${user}",
    "${username}",
    "$env:username",
})
PLACEHOLDER_ANGLE_RE = re.compile(r"^<[A-Za-z0-9_.-]+>$")

# Layer 1B — Plugin & Media Privacy patterns (constructed cleanly without triggering Layer 1 on self).
PLUGIN_DATA_DIR_PREFIXES: tuple[str, ...] = (
    "packages/obsidian-plugins/",
    "packages/spe-chan-obsidian-plugin/",
    "packages/obsidian-css/",
    ".obsidian/plugins/",
)
PERSONAL_IMAGE_EXTS: frozenset[str] = frozenset({".webp", ".png", ".jpg", ".jpeg"})
PUBLIC_IMAGE_ALLOW_PREFIXES: tuple[str, ...] = ("docs/assets/",)
MEDIA_PRIVACY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PRIV_YT_CHANNEL_ID",
        re.compile(r"\b" + "UC" + r"(?=[A-Za-z0-9_-]*[a-z0-9])[A-Za-z0-9_-]{22}\b"),
    ),
    (
        "PRIV_YT_PLAYLIST_ID",
        re.compile(
            r"(?:\blist=" + "PL" + r"[A-Za-z0-9_-]{16,}\b"
            + r"|\b" + "PL" + r"(?=[0-9A-Fa-f]*[0-9])[0-9A-Fa-f]{16}\b"
            + r"|\b" + "PL" + r"(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*[0-9])[A-Za-z0-9_-]{16,40}\b)"
        ),
    ),
    (
        "PRIV_STREAM_CHANNEL_HASH",
        re.compile(
            r"(?i)(?:" + "chz" + r"zk\.naver\.com/(?:live/)?"
            + r"|(?:channel|streamer|live|broadcast|creator|" + "chz" + r"zk)[_-]?(?:id|hash|url)?[\"']?\s*[:=/]\s*[\"']?)"
            + r"([0-9a-f]{32})\b"
        ),
    ),
    (
        "PRIV_SPACE_MEDIA_LAUNCH",
        re.compile(r"(?i)(?:obsidian://)?" + "space-" + r"media-launch(?:[^\s\"'`<>)]*)"),
    ),
)

URL_EXTRACT_RE = re.compile(r"https?://[^\s<>\"'`)\]}]+")

# Layer 2 patterns built without triggering external secret scanners on this file itself.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("SEC_GH_PAT", re.compile(r"\b" + "gh" + r"p_[A-Za-z0-9]{20,}\b")),
    ("SEC_GH_FINE_PAT", re.compile(r"\b" + "github_" + r"pat_[A-Za-z0-9_]{20,}\b")),
    ("SEC_GH_OAUTH", re.compile(r"\b" + "gh" + r"o_[A-Za-z0-9]{20,}\b")),
    ("SEC_OPENAI_KEY", re.compile(r"\b" + "sk" + r"-[A-Za-z0-9]{20,}\b")),
    ("SEC_GOOGLE_KEY", re.compile(r"\b" + "AI" + r"za[0-9A-Za-z_-]{30,}\b")),
    ("SEC_AWS_KEY", re.compile(r"\b" + "AK" + r"IA[0-9A-Z]{16}\b")),
    ("SEC_PRIV_KEY", re.compile("BEGIN [A-Z ]+ PRIVATE " + "KEY")),
    ("SEC_BEARER", re.compile(r"\b" + "Bearer " + r"[A-Za-z0-9._-]{20,}\b")),
    (
        "SEC_PERSONAL_EMAIL",
        re.compile(r"(?i)\b[A-Za-z0-9._%+-]+@(?:gmail|naver|daum|hanmail|kakao)\.com\b"),
    ),
)

BACKDROP_FILTER_RE = re.compile(r"(?i)(?:(?:-webkit-)?backdrop-filter\s*:|\.backdropFilter\s*=)")
BACKDROP_FILTER_NONE_RE = re.compile(r"(?i)(?:(?:-webkit-)?backdrop-filter\s*:\s*none(?:\s*!important)?\s*;?|\.backdropFilter\s*=\s*['\"]none['\"])")
CSS_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
MD_FENCE_RE = re.compile(r"^\s*(```|~~~)")
MD_INLINE_CODE_RE = re.compile(r"`[^`]*`")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\r\n]+)\)")

RETIRED_REL_PATHS: tuple[str, ...] = (
    "AGENTS.md",
    ".agents/AGENTS.md",
    "500.Hub/AGENTS.md",
    ".agents/skills",
    "100.Atlas/160.Calendar",
    "100.vault/160.calendar",
    "900.maintenance/920.prompt/921.skill/921-800.wfskill",
    "900.maintenance/930.agent/931.session/931-001.herdr",
    "900.maintenance/910.codey/914.data/mobile-plugins",
    "800.outbox",
    "900.maintenance/950.UI",
    "900.maintenance/940.llm-wiki/948.mistake",
    "200.plan/220.tasks/222.output",
    "100.vault",
    "200.plan",
    "300.areas",
    "400.resource",
    "900.maintenance/920.prompt/921.skill/921-700.ruskill",
    "packages/ai-stack/ollama-models.json",
    "packages/ai-stack/docker-compose.ai.yml",
)
REQUIRED_ROOT_CONSTITUTION_FILES: tuple[str, ...] = (
    "VAULT.md",
    "CLAUDE.md",
    "GEMINI.md",
    "CURSOR.md",
    "CODEX.md",
    "OPENCODE.md",
    "GROK.md",
)
REQUIRED_L1_AGENTS_FILES: tuple[str, ...] = (
    "000.Inbox/AGENTS.md",
    "100.Atlas/AGENTS.md",
    "200.Docket/AGENTS.md",
    "300.Field/AGENTS.md",
    "400.Archive/AGENTS.md",
    "400.Archive/480.Publish/AGENTS.md",
    "900.maintenance/AGENTS.md",
)
L4_CODE_REGRESSION_EXTS: frozenset[str] = frozenset({".py", ".rs", ".go"})
L4_CODE_REGRESSION_EXCLUDED_RELS: frozenset[str] = frozenset({
    "scripts/audit_public_release.py",
    "scripts/repatch_existing_vault.py",
})
L4_CODE_REGRESSION_PATTERNS: tuple[tuple[str, str | re.Pattern[str]], ...] = (
    ("L4_STALE_160_CALENDAR_PATH", "100.atlas/" + "160.calendar"),
    ("L4_STALE_160_CALENDAR_SLUG", "160-" + "calendar"),
    ("L4_STALE_WIKISUB160", "wikisub" + "160"),
    ("L4_STALE_ROOT_AGENTS_ASSERT", 'assert (vault / "' + 'agents.md")'),
    ("L4_STALE_ROOT_AGENTS_ASSERT", "assert (vault / '" + "agents.md')"),
    ("L4_STALE_HERDR_SESSION_PATH", "931-001." + "herdr"),
    ("L4_STALE_AGENTS_SKILLS_LOOP", ".agents/skills/" + "loop/skill.md"),
    ("L4_HARDCODED_PANE_ID", re.compile(r"\bw\d+:p[A-Za-z0-9]+\b")),
    ("L4_PRIVATE_OPENCLAW_TOKEN", re.compile(r"(?i)\b" + "open" + r"claw\b")),
)
FORBIDDEN_DIR_NAMES: frozenset[str] = frozenset({
    "target",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
})
FORBIDDEN_FILE_NAMES: frozenset[str] = frozenset({
    "desktop.ini",
    ".env",
    ".env.local",
})
FORBIDDEN_FILE_EXTS: frozenset[str] = frozenset({".pyc", ".pyo"})

BINARY_EXTS: frozenset[str] = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svgz",
    ".pdf", ".zip", ".7z", ".tar", ".gz", ".zst", ".exe", ".dll", ".pyd",
    ".so", ".dylib", ".wasm", ".onnx", ".npz", ".lance", ".bin", ".woff",
    ".woff2", ".ttf", ".otf", ".mp3", ".mp4", ".wav", ".m4a", ".docx",
    ".pptx", ".xlsx", ".hwpx",
})

SUBPROCESS_FUNCS: frozenset[str] = frozenset({
    "run",
    "Popen",
    "call",
    "check_call",
    "check_output",
})


@dataclass
class Finding:
    layer: str
    severity: str  # FAIL | WARN
    rule: str
    file: str
    line: int
    match: str


def _digest16(text_lower: str) -> str:
    return hashlib.sha256(f"{HASH_SALT}:{text_lower}".encode("utf-8")).hexdigest()[:16]


def _is_binary_bytes(raw: bytes) -> bool:
    return b"\x00" in raw[:8192]


def _read_bytes_raw_fd(fp: Path) -> bytes:
    """Read exact on-disk bytes via low-level OS FD, bypassing Python sitecustomize open()/Path hooks."""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    fd = os.open(str(fp), flags)
    chunks: list[bytes] = []
    try:
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks)


def _load_extra_blocklist(path: Path | None) -> list[tuple[str, str]]:
    if path is None or not path.is_file():
        return []
    out: list[tuple[str, str]] = []
    raw_text = _read_bytes_raw_fd(path).decode("utf-8", errors="replace")
    for idx, raw_line in enumerate(raw_text.splitlines(), start=1):
        term = raw_line.strip()
        if term and not term.startswith("#"):
            out.append((f"PII_EXTRA_{idx:02d}", term.lower()))
    return out


class SaltedPiiScanner:
    """Zero-leak Layer 1 scanner with memoized per-span salted SHA-256 matching."""

    def __init__(self, extra_terms: list[tuple[str, str]] | None = None) -> None:
        self._hangul_lens = tuple(sorted(HANGUL_HASH_INDEX.keys()))
        self._mixed_lens = tuple(sorted(MIXED_HASH_INDEX.keys()))
        self._ascii_lens = tuple(sorted(ASCII_HASH_INDEX.keys()))
        self._hangul_cache: dict[str, list[tuple[str, str]]] = {}
        self._mixed_cache: dict[str, list[tuple[str, str]]] = {}
        self._ascii_cache: dict[str, list[tuple[str, str]]] = {}
        self._extra_terms = extra_terms or []

    def _scan_mixed_span(self, span: str) -> list[tuple[str, str]]:
        cached = self._mixed_cache.get(span)
        if cached is not None:
            return cached
        hits: list[tuple[str, str]] = []
        slen = len(span)
        seen_rules: set[str] = set()
        for win in self._mixed_lens:
            if slen < win:
                continue
            bucket = MIXED_HASH_INDEX[win]
            for i in range(0, slen - win + 1):
                sub = span[i : i + win]
                rid = bucket.get(_digest16(sub))
                if rid is not None and rid not in seen_rules:
                    seen_rules.add(rid)
                    hits.append((rid, f"<redacted:{rid}:len={win}>"))
        self._mixed_cache[span] = hits
        return hits

    def _scan_hangul_span(self, span: str) -> list[tuple[str, str]]:
        cached = self._hangul_cache.get(span)
        if cached is not None:
            return cached
        hits: list[tuple[str, str]] = []
        slen = len(span)
        for win in self._hangul_lens:
            if slen < win:
                continue
            bucket = HANGUL_HASH_INDEX[win]
            for i in range(0, slen - win + 1):
                sub = span[i : i + win]
                rid = bucket.get(_digest16(sub))
                if rid is not None:
                    hits.append((rid, f"<redacted:{rid}:len={win}>"))
        self._hangul_cache[span] = hits
        return hits

    def _scan_ascii_span(self, span: str) -> list[tuple[str, str]]:
        norm = re.sub(r"\\{2,}", r"\\", span)
        cached = self._ascii_cache.get(norm)
        if cached is not None:
            return cached
        hits: list[tuple[str, str]] = []
        slen = len(norm)
        seen_rules: set[str] = set()
        for win in self._ascii_lens:
            if slen < win:
                continue
            bucket = ASCII_HASH_INDEX[win]
            for i in range(0, slen - win + 1):
                sub = norm[i : i + win]
                rid = bucket.get(_digest16(sub))
                if rid is not None and rid not in seen_rules:
                    seen_rules.add(rid)
                    hits.append((rid, f"<redacted:{rid}:len={win}>"))
        self._ascii_cache[norm] = hits
        return hits

    def scan_text_line(self, line: str) -> list[tuple[str, str]]:
        hits: list[tuple[str, str]] = []
        # 1. Real Windows user path check (explicit placeholders allowed)
        for m in WIN_USER_PATH_RE.finditer(line):
            user_seg = m.group(1).strip()
            user_low = user_seg.lower()
            if user_low in SAFE_USER_PLACEHOLDERS or PLACEHOLDER_ANGLE_RE.match(user_seg):
                continue
            hits.append(("PII_WIN_USER_PATH", f"win-user-path:{user_seg}"))

        low = line.lower()
        # 2. Hashed Hangul & Korean phrases
        has_hangul = False
        for hm in HANGUL_SPAN_RE.finditer(low):
            has_hangul = True
            hits.extend(self._scan_hangul_span(hm.group(0)))

        # 2B. Hashed mixed ASCII+Hangul terms (e.g. course prefixes)
        if has_hangul:
            for mm in MIXED_SPAN_RE.finditer(low):
                hits.extend(self._scan_mixed_span(mm.group(0)))

        # 3. Hashed ASCII/path signatures
        for am in ASCII_SPAN_RE.finditer(low):
            hits.extend(self._scan_ascii_span(am.group(0)))

        # 4. Optional local extra blocklist
        for rid, term in self._extra_terms:
            if term in low:
                hits.append((rid, f"<redacted:{rid}:len={len(term)}>"))
        return hits


def _scan_layer4_structure(root: Path) -> tuple[list[Finding], list[Path]]:
    """Layer 4: retired paths, nested `.git`, build/cache artifacts + clean file list."""
    findings: list[Finding] = []
    files: list[Path] = []

    for rel in RETIRED_REL_PATHS:
        p = root / rel
        if p.exists():
            findings.append(Finding("L4_STRUCTURE", "FAIL", "RETIRED_PATH_EXISTS", rel, 0, rel))

    if (root / "900.maintenance").is_dir() or (root / "VERSION").is_file():
        for rel in REQUIRED_ROOT_CONSTITUTION_FILES:
            if not (root / rel).is_file():
                findings.append(Finding("L4_STRUCTURE", "FAIL", "MISSING_REQUIRED_ROOT_FILE", rel, 0, rel))
        for rel in REQUIRED_L1_AGENTS_FILES:
            if not (root / rel).is_file():
                findings.append(Finding("L4_STRUCTURE", "FAIL", "MISSING_REQUIRED_L1_AGENTS", rel, 0, rel))

    for dirpath, dirnames, filenames in os.walk(root):
        cur = Path(dirpath)
        rel_dir = cur.relative_to(root)
        # Skip root `.git` directory, but flag nested `.git` anywhere below root
        pruned: list[str] = []
        for dname in list(dirnames):
            d_rel = (rel_dir / dname).as_posix() if str(rel_dir) != "." else dname
            if dname == ".git":
                if cur != root:
                    findings.append(Finding("L4_STRUCTURE", "FAIL", "NESTED_GIT_DIR", d_rel, 0, d_rel))
                continue
            if dname in FORBIDDEN_DIR_NAMES:
                findings.append(Finding("L4_STRUCTURE", "FAIL", "BUILD_ARTIFACT_DIR", d_rel, 0, dname))
                # Explicitly surface any *.pyc/*.pyo binaries inside __pycache__ (they embed host build paths!)
                if dname == "__pycache__":
                    for pyc_p in sorted((cur / dname).rglob("*")):
                        if pyc_p.is_file() and pyc_p.suffix.lower() in FORBIDDEN_FILE_EXTS:
                            pyc_rel = pyc_p.relative_to(root).as_posix()
                            findings.append(
                                Finding("L4_STRUCTURE", "FAIL", "FORBIDDEN_PYC_BINARY", pyc_rel, 0, pyc_p.name)
                            )
                continue
            pruned.append(dname)
        dirnames[:] = sorted(pruned)

        for fname in sorted(filenames):
            fpath = cur / fname
            f_rel = fpath.relative_to(root).as_posix()
            if fname == ".git" and cur != root:
                findings.append(Finding("L4_STRUCTURE", "FAIL", "NESTED_GIT_FILE", f_rel, 0, fname))
                continue
            low_name = fname.lower()
            if fpath.suffix.lower() in FORBIDDEN_FILE_EXTS:
                findings.append(Finding("L4_STRUCTURE", "FAIL", "FORBIDDEN_PYC_BINARY", f_rel, 0, fname))
                continue
            if low_name in FORBIDDEN_FILE_NAMES:
                findings.append(Finding("L4_STRUCTURE", "FAIL", "FORBIDDEN_ARTIFACT_FILE", f_rel, 0, fname))
                continue
            files.append(fpath)

    return findings, files


def _check_markdown_links(md_path: Path, text: str, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    rel = md_path.relative_to(root).as_posix()
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        if MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        cleaned = MD_INLINE_CODE_RE.sub("", line)
        for m in MD_LINK_RE.finditer(cleaned):
            raw_target = m.group(1).strip()
            if not raw_target:
                continue
            # Strip optional markdown link title: path "title"
            if raw_target.startswith("<") and ">" in raw_target:
                target = raw_target[1 : raw_target.index(">")].strip()
            else:
                target = raw_target.split()[0].strip()
            low_t = target.lower()
            if (
                not target
                or target.startswith("#")
                or low_t.startswith(("http://", "https://", "mailto:", "obsidian://", "file://", "vscode://", "data:"))
            ):
                continue
            path_part = unquote(target.split("#", 1)[0].split("?", 1)[0]).strip()
            if not path_part:
                continue
            candidate = (root / path_part.lstrip("/")) if path_part.startswith("/") else (md_path.parent / path_part)
            try:
                exists = candidate.resolve().exists()
            except OSError:
                exists = False
            if not exists:
                findings.append(Finding("L3_SYNTAX", "FAIL", "MD_BROKEN_REL_LINK", rel, lineno, target))
    return findings


def _check_layer3_per_file(
    fpath: Path,
    raw: bytes,
    root: Path,
    tmp_pyc_dir: Path,
    node_bin: str | None,
) -> tuple[list[Finding], str | None]:
    """Validate encoding + per-language syntax for a single file; return (findings, decoded_text)."""
    findings: list[Finding] = []
    rel = fpath.relative_to(root).as_posix()
    ext = fpath.suffix.lower()

    if ext == ".bat":
        if raw.startswith(b"\xef\xbb\xbf"):
            findings.append(Finding("L3_SYNTAX", "FAIL", "BAT_UTF8_BOM", rel, 1, "UTF-8 BOM in .bat"))
        bad_bytes = [b for b in raw if b >= 0x80]
        if bad_bytes:
            findings.append(Finding("L3_SYNTAX", "FAIL", "BAT_NON_ASCII", rel, 1, f"{len(bad_bytes)} non-ASCII bytes"))
        # Require CRLF everywhere in .bat (no lone LF or lone CR)
        bare_lf = re.search(rb"(?<!\r)\n", raw)
        bare_cr = re.search(rb"\r(?!\n)", raw)
        if bare_lf or bare_cr:
            findings.append(Finding("L3_SYNTAX", "FAIL", "BAT_NOT_CRLF", rel, 1, "expected CRLF line endings"))
        return findings, raw.decode("ascii", errors="replace")

    if ext in BINARY_EXTS or _is_binary_bytes(raw):
        return findings, None

    if raw.startswith(b"\xef\xbb\xbf"):
        findings.append(Finding("L3_SYNTAX", "FAIL", "UTF8_BOM_FORBIDDEN", rel, 1, "UTF-8 BOM detected"))

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        findings.append(Finding("L3_SYNTAX", "FAIL", "INVALID_UTF8", rel, 1, str(exc)))
        return findings, None

    if ext == ".py":
        if b"\r" in raw:
            findings.append(Finding("L3_SYNTAX", "FAIL", "PY_NOT_LF", rel, 1, "CR/CRLF found in .py"))
        pyc_out = tmp_pyc_dir / (hashlib.sha256(rel.encode("utf-8")).hexdigest()[:16] + ".pyc")
        try:
            py_compile.compile(str(fpath), cfile=str(pyc_out), doraise=True)
        except py_compile.PyCompileError as exc:
            findings.append(Finding("L3_SYNTAX", "FAIL", "PY_COMPILE_ERROR", rel, 1, str(exc).splitlines()[0]))

    elif ext in (".js", ".mjs"):
        for lineno, line in enumerate(text.splitlines(), start=1):
            if BACKDROP_FILTER_RE.search(line) and not BACKDROP_FILTER_NONE_RE.search(line):
                findings.append(Finding("L3_SYNTAX", "FAIL", "CSS_BACKDROP_FILTER", rel, lineno, "backdrop-filter"))
        if node_bin:
            proc = subprocess.run(
                [node_bin, "--check", str(fpath)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            if proc.returncode != 0:
                err_line = (proc.stderr or proc.stdout or "node --check failed").strip().splitlines()[0]
                findings.append(Finding("L3_SYNTAX", "FAIL", "NODE_SYNTAX_ERROR", rel, 1, err_line[:160]))
        else:
            findings.append(Finding("L3_SYNTAX", "FAIL", "NODE_MISSING", rel, 0, "node binary unavailable"))

    elif ext == ".css":
        # Strip CSS /* ... */ comments while preserving exact line numbers for real declarations.
        stripped = CSS_BLOCK_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
        for lineno, line in enumerate(stripped.splitlines(), start=1):
            if BACKDROP_FILTER_RE.search(line) and not BACKDROP_FILTER_NONE_RE.search(line):
                findings.append(Finding("L3_SYNTAX", "FAIL", "CSS_BACKDROP_FILTER", rel, lineno, "backdrop-filter:"))

    elif ext == ".json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            findings.append(Finding("L3_SYNTAX", "FAIL", "JSON_PARSE_ERROR", rel, exc.lineno, exc.msg))

    elif ext in (".yaml", ".yml"):
        if yaml is not None:
            try:
                list(yaml.safe_load_all(text))
            except Exception as exc:
                findings.append(Finding("L3_SYNTAX", "FAIL", "YAML_PARSE_ERROR", rel, 1, str(exc).splitlines()[0][:160]))

    elif ext == ".toml":
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            findings.append(Finding("L3_SYNTAX", "FAIL", "TOML_PARSE_ERROR", rel, 1, str(exc)[:160]))

    elif ext == ".md":
        findings.extend(_check_markdown_links(fpath, text, root))

    return findings, text


def _run_batch_ruff(py_files: list[Path], root: Path) -> list[Finding]:
    if not py_files:
        return []
    ruff_bin = shutil.which("ruff")
    cmd = (
        [ruff_bin, "check", "--select", "E9,F821", "--no-cache", "--output-format", "concise"]
        if ruff_bin
        else [sys.executable, "-m", "ruff", "check", "--select", "E9,F821", "--no-cache", "--output-format", "concise"]
    )
    findings: list[Finding] = []
    # Batch in chunks of 60 to stay safely below Windows command-line length limit
    for start in range(0, len(py_files), 60):
        chunk = [str(p) for p in py_files[start : start + 60]]
        proc = subprocess.run(
            cmd + chunk,
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        if proc.returncode == 0:
            continue
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        matched_any = False
        for raw_line in combined.splitlines():
            m = re.match(r"^(.+?):(\d+):\d+:\s*([A-Z]\d+)\s+(.+)$", raw_line.strip())
            if m:
                matched_any = True
                fp_raw, lno_s, code, msg = m.groups()
                try:
                    rel_p = Path(fp_raw).resolve().relative_to(root.resolve()).as_posix()
                except ValueError:
                    rel_p = fp_raw.replace("\\", "/")
                findings.append(Finding("L3_SYNTAX", "FAIL", f"RUFF_{code}", rel_p, int(lno_s), msg[:160]))
        if not matched_any and proc.returncode != 0:
            err_msg = combined.strip().splitlines()[0] if combined.strip() else f"ruff exit={proc.returncode}"
            findings.append(Finding("L3_SYNTAX", "FAIL", "RUFF_EXEC_ERROR", ".", 0, err_msg[:160]))
    return findings


def _check_layer4_code_regressions(rel: str, fpath: Path, text: str) -> list[Finding]:
    """Fail if active .py/.rs/.go code reintroduces retired paths, pane IDs, or private tokens."""
    if fpath.suffix.lower() not in L4_CODE_REGRESSION_EXTS:
        return []
    if rel in L4_CODE_REGRESSION_EXCLUDED_RELS or rel.startswith("tests/"):
        return []
    findings: list[Finding] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        for rule_id, matcher in L4_CODE_REGRESSION_PATTERNS:
            if isinstance(matcher, re.Pattern):
                m = matcher.search(line)
                if m:
                    findings.append(Finding("L4_STRUCTURE", "FAIL", rule_id, rel, lineno, m.group(0)))
            elif matcher in low:
                findings.append(Finding("L4_STRUCTURE", "FAIL", rule_id, rel, lineno, matcher))
    return findings


def _check_layer5_no_console_flash(py_path: Path, text: str, root: Path, *, strict: bool) -> list[Finding]:
    rel = py_path.relative_to(root).as_posix()
    in_scope = (
        "915.code-harness/" in rel
        or "912-001.py/" in rel
        or rel.startswith("scripts/")
        or rel.startswith("packages/")
    )
    if not in_scope:
        return []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return []

    has_guard_const = ("CREATE_NO_WINDOW" in text) or ("0x08000000" in text) or ("134217728" in text)
    findings: list[Finding] = []
    severity = "FAIL" if strict else "WARN"
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func_name = ""
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if node.func.value.id == "subprocess" and node.func.attr in SUBPROCESS_FUNCS:
                func_name = f"subprocess.{node.func.attr}"
        elif isinstance(node.func, ast.Name) and node.func.id in ("Popen",):
            func_name = node.func.id
        if not func_name:
            continue
        has_kw = any(kw.arg == "creationflags" for kw in node.keywords)
        has_star_kw = any(kw.arg is None for kw in node.keywords)
        if not has_kw and not (has_star_kw and has_guard_const):
            findings.append(
                Finding(
                    "L5_NO_CONSOLE_FLASH",
                    severity,
                    "MISSING_CREATE_NO_WINDOW",
                    rel,
                    getattr(node, "lineno", 1),
                    f"{func_name}(...) without creationflags=CREATE_NO_WINDOW",
                )
            )
    return findings


def _check_layer1b_file_privacy(rel: str, fpath: Path) -> list[Finding]:
    """Layer 1B file-level privacy: block plugin personal data.json and leaked binary images."""
    findings: list[Finding] = []
    rel_low = rel.lower()
    fname_low = fpath.name.lower()
    ext_low = fpath.suffix.lower()

    if fname_low == "data.json" and any(rel_low.startswith(p) for p in PLUGIN_DATA_DIR_PREFIXES):
        findings.append(Finding("L1B_PLUGIN_MEDIA_PRIVACY", "FAIL", "PRIV_PLUGIN_DATA_JSON", rel, 0, fpath.name))

    if ext_low in PERSONAL_IMAGE_EXTS:
        if any(rel_low.startswith(p) for p in PLUGIN_DATA_DIR_PREFIXES) or rel_low.startswith(".obsidian/"):
            findings.append(Finding("L1B_PLUGIN_MEDIA_PRIVACY", "FAIL", "PRIV_PLUGIN_IMAGE", rel, 0, fpath.name))
        elif not any(rel_low.startswith(p) for p in PUBLIC_IMAGE_ALLOW_PREFIXES):
            findings.append(Finding("L1B_PLUGIN_MEDIA_PRIVACY", "FAIL", "PRIV_PERSONAL_IMAGE", rel, 0, fpath.name))
    return findings


def _extract_urls_from_line(line: str) -> list[str]:
    out: list[str] = []
    for m in URL_EXTRACT_RE.finditer(line):
        url = m.group(0).rstrip(".,;:!?")
        if url:
            out.append(url)
    return out


def _is_safe_public_git_email(email: str) -> bool:
    low = (email or "").strip().lower()
    if not low or "@" not in low:
        return False
    return (
        low.endswith("@users.noreply.github.com")
        or low.endswith("@noreply.github.com")
        or low.endswith("@example.com")
        or low.endswith("@example.org")
    )


def _check_layer1c_git_identity(root: Path) -> list[Finding]:
    """Fail-closed check: public git repos MUST use GitHub noreply email locally & across all commits."""
    if not (root / ".git").exists():
        return []
    git_bin = shutil.which("git")
    if not git_bin:
        return []
    out: list[Finding] = []
    # 1. Verify effective repo user.email is a noreply address (never inherit personal global Gmail!)
    r_cfg = subprocess.run(
        [git_bin, "-C", str(root), "config", "--get", "user.email"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=15, creationflags=CREATE_NO_WINDOW, check=False,
    )
    cfg_email = r_cfg.stdout.strip()
    if not _is_safe_public_git_email(cfg_email):
        out.append(Finding(
            "L1C_GIT_IDENTITY_PRIVACY", "FAIL", "GIT_CONFIG_NON_NOREPLY_EMAIL",
            ".git/config", 0, "effective user.email is not a GitHub noreply address",
        ))
    # 2. Verify EVERY commit across --all refs has noreply author & committer emails
    r_log = subprocess.run(
        [git_bin, "-C", str(root), "log", "--all", "--format=%H|%ae|%ce"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=15, creationflags=CREATE_NO_WINDOW, check=False,
    )
    if r_log.returncode == 0:
        for ln in r_log.stdout.splitlines():
            parts = ln.split("|")
            if len(parts) != 3:
                continue
            sha, ae, ce = parts[0][:10], parts[1].strip(), parts[2].strip()
            if not _is_safe_public_git_email(ae) or not _is_safe_public_git_email(ce):
                out.append(Finding(
                    "L1C_GIT_IDENTITY_PRIVACY", "FAIL", "GIT_COMMIT_NON_NOREPLY_EMAIL",
                    f".git/commit/{sha}", 0, f"commit {sha} exposes non-noreply author/committer email",
                ))
    return out


def audit_repository(
    root: Path,
    *,
    strict_layer5: bool = False,
    extra_blocklist: Path | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    root = root.resolve()
    findings: list[Finding] = []
    extra_terms = _load_extra_blocklist(extra_blocklist)
    pii_scanner = SaltedPiiScanner(extra_terms=extra_terms)

    l4_findings, all_files = _scan_layer4_structure(root)
    findings.extend(l4_findings)

    py_files: list[Path] = []
    node_bin = shutil.which("node")
    scanned_text_files = 0
    url_locations: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="pub_audit_pyc_") as tmp_dir:
        tmp_pyc_dir = Path(tmp_dir)
        for fpath in all_files:
            rel = fpath.relative_to(root).as_posix()
            # Layer 1 on relative file path itself
            for rule_id, match_txt in pii_scanner.scan_text_line(rel):
                findings.append(Finding("L1_PII", "FAIL", rule_id, rel, 0, f"path:{match_txt}"))
            # Layer 1B file-level plugin data.json & personal binary image checks
            findings.extend(_check_layer1b_file_privacy(rel, fpath))

            try:
                raw = _read_bytes_raw_fd(fpath)
            except OSError as exc:
                findings.append(Finding("L3_SYNTAX", "FAIL", "FILE_READ_ERROR", rel, 0, str(exc)))
                continue

            l3_f, text = _check_layer3_per_file(fpath, raw, root, tmp_pyc_dir, node_bin)
            findings.extend(l3_f)
            if fpath.suffix.lower() == ".py":
                py_files.append(fpath)

            if text is None:
                continue
            scanned_text_files += 1

            for lineno, line in enumerate(text.splitlines(), start=1):
                for url in _extract_urls_from_line(line):
                    locs = url_locations.setdefault(url, [])
                    if len(locs) < 20:
                        locs.append(f"{rel}:{lineno}")
                for rule_id, match_txt in pii_scanner.scan_text_line(line):
                    findings.append(Finding("L1_PII", "FAIL", rule_id, rel, lineno, match_txt))
                for priv_rule, priv_re in MEDIA_PRIVACY_PATTERNS:
                    pm = priv_re.search(line)
                    if pm:
                        snip = pm.group(0)
                        red = snip[:12] + "..." + snip[-4:] if len(snip) > 20 else snip
                        findings.append(Finding("L1B_PLUGIN_MEDIA_PRIVACY", "FAIL", priv_rule, rel, lineno, red))
                for sec_rule, sec_re in SECRET_PATTERNS:
                    sm = sec_re.search(line)
                    if sm:
                        snippet = sm.group(0)
                        redacted = snippet[:8] + "..." + snippet[-4:] if len(snippet) > 14 else "<redacted-secret>"
                        findings.append(Finding("L2_SECRET", "FAIL", sec_rule, rel, lineno, redacted))

            if fpath.suffix.lower() in L4_CODE_REGRESSION_EXTS:
                findings.extend(_check_layer4_code_regressions(rel, fpath, text))

            if fpath.suffix.lower() == ".py":
                findings.extend(_check_layer5_no_console_flash(fpath, text, root, strict=strict_layer5))

    findings.extend(_check_layer1c_git_identity(root))
    findings.extend(_run_batch_ruff(py_files, root))

    blocking = [f for f in findings if f.severity == "FAIL"]
    warnings = [f for f in findings if f.severity == "WARN"]
    layer_counts: dict[str, dict[str, int]] = {}
    for layer_key in (
        "L1_PII",
        "L1B_PLUGIN_MEDIA_PRIVACY",
        "L1C_GIT_IDENTITY_PRIVACY",
        "L2_SECRET",
        "L3_SYNTAX",
        "L4_STRUCTURE",
        "L5_NO_CONSOLE_FLASH",
    ):
        layer_counts[layer_key] = {
            "fail": sum(1 for f in blocking if f.layer == layer_key),
            "warn": sum(1 for f in warnings if f.layer == layer_key),
        }

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    sorted_urls = [
        {"url": u, "count": len(url_locations[u]), "locations": url_locations[u]}
        for u in sorted(url_locations.keys())
    ]
    return {
        "ok": len(blocking) == 0,
        "verdict": "PASS" if len(blocking) == 0 else "FAIL",
        "root": str(root),
        "elapsed_ms": elapsed_ms,
        "files_total": len(all_files),
        "text_files_scanned": scanned_text_files,
        "py_files_checked": len(py_files),
        "unique_url_count": len(sorted_urls),
        "blocking_count": len(blocking),
        "warning_count": len(warnings),
        "layers": layer_counts,
        "findings": [asdict(f) for f in findings],
        "urls": sorted_urls,
    }


def _format_human_report(report: dict[str, Any], *, quiet: bool = False) -> str:
    lines: list[str] = []
    if not quiet:
        lines.append("=== 5-Layer Nuclear Public Release Gate (obsidian-llm-wiki-os) ===")
        lines.append(
            f"Root: {report['root']} | Files: {report['files_total']} "
            f"(text={report['text_files_scanned']}, py={report['py_files_checked']}) | "
            f"Elapsed: {report['elapsed_ms']} ms"
        )
        lines.append("")
        lines.append("Layer Summary:")
        for lname, cnt in report["layers"].items():
            status = "PASS" if cnt["fail"] == 0 else "FAIL"
            lines.append(f"  - {lname:<20} : {status} (fail={cnt['fail']}, warn={cnt['warn']})")
    if report["findings"]:
        lines.append("")
        lines.append("FILE:LINE | LAYER | SEVERITY | RULE | MATCH")
        lines.append("-" * 78)
        for item in report["findings"]:
            lines.append(
                f"{item['file']}:{item['line']} | {item['layer']} | {item['severity']} | "
                f"{item['rule']} | {item['match']}"
            )
    lines.append("")
    lines.append(
        f"VERDICT: {report['verdict']} (blocking={report['blocking_count']}, warnings={report['warning_count']})"
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="5-Layer Nuclear Public Release Auditor for obsidian-llm-wiki-os."
    )
    parser.add_argument(
        "--root",
        default="",
        help="Repository root to audit (default: parent directory of scripts/).",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON report to stdout.")
    parser.add_argument(
        "--json-out",
        default="",
        help="Write machine-readable UTF-8 LF JSON report directly to a file (avoids PowerShell UTF-16 redirection).",
    )
    parser.add_argument(
        "--strict-layer5",
        action="store_true",
        help="Treat Layer 5 missing CREATE_NO_WINDOW warnings as blocking FAIL.",
    )
    parser.add_argument(
        "--extra-blocklist",
        default="",
        help="Optional local newline-delimited plaintext blocklist file (kept outside public repo).",
    )
    parser.add_argument(
        "--dump-urls",
        action="store_true",
        help="Extract and emit all unique https?:// URLs found in the repository (exit 0).",
    )
    parser.add_argument("--quiet", action="store_true", help="Print only findings and final verdict.")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]
    extra_p = Path(args.extra_blocklist).resolve() if args.extra_blocklist else None
    report = audit_repository(root, strict_layer5=bool(args.strict_layer5), extra_blocklist=extra_p)

    if args.dump_urls:
        url_payload = {
            "root": report["root"],
            "url_count": report["unique_url_count"],
            "urls": report["urls"],
        }
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(url_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        if args.json:
            print(json.dumps(url_payload, indent=2, ensure_ascii=False))
        else:
            for item in report["urls"]:
                print(item["url"])
        return 0

    report_out = {k: v for k, v in report.items() if k != "urls"}
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(report_out, indent=2, ensure_ascii=False))
    else:
        print(_format_human_report(report_out, quiet=bool(args.quiet)))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
