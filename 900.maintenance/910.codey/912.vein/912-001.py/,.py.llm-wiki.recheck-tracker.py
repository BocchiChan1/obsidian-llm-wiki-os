#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
,.py.llm-wiki.recheck-tracker.py — Read-Only Normative Citation Staleness Tracker for 940.llm-wiki
file_id: "pyllmwkrck"

Tracks body-only SHA-256 drift STRICTLY across the normative dependency chain:
  src: 921-000.cskill | 921-100.txskill | 921-200.taskill | 921-300.corskill | 921-400.wfskill | 921-500.utrskill | 922.baking
  dst: 921-800.ruskill (SSOT rules) | 912-001.py (executable scripts)

Hard Guardrails (SPEC-LLM-WIKI-OSK-UPGRADE.md Step 4):
  - 100% read-only on all vault .md and .py files (NEVER auto-edits skills/rules/scripts)
  - Excludes 942.wiki hubs, 941.raw general knowledge notes, folder/wiki/moc/raw/log types
  - Frontmatter-immune body-only SHA-256 (ignores YAML, GUARDIAN index, and sources sections)
  - Reuses Step 2 lexical SQLite cached body_sha256 when (mtime_ns, size) match
  - Append-only JSONL ledger at 949.logs/,.jsonl.wiki-citation-rechecks.jsonl (0 initial false alarms)
  - Instant 1-second rollback via VAULT_NO_STALENESS_LINT=1
"""
# @spec-list:start
# - plane: data
# - archetype: auditor
# - mechanics: lint, ledger, hash
# - resource: vault-md, py-script, jsonl-ledger
# - binding: obsidian, llm-wiki
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, exit-012, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def _load_fid_resolver_mod() -> Any:
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    import os as _fid_os
    _env_r = _fid_os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip() or _fid_os.environ.get("VAULT_ROOT", "").strip()
    def _is_vr(_p):
        return _p.is_dir() and (
            (_p / "VAULT.md").is_file()
            or (_p / "space.md").is_file()
            or ((_p / "900.maintenance").is_dir() and (_p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((_p / "AGENTS.md").is_file() and (_p / "900.maintenance").is_dir())  # file-id-bootstrap
        )
    _v = (
        _fid_Path(_env_r)
        if _env_r and (_is_vr(_fid_Path(_env_r)) or (_fid_Path(_env_r) / "900.maintenance").is_dir())  # file-id-bootstrap
        else next(
            (p for p in _fid_Path(__file__).resolve().parents if _is_vr(p)),
            _fid_Path(__file__).resolve().parents[4],
        )
    )
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    _m = _fid_iu.module_from_spec(_sp)
    _fid_sys.modules[_sp.name] = _m
    _sp.loader.exec_module(_m)
    return _m


def _fid_rel(fid: str, fallback: str, vault: Path | None = None) -> str:
    return str(_load_fid_resolver_mod().rel_dir_by_id(fid, fallback=fallback, vault=vault))


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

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
        SCRIPT.parents[4],
    )


SCRIPT = Path(__file__).resolve()
VAULT = _resolve_vault_root()
KST = timezone(timedelta(hours=9))

_FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_FM_STRIP_RE = re.compile(r"\A---\n.*?\n---(?:\n|\Z)", re.DOTALL)
_GUARDIAN_TAIL_RE = re.compile(r"(?ms)^####\s+보존\s*색인\s*\(GUARDIAN\).*\Z")
_SOURCES_SEC_RE = re.compile(
    r"(?mis)^###\s+\d+\.\s*(?:출처|참고문헌|sources)\b.*?(?=^###\s+|\Z)"
)
_PY_FILE_ID_LINE_RE = re.compile(
    r"(?m)^[ \t]*#?[ \t]*file_id:[ \t]*[\"']?[A-Za-z0-9_-]+[\"']?[ \t]*\n?"
)
_FID_RE = re.compile(r'^[ \t]*file_id:[ \t]*["\']?([A-Za-z0-9_-]+)["\']?', re.MULTILINE)
_TYPE_INLINE_RE = re.compile(r'^[ \t]*type:[ \t]*["\']?([A-Za-z0-9_-]+)["\']?[ \t]*$', re.MULTILINE)
_YAML_LIST_ITEM_RE = re.compile(r'^[ \t]*-[ \t]*["\']?([A-Za-z0-9_-]+)["\']?')
_PY_NAME_RE = re.compile(r",\.(?:py|mjs)\.[A-Za-z0-9._-]+\.(?:py|mjs)")
_EXCLUDED_TYPES = frozenset({"folder", "wiki", "moc", "raw", "log"})

_LEXICAL_MOD_CACHE: Any | None = None


def is_staleness_lint_disabled() -> bool:
    return os.environ.get("VAULT_NO_STALENESS_LINT", "").strip().lower() in ("1", "true", "yes")


def _now_kst_iso() -> str:
    return datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")


def _resolve_scope_prefixes(vault_root: Path) -> dict[str, Any]:
    src_prefixes = (
        _fid_rel("jyu0e5spbk", fallback="900.maintenance/920.prompt/921.skill/921-000.cskill", vault=vault_root),
        _fid_rel("4yqbk2nfpz", fallback="900.maintenance/920.prompt/921.skill/921-100.txskill", vault=vault_root),
        _fid_rel("qvtvt3wdof", fallback="900.maintenance/920.prompt/921.skill/921-200.taskill", vault=vault_root),
        _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill", vault=vault_root),
        _fid_rel("v66arrioeo", fallback="900.maintenance/920.prompt/921.skill/921-400.wfskill", vault=vault_root),
        _fid_rel("utrsk1llfd", fallback="900.maintenance/920.prompt/921.skill/921-500.utrskill", vault=vault_root),
        _fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking", vault=vault_root),
    )
    return {
        "src_prefixes": src_prefixes,
        "ruskill_prefix": _fid_rel("rusk1llfd7", fallback="900.maintenance/920.prompt/921.skill/921-800.ruskill", vault=vault_root),
        "py_prefix": _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py", vault=vault_root),
        "wiki_hub_prefix": _fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki", vault=vault_root),
        "raw_prefix": _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw", vault=vault_root),
        "logs_rel": _fid_rel("llmwikilog", fallback="900.maintenance/940.llm-wiki/949.logs", vault=vault_root),
    }


def get_default_ledger_path(vault_root: Path | None = None) -> Path:
    v_root = Path(vault_root) if vault_root is not None else VAULT
    logs_rel = _fid_rel("llmwikilog", fallback="900.maintenance/940.llm-wiki/949.logs", vault=v_root)
    return v_root / logs_rel / ",.jsonl.wiki-citation-rechecks.jsonl"


def _get_lexical_index_mod() -> Any | None:
    global _LEXICAL_MOD_CACHE
    if _LEXICAL_MOD_CACHE is not None:
        return _LEXICAL_MOD_CACHE
    candidates = [
        SCRIPT.parent / ",.py.llm-wiki.lexical-index.py",
        SCRIPT.parent / ",.test.llm-wiki.lexical-index.py",
        VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.llm-wiki.lexical-index.py",
    ]
    for cand in candidates:
        if not cand.is_file():
            continue
        mod_name = "llm_wiki_lexical_index_sidecar"
        if mod_name in sys.modules:
            _LEXICAL_MOD_CACHE = sys.modules[mod_name]
            return _LEXICAL_MOD_CACHE
        spec = importlib.util.spec_from_file_location(mod_name, cand)
        if spec is None or spec.loader is None:
            continue
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _LEXICAL_MOD_CACHE = mod
        return mod
    return None


def is_excluded_target(rel_path: str, doc_type: str = "", *, scope: dict[str, Any] | None = None) -> bool:
    """Exclude 942.wiki hubs, 941.raw general notes, and structural/log types."""
    norm = rel_path.replace("\\", "/").strip("/")
    sc = scope or _resolve_scope_prefixes(VAULT)
    wiki_pfx = str(sc["wiki_hub_prefix"]).strip("/")
    raw_pfx = str(sc["raw_prefix"]).strip("/")
    if norm == wiki_pfx or norm.startswith(wiki_pfx + "/"):
        return True
    if norm == raw_pfx or norm.startswith(raw_pfx + "/"):
        return True
    if doc_type.strip().lower() in _EXCLUDED_TYPES:
        return True
    p = Path(norm)
    if p.suffix.lower() == ".md" and p.parent.name and p.stem == p.parent.name:
        return True
    return False


def compute_normative_body_sha256(
    path: Path,
    *,
    lexical_cache: dict[str, tuple[int, int, str]] | None = None,
    rel_path: str = "",
) -> str:
    """Compute frontmatter/GUARDIAN/sources-immune SHA-256, reusing lexical cache when valid."""
    is_py = path.suffix.lower() == ".py"
    if not is_py and lexical_cache and rel_path and rel_path in lexical_cache:
        try:
            st = path.stat()
            c_mtime, c_size, c_sha = lexical_cache[rel_path]
            if st.st_mtime_ns == c_mtime and st.st_size == c_size and c_sha:
                return c_sha
        except OSError as exc:
            print(f"[recheck-tracker:WARN] stat fallback for {rel_path}: {exc}", file=sys.stderr)

    text = path.read_text(encoding="utf-8", errors="ignore")
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if is_py:
        lines = norm.split("\n")
        head = "\n".join(lines[:40])
        tail = "\n".join(lines[40:])
        cleaned = (_PY_FILE_ID_LINE_RE.sub("", head) + ("\n" + tail if tail else "")).strip()
    else:
        body = _FM_STRIP_RE.sub("", norm, count=1)
        body = _GUARDIAN_TAIL_RE.sub("", body)
        body = _SOURCES_SEC_RE.sub("", body)
        cleaned = body.strip()
    return hashlib.sha256(cleaned.encode("utf-8", errors="surrogatepass")).hexdigest()


def _extract_yaml_id_field(fm_text: str, key: str) -> list[str]:
    vals: list[str] = []
    pat = re.compile(rf"^([ \t]*){re.escape(key)}:[ \t]*(.*)$", re.MULTILINE)
    for m in pat.finditer(fm_text):
        indent = len(m.group(1))
        inline = m.group(2).strip()
        if inline:
            if inline.startswith("[") and inline.endswith("]"):
                for tok in inline[1:-1].split(","):
                    cleaned = tok.strip().strip("\"'`")
                    if cleaned:
                        vals.append(cleaned)
            else:
                cleaned = inline.split("#", 1)[0].strip().strip("\"'`")
                if cleaned and cleaned not in ("null", "none", "~"):
                    vals.append(cleaned)
            continue
        tail = fm_text[m.end() :]
        for ln in tail.splitlines()[1:]:
            if not ln.strip():
                continue
            cur_indent = len(ln) - len(ln.lstrip(" \t"))
            if cur_indent <= indent and not ln.lstrip().startswith("-"):
                break
            im = _YAML_LIST_ITEM_RE.match(ln)
            if im:
                vals.append(im.group(1).strip())
            elif cur_indent <= indent:
                break
    return vals


def _extract_src_frontmatter_info(path: Path) -> tuple[str, str, list[str], list[str]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    fm_m = _FM_BLOCK_RE.search(text[:12000])
    fm_text = fm_m.group(1) if fm_m else ""
    fid_m = _FID_RE.search(fm_text)
    file_id = fid_m.group(1).strip() if fid_m else ""

    doc_type = ""
    t_vals = _extract_yaml_id_field(fm_text, "type")
    if t_vals:
        doc_type = t_vals[0].lower()
    else:
        tm = _TYPE_INLINE_RE.search(fm_text)
        if tm:
            doc_type = tm.group(1).strip().lower()

    ref_ids: list[str] = []
    for field_name in ("ids_outlink", "rule_id", "code_id"):
        for val in _extract_yaml_id_field(fm_text, field_name):
            if val not in ref_ids:
                ref_ids.append(val)

    py_names = sorted(set(_PY_NAME_RE.findall(fm_text)))
    return file_id, doc_type, ref_ids, py_names


def _collect_normative_nodes(
    vault_root: Path,
    scope: dict[str, Any],
    md_files_map: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[tuple[str, Path, str, str, list[str], list[str]]], dict[str, tuple[str, Path, str]], dict[str, tuple[str, Path, str]]]:
    src_prefixes: tuple[str, ...] = tuple(str(p).strip("/") for p in scope["src_prefixes"])
    ruskill_pfx = str(scope["ruskill_prefix"]).strip("/")
    py_pfx = str(scope["py_prefix"]).strip("/")

    src_records: list[tuple[str, Path, str, str, list[str], list[str]]] = []
    dst_by_fid: dict[str, tuple[str, Path, str]] = {}
    dst_py_by_name: dict[str, tuple[str, Path, str]] = {}

    # 1. Discover ruskill destination notes
    ruskill_dir = vault_root / ruskill_pfx
    if ruskill_dir.is_dir():
        for fp in sorted(ruskill_dir.rglob("*.md")):
            if not fp.is_file() or "914.data" in fp.parts:
                continue
            rel = fp.relative_to(vault_root).as_posix()
            meta = (md_files_map or {}).get(rel, {})
            doc_type = str(meta.get("type") or "")
            if is_excluded_target(rel, doc_type, scope=scope):
                continue
            fid = str(meta.get("file_id") or "")
            if not fid:
                head = fp.read_text(encoding="utf-8", errors="ignore")[:4096]
                fm = _FID_RE.search(head)
                fid = fm.group(1).strip() if fm else fp.stem
            if fid:
                dst_by_fid[fid] = (rel, fp, "ruskill")

    # 2. Discover 912-001.py destination scripts
    py_dir = vault_root / py_pfx
    if py_dir.is_dir():
        for fp in sorted(py_dir.glob("*.py")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(vault_root).as_posix()
            head = fp.read_text(encoding="utf-8", errors="ignore")[:3000]
            fm = _FID_RE.search(head)
            fid = fm.group(1).strip() if fm else f"py:{fp.name}"
            dst_by_fid[fid] = (rel, fp, "py_code")
            dst_py_by_name[fp.name] = (rel, fp, fid)

    # 3. Discover skill & baking source notes
    for spfx in src_prefixes:
        sdir = vault_root / spfx
        if not sdir.is_dir():
            continue
        for fp in sorted(sdir.rglob("*.md")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(vault_root).as_posix()
            fid, doc_type, ref_ids, py_names = _extract_src_frontmatter_info(fp)
            if is_excluded_target(rel, doc_type, scope=scope):
                continue
            src_fid = fid or fp.stem
            src_records.append((rel, fp, src_fid, doc_type, ref_ids, py_names))

    return src_records, dst_by_fid, dst_py_by_name


def load_latest_edge_bindings(
    ledger_path: Path,
) -> tuple[dict[tuple[str, str], dict[str, Any]], set[str]]:
    """Read append-only JSONL ledger and return latest record per (src_fid, dst_fid) + updated fids."""
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    updated_fids: set[str] = set()
    if not ledger_path.is_file():
        return latest, updated_fids
    for raw_line in ledger_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        ln = raw_line.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict):
            continue
        src_fid = str(rec.get("src_fid") or "")
        dst_fid = str(rec.get("dst_fid") or "")
        if not src_fid or not dst_fid:
            continue
        latest[(src_fid, dst_fid)] = rec
        ev = str(rec.get("event") or "")
        if ev == "recheck_updated":
            updated_fids.add(src_fid)
        elif ev == "bound":
            updated_fids.discard(src_fid)
    return latest, updated_fids


def record_recheck_updated(
    src_fid: str,
    dst_fid: str,
    src_sha: str,
    dst_sha: str,
    *,
    src_rel: str = "",
    dst_rel: str = "",
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Append an explicit recheck_updated acknowledgement record to the JSONL ledger."""
    target = ledger_path or get_default_ledger_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "event": "recheck_updated",
        "src_fid": src_fid,
        "src_rel": src_rel,
        "dst_fid": dst_fid,
        "dst_rel": dst_rel,
        "src_sha": src_sha,
        "dst_sha": dst_sha,
        "at": _now_kst_iso(),
    }
    with open(target, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def scan_stale_normative_citations(
    md_files_map: dict[str, dict[str, Any]] | None = None,
    *,
    vault_root: Path | None = None,
    ledger_path: Path | None = None,
    lexical_db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Scan normative dependency edges (skill/baking -> ruskill | 912-001.py).
    Unseen edges are baseline-bound in append-only JSONL (zero initial false alarms).
    Existing edges whose destination body_sha256 drifted are returned as stale candidates.
    """
    if is_staleness_lint_disabled():
        return {
            "ok": True,
            "skipped": True,
            "reason": "VAULT_NO_STALENESS_LINT",
            "total_edges": 0,
            "bound_new": 0,
            "stale_count": 0,
            "stale": [],
        }

    v_root = Path(vault_root) if vault_root is not None else VAULT
    scope = _resolve_scope_prefixes(v_root)
    target_ledger = ledger_path or get_default_ledger_path(v_root)
    src_records, dst_by_fid, dst_py_by_name = _collect_normative_nodes(v_root, scope, md_files_map)

    edges: list[tuple[str, Path, str, str, Path, str, str]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for src_rel, src_fp, src_fid, _doc_type, ref_ids, py_names in src_records:
        for rfid in ref_ids:
            if rfid in dst_by_fid:
                dst_rel, dst_fp, edge_kind = dst_by_fid[rfid]
                if (src_fid, rfid) not in seen_pairs:
                    seen_pairs.add((src_fid, rfid))
                    edges.append((src_rel, src_fp, src_fid, dst_rel, dst_fp, rfid, edge_kind))
        for pname in py_names:
            if pname in dst_py_by_name:
                dst_rel, dst_fp, dst_fid = dst_py_by_name[pname]
                if (src_fid, dst_fid) not in seen_pairs:
                    seen_pairs.add((src_fid, dst_fid))
                    edges.append((src_rel, src_fp, src_fid, dst_rel, dst_fp, dst_fid, "py_code"))

    # Reuse Step 2 lexical SQLite cached body_sha256 when available
    lexical_cache: dict[str, tuple[int, int, str]] = {}
    md_rels_needed = sorted({e[0] for e in edges} | {e[3] for e in edges if e[3].endswith(".md")})
    lex_mod = _get_lexical_index_mod()
    if lex_mod is not None and md_rels_needed:
        try:
            lexical_cache = lex_mod.lookup_cached_body_sha256(md_rels_needed, db_path=lexical_db_path)
        except Exception as exc:
            print(f"[recheck-tracker:WARN] lexical cache lookup skipped: {exc}", file=sys.stderr)

    sha_memo: dict[str, str] = {}

    def _get_sha(rel_p: str, abs_p: Path) -> str:
        if rel_p not in sha_memo:
            sha_memo[rel_p] = compute_normative_body_sha256(
                abs_p, lexical_cache=lexical_cache, rel_path=rel_p
            )
        return sha_memo[rel_p]

    latest_bindings, updated_fids = load_latest_edge_bindings(target_ledger)
    new_bound_records: list[dict[str, Any]] = []
    stale_candidates: list[dict[str, Any]] = []
    now_ts = _now_kst_iso()

    for src_rel, src_fp, src_fid, dst_rel, dst_fp, dst_fid, edge_kind in edges:
        src_sha = _get_sha(src_rel, src_fp)
        dst_sha = _get_sha(dst_rel, dst_fp)
        key = (src_fid, dst_fid)
        prev = latest_bindings.get(key)
        if prev is None:
            new_bound_records.append({
                "event": "bound",
                "src_fid": src_fid,
                "src_rel": src_rel,
                "dst_fid": dst_fid,
                "dst_rel": dst_rel,
                "edge_kind": edge_kind,
                "src_sha": src_sha,
                "dst_sha": dst_sha,
                "at": now_ts,
            })
        elif str(prev.get("dst_sha") or "") != dst_sha:
            stale_candidates.append({
                "src_fid": src_fid,
                "src_rel": src_rel,
                "dst_fid": dst_fid,
                "dst_rel": dst_rel,
                "edge_kind": edge_kind,
                "bound_dst_sha": str(prev.get("dst_sha") or "")[:12],
                "current_dst_sha": dst_sha[:12],
                "cascade": dst_fid in updated_fids,
                "bound_at": str(prev.get("at") or ""),
            })

    if new_bound_records:
        target_ledger.parent.mkdir(parents=True, exist_ok=True)
        with open(target_ledger, "a", encoding="utf-8", newline="\n") as fh:
            for rec in new_bound_records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    stale_candidates.sort(key=lambda x: (0 if x["cascade"] else 1, x["dst_rel"], x["src_rel"]))
    return {
        "ok": True,
        "skipped": False,
        "ledger_path": str(target_ledger),
        "total_edges": len(edges),
        "bound_new": len(new_bound_records),
        "stale_count": len(stale_candidates),
        "stale": stale_candidates,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Read-only normative citation staleness tracker for 940.llm-wiki")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("scan", help="Scan normative edges and report stale citations (read-only on vault notes)")
    sub.add_parser("status", help="Show ledger edge binding summary")

    sp_ack = sub.add_parser("ack", help="Record an explicit recheck_updated ledger entry")
    sp_ack.add_argument("--src-fid", required=True)
    sp_ack.add_argument("--dst-fid", required=True)
    sp_ack.add_argument("--src-rel", default="")
    sp_ack.add_argument("--dst-rel", default="")
    sp_ack.add_argument("--src-sha", required=True)
    sp_ack.add_argument("--dst-sha", required=True)
    return ap


def main() -> int:
    ap = build_arg_parser()
    args = ap.parse_args()
    cmd = args.cmd or "scan"

    if cmd == "scan":
        res = scan_stale_normative_citations()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if cmd == "status":
        lp = get_default_ledger_path()
        latest, updated = load_latest_edge_bindings(lp)
        print(
            json.dumps(
                {
                    "ledger_path": str(lp),
                    "exists": lp.is_file(),
                    "tracked_edges": len(latest),
                    "updated_fids": len(updated),
                    "disabled": is_staleness_lint_disabled(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if cmd == "ack":
        rec = record_recheck_updated(
            args.src_fid,
            args.dst_fid,
            args.src_sha,
            args.dst_sha,
            src_rel=args.src_rel,
            dst_rel=args.dst_rel,
        )
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
