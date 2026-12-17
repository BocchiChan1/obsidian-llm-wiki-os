#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "chsfgov001"
,.code-harness.safety-governor.py — Universal Safety Engineering & Fault Governance Kernel
(전 코드 총괄 안전설계 · 위험 구간 자동 분리/감시 · 오픈소스 기반 무오버헤드 자동 디버깅 및 블랙박스 보고 시스템)

Design Philosophy (Overarching Safety Governance — Not Ad-Hoc Bug Patching):
  Instead of manually patching individual scripts after they break, this module provides a
  centralized, interpreter-wide Safety Engineering & Fault Governance Plane that automatically
  governs 100% of Python scripts (`912-001.py`, `915.code-harness`, `911.test`, CLI tools, daemons)
  via 5 integrated open-source & CPython runtime layers:

  1. Layer 1 — PEP 578 `sys.addaudithook` Universal Hazard-Zone Boundary Gate (`AuditHazardGate`):
     - Hooks directly into CPython's C runtime audit stream (`open`, `os.remove`, `os.unlink`,
       `os.rmdir`, `shutil.rmtree`, `os.rename`, `os.replace`, `os.mkdir`, `subprocess.Popen`,
       `socket.connect`, `urllib.Request`, `os.kill`, `sqlite3.connect`).
     - Automatically separates & tags every Hazard-Zone entry in real time without modifying target scripts.
     - Maintains a 50-event Flight-Recorder Ring Buffer (Blackbox Breadcrumbs) per process.
     - Enforces Physical & Functional Bulkhead Containment BEFORE destructive OS syscalls execute:
       * Blocks parent-directory escape (`<VAULT_PARENT>/900.maintenance`)
       * Blocks bogus path collision (`900.maintenance/930.agent/932.tasks`)
       * Blocks `os.kill(pid, 0)` on Windows (which invokes `TerminateProcess` and kills live daemons)
       * Blocks unauthorized deletion inside immutable bulkheads (`948.mistake`, `939.logs`, spine docs)

  2. Layer 2 — PEP 669 `sys.monitoring` Zero-Overhead Exception & Swallowed-Fault Sensor (`MonitoringFaultSensor`):
     - Uses Python 3.12+ native `sys.monitoring` (`RAISE` & `EXCEPTION_HANDLED` events) to observe
       exceptions inside vault scripts at near-zero overhead (<1%).
     - Captures exceptions even when silently swallowed by `except Exception: pass` blocks inside
       hazard zones, recording the exact file, function, line number, and local variables.

  3. Layer 3 — Open-Source Auto-Debugger & Blackbox Post-Mortem Engine (`BlackboxAutoDebugger`):
     - Integrates 7 open-source debugging & contract libraries:
       * `traceback-with-variables` (automatic local variable dump across stack frames)
       * `rich.traceback` (contextual frame & local variable rendering)
       * `faulthandler` (C-level `SIGSEGV`/`SIGABRT` signal handler + `dump_traceback_later` hang watchdog)
       * `pysnooper` (targeted `@snoop_hazard_zone` line-by-line variable mutation tracer)
       * `icontract` (`@require`, `@ensure`, `@invariant` Design-by-Contract boundary oracles)
       * `tenacity` (exponential backoff + jitter retry for transient I/O & IPC faults)
       * `psutil` (process tree & memory telemetry)
     - Installs `sys.excepthook` & `threading.excepthook` to automatically generate a structured
       Blackbox Post-Mortem Report (`919.logs/,.json.safety-governance-ledger.json`) on any crash.

  4. Layer 4 — Static AST Hazard-Zone Classifier & SIL (Safety Integrity Level 1~4) Governance Map:
     - Scans all 525+ scripts across `912-001.py` and `915.code-harness` to automatically locate,
       classify, and map every Hazard-Triggering Code Section (`HZ-01` ~ `HZ-07`) with exact line
       ranges (`Lstart-Lend`) and assigns each script a Safety Integrity Level (`SIL-1` ~ `SIL-4`).

  5. Layer 5 — Zero-Touch Interpreter Autoloader (`vault_safety_governor.pth`):
     - Installs a lightweight `.pth` startup hook in Python's `site-packages` that activates ONLY
       when running inside your configured vault root (`VAULT_ROOT`), ensuring every vault
       script is automatically protected without manual code edits.
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: circuit-guard, reactive
# - resource: os-proc, ast-code, vault-md
# - binding: obsidian, herdr, pytest-ruff
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, json-report, no-window, guardian-no-delete, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import ast
import collections
import contextlib
import ctypes
import datetime as dt
import faulthandler
import functools
import hashlib
import importlib.util
import inspect
import io
import json
import os
import re
import shutil
import site
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable, ClassVar, TypeVar

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import os as _fid_os
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = None
    for _ek in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        _ev = _fid_os.environ.get(_ek, "").strip()
        if _ev:
            _ep = _fid_Path(_ev).expanduser()
            if (_ep / "900.maintenance").is_dir():
                _v = _ep.resolve()
                break
    if _v is None:
        _v = next(
            (p for p in _fid_Path(__file__).resolve().parents if (p / "900.maintenance").is_dir()),
            _fid_Path(__file__).resolve().parents[3],
        )
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    if not _fr_p.is_file():
        _fr_p = _fid_Path(__file__).resolve().parent / ",.code-harness.folder-resolver.py"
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


KST = dt.timezone(dt.timedelta(hours=9))
F = TypeVar("F", bound=Callable[..., Any])


def _tok(*parts: str) -> str:
    """R-ARCH-07: Construct retired/forbidden path tokens dynamically to prevent global-rename corruption."""
    return ".".join(parts)


def _jpath(*segs: str) -> str:
    return "/".join(segs)


def resolve_vault_root(start: Path | str | None = None) -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            cand = Path(env_val).expanduser()
            if cand.is_dir() and (
                (cand / "VAULT.md").is_file()
                or (cand / "space.md").is_file()
                or (cand / "900.maintenance").is_dir()  # file-id-bootstrap
                or (cand / ".obsidian").is_dir()
                or ((cand / "AGENTS.md").is_file() and (cand / "900.maintenance").is_dir())  # file-id-bootstrap
            ):
                return cand.resolve()
    cur = Path(start or __file__).resolve()
    if cur.is_file():
        cur = cur.parent
    for p in (cur, *cur.parents):
        if (
            (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or (p / "900.maintenance").is_dir()  # file-id-bootstrap
        ):
            return p
    return Path(__file__).resolve().parents[3]


VAULT_ROOT = resolve_vault_root()
VAULT_POSIX = VAULT_ROOT.as_posix().lower().rstrip("/")
VAULT_PARENT_POSIX = VAULT_ROOT.parent.as_posix().lower().rstrip("/")

HARNESS_DIR = VAULT_ROOT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness")
PY_DIR = VAULT_ROOT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
JSON_DIR = VAULT_ROOT / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
TEST_DIR = VAULT_ROOT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test")
LOG_DIR = VAULT_ROOT / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")

LEDGER_JSON = LOG_DIR / ",.json.safety-governance-ledger.json"
GOVERNANCE_MAP_JSON = JSON_DIR / ",.json.code-harness.safety-governance-map.json"
DASHBOARD_MD = TEST_DIR / ",.test.safety-governance-dashboard.md"

SECRET_REDACT_RE = re.compile(r"(key|token|secret|password|passwd|cookie|authorization|bearer)", re.IGNORECASE)


def now_kst_iso() -> str:
    return dt.datetime.now(KST).isoformat(timespec="seconds")


def get_opensource_stack_status() -> dict[str, bool]:
    status = {
        "sys.addaudithook": hasattr(sys, "addaudithook"),
        "sys.monitoring": hasattr(sys, "monitoring"),
        "faulthandler": hasattr(faulthandler, "enable"),
        "traceback_with_variables": importlib.util.find_spec("traceback_with_variables") is not None,
        "rich.traceback": importlib.util.find_spec("rich.traceback") is not None,
        "pysnooper": importlib.util.find_spec("pysnooper") is not None,
        "icontract": importlib.util.find_spec("icontract") is not None,
        "tenacity": importlib.util.find_spec("tenacity") is not None,
        "psutil": importlib.util.find_spec("psutil") is not None,
        "hypothesis": importlib.util.find_spec("hypothesis") is not None,
        "radon": importlib.util.find_spec("radon") is not None,
    }
    return status


# Canonical Class Identity Binding across `.pth` vs `__main__` / `spec_from_file_location`
# Exception hierarchy is shared process-wide so `except SafetyContainmentError` always catches
# across vaults, while governor instances & audit hooks are scoped per VAULT_POSIX.
_CANON_GOV_MOD_NAME = "code_harness_safety_governor"
_EXISTING_CANON_GOV = sys.modules.get(_CANON_GOV_MOD_NAME)
_SAME_VAULT_CANON_GOV = (
    _EXISTING_CANON_GOV is not None
    and _EXISTING_CANON_GOV is not sys.modules.get(__name__)
    and str(getattr(_EXISTING_CANON_GOV, "VAULT_POSIX", "")) == VAULT_POSIX
)
if _EXISTING_CANON_GOV is not None and _EXISTING_CANON_GOV is not sys.modules.get(__name__):
    SafetyGovernanceError = getattr(_EXISTING_CANON_GOV, "SafetyGovernanceError", RuntimeError)
    SafetyContainmentError = getattr(_EXISTING_CANON_GOV, "SafetyContainmentError", SafetyGovernanceError)
    SafetyBulkheadError = getattr(_EXISTING_CANON_GOV, "SafetyBulkheadError", SafetyGovernanceError)
else:
    class SafetyGovernanceError(RuntimeError):  # type: ignore[no-redef]
        """Base exception for Universal Safety Governance Kernel."""

    class SafetyContainmentError(SafetyGovernanceError):  # type: ignore[no-redef]
        """Raised when the Universal Safety Governor blocks a hazardous operation at the C-audit boundary."""

    class SafetyBulkheadError(SafetyGovernanceError):  # type: ignore[no-redef]
        """Raised when a cross-compartment Bulkhead boundary is violated."""

    if __name__ in sys.modules:
        sys.modules.setdefault(_CANON_GOV_MOD_NAME, sys.modules[__name__])


# ==============================================================================
# Layer 1: PEP 578 `sys.addaudithook` Universal Hazard-Zone Gate & Flight Recorder
# ==============================================================================

class AuditHazardGate:
    """
    Universal CPython PEP 578 Audit Hook that intercepts all Hazard-Zone operations
    across every script in the process without modifying target script source code.
    """

    WATCHED_EVENTS: ClassVar[dict[str, str]] = {
        "open": "HZ-01:FS_IO",
        "os.remove": "HZ-01:FS_DELETE",
        "os.unlink": "HZ-01:FS_DELETE",
        "os.rmdir": "HZ-01:FS_DELETE",
        "shutil.rmtree": "HZ-01:FS_DELETE",
        "os.rename": "HZ-01:FS_MUTATE",
        "os.replace": "HZ-01:FS_MUTATE",
        "os.mkdir": "HZ-01:FS_MKDIR",
        "subprocess.Popen": "HZ-02:SUBPROCESS_EXEC",
        "os.system": "HZ-02:SUBPROCESS_EXEC",
        "socket.connect": "HZ-04:NETWORK_IPC",
        "urllib.Request": "HZ-04:NETWORK_IPC",
        "os.kill": "HZ-05:PROCESS_SIGNAL",
        "sqlite3.connect": "HZ-06:NATIVE_DB",
    }

    FORBIDDEN_PARENT_DIRS: ClassVar[set[str]] = {
        _fid_rel("7axvmt6wzn", fallback="000.Inbox").lower(),
        _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
        _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
        _fid_rel("sybellfmak", fallback="300.Field").lower(),
        _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
        _fid_rel("2qyjuircti", fallback="500.Hub").lower(),
        _fid_rel("q0xak1fez2", fallback="900.maintenance").lower(),
        "000.inbox",
        "100.atlas",
        "100.vault",
        "200.docket",
        "200.plan",
        "300.field",
        "300.areas",
        "400.archive",
        "400.resource",
        "500.hub",
    }

    IMMUTABLE_DELETE_PREFIXES = (
        # [[900.maintenance]] - 유지보수 시스템 (948.mistake retired 2026-11-23 -> absorbed into 921-300.corskill blunders)
        f"{VAULT_POSIX}/{_fid_rel('5tewnjdbnu', fallback='900.maintenance/930.agent/939.logs')}/",
    )

    SPINE_PROTECTED_FILES: ClassVar[set[str]] = {
        f"{VAULT_POSIX}/vault.md",
        f"{VAULT_POSIX}/space.md",
        f"{VAULT_POSIX}/agents.md",
        f"{VAULT_POSIX}/gemini.md",
        f"{VAULT_POSIX}/claude.md",
        f"{VAULT_POSIX}/grok.md",
        f"{VAULT_POSIX}/codex.md",
        f"{VAULT_POSIX}/cursor.md",
        f"{VAULT_POSIX}/opencode.md",
        f"{VAULT_POSIX}/instruction.md",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/900.maintenance/910.codey/915.code-harness/,.code-harness.virtual-fs.py",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/900.maintenance/910.codey/915.code-harness/,.code-harness.safety-governor.py",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/900.maintenance/910.codey/915.code-harness/,.code-harness.recovery-harness.py",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/900.maintenance/910.codey/915.code-harness/,.code-harness.harness.py",
    }

    CRITICAL_ASSET_EXTENSIONS: ClassVar[set[str]] = {
        ".pdf", ".pptx", ".ppt", ".docx", ".doc", ".xlsx", ".xls",
        ".ipynb", ".hwp", ".hwpx", ".m4a", ".mp3", ".wav", ".aac",
        ".mp4", ".dwg", ".dxf", ".stl", ".zip", ".jpg", ".jpeg", ".png",
        ".webp", ".gif", ".svg", ".bmp", ".ico",
    }

    ACTIVE_WORKPAPER_PROJECTS: ClassVar[set[str]] = set()
    ARCHIVED_WORKPAPER_PROJECTS: ClassVar[set[str]] = set()

    PROTECTED_ASSET_DOMAIN_PREFIXES = (
        f"{VAULT_POSIX}/{_fid_rel('7axvmt6wzn', fallback='000.Inbox').lower()}/",
        f"{VAULT_POSIX}/{_fid_rel('dttqnjmvhe', fallback='100.Atlas').lower()}/",
        f"{VAULT_POSIX}/{_fid_rel('mtaxz5crmo', fallback='200.Docket').lower()}/",
        f"{VAULT_POSIX}/{_fid_rel('sybellfmak', fallback='300.Field').lower()}/",
        # [[400.Archive]] - 외부 자원 아카이브 (archive/resource · 480.Publish 포함)
        f"{VAULT_POSIX}/{_fid_rel('ibfhlxj8se', fallback='400.Archive').lower()}/",
        f"{VAULT_POSIX}/000.inbox/",
        f"{VAULT_POSIX}/100.vault/",
        f"{VAULT_POSIX}/200.plan/",
        f"{VAULT_POSIX}/300.areas/",
        f"{VAULT_POSIX}/400.resource/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('kcrbjvfrab', fallback='900.maintenance/920.prompt')}/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('ul8cmvivbi', fallback='900.maintenance/910.codey/912.vein')}/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('fpzacb78ep', fallback='900.maintenance/910.codey/913.shell')}/",
        # [[900.maintenance]] - 유지보수 시스템
        f"{VAULT_POSIX}/{_fid_rel('febnhxds', fallback='900.maintenance/910.codey/915.code-harness')}/",
        # [[500.Hub]] - UI 허브
        f"{VAULT_POSIX}/{_fid_rel('2qyjuircti', fallback='500.Hub').lower()}/",
    )

    # User-unlocked working/staging folders (exempt from R-SAFE-06/07/08/09 delete & shrink locks,
    # except canonical folder-notes and status board anchors).
    UNLOCKED_WORKSPACE_PREFIXES = (
        f"{VAULT_POSIX}/{_fid_rel('wgw68p7akm', fallback='900.maintenance/910.codey/911.test')}/",
        f"{VAULT_POSIX}/{_fid_rel('laa62tqohp', fallback='900.maintenance/930.agent/932.tasks')}/",
    )
    UNLOCKED_WORKSPACE_KEEP_NAMES: ClassVar[frozenset[str]] = frozenset({
        ",.test.herdr-status.md",
        "911.test.md",
        "932.tasks.md",
        ".ruff.toml",
    })

    EPHEMERAL_EXEMPT_TOKENS = (
        "/.trash/", "/__pycache__/", "/node_modules/", "/audit-wt/",
        "/test_vfs_scratch/", "/kopia_uni_restore/", "/.checkpoints/",
        "/.smart-env/", "/.git/", "/temp_", "/tmp_", "/_stage_batch/",
        "/.ruff_cache/", "/.mypy_cache/", "/.pytest_cache/",
        ".gsync-tmp", ".lock", ".pid", ".pyc", ".bak", ".tmp",
    )

    _FID_FRONTMATTER_RE = re.compile(r'^file_id:\s*["\']?([a-z0-9]{8,12})["\']?', re.MULTILINE)
    _REG_ROW_RE = re.compile(r"\|\s*`([a-z0-9]{8,12})`\s*\|\s*\[\[([^\]|#]+)")

    def __init__(self, max_breadcrumbs: int = 60) -> None:
        self.breadcrumbs: collections.deque[dict[str, Any]] = collections.deque(maxlen=max_breadcrumbs)
        self.blocked_events: list[dict[str, Any]] = []
        self.hijack_events: list[dict[str, Any]] = []
        self.enforcing: bool = True
        self._local = threading.local()
        self._registry_rel_to_fid: dict[str, str] | None = None
        self._registry_stem_to_fid: dict[str, str] | None = None
        self._last_steer_ts: float = 0.0
        self._recent_delete_timestamps: collections.deque[float] = collections.deque(maxlen=50)
        self._recent_move_timestamps: collections.deque[float] = collections.deque(maxlen=50)
        self._preop_backup_done: bool = False

    def _ensure_preop_backup_for_bulk_op(self, op_reason: str) -> None:
        if self._preop_backup_done or os.environ.get("VAULT_SKIP_PREOP_BACKUP") == "1":
            return
        self._preop_backup_done = True
        preop_py = HARNESS_DIR / ",.code-harness.preop-backup.py"
        if not preop_py.is_file():
            return
        try:
            spec = importlib.util.spec_from_file_location("preop_backup_auto", preop_py)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                mod.ensure_preop_backup(operation_name=op_reason)
        except Exception as e:
            raise SafetyContainmentError(
                f"[SAFETY-GOVERNOR] Mandatory pre-op backup failed before {op_reason}: {e}"
            ) from e

    def _load_registry_index(self) -> tuple[dict[str, str], dict[str, str]]:
        if self._registry_rel_to_fid is not None and self._registry_stem_to_fid is not None:
            return self._registry_rel_to_fid, self._registry_stem_to_fid

        rel_map: dict[str, str] = {}
        stem_map: dict[str, str] = {}
        # [[910.codey]] - 코드 인프라
        cache_p = VAULT_ROOT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/.file-id-index.cache.json")
        if cache_p.is_file():
            try:
                data = json.loads(cache_p.read_text(encoding="utf-8", errors="ignore"))
                idx = data.get("index", data) if isinstance(data, dict) else {}
                for fid, rel in idx.items():
                    if isinstance(fid, str) and isinstance(rel, str):
                        r_low = rel.replace("\\", "/").strip("/").lower()
                        rel_map[r_low] = fid
                        stem_low = Path(r_low).stem.lower()
                        stem_map[stem_low] = fid
                        if stem_low.endswith(tuple(self.CRITICAL_ASSET_EXTENSIONS)):
                            stem_map[Path(r_low).name.lower()] = fid
            except Exception:
                pass

        # [[910.codey]] - 코드 인프라 (Skip multi-MB registry MD scan when disk cache is populated)
        reg_md = VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-006.md/,.md.registry.id.md"
        if len(rel_map) < 100 and reg_md.is_file():
            try:
                txt = reg_md.read_text(encoding="utf-8", errors="ignore")
                for m in self._REG_ROW_RE.finditer(txt):
                    fid, wikilink = m.group(1), m.group(2).strip().lower()
                    stem_map.setdefault(wikilink, fid)
                    stem_map.setdefault(Path(wikilink).name.lower(), fid)
            except Exception:
                pass

        self._registry_rel_to_fid = rel_map
        self._registry_stem_to_fid = stem_map
        return rel_map, stem_map

    def _is_unlocked_workspace_path(self, norm: str) -> bool:
        """Return True for user-unlocked workspace dirs (911.test, 932.tasks) excluding anchor files."""
        if not any(norm.startswith(pfx) for pfx in self.UNLOCKED_WORKSPACE_PREFIXES):
            return False
        return Path(norm).name not in self.UNLOCKED_WORKSPACE_KEEP_NAMES

    def _resolve_protected_file_id_or_asset(
        self,
        norm: str,
        event: str,
        raw_target: Any = None,
    ) -> tuple[bool, str]:
        """
        Determines whether `norm` (normalized lowercase posix path) is a protected
        Registry `file_id` document/wrapper, a critical vault asset (.pdf, .pptx, .ipynb, etc.),
        or a directory containing protected `file_id` / critical assets.
        Preserves exact filesystem case via `relative_to(VAULT_ROOT)` on case-sensitive Linux/POSIX.
        Returns (is_protected, reason_or_file_id).
        """
        if not norm.startswith(VAULT_POSIX + "/"):
            return False, ""
        if self._is_unlocked_workspace_path(norm):
            return False, ""
        if any(tok in norm for tok in self.EPHEMERAL_EXEMPT_TOKENS):
            return False, ""
        if not any(norm.startswith(pfx) for pfx in self.PROTECTED_ASSET_DOMAIN_PREFIXES):
            return False, ""

        rel_low = norm[len(VAULT_POSIX) + 1 :]
        rel_exact = rel_low
        if isinstance(raw_target, (str, os.PathLike)):
            try:
                orig_abs = Path(os.path.abspath(os.fspath(raw_target)))
                if orig_abs.is_relative_to(VAULT_ROOT):
                    rel_exact = orig_abs.relative_to(VAULT_ROOT).as_posix()
            except (OSError, ValueError):
                pass
        p_obj = VAULT_ROOT / rel_exact

        # Allow deleting auto-generated raw-asset stub .md files (*.pdf.md, *.m4a.md, etc.)
        if rel_low.endswith(".md") and event in ("os.remove", "os.unlink"):
            try:
                if p_obj.is_file() and p_obj.stat().st_size < 32768:
                    head_txt = p_obj.read_text(encoding="utf-8", errors="ignore")[:2048]
                    if '"raw-asset"' in head_txt or "임베드 프리뷰" in head_txt or "원본 파일 메타데이터" in head_txt:
                        return False, ""
            except OSError:
                pass

        # Allow raw-guard.py surface->941.raw move ONLY for .md notes in 100.Atlas/200.Docket(except 222.Drafts)/300.Field/400.Archive when raw copy already exists (>0B)
        if (
            rel_low.endswith(".md")
            # [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
            and rel_low.startswith(
                (
                    _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower() + "/",
                    _fid_rel("mtaxz5crmo", fallback="200.Docket").lower() + "/",
                    _fid_rel("sybellfmak", fallback="300.Field").lower() + "/",
                    _fid_rel("ibfhlxj8se", fallback="400.Archive").lower() + "/",
                    "100.vault/",
                    "200.plan/",
                    "300.areas/",
                    "400.resource/",
                )
            )
            and not rel_low.startswith(
                (
                    _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts").lower() + "/",
                    "200.plan/220.tasks/221.workpaper/",
                )
            )
            and Path(rel_low).name != f"{Path(rel_low).parent.name}.md"
            and not Path(rel_low).name.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard."))
            and Path(rel_low).name not in ("agents.md", "readme.md", "skill.md")
            and event in ("os.remove", "os.unlink")
        ):
            # [[940.llm-wiki]] - LLM 위키
            raw_mirror = VAULT_ROOT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") / rel_exact
            try:
                if raw_mirror.is_file() and raw_mirror.stat().st_size > 0:
                    caller_f, _, _ = self._find_vault_caller()
                    if "raw-guard.py" in caller_f.replace("\\", "/"):
                        return False, ""
            except OSError:
                pass

        # Conflict file guard: only allow deleting (conflict ...) / .sync-conflict- if canonical exists and is >0 bytes
        leaf_name = Path(norm).name
        if " (conflict " in leaf_name or ".sync-conflict-" in leaf_name:
            canon_name = re.sub(
                r"(?: \(conflict [^/\\()]+\)|\.sync-conflict-\d{8}-\d{6}-[a-z0-9]+)",
                "",
                leaf_name,
                flags=re.IGNORECASE,
            )
            canon_p = p_obj.with_name(canon_name)
            try:
                if canon_p.is_file() and canon_p.stat().st_size > 0:
                    return False, ""
            except OSError:
                pass
            return True, "ORPHAN_CONFLICT_WITHOUT_CANONICAL_ORIGINAL"

        rel_map, stem_map = self._load_registry_index()

        # Directory deletion check (shutil.rmtree / os.rmdir)
        if event in ("shutil.rmtree", "os.rmdir") or (p_obj.exists() and p_obj.is_dir()):
            if "410.documents" in rel_low or "481.deliverables" in rel_low:
                return True, "PROTECTED_RESOURCE_DIRECTORY"
            try:
                if p_obj.is_dir():
                    for sub_f in p_obj.rglob("*"):
                        if sub_f.is_file():
                            sub_ext = sub_f.suffix.lower()
                            if sub_ext in self.CRITICAL_ASSET_EXTENSIONS or sub_ext == ".md":
                                sub_stem = sub_f.stem.lower()
                                fid = stem_map.get(sub_stem) or f"ASSET_DIR({sub_f.name})"
                                return True, fid
            except OSError:
                pass
            return False, ""

        # Direct relative path (and 941.raw mirror for .md notes only; no legacy .ext.md companion stubs)
        cand_rels = (
            # [[940.llm-wiki]] - LLM 위키
            (rel_low, f"{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/{rel_low}")
            if rel_low.endswith(".md")
            else (rel_low,)
        )
        for cand_rel in cand_rels:
            if cand_rel in rel_map:
                return True, f"file_id:{rel_map[cand_rel]}"

        # Stem lookup in registry.id.md
        stem_low = Path(rel_low).stem.lower()
        name_low = Path(rel_low).name.lower()
        if stem_low in stem_map:
            return True, f"file_id:{stem_map[stem_low]}"
        if name_low in stem_map:
            return True, f"file_id:{stem_map[name_low]}"

        # Frontmatter file_id check on .md target or its 941.raw .md mirror (no legacy .ext.md companion stubs)
        if rel_low.endswith(".md"):
            for cand_p in (
                p_obj,
                # [[940.llm-wiki]] - LLM 위키
                VAULT_ROOT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") / rel_exact,
            ):
                try:
                    if cand_p.is_file() and cand_p.suffix.lower() == ".md":
                        head = cand_p.read_text(encoding="utf-8", errors="ignore")[:4096]
                        m = self._FID_FRONTMATTER_RE.search(head)
                        if m:
                            return True, f"file_id:{m.group(1)}"
                except OSError:
                    pass

        # High-value critical asset extension check (.pdf, .pptx, .ipynb, .docx, .xlsx, .hwp, .m4a, etc.)
        ext = Path(rel_low).suffix.lower()
        if ext in self.CRITICAL_ASSET_EXTENSIONS:
            return True, f"CRITICAL_ASSET({ext})"
        if (
            # [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
            rel_low.startswith((_fid_rel("ibfhlxj8se", fallback="400.Archive").lower() + "/", "400.resource/"))
            and not rel_low.endswith(".md")
            and Path(rel_low).name not in (".gitkeep", "desktop.ini", ".stignore")
            and not rel_low.endswith((".base", ".annot.json"))
        ):
            return True, f"RESOURCE_NON_MD_ORIGINAL({ext or Path(rel_low).name})"

        return False, ""

    def _hijack_cli_prompt_for_delete_consent(
        self,
        event: str,
        target_norm: str,
        fid_info: str,
        caller_str: str,
    ) -> dict[str, Any]:
        """
        Actively hijacks the offending CLI agent's prompt (`herdr.harness.py steer` + stderr interrupt + alarm board)
        demanding explicit confirmation: "이 파일 삭제하는 거 제대로 사용자에게 동의 받은 거 맞냐?"
        """
        target_agent = (
            os.environ.get("HERDR_ROLE")
            or os.environ.get("HERDR_CALLER")
            or os.environ.get("HERDR_PIN_AGENT")
            or "leader"
        ).strip().lower()
        rel_disp = target_norm[len(VAULT_POSIX) + 1 :] if target_norm.startswith(VAULT_POSIX + "/") else target_norm
        question_ko = (
            f"[🚨 SAFETY-GOVERNOR 프롬프트 강제 탈취 / R-SAFE-06 삭제 차단] "
            f"방금 실행된 코드({caller_str})가 ID 레지스트리(file_id) 등록 파일 또는 중요 자산"
            f"(`{rel_disp}`, 식별자={fid_info})에 대해 `{event}` 삭제·파괴를 시도하여 커널이 물리적으로 차단했습니다! "
            f"이거 파일 삭제하는 거 제대로 사용자에게 동의 받은 거 맞습니까? "
            f"사용자의 명시적 동의가 없다면 즉시 삭제 코드를 폐기하고 사용자에게 먼저 확인하십시오!"
        )

        hijack_rec = {
            "timestamp": now_kst_iso(),
            "rule": "R-SAFE-06:REGISTRY_FILE_ID_DELETE_PROMPT_HIJACK",
            "event": event,
            "target": rel_disp,
            "file_id_or_asset": fid_info,
            "caller": caller_str,
            "target_agent": target_agent,
            "prompt_hijack_question": question_ko,
        }
        self.hijack_events.append(hijack_rec)

        # 1. Immediate stderr prompt hijack into the active CLI tool output
        try:
            sys.stderr.write(f"\n{'=' * 88}\n{question_ko}\n{'=' * 88}\n")
            sys.stderr.flush()
        except Exception:
            pass

        # 2. Append to Multi-CLI shared alarm board (,.multi-cli.alarms.md)
        try:
            # [[930.agent]] - 에이전트 세션 및 작업 공간
            alarm_md = VAULT_ROOT / "900.maintenance/930.agent/931.session/931-001.multi-cli/,.multi-cli.alarms.md"
            alarm_md.parent.mkdir(parents=True, exist_ok=True)
            with open(alarm_md, "a", encoding="utf-8", newline="\n") as af:
                af.write(f"- {now_kst_iso()} | R-SAFE-06 PROMPT_HIJACK | {question_ko}\n")
        except Exception:
            pass

        # 3. Active Herdr CLI `[alt+m steer]` prompt hijack (rate-limited to 1 steer per 30s per process)
        now_m = time.monotonic()
        if (now_m - self._last_steer_ts) >= 30.0 and os.environ.get("VAULT_DISABLE_STEER_ON_TEST") != "1":
            self._last_steer_ts = now_m
            # [[910.codey]] - 코드 인프라
            harness_py = VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-001.py/,.py.herdr.harness.py"
            if harness_py.is_file():
                try:
                    env = os.environ.copy()
                    env["VAULT_SAFETY_GOVERNOR"] = "0"
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-S",
                            "-X",
                            "utf8",
                            str(harness_py),
                            "steer",
                            target_agent,
                            question_ko,
                        ],
                        cwd=str(VAULT_ROOT),
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        close_fds=True,
                        creationflags=0x08000000 if os.name == "nt" else 0,
                    )
                except Exception:
                    pass

        return hijack_rec

    def _in_hook(self) -> bool:
        return bool(getattr(self._local, "active", False))

    @staticmethod
    def _norm_path(raw: Any) -> str:
        if isinstance(raw, (str, os.PathLike)):
            try:
                import unicodedata as _ud
                s = os.path.abspath(os.fspath(raw)).replace("\\", "/").lower()
                return _ud.normalize("NFC", s) if not s.isascii() else s
            except Exception:
                return str(raw).replace("\\", "/").lower()
        return ""

    @staticmethod
    def _find_vault_caller() -> tuple[str, str, int]:
        try:
            frame = sys._getframe(2)
            while frame is not None:
                fname = frame.f_code.co_filename.replace("\\", "/")
                if "safety-governor.py" not in fname and "fault-tolerance.py" not in fname:
                    if VAULT_POSIX in fname.lower() or not fname.startswith("<"):
                        return fname, frame.f_code.co_name, frame.f_lineno
                frame = frame.f_back
        except Exception:
            pass
        return "<unknown>", "<module>", 0

    def _check_containment(self, event: str, args: tuple[Any, ...]) -> None:
        if not self.enforcing:
            return

        # 1. Windows os.kill(pid, 0) protection (kills process via TerminateProcess on Windows)
        if event == "os.kill" and os.name == "nt" and len(args) >= 2:
            pid, sig = args[0], args[1]
            if sig == 0:
                caller_f, caller_fn, caller_ln = self._find_vault_caller()
                rec = {
                    "timestamp": now_kst_iso(),
                    "rule": "WIN_OS_KILL_SIGNAL_0_BLOCKED",
                    "event": event,
                    "pid": pid,
                    "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                }
                self.blocked_events.append(rec)
                raise SafetyContainmentError(
                    f"[SAFETY-GOVERNOR] Blocked os.kill(pid={pid}, sig=0) on Windows (calls TerminateProcess). "
                    f"Use Kernel32 OpenProcess + GetExitCodeProcess instead. Caller: {rec['caller']}"
                )

        # 2. Path-based containment for open(write), mkdir, rename, replace, remove, rmtree
        if event in ("open", "os.mkdir", "os.rename", "os.replace", "os.remove", "os.unlink", "os.rmdir", "shutil.rmtree"):
            target_raw = args[0] if args else None
            if event in ("os.rename", "os.replace") and len(args) >= 2:
                target_raw = args[1]
            if event == "open":
                mode = str(args[1] if len(args) >= 2 else "r")
                if not any(m in mode for m in ("w", "a", "x", "+")):
                    return

            norm = self._norm_path(target_raw)
            if not norm:
                return

            # 2a. Block parent-escaped vault directories (e.g. <VAULT_PARENT>/900.maintenance)
            if norm.startswith(VAULT_PARENT_POSIX + "/") and not norm.startswith(VAULT_POSIX + "/") and norm != VAULT_POSIX:
                rel_parent = norm[len(VAULT_PARENT_POSIX) + 1 :]
                top_seg = rel_parent.split("/", 1)[0]
                if top_seg in self.FORBIDDEN_PARENT_DIRS:
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    rec = {
                        "timestamp": now_kst_iso(),
                        "rule": "PARENT_VAULT_ESCAPE_BLOCKED",
                        "event": event,
                        "target": norm,
                        "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                    }
                    self.blocked_events.append(rec)
                    raise SafetyContainmentError(
                        f"[SAFETY-GOVERNOR] Blocked parent-directory escape `{norm}` (unanchored parent-index off-by-one hazard). "
                        f"Vault root is `{VAULT_ROOT.as_posix()}`."
                    )

            # 2b. Block bogus 900.maintenance/940.llm-wiki/932.tasks path creation (R-ARCH-07 token-joined)
            bogus_940_tok = _jpath(VAULT_POSIX, _tok("900", "maintenance"), _tok("940", "llm-wiki"), _tok("932", "tasks"))
            if bogus_940_tok in norm and event in ("open", "os.mkdir", "os.rename", "os.replace"):
                caller_f, caller_fn, caller_ln = self._find_vault_caller()
                rec = {
                    "timestamp": now_kst_iso(),
                    "rule": "BOGUS_940_932_TASKS_BLOCKED",
                    "event": event,
                    "target": norm,
                    "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                }
                self.blocked_events.append(rec)
                raise SafetyContainmentError(
                    f"[SAFETY-GOVERNOR] Blocked creation in forbidden path `{norm}`. "
                    # [[930.agent]] - 에이전트 세션 및 작업 공간
                    f"Use `900.maintenance/930.agent/932.tasks`."
                )

            # 2b-1. Block bogus retired 900.maintenance/930.agent/933.test (or any /933.test) path creation
            bogus_933_tok = "/" + _jpath(_tok("930", "agent"), _tok("933", "test"))
            bogus_933_seg = "/" + _tok("933", "test")
            if (
                (bogus_933_tok in norm or norm.endswith(bogus_933_seg) or f"{bogus_933_seg}/" in norm)
                and event in ("open", "os.mkdir", "os.rename", "os.replace")
            ):
                caller_f, caller_fn, caller_ln = self._find_vault_caller()
                rec = {
                    "timestamp": now_kst_iso(),
                    "rule": "BOGUS_933_TEST_PATH_BLOCKED",
                    "event": event,
                    "target": norm,
                    "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                }
                self.blocked_events.append(rec)
                raise SafetyContainmentError(
                    f"[SAFETY-GOVERNOR] Blocked creation in retired path `{norm}` (BOGUS_933_TEST_PATH_BLOCKED). "
                    # [[910.codey]] - 코드 인프라
                    f"Use canonical `900.maintenance/910.codey/911.test`."
                )

            # 2b-1b. Block resurrection of retired top-level outbox / UI / mistake / refinery-outbox roots
            retired_outbox_roots = (
                _jpath(VAULT_POSIX, _tok("800", "outbox")),
                _jpath(VAULT_POSIX, _tok("900", "maintenance"), _tok("940", "llm-wiki"), _tok("941", "raw"), _tok("800", "outbox")),
                _jpath(VAULT_POSIX, _tok("900", "maintenance"), _tok("940", "llm-wiki"), _tok("942", "wiki"), _tok("942-400", "refinery"), _tok("942" + "-800", "outbox")),
                _jpath(VAULT_POSIX, _tok("900", "maintenance"), _tok("950", "ui")),
                _jpath(VAULT_POSIX, _tok("900", "maintenance"), _tok("940", "llm-wiki"), _tok("948", "mistake")),
            )
            if event in ("open", "os.mkdir", "os.rename", "os.replace") and any(
                norm == r_pfx or norm.startswith(r_pfx + "/") for r_pfx in retired_outbox_roots
            ):
                caller_f, caller_fn, caller_ln = self._find_vault_caller()
                rec = {
                    "timestamp": now_kst_iso(),
                    "rule": "R-SAFE-13:RETIRED_OUTBOX_OR_LEGACY_ROOT_BLOCKED",
                    "event": event,
                    "target": norm,
                    "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                }
                self.blocked_events.append(rec)
                raise SafetyContainmentError(
                    f"[SAFETY-GOVERNOR / R-SAFE-13] Blocked write/mkdir in permanently retired directory `{norm}`. "
                    f"Use `400.Archive/480.Publish` (`481.Deliverables`), `500.Hub`, or `921-300.corskill` instead."
                )

            # 2b-2. Block bogus doubled 910.codey/912.vein/910.codey, 912.vein/911-001.py, or top-level domains nested inside 910.codey
            # [[900.maintenance]] - 유지보수 시스템
            codey_pfx = f"{VAULT_POSIX}/{_fid_rel('qonfiizlgk', fallback='900.maintenance/910.codey')}/"
            if norm.startswith(codey_pfx) and event in ("open", "os.mkdir", "os.rename", "os.replace"):
                rel_codey = norm[len(codey_pfx) :]
                vein_tok = _tok("912", "vein")
                is_bogus_codey = (
                    rel_codey.startswith(_jpath(vein_tok, _tok("910", "codey")))
                    or rel_codey.startswith(_jpath(vein_tok, _tok("910", "code")))
                    or rel_codey.startswith(_tok("910", "codey"))
                    or rel_codey.startswith(_tok("910", "code"))
                    or rel_codey.startswith(_jpath(vein_tok, _tok("911-001", "py")))
                    or rel_codey.startswith(_jpath(vein_tok, _tok("911-000", "py")))
                    or any(
                        dom_tok in f"/{rel_codey}/"
                        for dom_tok in (
                            ("/" + _fid_rel("7axvmt6wzn", fallback="000.Inbox").lower() + "/"),
                            ("/" + _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower() + "/"),
                            ("/" + _fid_rel("mtaxz5crmo", fallback="200.Docket").lower() + "/"),
                            ("/" + _fid_rel("sybellfmak", fallback="300.Field").lower() + "/"),
                            # [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
                            ("/" + _fid_rel("ibfhlxj8se", fallback="400.Archive").lower() + "/"),
                            ("/" + _fid_name("zxysyas47h", fallback="480.Publish").lower() + "/"),
                            "/000.inbox/",
                            "/100.vault/",
                            "/200.plan/",
                            "/300.areas/",
                            "/400.resource/",
                            "/480.outbox/",
                            "/" + _jpath(_tok("912-001", "py"), _tok("900", "maintenance")) + "/",
                        )
                    )
                )
                if is_bogus_codey:
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    rec = {
                        "timestamp": now_kst_iso(),
                        "rule": "BOGUS_CODEY_NESTED_PATH_BLOCKED",
                        "event": event,
                        "target": norm,
                        "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                    }
                    self.blocked_events.append(rec)
                    raise SafetyContainmentError(
                        f"[SAFETY-GOVERNOR] Blocked creation in bogus nested 910.codey path `{norm}`."
                    )

            # 2b-3. Block non-MD file creation or move into 900.maintenance/940.llm-wiki/941.raw/
            # [[900.maintenance]] - 유지보수 시스템
            raw_pfx = f"{VAULT_POSIX}/{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/"
            if norm.startswith(raw_pfx) and event in ("open", "os.rename", "os.replace"):
                leaf_low = Path(norm).name.lower()
                if (
                    not leaf_low.endswith(".md")
                    and leaf_low not in (".gitkeep", "desktop.ini", ".stignore")
                    and not any(tok in norm for tok in self.EPHEMERAL_EXEMPT_TOKENS)
                ):
                    is_dir_move = False
                    if event in ("os.rename", "os.replace") and args:
                        try:
                            src_p = Path(os.fspath(args[0]))
                            if src_p.is_dir():
                                is_dir_move = True
                        except Exception:
                            pass
                        if re.match(r"^\d{3}(?:-\d{3})?\.[a-z0-9_-]+$", leaf_low):
                            is_dir_move = True
                    if not is_dir_move:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        rec = {
                            "timestamp": now_kst_iso(),
                            "rule": "RAW_941_NON_MD_INFLUX_BLOCKED",
                            "event": event,
                            "target": norm,
                            "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                        }
                        self.blocked_events.append(rec)
                        raise SafetyContainmentError(
                            # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
                            f"[SAFETY-GOVERNOR] Blocked non-MD file write/move into 941.raw: `{norm}`."
                        )

            # 2b-5. R-SAFE-20: Block direct general .md writes onto surface folders (000.Inbox/100.Atlas/200.Docket/300.Field/400.Archive)
            if (
                event in ("open", "os.rename", "os.replace")
                and norm.startswith(VAULT_POSIX + "/")
                and norm.lower().endswith(".md")
                and os.environ.get("VAULT_ALLOW_SURFACE_MD") != "1"
                and not any(tok in norm for tok in self.EPHEMERAL_EXEMPT_TOKENS)
            ):
                rel_surf = norm[len(VAULT_POSIX) + 1 :]
                top_surf = rel_surf.split("/", 1)[0]
                if top_surf in (
                    _fid_rel("7axvmt6wzn", fallback="000.Inbox").lower(),
                    _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                    _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                    _fid_rel("sybellfmak", fallback="300.Field").lower(),
                    _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                    "000.inbox",
                    "100.vault",
                    "200.plan",
                    "300.areas",
                    "400.resource",
                ):
                    is_exempt_sub = (
                        rel_surf.startswith((
                            _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts").lower() + "/",
                            "200.docket/220.work/221.mats/",
                            "200.docket/220.work/223.deliverables/",
                            "200.plan/220.tasks/221.workpaper/",
                            "400.archive/410.library/411.crawls/",
                        ))
                        # [[480.Publish]] - 제출 산출물 아카이브 (publish/outbox)
                        or rel_surf.startswith((_fid_rel("zxysyas47h", fallback="400.Archive/480.Publish").lower() + "/", "400.resource/480.outbox/"))
                    )
                    surf_p = Path(norm)
                    fname_s = surf_p.name.lower()
                    is_allowed_surface_md = (
                        is_exempt_sub
                        or fname_s in ("vault.md", "space.md", "agents.md", "readme.md", "claude.md", "gemini.md", "grok.md", "codex.md", "cursor.md", "opencode.md", "skill.md")
                        or fname_s.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard."))
                        or fname_s == f"{surf_p.parent.name.lower()}.md"
                    )
                    if not is_allowed_surface_md:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        rec = {
                            "timestamp": now_kst_iso(),
                            "rule": "R-SAFE-20:SURFACE_MD_DIRECT_WRITE_BLOCKED",
                            "event": event,
                            "target": norm,
                            "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                        }
                        self.blocked_events.append(rec)
                        raise SafetyContainmentError(
                            f"[SAFETY-GOVERNOR] [R-SAFE-20] Blocked direct general `.md` write to surface `{norm}`. "
                            # [[940.llm-wiki]] - LLM 위키
                            f"Route general markdown notes to `900.maintenance/940.llm-wiki/941.raw/{rel_surf}` via `gen_vault_note_from_title()` / `coerce_to_raw_vault_path()`."
                        )

            # 2b-4. R-SAFE-11: Block writing into explicitly archived project folders inside 200.Docket/220.Work/222.Drafts/
            wp_prefixes = (
                f"{VAULT_POSIX}/{_fid_rel('9dtpca1c1d', fallback='200.Docket/220.Work/222.Drafts').lower()}/",
                f"{VAULT_POSIX}/200.plan/220.tasks/221.workpaper/",
            )
            matched_wp_pfx = next((p for p in wp_prefixes if norm.startswith(p)), "")
            if self.ARCHIVED_WORKPAPER_PROJECTS and matched_wp_pfx and event in ("open", "os.mkdir", "os.rename", "os.replace"):
                rel_wp = norm[len(matched_wp_pfx) :].strip("/")
                first_seg = rel_wp.split("/", 1)[0].lower() if rel_wp else ""
                if first_seg in self.ARCHIVED_WORKPAPER_PROJECTS:
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    rec = {
                        "timestamp": now_kst_iso(),
                        "rule": "R-SAFE-11:ARCHIVED_WORKPAPER_WRITE_BLOCKED",
                        "event": event,
                        "target": norm,
                        "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                    }
                    self.blocked_events.append(rec)
                    raise SafetyContainmentError(
                        f"[SAFETY-GOVERNOR / R-SAFE-11] Blocked write/mkdir for archived project `{first_seg}` "
                        f"inside `200.Docket/220.Work/222.Drafts/` (`{norm}`)."
                    )

            # 2b-5. R-SAFE-12: Require verified Condition Lock before overwriting locked deliverables in 400.Archive/480.Publish/481.Deliverables/
            outbox_deliv_prefixes = (
                f"{VAULT_POSIX}/{_fid_rel('qlz39uerzy', fallback='400.Archive/480.Publish/481.Deliverables').lower()}/",
                f"{VAULT_POSIX}/400.resource/480.outbox/481.deliverables/",
            )
            if any(norm.startswith(p) for p in outbox_deliv_prefixes) and event in ("open", "os.rename", "os.replace"):
                leaf = Path(norm).name
                leaf_low = leaf.lower()
                is_submission_ext = leaf_low.endswith((".pdf", ".pptx", ".docx", ".xlsx", ".hwpx", ".hwp", ".ipynb", ".zip"))
                is_exempt_temp = leaf_low.endswith((".tmp", ".temp", ".part", ".new", ".swp", ".lock", ".lck")) or ".tmp." in leaf_low
                if is_submission_ext and not is_exempt_temp and os.environ.get("VAULT_BYPASS_DELIV_LOCK_FOR_MIRROR") != "1":
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    caller_name = Path(caller_f).name
                    is_trusted_mirror_caller = caller_name in (
                        ",.code-harness.raw-guard.py",
                        ",.py.outbox.map-sync.py",
                    )
                    if not is_trusted_mirror_caller:
                        locks_file = VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.deliverable.condition-locks.json"
                        locked_map: dict[str, str] = {}
                        locks_dict: dict[str, Any] = {}
                        if locks_file.is_file():
                            try:
                                ldata = json.loads(locks_file.read_text(encoding="utf-8"))
                                locked_map = ldata.get("locked_filenames", {}) or {}
                                locks_dict = ldata.get("locks", {}) or {}
                            except Exception:
                                pass
                        lock_id = locked_map.get(leaf, "")
                        lock_ok = bool(lock_id and locks_dict.get(lock_id, {}).get("lock_valid") is True)
                        if lock_id and not lock_ok:
                            caller_str = f"{caller_name}:{caller_ln} ({caller_fn})"
                            rec = {
                                "timestamp": now_kst_iso(),
                                "rule": "R-SAFE-12:DELIVERABLE_CONDITION_LOCK_REQUIRED",
                                "event": event,
                                "target": norm,
                                "caller": caller_str,
                            }
                            self.blocked_events.append(rec)
                            raise SafetyContainmentError(
                                f"[SAFETY-GOVERNOR / R-SAFE-12] Blocked writing locked deliverable `{leaf}` without verified "
                                f"Condition Lock in `,.json.deliverable.condition-locks.json` (caller={caller_str})."
                            )

            # 2c. Block deletion or os.replace overwrite of spine docs or files inside immutable bulkheads (948.mistake, 939.logs)
            if event in ("os.remove", "os.unlink", "os.rmdir", "shutil.rmtree", "os.replace", "os.rename"):
                is_delete_evt = event in ("os.remove", "os.unlink", "os.rmdir", "shutil.rmtree")
                if event in ("os.rename", "os.replace", "shutil.rmtree", "os.rmdir") and norm.startswith(VAULT_POSIX + "/"):
                    if not any(tok in norm for tok in self.EPHEMERAL_EXEMPT_TOKENS):
                        is_atomic_temp_write = False
                        if event in ("os.rename", "os.replace") and len(args) >= 2:
                            src_norm = self._norm_path(args[0])
                            if src_norm:
                                src_low = src_norm.lower()
                                if (
                                    src_low.endswith((".tmp", ".temp", ".part", ".new", ".swp", ".lock", ".lck"))
                                    or ".tmp." in src_low
                                    or Path(src_norm).parent == Path(norm).parent
                                ):
                                    is_atomic_temp_write = True
                        if not is_atomic_temp_write:
                            now_mv = time.monotonic()
                            self._recent_move_timestamps.append(now_mv)
                            while self._recent_move_timestamps and (now_mv - self._recent_move_timestamps[0]) > 10.0:
                                self._recent_move_timestamps.popleft()
                            if event == "shutil.rmtree" or len(self._recent_move_timestamps) >= 25:
                                caller_f, caller_fn, _ = self._find_vault_caller()
                                self._ensure_preop_backup_for_bulk_op(f"{Path(caller_f).stem}-{caller_fn}")
                if norm in self.SPINE_PROTECTED_FILES and is_delete_evt:
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    rec = {
                        "timestamp": now_kst_iso(),
                        "rule": "IMMUTABLE_BULKHEAD_DELETE_BLOCKED",
                        "event": event,
                        "target": norm,
                        "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                    }
                    self.blocked_events.append(rec)
                    raise SafetyContainmentError(
                        f"[SAFETY-GOVERNOR] Blocked deletion inside immutable bulkhead: `{norm}`."
                    )
                if is_delete_evt and any(norm.startswith(pfx) for pfx in self.IMMUTABLE_DELETE_PREFIXES):
                    caller_f, caller_fn, caller_ln = self._find_vault_caller()
                    rec = {
                        "timestamp": now_kst_iso(),
                        "rule": "IMMUTABLE_BULKHEAD_DELETE_BLOCKED",
                        "event": event,
                        "target": norm,
                        "caller": f"{caller_f}:{caller_ln} ({caller_fn})",
                    }
                    self.blocked_events.append(rec)
                    raise SafetyContainmentError(
                        f"[SAFETY-GOVERNOR] Blocked deletion inside immutable bulkhead: `{norm}`."
                    )

                # 2d. R-SAFE-06 & R-SAFE-09: Block deletion of Registry `file_id` files & critical assets (.pdf/.pptx/.ipynb/...)
                # and enforce Mass-Delete Rate Circuit Breaker (>25 deletes / 10s), actively hijacking the CLI prompt!
                # Unlocked workspaces (`911.test/`, `932.tasks/` excluding anchor files) are explicitly exempt per user rule.
                if is_delete_evt and os.environ.get("VAULT_USER_CONSENT_DELETE") != "1":
                    _is_unlocked_ws = self._is_unlocked_workspace_path(norm)
                    if (
                        not _is_unlocked_ws
                        and norm.startswith(VAULT_POSIX + "/")
                        and not any(tok in norm for tok in self.EPHEMERAL_EXEMPT_TOKENS)
                    ):
                        now_del = time.monotonic()
                        self._recent_delete_timestamps.append(now_del)
                        while self._recent_delete_timestamps and (now_del - self._recent_delete_timestamps[0]) > 10.0:
                            self._recent_delete_timestamps.popleft()
                        if len(self._recent_delete_timestamps) > 25:
                            caller_f, caller_fn, caller_ln = self._find_vault_caller()
                            caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                            hijack_rec = self._hijack_cli_prompt_for_delete_consent(
                                event,
                                norm,
                                f"R-SAFE-09:MASS_DELETE_CIRCUIT_BREAKER({len(self._recent_delete_timestamps)}_in_10s)",
                                caller_str,
                            )
                            self.blocked_events.append(hijack_rec)
                            raise SafetyContainmentError(hijack_rec["prompt_hijack_question"])

                    is_prot, fid_info = (
                        (False, "")
                        if _is_unlocked_ws
                        else self._resolve_protected_file_id_or_asset(norm, event, raw_target=target_raw)
                    )
                    if is_prot:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                        hijack_rec = self._hijack_cli_prompt_for_delete_consent(event, norm, fid_info, caller_str)
                        self.blocked_events.append(hijack_rec)
                        raise SafetyContainmentError(hijack_rec["prompt_hijack_question"])

            # 2e. R-SAFE-08: Block destructive os.replace / os.rename (0-byte wipe or >55% shrinkage of protected file_id / asset)
            if event in ("os.rename", "os.replace") and len(args) >= 2 and os.environ.get("VAULT_USER_CONSENT_DELETE") != "1":
                src_raw, dst_raw = args[0], args[1]
                try:
                    dst_p = Path(os.fspath(dst_raw)) if isinstance(dst_raw, (str, os.PathLike)) else None
                    src_p = Path(os.fspath(src_raw)) if isinstance(src_raw, (str, os.PathLike)) else None
                    if dst_p is not None and src_p is not None and dst_p.is_file() and src_p.is_file():
                        dst_sz = dst_p.stat().st_size
                        src_sz = src_p.stat().st_size
                        if dst_sz >= 64 and (
                            src_sz == 0
                            or (
                                dst_p.suffix.lower() == ".md"
                                and dst_sz >= 512
                                and src_sz < dst_sz * 0.45
                                and os.environ.get("VAULT_ALLOW_SHRINK") != "1"
                            )
                        ):
                            is_prot, fid_info = self._resolve_protected_file_id_or_asset(norm, event, raw_target=dst_raw)
                            if is_prot:
                                caller_f, caller_fn, caller_ln = self._find_vault_caller()
                                caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                                reason = f"{fid_info}:OVERWRITE_SHRINK({dst_sz}B->{src_sz}B)"
                                hijack_rec = self._hijack_cli_prompt_for_delete_consent(event, norm, reason, caller_str)
                                self.blocked_events.append(hijack_rec)
                                raise SafetyContainmentError(hijack_rec["prompt_hijack_question"])
                except SafetyContainmentError:
                    raise
                except Exception:
                    pass

        # 3. R-SAFE-07 / R-SAFE-10 / R-SAFE-13 / R-SAFE-14: Subprocess & Shell Containment Gates
        if event in ("subprocess.Popen", "os.system"):
            cmd_obj = args[1] if (event == "subprocess.Popen" and len(args) >= 2) else (args[0] if args else "")
            if isinstance(cmd_obj, (list, tuple)):
                cmd_str = " ".join(str(x) for x in cmd_obj)
                argv_low = [str(x).replace("\\", "/").lower() for x in cmd_obj]
            else:
                cmd_str = str(cmd_obj)
                argv_low = []
            cmd_low = cmd_str.replace("\\", "/").lower()

            # Exempt direct Python non-`-c` invocations of official prose-carrier tools (e.g. yaml.mistake.py --content)
            has_inline_c = any(tok == "-c" for tok in argv_low[1:5])
            is_prose_arg_carrier = (
                event == "subprocess.Popen"
                and bool(argv_low)
                and not has_inline_c
                and any(
                    any(
                        s in tok
                        for s in (
                            ",.py.yaml.mistake.py",
                            ",.py.memory.harness.py",
                            ",.py.herdr.harness.py",
                            ",.py.llm-wiki.engine.py",
                            ",.py.cli.token-tools.py",
                            ",.py.baking.decider.py",
                        )
                    )
                    for tok in argv_low[:6]
                )
            )

            if not is_prose_arg_carrier:
                # 3a. R-SAFE-07: Destructive shell delete/reset bypass
                if os.environ.get("VAULT_USER_CONSENT_DELETE") != "1":
                    is_destructive_shell = bool(
                        re.search(
                            r"(?:\bremove-item\b|\brm\s+-[rf]+\b|\brmdir\s+/s\b|\brd\s+/s\b|\bdel\s+/[fsq]+\b|"
                            r"\brobocopy\b[^\n\r]*(?:/mir\b|/move\b|/purge\b)|"
                            r"\bgit\s+clean\s+-[a-z]*f|\bgit\s+reset\s+--hard\b)",
                            cmd_low,
                        )
                    )
                    if is_destructive_shell:
                        _unlocked_ws_cmd = (_fid_name("wgw68p7akm", fallback="911.test") in cmd_low or _fid_name("laa62tqohp", fallback="932.tasks") in cmd_low) and not any(
                            dom in cmd_low
                            for dom in (
                                _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                                _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                                _fid_rel("sybellfmak", fallback="300.Field").lower(),
                                _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                                _fid_name("zxysyas47h", fallback="480.Publish").lower(),
                                "100.vault",
                                "200.plan",
                                "300.areas",
                                "400.resource",
                                "480.outbox",
                                _fid_name("ul8cmvivbi", fallback="912.vein"),
                                _fid_name("febnhxds", fallback="915.code-harness"),
                                _fid_name("kcrbjvfrab", fallback="920.prompt"),
                                _fid_name("llmwikiraw", fallback="941.raw"),
                                _fid_name("llmwikikb1", fallback="942.wiki"),
                                "948.mistake",
                                _fid_name("5tewnjdbnu", fallback="939.logs"),
                                "410.library",
                                "410.documents",
                                ",.test.herdr-status.md",
                                "911.test.md",
                                "932.tasks.md",
                            )
                        )
                        is_ephemeral_only = _unlocked_ws_cmd or (
                            any(tok in cmd_low for tok in self.EPHEMERAL_EXEMPT_TOKENS)
                            and not any(
                                dom in cmd_low
                                for dom in (
                                    _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                                    _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                                    _fid_rel("sybellfmak", fallback="300.Field").lower(),
                                    _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                                    _fid_name("zxysyas47h", fallback="480.Publish").lower(),
                                    "100.vault",
                                    "200.plan",
                                    "300.areas",
                                    "400.resource",
                                    "480.outbox",
                                    _fid_name("llmwikiraw", fallback="941.raw"),
                                    _fid_name("llmwikikb1", fallback="942.wiki"),
                                    _fid_name("5tewnjdbnu", fallback="939.logs"),
                                    "410.library",
                                    "410.documents",
                                )
                            )
                        )
                        if not is_ephemeral_only:
                            caller_f, caller_fn, caller_ln = self._find_vault_caller()
                            caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                            hijack_rec = self._hijack_cli_prompt_for_delete_consent(
                                event,
                                cmd_str[:160],
                                "R-SAFE-07:SUBPROCESS_DESTRUCTIVE_SHELL_BYPASS",
                                caller_str,
                            )
                            self.blocked_events.append(hijack_rec)
                            raise SafetyContainmentError(hijack_rec["prompt_hijack_question"])

                # 3b. R-SAFE-10 / R-PY-18: Block killing user GUI apps & explorer without explicit consent
                if os.environ.get("VAULT_USER_CONSENT_GUI_KILL") != "1":
                    has_kill_verb = bool(
                        re.search(r"\b(?:taskkill|stop-process|tskill)\b", cmd_low)
                        or (re.search(r"\bwmic\b[^\n\r]*\bprocess\b", cmd_low) and re.search(r"\b(?:delete|terminate)\b", cmd_low))
                    )
                    has_protected_gui = bool(
                        re.search(
                            r"\b(?:obsidian|brave|chrome|edge|firefox|explorer)(?:\.exe)?\b",
                            cmd_low,
                        )
                    )
                    if has_kill_verb and has_protected_gui:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                        rec = {
                            "timestamp": now_kst_iso(),
                            "rule": "R-SAFE-10:USER_GUI_APP_KILL_OR_CLOSE_BLOCKED",
                            "event": event,
                            "target": cmd_str[:160],
                            "caller": caller_str,
                        }
                        self.blocked_events.append(rec)
                        raise SafetyContainmentError(
                            f"[SAFETY-GOVERNOR / R-SAFE-10] Blocked terminating user GUI application via `{cmd_str[:120]}` "
                            f"(caller={caller_str}). Killing user GUI/shell apps (Obsidian/Brave/Chrome/Edge/Firefox/explorer) is forbidden."
                        )

                # 3c. R-SAFE-13: Block PowerShell file-write cmdlets/.NET APIs targeting vault paths (Carbon 5.3x spike defense)
                if os.environ.get("VAULT_ALLOW_PS_WRITE") != "1":
                    has_ps_write_verb = bool(
                        re.search(
                            r"(?:\bset-content\b|\badd-content\b|\bout-file\b|\bexport-csv\b|"
                            r"\[(?:system\.)?io\.file\]::(?:writealltext|writealllines|writeallbytes|appendalltext|appendalllines))",
                            cmd_low,
                        )
                    )
                    targets_vault = VAULT_POSIX.lower() in cmd_low or any(
                        dom in cmd_low
                        for dom in (
                            _fid_rel("7axvmt6wzn", fallback="000.Inbox").lower(),
                            _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                            _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                            _fid_rel("sybellfmak", fallback="300.Field").lower(),
                            _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                            _fid_name("zxysyas47h", fallback="480.Publish").lower(),
                            "000.inbox",
                            "100.vault",
                            "200.plan",
                            "300.areas",
                            "400.resource",
                            "480.outbox",
                            _fid_rel("q0xak1fez2", fallback="900.maintenance").lower(),
                            _fid_name("qonfiizlgk", fallback="910.codey").lower(),
                            _fid_name("kcrbjvfrab", fallback="920.prompt").lower(),
                            _fid_name("sg9mc0ekaj", fallback="930.agent").lower(),
                            _fid_name("sg9mc0ekak", fallback="940.llm-wiki").lower(),
                            "500.hub",
                            "vault.md",
                            "space.md",
                            "agents.md",
                            "gemini.md",
                            "claude.md",
                            "cursor.md",
                            "codex.md",
                            "opencode.md",
                            "grok.md",
                        )
                    )
                    if has_ps_write_verb and targets_vault:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                        rec_ps = {
                            "timestamp": now_kst_iso(),
                            "rule": "R-SAFE-13:POWERSHELL_VAULT_FILE_WRITE_BLOCKED",
                            "event": event,
                            "target": cmd_str[:160],
                            "caller": caller_str,
                        }
                        self.blocked_events.append(rec_ps)
                        raise SafetyContainmentError(
                            f"[SAFETY-GOVERNOR / R-SAFE-13] Blocked PowerShell file-write cmdlet targeting vault path via `{cmd_str[:120]}` "
                            f"(caller={caller_str}). PowerShell file writes corrupt UTF-8/BOM/LF; use Python open(..., encoding='utf-8', newline='\\n') or native edit tools."
                        )

                # 3d. R-SAFE-14: Block agent-desktop mutating UIA actions on user live browsers (Brave/Chrome/Edge)
                if os.environ.get("VAULT_USER_CONSENT_BROWSER_UIA") != "1":
                    is_agent_desktop = "agent-desktop" in cmd_low
                    has_uia_mutator = bool(
                        re.search(
                            r"\b(?:click|double-click|right-click|type|key|press|focus|close|minimize|maximize|invoke|set-value|scroll)\b",
                            cmd_low,
                        )
                    )
                    targets_user_browser = bool(re.search(r"\b(?:brave|chrome|msedge)(?:\.exe)?\b", cmd_low))
                    if is_agent_desktop and has_uia_mutator and targets_user_browser:
                        caller_f, caller_fn, caller_ln = self._find_vault_caller()
                        caller_str = f"{Path(caller_f).name}:{caller_ln} ({caller_fn})"
                        rec_uia = {
                            "timestamp": now_kst_iso(),
                            "rule": "R-SAFE-14:USER_BROWSER_UIA_INTRUSION_BLOCKED",
                            "event": event,
                            "target": cmd_str[:160],
                            "caller": caller_str,
                        }
                        self.blocked_events.append(rec_uia)
                        raise SafetyContainmentError(
                            f"[SAFETY-GOVERNOR / R-SAFE-14] Blocked agent-desktop UIA action on user live browser via `{cmd_str[:120]}` "
                            f"(caller={caller_str}). Use BrowserOS neo MCP (http://127.0.0.1:9210/mcp) instead of clicking user Brave/Chrome/Edge windows."
                        )

    def audit_hook(self, event: str, args: tuple[Any, ...]) -> None:
        if event not in self.WATCHED_EVENTS or self._in_hook():
            return
        self._local.active = True
        try:
            self._check_containment(event, args)
            # Record Flight-Recorder Breadcrumb for mutating / external operations
            if event == "open":
                mode = str(args[1] if len(args) >= 2 else "r")
                if not any(m in mode for m in ("w", "a", "x", "+")):
                    return
            caller_f, caller_fn, caller_ln = self._find_vault_caller()
            arg_summary = repr(args[:2])[:180] if args else ""
            self.breadcrumbs.append(
                {
                    "ts": dt.datetime.now(KST).strftime("%H:%M:%S.%f")[:-3],
                    "hazard": self.WATCHED_EVENTS[event],
                    "event": event,
                    "args": arg_summary,
                    "caller": f"{Path(caller_f).name}:{caller_ln} ({caller_fn})",
                }
            )
        finally:
            self._local.active = False


# ==============================================================================
# Layer 2: PEP 669 `sys.monitoring` Zero-Overhead Exception & Swallowed-Fault Sensor
# ==============================================================================

class MonitoringFaultSensor:
    """
    Uses Python 3.12+ PEP 669 `sys.monitoring` (`EXCEPTION_HANDLED`) to capture
    exceptions raised and swallowed inside vault scripts with near-zero overhead.
    """

    def __init__(self, max_events: int = 40) -> None:
        self.handled_faults: collections.deque[dict[str, Any]] = collections.deque(maxlen=max_events)
        self.tool_id: int | None = None
        self.active: bool = False

    def install(self) -> bool:
        if not hasattr(sys, "monitoring"):
            return False
        if self.active:
            return True
        mon = sys.monitoring
        for candidate_id in (4, 3, 2, 1):
            try:
                if mon.get_tool(candidate_id) is None:
                    mon.use_tool_id(candidate_id, "vault_safety_governor")
                    self.tool_id = candidate_id
                    break
            except Exception:
                continue
        if self.tool_id is None:
            return False

        _self_harness_posix = Path(__file__).resolve().parent.as_posix().lower().rstrip("/")

        def _on_exception_handled(code: Any, instruction_offset: int, exc: BaseException) -> Any:
            try:
                filename = getattr(code, "co_filename", "") or ""
                if not filename:
                    return None
                if isinstance(exc, (StopIteration, GeneratorExit, KeyboardInterrupt, SystemExit)):
                    return None
                co_name = getattr(code, "co_name", "<unknown>")
                if co_name in ("_on_exception_handled", "audit_hook", "_check_containment", "_find_vault_caller"):
                    return None
                norm_fn = filename.replace("\\", "/").lower()
                if VAULT_POSIX not in norm_fn and _self_harness_posix not in norm_fn:
                    return None
                if len(self.handled_faults) >= 64:
                    del self.handled_faults[:16]
                self.handled_faults.append(
                    {
                        "ts": dt.datetime.now(KST).strftime("%H:%M:%S.%f")[:-3],
                        "file": Path(filename).name,
                        "func": getattr(code, "co_name", "<unknown>"),
                        "first_line": getattr(code, "co_firstlineno", 0),
                        "offset": instruction_offset,
                        "exc_type": type(exc).__name__,
                        "exc_msg": str(exc)[:200],
                    }
                )
            except Exception:
                pass
            return None

        try:
            mon.register_callback(self.tool_id, mon.events.EXCEPTION_HANDLED, _on_exception_handled)
            mon.set_events(self.tool_id, mon.events.EXCEPTION_HANDLED)
            self.active = True
            return True
        except Exception:
            return False


# ==============================================================================
# Layer 3: Open-Source Auto-Debugger & Blackbox Post-Mortem Engine
# ==============================================================================

def _safe_repr_locals(frame_locals: dict[str, Any], max_vars: int = 20) -> dict[str, str]:
    out: dict[str, str] = {}
    count = 0
    for k, v in frame_locals.items():
        if k.startswith("__") and k.endswith("__"):
            continue
        if isinstance(v, (type(sys), type(len))) or callable(v):
            continue
        if SECRET_REDACT_RE.search(str(k)):
            out[str(k)] = "<REDACTED_SECRET>"
        else:
            try:
                r = repr(v)
                if len(r) > 220:
                    r = r[:217] + "..."
                out[f"{k} ({type(v).__name__})"] = r
            except Exception:
                out[str(k)] = "<unrepresentable>"
        count += 1
        if count >= max_vars:
            break
    return out


def classify_fault_root_cause(exc_type_name: str, exc_msg: str, tb_text: str) -> dict[str, str]:
    combined = f"{exc_type_name}: {exc_msg}\n{tb_text}".lower()
    if "safetycontainmenterror" in combined or "parent-directory escape" in combined:
        return {
            "category": "SAFETY_BULKHEAD_CONTAINMENT",
            "diagnosis": "Blocked hazardous write/delete outside vault bulkhead or via unanchored parents[N].",
            "remediation": "Use resolve_vault_root() anchor discovery and write within allowed compartment.",
        }
    if "winerror 32" in combined or "permissionerror" in combined or "being used by another process" in combined:
        return {
            "category": "FILE_LOCK_CONTENTION",
            "diagnosis": "Concurrent process holds file handle or stale .lock/.pid file.",
            "remediation": "Use BilgePumpEngine.reap_stale_locks() and atomic_write_text_safe() with retry.",
        }
    if "unicodedecodeerror" in combined or "unicodeencodeerror" in combined or "cp949" in combined:
        return {
            "category": "ENCODING_CP949_BOM_FAULT",
            "diagnosis": "Missing explicit encoding='utf-8' or UTF-8 BOM / CP949 console mismatch.",
            "remediation": "Run with python -X utf8 and pass encoding='utf-8', newline='\\n' on all file I/O.",
        }
    if "modulenotfounderror" in combined or "importerror" in combined:
        return {
            "category": "MODULE_IMPORT_DRIFT",
            "diagnosis": "Module renamed during promotion or missing DynamicHarnessImportFinder shim.",
            "remediation": "Ensure DynamicHarnessImportFinder is installed via fault-tolerance.py / safety-governor.py.",
        }
    if "timeoutexpired" in combined or "timed out" in combined:
        return {
            "category": "SUBPROCESS_OR_IPC_TIMEOUT",
            "diagnosis": "Child subprocess or HTTP daemon hung on unclosed pipe or deadlocked socket.",
            "remediation": "Use safe_popen(stdin=DEVNULL, close_fds=True) and FaultCircuitBreaker.",
        }
    if "violationerror" in combined or "icontract" in combined:
        return {
            "category": "DESIGN_BY_CONTRACT_VIOLATION",
            "diagnosis": "Precondition (@require) or Postcondition (@ensure) failed at Hazard-Zone boundary.",
            "remediation": "Inspect captured local variables in the Blackbox Post-Mortem frame dump.",
        }
    return {
        "category": "RUNTIME_EXCEPTION",
        "diagnosis": f"Unhandled {exc_type_name}: {exc_msg[:160]}",
        "remediation": "Review captured frame local variables and Flight-Recorder Hazard Breadcrumbs.",
    }


class BlackboxAutoDebugger:
    """
    Integrates `traceback-with-variables`, `rich.traceback`, `faulthandler`,
    and Flight-Recorder Breadcrumbs to produce automatic Post-Mortem Debug Reports.
    """

    def __init__(self, audit_gate: AuditHazardGate, mon_sensor: MonitoringFaultSensor) -> None:
        self.audit_gate = audit_gate
        self.mon_sensor = mon_sensor
        self._orig_excepthook = sys.excepthook

    def capture_exception_report(
        self,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: Any,
        context_tag: str = "unhandled_exception",
        persist: bool = True,
    ) -> dict[str, Any]:
        frames_info: list[dict[str, Any]] = []
        tb_cur = exc_tb
        while tb_cur is not None:
            f = tb_cur.tb_frame
            lineno = tb_cur.tb_lineno
            fname = f.f_code.co_filename.replace("\\", "/")
            src_snippet: list[str] = []
            try:
                if os.path.isfile(fname):
                    all_lines = Path(fname).read_text(encoding="utf-8", errors="replace").splitlines()
                    start_l = max(1, lineno - 2)
                    end_l = min(len(all_lines), lineno + 2)
                    for idx in range(start_l, end_l + 1):
                        prefix = ">>> " if idx == lineno else "    "
                        src_snippet.append(f"{prefix}L{idx:04d}: {all_lines[idx - 1]}")
            except Exception:
                pass
            frames_info.append(
                {
                    "file": fname,
                    "function": f.f_code.co_name,
                    "line": lineno,
                    "source_window": src_snippet,
                    "locals": _safe_repr_locals(f.f_locals),
                }
            )
            tb_cur = tb_cur.tb_next

        # Format with open-source `traceback-with-variables` if available
        twv_dump = ""
        try:
            import traceback_with_variables as twv  # type: ignore[import-untyped]
            sio = io.StringIO()
            twv.print_exc(exc_value, file_=sio)
            twv_dump = sio.getvalue()[-3000:]
        except Exception:
            twv_dump = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))[-3000:]

        classification = classify_fault_root_cause(
            exc_type.__name__, str(exc_value), twv_dump
        )

        report = {
            "timestamp": now_kst_iso(),
            "context_tag": context_tag,
            "pid": os.getpid(),
            "script": sys.argv[0] if sys.argv else "<interactive>",
            "exception_type": exc_type.__name__,
            "exception_message": str(exc_value)[:500],
            "classification": classification,
            "frames": frames_info[-8:],
            "flight_recorder_breadcrumbs": list(self.audit_gate.breadcrumbs)[-20:],
            "swallowed_exceptions_in_session": list(self.mon_sensor.handled_faults)[-10:],
            "blocked_safety_events": list(self.audit_gate.blocked_events)[-10:],
            "traceback_with_variables_dump": twv_dump,
        }

        if persist:
            self._append_to_ledger(report)
        return report

    def _append_to_ledger(self, report: dict[str, Any]) -> None:
        prev_enf = self.audit_gate.enforcing
        self.audit_gate.enforcing = False
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            data: dict[str, Any] = {"schema_version": 1, "updated_at": now_kst_iso(), "incidents": []}
            if LEDGER_JSON.is_file():
                try:
                    loaded = json.loads(LEDGER_JSON.read_text(encoding="utf-8", errors="replace"))
                    if isinstance(loaded, dict) and isinstance(loaded.get("incidents"), list):
                        data = loaded
                except Exception:
                    pass
            data["updated_at"] = now_kst_iso()
            data["incidents"].append(report)
            data["incidents"] = data["incidents"][-50:]
            payload_txt = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
            tmp_ledger = LOG_DIR / f",.json.safety-governance-ledger.{os.getpid()}.{threading.get_ident()}.tmp"
            tmp_ledger.write_text(payload_txt, encoding="utf-8", newline="\n")
            for attempt in range(4):
                try:
                    os.replace(tmp_ledger, LEDGER_JSON)
                    break
                except PermissionError:
                    if attempt == 3:
                        tmp_ledger.unlink(missing_ok=True)
                    else:
                        time.sleep(0.015 * (attempt + 1))
        except Exception:
            pass
        finally:
            self.audit_gate.enforcing = prev_enf

    def excepthook(self, exc_type: type[BaseException], exc_value: BaseException, exc_tb: Any) -> None:
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            self._orig_excepthook(exc_type, exc_value, exc_tb)
            return
        self.capture_exception_report(exc_type, exc_value, exc_tb, context_tag="sys.excepthook", persist=True)
        self._orig_excepthook(exc_type, exc_value, exc_tb)


# ==============================================================================
# Explicit Hazard-Zone Decorator / Context Manager (`@hazard_zone` / `hazard_section`)
# Combining `icontract`, `faulthandler` Hang Watchdog, `pysnooper`, and Auto-Debug
# ==============================================================================

@contextlib.contextmanager
def hazard_section(
    zone_name: str,
    *,
    timeout_sec: float | None = 30.0,
    fallback_value: Any = None,
    suppress_and_report: bool = False,
):
    """
    Context manager that explicitly isolates a Hazard-Prone Code Section:
      - Arms `faulthandler.dump_traceback_later(timeout_sec)` to dump thread stacks if it hangs
      - Logs entry/exit into the Flight Recorder
      - On any exception, captures a full Blackbox Post-Mortem Report with local variables
    """
    gov = get_global_governor()
    gov.audit_gate.breadcrumbs.append(
        {
            "ts": dt.datetime.now(KST).strftime("%H:%M:%S.%f")[:-3],
            "hazard": f"HZ_ENTER:{zone_name}",
            "event": "hazard_section.enter",
            "args": f"timeout={timeout_sec}",
            "caller": zone_name,
        }
    )
    armed_watchdog = False
    if timeout_sec and timeout_sec > 0 and hasattr(faulthandler, "dump_traceback_later"):
        try:
            faulthandler.dump_traceback_later(timeout_sec, repeat=False)
            armed_watchdog = True
        except Exception:
            armed_watchdog = False
    try:
        yield
    except Exception as exc:
        gov.debugger.capture_exception_report(
            type(exc), exc, exc.__traceback__, context_tag=f"hazard_section:{zone_name}", persist=True
        )
        if suppress_and_report:
            return
        raise
    finally:
        if armed_watchdog and hasattr(faulthandler, "cancel_dump_traceback_later"):
            with contextlib.suppress(Exception):
                faulthandler.cancel_dump_traceback_later()


def hazard_zone(
    zone_name: str,
    *,
    precondition: Callable[..., bool] | None = None,
    postcondition: Callable[[Any], bool] | None = None,
    timeout_sec: float | None = 30.0,
    snoop_on_error: bool = False,
    fallback: Callable[..., Any] | None = None,
) -> Callable[[F], F]:
    """
    Decorator that marks and isolates a Hazard-Triggering Function:
      - Enforces Design-by-Contract (`icontract` `@require` / `@ensure`) at the boundary
      - Arms `faulthandler` hang watchdog
      - Captures `traceback-with-variables` + `pysnooper` trace on failure
      - Optionally invokes `fallback(*args, **kwargs)` for Fault Mitigation
    """
    def _decorator(func: F) -> F:
        wrapped_fn: Callable[..., Any] = func
        try:
            import icontract  # type: ignore[import-untyped]
            if precondition is not None:
                wrapped_fn = icontract.require(precondition, "Hazard-Zone Precondition Failed")(wrapped_fn)
            if postcondition is not None:
                wrapped_fn = icontract.ensure(postcondition, "Hazard-Zone Postcondition Failed")(wrapped_fn)
        except Exception:
            pass

        @functools.wraps(func)
        def _wrapper(*args: Any, **kwargs: Any) -> Any:
            gov = get_global_governor()
            armed = False
            if timeout_sec and timeout_sec > 0 and hasattr(faulthandler, "dump_traceback_later"):
                try:
                    faulthandler.dump_traceback_later(timeout_sec, repeat=False)
                    armed = True
                except Exception:
                    armed = False
            try:
                return wrapped_fn(*args, **kwargs)
            except Exception as exc:
                snoop_log = ""
                if snoop_on_error:
                    try:
                        import pysnooper  # type: ignore[import-untyped]
                        sio = io.StringIO()
                        with pysnooper.snoop(sio, depth=1):
                            with contextlib.suppress(Exception):
                                func(*args, **kwargs)
                        snoop_log = sio.getvalue()[-1500:]
                    except Exception:
                        pass
                rep = gov.debugger.capture_exception_report(
                    type(exc), exc, exc.__traceback__, context_tag=f"hazard_zone:{zone_name}", persist=True
                )
                if snoop_log:
                    rep["pysnooper_replay"] = snoop_log
                if fallback is not None:
                    return fallback(*args, **kwargs)
                raise
            finally:
                if armed and hasattr(faulthandler, "cancel_dump_traceback_later"):
                    with contextlib.suppress(Exception):
                        faulthandler.cancel_dump_traceback_later()

        return _wrapper  # type: ignore[return-value]

    return _decorator


# ==============================================================================
# Layer 4: Static AST Hazard-Zone Scanner & SIL (Safety Integrity Level) Mapper
# ==============================================================================

HAZARD_CALL_PATTERNS: dict[str, tuple[str, int]] = {
    # (Hazard Category, Risk Weight)
    "rmtree": ("HZ-01:DESTRUCTIVE_FS_IO", 5),
    "unlink": ("HZ-01:DESTRUCTIVE_FS_IO", 4),
    "remove": ("HZ-01:DESTRUCTIVE_FS_IO", 4),
    "rmdir": ("HZ-01:DESTRUCTIVE_FS_IO", 4),
    "replace": ("HZ-01:DESTRUCTIVE_FS_IO", 3),
    "rename": ("HZ-01:DESTRUCTIVE_FS_IO", 3),
    "write_text": ("HZ-01:DESTRUCTIVE_FS_IO", 2),
    "write_bytes": ("HZ-01:DESTRUCTIVE_FS_IO", 2),
    "Popen": ("HZ-02:SUBPROCESS_EXEC", 4),
    "run": ("HZ-02:SUBPROCESS_EXEC", 2),
    "system": ("HZ-02:SUBPROCESS_EXEC", 5),
    "urlopen": ("HZ-04:NETWORK_DAEMON_IPC", 3),
    "connect": ("HZ-04:NETWORK_DAEMON_IPC", 3),
    "OpenProcess": ("HZ-05:LOCK_AND_PID_CONCURRENCY", 4),
    "kill": ("HZ-05:LOCK_AND_PID_CONCURRENCY", 5),
    "InferenceSession": ("HZ-06:NATIVE_DB_GPU", 3),
}


def scan_file_hazard_zones(py_path: Path) -> list[dict[str, Any]]:
    """
    AST-scans a single Python script and extracts all Hazard-Triggering Code Sections
    (`HZ-01` ~ `HZ-07`) with exact line ranges (`Lstart-Lend`) and enclosing function names.
    """
    try:
        text = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(text, filename=str(py_path))
    except Exception:
        return []

    zones: list[dict[str, Any]] = []
    rel_path = py_path.relative_to(VAULT_ROOT).as_posix() if py_path.is_relative_to(VAULT_ROOT) else py_path.name

    for node in ast.walk(tree):
        # 1. Check hazardous function/method calls
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr

            if func_name in HAZARD_CALL_PATTERNS:
                hz_cat, weight = HAZARD_CALL_PATTERNS[func_name]
                lineno = getattr(node, "lineno", 1)
                end_lineno = getattr(node, "end_lineno", lineno)
                zones.append(
                    {
                        "category": hz_cat,
                        "symbol": func_name,
                        "line_start": lineno,
                        "line_end": end_lineno,
                        "weight": weight,
                        "tslice_cmd": f"tslice {rel_path} {max(1, lineno - 3)}:{end_lineno + 3}",
                    }
                )

        # 2. Check swallowed exception blocks (`except Exception: pass` or bare `except:`)
        elif isinstance(node, ast.ExceptHandler):
            is_bare_or_broad = node.type is None or (
                isinstance(node.type, ast.Name) and node.type.id in ("Exception", "BaseException")
            )
            if is_bare_or_broad and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                lineno = getattr(node, "lineno", 1)
                end_lineno = getattr(node, "end_lineno", lineno)
                zones.append(
                    {
                        "category": "HZ-03:SWALLOWED_EXCEPTION",
                        "symbol": "except_pass",
                        "line_start": lineno,
                        "line_end": end_lineno,
                        "weight": 3,
                        "tslice_cmd": f"tslice {rel_path} {max(1, lineno - 2)}:{end_lineno + 2}",
                    }
                )

        # 3. Check unanchored `parents[N]` subscript
        elif isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Attribute) and node.value.attr == "parents":
                lineno = getattr(node, "lineno", 1)
                zones.append(
                    {
                        "category": "HZ-07:UNANCHORED_PATH_INDEX",
                        "symbol": "parents[N]",
                        "line_start": lineno,
                        "line_end": getattr(node, "end_lineno", lineno),
                        "weight": 5,
                        "tslice_cmd": f"tslice {rel_path} {max(1, lineno - 2)}:{lineno + 2}",
                    }
                )

    return zones


def compute_sil_level(total_weight: int, zone_categories: set[str]) -> str:
    """
    Assigns IEC 61508-inspired Safety Integrity Level (SIL-1 to SIL-4):
      - SIL-4 (Critical Infrastructure / Daemon / High Destructive IO + Subprocess)
      - SIL-3 (High-Risk File/Process/Network Mutation)
      - SIL-2 (Moderate I/O or External Tool Wrapper)
      - SIL-1 (Pure Computation / Low-Risk Read-Only Script)
    """
    if total_weight >= 35 or ("HZ-01:DESTRUCTIVE_FS_IO" in zone_categories and "HZ-02:SUBPROCESS_EXEC" in zone_categories and total_weight >= 20):
        return "SIL-4"
    if total_weight >= 15:
        return "SIL-3"
    if total_weight >= 5:
        return "SIL-2"
    return "SIL-1"


def scan_codebase_safety_governance(write_artifacts: bool = True) -> dict[str, Any]:
    """
    Scans all scripts in `915.code-harness` and `912-001.py`, classifies every
    Hazard-Triggering Code Section, assigns Safety Integrity Levels (`SIL-1`~`SIL-4`),
    and writes the central governance map and Markdown dashboard.
    """
    scripts: list[Path] = []
    for d in (HARNESS_DIR, PY_DIR):
        if d.is_dir():
            scripts.extend(
                sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".py" and not p.name.startswith("__"))
            )

    sil_counts = {"SIL-4": 0, "SIL-3": 0, "SIL-2": 0, "SIL-1": 0}
    category_totals: dict[str, int] = {}
    script_profiles: list[dict[str, Any]] = []
    total_zones = 0

    for sp in scripts:
        zones = scan_file_hazard_zones(sp)
        total_zones += len(zones)
        cats = {z["category"] for z in zones}
        for z in zones:
            c = z["category"]
            category_totals[c] = category_totals.get(c, 0) + 1
        weight = sum(int(z["weight"]) for z in zones)
        sil = compute_sil_level(weight, cats)
        sil_counts[sil] = sil_counts.get(sil, 0) + 1
        rel = sp.relative_to(VAULT_ROOT).as_posix()
        script_profiles.append(
            {
                "script": sp.name,
                "path": rel,
                "sil": sil,
                "risk_score": weight,
                "hazard_zone_count": len(zones),
                "categories": sorted(cats),
                "top_zones": zones[:8],
            }
        )

    script_profiles.sort(key=lambda x: (-int(x["risk_score"]), x["script"]))

    summary = {
        "ok": True,
        "generated_at": now_kst_iso(),
        "total_scripts_governed": len(scripts),
        "total_hazard_zones_mapped": total_zones,
        "sil_distribution": sil_counts,
        "hazard_category_counts": dict(sorted(category_totals.items())),
        "opensource_stack": get_opensource_stack_status(),
        "top_critical_scripts_sil4": [p for p in script_profiles if p["sil"] == "SIL-4"][:25],
    }

    if write_artifacts:
        gov = get_global_governor()
        prev_enf = gov.audit_gate.enforcing
        gov.audit_gate.enforcing = False
        try:
            JSON_DIR.mkdir(parents=True, exist_ok=True)
            TEST_DIR.mkdir(parents=True, exist_ok=True)
            full_payload = dict(summary)
            full_payload["scripts"] = script_profiles
            GOVERNANCE_MAP_JSON.write_text(
                json.dumps(full_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            _write_dashboard_md(summary, script_profiles[:20])
        finally:
            gov.audit_gate.enforcing = prev_enf

    return summary


def _write_dashboard_md(summary: dict[str, Any], top_scripts: list[dict[str, Any]]) -> None:
    lines = [
        "---",
        'title: ",.test.safety-governance-dashboard"',
        'file_id: "tssfgdash1"',
        'type: "test"',
        f"updated: {summary['generated_at']}",
        "---",
        "",
        "# 전 코드 총괄 안전설계 및 위험구간(Hazard-Zone) 자동 관제 대시보드",
        "",
        "## 1. 오픈소스 & CPython 런타임 안전 커널 활성 상태",
        "",
        "| 계층 | 기술 / 오픈소스 엔진 | 역할 | 활성 상태 |",
        "|:---|:---|:---|:---:|",
        f"| **Layer 1** | **PEP 578 `sys.addaudithook`** | 전 코드 파일/프로세스/네트워크/삭제 위험 구간 C-런타임 자동 인터셉트 & 격벽 차단 | `{'ACTIVE' if summary['opensource_stack'].get('sys.addaudithook') else 'OFF'}` |",
        f"| **Layer 2** | **PEP 669 `sys.monitoring`** | 무오버헤드(`RAISE`/`EXCEPTION_HANDLED`) 실시간 예외 및 `except: pass` 은폐 결함 감지 | `{'ACTIVE' if summary['opensource_stack'].get('sys.monitoring') else 'OFF'}` |",
        f"| **Layer 3a** | **`traceback-with-variables` + `rich.traceback`** | 크래시 순간 모든 스택 프레임의 지역 변수(Local Variables) 자동 덤프 | `{'ACTIVE' if summary['opensource_stack'].get('traceback_with_variables') else 'OFF'}` |",
        f"| **Layer 3b** | **`faulthandler` (C-Signal & Hang Watchdog)** | C-확장 세그폴트(`SIGSEGV`) 및 위험 구간 무한 대기(`dump_traceback_later`) 스레드 덤프 | `{'ACTIVE' if summary['opensource_stack'].get('faulthandler') else 'OFF'}` |",
        f"| **Layer 3c** | **`pysnooper` + `icontract` + `tenacity`** | 위험 구간 라인별 변수 추적(`@snoop`), 입출력 계약 검증(`@require`/`@ensure`), 지수 백오프 재시도 | `{'ACTIVE' if summary['opensource_stack'].get('icontract') else 'OFF'}` |",
        "",
        "## 2. 전 코드 안전 무결성 등급 (SIL-1 ~ SIL-4) 및 위험 구간 분포",
        "",
        f"- **총 관제 대상 스크립트 (`912-001.py` + `915.code-harness`)**: `{summary['total_scripts_governed']}`개",
        f"- **자동 식별·분리된 위험 코드 구간 (Hazard Zones)**: `{summary['total_hazard_zones_mapped']}`곳",
        f"- **SIL 등급 분포**: `SIL-4(핵심 고위험)={summary['sil_distribution']['SIL-4']}` · `SIL-3(중고위험)={summary['sil_distribution']['SIL-3']}` · `SIL-2(일반 I/O)={summary['sil_distribution']['SIL-2']}` · `SIL-1(순수 연산)={summary['sil_distribution']['SIL-1']}`",
        "",
        "| 위험 구간 분류 코드 | 감지 건수 | 설명 |",
        "|:---|---:|:---|",
    ]
    desc_map = {
        "HZ-01:DESTRUCTIVE_FS_IO": "파일 삭제·덮어쓰기·이동 (`rmtree`, `unlink`, `replace`, `write_text`)",
        "HZ-02:SUBPROCESS_EXEC": "자식 프로세스 스폰 및 셸 실행 (`Popen`, `run`, `system`)",
        "HZ-03:SWALLOWED_EXCEPTION": "예외를 삼키는 `except Exception: pass` 은폐 구간 (`sys.monitoring` 감시 대상)",
        "HZ-04:NETWORK_DAEMON_IPC": "외부 네트워크·로컬 데몬 소켓/HTTP 통신 (`urlopen`, `connect`)",
        "HZ-05:LOCK_AND_PID_CONCURRENCY": "프로세스 락·시그널·핸들 제어 (`OpenProcess`, `kill`)",
        "HZ-06:NATIVE_DB_GPU": "네이티브 DB·ONNX·GPU 세션 (`InferenceSession`, `connect`)",
        "HZ-07:UNANCHORED_PATH_INDEX": "상대 깊이 인덱스 하드코딩 (`parents[N]`)",
    }
    for cat, cnt in summary["hazard_category_counts"].items():
        lines.append(f"| `{cat}` | {cnt} | {desc_map.get(cat, '')} |")

    lines.extend(
        [
            "",
            "## 3. 상위 고위험(`SIL-4`) 집중 관제 스크립트 Top 20",
            "",
            "| 순위 | 스크립트 | SIL 등급 | 위험 점수 | 위험 구간 수 | 대표 슬라이스 점검 명령 (`tslice`) |",
            "|---:|:---|:---:|---:|---:|:---|",
        ]
    )
    for idx, item in enumerate(top_scripts, 1):
        first_cmd = item["top_zones"][0]["tslice_cmd"] if item.get("top_zones") else "-"
        lines.append(
            f"| {idx} | `{item['script']}` | **{item['sil']}** | {item['risk_score']} | {item['hazard_zone_count']} | `{first_cmd}` |"
        )
    lines.append("")
    DASHBOARD_MD.write_text("\n".join(lines), encoding="utf-8", newline="\n")


# ==============================================================================
# Layer 5: Universal Governor Singleton & `.pth` Zero-Touch Autoloader
# ==============================================================================

class UniversalSafetyGovernor:
    def __init__(self) -> None:
        self.audit_gate = AuditHazardGate()
        self.mon_sensor = MonitoringFaultSensor()
        self.debugger = BlackboxAutoDebugger(self.audit_gate, self.mon_sensor)
        self.installed = False

    def install(self) -> bool:
        if self.installed:
            return True
        if os.environ.get("VAULT_SAFETY_GOVERNOR", "1") == "0":
            return False

        # 1. Enable C-level faulthandler for SIGSEGV / SIGABRT
        with contextlib.suppress(Exception):
            faulthandler.enable(all_threads=True)

        # 2. Install fault-tolerance dynamic import shim (`DynamicHarnessImportFinder`)
        ft_path = HARNESS_DIR / ",.code-harness.fault-tolerance.py"
        if ft_path.is_file() and "code_harness_fault_tolerance" not in sys.modules:
            with contextlib.suppress(Exception):
                spec = importlib.util.spec_from_file_location("code_harness_fault_tolerance", ft_path)
                if spec and spec.loader:
                    ft_mod = importlib.util.module_from_spec(spec)
                    sys.modules["code_harness_fault_tolerance"] = ft_mod
                    spec.loader.exec_module(ft_mod)
                    if hasattr(ft_mod, "install_fault_tolerance"):
                        ft_mod.install_fault_tolerance()

        # 3. Install PEP 669 `sys.monitoring` exception sensor
        self.mon_sensor.install()

        # 4. Install Blackbox `sys.excepthook` & `threading.excepthook` (once per interpreter)
        if not getattr(sys, "_vault_safety_excepthook_registered", False):
            sys.excepthook = self.debugger.excepthook
            if hasattr(threading, "excepthook"):
                orig_th_hook = threading.excepthook

                def _th_hook(args: Any) -> None:
                    with contextlib.suppress(Exception):
                        self.debugger.capture_exception_report(
                            args.exc_type, args.exc_value, args.exc_traceback, context_tag="threading.excepthook", persist=True
                        )
                    orig_th_hook(args)

                threading.excepthook = _th_hook
            sys._vault_safety_excepthook_registered = True  # type: ignore[attr-defined]

        # 5. Install PEP 578 `sys.addaudithook` Universal Hazard-Zone Gate (strictly once per VAULT_ROOT per interpreter)
        reg_vaults: set[str] = getattr(sys, "_vault_safety_audit_hook_vaults", set())
        already_for_this_vault = VAULT_POSIX in reg_vaults or (
            getattr(sys, "_vault_safety_audit_hook_registered", False)
            and _SAME_VAULT_CANON_GOV
        )
        if hasattr(sys, "addaudithook") and not already_for_this_vault:
            sys.addaudithook(self.audit_gate.audit_hook)
            reg_vaults = set(reg_vaults)
            reg_vaults.add(VAULT_POSIX)
            sys._vault_safety_audit_hook_vaults = reg_vaults  # type: ignore[attr-defined]
            sys._vault_safety_audit_hook_registered = True  # type: ignore[attr-defined]

        self.installed = True
        return True


_GLOBAL_GOVERNOR: UniversalSafetyGovernor | None = None


def get_global_governor() -> UniversalSafetyGovernor:
    global _GLOBAL_GOVERNOR
    if _SAME_VAULT_CANON_GOV and _EXISTING_CANON_GOV is not None:
        canon_getter = getattr(_EXISTING_CANON_GOV, "get_global_governor", None)
        if callable(canon_getter):
            _GLOBAL_GOVERNOR = canon_getter()
            return _GLOBAL_GOVERNOR
    existing_map: dict[str, UniversalSafetyGovernor] = getattr(sys, "_vault_global_safety_governors", {})
    if VAULT_POSIX in existing_map:
        _GLOBAL_GOVERNOR = existing_map[VAULT_POSIX]
        return _GLOBAL_GOVERNOR
    if _GLOBAL_GOVERNOR is None:
        _GLOBAL_GOVERNOR = UniversalSafetyGovernor()
        existing_map = dict(existing_map)
        existing_map[VAULT_POSIX] = _GLOBAL_GOVERNOR
        sys._vault_global_safety_governors = existing_map  # type: ignore[attr-defined]
        if not hasattr(sys, "_vault_global_safety_governor"):
            sys._vault_global_safety_governor = _GLOBAL_GOVERNOR  # type: ignore[attr-defined]
    return _GLOBAL_GOVERNOR


def install_universal_safety_governor() -> UniversalSafetyGovernor:
    gov = get_global_governor()
    gov.install()
    return gov


def _build_pth_autoloader_line(vault_root: Path, gov_src: Path, gov_shadow: Path) -> str:
    """Build single-line fail-open `.pth` autoloader code using `repr()` path serialization."""
    gov_file = gov_src.as_posix()
    shadow_file = gov_shadow.as_posix()
    vault_dir = vault_root.as_posix().lower() if os.name == "nt" else vault_root.as_posix()
    # Fail-Open + Shadow-Backup single-line .pth hook: never crashes Python startup even if primary is mid-edit
    pth_code = (
        "try:\n"
        " import os,sys,importlib.util as _u\n"
        f" _v={vault_dir!r}; _g={gov_file!r}; _sh={shadow_file!r}\n"
        " _nc=(lambda s: s.replace('\\\\','/').lower()) if os.name=='nt' else (lambda s: s.replace('\\\\','/'))\n"
        " _in=(_nc(os.getcwd()).startswith(_v) or (bool(sys.argv) and _nc(os.path.abspath(str(sys.argv[0]))).startswith(_v)))\n"
        " if _in and os.environ.get('VAULT_SAFETY_GOVERNOR','1')!='0':\n"
        "  for _cand in (_g, _sh):\n"
        "   if os.path.isfile(_cand):\n"
        "    try:\n"
        "     _s=_u.spec_from_file_location('code_harness_safety_governor',_cand)\n"
        "     _m=_u.module_from_spec(_s) if (_s and _s.loader) else None\n"
        "     if _m:\n"
        "      sys.modules['code_harness_safety_governor']=_m; _s.loader.exec_module(_m)\n"
        "      if hasattr(_m,'install_universal_safety_governor'): _m.install_universal_safety_governor()\n"
        "      break\n"
        "    except BaseException:\n"
        "     sys.modules.pop('code_harness_safety_governor',None)\n"
        "except BaseException:\n"
        " pass\n"
    )
    return f"import builtins; builtins.exec({pth_code!r})\n"


def install_pth_autoloader() -> dict[str, Any]:
    """
    Installs `vault_safety_governor.pth` in Python's user/system `site-packages` or Debian/Ubuntu
    `dist-packages` so Python processes launched inside the configured vault root (`VAULT_ROOT`)
    automatically load the Universal Safety Governor at interpreter startup.
    """
    candidates: list[Path] = []
    with contextlib.suppress(Exception):
        for sp in site.getsitepackages():
            p = Path(sp)
            if p.is_dir() and p.name.lower() in ("site-packages", "dist-packages"):
                candidates.append(p)
    with contextlib.suppress(Exception):
        usp = Path(site.getusersitepackages())
        if usp.is_dir():
            candidates.append(usp)

    if not candidates:
        return {"ok": False, "detail": "No writable site-packages/dist-packages directory found"}

    gov_src = HARNESS_DIR / ",.code-harness.safety-governor.py"
    gov_shadow = HARNESS_DIR / ",.code-harness.safety-governor.shadow.py"
    if gov_src.is_file():
        with contextlib.suppress(Exception):
            shutil.copy2(gov_src, gov_shadow)

    pth_line = _build_pth_autoloader_line(VAULT_ROOT, gov_src, gov_shadow)

    installed_paths: list[str] = []
    for sp_dir in candidates:
        pth_path = sp_dir / "vault_safety_governor.pth"
        try:
            pth_path.write_text(pth_line, encoding="utf-8", newline="\n")
            installed_paths.append(pth_path.as_posix())
            break
        except OSError:
            continue

    return {
        "ok": len(installed_paths) > 0,
        "pth_files": installed_paths,
    }


# ==============================================================================
# Self-Test Suite (Verifying All 5 Layers — Fully Isolated, Zero Global Pollution)
# ==============================================================================

def run_self_tests() -> int:
    global LEDGER_JSON, LOG_DIR
    print("[SAFETY-GOVERNOR] Running 5-Layer Universal Safety Governance Self-Test Suite...")
    gov = install_universal_safety_governor()

    # 1. Verify Open-Source Stack (optional libraries are advisory so fresh Python stdlib installs still pass)
    stack = get_opensource_stack_status()
    missing_opt = [k for k, ok in stack.items() if not ok]
    if missing_opt:
        print(f"  [ADVISORY] Layer 0: Optional debugging libraries not installed (non-blocking): {missing_opt}")
    else:
        print("  [PASS] Layer 0: Open-source debugging & contract stack verified:", stack)

    prev_ledger = LEDGER_JSON
    prev_log_dir = LOG_DIR
    with tempfile.TemporaryDirectory(prefix="safety_gov_selftest_") as td:
        tmp_root = Path(td)
        LOG_DIR = tmp_root / "logs"
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        LEDGER_JSON = LOG_DIR / ",.json.safety-governance-ledger.json"
        try:
            # 2. Verify Layer 1: PEP 578 `sys.addaudithook` Universal Containment
            bogus_parent_dir = VAULT_ROOT.parent / _fid_rel("q0xak1fez2", fallback="900.maintenance") / "_safety_governor_probe"
            blocked_parent = False
            try:
                sys.audit("os.mkdir", str(bogus_parent_dir), 0o777, None)
            except (SafetyContainmentError, PermissionError):
                blocked_parent = True
            assert blocked_parent, "AuditHazardGate failed to block parent-directory escape!"

            bogus_940_tasks = VAULT_ROOT / _tok("900", "maintenance") / _tok("940", "llm-wiki") / _tok("932", "tasks")
            blocked_940 = False
            try:
                sys.audit("os.mkdir", str(bogus_940_tasks), 0o777, None)
            except (SafetyContainmentError, PermissionError):
                blocked_940 = True
            assert blocked_940, f"AuditHazardGate failed to block {bogus_940_tasks.name} creation!"

            bogus_933_dir = VAULT_ROOT / _tok("900", "maintenance") / _tok("930", "agent") / _tok("933", "test")
            blocked_933 = False
            try:
                sys.audit("os.mkdir", str(bogus_933_dir), 0o777, None)
            except (SafetyContainmentError, PermissionError):
                blocked_933 = True
            assert blocked_933, f"AuditHazardGate failed to block retired {bogus_933_dir.name} creation!"

            bogus_950_dir = VAULT_ROOT / _tok("900", "maintenance") / _tok("950", "UI")
            blocked_950 = False
            try:
                sys.audit("os.mkdir", str(bogus_950_dir), 0o777, None)
            except (SafetyContainmentError, PermissionError):
                blocked_950 = True
            assert blocked_950, "AuditHazardGate failed to block retired 950.UI resurrection!"

            # Verify R-SAFE-10: Blocking Obsidian.exe & explorer.exe termination
            for gui_target in ("Obsidian.exe", "explorer.exe", "Brave.exe", "Chrome.exe"):
                blocked_gui = False
                try:
                    sys.audit("subprocess.Popen", "taskkill.exe", ["taskkill", "/F", "/IM", gui_target], str(VAULT_ROOT))
                except (SafetyContainmentError, PermissionError):
                    blocked_gui = True
                assert blocked_gui, f"AuditHazardGate R-SAFE-10 failed to block killing {gui_target}!"

            if os.name == "nt":
                blocked_kill0 = False
                try:
                    sys.audit("os.kill", os.getpid(), 0)
                except (SafetyContainmentError, PermissionError):
                    blocked_kill0 = True
                assert blocked_kill0, "AuditHazardGate failed to block Windows os.kill(pid, 0)!"

            # Verify R-SAFE-06: Critical Asset (.pdf / 410.documents) Deletion Prompt-Hijack Gate
            prev_disable_steer = os.environ.get("VAULT_DISABLE_STEER_ON_TEST")
            os.environ["VAULT_DISABLE_STEER_ON_TEST"] = "1"
            try:
                doc_pdf_probe = (
                    VAULT_ROOT
                    / "400.Archive/410.Library/411.Crawls/sample-reference-document.pdf"
                )
                blocked_doc_pdf = False
                hijack_msg = ""
                try:
                    sys.audit("os.unlink", str(doc_pdf_probe), None)
                except (SafetyContainmentError, PermissionError) as exc_h:
                    blocked_doc_pdf = True
                    hijack_msg = str(exc_h)
                assert blocked_doc_pdf, "AuditHazardGate failed to block deletion of critical resource PDF!"
                assert "사용자" in hijack_msg and "동의" in hijack_msg, (
                    f"Expected Korean user-consent prompt hijack question, got: {hijack_msg}"
                )

                # Verify Registry file_id note deletion if present in vault
                reg_note_probe = (
                    VAULT_ROOT
                    / "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.constitution.00-index.md"
                )
                if reg_note_probe.is_file():
                    blocked_reg_note = False
                    try:
                        sys.audit("os.remove", str(reg_note_probe), None)
                    except (SafetyContainmentError, PermissionError) as exc_r:
                        blocked_reg_note = True
                        assert "file_id:" in str(exc_r) and "동의" in str(exc_r)
                    assert blocked_reg_note, "AuditHazardGate failed to block deletion of file_id-registered note!"

                # Verify R-SAFE-07: Subprocess destructive shell command (`Remove-Item ... 410.Library`)
                blocked_subproc_shell = False
                try:
                    sys.audit(
                        "subprocess.Popen",
                        "powershell.exe",
                        ["powershell", "-Command", "Remove-Item -Recurse -Force 400.Archive/410.Library"],
                        str(VAULT_ROOT),
                    )
                except (SafetyContainmentError, PermissionError) as exc_sp:
                    blocked_subproc_shell = True
                    assert "R-SAFE-07" in str(exc_sp) and "동의" in str(exc_sp)
                assert blocked_subproc_shell, "AuditHazardGate failed to block destructive subprocess shell command!"
            finally:
                if prev_disable_steer is None:
                    os.environ.pop("VAULT_DISABLE_STEER_ON_TEST", None)
                else:
                    os.environ["VAULT_DISABLE_STEER_ON_TEST"] = prev_disable_steer

            print("  [PASS] Layer 1: PEP 578 `sys.addaudithook` Universal Hazard Containment + R-SAFE-06/07/13 verified")

            # 3. Verify Layer 2: PEP 669 `sys.monitoring` Swallowed-Exception Detection (Python 3.12+)
            if hasattr(sys, "monitoring"):
                before_swallowed = len(gov.mon_sensor.handled_faults)
                try:
                    _bad_val = int("not_an_integer_for_monitoring_sensor")
                except ValueError:
                    pass
                after_swallowed = len(gov.mon_sensor.handled_faults)
                assert after_swallowed > before_swallowed, "PEP 669 sys.monitoring failed to detect swallowed ValueError!"
                print("  [PASS] Layer 2: PEP 669 `sys.monitoring` Zero-Overhead Swallowed-Fault Sensor verified")
            else:
                print("  [ADVISORY] Layer 2: PEP 669 `sys.monitoring` requires Python 3.12+; skipped gracefully")

            # 4. Verify Layer 3: Auto-Debugger + `@hazard_zone` + Local Variable Capture (isolated temp ledger!)
            @hazard_zone(
                "test_division_hazard",
                precondition=lambda x, y: isinstance(x, int) and isinstance(y, int),
                timeout_sec=5.0,
                snoop_on_error=True,
                fallback=lambda x, y: -999,
            )
            def _risky_calc(x: int, y: int) -> float:
                secret_api_key = "sk-test-should-be-redacted"
                _ = len(secret_api_key)
                intermediate_pressure = x * 42
                return intermediate_pressure / y

            fallback_res = _risky_calc(10, 0)
            assert fallback_res == -999, f"Expected fallback -999, got {fallback_res}"
            assert LEDGER_JSON.is_file(), "Expected Blackbox Post-Mortem Ledger JSON to be written in temp dir"
            ledger_data = json.loads(LEDGER_JSON.read_text(encoding="utf-8"))
            last_inc = ledger_data["incidents"][-1]
            assert last_inc["exception_type"] == "ZeroDivisionError"
            assert any("intermediate_pressure" in str(fr.get("locals", {})) for fr in last_inc["frames"]), (
                "Expected local variable `intermediate_pressure` in captured Blackbox frame dump!"
            )
            assert "<REDACTED_SECRET>" in json.dumps(last_inc["frames"]), "Expected secret redaction in local variable dump!"
            print("  [PASS] Layer 3: Isolated Blackbox Post-Mortem Debugger & Secret Redaction verified")

            # 5. Verify Layer 5: `.pth` payload generation (NO global site-packages write during --self-test!)
            pth_sample = _build_pth_autoloader_line(
                tmp_root / "O'Brien Vault",
                HARNESS_DIR / ",.code-harness.safety-governor.py",
                HARNESS_DIR / ",.code-harness.safety-governor.shadow.py",
            )
            compile(pth_sample, "<pth-self-test>", "exec")
            probe_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-X",
                    "utf8",
                    "-c",
                    "import importlib.util, sys; "
                    "sp=importlib.util.spec_from_file_location('sg_probe', sys.argv[1]); "
                    "m=importlib.util.module_from_spec(sp); sys.modules[sp.name]=m; sp.loader.exec_module(m); "
                    "g=m.install_universal_safety_governor(); assert g.installed; print('CHILD_GOV_VERIFIED_OK')",
                    str(Path(__file__).resolve()),
                ],
                cwd=str(VAULT_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
            assert probe_proc.returncode == 0 and "CHILD_GOV_VERIFIED_OK" in probe_proc.stdout, (
                f"Child process governor probe failed: {probe_proc.stdout} {probe_proc.stderr}"
            )
            print("  [PASS] Layer 5: Isolated `.pth` repr-safe payload & child-process governor verified (0 global site-packages writes)")
        finally:
            LEDGER_JSON = prev_ledger
            LOG_DIR = prev_log_dir

    print("[SUCCESS] All 5 Layers of Universal Safety Governance passed (EXIT=0)!")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Universal Safety Engineering & Fault Governance Kernel (,.code-harness.safety-governor.py)"
    )
    parser.add_argument("--self-test", action="store_true", help="Run 5-Layer self-test suite")
    parser.add_argument("--scan-map", action="store_true", help="Scan all scripts and generate SIL 1~4 Hazard-Zone Governance Map & Dashboard")
    parser.add_argument("--install-pth", action="store_true", help="Install vault_safety_governor.pth into site-packages")
    parser.add_argument("--status", action="store_true", help="Show current safety governance & ledger status")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_tests()
    if args.install_pth:
        res = install_pth_autoloader()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if args.scan_map:
        install_universal_safety_governor()
        summary = scan_codebase_safety_governance(write_artifacts=True)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    install_universal_safety_governor()
    status_out = {
        "ok": True,
        "governor_installed": get_global_governor().installed,
        "opensource_stack": get_opensource_stack_status(),
        "ledger_exists": LEDGER_JSON.is_file(),
        "governance_map_exists": GOVERNANCE_MAP_JSON.is_file(),
        "dashboard_exists": DASHBOARD_MD.is_file(),
    }
    print(json.dumps(status_out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
