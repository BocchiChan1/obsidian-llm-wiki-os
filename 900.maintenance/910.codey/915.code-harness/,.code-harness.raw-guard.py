#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "chrawguard"
,.code-harness.raw-guard.py — 상시 941.raw 강제 이관 및 ,.map / ,.base 실시간 자동 갱신 코드 하네스.

역할:
  1. 100.Atlas, 200.Docket(222.Drafts 제외), 300.Field, 400.Archive 폴더에서
     폴더노트(<folder>.md), ,.map.*.md, ,.base.*.base(*.base), ,.ui.*, AGENTS.md 외의
     일반 .md 노트(또는 비허용 파일)가 생성되면 즉시 900.maintenance/940.llm-wiki/941.raw/<상대경로>로 자동 이동시킨다.
  2. 941.raw/<상대경로> 내 파일이 추가·수정·이관될 때마다 해당 폴더 및 상위 폴더의
     ,.base.<folder>.base, ,.map.<folder>.md, <folder>.md(맵 임베드 블록)를 코드로 즉시 깔끔하게 갱신한다.
  3. coerce_to_raw_vault_path(path) 헬퍼를 제공하여 gen_vault_note_from_title() 및 모든 스크립트가
     기존 폴더 경로를 입력받더라도 자동으로 941.raw/<상대경로>로 고정 생성하도록 강제한다.
  4. watch / --detached 모드로 백그라운드에서 상시 감시하여 실수로 기존 폴더에 생성된 .md도 1.5초 내 즉시 이관한다.
"""
# @spec-list:start
# - plane: guard
# - archetype: daemon
# - mechanics: reactive, fsm-loop
# - resource: vault-md, os-proc
# - binding: obsidian, gdrive, syncthing
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, json-report, no-window, cooldown-lock, guardian-no-delete, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def find_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root).expanduser()
            if ep.is_dir() and (
                (ep / "900.maintenance").is_dir()
                or (ep / ".obsidian").is_dir()
                or (ep / "AGENTS.md").is_file()
            ):
                return ep.resolve()
    cur = Path(__file__).resolve().parent
    for p in (cur, *cur.parents):
        if (p / "900.maintenance").is_dir() and (
            (p / "AGENTS.md").is_file()
            or (p / ".obsidian").is_dir()
            or (p / "900.maintenance" / "910.codey").is_dir()
        ):
            return p
    return Path(__file__).resolve().parents[3]


VAULT = find_vault_root()
RAW_ROOT = VAULT / "900.maintenance" / "940.llm-wiki" / "941.raw"
LOG_DIR = VAULT / "900.maintenance" / "910.codey" / "919.logs"
STATE_PATH = LOG_DIR / ",.state.code-harness.raw-guard.json"
LOCK_PATH = LOG_DIR / ",.lock.code-harness.raw-guard.pid"
FILE_ID_CACHE = LOG_DIR / ".file-id-index.cache.json"

KST = timezone(timedelta(hours=9))

def _load_profile_domains_rg(vault_root: Path) -> dict[str, str]:
    for cand in (
        vault_root / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json",
        vault_root / "vault-profile.json",
    ):
        if not cand.is_file():
            continue
        try:
            parsed = json.loads(cand.read_text(encoding="utf-8-sig"))
            dom = parsed.get("domains") if isinstance(parsed, dict) else None
            if isinstance(dom, dict):
                return {str(k): str(v).strip().strip("/") for k, v in dom.items() if isinstance(v, str) and v.strip()}
        except Exception:
            continue
    return {}


def _pick_rg_domain(doms: dict[str, str], primary: str, legacy: str | None, default_val: str) -> str:
    p_val = doms.get(primary, "")
    l_val = doms.get(legacy, "") if legacy else ""
    if p_val and p_val != default_val:
        return p_val
    if l_val and l_val != default_val:
        return l_val
    return p_val or l_val or default_val


_PROFILE_DOMS = _load_profile_domains_rg(VAULT)
_INBOX_DOM = _pick_rg_domain(_PROFILE_DOMS, "inbox", None, "000.Inbox")
_ATLAS_DOM = _pick_rg_domain(_PROFILE_DOMS, "atlas", "vault", "100.Atlas")
_DOCKET_DOM = _pick_rg_domain(_PROFILE_DOMS, "docket", "plan", "200.Docket")
_FIELD_DOM = _pick_rg_domain(_PROFILE_DOMS, "field", "areas", "300.Field")
_ARCHIVE_DOM = _pick_rg_domain(_PROFILE_DOMS, "archive", "resource", "400.Archive")

GUARDED_DOMAINS = (_INBOX_DOM, _ATLAS_DOM, _DOCKET_DOM, _FIELD_DOM, _ARCHIVE_DOM)
MAP_AND_BASE_DOMAINS = (_INBOX_DOM, _ATLAS_DOM, _DOCKET_DOM, _FIELD_DOM, _ARCHIVE_DOM)
_GUARDED_DOMAINS_LOW = frozenset(
    {
        *(d.lower() for d in GUARDED_DOMAINS),
        "000.inbox",
        "100.atlas",
        "100.vault",
        "200.docket",
        "200.plan",
        "300.field",
        "300.areas",
        "400.archive",
        "400.resource",
    }
)
OUTBOX_REL_ROOT = _pick_rg_domain(_PROFILE_DOMS, "publish", "outbox", "400.Archive/480.Publish")


def _is_archive_domain(top_domain: str) -> bool:
    return top_domain.lower() in {_ARCHIVE_DOM.lower(), "400.archive", "400.resource"}


def _is_outbox_rel(rel_str: str) -> bool:
    norm = str(rel_str).replace("\\", "/").strip("/").lower()
    for pfx in (OUTBOX_REL_ROOT.lower(), "400.archive/480.publish", "400.resource/480.outbox"):
        if norm == pfx or norm.startswith(pfx + "/"):
            return True
    return False


RAW_EXEMPT_PREFIXES = (
    f"{_DOCKET_DOM}/220.Work/222.Drafts",
    "200.Docket/220.Work/222.Drafts",
    "200.plan/220.tasks/221.workpaper",
    f"{OUTBOX_REL_ROOT}/482.Github",
    "400.Archive/480.Publish/482.Github",
    "400.resource/480.outbox/482.github",
)
SKIP_DIRS = {
    ".git",
    ".obsidian",
    ".claude",
    ".cursor",
    ".gemini",
    ".codex",
    ".grok",
    ".smart-env",
    ".syncthing",
    ".trash",
    "__pycache__",
    "node_modules",
    "917.vendor",
    "914-010.lance",
    "versions",
    "_inbox",
    "_superseded",
    "obsidian-llm-wiki-architecture",
    "obsidian-llm-wiki-os",
}

MATERIAL_PANEL_STUB_EXTS = (
    ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf",
    ".jpg", ".jpeg", ".png", ".m", ".py", ".txt", ".html",
    ".ipynb", ".log", ".json", ".bak", ".csv", ".xlsx", ".zip",
    ".m4a", ".wav", ".stl", ".hwp",
)

SUB_WIKI_MAP: list[tuple[tuple[str, ...], str, str]] = [
    (("100.Atlas/110.Science", "100.vault/110.science"), "942-100.atlas", "110-science"),
    (("100.Atlas/120.Humanities", "100.vault/120.humanity"), "942-100.atlas", "120-humanity"),
    (("100.Atlas/130.Protoscience", "100.vault/130.protoscience"), "942-100.atlas", "130-protoscience"),
    (("100.Atlas/140.Unproven", "100.vault/140.nonacademic"), "942-100.atlas", "140-nonacademic"),
    (("100.Atlas/150.Practice", "100.vault/150.occupation"), "942-100.atlas", "150-occupation"),
    (("100.Atlas/160.Calendar", "100.Atlas", "100.vault/160.calendar", "100.vault"), "942-100.atlas", "160-calendar"),
    # [[210.Routine]] - 루틴 시스템
    (("200.Docket/210.Routine", "200.plan/210.routine"), "942-200.docket", "210-routine"),
    (("200.Docket/220.Work", "200.Docket", "200.plan/220.tasks", "200.plan"), "942-200.docket", "220-tasks"),
    (("200.Docket/230.Timeline", "200.plan/230.timeline"), "942-200.docket", "230-timeline"),
    (("300.Field/310.Focus", "300.Field", "300.areas/310.projects", "300.areas"), "942-300.field", "310-projects"),
    (("300.Field/320.Lounge", "300.areas/320.domains"), "942-300.field", "320-domains"),
    # [[410.Library]] - 작업·문서 파일 (library/documents)
    (("400.Archive/410.Library", "400.resource/410.documents"), "942-400.archive", "410-documents"),
    # [[420.Visuals]] - 미디어 에셋 아카이브 (visuals/assets)
    (("400.Archive/420.Visuals", "400.resource/430.assets"), "942-400.archive", "430-assets"),
    # [[400.Archive]] - 원본 소스 아카이브 (archive/source)
    (("400.Archive/420.source", "400.Archive", "400.resource/420.source", "400.resource"), "942-400.archive", "420-source-log"),
    # [[480.Publish]] - 제출 산출물 아카이브 (publish/outbox)
    (("400.Archive/480.Publish/481.Deliverables", "400.Archive/480.Publish", "400.resource/480.outbox/481.deliverables", "400.resource/480.outbox"), "942-400.archive", "481-deliverables"),
]


def now_kst_iso() -> str:
    return datetime.now(KST).strftime("%Y-%m-%dT%H:%M")


def today_kst_str() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


def to_vault_rel(path: Path) -> str:
    try:
        return Path(os.path.abspath(os.fspath(path))).relative_to(Path(os.path.abspath(os.fspath(VAULT)))).as_posix()
    except ValueError:
        return path.as_posix().replace("\\", "/")


def _is_skipped_dir_name(name: str) -> bool:
    return name in SKIP_DIRS or name.startswith(".") or name.endswith("_files")


def _phys_is_dir(p: Path) -> bool:
    try:
        with os.scandir(os.path.abspath(os.fspath(p.parent))) as it:
            for entry in it:
                if entry.name == p.name:
                    return entry.is_dir(follow_symlinks=False)
    except OSError:
        pass
    return False


def _rel_posix_no_vfs(child: Path, base: Path) -> str:
    return Path(os.path.abspath(os.fspath(child))).relative_to(Path(os.path.abspath(os.fspath(base)))).as_posix()


CANONICAL_420_DIRECT_SUBFOLDERS: set[str] = {
    "420-001.articles",
    "420-002.books",
    "420-003.media",
    "420-004.digests",
    "420-005.references",
}

CANONICAL_420_STEM_TO_FOLDER: dict[str, str] = {
    "420-001": "420-001.articles",
    "420-002": "420-002.books",
    "420-003": "420-003.media",
    "420-004": "420-004.digests",
    "420-005": "420-005.references",
}

MEDIA_SUBPATH_REDIRECTS: tuple[tuple[str, str], ...] = ()


def _normalize_legacy_400_rel(rel_dir: str) -> str:
    s = rel_dir.replace("\\", "/").strip("/")
    # Enforce stem-number uniqueness for any 420-001..420-005 subfolder under 420.source
    for stem_num, canon_sub in CANONICAL_420_STEM_TO_FOLDER.items():
        s = re.sub(
            rf"(^|/)(400\.Archive|400\.resource)/420\.source/{re.escape(stem_num)}\.[A-Za-z0-9_-]+(?=/|$)",
            rf"\g<1>\g<2>/420.source/{canon_sub}",
            s,
            flags=re.IGNORECASE,
        )
    for old_sub, new_sub in MEDIA_SUBPATH_REDIRECTS:
        s = re.sub(
            rf"(^|/){re.escape(old_sub)}(?=/|$)",
            rf"\g<1>{new_sub}",
            s,
        )
    return s


def is_exempt_rel_dir(rel_dir: str) -> bool:
    norm = rel_dir.replace("\\", "/").strip("/")
    norm_low = norm.lower()
    if any(
        seg in norm_low
        for seg in (
            "obsidian-llm-wiki-architecture",
            "obsidian-llm-wiki-os",
        )
    ):
        return True
    for pfx in RAW_EXEMPT_PREFIXES:
        pfx_low = pfx.lower()
        if norm_low == pfx_low or norm_low.startswith(pfx_low + "/"):
            return True
    return False


def is_surface_allowed_file(dp: Path, fp: Path, top_domain: str) -> bool:
    """
    기존 폴더(100.Atlas, 200.Docket, 300.Field, 400.Archive, 400.Archive/480.Publish) 표면에 남아 있을 수 있는 파일인지 판정.
    허용 대상:
      - 폴더노트 (<folder_name>.md)
      - ,.map.*.md / ,.base.*.base / ,.ui.* / ,.dashboard.*
      - *.base (Obsidian Base 뷰)
      - AGENTS.md / README.md / SKILL.md / .gitkeep / desktop.ini / .stignore
      - 모든 비-마크다운(non-.md) 원본 파일 (.json, .png, .jpg, .pdf, .pptx, .docx, .xlsx, .m4a 등 — 941.raw 반입 절대 금지!)
    그 외 일반 .md 노트(크롤링된 .md 등) 및 .ext.md 스텁은 False -> 일반 .md만 941.raw/<rel_dir>로 이동 대상!
    """
    fn = fp.name
    if fn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
        return True
    if fn.lower().endswith(".annot.json"):
        return True
    if fn == f"{dp.name}.md":
        return True
    if fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")):
        return True
    if fp.suffix.lower() == ".base":
        return True
    # Strict invariant: 941.raw is exclusively for genuine .md notes.
    # All non-.md files across ALL domains (100.Atlas, 200.Docket, 300.Field, 400.Archive, 400.Archive/480.Publish) stay on surface!
    if fp.suffix.lower() != ".md":
        return True
    return False


def coerce_to_raw_vault_path(target_path: Path | str) -> Path:
    """
    기존 폴더(100.Atlas, 200.Docket, 300.Field, 400.Archive, 400.Archive/480.Publish) 경로가 들어오면
    폴더노트/,.map/,.base/,.ui/AGENTS.md 및 비-마크다운 원본 자료물이 아닌 한
    무조건 941.raw/<상대경로>로 변환하여 반환한다.
    반대로 941.raw 내부의 비-마크다운 경로가 들어오면 표면 경로로 되돌린다.
    """
    p = Path(target_path)
    if not p.is_absolute():
        p = VAULT / p
    rel = _normalize_legacy_400_rel(to_vault_rel(p))
    # [[940.llm-wiki]] - LLM 위키
    if rel.startswith("900.maintenance/940.llm-wiki/941.raw/"):
        # [[940.llm-wiki]] - LLM 위키
        raw_sub = rel[len("900.maintenance/940.llm-wiki/941.raw/"):]
        if is_exempt_rel_dir(raw_sub):
            return VAULT / raw_sub
        if p.suffix and p.suffix.lower() != ".md":
            return VAULT / raw_sub
        return VAULT / rel
    if is_exempt_rel_dir(rel):
        return p

    top = rel.split("/", 1)[0]
    if top.lower() not in _GUARDED_DOMAINS_LOW:
        return p

    # Directory path (no suffix or existing directory)
    if p.is_dir() or (not p.suffix and not p.name.startswith(".")):
        return RAW_ROOT / rel

    # File path
    if is_surface_allowed_file(p.parent, p, top):
        return VAULT / rel
    return RAW_ROOT / rel


def _parse_md_quick(md_path: Path) -> dict[str, Any]:
    stem = md_path.stem
    title = stem
    file_id = ""
    doc_type = ""
    category = ""
    headings: list[str] = []
    try:
        text = md_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return {
            "name": md_path.name,
            "stem": stem,
            "title": title,
            "file_id": file_id,
            "type": "source",
            "category": "",
            "headings": [],
        }

    m_fm = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.DOTALL)
    body = text[m_fm.end():] if m_fm else text
    if m_fm:
        fm = m_fm.group(1)
        m_t = re.search(r'^title:\s*["\']?([^"\'\r\n]+)["\']?', fm, re.M)
        if m_t:
            title = m_t.group(1).strip()
        m_id = re.search(r'^(?:file_id|raw_source_id):\s*["\']?([^"\'\r\n#]+)["\']?', fm, re.M)
        if m_id:
            file_id = m_id.group(1).strip()
        m_type = re.search(r'^type:[ \t]*(?:\r?\n[ \t]*-[ \t]*|\[[ \t]*)?["\']?([^"\'\r\n,\]]+)["\']?', fm, re.M)
        if m_type:
            doc_type = m_type.group(1).strip()
        else:
            m_form = re.search(r'^(?:form|info):[ \t]*(?:\r?\n[ \t]*-[ \t]*|\[[ \t]*)?["\']?([^"\'\r\n,\]]+)["\']?', fm, re.M)
            if m_form:
                doc_type = m_form.group(1).strip()
        m_pers = re.search(r'^personality:[ \t]*(?:\r?\n[ \t]*-[ \t]*|\[[ \t]*)?["\']?([^"\'\r\n,\]]+)["\']?', fm, re.M)
        if m_pers:
            category = m_pers.group(1).strip().strip("[]")
        else:
            m_cat = re.search(r'^category:[ \t]*(?:\r?\n[ \t]*-[ \t]*|\[[ \t]*)?["\']?([^"\'\r\n,\]]+)["\']?', fm, re.M)
            if m_cat:
                category = m_cat.group(1).strip().strip("[]")

    for line in body.splitlines():
        s = line.strip()
        if s.startswith("#"):
            headings.append(s)
            if len(headings) >= 2:
                break

    return {
        "name": md_path.name,
        "stem": stem,
        "title": title,
        "file_id": file_id,
        "type": doc_type or "guide",
        "category": category,
        "headings": headings,
    }


def _resolve_wiki_hub(rel_dir: str) -> tuple[str, str]:
    rel_low = rel_dir.lower()
    for prefixes, wiki_sf, sub_slug in SUB_WIKI_MAP:
        for pfx in prefixes:
            pfx_low = pfx.lower()
            if rel_low == pfx_low or rel_low.startswith(pfx_low + "/"):
                # [[940.llm-wiki]] - LLM 위키
                hub = f"900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.sub.{sub_slug}"
                return hub, sub_slug
    # [[940.llm-wiki]] - LLM 위키
    return "900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.index", "overview"


def _is_scaffold_or_meta_file(dp: Path, fp: Path) -> bool:
    fn = fp.name
    if fn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
        return True
    if fn == f"{dp.name}.md" or fn.startswith(("README.", ",.map.", ",.base.", ",.ui.", ",.dashboard.")):
        return True
    if fp.suffix.lower() == ".base":
        return True
    return False


def _has_real_content_files(dir_path: Path) -> bool:
    if not dir_path.is_dir():
        return False
    for r, _dirs, files in os.walk(dir_path):
        rp = Path(r)
        for fn in files:
            fp = rp / fn
            if not _is_scaffold_or_meta_file(rp, fp):
                return True
    return False


def _quarantine_path_atomic(src_path: Path, tag: str) -> None:
    if not src_path.exists():
        return
    stamp = datetime.now(KST).strftime("%Y%m%d_%H%M%S_%f")
    q_dir = VAULT / ".trash" / "dedup_420_source" / f"{stamp}_{tag}"
    q_dir.parent.mkdir(parents=True, exist_ok=True)
    target = q_dir / src_path.name
    q_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(str(src_path), str(target))
    except OSError:
        pass


def deduplicate_420_source_folders() -> list[dict[str, str]]:
    """
    400.Archive/420.source (또는 구 400.resource/420.source) 및 941.raw 하위 내의
    1) 구 프리픽스 잔재(480-001~480-005), 폐기된 비정규 하위 폴더 중복
    2) 420-003.media/_inbox 하위 중복 서브폴더
    3) 실제 컨텐츠 파일이 0개인 빈 유령 하위폴더
    를 스캔하여 실제 파일은 정규 SSOT 폴더로 무손실 병합(os.replace)하고 중복·유령 폴더는 .trash로 격리한다.
    """
    actions: list[dict[str, str]] = []
    roots = [("RAW", RAW_ROOT), ("SURF", VAULT)]

    for label, base_root in roots:
        src_420 = base_root / _ARCHIVE_DOM / "420.source"
        if not src_420.is_dir():
            legacy_420 = base_root / "400.resource" / "420.source"
            if legacy_420.is_dir():
                src_420 = legacy_420
        if not src_420.is_dir():
            continue
        for c_sub in CANONICAL_420_DIRECT_SUBFOLDERS:
            (src_420 / c_sub).mkdir(parents=True, exist_ok=True)

        # A. Retire README.420.source.md duplicate if present
        retired_readme = src_420 / "README.420.source.md"
        if retired_readme.is_file():
            _quarantine_path_atomic(retired_readme, f"{label}_readme")
            actions.append({"kind": "quarantine_file", "from": to_vault_rel(retired_readme)})

        # B. Scan all directories under 420.source and normalize/merge any non-canonical paths
        all_dirs: list[Path] = []
        for r, dnames, _ in os.walk(src_420):
            dnames[:] = sorted(d for d in dnames if not d.startswith("."))
            for dn in dnames:
                all_dirs.append(Path(r) / dn)

        # Sort deepest-first so nested files/folders merge cleanly before parent shell quarantine
        for d in sorted(all_dirs, key=lambda p: (-len(p.parts), p.as_posix())):
            if not d.is_dir():
                continue
            rel = d.resolve().relative_to(base_root.resolve()).as_posix()
            norm_rel = _normalize_legacy_400_rel(rel)

            parts = rel.split("/")
            parts_low = [seg.lower() for seg in parts]
            # Direct child of 400.Archive/420.source must be in CANONICAL_420_DIRECT_SUBFOLDERS
            is_non_canonical_direct = (
                len(parts) == 3
                and parts_low[0] in {_ARCHIVE_DOM.lower(), "400.archive", "400.resource"}
                and parts_low[1] == "420.source"
                and parts[2] not in CANONICAL_420_DIRECT_SUBFOLDERS
            )
            # Any subdirectory inside 420-003.media/_inbox is forbidden
            is_inbox_subdir = (
                len(parts) >= 5
                and parts_low[0] in {_ARCHIVE_DOM.lower(), "400.archive", "400.resource"}
                and parts_low[1:4] == ["420.source", "420-003.media", "_inbox"]
            )

            if norm_rel != rel or is_non_canonical_direct or is_inbox_subdir:
                canon_dir = base_root / norm_rel
                # Merge real content files into canon_dir
                for root_f, _, files_f in os.walk(d):
                    rp = Path(root_f)
                    sub_rel = rp.resolve().relative_to(d.resolve()).as_posix()
                    target_dp = canon_dir if sub_rel == "." else (canon_dir / _normalize_legacy_400_rel(sub_rel))
                    for fn in files_f:
                        fp = rp / fn
                        if not fp.is_file() or _is_scaffold_or_meta_file(rp, fp):
                            continue
                        dst_fp = target_dp / fn
                        if not dst_fp.is_file() or (dst_fp.stat().st_size == 0 and fp.stat().st_size > 0):
                            target_dp.mkdir(parents=True, exist_ok=True)
                            try:
                                os.replace(str(fp), str(dst_fp))
                            except OSError:
                                pass
                _quarantine_path_atomic(d, f"{label}_noncanon_{d.name}")
                actions.append({"kind": "merge_and_quarantine_dir", "from": rel, "to": norm_rel})

        # C. Quarantine empty ghost subdirectories at depth >= 4
        remaining_dirs: list[Path] = []
        for r, dnames, _ in os.walk(src_420):
            dnames[:] = sorted(d for d in dnames if not d.startswith("."))
            for dn in dnames:
                remaining_dirs.append(Path(r) / dn)

        for d in sorted(remaining_dirs, key=lambda p: (-len(p.parts), p.as_posix())):
            if not d.is_dir():
                continue
            rel = d.resolve().relative_to(base_root.resolve()).as_posix()
            parts = rel.split("/")
            if len(parts) < 4:
                continue
            if parts[2] == "420-003.media" and parts[3] in ("_inbox", "versions"):
                continue
            raw_equiv = RAW_ROOT / rel
            surf_equiv = VAULT / rel
            if not _has_real_content_files(raw_equiv) and not _has_real_content_files(surf_equiv):
                _quarantine_path_atomic(d, f"{label}_emptyghost_{d.name}")
                actions.append({"kind": "quarantine_empty_ghost_dir", "from": rel})

        # D. Deduplicate flat files inside 420-003.media/_inbox that already exist in categorized subfolders
        media_dir = src_420 / "420-003.media"
        inbox_dir = media_dir / "_inbox"
        if inbox_dir.is_dir():
            classified_names: set[str] = set()
            for r, dnames, fnames in os.walk(media_dir):
                dnames[:] = [dn for dn in dnames if dn not in ("_inbox", "versions") and not dn.startswith(".")]
                rp = Path(r)
                if rp == media_dir:
                    continue
                for fn in fnames:
                    if not _is_scaffold_or_meta_file(rp, rp / fn):
                        classified_names.add(fn)
            for fn in sorted(os.listdir(inbox_dir)):
                fp = inbox_dir / fn
                if fp.is_file() and not _is_scaffold_or_meta_file(inbox_dir, fp) and fn in classified_names:
                    _quarantine_path_atomic(fp, f"{label}_inbox_dupfile")
                    actions.append({"kind": "quarantine_inbox_dup_file", "from": f"420-003.media/_inbox/{fn}"})

    return actions


def _is_panel_stub_md_name(fn: str) -> bool:
    return fn.lower().endswith(".md") and Path(fn[:-3]).suffix.lower() in MATERIAL_PANEL_STUB_EXTS


def _collect_outbox_surface_binary_keys(vault_root: Path) -> set[str]:
    keys: set[str] = set()
    outbox_root = vault_root / OUTBOX_REL_ROOT
    if not outbox_root.is_dir():
        legacy_outbox = vault_root / "400.resource" / "480.outbox"
        if legacy_outbox.is_dir():
            outbox_root = legacy_outbox
    if not outbox_root.is_dir():
        return keys
    for s_root, s_dirs, s_files in os.walk(outbox_root):
        s_dirs[:] = [d for d in s_dirs if not _is_skipped_dir_name(d)]
        cur_sp = Path(s_root)
        for sfn in s_files:
            if sfn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                continue
            if sfn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or sfn.endswith(
                (".base", ".annot.json", ".md")
            ):
                continue
            sp = cur_sp / sfn
            ext = sp.suffix.lower().lstrip(".")
            stem = sp.stem
            keys.add(sfn)
            keys.add(stem)
            if ext:
                keys.add(f"{ext}.{stem}")
                prefix = f",.{ext}."
                if stem.startswith(prefix):
                    stripped = stem[len(prefix) :]
                    keys.add(stripped)
                    keys.add(f"{ext}.{stripped}")
    return keys


def _is_outbox_binary_shadow_note(md_p: Path, vault_root: Path, binary_keys: set[str]) -> bool:
    if not md_p.name.startswith(",.md.outbox."):
        return False
    try:
        head = md_p.read_text(encoding="utf-8", errors="ignore")[:1600]
    except OSError:
        head = ""
    m_fm = re.match(r"^---\s*\r?\n(.*?)\r?\n---", head, re.DOTALL)
    if m_fm:
        m_sp = re.search(r'^source_path:\s*["\']?([^"\'\r\n]+)["\']?', m_fm.group(1), re.M)
        if m_sp:
            src_rel = m_sp.group(1).strip().replace("\\", "/").strip("/")
            return (vault_root / src_rel).is_file()
    tail = md_p.name[len(",.md.outbox.") : -3]
    return tail in binary_keys


_WORKPAPER_ACTIVE_DIRS: frozenset[str] = frozenset({
    f"{_DOCKET_DOM}/220.Work/222.Drafts".lower(),
    "200.docket/220.work/222.drafts",
    "200.plan/220.tasks/221.workpaper",
})
_WORKPAPER_CACHE_SKIP_DIRS: frozenset[str] = frozenset({
    "__pycache__",
    ".cache",
})


def _is_workpaper_map_base_dir(norm_rel: str) -> bool:
    low = norm_rel.lower()
    return low in _WORKPAPER_ACTIVE_DIRS or any(low.startswith(p + "/") for p in _WORKPAPER_ACTIVE_DIRS)


def _count_folder_deliverables(
    c_rel: str,
    child_d: Path,
    top_domain: str,
    outbox_binary_keys: set[str],
) -> int:
    c_raw = RAW_ROOT / c_rel
    seen: set[tuple[str, str]] = set()
    is_wp = _is_workpaper_map_base_dir(c_rel)
    if _phys_is_dir(c_raw):
        for r_root, r_dirs, c_files in os.walk(c_raw):
            r_dirs[:] = [d for d in r_dirs if not _is_skipped_dir_name(d)]
            rp = Path(r_root)
            sub_rel = _rel_posix_no_vfs(rp, RAW_ROOT)
            for f in c_files:
                if f in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                if f.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or f.endswith(".base"):
                    continue
                if f == f"{rp.name}.md" or not f.endswith(".md") or _is_panel_stub_md_name(f):
                    continue
                if _is_outbox_rel(sub_rel) and _is_outbox_binary_shadow_note(rp / f, VAULT, outbox_binary_keys):
                    continue
                seen.add((sub_rel, f))
    if (_is_archive_domain(top_domain) or is_wp) and _phys_is_dir(child_d):
        for s_root, s_dirs, s_files in os.walk(child_d):
            s_dirs[:] = [
                d
                for d in s_dirs
                if not _is_skipped_dir_name(d) and (not is_wp or d not in _WORKPAPER_CACHE_SKIP_DIRS)
            ]
            sp_dir = Path(s_root)
            sub_rel = _rel_posix_no_vfs(sp_dir, VAULT)
            for f in s_files:
                if f in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                if f.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or f.endswith((".base", ".annot.json")):
                    continue
                if f.lower().endswith(".md"):
                    if not _is_outbox_rel(sub_rel) and not is_wp:
                        continue
                    if f == f"{sp_dir.name}.md" or _is_panel_stub_md_name(f) or f.startswith(",.md.outbox."):
                        continue
                seen.add((sub_rel, f))
    return len(seen)


def _build_standard_base_text(fname: str, norm_rel: str, raw_rel_dir: str, top_domain: str) -> str:
    is_wp_dir = _is_workpaper_map_base_dir(norm_rel)
    is_outbox = _is_outbox_rel(norm_rel)
    if _is_archive_domain(top_domain) or is_outbox or is_wp_dir:
        ext_filter_lines = [
            '    - file.name != ".gitkeep"',
            '    - file.name != "desktop.ini"',
            '    - file.name != ".stignore"',
            '    - file.name != "AGENTS.md"',
            '    - file.ext != "base"',
            '    - \'!file.name.endsWith(".annot.json")\'',
            f'    - file.name != "{fname}.md"',
            f'    - file.name != ",.map.{fname}.md"',
            '    - \'!file.name.startsWith(",.map.")\'',
        ]
        if is_outbox:
            ext_filter_lines.extend([
                '    - \'!file.name.startsWith(",.md.outbox.")\'',
                '    - \'!file.path.contains("/481-999.log/")\'',
                '    - \'!file.path.contains("/_superseded/")\'',
            ])
        elif is_wp_dir:
            ext_filter_lines.extend([
                '    - \'!file.name.startsWith(",.md.outbox.")\'',
                '    - \'!file.path.contains("/_trash_")\'',
                '    - \'!file.path.contains("/raw_jma_cache/")\'',
                '    - \'!file.path.contains("/raw_2025_2026_cache/")\'',
            ])
    else:
        ext_filter_lines = [
            '    - file.ext == "md"',
            f'    - file.name != "{fname}.md"',
            f'    - file.name != ",.map.{fname}.md"',
        ]
    base_lines = [
        "filters:",
        "  and:",
        *ext_filter_lines,
        "    - or:",
        f'        - file.inFolder("{raw_rel_dir}")',
        f'        - file.inFolder("{norm_rel}")',
        "properties:",
        "  file.name:",
        '    displayName: "파일명"',
        "  note.personality:",
        '    displayName: "개성(personality)"',
        "  note.target:",
        '    displayName: "대상(target)"',
        "  note.space:",
        '    displayName: "공간(space)"',
        "  note.matter:",
        '    displayName: "물질(matter)"',
        "  note.energy:",
        '    displayName: "에너지(energy)"',
        "  note.method:",
        '    displayName: "방법(method)"',
        "  note.type:",
        '    displayName: "유형(type)"',
        "  note.modified_date:",
        '    displayName: "수정일"',
        "  note.created_date:",
        '    displayName: "생성일"',
        "views:",
        "  - type: table",
        f'    name: "{fname} 전체 파일 (하위폴더 포함)"',
        "    order:",
        "      - file.name",
        "      - personality",
        "      - target",
        "      - space",
        "      - matter",
        "      - energy",
        "      - method",
        "      - type",
        "      - modified_date",
        "      - created_date",
        "    columnSize:",
        "      file.name: 340",
        "      note.personality: 130",
        "      note.target: 135",
        "      note.space: 110",
        "      note.matter: 210",
        "      note.energy: 115",
        "      note.method: 105",
        "      note.type: 80",
        "      note.modified_date: 134",
        "      note.created_date: 127",
        "  - type: table",
        f'    name: "{fname} 직속 파일"',
        "    filters:",
        "      and:",
        "        - or:",
        f'            - file.folder == "{raw_rel_dir}"',
        f'            - file.folder == "{norm_rel}"',
        "    order:",
        "      - file.name",
        "      - personality",
        "      - target",
        "      - space",
        "      - matter",
        "      - energy",
        "      - method",
        "      - type",
        "      - modified_date",
        "      - created_date",
        "    columnSize:",
        "      file.name: 340",
        "      note.personality: 130",
        "      note.target: 135",
        "      note.space: 110",
        "      note.matter: 210",
        "      note.energy: 115",
        "      note.method: 105",
        "      note.type: 80",
        "      note.modified_date: 134",
        "      note.created_date: 127",
        "  - type: cards",
        f'    name: "{fname} 카드 뷰"',
        "    order:",
        "      - file.name",
        "      - personality",
        "      - target",
        "      - space",
        "      - matter",
        "      - energy",
        "      - method",
        "      - type",
        "      - modified_date",
    ]
    return "\n".join(base_lines) + "\n"


def refresh_single_folder_map_and_base(rel_dir: str) -> dict[str, Any]:
    """
    단일 폴더(<rel_dir>)의 ,.base.<fname>.base, ,.map.<fname>.md, <fname>.md를
    941.raw/<rel_dir> 및 표면 파일 기준으로 즉시 코드 갱신한다.
    """
    norm_rel = _normalize_legacy_400_rel(rel_dir.replace("\\", "/").strip("/"))
    top_domain = norm_rel.split("/", 1)[0]
    is_wp_dir = _is_workpaper_map_base_dir(norm_rel)
    if top_domain.lower() not in _GUARDED_DOMAINS_LOW or (is_exempt_rel_dir(norm_rel) and not is_wp_dir):
        return {"ok": False, "rel_dir": norm_rel, "reason": "not_in_map_base_domains"}

    norm_parts = norm_rel.split("/")
    norm_parts_low = [seg.lower() for seg in norm_parts]
    if any(_is_skipped_dir_name(seg) for seg in norm_parts if seg):
        return {"ok": False, "rel_dir": norm_rel, "reason": "skipped_dir"}
    if len(norm_parts) >= 3 and norm_parts_low[0] in {_ARCHIVE_DOM.lower(), "400.archive", "400.resource"} and norm_parts_low[1] == "420.source":
        if norm_parts[2] not in CANONICAL_420_DIRECT_SUBFOLDERS:
            return {"ok": False, "rel_dir": norm_rel, "reason": "non_canonical_420_subfolder"}
        if len(norm_parts) >= 5 and norm_parts_low[1:4] == ["420.source", "420-003.media", "_inbox"]:
            return {"ok": False, "rel_dir": norm_rel, "reason": "forbidden_media_inbox_subdir"}
        if len(norm_parts) >= 4 and not (norm_parts[2] == "420-003.media" and norm_parts[3] in ("_inbox", "versions")):
            if not _has_real_content_files(RAW_ROOT / norm_rel) and not _has_real_content_files(VAULT / norm_rel):
                return {"ok": False, "rel_dir": norm_rel, "reason": "empty_ghost_subfolder"}

    dp = VAULT / norm_rel
    raw_dp = RAW_ROOT / norm_rel
    if not dp.is_dir():
        return {"ok": False, "rel_dir": norm_rel, "reason": "folder_deleted"}
    if not is_wp_dir:
        raw_dp.mkdir(parents=True, exist_ok=True)

    fname = dp.name
    # [[940.llm-wiki]] - LLM 위키
    raw_rel_dir = f"900.maintenance/940.llm-wiki/941.raw/{norm_rel}"
    ts = now_kst_iso()
    cal = today_kst_str()

    # 1. Write ,.base.<fname>.base
    base_name = f",.base.{fname}.base"
    base_path = dp / base_name
    base_rel = f"{norm_rel}/{base_name}"
    new_base_txt = _build_standard_base_text(fname, norm_rel, raw_rel_dir, top_domain)
    old_base_txt = base_path.read_text(encoding="utf-8", errors="ignore") if base_path.is_file() else ""
    base_updated = False
    if new_base_txt != old_base_txt:
        base_path.write_text(new_base_txt, encoding="utf-8", newline="\n")
        base_updated = True

    # 2. Scan direct & descendant .md files in RAW_ROOT / norm_rel (and surface deliverables for 400.Archive / 400.Archive/480.Publish)
    direct_docs: list[dict[str, Any]] = []
    desc_docs: list[dict[str, Any]] = []
    seen_logical_files: set[tuple[str, str]] = set()
    is_outbox_dir = _is_outbox_rel(norm_rel)
    outbox_binary_keys = _collect_outbox_surface_binary_keys(VAULT) if (is_outbox_dir or _is_archive_domain(norm_rel)) else set()

    if _phys_is_dir(raw_dp):
        for r_root, r_dirs, r_files in os.walk(raw_dp):
            r_dirs[:] = sorted(d for d in r_dirs if not _is_skipped_dir_name(d))
            cur_p = Path(r_root)
            cur_logical_rel = _rel_posix_no_vfs(cur_p, RAW_ROOT)
            cur_is_outbox = _is_outbox_rel(cur_logical_rel)
            for rfn in sorted(r_files):
                if rfn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                if rfn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or rfn.endswith(".base"):
                    continue
                if rfn == f"{cur_p.name}.md" or not rfn.endswith(".md") or _is_panel_stub_md_name(rfn):
                    continue
                if is_wp_dir and rfn.startswith(",.md.outbox."):
                    continue
                md_p = cur_p / rfn
                if cur_is_outbox and _is_outbox_binary_shadow_note(md_p, VAULT, outbox_binary_keys):
                    continue
                meta = _parse_md_quick(md_p)
                if cur_is_outbox and (VAULT / cur_logical_rel / rfn).is_file():
                    meta["rel_path"] = f"{cur_logical_rel}/{rfn}"
                else:
                    # [[940.llm-wiki]] - LLM 위키
                    meta["rel_path"] = f"900.maintenance/940.llm-wiki/941.raw/{cur_logical_rel}/{rfn}"
                meta["parent_rel"] = cur_logical_rel
                seen_logical_files.add((cur_logical_rel, rfn))
                if cur_logical_rel == norm_rel:
                    direct_docs.append(meta)
                else:
                    desc_docs.append(meta)

    if (_is_archive_domain(top_domain) or is_outbox_dir or is_wp_dir) and _phys_is_dir(dp):
        for s_root, s_dirs, s_files in os.walk(dp):
            s_dirs[:] = sorted(
                d
                for d in s_dirs
                if not _is_skipped_dir_name(d) and (not is_wp_dir or d not in _WORKPAPER_CACHE_SKIP_DIRS)
            )
            cur_sp = Path(s_root)
            cur_logical_rel = _rel_posix_no_vfs(cur_sp, VAULT)
            cur_is_outbox = _is_outbox_rel(cur_logical_rel)
            for sfn in sorted(s_files):
                if sfn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                if sfn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or sfn.endswith((".base", ".annot.json")):
                    continue
                sp = cur_sp / sfn
                if sfn.lower().endswith(".md"):
                    if not cur_is_outbox and not is_wp_dir:
                        continue
                    if sfn == f"{cur_sp.name}.md" or _is_panel_stub_md_name(sfn) or sfn.startswith(",.md.outbox."):
                        continue
                    if (cur_logical_rel, sfn) in seen_logical_files:
                        continue
                    meta = _parse_md_quick(sp)
                    meta["rel_path"] = f"{cur_logical_rel}/{sfn}"
                    meta["parent_rel"] = cur_logical_rel
                else:
                    if (cur_logical_rel, sfn) in seen_logical_files:
                        continue
                    meta = {
                        "name": sfn,
                        "stem": sp.stem,
                        "title": sp.stem,
                        "file_id": "",
                        "type": sp.suffix.lstrip(".") or "asset",
                        "category": top_domain,
                        "headings": [],
                        "rel_path": f"{cur_logical_rel}/{sfn}",
                        "parent_rel": cur_logical_rel,
                    }
                seen_logical_files.add((cur_logical_rel, sfn))
                if cur_logical_rel == norm_rel:
                    direct_docs.append(meta)
                else:
                    desc_docs.append(meta)

    direct_docs.sort(key=lambda x: x["name"])
    desc_docs.sort(key=lambda x: (x["parent_rel"], x["name"]))

    # Child folders
    child_folders: list[dict[str, Any]] = []
    for child_d in sorted(dp.iterdir(), key=lambda p: p.name):
        if not child_d.is_dir() or _is_skipped_dir_name(child_d.name):
            continue
        c_rel = f"{norm_rel}/{child_d.name}"
        c_count = _count_folder_deliverables(c_rel, child_d, top_domain, outbox_binary_keys)
        child_folders.append({"rel_dir": c_rel, "name": child_d.name, "total_files": c_count})

    fn_path = dp / f"{fname}.md"
    folder_note_id = ""
    if fn_path.is_file():
        fn_meta = _parse_md_quick(fn_path)
        folder_note_id = fn_meta.get("file_id", "")

    outlinks: list[tuple[str, str]] = []
    if folder_note_id:
        outlinks.append((folder_note_id, fname))
    for dm in (direct_docs or desc_docs)[:45]:
        if dm.get("file_id"):
            outlinks.append((dm["file_id"], dm["stem"]))

    wiki_hub_no_ext, sub_slug = _resolve_wiki_hub(norm_rel)
    other_bases = sorted(b.name for b in dp.glob("*.base") if b.name != base_name)

    map_name = f",.map.{fname}.md"
    map_path = dp / map_name
    map_rel = f"{norm_rel}/{map_name}"

    mlines = [
        "---",
        f'title: ",.map.{fname}"',
        "aliases:",
        f'  - "{norm_rel} 폴더 MOC (Map of Content) & Obsidian Base 뷰"',
        "type:",
        '  - "moc"',
        f'folder_path: "[[{norm_rel}/{fname}]]"',
        f"calender: {cal}",
        f"created_date: {ts}",
        f"modified_date: {ts}",
    ]
    if outlinks:
        mlines.append("ids_outlink:")
        seen_fids: set[str] = set()
        for fid, st_comment in outlinks[:50]:
            if fid in seen_fids:
                continue
            seen_fids.add(fid)
            mlines.append(f'  - "{fid}"  # {st_comment}')
    storage_loc_str = (
        f"`{norm_rel}` (표면 직접 보관 · `941.raw` 미이관)" if is_wp_dir else f"`{raw_rel_dir}`"
    )
    list_loc_hdr = norm_rel if is_wp_dir else f"941.raw/{norm_rel}"
    mlines.extend([
        "---",
        f"### 1. 개요 — [[{norm_rel}/{fname}|{fname}]] 파일 맵 & Base 대시보드",
        "",
        f"- **소속 폴더**: [[{norm_rel}/{fname}|{norm_rel}]]",
        f"- **실제 파일 보관 위치**: {storage_loc_str}",
        f"- **연결된 정제 위키 허브**: [[{wiki_hub_no_ext}|,.wiki.sub.{sub_slug}]]",
        f"- **직속 파일 수**: `{len(direct_docs)}`개 / **하위 폴더 포함 전체 파일 수**: `{len(direct_docs) + len(desc_docs)}`개",
        "",
        "### 2. Obsidian Base 동적 파일 리스트 뷰",
        "",
        f"![[{base_rel}]]",
    ])
    for ob in other_bases:
        mlines.append(f"- 추가 전용 Base 뷰: ![[{norm_rel}/{ob}]]")

    if child_folders:
        mlines.extend([
            "",
            "### 3. 하위 폴더 맵 (Subfolder Maps)",
            "",
            "| 하위 폴더 (Folder-Note) | 하위 폴더 파일 맵 | 전체 파일 수 |",
            "|:---|:---|---:|",
        ])
        for cf in child_folders:
            cf_rel = cf["rel_dir"]
            cf_name = cf["name"]
            mlines.append(
                f"| [[{cf_rel}/{cf_name}\\|{cf_name}]] | [[{cf_rel}/,.map.{cf_name}\\|,.map.{cf_name}]] | {cf['total_files']} |"
            )

    mlines.extend([
        "",
        f"### 4. 실제 파일 리스트 (`{list_loc_hdr}` 직속 `{len(direct_docs)}`개)",
        "",
    ])
    if direct_docs:
        mlines.extend([
            "| 파일 아웃링크 (클릭 시 열람) | 제목 | file_id | 유형 / 카테고리 | 대표 헤딩 |",
            "|:---|:---|:---|:---|:---|",
        ])
        for dm in direct_docs:
            fid_s = f"`{dm['file_id']}`" if dm.get("file_id") else "-"
            tc_s = f"`{dm.get('type') or 'note'}`" + (f" · `{dm['category']}`" if dm.get("category") else "")
            hd_s = " / ".join(dm.get("headings", [])[:2]).replace("|", "·")[:55] or "-"
            clean_t = dm.get("title", dm["stem"]).replace("|", "·")[:45]
            no_ext_rel = dm["rel_path"][:-3] if dm["rel_path"].endswith(".md") else dm["rel_path"]
            link_tgt = dm["file_id"] if dm.get("file_id") else no_ext_rel
            mlines.append(
                f"| [[{link_tgt}\\|{dm['name']}]] | {clean_t} | {fid_s} | {tc_s} | {hd_s} |"
            )
    else:
        mlines.append("> 직속 파일은 없으며, 아래 하위 폴더에 실제 파일들이 보관되어 있습니다.")

    if desc_docs:
        mlines.extend([
            "",
            f"### 5. 하위 폴더 소속 실제 파일 리스트 (`{len(desc_docs)}`개 중 상위 100개)",
            "",
            "| 원래 소속 폴더 | 파일 아웃링크 (클릭 시 열람) | 제목 | file_id | 유형 |",
            "|:---|:---|:---|:---|:---|",
        ])
        for dm in desc_docs[:100]:
            p_rel = dm["parent_rel"]
            p_name = Path(p_rel).name
            fid_s = f"`{dm['file_id']}`" if dm.get("file_id") else "-"
            clean_t = dm.get("title", dm["stem"]).replace("|", "·")[:45]
            no_ext_rel = dm["rel_path"][:-3] if dm["rel_path"].endswith(".md") else dm["rel_path"]
            link_tgt = dm["file_id"] if dm.get("file_id") else no_ext_rel
            mlines.append(
                f"| [[{p_rel}/,.map.{p_name}\\|{p_rel}]] | [[{link_tgt}\\|{dm['name']}]] | {clean_t} | {fid_s} | `{dm.get('type') or 'note'}` |"
            )

    new_map_txt = "\n".join(mlines) + "\n"
    old_map_txt = map_path.read_text(encoding="utf-8", errors="ignore") if map_path.is_file() else ""
    map_updated = False
    # Ignore timestamp-only diffs when checking if map changed
    def _strip_dates(s: str) -> str:
        return re.sub(r"^(?:calender|created_date|modified_date):.*$", "", s, flags=re.M)

    if _strip_dates(new_map_txt) != _strip_dates(old_map_txt):
        map_path.write_text(new_map_txt, encoding="utf-8", newline="\n")
        map_updated = True

    # 3. Update Folder-Note (<fname>.md) ensuring site-hub portal without injecting Base embeds or overview prose
    fn_updated = False
    if fn_path.is_file():
        try:
            fn_txt = fn_path.read_text(encoding="utf-8", errors="ignore")
            portal_block = (
                "<!-- site-hub-portal:start -->\n"
                "```site-hub\n"
                f"folder: {norm_rel}\n"
                f"title: {fname}\n"
                "```\n"
                "<!-- site-hub-portal:end -->"
            )
            _ = (map_rel, wiki_hub_no_ext, sub_slug, base_rel)
            work_txt = fn_txt
            if "<!-- site-hub-portal:start -->" in work_txt and "<!-- site-hub-portal:end -->" in work_txt:
                work_txt = re.sub(
                    r"<!-- site-hub-portal:start -->.*?<!-- site-hub-portal:end -->",
                    portal_block,
                    work_txt,
                    flags=re.DOTALL,
                )
            elif "```site-hub" not in work_txt:
                fm_m = re.match(r"^(---\r?\n.*?\r?\n---\r?\n)", work_txt, flags=re.DOTALL)
                if fm_m:
                    work_txt = fm_m.group(1) + "\n" + portal_block + "\n\n" + work_txt[fm_m.end():].lstrip()
                else:
                    work_txt = portal_block + "\n\n" + work_txt.lstrip()
            # Never append llm-wiki-map / Base list embeds; strip legacy Base embed if file size stays safe
            if "<!-- llm-wiki-map:start -->" in work_txt and "<!-- llm-wiki-map:end -->" in work_txt:
                stripped = re.sub(
                    r"\n*<!-- llm-wiki-map:start -->.*?<!-- llm-wiki-map:end -->\n*",
                    "\n",
                    work_txt,
                    flags=re.DOTALL,
                ).rstrip() + "\n"
                if len(stripped.encode("utf-8")) >= len(fn_txt.encode("utf-8")) * 0.6:
                    work_txt = stripped
            if work_txt != fn_txt:
                fn_path.write_text(work_txt, encoding="utf-8", newline="\n")
                fn_updated = True
        except OSError:
            pass

    return {
        "ok": True,
        "rel_dir": norm_rel,
        "direct_files": len(direct_docs),
        "descendant_files": len(desc_docs),
        "base_updated": base_updated,
        "map_updated": map_updated,
        "folder_note_updated": fn_updated,
    }


def refresh_folder_and_ancestors(rel_dir: str) -> list[dict[str, Any]]:
    norm = rel_dir.replace("\\", "/").strip("/")
    parts = norm.split("/")
    results: list[dict[str, Any]] = []
    # Refresh from deepest folder up to top domain
    for i in range(len(parts), 0, -1):
        sub_rel = "/".join(parts[:i])
        res = refresh_single_folder_map_and_base(sub_rel)
        results.append(res)
    return results


def refresh_all_maps_and_bases() -> dict[str, Any]:
    """
    100.Atlas, 200.Docket, 300.Field, 400.Archive, 400.Archive/480.Publish 전역의 모든 폴더에 대해
    ,.base.<fname>.base (및 ,.map.<fname>.md)를 표준 스키마로 일괄 갱신한다.
    (커스텀 *.base 파일 및 일반 .md 노트는 절대 이동·삭제·수정하지 않는다.)
    """
    candidate_rels: set[str] = set()
    existing_std_bases: list[tuple[Path, str, str]] = []

    for top_folder in MAP_AND_BASE_DOMAINS:
        top_path = VAULT / top_folder
        if not top_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(
                d
                for d in dirnames
                if d not in ("node_modules", "__pycache__", "917.vendor", "914-010.lance")
                and not d.startswith(".")
            )
            dp = Path(dirpath)
            rel_dir = to_vault_rel(dp)
            std_name = f",.base.{dp.name}.base"
            if std_name in filenames:
                existing_std_bases.append((dp / std_name, rel_dir, top_folder))
            if not any(_is_skipped_dir_name(seg) for seg in rel_dir.split("/") if seg) and (
                not is_exempt_rel_dir(rel_dir) or _is_workpaper_map_base_dir(rel_dir)
            ):
                candidate_rels.add(rel_dir)

    results: list[dict[str, Any]] = []
    handled_rels: set[str] = set()
    base_updated_count = 0
    map_updated_count = 0

    for rel_dir in sorted(candidate_rels, key=lambda x: (-x.count("/"), x)):
        r = refresh_single_folder_map_and_base(rel_dir)
        results.append(r)
        if r.get("ok"):
            handled_rels.add(r["rel_dir"])
            if r.get("base_updated"):
                base_updated_count += 1
            if r.get("map_updated"):
                map_updated_count += 1

    # Also upgrade pre-existing ,.base.<fname>.base files in exempt/aux folders (e.g. 222.Drafts)
    exempt_upgraded = 0
    for bpath, rel_dir, top_folder in existing_std_bases:
        norm_rel = _normalize_legacy_400_rel(rel_dir.replace("\\", "/").strip("/"))
        if norm_rel in handled_rels or not bpath.is_file():
            continue
        fname = bpath.parent.name
        # [[940.llm-wiki]] - LLM 위키
        raw_rel_dir = f"900.maintenance/940.llm-wiki/941.raw/{norm_rel}"
        new_txt = _build_standard_base_text(fname, norm_rel, raw_rel_dir, top_folder)
        old_txt = bpath.read_text(encoding="utf-8", errors="ignore")
        if new_txt != old_txt:
            bpath.write_text(new_txt, encoding="utf-8", newline="\n")
            base_updated_count += 1
            exempt_upgraded += 1

    return {
        "ok": True,
        "refreshed_folders_count": sum(1 for r in results if r.get("ok")),
        "exempt_bases_upgraded": exempt_upgraded,
        "base_updated_count": base_updated_count,
        "map_updated_count": map_updated_count,
    }


_RAW_FID_LINE_RE = re.compile(r'^file_id\s*:\s*["\']?([A-Za-z0-9_-]{8,16})["\']?\s*(?:#.*)?$', re.MULTILINE)
_RAW_RSID_LINE_RE = re.compile(r'^raw_source_id\s*:\s*["\']?([A-Za-z0-9_-]{8,16})["\']?\s*(?:#.*)?$', re.MULTILINE)


def _preserve_existing_raw_file_id(src_md: Path, dst_md: Path) -> None:
    """When overwriting an existing 941.raw .md with a newly regenerated surface .md lacking file_id or frontmatter, preserve dst's metadata."""
    if src_md.suffix.lower() != ".md" or not dst_md.is_file():
        return
    try:
        dst_txt = dst_md.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
        if not dst_txt.startswith("---"):
            return
        dst_parts = dst_txt.split("---", 2)
        if len(dst_parts) < 3:
            return
        src_txt = src_md.read_text(encoding="utf-8").replace("\r\n", "\n")
        if not src_txt.startswith("---"):
            src_md.write_text(f"---{dst_parts[1]}---\n\n{src_txt.lstrip(chr(10))}", encoding="utf-8", newline="\n")
            return
        m_dst = _RAW_FID_LINE_RE.search(dst_parts[1])
        if not m_dst:
            return
        existing_fid = m_dst.group(1)
        src_parts = src_txt.split("---", 2)
        if len(src_parts) < 3 or _RAW_FID_LINE_RE.search(src_parts[1]):
            return
        fm_body = src_parts[1].lstrip("\n")
        merged_txt = f'---\nfile_id: "{existing_fid}"\n{fm_body}---{src_parts[2]}'
        src_md.write_text(merged_txt, encoding="utf-8", newline="\n")
    except OSError:
        return


def _extract_md_body(txt: str) -> str:
    norm = txt.replace("\r\n", "\n")
    if norm.startswith("---"):
        parts = norm.split("---", 2)
        if len(parts) >= 3:
            return parts[2].strip()
    return norm.strip()


def _archive_dedup_copy(fp: Path, dedup_dir: Path | None = None, keep_source: bool = False) -> Path:
    base_dir = dedup_dir or (VAULT / ".trash" / "raw_guard_dedup" / today_kst_str())
    base_dir.mkdir(parents=True, exist_ok=True)
    stamp_ns = time.time_ns()
    dst = base_dir / f"{fp.stem}.{stamp_ns}{fp.suffix}"
    if keep_source:
        shutil.copy2(str(fp), str(dst))
    else:
        os.replace(str(fp), str(dst))
    return dst


def _resolve_surface_to_raw_collision(
    src_fp: Path,
    dst_fp: Path,
    dedup_dir: Path | None = None,
) -> str:
    """
    Losslessly migrate `src_fp` (surface) -> `dst_fp` (941.raw):
      - If `dst_fp` does not exist: move `src_fp` -> `dst_fp`.
      - If identical text: remove redundant `src_fp`, keep `dst_fp`.
      - If `dst_fp` already has identical or richer/newer body: keep `dst_fp` intact and archive `src_fp` to `.trash/raw_guard_dedup`.
      - If `src_fp` has strictly richer/newer body: preserve `dst_fp` `file_id`, archive old `dst_fp` to `.trash/raw_guard_dedup`, and promote `src_fp` -> `dst_fp`.
    """
    dst_fp.parent.mkdir(parents=True, exist_ok=True)
    if not dst_fp.is_file():
        os.replace(str(src_fp), str(dst_fp))
        return "moved_to_raw"

    if src_fp.suffix.lower() != ".md":
        if src_fp.stat().st_size >= dst_fp.stat().st_size:
            _archive_dedup_copy(dst_fp, dedup_dir=dedup_dir, keep_source=True)
            os.replace(str(src_fp), str(dst_fp))
            return "replaced_raw_binary"
        _archive_dedup_copy(src_fp, dedup_dir=dedup_dir, keep_source=False)
        return "kept_raw_binary"

    src_txt = src_fp.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    dst_txt = dst_fp.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if src_txt == dst_txt:
        _archive_dedup_copy(src_fp, dedup_dir=dedup_dir, keep_source=False)
        return "kept_raw_identical_archived_surface"

    src_body = _extract_md_body(src_txt)
    dst_body = _extract_md_body(dst_txt)
    if src_body == dst_body:
        _archive_dedup_copy(src_fp, dedup_dir=dedup_dir, keep_source=False)
        return "kept_raw_identical_body_archived_surface"

    src_richer = (len(src_body) > len(dst_body) + 16) or (
        len(src_body) >= len(dst_body) and src_fp.stat().st_mtime_ns > dst_fp.stat().st_mtime_ns
    )
    if src_richer:
        _preserve_existing_raw_file_id(src_fp, dst_fp)
        _archive_dedup_copy(dst_fp, dedup_dir=dedup_dir, keep_source=True)
        os.replace(str(src_fp), str(dst_fp))
        return "promoted_richer_surface_archived_old_raw"

    _archive_dedup_copy(src_fp, dedup_dir=dedup_dir, keep_source=False)
    return "kept_raw_archived_surface"


def _load_mobile_governor() -> Any | None:
    gov_py = Path(__file__).resolve().parent / ",.code-harness.mobile-sync-governor.py"
    if not gov_py.is_file():
        return None
    mod = sys.modules.get("mobile_sync_governor")
    if mod is not None and hasattr(mod, "enqueue_syncthing_paths"):
        return mod
    try:
        spec = importlib.util.spec_from_file_location("mobile_sync_governor", str(gov_py))
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            sys.modules["mobile_sync_governor"] = mod
            spec.loader.exec_module(mod)
            return mod
    except Exception:
        return None
    return None


def _enqueue_syncthing_dirs(rel_dirs: set[str] | list[str]) -> None:
    if not rel_dirs:
        return
    gov = _load_mobile_governor()
    if gov is None or not hasattr(gov, "enqueue_syncthing_paths"):
        return
    expanded: list[str] = []
    for rd in rel_dirs:
        clean = rd.replace("\\", "/").strip("/")
        if not clean:
            continue
        expanded.append(clean)
        # [[900.maintenance]] - 유지보수 시스템
        if not clean.startswith("900.maintenance/"):
            # [[940.llm-wiki]] - LLM 위키
            expanded.append(f"900.maintenance/940.llm-wiki/941.raw/{clean}")
    try:
        gov.enqueue_syncthing_paths(expanded)
    except Exception:
        pass


def _tick_syncthing_governor_queue() -> None:
    gov = _load_mobile_governor()
    if gov is None or not hasattr(gov, "flush_syncthing_scan_queue_if_quiescent"):
        return
    try:
        gov.flush_syncthing_scan_queue_if_quiescent(force_now=False, dry_run=False)
    except Exception:
        pass


def _copy_outbox_md_to_raw(fp: Path, dst: Path) -> None:
    """Copy surface 400.Archive/480.Publish .md to 941.raw/400.Archive/480.Publish rewriting file_id -> raw_source_id and preserving dst frontmatter if fp lacks one."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_txt = fp.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    dst_fm = ""
    if dst.is_file():
        dst_txt = dst.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
        if dst_txt.startswith("---"):
            dst_parts = dst_txt.split("---", 2)
            if len(dst_parts) >= 3:
                dst_fm = dst_parts[1]

    if src_txt.startswith("---"):
        src_parts = src_txt.split("---", 2)
        if len(src_parts) >= 3:
            safe_fm = re.sub(r"^file_id\s*:\s*", "raw_source_id: ", src_parts[1], count=1, flags=re.MULTILINE)
            if not _RAW_RSID_LINE_RE.search(safe_fm) and dst_fm:
                m_prev = _RAW_RSID_LINE_RE.search(dst_fm) or _RAW_FID_LINE_RE.search(dst_fm)
                if m_prev:
                    safe_fm = f'\nraw_source_id: "{m_prev.group(1)}"\n' + safe_fm.lstrip("\n")
            dst.write_text(f"---{safe_fm}---{src_parts[2]}", encoding="utf-8", newline="\n")
            return

    if dst_fm:
        dst.write_text(f"---{dst_fm}---\n\n{src_txt.lstrip(chr(10))}", encoding="utf-8", newline="\n")
        return

    dst.write_text(src_txt, encoding="utf-8", newline="\n")


def _register_moved_md(dst_path: Path) -> None:
    # [[910.codey]] - 코드 인프라
    reg_py = VAULT / "900.maintenance/910.codey/912.vein/912-001.py/,.py.registry.register-path.py"
    if not reg_py.is_file():
        return
    try:
        subprocess.run(
            [sys.executable, "-X", "utf8", str(reg_py), "--path", str(dst_path)],
            cwd=str(VAULT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
    except Exception:
        pass


def _coerce_rel_dir_str(rel_dir: str | Path) -> str:
    """Safely converts `str | Path` (relative or under VAULT/RAW_ROOT) into a POSIX vault-relative string."""
    if isinstance(rel_dir, Path):
        p = rel_dir
        if p.is_absolute():
            p_res = p.resolve()
            raw_res = RAW_ROOT.resolve()
            vault_res = VAULT.resolve()
            if p_res == raw_res or raw_res in p_res.parents:
                raw_str = p_res.relative_to(raw_res).as_posix()
            elif p_res == vault_res or vault_res in p_res.parents:
                raw_str = p_res.relative_to(vault_res).as_posix()
            else:
                raw_str = p.as_posix()
        else:
            raw_str = p.as_posix()
    else:
        raw_str = str(rel_dir)
    cleaned = raw_str.replace("\\", "/").strip("/")
    # [[940.llm-wiki]] - LLM 위키
    raw_prefix = "900.maintenance/940.llm-wiki/941.raw/"
    if cleaned.startswith(raw_prefix):
        cleaned = cleaned[len(raw_prefix) :]
    return cleaned


def _should_copy_outbox_md(fp: Path, dst: Path) -> bool:
    if not dst.is_file():
        return True
    try:
        src_st = fp.stat()
        dst_st = dst.stat()
        if dst_st.st_size == 0 and src_st.st_size > 0:
            return True
        return src_st.st_mtime_ns > dst_st.st_mtime_ns
    except OSError:
        return False


def evict_raw_workpaper_md_to_surface(
    vault_root: Path | None = None,
    raw_root: Path | None = None,
    *,
    register: bool = True,
) -> list[dict[str, str]]:
    """
    `200.Docket/220.Work/222.Drafts` (및 구 `200.plan/220.tasks/221.workpaper`)는 `941.raw` 이관 면제(표면 직접 보관) 영역이므로,
    실수로 `941.raw/200.Docket/220.Work/222.Drafts/<project>/`에 들어간 학습·과제 `.md` 노트를
    즉시 표면 `200.Docket/220.Work/222.Drafts/<project>/`로 역복원하고, 불필요한 `,.md.outbox.*` 스텁은 격리한다.
    """
    v_root = vault_root or VAULT
    r_root = raw_root or RAW_ROOT
    restored: list[dict[str, str]] = []
    dedup_base = v_root / ".trash" / "raw_guard_dedup" / today_kst_str()

    for pfx in RAW_EXEMPT_PREFIXES:
        raw_wp_top = r_root / pfx
        if not raw_wp_top.is_dir():
            continue
        # Only restore project subdirectories (`222.Drafts/<project>`), leaving legacy top-level archived notes untouched
        for dirpath, dirnames, filenames in os.walk(raw_wp_top):
            dirnames[:] = sorted(d for d in dirnames if not _is_skipped_dir_name(d))
            rp = Path(dirpath)
            rel_sub = rp.resolve().relative_to(r_root.resolve()).as_posix()
            if rel_sub.lower() in _WORKPAPER_ACTIVE_DIRS:
                continue
            surf_dp = v_root / rel_sub
            for fn in sorted(filenames):
                if fn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                fp = rp / fn
                if not fp.is_file():
                    continue
                if fn == f"{rp.name}.md" or fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")):
                    continue
                if fn.startswith(",.md.outbox.") or _is_panel_stub_md_name(fn):
                    _archive_dedup_copy(fp, dedup_dir=dedup_base, keep_source=False)
                    continue
                surf_dp.mkdir(parents=True, exist_ok=True)
                dst_surf = surf_dp / fn
                act = _resolve_surface_to_raw_collision(fp, dst_surf, dedup_dir=dedup_base)
                restored.append({"from": f"941.raw/{rel_sub}/{fn}", "to": f"{rel_sub}/{fn}", "action": act})
                if register and dst_surf.suffix.lower() == ".md" and dst_surf.is_file():
                    _register_moved_md(dst_surf)
    return restored


def relocate_and_refresh_folder(rel_dir: str | Path) -> dict[str, Any]:
    """
    단일 폴더(rel_dir)에 대해서만 표면 일반 .md → 941.raw/<rel_dir> 즉시 이관(100~400) 또는
    복사(400.Archive/480.Publish) 및 해당 폴더·상위 폴더의 ,.base / ,.map / 폴더노트만 정밀 갱신한다 (<25ms).
    """
    norm_rel = _normalize_legacy_400_rel(_coerce_rel_dir_str(rel_dir))
    if is_exempt_rel_dir(norm_rel):
        evict_raw_workpaper_md_to_surface()
    top_folder = norm_rel.split("/")[0] if norm_rel else ""
    dp = VAULT / norm_rel
    moved_files: list[dict[str, str]] = []
    copied_files: list[dict[str, str]] = []
    norm_parts = [seg for seg in norm_rel.split("/") if seg]

    is_outbox_dir = _is_outbox_rel(norm_rel)
    if (
        dp.is_dir()
        and not is_exempt_rel_dir(norm_rel)
        and not any(_is_skipped_dir_name(seg) for seg in norm_parts)
        and (top_folder.lower() in _GUARDED_DOMAINS_LOW or is_outbox_dir)
    ):
        for fp in sorted(dp.iterdir()):
            if not fp.is_file():
                continue
            fn = fp.name
            if is_surface_allowed_file(dp, fp, top_folder):
                continue
            if _is_panel_stub_md_name(fn):
                _quarantine_path_atomic(fp, "surf_panel_stub")
                continue
            dst = RAW_ROOT / norm_rel / fn
            if is_outbox_dir:
                if fn.startswith(",.md.outbox."):
                    continue
                if _should_copy_outbox_md(fp, dst):
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        _copy_outbox_md_to_raw(fp, dst)
                        copied_files.append({
                            "from": f"{norm_rel}/{fn}",
                            # [[940.llm-wiki]] - LLM 위키
                            "to": f"900.maintenance/940.llm-wiki/941.raw/{norm_rel}/{fn}",
                        })
                        if fp.suffix.lower() == ".md":
                            _register_moved_md(fp)
                    except OSError:
                        continue
            elif top_folder.lower() in _GUARDED_DOMAINS_LOW:
                dst.parent.mkdir(parents=True, exist_ok=True)
                try:
                    act = _resolve_surface_to_raw_collision(fp, dst)
                    moved_files.append({
                        "from": f"{norm_rel}/{fn}",
                        # [[940.llm-wiki]] - LLM 위키
                        "to": f"900.maintenance/940.llm-wiki/941.raw/{norm_rel}/{fn}",
                        "action": act,
                    })
                    if dst.suffix.lower() == ".md":
                        _register_moved_md(dst)
                except OSError:
                    continue

    refreshed = refresh_folder_and_ancestors(norm_rel)
    if moved_files or copied_files:
        _enqueue_syncthing_dirs([norm_rel])
    return {
        "ok": True,
        "rel_dir": norm_rel,
        "moved_count": len(moved_files),
        "moved_files": moved_files,
        "copied_count": len(copied_files),
        "copied_files": copied_files,
        "refreshed": refreshed,
    }


def _patch_file_id_cache_moves(moved_files: list[dict[str, str]]) -> None:
    """Update moved paths in-place atomically inside .file-id-index.cache.json (never unlink full cache)."""
    if not moved_files or not FILE_ID_CACHE.is_file():
        return
    remap = {
        m["from"].replace("\\", "/").strip("/"): m["to"].replace("\\", "/").strip("/")
        for m in moved_files
        if m.get("from") and m.get("to")
    }
    if not remap:
        return
    try:
        data = json.loads(FILE_ID_CACHE.read_text(encoding="utf-8"))
        idx = data.get("index") if isinstance(data, dict) else None
        if not isinstance(idx, dict):
            return
        changed = False
        for fid, rel in list(idx.items()):
            norm_rel = str(rel).replace("\\", "/").strip("/")
            if norm_rel in remap:
                idx[fid] = remap[norm_rel]
                changed = True
        if changed:
            tmp = FILE_ID_CACHE.with_name(f".file-id-index.cache.{os.getpid()}.rg.tmp")
            tmp.write_text(json.dumps({"index": idx}, ensure_ascii=False, sort_keys=True), encoding="utf-8", newline="\n")
            for attempt in range(4):
                try:
                    os.replace(tmp, FILE_ID_CACHE)
                    break
                except PermissionError:
                    if attempt == 3:
                        tmp.unlink(missing_ok=True)
                    else:
                        time.sleep(0.015 * (attempt + 1))
    except Exception:
        pass


def _write_state_atomic(state: dict[str, Any]) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_name(f",.state.code-harness.raw-guard.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for attempt in range(4):
        try:
            os.replace(tmp, STATE_PATH)
            break
        except PermissionError:
            if attempt == 3:
                tmp.unlink(missing_ok=True)
            else:
                time.sleep(0.015 * (attempt + 1))


def relocate_and_refresh_all(extra_refresh_dirs: list[str] | None = None) -> dict[str, Any]:
    """
    100.Atlas, 200.Docket, 300.Field, 400.Archive 전체를 스캔하여
    표면에 잘못 생성된 일반 .md 파일을 즉시 941.raw/<상대경로>로 이동시키고,
    이동이 발생한 폴더 및 extra_refresh_dirs의 ,.base / ,.map / 폴더노트를 즉시 코드로 갱신한다.
    """
    moved_files: list[dict[str, str]] = []
    affected_rel_dirs: set[str] = set(extra_refresh_dirs or [])

    wp_restored = evict_raw_workpaper_md_to_surface()
    for rec in wp_restored:
        to_parent = str(Path(rec["to"]).parent).replace("\\", "/")
        if to_parent and to_parent != ".":
            affected_rel_dirs.add(to_parent)

    dedup_actions = deduplicate_420_source_folders()
    if dedup_actions:
        # [[400.Archive]] - 원본 소스 아카이브 (source)
        affected_rel_dirs.add(f"{_ARCHIVE_DOM}/420.source")
        for sub in CANONICAL_420_DIRECT_SUBFOLDERS:
            # [[400.Archive]] - 원본 소스 아카이브 (source)
            affected_rel_dirs.add(f"{_ARCHIVE_DOM}/420.source/{sub}")
        for act in dedup_actions:
            if act.get("to"):
                affected_rel_dirs.add(act["to"])

    try:
        healer_py = Path(__file__).resolve().parent / ",.code-harness.mobile-folder-healer.py"
        if healer_py.is_file():
            import importlib.util as _ilu
            _spec = _ilu.spec_from_file_location("mobile_folder_healer", healer_py)
            if _spec and _spec.loader:
                _mod = _ilu.module_from_spec(_spec)
                sys.modules[_spec.name] = _mod
                _spec.loader.exec_module(_mod)
                _mod.heal_mobile_and_local_retired_folders(skip_backup=True)
        gov_py = Path(__file__).resolve().parent / ",.code-harness.mobile-sync-governor.py"
        if gov_py.is_file():
            import importlib.util as _ilu2
            _gspec = _ilu2.spec_from_file_location("mobile_sync_governor", gov_py)
            if _gspec and _gspec.loader:
                _gmod = _ilu2.module_from_spec(_gspec)
                sys.modules[_gspec.name] = _gmod
                _gspec.loader.exec_module(_gmod)
                _gmod.ensure_mobile_sync_self_care(vault=VAULT)
    except Exception:
        pass

    for top_folder in GUARDED_DOMAINS:
        top_path = VAULT / top_folder
        if not top_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(
                d for d in dirnames if not _is_skipped_dir_name(d)
            )
            dp = Path(dirpath)
            rel_dir = to_vault_rel(dp)
            if is_exempt_rel_dir(rel_dir) or _is_outbox_rel(rel_dir):
                dirnames[:] = []
                continue
            target_rel_dir = _normalize_legacy_400_rel(rel_dir)

            for fn in sorted(filenames):
                fp = dp / fn
                if not fp.is_file():
                    continue
                fn_low = fn.lower()
                if " (conflict " in fn_low or ".sync-conflict-" in fn_low:
                    clean_fn = re.sub(r" \(conflict [^)]+\)", "", fn)
                    clean_fn = re.sub(r"\.sync-conflict-[^.]+", "", clean_fn)
                    clean_fp = dp / clean_fn
                    try:
                        if clean_fn != fn and (not clean_fp.is_file() or clean_fp.stat().st_size == 0) and fp.stat().st_size > 0:
                            fp.replace(clean_fp)
                            fp = clean_fp
                            fn = clean_fn
                            fn_low = fn.lower()
                        else:
                            q_dst = VAULT / ".trash" / "bilge_conflicts" / rel_dir / fn
                            q_dst.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(fp), str(q_dst))
                            continue
                    except OSError:
                        continue

                if is_surface_allowed_file(dp, fp, top_folder):
                    continue

                # Never move raw-asset panel stub .md files (*.ext.md) to 941.raw; quarantine them instead
                if fp.suffix.lower() == ".md" and Path(fn[:-3]).suffix.lower() in (
                    ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf",
                    ".jpg", ".jpeg", ".png", ".m", ".py", ".txt", ".html",
                    ".ipynb", ".log", ".json", ".bak", ".csv", ".xlsx", ".zip",
                    ".m4a", ".wav", ".stl", ".hwp",
                ):
                    _quarantine_path_atomic(fp, "surf_panel_stub")
                    continue

                dst = RAW_ROOT / target_rel_dir / fn
                dst.parent.mkdir(parents=True, exist_ok=True)
                try:
                    act = _resolve_surface_to_raw_collision(fp, dst)

                    moved_files.append({
                        "from": f"{rel_dir}/{fn}",
                        # [[940.llm-wiki]] - LLM 위키
                        "to": f"900.maintenance/940.llm-wiki/941.raw/{target_rel_dir}/{fn}",
                        "action": act,
                    })
                    affected_rel_dirs.add(target_rel_dir)
                    if dst.suffix.lower() == ".md":
                        _register_moved_md(dst)
                except OSError:
                    continue

    # 400.Archive/480.Publish copy semantics + missing map/base bootstrap:
    # Surface deliverables (including .md in 481-010.md) stay on surface; regular .md files are copied to 941.raw if missing/newer.
    outbox_top = VAULT / OUTBOX_REL_ROOT
    if not outbox_top.is_dir():
        legacy_ob = VAULT / "400.resource" / "480.outbox"
        if legacy_ob.is_dir():
            outbox_top = legacy_ob
    copied_outbox_files: list[dict[str, str]] = []
    if outbox_top.is_dir():
        force_outbox_subtrees = [
            ed.replace("\\", "/").strip("/")
            for ed in (extra_refresh_dirs or [])
            if _is_outbox_rel(ed)
        ]
        for dirpath, dirnames, filenames in os.walk(outbox_top):
            dirnames[:] = sorted(d for d in dirnames if not _is_skipped_dir_name(d))
            dp = Path(dirpath)
            rel_dir = to_vault_rel(dp)
            if is_exempt_rel_dir(rel_dir):
                dirnames[:] = []
                continue
            if not (dp / f",.map.{dp.name}.md").is_file() or not (dp / f",.base.{dp.name}.base").is_file():
                affected_rel_dirs.add(rel_dir)
            elif any(rel_dir == pfx or rel_dir.startswith(pfx + "/") for pfx in force_outbox_subtrees):
                affected_rel_dirs.add(rel_dir)

            for fn in sorted(filenames):
                fp = dp / fn
                if not fp.is_file():
                    continue
                if is_surface_allowed_file(dp, fp, _ARCHIVE_DOM):
                    continue
                if _is_panel_stub_md_name(fn):
                    _quarantine_path_atomic(fp, "surf_panel_stub")
                    affected_rel_dirs.add(rel_dir)
                    continue
                if fn.startswith(",.md.outbox."):
                    continue
                dst = RAW_ROOT / rel_dir / fn
                if _should_copy_outbox_md(fp, dst):
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        _copy_outbox_md_to_raw(fp, dst)
                        copied_outbox_files.append({
                            "from": f"{rel_dir}/{fn}",
                            # [[940.llm-wiki]] - LLM 위키
                            "to": f"900.maintenance/940.llm-wiki/941.raw/{rel_dir}/{fn}",
                        })
                        affected_rel_dirs.add(rel_dir)
                        if fp.suffix.lower() == ".md":
                            _register_moved_md(fp)
                    except OSError:
                        continue

    # Enforce strict rule: 941.raw across ALL domains must NEVER contain non-MD material files,
    # raw-asset panel stub .md files, or surface-only ,.map.*/,.base.* files!
    for raw_clean_dom in GUARDED_DOMAINS:
        raw_dom_p = RAW_ROOT / raw_clean_dom
        if not _phys_is_dir(raw_dom_p):
            continue
        for r_dp, r_dirs, r_files in os.walk(raw_dom_p):
            r_dirs[:] = [d for d in r_dirs if not _is_skipped_dir_name(d)]
            rdp = Path(r_dp)
            rel_from_raw = _rel_posix_no_vfs(rdp, RAW_ROOT)
            norm_rel_from_raw = _normalize_legacy_400_rel(rel_from_raw)
            for rfn in list(r_files):
                if rfn in (".gitkeep", "desktop.ini", ".stignore"):
                    continue
                rfp = rdp / rfn
                if not rfp.is_file():
                    continue
                if rfn.lower().endswith(".md"):
                    if rfn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")):
                        _quarantine_path_atomic(rfp, "raw_misplaced_map")
                        affected_rel_dirs.add(norm_rel_from_raw)
                        continue
                    if rfn == f"{rdp.name}.md":
                        continue
                    if Path(rfn[:-3]).suffix.lower() in (
                        ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf",
                        ".jpg", ".jpeg", ".png", ".m", ".py", ".txt", ".html",
                        ".ipynb", ".log", ".json", ".bak", ".csv", ".xlsx", ".zip",
                        ".m4a", ".wav", ".stl", ".hwp",
                    ):
                        _quarantine_path_atomic(rfp, "raw_panel_stub")
                        affected_rel_dirs.add(norm_rel_from_raw)
                    continue
                # Non-MD material file inside 941.raw: Only-Copy verified surface transfer, then quarantine/evict from 941.raw
                surf_dst = VAULT / norm_rel_from_raw / rfn
                try:
                    src_sz = rfp.stat().st_size
                    if not surf_dst.is_file() or (surf_dst.stat().st_size == 0 and src_sz > 0):
                        surf_dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(str(rfp), str(surf_dst))
                    _quarantine_path_atomic(rfp, "raw_non_md_evicted")
                    affected_rel_dirs.add(norm_rel_from_raw)
                except OSError:
                    pass

    if moved_files:
        _patch_file_id_cache_moves(moved_files)

    refreshed_folders: list[dict[str, Any]] = []
    seen_refreshed: set[str] = set()
    for rel_dir in sorted(affected_rel_dirs, key=lambda x: (-x.count("/"), x)):
        parts = rel_dir.replace("\\", "/").strip("/").split("/")
        for i in range(len(parts), 0, -1):
            sub_rel = "/".join(parts[:i])
            if sub_rel in seen_refreshed:
                continue
            seen_refreshed.add(sub_rel)
            refreshed_folders.append(refresh_single_folder_map_and_base(sub_rel))

    if moved_files or copied_outbox_files or affected_rel_dirs:
        _enqueue_syncthing_dirs(affected_rel_dirs)

    state = {
        "ok": True,
        "synced_at": now_kst_iso(),
        "watcher_pid": get_running_watcher_pid(),
        "moved_count": len(moved_files),
        "moved_files": moved_files,
        "copied_count": len(copied_outbox_files),
        "copied_files": copied_outbox_files,
        "refreshed_folders_count": len(refreshed_folders),
        "refreshed_folders": refreshed_folders,
    }
    _write_state_atomic(state)
    return state


def _load_vault_accel() -> Any | None:
    if os.environ.get("VAULT_NO_RUST", "").strip() == "1":
        return None
    rt_dir = VAULT / "900.maintenance" / "910.codey" / "914.data" / "_runtime" / "vault-rs"
    if not rt_dir.is_dir() or not any(
        rt_dir.glob(pat) for pat in ("vault_accel*.pyd", "vault_accel*.so", "vault_accel*.dylib")
    ):
        return None
    rt_str = str(rt_dir)
    if rt_str not in sys.path:
        sys.path.insert(0, rt_str)
    try:
        import vault_accel  # type: ignore

        return vault_accel
    except Exception:
        return None


def _compute_raw_and_surface_fingerprint() -> tuple[dict[str, tuple[int, int]], set[str]]:
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "compute_raw_guard_fingerprint"):
        try:
            fp_dict, strays_list = accel.compute_raw_guard_fingerprint(str(VAULT))
            return fp_dict, set(strays_list)
        except Exception:
            pass

    folder_fp: dict[str, tuple[int, int]] = {}
    stray_dirs: set[str] = set()

    for top_folder in MAP_AND_BASE_DOMAINS:
        top_path = VAULT / top_folder
        if top_folder in GUARDED_DOMAINS and top_path.is_dir():
            for dirpath, dirnames, filenames in os.walk(top_path):
                dirnames[:] = [d for d in dirnames if not _is_skipped_dir_name(d)]
                dp = Path(dirpath)
                rel_dir = to_vault_rel(dp)
                if is_exempt_rel_dir(rel_dir) or _is_outbox_rel(rel_dir):
                    dirnames[:] = []
                    continue
                for fn in filenames:
                    fp = dp / fn
                    if fp.is_file() and not is_surface_allowed_file(dp, fp, top_folder):
                        stray_dirs.add(rel_dir)
                        break

        raw_top = RAW_ROOT / top_folder
        if _phys_is_dir(raw_top):
            for dirpath, dirnames, filenames in os.walk(raw_top):
                dirnames[:] = [d for d in dirnames if not _is_skipped_dir_name(d)]
                rdp = Path(dirpath)
                rel_dir = _rel_posix_no_vfs(rdp, RAW_ROOT)
                md_count = 0
                max_mt = 0
                for fn in filenames:
                    if not fn.endswith(".md"):
                        continue
                    try:
                        st = (rdp / fn).stat()
                        md_count += 1
                        if st.st_mtime_ns > max_mt:
                            max_mt = st.st_mtime_ns
                    except OSError:
                        continue
                folder_fp[rel_dir] = (md_count, max_mt)

        if _is_archive_domain(top_folder):
            outbox_fp_top = VAULT / OUTBOX_REL_ROOT
            if outbox_fp_top.is_dir():
                for dirpath, dirnames, filenames in os.walk(outbox_fp_top):
                    dirnames[:] = [d for d in dirnames if not _is_skipped_dir_name(d)]
                    dp = Path(dirpath)
                    rel_dir = to_vault_rel(dp)
                    prev_cnt, prev_mt = folder_fp.get(rel_dir, (0, 0))
                    s_cnt = 0
                    s_mt = prev_mt
                    for fn in filenames:
                        if fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or fn.endswith(".base"):
                            continue
                        if fn in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "README.md", "SKILL.md", f"{dp.name}.md"):
                            continue
                        try:
                            st = (dp / fn).stat()
                            s_cnt += 1
                            if st.st_mtime_ns > s_mt:
                                s_mt = st.st_mtime_ns
                        except OSError:
                            continue
                    folder_fp[rel_dir] = (prev_cnt + s_cnt, s_mt)

    return folder_fp, stray_dirs


def _enforce_bg_priority() -> None:
    ft_py = Path(__file__).resolve().parent / ",.code-harness.fault-tolerance.py"
    try:
        mod = sys.modules.get("code_harness_fault_tolerance") or sys.modules.get("fault_tolerance")
        if mod is None and ft_py.is_file():
            spec = importlib.util.spec_from_file_location("code_harness_fault_tolerance", str(ft_py))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules["code_harness_fault_tolerance"] = mod
                spec.loader.exec_module(mod)
        if mod is not None and hasattr(mod, "enforce_background_low_priority"):
            mod.enforce_background_low_priority(protect_interactive=False)
    except Exception:
        pass


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(int(pid), 0)
            return True
        except PermissionError:
            return True
        except (ProcessLookupError, OSError, ValueError):
            return False
    try:
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if handle:
            code = ctypes.c_ulong(0)
            ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(handle)
            if ok and code.value == 259:  # STILL_ACTIVE
                return True
    except Exception:
        pass
    try:
        res = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        out = res.stdout or ""
        return str(pid) in out and ("python" in out.lower())
    except Exception:
        return False


def get_running_watcher_pid() -> int | None:
    if not LOCK_PATH.is_file():
        return None
    try:
        pid = int(LOCK_PATH.read_text(encoding="utf-8").strip())
    except Exception:
        return None
    return pid if _is_pid_running(pid) else None


def _map_fs_path_to_target_rel_dir(raw_fs_path: str) -> str | None:
    """Convert a filesystem event path into a vault-relative logical folder (ignoring structural/log self-writes)."""
    try:
        p = Path(raw_fs_path)
    except Exception:
        return None
    name = p.name
    if not name or name.endswith((".tmp", ".lock", ".base", ".pyc")):
        return None
    if name in (".gitkeep", "desktop.ini", ".stignore", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "GROK.md"):
        return None
    if name.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.", ",.raw.list.")):
        return None
    parent_dir = p.parent
    if name == f"{parent_dir.name}.md":
        return None

    norm_p = raw_fs_path.replace("\\", "/")
    raw_posix = RAW_ROOT.as_posix()
    vault_posix = VAULT.as_posix()
    if norm_p.lower().startswith(raw_posix.lower() + "/"):
        rel_in_raw = norm_p[len(raw_posix) + 1 :]
        rel_dir = str(Path(rel_in_raw).parent.as_posix())
    elif norm_p.lower().startswith(vault_posix.lower() + "/"):
        rel_in_v = norm_p[len(vault_posix) + 1 :]
        rel_dir = str(Path(rel_in_v).parent.as_posix())
    else:
        return None

    if not rel_dir or rel_dir == ".":
        return None
    parts = [s for s in rel_dir.split("/") if s]
    if not parts or parts[0].lower() not in _GUARDED_DOMAINS_LOW:
        return None
    if any(_is_skipped_dir_name(seg) for seg in parts):
        return None
    return rel_dir


def run_watch_loop(interval: float = 2.0) -> int:
    _enforce_bg_priority()
    existing = get_running_watcher_pid()
    if existing and existing != os.getpid():
        print(f"[SKIP] raw-guard watcher already running (PID={existing})")
        return 0

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8", newline="\n")
    observer = None
    try:
        relocate_and_refresh_all()

        # Prefer zero-CPU OS kernel event-driven watcher (ReadDirectoryChangesW via watchdog)
        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer

            dirty_lock = ctypes.py_object  # dummy ref keepalive
            _ = dirty_lock
            import threading as _th

            lock = _th.Lock()
            dirty_dirs: set[str] = set()
            last_evt_ts = [0.0]

            class _RawGuardHandler(FileSystemEventHandler):
                def _record(self, path_str: str) -> None:
                    rel_d = _map_fs_path_to_target_rel_dir(path_str)
                    if rel_d:
                        with lock:
                            dirty_dirs.add(rel_d)
                            last_evt_ts[0] = time.monotonic()

                def on_created(self, event: Any) -> None:
                    if not event.is_directory:
                        self._record(str(event.src_path))

                def on_modified(self, event: Any) -> None:
                    if not event.is_directory:
                        self._record(str(event.src_path))

                def on_moved(self, event: Any) -> None:
                    if not event.is_directory:
                        self._record(str(event.src_path))
                        self._record(str(getattr(event, "dest_path", "")))

                def on_deleted(self, event: Any) -> None:
                    if not event.is_directory:
                        self._record(str(event.src_path))

            handler = _RawGuardHandler()
            observer = Observer()
            for dom in MAP_AND_BASE_DOMAINS:
                surf_root = VAULT / dom
                if surf_root.is_dir():
                    observer.schedule(handler, str(surf_root), recursive=True)
                raw_dom = RAW_ROOT / dom
                if _phys_is_dir(raw_dom):
                    observer.schedule(handler, str(raw_dom), recursive=True)
            observer.start()

            last_full_sweep = time.monotonic()
            last_gov_tick = time.monotonic()
            while True:
                time.sleep(0.5)
                now_m = time.monotonic()
                batch: list[str] = []
                with lock:
                    if dirty_dirs and (now_m - last_evt_ts[0]) >= 0.85:
                        batch = sorted(dirty_dirs)
                        dirty_dirs.clear()

                if batch:
                    all_moved: list[dict[str, str]] = []
                    for rel_d in batch:
                        try:
                            r = relocate_and_refresh_folder(rel_d)
                            if r.get("moved_files"):
                                all_moved.extend(r["moved_files"])
                        except Exception:
                            pass
                    if all_moved:
                        _patch_file_id_cache_moves(all_moved)
                elif (now_m - last_gov_tick) >= 12.0:
                    last_gov_tick = now_m
                    _tick_syncthing_governor_queue()

                # Low-frequency integrity sweep once every 25 minutes
                if (now_m - last_full_sweep) >= 1500.0:
                    last_full_sweep = now_m
                    relocate_and_refresh_all()
        except ImportError:
            # Fallback polling loop (throttled to >=15s to prevent stat storms)
            last_fp, _ = _compute_raw_and_surface_fingerprint()
            idle_ticks = 0
            while True:
                time.sleep(max(15.0, interval))
                cur_fp, stray_dirs = _compute_raw_and_surface_fingerprint()
                changed_raw_dirs = [
                    k for k, v in cur_fp.items() if last_fp.get(k) != v
                ]
                if stray_dirs or changed_raw_dirs:
                    idle_ticks = 0
                    relocate_and_refresh_all(extra_refresh_dirs=list(set(changed_raw_dirs) | stray_dirs))
                    last_fp, _ = _compute_raw_and_surface_fingerprint()
                else:
                    idle_ticks += 1
                    if idle_ticks >= 2:
                        idle_ticks = 0
                        _tick_syncthing_governor_queue()
    except KeyboardInterrupt:
        pass
    finally:
        if observer is not None:
            try:
                observer.stop()
                observer.join(timeout=3.0)
            except Exception:
                pass
        try:
            if LOCK_PATH.is_file() and LOCK_PATH.read_text(encoding="utf-8").strip() == str(os.getpid()):
                LOCK_PATH.unlink()
        except OSError:
            pass
    return 0


def _record_watcher_pid_in_state(pid: int | None) -> None:
    if not pid or not STATE_PATH.is_file():
        return
    try:
        st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(st, dict):
            st["watcher_pid"] = pid
            _write_state_atomic(st)
    except Exception:
        pass


def _is_go_vault_hub_supervising_raw_guard() -> bool:
    """Return True if Go vault-hub.exe (127.0.0.1:17940) is live with raw-guard watcher enabled."""
    if os.environ.get("VAULT_NO_GO_HUB", "").strip().lower() in ("1", "true", "yes"):
        return False
    import urllib.request

    try:
        with urllib.request.urlopen("http://127.0.0.1:17940/watchers", timeout=1.0) as resp:
            if int(getattr(resp, "status", 0)) != 200:
                return False
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return bool(data.get("ok") and data.get("raw_guard", {}).get("enabled"))
    except Exception:
        return False


def spawn_detached_watcher(interval: float = 2.0) -> dict[str, Any]:
    if _is_go_vault_hub_supervising_raw_guard():
        return {"ok": True, "already_running": True, "supervised_by": "go-vault-hub", "pid": 0}

    existing = get_running_watcher_pid()
    if existing:
        _record_watcher_pid_in_state(existing)
        return {"ok": True, "already_running": True, "pid": existing}

    py_exe = Path(sys.executable)
    pythonw = py_exe.with_name("pythonw.exe")
    runner = str(pythonw if (os.name == "nt" and pythonw.is_file()) else py_exe)
    script_str = str(Path(__file__).resolve())

    if os.name == "nt":
        try:
            cmd_line = f'"{runner}" -B -X utf8 "{script_str}" watch --interval {interval}'
            ps_cmd = (
                "$s = ([wmiclass]'Win32_ProcessStartup').CreateInstance(); "
                "$s.ShowWindow = 0; "
                f"$r = ([wmiclass]'Win32_Process').Create('{cmd_line}', '{VAULT}', $s); "
                "Write-Output \"$($r.ReturnValue):$($r.ProcessId)\""
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                creationflags=0x08000000,
            )
            m = re.search(r"^0:(\d+)\s*$", (res.stdout or "").strip(), re.M)
            if m:
                spawned_pid = int(m.group(1))
                LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
                LOCK_PATH.write_text(str(spawned_pid), encoding="utf-8", newline="\n")
                _record_watcher_pid_in_state(spawned_pid)
                time.sleep(0.4)
                return {"ok": True, "already_running": False, "pid": spawned_pid, "method": "Win32_Process.Create"}
        except Exception:
            pass

    kwargs: dict[str, Any] = {
        "cwd": str(VAULT),
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
        kwargs["creationflags"] = 0x08000000 | 0x00000200 | 0x00000008
    else:
        kwargs["start_new_session"] = True
        kwargs["creationflags"] = 0

    proc = subprocess.Popen(
        [runner, "-B", "-X", "utf8", script_str, "watch", "--interval", str(interval)],
        **kwargs,
    )
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(str(proc.pid), encoding="utf-8", newline="\n")
    time.sleep(0.4)
    _record_watcher_pid_in_state(proc.pid)
    return {"ok": True, "already_running": False, "pid": proc.pid, "method": "Popen"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="상시 941.raw 자동 이관 및 ,.map / ,.base 코드 자동 갱신 하네스"
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="sync",
        choices=["sync", "watch", "status", "refresh-all"],
    )
    parser.add_argument("--folder", action="append", default=[], help="추가로 맵/베이스를 강제 갱신할 상대 폴더 경로")
    parser.add_argument("--refresh-all", action="store_true", help="모든 도메인 폴더의 ,.base.<fname>.base 및 ,.map 일괄 갱신")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--detached", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.mode == "refresh-all" or args.refresh_all:
        ref_res = refresh_all_maps_and_bases()
        if args.json:
            print(json.dumps(ref_res, ensure_ascii=False, indent=2))
        else:
            print(
                f"[RAW-GUARD-REFRESH-ALL] ok={ref_res['ok']} "
                f"refreshed_folders={ref_res['refreshed_folders_count']} "
                f"exempt_bases_upgraded={ref_res['exempt_bases_upgraded']} "
                f"base_updated={ref_res['base_updated_count']} "
                f"map_updated={ref_res['map_updated_count']}"
            )
        return 0

    if args.detached:
        sync_res = relocate_and_refresh_all(extra_refresh_dirs=args.folder)
        watch_res = spawn_detached_watcher(interval=args.interval)
        print(json.dumps({"sync": sync_res, "watcher": watch_res}, ensure_ascii=False, indent=2))
        return 0

    if args.mode == "watch":
        return run_watch_loop(interval=args.interval)

    if args.mode == "status":
        pid = get_running_watcher_pid()
        _, stray = _compute_raw_and_surface_fingerprint()
        st = {"ok": True, "watcher_pid": pid, "stray_surface_dirs": sorted(stray)}
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0

    res = relocate_and_refresh_all(extra_refresh_dirs=args.folder)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"[RAW-GUARD] ok={res['ok']} moved={res['moved_count']} "
            f"refreshed_folders={res['refreshed_folders_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
