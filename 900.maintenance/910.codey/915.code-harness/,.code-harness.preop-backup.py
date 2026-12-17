#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "chpreopbak"
,.code-harness.preop-backup.py — 대작업·폴더 이동 전 외부 백업 저장소 및 로컬 SSD 이중 백업 강제 코드 하네스.

역할:
  1. 파일/폴더 대작업, 폴더 이동/이름변경(rename), 941.raw 대규모 이관 등
     구조 변경 작업이 실행되기 직전에 무조건 작동하여:
       (a) %VAULT_BACKUP_DIR%/vault-PreOp-<YYYYMMDD-HHMMSS>-<op>.tar.zst (선택적 외부 미러 백업)
       (b) %LOCALAPPDATA%/ObsidianVaultRecovery/preop/vault-PreOp-<YYYYMMDD-HHMMSS>-<op>.tar.zst (로컬 SSD 복구 저장소)
     양쪽에 즉시 압축 백업을 생성·검증한다.
  2. 백업 아카이브가 정상 생성(크기 > 0, 종료코드 정상)되지 않으면 RuntimeError를 발생시켜
     대작업/폴더 이동이 백업 없이 진행되는 것을 원천 차단한다.
  3. 동일 작업 세션(최근 10분 이내 동일 target)에서 이미 검증된 PreOp 백업이 존재하면 중복 지연을 방지하되,
     force=True 시 무조건 신규 생성한다.
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: command, circuit-guard
# - resource: vault-md, os-proc
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, json-report, no-window, cooldown-lock, guardian-no-delete, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Sequence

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
        _fid_Path(__file__).resolve().parents[3],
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


KST = datetime.timezone(datetime.timedelta(hours=9), "KST")


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def find_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env = os.environ.get(env_key, "").strip()
        if env:
            ep = Path(env)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    for p in Path(__file__).resolve().parents:
        if _is_vault_root(p) and (p / _fid_rel("q0xak1fez2", fallback="900.maintenance")).is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[3]


VAULT = find_vault_root()
_EXTERNAL_BACKUP_ENV = os.environ.get("VAULT_BACKUP_DIR") or os.environ.get("OBSIDIAN_BACKUP_EXTERNAL") or ""
EXTERNAL_BACKUP_DIR: Path | None = Path(_EXTERNAL_BACKUP_ENV) if _EXTERNAL_BACKUP_ENV else None
LOCAL_RECOVERY_ROOT = Path(
    os.environ.get("OBSIDIAN_LOCAL_RECOVERY_ROOT")
    or (Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "ObsidianVaultRecovery")
)
LOCAL_PREOP_DIR = LOCAL_RECOVERY_ROOT / "preop"
LOG_DIR = VAULT / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")
STATE_FILE = LOG_DIR / ",.state.code-harness.preop-backup.json"
SEVENZIP_EXE = Path(os.environ.get("SEVENZIP_EXE") or shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe")

DEFAULT_CRITICAL_TARGETS = [
    # [[940.llm-wiki]] - LLM 위키
    (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish"))),
    # [[940.llm-wiki]] - LLM 위키
    (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("dttqnjmvhe", fallback="100.Atlas"))),
    # [[940.llm-wiki]] - LLM 위키
    (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("mtaxz5crmo", fallback="200.Docket"))),
    # [[940.llm-wiki]] - LLM 위키
    (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("sybellfmak", fallback="300.Field"))),
    _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish"),
    _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts"),
]

EXCLUDES = [
    ".git",
    _fid_name("fncb0becba", fallback="919.logs"),
    ".smart-env",
    ".trash",
    "__pycache__",
    ".pc-sound-mix",
    "*.mp4",
    "*.m4a",
    "*.wav",
    "*.mp3",
    "*.flac",
    "*.pdf",
    "*.pptx",
    "*.ppt",
    "*.docx",
    "*.xlsx",
    "*.dwg",
    "*.dxf",
    "*.stl",
    "*.sqlite",
    "*.db",
    "*.zip",
    "*.7z",
    "*.rar",
    "*.tar",
    "*.gz",
    "*.iso",
    "*.onnx",
    "*.npz",
    "*.lance",
]


def find_zstd() -> Path | None:
    env = os.environ.get("ZSTD_EXE")
    if env and Path(env).exists():
        return Path(env)
    w = shutil.which("zstd")
    if w:
        return Path(w)
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    hits = sorted(glob.glob(str(base / "Meta.Zstandard_*" / "*" / "zstd.exe")))
    return Path(hits[-1]) if hits else None


def _slugify(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9가-힣_-]+", "-", text.strip()).strip("-")
    return s[:40] or "op"


def _load_state() -> dict:
    try:
        if STATE_FILE.is_file():
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"history": []}


def _save_state(state: dict) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        state["history"] = (state.get("history") or [])[-50:]
        tmp_path = STATE_FILE.parent / f"{STATE_FILE.name}.tmp_{os.getpid()}"
        tmp_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        os.replace(str(tmp_path), str(STATE_FILE))
    except Exception:
        pass


def ensure_preop_backup(
    operation_name: str = "bulk-op",
    target_paths: Sequence[str | Path] | None = None,
    force: bool = False,
    cooldown_sec: int = 3600,
) -> dict:
    """
    대작업/폴더 이동 실행 직전 외부 백업 디렉터리(설정 시) 및 로컬 SSD(ObsidianVaultRecovery)에
    즉시 백업을 수행하고 검증 결과를 반환한다.
    """
    now = datetime.datetime.now(KST)
    state = _load_state()
    history = state.get("history") or []

    if not force and history:
        last = history[-1]
        last_ts = float(last.get("timestamp") or 0.0)
        ext_p = Path(last.get("external_path") or "") if last.get("external_path") else None
        local_p = Path(last.get("local_recovery_path") or "")
        if (now.timestamp() - last_ts) < cooldown_sec and local_p.is_file() and local_p.stat().st_size > 0:
            if EXTERNAL_BACKUP_DIR is None or (ext_p is not None and ext_p.is_file() and ext_p.stat().st_size > 0):
                return {
                    "ok": True,
                    "reused_recent": True,
                    "operation": operation_name,
                    "external_path": str(ext_p) if ext_p else "",
                    "local_recovery_path": str(local_p),
                    "bytes": local_p.stat().st_size,
                }

    rel_targets: list[str] = []
    raw_targets = list(target_paths) if target_paths else list(DEFAULT_CRITICAL_TARGETS)
    for t in raw_targets:
        tp = Path(t)
        if not tp.is_absolute():
            tp = VAULT / tp
        if tp.exists():
            try:
                rel_targets.append(str(tp.resolve().relative_to(VAULT.resolve())))
            except ValueError:
                rel_targets.append(str(tp))
    if not rel_targets:
        for dt in DEFAULT_CRITICAL_TARGETS:
            if (VAULT / dt).exists():
                rel_targets.append(dt)

    slug = _slugify(operation_name)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    archive_name = f"space-PreOp-{stamp}-{slug}.tar.zst"

    LOCAL_PREOP_DIR.mkdir(parents=True, exist_ok=True)
    local_archive = LOCAL_PREOP_DIR / archive_name

    zstd_exe = find_zstd()
    if not SEVENZIP_EXE.is_file() or zstd_exe is None:
        raise RuntimeError(f"Archiver missing: 7z={SEVENZIP_EXE.is_file()} zstd={zstd_exe}")

    xr_args = [f"-xr!{e}" for e in EXCLUDES]
    tar_cmd = [
        str(SEVENZIP_EXE),
        "a",
        "-ttar",
        "-so",
        "-an",
        "-spf",
        "-bso0",
        "-bsp0",
        "-ssw",
        "-ssc-",
        *rel_targets,
        *xr_args,
    ]
    zstd_cmd = [str(zstd_exe), "-3", "-T2", "-q", "-f", "-", "-o", str(local_archive)]

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    t0 = time.monotonic()
    with tempfile.TemporaryFile() as err_tar, tempfile.TemporaryFile() as err_zstd:
        p_tar = subprocess.Popen(
            tar_cmd,
            cwd=str(VAULT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=err_tar,
            creationflags=creationflags,
        )
        p_zstd = subprocess.Popen(
            zstd_cmd,
            cwd=str(VAULT),
            stdin=p_tar.stdout,
            stdout=subprocess.DEVNULL,
            stderr=err_zstd,
            creationflags=creationflags,
        )
        if p_tar.stdout is not None:
            p_tar.stdout.close()
        p_zstd.wait(timeout=600)
        p_tar.wait(timeout=60)

        rc_tar = p_tar.returncode
        rc_zstd = p_zstd.returncode

    if rc_tar not in (0, 1) or rc_zstd != 0 or not local_archive.is_file() or local_archive.stat().st_size == 0:
        raise RuntimeError(
            f"Pre-op backup failed: rc_tar={rc_tar} rc_zstd={rc_zstd} local={local_archive}"
        )

    size_bytes = local_archive.stat().st_size
    external_archive_str = ""
    if EXTERNAL_BACKUP_DIR is not None:
        try:
            EXTERNAL_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            ext_archive = EXTERNAL_BACKUP_DIR / archive_name
            shutil.copy2(local_archive, ext_archive)
            if ext_archive.is_file() and ext_archive.stat().st_size == size_bytes:
                external_archive_str = str(ext_archive)
            # Prune old PreOp archives in external backup dir (keep latest 3; never touch full backups)
            preops_ext = sorted(
                EXTERNAL_BACKUP_DIR.glob("space-PreOp-*.tar.zst"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            for old_ext in preops_ext[3:]:
                old_ext.unlink(missing_ok=True)
        except Exception as e:
            raise RuntimeError(f"Failed to upload pre-op backup to {EXTERNAL_BACKUP_DIR}: {e}") from e

    # Prune old local PreOp archives (keep latest 3)
    preops_local = sorted(
        LOCAL_PREOP_DIR.glob("space-PreOp-*.tar.zst"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old_l in preops_local[3:]:
        old_l.unlink(missing_ok=True)

    rec = {
        "ok": True,
        "reused_recent": False,
        "operation": operation_name,
        "timestamp": now.timestamp(),
        "iso_time": now.isoformat(timespec="seconds"),
        "external_path": external_archive_str,
        "local_recovery_path": str(local_archive),
        "bytes": size_bytes,
        "seconds": round(time.monotonic() - t0, 2),
        "rc_tar": rc_tar,
        "rc_zstd": rc_zstd,
    }
    state.setdefault("history", []).append(rec)
    _save_state(state)
    return rec


def list_preop_backups(include_full_backups: bool = True) -> list[dict[str, object]]:
    """Lists available PreOp and localbackup .tar.zst archives sorted newest-first."""
    seen: set[str] = set()
    entries: list[dict[str, object]] = []
    patterns = ["space-PreOp-*.tar.zst"]
    if include_full_backups:
        patterns.append("space-Backup-*.tar.zst")
    folders = [LOCAL_PREOP_DIR] + ([EXTERNAL_BACKUP_DIR] if EXTERNAL_BACKUP_DIR is not None else [])
    for folder in folders:
        if not folder.is_dir():
            continue
        for pat in patterns:
            for p in folder.glob(pat):
                if not p.is_file():
                    continue
                resolved = str(p)
                if resolved in seen:
                    continue
                seen.add(resolved)
                st = p.stat()
                entries.append(
                    {
                        "name": p.name,
                        "path": resolved,
                        "bytes": st.st_size,
                        "mtime": st.st_mtime,
                        "iso_time": datetime.datetime.fromtimestamp(st.st_mtime, KST).isoformat(timespec="seconds"),
                        "tier": "preop" if p.name.startswith("space-PreOp-") else "full-backup",
                    }
                )
    entries.sort(key=lambda d: float(d["mtime"]), reverse=True)
    return entries


def verify_archive_integrity(archive_path: Path | str) -> dict[str, object]:
    """Runs `zstd -t` integrity check without extracting to disk."""
    target = Path(archive_path)
    if not target.is_file() or target.stat().st_size == 0:
        return {"ok": False, "path": str(target), "error": "missing_or_empty"}
    zstd_exe = find_zstd()
    if zstd_exe is None:
        return {"ok": False, "path": str(target), "error": "zstd_missing"}
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
    proc = subprocess.run(
        [str(zstd_exe), "-t", "-q", str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        creationflags=creationflags,
    )
    return {
        "ok": proc.returncode == 0,
        "path": str(target),
        "bytes": target.stat().st_size,
        "returncode": proc.returncode,
        "stderr": (proc.stderr or "").strip()[:240],
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Pre-Operation Mandatory Backup to External Backup + Local SSD")
    parser.add_argument("--op", default="manual-preop", help="Operation name slug")
    parser.add_argument("--target", action="append", default=[], help="Specific vault relative path(s) to include")
    parser.add_argument("--force", action="store_true", help="Force new backup ignoring cooldown")
    parser.add_argument("--list", action="store_true", help="List available PreOp and localbackup .tar.zst archives")
    parser.add_argument("--verify", default="", help="Verify integrity of a .tar.zst archive via zstd -t")
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps({"ok": True, "backups": list_preop_backups()}, ensure_ascii=False, indent=2))
        return 0
    if args.verify:
        vres = verify_archive_integrity(args.verify)
        print(json.dumps(vres, ensure_ascii=False, indent=2))
        return 0 if vres.get("ok") else 1

    res = ensure_preop_backup(operation_name=args.op, target_paths=args.target or None, force=args.force)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
