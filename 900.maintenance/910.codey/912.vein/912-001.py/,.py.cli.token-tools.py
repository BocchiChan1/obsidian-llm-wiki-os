#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# @spec-list:start
# - plane: routing
# - archetype: cli
# - mechanics: route, query, pipeline
# - resource: lancedb, harrier-gpu, vault-md, os-proc
# - binding: obsidian
# - effect: effect/fs-read, effect/proc-spawn
# - contract: cli-argparse, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
"""
file_id: "toktools01"
,.py.cli.token-tools.py — Herdr & Multi-CLI Token-Saving + Harrier/LanceDB/OpenDecider Toolkit

Replaces raw full-tree grep/Read with:
  1. Vector DB + Embedding + Decision AI (Harrier-OSS-v1-0.6B 1024d + LanceDB Hybrid + OpenDecider-small P>=0.85):
     - hsearch "<query>" [--table skills|docs|vault|memory] [--top 5]
     - hsolve  "<query>" [--execute] [--threshold 0.85]
     - hskill  "<query>" [--top 5] [--threshold 0.85]
     - hroute  "<query>" [--baking <name>] [--run] [--fast]
  2. Token-Saving Structural Inspection & Resolution Tools (85-95% token reduction):
     - tskeleton <file_or_id> [--max-lines 100]  (YAML + Markdown heading tree OR Python AST classes/defs with line ranges)
     - tslice    <file_or_id> <target>           (Extract specific Markdown heading section, Python def/class, or start:end lines)
     - tid       <id_or_stem>                    (O(1) file_id <-> live path & stem resolution)
     - tlinks    <file_or_id>                    (Resolve ids_outlink file_ids & body links to live paths)
     - tsha      <file_or_id...>                 (Compact SHA12/SHA256 + UTF-8/BOM/newline check + line count)
     - tdiff     [--stat]                        (Compact git status & diff summary without raw diff flood)
     - list                                      (Print compact command reference card)
"""
from __future__ import annotations

import argparse
from typing import Any
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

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


NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
CREATE_NO_WINDOW = NO_WINDOW
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000 if sys.platform == "win32" else 0


def apply_below_normal_worker_priority() -> bool:
    """Lower CLI worker priority to BELOW_NORMAL_PRIORITY_CLASS (0x4000) so Obsidian.exe (NORMAL) preempts in <0.1ms."""
    if os.name != "nt":
        return False
    if os.environ.get("VAULT_FOREGROUND_INTERACTIVE") == "1":
        return False
    exe_low = Path(sys.executable or "").name.lower()
    if exe_low in {"obsidian.exe", "obsidian", "schtasks.exe", "schtasks", "herdr.exe", "explorer.exe"}:
        return False
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.argtypes = []
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.GetPriorityClass.argtypes = [ctypes.c_void_p]
        k32.GetPriorityClass.restype = ctypes.c_ulong
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        k32.SetPriorityClass.restype = ctypes.c_bool
        proc_h = k32.GetCurrentProcess()
        cur_prio = k32.GetPriorityClass(proc_h)
        if cur_prio in (0x00000040, 0x00004000):
            return True
        return bool(k32.SetPriorityClass(proc_h, 0x00004000))
    except OSError:
        return False

# ---------------------------------------------------------------------------
# Kernel-Safe Cross-Process Heavy Model Mutex & Commit-Charge Guard
# ---------------------------------------------------------------------------
def _avail_commit_gb() -> float:
    if os.name != "nt":
        return 64.0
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

        ms = _MEMSTAT()
        ms.dwLength = ctypes.sizeof(_MEMSTAT)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            return float(ms.ullAvailPageFile) / 1_000_000_000.0
    except OSError:
        return 64.0
    return 64.0


def _win_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name != "nt":
        return False
    try:
        import ctypes

        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return False
        try:
            code = ctypes.c_ulong(0)
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            return bool(ok and code.value == 259)
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    except OSError:
        return False


class _HeavyInferLockCtx:
    def __init__(self, timeout_sec: float = 180.0) -> None:
        self.timeout_sec = max(1.0, float(timeout_sec))
        self._handle: int = 0
        self._posix_fd: int | None = None
        self._prev_owner: str | None = None
        self._owns_env: bool = False
        self.state: dict[str, Any] = {"acquired": False, "reused_owner": False}

    def __enter__(self) -> dict[str, Any]:
        os.environ.setdefault("OMP_NUM_THREADS", "4")
        os.environ.setdefault("MKL_NUM_THREADS", "4")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        prio_applied = apply_below_normal_worker_priority()

        owner_raw = (os.environ.get("VAULT_HEAVY_INFER_LOCK_OWNER") or "").strip()
        if owner_raw.isdigit() and _win_pid_alive(int(owner_raw)):
            self.state = {
                "acquired": True,
                "reused_owner": True,
                "owner_pid": int(owner_raw),
                "below_normal_priority": prio_applied,
            }
            return self.state

        if os.name == "nt":
            import ctypes
            import gc

            k32 = ctypes.windll.kernel32
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            k32.CreateMutexW.restype = ctypes.c_void_p
            h = k32.CreateMutexW(None, False, "Local\\VaultHeavyModelInferMutex")
            if h:
                wait_ms = int(self.timeout_sec * 1000.0)
                rc = k32.WaitForSingleObject(ctypes.c_void_p(h), ctypes.c_ulong(wait_ms))
                if rc in (0, 0x00000080):
                    self._handle = int(h)
                    for _ in range(16):
                        if _avail_commit_gb() >= 3.5:
                            break
                        gc.collect()
                        import time as _t
                        _t.sleep(0.5)
                else:
                    k32.CloseHandle(ctypes.c_void_p(h))
        else:
            try:
                import fcntl  # type: ignore[import-not-found]
                import tempfile
                import time as _t

                lock_path = Path(tempfile.gettempdir()) / "vault_heavy_model_infer.lock"
                fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
                deadline = _t.monotonic() + self.timeout_sec
                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        self._posix_fd = fd
                        break
                    except OSError:
                        if _t.monotonic() >= deadline:
                            os.close(fd)
                            break
                        _t.sleep(0.05)
            except (ImportError, OSError):
                pass
        self._prev_owner = os.environ.get("VAULT_HEAVY_INFER_LOCK_OWNER")
        os.environ["VAULT_HEAVY_INFER_LOCK_OWNER"] = str(os.getpid())
        self._owns_env = True
        self.state = {"acquired": True, "reused_owner": False, "owner_pid": os.getpid()}
        return self.state

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._owns_env:
            if self._prev_owner is None:
                os.environ.pop("VAULT_HEAVY_INFER_LOCK_OWNER", None)
            else:
                os.environ["VAULT_HEAVY_INFER_LOCK_OWNER"] = self._prev_owner
        if self._handle and os.name == "nt":
            try:
                import ctypes

                k32 = ctypes.windll.kernel32
                k32.ReleaseMutex(ctypes.c_void_p(self._handle))
                k32.CloseHandle(ctypes.c_void_p(self._handle))
            except OSError:
                pass
            self._handle = 0
        if self._posix_fd is not None:
            try:
                import fcntl  # type: ignore[import-not-found]

                fcntl.flock(self._posix_fd, fcntl.LOCK_UN)
            except (ImportError, OSError):
                pass
            try:
                os.close(self._posix_fd)
            except OSError:
                pass
            self._posix_fd = None


def _heavy_model_infer_lock(timeout_sec: float = 180.0) -> _HeavyInferLockCtx:
    return _HeavyInferLockCtx(timeout_sec=timeout_sec)



def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir()):  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in [cur.parent, *cur.parents]:
        if _is_vault_root(p):
            return p
    for p in [cur.parent, *cur.parents]:
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


VAULT = _resolve_vault()
# [[910.codey]] - 코드 인프라
PY_DIR = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
HARRIER_PY = PY_DIR / ",.py.embedding.harrier-lancedb.py"
DECIDER_PY = PY_DIR / ",.py.baking.decider.py"
RAG_CLI_PY = PY_DIR / ",.py.rag.cli.py"
MEM_EMBED_PY = PY_DIR / ",.py.embedding.memory.py"
TELEOCR_PY = PY_DIR / ",.py.doc.teleocr-parse.py"
# [[910.codey]] - 코드 인프라
LIFECYCLE_PY = VAULT / "900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py"
# [[910.codey]] - 코드 인프라
REGISTRY_MD = VAULT / "900.maintenance/910.codey/912.vein/912-006.md/,.md.registry.id.md"
# [[910.codey]] - 코드 인프라
FID_CACHE_JSON = VAULT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/.file-id-index.cache.json")


# ---------------------------------------------------------------------------
# Fast O(1) / Registry ID <-> Path Resolver
# ---------------------------------------------------------------------------
def _load_id_maps() -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Return (id_to_relpath, stem_to_id, id_to_stem)."""
    id_to_rel: dict[str, str] = {}
    stem_to_id: dict[str, str] = {}
    id_to_stem: dict[str, str] = {}

    if FID_CACHE_JSON.is_file():
        try:
            data = json.loads(FID_CACHE_JSON.read_text(encoding="utf-8", errors="ignore"))
            entries = data.get("entries", data) if isinstance(data, dict) else {}
            if isinstance(entries, dict):
                for fid, val in entries.items():
                    rel = val.get("path", val) if isinstance(val, dict) else str(val)
                    if isinstance(rel, str) and rel:
                        rel_norm = rel.replace("\\", "/")
                        id_to_rel[fid] = rel_norm
                        base = rel_norm.split("/")[-1]
                        stem = base[:-3] if base.endswith(".md") else base
                        id_to_stem[fid] = stem
                        stem_to_id[stem] = fid
                        stem_to_id[stem.lower()] = fid
        except Exception:
            pass

    if REGISTRY_MD.is_file():
        try:
            text = REGISTRY_MD.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"^\|\s*`([^`]+)`\s*\|\s*\[\[([^\]|#\\]+)", text, re.MULTILINE):
                fid, raw_target = m.group(1).strip(), m.group(2).strip().rstrip("\\")
                rel_norm = raw_target.replace("\\", "/")
                base = rel_norm.split("/")[-1]
                stem = base[:-3] if base.endswith(".md") else base
                if fid not in id_to_stem:
                    id_to_stem[fid] = stem
                if "/" in rel_norm and fid not in id_to_rel:
                    id_to_rel[fid] = rel_norm
                stem_to_id.setdefault(stem, fid)
                stem_to_id.setdefault(stem.lower(), fid)
                for ext in (".py", ".bat", ".vbs", ".ps1", ".yaml", ".yml", ".json", ".xml"):
                    if stem.endswith(ext):
                        stem_to_id.setdefault(stem[: -len(ext)], fid)
                        stem_to_id.setdefault(stem[: -len(ext)].lower(), fid)
        except Exception:
            pass

    return id_to_rel, stem_to_id, id_to_stem


def resolve_target_path(target: str) -> Path:
    """Resolve a path, stem, or 10-char file_id to an existing Path in VAULT."""
    cand = Path(target)
    if cand.is_file():
        return cand.resolve()
    cand_v = VAULT / target
    if cand_v.is_file():
        return cand_v.resolve()
    if not target.endswith(".md") and (VAULT / (target + ".md")).is_file():
        return (VAULT / (target + ".md")).resolve()

    id_to_rel, stem_to_id, id_to_stem = _load_id_maps()
    key = target.strip()
    if key.startswith("[[") and key.endswith("]]"):
        key = key[2:-2].split("|")[0].split("#")[0].strip()

    key_variants = [key]
    if key.startswith("."):
        key_variants.append("," + key)
    elif not key.startswith(","):
        key_variants.append(",." + key)
        key_variants.append("," + key)

    for fast_dir in (
        PY_DIR,
        VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness"),
        VAULT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test"),
    ):
        for kv in key_variants:
            for cand_name in (kv, kv + ".py"):
                fp = fast_dir / cand_name
                if fp.is_file():
                    return fp.resolve()

    fid = None
    for kv in key_variants:
        if kv in id_to_rel or kv in id_to_stem:
            fid = kv
            break
        fid = stem_to_id.get(kv) or stem_to_id.get(kv.lower())
        if fid:
            key = kv
            break

    if fid and fid in id_to_rel:
        p = VAULT / id_to_rel[fid]
        if p.is_file():
            return p.resolve()

    search_names: set[str] = set()
    for kv in key_variants:
        search_names.add(kv)
        search_names.add(kv + ".md")
    if fid and fid in id_to_stem:
        st = id_to_stem[fid]
        search_names.add(st)
        search_names.add(st + ".md")

    excl = {".git", ".obsidian", "node_modules", "__pycache__", "914-010.lance", _fid_name("epnk3p2mt8", fallback="912-011.npz"), "914-009.onnx"}
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in excl and not d.startswith(".")]
        for f in files:
            if f in search_names or f.lower() in {s.lower() for s in search_names}:
                return (Path(root) / f).resolve()

    # Fallback: scan frontmatter file_id in 900.maintenance
    if re.match(r"^[A-Za-z0-9_.-]{6,32}$", key):
        pat = re.compile(rf"^file_id:\s*['\"]?{re.escape(key)}['\"]?\s*$", re.MULTILINE)
        for root, dirs, files in os.walk(VAULT):
            dirs[:] = [d for d in dirs if d not in excl and not d.startswith(".")]
            for f in files:
                if not f.endswith(".md"):
                    continue
                p = Path(root) / f
                try:
                    if pat.search(p.read_text(encoding="utf-8", errors="ignore")[:2500]):
                        return p.resolve()
                except Exception:
                    continue

    raise FileNotFoundError(f"Cannot resolve target file or file_id: {target}")


# ---------------------------------------------------------------------------
# 1. Vector DB + Embedding + Decision AI Commands (hsearch, hsolve, hskill, hroute)
# ---------------------------------------------------------------------------
def _missing_optional_module(path: Path) -> int:
    payload = {
        "ok": False,
        "error": "optional module not bundled in public core",
        "missing": str(path),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 2


def _run_py(script: Path, args: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    if not script.is_file():
        return _missing_optional_module(script)
    cmd = [sys.executable, "-B", "-X", "utf8", str(script), *args]
    proc = subprocess.run(
        cmd,
        cwd=str(VAULT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        creationflags=CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS,
    )
    if proc.stdout:
        sys.stdout.write(proc.stdout)
        sys.stdout.flush()
    if proc.stderr:
        sys.stderr.write(proc.stderr)
        sys.stderr.flush()
    return proc.returncode


def _stack_path() -> Path:
    return VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") / ",.code-harness.stack.py"


def _stack():
    key = "code_harness_harrier_stack"
    hit = sys.modules.get(key)
    if hit is not None and hasattr(hit, "load"):
        return hit
    path = _stack_path()
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


def _print_stack_search(query: str, table: str, top: int, use_reranker: bool = True) -> int:
    if not _stack_path().is_file():
        return _missing_optional_module(_stack_path())
    with _heavy_model_infer_lock():
        return _print_stack_search_locked(query, table, top, use_reranker=use_reranker)


def _print_stack_search_locked(query: str, table: str, top: int, use_reranker: bool = True) -> int:
    st = _stack()
    if st is None:
        return _missing_optional_module(_stack_path())
    hits = st.search(query, top_k=max(int(top) * 8, 32), use_reranker=False)
    pool = [dict(row) for row in hits if row.get("table") == table][: max(int(top) * 3, 12)]
    if use_reranker and pool and query.strip():
        hd = st.load()
        lc = hd._get_lifecycle_mod() if hasattr(hd, "_get_lifecycle_mod") else None
        if lc is not None:
            for item in pool:
                item["_rerank_text"] = (
                    f"{item.get('stem', '')} | {item.get('title', '')} | "
                    f"{item.get('desc', '')} | {item.get('file_path', '')}"
                )
            pool = lc.rerank_candidates(
                query,
                pool,
                text_key="_rerank_text",
                top_n=int(top),
                blend_key="hybrid_score",
                blend_alpha=0.45,
            )
            for item in pool:
                item.pop("_rerank_text", None)
    picked = pool[: int(top)]
    print(json.dumps(picked, ensure_ascii=False, indent=2))
    return 0


def cmd_hsearch(args: argparse.Namespace) -> int:
    table = args.table.lower()
    use_rk = not bool(getattr(args, "no_rerank", False))
    if table in ("skills", "docs"):
        if _stack() is None:
            return _missing_optional_module(_stack_path())
        return _print_stack_search(args.query, table, args.top, use_reranker=use_rk)
    if table == "memory":
        if not MEM_EMBED_PY.is_file():
            return _missing_optional_module(MEM_EMBED_PY)
        with _heavy_model_infer_lock():
            return _run_py(MEM_EMBED_PY, ["cross-search", args.query, "--top", str(args.top)])
    if table in ("vault", "wiki"):
        wiki_py = _resolve_wiki_engine_script()
        if not wiki_py.is_file():
            return _missing_optional_module(wiki_py)
        with _heavy_model_infer_lock():
            try:
                spec = importlib.util.spec_from_file_location("toktools_wiki_engine", wiki_py)
                if spec and spec.loader:
                    mod = sys.modules.get("toktools_wiki_engine")
                    if mod is None:
                        mod = importlib.util.module_from_spec(spec)
                        sys.modules["toktools_wiki_engine"] = mod
                        spec.loader.exec_module(mod)
                    res = mod.query_wiki(args.query, top=int(args.top), use_reranker=use_rk)
                    print(json.dumps(res, ensure_ascii=False, indent=2))
                    return 0
            except Exception:
                pass
            sub_args = ["query", args.query, "--top", str(args.top)]
            if not use_rk:
                sub_args.append("--no-rerank")
            return _run_py(wiki_py, sub_args)
    if _stack() is None:
        return _missing_optional_module(_stack_path())
    rc1 = _print_stack_search(args.query, "skills", args.top, use_reranker=use_rk)
    rc2 = _print_stack_search(args.query, "docs", args.top, use_reranker=use_rk)
    return 0 if (rc1 == 0 and rc2 == 0) else (rc1 or rc2)


def cmd_hsolve(args: argparse.Namespace) -> int:
    if not HARRIER_PY.is_file():
        return _missing_optional_module(HARRIER_PY)
    cli_args = ["solve-maintenance", "--query", args.query, "--threshold", str(args.threshold)]
    if args.execute:
        cli_args.append("--execute")
    with _heavy_model_infer_lock():
        return _run_py(HARRIER_PY, cli_args)


def cmd_hskill(args: argparse.Namespace) -> int:
    if not _stack_path().is_file():
        return _missing_optional_module(_stack_path())
    if not HARRIER_PY.is_file():
        return _missing_optional_module(HARRIER_PY)
    with _heavy_model_infer_lock():
        return _cmd_hskill_locked(args)


def _cmd_hskill_locked(args: argparse.Namespace) -> int:
    st = _stack()
    if st is None:
        return _missing_optional_module(_stack_path())
    if not HARRIER_PY.is_file():
        return _missing_optional_module(HARRIER_PY)
    hd = st.load()
    limit = max(int(args.top), 1)
    use_rk = not bool(getattr(args, "no_rerank", False))
    candidates = hd.hybrid_search_rows(args.query, group_filter="skill", top_k=max(limit * 2, 12), use_reranker=use_rk)
    ranked = hd.decider_rank_candidates(args.query, candidates, limit=limit, use_decider=True)
    kept = [
        row
        for row in ranked
        if float(row.get("final_score", row.get("hybrid_score", 0))) >= float(args.threshold)
    ]
    print(json.dumps(kept, ensure_ascii=False, indent=2))
    return 0


def cmd_hroute(args: argparse.Namespace) -> int:
    if not DECIDER_PY.is_file():
        return _missing_optional_module(DECIDER_PY)
    cli_args: list[str] = []
    if args.fast:
        cli_args.append("--fast")
    cli_args.extend(["route", "--query", args.query])
    if args.baking:
        cli_args.extend(["--baking", args.baking])
    if args.run:
        cli_args.append("--run")
    return _run_py(DECIDER_PY, cli_args)


# ---------------------------------------------------------------------------
# 2. Token-Saving Structural Tools (tskeleton, tslice, tid, tlinks, tsha, tdiff)
# ---------------------------------------------------------------------------
def cmd_tid(args: argparse.Namespace) -> int:
    id_to_rel, stem_to_id, id_to_stem = _load_id_maps()
    q = args.query.strip()
    if q.startswith("[[") and q.endswith("]]"):
        q = q[2:-2].split("|")[0].split("#")[0].strip()
    if q.endswith(".md"):
        q = q[:-3]

    try:
        p = resolve_target_path(q)
        rel = p.relative_to(VAULT).as_posix()
        fid = ""
        if p.suffix.lower() == ".md":
            head = p.read_text(encoding="utf-8", errors="ignore")[:2500]
            m = re.search(r"^file_id:\s*['\"]?([A-Za-z0-9_.-]+)['\"]?\s*$", head, re.MULTILINE)
            if m:
                fid = m.group(1).strip()
        if not fid:
            fid = stem_to_id.get(p.stem) or stem_to_id.get(p.name) or "N/A"
        print(f"file_id : {fid}")
        print(f"stem    : {p.stem}")
        print(f"path    : {rel}")
        print(f'outlink : - "{fid}"  # {p.stem}')
        return 0
    except FileNotFoundError:
        if q in id_to_stem or q in id_to_rel:
            st = id_to_stem.get(q, "N/A")
            rel = id_to_rel.get(q, "N/A")
            print(f"file_id : {q}")
            print(f"stem    : {st}")
            print(f"path    : {rel}")
            print(f'outlink : - "{q}"  # {st}')
            return 0
        print(f"[MISS] Not found in registry or vault: {args.query}", file=sys.stderr)
        return 1


def cmd_tskeleton(args: argparse.Namespace) -> int:
    p = resolve_target_path(args.target)
    rel = p.relative_to(VAULT).as_posix()
    text = p.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    print(f"=== SKELETON: {rel} ({len(lines)} lines, {p.stat().st_size} bytes) ===")

    if p.suffix.lower() == ".py":
        try:
            tree = ast.parse(text)
            doc = ast.get_docstring(tree)
            if doc:
                first_doc = doc.strip().splitlines()[0]
                print(f'  [module doc] "{first_doc[:100]}"')
            shown = 0
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    arg_names = [a.arg for a in node.args.args]
                    end_ln = getattr(node, "end_lineno", node.lineno)
                    print(f"  L{node.lineno:04d}-L{end_ln:04d}  def {node.name}({', '.join(arg_names)})")
                    shown += 1
                elif isinstance(node, ast.ClassDef):
                    end_ln = getattr(node, "end_lineno", node.lineno)
                    print(f"  L{node.lineno:04d}-L{end_ln:04d}  class {node.name}:")
                    shown += 1
                    for sub in node.body:
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            s_args = [a.arg for a in sub.args.args]
                            s_end = getattr(sub, "end_lineno", sub.lineno)
                            print(f"    L{sub.lineno:04d}-L{s_end:04d}  .{sub.name}({', '.join(s_args)})")
                if shown >= args.max_lines:
                    print(f"  ... (truncated at {args.max_lines} top-level symbols)")
                    break
            return 0
        except SyntaxError as exc:
            print(f"  [AST SyntaxError] {exc}")

    # Markdown / YAML / general text skeleton
    fm_end = 0
    if lines and lines[0].strip() == "---":
        for idx in range(1, min(len(lines), 120)):
            if lines[idx].strip() == "---":
                fm_end = idx + 1
                break
        print(f"  L0001-L{fm_end:04d}  [YAML Frontmatter]")
        for idx in range(1, fm_end - 1):
            ln = lines[idx]
            if re.match(r"^(title|file_id|type|category|aliases|skill_spec|rule_spec):", ln):
                print(f"    {ln[:100]}")

    in_fence = False
    headings: list[tuple[int, int, str]] = []
    for idx in range(fm_end, len(lines)):
        ln = lines[idx]
        if re.match(r"^\s*(`{3,}|~{3,})", ln):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        hm = re.match(r"^(#{1,6})\s+(.+)$", ln)
        if hm:
            headings.append((idx + 1, len(hm.group(1)), hm.group(2).strip()))

    for i, (start_ln, lvl, title) in enumerate(headings[: args.max_lines]):
        end_ln = headings[i + 1][0] - 1 if i + 1 < len(headings) else len(lines)
        indent = "  " * (lvl - 1)
        print(f"  L{start_ln:04d}-L{end_ln:04d}  {indent}{'#' * lvl} {title}")

    if not headings and fm_end == 0:
        for idx, ln in enumerate(lines[: min(30, args.max_lines)], 1):
            print(f"  L{idx:04d}: {ln[:100]}")
    return 0


def cmd_tslice(args: argparse.Namespace) -> int:
    p = resolve_target_path(args.target)
    rel = p.relative_to(VAULT).as_posix()
    text = p.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    spec = args.selector.strip()

    # 1) Line range selector: "10:50" or "L10-L50" or "10-50"
    m_range = re.match(r"^L?(\d+)\s*[:\-]\s*L?(\d+)$", spec, re.IGNORECASE)
    if m_range:
        s_ln = max(1, int(m_range.group(1)))
        e_ln = min(len(lines), int(m_range.group(2)))
        print(f"=== SLICE {rel} L{s_ln}-L{e_ln} ===")
        for idx in range(s_ln, e_ln + 1):
            print(f"{idx:04d}: {lines[idx - 1]}")
        return 0

    # 2) Python AST symbol selector
    if p.suffix.lower() == ".py":
        try:
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == spec:
                    s_ln = node.lineno
                    e_ln = getattr(node, "end_lineno", min(len(lines), s_ln + 80))
                    print(f"=== SLICE {rel} symbol={spec} (L{s_ln}-L{e_ln}) ===")
                    for idx in range(s_ln, e_ln + 1):
                        print(f"{idx:04d}: {lines[idx - 1]}")
                    return 0
        except Exception:
            pass

    # 3) Markdown heading / keyword selector
    if spec.lower() in ("yaml", "frontmatter", "fm"):
        if lines and lines[0].strip() == "---":
            for idx in range(1, min(len(lines), 150)):
                if lines[idx].strip() == "---":
                    print(f"=== SLICE {rel} YAML (L1-L{idx + 1}) ===")
                    for k in range(1, idx + 2):
                        print(f"{k:04d}: {lines[k - 1]}")
                    return 0

    in_fence = False
    match_start = -1
    match_lvl = 0
    match_end = len(lines)
    q_low = spec.lower()

    for idx, ln in enumerate(lines, 1):
        if re.match(r"^\s*(`{3,}|~{3,})", ln):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        hm = re.match(r"^(#{1,6})\s+(.+)$", ln)
        if hm:
            lvl = len(hm.group(1))
            htext = hm.group(2).strip()
            if match_start == -1:
                if q_low in htext.lower() or re.match(rf"^{re.escape(spec)}\b", htext):
                    match_start = idx
                    match_lvl = lvl
            else:
                if lvl <= match_lvl:
                    match_end = idx - 1
                    break

    if match_start != -1:
        print(f"=== SLICE {rel} heading='{spec}' (L{match_start}-L{match_end}) ===")
        for idx in range(match_start, match_end + 1):
            print(f"{idx:04d}: {lines[idx - 1]}")
        return 0

    # 4) Fallback: keyword context window (+/- 6 lines around matching lines)
    hit_indices = [i for i, ln in enumerate(lines, 1) if q_low in ln.lower()]
    if hit_indices:
        shown_lines: set[int] = set()
        for h in hit_indices[:5]:
            for k in range(max(1, h - 5), min(len(lines), h + 6) + 1):
                shown_lines.add(k)
        ordered = sorted(shown_lines)[:80]
        print(f"=== SLICE {rel} keyword='{spec}' ({len(hit_indices)} hits) ===")
        prev = 0
        for idx in ordered:
            if prev and idx > prev + 1:
                print("  ...")
            print(f"{idx:04d}: {lines[idx - 1]}")
            prev = idx
        return 0

    print(f"[MISS] Selector '{spec}' not found in {rel}", file=sys.stderr)
    return 1


def cmd_tlinks(args: argparse.Namespace) -> int:
    p = resolve_target_path(args.target)
    rel = p.relative_to(VAULT).as_posix()
    text = p.read_text(encoding="utf-8", errors="ignore")
    id_to_rel, stem_to_id, id_to_stem = _load_id_maps()

    print(f"=== LINKS: {rel} ===")
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if m:
        fm = m.group(1)
        b = re.search(r"^ids_outlink:(.*?)(?=^[A-Za-z_][\w-]*:|\Z)", fm, re.MULTILINE | re.DOTALL)
        if b:
            print("[ids_outlink]")
            for ln in b.group(1).splitlines():
                ln_s = ln.strip()
                if not ln_s.startswith("-"):
                    continue
                # Match either `- "<fid>"  # <stem>` or `- "[[<stem>]]"`
                m_fid = re.match(r'^-\s*["\']?([A-Za-z0-9_.-]+)["\']?(?:\s*#\s*(.+))?$', ln_s)
                if m_fid:
                    fid = m_fid.group(1).strip()
                    comment_stem = (m_fid.group(2) or "").strip()
                    resolved_stem = id_to_stem.get(fid, comment_stem or "UNRESOLVED")
                    resolved_path = id_to_rel.get(fid, "")
                    print(f"  - {fid} -> {resolved_stem} ({resolved_path or 'registry'})")
                else:
                    print(f"  {ln_s}")
    return 0


def cmd_tsha(args: argparse.Namespace) -> int:
    rc = 0
    for t in args.targets:
        try:
            p = resolve_target_path(t)
            raw = p.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            bom = raw.startswith(b"\xef\xbb\xbf")
            crlf = b"\r\n" in raw
            lines = raw.count(b"\n") + (1 if raw and not raw.endswith(b"\n") else 0)
            rel = p.relative_to(VAULT).as_posix()
            print(
                f"{sha[:12]}  full={sha}  lines={lines}  bytes={len(raw)}  "
                f"bom={bom}  eol={'CRLF' if crlf else 'LF'}  {rel}"
            )
        except Exception as exc:
            print(f"[ERR] {t}: {exc}", file=sys.stderr)
            rc = 1
    return rc


def cmd_tdiff(args: argparse.Namespace) -> int:
    cmd = ["git", "status", "--short"]
    proc = subprocess.run(
        cmd,
        cwd=str(VAULT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        timeout=30,
        creationflags=NO_WINDOW,
    )
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    print(f"=== GIT STATUS COMPACT ({len(lines)} modified/untracked) ===")
    for ln in lines[:60]:
        print(" ", ln)
    if len(lines) > 60:
        print(f"  ... (+{len(lines) - 60} more)")
    if args.stat:
        p2 = subprocess.run(
            ["git", "diff", "--stat"],
            cwd=str(VAULT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=30,
            creationflags=NO_WINDOW,
        )
        for ln in p2.stdout.splitlines()[-25:]:
            print(" ", ln)
    return 0


def _run_harrier_decider(sub_args: list[str]) -> int:
    if not _stack_path().is_file():
        return _missing_optional_module(_stack_path())
    if not HARRIER_PY.is_file():
        return _missing_optional_module(HARRIER_PY)
    st = _stack()
    if st is None:
        return _missing_optional_module(_stack_path())
    with _heavy_model_infer_lock():
        return int(st.load().main(sub_args))


def cmd_houtlink(args: argparse.Namespace) -> int:
    sub_args = ["outlink", args.target]
    if args.apply:
        sub_args.append("--apply")
    if args.fast:
        sub_args.append("--fast")
    return _run_harrier_decider(sub_args)


def cmd_hspec(args: argparse.Namespace) -> int:
    return _run_harrier_decider(["spec", args.target])


def cmd_hclassify(args: argparse.Namespace) -> int:
    sub_args = ["classify", args.target]
    if args.body:
        sub_args.extend(["--body", args.body])
    return _run_harrier_decider(sub_args)


def cmd_hcode(args: argparse.Namespace) -> int:
    return _run_harrier_decider(["code", args.target])


def cmd_husched(args: argparse.Namespace) -> int:
    sync_py = PY_DIR / ",.py.university.schedule-harrier-sync.py"
    router_py = PY_DIR / ",.py.schedule.variable-router.py"
    if not sync_py.is_file():
        return _missing_optional_module(sync_py)
    mode = getattr(args, "mode", "sync") or "sync"
    sub_args = [mode]
    if getattr(args, "dry_run", False) and mode == "sync":
        sub_args.append("--dry-run")
    if getattr(args, "course", ""):
        sub_args.extend(["--course", args.course])
    with _heavy_model_infer_lock():
        rc = _run_py(sync_py, sub_args)
    if rc == 0 and mode == "sync" and not getattr(args, "dry_run", False):
        if not router_py.is_file():
            return _missing_optional_module(router_py)
        rc2 = _run_py(router_py, ["--export", "--sync-routine"])
        return rc2
    return rc


def cmd_tcheck(args: argparse.Namespace) -> int:
    gate_py = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.test.protocol-gate.py"
    if getattr(args, "sweep", False):
        sub_args = ["sweep-auto-promote"]
        if getattr(args, "apply", False):
            sub_args.append("--apply")
        return _run_py(gate_py, sub_args)
    if getattr(args, "compile_failures", False):
        return _run_py(gate_py, ["compile-failure-skill"])
    if getattr(args, "criteria", False) and getattr(args, "target", ""):
        p_c = resolve_target_path(args.target)
        return _run_py(gate_py, ["polyglot-criteria", "--candidate", str(p_c)])
    if getattr(args, "status", False) or not getattr(args, "target", ""):
        return _run_py(gate_py, ["status"])
    p = resolve_target_path(args.target)
    if getattr(args, "promote", False):
        sub_args = ["run", "--candidate", str(p)]
        if getattr(args, "test", ""):
            sub_args.extend(["--test", args.test])
        if getattr(args, "target_name", ""):
            sub_args.extend(["--target-name", args.target_name])
        if getattr(args, "keep_candidate", False):
            sub_args.append("--keep-candidate")
        return _run_py(gate_py, sub_args)
    sub_args = ["step1-check", "--candidate", str(p)]
    if getattr(args, "autofix", False):
        sub_args.append("--autofix")
    if getattr(args, "test", ""):
        sub_args.extend(["--test", args.test])
    if getattr(args, "target_name", ""):
        sub_args.extend(["--target-name", args.target_name])
    if getattr(args, "keep_candidate", False):
        sub_args.append("--keep-candidate")
    if getattr(args, "no_auto_promote", False):
        sub_args.append("--no-auto-promote")
    return _run_py(gate_py, sub_args)


def cmd_tgrep(args: argparse.Namespace) -> int:
    wiki_py = _resolve_wiki_engine_script()
    with _heavy_model_infer_lock():
        return _run_py(wiki_py, ["grep", args.query, "--top", str(args.top)])


def _resolve_wiki_engine_script() -> Path:
    staged = VAULT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") / ",.test.py.llm-wiki.engine.py"
    prod = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.llm-wiki.engine.py"
    # [[911.test]] - 로직
    if Path(__file__).resolve().parent.name == _fid_name("wgw68p7akm", fallback="911.test") and staged.is_file():
        return staged
    return prod


def cmd_twiki(args: argparse.Namespace) -> int:
    wiki_py = _resolve_wiki_engine_script()
    mode = "context-pack" if getattr(args, "fast_pack", False) else "ask"
    with _heavy_model_infer_lock():
        return _run_py(wiki_py, [mode, args.query, "--top", str(args.top)])


def cmd_trename(args: argparse.Namespace) -> int:
    wiki_py = _resolve_wiki_engine_script()
    sub_args = ["rename-audit", args.target]
    if getattr(args, "proposed", ""):
        sub_args.extend(["--proposed", args.proposed])
    if getattr(args, "fast", False):
        sub_args.append("--fast")
    if getattr(args, "model", None):
        sub_args.extend(["--model", args.model])
    if getattr(args, "unload", False):
        sub_args.append("--unload")
    if getattr(args, "fast", False):
        return _run_py(wiki_py, sub_args)
    with _heavy_model_infer_lock():
        return _run_py(wiki_py, sub_args)


def cmd_tcode(args: argparse.Namespace) -> int:
    code_py = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.code.ontology-manager.py"
    return _run_py(code_py, getattr(args, "tcode_args", []))


def cmd_tverify(args: argparse.Namespace) -> int:
    verifier_py = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") / ",.code-harness.outcome-verifier.py"
    return _run_py(verifier_py, getattr(args, "tverify_args", []))


def cmd_tskill(args: argparse.Namespace) -> int:
    std_py = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.skill.ai-standardizer.py"
    sub_args = list(getattr(args, "tskill_args", []) or ["run", "--all"])
    return _run_py(std_py, sub_args)


_RECOVERY_SHORTHANDS: dict[str, str] = {
    "pdf-annot": "heal-pdf-annot",
    "annot": "heal-pdf-annot",
    "topology": "heal-topology",
    "obsidian": "heal-obsidian",
    "tasknotes": "heal-tasknotes",
    "assets": "heal-assets",
    "bilge": "rescue-bilge",
}


def _resolve_recovery_engine_script() -> Path:
    prod = PY_DIR / ",.py.code-harness.recovery-engine.py"
    if prod.is_file():
        return prod
    staged = VAULT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") / ",.py.code-harness.recovery-engine.py"
    return staged


def cmd_trecover(args: argparse.Namespace) -> int:
    rec_py = _resolve_recovery_engine_script()
    raw_args = list(getattr(args, "recover_args", []) or [])
    if not raw_args:
        raw_args = ["status"]
    elif raw_args[0] in _RECOVERY_SHORTHANDS:
        raw_args[0] = _RECOVERY_SHORTHANDS[raw_args[0]]
    return _run_py(rec_py, raw_args)


def cmd_theal(args: argparse.Namespace) -> int:
    rec_py = _resolve_recovery_engine_script()
    raw_args = list(getattr(args, "heal_args", []) or [])
    if not raw_args:
        raw_args = ["status"]
    elif raw_args[0] in _RECOVERY_SHORTHANDS:
        raw_args[0] = _RECOVERY_SHORTHANDS[raw_args[0]]
    return _run_py(rec_py, raw_args)


def cmd_houtbox(args: argparse.Namespace) -> int:
    cls_py = PY_DIR / ",.py.outbox.map-sync.py"
    raw_args = list(getattr(args, "outbox_args", []) or [])
    return _run_py(cls_py, raw_args)


def cmd_tcond(args: argparse.Namespace) -> int:
    cond_py = PY_DIR / ",.py.outbox.condition-gate.py"
    raw_args = [*list(getattr(args, "cond_args", []) or []), *list(getattr(args, "_extra_args", []) or [])]
    if not raw_args:
        raw_args = ["status"]
    return _run_py(cond_py, raw_args)


def _resolve_teleocr_script() -> Path:
    if TELEOCR_PY.is_file():
        return TELEOCR_PY
    # [[910.codey]] - 코드 인프라
    return VAULT / "900.maintenance/910.codey/911.test/,.py.doc.teleocr-parse.py"


def cmd_tocr(args: argparse.Namespace) -> int:
    ocr_script = _resolve_teleocr_script()
    if not ocr_script.is_file():
        return _missing_optional_module(ocr_script)
    raw_args = [*list(getattr(args, "tocr_args", []) or []), *list(getattr(args, "_extra_args", []) or [])]
    if not raw_args:
        raw_args = ["status"]
    elif raw_args[0] not in ("status", "parse", "--help", "-h"):
        raw_args = ["parse", *raw_args]
    if raw_args[0] in ("status", "--help", "-h"):
        return _run_py(ocr_script, raw_args)
    with _heavy_model_infer_lock():
        return _run_py(ocr_script, raw_args)


def cmd_trerank(args: argparse.Namespace) -> int:
    sub_args = ["rerank", "--query", args.query, "--docs", *args.docs]
    if getattr(args, "top", 0):
        sub_args.extend(["--top", str(args.top)])
    if getattr(args, "cpu", False):
        sub_args.append("--cpu")
    if getattr(args, "keep_loaded", False):
        sub_args.append("--keep-loaded")
    with _heavy_model_infer_lock():
        return _run_py(LIFECYCLE_PY, sub_args)


def cmd_tmodels(args: argparse.Namespace) -> int:
    raw_args = [*list(getattr(args, "tmodels_args", []) or []), *list(getattr(args, "_extra_args", []) or [])]
    if not raw_args:
        raw_args = ["status"]
    if raw_args[0] in ("status", "audit", "--help", "-h"):
        return _run_py(LIFECYCLE_PY, raw_args)
    with _heavy_model_infer_lock():
        return _run_py(LIFECYCLE_PY, raw_args)


def cmd_tsub(args: argparse.Namespace) -> int:
    router_py = PY_DIR / ",.py.herdr.subagent-router.py"
    raw_args = [*list(getattr(args, "tsub_args", []) or []), *list(getattr(args, "_extra_args", []) or [])]
    if not raw_args:
        raw_args = ["matrix"]
    return _run_py(router_py, raw_args)


def cmd_tpy(args: argparse.Namespace) -> int:
    """
    Quote-safe Python execution wrapper replacing error-prone inline `python -c "..."`
    and auto-recovering PowerShell comma-stripped vault script names.
    """
    import base64
    import tempfile

    code_str = getattr(args, "code", "") or ""
    b64_str = getattr(args, "b64", "") or ""
    use_stdin = bool(getattr(args, "stdin", False))
    rem = list(getattr(args, "tpy_args", []) or [])

    if b64_str:
        code_str = base64.b64decode(b64_str.encode("ascii")).decode("utf-8")
    elif use_stdin:
        code_str = sys.stdin.read()

    if code_str:
        lead_dir = Path(tempfile.gettempdir()) / "lead-scripts"
        lead_dir.mkdir(parents=True, exist_ok=True)
        tmp_py = lead_dir / f"tpy_{os.getpid()}.py"
        prelude = (
            "from __future__ import annotations\n"
            "from pathlib import Path\n"
            f"VAULT = Path({str(VAULT)!r})\n"
        )
        tmp_py.write_bytes((prelude + code_str.replace("\r\n", "\n") + "\n").encode("utf-8"))
        try:
            return _run_py(tmp_py, rem)
        finally:
            try:
                tmp_py.unlink(missing_ok=True)
            except OSError:
                pass

    # Handle PowerShell unary-comma split: e.g. `""` followed by `.py.foo.py`
    while rem and rem[0] in ("", ","):
        rem.pop(0)
    if not rem:
        print('Usage: tpy <script_or_stem> [args...] | tpy --code "..." | tpy --b64 <base64>', file=sys.stderr)
        return 2
    script_target = resolve_target_path(rem[0])
    return _run_py(script_target, rem[1:])


def cmd_tgate(args: argparse.Namespace) -> int:
    """
    Unified 1-Command Carbon Systematic Compliance Gate (`preflight` & `postflight`).
    """
    import hashlib

    phase = args.phase
    as_json = bool(getattr(args, "as_json", False))

    if phase == "preflight":
        task_q = " ".join(getattr(args, "items", []) or []).strip() or "vault maintenance"
        wiki_py = _resolve_wiki_engine_script()
        if not wiki_py.is_file():
            return _missing_optional_module(wiki_py)
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(wiki_py), "context-pack", task_q, "--top", "6"],
            cwd=str(VAULT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
            creationflags=CREATE_NO_WINDOW,
        )
        pack: dict[str, Any] = {}
        if proc.returncode == 0 and proc.stdout.strip():
            try:
                pack = json.loads(proc.stdout)
            except json.JSONDecodeError:
                pack = {"raw_stdout": proc.stdout[:500]}

        stray_parent = VAULT.parent / _fid_rel("q0xak1fez2", fallback="900.maintenance")
        out = {
            "ok": proc.returncode == 0 and not stray_parent.exists(),
            "phase": "preflight",
            "task": task_q,
            "stray_parent_clear": not stray_parent.exists(),
            "context_pack": pack,
        }
        if as_json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(f"=== [TGATE PREFLIGHT] task={task_q!r} ok={out['ok']} ===")
            for rt in pack.get("canonical_raw_targets", [])[:4]:
                print(f"  [941.raw target] {rt}")
            for rl in pack.get("matched_rules", [])[:4]:
                print(f"  [ruskill SSOT]   {rl.get('file_id')} -> {rl.get('rel_path')}")
            for sk in pack.get("matched_skills", [])[:4]:
                print(f"  [skill/tool]     {sk.get('file_id')} -> {sk.get('rel_path')}")
            for ms in pack.get("recent_mistakes", [])[:3]:
                print(f"  [921-300.corskill] {ms}")
            for gk, gv in (pack.get("mandatory_gates") or {}).items():
                print(f"  [gate:{gk}] {gv}")
        return 0 if out["ok"] else 1

    # phase == "postflight"
    raw_items = list(getattr(args, "items", []) or [])
    checked_files: list[dict[str, Any]] = []
    violations: list[str] = []

    stray_parent = VAULT.parent / _fid_rel("q0xak1fez2", fallback="900.maintenance")
    if stray_parent.exists():
        violations.append(f"Stray parent folder detected outside VAULT_ROOT: {stray_parent}")

    for raw_t in raw_items:
        try:
            p = resolve_target_path(raw_t)
        except FileNotFoundError as exc:
            violations.append(str(exc))
            continue
        data = p.read_bytes()
        sha12 = hashlib.sha256(data).hexdigest()[:12]
        has_bom = data.startswith(b"\xef\xbb\xbf")
        has_crlf = b"\r\n" in data
        rel = str(p.relative_to(VAULT)).replace("\\", "/") if p.is_relative_to(VAULT) else str(p)

        try:
            data.decode("utf-8")
            utf8_ok = True
        except UnicodeDecodeError:
            utf8_ok = False
            violations.append(f"{rel}: invalid UTF-8 bytes")

        if has_bom:
            violations.append(f"{rel}: forbidden UTF-8 BOM detected")
        if p.suffix.lower() == ".bat":
            try:
                data.decode("ascii")
            except UnicodeDecodeError:
                violations.append(f"{rel}: .bat must be pure ASCII")
            if not has_crlf:
                violations.append(f"{rel}: .bat must use CRLF line endings")
        elif p.suffix.lower() in (".py", ".md") and has_crlf:
            violations.append(f"{rel}: {p.suffix} must use LF (\\n), found CRLF")

        # 941.raw non-bypass invariant for general markdown notes
        if p.suffix.lower() == ".md" and p.is_relative_to(VAULT):
            top_seg = rel.split("/", 1)[0]
            fname = p.name
            is_allowed_surface = (
                fname in ("VAULT.md", "space.md", "AGENTS.md", "README.md", "README.ko.md")
                or fname.startswith(",.map.")
                or fname.startswith(",.base.")
                or fname.startswith(",.ui.")
                or fname == f"{p.parent.name}.md"
                or (_fid_name("9dtpca1c1d", fallback="222.Drafts").lower() + "/") in rel.lower()
                or "/221.mats/" in ("/" + rel.lower())
                or "/223.deliverables/" in ("/" + rel.lower())
                or "/221.workpaper/" in ("/" + rel.lower())
                or "/411.crawls/" in ("/" + rel.lower())
                or (_fid_name("zxysyas47h", fallback="480.Publish").lower() + "/482.github/") in rel.lower()
                or "/482.github/" in ("/" + rel.lower())
            )
            _surf_tops = {
                _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                _fid_rel("sybellfmak", fallback="300.Field").lower(),
                _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                "100.atlas",
                "200.docket",
                "300.field",
                "400.archive",
                "100.vault",
                "200.plan",
                "300.areas",
                "400.resource",
            }
            if top_seg.lower() in _surf_tops and not is_allowed_surface:
                # [[940.llm-wiki]] - LLM 위키
                violations.append(f"{rel}: general .md forbidden in {top_seg}; must reside under 900.maintenance/940.llm-wiki/941.raw/{rel}")

        checked_files.append(
            {
                "path": rel,
                "sha12": sha12,
                "bytes": len(data),
                "utf8_no_bom": utf8_ok and not has_bom,
                "eol": "CRLF" if has_crlf else "LF",
            }
        )

    ok = len(violations) == 0
    out_post = {
        "ok": ok,
        "phase": "postflight",
        "checked_count": len(checked_files),
        "checked_files": checked_files,
        "violations": violations,
    }
    if as_json:
        print(json.dumps(out_post, ensure_ascii=False, indent=2))
    else:
        print(f"=== [TGATE POSTFLIGHT] ok={ok} checked={len(checked_files)} violations={len(violations)} ===")
        for cf in checked_files:
            print(f"  [SHA12:{cf['sha12']}] {cf['path']} ({cf['bytes']}B, {cf['eol']})")
        for v in violations:
            print(f"  [VIOLATION] {v}")
    return 0 if ok else 1


def cmd_list(_args: argparse.Namespace) -> int:
    card = """=== HERDR & VAULT CLI TOKEN-SAVING + HARRIER/LANCEDB/OPENDECIDER TOOLS ===
[1] Vector DB + Embedding + Decision AI (ALWAYS USE INSTEAD OF RAW GREP):
  hsearch "<query>" [--table auto|skills|docs|vault|memory] [--top 5]
      -> Harrier-OSS-v1-0.6B (1024d) + LanceDB BM25/Vector Hybrid Search
  hsolve  "<query>" [--execute] [--threshold 0.85]
      -> 3-Stage Harrier + LanceDB + OpenDecider-small (P>=0.85) maintenance solver
  hskill  "<query>" [--top 5] [--threshold 0.85]
      -> 2-Stage Harrier + LanceDB + OpenDecider skill & linked .py shortlist
  hroute  "<query>" [--baking <name>] [--run] [--fast]
      -> OpenDecider-small baking & mode router (,.py.baking.decider.py)

[2] Automated Micro-Tasks (Harrier + LanceDB + OpenDecider-small — Replaces Manual AI Edits):
  houtlink  <file_or_id> [--apply] [--fast]
      -> Auto-populate/repair `ids_outlink:` (`- "<file_id>"  # <stem>`), `rule_id`, `skill_id`, `code_id`
  hspec     <file_or_id>
      -> Auto-infer & generate `skill_spec` / `rule_spec` block + `code_id`
  hclassify <title_or_path> [--body "..."]
      -> Auto-classify vault note `category`, `tags`, `target_folder`, and `ids_outlink`
  hcode     <file_or_id>
      -> Auto-match `code_id` / `linked_py` scripts for a skill or rule
  husched   [sync|scan] [--dry-run] [--course <slug>]
      -> Multi-modal (NotebookLM + STT + mobile photo + PDF/LMS) university schedule Harrier+LanceDB+OpenDecider sync & daily variable schedule export

[3] Token-Saving File & Symbol Inspection (85-95% token reduction vs Read):
  tskeleton <file_or_id> [--max-lines 100]
      -> YAML summary + Markdown heading tree OR Python AST classes/defs with line numbers
  tslice    <file_or_id> <heading_or_def_or_Lstart:Lend>
      -> Extract ONLY the needed section, function/class, or line range
  tid       <file_id_or_stem>
      -> Instant O(1) file_id <-> live path & `- "<file_id>"  # <stem>` formatter
  tlinks    <file_or_id>
      -> Resolve ids_outlink file_ids to live stems & paths
  tsha      <file_or_id...>
      -> 1-line SHA12/SHA256 + UTF-8/BOM/EOL + line count verification
  tdiff     [--stat]
      -> Compact git status & diff stat summary
  tcheck    <file.py> [--autofix] [--promote --target-name ,.py.<domain>.<action>.py] [--compile-failures]
      -> 7-layer open-source + historical failure test-code inspector & 3-step 911.test->912-001.py->cskill gate
  tgrep     "<query_or_symbol>" [--top 6]
      -> MiniCPM5-2B (Q4_K_M) + AST/RAG Smart-Grep replacement (returns exact Lstart-Lend & tslice cmd, 0 cloud tokens)
  twiki     "<question>" [--top 6]
      -> MiniCPM5-2B (Q4_K_M) 940.llm-wiki Manager briefing across 942-000..942-900 & 1-hop outlink graph
  trename   <dir_or_file> [--proposed "<stem>"] [--fast] [--unload]
      -> 스페짱 (spe_chan) Sibling-Coherent PMEST v2 Naming & Safe Rename Gate (R-NAME-01~09 audit + local CoT advice)
  tcode     [scan|inspect|apply|query|wiki]
      -> Code 7-Axes Ontology & Heading/Spec-List Manager (scan, inspect, apply, query, wiki)
  tverify   [contract|run|diagnose-test|flush-pending|status]
      -> Generous Latency Budget (T1..T5) & Deterministic Outcome Verifier Engine + Local AI Escalation
  trecover  [status|audit|extract|heal-assets|heal-pdf-annot|heal-topology|heal-obsidian|heal-tasknotes|rescue-bilge|playbook] [--apply]
      -> Unified 8-Tier Vault Recovery & Self-Healing Orchestrator (,.py.code-harness.recovery-engine.py)
  theal     [status|pdf-annot|topology|obsidian|tasknotes|assets|bilge|playbook] [--apply]
      -> Fast shorthand alias for Unified Vault Self-Healing & Recovery Engine
  houtbox   [audit|enforce|check-file <file>] [--dry-run] [--json]
      -> Per-Course Deliverable (400.Archive/480.Publish) vs Drafts (222.Drafts) Semantic Classifier
  tcond     [inspect -c <course> | lock --spec-json <file> | verify [--all] | audit-catalogs | status]
      -> Professor 4-Source (LMS + Prof PDF + STT/NLM + Past Baseline) Condition Lock & Verification Gate
  tocr      [status | [parse] <pdf_or_image> [--pages 1-3] [--mode auto|teleocr|fast-pdf] [--to-raw] [--json]]
      -> Isolated 2-Step `XingChen-AGI/TeleOCR` Document Parser (Layout + OTSL Table + LaTeX Formula, 0 residual VRAM)
  trerank   --query "<q>" --docs "<d1>" "<d2>" ...
      -> Multilingual Listwise Reranker (`jinaai/jina-reranker-v3.5` + CPU/ONNX fallback)
  tmodels   [status|audit|reclaim-vram|self-test]
      -> Central RTX 4060 VRAM Budget Governor & AI Model Stack Lifecycle Harness
  tgate     preflight "<task>" [--json] | postflight [paths...] [--json]
      -> 1-Command Carbon Systematic Compliance Gate (<50ms 940.llm-wiki context-pack + SHA12/UTF-8/LF/941.raw postflight)
  tpy       <script_or_stem> [args...] | --code "<python>" | --b64 <base64>
      -> Quote-safe Python runner (eliminates inline `python -c` SyntaxError & recovers PowerShell comma-stripped paths)
  tsub      [matrix | classify "<task>" | contract "<task>" | run --role <role> "<task>" [--dry-run] | swarm]
      -> Situational Subagent Model Router & Sidecar Harness (Hydrogen/Argon/Carbon routing; bans Model="flash")
  tfastgrep "<query>" [--scope DIR] [--ext .py,.md] [--top 50] [--case-sensitive] [--regex] [--json]
      -> Multi-core Rust literal/regex vault grep (with 100% contract-matched Python fallback under VAULT_NO_RUST=1)
  vhub      [serve|query|daemons|version] (Go 12MB Control-Plane Hub on 127.0.0.1:17940)
  tpoly     [status|build-rust|build-go|prune-rust-debug|build-all] (3-Engine Polyglot Rust+Go+Python builder & debug pruner)
"""
    print(card.strip())
    return 0


def cmd_tfastgrep(args: argparse.Namespace) -> int:
    """Pure-Python contract-matched fallback for `vault-rs.exe search-text` / `tfastgrep`."""
    import time as _time

    t0 = _time.perf_counter()
    scope_p = VAULT
    if args.scope:
        cand = Path(args.scope)
        scope_p = cand if cand.is_absolute() else (VAULT / cand)
    if not scope_p.exists():
        print(f"[ERR] scope not found: {scope_p}", file=sys.stderr)
        return 1

    default_exts = {".md", ".py", ".bat", ".ps1", ".js", ".ts", ".json", ".yaml", ".yml", ".toml", ".rs", ".go", ".txt", ".css", ".html"}
    if args.ext:
        allowed_exts = {
            (e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}")
            for e in args.ext.split(",")
            if e.strip()
        }
    else:
        allowed_exts = default_exts

    skip_dirs = {
        ".git", ".obsidian", ".claude", "__pycache__", "node_modules", ".trash",
        "914-010.lance", _fid_name("8rhnifpzxq", fallback="914.data"), "target", "_backups", "audit-wt", ".mypy_cache", ".ruff_cache",
    }
    rx = None
    if args.regex:
        flags = 0 if args.case_sensitive else re.IGNORECASE
        try:
            rx = re.compile(args.query, flags)
        except re.error as exc:
            print(f"[ERR] search-text invalid regex: {exc}", file=sys.stderr)
            return 1
    needle = args.query if args.case_sensitive else args.query.lower()

    hits: list[dict[str, Any]] = []
    max_hits = int(args.top)

    def _scan_file(fp: Path) -> bool:
        if fp.suffix.lower() not in allowed_exts:
            return False
        try:
            if fp.stat().st_size > 2_000_000:
                return False
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return False
        try:
            rel = fp.relative_to(VAULT).as_posix()
        except ValueError:
            rel = fp.as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            matched = bool(rx.search(line)) if rx is not None else (
                needle in (line if args.case_sensitive else line.lower())
            )
            if matched:
                hits.append({"rel_path": rel, "line_no": lineno, "line_text": line[:240]})
                if max_hits > 0 and len(hits) >= max_hits:
                    return True
        return False

    if scope_p.is_file():
        _scan_file(scope_p)
    else:
        for root, dirs, files in os.walk(scope_p):
            dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
            for fname in sorted(files):
                if _scan_file(Path(root) / fname):
                    break
            if max_hits > 0 and len(hits) >= max_hits:
                break

    ms = (_time.perf_counter() - t0) * 1000.0
    if args.json:
        print(json.dumps(hits, indent=2, ensure_ascii=False))
    else:
        print(f"=== SEARCH-TEXT {args.query!r} ({len(hits)} hits, {ms:.1f} ms) ===")
        for h in hits:
            print(f"  {h['rel_path']}:L{h['line_no']}  {h['line_text']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Herdr & Multi-CLI Token-Saving + Harrier/LanceDB/OpenDecider Toolkit")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_hs = sub.add_parser("hsearch", help="Harrier-OSS-v1-0.6B + LanceDB + Jina-v3.5 Hybrid Search (skills/docs/vault/wiki/memory)")
    p_hs.add_argument("query", help="Natural language or keyword query")
    p_hs.add_argument("--table", "-t", choices=["auto", "skills", "docs", "vault", "wiki", "memory"], default="auto")
    p_hs.add_argument("--top", "-k", type=int, default=5)
    p_hs.add_argument("--no-rerank", action="store_true", help="Skip Jina-Reranker-v3.5 listwise reranking")

    p_hv = sub.add_parser("hsolve", help="3-Stage Harrier + LanceDB + OpenDecider-small P>=0.85 solver")
    p_hv.add_argument("query", help="Maintenance or audit task description")
    p_hv.add_argument("--execute", "-x", action="store_true", help="Execute matched .py when P >= threshold")
    p_hv.add_argument("--threshold", type=float, default=0.85)

    p_hk = sub.add_parser("hskill", help="2-Stage Harrier + LanceDB + Jina-v3.5 + OpenDecider skill shortlist")
    p_hk.add_argument("query", help="Skill query")
    p_hk.add_argument("--top", "-k", type=int, default=8)
    p_hk.add_argument("--threshold", type=float, default=0.85)
    p_hk.add_argument("--no-rerank", action="store_true", help="Skip Jina-Reranker-v3.5 listwise reranking")

    p_hr = sub.add_parser("hroute", help="OpenDecider-small baking & mode router")
    p_hr.add_argument("query", help="Task query")
    p_hr.add_argument("--baking", "-b", default="")
    p_hr.add_argument("--run", action="store_true")
    p_hr.add_argument("--fast", action="store_true")

    p_ho = sub.add_parser("houtlink", help="Auto-populate/repair ids_outlink & spec via Harrier+LanceDB+OpenDecider")
    p_ho.add_argument("target", help="File path, stem, or file_id")
    p_ho.add_argument("--apply", action="store_true")
    p_ho.add_argument("--fast", action="store_true")

    p_hp = sub.add_parser("hspec", help="Auto-infer skill_spec / rule_spec + code_id via Harrier+LanceDB+OpenDecider")
    p_hp.add_argument("target", help="File path or stem")

    p_hc = sub.add_parser("hclassify", help="Auto-classify vault note category, tags, folder, and ids_outlink")
    p_hc.add_argument("target", help="Note title, stem, or path")
    p_hc.add_argument("--body", default="")

    p_hd = sub.add_parser("hcode", help="Auto-infer linked Python/shell code_id list for a skill or rule")
    p_hd.add_argument("target", help="Skill/rule file path or stem")

    p_hu = sub.add_parser("husched", help="Multi-modal university schedule Harrier+LanceDB+OpenDecider sync & daily variable export")
    p_hu.add_argument("mode", nargs="?", choices=["sync", "scan"], default="sync")
    p_hu.add_argument("--dry-run", action="store_true")
    p_hu.add_argument("--course", default="")

    p_sk = sub.add_parser("tskeleton", help="Token-saving Markdown heading / Python AST outline")
    p_sk.add_argument("target", help="File path, stem, or file_id")
    p_sk.add_argument("--max-lines", type=int, default=100)

    p_sl = sub.add_parser("tslice", help="Extract specific heading section, Python def/class, or start:end lines")
    p_sl.add_argument("target", help="File path, stem, or file_id")
    p_sl.add_argument("selector", help="Heading text, Python def/class name, 'yaml', or 'start:end'")

    p_id = sub.add_parser("tid", help="O(1) file_id <-> live path & stem resolver")
    p_id.add_argument("query", help="file_id or file stem")

    p_lk = sub.add_parser("tlinks", help="Inspect and resolve ids_outlink entries of a skill/rule/note")
    p_lk.add_argument("target", help="File path, stem, or file_id")

    p_sh = sub.add_parser("tsha", help="Compact SHA12/SHA256 + encoding/EOL check")
    p_sh.add_argument("targets", nargs="+", help="One or more file paths, stems, or file_ids")

    p_df = sub.add_parser("tdiff", help="Compact git status & diff summary")
    p_df.add_argument("--stat", action="store_true")

    p_tc = sub.add_parser("tcheck", help="10-layer Python test-code inspector & automatic 911.test->912-001.py->cskill gate")
    p_tc.add_argument("target", nargs="?", default="", help="Candidate .py file path or stem")
    p_tc.add_argument("--autofix", action="store_true", help="Run ruff autofix and CRLF->LF normalization")
    p_tc.add_argument("--test", default="", help="Optional test script in 911.test")
    p_tc.add_argument("--promote", action="store_true", help="Force full 3-step check -> promote to 912-001.py -> create cskill")
    p_tc.add_argument("--no-auto-promote", action="store_true", help="Disable default auto-promotion when 911.test candidate passes")
    p_tc.add_argument("--sweep", action="store_true", help="Sweep 911.test & 912.vein root for passing staged tools and stray logs")
    p_tc.add_argument("--apply", action="store_true", help="Apply sweep actions (with --sweep)")
    p_tc.add_argument("--target-name", default="", help="Target filename in 912-001.py (,.py.<domain>.<action>.py)")
    p_tc.add_argument("--keep-candidate", action="store_true", help="Keep candidate in 911.test after promotion")
    p_tc.add_argument("--compile-failures", action="store_true", help="Recompile historical .py failure catalog & mandatory CLI skill")
    p_tc.add_argument("--criteria", action="store_true", help="Evaluate 4-language (Rust/Go/Python/MJS) promotion criteria for target file")
    p_tc.add_argument("--status", action="store_true", help="Show 10-layer open-source tool readiness")

    p_tg = sub.add_parser("tgrep", help="MiniCPM5-2B + AST/RAG Smart-Grep replacement for Herdr CLIs (0 cloud tokens)")
    p_tg.add_argument("query", help="Symbol, pattern, or natural language search query")
    p_tg.add_argument("--top", "-k", type=int, default=6)

    p_tw = sub.add_parser("twiki", help="MiniCPM5-2B 940.llm-wiki Manager query (0 cloud tokens)")
    p_tw.add_argument("query", help="Question or topic for LLM-Wiki Manager")
    p_tw.add_argument("--top", "-k", type=int, default=6)
    p_tw.add_argument("--fast", "--pack", dest="fast_pack", action="store_true", help="Ultra-fast (<50ms) SQLite context-pack mode")

    p_tr = sub.add_parser("trename", help="스페짱 (spe_chan) Sibling-Coherent PMEST v2 Naming & Safe Rename Gate")
    p_tr.add_argument("target", help="Target folder or Markdown file path to audit")
    p_tr.add_argument("--proposed", default="", help="Optional proposed PMEST v2 stem to validate before creation/rename")
    p_tr.add_argument("--fast", action="store_true", help="Deterministic <50ms check without local Ollama CoT")
    p_tr.add_argument("--model", default=None, help="Optional Ollama model override")
    p_tr.add_argument("--unload", action="store_true", help="Unload Ollama model from VRAM after completion")

    p_tcode = sub.add_parser("tcode", help="Code 7-Axes Ontology & Heading/Spec-List Manager (scan, inspect, apply, query, wiki)")
    p_tcode.add_argument("tcode_args", nargs=argparse.REMAINDER)

    p_tverify = sub.add_parser(
        "tverify",
        help="Generous Latency Budget & Outcome Verifier Engine (contract, run, diagnose-test, flush-pending, status)",
    )
    p_tverify.add_argument("tverify_args", nargs=argparse.REMAINDER)

    p_tskill = sub.add_parser("tskill", help="AI Reranker + Harrier + LanceDB Skill Heading & List Standardizer")
    p_tskill.add_argument("tskill_args", nargs=argparse.REMAINDER)

    p_trec = sub.add_parser("trecover", help="Unified Vault Recovery & Self-Healing Orchestrator (status, audit, extract, playbook)")
    p_trec.add_argument("recover_args", nargs=argparse.REMAINDER)

    p_theal = sub.add_parser("theal", help="Fast shorthand for Vault Self-Healing (status, pdf-annot, topology, obsidian, tasknotes, bilge)")
    p_theal.add_argument("heal_args", nargs=argparse.REMAINDER)

    p_hout = sub.add_parser("houtbox", help="Deliverable 400.Archive/480.Publish vs 222.Drafts semantic classifier & enforcer (audit, enforce)")
    p_hout.add_argument("outbox_args", nargs=argparse.REMAINDER)

    p_tcond = sub.add_parser("tcond", help="Professor 4-Source Condition Verification & Lock Gate (inspect, lock, verify, audit-catalogs, status)")
    p_tcond.add_argument("cond_args", nargs=argparse.REMAINDER)

    p_tocr = sub.add_parser("tocr", help="Isolated 2-Step XingChen-AGI/TeleOCR document parser (PDF/image -> Markdown/OTSL/LaTeX)")
    p_tocr.add_argument("tocr_args", nargs=argparse.REMAINDER)

    p_trk = sub.add_parser("trerank", help="Multilingual listwise reranker (`jinaai/jina-reranker-v3.5` + CPU/ONNX fallback)")
    p_trk.add_argument("--query", "-q", required=True, help="Search query")
    p_trk.add_argument("--docs", "-d", nargs="+", required=True, help="Candidate document strings")
    p_trk.add_argument("--top", "-k", type=int, default=0, help="Top N results (0 = all)")
    p_trk.add_argument("--cpu", action="store_true", help="Force CPU execution")
    p_trk.add_argument("--keep-loaded", action="store_true", help="Do not unload reranker before CLI exit")

    p_tmd = sub.add_parser("tmodels", help="Central RTX 4060 VRAM Budget Governor & AI Model Lifecycle Harness")
    p_tmd.add_argument("tmodels_args", nargs=argparse.REMAINDER)

    p_tgt = sub.add_parser("tgate", help="1-Command Carbon Systematic Compliance Gate (preflight & postflight)")
    p_tgt.add_argument("phase", choices=["preflight", "postflight"], help="Gate phase")
    p_tgt.add_argument("items", nargs="*", help="Task query (for preflight) or modified file paths (for postflight)")
    p_tgt.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    p_tpy = sub.add_parser("tpy", help="Quote-safe Python file/snippet runner (replaces fragile `python -c`)")
    p_tpy.add_argument("--code", default="", help="Inline Python snippet executed via safe UTF-8 temp file")
    p_tpy.add_argument("--b64", default="", help="Base64-encoded UTF-8 Python snippet")
    p_tpy.add_argument("--stdin", action="store_true", help="Read Python code from stdin")
    p_tpy.add_argument("tpy_args", nargs=argparse.REMAINDER)

    p_tsub = sub.add_parser("tsub", help="Situational Subagent Model Router & Sidecar Harness (Hydrogen/Argon/Carbon)")
    p_tsub.add_argument("tsub_args", nargs=argparse.REMAINDER)

    p_tfg = sub.add_parser("tfastgrep", help="Contract-matched literal/regex grep fallback for vault-rs search-text")
    p_tfg.add_argument("query", help="Search query (literal or regex with --regex)")
    p_tfg.add_argument("--scope", default=None, help="Optional scope directory")
    p_tfg.add_argument("--ext", default=None, help="Comma-separated extensions (e.g. .py,.md)")
    p_tfg.add_argument("--top", type=int, default=50, help="Maximum hits (0 = unlimited)")
    p_tfg.add_argument("--case-sensitive", action="store_true")
    p_tfg.add_argument("--regex", action="store_true")
    p_tfg.add_argument("--json", action="store_true")

    sub.add_parser("list", help="Show compact command reference card")
    return p


TOKEN_TOOLS_BARE_ALIASES: dict[str, str] = {
    "sha": "tsha",
    "skeleton": "tskeleton",
    "slice": "tslice",
    "grep": "tgrep",
    "wiki": "twiki",
    "rename": "trename",
    "check": "tcheck",
    "diff": "tdiff",
    "links": "tlinks",
    "id": "tid",
    "code": "hcode",
    "verify": "tverify",
    "skill": "hskill",
    "recover": "trecover",
    "heal": "theal",
    "cond": "tcond",
    "ocr": "tocr",
    "rerank": "trerank",
    "models": "tmodels",
    "gate": "tgate",
    "py": "tpy",
    "sub": "tsub",
    "fastgrep": "tfastgrep",
    "search-text": "tfastgrep",
    "search": "hsearch",
    "solve": "hsolve",
    "route": "hroute",
    "outlink": "houtlink",
    "spec": "hspec",
    "classify": "hclassify",
    "usched": "husched",
    "outbox": "houtbox",
}


def normalize_token_tools_argv(raw_argv: list[str]) -> list[str]:
    """Normalize bare subcommands (e.g. `sha` -> `tsha`, `skeleton` -> `tskeleton`) to prevent CLI exit=2 errors."""
    if not raw_argv:
        return []
    first = str(raw_argv[0]).strip()
    mapped = TOKEN_TOOLS_BARE_ALIASES.get(first, first)
    if mapped != first:
        return [mapped, *raw_argv[1:]]
    return list(raw_argv)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_argv = normalize_token_tools_argv(list(sys.argv[1:] if argv is None else argv))
    if raw_argv and raw_argv[0] in ("tocr", "tmodels", "tverify", "tcond", "tsub"):
        args, extra = parser.parse_known_args(raw_argv)
        args._extra_args = extra
    else:
        args = parser.parse_args(raw_argv)
    dispatch = {
        "hsearch": cmd_hsearch,
        "hsolve": cmd_hsolve,
        "hskill": cmd_hskill,
        "hroute": cmd_hroute,
        "houtlink": cmd_houtlink,
        "hspec": cmd_hspec,
        "hclassify": cmd_hclassify,
        "hcode": cmd_hcode,
        "husched": cmd_husched,
        "houtbox": cmd_houtbox,
        "tcond": cmd_tcond,
        "tocr": cmd_tocr,
        "trerank": cmd_trerank,
        "tmodels": cmd_tmodels,
        "tskeleton": cmd_tskeleton,
        "tslice": cmd_tslice,
        "tid": cmd_tid,
        "tlinks": cmd_tlinks,
        "tsha": cmd_tsha,
        "tdiff": cmd_tdiff,
        "tcheck": cmd_tcheck,
        "tgrep": cmd_tgrep,
        "twiki": cmd_twiki,
        "trename": cmd_trename,
        "tcode": cmd_tcode,
        "tverify": cmd_tverify,
        "tskill": cmd_tskill,
        "trecover": cmd_trecover,
        "theal": cmd_theal,
        "tgate": cmd_tgate,
        "tpy": cmd_tpy,
        "tsub": cmd_tsub,
        "tfastgrep": cmd_tfastgrep,
        "list": cmd_list,
    }
    return dispatch[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
