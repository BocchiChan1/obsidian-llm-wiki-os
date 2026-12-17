#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "33a10549b5"
,.py.embedding.auto-sync.py — Vault Unified Vector DB & NPZ Incremental Auto-Sync Orchestrator

Synchronizes all active Vector DB & NPZ embedding stores incrementally and hot-reloads the warm
:18793 daemon (spe_chan) without restarting:
  1. memory  : 912-011.npz/,.npz.embedding.data.memory.npz (+ 913-007.npz mirror) via ,.py.embedding.memory.py
  2. lancedb : 914-010.lance/db/{harrier_skills_compact, harrier_selective_docs} via ,.py.embedding.harrier-lancedb.py
  3. wiki    : 914-010.lance/llm_wiki.lance + 912-011.npz/,.npz.llm-wiki.harrier1024.npz + graph.sqlite via ,.py.llm-wiki.engine.py
  4. smart   : .smart-env cache -> ,.npz.embedding.data.npz via ,.py.sync.embedding.py (optional if .smart-env/multi exists)
  5. reload  : POST http://127.0.0.1:18793/reload so warm spe_chan daemon immediately reflects updated vectors

Usage:
  python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.embedding.auto-sync.py [--scope all|memory|lancedb|wiki|smart] [--force] [--quiet]
"""
# @spec-list:start
# - plane: data
# - archetype: scheduler
# - mechanics: pipeline, index, command, verify
# - resource: vector-db, vault-md, state-json, os-proc
# - binding: lancedb, harrier, obsidian, nomic-npz
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn, effect/net-http
# - contract: cli-argparse, json-report, exit-012, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import atexit
import http.client
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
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
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())
            or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())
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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():
                return ep
    return next(
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


VAULT = _resolve_vault_root()
KST = timezone(timedelta(hours=9))

PY_DIR = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
LOG_DIR = VAULT / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")
LOCK_FILE = LOG_DIR / "embedding-auto-sync.lock"
STATUS_JSON = LOG_DIR / "embedding-auto-sync.latest.json"
STAMP_FILE = LOG_DIR / "embedding-auto-sync.stamp"

CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


def _python_console_exe() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        cand = exe.with_name("python.exe")
        if cand.is_file():
            return str(cand)
    return str(exe)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, int(pid)) or k.OpenProcess(0x100000, False, int(pid))
            if not h:
                return False
            try:
                code = ctypes.c_ulong(0)
                if k.GetExitCodeProcess(h, ctypes.byref(code)):
                    return int(code.value) == 259
                return True
            finally:
                k.CloseHandle(h)
        except (OSError, AttributeError, ValueError):
            return False
    return False


def _acquire_lock() -> bool:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.is_file():
        try:
            lines = LOCK_FILE.read_text(encoding="utf-8").strip().splitlines()
            old_pid = int(lines[0]) if lines else 0
        except (OSError, ValueError):
            old_pid = 0
        if old_pid and old_pid != os.getpid() and _pid_alive(old_pid):
            return False
    LOCK_FILE.write_text(f"{os.getpid()}\n{datetime.now(KST).isoformat()}\n", encoding="utf-8", newline="\n")
    atexit.register(_release_lock)
    return True


def _release_lock() -> None:
    try:
        if LOCK_FILE.is_file():
            lines = LOCK_FILE.read_text(encoding="utf-8").strip().splitlines()
            if lines and lines[0] == str(os.getpid()):
                LOCK_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _run_py_module(script_name: str, args: list[str], timeout_sec: int = 600) -> dict[str, Any]:
    target = PY_DIR / script_name
    if not target.is_file():
        return {"ok": False, "exit_code": 2, "error": f"missing {script_name}"}
    cmd = [_python_console_exe(), "-B", "-X", "utf8", str(target), *args]
    t0 = time.perf_counter()
    si = None
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(VAULT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
            startupinfo=si,
            creationflags=CREATE_NO_WINDOW,
        )
        elapsed = round(time.perf_counter() - t0, 2)
        out_txt = (proc.stdout or "").strip()
        err_txt = (proc.stderr or "").strip()
        parsed: dict[str, Any] | None = None
        if out_txt.startswith("{"):
            try:
                obj = json.loads(out_txt)
                if isinstance(obj, dict):
                    parsed = obj
            except json.JSONDecodeError:
                parsed = None
        return {
            "ok": proc.returncode == 0,
            "exit_code": int(proc.returncode),
            "elapsed_sec": elapsed,
            "parsed": parsed,
            "stdout_tail": out_txt[-600:] if out_txt else "",
            "stderr_tail": err_txt[-400:] if err_txt else "",
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "exit_code": 124, "elapsed_sec": round(time.perf_counter() - t0, 2), "error": f"timeout_{timeout_sec}s"}
    except OSError as exc:
        return {"ok": False, "exit_code": 1, "elapsed_sec": round(time.perf_counter() - t0, 2), "error": str(exc)}


def sync_memory_npz(force: bool = False) -> dict[str, Any]:
    args = ["build"]
    if force:
        args.append("--force")
    return _run_py_module(",.py.embedding.memory.py", args, timeout_sec=300)


def sync_harrier_lancedb(force: bool = False) -> dict[str, Any]:
    args = ["build", "--scope", "all"]
    if force:
        args.append("--force")
    return _run_py_module(",.py.embedding.harrier-lancedb.py", args, timeout_sec=360)


def sync_llm_wiki(force: bool = False) -> dict[str, Any]:
    args = ["sync"]
    if force:
        args.append("--force")
    return _run_py_module(",.py.llm-wiki.engine.py", args, timeout_sec=900)


def sync_smart_connections(force: bool = False) -> dict[str, Any]:
    smart_multi = VAULT / ".smart-env" / "multi"
    if not smart_multi.is_dir():
        return {"ok": True, "exit_code": 0, "skipped": True, "reason": "no_.smart-env/multi"}
    args = ["sync"]
    if force:
        args.append("--force")
    return _run_py_module(",.py.sync.embedding.py", args, timeout_sec=180)


def reload_warm_daemon(timeout: float = 60.0) -> dict[str, Any]:
    """Trigger POST http://127.0.0.1:18793/reload so warm spe_chan reloads in-memory vectors & BM25F."""
    try:
        conn = http.client.HTTPConnection("127.0.0.1", 18793, timeout=timeout)
        conn.request("POST", "/reload", body=b"{}", headers={"Content-Type": "application/json", "Content-Length": "2"})
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        conn.close()
        data = json.loads(raw) if raw.strip().startswith("{") else {"raw": raw}
        return {"ok": resp.status == 200 and bool(data.get("ok")), "status": resp.status, "response": data}
    except Exception as exc:
        return {"ok": False, "status": 0, "error": str(exc)}


def _did_any_store_mutate(results: dict[str, dict[str, Any]]) -> bool:
    mem_out = (results.get("memory") or {}).get("stdout_tail", "")
    if "rebuild (" in mem_out or "vectors, dim=" in mem_out:
        return True
    hl_parsed = (results.get("lancedb") or {}).get("parsed") or {}
    if isinstance(hl_parsed, dict):
        if bool((hl_parsed.get("skills") or {}).get("table_written")) or bool((hl_parsed.get("docs") or {}).get("table_written")):
            return True
    wiki_parsed = (results.get("wiki") or {}).get("parsed") or {}
    if isinstance(wiki_parsed, dict) and wiki_parsed.get("status") == "synced":
        return True
    return False


def run_all_sync(scopes: list[str], force: bool = False, quiet: bool = False) -> dict[str, Any]:
    if not _acquire_lock():
        skip_rep = {"ok": True, "status": "locked_skip", "timestamp": datetime.now(KST).isoformat()}
        if not quiet:
            print(json.dumps(skip_rep, ensure_ascii=False, indent=2))
        return skip_rep

    t0 = time.perf_counter()
    want = set(scopes)
    if "all" in want:
        want = {"memory", "lancedb", "wiki"}

    results: dict[str, dict[str, Any]] = {}
    if "memory" in want:
        results["memory"] = sync_memory_npz(force=force)
    if "lancedb" in want:
        results["lancedb"] = sync_harrier_lancedb(force=force)
    if "wiki" in want:
        results["wiki"] = sync_llm_wiki(force=force)
    if "smart" in want:
        results["smart"] = sync_smart_connections(force=force)

    mutated = force or _did_any_store_mutate(results)
    reload_res = reload_warm_daemon() if mutated else {"ok": True, "skipped": True, "reason": "no_mutation"}

    all_ok = all(bool(v.get("ok")) for v in results.values())
    now_iso = datetime.now(KST).isoformat(timespec="seconds")
    report: dict[str, Any] = {
        "ok": all_ok,
        "timestamp": now_iso,
        "scopes": sorted(want),
        "force": force,
        "mutated": mutated,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "results": results,
        "warm_daemon_reload": reload_res,
    }

    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        STATUS_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if all_ok:
            STAMP_FILE.write_text(f"{now_iso}\tok\n", encoding="utf-8", newline="\n")
    except OSError:
        pass

    if not quiet:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Vault Unified Vector DB & NPZ Incremental Auto-Sync Orchestrator")
    ap.add_argument(
        "--scope",
        default="all",
        help="Scope of embedding sync: all, memory, lancedb, wiki, smart (comma-separated allowed, default: all)",
    )
    ap.add_argument("--force", action="store_true", help="Force rebuild regardless of hash cache")
    ap.add_argument("--quiet", action="store_true", help="Suppress console status outputs")
    args = ap.parse_args()

    scopes = [s.strip().lower() for s in str(args.scope).split(",") if s.strip()]
    valid = {"all", "memory", "lancedb", "wiki", "smart"}
    if not scopes or any(s not in valid for s in scopes):
        print(f"[auto-sync:ERROR] invalid --scope: {args.scope}", file=sys.stderr)
        return 2

    rep = run_all_sync(scopes=scopes, force=bool(args.force), quiet=bool(args.quiet))
    return 0 if rep.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())


def test_embedding_auto_sync_contract() -> None:
    assert (
        (VAULT / "VAULT.md").is_file()
        or (VAULT / "space.md").is_file()
        or (VAULT / "900.maintenance").is_dir()
    )
    assert callable(_run_py_module)
    assert callable(sync_memory_npz)
    assert callable(sync_harrier_lancedb)
    assert callable(sync_llm_wiki)
    assert callable(sync_smart_connections)
    assert callable(reload_warm_daemon)
    assert _did_any_store_mutate({}) is False
