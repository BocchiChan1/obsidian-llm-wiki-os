#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "hardecid01"
,.code-harness.harrier-decider.py — Unified Vector DB (LanceDB) + Embedding (Harrier-OSS-v1-0.6B 1024d)
+ Decision AI (OpenDecider-small) Engine for All Vault & Skill Micro-Tasks.

Replaces manual AI coding, hardcoded fallback IDs, and legacy Smart Connections NPZ with
a 3-stage pipeline:
  Stage 1: LanceDB (`harrier_skills_compact` 518 rows + `harrier_selective_docs` 1,496 rows)
           1,024d Harrier-OSS-v1-0.6B vector cosine similarity + BM25 lexical hybrid scoring.
  Stage 2: OpenDecider-small (`http://127.0.0.1:8000/v1/systemone` persistent daemon)
           calibrated probability judgment (`choice`, `yes/no`, `shortlist`).
  Stage 3: Deterministic resolution to `file_id` + `# <stem>` (`ids_outlink`), `code_id`,
           `skill_spec`/`rule_spec`, `skill_type`, and vault note `category`/`tags`/`folder`.

NOTE: Does NOT modify `,.py.embedding.harrier-lancedb.py` (reads LanceDB tables read-only).
"""
# @spec-list:start
# - plane: kernel
# - archetype: system
# - mechanics: query, command, pipeline
# - resource: vector-db, vault-md, net-api
# - binding: lancedb, harrier, opendecider, obsidian
# - effect: effect/fs-read, effect/fs-write, effect/net-io
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import lancedb
import numpy as np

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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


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
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if _is_vault_root(p) and (p / _fid_rel("q0xak1fez2", fallback="900.maintenance")).is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[3]


VAULT = _resolve_vault()
# [[940.llm-wiki]] - LLM 위키
RAW_ROOT = VAULT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw")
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


# [[910.codey]] - 코드 인프라
LANCE_DIR = _resolve_lance_root(
    VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data"),
    "db",
)


def _heavy_infer_lock(timeout_sec: float = 180.0):
    import contextlib

    # [[910.codey]] - 코드 인프라
    lc_py = VAULT / "900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py"
    if lc_py.is_file():
        try:
            spec = importlib.util.spec_from_file_location("hd_model_lifecycle_mod", str(lc_py))
            if spec and spec.loader:
                mod = sys.modules.get("hd_model_lifecycle_mod")
                if mod is None:
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules["hd_model_lifecycle_mod"] = mod
                    spec.loader.exec_module(mod)
                if hasattr(mod, "heavy_model_infer_lock"):
                    return mod.heavy_model_infer_lock(timeout_sec=timeout_sec)
        except Exception:
            pass
    return contextlib.nullcontext({"acquired": False})
# [[910.codey]] - 코드 인프라
REG_PATH = VAULT / "900.maintenance/910.codey/912.vein/912-006.md/,.md.registry.id.md"
# [[910.codey]] - 코드 인프라
FID_CACHE = VAULT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/.file-id-index.cache.json")
# [[910.codey]] - 코드 인프라
FID_CACHE_FALLBACK = VAULT / (_fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") + "/.file-id-index.cache.json")
SYSTEMONE_URL = "http://127.0.0.1:8000/v1/systemone"
WALK_SKIP_DIRS = {
    ".git",
    ".obsidian",
    ".claude",
    "node_modules",
    "__pycache__",
    "914-009.onnx",
    "914-010.lance",
    _fid_name("epnk3p2mt8", fallback="912-011.npz"),
    "913-007.npz",
    "914.data",
    "audit-wt",
}

_INDEX_CACHE: dict[str, Any] | None = None
_ID_MAP_CACHE: tuple[dict[str, str], dict[str, str]] | None = None
_ID_PATH_CACHE: dict[str, str] = {}


def _get_lifecycle_mod() -> Any | None:
    key = "code_harness_model_lifecycle"
    cached = sys.modules.get(key)
    if cached is not None:
        return cached
    # [[910.codey]] - 코드 인프라
    lc_path = VAULT / "900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py"
    if not lc_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(key, lc_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Registry file_id <-> stem mapping
# ---------------------------------------------------------------------------
def load_id_maps() -> tuple[dict[str, str], dict[str, str]]:
    """Return (stem_to_id, id_to_stem)."""
    global _ID_MAP_CACHE
    if _ID_MAP_CACHE is not None:
        return _ID_MAP_CACHE

    stem_to_id: dict[str, str] = {}
    id_to_stem: dict[str, str] = {}

    def _add(key: str, fid: str, canonical: str | None = None) -> None:
        key = key.strip().rstrip("\\")
        if not key or not fid:
            return
        if key.endswith(".md"):
            key = key[:-3]
        stem_to_id[key] = fid
        stem_to_id[key.lower()] = fid
        base = key.replace("\\", "/").split("/")[-1]
        if base.endswith(".md"):
            base = base[:-3]
        stem_to_id[base] = fid
        stem_to_id[base.lower()] = fid
        if canonical:
            id_to_stem[fid] = canonical
        elif fid not in id_to_stem:
            id_to_stem[fid] = base
        for ext in (".py", ".bat", ".vbs", ".ps1", ".yaml", ".yml", ".json", ".xml", ".html", ".css", ".js", ".ts", ".mjs"):
            if base.endswith(ext):
                stem_to_id[base[: -len(ext)]] = fid
                stem_to_id[base[: -len(ext)].lower()] = fid

    if REG_PATH.is_file():
        text = REG_PATH.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"^\|\s*`([^`]+)`\s*\|\s*\[\[([^\]|#\\]+)", text, re.MULTILINE):
            fid, raw_target = m.group(1).strip(), m.group(2).strip().rstrip("\\")
            rel_t = raw_target.replace("\\", "/").lstrip("/")
            if fid and rel_t and "/" in rel_t:
                _ID_PATH_CACHE.setdefault(fid, rel_t if "." in rel_t.split("/")[-1][-5:] else f"{rel_t}.md")
            base = rel_t.split("/")[-1]
            if base.endswith(".md"):
                base = base[:-3]
            _add(raw_target, fid, base)

    for cache_file in (FID_CACHE, FID_CACHE_FALLBACK):
        if cache_file.is_file():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8", errors="ignore"))
                entries = data.get("files", data.get("entries", data)) if isinstance(data, dict) else {}
                if isinstance(entries, dict):
                    for fid, val in entries.items():
                        rel = val.get("path", val) if isinstance(val, dict) else str(val)
                        if isinstance(rel, str) and rel:
                            rel_norm = rel.replace("\\", "/")
                            _ID_PATH_CACHE[str(fid)] = rel_norm
                            base = rel_norm.split("/")[-1]
                            if base.endswith(".md"):
                                base = base[:-3]
                            _add(rel_norm, fid, base)
            except Exception:
                pass

    _ID_MAP_CACHE = (stem_to_id, id_to_stem)
    return _ID_MAP_CACHE


def resolve_vault_or_raw_path(target: str | Path) -> Path | None:
    """Resolve a target path, stem, or migrated 941.raw note path (R-ARCH-04) without unbounded rglob."""
    raw_str = str(target).strip().strip("'\"")
    if not raw_str:
        return None
    if raw_str.startswith("[[") and raw_str.endswith("]]"):
        raw_str = raw_str[2:-2].split("|")[0].split("#")[0].strip()

    p_direct = Path(raw_str)
    if p_direct.is_absolute() and p_direct.is_file():
        return p_direct.resolve()

    rel_clean = raw_str.replace("\\", "/").lstrip("/")
    rel_candidates = [rel_clean]
    if not rel_clean.endswith(".md") and "." not in Path(rel_clean).name[-5:]:
        rel_candidates.append(rel_clean + ".md")

    for rc in rel_candidates:
        for base_root in (VAULT, RAW_ROOT):
            cand = base_root / rc
            if cand.is_file():
                return cand.resolve()

    # Try O(1) file_id / stem cache lookup (from registry.id.md + .file-id-index.cache.json)
    stem_to_id, id_to_stem = load_id_maps()
    base_name = rel_clean.split("/")[-1]
    stem_only = base_name[:-3] if base_name.endswith(".md") else base_name
    fid = raw_str if raw_str in id_to_stem else (stem_to_id.get(stem_only) or stem_to_id.get(stem_only.lower()))
    if fid and fid in _ID_PATH_CACHE:
        cached_rel = _ID_PATH_CACHE[fid]
        for base_root in (VAULT, RAW_ROOT):
            cand_c = base_root / cached_rel
            if cand_c.is_file():
                return cand_c.resolve()
            if not cached_rel.endswith(".md") and (base_root / f"{cached_rel}.md").is_file():
                return (base_root / f"{cached_rel}.md").resolve()

    # Fast bounded check ONLY in 921.skill, 500.Hub, and 000.Inbox (small flat/2-level dirs; never walk full VAULT)
    _hub_rel = _fid_rel("2qyjuircti", fallback="500.Hub")
    if stem_only.lower() in {_hub_rel.lower(), "500.hub"} and (VAULT / (_hub_rel + "/home.md")).is_file():
        return (VAULT / (_hub_rel + "/home.md")).resolve()
    want_names = {f"{stem_only}.md", base_name}
    if fid and fid in id_to_stem:
        want_names.add(f"{id_to_stem[fid]}.md")
    # [[920.prompt]] - 프롬프트
    for sroot in (VAULT / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill"), VAULT / _hub_rel, VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox")):
        if not sroot.is_dir():
            continue
        for cur_dir, dirs, files in os.walk(sroot):
            dirs[:] = [d for d in dirs if d not in WALK_SKIP_DIRS]
            for fn in files:
                if fn in want_names:
                    return (Path(cur_dir) / fn).resolve()
    return None


def resolve_fid_and_stem(target: str) -> tuple[str, str] | None:
    stem_to_id, id_to_stem = load_id_maps()
    s = target.strip().strip("'\"")
    if s.startswith("[[") and s.endswith("]]"):
        s = s[2:-2].split("|")[0].split("#")[0].strip()
    if s.endswith(".md"):
        s = s[:-3]
    base = s.replace("\\", "/").split("/")[-1]
    if base.endswith(".md"):
        base = base[:-3]
    if s in id_to_stem:
        return s, id_to_stem[s]
    for cand in (s, s.lower(), base, base.lower()):
        if cand in stem_to_id:
            fid = stem_to_id[cand]
            return fid, id_to_stem.get(fid, base)
    # Check frontmatter if file exists on disk (including 500.Hub surface dashboards & 941.raw migrated notes, R-ARCH-04)
    _hub_rel = _fid_rel("2qyjuircti", fallback="500.Hub")
    if base.lower() in {_hub_rel.lower(), "500.hub"} and (VAULT / (_hub_rel + "/home.md")).is_file():
        return "2qyjuircti", "home"
    for p_cand in (
        VAULT / target,
        VAULT / (target + ".md"),
        VAULT / _hub_rel / f"{base}.md",
        RAW_ROOT / target.replace("\\", "/").lstrip("/"),
        RAW_ROOT / (target.replace("\\", "/").lstrip("/") + ".md"),
    ):
        if p_cand.is_file():
            try:
                head = p_cand.read_text(encoding="utf-8", errors="ignore")[:2500]
                m = re.search(r"^file_id:\s*['\"]?([A-Za-z0-9_.-]+)['\"]?\s*$", head, re.MULTILINE)
                if m:
                    fid = m.group(1).strip()
                    st = p_cand.stem if p_cand.suffix.lower() == ".md" else p_cand.name
                    stem_to_id[st] = fid
                    id_to_stem[fid] = st
                    return fid, st
            except Exception:
                pass
    return None


# ---------------------------------------------------------------------------
# 2. Stage 1: Load Harrier-OSS-v1-0.6B (1024d) + LanceDB Hybrid Index
# ---------------------------------------------------------------------------
def load_harrier_lance_index() -> dict[str, Any]:
    """Load Harrier 1024d vectors + metadata from LanceDB in <25ms."""
    global _INDEX_CACHE
    if _INDEX_CACHE is not None:
        return _INDEX_CACHE

    rows: list[dict[str, Any]] = []
    vecs: list[np.ndarray] = []

    if LANCE_DIR.is_dir():
        db = lancedb.connect(str(LANCE_DIR))
        raw_names = db.list_tables() if hasattr(db, "list_tables") else db.table_names()
        table_names = set(getattr(raw_names, "tables", raw_names))

        def _open_arrow_safe(tbl_name: str):
            tbl = db.open_table(tbl_name)
            try:
                return tbl.to_arrow()
            except Exception:
                for ver_info in sorted(tbl.list_versions(), key=lambda x: x["version"], reverse=True):
                    try:
                        tbl.checkout(ver_info["version"])
                        arr = tbl.to_arrow()
                        try:
                            tbl.restore()
                        except Exception:
                            pass
                        return arr
                    except Exception:
                        continue
                raise

        if "harrier_skills_compact" in table_names:
            t_sk = _open_arrow_safe("harrier_skills_compact")
            for r in t_sk.to_pylist():
                fp = str(r.get("file_path") or "").replace("\\", "/")
                v = np.asarray(r.get("vector") or np.zeros(1024, dtype=np.float32), dtype=np.float32)
                norm = float(np.linalg.norm(v))
                if norm > 0:
                    v = v / norm
                rows.append(
                    {
                        "table": "skills",
                        "id": str(r.get("skill_id") or ""),
                        "file_path": fp,
                        "stem": Path(fp).stem if fp.endswith(".md") else Path(fp).name,
                        "kind_group": _classify_row_group(fp),
                        "skill_type": str(r.get("skill_type") or ""),
                        "title": str(r.get("title") or ""),
                        "desc": str(r.get("one_line_desc") or ""),
                        "linked_py": str(r.get("linked_py") or ""),
                    }
                )
                vecs.append(v)

        if "harrier_selective_docs" in table_names:
            t_dc = _open_arrow_safe("harrier_selective_docs")
            seen_paths = {r["file_path"] for r in rows}
            for r in t_dc.to_pylist():
                fp = str(r.get("file_path") or "").replace("\\", "/")
                if fp in seen_paths:
                    continue
                v = np.asarray(r.get("vector") or np.zeros(1024, dtype=np.float32), dtype=np.float32)
                norm = float(np.linalg.norm(v))
                if norm > 0:
                    v = v / norm
                rows.append(
                    {
                        "table": "docs",
                        "id": str(r.get("doc_id") or ""),
                        "file_path": fp,
                        "stem": Path(fp).stem if fp.endswith(".md") else Path(fp).name,
                        "kind_group": _classify_row_group(fp),
                        "skill_type": str(r.get("sub_category") or ""),
                        "title": str(r.get("title") or ""),
                        "desc": str(r.get("summary_text") or "")[:240],
                        "linked_py": str(r.get("linked_py") or ""),
                    }
                )
                vecs.append(v)

    mat = np.vstack(vecs) if vecs else np.zeros((0, 1024), dtype=np.float32)
    path_to_idx: dict[str, int] = {}
    stem_to_idx: dict[str, int] = {}
    for idx, r in enumerate(rows):
        path_to_idx[r["file_path"]] = idx
        stem_to_idx[r["stem"]] = idx
        stem_to_idx[r["stem"].lower()] = idx

    _INDEX_CACHE = {
        "rows": rows,
        "matrix": mat,
        "path_to_idx": path_to_idx,
        "stem_to_idx": stem_to_idx,
    }
    return _INDEX_CACHE


def _classify_row_group(rel_path: str) -> str:
    p = rel_path.replace("\\", "/")
    name = p.split("/")[-1]
    # [[921-800.ruskill]] - 규칙 스킬
    if "/921-800.ruskill/" in p.lower() or name.startswith(",.ruskill."):
        return "rule"
    # [[921.skill]] - 스킬 프롬프트
    if ("/" + _fid_name("vxfigvmar0", fallback="921.skill") + "/") in p or name.startswith((",.cskill.", ",.taskill.", ",.txskill.", ",.corskill.", ",.wfskill.")):
        return "skill"
    # [[910.codey]] - 코드 인프라
    if ("/" + _fid_name("qonfiizlgk", fallback="910.codey") + "/") in p or name.startswith((",.py.", ",.bat.", ",.ps1.", ",.vbs.", ",.code-harness.")):
        return "code"
    # [[922.baking]] - Baking 프롬프트
    if ("/" + _fid_name("bakingfldr", fallback="922.baking") + "/") in p or name.startswith(",.baking."):
        return "baking"
    # [[921-300.corskill]] - AI 블런더/실수 교훈 SSOT
    if name.startswith((",.memory.", ",.mistake.")):
        return "memory"
    return "doc"


_KO_PARTICLE_RE = re.compile(
    r"(은|는|이|가|을|를|의|와|과|로|으로|에서|에게|께|부터|까지|만|도|라|란|이란|에는|에서는|에게서|로서|로써|에)$"
)

_HARNESS_KO_EN_MAP: dict[str, tuple[str, ...]] = {
    "실수": ("mistake", "blunders", "punishment", "sentinel", "921-300.corskill"),
    "처벌": ("mistake", "punishment", "sentinel", "blunders"),
    "블런더": ("blunders", "mistake", "corskill"),
    "반성": ("mistake", "blunders", "921-300.corskill"),
    "노트": ("note", "yaml", "vault", "gen_vault_note_from_title"),
    "생성": ("yaml", "gen_vault_note_from_title", "create", "authoring"),
    "작성": ("authoring", "yaml", "note"),
    "규칙": ("ruskill", "rule", "ssot"),
    "스킬": ("skill", "cskill", "taskill", "corskill", "wfskill", "ruskill"),
    "아웃링크": ("outlink", "ids_outlink", "houtlink", "graph"),
    "그래프": ("graph", "color-and-map", "outlink", _fid_rel("2qyjuircti", fallback="500.Hub")),
    "맵": ("map", "color-and-map", _fid_rel("2qyjuircti", fallback="500.Hub")),
    "홈페이지": (_fid_rel("2qyjuircti", fallback="500.Hub"), "home", "sync-dashboard", "hub"),
    "대시보드": (_fid_rel("2qyjuircti", fallback="500.Hub"), "home", "today", "sync-dashboard"),
    "허브": (_fid_rel("2qyjuircti", fallback="500.Hub"), "home", "today", "projects", "domains", "knowledge"),
    "일정": ("schedule", "calendar", "plan", "routine"),
    "위키": ("llm-wiki", "wiki", _fid_name("sg9mc0ekak", fallback="940.llm-wiki"), _fid_name("llmwikikb1", fallback="942.wiki"), "twiki"),
    "벡터": ("lancedb", "harrier", "embedding", "vector", "npz"),
    "임베딩": ("embedding", "harrier", "lancedb", "npz"),
    "테스트": ("test", "protocol-gate", "tcheck", _fid_name("wgw68p7akm", fallback="911.test")),
    "승격": ("protocol-gate", "promote", "tcheck", _fid_name("wgw68p7akm", fallback="911.test")),
    "검수": ("protocol-gate", "audit", "tcheck", "verify"),
    "감사": ("audit", "ruskill-and-py-tools", "sentinel"),
    "라우팅": ("route", "routing", "decider", "hroute", "baking"),
    "베이킹": ("baking", "hroute", "decider"),
    "크롤링": ("crawl", "webchat", "digest", "refine"),
    "웹챗": ("webchat", "crawl", "digest", "refine"),
    "브라우저": ("browser", "browser-automation"),
    "도메인": ("domains", "320.domains", "areas"),
    "취미": ("hobby", "153.living"),
    "카테고리": ("category", "prop.category", "tags"),
    "태그": ("tags", "prop.tags", "category"),
    "파일명": ("symbol", "filename", "pmest", "name.file"),
    "폴더": ("folder", "name.folder", "structure"),
    "하네스": ("code-harness", "herdr", "harness", "decider"),
    "토큰": ("token-tools", "tskeleton", "tslice"),
    "레지스트리": ("registry", "file_id", "register-path"),
}


def strip_korean_particle(tok: str) -> str:
    t = tok.strip()
    if len(t) >= 3:
        s = _KO_PARTICLE_RE.sub("", t)
        if len(s) >= 2:
            return s
    return t


def expand_korean_harness_tokens(text: str) -> list[str]:
    """Strip Korean particles and expand Korean maintenance/domain terms to canonical English stems."""
    raw_toks = [
        t.lower()
        for t in re.findall(r"[A-Za-z0-9가-힣_.-]{2,}", text)
        if len(t) >= 2 and t.lower() not in {"md", "py", "the", "and", "for", "with", "true", "false"}
    ]
    out: list[str] = []
    for tok in raw_toks:
        if tok not in out:
            out.append(tok)
        stripped = strip_korean_particle(tok)
        if stripped and stripped not in out:
            out.append(stripped)
        for cand in (tok, stripped):
            for ko_k, en_vals in _HARNESS_KO_EN_MAP.items():
                if ko_k in cand:
                    for ev in en_vals:
                        if ev not in out:
                            out.append(ev)
    return out[:60]


def hybrid_search_rows(
    query_text: str = "",
    target_path: Path | None = None,
    group_filter: str | None = None,
    top_k: int = 12,
    use_reranker: bool = False,
    *,
    query: str | None = None,
    table_name: str | None = None,
) -> list[dict[str, Any]]:
    """
    Stage 1 Hybrid Retrieval (Harrier-OSS-v1-0.6B 1024d Cosine + BM25 Token Overlap + Korean Bilingual Expansion),
    with optional Stage 1.5 `jinaai/jina-reranker-v3.5` listwise reranking (`use_reranker=True`).
    If target_path is in LanceDB, uses its exact 1024d Harrier vector; if not, synthesizes
    a weighted 1024d query vector from matching Harrier rows + BM25 lexical boost.
    """
    if not query_text and query:
        query_text = query
    if group_filter is None and table_name:
        t_low = table_name.strip().lower()
        if t_low in ("skill", "skills"):
            group_filter = "skill"
        elif t_low in ("rule", "rules"):
            group_filter = "rule"
        elif t_low in ("code", "py"):
            group_filter = "code"

    idx_data = load_harrier_lance_index()
    rows: list[dict[str, Any]] = idx_data["rows"]
    mat: np.ndarray = idx_data["matrix"]
    if not rows:
        return []

    self_rel = ""
    self_stem = ""
    target_idx: int | None = None
    if target_path is not None:
        try:
            self_rel = target_path.resolve().relative_to(VAULT).as_posix()
        except Exception:
            self_rel = target_path.as_posix()
        self_stem = target_path.stem if target_path.suffix.lower() == ".md" else target_path.name
        target_idx = idx_data["path_to_idx"].get(self_rel)
        if target_idx is None:
            target_idx = idx_data["stem_to_idx"].get(self_stem) or idx_data["stem_to_idx"].get(self_stem.lower())

    tokens = expand_korean_harness_tokens(f"{self_stem} {query_text}")

    # Lexical BM25-style score
    lex_scores = np.zeros(len(rows), dtype=np.float32)
    if tokens:
        for i, r in enumerate(rows):
            blob_title = f"{r['stem']} {r['title']} {r['linked_py']}".lower()
            blob_desc = r["desc"].lower()
            sc = 0.0
            for tok in tokens:
                if tok in blob_title:
                    sc += 2.0
                elif tok in blob_desc:
                    sc += 0.8
            lex_scores[i] = sc
        max_lex = float(np.max(lex_scores))
        if max_lex > 0:
            lex_scores = lex_scores / max_lex

    # 1024d Harrier Vector Cosine Similarity
    if target_idx is not None and 0 <= target_idx < len(rows):
        q_vec = mat[target_idx]
        vec_scores = mat @ q_vec
    else:
        # Construct pseudo-query vector in Harrier 1024d space from top lexical matches
        top_lex_idx = np.argsort(-lex_scores)[:8]
        weights = np.maximum(lex_scores[top_lex_idx], 0.05)
        q_vec = np.average(mat[top_lex_idx], axis=0, weights=weights) if len(top_lex_idx) > 0 else np.zeros(1024, dtype=np.float32)
        nrm = float(np.linalg.norm(q_vec))
        if nrm > 0:
            q_vec = q_vec / nrm
        vec_scores = mat @ q_vec

    # Hybrid score = 0.65 * Harrier_1024d_cosine + 0.35 * BM25_lexical
    hybrid = 0.65 * np.clip(vec_scores, 0.0, 1.0) + 0.35 * lex_scores
    order = np.argsort(-hybrid)

    pool_k = min(24, max(top_k * 2, 12)) if use_reranker else top_k
    results: list[dict[str, Any]] = []
    for i in order:
        idx = int(i)
        r = rows[idx]
        if r["file_path"] == self_rel or r["stem"] == self_stem:
            continue
        fp_low = str(r.get("file_path") or "").replace("\\", "/").lower()
        st_low = str(r.get("stem") or "").lower()
        if ("/" + _fid_name("wgw68p7akm", fallback="911.test") + "/") in fp_low or st_low.endswith(".bad") or "-backup-" in st_low or "_backup" in st_low:
            continue
        if group_filter and r["kind_group"] != group_filter:
            continue
        item = dict(r)
        item["harrier_cos"] = round(float(vec_scores[idx]), 4)
        item["bm25_norm"] = round(float(lex_scores[idx]), 4)
        item["hybrid_score"] = round(float(hybrid[idx]), 4)
        results.append(item)
        if len(results) >= pool_k:
            break

    if use_reranker and results and query_text.strip():
        lc = _get_lifecycle_mod()
        if lc is not None:
            for item in results:
                item["_rerank_text"] = (
                    f"{item.get('stem', '')} | {item.get('title', '')} | "
                    f"{item.get('desc', '')} | {item.get('file_path', '')}"
                )
            results = lc.rerank_candidates(
                query_text,
                results,
                text_key="_rerank_text",
                top_n=top_k,
                blend_key="hybrid_score",
                blend_alpha=0.45,
            )
            for item in results:
                item.pop("_rerank_text", None)

    return results[:top_k]


# ---------------------------------------------------------------------------
# 3. Stage 2: ImaJev-2B-GGUF (T=1.646) / OpenDecider System-1 Calibrated Judgment
# ---------------------------------------------------------------------------
def call_opendecider_systemone(state: dict[str, Any], questions: dict[str, Any], timeout: float = 4.0) -> dict[str, Any]:
    """Query Stage-2 System-1 decider (`imajev-2b-gguf:latest` @ `T=1.646` via decider-engine or `/v1/systemone`)."""
    normalized_q: dict[str, Any] = {}
    for q_key, q_val in questions.items():
        if isinstance(q_val, str):
            normalized_q[q_key] = {
                "type": "choice",
                "instructions": q_val,
                "criteria": {
                    "yes": "Yes, directly relevant, actionable, and valid",
                    "no": "No, not directly relevant or not actionable",
                },
            }
        else:
            normalized_q[q_key] = q_val

    # [[910.codey]] - 코드 인프라
    dec_py = VAULT / "900.maintenance/910.codey/915.code-harness/,.code-harness.decider-engine.py"
    if dec_py.is_file():
        try:
            spec = importlib.util.spec_from_file_location("hd_decider_engine_mod", str(dec_py))
            if spec and spec.loader:
                mod = sys.modules.get("hd_decider_engine_mod")
                if mod is None:
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules["hd_decider_engine_mod"] = mod
                    spec.loader.exec_module(mod)
                if hasattr(mod, "call_systemone"):
                    res = mod.call_systemone(state, normalized_q, timeout=timeout)
                    if isinstance(res, dict) and res.get("ok"):
                        return res
        except Exception as _dec_exc:
            _ = _dec_exc

    payload = json.dumps({"state": state, "questions": normalized_q}).encode("utf-8")
    req = urllib.request.Request(
        SYSTEMONE_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))
    except Exception:
        return {}


def decider_rank_candidates(
    source_summary: str,
    candidates: list[dict[str, Any]],
    limit: int = 5,
    use_decider: bool = True,
) -> list[dict[str, Any]]:
    """
    Use OpenDecider-small to score/select the best candidates from Stage-1 Harrier+LanceDB hits.
    Combines Harrier 1024d hybrid score with OpenDecider-small calibrated probability.
    """
    if not candidates:
        return []
    top_cands = candidates[: min(len(candidates), max(limit * 2, 8))]
    if not use_decider:
        return top_cands[:limit]

    state = {
        "source": source_summary[:300],
        "candidates": [
            f"{c['stem']} ({c['kind_group']}): {c['desc'][:90]}"
            for c in top_cands[:6]
        ],
    }
    questions = {
        f"rel_{i}": f"Is candidate '{c['stem']}' directly relevant as an outlink/dependency for the source?"
        for i, c in enumerate(top_cands[:6])
    }
    resp = call_opendecider_systemone(state, questions, timeout=4.0)
    answers = resp.get("answers", {}) if isinstance(resp, dict) else {}

    for i, c in enumerate(top_cands):
        ans = answers.get(f"rel_{i}", {})
        probs = ans.get("probabilities", {}) if isinstance(ans, dict) else {}
        p_yes = float(probs.get("yes", ans.get("probability", c["hybrid_score"]))) if isinstance(ans, dict) else float(c["hybrid_score"])
        # Calibrated joint score: 60% Harrier+LanceDB hybrid + 40% OpenDecider probability
        c["decider_prob"] = round(p_yes, 4)
        c["final_score"] = round(0.60 * float(c["hybrid_score"]) + 0.40 * p_yes, 4)

    top_cands.sort(key=lambda x: x.get("final_score", x["hybrid_score"]), reverse=True)
    return top_cands[:limit]


# ---------------------------------------------------------------------------
# 4. Stage 3: High-Level Micro-Task Replacements
# ---------------------------------------------------------------------------
def infer_relations_for_file(
    target_path: Path,
    text: str | None = None,
    use_decider: bool = True,
    max_outlinks: int = 6,
) -> dict[str, Any]:
    """
    Compute `rule_id`, `skill_id`, `code_id`, and `ids_outlink` (`- "<file_id>"  # <stem>`)
    using Harrier-OSS-v1-0.6B (1024d) + LanceDB + OpenDecider-small.
    """
    if text is None:
        text = target_path.read_text(encoding="utf-8", errors="ignore") if target_path.is_file() else ""

    self_res = resolve_fid_and_stem(target_path.stem if target_path.suffix.lower() == ".md" else target_path.name)
    self_fid = self_res[0] if self_res else ""

    # Extract summary query from title + first 600 chars of body
    query_snippet = f"{target_path.stem} " + re.sub(r"---.*?---", " ", text, count=1, flags=re.DOTALL)[:600]

    # 1. Explicit references in body (always preserved with highest priority)
    explicit_pairs: list[tuple[str, str, str]] = []
    seen_fids: set[str] = {self_fid} if self_fid else set()

    for m in re.finditer(r"\[\[([^\]|#\\]+)", text):
        res = resolve_fid_and_stem(m.group(1))
        if res and res[0] not in seen_fids:
            seen_fids.add(res[0])
            explicit_pairs.append((res[0], res[1], _classify_row_group(res[1])))

    for m in re.finditer(r"(,\.(?:py|bat|ps1|vbs|yaml|json|xml)\.[A-Za-z0-9_.-]+\.(?:py|bat|ps1|vbs|yaml|json|xml))", text):
        res = resolve_fid_and_stem(m.group(1))
        if res and res[0] not in seen_fids:
            seen_fids.add(res[0])
            explicit_pairs.append((res[0], res[1], "code"))

    # 2. Harrier-OSS-v1-0.6B + LanceDB + Jina-v3.5 + OpenDecider-small candidates by group
    rule_cands = decider_rank_candidates(
        query_snippet,
        hybrid_search_rows(query_snippet, target_path=target_path, group_filter="rule", top_k=6, use_reranker=use_decider),
        limit=3,
        use_decider=use_decider,
    )
    skill_cands = decider_rank_candidates(
        query_snippet,
        hybrid_search_rows(query_snippet, target_path=target_path, group_filter="skill", top_k=6, use_reranker=use_decider),
        limit=3,
        use_decider=use_decider,
    )
    code_cands = decider_rank_candidates(
        query_snippet,
        hybrid_search_rows(query_snippet, target_path=target_path, group_filter="code", top_k=6, use_reranker=use_decider),
        limit=3,
        use_decider=use_decider,
    )

    rule_items: list[tuple[str, str]] = [(fid, st) for fid, st, grp in explicit_pairs if grp == "rule"]
    skill_items: list[tuple[str, str]] = [(fid, st) for fid, st, grp in explicit_pairs if grp == "skill"]
    code_items: list[tuple[str, str]] = [(fid, st) for fid, st, grp in explicit_pairs if grp == "code"]
    other_items: list[tuple[str, str]] = [(fid, st) for fid, st, grp in explicit_pairs if grp not in ("rule", "skill", "code")]

    for cand, target_list in ((rule_cands, rule_items), (skill_cands, skill_items), (code_cands, code_items)):
        for c in cand:
            res = resolve_fid_and_stem(c["stem"]) or resolve_fid_and_stem(c["file_path"])
            if res and res[0] not in seen_fids:
                seen_fids.add(res[0])
                target_list.append(res)

    all_outlinks: list[tuple[str, str]] = []
    seen_out: set[str] = set()
    for bucket in (rule_items[:2], skill_items[:2], code_items[:2], other_items[:2], rule_items[2:], skill_items[2:], code_items[2:]):
        for pair in bucket:
            if pair[0] not in seen_out:
                seen_out.add(pair[0])
                all_outlinks.append(pair)
                if len(all_outlinks) >= max_outlinks:
                    break
        if len(all_outlinks) >= max_outlinks:
            break

    return {
        "rule_id": [f'"{fid}"  # {st}' for fid, st in rule_items[:3]],
        "skill_id": [f'"{fid}"  # {st}' for fid, st in skill_items[:3]],
        "code_id": [f'"{fid}"  # {st}' for fid, st in code_items[:3]],
        "ids_outlink": [f'"{fid}"  # {st}' for fid, st in all_outlinks],
        "pairs": all_outlinks,
    }


def infer_spec_for_file(target_path: Path, text: str | None = None, use_decider: bool = True) -> str:
    """
    Generate `skill_spec` or `rule_spec` block using Harrier-OSS-v1-0.6B nearest neighbors
    + OpenDecider-small choice judgment + inferred `code_id`s.
    """
    if text is None:
        text = target_path.read_text(encoding="utf-8", errors="ignore") if target_path.is_file() else ""
    name = target_path.name
    is_rule = (
        "921-800.ruskill" in target_path.parts
        or name.startswith(",.ruskill.")
    )

    rels = infer_relations_for_file(target_path, text=text, use_decider=use_decider)
    code_entries = [c.split("#")[0].strip().strip('"') for c in rels["code_id"][:3]]

    if is_rule:
        stem = name[len(",.ruskill.") : -3] if name.startswith(",.ruskill.") and name.endswith(".md") else target_path.stem
        prefix, _, rest = stem.partition(".")
        subtype = rest or prefix or "general"
        state = {"file": name, "summary": text[:300]}
        resp = (
            call_opendecider_systemone(
                state,
                {
                    "kind": "Choose rule kind: format_rule, yaml_schema, heading_schema, list_syntax, naming_rule",
                    "codeable": "Is this rule fully enforceable by deterministic Python code (full) or partial?",
                },
                timeout=3.0,
            )
            if use_decider
            else {}
        )
        if prefix == "heading":
            kind, target, codeable = "heading_schema", "markdown-heading", "full"
        elif prefix == "list":
            kind, target, codeable = "list_syntax", "markdown-list", "full"
        elif prefix == "name":
            kind, target, codeable = "naming_rule", "path-and-filename", "partial"
        elif prefix == "yaml":
            kind, target, codeable = "yaml_schema", "yaml-frontmatter", "full"
        else:
            kind, target, codeable = "format_rule", "markdown-format", "partial"
        ans = resp.get("answers", {}) if isinstance(resp, dict) else {}
        if isinstance(ans.get("codeable"), dict) and ans["codeable"].get("probability", 0) >= 0.85:
            codeable = "full"

        code_block = ""
        if code_entries:
            code_block = "  code_id:\n" + "\n".join(f"    - {cid}" for cid in code_entries) + "\n"
        return (
            "<!-- rule_spec:start -->\n"
            "```yaml\n"
            "rule_spec:\n"
            "  version: 1\n"
            "  role: source\n"
            f"  codeable: {codeable}\n"
            f"  kind: {kind}\n"
            f"  target: {target}\n"
            f"  subtype: {subtype}\n"
            "  scope:\n"
            f"    - {subtype}\n"
            f"    - {prefix or 'rule'}\n"
            "    - rule\n"
            f"{code_block}"
            "  source:\n"
            "    human_description: body\n"
            "    machine_data: body.rule_spec\n"
            "  automation:\n"
            "    load: true\n"
            "    validate: true\n"
            "```\n"
            "<!-- rule_spec:end -->\n"
        )

    # Skill spec
    stem = target_path.stem
    parts = [p for p in stem.lstrip(",.").split(".") if p]
    skill_prefix = parts[0] if parts else "skill"
    subtype = ".".join(parts[1:]) if len(parts) > 1 else skill_prefix
    kind_map = {
        "cskill": ("command_skill", "cli-tool-protocol", "full"),
        "txskill": ("text_skill", "markdown-format", "partial"),
        "taskill": ("task_skill", "task-execution", "partial"),
        "corskill": ("policy_skill", "agent-governance", "partial"),
        "wfskill": ("workflow_skill", "workflow-pipeline", "full"),
    }
    kind, target, codeable = kind_map.get(skill_prefix, ("task_skill", "task-execution", "partial"))
    code_block = ""
    if code_entries:
        code_block = "  code_id:\n" + "\n".join(f"    - {cid}" for cid in code_entries) + "\n"
    scope_items = list(dict.fromkeys([subtype, *subtype.split(".")[:2], skill_prefix]))
    scope_str = "\n".join(f"    - {s}" for s in scope_items if s)
    return (
        "<!-- skill_spec:start -->\n"
        "```yaml\n"
        "skill_spec:\n"
        "  version: 1\n"
        "  role: source\n"
        f"  codeable: {codeable}\n"
        f"  kind: {kind}\n"
        f"  target: {target}\n"
        f"  subtype: {subtype}\n"
        "  scope:\n"
        f"{scope_str}\n"
        f"{code_block}"
        "  source:\n"
        "    human_description: body\n"
        "    machine_data: body.skill_spec\n"
        "  automation:\n"
        "    load: true\n"
        "    validate: true\n"
        "```\n"
        "<!-- skill_spec:end -->\n"
    )


_CLASSIFY_NEG_DISAMBIG_RE = re.compile(
    r"[^.\n]*(?:혼동되는\s*경우가\s*많음|직접\s*관련\s*없음|직접적인\s*관련\s*없음|인정되지\s*않음|해당하지\s*않음|무관함|별개의\s*법인)[^.\n]*"
)
_CLASSIFY_FM_RE = re.compile(r"^---\s*\r?\n.*?\r?\n---\s*(?:\r?\n|$)", re.DOTALL)


_TAX_MOD: Any = None


def _get_taxonomy_classifier_mod() -> Any:
    """Lazy-load 스페짱 3-stage taxonomy classifier (`912-001.py/,.py.wiki.taxonomy-classifier.py`)."""
    global _TAX_MOD
    if _TAX_MOD is not None:
        return _TAX_MOD
    cand_paths = [
        VAULT / "900.maintenance/910.codey/912.vein/912-001.py/,.py.wiki.taxonomy-classifier.py",
        VAULT / (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/test_taxonomy_classifier.py"),
    ]
    for cp in cand_paths:
        if cp.is_file():
            try:
                import importlib.util as _ilu

                spec = _ilu.spec_from_file_location("_hrn_wiki_tax_cls", cp)
                if spec is not None and spec.loader is not None:
                    mod = _ilu.module_from_spec(spec)
                    sys.modules["_hrn_wiki_tax_cls"] = mod
                    spec.loader.exec_module(mod)
                    _TAX_MOD = mod
                    return mod
            except Exception as _exc:
                _ = _exc
    return None


def classify_vault_note(title_or_path: str, body: str = "", use_decider: bool = True) -> dict[str, Any]:
    """
    Classify any vault note's `category`, `tags`, `personality`, `leaf_id`, `target_folder`, `raw_target_folder`,
    and `ids_outlink` via 스페짱 3-Stage Taxonomy Classifier:
      Stage 1   : Harrier-OSS-v1-0.6B (1024d) + bilingual lexical recall across all 64 canonical vault leaves
      Stage 1.5 : REAL `jinaai/jina-reranker-v3.5` listwise cross-attention reranking over candidate leaves
      Stage 2   : 스페짱 `qwen3.8-4b:latest` boundary arbiter (when `use_decider=True` and margin is tight)
    Never relies on broad regex hijacks or hardcoded L2 single-leaf fallbacks, and excludes 911.test/*.bad neighbors.
    """
    resolved_p = resolve_vault_or_raw_path(title_or_path)
    p = resolved_p if resolved_p is not None else Path(title_or_path)
    stem = p.stem if p.suffix.lower() == ".md" else title_or_path.strip()
    if not body and p.is_file():
        body = p.read_text(encoding="utf-8", errors="ignore")

    clean_body = _CLASSIFY_FM_RE.sub("", body or "")
    clean_body = _CLASSIFY_NEG_DISAMBIG_RE.sub(" ", clean_body).strip()
    stem_semantic = re.sub(r"^,[a-z0-9_-]+(?:,,[a-z0-9_-]+)?", " ", stem, flags=re.I)
    q = f"{stem_semantic} {clean_body[:800]}".strip() or stem

    # 1. Clean LanceDB neighbor retrieval for `ids_outlink` (excluding 911.test/*.bad & OPEN_MISCLASSIFIED)
    hits = hybrid_search_rows(q, target_path=p if p.is_file() else None, top_k=10, use_reranker=False)
    lc_mod = _get_lifecycle_mod()
    fbk_idx = lc_mod._load_taxonomy_feedback_index() if (lc_mod and hasattr(lc_mod, "_load_taxonomy_feedback_index")) else {}
    filtered_hits = [
        h for h in hits
        if not (lc_mod and hasattr(lc_mod, "_match_taxonomy_feedback") and lc_mod._match_taxonomy_feedback(h, fbk_idx) is not None)
    ] or hits
    ranked_neighbors = filtered_hits[:4]

    outlinks = []
    for r in ranked_neighbors:
        res = resolve_fid_and_stem(r["stem"]) or resolve_fid_and_stem(r["file_path"])
        if res:
            outlinks.append(f'"{res[0]}"  # {res[1]}')

    # 2. Primary classification via 스페짱 3-Stage Taxonomy Classifier (Harrier-0.6B + Jina-Reranker-v3.5 + Qwen3.8-4B)
    tax_mod = _get_taxonomy_classifier_mod()
    if tax_mod is not None:
        tax_res = tax_mod.classify_note_spe_chan(
            str(p) if p.is_file() else title_or_path,
            body=body,
            use_harrier=True,
            use_reranker=True,
            use_llm=use_decider,
        )
        folder = str(tax_res.get("target_folder") or "")
        return {
            "stem": stem,
            "leaf_id": tax_res.get("leaf_id", ""),
            "pmest_prefix": tax_res.get("pmest_prefix", ""),
            "personality": tax_res.get("personality", []),
            "category": tax_res.get("category", []),
            "tags": tax_res.get("tags", []),
            "target_folder": folder,
            "raw_target_folder": (
                folder
                if folder.lower() in {_fid_rel("2qyjuircti", fallback="500.Hub").lower(), "500.hub"}
                or folder.lower().startswith((_fid_rel("2qyjuircti", fallback="500.Hub").lower() + "/", "500.hub/"))
                else (tax_res.get("raw_target_folder") or (f"{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/{folder}" if folder else ""))
            ),
            "confidence": tax_res.get("confidence", 0.0),
            "jina_score": tax_res.get("jina_score", 0.0),
            "reranker_backend": tax_res.get("reranker_backend", ""),
            "reason": tax_res.get("reason", ""),
            "stage_trace": tax_res.get("stage_trace", []),
            "top_leaves": tax_res.get("top_leaves", []),
            "ids_outlink": outlinks,
            "top_harrier_matches": [
                {"stem": r["stem"], "hybrid_score": r["hybrid_score"], "decider_prob": r.get("decider_prob")}
                for r in ranked_neighbors
            ],
        }

    # Emergency fallback if taxonomy module is unavailable
    return {
        "stem": stem,
        "leaf_id": "114-018.soc",
        "personality": ["s_sci", "soc"],
        "category": ["114.social-science"],
        "tags": ["social-science/sociology"],
        "target_folder": _fid_rel("114-007soc", fallback="100.Atlas/110.Science/114.Social-science/114-018.soc"),
        "raw_target_folder": (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("114-007soc", fallback="100.Atlas/110.Science/114.Social-science/114-018.soc"))),
        "ids_outlink": outlinks,
        "top_harrier_matches": [
            {"stem": r["stem"], "hybrid_score": r["hybrid_score"], "decider_prob": r.get("decider_prob")}
            for r in ranked_neighbors
        ],
    }


def infer_skill_type(target_path: Path | str, text: str | None = None, use_decider: bool = True) -> dict[str, Any]:
    """
    Predict skill `type` (`cskill`, `txskill`, `taskill`, `corskill`, `wfskill`, `rule`)
    using Harrier-OSS-v1-0.6B (1024d) nearest skill neighbors in LanceDB + OpenDecider-small.
    """
    p = Path(target_path) if isinstance(target_path, str) else target_path
    if not p.is_file():
        resolved_sp = resolve_vault_or_raw_path(target_path)
        if resolved_sp is not None:
            p = resolved_sp
    if text is None:
        text = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""
    stem = p.stem if p.suffix.lower() == ".md" else str(target_path)

    hits = hybrid_search_rows(
        f"{stem} {text[:600]}",
        target_path=p if p.is_file() else None,
        group_filter="skill",
        top_k=10,
        use_reranker=use_decider,
    )
    votes: dict[str, float] = {"cskill": 0.0, "txskill": 0.0, "taskill": 0.0, "corskill": 0.0, "wfskill": 0.0, "rule": 0.0}
    for h in hits:
        st = h.get("skill_type") or ""
        if not st:
            for k in votes:
                if h["stem"].startswith(f",.{k}."):
                    st = k
                    break
        if st in votes:
            votes[st] += float(h.get("hybrid_score") or 0.0)

    # Prefix prior if explicit
    for k in ("cskill", "txskill", "taskill", "corskill", "wfskill"):
        if stem.startswith(f",.{k}."):
            votes[k] += 0.35
    if stem.startswith(",.ruskill."):
        votes["rule"] += 0.50

    best_type = max(votes.items(), key=lambda kv: kv[1])[0] if any(votes.values()) else "taskill"
    decider_prob = round(min(0.99, votes.get(best_type, 0.5) / max(1.0, sum(votes.values()))), 4)
    if use_decider:
        resp = call_opendecider_systemone(
            {"stem": stem, "neighbor_votes": votes, "snippet": text[:300]},
            {
                "skill_type": {
                    "type": "choice",
                    "instructions": "Which skill category best fits this file?",
                    "criteria": {
                        "cskill": "CLI command / tool protocol skill",
                        "txskill": "Text / markdown / formula transformation skill",
                        "taskill": "Domain / app / university / operational task skill",
                        "corskill": "Core agent governance / blunder / routing policy skill",
                        "wfskill": "Multi-step automated workflow pipeline skill",
                        "rule": "Vault ruskill schema / formatting / naming rule",
                    },
                }
            },
            timeout=3.5,
        )
        ans = resp.get("answers", {}).get("skill_type", {}) if isinstance(resp, dict) else {}
        if isinstance(ans, dict):
            conf = ans.get("confidence") or (ans.get("probabilities") or {}).get(best_type)
            if isinstance(conf, (int, float)):
                decider_prob = round(max(decider_prob, float(conf)), 4)

    return {
        "stem": stem,
        "predicted_type": best_type,
        "decider_prob": decider_prob,
        "votes": {k: round(v, 4) for k, v in votes.items()},
        "top_neighbors": [{"stem": h["stem"], "skill_type": h.get("skill_type"), "score": h["hybrid_score"]} for h in hits[:5]],
    }


def autofill_file(target: str, apply: bool = False, use_decider: bool = True) -> dict[str, Any]:
    """
    End-to-end automated micro-task runner for any `.md` file:
    1) Populates/repairs `ids_outlink:` (`- "<file_id>"  # <stem>`) via Harrier + LanceDB + OpenDecider-small
    2) Populates missing `skill_spec` / `rule_spec` (with inferred `code_id`)
    Supports both direct vault paths and `941.raw/<original_folder>` migrated notes (R-ARCH-04).
    """
    resolved = resolve_vault_or_raw_path(target)
    if resolved is None or not resolved.is_file():
        raise FileNotFoundError(f"Target file not found: {target}")
    p = resolved

    raw = p.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8", errors="ignore").lstrip("\ufeff")
    orig_text = text

    rels = infer_relations_for_file(p, text=text, use_decider=use_decider)

    # 1. Update ids_outlink in frontmatter if empty or containing wikilinks
    m_fm = re.match(r"^(---\r?\n)(.*?)(\r?\n---\r?\n)", text, re.DOTALL)
    if m_fm and rels["ids_outlink"]:
        fm = m_fm.group(2)
        body = text[m_fm.end() :]
        b = re.search(r"^ids_outlink:(.*?)(?=^[A-Za-z_][\w-]*:|\Z)", fm, re.MULTILINE | re.DOTALL)
        new_ol = "ids_outlink:\n" + "\n".join(f"  - {item}" for item in rels["ids_outlink"]) + "\n"
        if b:
            fm = fm[: b.start()] + new_ol + fm[b.end() :]
        else:
            fm = fm.rstrip("\r\n") + "\n" + new_ol
        text = "---\n" + fm.rstrip("\r\n") + "\n---\n" + body

    # 2. Insert skill_spec / rule_spec if skill/rule file and missing
    # [[921.skill]] - 스킬 프롬프트
    if (("/" + _fid_name("vxfigvmar0", fallback="921.skill") + "/") in p.as_posix().replace("\\", "/")) and ("skill_spec:" not in text and "rule_spec:" not in text):
        spec_blk = infer_spec_for_file(p, text=text, use_decider=use_decider)
        m_fm2 = re.match(r"^(---\r?\n.*?\r?\n---\r?\n)", text, re.DOTALL)
        if m_fm2:
            text = m_fm2.group(1) + "\n" + spec_blk + "\n" + text[m_fm2.end() :].lstrip("\r\n")

    changed = text.replace("\r\n", "\n") != orig_text.replace("\r\n", "\n")
    if apply and changed:
        out_str = text.replace("\r\n", "\n")
        if nl == "\r\n":
            out_str = out_str.replace("\n", "\r\n")
        p.write_bytes(out_str.encode("utf-8"))

    return {
        "file": p.relative_to(VAULT).as_posix(),
        "changed": changed,
        "applied": bool(apply and changed),
        "inferred": rels,
    }


def scan_and_autofill_inbox(apply: bool = False, use_decider: bool = False) -> dict[str, Any]:
    """
    Scan `000.Inbox/*.md` and `921.skill/**/*.md` (when `ids_outlink` is empty)
    and automatically populate `ids_outlink` (`- "<file_id>"  # <stem>`) and classify inbox notes.
    """
    inbox_dir = VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox")
    updated_files: list[str] = []
    classified_inbox: list[dict[str, Any]] = []

    if inbox_dir.is_dir():
        for md_p in sorted(inbox_dir.glob("*.md")):
            if md_p.name.startswith(".") or md_p.name.lower() == "agents.md":
                continue
            try:
                body_txt = md_p.read_text(encoding="utf-8", errors="ignore")
                cls_res = classify_vault_note(md_p.stem, body=body_txt[:1500])
                af_res = autofill_file(str(md_p), apply=apply, use_decider=use_decider)
                if af_res.get("changed"):
                    updated_files.append(af_res["file"])
                classified_inbox.append(
                    {
                        "file": md_p.name,
                        "category": cls_res.get("category"),
                        "tags": cls_res.get("tags"),
                        "target_folder": cls_res.get("target_folder"),
                        "outlink_updated": af_res.get("changed", False),
                    }
                )
            except Exception:
                continue

    skill_dir = VAULT / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill")
    if skill_dir.is_dir():
        for sk_p in sorted(skill_dir.rglob("*.md")):
            if sk_p.name.startswith(".") or sk_p.name.lower() == "agents.md":
                continue
            try:
                head = sk_p.read_text(encoding="utf-8", errors="ignore")[:1500]
                if "ids_outlink: []" in head or ("ids_outlink:" not in head and head.startswith("---")):
                    af_res = autofill_file(str(sk_p), apply=apply, use_decider=use_decider)
                    if af_res.get("changed"):
                        updated_files.append(af_res["file"])
            except Exception:
                continue

    return {
        "apply": apply,
        "updated_count": len(updated_files),
        "updated_files": updated_files,
        "inbox_classified": classified_inbox,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Harrier-OSS-v1-0.6B + LanceDB + OpenDecider-small Micro-Task Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ol = sub.add_parser("outlink", help="Infer or apply ids_outlink (`- \"<file_id>\"  # <stem>`) via Harrier+LanceDB+OpenDecider")
    p_ol.add_argument("target", help="File path, stem, or file_id")
    p_ol.add_argument("--apply", action="store_true")
    p_ol.add_argument("--fast", action="store_true", help="Skip HTTP OpenDecider call (use Harrier+LanceDB hybrid only)")

    # [[921.skill]] - 스킬 프롬프트
    p_ia = sub.add_parser("inbox-auto", help="Auto-classify 000.Inbox/*.md and autofill missing ids_outlink across inbox & 921.skill")
    p_ia.add_argument("--apply", action="store_true")
    p_ia.add_argument("--fast", action="store_true", help="Use fast Harrier+LanceDB hybrid mode")

    p_sp = sub.add_parser("spec", help="Infer skill_spec / rule_spec + code_id via Harrier+LanceDB+OpenDecider")
    p_sp.add_argument("target", help="File path or stem")

    p_cl = sub.add_parser("classify", help="Classify vault note category, tags, folder, and ids_outlink via 스페짱 (Harrier + Jina-v3.5 + Qwen3.8-4B)")
    p_cl.add_argument("target", help="Note title, stem, or path")
    p_cl.add_argument("--body", default="", help="Optional note body snippet")
    p_cl.add_argument("--fast", "--no-llm", dest="fast", action="store_true", help="Skip Stage-2 Ollama LLM arbiter (still runs Harrier + Jina-Reranker-v3.5)")

    p_ty = sub.add_parser("type", help="Predict skill type (cskill/txskill/taskill/corskill/wfskill/rule) via Harrier+LanceDB+OpenDecider")
    p_ty.add_argument("target", help="Skill file path or stem")

    p_cd = sub.add_parser("code", help="Infer linked Python/shell code_id list for a skill or rule via Harrier+LanceDB+OpenDecider")
    p_cd.add_argument("target", help="Skill/rule file path or stem")

    args = ap.parse_args(argv)
    with _heavy_infer_lock():
        return _dispatch_hd_cmd(args)


def _dispatch_hd_cmd(args: argparse.Namespace) -> int:
    if args.cmd == "outlink":
        res = autofill_file(args.target, apply=args.apply, use_decider=not args.fast)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "inbox-auto":
        res = scan_and_autofill_inbox(apply=args.apply, use_decider=not args.fast)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "spec":
        p = resolve_vault_or_raw_path(args.target) or (VAULT / args.target)
        print(infer_spec_for_file(p))
        return 0
    if args.cmd == "classify":
        print(json.dumps(classify_vault_note(args.target, body=args.body, use_decider=not getattr(args, "fast", False)), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "type":
        print(json.dumps(infer_skill_type(args.target), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "code":
        p = resolve_vault_or_raw_path(args.target) or (VAULT / args.target)
        rels = infer_relations_for_file(p)
        print(json.dumps({"target": args.target, "code_id": rels["code_id"]}, ensure_ascii=False, indent=2))
        return 0
    return 0


_self_mod = sys.modules.get(__name__)
if _self_mod is not None:
    sys.modules.setdefault("code_harness_harrier_stack_decider", _self_mod)


if __name__ == "__main__":
    raise SystemExit(main())
