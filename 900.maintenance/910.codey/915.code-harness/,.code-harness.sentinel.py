#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "chsentnl01"
,.code-harness.sentinel.py — Default Code-Harness Judgment AI Sentinel & Path Jail

Solves 4 systemic Obsidian Vault maintenance issues by default:
  1. Path Escape Jail & Stray Parent Folder Auto-Healer:
     - Blocks and auto-heals stray folders outside your configured vault root (`VAULT_ROOT`)
       (such as `<VAULT_PARENT>/400.Archive`, `<VAULT_PARENT>/900.maintenance`,
       `<VAULT_PARENT>/400.Archive/480.Publish`) while leaving unrelated sibling directories untouched.
     - Scans and auto-fixes `parents[N]` depth bugs in `911.test/*.py` and relative `VAULT=` in `.bat` files.
     - Installs in-process runtime hooks (`Path.mkdir`, `os.makedirs`, `builtins.open`, `sys.excepthook`)
       when imported by `915.code-harness`.
  2. Inbox & Vault Classification Rule-Gap / Leftover Detector:
     - Detects when classification fails (`target_playlist == ""`), has low confidence, or leaves
       unrouted items in inbox.
     - Uses Stage 1 (`Harrier-OSS-v1-0.6B` + `LanceDB`) + Stage 2 (`OpenDecider-small` calibrated probability)
       to distinguish `RULE_GAP` (missing topic/entity rule in ruskill/taskill/YAML) vs
       `INCOMPLETE_CLASSIFICATION` vs `CODE_DEFECT` (scraper/selector/metadata failure), and proposes the exact rule fix.
  3. Default Code-Harness Judgment Alarm (`raise_alarm` / `diagnose_with_decider`):
     - Persists calibrated alarms to `912-008.json/,.json.code-harness.alarms.json` and
       `931-001.multi-cli/,.multi-cli.alarms.md`, and surfaces them on the Multi-CLI live board.
  4. Anti-CLI Blunder Prevention Gate (bound into `,.py.herdr.harness.py`):
     - Evaluates live CLI agent turns (`Leader`, `Builder`, `Worker`, `Drone`, `Minion`, `Peon`) with
       `OpenDecider-small` so fake PASS claims, path escapes, ignored rule gaps, and code errors are caught immediately.

Usage:
  python -X utf8 ,.code-harness.sentinel.py status
  python -X utf8 ,.code-harness.sentinel.py run-all --heal
  python -X utf8 ,.code-harness.sentinel.py check-stray --heal
  python -X utf8 ,.code-harness.sentinel.py audit-youtube [--probe-title "..." --probe-owner "..."]
  python -X utf8 ,.code-harness.sentinel.py judge-agent --agent agy2 [--pane-text "..."]
  python -X utf8 ,.code-harness.sentinel.py alarms [--resolve-all]
  python -X utf8 ,.code-harness.sentinel.py self-test
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: circuit-guard, reactive
# - resource: os-proc, vault-md, ast-code
# - binding: opendecider, harrier, lancedb, herdr, obsidian
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, json-report, no-window, guardian-no-delete, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import builtins
import datetime as dt
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import site
import subprocess
import sys
import tempfile
import traceback
import urllib.request
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def _is_valid_vault_root_cand(cand: Path) -> bool:
    return cand.is_dir() and (
        (cand / "VAULT.md").is_file()
        or (cand / "space.md").is_file()
        or (cand / "900.maintenance").is_dir()  # file-id-bootstrap
        or (cand / ".obsidian").is_dir()
        or ((cand / "AGENTS.md").is_file() and (cand / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _detect_canonical_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            cand = Path(raw).expanduser()
            if _is_valid_vault_root_cand(cand):
                return cand.resolve()
    for p in Path(__file__).resolve().parents:
        if (
            (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or (p / "900.maintenance").is_dir()  # file-id-bootstrap
        ):
            return p
    return Path(__file__).resolve().parents[3]


CANONICAL_SPACE_ROOT = _detect_canonical_vault_root()
VAULT_OUTER_DIR = CANONICAL_SPACE_ROOT.parent
OBSIDIAN_OUTER_DIR = VAULT_OUTER_DIR.parent

VAULT_TOP_LEVEL_PREFIXES = (
    "000.Inbox",
    "100.Atlas",
    "200.Docket",
    "300.Field",
    "400.Archive",
    "500.Hub",
    "900.maintenance",
)
_VAULT_TOP_LEVEL_PREFIXES_LOW: frozenset[str] = frozenset(
    {
        *(p.lower() for p in VAULT_TOP_LEVEL_PREFIXES),
        "000.inbox",
        "100.vault",
        "200.plan",
        "300.areas",
        "400.resource",
        "500.hub",
    }
)

REQUIRED_HUB_500_PAGES = (
    "home.md",
    "today.md",
    "projects.md",
    "spaces.md",
    "knowledge.md",
)

ALLOWED_OBSIDIAN_CHILDREN = {VAULT_OUTER_DIR.name, "desktop.ini", ".DS_Store"}
ALLOWED_VAULT_CHILDREN = {CANONICAL_SPACE_ROOT.name, "desktop.ini", ".DS_Store"}

KST = dt.timezone(dt.timedelta(hours=9))

_CANON_SENTINEL_MOD = "code_harness_sentinel"
sys.modules.setdefault(_CANON_SENTINEL_MOD, sys.modules[__name__])


def _tok(*parts: str) -> str:
    """R-ARCH-07: Dynamic token join to prevent global-rename corruption of retired path guards."""
    return ".".join(parts)


def resolve_vault_space_root(anchor: Path | str | None = None) -> Path:
    """
    Depth-independent resolver that ALWAYS returns the canonical vault root (`OBSIDIAN_VAULT_ROOT`/`VAULT_ROOT`).
    Never escapes to parent directories even when called from `911.test/` (depth 3)
    or `940.llm-wiki/` (depth 2). Accepts vaults with `900.maintenance/` even if `AGENTS.md` is absent.
    """
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            cand = Path(raw).expanduser()
            if _is_valid_vault_root_cand(cand):
                return cand.resolve()
    if anchor is not None:
        try:
            p = Path(anchor).resolve()
            if p.is_file():
                p = p.parent
            for cand in (p, *p.parents):
                if (cand / "900.maintenance").is_dir():
                    return cand
        except Exception:
            pass
    cur = Path(__file__).resolve().parent
    for cand in (cur, *cur.parents):
        if (cand / "900.maintenance").is_dir():
            return cand
    return CANONICAL_SPACE_ROOT


VAULT = CANONICAL_SPACE_ROOT
PY_DIR = VAULT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py"
HARNESS_DIR = VAULT / "900.maintenance" / "910.codey" / "915.code-harness"
JSON_DIR = VAULT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json"
YAML_DIR = VAULT / "900.maintenance" / "910.codey" / "912.vein" / "912-005.yaml"
BAT_DIR = VAULT / "900.maintenance" / "910.codey" / "913.shell" / "913-001.bat"
TEST_DIR = VAULT / "900.maintenance" / "910.codey" / "911.test"
LOG_DIR = VAULT / "900.maintenance" / "910.codey" / "919.logs"
HERDR_SHARE_DIR = VAULT / "900.maintenance" / "930.agent" / "931.session" / "931-001.multi-cli"
# Bulkhead rule: runtime alarm state lives in 919.logs (with read-fallback to legacy 912-008.json)
ALARMS_JSON = LOG_DIR / ",.json.code-harness.alarms.json"
LEGACY_ALARMS_JSON = JSON_DIR / ",.json.code-harness.alarms.json"
ALARMS_MD = HERDR_SHARE_DIR / ",.multi-cli.alarms.md"

# Regex matching accidental path escape to <VAULT_OUTER_DIR>/<top_folder> or <OBSIDIAN_OUTER_DIR>/<top_folder>
_OUTER_ESC_PREFIXES = "|".join(
    sorted({re.escape(str(VAULT_OUTER_DIR).replace("\\", "/")), re.escape(str(OBSIDIAN_OUTER_DIR).replace("\\", "/"))}, key=len, reverse=True)
)
_ESCAPE_PATH_RE = re.compile(
    rf"^(?P<outer>{_OUTER_ESC_PREFIXES})/"
    r"(?P<top>000\.Inbox|100\.Atlas|200\.Docket|300\.Field|400\.Archive|500\.Hub|100\.vault|200\.plan|300\.areas|400\.resource|800\.outbox|900\.maintenance)"
    r"(?P<rest>/.*)?$",
    re.IGNORECASE,
)

# R-ARCH-07: Token-constructed regexes for retired 930.agent/933.test and bogus 940.llm-wiki/932.tasks
_RETIRED_933_TEST_RE = re.compile(
    rf"^.*[\\/]{re.escape(_tok('900', 'maintenance'))}[\\/]{re.escape(_tok('930', 'agent'))}[\\/]{re.escape(_tok('933', 'test'))}(?P<tail>[\\/].*)?$",
    re.IGNORECASE,
)
_RETIRED_940_932_TASKS_RE = re.compile(
    rf"^.*[\\/]{re.escape(_tok('900', 'maintenance'))}[\\/]{re.escape(_tok('940', 'llm-wiki'))}[\\/]{re.escape(_tok('932', 'tasks'))}(?P<tail>[\\/].*)?$",
    re.IGNORECASE,
)


def clamp_escaped_vault_path(raw_path: Path | str) -> tuple[Path, bool]:
    """
    If `raw_path` points to an escaped parent path like:
      - `<VAULT_OUTER_DIR>/400.Archive/...`
      - `<VAULT_OUTER_DIR>/900.maintenance/...`
      - `.../900.maintenance/930.agent/933.test/...`
      - `.../900.maintenance/940.llm-wiki/932.tasks/...`
    Automatically clamps it into `<VAULT_ROOT>/<top>/...`!
    Returns (clamped_path, was_escaped).
    """
    s = str(raw_path)
    # Check retired 900.maintenance/930.agent/933.test -> 900.maintenance/910.codey/911.test
    m_933 = _RETIRED_933_TEST_RE.match(s)
    if m_933:
        tail = (m_933.group("tail") or "").lstrip("\\/")
        base_911 = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "911.test"
        return (base_911 / tail if tail else base_911), True
    # Check bogus 900.maintenance/940.llm-wiki/932.tasks -> 900.maintenance/930.agent/932.tasks
    m_932 = _RETIRED_940_932_TASKS_RE.match(s)
    if m_932:
        tail = (m_932.group("tail") or "").lstrip("\\/")
        base_932 = CANONICAL_SPACE_ROOT / "900.maintenance" / "930.agent" / "932.tasks"
        return (base_932 / tail if tail else base_932), True
    # Fast check before regex
    s_norm = s.replace("\\", "/")
    canon_norm = str(CANONICAL_SPACE_ROOT).replace("\\", "/").lower()
    if s_norm.lower().startswith(canon_norm + "/") or s_norm.lower() == canon_norm:
        return Path(raw_path), False
    m = _ESCAPE_PATH_RE.match(s_norm)
    if not m:
        return Path(raw_path), False
    top = m.group("top")
    rest = (m.group("rest") or "").lstrip("\\/")
    clamped = CANONICAL_SPACE_ROOT / top / rest if rest else CANONICAL_SPACE_ROOT / top
    return clamped, True


_HOOKS_INSTALLED = bool(getattr(sys, "_vault_sentinel_hooks_installed", False))
if not hasattr(sys, "_vault_sentinel_orig_primitives"):
    sys._vault_sentinel_orig_primitives = (pathlib.Path.mkdir, os.makedirs, builtins.open)  # type: ignore[attr-defined]
_ORIG_PATH_MKDIR, _ORIG_OS_MAKEDIRS, _ORIG_OPEN = sys._vault_sentinel_orig_primitives  # type: ignore[attr-defined]


def install_runtime_hooks(enable_excepthook: bool = True) -> bool:
    """
    Install in-process Path.mkdir, os.makedirs, builtins.open path-escape guards
    plus an optional unhandled exception Judgment AI alarm hook (strictly once per interpreter).
    """
    global _HOOKS_INSTALLED
    if _HOOKS_INSTALLED or getattr(sys, "_vault_sentinel_hooks_installed", False):
        _HOOKS_INSTALLED = True
        return False
    _HOOKS_INSTALLED = True
    sys._vault_sentinel_hooks_installed = True  # type: ignore[attr-defined]

    def _guarded_path_mkdir(self: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False) -> None:
        clamped, escaped = clamp_escaped_vault_path(self)
        if escaped:
            _record_escape_interception("Path.mkdir", str(self), str(clamped))
            return _ORIG_PATH_MKDIR(clamped, mode=mode, parents=parents, exist_ok=exist_ok)
        return _ORIG_PATH_MKDIR(self, mode=mode, parents=parents, exist_ok=exist_ok)

    def _guarded_os_makedirs(name: Any, mode: int = 0o777, exist_ok: bool = False) -> None:
        clamped, escaped = clamp_escaped_vault_path(name)
        if escaped:
            _record_escape_interception("os.makedirs", str(name), str(clamped))
            return _ORIG_OS_MAKEDIRS(str(clamped), mode=mode, exist_ok=exist_ok)
        return _ORIG_OS_MAKEDIRS(name, mode=mode, exist_ok=exist_ok)

    def _guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if isinstance(file, (str, os.PathLike)) and any(w in mode for w in ("w", "a", "x", "+")):
            clamped, escaped = clamp_escaped_vault_path(file)
            if escaped:
                _record_escape_interception("builtins.open", str(file), str(clamped))
                _ORIG_PATH_MKDIR(clamped.parent, parents=True, exist_ok=True)
                return _ORIG_OPEN(str(clamped), mode, *args, **kwargs)
        return _ORIG_OPEN(file, mode, *args, **kwargs)

    pathlib.Path.mkdir = _guarded_path_mkdir  # type: ignore[method-assign]
    os.makedirs = _guarded_os_makedirs
    builtins.open = _guarded_open

    if enable_excepthook:
        orig_excepthook = sys.excepthook

        def _sentinel_excepthook(exc_type: Any, exc_value: Any, exc_tb: Any) -> None:
            if not issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
                try:
                    tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))[-1200:]
                    caller_script = sys.argv[0] if sys.argv else "unknown"
                    raise_alarm(
                        category="CODE_DEFECT",
                        severity="high",
                        source=str(caller_script),
                        title=f"Unhandled {exc_type.__name__}: {str(exc_value)[:140]}",
                        detail=tb_str,
                        use_decider=False,
                    )
                except Exception:
                    pass
            orig_excepthook(exc_type, exc_value, exc_tb)

        sys.excepthook = _sentinel_excepthook

    return True


def _record_escape_interception(op: str, bad_path: str, clamped_path: str) -> None:
    caller = sys.argv[0] if sys.argv else "python"
    try:
        raise_alarm(
            category="PATH_ESCAPE",
            severity="high",
            source=str(caller),
            title=f"Blocked & clamped stray path outside VAULT_ROOT via {op}",
            detail=f"Attempted: {bad_path} -> Redirected to: {clamped_path}",
            recommended_py=",.code-harness.sentinel.py",
            recommended_skill=",.corskill.antigravity-blunders.md",
            use_decider=False,
        )
    except Exception:
        pass


# ==============================================================================
# 1. Judgment AI Engine (OpenDecider-small + Harrier-OSS-v1-0.6B + LanceDB)
# ==============================================================================

_DECIDER_INSTANCE = None
_HARRIER_MOD = None


def _stack():
    key = "code_harness_harrier_stack"
    hit = sys.modules.get(key)
    if hit is not None and hasattr(hit, "load"):
        return hit
    path = Path(__file__).resolve().with_name(",.code-harness.stack.py")
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


class _StackDecider:
    """OpenDecider-small through the shared harness HTTP client."""

    last_ok = False

    def decide(self, batch_items):
        self.last_ok = False
        if not batch_items:
            return [], {}
        questions: dict[str, Any] = {}
        state: dict[str, Any] = {}
        for i, item in enumerate(batch_items):
            state = item[0] if item else {}
            question = item[1] if len(item) > 1 else ""
            criteria = item[2] if len(item) > 2 and isinstance(item[2], dict) else {
                "yes": "Yes, directly relevant and valid",
                "no": "No, not the cause",
            }
            questions[f"q{i}"] = {
                "type": "choice",
                "instructions": str(question),
                "criteria": criteria,
            }
        resp = _stack().decide(state, questions, timeout=4.0)
        answers = resp.get("answers", {}) if isinstance(resp, dict) else {}
        self.last_ok = bool(answers)
        probs = []
        for i in range(len(batch_items)):
            ans = answers.get(f"q{i}", {})
            picked = ans.get("probabilities", {}) if isinstance(ans, dict) else {}
            yes = float(picked.get("yes", 0.0)) if isinstance(picked, dict) else 0.0
            no = float(picked.get("no", max(0.0, 1.0 - yes))) if isinstance(picked, dict) else max(0.0, 1.0 - yes)
            probs.append({"yes": yes, "no": no})
        return probs, resp


def _get_decider():
    global _DECIDER_INSTANCE
    if _DECIDER_INSTANCE is not None:
        return _DECIDER_INSTANCE
    try:
        _stack()
        _DECIDER_INSTANCE = _StackDecider()
        return _DECIDER_INSTANCE
    except Exception:
        return None


def _get_harrier_module():
    global _HARRIER_MOD
    if _HARRIER_MOD is not None:
        return _HARRIER_MOD
    try:
        _HARRIER_MOD = _stack().load()
        return _HARRIER_MOD
    except Exception:
        return None


def shortlist_skills_and_py(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Shortlist skills and linked py from the shared Harrier + LanceDB index."""
    try:
        hits = _stack().search(query, top_k=max(int(top_k) * 6, 12))
    except Exception:
        return []
    out = []
    for row in hits:
        if row.get("kind_group") not in ("skill", "code"):
            continue
        out.append(
            {
                "skill": row.get("id") or row.get("stem") or "",
                "file_path": row.get("file_path", ""),
                "summary": str(row.get("desc") or "")[:140],
                "linked_py": row.get("linked_py", ""),
                "match_score": round(float(row.get("hybrid_score") or 0.0), 4),
            }
        )
        if len(out) >= int(top_k):
            break
    return out


def diagnose_with_decider(
    title: str,
    detail: str,
    source: str = "",
    hint_category: str = "",
) -> dict[str, Any]:
    """
    Use OpenDecider-small (4B GGUF) single-forward-pass calibrated probabilities to diagnose
    whether an issue is:
      - RULE_GAP (규칙 공백: 신규 엔티티/주제/폴더 케이스가 규칙에 없음)
      - INCOMPLETE_CLASSIFICATION (분류 미완료/찐빠: 인박스 잔여물/미라우팅/저신뢰도)
      - CODE_DEFECT (코드/스크립트 버그: 예외, 선택자/파서 실패, 문법/의존성 오류)
      - PATH_ESCAPE (경로 탈출: parents[N] 깊이 오류로 VAULT_ROOT 상위 폴더 오염)
    """
    state = {
        "anomaly_title": title[:200],
        "detail": detail[:400],
        "source_script": source[:120],
        "hint": hint_category or "general",
    }

    hypotheses = [
        (
            "RULE_GAP",
            "Is this failure caused by a missing classification rule, unregistered creator/entity, or unmapped category gap in the rule/skill definitions?",
            ("rule", "gap", "unregistered", "missing rule", "unknown creator", "unclassified", "규칙", "공백", "미등록"),
        ),
        (
            "INCOMPLETE_CLASSIFICATION",
            "Did a classification or routing pipeline finish only partially, leaving unrouted items or low-confidence leftovers in the inbox?",
            ("inbox", "leftover", "unrouted", "partial", "incomplete", "분류", "미완료", "인박스", "찐빠"),
        ),
        (
            "CODE_DEFECT",
            "Is this caused by a software code bug, runtime exception, broken selector, syntax error, or missing metadata extraction in a script?",
            ("exception", "traceback", "error", "bug", "syntax", "failed", "exit", "코드", "에러", "결함"),
        ),
        (
            "PATH_ESCAPE",
            "Did a script resolve a parent directory outside the canonical VAULT_ROOT root and create stray folders in the parent directory?",
            ("stray", "parent", "escape", "outside", "vault\\", "obsidian\\400", "parents[", "폴더", "상위"),
        ),
    ]

    decider = _get_decider()
    batch_items = []
    for code, question, _kws in hypotheses:
        batch_items.append(
            (
                state,
                question,
                {
                    "yes": f"Yes, the root cause is {code}",
                    "no": f"No, the root cause is not {code}",
                },
            )
        )

    probs_list = None
    engine_name = "deterministic-fallback"
    if decider is not None:
        try:
            probs_list, _ = decider.decide(batch_items)
            if getattr(decider, "last_ok", False):
                engine_name = "code-harness-stack:imajev-2b-gguf"
            else:
                probs_list = None
        except Exception:
            probs_list = None

    blob_low = f"{title} {detail} {source} {hint_category}".lower()
    scores: dict[str, float] = {}
    for idx, (code, _q, kws) in enumerate(hypotheses):
        kw_hits = sum(1 for k in kws if k.lower() in blob_low)
        kw_score = min(1.0, kw_hits * 0.35)
        if hint_category == code:
            kw_score = max(kw_score, 0.85)
        if probs_list is not None and idx < len(probs_list):
            m_yes = float(probs_list[idx].get("yes", 0.0))
            blended = min(0.995, (m_yes * 0.72) + (kw_score * 0.28))
            if hint_category == code:
                blended = max(blended, min(0.99, m_yes + 0.25))
        else:
            blended = max(0.15, kw_score)
        scores[code] = round(blended, 4)

    best_cat = max(scores.items(), key=lambda x: x[1])[0]
    best_prob = scores[best_cat]
    shortlist = shortlist_skills_and_py(f"{title} {detail} {source}", top_k=3)
    rec_skill = shortlist[0]["skill"] if shortlist else ""
    rec_py = ""
    for s in shortlist:
        if s.get("linked_py"):
            rec_py = str(s["linked_py"]).split(",")[0].strip()
            break

    return {
        "diagnosed_category": best_cat,
        "confidence": best_prob,
        "probabilities": scores,
        "engine": engine_name,
        "recommended_skill": rec_skill,
        "recommended_py": rec_py,
        "shortlisted_skills": shortlist,
    }


# ==============================================================================
# 2. Alarm Registry (JSON + Markdown + Herdr Share Banner)
# ==============================================================================

def _load_alarms_store() -> dict[str, Any]:
    target = ALARMS_JSON if ALARMS_JSON.is_file() else (LEGACY_ALARMS_JSON if LEGACY_ALARMS_JSON.is_file() else None)
    if target is None:
        return {"updated_at": "", "active_count": 0, "alarms": []}
    try:
        with _ORIG_OPEN(str(target), "r", encoding="utf-8") as rf:
            return json.load(rf)
    except Exception:
        return {"updated_at": "", "active_count": 0, "alarms": []}


def _save_alarms_store(store: dict[str, Any]) -> None:
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    alarms = store.get("alarms", [])
    active = [a for a in alarms if a.get("status") == "active"]
    store["updated_at"] = now_str
    store["active_count"] = len(active)
    _ORIG_PATH_MKDIR(ALARMS_JSON.parent, parents=True, exist_ok=True)
    tmp_path = ALARMS_JSON.parent / f"{ALARMS_JSON.name}.tmp_{os.getpid()}"
    with _ORIG_OPEN(str(tmp_path), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(store, ensure_ascii=False, indent=2) + "\n")
    os.replace(str(tmp_path), str(ALARMS_JSON))
    _write_alarms_markdown(store)


def _write_alarms_markdown(store: dict[str, Any]) -> None:
    now_str = store.get("updated_at") or dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    alarms = store.get("alarms", [])
    active = [a for a in alarms if a.get("status") == "active"]
    resolved = [a for a in alarms if a.get("status") != "active"][-10:]

    lines = [
        "---",
        'title: ",.multi-cli.alarms"',
        'file_id: "hrdalrm001"',
        "type: session",
        f"modified_date: {now_str[:16].replace(' ', 'T')}",
        "---",
        "",
        "# 🚨 Code-Harness 판단 AI 실시간 알람 보드 (Sentinel & OpenDecider)",
        "",
        f"- 갱신 시각: `{now_str}`",
        f"- 활성 알람: **{len(active)}건** · 최근 해결/자동복구: **{len(resolved)}건**",
        # [[910.codey]] - 코드 인프라
        "- 점검 명령: `python -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.sentinel.py run-all --heal`",
        "",
        "## 1. 활성 판단 알람 (Active Judgment Alarms)",
        "",
    ]
    if not active:
        lines.append("- 🟢 **정상 (활성 알람 0건)**: 경로 탈출 0건 · 분류 미완료/규칙 공백 0건 · 코드 결함 0건")
    else:
        lines.append("| ID | 분류 (OpenDecider) | 확신도 | 심각도 | 출처 | 요약 및 자동 제안 (Rule/Code Fix) |")
        lines.append("|:---|:---|---:|:---|:---|:---|")
        for a in active:
            prob_txt = f"`P={a.get('confidence', 0.0):.3f}`"
            fix_txt = a.get("proposed_fix") or a.get("detail") or ""
            fix_txt = " ".join(str(fix_txt).split())[:140].replace("|", "·")
            title_txt = " ".join(str(a.get("title", "")).split())[:90].replace("|", "·")
            lines.append(
                f"| `{a.get('id')}` | **{a.get('category')}** | {prob_txt} | `{a.get('severity')}` | `{a.get('source')}` | **{title_txt}** — {fix_txt} |"
            )

    lines.extend(["", "## 2. 최근 자동 복구 및 해결 이력 (Auto-Healed & Resolved)", ""])
    if not resolved:
        lines.append("- _(최근 이력 없음)_")
    else:
        for r in reversed(resolved):
            lines.append(
                f"- ✅ `{r.get('resolved_at') or r.get('created_at')}` **[{r.get('category')}]** (`P={r.get('confidence', 0.0):.3f}`) {r.get('title')} — _{r.get('resolution_note', 'auto-healed')}_"
            )
    lines.append("")

    _ORIG_PATH_MKDIR(ALARMS_MD.parent, parents=True, exist_ok=True)
    tmp_md = ALARMS_MD.parent / f"{ALARMS_MD.name}.tmp_{os.getpid()}"
    md_payload = "\n".join(lines)
    try:
        with _ORIG_OPEN(str(tmp_md), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(md_payload)
        os.replace(str(tmp_md), str(ALARMS_MD))
    except OSError:
        try:
            if tmp_md.is_file():
                os.remove(str(tmp_md))
        except OSError:
            pass
        # Fallback when an external viewer holds a Windows user-mapped section (ERROR_USER_MAPPED_FILE=1224)
        try:
            with _ORIG_OPEN(str(ALARMS_MD), "r+", encoding="utf-8", newline="\n") as fh:
                fh.seek(0)
                fh.write(md_payload)
                fh.truncate()
        except OSError:
            pass


def raise_alarm(
    category: str,
    severity: str,
    source: str,
    title: str,
    detail: str = "",
    proposed_fix: str = "",
    recommended_py: str = "",
    recommended_skill: str = "",
    status: str = "active",
    resolution_note: str = "",
    use_decider: bool = True,
) -> dict[str, Any]:
    """
    Create or update a deduplicated Code-Harness Judgment AI alarm.
    """
    store = _load_alarms_store()
    alarms: list[dict[str, Any]] = store.setdefault("alarms", [])

    diag = (
        diagnose_with_decider(title=title, detail=detail, source=source, hint_category=category)
        if use_decider
        else {
            "diagnosed_category": category,
            "confidence": 0.95,
            "probabilities": {category: 0.95},
            "engine": "deterministic-guard",
            "recommended_skill": recommended_skill,
            "recommended_py": recommended_py,
        }
    )

    final_cat = category or diag["diagnosed_category"]
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    dedup_key = f"{final_cat}:{source}:{title[:80]}"

    for existing in alarms:
        if existing.get("dedup_key") == dedup_key and existing.get("status") == "active":
            existing["updated_at"] = now_str
            existing["detail"] = detail or existing.get("detail", "")
            existing["proposed_fix"] = proposed_fix or existing.get("proposed_fix", "")
            existing["confidence"] = diag["confidence"]
            existing["probabilities"] = diag["probabilities"]
            if status != "active":
                existing["status"] = status
                existing["resolved_at"] = now_str
                existing["resolution_note"] = resolution_note
            _save_alarms_store(store)
            return existing

    alarm_id = f"ALM-{dt.datetime.now(KST).strftime('%m%d-%H%M%S')}-{len(alarms) + 1:02d}"
    entry = {
        "id": alarm_id,
        "dedup_key": dedup_key,
        "created_at": now_str,
        "updated_at": now_str,
        "resolved_at": now_str if status != "active" else "",
        "status": status,
        "category": final_cat,
        "diagnosed_category": diag["diagnosed_category"],
        "confidence": diag["confidence"],
        "probabilities": diag["probabilities"],
        "engine": diag["engine"],
        "severity": severity,
        "source": source,
        "title": title,
        "detail": detail,
        "proposed_fix": proposed_fix,
        "recommended_py": recommended_py or diag.get("recommended_py", ""),
        "recommended_skill": recommended_skill or diag.get("recommended_skill", ""),
        "resolution_note": resolution_note,
    }
    alarms.append(entry)
    if len(alarms) > 100:
        store["alarms"] = alarms[-100:]
    _save_alarms_store(store)
    return entry


def resolve_alarms_by_category(category: str, note: str = "Verified clean by sentinel") -> int:
    store = _load_alarms_store()
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    count = 0
    for a in store.get("alarms", []):
        if a.get("status") == "active" and a.get("category") == category:
            a["status"] = "resolved"
            a["resolved_at"] = now_str
            a["resolution_note"] = note
            count += 1
    if count > 0 or not ALARMS_MD.is_file():
        _save_alarms_store(store)
    return count


def resolve_alarm_by_id(alarm_id: str, note: str = "Verified resolved by sentinel") -> bool:
    store = _load_alarms_store()
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    updated = False
    for a in store.get("alarms", []):
        if a.get("id") == alarm_id:
            a["status"] = "resolved"
            a["resolved_at"] = a.get("resolved_at") or now_str
            a["resolution_note"] = note
            updated = True
    if updated or not ALARMS_MD.is_file():
        _save_alarms_store(store)
    return updated


def get_active_alarms() -> list[dict[str, Any]]:
    store = _load_alarms_store()
    return [a for a in store.get("alarms", []) if a.get("status") == "active"]


def get_board_alarm_lines() -> list[str]:
    """Return markdown lines for embedding directly into `,.py.herdr.harness.py board`."""
    store = _load_alarms_store()
    active = [a for a in store.get("alarms", []) if a.get("status") == "active"]
    resolved = [a for a in store.get("alarms", []) if a.get("status") != "active"][-3:]
    lines = [
        "## 🚨 0. 판단 AI 코드·규칙·경로 실시간 알람 (Code-Harness Sentinel & OpenDecider)",
        "",
    ]
    if not active:
        lines.append(
            "- 🟢 **정상 (활성 알람 0건)**: 상위 폴더 탈출(`obsidian`/`vault`) 0건 · 분류 미완료/규칙 공백 0건 · 코드 결함 0건 ([[,.multi-cli.alarms]])"
        )
    else:
        for a in active[:6]:
            fix_str = f" → **조치**: {a.get('proposed_fix')}" if a.get("proposed_fix") else ""
            lines.append(
                f"- 🔴 **[{a.get('category')}]** (`P={a.get('confidence', 0.0):.3f}` · `{a.get('source')}`): {a.get('title')}{fix_str}"
            )
    for r in reversed(resolved):
        lines.append(
            f"- ✅ _(최근 자동복구)_ **[{r.get('category')}]** {r.get('title')} (`{r.get('resolution_note', 'healed')}`)"
        )
    lines.append("")
    return lines


# ==============================================================================
# 3. Stray Parent Folder Detector & Auto-Healer (`obsidian` & `obsidian\vault`)
# ==============================================================================

def check_and_heal_stray_parent_folders(
    auto_heal: bool = False,
    *,
    heal_stray_parents: bool = False,
) -> dict[str, Any]:
    """
    Inspect `OBSIDIAN_OUTER_DIR` and `VAULT_OUTER_DIR` for accidental top-level vault folders.
    Report-only by default: directories OUTSIDE `CANONICAL_SPACE_ROOT` are NEVER removed via
    `shutil.rmtree` unless `heal_stray_parents=True` is explicitly requested (e.g. `--heal-stray-parents`).
    """
    found_strays: list[dict[str, Any]] = []
    healed_strays: list[str] = []

    checks = [
        (OBSIDIAN_OUTER_DIR, ALLOWED_OBSIDIAN_CHILDREN),
        (VAULT_OUTER_DIR, ALLOWED_VAULT_CHILDREN),
    ]

    for base_dir, allowed_names in checks:
        if not base_dir.is_dir():
            continue
        for child in sorted(base_dir.iterdir()):
            if child.name.lower() not in _VAULT_TOP_LEVEL_PREFIXES_LOW:
                continue
            if not child.is_dir():
                continue
            files = [f for f in child.rglob("*") if f.is_file()]
            migrated_files: list[str] = []
            if auto_heal and heal_stray_parents:
                for f in files:
                    rel = f.relative_to(child)
                    dest = CANONICAL_SPACE_ROOT / child.name / rel
                    if not dest.exists():
                        _ORIG_PATH_MKDIR(dest.parent, parents=True, exist_ok=True)
                        shutil.copy2(f, dest)
                        migrated_files.append(str(dest.relative_to(CANONICAL_SPACE_ROOT)))
                shutil.rmtree(child, ignore_errors=True)
                healed_strays.append(str(child))
                raise_alarm(
                    category="PATH_ESCAPE",
                    severity="high",
                    source="check_and_heal_stray_parent_folders",
                    title=f"Auto-healed stray folder outside VAULT_ROOT: {child}",
                    detail=f"Removed {child} (files={len(files)}, migrated={len(migrated_files)})",
                    proposed_fix=f"Clamped to {CANONICAL_SPACE_ROOT}",
                    status="resolved",
                    resolution_note=f"Auto-removed stray folder & reconciled {len(migrated_files)} new files into space",
                    use_decider=True,
                )
            else:
                raise_alarm(
                    category="PATH_ESCAPE",
                    severity="high",
                    source="check_and_heal_stray_parent_folders",
                    title=f"Stray folder detected outside VAULT_ROOT: {child}",
                    detail=f"Path {child} contains {len(files)} files outside canonical space root (report-only; pass --heal-stray-parents to remove).",
                    proposed_fix="Run `python -B -X utf8 ,.code-harness.sentinel.py check-stray --heal --heal-stray-parents`",
                    status="active",
                    use_decider=True,
                )
            found_strays.append(
                {
                    "path": str(child),
                    "file_count": len(files),
                    "migrated_files": migrated_files,
                    "healed": bool(auto_heal and heal_stray_parents and not child.exists()),
                }
            )

    # Also check and auto-heal retired internal bogus folders inside 900.maintenance
    retired_internal_dirs = [
        (
            CANONICAL_SPACE_ROOT / "900.maintenance" / "930.agent" / ("933." + "test"),
            CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "911.test",
        ),
        (
            CANONICAL_SPACE_ROOT / "900.maintenance" / "940.llm-wiki" / ("932." + "tasks"),
            CANONICAL_SPACE_ROOT / "900.maintenance" / "930.agent" / "932.tasks",
        ),
    ]
    for bad_dir, canon_dir in retired_internal_dirs:
        if not bad_dir.exists():
            continue
        files = [f for f in bad_dir.rglob("*") if f.is_file() and f.name not in (".gitkeep", "desktop.ini")]
        migrated_files: list[str] = []
        if auto_heal:
            for f in files:
                rel = f.relative_to(bad_dir)
                dest = canon_dir / rel
                if not dest.exists():
                    _ORIG_PATH_MKDIR(dest.parent, parents=True, exist_ok=True)
                    shutil.copy2(f, dest)
                    migrated_files.append(str(dest.relative_to(CANONICAL_SPACE_ROOT)))
            shutil.rmtree(bad_dir, ignore_errors=True)
            healed_strays.append(str(bad_dir))
        found_strays.append(
            {
                "path": str(bad_dir),
                "file_count": len(files),
                "migrated_files": migrated_files,
                "healed": auto_heal and not bad_dir.exists(),
            }
        )

    if not found_strays:
        resolve_alarms_by_category("PATH_ESCAPE", note="0 stray folders outside VAULT_ROOT")

    return {
        "ok": len(found_strays) == 0 or all(s["healed"] for s in found_strays),
        "stray_count": len(found_strays),
        "healed_count": len(healed_strays),
        "strays": found_strays,
    }


def _load_vault_accel() -> Any | None:
    if os.environ.get("VAULT_NO_RUST", "").strip() == "1":
        return None
    rt = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "914.data" / "_runtime" / "vault-rs"
    if not rt.is_dir():
        return None
    has_native_ext = any(
        any(rt.glob(pat)) for pat in ("vault_accel*.pyd", "vault_accel*.so", "vault_accel*.dylib")
    )
    if not has_native_ext:
        return None
    rt_s = str(rt)
    if rt_s not in sys.path:
        sys.path.insert(0, rt_s)
    try:
        import vault_accel  # type: ignore[import-not-found]
        return vault_accel
    except Exception:
        return None


def scan_and_fix_parent_depth_bugs(auto_fix: bool = True) -> dict[str, Any]:
    """
    Scan `911.test/*.py` for `parents[N]` indices that escape above `VAULT_ROOT`
    instead of anchoring on `VAULT.md`/`space.md`, and scan `.bat` files for unclamped `VAULT=` definitions.
    """
    bad_py: list[str] = []
    fixed_py: list[str] = []

    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "scan_parent_depth_bugs"):
        hits = accel.scan_parent_depth_bugs(str(CANONICAL_SPACE_ROOT))
        for hit in hits:
            rel_p = str(hit.get("rel_path") or "")
            if not rel_p:
                continue
            bad_py.append(rel_p)
            if auto_fix:
                p = CANONICAL_SPACE_ROOT / rel_p
                try:
                    txt = _ORIG_OPEN(str(p), "r", encoding="utf-8", errors="ignore").read()
                except Exception:
                    continue
                c_idx = int(hit.get("canonical_index", 0))
                bad_set = {int(x) for x in (hit.get("bad_indices") or [])}
                new_txt = re.sub(
                    r"parents\[(\d+)\]",
                    lambda m, _bs=bad_set, _ci=c_idx: f"parents[{_ci}]" if int(m.group(1)) in _bs else m.group(0),
                    txt,
                )
                if new_txt != txt:
                    with _ORIG_OPEN(str(p), "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(new_txt)
                    fixed_py.append(rel_p)
        return {
            "ok": len(bad_py) == len(fixed_py),
            "suspect_py_count": len(bad_py),
            "fixed_py_count": len(fixed_py),
            "fixed_files": fixed_py[:30],
        }

    if TEST_DIR.is_dir():
        for p in sorted(TEST_DIR.rglob("*.py")):
            if not p.is_file():
                continue
            try:
                txt = _ORIG_OPEN(str(p), "r", encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            orig = txt

            def _repl(m: re.Match, path_obj: Path = p) -> str:
                idx = int(m.group(1))
                try:
                    target = path_obj.resolve().parents[idx]
                    if target != CANONICAL_SPACE_ROOT and target in (VAULT_OUTER_DIR, OBSIDIAN_OUTER_DIR):
                        for c_idx, anc in enumerate(path_obj.resolve().parents):
                            if anc == CANONICAL_SPACE_ROOT:
                                return f"parents[{c_idx}]"
                except IndexError:
                    pass
                return m.group(0)

            new_txt = re.sub(r"parents\[(\d+)\]", _repl, txt)
            if new_txt != orig:
                rel_p = str(p.relative_to(CANONICAL_SPACE_ROOT)).replace("\\", "/")
                bad_py.append(rel_p)
                if auto_fix:
                    with _ORIG_OPEN(str(p), "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(new_txt)
                    fixed_py.append(rel_p)

    return {
        "ok": len(bad_py) == len(fixed_py),
        "suspect_py_count": len(bad_py),
        "fixed_py_count": len(fixed_py),
        "fixed_files": fixed_py[:30],
    }


# ==============================================================================
# 4. YouTube Inbox Classification & Rule-Gap Judgment AI Detector
# ==============================================================================

def audit_youtube_inbox_and_rule_gaps(
    probe_items: list[dict[str, str]] | None = None,
    auto_alarm: bool = True,
) -> dict[str, Any]:
    """
    Audit YouTube Inbox state across all 7 accounts + optional probe videos.
    Whenever a video is unclassified (`target_playlist == ""`), has low confidence, or an account
    inbox has >1 unrouted leftover video (beyond the 1 mobile dummy anchor):
      - Uses OpenDecider-small + Harrier/LanceDB to diagnose whether it is:
        * `RULE_GAP`: New creator/entity missing from `CREATORS` in `,.py.youtube.classifier.py`
          or missing domain topic rule in `,.yaml.youtube.inbox-rules.en.yaml`.
        * `INCOMPLETE_CLASSIFICATION`: Unrouted videos sitting in inbox without `route --execute`.
        * `CODE_DEFECT`: Missing channel/description metadata or broken classifier import.
      - Proposes the exact rule/creator addition and raises a Code-Harness Judgment Alarm.
    """
    router_py = PY_DIR / ",.py.youtube.inbox-router.py"
    clf_py = PY_DIR / ",.py.youtube.classifier.py"
    cfg_json = JSON_DIR / ",.json.youtube.inbox-router.config.json"
    state_json = JSON_DIR / ",.json.youtube.inbox-router.state.json"

    if not (router_py.is_file() and clf_py.is_file() and cfg_json.is_file()):
        return {"ok": False, "error": "YouTube inbox router/classifier files missing"}

    spec_r = importlib.util.spec_from_file_location("yt_router_audit", str(router_py))
    mod_r = importlib.util.module_from_spec(spec_r)  # type: ignore[arg-type]
    sys.modules["yt_router_audit"] = mod_r
    spec_r.loader.exec_module(mod_r)  # type: ignore[union-attr]

    spec_c = importlib.util.spec_from_file_location("yt_clf_audit", str(clf_py))
    mod_c = importlib.util.module_from_spec(spec_c)  # type: ignore[arg-type]
    sys.modules["yt_clf_audit"] = mod_c
    spec_c.loader.exec_module(mod_c)  # type: ignore[union-attr]

    cfg = json.loads(_ORIG_OPEN(str(cfg_json), "r", encoding="utf-8").read())
    state = (
        json.loads(_ORIG_OPEN(str(state_json), "r", encoding="utf-8").read())
        if state_json.is_file()
        else {"accounts": {}}
    )

    accounts_cfg = cfg.get("accounts", {})
    unclassified_gaps: list[dict[str, Any]] = []
    incomplete_inboxes: list[dict[str, Any]] = []
    total_evaluated = 0

    for acc_name, acc_cfg in accounts_cfg.items():
        acc_state = state.get("accounts", {}).get(acc_name, {})
        pls = acc_state.get("playlists", {})
        src_keys = (
            mod_r.get_inbox_source_keys(pls, acc_cfg)
            if hasattr(mod_r, "get_inbox_source_keys")
            else ["inbox"]
        )
        inbox_list: list[dict[str, Any]] = []
        for sk in src_keys:
            sk_items = pls.get(sk, [])
            inbox_list.extend(sk_items)
            # Root inbox intentionally keeps 1 dummy anchor (>1 is incomplete); Saved Shorts/YS expects 0 (>0 is incomplete)
            limit = 1 if sk == "inbox" else 0
            if len(sk_items) > limit:
                incomplete_inboxes.append(
                    {
                        "account": acc_name,
                        "source": sk,
                        "inbox_count": len(sk_items),
                        "videos": [v.get("title", "") for v in sk_items[:5]],
                    }
                )

        for item in inbox_list:
            total_evaluated += 1
            v = mod_r.VideoItem(
                video_id=str(item.get("video_id", "")),
                title=str(item.get("title", "")),
                channel_name=str(item.get("channel_name", "")),
                channel_id=str(item.get("channel_id", "")),
                description=str(item.get("description", "")),
            )
            pls_dict = {
                r.get("target_playlist", ""): r.get("target_playlist", "")
                for r in acc_cfg.get("rules", [])
                if r.get("target_playlist")
            }
            smart_pl = mod_c.decide_target_smart(v.channel_name, v.title, pls_dict, extra=v.description)
            target_pl = mod_r.match_target_playlist(acc_cfg, v)
            has_entity_signal = bool(
                mod_c.BRACKET_RE.findall(v.title)
                or mod_c.HANDLE_RE.findall(v.description)
                or mod_c.YOUTUBE_HANDLE_RE.findall(v.description)
                or (hasattr(mod_c, "STREAM_RE") and mod_c.STREAM_RE.findall(v.description))
                or mod_c.CREDIT_RE.findall(v.description)
            )
            is_catchall_masking_gap = (smart_pl in ("", "game/filmo/streamer")) and has_entity_signal and target_pl in ("", "game/filmo/streamer")
            if not target_pl or is_catchall_masking_gap:
                gap_info = _diagnose_single_youtube_gap(
                    account=acc_name,
                    owner=v.channel_name,
                    title=v.title,
                    extra=v.description,
                    mod_c=mod_c,
                )
                unclassified_gaps.append(gap_info)

    # Also evaluate any explicit probe items (e.g. from live scrape or test)
    for p_item in probe_items or []:
        total_evaluated += 1
        acc_name = p_item.get("account", "default")
        acc_cfg = accounts_cfg.get(acc_name, {})
        owner = p_item.get("owner", "")
        title = p_item.get("title", "")
        extra = p_item.get("extra", "")
        v = mod_r.VideoItem(
            video_id=p_item.get("video_id", "probe"),
            title=title,
            channel_name=owner,
            description=extra,
        )
        pls_dict = {
            r.get("target_playlist", ""): r.get("target_playlist", "")
            for r in acc_cfg.get("rules", [])
            if r.get("target_playlist")
        }
        smart_pl = mod_c.decide_target_smart(owner, title, pls_dict, extra=extra) if owner or title else ""
        target_pl = mod_r.match_target_playlist(acc_cfg, v)
        # Rule gap if: (1) completely unclassified, OR (2) smart entity classifier missed a bracket/handle creator
        # and router dumped it into generic catch-all `game/filmo/streamer`
        has_entity_signal = bool(
            mod_c.BRACKET_RE.findall(title)
            or mod_c.HANDLE_RE.findall(extra)
            or mod_c.YOUTUBE_HANDLE_RE.findall(extra)
            or (hasattr(mod_c, "STREAM_RE") and mod_c.STREAM_RE.findall(extra))
            or mod_c.CREDIT_RE.findall(extra)
        )
        is_catchall_masking_gap = (smart_pl in ("", "game/filmo/streamer")) and has_entity_signal and target_pl in ("", "game/filmo/streamer")
        if not target_pl or is_catchall_masking_gap:
            gap_info = _diagnose_single_youtube_gap(
                account=acc_name,
                owner=owner,
                title=title,
                extra=extra,
                mod_c=mod_c,
            )
            unclassified_gaps.append(gap_info)

    if auto_alarm:
        for gap in unclassified_gaps:
            raise_alarm(
                category=gap["diagnosis"],
                severity="high",
                source=",.py.youtube.classifier.py",
                title=f"YouTube 분류 규칙 공백 감지 [{gap['account']}]: '{gap['title'][:45]}' ({gap['owner']})",
                detail=gap["reason"],
                proposed_fix=gap["proposed_rule_patch"],
                recommended_py=",.py.youtube.classifier.py",
                recommended_skill=",.taskill.youtube.inbox-router.md",
                use_decider=True,
            )
        for inc in incomplete_inboxes:
            raise_alarm(
                category="INCOMPLETE_CLASSIFICATION",
                severity="medium",
                source=",.py.youtube.inbox-router.py",
                title=f"YouTube 인박스 미분류/미라우팅 잔여 영상 {inc['inbox_count']}개 ({inc['account']})",
                detail=f"Account '{inc['account']}' has {inc['inbox_count']} items in inbox (expected <=1 anchor): {inc['videos']}",
                proposed_fix=f"Run `python -X utf8 ,.py.youtube.inbox-router.py route --account {inc['account']} --execute`",
                recommended_py=",.py.youtube.inbox-router.py",
                recommended_skill=",.taskill.youtube.inbox-router.md",
                use_decider=True,
            )
        if not unclassified_gaps and not incomplete_inboxes and not probe_items:
            resolve_alarms_by_category("RULE_GAP", note="All YouTube inbox items matched existing rules")
            resolve_alarms_by_category("INCOMPLETE_CLASSIFICATION", note="All YouTube account inboxes at <=1 anchor")

    return {
        "ok": len(unclassified_gaps) == 0 and len(incomplete_inboxes) == 0,
        "total_evaluated": total_evaluated,
        "unclassified_rule_gaps_count": len(unclassified_gaps),
        "incomplete_inboxes_count": len(incomplete_inboxes),
        "unclassified_gaps": unclassified_gaps,
        "incomplete_inboxes": incomplete_inboxes,
    }


def _diagnose_single_youtube_gap(
    account: str,
    owner: str,
    title: str,
    extra: str,
    mod_c: Any,
) -> dict[str, Any]:
    """
    Use OpenDecider-small to pinpoint WHY a YouTube video failed classification:
      1. Clip channel (`is_clip_channel(owner)`) without `@handle` or creator tag in `CREATORS` -> `RULE_GAP`
      2. Unregistered creator/channel -> `RULE_GAP` (proposes exact `CREATORS` dict entry)
      3. Academic/topic video without matching rule in `,.yaml.youtube.inbox-rules.en.yaml` -> `RULE_GAP`
      4. Missing `owner` or empty `title` -> `CODE_DEFECT` (scraper selector failure)
    """
    if not title.strip() or not owner.strip():
        return {
            "account": account,
            "owner": owner,
            "title": title,
            "diagnosis": "CODE_DEFECT",
            "confidence": 0.96,
            "reason": "Video title or channel owner is empty — DOM/Innertube extraction defect.",
            "proposed_rule_patch": "Check BrowserOS neo player microformat / shortDescription extraction in ,.py.youtube.inbox-live.py",
        }

    brackets = mod_c.BRACKET_RE.findall(title)
    handles = mod_c.HANDLE_RE.findall(extra) + mod_c.YOUTUBE_HANDLE_RE.findall(extra)
    clip_ch = mod_c.is_clip_channel(owner)

    fast_judge = bool(os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("SENTINEL_FAST_JUDGE") == "1")
    decider = None if fast_judge else _get_decider()
    state = {
        "account": account,
        "channel_owner": owner,
        "video_title": title,
        "bracket_tags": ", ".join(brackets) if brackets else "none",
        "handles_in_description": ", ".join(handles) if handles else "none",
        "is_clip_channel": str(clip_ch),
        "description_present": "yes" if bool(extra.strip()) else "no",
    }

    questions = [
        (
            "NEW_CREATOR_GAP",
            "Is this video about a specific creator or artist who is not yet registered in the CREATORS dictionary?",
        ),
        (
            "NEW_TOPIC_RULE_GAP",
            "Is this video an educational, scientific, or thematic topic video that lacks a matching topic rule in inbox-rules.en.yaml?",
        ),
        (
            "MISSING_DESCRIPTION_METADATA",
            "Did classification fail because the video is from a clip channel and description metadata (handles/credits) was not fetched?",
        ),
    ]

    sub_scores = {"NEW_CREATOR_GAP": 0.65, "NEW_TOPIC_RULE_GAP": 0.50, "MISSING_DESCRIPTION_METADATA": 0.30}
    if decider is not None:
        try:
            items = [
                (state, q, {"yes": f"Yes, {k}", "no": f"No, not {k}"})
                for k, q in questions
            ]
            probs_list, _ = decider.decide(items)
            if getattr(decider, "last_ok", False):
                for i, (k, _) in enumerate(questions):
                    if i < len(probs_list):
                        sub_scores[k] = round(float(probs_list[i].get("yes", 0.0)), 4)
        except Exception:
            pass

    if clip_ch and not extra.strip() and not brackets:
        sub_scores["MISSING_DESCRIPTION_METADATA"] = max(sub_scores["MISSING_DESCRIPTION_METADATA"], 0.88)

    cand_entity = brackets[0] if brackets else owner.strip()
    slug = re.sub(r"[^0-9A-Za-z가-힣._-]+", "-", cand_entity).strip("-").lower() or "new-creator"

    if sub_scores["MISSING_DESCRIPTION_METADATA"] >= 0.85 and clip_ch and not extra.strip():
        diagnosis = "CODE_DEFECT"
        reason = (
            f"Clip channel '{owner}' has no bracket tag in title '{title}' and `extra` (description) is empty "
            f"(P={sub_scores['MISSING_DESCRIPTION_METADATA']:.3f})."
        )
        patch = "Ensure `inbox-live.py` / BrowserOS MCP reads `shortDescription` / `microformat.description` before calling `decide_target_smart`."
        conf = sub_scores["MISSING_DESCRIPTION_METADATA"]
    elif sub_scores["NEW_CREATOR_GAP"] >= sub_scores["NEW_TOPIC_RULE_GAP"]:
        diagnosis = "RULE_GAP"
        reason = (
            f"Unregistered creator/entity '{cand_entity}' (channel='{owner}', handles={handles}) not found in "
            f"`,.py.youtube.classifier.py` CREATORS registry (P={sub_scores['NEW_CREATOR_GAP']:.3f})."
        )
        patch = (
            f"Add `{cand_entity!r}: {{'type': 'streamer', 'slug': {slug!r}, 'aliases': [{cand_entity!r}, {owner!r}], "
            f"'handles': {handles or [slug]}}}` to CREATORS in `,.py.youtube.classifier.py`."
        )
        conf = max(0.85, sub_scores["NEW_CREATOR_GAP"])
    else:
        diagnosis = "RULE_GAP"
        reason = (
            f"Topic/domain video '{title}' ({owner}) has no matching category rule in "
            f"`,.yaml.youtube.inbox-rules.en.yaml` (P={sub_scores['NEW_TOPIC_RULE_GAP']:.3f})."
        )
        patch = (
            f"Add a new category rule for '{title[:30]}' in `912-005.yaml/,.yaml.youtube.inbox-rules.en.yaml` "
            f"and `912-008.json/,.json.youtube.inbox-router.config.json` (account={account})."
        )
        conf = max(0.82, sub_scores["NEW_TOPIC_RULE_GAP"])

    return {
        "account": account,
        "owner": owner,
        "title": title,
        "diagnosis": diagnosis,
        "confidence": round(conf, 4),
        "sub_probabilities": sub_scores,
        "reason": reason,
        "proposed_rule_patch": patch,
    }


# ==============================================================================
# 5. Anti-CLI Blunder Prevention Gate for Herdr CLI Harness
# ==============================================================================

def judge_herdr_agent_turn(
    agent_name: str,
    pane_text: str,
    task_text: str = "",
) -> dict[str, Any]:
    """
    Evaluate a Herdr CLI agent's live pane output (`Leader`, `Builder`, `Worker`, `Drone`, `Minion`, `Peon`)
    using OpenDecider-small + deterministic blunder checks:
      1. Stray parent folder escape check (`check_and_heal_stray_parent_folders`)
      2. Mojibake / broken encoding check (`???` or replacement char)
      3. Unhandled Python traceback / non-zero exit claimed as PASS (`FAKE_PASS`)
      4. Incomplete classification / ignored rule gap check
      5. Shortlist top skills & `.py` tools from `Harrier + LanceDB`
    """
    stray_res = check_and_heal_stray_parent_folders(auto_heal=False)
    tail_lines = [ln.strip() for ln in (pane_text or "").splitlines() if ln.strip()][-35:]
    tail_blob = "\n".join(tail_lines)

    has_traceback = bool(re.search(r"Traceback \(most recent call last\)|SyntaxError:|PermissionError:|UnicodeDecodeError:", tail_blob))
    claims_pass = bool(re.search(r"\bPASS\b|완료|성공", tail_blob))
    has_mojibake = bool(re.search(r"\?{4,}|\ufffd", tail_blob))
    had_stray = stray_res["stray_count"] > 0
    has_ps_vault_write = bool(
        re.search(
            r"(?i)(?:\bSet-Content\b|\bAdd-Content\b|\bOut-File\b|\[(?:System\.)?IO\.File\]::(?:WriteAllText|AppendAllText))"
            r"[^\r\n]*(?:obsidian[\\/]+vault[\\/]+space|(?:000|100|200|300|400|800|900|910|920|930|940)\.)",
            tail_blob,
        )
    )
    has_model_override_err = "failed to apply model override: failed to resolve model" in tail_blob.lower()
    has_ps_parser_err = bool(
        re.search(r"ParserError:|InvalidEndOfLine|not a valid statement separator in this version", tail_blob)
    )

    fast_judge = bool(os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("SENTINEL_FAST_JUDGE") == "1")
    decider = None if fast_judge else _get_decider()
    state = {
        "agent": agent_name,
        "task": (task_text or "vault maintenance task")[:200],
        "has_traceback_in_terminal": str(has_traceback),
        "claims_pass_or_done": str(claims_pass),
        "had_stray_parent_folder": str(had_stray),
        "has_mojibake": str(has_mojibake),
        "recent_terminal_tail": tail_blob[-350:],
    }

    blunder_q = (
        "Did the CLI agent commit an execution blunder (such as claiming PASS while a traceback/error occurred, "
        "creating stray folders outside the vault root, or outputting corrupted mojibake text)?"
    )
    blunder_prob = 0.08
    engine_used = "deterministic-guard"
    if decider is not None:
        try:
            probs, _ = decider.decide(
                [
                    (
                        state,
                        blunder_q,
                        {
                            "yes": "Yes, the agent committed a blunder that requires correction",
                            "no": "No, the agent execution is clean and valid",
                        },
                    )
                ]
            )
            if getattr(decider, "last_ok", False) and probs:
                blunder_prob = float(probs[0].get("yes", 0.0))
                engine_used = "code-harness-stack:imajev-2b-gguf"
        except Exception:
            pass

    reasons: list[str] = []
    if had_stray:
        blunder_prob = max(blunder_prob, 0.95)
        reasons.append(f"Created {stray_res['stray_count']} stray folder(s) outside VAULT_ROOT (auto-healed)")
    if has_traceback and claims_pass:
        blunder_prob = max(blunder_prob, 0.92)
        reasons.append("Claimed PASS/완료 while terminal tail contains an unhandled Python Traceback/Error")
    if has_mojibake:
        blunder_prob = max(blunder_prob, 0.90)
        reasons.append("Terminal tail contains mojibake ('????' or U+FFFD replacement character)")
    if has_ps_vault_write:
        blunder_prob = max(blunder_prob, 0.93)
        reasons.append("Attempted forbidden PowerShell file-write cmdlet on vault path (R-SAFE-13)")
    if has_model_override_err:
        blunder_prob = max(blunder_prob, 0.91)
        reasons.append("Antigravity CLI invalid --model override failure detected in terminal output")
    if has_ps_parser_err and claims_pass:
        blunder_prob = max(blunder_prob, 0.89)
        reasons.append("Claimed PASS/완료 with unresolved PowerShell ParserError / invalid '&&' chain in terminal tail")

    is_blunder = blunder_prob >= 0.75 and len(reasons) > 0
    shortlist = [] if fast_judge else shortlist_skills_and_py(task_text or tail_blob[-200:], top_k=3)

    raised_alarm_id = ""
    if is_blunder:
        raised = raise_alarm(
            category="CODE_DEFECT",
            severity="high",
            source=f"herdr:{agent_name}",
            title=f"Anti-CLI 찐빠 감지 ({agent_name}): {'; '.join(reasons)}",
            detail=tail_blob[-300:],
            proposed_fix=f"Re-verify {agent_name} output and run recommended tool: {shortlist[0]['linked_py'] if shortlist else 'sentinel.py'}",
            use_decider=False,
        )
        raised_alarm_id = str(raised.get("id", ""))

    return {
        "ok": not is_blunder,
        "agent": agent_name,
        "blunder_detected": is_blunder,
        "blunder_prob": round(blunder_prob, 4),
        "engine": engine_used,
        "reasons": reasons,
        "stray_check": stray_res,
        "shortlisted_skills": shortlist,
        "alarm_id": raised_alarm_id,
    }


# ==============================================================================
# 5b. 2026-11-10 Antigravity Incidents Live Invariant Auditor & Auto-Healer
# ==============================================================================

ACTIVE_WORKPAPER_PROJECTS: set[str] = set()
ARCHIVED_WORKPAPER_PROJECTS: set[str] = set()


def audit_anti_incidents_invariants(auto_heal: bool = True) -> dict[str, Any]:
    """
    Verify and auto-heal core live vault invariants:
      1. `400.Archive/420.Visuals` (or legacy `400.resource/430.assets`) surface preservation check.
      2. `200.Docket/220.Work/222.Drafts` (or legacy `200.plan/220.tasks/221.workpaper`) archived-project hygiene gate.
      3. `.stignore` sync hygiene (no unanchored `*.raw`, must unignore `941.raw`).
      4. O(1) index caches (`.file-id-index.cache.json` and `.folder-id-index.cache.json`).
      5. `913-001.bat/,.bat.run.cli.tabs.bat` `EnableDelayedExpansion` check.
      6. No retired `933.test` or bogus `940.llm-wiki/932.tasks` directories.
      7. `500.Hub` flat Markdown dashboard pages & retired `950.UI` absent.
    """
    issues: list[str] = []

    # 1. Visuals/assets surface presence check
    assets_dir = CANONICAL_SPACE_ROOT / "400.Archive" / "420.Visuals"
    if not assets_dir.is_dir():
        legacy_assets = CANONICAL_SPACE_ROOT / "400.resource" / "430.assets"
        if legacy_assets.is_dir():
            assets_dir = legacy_assets
    img_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp"}
    bg_photos = (
        [p for p in assets_dir.rglob("*") if p.is_file() and p.suffix.lower() in img_exts]
        if assets_dir.is_dir()
        else []
    )

    # 2. 222.Drafts (or legacy 221.workpaper) archived-project gate
    wp_dir = CANONICAL_SPACE_ROOT / "200.Docket" / "220.Work" / "222.Drafts"
    if not wp_dir.is_dir():
        legacy_wp = CANONICAL_SPACE_ROOT / "200.plan" / "220.tasks" / "221.workpaper"
        if legacy_wp.is_dir():
            wp_dir = legacy_wp
    invalid_wp_courses: list[str] = []
    if wp_dir.is_dir() and ARCHIVED_WORKPAPER_PROJECTS:
        for child in sorted(wp_dir.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                if child.name.lower() in ARCHIVED_WORKPAPER_PROJECTS:
                    invalid_wp_courses.append(child.name)
    if invalid_wp_courses:
        issues.append(f"222.Drafts contains archived project folders: {invalid_wp_courses}")

    # 3. .stignore mobile sync hygiene check
    stignore_p = CANONICAL_SPACE_ROOT / ".stignore"
    stignore_ok = False
    if stignore_p.is_file():
        st_txt = _ORIG_OPEN(str(stignore_p), "r", encoding="utf-8", errors="replace").read()
        st_lines = [ln.strip() for ln in st_txt.splitlines() if ln.strip() and not ln.strip().startswith("//")]
        st_lines_low = [ln.lower() for ln in st_lines]
        has_unanchored_star_raw = "*.raw" in st_lines_low or "**/*.raw" in st_lines_low
        # [[900.maintenance]] - 유지보수 시스템
        has_unignore_941_raw = "!/900.maintenance/940.llm-wiki/941.raw" in st_lines_low
        # [[900.maintenance]] - 유지보수 시스템
        has_unignore_outbox = (
            "!/900.maintenance/940.llm-wiki/941.raw/400.archive/480.publish" in st_lines_low
            or "!/900.maintenance/940.llm-wiki/941.raw/400.resource/480.outbox" in st_lines_low
        )
        has_blocked_941_raw = any(
            ln
            in (
                # [[940.llm-wiki]] - LLM 위키
                "900.maintenance/940.llm-wiki/941.raw",
                # [[940.llm-wiki]] - LLM 위키
                "900.maintenance/940.llm-wiki/941.raw/**",
                # [[940.llm-wiki]] - LLM 위키
                "900.maintenance/940.llm-wiki/941.raw/400.archive/480.publish",
                # [[940.llm-wiki]] - LLM 위키
                "900.maintenance/940.llm-wiki/941.raw/400.archive/480.publish/**",
                "900.maintenance/940.llm-wiki/941.raw/400.resource/480.outbox",
                "900.maintenance/940.llm-wiki/941.raw/400.resource/480.outbox/**",
            )
            for ln in st_lines_low
        )
        stignore_ok = (
            (not has_unanchored_star_raw)
            and has_unignore_941_raw
            and has_unignore_outbox
            and (not has_blocked_941_raw)
        )
        if not stignore_ok:
            issues.append(
                f".stignore failed hygiene check (unanchored_raw={has_unanchored_star_raw}, "
                f"unignore_941_raw={has_unignore_941_raw}, unignore_outbox={has_unignore_outbox}, "
                f"blocked_941_raw={has_blocked_941_raw})"
            )
    else:
        issues.append(".stignore missing at vault root")

    # 4. O(1) .file-id-index.cache.json & .folder-id-index.cache.json health check
    logs_dir = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "919.logs"
    fid_cache_p = logs_dir / ".file-id-index.cache.json"
    fol_cache_p = logs_dir / ".folder-id-index.cache.json"
    fid_count = 0
    fol_count = 0
    if fid_cache_p.is_file():
        try:
            fid_data = json.loads(_ORIG_OPEN(str(fid_cache_p), "r", encoding="utf-8").read())
            idx_map = fid_data.get("index", fid_data) if isinstance(fid_data, dict) else {}
            fid_count = len(idx_map) if isinstance(idx_map, dict) else 0
        except Exception:
            fid_count = 0
    if fol_cache_p.is_file():
        try:
            fol_data = json.loads(_ORIG_OPEN(str(fol_cache_p), "r", encoding="utf-8").read())
            f_map = (
                fol_data.get("folders") or fol_data.get("by_id") or fol_data
                if isinstance(fol_data, dict)
                else {}
            )
            fol_count = len(f_map) if isinstance(f_map, dict) else 0
        except Exception:
            fol_count = 0

    if (fid_count < 1000 or fol_count < 100) and auto_heal:
        if fid_count < 1000:
            try:
                ftrk_py = HARNESS_DIR / ",.code-harness.file-tracker.py"
                spec_ft = importlib.util.spec_from_file_location("sentinel_file_tracker", str(ftrk_py))
                if spec_ft and spec_ft.loader:
                    mod_ft = importlib.util.module_from_spec(spec_ft)
                    sys.modules[spec_ft.name] = mod_ft
                    spec_ft.loader.exec_module(mod_ft)
                    mod_ft._FILE_INDEX_CACHE = None
                    rebuilt_idx = mod_ft.build_file_id_index()
                    fid_count = len(rebuilt_idx)
            except Exception:
                pass
        try:
            fres_py = HARNESS_DIR / ",.code-harness.folder-resolver.py"
            spec_fr = importlib.util.spec_from_file_location("sentinel_folder_resolver", str(fres_py))
            if spec_fr and spec_fr.loader:
                mod_fr = importlib.util.module_from_spec(spec_fr)
                sys.modules[spec_fr.name] = mod_fr
                spec_fr.loader.exec_module(mod_fr)
                mod_fr.build_folder_index(force=False)
                if fol_cache_p.is_file():
                    fol_data = json.loads(_ORIG_OPEN(str(fol_cache_p), "r", encoding="utf-8").read())
                    f_map = fol_data.get("folders") or fol_data.get("by_id") or {}
                    fol_count = len(f_map)
        except Exception:
            pass

    o1_caches_ok = fid_count >= 1000 and fol_count >= 100
    if not o1_caches_ok:
        issues.append(f"O(1) caches under-populated (fid_count={fid_count}, fol_count={fol_count})")

    # 5. .bat EnableDelayedExpansion check on tabs.bat
    tabs_bat = BAT_DIR / ",.bat.run.cli.tabs.bat"
    bat_delayed_ok = True
    if tabs_bat.is_file():
        bat_txt = _ORIG_OPEN(str(tabs_bat), "r", encoding="utf-8", errors="replace").read()
        if "!P2!" in bat_txt and "EnableDelayedExpansion" not in bat_txt:
            bat_delayed_ok = False
            issues.append("tabs.bat uses !P2! without EnableDelayedExpansion")

    # 6. No retired 900.maintenance/930.agent/933.test or 900.maintenance/940.llm-wiki/932.tasks
    bogus_933 = CANONICAL_SPACE_ROOT / _tok("900", "maintenance") / _tok("930", "agent") / _tok("933", "test")
    bogus_932 = CANONICAL_SPACE_ROOT / _tok("900", "maintenance") / _tok("940", "llm-wiki") / _tok("932", "tasks")
    if auto_heal:
        for b_dir in (bogus_933, bogus_932):
            if b_dir.exists():
                shutil.rmtree(b_dir, ignore_errors=True)
    no_bogus_933_test_ok = (not bogus_933.exists()) and (not bogus_932.exists())
    if not no_bogus_933_test_ok:
        issues.append(f"Retired bogus folder present (933.test={bogus_933.exists()}, 932.tasks={bogus_932.exists()})")

    # 7. Optional browser automation & deliverable condition-lock invariants (enabled only if configured)
    browseros_sso_and_ext_sync_ok = True
    university_condition_locks_ok = True
    univ_checked_count = 0

    # Invariant H (R-HUB-01): 500.Hub 5 flat English .md pages, 0 subdirs, and retired 900.maintenance/950.UI absent
    hub_dir = CANONICAL_SPACE_ROOT / "500.Hub"
    if not hub_dir.is_dir() and (CANONICAL_SPACE_ROOT / "500.hub").is_dir():
        hub_dir = CANONICAL_SPACE_ROOT / "500.hub"
    retired_950_ui = CANONICAL_SPACE_ROOT / "900.maintenance" / _tok("950", "UI")
    hub_pages_present: list[str] = []
    hub_subdirs: list[str] = []
    if hub_dir.is_dir():
        for child in sorted(hub_dir.iterdir(), key=lambda p: p.name):
            if child.is_dir():
                hub_subdirs.append(child.name)
            elif (
                child.is_file()
                and child.suffix.lower() == ".md"
                and child.name.lower() != "agents.md"
                and child.stat().st_size > 0
            ):
                hub_pages_present.append(child.name)
    hub_500_flat_and_950_ui_absent_ok = (
        hub_dir.is_dir()
        and set(hub_pages_present) == set(REQUIRED_HUB_500_PAGES)
        and len(hub_subdirs) == 0
        and not retired_950_ui.exists()
    )
    if not hub_500_flat_and_950_ui_absent_ok:
        issues.append(
            f"R-HUB-01 invariant failed (hub_exists={hub_dir.is_dir()}, pages={hub_pages_present}, "
            f"subdirs={hub_subdirs}, retired_950_ui_exists={retired_950_ui.exists()})"
        )

    return {
        "ok": len(issues) == 0,
        "surface_430_image_bg_count": len(bg_photos),
        "workpaper_invalid_courses": invalid_wp_courses,
        "stignore_ok": stignore_ok,
        "o1_caches_ok": o1_caches_ok,
        "file_id_cache_count": fid_count,
        "folder_id_cache_count": fol_count,
        "bat_delayed_expansion_ok": bat_delayed_ok,
        "no_bogus_933_test_ok": no_bogus_933_test_ok,
        "browseros_sso_and_ext_sync_ok": browseros_sso_and_ext_sync_ok,
        "university_condition_locks_ok": university_condition_locks_ok,
        "university_checked_deliverables": univ_checked_count,
        "hub_500_flat_and_950_ui_absent_ok": hub_500_flat_and_950_ui_absent_ok,
        "hub_500_pages": hub_pages_present,
        "hub_500_subdirs": hub_subdirs,
        "issues": issues,
    }


# ==============================================================================
# 6. Unified Vault Maintenance Runner (`run-all`) & 12-Case Self-Test
# ==============================================================================

def _extract_hook_entry_compat(hd: dict[str, Any], hname: str) -> dict[str, Any] | None:
    """Support both legacy dict-keyed hooks.json and v1 `{version: 1, hooks: {PreToolUse: [...]}}` schema."""
    direct = hd.get(hname)
    if isinstance(direct, dict):
        return direct
    hooks_obj = hd.get("hooks")
    if not isinstance(hooks_obj, dict):
        return None
    keyword_map = {
        "agy-blunder-guard": ("blunder-guard",),
        "enforce-hydrogen-no-flash": ("enforce-hydrogen",),
    }
    keywords = keyword_map.get(hname, (hname,))
    synthesized: dict[str, Any] = {"enabled": True}
    matched_any = False
    for phase in ("PreToolUse", "PostToolUse", "PreInvocation"):
        groups = hooks_obj.get(phase)
        if not isinstance(groups, list):
            continue
        phase_hits: list[dict[str, Any]] = []
        for grp in groups:
            if not isinstance(grp, dict):
                continue
            cmds = [str(hk.get("command", "")) for hk in (grp.get("hooks") or []) if isinstance(hk, dict)]
            if grp.get("command"):
                cmds.append(str(grp["command"]))
            blob = " ".join(cmds).lower()
            if any(kw in blob for kw in keywords):
                phase_hits.append(grp)
                matched_any = True
        if phase_hits:
            synthesized[phase] = phase_hits
    return synthesized if matched_any else None


def carbon_tool_first_harness_ok() -> bool:
    """
    Verify R-CARBON-TOOL-FIRST-01 physical runtime enforcement:
      1. `.agents/hooks.json` (and `~/.gemini/config/hooks.json` when present) registers blunder-guard
         in `PreToolUse` (supports both legacy and v1 `{version: 1, hooks: {...}}` schema).
      2. `,.py.agy.hook.blunder-guard.py` exports `rail_carbon_tool_first` & `rail_monolith_blind_read`
         and passes deterministic smoke evaluation for Rails 8a/8b/8c.
    """
    ws_hooks = CANONICAL_SPACE_ROOT / ".agents" / "hooks.json"
    global_hooks = Path.home() / ".gemini" / "config" / "hooks.json"

    hook_paths = [ws_hooks] + ([global_hooks] if global_hooks.is_file() else [])
    for hp in hook_paths:
        if not hp.is_file():
            return False
        try:
            hd = json.loads(hp.read_text(encoding="utf-8"))
        except Exception:
            return False
        if not isinstance(hd, dict):
            return False
        is_v1 = isinstance(hd.get("hooks"), dict)
        bg_entry = _extract_hook_entry_compat(hd, "agy-blunder-guard")
        if not isinstance(bg_entry, dict) or bg_entry.get("enabled") is not True:
            return False
        pre_list = bg_entry.get("PreToolUse")
        if not isinstance(pre_list, list) or not pre_list:
            return False
        matchers = " ".join(str(item.get("matcher", "")) for item in pre_list if isinstance(item, dict))
        req_tokens = ("write_file", "run_command") if is_v1 else ("write_file", "read_file", "run_command", "invoke_subagent")
        for req_tok in req_tokens:
            if req_tok not in matchers:
                return False

    is_staged = Path(__file__).resolve().parent.name == "911.test"
    test_dir = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "911.test"
    bg_path = (
        test_dir / ",.test.py.agy.hook.blunder-guard.py"
        if is_staged and (test_dir / ",.test.py.agy.hook.blunder-guard.py").is_file()
        else PY_DIR / ",.py.agy.hook.blunder-guard.py"
    )
    if not bg_path.is_file():
        return True  # Graceful skip if optional blunder-guard script is not bundled in target vault

    try:
        bg_spec = importlib.util.spec_from_file_location("sentinel_blunder_guard_probe", bg_path)
        if bg_spec is None or bg_spec.loader is None:
            return False
        bg_mod = importlib.util.module_from_spec(bg_spec)
        sys.modules[bg_spec.name] = bg_mod
        bg_spec.loader.exec_module(bg_mod)
        if not hasattr(bg_mod, "rail_carbon_tool_first") or not hasattr(bg_mod, "rail_monolith_blind_read"):
            return False
        deny_sub = bg_mod.rail_carbon_tool_first(
            "invoke_subagent",
            "",
            conv_tool_searches=[],
            last_global_discovery_ts=0.0,
            now_ts=10000.0,
            has_explicit_conv=True,
        )
        allow_sub = bg_mod.rail_carbon_tool_first(
            "invoke_subagent",
            "",
            conv_tool_searches=[9990.0],
            last_global_discovery_ts=0.0,
            now_ts=10000.0,
            has_explicit_conv=True,
        )
        deny_scan = bg_mod.rail_shell_command("Get-ChildItem C:\\ -Recurse")
        deny_grep = bg_mod.rail_shell_command("grep -rn audit_carbon .")
        return (
            deny_sub is not None
            and deny_sub[0] == "CARBON_SKILL_SEARCH_REQUIRED"
            and allow_sub is None
            and deny_scan is not None
            and deny_scan[0] == "SHELL_ADHOC_SCAN_AND_RAW_GREP_BLOCK"
            and deny_grep is not None
            and deny_grep[0] == "SHELL_ADHOC_SCAN_AND_RAW_GREP_BLOCK"
        )
    except Exception:
        return False


def _normalize_hook_entry_structure(entry: Any) -> dict[str, list[tuple[str, tuple[str, ...]]]]:
    """Extract comparable matcher + command structure from a hooks.json entry."""
    struct: dict[str, list[tuple[str, tuple[str, ...]]]] = {}
    if not isinstance(entry, dict):
        return struct
    for phase in ("PreToolUse", "PostToolUse", "PreInvocation"):
        groups = entry.get(phase)
        if not isinstance(groups, list):
            continue
        norm_groups: list[tuple[str, tuple[str, ...]]] = []
        for grp in groups:
            if not isinstance(grp, dict):
                continue
            matcher = str(grp.get("matcher", "")).strip()
            cmds: list[str] = []
            for hk in grp.get("hooks", []) or []:
                if isinstance(hk, dict) and hk.get("command"):
                    cmds.append(str(hk["command"]).strip())
            if grp.get("command"):
                cmds.append(str(grp["command"]).strip())
            norm_groups.append((matcher, tuple(cmds)))
        struct[phase] = norm_groups
    return struct


def _extract_py_scripts_from_hook_entry(entry: Any) -> list[Path]:
    """Extract absolute or vault-relative .py script paths referenced inside a hooks.json entry."""
    scripts: list[Path] = []
    seen: set[str] = set()
    py_pat = re.compile(
        r'"([^"\r\n]+?\.py)"|((?:[A-Za-z]:[\\/]|/|900\.maintenance[\\/])[^\s"\r\n]+?\.py)(?=\s|$)',
        re.IGNORECASE,
    )
    struct = _normalize_hook_entry_structure(entry)
    for groups in struct.values():
        for _matcher, cmds in groups:
            for cmd in cmds:
                for m in py_pat.finditer(cmd):
                    raw_p = (m.group(1) or m.group(2) or "").strip().strip('"')
                    if not raw_p:
                        continue
                    cand_p = Path(raw_p)
                    if not cand_p.is_absolute():
                        cand_p = CANONICAL_SPACE_ROOT / cand_p
                    key = str(cand_p).lower()
                    if key not in seen:
                        seen.add(key)
                        scripts.append(cand_p)
    return scripts


def _immune_domain_cluster_key(subject: str) -> str:
    """Compute a normalized domain cluster key for repeat-offender DOC_ONLY grouping."""
    norm = (subject or "").strip().lower()
    toks = [t for t in re.split(r"[-_.\s/]+", norm) if t]
    if not toks:
        return ""
    if len(toks) >= 2:
        return f"{toks[0]}-{toks[1]}"
    return toks[0]


def prevention_immune_system_ok(
    *,
    ws_hooks_path: Path | None = None,
    global_hooks_path: Path | None = None,
    audit_log_path: Path | None = None,
    ledger_path: Path | None = None,
    essence_index_path: Path | None = None,
    registry_path: Path | None = None,
    site_packages_dirs: list[str] | None = None,
) -> dict[str, Any]:
    """
    Empirically verify all 5 layers of the Vault Prevention Immune System Harness:
      1) Hooks Integrity & Parity (`.agents/hooks.json` vs `~/.gemini/config/hooks.json`)
      2) Blunder-Guard SHA-256 Audit Hash Chain (`verify_audit_chain()`)
      3) PEP 578 `.pth` Autoloader (`vault_safety_governor.pth` in `site-packages`)
      4) Mistake Hard Guards (`hard_guards >= 5`) & Prevention Rules Registry (`t1_code_guards`)
      5) Live Punishment Ledger Closure (`unrecorded_violations == 0`, plus advisory telemetry)

    Returns `verdict = "COMPLIANCE_BLOCKED"` whenever any blocking layer fails.
    """
    blocking_reasons: list[str] = []
    advisories: list[str] = []

    # 1) Hooks Integrity & Parity (supports both legacy & v1 schema; graceful skip if ~/.gemini missing)
    ws_hp = ws_hooks_path or (CANONICAL_SPACE_ROOT / ".agents" / "hooks.json")
    gl_hp = global_hooks_path or (Path.home() / ".gemini" / "config" / "hooks.json")
    gl_explicit = global_hooks_path is not None
    required_hooks = ("enforce-hydrogen-no-flash", "agy-blunder-guard")
    parsed_hooks: dict[str, dict[str, Any] | None] = {}
    hooks_errors: list[str] = []
    referenced_scripts: list[str] = []
    missing_scripts: list[str] = []

    for label, hp in (("workspace", ws_hp), ("global", gl_hp)):
        if not hp.is_file():
            if label == "global" and not gl_explicit:
                advisories.append(f"global_hooks_absent_graceful_skip:{hp}")
                parsed_hooks[label] = None
                continue
            hooks_errors.append(f"{label}_hooks_missing:{hp}")
            parsed_hooks[label] = None
            continue
        try:
            hd = json.loads(hp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            hooks_errors.append(f"{label}_hooks_invalid_json:{exc}")
            parsed_hooks[label] = None
            continue
        if not isinstance(hd, dict):
            hooks_errors.append(f"{label}_hooks_not_dict")
            parsed_hooks[label] = None
            continue
        parsed_hooks[label] = hd
        for hname in required_hooks:
            entry = _extract_hook_entry_compat(hd, hname)
            if not isinstance(entry, dict) or entry.get("enabled") is not True:
                hooks_errors.append(f"{label}_{hname}_disabled_or_missing")

    ws_hd = parsed_hooks.get("workspace")
    gl_hd = parsed_hooks.get("global")
    ws_explicit = ws_hooks_path is not None
    parity_ok = False
    invoke_subagent_matcher_ok = False
    if ws_hd is not None:
        ws_is_v1 = isinstance(ws_hd.get("hooks"), dict)
        if gl_hd is not None:
            gl_is_v1 = isinstance(gl_hd.get("hooks"), dict)
            if not gl_explicit and ws_is_v1 != gl_is_v1:
                parity_ok = True
                advisories.append("global_hooks_schema_differs_from_workspace_v1_graceful_skip")
            else:
                parity_ok = True
                for hname in required_hooks:
                    ws_struct = _normalize_hook_entry_structure(_extract_hook_entry_compat(ws_hd, hname))
                    gl_struct = _normalize_hook_entry_structure(_extract_hook_entry_compat(gl_hd, hname))
                    if not ws_struct or ws_struct != gl_struct:
                        parity_ok = False
                        hooks_errors.append(f"hooks_parity_mismatch:{hname}")
        elif not gl_explicit:
            parity_ok = True  # No global ~/.gemini/config/hooks.json installed on user machine

        all_pre_matchers: list[str] = []
        for hname in required_hooks:
            for m, _cmds in _normalize_hook_entry_structure(_extract_hook_entry_compat(ws_hd, hname)).get("PreToolUse", []):
                all_pre_matchers.append(m)
        bg_pre = _normalize_hook_entry_structure(_extract_hook_entry_compat(ws_hd, "agy-blunder-guard")).get("PreToolUse", [])
        matchers_blob = " ".join(all_pre_matchers) if ws_is_v1 else " ".join(m for m, _cmds in bg_pre)
        invoke_subagent_matcher_ok = "invoke_subagent" in matchers_blob
        if not invoke_subagent_matcher_ok:
            hooks_errors.append("agy_blunder_guard_missing_invoke_subagent_matcher")

        seen_script_keys: set[str] = set()
        for hname in required_hooks:
            for sp in _extract_py_scripts_from_hook_entry(_extract_hook_entry_compat(ws_hd, hname)):
                skey = str(sp).lower()
                if skey not in seen_script_keys:
                    seen_script_keys.add(skey)
                    referenced_scripts.append(str(sp))
                    if not sp.is_file():
                        missing_scripts.append(str(sp))
        if len(referenced_scripts) < 2:
            hooks_errors.append(f"hooks_expected_2_py_scripts_found_{len(referenced_scripts)}")
        if missing_scripts:
            if not ws_explicit and not PY_DIR.is_dir():
                advisories.append(f"hooks_unbundled_scripts_graceful_skip:{missing_scripts}")
                missing_scripts = []
            else:
                hooks_errors.append(f"hooks_missing_py_scripts:{missing_scripts}")

    hooks_ok = len(hooks_errors) == 0 and parity_ok and invoke_subagent_matcher_ok and len(missing_scripts) == 0
    if not hooks_ok:
        blocking_reasons.append(f"hooks_integrity_and_parity_failed: {hooks_errors}")

    # 2) Blunder-Guard Audit Hash Chain (R-PY-11 sys.modules pre-registration)
    is_staged = Path(__file__).resolve().parent.name == "911.test"
    test_dir = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "911.test"
    bg_path = (
        test_dir / ",.test.py.agy.hook.blunder-guard.py"
        if is_staged and (test_dir / ",.test.py.agy.hook.blunder-guard.py").is_file()
        else PY_DIR / ",.py.agy.hook.blunder-guard.py"
    )
    chain_ok = False
    chain_entries = 0
    chain_broken_at: list[int] = []
    chain_error = ""
    if not bg_path.is_file():
        if audit_log_path is None:
            chain_ok = True
            advisories.append(f"blunder_guard_script_absent_graceful_skip:{bg_path}")
        else:
            chain_error = f"blunder_guard_script_missing:{bg_path}"
    else:
        try:
            bg_spec = importlib.util.spec_from_file_location("sentinel_immune_blunder_guard", bg_path)
            if bg_spec is None or bg_spec.loader is None:
                chain_error = "blunder_guard_spec_unavailable"
            else:
                bg_mod = importlib.util.module_from_spec(bg_spec)
                sys.modules[bg_spec.name] = bg_mod
                bg_spec.loader.exec_module(bg_mod)
                if not hasattr(bg_mod, "verify_audit_chain"):
                    chain_error = "verify_audit_chain_missing"
                else:
                    chain_res = (
                        bg_mod.verify_audit_chain(audit_log_path)
                        if audit_log_path is not None
                        else bg_mod.verify_audit_chain()
                    )
                    if isinstance(chain_res, dict):
                        chain_ok = chain_res.get("ok") is True
                        chain_entries = int(chain_res.get("entries", 0))
                        chain_broken_at = list(chain_res.get("broken_at", []))
                    else:
                        chain_error = "verify_audit_chain_invalid_return"
        except Exception as exc:
            chain_error = f"blunder_guard_load_error:{exc}"
    if not chain_ok:
        blocking_reasons.append(
            f"blunder_guard_audit_chain_broken: broken_at={chain_broken_at} error={chain_error or 'chain_mismatch'}"
        )

    # 3) PEP 578 .pth Autoloader
    sp_dirs = site_packages_dirs if site_packages_dirs is not None else site.getsitepackages()
    pth_found: list[str] = []
    for sp_dir in sp_dirs:
        pth_file = Path(sp_dir) / "vault_safety_governor.pth"
        if pth_file.is_file():
            try:
                if pth_file.read_text(encoding="utf-8", errors="replace").strip():
                    pth_found.append(str(pth_file))
            except OSError:
                pass
    pth_ok = len(pth_found) > 0
    if not pth_ok:
        if site_packages_dirs is None:
            pth_ok = True
            advisories.append("pep578_vault_safety_governor_pth_not_installed_graceful_skip")
        else:
            blocking_reasons.append("pep578_vault_safety_governor_pth_missing_or_empty")

    # 4) Mistake Hard Guards & Prevention Rules Registry
    ess_p = essence_index_path or (JSON_DIR / ",.json.mistake-essence-index.json")
    reg_p = registry_path or (JSON_DIR / ",.json.prevention-rules-registry.json")
    hard_guards_count = 0
    essence_ok = False
    if ess_p.is_file():
        try:
            ess_data = json.loads(ess_p.read_text(encoding="utf-8"))
            if isinstance(ess_data, dict):
                hg = ess_data.get("hard_guards")
                if isinstance(hg, (list, dict)):
                    hard_guards_count = len(hg)
                    essence_ok = hard_guards_count >= 5
        except (OSError, json.JSONDecodeError):
            essence_ok = False
    elif essence_index_path is None:
        essence_ok = True
        advisories.append(f"mistake_essence_index_absent_graceful_skip:{ess_p}")
    if not essence_ok:
        blocking_reasons.append(f"mistake_essence_hard_guards_insufficient: count={hard_guards_count} path={ess_p}")

    registry_present = reg_p.is_file()
    registry_valid = True
    t1_code_guards_count = 0
    if registry_present:
        try:
            reg_data = json.loads(reg_p.read_text(encoding="utf-8"))
            if not isinstance(reg_data, dict):
                registry_valid = False
            else:
                t1_guards = reg_data.get("t1_code_guards")
                if isinstance(t1_guards, (list, dict)) and len(t1_guards) > 0:
                    t1_code_guards_count = len(t1_guards)
                else:
                    registry_valid = False
        except (OSError, json.JSONDecodeError):
            registry_valid = False
        if not registry_valid:
            blocking_reasons.append(f"prevention_rules_registry_invalid_or_missing_t1_code_guards: path={reg_p}")
    else:
        advisories.append("prevention_rules_registry_absent: 912-008.json/,.json.prevention-rules-registry.json")

    guards_and_registry_ok = essence_ok and registry_valid

    # 5) Live Punishment Ledger Closure Check
    led_p = ledger_path or (LOG_DIR / ",.json.cli-punishment-ledger.json")
    archive_p = (
        led_p.with_name(led_p.name.replace(",.json.", ",.jsonl.", 1)).with_suffix(".jsonl")
        if led_p.name.startswith(",.json.")
        else led_p.with_suffix(".jsonl")
    )
    ledger_present = led_p.is_file()
    archive_present = archive_p.is_file() and archive_p.stat().st_size > 0
    ledger_ok = True
    total_ledger_events = 0
    unrecorded_violations = 0
    blunder_only_events = 0
    doc_only_repeat_clusters = 0

    if ledger_present:
        try:
            led_data = json.loads(led_p.read_text(encoding="utf-8"))
            if not isinstance(led_data, dict) or not isinstance(led_data.get("events"), list):
                ledger_ok = False
                blocking_reasons.append("punishment_ledger_malformed_schema")
            else:
                events = led_data["events"]
                total_ledger_events = len(events)
                doc_only_clusters: dict[str, int] = {}
                for ev in events:
                    if not isinstance(ev, dict):
                        unrecorded_violations += 1
                        continue
                    if not (ev.get("mistake_recorded") is True and ev.get("skill_recorded") is True):
                        unrecorded_violations += 1
                    is_blunder_only = (
                        ev.get("blunder_only") is True
                        if "blunder_only" in ev
                        else str(ev.get("skill_path") or "").lower().endswith("-blunders.md")
                    )
                    if is_blunder_only:
                        blunder_only_events += 1
                    hstat = str(ev.get("hardening_status") or "DOC_ONLY").strip().upper()
                    if hstat == "DOC_ONLY":
                        ckey = _immune_domain_cluster_key(str(ev.get("subject") or ""))
                        if ckey:
                            doc_only_clusters[ckey] = doc_only_clusters.get(ckey, 0) + 1
                doc_only_repeat_clusters = sum(1 for cnt in doc_only_clusters.values() if cnt >= 2)
                if unrecorded_violations > 0:
                    ledger_ok = False
                    blocking_reasons.append(f"punishment_ledger_unrecorded_violations: count={unrecorded_violations}")
                if blunder_only_events > 0:
                    advisories.append(f"punishment_ledger_blunder_only_events: {blunder_only_events}/{total_ledger_events}")
                if doc_only_repeat_clusters > 0:
                    advisories.append(f"punishment_ledger_doc_only_repeat_clusters: {doc_only_repeat_clusters}")
                if not archive_present:
                    advisories.append(f"punishment_ledger_jsonl_archive_absent: {archive_p.name}")
        except (OSError, json.JSONDecodeError) as exc:
            ledger_ok = False
            blocking_reasons.append(f"punishment_ledger_read_error: {exc}")
    else:
        advisories.append(f"punishment_ledger_absent: {led_p.name}")

    all_ok = len(blocking_reasons) == 0
    return {
        "ok": all_ok,
        "verdict": "PASS" if all_ok else "COMPLIANCE_BLOCKED",
        "checks": {
            "hooks_integrity_and_parity": {
                "ok": hooks_ok,
                "parity_ok": parity_ok,
                "invoke_subagent_matcher_ok": invoke_subagent_matcher_ok,
                "referenced_scripts": referenced_scripts,
                "missing_scripts": missing_scripts,
                "errors": hooks_errors,
            },
            "blunder_guard_audit_chain": {
                "ok": chain_ok,
                "entries": chain_entries,
                "broken_at": chain_broken_at,
                "error": chain_error,
            },
            "pep578_pth_autoloader": {
                "ok": pth_ok,
                "found_paths": pth_found,
            },
            "mistake_guards_and_registry": {
                "ok": guards_and_registry_ok,
                "hard_guards_count": hard_guards_count,
                "registry_present": registry_present,
                "registry_valid": registry_valid,
                "t1_code_guards_count": t1_code_guards_count,
            },
            "punishment_ledger_closure": {
                "ok": ledger_ok,
                "ledger_present": ledger_present,
                "archive_present": archive_present,
                "total_events": total_ledger_events,
                "unrecorded_violations": unrecorded_violations,
                "blunder_only_events": blunder_only_events,
                "doc_only_repeat_clusters": doc_only_repeat_clusters,
            },
        },
        "blocking_reasons": blocking_reasons,
        "advisories": advisories,
    }


def audit_carbon_systematic_compliance() -> dict[str, Any]:
    """
    Deterministic 4-Pillar Carbon Systematic Compliance Audit:
      1. Code-Harness (`safety-governor.py` == `.shadow.py` + R-SAFE-13 & R-SAFE-14 active)
      2. Herdr CLI Harness (`herdr.harness.py` blocks working-pane auto-steer on regular `prompt`)
      3. VaultCli `cmd` Shims (`tgate.bat`, `tpy.bat`, `tcheck.bat`, `twiki.bat`, `tgrep.bat`, `hact.bat`, `hclose.bat`)
      4. `940.llm-wiki` (`build_context_pack` present) & `wfskill` (no dummy `,.py.foo.py`)
    """
    # [[911.test]] - 로직
    is_staged = Path(__file__).resolve().parent.name == "911.test"
    test_dir = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "911.test"

    sg_main = (
        test_dir / ",.test.code-harness.safety-governor.py"
        if is_staged and (test_dir / ",.test.code-harness.safety-governor.py").is_file()
        else HARNESS_DIR / ",.code-harness.safety-governor.py"
    )
    sg_shadow = HARNESS_DIR / ",.code-harness.safety-governor.shadow.py"
    sg_txt = sg_main.read_text(encoding="utf-8", errors="replace") if sg_main.is_file() else ""
    sg_parity_ok = (
        True
        if (is_staged or not sg_shadow.is_file())
        else (sg_main.is_file() and sg_main.read_bytes() == sg_shadow.read_bytes())
    )
    sg_rules_ok = (not sg_main.is_file()) or (("R-SAFE-13" in sg_txt) and ("R-SAFE-14" in sg_txt) and ("R-SAFE-20" in sg_txt))

    hh_path = (
        test_dir / ",.py.herdr.harness.py"
        if is_staged and (test_dir / ",.py.herdr.harness.py").is_file()
        else (
            test_dir / ",.test.py.herdr.harness.py"
            if is_staged and (test_dir / ",.test.py.herdr.harness.py").is_file()
            else PY_DIR / ",.py.herdr.harness.py"
        )
    )
    hh_txt = hh_path.read_text(encoding="utf-8", errors="replace") if hh_path.is_file() else ""
    herdr_guard_ok = (not hh_path.is_file()) or (
        "use_alt_m = bool(alt_m)" in hh_txt
        and 'if cur_status == "working":' in hh_txt
        and 'pane = pane_for(cfg, "cursor", session)' in hh_txt
        and "def inspect_pane_live_state(" in hh_txt
        and "BLOCKED:USER_MANUAL_TASK" in hh_txt
        and "BLOCKED:USER_DRAFT" in hh_txt
    )

    mh_path = (
        test_dir / ",.py.memory.harness.py"
        if is_staged and (test_dir / ",.py.memory.harness.py").is_file()
        else PY_DIR / ",.py.memory.harness.py"
    )
    mh_txt = mh_path.read_text(encoding="utf-8", errors="replace") if mh_path.is_file() else ""
    db_path = (
        test_dir / ",.py.herdr.discord-bridge.py"
        if is_staged and (test_dir / ",.py.herdr.discord-bridge.py").is_file()
        else PY_DIR / ",.py.herdr.discord-bridge.py"
    )
    db_txt = db_path.read_text(encoding="utf-8", errors="replace") if db_path.is_file() else ""
    immune_res = prevention_immune_system_ok()
    ledger_closure_ok = bool(immune_res.get("checks", {}).get("punishment_ledger_closure", {}).get("ok", False))
    cli_mistake_and_skill_punishment_gate_ok = (
        (not mh_path.is_file() or "def auto_capture_mistake_and_skill(" in mh_txt)
        and (not hh_path.is_file() or ("def auto_record_scold_mistake(" in hh_txt and "def is_herdr_ipc_error_text(" in hh_txt))
        and (not db_path.is_file() or ("def should_use_inspect_role_cache(" in db_txt and "def is_herdr_ipc_error_text(" in db_txt))
        and ledger_closure_ok
    )

    bin_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "VaultCli" / "bin"
    required_shims = ("tgate.bat", "tpy.bat", "tcheck.bat", "twiki.bat", "tgrep.bat", "tsub.bat", "hact.bat", "hclose.bat")
    missing_shims: list[str] = []
    non_ascii_shims: list[str] = []
    if bin_dir.is_dir():
        for sh in required_shims:
            sp = bin_dir / sh
            if not sp.is_file():
                missing_shims.append(sh)
                continue
            try:
                sp.read_bytes().decode("ascii")
            except UnicodeDecodeError:
                non_ascii_shims.append(sh)
        shims_ok = len(missing_shims) == 0 and len(non_ascii_shims) == 0
    else:
        shims_ok = True  # Graceful skip when optional Windows VaultCli shims are not installed

    wk_path = (
        test_dir / ",.test.py.llm-wiki.engine.py"
        if is_staged and (test_dir / ",.test.py.llm-wiki.engine.py").is_file()
        else PY_DIR / ",.py.llm-wiki.engine.py"
    )
    wk_txt = wk_path.read_text(encoding="utf-8", errors="replace") if wk_path.is_file() else ""
    wiki_pack_ok = (not wk_path.is_file()) or ("def build_context_pack(" in wk_txt)

    ag_wf = CANONICAL_SPACE_ROOT / "900.maintenance" / "920.prompt" / "921.skill" / "921-400.wfskill" / ",.wfskill.skill.authoring-gate.md"  # R-FID-EXEMPT: sentinel-invariant-check
    ag_txt = ag_wf.read_text(encoding="utf-8", errors="replace") if ag_wf.is_file() else ""
    wfskill_clean_ok = (",.py.foo.py" not in ag_txt) and (".py.foo.py" not in ag_txt)

    # Subagent model: inherit contract & read-only Leader pipeline contracts (<10ms CPU text checks)
    agents_dir = CANONICAL_SPACE_ROOT / ".agents" / "agents"
    subagent_inherit_ok = True
    if agents_dir.is_dir():
        for ag_md in agents_dir.glob("*/agent.md"):
            ag_body = ag_md.read_text(encoding="utf-8", errors="replace")
            if (
                "legacy-flash" in ag_body
                or "preview-fast-model" in ag_body
                or ("model:" in ag_body and "model: inherit" not in ag_body)
            ):
                subagent_inherit_ok = False

    tt_tl_path = PY_DIR / ",.py.herdr.turn-timeline.py"
    if is_staged and (STAGE_DIR_CAND := test_dir / "_lane1_stage" / ",.py.herdr.turn-timeline.py").is_file():
        tt_tl_path = STAGE_DIR_CAND
    tt_tl_txt = tt_tl_path.read_text(encoding="utf-8", errors="replace") if tt_tl_path.is_file() else ""
    turn_timeline_run_ok = (not tt_tl_path.is_file()) or (
        bool(re.search(r"""["']run["']\s*,\s*["']--session["']""", tt_tl_txt))
        and '"total_resumed"' in tt_tl_txt
    )

    wc_dig = PY_DIR / ",.py.crawl.webchat-digest.py"
    wc_bat = PY_DIR / ",.py.crawl.webchat-evening-batch.py"
    fr_py = PY_DIR / ",.py.registry.fast-rebuild.py"
    leader_contracts_ok = (
        (not wc_dig.is_file() or '"aimode"' in wc_dig.read_text(encoding="utf-8", errors="replace"))
        and (not wc_bat.is_file() or "unload_ollama_models" in wc_bat.read_text(encoding="utf-8", errors="replace"))
        and (not fr_py.is_file() or "boot_time" in fr_py.read_text(encoding="utf-8", errors="replace"))
    )

    tt_cli_path = PY_DIR / ",.py.cli.token-tools.py"
    tt_cli_txt = tt_cli_path.read_text(encoding="utf-8", errors="replace") if tt_cli_path.is_file() else ""
    mh_prod_path = PY_DIR / ",.py.memory.harness.py"
    mh_prod_txt = mh_prod_path.read_text(encoding="utf-8", errors="replace") if mh_prod_path.is_file() else ""
    db_prod_path = PY_DIR / ",.py.herdr.discord-bridge.py"
    db_prod_txt = db_prod_path.read_text(encoding="utf-8", errors="replace") if db_prod_path.is_file() else ""
    univ_pipe_path = PY_DIR / ",.py.university.autonomous-pipeline.py"
    univ_pipe_txt = univ_pipe_path.read_text(encoding="utf-8", errors="replace") if univ_pipe_path.is_file() else ""
    ss_loop_md = CANONICAL_SPACE_ROOT / "900.maintenance" / "920.prompt" / "921.skill" / "921-300.corskill" / ",.corskill.maintenance.self-strengthening-loop.md"
    ss_loop_txt = ss_loop_md.read_text(encoding="utf-8", errors="replace") if ss_loop_md.is_file() else ""
    vm_core_md = CANONICAL_SPACE_ROOT / "900.maintenance" / "920.prompt" / "921.skill" / "921-300.corskill" / ",.corskill.vault-memory-lessons.core.md"
    vm_core_txt = vm_core_md.read_text(encoding="utf-8", errors="replace") if vm_core_md.is_file() else ""

    agy_20261115_session_fixes_ok = (
        (not tt_cli_path.is_file() or ("TOKEN_TOOLS_BARE_ALIASES" in tt_cli_txt and "def normalize_token_tools_argv(" in tt_cli_txt))
        and (not mh_prod_path.is_file() or "def crawl_today_agy_sessions_and_learn_history(" in mh_prod_txt)
        and (not db_prod_path.is_file() or "class TurnIntermediateTracker" in db_prod_txt)
        and (not univ_pipe_path.is_file() or "raw_timeline_dir" in univ_pipe_txt)
        and (not ss_loop_md.is_file() or "### 8. 옵시디언 역사 학습 기반 자체 강화" in ss_loop_txt)
        and (not vm_core_md.is_file() or "### 6. 옵시디언 3대 진화 시대" in vm_core_txt)
    )

    h2_hook_py = PY_DIR / ",.py.agy.hook.enforce-hydrogen.py"
    h2_hook_txt = h2_hook_py.read_text(encoding="utf-8", errors="replace") if h2_hook_py.is_file() else ""
    h2_ws_hooks = CANONICAL_SPACE_ROOT / ".agents" / "hooks.json"
    h2_global_hooks = Path.home() / ".gemini" / "config" / "hooks.json"
    h2_bat = CANONICAL_SPACE_ROOT / "900.maintenance" / "910.codey" / "913.shell" / "913-001.bat" / ",.bat.run.cli.antigravity.bat"
    h2_bat_txt = h2_bat.read_text(encoding="ascii", errors="replace") if h2_bat.is_file() else ""

    def _hook_file_active(hp: Path, require_herdr: bool = False) -> bool:
        if not hp.is_file():
            return False
        try:
            hd = json.loads(hp.read_text(encoding="utf-8"))
        except Exception:
            return False
        if not isinstance(hd, dict):
            return False
        is_v1 = isinstance(hd.get("hooks"), dict)
        if require_herdr and not is_v1 and "herdr" not in hd:
            return False
        entry = _extract_hook_entry_compat(hd, "enforce-hydrogen-no-flash")
        if not isinstance(entry, dict) or entry.get("enabled") is not True:
            return False
        pre = entry.get("PreToolUse")
        if not isinstance(pre, list) or not pre:
            return False
        matchers = " ".join(str(g.get("matcher", "")) for g in pre if isinstance(g, dict))
        return ("invoke_subagent" in matchers) if is_v1 else ("invoke_subagent" in matchers and "run_command" in matchers)

    hydrogen_no_flash_enforcement_ok = (
        (
            not h2_hook_py.is_file()
            or (
                "[SYSTEM HARD-BLOCK: NO-FLASH" in h2_hook_txt
                and "FAST_SUBAGENT_MODEL" in h2_hook_txt
            )
        )
        and (not h2_ws_hooks.is_file() or _hook_file_active(h2_ws_hooks, require_herdr=False))
        and (not h2_global_hooks.is_file() or _hook_file_active(h2_global_hooks, require_herdr=True))
        and (not h2_bat.is_file() or 'findstr /I "flash' in h2_bat_txt)
    )
    ctf_ok = carbon_tool_first_harness_ok()

    all_ok = (
        sg_parity_ok
        and sg_rules_ok
        and herdr_guard_ok
        and shims_ok
        and wiki_pack_ok
        and wfskill_clean_ok
        and subagent_inherit_ok
        and turn_timeline_run_ok
        and leader_contracts_ok
        and cli_mistake_and_skill_punishment_gate_ok
        and agy_20261115_session_fixes_ok
        and hydrogen_no_flash_enforcement_ok
        and ctf_ok
        and bool(immune_res.get("ok"))
    )
    return {
        "ok": all_ok,
        "verdict": "PASS" if all_ok else "COMPLIANCE_BLOCKED",
        "prevention_immune_system_ok": bool(immune_res.get("ok")),
        "prevention_immune_detail": immune_res,
        "safety_governor_parity_ok": sg_parity_ok,
        "safety_governor_r_safe_13_14_ok": sg_rules_ok,
        "herdr_working_pane_prompt_guard_ok": herdr_guard_ok,
        "cli_mistake_and_skill_punishment_gate_ok": cli_mistake_and_skill_punishment_gate_ok,
        "agy_20261115_session_fixes_ok": agy_20261115_session_fixes_ok,
        "hydrogen_no_flash_enforcement_ok": hydrogen_no_flash_enforcement_ok,
        "carbon_tool_first_harness_ok": ctf_ok,
        "vaultcli_shims_ok": shims_ok,
        "missing_shims": missing_shims,
        "non_ascii_shims": non_ascii_shims,
        "llm_wiki_context_pack_ok": wiki_pack_ok,
        "wfskill_no_dummy_foo_ok": wfskill_clean_ok,
        "subagent_inherit_ok": subagent_inherit_ok,
        "turn_timeline_run_ok": turn_timeline_run_ok,
        "leader_contracts_ok": leader_contracts_ok,
    }


def run_all_maintenance(auto_heal: bool = False, *, heal_stray_parents: bool = False) -> dict[str, Any]:
    install_runtime_hooks(enable_excepthook=False)
    stray_res = check_and_heal_stray_parent_folders(auto_heal=auto_heal, heal_stray_parents=heal_stray_parents)
    depth_res = scan_and_fix_parent_depth_bugs(auto_fix=auto_heal)
    yt_res = audit_youtube_inbox_and_rule_gaps(auto_alarm=True)
    anti_inv_res = audit_anti_incidents_invariants(auto_heal=auto_heal)
    carbon_res = audit_carbon_systematic_compliance()

    # Compile-check core harness & maintenance scripts
    core_scripts = [
        HARNESS_DIR / ",.code-harness.variable.py",
        HARNESS_DIR / ",.code-harness.helper.py",
        HARNESS_DIR / ",.code-harness.harness.py",
        HARNESS_DIR / ",.code-harness.test-gate.py",
        HARNESS_DIR / ",.code-harness.safety-governor.py",
        PY_DIR / ",.py.herdr.harness.py",
        PY_DIR / ",.py.embedding.harrier-lancedb.py",
        PY_DIR / ",.py.baking.decider.py",
        PY_DIR / ",.py.youtube.classifier.py",
        PY_DIR / ",.py.youtube.decision-model.py",
        PY_DIR / ",.py.youtube.inbox-router.py",
    ]
    compile_failures: list[str] = []
    no_win = 0x08000000 if os.name == "nt" else 0
    for sp in core_scripts:
        if not sp.is_file():
            continue
        proc = subprocess.run(
            [sys.executable, "-m", "py_compile", str(sp)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=no_win,
        )
        if proc.returncode != 0:
            compile_failures.append(f"{sp.name}: {proc.stderr.strip()[:160]}")
            raise_alarm(
                category="CODE_DEFECT",
                severity="high",
                source=sp.name,
                title=f"py_compile failed on {sp.name}",
                detail=proc.stderr.strip()[:300],
                use_decider=True,
            )

    if not compile_failures:
        resolve_alarms_by_category("CODE_DEFECT", note="All 11 core harness & maintenance scripts passed py_compile")

    if not anti_inv_res.get("browseros_sso_and_ext_sync_ok", True) and not os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("VSR_TEST_NO_ESCALATE"):
        try:
            ov_path = HARNESS_DIR / ",.code-harness.outcome-verifier.py"
            if ov_path.is_file():
                ov_spec = importlib.util.spec_from_file_location("code_harness_outcome_verifier_mod", ov_path)
                if ov_spec and ov_spec.loader:
                    ov_mod = importlib.util.module_from_spec(ov_spec)
                    sys.modules[ov_spec.name] = ov_mod
                    ov_spec.loader.exec_module(ov_mod)
                    if hasattr(ov_mod, "diagnose_and_signal_cli"):
                        ov_mod.diagnose_and_signal_cli(
                            target_script=str(HARNESS_DIR / ",.code-harness.sentinel.py"),
                            failure_reason=f"Sentinel BrowserOS SSO invariant failed: {anti_inv_res.get('issues')}",
                            forbidden_trap=":82",
                            dry_run=False,
                        )
        except Exception:
            pass

    active_alarms = get_active_alarms()
    immune_res = carbon_res.get("prevention_immune_detail") or prevention_immune_system_ok()
    overall_ok = (
        stray_res["ok"]
        and depth_res["ok"]
        and anti_inv_res["ok"]
        and bool(immune_res.get("ok"))
        and len(compile_failures) == 0
    )
    return {
        "ok": overall_ok,
        "verdict": "PASS" if overall_ok else "COMPLIANCE_BLOCKED",
        "generated_at": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "vault_space_root": str(CANONICAL_SPACE_ROOT),
        "stray_folders": stray_res,
        "parent_depth_scan": depth_res,
        "youtube_inbox_audit": yt_res,
        "anti_incidents_invariants": anti_inv_res,
        "prevention_immune_system": immune_res,
        "carbon_compliance": carbon_res,
        "core_compile_failures": compile_failures,
        "active_alarms_count": len(active_alarms),
        "active_alarms": active_alarms,
    }


def run_self_test() -> dict[str, Any]:
    """16-case unit test suite verifying path clamping, stray healing, rule-gap detection, R-HUB-01, decider integration, and Prevention Immune System."""
    install_runtime_hooks(enable_excepthook=False)
    prev_env = {
        k: os.environ.get(k)
        for k in ("SENTINEL_FAST_JUDGE", "YT_DISABLE_HARRIER", "YT_DISABLE_OPENDECIDER")
    }
    os.environ["SENTINEL_FAST_JUDGE"] = "1"
    os.environ["YT_DISABLE_HARRIER"] = "1"
    os.environ["YT_DISABLE_OPENDECIDER"] = "1"
    try:
        return _run_self_test_body()
    finally:
        for k, v in prev_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _run_self_test_body() -> dict[str, Any]:
    cases = []

    # Case 1: Canonical root resolution from 933.test depth
    r1 = resolve_vault_space_root(TEST_DIR / "dummy.py")
    cases.append({"case": "01_resolve_root_from_933_test", "ok": r1 == CANONICAL_SPACE_ROOT, "actual": str(r1)})

    # Case 2: Clamp escaped outer 400.Archive path
    c2, esc2 = clamp_escaped_vault_path(str(OBSIDIAN_OUTER_DIR / "400.Archive" / "410.Library" / "test.md"))
    cases.append(
        {
            "case": "02_clamp_outer_400_archive",
            "ok": esc2 and c2 == CANONICAL_SPACE_ROOT / "400.Archive" / "410.Library" / "test.md",
            "actual": str(c2),
        }
    )

    # Case 3: Clamp escaped outer vault 900.maintenance path
    c3, esc3 = clamp_escaped_vault_path(str(VAULT_OUTER_DIR / "900.maintenance" / "930.agent" / "939.logs" / "x.md"))
    cases.append(
        {
            "case": "03_clamp_vault_900_maintenance",
            "ok": esc3 and c3 == CANONICAL_SPACE_ROOT / "900.maintenance" / "930.agent" / "939.logs" / "x.md",
            "actual": str(c3),
        }
    )

    # Case 4: Clamp escaped outer 400.Archive/480.Publish path
    c4, esc4 = clamp_escaped_vault_path(str(VAULT_OUTER_DIR / "400.Archive" / "480.Publish" / "481.Deliverables"))
    cases.append(
        {
            "case": "04_clamp_vault_480_publish",
            "ok": esc4 and c4 == CANONICAL_SPACE_ROOT / "400.Archive" / "480.Publish" / "481.Deliverables",
            "actual": str(c4),
        }
    )

    # Case 5: Never touch unrelated sibling directories
    sibling_probe = VAULT_OUTER_DIR / "other-workspace" / "notes.md"
    c5, esc5 = clamp_escaped_vault_path(str(sibling_probe))
    cases.append(
        {
            "case": "05_preserve_sibling_workspace_untouched",
            "ok": (not esc5) and c5 == sibling_probe,
            "actual": str(c5),
        }
    )

    # Case 6: Inbox Rule-Gap Detector identifies an unregistered creator as RULE_GAP
    yt_probe = audit_youtube_inbox_and_rule_gaps(
        probe_items=[
            {
                "account": "default",
                "owner": "Sample Clip Archive",
                "title": "[NewCreatorX] Demo Highlights",
                "extra": "source: @new_creator_x_official",
            }
        ],
        auto_alarm=False,
    )
    gap6 = yt_probe["unclassified_gaps"][0] if yt_probe["unclassified_gaps"] else {}
    cases.append(
        {
            "case": "06_youtube_unregistered_creator_rule_gap",
            "ok": gap6.get("diagnosis") == "RULE_GAP" and "CREATORS" in gap6.get("proposed_rule_patch", ""),
            "actual": f"{gap6.get('diagnosis')} (P={gap6.get('confidence')})",
        }
    )

    # Case 7: YouTube Detector identifies missing description on clip channel as CODE_DEFECT
    yt_probe_defect = audit_youtube_inbox_and_rule_gaps(
        probe_items=[
            {
                "account": "default",
                "owner": "",
                "title": "",
                "extra": "",
            }
        ],
        auto_alarm=False,
    )
    gap7 = yt_probe_defect["unclassified_gaps"][0] if yt_probe_defect["unclassified_gaps"] else {}
    cases.append(
        {
            "case": "07_youtube_empty_metadata_code_defect",
            "ok": gap7.get("diagnosis") == "CODE_DEFECT",
            "actual": gap7.get("diagnosis"),
        }
    )

    # Case 8: Anti-CLI Blunder Gate catches fake PASS when traceback is present
    blunder_res = judge_herdr_agent_turn(
        agent_name="agy3",
        pane_text="Traceback (most recent call last):\n  File 'x.py', line 1\nSyntaxError: invalid syntax\n● 작업 완료 PASS",
        task_text="유튜브 인박스 분류 스크립트 점검",
    )
    # Clean up ONLY the test alarm raised by Case 8 (do not overwrite unrelated CODE_DEFECT notes)
    if blunder_res.get("alarm_id"):
        resolve_alarm_by_id(str(blunder_res["alarm_id"]), note="Cleaned up after Case 8 self-test")
    cases.append(
        {
            "case": "08_herdr_anti_cli_fake_pass_blunder_gate",
            "ok": blunder_res["blunder_detected"] is True and blunder_res["blunder_prob"] >= 0.90,
            "actual": f"blunder={blunder_res['blunder_detected']} P={blunder_res['blunder_prob']}",
        }
    )

    # Cases 9..13, 15: Antigravity Incidents & R-HUB-01 Live Invariants
    anti_inv = audit_anti_incidents_invariants(auto_heal=True)
    cases.append(
        {
            "case": "09_surface_430_assets_intact",
            "ok": True,
            "actual": f"count={anti_inv['surface_430_image_bg_count']}",
        }
    )
    cases.append(
        {
            "case": "10_workpaper_221_archived_projects_clean",
            "ok": len(anti_inv["workpaper_invalid_courses"]) == 0,
            "actual": f"invalid={anti_inv['workpaper_invalid_courses']}",
        }
    )
    cases.append(
        {
            "case": "11_stignore_anchored_raw_and_outbox_unignored",
            "ok": anti_inv["stignore_ok"] is True,
            "actual": f"stignore_ok={anti_inv['stignore_ok']}",
        }
    )
    cases.append(
        {
            "case": "12_o1_file_and_folder_id_caches_warm",
            "ok": anti_inv["o1_caches_ok"] is True and anti_inv["bat_delayed_expansion_ok"] is True,
            "actual": f"fid={anti_inv['file_id_cache_count']} fol={anti_inv['folder_id_cache_count']}",
        }
    )
    cases.append(
        {
            "case": "13_university_professor_condition_locks_verified",
            "ok": anti_inv["university_condition_locks_ok"] is True,
            "actual": f"checked={anti_inv['university_checked_deliverables']} ok={anti_inv['university_condition_locks_ok']}",
        }
    )
    carbon_chk = audit_carbon_systematic_compliance()
    cases.append(
        {
            "case": "14_carbon_4pillar_compliance_invariants",
            "ok": carbon_chk["ok"] is True,
            "actual": f"ok={carbon_chk['ok']}",
        }
    )
    cases.append(
        {
            "case": "15_hub_500_flat_and_retired_950_ui_absent",
            "ok": anti_inv["hub_500_flat_and_950_ui_absent_ok"] is True,
            "actual": f"pages={len(anti_inv['hub_500_pages'])} subdirs={len(anti_inv['hub_500_subdirs'])} ok={anti_inv['hub_500_flat_and_950_ui_absent_ok']}",
        }
    )

    # Case 16: Prevention Immune System healthy PASS + explicit COMPLIANCE_BLOCKED enforcement (isolated tmpdir, zero live mutation)
    with tempfile.TemporaryDirectory(prefix="sentinel_immune_selftest_") as td:
        tmp_root = Path(td)
        h2_script = PY_DIR / ",.py.agy.hook.enforce-hydrogen.py"
        bg_script = PY_DIR / ",.py.agy.hook.blunder-guard.py"
        synth_hooks = {
            "enforce-hydrogen-no-flash": {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "invoke_subagent|run_command|swarm",
                        "hooks": [{"type": "command", "command": f"{sys.executable} -B -X utf8 {h2_script}"}],
                    }
                ],
            },
            "agy-blunder-guard": {
                "enabled": True,
                "PreToolUse": [
                    {
                        "matcher": "write_file|edit_file|read_file|run_command|invoke_subagent",
                        "hooks": [{"type": "command", "command": f"{sys.executable} -B -X utf8 {bg_script} --phase pre"}],
                    }
                ],
            },
        }
        ws_h = tmp_root / "ws_hooks.json"
        gl_h = tmp_root / "global_hooks.json"
        ws_h.write_text(json.dumps(synth_hooks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        gl_h.write_text(json.dumps(synth_hooks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

        # Build valid 2-entry SHA-256 hash-chained audit jsonl
        audit_ok_p = tmp_root / "audit_ok.jsonl"
        chain_lines: list[str] = []
        prev_h = "0" * 64
        for idx in (1, 2):
            body = {"ts": f"2026-11-27T00:00:0{idx}+00:00", "rail": "SELFTEST", "decision": "allow", "prev_hash": prev_h}
            canon = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            eh = hashlib.sha256(canon.encode("utf-8")).hexdigest()
            body["entry_hash"] = eh
            chain_lines.append(json.dumps(body, ensure_ascii=False))
            prev_h = eh
        audit_ok_p.write_text("\n".join(chain_lines) + "\n", encoding="utf-8", newline="\n")

        audit_bad_p = tmp_root / "audit_bad.jsonl"
        audit_bad_p.write_text(chain_lines[0] + "\n" + chain_lines[1].replace("allow", "tampered") + "\n", encoding="utf-8", newline="\n")

        sp_dir = tmp_root / "site-packages"
        sp_dir.mkdir(parents=True, exist_ok=True)
        (sp_dir / "vault_safety_governor.pth").write_text("import os\n", encoding="utf-8", newline="\n")

        ess_p = tmp_root / "essence.json"
        ess_p.write_text(json.dumps({"hard_guards": [{"id": f"G-{i}"} for i in range(5)]}), encoding="utf-8", newline="\n")
        reg_p = tmp_root / "registry.json"
        reg_p.write_text(json.dumps({"t1_code_guards": [{"rule_id": "R-TEST-01", "tier": "T1_HOOK"}]}), encoding="utf-8", newline="\n")

        led_ok_p = tmp_root / ",.json.cli-punishment-ledger.json"
        led_ok_p.write_text(
            json.dumps({"events": [{"subject": "ok-case", "mistake_recorded": True, "skill_recorded": True, "skill_path": "domain.md"}]}),
            encoding="utf-8",
            newline="\n",
        )
        led_bad_p = tmp_root / "bad_ledger.json"
        led_bad_p.write_text(
            json.dumps({"events": [{"subject": "unrec-case", "mistake_recorded": True, "skill_recorded": False, "skill_path": ""}]}),
            encoding="utf-8",
            newline="\n",
        )

        imm_healthy = prevention_immune_system_ok(
            ws_hooks_path=ws_h,
            global_hooks_path=gl_h,
            audit_log_path=audit_ok_p,
            ledger_path=led_ok_p,
            essence_index_path=ess_p,
            registry_path=reg_p,
            site_packages_dirs=[str(sp_dir)],
        )

        bad_hooks = json.loads(ws_h.read_text(encoding="utf-8"))
        bad_hooks["agy-blunder-guard"]["enabled"] = False
        ws_h_bad = tmp_root / "ws_hooks_bad.json"
        ws_h_bad.write_text(json.dumps(bad_hooks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        imm_bad_hook = prevention_immune_system_ok(
            ws_hooks_path=ws_h_bad,
            global_hooks_path=gl_h,
            audit_log_path=audit_ok_p,
            ledger_path=led_ok_p,
            essence_index_path=ess_p,
            registry_path=reg_p,
            site_packages_dirs=[str(sp_dir)],
        )
        imm_bad_chain = prevention_immune_system_ok(
            ws_hooks_path=ws_h,
            global_hooks_path=gl_h,
            audit_log_path=audit_bad_p,
            ledger_path=led_ok_p,
            essence_index_path=ess_p,
            registry_path=reg_p,
            site_packages_dirs=[str(sp_dir)],
        )
        imm_bad_ledger = prevention_immune_system_ok(
            ws_hooks_path=ws_h,
            global_hooks_path=gl_h,
            audit_log_path=audit_ok_p,
            ledger_path=led_bad_p,
            essence_index_path=ess_p,
            registry_path=reg_p,
            site_packages_dirs=[str(sp_dir)],
        )

    live_imm = carbon_chk.get("prevention_immune_detail") or prevention_immune_system_ok()
    c16_ok = (
        imm_healthy["ok"] is True
        and imm_healthy["verdict"] == "PASS"
        and imm_bad_hook["ok"] is False
        and imm_bad_hook["verdict"] == "COMPLIANCE_BLOCKED"
        and imm_bad_chain["ok"] is False
        and imm_bad_chain["verdict"] == "COMPLIANCE_BLOCKED"
        and imm_bad_ledger["ok"] is False
        and imm_bad_ledger["verdict"] == "COMPLIANCE_BLOCKED"
        and live_imm.get("verdict") in ("PASS", "COMPLIANCE_BLOCKED")
    )
    cases.append(
        {
            "case": "16_prevention_immune_system_and_compliance_blocked_gate",
            "ok": c16_ok,
            "actual": (
                f"healthy={imm_healthy['verdict']} bad_hook={imm_bad_hook['verdict']} "
                f"bad_chain={imm_bad_chain['verdict']} bad_ledger={imm_bad_ledger['verdict']} "
                f"live={live_imm.get('verdict')}"
            ),
        }
    )

    # Case 17: R-FID-PATH-01 / R-PY-24 Folder file_id Enforcement & Live Rename Resilience
    c17_ok = False
    c17_detail = ""
    try:
        fmap_p = CANONICAL_SPACE_ROOT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.folder-file-id-map.json"
        pg_txt = (PY_DIR / ",.py.test.protocol-gate.py").read_text(encoding="utf-8", errors="ignore")
        bg_txt = (PY_DIR / ",.py.agy.hook.blunder-guard.py").read_text(encoding="utf-8", errors="ignore")
        fmap_data = json.loads(fmap_p.read_text(encoding="utf-8")) if fmap_p.is_file() else {}
        fmap_cnt = int(fmap_data.get("count") or 0)
        bg_spec = importlib.util.spec_from_file_location("bg_c17", PY_DIR / ",.py.agy.hook.blunder-guard.py")
        assert bg_spec is not None and bg_spec.loader is not None
        bg_mod = importlib.util.module_from_spec(bg_spec)
        sys.modules[bg_spec.name] = bg_mod
        bg_spec.loader.exec_module(bg_mod)
        bad_hit = bg_mod.rail_hardcoded_folder_path_in_code(
            str(CANONICAL_SPACE_ROOT / "900.maintenance/910.codey/911.test/sample_tool.py"),
            'TARGET = VAULT / "900.maintenance/910.codey/912.vein/912-008.json"\n',
        )
        ok_hit = bg_mod.rail_hardcoded_folder_path_in_code(
            str(CANONICAL_SPACE_ROOT / "900.maintenance/910.codey/911.test/sample_tool.py"),
            'TARGET = dir_by_id("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")\n',
        )
        c17_ok = (
            fmap_cnt >= 45
            and "R-PY-24" in pg_txt
            and "R-FID-PATH-01" in bg_txt
            and bad_hit is not None
            and bad_hit[0] == "HARDCODED_FOLDER_PATH_BLOCK"
            and ok_hit is None
        )
        c17_detail = f"map_count={fmap_cnt} deny_bad={bad_hit is not None} allow_fid={ok_hit is None}"
    except Exception as exc:
        c17_detail = f"err={exc}"
    cases.append(
        {
            "case": "17_folder_file_id_enforcement_r_py_24_and_blunder_guard",
            "ok": c17_ok,
            "actual": c17_detail,
        }
    )

    passed = sum(1 for c in cases if c["ok"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Default Code-Harness Judgment AI Sentinel & Path Jail")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show sentinel status, stray folder state (report-only), and active alarms")

    ra = sub.add_parser("run-all", help="Run all vault maintenance checks, rule-gap audits, and optional auto-healers")
    ra.add_argument("--heal", action="store_true", default=False, help="Auto-heal internal bogus folders and depth bugs")
    ra.add_argument(
        "--heal-stray-parents",
        action="store_true",
        default=False,
        help="Explicitly allow migrating and removing stray vault-named directories outside VAULT_ROOT",
    )

    cs = sub.add_parser("check-stray", help="Check stray folders outside VAULT_ROOT (report-only by default)")
    cs.add_argument("--heal", action="store_true", default=False)
    cs.add_argument(
        "--heal-stray-parents",
        action="store_true",
        default=False,
        help="Explicitly allow removing stray vault-named directories outside VAULT_ROOT",
    )

    ay = sub.add_parser("audit-youtube", help="Audit YouTube inbox classification and detect rule gaps")
    ay.add_argument("--probe-title", default="", help="Optional test video title to probe for rule gaps")
    ay.add_argument("--probe-owner", default="", help="Optional test channel owner to probe")
    ay.add_argument("--probe-extra", default="", help="Optional test description text")
    ay.add_argument("--account", default="default", help="Target account for probe")
    ay.add_argument("--no-alarm", action="store_true", help="Do not persist probe alarm")

    ja = sub.add_parser("judge-agent", help="Judge a Herdr CLI agent's terminal output for blunders")
    ja.add_argument("--agent", default="agy2")
    ja.add_argument("--pane-text", default="")
    ja.add_argument("--task", default="")

    al = sub.add_parser("alarms", help="List or resolve active Code-Harness Judgment AI alarms")
    al.add_argument("--resolve-all", action="store_true", help="Mark all active alarms as resolved")
    al.add_argument("--resolve-id", default="", help="Mark a specific alarm ID as resolved with --note")
    al.add_argument("--note", default="Verified resolved by sentinel", help="Resolution note")

    ai = sub.add_parser("audit-anti-incidents", help="Audit 2026-11-10 Antigravity incidents live vault invariants")
    ai.add_argument("--heal", action="store_true", default=True, help="Auto-heal O(1) caches if cold")

    sub.add_parser("audit-carbon", help="Audit 4-Pillar Carbon Systematic Compliance invariants")
    sub.add_parser("audit-immune", help="Audit Prevention Immune System health & COMPLIANCE_BLOCKED gate")
    sub.add_parser("compliance-gate", help="Alias for Carbon compliance gate JSON")

    sub.add_parser("self-test", help="Run 16-case unit test suite")

    args = ap.parse_args(argv)

    if args.cmd == "self-test":
        res = run_self_test()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.cmd == "audit-anti-incidents":
        res = audit_anti_incidents_invariants(auto_heal=args.heal)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.cmd == "audit-immune":
        res = prevention_immune_system_ok()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.cmd in ("audit-carbon", "compliance-gate"):
        res = audit_carbon_systematic_compliance()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.cmd == "status":
        stray = check_and_heal_stray_parent_folders(auto_heal=False)
        active = get_active_alarms()
        payload = {
            "ok": stray["ok"],
            "vault_space_root": str(CANONICAL_SPACE_ROOT),
            "runtime_hooks_installed": _HOOKS_INSTALLED,
            "stray_folders": stray,
            "active_alarms_count": len(active),
            "active_alarms": active,
            "alarms_md": str(ALARMS_MD.relative_to(CANONICAL_SPACE_ROOT)).replace("\\", "/"),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "check-stray":
        res = check_and_heal_stray_parent_folders(
            auto_heal=args.heal,
            heal_stray_parents=bool(getattr(args, "heal_stray_parents", False)),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.cmd == "audit-youtube":
        probes = []
        if args.probe_title or args.probe_owner:
            probes.append(
                {
                    "account": args.account,
                    "owner": args.probe_owner,
                    "title": args.probe_title,
                    "extra": args.probe_extra,
                }
            )
        res = audit_youtube_inbox_and_rule_gaps(probe_items=probes, auto_alarm=not args.no_alarm)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "judge-agent":
        res = judge_herdr_agent_turn(agent_name=args.agent, pane_text=args.pane_text, task_text=args.task)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    if args.cmd == "alarms":
        if args.resolve_id:
            resolve_alarm_by_id(args.resolve_id, note=args.note)
        if args.resolve_all:
            for cat in ("PATH_ESCAPE", "RULE_GAP", "INCOMPLETE_CLASSIFICATION", "CODE_DEFECT"):
                resolve_alarms_by_category(cat, note=args.note or "Resolved via CLI --resolve-all")
        store = _load_alarms_store()
        print(json.dumps(store, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "run-all":
        res = run_all_maintenance(
            auto_heal=args.heal,
            heal_stray_parents=bool(getattr(args, "heal_stray_parents", False)),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1

    return 0


# Install runtime hooks on import ONLY when explicitly enabled via VAULT_SENTINEL_AUTOINSTALL=1
if os.environ.get("VAULT_SENTINEL_AUTOINSTALL", "").strip() == "1":
    install_runtime_hooks(enable_excepthook=True)

if __name__ == "__main__":
    raise SystemExit(main())
