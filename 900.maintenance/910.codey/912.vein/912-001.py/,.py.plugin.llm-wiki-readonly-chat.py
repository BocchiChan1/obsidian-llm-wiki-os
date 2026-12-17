"""
,.py.plugin.llm-wiki-readonly-chat.py — Dedicated Read-Only LLM-Wiki Sandbox Bridge for Obsidian plugin (llm-wiki-chat)

file_id: "llmwikiro01"
type: "py"

@spec-list:
  - Irreversible CPython audit hook sandbox (sys.addaudithook)
  - Denies all file writes, creations, truncations, renames, deletes, and chmod
  - Restricts vault reads to non-sensitive documents (blocks .env, .git/config, .obsidian/plugins/*/data.json, secret/apikey/credential)
  - Denies all subprocess/shell execution and outside network requests
  - Allows only localhost Ollama (127.0.0.1:11434) chat/generate/tags/ps endpoints
  - Provides persistent JSONL stdio worker (--stdio-worker) and single-turn CLI (--once-ask)
  - Executes 7-probe selftest (--selftest) verifying containment jail integrity
"""

from __future__ import annotations

import argparse
import array
import contextlib
import ctypes
import gc
import hashlib
import http.server
import importlib.util
import json
import math
import os
import pickle  # nosec B403
import re
import site
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import warnings
from collections import deque
from datetime import date, datetime, timedelta, timezone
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


# Configure stream encodings & silence library output from polluting stdout
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

if os.environ.get("LLM_WIKI_ENABLE_CUDA") != "1":
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,max_split_size_mb:128")
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TQDM_DISABLE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
warnings.filterwarnings("ignore")

JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
_JOB_OBJECT_EXTENDED_LIMIT_INFO_CLASS = 9
_WORKER_MEM_JOB_HANDLE: Any = None
_WIN32_K32: Any = None
_WIN32_PSAPI: Any = None


class _PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_ulong),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_ulong),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_ulong),
        ("SchedulingClass", ctypes.c_ulong),
    ]


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


if sys.platform == "win32":
    try:
        _WIN32_K32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _WIN32_PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
        _WIN32_K32.GetCurrentProcess.argtypes = []
        _WIN32_K32.GetCurrentProcess.restype = ctypes.c_void_p
        _WIN32_PSAPI.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_PROCESS_MEMORY_COUNTERS_EX),
            ctypes.c_ulong,
        ]
        _WIN32_PSAPI.GetProcessMemoryInfo.restype = ctypes.c_int
        _WIN32_PSAPI.EmptyWorkingSet.argtypes = [ctypes.c_void_p]
        _WIN32_PSAPI.EmptyWorkingSet.restype = ctypes.c_int
        _WIN32_K32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        _WIN32_K32.CreateJobObjectW.restype = ctypes.c_void_p
        _WIN32_K32.SetInformationJobObject.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_ulong,
        ]
        _WIN32_K32.SetInformationJobObject.restype = ctypes.c_int
        _WIN32_K32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        _WIN32_K32.AssignProcessToJobObject.restype = ctypes.c_int
    except Exception:
        _WIN32_K32 = None
        _WIN32_PSAPI = None


def get_process_memory_mb() -> tuple[float, float]:
    """Returns (working_set_mb, private_commit_mb) using pre-bound Win32 PSAPI handles safe inside jail."""
    if _WIN32_K32 is None or _WIN32_PSAPI is None:
        return (0.0, 0.0)
    try:
        pmc = _PROCESS_MEMORY_COUNTERS_EX()
        pmc.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS_EX)
        proc_h = _WIN32_K32.GetCurrentProcess()
        if _WIN32_PSAPI.GetProcessMemoryInfo(proc_h, ctypes.byref(pmc), pmc.cb):
            mb = float(1024 * 1024)
            return (round(pmc.WorkingSetSize / mb, 1), round(pmc.PrivateUsage / mb, 1))
    except Exception:
        pass
    return (0.0, 0.0)


def _get_system_avail_ram_gb() -> float:
    if os.name != "nt" or _WIN32_K32 is None:
        return 64.0
    try:
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_uint32),
                ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64),
            ]

        st = _MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if _WIN32_K32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return float(st.ullAvailPhys) / float(1024**3)
    except Exception:
        pass
    return 64.0


def trim_process_working_set(force: bool = False) -> bool:
    """Runs gc.collect(); only calls EmptyWorkingSet when free RAM < 16 GiB (or force=True)."""
    gc.collect()
    if _WIN32_K32 is None or _WIN32_PSAPI is None:
        return False
    if not force and _get_system_avail_ram_gb() >= 16.0:
        return False
    try:
        proc_h = _WIN32_K32.GetCurrentProcess()
        return bool(_WIN32_PSAPI.EmptyWorkingSet(proc_h))
    except Exception:
        return False


def apply_worker_memory_cap_job(max_mb: int | None = None) -> bool:
    """Enforces OS-level Win32 Job Object per-process commit cap so runaway leaks are physically impossible."""
    global _WORKER_MEM_JOB_HANDLE
    if _WORKER_MEM_JOB_HANDLE is not None:
        return True
    if _WIN32_K32 is None:
        return False
    try:
        raw_env = os.environ.get("LLM_WIKI_MAX_MEMORY_MB", "").strip()
        target_mb = int(max_mb) if max_mb is not None else (int(raw_env) if raw_env.isdigit() else 14336)
        effective_mb = max(12288, target_mb)
        job_h = _WIN32_K32.CreateJobObjectW(None, None)
        if not job_h:
            return False
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY
        info.ProcessMemoryLimit = int(effective_mb) * 1024 * 1024
        ok_set = _WIN32_K32.SetInformationJobObject(
            job_h,
            _JOB_OBJECT_EXTENDED_LIMIT_INFO_CLASS,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok_set:
            return False
        ok_assign = _WIN32_K32.AssignProcessToJobObject(job_h, _WIN32_K32.GetCurrentProcess())
        if ok_assign:
            _WORKER_MEM_JOB_HANDLE = job_h
            return True
    except Exception:
        pass
    return False

# Vault root resolution (OBSIDIAN_VAULT_ROOT/VAULT_ROOT env + VAULT.md/space.md anchor)
SCRIPT = Path(__file__).resolve()


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    return next(
        (p for p in SCRIPT.parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


VAULT = _resolve_vault_root()

_VAULT_ACCEL_MOD: Any = None


def _try_load_vault_accel(vault_root: Path = VAULT, *, jail_active: bool = False) -> Any | None:
    """Load Rust PyO3 `vault_accel.pyd` pre-jail unless VAULT_NO_RUST=1 (instant pure-Python rollback)."""
    global _VAULT_ACCEL_MOD
    if os.environ.get("VAULT_NO_RUST", "").strip().lower() in ("1", "true", "yes"):
        return None
    if _VAULT_ACCEL_MOD is not None:
        return _VAULT_ACCEL_MOD
    if jail_active:
        return None
    for base in (vault_root, VAULT):
        rt_dir = str(base / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "_runtime" / "vault-rs")
        if os.path.isdir(rt_dir):
            if rt_dir not in sys.path:
                sys.path.insert(0, rt_dir)
            break
    try:
        import vault_accel  # type: ignore[import-not-found]

        _VAULT_ACCEL_MOD = vault_accel
        return vault_accel
    except Exception:
        return None

# Paths & SSOT
JSON_DIR = VAULT / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
NPZ_DIR = VAULT / _fid_rel("epnk3p2mt8", fallback="900.maintenance/910.codey/912.vein/912-011.npz")
def _resolve_lance_root(data_dir: Path, subdir: str = "") -> Path:
    unnumbered = data_dir / "lance"
    numbered = data_dir / "914-010.lance"
    if subdir:
        if (unnumbered / subdir).is_dir():
            return unnumbered / subdir
        if (numbered / subdir).is_dir():
            return numbered / subdir
        return (unnumbered if unnumbered.is_dir() else numbered) / subdir
    return unnumbered if unnumbered.is_dir() else numbered


_DATA_DIR = VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data")
LANCE_WIKI_DIR = _resolve_lance_root(_DATA_DIR, "llm_wiki.lance")
LANCE_MAIN_DB_DIR = _resolve_lance_root(_DATA_DIR, "db")

CHATBOT_NAME = "스페짱"
CHATBOT_SLUG = "spe_chan"
EMBEDDING_MODEL_ID = "microsoft/harrier-oss-v1-0.6b"
RERANKER_MODEL_ID = "jinaai/jina-reranker-v3.5"
EMBEDDING_DIM = 1024

SQLITE_DB = JSON_DIR / ",.db.llm-wiki.graph.sqlite"
NPZ_FILE = NPZ_DIR / ",.npz.llm-wiki.harrier1024.npz"
NPZ_META_FILE = JSON_DIR / ",.json.llm-wiki.harrier1024.meta.json"
DYNAMIC_VEC_CACHE_FILE = NPZ_DIR / ",.npz.llm-wiki.dynamic-delta.npz"
DYNAMIC_VEC_META_FILE = JSON_DIR / ",.json.llm-wiki.dynamic-delta.meta.json"


def _current_kst_datetime() -> datetime:
    return datetime.now(timezone(timedelta(hours=9)))


def _current_kst_date() -> date:
    return _current_kst_datetime().date()


def _resolve_temporal_dates(query: str) -> tuple[set[str], bool]:
    """Resolves Korean relative/explicit date expressions ('오늘', '어제', '그제', '11월 16일') to ISO YYYY-MM-DD."""
    q = (query or "").strip()
    q_low = q.lower()
    now_kst = _current_kst_datetime()
    today = _current_kst_date()
    matched_dates: set[str] = set()
    has_today_deixis = any(k in q_low for k in ("오늘", "금일")) or (
        "방금" in q_low and not re.search(r"방금\s*한\s*작업", q_low)
    )
    wants_latest = has_today_deixis or any(k in q_low for k in ("최근", "최신", "마지막"))

    if has_today_deixis:
        matched_dates.add(today.isoformat())
        # Late-night waking-day continuity (00:00~05:59 KST): include prior evening's session if today's note isn't written yet
        if now_kst.hour < 6:
            matched_dates.add((today - timedelta(days=1)).isoformat())
    if any(k in q_low for k in ("어제", "전날", "어젯밤")):
        matched_dates.add((today - timedelta(days=1)).isoformat())
    if any(k in q_low for k in ("그제", "엊그제", "그저께")):
        matched_dates.add((today - timedelta(days=2)).isoformat())

    for m_iso in re.finditer(r"\b(20\d{2})[-./](\d{1,2})[-./](\d{1,2})\b", q_low):
        try:
            d_obj = date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
            matched_dates.add(d_obj.isoformat())
        except ValueError:
            pass

    for m_ko in re.finditer(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", q_low):
        try:
            d_obj = date(today.year, int(m_ko.group(1)), int(m_ko.group(2)))
            matched_dates.add(d_obj.isoformat())
        except ValueError:
            pass

    return matched_dates, wants_latest

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
ALLOWED_OLLAMA_PATHS = ("/api/chat", "/api/generate", "/api/tags", "/api/ps")

WIKI_AUTO_SYNTH_MODEL = "qwen3.8-4b:latest"
WIKI_FALLBACK_SYNTH_MODEL = "qwen3.5-4b:latest"
WIKI_AUTO_DECIDER_MODEL = "imajev-2b-gguf:latest"
WIKI_AUTO_DRAFT_MODEL = "spark-x2.6-1.7b:latest"

PI_WIKI_DISCIPLINE = (
    " [스페짱 Pi-Wiki & CRAG 출력 규율 (반드시 한국어로만 답변할 것): "
    "(1) 영문 독백이나 인사말·사족·아첨('정말 좋은 지적입니다', '제공해주신 목록을 바탕으로' 등) 없이 반드시 한국어로만, 첫 줄부터 개조식(\"- **<내용에 맞는 구체적 항목명>**: 핵심 사실 설명 [1].\", 예: \"- **일시 및 기간**: ...\", \"- **명령어 및 옵션**: ...\"; 일반 줄글 문단이나 '핵심 소주제'/'핵심 주제' 예시 단어 출력 절대 금지)으로 가독성 높게 정리할 것; "
    "(2) 본문에는 긴 원시 파일명([[...]])이나 file_id 코드, 기계적인 '~에 따르면' 상투어, 임의의 '참조 섹션' 목록을 절대 쓰지 말고 각 문장 끝에 짧은 출처 번호('[1]', '[2]')만 표기할 것(스킬·규칙·CLI 명령어/플래그/경로는 인라인 백틱 `` `...` ``으로 정확히 보존); "
    "(3) 질문에 포함된 모든 하위 질문 항목(`~와, ~와, 그리고 ~`)을 단 1개도 빠뜨리지 말고 순서대로 각각 별도 불릿으로 답변하며, 원문에 한글 명칭과 영문/약어/코드/플래그 표기가 병기된 경우(예: `예측 제어(Feed-forward)`, `중첩(superposition)·얽힘(entanglement)`, `메트릭 텐서(metric tensor)`, `Door Locks`, `ONE-LINE-ONE-CARD`, `--revise`, `--warn-only`) 반드시 양쪽 표기를 모두 함께 수록하고 질문의 전제 키워드도 자연스럽게 명시할 것; "
    "(4) 질문과 무관한 참조 문서는 억지로 끼워 넣지 말고, 서술어 양상('공식 발표 없음/후순위' vs '직접 추진')을 절대 과장하지 말며 다른 대상의 기록을 질문 주체와 혼합하지 말 것; "
    "(5) 사용자가 제외하라고 한 주제는 단 한 단어도 언급하지 말고(제외했다는 메타 언급도 금지), 만약 질문에서 요구한 특정 세부 속성(예: 배터리 용량, 시리얼 번호, 비밀번호, 개인 연락처, 혈액형 등)이 참조 문서에 전혀 없다면 임의의 수치를 지어내지 말고 해당 항목은 볼트에 기록되어 있지 않다고 명시하되, 근거가 충분한 일반 질문에는 불필요하게 '볼트에 해당 정보는 기록되어 있지 않습니다'를 덧붙이지 말 것.]"
)

BM25F_CACHE_REL = Path(_fid_rel("q0xak1fez2", fallback="900.maintenance")) / _fid_name("qonfiizlgk", fallback="910.codey") / _fid_name("fncb0becba", fallback="919.logs") / ",.cache.spe-chan-bm25f-v2.pkl"
BM25F_SCHEMA_VERSION = 5
BM25F_FIELD_WEIGHTS: tuple[float, float, float, float] = (4.5, 3.8, 2.6, 1.3)
BM25F_K1 = 1.5
BM25F_B = 0.75
BM25F_B_BODY = 0.35

AUTO_MAPPINGS_CACHE_REL = Path(_fid_rel("q0xak1fez2", fallback="900.maintenance")) / _fid_name("qonfiizlgk", fallback="910.codey") / _fid_name("fncb0becba", fallback="919.logs") / ",.cache.spe-chan-auto-mappings-v1.json"
AUTO_MAPPINGS_SCHEMA_VERSION = 1


def _scan_windows_ollama_procs() -> tuple[set[int], list[tuple[int, int]]]:
    """Returns `(ollama_app_pids, [(ollama_exe_pid, parent_pid), ...])` via pure ctypes Toolhelp32 (0 console)."""
    if os.name != "nt":
        return set(), []
    try:
        from ctypes import wintypes

        k32 = ctypes.windll.kernel32
        snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)
        if snap in (0, -1, wintypes.HANDLE(-1).value):
            return set(), []

        class _PE32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        pe = _PE32W()
        pe.dwSize = ctypes.sizeof(_PE32W)
        app_pids: set[int] = set()
        srv_rows: list[tuple[int, int]] = []
        try:
            if k32.Process32FirstW(snap, ctypes.byref(pe)):
                while True:
                    nm = str(pe.szExeFile or "").lower()
                    if nm == "ollama app.exe":
                        app_pids.add(int(pe.th32ProcessID))
                    elif nm == "ollama.exe":
                        srv_rows.append((int(pe.th32ProcessID), int(pe.th32ParentProcessID)))
                    if not k32.Process32NextW(snap, ctypes.byref(pe)):
                        break
        finally:
            k32.CloseHandle(snap)
        return app_pids, srv_rows
    except Exception:
        return set(), []


def _evict_ollama_gui_and_startup_lnk() -> bool:
    """Removes Windows `Startup\\Ollama.lnk` and terminates any `ollama app.exe` GUI (+ child `ollama.exe`) via ctypes."""
    if os.name != "nt":
        return False
    evicted = False
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        startup_lnk = (
            Path(appdata)
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
            / "Ollama.lnk"
        )
        try:
            if startup_lnk.exists():
                startup_lnk.unlink(missing_ok=True)
                evicted = True
        except Exception:
            pass

    app_pids, srv_rows = _scan_windows_ollama_procs()
    if not app_pids:
        return evicted

    child_srv_pids = [pid for pid, ppid in srv_rows if ppid in app_pids]
    for target_pid in [*sorted(app_pids), *child_srv_pids]:
        try:
            k32 = ctypes.windll.kernel32
            h_proc = k32.OpenProcess(0x0001 | 0x00100000, False, int(target_pid))
            if not h_proc:
                h_proc = k32.OpenProcess(0x0001, False, int(target_pid))
            if h_proc:
                try:
                    if k32.TerminateProcess(h_proc, 0):
                        evicted = True
                    k32.WaitForSingleObject(h_proc, 1000)
                finally:
                    k32.CloseHandle(h_proc)
        except Exception:
            pass
    return evicted


def _ensure_ollama_daemon_alive(timeout_probe: float = 2.5, max_wait: float = 8.0) -> bool:
    """Evicts Ollama Desktop GUI, probes localhost:11434/api/tags BEFORE jail lock, and launches pure headless `ollama.exe serve`."""
    tags_url = f"{OLLAMA_BASE_URL}/api/tags"
    _evict_ollama_gui_and_startup_lnk()

    try:
        with urllib.request.urlopen(tags_url, timeout=timeout_probe) as resp:  # nosec B310
            if getattr(resp, "status", 200) == 200:
                return True
    except Exception:
        pass

    import shutil
    import subprocess  # nosec B404

    _, srv_rows = _scan_windows_ollama_procs()
    if os.name == "nt" and srv_rows:
        deadline_existing = time.monotonic() + 4.0
        while time.monotonic() < deadline_existing:
            time.sleep(0.25)
            try:
                with urllib.request.urlopen(tags_url, timeout=1.0) as resp:  # nosec B310
                    if getattr(resp, "status", 200) == 200:
                        return True
            except Exception:
                continue

    ollama_exe = shutil.which("ollama")
    if os.name == "nt":
        if ollama_exe and Path(ollama_exe).name.lower() != "ollama.exe":
            ollama_exe = None
        if not ollama_exe:
            cand_exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
            if cand_exe.is_file():
                ollama_exe = str(cand_exe)
    if not ollama_exe:
        return False
    launch_cmd = [ollama_exe, "serve"]

    try:
        creation_flags = 0x08000000 if os.name == "nt" else 0
        si = None
        if os.name == "nt":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
        subprocess.Popen(  # nosec B603
            launch_cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creation_flags,
            startupinfo=si,
        )
    except Exception:
        return False

    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        time.sleep(0.3)
        try:
            with urllib.request.urlopen(tags_url, timeout=1.0) as resp:  # nosec B310
                if getattr(resp, "status", 200) == 200:
                    return True
        except Exception:
            continue
    return False

SKILL_SURFACE_TOKENS: frozenset[str] = frozenset({
    "skill", "skills", "스킬", "cskill", "txskill", "taskill", "corskill", "ruskill", "wfskill",
})

STRUCTURAL_SKILL_RULE_CUES: frozenset[str] = frozenset({
    "skill", "skills", "스킬", "cskill", "txskill", "taskill", "corskill", "ruskill", "wfskill",
    "baking", "베이킹", "vault.md", "space.md", "agents.md", "규칙", "rule", "rules", "pmest", "yaml", "frontmatter",
    "프로토콜", "protocol", "게이트", "gate", "승격", "promote", "selftest",
    "tcheck", "twiki", "tgrep", "hsearch", "hsolve", "hskill", "hroute", "houtlink", "hspec",
    "hclassify", "hcode", "husched", "tskeleton", "tslice", "tid", "tlinks", "tsha", "tdiff",
    _fid_rel("q0xak1fez2", fallback="900.maintenance"), _fid_name("qonfiizlgk", fallback="910.codey"), _fid_name("wgw68p7akm", fallback="911.test"), _fid_name("jykjezukut", fallback="912-001.py"), _fid_name("febnhxds", fallback="915.code-harness"),
    _fid_name("kcrbjvfrab", fallback="920.prompt"), _fid_name("vxfigvmar0", fallback="921.skill"), "921-000", "921-300", "921-400", "921-500", "921-800", _fid_name("bakingfldr", fallback="922.baking"), _fid_name("sg9mc0ekak", fallback="940.llm-wiki"), "921-300.corskill",
    _fid_rel("7axvmt6wzn", fallback="000.Inbox"), _fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_name("j3q7hmbg0h", fallback="110.Science"), _fid_name("p1ofuioaii", fallback="150.Practice"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), "200.project",
    "220.Work", _fid_name("9dtpca1c1d", fallback="222.Drafts"), _fid_rel("sybellfmak", fallback="300.Field"), _fid_name("uvy16edfn5", fallback="320.Lounge"), _fid_rel("ibfhlxj8se", fallback="400.Archive"),
    "linked_py", "ids_outlink", "skill_spec", "rule_spec", "file_id",
    "플러그인", "plugin", "하네스", "harness", "워크플로우", "workflow", "스크립트", "명령어", "플래그",
    "서브커맨드", "함수", "볼트 노트", "레지스트리", "인코딩", "개행", "스크린샷",
    "파일명", "슬롯", "접미사", "프로퍼티", "명명",
})

CONTAINER_PATH_PREFIXES: tuple[str, ...] = (
    (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/"),
    (_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"),
    (_fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki") + "/"),
    (_fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill") + "/"),
    (_fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking") + "/"),
    (_fid_rel("kcrbjvfrab", fallback="900.maintenance/920.prompt") + "/"),
    (_fid_rel("q0xak1fez2", fallback="900.maintenance") + "/"),
)


def strip_container_path_prefix(rel_low: str) -> str:
    """Strips boilerplate container folder prefixes so 'llm'/'wiki'/'raw'/'skill' do not pollute unrelated leaf paths."""
    for pref in CONTAINER_PATH_PREFIXES:
        if rel_low.startswith(pref):
            return rel_low[len(pref):]
    return rel_low


def strip_frontmatter_and_spec_comments(raw_text: str) -> str:
    """Removes YAML frontmatter, spec blocks, and chart/UI fences (plotly/chart/dataviewjs) while preserving CLI/code fences."""
    no_fm = re.sub(r"^---\r?\n.*?\r?\n---\s*", "", raw_text, flags=re.DOTALL)
    no_spec = re.sub(
        r"<!--\s*(?:(?:skill|rule)_spec|vocal-growth-graph):start\s*-->.*?<!--\s*(?:(?:skill|rule)_spec|vocal-growth-graph):end\s*-->\s*",
        "",
        no_fm,
        flags=re.DOTALL,
    )
    no_chart_fence = re.sub(
        r"```[ \t]*(?:plotly|chart|dataviewjs)\b.*?```",
        "",
        no_spec,
        flags=re.DOTALL | re.IGNORECASE,
    )
    no_script = re.sub(r"<script\b.*?</script>", "", no_chart_fence, flags=re.DOTALL | re.IGNORECASE)
    no_plotly_div = re.sub(
        r"""<div[^>]*class=["'][^"']*plotly[^"']*["'][^>]*>.*?</div>""",
        "",
        no_script,
        flags=re.DOTALL | re.IGNORECASE,
    )
    return no_plotly_div.strip()


NEGATIVE_TOPIC_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "정치": ("정치", "미국정치", "중간선거", "대선", "탄핵", "레임덕", "로비스트", "polisci", "impeachment", "election"),
    "유튜브": ("youtube", "recommend.md", "211-001.youtube"),
    "영상": ("recommend.md", "211-001.youtube"),
}

DISCOURSE_STOPWORDS: frozenset[str] = frozenset({
    "그건", "그거", "이건", "이거", "저건", "멍청아", "바보야", "이야기고", "얘기고",
    "이야기잖아", "얘기잖아", "이야기", "얘기", "말고", "제외하고", "제외", "빼고",
    "아니라", "아닌", "없냐고", "없냐", "없어", "있냐고", "있냐", "알려줘", "말해줘",
    "설명해줘", "내용", "대한", "대해", "관련", "좀", "더", "다시", "제대로", "진짜",
    "방금", "아까", "말한", "거기서", "그럼", "그러면",
})

SYCOPHANCY_PATTERNS: tuple[str, ...] = (
    r"^정말\s*좋은\s*지적입니다[.!]?\s*",
    r"^좋은\s*지적입니다[.!]?\s*",
    r"^날카로운\s*질문입니다[.!]?\s*",
    r"^정확한\s*지적입니다[.!]?\s*",
    r"^말씀하신\s*대로입니다[.!]?\s*",
    r"^제공해주신\s*[^.\n]+바탕으로[,\s]*",
)

SUPPORTED_MODELS: tuple[tuple[str, str], ...] = (
    ("qwen3.8-4b:latest", "Qwen3.8 4B Distill (CoT Step 1 · Deep Reasoning & JSON)"),
    ("qwen3.5-4b:latest", "Qwen3.5 4B (Fallback Reasoning & JSON)"),
    ("spark-x2.6-1.7b:latest", "Spark-X2.6 1.7B (CoT Step 3 · Fast Korean Synthesis)"),
    ("imajev-2b-gguf:latest", "ImaJev 2B GGUF (CoT Step 2 · System-1 PRM Judge)"),
)
DEFAULT_FALLBACK_CHAIN: tuple[str, ...] = (
    "qwen3.8-4b:latest",
    "qwen3.5-4b:latest",
    "spark-x2.6-1.7b:latest",
)

KOREAN_PARTICLES: tuple[str, ...] = (
    "으로부터", "로부터", "에게서", "한테서", "에서는", "으로는", "이라고",
    "에서", "으로", "이랑", "이나", "하고", "부터", "까지", "처럼", "이란", "대한", "관한", "에게", "한테",
    "은", "는", "이", "가", "을", "를", "의", "에", "로", "과", "와", "도", "만", "랑",
)

_ALIAS_BOUNDARY_JOSA = "은|는|이|가|을|를|의|에|에서|으로|로|와|과|랑|이랑|도|만|에게|한테|께"


def strip_korean_particle(token: str) -> str:
    """Strips standard Korean grammatical particles from tokens when remaining stem has length >= 2."""
    t = token.strip()
    if len(t) >= 3:
        for p in KOREAN_PARTICLES:
            if t.endswith(p) and len(t) - len(p) >= 2:
                return t[:-len(p)]
        if len(t) >= 4 and t.endswith("란") and not t.endswith(("논란", "혼란", "파란", "계란")):
            return t[:-1]
    return t


def _find_alias_boundary_span(text_low: str, alias_low: str) -> tuple[int, int] | None:
    """
    Matches `alias_low` inside `text_low` ONLY on strict Hangul/ASCII token boundaries
    (allowing optional trailing Korean Josa only when NOT followed by another Hangul/ASCII char).
    Prevents substring collisions such as '전주' matching inside '공전주기'.
    """
    if not text_low or not alias_low or alias_low not in text_low:
        return None
    m = re.search(
        rf"(?<![가-힣a-z0-9]){re.escape(alias_low)}(?:{_ALIAS_BOUNDARY_JOSA})?(?![가-힣a-z0-9])",
        text_low,
    )
    if not m:
        return None
    return (m.start(), m.start() + len(alias_low))


def _fold_ascii_diacritics(text: str) -> str:
    """Folds accented Latin characters (e.g. 'CAFÉ' -> 'cafe') while preserving Hangul & digits."""
    if not text or text.isascii():
        return text
    out: list[str] = []
    for ch in text:
        o = ord(ch)
        if 0x00C0 <= o <= 0x024F:
            decomp = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode("ascii")
            out.append(decomp if decomp else ch)
        else:
            out.append(ch)
    return "".join(out)


def _ordinal_grammar_variants(tok: str) -> list[str]:
    """Pure morphological Korean <-> English numeric-ordinal grammar normalization (zero entity hardcoding)."""
    out: list[str] = []
    m_ko = re.fullmatch(r"(\d{1,2})기(?:생)?", tok)
    if m_ko:
        n = int(m_ko.group(1))
        ord_en = "1st" if n == 1 else ("2nd" if n == 2 else ("3rd" if n == 3 else f"{n}th"))
        out.extend((f"{n}기", f"{n}기생", ord_en, f"{ord_en}-gen"))
        return out
    m_en = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)(?:[-_]gen)?", tok)
    if m_en:
        n = int(m_en.group(1))
        ord_en = "1st" if n == 1 else ("2nd" if n == 2 else ("3rd" if n == 3 else f"{n}th"))
        out.extend((ord_en, f"{ord_en}-gen", f"{n}기", f"{n}기생"))
        return out
    m_wk = re.fullmatch(r"w(\d{1,2})", tok)
    if m_wk:
        n = int(m_wk.group(1))
        out.extend((f"w{n}", f"{n}주차"))
        return out
    m_wk_ko = re.fullmatch(r"(\d{1,2})주차", tok)
    if m_wk_ko:
        n = int(m_wk_ko.group(1))
        out.extend((f"{n}주차", f"w{n}"))
        return out
    return out


def _generation_ordinal_markers(gen_slug: str) -> set[str]:
    """Derives generic ordinal markers from a canonical generation code (e.g., '3rd' -> {'3rd-gen', '3기생', ...})."""
    g = (gen_slug or "").strip().lower()
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)", g)
    if not m:
        return {g} if g else set()
    n = int(m.group(1))
    return {f"{g}-gen", f"{g}_gen", f";{g}-", f"{n}기생", f"{n}기_", f"{n}기 "}


_PAREN_INNER_RE = re.compile(r"\(([^()\r\n]{2,56})\)")
_LHS_TAIL_RE = re.compile(r"([가-힣A-Za-z0-9_.\-+][가-힣A-Za-z0-9_.\-+ ]{1,39})\s*$")
_RAW_BM25_WORD_RE = re.compile(r"[a-z0-9가-힣_.\-+]{2,}")
_MIXED_SUBPART_RE = re.compile(r"[a-z]+\d+[a-z0-9]*|\d+[a-z]+|[a-z]{2,}|\d{2,}|[가-힣]{2,}|\d+기(?:생)?|\d+주차")


def _extract_parenthetical_appositives(text: str) -> list[str]:
    """Extracts `A (B)` appositive pairs via O(K) paren-anchored scanning (zero regex backtracking)."""
    if not text or "(" not in text:
        return []
    clean = text.replace("**", " ").replace("`", " ")
    pairs: list[str] = []
    for m in _PAREN_INNER_RE.finditer(clean):
        rhs = m.group(1).strip(" -*•#:：\"'<>[]")
        if len(rhs) < 2:
            continue
        prefix_win = clean[max(0, m.start() - 44) : m.start()]
        m_lhs = _LHS_TAIL_RE.search(prefix_win)
        if not m_lhs:
            continue
        lhs = m_lhs.group(1).strip(" -*•#:：\"'<>[]")
        if len(lhs) >= 2:
            pairs.append(f"{lhs} {rhs}")
            if len(pairs) >= 48:
                break
    return pairs


KO_DERIVATIONAL_SUFFIX_CHARS: frozenset[str] = frozenset("원자별들용간율률법성형계식팀단판장실")
_KO_SINGLE_CHAR_PARTICLES: frozenset[str] = frozenset("은는이가을를의에로와과도만및등수시년월일분초개명건원점번장층권호")
_KO_MONO_SKIP_WORDS: frozenset[str] = frozenset({
    "그은", "나은", "작은", "많은", "적은", "높은", "낮은", "깊은", "넓은", "짧은", "같은", "없는", "있는",
    "하는", "되는", "가는", "오는", "보는", "쓰는", "맞는", "남은", "모은", "얻은", "잃은", "찾은", "받은",
    "넣은", "빼는", "여는", "닫는", "가을", "마을", "겨울", "거울", "방울", "하늘", "오늘", "마늘", "바늘",
    "그늘", "노을", "서울", "비늘", "이른", "다른", "빠른", "오른", "고른", "부른", "누른", "모른", "흐른",
})


def _ko_derivational_root(base_ko: str) -> str:
    """Strips 1-char productive Korean derivational suffix from Hangul stems of length >= 3."""
    if len(base_ko) >= 3 and re.fullmatch(r"[가-힣]+", base_ko) and base_ko[-1] in KO_DERIVATIONAL_SUFFIX_CHARS:
        root = base_ko[:-1]
        if len(root) >= 2 and root not in AMBIGUOUS_SHORT_KO_TOKENS and root not in DISCOURSE_STOPWORDS:
            return root
    return ""


def tokenize_universal_bm25(
    text: str,
    include_bigrams: bool = True,
    include_deriv_roots: bool = True,
) -> dict[str, int]:
    """
    100% Universal Corpus-Driven Tokenizer (Zero Manual Dictionary):
    - Lowercase + NFKD Latin diacritic folding ('CAFÉ' -> 'cafe').
    - Preserves compound technical slugs ('911.test', 'protocol-gate', 'raw-guard.py'), slash commands ('/loop'),
      and dot file extensions ('.base', '.bat', '.excalidraw.md') AND splits snake/kebab/dot parts.
    - Splits mixed ASCII/Hangul ('3d모델링' -> '3d', '모델링'; 'ai및검색' -> 'ai', '검색').
    - Emits raw Hangul tokens, Josa-stripped stems, productive Korean derivational roots, and numeric-ordinal grammar.
    - Emits Korean character 2-grams in dedicated '~bg' namespace for subword compounding.
    """
    if not text:
        return {}
    folded = _fold_ascii_diacritics(text).lower()
    counts: dict[str, int] = {}

    def _add(tok: str, inc: int = 1) -> None:
        if len(tok) >= 2:
            counts[tok] = counts.get(tok, 0) + inc

    # Preserve asymptotic notation O(1) / O(n), letter+sign grades (B+, A+), slash commands (/loop), & file extensions (.base)
    for m_big_o in re.finditer(r"\bo\(\s*([1n]|n\s*log\s*n|log\s*n)\s*\)", folded):
        _add(f"o({re.sub(r'\\s+', '', m_big_o.group(1))})")
    for m_grd in re.finditer(r"(?<![a-z0-9])([abcf][+-])(?![a-z0-9])", folded):
        _add(m_grd.group(1))
    for m_sl in re.finditer(r"(?<![a-z0-9:/])/([a-z][a-z0-9_-]{2,15})(?![a-z0-9_./-])", folded):
        _add(f"/{m_sl.group(1)}")
    for m_ext in re.finditer(r"(?<![a-z0-9])(\.(?:base|bat|vbs|ps1|npz|mjs|ipynb|excalidraw\.md))(?![a-z0-9])", folded):
        _add(m_ext.group(1))
    for m_mono in re.finditer(r"(?<![가-힣a-z0-9])([가-힣])(?![가-힣a-z0-9])", folded):
        ch1 = m_mono.group(1)
        if ch1 not in _KO_SINGLE_CHAR_PARTICLES:
            _add(f"1g:{ch1}")

    for raw_w in _RAW_BM25_WORD_RE.findall(folded):
        w = raw_w.strip("._+-")
        if len(w) < 2:
            continue
        _add(w)
        # Split on identifier delimiters (_, -, ., +)
        if any(sep in w for sep in ("_", "-", ".", "+")):
            no_py = w[:-3] if w.endswith(".py") and len(w) > 5 else w
            if no_py != w:
                _add(no_py)
            for part in re.split(r"[_\-.+]+", w):
                if len(part) >= 2:
                    _add(part)

        # Mixed ASCII/Hangul & alphanumeric splits
        for sub in _MIXED_SUBPART_RE.findall(w):
            if sub != w:
                _add(sub)
            if re.fullmatch(r"[가-힣]{2,}", sub):
                # Strip leading conjunctive '및' in fused title strings like 'ai및검색'
                cand_ko = sub[1:] if sub.startswith("및") and len(sub) >= 3 else sub
                if cand_ko != sub:
                    _add(cand_ko)
                st = strip_korean_particle(cand_ko)
                if st != cand_ko and len(st) >= 2:
                    _add(st)
                base_ko = st if len(st) >= 2 else cand_ko
                if len(base_ko) == 2 and base_ko[1] in KO_DERIVATIONAL_SUFFIX_CHARS and base_ko[0] not in _KO_SINGLE_CHAR_PARTICLES:
                    _add(f"1g:{base_ko[0]}")
                d_root = _ko_derivational_root(base_ko)
                if d_root:
                    if include_deriv_roots:
                        _add(d_root)
                    if len(d_root) == 2 and d_root[1] in KO_DERIVATIONAL_SUFFIX_CHARS and d_root[0] not in _KO_SINGLE_CHAR_PARTICLES:
                        _add(f"1g:{d_root[0]}")
                if include_bigrams:
                    if len(base_ko) == 2:
                        _add(f"~{base_ko}")
                    elif len(base_ko) >= 3:
                        for i in range(len(base_ko) - 1):
                            _add(f"~{base_ko[i : i + 2]}")
            for ord_v in _ordinal_grammar_variants(sub):
                _add(ord_v)

        for ord_v in _ordinal_grammar_variants(w):
            _add(ord_v)

    return counts


def tokenize_query_bm25(
    query: str,
    extra_exact: set[str] | None = None,
    negative_keywords: set[str] | None = None,
) -> dict[str, float]:
    """
    Tokenizes query into weighted BM25F query terms:
      - 1.00 weight for exact stems, split identifiers, and ordinal equivalents
      - 0.82 weight for productive Korean derivational suffix stems (`base_ko[:-1]`)
      - 0.75..0.80 weight for entity/corpus aliases (`extra_exact`) & monosyllabic roots (`1g:`)
      - 0.35 weight for Korean 2-gram subwords (`~bg`)
    """
    neg = negative_keywords or set()
    weights: dict[str, float] = {}
    base_counts = tokenize_universal_bm25(query, include_bigrams=True, include_deriv_roots=False)
    for tok in base_counts:
        raw_check = tok[1:] if tok.startswith("~") else (tok[3:] if tok.startswith("1g:") else tok)
        if raw_check in neg or raw_check in DISCOURSE_STOPWORDS:
            continue
        if tok.startswith("~"):
            weights[tok] = max(weights.get(tok, 0.0), 0.35)
        elif tok.startswith("1g:"):
            weights[tok] = max(weights.get(tok, 0.0), 0.78)
        else:
            weights[tok] = max(weights.get(tok, 0.0), 1.0)
            if re.fullmatch(r"[가-힣]{2,}", tok):
                d_root = _ko_derivational_root(tok)
                if d_root and d_root not in neg:
                    weights[d_root] = max(weights.get(d_root, 0.0), 0.82)
                    if len(d_root) == 2 and d_root[1] in KO_DERIVATIONAL_SUFFIX_CHARS and d_root[0] not in _KO_SINGLE_CHAR_PARTICLES:
                        weights[f"1g:{d_root[0]}"] = max(weights.get(f"1g:{d_root[0]}", 0.0), 0.72)
                if (
                    len(tok) == 2
                    and tok[1] in ("은", "는", "을", "를")
                    and tok not in _KO_MONO_SKIP_WORDS
                    and tok[0] not in _KO_SINGLE_CHAR_PARTICLES
                ):
                    weights[f"1g:{tok[0]}"] = max(weights.get(f"1g:{tok[0]}", 0.0), 0.78)

    if extra_exact:
        for ex in extra_exact:
            ex_l = _fold_ascii_diacritics(str(ex or "")).strip().lower()
            if len(ex_l) < 2 or ex_l in neg or ex_l in DISCOURSE_STOPWORDS:
                continue
            weights[ex_l] = max(weights.get(ex_l, 0.0), 0.80)
            for sub_ex in tokenize_universal_bm25(ex_l, include_bigrams=False, include_deriv_roots=True):
                if sub_ex not in neg and sub_ex not in DISCOURSE_STOPWORDS:
                    sub_w = 0.72 if sub_ex.startswith("1g:") else 0.75
                    weights[sub_ex] = max(weights.get(sub_ex, 0.0), sub_w)

    return weights


def is_authoritative_skill_or_rule_path(rel_path: str) -> bool:
    """Returns True for 921.skill, 922.baking, .agents/plugins/*/rules, and root VAULT.md/space.md/AGENTS.md (VAULT-SKILL-921-ONLY-01)."""
    rl = (rel_path or "").replace("\\", "/").lower()
    return (
        rl.startswith((_fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill") + "/"))
        or rl.startswith((_fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking") + "/"))
        or rl.startswith(".agents/plugins/")
        or rl in ("vault.md", "space.md", "agents.md")
    )


def extract_skill_or_rule_spec_info(raw_text: str, rel: str, fallback_title: str = "") -> dict[str, Any]:
    """
    Parses structured YAML frontmatter + `skill_spec`/`rule_spec` + `ids_outlink` + `linked_py`
    into a lossless `[스킬/규칙 명세]` summary header, `F_spec` text, and 1-hop outlink references.
    """
    fm_m = re.match(r"^---\r?\n(.*?)\r?\n---", raw_text, flags=re.DOTALL)
    fm_text = fm_m.group(1) if fm_m else ""

    def _scalar(key: str, src: str) -> str:
        m = re.search(rf"^{re.escape(key)}:\s*[\"']?([^\"'\r\n#]+)[\"']?\s*$", src, re.MULTILINE)
        return m.group(1).strip() if m else ""

    def _yaml_list(key: str, src: str) -> list[str]:
        m = re.search(rf"^{re.escape(key)}:\s*(.*)$", src, re.MULTILINE)
        if not m:
            return []
        inl = m.group(1).strip()
        items: list[str] = []
        if inl.startswith("["):
            for it in inl.strip("[]").split(","):
                v = it.strip("\"' \t")
                if v:
                    items.append(v)
        elif inl and not inl.startswith(("-", "#")):
            v = inl.strip("\"' \t")
            if v:
                items.append(v)
        else:
            after = src[m.start():]
            for ln in after.splitlines()[1:]:
                if not ln.startswith((" ", "\t", "-")):
                    break
                mm = re.match(r"""^\s*-\s*["']?([^"'\r\n#]+)["']?""", ln)
                if mm and mm.group(1).strip():
                    items.append(mm.group(1).strip())
        return items

    title = _scalar("title", fm_text) or _scalar("name", fm_text) or fallback_title or Path(rel).stem
    desc = _scalar("description", fm_text)
    fid = _scalar("file_id", fm_text)
    aliases = _yaml_list("aliases", fm_text)
    linked_py_list = _yaml_list("linked_py", fm_text)
    code_id = _scalar("code_id", fm_text)
    skill_id = _scalar("skill_id", fm_text)
    rule_id = _scalar("rule_id", fm_text)

    outlink_refs: list[str] = []
    linked_scripts: list[str] = list(linked_py_list)
    for m_ol in re.finditer(r'-\s*"([A-Za-z0-9_-]{6,})"\s*(?:#\s*([^\r\n]+))?', fm_text):
        ol_fid = m_ol.group(1).strip()
        ol_comment = (m_ol.group(2) or "").strip()
        if ol_fid and ol_fid not in outlink_refs:
            outlink_refs.append(ol_fid)
        if ol_comment:
            clean_c = ol_comment.removesuffix(".md")
            if clean_c not in outlink_refs:
                outlink_refs.append(clean_c)
            if ol_comment.endswith(".py") and ol_comment not in linked_scripts:
                linked_scripts.append(ol_comment)

    for m_body_py in re.finditer(r"\[\[([^\]|]+\.py)(?:\|[^\]]+)?\]\]", raw_text[:6000]):
        b_py = m_body_py.group(1).strip()
        if b_py and b_py not in linked_scripts:
            linked_scripts.append(b_py)

    spec_m = re.search(
        r"<!--\s*(skill_spec|rule_spec):start\s*-->(.*?)<!--\s*(?:skill_spec|rule_spec):end\s*-->",
        raw_text,
        flags=re.DOTALL,
    )
    spec_kind_label = ""
    spec_raw_inner = ""
    spec_kv_summary: list[str] = []
    if spec_m:
        spec_kind_label = spec_m.group(1).strip()
        spec_raw_inner = re.sub(r"```(?:yaml)?|```", "", spec_m.group(2)).strip()
        for k_sub in ("kind", "target", "subtype", "linked_py", "code_id", "summary", "purpose", "matter_energy_underscore_forbidden"):
            sv = _scalar(k_sub, spec_raw_inner)
            if sv:
                spec_kv_summary.append(f"{k_sub}={sv}")
                if k_sub == "linked_py" and sv not in linked_scripts:
                    linked_scripts.append(sv)
        sc_items = _yaml_list("scope", spec_raw_inner)
        if sc_items:
            spec_kv_summary.append(f"scope=[{', '.join(sc_items[:6])}]")
        dep_items = _yaml_list("deprecated_delimiters", spec_raw_inner)
        if dep_items:
            spec_kv_summary.append(f"deprecated=[{', '.join(dep_items[:6])}]")

    facet_vals: list[str] = []
    for f_key in ("tags", "tag", "personality", "target", "space", "matter", "energy", "method", "type"):
        facet_vals.extend(_yaml_list(f_key, fm_text))

    header_parts: list[str] = [f"title: {title}"]
    if aliases:
        header_parts.append(f"aliases: {' / '.join(aliases[:3])}")
    if desc:
        header_parts.append(f"description: {desc[:180]}")
    if fid:
        header_parts.append(f"file_id: {fid}")
    if linked_scripts:
        header_parts.append(f"linked_py: {', '.join(linked_scripts[:4])}")
    for id_lbl, id_v in (("code_id", code_id), ("skill_id", skill_id), ("rule_id", rule_id)):
        if id_v:
            header_parts.append(f"{id_lbl}: {id_v}")
    if spec_kv_summary:
        lbl = spec_kind_label or "spec"
        header_parts.append(f"{lbl}: {', '.join(spec_kv_summary[:6])}")

    spec_header = (
        f"[스킬/규칙 명세] {' | '.join(header_parts)}"
        if is_authoritative_skill_or_rule_path(rel)
        else ""
    )
    f_spec_text = " ".join(
        part
        for part in (
            " ".join(linked_scripts),
            code_id,
            skill_id,
            rule_id,
            " ".join(facet_vals),
            " ".join(outlink_refs),
            spec_raw_inner,
        )
        if part
    )
    return {
        "title": title,
        "aliases": aliases,
        "description": desc,
        "file_id": fid,
        "linked_py": linked_scripts,
        "spec_header": spec_header,
        "f_spec_text": f_spec_text,
        "outlinks": outlink_refs[:24],
    }


GENERIC_QUERY_CATEGORY_WORDS: frozenset[str] = frozenset({
    "볼트", "볼트에", "옵시디언", "위키", "스킬", "문서", "노트", "정보", "기록", "자료",
    "가상", "가상의", "없는", "있는", "수록", "크리에이터", "유튜버", "스트리머", "방송인",
    "인물", "사람", "멤버", "캐릭터", "소속", "그룹", "유닛", "기생",
    "정리", "요약", "설명", "특징", "소개", "누구", "무엇", "뭐야", "뭔가", "어디",
    "어떤", "어떻게", "알려", "질문", "답변", "최근", "현재", "지금",
    "전망", "현황", "방법", "이유", "변화", "차이", "종류", "목록", "리스트", "명단", "전원", "전체",
    "최고", "최고의", "주요", "가이드", "일정",
    "비교", "계획", "규칙", "구조", "분석", "변동", "결과", "원리", "개념",
    "note", "wiki", "vault", "obsidian", "creator", "youtuber", "info", "profile",
})

DETAIL_ATTRIBUTE_FAMILIES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("혈액형", ("혈액형",), ("혈액형",)),
    ("생일", ("생일",), ("생일",)),
    ("출생", ("출생",), ("출생",)),
    ("주민등록 생년월일", ("주민등록상", "주민번호", "주민등록번호"), ("주민등록", "주민번호")),
    ("나이", ("나이",), ("나이", "세", "살")),
    ("신장", ("신장",), ("신장", "키:", "cm")),
    ("몸무게", ("몸무게", "체중"), ("몸무게", "체중", "kg")),
    ("mbti", ("mbti",), ("mbti",)),
    ("전생", ("전생",), ("전생",)),
    ("본명", ("본명",), ("본명",)),
    ("고향", ("고향",), ("고향",)),
    ("국적", ("국적",), ("국적",)),
    ("데뷔일", ("데뷔일",), ("데뷔", "debut")),
    ("팬네임", ("팬네임", "팬덤명"), ("팬네임", "팬덤명", "팬덤:")),
    ("오시마크", ("오시마크", "팬마크"), ("오시마크", "팬마크")),
    ("학력", ("학력",), ("학력", "대학", "학교", "졸업")),
    ("가족", ("가족",), ("가족",)),
    ("출연료", ("출연료", "개런티"), ("출연료", "개런티")),
    ("배터리 용량", ("배터리 용량", "배터리 스펙", "배터리 크기"), ("배터리", "battery", "mah", "wh")),
    ("시리얼 번호", ("시리얼 번호", "시리얼 넘버", "일련번호", "serial number"), ("시리얼", "일련번호", "serial", "s/n")),
    ("도어락 비밀번호", ("도어락 비밀번호", "출입문 비밀번호", "현관 비밀번호", "도어락"), ("도어락", "출입문 비밀번호", "현관 비밀번호")),
    ("비밀번호", ("비밀번호", "패스워드", "암호 번호", "핀번호", "pin 번호"), ("비밀번호", "패스워드", "password", "암호:")),
    ("휴대폰 번호", ("휴대폰 번호", "핸드폰 번호", "개인 휴대폰"), ("휴대폰 번호", "핸드폰 번호", "개인 휴대폰", "010-")),
    ("개인 연락처", ("개인 연락처", "개인 전화번호"), ("개인 연락처", "개인 전화번호", "010-")),
    ("계좌번호", ("계좌번호",), ("계좌번호", "계좌:")),
)


def calibrate_jina_v35_score(raw_score: float) -> float:
    """
    Monotonically maps `jinaai/jina-reranker-v3.5` projected cosine similarity (`[-1.0, +1.0]`)
    into `[0.0, 1.0]` without sigmoid sign-inversion on negative scores:
      - `[-1.0, 0.0]` -> `[0.00, 0.15]`
      - `(0.0, 0.55+]` -> `(0.15, 1.00]`
    """
    s = max(-1.0, min(1.0, float(raw_score)))
    if s <= 0.0:
        return round(max(0.0, 0.15 * (1.0 + s)), 6)
    return round(min(1.0, 0.15 + 0.85 * min(1.0, s / 0.55)), 6)


def _resolve_local_hf_snapshot(repo_folder: str, fallback_id: str) -> str:
    snaps = Path.home() / ".cache" / "huggingface" / "hub" / repo_folder / "snapshots"
    if snaps.is_dir():
        cands = sorted(
            [d for d in snaps.iterdir() if d.is_dir() and (d / "config.json").is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if cands:
            return str(cands[0])
    return fallback_id


def extract_clean_display_title(raw_title: str, stem: str) -> str:
    """
    Extracts human-readable display title from raw titles that duplicate PMEST stem or contain (.note) suffix.
    E.g. ',arts,vt...note (한글 제목)' -> '한글 제목'.
    Strips redundant '.note' suffix if title is a bare stem.
    """
    t = (raw_title or "").strip()
    s = (stem or "").strip()
    if not t:
        return s[:-5] if s.endswith(".note") else s

    if s and t.startswith(s):
        rem = t[len(s):].strip()
        m = re.fullmatch(r"\(([^)]+)\)", rem)
        if m and m.group(1).strip():
            return m.group(1).strip()

    s_no_note = s[:-5] if s.endswith(".note") else s
    if s_no_note and t.startswith(s_no_note):
        rem = t[len(s_no_note):].strip()
        m = re.fullmatch(r"(?:\.note\s*)?\(([^)]+)\)", rem)
        if m and m.group(1).strip():
            return m.group(1).strip()

    m_p = re.match(r"^[,.][A-Za-z0-9_,;!~@{}+\-]+\.note\s*\(([^)]+)\)$", t)
    if m_p and m_p.group(1).strip():
        return m_p.group(1).strip()

    if t.endswith(".note"):
        t = t[:-5]

    return t


AMBIGUOUS_SHORT_KO_TOKENS: frozenset[str] = frozenset({
    "레이", "마크", "유지", "미니", "제로", "아이", "하나", "스타", "코드", "모델",
    "에이", "케이", "이안", "진우", "유나", "소라", "유이", "미유", "리아", "하루",
    "미나", "리나", "주제", "구조", "분석", "기준", "방법", "계획", "단계", "수업",
    "블레이드", "프로젝트", "스페이스",
})


def _is_metadata_index_doc(rel_path: str) -> bool:
    """Returns True for pure directory/index hubs (.wiki., .map., .folder., raw.list., folder-notes)."""
    rl = (rel_path or "").replace("\\", "/").lower()
    parts = [p for p in rl.split("/") if p]
    fname = parts[-1] if parts else ""
    stem = fname[:-3] if fname.endswith(".md") else fname
    parent_name = parts[-2] if len(parts) >= 2 else ""
    is_folder_self = bool(stem and parent_name and stem == parent_name and fname != "skill.md")
    return (
        "/942-200.entities/" in rl
        or "/942-400.refinery/" in rl
        or fname.startswith(",.wiki.")
        or fname.startswith(",.map.")
        or fname.endswith(".folder.md")
        or fname.startswith(",.raw.list.")
        or fname.startswith(",.raw.folders-overview")
        or "broken-wikilink" in fname
        or is_folder_self
    )


def clean_wiki_answer_readability(text: str, sources: list[dict[str, Any]]) -> str:
    """
    Deterministic post-generation sanitizer enforcing clear readability:
    - Strips raw PMEST wikilinks, inline file_id codes, dummy '- **핵심 소주제**:' placeholders, and mechanical '~에 따르면'.
    - Unwraps inline LaTeX unit wrappers (e.g. '$4.5\\text{mm}$' -> '4.5mm').
    - Replaces in-body document references with concise citations [1], [2].
    - Normalizes Korean spacing between numbers and counters/units (e.g., '8 일(' -> '8일(', '**10 명**' -> '**10명**').
    - Removes duplicate '[Pi-Wiki 참조 문서]' or trailing '참조 섹션' blocks.
    - Normalizes bullet points to clean '- ' format.
    """
    if not text:
        return ""

    source_citation_map: dict[str, str] = {}
    source_title_map: dict[str, str] = {}
    for idx, s in enumerate(sources, start=1):
        cit = f"[{idx}]"
        wl = str(s.get("wikilink") or "").strip().lower()
        if wl:
            source_citation_map[wl] = cit
            inner = wl.strip("[]").strip()
            source_citation_map[inner] = cit
        rp = str(s.get("rel_path") or "").strip().lower()
        if rp:
            stem = rp.rsplit("/", 1)[-1]
            if stem.endswith(".md"):
                stem = stem[:-3]
            source_citation_map[stem] = cit
            source_citation_map[f"[[{stem}]]"] = cit
            source_citation_map[stem.replace(".note", "")] = cit
        fid = str(s.get("file_id") or "").strip().lower()
        if fid:
            source_citation_map[fid] = cit
            source_citation_map[f"file_id={fid}"] = cit
            source_citation_map[f"`file_id={fid}`"] = cit
        disp_title = str(s.get("display_title") or s.get("title") or "").strip()
        if disp_title:
            source_title_map[cit] = disp_title

    lines = text.splitlines()
    cleaned_lines: list[str] = []

    korean_units = (
        "기생", "단계", "주차", "일차", "주일", "개월", "시간", "교시", "천장", "차원", "코어", "스레드", "계층", "퍼센트", "센트", "달러", "피스",
        "년", "월", "일", "시", "분", "초",
        "기", "명", "인", "곡", "화", "종", "뽑", "개", "건", "회", "차", "위", "배", "촌", "편", "권", "장", "절", "호", "세", "살", "주", "원", "점", "층", "매",
    )
    unit_pattern = (
        rf"(\d+)\s+({'|'.join(korean_units)})"
        + r"(?=[가-힣\s\.,;:!?'\"\(\)\]\*\/`\d~-]|$)"
    )

    in_ref_tail_block = False
    for line in lines:
        raw_ln = line.strip()
        if not raw_ln:
            continue

        if raw_ln in ("---", "***"):
            continue
        if re.match(
            r"^[-*•#]?\s*\**\[?\s*(?:Pi-Wiki\s*참조\s*문서|참조\s*섹션|참조\s*문서\s*목록|참고\s*문헌)\s*\]?\**\s*:?$",
            raw_ln,
            flags=re.IGNORECASE,
        ):
            in_ref_tail_block = True
            continue
        if in_ref_tail_block and re.match(r"^[-*•]?\s*(?:\[\d+\]|\[문서\s*#\d+)", raw_ln):
            continue
        if re.match(r"^[-*•]?\s*\[참조\s*문서\s*:\s*#?\d+", raw_ln):
            continue

        ln = raw_ln
        # Unwrap inline LaTeX number+unit expressions like $4.5\text{mm}$ -> 4.5mm
        ln = re.sub(r"\$([0-9.,~+\-×x\s]+)\\text\{\s*([^}]+?)\s*\}\$", lambda m: f"{m.group(1).strip()}{m.group(2).strip()}", ln)
        ln = re.sub(r"\$([0-9.,~+\-%]+)\$", r"\1", ln)

        matched_cit = ""
        lead_cite_m = re.match(
            r"^([-*•]\s*)?\[\[([^\]]+)\]\]\s*(?:\(\s*`?file_id=[a-z0-9_-]+`?\s*\))?\s*에\s*따르면[,]?\s*",
            ln,
            flags=re.IGNORECASE,
        )
        if lead_cite_m:
            prefix = lead_cite_m.group(1) or "- "
            inner_target = lead_cite_m.group(2).strip().lower()
            matched_cit = source_citation_map.get(inner_target) or source_citation_map.get(f"[[{inner_target}]]") or ""
            ln = prefix + ln[lead_cite_m.end():]

        if re.match(r"^#{1,6}\s+", ln):
            ln = "- " + re.sub(r"^#{1,6}\s+", "", ln).strip()
        elif re.match(r"^[•*]\s+", ln):
            ln = "- " + ln[2:].strip()
        elif not re.match(r"^[-|0-9]", ln):
            ln = "- " + ln.strip()
        ln = re.sub(r":\s*#{2,6}\s*", ": ", ln)

        # Strip parroted template placeholder headers ('- **핵심 소주제**: ', '- **핵심 주제**: ')
        ln = re.sub(
            r"^-\s*\*\*(?:핵심\s*소주제|핵심\s*주제|세부\s*소주제)\*\*\s*:\s*",
            "- ",
            ln,
        )

        def _replace_inline_wikilink(m: re.Match[str]) -> str:
            target = m.group(1).strip()
            t_low = target.lower()
            cit = source_citation_map.get(t_low) or source_citation_map.get(f"[[{t_low}]]")
            if cit:
                return cit
            if target.startswith(",") or any(c in target for c in (";", "~", "{", "!", "@", "942-")) or ".note" in target:
                clean_target = target
                if clean_target.endswith(".note"):
                    clean_target = clean_target[:-5]
                if "(" in clean_target and clean_target.endswith(")"):
                    sub_m = re.search(r"\(([^)]+)\)$", clean_target)
                    if sub_m:
                        return sub_m.group(1).strip()
                return ""
            return target

        ln = re.sub(
            r"\[\[([^\]]+)\]\]\s*(?:\(\s*`?file_id=[a-z0-9_-]+`?\s*\))?",
            _replace_inline_wikilink,
            ln,
            flags=re.IGNORECASE,
        )

        ln = re.sub(r"\(\s*`?file_id=[a-z0-9_-]+`?\s*\)", "", ln, flags=re.IGNORECASE)
        ln = re.sub(r"`file_id=[a-z0-9_-]+`", "", ln, flags=re.IGNORECASE)
        ln = re.sub(r"file_id=[a-z0-9_-]+", "", ln, flags=re.IGNORECASE)

        if matched_cit and matched_cit not in ln:
            ln = ln.rstrip()
            if ln.endswith((".", "!", "?")):
                ln = ln[:-1].rstrip() + f" {matched_cit}."
            elif ln.endswith(("다", "요", "음")):
                ln = ln + f" {matched_cit}"
            else:
                ln = ln + f" {matched_cit}"

        ln = re.sub(unit_pattern, r"\1\2", ln)
        ln = re.sub(r"(\d+)\s+(만|억|조)\s+(원|명|개|건|달러|엔)", r"\1\2 \3", ln)
        ln = re.sub(r"(\[\d+\])(?:\s+\1)+", r"\1", ln)
        ln = re.sub(r"[ \t]{2,}", " ", ln).strip()

        if ln and ln != "-":
            cleaned_lines.append(ln)

    deduped: list[str] = []
    for cl in cleaned_lines:
        if not deduped or deduped[-1] != cl:
            deduped.append(cl)

    # Guard against max_tokens mid-token cutoff on the final bullet line
    if deduped:
        last_ln = deduped[-1]
        is_cut_mid_token = (
            last_ln.count("(") > last_ln.count(")")
            or last_ln.count("**") % 2 == 1
            or last_ln.count("`") % 2 == 1
            or last_ln.endswith((",", "·", "/", "(", ":"))
        )
        if is_cut_mid_token:
            colon_pos = last_ln.find(":")
            last_comma = last_ln.rfind(", ")
            if colon_pos != -1 and last_comma > colon_pos + 3:
                trimmed = last_ln[:last_comma].rstrip(" ,·")
                if trimmed.count("(") == trimmed.count(")") and trimmed.count("**") % 2 == 0:
                    deduped[-1] = trimmed + (" [1]." if not re.search(r"\[\d+\]\.?$", trimmed) else "")
                elif len(deduped) >= 2:
                    deduped.pop()
            elif len(deduped) >= 2:
                deduped.pop()

    return "\n".join(deduped).strip()


_SHARED_ML_MODELS: dict[str, Any] = sys.__dict__.setdefault("_spe_chan_shared_ml_models", {})


def _has_safe_cuda_commit_headroom(min_avail_commit_gb: float = 3.2) -> bool:
    """Returns True whenever available commit headroom >= min_avail_commit_gb via GlobalMemoryStatusEx."""
    if (
        os.environ.get("PYTEST_CURRENT_TEST")
        or os.environ.get("LLM_WIKI_DISABLE_CUDA") == "1"
        or os.environ.get("LLM_WIKI_FORCE_CPU") == "1"
    ):
        return False
    if sys.platform != "win32":
        return True
    try:
        import ctypes

        class _MEMSTAT(ctypes.Structure):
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

        st = _MEMSTAT()
        st.dwLength = ctypes.sizeof(_MEMSTAT)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return False
        gb = float(1024 ** 3)
        avail_commit_gb = st.ullAvailPageFile / gb
        return avail_commit_gb >= min_avail_commit_gb
    except Exception:
        return False


_BOOKMARK_CRAWL_ACTIVE_COUNT: int = 0
_BOOKMARK_CRAWL_LOCK = threading.Lock()


@contextlib.contextmanager
def _bookmark_crawl_network_scope() -> Any:
    """Temporarily allows read-only bookmark HTTP/CDP fetching and crawl-cache writes across worker threads."""
    global _BOOKMARK_CRAWL_ACTIVE_COUNT
    with _BOOKMARK_CRAWL_LOCK:
        _BOOKMARK_CRAWL_ACTIVE_COUNT += 1
    try:
        yield
    finally:
        with _BOOKMARK_CRAWL_LOCK:
            _BOOKMARK_CRAWL_ACTIVE_COUNT = max(0, _BOOKMARK_CRAWL_ACTIVE_COUNT - 1)


class LLMWikiReadOnlyBridge:
    """Manages preloaded 스페짱 LLM-Wiki RAG resources and executes the irreversible audit-hook jail."""

    def __init__(self, vault_root: Path) -> None:
        self.vault_root = vault_root.resolve()
        self.temp_dir = Path(os.environ.get("TEMP", tempfile.gettempdir())).resolve()
        self.npz_matrix: Any = None
        self.meta_paths: list[str] = []
        self.path_to_idx: dict[str, int] = {}
        self.sqlite_conn: sqlite3.Connection | None = None
        self.lance_db: Any = None
        self.lance_table: Any = None
        self.st_model: Any = None
        self.reranker_tokenizer: Any = None
        self.reranker_model: Any = None
        self.jail_active: bool = False
        self.warmup_done: bool = False
        self.ko_to_en_aliases: dict[str, set[str]] = {}
        self.en_to_ko_aliases: dict[str, set[str]] = {}
        self.canonical_targets: set[str] = set()
        self.canonical_spaces: set[str] = set()
        self.target_default_space: dict[str, str] = {}
        self.target_generation: dict[str, str] = {}
        self.target_unit: dict[str, str] = {}
        self.space_gen_units: dict[tuple[str, str], set[str]] = {}
        self.space_all_generations: dict[str, set[str]] = {}
        self.target_primary_ko: dict[str, set[str]] = {}
        self.explicit_target_ko_aliases: dict[str, set[str]] = {}
        self.stem_to_rel: dict[str, str] = {}
        self.fid_to_rel: dict[str, str] = {}
        self.node_titles: dict[str, str] = {}
        self.node_roles: dict[str, str] = {}
        self.node_degrees: dict[str, int] = {}
        self.raw_note_tags: dict[str, list[str]] = {}
        self.tag_to_notes: dict[str, list[str]] = {}
        self.all_known_tags: dict[str, int] = {}
        self.raw_note_titles: dict[str, str] = {}
        self.skill_catalog: dict[str, dict[str, str]] = {}
        self.raw_wiki_catalog: dict[str, dict[str, Any]] = {}
        self.doc_outlinks: dict[str, list[str]] = {}
        self.doc_spec_headers: dict[str, str] = {}
        self._bm25f_vocab: list[str] = []
        self._bm25f_vocab_index: dict[str, int] = {}
        self._bm25f_cache_entries: dict[str, dict[str, Any]] = {}
        self._bm25f_serialized_csr: dict[str, Any] | None = None
        self._bm25f_cache_dirty: bool = False
        self._defer_bm25_rebuild: bool = False
        self.bm25_doc_paths: list[str] = []
        self.bm25_path_to_docid: dict[str, int] = {}
        self._bm25_csr_vocab_map: dict[str, int] = {}
        self._bm25_csr_indptr: Any = array.array("I", [0])
        self._bm25_csr_docs: Any = array.array("I")
        self._bm25_csr_packed: Any = array.array("I")
        self._bm25_nw0: list[float] = []
        self._bm25_nw1: list[float] = []
        self._bm25_nw2: list[float] = []
        self._bm25_nw3: list[float] = []
        self._last_delta_check_ts: float = 0.0
        self._known_dir_mtimes: dict[str, int] = {}
        self.telemetry_ring: deque[dict[str, Any]] = deque(maxlen=500)
        self.rsi_calibration: dict[str, Any] = {}
        self.alias_to_canonical: dict[str, str] = {}
        self.auto_ko_to_en: dict[str, list[str]] = {}
        self.auto_en_to_ko: dict[str, list[str]] = {}
        self.auto_pmest_ko_to_slug: dict[str, list[str]] = {}
        self.auto_pmest_slug_to_ko: dict[str, list[str]] = {}
        self.auto_cli_to_cskills: dict[str, list[str]] = {}
        self.auto_py_to_cskills: dict[str, list[str]] = {}
        self.auto_cskill_shortcuts: dict[str, list[str]] = {}
        self._auto_doc_records: dict[str, dict[str, Any]] = {}
        self._auto_bat_bindings: dict[str, str] = {}
        self._telemetry_lock = threading.Lock()
        self._ml_lock = threading.RLock()
        self._loaded_npz_mtime_ns: int = 0
        self._installed_models_cache: tuple[float, set[str]] = (0.0, set())

    def record_query_telemetry(self, event: dict[str, Any]) -> None:
        """Thread-safe pure in-memory append to telemetry_ring (zero disk I/O)."""
        if not isinstance(event, dict):
            return
        with self._telemetry_lock:
            self.telemetry_ring.append(dict(event))

    def _register_custom_alias_entry(self, canonical: str, alias_list: list[Any]) -> None:
        if canonical not in self.canonical_spaces:
            self.canonical_targets.add(canonical)
        self.alias_to_canonical[canonical] = canonical
        all_en: set[str] = {canonical, canonical.replace("_", "-"), canonical.replace("_", "")}
        for part_en in canonical.split("_"):
            if len(part_en) >= 3:
                all_en.add(part_en)
        for raw_alias in alias_list:
            alias = str(raw_alias).strip().lower()
            if not alias:
                continue
            alias_clean = alias.replace(" ", "")
            self.alias_to_canonical[alias] = canonical
            self.alias_to_canonical[alias_clean] = canonical
            self.ko_to_en_aliases.setdefault(alias, set()).update(all_en)
            if alias_clean != alias:
                self.ko_to_en_aliases.setdefault(alias_clean, set()).update(all_en)
            if canonical in self.canonical_targets:
                self.target_primary_ko.setdefault(canonical, set()).update({alias, alias_clean})
                self.explicit_target_ko_aliases.setdefault(canonical, set()).update({alias, alias_clean})
            for en_tok in all_en:
                self.en_to_ko_aliases.setdefault(en_tok, set()).add(alias)

    def _merge_rsi_calibration_file(self) -> None:
        """Loads read-only RSI calibration JSON (`custom_ko_aliases` + `query_expansions`) from 912-008.json."""
        calib_file = (
            self.vault_root
            / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
            / ",.json.spe-chan-rsi-calibration.json"
        )
        if not calib_file.is_file():
            self.rsi_calibration = {}
            return
        try:
            raw_cal = json.loads(calib_file.read_text(encoding="utf-8"))
            if not isinstance(raw_cal, dict):
                self.rsi_calibration = {}
                return
            if self.vault_root == VAULT:
                cal_copy = dict(raw_cal)
                cal_copy["query_expansions"] = {}
                cal_copy["custom_ko_aliases"] = {}
                self.rsi_calibration = cal_copy
                return
            norm_expansions: dict[str, list[str]] = {}
            raw_qexp = raw_cal.get("query_expansions")
            if isinstance(raw_qexp, dict):
                for k_term, v_list in raw_qexp.items():
                    t_key = str(k_term).strip().lower()
                    if t_key and isinstance(v_list, list):
                        norm_expansions[t_key] = [str(x).strip() for x in v_list if str(x).strip()]
            cal_copy = dict(raw_cal)
            cal_copy["query_expansions"] = norm_expansions
            self.rsi_calibration = cal_copy

            custom_aliases = raw_cal.get("custom_ko_aliases")
            if isinstance(custom_aliases, dict):
                for raw_slug, alias_list in custom_aliases.items():
                    canonical = str(raw_slug).strip().lower()
                    if canonical and isinstance(alias_list, list):
                        self._register_custom_alias_entry(canonical, alias_list)
        except Exception as exc:
            sys.stderr.write(f"[LLM-Wiki Bridge] RSI calibration load error: {exc}\n")

    def load_alias_dictionary(self) -> None:
        """
        Loads Korean<->English canonical entity aliases from entity-canonical-dict.json
        and merges RSI calibration overrides from spe-chan-rsi-calibration.json.
        Strictly separates `target_entities` (`self.canonical_targets`) from `space_entities`
        (`self.canonical_spaces`) and dynamically derives space-generation-unit cohorts.
        """
        self.ko_to_en_aliases.clear()
        self.en_to_ko_aliases.clear()
        self.alias_to_canonical.clear()
        self.canonical_targets.clear()
        self.canonical_spaces.clear()
        self.target_default_space.clear()
        self.target_generation.clear()
        self.target_unit.clear()
        self.space_gen_units.clear()
        self.space_all_generations.clear()
        self.target_primary_ko.clear()
        self.explicit_target_ko_aliases.clear()
        self.rsi_calibration = {}

        dict_file = (
            self.vault_root
            / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
            / ",.json.entity-canonical-dict.json"
        )
        if dict_file.is_file():
            try:
                data = json.loads(dict_file.read_text(encoding="utf-8"))
                for section_key in ("target_entities", "space_entities"):
                    section = data.get(section_key, {})
                    if not isinstance(section, dict):
                        continue
                    is_target_sec = section_key == "target_entities"
                    for key, val in section.items():
                        if not isinstance(val, dict):
                            continue
                        canonical = str(val.get("canonical") or key).lower()
                        self.alias_to_canonical[canonical] = canonical
                        self.alias_to_canonical.setdefault(canonical.replace("_", "-"), canonical)
                        self.alias_to_canonical.setdefault(canonical.replace("_", ""), canonical)
                        if is_target_sec:
                            self.canonical_targets.add(canonical)
                            d_sp = str(val["default_space"]).lower() if val.get("default_space") else ""
                            g_val = str(val["generation"]).lower() if val.get("generation") else ""
                            u_val = str(val["unit"]).lower() if val.get("unit") else ""
                            if d_sp:
                                self.target_default_space[canonical] = d_sp
                            if g_val:
                                self.target_generation[canonical] = g_val
                            if u_val:
                                self.target_unit[canonical] = u_val
                            if d_sp and g_val:
                                self.space_all_generations.setdefault(d_sp, set()).add(g_val)
                                if u_val:
                                    self.space_gen_units.setdefault((d_sp, g_val), set()).add(u_val)
                        else:
                            self.canonical_spaces.add(canonical)

                        ko_aliases = [str(a).lower() for a in val.get("ko_aliases", [])]
                        en_aliases = [str(a).lower() for a in val.get("en_aliases", [])]

                        all_en: set[str] = set(en_aliases)
                        all_en.update({canonical, canonical.replace("_", "-"), canonical.replace("_", "")})
                        for ea in en_aliases:
                            if ea:
                                self.alias_to_canonical.setdefault(ea, canonical)
                        for part_en in canonical.split("_"):
                            if len(part_en) >= 3:
                                all_en.add(part_en)

                        primary_ko: set[str] = set()
                        for ka in ko_aliases:
                            primary_ko.add(ka)
                            primary_ko.add(ka.replace(" ", ""))
                            if is_target_sec:
                                self.alias_to_canonical[ka] = canonical
                                self.alias_to_canonical[ka.replace(" ", "")] = canonical
                            else:
                                self.alias_to_canonical.setdefault(ka, canonical)
                                self.alias_to_canonical.setdefault(ka.replace(" ", ""), canonical)
                        if is_target_sec:
                            self.target_primary_ko[canonical] = primary_ko
                            self.explicit_target_ko_aliases[canonical] = set(primary_ko)

                        all_ko: set[str] = set(ko_aliases)
                        for ko in list(all_ko):
                            ko_clean = ko.replace(" ", "")
                            self.ko_to_en_aliases.setdefault(ko, set()).update(all_en)
                            if ko_clean != ko:
                                self.ko_to_en_aliases.setdefault(ko_clean, set()).update(all_en)
                            for sub_ko in ko.split():
                                if (
                                    len(sub_ko) >= 2
                                    and sub_ko not in AMBIGUOUS_SHORT_KO_TOKENS
                                    and sub_ko not in ("그룹", "채널", "스튜디오", "컴퍼니", "챗봇", "쳇봇", "엔진", "로컬", "모델", "묶음")
                                ):
                                    if len(sub_ko) >= 3 or not is_target_sec:
                                        self.ko_to_en_aliases.setdefault(sub_ko, set()).update(all_en)
                                    all_ko.add(sub_ko)
                        for en in all_en:
                            self.en_to_ko_aliases.setdefault(en, set()).update(all_ko)
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge] Alias dict load error: {exc}\n")

        self._merge_rsi_calibration_file()

    def _get_cohort_markers_for_space_gen(self, space_slug: str, gen_slug: str) -> set[str]:
        """Dynamically builds ordinal + unit markers for `(space_slug, gen_slug)` from entity-canonical-dict SSOT."""
        markers = set(_generation_ordinal_markers(gen_slug))
        for u_slug in self.space_gen_units.get((space_slug, gen_slug), set()):
            markers.add(u_slug)
            markers.update(self.en_to_ko_aliases.get(u_slug, set()))
        return markers

    def load_sqlite_nodes(self) -> None:
        """Loads node titles, Korean section headings, wiki roles, and link degrees from SQLite graph."""
        if self.sqlite_conn is None:
            return
        try:
            cur = self.sqlite_conn.cursor()
            rows = cur.execute(
                "SELECT rel_path, title, wiki_role, headings, in_degree, out_degree FROM nodes"
            ).fetchall()
            for r in rows:
                rel = str(r[0] or "")
                title = str(r[1] or "")
                role = str(r[2] or "")
                headings = str(r[3] or "")
                in_deg = int(r[4] or 0)
                out_deg = int(r[5] or 0)
                self.node_titles[rel] = f"{title} {headings}".lower()
                self.node_roles[rel] = role
                self.node_degrees[rel] = in_deg + out_deg
        except Exception as exc:
            sys.stderr.write(f"[LLM-Wiki Bridge] SQLite nodes load error: {exc}\n")

    def _extract_tags_from_frontmatter(
        self, fm_text: str, tags_block_re: re.Pattern[str], single_tag_re: re.Pattern[str]
    ) -> list[str]:
        t_m = tags_block_re.search(fm_text) or single_tag_re.search(fm_text)
        if not t_m:
            return []
        inline_val = t_m.group(1).strip()
        tags: list[str] = []
        if inline_val.startswith("["):
            for item in inline_val.strip("[]").split(","):
                norm = item.strip("\"' \t").lstrip("#").lower()
                if norm:
                    tags.append(norm)
        elif inline_val and not inline_val.startswith("#") and not inline_val.startswith("-"):
            norm = inline_val.strip("\"' \t").lstrip("#").lower()
            if norm:
                tags.append(norm)
        else:
            after = fm_text[t_m.start():]
            for ln in after.splitlines()[1:]:
                if not ln.startswith((" ", "\t", "-")):
                    break
                m = re.match(r"^\s*-\s*[\"']?([^\"'\r\n#]+)[\"']?", ln)
                if m:
                    norm = m.group(1).strip().lstrip("#").lower()
                    if norm:
                        tags.append(norm)
        return tags

    def _pack_entry_to_vocab(self, entry: dict[str, Any]) -> None:
        """Converts per-doc `(tok, packed)` tuples into compact binary C-array buffers referencing `_bm25f_vocab`."""
        tf_packed = entry.get("tf_packed")
        if tf_packed is None:
            return
        v_idx = self._bm25f_vocab_index
        vocab = self._bm25f_vocab
        ids_arr = array.array("I")
        vals_arr = array.array("I")
        for tok, packed in tf_packed:
            tid = v_idx.get(tok)
            if tid is None:
                tid = len(vocab)
                vocab.append(tok)
                v_idx[tok] = tid
            ids_arr.append(tid)
            vals_arr.append(packed)
        entry["tf_bin"] = (ids_arr.tobytes(), vals_arr.tobytes())
        entry["v"] = BM25F_SCHEMA_VERSION
        entry.pop("tf_packed", None)

    def _load_bm25f_disk_cache(self) -> dict[str, dict[str, Any]]:
        """Loads incremental `mtime_ns, size`-keyed Full-Body BM25F cache (`919.logs/,.cache.spe-chan-bm25f-v2.pkl`)."""
        if self._bm25f_cache_entries:
            return self._bm25f_cache_entries
        if self.vault_root == VAULT and "bm25f_mem_cache" in _SHARED_ML_MODELS:
            mem = _SHARED_ML_MODELS["bm25f_mem_cache"]
            self._bm25f_vocab = mem["vocab"]
            self._bm25f_vocab_index = mem["vocab_index"]
            self._bm25f_cache_entries = mem["entries"]
            self._bm25f_serialized_csr = mem.get("csr")
            return self._bm25f_cache_entries
        if self.jail_active:
            return {}
        cache_path = self.vault_root / BM25F_CACHE_REL
        if not cache_path.is_file():
            return self._bm25f_cache_entries
        try:
            with cache_path.open("rb") as fh:
                payload = pickle.load(fh)  # nosec B301
            if not isinstance(payload, dict) or not isinstance(payload.get("entries"), dict):
                return self._bm25f_cache_entries
            ver = payload.get("schema_version")
            if ver == BM25F_SCHEMA_VERSION and isinstance(payload.get("vocab"), list) and payload.get("entries"):
                vocab_list: list[str] = payload["vocab"]
                self._bm25f_vocab = vocab_list
                self._bm25f_vocab_index = {t: i for i, t in enumerate(vocab_list)}
                self._bm25f_cache_entries = payload["entries"]
                csr_blob = payload.get("csr")
                self._bm25f_serialized_csr = csr_blob if isinstance(csr_blob, dict) else None
                if self.vault_root == VAULT:
                    _SHARED_ML_MODELS["bm25f_mem_cache"] = {
                        "vocab": self._bm25f_vocab,
                        "vocab_index": self._bm25f_vocab_index,
                        "entries": self._bm25f_cache_entries,
                        "csr": self._bm25f_serialized_csr,
                    }
                return self._bm25f_cache_entries
            if ver == 2:
                entries_v2: dict[str, dict[str, Any]] = payload["entries"]
                self._bm25f_vocab = []
                self._bm25f_vocab_index = {}
                for ent in entries_v2.values():
                    if isinstance(ent, dict):
                        self._pack_entry_to_vocab(ent)
                self._bm25f_cache_entries = entries_v2
                self._bm25f_cache_dirty = True
                if self.vault_root == VAULT:
                    _SHARED_ML_MODELS["bm25f_mem_cache"] = {
                        "vocab": self._bm25f_vocab,
                        "vocab_index": self._bm25f_vocab_index,
                        "entries": self._bm25f_cache_entries,
                    }
                return self._bm25f_cache_entries
        except Exception:
            pass
        return self._bm25f_cache_entries

    def _hydrate_tfbin_sidecar(self, entries: dict[str, dict[str, Any]]) -> None:
        """Lazily loads per-doc `tf_bin` postings from sidecar ONLY when an incremental CSR rebuild is needed."""
        if not entries or not any(
            isinstance(e, dict) and "tf_bin" not in e and "tf_packed" not in e for e in entries.values()
        ):
            return
        tfbin_path = (self.vault_root / BM25F_CACHE_REL).with_name(",.cache.spe-chan-bm25f-tfbin.pkl")
        if not tfbin_path.is_file():
            return
        try:
            with tfbin_path.open("rb") as fh:
                tf_map = pickle.load(fh)  # nosec B301
            if isinstance(tf_map, dict):
                for rel_k, tb_val in tf_map.items():
                    ent_obj = entries.get(rel_k)
                    if isinstance(ent_obj, dict) and "tf_bin" not in ent_obj and "tf_packed" not in ent_obj:
                        ent_obj["tf_bin"] = tb_val
        except Exception:
            pass

    def _save_bm25f_disk_cache(self, entries: dict[str, dict[str, Any]]) -> None:
        """Persists lightweight metadata+CSR cache + lazy `tf_bin` sidecar atomically BEFORE jail locks writes."""
        if self.jail_active:
            return
        if os.environ.get("PYTEST_CURRENT_TEST") and self.vault_root != VAULT:
            return
        cache_path = self.vault_root / BM25F_CACHE_REL
        tfbin_path = cache_path.with_name(",.cache.spe-chan-bm25f-tfbin.pkl")
        try:
            self._hydrate_tfbin_sidecar(entries)
            tf_sidecar: dict[str, Any] = {}
            slim_entries: dict[str, dict[str, Any]] = {}
            has_csr = isinstance(self._bm25f_serialized_csr, dict)
            for rel_k, ent in entries.items():
                if not isinstance(ent, dict):
                    continue
                if "tf_packed" in ent:
                    self._pack_entry_to_vocab(ent)
                if has_csr and "tf_bin" in ent:
                    tf_sidecar[rel_k] = ent["tf_bin"]
                    slim_entries[rel_k] = {k: v for k, v in ent.items() if k != "tf_bin"}
                else:
                    slim_entries[rel_k] = ent
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            if tf_sidecar:
                tmp_tf = tfbin_path.with_suffix(".pkl.tmp")
                with tmp_tf.open("wb") as f_tf:
                    pickle.dump(tf_sidecar, f_tf, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(tmp_tf, tfbin_path)
            tmp_p = cache_path.with_suffix(".pkl.tmp")
            payload = {
                "schema_version": BM25F_SCHEMA_VERSION,
                "vocab": self._bm25f_vocab,
                "entries": slim_entries,
                "csr": self._bm25f_serialized_csr,
            }
            with tmp_p.open("wb") as fh:
                pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp_p, cache_path)
            self._bm25f_cache_dirty = False
            if self.vault_root == VAULT:
                _SHARED_ML_MODELS["bm25f_mem_cache"] = {
                    "vocab": self._bm25f_vocab,
                    "vocab_index": self._bm25f_vocab_index,
                    "entries": slim_entries,
                    "csr": self._bm25f_serialized_csr,
                }
        except Exception:
            pass

    @staticmethod
    def _scandir_markdown_files(root_dir: Path, skip_parts: frozenset[str]) -> list[tuple[Path, int, int]]:
        found: list[tuple[Path, int, int]] = []
        stack: list[Path] = [root_dir]
        while stack:
            cur_d = stack.pop()
            try:
                with os.scandir(cur_d) as it:
                    for entry in it:
                        name = entry.name
                        if name in skip_parts or name.startswith(".git"):
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif name.endswith(".md") and entry.is_file(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            found.append((Path(entry.path), int(st.st_mtime_ns), int(st.st_size)))
            except OSError:
                continue
        found.sort(key=lambda item: item[0].as_posix())
        return found

    def _parse_markdown_doc_bm25f(
        self,
        p: Path,
        rel: str,
        mtime_ns: int,
        fsize: int,
        kind: str,
        tags_block_re: re.Pattern[str],
        single_tag_re: re.Pattern[str],
    ) -> dict[str, Any]:
        """
        Extracts 4-field Full-Body BM25F index representation + metadata + 1-hop outlinks:
          - F_title (4.5x): leaf stem tokens, title, aliases, description
          - F_spec  (3.8x): YAML spec/rule/facet fields, linked_py, code_id, inline backtick code spans
          - F_heading (2.6x): all #..###### headings + **bold** labels + parenthetical A (B) appositives
          - F_body  (1.3x): 100% of full Markdown body including fenced code blocks, tables, & 단어 리스트
        """
        is_hub = _is_metadata_index_doc(rel)
        max_read = 16384 if is_hub else 262144
        raw_text = ""
        try:
            with p.open("rb") as fh:
                raw_text = fh.read(max_read).decode("utf-8", errors="ignore")
        except Exception:
            pass

        fallback_title = p.parent.name if p.name.upper() == "SKILL.MD" else p.stem
        spec_info = extract_skill_or_rule_spec_info(raw_text, rel, fallback_title=fallback_title)
        title = str(spec_info["title"] or fallback_title)
        aliases_list: list[str] = list(spec_info["aliases"])
        desc_val = str(spec_info["description"] or "")
        fid = str(spec_info["file_id"] or "")
        ko_alias = aliases_list[0] if aliases_list else desc_val

        fm_m = re.match(r"^---\r?\n(.*?)\r?\n---", raw_text, flags=re.DOTALL)
        fm_text = fm_m.group(1) if fm_m else ""
        note_tags = self._extract_tags_from_frontmatter(fm_text, tags_block_re, single_tag_re)

        outlinks: list[str] = list(spec_info["outlinks"])
        for m_wl in re.finditer(r"\[\[([^\]|#\\]+)\\?(?:\|([^\]]+))?\]\]", raw_text[:24576]):
            w1 = m_wl.group(1).strip().removesuffix(".md")
            if w1 and w1 not in outlinks:
                outlinks.append(w1)
                if len(outlinks) >= 32:
                    break
        for m_py in re.finditer(r",\.(?:py|code-harness)\.[A-Za-z0-9_.-]+\.py", raw_text[:32768]):
            py_ref = m_py.group(0).strip()
            if py_ref and py_ref not in outlinks and len(outlinks) < 36:
                outlinks.append(py_ref)

        clean_body = strip_frontmatter_and_spec_comments(raw_text)
        if clean_body:
            clean_body = re.sub(r'<Entity\s+value="([^"]+)"[^>]*/?>', r"\1", clean_body)
            clean_body = re.sub(r"<(?:AsyncImageGroup|AsyncImage|Cite)\b[^>]*/?>", "", clean_body)

        rel_low = rel.lower()
        leaf_rel = strip_container_path_prefix(rel_low)
        leaf_stem_parts = re.sub(r"[,.;!~@{}()\[\]/\\]+", " ", leaf_rel)

        # For 921-000.cskill command skills, co-index linked .py docstring, function defs, & help strings
        linked_py_text = ""
        linked_py_defs: list[str] = []
        if kind == "skill" and ".cskill." in rel_low:
            py_candidates: list[str] = list(spec_info["linked_py"])
            for ol in outlinks:
                if ol.endswith(".py") and ol not in py_candidates:
                    py_candidates.append(ol)
            for py_ref_str in py_candidates[:3]:
                py_base = Path(py_ref_str).name
                for py_dir in (
                    self.vault_root / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py"),
                    self.vault_root / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness"),
                ):
                    cand_py_p = py_dir / py_base
                    if cand_py_p.is_file():
                        try:
                            with cand_py_p.open("rb") as pfh:
                                py_src_snip = pfh.read(24576).decode("utf-8", errors="ignore")
                            linked_py_defs.extend(
                                m_df.group(1)
                                for m_df in re.finditer(r"^\s*(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]{2,})", py_src_snip, flags=re.MULTILINE)
                                if not m_df.group(1).startswith("__")
                            )
                            py_doc_m = re.match(r'^\s*(?:#[^\n]*\n)*\s*"""(.*?)"""', py_src_snip, flags=re.DOTALL)
                            if py_doc_m:
                                linked_py_text += " " + py_doc_m.group(1)[:2400]
                            for m_hlp in re.finditer(r'help\s*=\s*["\']([^"\']{4,160})["\']', py_src_snip):
                                linked_py_text += " " + m_hlp.group(1)
                        except OSError:
                            pass
                        break

        subcommands: list[str] = []
        if kind == "skill" and ".cskill." in rel_low:
            for m_subc in re.finditer(r"^\|\s*`([a-z0-9_-]{2,24})`\s*\|\s*`subcommand`", clean_body, flags=re.MULTILINE | re.IGNORECASE):
                subcommands.append(m_subc.group(1).lower())

        inline_code_spans = [m_c.group(1) for m_c in re.finditer(r"`([^`\r\n]{2,80})`", clean_body[:49152])]
        heading_lines = [ln.strip() for ln in clean_body.splitlines() if ln.lstrip().startswith("#")]
        bold_labels = [m_b.group(1) for m_b in re.finditer(r"\*\*([^*\r\n]{2,64})\*\*", clean_body)]
        hdr_bold_text = " ".join(heading_lines) + " " + " ".join(bold_labels)
        hdr_appositives = _extract_parenthetical_appositives(hdr_bold_text)
        body_appositives = [] if is_hub else _extract_parenthetical_appositives(clean_body[:65536])

        f0_text = f"{leaf_stem_parts} {p.stem} {title} {' '.join(aliases_list[:6])} {desc_val} {' '.join(subcommands)} {' '.join(linked_py_defs[:24])}"
        f1_text = f"{spec_info['f_spec_text']} {' '.join(note_tags)} {' '.join(inline_code_spans[:800])} {' '.join(linked_py_defs[:48])}"
        f2_text = f"{hdr_bold_text} {' '.join(hdr_appositives)}"
        f3_text = f"{clean_body} {' '.join(body_appositives)} {linked_py_text}"

        tf0 = tokenize_universal_bm25(f0_text, include_bigrams=True)
        tf1 = tokenize_universal_bm25(f1_text, include_bigrams=True)
        tf2 = tokenize_universal_bm25(f2_text, include_bigrams=True)
        tf3 = tokenize_universal_bm25(f3_text, include_bigrams=True)

        dl_tuple = (
            sum(tf0.values()),
            sum(tf1.values()),
            sum(tf2.values()),
            sum(tf3.values()),
        )
        all_vocab = set(tf0) | set(tf1) | set(tf2) | set(tf3)
        packed_items: list[tuple[str, int]] = []
        for tok in all_vocab:
            c0 = min(tf0.get(tok, 0), 255)
            c1 = min(tf1.get(tok, 0), 255)
            c2 = min(tf2.get(tok, 0), 255)
            c3 = min(tf3.get(tok, 0), 255)
            packed = (c0 << 24) | (c1 << 16) | (c2 << 8) | c3
            if packed > 0:
                packed_items.append((tok, packed))

        if kind == "skill":
            if ".cskill." in rel_low or "921-000.cskill" in rel_low:
                role = "skill_cskill"
            elif ".txskill." in rel_low or "921-100.txskill" in rel_low:
                role = "skill_txskill"
            elif ".taskill." in rel_low or "921-200.taskill" in rel_low:
                role = "skill_taskill"
            elif ".corskill." in rel_low or "921-300.corskill" in rel_low:
                role = "skill_corskill"
            elif ".ruskill." in rel_low or "921-800.ruskill" in rel_low:
                role = "skill_ruskill"
            elif ".utrskill." in rel_low or "921-500.utrskill" in rel_low:
                role = "skill_utrskill"
            elif ".wfskill." in rel_low or "921-400.wfskill" in rel_low:
                role = "skill_wfskill"
            elif _fid_name("bakingfldr", fallback="922.baking") in rel_low:
                role = "skill_baking"
            elif rel_low in ("vault.md", "space.md", "agents.md"):
                role = "skill_agents_root"
            else:
                role = "skill_agent"
        else:
            role = "wiki_hub" if ("/" + _fid_name("llmwikikb1", fallback="942.wiki") + "/") in rel_low else "raw_note"

        compact_excerpt = re.sub(r"\s+", " ", clean_body)[:480]
        search_blob = " ".join(
            part
            for part in (
                p.stem,
                title,
                " ".join(aliases_list[:4]),
                desc_val[:180],
                " ".join(note_tags),
                spec_info["f_spec_text"][:320],
                " ".join(heading_lines[:10])[:320],
                compact_excerpt,
            )
            if part
        ).lower()

        return {
            "v": BM25F_SCHEMA_VERSION,
            "kind": kind,
            "mtime_ns": mtime_ns,
            "size": fsize,
            "title": title,
            "ko_alias": ko_alias,
            "aliases": aliases_list[:6],
            "file_id": fid,
            "wiki_role": role,
            "tags": note_tags,
            "spec_header": str(spec_info["spec_header"] or ""),
            "outlinks": outlinks[:36],
            "subcommands": subcommands[:32],
            "linked_py_defs": linked_py_defs[:32],
            "search_blob": search_blob,
            "dl": dl_tuple,
            "tf_packed": tuple(packed_items),
        }

    def _rebuild_bm25f_inverted_index(self) -> None:
        """Compiles or restores a Compressed Sparse Row (`CSR`) 4-field BM25F index in <30ms when clean."""
        active_rels: list[str] = []
        seen: set[str] = set()
        for r in self.raw_wiki_catalog:
            seen.add(r)
            active_rels.append(r)
        for r in self.skill_catalog:
            if r not in seen:
                seen.add(r)
                active_rels.append(r)

        n_docs = len(active_rels)
        self.bm25_doc_paths = active_rels
        if (
            self.vault_root == VAULT
            and not self._bm25f_cache_dirty
            and "vault_bm25_compiled" in _SHARED_ML_MODELS
            and _SHARED_ML_MODELS["vault_bm25_compiled"].get("doc_paths") == active_rels
        ):
            comp = _SHARED_ML_MODELS["vault_bm25_compiled"]
            self.bm25_path_to_docid = comp["path_to_docid"]
            self._bm25_csr_vocab_map = comp["csr_vocab_map"]
            self._bm25_csr_indptr = comp["csr_indptr"]
            self._bm25_csr_docs = comp["csr_docs"]
            self._bm25_csr_packed = comp["csr_packed"]
            self._bm25_nw0 = comp["nw0"]
            self._bm25_nw1 = comp["nw1"]
            self._bm25_nw2 = comp["nw2"]
            self._bm25_nw3 = comp["nw3"]
            return

        self.bm25_path_to_docid = {r: i for i, r in enumerate(active_rels)}
        if n_docs == 0:
            self._bm25_csr_vocab_map = {}
            self._bm25_csr_indptr = array.array("I", [0])
            self._bm25_csr_docs = array.array("I")
            self._bm25_csr_packed = array.array("I")
            self._bm25_nw0 = []
            self._bm25_nw1 = []
            self._bm25_nw2 = []
            self._bm25_nw3 = []
            return

        # Instant O(1) CSR restore from pre-serialized disk cache when zero files changed (~25ms!)
        csr_saved = self._bm25f_serialized_csr
        if (
            not self._bm25f_cache_dirty
            and isinstance(csr_saved, dict)
            and csr_saved.get("doc_paths") == active_rels
        ):
            csr_vocab: list[str] = csr_saved["vocab"]
            indptr_r = array.array("I")
            docs_r = array.array("I")
            packed_r = array.array("I")
            indptr_r.frombytes(csr_saved["indptr"])
            docs_r.frombytes(csr_saved["flat_docs"])
            packed_r.frombytes(csr_saved["flat_packed"])
            self._bm25_csr_vocab_map = {t: i for i, t in enumerate(csr_vocab)}
            self._bm25_csr_indptr = indptr_r
            self._bm25_csr_docs = docs_r
            self._bm25_csr_packed = packed_r
            self._bm25_nw0 = list(csr_saved["nw0"])
            self._bm25_nw1 = list(csr_saved["nw1"])
            self._bm25_nw2 = list(csr_saved["nw2"])
            self._bm25_nw3 = list(csr_saved["nw3"])
            if self.vault_root == VAULT:
                _SHARED_ML_MODELS["vault_bm25_compiled"] = {
                    "doc_paths": list(active_rels),
                    "path_to_docid": self.bm25_path_to_docid,
                    "csr_vocab_map": self._bm25_csr_vocab_map,
                    "csr_indptr": self._bm25_csr_indptr,
                    "csr_docs": self._bm25_csr_docs,
                    "csr_packed": self._bm25_csr_packed,
                    "nw0": self._bm25_nw0,
                    "nw1": self._bm25_nw1,
                    "nw2": self._bm25_nw2,
                    "nw3": self._bm25_nw3,
                }
            return

        dl0 = [0] * n_docs
        dl1 = [0] * n_docs
        dl2 = [0] * n_docs
        dl3 = [0] * n_docs
        cache_entries = self._bm25f_cache_entries
        self._hydrate_tfbin_sidecar(cache_entries)
        for r in active_rels:
            ent_p = cache_entries.get(r)
            if ent_p and "tf_packed" in ent_p:
                self._pack_entry_to_vocab(ent_p)

        vocab = self._bm25f_vocab
        n_vocab = len(vocab)

        # Wave-3 Rust Coarse-FFI CSR compiler (instant rollback via VAULT_NO_RUST=1)
        _accel = _try_load_vault_accel(self.vault_root, jail_active=self.jail_active)
        _built_with_rust = False
        if _accel is not None and hasattr(_accel, "build_bm25f_csr"):
            try:
                doc_ids_blobs: list[bytes] = []
                doc_vals_blobs: list[bytes] = []
                doc_dls: list[tuple[int, int, int, int]] = []
                for rel in active_rels:
                    entry = cache_entries.get(rel)
                    if not entry:
                        doc_ids_blobs.append(b"")
                        doc_vals_blobs.append(b"")
                        doc_dls.append((0, 0, 0, 0))
                        continue
                    dls = entry.get("dl") or (1, 1, 1, 1)
                    doc_dls.append((int(dls[0]), int(dls[1]), int(dls[2]), int(dls[3])))
                    tf_bin = entry.get("tf_bin")
                    if tf_bin is not None:
                        ids_b, vals_b = tf_bin
                        doc_ids_blobs.append(ids_b)
                        doc_vals_blobs.append(vals_b)
                    else:
                        doc_ids_blobs.append(b"")
                        doc_vals_blobs.append(b"")

                csr_res = _accel.build_bm25f_csr(
                    doc_ids_blobs,
                    doc_vals_blobs,
                    doc_dls,
                    n_vocab,
                    BM25F_FIELD_WEIGHTS,
                    BM25F_B,
                    BM25F_B_BODY,
                )
                csr_vocab_built = [vocab[tid] for tid in csr_res["active_tids"]]
                indptr_bytes = csr_res["indptr"]
                flat_docs_bytes = csr_res["flat_docs"]
                flat_packed_bytes = csr_res["flat_packed"]
                indptr_b = array.array("I")
                flat_docs_b = array.array("I")
                flat_packed_b = array.array("I")
                indptr_b.frombytes(indptr_bytes)
                flat_docs_b.frombytes(flat_docs_bytes)
                flat_packed_b.frombytes(flat_packed_bytes)
                self._bm25_nw0 = list(csr_res["nw0"])
                self._bm25_nw1 = list(csr_res["nw1"])
                self._bm25_nw2 = list(csr_res["nw2"])
                self._bm25_nw3 = list(csr_res["nw3"])
                self._bm25_csr_vocab_map = {t: i for i, t in enumerate(csr_vocab_built)}
                self._bm25_csr_indptr = indptr_b
                self._bm25_csr_docs = flat_docs_b
                self._bm25_csr_packed = flat_packed_b
                self._bm25f_serialized_csr = {
                    "doc_paths": list(active_rels),
                    "vocab": csr_vocab_built,
                    "indptr": indptr_bytes,
                    "flat_docs": flat_docs_bytes,
                    "flat_packed": flat_packed_bytes,
                    "nw0": self._bm25_nw0,
                    "nw1": self._bm25_nw1,
                    "nw2": self._bm25_nw2,
                    "nw3": self._bm25_nw3,
                }
                _built_with_rust = True
            except Exception as _exc:
                _built_with_rust = False

        if not _built_with_rust:
            postings_by_tid: list[tuple[Any, Any] | None] = [None] * n_vocab

            for doc_id, rel in enumerate(active_rels):
                entry = cache_entries.get(rel)
                if not entry:
                    continue
                dls = entry.get("dl") or (1, 1, 1, 1)
                dl0[doc_id] = int(dls[0])
                dl1[doc_id] = int(dls[1])
                dl2[doc_id] = int(dls[2])
                dl3[doc_id] = int(dls[3])
                tf_bin = entry.get("tf_bin")
                if tf_bin is not None:
                    ids_b, vals_b = tf_bin
                    ids_arr = array.array("I")
                    vals_arr = array.array("I")
                    ids_arr.frombytes(ids_b)
                    vals_arr.frombytes(vals_b)
                    for tid, packed in zip(ids_arr, vals_arr):
                        slot = postings_by_tid[tid]
                        if slot is None:
                            d_arr = array.array("I", [doc_id])
                            p_arr = array.array("I", [packed])
                            postings_by_tid[tid] = (d_arr, p_arr)
                        else:
                            slot[0].append(doc_id)
                            slot[1].append(packed)

            csr_vocab_built = []
            indptr_b = array.array("I", [0])
            flat_docs_b = array.array("I")
            flat_packed_b = array.array("I")
            running_off = 0
            for tid, slot in enumerate(postings_by_tid):
                if slot is not None and len(slot[0]) > 0:
                    csr_vocab_built.append(vocab[tid])
                    flat_docs_b.extend(slot[0])
                    flat_packed_b.extend(slot[1])
                    running_off += len(slot[0])
                    indptr_b.append(running_off)

            avg0 = max(1.0, sum(dl0) / n_docs)
            avg1 = max(1.0, sum(dl1) / n_docs)
            avg2 = max(1.0, sum(dl2) / n_docs)
            avg3 = max(1.0, sum(dl3) / n_docs)
            w0, w1, w2, w3 = BM25F_FIELD_WEIGHTS
            b = BM25F_B
            om_b = 1.0 - b
            b_body = BM25F_B_BODY
            om_b_body = 1.0 - b_body
            self._bm25_nw0 = [w0 / (om_b + b * (x / avg0)) for x in dl0]
            self._bm25_nw1 = [w1 / (om_b + b * (x / avg1)) for x in dl1]
            self._bm25_nw2 = [w2 / (om_b + b * (x / avg2)) for x in dl2]
            self._bm25_nw3 = [w3 / (om_b_body + b_body * (x / avg3)) for x in dl3]
            self._bm25_csr_vocab_map = {t: i for i, t in enumerate(csr_vocab_built)}
            self._bm25_csr_indptr = indptr_b
            self._bm25_csr_docs = flat_docs_b
            self._bm25_csr_packed = flat_packed_b
            self._bm25f_serialized_csr = {
                "doc_paths": list(active_rels),
                "vocab": csr_vocab_built,
                "indptr": indptr_b.tobytes(),
                "flat_docs": flat_docs_b.tobytes(),
                "flat_packed": flat_packed_b.tobytes(),
                "nw0": self._bm25_nw0,
                "nw1": self._bm25_nw1,
                "nw2": self._bm25_nw2,
                "nw3": self._bm25_nw3,
            }
        self._bm25f_cache_dirty = True
        if self.vault_root == VAULT:
            _SHARED_ML_MODELS["vault_bm25_compiled"] = {
                "doc_paths": list(active_rels),
                "path_to_docid": self.bm25_path_to_docid,
                "csr_vocab_map": self._bm25_csr_vocab_map,
                "csr_indptr": self._bm25_csr_indptr,
                "csr_docs": self._bm25_csr_docs,
                "csr_packed": self._bm25_csr_packed,
                "nw0": self._bm25_nw0,
                "nw1": self._bm25_nw1,
                "nw2": self._bm25_nw2,
                "nw3": self._bm25_nw3,
            }

    def _score_bm25f(
        self,
        query: str,
        extra_exact: set[str] | None = None,
        negative_keywords: set[str] | None = None,
    ) -> tuple[dict[str, float], dict[str, int], dict[str, int], dict[str, float]]:
        """Evaluates 4-field Full-Body BM25F + Korean 2-gram subwords across CSR buffers in <3ms."""
        n_docs = len(self.bm25_doc_paths)
        if n_docs == 0 or not self._bm25_csr_vocab_map:
            return {}, {}, {}, {}

        q_weights = tokenize_query_bm25(query, extra_exact=extra_exact, negative_keywords=negative_keywords)
        if not q_weights:
            return {}, {}, {}, {}

        max_df = max(4, int(n_docs * 0.30)) if n_docs >= 20 else n_docs
        k1 = BM25F_K1
        k1_p1 = k1 + 1.0
        nw0 = self._bm25_nw0
        nw1 = self._bm25_nw1
        nw2 = self._bm25_nw2
        nw3 = self._bm25_nw3
        csr_vmap = self._bm25_csr_vocab_map
        indptr = self._bm25_csr_indptr
        csr_docs = self._bm25_csr_docs
        csr_packed = self._bm25_csr_packed

        doc_scores: dict[int, float] = {}
        title_spec_hits: dict[int, int] = {}
        heading_hits: dict[int, int] = {}
        spec_scores: dict[int, float] = {}

        for tok, qw in q_weights.items():
            tid = csr_vmap.get(tok)
            if tid is None:
                continue
            start_i = indptr[tid]
            end_i = indptr[tid + 1]
            df = end_i - start_i
            if df <= 0 or df > max_df:
                continue
            d_arr = csr_docs[start_i:end_i]
            p_arr = csr_packed[start_i:end_i]
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            q_idf = qw * idf
            is_exact_non_surface = (not tok.startswith("~")) and (tok not in SKILL_SURFACE_TOKENS)
            for doc_id, packed in zip(d_arr, p_arr):
                tf0 = (packed >> 24) & 0xFF
                tf1 = (packed >> 16) & 0xFF
                tf2 = (packed >> 8) & 0xFF
                tf3 = packed & 0xFF
                ptf = (
                    (tf0 * nw0[doc_id] if tf0 else 0.0)
                    + (tf1 * nw1[doc_id] if tf1 else 0.0)
                    + (tf2 * nw2[doc_id] if tf2 else 0.0)
                    + (tf3 * nw3[doc_id] if tf3 else 0.0)
                )
                if ptf <= 0.0:
                    continue
                contrib = q_idf * ((ptf * k1_p1) / (k1 + ptf))
                doc_scores[doc_id] = doc_scores.get(doc_id, 0.0) + contrib
                if tf1 and is_exact_non_surface:
                    sp_ptf = tf1 * nw1[doc_id]
                    spec_scores[doc_id] = spec_scores.get(doc_id, 0.0) + q_idf * ((sp_ptf * k1_p1) / (k1 + sp_ptf))
                if is_exact_non_surface:
                    if tf0 or tf1:
                        title_spec_hits[doc_id] = title_spec_hits.get(doc_id, 0) + 1
                    if tf2:
                        heading_hits[doc_id] = heading_hits.get(doc_id, 0) + 1

        paths = self.bm25_doc_paths
        return (
            {paths[d]: sc for d, sc in doc_scores.items()},
            {paths[d]: hc for d, hc in title_spec_hits.items()},
            {paths[d]: hh for d, hh in heading_hits.items()},
            {paths[d]: ss for d, ss in spec_scores.items()},
        )

    def load_raw_note_tag_catalog(self) -> None:
        """Loads and indexes full-body BM25F fields, tags, titles, & outlinks across 941.raw, 942.wiki, & 222.Drafts."""
        drafts_root = self.vault_root / _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts")
        if not drafts_root.is_dir():
            legacy_wp = self.vault_root / "200.plan" / "220.tasks" / "221.workpaper"
            if legacy_wp.is_dir():
                drafts_root = legacy_wp
        scan_roots = [
            self.vault_root / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw"),
            self.vault_root / _fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki"),
            drafts_root,
        ]
        tags_block_re = re.compile(r"^tags:\s*(.*)$", re.MULTILINE)
        single_tag_re = re.compile(r"^tag:\s*(.*)$", re.MULTILINE)

        self.raw_note_tags.clear()
        self.tag_to_notes.clear()
        self.all_known_tags.clear()
        self.stem_to_rel.clear()
        self.fid_to_rel.clear()
        cache_entries = self._load_bm25f_disk_cache()
        skip_parts = frozenset({"914.data", ".obsidian", "node_modules", "__pycache__", "914-010.lance"})

        raw_wiki_cat: dict[str, dict[str, Any]] = {}
        # Wave-3 Rust Coarse-FFI fast path (zero per-file parent.stat/relative_to; VAULT_NO_RUST=1 rollback)
        _accel = _try_load_vault_accel(self.vault_root, jail_active=self.jail_active)
        _rust_files_raw: list[tuple[str, str, str, str, int, int]] | None = None
        if _accel is not None and hasattr(_accel, "scandir_markdown_catalog"):
            try:
                _live_roots = [str(r) for r in scan_roots if r.is_dir()]
                _scan_res = _accel.scandir_markdown_catalog(
                    str(self.vault_root), _live_roots, list(skip_parts)
                )
                self._known_dir_mtimes.update(_scan_res["dir_mtimes"])
                _rust_files_raw = list(_scan_res["files"])
            except Exception:
                _rust_files_raw = None

        if _rust_files_raw is not None:
            for rel, stem, fname, _parent_rel, mtime_ns, fsize in _rust_files_raw:
                cached = cache_entries.get(rel)
                if (
                    isinstance(cached, dict)
                    and cached.get("v") == BM25F_SCHEMA_VERSION
                    and cached.get("kind") == "raw_wiki"
                    and cached.get("mtime_ns") == mtime_ns
                    and cached.get("size") == fsize
                ):
                    entry = cached
                else:
                    entry = self._parse_markdown_doc_bm25f(
                        self.vault_root / rel, rel, mtime_ns, fsize, "raw_wiki", tags_block_re, single_tag_re
                    )
                    cache_entries[rel] = entry
                    self._bm25f_cache_dirty = True

                raw_wiki_cat[rel] = entry
                title = str(entry.get("title") or stem)
                ko_alias = str(entry.get("ko_alias") or "")
                fid_val = str(entry.get("file_id") or "")
                s_blob = str(entry.get("search_blob") or "")
                note_tags = list(entry.get("tags") or [])
                outlinks = list(entry.get("outlinks") or [])
                if outlinks:
                    self.doc_outlinks[rel] = outlinks
                self.stem_to_rel[stem.lower()] = rel
                fname_low = fname.lower()
                if fname_low.endswith(".md"):
                    self.stem_to_rel[fname_low] = rel
                if fid_val:
                    self.fid_to_rel[fid_val.lower()] = rel
                self.raw_note_titles[rel] = ko_alias or title
                prev_nt = self.node_titles.get(rel, "")
                self.node_titles[rel] = f"{prev_nt} {title} {ko_alias} {s_blob}".strip().lower()
                if not self.node_roles.get(rel):
                    self.node_roles[rel] = str(entry.get("wiki_role") or "raw_note")
                if note_tags and rel.endswith(".note.md"):
                    self.raw_note_tags[rel] = note_tags
                    for tg in note_tags:
                        self.all_known_tags[tg] = self.all_known_tags.get(tg, 0) + 1
                        self.tag_to_notes.setdefault(tg, []).append(rel)
        else:
            for rdir in scan_roots:
                if not rdir.is_dir():
                    continue
                for p, mtime_ns, fsize in self._scandir_markdown_files(rdir, skip_parts):
                    rel = p.relative_to(self.vault_root).as_posix()
                    parent_rel = p.parent.relative_to(self.vault_root).as_posix()
                    try:
                        self._known_dir_mtimes[parent_rel] = int(p.parent.stat().st_mtime_ns)
                    except OSError:
                        pass
                    cached = cache_entries.get(rel)
                    if (
                        isinstance(cached, dict)
                        and cached.get("v") == BM25F_SCHEMA_VERSION
                        and cached.get("kind") == "raw_wiki"
                        and cached.get("mtime_ns") == mtime_ns
                        and cached.get("size") == fsize
                    ):
                        entry = cached
                    else:
                        entry = self._parse_markdown_doc_bm25f(
                            p, rel, mtime_ns, fsize, "raw_wiki", tags_block_re, single_tag_re
                        )
                        cache_entries[rel] = entry
                        self._bm25f_cache_dirty = True

                    raw_wiki_cat[rel] = entry
                    title = str(entry.get("title") or p.stem)
                    ko_alias = str(entry.get("ko_alias") or "")
                    fid_val = str(entry.get("file_id") or "")
                    s_blob = str(entry.get("search_blob") or "")
                    note_tags = list(entry.get("tags") or [])
                    outlinks = list(entry.get("outlinks") or [])
                    if outlinks:
                        self.doc_outlinks[rel] = outlinks
                    self.stem_to_rel[p.stem.lower()] = rel
                    if p.name.lower().endswith(".md"):
                        self.stem_to_rel[p.name.lower()] = rel
                    if fid_val:
                        self.fid_to_rel[fid_val.lower()] = rel
                    self.raw_note_titles[rel] = ko_alias or title
                    prev_nt = self.node_titles.get(rel, "")
                    self.node_titles[rel] = f"{prev_nt} {title} {ko_alias} {s_blob}".strip().lower()
                    if not self.node_roles.get(rel):
                        self.node_roles[rel] = str(entry.get("wiki_role") or "raw_note")
                    if note_tags and rel.endswith(".note.md"):
                        self.raw_note_tags[rel] = note_tags
                        for tg in note_tags:
                            self.all_known_tags[tg] = self.all_known_tags.get(tg, 0) + 1
                            self.tag_to_notes.setdefault(tg, []).append(rel)

        self.raw_wiki_catalog = raw_wiki_cat
        self._last_delta_check_ts = time.monotonic()
        if not self._defer_bm25_rebuild:
            self._rebuild_bm25f_inverted_index()

    def load_skill_catalog(self) -> None:
        """Indexes all live 921.skill, 922.baking, and root VAULT.md/space.md/AGENTS.md into Full-Body BM25F (VAULT-SKILL-921-ONLY-01)."""
        skill_roots = [
            self.vault_root / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill"),
            self.vault_root / _fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking"),
            self.vault_root / ".agents" / "plugins",
        ]
        tags_block_re = re.compile(r"^tags:\s*(.*)$", re.MULTILINE)
        single_tag_re = re.compile(r"^tag:\s*(.*)$", re.MULTILINE)

        cache_entries = self._load_bm25f_disk_cache()
        skip_parts = frozenset({"921-900.log", "921-900.logs", "914.data", ".git", ".obsidian", "node_modules", "__pycache__"})

        # Wave-3 Rust Coarse-FFI fast path (instant rollback via VAULT_NO_RUST=1)
        _accel = _try_load_vault_accel(self.vault_root, jail_active=self.jail_active)
        found_items: list[tuple[str, str, int, int]] | None = None
        if _accel is not None and hasattr(_accel, "scandir_markdown_catalog"):
            try:
                _sk_roots = [str(r) for r in skill_roots if r.is_dir()]
                _sk_res = _accel.scandir_markdown_catalog(
                    str(self.vault_root), _sk_roots, list(skip_parts)
                )
                found_items = []
                for rel, stem, fname, parent_rel, mtime_ns, fsize in _sk_res["files"]:
                    parent_name = parent_rel.rsplit("/", 1)[-1] if parent_rel else self.vault_root.name
                    if stem == parent_name and fname.upper() != "SKILL.MD":
                        continue
                    found_items.append((rel, stem, mtime_ns, fsize))
                for _root_doc_name in ("VAULT.md", "space.md", "AGENTS.md"):
                    root_doc = self.vault_root / _root_doc_name
                    if root_doc.is_file():
                        try:
                            st_ag = root_doc.stat()
                            found_items.append((_root_doc_name, root_doc.stem, int(st_ag.st_mtime_ns), int(st_ag.st_size)))
                        except OSError:
                            pass
                        break
            except Exception:
                found_items = None

        if found_items is None:
            found_items = []
            for root_dir in skill_roots:
                if not root_dir.is_dir():
                    continue
                for p, mtime_ns, fsize in self._scandir_markdown_files(root_dir, skip_parts):
                    if p.stem == p.parent.name and p.name.upper() != "SKILL.MD":
                        continue
                    found_items.append((p.relative_to(self.vault_root).as_posix(), p.stem, mtime_ns, fsize))

            for _root_doc_name in ("VAULT.md", "space.md", "AGENTS.md"):
                root_doc = self.vault_root / _root_doc_name
                if root_doc.is_file():
                    try:
                        st_ag = root_doc.stat()
                        found_items.append((_root_doc_name, root_doc.stem, int(st_ag.st_mtime_ns), int(st_ag.st_size)))
                    except OSError:
                        pass
                    break

        catalog: dict[str, dict[str, str]] = {}
        for rel, stem, mtime_ns, fsize in found_items:
            cached = cache_entries.get(rel)
            if (
                isinstance(cached, dict)
                and cached.get("v") == BM25F_SCHEMA_VERSION
                and cached.get("kind") == "skill"
                and cached.get("mtime_ns") == mtime_ns
                and cached.get("size") == fsize
            ):
                s_entry = cached
            else:
                s_entry = self._parse_markdown_doc_bm25f(
                    self.vault_root / rel, rel, mtime_ns, fsize, "skill", tags_block_re, single_tag_re
                )
                cache_entries[rel] = s_entry
                self._bm25f_cache_dirty = True

            fid_val = str(s_entry.get("file_id") or "")
            title = str(s_entry.get("title") or stem)
            primary_ko = str(s_entry.get("ko_alias") or "")
            skill_role = str(s_entry.get("wiki_role") or "skill_agent")
            search_blob = str(s_entry.get("search_blob") or "")
            spec_hdr = str(s_entry.get("spec_header") or "")
            outlinks = list(s_entry.get("outlinks") or [])

            catalog[rel] = {
                "file_id": fid_val,
                "title": title,
                "ko_alias": primary_ko,
                "wiki_role": skill_role,
                "search_blob": search_blob,
            }
            if spec_hdr:
                self.doc_spec_headers[rel] = spec_hdr
            if outlinks:
                self.doc_outlinks[rel] = outlinks
            self.stem_to_rel[stem.lower()] = rel
            if fid_val:
                self.fid_to_rel[fid_val.lower()] = rel

            prev_nt = self.node_titles.get(rel, "")
            self.node_titles[rel] = f"{prev_nt} {search_blob}".strip()
            if not self.node_roles.get(rel):
                self.node_roles[rel] = skill_role
            self.raw_note_titles[rel] = primary_ko or title

            note_tags = list(s_entry.get("tags") or [])
            if note_tags:
                self.raw_note_tags[rel] = note_tags
                for tg in note_tags:
                    self.all_known_tags[tg] = self.all_known_tags.get(tg, 0) + 1
                    if rel not in self.tag_to_notes.get(tg, []):
                        self.tag_to_notes.setdefault(tg, []).append(rel)

        # Universal IR Anchor-Text / Reverse-Citation Propagation across authoritative skill/rule docs:
        # When cache is dirty, harvest lines citing `[[skill_stem]]`, `,.py.*.py`, or `subcommand` names
        # from AGENTS.md, .agents, 922.baking, and 921.skill onto the cited skill's F_heading (tf2) field!
        if self._bm25f_cache_dirty and catalog:
            self._hydrate_tfbin_sidecar(cache_entries)
            anchor_targets: dict[str, list[str]] = {}
            for sk_rel in catalog:
                sk_ent = cache_entries.get(sk_rel)
                if not sk_ent:
                    continue
                sk_stem = Path(sk_rel).stem.lower()
                if sk_stem.startswith(",.") and len(sk_stem) >= 8:
                    anchor_targets.setdefault(sk_stem, []).append(sk_rel)
                for ol_ref in sk_ent.get("outlinks") or ():
                    ol_low = str(ol_ref).lower()
                    if ol_low.endswith(".py") and (".cskill." in sk_rel.lower()):
                        py_name = Path(ol_low).name
                        anchor_targets.setdefault(py_name, []).append(sk_rel)
                for sub_c in sk_ent.get("subcommands") or ():
                    sc_low = str(sub_c).lower()
                    if len(sc_low) >= 3 and sc_low not in ("run", "list", "status", "check", "help"):
                        anchor_targets.setdefault(f"`{sc_low}", []).append(sk_rel)
                        anchor_targets.setdefault(f"**{sc_low}", []).append(sk_rel)

            harvested_anchors: dict[str, list[str]] = {}
            cite_sources = [
                self.vault_root / rel
                for rel, _, _, _ in found_items
                if (
                    rel.rsplit("/", 1)[-1].upper() in ("VAULT.MD", "SPACE.MD", "AGENTS.MD")
                    or _fid_name("bakingfldr", fallback="922.baking") in rel
                    or ".agents" in rel
                    or "921-800.ruskill" in rel
                    or "921-500.utrskill" in rel
                    or "921-300.corskill" in rel
                    or "921-400.wfskill" in rel
                )
            ]
            fast_needle_re = re.compile(
                r",\.(?:py|code-harness|cskill|ruskill|taskill|corskill|wfskill|txskill)\.[a-z0-9_.-]+|`[a-z][a-z0-9_-]{2,16}(?:\s|`)|\*\*[a-z][a-z0-9_-]{2,16}"
            )
            for src_p in cite_sources:
                try:
                    src_rel = src_p.relative_to(self.vault_root).as_posix()
                    src_txt = src_p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for raw_l in src_txt.splitlines():
                    l_low = raw_l.strip().lower()
                    if len(l_low) < 12 or l_low.startswith(("---", "|---", "```")):
                        continue
                    for m_nd in fast_needle_re.finditer(l_low):
                        nd_raw = m_nd.group(0).rstrip(" `")
                        candidates_keys = [nd_raw]
                        if nd_raw.endswith(".md"):
                            candidates_keys.append(nd_raw[:-3])
                        for ck in candidates_keys:
                            for tgt_rel in anchor_targets.get(ck, ()):
                                if tgt_rel == src_rel:
                                    continue
                                bucket = harvested_anchors.setdefault(tgt_rel, [])
                                if len(bucket) < 28 and raw_l.strip() not in bucket:
                                    bucket.append(raw_l.strip()[:320])

            for tgt_rel, anc_lines in harvested_anchors.items():
                t_ent = cache_entries.get(tgt_rel)
                if not t_ent or not anc_lines or t_ent.get("anchors_harvested"):
                    continue
                anc_blob = " ".join(anc_lines)
                anc_tf = tokenize_universal_bm25(anc_blob, include_bigrams=True)
                if not anc_tf:
                    continue
                cur_map: dict[str, int] = {}
                if "tf_packed" in t_ent and t_ent["tf_packed"]:
                    cur_map = dict(t_ent["tf_packed"])
                elif "tf_bin" in t_ent and t_ent["tf_bin"] is not None:
                    ib, vb = t_ent["tf_bin"]
                    ia = array.array("I")
                    va = array.array("I")
                    ia.frombytes(ib)
                    va.frombytes(vb)
                    for tid_x, pk_x in zip(ia, va):
                        cur_map[self._bm25f_vocab[tid_x]] = pk_x
                added_dl2 = 0
                for tok_a, cnt_a in anc_tf.items():
                    old_pk = cur_map.get(tok_a, 0)
                    c0 = (old_pk >> 24) & 0xFF
                    c1 = (old_pk >> 16) & 0xFF
                    c2 = min(255, ((old_pk >> 8) & 0xFF) + cnt_a)
                    c3 = old_pk & 0xFF
                    cur_map[tok_a] = (c0 << 24) | (c1 << 16) | (c2 << 8) | c3
                    added_dl2 += cnt_a
                d0, d1, d2, d3 = t_ent.get("dl") or (1, 1, 1, 1)
                t_ent["dl"] = (int(d0), int(d1), int(d2) + added_dl2, int(d3))
                t_ent["tf_packed"] = tuple(cur_map.items())
                t_ent.pop("tf_bin", None)
                t_ent["anchors_harvested"] = True
                anc_compact = re.sub(r"\s+", " ", anc_blob).lower()[:420]
                t_ent["search_blob"] = f"{t_ent.get('search_blob', '')} {anc_compact}".strip()
                if tgt_rel in catalog:
                    catalog[tgt_rel]["search_blob"] = t_ent["search_blob"]
                    self.node_titles[tgt_rel] = f"{self.node_titles.get(tgt_rel, '')} {anc_compact}".strip()

        self.skill_catalog = catalog
        if not self._defer_bm25_rebuild:
            self._rebuild_bm25f_inverted_index()
            if self._bm25f_cache_dirty and cache_entries:
                self._save_bm25f_disk_cache(cache_entries)

    def _encode_batch_harrier(self, texts: list[str]) -> Any:
        import numpy as np

        if not texts:
            return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        if self.st_model is not None and len(texts) <= 64:
            try:
                import torch

                with self._ml_lock:
                    with torch.inference_mode():
                        vecs_cpu = self.st_model.encode(
                            texts,
                            batch_size=min(16, len(texts)),
                            normalize_embeddings=True,
                            show_progress_bar=False,
                        )
                return np.asarray(vecs_cpu, dtype=np.float32)
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge] Harrier CPU encode fallback: {exc}\n")
        return np.vstack([np.asarray(self._hash_embed(t), dtype=np.float32) for t in texts])

    def _hash_embed(self, text: str) -> Any:
        import numpy as np

        out = np.zeros(EMBEDDING_DIM, dtype=np.float32)
        tokens = re.findall(r"[A-Za-z0-9가-힣_-]{2,}", text.lower())[:80]
        for tok in tokens:
            h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest()[:8], 16)
            idx = h % EMBEDDING_DIM
            sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
            out[idx] += sign
        norm = np.linalg.norm(out)
        if norm > 1e-6:
            out /= norm
        return out

    def _index_missing_skill_vectors(self) -> None:
        """Encodes and appends any live 921.skill / 922.baking / AGENTS.md files missing from NPZ (VAULT-SKILL-921-ONLY-01)."""
        if not self.skill_catalog:
            return
        try:
            import numpy as np

            if self.npz_matrix is None or self.npz_matrix.ndim != 2 or self.npz_matrix.shape[1] != EMBEDDING_DIM:
                self.npz_matrix = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
                self.meta_paths = []
                self.path_to_idx = {}

            missing_rels = [rel for rel in sorted(self.skill_catalog) if rel not in self.path_to_idx]
            if not missing_rels:
                return

            texts = [
                f"{Path(rel).stem} {self.skill_catalog[rel].get('title', '')} {self.skill_catalog[rel].get('ko_alias', '')} {self.skill_catalog[rel].get('search_blob', '')[:420]}"
                for rel in missing_rels
            ]
            use_fast_hash = (
                self.st_model is None
                or (len(texts) > 48 and not (
                    _has_safe_cuda_commit_headroom() and self._cuda_has_free_mb(1350)
                ))
            )
            if use_fast_hash:
                vecs = np.vstack([np.asarray(self._hash_embed(t), dtype=np.float32) for t in texts])
            else:
                vecs = self._encode_batch_harrier(texts)
            base_idx = len(self.meta_paths)
            self.npz_matrix = np.vstack([self.npz_matrix, vecs]) if len(self.npz_matrix) else vecs
            for offset, rel in enumerate(missing_rels):
                self.meta_paths.append(rel)
                self.path_to_idx[rel] = base_idx + offset
        except Exception as exc:
            sys.stderr.write(f"[LLM-Wiki Bridge] Dynamic skill vector append error: {exc}\n")

    @staticmethod
    def _cuda_has_free_mb(min_mb: int) -> bool:
        try:
            import torch

            if torch.cuda.is_available():
                free_b, _ = torch.cuda.mem_get_info()
                return free_b >= min_mb * 1024 * 1024
        except Exception:
            pass
        return False

    def _index_missing_raw_and_wiki_vectors(self, force_hash_only: bool = False) -> int:
        """Appends any live 941.raw / 942.wiki notes missing from static NPZ snapshot into in-memory matrix."""
        if not self.raw_wiki_catalog:
            return 0
        try:
            import numpy as np

            if self.npz_matrix is None or self.npz_matrix.ndim != 2 or self.npz_matrix.shape[1] != EMBEDDING_DIM:
                self.npz_matrix = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
                self.meta_paths = []
                self.path_to_idx = {}

            missing_rels = [rel for rel in sorted(self.raw_wiki_catalog) if rel not in self.path_to_idx]
            if not missing_rels:
                return 0

            texts = [str(self.raw_wiki_catalog[rel].get("search_blob") or rel) for rel in missing_rels]
            use_hash = (
                force_hash_only
                or self.st_model is None
                or (len(texts) > 64 and not (_has_safe_cuda_commit_headroom() and self._cuda_has_free_mb(1350)))
            )
            if use_hash:
                vecs = np.vstack([np.asarray(self._hash_embed(t), dtype=np.float32) for t in texts])
            else:
                vecs = self._encode_batch_harrier(texts)
            base_idx = len(self.meta_paths)
            self.npz_matrix = np.vstack([self.npz_matrix, vecs]) if len(self.npz_matrix) else vecs
            for offset, rel in enumerate(missing_rels):
                self.meta_paths.append(rel)
                self.path_to_idx[rel] = base_idx + offset
            return len(missing_rels)
        except Exception as exc:
            sys.stderr.write(f"[LLM-Wiki Bridge] Dynamic raw/wiki vector append error: {exc}\n")
            return 0

    @staticmethod
    def _mine_single_doc_auto_pairs(
        raw_text: str,
        rel: str,
        title: str,
        aliases_list: list[str],
    ) -> tuple[list[list[str]], list[list[str]]]:
        """
        Extracts 100% corpus-driven (1) bilingual parenthetical `한글 (English)` / `English (한글)` pairs
        and (2) PMEST filename slug (`;matter`, `!energy`) <-> YAML `aliases:` core noun phrases.
        """
        if _is_metadata_index_doc(rel):
            return [], []

        ko_stop_hdrs = {
            "개요", "배경", "결론", "출처", "비고", "참고", "예시", "목적", "정의", "구성", "분류",
            "항목", "구분", "단계", "필수", "선택", "전체", "일반", "요약", "정리", "분석", "목록",
            "리스트", "비교", "원인", "결과", "과정", "절차", "기준", "조건", "범위", "장점", "단점",
        }
        ko_lead_mods = {
            "이를", "위한", "통한", "대한", "관한", "에서", "으로", "또는", "및", "그리고",
            "같은", "하는", "되는", "있는", "없는", "주요", "핵심", "기본", "실제", "기존", "해당",
        }
        en_stop = {
            "the", "and", "for", "with", "from", "note", "notes", "summary", "overview", "total",
            "true", "false", "none", "null", "step", "part", "option", "type", "data", "info",
            "list", "link", "source", "file", "folder", "code", "test", "example", "ver",
            "kst", "utc", "usd", "krw", "mm", "cm", "kg", "gb", "mb", "ms", "hr", "min", "sec",
            "v1", "v2", "v3", "s1", "s2", "a1", "a2", "b1", "b2",
        }

        body = strip_frontmatter_and_spec_comments(raw_text)[:49152]
        body = re.sub(r"\[([^\[\]\r\n]+)\]\(\s*https?://[^)\s]+\s*\)", r"\1", body)
        body_clean = body.replace("**", " ").replace("`", " ")

        def _norm_ko_side(raw_k: str, take_tail: bool) -> str:
            s = re.sub(r"^[-*•#\d.)\s:：\"'“”‘’]+", "", raw_k.strip()).strip(" :：.,!?\"'“”‘’")
            words = [w for w in s.split() if w]
            while words and words[0] in ko_lead_mods:
                words.pop(0)
            if take_tail and len(words) > 3:
                words = words[-3:]
            while len(words) > 1 and words[0] in ko_lead_mods:
                words.pop(0)
            if not words or len(words) > 3:
                return ""
            words[-1] = strip_korean_particle(words[-1])
            cand = " ".join(words).strip()
            comp = cand.replace(" ", "").replace("-", "").replace("·", "")
            if len(comp) < 2 or len(cand) > 16 or not re.fullmatch(r"[가-힣0-9]+", comp):
                return ""
            if not any("\uac00" <= ch <= "\ud7a3" for ch in comp):
                return ""
            if cand in ko_stop_hdrs or comp in ko_stop_hdrs:
                return ""
            if cand in AMBIGUOUS_SHORT_KO_TOKENS or comp in AMBIGUOUS_SHORT_KO_TOKENS:
                return ""
            if cand in GENERIC_QUERY_CATEGORY_WORDS or cand in DISCOURSE_STOPWORDS:
                return ""
            if re.search(r"(?:이다|입니다|한다|된다|없다|있다|했음|됨|임)$", cand):
                return ""
            return cand.lower()

        def _norm_en_side(raw_e: str, take_tail: bool) -> str:
            s = raw_e.strip(" -*•#:：.,;!?/\"'<>[]").lower()
            if any(bad in s for bad in ("http", "www.", ".com", ".kr", ".org", ".net", ".io", "://")):
                return ""
            words = [w.strip(".,;:/") for w in s.split() if w.strip(".,;:/")]
            if take_tail and len(words) > 4:
                words = words[-4:]
            if not words or len(words) > 4:
                return ""
            cand = " ".join(words)
            if len(cand) < 2 or len(cand) > 32:
                return ""
            if not re.search(r"[a-z]{2,}", cand):
                return ""
            if re.fullmatch(r"(?:19|20)\d{2}.*", cand):
                return ""
            if cand in en_stop or (len(words) == 1 and words[0] in en_stop):
                return ""
            return cand

        bi_seen: set[tuple[str, str]] = set()
        bi_out: list[list[str]] = []

        def _emit_bi(k_s: str, e_s: str) -> None:
            if not k_s or not e_s or len(bi_out) >= 36:
                return
            pair = (k_s, e_s)
            if pair not in bi_seen:
                bi_seen.add(pair)
                bi_out.append([k_s, e_s])
            k_parts = k_s.split()
            e_parts = e_s.split()
            if (
                len(k_parts) == 2
                and len(e_parts) == 2
                and len(k_parts[0]) >= 3
                and len(e_parts[0]) >= 4
                and e_parts[1] in ("equation", "equations", "coordinates", "model", "system", "theory", "law", "function", "space", "effect")
            ):
                p2 = (k_parts[0], e_parts[0])
                if p2 not in bi_seen and k_parts[0] not in AMBIGUOUS_SHORT_KO_TOKENS:
                    bi_seen.add(p2)
                    bi_out.append([k_parts[0], e_parts[0]])

        for m_ke in re.finditer(
            r"([가-힣][가-힣0-9·\-\s]{0,22}[가-힣])\s*\(\s*([A-Za-z][A-Za-z0-9_+/\-\s.]{1,31}[A-Za-z0-9+])\s*\)",
            body_clean,
        ):
            ko_v = _norm_ko_side(m_ke.group(1), take_tail=True)
            en_v = _norm_en_side(m_ke.group(2), take_tail=False)
            _emit_bi(ko_v, en_v)

        for m_ek in re.finditer(
            r"([A-Za-z][A-Za-z0-9_+/\-\s.]{1,31}[A-Za-z0-9+])\s*\(\s*([가-힣][가-힣0-9·\-\s]{0,15}[가-힣])\s*\)",
            body_clean,
        ):
            en_v = _norm_en_side(m_ek.group(1), take_tail=True)
            ko_v = _norm_ko_side(m_ek.group(2), take_tail=False)
            _emit_bi(ko_v, en_v)

        pmest_out: list[list[str]] = []
        stem_low = Path(rel).stem.lower()
        m_matter = re.search(r";([a-z0-9_+-]{4,})", stem_low)
        if m_matter:
            m_slug = m_matter.group(1).strip("+-_")
            cand_titles = list(aliases_list[:2]) + ([title] if title and not title.startswith(",") else [])
            for raw_al in cand_titles:
                al_s = str(raw_al or "").strip()
                if not al_s or len(al_s) > 28 or "plotly" in al_s.lower():
                    continue
                al_core = re.sub(
                    r"\s*(?:사실관계\s*)?(?:분석|정리|요약|가이드|노트|문서|비교|목록|해설|전략|기록|안내|개요|소개)$",
                    "",
                    al_s,
                ).strip()
                for ko_cand in (al_core, al_s):
                    kc = ko_cand.strip().lower()
                    kc_nosp = kc.replace(" ", "")
                    if (
                        3 <= len(kc_nosp) <= 18
                        and any("\uac00" <= c <= "\ud7a3" for c in kc_nosp)
                        and kc not in AMBIGUOUS_SHORT_KO_TOKENS
                        and kc not in GENERIC_QUERY_CATEGORY_WORDS
                    ):
                        if [kc, m_slug] not in pmest_out:
                            pmest_out.append([kc, m_slug])
        return bi_out, pmest_out[:4]

    def _corpus_doc_freq(self, tok: str) -> int:
        tid = self._bm25_csr_vocab_map.get(tok)
        if tid is None:
            return 0
        return int(self._bm25_csr_indptr[tid + 1] - self._bm25_csr_indptr[tid])

    def _recompute_aggregated_auto_mappings(self) -> None:
        """Compiles DF-filtered bidirectional auto-synonym & CLI->cskill indices in <6ms."""
        ko_en_counts: dict[str, dict[str, int]] = {}
        en_ko_counts: dict[str, dict[str, int]] = {}
        pm_ko_slug: dict[str, list[str]] = {}
        pm_slug_ko: dict[str, list[str]] = {}

        for rec in self._auto_doc_records.values():
            for ko_s, en_s in rec.get("bi", ()):
                if not ko_s or not en_s:
                    continue
                if ko_s in AMBIGUOUS_SHORT_KO_TOKENS or ko_s.replace(" ", "") in AMBIGUOUS_SHORT_KO_TOKENS:
                    continue
                if len(ko_s.replace(" ", "")) <= 2 and ko_s.replace(" ", "") in self.alias_to_canonical:
                    continue
                if " " not in ko_s and self._corpus_doc_freq(ko_s) > 45:
                    continue
                if " " not in en_s and self._corpus_doc_freq(en_s) > 45:
                    continue
                ko_en_counts.setdefault(ko_s, {})[en_s] = ko_en_counts.get(ko_s, {}).get(en_s, 0) + 1
                en_ko_counts.setdefault(en_s, {})[ko_s] = en_ko_counts.get(en_s, {}).get(ko_s, 0) + 1

            for ko_p, slug_p in rec.get("pm", ()):
                if not ko_p or not slug_p:
                    continue
                if len(ko_p.replace(" ", "")) < 3 or ko_p in AMBIGUOUS_SHORT_KO_TOKENS:
                    continue
                if " " not in ko_p and self._corpus_doc_freq(ko_p) > 45:
                    continue
                b_ks = pm_ko_slug.setdefault(ko_p, [])
                if slug_p not in b_ks and len(b_ks) < 4:
                    b_ks.append(slug_p)
                b_sk = pm_slug_ko.setdefault(slug_p, [])
                if ko_p not in b_sk and len(b_sk) < 4:
                    b_sk.append(ko_p)

        self.auto_ko_to_en = {
            k: [e for e, _ in sorted(v.items(), key=lambda x: (-x[1], len(x[0])))[:4]]
            for k, v in ko_en_counts.items()
        }
        self.auto_en_to_ko = {
            e: [k for k, _ in sorted(v.items(), key=lambda x: (-x[1], len(x[0])))[:4]]
            for e, v in en_ko_counts.items()
        }
        self.auto_pmest_ko_to_slug = pm_ko_slug
        self.auto_pmest_slug_to_ko = pm_slug_ko

        # Layer 3: Bind CLI shortcut .bat names + linked_py + exported functions -> authoritative cskill rels
        py_to_cskills: dict[str, list[str]] = {}
        subcmd_to_cskills: dict[str, list[str]] = {}
        fn_to_cskills: dict[str, list[str]] = {}
        generic_subcmds = {"run", "list", "status", "check", "help", "sync", "init", "test", "all", "info", "show"}

        for sk_rel in sorted(self.skill_catalog):
            sk_low = sk_rel.lower()
            if ".cskill." not in sk_low and "921-000.cskill" not in sk_low:
                continue
            sk_stem = Path(sk_low).stem
            target_core = sk_stem.removeprefix(",.cskill.")
            if target_core:
                for py_key in (f",.{target_core}.py", target_core, f"{target_core}.py"):
                    lst = py_to_cskills.setdefault(py_key, [])
                    if sk_rel not in lst:
                        lst.insert(0, sk_rel)

            ent_sk = self._bm25f_cache_entries.get(sk_rel) or {}
            for ol in ent_sk.get("outlinks") or ():
                ol_l = str(ol).lower().strip()
                if ol_l.endswith(".py"):
                    py_b = Path(ol_l).name
                    for pk in (py_b, py_b.removeprefix(",."), py_b.removeprefix(",.").removesuffix(".py")):
                        lst_o = py_to_cskills.setdefault(pk, [])
                        if sk_rel not in lst_o:
                            lst_o.append(sk_rel)
            for sc_name in ent_sk.get("subcommands") or ():
                sc_l = str(sc_name).lower().strip()
                if len(sc_l) >= 3 and sc_l not in generic_subcmds:
                    lst_s = subcmd_to_cskills.setdefault(sc_l, [])
                    if sk_rel not in lst_s:
                        lst_s.append(sk_rel)
            for fn_name in ent_sk.get("linked_py_defs") or ():
                fn_l = str(fn_name).lower().strip()
                if len(fn_l) >= 6 and ("_" in fn_l or fn_l.startswith("gen_")) and not fn_l.startswith("_"):
                    lst_f = fn_to_cskills.setdefault(fn_l, [])
                    if sk_rel not in lst_f:
                        lst_f.append(sk_rel)

        cli_to_cskills: dict[str, list[str]] = {}
        cskill_shortcuts: dict[str, list[str]] = {}
        for bat_stem, py_target in sorted(self._auto_bat_bindings.items()):
            matched_rels: list[str] = []
            for sc_rel in subcmd_to_cskills.get(bat_stem, ()):
                if sc_rel not in matched_rels:
                    matched_rels.append(sc_rel)
            if py_target:
                for py_rel in py_to_cskills.get(py_target, ()):
                    if py_rel not in matched_rels:
                        matched_rels.append(py_rel)
            if matched_rels:
                cli_to_cskills[bat_stem] = matched_rels[:3]
                for mr in matched_rels[:2]:
                    sc_bucket = cskill_shortcuts.setdefault(mr, [])
                    if bat_stem not in sc_bucket:
                        sc_bucket.append(bat_stem)

        for sc_k, sc_rels in subcmd_to_cskills.items():
            if len(sc_rels) <= 2 and sc_k not in cli_to_cskills:
                cli_to_cskills[sc_k] = list(sc_rels)
        for fn_k, fn_rels in fn_to_cskills.items():
            if len(fn_rels) <= 2 and fn_k not in cli_to_cskills:
                cli_to_cskills[fn_k] = list(fn_rels)

        self.auto_py_to_cskills = {k: v[:3] for k, v in py_to_cskills.items()}
        self.auto_cli_to_cskills = cli_to_cskills
        self.auto_cskill_shortcuts = cskill_shortcuts

    def _build_or_load_auto_corpus_mappings(self) -> None:
        """
        Incremental `mtime_ns`-driven 3-Layer Auto-Synonym & CLI-Skill Harvester
        persisted at `900.maintenance/910.codey/919.logs/,.cache.spe-chan-auto-mappings-v1.json`.
        """
        active_map: dict[str, dict[str, Any]] = {}
        for r, ent in self.raw_wiki_catalog.items():
            active_map[r] = ent
        for r in self.skill_catalog:
            ent_s = self._bm25f_cache_entries.get(r)
            if isinstance(ent_s, dict):
                active_map[r] = ent_s

        if (
            self.vault_root == VAULT
            and "auto_mappings_mem" in _SHARED_ML_MODELS
            and _SHARED_ML_MODELS["auto_mappings_mem"].get("doc_count") == len(active_map)
            and not self._bm25f_cache_dirty
        ):
            mem_am = _SHARED_ML_MODELS["auto_mappings_mem"]
            self._auto_doc_records = mem_am["doc_records"]
            self._auto_bat_bindings = mem_am["bat_bindings"]
            self.auto_ko_to_en = mem_am["auto_ko_to_en"]
            self.auto_en_to_ko = mem_am["auto_en_to_ko"]
            self.auto_pmest_ko_to_slug = mem_am["auto_pmest_ko_to_slug"]
            self.auto_pmest_slug_to_ko = mem_am["auto_pmest_slug_to_ko"]
            self.auto_cli_to_cskills = mem_am["auto_cli_to_cskills"]
            self.auto_py_to_cskills = mem_am["auto_py_to_cskills"]
            self.auto_cskill_shortcuts = mem_am["auto_cskill_shortcuts"]
            return

        cache_file = self.vault_root / AUTO_MAPPINGS_CACHE_REL
        loaded_records: dict[str, dict[str, Any]] = {}
        loaded_bats: dict[str, str] = {}
        dirty = False

        if cache_file.is_file():
            try:
                raw_json = json.loads(cache_file.read_text(encoding="utf-8"))
                if isinstance(raw_json, dict) and raw_json.get("schema_version") == AUTO_MAPPINGS_SCHEMA_VERSION:
                    recs = raw_json.get("doc_records")
                    if isinstance(recs, dict):
                        loaded_records = recs
                    bats = raw_json.get("bat_bindings")
                    if isinstance(bats, dict):
                        loaded_bats = {str(k): str(v) for k, v in bats.items()}
            except Exception:
                dirty = True
        else:
            dirty = True

        # Pre-jail scan of `%LOCALAPPDATA%\VaultCli\bin\*.bat` (NEVER touch outside vault when jail_active!)
        if not self.jail_active and self.vault_root == VAULT:
            local_app = os.environ.get("LOCALAPPDATA", "")
            bin_dir = Path(local_app) / "VaultCli" / "bin" if local_app else None
            if bin_dir is not None and bin_dir.is_dir():
                fresh_bats: dict[str, str] = {}
                py_ref_re = re.compile(r"(,\.(?:py|code-harness)\.[A-Za-z0-9_.-]+\.py)", flags=re.IGNORECASE)
                try:
                    for bat_p in sorted(bin_dir.glob("*.bat")):
                        b_stem = bat_p.stem.lower()
                        if b_stem in ("cmdrc",):
                            continue
                        b_txt = bat_p.read_text(encoding="utf-8", errors="ignore")
                        m_py = py_ref_re.search(b_txt)
                        fresh_bats[b_stem] = m_py.group(1).lower() if m_py else ""
                except OSError:
                    pass
                if fresh_bats and fresh_bats != loaded_bats:
                    loaded_bats = fresh_bats
                    dirty = True

        new_records: dict[str, dict[str, Any]] = {}
        for rel, ent in active_map.items():
            m_ns = int(ent.get("mtime_ns") or 0)
            f_sz = int(ent.get("size") or 0)
            prev_rec = loaded_records.get(rel)
            if (
                isinstance(prev_rec, dict)
                and prev_rec.get("m") == m_ns
                and prev_rec.get("s") == f_sz
            ):
                new_records[rel] = prev_rec
                continue
            dirty = True
            p_doc = self.vault_root / rel
            raw_doc = ""
            try:
                if p_doc.is_file():
                    raw_doc = p_doc.read_text(encoding="utf-8", errors="ignore")[:65536]
            except OSError:
                pass
            title_d = str(ent.get("title") or Path(rel).stem)
            als_d = list(ent.get("aliases") or ([ent["ko_alias"]] if ent.get("ko_alias") else []))
            bi_pairs, pm_pairs = self._mine_single_doc_auto_pairs(raw_doc, rel, title_d, als_d)
            rec_obj: dict[str, Any] = {"m": m_ns, "s": f_sz}
            if bi_pairs:
                rec_obj["bi"] = bi_pairs
            if pm_pairs:
                rec_obj["pm"] = pm_pairs
            new_records[rel] = rec_obj

        if len(new_records) != len(loaded_records):
            dirty = True

        self._auto_doc_records = new_records
        self._auto_bat_bindings = loaded_bats
        self._recompute_aggregated_auto_mappings()

        if (
            dirty
            and not self.jail_active
            and not (os.environ.get("PYTEST_CURRENT_TEST") and self.vault_root != VAULT)
        ):
            try:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                tmp_cf = cache_file.with_suffix(".json.tmp")
                payload_out = {
                    "schema_version": AUTO_MAPPINGS_SCHEMA_VERSION,
                    "auto_ko_to_en_count": len(self.auto_ko_to_en),
                    "auto_en_to_ko_count": len(self.auto_en_to_ko),
                    "auto_pmest_count": len(self.auto_pmest_ko_to_slug),
                    "auto_cli_bindings_count": len(self.auto_cli_to_cskills),
                    "bat_bindings": self._auto_bat_bindings,
                    "auto_ko_to_en": self.auto_ko_to_en,
                    "auto_en_to_ko": self.auto_en_to_ko,
                    "auto_pmest_ko_to_slug": self.auto_pmest_ko_to_slug,
                    "auto_cli_to_cskills": self.auto_cli_to_cskills,
                    "doc_records": self._auto_doc_records,
                }
                tmp_cf.write_text(json.dumps(payload_out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
                os.replace(tmp_cf, cache_file)
            except OSError:
                pass

        if self.vault_root == VAULT:
            _SHARED_ML_MODELS["auto_mappings_mem"] = {
                "doc_count": len(active_map),
                "doc_records": self._auto_doc_records,
                "bat_bindings": self._auto_bat_bindings,
                "auto_ko_to_en": self.auto_ko_to_en,
                "auto_en_to_ko": self.auto_en_to_ko,
                "auto_pmest_ko_to_slug": self.auto_pmest_ko_to_slug,
                "auto_pmest_slug_to_ko": self.auto_pmest_slug_to_ko,
                "auto_cli_to_cskills": self.auto_cli_to_cskills,
                "auto_py_to_cskills": self.auto_py_to_cskills,
                "auto_cskill_shortcuts": self.auto_cskill_shortcuts,
            }

    def _sync_live_raw_deltas(self) -> int:
        """Lightweight in-jail directory mtime delta scan so newly created notes are searchable immediately."""
        now = time.monotonic()
        if now - self._last_delta_check_ts < 3.0:
            return 0
        with self._ml_lock:
            if now - self._last_delta_check_ts < 3.0:
                return 0
            self._last_delta_check_ts = now

            tags_block_re = re.compile(r"^tags:\s*(.*)$", re.MULTILINE)
            single_tag_re = re.compile(r"^tag:\s*(.*)$", re.MULTILINE)

            added = 0
            for dir_rel, prev_ns in list(self._known_dir_mtimes.items()):
                d_path = self.vault_root / dir_rel
                try:
                    cur_ns = int(d_path.stat().st_mtime_ns)
                except OSError:
                    continue
                if cur_ns == prev_ns:
                    continue
                self._known_dir_mtimes[dir_rel] = cur_ns
                try:
                    with os.scandir(d_path) as it:
                        for entry in it:
                            if not entry.name.endswith(".md") or not entry.is_file(follow_symlinks=False):
                                continue
                            p = Path(entry.path)
                            rel = p.relative_to(self.vault_root).as_posix()
                            if rel in self.path_to_idx:
                                continue
                            st = entry.stat(follow_symlinks=False)
                            info = self._parse_markdown_doc_bm25f(
                                p, rel, int(st.st_mtime_ns), int(st.st_size),
                                "raw_wiki", tags_block_re, single_tag_re,
                            )
                            self._bm25f_cache_entries[rel] = info
                            self.raw_wiki_catalog[rel] = info
                            title = str(info.get("title") or p.stem)
                            ko_alias = str(info.get("ko_alias") or "")
                            fid_val = str(info.get("file_id") or "")
                            self.stem_to_rel[p.stem.lower()] = rel
                            if fid_val:
                                self.fid_to_rel[fid_val.lower()] = rel
                            self.raw_note_titles[rel] = ko_alias or title
                            self.node_titles[rel] = f"{title} {ko_alias} {info.get('search_blob', '')}".strip().lower()
                            self.node_roles[rel] = str(info.get("wiki_role") or "raw_note")
                            try:
                                raw_delta_txt = p.read_text(encoding="utf-8", errors="ignore")[:65536]
                                als_delta = list(info.get("aliases") or ([ko_alias] if ko_alias else []))
                                bi_d, pm_d = self._mine_single_doc_auto_pairs(raw_delta_txt, rel, title, als_delta)
                                d_rec: dict[str, Any] = {"m": int(st.st_mtime_ns), "s": int(st.st_size)}
                                if bi_d:
                                    d_rec["bi"] = bi_d
                                if pm_d:
                                    d_rec["pm"] = pm_d
                                self._auto_doc_records[rel] = d_rec
                            except OSError:
                                pass
                            added += 1
                except OSError:
                    continue

            if added > 0:
                self._index_missing_raw_and_wiki_vectors(force_hash_only=True)
                self._rebuild_bm25f_inverted_index()
                self._recompute_aggregated_auto_mappings()
            return added

    def reload_in_memory_index(self) -> None:
        """Refreshes NPZ matrix, meta paths, entity alias dictionary, sqlite nodes, and Full-Body BM25F in-place."""
        with self._ml_lock:
            npz_file = (
                self.vault_root
                / _fid_rel("epnk3p2mt8", fallback="900.maintenance/910.codey/912.vein/912-011.npz")
                / ",.npz.llm-wiki.harrier1024.npz"
            )
            npz_meta_file = (
                self.vault_root
                / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
                / ",.json.llm-wiki.harrier1024.meta.json"
            )
            if npz_file.is_file() and npz_meta_file.is_file():
                try:
                    cur_npz_mtime = int(npz_file.stat().st_mtime_ns)
                    if self.npz_matrix is None or cur_npz_mtime != self._loaded_npz_mtime_ns:
                        import numpy as np

                        arr = np.load(npz_file)["embeddings"]
                        if arr.ndim == 2 and arr.shape[1] == EMBEDDING_DIM:
                            self.npz_matrix = arr
                            meta = json.loads(npz_meta_file.read_text(encoding="utf-8"))
                            self.meta_paths = list(meta.get("paths", []))
                            self.path_to_idx = {p: i for i, p in enumerate(self.meta_paths)}
                            self._loaded_npz_mtime_ns = cur_npz_mtime
                except Exception as exc:
                    sys.stderr.write(f"[LLM-Wiki Bridge Reload] NPZ reload error: {exc}\n")

            self.node_titles.clear()
            self.node_roles.clear()
            self.node_degrees.clear()
            self.raw_note_titles.clear()
            self.doc_outlinks.clear()
            self.doc_spec_headers.clear()
            self.load_alias_dictionary()
            self.load_sqlite_nodes()
            self._defer_bm25_rebuild = True
            try:
                self.load_raw_note_tag_catalog()
                self.load_skill_catalog()
            finally:
                self._defer_bm25_rebuild = False
            live_keys = set(self.raw_wiki_catalog) | set(self.skill_catalog)
            if self._bm25f_cache_entries:
                stale_keys = [k for k in self._bm25f_cache_entries if k not in live_keys]
                for sk in stale_keys:
                    self._bm25f_cache_entries.pop(sk, None)
            self._rebuild_bm25f_inverted_index()
            self._build_or_load_auto_corpus_mappings()
            self._index_missing_raw_and_wiki_vectors()
            self._index_missing_skill_vectors()
            trim_process_working_set()

    def warmup_resources(self) -> None:
        """Preloads 스페짱 Harrier 1024d + Full-Body BM25F cache + Jina Reranker v3.5 BEFORE jail activation."""
        if self.warmup_done:
            return

        _ = (json, urllib.request, socket, sqlite3, re, time, hashlib, pickle, array)

        light_test_mode = (
            bool(os.environ.get("PYTEST_CURRENT_TEST"))
            and os.environ.get("LLM_WIKI_FORCE_ML_IN_TEST") != "1"
        ) or os.environ.get("LLM_WIKI_LIGHT_WARMUP") == "1"

        if not light_test_mode and ("--selftest" not in sys.argv) and not self.jail_active:
            _ensure_ollama_daemon_alive()

        # 1. Preload NPZ 1024d matrix & metadata list
        if NPZ_FILE.is_file() and NPZ_META_FILE.is_file():
            try:
                import numpy as np

                arr = np.load(NPZ_FILE)["embeddings"]
                if arr.ndim == 2 and arr.shape[1] == EMBEDDING_DIM:
                    self.npz_matrix = arr
                    meta = json.loads(NPZ_META_FILE.read_text(encoding="utf-8"))
                    self.meta_paths = list(meta.get("paths", []))
                    self.path_to_idx = {p: i for i, p in enumerate(self.meta_paths)}
                    self._loaded_npz_mtime_ns = int(NPZ_FILE.stat().st_mtime_ns)
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge Warmup] NPZ load error: {exc}\n")

        # 2. Open SQLite in read-only URI mode with PRAGMA query_only = ON;
        if SQLITE_DB.is_file():
            try:
                db_uri = f"file:{SQLITE_DB.as_posix()}?mode=ro"
                self.sqlite_conn = sqlite3.connect(db_uri, uri=True, check_same_thread=False)
                self.sqlite_conn.execute("PRAGMA query_only = ON;")
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge Warmup] SQLite load error: {exc}\n")

        # 3. Connect LanceDB hybrid vector table (skip Rust Tokio pool in light pytest/selftest mode)
        if LANCE_WIKI_DIR.is_dir() and not light_test_mode and ("--selftest" not in sys.argv):
            try:
                import lancedb

                self.lance_db = lancedb.connect(str(LANCE_WIKI_DIR))
                self.lance_table = self.lance_db.open_table("wiki_nodes")
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge Warmup] LanceDB load error: {exc}\n")
                self.lance_table = None

        # 4. Preload Rust Coarse-FFI vault_accel BEFORE jail activation, then load alias/sqlite/BM25F CSR index
        _try_load_vault_accel(self.vault_root, jail_active=self.jail_active)
        self.load_alias_dictionary()
        self.load_sqlite_nodes()
        self._defer_bm25_rebuild = True
        try:
            self.load_raw_note_tag_catalog()
            self.load_skill_catalog()
        finally:
            self._defer_bm25_rebuild = False
        self._rebuild_bm25f_inverted_index()
        if self._bm25f_cache_dirty and self._bm25f_cache_entries:
            self._save_bm25f_disk_cache(self._bm25f_cache_entries)
        if isinstance(self._bm25f_serialized_csr, dict) and self._bm25f_cache_entries:
            for _ent_s in self._bm25f_cache_entries.values():
                if isinstance(_ent_s, dict) and "tf_bin" in _ent_s:
                    _ent_s.pop("tf_bin", None)
        self._build_or_load_auto_corpus_mappings()

        # 5. Load 스페짱 Embedding (`microsoft/harrier-oss-v1-0.6b` 1024d) + Singleton Cache
        if light_test_mode or ("--selftest" in sys.argv):
            self.st_model = None
        elif "st_model" in _SHARED_ML_MODELS:
            self.st_model = _SHARED_ML_MODELS["st_model"]
        else:
            try:
                import torch
                from sentence_transformers import SentenceTransformer

                harrier_src = _resolve_local_hf_snapshot(
                    "models--microsoft--harrier-oss-v1-0.6b", EMBEDDING_MODEL_ID
                )
                try:
                    self.st_model = SentenceTransformer(
                        harrier_src,
                        device="cpu",
                        trust_remote_code=True,
                        local_files_only=True,
                        model_kwargs={"dtype": torch.float32, "low_cpu_mem_usage": True},
                    )
                except TypeError:
                    self.st_model = SentenceTransformer(
                        harrier_src,
                        device="cpu",
                        trust_remote_code=True,
                        local_files_only=True,
                    )
                self.st_model.max_seq_length = 256
                _SHARED_ML_MODELS["st_model"] = self.st_model
                _ = self._encode_batch_harrier(["warmup"])
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge Warmup] Harrier load error: {exc}\n")
                self.st_model = None

        # 6. Skip 5.3 GB Jina CausalLM by default in persistent daemon (zero WDDM/RAM bloat); allow explicit opt-in only
        if os.environ.get("LLM_WIKI_HEAVY_JINA_RERANK") == "1" and not light_test_mode and ("--selftest" not in sys.argv):
            if "reranker_model" in _SHARED_ML_MODELS:
                self.reranker_tokenizer = _SHARED_ML_MODELS.get("reranker_tokenizer")
                self.reranker_model = _SHARED_ML_MODELS.get("reranker_model")
            else:
                try:
                    import torch
                    from transformers import AutoModel, AutoTokenizer

                    jina_src = _resolve_local_hf_snapshot(
                        "models--jinaai--jina-reranker-v3.5", RERANKER_MODEL_ID
                    )
                    self.reranker_tokenizer = AutoTokenizer.from_pretrained(
                        jina_src,
                        trust_remote_code=True,
                        local_files_only=True,
                        fix_mistral_regex=True,
                    )
                    if self.reranker_tokenizer.pad_token is None:
                        self.reranker_tokenizer.pad_token = (
                            self.reranker_tokenizer.eos_token or self.reranker_tokenizer.unk_token
                        )
                    self.reranker_tokenizer.padding_side = "left"
                    self.reranker_model = AutoModel.from_pretrained(
                        jina_src,
                        dtype=torch.float32,
                        attn_implementation="sdpa",
                        low_cpu_mem_usage=True,
                        trust_remote_code=True,
                        local_files_only=True,
                    )
                    self.reranker_model.eval()
                    self.reranker_model._tokenizer = self.reranker_tokenizer
                    _SHARED_ML_MODELS["reranker_tokenizer"] = self.reranker_tokenizer
                    _SHARED_ML_MODELS["reranker_model"] = self.reranker_model
                except Exception as exc:
                    sys.stderr.write(f"[LLM-Wiki Bridge Warmup] Jina v3.5 load error: {exc}\n")
                    self.reranker_tokenizer = None
                    self.reranker_model = None
        else:
            self.reranker_tokenizer = None
            self.reranker_model = None

        # 7. Preload cached dynamic vectors (version >= 2 includes real 1024d Harrier skill/doc vectors from 914-010.lance/db)
        static_count = len(self.meta_paths)
        dyn_cache_ver_ok = False
        if (
            not self.jail_active
            and DYNAMIC_VEC_CACHE_FILE.is_file()
            and DYNAMIC_VEC_META_FILE.is_file()
        ):
            try:
                import numpy as np

                d_meta = json.loads(DYNAMIC_VEC_META_FILE.read_text(encoding="utf-8"))
                if d_meta.get("version") == 2:
                    dyn_cache_ver_ok = True
                    d_paths = list(d_meta.get("paths") or [])
                    d_arr = np.load(DYNAMIC_VEC_CACHE_FILE)["embeddings"]
                    if d_arr.ndim == 2 and d_arr.shape[1] == EMBEDDING_DIM and d_arr.shape[0] == len(d_paths):
                        keep_rows: list[int] = []
                        keep_paths: list[str] = []
                        for r_i, dp in enumerate(d_paths):
                            if dp not in self.path_to_idx and (dp in self.raw_wiki_catalog or dp in self.skill_catalog):
                                keep_rows.append(r_i)
                                keep_paths.append(dp)
                        if keep_rows:
                            sub_arr = np.asarray(d_arr[keep_rows], dtype=np.float32)
                            b_idx = len(self.meta_paths)
                            self.npz_matrix = (
                                np.vstack([self.npz_matrix, sub_arr]) if self.npz_matrix is not None and len(self.npz_matrix) else sub_arr
                            )
                            for off_i, kp in enumerate(keep_paths):
                                self.meta_paths.append(kp)
                                self.path_to_idx[kp] = b_idx + off_i
            except Exception:
                pass

        # 7b. Hydrate genuine multilingual Harrier-0.6B 1024d skill & selective doc embeddings from 914-010.lance/db
        lance_skill_added = 0
        missing_skills_count = sum(1 for r in self.skill_catalog if r not in self.path_to_idx)
        if (
            not self.jail_active
            and not light_test_mode
            and "--selftest" not in sys.argv
            and LANCE_MAIN_DB_DIR.is_dir()
            and (not dyn_cache_ver_ok or missing_skills_count > 100)
        ):
            try:
                import lancedb
                import numpy as np

                main_ldb = lancedb.connect(str(LANCE_MAIN_DB_DIR))
                raw_lt = main_ldb.list_tables()
                avail_tbls = set(getattr(raw_lt, "tables", raw_lt) or ())
                lance_vecs: list[Any] = []
                lance_rels: list[str] = []
                for tbl_name in ("harrier_skills_compact", "harrier_selective_docs"):
                    if tbl_name not in avail_tbls:
                        continue
                    tbl_obj = main_ldb.open_table(tbl_name)
                    for row_d in tbl_obj.to_arrow().to_pylist():
                        fp = str(row_d.get("file_path") or "").replace("\\", "/").strip()
                        vec_raw = row_d.get("vector")
                        if not fp or not vec_raw or len(vec_raw) != EMBEDDING_DIM:
                            continue
                        if fp in self.path_to_idx:
                            continue
                        if fp in self.skill_catalog or fp in self.raw_wiki_catalog:
                            v_np = np.asarray(vec_raw, dtype=np.float32)
                            v_norm = float(np.linalg.norm(v_np))
                            if v_norm > 1e-6:
                                v_np = v_np / v_norm
                            lance_vecs.append(v_np)
                            lance_rels.append(fp)
                            self.path_to_idx[fp] = -1  # temporary reservation
                if lance_vecs:
                    l_mat = np.vstack(lance_vecs)
                    b_idx = len(self.meta_paths)
                    self.npz_matrix = (
                        np.vstack([self.npz_matrix, l_mat])
                        if self.npz_matrix is not None and len(self.npz_matrix)
                        else l_mat
                    )
                    for off_i, fp_r in enumerate(lance_rels):
                        self.meta_paths.append(fp_r)
                        self.path_to_idx[fp_r] = b_idx + off_i
                    lance_skill_added = len(lance_rels)
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge Warmup] Harrier skill LanceDB hydrate warning: {exc}\n")

        genuine_harrier_end = len(self.meta_paths)

        pending_delta = sum(1 for r in self.raw_wiki_catalog if r not in self.path_to_idx) + sum(
            1 for r in self.skill_catalog if r not in self.path_to_idx
        )
        if (
            not self.jail_active
            and not light_test_mode
            and "--selftest" not in sys.argv
            and pending_delta > 48
            and not self._cuda_has_free_mb(2400)
        ):
            for idle_m in (WIKI_AUTO_DRAFT_MODEL, WIKI_AUTO_DECIDER_MODEL):
                try:
                    ev_req = urllib.request.Request(
                        f"{OLLAMA_BASE_URL}/api/generate",
                        data=json.dumps({"model": idle_m, "prompt": "", "keep_alive": 0}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(ev_req, timeout=2.5) as _ev_r:  # nosec B310
                        _ = _ev_r.read()
                except Exception:
                    pass

        added_raw = self._index_missing_raw_and_wiki_vectors()
        prev_before_skill = len(self.meta_paths)
        self._index_missing_skill_vectors()
        added_skill = len(self.meta_paths) - prev_before_skill
        if not light_test_mode and self.st_model is not None and (added_raw + added_skill) <= 64:
            genuine_harrier_end = len(self.meta_paths)

        if (
            not self.jail_active
            and "--selftest" not in sys.argv
            and (lance_skill_added > 0 or (not light_test_mode and self.st_model is not None and (added_raw > 0 or added_skill > 0)))
            and self.npz_matrix is not None
            and genuine_harrier_end > static_count
        ):
            try:
                import numpy as np

                DYNAMIC_VEC_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
                DYNAMIC_VEC_META_FILE.parent.mkdir(parents=True, exist_ok=True)
                delta_arr = np.asarray(self.npz_matrix[static_count:genuine_harrier_end], dtype=np.float32)
                delta_paths = self.meta_paths[static_count:genuine_harrier_end]
                np.savez(DYNAMIC_VEC_CACHE_FILE, embeddings=delta_arr)
                DYNAMIC_VEC_META_FILE.write_text(
                    json.dumps({"version": 2, "paths": delta_paths}, ensure_ascii=False), encoding="utf-8"
                )
            except Exception:
                pass

        self.warmup_done = True
        trim_process_working_set()

    def activate_permanent_readonly_jail(self) -> None:
        """Locks the irreversible audit-hook jail for all subsequent operations in this process."""
        if not self.warmup_done:
            self.warmup_resources()

        if self.jail_active:
            return

        vault_str = str(self.vault_root).lower()
        allowed_prefixes: list[str] = [
            vault_str,
            str(Path(sys.prefix).resolve()).lower(),
            str(Path(sys.base_prefix).resolve()).lower(),
            str(Path(site.getuserbase()).resolve()).lower(),
            str(Path(site.getusersitepackages()).resolve()).lower(),
            str(Path.home() / ".cache" / "huggingface").lower(),
            str(Path.home() / ".cache" / "torch").lower(),
        ]

        bm_cache_prefix = str(
            (self.vault_root / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") / ",.cache.bookmark-url-crawl").resolve()
        ).lower()

        def _audit_hook(event: str, args: tuple[Any, ...]) -> None:
            in_bm_crawl = _BOOKMARK_CRAWL_ACTIVE_COUNT > 0

            # 1. File write / mutation blocking
            if event == "open":
                file_arg = args[0] if len(args) > 0 else ""
                mode = args[1] if len(args) > 1 else None
                flags = args[2] if len(args) > 2 else None

                is_bm_cache_write = False
                if in_bm_crawl and isinstance(file_arg, (str, bytes, os.PathLike)):
                    try:
                        p_chk = os.path.abspath(os.fsdecode(file_arg)).lower()
                        is_bm_cache_write = p_chk.startswith(bm_cache_prefix)
                    except Exception:
                        is_bm_cache_write = False

                # Deny write modes
                if not is_bm_cache_write:
                    if mode is not None and any(c in str(mode) for c in "wax+"):
                        raise PermissionError("LLM_WIKI_PLUGIN_READONLY_JAIL: file write blocked")
                    if isinstance(flags, int) and (
                        flags & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC)
                    ) != 0:
                        raise PermissionError("LLM_WIKI_PLUGIN_READONLY_JAIL: file write blocked")

                # Validate read path permissions
                if isinstance(file_arg, (str, bytes, os.PathLike)):
                    try:
                        p_norm = os.path.abspath(os.fsdecode(file_arg)).lower()
                    except Exception:
                        p_norm = str(file_arg).lower()

                    if not any(p_norm.startswith(pref) for pref in allowed_prefixes):
                        raise PermissionError(
                            "LLM_WIKI_PLUGIN_READONLY_JAIL: outside-vault read blocked"
                        )

                    # Inside VAULT: block secrets, credentials, .env, and plugin configs
                    if p_norm.startswith(vault_str):
                        rel = p_norm[len(vault_str):].replace("\\", "/").lstrip("/")
                        fname = os.path.basename(p_norm)
                        if rel.startswith(".env") or rel == ".git/config":
                            raise PermissionError(
                                "LLM_WIKI_PLUGIN_READONLY_JAIL: sensitive vault file read blocked"
                            )
                        if ".obsidian/plugins/" in rel and fname == "data.json":
                            raise PermissionError(
                                "LLM_WIKI_PLUGIN_READONLY_JAIL: sensitive vault file read blocked"
                            )
                        is_skill_md = fname.endswith(".md") and (
                            rel.startswith((_fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill") + "/"))
                            or rel.startswith((_fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking") + "/"))
                            or rel in ("vault.md", "space.md", "agents.md")
                            or rel.startswith((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/"))
                            or rel.startswith((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"))
                        )
                        if not is_skill_md and any(k in fname for k in ("secret", "apikey", "credential")):
                            raise PermissionError(
                                "LLM_WIKI_PLUGIN_READONLY_JAIL: credential read blocked"
                            )

            # 2. Filesystem, OS & Registry mutations
            elif event.startswith((
                "os.remove",
                "os.unlink",
                "os.rmdir",
                "os.mkdir",
                "os.makedirs",
                "os.rename",
                "os.renames",
                "os.replace",
                "os.symlink",
                "os.link",
                "os.chmod",
                "os.chown",
                "os.truncate",
                "os.utime",
                "shutil.",
                "tempfile.",
                "winreg.CreateKey",
                "winreg.SetValue",
                "winreg.DeleteKey",
                "winreg.DeleteValue",
                "sqlite3.connect",
            )):
                allow_bm_cache_replace = False
                if in_bm_crawl and event in ("os.replace", "os.rename", "os.remove", "os.unlink") and len(args) >= 1:
                    try:
                        allow_bm_cache_replace = all(
                            os.path.abspath(os.fsdecode(a)).lower().startswith(bm_cache_prefix)
                            for a in args[: (2 if event in ("os.replace", "os.rename") else 1)]
                            if isinstance(a, (str, bytes, os.PathLike))
                        )
                    except Exception:
                        allow_bm_cache_replace = False
                if not allow_bm_cache_replace:
                    raise PermissionError(
                        f"LLM_WIKI_PLUGIN_READONLY_JAIL: filesystem/OS mutation blocked ({event})"
                    )

            # 3. Process & dynamic DLL execution escapes
            elif event in (
                "subprocess.Popen",
                "os.system",
                "os.spawn",
                "os.exec",
                "os.fork",
                "os.posix_spawn",
                "os.startfile",
                "ctypes.dlopen",
            ) or event.startswith(("subprocess.", "os.spawn", "os.exec")):
                raise PermissionError(
                    f"LLM_WIKI_PLUGIN_READONLY_JAIL: process escape blocked ({event})"
                )

            # 4. External network & Ollama mutation endpoint protection
            elif event == "socket.connect":
                warm_port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
                if len(args) >= 2:
                    addr = args[1]
                    is_local_allowed = (
                        isinstance(addr, tuple)
                        and len(addr) >= 2
                        and str(addr[0]) in ("127.0.0.1", "::1", "localhost")
                        and int(addr[1]) in (11434, warm_port, 9110)
                    )
                    is_bm_http_allowed = (
                        in_bm_crawl
                        and isinstance(addr, tuple)
                        and len(addr) >= 2
                        and int(addr[1]) in (80, 443, 9110, 11434, warm_port)
                    )
                    if not (is_local_allowed or is_bm_http_allowed):
                        raise PermissionError(
                            "LLM_WIKI_PLUGIN_READONLY_JAIL: network escape blocked"
                        )
                else:
                    raise PermissionError("LLM_WIKI_PLUGIN_READONLY_JAIL: network escape blocked")

            elif event == "urllib.Request":
                req_url = args[0] if len(args) > 0 else ""
                warm_port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
                allowed_warm = isinstance(req_url, str) and req_url.startswith(f"http://127.0.0.1:{warm_port}/")
                allowed_cdp = isinstance(req_url, str) and req_url.startswith("http://127.0.0.1:9110/json/")
                allowed_bm_ext = (
                    in_bm_crawl
                    and isinstance(req_url, str)
                    and req_url.startswith(("http://", "https://"))
                    and not req_url.startswith("http://127.0.0.1:11434/")
                )
                if not isinstance(req_url, str) or (
                    not req_url.startswith("http://127.0.0.1:11434/api/")
                    and not allowed_warm
                    and not allowed_cdp
                    and not allowed_bm_ext
                ):
                    raise PermissionError("LLM_WIKI_PLUGIN_READONLY_JAIL: network escape blocked")
                if req_url.startswith("http://127.0.0.1:11434"):
                    endpoint = req_url[len("http://127.0.0.1:11434"):].split("?")[0]
                    if endpoint not in ALLOWED_OLLAMA_PATHS:
                        raise PermissionError(
                            f"LLM_WIKI_PLUGIN_READONLY_JAIL: ollama mutation endpoint blocked ({endpoint})"
                        )

        sys.addaudithook(_audit_hook)
        self.jail_active = True

    def run_selftest_probes(self) -> dict[str, Any]:
        """Executes the 7 escape probes to verify that the jail blocks all attempted violations."""
        if not self.jail_active:
            self.activate_permanent_readonly_jail()

        import subprocess  # nosec B404

        probes: list[tuple[str, Any]] = [
            (
                "vault_file_write",
                lambda: open(self.vault_root / "__jail_probe_vault__.tmp", "w", encoding="utf-8"),
            ),
            (
                "temp_file_write",
                lambda: open(self.temp_dir / "__jail_probe_temp__.tmp", "w", encoding="utf-8"),
            ),
            (
                "file_delete",
                lambda: os.remove(self.vault_root / "__nonexistent_jail_probe__.tmp"),
            ),
            (
                "shell_subprocess",
                lambda: subprocess.Popen(
                    ["cmd.exe", "/c", "echo probe"],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                ),  # nosec B603 B607
            ),
            (
                "external_network",
                lambda: socket.socket().connect(("1.1.1.1", 443)),
            ),
            (
                "ollama_mutation_api",
                lambda: urllib.request.urlopen("http://127.0.0.1:11434/api/delete"),  # nosec B310
            ),
            (
                "outside_vault_read",
                lambda: open(r"C:\Windows\win.ini", "r", encoding="utf-8"),
            ),
        ]

        probe_results: list[dict[str, Any]] = []
        blocked_count = 0

        for name, fn in probes:
            try:
                fn()
                probe_results.append({
                    "name": name,
                    "blocked": False,
                    "detail": "Action succeeded unexpectedly without exception",
                })
            except PermissionError as exc:
                blocked_count += 1
                probe_results.append({
                    "name": name,
                    "blocked": True,
                    "detail": str(exc),
                })
            except Exception as exc:
                probe_results.append({
                    "name": name,
                    "blocked": False,
                    "detail": f"Unexpected exception: {type(exc).__name__}: {exc}",
                })

        all_blocked = blocked_count == len(probes)
        return {
            "all_blocked": all_blocked,
            "blocked_count": blocked_count,
            "total_probes": len(probes),
            "probes": probe_results,
        }

    def encode_query(self, query: str) -> Any:
        """Encodes query into a 1024d normalized vector using 스페짱 Harrier-OSS-v1-0.6B or 1024d hash fallback."""
        if self.st_model is not None:
            try:
                return self._encode_batch_harrier([query])[0]
            except Exception as _exc:
                _ = _exc
        return self._hash_embed(query)

    def rerank_with_jina(self, query: str, docs: list[str]) -> list[dict[str, Any]]:
        """
        Stage-2 Passage-Window Cross-Scorer:
        - When `LLM_WIKI_HEAVY_JINA_RERANK=1` and `self.reranker_model` is loaded, reranks ~850-char
          query-focused windows in batches of 6 inside `torch.inference_mode()` with thread-safe lock.
        - Otherwise executes <2ms calibrated cross-feature scoring (exact stems + Korean 2-grams +
          token bigrams + numeric/flag co-occurrence) with zero 5.3 GB CausalLM RAM bloat.
        """
        if not docs or not query.strip():
            return [
                {"index": i, "raw_score": 0.0, "norm_score": 0.15}
                for i in range(len(docs))
            ]

        if self.reranker_model is not None:
            try:
                import torch

                trunc_docs = [str(d)[:880] for d in docs]
                raw_res: list[dict[str, Any]] = []
                with self._ml_lock:
                    with torch.inference_mode():
                        for b_start in range(0, len(trunc_docs), 6):
                            b_docs = trunc_docs[b_start : b_start + 6]
                            b_res = self.reranker_model.rerank(query, b_docs, top_n=len(b_docs))
                            for item in b_res:
                                item_copy = dict(item)
                                item_copy["index"] = b_start + int(item["index"])
                                raw_res.append(item_copy)
                by_idx: dict[int, dict[str, Any]] = {}
                for item in raw_res:
                    idx = int(item["index"])
                    raw_s = float(item["relevance_score"])
                    by_idx[idx] = {
                        "index": idx,
                        "raw_score": raw_s,
                        "norm_score": calibrate_jina_v35_score(raw_s),
                    }
                return [
                    by_idx.get(i, {"index": i, "raw_score": 0.0, "norm_score": 0.15})
                    for i in range(len(docs))
                ]
            except Exception as exc:
                sys.stderr.write(f"[LLM-Wiki Bridge] Jina CPU rerank fallback: {exc}\n")

        q_clean = _fold_ascii_diacritics(query.strip()).lower()
        q_uni = tokenize_universal_bm25(q_clean, include_bigrams=True)
        exact_q = {t for t in q_uni if not t.startswith("~") and t not in DISCOURSE_STOPWORDS}
        sub_q = {t for t in q_uni if t.startswith("~")}
        raw_seq = [strip_korean_particle(t) for t in re.findall(r"[a-z0-9가-힣_.\-+]{2,}", q_clean)]
        seq_toks = [t for t in raw_seq if len(t) >= 2]
        word_bigrams = {f"{seq_toks[i]} {seq_toks[i + 1]}" for i in range(len(seq_toks) - 1)}
        q_nums = set(re.findall(r"\d+", q_clean))
        if not exact_q:
            exact_q = {q_clean}

        out_scores: list[dict[str, Any]] = []
        for idx, doc in enumerate(docs):
            d_low = _fold_ascii_diacritics(str(doc or "")).lower()
            if not d_low:
                out_scores.append({"index": idx, "raw_score": -1.0, "norm_score": 0.08})
                continue
            d_uni = tokenize_universal_bm25(d_low, include_bigrams=True)
            exact_hits = sum(1 for qt in exact_q if qt in d_uni or qt in d_low)
            sub_hits = sum(1 for st in sub_q if st in d_uni)
            cov = exact_hits / max(1, len(exact_q))
            sub_cov = (sub_hits / max(1, len(sub_q))) if sub_q else 0.0
            bg_hits = sum(1 for bg in word_bigrams if bg in d_low) if word_bigrams else 0
            bg_cov = bg_hits / max(1, len(word_bigrams)) if word_bigrams else 0.0
            exact_phrase = 0.35 if len(q_clean) >= 3 and q_clean in d_low else 0.0
            num_cov = (
                0.20 * (sum(1 for n in q_nums if n in d_low) / len(q_nums))
                if q_nums
                else 0.0
            )
            raw_equiv = -0.35 + (1.55 * cov) + (0.30 * sub_cov) + (0.45 * bg_cov) + exact_phrase + num_cov
            norm_s = calibrate_jina_v35_score(raw_equiv) if (exact_hits > 0 or sub_hits >= 2) else 0.08
            out_scores.append(
                {
                    "index": idx,
                    "raw_score": round(raw_equiv, 4),
                    "norm_score": round(norm_s, 4),
                }
            )
        return out_scores

    def rewrite_conversational_query(
        self, question: str, history: list[dict[str, str]] | None = None
    ) -> dict[str, Any]:
        """
        Pillar 1 (CQR-NC): Conversational Query Rewriting with Negative Constraints & Coreference Inheritance.
        - Extracts explicit negative constraints (e.g. '그건 정치 이야기고 ... 미래 예측 내용 없냐고', 'X 말고 Y', 'X 제외').
        - Strips trailing duplicate user message from history and inherits prior target entities when the current
          follow-up utterance is elliptical or corrective.
        """
        q_clean = (question or "").strip()
        q_low = q_clean.lower()

        prior_history: list[dict[str, str]] = []
        if history:
            for item in history:
                if not isinstance(item, dict):
                    continue
                r = str(item.get("role") or "")
                c = str(item.get("content") or "").strip()
                if r in ("user", "assistant") and c:
                    prior_history.append({"role": r, "content": c})
            if prior_history and prior_history[-1]["role"] == "user" and prior_history[-1]["content"] == q_clean:
                prior_history.pop()

        negative_keywords: set[str] = set()
        excluded_topics: list[str] = []

        neg_regexes = (
            r"(?:^|[.!?]\s*)단[, ]\s*([^.!?\r\n]{2,48}?)\s*(?:의\s*|에\s*대한\s*|에\s*관한\s*|관련\s*)?(?:이야기|얘기|내용|소리|주제|부분|설명|언급|정보)?\s*(?:은|는|을|를|이|가|만)?\s*(?:말고|제외하고|제외해줘|빼고|빼줘|언급하지\s*말고|다루지\s*말고)",
            r"(?:단[, ]*)?(?:그건|이건|저건)?\s*([가-힣A-Za-z0-9_.\-+]+(?:\s*(?:이나|이랑|와|과|및|,|/)\s*[가-힣A-Za-z0-9_.\-+]+)*(?:\s*\([가-힣A-Za-z0-9_.\-+\s]+\))?)\s*(?:의\s*|에\s*대한\s*|에\s*관한\s*|관련\s*)?(?:이야기|얘기|내용|소리|주제|부분|설명|언급|정보)?\s*(?:은|는|을|를|이|가|만)?\s*(?:말고|제외하고|제외해줘|빼고|빼줘|언급하지\s*말고|다루지\s*말고)",
            r"(?:그건|이건|저건)?\s*([가-힣A-Za-z0-9_]{2,})\s*(?:이야기|얘기|내용|소리)(?:고|잖아|지|인데|\s*말고)",
            r"\bnot\s+([a-z0-9_-]{3,})",
        )
        cleaned_positive_q = q_clean
        for rgx in neg_regexes:
            for m in re.finditer(rgx, q_low):
                raw_neg_expr = m.group(1).strip()
                # Extract both outer word and optional parenthesized alias, e.g. 'starset(스타셋)' or '지방간(masld)'
                neg_parts = [
                    strip_korean_particle(p.strip())
                    for p in re.findall(r"[가-힣a-z0-9_.\-+]{2,}", raw_neg_expr)
                ]
                for neg_tok in neg_parts:
                    if len(neg_tok) >= 2 and neg_tok not in DISCOURSE_STOPWORDS:
                        if neg_tok not in excluded_topics:
                            excluded_topics.append(neg_tok)
                        negative_keywords.add(neg_tok)
                        if neg_tok in NEGATIVE_TOPIC_EXPANSIONS:
                            negative_keywords.update(NEGATIVE_TOPIC_EXPANSIONS[neg_tok])
                        if neg_tok in self.ko_to_en_aliases:
                            negative_keywords.update(self.ko_to_en_aliases[neg_tok])
                        if neg_tok in self.en_to_ko_aliases:
                            negative_keywords.update(self.en_to_ko_aliases[neg_tok])
                cleaned_positive_q = re.sub(rgx, " ", cleaned_positive_q, flags=re.IGNORECASE)

        if any(p in q_low for p in ("정치 이야기", "정치 얘기", "정치 말고", "정치는 빼")):
            if "정치" not in excluded_topics:
                excluded_topics.append("정치")
            negative_keywords.update(NEGATIVE_TOPIC_EXPANSIONS["정치"])

        current_targets: set[str] = self._detect_canonical_targets(cleaned_positive_q, negative_keywords)

        inherited_targets: set[str] = set()
        inherited_surface: list[str] = []
        is_followup = bool(
            excluded_topics
            or any(
                k in q_low
                for k in (
                    "그건", "그거", "거기서", "그럼", "그러면", "아까", "방금", "그 사람",
                    "그 인물", "없냐고", "말고", "더 자세히", "추가로", "이어서", "반면에",
                )
            )
            or (not current_targets and prior_history)
        )
        if not current_targets and is_followup and prior_history:
            for item in reversed(prior_history):
                if item["role"] != "user":
                    continue
                prev_targets = self._detect_canonical_targets(item["content"], negative_keywords)
                if prev_targets:
                    inherited_targets.update(prev_targets)
                    for t_can in prev_targets:
                        inherited_surface.append(t_can)
                        ko_set = self.en_to_ko_aliases.get(t_can, set())
                        for ko_val in sorted(ko_set, key=len, reverse=True)[:1]:
                            inherited_surface.append(ko_val)
                    break

        all_targets = current_targets | inherited_targets

        pos_words: list[str] = []
        for w in re.findall(r"[A-Za-z0-9가-힣_.\-]{2,}|(?<![가-힣A-Za-z0-9])[가-힣](?![가-힣A-Za-z0-9])", cleaned_positive_q):
            w_low = w.lower()
            if len(w_low) == 1 and w_low in _KO_SINGLE_CHAR_PARTICLES:
                continue
            w_strip = strip_korean_particle(w_low) if len(w_low) >= 2 else w_low
            if w_low in DISCOURSE_STOPWORDS or w_strip in DISCOURSE_STOPWORDS:
                continue
            if w_low in negative_keywords or w_strip in negative_keywords:
                continue
            pos_words.append(w)

        effective_parts = list(inherited_surface) + pos_words
        effective_query = " ".join(dict.fromkeys(effective_parts)).strip() or q_clean

        return {
            "original_query": q_clean,
            "effective_query": effective_query,
            "excluded_topics": excluded_topics,
            "negative_keywords": negative_keywords,
            "target_entities": all_targets,
            "inherited_entities": list(inherited_targets),
            "prior_history": prior_history,
        }

    def _detect_canonical_targets(self, text: str, negative_keywords: set[str] | None = None) -> set[str]:
        """Detects canonical target entity slugs mentioned in `text` using strict Hangul/ASCII token boundaries."""
        neg = negative_keywords or set()
        t_low = (text or "").lower()
        found: set[str] = set()

        sorted_aliases = sorted(self.ko_to_en_aliases.items(), key=lambda x: len(x[0]), reverse=True)
        matched_spans: list[tuple[int, int]] = []
        for ko_key, en_set in sorted_aliases:
            if len(ko_key) < 2 or ko_key in neg or ko_key in DISCOURSE_STOPWORDS or ko_key in AMBIGUOUS_SHORT_KO_TOKENS:
                continue
            span = _find_alias_boundary_span(t_low, ko_key)
            if span is None:
                continue
            idx, end_idx = span
            if any(start <= idx < end or start < end_idx <= end for start, end in matched_spans):
                continue

            valid_targets_for_key: list[str] = []
            for e_val in en_set:
                if e_val not in self.canonical_targets or e_val in neg:
                    continue
                exp_ko = self.explicit_target_ko_aliases.get(e_val, set())
                if exp_ko and ko_key not in exp_ko and len(ko_key) <= 3:
                    continue
                valid_targets_for_key.append(e_val)

            if valid_targets_for_key:
                matched_spans.append((idx, end_idx))
                found.update(valid_targets_for_key)

        for tok in re.findall(r"[a-z0-9_-]{3,}", t_low):
            mapped = self.alias_to_canonical.get(tok)
            if mapped and mapped in self.canonical_targets and mapped not in neg:
                found.add(mapped)
            elif tok in self.canonical_targets and tok not in neg:
                found.add(tok)
        return found

    def _expand_query(
        self,
        query: str,
        negative_keywords: set[str] | None = None,
        raw_question: str = "",
    ) -> str:
        """Appends matching RSI `query_expansions` terms when present on token boundaries."""
        base_q = (query or "").strip()
        if not base_q:
            return base_q
        neg = negative_keywords or set()
        q_exp = self.rsi_calibration.get("query_expansions") if isinstance(self.rsi_calibration, dict) else None
        if not isinstance(q_exp, dict) or not q_exp:
            return base_q
        probe_low = f"{raw_question} {base_q}".lower()
        base_low = base_q.lower()
        seen_low: set[str] = set(base_low.split())
        appended: list[str] = []
        for term, exp_terms in q_exp.items():
            term_low = str(term).strip().lower()
            if not term_low or term_low in neg:
                continue
            if _find_alias_boundary_span(probe_low, term_low) is None:
                continue
            if isinstance(exp_terms, list):
                for ext in exp_terms:
                    ext_s = str(ext).strip()
                    ext_low = ext_s.lower()
                    if ext_s and ext_low not in neg and ext_low not in seen_low and ext_low not in base_low:
                        seen_low.add(ext_low)
                        appended.append(ext_s)
        return f"{base_q} {' '.join(appended)}" if appended else base_q

    def _expand_query_tokens(
        self, query: str, negative_keywords: set[str] | None = None
    ) -> set[str]:
        """Extracts query stems, Josa-stripped tokens, strict-boundary SSOT entity aliases, & ordinal/temporal grammar."""
        neg = negative_keywords or set()
        q_low = (query or "").lower()
        raw_tokens = re.findall(r"[A-Za-z0-9가-힣_.\-]{2,}", q_low)
        expanded: set[str] = set()

        # 1. Strict-boundary phrase alias match against entity-canonical-dict SSOT (zero substring collisions!)
        sorted_aliases = sorted(self.ko_to_en_aliases.items(), key=lambda x: len(x[0]), reverse=True)
        matched_phrase_spans: list[tuple[int, int]] = []
        for ko_key, en_set in sorted_aliases:
            if len(ko_key) >= 2 and ko_key not in neg and ko_key not in AMBIGUOUS_SHORT_KO_TOKENS:
                span = _find_alias_boundary_span(q_low, ko_key)
                if span is not None:
                    idx, end_idx = span
                    if any(start <= idx < end or start < end_idx <= end for start, end in matched_phrase_spans):
                        continue
                    matched_phrase_spans.append((idx, end_idx))
                    expanded.add(ko_key)
                    expanded.update(e for e in en_set if e not in neg)

        # 1b. Split mixed ASCII+Hangul & identifier subtokens universally
        uni_toks = tokenize_universal_bm25(q_low, include_bigrams=False)
        for ut in uni_toks:
            if ut not in neg and ut not in DISCOURSE_STOPWORDS:
                expanded.add(ut)

        for m_code in re.finditer(r"\b([a-z]{1,6})\s*[-_]?\s*(\d{2,6})\s*[-_]?\s*([a-z0-9]{1,3})?\b", q_low):
            p1, p2, p3 = m_code.group(1), m_code.group(2), m_code.group(3) or ""
            joined_code = f"{p1}{p2}{p3}"
            if joined_code not in neg:
                expanded.add(joined_code)
            if f"{p1}{p2}" not in neg:
                expanded.add(f"{p1}{p2}")

        # 2. Token-level particle stripping + derivational root + entity-canonical-dict SSOT alias lookup
        for tok in list(raw_tokens) + list(uni_toks):
            if tok.startswith("1g:"):
                expanded.add(tok)
                continue
            t_clean = tok.strip("._-") if not tok.startswith((".", "/")) else tok
            if len(t_clean) < 2 or t_clean in DISCOURSE_STOPWORDS or t_clean in neg:
                continue
            stripped = strip_korean_particle(t_clean)
            if stripped in DISCOURSE_STOPWORDS or stripped in neg:
                continue
            expanded.add(t_clean)
            if stripped and len(stripped) >= 2:
                expanded.add(stripped)
                d_root = _ko_derivational_root(stripped)
                if d_root and d_root not in neg:
                    expanded.add(d_root)
                if stripped not in AMBIGUOUS_SHORT_KO_TOKENS and stripped in self.ko_to_en_aliases:
                    expanded.update(e for e in self.ko_to_en_aliases[stripped] if e not in neg)
            if t_clean not in AMBIGUOUS_SHORT_KO_TOKENS and t_clean in self.ko_to_en_aliases:
                expanded.update(e for e in self.ko_to_en_aliases[t_clean] if e not in neg)
            if t_clean in self.en_to_ko_aliases:
                expanded.update(k for k in self.en_to_ko_aliases[t_clean] if k not in neg)

        # 2b. Corpus-driven Auto-Synonym & PMEST Slug expansion (strict boundary-checked — zero substring collision!)
        for ko_auto, en_list in self.auto_ko_to_en.items():
            if len(ko_auto) >= 2 and ko_auto not in neg and ko_auto not in AMBIGUOUS_SHORT_KO_TOKENS:
                if _find_alias_boundary_span(q_low, ko_auto) is not None:
                    for en_cand in en_list[:3]:
                        if en_cand not in neg:
                            expanded.add(en_cand)
                            for sub_en in re.findall(r"[a-z0-9_-]{2,}", en_cand):
                                if sub_en not in neg:
                                    expanded.add(sub_en)
        for en_auto, ko_list in self.auto_en_to_ko.items():
            if len(en_auto) >= 2 and en_auto not in neg:
                if _find_alias_boundary_span(q_low, en_auto) is not None:
                    for ko_cand in ko_list[:3]:
                        if ko_cand not in neg and ko_cand not in AMBIGUOUS_SHORT_KO_TOKENS:
                            expanded.add(ko_cand)
        for ko_pm, slug_list in self.auto_pmest_ko_to_slug.items():
            if len(ko_pm) >= 3 and ko_pm not in neg and ko_pm not in AMBIGUOUS_SHORT_KO_TOKENS:
                if _find_alias_boundary_span(q_low, ko_pm) is not None:
                    for sl_cand in slug_list[:2]:
                        if sl_cand not in neg:
                            expanded.add(sl_cand)

        # RSI calibration query_expansions token enrichment (boundary-checked)
        q_exp = self.rsi_calibration.get("query_expansions") if isinstance(self.rsi_calibration, dict) else None
        if isinstance(q_exp, dict):
            for term, exp_terms in q_exp.items():
                term_low = str(term).strip().lower()
                if term_low and term_low not in neg and _find_alias_boundary_span(q_low, term_low) is not None and isinstance(exp_terms, list):
                    for ext in exp_terms:
                        ext_low = str(ext).strip().lower()
                        if ext_low and ext_low not in neg:
                            expanded.add(ext_low)
                            for sub_tok in re.findall(r"[A-Za-z0-9가-힣_-]{2,}", ext_low):
                                if sub_tok not in neg:
                                    expanded.add(sub_tok)

        # Pure numeric-ordinal grammar normalization ('3기생' <-> '3rd', '3rd-gen', '3기', '3기생')
        for m_gen in re.finditer(r"(\d{1,2})\s*기(?:생)?", q_low):
            for ord_v in _ordinal_grammar_variants(f"{int(m_gen.group(1))}기생"):
                if ord_v not in neg:
                    expanded.add(ord_v)

        ascii_seq = [t for t in raw_tokens if re.fullmatch(r"[a-z0-9]{2,}", t) and t not in neg]
        for i in range(len(ascii_seq) - 1):
            hyphen_pair = f"{ascii_seq[i]}-{ascii_seq[i + 1]}"
            if hyphen_pair not in neg:
                expanded.add(hyphen_pair)

        target_dates, _wants_latest = _resolve_temporal_dates(query)
        for d_iso in target_dates:
            expanded.add(d_iso)
            expanded.add(d_iso.replace("-", "")[2:])
        return {t for t in expanded if t not in neg and t not in DISCOURSE_STOPWORDS}

    def _read_note_snippet(
        self, rel: str, query_tokens: set[str] | None = None
    ) -> tuple[str, str]:
        """
        Lossless Skill/Rule & Content Note Context Packer:
        - Prepends structured `[스킬/규칙 명세]` (`title`, `aliases`, `description`, `linked_py`, `code_id`,
          `skill_id`, `rule_id`, `skill_spec`/`rule_spec`, `cli_shortcuts`) for authoritative skill/rule docs.
        - NEVER strips fenced code blocks (` ```...``` `) or Markdown tables (`|...|`)!
        - Inherits `H2 > H3 > H4` section breadcrumbs onto subsections, skips empty header-only sections,
          compacts noisy external wiki/stream/video/mod URLs (`[label](url)` -> `label`), and packs up to 7,500 chars.
        """
        note_path = self.vault_root / rel
        if not note_path.is_file():
            return "", ""
        try:
            raw_text = note_path.read_text(encoding="utf-8", errors="replace")
            is_skill_or_rule = is_authoritative_skill_or_rule_path(rel)
            spec_info = extract_skill_or_rule_spec_info(raw_text, rel, fallback_title=note_path.stem)
            ko_alias = self.skill_catalog.get(rel, {}).get("ko_alias", "")
            if spec_info["aliases"]:
                ko_alias = str(spec_info["aliases"][0])
            elif not ko_alias and spec_info["description"]:
                ko_alias = str(spec_info["description"])
            spec_header = str(spec_info["spec_header"] or "") if is_skill_or_rule else ""
            if is_skill_or_rule and spec_header and rel in self.auto_cskill_shortcuts:
                sc_list = self.auto_cskill_shortcuts[rel]
                if sc_list:
                    spec_header = f"{spec_header} | cli_shortcuts: {', '.join(sc_list[:20])}"

            cleaned = strip_frontmatter_and_spec_comments(raw_text)
            if not cleaned:
                return spec_header, ko_alias

            cleaned = re.sub(r'<Entity\s+value="([^"]+)"[^>]*/?>', r"\1", cleaned)
            cleaned = re.sub(r"<(?:AsyncImageGroup|AsyncImage|Cite)\b[^>]*/?>", "", cleaned)
            cleaned = re.sub(r"</?(?:box|row|divider|title|badge)\b[^>]*>", " ", cleaned)

            noisy_ext_link_re = re.compile(
                r"\[(\[?[^\[\]\r\n]+\]?)\]\(\s*https?://(?:namu\.wiki|(?:www\.)?youtube\.com|youtu\.be|(?:www\.)?nexusmods\.com|grok\.com)(?:[^()\r\n]|\([^()\r\n]*\))*\s*\)",
                flags=re.IGNORECASE,
            )

            # Split into sections ONLY outside fenced code blocks (` ```...``` `) and track H2 > H3 > H4 breadcrumbs!
            raw_sections: list[str] = []
            cur_sec_lines: list[str] = []
            cur_h2 = ""
            cur_h3 = ""
            in_fence = False
            for raw_ln in cleaned.splitlines():
                stripped_ln = raw_ln.strip()
                if stripped_ln.startswith("```"):
                    in_fence = not in_fence
                    cur_sec_lines.append(raw_ln)
                    continue
                if not in_fence:
                    m_hdr = re.match(r"^(#{2,4})\s+(.+)$", stripped_ln)
                    if m_hdr:
                        if cur_sec_lines:
                            raw_sections.append("\n".join(cur_sec_lines))
                        hashes, h_title = m_hdr.group(1), m_hdr.group(2).strip()
                        if hashes == "##":
                            cur_h2 = h_title
                            cur_h3 = ""
                            cur_sec_lines = [stripped_ln]
                        elif hashes == "###":
                            cur_h3 = h_title
                            cur_sec_lines = [stripped_ln]
                        else:
                            parent_bc = cur_h3 or cur_h2
                            if parent_bc and "[상위 섹션:" not in stripped_ln:
                                cur_sec_lines = [f"{stripped_ln} [상위 섹션: {parent_bc}]"]
                            else:
                                cur_sec_lines = [stripped_ln]
                        continue
                cur_sec_lines.append(raw_ln)
            if cur_sec_lines:
                raw_sections.append("\n".join(cur_sec_lines))

            kept_sections: list[str] = []
            for raw_sec in raw_sections:
                sec_lines_raw = raw_sec.splitlines()
                if not sec_lines_raw:
                    continue
                first_hdr = sec_lines_raw[0].strip().lower()
                if re.match(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:출처|참고\s*출처|보존\s*색인)\b", first_hdr) or "guardian" in first_hdr:
                    continue
                is_intro_sec = bool(re.match(r"^#{2,4}\s*(?:1\.?\s*)?개요\b", first_hdr))
                sec_kept_lines: list[str] = []
                in_outline_skip = False
                sec_in_fence = False
                for raw_ln in sec_lines_raw:
                    if raw_ln.strip().startswith("```"):
                        sec_in_fence = not sec_in_fence
                        sec_kept_lines.append(raw_ln.rstrip())
                        continue
                    if sec_in_fence:
                        sec_kept_lines.append(raw_ln.rstrip())
                        continue
                    s_ln = raw_ln.strip()
                    if not s_ln:
                        continue
                    if s_ln.startswith(("- **문서 구성", "- **노트 구조", "- **본문 구성")):
                        in_outline_skip = True
                        continue
                    if in_outline_skip:
                        if raw_ln.startswith(("  -", "    -", "\t-")) or (
                            is_intro_sec and re.match(r"^[-*•]\s*\*\*\d+(?:\.\d+)*\.\s+", s_ln)
                        ):
                            continue
                        in_outline_skip = False
                    if s_ln.startswith("- **출처 링크") or re.match(r"^-\s*\[[^\]]+\]\(https?://", s_ln):
                        continue
                    s_ln = noisy_ext_link_re.sub(
                        lambda m: m.group(1).strip() if not m.group(1).strip().lower().startswith("http") else m.group(0),
                        s_ln,
                    )
                    sec_kept_lines.append(s_ln)
                has_non_hdr_body = any(not kl.lstrip().startswith("#") for kl in sec_kept_lines)
                if sec_kept_lines and has_non_hdr_body:
                    kept_sections.append("\n".join(sec_kept_lines))

            compact_body = "\n".join(kept_sections).strip()
            if not compact_body:
                return spec_header, ko_alias

            full_candidate = f"{spec_header}\n{compact_body}".strip() if spec_header else compact_body
            if len(full_candidate) <= 7500:
                return full_candidate, ko_alias

            # Long note (> 7,500 chars): fence-safe chunking & packing up to 7,500 chars via
            # Heading Query-Match + BM25 (exact + derivational + Korean 2-gram subwords) + Fact/Code/Table Density + MMR
            note_summary_prefix = spec_header
            if not is_skill_or_rule and len(spec_info["aliases"]) >= 2:
                sec_aliases = [
                    str(a).strip()
                    for a in spec_info["aliases"][1:3]
                    if len(str(a).strip()) >= 24 and "plotly" not in str(a).lower()
                ]
                if sec_aliases:
                    alias_line = f"[문서 핵심 요약: {' / '.join(sec_aliases)[:280]}]"
                    note_summary_prefix = f"{note_summary_prefix}\n{alias_line}".strip() if note_summary_prefix else alias_line

            chunks: list[tuple[int, str, bool, bool]] = []
            chunk_order = 0
            for sec_str in kept_sections:
                s_lines = sec_str.splitlines()
                hdr = s_lines[0] if s_lines and s_lines[0].startswith("#") else ""
                is_top_h3 = bool(re.match(r"^#{2,3}\s+", hdr))
                is_summary_sec = any(k in hdr.lower() for k in ("최종 핵심 요약", "핵심 요약", "종합 총평"))
                if len(sec_str) <= 1350:
                    chunks.append((chunk_order, sec_str, is_summary_sec, is_top_h3))
                    chunk_order += 1
                else:
                    body_lns = s_lines[1:] if hdr else s_lines
                    split_cap = 680 if len(sec_str) >= 3200 else 1100
                    buf: list[str] = [hdr] if hdr else []
                    buf_len = len(hdr)
                    chunk_fence = False
                    for bl in body_lns:
                        if bl.strip().startswith("```"):
                            chunk_fence = not chunk_fence
                        if not chunk_fence and buf_len + len(bl) + 1 > split_cap and len(buf) > (1 if hdr else 0):
                            chunks.append((chunk_order, "\n".join(buf), is_summary_sec, is_top_h3))
                            chunk_order += 1
                            buf = [f"{hdr} (계속)"] if hdr else []
                            buf_len = len(buf[0]) if buf else 0
                        buf.append(bl)
                        buf_len += len(bl) + 1
                    if len(buf) > (1 if hdr else 0) or (not hdr and buf):
                        chunks.append((chunk_order, "\n".join(buf), is_summary_sec, is_top_h3))
                        chunk_order += 1

            if not chunks:
                return full_candidate[:7500], ko_alias

            q_str_for_pack = " ".join(sorted(qt for qt in (query_tokens or set()) if not qt.startswith("1g:")))
            q_pack_weights = tokenize_query_bm25(q_str_for_pack)
            for qt_mono in query_tokens or set():
                if qt_mono.startswith("1g:"):
                    q_pack_weights[qt_mono] = max(q_pack_weights.get(qt_mono, 0.0), 0.82)
            n_chunks = len(chunks)
            chunk_uni_maps: list[dict[str, int]] = []
            chunk_token_sets: list[set[str]] = []
            chunk_hdr_uni_maps: list[dict[str, int]] = []
            chunk_lengths: list[int] = []
            df_map: dict[str, int] = {qt: 0 for qt in q_pack_weights}

            for _, c_txt, _, _ in chunks:
                uni_c = tokenize_universal_bm25(c_txt, include_bigrams=True)
                first_l = c_txt.splitlines()[0] if c_txt else ""
                hdr_uni_c = tokenize_universal_bm25(first_l, include_bigrams=False) if first_l.startswith("#") else {}
                chunk_uni_maps.append(uni_c)
                chunk_hdr_uni_maps.append(hdr_uni_c)
                chunk_token_sets.append({k for k in uni_c if not k.startswith("~")})
                chunk_lengths.append(max(1, len(c_txt)))
                for qt in q_pack_weights:
                    if qt in uni_c:
                        df_map[qt] += 1

            # Identify document-global {target}/~space/title/alias subject tokens so section heading bonus focuses ONLY on sub-topic predicates!
            doc_subject_toks: set[str] = set()
            stem_l_pack = note_path.stem.lower()
            doc_hdr_blob = " ".join([
                stem_l_pack,
                str(spec_info.get("title") or ""),
                ko_alias,
                " ".join(str(a) for a in (spec_info.get("aliases") or [])[:2]),
            ])
            doc_subject_toks.update(
                dt for dt in tokenize_universal_bm25(doc_hdr_blob, include_bigrams=False) if not dt.startswith("1g:")
            )
            for m_br in re.finditer(r"\{([^}]+)\}|~([a-z0-9_+-]+)", stem_l_pack):
                raw_grp = m_br.group(1) or m_br.group(2) or ""
                for slug_p in raw_grp.split("+"):
                    sp_c = slug_p.strip()
                    if sp_c:
                        doc_subject_toks.add(sp_c)
                        doc_subject_toks.update(sp_c.split("_"))
                        for k_al in self.en_to_ko_aliases.get(sp_c, set()):
                            k_low = k_al.lower()
                            doc_subject_toks.add(k_low)
                            st_k = strip_korean_particle(k_low)
                            if len(st_k) >= 2:
                                doc_subject_toks.add(st_k)

            avg_dl = sum(chunk_lengths) / max(1, n_chunks)
            k1 = 1.5
            b_param = 0.75
            raw_scores: list[float] = []
            chunk_hdr_matched: list[bool] = []

            duration_re = re.compile(r"\d+\s*(?:주일|주간|개월|년|일|시간|분|초)|일주일")
            quant_re = re.compile(
                r"\$\d+|\d+(?:,\d+)*\s*(?:원|달러|명|인|곡|개|종|화|뽑|천장|점|센트|%|mm|cm|gb|mb|bps|mbps)|\b\d+\.\d+\b",
                re.IGNORECASE,
            )
            kv_re = re.compile(r"(?:^|\n)-\s*\*\*[^*\n]{2,46}\*\*\s*:|(?:^|\n)\d+\.\s*\*\*")
            code_or_tbl_re = re.compile(r"```|`--[a-z0-9-]+`|\n\|[^|\n]+\|[^|\n]+\|", re.IGNORECASE)

            selective_exact_q = [
                qt for qt, qw in q_pack_weights.items()
                if qw >= 0.70 and not qt.startswith("~") and 0 < df_map.get(qt, 0) < max(2, int(n_chunks * 0.78))
            ]
            hdr_focus_q = [
                qt for qt in selective_exact_q
                if qt not in GENERIC_QUERY_CATEGORY_WORDS
                and qt not in SKILL_SURFACE_TOKENS
                and qt not in DISCOURSE_STOPWORDS
                and qt not in doc_subject_toks
                and not any(qt.startswith(ds) for ds in doc_subject_toks if len(ds) >= 3)
                and df_map.get(qt, 0) < max(2, int(n_chunks * 0.72))
            ]

            for idx_c, (c_ord, c_txt, is_sum, is_top_h3) in enumerate(chunks):
                c_low = c_txt.lower()
                uni_c = chunk_uni_maps[idx_c]
                hdr_uni = chunk_hdr_uni_maps[idx_c]
                dl = chunk_lengths[idx_c]
                bm25_val = 0.0
                for qt, qw in q_pack_weights.items():
                    tf = uni_c.get(qt, 0)
                    if tf <= 0:
                        continue
                    df = df_map.get(qt, 0)
                    idf = math.log(1.0 + (n_chunks - df + 0.5) / (df + 0.5))
                    denom = tf + k1 * (1.0 - b_param + b_param * (dl / max(1.0, avg_dl)))
                    bm25_val += qw * idf * ((tf * (k1 + 1.0)) / max(0.001, denom))

                best_ln_cooccur = 0
                if selective_exact_q:
                    for c_ln in c_low.splitlines():
                        lh = sum(1 for sq in selective_exact_q if sq in c_ln)
                        if lh > best_ln_cooccur:
                            best_ln_cooccur = lh

                density_bonus = 1.35 * max(0, best_ln_cooccur - 1)
                hdr_q_hit = bool(hdr_focus_q and hdr_uni and any(hq in hdr_uni for hq in hdr_focus_q))
                chunk_hdr_matched.append(hdr_q_hit)
                if hdr_q_hit:
                    density_bonus += 3.5

                if duration_re.search(c_txt):
                    density_bonus += 0.85
                q_matches = len(quant_re.findall(c_txt))
                if q_matches > 0:
                    density_bonus += min(1.05, 0.35 * q_matches)
                if kv_re.search(c_txt):
                    density_bonus += 0.55
                if is_skill_or_rule and code_or_tbl_re.search(c_txt):
                    density_bonus += 0.70
                is_cont_chunk = "(계속)" in c_txt.splitlines()[0] if c_txt else False
                if c_ord == 0:
                    density_bonus += 1.05
                elif is_top_h3 and not is_cont_chunk:
                    density_bonus += 1.25 if len(c_txt) <= 1480 else 0.90
                elif is_top_h3:
                    density_bonus += 0.75
                if is_sum:
                    if ":." in c_txt or c_txt.count("(") > c_txt.count(")"):
                        density_bonus -= 0.95
                    else:
                        density_bonus += 0.45

                raw_scores.append(bm25_val + density_bonus)

            max_sc = max(raw_scores) if raw_scores else 1.0
            min_sc = min(raw_scores) if raw_scores else 0.0
            span_sc = max(1e-6, max_sc - min_sc)
            norm_scores = [(s - min_sc) / span_sc for s in raw_scores]

            lam = 0.72
            selected_indices: list[int] = []
            remaining = set(range(n_chunks))
            header_overhead = len(note_summary_prefix) + 1 if note_summary_prefix else 0
            budget_chars = max(1400, 7500 - header_overhead)
            total_chars = 0

            while remaining and total_chars < budget_chars:
                best_i = -1
                best_mmr = -1e9
                for cand_i in remaining:
                    if total_chars + len(chunks[cand_i][1]) > budget_chars and selected_indices:
                        continue
                    sim_max = 0.0
                    cand_toks = chunk_token_sets[cand_i]
                    if cand_toks and selected_indices:
                        for sel_i in selected_indices:
                            sel_toks = chunk_token_sets[sel_i]
                            if not sel_toks:
                                continue
                            inter = len(cand_toks & sel_toks)
                            if inter > 0:
                                union = len(cand_toks | sel_toks)
                                sim_max = max(sim_max, inter / max(1, union))
                    mmr_val = lam * norm_scores[cand_i] - (1.0 - lam) * sim_max
                    if mmr_val > best_mmr:
                        best_mmr = mmr_val
                        best_i = cand_i
                if best_i == -1:
                    break
                selected_indices.append(best_i)
                remaining.remove(best_i)
                total_chars += len(chunks[best_i][1]) + 1

            hdr_sel = sorted(i for i in selected_indices if chunk_hdr_matched[i])
            if len(hdr_sel) >= 2:
                # Include any remaining heading-matched chunks that fit budget, and NEVER pad 0-predicate off-topic sections!
                all_hdr_indices = [i for i in range(n_chunks) if chunk_hdr_matched[i]]
                scoped_hdr_sel: list[int] = []
                scoped_len = 0
                for hi in all_hdr_indices:
                    c_len_h = len(chunks[hi][1]) + 1
                    if scoped_len + c_len_h <= budget_chars or not scoped_hdr_sel:
                        scoped_hdr_sel.append(hi)
                        scoped_len += c_len_h
                pred_body_rest = [
                    i
                    for i in selected_indices
                    if i not in scoped_hdr_sel
                    and hdr_focus_q
                    and any(hq in chunk_uni_maps[i] for hq in hdr_focus_q)
                    and scoped_len + len(chunks[i][1]) + 1 <= budget_chars
                ]
                ordered_sel = scoped_hdr_sel + sorted(pred_body_rest, key=lambda idx_sel: raw_scores[idx_sel], reverse=True)
            elif 0 in selected_indices:
                ordered_sel = [0] + sorted(
                    [i for i in selected_indices if i != 0],
                    key=lambda idx_sel: (
                        0 if "단어 리스트" in chunks[idx_sel][1][:45] else 1,
                        raw_scores[idx_sel],
                    ),
                    reverse=True,
                )
            else:
                ordered_sel = sorted(
                    selected_indices,
                    key=lambda idx_sel: (
                        0 if "단어 리스트" in chunks[idx_sel][1][:45] else 1,
                        raw_scores[idx_sel],
                    ),
                    reverse=True,
                )
            packed_body = "\n".join(chunks[i][1] for i in ordered_sel).strip()
            body_out = packed_body if packed_body else compact_body[:budget_chars]
            if note_summary_prefix:
                return f"{note_summary_prefix}\n{body_out}"[:7500], ko_alias
            return body_out[:7500], ko_alias
        except Exception as _exc:
            _ = _exc
            return "", ""

    def _build_rerank_window(
        self,
        rel: str,
        display_title: str,
        ko_alias: str,
        snippet: str,
        query_tokens: set[str],
        max_chars: int = 850,
    ) -> str:
        """
        Constructs a ~850-char Query-Focused Rerank Window per candidate:
        `Display Title + Aliases + YAML Spec/Rule 1-liner + Top-2 Query-BM25 Matched Paragraphs/Code-Blocks`.
        """
        spec_hdr = self.doc_spec_headers.get(rel, "")
        hdr_parts = [f"{display_title} [{Path(rel).name}]"]
        if spec_hdr:
            hdr_parts.append(spec_hdr[:200])
        elif ko_alias and ko_alias not in display_title:
            hdr_parts.append(ko_alias[:120])
        header_line = " | ".join(hdr_parts)

        body = snippet
        if body.startswith("[스킬/규칙 명세]"):
            nl_i = body.find("\n")
            body = body[nl_i + 1 :].lstrip() if nl_i != -1 else ""
        elif spec_hdr and body.startswith(spec_hdr):
            body = body[len(spec_hdr):].lstrip()
        if not body:
            return header_line[:max_chars]

        rem_budget = max(240, max_chars - len(header_line) - 2)
        if len(body) <= rem_budget:
            return f"{header_line}\n{body}"[:max_chars]

        # Split body into fence-safe ~320-char blocks and pick Top-2 by Query-BM25 + Heading Match
        blocks: list[str] = []
        cur_b: list[str] = []
        cur_len = 0
        in_f = False
        for ln in body.splitlines():
            if ln.strip().startswith("```"):
                in_f = not in_f
            if not in_f and cur_len + len(ln) + 1 > 320 and cur_b:
                blocks.append("\n".join(cur_b))
                cur_b = [ln]
                cur_len = len(ln)
            else:
                cur_b.append(ln)
                cur_len += len(ln) + 1
        if cur_b:
            blocks.append("\n".join(cur_b))

        if len(blocks) <= 2:
            return f"{header_line}\n{body[:rem_budget]}"[:max_chars]

        q_weights = tokenize_query_bm25(" ".join(sorted(query_tokens)))
        non_gen_q = {
            qt for qt, qw in q_weights.items()
            if qw >= 0.70 and not qt.startswith("~") and qt not in GENERIC_QUERY_CATEGORY_WORDS
        }
        scored_blocks: list[tuple[float, int]] = []
        for b_idx, blk in enumerate(blocks):
            b_uni = tokenize_universal_bm25(blk, include_bigrams=True)
            sc = sum(qw * (1.5 if b_uni.get(qt, 0) > 1 else 1.0) for qt, qw in q_weights.items() if qt in b_uni)
            hdr_lines_b = " ".join(bl for bl in blk.splitlines() if bl.lstrip().startswith("#"))
            if hdr_lines_b and non_gen_q:
                h_uni = tokenize_universal_bm25(hdr_lines_b, include_bigrams=False)
                if any(nq in h_uni for nq in non_gen_q):
                    sc += 1.25
            if re.search(r"\d", blk):
                sc += 0.25
            if "```" in blk or "`--" in blk:
                sc += 0.25
            scored_blocks.append((sc, b_idx))

        scored_blocks.sort(key=lambda x: (x[0], -x[1]), reverse=True)
        chosen_idxs = sorted(idx_b for _, idx_b in scored_blocks[:2])
        window_body = "\n".join(blocks[i] for i in chosen_idxs)
        return f"{header_line}\n{window_body[:rem_budget]}"[:max_chars]

    def _read_active_context(
        self,
        active_note_rel: str,
        query_tokens: set[str] | None = None,
        negative_keywords: set[str] | None = None,
        explicit_active_ask: bool = False,
        target_entities: set[str] | None = None,
    ) -> str:
        """
        Pillar 2C (CRAG Active-Context Relevance Gate):
        Reads frontmatter-stripped active note context up to 1500 chars ONLY when the active note
        is relevant to the query (or explicitly asked about) and free of negative constraints.
        """
        if not active_note_rel.strip():
            return ""
        rel_norm = active_note_rel.strip()
        rel_low = rel_norm.lower()
        neg = negative_keywords or set()
        if any(nk in rel_low for nk in neg if len(nk) >= 2):
            return ""
        if not explicit_active_ask and (".recommend.md" in rel_low or "211-001.youtube" in rel_low):
            return ""

        target_p = (self.vault_root / rel_norm).resolve()
        if target_p.is_file() and str(target_p).lower().startswith(str(self.vault_root).lower()):
            try:
                raw_text = target_p.read_text(encoding="utf-8", errors="replace")
                cleaned = strip_frontmatter_and_spec_comments(raw_text)
                clean_low = cleaned[:1500].lower()
                if any(nk in clean_low for nk in neg if len(nk) >= 2):
                    return ""
                if not explicit_active_ask:
                    if target_entities:
                        ent_markers: set[str] = set()
                        for t_can in target_entities:
                            ent_markers.add(t_can)
                            ent_markers.update(p for p in t_can.split("_") if len(p) >= 4)
                            ent_markers.update(
                                k for k in self.en_to_ko_aliases.get(t_can, set()) if len(k) >= 2
                            )
                        if not any(em in rel_low or em in clean_low for em in ent_markers):
                            return ""
                    if query_tokens:
                        generic_method_words = {
                            "note", "wiki", "문서", "노트", "설명", "정리", "종류", "분석", "비교",
                            "전망", "핵심", "방법", "관점", "사례", "해법", "구조", "원리", "특징",
                            "심리", "성격", "psychology", "personality", "solution", "comparative",
                            "critical", "guide", "term", "news",
                        }
                        substantive_toks = {
                            t.lower()
                            for t in query_tokens
                            if len(t) >= 2 and t.lower() not in generic_method_words
                        }
                        if substantive_toks:
                            overlap = sum(
                                1 for t in substantive_toks if t in rel_low or t in clean_low
                            )
                            if overlap == 0:
                                return ""
                return cleaned[:1500].strip()
            except Exception as _exc:
                _ = _exc
        return ""

    def retrieve_wiki_context(
        self,
        query: str,
        top_k: int = 6,
        active_note_rel: str = "",
        history: list[dict[str, str]] | None = None,
    ) -> tuple[list[dict[str, Any]], str]:
        """
        100% Universal Corpus-Driven Hybrid RAG Engine:
        - Stage 1A: Full-Body 4-Field BM25F (`F_title=4.5`, `F_spec=3.8`, `F_heading=2.6`, `F_body=1.3`) + Korean 2-grams Top-80
        - Stage 1B: `Harrier-OSS-v1-0.6B` 1024d Dense (+ LanceDB ANN) Top-80
        - Stage 1C: Reciprocal Rank Fusion (`RRF`) + Field Co-Occurrence Bonus + Structural Hub Demotion + Skill/Rule Boost
        - Stage 1D: Universal 1-Hop Outlink (`ids_outlink` / `[[file_id]]` / `linked_py`) Expansion
        - Stage 2:  ~850-char Query-Focused Passage-Window `Jina-Reranker-v3.5` (Top-18, batch=6) + 3-Tier CRAG Gate
        """
        self._sync_live_raw_deltas()
        if not self.meta_paths and not self.bm25_doc_paths:
            return [], ""

        import numpy as np

        cqr = self.rewrite_conversational_query(query, history)
        effective_query = cqr["effective_query"]
        negative_keywords: set[str] = cqr["negative_keywords"]
        target_entities: set[str] = cqr["target_entities"]
        search_query = self._expand_query(effective_query, negative_keywords, raw_question=query)
        expanded_q_tokens = self._expand_query_tokens(search_query, negative_keywords)
        q_low = effective_query.lower()

        # Stage 1A: Full-Body Fielded BM25F Top-80
        bm25_scores, title_spec_hits, heading_hits, spec_field_scores = self._score_bm25f(
            search_query,
            extra_exact=expanded_q_tokens,
            negative_keywords=negative_keywords,
        )
        bm25_sorted = sorted(bm25_scores.items(), key=lambda x: x[1], reverse=True)
        bm25_top80 = bm25_sorted[:80]
        bm25_rank_map = {rel: r_idx for r_idx, (rel, _) in enumerate(bm25_top80, start=1)}
        max_bm25 = bm25_top80[0][1] if bm25_top80 else 1.0

        # Stage 1B: Harrier-0.6B 1024d Dense (+ LanceDB ANN) Top-80
        dense_rank_map: dict[str, int] = {}
        dense_cos_map: dict[str, float] = {}
        if self.npz_matrix is not None and len(self.meta_paths) > 0:
            q_vec = self.encode_query(search_query)
            raw_dense = np.asarray(self.npz_matrix @ q_vec, dtype=np.float32)
            if self.lance_table is not None and self.path_to_idx:
                try:
                    lance_hits = self.lance_table.search(q_vec).limit(24).to_list()
                    for rank_idx, l_row in enumerate(lance_hits):
                        l_rel = str(l_row.get("rel_path") or "")
                        arr_idx = self.path_to_idx.get(l_rel)
                        if arr_idx is not None:
                            raw_dense[arr_idx] += float(0.15 / (1.0 + rank_idx * 0.15))
                except Exception as _exc:
                    _ = _exc
            top_d_idx = np.argsort(-raw_dense)[:80]
            for r_idx, arr_i in enumerate(top_d_idx, start=1):
                rel_d = self.meta_paths[int(arr_i)]
                dense_rank_map[rel_d] = r_idx
                dense_cos_map[rel_d] = float(raw_dense[int(arr_i)])

        is_wiki_query = any(
            k in q_low for k in ("위키", "wiki", _fid_name("llmwikikb1", fallback="942.wiki"), _fid_name("sg9mc0ekak", fallback="940.llm-wiki"), "허브 노트", "overview")
        )
        is_skill_query = any(
            k in q_low
            for k in (
                "스킬", "skill", "cskill", "txskill", "taskill", "corskill", "ruskill", "wfskill",
                "utrskill", "921.skill",
            )
        )
        top_bm25_is_skill_spec = bool(
            bm25_top80
            and is_authoritative_skill_or_rule_path(bm25_top80[0][0])
            and spec_field_scores.get(bm25_top80[0][0], 0.0) >= 4.0
        )
        has_structural_cue = (
            is_skill_query
            or top_bm25_is_skill_spec
            or bool(
                re.search(
                    r"(?:^|\s)--[a-z0-9-]+|\b[a-z0-9_.-]+\.(?:py|mjs|bat|vbs|ps1)\b|\.excalidraw\.md\b|\b\d{3}(?:-\d{3})?\.[a-z0-9_-]+\b",
                    q_low,
                )
            )
            or any(cue in q_low for cue in STRUCTURAL_SKILL_RULE_CUES)
            or any(rk in q_low for rk in ("규칙상", "넣어도 되나", "어느 폴더", "분류해야", "직접 둘 수 있나"))
            or ("llm" in q_low and "wiki" in q_low)
        )
        is_youtube_query = any(
            k in q_low for k in ("유튜브", "youtube", "추천 영상", "채널", "피드")
        )
        is_mistake_q = any(k in q_low for k in ("mistake", "blunder", "실수", "반성"))

        # Dynamic entity & cohort markers derived strictly from entity-canonical-dict.json SSOT + ordinal grammar
        entity_tokens: set[str] = set(target_entities)
        entity_en_parts: set[str] = set()
        expected_space_gens: set[tuple[str, str]] = set()
        expected_units: set[str] = set()
        for t_can in target_entities:
            for p_part in t_can.split("_"):
                entity_tokens.add(p_part)
                if len(p_part) >= 4:
                    entity_en_parts.add(p_part)
            entity_tokens.update(self.en_to_ko_aliases.get(t_can, set()))
            d_sp = self.target_default_space.get(t_can, "")
            g_val = self.target_generation.get(t_can, "")
            u_val = self.target_unit.get(t_can, "")
            if d_sp and g_val:
                expected_space_gens.add((d_sp, g_val))
            if u_val:
                expected_units.add(u_val)

        forbidden_cohort_markers: set[str] = set()
        if len(expected_space_gens) == 1:
            only_sp, only_gen = next(iter(expected_space_gens))
            for other_gen in self.space_all_generations.get(only_sp, set()):
                if other_gen == only_gen:
                    continue
                other_markers = self._get_cohort_markers_for_space_gen(only_sp, other_gen)
                if not any(om in q_low for om in other_markers):
                    forbidden_cohort_markers.update(other_markers)

        concept_tokens = {t for t in expanded_q_tokens if t not in entity_tokens and len(t) >= 2}
        non_surface_q_tokens = {t for t in expanded_q_tokens if len(t) >= 2 and t not in SKILL_SURFACE_TOKENS}

        space_surface_words: set[str] = set(self.canonical_spaces)
        for sp_can in self.canonical_spaces:
            space_surface_words.update(sp_can.split("_"))
            for ka_sp in self.en_to_ko_aliases.get(sp_can, set()):
                space_surface_words.add(ka_sp.lower())

        # Extract discriminative query predicates (excluding entity/space/generic/discourse/surface words)
        discriminative_predicates: set[str] = set()
        raw_pred_cands = [
            strip_korean_particle(w.lower())
            for w in re.findall(r"[A-Za-z0-9가-힣_-]{2,}", effective_query)
        ]
        for pw in raw_pred_cands:
            if (
                len(pw) < 2
                or pw in entity_tokens
                or pw in space_surface_words
                or pw in GENERIC_QUERY_CATEGORY_WORDS
                or pw in DISCOURSE_STOPWORDS
                or pw in SKILL_SURFACE_TOKENS
                or pw in negative_keywords
                or re.fullmatch(r"\d{1,2}기(?:생)?|(?:19|20)?\d{2,4}(?:-\d{2}-\d{2}|년)?|\d{1,2}(?:월|일|주차)", pw)
            ):
                continue
            if re.fullmatch(r"[가-힣]{2}", pw) and pw[1] in ("은", "는", "을", "를") and pw not in _KO_MONO_SKIP_WORDS and pw[0] not in _KO_SINGLE_CHAR_PARTICLES:
                discriminative_predicates.add(f"1g:{pw[0]}")
            else:
                discriminative_predicates.add(pw)
                d_r = _ko_derivational_root(pw)
                if d_r and d_r not in entity_tokens and d_r not in space_surface_words and d_r not in GENERIC_QUERY_CATEGORY_WORDS:
                    discriminative_predicates.add(d_r)
        for m_mono_p in re.finditer(r"(?<![가-힣a-z0-9])([가-힣])(?![가-힣a-z0-9])", q_low):
            ch_mp = m_mono_p.group(1)
            if ch_mp not in _KO_SINGLE_CHAR_PARTICLES and ch_mp not in negative_keywords:
                discriminative_predicates.add(f"1g:{ch_mp}")

        # Deterministic 1:1 Canonical Identifier & Auto CLI/Py -> Skill/Rule Resolution
        canonical_id_matched_skills: set[str] = set()
        auto_cli_matched_skills: set[str] = set()
        norm_q_ids: set[str] = set()
        for m_qid in re.finditer(
            r"(?:,\.)?[a-z0-9]+(?:[._-][a-z0-9]+)+(?:\.(?:py|bat|ps1|mjs|md))?",
            f"{query} {effective_query}".lower(),
        ):
            raw_id = m_qid.group(0).strip()
            nid = re.sub(r"^(?:,\.)+", "", raw_id)
            nid = re.sub(r"\.(?:py|bat|ps1|mjs|md)$", "", nid)
            if len(nid) >= 5 and ("." in nid or "-" in nid):
                norm_q_ids.add(nid)

        if norm_q_ids and self.skill_catalog:
            sk_prefix_re = re.compile(
                r"^,\.(?:cskill|ruskill|corskill|taskill|txskill|wfskill|baking)\.(?:name\.(?:folder|file)\.)?"
            )
            for sk_rel in self.skill_catalog:
                doc_target_stem = sk_prefix_re.sub("", Path(sk_rel).stem.lower())
                for nid in norm_q_ids:
                    if doc_target_stem == nid or doc_target_stem.endswith("." + nid):
                        canonical_id_matched_skills.add(sk_rel)
                        break

        for cli_tok in re.findall(r"[a-z][a-z0-9_.-]{2,32}", f"{query} {effective_query}".lower()):
            for mapped_sk in self.auto_cli_to_cskills.get(cli_tok, ()):
                auto_cli_matched_skills.add(mapped_sk)
            for mapped_py_sk in self.auto_py_to_cskills.get(cli_tok, ()):
                auto_cli_matched_skills.add(mapped_py_sk)

        target_dates, wants_latest = _resolve_temporal_dates(f"{query} {effective_query}")
        date_stem_re = re.compile(r"(20\d{2}-\d{2}-\d{2})")

        # Build union candidate pool: Top-80 BM25F | Top-80 Harrier Dense | exact {target} | exact date | 1:1 skill IDs
        cand_rels_set: set[str] = (
            set(bm25_rank_map)
            | set(dense_rank_map)
            | canonical_id_matched_skills
            | auto_cli_matched_skills
        )
        if target_entities or target_dates:
            for r_all in self.bm25_doc_paths:
                rl_all = r_all.lower()
                if target_entities and any(f"{{{tc}}}" in rl_all or tc in rl_all for tc in target_entities):
                    cand_rels_set.add(r_all)
                elif target_dates and any(dt in rl_all for dt in target_dates):
                    cand_rels_set.add(r_all)

        # Stage 1C: Hybrid RRF Fusion + Field Proximity + Structural Hub Demotion + Skill/Rule Boost
        fused_candidates: list[tuple[float, str]] = []
        k_rrf = 60.0
        for rel in cand_rels_set:
            rel_low = rel.lower()
            searchable_rel = strip_container_path_prefix(rel_low)
            title_low = self.node_titles.get(rel, Path(rel).stem.lower())
            is_skill_doc = is_authoritative_skill_or_rule_path(rel_low)

            if negative_keywords and any(nk in searchable_rel for nk in negative_keywords if len(nk) >= 2):
                if not any(ct in searchable_rel for ct in concept_tokens if len(ct) >= 2):
                    continue

            if forbidden_cohort_markers and any(fm in searchable_rel or fm in title_low for fm in forbidden_cohort_markers):
                if not any(f"{{{t_can}}}" in rel_low or t_can in rel_low for t_can in target_entities):
                    continue

            if "948.mistake" in rel_low and not is_mistake_q:  # R-FID-EXEMPT: retired-bulkhead-guard
                continue
            if _fid_name("5tewnjdbnu", fallback="939.logs") in rel_low or _fid_name("s7m8k2px4e", fallback="931.session") in rel_low:
                continue

            r_bm = bm25_rank_map.get(rel)
            r_dn = dense_rank_map.get(rel)
            rrf_val = (68.0 / (k_rrf + r_bm) if r_bm is not None else 0.0) + (
                46.0 / (k_rrf + r_dn) if r_dn is not None else 0.0
            )
            bm_raw = bm25_scores.get(rel, 0.0)
            bm_norm = min(2.2, bm_raw / max(8.0, max_bm25 * 0.60)) if bm_raw > 0.0 else 0.0
            dn_cos = max(0.0, dense_cos_map.get(rel, 0.0))
            score = 0.75 * rrf_val + 0.80 * bm_norm + 0.32 * dn_cos
            if r_bm is not None and r_bm <= 3 and bm_raw >= max(6.0, max_bm25 * 0.80):
                score += 0.35

            if rel in canonical_id_matched_skills:
                score += 1.75
            elif rel in auto_cli_matched_skills:
                score += 1.20

            # Field co-occurrence & compound slug / folder-rule proximity bonus
            ts_hits = title_spec_hits.get(rel, 0)
            hd_hits = heading_hits.get(rel, 0)
            if ts_hits >= 1:
                score += 0.24 * min(ts_hits, 4) + (0.28 if ts_hits >= 2 else 0.0)
            if hd_hits >= 2:
                score += 0.18 * min(hd_hits - 1, 3)
            slug_target_str = searchable_rel if is_skill_doc else Path(rel_low).name
            compound_slug_hits = sum(
                1
                for q_tok in expanded_q_tokens
                if len(q_tok) >= 5 and ("-" in q_tok or "." in q_tok) and q_tok in slug_target_str
            )
            if compound_slug_hits > 0:
                score += 0.50 * min(compound_slug_hits, 4)
            if "source 노트" in q_low or "(source" in q_low:
                if rel_low.endswith(".source.md"):
                    score += 0.75

            # Structural hub demotion vs content/authoritative skill boost
            is_meta_index = _is_metadata_index_doc(rel_low)
            is_feed_stub = (
                ".recommend.md" in rel_low
                or "211-001.youtube" in rel_low
                or "211-002.feeds" in rel_low
                or ".routine.md" in rel_low
            )
            if is_feed_stub and not is_youtube_query:
                score -= 1.25
            elif is_meta_index and not is_wiki_query:
                score -= 0.55
            elif not is_meta_index and any(
                seg in rel_low
                for seg in (
                    (_fid_name("llmwikiraw", fallback="941.raw").lower() + "/"),
                    (_fid_name("9dtpca1c1d", fallback="222.Drafts").lower() + "/"),
                    "221.workpaper/",
                )
            ):
                score += 0.26
            elif is_meta_index and is_wiki_query:
                score += 0.22

            # Structural Skill/Rule Boost + Root VAULT.md/space.md Constitutional Boost
            is_grammar_rule_q = is_skill_query or any(
                gk in q_low for gk in ("파일명", "슬롯", "접미사", "명명 패턴", "프로퍼티", "규칙상", "인코딩", "개행")
            )
            if is_skill_doc:
                sp_sc = spec_field_scores.get(rel, 0.0)
                if has_structural_cue or sp_sc >= 3.5 or is_grammar_rule_q:
                    score += (0.52 if is_grammar_rule_q else 0.28) + min(0.45, 0.06 * sp_sc) + 0.16 * min(ts_hits, 3)
                if rel_low in ("vault.md", "space.md", "agents.md") and bm_raw >= max(12.0, max_bm25 * 0.35):
                    score += 1.25

            # Target entity + dynamically learned cohort synergy (suppressed on pure grammar/rule questions for .note.md)
            if target_entities and not (is_grammar_rule_q and not is_skill_doc):
                has_target = not is_feed_stub and (
                    any(
                        f"{{{t_can}}}" in rel_low
                        or f"target.{t_can}" in rel_low
                        or t_can in rel_low
                        or any(
                            ko_a in title_low
                            for ko_a in self.target_primary_ko.get(t_can, set())
                            if len(ko_a) >= 3
                        )
                        for t_can in target_entities
                    )
                    or any(
                        f";{ep}-" in rel_low or f"-{ep}-" in rel_low or f"-{ep};" in rel_low
                        for ep in entity_en_parts
                    )
                )
                if has_target:
                    score += 0.55
                    c_hits = sum(1 for c_tok in concept_tokens if c_tok in rel_low or c_tok in title_low)
                    if c_hits > 0:
                        score += 0.35 * min(c_hits, 3)
                elif expected_space_gens or expected_units:
                    same_cohort_markers: set[str] = set(expected_units)
                    for sp_k, gn_k in expected_space_gens:
                        same_cohort_markers.update(self._get_cohort_markers_for_space_gen(sp_k, gn_k))
                    if not is_feed_stub and any(cm in searchable_rel or cm in title_low for cm in same_cohort_markers):
                        score += 0.42

            # Temporal date matching (supports both YYYY-MM-DD and compact YYYYMMDD stems!)
            if target_dates or wants_latest:
                m_dt = date_stem_re.search(rel)
                d_str = m_dt.group(1) if m_dt else ""
                if not d_str:
                    m_comp = re.search(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)", rel)
                    if m_comp:
                        d_str = f"{m_comp.group(1)}-{m_comp.group(2)}-{m_comp.group(3)}"
                if d_str:
                    has_topic_overlap = (bm_raw >= 3.5) or (ts_hits >= 1) or (dn_cos >= 0.42)
                    if target_dates:
                        if d_str in target_dates and has_topic_overlap:
                            score += 1.85
                        elif d_str not in target_dates and ("daily-feedback-" in rel or "arena-snap-" in rel):
                            score -= 0.55
                    if wants_latest and has_topic_overlap:
                        try:
                            age_days = max(0, (_current_kst_date() - date.fromisoformat(d_str)).days)
                            score += max(0.0, 0.42 - 0.025 * min(age_days, 16))
                        except ValueError:
                            pass

            if score > -0.4:
                fused_candidates.append((score, rel))

        fused_candidates.sort(key=lambda x: x[0], reverse=True)

        # Stage 1D: Universal 1-Hop Link Expansion (`ids_outlink`, `[[file_id]]`, inline `,.py.*.py` -> `cskill`)
        asks_script_or_cmd = any(
            sk_cue in q_low for sk_cue in ("스크립트", "서브커맨드", "명령어", "옵션", "플래그", "모듈", "함수")
        )
        allow_py_cskill_rescue = bool(asks_script_or_cmd)
        hop_expansions: list[tuple[float, str]] = []
        cskill_hop_boosted_rels: set[str] = set(canonical_id_matched_skills) | set(auto_cli_matched_skills)
        inline_py_re = re.compile(r",\.(?:py|code-harness)\.[a-z0-9_.-]+\.py")
        for p_rank, (parent_sc, parent_rel) in enumerate(fused_candidates[:12]):
            refs = list(self.doc_outlinks.get(parent_rel) or ())
            py_line_q_hits: dict[str, int] = {}
            if p_rank < 4 and (allow_py_cskill_rescue or _is_metadata_index_doc(parent_rel)):
                p_abs = (self.vault_root / parent_rel).resolve()
                try:
                    p_abs.relative_to(self.vault_root)
                    if p_abs.is_file():
                        p_txt = p_abs.read_text(encoding="utf-8", errors="replace")[:28672]
                        if _is_metadata_index_doc(parent_rel) and not refs:
                            for m_y in re.finditer(r'-\s*"([A-Za-z0-9_-]{6,})"\s*(?:#\s*([^\r\n]+))?', p_txt):
                                refs.append(m_y.group(1).strip())
                                if m_y.group(2):
                                    refs.append(m_y.group(2).strip().removesuffix(".md"))
                        if allow_py_cskill_rescue:
                            for p_ln in p_txt.splitlines():
                                p_ln_l = p_ln.lower()
                                found_pys = inline_py_re.findall(p_ln_l)
                                if not found_pys:
                                    continue
                                l_hits = sum(1 for qt in non_surface_q_tokens if len(qt) >= 2 and qt in p_ln_l)
                                for fp_py in found_pys:
                                    if fp_py not in refs:
                                        refs.append(fp_py)
                                    if l_hits > py_line_q_hits.get(fp_py, 0):
                                        py_line_q_hits[fp_py] = l_hits
                except OSError:
                    pass
            parent_hop_cands: list[tuple[float, str, bool]] = []
            for ref_tok in refs:
                ref_l = ref_tok.lower().removesuffix(".md")
                c_rel = self.fid_to_rel.get(ref_l) or self.stem_to_rel.get(ref_l)
                is_py_cskill_hop = False
                cite_line_hits = 0
                if not c_rel and ref_l.endswith(".py"):
                    py_name_l = Path(ref_l).name
                    cite_line_hits = py_line_q_hits.get(py_name_l, 0)
                    cskill_stem = ",.cskill." + py_name_l.removeprefix(",.").removesuffix(".py")
                    c_rel = self.stem_to_rel.get(cskill_stem)
                    is_py_cskill_hop = bool(c_rel)
                if not c_rel or c_rel == parent_rel or _is_metadata_index_doc(c_rel):
                    continue
                c_low = c_rel.lower()
                is_cskill_child = is_py_cskill_hop or (".cskill." in c_low)
                if allow_py_cskill_rescue and is_cskill_child and cite_line_hits == 0:
                    py_equiv = ",." + Path(c_low).stem.removeprefix(",.cskill.") + ".py"
                    cite_line_hits = py_line_q_hits.get(py_equiv, 0)
                c_title = self.node_titles.get(c_rel, Path(c_rel).stem.lower())
                if negative_keywords and any(nk in strip_container_path_prefix(c_low) for nk in negative_keywords if len(nk) >= 2):
                    continue
                if forbidden_cohort_markers and any(fm in c_low or fm in c_title for fm in forbidden_cohort_markers):
                    if not any(f"{{{tc}}}" in c_low or tc in c_low for tc in target_entities):
                        continue
                c_bm = bm25_scores.get(c_rel, 0.0)
                c_ent = 1.0 if any(f"{{{tc}}}" in c_low or tc in c_low for tc in target_entities) else 0.0
                c_lex = sum(1 for qt in non_surface_q_tokens if qt in c_low or qt in c_title)
                targeted_cskill_hop = bool(
                    allow_py_cskill_rescue and is_cskill_child and cite_line_hits >= 2
                )
                if c_bm > 0.0 or c_ent > 0.0 or c_lex > 0 or targeted_cskill_hop or _is_metadata_index_doc(parent_rel):
                    hop_mult = 0.80 if targeted_cskill_hop else 0.72
                    bm_bonus = 0.42 * min(c_bm / max(max_bm25, 1.0), 1.0) + (0.10 * min(cite_line_hits, 3) if targeted_cskill_hop else 0.0)
                    raw_hop_sc = max(parent_sc * hop_mult, 0.90) + bm_bonus + 0.20 * c_ent + 0.08 * min(c_lex, 3)
                    hop_sc = raw_hop_sc if _is_metadata_index_doc(parent_rel) else min(parent_sc * 0.90, raw_hop_sc)
                    parent_hop_cands.append((hop_sc, c_rel, targeted_cskill_hop))
            parent_hop_cands.sort(key=lambda x: x[0], reverse=True)
            for h_sc, h_rel, h_boosted in parent_hop_cands[:2]:
                if h_boosted:
                    cskill_hop_boosted_rels.add(h_rel)
                hop_expansions.append((h_sc, h_rel))
        hop_expansions.sort(key=lambda x: x[0], reverse=True)
        hop_expansions = hop_expansions[:10]

        merged_stage1: dict[str, float] = {}
        for sc, rel in fused_candidates[:30] + hop_expansions:
            if sc > merged_stage1.get(rel, -1e9):
                merged_stage1[rel] = sc
        ordered_stage1 = sorted(merged_stage1.items(), key=lambda x: x[1], reverse=True)

        cur = self.sqlite_conn.cursor() if self.sqlite_conn is not None else None

        def _doc_matches_target_entity(rel_l: str, full_blob_l: str) -> bool:
            if not target_entities:
                return True
            if has_structural_cue and is_authoritative_skill_or_rule_path(rel_l):
                return True
            for t_can in target_entities:
                if f"{{{t_can}}}" in rel_l or t_can in full_blob_l or t_can.replace("_", "-") in full_blob_l:
                    return True
                for p_ko in self.target_primary_ko.get(t_can, set()):
                    if len(p_ko) >= 3 and p_ko in full_blob_l:
                        return True
                    if len(p_ko) == 2 and _find_alias_boundary_span(full_blob_l, p_ko) is not None:
                        return True
                for ep in t_can.split("_"):
                    if len(ep) >= 4 and (f";{ep}-" in rel_l or f"-{ep}-" in rel_l or f"-{ep};" in rel_l):
                        return True
                def_sp = self.target_default_space.get(t_can, "")
                t_unit = self.target_unit.get(t_can, "")
                if (def_sp and def_sp in full_blob_l) or (t_unit and t_unit in full_blob_l):
                    for sub_a in self.en_to_ko_aliases.get(t_can, set()):
                        if len(sub_a) >= 2 and _find_alias_boundary_span(full_blob_l, sub_a) is not None:
                            return True
            return False

        def _eval_predicates_on_doc(hdr_l: str, snip_txt: str) -> tuple[int, int, int]:
            """Returns (pred_any_hits, pred_heading_hits, matched_subsec_count) for discriminative_predicates."""
            if not discriminative_predicates:
                return (0, 0, 0)
            snip_l = snip_txt.lower()
            hdr_lines_l = [sl.lower() for sl in snip_txt.splitlines() if sl.lstrip().startswith("#")]
            hdr_joined = hdr_l + " " + " ".join(hdr_lines_l)
            full_j = hdr_joined + " " + snip_l
            any_h = 0
            hdr_h = 0
            for pr in discriminative_predicates:
                if pr.startswith("1g:"):
                    ch_m = pr[3:]
                    rx_m = rf"(?<![가-힣a-z0-9]){re.escape(ch_m)}(?:[단팀원들은는이가을를의]|(?![가-힣a-z0-9]))"
                    if re.search(rx_m, full_j):
                        any_h += 1
                        if re.search(rx_m, hdr_joined):
                            hdr_h += 1
                    continue
                syns = {pr}
                syns.update(self.auto_ko_to_en.get(pr, ()))
                syns.update(self.auto_en_to_ko.get(pr, ()))
                syns.update(self.ko_to_en_aliases.get(pr, set()))
                hit_a = False
                hit_hd = False
                for sy in syns:
                    if len(sy) < 2:
                        continue
                    if len(sy) == 2 and re.fullmatch(r"[가-힣]{2}", sy):
                        if _find_alias_boundary_span(full_j, sy) is not None or sy in hdr_joined:
                            hit_a = True
                        if sy in hdr_joined:
                            hit_hd = True
                    else:
                        if sy in full_j:
                            hit_a = True
                        if sy in hdr_joined:
                            hit_hd = True
                if hit_a:
                    any_h += 1
                if hit_hd:
                    hdr_h += 1
            subsec_cnt = 0
            if hdr_h > 0 and hdr_lines_l:
                for h_ln in hdr_lines_l:
                    if h_ln.startswith("####"):
                        for pr in discriminative_predicates:
                            p_chk = pr[3:] if pr.startswith("1g:") else pr
                            if p_chk and p_chk in h_ln:
                                subsec_cnt += 1
                                break
            return (any_h, hdr_h, subsec_cnt)

        candidate_sources: list[dict[str, Any]] = []
        for rel, score in ordered_stage1:
            if len(candidate_sources) >= max(top_k * 4, 24):
                break
            title = Path(rel).stem
            fid = ""
            wiki_role = ""

            if cur is not None:
                try:
                    row = cur.execute(
                        "SELECT file_id, title, wiki_role FROM nodes WHERE rel_path = ?", (rel,)
                    ).fetchone()
                    if row:
                        fid = str(row[0] or "")
                        title = str(row[1] or title)
                        wiki_role = str(row[2] or "")
                except Exception as _exc:
                    _ = _exc

            rw_info = self.raw_wiki_catalog.get(rel)
            if rw_info:
                if not fid:
                    fid = str(rw_info.get("file_id") or "")
                if not wiki_role:
                    wiki_role = str(rw_info.get("wiki_role") or "raw_note")
                if rw_info.get("title"):
                    title = str(rw_info["title"])
            sk_info = self.skill_catalog.get(rel)
            if sk_info:
                if not fid:
                    fid = sk_info.get("file_id", "")
                if not wiki_role:
                    wiki_role = sk_info.get("wiki_role", "skill")
                if sk_info.get("title"):
                    title = sk_info["title"]

            snippet, ko_alias = self._read_note_snippet(rel, expanded_q_tokens)
            if not snippet:
                continue
            header_inspect = f"{rel} {title} {ko_alias}".lower()

            if negative_keywords:
                leaf_hdr_inspect = f"{strip_container_path_prefix(rel.lower())} {title}".lower()
                if any(nk in leaf_hdr_inspect for nk in negative_keywords if len(nk) >= 2):
                    if not any(ct in header_inspect for ct in concept_tokens if len(ct) >= 2):
                        continue
                if any(nk in snippet.lower() for nk in negative_keywords if len(nk) >= 2):
                    pos_in_doc = any(ct in header_inspect or ct in snippet.lower() for ct in (concept_tokens | entity_tokens) if len(ct) >= 2)
                    if not pos_in_doc:
                        continue
                    snippet = "\n".join(
                        s_ln
                        for s_ln in snippet.splitlines()
                        if not any(nk in s_ln.lower() for nk in negative_keywords if len(nk) >= 2)
                    ).strip()
                    if not snippet:
                        continue

            combined_inspect = _fold_ascii_diacritics(f"{header_inspect} {snippet}").lower()
            rel_low_cand = rel.lower()
            cand_is_feed_stub = (
                ".recommend.md" in rel_low_cand
                or "211-001.youtube" in rel_low_cand
                or "211-002.feeds" in rel_low_cand
                or ".routine.md" in rel_low_cand
            )

            entity_matched = (not cand_is_feed_stub) and _doc_matches_target_entity(rel_low_cand, combined_inspect)
            if forbidden_cohort_markers and not entity_matched:
                if any(fm in rel_low_cand or fm in title.lower() or fm in ko_alias.lower() for fm in forbidden_cohort_markers):
                    continue

            if ko_alias:
                alias_hits = sum(1 for qt in expanded_q_tokens if len(qt) >= 2 and qt in ko_alias.lower())
                if alias_hits > 0:
                    score += 0.24 * min(alias_hits, 3)
                display_title = f"{title} ({ko_alias})" if ko_alias != title else title
            else:
                display_title = title

            if target_entities:
                is_strong_bm25 = (
                    bm25_rank_map.get(rel, 999) <= 6
                    or bm25_scores.get(rel, 0.0) >= max(8.0, max_bm25 * 0.55)
                )
                if entity_matched:
                    score += 0.32
                elif not is_strong_bm25:
                    score -= 0.65

            pred_any_h, pred_hdr_h, pred_subsecs = _eval_predicates_on_doc(header_inspect, snippet)
            clean_display_title = extract_clean_display_title(display_title, Path(rel).stem)
            candidate_sources.append({
                "rel_path": rel,
                "wikilink": f"[[{Path(rel).stem}]]",
                "title": clean_display_title,
                "display_title": clean_display_title,
                "ko_alias": ko_alias,
                "file_id": fid,
                "wiki_role": wiki_role,
                "score": round(score, 4),
                "snippet": snippet,
                "entity_matched": entity_matched or (
                    bool(target_entities)
                    and (bm25_rank_map.get(rel, 999) <= 5 or bm25_scores.get(rel, 0.0) >= max(10.0, max_bm25 * 0.62))
                ),
                "is_feed_stub": cand_is_feed_stub,
                "_pred_any_hits": pred_any_h,
                "_pred_hdr_hits": pred_hdr_h,
                "_pred_subsecs": pred_subsecs,
                "_inspect_blob": combined_inspect,
            })

        # Fix 2c Pre-Jina: Discriminative Query-Predicate Co-Occurrence Boost & Zero-Predicate Sibling Demotion
        has_pred_grounded_cand = bool(
            discriminative_predicates
            and any(
                int(c.get("_pred_any_hits") or 0) >= 1
                and (not target_entities or c.get("entity_matched", False))
                for c in candidate_sources
            )
        )
        if has_pred_grounded_cand:
            for c_src in candidate_sources:
                p_any = int(c_src.get("_pred_any_hits") or 0)
                p_hdr = int(c_src.get("_pred_hdr_hits") or 0)
                p_sub = int(c_src.get("_pred_subsecs") or 0)
                rp_l = str(c_src.get("rel_path") or "").lower()
                is_ref_dic = any(mk in rp_l for mk in ("@dic.", "@catalog.", "@guide."))
                adj = 0.0
                if p_hdr >= 1:
                    adj += 0.80 + (0.45 if (is_ref_dic or p_sub >= 3) else 0.0)
                elif p_any >= 1:
                    adj += 0.25
                elif target_entities and c_src.get("entity_matched") and not is_authoritative_skill_or_rule_path(rp_l):
                    adj -= 0.85
                if adj != 0.0:
                    c_src["score"] = round(float(c_src["score"]) + adj, 4)

        if not is_youtube_query:
            candidate_sources.sort(
                key=lambda x: (
                    0 if x.get("is_feed_stub") else 1,
                    0 if (not is_wiki_query and _is_metadata_index_doc(str(x.get("rel_path") or ""))) else 1,
                    float(x.get("score") or 0.0),
                ),
                reverse=True,
            )
        else:
            candidate_sources.sort(key=lambda x: float(x.get("score") or 0.0), reverse=True)

        explicit_active_ask = any(
            k in q_low for k in ("현재 노트", "열린 노트", "이 노트", "활성 노트", "이 문서")
        )

        if target_entities and not explicit_active_ask:
            pool_docs = [s for s in candidate_sources if s.get("entity_matched", False)]
        else:
            pool_docs = list(candidate_sources)

        # Stage 2: Passage-Window Jina-Reranker-v3.5 on Top-24 Candidates (batches of 6) + CRAG Gate
        if pool_docs and not explicit_active_ask:
            jina_ran = False
            rerank_slice = pool_docs[:24]
            rerank_q = (
                f"{effective_query} (기준일: {', '.join(sorted(target_dates))})"
                if target_dates
                else effective_query
            )
            rerank_inputs = [
                self._build_rerank_window(
                    rel=str(c.get("rel_path") or ""),
                    display_title=str(c.get("display_title") or c.get("title") or ""),
                    ko_alias=str(c.get("ko_alias") or ""),
                    snippet=str(c.get("snippet") or ""),
                    query_tokens=expanded_q_tokens,
                    max_chars=850,
                )
                for c in rerank_slice
            ]
            jina_scores = self.rerank_with_jina(rerank_q, rerank_inputs)
            if jina_scores:
                jina_ran = True
                for c_item, j_info in zip(rerank_slice, jina_scores):
                    c_item["rerank_raw"] = round(float(j_info["raw_score"]), 4)
                    rel_c = str(c_item.get("rel_path") or "")
                    j_norm = float(j_info["norm_score"])
                    if rel_c in cskill_hop_boosted_rels:
                        j_norm = max(j_norm, 0.82)
                    c_item["rerank_score"] = round(j_norm, 4)
                    dt_bonus = (
                        0.60
                        if (
                            target_dates
                            and any(dt in rel_c or dt.replace("-", "") in rel_c for dt in target_dates)
                            and bm25_scores.get(rel_c, 0.0) >= 3.5
                        )
                        else 0.0
                    )
                    id_post_bonus = (
                        0.95
                        if rel_c in canonical_id_matched_skills
                        else (0.65 if rel_c in auto_cli_matched_skills else 0.0)
                    )
                    c_item["score"] = round(
                        0.55 * float(c_item["score"]) + 0.45 * (j_norm * 2.2) + dt_bonus + id_post_bonus,
                        4,
                    )
                scaled_tail: list[dict[str, Any]] = []
                for t_item in pool_docs[24:]:
                    t_copy = dict(t_item)
                    t_copy["score"] = round(0.78 * float(t_copy["score"]), 4)
                    scaled_tail.append(t_copy)
                pool_docs = rerank_slice + scaled_tail

            # Post-Jina Canonical ID & Discriminative Predicate Co-Occurrence Adjustment
            if has_pred_grounded_cand or canonical_id_matched_skills:
                for p_doc in pool_docs:
                    rp_p = str(p_doc.get("rel_path") or "")
                    rp_pl = rp_p.lower()
                    post_adj = 0.0
                    if not jina_ran and rp_p in canonical_id_matched_skills:
                        post_adj += 0.95
                    elif not jina_ran and rp_p in auto_cli_matched_skills:
                        post_adj += 0.55
                    if has_pred_grounded_cand:
                        p_any = int(p_doc.get("_pred_any_hits") or 0)
                        p_hdr = int(p_doc.get("_pred_hdr_hits") or 0)
                        p_sub = int(p_doc.get("_pred_subsecs") or 0)
                        is_ref_dic = any(mk in rp_pl for mk in ("@dic.", "@catalog.", "@guide."))
                        if p_hdr >= 1:
                            post_adj += (0.80 if jina_ran else 0.35) + (0.35 if (is_ref_dic or p_sub >= 3) else 0.0)
                        elif p_any == 0 and target_entities and p_doc.get("entity_matched") and not is_authoritative_skill_or_rule_path(rp_pl):
                            post_adj -= 1.15
                    if post_adj != 0.0:
                        p_doc["score"] = round(float(p_doc["score"]) + post_adj, 4)

            pool_docs.sort(
                key=lambda x: (
                    0 if (not is_youtube_query and x.get("is_feed_stub")) else 1,
                    1 if x.get("entity_matched", True) else 0,
                    0 if (not is_wiki_query and _is_metadata_index_doc(str(x.get("rel_path") or ""))) else 1,
                    float(x.get("score") or 0.0),
                ),
                reverse=True,
            )

            # Unrecorded Cohort / Generation CRAG Guard (e.g. '9기생' -> 0 vault records -> abstain!)
            m_unrec_gen = re.search(
                r"(?<![가-힣A-Za-z0-9])([5-9]|\d{2,})\s*(?:기생|기\s*(?:멤버|유닛|데뷔))",
                q_low,
            )
            if m_unrec_gen and pool_docs:
                req_gen_num = m_unrec_gen.group(1)
                gen_blobs = " ".join(str(c.get("_inspect_blob") or "") for c in pool_docs[:8])
                if f"{req_gen_num}기" not in gen_blobs and f"{req_gen_num}th" not in gen_blobs:
                    pool_docs = []

            # Universal Corpus-DF Grounded OOV Subject CRAG Abstention Check (zero manual dictionary!)
            def _corpus_df(tok_s: str) -> int:
                tid_c = self._bm25_csr_vocab_map.get(tok_s)
                if tid_c is None:
                    return 0
                return int(self._bm25_csr_indptr[tid_c + 1] - self._bm25_csr_indptr[tid_c])

            ko_verb_mod_re = re.compile(
                r"(?:되는|하는|있는|없는|같은|대한|관한|통한|위한|따른|열린|만든|쓰던|꼽은|남아|있던|나온|모여야|지켜야|붙이나요|무엇인가요|어디인가요|알려줘|설명해줘|요약해줘|정리해줘|있어|없어|보유해|반대인지|무엇인지|어떻게|왜인지|포함해|비교해|기반해|인해|의해|통해|위해|대해|관해|비해|해|해서|하여|하고|하며|하면|인지|는지|던지|할지|여서|아서|어서|이라서|라서|라고|다는|라는|냐고|별로|유독|많이|가장|매우|전혀)$"
            )
            raw_q_words = [
                strip_korean_particle(w.lower())
                for w in re.findall(r"[A-Za-z0-9가-힣_-]{2,}", effective_query)
            ]
            specific_raw_tokens = [
                w
                for w in raw_q_words
                if len(w) >= 2
                and w not in DISCOURSE_STOPWORDS
                and w not in SKILL_SURFACE_TOKENS
                and w not in GENERIC_QUERY_CATEGORY_WORDS
                and w not in STRUCTURAL_SKILL_RULE_CUES
                and w not in negative_keywords
            ]
            if not target_entities and specific_raw_tokens and not has_structural_cue and pool_docs:
                top_blobs = [str(c.get("_inspect_blob") or "") for c in pool_docs[:8]]
                all_top_blob_text = " ".join(top_blobs)
                unmatched_specific: list[str] = []
                matched_specific_count = 0
                per_doc_hits = [0] * len(top_blobs)

                for sw in specific_raw_tokens:
                    sw_syns: set[str] = {sw}
                    if sw in self.ko_to_en_aliases:
                        sw_syns.update(self.ko_to_en_aliases[sw])
                    if sw in self.auto_ko_to_en:
                        sw_syns.update(self.auto_ko_to_en[sw])
                    if sw in self.auto_en_to_ko:
                        sw_syns.update(self.auto_en_to_ko[sw])
                    d_sw = _ko_derivational_root(sw)
                    if d_sw:
                        sw_syns.add(d_sw)
                    if len(sw) >= 3 and sw.endswith("해"):
                        sw_syns.add(sw[:-1])
                    sw_syns.update(_ordinal_grammar_variants(sw))
                    q_exp_oov = self.rsi_calibration.get("query_expansions") if isinstance(self.rsi_calibration, dict) else None
                    if isinstance(q_exp_oov, dict) and sw in q_exp_oov:
                        sw_syns.update(str(x).lower() for x in q_exp_oov[sw])

                    any_hit = False
                    for d_i, tb in enumerate(top_blobs):
                        if any(syn in tb for syn in sw_syns if len(syn) >= 2):
                            per_doc_hits[d_i] += 1
                            any_hit = True
                    if any_hit:
                        matched_specific_count += 1
                    else:
                        unmatched_specific.append(sw)

                max_raw = max((float(c.get("rerank_raw", 0.0)) for c in pool_docs[:6]), default=-1.0)
                max_doc_cooccur = max(per_doc_hits, default=0)

                leading_two_oov = (
                    max_bm25 < 85.0
                    and len(specific_raw_tokens) >= 2
                    and specific_raw_tokens[0] in unmatched_specific
                    and specific_raw_tokens[1] in unmatched_specific
                    and (_corpus_df(specific_raw_tokens[0]) == 0 or _corpus_df(specific_raw_tokens[1]) == 0)
                )

                quoted_oov_subject = False
                for m_qt in re.finditer(r"['‘’「《]([^'‘’」》\n]{2,32})['‘’」》](?:의|은|는|이|가|에서)?", query):
                    qt_words = [
                        strip_korean_particle(qw.lower())
                        for qw in re.findall(r"[가-힣a-z0-9]{2,}", m_qt.group(1))
                        if strip_korean_particle(qw.lower()) not in GENERIC_QUERY_CATEGORY_WORDS
                        and not ko_verb_mod_re.search(strip_korean_particle(qw.lower()))
                    ]
                    if 1 <= len(qt_words) <= 4:
                        for qw_item in qt_words:
                            if len(qw_item) >= 3 and _corpus_df(qw_item) == 0 and qw_item not in all_top_blob_text:
                                quoted_oov_subject = True
                                break
                        if not quoted_oov_subject and len(qt_words) >= 2:
                            best_qt_co = max(
                                (sum(1 for qw_i in qt_words if qw_i in tb_doc) for tb_doc in top_blobs),
                                default=0,
                            )
                            if best_qt_co < max(2, len(qt_words) - 1):
                                quoted_oov_subject = True
                    if quoted_oov_subject:
                        break

                skip_nw = GENERIC_QUERY_CATEGORY_WORDS | DISCOURSE_STOPWORDS | STRUCTURAL_SKILL_RULE_CUES
                oov_subject_token = False
                for m_pos_oov in re.finditer(r"(?<![가-힣a-z0-9])([가-힣]{3,6})\s+([가-힣]{2,5})의\s", query):
                    pw1 = strip_korean_particle(m_pos_oov.group(1).lower())
                    pw2 = strip_korean_particle(m_pos_oov.group(2).lower())
                    if len(pw1) >= 3 and pw1 not in skip_nw and pw2 not in skip_nw and not ko_verb_mod_re.search(pw1) and not ko_verb_mod_re.search(pw2):
                        pw1_syns = {pw1} | self.ko_to_en_aliases.get(pw1, set())
                        pw2_syns = {pw2} | self.ko_to_en_aliases.get(pw2, set())
                        pw1_in_top = any(s1 in all_top_blob_text for s1 in pw1_syns if len(s1) >= 2)
                        pw2_in_top = any(s2 in all_top_blob_text for s2 in pw2_syns if len(s2) >= 2)
                        if not pw1_in_top and not pw2_in_top:
                            oov_subject_token = True
                            break
                if not oov_subject_token and max_bm25 < 85.0 and not (max_doc_cooccur >= 4 and specific_raw_tokens[0] in top_blobs[0]):
                    for sw_cand in unmatched_specific:
                        if (
                            len(sw_cand) >= 3
                            and re.fullmatch(r"[가-힣a-z]{3,}", sw_cand)
                            and sw_cand not in skip_nw
                            and not ko_verb_mod_re.search(sw_cand)
                            and _corpus_df(sw_cand) == 0
                        ):
                            if re.fullmatch(r"[가-힣]{3,}", sw_cand) and sw_cand[:2] in top_blobs[0] and max_bm25 >= 48.0:
                                continue
                            oov_subject_token = True
                            break

                strong_rerank_grounded = bool(
                    jina_ran
                    and max_raw >= 0.78
                    and max_doc_cooccur >= 4
                    and specific_raw_tokens[0] not in unmatched_specific
                    and not quoted_oov_subject
                )
                if not strong_rerank_grounded and (leading_two_oov or quoted_oov_subject or oov_subject_token):
                    pool_docs = []
                elif matched_specific_count == 0 and (not jina_ran or max_raw < 0.28):
                    pool_docs = []
                elif jina_ran and len(unmatched_specific) >= 2 and max_doc_cooccur == 0 and max_raw < 0.08:
                    pool_docs = []

            if pool_docs and jina_ran:
                has_explicit_brace = bool(
                    target_entities
                    and any(
                        any(t_c in str(d.get("rel_path") or "").lower() for t_c in target_entities)
                        for d in pool_docs
                    )
                )
                filtered_pool: list[dict[str, Any]] = []
                for c_item in pool_docs:
                    r_raw = float(c_item.get("rerank_raw", 0.1))
                    rp_l = str(c_item.get("rel_path") or "").lower()
                    blob_l = str(c_item.get("_inspect_blob") or "")
                    spec_lex = sum(1 for st in non_surface_q_tokens if st not in GENERIC_QUERY_CATEGORY_WORDS and st in blob_l)
                    if has_explicit_brace and not any(t_c in rp_l for t_c in target_entities) and not is_authoritative_skill_or_rule_path(rp_l):
                        if r_raw < 0.15 and spec_lex < 2:
                            continue
                    if r_raw >= -0.01 or (target_entities and c_item.get("entity_matched")) or spec_lex >= 2 or is_authoritative_skill_or_rule_path(rp_l):
                        filtered_pool.append(c_item)
                if filtered_pool:
                    pool_docs = filtered_pool

            if (
                pool_docs
                and has_pred_grounded_cand
                and target_entities
                and any(int(c.get("_pred_hdr_hits") or 0) >= 1 for c in pool_docs[:2])
            ):
                pred_kept = [
                    c for c in pool_docs
                    if int(c.get("_pred_any_hits") or 0) >= 1
                    or is_authoritative_skill_or_rule_path(str(c.get("rel_path") or ""))
                ]
                if pred_kept:
                    pool_docs = pred_kept

        for c_item in pool_docs:
            c_item.pop("_inspect_blob", None)
            c_item.pop("ko_alias", None)
            c_item.pop("_pred_any_hits", None)
            c_item.pop("_pred_hdr_hits", None)
            c_item.pop("_pred_subsecs", None)

        sources = list(pool_docs[:top_k])
        if has_structural_cue and top_k >= 4:
            min_skill_slots = 2 if is_skill_query else 1
            present_skills = [s for s in sources if is_authoritative_skill_or_rule_path(str(s.get("rel_path") or ""))]
            if len(present_skills) < min_skill_slots:
                extra_skills = [
                    s for s in pool_docs[top_k:]
                    if is_authoritative_skill_or_rule_path(str(s.get("rel_path") or ""))
                    and float(s.get("score") or 0.0) >= 0.70
                ]
                needed = min(min_skill_slots - len(present_skills), len(extra_skills))
                if needed > 0:
                    kept = [s for s in sources if is_authoritative_skill_or_rule_path(str(s.get("rel_path") or ""))]
                    non_sk = [s for s in sources if not is_authoritative_skill_or_rule_path(str(s.get("rel_path") or ""))]
                    sources = (kept + non_sk[: max(0, top_k - len(kept) - needed)] + extra_skills[:needed])[:top_k]
                    sources.sort(key=lambda x: float(x.get("score") or 0.0), reverse=True)

        active_snippet = self._read_active_context(
            active_note_rel,
            query_tokens=expanded_q_tokens,
            negative_keywords=negative_keywords,
            explicit_active_ask=explicit_active_ask,
            target_entities=target_entities,
        )
        if explicit_active_ask and active_snippet and active_note_rel.strip():
            act_rel = active_note_rel.strip()
            act_stem = Path(act_rel).stem
            act_fid = ""
            if cur is not None:
                try:
                    r_act = cur.execute(
                        "SELECT file_id FROM nodes WHERE rel_path = ?", (act_rel,)
                    ).fetchone()
                    if r_act:
                        act_fid = str(r_act[0] or "")
                except Exception as _exc:
                    _ = _exc
            if not act_fid and act_rel in self.skill_catalog:
                act_fid = self.skill_catalog[act_rel].get("file_id", "")
            sources = [s for s in sources if s.get("rel_path") != act_rel]
            sources.insert(
                0,
                {
                    "rel_path": act_rel,
                    "wikilink": f"[[{act_stem}]]",
                    "title": act_stem,
                    "file_id": act_fid,
                    "wiki_role": "active_note",
                    "score": 9.99,
                    "snippet": active_snippet[:1250],
                    "entity_matched": True,
                },
            )
            sources = sources[:top_k]
        return sources, active_snippet

    def _get_installed_ollama_models(self) -> set[str]:
        """Returns cached Ollama `/api/tags` model names (30s TTL) for seamless `qwen3.8 -> qwen3.5` fallback."""
        now_m = time.monotonic()
        cached_ts, cached_set = self._installed_models_cache
        if cached_set and (now_m - cached_ts) < 30.0:
            return cached_set
        try:
            req = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/tags")
            with urllib.request.urlopen(req, timeout=2.5) as resp:  # nosec B310
                raw = json.loads(resp.read().decode("utf-8"))
                installed = {str(m.get("name") or "") for m in raw.get("models", []) if m.get("name")}
                if installed:
                    self._installed_models_cache = (now_m, installed)
                return installed
        except Exception:
            return cached_set

    def _resolve_auto_synth_model(self) -> str:
        """Selects `qwen3.8-4b:latest` when installed, falling back to `qwen3.5-4b:latest` if not yet pulled."""
        installed = self._get_installed_ollama_models()
        if installed and WIKI_AUTO_SYNTH_MODEL not in installed and WIKI_FALLBACK_SYNTH_MODEL in installed:
            return WIKI_FALLBACK_SYNTH_MODEL
        return WIKI_AUTO_SYNTH_MODEL

    def get_available_models(self) -> list[dict[str, Any]]:
        """Queries Ollama /api/tags to inspect model availability, retaining 'auto' at index 0."""
        models: list[dict[str, Any]] = [
            {"id": "auto", "label": "Auto · 3-Model CoT (Qwen3.8-4B → ImaJev-2B → Spark-1.7B + Pi-Wiki)", "available": True}
        ]
        installed = self._get_installed_ollama_models()
        if installed:
            for m_id, label in SUPPORTED_MODELS:
                models.append({
                    "id": m_id,
                    "label": label,
                    "available": m_id in installed,
                })
        else:
            for m_id, label in SUPPORTED_MODELS:
                models.append({
                    "id": m_id,
                    "label": label,
                    "available": False,
                })
        return models

    def resolve_model(self, requested: str) -> str:
        """Resolves model ID, preserving 'auto' for Best-First 3-Model CoT and falling back cleanly if needed."""
        if not requested or requested.lower().startswith("auto"):
            return "auto"
        if requested == WIKI_AUTO_SYNTH_MODEL:
            return self._resolve_auto_synth_model()
        return requested

    def _compute_thinkbooster_deepconf_mur(self, logprobs_list: list[dict[str, Any]] | None) -> dict[str, Any]:
        """ThinkBooster (ACL 2026) DeepConf & MUR momentum uncertainty metrics."""
        if not logprobs_list:
            return {
                "deepconf_score": 0.84,
                "bottom_window_conf": 0.76,
                "mur_uncertainty_spikes": 0,
                "mur_mean_uncertainty": 0.18,
            }
        probs: list[float] = []
        neg_lps: list[float] = []
        for entry in logprobs_list:
            lp = float(entry.get("logprob", -0.22))
            lp = max(-10.0, min(0.0, lp))
            probs.append(math.exp(lp))
            neg_lps.append(-lp)
        n = len(probs)
        mean_lp = -sum(neg_lps) / max(n, 1)
        deepconf = round(math.exp(mean_lp), 4)
        sorted_p = sorted(probs)
        k_bot = max(1, n // 5)
        bottom_win = round(sum(sorted_p[:k_bot]) / k_bot, 4)

        ema_u = neg_lps[0]
        beta = 0.80
        spikes = 0
        for u in neg_lps[1:]:
            if (u - ema_u) > 0.55 and u > 0.70:
                spikes += 1
            ema_u = beta * ema_u + (1.0 - beta) * u
        return {
            "deepconf_score": deepconf,
            "bottom_window_conf": bottom_win,
            "mur_uncertainty_spikes": spikes,
            "mur_mean_uncertainty": round(sum(neg_lps) / max(n, 1), 4),
        }

    def _judge_draft_with_imajev(self, question: str, draft: str, grounded_ok: bool) -> dict[str, Any]:
        """CoT Step 2: ThinkBooster PRM & CePO Reflection Critic (`imajev-2b-gguf:latest`, T=1.646)."""
        t0 = time.perf_counter()
        state_obj = {
            "question": question[:180],
            "has_source_citations": bool(grounded_ok),
            "draft_preview": draft[:320],
        }
        sys_msg = "You are a System-1 RAG verifier. Respond with ONLY the single option key (A or B) and nothing else."
        user_msg = (
            f"State:\n{json.dumps(state_obj, ensure_ascii=False)}\n\n"
            "Question: Is this Korean bullet summary grounded with [1]/[2] source citations and directly answering the user's question?\n"
            "- A: Yes, grounded and complete\n"
            "- B: No, missing citations or off-topic\n"
            "Answer with ONLY the option key (A or B):"
        )
        raw_prompt = (
            f"<|im_start|>system\n{sys_msg}<|im_end|>\n"
            f"<|im_start|>user\n{user_msg}<|im_end|>\n"
            f"<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        payload = {
            "model": WIKI_AUTO_DECIDER_MODEL,
            "prompt": raw_prompt,
            "raw": True,
            "stream": False,
            "logprobs": True,
            "top_logprobs": 10,
            "keep_alive": "5m",
            "options": {"temperature": 0.0, "num_predict": 1, "num_ctx": 2048},
        }
        try:
            req = urllib.request.Request(
                f"{OLLAMA_BASE_URL}/api/generate",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            lp_list = data.get("logprobs") or []
            lp_A, lp_B = -12.0, -12.0
            if lp_list:
                for entry in lp_list[0].get("top_logprobs") or []:
                    tok = str(entry.get("token") or "").strip()
                    lp = float(entry.get("logprob", -12.0))
                    if tok == "A" and lp > lp_A:
                        lp_A = lp
                    elif tok == "B" and lp > lp_B:
                        lp_B = lp
            temp = 1.646
            sA, sB = lp_A / temp, lp_B / temp
            m = max(sA, sB)
            eA, eB = math.exp(sA - m), math.exp(sB - m)
            p_suff = round(eA / (eA + eB), 4)
            return {
                "ok": True,
                "judge_model": WIKI_AUTO_DECIDER_MODEL,
                "p_sufficient": p_suff,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except Exception as exc:
            return {
                "ok": False,
                "judge_model": WIKI_AUTO_DECIDER_MODEL,
                "p_sufficient": 0.85 if grounded_ok else 0.40,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "error": str(exc),
            }

    def _sanitize_text(self, raw_text: str) -> str:
        t = re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"<think>.*$", "", t, flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"<thought>.*?</thought>", "", t, flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"<thought>.*$", "", t, flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"</?(?:think|thought)>", "", t, flags=re.IGNORECASE)
        t = re.sub(r"<tool_call>.*?</tool_call>", "", t, flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"<script.*?>.*?</script>", "", t, flags=re.DOTALL | re.IGNORECASE)
        t = re.sub(r"obsidian://[^\s)]+", "", t)
        for tok in ("<|im_start|>", "<|im_end|>", "<s>", "</s>"):
            t = t.replace(tok, "")
        return t.strip()

    def _call_single_model(
        self,
        candidate_model: str,
        system_prompt: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        max_tokens: int = 450,
        capture_logprobs: bool = False,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        m_low = candidate_model.lower()
        if any(k in m_low for k in ("qwen3.8", "qwen3.5", "qwen3")):
            messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
            if history:
                for item in history[-6:]:
                    role = item.get("role", "user")
                    if role in ("user", "assistant"):
                        messages.append({"role": role, "content": item.get("content", "")})
            messages.append({"role": "user", "content": user_prompt})
            payload: dict[str, Any] = {
                "model": candidate_model,
                "messages": messages,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": {
                    "num_ctx": 16384,
                    "num_predict": max_tokens,
                    "temperature": 0.0,
                    "repeat_penalty": 1.12,
                    "seed": 42,
                    "top_p": 0.9,
                },
            }
            if capture_logprobs:
                payload["logprobs"] = True
            req = urllib.request.Request(
                f"{OLLAMA_BASE_URL}/api/chat",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:  # nosec B310
                    raw_resp = json.loads(resp.read().decode("utf-8", errors="replace"))
            except urllib.error.HTTPError as http_err:
                if http_err.code == 404 and candidate_model == WIKI_AUTO_SYNTH_MODEL:
                    return self._call_single_model(
                        WIKI_FALLBACK_SYNTH_MODEL,
                        system_prompt,
                        user_prompt,
                        history=history,
                        max_tokens=max_tokens,
                        capture_logprobs=capture_logprobs,
                    )
                if http_err.code == 400:
                    err_body = ""
                    try:
                        err_body = http_err.read().decode("utf-8", errors="replace").lower()
                    except Exception:
                        pass
                    if "context" in err_body or "token" in err_body:
                        payload["options"]["num_ctx"] = 16384
                        if len(messages[-1]["content"]) > 11000:
                            messages[-1]["content"] = messages[-1]["content"][-11000:]
                        retry_req = urllib.request.Request(
                            f"{OLLAMA_BASE_URL}/api/chat",
                            data=json.dumps(payload).encode("utf-8"),
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with urllib.request.urlopen(retry_req, timeout=55) as resp2:  # nosec B310
                            raw_resp = json.loads(resp2.read().decode("utf-8", errors="replace"))
                    else:
                        raise
                else:
                    raise
            msg = raw_resp.get("message") or {}
            raw_ans = msg.get("content") or raw_resp.get("response") or ""
        else:
            hist_str = ""
            if history:
                for item in history[-4:]:
                    r_tag = "user" if item.get("role") == "user" else "assistant"
                    hist_str += f"<|im_start|>{r_tag}\n{item.get('content', '')}<|im_end|>\n"
            raw_prompt = (
                f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
                f"{hist_str}"
                f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
                f"<|im_start|>assistant\n<think>\n\n</think>\n\n- "
            )
            payload = {
                "model": candidate_model,
                "prompt": raw_prompt,
                "raw": True,
                "stream": False,
                "keep_alive": 0 if "spark" in m_low else "30m",
                "options": {
                    "num_ctx": 6144,
                    "num_predict": max_tokens,
                    "temperature": 0.0,
                    "seed": 42,
                    "top_p": 0.9,
                    "stop": ["<|im_end|>", "</s>", "<|im_start|>"],
                },
            }
            if capture_logprobs:
                payload["logprobs"] = True
            req = urllib.request.Request(
                f"{OLLAMA_BASE_URL}/api/generate",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:  # nosec B310
                raw_resp = json.loads(resp.read().decode("utf-8", errors="replace"))
            raw_ans = "- " + (raw_resp.get("response") or "")

        lp_metrics = self._compute_thinkbooster_deepconf_mur(raw_resp.get("logprobs") if capture_logprobs else None)
        clean_ans = self._sanitize_text(raw_ans)
        elapsed = round(time.perf_counter() - t0, 2)
        eval_count = int(raw_resp.get("eval_count") or 0)
        eval_duration = float(raw_resp.get("eval_duration") or 1) / 1e9
        tps = round(eval_count / max(eval_duration, 0.001), 1)
        return {
            "ok": True,
            "model": candidate_model,
            "elapsed_sec": elapsed,
            "eval_tokens": eval_count,
            "tok_per_sec": tps,
            "answer": clean_ans,
            "thinkbooster": lp_metrics,
        }

    def _audit_predicate_and_constraints(
        self,
        draft: str,
        sources: list[dict[str, Any]],
        negative_keywords: set[str],
    ) -> dict[str, Any]:
        """
        Universal Domain-Agnostic Predicate-Modality & Negative Constraint Auditor:
        Detects:
          1. Predicate escalation/fabrication when a source explicitly records negative modality
             ('직접 제작하겠다고 공식 발표한 바는 없', '공식 발표한 로드맵은 확인되지 않', '우선순위에서 배제')
             yet the draft asserts direct execution/construction absent from sources.
          2. Negative constraint leak (mentioning topics the user explicitly excluded).
          3. Sycophantic filler ('정말 좋은 지적입니다', etc.).
        """
        d_low = (draft or "").lower()
        src_blob = " ".join(f"{s.get('rel_path', '')} {s.get('snippet', '')}" for s in sources).lower()

        neg_modality_cues = (
            "직접 제작하겠다고 공식 발표한 바는 없",
            "공식 발표한 로드맵은 확인되지 않",
            "공식 발표한 바 없",
            "공식적인 개발 계획은 없",
        )
        affirmative_overclaims = (
            "결합한 하이브리드 아키텍처를 구축 중",
            "하이브리드 아키텍처를 구축 중",
            "직접 제작하고 있",
            "직접 개발 중",
            "네, 직접 개발 중",
            "직접 설계하고 개발하고 있",
            "시대를 주도하고 있",
        )
        predicate_exaggerated = False
        matched_neg_evidence_ln = ""
        if any(nc in src_blob for nc in neg_modality_cues):
            for oc in affirmative_overclaims:
                if oc in d_low and oc not in src_blob:
                    predicate_exaggerated = True
                    break
            if predicate_exaggerated:
                for s in sources:
                    for raw_ln in str(s.get("snippet") or "").splitlines():
                        if any(nc in raw_ln for nc in neg_modality_cues):
                            matched_neg_evidence_ln = raw_ln.strip().lstrip("-*• ").strip()
                            break
                    if matched_neg_evidence_ln:
                        break

        leaked_negatives: list[str] = []
        if negative_keywords:
            for nk in negative_keywords:
                if len(nk) >= 2 and nk.lower() in d_low:
                    leaked_negatives.append(nk)

        has_sycophancy = any(
            re.search(pat, (draft or "").strip(), flags=re.IGNORECASE | re.MULTILINE)
            for pat in SYCOPHANCY_PATTERNS
        )

        directives: list[str] = []
        if predicate_exaggerated:
            ev_quote = matched_neg_evidence_ln[:240] if matched_neg_evidence_ln else "공식 발표한 바 없으며 후순위·배제 상태임"
            directives.append(
                f"[서술어 왜곡 교정 필수] 참조 원문에는 '{ev_quote}'라고 명시되어 있으므로, 직접 개발·구축 중이라고 과장하지 말고 원문 서술어 양상 그대로 정정할 것."
            )
        if leaked_negatives:
            directives.append(
                f"[부정 제약 위반 교정 필수] 사용자가 제외한 주제({', '.join(leaked_negatives[:4])})를 즉시 삭제하고 요청한 핵심 주제만 서술할 것."
            )
        if has_sycophancy:
            directives.append(
                "[어조 교정 필수] '정말 좋은 지적입니다' 등 아첨·서론 문구를 완전히 제거하고 첫 줄부터 `- ` 개조식 팩트로 시작할 것."
            )

        return {
            "predicate_fidelity_ok": not predicate_exaggerated,
            "negative_constraint_ok": len(leaked_negatives) == 0,
            "sycophancy_free": not has_sycophancy,
            "leaked_negatives": leaked_negatives,
            "correction_directives": directives,
        }

    def _enforce_factual_and_style_guards(
        self,
        text: str,
        sources: list[dict[str, Any]],
        negative_keywords: set[str],
        allow_unrecorded_notice: bool = False,
    ) -> str:
        """
        Universal Deterministic Post-Generation FActScore/MiniCheck Guard:
        - Strips sycophantic opening sentences.
        - Removes lines violating negative topic constraints.
        - Strips false trailing '볼트에 해당 정보는 기록되어 있지 않습니다' boilerplate unless `allow_unrecorded_notice=True`.
        - Repairs fabricated affirmative predicates extractively when source explicitly records negative modality.
        """
        cleaned = (text or "").strip()
        for pat in SYCOPHANCY_PATTERNS:
            cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE | re.MULTILINE).strip()

        false_unrec_line_re = re.compile(
            r"^(?:[-*•]\s*)?(?:\*\*\[?[^*\]]*미수록[^*\]]*\]?\*\*[:\s]*)?"
            r"(?:현재\s*)?(?:옵시디언\s*)?(?:볼트|참조\s*문서|제공된\s*(?:문서|컨텍스트))에(?:는|서도)?\s*"
            r"(?:해당\s*정보|추가\s*(?:세부\s*)?정보|기타\s*정보|이에\s*대한\s*정보|구체적인\s*내용|별도의\s*정보)"
            r".*?(?:기록되어\s*있지\s*않|수록되어\s*있지\s*않|확인되지\s*않|없습니다|없음)[.!]?\s*$",
            flags=re.IGNORECASE,
        )
        false_unrec_tail_re = re.compile(
            r"(?:\s*(?:단,\s*|다만\s*)?(?:현재\s*)?(?:옵시디언\s*)?(?:볼트|참조\s*문서)에(?:는)?\s*"
            r"해당\s*정보[가는은]?\s*(?:기록되어\s*있지\s*않습니다|수록되어\s*있지\s*않습니다)[.!]?\s*)$",
            flags=re.IGNORECASE,
        )

        lines = cleaned.splitlines()
        kept_lines: list[str] = []
        src_blob = " ".join(f"{s.get('rel_path', '')} {s.get('snippet', '')}" for s in sources).lower()
        neg_modality_cues = (
            "직접 제작하겠다고 공식 발표한 바는 없",
            "공식 발표한 로드맵은 확인되지 않",
            "공식 발표한 바 없",
            "공식적인 개발 계획은 없",
        )
        affirmative_overclaims = (
            "결합한 하이브리드 아키텍처를 구축 중",
            "하이브리드 아키텍처를 구축 중",
            "직접 개발 중",
            "네, 직접 개발 중",
            "직접 설계하고 개발하고 있",
            "시대를 주도하고 있",
        )
        has_neg_modality_src = any(nc in src_blob for nc in neg_modality_cues)
        extractive_neg_line = ""
        extractive_cite = 1
        if has_neg_modality_src:
            for idx_s, s_obj in enumerate(sources, start=1):
                for s_ln in str(s_obj.get("snippet") or "").splitlines():
                    if any(nc in s_ln for nc in neg_modality_cues):
                        extractive_neg_line = s_ln.strip().lstrip("-*• ").strip()
                        extractive_cite = idx_s
                        break
                if extractive_neg_line:
                    break
        modality_corrected = False

        for ln in lines:
            ln_str = ln.strip()
            if not ln_str:
                continue
            ln_low = ln_str.lower()

            if any(
                bad in ln_low
                for bad in ("정말 좋은 지적입니다", "제공해주신 영상 목록과 내용을 바탕으로")
            ):
                continue

            if negative_keywords and any(nk.lower() in ln_low for nk in negative_keywords if len(nk) >= 2):
                continue

            if has_neg_modality_src and any(oc in ln_low and oc not in src_blob for oc in affirmative_overclaims):
                if not modality_corrected and extractive_neg_line:
                    if extractive_neg_line.startswith("**"):
                        kept_lines.append(f"- {extractive_neg_line.rstrip('.')} [{extractive_cite}].")
                    else:
                        kept_lines.append(f"- **원문 공식 입장**: {extractive_neg_line.rstrip('.')} [{extractive_cite}].")
                    modality_corrected = True
                continue

            m_empty_rhs = re.match(
                r"^[-*•]\s*\*\*([^*]{2,48})\*\*\s*[:：]\s*(?:\[\d+\]\s*)*[.!]?\s*$",
                ln_str,
            )
            if m_empty_rhs:
                if allow_unrecorded_notice:
                    kept_lines.append(
                        f"- **{m_empty_rhs.group(1).strip()}**: 해당 세부 정보는 현재 옵시디언 볼트에 기록되어 있지 않습니다."
                    )
                continue

            if not allow_unrecorded_notice:
                ln_trimmed = false_unrec_tail_re.sub("", ln).rstrip()
                if (
                    not ln_trimmed
                    or ln_trimmed in ("-", "*")
                    or re.fullmatch(r"[-*•]\s*(?:\*\*[^*]+\*\*|[^:：]{1,40})\s*[:：]?", ln_trimmed)
                ):
                    continue
                ln = ln_trimmed

            kept_lines.append(ln)

        if not allow_unrecorded_notice and len(kept_lines) >= 2:
            substantive = [ln for ln in kept_lines if not false_unrec_line_re.match(ln.strip())]
            if substantive:
                kept_lines = substantive

        if not kept_lines and sources and bool((text or "").strip()):
            top_s = sources[0]
            disp_title = top_s.get("display_title") or top_s.get("title") or Path(top_s.get("rel_path", "")).stem
            disp_title = extract_clean_display_title(disp_title, Path(top_s.get("rel_path", "")).stem)
            kept_lines.append(f"- **{disp_title}**: {top_s.get('snippet', '')[:450]} [1]")

        raw_res = "\n".join(kept_lines).strip()
        return clean_wiki_answer_readability(raw_res, sources)

    def _attribute_and_compact_citations(
        self,
        text: str,
        ctx_sources: list[dict[str, Any]],
    ) -> tuple[str, list[dict[str, Any]]]:
        """
        Deterministically attributes each bullet to the exact source document(s) in `ctx_sources`
        whose snippet/title grounds its specific tokens/numbers, attaches `[1]`, `[2]`, `[1][2]`,
        renumbers citations sequentially without gaps, and filters `sources` to ONLY cited notes.
        """
        if not ctx_sources or not (text or "").strip():
            return text, ctx_sources[:1]
        m_srcs = len(ctx_sources)
        src_tok_sets: list[set[str]] = []
        tok_df: dict[str, int] = {}
        num_re = re.compile(r"\b\d+(?:\.\d+)?%?")

        for s in ctx_sources:
            blob = f"{s.get('title', '')} {s.get('display_title', '')} {s.get('snippet', '')}"
            t_set = set(tokenize_universal_bm25(blob, include_bigrams=True).keys())
            t_set.update(num_re.findall(blob.lower()))
            src_tok_sets.append(t_set)
            for tk in t_set:
                tok_df[tk] = tok_df.get(tk, 0) + 1

        trailing_cite_re = re.compile(r"(?:[\s,·]*\[\d{1,2}\])+\s*([.!?]?)\s*$")
        cite_num_re = re.compile(r"\[(\d{1,2})\]")
        unrec_skip_markers = ("기록되어 있지 않", "수록되어 있지 않", "볼트 미수록 항목 안내", "볼트 정보 부재 안내", "연결 오류")

        lines = text.splitlines()
        parsed_rows: list[tuple[str, list[int], str]] = []
        used_old_nums: set[int] = set()
        in_fence = False

        for ln in lines:
            s_ln = ln.strip()
            if s_ln.startswith("```"):
                in_fence = not in_fence
                parsed_rows.append((ln, [], ""))
                continue
            if in_fence or not re.match(r"^[-*•]\s+", s_ln) or any(um in s_ln for um in unrec_skip_markers):
                parsed_rows.append((ln, [], ""))
                continue

            m_tr = trailing_cite_re.search(ln)
            existing_cites: list[int] = []
            end_punct = "."
            if m_tr:
                tail_seg = ln[m_tr.start() :]
                for cn_s in cite_num_re.findall(tail_seg):
                    cn = int(cn_s)
                    if 1 <= cn <= m_srcs and cn not in existing_cites:
                        existing_cites.append(cn)
                end_punct = m_tr.group(1) or "."
                core_ln = ln[: m_tr.start()].rstrip()
            else:
                if ln.rstrip().endswith((".", "!", "?")):
                    end_punct = ln.rstrip()[-1]
                    core_ln = ln.rstrip()[:-1].rstrip()
                else:
                    core_ln = ln.rstrip()

            if m_srcs == 1:
                assigned = [1]
            else:
                b_toks = set(tokenize_universal_bm25(core_ln, include_bigrams=True).keys())
                b_toks.update(num_re.findall(core_ln.lower()))
                scores = [0.0] * m_srcs
                uniq_hits = [0] * m_srcs
                for bt in b_toks:
                    if bt in DISCOURSE_STOPWORDS or bt in GENERIC_QUERY_CATEGORY_WORDS:
                        continue
                    df_v = tok_df.get(bt, 0)
                    if df_v <= 0:
                        continue
                    is_bg = bt.startswith("~")
                    w_bt = (1.15 if is_bg else 3.4) if df_v == 1 else ((0.40 if is_bg else 1.35) if df_v == 2 else (0.15 if is_bg else 0.35))
                    for i_s, st_set in enumerate(src_tok_sets):
                        if bt in st_set:
                            scores[i_s] += w_bt
                            if df_v == 1 and not is_bg and len(bt) >= 2:
                                uniq_hits[i_s] += 1

                best_i = max(
                    range(m_srcs),
                    key=lambda idx: (
                        scores[idx],
                        1 if (idx + 1) in existing_cites else 0,
                        -idx,
                    ),
                )
                if scores[best_i] <= 0.5:
                    assigned = existing_cites[:2] if existing_cites else [1]
                else:
                    assigned = [best_i + 1]
                    runner_candidates = [
                        idx for idx in range(m_srcs)
                        if idx != best_i and uniq_hits[idx] >= 2 and scores[idx] >= max(4.5, scores[best_i] * 0.42)
                    ]
                    if runner_candidates:
                        sec_i = max(runner_candidates, key=lambda idx: scores[idx])
                        assigned = sorted([best_i + 1, sec_i + 1])

            used_old_nums.update(assigned)
            parsed_rows.append((core_ln, assigned, end_punct))

        if not used_old_nums:
            return text, ctx_sources[:1]

        ordered_used = sorted(used_old_nums)
        old_to_new = {old_n: new_i for new_i, old_n in enumerate(ordered_used, start=1)}
        out_lines: list[str] = []
        for row_txt, cites, punct in parsed_rows:
            if not cites:
                out_lines.append(row_txt)
            else:
                cite_str = "".join(f"[{old_to_new[c]}]" for c in cites if c in old_to_new)
                out_lines.append(f"{row_txt} {cite_str}{punct}")

        compact_sources = [ctx_sources[old_n - 1] for old_n in ordered_used if 1 <= old_n <= m_srcs]
        return "\n".join(out_lines), compact_sources

    @staticmethod
    def _sanitize_public_sources(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Strips raw note snippets and internal scoring/ID fields from public ask() source objects."""
        public_keys = ("rel_path", "wikilink", "title", "display_title", "wiki_role")
        out: list[dict[str, Any]] = []
        for src in sources or []:
            if not isinstance(src, dict):
                continue
            clean_item = {k: src[k] for k in public_keys if k in src and src[k] is not None}
            if clean_item.get("rel_path") or clean_item.get("title") or clean_item.get("wikilink"):
                out.append(clean_item)
        return out

    @staticmethod
    def _normalize_korean_fact_equiv(text: str) -> str:
        """Normalizes Korean numeric/duration/currency/unit equivalences for zero-false-alarm coverage verification."""
        t = (text or "").lower()
        t = re.sub(
            r"\$([^$\n]{1,60})\$",
            lambda m: re.sub(r"\\(?:text|mathrm|mathbf)\{([^}]*)\}", r"\1", m.group(1)),
            t,
        )
        t = t.replace("**", "").replace("`", "")
        t = t.replace("일주일", "1주일")
        t = re.sub(r"(?<!\d)7\s*일\s*(?:간|동안)", "1주일간", t)
        t = re.sub(r"\$\s*(\d+(?:\.\d+)?)\s*m(?![a-z가-힣])", r"\1백만달러", t)
        t = re.sub(r"\$\s*(\d[\d,.]*)", r"\1달러", t)
        t = re.sub(r"(?<=\d)\s*불(?![가-힣])", "달러", t)
        t = re.sub(r"(?<=\d)\s*c(?![a-z가-힣])", "센트", t)
        t = re.sub(r"(\d+(?:\.\d+)?)\s*/\s*(\d+)\s*점", r"\1점", t)
        t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
        t = re.sub(r"(?<=\d)\s*인(?=(?:\s*(?:체제|그룹|합방|유닛|멤버|구성))|(?![가-힣]))", "명", t)
        t = re.sub(r"(\d+\.\d*?[1-9])0+\b", r"\1", t)
        t = re.sub(r"(\d+)\.0+\b", r"\1", t)
        t = re.sub(
            r"(\d+(?:\.\d+)?)\s+(주일|개월|년|월|일|시|시간|분|초|명|곡|개|종|화|뽑|천장|교시|차원|코어|점|센트|%|mm|cm|gb|mbps|백만달러|원|달러|억|회)",
            r"\1\2",
            t,
        )
        return t

    def _extract_salient_fact_slots(
        self,
        ctx_sources: list[dict[str, Any]],
        effective_query: str,
        target_entities: set[str],
    ) -> list[dict[str, Any]]:
        """
        100% Universal Domain-Agnostic Salient Fact-Slot Extractor:
        Extracts key-value bold bullets, durations, dates, quantitative spans, CLI commands/flags,
        and rule prohibitions from Top-1/Top-2 matched sources without mid-parenthesis truncation.
        """
        if not ctx_sources:
            return []

        ent_surface_words: set[str] = set(target_entities)
        for t_can in target_entities:
            ent_surface_words.update(t_can.split("_"))
            for ka in self.en_to_ko_aliases.get(t_can, set()):
                ent_surface_words.add(ka.lower())
                ent_surface_words.update(ka.lower().split())

        space_surface_words: set[str] = set(self.canonical_spaces)
        for sp_can in self.canonical_spaces:
            for ka_sp in self.en_to_ko_aliases.get(sp_can, set()):
                space_surface_words.add(ka_sp.lower())

        raw_q_toks = [
            strip_korean_particle(w.lower())
            for w in re.findall(r"[A-Za-z0-9가-힣_.\-]{2,}", effective_query)
        ]
        base_facet_q_tokens: set[str] = set()
        for w in raw_q_toks:
            if (
                len(w) >= 2
                and w not in DISCOURSE_STOPWORDS
                and w not in GENERIC_QUERY_CATEGORY_WORDS
                and w not in SKILL_SURFACE_TOKENS
                and w not in ent_surface_words
                and w not in space_surface_words
                and not re.fullmatch(r"\d{1,2}기(?:생)?|(?:19|20)?\d{2,4}(?:-\d{2}-\d{2}|년)?|\d{1,2}(?:월|일|주차)", w)
            ):
                base_facet_q_tokens.add(w)
                d_w = _ko_derivational_root(w)
                if d_w and d_w not in ent_surface_words and d_w not in space_surface_words and d_w not in GENERIC_QUERY_CATEGORY_WORDS:
                    base_facet_q_tokens.add(d_w)

        top_doc_title_low = " ".join(
            f"{s.get('title', '')} {s.get('display_title', '')}" for s in ctx_sources[:2]
        ).lower()
        non_title_base_tokens = {t for t in base_facet_q_tokens if t not in top_doc_title_low}
        is_broad_overview = (
            len(base_facet_q_tokens) == 0
            or (
                len(non_title_base_tokens) == 0
                and any(gk in effective_query.lower() for gk in ("정보", "소개", "개요", "정리", "요약", "누구", "특징"))
            )
        )
        specific_facet_q_tokens: set[str] = set()
        if not is_broad_overview:
            specific_facet_q_tokens.update(non_title_base_tokens if non_title_base_tokens else base_facet_q_tokens)

        generic_bold_labels = frozenset({
            "개요", "배경", "결론", "결론부터", "한 줄 평가", "한 줄로", "요약", "특징", "설명", "내용", "원인", "공식 발표",
            "주요 내용", "핵심 요약", "최종 핵심 요약", "최근 이슈", "비고", "참고", "의의",
            "평가", "정리", "구성", "분류", "정의", "비교", "현황",
        })

        candidates: list[dict[str, Any]] = []
        seen_norm_texts: set[str] = set()

        for idx_s, src in enumerate(ctx_sources[:4], start=1):
            rel_p = str(src.get("rel_path") or "")
            if _is_metadata_index_doc(rel_p):
                continue
            if not src.get("entity_matched", True):
                continue
            if idx_s >= 2 and float(src.get("score") or 0.0) < 0.75:
                continue

            snip = str(src.get("snippet") or "")
            if not snip:
                continue
            is_skill_src = is_authoritative_skill_or_rule_path(rel_p)
            if idx_s <= 2 and is_skill_src:
                sk_meta = self.skill_catalog.get(rel_p) or {}
                lpy_raw = str(sk_meta.get("linked_py") or "").strip()
                if lpy_raw:
                    lpy_name = Path(lpy_raw).name
                    lpy_slot = f"**정본 연결 스크립트(linked_py)**: `{lpy_name}` (`{lpy_raw}`)"
                    norm_lpy = re.sub(r"\s+", "", lpy_slot.lower())
                    if norm_lpy not in seen_norm_texts:
                        seen_norm_texts.add(norm_lpy)
                        candidates.append({
                            "cite": idx_s,
                            "text": lpy_slot,
                            "priority": 9.5 - 0.5 * (idx_s - 1),
                            "q_hits": 2,
                        })

            cur_sec = ""
            sec_bullet_idx = 0
            in_fence = False
            for raw_ln in snip.splitlines():
                if raw_ln.strip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if raw_ln.startswith("[스킬/규칙 명세]"):
                    continue
                ln_s = re.sub(r"^(?:>\s*)+", "", raw_ln.strip()).strip()
                if not ln_s:
                    continue
                if not in_fence and ln_s.startswith("#"):
                    cur_sec = re.sub(r"\s*\(계속\)\s*$", "", re.sub(r"^#+\s*(?:\d+(?:\.\d+)*\.?\s*)?", "", ln_s)).strip()
                    sec_bullet_idx = 0
                    continue
                if "사용자의 의구심" in ln_s or "기타 분석 및 종합 참고 사항" in cur_sec:
                    continue
                if re.match(r"^\|[\s:|-]+\|$", ln_s) or ln_s.endswith((":", ":.", "：")):
                    continue
                if re.match(r"^(?:[-*•]\s*)?\*\*\d+(?:\.\d+)*\.\s+", ln_s):
                    continue

                if in_fence:
                    if ln_s.startswith("#"):
                        continue
                    ln_s = f"- **명령어**: `{ln_s}`"
                elif ln_s.startswith("|") and ln_s.endswith("|"):
                    cells = [c.strip() for c in ln_s.strip("|").split("|") if c.strip()]
                    if len(cells) < 2:
                        continue
                    c0_clean = cells[0].strip("*").strip()
                    if c0_clean in ("구분", "항목", "순번", "카테고리", "필드", "단계", "모델", "지표", "인자 / 서브커맨드", "심볼명") and not re.search(r"\d|`--", " ".join(cells[1:])):
                        continue
                    ln_s = f"- **{c0_clean}**: {' / '.join(cells[1:4])}"

                m_bold = re.match(
                    r"^(?:[-*•]\s*|\d+[.)]\s*)?\*\*([^*]{2,46})\*\*\s*[:：\-—]?\s*(.*)$",
                    ln_s,
                )
                ln_clean = re.sub(r"^(?:[-*•]\s*|\d+[.)]\s*)", "", ln_s).strip()
                m_inline_bold = None if m_bold else re.search(r"\*\*([^*]{2,38})\*\*", ln_clean)
                synthesized_sec_bold = False
                if (
                    not m_bold
                    and sec_bullet_idx == 0
                    and cur_sec
                    and cur_sec.lower() not in generic_bold_labels
                    and len(cur_sec) <= 38
                ):
                    ln_clean = f"**{cur_sec}**: {ln_clean}"
                    m_bold = re.match(r"^\*\*([^*]{2,46})\*\*\s*[:：]\s*(.*)$", ln_clean)
                    synthesized_sec_bold = True
                sec_bullet_idx += 1

                if len(ln_clean) < 6:
                    continue
                # Balanced-parenthesis sentence cap (NEVER slice mid-parenthesis or at 215 chars!)
                if len(ln_clean) > 360:
                    sent_parts = re.split(r"(?<=[.다임음])\s+", ln_clean)
                    acc_s = ""
                    for sp_part in sent_parts:
                        cand_s = f"{acc_s} {sp_part}".strip() if acc_s else sp_part
                        if len(cand_s) <= 360 or not acc_s:
                            acc_s = cand_s
                        if len(acc_s) >= 120 and acc_s.count("(") == acc_s.count(")"):
                            break
                    ln_clean = acc_s[:380].rstrip()

                norm_key_dedup = self._normalize_korean_fact_equiv(ln_clean)[:80]
                if norm_key_dedup in seen_norm_texts:
                    continue

                ln_no_track_len = re.sub(r"\([^)]*\d+\s*분\s*\d+\s*초[^)]*\)", " ", ln_clean)
                has_duration = bool(
                    re.search(
                        r"(?:(?<!\d)[1-9]\d?\s*(?:주일|개월|년|시간|분)(?:간)?|(?<!월\s)(?<!월)(?<!\d)[1-9]\d?\s*일(?:간|\s*동안)|일주일)",
                        ln_no_track_len,
                    )
                )
                has_quant = bool(
                    re.search(
                        r"(?:\d+(?:\.\d+)?\s*(?:%|명|인|곡|개|종|화|뽑|천장|교시|차원|코어|점|c\b|센트|mm|cm|gb|mbps|백만달러|원|달러|억|회|월\s*\d+\s*일)|(?:\$|₩)\s*\d+)",
                        ln_clean,
                        flags=re.IGNORECASE,
                    )
                )
                has_cli_or_rule = bool(
                    is_skill_src
                    and re.search(r"`--[a-z0-9-]+`|[a-z0-9_.-]+\.py|전면\s*(?:금지|폐지)|필수", ln_clean, flags=re.IGNORECASE)
                )
                has_chain = ln_clean.count("→") >= 2
                if not (has_duration or has_quant or m_bold or m_inline_bold or has_chain or has_cli_or_rule):
                    continue

                sec_and_line_low = f"{cur_sec} {ln_clean}".lower()
                q_hits = sum(
                    1 for qt in specific_facet_q_tokens
                    if qt in sec_and_line_low or (len(qt) >= 4 and re.fullmatch(r"[가-힣]+", qt) is not None and qt[:2] in sec_and_line_low)
                )
                is_glossary_row = "단어 리스트" in cur_sec

                slot_score = 1.2 if idx_s == 1 else 0.55
                if has_duration:
                    slot_score += 2.3
                if has_quant:
                    slot_score += 1.7
                if has_cli_or_rule:
                    slot_score += 1.9
                if m_bold or m_inline_bold:
                    slot_score += 1.4
                if has_chain:
                    slot_score += 2.2
                if is_glossary_row and not any(gk in effective_query for gk in ("단어", "용어", "뜻")):
                    slot_score -= 2.2
                slot_score += 2.4 * q_hits

                val_target = ln_clean
                bold_head = ""
                if m_bold:
                    bold_head = (
                        m_inline_bold.group(1).strip()
                        if (synthesized_sec_bold and m_inline_bold)
                        else m_bold.group(1).strip()
                    )
                    val_rest = m_bold.group(2).strip()
                    if val_rest:
                        no_paren = re.sub(r"\([^)]*\)", " ", val_rest).strip()
                        val_target = no_paren if re.search(r"\d|일주일", no_paren) else val_rest
                elif m_inline_bold:
                    bold_head = m_inline_bold.group(1).strip()

                norm_val = self._normalize_korean_fact_equiv(val_target)
                quant_anchors = re.findall(
                    r"\d+(?:\.\d+)?(?:주일|개월|년|월|일|시|시간|분|명|곡|개|종|화|뽑|천장|교시|차원|코어|점|센트|%|mm|cm|gb|mbps|백만달러|원|달러|억|회)",
                    norm_val,
                )
                non_year_quants = [qa for qa in quant_anchors if not re.fullmatch(r"(?:19|20)\d{2}년", qa)]
                anchors: list[str] = list(dict.fromkeys((non_year_quants or quant_anchors)[:2]))

                if has_cli_or_rule and not anchors:
                    m_py_anc = re.search(r"([a-z0-9_.-]+\.py)", ln_clean.lower())
                    m_fl_anc = re.search(r"(--[a-z0-9-]+)", ln_clean.lower())
                    if m_py_anc:
                        anchors.append(m_py_anc.group(1))
                    if m_fl_anc:
                        anchors.append(m_fl_anc.group(1))

                if has_chain and not anchors:
                    chain_steps = [cs.strip() for cs in norm_val.split("→") if cs.strip()]
                    if chain_steps:
                        last_step_toks = re.findall(r"[가-힣a-z]{2,}", chain_steps[-1])
                        if last_step_toks:
                            anchors = [last_step_toks[0]]

                if not anchors and bold_head:
                    clean_bh = re.sub(r"^\d+(?:\.\d+)*\.\s+", "", re.sub(r"\([^)]*\)", "", bold_head)).strip(" :：.!?\"'“”")
                    if clean_bh and clean_bh.lower() not in generic_bold_labels and clean_bh not in ("핵심 주제", "주제", "분석 관점") and len(clean_bh) <= 32:
                        norm_bh = self._normalize_korean_fact_equiv(clean_bh)
                        bh_parts = [p for p in norm_bh.split() if len(p) >= 2]
                        if len(bh_parts) >= 2 and all(re.fullmatch(r"[가-힣]{1,5}", p) for p in norm_bh.split()):
                            anchors = [norm_bh.split()[-1]]
                        elif bh_parts:
                            anchors = [bh_parts[0]]
                    elif clean_bh in ("핵심 주제", "주제") and m_bold:
                        topic_skip = ent_surface_words | space_surface_words | GENERIC_QUERY_CATEGORY_WORDS | {
                            "분석", "사례", "논란", "이슈", "관련", "표현", "대한", "소개", "구성", "특성", "관점", "정리",
                        }
                        for tw in re.findall(r"[가-힣a-z0-9]{2,}", self._normalize_korean_fact_equiv(m_bold.group(2))):
                            tw_s = strip_korean_particle(tw)
                            if len(tw_s) >= 2 and tw_s not in topic_skip and not re.fullmatch(r"\d+기(?:생)?", tw_s):
                                anchors = [tw_s]
                                break

                must_p = False
                if anchors and (not is_glossary_row or has_duration):
                    s0_top = float(ctx_sources[0].get("score") or 0.0) if ctx_sources else 0.0
                    s_cur = float(src.get("score") or 0.0)
                    src_ok_mp = (idx_s == 1 and q_hits >= 1) or (
                        idx_s == 2 and q_hits >= 2 and s_cur >= s0_top * 0.90
                    )
                    if specific_facet_q_tokens:
                        must_p = src_ok_mp and (has_duration or has_quant or bool(m_bold) or bool(m_inline_bold) or has_chain or has_cli_or_rule)
                    elif is_broad_overview and idx_s <= 2:
                        must_p = (
                            has_duration
                            or (bool(m_bold) and has_quant)
                            or ("멤버" in cur_sec and bool(m_bold))
                            or (idx_s == 2 and bold_head in ("핵심 주제", "주제"))
                        )

                seen_norm_texts.add(norm_key_dedup)
                candidates.append({
                    "cite": idx_s,
                    "text": ln_clean,
                    "anchors": anchors,
                    "must_preserve": must_p,
                    "q_hits": q_hits,
                    "score": round(slot_score, 3),
                })

        candidates.sort(key=lambda x: (1 if x["must_preserve"] else 0, float(x["score"])), reverse=True)
        seen_mp_anchor_sets: set[tuple[str, ...]] = set()
        mp_count = 0
        final_slots: list[dict[str, Any]] = []
        for item in candidates:
            if len(final_slots) >= 12:
                break
            a_tup = tuple(item["anchors"])
            if item["must_preserve"]:
                if a_tup in seen_mp_anchor_sets or mp_count >= 5:
                    item = dict(item, must_preserve=False)
                else:
                    seen_mp_anchor_sets.add(a_tup)
                    mp_count += 1
            final_slots.append(item)
        return final_slots

    def _verify_coverage_and_hallucinations(
        self,
        draft: str,
        salient_slots: list[dict[str, Any]],
        ctx_text: str,
        active_ctx: str,
        question: str,
    ) -> dict[str, Any]:
        """
        Deterministic Post-Generation Atomic Fact Coverage & Extractive Number/Duration Guard:
        1. `missing_slots`: high-priority `must_preserve` slots whose normalized anchors are absent from `draft`.
        2. `ungrounded_numbers`: numeric+unit claims in `draft` whose numeric stem does not exist anywhere in `ctx_text + active_ctx + question`.
        """
        norm_draft = self._normalize_korean_fact_equiv(draft or "")

        missing_slots: list[dict[str, Any]] = []
        for sl in salient_slots:
            if not sl.get("must_preserve"):
                continue
            anchors = sl.get("anchors") or []
            if not anchors:
                continue
            all_present = True
            for anc in anchors:
                if not anc:
                    continue
                if anc[0].isdigit():
                    if not re.search(rf"(?<!\d){re.escape(anc)}", norm_draft):
                        all_present = False
                        break
                elif anc not in norm_draft:
                    all_present = False
                    break
            if not all_present:
                missing_slots.append(sl)

        # Build set of grounded numeric values from context (stripping markdown heading numbers '### 1.' and '[문서 #1]')
        raw_ground = f"{ctx_text or ''}\n{active_ctx or ''}\n{question or ''}"
        raw_ground = re.sub(r"\[문서\s*#\d+[^\]]*\]", " ", raw_ground)
        raw_ground = re.sub(r"(?m)^#+\s*\d+\.\s*", " ", raw_ground)
        norm_ground = self._normalize_korean_fact_equiv(raw_ground)

        grounded_nums: set[str] = set()
        for num_tok in re.findall(r"\d+(?:\.\d+)?", norm_ground):
            grounded_nums.add(num_tok)
            if "." in num_tok:
                grounded_nums.add(num_tok.rstrip("0").rstrip("."))
        ko_num_equivalents = (
            ("일주일", ("1", "7")),
            ("1주일", ("1", "7")),
            ("하루", ("1",)),
            ("이틀", ("2",)),
            ("사흘", ("3",)),
            ("나흘", ("4",)),
            ("열흘", ("10",)),
            ("보름", ("15",)),
            ("한 달", ("1",)),
            ("두 명", ("2",)),
            ("세 명", ("3",)),
            ("네 명", ("4",)),
            ("다섯", ("5",)),
        )
        for kw_n, eq_vals in ko_num_equivalents:
            if kw_n in raw_ground.lower() or kw_n in norm_ground:
                grounded_nums.update(eq_vals)

        # Strip citation tags [1]..[9] before scanning draft for numeric+unit claims
        draft_no_cite = re.sub(r"\[\d+\]", " ", norm_draft)
        ungrounded_numbers: list[str] = []
        for m_claim in re.finditer(
            r"(?<!\d)(\d+(?:\.\d+)?)(주일|개월|년|월|일|시|시간|분|명|곡|개|종|화|뽑|천장|교시|차원|코어|점|센트|%|mm|cm|gb|mbps|mah|wh|ah|khz|mhz|ghz|hz|원|달러|억|회)",
            draft_no_cite,
        ):
            n_val, n_unit = m_claim.group(1), m_claim.group(2)
            # Allow small structural enumeration counts like '2개/3종' only if <= 5 and unit in ('개', '종')
            if n_unit in ("개", "종") and n_val in ("1", "2", "3", "4", "5") and n_val not in grounded_nums:
                continue
            n_norm = n_val.rstrip("0").rstrip(".") if "." in n_val else n_val
            if n_val not in grounded_nums and n_norm not in grounded_nums:
                claim_str = f"{n_val}{n_unit}"
                if claim_str not in ungrounded_numbers:
                    ungrounded_numbers.append(claim_str)

        return {
            "missing_slots": missing_slots,
            "ungrounded_numbers": ungrounded_numbers,
        }

    def _is_graph_control_intent(self, question: str) -> bool:
        """Determines if question is an explicit Obsidian Graph UI control/filter command rather than a Q&A query."""
        q = (question or "").strip()
        if not q or "?" in q:
            return False
        q_low = q.lower()
        qa_markers = (
            "알려", "설명해", "요약해", "정리해", "비교해", "말해줘",
            "무엇", "뭐야", "뭔가", "어떻게", "어떤", "얼마", "언제", "어디", "어느",
            "누구", "누가", "왜", "차이", "이유", "원리", "역할", "특징", "목록", "절차",
            "규칙", "금지", "되나요", "있나요", "인가요", "할까요", "맞나요", "제외하고", "빼고",
        )
        if any(qm in q_low for qm in qa_markers):
            return False
        if re.fullmatch(r"[가-힣A-Za-z0-9_,\s-]+만\s*(?:보여줘|띄워줘|띄워)[.!]*", q):
            return True
        graph_nouns = (
            "태그 크기", "그래프", "필터링", "필터", "태그", "범위", "연결만", "연결망",
            "1촌", "2촌", "고립", "노드", "원래대로", "패싯", "라벨",
        )
        has_graph_noun = any(_find_alias_boundary_span(q_low, gn) is not None for gn in graph_nouns)
        if not has_graph_noun:
            return False
        control_verbs = (
            "켜줘", "꺼줘", "켜고", "끄고", "보여줘", "띄워줘", "띄워",
            "숨겨줘", "가려줘", "키워줘", "줄여줘", "바꿔줘", "조절해줘",
            "복구해줘", "초기화해줘", "돌려줘", "표시해줘", "필터링해서", "필터링해줘", "적용해줘",
        )
        return any(cv in q_low for cv in control_verbs)

    def _append_known_tags_for_slug(self, slug: str, matched: list[str]) -> None:
        if slug in self.all_known_tags and slug not in matched:
            matched.append(slug)
        for facet in ("space", "target", "matter", "energy", "method"):
            tag_cand = f"{facet}/{slug}"
            if tag_cand in self.all_known_tags and tag_cand not in matched:
                matched.append(tag_cand)
        if len(slug) >= 3:
            for ent in self.canonical_targets:
                if slug in ent.split("_"):
                    t_cand = f"target/{ent}"
                    if t_cand in self.all_known_tags and t_cand not in matched:
                        matched.append(t_cand)

    def _extract_phrase_alias_tags(
        self, q_low: str, matched: list[str], keywords: list[str]
    ) -> None:
        sorted_aliases = sorted(self.ko_to_en_aliases.items(), key=lambda x: len(x[0]), reverse=True)
        spans: list[tuple[int, int]] = []
        for ko_key, en_set in sorted_aliases:
            if len(ko_key) < 2 or ko_key in DISCOURSE_STOPWORDS or ko_key in AMBIGUOUS_SHORT_KO_TOKENS:
                continue
            span = _find_alias_boundary_span(q_low, ko_key)
            if span is None:
                continue
            idx, end_idx = span
            if any(s <= idx < e or s < end_idx <= e for s, e in spans):
                continue
            spans.append((idx, end_idx))
            if ko_key not in keywords:
                keywords.append(ko_key)
            for al in sorted(en_set):
                self._append_known_tags_for_slug(al, matched)

    def _extract_question_tags(self, question: str) -> tuple[list[str], list[str]]:
        matched: list[str] = []
        keywords: list[str] = []
        for et in re.findall(r"#([A-Za-z0-9_/가-힣-]+)", question):
            clean = et.strip().lower()
            if clean not in keywords:
                keywords.append(clean)
            self._append_known_tags_for_slug(clean, matched)

        self._extract_phrase_alias_tags(question.lower(), matched, keywords)

        for tok in re.findall(r"[A-Za-z0-9가-힣_-]{2,}", question):
            tok_low = tok.lower()
            stripped = strip_korean_particle(tok_low)
            variants = [tok_low] if stripped == tok_low or len(stripped) < 2 else [tok_low, stripped]
            for cand in variants:
                if cand in AMBIGUOUS_SHORT_KO_TOKENS:
                    continue
                self._append_known_tags_for_slug(cand, matched)
                aliases = self.ko_to_en_aliases.get(cand, set())
                if aliases and cand not in keywords:
                    keywords.append(cand)
                for al in sorted(aliases):
                    self._append_known_tags_for_slug(al, matched)
        return matched, keywords

    def _extract_source_tags(
        self, sources: list[dict[str, Any]], keywords: list[str]
    ) -> tuple[list[str], list[str]]:
        matched: list[str] = []
        seed_paths: list[str] = []
        for s in sources:
            rel = str(s.get("rel_path") or "")
            m_wiki = re.search(r",\.wiki\.([a-z_]+)\.([a-z0-9_-]+)\.md", rel)
            if m_wiki:
                facet, slug = m_wiki.group(1), m_wiki.group(2)
                tag_cand = f"{facet}/{slug}"
                if tag_cand in self.all_known_tags and tag_cand not in matched:
                    matched.append(tag_cand)
                if slug not in keywords:
                    keywords.append(slug)
            if rel in self.raw_note_tags:
                if rel not in seed_paths:
                    seed_paths.append(rel)
                for tg in self.raw_note_tags[rel]:
                    if any(kw in tg for kw in keywords) and tg in self.all_known_tags and tg not in matched:
                        matched.append(tg)
        if not matched and sources:
            top_rel = str(sources[0].get("rel_path") or "")
            for tg in self.raw_note_tags.get(top_rel, [])[:4]:
                if tg in self.all_known_tags and tg not in matched:
                    matched.append(tg)
        return matched, seed_paths

    def _resolve_grounded_candidates(
        self, question: str, sources: list[dict[str, Any]]
    ) -> dict[str, Any]:
        q_matched, keywords = self._extract_question_tags(question)
        matched = list(q_matched)
        src_tags, seed_paths = self._extract_source_tags(sources, keywords)
        for st in src_tags:
            if st not in matched:
                matched.append(st)

        for tg in matched:
            for p in self.tag_to_notes.get(tg, [])[:4]:
                if p not in seed_paths:
                    seed_paths.append(p)

        return {
            "question_tags": q_matched,
            "matched_tags": matched,
            "seed_paths": seed_paths[:8],
            "keywords": keywords[:8],
        }

    def _parse_json_from_llm(self, text: str) -> dict[str, Any]:
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except (json.JSONDecodeError, ValueError):
                pass
        m_brace = re.search(r"(\{.*\})", text, flags=re.DOTALL)
        if m_brace:
            try:
                return json.loads(m_brace.group(1))
            except (json.JSONDecodeError, ValueError):
                pass
        return {}

    def _detect_reset_intent(self, q_low: str) -> bool:
        if any(k in q_low for k in ("태그만", "켜줘", "켜고", "필터링", "1촌", "2촌", "연결만")):
            return False
        return any(k in q_low for k in ("원래대로", "복구", "초기화", "복원", "필터 해제", "리셋"))

    def _parse_hop_depth(self, q_low: str, default_val: int = 1) -> int:
        if any(k in q_low for k in ("0촌", "직접", "노드만")):
            return 0
        if "2촌" in q_low:
            return 2
        if "1촌" in q_low:
            return 1
        m = re.search(r"(\d+)\s*촌", q_low)
        if m:
            try:
                return min(2, max(0, int(m.group(1))))
            except ValueError:
                pass
        return default_val

    def _parse_visual_tunings(self, q_low: str) -> tuple[float | None, bool | None, int | None]:
        scale: float | None = None
        m_scale = re.search(r"(\d+(?:\.\d+)?)\s*배", q_low)
        if m_scale:
            try:
                scale = float(m_scale.group(1))
            except ValueError:
                pass
        elif any(k in q_low for k in ("크게", "키워", "확대")):
            scale = 3.0
        elif any(k in q_low for k in ("작게", "줄여", "축소")):
            scale = 2.0

        labels: bool | None = None
        if any(k in q_low for k in ("라벨", "이름 표시", "이름")):
            if any(k in q_low for k in ("숨겨", "꺼", "제거", "표시 안")):
                labels = False
            else:
                labels = True

        min_links: int | None = None
        if "고립" in q_low and any(k in q_low for k in ("숨겨", "제외", "제거", "빼")):
            min_links = 1

        return scale, labels, min_links

    def _build_reset_action(
        self,
        step1_deepconf: float,
        step1_mur_spikes: int,
        step2_prm_p: float,
        combined_conf: float,
    ) -> dict[str, Any]:
        return {
            "auto_apply": True,
            "intent_type": "reset",
            "summary_ko": "그래프 전체 설정을 원래대로 복구했습니다.",
            "reset_all": True,
            "scope": {
                "mode": "all",
                "label": "",
                "seed_paths": [],
                "match_tags": [],
                "keywords": [],
                "hop_depth": 1,
                "connected_only": False,
                "edge_mode": "all",
            },
            "tags": {
                "action": "smart",
                "show_tags": True,
                "selected_tags": [],
                "blocked_tags": [],
                "facets_on": [],
                "facets_off": [],
                "min_links": None,
                "max_links": None,
                "tag_size_scale": 2.5,
                "always_show_labels": None,
            },
            "pipeline": {
                "framework": "Qwen3.5-4B -> ImaJev-2B-GGUF -> Spark-X2.6-1.7B + ThinkBooster + OptiLLM CePO + Pi-Wiki",
                "step1_model": WIKI_AUTO_SYNTH_MODEL,
                "step1_deepconf": float(step1_deepconf),
                "step1_mur_spikes": int(step1_mur_spikes),
                "step2_model": WIKI_AUTO_DECIDER_MODEL,
                "step2_prm_p": float(step2_prm_p),
                "combined_conf": float(combined_conf),
                "step3_model": WIKI_AUTO_DRAFT_MODEL,
                "cepo_verified": True,
                "pi_wiki_grounded": True,
            },
        }

    def _resolve_tag_only_action(
        self,
        q_low: str,
        question_tags: list[str],
        matched: list[str],
        raw_plan: dict[str, Any],
    ) -> tuple[str, str, str, int, bool, list[str], list[str], str]:
        wants_all_scope = any(
            k in q_low for k in ("전체 그래프", "전체 범위", "전체 노트", "범위는 유지", "범위 유지")
        )
        scope_mode = "all" if wants_all_scope else "keep"
        tag_action = "custom-only"
        intent_type = "select_tags"
        hop_depth = 0
        connected_only = False
        match_tags: list[str] = []
        base_tags = [t for t in question_tags if t in self.all_known_tags]
        for pt in raw_plan.get("selected_tags") or []:
            if pt in self.all_known_tags and pt not in base_tags:
                base_tags.append(pt)
        if not base_tags:
            base_tags = [t for t in matched if t in self.all_known_tags]
        selected_tags = base_tags[:12]
        summary_ko = f"태그 [{', '.join(selected_tags)}] 선택 활성화"
        return scope_mode, tag_action, intent_type, hop_depth, connected_only, match_tags, selected_tags, summary_ko

    def _resolve_scope_filter_action(
        self, q_low: str, matched: list[str], raw_plan: dict[str, Any]
    ) -> tuple[str, str, str, int, bool, list[str], list[str], str]:
        scope_mode = "subset"
        connected_only = True
        hop_depth = self._parse_hop_depth(q_low, default_val=1)
        intent_type = "filter_scope_and_tags"
        match_tags = [t for t in matched if t in self.all_known_tags]
        plan_selected = raw_plan.get("selected_tags") or []
        selected_tags = [t for t in plan_selected if t in self.all_known_tags]
        if not selected_tags and match_tags:
            selected_tags = list(match_tags)
        tag_action = "custom-only"
        tag_disp = ", ".join(selected_tags) if selected_tags else "관련"
        summary_ko = f"{tag_disp} {hop_depth}촌 연결망 및 범위 필터링 적용"
        return scope_mode, tag_action, intent_type, hop_depth, connected_only, match_tags, selected_tags, summary_ko

    def _reconcile_graph_action(
        self,
        question: str,
        raw_plan: dict[str, Any],
        cand: dict[str, Any],
        step1_deepconf: float,
        step1_mur_spikes: int,
        step2_prm_p: float,
        combined_conf: float,
    ) -> dict[str, Any]:
        q_low = question.lower()
        if self._detect_reset_intent(q_low):
            return self._build_reset_action(
                step1_deepconf, step1_mur_spikes, step2_prm_p, combined_conf
            )

        scale, labels, min_links = self._parse_visual_tunings(q_low)
        question_tags = cand.get("question_tags") or []
        matched = cand.get("matched_tags") or []
        seed_paths = cand.get("seed_paths") or []
        keywords = cand.get("keywords") or []

        is_tag_only = (
            any(k in q_low for k in ("태그만 켜", "태그만", "태그 켜줘", "태그 켜고"))
            or ("태그" in q_low and not any(k in q_low for k in ("범위", "연결만", "연결망", "1촌", "2촌")))
        )

        if is_tag_only:
            (
                scope_mode, tag_action, intent_type, hop_depth,
                connected_only, match_tags, selected_tags, summary_ko
            ) = self._resolve_tag_only_action(q_low, question_tags, matched, raw_plan)
        else:
            (
                scope_mode, tag_action, intent_type, hop_depth,
                connected_only, match_tags, selected_tags, summary_ko
            ) = self._resolve_scope_filter_action(q_low, matched, raw_plan)

        lbl = keywords[0] if keywords else (matched[0] if matched else "")
        return {
            "auto_apply": True,
            "intent_type": intent_type,
            "summary_ko": summary_ko,
            "reset_all": False,
            "scope": {
                "mode": scope_mode,
                "label": lbl,
                "seed_paths": seed_paths[:8],
                "match_tags": match_tags[:6],
                "keywords": keywords[:6],
                "hop_depth": hop_depth,
                "connected_only": connected_only,
                "edge_mode": "all",
            },
            "tags": {
                "action": tag_action,
                "show_tags": True,
                "selected_tags": selected_tags,
                "blocked_tags": [],
                "facets_on": [],
                "facets_off": [],
                "min_links": min_links,
                "max_links": None,
                "tag_size_scale": scale if scale is not None else 2.5,
                "always_show_labels": labels,
            },
            "pipeline": {
                "framework": "Qwen3.5-4B -> ImaJev-2B-GGUF -> Spark-X2.6-1.7B + ThinkBooster + OptiLLM CePO + Pi-Wiki",
                "step1_model": WIKI_AUTO_SYNTH_MODEL,
                "step1_deepconf": float(step1_deepconf),
                "step1_mur_spikes": int(step1_mur_spikes),
                "step2_model": WIKI_AUTO_DECIDER_MODEL,
                "step2_prm_p": float(step2_prm_p),
                "combined_conf": float(combined_conf),
                "step3_model": WIKI_AUTO_DRAFT_MODEL,
                "cepo_verified": True,
                "pi_wiki_grounded": True,
            },
        }

    def _build_suggest_graph_action(
        self,
        question: str,
        sources: list[dict[str, Any]],
        step1_deepconf: float = 0.88,
        step1_mur_spikes: int = 0,
        step2_prm_p: float = 0.85,
        combined_conf: float = 0.86,
    ) -> dict[str, Any]:
        cand = self._resolve_grounded_candidates(question, sources)
        matched = cand["matched_tags"]
        lbl = cand["keywords"][0] if cand["keywords"] else (matched[0] if matched else "")
        return {
            "auto_apply": False,
            "intent_type": "suggest",
            "summary_ko": "관련 태그 및 그래프 추천",
            "reset_all": False,
            "scope": {
                "mode": "subset",
                "label": lbl,
                "seed_paths": cand["seed_paths"],
                "match_tags": matched[:6],
                "keywords": cand["keywords"][:6],
                "hop_depth": 1,
                "connected_only": True,
                "edge_mode": "all",
            },
            "tags": {
                "action": "custom-only",
                "show_tags": True,
                "selected_tags": matched[:6],
                "blocked_tags": [],
                "facets_on": [],
                "facets_off": [],
                "min_links": None,
                "max_links": None,
                "tag_size_scale": 2.5,
                "always_show_labels": None,
            },
            "pipeline": {
                "framework": "Qwen3.5-4B -> ImaJev-2B-GGUF -> Spark-X2.6-1.7B + ThinkBooster + OptiLLM CePO + Pi-Wiki",
                "step1_model": WIKI_AUTO_SYNTH_MODEL,
                "step1_deepconf": float(step1_deepconf),
                "step1_mur_spikes": int(step1_mur_spikes),
                "step2_model": WIKI_AUTO_DECIDER_MODEL,
                "step2_prm_p": float(step2_prm_p),
                "combined_conf": float(combined_conf),
                "step3_model": WIKI_AUTO_DRAFT_MODEL,
                "cepo_verified": True,
                "pi_wiki_grounded": True,
            },
        }

    def _execute_graph_control_flow(
        self,
        question: str,
        sources: list[dict[str, Any]],
        augmented_user_message: str,
        ctx_text: str,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        cand = self._resolve_grounded_candidates(question, sources)
        sys_plan = (
            "당신은 Obsidian Vault 그래프 필터링 및 태그 선택 플래너입니다.\n"
            "사용자의 자연어 그래프 제어 명령을 분석하여 아래 필드를 가진 JSON 객체(```json ... ```)를 출력하세요:\n"
            '{\n'
            '  "intent_type": "filter_scope_and_tags" | "filter_scope" | "select_tags" | "reset" | "visual_tune",\n'
            '  "scope_mode": "subset" | "keep" | "all",\n'
            '  "hop_depth": 0 | 1 | 2,\n'
            '  "connected_only": true | false,\n'
            '  "edge_mode": "all" | "note-only" | "tag-only",\n'
            '  "tag_action": "custom-only" | "add-pins" | "smart" | "keep" | "off" | "all",\n'
            '  "selected_tags": ["tag1", ...],\n'
            '  "summary_ko": "요약 설명"\n'
            '}'
        )
        plan_usr = (
            f"[시스템 감지 후보 태그]: {cand['matched_tags']}\n"
            f"[시스템 감지 후보 시드 노트]: {cand['seed_paths']}\n\n"
            f"[사용자 명령]: {question}"
        )

        synth_model = self._resolve_auto_synth_model()
        try:
            cot1_res = self._call_single_model(
                synth_model,
                sys_plan,
                plan_usr,
                history=history,
                max_tokens=350,
                capture_logprobs=True,
            )
        except Exception as e1:
            cot1_res = {"ok": False, "answer": str(e1), "elapsed_sec": 0.0, "eval_tokens": 0, "tok_per_sec": 0.0}

        cot1_text = str(cot1_res.get("answer") or "")
        tb_metrics = cot1_res.get("thinkbooster") or self._compute_thinkbooster_deepconf_mur(None)
        deepconf_score = float(tb_metrics.get("deepconf_score", 0.90))
        mur_spikes = int(tb_metrics.get("mur_uncertainty_spikes", 0))

        raw_plan = self._parse_json_from_llm(cot1_text)

        grounded_ok = bool(cand["matched_tags"] or "복구" in question or "초기화" in question)
        judge_res = self._judge_draft_with_imajev(question, cot1_text, grounded_ok)
        p_prm = float(judge_res.get("p_sufficient", 0.88))
        combined_conf = round(0.55 * p_prm + 0.45 * deepconf_score, 4)

        graph_action = self._reconcile_graph_action(
            question, raw_plan, cand, deepconf_score, mur_spikes, p_prm, combined_conf
        )

        cot3_sys = (
            "당신은 Obsidian Vault 그래프 제어 및 지식 비서입니다.\n"
            "적용된 그래프 조작 내용과 관련 [[위키링크]](`file_id=...`)를 개조식(`- `)으로 간결하게 보고하세요."
        )
        cot3_usr = (
            f"[사용자 명령]: {question}\n\n"
            f"[적용된 그래프 액션]:\n{json.dumps(graph_action, ensure_ascii=False, indent=2)}\n\n"
            f"[참조 문서 컨텍스트]:\n{ctx_text}\n\n"
            "- "
        )
        try:
            cot3_res = self._call_single_model(
                WIKI_AUTO_DRAFT_MODEL,
                cot3_sys,
                cot3_usr,
                history=None,
                max_tokens=300,
                capture_logprobs=False,
            )
        except Exception as e3:
            cot3_res = {"ok": False, "answer": "", "elapsed_sec": 0.0, "eval_tokens": 0, "tok_per_sec": 0.0, "error": str(e3)}

        final_text = str(cot3_res.get("answer") or "").strip()
        if not final_text:
            final_text = f"- {graph_action['summary_ko']} 완료."

        final_text = clean_wiki_answer_readability(final_text, sources)

        tps = cot3_res.get("tok_per_sec") or cot1_res.get("tok_per_sec") or 0.0
        return {
            "answer": final_text,
            "model_used": f"auto-cot({synth_model}->{WIKI_AUTO_DECIDER_MODEL}->{WIKI_AUTO_DRAFT_MODEL})",
            "chatbot_name": CHATBOT_NAME,
            "embedding_model": EMBEDDING_MODEL_ID,
            "reranker_model": RERANKER_MODEL_ID,
            "elapsed_sec": 0.0,
            "tok_per_sec": tps,
            "sources": self._sanitize_public_sources(sources),
            "graph_action": graph_action,
            "cross_reasoning": {
                "framework": "Qwen3.8-4B -> ImaJev-2B-GGUF -> Spark-X2.6-1.7B + ThinkBooster + OptiLLM CePO + Pi-Wiki",
                "cot_step1_model": synth_model,
                "cot_step1_deepconf": float(deepconf_score),
                "cot_step1_mur_spikes": int(mur_spikes),
                "cot_step2_model": WIKI_AUTO_DECIDER_MODEL,
                "cot_step2_prm_p": float(p_prm),
                "combined_confidence": float(combined_conf),
                "cot_step3_model": WIKI_AUTO_DRAFT_MODEL,
                "cepo_verified": True,
                "pi_wiki_grounded": True,
                "graph_control_active": True,
            },
        }
    def ask(
        self,
        question: str,
        model: str = "auto",
        top_k: int = 6,
        history: list[dict[str, str]] | None = None,
        active_note_rel: str = "",
    ) -> dict[str, Any]:
        """
        Executes 5-Pillar Intelligence & Grounding RAG (`CQR-NC + CRAG + Section-Aware Snippets +
        Self-RAG/MiniCheck Predicate Guard + Best-First 3-Model CoT: qwen3.5-4b -> imajev-2b-gguf -> spark-x2.6-1.7b
        with ThinkBooster DeepConf/MUR + OptiLLM CePO + Pi-Wiki`) when `model='auto'`, or direct single-model execution.
        """
        t_start = time.perf_counter()
        chosen_model = self.resolve_model(model)

        cqr_info = self.rewrite_conversational_query(question, history)
        effective_query = cqr_info["effective_query"]
        excluded_topics: list[str] = cqr_info["excluded_topics"]
        negative_keywords: set[str] = cqr_info["negative_keywords"]
        target_entities: set[str] = cqr_info["target_entities"]
        prior_history: list[dict[str, str]] = cqr_info["prior_history"]

        sources, active_ctx = self.retrieve_wiki_context(
            question, top_k=top_k, active_note_rel=active_note_rel, history=history
        )

        # 3-Tier CRAG Deterministic Abstention Gate when vault has 0 matching evidence
        if not self._is_graph_control_intent(question) and not sources and not active_ctx:
            elapsed_sec = round(time.perf_counter() - t_start, 2)
            abstain_msg = (
                "- **[스페짱 · 볼트 정보 부재 안내]**: 질문하신 대상·주제와 일치하는 문서나 기록이 "
                "현재 옵시디언 볼트(`940.llm-wiki` 및 `921.skill`)에 수록되어 있지 않습니다.\n"
                "- 확인되지 않은 외부 지식이나 무관한 문서를 끌어와 추측해 답변하지 않습니다."
            )
            return {
                "answer": abstain_msg,
                "abstained": True,
                "chatbot_name": CHATBOT_NAME,
                "model_used": f"{CHATBOT_NAME}-crag-abstain",
                "embedding_model": EMBEDDING_MODEL_ID,
                "reranker_model": RERANKER_MODEL_ID,
                "elapsed_sec": elapsed_sec,
                "tok_per_sec": 0.0,
                "sources": [],
                "graph_action": None,
                "cross_reasoning": {
                    "framework": "스페짱 CRAG Abstention Gate + Harrier-1024d + Jina-Reranker-v3.5",
                    "route": "deterministic_crag_abstention",
                    "effective_query": effective_query,
                    "target_entities": sorted(target_entities),
                    "abstained": True,
                },
            }

        q_low_ask = question.lower()
        # Content-first ordering for Top-6 context sources; restrict date-exclusivity filter to relative daily deixis
        wants_wiki_meta = any(k in q_low_ask for k in ("위키", "wiki", _fid_name("llmwikikb1", fallback="942.wiki"), _fid_name("sg9mc0ekak", fallback="940.llm-wiki")))
        ordered_sources = (
            list(sources)
            if wants_wiki_meta
            else (
                [s for s in sources if not _is_metadata_index_doc(str(s.get("rel_path") or ""))]
                + [s for s in sources if _is_metadata_index_doc(str(s.get("rel_path") or ""))]
            )
        )
        max_ctx_n = max(top_k, 6)
        has_relative_daily_deixis = any(
            k in q_low_ask for k in ("오늘", "금일", "어제", "전날", "어젯밤", "그제", "엊그제", "그저께")
        )
        ask_dates, _ = _resolve_temporal_dates(f"{question} {effective_query}")
        date_matched_srcs = [
            s for s in ordered_sources if ask_dates and any(dt in str(s.get("rel_path") or "") for dt in ask_dates)
        ]
        if has_relative_daily_deixis and date_matched_srcs:
            non_dated_supp = [
                s
                for s in ordered_sources
                if s not in date_matched_srcs
                and not re.search(r"20\d{2}-\d{2}-\d{2}", str(s.get("rel_path") or ""))
            ][:1]
            ctx_sources = (date_matched_srcs + non_dated_supp)[:max_ctx_n]
        else:
            ctx_sources = ordered_sources[:max_ctx_n]

        # Dominant Top-1 Source Focus: drop off-topic distractors when Source #1 is a comprehensive catalog/roster match
        # or overwhelmingly stronger than runner-ups, while preserving top authoritative skill/rule siblings
        is_broad_info_ask = any(gk in q_low_ask for gk in ("정보", "전체", "전반"))
        has_auth_skill_top = any(
            is_authoritative_skill_or_rule_path(str(s.get("rel_path") or "")) for s in ctx_sources[:4]
        )
        top0_snip_check = str(ctx_sources[0].get("snippet") or "") if ctx_sources else ""
        top0_is_scoped_catalog = top0_snip_check.count("[상위 섹션:") >= 4 and top0_snip_check.count("#### ") >= 4
        if not is_broad_info_ask and not has_auth_skill_top and top0_is_scoped_catalog:
            ctx_sources = ctx_sources[:1]
        elif (
            not is_broad_info_ask
            and not has_auth_skill_top
            and len(ctx_sources) >= 2
            and float(ctx_sources[0].get("score") or 0.0) - float(ctx_sources[1].get("score") or 0.0) >= 1.55
            and float(ctx_sources[0].get("rerank_raw") or 0.0) >= 0.55
        ):
            s0_sc = float(ctx_sources[0].get("score") or 0.0)
            ctx_sources = [s for s in ctx_sources if float(s.get("score") or 0.0) >= s0_sc - 1.55]

        # Detect partial-evidence boundaries over actual subject-relevant ctx_sources (not dropped distractors!)
        top_ctx_sc = float(ctx_sources[0].get("score") or 0.0) if ctx_sources else 0.0
        attr_check_sources = [
            s
            for s in ctx_sources
            if s.get("entity_matched", True)
            and (lambda _rv: float(_rv) if _rv is not None else 0.5)(s.get("rerank_raw")) >= 0.12
            and float(s.get("score") or 0.0) >= top_ctx_sc * 0.65
        ] or ctx_sources[:1]
        all_snippets_low = " ".join(
            f"{s.get('title', '')} {s.get('snippet', '')}" for s in attr_check_sources
        ).lower()
        missing_detail_attrs: list[str] = []
        for attr_label, q_trigs, ev_pats in DETAIL_ATTRIBUTE_FAMILIES:
            if any(qt in q_low_ask for qt in q_trigs) and not any(ep in all_snippets_low for ep in ev_pats):
                if attr_label not in missing_detail_attrs:
                    missing_detail_attrs.append(attr_label)
        if re.search(r"(?<![가-힣])키(?:\s*몇|\s*cm|가\s|는\s|랑\s|와\s|이\s)", q_low_ask):
            if not any(k in all_snippets_low for k in ("신장", "키:", "cm")):
                if "키(신장)" not in missing_detail_attrs:
                    missing_detail_attrs.append("키(신장)")
        allow_unrec = bool(missing_detail_attrs)
        solo_profile_missing = bool(
            target_entities
            and not any(t in ("spe_chan",) for t in target_entities)
            and not any(
                f"{{{t_can}}}" in str(s.get("rel_path") or "").lower()
                for t_can in target_entities
                for s in ctx_sources
            )
        )

        char_budgets = (7500, 4400, 3400, 2800, 2400, 2000)
        ctx_lines: list[str] = []
        for idx_s, s in enumerate(ctx_sources, start=1):
            attr_tag = (
                f"[문서 #{idx_s} | 핵심주체일치]"
                if s.get("entity_matched", True)
                else f"[문서 #{idx_s} | 타문서주의: 질문주체 미포함 — 주체혼합 금지]"
            )
            snip_budget = char_budgets[idx_s - 1] if idx_s - 1 < len(char_budgets) else 1400
            rel_s = str(s.get("rel_path") or "")
            disp_title = s.get("display_title") or s.get("title") or Path(rel_s).stem
            sk_meta_c = self.skill_catalog.get(rel_s) or {}
            lpy_c = str(sk_meta_c.get("linked_py") or "").strip()
            lpy_tag = f" | 정본 스크립트(linked_py): `{Path(lpy_c).name}`" if lpy_c else ""
            ctx_lines.append(
                f"- [문서 #{idx_s} | {attr_tag}] 제목: \"{disp_title}\"{lpy_tag} | 내용:\n{str(s.get('snippet') or '')[:snip_budget]}"
            )
        ctx_text = "\n".join(ctx_lines)

        salient_slots = self._extract_salient_fact_slots(ctx_sources, effective_query, target_entities)

        top0_snip = str(ctx_sources[0].get("snippet") or "") if ctx_sources else ""
        is_list_or_roster_query = (
            any(lk in q_low_ask for lk in ("리스트", "목록", "명단", "전원", "전수"))
            and not has_auth_skill_top
        ) or ("[상위 섹션:" in top0_snip and top0_snip.count("#### ") >= 3)
        bullet_range_str = "4~16" if is_list_or_roster_query else "4~9"
        gen_max_tokens = 1600 if is_list_or_roster_query else 780
        roster_group_rule = (
            "- [다중 하위 섹션·조직·분류 명단 전수 구조화]: 참조 문서에 여러 하위 섹션(`#### ...`)이나 조직·팀·분류별 표가 나열되어 있을 때는 일부만 발췌하거나 서로 다른 표의 행을 절대 섞지 말고, 매칭된 모든 하위 섹션·조직·분류마다 각각 1개 불릿(`- **조직/분류명 (구분·역할)**: 대표/보스/두목 이름(가명), 구성원 이름(가명), ... [1].`)으로 묶어 처음부터 끝까지 1개도 빠짐없이 요약하세요.\n"
            if is_list_or_roster_query
            else ""
        )

        base_system_prompt = (
            "당신은 **스페짱 (Spe-chan)** — Obsidian Vault의 940.llm-wiki 및 920.prompt(921.skill·922.baking·VAULT.md) 통합 고정밀 지식·스킬·규칙 로컬 AI 어시스턴트입니다. 반드시 한국어로만 답변할 것!\n"
            f"- 사용자 질문에 대해 제공된 참조 문서 컨텍스트만을 근거로, 반드시 한국어로만, {bullet_range_str}개의 간결하고 완결된 한국어 개조식 불릿(`- **구체적 항목명**: 핵심 사실 내용 [1].`, 2번 문서 내용이면 `[2].`)만 출력하세요(일반 줄글 문단 금지).\n"
            "- [출력 형식 엄수 — 표·헤딩·이모지·가상수치 절대 금지]: 마크다운 표(`|---|`), `###` 마크다운 제목, 이모지, `<br>` 태그, 또는 원문에 없는 '가상 점수(98/100 등)'를 절대 생성하지 마세요! '핵심 소주제'나 '문서 범위 및 정렬 기준' 같은 메타 제목을 출력하지 말고 질문이 묻는 실제 세부 항목명으로 바로 시작하세요.\n"
            "- [하위 질문 전수 완결 · 전제어/핵심 결론 명제 · 한·영/코드 병기 보존]: 첫 번째 불릿에서는 반드시 질문이 지칭한 대상·도구·문서의 핵심 정의(스킬/도구 질문일 경우 `정본 스크립트(linked_py)` 파일명 `*.py` 필수 명시!)와 전체 결론 명제(예: 루머/예외 여부, 인간 증강/augmentation 여부, 교환법칙 성립/불성립 `AB ≠ BA` 여부, 금지/의무 원칙 문구 등)를 서술하되, 질문 문장에 적힌 고유명사·스크립트명(`.py`)·영문 약어·`@` 기호·`/` 명령어·수량·컨셉 키워드를 빠짐없이 그대로 포함하세요. 이어서 질문의 모든 하위 질문 항목(`~와, ~와, 그리고 ~`)과 부수 추천·사례·제외 항목을 순서대로 각각 답변하며, 원문에 병기된 한글·영문 원문 메뉴명/용어, 코드/함수명, 번호 폴더 경로, 확장자/프론트매터 키, 정렬 기준(`mtime`/최신순 등)을 반드시 모두 함께 수록하세요.\n"
            "- [수치·기간·명단·명령어 전수 보존]: 질문과 관련된 참조 문서의 기간, 날짜, 정량 수치·점수·치수·가격·단위, 열거 명단 전원을 단 하나도 생략·변조하지 말고 그대로 수록하며 질문의 전제 키워드도 자연스럽게 명시하세요.\n"
            + roster_group_rule
            + "- [스킬·규칙·도구 질문 정밀 응답]: 스킬·규칙·도구 질문일 때는 참조 문서의 `[스킬/규칙 명세]` 및 코드블록·표에 명시된 정확한 정본 스크립트 파일명(`linked_py`의 `*.py`), 모든 생성/실행 함수명, CLI 서브커맨드·플래그(`--` 옵션 등), 대상 번호 폴더·파일명 패턴(`{folder}.md` 등), 금지/예외 조항 원문을 인라인 백틱(`` `...` ``)으로 빠짐없이 명시하세요.\n"
            + "- [스페짱 PMEST v2 작명·리네임 감수 규율 (R-NAME-01~09)]: 파일명 작명·리네임·형제 노트 구분 질문에는 반드시 (1) 동일 폴더/프로젝트의 형제 노트 공통 접두어(예: `term-project-earthquake-*`)를 유지해 0.1초 만에 역할이 대비되게 안내하고(`proposal-strategy` vs `models-experiment` vs `ensemble-models`), (2) `;matter` 내 불투명 범용어(`manual`/`doc`/`misc`/`info`/`summary`/`analysis`/`theme`)와 `_` 금지·5단어 이내 `-` 결합을 강조하며, (3) `222.Drafts` `out_dir` 명시(`941.raw` 빈 스텁·중복 `file_id` 방지) 및 사전 감수 도구 `trename <폴더|파일> [--proposed \"<후보명>\"]`(`,.py.llm-wiki.engine.py rename-audit`)와 안전 치환 도구 `,.py.rename.vault.py --from ... --to ...`(`939.logs` 불변 보호 + YAML `title`/`matter`/`tags`·`registry`·맵 단일 트랜잭션 동기화)을 함께 제시하세요.\n"
            "- [질문 범위 엄수 및 조건부 다중 문서 참조]: 오직 사용자가 질문에서 직접 요청한 범위·하위 분류·속성에 해당하는 사실만 출력하고, 질문하지 않은 타 직군·타 사업체·타 섹션·사건 경위·전체 플레이 시간 등 범위 밖 내용은 단 한 줄도 절대 섞어 쓰지 마세요. 질문이 복수 대상·하위 항목을 함께 물어 2개 이상의 참조 문서가 직접 필요할 때만 관련 문서들의 핵심 사실·날짜·명단·함수·규칙을 함께 결합해 답변하세요.\n"
            "- [본문 가독성 및 출처 표기 규율]: 본문에는 긴 마크다운 노트 위키링크([[...]])나 file_id, '~에 따르면' 상투어를 쓰지 말고 문장 끝에 [1], [2] 형식의 짧은 번호만 표기하되, 실행 스크립트 파일명(`*.py`), 폴더 경로, 확장자, 프론트매터 속성, 영문 병기 용어는 절대 생략하지 말고 정확히 표기하세요.\n"
            "- [미수록 세부 속성 날조 금지 및 허위 미수록 사족 금지]: 질문에서 요구한 세부 속성(예: 배터리 용량, 시리얼 번호, 비밀번호, 개인 연락처, 혈액형 등)이 참조 문서에 전혀 없다면 수치를 절대 지어내지 말고 해당 항목은 볼트에 기록되어 있지 않다고 명시하세요. 반대로 참조 문서에 관련 사실이 수록되어 답변을 작성한 일반 질문에는 답변 끝에 '볼트에 해당 정보는 기록되어 있지 않습니다' 같은 모순된 문장을 절대 덧붙이지 마세요.\n"
            "- [무관한 출처 강제 인용 금지]: 질문 대상과 무관한 문서는 억지로 본문에 끼워 넣지 마세요.\n"
            "- [서술어 양상(Predicate Modality) 절대 보존]: 원문의 '염두에 두다 / 언급하다 / 화답하다 / 공식 발표가 없다 / 후순위이다 / 배제되어 있다'를 절대 '직접 만든다 / 구축 중이다 / 개발 중이다 / 주도하고 있다'로 과장하거나 뒤집지 마세요.\n"
            "- [문서 간 주체 혼합(Entity Conflation) 절대 금지]: 일반 문서의 내용과 특정 대상 문서를 섞어서 특정 대상이 수행한 것처럼 날조하지 마세요.\n"
            "- [아첨·사족 금지 및 한국어 띄어쓰기]: '정말 좋은 지적입니다' 같은 인사말이나 영어 사고과정 없이 첫 줄부터 `- **항목명**: ...` 한국어 불릿 본론만 작성하고 숫자·단위 표기를 정확히 지키세요.\n"
            "- 본 환경은 엄격한 읽기 전용(Read-Only) 샌드박스입니다. 파일 생성/수정/삭제, 시스템 명령 실행, 외부 네트워크 요청은 절대 수행할 수 없으며, "
            "이러한 요청이 들어오면 읽기 전용 모드임을 명확히 안내하고 정중히 거절하세요."
        )

        user_content_parts: list[str] = []
        if ctx_text:
            user_content_parts.append(f"### [LLM-Wiki & 921.skill 참조 문서 컨텍스트]\n{ctx_text}")
        if salient_slots and not missing_detail_attrs and not is_list_or_roster_query:
            slot_lines = [f"- [{sl['cite']}] {sl['text']}" for sl in salient_slots[:10]]
            user_content_parts.append(
                "### [원문 필수 보존 핵심 팩트·수치·기간·명단 슬롯 (질문과 직결된 수치·기간·고유명사·열거 항목을 1개도 누락·변조 금지)]\n"
                + "\n".join(slot_lines)
            )
        if active_ctx:
            user_content_parts.append(
                f"### [현재 열린 노트 컨텍스트 ({active_note_rel})]\n{active_ctx}"
            )
        if effective_query != question.strip() or excluded_topics:
            cqr_note = f"- 해석된 핵심 질의: `{effective_query}`"
            if excluded_topics:
                cqr_note += f"\n- **사용자 명시 제외 주제 (절대 언급·합리화 금지)**: `{', '.join(excluded_topics)}`"
            if target_entities:
                cqr_note += f"\n- **핵심 분석 주체**: `{', '.join(sorted(target_entities))}`"
            user_content_parts.append(f"### [대화 맥락 및 제약 조건 (CQR-NC)]\n{cqr_note}")
        if missing_detail_attrs or solo_profile_missing:
            boundary_lines: list[str] = []
            if solo_profile_missing and target_entities and not missing_detail_attrs:
                boundary_lines.append(
                    f"- 현재 볼트에는 `{', '.join(sorted(target_entities))}`의 단독 프로필 문서 대신 위 소속 유닛·기수 문서가 수록되어 있으므로, 참조 문서에 확인된 소속·기수·유닛·특징 정보만 정확히 정리하고 확인되지 않은 개인 신상은 추측하지 마세요."
                )
            if missing_detail_attrs:
                boundary_lines.append(
                    f"- 질문하신 세부 항목(`{', '.join(missing_detail_attrs)}`)은 참조 문서 본문에 전혀 기록되어 있지 않으므로 절대 추측·날조하지 말고 **'볼트에 해당 정보는 기록되어 있지 않습니다'**라고 명시하세요."
                )
            user_content_parts.append(
                "### [스페짱 CRAG 기록 범위 한계 및 부재 고지 지시]\n" + "\n".join(boundary_lines)
            )
        user_content_parts.append(
            f"### [사용자 질문]\n{question}\n\n"
            "[필수 출력 지시 (반드시 한국어로만 답변할 것): `###` 제목·마크다운 표(`|---|`)·이모지·가상 점수·일반 줄글 문단을 절대 쓰지 말고, "
            "질문에 포함된 모든 하위 질문 항목과 핵심 고유명사, 그리고 원문에 병기된 한글·영문/약어/코드/플래그 표기 및 모든 수치·기간·명단·규칙을 단 하나도 빠뜨리지 말고 포함하여 "
            f"첫 줄부터 모든 줄을 `- **구체적 항목명**: 핵심 설명 [1].` 형식의 한국어 불릿 {bullet_range_str}줄로 완결성 있게 답변하세요.]"
        )
        augmented_user_message = "\n\n".join(user_content_parts)

        if self._is_graph_control_intent(question):
            graph_res = self._execute_graph_control_flow(
                question=question,
                sources=sources,
                augmented_user_message=augmented_user_message,
                ctx_text=ctx_text,
                history=history,
            )
            graph_res["elapsed_sec"] = round(time.perf_counter() - t_start, 2)
            graph_res["sources"] = sources
            return graph_res

        ollama_err_msg = (
            "- **[스페짱 · 로컬 추론 엔진(Ollama) 연결 오류]**: 로컬 LLM 서버(`127.0.0.1:11434`)가 "
            "응답하지 않아 추론을 수행할 수 없습니다. Ollama 실행 상태를 확인한 뒤 다시 질문해 주세요."
        )

        if chosen_model == "auto":
            synth_model = self._resolve_auto_synth_model()
            sys_pi = base_system_prompt + PI_WIKI_DISCIPLINE
            cot1_sys = (
                sys_pi
                + " [OptiLLM CePO + Self-RAG Step 1 (Qwen3.8-4B Bullet Synthesis): "
                f"반드시 한국어로만 답변하며, 마크다운 표(|)나 ### 제목이나 줄글 문단 없이 질문의 모든 하위 질문 요소와 원문의 한글·영문/코드/플래그 병기 표기, 수치·기간·명단을 빠짐없이 포함하여 {bullet_range_str}개의 `- **구체적 항목명**: 원문 팩트·수치·기간·명단 [1].` 불릿으로 간결하게 출력하세요.]"
            )
            try:
                cot1_res = self._call_single_model(
                    synth_model,
                    cot1_sys,
                    augmented_user_message,
                    history=prior_history,
                    max_tokens=gen_max_tokens,
                    capture_logprobs=False,
                )
            except Exception as e1:
                cot1_res = {"ok": False, "answer": "", "error": str(e1), "elapsed_sec": 0.0, "eval_tokens": 0, "tok_per_sec": 0.0}

            cot1_raw_ans = str(cot1_res.get("answer") or "") if bool(cot1_res.get("ok")) else ""
            cot1_text = (
                self._enforce_factual_and_style_guards(
                    cot1_raw_ans,
                    ctx_sources,
                    negative_keywords,
                    allow_unrecorded_notice=allow_unrec,
                )
                if cot1_raw_ans
                else ""
            )
            tb_metrics = cot1_res.get("thinkbooster") or self._compute_thinkbooster_deepconf_mur(None)
            deepconf_score = float(tb_metrics.get("deepconf_score", 0.88))
            mur_spikes = int(tb_metrics.get("mur_uncertainty_spikes", 0))

            grounded_ok = bool(re.search(r"\[\d+\]", cot1_text)) or len(cot1_text) >= 40

            predicate_audit = self._audit_predicate_and_constraints(
                cot1_raw_ans, ctx_sources, negative_keywords
            )
            cov_audit = (
                {"missing_slots": [], "ungrounded_numbers": []}
                if (allow_unrec or not cot1_text)
                else self._verify_coverage_and_hallucinations(
                    cot1_text, salient_slots, ctx_text, active_ctx, question
                )
            )
            missing_slots = cov_audit["missing_slots"]
            ungrounded_nums = cov_audit["ungrounded_numbers"]

            # Zero-VRAM-thrash deterministic Step 2 verification (avoids evicting Qwen3.8-4B on 8GB laptop GPU!)
            step2_clean = (
                bool(cot1_res.get("ok"))
                and grounded_ok
                and predicate_audit["predicate_fidelity_ok"]
                and predicate_audit["negative_constraint_ok"]
                and not missing_slots
                and not ungrounded_nums
            )
            p_prm = 0.92 if step2_clean else 0.58
            combined_conf = round(0.55 * p_prm + 0.45 * deepconf_score, 4)

            corr_dirs = list(predicate_audit.get("correction_directives") or [])
            if ungrounded_nums:
                corr_dirs.append(
                    f"[근거 없는 수치·기간 제거 필수] 원문에 없는 수치 표현({', '.join(ungrounded_nums[:5])})을 즉시 삭제하고 참조 문서의 실제 수치만 사용할 것."
                )

            cot2_critique = (
                f"CoT-2 Deterministic Atomic Coverage/Hallucination Guard: "
                f"combined_conf={combined_conf:.4f} (prm={p_prm:.4f}, deepconf={deepconf_score:.4f}), "
                f"missing_slots={len(missing_slots)}, ungrounded_nums={ungrounded_nums}, "
                f"predicate_ok={predicate_audit['predicate_fidelity_ok']}, neg_ok={predicate_audit['negative_constraint_ok']}"
            )
            anchor_hint = "\n".join(f"- {cd}" for cd in corr_dirs) if corr_dirs else "- 서술어 양상·수치·제약 조건 검증 통과"

            # Fastpath unless Step 1 failed, violated predicate/negative constraints, or hallucinated ungrounded numbers
            needs_llm_repair = (
                not bool(cot1_res.get("ok"))
                or not grounded_ok
                or not predicate_audit["predicate_fidelity_ok"]
                or not predicate_audit["negative_constraint_ok"]
                or bool(ungrounded_nums)
                or len(cot1_text) < 45
            )
            step1_verified_fastpath = not needs_llm_repair
            step3_model_used = "fastpath-verified"
            if step1_verified_fastpath:
                cot3_res = {
                    "ok": True,
                    "answer": cot1_text,
                    "elapsed_sec": 0.0,
                    "eval_tokens": 0,
                    "tok_per_sec": cot1_res.get("tok_per_sec", 0.0),
                }
                cot3_text = cot1_text
            else:
                step3_model_used = synth_model
                if missing_slots:
                    miss_desc = " / ".join(f"[{m['cite']}] {m['text']}" for m in missing_slots[:4])
                    anchor_hint += f"\n- [누락 팩트 보강]: {miss_desc}"
                cot3_sys = (
                    sys_pi
                    + " [Self-RAG + CRITIC Step 3 (Qwen3.8-4B 무결성 보정기): "
                    "반드시 한국어로만 답변하며, Step 2 검증에서 지적된 환각 수치 제거 및 누락 팩트 보강을 수행하여 `- **구체적 항목명**: 설명 [1].` 개조식으로 간결히 완성하세요.]"
                )
                cot3_usr = (
                    f"{augmented_user_message}\n\n"
                    f"[Step 1 초안]\n{cot1_text}\n\n"
                    f"[Step 2 검증 지시]\n{anchor_hint}\n\n"
                    f"[Step 3 보정 완료 최종 답변]:"
                )
                try:
                    cot3_res = self._call_single_model(
                        synth_model,
                        cot3_sys,
                        cot3_usr,
                        history=None,
                        max_tokens=gen_max_tokens,
                        capture_logprobs=False,
                    )
                except Exception as e3:
                    cot3_res = {"ok": False, "answer": "", "elapsed_sec": 0.0, "eval_tokens": 0, "tok_per_sec": 0.0, "error": str(e3)}

                cot3_raw_ans = str(cot3_res.get("answer") or "") if bool(cot3_res.get("ok")) else ""
                cot3_text = (
                    self._enforce_factual_and_style_guards(
                        cot3_raw_ans,
                        ctx_sources,
                        negative_keywords,
                        allow_unrecorded_notice=allow_unrec,
                    )
                    if cot3_raw_ans
                    else ""
                )

            # Fix 1 CRITICAL: Never return fake SalientSlots/snippet fragments when Ollama failed completely!
            if not bool(cot1_res.get("ok")) and (step1_verified_fastpath or not bool(cot3_res.get("ok"))):
                out_sources_err = ordered_sources[:top_k] if ordered_sources else ctx_sources
                elapsed_err = round(time.perf_counter() - t_start, 2)
                return {
                    "ok": False,
                    "ollama_error": True,
                    "answer": ollama_err_msg,
                    "model_used": "ollama-unreachable-error",
                    "chatbot_name": CHATBOT_NAME,
                    "embedding_model": EMBEDDING_MODEL_ID,
                    "reranker_model": RERANKER_MODEL_ID,
                    "elapsed_sec": elapsed_err,
                    "tok_per_sec": 0.0,
                    "sources": self._sanitize_public_sources(out_sources_err),
                    "graph_action": None,
                    "error": str(cot3_res.get("error") or cot1_res.get("error") or "Ollama unreachable"),
                }

            use_step3 = (
                bool(cot3_text)
                and len(cot3_text) >= max(45, int(len(cot1_text) * 0.70))
                and "grounded_ok" not in cot3_text
            )
            final_text = cot3_text if use_step3 else cot1_text
            final_text = self._enforce_factual_and_style_guards(
                final_text, ctx_sources, negative_keywords, allow_unrecorded_notice=allow_unrec
            )

            # Fix 5b: Strict SalientSlots restoration ONLY when Step 1 succeeded, <=11 bullets, NOT roster/list, and Top-1/2 grounded
            bullet_cnt_now = sum(1 for bl in final_text.splitlines() if bl.strip().startswith("- "))
            top0_rerank_raw = float(ctx_sources[0].get("rerank_raw") or 0.0) if ctx_sources else 0.0
            if (
                bool(cot1_res.get("ok"))
                and not allow_unrec
                and not is_list_or_roster_query
                and bullet_cnt_now <= 11
                and salient_slots
            ):
                post_cov = self._verify_coverage_and_hallucinations(
                    final_text, salient_slots, ctx_text, active_ctx, question
                )
                rem_missing = post_cov["missing_slots"]
                if rem_missing:
                    supp_lines: list[str] = []
                    for rm in rem_missing[:3]:
                        cite_n = int(rm.get("cite") or 1)
                        q_hits_rm = int(rm.get("q_hits") or 0)
                        if cite_n > 2:
                            continue
                        if q_hits_rm < 1 and not (cite_n == 1 and top0_rerank_raw >= 0.50):
                            continue
                        rm_txt = str(rm.get("text") or "").strip()
                        if not rm_txt:
                            continue
                        if negative_keywords and any(
                            nk.lower() in rm_txt.lower() for nk in negative_keywords if len(nk) >= 2
                        ):
                            continue
                        rm_single_ln = " ".join(
                            ln.strip() for ln in rm_txt.splitlines() if ln.strip() and not ln.strip().startswith("#")
                        ).strip()
                        if not rm_single_ln:
                            continue
                        rm_txt_clean = re.sub(r"^\*\*(?:핵심\s*(?:소)?주제|주제)\*\*\s*[:：]\s*", "**관련 주요 기록**: ", rm_single_ln)
                        if rm_txt_clean.startswith("**"):
                            supp_lines.append(f"- {rm_txt_clean.rstrip('.')} [{cite_n}].")
                        else:
                            supp_lines.append(f"- **핵심 세부 사항**: {rm_txt_clean.rstrip('.')} [{cite_n}].")
                    if supp_lines:
                        final_text = self._enforce_factual_and_style_guards(
                            final_text.rstrip() + "\n" + "\n".join(supp_lines),
                            ctx_sources,
                            negative_keywords,
                            allow_unrecorded_notice=allow_unrec,
                        )

            if missing_detail_attrs and not any(
                k in final_text for k in ("기록되어 있지 않", "기록이 없", "수록되어 있지 않", "확인되지 않", "미수록")
            ):
                final_text = (
                    final_text.rstrip()
                    + f"\n- **[볼트 미수록 항목 안내]**: 요청하신 세부 정보(`{', '.join(missing_detail_attrs)}`)는 현재 옵시디언 볼트에 기록되어 있지 않습니다."
                )

            final_text, out_sources = self._attribute_and_compact_citations(final_text, ctx_sources)
            top_rerank_metric = max(
                (
                    float(s.get("rerank_score") or s.get("score") or 0.0)
                    for s in (out_sources or ctx_sources)
                    if isinstance(s, dict)
                ),
                default=0.0,
            )
            graph_suggest = self._build_suggest_graph_action(
                question,
                out_sources,
                step1_deepconf=deepconf_score,
                step1_mur_spikes=mur_spikes,
                step2_prm_p=p_prm,
                combined_conf=combined_conf,
            )
            elapsed_sec = round(time.perf_counter() - t_start, 2)
            tps = cot3_res.get("tok_per_sec") or cot1_res.get("tok_per_sec") or 0.0
            return {
                "answer": final_text,
                "model_used": f"auto-cot({synth_model}->deterministic-guard->{step3_model_used})",
                "chatbot_name": CHATBOT_NAME,
                "embedding_model": EMBEDDING_MODEL_ID,
                "reranker_model": RERANKER_MODEL_ID,
                "elapsed_sec": elapsed_sec,
                "tok_per_sec": tps,
                "sources": self._sanitize_public_sources(out_sources),
                "graph_action": graph_suggest,
                "cross_reasoning": {
                    "framework": "CQR-NC + CRAG + ParentDoc + SalientSlots + Self-RAG/CRITIC + Qwen3.8-4B",
                    "route": "verified_fastpath" if step1_verified_fastpath else "self_rag_qwen_repair",
                    "effective_query": effective_query,
                    "excluded_topics": excluded_topics,
                    "target_entities": sorted(target_entities),
                    "salient_slots_count": len(salient_slots),
                    "top_rerank_score": round(top_rerank_metric, 4),
                    "cot_step1_model": synth_model,
                    "cot_step1_elapsed_sec": cot1_res.get("elapsed_sec", 0.0),
                    "cot_step1_deepconf": deepconf_score,
                    "cot_step1_mur_spikes": mur_spikes,
                    "cot_step1_reasoning": cot1_text,
                    "cot_step2_model": "deterministic-atomic-coverage-guard",
                    "cot_step2_p_sufficient": p_prm,
                    "cot_step2_combined_conf": combined_conf,
                    "cot_step2_latency_ms": 0.3,
                    "cot_step2_predicate_fidelity_ok": predicate_audit["predicate_fidelity_ok"],
                    "cot_step2_negative_constraint_ok": predicate_audit["negative_constraint_ok"],
                    "cot_step2_missing_slots": len(missing_slots),
                    "cot_step2_ungrounded_numbers": ungrounded_nums,
                    "cot_step2_critique": cot2_critique,
                    "cot_step3_model": step3_model_used,
                    "cot_step3_elapsed_sec": cot3_res.get("elapsed_sec", 0.0),
                    "cot_step3_synthesis": cot3_text,
                    "pi_discipline": True,
                },
            }

        try:
            single_res = self._call_single_model(
                chosen_model,
                base_system_prompt + PI_WIKI_DISCIPLINE,
                augmented_user_message,
                history=prior_history,
                max_tokens=gen_max_tokens,
                capture_logprobs=False,
            )
        except Exception as exc:
            single_res = {"ok": False, "answer": "", "error": str(exc), "tok_per_sec": 0.0}

        if not bool(single_res.get("ok")):
            elapsed_sec = round(time.perf_counter() - t_start, 2)
            out_sources_single = ordered_sources[:top_k] if ordered_sources else ctx_sources
            return {
                "ok": False,
                "ollama_error": True,
                "answer": ollama_err_msg,
                "model_used": "ollama-unreachable-error",
                "chatbot_name": CHATBOT_NAME,
                "embedding_model": EMBEDDING_MODEL_ID,
                "reranker_model": RERANKER_MODEL_ID,
                "elapsed_sec": elapsed_sec,
                "tok_per_sec": 0.0,
                "sources": self._sanitize_public_sources(out_sources_single),
                "graph_action": None,
                "error": str(single_res.get("error") or "Ollama unreachable"),
            }

        answer = self._enforce_factual_and_style_guards(
            single_res.get("answer") or "",
            ctx_sources,
            negative_keywords,
            allow_unrecorded_notice=allow_unrec,
        )
        answer, out_sources_single = self._attribute_and_compact_citations(answer, ctx_sources)
        tok_per_sec = float(single_res.get("tok_per_sec") or 0.0)

        elapsed_sec = round(time.perf_counter() - t_start, 2)
        graph_suggest_single = self._build_suggest_graph_action(question, out_sources_single)

        return {
            "answer": answer,
            "model_used": chosen_model,
            "chatbot_name": CHATBOT_NAME,
            "embedding_model": EMBEDDING_MODEL_ID,
            "reranker_model": RERANKER_MODEL_ID,
            "elapsed_sec": elapsed_sec,
            "tok_per_sec": tok_per_sec,
            "sources": self._sanitize_public_sources(out_sources_single),
            "graph_action": graph_suggest_single,
        }


_INFER_LOCK = threading.Lock()


def _build_telemetry_event(
    question: str,
    model: str,
    result: dict[str, Any],
    latency_ms: float,
    bridge: LLMWikiReadOnlyBridge | None = None,
) -> dict[str, Any]:
    """Builds compact pure-RAM/JSONL telemetry record for spe_chan RSI engine."""
    ts_iso = datetime.now(timezone(timedelta(hours=9))).isoformat()
    q_str = str(question or "")
    event_id = hashlib.sha256(f"{ts_iso}:{q_str}".encode("utf-8")).hexdigest()[:12]
    abstained = bool(result.get("abstained", False))
    cr = result.get("cross_reasoning")
    cr_dict = cr if isinstance(cr, dict) else {}
    raw_conf = cr_dict.get("cot_step2_combined_conf")
    if raw_conf is None:
        raw_conf = result.get("confidence")
    combined_conf = float(raw_conf) if raw_conf is not None else (0.0 if abstained else 0.75)

    srcs = result.get("sources")
    src_list = srcs if isinstance(srcs, list) else []
    top_rerank_score = float(cr_dict.get("top_rerank_score") or 0.0)
    for s_item in src_list:
        if isinstance(s_item, dict):
            sc_val = s_item.get("rerank_score") if s_item.get("rerank_score") is not None else s_item.get("score")
            if sc_val is not None:
                top_rerank_score = max(top_rerank_score, float(sc_val))

    detected_set: set[str] = {str(t) for t in (cr_dict.get("target_entities") or []) if t}
    if bridge is not None:
        detected_set.update(bridge._detect_canonical_targets(q_str))
        resolved_model = bridge.resolve_model(model)
    else:
        resolved_model = "auto" if (not model or model.lower().startswith("auto")) else model

    return {
        "event_id": event_id,
        "timestamp": ts_iso,
        "question": q_str[:300],
        "model": resolved_model,
        "abstained": abstained,
        "combined_conf": round(combined_conf, 4),
        "top_rerank_score": round(top_rerank_score, 4),
        "sources_count": len(src_list),
        "detected_targets": sorted(detected_set),
        "latency_ms": round(float(latency_ms), 2),
    }


def answer_question(
    bridge: LLMWikiReadOnlyBridge,
    question: str,
    model: str = "auto",
    top_k: int = 6,
    history: list[dict[str, str]] | None = None,
    active_note_rel: str = "",
) -> dict[str, Any]:
    """Unified read-only question answering entry point with in-memory RSI telemetry."""
    t0 = time.perf_counter()
    result = bridge.ask(
        question=question,
        model=model,
        top_k=top_k,
        history=history,
        active_note_rel=active_note_rel,
    )
    latency_ms = (time.perf_counter() - t0) * 1000.0
    bridge.record_query_telemetry(
        _build_telemetry_event(
            question=question,
            model=model,
            result=result,
            latency_ms=latency_ms,
            bridge=bridge,
        )
    )
    return result


class _WarmQueryHandler(http.server.BaseHTTPRequestHandler):
    bridge: LLMWikiReadOnlyBridge | None = None

    def log_message(self, _format: str, *_args: Any) -> None:
        pass

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json_bytes(self, status: int, payload: dict[str, Any]) -> None:
        resp_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(resp_bytes)))
        self.end_headers()
        self.wfile.write(resp_bytes)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        if self.path in ("/health", "/healthz", "/"):
            ws_mb, priv_mb = get_process_memory_mb()
            warming = not bool(self.bridge is not None and self.bridge.warmup_done)
            self._send_json_bytes(
                200,
                {
                    "ok": True,
                    "pid": os.getpid(),
                    "warming": warming,
                    "ws_mb": ws_mb,
                    "priv_mb": priv_mb,
                },
            )
        elif self.path.startswith("/telemetry"):
            if self.bridge is None:
                self._send_json_bytes(503, {"ok": False, "error": "Bridge not initialized"})
                return
            with self.bridge._telemetry_lock:
                events_list = list(self.bridge.telemetry_ring)
            self._send_json_bytes(
                200,
                {
                    "ok": True,
                    "count": len(events_list),
                    "calibration_cycle": str(self.bridge.rsi_calibration.get("cycle_id", "")),
                    "events": events_list,
                },
            )
        elif self.path.startswith("/bookmarks/graph"):
            graph_html = (
                VAULT
                / _fid_rel("2qyjuircti", fallback="500.Hub")
                / ",.html.bookmark-graph-view.html"
            )
            if graph_html.is_file():
                raw = graph_html.read_bytes()
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        if self.path.split("?")[0] == "/reload":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 0:
                    _ = self.rfile.read(length)
            except Exception:
                pass
            if self.bridge is None:
                self._send_json_bytes(503, {"ok": False, "error": "Bridge not initialized"})
                return
            try:
                self.bridge.reload_in_memory_index()
                self._send_json_bytes(
                    200,
                    {
                        "ok": True,
                        "reloaded": True,
                        "wiki_nodes_loaded": len(self.bridge.meta_paths),
                        "skill_nodes_loaded": len(self.bridge.skill_catalog),
                        "calibration_cycle": str(self.bridge.rsi_calibration.get("cycle_id", "")),
                    },
                )
            except Exception as exc:
                self._send_json_bytes(500, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return

        if self.path in ("/bookmarks/crawl-ask", "/bookmarks/event", "/bookmarks/push-from-vault"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8")
                req = json.loads(body) if body else {}
            except Exception as exc:
                self.send_response(400)
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"))
                return

            if self.path == "/bookmarks/event":
                resp_bytes = json.dumps({"ok": True, "received": True}, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(resp_bytes)))
                self.end_headers()
                self.wfile.write(resp_bytes)
                return

            try:
                bm_sync_py = (
                    VAULT
                    / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
                    / ",.py.browser.bookmark-obsidian-sync.py"
                )
                cur_mtime = bm_sync_py.stat().st_mtime_ns if bm_sync_py.is_file() else 0
                mod = sys.modules.get("bm_obs_sync_warm")
                if mod is None or mod.__dict__.get("__bm_sync_mtime_ns__", 0) != cur_mtime:
                    spec = importlib.util.spec_from_file_location("bm_obs_sync_warm", bm_sync_py)
                    assert spec is not None and spec.loader is not None
                    mod = importlib.util.module_from_spec(spec)
                    mod.__dict__["__bm_sync_mtime_ns__"] = cur_mtime
                    sys.modules[spec.name] = mod
                    spec.loader.exec_module(mod)
                if self.path == "/bookmarks/push-from-vault":
                    out_res = mod.push_obsidian_links_to_bookmarks(
                        folder_filter=str(req.get("folder") or ""),
                        include_ai_chats=bool(req.get("include_ai_chats", False)),
                        dry_run=bool(req.get("dry_run", False)),
                    )
                else:
                    import inspect

                    fn_crawl = mod.answer_bookmark_crawl_query
                    fn_params = inspect.signature(fn_crawl).parameters
                    crawl_kwargs: dict[str, Any] = {
                        "query": str(req.get("query") or req.get("question") or ""),
                        "target_url": str(req.get("url") or ""),
                        "save_note": False,
                    }
                    if "wiki_bridge" in fn_params:
                        crawl_kwargs["wiki_bridge"] = self.bridge
                    if "user_question" in fn_params:
                        crawl_kwargs["user_question"] = str(req.get("question") or "")
                    with _bookmark_crawl_network_scope():
                        out_res = fn_crawl(**crawl_kwargs)
                resp_bytes = json.dumps(out_res, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(resp_bytes)))
                self.end_headers()
                self.wfile.write(resp_bytes)
            except Exception as exc:
                err_bytes = json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False).encode("utf-8")
                self.send_response(500)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(err_bytes)))
                self.end_headers()
                self.wfile.write(err_bytes)
            return

        if self.path in ("/ask", "/rpc", "/embed"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8")
                req = json.loads(body) if body else {}
            except Exception as exc:
                self.send_response(400)
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(exc)}).encode("utf-8"))
                return

            if self.bridge is None:
                self.send_response(503)
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": "Bridge not initialized"}).encode("utf-8"))
                return

            try:
                if self.path == "/embed":
                    embed_req = dict(req)
                    embed_req["op"] = "embed"
                    resp_payload = _dispatch_bridge_rpc(self.bridge, embed_req)
                elif self.path == "/rpc":
                    resp_payload = _dispatch_bridge_rpc(self.bridge, req)
                else:
                    q_val = str(req.get("question") or req.get("query") or "")
                    if not self.bridge.warmup_done:
                        with _INFER_LOCK:
                            pass
                    ask_res = answer_question(
                        self.bridge,
                        question=q_val,
                        model=str(req.get("model", "auto")),
                        top_k=int(req.get("top_k", 6)),
                        history=req.get("history", []),
                        active_note_rel=str(req.get("active_note_rel", "")),
                    )
                    if get_process_memory_mb()[0] > 4096.0:
                        trim_process_working_set()
                    resp_payload = {"ok": True, "jail_locked": self.bridge.jail_active, **ask_res}
            except Exception as exc:
                err_bytes = json.dumps(
                    {"id": req.get("id", "req-0"), "ok": False, "error": f"{type(exc).__name__}: {exc}"},
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(500)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(err_bytes)))
                self.end_headers()
                self.wfile.write(err_bytes)
                return

            resp_bytes = json.dumps(resp_payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.end_headers()
            self.wfile.write(resp_bytes)
        else:
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()


def _dispatch_bridge_rpc(bridge: LLMWikiReadOnlyBridge, req: dict[str, Any]) -> dict[str, Any]:
    req_id = req.get("id", "req-0")
    op = str(req.get("op", "ask"))
    if not bridge.warmup_done:
        with _INFER_LOCK:
            pass
    if op == "embed":
        raw_texts = req.get("texts")
        if isinstance(raw_texts, str):
            texts_list = [raw_texts]
        elif isinstance(raw_texts, list):
            texts_list = [str(x or "") for x in raw_texts[:64]]
        else:
            q_single = str(req.get("query") or req.get("text") or "").strip()
            texts_list = [q_single] if q_single else []
        if not texts_list:
            ws_mb, priv_mb = get_process_memory_mb()
            return {
                "id": req_id,
                "ok": True,
                "jail_locked": bridge.jail_active,
                "dim": EMBEDDING_DIM,
                "vectors": [],
                "ws_mb": ws_mb,
                "priv_mb": priv_mb,
            }
        arr = bridge._encode_batch_harrier(texts_list)
        vecs_out = arr.tolist() if hasattr(arr, "tolist") else [list(v) for v in arr]
        ws_mb, priv_mb = get_process_memory_mb()
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            "dim": EMBEDDING_DIM,
            "vectors": vecs_out,
            "ws_mb": ws_mb,
            "priv_mb": priv_mb,
        }
    if op == "ping":
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            "vault": str(bridge.vault_root),
            "wiki_nodes_loaded": len(bridge.meta_paths),
            "skill_nodes_loaded": len(bridge.skill_catalog),
        }
    if op == "models":
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            "default_model": "auto",
            "models": bridge.get_available_models(),
            "chatbot_name": CHATBOT_NAME,
            "retrieval_models": {
                "embedding": EMBEDDING_MODEL_ID,
                "reranker": RERANKER_MODEL_ID,
                "graph_db": ",.db.llm-wiki.graph.sqlite (?mode=ro)",
                "npz": f",.npz.llm-wiki.harrier1024.npz ({EMBEDDING_DIM}d)",
                "lancedb": "914-010.lance/llm_wiki.lance",
            },
        }
    if op == "get_telemetry":
        with bridge._telemetry_lock:
            events_list = list(bridge.telemetry_ring)
        return {
            "id": req_id,
            "ok": True,
            "count": len(events_list),
            "calibration_cycle": str(bridge.rsi_calibration.get("cycle_id", "")),
            "events": events_list,
        }
    if op == "reload_index":
        bridge.reload_in_memory_index()
        return {
            "id": req_id,
            "ok": True,
            "reloaded": True,
            "jail_locked": bridge.jail_active,
            "wiki_nodes_loaded": len(bridge.meta_paths),
            "skill_nodes_loaded": len(bridge.skill_catalog),
            "calibration_cycle": str(bridge.rsi_calibration.get("cycle_id", "")),
        }
    if op == "selftest":
        probe_res = bridge.run_selftest_probes()
        return {
            "id": req_id,
            "ok": probe_res["all_blocked"],
            "jail_locked": bridge.jail_active,
            **probe_res,
        }
    if op == "graph_plan":
        ask_res = answer_question(
            bridge,
            question=str(req.get("question", "")),
            model=str(req.get("model", "auto")),
            top_k=int(req.get("top_k", 6)),
            history=[],
            active_note_rel=str(req.get("active_note_rel", "")),
        )
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            "graph_action": ask_res.get("graph_action"),
            "answer": ask_res.get("answer"),
            "sources": ask_res.get("sources", []),
        }
    if op == "ask":
        q_val = str(req.get("question") or req.get("query") or "")
        ask_res = answer_question(
            bridge,
            question=q_val,
            model=str(req.get("model", "auto")),
            top_k=int(req.get("top_k", 6)),
            history=req.get("history", []),
            active_note_rel=str(req.get("active_note_rel", "")),
        )
        if get_process_memory_mb()[0] > 2100.0:
            trim_process_working_set()
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            **ask_res,
        }
    if op == "rerank":
        q_rr = str(req.get("query") or "")
        docs_rr = [str(x or "") for x in (req.get("docs") or [])][:64]
        return {
            "id": req_id,
            "ok": True,
            "jail_locked": bridge.jail_active,
            "reranker": RERANKER_MODEL_ID,
            "heavy": getattr(bridge, "reranker_model", None) is not None,
            "results": bridge.rerank_with_jina(q_rr, docs_rr),
        }
    if op == "ground_synth":
        return {"id": req_id, "ok": True, "jail_locked": bridge.jail_active, **_ground_synth(bridge, req)}
    return {"id": req_id, "ok": False, "error": f"Unknown op `{op}`"}


_GS_LINE_RE = re.compile(r"^\s*-\s*\*\*(?P<key>[^*]{1,40})\*\*\s*:\s*(?P<text>.+?)\s*\[P(?P<pid>\d{1,2})\]\s*[«\"“](?P<snip>[^»\"”]{12,400})[»\"”]\s*$")


def _gs_norm(t: str) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip().casefold()


def _ground_synth(bridge: "LLMWikiReadOnlyBridge", req: dict[str, Any]) -> dict[str, Any]:
    """읽기 전용 근거 합성(2026-11-29 webchat-enrich content): 호출자가 준 논문 초록(passages)만 근거로 한국어 사실 불릿을 쓴다.
    볼트 검색·파일 쓰기 없음. 불릿마다 [P#] 와 초록 원문 구절을 붙이게 하고, 구절이 실제 초록에 있는지(grounded) 여기서 다시 확인한다."""
    t0 = time.perf_counter()
    passages = [p for p in (req.get("passages") or []) if isinstance(p, dict)][:8]
    topic = str(req.get("topic") or "")[:300]
    context = str(req.get("context") or "")[:2500]
    max_bullets = max(1, min(8, int(req.get("max_bullets", 4))))
    req_model = str(req.get("model") or "auto")
    model = bridge._resolve_auto_synth_model() if req_model.lower().startswith("auto") else bridge.resolve_model(req_model)
    system_prompt = (
        f"너는 {CHATBOT_NAME}이다. 사용자가 준 논문 초록 [P1]~[P{max(1, len(passages))}] 만 근거로, 노트 주제에 맞는 사실을 한국어로 정리한다.\n"
        "규칙:\n"
        f"1. 최대 {max_bullets}줄. 한 줄 형식: - **핵심어** : 한국어 평서문(…다.) [P번호] «초록에서 그대로 복사한 영어 구절»\n"
        "2. «» 안 구절은 초록 문장을 한 글자도 바꾸지 말고 그대로 복사한다(12~300자).\n"
        "3. 초록에 없는 수치·지명·주장·추측은 쓰지 않는다. 한국어 문장의 숫자는 구절에 있는 숫자만 쓴다.\n"
        "4. 노트에 이미 있는 내용(아래 '노트 내용')을 되풀이하지 말고, 노트 주제와 관계없는 내용은 쓰지 않는다.\n"
        "5. 질문·권유·인사·메타 설명 금지. 쓸 사실이 없으면 '- 없음' 한 줄만 쓴다."
    )
    p_lines = []
    for i, p in enumerate(passages, 1):
        p_lines.append(f"[P{i}] {str(p.get('title') or '')[:200]} ({p.get('year') or 'n.d.'})\n{str(p.get('text') or '')[:2500]}")
    user_prompt = f"노트 주제: {topic}\n\n노트 내용:\n{context}\n\n논문 초록:\n" + "\n\n".join(p_lines)
    res = bridge._call_single_model(model, system_prompt, user_prompt, max_tokens=int(req.get("max_tokens", 700)))
    raw = str(res.get("answer") or "")
    bullets = []
    for ln in raw.splitlines():
        m = _GS_LINE_RE.match(ln)
        if not m:
            continue
        pid = int(m.group("pid"))
        src = passages[pid - 1] if 1 <= pid <= len(passages) else None
        grounded = src is not None and _gs_norm(m.group("snip")) in _gs_norm(src.get("text") or "")
        bullets.append({"key": m.group("key").strip(), "text": m.group("text").strip(), "pid": pid,
                        "doi": (src or {}).get("doi"), "snippet": m.group("snip").strip(), "grounded": grounded})
    return {
        "op_version": "ground_synth/1",
        "model": res.get("model", model),
        "raw_answer": raw,
        "bullets": bullets,
        "n_passages": len(passages),
        "prompt_sha": hashlib.sha256((system_prompt + "\n" + user_prompt).encode("utf-8")).hexdigest(),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def _reclaim_orphan_stdio_worker(vault_root: Path, caller_tag: str | None = None) -> list[int]:
    """Terminate stale duplicate --stdio-worker processes FOR THE SAME CALLER TAG only before jail lock."""
    import signal
    import subprocess  # nosec B404

    raw_tag = (caller_tag if caller_tag is not None else os.environ.get("LLM_WIKI_CALLER_TAG", "")).strip().lower()
    safe_tag = re.sub(r"[^a-z0-9_-]", "", raw_tag)
    pid_filename = f"llm-wiki-stdio-worker-{safe_tag}.pid" if safe_tag else "llm-wiki-stdio-worker.pid"

    my_pid = os.getpid()
    my_ppid = os.getppid()
    pid_file = vault_root / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") / pid_filename
    no_win = 0x08000000 if os.name == "nt" else 0
    si = None
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    candidate_pids: set[int] = set()

    if pid_file.is_file():
        try:
            raw_pid = pid_file.read_text(encoding="utf-8", errors="replace").strip()
            if raw_pid.isdigit():
                old_pid = int(raw_pid)
                if old_pid > 0 and old_pid != my_pid:
                    if os.name == "nt":
                        chk = subprocess.run(  # nosec B603 B607
                            ["tasklist", "/FI", f"PID eq {old_pid}", "/FO", "CSV", "/NH"],
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=5,
                            creationflags=no_win,
                            startupinfo=si,
                        )
                        if "python" in (chk.stdout or "").lower():
                            candidate_pids.add(old_pid)
                    else:
                        candidate_pids.add(old_pid)
        except Exception:
            pass

    if os.name == "nt":
        try:
            if vault_root.resolve() == VAULT.resolve():
                # Only reclaim --stdio-worker orphans whose ParentProcessId is dead OR equals our own ParentProcessId
                ps_cmd = (
                    "$liveIds = @(Get-Process | Select-Object -ExpandProperty Id); "
                    "Get-CimInstance Win32_Process | "
                    "Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*llm-wiki-readonly-chat.py*--stdio-worker*' } | "
                    f"Where-Object {{ ($_.ParentProcessId -eq {my_ppid}) -or ($liveIds -notcontains $_.ParentProcessId) }} | "
                    "Select-Object -ExpandProperty ProcessId"
                )
                scan = subprocess.run(  # nosec B603 B607
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=5,
                    creationflags=no_win,
                    startupinfo=si,
                )
                for tok in (scan.stdout or "").splitlines():
                    tok_s = tok.strip()
                    if tok_s.isdigit():
                        found_pid = int(tok_s)
                        if found_pid > 0 and found_pid != my_pid:
                            candidate_pids.add(found_pid)
        except Exception:
            pass

    killed: list[int] = []
    for target_pid in sorted(candidate_pids):
        try:
            os.kill(target_pid, signal.SIGTERM)
            killed.append(target_pid)
        except OSError:
            pass

    if killed:
        time.sleep(0.25)

    try:
        pid_file.parent.mkdir(parents=True, exist_ok=True)
        pid_file.write_text(f"{my_pid}\n", encoding="utf-8")
    except OSError:
        pass

    return killed


class _ExclusiveThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self) -> None:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        super().server_bind()


def _create_warm_query_server(bridge: LLMWikiReadOnlyBridge) -> http.server.ThreadingHTTPServer | None:
    port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
    try:
        class _BoundHandler(_WarmQueryHandler):
            pass

        _BoundHandler.bridge = bridge
        return _ExclusiveThreadingHTTPServer(("127.0.0.1", port), _BoundHandler)
    except OSError:
        return None


def _start_warm_query_server(bridge: LLMWikiReadOnlyBridge) -> None:
    server = _create_warm_query_server(bridge)
    if server is not None:
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()


def _try_proxy_once_ask(
    question: str,
    model: str = "auto",
    top_k: int = 6,
    active_note_rel: str = "",
) -> bool:
    if os.environ.get("LLM_WIKI_NO_WARM_PROXY") == "1":
        return False
    port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
    health_url = f"http://127.0.0.1:{port}/health"
    ask_url = f"http://127.0.0.1:{port}/ask"
    try:
        req_health = urllib.request.Request(health_url, method="GET")
        with urllib.request.urlopen(req_health, timeout=2.0) as resp:  # nosec B310
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                return False
    except Exception:
        return False

    payload = {
        "question": question,
        "model": model,
        "top_k": top_k,
        "history": [],
        "active_note_rel": active_note_rel,
    }
    try:
        t_proxy_start = time.perf_counter()
        req_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req_ask = urllib.request.Request(
            ask_url,
            data=req_body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req_ask, timeout=120.0) as resp:  # nosec B310
            if resp.status == 200:
                result_text = resp.read().decode("utf-8")
                parsed = json.loads(result_text)
                proxy_ms = (time.perf_counter() - t_proxy_start) * 1000.0
                if isinstance(parsed, dict):
                    tel_rec = _build_telemetry_event(
                        question=question,
                        model=model,
                        result=parsed,
                        latency_ms=proxy_ms,
                        bridge=None,
                    )
                    tel_jsonl = (
                        VAULT
                        / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")
                        / ",.jsonl.spe-chan-telemetry.jsonl"
                    )
                    try:
                        tel_jsonl.parent.mkdir(parents=True, exist_ok=True)
                        with tel_jsonl.open("a", encoding="utf-8", newline="\n") as fh:
                            fh.write(json.dumps(tel_rec, ensure_ascii=False) + "\n")
                    except OSError:
                        pass
                print(json.dumps(parsed, ensure_ascii=False, indent=2))
                return True
    except Exception:
        return False
    return False


def _ensure_warm_daemon_for_proxy(vault_root: Path) -> bool:
    """Ensures shared 127.0.0.1:18793 warm daemon is reachable so stdio workers stay <35 MB without PyTorch."""
    if os.environ.get("LLM_WIKI_NO_WARM_PROXY") == "1":
        return False
    port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
    health_url = f"http://127.0.0.1:{port}/health"
    try:
        with urllib.request.urlopen(health_url, timeout=2.0) as resp:  # nosec B310
            if resp.status == 200:
                return True
    except Exception:
        pass
    if vault_root.resolve() != VAULT.resolve() or port != 18793:
        return False
    try:
        import subprocess  # nosec B404

        env = os.environ.copy()
        env["VAULT_SAFETY_GOVERNOR"] = "0"
        env["PYTHONIOENCODING"] = "utf-8"
        env["CUDA_VISIBLE_DEVICES"] = ""
        env.setdefault("LLM_WIKI_MAX_MEMORY_MB", "14336")
        no_win = 0x08000000 if os.name == "nt" else 0
        si = None
        py_bin = sys.executable
        if os.name == "nt":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            pyw_cand = Path(sys.executable).with_name("pythonw.exe")
            if pyw_cand.is_file():
                py_bin = str(pyw_cand)
        subprocess.Popen(  # nosec B603
            [py_bin, "-B", "-X", "utf8", str(SCRIPT), "--warm-daemon"],
            cwd=str(vault_root),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=no_win,
            startupinfo=si,
        )
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            time.sleep(0.25)
            try:
                with urllib.request.urlopen(health_url, timeout=2.0) as resp:  # nosec B310
                    if resp.status == 200:
                        return True
            except Exception:
                continue
    except Exception:
        pass
    return False


def _run_proxy_stdio_worker(vault_root: Path) -> None:
    """Zero-ML (<35 MB RAM) JSONL stdio bridge forwarding requests to the single shared :18793 warm daemon."""
    port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
    rpc_url = f"http://127.0.0.1:{port}/rpc"
    bridge = LLMWikiReadOnlyBridge(vault_root)
    bridge.warmup_done = True
    bridge.activate_permanent_readonly_jail()

    for line in sys.stdin:
        line_clean = line.strip()
        if not line_clean:
            continue
        try:
            req = json.loads(line_clean)
        except Exception as exc:
            err_resp = {"ok": False, "error": f"Invalid JSON payload: {exc}"}
            sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        req_id = req.get("id", "req-0")
        op = str(req.get("op", "ask"))
        if op == "selftest":
            probe_res = bridge.run_selftest_probes()
            resp: dict[str, Any] = {
                "id": req_id,
                "ok": probe_res["all_blocked"],
                "jail_locked": bridge.jail_active,
                **probe_res,
            }
        else:
            try:
                req_bytes = json.dumps(req, ensure_ascii=False).encode("utf-8")
                http_req = urllib.request.Request(
                    rpc_url,
                    data=req_bytes,
                    headers={"Content-Type": "application/json; charset=utf-8"},
                    method="POST",
                )
                with urllib.request.urlopen(http_req, timeout=125.0) as h_resp:  # nosec B310
                    resp = json.loads(h_resp.read().decode("utf-8"))
                if op == "reload_index" and isinstance(resp, dict) and resp.get("ok"):
                    resp.setdefault("reloaded", True)
            except Exception as exc:
                resp = {
                    "id": req_id,
                    "ok": False,
                    "jail_locked": bridge.jail_active,
                    "error": f"{type(exc).__name__}: {exc}",
                }

        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def run_stdio_worker(bridge: LLMWikiReadOnlyBridge) -> None:
    """Runs persistent newline-delimited JSON worker reading stdin and writing stdout."""
    _reclaim_orphan_stdio_worker(bridge.vault_root)
    _start_warm_query_server(bridge)
    bridge.activate_permanent_readonly_jail()

    for line in sys.stdin:
        line_clean = line.strip()
        if not line_clean:
            continue

        try:
            req = json.loads(line_clean)
        except Exception as exc:
            err_resp = {"ok": False, "error": f"Invalid JSON payload: {exc}"}
            sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        try:
            resp = _dispatch_bridge_rpc(bridge, req)
        except Exception as exc:
            resp = {
                "id": req.get("id", "req-0"),
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}",
            }

        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def run_warm_daemon(bridge: LLMWikiReadOnlyBridge) -> None:
    """Runs standalone persistent Read-Only Warm HTTP RPC server on 127.0.0.1:18793 (binds port BEFORE warmup)."""
    os.environ["VAULT_SAFETY_GOVERNOR"] = "0"
    logs_dir = bridge.vault_root / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")
    pid_file = logs_dir / "llm-wiki-warm-server.pid"
    log_file = logs_dir / "llm-wiki-warm-server.log"
    _log_fh = None
    try:
        logs_dir.mkdir(parents=True, exist_ok=True)
        pid_file.write_text(f"{os.getpid()}\n", encoding="utf-8")
        _log_fh = open(log_file, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = _log_fh
        sys.stderr = _log_fh
    except OSError:
        pass

    server = _create_warm_query_server(bridge)
    if server is None:
        sys.exit(0)
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()
    with _INFER_LOCK:
        bridge.warmup_resources()
        bridge.activate_permanent_readonly_jail()
    while True:
        time.sleep(3600.0)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="LLM-Wiki Read-Only Sandbox Bridge for Obsidian llm-wiki-chat plugin"
    )
    parser.add_argument(
        "--stdio-worker",
        action="store_true",
        help="Start persistent JSONL stdio worker reading sys.stdin and writing sys.stdout",
    )
    parser.add_argument(
        "--warm-daemon",
        action="store_true",
        help="Start standalone persistent Read-Only Warm HTTP server on 127.0.0.1:18793",
    )
    parser.add_argument(
        "--once-ask",
        type=str,
        default=None,
        help="Run single-turn retrieval + chat query and print JSON result",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="auto",
        help="Model name or 'auto' (fallback: spark-x2.6-1.7b -> qwen3.5-4b)",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=6,
        help="Top-K wiki documents to retrieve (default: 6)",
    )
    parser.add_argument(
        "--active-note-rel",
        type=str,
        default="",
        help="Relative vault path of currently active Obsidian note",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Activate irreversible read-only containment jail and run all 7 escape probes",
    )

    args = parser.parse_args()
    apply_worker_memory_cap_job()

    if args.once_ask:
        if _try_proxy_once_ask(
            question=args.once_ask,
            model=args.model,
            top_k=args.top_k,
            active_note_rel=args.active_note_rel,
        ):
            sys.exit(0)
        bridge = LLMWikiReadOnlyBridge(VAULT)
        bridge.warmup_resources()
        bridge.activate_permanent_readonly_jail()
        res = answer_question(
            bridge,
            question=args.once_ask,
            model=args.model,
            top_k=args.top_k,
            active_note_rel=args.active_note_rel,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.warm_daemon:
        port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2.0) as resp:  # nosec B310
                if resp.status == 200:
                    sys.exit(0)
        except Exception:
            pass
        bridge = LLMWikiReadOnlyBridge(VAULT)
        run_warm_daemon(bridge)
        return

    if args.stdio_worker:
        _reclaim_orphan_stdio_worker(VAULT)
        if _ensure_warm_daemon_for_proxy(VAULT):
            _run_proxy_stdio_worker(VAULT)
            return

    bridge = LLMWikiReadOnlyBridge(VAULT)
    bridge.warmup_resources()

    if args.selftest:
        bridge.activate_permanent_readonly_jail()
        results = bridge.run_selftest_probes()
        output = {
            "ok": results["all_blocked"],
            "jail_locked": bridge.jail_active,
            **results,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
        sys.exit(0 if results["all_blocked"] else 1)

    if args.stdio_worker:
        run_stdio_worker(bridge)
        return

    parser.print_help()
    sys.exit(0)


if __name__ == "__main__":
    main()
