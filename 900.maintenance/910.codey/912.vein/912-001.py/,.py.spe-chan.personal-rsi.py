#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Personal Spe-chan Recursive Self-Improvement (RSI) Engine (Universal Public Edition).

Cross-platform Python 3.12+ stdlib-first closed-loop RSI engine with optional local
Ollama (Qwen3.8-4B / ImaJev-2B / Spark-X2.6-1.7B) and OpenDecider integration.

Zero hardcoded personal domains, zero personal paths, and zero cloud API cost:
every user's Spe-chan grows organically from their own vault notes (frontmatter &
tags), query telemetry, blunder logs, and maintenance script ASTs.

Subcommands:
    init       Bootstrap personal RSI profile, empty calibration, and directories.
    observe    Inspect OS/endpoint health, notes, telemetry, blunders, and script ASTs.
    mine-gaps  Organically mine grounded alias/expansion/code/blunder gaps.
    propose    Rank lossless RSI proposals (deterministic offline + optional local LLM).
    evaluate   Before/After dynamic goldset recall, 0-FP negative control, overfitting & GUARDIAN checks.
    promote    Dry-run by default; with --auto-apply creates snapshot, updates calibration, logs SHA-256 ledger.
    rollback   1-command lossless restoration from snapshot backup verified by pre-promotion SHA-256.
    dashboard  Render Markdown RSI status dashboard (UTF-8 no-BOM, LF).
    cycle      Run full closed-loop pipeline: init -> observe -> mine-gaps -> propose -> evaluate -> promote -> dashboard.
"""
# @spec-list:start
# - plane: intelligence
# - archetype: governor
# - mechanics: pipeline, validation, atomic-write, audit-ledger
# - resource: vault-md, json-config, ast-python, http-loopback
# - binding: ollama-optional, opendecider-optional, wiki-daemon-optional
# - effect: effect/fs-read, effect/fs-write, effect/net-loopback-optional
# - contract: cli-argparse, json-report, dry-run-default, lossless-guardian, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import copy
import ctypes
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import sys
import tempfile
from typing import Any
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request


SCHEMA_VERSION = "2.0.1"
DEFAULT_TEMPLATE_REL = "packages/ai-stack/spe_chan_rsi_profile.template.json"


def _load_fid_resolver_mod(vault: Path | None = None) -> Any | None:
    if "hrn_folder_resolver" in sys.modules:
        return sys.modules["hrn_folder_resolver"]
    root = vault or resolve_vault_root(None)
    fr_path = root / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    if not fr_path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("hrn_folder_resolver", fr_path)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _fid_rel(fid: str, fallback: str, vault: Path | None = None) -> str:
    mod = _load_fid_resolver_mod(vault)
    if mod is not None and hasattr(mod, "rel_dir_by_id"):
        try:
            resolved = str(mod.rel_dir_by_id(fid, fallback=fallback, vault=vault)).strip()
            if resolved:
                return resolved.replace("\\", "/")
        except Exception:
            pass
    return fallback


SKIP_SCAN_DIRS: frozenset[str] = frozenset({
    ".git",
    ".obsidian",
    ".trash",
    ".venv",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    "__pycache__",
    "node_modules",
    "target",
    "rsi-backups",
    "audit-wt",
})

GENERIC_STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "into", "about", "what",
    "when", "where", "which", "how", "why", "are", "was", "were", "have", "has",
    "note", "notes", "md", "file", "files", "index", "readme", "docs", "doc",
    "guide", "summary", "overview", "template", "example", "test", "tests",
    "title", "alias", "aliases", "tags", "type", "created", "modified",
    "그리고", "에서", "으로", "대한", "관련", "정리", "문서", "노트", "파일", "폴더",
    "무엇", "어떻게", "설명", "요약", "목록", "전체", "기본", "설정",
})

FORBIDDEN_LOSSY_MARKERS: tuple[str, ...] = (
    "delete_existing_aliases",
    "truncate_calibration",
    "disable_readonly_jail",
    "disable_abstention_guard",
    "skip_negative_control",
    "drop_user_notes",
    "force_overwrite_without_backup",
)

SYNTHETIC_NEGATIVE_PROBES: tuple[str, ...] = (
    "zxqv_ungrounded_celestial_frobnicator_9917",
    "qwrk_nonexistent_hyperbolic_widget_4402",
    "mnbv_phantom_alchemical_chronometer_7731",
    "plkj_synthetic_abstain_probe_8824",
    "vbnm_out_of_vault_negative_control_5190",
)

FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
TOKEN_RE = re.compile(r"[A-Za-z0-9가-힣][A-Za-z0-9가-힣._/-]{1,48}")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
UNRESOLVED_BLUNDER_RE = re.compile(r"(?:unresolved|open|todo|미해결|반복|recurr)", re.I)
GUARD_REF_RE = re.compile(r"(?:R-[A-Z]+-\d+|pytest|tcheck|guard|hook|validator|\.py\b|\.rs\b)", re.I)


def default_profile_dict(vault: Path | None = None) -> dict[str, Any]:
    """Return built-in fallback profile resolved via permanent folder file_ids."""
    raw_rel = _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw", vault=vault)
    vault_rel = _fid_rel("dttqnjmvhe", fallback="100.Atlas", vault=vault)
    areas_rel = _fid_rel("sybellfmak", fallback="300.Field", vault=vault)
    corskill_rel = _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill", vault=vault)
    cskill_rel = _fid_rel("jyu0e5spbk", fallback="900.maintenance/920.prompt/921.skill/921-000.cskill", vault=vault)
    py_rel = _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py", vault=vault)
    json_rel = _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json", vault=vault)
    logs_rel = _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs", vault=vault)
    test_rel = _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test", vault=vault)

    return {
        "schemaVersion": SCHEMA_VERSION,
        "profileId": "personal-default",
        "description": (
            "User-owned Personal Spe-chan RSI profile with zero hardcoded personal domains."
        ),
        "endpoints": {
            "ollama": "http://127.0.0.1:11434",
            "opendecider": "http://127.0.0.1:8000/v1/systemone",
            "wikiReadonlyDaemon": "http://127.0.0.1:18793",
        },
        "ollamaSlots": {
            "plannerModel": "qwen3.8-4b:latest",
            "criticModel": "imajev-2b-gguf-cpu:latest",
            "synthesisModel": "spark-x2.6-1.7b:latest",
            "criticNumGpu": 0,
            "plannerKeepAlive": 0,
            "synthesisKeepAlive": 0,
            "criticTemperature": 1.646,
            "useLocalLlmOptional": True,
            "httpTimeoutSec": 8,
        },
        "paths": {
            "notesRoots": [raw_rel, vault_rel, areas_rel],
            "blunderDirs": [corskill_rel],
            "scriptsDirs": [py_rel],
            "cskillDir": cskill_rel,
            "telemetryJsonl": f"{logs_rel}/,.jsonl.spe-chan-rsi-telemetry.jsonl",
            "calibrationJson": f"{json_rel}/,.json.spe-chan-rsi-calibration.json",
            "stateJson": f"{json_rel}/,.json.spe-chan-rsi-state.json",
            "proposalsJson": f"{json_rel}/,.json.spe-chan-rsi-proposals.json",
            "ledgerJsonl": f"{logs_rel}/,.jsonl.spe-chan-rsi-ledger.jsonl",
            "backupsDir": f"{logs_rel}/rsi-backups",
            "dashboardMd": f"{test_rel}/,.test.personal-rsi-status.md",
        },
        "thresholds": {
            "minNoteSupportForExpansion": 2,
            "minAliasLength": 2,
            "maxAliasesPerCycle": 30,
            "maxExpansionsPerCycle": 20,
            "maxAliasFanoutPerEntity": 8,
            "minRecallGainForPromotion": 0.0,
            "maxNegativeFalsePositives": 0,
            "opendeciderSharpThreshold": 0.85,
            "lowScoreTelemetryCutoff": 0.62,
        },
        "safetyGuards": {
            "defaultDryRun": True,
            "guardianLosslessInvariant": True,
            "requireZeroNegativeRegression": True,
            "requireSnapshotBeforePromote": True,
            "requireSha256Ledger": True,
            "triggerWarmDaemonReload": True,
            "forbidDomains": [],
        },
        "organicSeeds": {
            "domainSeeds": [],
            "customAliases": {},
            "queryExpansions": {},
            "extraNegativeQueries": [],
        },
    }


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def make_cycle_id(prefix: str = "rsi-personal") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    nonce = hashlib.sha256(
        f"{stamp}:{os.getpid()}:{datetime.now(timezone.utc).microsecond}".encode("utf-8")
    ).hexdigest()[:6]
    return f"{prefix}-{stamp}-{nonce}"


def calc_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def calc_file_sha256(path: Path) -> str:
    if not path.is_file():
        return ""
    return calc_sha256_bytes(path.read_bytes())


def atomic_write_text(path: Path, text: str) -> str:
    """Atomically write UTF-8 (no BOM, LF) text and return full SHA-256 hex."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    raw = normalized.encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(prefix=".rsi_tmp_", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return calc_sha256_bytes(raw)


def atomic_write_json(path: Path, payload: Any) -> str:
    return atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(line)
        fh.flush()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError:
            continue
    return rows


def _is_vault_root_dir(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())
    )


def resolve_vault_root(explicit_vault: str | None = None) -> Path:
    """Resolve vault root dynamically via --vault -> OBSIDIAN_VAULT_ROOT/VAULT_ROOT -> ancestor VAULT.md/space.md -> cwd."""
    if explicit_vault:
        return Path(explicit_vault).expanduser().resolve()
    env_root = os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip() or os.environ.get("VAULT_ROOT", "").strip()
    if env_root:
        cand = Path(env_root).expanduser().resolve()
        if cand.is_dir():
            return cand
    here = Path(__file__).resolve()
    for parent in here.parents:
        if _is_vault_root_dir(parent):
            return parent
    for parent in [Path.cwd().resolve(), *Path.cwd().resolve().parents]:
        if _is_vault_root_dir(parent):
            return parent
    return Path.cwd().resolve()


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


def resolve_profile_path(vault: Path, explicit_profile: str | None = None) -> Path:
    if explicit_profile:
        p = Path(explicit_profile).expanduser()
        return p.resolve() if p.is_absolute() else (vault / p).resolve()
    json_rel = _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json", vault=vault)
    return (vault / json_rel / ",.json.spe-chan-rsi-profile.json").resolve()


def load_profile(vault: Path, explicit_profile: str | None = None) -> tuple[dict[str, Any], Path]:
    profile_path = resolve_profile_path(vault, explicit_profile)
    base = default_profile_dict(vault)
    if profile_path.is_file():
        try:
            loaded = json.loads(profile_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(loaded, dict):
                return _deep_merge(base, loaded), profile_path
        except json.JSONDecodeError:
            pass
    return base, profile_path


def resolve_rel_path(vault: Path, rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (vault / p)


def empty_calibration() -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "seededFromVaultOnly": True,
        "updatedAt": now_iso(),
        "cycleId": "init",
        "aliases": {},
        "query_expansions": {},
        "metadata": {
            "entity_count": 0,
            "alias_count": 0,
            "expansion_count": 0,
        },
    }


def load_calibration(path: Path, profile: dict[str, Any]) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, dict):
                cal = empty_calibration()
                cal.update(data)
                if not isinstance(cal.get("aliases"), dict):
                    cal["aliases"] = {}
                if not isinstance(cal.get("query_expansions"), dict):
                    cal["query_expansions"] = {}
                return cal
        except json.JSONDecodeError:
            pass
    cal = empty_calibration()
    seeds = profile.get("organicSeeds", {})
    if isinstance(seeds, dict):
        if isinstance(seeds.get("customAliases"), dict):
            cal["aliases"] = copy.deepcopy(seeds["customAliases"])
        if isinstance(seeds.get("queryExpansions"), dict):
            cal["query_expansions"] = copy.deepcopy(seeds["queryExpansions"])
    return cal


# ---------------------------------------------------------------------------
# Cross-Platform Health & Optional Local HTTP Probes
# ---------------------------------------------------------------------------

def probe_tcp(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _endpoint_host_port(url: str, default_port: int) -> tuple[str, int]:
    parsed = urllib_parse.urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or default_port
    return host, port


def get_system_health(vault: Path, profile: dict[str, Any]) -> dict[str, Any]:
    """Cross-platform OS, memory, disk, and local loopback endpoint health check."""
    ram_total_gb: float | None = None
    ram_avail_gb: float | None = None

    if os.name == "nt":
        try:
            class _MemStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemStatusEx()
            stat.dwLength = ctypes.sizeof(_MemStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                ram_total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
                ram_avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
        except Exception:
            pass
    else:
        meminfo = Path("/proc/meminfo")
        if meminfo.is_file():
            try:
                kv: dict[str, int] = {}
                for ln in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                    parts = ln.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        kv[parts[0].rstrip(":")] = int(parts[1])
                if "MemTotal" in kv:
                    ram_total_gb = round(kv["MemTotal"] / (1024 ** 2), 2)
                if "MemAvailable" in kv:
                    ram_avail_gb = round(kv["MemAvailable"] / (1024 ** 2), 2)
            except OSError:
                pass

    disk_free_gb: float | None = None
    try:
        usage = shutil.disk_usage(str(vault))
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
    except OSError:
        pass

    endpoints = profile.get("endpoints", {})
    ollama_host, ollama_port = _endpoint_host_port(str(endpoints.get("ollama", "http://127.0.0.1:11434")), 11434)
    decider_host, decider_port = _endpoint_host_port(str(endpoints.get("opendecider", "http://127.0.0.1:8000/v1/systemone")), 8000)
    warm_host, warm_port = _endpoint_host_port(str(endpoints.get("wikiReadonlyDaemon", "http://127.0.0.1:18793")), 18793)

    return {
        "os": platform.system(),
        "release": platform.release(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count() or 1,
        "ram_total_gb": ram_total_gb,
        "ram_avail_gb": ram_avail_gb,
        "disk_free_gb": disk_free_gb,
        "endpoints_online": {
            "ollama": probe_tcp(ollama_host, ollama_port),
            "opendecider": probe_tcp(decider_host, decider_port),
            "wiki_readonly_daemon": probe_tcp(warm_host, warm_port),
        },
    }


def _http_post_json(url: str, payload: dict[str, Any], timeout: float) -> dict[str, Any] | None:
    req = urllib_request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else {"raw": obj}
    except (urllib_error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None


def _http_get_json(url: str, timeout: float) -> Any:
    req = urllib_request.Request(url, method="GET")
    try:
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except (urllib_error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Organic Vault Corpus, Telemetry, Blunder & Script AST Observation
# ---------------------------------------------------------------------------

def _unquote(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1].strip()
    return s


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Dependency-free YAML frontmatter subset parser for standard vault metadata."""
    m = FM_BLOCK_RE.match(text)
    if not m:
        return {}, text
    fm_raw = m.group(1)
    body = text[m.end():]
    data: dict[str, Any] = {}
    current_list_key: str | None = None

    for raw_line in fm_raw.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line.startswith((" ", "\t")) and current_list_key is not None:
            stripped = raw_line.strip()
            if stripped.startswith("-"):
                item = stripped[1:].strip()
                if "  #" in item:
                    item = item.split("  #", 1)[0].strip()
                val = _unquote(item)
                if val:
                    data.setdefault(current_list_key, []).append(val)
            continue
        current_list_key = None
        if ":" not in raw_line:
            continue
        key, rest = raw_line.split(":", 1)
        key = key.strip()
        rest = rest.strip()
        if not key:
            continue
        if rest == "":
            data[key] = []
            current_list_key = key
        elif rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            items = [_unquote(tok) for tok in inner.split(",") if _unquote(tok)] if inner else []
            data[key] = items
        else:
            if "  #" in rest:
                rest = rest.split("  #", 1)[0].strip()
            data[key] = _unquote(rest)
    return data, body


def _as_str_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def scan_vault_notes(vault: Path, profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Organically scan user Markdown notes across configured roots without hardcoded domains."""
    roots = profile.get("paths", {}).get("notesRoots", [])
    seen_paths: set[str] = set()
    notes: list[dict[str, Any]] = []

    for root_rel in roots:
        root_dir = resolve_rel_path(vault, str(root_rel))
        if not root_dir.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root_dir):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_SCAN_DIRS and not d.startswith("."))
            for fname in sorted(filenames):
                if not fname.endswith(".md"):
                    continue
                if fname.startswith((",.map.", ",.raw.", ",.base.", ",.ui.")) or fname in ("AGENTS.md", "VAULT.md", "space.md"):
                    continue
                fp = Path(dirpath) / fname
                try:
                    rel = fp.relative_to(vault).as_posix()
                except ValueError:
                    rel = fp.as_posix()
                if rel in seen_paths:
                    continue
                seen_paths.add(rel)
                if fp.stem == fp.parent.name:
                    continue
                try:
                    raw = fp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                fm, body = parse_frontmatter(raw)
                title = str(fm.get("title", "")).strip() or fp.stem
                aliases = _as_str_list(fm.get("aliases"))
                tags = _as_str_list(fm.get("tags"))
                targets = _as_str_list(fm.get("target"))
                spaces = _as_str_list(fm.get("space"))
                matters = _as_str_list(fm.get("matter"))
                energies = _as_str_list(fm.get("energy"))
                personality = _as_str_list(fm.get("personality"))
                file_id = str(fm.get("file_id", "")).strip()
                headings = [m.group(2).strip() for m in HEADING_RE.finditer(body[:4000])][:12]
                notes.append({
                    "rel_path": rel,
                    "stem": fp.stem,
                    "title": title,
                    "file_id": file_id,
                    "aliases": aliases,
                    "tags": tags,
                    "target": targets,
                    "space": spaces,
                    "matter": matters,
                    "energy": energies,
                    "personality": personality,
                    "headings": headings,
                })
    return notes


def drain_and_read_telemetry(vault: Path, profile: dict[str, Any], allow_http: bool = True) -> dict[str, Any]:
    """Read local query telemetry JSONL and optionally drain live :18793/telemetry."""
    tel_path = resolve_rel_path(vault, str(profile["paths"]["telemetryJsonl"]))
    drained = 0
    if allow_http:
        warm_base = str(profile.get("endpoints", {}).get("wikiReadonlyDaemon", "")).rstrip("/")
        if warm_base:
            host, port = _endpoint_host_port(warm_base, 18793)
            if probe_tcp(host, port, timeout=0.4):
                payload = _http_get_json(f"{warm_base}/telemetry", timeout=2.0)
                items = (
                    payload.get("events", [])
                    if isinstance(payload, dict)
                    else (payload if isinstance(payload, list) else [])
                )
                for ev in items:
                    if isinstance(ev, dict) and ev.get("query"):
                        append_jsonl(tel_path, ev)
                        drained += 1

    records = read_jsonl(tel_path)
    low_cutoff = float(profile.get("thresholds", {}).get("lowScoreTelemetryCutoff", 0.62))
    zero_hit: list[dict[str, Any]] = []
    low_conf: list[dict[str, Any]] = []
    for rec in records:
        q = str(rec.get("query", "")).strip()
        if not q:
            continue
        hits = int(rec.get("hits", 0) or 0)
        score = float(rec.get("top_score", 0.0) or 0.0)
        abstained = bool(rec.get("abstained", False))
        if hits == 0 or abstained:
            zero_hit.append(rec)
        elif score < low_cutoff:
            low_conf.append(rec)
    return {
        "telemetry_path": tel_path.as_posix(),
        "drained_live": drained,
        "total_events": len(records),
        "zero_hit_count": len(zero_hit),
        "low_confidence_count": len(low_conf),
        "records": records,
    }


def scan_blunder_logs(vault: Path, profile: dict[str, Any]) -> dict[str, Any]:
    """Scan user's corskill blunder logs for unresolved or unguarded recurring patterns."""
    blunder_dirs = profile.get("paths", {}).get("blunderDirs", [])
    files_scanned = 0
    entries_total = 0
    unguarded_entries: list[dict[str, str]] = []

    for rel_dir in blunder_dirs:
        bdir = resolve_rel_path(vault, str(rel_dir))
        if not bdir.is_dir():
            continue
        for fp in sorted(bdir.glob("*.md")):
            if "blunder" not in fp.name.lower() and "mistake" not in fp.name.lower():
                continue
            files_scanned += 1
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            blocks = re.split(r"(?m)^(?=#{2,4}\s+|-\s+\*\*)", text)
            for blk in blocks:
                snippet = blk.strip()
                if len(snippet) < 25:
                    continue
                entries_total += 1
                if UNRESOLVED_BLUNDER_RE.search(snippet) and not GUARD_REF_RE.search(snippet):
                    first_line = snippet.splitlines()[0][:140]
                    unguarded_entries.append({
                        "file": fp.relative_to(vault).as_posix(),
                        "summary": first_line,
                    })
    return {
        "files_scanned": files_scanned,
        "entries_total": entries_total,
        "unguarded_count": len(unguarded_entries),
        "unguarded_samples": unguarded_entries[:25],
    }


def scan_scripts_ast(vault: Path, profile: dict[str, Any]) -> dict[str, Any]:
    """Inspect user maintenance Python scripts via stdlib ast for deterministic safety/protocol gaps."""
    scripts_dirs = profile.get("paths", {}).get("scriptsDirs", [])
    cskill_dir = resolve_rel_path(vault, str(profile.get("paths", {}).get("cskillDir", "")))
    existing_cskills = {p.stem.lower() for p in cskill_dir.glob("*.md")} if cskill_dir.is_dir() else set()

    scripts_checked = 0
    syntax_errors: list[dict[str, Any]] = []
    missing_timeout: list[dict[str, Any]] = []
    missing_no_window: list[dict[str, Any]] = []
    swallowed_except: list[dict[str, Any]] = []
    missing_cskill: list[str] = []

    for rel_dir in scripts_dirs:
        sdir = resolve_rel_path(vault, str(rel_dir))
        if not sdir.is_dir():
            continue
        for sp in sorted(sdir.glob("*.py")):
            scripts_checked += 1
            rel = sp.relative_to(vault).as_posix()
            try:
                src = sp.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(src, filename=str(sp))
            except (OSError, SyntaxError) as exc:
                syntax_errors.append({"file": rel, "error": str(exc)})
                continue

            if sp.name.startswith(",.py.") and cskill_dir.is_dir():
                expected_stem = f",.cskill.{sp.name[2:-3]}".lower()
                if expected_stem not in existing_cskills:
                    missing_cskill.append(rel)

            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    func_name = ""
                    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                        func_name = f"{node.func.value.id}.{node.func.attr}"
                    if func_name in ("subprocess.run", "subprocess.Popen", "subprocess.check_output"):
                        kw_names = {kw.arg for kw in node.keywords if kw.arg}
                        if func_name != "subprocess.Popen" and "timeout" not in kw_names:
                            missing_timeout.append({"file": rel, "line": node.lineno, "call": func_name})
                        if "creationflags" not in kw_names:
                            missing_no_window.append({"file": rel, "line": node.lineno, "call": func_name})
                elif isinstance(node, ast.ExceptHandler):
                    if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                        swallowed_except.append({"file": rel, "line": node.lineno})

    return {
        "scripts_checked": scripts_checked,
        "syntax_errors_count": len(syntax_errors),
        "syntax_errors": syntax_errors[:20],
        "missing_timeout_count": len(missing_timeout),
        "missing_timeout": missing_timeout[:20],
        "missing_no_window_count": len(missing_no_window),
        "missing_no_window": missing_no_window[:20],
        "swallowed_except_count": len(swallowed_except),
        "swallowed_except": swallowed_except[:20],
        "missing_cskill_count": len(missing_cskill),
        "missing_cskill": missing_cskill[:25],
    }


def run_observe(vault: Path, profile: dict[str, Any], allow_http: bool = True) -> dict[str, Any]:
    health = get_system_health(vault, profile)
    notes = scan_vault_notes(vault, profile)
    telemetry = drain_and_read_telemetry(vault, profile, allow_http=allow_http)
    blunders = scan_blunder_logs(vault, profile)
    ast_ops = scan_scripts_ast(vault, profile)

    unique_tags = sorted({t for n in notes for t in n["tags"]})
    missing_fid_notes = [n["rel_path"] for n in notes if not n["file_id"]]

    return {
        "schemaVersion": SCHEMA_VERSION,
        "observed_at": now_iso(),
        "vault_root": vault.as_posix(),
        "system_health": health,
        "vault_corpus": {
            "notes_count": len(notes),
            "unique_tags_count": len(unique_tags),
            "notes_with_aliases": sum(1 for n in notes if n["aliases"]),
            "missing_file_id_count": len(missing_fid_notes),
            "missing_file_id_samples": missing_fid_notes[:15],
        },
        "telemetry": {
            "telemetry_path": telemetry["telemetry_path"],
            "drained_live": telemetry["drained_live"],
            "total_events": telemetry["total_events"],
            "zero_hit_count": telemetry["zero_hit_count"],
            "low_confidence_count": telemetry["low_confidence_count"],
        },
        "blunders": blunders,
        "ast_opportunities": ast_ops,
    }


# ---------------------------------------------------------------------------
# Organic Gap Mining (Grounded Strictly in User's Own Vault)
# ---------------------------------------------------------------------------

def _normalize_key(text: str) -> str:
    return re.sub(r"[\s_-]+", " ", text.strip().lower()).strip()


def _extract_meaningful_tokens(text: str, min_len: int = 2) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for m in TOKEN_RE.finditer(text.lower()):
        tok = m.group(0).strip("._/-")
        if len(tok) < min_len or tok.isdigit() or tok in GENERIC_STOPWORDS:
            continue
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _generate_alias_variants(canonical: str, raw_aliases: list[str], min_len: int) -> list[str]:
    """Generate clean normalized variants solely from the note's own title/aliases/target."""
    candidates: list[str] = []
    seen: set[str] = set()
    for item in [canonical, *raw_aliases]:
        s = item.strip()
        if not s:
            continue
        forms = [
            s.lower(),
            re.sub(r"[_-]+", " ", s.lower()).strip(),
            re.sub(r"[\s_-]+", "", s.lower()).strip(),
        ]
        camel = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s).lower().strip()
        if camel:
            forms.append(camel)
        for f in forms:
            f_clean = re.sub(r"\s+", " ", f).strip()
            if len(f_clean) < min_len or f_clean in GENERIC_STOPWORDS or f_clean.isdigit():
                continue
            if f_clean == canonical.lower():
                continue
            if f_clean not in seen:
                seen.add(f_clean)
                candidates.append(f_clean)
    return candidates


def mine_organic_gaps(
    vault: Path,
    profile: dict[str, Any],
    calibration: dict[str, Any],
    notes: list[dict[str, Any]] | None = None,
    telemetry: dict[str, Any] | None = None,
    blunders: dict[str, Any] | None = None,
    ast_ops: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Organically discover grounded aliases, query expansions, and code/blunder gaps."""
    notes = notes if notes is not None else scan_vault_notes(vault, profile)
    telemetry = telemetry if telemetry is not None else drain_and_read_telemetry(vault, profile, allow_http=False)
    blunders = blunders if blunders is not None else scan_blunder_logs(vault, profile)
    ast_ops = ast_ops if ast_ops is not None else scan_scripts_ast(vault, profile)

    th = profile.get("thresholds", {})
    min_support = max(1, int(th.get("minNoteSupportForExpansion", 2)))
    min_alias_len = max(2, int(th.get("minAliasLength", 2)))
    max_aliases = max(1, int(th.get("maxAliasesPerCycle", 30)))
    max_expansions = max(1, int(th.get("maxExpansionsPerCycle", 20)))
    max_fanout = max(1, int(th.get("maxAliasFanoutPerEntity", 8)))
    forbid_domains = {
        str(d).strip().lower()
        for d in profile.get("safetyGuards", {}).get("forbidDomains", [])
        if str(d).strip()
    }

    existing_aliases: dict[str, str] = {
        str(k).strip().lower(): str(v).strip()
        for k, v in calibration.get("aliases", {}).items()
        if str(k).strip() and str(v).strip()
    }
    existing_expansions: dict[str, list[str]] = {
        str(k).strip().lower(): [str(x).strip() for x in v if str(x).strip()]
        for k, v in calibration.get("query_expansions", {}).items()
        if isinstance(v, list) and str(k).strip()
    }

    alias_owners: dict[str, set[str]] = defaultdict(set)
    alias_sources: dict[str, list[str]] = defaultdict(list)
    entity_canonicals: dict[str, list[str]] = defaultdict(list)

    for note in notes:
        note_tags_low = {t.lower() for t in note["tags"]}
        if forbid_domains and any(any(fd in tg for fd in forbid_domains) for tg in note_tags_low):
            continue
        entity_names = note["target"] or [note["title"]]
        for ent in entity_names:
            ent_clean = ent.strip()
            if len(ent_clean) < min_alias_len:
                continue
            entity_canonicals[ent_clean].append(note["rel_path"])
            for v in _generate_alias_variants(ent_clean, note["aliases"], min_alias_len):
                alias_owners[v].add(ent_clean)
                if len(alias_sources[v]) < 5 and note["rel_path"] not in alias_sources[v]:
                    alias_sources[v].append(note["rel_path"])

    entity_fanout: Counter[str] = Counter(existing_aliases.values())
    candidate_aliases: list[dict[str, Any]] = []
    ambiguous_rejected = 0

    for alias_key in sorted(alias_owners.keys()):
        owners = alias_owners[alias_key]
        if len(owners) != 1:
            ambiguous_rejected += 1
            continue
        canonical = next(iter(owners))
        if alias_key in existing_aliases:
            continue
        if entity_fanout[canonical] >= max_fanout:
            continue
        entity_fanout[canonical] += 1
        candidate_aliases.append({
            "alias": alias_key,
            "canonical": canonical,
            "support_count": len(alias_sources[alias_key]),
            "source_notes": alias_sources[alias_key],
        })
        if len(candidate_aliases) >= max_aliases:
            break

    concept_to_tags: dict[str, Counter[str]] = defaultdict(Counter)
    concept_to_notes: dict[str, set[str]] = defaultdict(set)

    for note in notes:
        tags = [t.strip() for t in note["tags"] if t.strip()]
        if not tags:
            continue
        if forbid_domains and any(any(fd in tg.lower() for fd in forbid_domains) for tg in tags):
            continue
        concepts: set[str] = set()
        for field in (note["matter"], note["energy"], note["space"], note["target"], note["aliases"]):
            for item in field:
                for tok in _extract_meaningful_tokens(item, min_len=min_alias_len):
                    concepts.add(tok)
        for tok in _extract_meaningful_tokens(note["title"], min_len=min_alias_len):
            concepts.add(tok)
        for concept in concepts:
            concept_to_notes[concept].add(note["rel_path"])
            for tg in tags:
                concept_to_tags[concept][tg] += 1

    candidate_expansions: list[dict[str, Any]] = []
    seen_exp_keys: set[str] = set(existing_expansions.keys())

    for concept in sorted(concept_to_notes.keys()):
        if concept in seen_exp_keys:
            continue
        supporting_notes = sorted(concept_to_notes[concept])
        if len(supporting_notes) < min_support:
            continue
        top_tags = [
            tg for tg, cnt in concept_to_tags[concept].most_common(4)
            if cnt >= min_support and tg.lower() != concept
        ]
        if not top_tags:
            continue
        seen_exp_keys.add(concept)
        candidate_expansions.append({
            "term": concept,
            "expansions": top_tags,
            "origin": "frontmatter_cooccurrence",
            "support_count": len(supporting_notes),
            "source_notes": supporting_notes[:6],
        })
        if len(candidate_expansions) >= max_expansions:
            break

    low_cutoff = float(th.get("lowScoreTelemetryCutoff", 0.62))
    if len(candidate_expansions) < max_expansions:
        for rec in telemetry.get("records", []):
            q = str(rec.get("query", "")).strip()
            hits = int(rec.get("hits", 0) or 0)
            score = float(rec.get("top_score", 0.0) or 0.0)
            abstained = bool(rec.get("abstained", False))
            if not q or (hits > 0 and not abstained and score >= low_cutoff):
                continue
            for tok in _extract_meaningful_tokens(q, min_len=min_alias_len):
                if tok in seen_exp_keys:
                    continue
                matched_notes = sorted(concept_to_notes.get(tok, set()))
                if len(matched_notes) < 1:
                    continue
                top_tags = [tg for tg, _ in concept_to_tags[tok].most_common(4) if tg.lower() != tok]
                if not top_tags:
                    continue
                seen_exp_keys.add(tok)
                candidate_expansions.append({
                    "term": tok,
                    "expansions": top_tags,
                    "origin": "telemetry_query_gap",
                    "support_count": len(matched_notes),
                    "source_notes": matched_notes[:6],
                    "trigger_query": q[:120],
                })
                if len(candidate_expansions) >= max_expansions:
                    break
            if len(candidate_expansions) >= max_expansions:
                break

    return {
        "schemaVersion": SCHEMA_VERSION,
        "mined_at": now_iso(),
        "corpus_notes": len(notes),
        "entities_discovered": len(entity_canonicals),
        "ambiguous_aliases_rejected": ambiguous_rejected,
        "candidate_aliases": candidate_aliases,
        "candidate_expansions": candidate_expansions,
        "ast_gaps": {
            "missing_timeout_count": ast_ops["missing_timeout_count"],
            "missing_no_window_count": ast_ops["missing_no_window_count"],
            "swallowed_except_count": ast_ops["swallowed_except_count"],
            "missing_cskill_count": ast_ops["missing_cskill_count"],
        },
        "blunder_gaps": {
            "unguarded_count": blunders["unguarded_count"],
            "samples": blunders["unguarded_samples"][:10],
        },
    }


# ---------------------------------------------------------------------------
# Proposal Ranking, Lossless Invariant, & Optional Local LLM Critic/Router
# ---------------------------------------------------------------------------

def check_lossless_invariant(proposal: dict[str, Any], profile: dict[str, Any]) -> tuple[bool, str]:
    """Enforce GUARDIAN lossless & anti-overfitting invariants on every proposal."""
    if not profile.get("safetyGuards", {}).get("guardianLosslessInvariant", True):
        return True, "GUARDIAN_DISABLED_BY_USER"

    blob = json.dumps(proposal, ensure_ascii=False).lower()
    for marker in FORBIDDEN_LOSSY_MARKERS:
        if marker in blob:
            return False, f"BLOCKED_LOSSY_MARKER:{marker}"

    th = profile.get("thresholds", {})
    max_aliases = int(th.get("maxAliasesPerCycle", 30))
    max_exp = int(th.get("maxExpansionsPerCycle", 20))

    if int(proposal.get("added_aliases", 0)) > max_aliases:
        return False, f"OVERFIT_CAP_EXCEEDED:aliases>{max_aliases}"
    if int(proposal.get("added_expansions", 0)) > max_exp:
        return False, f"OVERFIT_CAP_EXCEEDED:expansions>{max_exp}"
    if int(proposal.get("deleted_items", 0)) > 0:
        return False, "BLOCKED_DELETION_OF_EXISTING_CALIBRATION"
    return True, "PASS"


def _optional_local_llm_score(
    proposal: dict[str, Any],
    profile: dict[str, Any],
    use_llm: bool,
) -> dict[str, Any]:
    """Optionally query local OpenDecider (:8000) / Ollama critic (:11434); instant offline fallback."""
    slots = profile.get("ollamaSlots", {})
    if not use_llm or not slots.get("useLocalLlmOptional", True):
        return {"used_llm": False, "mode": "offline_deterministic", "p_sharp": None, "critic_note": ""}

    timeout = float(slots.get("httpTimeoutSec", 8))
    endpoints = profile.get("endpoints", {})
    decider_url = str(endpoints.get("opendecider", "http://127.0.0.1:8000/v1/systemone"))
    ollama_base = str(endpoints.get("ollama", "http://127.0.0.1:11434")).rstrip("/")
    sharp_th = float(profile.get("thresholds", {}).get("opendeciderSharpThreshold", 0.85))

    d_host, d_port = _endpoint_host_port(decider_url, 8000)
    if probe_tcp(d_host, d_port, timeout=0.4):
        prompt = (
            f"Evaluate safe lossless vault RSI proposal '{proposal['id']}' "
            f"({proposal['category']}): {proposal['summary']}. "
            "Should this run automatically in code (sharp) or route to review (split)?"
        )
        resp = _http_post_json(decider_url, {"prompt": prompt}, timeout=min(timeout, 5.0))
        if isinstance(resp, dict):
            raw_p = resp.get("p", resp.get("probability", resp.get("score")))
            if isinstance(raw_p, (int, float)):
                p_val = max(0.0, min(1.0, float(raw_p)))
                return {
                    "used_llm": True,
                    "mode": "sharp" if p_val >= sharp_th else "split",
                    "p_sharp": round(p_val, 4),
                    "critic_note": "opendecider-systemone",
                }

    o_host, o_port = _endpoint_host_port(ollama_base, 11434)
    if probe_tcp(o_host, o_port, timeout=0.4):
        critic_model = str(slots.get("criticModel", "imajev-2b-gguf-cpu:latest"))
        prompt = (
            'Respond strictly in JSON {"approve": true|false, "confidence": 0.0-1.0, "reason": "short"}.\n'
            f"Proposal: {proposal['category']} | {proposal['summary']}\n"
            f"Invariant: {proposal.get('invariant_status', 'PASS')}"
        )
        body = {
            "model": critic_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_gpu": int(slots.get("criticNumGpu", 0)),
                "temperature": 0.1,
                "num_predict": 64,
            },
        }
        resp = _http_post_json(f"{ollama_base}/api/generate", body, timeout=timeout)
        if isinstance(resp, dict) and isinstance(resp.get("response"), str):
            m = re.search(r"\{.*?\}", resp["response"].strip(), re.DOTALL)
            if m:
                try:
                    parsed = json.loads(m.group(0))
                    conf = float(parsed.get("confidence", 0.5))
                    approve = bool(parsed.get("approve", True))
                    return {
                        "used_llm": True,
                        "mode": "sharp" if (approve and conf >= sharp_th) else "split",
                        "p_sharp": round(max(0.0, min(1.0, conf)), 4),
                        "critic_note": str(parsed.get("reason", critic_model))[:120],
                    }
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass

    return {"used_llm": False, "mode": "offline_deterministic", "p_sharp": None, "critic_note": ""}


def generate_proposals(
    state: dict[str, Any],
    gaps: dict[str, Any],
    profile: dict[str, Any],
    use_llm: bool = False,
) -> list[dict[str, Any]]:
    """Build ranked, GUARDIAN-filtered RSI proposals from organic observations and gaps."""
    proposals: list[dict[str, Any]] = []
    idx = 1

    cand_aliases = gaps.get("candidate_aliases", [])
    cand_exp = gaps.get("candidate_expansions", [])
    if cand_aliases or cand_exp:
        avg_support = (
            sum(int(x.get("support_count", 1)) for x in [*cand_aliases, *cand_exp])
            / max(1, len(cand_aliases) + len(cand_exp))
        )
        score = round(min(100.0, 15.0 + len(cand_aliases) * 1.4 + len(cand_exp) * 2.1 + avg_support * 3.0), 2)
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "spe_chan_calibration_auto_promote",
            "auto_applicable": True,
            "score": score,
            "added_aliases": len(cand_aliases),
            "added_expansions": len(cand_exp),
            "deleted_items": 0,
            "summary": (
                f"Organically add +{len(cand_aliases)} grounded aliases and "
                f"+{len(cand_exp)} vault-backed query expansions (avg support {avg_support:.2f})."
            ),
        })
        idx += 1

    ast_gaps = gaps.get("ast_gaps", {})
    if int(ast_gaps.get("missing_no_window_count", 0)) > 0:
        cnt = int(ast_gaps["missing_no_window_count"])
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "win32_no_console_flash_guard",
            "auto_applicable": False,
            "score": round(min(100.0, 20.0 + cnt * 4.5), 2),
            "deleted_items": 0,
            "summary": f"Add Windows CREATE_NO_WINDOW (0x08000000) to {cnt} subprocess call(s).",
        })
        idx += 1

    if int(ast_gaps.get("missing_timeout_count", 0)) > 0:
        cnt = int(ast_gaps["missing_timeout_count"])
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "subprocess_timeout_guard",
            "auto_applicable": False,
            "score": round(min(100.0, 18.0 + cnt * 4.0), 2),
            "deleted_items": 0,
            "summary": f"Add explicit timeout= guard to {cnt} subprocess call(s).",
        })
        idx += 1

    if int(ast_gaps.get("swallowed_except_count", 0)) > 0:
        cnt = int(ast_gaps["swallowed_except_count"])
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "swallowed_exception_remediation",
            "auto_applicable": False,
            "score": round(min(100.0, 14.0 + cnt * 3.0), 2),
            "deleted_items": 0,
            "summary": f"Replace {cnt} silent `except: pass` handler(s) with structured logging.",
        })
        idx += 1

    if int(ast_gaps.get("missing_cskill_count", 0)) > 0:
        cnt = int(ast_gaps["missing_cskill_count"])
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "cskill_protocol_sync",
            "auto_applicable": False,
            "score": round(min(100.0, 12.0 + cnt * 2.5), 2),
            "deleted_items": 0,
            "summary": f"Generate matching .cskill protocol documentation for {cnt} script(s).",
        })
        idx += 1

    blunder_cnt = int(gaps.get("blunder_gaps", {}).get("unguarded_count", 0))
    if blunder_cnt > 0:
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "blunder_to_code_guard_closure",
            "auto_applicable": False,
            "score": round(min(100.0, 22.0 + blunder_cnt * 5.0), 2),
            "deleted_items": 0,
            "summary": f"Convert {blunder_cnt} unresolved blunder log pattern(s) into deterministic code/pytest guards.",
        })
        idx += 1

    missing_fids = int(state.get("vault_corpus", {}).get("missing_file_id_count", 0))
    if missing_fids > 0:
        proposals.append({
            "id": f"RSI-PROP-{idx:03d}",
            "category": "vault_file_id_registration",
            "auto_applicable": False,
            "score": round(min(100.0, 10.0 + missing_fids * 1.5), 2),
            "deleted_items": 0,
            "summary": f"Register stable 10-char file_id metadata for {missing_fids} vault note(s).",
        })

    for prop in proposals:
        ok, status = check_lossless_invariant(prop, profile)
        prop["invariant_ok"] = ok
        prop["invariant_status"] = status
        llm_eval = _optional_local_llm_score(prop, profile, use_llm=use_llm)
        prop["routing_mode"] = llm_eval["mode"]
        prop["p_sharp"] = llm_eval["p_sharp"]
        prop["critic_note"] = llm_eval["critic_note"]

    proposals.sort(key=lambda p: (bool(p["invariant_ok"]), float(p["score"])), reverse=True)
    return proposals


# ---------------------------------------------------------------------------
# Candidate Calibration Construction & Rigorous Before/After Goldset Evaluator
# ---------------------------------------------------------------------------

def build_candidate_calibration(
    before_calib: dict[str, Any],
    gaps: dict[str, Any],
    cycle_id: str,
) -> tuple[dict[str, Any], int, int]:
    """Losslessly merge mined aliases & expansions into a deep copy of before_calib."""
    after = copy.deepcopy(before_calib)
    aliases: dict[str, str] = dict(after.get("aliases", {}))
    expansions: dict[str, list[str]] = {
        k: list(v) for k, v in after.get("query_expansions", {}).items() if isinstance(v, list)
    }

    added_aliases = 0
    for item in gaps.get("candidate_aliases", []):
        k = str(item.get("alias", "")).strip().lower()
        v = str(item.get("canonical", "")).strip()
        if k and v and k not in aliases:
            aliases[k] = v
            added_aliases += 1

    added_expansions = 0
    for item in gaps.get("candidate_expansions", []):
        term = str(item.get("term", "")).strip().lower()
        exps = [str(x).strip() for x in item.get("expansions", []) if str(x).strip()]
        if term and exps and term not in expansions:
            expansions[term] = exps
            added_expansions += 1

    after["schemaVersion"] = SCHEMA_VERSION
    after["updatedAt"] = now_iso()
    after["cycleId"] = cycle_id
    after["aliases"] = dict(sorted(aliases.items()))
    after["query_expansions"] = dict(sorted(expansions.items()))
    after["metadata"] = {
        "entity_count": len(set(aliases.values())),
        "alias_count": len(aliases),
        "expansion_count": len(expansions),
    }
    return after, added_aliases, added_expansions


def _resolve_with_calibration(query: str, calib: dict[str, Any]) -> tuple[list[str], list[str]]:
    q_norm = _normalize_key(query)
    q_compact = re.sub(r"\s+", "", q_norm)
    aliases: dict[str, str] = calib.get("aliases", {})
    expansions: dict[str, list[str]] = calib.get("query_expansions", {})

    matched_entities: list[str] = []
    matched_tags: list[str] = []

    if q_norm in aliases:
        matched_entities.append(aliases[q_norm])
    elif q_compact in aliases:
        matched_entities.append(aliases[q_compact])

    for tok in _extract_meaningful_tokens(query, min_len=2):
        if tok in aliases and aliases[tok] not in matched_entities:
            matched_entities.append(aliases[tok])
        if tok in expansions:
            for tg in expansions[tok]:
                if tg not in matched_tags:
                    matched_tags.append(tg)
    return matched_entities, matched_tags


def evaluate_calibration_goldset(
    before_calib: dict[str, Any],
    after_calib: dict[str, Any],
    gaps: dict[str, Any],
    profile: dict[str, Any],
    notes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate Before vs After on dynamic vault-grounded positive cases + negative abstention controls."""
    th = profile.get("thresholds", {})
    min_support = max(1, int(th.get("minNoteSupportForExpansion", 2)))
    max_aliases = int(th.get("maxAliasesPerCycle", 30))
    max_exp = int(th.get("maxExpansionsPerCycle", 20))
    max_neg_fp = int(th.get("maxNegativeFalsePositives", 0))
    min_gain = float(th.get("minRecallGainForPromotion", 0.0))

    positive_cases: list[dict[str, Any]] = []
    for k, canon in sorted(before_calib.get("aliases", {}).items())[:40]:
        positive_cases.append({"kind": "alias", "query": k, "expected_entity": canon})
    for term, tags in sorted(before_calib.get("query_expansions", {}).items())[:40]:
        if isinstance(tags, list) and tags:
            positive_cases.append({"kind": "expansion", "query": term, "expected_tags": tags})
    for item in gaps.get("candidate_aliases", []):
        positive_cases.append({"kind": "alias", "query": item["alias"], "expected_entity": item["canonical"]})
    for item in gaps.get("candidate_expansions", []):
        positive_cases.append({"kind": "expansion", "query": item["term"], "expected_tags": item["expansions"]})

    def _score_cases(cal: dict[str, Any]) -> tuple[int, int, float]:
        if not positive_cases:
            return 0, 0, 1.0
        hits = 0
        for case in positive_cases:
            ents, tags = _resolve_with_calibration(case["query"], cal)
            if case["kind"] == "alias":
                if case["expected_entity"] in ents:
                    hits += 1
            else:
                if any(t in tags for t in case["expected_tags"]):
                    hits += 1
        return hits, len(positive_cases), round(hits / len(positive_cases), 4)

    before_hits, total_pos, recall_before = _score_cases(before_calib)
    after_hits, _, recall_after = _score_cases(after_calib)

    vault_vocab = {
        tok
        for n in notes
        for tok in _extract_meaningful_tokens(f"{n['title']} {' '.join(n['aliases'])} {' '.join(n['tags'])}")
    }
    neg_queries: list[str] = [q for q in SYNTHETIC_NEGATIVE_PROBES if q.lower() not in vault_vocab]
    for extra_q in profile.get("organicSeeds", {}).get("extraNegativeQueries", []):
        sq = str(extra_q).strip()
        if sq and sq not in neg_queries:
            neg_queries.append(sq)

    def _count_neg_fp(cal: dict[str, Any]) -> list[str]:
        fps: list[str] = []
        for nq in neg_queries:
            ents, tags = _resolve_with_calibration(nq, cal)
            if ents or tags:
                fps.append(nq)
        return fps

    neg_fp_before = _count_neg_fp(before_calib)
    neg_fp_after = _count_neg_fp(after_calib)

    before_alias_keys = set(before_calib.get("aliases", {}).keys())
    after_alias_keys = set(after_calib.get("aliases", {}).keys())
    before_exp_keys = set(before_calib.get("query_expansions", {}).keys())
    after_exp_keys = set(after_calib.get("query_expansions", {}).keys())
    lost_aliases = sorted(before_alias_keys - after_alias_keys)
    lost_expansions = sorted(before_exp_keys - after_exp_keys)
    guardian_lossless_ok = (len(lost_aliases) == 0 and len(lost_expansions) == 0)

    added_aliases = len(after_alias_keys - before_alias_keys)
    added_expansions = len(after_exp_keys - before_exp_keys)
    short_noise_keys = [k for k in (after_alias_keys | after_exp_keys) if len(str(k).strip()) < 2]
    under_supported_cooc = [
        item["term"]
        for item in gaps.get("candidate_expansions", [])
        if item.get("origin") == "frontmatter_cooccurrence" and int(item.get("support_count", 0)) < min_support
    ]
    overfitting_guard_ok = (
        added_aliases <= max_aliases
        and added_expansions <= max_exp
        and len(short_noise_keys) == 0
        and len(under_supported_cooc) == 0
    )

    negative_abstention_ok = len(neg_fp_after) <= max_neg_fp
    recall_gain = round(recall_after - recall_before, 4)
    non_regressing = recall_after >= recall_before and recall_gain >= min_gain
    has_net_additions = (added_aliases + added_expansions) > 0

    passed = (
        non_regressing
        and negative_abstention_ok
        and overfitting_guard_ok
        and guardian_lossless_ok
        and has_net_additions
    )
    if not has_net_additions and non_regressing and negative_abstention_ok and guardian_lossless_ok:
        verdict = "NO_NET_GAIN"
    elif passed:
        verdict = "PASS_PROMOTABLE"
    else:
        verdict = "REJECTED"

    return {
        "verdict": verdict,
        "passed": passed,
        "positive_cases_total": total_pos,
        "before_hits": before_hits,
        "after_hits": after_hits,
        "recall_before": recall_before,
        "recall_after": recall_after,
        "recall_gain": recall_gain,
        "negative_probes_total": len(neg_queries),
        "negative_fp_before": len(neg_fp_before),
        "negative_fp_after": len(neg_fp_after),
        "negative_fp_samples": neg_fp_after[:5],
        "negative_abstention_ok": negative_abstention_ok,
        "added_aliases": added_aliases,
        "added_expansions": added_expansions,
        "overfitting_guard_ok": overfitting_guard_ok,
        "guardian_lossless_ok": guardian_lossless_ok,
        "lost_aliases": lost_aliases,
        "lost_expansions": lost_expansions,
    }


# ---------------------------------------------------------------------------
# Promote (Dry-Run Default, Snapshot + SHA-256 Ledger + Reload) & Rollback
# ---------------------------------------------------------------------------

def _trigger_warm_reload(profile: dict[str, Any]) -> bool:
    if not profile.get("safetyGuards", {}).get("triggerWarmDaemonReload", True):
        return False
    warm_base = str(profile.get("endpoints", {}).get("wikiReadonlyDaemon", "")).rstrip("/")
    if not warm_base:
        return False
    host, port = _endpoint_host_port(warm_base, 18793)
    if not probe_tcp(host, port, timeout=0.4):
        return False
    resp = _http_post_json(f"{warm_base}/reload", {"source": "personal-rsi"}, timeout=2.0)
    return resp is not None


def run_promote(
    vault: Path,
    profile: dict[str, Any],
    gaps: dict[str, Any],
    notes: list[dict[str, Any]],
    auto_apply: bool = False,
    cycle_id: str | None = None,
) -> dict[str, Any]:
    cid = cycle_id or make_cycle_id()
    calib_path = resolve_rel_path(vault, str(profile["paths"]["calibrationJson"]))
    backups_dir = resolve_rel_path(vault, str(profile["paths"]["backupsDir"]))
    ledger_path = resolve_rel_path(vault, str(profile["paths"]["ledgerJsonl"]))

    before_calib = load_calibration(calib_path, profile)
    if not calib_path.is_file() and auto_apply:
        atomic_write_json(calib_path, before_calib)
    pre_sha = calc_file_sha256(calib_path) or calc_sha256_bytes(
        (json.dumps(before_calib, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )

    after_calib, added_aliases, added_expansions = build_candidate_calibration(before_calib, gaps, cid)
    eval_res = evaluate_calibration_goldset(before_calib, after_calib, gaps, profile, notes)

    result: dict[str, Any] = {
        "cycle_id": cid,
        "auto_apply": auto_apply,
        "promoted": False,
        "status": "DRY_RUN" if not auto_apply else eval_res["verdict"],
        "calibration_path": calib_path.as_posix(),
        "pre_sha256": pre_sha,
        "post_sha256": pre_sha,
        "pre_sha12": pre_sha[:12],
        "post_sha12": pre_sha[:12],
        "backup_snapshot": "",
        "warm_reloaded": False,
        "evaluation": eval_res,
    }

    if not auto_apply:
        return result

    if not eval_res["passed"]:
        if eval_res["verdict"] == "REJECTED":
            append_jsonl(ledger_path, {
                "cycle_id": cid,
                "timestamp": now_iso(),
                "action": "REJECTED",
                "target": calib_path.relative_to(vault).as_posix() if calib_path.is_relative_to(vault) else calib_path.as_posix(),
                "pre_sha256": pre_sha,
                "post_sha256": pre_sha,
                "evaluation": eval_res,
            })
        return result

    snap_dir = backups_dir / cid
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_file = snap_dir / "calibration.before.json"
    if calib_path.is_file():
        snap_sha = atomic_write_text(snap_file, calib_path.read_text(encoding="utf-8", errors="replace"))
    else:
        snap_sha = atomic_write_json(snap_file, before_calib)
    atomic_write_json(snap_dir / "manifest.json", {
        "cycle_id": cid,
        "created_at": now_iso(),
        "target_calibration": calib_path.relative_to(vault).as_posix() if calib_path.is_relative_to(vault) else calib_path.as_posix(),
        "pre_sha256": snap_sha,
    })

    post_sha = atomic_write_json(calib_path, after_calib)

    rel_target = calib_path.relative_to(vault).as_posix() if calib_path.is_relative_to(vault) else calib_path.as_posix()
    rel_snap = snap_file.relative_to(vault).as_posix() if snap_file.is_relative_to(vault) else snap_file.as_posix()
    append_jsonl(ledger_path, {
        "cycle_id": cid,
        "timestamp": now_iso(),
        "action": "PROMOTED",
        "target": rel_target,
        "pre_sha256": snap_sha,
        "post_sha256": post_sha,
        "pre_sha12": snap_sha[:12],
        "post_sha12": post_sha[:12],
        "backup_snapshot": rel_snap,
        "added_aliases": added_aliases,
        "added_expansions": added_expansions,
        "recall_before": eval_res["recall_before"],
        "recall_after": eval_res["recall_after"],
        "negative_fp_after": eval_res["negative_fp_after"],
    })

    reloaded = _trigger_warm_reload(profile)

    result.update({
        "promoted": True,
        "status": "PROMOTED",
        "pre_sha256": snap_sha,
        "post_sha256": post_sha,
        "pre_sha12": snap_sha[:12],
        "post_sha12": post_sha[:12],
        "backup_snapshot": rel_snap,
        "warm_reloaded": reloaded,
    })
    return result


def run_rollback(
    vault: Path,
    profile: dict[str, Any],
    cycle_id: str | None = None,
    latest: bool = False,
) -> dict[str, Any]:
    """1-command SHA-256-verified rollback of a promoted RSI cycle."""
    ledger_path = resolve_rel_path(vault, str(profile["paths"]["ledgerJsonl"]))
    calib_path = resolve_rel_path(vault, str(profile["paths"]["calibrationJson"]))
    records = read_jsonl(ledger_path)

    target_rec: dict[str, Any] | None = None
    for rec in reversed(records):
        if rec.get("action") != "PROMOTED":
            continue
        if latest or (cycle_id and rec.get("cycle_id") == cycle_id):
            target_rec = rec
            break

    if target_rec is None:
        return {
            "ok": False,
            "error": f"No PROMOTED ledger entry found for cycle_id={cycle_id!r} (latest={latest}).",
        }

    snap_rel = str(target_rec.get("backup_snapshot", ""))
    snap_path = resolve_rel_path(vault, snap_rel) if snap_rel else Path("")
    if not snap_rel or not snap_path.is_file():
        return {
            "ok": False,
            "cycle_id": target_rec.get("cycle_id"),
            "error": f"Backup snapshot missing: {snap_rel}",
        }

    expected_pre_sha = str(target_rec.get("pre_sha256", ""))
    snap_sha = calc_file_sha256(snap_path)
    if expected_pre_sha and snap_sha != expected_pre_sha:
        return {
            "ok": False,
            "cycle_id": target_rec.get("cycle_id"),
            "error": f"Snapshot SHA-256 mismatch: expected {expected_pre_sha[:12]}, got {snap_sha[:12]}",
        }

    current_sha = calc_file_sha256(calib_path)
    restored_sha = atomic_write_text(calib_path, snap_path.read_text(encoding="utf-8", errors="replace"))
    reloaded = _trigger_warm_reload(profile)

    append_jsonl(ledger_path, {
        "cycle_id": target_rec["cycle_id"],
        "timestamp": now_iso(),
        "action": "ROLLED_BACK",
        "target": str(target_rec.get("target", "")),
        "pre_sha256": current_sha,
        "post_sha256": restored_sha,
        "pre_sha12": current_sha[:12],
        "post_sha12": restored_sha[:12],
        "backup_snapshot": snap_rel,
    })

    return {
        "ok": True,
        "cycle_id": target_rec["cycle_id"],
        "restored_path": calib_path.as_posix(),
        "previous_sha12": current_sha[:12],
        "restored_sha12": restored_sha[:12],
        "restored_sha256": restored_sha,
        "verified_exact_pre_sha": (not expected_pre_sha) or (restored_sha == expected_pre_sha),
        "warm_reloaded": reloaded,
    }


# ---------------------------------------------------------------------------
# Dashboard Renderer (Markdown, UTF-8 no-BOM LF, H3+)
# ---------------------------------------------------------------------------

def render_dashboard(
    vault: Path,
    profile: dict[str, Any],
    state: dict[str, Any],
    proposals: list[dict[str, Any]],
    eval_res: dict[str, Any] | None,
    ledger_records: list[dict[str, Any]],
) -> str:
    health = state.get("system_health", {})
    eps = health.get("endpoints_online", {})
    corpus = state.get("vault_corpus", {})
    tel = state.get("telemetry", {})
    ast_ops = state.get("ast_opportunities", {})
    blunders = state.get("blunders", {})

    lines: list[str] = [
        "---",
        'title: ",.test.personal-rsi-status"',
        "type:",
        '  - "report"',
        f'updated: "{now_iso()}"',
        "---",
        "",
        "### 1. Personal Spe-chan RSI Closed-Loop Architecture",
        "",
        f"> **Updated**: `{now_iso()}` · **Profile**: `{profile.get('profileId', 'personal-default')}` · **Schema**: `v{SCHEMA_VERSION}`",
        "",
        "```mermaid",
        "flowchart LR",
        '    O["1. Observe<br/>(Notes · Telemetry · Blunders · AST)"] --> M["2. Mine Gaps<br/>(Zero Hardcoded Seeds)"]',
        '    M --> P["3. Propose<br/>(Offline + Optional Local LLM)"]',
        '    P --> E["4. Evaluate<br/>(Goldset · 0-FP Neg · GUARDIAN)"]',
        '    E --> PR["5. Promote / Rollback<br/>(Snapshot · SHA-256 Ledger)"]',
        "    PR -.-> O",
        "```",
        "",
        "### 2. Runtime & Vault Corpus Snapshot",
        "",
        "| Metric | Value | Notes |",
        "|:---|:---|:---|",
        f"| **Platform / Python** | `{health.get('os', '?')} {health.get('release', '')}` / `Python {health.get('python', '?')}` | CPUs: `{health.get('cpu_count', '?')}` |",
        f"| **Memory / Free Disk** | RAM `{health.get('ram_avail_gb', 'N/A')}` / `{health.get('ram_total_gb', 'N/A')} GB` | Disk Free: `{health.get('disk_free_gb', 'N/A')} GB` |",
        f"| **Local Endpoints** | Ollama: `{'ONLINE' if eps.get('ollama') else 'OFFLINE'}` · OpenDecider: `{'ONLINE' if eps.get('opendecider') else 'OFFLINE'}` · Wiki Daemon: `{'ONLINE' if eps.get('wiki_readonly_daemon') else 'OFFLINE'}` | Offline-safe deterministic mode active |",
        f"| **Vault Notes / Tags** | `{corpus.get('notes_count', 0)}` notes / `{corpus.get('unique_tags_count', 0)}` unique tags | Missing `file_id`: `{corpus.get('missing_file_id_count', 0)}` |",
        f"| **Query Telemetry** | `{tel.get('total_events', 0)}` events (zero-hit: `{tel.get('zero_hit_count', 0)}`, low-conf: `{tel.get('low_confidence_count', 0)}`) | Drained live: `{tel.get('drained_live', 0)}` |",
        f"| **Blunder Logs / Script AST** | Unguarded blunders: `{blunders.get('unguarded_count', 0)}` · Scripts scanned: `{ast_ops.get('scripts_checked', 0)}` | Missing timeout: `{ast_ops.get('missing_timeout_count', 0)}`, no-window: `{ast_ops.get('missing_no_window_count', 0)}` |",
        "",
    ]

    if eval_res:
        lines.extend([
            "### 3. Latest Before / After Goldset & Safety Gate Evaluation",
            "",
            "| Gate / Metric | Result |",
            "|:---|:---|",
            f"| **Verdict** | **`{eval_res.get('verdict')}`** (`passed={eval_res.get('passed')}`) |",
            f"| **Positive Recall (Before -> After)** | `{eval_res.get('recall_before')}` (`{eval_res.get('before_hits')}/{eval_res.get('positive_cases_total')}`) -> **`{eval_res.get('recall_after')}`** (`{eval_res.get('after_hits')}/{eval_res.get('positive_cases_total')}`, delta `{eval_res.get('recall_gain'):+0.4f}`) |",
            f"| **Negative Control Abstention (0-FP)** | `{eval_res.get('negative_fp_after')}/{eval_res.get('negative_probes_total')}` false positives (`ok={eval_res.get('negative_abstention_ok')}`) |",
            f"| **Overfitting & GUARDIAN Lossless** | `overfitting_ok={eval_res.get('overfitting_guard_ok')}` · `guardian_lossless_ok={eval_res.get('guardian_lossless_ok')}` (`+{eval_res.get('added_aliases', 0)}` aliases, `+{eval_res.get('added_expansions', 0)}` expansions) |",
            "",
        ])

    lines.extend([
        "### 4. Ranked Lossless RSI Proposals",
        "",
        "| ID | Category | Score | Routing | Invariant | Summary |",
        "|:---|:---|---:|:---:|:---:|:---|",
    ])
    if proposals:
        for prop in proposals[:10]:
            lines.append(
                f"| `{prop['id']}` | `{prop['category']}` | `{prop['score']}` | "
                f"`{prop.get('routing_mode', 'offline_deterministic')}` | "
                f"`{prop.get('invariant_status', 'PASS')}` | {prop['summary']} |"
            )
    else:
        lines.append("| `-` | `none` | `0` | `offline` | `PASS` | No open gaps detected in current cycle. |")

    lines.extend([
        "",
        "### 5. Immutable SHA-256 Evolution Ledger (Recent 10)",
        "",
        "| Cycle ID | Timestamp | Action | Pre SHA12 | Post SHA12 | Target |",
        "|:---|:---|:---:|:---|:---|:---|",
    ])
    if ledger_records:
        for rec in reversed(ledger_records[-10:]):
            lines.append(
                f"| `{rec.get('cycle_id', '-')}` | `{rec.get('timestamp', '-')}` | "
                f"**`{rec.get('action', '-')}`** | `{rec.get('pre_sha12', '-')}` | "
                f"`{rec.get('post_sha12', '-')}` | `{rec.get('target', '-')}` |"
            )
    else:
        lines.append("| `-` | `-` | `NONE` | `-` | `-` | No promotions recorded yet (dry-run default). |")

    lines.extend([
        "",
        "#### 보존 색인 (GUARDIAN)",
        "",
        f"- **Vault Root**: `{vault.as_posix()}`",
        f"- **Calibration**: `{profile['paths']['calibrationJson']}`",
        f"- **Ledger**: `{profile['paths']['ledgerJsonl']}`",
        "",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Subcommand Handlers & CLI Entrypoint
# ---------------------------------------------------------------------------

def cmd_init(vault: Path, profile_arg: str | None, force: bool) -> dict[str, Any]:
    profile_path = resolve_profile_path(vault, profile_arg)
    template_path = vault / DEFAULT_TEMPLATE_REL
    if template_path.is_file():
        try:
            tmpl = json.loads(template_path.read_text(encoding="utf-8", errors="replace"))
            profile_data = (
                _deep_merge(default_profile_dict(vault), tmpl)
                if isinstance(tmpl, dict)
                else default_profile_dict(vault)
            )
        except json.JSONDecodeError:
            profile_data = default_profile_dict(vault)
    else:
        profile_data = default_profile_dict(vault)

    profile_written = False
    if force or not profile_path.is_file():
        atomic_write_json(profile_path, profile_data)
        profile_written = True
    else:
        profile_data, _ = load_profile(vault, profile_arg)

    calib_path = resolve_rel_path(vault, str(profile_data["paths"]["calibrationJson"]))
    calib_written = False
    if force or not calib_path.is_file():
        atomic_write_json(calib_path, empty_calibration())
        calib_written = True

    for key in ("telemetryJsonl", "ledgerJsonl", "stateJson", "proposalsJson", "dashboardMd"):
        resolve_rel_path(vault, str(profile_data["paths"][key])).parent.mkdir(parents=True, exist_ok=True)
    resolve_rel_path(vault, str(profile_data["paths"]["backupsDir"])).mkdir(parents=True, exist_ok=True)

    return {
        "ok": True,
        "vault_root": vault.as_posix(),
        "profile_path": profile_path.as_posix(),
        "profile_written": profile_written,
        "profile_sha12": calc_file_sha256(profile_path)[:12],
        "calibration_path": calib_path.as_posix(),
        "calibration_written": calib_written,
        "calibration_sha12": calc_file_sha256(calib_path)[:12],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="personal-rsi",
        description="Universal Personal Spe-chan RSI Engine (stdlib-first + optional local Ollama/OpenDecider).",
    )
    parser.add_argument("--vault", default=None, help="Explicit vault root directory (default: OBSIDIAN_VAULT_ROOT/VAULT_ROOT env or ancestor VAULT.md/space.md).")
    parser.add_argument("--profile", default=None, help="Explicit path to personal RSI profile JSON.")
    parser.add_argument("--offline", action="store_true", help="Force 100%% offline deterministic mode (skip all loopback HTTP calls).")

    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Bootstrap personal RSI profile, empty calibration, and directories.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing profile/calibration with clean template.")

    sub.add_parser("observe", help="Inspect OS/endpoint health, vault notes, telemetry, blunders, and script ASTs.")
    sub.add_parser("mine-gaps", help="Organically mine grounded alias, expansion, blunder, and AST gaps.")

    p_prop = sub.add_parser("propose", help="Generate ranked lossless RSI proposals.")
    p_prop.add_argument("--use-llm", action="store_true", help="Enable optional local OpenDecider/Ollama critic scoring.")

    sub.add_parser("evaluate", help="Run Before/After goldset recall, 0-FP negative control, overfitting & GUARDIAN checks.")

    p_prom = sub.add_parser("promote", help="Evaluate and promote grounded calibration (dry-run by default).")
    p_prom.add_argument("--auto-apply", action="store_true", help="Apply promotion with snapshot backup and SHA-256 ledger.")

    p_rb = sub.add_parser("rollback", help="1-command SHA-256 verified rollback from snapshot backup.")
    p_rb.add_argument("--cycle-id", default=None, help="Specific PROMOTED cycle_id to roll back.")
    p_rb.add_argument("--latest", action="store_true", help="Roll back the most recent PROMOTED cycle.")

    sub.add_parser("dashboard", help="Render Markdown Personal RSI status dashboard.")

    p_cyc = sub.add_parser("cycle", help="Run full closed-loop RSI cycle.")
    p_cyc.add_argument("--auto-apply", action="store_true", help="Apply promotion if all safety/evaluation gates pass (default: dry-run).")
    p_cyc.add_argument("--use-llm", action="store_true", help="Enable optional local OpenDecider/Ollama critic scoring.")

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = build_parser().parse_args(argv)
    vault = resolve_vault_root(args.vault)
    allow_http = not bool(args.offline)

    if args.command == "init":
        out = cmd_init(vault, args.profile, force=bool(args.force))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    profile, _ = load_profile(vault, args.profile)
    state_path = resolve_rel_path(vault, str(profile["paths"]["stateJson"]))
    proposals_path = resolve_rel_path(vault, str(profile["paths"]["proposalsJson"]))
    calib_path = resolve_rel_path(vault, str(profile["paths"]["calibrationJson"]))
    ledger_path = resolve_rel_path(vault, str(profile["paths"]["ledgerJsonl"]))
    dash_path = resolve_rel_path(vault, str(profile["paths"]["dashboardMd"]))

    if args.command == "observe":
        state = run_observe(vault, profile, allow_http=allow_http)
        atomic_write_json(state_path, state)
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0

    if args.command == "mine-gaps":
        calib = load_calibration(calib_path, profile)
        gaps = mine_organic_gaps(vault, profile, calib)
        print(json.dumps(gaps, ensure_ascii=False, indent=2))
        return 0

    if args.command == "propose":
        state = run_observe(vault, profile, allow_http=allow_http)
        calib = load_calibration(calib_path, profile)
        gaps = mine_organic_gaps(vault, profile, calib)
        props = generate_proposals(state, gaps, profile, use_llm=(bool(args.use_llm) and allow_http))
        atomic_write_json(state_path, state)
        atomic_write_json(proposals_path, {"generated_at": now_iso(), "proposals": props})
        print(json.dumps({"proposals_count": len(props), "proposals": props}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "evaluate":
        notes = scan_vault_notes(vault, profile)
        calib = load_calibration(calib_path, profile)
        gaps = mine_organic_gaps(vault, profile, calib, notes=notes)
        after_calib, _, _ = build_candidate_calibration(calib, gaps, make_cycle_id("eval"))
        ev = evaluate_calibration_goldset(calib, after_calib, gaps, profile, notes)
        print(json.dumps(ev, ensure_ascii=False, indent=2))
        return 0 if ev["verdict"] != "REJECTED" else 1

    if args.command == "promote":
        notes = scan_vault_notes(vault, profile)
        calib = load_calibration(calib_path, profile)
        gaps = mine_organic_gaps(vault, profile, calib, notes=notes)
        res = run_promote(vault, profile, gaps, notes, auto_apply=bool(args.auto_apply))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["status"] != "REJECTED" else 1

    if args.command == "rollback":
        use_latest = bool(args.latest) or (not args.cycle_id)
        res = run_rollback(vault, profile, cycle_id=args.cycle_id, latest=use_latest)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.command == "dashboard":
        state = run_observe(vault, profile, allow_http=allow_http)
        calib = load_calibration(calib_path, profile)
        notes = scan_vault_notes(vault, profile)
        gaps = mine_organic_gaps(vault, profile, calib, notes=notes)
        props = generate_proposals(state, gaps, profile, use_llm=False)
        after_calib, _, _ = build_candidate_calibration(calib, gaps, make_cycle_id("dash"))
        ev = evaluate_calibration_goldset(calib, after_calib, gaps, profile, notes)
        ledger = read_jsonl(ledger_path)
        md = render_dashboard(vault, profile, state, props, ev, ledger)
        sha = atomic_write_text(dash_path, md)
        print(json.dumps({"ok": True, "dashboard_path": dash_path.as_posix(), "sha12": sha[:12]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "cycle":
        init_res = cmd_init(vault, args.profile, force=False)
        profile, _ = load_profile(vault, args.profile)
        cid = make_cycle_id()
        state = run_observe(vault, profile, allow_http=allow_http)
        atomic_write_json(state_path, state)
        notes = scan_vault_notes(vault, profile)
        calib = load_calibration(calib_path, profile)
        gaps = mine_organic_gaps(vault, profile, calib, notes=notes)
        props = generate_proposals(state, gaps, profile, use_llm=(bool(args.use_llm) and allow_http))
        atomic_write_json(proposals_path, {"cycle_id": cid, "generated_at": now_iso(), "proposals": props})
        prom = run_promote(vault, profile, gaps, notes, auto_apply=bool(args.auto_apply), cycle_id=cid)
        ledger = read_jsonl(ledger_path)
        md = render_dashboard(vault, profile, state, props, prom["evaluation"], ledger)
        dash_sha = atomic_write_text(dash_path, md)
        summary = {
            "ok": prom["status"] != "REJECTED",
            "cycle_id": cid,
            "init": init_res,
            "observe_summary": {
                "notes_count": state["vault_corpus"]["notes_count"],
                "telemetry_events": state["telemetry"]["total_events"],
                "unguarded_blunders": state["blunders"]["unguarded_count"],
                "scripts_checked": state["ast_opportunities"]["scripts_checked"],
            },
            "gaps_summary": {
                "candidate_aliases": len(gaps["candidate_aliases"]),
                "candidate_expansions": len(gaps["candidate_expansions"]),
                "ambiguous_rejected": gaps["ambiguous_aliases_rejected"],
            },
            "proposals_count": len(props),
            "promotion": prom,
            "dashboard_path": dash_path.as_posix(),
            "dashboard_sha12": dash_sha[:12],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0 if summary["ok"] else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
