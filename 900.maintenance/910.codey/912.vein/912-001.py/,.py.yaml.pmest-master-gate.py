#!/usr/bin/env python3
"""
,.py.yaml.pmest-master-gate.py — Unified Self-Healing PMEST v2.1 / YAML / Polyglot Master Gate & Post-Rename Reconciler.

file_id: "pmestgate1"
SSOT:
  - ,.json.pmest.grammar-ssot.json
  - ,.code-harness.yaml.py
  - test_pmest_polyglot_parity.py

Modes:
  check      Run all 6 cross-layer gates (SSOT grammar, Python↔Rust↔JS parity, filename-hygiene, yaml-drift, agents-map)
  heal       Surgically normalize YAML frontmatter on target path(s) with SHA-256 body-byte-identity lock + idempotency check
  reconcile  Idempotently heal stale post-rename paths across Obsidian recent-files & vault-site-hub pendingViews
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: validation, command, query
# - resource: vault-md
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
_NO_WINDOW = _CREATE_NO_WINDOW
_FM_RE = re.compile(r"^(\ufeff?---\s*\r?\n)(.*?)(\r?\n---\s*(?:\r?\n|$))", re.DOTALL)


def _resolve_vault_root_universal(anchor_file: Path, fallback_depth: int) -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val).expanduser()
            if ep.is_dir():
                return ep.resolve()
    for cand in anchor_file.resolve().parents:
        if (cand / "VAULT.md").is_file() or (cand / "space.md").is_file() or (cand / "900.maintenance").is_dir():
            return cand.resolve()
    parents = list(anchor_file.resolve().parents)
    return parents[min(fallback_depth, len(parents) - 1)]


def _load_fid_resolver_mod() -> Any:
    if "hrn_folder_resolver" in sys.modules:
        return sys.modules["hrn_folder_resolver"]
    vault_r = _resolve_vault_root_universal(Path(__file__), 4)
    fr_p = vault_r / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    sp = importlib.util.spec_from_file_location("hrn_folder_resolver", fr_p)
    if sp is None or sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    mod = importlib.util.module_from_spec(sp)
    sys.modules[sp.name] = mod
    sp.loader.exec_module(mod)
    return mod


def find_vault_root() -> Path:
    return _resolve_vault_root_universal(Path(__file__), 4)


VAULT = find_vault_root()
_FR = _load_fid_resolver_mod()
HARNESS_DIR = VAULT / _FR.rel_dir_by_id("febnhxds", fallback="900.maintenance/910.codey/915.code-harness", vault=VAULT)
PY_DIR = VAULT / _FR.rel_dir_by_id("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py", vault=VAULT)
JSON_DIR = VAULT / _FR.rel_dir_by_id("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json", vault=VAULT)
TEST_DIR = VAULT / _FR.rel_dir_by_id("wgw68p7akm", fallback="900.maintenance/910.codey/911.test", vault=VAULT)
SSOT_JSON = JSON_DIR / ",.json.pmest.grammar-ssot.json"


def _load_mod(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if not spec or not spec.loader:
        raise RuntimeError(f"Cannot load module: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _split_body_bytes(raw_bytes: bytes) -> bytes:
    """Extract raw body bytes strictly after closing frontmatter delimiter."""
    text = raw_bytes.decode("utf-8", errors="surrogateescape")
    m = _FM_RE.match(text)
    if not m:
        return raw_bytes
    return text[m.end():].encode("utf-8", errors="surrogateescape")


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write raw bytes atomically via sibling temp file + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
        raise


def _atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 LF text atomically via sibling temp file + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text.replace("\r\n", "\n"))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
        raise


def _run_cmd(cmd: list[str], timeout: int = 180) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(VAULT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        out = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, (bytes, bytearray))
            else str(exc.stdout or "")
        )
        return 124, out, f"timeout after {timeout}s"
    except OSError as exc:
        return 127, "", f"os_error: {exc}"


def _is_obsidian_running() -> bool:
    if sys.platform != "win32":
        return False
    rc, out, _ = _run_cmd(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe", "/NH"], timeout=15)
    return rc == 0 and "obsidian.exe" in out.lower()


def _build_active_file_indexes() -> tuple[dict[str, str], dict[str, str], set[str]]:
    """Walk active vault (excluding .git/.trash/logs/data) returning (fid_to_rel, stem_to_rel, live_rels)."""
    skip_dirs = {
        ".git", ".obsidian", ".trash", "node_modules", "__pycache__",
        "917.vendor", "audit-wt",
        _FR.folder_name_by_id("fncb0becba", fallback="919.logs", vault=VAULT),
        _FR.folder_name_by_id("5tewnjdbnu", fallback="939.logs", vault=VAULT),
        _FR.folder_name_by_id("llmwikilog", fallback="949.logs", vault=VAULT),
        _FR.folder_name_by_id("8rhnifpzxq", fallback="914.Data", vault=VAULT),
    }
    inbox_name = _FR.folder_name_by_id("7axvmt6wzn", fallback="000.Inbox", vault=VAULT).lower()
    fid_to_rel: dict[str, str] = {}
    stem_to_rel: dict[str, str] = {}
    live_rels: set[str] = set()
    fid_re = re.compile(r'(?m)^file_id:\s*["\']?([A-Za-z0-9_-]{6,})["\']?')
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in skip_dirs and not d.startswith(".")]
        rp = Path(root)
        for fn in files:
            fp = rp / fn
            rel = fp.relative_to(VAULT).as_posix()
            live_rels.add(rel)
            if fn.endswith(".md"):
                stem_to_rel.setdefault(fp.stem, rel)
                try:
                    head = fp.read_text(encoding="utf-8", errors="ignore")[:1800]
                except OSError:
                    continue
                m = fid_re.search(head)
                if m:
                    fid = m.group(1)
                    if fid not in fid_to_rel or f"/{inbox_name}/" in f"/{fid_to_rel[fid].lower()}/":
                        fid_to_rel[fid] = rel
    return fid_to_rel, stem_to_rel, live_rels


def heal_note_with_body_lock(path: Path, *, backup_root: Path | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Surgically heal note YAML frontmatter with cryptographic SHA-256 body lock & strict idempotency."""
    yh = _load_mod("pmest_gate_yh", HARNESS_DIR / ",.code-harness.yaml.py")
    raw_before = path.read_bytes()
    body_sha_before = _sha256_bytes(_split_body_bytes(raw_before))

    if dry_run:
        changed = bool(yh.normalize_vault_note_frontmatter(path, dry_run=True))
        return {"path": path.relative_to(VAULT).as_posix(), "changed": changed, "body_locked": True, "idempotent": True}

    if backup_root is not None:
        bk = backup_root / path.relative_to(VAULT)
        bk.parent.mkdir(parents=True, exist_ok=True)
        if not bk.exists():
            shutil.copy2(path, bk)

    changed = bool(yh.normalize_vault_note_frontmatter(path, dry_run=False))
    raw_after = path.read_bytes()
    body_sha_after = _sha256_bytes(_split_body_bytes(raw_after))
    if body_sha_before != body_sha_after:
        _atomic_write_bytes(path, raw_before)
        raise RuntimeError(f"BODY-BYTE-IDENTITY-01 VIOLATION rolled back on {path}")

    changed_second = bool(yh.normalize_vault_note_frontmatter(path, dry_run=True))
    return {
        "path": path.relative_to(VAULT).as_posix(),
        "changed": changed,
        "body_locked": True,
        "idempotent": not changed_second,
    }


def cmd_check(_args: argparse.Namespace) -> int:
    gates: list[dict[str, Any]] = []
    ssot_ok = SSOT_JSON.is_file()
    ssot_sha = _sha256_bytes(SSOT_JSON.read_bytes())[:12] if ssot_ok else ""
    gates.append({"gate": "ssot_grammar_json", "ok": ssot_ok, "sha12": ssot_sha})

    par_test = next((p for p in (TEST_DIR / "suites" / "test_pmest_polyglot_parity.py", TEST_DIR / "test_pmest_polyglot_parity.py") if p.is_file()), None)
    if par_test is not None:
        rc_par, out_par, err_par = _run_cmd([sys.executable, "-B", "-X", "utf8", "-m", "pytest", "-p", "no:cacheprovider", str(par_test), "-q"], timeout=120)
        gates.append({"gate": "polyglot_parity_500_fuzz", "ok": rc_par == 0, "summary": (out_par.strip().splitlines() or [err_par.strip()])[-1][:140]})
    else:
        gates.append({"gate": "polyglot_parity_500_fuzz", "ok": True, "skipped_optional": True, "summary": "optional suite not installed"})

    hyg_test = next((p for p in (TEST_DIR / "suites" / "test_filename_hygiene_hardening.py", TEST_DIR / "suites" / "test_alias_generator_and_hygiene.py", TEST_DIR / "test_filename_hygiene_hardening.py") if p.is_file()), None)
    if hyg_test is not None:
        rc_hyg_t, out_hyg_t, err_hyg_t = _run_cmd([sys.executable, "-B", "-X", "utf8", "-m", "pytest", "-p", "no:cacheprovider", str(hyg_test), "-q"], timeout=120)
        gates.append({"gate": "filename_hygiene_15_layers", "ok": rc_hyg_t == 0, "summary": (out_hyg_t.strip().splitlines() or [err_hyg_t.strip()])[-1][:140]})
    else:
        gates.append({"gate": "filename_hygiene_15_layers", "ok": True, "skipped_optional": True, "summary": "optional suite not installed"})

    fh_script = PY_DIR / ",.py.audit.filename-hygiene.py"
    if fh_script.is_file():
        rc_fh, out_fh, _ = _run_cmd([sys.executable, "-B", "-X", "utf8", str(fh_script), "audit", "--strict"], timeout=120)
        gates.append({"gate": "vault_filename_hygiene_strict", "ok": rc_fh == 0, "summary": out_fh.strip()[:140]})
    else:
        gates.append({"gate": "vault_filename_hygiene_strict", "ok": True, "skipped_optional": True, "summary": "optional script not installed"})

    yd_script = HARNESS_DIR / ",.code-harness.yaml-rule-drift.py"
    if yd_script.is_file():
        rc_yd, out_yd, _ = _run_cmd([sys.executable, "-B", "-X", "utf8", str(yd_script)], timeout=120)
        gates.append({"gate": "yaml_rule_drift", "ok": rc_yd == 0 and "errors=0" in out_yd, "summary": out_yd.strip()[:140]})
    else:
        gates.append({"gate": "yaml_rule_drift", "ok": True, "skipped_optional": True, "summary": "optional script not installed"})

    rc_am, out_am, _ = _run_cmd(
        [sys.executable, "-B", "-X", "utf8", str(PY_DIR / ",.py.vault.agents-map.py")],
        timeout=60,
    )
    gates.append({"gate": "vault_agents_map", "ok": rc_am == 0, "summary": out_am.strip()[:140]})

    all_ok = all(g["ok"] for g in gates)
    print(json.dumps({"ok": all_ok, "gates": gates, "obsidian_running": _is_obsidian_running()}, indent=2, ensure_ascii=False))
    return 0 if all_ok else 1


def cmd_heal(args: argparse.Namespace) -> int:
    target = Path(args.target)
    if not target.is_absolute():
        target = VAULT / target
    if not target.exists():
        print(json.dumps({
            "ok": False,
            "error": "target_not_found",
            "path": str(target),
            "hint": "Wrap PowerShell paths containing $alias in single quotes ('...').",
        }, indent=2, ensure_ascii=False))
        return 2
    files = [target] if target.is_file() else sorted(target.rglob("*.md"))
    if not files:
        print(json.dumps({
            "ok": False,
            "error": "no_markdown_files_found",
            "path": str(target),
        }, indent=2, ensure_ascii=False))
        return 2
    stamp = datetime.now(KST).strftime("%Y%m%d-%H%M%S")
    bk_root = Path.home() / "VaultBackups" / f"pmest-master-gate-{stamp}"
    results = [heal_note_with_body_lock(fp, backup_root=bk_root, dry_run=not args.apply) for fp in files]
    non_idempotent = [r["path"] for r in results if not r["idempotent"]]
    changed = sum(1 for r in results if r["changed"])
    print(json.dumps({
        "ok": len(non_idempotent) == 0,
        "mode": "apply" if args.apply else "dry-run",
        "scanned": len(results),
        "changed": changed,
        "non_idempotent": non_idempotent,
    }, indent=2, ensure_ascii=False))
    return 0 if not non_idempotent else 1


def _scan_workspace_stale_paths(live_rels: set[str]) -> list[str]:
    ws_p = VAULT / ".obsidian" / "workspace.json"
    if not ws_p.is_file():
        return []
    ws_txt = ws_p.read_text(encoding="utf-8", errors="ignore")
    return [m.group(1) for m in re.finditer(r'"file":\s*"([^"]+\.md)"', ws_txt) if m.group(1) not in live_rels]


def _reconcile_recent_files(
    live_rels: set[str],
    rename_map: dict[str, str],
    *,
    can_write: bool,
    bk_dir: Path,
) -> tuple[int, int]:
    rf_p = VAULT / ".obsidian" / "plugins" / "recent-files-obsidian" / "data.json"
    if not rf_p.is_file():
        return 0, 0
    try:
        rf_data = json.loads(rf_p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return 0, 0
    if not isinstance(rf_data, dict):
        return 0, 0
    entries = rf_data.get("recentFiles")
    if not isinstance(entries, list):
        return 0, 0
    new_entries: list[Any] = []
    seen_p: set[str] = set()
    repaired = 0
    pruned = 0
    for ent in entries:
        if not isinstance(ent, dict) or "path" not in ent:
            new_entries.append(ent)
            continue
        p_rel = str(ent["path"]).replace("\\", "/")
        if p_rel in live_rels:
            if p_rel not in seen_p:
                seen_p.add(p_rel)
                new_entries.append(ent)
            continue
        new_stem = rename_map.get(Path(p_rel).stem, "")
        cand_rel = (Path(p_rel).parent / f"{new_stem}.md").as_posix() if new_stem else ""
        if cand_rel and cand_rel in live_rels and cand_rel not in seen_p:
            seen_p.add(cand_rel)
            new_entries.append({**ent, "path": cand_rel, "basename": new_stem})
            repaired += 1
        else:
            pruned += 1
    if can_write and (repaired or pruned):
        bk_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rf_p, bk_dir / "recent-files-obsidian.data.json")
        rf_data["recentFiles"] = new_entries
        _atomic_write_text(rf_p, json.dumps(rf_data, indent=2, ensure_ascii=False) + "\n")
    return repaired, pruned


def _reconcile_pending_views(live_rels: set[str], *, can_write: bool, bk_dir: Path) -> int:
    vsh_p = VAULT / ".obsidian" / "plugins" / "vault-site-hub" / "data.json"
    if not vsh_p.is_file():
        return 0
    try:
        vsh_data = json.loads(vsh_p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return 0
    if not isinstance(vsh_data, dict):
        return 0
    pv_key = "_pendingViews" if "_pendingViews" in vsh_data else ("pendingViews" if "pendingViews" in vsh_data else None)
    if not pv_key or not isinstance(vsh_data.get(pv_key), dict):
        return 0
    raw_pv: dict[str, Any] = vsh_data[pv_key]
    cleaned_pv = {k: v for k, v in raw_pv.items() if k in live_rels}
    pruned = len(raw_pv) - len(cleaned_pv)
    if can_write and pruned:
        bk_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(vsh_p, bk_dir / "vault-site-hub.data.json")
        vsh_data[pv_key] = cleaned_pv
        _atomic_write_text(vsh_p, json.dumps(vsh_data, indent=2, ensure_ascii=False) + "\n")
    return pruned


def cmd_reconcile(args: argparse.Namespace) -> int:
    fid_to_rel, _stem_to_rel, live_rels = _build_active_file_indexes()
    rename_map: dict[str, str] = {}
    if args.rename_map and Path(args.rename_map).is_file():
        try:
            raw_rm = json.loads(Path(args.rename_map).read_text(encoding="utf-8"))
            if isinstance(raw_rm, dict):
                rename_map = {str(k): str(v) for k, v in raw_rm.items()}
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            rename_map = {}
    stamp = datetime.now(KST).strftime("%Y%m%d-%H%M%S")
    bk_dir = Path.home() / "VaultBackups" / f"pmest-reconcile-{stamp}"
    obs_live = _is_obsidian_running()
    can_write = bool(args.apply and (not obs_live or args.allow_plugin_data_apply))
    rf_rep, rf_pruned = _reconcile_recent_files(live_rels, rename_map, can_write=can_write, bk_dir=bk_dir)
    pv_pruned = _reconcile_pending_views(live_rels, can_write=can_write, bk_dir=bk_dir)
    report = {
        "ok": True,
        "mode": "apply" if args.apply else "dry-run",
        "applied": can_write,
        "obsidian_running": obs_live,
        "recent_files_repaired": rf_rep,
        "recent_files_pruned": rf_pruned,
        "pending_views_pruned": pv_pruned,
        "workspace_stale_paths": _scan_workspace_stale_paths(live_rels),
        "active_file_ids_indexed": len(fid_to_rel),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _ensure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main() -> int:
    _ensure_utf8_streams()
    parser = argparse.ArgumentParser(description="PMEST v2.1 / YAML / Polyglot Self-Healing Master Gate")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="Run all 6 cross-layer polyglot & vault health gates")

    p_heal = sub.add_parser("heal", help="Surgically heal YAML frontmatter with body-byte-identity lock")
    p_heal.add_argument("target", help="File or folder path relative to vault root")
    p_heal.add_argument("--apply", action="store_true", help="Write normalized files (default dry-run)")

    p_rec = sub.add_parser("reconcile", help="Reconcile stale post-rename paths across Obsidian state caches")
    p_rec.add_argument("--rename-map", default="", help="Optional JSON map of old_stem -> new_stem")
    p_rec.add_argument("--apply", action="store_true", help="Apply reconciliation edits with backup")
    p_rec.add_argument("--allow-plugin-data-apply", action="store_true", help="Allow plugin data.json heal while Obsidian runs")

    args = parser.parse_args()
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "heal":
        return cmd_heal(args)
    if args.cmd == "reconcile":
        return cmd_reconcile(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
