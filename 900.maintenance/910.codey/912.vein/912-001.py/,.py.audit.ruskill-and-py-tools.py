#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "py7967c820"
,.py.audit.ruskill-and-py-tools.py — 모든 옵시 ruskill 규칙(표면 볼트 + 941.raw + 942.wiki + 920.prompt) 및 py 도구 적극 사용화 유무 점검 도구.

역할:
  1. 921-800.ruskill SSOT 규칙 준수 여부 점검 (PMEST v2 파일명 규격, .note.md 기본 역할, YAML frontmatter 및 tags/category/type 무결성)
  2. 2026-11-09 이관 정본인 940.llm-wiki/941.raw/** 및 942.wiki/**, 920.prompt/** 전수 스캔 포함
  3. 대학(university) 파일의 과학 계열 태그(natural/formal/applied/social-science) 전면 금지 및 university 태그 준수 검사
  4. 실천성 arts(vocal, fashion, game guide/data)의 hobby/ 태그 및 153.Living 카테고리 준수 검사, bare 150.Practice 차단 검사
  5. 915.code-harness/,.code-harness.yaml.py 등 정식 Python 프레임 생성 도구 적극 사용 여부 점검
  6. file_id 및 리스트 아이템 큰따옴표("...") 규격, 빈 키 금지, 중복 file_id 전수 검사
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: validation, query
# - resource: vault-md, ast-code
# - binding: obsidian, pytest
# - effect: effect/fs-read
# - contract: cli-argparse, json-report, exit-012, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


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
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if _is_vault_root(p):
            return p
    return Path(__file__).resolve().parents[4]


VAULT = find_vault_root()


def _load_vault_accel() -> Any | None:
    if os.environ.get("VAULT_NO_RUST", "").strip() == "1":
        return None
    rt = VAULT / "900.maintenance" / "910.codey" / "914.data" / "_runtime" / "vault-rs"
    if not (rt / "vault_accel.pyd").is_file():
        return None
    rt_s = str(rt)
    if rt_s not in sys.path:
        sys.path.insert(0, rt_s)
    try:
        import vault_accel  # type: ignore[import-not-found]
        return vault_accel
    except Exception:
        return None

EXCLUDE_DIRS = {
    ".git", ".obsidian", ".trash", ".checkpoints", ".smart-env", "node_modules",
    "__pycache__", "webchat-promoted-archive", "914.data",
    "s42-4-fixture", "_superseded", "obsidian-llm-wiki-architecture", "obsidian-llm-wiki-os",
}

SCIENCE_PREFIXES = ("natural-science/", "formal-science/", "applied-science/", "social-science/")

REAL_TURN_HEADER_RE = re.compile(
    r"(?m)^#{2,5}\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:user|assistant|human|chatgpt|claude|gemini|grok)"
    r"(?:\s*[·:|—-]|\s+\d{4}-\d{2}-\d{2}|\s*$)",
    re.I,
)
WEBCHAT_DUMP_RE = re.compile(
    r"상세\s*대화\s*기록|GUARDIAN\s*무손실\s*보존|대화\s*개요\s*및\s*출처\s*안내|대화\s*원문\s*보강",
    re.I,
)
FOOTNOTE_SYNTAX_RE = re.compile(r"\[\^\d+\]")


def _strip_fenced_code(body: str) -> str:
    out: list[str] = []
    fence: str | None = None
    for ln in body.splitlines():
        s = ln.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            mark = s[:3]
            if fence is None:
                fence = mark
            elif mark == fence:
                fence = None
            continue
        if fence is None:
            out.append(ln)
    return "\n".join(out)


def _load_yaml_ssot() -> Any:
    if "hrn_yaml_ssot_audit" in sys.modules:
        return sys.modules["hrn_yaml_ssot_audit"]
    yp = VAULT / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.yaml.py"
    if not yp.is_file():
        yp = find_vault_root() / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.yaml.py"
    spec = importlib.util.spec_from_file_location("hrn_yaml_ssot_audit", yp)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _strip_inline_comment(value: str) -> str:
    in_dq = False
    esc = False
    for idx, ch in enumerate(value):
        if esc:
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            in_dq = not in_dq
        elif ch == "#" and not in_dq:
            return value[:idx].strip()
    return value.strip()


def _yaml_tag_label(line: str) -> str:
    text = line.strip()
    if text.startswith("-"):
        text = _strip_inline_comment(text[1:].strip())
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    return text


def _is_double_quoted(raw_value: str) -> bool:
    value = _strip_inline_comment(raw_value)
    if len(value) < 2 or value[0] != '"' or value[-1] != '"':
        return False
    inner = value[1:-1]
    escaped = inner.replace('\\"', "")
    return '"' not in escaped and not inner.endswith("\\")


def _extract_fm_values(fm: str, key: str) -> list[str]:
    out: list[str] = []
    lines = fm.splitlines()
    idx = 0
    while idx < len(lines):
        s = lines[idx].strip()
        m = re.match(rf"^{re.escape(key)}\s*:\s*(.*)$", s)
        if not m:
            idx += 1
            continue
        val = _strip_inline_comment(m.group(1).strip())
        if not val:
            j = idx + 1
            while j < len(lines):
                sj = lines[j].strip()
                if not sj or sj.startswith("#"):
                    j += 1
                    continue
                if sj.startswith("-"):
                    iv = _strip_inline_comment(sj[1:].strip()).strip("\"'")
                    if iv:
                        out.append(iv)
                    j += 1
                else:
                    break
            idx = j
            continue
        if val.startswith("[") and val.endswith("]"):
            for part in val[1:-1].split(","):
                pv = part.strip().strip("\"'")
                if pv:
                    out.append(pv)
        else:
            sv = val.strip("\"'")
            if sv:
                out.append(sv)
        idx += 1
    return out


def yaml_frontmatter_issues(fm: str) -> list[str]:
    """Quote rule, empty keys, and spaced-repetition."""
    issues: list[str] = []
    rows = []
    for line in fm.splitlines():
        row = line.strip()
        if not row or row.startswith("#"):
            continue
        rows.append(row)
    i = 0
    while i < len(rows):
        line = rows[i]
        matched = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not matched:
            if line.startswith("-") and not _is_double_quoted(line[1:].strip()):
                issues.append(f"list item not in double quotes: {line}")
            i += 1
            continue
        key, raw_val = matched.group(1), matched.group(2).strip()
        val = _strip_inline_comment(raw_val)
        if key == "form":
            issues.append("deprecated YAML key 'form' (use 'type')")
        elif key == "info":
            issues.append("deprecated YAML key 'info' (use 'type')")
        if val == "":
            j = i + 1
            items = []
            while j < len(rows) and rows[j].startswith("-"):
                items.append(rows[j])
                j += 1
            if items:
                for item in items:
                    if not _is_double_quoted(item[1:].strip()):
                        issues.append(f"list item not in double quotes: {item}")
                if key == "spaced-repetition":
                    issues.append("deprecated key 'spaced-repetition' still has a value")
                i = j
                continue
            issues.append(f"empty YAML key '{key}'")
            i += 1
            continue
        if val in {"[]", "[ ]", '""', "''"}:
            if key in ("type", "category", "target", "space", "personality", "matter", "energy", "method", "form") and val.replace(" ", "") == "[]":
                issues.append(f"prohibited empty list key '{key}: []' (omit key when empty)")
            else:
                issues.append(f"empty YAML key '{key}'")
        elif key == "file_id" and not _is_double_quoted(val):
            issues.append("file_id not in double quotes")
        if key == "spaced-repetition" and val not in {"[]", "[ ]", '""', "''"}:
            issues.append("deprecated key 'spaced-repetition' still has a value")
        i += 1
    return issues



CANONICAL_BASE_ORDER_STD = ["file.name", "aliases", "tags", "type", "created_date", "modified_date"]
CANONICAL_BASE_SIZE_STD = {
    "file.name": 300,
    "note.aliases": 145,
    "note.tags": 228,
    "note.type": 84,
    "note.created_date": 134,
    "note.modified_date": 127,
}
CANONICAL_BASE_ORDER_SURF = [
    "file.name",
    "personality",
    "target",
    "space",
    "matter",
    "energy",
    "method",
    "type",
    "modified_date",
    "created_date",
]
CANONICAL_BASE_SIZE_SURF = {
    "file.name": 340,
    "note.personality": 130,
    "note.target": 135,
    "note.space": 110,
    "note.matter": 210,
    "note.energy": 115,
    "note.method": 105,
    "note.type": 80,
    "note.modified_date": 134,
    "note.created_date": 127,
}
# [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
SURFACE_LEAK_GUARD_ROOTS = (
    "000.Inbox/",
    "100.Atlas/",
    "200.Docket/",
    "300.Field/",
    "400.Archive/",
    "000.inbox/",
    "100.vault/",
    "200.plan/",
    "300.areas/",
    "400.resource/",
)
_SURFACE_LEAK_GUARD_ROOTS_LOW = tuple(r.lower() for r in SURFACE_LEAK_GUARD_ROOTS)


RAW_EXEMPT_PREFIXES: tuple[str, ...] = (
    "200.docket/220.work/221.mats",
    "200.docket/220.work/222.drafts",
    "200.docket/220.work/223.deliverables",
    "400.archive/410.library/411.crawls",
    "400.archive/480.publish/482.github",
    "500.hub",
    # Legacy v2 aliases
    "200.plan/220.tasks/221.workpaper",
    "400.resource/480.outbox",
)


def _is_surface_leak_exempt(rel_path: str) -> bool:
    rel_low = rel_path.replace("\\", "/").strip("/").lower()
    for pfx in RAW_EXEMPT_PREFIXES:
        if rel_low == pfx or rel_low.startswith(pfx + "/"):
            return True
    if rel_low.startswith(("200.docket/", "200.plan/")):
        parts = rel_low.split("/")
        if any(seg in parts for seg in ("221.mats", "222.drafts", "223.deliverables", "221.workpaper")):
            return True
    # [[480.Publish]] - 최종 제출 정본
    if rel_low.startswith(("400.archive/480.publish/", "400.resource/480.outbox/")):
        return True
    return False


def _canonical_outbox_norm(rel_p: str) -> str:
    raw_pfx = "900.maintenance/940.llm-wiki/941.raw/"
    norm = rel_p[len(raw_pfx):] if rel_p.startswith(raw_pfx) else rel_p
    legacy_pfx = "800." + "outbox/"
    if norm.lower().startswith(legacy_pfx):
        norm = "400.Archive/480.Publish/" + norm[len(legacy_pfx):]
    norm = norm.replace("/801." + "deliverables/", "/481.Deliverables/")
    norm = re.sub(r"/80" + r"1-(\d{3}\.)", r"/481-\1", norm)
    return norm


def audit_base_files() -> tuple[int, list[dict[str, Any]]]:
    """Validate 6-column .base layout and ban retired - info / - form columns across surface & 912-009-001.bases."""
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "audit_base_files_fast"):
        rep = accel.audit_base_files_fast(str(VAULT))
        return int(rep.get("checked", 0)), list(rep.get("violations") or [])
    checked = 0
    violations: list[dict[str, Any]] = []
    base_candidates: list[tuple[Path, str, bool]] = []

    seen_sr_low: set[str] = set()
    for sr in (
        "000.Inbox", "100.Atlas", "200.Docket", "300.Field", "400.Archive",
        "000.inbox", "100.vault", "200.plan", "300.areas", "400.resource",
    ):
        if sr.lower() in seen_sr_low:
            continue
        sp = VAULT / sr
        if not sp.is_dir():
            continue
        seen_sr_low.add(sr.lower())
        for root, dirs, files in os.walk(sp):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in sorted(files):
                if fn.endswith(".base"):
                    fp = Path(root) / fn
                    base_candidates.append((fp, fp.relative_to(VAULT).as_posix(), False))

    # [[910.codey]] - 코드 인프라
    prop_bases_dir = VAULT / "900.maintenance/910.codey/912.vein/912-009.base/912-009-001.bases"
    if prop_bases_dir.is_dir():
        for fp in sorted(prop_bases_dir.glob("*.base")):
            if fp.is_file():
                base_candidates.append((fp, fp.relative_to(VAULT).as_posix(), True))

    for fp, rel_p, is_prop_base in base_candidates:
        checked += 1
        b_issues: list[str] = []
        try:
            raw_txt = fp.read_text(encoding="utf-8")
            parsed = yaml.safe_load(raw_txt)
        except Exception as exc:
            violations.append({"path": rel_p, "issues": [f"invalid .base YAML: {exc}"]})
            continue
        if not isinstance(parsed, dict) or not isinstance(parsed.get("views"), list):
            violations.append({"path": rel_p, "issues": ["missing 'views' list in .base file"]})
            continue

        enforce_6col = is_prop_base or fp.name.startswith(",.base.")
        for idx, vw in enumerate(parsed["views"]):
            if not isinstance(vw, dict):
                continue
            vname = vw.get("name", f"view#{idx}")
            order = vw.get("order") or []
            col_size = vw.get("columnSize") or {}
            if isinstance(order, list):
                for bad_col in ("info", "form", "category", "filmo", "note.info", "note.form", "note.category", "note.filmo"):
                    if bad_col in order:
                        b_issues.append(f"retired column '{bad_col}' in view '{vname}' order")
            if isinstance(col_size, dict):
                for bad_ck in ("info", "form", "category", "filmo", "note.info", "note.form", "note.category", "note.filmo"):
                    if bad_ck in col_size:
                        b_issues.append(f"retired column '{bad_ck}' in view '{vname}' columnSize")
            if enforce_6col and vw.get("type") == "table":
                if is_prop_base:
                    valid_pair = (order == CANONICAL_BASE_ORDER_STD and col_size == CANONICAL_BASE_SIZE_STD)
                else:
                    valid_pair = (
                        (order == CANONICAL_BASE_ORDER_STD and col_size == CANONICAL_BASE_SIZE_STD)
                        or (order == CANONICAL_BASE_ORDER_SURF and col_size == CANONICAL_BASE_SIZE_SURF)
                    )
                if not valid_pair:
                    b_issues.append(
                        f"non-canonical PMEST v2 table layout in view '{vname}'"
                    )
        if b_issues:
            violations.append({"path": rel_p, "issues": b_issues})
    return checked, violations


def audit_ruskill_compliance(limit: int = 50) -> dict[str, Any]:
    """Check active surface vault, 941.raw, 942.wiki, and 920.prompt notes for ruskill compliance."""
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "audit_ruskill_compliance_complete"):
        rep = accel.audit_ruskill_compliance_complete(str(VAULT), int(limit))
        return {
            "total_checked": int(rep["total_checked"]),
            "raw_files_scanned": int(rep["raw_files_scanned"]),
            "wiki_files_scanned": int(rep["wiki_files_scanned"]),
            "wiki_violation_count": int(rep["wiki_violation_count"]),
            "base_files_checked": int(rep["base_files_checked"]),
            "base_violation_count": int(rep["base_violation_count"]),
            "surface_leak_count": int(rep["surface_leak_count"]),
            "legacy_raw_webchat_body_notes_count": int(rep["legacy_raw_webchat_body_notes_count"]),
            "total_violation_count": int(rep["total_violation_count"]),
            "violations_count": int(rep["violations_count"]),
            "violations": [
                {"path": str(v["path"]), "issues": list(v["issues"])}
                for v in (rep.get("violations") or [])
            ],
        }
    yssot = _load_yaml_ssot()
    if accel is not None and hasattr(accel, "scan_ruskill_compliance_zones"):
        rs = accel.scan_ruskill_compliance_zones(str(VAULT))
        total_checked = int(rs.get("total_checked_md", 0))
        raw_files_scanned = int(rs.get("raw_files_scanned", 0))
        wiki_files_scanned = int(rs.get("wiki_files_scanned", 0))
        wiki_violation_count = 0
        legacy_raw_webchat_body_count = 0
        surface_leak_count = 0
        all_violations: list[dict[str, Any]] = []
        fid_first_seen: dict[str, str] = {}

        for ent in rs.get("entries", []):
            rel_path = ent["rel_path"]
            logical_rel = ent["logical_rel"]
            f = ent["file_name"]
            stem = ent["stem"]
            zone = ent["zone"]
            is_folder_note = bool(ent["is_folder_note"])
            is_struct_note = bool(ent["is_struct_note"])
            is_knowledge = bool(ent["is_knowledge"])
            is_uni = bool(ent["is_uni"])

            if is_folder_note or is_struct_note:
                if not ent["read_ok"]:
                    continue
                struct_issues: list[str] = []
                if not ent["has_frontmatter"]:
                    struct_issues.append("missing YAML frontmatter")
                elif ent["malformed_frontmatter"]:
                    struct_issues.append("malformed YAML frontmatter delimiter")
                else:
                    struct_issues.extend(ent["yaml_issues"])
                    if zone == "surface" and ent["categories"]:
                        struct_issues.append("deprecated YAML key 'category' on structural note (use 'personality')")
                    for sp_val in ent["personalities"]:
                        if not yssot.is_valid_personality_value(sp_val):
                            struct_issues.append(f"invalid personality '{sp_val}'")
                    s_types = ent["types"]
                    if not s_types:
                        struct_issues.append("missing 'type' in structural note frontmatter")
                    for st_val in s_types:
                        if not yssot.is_valid_type_value(st_val):
                            struct_issues.append(f"invalid or banned type '{st_val}'")
                    if is_folder_note and s_types and "folder" not in [t.lower() for t in s_types]:
                        struct_issues.append(f"folder note must use type 'folder' (got {s_types})")
                    if f.startswith(",.map.") and s_types and "moc" not in [t.lower() for t in s_types]:
                        struct_issues.append(f",.map.* note must use type 'moc' (got {s_types})")
                if struct_issues:
                    if zone == "wiki":
                        wiki_violation_count += 1
                    all_violations.append({"path": rel_path, "issues": struct_issues})
                continue

            file_issues: list[str] = []
            if ent["has_surface_leak"]:
                surface_leak_count += 1
                file_issues.append("visible surface .md leak (must reside in 940.llm-wiki/941.raw/)")

            if is_knowledge and f.startswith(",") and not f.startswith((",.", ",routine", ",tasknote", ",task", ",unbox")):
                if any(delim in f for delim in (";;;;", ";;;", ";;", ",,,", ";,")):
                    file_issues.append(f"legacy multi-char delimiter in filename '{f}'")
                else:
                    try:
                        parsed = yssot.parse_vault_filename(stem)
                        if not parsed.get("is_pmest_v2"):
                            file_issues.append(f"filename '{f}' is not PMEST v2 compliant")
                    except ValueError as exc:
                        file_issues.append(f"invalid PMEST v2 filename: {exc}")
                if "." in stem:
                    real_info = stem.rsplit(".", 1)[1].lower()
                    if not yssot.is_valid_type_value(real_info):
                        file_issues.append(f"unrecognized or banned type suffix '{real_info}'")

            if not ent["read_ok"]:
                continue

            if not ent["has_frontmatter"]:
                file_issues.append("missing YAML frontmatter")
            elif ent["malformed_frontmatter"]:
                file_issues.append("malformed YAML frontmatter delimiter")
            else:
                fids = ent["file_ids"]
                if not fids and zone == "raw" and logical_rel.lower().startswith(
                    ("400.archive/", "400.archive/480.publish/", "400.resource/", "400.resource/480.outbox/")
                ):
                    fids = ent["raw_source_ids"]
                if not fids:
                    file_issues.append("missing file_id in frontmatter")
                else:
                    fid = fids[0]
                    prev_rel = fid_first_seen.get(fid)
                    if prev_rel is None:
                        fid_first_seen[fid] = rel_path
                    else:
                        norm_a = _canonical_outbox_norm(rel_path)
                        norm_b = _canonical_outbox_norm(prev_rel)
                        na_low, nb_low = norm_a.lower(), norm_b.lower()
                        is_outbox_ext_mirror = (
                            na_low.startswith(("400.archive/480.publish/481.deliverables/", "400.resource/480.outbox/481.deliverables/"))
                            and nb_low.startswith(("400.archive/480.publish/481.deliverables/", "400.resource/480.outbox/481.deliverables/"))
                            and Path(norm_a).name == Path(norm_b).name
                        )
                        is_workpaper_deliverable_mirror = (
                            na_low.startswith(("200.docket/220.work/222.drafts/", "400.archive/480.publish/", "200.plan/220.tasks/221.workpaper/", "400.resource/480.outbox/"))
                            and nb_low.startswith(("200.docket/220.work/222.drafts/", "400.archive/480.publish/", "200.plan/220.tasks/221.workpaper/", "400.resource/480.outbox/"))
                            and Path(norm_a).name == Path(norm_b).name
                        )
                        is_mirror_pair = (norm_a == norm_b) or is_outbox_ext_mirror or is_workpaper_deliverable_mirror
                        if not is_mirror_pair:
                            file_issues.append(f"duplicate file_id '{fid}' (already on {prev_rel})")

                if zone in ("wiki", "prompt") or is_knowledge:
                    file_issues.extend(ent["yaml_issues"])
                else:
                    for extra_iss in ent["yaml_issues"]:
                        if "deprecated YAML key" in extra_iss or "prohibited empty list key 'type: []'" in extra_iss:
                            file_issues.append(extra_iss)

                if is_knowledge and ent["categories"]:
                    file_issues.append("deprecated YAML key 'category' on content note (use 'personality')")
                for c_val in ent["categories"]:
                    if not yssot.is_valid_category_value(c_val):
                        file_issues.append(f"invalid category '{c_val}'")
                for p_val in ent["personalities"]:
                    if not yssot.is_valid_personality_value(p_val):
                        base_course = re.sub(r"-w\d+(?:-\d+)?$", "", p_val)
                        if not ("410.documents/" in logical_rel and yssot.is_valid_personality_value(base_course)):
                            file_issues.append(f"invalid personality '{p_val}'")

                t_vals = ent["types"]
                for t_val in t_vals:
                    if not yssot.is_valid_type_value(t_val):
                        file_issues.append(f"invalid or banned type '{t_val}'")
                if is_knowledge and len(t_vals) > 1:
                    file_issues.append(
                        f"prohibited multiple type values on content note (must be 1:1 with suffix, got {t_vals})"
                    )
                if is_knowledge and f.startswith(",") and not f.startswith((",.", ",routine", ",tasknote", ",task", ",unbox")) and len(t_vals) == 1:
                    if "." in stem:
                        suf_info = stem.rsplit(".", 1)[1].lower()
                        if t_vals[0].lower() != suf_info:
                            file_issues.append(f"type '{t_vals[0]}' does not match filename suffix '.{suf_info}.md'")

                if zone != "prompt":
                    for tg_val in ent["tags"]:
                        tg_low = tg_val.lower()
                        if tg_low == "filmo" or tg_low.startswith("filmo/"):
                            file_issues.append(f"retired filmo tag '{tg_val}'")
                            break

                if ent["has_webchat_promoted_tag"]:
                    file_issues.append("polluted tag: webchat/promoted")

                if is_uni:
                    if ent["has_science_tag_in_uni"]:
                        file_issues.append(f"forbidden science tag in uni note: {ent['has_science_tag_in_uni']}")
                    if is_knowledge and ent["categories"]:
                        file_issues.append("forbidden category key in university note (university notes omit category)")
                    for up_val in ent["personalities"]:
                        up_low = up_val.strip().lower()
                        if up_low in ("natural-science", "formal-science", "applied-science", "social-science"):
                            file_issues.append(f"forbidden academic science personality '{up_val}' in university note")
                    if ent["missing_uni_parent_tag"]:
                        file_issues.append("missing parent tag 'university' in university note")

                _lrel_low = logical_rel.lower()
                is_occ = _lrel_low.startswith("100.atlas/150.practice/")
                if is_occ:
                    occ_sub = _lrel_low[len("100.atlas/150.practice/"):]
                    if "/" not in occ_sub:
                        file_issues.append("prohibited root placement in 150.Practice")
                    if f.startswith((",skill,", ",occupation;")):
                        file_issues.append("prohibited legacy prefix ',skill,' or ',occupation;' in 150.Practice")
                elif is_knowledge and f.startswith((",skill,", ",occupation;")):
                    if zone == "surface":
                        file_issues.append("prohibited legacy prefix ',skill,' or ',occupation;' in knowledge note")
                    else:
                        legacy_raw_webchat_body_count += 1

                if is_knowledge:
                    if ent["has_unbox_key"]:
                        file_issues.append("deprecated YAML key 'unbox'")
                    for wk in ent["has_polluted_webchat_keys"]:
                        file_issues.append(f"polluted webchat YAML key '{wk}'")
                    if ent["has_webchat_dump_body"]:
                        file_issues.append("unconverted raw webchat/chatbot dialog dump or turn header in body")

                for leg_tag in ent["has_legacy_occ_skill_tag"]:
                    file_issues.append(f"prohibited legacy tag '{leg_tag}' in 150.Practice")

                if ent["has_prohibited_heading_100_300"]:
                    file_issues.append("prohibited H1/H2/H6 heading in 100.Atlas/300.Field body")
                if ent["has_footnote_syntax_100_300"]:
                    file_issues.append("prohibited footnote syntax [^N] in 100.Atlas/300.Field body")
                if ent["has_arts_vocal_tag"]:
                    file_issues.append("residual arts/vocal tag in vocal practice note (must be hobby/vocal)")
                if ent["has_arts_fashion_tag"]:
                    file_issues.append("residual arts/fashion tag in fashion practice note (must be hobby/fashion)")
                if ent["has_hobby_game_tag"]:
                    file_issues.append("residual hobby/game tag in game note (must be arts/game)")

            if file_issues:
                if zone == "wiki":
                    wiki_violation_count += 1
                all_violations.append({"path": rel_path, "issues": file_issues})

        base_checked, base_violations = audit_base_files()
        total_checked += base_checked
        all_violations.extend(base_violations)
        shown = all_violations[:limit] if limit > 0 else all_violations
        return {
            "total_checked": total_checked,
            "raw_files_scanned": raw_files_scanned,
            "wiki_files_scanned": wiki_files_scanned,
            "wiki_violation_count": wiki_violation_count,
            "base_files_checked": base_checked,
            "base_violation_count": len(base_violations),
            "surface_leak_count": surface_leak_count,
            "legacy_raw_webchat_body_notes_count": legacy_raw_webchat_body_count,
            "total_violation_count": len(all_violations),
            "violations_count": len(shown),
            "violations": shown,
        }

    total_checked = 0
    raw_files_scanned = 0
    wiki_files_scanned = 0
    wiki_violation_count = 0
    legacy_raw_webchat_body_count = 0
    surface_leak_count = 0
    all_violations: list[dict[str, Any]] = []

    knowledge_roots = ("000.inbox", "100.atlas", "300.field", "100.vault", "300.areas")
    surface_roots = (
        "000.Inbox", "100.Atlas", "200.Docket", "300.Field", "400.Archive",
        "000.inbox", "100.vault", "200.plan", "300.areas", "400.resource",
    )
    raw_root = VAULT / "900.maintenance" / "940.llm-wiki" / "941.raw"
    wiki_root = VAULT / "900.maintenance" / "940.llm-wiki" / "942.wiki"
    prompt_root = VAULT / "900.maintenance" / "920.prompt"

    candidates: list[tuple[Path, str, str, str]] = []
    seen_surface_low: set[str] = set()
    for sr in surface_roots:
        if sr.lower() in seen_surface_low:
            continue
        sp = VAULT / sr
        if not sp.is_dir():
            continue
        seen_surface_low.add(sr.lower())
        for root, dirs, files in os.walk(sp):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in sorted(files):
                if not fn.endswith(".md"):
                    continue
                fp = Path(root) / fn
                if fp.is_file():
                    rel = fp.relative_to(VAULT).as_posix()
                    candidates.append((fp, rel, rel, "surface"))

    if raw_root.is_dir():
        for root, dirs, files in os.walk(raw_root):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in sorted(files):
                if not fn.endswith(".md"):
                    continue
                fp = Path(root) / fn
                if not fp.is_file():
                    continue
                rel = fp.relative_to(VAULT).as_posix()
                logical_rel = fp.relative_to(raw_root).as_posix() if fp.parent != raw_root else rel
                candidates.append((fp, rel, logical_rel, "raw"))

    if wiki_root.is_dir():
        for root, dirs, files in os.walk(wiki_root):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in sorted(files):
                if not fn.endswith(".md"):
                    continue
                fp = Path(root) / fn
                if fp.is_file():
                    rel = fp.relative_to(VAULT).as_posix()
                    candidates.append((fp, rel, rel, "wiki"))

    if prompt_root.is_dir():
        for root, dirs, files in os.walk(prompt_root):
            dirs[:] = [
                d for d in dirs
                if d not in EXCLUDE_DIRS and d not in {"921-900.log", "921-900.logs"} and not d.startswith(".")
            ]
            # [[921-900.logs]] - 스킬 변경 로그
            if Path(root).name in {"921-900.log", "921-900.logs"}:
                continue
            for fn in sorted(files):
                if not fn.endswith(".md"):
                    continue
                fp = Path(root) / fn
                if fp.is_file():
                    rel = fp.relative_to(VAULT).as_posix()
                    candidates.append((fp, rel, rel, "prompt"))

    seen_files: set[str] = set()
    fid_first_seen: dict[str, str] = {}

    for file_path, rel_path, logical_rel, zone in candidates:
        if rel_path in seen_files:
            continue
        seen_files.add(rel_path)

        f = file_path.name
        parent_name = file_path.parent.name
        is_folder_note = (
            (f == f"{parent_name}.md")
            or (parent_name.lower() in ("480.publish", "480.outbox") and f.lower() in ("480.publish.md", "480.outbox.md"))
        )
        is_plain_meta = (
            f in ("VAULT.md", "space.md", "AGENTS.md", "README.md")
            or f.startswith((",.base.", ",.md.,.ipynb.", ",.digest."))
            or (f == "SKILL.md" and zone != "surface")
        )
        is_struct_note = f.startswith((",.map.", ",.ui.", ",.dashboard."))

        if zone == "raw":
            raw_files_scanned += 1
        elif zone == "wiki":
            wiki_files_scanned += 1

        if is_plain_meta:
            continue

        if is_folder_note or is_struct_note:
            total_checked += 1
            struct_issues: list[str] = []
            try:
                s_head = file_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if not s_head.startswith("---"):
                struct_issues.append("missing YAML frontmatter")
            else:
                s_parts = s_head.split("---", 2)
                if len(s_parts) < 3:
                    struct_issues.append("malformed YAML frontmatter delimiter")
                else:
                    s_fm = s_parts[1]
                    struct_issues.extend(yaml_frontmatter_issues(s_fm))
                    if zone == "surface" and _extract_fm_values(s_fm, "category"):
                        struct_issues.append("deprecated YAML key 'category' on structural note (use 'personality')")
                    for sp_val in _extract_fm_values(s_fm, "personality"):
                        if not yssot.is_valid_personality_value(sp_val):
                            struct_issues.append(f"invalid personality '{sp_val}'")
                    s_types = _extract_fm_values(s_fm, "type")
                    if not s_types:
                        struct_issues.append("missing 'type' in structural note frontmatter")
                    for st_val in s_types:
                        if not yssot.is_valid_type_value(st_val):
                            struct_issues.append(f"invalid or banned type '{st_val}'")
                    if is_folder_note and s_types and "folder" not in [t.lower() for t in s_types]:
                        struct_issues.append(f"folder note must use type 'folder' (got {s_types})")
                    if f.startswith(",.map.") and s_types and "moc" not in [t.lower() for t in s_types]:
                        struct_issues.append(f",.map.* note must use type 'moc' (got {s_types})")
            if struct_issues:
                if zone == "wiki":
                    wiki_violation_count += 1
                all_violations.append({"path": rel_path, "issues": struct_issues})
            continue

        total_checked += 1
        file_issues: list[str] = []
        if zone == "surface" and rel_path.lower().startswith(_SURFACE_LEAK_GUARD_ROOTS_LOW) and not _is_surface_leak_exempt(rel_path):
            surface_leak_count += 1
            # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
            file_issues.append("visible surface .md leak (must reside in 940.llm-wiki/941.raw/)")
        is_knowledge = logical_rel.lower().startswith(knowledge_roots)
        p = file_path

        if is_knowledge and p.name.startswith(",") and not p.name.startswith((",.", ",routine", ",tasknote", ",task", ",unbox")):
            if any(delim in p.name for delim in (";;;;", ";;;", ";;", ",,,", ";,")):
                file_issues.append(f"legacy multi-char delimiter in filename '{p.name}'")
            else:
                try:
                    parsed = yssot.parse_vault_filename(p.stem)
                    if not parsed.get("is_pmest_v2"):
                        file_issues.append(f"filename '{p.name}' is not PMEST v2 compliant")
                except ValueError as exc:
                    file_issues.append(f"invalid PMEST v2 filename: {exc}")
            if "." in p.stem:
                real_info = p.stem.rsplit(".", 1)[1].lower()
                if not yssot.is_valid_type_value(real_info):
                    file_issues.append(f"unrecognized or banned type suffix '{real_info}'")

        try:
            head = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if not head.startswith("---"):
            file_issues.append("missing YAML frontmatter")
        else:
            parts = head.split("---", 2)
            if len(parts) < 3:
                file_issues.append("malformed YAML frontmatter delimiter")
            else:
                fm = parts[1]
                body_text = parts[2]
                fm_lines = [ln.strip() for ln in fm.splitlines()]

                fids = _extract_fm_values(fm, "file_id")
                # [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
                if not fids and zone == "raw" and logical_rel.lower().startswith(
                    ("400.archive/", "400.archive/480.publish/", "400.resource/", "400.resource/480.outbox/")
                ):
                    fids = _extract_fm_values(fm, "raw_source_id")
                if not fids:
                    file_issues.append("missing file_id in frontmatter")
                else:
                    fid = fids[0]
                    prev_rel = fid_first_seen.get(fid)
                    if prev_rel is None:
                        fid_first_seen[fid] = rel_path
                    else:
                        # Copy-mirrored 400.Archive / 480.Publish / 222.Drafts deliverables intentionally share file_id with their 941.raw or 481-<ext> mirror
                        # [[940.llm-wiki]] - LLM 위키
                        norm_a = _canonical_outbox_norm(rel_path)
                        norm_b = _canonical_outbox_norm(prev_rel)
                        na_low, nb_low = norm_a.lower(), norm_b.lower()
                        is_outbox_ext_mirror = (
                            na_low.startswith(("400.archive/480.publish/481.deliverables/", "400.resource/480.outbox/481.deliverables/"))
                            and nb_low.startswith(("400.archive/480.publish/481.deliverables/", "400.resource/480.outbox/481.deliverables/"))
                            and Path(norm_a).name == Path(norm_b).name
                        )
                        is_workpaper_deliverable_mirror = (
                            na_low.startswith(("200.docket/220.work/222.drafts/", "400.archive/480.publish/", "200.plan/220.tasks/221.workpaper/", "400.resource/480.outbox/"))
                            and nb_low.startswith(("200.docket/220.work/222.drafts/", "400.archive/480.publish/", "200.plan/220.tasks/221.workpaper/", "400.resource/480.outbox/"))
                            and Path(norm_a).name == Path(norm_b).name
                        )
                        is_mirror_pair = (norm_a == norm_b) or is_outbox_ext_mirror or is_workpaper_deliverable_mirror
                        if not is_mirror_pair:
                            file_issues.append(f"duplicate file_id '{fid}' (already on {prev_rel})")

                if zone in ("wiki", "prompt") or is_knowledge:
                    file_issues.extend(yaml_frontmatter_issues(fm))
                else:
                    for extra_iss in yaml_frontmatter_issues(fm):
                        if "deprecated YAML key" in extra_iss or "prohibited empty list key 'type: []'" in extra_iss:
                            file_issues.append(extra_iss)

                if is_knowledge and _extract_fm_values(fm, "category"):
                    file_issues.append("deprecated YAML key 'category' on content note (use 'personality')")
                for c_val in _extract_fm_values(fm, "category"):
                    if not yssot.is_valid_category_value(c_val):
                        file_issues.append(f"invalid category '{c_val}'")
                for p_val in _extract_fm_values(fm, "personality"):
                    if not yssot.is_valid_personality_value(p_val):
                        base_course = re.sub(r"-w\d+(?:-\d+)?$", "", p_val)
                        if not ("410.documents/" in logical_rel and yssot.is_valid_personality_value(base_course)):
                            file_issues.append(f"invalid personality '{p_val}'")

                t_vals = _extract_fm_values(fm, "type")
                for t_val in t_vals:
                    if not yssot.is_valid_type_value(t_val):
                        file_issues.append(f"invalid or banned type '{t_val}'")
                if is_knowledge and len(t_vals) > 1:
                    file_issues.append(
                        f"prohibited multiple type values on content note (must be 1:1 with suffix, got {t_vals})"
                    )
                if is_knowledge and p.name.startswith(",") and not p.name.startswith((",.", ",routine", ",tasknote", ",task", ",unbox")) and len(t_vals) == 1:
                    if "." in p.stem:
                        suf_info = p.stem.rsplit(".", 1)[1].lower()
                        if t_vals[0].lower() != suf_info:
                            file_issues.append(f"type '{t_vals[0]}' does not match filename suffix '.{suf_info}.md'")

                if zone != "prompt":
                    for tg_val in _extract_fm_values(fm, "tags"):
                        tg_low = tg_val.lower()
                        if tg_low == "filmo" or tg_low.startswith("filmo/"):
                            file_issues.append(f"retired filmo tag '{tg_val}'")
                            break

                if "tags:" in fm and "webchat/promoted" in fm:
                    file_issues.append("polluted tag: webchat/promoted")

                is_uni = (
                    ("410.documents/university" in logical_rel)
                    or ("481.deliverables/university" in logical_rel)
                    or (",university;" in f)
                    or (",university," in f)
                    or ("filmo/university" in fm)
                )
                if is_uni:
                    for line_s in fm_lines:
                        if line_s.startswith("-") and any(sp in line_s for sp in SCIENCE_PREFIXES):
                            file_issues.append(f"forbidden science tag in uni note: {line_s.lstrip('-').strip()}")
                            break
                    if is_knowledge and _extract_fm_values(fm, "category"):
                        file_issues.append("forbidden category key in university note (university notes omit category)")
                    for up_val in _extract_fm_values(fm, "personality"):
                        up_low = up_val.strip().lower()
                        if up_low in ("natural-science", "formal-science", "applied-science", "social-science"):
                            file_issues.append(f"forbidden academic science personality '{up_val}' in university note")
                    if "tags:" in fm and not any(
                        _yaml_tag_label(ln) == "university" or _yaml_tag_label(ln).startswith("university/")
                        for ln in fm_lines
                    ):
                        file_issues.append("missing parent tag 'university' in university note")

                _lrel_low = logical_rel.lower()
                is_occ = _lrel_low.startswith("100.atlas/150.practice/")
                if is_occ:
                    occ_sub = _lrel_low[len("100.atlas/150.practice/"):]
                    if "/" not in occ_sub:
                        file_issues.append("prohibited root placement in 150.Practice")
                    if f.startswith((",skill,", ",occupation;")):
                        file_issues.append("prohibited legacy prefix ',skill,' or ',occupation;' in 150.Practice")
                elif is_knowledge and f.startswith((",skill,", ",occupation;")):
                    if zone == "surface":
                        file_issues.append("prohibited legacy prefix ',skill,' or ',occupation;' in knowledge note")
                    else:
                        legacy_raw_webchat_body_count += 1

                nofence_body = _strip_fenced_code(body_text) if is_knowledge else ""
                if is_knowledge:
                    if any(ln.startswith("unbox:") for ln in fm_lines):
                        file_issues.append("deprecated YAML key 'unbox'")
                    for wk in ("site:", "conversation_id:", "message_count:"):
                        if any(ln.startswith(wk) for ln in fm_lines):
                            file_issues.append(f"polluted webchat YAML key '{wk.rstrip(':')}'")
                    if not f.startswith(",.log.") and (
                        WEBCHAT_DUMP_RE.search(nofence_body) or REAL_TURN_HEADER_RE.search(nofence_body)
                    ):
                        file_issues.append("unconverted raw webchat/chatbot dialog dump or turn header in body")

                if is_occ and not is_uni:
                    for ln in fm_lines:
                        if ln.startswith("-") and _yaml_tag_label(ln).startswith("skill/"):
                            file_issues.append(f"prohibited legacy tag '{_yaml_tag_label(ln)}' in 150.Practice")

                is_100_300 = logical_rel.lower().startswith(("100.atlas/", "300.field/", "100.vault/", "300.areas/"))
                is_oa_loc = "312.writing/" in logical_rel.lower() and f.endswith(".location.md")
                # [[151-001.stock]] - stock paper 런타임 (ledger/outcomes/dashboard)
                is_stock_rt = "151-001.stock/" in logical_rel and (
                    f == "live-dashboard.latest.md"
                    or any(seg in logical_rel for seg in ("/outcomes/", "/ledger/", "/logs/"))
                )
                is_writing_proj = "/_writing-projects/" in f"/{logical_rel}"
                is_media_sidecar = f.startswith((",.webp.", ",.png.", ",.jpg."))
                if is_100_300 and not (f.endswith(".excalidraw.md") or is_oa_loc or is_stock_rt or is_writing_proj or is_media_sidecar):
                    for bl in nofence_body.splitlines():
                        if re.match(r"^#{1,2}\s+\S", bl) or re.match(r"^#{6,}\s+\S", bl):
                            file_issues.append("prohibited H1/H2/H6 heading in 100.Atlas/300.Field body")
                            break
                    if FOOTNOTE_SYNTAX_RE.search(nofence_body):
                        file_issues.append("prohibited footnote syntax [^N] in 100.Atlas/300.Field body")

                is_vocal = "323.practice" in logical_rel or ",vocal;" in f or ",,vocal;" in f or ",,vocal," in f
                is_fashion = "322.hobbies" in logical_rel or ",fashion;" in f or ",,fashion;" in f or ",,fashion," in f
                if is_vocal and any(_yaml_tag_label(ln) == "arts/vocal" for ln in fm_lines):
                    file_issues.append("residual arts/vocal tag in vocal practice note (must be hobby/vocal)")
                if is_fashion and any(_yaml_tag_label(ln) == "arts/fashion" for ln in fm_lines):
                    file_issues.append("residual arts/fashion tag in fashion practice note (must be hobby/fashion)")

                is_game_note = "323.game" in logical_rel or ",game;" in f or ",,game;" in f or ",,game," in f or ",,game{" in f or ",,game~" in f
                if is_game_note and any(_yaml_tag_label(ln) == "hobby/game" for ln in fm_lines):
                    file_issues.append("residual hobby/game tag in game note (must be arts/game)")

        if file_issues:
            if zone == "wiki":
                wiki_violation_count += 1
            all_violations.append({"path": rel_path, "issues": file_issues})

    base_checked, base_violations = audit_base_files()
    total_checked += base_checked
    all_violations.extend(base_violations)

    shown = all_violations[:limit] if limit > 0 else all_violations
    return {
        "total_checked": total_checked,
        "raw_files_scanned": raw_files_scanned,
        "wiki_files_scanned": wiki_files_scanned,
        "wiki_violation_count": wiki_violation_count,
        "base_files_checked": base_checked,
        "base_violation_count": len(base_violations),
        "surface_leak_count": surface_leak_count,
        "legacy_raw_webchat_body_notes_count": legacy_raw_webchat_body_count,
        "total_violation_count": len(all_violations),
        "violations_count": len(shown),
        "violations": shown,
    }


def audit_py_tools_adoption() -> dict[str, Any]:
    """Audit maintenance scripts for adoption of code-harness yaml generator vs raw string assembling."""
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "audit_py_tools_adoption"):
        rep = accel.audit_py_tools_adoption(str(VAULT))
        return {
            "checked": int(rep.get("checked", 0)),
            "compliant": list(rep.get("compliant") or []),
            "bypassing": list(rep.get("bypassing") or []),
        }
    # [[910.codey]] - 코드 인프라
    code_dir = VAULT / "900.maintenance/910.codey/912.vein/912-001.py"
    if not code_dir.is_dir():
        return {"checked": 0, "compliant": [], "bypassing": []}

    bypassing = []
    compliant = []
    checked = 0

    for py_file in sorted(code_dir.glob("*.py")):
        checked += 1
        text = py_file.read_text(encoding="utf-8", errors="replace")
        if py_file.name in (",.py.graph.color-and-map.py", ",.py.setting.graph.colors.py"):
            continue
        if ("100.Atlas" in text or "100.vault" in text) and ("write_text" in text or "open(" in text):
            if "gen_vault_note_from_title" in text or "gen_file" in text or "load_frame" in text:
                compliant.append(py_file.name)
            else:
                bypassing.append(py_file.name)

    return {
        "checked": checked,
        "compliant": compliant,
        "bypassing": bypassing,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Audit Obsidian ruskill rules and Python tools adoption")
    p.add_argument("--limit", type=int, default=50, help="Maximum number of violations to display (0 for all)")
    p.add_argument("--json", action="store_true", help="Output in JSON format")
    p.add_argument("--warn-only", action="store_true", help="Return exit code 0 even when violations exist")
    args = p.parse_args()

    ruskill_res = audit_ruskill_compliance(limit=args.limit)
    tools_res = audit_py_tools_adoption()

    if args.json:
        out = {
            "ruskill_compliance": ruskill_res,
            "py_tools_adoption": tools_res,
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if (args.warn_only or ruskill_res["total_violation_count"] == 0) else 1

    print("=" * 70)
    print(" Obsidian Ruskill 규칙 및 Python 도구 적극 사용화 유무 감사 리포트")
    print("=" * 70)
    print()
    print("1. Ruskill 규격 준수 상태 (표면 + 941.raw + 942.wiki + 920.prompt)")
    print(f"  - 검사 파일 수     : {ruskill_res['total_checked']} 건 (941.raw={ruskill_res['raw_files_scanned']}, 942.wiki={ruskill_res['wiki_files_scanned']})")
    print(f"  - 전체 규격 위반 수 : {ruskill_res['total_violation_count']} 건 (942.wiki 위반={ruskill_res['wiki_violation_count']})")

    if ruskill_res["violations"]:
        print("\n  [주요 규격 위반 목록]:")
        for v in ruskill_res["violations"][:15]:
            print(f"    • {v['path']}")
            print(f"      - 위반 사항: {', '.join(v['issues'])}")
        if ruskill_res["total_violation_count"] > 15:
            print(f"      ... 외 {ruskill_res['total_violation_count'] - 15} 건 생략")
    else:
        print("  ✓ 모든 검사 파일이 ruskill 및 표준 명명·YAML 규칙을 100% 준수하고 있습니다.")

    print()
    # [[912-001.py]] - Windows 배치 스크립트
    print("2. Python 도구(code-harness/frame generator) 적극 활용 상태 (912-001.py)")
    print(f"  - 검사 스크립트 수       : {tools_res['checked']} 개")
    print(f"  - 프레임 도구 준수 스크립트: {len(tools_res['compliant'])} 개")
    print(f"  - 도구 바이패스(수동조립) : {len(tools_res['bypassing'])} 개")
    print("=" * 70)
    return 0 if (args.warn_only or ruskill_res["total_violation_count"] == 0) else 1


def test_ruskill_quote_comment_stripping() -> None:
    assert _is_double_quoted('"ruskcst013"  # ,.ruskill.constitution.13-yaml-system-and-domain-frames')
    assert not _is_double_quoted("unquoted_item")


if __name__ == "__main__":
    raise SystemExit(main())
