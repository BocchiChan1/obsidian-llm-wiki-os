#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Install and synchronize all %LOCALAPPDATA%\VaultCli\bin\*.bat shims and cmdrc.bat.
file_id: "pyd0e35f4f"
"""
# @spec-list:start
# - plane: infrastructure
# - archetype: runner
# - mechanics: command
# - resource: fs-tree
# - binding: windows-cmd
# - effect: effect/fs-write
# - contract: cli-argparse, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import os
import shlex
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


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir()):  # file-id-bootstrap
                return ep
    for p in Path(__file__).resolve().parents:
        if _is_vault_root(p):
            return p
    for p in Path(__file__).resolve().parents:
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


VAULT = _resolve_vault_root()
PY_DIR = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
TOKEN_TOOLS_PY = PY_DIR / ",.py.cli.token-tools.py"
RUST_ACCEL_SHIMS: dict[str, tuple[str, Path, str]] = {
    "tsha": ("tsha", TOKEN_TOOLS_PY, "tsha"),
    "tid": ("tid", TOKEN_TOOLS_PY, "tid"),
    "tlinks": ("tlinks", TOKEN_TOOLS_PY, "tlinks"),
    "tskeleton": ("tskeleton", TOKEN_TOOLS_PY, "tskeleton"),
    "tslice": ("tslice", TOKEN_TOOLS_PY, "tslice"),
    "tdiff": ("tdiff", TOKEN_TOOLS_PY, "tdiff"),
    "tagents": ("agents-map", PY_DIR / ",.py.vault.agents-map.py", ""),
    "truskill": ("audit-ruskill", PY_DIR / ",.py.audit.ruskill-and-py-tools.py", ""),
    "tfastgrep": ("search-text", TOKEN_TOOLS_PY, "tfastgrep"),
    "trbench": ("bench", TOKEN_TOOLS_PY, "list"),
}

SHIMS: dict[str, tuple[str, bool]] = {
    "hsearch": ("hsearch", True),
    "hsolve": ("hsolve", True),
    "hskill": ("hskill", True),
    "hroute": ("hroute", True),
    "houtlink": ("houtlink", True),
    "hspec": ("hspec", True),
    "hclassify": ("hclassify", True),
    "hcode": ("hcode", True),
    "husched": ("husched", True),
    "houtbox": ("houtbox", True),
    "tskeleton": ("tskeleton", True),
    "tslice": ("tslice", True),
    "tid": ("tid", True),
    "tlinks": ("tlinks", True),
    "tsha": ("tsha", True),
    "tdiff": ("tdiff", True),
    "tagents": ("agents-map", True),
    "truskill": ("audit-ruskill", True),
    "tfastgrep": ("search-text", True),
    "trbench": ("bench", True),
    "tcheck": ("tcheck", True),
    "tgrep": ("tgrep", True),
    "twiki": ("twiki", True),
    "tverify": ("tverify", True),
    "tskill": ("tskill", True),
    "trecover": ("trecover", True),
    "theal": ("theal", True),
    "tcond": ("tcond", True),
    "tocr": ("tocr", True),
    "trerank": ("trerank", True),
    "tmodels": ("tmodels", True),
    "tgate": ("tgate", True),
    "tpy": ("tpy", True),
    "tsub": ("tsub", True),
    "ttools": ("list", True),
}


def _write_bat_shim(path: Path, content: str) -> None:
    """Write Windows .bat shim (ASCII CRLF if ASCII-safe, else UTF-8 no BOM + @chcp 65001 >nul)."""
    norm = content.replace("\r\n", "\n").replace("\n", "\r\n")
    if not norm.endswith("\r\n"):
        norm += "\r\n"
    try:
        path.write_bytes(norm.encode("ascii"))
    except UnicodeEncodeError:
        if "@chcp 65001 >nul" not in norm.lower():
            if norm.lower().startswith("@echo off\r\n"):
                norm = "@echo off\r\n@chcp 65001 >nul\r\n" + norm[len("@echo off\r\n") :]
            else:
                norm = "@chcp 65001 >nul\r\n" + norm
        path.write_bytes(norm.encode("utf-8"))


def _write_posix_shim(path: Path, body: str) -> None:
    """Write executable POSIX sh shim (UTF-8 no BOM, LF, 0o755)."""
    norm = body.replace("\r\n", "\n")
    if not norm.endswith("\n"):
        norm += "\n"
    path.write_text(norm, encoding="utf-8", newline="\n")
    path.chmod(0o755)


def _default_bin_dir() -> Path:
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_app) if local_app else (Path.home() / "AppData" / "Local")
        return base / "VaultCli" / "bin"
    xdg_bin = os.environ.get("XDG_BIN_HOME", "").strip()
    return Path(xdg_bin) if xdg_bin else (Path.home() / ".local" / "bin")


def _install_posix_shims(bin_dir: Path) -> list[str]:
    bin_dir.mkdir(parents=True, exist_ok=True)
    py_script_q = shlex.quote(str(TOKEN_TOOLS_PY))
    py_select = 'PY="${PYTHON:-python3}"\ncommand -v "$PY" >/dev/null 2>&1 || PY="python"\n'
    written: list[str] = []

    for name, (sub, no_bytecode) in SHIMS.items():
        py_flags = "-B -X utf8" if no_bytecode else "-X utf8"
        if name in RUST_ACCEL_SHIMS:
            rs_sub, fb_script, fb_sub = RUST_ACCEL_SHIMS[name]
            fb_q = shlex.quote(str(fb_script))
            py_tail = f' {shlex.quote(fb_sub)} "$@"' if fb_sub else ' "$@"'
            content = (
                "#!/usr/bin/env sh\n"
                'SHIM_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\n'
                'if [ "${VAULT_NO_RUST:-0}" != "1" ] && [ -x "$SHIM_DIR/vault-rs" ]; then\n'
                f'  exec "$SHIM_DIR/vault-rs" {shlex.quote(rs_sub)} "$@"\n'
                "fi\n"
                + py_select
                + f'exec "$PY" {py_flags} {fb_q}{py_tail}\n'
            )
        else:
            content = (
                "#!/usr/bin/env sh\n"
                + py_select
                + f'exec "$PY" {py_flags} {py_script_q} {shlex.quote(sub)} "$@"\n'
            )
        _write_posix_shim(bin_dir / name, content)
        written.append(name)

    trloop_py = PY_DIR / ",.py.rust.migration-loop.py"
    if trloop_py.is_file():
        _write_posix_shim(
            bin_dir / "trloop",
            "#!/usr/bin/env sh\n" + py_select + f'exec "$PY" -B -X utf8 {shlex.quote(str(trloop_py))} "$@"\n',
        )
        written.append("trloop")

    tpoly_py = PY_DIR / ",.py.polyglot.build-and-prune.py"
    if tpoly_py.is_file():
        _write_posix_shim(
            bin_dir / "tpoly",
            "#!/usr/bin/env sh\n" + py_select + f'exec "$PY" -B -X utf8 {shlex.quote(str(tpoly_py))} "$@"\n',
        )
        written.append("tpoly")

    vhub_content = (
        "#!/usr/bin/env sh\n"
        'SHIM_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\n'
        'if [ -x "$SHIM_DIR/vault-hub" ]; then\n'
        '  exec "$SHIM_DIR/vault-hub" "$@"\n'
        "fi\n"
        'echo "[ERR] vault-hub not installed yet. Run: tpoly build-all" >&2\n'
        "exit 1\n"
    )
    _write_posix_shim(bin_dir / "vhub", vhub_content)
    written.append("vhub")

    for extra_name, script_name in (
        ("tcode", ",.py.code.ontology-manager.py"),
        ("hact", ",.py.herdr.harness.py"),
        ("hclose", ",.py.herdr.close-wrapup.py"),
    ):
        extra_shim = bin_dir / extra_name
        if not extra_shim.is_file():
            target_py = PY_DIR / script_name
            _write_posix_shim(
                extra_shim,
                "#!/usr/bin/env sh\n" + py_select + f'exec "$PY" -B -X utf8 {shlex.quote(str(target_py))} "$@"\n',
            )
            written.append(extra_name)

    return sorted(set(written))


def install_shims(target_bin_dir: Path | None = None) -> list[str]:
    bin_dir = target_bin_dir or _default_bin_dir()
    if os.name != "nt":
        return _install_posix_shims(bin_dir)

    bin_dir.mkdir(parents=True, exist_ok=True)
    py_script = str(TOKEN_TOOLS_PY)

    for name, (sub, no_bytecode) in SHIMS.items():
        py_flags = "-B -X utf8" if no_bytecode else "-X utf8"
        if name in RUST_ACCEL_SHIMS:
            rs_sub, fb_script, fb_sub = RUST_ACCEL_SHIMS[name]
            fb_tail = f" {fb_sub} %*" if fb_sub else " %*"
            content = (
                "@echo off\r\n"
                'if "%VAULT_NO_RUST%"=="1" goto :py_fallback\r\n'
                'if exist "%~dp0vault-rs.exe" (\r\n'
                f'  "%~dp0vault-rs.exe" {rs_sub} %*\r\n'
                "  exit /b %ERRORLEVEL%\r\n"
                ")\r\n"
                ":py_fallback\r\n"
                f'python {py_flags} "{fb_script}"{fb_tail}\r\n'
            )
        else:
            content = f'@echo off\r\npython {py_flags} "{py_script}" {sub} %*\r\n'
        _write_bat_shim(bin_dir / f"{name}.bat", content)

    # Install trloop shim for Python->Rust continuous migration & Worker critique loop
    trloop_py = PY_DIR / ",.py.rust.migration-loop.py"
    if trloop_py.is_file():
        _write_bat_shim(bin_dir / "trloop.bat", f'@echo off\r\npython -B -X utf8 "{trloop_py}" %*\r\n')

    # Install tpoly shim for 3-Engine Polyglot (Rust + Go + Python) builder & disk pruner
    tpoly_py = PY_DIR / ",.py.polyglot.build-and-prune.py"
    if tpoly_py.is_file():
        _write_bat_shim(bin_dir / "tpoly.bat", f'@echo off\r\npython -B -X utf8 "{tpoly_py}" %*\r\n')

    # Install vhub shim for Go unified control-plane hub (vault-hub.exe)
    vhub_content = (
        "@echo off\r\n"
        'if exist "%~dp0vault-hub.exe" (\r\n'
        '  "%~dp0vault-hub.exe" %*\r\n'
        "  exit /b %ERRORLEVEL%\r\n"
        ")\r\n"
        "echo [ERR] vault-hub.exe not installed yet. Run: tpoly build-all\r\n"
        "exit /b 1\r\n"
    )
    _write_bat_shim(bin_dir / "vhub.bat", vhub_content)

    # Preserve standalone custom shims if missing (never clobber existing custom hact/hclose/tcode)
    tcode_bat = bin_dir / "tcode.bat"
    if not tcode_bat.is_file():
        ont_py = PY_DIR / ",.py.code.ontology-manager.py"
        _write_bat_shim(tcode_bat, f'@echo off\r\npython -B -X utf8 "{ont_py}" %*\r\n')

    hact_bat = bin_dir / "hact.bat"
    if not hact_bat.is_file():
        harness_py = PY_DIR / ",.py.herdr.harness.py"
        _write_bat_shim(hact_bat, f'@echo off\r\npython -B -X utf8 "{harness_py}" %*\r\n')

    hclose_bat = bin_dir / "hclose.bat"
    if not hclose_bat.is_file():
        close_py = PY_DIR / ",.py.herdr.close-wrapup.py"
        _write_bat_shim(hclose_bat, f'@echo off\r\npython -B -X utf8 "{close_py}" %*\r\n')

    cmdrc_lines = [
        "@echo off",
        'if not "%VAULT_CLI_CMDRC_LOADED%"=="" exit /b 0',
        'set "VAULT_CLI_CMDRC_LOADED=1"',
        'set "PATH=%LOCALAPPDATA%\\VaultCli\\bin;%PATH%"',
    ]
    for name, (sub, no_bytecode) in SHIMS.items():
        py_flags = "-B -X utf8" if no_bytecode else "-X utf8"
        if name in RUST_ACCEL_SHIMS:
            cmdrc_lines.append(f'doskey {name}="%LOCALAPPDATA%\\VaultCli\\bin\\{name}.bat" $*')
        elif sub == "list":
            cmdrc_lines.append(f'doskey {name}=python {py_flags} "{py_script}" list')
        else:
            cmdrc_lines.append(f'doskey {name}=python {py_flags} "{py_script}" {sub} $*')

    for extra_shim in ("tcode", "hact", "hclose", "trloop", "tpoly", "vhub", "drec", "trename", "tusage"):
        shim_file = bin_dir / f"{extra_shim}.bat"
        if shim_file.is_file() and extra_shim not in SHIMS:
            # Ensure Windows CRLF line endings on preserved standalone shims
            raw_b = shim_file.read_bytes()
            norm_b = raw_b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if norm_b != raw_b:
                shim_file.write_bytes(norm_b)
            cmdrc_lines.append(f'doskey {extra_shim}="%LOCALAPPDATA%\\VaultCli\\bin\\{extra_shim}.bat" $*')

    _write_bat_shim(bin_dir / "cmdrc.bat", "\r\n".join(cmdrc_lines) + "\r\n")
    return sorted(p.name for p in bin_dir.glob("*.bat"))


def main() -> int:
    installed = install_shims()
    print(f"Installed/verified {len(installed)} shims:", installed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
