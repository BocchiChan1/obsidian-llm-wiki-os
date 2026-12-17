#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
file_id: "pypolybp01"
,.py.polyglot.build-and-prune.py — 3-Engine Polyglot Monster (Rust + Go + Python)
통합 빌드·배포·target/debug 자동 정리(수십 GB 폭증 영구 차단)·헬스 검증 오케스트레이터.

사용법:
  python -X utf8 ,.py.polyglot.build-and-prune.py status
  python -X utf8 ,.py.polyglot.build-and-prune.py build-rust [--prune-debug]
  python -X utf8 ,.py.polyglot.build-and-prune.py build-go
  python -X utf8 ,.py.polyglot.build-and-prune.py prune-rust-debug
  python -X utf8 ,.py.polyglot.build-and-prune.py build-all [--prune-debug]
"""
# @spec-list:start
# - plane: infrastructure
# - archetype: builder
# - mechanics: command, validation, query
# - resource: fs-tree
# - binding: windows-cmd
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CREATE_NO_WINDOW: int = 0x08000000 if sys.platform == "win32" else 0
_NO_WINDOW = CREATE_NO_WINDOW
_IS_WIN = sys.platform == "win32"
_IS_MAC = sys.platform == "darwin"
VAULT_RS_BIN = "vault-rs.exe" if _IS_WIN else "vault-rs"
VAULT_HUB_BIN = "vault-hub.exe" if _IS_WIN else "vault-hub"
VAULT_ACCEL_SRC = "vault_accel.dll" if _IS_WIN else ("libvault_accel.dylib" if _IS_MAC else "libvault_accel.so")
VAULT_ACCEL_DST = "vault_accel.pyd" if _IS_WIN else "vault_accel.so"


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
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir()):  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if _is_vault_root(p):
            return p
    for p in (cur.parent, *cur.parents):
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


def _resolve_shim_bin() -> Path:
    if _IS_WIN:
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_app) if local_app else (Path.home() / "AppData" / "Local")
        return base / "VaultCli" / "bin"
    xdg_bin = os.environ.get("XDG_BIN_HOME", "").strip()
    return Path(xdg_bin) if xdg_bin else (Path.home() / ".local" / "bin")


VAULT = find_vault_root()
RUST_WS = VAULT / _fid_rel("fld912002r", fallback="900.maintenance/910.codey/912.vein/912-002.rs")
GO_WS = VAULT / _fid_rel("fld912003g", fallback="900.maintenance/910.codey/912.vein/912-003.go")
RUST_RT = VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "_runtime" / "vault-rs"
GO_RT = VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "_runtime" / "vault-go"
SHIM_BIN = _resolve_shim_bin()
TEMP_ROOT = Path(tempfile.gettempdir())
RUST_TARGET_DIR = TEMP_ROOT / "vault-rs-target"
GO_STAGE_DIR = TEMP_ROOT / "vault-go-build"


def _dir_size_bytes(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d != "914.data"]
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


def _sha12(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def _run(cmd: list[str], cwd: Path, timeout: int = 300, extra_env: dict[str, str] | None = None) -> tuple[int, str, str, float]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    t0 = time.perf_counter()
    try:
        p = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        return p.returncode, p.stdout, p.stderr, round(time.perf_counter() - t0, 2)
    except FileNotFoundError:
        exe = cmd[0] if cmd else "<unknown>"
        return 127, "", f"executable not found in PATH: {exe}", round(time.perf_counter() - t0, 2)


def _deploy_binary_windows_safe(src: Path, dst: Path) -> None:
    """Zero-downtime Windows EXE/PYD deploy: if dst is mapped by a running daemon (WinError 32),
    rename the in-use file aside and atomically move the new binary into place."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Opportunistically clean up unlocked prior .old.* artifacts
    for stale in dst.parent.glob(f".{dst.name}.old.*"):
        try:
            stale.unlink()
        except OSError:
            pass
    try:
        shutil.copy2(src, dst)
        return
    except PermissionError:
        pass
    staged = dst.parent / f".{dst.name}.new.{os.getpid()}.{time.time_ns()}"
    old_aside = dst.parent / f".{dst.name}.old.{os.getpid()}.{time.time_ns()}"
    shutil.copy2(src, staged)
    try:
        if dst.exists():
            os.replace(dst, old_aside)
        os.replace(staged, dst)
    except OSError:
        try:
            if staged.exists():
                staged.unlink()
        except OSError:
            pass
        raise


def _prune_external_rust_debug() -> float:
    """Clean ONLY external %TEMP%/vault-rs-target/debug via official `cargo clean --profile dev`."""
    debug_dir = RUST_TARGET_DIR / "debug"
    if not debug_dir.is_dir():
        return 0.0
    debug_mb = round(_dir_size_bytes(debug_dir) / 1e6, 1)
    _run(
        ["cargo", "clean", "--profile", "dev", "--target-dir", str(RUST_TARGET_DIR)],
        RUST_WS,
        timeout=120,
    )
    return debug_mb


def cmd_prune_rust_debug(_args: argparse.Namespace) -> int:
    before_mb = round(_dir_size_bytes(RUST_TARGET_DIR) / 1e6, 1)
    pruned_mb = _prune_external_rust_debug()
    after_mb = round(_dir_size_bytes(RUST_TARGET_DIR) / 1e6, 1)
    out = {
        "ok": True,
        "rust_target_dir": str(RUST_TARGET_DIR),
        "before_mb": before_mb,
        "pruned_debug_mb": pruned_mb,
        "after_mb": after_mb,
        "in_vault_target_exists": (RUST_WS / "target").is_dir(),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_build_rust(args: argparse.Namespace) -> int:
    if not RUST_WS.is_dir():
        print(f"[ERROR] vault-rs workspace missing: {RUST_WS}", file=sys.stderr)
        return 1
    env = {"PYO3_PYTHON": sys.executable}
    steps: list[dict[str, Any]] = []
    for label, cmd in (
        ("fmt", ["cargo", "fmt", "--all", "--check"]),
        ("clippy", ["cargo", "clippy", "--workspace", "--all-targets", "--target-dir", str(RUST_TARGET_DIR), "--", "-D", "warnings"]),
        ("test", ["cargo", "test", "--workspace", "--target-dir", str(RUST_TARGET_DIR)]),
        ("release", ["cargo", "build", "--release", "--workspace", "--target-dir", str(RUST_TARGET_DIR)]),
    ):
        rc, stdout, stderr, sec = _run(cmd, RUST_WS, timeout=420, extra_env=env)
        steps.append({"step": label, "rc": rc, "sec": sec})
        if rc != 0:
            print(json.dumps({"ok": False, "failed_step": label, "steps": steps, "stderr": stderr[-1500:], "stdout": stdout[-800:]}, indent=2, ensure_ascii=False))
            return rc

    rel_dir = RUST_TARGET_DIR / "release"
    RUST_RT.mkdir(parents=True, exist_ok=True)
    SHIM_BIN.mkdir(parents=True, exist_ok=True)
    _deploy_binary_windows_safe(rel_dir / VAULT_RS_BIN, RUST_RT / VAULT_RS_BIN)
    _deploy_binary_windows_safe(rel_dir / VAULT_RS_BIN, SHIM_BIN / VAULT_RS_BIN)
    accel_src = rel_dir / VAULT_ACCEL_SRC
    if accel_src.is_file():
        _deploy_binary_windows_safe(accel_src, RUST_RT / VAULT_ACCEL_DST)
    if not _IS_WIN:
        for bp in (RUST_RT / VAULT_RS_BIN, SHIM_BIN / VAULT_RS_BIN):
            if bp.is_file():
                bp.chmod(0o755)

    pruned_mb = 0.0
    if getattr(args, "prune_debug", False):
        pruned_mb = _prune_external_rust_debug()

    out = {
        "ok": True,
        "steps": steps,
        "vault_rs_bin": VAULT_RS_BIN,
        "vault_accel_ext": VAULT_ACCEL_DST,
        "vault_rs_exe_sha12": _sha12(RUST_RT / VAULT_RS_BIN),
        "vault_accel_pyd_sha12": _sha12(RUST_RT / VAULT_ACCEL_DST),
        "pruned_debug_mb": pruned_mb,
        "target_dir_after_mb": round(_dir_size_bytes(RUST_TARGET_DIR) / 1e6, 1),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_build_go(_args: argparse.Namespace) -> int:
    if not GO_WS.is_dir():
        print(f"[ERROR] vault-go workspace missing: {GO_WS}", file=sys.stderr)
        return 1
    GO_STAGE_DIR.mkdir(parents=True, exist_ok=True)
    staged_exe = GO_STAGE_DIR / VAULT_HUB_BIN
    steps: list[dict[str, Any]] = []
    for label, cmd in (
        ("vet", ["go", "vet", "./..."]),
        ("test", ["go", "test", "-v", "./..."]),
        ("build", ["go", "build", "-ldflags=-s -w", "-o", str(staged_exe), "."]),
    ):
        rc, stdout, stderr, sec = _run(cmd, GO_WS, timeout=180)
        steps.append({"step": label, "rc": rc, "sec": sec})
        if rc != 0:
            print(json.dumps({"ok": False, "failed_step": label, "steps": steps, "stderr": stderr[-1200:], "stdout": stdout[-800:]}, indent=2, ensure_ascii=False))
            return rc

    GO_RT.mkdir(parents=True, exist_ok=True)
    SHIM_BIN.mkdir(parents=True, exist_ok=True)
    _deploy_binary_windows_safe(staged_exe, GO_RT / VAULT_HUB_BIN)
    _deploy_binary_windows_safe(staged_exe, SHIM_BIN / VAULT_HUB_BIN)
    if not _IS_WIN:
        for bp in (GO_RT / VAULT_HUB_BIN, SHIM_BIN / VAULT_HUB_BIN):
            if bp.is_file():
                bp.chmod(0o755)
    out = {
        "ok": True,
        "steps": steps,
        "vault_hub_bin": VAULT_HUB_BIN,
        "vault_hub_exe_bytes": (GO_RT / VAULT_HUB_BIN).stat().st_size,
        "vault_hub_exe_sha12": _sha12(GO_RT / VAULT_HUB_BIN),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    out = {
        "architecture": "3-Engine Polyglot Monster (Rust Core/PyO3 + Go Unified Hub + Python AI/Oracle)",
        "shim_bin": str(SHIM_BIN),
        "rust": {
            "workspace_exists": RUST_WS.is_dir(),
            "in_vault_target_exists": (RUST_WS / "target").exists(),
            "external_target_mb": round(_dir_size_bytes(RUST_TARGET_DIR) / 1e6, 1),
            "external_debug_mb": round(_dir_size_bytes(RUST_TARGET_DIR / "debug") / 1e6, 1),
            "external_release_mb": round(_dir_size_bytes(RUST_TARGET_DIR / "release") / 1e6, 1),
            "vault_rs_bin": VAULT_RS_BIN,
            "vault_accel_ext": VAULT_ACCEL_DST,
            "vault_rs_exe_sha12": _sha12(RUST_RT / VAULT_RS_BIN),
            "vault_accel_pyd_sha12": _sha12(RUST_RT / VAULT_ACCEL_DST),
        },
        "go": {
            "workspace_exists": GO_WS.is_dir(),
            "vault_hub_bin": VAULT_HUB_BIN,
            "vault_hub_exe_exists": (GO_RT / VAULT_HUB_BIN).is_file(),
            "vault_hub_exe_sha12": _sha12(GO_RT / VAULT_HUB_BIN),
        },
        "rollback_env": "VAULT_NO_RUST=1",
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="3-Engine Polyglot Monster (Rust+Go+Python) Build, Deploy & Prune Tool")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Show Rust+Go binary status and target/ disk footprint")
    p_br = sub.add_parser("build-rust", help="Build, test, deploy vault-rs + optionally prune debug artifacts")
    p_br.add_argument("--prune-debug", action="store_true", help="Remove %%TEMP%%/vault-rs-target/debug after release deploy")
    sub.add_parser("build-go", help="Vet, test, build, and deploy Go vault-hub.exe")
    sub.add_parser("prune-rust-debug", help="Immediately remove %%TEMP%%/vault-rs-target/debug to reclaim ~1.8 GB")
    p_all = sub.add_parser("build-all", help="Build & deploy both Rust and Go engines")
    p_all.add_argument("--prune-debug", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "prune-rust-debug":
        return cmd_prune_rust_debug(args)
    if args.cmd == "build-rust":
        return cmd_build_rust(args)
    if args.cmd == "build-go":
        return cmd_build_go(args)
    if args.cmd == "build-all":
        rc1 = cmd_build_rust(args)
        if rc1 != 0:
            return rc1
        return cmd_build_go(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
