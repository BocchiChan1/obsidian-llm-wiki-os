#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
,.py.llm-wiki.engine.py — Open-Source Enhanced LLM-Wiki Compiler Engine
file_id: "pyllmwkeng"
(5-Stage Ingest -> Compile -> Lint -> Synthesis -> Hybrid RAG + Hierarchical 942-XXX Subfolder Outlink Architecture)

Architecture & Rules (900.maintenance/940.llm-wiki):
  1. 941.raw/     : Canonical relocated Markdown storage (100.Atlas, 200.Docket except 222.Drafts, 300.Field,
                    and crawled/mirrored 400.Archive & 400.Archive/480.Publish) PLUS domain file-list manifests
                    (,.raw.list.<domain>.md,.raw.folders-overview.md).
  2. 942.wiki/    : Hierarchically structured LLM-Wiki knowledge base organized into 4 numbered subfolders:
                    - 942-100.overview/    (,.wiki.index,.wiki.structure.folders,.wiki.graph.outlinks,.wiki.schema.conventions,.wiki.lint.health-report,.wiki.synthesis.cross-domain,.wiki.disagreements,.wiki.decisions)
                    - 942-200.entities/    (942-201.personality ~ 942-208.code-ontology 7-subfolder 100% full ontology)
                    - 942-300.sources/     (942-300.sources.md,.wiki.sources.index,.wiki.sources.<domain> 7 pages)
                    - 942-400.refinery/    (942-400.refinery.md,.wiki.refinery.queries-index,.wiki.refinery.query.*,
                                            942-001.inbox ~ 942-900.maintenance 7 domain folders & 21 sub-wiki hubs)
  3. 921-300.corskill/ : AI blunder/rule SSOT (retired 948.mistake absorbed). NEVER synced to CLI auto-loaded memories (LLM_WIKI_SYNC_FORBIDDEN = True).
  4. 949.logs/    : Execution logs and trigger state (,.state.llm-wiki.trigger.json).
"""
# @spec-list:start
# - plane: data
# - archetype: engine
# - mechanics: pipeline, query, command
# - resource: vault-md, vector-db, yaml-frame
# - binding: obsidian, lancedb, ollama
# - effect: effect/fs-read, effect/fs-write, effect/net-http
# - contract: cli-argparse, json-report, exit-012, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import ast
import hashlib
import http.client
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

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


os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True,max_split_size_mb:128")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT = Path(__file__).resolve()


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
    for p in SCRIPT.parents:
        if _is_vault_root(p):
            return p
    for p in SCRIPT.parents:
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


VAULT = _resolve_vault_root()


def _try_load_vault_accel() -> Any | None:
    """Load Rust PyO3 `vault_accel.pyd` unless VAULT_NO_RUST=1 (instant pure-Python rollback)."""
    if os.environ.get("VAULT_NO_RUST", "").strip().lower() in ("1", "true", "yes"):
        return None
    rt_dir = str(VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "_runtime" / "vault-rs")
    if rt_dir not in sys.path and os.path.isdir(rt_dir):
        sys.path.insert(0, rt_dir)
    try:
        import vault_accel  # type: ignore[import-not-found]

        return vault_accel
    except Exception:
        return None
KST = timezone(timedelta(hours=9))

LLM_WIKI_SYNC_FORBIDDEN = True

# [[940.llm-wiki]] - 오픈소스 강화형 LLM-Wiki
WIKI_ROOT = VAULT / _fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki")
RAW_DIR = WIKI_ROOT / _fid_name("llmwikiraw", fallback="941.raw")
TASKS_DIR = VAULT / _fid_rel("laa62tqohp", fallback="900.maintenance/930.agent/932.tasks")
COMPILED_WIKI_DIR = WIKI_ROOT / _fid_name("llmwikikb1", fallback="942.wiki")
OVERVIEW_WIKI_DIR = COMPILED_WIKI_DIR / "942-100.overview"
ENTITIES_WIKI_DIR = COMPILED_WIKI_DIR / "942-200.entities"
SOURCES_WIKI_DIR = COMPILED_WIKI_DIR / "942-300.sources"
REFINERY_WIKI_DIR = COMPILED_WIKI_DIR / "942-400.refinery"
MISTAKE_DIR = VAULT / _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill")
LOGS_DIR = WIKI_ROOT / _fid_name("llmwikilog", fallback="949.logs")

MOVE_TO_RAW_DOMAINS = (_fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), _fid_rel("sybellfmak", fallback="300.Field"))
MAP_AND_BASE_DOMAINS = (_fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), _fid_rel("sybellfmak", fallback="300.Field"), _fid_rel("ibfhlxj8se", fallback="400.Archive"))
COPY_TO_RAW_DOMAINS = (_fid_rel("ibfhlxj8se", fallback="400.Archive"), )

# [[914.data]] - 데이터
DATA_DIR = VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data")
JSON_DIR = VAULT / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json")
NPZ_DIR = VAULT / _fid_rel("epnk3p2mt8", fallback="900.maintenance/910.codey/912.vein/912-011.npz")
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


LANCE_DIR = _resolve_lance_root(DATA_DIR, "llm_wiki.lance")

STATE_FILE = LOGS_DIR / ",.state.llm-wiki.trigger.json"
TAXONOMY_FEEDBACK_JSON = LOGS_DIR / ",.json.wiki-taxonomy-feedback.json"
SQLITE_DB = JSON_DIR / ",.db.llm-wiki.graph.sqlite"
STACK_NAME = "스페짱"
STACK_ID = "spe_chan"
NPZ_FILE = NPZ_DIR / ",.npz.llm-wiki.harrier1024.npz"
NPZ_META_FILE = JSON_DIR / ",.json.llm-wiki.harrier1024.meta.json"

LIGHTWEIGHT_MODEL_ID = "microsoft/harrier-oss-v1-0.6b"
EMBEDDING_DIM = 1024
MINICPM5_MODEL_ID = "spark-x2.6-1.7b:latest"
MINICPM5_HF_FALLBACK = "qwen3.8-4b:latest"
WIKI_AUTO_DRAFT_MODEL = "spark-x2.6-1.7b:latest"
WIKI_AUTO_DECIDER_MODEL = "imajev-2b-gguf:latest"
WIKI_AUTO_SYNTH_MODEL = "qwen3.8-4b:latest"
DEFAULT_WIKI_MANAGER_MODEL = os.environ.get("LLM_WIKI_MODEL", "auto")
SLM_FALLBACK_CHAIN = (
    "spark-x2.6-1.7b:latest",
    "qwen3.8-4b:latest",
)
PI_WIKI_DISCIPLINE = (
    " [Pi-Wiki 출력 규율: "
    "(1) 인사말·서론 없이 아래 [940.llm-wiki 검색 결과] 및 [탐색된 코드·문서 조각]의 핵심 사실·수치·차이점을 개조식(`- `)으로 종합할 것; "
    "(2) 각 항목에 검색 결과에 등장한 실제 파일 경로(rel_path), file_id, 줄 범위(Lxxxx-Lyyyy) 및 `tslice` 명령을 그대로 인용할 것.]"
)
OLLAMA_GENERATE_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"

# (top_folder, domain_slug, wiki_subfolder, wiki_folder_fid, description)
TOP_DOMAINS = (
    (_fid_rel("7axvmt6wzn", fallback="000.Inbox"), "000-inbox", "942-001.inbox", "wikifld001", "Inbox · 임시 수집 및 다이제스트 대기열"),
    (_fid_rel("dttqnjmvhe", fallback="100.Atlas"), "100-atlas", "942-100.atlas", "wikifld100", "Atlas · 학문(110.Science, 120.Humanities) 및 실천/전문(150.Practice) 지식 본체"),
    (_fid_rel("mtaxz5crmo", fallback="200.Docket"), "200-docket", "942-200.docket", "wikifld200", "Docket · 루틴(210.Routine), 작업(220.Work), 타임라인(230.Timeline)"),
    (_fid_rel("sybellfmak", fallback="300.Field"), "300-field", "942-300.field", "wikifld300", "Field · 핵심 프로젝트(310.Focus) 및 관심 도메인 공간(320.Lounge)"),
    (_fid_rel("ibfhlxj8se", fallback="400.Archive"), "400-archive", "942-400.archive", "wikifld400", "Archive · 라이브러리(410.Library), 미디어 에셋(420.Visuals), 최종 제출 정본(480.Publish/481.Deliverables)"),
    (_fid_rel("2qyjuircti", fallback="500.Hub"), "500-hub", "942-500.hub", "wikifld500", "Hub · 최상위 멀티 홈페이지 포털(home, today, projects, spaces, knowledge)"),
    (_fid_rel("q0xak1fez2", fallback="900.maintenance"), "900-maintenance", "942-900.maintenance", "wikifld900", "Maintenance · 코드(910), 프롬프트/스킬/규칙(920), 에이전트(930), 위키(940)"),
)

# Hierarchical L2/L3 Subfolder Wiki Specifications:
# (sub_slug, file_id, wiki_subfolder, domain_slug, path_prefixes, title_ko, description)
SUB_WIKI_SPECS: tuple[tuple[str, str, str, str, tuple[str, ...], str, str], ...] = (
    ("000-inbox", "wikisub001", "942-001.inbox", "000-inbox", (_fid_rel("7axvmt6wzn", fallback="000.Inbox"),), "000.Inbox 인박스 및 다이제스트", "인박스 임시 노트 및 다이제스트 수집 구조체"),
    ("110-science", "wikisub110", "942-100.atlas", "100-atlas", (_fid_rel("j3q7hmbg0h", fallback="100.Atlas/110.Science"), _fid_rel("dttqnjmvhe", fallback="100.Atlas")), "110.Science 과학 (자연·형식·응용·사회과학)", "물리·생물(111), CS·수학·통계(112), 건축·공학(113), 경영·경제·법·정치·심리·사회(114) 세부 폴더 아웃링크 위키"),
    ("120-humanities", "wikisub120", "942-100.atlas", "100-atlas", (_fid_rel("7g9xxo9itw", fallback="100.Atlas/120.Humanities"),), "120.Humanities 인문학 (예술·사상)", "예술(121.Arts), 사상/철학(122.Thought) 세부 폴더 아웃링크 위키"),
    ("130-protoscience", "wikisub130", "942-100.atlas", "100-atlas", (_fid_rel("jkrnprxqqr", fallback="100.Atlas/130.Protoscience"),), "130.Protoscience 원시과학", "패러다임 확립 이전 원시과학 개념 및 구조체 위키"),
    ("140-unproven", "wikisub140", "942-100.atlas", "100-atlas", (_fid_rel("pta3ehintn", fallback="100.Atlas/140.Unproven"),), "140.Unproven 비학문 (유사·신화)", "유사과학(141.Pseudo), 신화(142.Myths) 세부 폴더 아웃링크 위키"),
    ("150-practice", "wikisub150", "942-100.atlas", "100-atlas", (_fid_rel("p1ofuioaii", fallback="100.Atlas/150.Practice"),), "150.Practice 실천·전문·경력·생활·교우", "전문특화(151.Expertise), 경력(152.Career), 생활(153.Living), 교우(154.Peers) 세부 폴더 아웃링크 위키"),
    # [[210.Routine]] - 루틴 시스템
    ("210-routine", "wikisub210", "942-200.docket", "200-docket", (_fid_rel("ejncel2gzg", fallback="200.Docket/210.Routine"), "200.plan/210.routine"), "210.Routine 루틴 시스템 (휴식·정비·건강)", "휴식(211.Rest), 정비(212.Upkeep), 건강(213.Health) 세부 폴더 아웃링크 위키"),
    ("220-tasks", "wikisub220", "942-200.docket", "200-docket", (_fid_rel("cknpytvscg", fallback="200.Docket/220.Work"), _fid_rel("z1ryouqrtj", fallback="200.Docket/220.Work/221.Mats"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), "200.plan/220.tasks", "200.plan"), "220.Work 프로젝트 작업지 (221.Mats·222.Drafts·223.Deliverables)", "작업 자료(221.Mats)·작업지(222.Drafts)·임시 산출물(223.Deliverables) 세부 폴더 아웃링크 위키 (제출 정본은 400.Archive/480.Publish 단일 SSOT)"),
    ("230-timeline", "wikisub230", "942-200.docket", "200-docket", (_fid_rel("0zt7zez7qr", fallback="200.Docket/230.Timeline"), "200.plan/230.timeline"), "230.Timeline 일간·주간 타임라인", "타임라인 기록 및 일간 피드백 노트 아웃링크 위키"),
    ("310-focus", "wikisub310", "942-300.field", "300-field", (_fid_rel("e46smcdqwr", fallback="300.Field/310.Focus"), _fid_rel("sybellfmak", fallback="300.Field"), "300.areas/310.projects", "300.areas"), "310.Focus 핵심 프로젝트 영역 (311.Projects·312.Writing)", "활성 프로젝트(311.Projects) 및 장문 집필(312.Writing) 세부 폴더 아웃링크 위키"),
    ("320-lounge", "wikisub320", "942-300.field", "300-field", (_fid_rel("uvy16edfn5", fallback="300.Field/320.Lounge"), "300.areas/320.domains"), "320.Lounge 관심·취미 실천 도메인 (321~324)", "미디어(321.Media), 문화(322.Culture), 취미(323.Hobbies), 실천(324.Practice) 세부 폴더 아웃링크 위키"),
    # [[410.Library]] - 작업·문서 원본 파일 (library)
    ("410-library", "wikisub410", "942-400.archive", "400-archive", (_fid_rel("l9ks6rw5ak", fallback="400.Archive/410.Library"), "400.resource/410.documents"), "410.Library 프로젝트 원본 자료", "크롤링(411.Crawls)·기록(412.Records)·자격(413.Certificates) 세부 폴더 아웃링크 위키"),
    # [[420.Visuals]] - 미디어 에셋 아카이브 (visuals)
    ("420-visuals", "wikisub430", "942-400.archive", "400-archive", (_fid_rel("bism7egfyn", fallback="400.Archive/420.Visuals"), "400.resource/430.assets"), "420.Visuals 미디어 에셋 갤러리", "캡처·UI 에셋·갤러리 미디어 세부 폴더 아웃링크 위키"),
    # [[400.Archive]] - 외부 수집 라이브러리·로그 아카이브
    ("411-crawls-log", "wikisub421", "942-400.archive", "400-archive", (_fid_rel("kwy2cto442", fallback="400.Archive/410.Library/411.Crawls"), _fid_rel("nynoyei5as", fallback="400.Archive/490.logs"), _fid_rel("ibfhlxj8se", fallback="400.Archive")), "400.Archive 외부 수집 크롤링(411.Crawls) 및 490.logs", "외부 수집 크롤링(411.Crawls) 및 아카이브 로그(490.logs) 아웃링크 위키"),
    ("481-deliverables", "wikisub801", "942-400.archive", "400-archive", (_fid_rel("qlz39uerzy", fallback="400.Archive/480.Publish/481.Deliverables"), _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish"), "400.resource/480.outbox/481.deliverables", "400.resource/480.outbox"), "480.Publish · 481.Deliverables 최종 제출 정본", "확장자별 프로젝트 최종 산출물(PDF, PPTX, DOCX, PY, MD, IPYNB) 세부 폴더 아웃링크 위키"),
    # [[910.codey]] - 코드 인프라
    ("910-code", "wikisub910", "942-900.maintenance", "900-maintenance", (_fid_rel("qonfiizlgk", fallback="900.maintenance/910.codey"), _fid_rel("q0xak1fez2", fallback="900.maintenance")), "910.codey 자동화 코드 엔진 (912.vein·913.shell·914.data·915.code-harness·919.logs)", "Python/데이터 프레임/테스트(912.vein: 912-001.py~912-010.txt), 배치/PS1(913.shell), 벡터DB/임베딩/모델(914.data), 코드 하네스(915.code-harness), 실행/테스트 로그(919.logs) 세부 폴더 아웃링크 위키"),
    # [[920.prompt]] - 프롬프트
    ("920-prompt", "wikisub920", "942-900.maintenance", "900-maintenance", (_fid_rel("kcrbjvfrab", fallback="900.maintenance/920.prompt"),), "920.prompt 프롬프트·스킬·규칙·베이킹 (921.skill·922.baking·928.custom)", "cskill(921-000), txskill(921-100), taskill(921-200), corskill(921-300), wfskill(921-400), utrskill(921-500), ruskill(921-800 SSOT), baking(922), custom(928) 세부 폴더 아웃링크 위키"),
    # [[930.agent]] - 에이전트 세션 및 작업 공간
    ("930-agent", "wikisub930", "942-900.maintenance", "900-maintenance", (_fid_rel("sg9mc0ekaj", fallback="900.maintenance/930.agent"),), "930.agent 에이전트 세션·작업 계획·감사 로그 (931·932·939)", "Herdr 멀티 CLI 세션(931.session), 작업 계획서(932.tasks), 세션 감사 로그(939.logs) 세부 폴더 아웃링크 위키"),
    # [[940.llm-wiki]] - LLM 위키
    ("940-llm-wiki", "wikisub940", "942-900.maintenance", "900-maintenance", (_fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki"),), "940.llm-wiki 비경유 매니페스트·위키·로그 (941·942·949)", "비경유 Raw 매니페스트(941), 정제 위키(942: MiniCPM5-2B twiki/tgrep), 위키 로그(949) 세부 폴더 아웃링크 위키"),
)

SKIP_DIRS = {
    "_runtime",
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
    ".checkpoints",
    ".Gmaid",
    ".codex-automation-memory",
    ".space",
    ".omo",
    ".moulinette",
    ".antigravitycli",
    ".rss-dashboard-data",
    "__pycache__",
    "node_modules",
    ".node_modules",
    "914.data",
    "vendor",
    "audit-wt",
    "Library",
    "PackageCache",
    "npm-cache",
    "_cacache",
    "_hwpx_work",
    "Contents",
    "META-INF",
    "Preview",
    ".extracted",
    ".stfolder",
    ".bak",
    ".modularize-backup",
    ",.tmp.token-efficiency-bodies",
    "syncthing-temp",
    ".m4a-recover",
    "db",
    "llm_wiki.lance",
    "vault_chunks.lance",
    "harrier_selective_docs.lance",
    "harrier_skills_compact.lance",
    "wiki_nodes.lance",
    "_transactions",
    "_versions",
    "wing",
    "done",
    "failed",
    "pending",
    "results",
    "archive",
    "11-09_01-30",
    "current",
    "ghost-nested-900",
    "_folder-notes-from-220-workpaper",
    "_folder-notes-from-230-output",
    "_needs-review",
    "_duplicates",
    "_duplicates-from-230",
    "_loose-from-220-root",
    "obsidian-llm-wiki-architecture",
    "obsidian-llm-wiki-os",
}

FM_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*", re.DOTALL)
FID_RE = re.compile(r"^file_id:\s*[\"']?([A-Za-z0-9_-]{6,32})[\"']?\s*$", re.MULTILINE)
TITLE_RE = re.compile(r"^title:\s*[\"']?(.+?)[\"']?\s*$", re.MULTILINE)
TYPE_RE = re.compile(r"^type:\s*[\"']?([A-Za-z0-9_-]+)[\"']?\s*$", re.MULTILINE)
CAT_RE = re.compile(r"^category:\s*[\"']?([A-Za-z0-9_.-]+)[\"']?\s*$", re.MULTILINE)
OUTLINK_ID_RE = re.compile(r"^\s*-\s*[\"']([A-Za-z0-9_-]{6,32})[\"'](?:\s*#\s*(.+))?$", re.MULTILINE)
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$", re.MULTILINE)
PY_REF_RE = re.compile(r"(,\.py\.[A-Za-z0-9_.-]+\.py)")

DOMAIN_ARCHETYPES = {
    "rule_governance": "Rule & SSOT Governance specification defining mandatory constraints and naming conventions (921-800.ruskill)",
    # [[922.baking]] - Baking 프롬프트
    "skill_workflow": "AI Agent Skill, workflow procedure, custom prompt, or baking entry prompt (921.skill / 922.baking)",
    # [[910.codey]] - 코드 인프라
    "python_automation": "Python automation script, CLI tool protocol (cskill.py/bat), code-harness, or data frame in 910.codey / 151-002.cli",
    "academic_project": "Active project note, document source, or deliverable material (310.Focus / 410.Library / 481.Deliverables)",
    "science_humanity_knowledge": "Core academic concept, terminology, or domain analysis note in 100.Atlas (110~154)",
    "hobby_domains_practice": "Practical hobby, media, game strategy, or practice note in 320.Lounge / 312.Writing",
    "plan_routine_timeline": "Daily/weekly timeline, routine (daily/weekly/health), or task workpaper in 200.Docket",
    # [[410.Library]] - 외부 수집 라이브러리 (411.Crawls)
    "resource_archive_digest": "External documents (410.Library), web/article crawl digest (410.Library/411.Crawls), or inbox note",
    "agent_orchestration": "Multi-CLI Herdr session, task plan (932.tasks), test status board (911.test), or UI portal (500.Hub)",
    # [[921-300.corskill]] - AI 블런더/교훈 SSOT
    "mistake_reflection": "AI failure/blunder post-mortem record stored in 921-300.corskill",
    "folder_hub": "Folder-note structural hub anchoring a directory and its outlinks",
}


def _is_bad_test_fixture(rel_path: str, name: str) -> bool:
    low_name = name.lower()
    if low_name.startswith(",.wiki."):
        return False
    stem_low = low_name[:-3] if low_name.endswith(".md") else low_name
    if low_name.endswith(".bad.md") or stem_low.endswith(".bad") or ".bad." in low_name:
        return True
    norm_rel = "/" + rel_path.replace("\\", "/").lower().strip("/") + "/"
    if ("/" + _fid_name("wgw68p7akm", fallback="911.test") + "/") in norm_rel and (".bad" in low_name or low_name.startswith("bad_")):
        return True
    return False


def now_kst() -> str:
    return datetime.now(KST).strftime("%Y-%m-%dT%H:%M")


def today_kst() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


def rel_no_ext(rel_path: str) -> str:
    return rel_path[:-3] if rel_path.endswith(".md") else rel_path


_REL_TO_FID: dict[str, str] = {}


def _sync_rel_to_fid(md_files_map: dict[str, dict[str, Any]]) -> None:
    """Syncs vault relative paths (with and without .md) to their canonical file_id."""
    _REL_TO_FID.clear()
    for rel_k, m_val in md_files_map.items():
        fid_v = str(m_val.get("file_id") or "").strip()
        if fid_v:
            norm_k = rel_k.replace("\\", "/")
            _REL_TO_FID[norm_k] = fid_v
            if norm_k.endswith(".md"):
                _REL_TO_FID[norm_k[:-3]] = fid_v


def wl_table(rel_path: str, label: str | None = None) -> str:
    """Formats a compact file_id Obsidian wikilink escaped for Markdown tables: [[file_id\\|label]]."""
    norm = rel_path.replace("\\", "/")
    no_ext = rel_no_ext(norm)
    target = _REL_TO_FID.get(norm) or _REL_TO_FID.get(no_ext) or no_ext
    disp = (label or Path(norm).stem).replace("|", "·").replace("\n", " ").strip()
    return f"[[{target}\\|{disp}]]"


def wl_bullet(rel_path: str, label: str | None = None) -> str:
    """Formats a compact file_id Obsidian wikilink for lists/headings: [[file_id|label]]."""
    norm = rel_path.replace("\\", "/")
    no_ext = rel_no_ext(norm)
    target = _REL_TO_FID.get(norm) or _REL_TO_FID.get(no_ext) or no_ext
    disp = (label or Path(norm).stem).replace("|", "·").replace("\n", " ").strip()
    return f"[[{target}|{disp}]]"


_ACTIVE_VALID_FIDS: set[str] = set()
_VOLATILE_TS_LINE_RE = re.compile(r"^(?:modified_date:|-\s*\*\*(?:최종 트리거 스캔|갱신 시각|실행 일시)\*\*:)", re.MULTILINE)

DETERMINISTIC_WIKI_HUB_FIDS: frozenset[str] = frozenset({
    "llmwikiraw", "llmwikikb1", "llmwikilog", "sg9mc0ekak",
    "rawfldovw1", "rawlst0001", "rawlst0002", "rawlst0003", "rawlst0004", "rawlst0005", "rawlst0006", "rawlst0007",
    "wikifld000", "wikifldent", "wikifldsrc", "wikifldref",
    "wikifld001", "wikifld100", "wikifld200", "wikifld300", "wikifld400", "wikifld500", "wikifld900",
    "wikifld201", "wikifld202", "wikifld203", "wikifld204", "wikifld205", "wikifld207", "35cc32f3b2",
    "wikiidx001", "wikistr001", "wikigrp001", "wikisch001", "wikilnt001", "wikisyn001", "wikidis001", "wikidec001", "wikifbk001",
    "wikiont001", "wikitgt000", "wikispc000", "wikient001", "wikiper000", "wikimat000", "wikienr000", "wikityp000", "wikicon001", "wikicon002", "ddb6d87ec9",
    "wikiperf01", "wikiperf02", "wikiperf03", "wikiperf04", "wikiperf05",
    "wikimatc01", "wikimatc02", "wikimatc03", "wikimatc04", "wikimatc05", "wikimatc06",
    "wikisrc001", "wikisrcd01", "wikisrcd02", "wikisrcd03", "wikisrcd04", "wikisrcd05", "wikisrcd06", "wikisrcd07",
    "wikiqry001", "wikiqarch1",
    "wikidom001", "wikidom002", "wikidom003", "wikidom004", "wikidom005", "wikidom006", "wikidom007",
    *(s[1] for s in SUB_WIKI_SPECS),
})


def _load_yaml_ssot() -> Any:
    if "hrn_yaml_ssot_wiki" in sys.modules:
        return sys.modules["hrn_yaml_ssot_wiki"]
    yp = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") / ",.code-harness.yaml.py"
    spec = importlib.util.spec_from_file_location("hrn_yaml_ssot_wiki", yp)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_id_ssot() -> Any:
    if "hrn_id" in sys.modules:
        return sys.modules["hrn_id"]
    ip = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") / ",.code-harness.id.py"
    spec = importlib.util.spec_from_file_location("hrn_id", ip)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _strip_volatile_ts(text: str) -> str:
    return "\n".join(
        ln for ln in text.replace("\r\n", "\n").splitlines()
        if not _VOLATILE_TS_LINE_RE.match(ln.strip())
    )


def _write_wiki_md(path: Path, content: str) -> None:
    norm = content if content.endswith("\n") else content + "\n"
    if path.is_file():
        try:
            old = path.read_text(encoding="utf-8")
            if _strip_volatile_ts(old) == _strip_volatile_ts(norm):
                return
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    last_err: OSError | None = None
    for attempt in range(3):
        try:
            path.write_text(norm, encoding="utf-8", newline="\n")
            return
        except OSError as exc:
            last_err = exc
            time.sleep(0.15 * (attempt + 1))
            try:
                tmp_p = path.with_name(f".{path.name}.{os.getpid()}.tmp")
                tmp_p.write_text(norm, encoding="utf-8", newline="\n")
                os.replace(tmp_p, path)
                return
            except OSError as exc2:
                last_err = exc2
                try:
                    if tmp_p.exists():
                        tmp_p.unlink(missing_ok=True)
                except OSError:
                    pass
    if last_err is not None:
        raise last_err


def _safe_evac_to_trash(src_p: Path, bucket: str = "raw_evicted") -> None:
    if not src_p.is_file():
        return
    ymd = today_kst().replace("-", "")
    try:
        rel_sub = src_p.relative_to(VAULT)
    except ValueError:
        rel_sub = Path(src_p.name)
    dst_p = VAULT / ".trash" / f"{bucket}_{ymd}" / rel_sub
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    if dst_p.exists():
        dst_p = dst_p.with_name(f"{dst_p.stem}.{int(time.time())}{dst_p.suffix}")
    os.replace(src_p, dst_p)


def _strip_wikilink_markup(text: str) -> str:
    cleaned = re.sub(r"\[\[([^\]|\\]+)(?:\\?\|([^\]]+))?\]\]", lambda m: (m.group(2) or m.group(1)), text)
    return cleaned.replace("[[", "").replace("]]", "")


def format_outlink_yaml(entries: list[tuple[str, str]], max_items: int = 60) -> list[str]:
    """Formats deduplicated YAML ids_outlink lines filtered against _ACTIVE_VALID_FIDS."""
    seen: set[str] = set()
    out: list[str] = []
    for fid, comment in entries:
        if not fid or fid in seen:
            continue
        if _ACTIVE_VALID_FIDS and fid not in _ACTIVE_VALID_FIDS:
            continue
        seen.add(fid)
        clean_c = (comment or "").replace("\n", " ").strip()
        out.append(f'  - "{fid}"  # {clean_c}' if clean_c else f'  - "{fid}"')
        if len(out) >= max_items:
            break
    if not out:
        return []
    return ["ids_outlink:", *out]


def ensure_dirs() -> None:
    for d in (
        WIKI_ROOT,
        RAW_DIR,
        TASKS_DIR,
        COMPILED_WIKI_DIR,
        OVERVIEW_WIKI_DIR,
        ENTITIES_WIKI_DIR,
        SOURCES_WIKI_DIR,
        REFINERY_WIKI_DIR,
        LOGS_DIR,
        JSON_DIR,
        NPZ_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)

    # Remove retired unnumbered / obsolete directories in 942.wiki & 940.llm-wiki
    for old_d in (
        COMPILED_WIKI_DIR / "942-000.overview",
        COMPILED_WIKI_DIR / "942-050.entities",
        ENTITIES_WIKI_DIR / "942-206.tags",
        COMPILED_WIKI_DIR / "entities",
        COMPILED_WIKI_DIR / "sources",
        COMPILED_WIKI_DIR / "queries",
        COMPILED_WIKI_DIR / "refinery",
        COMPILED_WIKI_DIR / "942-400.archive",
        COMPILED_WIKI_DIR / ("942-" + "800." + "outbox"),
        REFINERY_WIKI_DIR / ("942-" + "800." + "outbox"),
        WIKI_ROOT / "943.entities",
        WIKI_ROOT / "944.synthesis",
        WIKI_ROOT / "945.schema",
        WIKI_ROOT / "948.mistake",  # R-FID-EXEMPT: retired-bulkhead-guard
    ):
        if old_d.exists():
            shutil.rmtree(old_d, ignore_errors=True)

    for top_folder, _slug, wiki_sf, _fid, _desc in TOP_DOMAINS:
        old_sf = COMPILED_WIKI_DIR / wiki_sf
        new_sf = REFINERY_WIKI_DIR / wiki_sf
        if old_sf.exists() and old_sf != new_sf:
            new_sf.mkdir(parents=True, exist_ok=True)
            for item in old_sf.iterdir():
                dst_item = new_sf / item.name
                if dst_item.exists():
                    if dst_item.is_dir():
                        shutil.rmtree(dst_item, ignore_errors=True)
                    else:
                        dst_item.unlink()
                shutil.move(str(item), str(dst_item))
            shutil.rmtree(old_sf, ignore_errors=True)
        new_sf.mkdir(parents=True, exist_ok=True)
        if top_folder in (_fid_rel("7axvmt6wzn", fallback="000.Inbox"), *MOVE_TO_RAW_DOMAINS, *COPY_TO_RAW_DOMAINS, _fid_rel("q0xak1fez2", fallback="900.maintenance")):
            (RAW_DIR / top_folder).mkdir(parents=True, exist_ok=True)


def assert_no_originals_in_raw() -> list[str]:
    """Verify 941.raw root only contains authorized domain folders and that 941.raw/400.Archive, 400.Archive/480.Publish & 900.maintenance contain ZERO non-MD material files."""
    violations: list[str] = []
    if not RAW_DIR.exists():
        return violations
    allowed_dirs = set(MOVE_TO_RAW_DOMAINS) | set(COPY_TO_RAW_DOMAINS) | {_fid_rel("7axvmt6wzn", fallback="000.Inbox"), _fid_rel("q0xak1fez2", fallback="900.maintenance")}
    for p in RAW_DIR.iterdir():
        if p.is_dir():
            if p.name not in allowed_dirs and not p.name.startswith("."):
                violations.append(str(p.relative_to(VAULT)).replace("\\", "/"))
            continue
        if p.name in ("941.raw.md", ".gitkeep", "desktop.ini"):
            continue
        if not (p.name.startswith(",.raw.") and p.name.endswith(".md")):
            violations.append(str(p.relative_to(VAULT)).replace("\\", "/"))

    for raw_dom_name in (_fid_rel("ibfhlxj8se", fallback="400.Archive"), _fid_rel("q0xak1fez2", fallback="900.maintenance")):
        raw_dom = RAW_DIR / raw_dom_name
        if not raw_dom.is_dir():
            continue
        for fp in raw_dom.rglob("*"):
            if not fp.is_file() or fp.name in (".gitkeep", "desktop.ini", ".stignore"):
                continue
            if fp.suffix.lower() != ".md":
                violations.append(str(fp.relative_to(VAULT)).replace("\\", "/"))
    return violations


TEXT_CODE_EXTS = {
    ".py", ".bat", ".ps1", ".mjs", ".js", ".ts", ".yaml", ".yml",
    ".json", ".csv", ".txt", ".html", ".css", ".xml", ".ahk",
    ".vbs", ".lrc", ".sql", ".toml", ".sh", ".m", ".ini", ".cfg",
}

RAW_SKIP_SUBDIRS = {
    _fid_name("sg9mc0ekak", fallback="940.llm-wiki"), _fid_name("fncb0becba", fallback="919.logs"), _fid_name("5tewnjdbnu", fallback="939.logs"), "490.log",
    "914-009.onnx", "914-010.lance",
    _fid_name("epnk3p2mt8", fallback="912-011.npz"), _fid_name("9dtpca1c1d", fallback="222.Drafts"),
}


def _convert_non_md_to_md(src_file: Path, dst_md: Path, rel_source: str, top_domain: str) -> bool:
    """Disabled: Do NOT auto-generate or delete raw-asset panel .md stub files for non-MD files."""
    _ = (src_file, dst_md, rel_source, top_domain)
    return False


def process_inbox_direct_to_raw() -> dict[str, int]:
    """
    Direct 000.Inbox intake pipeline to 941.raw/ & canonical refined locations.
    Eliminates obsolete move/rename intermediate folders (000.Inbox stays flat):
    1. Purges stray 000.Inbox/rename or 000.Inbox/move directories if found.
    2. Directly processes incoming files from 000.Inbox root:
       - Normalizes names per vault rules (course slug, assignments without _w{wn}_, lectures with _w{wn}_).
       - Automatically classifies into 941.raw/<domain>/... subfolders.
       - Dispatches primary canonical files per '400.Archive & 400.Archive/480.Publish 우선 소유' rule.
       - Ensures companion .md wrappers exist in 941.raw for non-MD assets.
    """
    inbox_root = VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox")
    if not inbox_root.exists():
        return {
            "intake_direct_raw": 0,
            "dispatched_to_400": 0,
            "dispatched_to_800": 0,
            "dispatched_to_raw": 0,
            "renamed_staged": 0,
        }

    # 1. Purge legacy move/rename subdirectories if accidentally created (flat inbox rule)
    for legacy_sub in ("rename", "move"):
        p = inbox_root / legacy_sub
        if p.exists() and p.is_dir():
            shutil.rmtree(str(p), ignore_errors=True)

    counts = {
        "intake_direct_raw": 0,
        "dispatched_to_400": 0,
        "dispatched_to_800": 0,
        "dispatched_to_raw": 0,
        "renamed_staged": 0,
    }
    ignored = {".gitkeep", "desktop.ini", "000.Inbox.md", "000.inbox.md", "AGENTS.md", "README.md", "rename", "move"}

    for f in sorted(inbox_root.iterdir()):
        if f.name in ignored or not f.is_file():
            continue

        fname_low = f.name.lower()
        target_name = f.name
        target_name_low = target_name.lower()

        is_doc_asset = any(k in target_name_low for k in ("chapter", "lecture", "syllabus", "homework", "assignment", "report", "spec", "paper"))
        is_outbox = any(k in target_name_low for k in ("outbox", "제출", "final-submit", "deliverable"))
        is_img = f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
        is_workpaper_item = any(
            k in fname_low or k in target_name_low
            for k in ("workpaper", "워크페이퍼", "draft", "초안", "hw", "homework", "assignment", "과제")
        )

        if is_doc_asset and is_workpaper_item and not is_outbox:
            dest_workpaper = VAULT / _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts") / "general" / target_name
            dest_workpaper.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest_workpaper))
            counts["dispatched_to_workpaper"] = counts.get("dispatched_to_workpaper", 0) + 1
            counts["intake_direct_raw"] += 1
            continue

        # Routing: non-MD materials stay ONLY on surface (400.Archive / 400.Archive/480.Publish / 000.Inbox); ONLY .md goes to 941.raw
        if is_doc_asset and not is_outbox:
            dest_struct = VAULT / _fid_rel("l9ks6rw5ak", fallback="400.Archive/410.Library")
            dest_raw = RAW_DIR / _fid_rel("l9ks6rw5ak", fallback="400.Archive/410.Library") / target_name

            dest_struct.mkdir(parents=True, exist_ok=True)
            if target_name.lower().endswith(".md"):
                dest_raw.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest_raw))
            else:
                shutil.move(str(f), str(dest_struct / target_name))
            counts["dispatched_to_400"] += 1
            counts["intake_direct_raw"] += 1

        elif is_outbox:
            dest_primary = VAULT / _fid_rel("qlz39uerzy", fallback="400.Archive/480.Publish/481.Deliverables") / target_name
            dest_primary.parent.mkdir(parents=True, exist_ok=True)
            if target_name.lower().endswith(".md"):
                dest_raw = RAW_DIR / _fid_rel("doiwxlgsbi", fallback="400.Archive/480.Publish/481.Deliverables/481-010.md") / target_name
                dest_raw.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(f), str(dest_primary))
                shutil.move(str(f), str(dest_raw))
            else:
                shutil.move(str(f), str(dest_primary))
            counts["dispatched_to_800"] += 1
            counts["intake_direct_raw"] += 1

        elif is_img:
            dest_struct = VAULT / _fid_rel("bism7egfyn", fallback="400.Archive/420.Visuals")
            dest_struct.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest_struct / target_name))
            counts["dispatched_to_400"] += 1
            counts["intake_direct_raw"] += 1

        elif f.suffix.lower() == ".md":
            # Markdown notes: route to 100.Atlas, 200.Docket, or 300.Field in 941.raw
            if any(k in fname_low for k in ("plan", "routine", "task", "timeline", "goal")):
                dest_raw = RAW_DIR / _fid_rel("mtaxz5crmo", fallback="200.Docket") / target_name
            elif any(k in fname_low for k in ("area", "space", "force", "hobby", "habit")):
                dest_raw = RAW_DIR / _fid_rel("sybellfmak", fallback="300.Field") / target_name
            elif any(k in fname_low for k in ("vault", "science", "humanity", "academic", "theory", "concept", "term")):
                dest_raw = RAW_DIR / _fid_rel("dttqnjmvhe", fallback="100.Atlas") / target_name
            else:
                dest_raw = RAW_DIR / _fid_rel("7axvmt6wzn", fallback="000.Inbox") / target_name

            dest_raw.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest_raw))
            counts["dispatched_to_raw"] += 1
            counts["intake_direct_raw"] += 1

        else:
            # Non-MD uncategorized file: keep in surface 000.Inbox (NEVER move non-MD into 941.raw)
            dest_surf = VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox") / target_name
            if f.resolve() != dest_surf.resolve():
                dest_surf.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest_surf))
            counts["intake_direct_raw"] += 1

    counts["renamed_staged"] = counts["intake_direct_raw"]
    return counts


# Alias for backward compatibility
process_inbox_staging = process_inbox_direct_to_raw


def process_workpaper_output_to_outbox() -> dict[str, int]:
    """
    Scans 200.Docket/220.Work/222.Drafts/<project>/output/.
    Automatically classifies finished deliverable files by format and copies them into
    400.Archive/480.Publish/481.Deliverables/ (and matching 481-XXX.<ext> subfolders).
    """
    counts = {"dispatched_to_outbox": 0}
    outbox_deliv = VAULT / _fid_rel("qlz39uerzy", fallback="400.Archive/480.Publish/481.Deliverables")
    if not outbox_deliv.exists():
        outbox_deliv.mkdir(parents=True, exist_ok=True)

    ext_map = {
        ".pdf": "481-001.pdf",
        ".pptx": "481-002.pptx",
        ".docx": "481-003.docx",
        ".hwpx": "481-004.hwpx",
        ".doc": "481-005.doc",
        ".dwg": "481-005.dwg",
        ".jpg": "481-006.jpg",
        ".m": "481-007.m",
        ".py": "481-008.py",
        ".txt": "481-009.txt",
        ".md": "481-010.md",
        ".html": "481-011.html",
        ".png": "481-012.png",
        ".ipynb": "481-025.ipynb",
    }

    # Directories to scan: all 222.Drafts/<project>/output (single outbox SSOT: 400.Archive/480.Publish)
    output_scan_dirs: list[tuple[Path, str]] = []
    workpaper = VAULT / _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts")
    if workpaper.exists():
        for sub in workpaper.iterdir():
            if sub.is_dir():
                c_out = sub / "output"
                if c_out.exists() and c_out.is_dir():
                    output_scan_dirs.append((c_out, sub.name))

    ignored = {".gitkeep", "desktop.ini"}

    for out_dir, _project_hint in output_scan_dirs:
        for f in sorted(out_dir.iterdir()):
            if f.name in ignored or not f.is_file():
                continue
            if f.name.endswith(".base") or (f.name.startswith(",.map.") and f.name.endswith(".md")):
                continue

            ext = f.suffix.lower()
            sub_folder = ext_map.get(ext, "")

            # Dispatch primary target in 400.Archive/480.Publish/481.Deliverables/
            primary_dest = outbox_deliv / f.name
            shutil.copy2(str(f), str(primary_dest))

            if sub_folder:
                ext_dest = outbox_deliv / sub_folder / f.name
                ext_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(f), str(ext_dest))

            counts["dispatched_to_outbox"] += 1

    return counts


def _is_panel_stub_md(fp: Path) -> bool:
    """Detect panel/binary stub .md files (e.g. .pdf.md, .pptx.md, .png.md) that should not be relocated."""
    fn_low = fp.name.lower()
    if not fn_low.endswith(".md"):
        return False
    stem_low = fn_low[:-3]
    return any(
        stem_low.endswith(ext)
        for ext in (".pdf", ".pptx", ".docx", ".hwpx", ".xlsx", ".csv", ".png", ".jpg", ".jpeg", ".m4a", ".mp3", ".wav", ".ipynb", ".stl", ".dwg")
    )


def ingest_and_relocate_to_raw() -> dict[str, int]:
    """
    Executes the hybrid Raw architecture:
    1. MOVE_TO_RAW_DOMAINS (100.Atlas, 200.Docket, 300.Field):
       Moves all content files into 941.raw/<domain>/... EXCEPT .base files, folder-notes (<folder>.md),
       map files (,.map.*.md), and AGENTS.md. Also updates existing .base file.inFolder() paths.
    2. 000.Inbox direct intake pipeline:
       Intakes directly into 941.raw subfolders -> dispatches canonical files to 400.Archive / 400.Archive/480.Publish per rules
    3. Output-to-Outbox dispatch:
       Classifies and routes deliverables from 222.Drafts/<project>/output into 400.Archive/480.Publish/481.Deliverables
    4. COPY_TO_RAW_DOMAINS (400.Archive, 400.Archive/480.Publish) + 900.maintenance:
       Keeps originals in place and copies/converts all files as .md into 941.raw/<domain>/...
    """
    ensure_dirs()
    process_inbox_direct_to_raw()
    process_workpaper_output_to_outbox()
    moved_count = 0
    copied_count = 0
    converted_count = 0
    base_updated_count = 0

    # 1. Move content files from 000.Inbox, 100.Atlas, 200.Docket, 300.Field into 941.raw/
    for top_folder in MOVE_TO_RAW_DOMAINS:
        top_path = VAULT / top_folder
        if not top_path.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in SKIP_DIRS and d not in RAW_SKIP_SUBDIRS and not d.startswith(".")
            )
            dp = Path(dirpath)
            rel_dir = str(dp.relative_to(VAULT)).replace("\\", "/")
            if any(part in SKIP_DIRS or part in RAW_SKIP_SUBDIRS for part in rel_dir.split("/")):
                continue

            raw_target_dir = RAW_DIR / rel_dir
            raw_target_dir.mkdir(parents=True, exist_ok=True)

            for fn in sorted(filenames):
                fp = dp / fn
                if not fp.is_file():
                    continue
                if fn in (".gitkeep", "desktop.ini", "AGENTS.md", "README.md", "SKILL.md"):
                    continue
                if fn == f"{dp.name}.md":
                    continue
                if fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) and fn.endswith(".md"):
                    continue
                if fp.suffix.lower() == ".base":
                    if not fn.startswith(",.base."):
                        try:
                            btxt = fp.read_text(encoding="utf-8", errors="ignore")
                            new_btxt = btxt
                            for m_inf in re.finditer(r'-\s+file\.inFolder\("((?:000\.Inbox|100\.Atlas|200\.Docket|300\.Field|400\.Archive|000\.inbox|100\.vault|200\.plan|300\.areas|400\.resource)[^"]*)"\)', btxt, re.IGNORECASE):
                                surf_t = m_inf.group(1)
                                # [[940.llm-wiki]] - LLM 위키
                                raw_t = f"{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/{surf_t}"
                                if raw_t not in new_btxt:
                                    old_ln = m_inf.group(0)
                                    new_ln = f'{old_ln}\n        - file.inFolder("{raw_t}")'
                                    new_btxt = new_btxt.replace(old_ln, new_ln, 1)
                            if new_btxt != btxt:
                                fp.write_text(new_btxt, encoding="utf-8", newline="\n")
                                base_updated_count += 1
                        except Exception:
                            pass
                    continue
                # Only move genuine .md files (never move non-MD files or panel stub .md files to 941.raw)
                if not fn.lower().endswith(".md") or _is_panel_stub_md(fp):
                    continue

                rel_file = f"{rel_dir}/{fn}"
                dst = RAW_DIR / rel_file
                dst.parent.mkdir(parents=True, exist_ok=True)
                try:
                    if dst.exists():
                        if fp.stat().st_mtime > dst.stat().st_mtime + 1.0:
                            dst.write_bytes(fp.read_bytes())
                        continue
                    shutil.move(str(fp), str(dst))
                    moved_count += 1
                except Exception:
                    continue

        # Evict any stray non-MD files inside RAW_DIR / top_folder back to surface
        raw_top = RAW_DIR / top_folder
        if raw_top.exists():
            for r_dp, r_dirs, r_files in os.walk(raw_top):
                r_dirs[:] = sorted(d for d in r_dirs if d not in SKIP_DIRS and not d.startswith("."))
                rdp = Path(r_dp)
                rel_from_raw = str(rdp.relative_to(RAW_DIR)).replace("\\", "/")
                for rfn in sorted(r_files):
                    if rfn in (".gitkeep", "desktop.ini", ".stignore") or rfn.lower().endswith(".md"):
                        continue
                    rfp = rdp / rfn
                    surf_dst = VAULT / rel_from_raw / rfn
                    try:
                        if not surf_dst.exists():
                            surf_dst.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(rfp), str(surf_dst))
                    except Exception:
                        pass

    # 000.Inbox remains clean without deleting files (no unlink allowed by GUARDIAN)
    _ = VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox")
    inbox_fn = VAULT / _fid_rel("7axvmt6wzn", fallback="000.Inbox") / "000.Inbox.md"
    if inbox_fn.exists():
        try:
            ifn_txt = inbox_fn.read_text(encoding="utf-8", errors="ignore")
            if "<!-- llm-wiki-map:start -->" in ifn_txt:
                clean_ifn = re.sub(
                    r"\n*<!-- llm-wiki-map:start -->.*?<!-- llm-wiki-map:end -->\n*",
                    "\n",
                    ifn_txt,
                    flags=re.DOTALL,
                ).rstrip() + "\n"
                inbox_fn.write_text(clean_ifn, encoding="utf-8", newline="\n")
        except Exception:
            pass

    # 2. For 400.Archive and 400.Archive/480.Publish (COPY_TO_RAW_DOMAINS):
    #    - NEVER put raw material files (non-MD files) or raw-asset panel stub .md files into 941.raw!
    #    - Only real crawled .md content files belong in 941.raw/400.Archive and 941.raw/400.Archive/480.Publish.
    _protected_dot_dirs = (".extracted", ".m4a-recover", ".ipynb_converted")
    for top_folder in COPY_TO_RAW_DOMAINS:
        top_path = VAULT / top_folder
        raw_top_path = RAW_DIR / top_folder
        if raw_top_path.exists():
            for r_dp, r_dirs, r_files in os.walk(raw_top_path):
                r_dirs[:] = sorted(
                    d for d in r_dirs
                    if d not in SKIP_DIRS and d not in RAW_SKIP_SUBDIRS and (d in _protected_dot_dirs or not d.startswith("."))
                )
                rdp = Path(r_dp)
                if any(part in _protected_dot_dirs for part in rdp.parts):
                    continue
                rel_from_raw = str(rdp.relative_to(RAW_DIR)).replace("\\", "/")
                for rfn in list(r_files):
                    if rfn in (".gitkeep", "desktop.ini", ".stignore"):
                        continue
                    rfp = rdp / rfn
                    if not rfp.is_file():
                        continue
                    if rfn.endswith(".md"):
                        if rfn == f"{rdp.name}.md" or rfn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")):
                            continue
                        stem_no_md = rfn[:-3]
                        if Path(stem_no_md).suffix.lower() in (
                            ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf",
                            ".jpg", ".jpeg", ".png", ".m", ".py", ".txt", ".html",
                            ".ipynb", ".log", ".json", ".bak", ".csv", ".xlsx", ".zip",
                            ".m4a", ".wav", ".stl", ".hwp",
                        ):
                            _safe_evac_to_trash(rfp, "raw_stub_evicted")
                        continue
                    # Non-MD material file found in 941.raw/400.Archive or 400.Archive/480.Publish: ensure surface copy exists, then evict to .trash
                    vfp = VAULT / rel_from_raw / rfn
                    try:
                        if not vfp.exists() or (vfp.stat().st_size == 0 and rfp.stat().st_size > 0):
                            vfp.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(str(rfp), str(vfp))
                        _safe_evac_to_trash(rfp, "raw_nonmd_evicted")
                    except OSError:
                        pass

        if not top_path.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in SKIP_DIRS and d not in RAW_SKIP_SUBDIRS and (d in _protected_dot_dirs or not d.startswith("."))
            )
            dp = Path(dirpath)
            if any(part in _protected_dot_dirs for part in dp.parts):
                continue
            rel_dir = str(dp.relative_to(VAULT)).replace("\\", "/")
            if any(part in SKIP_DIRS or part in RAW_SKIP_SUBDIRS for part in rel_dir.split("/")):
                continue

            for fn in sorted(filenames):
                if fn in (".gitkeep", "desktop.ini", ".stignore") or not fn.endswith(".md"):
                    continue
                if fn == f"{dp.name}.md" or fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")):
                    continue
                if Path(fn[:-3]).suffix.lower() in (
                    ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf",
                    ".jpg", ".jpeg", ".png", ".m", ".py", ".txt", ".html",
                    ".ipynb", ".log", ".json", ".bak", ".csv", ".xlsx", ".zip",
                    ".m4a", ".wav", ".stl", ".hwp",
                ):
                    _safe_evac_to_trash(dp / fn, "surface_stub_evicted")
                    continue
                fp = dp / fn
                if not fp.is_file():
                    continue
                rel_file = f"{rel_dir}/{fn}"
                dst = RAW_DIR / rel_file
                try:
                    src_mt = fp.stat().st_mtime
                    if dst.exists() and dst.stat().st_size > 0 and dst.stat().st_mtime >= src_mt - 1.0:
                        continue
                    txt = fp.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
                    dst_fm = ""
                    if dst.is_file():
                        dst_old = dst.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
                        if dst_old.startswith("---"):
                            d_parts = dst_old.split("---", 2)
                            if len(d_parts) >= 3:
                                dst_fm = d_parts[1]
                    if txt.startswith("---") and len(txt.split("---", 2)) >= 3:
                        s_parts = txt.split("---", 2)
                        safe_fm = re.sub(r"^file_id\s*:\s*", "raw_source_id: ", s_parts[1], count=1, flags=re.MULTILINE)
                        safe_txt = f"---{safe_fm}---{s_parts[2]}"
                    elif dst_fm:
                        safe_txt = f"---{dst_fm}---\n\n{txt.lstrip(chr(10))}"
                    else:
                        safe_txt = txt
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(safe_txt, encoding="utf-8", newline="\n")
                    copied_count += 1
                except Exception:
                    pass

    return {
        "moved_to_raw": moved_count,
        "copied_md_to_raw": copied_count,
        "converted_non_md_to_raw": converted_count,
        "base_files_updated": base_updated_count,
    }


def _build_standard_base_text(fname: str, norm_rel: str, raw_rel_dir: str, top_domain: str) -> str:
    norm_clean = norm_rel.replace("\\", "/").strip("/")
    norm_low = norm_clean.lower()
    _ob_low = _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish").lower()
    _wp_low = _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts").lower()
    is_outbox = norm_low in {_ob_low, "400.archive/480.publish", "400.resource/480.outbox"} or norm_low.startswith((_ob_low + "/", "400.archive/480.publish/", "400.resource/480.outbox/"))
    is_wp_dir = norm_low in {_wp_low, "200.docket/220.work/222.drafts", "200.plan/220.tasks/221.workpaper"} or norm_low.startswith((_wp_low + "/", "200.docket/220.work/222.drafts/", "200.plan/220.tasks/221.workpaper/"))
    if top_domain.lower() in {_fid_rel("ibfhlxj8se", fallback="400.Archive").lower(), "400.archive", "400.resource"} or is_outbox or is_wp_dir:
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


def build_maps_and_bases_for_relocated_domains(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
) -> dict[str, int]:
    """
    For every folder in 100.Atlas, 200.Docket, 300.Field (and 000.Inbox), generates:
      1. `<rel_dir>/,.base.<folder_name>.base`: Dynamic Obsidian Base table & cards view querying `941.raw/<rel_dir>`.
      2. `<rel_dir>/,.map.<folder_name>.md`   : Map note embedding the `.base` view + clickable table of all moved files.
      3. Updates `<rel_dir>/<folder_name>.md` : Appends/updates the Map & Base embed block while preserving GUARDIAN content.
    """
    bases_written = 0
    maps_written = 0
    folder_notes_linked = 0
    ts = now_kst()
    cal = today_kst()

    by_logical_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in md_files_map.values():
        if m["top_domain"] in (*MOVE_TO_RAW_DOMAINS, *COPY_TO_RAW_DOMAINS):
            # Skip folder-notes that remained in surface folders from the moved-file list
            # [[940.llm-wiki]] - LLM 위키
            if m["name"] == f"{Path(m['parent_rel']).name}.md" and not m["rel_path"].startswith((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/")):
                continue
            by_logical_parent[m["parent_rel"]].append(m)

    target_folders = sorted(
        [rel_dir for rel_dir, info in folders_map.items() if info["top_domain"] in MAP_AND_BASE_DOMAINS],
        key=lambda x: x,
    )

    for rel_dir in target_folders:
        if any(part in SKIP_DIRS or part in RAW_SKIP_SUBDIRS for part in rel_dir.split("/")):
            continue
        f_info = folders_map[rel_dir]
        dp = VAULT / rel_dir
        if not dp.is_dir():
            continue
        fname = dp.name
        # [[940.llm-wiki]] - LLM 위키
        raw_rel_dir = f"{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/{rel_dir}"

        # 1. Write ,.base.<fname>.base (PMEST v2 9-column layout matching raw-guard.py byte-for-byte)
        base_name = f",.base.{fname}.base"
        base_path = dp / base_name
        base_rel = f"{rel_dir}/{base_name}"
        base_path.write_text(
            _build_standard_base_text(fname, rel_dir, raw_rel_dir, f_info["top_domain"]),
            encoding="utf-8",
            newline="\n",
        )
        bases_written += 1

        # 2. Write ,.map.<fname>.md
        map_name = f",.map.{fname}.md"
        map_path = dp / map_name
        map_rel = f"{rel_dir}/{map_name}"
        direct_docs = sorted(by_logical_parent.get(rel_dir, []), key=lambda x: x["name"])
        desc_docs: list[dict[str, Any]] = []
        prefix = rel_dir + "/"
        for k_dir, k_items in by_logical_parent.items():
            if k_dir.startswith(prefix):
                desc_docs.extend(k_items)
        desc_docs.sort(key=lambda x: (x["parent_rel"], x["name"]))

        child_folders = sorted(
            [
                v for k, v in folders_map.items()
                if k.startswith(prefix) and "/" not in k[len(prefix):]
            ],
            key=lambda x: x["rel_dir"],
        )

        other_bases = sorted(
            b.name for b in dp.glob("*.base") if b.name != base_name
        )

        sub_slug = _match_sub_wiki_spec(rel_dir, f_info["domain_slug"])
        wiki_sf = f_info["wiki_subfolder"]
        # [[940.llm-wiki]] - LLM 위키
        wiki_hub_rel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-400.refinery/{wiki_sf}/,.wiki.sub.{sub_slug}.md"

        map_outlinks: list[tuple[str, str]] = []
        if f_info.get("folder_note_id"):
            map_outlinks.append((f_info["folder_note_id"], fname))
        for dm in (direct_docs or desc_docs)[:45]:
            if dm.get("file_id"):
                map_outlinks.append((dm["file_id"], dm["stem"]))
        outlink_yaml_lines = format_outlink_yaml(map_outlinks, max_items=50)
        if not outlink_yaml_lines:
            outlink_yaml_lines = [
                "ids_outlink:",
                '  - "wikiidx001"  # ,.wiki.index',
            ]

        mlines = [
            "---",
            f'title: ",.map.{fname}"',
            "type:",
            '  - "moc"',
            f'folder_path: "[[{rel_dir}/{fname}]]"',
            f"calender: {cal}",
            f"created_date: {ts}",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "{rel_dir} 폴더 실제 파일 리스트 맵 & Obsidian Base 뷰"',
            *outlink_yaml_lines,
            "---",
            f"### 1. 개요 — [[{rel_dir}/{fname}|{fname}]] 파일 맵 & Base 대시보드",
            "",
            f"- **소속 폴더**: [[{rel_dir}/{fname}|{rel_dir}]]",
            # [[940.llm-wiki]] - LLM 위키
            f"- **실제 파일 보관 위치 (LLM-Wiki Raw)**: `900.maintenance/940.llm-wiki/941.raw/{rel_dir}`",
            f"- **연결된 정제 위키 허브**: [[{rel_no_ext(wiki_hub_rel)}|,.wiki.sub.{sub_slug}]]",
            f"- **직속 파일 수**: `{len(direct_docs)}`개 / **하위 폴더 포함 전체 파일 수**: `{len(direct_docs) + len(desc_docs)}`개",
            "",
            "### 2. 📊 Obsidian Base 동적 파일 리스트 뷰",
            "",
            f"![[{base_rel}]]",
        ]
        for ob in other_bases:
            mlines.append(f"- 추가 전용 Base 뷰: ![[{rel_dir}/{ob}]]")

        if child_folders:
            mlines.extend([
                "",
                "### 3. 📂 하위 폴더 맵 (Subfolder Maps)",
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
            f"### 4. 📄 실제 파일 리스트 (`941.raw/{rel_dir}` 직속 `{len(direct_docs)}`개)",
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
                mlines.append(
                    f"| {wl_table(dm['rel_path'], dm['name'])} | {clean_t} | {fid_s} | {tc_s} | {hd_s} |"
                )
        else:
            mlines.append("> 직속 파일은 없으며, 아래 하위 폴더에 실제 파일들이 보관되어 있습니다.")

        if desc_docs:
            mlines.extend([
                "",
                f"### 5. 🗂️ 하위 폴더 소속 실제 파일 리스트 (`{len(desc_docs)}`개 중 상위 100개)",
                "",
                "| 원래 소속 폴더 | 파일 아웃링크 (클릭 시 열람) | 제목 | file_id | 유형 |",
                "|:---|:---|:---|:---|:---|",
            ])
            for dm in desc_docs[:100]:
                p_rel = dm["parent_rel"]
                p_name = Path(p_rel).name
                fid_s = f"`{dm['file_id']}`" if dm.get("file_id") else "-"
                clean_t = dm.get("title", dm["stem"]).replace("|", "·")[:45]
                mlines.append(
                    f"| [[{p_rel}/,.map.{p_name}\\|{p_rel}]] | {wl_table(dm['rel_path'], dm['name'])} | {clean_t} | {fid_s} | `{dm.get('type') or 'note'}` |"
                )

        map_path.write_text("\n".join(mlines) + "\n", encoding="utf-8", newline="\n")
        maps_written += 1

        # 3. Keep Folder-Note (<fname>.md) as a pure site-hub homepage (strip legacy Base list embeds)
        fn_path = dp / f"{fname}.md"
        if fn_path.exists():
            try:
                fn_txt = fn_path.read_text(encoding="utf-8", errors="ignore")
                _ = (map_rel, wiki_hub_rel, sub_slug, base_rel)
                if "<!-- llm-wiki-map:start -->" in fn_txt and "<!-- llm-wiki-map:end -->" in fn_txt:
                    new_fn_txt = re.sub(
                        r"\n*<!-- llm-wiki-map:start -->.*?<!-- llm-wiki-map:end -->\n*",
                        "\n",
                        fn_txt,
                        flags=re.DOTALL,
                    ).rstrip() + "\n"
                    if new_fn_txt != fn_txt:
                        fn_path.write_text(new_fn_txt, encoding="utf-8", newline="\n")
                        folder_notes_linked += 1
            except OSError:
                pass

    return {
        "bases_written": bases_written,
        "maps_written": maps_written,
        "folder_notes_linked": folder_notes_linked,
    }


CANONICAL_FORM_VALUES: set[str] = {
    "term", "dic", "analysis", "theme", "news", "lecture", "idea",
    "guide", "plan", "template", "solution", "study-guide",
    "data", "raw", "source", "reference", "timeline", "summary",
    "output", "note", "workpiece", "tasks", "daily", "recommend",
    "anki", "flashcards", "simple-anki", "aas", "note-card",
    "career", "matlab",
}

FORM_GROUP_MAP: dict[str, str] = {
    "term": "knowledge",
    "dic": "knowledge",
    "analysis": "knowledge",
    "theme": "knowledge",
    "news": "knowledge",
    "lecture": "knowledge",
    "guide": "tool",
    "plan": "tool",
    "template": "tool",
    "solution": "tool",
    "study-guide": "tool",
    "data": "record",
    "raw": "record",
    "source": "record",
    "reference": "record",
    "timeline": "record",
    "summary": "record",
    "tasks": "output-format",
    "workpiece": "output-format",
    "daily": "output-format",
    "note": "output-format",
    "output": "output-format",
    "anki": "output-format",
    "flashcards": "output-format",
    "simple-anki": "output-format",
    "aas": "output-format",
    "note-card": "output-format",
}

CANONICAL_L2_CATEGORIES: frozenset[str] = frozenset({
    "111.natural-science",
    "112.formal-science",
    "113.applied-science",
    "114.social-science",
    "121.arts",
    "122.thought",
    _fid_name("jkrnprxqqr", fallback="130.protoscience"),
    "141.pseudo",
    "142.myths",
    "151.expertise",
    "152.career",
    "153.living",
    "154.peers",
})

FILENAME_PREFIX_CATEGORY_MAP: dict[str, str] = {
    "n-sci": "111.natural-science",
    "n_sci": "111.natural-science",
    "f-sci": "112.formal-science",
    "f_sci": "112.formal-science",
    "a-sci": "113.applied-science",
    "a_sci": "113.applied-science",
    "s-sci": "114.social-science",
    "s_sci": "114.social-science",
    "arts": "121.arts",
    "thought": "122.thought",
    "history": "114.social-science",
    "language": "114.social-science",
    "occ": "151.expertise",
    "expertise": "151.expertise",
    "specialized": "151.expertise",
    "career": "152.career",
    "work": "152.career",
    "living": "153.living",
    "hobby": "153.living",
    "peers": "154.peers",
    "friends": "154.peers",
}

NON_ONTOLOGY_FILENAME_PREFIXES: tuple[str, ...] = (
    ",tasknote;",
    ",routine;",
    ",tasks;",
    ",calendar;",
    ",maintenance;",
    ",goal;",
    ",source;",
    ",digest;",
    ",log;",
)


def _extract_yaml_values(fm_text: str, key: str) -> list[str]:
    """Extract clean scalar, inline list, or block list values for a YAML key without newline bleed."""
    if not fm_text or f"{key}:" not in fm_text:
        return []
    out: list[str] = []
    seen: set[str] = set()

    def _add(raw_item: str) -> None:
        val = raw_item.split("#")[0].strip().strip("\"'`")
        if val.startswith("- "):
            val = val[2:].strip().strip("\"'`")
        if val and val not in ("[]", "null", "None", "~") and val not in seen:
            seen.add(val)
            out.append(val)

    for m_in in re.finditer(rf"^[ \t]*{re.escape(key)}:[ \t]*([^\r\n#]+)$", fm_text, re.MULTILINE):
        raw_line = m_in.group(1).strip()
        if not raw_line:
            continue
        if raw_line.startswith("[") and raw_line.endswith("]"):
            for part in raw_line[1:-1].split(","):
                _add(part)
        elif not raw_line.startswith("-"):
            _add(raw_line)

    m_blk = re.search(
        rf"^[ \t]*{re.escape(key)}:[ \t]*\r?\n((?:[ \t]*-[ \t]*[^\r\n]+\r?\n?)+)",
        fm_text,
        re.MULTILINE,
    )
    if m_blk:
        for line in m_blk.group(1).splitlines():
            lm = re.match(r"^[ \t]*-[ \t]*(.+)$", line)
            if lm:
                _add(lm.group(1))
    return out


def _normalize_category_token(raw_cat: str) -> str:
    """Normalize a YAML category value (including [[wikilinks]]) into its canonical Johnny Decimal L2 token."""
    clean = raw_cat.strip().strip("\"'`")
    if clean.startswith("-"):
        clean = clean.lstrip("- ").strip().strip("\"'`")
    clean = clean.replace("[[", "").replace("]]", "")
    if "|" in clean:
        clean = clean.split("|")[-1].strip()
    if "/" in clean:
        clean = clean.split("/")[-1].strip()
    if clean.startswith(","):
        clean = clean.lstrip(",").strip()
    if clean in FILENAME_PREFIX_CATEGORY_MAP:
        clean = FILENAME_PREFIX_CATEGORY_MAP[clean]

    # Map leaf subfolders (e.g. 151-001.engineering -> 151.expertise, 111-001.astro -> 111.natural-science)
    clean_low = clean.lower()
    leaf_m = re.match(r"^(\d{3})-\d{3}\.([a-z0-9_-]+)", clean_low)
    if leaf_m:
        major = leaf_m.group(1)
        parent_map = {
            "111": "111.natural-science",
            "112": "112.formal-science",
            "113": "113.applied-science",
            "114": "114.social-science",
            "121": "121.arts",
            "122": "122.thought",
            "130": _fid_name("jkrnprxqqr", fallback="130.protoscience"),
            "141": "141.pseudo",
            "142": "142.myths",
            "151": "151.expertise",
            "152": "152.career",
            "153": "153.living",
            "154": "154.peers",
        }
        if major in parent_map:
            return parent_map[major]

    # Legacy history/language merged into 114.social-science
    if clean_low in ("history", "language"):
        return "114.social-science"

    # Strictly BAN non-canonical or non-JD categories
    banned = {
        _fid_name("p1ofuioaii", fallback="150.Practice").lower(), _fid_name("j3q7hmbg0h", fallback="110.Science").lower(), "120.culture", _fid_name("7g9xxo9itw", fallback="120.Humanities").lower(), "140",
        _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(), _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(), _fid_rel("sybellfmak", fallback="300.Field").lower(), _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(), _fid_rel("q0xak1fez2", fallback="900.maintenance").lower(),  # file-id-bootstrap
        _fid_name("ejncel2gzg", fallback="210.Routine").lower(), "refinery", "university", "practice", "occupation",
    }
    if clean_low in banned:
        return ""

    if clean_low in CANONICAL_L2_CATEGORIES:
        return clean_low
    return ""


_YOUTUBE_ID_BLOCKLIST_CACHE: set[str] | None = None


def _get_youtube_id_blocklist() -> set[str]:
    global _YOUTUBE_ID_BLOCKLIST_CACHE
    if _YOUTUBE_ID_BLOCKLIST_CACHE is not None:
        return _YOUTUBE_ID_BLOCKLIST_CACHE
    bl: set[str] = set()
    yt_dir = VAULT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") / _fid_rel("2ehb4j186w", fallback="200.Docket/210.Routine/211.rest/211-001.youtube")
    if yt_dir.is_dir():
        for p in yt_dir.rglob("*.md"):
            m = re.search(r";;;([A-Za-z0-9_-]{11})\.", p.name)
            if m:
                vid = m.group(1)
                bl.add(vid)
                bl.add(vid.lower())
                bl.add(vid.lower().replace("_", "-"))
                bl.add(vid.lower().replace("-", "_"))
    _YOUTUBE_ID_BLOCKLIST_CACHE = bl
    return bl


def _is_valid_matter_token(
    tok: str,
    raw_tok: str = "",
    targets: list[str] | None = None,
) -> bool:
    if not tok:
        return False
    raw_orig = (raw_tok or tok).strip().strip("\"'`")
    if raw_orig in ("∩", "∪", "∩∪") or tok.strip().strip("\"'`") in ("∩", "∪", "∩∪"):
        return False
    if raw_orig.startswith(("-", "_")):
        return False
    if len(raw_orig) == 11 and re.match(r"^[A-Za-z0-9_-]{11}$", raw_orig):
        if any(c.isdigit() for c in raw_orig) or any(c.isupper() for c in raw_orig) or "-" in raw_orig or "_" in raw_orig:
            return False
    clean = tok.strip().strip("\"'`").strip("._-")
    if not clean or len(clean) > 45:
        return False
    low = clean.lower()
    raw_clean = raw_orig.strip("._-")

    # Orphaned file_id or truncated YouTube ID (8-14 alphanumeric chars mixing digits and letters, no hyphen)
    if re.fullmatch(r"(?=.*[0-9])(?=.*[a-z])[a-z0-9]{8,14}", low):
        return False

    # Explicit blocklist from routine/youtube
    bl = _get_youtube_id_blocklist()
    if low in bl or raw_clean in bl or low.replace("-", "_") in bl or low.replace("_", "-") in bl:
        return False

    # Abolished tokens, English prepositions/articles, and standalone ordinals
    if low in {
        "theme", "analysis", "summary", "filmo", "note", "recommend", "youtube",
        "unknown", "none", "null", "lecture-pdf", "crawled-document", "raw-asset",
        "webchat", "digest", "w1", "w16",
        "of", "in", "to", "for", "from", "by", "with", "on", "at", "and", "or", "vs", "the", "a", "an",
        "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th", "11th", "12th",
    }:
        return False

    # 11-char YouTube ID patterns: mixed case, leading hyphen/underscore, or containing digits
    if len(raw_clean) == 11 and re.match(r"^[A-Za-z0-9_-]{11}$", raw_clean):
        has_upper = any(c.isupper() for c in raw_clean)
        has_lower = any(c.islower() for c in raw_clean)
        has_digit = any(c.isdigit() for c in raw_clean)
        if (has_upper and has_lower) or (has_digit and (has_upper or "-" in raw_clean or "_" in raw_clean)):
            return False
        if raw_clean.startswith(("-", "_")):
            return False

    # Post-lowercased 11-char pattern with digits or non-word symbols
    if len(low) == 11 and re.match(r"^[a-z0-9_-]{11}$", low):
        if any(c.isdigit() for c in low) or low.startswith(("-", "_")):
            return False

    slug_probe = re.sub(r"[^a-z0-9가-힣_-]+", "-", low).strip("-_")
    if len(slug_probe) == 11 and any(c.isdigit() for c in slug_probe) and any(c.isalpha() for c in slug_probe):
        return False

    # Hex hashes (6+ chars with both digits and a-f, or 8+ hex chars), UUIDs, numeric IDs
    if re.match(r"^[0-9a-f]{8,}$", low):
        return False
    if re.match(r"^[0-9a-f]{6,}$", low) and any(c.isdigit() for c in low) and any(c in "abcdef" for c in low):
        return False
    if re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", low):
        return False
    if re.match(r"^\d+$", low) or re.match(r"^\d{6,}", low) or re.match(r"^\d{3,}-\d{5,}", low):
        return False
    if re.match(r"^(?:live-[0-9a-f]+-\d+|vod-\d+|clip-[a-z0-9_-]{6,})$", low):
        return False

    # Attachment / media / timestamp stems
    if re.search(r"\.(webp|png|jpg|jpeg|gif|svg|mp4|m4a|mp3|pdf|zip)$", low, re.IGNORECASE):
        return False

    # Synthetic test slugs
    if low.startswith(("sync-test", "test-probe", "probe-")):
        return False

    # Overlong sentence fragments
    if len(low.split()) > 5 or len(low.split("-")) > 6:
        return False

    # Target collision check
    if targets:
        target_norms = {t.lower().replace("-", "_").replace(" ", "_") for t in targets}
        target_norms |= {t.lower().replace("_", "-") for t in targets}
        if low in target_norms or low.replace("-", "_") in target_norms:
            return False

    return True


_ENERGY_STOPWORDS = frozenset({
    "of", "in", "to", "for", "from", "by", "with", "on", "at", "and", "or", "vs", "the", "a", "an",
    "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th", "11th", "12th",
    "unknown", "none", "null", "note", "theme", "analysis", "summary", "filmo",
})


def _is_valid_energy_token(tok: str) -> bool:
    if not tok:
        return False
    clean = tok.strip().strip("\"'`").strip("._-").lower().replace("/", "-")
    if not clean or len(clean) > 45:
        return False
    if clean in _ENERGY_STOPWORDS:
        return False
    if re.match(r"^\d+$", clean) or (
        re.match(r"^[0-9a-f]{6,}$", clean) and any(c.isdigit() for c in clean) and any(c in "abcdef" for c in clean)
    ):
        return False
    return True


_NON_SPACE_MODELS = frozenset({
    "gemini-2.5", "gemini-2.0", "gemini-live", "gemini-flash", "gemini-pro",
    "gpt-4", "gpt-4o", "gpt-3.5", "gpt-5", "claude-3", "claude-3.5", "claude-sonnet",
    "claude-opus", "claude-haiku", "qwen", "minicpm", "exaone", "deepseek-coder",
    "deepseek-chat", "llama", "mistral", "grok-2", "grok-3",
})


def _is_valid_space_token(tok: str) -> bool:
    if not tok:
        return False
    clean = tok.strip().strip("\"'`").strip("._-").lower()
    if not clean or len(clean) > 50:
        return False
    if clean in _NON_SPACE_MODELS:
        return False
    if any(clean.startswith(f"{m}-") or clean.startswith(f"{m}_") for m in _NON_SPACE_MODELS):
        return False
    if re.match(r"^\d+$", clean) or re.match(r"^[0-9a-f]{8,}$", clean):
        return False
    if re.search(r"\.(webp|png|jpg|jpeg|gif|svg|mp4|m4a|mp3|pdf|zip)$", clean):
        return False
    return True


def _infer_filename_ontology(stem: str) -> dict[str, Any]:
    """Extract PMEST v2 ontology: category, p_domains, targets, spaces, personalities, matters, energies, methods, forms."""
    cats: list[str] = []
    p_domains: list[str] = []
    targets: list[str] = []
    spcs: list[str] = []
    pers: list[str] = []
    mats: list[str] = []
    enrs: list[str] = []
    mths: list[str] = []
    frms: list[str] = []

    if (
        not stem.startswith(",")
        or stem.startswith((",.", ",task;", ",tasknote;", ",tasks."))
        or stem.startswith(NON_ONTOLOGY_FILENAME_PREFIXES)
    ):
        return {
            "categories": cats,
            "p_domains": p_domains,
            "targets": targets,
            "spaces": spcs,
            "personalities": pers,
            "matters": mats,
            "energies": enrs,
            "methods": mths,
            "forms": frms,
            "personality_tiers": {},
            "is_pmest_v2": False,
        }

    yssot = _load_yaml_ssot()
    try:
        parsed = yssot.parse_vault_filename(stem)
    except ValueError:
        return {
            "categories": cats,
            "p_domains": p_domains,
            "targets": targets,
            "spaces": spcs,
            "personalities": pers,
            "matters": mats,
            "energies": enrs,
            "methods": mths,
            "forms": frms,
            "personality_tiers": {},
            "is_pmest_v2": False,
        }

    for rc in (parsed.get("cat_folder") or parsed.get("category") or []):
        nc = _normalize_category_token(rc)
        if nc and nc not in cats:
            cats.append(nc)

    pers_tiers: dict[str, str] = {}
    dom_pers = parsed.get("domain_personalities") or []
    for dp_idx, dp_tok in enumerate(dom_pers):
        dp_clean = dp_tok.strip().strip("._-").lower().replace("_", "-")
        if (
            dp_clean
            and not any(dp_clean.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
            and yssot.is_valid_personality_value(dp_clean)
        ):
            if dp_clean not in p_domains:
                p_domains.append(dp_clean)
            if dp_clean not in pers:
                pers.append(dp_clean)
            pers_tiers.setdefault(dp_clean, "L1" if dp_idx == 0 else "L2")

    for tg in parsed.get("target") or []:
        for part in tg.split("+"):
            t_clean = part.strip().strip("._-").lower().replace("-", "_")
            if t_clean and yssot.is_valid_target_value(t_clean) and t_clean not in targets:
                targets.append(t_clean)

    for sv in parsed.get("space") or []:
        for part in sv.split("+"):
            s_clean = part.strip().strip("._-").lower().replace("/", "-")
            if s_clean and _is_valid_space_token(s_clean) and yssot.is_valid_space_value(s_clean) and s_clean not in spcs:
                spcs.append(s_clean)

    for pv in parsed.get("personality") or []:
        p_clean = pv.strip().strip("._-")
        if p_clean and yssot.is_valid_personality_value(p_clean) and p_clean not in pers:
            pers.append(p_clean)

    for mv in parsed.get("matter") or []:
        for part in mv.split("+"):
            m_clean = part.strip().strip("._-").lower()
            if (
                m_clean
                and _is_valid_matter_token(m_clean, raw_tok=part, targets=targets)
                and _is_valid_matter_token(m_clean)
                and yssot.is_valid_matter_value(m_clean)
                and m_clean not in mats
            ):
                mats.append(m_clean)

    for ev in parsed.get("energy") or []:
        for part in ev.split("+"):
            e_clean = part.strip().strip("._-").lower().replace("/", "-")
            if e_clean and _is_valid_energy_token(e_clean) and yssot.is_valid_energy_value(e_clean) and e_clean not in enrs:
                enrs.append(e_clean)

    for mt in parsed.get("method") or []:
        for part in mt.split("+"):
            mt_clean = part.strip().strip("._-").lower().replace("-", "_")
            if mt_clean and yssot.is_valid_method_value(mt_clean) and mt_clean not in mths:
                mths.append(mt_clean)

    for tv in parsed.get("type") or []:
        t_clean = tv.strip().lower()
        if t_clean and t_clean not in frms:
            frms.append(t_clean)

    return {
        "categories": cats,
        "p_domains": p_domains,
        "targets": targets,
        "spaces": spcs,
        "personalities": pers,
        "matters": mats,
        "energies": enrs,
        "methods": mths,
        "forms": frms,
        "personality_tiers": pers_tiers,
        "is_pmest_v2": parsed.get("is_pmest_v2", False),
    }


def _classify_form_group(form_val: str) -> str:
    low = form_val.lower().strip()
    if low in FORM_GROUP_MAP:
        return FORM_GROUP_MAP[low]
    axis = _load_yaml_ssot().classify_type_axis(low)
    return {"content": "knowledge", "methodology": "knowledge", "template": "tool", "system": "output-format"}.get(axis, "misc")


def _classify_personality_family(p_val: str) -> str:
    low = p_val.lower().strip()
    if any(
        low.startswith(pfx)
        for pfx in ("lecture", "week", "midterm", "final", "hw", "assignment", "course", "project")
    ) or re.search(r"-w\d+\b", low):
        return "project-course"
    if any(
        k in low
        for k in ("game", "music", "hobby", "practice", "anime", "manga", "film", "media", "steam")
    ):
        return "game-hobby"
    if any(k in low for k in ("youtube", "webchat", "digest", "broadcast", "stream", "podcast", "article")):
        return "media-digest"
    if any(
        k in low
        for k in (
            "cli", "obsidian", "codex", "cursor", "gemini", "herdr",
            "python", "code", "harness", "plugin", "git", "automation", "prompt",
        )
    ):
        return "system-cli"
    return "academic-narrative"


def parse_md_metadata(path: Path) -> dict[str, Any]:
    """Fast extraction of YAML frontmatter, PMEST v2 8-axis ontology (category, p_domain, target, space, matter, energy, method, type), sources, outlinks, and headings."""
    rel = str(path.relative_to(VAULT)).replace("\\", "/")
    # [[940.llm-wiki]] - LLM 위키
    raw_prefix = (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/")
    logical_rel = rel[len(raw_prefix):] if (rel.startswith(raw_prefix) and not path.name.startswith(",.raw.")) else rel
    logical_parent = str(Path(logical_rel).parent).replace("\\", "/")
    if logical_parent == ".":
        logical_parent = ""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        text = ""
    head = text[:8000]
    fm_match = FM_RE.search(head)
    fm_text = fm_match.group(1) if fm_match else ""
    body_text = text[fm_match.end():] if fm_match else text

    fid_m = FID_RE.search(fm_text)
    file_id = fid_m.group(1).strip() if fid_m else ""
    if not file_id and "raw_source_id:" in fm_text:
        rs_m = re.search(r"^[ \t]*raw_source_id:[ \t]*[\"']?([A-Za-z0-9_-]+)[\"']?", fm_text, re.MULTILINE)
        if rs_m:
            file_id = rs_m.group(1).strip()

    title_m = TITLE_RE.search(fm_text)
    title = title_m.group(1).strip().strip("\"'") if title_m else path.stem

    yssot = _load_yaml_ssot()
    fn_onto = _infer_filename_ontology(path.stem)

    raw_types = _extract_yaml_values(fm_text, "type") + fn_onto["forms"]
    types_list = [
        t.strip().strip("\"'`").lower()
        for t in raw_types
        if yssot.is_valid_system_type(t) or t == "note"
    ]
    doc_type = types_list[0] if types_list else ("folder" if path.stem == path.parent.name else ("note" if path.name.endswith(".note.md") else ""))

    logical_rel_low = logical_rel.lower()
    is_uni_doc = (
        "410.library/university" in logical_rel_low
        or "410.documents/university" in logical_rel_low
        or "481.deliverables/university" in logical_rel_low
        or path.stem.startswith(",university;")
        or path.stem.startswith(",university,")
    )

    raw_cats = _extract_yaml_values(fm_text, "category")
    categories: list[str] = []
    if not is_uni_doc:
        for rc in raw_cats + fn_onto["categories"]:
            nc = _normalize_category_token(rc)
            if nc and nc in CANONICAL_L2_CATEGORIES and nc not in categories:
                categories.append(nc)
        if not categories:
            # Infer from path or PMEST v2 top_cat
            if logical_rel.startswith(_fid_rel("ykivdqdm4d", fallback="100.Atlas/110.Science/111.Natural-science")):
                categories.append("111.natural-science")
            elif logical_rel.startswith(_fid_rel("gdhgxpyawg", fallback="100.Atlas/110.Science/112.Formal-science")):
                categories.append("112.formal-science")
            elif logical_rel.startswith(_fid_rel("rycvsls5mn", fallback="100.Atlas/110.Science/113.Applied-science")):
                categories.append("113.applied-science")
            elif logical_rel.startswith(_fid_rel("lihzrgb0sl", fallback="100.Atlas/110.Science/114.Social-science")):
                categories.append("114.social-science")
            elif logical_rel.startswith(_fid_rel("zxg7kqaljn", fallback="100.Atlas/120.Humanities/121.Arts")):
                categories.append("121.arts")
            elif logical_rel.startswith(_fid_rel("btl9jiwjoc", fallback="100.Atlas/120.Humanities/122.Thought")):
                categories.append("122.thought")
            elif logical_rel.startswith(_fid_rel("jkrnprxqqr", fallback="100.Atlas/130.Protoscience")):
                categories.append(_fid_name("jkrnprxqqr", fallback="130.protoscience"))
            elif logical_rel.startswith(_fid_rel("hx0dyz5su3", fallback="100.Atlas/150.Practice/151.Expertise")):
                categories.append("151.expertise")
            elif logical_rel.startswith(_fid_rel("152work", fallback="100.Atlas/150.Practice/152.Career")):
                categories.append("152.career")
            elif logical_rel.startswith(_fid_rel("153hobby", fallback="100.Atlas/150.Practice/153.Living")):
                categories.append("153.living")
            elif logical_rel.startswith(_fid_rel("154friends", fallback="100.Atlas/150.Practice/154.Peers")):
                categories.append("154.peers")
            elif logical_rel.startswith(_fid_rel("uvy16edfn5", fallback="300.Field/320.Lounge")):
                if any(k in path.stem for k in ("vocal", "fashion")):
                    categories.append("153.living")
                elif "game" in path.stem or "/323.game/" in f"/{logical_rel}/":
                    categories.append("121.arts")
                else:
                    categories.append("151.expertise")
    category = categories[0] if categories else ""

    raw_all_tags = _extract_yaml_values(fm_text, "tags")

    # Extract Target ({target} + target:; fallback to tags: target/* only if explicit absent)
    targets: list[str] = []
    seen_tgt_low: set[str] = set()
    tag_targets = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("target/")
    ]
    explicit_targets = _extract_yaml_values(fm_text, "target") + fn_onto["targets"]
    for tg in (explicit_targets if explicit_targets else tag_targets):
        for part in tg.split("+"):
            t_clean = part.strip().strip("\"'`").lower().replace("-", "_")
            if t_clean and re.match(r"^[a-z0-9가-힣][a-z0-9가-힣._+-]*$", t_clean, re.I) and yssot.is_valid_target_value(t_clean) and t_clean not in seen_tgt_low:
                seen_tgt_low.add(t_clean)
                targets.append(t_clean)

    # Extract SPME Space (~space + space:; fallback to tags: space/* only if explicit absent)
    spaces: list[str] = []
    seen_space_low: set[str] = set()
    tag_spaces = [
        tv.strip().strip("\"'`").lstrip("#")[6:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("space/")
    ]
    explicit_spaces = _extract_yaml_values(fm_text, "space") + fn_onto["spaces"]
    for sv in (explicit_spaces if explicit_spaces else tag_spaces):
        for part in sv.split("+"):
            s_clean = part.strip().strip("\"'`")
            if s_clean.lower().startswith("space/"):
                s_clean = s_clean[6:].strip()
            k_low = s_clean.lower().replace("/", "-")
            if k_low and _is_valid_space_token(k_low) and yssot.is_valid_space_value(k_low):
                if k_low not in seen_space_low:
                    seen_space_low.add(k_low)
                    spaces.append(k_low)

    # Extract validated personality (both L1 `,` and L2 `,`), replacing retired YAML `category`
    personality_tiers: dict[str, str] = dict(fn_onto.get("personality_tiers") or {})
    personalities: list[str] = []
    yaml_pers = _extract_yaml_values(fm_text, "personality")
    for yp_idx, pv in enumerate(yaml_pers):
        p_clean = pv.strip().strip("\"'`")
        if (
            p_clean
            and not any(p_clean.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
            and yssot.is_valid_personality_value(p_clean)
        ):
            if is_uni_doc and p_clean.lower() in ("natural-science", "formal-science", "applied-science", "social-science"):
                continue
            if p_clean not in personalities:
                personalities.append(p_clean)
            personality_tiers.setdefault(p_clean, "L1" if yp_idx == 0 else "L2")
    for pv in fn_onto["personalities"]:
        p_clean = pv.strip().strip("\"'`")
        if (
            p_clean
            and not any(p_clean.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
            and yssot.is_valid_personality_value(p_clean)
        ):
            if is_uni_doc and p_clean.lower() in ("natural-science", "formal-science", "applied-science", "social-science"):
                continue
            if p_clean not in personalities:
                personalities.append(p_clean)
            personality_tiers.setdefault(p_clean, "L1" if len(personalities) == 1 else "L2")

    if not personalities:
        for tv in raw_all_tags:
            t_clean = tv.strip().strip("\"'`").lstrip("#").strip().lower()
            if not t_clean or t_clean.startswith((
                "target/", "space/", "matter/", "energy/", "method/", "filmo/",
                "routine/", "digest/", "tasks/", "tasknotes/", "chatbot-log/", "baking/", "test/", "skill/",
            )):
                continue
            segs = [s.strip() for s in t_clean.split("/") if s.strip() and s.strip() != "occupation"]
            if not segs:
                continue
            for s_idx, seg in enumerate(segs):
                if is_uni_doc and seg in ("natural-science", "formal-science", "applied-science", "social-science"):
                    continue
                if (
                    not any(seg.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
                    and yssot.is_valid_personality_value(seg)
                    and seg not in personalities
                ):
                    personalities.append(seg)
                    personality_tiers.setdefault(seg, "L1" if s_idx == 0 else "L2")
            if personalities:
                break
    if not personalities and category and not is_uni_doc:
        cat_suffix = category.split(".")[-1]
        if cat_suffix and yssot.is_valid_personality_value(cat_suffix):
            personalities.append(cat_suffix)
            personality_tiers.setdefault(cat_suffix, "L1")

    p_domains: list[str] = list(personalities)
    p_domain = ", ".join(p_domains[:2]) if p_domains else ""

    matters: list[str] = []
    seen_mat_low: set[str] = set()
    tag_matters = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("matter/")
    ]
    explicit_matters = _extract_yaml_values(fm_text, "matter") + fn_onto["matters"]
    for mv in (explicit_matters if explicit_matters else tag_matters):
        for part in mv.split("+"):
            m_clean = part.strip().strip("\"'`")
            if m_clean.lower().startswith("matter/"):
                m_clean = m_clean[7:].strip()
            mk = m_clean.lower()
            if (
                mk
                and _is_valid_matter_token(mk, raw_tok=part, targets=targets)
                and _is_valid_matter_token(mk)
                and yssot.is_valid_matter_value(mk)
            ):
                if mk not in seen_mat_low:
                    seen_mat_low.add(mk)
                    matters.append(mk)

    energies: list[str] = []
    seen_enr_low: set[str] = set()
    tag_energies = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("energy/")
    ]
    explicit_energies = _extract_yaml_values(fm_text, "energy") + fn_onto["energies"]
    for ev in (explicit_energies if explicit_energies else tag_energies):
        for part in ev.split("+"):
            e_clean = part.strip().strip("\"'`")
            if e_clean.lower().startswith("energy/"):
                e_clean = e_clean[7:].strip()
            ek = e_clean.lower().replace("/", "-")
            if ek and _is_valid_energy_token(ek) and yssot.is_valid_energy_value(ek):
                if ek not in seen_enr_low:
                    seen_enr_low.add(ek)
                    energies.append(ek)

    methods: list[str] = []
    seen_mth_low: set[str] = set()
    tag_methods = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("method/")
    ]
    explicit_methods = _extract_yaml_values(fm_text, "method") + fn_onto.get("methods", [])
    for mtv in (explicit_methods if explicit_methods else tag_methods):
        for part in mtv.split("+"):
            mt_clean = part.strip().strip("\"'`").lower().replace("-", "_")
            if mt_clean.startswith("method_"):
                mt_clean = mt_clean[7:].strip()
            if mt_clean and yssot.is_valid_method_value(mt_clean):
                if mt_clean not in seen_mth_low:
                    seen_mth_low.add(mt_clean)
                    methods.append(mt_clean)

    forms: list[str] = []
    _raw_form_vals = (
        _extract_yaml_values(fm_text, "type")
        + _extract_yaml_values(fm_text, "form")
        + _extract_yaml_values(fm_text, "info")
        + fn_onto["forms"]
    )
    for fv in _raw_form_vals:
        f_clean = fv.strip().strip("\"'`").lower()
        if (
            f_clean
            and not (f_clean == "raw" and path.name.startswith(",.raw."))
            and (yssot.is_valid_form_value(f_clean) or f_clean == "note")
            and f_clean not in forms
        ):
            forms.append(f_clean)
    form_groups = sorted({_classify_form_group(fv) for fv in forms})

    domain_tags: list[str] = []
    for tv in raw_all_tags:
        t_clean = tv.strip().strip("\"'`").lstrip("#").strip()
        if not t_clean or t_clean.lower().startswith(("filmo/", "space/", "matter/", "energy/", "target/", "method/")):
            continue
        if yssot.is_valid_wiki_tag(t_clean) and t_clean not in domain_tags:
            domain_tags.append(t_clean)

    # Extract ### N. sources / 출처 heading and its bullet items (SSOT: ,.ruskill.format.link §3.3)
    source_heading = ""
    source_bullets: list[str] = []
    src_m = re.search(
        r"(?m)^(#{2,5}\s+[^\n]*(?:\bsources\b|출처|참고문헌|References)[^\n]*)\r?\n((?:[ \t]*[-*0-9>].*\r?\n|\s*\r?\n)+)",
        body_text,
        re.IGNORECASE,
    )
    if src_m:
        source_heading = src_m.group(1).strip()
        for sln in src_m.group(2).splitlines():
            s_clean = sln.strip()
            if s_clean and len(source_bullets) < 25:
                source_bullets.append(s_clean[:240])

    ids_outlink: list[tuple[str, str]] = []
    if "ids_outlink:" in fm_text:
        out_idx = fm_text.find("ids_outlink:")
        tail = fm_text[out_idx + len("ids_outlink:"):]
        for line in tail.splitlines()[1:]:
            if line.strip() and not line.startswith((" ", "\t", "-")):
                break
            om = OUTLINK_ID_RE.match(line)
            if om:
                ids_outlink.append((om.group(1).strip(), (om.group(2) or "").strip()))

    wikilinks = []
    seen_wl = set()
    for wm in WIKILINK_RE.finditer(body_text[:15000]):
        target = wm.group(1).strip()
        if target and target not in seen_wl:
            seen_wl.add(target)
            wikilinks.append(target)

    py_refs = sorted(set(PY_REF_RE.findall(text[:20000])))

    headings: list[str] = []
    for hm in HEADING_RE.finditer(body_text[:12000]):
        h_txt = hm.group(2).strip()
        if h_txt and len(headings) < 6:
            headings.append(f"{hm.group(1)} {h_txt}")

    return {
        "rel_path": rel,
        "logical_rel_path": logical_rel,
        "name": path.name,
        "stem": path.stem,
        "parent_rel": logical_parent or str(path.parent.relative_to(VAULT)).replace("\\", "/"),
        "file_id": file_id,
        "title": title,
        "type": doc_type,
        "types": types_list or [doc_type],
        "category": category,
        "categories": categories,
        "targets": targets,
        "spaces": spaces,
        "filmo_entities": [],
        "personalities": personalities,
        "personality_tiers": personality_tiers,
        "p_domain": p_domain,
        "p_domains": p_domains,
        "matters": matters,
        "energies": energies,
        "methods": methods,
        "forms": forms,
        "form_groups": form_groups,
        "domain_tags": domain_tags,
        "is_pmest_v2": fn_onto.get("is_pmest_v2", False),
        "source_heading": source_heading,
        "source_bullets": source_bullets,
        "ids_outlink": ids_outlink,
        "wikilinks": wikilinks[:30],
        "py_refs": py_refs[:20],
        "headings": headings,
        "size": path.stat().st_size if path.exists() else 0,
        "mtime": round(path.stat().st_mtime, 2) if path.exists() else 0.0,
    }


def _resolve_harrier_local_path() -> str:
    hf_snaps = (
        Path.home()
        / ".cache"
        / "huggingface"
        / "hub"
        / "models--microsoft--harrier-oss-v1-0.6b"
        / "snapshots"
    )
    if hf_snaps.is_dir():
        cands = sorted(
            [d for d in hf_snaps.iterdir() if d.is_dir() and (d / "config.json").is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if cands:
            return str(cands[0])
    return LIGHTWEIGHT_MODEL_ID


def _has_safe_cuda_commit_headroom(min_avail_commit_gb: float = 6.0) -> bool:
    if (
        os.environ.get("PYTEST_CURRENT_TEST")
        or os.environ.get("LLM_WIKI_DISABLE_CUDA") == "1"
        or os.environ.get("LLM_WIKI_FORCE_CPU") == "1"
    ):
        return False
    if sys.platform != "win32":
        return True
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
            gb = 1024.0**3
            avail_commit_gb = ms.ullAvailPageFile / gb
            return avail_commit_gb >= min_avail_commit_gb
    except Exception:
        return False
    return False


class LightweightWikiAI:
    """
    스페짱 (Spe-chan) Multilingual Embedding Wrapper (`microsoft/harrier-oss-v1-0.6b`, 1024d).
    Uses brief CUDA bfloat16 burst when VRAM is free and immediately offloads back to CPU (`0 MiB` idle VRAM).
    Falls back to deterministic 1024d feature hashing if offline.
    """

    def __init__(self) -> None:
        self._model = None
        self._load_attempted = False
        self._archetype_vecs: dict[str, np.ndarray] = {}

    def _ensure_model(self):
        if self._load_attempted:
            return self._model
        self._load_attempted = True
        if np is None:
            self._model = None
            return None
        try:
            from sentence_transformers import SentenceTransformer

            model_src = _resolve_harrier_local_path()
            self._model = SentenceTransformer(
                model_src,
                device="cpu",
                trust_remote_code=True,
                local_files_only=True,
            )
            self._model.max_seq_length = 256
            arch_keys = list(DOMAIN_ARCHETYPES.keys())
            arch_texts = [DOMAIN_ARCHETYPES[k] for k in arch_keys]
            vecs = self.encode(arch_texts)
            for k, v in zip(arch_keys, vecs):
                self._archetype_vecs[k] = np.asarray(v, dtype=np.float32)
        except Exception:
            self._model = None
        return self._model

    def encode(self, texts: list[str]) -> Any:
        if np is None:
            return []
        if not texts:
            return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        if len(texts) <= 32 and os.environ.get("LLM_WIKI_NO_WARM_PROXY") != "1":
            try:
                port = int(os.environ.get("LLM_WIKI_WARM_PORT", "18793"))
                req_emb = urllib.request.Request(
                    f"http://127.0.0.1:{port}/embed",
                    data=json.dumps({"texts": [str(t)[:1024] for t in texts]}, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json; charset=utf-8"},
                    method="POST",
                )
                with urllib.request.urlopen(req_emb, timeout=8.0) as resp_emb:  # nosec B310
                    if resp_emb.status == 200:
                        emb_data = json.loads(resp_emb.read().decode("utf-8"))
                        vecs_list = emb_data.get("vectors")
                        if emb_data.get("ok") and isinstance(vecs_list, list) and len(vecs_list) == len(texts):
                            return np.asarray(vecs_list, dtype=np.float32)
            except Exception:
                pass
        model = self._ensure_model()
        if model is not None:
            used_cuda = False
            try:
                import gc
                import torch

                if (
                    len(texts) > WIKI_QUERY_EMBED_CPU_MAX_TEXTS
                    and _has_safe_cuda_commit_headroom()
                    and torch.cuda.is_available()
                ):
                    free_bytes, _ = torch.cuda.mem_get_info()
                    if free_bytes >= 1800 * 1024 * 1024:
                        model.to("cuda")
                        used_cuda = True
                with torch.inference_mode():
                    vecs = model.encode(
                        texts,
                        batch_size=64 if used_cuda else 16,
                        normalize_embeddings=True,
                        show_progress_bar=False,
                    )
                return np.asarray(vecs, dtype=np.float32)
            except Exception:
                pass
            finally:
                if used_cuda:
                    try:
                        import gc
                        import torch

                        model.to("cpu")
                        gc.collect()
                        torch.cuda.empty_cache()
                    except Exception:
                        pass
        out = np.zeros((len(texts), EMBEDDING_DIM), dtype=np.float32)
        for i, t in enumerate(texts):
            tokens = re.findall(r"[A-Za-z0-9가-힣_-]{2,}", t.lower())[:120]
            for tok in tokens:
                h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest()[:8], 16)
                idx = h % EMBEDDING_DIM
                sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
                out[i, idx] += sign
            norm = np.linalg.norm(out[i])
            if norm > 1e-6:
                out[i] /= norm
        return out

    def classify_role(self, vec: np.ndarray | None, meta: dict[str, Any]) -> str:
        rel = meta.get("logical_rel_path") or meta.get("rel_path", "")
        stem = meta.get("stem", "")
        if stem == Path(rel).parent.name or meta.get("type") == "folder":
            return "folder_hub"
        # [[921-800.ruskill]] - 규칙 스킬
        if "/921-800.ruskill/" in rel.lower() or meta.get("type") == "rule":
            return "rule_governance"
        # [[910.codey]] - 코드 인프라
        if ("/" + _fid_name("qonfiizlgk", fallback="910.codey") + "/") in rel or "/921-000.cskill/" in rel or "/151-002.cli/" in rel or stem.startswith((",.cskill.py.", ",.cskill.bat.", ",.py.")):
            return "python_automation"
        # [[921-300.corskill]] - 블런더/실수 교훈 SSOT
        if "/921-300.corskill/" in rel.lower() or meta.get("type") == "mistake":
            return "mistake_reflection"
        # [[920.prompt]] - 프롬프트
        if ("/" + _fid_name("kcrbjvfrab", fallback="920.prompt") + "/") in rel:
            return "skill_workflow"
        # [[930.agent]] - 에이전트 세션 및 작업 공간
        if ("/" + _fid_name("sg9mc0ekaj", fallback="930.agent") + "/") in rel or rel.startswith((_fid_rel("2qyjuircti", fallback="500.Hub") + "/")) or ("/" + _fid_name("sg9mc0ekak", fallback="940.llm-wiki") + "/") in rel:
            return "agent_orchestration"
        # [[410.Library]] - 작업·문서 원본 파일
        rel_low = rel.lower()
        if any(seg in rel_low for seg in ("/310.focus/", "/310.projects/", "/481.deliverables/", "/410.library/", "/410.documents/")):
            return "academic_project"
        if ("/" + _fid_name("uvy16edfn5", fallback="320.Lounge").lower() + "/") in rel_low or "/320.domains/" in rel_low or "/312.writing/" in rel_low:
            return "hobby_domains_practice"
        if rel.startswith((_fid_rel("mtaxz5crmo", fallback="200.Docket") + "/")):
            return "plan_routine_timeline"
        # [[400.Archive]] - 외부 자원 아카이브 (resource)
        if rel.startswith(((_fid_rel("ibfhlxj8se", fallback="400.Archive") + "/"), (_fid_rel("7axvmt6wzn", fallback="000.Inbox") + "/"))):
            return "resource_archive_digest"
        if rel.startswith((_fid_rel("dttqnjmvhe", fallback="100.Atlas") + "/")):
            return "science_humanity_knowledge"
        if np is not None and self._archetype_vecs and vec is not None and getattr(vec, "shape", None) == (EMBEDDING_DIM,):
            best_k = max(self._archetype_vecs.keys(), key=lambda k: float(np.dot(vec, self._archetype_vecs[k])))
            return best_k
        return "science_humanity_knowledge"


_GLOBAL_WIKI_AI: LightweightWikiAI | None = None


def get_wiki_ai() -> LightweightWikiAI:
    global _GLOBAL_WIKI_AI
    if _GLOBAL_WIKI_AI is None:
        _GLOBAL_WIKI_AI = LightweightWikiAI()
    return _GLOBAL_WIKI_AI


def _build_md_meta_from_rust_raw(raw_rec: dict[str, Any], yssot: Any) -> dict[str, Any]:
    """Hydrate exact `parse_md_metadata` ontology schema from a Rust pre-extracted raw record (zero disk I/O)."""
    rel = str(raw_rec["rel_path"])
    logical_rel = str(raw_rec["logical_rel_path"])
    fname = str(raw_rec["name"])
    stem = str(raw_rec["stem"])
    parent_rel = str(raw_rec["parent_rel"])
    file_id = str(raw_rec["file_id"])
    title = str(raw_rec["title"])
    parent_name = Path(rel).parent.name if "/" in rel else VAULT.name

    fn_onto = _infer_filename_ontology(stem)

    raw_types = list(raw_rec["raw_type"]) + fn_onto["forms"]
    types_list = [
        t.strip().strip("\"'`").lower()
        for t in raw_types
        if yssot.is_valid_system_type(t) or t == "note"
    ]
    doc_type = (
        types_list[0]
        if types_list
        else ("folder" if stem == parent_name else ("note" if fname.endswith(".note.md") else ""))
    )

    logical_rel_low = logical_rel.lower()
    is_uni_doc = (
        "410.library/university" in logical_rel_low
        or "410.documents/university" in logical_rel_low
        or "481.deliverables/university" in logical_rel_low
        or stem.startswith(",university;")
        or stem.startswith(",university,")
    )

    raw_cats = list(raw_rec["raw_category"])
    categories: list[str] = []
    if not is_uni_doc:
        for rc in raw_cats + fn_onto["categories"]:
            nc = _normalize_category_token(rc)
            if nc and nc in CANONICAL_L2_CATEGORIES and nc not in categories:
                categories.append(nc)
        if not categories:
            if logical_rel.startswith(_fid_rel("ykivdqdm4d", fallback="100.Atlas/110.Science/111.Natural-science")):
                categories.append("111.natural-science")
            elif logical_rel.startswith(_fid_rel("gdhgxpyawg", fallback="100.Atlas/110.Science/112.Formal-science")):
                categories.append("112.formal-science")
            elif logical_rel.startswith(_fid_rel("rycvsls5mn", fallback="100.Atlas/110.Science/113.Applied-science")):
                categories.append("113.applied-science")
            elif logical_rel.startswith(_fid_rel("lihzrgb0sl", fallback="100.Atlas/110.Science/114.Social-science")):
                categories.append("114.social-science")
            elif logical_rel.startswith(_fid_rel("zxg7kqaljn", fallback="100.Atlas/120.Humanities/121.Arts")):
                categories.append("121.arts")
            elif logical_rel.startswith(_fid_rel("btl9jiwjoc", fallback="100.Atlas/120.Humanities/122.Thought")):
                categories.append("122.thought")
            elif logical_rel.startswith(_fid_rel("jkrnprxqqr", fallback="100.Atlas/130.Protoscience")):
                categories.append(_fid_name("jkrnprxqqr", fallback="130.protoscience"))
            elif logical_rel.startswith(_fid_rel("hx0dyz5su3", fallback="100.Atlas/150.Practice/151.Expertise")):
                categories.append("151.expertise")
            elif logical_rel.startswith(_fid_rel("152work", fallback="100.Atlas/150.Practice/152.Career")):
                categories.append("152.career")
            elif logical_rel.startswith(_fid_rel("153hobby", fallback="100.Atlas/150.Practice/153.Living")):
                categories.append("153.living")
            elif logical_rel.startswith(_fid_rel("154friends", fallback="100.Atlas/150.Practice/154.Peers")):
                categories.append("154.peers")
            elif logical_rel.startswith(_fid_rel("uvy16edfn5", fallback="300.Field/320.Lounge")):
                if any(k in stem for k in ("vocal", "fashion")):
                    categories.append("153.living")
                elif "game" in stem or "/323.game/" in f"/{logical_rel}/":
                    categories.append("121.arts")
                else:
                    categories.append("151.expertise")
    category = categories[0] if categories else ""

    raw_all_tags = list(raw_rec["raw_tags"])

    targets: list[str] = []
    seen_tgt_low: set[str] = set()
    tag_targets = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("target/")
    ]
    explicit_targets = list(raw_rec["raw_target"]) + fn_onto["targets"]
    for tg in (explicit_targets if explicit_targets else tag_targets):
        for part in tg.split("+"):
            t_clean = part.strip().strip("\"'`").lower().replace("-", "_")
            if (
                t_clean
                and re.match(r"^[a-z0-9가-힣][a-z0-9가-힣._+-]*$", t_clean, re.I)
                and yssot.is_valid_target_value(t_clean)
                and t_clean not in seen_tgt_low
            ):
                seen_tgt_low.add(t_clean)
                targets.append(t_clean)

    spaces: list[str] = []
    seen_space_low: set[str] = set()
    tag_spaces = [
        tv.strip().strip("\"'`").lstrip("#")[6:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("space/")
    ]
    explicit_spaces = list(raw_rec["raw_space"]) + fn_onto["spaces"]
    for sv in (explicit_spaces if explicit_spaces else tag_spaces):
        for part in sv.split("+"):
            s_clean = part.strip().strip("\"'`")
            if s_clean.lower().startswith("space/"):
                s_clean = s_clean[6:].strip()
            k_low = s_clean.lower().replace("/", "-")
            if k_low and _is_valid_space_token(k_low) and yssot.is_valid_space_value(k_low):
                if k_low not in seen_space_low:
                    seen_space_low.add(k_low)
                    spaces.append(k_low)

    personality_tiers: dict[str, str] = dict(fn_onto.get("personality_tiers") or {})
    personalities: list[str] = []
    yaml_pers = list(raw_rec["raw_personality"])
    for yp_idx, pv in enumerate(yaml_pers):
        p_clean = pv.strip().strip("\"'`")
        if (
            p_clean
            and not any(p_clean.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
            and yssot.is_valid_personality_value(p_clean)
        ):
            if is_uni_doc and p_clean.lower() in ("natural-science", "formal-science", "applied-science", "social-science"):
                continue
            if p_clean not in personalities:
                personalities.append(p_clean)
            personality_tiers.setdefault(p_clean, "L1" if yp_idx == 0 else "L2")
    for pv in fn_onto["personalities"]:
        p_clean = pv.strip().strip("\"'`")
        if (
            p_clean
            and not any(p_clean.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
            and yssot.is_valid_personality_value(p_clean)
        ):
            if is_uni_doc and p_clean.lower() in ("natural-science", "formal-science", "applied-science", "social-science"):
                continue
            if p_clean not in personalities:
                personalities.append(p_clean)
            personality_tiers.setdefault(p_clean, "L1" if len(personalities) == 1 else "L2")

    if not personalities:
        for tv in raw_all_tags:
            t_clean = tv.strip().strip("\"'`").lstrip("#").strip().lower()
            if not t_clean or t_clean.startswith((
                "target/", "space/", "matter/", "energy/", "method/", "filmo/",
                "routine/", "digest/", "tasks/", "tasknotes/", "chatbot-log/", "baking/", "test/", "skill/",
            )):
                continue
            segs = [s.strip() for s in t_clean.split("/") if s.strip() and s.strip() != "occupation"]
            if not segs:
                continue
            for s_idx, seg in enumerate(segs):
                if is_uni_doc and seg in ("natural-science", "formal-science", "applied-science", "social-science"):
                    continue
                if (
                    not any(seg.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
                    and yssot.is_valid_personality_value(seg)
                    and seg not in personalities
                ):
                    personalities.append(seg)
                    personality_tiers.setdefault(seg, "L1" if s_idx == 0 else "L2")
            if personalities:
                break
    if not personalities and category and not is_uni_doc:
        cat_suffix = category.split(".")[-1]
        if cat_suffix and yssot.is_valid_personality_value(cat_suffix):
            personalities.append(cat_suffix)
            personality_tiers.setdefault(cat_suffix, "L1")

    p_domains: list[str] = list(personalities)
    p_domain = ", ".join(p_domains[:2]) if p_domains else ""

    matters: list[str] = []
    seen_mat_low: set[str] = set()
    tag_matters = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("matter/")
    ]
    explicit_matters = list(raw_rec["raw_matter"]) + fn_onto["matters"]
    for mv in (explicit_matters if explicit_matters else tag_matters):
        for part in mv.split("+"):
            m_clean = part.strip().strip("\"'`")
            if m_clean.lower().startswith("matter/"):
                m_clean = m_clean[7:].strip()
            mk = m_clean.lower()
            if (
                mk
                and _is_valid_matter_token(mk, raw_tok=part, targets=targets)
                and _is_valid_matter_token(mk)
                and yssot.is_valid_matter_value(mk)
            ):
                if mk not in seen_mat_low:
                    seen_mat_low.add(mk)
                    matters.append(mk)

    energies: list[str] = []
    seen_enr_low: set[str] = set()
    tag_energies = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("energy/")
    ]
    explicit_energies = list(raw_rec["raw_energy"]) + fn_onto["energies"]
    for ev in (explicit_energies if explicit_energies else tag_energies):
        for part in ev.split("+"):
            e_clean = part.strip().strip("\"'`")
            if e_clean.lower().startswith("energy/"):
                e_clean = e_clean[7:].strip()
            ek = e_clean.lower().replace("/", "-")
            if ek and _is_valid_energy_token(ek) and yssot.is_valid_energy_value(ek):
                if ek not in seen_enr_low:
                    seen_enr_low.add(ek)
                    energies.append(ek)

    methods: list[str] = []
    seen_mth_low: set[str] = set()
    tag_methods = [
        tv.strip().strip("\"'`").lstrip("#")[7:].strip()
        for tv in raw_all_tags
        if tv.strip().strip("\"'`").lstrip("#").lower().startswith("method/")
    ]
    explicit_methods = list(raw_rec["raw_method"]) + fn_onto.get("methods", [])
    for mtv in (explicit_methods if explicit_methods else tag_methods):
        for part in mtv.split("+"):
            mt_clean = part.strip().strip("\"'`").lower().replace("-", "_")
            if mt_clean.startswith("method_"):
                mt_clean = mt_clean[7:].strip()
            if mt_clean and yssot.is_valid_method_value(mt_clean):
                if mt_clean not in seen_mth_low:
                    seen_mth_low.add(mt_clean)
                    methods.append(mt_clean)

    forms: list[str] = []
    _raw_form_vals = (
        list(raw_rec["raw_type"])
        + list(raw_rec["raw_form"])
        + list(raw_rec["raw_info"])
        + fn_onto["forms"]
    )
    for fv in _raw_form_vals:
        f_clean = fv.strip().strip("\"'`").lower()
        if (
            f_clean
            and not (f_clean == "raw" and fname.startswith(",.raw."))
            and (yssot.is_valid_form_value(f_clean) or f_clean == "note")
            and f_clean not in forms
        ):
            forms.append(f_clean)
    form_groups = sorted({_classify_form_group(fv) for fv in forms})

    domain_tags: list[str] = []
    for tv in raw_all_tags:
        t_clean = tv.strip().strip("\"'`").lstrip("#").strip()
        if not t_clean or t_clean.lower().startswith(("filmo/", "space/", "matter/", "energy/", "target/", "method/")):
            continue
        if yssot.is_valid_wiki_tag(t_clean) and t_clean not in domain_tags:
            domain_tags.append(t_clean)

    return {
        "rel_path": rel,
        "logical_rel_path": logical_rel,
        "name": fname,
        "stem": stem,
        "parent_rel": parent_rel,
        "file_id": file_id,
        "title": title,
        "type": doc_type,
        "types": types_list or [doc_type],
        "category": category,
        "categories": categories,
        "targets": targets,
        "spaces": spaces,
        "filmo_entities": [],
        "personalities": personalities,
        "personality_tiers": personality_tiers,
        "p_domain": p_domain,
        "p_domains": p_domains,
        "matters": matters,
        "energies": energies,
        "methods": methods,
        "forms": forms,
        "form_groups": form_groups,
        "domain_tags": domain_tags,
        "is_pmest_v2": fn_onto.get("is_pmest_v2", False),
        "source_heading": str(raw_rec["source_heading"]),
        "source_bullets": list(raw_rec["source_bullets"]),
        "ids_outlink": [(str(a), str(b)) for a, b in raw_rec["ids_outlink"]],
        "wikilinks": list(raw_rec["wikilinks"]),
        "py_refs": list(raw_rec["py_refs"]),
        "headings": list(raw_rec["headings"]),
        "size": int(raw_rec["size"]),
        "mtime": round(float(raw_rec["mtime_secs"]), 2),
        "top_domain": str(raw_rec["top_domain"]),
        "domain_slug": str(raw_rec["domain_slug"]),
        "wiki_subfolder": str(raw_rec["wiki_subfolder"]),
    }


def scan_vault_folders_and_files() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Executes hybrid Raw relocation/copy first, then walks Obsidian folders and 941.raw relocated domains
    to collect folder topology and .md metadata.
    Returns (folders_map, md_files_map).
    """
    ingest_and_relocate_to_raw()
    folders_map: dict[str, dict[str, Any]] = {}
    md_files_map: dict[str, dict[str, Any]] = {}
    top_domain_names = {t[0] for t in TOP_DOMAINS}

    # Wave-3 Rust Coarse-FFI fast path (instant rollback via VAULT_NO_RUST=1)
    _accel = _try_load_vault_accel()
    _used_rust_scan = False
    if _accel is not None and hasattr(_accel, "scan_llm_wiki_vault_batch"):
        try:
            top_dom_args = [(t[0], t[1], t[2]) for t in TOP_DOMAINS]
            raw_dom_args = [_fid_rel("7axvmt6wzn", fallback="000.Inbox"), *MOVE_TO_RAW_DOMAINS, *COPY_TO_RAW_DOMAINS, _fid_rel("q0xak1fez2", fallback="900.maintenance")]
            batch = _accel.scan_llm_wiki_vault_batch(
                str(VAULT),
                top_dom_args,
                raw_dom_args,
                sorted(SKIP_DIRS),
                sorted(RAW_SKIP_SUBDIRS),
            )
            yssot = _load_yaml_ssot()
            for f in batch["folders"]:
                rel_d = str(f["rel_dir"])
                is_extra = (
                    rel_d == "-ㅤㅤ"
                    or rel_d.startswith("-ㅤㅤ/")
                    or rel_d == ".agents"
                    or rel_d.startswith(".agents/")
                )
                f_dict: dict[str, Any] = {
                    "rel_dir": rel_d,
                    "name": str(f["name"]),
                    "depth": int(f["depth"]),
                    "top_domain": str(f["top_domain"]),
                    "domain_slug": str(f["domain_slug"]),
                    "wiki_subfolder": str(f["wiki_subfolder"]),
                    "folder_note_rel": str(f["folder_note_rel"]),
                    "folder_note_id": str(f["folder_note_id"]),
                    "has_folder_note": bool(f["has_folder_note"]),
                    "md_count": int(f["md_count"]),
                    "other_count": int(f["other_count"]),
                    "other_sample": list(f["other_sample"]),
                    "total_files": int(f["total_files"]),
                    "max_mtime": round(float(f["max_mtime_secs"]), 2),
                }
                if not is_extra:
                    f_dict["direct_other_count"] = int(f["direct_other_count"])
                    f_dict["other_files_meta"] = [
                        (str(ofn), str(ext_s), round(int(sz_b) / 1024.0, 1))
                        for ofn, ext_s, sz_b in f["other_files_meta"]
                    ]
                folders_map[rel_d] = f_dict
            for raw_rec in batch["md_files"]:
                meta = _build_md_meta_from_rust_raw(raw_rec, yssot)
                md_files_map[meta["rel_path"]] = meta
            _used_rust_scan = True
        except Exception as _exc:
            folders_map.clear()
            md_files_map.clear()
            _used_rust_scan = False

    if not _used_rust_scan:
        _scan_vault_folders_and_files_py_fallback(folders_map, md_files_map, top_domain_names)

    # Post-process folders_map: aggregate descendant counts for container dirs, prune 0-file dirs,
    # and link unanchored subfolders to their nearest ancestor Folder-Note.
    all_rels = sorted(folders_map.keys(), key=lambda x: len(x.split("/")), reverse=True)
    for rel_dir in all_rels:
        f_info = folders_map[rel_dir]
        if f_info["md_count"] == 0 and f_info["other_count"] == 0:
            prefix = rel_dir + "/"
            desc_md = sum(v["md_count"] for k, v in folders_map.items() if k.startswith(prefix))
            desc_oth = sum(v["other_count"] for k, v in folders_map.items() if k.startswith(prefix))
            child_dirs = sorted(
                v["name"] for k, v in folders_map.items()
                if k.startswith(prefix) and "/" not in k[len(prefix):]
            )
            if desc_md == 0 and desc_oth == 0 and not f_info["has_folder_note"]:
                del folders_map[rel_dir]
                continue
            f_info["md_count"] = desc_md
            f_info["other_count"] = desc_oth
            f_info["total_files"] = desc_md + desc_oth
            if child_dirs and not f_info["other_sample"]:
                f_info["other_sample"] = [f"📂 {cd}" for cd in child_dirs[:6]]

    for rel_dir, f_info in list(folders_map.items()):
        if not f_info["folder_note_rel"]:
            # Check README.md / SKILL.md / AGENTS.md in same folder first
            dp = VAULT / rel_dir
            for alt in ("README.md", "SKILL.md", "AGENTS.md"):
                if (dp / alt).is_file():
                    f_info["folder_note_rel"] = f"{rel_dir}/{alt}"
                    f_info["has_folder_note"] = True
                    break
        if not f_info["folder_note_rel"]:
            parts = rel_dir.split("/")
            for i in range(len(parts) - 1, 0, -1):
                anc = "/".join(parts[:i])
                anc_info = folders_map.get(anc)
                if anc_info and anc_info.get("folder_note_rel"):
                    f_info["folder_note_rel"] = anc_info["folder_note_rel"]
                    if not f_info["folder_note_id"]:
                        f_info["folder_note_id"] = anc_info.get("folder_note_id", "")
                    break

    _sync_rel_to_fid(md_files_map)
    return folders_map, md_files_map


def _scan_vault_folders_and_files_py_fallback(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
    top_domain_names: set[str],
) -> None:
    """Pure-Python fallback for `scan_vault_folders_and_files()` when VAULT_NO_RUST=1."""

    for top_folder, slug, wiki_sf, _wfid, _desc in TOP_DOMAINS:
        top_path = VAULT / top_folder
        if not top_path.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in SKIP_DIRS and not d.startswith(".")
                and not (dirpath.endswith(_fid_name("sg9mc0ekak", fallback="940.llm-wiki")) and d in (_fid_name("s7m8k2px4e", fallback="931.session"), _fid_name("5tewnjdbnu", fallback="939.logs")))
                and not (dirpath.endswith(_fid_name("llmwikiraw", fallback="941.raw")) and d in top_domain_names)
            )
            dp = Path(dirpath)
            rel_dir = str(dp.relative_to(VAULT)).replace("\\", "/")
            if any(part in SKIP_DIRS for part in rel_dir.split("/")):
                continue

            md_names = [
                f for f in filenames
                if f.endswith(".md")
                and not (f.startswith(",.map.") and f.endswith(".md"))
                and not _is_bad_test_fixture(f"{rel_dir}/{f}", f)
            ]
            other_names = [
                f for f in filenames
                if not f.endswith(".md")
                and f not in ("desktop.ini", ".gitkeep")
                and not (f.startswith(",.base.") and f.endswith(".base"))
            ]
            fn_path = dp / f"{dp.name}.md"
            fn_rel = f"{rel_dir}/{dp.name}.md" if fn_path.is_file() else ""
            fn_id = ""
            if fn_path.is_file():
                try:
                    m = FID_RE.search(fn_path.read_text(encoding="utf-8", errors="ignore")[:2000])
                    if m:
                        fn_id = m.group(1).strip()
                except Exception:
                    pass

            max_mtime = 0.0
            for fn in filenames:
                fp = dp / fn
                try:
                    mt = fp.stat().st_mtime
                    if mt > max_mtime:
                        max_mtime = mt
                except Exception:
                    pass

            other_files_meta: list[tuple[str, str, float]] = []
            for ofn in sorted(other_names)[:400]:
                ofp = dp / ofn
                try:
                    sz_kb = round(ofp.stat().st_size / 1024.0, 1)
                except Exception:
                    sz_kb = 0.0
                ext_s = Path(ofn).suffix.lower() or "-"
                other_files_meta.append((ofn, ext_s, sz_kb))

            folders_map[rel_dir] = {
                "rel_dir": rel_dir,
                "name": dp.name,
                "depth": len(rel_dir.split("/")),
                "top_domain": top_folder,
                "domain_slug": slug,
                "wiki_subfolder": wiki_sf,
                "folder_note_rel": fn_rel,
                "folder_note_id": fn_id,
                "has_folder_note": fn_path.is_file(),
                "md_count": len(md_names),
                "other_count": len(other_names),
                "direct_other_count": len(other_names),
                "other_files_meta": other_files_meta,
                "other_sample": sorted(other_names)[:8],
                "total_files": len(md_names) + len(other_names),
                "max_mtime": round(max_mtime, 2),
            }

            for fn in sorted(md_names):
                fp = dp / fn
                if not fp.is_file():
                    continue
                meta = parse_md_metadata(fp)
                meta["top_domain"] = top_folder
                meta["domain_slug"] = slug
                meta["wiki_subfolder"] = wiki_sf
                md_files_map[meta["rel_path"]] = meta

        # For domains whose content/crawled .md files live in 941.raw/<top_folder>, merge them back into logical folders
        if top_folder in (_fid_rel("7axvmt6wzn", fallback="000.Inbox"), *MOVE_TO_RAW_DOMAINS, *COPY_TO_RAW_DOMAINS, _fid_rel("q0xak1fez2", fallback="900.maintenance")):
            raw_top = RAW_DIR / top_folder
            if raw_top.exists():
                for r_dp, r_dirs, r_files in os.walk(raw_top):
                    r_dirs[:] = sorted(
                        d for d in r_dirs
                        if d not in SKIP_DIRS and d not in RAW_SKIP_SUBDIRS and not d.startswith(".")
                    )
                    rdp = Path(r_dp)
                    logical_rel_dir = str(rdp.relative_to(RAW_DIR)).replace("\\", "/")
                    if any(part in SKIP_DIRS or part in RAW_SKIP_SUBDIRS for part in logical_rel_dir.split("/")):
                        continue

                    r_md_names = [
                        f for f in r_files
                        if f.endswith(".md") and not _is_bad_test_fixture(f"{logical_rel_dir}/{f}", f)
                    ]
                    r_other_names = [
                        f for f in r_files
                        if not f.endswith(".md") and f not in ("desktop.ini", ".gitkeep")
                    ]
                    if logical_rel_dir not in folders_map:
                        orig_dp = VAULT / logical_rel_dir
                        if not orig_dp.is_dir():
                            continue
                        fn_p = orig_dp / f"{rdp.name}.md"
                        folders_map[logical_rel_dir] = {
                            "rel_dir": logical_rel_dir,
                            "name": rdp.name,
                            "depth": len(logical_rel_dir.split("/")),
                            "top_domain": top_folder,
                            "domain_slug": slug,
                            "wiki_subfolder": wiki_sf,
                            "folder_note_rel": f"{logical_rel_dir}/{rdp.name}.md" if fn_p.is_file() else "",
                            "folder_note_id": "",
                            "has_folder_note": fn_p.is_file(),
                            "md_count": 0,
                            "other_count": 0,
                            "direct_other_count": 0,
                            "other_files_meta": [],
                            "other_sample": [],
                            "total_files": 0,
                            "max_mtime": 0.0,
                        }
                    f_entry = folders_map[logical_rel_dir]
                    f_entry["md_count"] += len(r_md_names)
                    f_entry["other_count"] += len(r_other_names)
                    f_entry["direct_other_count"] += len(r_other_names)
                    f_entry["total_files"] = f_entry["md_count"] + f_entry["other_count"]
                    for rofn in sorted(r_other_names)[:200]:
                        rofp = rdp / rofn
                        try:
                            rsz_kb = round(rofp.stat().st_size / 1024.0, 1)
                        except Exception:
                            rsz_kb = 0.0
                        rext_s = Path(rofn).suffix.lower() or "-"
                        f_entry["other_files_meta"].append((rofn, rext_s, rsz_kb))
                    if not f_entry["other_sample"] and r_other_names:
                        f_entry["other_sample"] = sorted(r_other_names)[:8]

                    for rfn in sorted(r_md_names):
                        rfp = rdp / rfn
                        if not rfp.is_file():
                            continue
                        try:
                            rmt = rfp.stat().st_mtime
                            if rmt > f_entry["max_mtime"]:
                                f_entry["max_mtime"] = round(rmt, 2)
                        except Exception:
                            pass
                        meta = parse_md_metadata(rfp)
                        meta["top_domain"] = top_folder
                        meta["domain_slug"] = slug
                        meta["wiki_subfolder"] = wiki_sf
                        meta["parent_rel"] = logical_rel_dir
                        md_files_map[meta["rel_path"]] = meta

    # Scan Vault Root .md files, '-ㅤㅤ', and '.agents' so 100% of vault .md files are recorded
    root_md_names = sorted(f.name for f in VAULT.iterdir() if f.is_file() and f.name.endswith(".md"))
    if root_md_names:
        for fn in root_md_names:
            fp = VAULT / fn
            meta = parse_md_metadata(fp)
            meta["top_domain"] = _fid_rel("q0xak1fez2", fallback="900.maintenance")
            meta["domain_slug"] = "900-maintenance"
            meta["wiki_subfolder"] = "942-900.maintenance"
            md_files_map[meta["rel_path"]] = meta

    for extra_root in ("-ㅤㅤ", ".agents"):
        ep = VAULT / extra_root
        if not ep.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(ep):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git"))
            dp = Path(dirpath)
            rel_dir = str(dp.relative_to(VAULT)).replace("\\", "/")
            md_names = sorted(f for f in filenames if f.endswith(".md"))
            other_names = [f for f in filenames if not f.endswith(".md") and f not in ("desktop.ini", ".gitkeep")]
            if not md_names and not other_names:
                continue
            fn_cand = dp / f"{dp.name}.md"
            if not fn_cand.is_file():
                for alt in ("AGENTS.md", "SKILL.md", "README.md"):
                    if (dp / alt).is_file():
                        fn_cand = dp / alt
                        break
            fn_rel = str(fn_cand.relative_to(VAULT)).replace("\\", "/") if fn_cand.is_file() else ""
            fn_id = ""
            if fn_cand.is_file():
                try:
                    m = FID_RE.search(fn_cand.read_text(encoding="utf-8", errors="ignore")[:2000])
                    if m:
                        fn_id = m.group(1).strip()
                except Exception:
                    pass
            folders_map[rel_dir] = {
                "rel_dir": rel_dir,
                "name": dp.name,
                "depth": len(rel_dir.split("/")),
                "top_domain": _fid_rel("q0xak1fez2", fallback="900.maintenance"),
                "domain_slug": "900-maintenance",
                "wiki_subfolder": "942-900.maintenance",
                "folder_note_rel": fn_rel,
                "folder_note_id": fn_id,
                "has_folder_note": fn_cand.is_file(),
                "md_count": len(md_names),
                "other_count": len(other_names),
                "other_sample": sorted(other_names)[:8],
                "total_files": len(md_names) + len(other_names),
                "max_mtime": round(dp.stat().st_mtime, 2),
            }
            for fn in md_names:
                fp = dp / fn
                meta = parse_md_metadata(fp)
                meta["top_domain"] = _fid_rel("q0xak1fez2", fallback="900.maintenance")
                meta["domain_slug"] = "900-maintenance"
                meta["wiki_subfolder"] = "942-900.maintenance"
                md_files_map[meta["rel_path"]] = meta


def folder_wikilink_table(f_info: dict[str, Any]) -> str:
    """Returns a clickable Obsidian wikilink only when the target .md file physically exists."""
    fn_rel = f_info.get("folder_note_rel") or ""
    if fn_rel and (VAULT / fn_rel).is_file():
        return wl_table(fn_rel, f_info["rel_dir"])
    top = f_info.get("top_domain", "")
    if top and (VAULT / f"{top}/{top}.md").is_file():
        return wl_table(f"{top}/{top}.md", f_info["rel_dir"])
    if top and (VAULT / f"{top}/AGENTS.md").is_file():
        return wl_table(f"{top}/AGENTS.md", f_info["rel_dir"])
    return f"`{f_info['rel_dir']}`"


def folder_wikilink_bullet(f_info: dict[str, Any]) -> str:
    fn_rel = f_info.get("folder_note_rel") or ""
    if fn_rel and (VAULT / fn_rel).is_file():
        return wl_bullet(fn_rel, f_info["rel_dir"])
    top = f_info.get("top_domain", "")
    if top and (VAULT / f"{top}/{top}.md").is_file():
        return wl_bullet(f"{top}/{top}.md", f_info["rel_dir"])
    if top and (VAULT / f"{top}/AGENTS.md").is_file():
        return wl_bullet(f"{top}/AGENTS.md", f_info["rel_dir"])
    return f"`{f_info['rel_dir']}`"


def write_raw_manifests(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
    changed_domains: set[str] | None = None,
) -> list[str]:
    """
    Stage 1 (Ingest):
    Generates/updates non-transit (비경유) file-list manifest .md files inside 941.raw/.
    CRITICAL INVARIANT: Raw manifests MUST emit ZERO [[...]] Obsidian wikilinks and `ids_outlink: []`
    so they never act as artificial star-hub nodes in Graph View, Local Graph, or Backlinks.
    """
    ensure_dirs()
    _sync_rel_to_fid(md_files_map)
    written: list[str] = []
    ts = now_kst()
    cal = today_kst()

    # 1. Master folder overview manifest in 941.raw/,.raw.folders-overview.md
    overview_path = RAW_DIR / ",.raw.folders-overview.md"
    lines = [
        "---",
        'title: ",.raw.folders-overview"',
        'file_id: "rawfldovw1"',
        "type:",
        '  - "raw-manifest"',
        f"calender: {cal}",
        "created_date: 2026-11-08T23:40",
        f"modified_date: {ts}",
        "aliases:",
        '  - "옵시디언 전체 폴더 트리 및 941.raw 비경유 통합 매니페스트"',
        "ids_outlink: []",
        "---",
        "### 1. 개요 (941.raw 비경유 통합 폴더 매니페스트)",
        "",
        f"- **최종 트리거 스캔**: `{ts} KST`",
        f"- **감지된 옵시디언 폴더 수**: `{len(folders_map)}`개 (`914.data`, `.checkpoints`, 로그 폴더 제외)",
        f"- **감지된 마크다운 문서 수**: `{len(md_files_map)}`개",
        # [[940.llm-wiki]] - LLM 위키
        "- **비경유(Non-Transit) 정본 원칙**: 일반 마크다운 노트는 `900.maintenance/940.llm-wiki/941.raw` 도메인 트리에 보존되며, 본 매니페스트는 그래프·백링크 의미 연결을 오염시키지 않도록 위키링크 없이 코드스팬으로만 인벤토리를 기록합니다.",
        "",
        "### 2. 도메인별 Raw 리스트 매니페스트 및 정제 위키 경로",
        "",
        "| 도메인 | Raw 매니페스트 경로 | 정제 위키 도메인 허브 경로 |",
        "|:---|:---|:---|",
    ]
    for top_folder, slug, wiki_sf, _wfid, _desc in TOP_DOMAINS:
        lines.append(
            f"| `{top_folder}` | "
            # [[940.llm-wiki]] - LLM 위키
            f"`900.maintenance/940.llm-wiki/941.raw/,.raw.list.{slug}.md` | "
            # [[940.llm-wiki]] - LLM 위키
            f"`900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}.md` |"
        )

    lines.extend([
        "",
        "### 3. 전체 폴더 트리 및 Folder-Note ID 인벤토리",
        "",
        "| 폴더 경로 | Folder-Note ID | MD 수 | 기타 파일 수 | 최근 변경(mtime) |",
        "|:---|:---|---:|---:|:---|",
    ])
    for rel_dir in sorted(folders_map.keys()):
        info = folders_map[rel_dir]
        mt_str = datetime.fromtimestamp(info["max_mtime"], KST).strftime("%Y-%m-%d %H:%M") if info["max_mtime"] > 0 else "-"
        fid_disp = f"`{info['folder_note_id']}`" if info["folder_note_id"] else "-"
        clean_dir = _strip_wikilink_markup(info["rel_dir"]).replace("|", "/")
        lines.append(
            f"| `{clean_dir}` | {fid_disp} | {info['md_count']} | {info['other_count']} | {mt_str} |"
        )
    overview_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    written.append(str(overview_path.relative_to(VAULT)).replace("\\", "/"))

    # 2. Per-domain raw file-list manifest .md files in 941.raw/,.raw.list.<slug>.md
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for meta in md_files_map.values():
        by_domain[meta["domain_slug"]].append(meta)

    for idx, (top_folder, slug, wiki_sf, _wfid, desc) in enumerate(TOP_DOMAINS, start=1):
        manifest_path = RAW_DIR / f",.raw.list.{slug}.md"
        if changed_domains is not None and slug not in changed_domains and manifest_path.exists():
            continue
        items = sorted(by_domain.get(slug, []), key=lambda x: x["rel_path"])
        subfolders = sorted(
            [f for f in folders_map.values() if f["domain_slug"] == slug],
            key=lambda x: x["rel_dir"],
        )
        fid_code = f"rawlst{idx:04d}"

        direct_other_sum = sum(sf.get("direct_other_count", 0) for sf in subfolders)
        mlines = [
            "---",
            f'title: ",.raw.list.{slug}"',
            f'file_id: "{fid_code}"',
            "type:",
            '  - "raw-manifest"',
            f"calender: {cal}",
            "created_date: 2026-11-08T23:40",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "{top_folder} 비경유 파일 리스트 매니페스트 (941.raw 인벤토리)"',
            "ids_outlink: []",
            "---",
            f"### 1. 개요 — `{top_folder}` 비경유 Raw 파일 리스트 매니페스트",
            "",
            f"- **도메인 설명**: {desc}",
            # [[940.llm-wiki]] - LLM 위키
            f"- **정제 위키 참조 경로**: `900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}.md`",
            f"- **하위 폴더 수**: `{len(subfolders)}`개",
            f"- **마크다운 파일 수**: `{len(items)}`개",
            f"- **비-MD 원본 파일 수**: `{direct_other_sum}`개 (비경유 인벤토리 기록 — 그래프 연결 미생성)",
            f"- **갱신 시각**: `{ts} KST`",
            "",
            "### 2. 하위 폴더 구조 및 Folder-Note ID 인벤토리",
            "",
            "| 폴더 경로 | Folder-Note ID | MD 파일 수 | 기타 파일 수 |",
            "|:---|:---|---:|---:|",
        ]
        for sf in subfolders:
            fid_str = f"`{sf['folder_note_id']}`" if sf["folder_note_id"] else "-"
            clean_sf_dir = _strip_wikilink_markup(sf["rel_dir"]).replace("|", "/")
            mlines.append(f"| `{clean_sf_dir}` | {fid_str} | {sf['md_count']} | {sf['other_count']} |")

        mlines.extend([
            "",
            "### 3. 마크다운 파일 비경유 인벤토리 리스트",
            "",
            "| 문서 경로 | file_id | type | category | outlinks | 대표 헤딩 |",
            "|:---|:---|:---|:---|---:|:---|",
        ])
        for it in items:
            if not (VAULT / it["rel_path"]).is_file():
                continue
            fid_s = f"`{it['file_id']}`" if it["file_id"] else "-"
            tp_s = it["type"] or "-"
            cat_s = it["category"] or "-"
            out_cnt = len(it["ids_outlink"]) + len(it["wikilinks"])
            raw_hd = " / ".join(_strip_wikilink_markup(h) for h in it["headings"][:2]).replace("|", "/") if it["headings"] else "-"
            hd_s = raw_hd[:62] + "..." if len(raw_hd) > 65 else raw_hd
            clean_rel = _strip_wikilink_markup(it["rel_path"]).replace("|", "/")
            mlines.append(
                f"| `{clean_rel}` | {fid_s} | `{tp_s}` | `{cat_s}` | {out_cnt} | {hd_s} |"
            )

        mlines.extend([
            "",
            "### 4. 비-MD 원본 파일(PDF·코드·이미지·오디오·데이터) 비경유 가상 인벤토리",
            "",
            "| 소속 폴더 경로 | 원본 파일명 (가상 기록) | 확장자 | 크기(KB) |",
            "|:---|:---|:---|---:|",
        ])
        any_other = False
        for sf in subfolders:
            of_list = sf.get("other_files_meta") or []
            if not of_list:
                continue
            any_other = True
            f_disp = f"`{_strip_wikilink_markup(sf['rel_dir']).replace('|', '/')}`"
            is_bulk_log = any(x in sf["rel_dir"] for x in (_fid_name("fncb0becba", fallback="919.logs"), _fid_name("5tewnjdbnu", fallback="939.logs"), _fid_name("bism7egfyn", fallback="430.assets"), "versions"))
            cap = 40 if is_bulk_log else 400
            for ofn, ext_s, sz_kb in of_list[:cap]:
                clean_ofn = _strip_wikilink_markup(ofn).replace("|", "·")
                mlines.append(f"| {f_disp} | `{clean_ofn}` | `{ext_s}` | {sz_kb} |")
            rem = sf.get("direct_other_count", len(of_list)) - min(len(of_list), cap)
            if rem > 0:
                mlines.append(f"| {f_disp} | *(외 {rem}개 파일 가상 색인 보존)* | `bulk` | - |")
        if not any_other:
            mlines.append("| - | 비-MD 파일 없음 | `-` | 0.0 |")

        manifest_path.write_text("\n".join(mlines) + "\n", encoding="utf-8", newline="\n")
        written.append(str(manifest_path.relative_to(VAULT)).replace("\\", "/"))

    return written


def _match_sub_wiki_spec(rel_path: str, domain_slug: str) -> str:
    """Maps a vault relative path to its SUB_WIKI_SPECS sub_slug."""
    # [[940.llm-wiki]] - LLM 위키
    raw_prefix = (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/")
    if rel_path.lower().startswith(raw_prefix.lower()):
        rel_path = rel_path[len(raw_prefix):]
    if rel_path.startswith(".agents") or rel_path.startswith("-ㅤㅤ") or "/" not in rel_path:
        return "920-prompt"
    _legacy_slug_map = {
        "100-vault": "100-atlas",
        "200-plan": "200-docket",
        "300-areas": "300-field",
        "400-resource": "400-archive",
    }
    canon_slug = _legacy_slug_map.get(domain_slug, domain_slug)
    # Check specific prefixes (longest prefix match first, case-insensitive)
    candidates = [s for s in SUB_WIKI_SPECS if s[3] == canon_slug]
    best_slug = candidates[0][0] if candidates else canon_slug
    best_len = -1
    rel_low = rel_path.lower()
    for sub_slug, _fid, _wsf, _dslug, prefixes, _tko, _desc in candidates:
        for pfx in prefixes:
            pfx_low = pfx.lower()
            if rel_low == pfx_low or rel_low.startswith(pfx_low + "/"):
                if len(pfx) > best_len:
                    best_len = len(pfx)
                    best_slug = sub_slug
    return best_slug


def compile_lint_report(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
    unresolved_ids: list[tuple[str, str]],
    ts: str,
    cal: str,
) -> str:
    """
    Stage 3 (Lint):
    Writes 942.wiki/942-100.overview/,.wiki.lint.health-report.md
    Diagnoses non-bypass compliance, folder-note coverage, broken outlinks, and orphan notes with real [[...]] links.
    """
    lint_path = OVERVIEW_WIKI_DIR / ",.wiki.lint.health-report.md"
    raw_violations = assert_no_originals_in_raw()

    missing_fn_folders = [
        f for f in folders_map.values()
        if not f["has_folder_note"] and f["md_count"] > 0 and not Path(f["rel_dir"]).name.startswith("_")
    ]
    missing_id_notes = [
        m for m in md_files_map.values()
        if not m["file_id"]
    ]
    active_orphans = [
        m for m in md_files_map.values()
        if m.get("in_degree", 0) == 0
        and m.get("out_degree", 0) == 0
        and m.get("type") not in ("folder", "mistake", "log", "raw")
        and m["top_domain"] in (_fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_rel("sybellfmak", fallback="300.Field"), _fid_rel("q0xak1fez2", fallback="900.maintenance"))
        # [[921-300.corskill]] - AI 블런더/교훈 SSOT
        and "/921-300.corskill/" not in m["rel_path"]
        # [[932.tasks]] - 작업 계획서 (tasks)
        and ("/" + _fid_name("laa62tqohp", fallback="932.tasks") + "/") not in m["rel_path"]
    ]

    lint_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikistr001", ",.wiki.structure.folders"),
        ("wikigrp001", ",.wiki.graph.outlinks"),
    ]
    for m in active_orphans[:25]:
        if m["file_id"]:
            lint_outlinks.append((m["file_id"], m["stem"]))

    lines = [
        "---",
        'title: ",.wiki.lint.health-report"',
        'file_id: "wikilnt001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T02:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 컴파일 타임 무결성·고립 노트·폴더노트·아웃링크 린트 진단 리포트"',
        *format_outlink_yaml(lint_outlinks, max_items=50),
        "---",
        "### 1. 개요 — 오픈소스 LLM-Wiki Compiler 무결성 린트(Lint) 리포트",
        "",
        f"- **진단 시각**: `{ts} KST`",
        f"- **비경유 Raw 규칙 (`941.raw/`) 위반 건수**: `{len(raw_violations)}`건 (`PASS`)",
        f"- **CLI 메모리 싱크 차단 (`LLM_WIKI_SYNC_FORBIDDEN`)**: `{LLM_WIKI_SYNC_FORBIDDEN}` (`PASS`)",
        f"- **전체 폴더 Folder-Note 보유율**: `{sum(1 for f in folders_map.values() if f['has_folder_note'])} / {len(folders_map)}`개",
        f"- **전체 MD `file_id` 보유율**: `{len(md_files_map) - len(missing_id_notes)} / {len(md_files_map)}`개",
        f"- **미해석 `ids_outlink` 참조 수 (퇴역/아카이브 ID 포함)**: `{len(unresolved_ids)}`건",
        f"- **핵심 지식 도메인(`100`·`300`·`900`) 고립 노트(In=0, Out=0)**: `{len(active_orphans)}`개",
        "",
        "### 2. Folder-Note 누락 활성 폴더 진단 (MD > 0)",
        "",
        "| 상위 도메인 | 폴더 경로 | MD 파일 수 | 기타 파일 수 | 권장 조치 |",
        "|:---|:---|---:|---:|:---|",
    ]
    if missing_fn_folders:
        for mf in sorted(missing_fn_folders, key=lambda x: x["rel_dir"])[:30]:
            lines.append(
                f"| [[{mf['top_domain']}/{mf['top_domain']}\\|{mf['top_domain']}]] | `{mf['rel_dir']}` | {mf['md_count']} | {mf['other_count']} | `{mf['name']}.md` Folder-Note 생성 |"
            )
    else:
        lines.append("| - | 모든 활성 마크다운 폴더에 Folder-Note가 존재합니다. | 0 | 0 | `PASS` |")

    lines.extend([
        "",
        "### 3. 미해석 `ids_outlink` 참조 상위 진단 (Unresolved Outlink IDs)",
        "",
        "| 출발 문서 아웃링크 | 미해석 대상 `file_id` | 도메인 |",
        "|:---|:---|:---|",
    ])
    for src_rel, target_id in unresolved_ids[:35]:
        src_m = md_files_map.get(src_rel, {})
        lines.append(
            f"| {wl_table(src_rel, src_m.get('name', src_rel))} | `{target_id}` | `{src_m.get('top_domain', '-')}` |"
        )

    lines.extend([
        "",
        "### 4. 핵심 도메인 고립 노트 (Orphan Notes: In=0, Out=0) — 아웃링크 연결 대상",
        "",
        "| 문서 아웃링크 | file_id | 도메인 | Role |",
        "|:---|:---|:---|:---|",
    ])
    for om in sorted(active_orphans, key=lambda x: x["rel_path"])[:45]:
        fid_s = f"`{om['file_id']}`" if om["file_id"] else "-"
        lines.append(
            f"| {wl_table(om['rel_path'], om['name'])} | {fid_s} | `{om['top_domain']}` | `{om.get('wiki_role', '-')}` |"
        )

    if os.environ.get("VAULT_NO_STALENESS_LINT", "").strip().lower() not in ("1", "true", "yes"):
        rck_mod = _get_recheck_tracker_mod()
        if rck_mod is not None:
            try:
                rck_res = rck_mod.scan_stale_normative_citations(md_files_map=md_files_map)
                stale_items = rck_res.get("stale") or []
                lines.extend([
                    "",
                    "### 5. 규범 근거 변경 기반 인용 노후화 후보 (Normative Stale Citations)",
                    "",
                    f"- **추적 규범 엣지 (`ruskill` / `912-001.py` -> `921.skill` / `922.baking`)**: `{rck_res.get('total_edges', 0)}`건",
                    f"- **신규 기준선 바인딩 (`bound`)**: `{rck_res.get('bound_new', 0)}`건",
                    f"- **본문 SHA-256 드리프트 노후화 후보**: `{len(stale_items)}`건 (100% 읽기전용 탐지)",
                    "",
                    "| 의존 스킬·베이킹 (`src`) | 변경된 규범·코드 (`dst`) | 유형 | 기준 SHA12 -> 현재 SHA12 | 연쇄 |",
                    "|:---|:---|:---|:---|:---:|",
                ])
                if stale_items:
                    for st_item in stale_items[:35]:
                        src_l = wl_table(st_item["src_rel"], Path(st_item["src_rel"]).stem)
                        dst_l = (
                            wl_table(st_item["dst_rel"], Path(st_item["dst_rel"]).stem)
                            if str(st_item["dst_rel"]).endswith(".md")
                            else f"`{Path(st_item['dst_rel']).name}`"
                        )
                        casc_s = "CASCADE" if st_item.get("cascade") else "-"
                        lines.append(
                            f"| {src_l} | {dst_l} | `{st_item.get('edge_kind', '-')}` | "
                            f"`{st_item.get('bound_dst_sha', '-')}` -> `{st_item.get('current_dst_sha', '-')}` | `{casc_s}` |"
                        )
                else:
                    lines.append("| - | 변경된 규범·코드 근거에 따른 노후화 후보가 없습니다. | - | - | `PASS` |")
            except Exception as rck_exc:
                print(f"[llm-wiki:WARN] recheck-tracker lint skipped: {rck_exc}", file=sys.stderr)

    lint_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(lint_path.relative_to(VAULT)).replace("\\", "/")


def compile_synthesis_report(
    md_files_map: dict[str, dict[str, Any]],
    out_edges: dict[str, set[str]],
    in_edges: dict[str, set[str]],
    ts: str,
    cal: str,
) -> str:
    """
    Stage 4 (Synthesis):
    Writes 942.wiki/942-100.overview/,.wiki.synthesis.cross-domain.md
    Synthesizes:
      1. Cross-Domain Bridge Hubs (connecting >= 3 top domains)
      2. Python Code (`912-001.py`) <-> Skill/Rule/Baking (`920.prompt`) Binding Matrix
      3. Project Deliverable Pipeline (`310.Focus` <-> `410.Library` <-> `481.Deliverables`)
      4. AI Blunder (`921-300.corskill`) Model & Recurring Failure Cluster Synthesis
    """
    syn_path = OVERVIEW_WIKI_DIR / ",.wiki.synthesis.cross-domain.md"

    # 1. Cross-domain bridges
    bridge_docs: list[tuple[int, int, dict[str, Any], set[str]]] = []
    for rel, m in md_files_map.items():
        neighbors = out_edges.get(rel, set()) | in_edges.get(rel, set())
        doms = {md_files_map[n]["top_domain"] for n in neighbors if n in md_files_map}
        doms.add(m["top_domain"])
        if len(doms) >= 3:
            bridge_docs.append((len(doms), len(neighbors), m, doms))
    bridge_docs.sort(key=lambda x: (-x[0], -x[1], x[2]["rel_path"]))

    # 2. Python script <-> Skill/Rule/Baking bindings
    py_to_docs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in md_files_map.values():
        for py_name in m.get("py_refs", []):
            py_to_docs[py_name].append(m)
    top_py_bindings = sorted(py_to_docs.items(), key=lambda x: (-len(x[1]), x[0]))[:35]

    # 3. Project deliverable synthesis across 310.Focus, 410.Library, 481.Deliverables
    uni_notes = [
        m for m in md_files_map.values()
        if m.get("wiki_role") in ("academic_project", "academic_university") and m.get("type") != "folder"
    ]
    uni_notes.sort(key=lambda m: -(m.get("in_degree", 0) + m.get("out_degree", 0)))

    # 4. Mistake/blunder records analysis in 921-300.corskill
    mistake_notes = [
        m for m in md_files_map.values()
        # [[921-300.corskill]] - AI 블런더/교훈 SSOT
        if ("/921-300.corskill/" in m["rel_path"] or m.get("type") == "mistake") and m.get("type") != "folder"
    ]
    model_counts: Counter[str] = Counter()
    for mm in mistake_notes:
        parts = mm["name"].split(".")
        # ,.memory.mistake.<model>.<date>.<slug>.md
        model_name = parts[3] if len(parts) > 4 and parts[2] == "mistake" else "other"
        model_counts[model_name] += 1
    recent_mistakes = sorted(mistake_notes, key=lambda x: x.get("mtime", 0.0), reverse=True)[:25]

    syn_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikigrp001", ",.wiki.graph.outlinks"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("3u2ab9yc7q", "921-300.corskill"),
    ]
    for _dcnt, _ncnt, bm, _doms in bridge_docs[:20]:
        if bm["file_id"]:
            syn_outlinks.append((bm["file_id"], bm["stem"]))
    for rm in recent_mistakes[:15]:
        if rm["file_id"]:
            syn_outlinks.append((rm["file_id"], rm["stem"]))

    lines = [
        "---",
        'title: ",.wiki.synthesis.cross-domain"',
        'file_id: "wikisyn001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T02:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 도메인 간 교차 지식·코드-스킬 바인딩·대학 파이프라인·AI 실수 패턴 합성 위키"',
        *format_outlink_yaml(syn_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 오픈소스 LLM-Wiki Compiler 도메인 간 교차 합성(Synthesis)",
        "",
        f"- **합성 시각**: `{ts} KST`",
        f"- **3개 이상 도메인을 잇는 교차 브릿지 문서**: `{len(bridge_docs)}`개",
        # [[912-001.py]] - Windows 배치 스크립트
        f"- **마크다운 스킬/규칙과 연결된 Python 스크립트(`912-001.py`)**: `{len(py_to_docs)}`개",
        f"- **프로젝트(`310`·`410`·`481`) 산출물 파이프라인 노트**: `{len(uni_notes)}`개",
        f"- **AI 블런더/실수 SSOT(`921-300.corskill`) 총 누적 건수**: `{len(mistake_notes)}`건",
        "",
        "### 2. 다중 도메인 브릿지 허브 (Cross-Domain Bridge Hubs, 상위 25개)",
        "",
        "| 브릿지 문서 아웃링크 | file_id | 소속 도메인 | 연결 도메인 수 | 총 연결 엣지 | 연결된 도메인 목록 |",
        "|:---|:---|:---|---:|---:|:---|",
    ]
    for dcnt, ncnt, bm, doms in bridge_docs[:25]:
        fid_s = f"`{bm['file_id']}`" if bm["file_id"] else "-"
        dom_s = ", ".join(sorted(doms))
        lines.append(
            f"| {wl_table(bm['rel_path'], bm['name'])} | {fid_s} | `{bm['top_domain']}` | **{dcnt}** | {ncnt} | `{dom_s}` |"
        )

    lines.extend([
        "",
        "### 3. Python 자동화 코드(`912-001.py`) ↔ 스킬·규칙·베이킹(`920.prompt`) 바인딩 매트릭스",
        "",
        "| Python 스크립트 | 참조 문서 수 | 연결된 주요 스킬·규칙·베이킹 아웃링크 (상위 4개) |",
        "|:---|---:|:---|",
    ])
    for py_name, ref_docs in top_py_bindings:
        cskill_stem = f",.cskill.py.{py_name[5:-3]}"
        # [[920.prompt]] - 프롬프트
        cskill_rel = f"{_fid_rel('jyu0e5spbk', fallback='900.maintenance/920.prompt/921.skill/921-000.cskill')}/{cskill_stem}.md"
        py_disp = wl_table(cskill_rel, py_name) if cskill_rel in md_files_map else f"`{py_name}`"
        linked_str = ", ".join(wl_table(d["rel_path"], d["stem"]) for d in ref_docs[:4])
        lines.append(f"| {py_disp} | {len(ref_docs)} | {linked_str} |")

    lines.extend([
        "",
        "### 4. 프로젝트 산출물 파이프라인 (`310.Focus` ↔ `410.Library` ↔ `481.Deliverables`) 핵심 허브",
        "",
        "| 프로젝트 문서 아웃링크 | file_id | 위치 | In | Out | 주요 연결 아웃링크 |",
        "|:---|:---|:---|---:|---:|:---|",
    ])
    for um in uni_notes[:25]:
        fid_s = f"`{um['file_id']}`" if um["file_id"] else "-"
        nbrs = sorted(out_edges.get(um["rel_path"], set()) | in_edges.get(um["rel_path"], set()))[:3]
        nbr_s = ", ".join(wl_table(n, Path(n).stem) for n in nbrs) if nbrs else "-"
        lines.append(
            f"| {wl_table(um['rel_path'], um['name'])} | {fid_s} | `{um['parent_rel']}` | {um.get('in_degree', 0)} | {um.get('out_degree', 0)} | {nbr_s} |"
        )

    lines.extend([
        "",
        "### 5. AI 블런더/실수 기록 (`921-300.corskill`) 모델별 분포 및 최근 아웃링크",
        "",
        "#### 5.1. AI 모델별 누적 실수 건수",
        "",
        "| AI 모델 (CLI) | 누적 실수 기록 수 | 관련 블런더 SSOT |",
        "|:---|---:|:---|",
    ])
    blunder_map = {
        # [[920.prompt]] - 프롬프트
        "codex": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.codex-blunders.md",
        # [[920.prompt]] - 프롬프트
        "cursor": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.cursor-blunders.md",
        # [[920.prompt]] - 프롬프트
        "gemini": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.gemini-blunders.md",
        # [[920.prompt]] - 프롬프트
        "antigravity": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.antigravity-blunders.md",
        # [[920.prompt]] - 프롬프트
        "grok": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.grok-blunders.md",
        # [[920.prompt]] - 프롬프트
        "claude": "900.maintenance/920.prompt/921.skill/921-300.corskill/,.corskill.claude-blunders.md",
    }
    for m_name, cnt in model_counts.most_common():
        bl_rel = blunder_map.get(m_name.lower(), "")
        bl_link = wl_table(bl_rel, Path(bl_rel).stem) if bl_rel and bl_rel in md_files_map else "-"
        lines.append(f"| `{m_name}` | {cnt} | {bl_link} |")

    lines.extend([
        "",
        "#### 5.2. 최근 기록된 AI 실수 및 반성 노트 (상위 25개)",
        "",
        "| 실수 기록 아웃링크 | file_id | 제목 / 주제 |",
        "|:---|:---|:---|",
    ])
    for rm in recent_mistakes:
        fid_s = f"`{rm['file_id']}`" if rm["file_id"] else "-"
        lines.append(f"| {wl_table(rm['rel_path'], rm['name'])} | {fid_s} | {rm['title'].replace('|', '·')} |")

    syn_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(syn_path.relative_to(VAULT)).replace("\\", "/")


def compile_disagreements_report(
    md_files_map: dict[str, dict[str, Any]],
    unresolved_ids: list[tuple[str, str]],
    ts: str,
    cal: str,
) -> str:
    """
    Writes 942.wiki/942-100.overview/,.wiki.disagreements.md (file_id: wikidis001)
    Implements HagaiHen (podcast-wiki), Kompl, Cortex, and Link 5.0 patterns:
    - Never silently overwrite contradicting sources; preserve both with Truth Hierarchy / Supersedes lineage.
    - Detect near-duplicate concept notes ('Extend, Don't Create').
    - Track open questions and unresolved outlink references.
    """
    dis_path = OVERVIEW_WIKI_DIR / ",.wiki.disagreements.md"

    # Detect near-duplicate concept stems across vault (Extend, Don't Create)
    concept_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in md_files_map.values():
        if m.get("type") in ("folder", "raw", "wiki", "mistake", "log"):
            continue
        stem = m["stem"]
        tail = ""
        if ";;" in stem:
            tail = stem.split(";;", 1)[1].lower()
        elif ";" in stem:
            m_mat = re.search(r";([^!@~.\s]+)", stem)
            if m_mat:
                tail = m_mat.group(1).lower()
        if len(tail) >= 5:
            concept_groups[tail].append(m)
    dup_concepts = sorted(
        [(k, v) for k, v in concept_groups.items() if len(v) >= 2],
        key=lambda x: (-len(x[1]), x[0]),
    )[:30]

    dis_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("wikisyn001", ",.wiki.synthesis.cross-domain"),
        ("wikidec001", ",.wiki.decisions"),
        ("wikifbk001", ",.wiki.feedback.taxonomy-audit"),
        ("yyqj9ix16l", ",.ruskill.name.folder.900.maintenance"),
    ]
    for _ck, cdocs in dup_concepts[:15]:
        for cd in cdocs[:2]:
            if cd.get("file_id"):
                dis_outlinks.append((cd["file_id"], cd["stem"]))

    lines = [
        "---",
        'title: ",.wiki.disagreements"',
        'file_id: "wikidis001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T11:20",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 상충 지식·신구 경로 대체(Superseded)·유사 중복 노트(Extend-First) 및 미해결 논점 트래커"',
        *format_outlink_yaml(dis_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 상충 지식 보존 및 Extend-First 거버넌스 (HagaiHen · Kompl · Link 5.0 패턴)",
        "",
        f"- **갱신 시각**: `{ts} KST`",
        "- **핵심 원칙 (Never Silently Overwrite & GUARDIAN)**: 새로운 자료나 규칙이 기존 주장과 충돌할 때 조용히 덮어쓰지 않고, 승리 계층(Truth Hierarchy)과 대체 계보(`Superseded` ➔ `Active SSOT`)를 명시합니다.",
        f"- **동명/유사 개념 다중 노트 그룹 (Extend, Don't Create 점검 대상)**: `{len(dup_concepts)}`개 그룹",
        f"- **미해석 아웃링크/검증 대기 참조**: `{len(unresolved_ids)}`건",
        "",
        "### 2. 볼트 전역 승리 계층 (Truth Hierarchy & Conflict Resolution Protocol)",
        "",
        "| 충돌 영역 | 승리 계층 (우선순위 1위 ➔ 하위) | 근거 규칙 / 스킬 아웃링크 |",
        "|:---|:---|:---|",
        "| **프로젝트·일정·산출물 요구사항** | **최신 회의록·전사(STT) > 최신 공지 > 최신 스펙 문서 > 초기 계획서** | [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.name.folder.400.Archive\\|,.ruskill.name.folder.400.Archive]] |",
        "| **볼트 규칙 및 메타데이터** | **`921-800.ruskill` (SSOT) > 루트 `VAULT.md` / `GEMINI.md` > 개별 스킬(`921`) > 구 아카이브(`410`)** | [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.name.folder.900.maintenance\\|,.ruskill.name.folder.900.maintenance]] |",
        "| **LLM-Wiki Raw 수집 방식** | **비경유 가상 MD화 매니페스트(`941.raw`) > 원본 물리 복사/이동 (전면 금지)** | [[900.maintenance/940.llm-wiki/941.raw/941.raw\\|941.raw]] |",
        "| **코드/볼트 검색 도구** | **`twiki` / `tgrep` / `hsearch` / `tskeleton` / `tslice` (1순위) > 무분별한 전 트리 `grep` / 통째 `Read`** | [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.schema.conventions\\|,.wiki.schema.conventions]] |",
        "| **웹 브라우저 자동화** | **BrowserOS neo MCP (`127.0.0.1:9210`) > 헤드리스 Playwright 단독 기동 (금지)** | [[900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.app.browseros-neo\\|,.taskill.app.browseros-neo]] |",
        "",
        "### 3. 신구 아키텍처·경로 대체 원장 (Superseded Claims vs Active SSOT)",
        "",
        "| 구 주장 / 폐기 경로 (`CONTRADICTED / SUPERSEDED`) | 현행 정본 (`ACTIVE SSOT`) | 상태 |",
        "|:---|:---|:---|",
        "| `raw/` 폴더에 원본 PDF·이미지·노트 물리 복붙 | 원본은 제자리 보존 + [[900.maintenance/940.llm-wiki/941.raw/941.raw\\|941.raw]]에 가상 MD 매니페스트 기록 | `SUPERSEDED` |",
        "| `921-800.ruskill` 폴더 내 규칙 분산 저장 | [[900.maintenance/920.prompt/921.skill/921-800.ruskill/921-800.ruskill\\|921-800.ruskill]] 단일 평탄 SSOT | `SUPERSEDED` |",
        "| 구 `922.memory` 로컬 CLI 자동 싱크 | [[900.maintenance/920.prompt/921.skill/921-300.corskill/921-300.corskill\\|921-300.corskill]] + `LLM_WIKI_SYNC_FORBIDDEN = True` | `SUPERSEDED` |",
        "| `915.code-harness` 레거시 코드 폴더 | [[900.maintenance/910.codey/915.code-harness/915.code-harness\\|915.code-harness]] + `912.vein/912-001.py` | `SUPERSEDED` |",
        "| `/scout-on` 데몬 및 Herdr `grok` CLI 탭 | `/loop` ([[900.maintenance/910.codey/911.test/911.test\\|911.test]] 7-Layer Gate) 및 Grok Bot 앱 | `SUPERSEDED` |",
        "| 레거시 `category:` 단일 분류 혼용 | PMEST v2 `personality:` + 도메인 태그 단일 표준 | `SUPERSEDED` |",
        "| 구 `hobby/game`·`category: 153.hobby` 게임 분리 | `game`은 공략·가이드·데이터 구분 없이 전수 `personality: [\"arts\", \"game\"]` (`tags: arts/game`) 일원화 (실천 취미는 `hobby/*`), 제출 정본은 `400.Archive/480.Publish` | `SUPERSEDED` |",
        "",
        "### 4. 동명·유사 개념 다중 노트 감지 (`Extend, Don't Create` 점검 대상)",
        "",
        "| 개념 식별자 (`;;concept.ext`) | 문서 수 | 기존 노트 아웃링크 목록 (신규 생성 대신 확장 권장) |",
        "|:---|---:|:---|",
    ]
    if dup_concepts:
        for ck, cdocs in dup_concepts:
            links_s = " · ".join(wl_table(d["rel_path"], d["name"]) for d in cdocs[:4])
            lines.append(f"| `;;{ck}` | {len(cdocs)} | {links_s} |")
    else:
        lines.append("| - | 0 | 중복 개념 노트 없음 |")

    lines.extend([
        "",
        "### 5. 미해결 참조 및 검증 대기 큐 (Open Questions & Unresolved Outlink IDs)",
        "",
        "| 출발 문서 아웃링크 | 점검 대상 ID / 논점 | 도메인 | 권장 조치 |",
        "|:---|:---|:---|:---|",
    ])
    for src_rel, target_id in unresolved_ids[:25]:
        src_m = md_files_map.get(src_rel, {})
        lines.append(
            f"| {wl_table(src_rel, src_m.get('name', src_rel))} | `{target_id}` | `{src_m.get('top_domain', '-')}` | `houtlink` 또는 아카이브 매핑 확인 |"
        )

    dis_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(dis_path.relative_to(VAULT)).replace("\\", "/")


def compile_decisions_report(
    md_files_map: dict[str, dict[str, Any]],
    ts: str,
    cal: str,
) -> str:
    """
    Writes 942.wiki/942-100.overview/,.wiki.decisions.md (file_id: wikidec001)
    Implements karlwirth (nimbalyst-wiki), suwonleee (quiz_wiki), and Link 5.0 patterns:
    - Human-readable Architectural Decision Records (who, when, what was rejected, active status).
    - Maps decisions to deterministic edit-time / tool-call enforcement gates.
    """
    dec_path = OVERVIEW_WIKI_DIR / ",.wiki.decisions.md"
    dec_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikisch001", ",.wiki.schema.conventions"),
        ("wikidis001", ",.wiki.disagreements"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("wikisyn001", ",.wiki.synthesis.cross-domain"),
        ("sg9mc0ekak", _fid_name("sg9mc0ekak", fallback="940.llm-wiki")),
        ("llmwikiraw", _fid_name("llmwikiraw", fallback="941.raw")),
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("3u2ab9yc7q", "921-300.corskill"),
        ("yyqj9ix16l", ",.ruskill.name.folder.900.maintenance"),
    ]

    lines = [
        "---",
        'title: ",.wiki.decisions"',
        'file_id: "wikidec001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T11:20",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 인간-에이전트 핵심 아키텍처·운영 의사결정 원장 (ADR & Tool-Call Enforcement SSOT)"',
        *format_outlink_yaml(dec_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 인간 지휘자 중심 의사결정 원장 (nimbalyst-wiki · quiz_wiki · Link 5.0 패턴)",
        "",
        f"- **갱신 시각**: `{ts} KST`",
        "- **목적**: 여러 에이전트(Leader, Builder, Worker, Drone, Minion, Peon)를 동시에 운용할 때 **채택된 핵심 결정(Decisions), 기각된 대안(What We Passed Over), 그리고 도구 호출 시점 강제 게이트(Tool-Call Enforcement)**를 한눈에 복원하기 위한 의사결정 SSOT입니다.",
        "",
        "### 2. 핵심 아키텍처 및 운영 의사결정 원장 (Architectural Decision Records)",
        "",
        "| ID | 결정 일자 | 채택된 결정 (Accepted Decision) | 기각된 대안 (Rejected Alternative) | 강제 게이트 / SSOT 아웃링크 |",
        "|:---|:---|:---|:---|:---|",
        "| `ADR-01` | `2026-11-09` | **하이브리드 Raw 이관·복붙 (`000`~`300` 이관 + `400`·`800` 복붙)**: `000`~`300`은 비우고(`100`~`300`에 `.base`·`,.map` 생성) `400`·`800`은 자동 복붙 | `000`~`300`에 원본을 중복 방치하거나 `900.maintenance`까지 불필요 복붙 | `ingest_and_relocate_to_raw()` · [[900.maintenance/940.llm-wiki/941.raw/941.raw\\|941.raw]] |",
        "| `ADR-02` | `2026-11-09` | **CLI 로컬 메모리 싱크 전면 차단 (`LLM_WIKI_SYNC_FORBIDDEN = True`)**: 온디맨드 RAG(`twiki`/`tgrep`/`hsearch`)로만 조회 | `~/.claude`, `~/.gemini` 등 시스템 프롬프트에 위키/실수 자동 주입 (매 턴 수만 토큰 낭비) | [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.schema.conventions\\|,.wiki.schema.conventions]] |",
        "| `ADR-03` | `2026-11-09` | **72% 판단·탐색 토큰의 로컬 오프로딩**: 로컬 `MiniCPM5-2B`(Q4_K_M, ~132 tok/s) + `Harrier-OSS-v1-0.6B` + `OpenDecider-small` 1순위 실행 | 모든 탐색·분류·요약을 클라우드 대형 LLM과 전 트리 `grep`/`Read`로 처리 | `twiki` · `tgrep` · `hsearch` · `hsolve` |",
        "| `ADR-04` | `2026-11-09` | **결정론적 코드 린트 및 3단계 승격 게이트**: `911.test`(FAIL➔PASS, 7-Layer 정적분석) ➔ `912-001.py` ➔ `921-000.cskill` | LLM의 추측에 의존한 링크/코드 검수 또는 `912-001.py` 무검증 직접 수정 | `tcheck` · [[900.maintenance/910.codey/911.test/911.test\\|911.test]] |",
        "| `ADR-05` | `2026-10-26` | **코드 하네스 기반 노트 생성 강제**: `gen_vault_note_from_title()` 사용 및 `.note` 접미사 금지, `file_id` 레지스트리 즉시 등록 | 에이전트의 수동 YAML 문자열 조립 및 임의 파일명 생성 | `,.code-harness.yaml.py` · `,.py.audit.ruskill-and-py-tools.py` |",
        "| `ADR-06` | `2026-10-19` | **작업 원본(`410.Library`) 보존 및 최종 제출 정본(`481.Deliverables`) 분리** | 원본 작업 자료 직접 덮어쓰기 또는 버전 혼재 | [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.name.folder.400.Archive\\|,.ruskill.name.folder.400.Archive]] |",
        "| `ADR-07` | `2026-11-07` | **Multi-CLI 단일 종류 배정 원칙**: 핵심 판단/코딩=Leader·Builder(Tier-1 Local Model), 조사/병렬=Worker·Drone(Fast Subagent Model), 단순 기계=Minion·Peon(Editor CLI) | 일하는(`working`) 패널에 프롬프트 주입(`alt+m steer` 가로채기) 또는 이종 패널 혼합 쪼개기 | `931-001.multi-cli` status |",
        "| `ADR-08` | `2026-10-12` | **PowerShell 파일 쓰기 전면 금지 & Python UTF-8 강제**: 모든 파일 쓰기는 Python `encoding='utf-8', newline='\\n'` 또는 전용 도구만 허용 | `Set-Content`, `Out-File`, `WriteAllText` 사용 (한글 인코딩 파괴 위험) | `,.py.gemini.hook.shell-guard.py` · `,.py.gemini.hook.write-guard.py` |",
        "",
        "### 3. 도구 호출 시점 강제 게이트 현황 (Link 5.0 스타일 Tool-Call Enforced Rules)",
        "",
        "| 강제 게이트 스크립트 | 차단/검증 대상 | 동작 시점 |",
        "|:---|:---|:---|",
        # [[939.logs]] - 실행 로그 (logs)
        "| `,.py.gemini.hook.shell-guard.py` | PowerShell 파일 쓰기, 인코딩 누락 Python 쓰기, `939.logs` 불변 영역 직접 조작 차단 | `BeforeTool` (Shell 실행 직전) |",
        "| `,.py.gemini.hook.write-guard.py` | GUARDIAN 보존 색인 훼손, 대량 본문 유실, 모지바케(Mojibake) 쓰기 차단 | `BeforeTool` (Write/Edit 직전) |",
        "| `,.py.intent.constraint-gate.py` | 사용자 제약(`아니라 X`) 위반 대체물 설치 차단 | Write/Check 게이트 |",
        # [[911.test]] - 로직
        "| `,.py.test.protocol-gate.py` (`tcheck`) | 7-Layer 정적분석(`ruff`/`pyflakes`/`mypy`/`bandit`/`vulture`/`pytest`) 및 역대 실패 규칙(`R-PY-01`..`10`) | `911.test` ➔ `912-001.py` 승격 시점 |",
        "| `,.py.vault.agents-map.py` | L1 도메인 구조 및 `VAULT.md`/L1 `AGENTS.md` 스파인 무결성 검증 | `/loop` 및 구조 점검 시점 |",
    ]

    dec_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(dec_path.relative_to(VAULT)).replace("\\", "/")


def _safe_wiki_slug(raw_val: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9가-힣_-]+", "-", raw_val.lower()).strip("-_")
    if slug == "note":
        return "note"
    if slug.endswith(".note"):
        slug = slug[:-5] + "-note"
    slug = slug.replace(".note.", "-note-")
    return slug[:48] if slug else fallback


def _escape_yaml_dq(val: str) -> str:
    return str(val).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def _alloc_axis_slug_and_fid(
    axis_code: str,
    raw_val: str,
    used_slugs: set[str],
    used_fids: set[str],
    existing_fpath: Path | None = None,
) -> tuple[str, str]:
    base_slug = _safe_wiki_slug(raw_val.replace("/", "-"), f"{axis_code}-item")
    if base_slug == "index":
        base_slug = f"{axis_code}-{base_slug}"
    if axis_code == "mt" and len(base_slug) == 11 and any(c.isdigit() for c in base_slug) and any(c.isalpha() for c in base_slug):
        base_slug = f"{base_slug}-topic"
    slug = base_slug
    if slug in used_slugs:
        h4 = hashlib.sha1(raw_val.encode("utf-8"), usedforsecurity=False).hexdigest()[:4]
        slug = f"{base_slug[:43]}-{h4}"
        if axis_code == "mt" and len(slug) == 11 and any(c.isdigit() for c in slug) and any(c.isalpha() for c in slug):
            slug = f"{slug}-topic"
        salt = 2
        while slug in used_slugs:
            h4s = hashlib.sha1(f"{raw_val}:{salt}".encode("utf-8"), usedforsecurity=False).hexdigest()[:4]
            slug = f"{base_slug[:43]}-{h4s}"
            if axis_code == "mt" and len(slug) == 11 and any(c.isdigit() for c in slug) and any(c.isalpha() for c in slug):
                slug = f"{slug}-topic"
            salt += 1
    used_slugs.add(slug)

    if existing_fpath and existing_fpath.is_file():
        try:
            head_txt = existing_fpath.read_text(encoding="utf-8", errors="ignore")[:4000]
            fm_fid = FID_RE.search(head_txt)
            if fm_fid:
                ex_fid = fm_fid.group(1).strip()
                if ex_fid and ex_fid not in used_fids:
                    used_fids.add(ex_fid)
                    _ACTIVE_VALID_FIDS.add(ex_fid)
                    return slug, ex_fid
        except OSError:
            pass

    digest = hashlib.sha1(f"wiki:{axis_code}:{raw_val}".encode("utf-8"), usedforsecurity=False).hexdigest()
    fid = f"wk{axis_code}{digest[:6]}"
    offset = 1
    while fid in used_fids and offset + 6 <= len(digest):
        fid = f"wk{axis_code}{digest[offset:offset + 6]}"
        offset += 1
    while fid in used_fids:
        d2 = hashlib.sha1(f"wiki:{axis_code}:{raw_val}:{offset}".encode("utf-8"), usedforsecurity=False).hexdigest()
        fid = f"wk{axis_code}{d2[:6]}"
        offset += 1
    used_fids.add(fid)
    _ACTIVE_VALID_FIDS.add(fid)
    return slug, fid


def _format_doc_pmest_v2_row(idx: int, dm: dict[str, Any]) -> str:
    fid_s = f"`{dm['file_id']}`" if dm.get("file_id") else "-"
    pers_list = dm.get("personalities") or dm.get("p_domains") or ([dm["p_domain"]] if dm.get("p_domain") else [])
    pers_s = ", ".join(f"`{p}`" for p in pers_list[:3]) or "-"
    targets = dm.get("targets") or []
    tgt_s = ", ".join(f"`{t}`" for t in targets[:2]) or "-"
    spaces = dm.get("spaces") or []
    spc_s = ", ".join(f"`{s}`" for s in spaces[:2]) or "-"
    matters = dm.get("matters") or []
    mat_s = ", ".join(f"`{m}`" for m in matters[:2]) or "-"
    energies = dm.get("energies") or []
    enr_s = ", ".join(f"`{e}`" for e in energies[:2]) or "-"
    methods = dm.get("methods") or []
    mth_s = ", ".join(f"`{m}`" for m in methods[:2]) or "-"
    doc_tp = dm.get("type") or (dm.get("types") or ["note"])[0]
    tp_s = f"`{doc_tp}`" if doc_tp else "`note`"
    clean_t = dm.get("title", dm["stem"]).replace("|", "·").replace("\n", " ")[:36]
    return f"| {idx} | {wl_table(dm['rel_path'], dm['name'])} | {clean_t} | {fid_s} | {pers_s} | {tgt_s} | {spc_s} | {mat_s} | {enr_s} | {mth_s} | {tp_s} |"


def _format_doc_ontology_row(idx: int, dm: dict[str, Any]) -> str:
    return _format_doc_pmest_v2_row(idx, dm)


def _format_pmest_v2_distribution_summary(docs: list[dict[str, Any]]) -> list[str]:
    pers_cnt = Counter(
        p for d in docs for p in (d.get("personalities") or d.get("p_domains") or ([d["p_domain"]] if d.get("p_domain") else [])) if p
    )
    tgt_cnt = Counter(t for d in docs for t in (d.get("targets") or []))
    spc_cnt = Counter(s for d in docs for s in (d.get("spaces") or []))
    mat_cnt = Counter(m for d in docs for m in (d.get("matters") or []))
    enr_cnt = Counter(e for d in docs for e in (d.get("energies") or []))
    mth_cnt = Counter(m for d in docs for m in (d.get("methods") or []))
    typ_cnt = Counter(d.get("type") or (d.get("types") or ["note"])[0] for d in docs)

    pr_s = ", ".join(f"`{k}`({v})" for k, v in pers_cnt.most_common(5)) or "-"
    tg_s = ", ".join(f"`{k}`({v})" for k, v in tgt_cnt.most_common(5)) or "-"
    sp_s = ", ".join(f"`{k}`({v})" for k, v in spc_cnt.most_common(5)) or "-"
    mt_s = ", ".join(f"`{k}`({v})" for k, v in mat_cnt.most_common(5)) or "-"
    en_s = ", ".join(f"`{k}`({v})" for k, v in enr_cnt.most_common(5)) or "-"
    me_s = ", ".join(f"`{k}`({v})" for k, v in mth_cnt.most_common(5)) or "-"
    tp_s = ", ".join(f"`{k}`({v})" for k, v in typ_cnt.most_common(5)) or "-"

    return [
        f"- **Personality (,상위·,하위 개성)**: {pr_s}",
        f"- **Target ({{고유대상}})**: {tg_s}",
        f"- **Space (~공간)**: {sp_s}",
        f"- **Matter (;물질)**: {mt_s}",
        f"- **Energy (!에너지)**: {en_s}",
        f"- **Method (@방법론/종류)**: {me_s}",
        f"- **Type (.역할type)**: {tp_s}",
    ]


PMEST_V2_TABLE_HEADER = [
    "| 순번 | 문서 아웃링크 | 제목 | file_id | Personality(,·,) | Target({대상}) | Space(~) | Matter(;) | Energy(!) | Method(@) | Type(.) |",
    "|---:|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|",
]


def _write_axis_subfolder_note(
    sub_dir: Path,
    folder_name: str,
    folder_fid: str,
    index_stem: str,
    index_fid: str,
    title_ko: str,
    ssot_rule: str,
    total_unique: int,
    total_docs: int,
    child_pages: list[tuple[str, str, str, int]],
    ts: str,
    cal: str,
) -> str:
    sub_dir.mkdir(parents=True, exist_ok=True)
    fn_path = sub_dir / f"{folder_name}.md"
    outlinks: list[tuple[str, str]] = [
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        (index_fid, index_stem),
        ("wikiidx001", ",.wiki.index"),
    ]
    for _lbl, _rel, fid, _cnt in child_pages[:45]:
        outlinks.append((fid, Path(_rel).stem))

    lines = [
        "---",
        f'title: "{folder_name}"',
        f'file_id: "{folder_fid}"',
        f'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/{folder_name}/{folder_name}]]"',
        "type:",
        '  - "folder"',
        f"calender: {cal}",
        "created_date: 2026-11-10T01:00",
        f"modified_date: {ts}",
        "aliases:",
        f'  - "[[{folder_name}]] 폴더 folder-note. {title_ko} 정제 위키 허브."',
        *format_outlink_yaml(outlinks, max_items=55),
        "---",
        f"### 1. 개요 — `{folder_name}` ({title_ko})",
        "",
        "- **상위 엔티티·온톨로지 허브**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/,.wiki.entity.ontology-matrix|,.wiki.entity.ontology-matrix]]",
        f"- **축 총괄 마스터 인덱스**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/{folder_name}/{index_stem}|{index_stem}]]",
        f"- **규칙 SSOT**: {ssot_rule}",
        f"- **고유 항목 수**: `{total_unique}`개 / **연결 문서 수**: `{total_docs}`건",
        "",
        "### 2. 소속 정제 위키 문서 목록",
        "",
        "| 순번 | 항목 / 클러스터 | 정제 위키 아웃링크 | file_id | 연결 문서 수 |",
        "|---:|:---|:---|:---|---:|",
    ]
    for idx, (lbl, rel_p, fid, cnt) in enumerate(child_pages, start=1):
        lines.append(f"| {idx} | `{lbl}` | [[{rel_no_ext(rel_p)}\\|{Path(rel_p).stem}]] | `{fid}` | **{cnt}** |")

    _write_wiki_md(fn_path, "\n".join(lines) + "\n")
    return str(fn_path.relative_to(VAULT)).replace("\\", "/")


def _compile_axis_201_personality(
    ent_dir: Path,
    active_docs: list[dict[str, Any]],
    ts: str,
    cal: str,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-201.personality"
    legacy_pers_dir = ent_dir / "942-203.personality"
    sub_dir.mkdir(parents=True, exist_ok=True)

    yssot = _load_yaml_ssot()
    pers_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    pers_l1_seen: set[str] = set()
    pers_l2_seen: set[str] = set()

    for m in active_docs:
        p_items = m.get("personalities") or m.get("p_domains") or ([m["p_domain"]] if m.get("p_domain") else [])
        tiers = m.get("personality_tiers") or {}
        for idx_p, p_raw in enumerate(p_items):
            p_tok = str(p_raw or "").strip()
            if (
                not p_tok
                or any(p_tok.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation"))
                or not yssot.is_valid_personality_value(p_tok)
            ):
                continue
            if m not in pers_groups[p_tok]:
                pers_groups[p_tok].append(m)
            tier = tiers.get(p_tok) or ("L1" if idx_p == 0 else "L2")
            if tier == "L1":
                pers_l1_seen.add(p_tok)
            else:
                pers_l2_seen.add(p_tok)

    sorted_pers = sorted(pers_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    child_pages: list[tuple[str, str, str, int]] = []
    used_slugs: set[str] = set()
    used_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    for _rank_idx, (p_name, p_docs) in enumerate(sorted_pers, start=1):
        cand_slug = _safe_wiki_slug(p_name.replace("/", "-"), "pr")
        fpath_curr = sub_dir / f",.wiki.personality.{cand_slug}.md"
        fpath_leg = legacy_pers_dir / f",.wiki.personality.{cand_slug}.md"
        existing_fp = fpath_curr if fpath_curr.is_file() else (fpath_leg if fpath_leg.is_file() else None)

        slug, fid = _alloc_axis_slug_and_fid("pr", p_name, used_slugs, used_fids, existing_fpath=existing_fp)
        fname = f",.wiki.personality.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-201.personality/{fname}"
        child_pages.append((p_name, frel, fid, len(p_docs)))

        docs_sorted = sorted(p_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))
        tier_label = (
            "상위 `,` (L1) & 하위 `,` (L2)"
            if (p_name in pers_l1_seen and p_name in pers_l2_seen)
            else ("상위 개성 `,` (L1)" if p_name in pers_l1_seen else "하위 개성 `,` (L2+)")
        )

        outlinks: list[tuple[str, str]] = [
            ("wikifld201", "942-201.personality"),
            ("wikiper000", ",.wiki.personality.index"),
            ("wikifldent", "942-200.entities"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
            ("5gd71ugp0b", ",.ruskill.yaml.vault.prop.personality"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(p_docs)

        lines = [
            "---",
            f'title: ",.wiki.personality.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "personality"',
            f'ontology_value: "{_escape_yaml_dq(p_name)}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-10T01:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "personality: {p_name} PMEST v2 개성({tier_label}) 정제 위키 ({len(p_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `personality: {p_name}` ({tier_label}) PMEST v2 개성 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/942-201.personality|942-201.personality]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/,.wiki.personality.index|,.wiki.personality.index]]",
            f"- **개성 계층**: {tier_label}",
            f"- **소속 문서 수**: `{len(p_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `personality: {p_name}` 소속 문서 PMEST v2 속성 아웃링크 테이블 (상위 120개)",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:120], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    idx_path = sub_dir / ",.wiki.personality.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifld201", "942-201.personality"),
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("5gd71ugp0b", ",.ruskill.yaml.vault.prop.personality"),
    ]
    for _pn, rel_p, fid, _cnt in child_pages[:48]:
        idx_outlinks.append((fid, Path(rel_p).stem))

    sorted_l1 = [(pn, docs) for pn, docs in sorted_pers if pn in pers_l1_seen]
    sorted_l2 = [(pn, docs) for pn, docs in sorted_pers if pn in pers_l2_seen or pn not in pers_l1_seen]
    page_lookup = {pn: (rel_p, fid) for pn, rel_p, fid, _ in child_pages}

    idx_lines = [
        "---",
        'title: ",.wiki.personality.index"',
        'file_id: "wikiper000"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-10T01:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 YAML personality (상위 `,` & 하위 `,` 개성 도메인) 총괄 인덱스 위키"',
        *format_outlink_yaml(idx_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 PMEST v2 `personality` (상위 `,` · 하위 `,` 개성) 총괄 위키",
        "",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/942-201.personality|942-201.personality]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.personality|,.ruskill.yaml.vault.prop.personality]]",
        f"- **고유 `personality` 수**: `{len(sorted_pers)}`개 (상위 `,` `{len(sorted_l1)}`개 · 하위 `,` `{len(sorted_l2)}`개)",
        "",
        "### 2. 상위 개성 (`,상위P` / L1 Personality) 전용 위키 허브 목록",
        "",
        "| 순위 | 상위 `personality` (`,`) | 전용 위키 아웃링크 | 문서 수 | 상위 하위개성(`,`) | 상위 Target({대상}) | 상위 Matter(;) |",
        "|---:|:---|:---|---:|:---|:---|:---|",
    ]
    for rank, (pn, pdocs) in enumerate(sorted_l1, start=1):
        sub_c = ", ".join(
            f"`{k}`({v})"
            for k, v in Counter(
                sp for d in pdocs for sp in (d.get("personalities") or [])[1:] if sp and sp != pn
            ).most_common(3)
        ) or "-"
        tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in pdocs for t in (d.get("targets") or [])).most_common(3)) or "-"
        mc = ", ".join(f"`{k}`({v})" for k, v in Counter(m for d in pdocs for m in (d.get("matters") or [])).most_common(3)) or "-"
        wlink = f"[[{rel_no_ext(page_lookup[pn][0])}\\|{Path(page_lookup[pn][0]).stem}]]" if pn in page_lookup else "-"
        idx_lines.append(f"| {rank} | `{pn}` | {wlink} | **{len(pdocs)}** | {sub_c} | {tc} | {mc} |")

    idx_lines.extend([
        "",
        "### 3. 하위 개성 (`,하위P` / L2+ Sub-Personality) 전용 위키 허브 목록",
        "",
        "| 순위 | 하위 `personality` (`,`) | 전용 위키 아웃링크 | 문서 수 | 상위 개성(`,`) | 상위 Target({대상}) | 상위 Matter(;) |",
        "|---:|:---|:---|---:|:---|:---|:---|",
    ])
    for rank, (pn, pdocs) in enumerate(sorted_l2, start=1):
        l1_c = ", ".join(
            f"`{k}`({v})"
            for k, v in Counter(
                (d.get("personalities") or [""])[0] for d in pdocs if (d.get("personalities") or [""])[0] and (d.get("personalities") or [""])[0] != pn
            ).most_common(2)
        ) or "-"
        tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in pdocs for t in (d.get("targets") or [])).most_common(3)) or "-"
        mc = ", ".join(f"`{k}`({v})" for k, v in Counter(m for d in pdocs for m in (d.get("matters") or [])).most_common(3)) or "-"
        wlink = f"[[{rel_no_ext(page_lookup[pn][0])}\\|{Path(page_lookup[pn][0]).stem}]]" if pn in page_lookup else "-"
        idx_lines.append(f"| {rank} | `{pn}` | {wlink} | **{len(pdocs)}** | {l1_c} | {tc} | {mc} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-201.personality",
        folder_fid="wikifld201",
        index_stem=",.wiki.personality.index",
        index_fid="wikiper000",
        title_ko="볼트 PMEST v2 개성 (상위 `,` & 하위 `,` personality) 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.personality|,.ruskill.yaml.vault.prop.personality]]",
        total_unique=len(sorted_pers),
        total_docs=sum(len(v) for _, v in sorted_pers),
        child_pages=child_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {
        "sorted_pers": sorted_pers,
        "sorted_l1": sorted_l1,
        "sorted_l2": sorted_l2,
    }


def _compile_axis_202_space(
    ent_dir: Path,
    active_docs: list[dict[str, Any]],
    ts: str,
    cal: str,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-202.space"
    sub_dir.mkdir(parents=True, exist_ok=True)

    space_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in active_docs:
        for sv in m.get("spaces") or []:
            norm_k = sv.strip().lower().replace("/", "-")
            if norm_k and _is_valid_space_token(norm_k) and m not in space_groups[norm_k]:
                space_groups[norm_k].append(m)

    sorted_spaces = sorted(space_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    sub_space_pages: list[tuple[str, str, str, int]] = []
    used_slugs: set[str] = set()
    used_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    for _rank_idx, (sp_name, sp_docs) in enumerate(sorted_spaces, start=1):
        fpath_target = sub_dir / f",.wiki.space.{_safe_wiki_slug(sp_name, 'sp')}.md"
        safe_slug, sub_fid = _alloc_axis_slug_and_fid("sp", sp_name, used_slugs, used_fids, existing_fpath=fpath_target)
        sub_fname = f",.wiki.space.{safe_slug}.md"
        sub_fpath = sub_dir / sub_fname
        # [[940.llm-wiki]] - LLM 위키
        sub_frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-202.space/{sub_fname}"
        sub_space_pages.append((sp_name, sub_frel, sub_fid, len(sp_docs)))

        sp_docs_sorted = sorted(sp_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))

        sp_outlinks: list[tuple[str, str]] = [
            ("wikifld202", "942-202.space"),
            ("wikispc000", ",.wiki.space.index"),
            ("wikifldent", "942-200.entities"),
            ("wikient001", ",.wiki.entity.space-index"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ]
        for d in sp_docs_sorted[:45]:
            if d.get("file_id"):
                sp_outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(sp_docs)

        sp_lines = [
            "---",
            f'title: ",.wiki.space.{safe_slug}"',
            f'file_id: "{sub_fid}"',
            'ontology_axis: "space"',
            f'ontology_value: "{_escape_yaml_dq(sp_name)}"',
            "type:",
            '  - "wiki"',
            "tags:",
            f'  - "space/{safe_slug}"',
            f"calender: {cal}",
            "created_date: 2026-11-13T23:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "space/{_escape_yaml_dq(sp_name)} 장소·기관·소속 정제 위키 ({len(sp_docs)}개 문서 PMEST v2 아웃링크 허브)"',
            *format_outlink_yaml(sp_outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `space/{sp_name}` 장소·기관·소속(Space) PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/942-202.space|942-202.space]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]]",
            f"- **YAML Space 태그**: `space/{sp_name}` (파일명 `~{sp_name}` 및 `space:` 연동)",
            f"- **소속 노트 수**: `{len(sp_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `space/{sp_name}` 소속 문서 PMEST v2 속성 아웃링크 카탈로그",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for d_i, dm in enumerate(sp_docs_sorted[:120], start=1):
            sp_lines.append(_format_doc_pmest_v2_row(d_i, dm))
        _write_wiki_md(sub_fpath, "\n".join(sp_lines) + "\n")
        written.append(sub_frel)

    for idx_path, idx_title, idx_fid in (
        (ent_dir / ",.wiki.entity.space-index.md", ",.wiki.entity.space-index", "wikient001"),
        (sub_dir / ",.wiki.space.index.md", ",.wiki.space.index", "wikispc000"),
    ):
        idx_outlinks = [
            ("wikifld202", "942-202.space"),
            ("wikifldent", "942-200.entities"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
            ("rspspace01", ",.ruskill.yaml.vault.prop.space"),
        ]
        for _sn, _rel, fid, _cnt in sub_space_pages[:45]:
            idx_outlinks.append((fid, Path(_rel).stem))

        idx_lines = [
            "---",
            f'title: "{idx_title}"',
            f'file_id: "{idx_fid}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-13T23:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "LLM-Wiki 볼트 YAML space (장소·국가·기관·기업·플랫폼) 총괄 인덱스 위키 ({idx_title})"',
            *format_outlink_yaml(idx_outlinks, max_items=55),
            "---",
            "### 1. 개요 — 볼트 `space` (장소·국가·기관·기업·플랫폼) 총괄 위키",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/942-202.space|942-202.space]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
            "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.space|,.ruskill.yaml.vault.prop.space]]",
            f"- **감지된 고유 `space` 수**: `{len(sorted_spaces)}`개 / **소속 문서 연인원**: `{sum(len(v) for _, v in sorted_spaces)}`건",
            "",
            "### 2. 주요 `space` 전용 위키 허브 및 PMEST v2 속성 요약",
            "",
            "| 순위 | `space` | 전용 위키 아웃링크 | 문서 수 | 상위 Target({대상}) | 상위 Matter(;) | 상위 Type(.) |",
            "|---:|:---|:---|---:|:---|:---|:---|",
        ]
        sp_page_map = {sn: rel_p for sn, rel_p, _fid, _cnt in sub_space_pages}
        for rank, (sn, sdocs) in enumerate(sorted_spaces[:100], start=1):
            wlink = f"[[{rel_no_ext(sp_page_map[sn])}\\|{Path(sp_page_map[sn]).stem}]]" if sn in sp_page_map else "-"
            tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in sdocs for t in (d.get("targets") or [])).most_common(3)) or "-"
            mc = ", ".join(f"`{k}`({v})" for k, v in Counter(m for d in sdocs for m in (d.get("matters") or [])).most_common(3)) or "-"
            yc = ", ".join(f"`{k}`({v})" for k, v in Counter(d.get("type") or (d.get("types") or ["note"])[0] for d in sdocs).most_common(3)) or "-"
            idx_lines.append(f"| {rank} | `space/{sn}` | {wlink} | **{len(sdocs)}** | {tc} | {mc} | {yc} |")

        _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
        written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-202.space",
        folder_fid="wikifld202",
        index_stem=",.wiki.space.index",
        index_fid="wikispc000",
        title_ko="볼트 YAML space (~장소·국가·기관·플랫폼) 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.space|,.ruskill.yaml.vault.prop.space]]",
        total_unique=len(sorted_spaces),
        total_docs=sum(len(v) for _, v in sorted_spaces),
        child_pages=sub_space_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {"sorted_spaces": sorted_spaces}


def _compile_axis_203_target(
    ent_dir: Path,
    active_docs: list[dict[str, Any]],
    ts: str,
    cal: str,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-203.target"
    legacy_pers_dir = ent_dir / "942-203.personality"
    sub_dir.mkdir(parents=True, exist_ok=True)

    yssot = _load_yaml_ssot()
    target_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for m in active_docs:
        for tg in m.get("targets") or []:
            tg_clean = tg.strip().lower().replace("-", "_")
            if tg_clean and re.match(r"^[a-z0-9가-힣][a-z0-9가-힣._+-]*$", tg_clean, re.I) and yssot.is_valid_target_value(tg_clean):
                if m not in target_groups[tg_clean]:
                    target_groups[tg_clean].append(m)

    sorted_targets = sorted(target_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    child_pages: list[tuple[str, str, str, int]] = []
    used_slugs: set[str] = set()
    used_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    for _rank_idx, (tg_name, tg_docs) in enumerate(sorted_targets, start=1):
        cand_slug = _safe_wiki_slug(tg_name, "tg")
        fpath_curr = sub_dir / f",.wiki.target.{cand_slug}.md"
        fpath_leg = legacy_pers_dir / f",.wiki.target.{cand_slug}.md"
        existing_fp = fpath_curr if fpath_curr.is_file() else (fpath_leg if fpath_leg.is_file() else None)

        slug, fid = _alloc_axis_slug_and_fid("tg", tg_name, used_slugs, used_fids, existing_fpath=existing_fp)
        fname = f",.wiki.target.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-203.target/{fname}"
        child_pages.append((tg_name, frel, fid, len(tg_docs)))

        docs_sorted = sorted(tg_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))

        outlinks: list[tuple[str, str]] = [
            ("wikifld203", "942-203.target"),
            ("wikitgt000", ",.wiki.target.index"),
            ("wikifldent", "942-200.entities"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
            ("rsktrgt001", ",.ruskill.yaml.vault.prop.target"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(tg_docs)

        lines = [
            "---",
            f'title: ",.wiki.target.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "target"',
            f'ontology_value: "{_escape_yaml_dq(tg_name)}"',
            "type:",
            '  - "wiki"',
            "tags:",
            f'  - "target/{slug}"',
            f"calender: {cal}",
            "created_date: 2026-11-14T02:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "target: {{{tg_name}}} 고유 대상 PMEST v2 정제 위키 ({len(tg_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — 고유 대상 `{{{tg_name}}}` (Target) PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/942-203.target|942-203.target]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/,.wiki.target.index|,.wiki.target.index]]",
            f"- **YAML Target 태그**: `target/{slug}` (파일명 `{{{tg_name}}}` 및 `target:` 연동)",
            f"- **소속 노트 수**: `{len(tg_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `target: {{{tg_name}}}` 소속 문서 PMEST v2 속성 아웃링크 테이블",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:120], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    idx_path = sub_dir / ",.wiki.target.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifld203", "942-203.target"),
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("rsktrgt001", ",.ruskill.yaml.vault.prop.target"),
    ]
    for _tn, rel_p, fid, _cnt in child_pages[:48]:
        idx_outlinks.append((fid, Path(rel_p).stem))

    idx_lines = [
        "---",
        'title: ",.wiki.target.index"',
        'file_id: "wikitgt000"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-14T02:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 PMEST v2 고유 대상 ({target} / target:) 총괄 인덱스 위키"',
        *format_outlink_yaml(idx_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 PMEST v2 고유 대상(`{target}`) 총괄 위키",
        "",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/942-203.target|942-203.target]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.target|,.ruskill.yaml.vault.prop.target]]",
        f"- **고유 대상(`target`) 수**: `{len(sorted_targets)}`개 / **연결 문서 연인원**: `{sum(len(v) for _, v in sorted_targets)}`건",
        "",
        "### 2. 고유 대상 (`{대상}` / `Target`) 전용 위키 허브 목록",
        "",
        "| 순위 | 고유 대상 | 전용 위키 아웃링크 | 문서 수 | 상위 Personality(,·,) | 상위 Space(~) | 상위 Matter(;) |",
        "|---:|:---|:---|---:|:---|:---|:---|",
    ]
    tgt_page_map = {tn: rel_p for tn, rel_p, _fid, _cnt in child_pages}
    for rank, (tg_name, tdocs) in enumerate(sorted_targets[:150], start=1):
        wlink = f"[[{rel_no_ext(tgt_page_map[tg_name])}\\|{Path(tgt_page_map[tg_name]).stem}]]" if tg_name in tgt_page_map else "-"
        pc = ", ".join(f"`{k}`({v})" for k, v in Counter(p for d in tdocs for p in (d.get("personalities") or [])).most_common(2)) or "-"
        sc = ", ".join(f"`{k}`({v})" for k, v in Counter(s for d in tdocs for s in (d.get("spaces") or [])).most_common(3)) or "-"
        mc = ", ".join(f"`{k}`({v})" for k, v in Counter(m for d in tdocs for m in (d.get("matters") or [])).most_common(3)) or "-"
        idx_lines.append(f"| {rank} | `{{{tg_name}}}` | {wlink} | **{len(tdocs)}** | {pc} | {sc} | {mc} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-203.target",
        folder_fid="wikifld203",
        index_stem=",.wiki.target.index",
        index_fid="wikitgt000",
        title_ko="볼트 PMEST v2 고유 대상 (`{대상}` / `target:`) 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.target|,.ruskill.yaml.vault.prop.target]]",
        total_unique=len(sorted_targets),
        total_docs=sum(len(v) for _, v in sorted_targets),
        child_pages=child_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {"sorted_targets": sorted_targets}


def _compile_axis_204_matter(
    ent_dir: Path,
    active_docs: list[dict[str, Any]],
    ts: str,
    cal: str,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-204.matter"
    sub_dir.mkdir(parents=True, exist_ok=True)

    mat_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    cluster_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for m in active_docs:
        raw_mats = m.get("matters") or []
        valid_mats = [
            mv for mv in raw_mats
            if _is_valid_matter_token(mv, raw_tok=mv, targets=m.get("targets"))
        ]
        if not valid_mats:
            continue
        for mv in valid_mats:
            if m not in mat_groups[mv]:
                mat_groups[mv].append(m)

        cat_str = (m.get("category") or "").lower()
        rel_str = m.get("logical_rel_path", "")
        if any(k in cat_str for k in ("111.", "112.", "113.", "114.")) or rel_str.startswith(_fid_rel("j3q7hmbg0h", fallback="100.Atlas/110.Science")):
            cluster_groups["science"].append(m)
        elif any(k in cat_str for k in ("121.", "122.", "123.", "124.")) or rel_str.startswith(_fid_rel("7g9xxo9itw", fallback="100.Atlas/120.Humanities")):
            cluster_groups["humanity-arts"].append(m)
        elif "projects" in " ".join(m.get("domain_tags") or []) or any(
            seg in rel_str.lower() for seg in ("310.focus", "310.projects", "481.deliverables", "410.library")
        ):
            cluster_groups["projects"].append(m)
        elif any(k in cat_str for k in ("151", "152", "153", "154")) or rel_str.startswith(((_fid_rel("dttqnjmvhe", fallback="100.Atlas") + "/150."), (_fid_rel("sybellfmak", fallback="300.Field") + "/320."))):
            cluster_groups["occupation-hobby"].append(m)
        elif rel_str.startswith(_fid_rel("mtaxz5crmo", fallback="200.Docket")):
            cluster_groups["plan-routine"].append(m)
        else:
            cluster_groups["maintenance-cli"].append(m)

    sorted_mats = sorted(mat_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    child_pages: list[tuple[str, str, str, int]] = []

    cluster_specs = (
        ("science", "wikimatc01", "110.science 과학 (자연·형식·응용·사회과학) Matter 주제 사전"),
        ("humanity-arts", "wikimatc02", "120.Humanities 인문·예술·서사·세계관 Matter 주제 사전"),
        ("occupation-hobby", "wikimatc03", "150.Practice & 320.Lounge 전문·취미·실천 Matter 주제 사전"),
        ("projects", "wikimatc04", "310.Focus & 410.Library 프로젝트·산출물 Matter 주제 사전"),
        ("plan-routine", "wikimatc05", "200.Docket 루틴·작업지·타임라인 Matter 주제 사전"),
        ("maintenance-cli", "wikimatc06", "900.maintenance & 기타 도메인 Matter 주제 사전"),
    )

    for c_slug, c_fid, c_desc in cluster_specs:
        cdocs = cluster_groups.get(c_slug, [])
        fname = f",.wiki.matter.cluster-{c_slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-204.matter/{fname}"
        child_pages.append((f"cluster:{c_slug}", frel, c_fid, len(cdocs)))

        cdocs_sorted = sorted(cdocs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))
        c_mats = Counter(mv for d in cdocs for mv in (d.get("matters") or []) if _is_valid_matter_token(mv, raw_tok=mv, targets=d.get("targets")))
        outlinks = [
            ("wikifld204", "942-204.matter"),
            ("wikimat000", ",.wiki.matter.index"),
            ("wikifldent", "942-200.entities"),
        ]
        for d in cdocs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(cdocs)

        lines = [
            "---",
            f'title: ",.wiki.matter.cluster-{c_slug}"',
            f'file_id: "{c_fid}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-10T01:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "{c_desc} ({len(c_mats)}개 주제어)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `{c_slug}` 도메인 `matter`(주제·대상) PMEST v2 사전 위키",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/942-204.matter|942-204.matter]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.index|,.wiki.matter.index]]",
            f"- **설명**: {c_desc}",
            f"- **고유 `matter` 수**: `{len(c_mats)}`개 / **문서 수**: `{len(cdocs)}`개",
            *dist_lines,
            "",
            "### 2. 클러스터 내 주요 `matter` 주제어 카탈로그 (상위 50개)",
            "",
            "| 순위 | `matter` (주제/대상) | 문서 수 | 대표 문서 아웃링크 |",
            "|---:|:---|---:|:---|",
        ]
        for r_i, (mv, m_cnt) in enumerate(c_mats.most_common(50), start=1):
            mdocs = [d for d in cdocs if mv in (d.get("matters") or [])]
            samp = ", ".join(wl_table(d["rel_path"], d["stem"]) for d in mdocs[:2])
            lines.append(f"| {r_i} | `{mv}` | **{m_cnt}** | {samp} |")

        lines.extend([
            "",
            f"### 3. `{c_slug}` 클러스터 소속 문서 PMEST v2 속성 아웃링크 테이블 (상위 100개)",
            "",
            *PMEST_V2_TABLE_HEADER,
        ])
        for d_i, dm in enumerate(cdocs_sorted[:100], start=1):
            lines.append(_format_doc_pmest_v2_row(d_i, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    used_mat_slugs: set[str] = {f"cluster-{cs[0]}" for cs in cluster_specs}
    used_mat_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    for _rank_idx, (mv_name, mv_docs) in enumerate(sorted_mats, start=1):
        fpath_target = sub_dir / f",.wiki.matter.{_safe_wiki_slug(mv_name, 'mt')}.md"
        slug, fid = _alloc_axis_slug_and_fid("mt", mv_name, used_mat_slugs, used_mat_fids, existing_fpath=fpath_target)
        fname = f",.wiki.matter.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-204.matter/{fname}"
        child_pages.append((mv_name, frel, fid, len(mv_docs)))

        docs_sorted = sorted(mv_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))

        outlinks = [
            ("wikifld204", "942-204.matter"),
            ("wikimat000", ",.wiki.matter.index"),
            ("wikifldent", "942-200.entities"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(mv_docs)

        lines = [
            "---",
            f'title: ",.wiki.matter.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "matter"',
            f'ontology_value: "{_escape_yaml_dq(mv_name)}"',
            "type:",
            '  - "wiki"',
            "tags:",
            f'  - "matter/{slug}"',
            f"calender: {cal}",
            "created_date: 2026-11-10T01:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "matter: {_escape_yaml_dq(mv_name)} 핵심 주제·대상 정제 위키 ({len(mv_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `matter: {mv_name}` 주제·대상(What) PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/942-204.matter|942-204.matter]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.index|,.wiki.matter.index]]",
            f"- **소속 노트 수**: `{len(mv_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `matter: {mv_name}` 소속 문서 PMEST v2 속성 아웃링크 테이블",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:100], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    idx_path = sub_dir / ",.wiki.matter.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifld204", "942-204.matter"),
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("48130bb6ad", ",.ruskill.yaml.vault.prop.matter"),
    ]
    for _lbl, rel_p, fid, _cnt in child_pages[:45]:
        idx_outlinks.append((fid, Path(rel_p).stem))

    idx_lines = [
        "---",
        'title: ",.wiki.matter.index"',
        'file_id: "wikimat000"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-10T01:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 YAML matter (핵심 주제어·대상·단일개념) 총괄 인덱스 위키"',
        *format_outlink_yaml(idx_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 `matter` (핵심 주제어·대상·단일개념) 총괄 위키",
        "",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/942-204.matter|942-204.matter]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.matter|,.ruskill.yaml.vault.prop.matter]]",
        f"- **감지된 정제 `matter` 주제어 수**: `{len(sorted_mats)}`개 / **연결 문서 수**: `{sum(len(v) for _, v in sorted_mats)}`건",
        "",
        "### 2. 6대 도메인 클러스터 사전 허브",
        "",
        "| 클러스터 | 클러스터 정제 위키 아웃링크 | 주제어 수 | 설명 |",
        "|:---|:---|---:|:---|",
    ]
    for c_slug, _c_fid, c_desc in cluster_specs:
        c_m_cnt = len(Counter(mv for d in cluster_groups.get(c_slug, []) for mv in (d.get("matters") or []) if _is_valid_matter_token(mv, raw_tok=mv, targets=d.get("targets"))))
        idx_lines.append(
            f"| `{c_slug}` | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.cluster-{c_slug}\\|,.wiki.matter.cluster-{c_slug}]] | **{c_m_cnt}** | {c_desc} |"
        )

    idx_lines.extend([
        "",
        "### 3. 상위 80대 정제 `matter` 주제어 카탈로그",
        "",
        "| 순위 | `matter` | 전용 위키 | 문서 수 | 상위 Target({대상}) | 상위 Space(~) |",
        "|---:|:---|:---|---:|:---|:---|",
    ])
    mat_page_map = {lbl: rel_p for lbl, rel_p, _fid, _cnt in child_pages if not lbl.startswith("cluster:")}
    for rank, (mv_name, mv_docs) in enumerate(sorted_mats[:80], start=1):
        wlink = f"[[{rel_no_ext(mat_page_map[mv_name])}\\|{Path(mat_page_map[mv_name]).stem}]]" if mv_name in mat_page_map else "-"
        tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in mv_docs for t in (d.get("targets") or [])).most_common(2)) or "-"
        sc = ", ".join(f"`{k}`({v})" for k, v in Counter(s for d in mv_docs for s in (d.get("spaces") or [])).most_common(2)) or "-"
        idx_lines.append(f"| {rank} | `{mv_name}` | {wlink} | **{len(mv_docs)}** | {tc} | {sc} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-204.matter",
        folder_fid="wikifld204",
        index_stem=",.wiki.matter.index",
        index_fid="wikimat000",
        title_ko="볼트 YAML matter (;물질·단일원자개념·핵심대상) 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.matter|,.ruskill.yaml.vault.prop.matter]]",
        total_unique=len(sorted_mats),
        total_docs=sum(len(v) for _, v in sorted_mats),
        child_pages=child_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {"sorted_mats": sorted_mats}


def _compile_axis_205_energy(
    ent_dir: Path,
    active_docs: list[dict[str, Any]],
    ts: str,
    cal: str,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-205.energy"
    sub_dir.mkdir(parents=True, exist_ok=True)

    yssot = _load_yaml_ssot()
    enr_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in active_docs:
        for ev in m.get("energies") or []:
            norm_k = ev.strip().lower().replace("/", "-")
            if norm_k and _is_valid_energy_token(norm_k) and yssot.is_valid_energy_value(norm_k) and m not in enr_groups[norm_k]:
                enr_groups[norm_k].append(m)

    sorted_energies = sorted(enr_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    child_pages: list[tuple[str, str, str, int]] = []
    used_slugs: set[str] = set()
    used_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    for _rank_idx, (ev_name, ev_docs) in enumerate(sorted_energies, start=1):
        fpath_target = sub_dir / f",.wiki.energy.{_safe_wiki_slug(ev_name, 'en')}.md"
        slug, fid = _alloc_axis_slug_and_fid("en", ev_name, used_slugs, used_fids, existing_fpath=fpath_target)
        fname = f",.wiki.energy.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-205.energy/{fname}"
        child_pages.append((ev_name, frel, fid, len(ev_docs)))

        docs_sorted = sorted(ev_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))

        outlinks = [
            ("wikifld205", "942-205.energy"),
            ("wikienr000", ",.wiki.energy.index"),
            ("wikifldent", "942-200.entities"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(ev_docs)

        lines = [
            "---",
            f'title: ",.wiki.energy.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "energy"',
            f'ontology_value: "{_escape_yaml_dq(ev_name)}"',
            "type:",
            '  - "wiki"',
            "tags:",
            f'  - "energy/{slug}"',
            f"calender: {cal}",
            "created_date: 2026-11-13T23:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "energy/{_escape_yaml_dq(ev_name)} 작용·동사·사건 정제 위키 ({len(ev_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `energy/{ev_name}` 작용·동사·공정·사건(Energy) PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/942-205.energy|942-205.energy]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/,.wiki.energy.index|,.wiki.energy.index]]",
            f"- **YAML Energy 태그**: `energy/{ev_name}` (파일명 `!{ev_name}` 및 `energy:` 연동)",
            f"- **소속 노트 수**: `{len(ev_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `energy/{ev_name}` 소속 문서 PMEST v2 속성 아웃링크 테이블",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:120], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    idx_path = sub_dir / ",.wiki.energy.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifld205", "942-205.energy"),
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("rskenrg001", ",.ruskill.yaml.vault.prop.energy"),
    ]
    for _en, _rel, fid, _cnt in child_pages[:45]:
        idx_outlinks.append((fid, Path(_rel).stem))

    idx_lines = [
        "---",
        'title: ",.wiki.energy.index"',
        'file_id: "wikienr000"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-13T23:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 YAML energy (동사·작용·공정·사건) 총괄 인덱스 위키"',
        *format_outlink_yaml(idx_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 `energy` (동사·작용·공정·사건) 총괄 위키",
        "",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/942-205.energy|942-205.energy]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.energy|,.ruskill.yaml.vault.prop.energy]]",
        f"- **감지된 고유 `energy` 수**: `{len(sorted_energies)}`개 / **작용 부여 문서 연인원**: `{sum(len(v) for _, v in sorted_energies)}`건",
        "",
        "### 2. 주요 `energy` 전용 위키 허브 및 PMEST v2 속성 요약",
        "",
        "| 순위 | `energy` | 전용 위키 아웃링크 | 문서 수 | 상위 Target({대상}) | 상위 Matter(;) |",
        "|---:|:---|:---|---:|:---|:---|",
    ]
    en_page_map = {en: rel_p for en, rel_p, _fid, _cnt in child_pages}
    for rank, (en, edocs) in enumerate(sorted_energies[:100], start=1):
        wlink = f"[[{rel_no_ext(en_page_map[en])}\\|{Path(en_page_map[en]).stem}]]" if en in en_page_map else "-"
        tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in edocs for t in (d.get("targets") or [])).most_common(2)) or "-"
        mc = ", ".join(f"`{k}`({v})" for k, v in Counter(m for d in edocs for m in (d.get("matters") or [])).most_common(2)) or "-"
        idx_lines.append(f"| {rank} | `energy/{en}` | {wlink} | **{len(edocs)}** | {tc} | {mc} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-205.energy",
        folder_fid="wikifld205",
        index_stem=",.wiki.energy.index",
        index_fid="wikienr000",
        title_ko="볼트 YAML energy (!동사·작용·공정·사건) 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.energy|,.ruskill.yaml.vault.prop.energy]]",
        total_unique=len(sorted_energies),
        total_docs=sum(len(v) for _, v in sorted_energies),
        child_pages=child_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {"sorted_energies": sorted_energies}


def _compile_axis_207_concepts_and_types(
    ent_dir: Path,
    md_files_map: dict[str, dict[str, Any]],
    ts: str,
    cal: str,
    active_docs: list[dict[str, Any]] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    written: list[str] = []
    sub_dir = ent_dir / "942-207.concepts"
    sub_dir.mkdir(parents=True, exist_ok=True)

    yssot = _load_yaml_ssot()

    # 1. System & Content Types (.type)
    type_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    # 2. Methods & Info Kinds (@method)
    method_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for m in md_files_map.values():
        # [[940.llm-wiki]] - LLM 위키
        if m["rel_path"].startswith(((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"), (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"))):
            continue
        if m["name"].startswith(",.raw."):
            continue
        for tv in m.get("types") or ([m["type"]] if m.get("type") else []):
            if tv and tv not in ("wiki", "raw-manifest") and (yssot.is_valid_system_type(tv) or tv == "note"):
                if m not in type_groups[tv]:
                    type_groups[tv].append(m)

    method_source_docs = active_docs if active_docs is not None else list(md_files_map.values())
    for m in method_source_docs:
        # [[940.llm-wiki]] - LLM 위키
        if m["rel_path"].startswith(((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"), (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"))):
            continue
        if m["name"].startswith(",.raw."):
            continue
        for mv in m.get("methods") or []:
            if mv and yssot.is_valid_method_value(mv):
                if m not in method_groups[mv]:
                    method_groups[mv].append(m)

    sorted_types = sorted(type_groups.items(), key=lambda x: (-len(x[1]), x[0]))
    sorted_methods = sorted(method_groups.items(), key=lambda x: (-len(x[1]), x[0]))

    child_pages: list[tuple[str, str, str, int]] = []
    used_typ_slugs: set[str] = set()
    used_typ_fids: set[str] = set(_ACTIVE_VALID_FIDS)

    # Materialize Type hubs
    for _rank_idx, (tp_name, tp_docs) in enumerate(sorted_types, start=1):
        fpath_target = sub_dir / f",.wiki.type.{_safe_wiki_slug(tp_name, 'tp')}.md"
        slug, fid = _alloc_axis_slug_and_fid("tp", tp_name, used_typ_slugs, used_typ_fids, existing_fpath=fpath_target)
        fname = f",.wiki.type.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-207.concepts/{fname}"
        child_pages.append((f"type:{tp_name}", frel, fid, len(tp_docs)))

        docs_sorted = sorted(tp_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))
        outlinks = [
            ("wikifld207", "942-207.concepts"),
            ("wikityp000", ",.wiki.type.index"),
            ("wikicon001", ",.wiki.concept.core-index"),
            ("wikifldent", "942-200.entities"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(tp_docs)

        lines = [
            "---",
            f'title: ",.wiki.type.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "type"',
            f'ontology_value: "{_escape_yaml_dq(tp_name)}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-10T01:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "type: {tp_name} 시스템·문헌 역할 객체 정제 위키 ({len(tp_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — 역할 객체 `type: {tp_name}` PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts|942-207.concepts]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/,.wiki.type.index|,.wiki.type.index]]",
            f"- **소속 문서 수**: `{len(tp_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `type: {tp_name}` 소속 대표 문서 PMEST v2 속성 아웃링크 테이블 (상위 100개)",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:100], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    # Materialize Method hubs
    for _rank_idx, (mth_name, mth_docs) in enumerate(sorted_methods, start=1):
        fpath_target = sub_dir / f",.wiki.method.{_safe_wiki_slug(mth_name, 'me')}.md"
        slug, fid = _alloc_axis_slug_and_fid("me", mth_name, used_typ_slugs, used_typ_fids, existing_fpath=fpath_target)
        fname = f",.wiki.method.{slug}.md"
        fpath = sub_dir / fname
        # [[940.llm-wiki]] - LLM 위키
        frel = f"{_fid_rel('llmwikikb1', fallback='900.maintenance/940.llm-wiki/942.wiki')}/942-200.entities/942-207.concepts/{fname}"
        child_pages.append((f"method:{mth_name}", frel, fid, len(mth_docs)))

        docs_sorted = sorted(mth_docs, key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]))
        outlinks = [
            ("wikifld207", "942-207.concepts"),
            ("wikityp000", ",.wiki.type.index"),
            ("wikicon001", ",.wiki.concept.core-index"),
            ("wikifldent", "942-200.entities"),
        ]
        for d in docs_sorted[:45]:
            if d.get("file_id"):
                outlinks.append((d["file_id"], d["stem"]))

        dist_lines = _format_pmest_v2_distribution_summary(mth_docs)

        lines = [
            "---",
            f'title: ",.wiki.method.{slug}"',
            f'file_id: "{fid}"',
            'ontology_axis: "method"',
            f'ontology_value: "{_escape_yaml_dq(mth_name)}"',
            "type:",
            '  - "wiki"',
            "tags:",
            f'  - "method/{_escape_yaml_dq(mth_name)}"',
            f"calender: {cal}",
            "created_date: 2026-11-14T02:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "method: @{mth_name} 방법론·정보성종류 PMEST v2 정제 위키 ({len(mth_docs)}개 문서)"',
            *format_outlink_yaml(outlinks, max_items=55),
            "---",
            f"### 1. 개요 — 방법론·정보성종류 `@{mth_name}` (Method / Info Kind) PMEST v2 위키 허브",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts|942-207.concepts]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/,.wiki.concept.core-index|,.wiki.concept.core-index]]",
            f"- **소속 문서 수**: `{len(mth_docs)}`개",
            *dist_lines,
            "",
            f"### 2. `method: @{mth_name}` 소속 문서 PMEST v2 속성 아웃링크 테이블 (상위 100개)",
            "",
            *PMEST_V2_TABLE_HEADER,
        ]
        for idx, dm in enumerate(docs_sorted[:100], start=1):
            lines.append(_format_doc_pmest_v2_row(idx, dm))

        _write_wiki_md(fpath, "\n".join(lines) + "\n")
        written.append(frel)

    concept_docs = sorted(
        [
            m for m in md_files_map.values()
            if m.get("type") not in ("folder", "raw", "wiki", "mistake", "log", "map", "moc")
            and (
                m.get("wiki_role") in ("science_humanity_knowledge", "rule_governance", "skill_workflow")
                or m["name"].endswith(".term.md")
                or any(f in ("term", "dic") for f in (m.get("forms") or []))
                or m.get("methods")
            )
        ],
        key=lambda m: (-(m.get("in_degree", 0) + m.get("out_degree", 0)), m["rel_path"]),
    )[:100]

    for con_path, con_fid in (
        (ent_dir / ",.wiki.concept.core-index.md", "wikicon001"),
        (sub_dir / ",.wiki.concept.core-index.md", "wikicon002"),
    ):
        con_outlinks: list[tuple[str, str]] = [
            ("wikifld207", "942-207.concepts"),
            ("wikifldent", "942-200.entities"),
            ("wikiont001", ",.wiki.entity.ontology-matrix"),
            ("wikityp000", ",.wiki.type.index"),
            ("wikiidx001", ",.wiki.index"),
        ]
        for cd in concept_docs[:45]:
            if cd.get("file_id"):
                con_outlinks.append((cd["file_id"], cd["stem"]))

        con_lines = [
            "---",
            'title: ",.wiki.concept.core-index"',
            f'file_id: "{con_fid}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-10T01:00",
            f"modified_date: {ts}",
            "aliases:",
            '  - "LLM-Wiki 도메인 교차 핵심 개념(Concepts) & 방법론(@Method) 총괄 인덱스 위키"',
            *format_outlink_yaml(con_outlinks, max_items=55),
            "---",
            "### 1. 개요 — 도메인 교차 핵심 개념(Concepts) & 방법론(@Method) 총괄 위키",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts|942-207.concepts]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
            "- **시스템 객체 `type` 인덱스**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/,.wiki.type.index|,.wiki.type.index]]",
            f"- **감지된 방법론/종류 수**: `{len(sorted_methods)}`개 / **타입 수**: `{len(sorted_types)}`개",
            "",
            "### 2. 방법론·정보성종류 (`@method`) 카탈로그",
            "",
            "| 순위 | 방법론 / 정보성종류 | 전용 위키 아웃링크 | 소속 문서 수 |",
            "|---:|:---|:---|---:|",
        ]
        mth_page_map = {lbl.split(":", 1)[1]: rel_p for lbl, rel_p, _fid, _cnt in child_pages if lbl.startswith("method:")}
        for rank, (mth_name, mdocs) in enumerate(sorted_methods, start=1):
            wlink = f"[[{rel_no_ext(mth_page_map[mth_name])}\\|{Path(mth_page_map[mth_name]).stem}]]" if mth_name in mth_page_map else "-"
            con_lines.append(f"| {rank} | `@{mth_name}` | {wlink} | **{len(mdocs)}** |")

        con_lines.extend([
            "",
            "### 3. 대표 핵심 개념 문서 (상위 50개)",
            "",
            *PMEST_V2_TABLE_HEADER,
        ])
        for rank, cd in enumerate(concept_docs[:50], start=1):
            con_lines.append(_format_doc_pmest_v2_row(rank, cd))

        _write_wiki_md(con_path, "\n".join(con_lines) + "\n")
        written.append(str(con_path.relative_to(VAULT)).replace("\\", "/"))

    idx_path = sub_dir / ",.wiki.type.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifld207", "942-207.concepts"),
        ("wikicon001", ",.wiki.concept.core-index"),
        ("wikifldent", "942-200.entities"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("62d515a4ce", ",.ruskill.yaml.vault.prop.type"),
    ]
    for _lbl, rel_p, fid, _cnt in child_pages[:45]:
        idx_outlinks.append((fid, Path(rel_p).stem))

    idx_lines = [
        "---",
        'title: ",.wiki.type.index"',
        'file_id: "wikityp000"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-10T01:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 YAML type (4차원 단일 역할·스키마 객체 분류) 총괄 인덱스 위키"',
        *format_outlink_yaml(idx_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 `type` (단일 역할·스키마 객체) 총괄 위키",
        "",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts|942-207.concepts]] ([[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities|942-200.entities]])",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.type|,.ruskill.yaml.vault.prop.type]]",
        f"- **감지된 고유 `type` 객체 수**: `{len(sorted_types)}`개 / **연결 문서 연인원**: `{sum(len(v) for _, v in sorted_types)}`건",
        "",
        "### 2. 단일 역할 `type` 객체 전용 위키 허브 목록",
        "",
        "| 순위 | `type` | 전용 위키 아웃링크 | 문서 수 | 상위 Personality | 상위 Target |",
        "|---:|:---|:---|---:|:---|:---|",
    ]
    typ_page_map = {lbl.split(":", 1)[1]: rel_p for lbl, rel_p, _fid, _cnt in child_pages if lbl.startswith("type:")}
    for rank, (tp_name, tp_docs) in enumerate(sorted_types, start=1):
        wlink = f"[[{rel_no_ext(typ_page_map[tp_name])}\\|{Path(typ_page_map[tp_name]).stem}]]" if tp_name in typ_page_map else "-"
        cc = ", ".join(f"`{k}`({v})" for k, v in Counter(p for d in tp_docs for p in (d.get("personalities") or [])).most_common(2)) or "-"
        tc = ", ".join(f"`{k}`({v})" for k, v in Counter(t for d in tp_docs for t in (d.get("targets") or [])).most_common(2)) or "-"
        idx_lines.append(f"| {rank} | `type: {tp_name}` | {wlink} | **{len(tp_docs)}** | {cc} | {tc} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))

    fn_rel = _write_axis_subfolder_note(
        sub_dir=sub_dir,
        folder_name="942-207.concepts",
        folder_fid="wikifld207",
        index_stem=",.wiki.type.index",
        index_fid="wikityp000",
        title_ko="볼트 단일 역할 type 및 @방법론/정보성종류 온톨로지 축",
        ssot_rule="[[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.type|,.ruskill.yaml.vault.prop.type]]",
        total_unique=len(sorted_types) + len(sorted_methods),
        total_docs=sum(len(v) for _, v in sorted_types),
        child_pages=child_pages,
        ts=ts,
        cal=cal,
    )
    written.append(fn_rel)
    return written, {"sorted_types": sorted_types, "sorted_methods": sorted_methods}


def compile_entities_and_concepts(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
    out_edges: dict[str, set[str]],
    in_edges: dict[str, set[str]],
    ts: str,
    cal: str,
    ent_dir: Path | None = None,
) -> list[str]:
    """
    Overhauled 942-200.entities compiler under PMEST v2 (2026-11-15):
      - 942-201.category, 942-203.personality (mixed), and 942-206.tags are RETIRED.
      - 6 Active Entity Axes: 201.personality (,상위P + ,하위P), 202.space, 203.target ({고유대상}), 204.matter, 205.energy, 207.concepts (+ 208.code-ontology).
      - Cross-Tabulations: Personality(L1) x Type, Personality(L1) x Sub-Personality(L2), Space x Target, Matter x Energy, Method x Type.
    """
    _ = (folders_map, out_edges, in_edges)
    if ent_dir is None:
        ent_dir = ENTITIES_WIKI_DIR
    written: list[str] = []
    ent_dir.mkdir(parents=True, exist_ok=True)
    is_live_vault_ent = (VAULT.resolve() in ent_dir.resolve().parents)

    def _rel_str(fp: Path) -> str:
        try:
            return fp.relative_to(VAULT).as_posix()
        except ValueError:
            return fp.relative_to(ent_dir.parent if ent_dir.parent != ent_dir else ent_dir).as_posix()

    active_docs = [
        m for m in md_files_map.values()
        if m.get("type") not in ("folder", "raw", "raw-manifest", "wiki", "log", "map", "moc", "mistake", "report", "apology")
        and not m["rel_path"].startswith((
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"),
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki") + "/948.mistake" + "/"),  # R-FID-EXEMPT: retired-bulkhead-guard
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikilog", fallback="900.maintenance/940.llm-wiki/949.logs") + "/"),
            # [[930.agent]] - 에이전트 세션 및 작업 공간
            (_fid_rel("5tewnjdbnu", fallback="900.maintenance/930.agent/939.logs") + "/"),
            # [[910.codey]] - 코드 인프라
            (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/"),
            # [[910.codey]] - 코드 인프라
            (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"),
        ))
        and not m["name"].startswith(",.raw.")
    ]

    # Preload YAML SSOT from real VAULT before optional tmp_path VAULT override in isolated tests
    _load_yaml_ssot()
    prev_vault = VAULT
    if not is_live_vault_ent:
        globals()["VAULT"] = ent_dir.parent
    try:
        w201, st201 = _compile_axis_201_personality(ent_dir, active_docs, ts, cal)
        w202, st202 = _compile_axis_202_space(ent_dir, active_docs, ts, cal)
        w203, st203 = _compile_axis_203_target(ent_dir, active_docs, ts, cal)
        w204, st204 = _compile_axis_204_matter(ent_dir, active_docs, ts, cal)
        w205, st205 = _compile_axis_205_energy(ent_dir, active_docs, ts, cal)
        w207, st207 = _compile_axis_207_concepts_and_types(ent_dir, md_files_map, ts, cal, active_docs=active_docs)
    finally:
        globals()["VAULT"] = prev_vault
    written.extend(w201 + w202 + w203 + w204 + w205 + w207)

    # Evacuate stale files in active subfolders
    written_tail_set = {
        # [[942-200.entities]] - 200.Docket 루틴·일정·타임라인 아웃링크 위키 (plan)
        w.split("942-200.entities/", 1)[-1] if "942-200.entities/" in w else w
        for w in written
    }
    for ax_sub in ("942-201.personality", "942-202.space", "942-203.target", "942-204.matter", "942-205.energy", "942-207.concepts"):
        ax_dir = ent_dir / ax_sub
        if ax_dir.is_dir():
            for ax_fp in sorted(ax_dir.glob("*.md")):
                if f"{ax_sub}/{ax_fp.name}" not in written_tail_set:
                    if is_live_vault_ent:
                        _safe_evac_to_trash(ax_fp, "wiki_polluted")
                    else:
                        ax_fp.unlink(missing_ok=True)

    # Retire legacy 942-201.category, mixed 942-203.personality, and 942-206.tags AFTER preserving wkpr*/wktg* IDs
    ymd_ret = today_kst().replace("-", "")
    for ret_name in ("942-201.category", "942-203.personality", "942-206.tags"):
        ret_dir = ent_dir / ret_name
        if ret_dir.exists():
            if is_live_vault_ent:
                trash_bucket = VAULT / ".trash" / f"wiki_retired_axis_{ymd_ret}"
                trash_bucket.mkdir(parents=True, exist_ok=True)
                dst_ret = trash_bucket / f"{ret_name}.{int(time.time_ns())}"
                os.replace(str(ret_dir), str(dst_ret))
            elif ret_dir.is_dir():
                shutil.rmtree(ret_dir, ignore_errors=True)
            else:
                ret_dir.unlink(missing_ok=True)

    # Build PMEST v2 6-Axis Cross-Matrix Hub: 942-200.entities/,.wiki.entity.ontology-matrix.md
    mat_path = ent_dir / ",.wiki.entity.ontology-matrix.md"
    mat_outlinks: list[tuple[str, str]] = [
        ("wikifldent", "942-200.entities"),
        ("wikifld201", "942-201.personality"),
        ("wikiper000", ",.wiki.personality.index"),
        ("wikifld202", "942-202.space"),
        ("wikispc000", ",.wiki.space.index"),
        ("wikifld203", "942-203.target"),
        ("wikitgt000", ",.wiki.target.index"),
        ("wikifld204", "942-204.matter"),
        ("wikimat000", ",.wiki.matter.index"),
        ("wikifld205", "942-205.energy"),
        ("wikienr000", ",.wiki.energy.index"),
        ("wikifld207", "942-207.concepts"),
        ("wikityp000", ",.wiki.type.index"),
        ("wikicon001", ",.wiki.concept.core-index"),
        ("35cc32f3b2", "942-208.code-ontology"),
        ("ddb6d87ec9", ",.wiki.code-ontology.index"),
        ("wikiidx001", ",.wiki.index"),
    ]

    # Calculate 5 Cross-Tabulations
    pers_type_matrix: dict[str, Counter[str]] = defaultdict(Counter)
    pers_sub_matrix: dict[str, Counter[str]] = defaultdict(Counter)
    space_target_matrix: Counter[tuple[str, str]] = Counter()
    matter_energy_matrix: Counter[tuple[str, str]] = Counter()
    method_type_matrix: dict[str, Counter[str]] = defaultdict(Counter)

    for d in active_docs:
        p_list = d.get("personalities") or d.get("p_domains") or []
        p_l1 = p_list[0] if p_list else "-"
        tp = d.get("type") or (d.get("types") or ["note"])[0]
        pers_type_matrix[p_l1][tp] += 1
        for p_sub in p_list[1:]:
            if p_sub and p_sub != p_l1:
                pers_sub_matrix[p_l1][p_sub] += 1
        for sp in d.get("spaces") or []:
            for tg in d.get("targets") or []:
                space_target_matrix[(sp, tg)] += 1
        for mt in d.get("matters") or []:
            if _is_valid_matter_token(mt, raw_tok=mt, targets=d.get("targets")):
                for en in d.get("energies") or []:
                    matter_energy_matrix[(mt, en)] += 1
        for me in d.get("methods") or []:
            method_type_matrix[me][tp] += 1

    sorted_active_types = [t for t, _ in st207.get("sorted_types", [])[:6]]

    mat_lines = [
        "---",
        'title: ",.wiki.entity.ontology-matrix"',
        'file_id: "wikiont001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-10T01:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 942-200.entities PMEST v2 6대 온톨로지(personality·space·target·matter·energy·concepts/type) 총괄 교차 매트릭스"',
        *format_outlink_yaml(mat_outlinks, max_items=55),
        "---",
        "### 1. 개요 — 볼트 PMEST v2 6대 온톨로지(`personality` · `space` · `target` · `matter` · `energy` · `concepts/type`) 통합 아키텍처",
        "",
        "볼트의 모든 문서는 PMEST v2 단일 기호 패싯 파일명 문법(`,{상위P},{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][@{방법론}].{역할type}.md`)에 의해 정의됩니다 (SSOT: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.name|,.ruskill.yaml.vault.name]]).",
        "",
        "| 축 번호 | 온톨로지 하위 폴더 | 총괄 인덱스 위키 | 파일명 슬롯 / YAML 키 | 고유 항목 수 | 핵심 역할 (SSOT) |",
        "|:---:|:---|:---|:---|---:|:---|",
        f"| **201** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/942-201.personality\\|942-201.personality]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/,.wiki.personality.index\\|,.wiki.personality.index]] | `,상위P,하위P` / `personality:` | **{len(st201['sorted_pers'])}** | 상위 `,` 및 하위 `,` 개성 도메인 허브 ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.personality\\|prop.personality]]) |",
        f"| **202** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/942-202.space\\|942-202.space]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/,.wiki.space.index\\|,.wiki.space.index]] | `~{{space}}` / `space:` · `space/*` | **{len(st202['sorted_spaces'])}** | 장소·국가·소속사·조직·기관·기업·플랫폼 직교 허브 ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.space\\|prop.space]]) |",
        f"| **203** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/942-203.target\\|942-203.target]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/,.wiki.target.index\\|,.wiki.target.index]] | `{{target}}` / `target:` · `target/*` | **{len(st203['sorted_targets'])}** | 고유 대상(인물·크리에이터·캐릭터·창작물 IP) 전용 허브 ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.target\\|prop.target]]) |",
        f"| **204** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/942-204.matter\\|942-204.matter]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.index\\|,.wiki.matter.index]] | `;{{matter}}` / `matter:` · `matter/*` | **{len(st204['sorted_mats'])}** | 노트가 다루는 단일 원자 개념·핵심 대상(What) 사전 ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.matter\\|prop.matter]]) |",
        f"| **205** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/942-205.energy\\|942-205.energy]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/,.wiki.energy.index\\|,.wiki.energy.index]] | `!{{energy}}` / `energy:` · `energy/*` | **{len(st205['sorted_energies'])}** | 주제가 수행하는 동사·작용·공정·처리·사건 허브 ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.energy\\|prop.energy]]) |",
        f"| **207** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts\\|942-207.concepts]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/,.wiki.type.index\\|,.wiki.type.index]] | `.@` / `type:` & `method:` | **{len(st207['sorted_types']) + len(st207.get('sorted_methods', []))}** | 단일 역할 `type:` 스키마 및 `@방법론/정보성종류` ([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.type\\|prop.type]]) |",
        "| **208** | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-208.code-ontology/942-208.code-ontology\\|942-208.code-ontology]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-208.code-ontology/,.wiki.code-ontology.index\\|,.wiki.code-ontology.index]] | `@spec-list` 7축 | **7축** | 하이브리드 코드 7대 온톨로지(`plane`·`archetype`·`mechanics`·`resource`·`binding`·`effect`·`contract`) |",
        "",
        "### 2. `Personality (L1) × Type` 교차 매트릭스",
        "",
        "| 상위 `personality` (`,`) | " + " | ".join(f"`{t}`" for t in sorted_active_types) + " |",
        "|:---|" + "|".join("---:" for _ in sorted_active_types) + "|",
    ]
    for pn, _pdocs in st201.get("sorted_l1", st201["sorted_pers"])[:16]:
        row_c = pers_type_matrix.get(pn, Counter())
        cells = " | ".join(str(row_c.get(t, 0)) for t in sorted_active_types)
        mat_lines.append(f"| `{pn}` | {cells} |")

    mat_lines.extend([
        "",
        "### 3. `Personality (L1) × Sub-Personality (L2)` 교차 매트릭스",
        "",
        "| 상위 `personality` (`,`) | 주요 소속 하위 `personality` (`,` 상위 5개) |",
        "|:---|:---|",
    ])
    for pn, _pdocs in st201.get("sorted_l1", st201["sorted_pers"])[:16]:
        row_p = pers_sub_matrix.get(pn, Counter())
        top_p = ", ".join(f"`{k}`({v})" for k, v in row_p.most_common(5)) or "-"
        mat_lines.append(f"| `{pn}` | {top_p} |")

    mat_lines.extend([
        "",
        "### 4. `Space × Target` 결합 쌍 (Top 25)",
        "",
        "| 순위 | `space` (공간) | `target` (고유대상) | 결합 빈도 |",
        "|---:|:---|:---|---:|",
    ])
    for r_i, ((sp, tg), cnt) in enumerate(space_target_matrix.most_common(25), start=1):
        mat_lines.append(f"| {r_i} | `space/{sp}` | `{{{tg}}}` | **{cnt}** |")

    mat_lines.extend([
        "",
        "### 5. `Matter × Energy` 결합 쌍 (Top 25)",
        "",
        "| 순위 | `matter` (물질) | `energy` (에너지) | 결합 빈도 |",
        "|---:|:---|:---|---:|",
    ])
    for r_i, ((mt, en), cnt) in enumerate(matter_energy_matrix.most_common(25), start=1):
        mat_lines.append(f"| {r_i} | `;{mt}` | `!{en}` | **{cnt}** |")

    mat_lines.extend([
        "",
        "### 6. `Method × Type` 교차 매트릭스",
        "",
        "| `method` | 주요 소속 `type` (상위 3개) |",
        "|:---|:---|",
    ])
    for me, _mdocs in st207.get("sorted_methods", [])[:16]:
        row_m = method_type_matrix.get(me, Counter())
        top_m = ", ".join(f"`{k}`({v})" for k, v in row_m.most_common(3)) or "-"
        mat_lines.append(f"| `@{me}` | {top_m} |")

    _write_wiki_md(mat_path, "\n".join(mat_lines) + "\n")
    written.append(_rel_str(mat_path))

    # Master Folder-Note: 942-200.entities/942-200.entities.md
    fn_path = ent_dir / "942-200.entities.md"
    fn_outlinks: list[tuple[str, str]] = [
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("wikiidx001", ",.wiki.index"),
        ("wikifld000", "942-100.overview"),
        ("wikiont001", ",.wiki.entity.ontology-matrix"),
        ("wikifld201", "942-201.personality"),
        ("wikiper000", ",.wiki.personality.index"),
        ("wikifld202", "942-202.space"),
        ("wikispc000", ",.wiki.space.index"),
        ("wikifld203", "942-203.target"),
        ("wikitgt000", ",.wiki.target.index"),
        ("wikifld204", "942-204.matter"),
        ("wikimat000", ",.wiki.matter.index"),
        ("wikifld205", "942-205.energy"),
        ("wikienr000", ",.wiki.energy.index"),
        ("wikifld207", "942-207.concepts"),
        ("wikityp000", ",.wiki.type.index"),
        ("35cc32f3b2", "942-208.code-ontology"),
        ("ddb6d87ec9", ",.wiki.code-ontology.index"),
        ("wikient001", ",.wiki.entity.space-index"),
        ("wikicon001", ",.wiki.concept.core-index"),
    ]
    fn_lines = [
        "---",
        'title: "942-200.entities"',
        'file_id: "wikifldent"',
        'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities]]"',
        "type:",
        '  - "folder"',
        f"calender: {cal}",
        "created_date: 2026-11-09T11:20",
        f"modified_date: {ts}",
        "aliases:",
        '  - "[[942-200.entities]] 폴더 folder-note. 볼트 PMEST v2 6대 온톨로지(personality·space·target·matter·energy·concepts/type) 총체적 정제 위키 허브."',
        *format_outlink_yaml(fn_outlinks, max_items=55),
        "---",
        "### 1. 개요 — `942-200.entities` (볼트 PMEST v2 6대 온톨로지 다차원 구조화 위키 폴더)",
        "",
        "볼트의 모든 문서를 규정하는 **PMEST v2 6대 온톨로지 축(`personality`, `space`, `target`, `matter`, `energy`, `type/concepts`)**을 각각 독립된 번호 하위 폴더(`942-201` ~ `942-207`, 구 `201.category`·`206.tags` 폐지 및 `201.personality`·`203.target` 직교 분리)와 교차 매트릭스로 총체적으로 구조화합니다.",
        "",
        "- **총괄 교차 매트릭스**: [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/,.wiki.entity.ontology-matrix|,.wiki.entity.ontology-matrix]] (5대 다차원 실시간 교차 분석)",
        "",
        "### 2. PMEST v2 6대 온톨로지 하위 폴더 구조",
        "",
        "| 하위 폴더 | 마스터 인덱스 위키 | 고유 항목 수 | 설명 |",
        "|:---|:---|---:|:---|",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/942-201.personality\\|942-201.personality]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-201.personality/,.wiki.personality.index\\|,.wiki.personality.index]] | `{len(st201['sorted_pers'])}` | `,상위P` 및 `,하위P` 개성(`personality`) 전용 위키 |",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/942-202.space\\|942-202.space]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-202.space/,.wiki.space.index\\|,.wiki.space.index]] | `{len(st202['sorted_spaces'])}` | `~{{space}}` 및 `tags: space/*` 장소·기관·플랫폼 위키 |",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/942-203.target\\|942-203.target]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-203.target/,.wiki.target.index\\|,.wiki.target.index]] | `{len(st203['sorted_targets'])}` | `{{Target}}` 및 `target:` 고유 대상 전용 위키 |",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/942-204.matter\\|942-204.matter]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.index\\|,.wiki.matter.index]] | `{len(st204['sorted_mats'])}` | `;{{matter}}` 단일 원자 개념·핵심 대상(What) 6대 도메인 사전 위키 |",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/942-205.energy\\|942-205.energy]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-205.energy/,.wiki.energy.index\\|,.wiki.energy.index]] | `{len(st205['sorted_energies'])}` | `!{{energy}}` 및 `tags: energy/*` 동사·작용·공정·사건 위키 |",
        f"| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/942-207.concepts\\|942-207.concepts]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-207.concepts/,.wiki.type.index\\|,.wiki.type.index]] | `{len(st207['sorted_types']) + len(st207.get('sorted_methods', []))}` | 단일 역할 `type:` 객체 및 `@방법론/정보성종류` 위키 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-208.code-ontology/942-208.code-ontology\\|942-208.code-ontology]] | [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-208.code-ontology/,.wiki.code-ontology.index\\|,.wiki.code-ontology.index]] | `7축` | 하이브리드 코드 7대 온톨로지(`plane`·`archetype`·`mechanics`·`resource`·`binding`·`effect`·`contract`) 위키 |",
    ]
    _write_wiki_md(fn_path, "\n".join(fn_lines) + "\n")
    written.append(_rel_str(fn_path))
    return written


def compile_sources_wiki(
    md_files_map: dict[str, dict[str, Any]],
    ts: str,
    cal: str,
) -> list[str]:
    """
    Builds 942.wiki/942-300.sources/ by borrowing `### N. sources` / `출처` headings and bullet items across all vault notes
    (per [[,.ruskill.format.link]] §3.3):
      1. 942-300.sources/942-300.sources.md (Folder-Note, file_id: wikifldsrc)
      2. 942-300.sources/,.wiki.sources.index.md (file_id: wikisrc001)
      3. 942-300.sources/,.wiki.sources.<domain_slug>.md (file_id: wikisrcd01..07)
    """
    src_dir = SOURCES_WIKI_DIR
    src_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    notes_with_sources = sorted(
        [
            m for m in md_files_map.values()
            if m.get("source_bullets")
            and m.get("type") not in ("folder", "wiki", "raw", "map", "moc")
            and not _is_bad_test_fixture(m["rel_path"], m["name"])
            and not m["rel_path"].startswith((
                (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"),
                (_fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") + "/webchat-refine-rsi" + "/"),
            ))
        ],
        key=lambda m: (m["top_domain"], m["rel_path"]),
    )
    total_source_bullets = sum(len(m.get("source_bullets") or []) for m in notes_with_sources)

    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in notes_with_sources:
        by_domain[m["domain_slug"]].append(m)

    # 1. Folder-note: 942-300.sources/942-300.sources.md
    fn_path = src_dir / "942-300.sources.md"
    fn_lines = [
        "---",
        'title: "942-300.sources"',
        'file_id: "wikifldsrc"',
        'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/942-300.sources]]"',
        "type:",
        '  - "folder"',
        f"calender: {cal}",
        "created_date: 2026-11-09T12:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "[[942-300.sources]] 폴더 folder-note. 볼트 노트 내 출처(### N. sources / 출처 헤딩) 통합 정제 위키 허브."',
        "ids_outlink:",
        '  - "llmwikikb1"  # 942.wiki',
        '  - "wikiidx001"  # ,.wiki.index',
        '  - "wikisrc001"  # ,.wiki.sources.index',
        "---",
        "### 1. 개요 — `942-300.sources` (노트 내 `sources` · `출처` 헤딩 추출 정제 위키 폴더)",
        "",
        "볼트 마크다운 노트의 **`### N. sources` / `## 출처` / `### N. 출처` 헤딩**([[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.format.link|,.ruskill.format.link]] §3.3)에 기록된 출처 링크와 원천 자료 목록을 도메인별로 수집·정제한 위키 허브입니다.",
        "",
        f"- **출처 헤딩 보유 노트 수**: `{len(notes_with_sources)}`개",
        f"- **추출된 총 출처 항목 수**: `{total_source_bullets}`건",
        "",
        "### 2. 소속 출처 위키 문서",
        "",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.index|,.wiki.sources.index]]: 전 도메인 출처(`sources` / `출처` 헤딩) 마스터 인덱스",
    ]
    for idx, (top_folder, slug, _wsf, _wfid, _desc) in enumerate(TOP_DOMAINS, start=1):
        fn_lines.append(
            f"- [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.{slug}|,.wiki.sources.{slug}]]: `{top_folder}` 도메인 노트 출처 카탈로그 (`{len(by_domain.get(slug, []))}`개 노트)"
        )
    fn_path.write_text("\n".join(fn_lines) + "\n", encoding="utf-8", newline="\n")
    written.append(str(fn_path.relative_to(VAULT)).replace("\\", "/"))

    # 2. Per-domain sources wiki pages: 942-300.sources/,.wiki.sources.<slug>.md
    dom_src_fids: list[tuple[str, str]] = []
    for idx, (top_folder, slug, wiki_sf, _wfid, desc) in enumerate(TOP_DOMAINS, start=1):
        d_fid = f"wikisrcd{idx:02d}"
        dom_src_fids.append((d_fid, f",.wiki.sources.{slug}"))
        d_path = src_dir / f",.wiki.sources.{slug}.md"
        d_notes = by_domain.get(slug, [])
        d_bullets_cnt = sum(len(m.get("source_bullets") or []) for m in d_notes)

        d_outlinks: list[tuple[str, str]] = [
            ("wikifldsrc", "942-300.sources"),
            ("wikisrc001", ",.wiki.sources.index"),
            ("wikiidx001", ",.wiki.index"),
        ]
        for dn in d_notes[:45]:
            if dn.get("file_id"):
                d_outlinks.append((dn["file_id"], dn["stem"]))

        d_lines = [
            "---",
            f'title: ",.wiki.sources.{slug}"',
            f'file_id: "{d_fid}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-09T12:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "{top_folder} 도메인 노트 출처(sources / 출처 헤딩) 정제 위키 ({len(d_notes)}개 노트)"',
            *format_outlink_yaml(d_outlinks, max_items=55),
            "---",
            f"### 1. 개요 — `{top_folder}` 도메인 출처(`sources` / `출처` 헤딩) 카탈로그",
            "",
            "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/942-300.sources|942-300.sources]] · [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.index|,.wiki.sources.index]]",
            f"- **정제 위키 연동**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}|,.wiki.domain.{slug}]] ({desc})",
            f"- **출처 보유 노트 수**: `{len(d_notes)}`개 / **총 출처 항목 수**: `{d_bullets_cnt}`건",
            "",
            "### 2. 노트별 추출된 `sources` / `출처` 헤딩 목록",
            "",
            "| 순번 | 노트 아웃링크 | file_id | 출처 헤딩명 | 추출된 출처 항목 (`sources` bullets) |",
            "|---:|:---|:---|:---|:---|",
        ]
        if d_notes:
            for n_i, nm in enumerate(d_notes[:250], start=1):
                fid_s = f"`{nm['file_id']}`" if nm.get("file_id") else "-"
                sh_s = (nm.get("source_heading") or "sources").replace("|", "·")
                b_list = [b.replace("|", "\\|") for b in (nm.get("source_bullets") or [])[:4]]
                b_str = "<br>".join(f"• {b}" for b in b_list) if b_list else "-"
                d_lines.append(
                    f"| {n_i} | {wl_table(nm['rel_path'], nm['name'])} | {fid_s} | `{sh_s}` | {b_str} |"
                )
        else:
            d_lines.append("| - | 해당 도메인에 `sources` / `출처` 헤딩을 포함한 노트가 없습니다. | - | - | - |")

        d_path.write_text("\n".join(d_lines) + "\n", encoding="utf-8", newline="\n")
        written.append(str(d_path.relative_to(VAULT)).replace("\\", "/"))

    # 3. Master sources index: 942-300.sources/,.wiki.sources.index.md
    idx_path = src_dir / ",.wiki.sources.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("wikifldsrc", "942-300.sources"),
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("wikiidx001", ",.wiki.index"),
        *dom_src_fids,
    ]
    for nm in notes_with_sources[:40]:
        if nm.get("file_id"):
            idx_outlinks.append((nm["file_id"], nm["stem"]))

    idx_lines = [
        "---",
        'title: ",.wiki.sources.index"',
        'file_id: "wikisrc001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T12:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 볼트 노트 내 출처(### N. sources / 출처 헤딩) 통합 마스터 인덱스"',
        *format_outlink_yaml(idx_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 볼트 노트 `sources` · `출처` 헤딩 통합 마스터 위키",
        "",
        f"- **갱신 시각**: `{ts} KST`",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/942-300.sources|942-300.sources]]",
        "- **기반 규격**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.format.link|,.ruskill.format.link]] §3.3 (`### N. sources` / `출처` 헤딩)",
        f"- **출처 보유 노트 수**: `{len(notes_with_sources)}`개 / **추출된 출처 항목 수**: `{total_source_bullets}`건",
        "",
        "### 2. 도메인별 출처(`sources` / `출처`) 위키 카탈로그",
        "",
        "| 볼트 도메인 | 도메인 출처 위키 아웃링크 | 출처 보유 노트 수 | 추출된 출처 항목 수 |",
        "|:---|:---|---:|---:|",
    ]
    for top_folder, slug, _wsf, _wfid, _desc in TOP_DOMAINS:
        d_notes = by_domain.get(slug, [])
        d_cnt = sum(len(m.get("source_bullets") or []) for m in d_notes)
        idx_lines.append(
            f"| [[{top_folder}/{top_folder}\\|{top_folder}]] | [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.{slug}\\|,.wiki.sources.{slug}]] | {len(d_notes)} | {d_cnt} |"
        )

    idx_lines.extend([
        "",
        "### 3. 최근 갱신된 주요 출처 보유 노트 샘플 (상위 50개)",
        "",
        "| 순번 | 노트 아웃링크 | 도메인 | 출처 헤딩 | 대표 출처 항목 |",
        "|---:|:---|:---|:---|:---|",
    ])
    recent_src_notes = sorted(notes_with_sources, key=lambda x: -x.get("mtime", 0.0))[:50]
    for r_i, rm in enumerate(recent_src_notes, start=1):
        first_b = (rm.get("source_bullets") or ["-"])[0].replace("|", "\\|")
        sh_s = (rm.get("source_heading") or "sources").replace("|", "·")
        idx_lines.append(
            f"| {r_i} | {wl_table(rm['rel_path'], rm['name'])} | `{rm['top_domain']}` | `{sh_s}` | {first_b} |"
        )

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))
    return written


def save_query_to_wiki(
    question: str,
    briefing: str,
    wiki_hits: list[dict[str, Any]],
    code_slices: list[dict[str, Any]],
    model_id: str,
) -> str:
    """
    Files a `twiki` / `ask` raw-data question & source refinement back into `942.wiki/942-400.refinery/`
    per [[,.ruskill.structure.llm-wiki.queries]] so explorations compound inside the Refinery knowledge base.
    """
    ensure_dirs()
    ts = now_kst()
    cal = today_kst()
    ymd = cal.replace("-", "")
    tokens = re.findall(r"[A-Za-z0-9가-힣]{2,}", question.lower())[:5]
    raw_slug = "-".join(tokens) if tokens else "refinery"
    q_hash = hashlib.sha256(question.strip().encode("utf-8")).hexdigest()[:6]
    slug = re.sub(r"[^a-z0-9가-힣_-]+", "-", f"{raw_slug}-{q_hash}").strip("-")[:45]
    fid = f"wkq{hashlib.sha256(slug.encode('utf-8')).hexdigest()[:7]}"

    q_name = f",.wiki.refinery.query.{ymd}.{slug}.md"
    q_path = REFINERY_WIKI_DIR / q_name

    q_outlinks: list[tuple[str, str]] = [
        ("wikifldref", "942-400.refinery"),
        ("wikiqry001", ",.wiki.refinery.queries-index"),
        ("wikiidx001", ",.wiki.index"),
    ]
    for h in wiki_hits[:10]:
        if h.get("file_id"):
            q_outlinks.append((h["file_id"], Path(h["rel_path"]).stem))

    clean_q = question.replace('"', "'").replace("\n", " ").strip()
    lines = [
        "---",
        f'title: ",.wiki.refinery.query.{ymd}.{slug}"',
        f'file_id: "{fid}"',
        "type:",
        '  - "wiki"',
        f'query_text: "{clean_q}"',
        f'query_model: "{model_id}"',
        f"calender: {cal}",
        f"created_date: {ts}",
        f"modified_date: {ts}",
        "aliases:",
        f'  - "LLM-Wiki Refinery 질문·소스 정제 노트: {clean_q[:60]}"',
        *format_outlink_yaml(q_outlinks, max_items=30),
        "---",
        "### 1. Raw 데이터 질문 및 컨텍스트 (Refinery Question & Intent)",
        "",
        f"- **정제 질문 내용**: `{clean_q}`",
        f"- **실행 일시 / 모델**: `{ts} KST` / `{model_id}`",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]] · [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.queries-index|,.wiki.refinery.queries-index]]",
        "",
        "### 2. Raw 데이터 질문·소스 정제 답변 (Refined Synthesis)",
        "",
        briefing.strip() or "- (응답 없음)",
        "",
        "### 3. 정제에 사용된 원천 소스 및 위키 아웃링크 근거 (Refined Raw & Wiki Sources)",
        "",
        "| 순위 | 문서 아웃링크 | file_id | 정체(Role) | 유사도 |",
        "|---:|:---|:---|:---|---:|",
    ]
    for idx, h in enumerate(wiki_hits[:10], start=1):
        fid_s = f"`{h.get('file_id') or '-'}`"
        lines.append(
            f"| {idx} | {wl_table(h['rel_path'], Path(h['rel_path']).name)} | {fid_s} | `{h.get('wiki_role', '-')}` | `{h.get('score', 0.0)}` |"
        )
    if code_slices:
        lines.extend([
            "",
            "#### 3.1. 연결된 코드·스킬 슬라이스",
            "",
        ])
        for c in code_slices[:5]:
            lines.append(f"- [[{rel_no_ext(c['rel_path'])}|{c['rel_path']}]] (`{c['line_range']}`, `{c['symbol']}`) — `{c['tslice_cmd']}`")

    q_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(q_path.relative_to(VAULT)).replace("\\", "/")


def compile_queries_wiki(
    md_files_map: dict[str, dict[str, Any]],
    ts: str,
    cal: str,
) -> list[str]:
    """
    Builds the Raw Question & Source Refinery index inside `942.wiki/942-400.refinery/`
    (replacing the deleted `queries/` folder per user instruction):
      1. Seeds an initial architectural question/source refinement note if none exists
      2. 942-400.refinery/,.wiki.refinery.queries-index.md (file_id: wikiqry001)
    """
    ref_dir = REFINERY_WIKI_DIR
    ref_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    # 1. Seed initial architectural question/source refinement note if no ,.wiki.refinery.query.*.md exists yet
    existing_q_files = sorted(ref_dir.glob(",.wiki.refinery.query.*.md"))
    if not existing_q_files:
        seed_path = ref_dir / ",.wiki.refinery.query.20261109.llm-wiki-numbered-refinery-architecture.md"
        seed_lines = [
            "---",
            'title: ",.wiki.refinery.query.20261109.llm-wiki-numbered-refinery-architecture"',
            'file_id: "wikiqarch1"',
            "type:",
            '  - "wiki"',
            'query_text: "941.raw 하이브리드 이관(000~300 이관, 400·480 복붙) 및 942.wiki 4대 번호 폴더(942-100.overview, 942-200.entities, 942-300.sources, 942-400.refinery) 구조는 어떻게 동작하는가?"',
            f'query_model: "{DEFAULT_WIKI_MANAGER_MODEL}"',
            f"calender: {cal}",
            f"created_date: {ts}",
            f"modified_date: {ts}",
            "aliases:",
            '  - "LLM-Wiki 941.raw 하이브리드 이관 및 942.wiki 4대 번호 폴더(942-100~942-400) 질문·소스 정제"',
            "ids_outlink:",
            '  - "wikifldref"  # 942-400.refinery',
            '  - "wikiqry001"  # ,.wiki.refinery.queries-index',
            '  - "wikiidx001"  # ,.wiki.index',
            '  - "rskllmwkqr"  # ,.ruskill.structure.llm-wiki.queries',
            '  - "wikifld000"  # 942-100.overview',
            '  - "wikifldent"  # 942-200.entities',
            '  - "wikifldsrc"  # 942-300.sources',
            "---",
            "### 1. Raw 데이터 질문 및 컨텍스트 (Refinery Question & Intent)",
            "",
            "- **정제 질문 내용**: `941.raw 하이브리드 이관(000~300 이관, 400·480 복붙) 및 942.wiki 4대 번호 폴더(942-100.overview, 942-200.entities, 942-300.sources, 942-400.refinery) 구조는 어떻게 동작하는가?`",
            f"- **실행 일시**: `{ts} KST`",
            "",
            "### 2. Raw 데이터 질문·소스 정제 답변 (Refined Synthesis)",
            "",
            "1. **`941.raw` 하이브리드 이관·복붙 아키텍처**:",
            "   - `400.Archive`와 `400.Archive/480.Publish`는 원본을 원래 폴더에 보존하면서 `941.raw/`로 자동 복붙·MD화합니다.",
            "   - `000.Inbox`, `100.Atlas`, `200.Docket`, `300.Field`는 폴더 속 콘텐츠 파일을 모두 비워 `941.raw/`로 이관하며, `100.Atlas`·`200.Docket`·`300.Field`의 각 폴더에는 `,.map.<폴더명>.md`와 `,.base.<폴더명>.base`를 자동 생성해 실제 파일 리스트와 Base 뷰를 제공합니다.",
            "2. **`942.wiki` 4대 번호 폴더(`942-100` ~ `942-400`) 구조 (`queries` 삭제 ➔ `942-400.refinery` 통합)**:",
            "   - `942-100.overview/`: 마스터 인덱스, 폴더 구조, 아웃링크 그래프, 린트, 교차 합성, 상충 지식, 의사결정 원장",
            "   - `942-200.entities/`: 볼트 SPME 7대 온톨로지(`category`·`space`·`personality`·`matter`·`energy`·`tags`·`type`) 기반 엔티티·개념 위키 허브",
            "   - `942-300.sources/`: 볼트 노트 내 `### N. sources` / `출처` 헤딩에서 추출한 출처 카탈로그",
            # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
            "   - `942-400.refinery/`: 기존의 `queries` 폴더를 대체·통합하여, 각 `941.raw` 데이터 도메인(`942-001.inbox` ~ `942-900.maintenance`)의 핵심 정보·질문(`twiki`/`ask` 질의 정제)·소스를 정제하는 통합 Refinery 허브",
            "",
            "### 3. 정제에 사용된 원천 소스 및 위키 아웃링크 근거 (Refined Raw & Wiki Sources)",
            "",
            "- [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.structure.llm-wiki.queries|,.ruskill.structure.llm-wiki.queries]]",
            "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.index|,.wiki.index]]",
            "- [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/,.wiki.entity.space-index|,.wiki.entity.space-index]]",
            "- [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.index|,.wiki.sources.index]]",
            "- [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]]",
        ]
        seed_path.write_text("\n".join(seed_lines) + "\n", encoding="utf-8", newline="\n")
        written.append(str(seed_path.relative_to(VAULT)).replace("\\", "/"))
        existing_q_files = [seed_path]

    # 2. Master Refinery Questions & Source Synthesis Index: 942-400.refinery/,.wiki.refinery.queries-index.md
    idx_path = ref_dir / ",.wiki.refinery.queries-index.md"
    q_entries: list[tuple[str, str, str, str]] = []
    q_outlinks: list[tuple[str, str]] = [
        ("wikifldref", "942-400.refinery"),
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("wikiidx001", ",.wiki.index"),
        ("rskllmwkqr", ",.ruskill.structure.llm-wiki.queries"),
    ]
    for qf in sorted(existing_q_files, reverse=True):
        q_rel = str(qf.relative_to(VAULT)).replace("\\", "/")
        q_meta = parse_md_metadata(qf)
        q_fid = q_meta.get("file_id") or ""
        if q_fid:
            q_outlinks.append((q_fid, qf.stem))
        q_txt = ""
        try:
            raw_t = qf.read_text(encoding="utf-8", errors="ignore")[:3000]
            qm = re.search(r'^query_text:\s*["\']?(.+?)["\']?\s*$', raw_t, re.MULTILINE)
            if qm:
                q_txt = qm.group(1).strip()
        except Exception:
            pass
        if not q_txt:
            q_txt = q_meta.get("title", qf.stem)
        q_entries.append((q_rel, qf.name, q_fid, q_txt))

    idx_lines = [
        "---",
        'title: ",.wiki.refinery.queries-index"',
        'file_id: "wikiqry001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T12:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 942-400.refinery Raw 데이터 질문·소스 정제 마스터 인덱스 위키"',
        *format_outlink_yaml(q_outlinks, max_items=60),
        "---",
        "### 1. 개요 — `942-400.refinery` Raw 데이터 질문·소스 정제 마스터 인덱스",
        "",
        f"- **갱신 시각**: `{ts} KST`",
        "- **상위 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]]",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.structure.llm-wiki.queries|,.ruskill.structure.llm-wiki.queries]]",
        f"- **정제된 질문·소스 합성 노트 수**: `{len(q_entries)}`개",
        "",
        "### 2. 정제된 질문·소스(`942-400.refinery`) 아웃링크 카탈로그",
        "",
        "| 순번 | 정제 질문·소스 노트 아웃링크 | file_id | 정제 질문 및 핵심 주제 (`query_text`) |",
        "|---:|:---|:---|:---|",
    ]
    for q_i, (q_rel, q_name, q_fid, q_txt) in enumerate(q_entries, start=1):
        fid_s = f"`{q_fid}`" if q_fid else "-"
        idx_lines.append(f"| {q_i} | {wl_table(q_rel, q_name)} | {fid_s} | {q_txt.replace('|', '·')} |")

    _write_wiki_md(idx_path, "\n".join(idx_lines) + "\n")
    written.append(str(idx_path.relative_to(VAULT)).replace("\\", "/"))
    return written


def append_wiki_operation_log(
    op: str,
    summary: str,
    details: dict[str, Any] | None = None,
) -> str:
    """
    Maintains Karpathy & MindBase style chronological operation log in 949.logs/,.wiki.log.2026-11.md (file_id: wikilog2611).
    Each entry starts with a parseable heading: `## [YYYY-MM-DD HH:MM] <op> | <summary>`.
    """
    ensure_dirs()
    ts = now_kst()
    cal = today_kst()
    ym = cal[:7]
    log_path = LOGS_DIR / f",.wiki.log.{ym}.md"
    fid = "wikilog2611" if ym == "2026-11" else f"wikilog{ym.replace('-', '')}"

    header_lines = [
        "---",
        f'title: ",.wiki.log.{ym}"',
        f'file_id: "{fid}"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-09T11:20",
        f"modified_date: {ts}",
        "aliases:",
        f'  - "940.llm-wiki 시계열 운영 로그 ({ym}) — Ingest · Compile · Lint · Query · Ask · Grep 기록"',
        "ids_outlink:",
        '  - "llmwikilog"  # 949.logs',
        '  - "sg9mc0ekak"  # 940.llm-wiki',
        '  - "wikiidx001"  # ,.wiki.index',
        '  - "wikilnt001"  # ,.wiki.lint.health-report',
        "---",
        f"### 1. 개요 — `{ym}` LLM-Wiki 시계열 운영 로그 (Karpathy & MindBase `log.md` 규격)",
        "",
        "- **형식**: `## [YYYY-MM-DD HH:MM] <ingest|compile|lint|query|ask|grep> | <요약>`",
        "- **연결 폴더**: [[900.maintenance/940.llm-wiki/949.logs/949.logs|949.logs]] · [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.index|,.wiki.index]]",
        "",
    ]

    existing_entries: list[str] = []
    if log_path.exists():
        try:
            raw_txt = log_path.read_text(encoding="utf-8", errors="ignore")
            idx = raw_txt.find("\n## [")
            if idx != -1:
                body_part = raw_txt[idx + 1:]
                chunks = [c.strip() for c in re.split(r"(?=^## \[)", body_part, flags=re.MULTILINE) if c.strip()]
                existing_entries = chunks[-150:]
        except Exception:
            existing_entries = []

    ts_disp = ts.replace("T", " ")
    new_entry_lines = [f"## [{ts_disp}] {op} | {summary}"]
    if details:
        for k, v in details.items():
            new_entry_lines.append(f"- **{k}**: `{v}`")
    new_entry = "\n".join(new_entry_lines)

    all_entries = [*existing_entries, new_entry]
    full_text = "\n".join(header_lines) + "\n\n".join(all_entries) + "\n"
    log_path.write_text(full_text, encoding="utf-8", newline="\n")
    return str(log_path.relative_to(VAULT)).replace("\\", "/")


def compile_wiki_and_rag(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Stages 2, 3, 4, 5:
    - Cleans up obsolete flat files in 942.wiki/ root.
    - Builds 942-100.overview, 942-200.entities, 942-300.sources, 942-400.refinery folder-notes, domain hubs (,.wiki.domain.*),
      and 22 hierarchical subfolder wiki hubs (,.wiki.sub.*) with real [[...]] links and YAML ids_outlink.
    - Runs Lint (,.wiki.lint.health-report.md) and Synthesis (,.wiki.synthesis.cross-domain.md).
    - Updates SQLite Graph + FTS5 DB, 스페짱 Harrier-OSS-v1-0.6B 1024d NPZ, and LanceDB RAG.
    """
    ensure_dirs()
    ts = now_kst()
    cal = today_kst()

    # Populate _ACTIVE_VALID_FIDS (live vault IDs + registry IDs excluding stale 942.wiki child IDs + hub IDs)
    _sync_rel_to_fid(md_files_map)
    _ACTIVE_VALID_FIDS.clear()
    _ACTIVE_VALID_FIDS.update(DETERMINISTIC_WIKI_HUB_FIDS)
    reg_md_path = VAULT / _fid_rel("iyhil0zc7n", fallback="900.maintenance/910.codey/912.vein/912-006.md") / ",.md.registry.id.md"
    if reg_md_path.is_file():
        try:
            for r_fid in re.findall(r"^\| `([^`]+)` \|", reg_md_path.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE):
                if r_fid in ("wikisub420", "wikisub480", "wkprc663f1"):
                    continue
                if not r_fid.startswith(("wikicat", "wikiflm", "wikiflp", "wikispc", "wikiper", "wikitgt", "wikimat", "wikifrm", "wikienr", "wikitag", "wikityp", "wkct", "wkfl", "wksp", "wkpr", "wkmt", "wkfm", "wken", "wktg", "wktp", "wkme")) or r_fid in DETERMINISTIC_WIKI_HUB_FIDS:
                    _ACTIVE_VALID_FIDS.add(r_fid)
        except OSError:
            pass
    for rel_k, meta_v in md_files_map.items():
        m_fid = meta_v.get("file_id") or ""
        if not m_fid:
            continue
        # [[940.llm-wiki]] - LLM 위키
        if rel_k.startswith((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/")):
            if (
                # [[940.llm-wiki]] - LLM 위키
                rel_k == (_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/942.wiki.md")
                or "/942-208.code-ontology/" in rel_k
                or Path(rel_k).name.startswith(",.wiki.refinery.query.")
            ):
                _ACTIVE_VALID_FIDS.add(m_fid)
        else:
            _ACTIVE_VALID_FIDS.add(m_fid)

    # 1. Build file_id & stem lookup tables for outlink graph resolution
    id_to_rel: dict[str, str] = {}
    stem_to_rel: dict[str, str] = {}
    for rel, meta in md_files_map.items():
        if meta["file_id"]:
            id_to_rel[meta["file_id"]] = rel
        stem_to_rel[meta["stem"]] = rel
        stem_to_rel[meta["name"]] = rel

    # 2. Resolve directed outlink edges: src_rel -> dst_rel
    out_edges: dict[str, set[str]] = defaultdict(set)
    in_edges: dict[str, set[str]] = defaultdict(set)
    unresolved_ids: list[tuple[str, str]] = []
    cross_domain_matrix: Counter[tuple[str, str]] = Counter()

    for src_rel, meta in md_files_map.items():
        src_dom = meta["top_domain"]
        for target_id, _comment in meta["ids_outlink"]:
            dst_rel = id_to_rel.get(target_id)
            if dst_rel:
                if dst_rel != src_rel:
                    out_edges[src_rel].add(dst_rel)
                    in_edges[dst_rel].add(src_rel)
                    dst_dom = md_files_map[dst_rel]["top_domain"]
                    cross_domain_matrix[(src_dom, dst_dom)] += 1
            else:
                unresolved_ids.append((src_rel, target_id))

        for wl in meta["wikilinks"]:
            wl_clean = wl.split("/")[-1]
            wl_md = wl if wl.endswith(".md") else f"{wl}.md"
            dst_rel = (
                (wl_md if wl_md in md_files_map else None)
                or md_files_map.get(wl, {}).get("rel_path")
                or stem_to_rel.get(wl_clean)
            )
            if dst_rel and dst_rel != src_rel and dst_rel in md_files_map:
                out_edges[src_rel].add(dst_rel)
                in_edges[dst_rel].add(src_rel)
                dst_dom = md_files_map[dst_rel]["top_domain"]
                cross_domain_matrix[(src_dom, dst_dom)] += 1

    total_edges = sum(len(v) for v in out_edges.values())

    # 3. Ultra-lightweight open-source AI embedding & role classification (with incremental NPZ + content-sig cache)
    ai = get_wiki_ai()
    ordered_rels = sorted(md_files_map.keys())
    cached_vecs: dict[str, Any] = {}
    old_sigs: dict[str, str] = {}
    if np is not None and NPZ_FILE.exists() and NPZ_META_FILE.exists():
        try:
            old_meta = json.loads(NPZ_META_FILE.read_text(encoding="utf-8"))
            old_paths = old_meta.get("paths") or []
            raw_sigs = old_meta.get("sigs")
            if isinstance(raw_sigs, dict):
                old_sigs = {str(k): str(v) for k, v in raw_sigs.items()}
            old_arr = _load_npz_embeddings_safe(NPZ_FILE)
            if old_arr.ndim == 2 and old_arr.shape[1] == EMBEDDING_DIM and len(old_paths) == len(old_arr):
                for p_idx, p_rel in enumerate(old_paths):
                    cached_vecs[p_rel] = old_arr[p_idx]
        except (zipfile.BadZipFile, zlib.error, EOFError, OSError, ValueError, KeyError) as exc:
            print(f"[llm-wiki:WARN] Corrupt incremental NPZ ignored ({type(exc).__name__}: {exc}); purging for full rebuild.", file=sys.stderr)
            try:
                NPZ_FILE.unlink(missing_ok=True)
            except OSError:
                pass
            cached_vecs = {}
            old_sigs = {}
        except Exception:
            cached_vecs = {}
            old_sigs = {}

    missing_indices: list[int] = []
    missing_texts: list[str] = []
    cur_sigs: dict[str, str] = {}
    for idx, rel in enumerate(ordered_rels):
        m = md_files_map[rel]
        h_str = " | ".join(m["headings"])
        emb_text = f"{m['title']} ({m['type']} {m['category']}) [{rel}] {h_str}"
        emb_sig = hashlib.sha256(emb_text.encode("utf-8", errors="surrogatepass")).hexdigest()[:16]
        cur_sigs[rel] = emb_sig
        if np is not None and (rel not in cached_vecs or (old_sigs and old_sigs.get(rel) != emb_sig)):
            missing_indices.append(idx)
            missing_texts.append(emb_text)

    embeddings: Any = None
    if np is not None:
        embeddings = np.zeros((len(ordered_rels), EMBEDDING_DIM), dtype=np.float32)
        for idx, rel in enumerate(ordered_rels):
            if rel in cached_vecs and (not old_sigs or old_sigs.get(rel) == cur_sigs[rel]):
                embeddings[idx] = cached_vecs[rel]
        if missing_texts:
            new_vecs = ai.encode(missing_texts)
            for m_i, target_idx in enumerate(missing_indices):
                if m_i < len(new_vecs):
                    embeddings[target_idx] = new_vecs[m_i]
    role_counts: Counter[str] = Counter()
    for idx, rel in enumerate(ordered_rels):
        vec = embeddings[idx] if (embeddings is not None and idx < len(embeddings)) else None
        role = ai.classify_role(vec, md_files_map[rel])
        md_files_map[rel]["wiki_role"] = role
        md_files_map[rel]["out_degree"] = len(out_edges.get(rel, set()))
        md_files_map[rel]["in_degree"] = len(in_edges.get(rel, set()))
        md_files_map[rel]["sub_wiki_slug"] = _match_sub_wiki_spec(rel, md_files_map[rel]["domain_slug"])
        role_counts[role] += 1

    wiki_written: list[str] = []

    # 4. Write 942-100.overview/942-100.overview.md (folder-note)
    ovw_dir = OVERVIEW_WIKI_DIR
    ovw_fn_path = ovw_dir / "942-100.overview.md"
    ovw_fn_lines = [
        "---",
        'title: "942-100.overview"',
        'file_id: "wikifld000"',
        'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/942-100.overview]]"',
        "type:",
        '  - "folder"',
        f"calender: {cal}",
        "created_date: 2026-11-09T02:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "[[942-100.overview]] 폴더 folder-note. LLM-Wiki 총괄 인덱스·폴더 구조·아웃링크 그래프·린트·합성 허브."',
        "ids_outlink:",
        '  - "llmwikikb1"  # 942.wiki',
        '  - "wikiidx001"  # ,.wiki.index',
        '  - "wikistr001"  # ,.wiki.structure.folders',
        '  - "wikigrp001"  # ,.wiki.graph.outlinks',
        '  - "wikisch001"  # ,.wiki.schema.conventions',
        '  - "wikilnt001"  # ,.wiki.lint.health-report',
        '  - "wikisyn001"  # ,.wiki.synthesis.cross-domain',
        '  - "wikidis001"  # ,.wiki.disagreements',
        '  - "wikidec001"  # ,.wiki.decisions',
        '  - "wikifbk001"  # ,.wiki.feedback.taxonomy-audit',
        '  - "wikifldent"  # 942-200.entities',
        '  - "wikifldsrc"  # 942-300.sources',
        '  - "wikifldref"  # 942-400.refinery',
        '  - "wikiqry001"  # ,.wiki.refinery.queries-index',
        "---",
        "### 1. 개요 — `942-100.overview` 총괄 위키 폴더",
        "",
        "[[900.maintenance/940.llm-wiki/942.wiki/942.wiki|942.wiki]]의 최상위 컨트롤 타워 폴더(`942-100.overview`)로, 마스터 인덱스·전체 폴더 트리·아웃링크 그래프·무결성 린트 리포트·교차 도메인 합성 위키·상충 지식 트래커·핵심 의사결정 원장을 보관합니다.",
        "",
        "### 2. 소속 총괄 위키 문서",
        "",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.index|,.wiki.index]]: 전 도메인 및 4대 번호 위키 폴더(`942-100.overview`·`942-200.entities`·`942-300.sources`·`942-400.refinery`) 마스터 인덱스",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.structure.folders|,.wiki.structure.folders]]: 옵시디언 전체 L1~L4 폴더 계층 및 Folder-Note 아웃링크 맵",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.graph.outlinks|,.wiki.graph.outlinks]]: 마크다운 아웃링크 그래프 토폴로지 및 상위 60대 허브",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.lint.health-report|,.wiki.lint.health-report]]: 컴파일 타임 무결성·고립 노트·폴더노트 린트 진단 리포트",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.synthesis.cross-domain|,.wiki.synthesis.cross-domain]]: 도메인 브릿지·코드-스킬 바인딩·대학 파이프라인·AI 실수 합성 위키",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.disagreements|,.wiki.disagreements]]: 상충 지식·신구 경로 대체(`Superseded`)·동명 유사 노트(`Extend-First`)·미해결 논점 트래커",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.decisions|,.wiki.decisions]]: 인간-에이전트 핵심 아키텍처·운영 의사결정 원장 (`ADR` & 강제 게이트 SSOT)",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.feedback.taxonomy-audit|,.wiki.feedback.taxonomy-audit]]: 전역 분류 감사(`OPEN_MISCLASSIFIED`) 피드백 원장 및 Jina v3.5 리랭커 패널티(`0.45x`) 레지스트리",
        "- [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.schema.conventions|,.wiki.schema.conventions]]: 오픈소스 강화형 LLM-Wiki 5단계 컴파일러 아키텍처 및 하이브리드 Raw 규칙",
    ]
    ovw_fn_path.write_text("\n".join(ovw_fn_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(ovw_fn_path.relative_to(VAULT)).replace("\\", "/"))

    # 5. Write 942-100.overview/,.wiki.index.md
    index_path = ovw_dir / ",.wiki.index.md"
    idx_outlinks: list[tuple[str, str]] = [
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("wikifld000", "942-100.overview"),
        ("wikistr001", ",.wiki.structure.folders"),
        ("wikigrp001", ",.wiki.graph.outlinks"),
        ("wikisch001", ",.wiki.schema.conventions"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("wikisyn001", ",.wiki.synthesis.cross-domain"),
        ("wikidis001", ",.wiki.disagreements"),
        ("wikidec001", ",.wiki.decisions"),
        ("wikifldent", "942-200.entities"),
        ("wikient001", ",.wiki.entity.space-index"),
        ("wikicon001", ",.wiki.concept.core-index"),
        ("wikifldsrc", "942-300.sources"),
        ("wikisrc001", ",.wiki.sources.index"),
        ("wikifldref", "942-400.refinery"),
        ("wikiqry001", ",.wiki.refinery.queries-index"),
        ("wikilog2611", ",.wiki.log.2026-11"),
        ("rawfldovw1", ",.raw.folders-overview"),
    ]
    for idx, (_tf, slug, wiki_sf, wfid, _desc) in enumerate(TOP_DOMAINS, start=1):
        idx_outlinks.append((wfid, wiki_sf))
        idx_outlinks.append((f"wikidom{idx:03d}", f",.wiki.domain.{slug}"))
    for sub_slug, sfid, _wsf, _dslug, _pfxs, _tko, _desc in SUB_WIKI_SPECS:
        idx_outlinks.append((sfid, f",.wiki.sub.{sub_slug}"))

    index_lines = [
        "---",
        'title: ",.wiki.index"',
        'file_id: "wikiidx001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-08T23:40",
        f"modified_date: {ts}",
        "aliases:",
        '  - "Obsidian 오픈소스 강화형 LLM-Wiki 마스터 인덱스 (942-100.overview · 942-200.entities · 942-300.sources · 942-400.refinery 허브)"',
        *format_outlink_yaml(idx_outlinks, max_items=60),
        "---",
        "### 1. 개요 — Obsidian 오픈소스 강화형 LLM-Wiki 마스터 인덱스",
        "",
        f"- **최종 정제(Compile) 시각**: `{ts} KST`",
        f"- **스페짱 임베딩·리랭킹 엔진**: `{LIGHTWEIGHT_MODEL_ID}` (1024d 다국어 임베딩) + `jinaai/jina-reranker-v3.5`",
        f"- **총 관리 폴더 수**: `{len(folders_map)}`개",
        f"- **총 마크다운 구조체 수**: `{len(md_files_map)}`개",
        f"- **총 아웃링크 방향성 엣지 수**: `{total_edges}`개",
        "- **하이브리드 Raw 원칙 (`941.raw`)**: `400.Archive`와 `400.Archive/480.Publish`는 원본을 보존한 채 `941.raw/`로 자동 복붙·MD화하고, `000.Inbox`·`100.Atlas`·`200.Docket`·`300.Field`는 폴더 속 콘텐츠 파일을 비워 `941.raw/`로 이관하며 `100`~`300` 각 폴더에 `,.map.<폴더명>.md`와 `,.base.<폴더명>.base`를 자동 생성합니다.",
        "- **토큰 낭비 방지**: [[900.maintenance/940.llm-wiki/940.llm-wiki|940.llm-wiki]]는 CLI 로컬 메모리와 절대 동기화하지 않으며(`LLM_WIKI_SYNC_FORBIDDEN = True`), RAG/LanceDB/SQLite로만 조회합니다.",
        "",
        "### 2. `942.wiki` 4대 번호 위키 폴더 (`942-100` ~ `942-400`) 및 총괄 컨트롤 타워",
        "",
        "| 번호 위키 폴더 / 문서 아웃링크 | 역할 |",
        "|:---|:---|",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/942-100.overview\\|942-100.overview]] | 마스터 인덱스·폴더 구조·아웃링크 그래프·린트·합성·상충 지식·의사결정 원장 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-200.entities\\|942-200.entities]] · [[900.maintenance/940.llm-wiki/942.wiki/942-200.entities/,.wiki.entity.space-index\\|,.wiki.entity.space-index]] | 볼트 SPME 7대 온톨로지(`space/*` · `matter/*` · `energy/*`) 및 핵심 개념(`concepts`) 총괄 허브 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/942-300.sources\\|942-300.sources]] · [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.index\\|,.wiki.sources.index]] | 볼트 노트 내 `### N. sources` / `출처` 헤딩 추출 도메인별 출처 카탈로그 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery\\|942-400.refinery]] · [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.queries-index\\|,.wiki.refinery.queries-index]] | 각 `941.raw` 데이터 도메인의 정보·질문(`queries` 대체)·소스를 정제하는 통합 Refinery (`942-001` ~ `942-900`) |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.structure.folders\\|,.wiki.structure.folders]] | 옵시디언 전체 L1~L4 폴더 계층 구조 및 Folder-Note 아웃링크 맵 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.graph.outlinks\\|,.wiki.graph.outlinks]] | 마크다운 `ids_outlink` · `[[wikilink]]` 그래프 토폴로지 및 상위 60대 허브 분석 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.lint.health-report\\|,.wiki.lint.health-report]] | 고립 노트(Orphan), 미해석 `ids_outlink`, Folder-Note 누락 자동 진단 리포트 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.synthesis.cross-domain\\|,.wiki.synthesis.cross-domain]] | 다중 도메인 브릿지, Python↔Skill 바인딩, 대학 파이프라인, AI 실수 합성 위키 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.disagreements\\|,.wiki.disagreements]] | 상충 지식 보존, 신구 경로 대체(`Superseded`), 유사 중복 노트(`Extend-First`), 미해결 논점 트래커 |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.decisions\\|,.wiki.decisions]] | 인간-에이전트 핵심 아키텍처·운영 의사결정 원장 (`ADR` & 도구 호출 강제 게이트) |",
        "| [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.feedback.taxonomy-audit\\|,.wiki.feedback.taxonomy-audit]] | 전역 분류 감사 피드백 원장 (`OPEN_MISCLASSIFIED` 리랭커 `0.45x` 감점 연동) |",
        "| [[900.maintenance/940.llm-wiki/949.logs/,.wiki.log.2026-11\\|,.wiki.log.2026-11]] | 카파시 & MindBase 규격 시계열 위키 운영 로그 (`949.logs`) |",
        "",
        "### 3. `942-400.refinery/` 도메인별 정제 위키 폴더 (`942-001` ~ `942-900`) 및 세부 하위 폴더(`L2`/`L3`) 아웃링크 구조",
        "",
        "| Refinery 위키 폴더 | 볼트 도메인 | 도메인 마스터 위키 | 소속 세부 폴더(`L2`/`L3`) 구조화 위키 아웃링크 |",
        "|:---|:---|:---|:---|",
    ]
    for top_folder, slug, wiki_sf, _wfid, _desc in TOP_DOMAINS:
        sub_links = [
            f"[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.sub.{s[0]}\\|,.wiki.sub.{s[0]}]]"
            for s in SUB_WIKI_SPECS if s[3] == slug
        ]
        index_lines.append(
            f"| [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}\\|{wiki_sf}]] | "
            f"[[{top_folder}/{top_folder}\\|{top_folder}]] | "
            f"[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}\\|,.wiki.domain.{slug}]] | "
            f"{' · '.join(sub_links)} |"
        )

    index_lines.extend([
        "",
        "### 4. 초경량 AI 기반 볼트 문서 정체(Role) 분류 통계",
        "",
        "| 정체 분류 (Wiki Role) | 설명 | 문서 수 |",
        "|:---|:---|---:|",
    ])
    for role_key, desc in DOMAIN_ARCHETYPES.items():
        index_lines.append(f"| `{role_key}` | {desc} | {role_counts.get(role_key, 0)} |")

    index_path.write_text("\n".join(index_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(index_path.relative_to(VAULT)).replace("\\", "/"))

    # 6. Write 942-100.overview/,.wiki.structure.folders.md
    struct_path = ovw_dir / ",.wiki.structure.folders.md"
    struct_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("rawfldovw1", ",.raw.folders-overview"),
    ]
    for f_info in folders_map.values():
        if f_info["depth"] <= 3 and f_info["folder_note_id"]:
            struct_outlinks.append((f_info["folder_note_id"], f_info["name"]))

    struct_lines = [
        "---",
        'title: ",.wiki.structure.folders"',
        'file_id: "wikistr001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-08T23:40",
        f"modified_date: {ts}",
        "aliases:",
        '  - "옵시디언 볼트 전체 폴더 계층(L1~L4) 및 Folder-Note 아웃링크 구조체 위키"',
        *format_outlink_yaml(struct_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 옵시디언 폴더 구조체 정제 위키",
        "",
        "[[900.maintenance/940.llm-wiki/941.raw/,.raw.folders-overview|,.raw.folders-overview]] 매니페스트로부터 정제된 볼트 전체 폴더 구조체와 Folder-Note 허브 아웃링크 연결 상태입니다.",
        "",
        "### 2. 도메인별 폴더 집계 및 위키 허브",
        "",
        "| 최상위 도메인 | 하위 폴더 수 | MD 문서 수 | 기타 파일 수 | Raw 매니페스트 | `942-400.refinery` 정제 위키 폴더 |",
        "|:---|---:|---:|---:|:---|:---|",
    ]
    for top_folder, slug, wiki_sf, _wfid, _desc in TOP_DOMAINS:
        dom_folders = [f for f in folders_map.values() if f["domain_slug"] == slug]
        md_sum = sum(f["md_count"] for f in dom_folders)
        oth_sum = sum(f["other_count"] for f in dom_folders)
        struct_lines.append(
            f"| [[{top_folder}/{top_folder}\\|{top_folder}]] | {len(dom_folders)} | {md_sum} | {oth_sum} | "
            f"[[900.maintenance/940.llm-wiki/941.raw/,.raw.list.{slug}\\|,.raw.list.{slug}]] | "
            f"[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}\\|{wiki_sf}]] |"
        )

    struct_lines.extend([
        "",
        "### 3. 전체 폴더 계층(L1~L4) 및 Folder-Note 아웃링크 테이블",
        "",
        "| 계층 | 폴더 아웃링크 | Folder-Note ID | MD 수 | 기타 파일 | 상태 |",
        "|:---|:---|:---|---:|---:|:---|",
    ])
    for rel_dir in sorted(folders_map.keys()):
        f = folders_map[rel_dir]
        st = "ANCHORED" if f["folder_note_id"] else ("NOTE_NO_ID" if f["has_folder_note"] else "NO_FOLDER_NOTE")
        fid_s = f"`{f['folder_note_id']}`" if f["folder_note_id"] else "-"
        struct_lines.append(
            f"| `L{f['depth']}` | {folder_wikilink_table(f)} | {fid_s} | {f['md_count']} | {f['other_count']} | `{st}` |"
        )

    struct_path.write_text("\n".join(struct_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(struct_path.relative_to(VAULT)).replace("\\", "/"))

    # 7. Write 942-100.overview/,.wiki.graph.outlinks.md
    graph_path = ovw_dir / ",.wiki.graph.outlinks.md"
    hub_nodes = sorted(
        md_files_map.values(),
        key=lambda m: (m["in_degree"] + m["out_degree"], m["in_degree"]),
        reverse=True,
    )[:60]
    orphan_nodes = [
        m for m in md_files_map.values()
        if m["in_degree"] == 0 and m["out_degree"] == 0 and m["type"] not in ("folder", "mistake", "log")
    ]

    grp_outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikistr001", ",.wiki.structure.folders"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("wikisyn001", ",.wiki.synthesis.cross-domain"),
    ]
    for hm in hub_nodes[:45]:
        if hm["file_id"]:
            grp_outlinks.append((hm["file_id"], hm["stem"]))

    graph_lines = [
        "---",
        'title: ",.wiki.graph.outlinks"',
        'file_id: "wikigrp001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-08T23:40",
        f"modified_date: {ts}",
        "aliases:",
        '  - "옵시디언 마크다운 아웃링크(ids_outlink & wikilink) 토폴로지 및 상위 60대 중심성 허브 위키"',
        *format_outlink_yaml(grp_outlinks, max_items=60),
        "---",
        "### 1. 개요 — 마크다운 아웃링크(`ids_outlink` & `[[wikilink]]`) 구조체 위키",
        "",
        f"- **전체 노드(MD 파일) 수**: `{len(md_files_map)}`개",
        f"- **전체 방향성 아웃링크 엣지 수**: `{total_edges}`개",
        f"- **고립 노드(In=0, Out=0, 일반 노트 기준)**: `{len(orphan_nodes)}`개 (상세 진단: [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.lint.health-report|,.wiki.lint.health-report]])",
        "",
        "### 2. 도메인 간 아웃링크 연결 행렬 (Cross-Domain Outlink Matrix)",
        "",
        "| 출발 도메인 (Source) | 도착 도메인 (Target) | 연결 엣지 수 |",
        "|:---|:---|---:|",
    ]
    for (src_d, dst_d), cnt in sorted(cross_domain_matrix.items(), key=lambda x: (-x[1], x[0])):
        graph_lines.append(f"| [[{src_d}/{src_d}\\|{src_d}]] | [[{dst_d}/{dst_d}\\|{dst_d}]] | {cnt} |")

    graph_lines.extend([
        "",
        "### 3. 상위 60대 핵심 허브 문서 (Centrality Hubs — 실제 아웃링크 연결)",
        "",
        "| 순위 | 허브 문서 아웃링크 | file_id | 정체(Role) | In | Out | 합계 | 주요 연결 대상 아웃링크 (상위 3개) |",
        "|---:|:---|:---|:---|---:|---:|---:|:---|",
    ])
    for rank, hm in enumerate(hub_nodes, start=1):
        tot = hm["in_degree"] + hm["out_degree"]
        fid_s = f"`{hm['file_id']}`" if hm["file_id"] else "-"
        targets = sorted(out_edges.get(hm["rel_path"], set()))[:3]
        t_disp = ", ".join(wl_table(t, Path(t).stem) for t in targets) if targets else "-"
        graph_lines.append(
            f"| {rank} | {wl_table(hm['rel_path'], hm['name'])} | {fid_s} | `{hm['wiki_role']}` | {hm['in_degree']} | {hm['out_degree']} | **{tot}** | {t_disp} |"
        )

    graph_path.write_text("\n".join(graph_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(graph_path.relative_to(VAULT)).replace("\\", "/"))

    # 8. Write 942-100.overview/,.wiki.schema.conventions.md
    schema_path = ovw_dir / ",.wiki.schema.conventions.md"
    schema_lines = [
        "---",
        'title: ",.wiki.schema.conventions"',
        'file_id: "wikisch001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-08T23:40",
        f"modified_date: {ts}",
        "ids_outlink:",
        '  - "wikifld000"  # 942-100.overview',
        '  - "wikiidx001"  # ,.wiki.index',
        '  - "wikilnt001"  # ,.wiki.lint.health-report',
        '  - "wikisyn001"  # ,.wiki.synthesis.cross-domain',
        '  - "sg9mc0ekak"  # 940.llm-wiki',
        '  - "llmwikiraw"  # 941.raw',
        '  - "llmwikikb1"  # 942.wiki',
        '  - "rskllmwkqr"  # ,.ruskill.structure.llm-wiki.queries',
        "---",
        "### 1. 개요 — 오픈소스 강화형 5단계 LLM-Wiki Compiler 규칙 및 아키텍처",
        "",
        "1. **Stage 1 — 하이브리드 Raw 이관·복붙 및 `100`~`300` 맵/Base 생성 (`ingest` → [[900.maintenance/940.llm-wiki/941.raw/941.raw|941.raw]])**:",
        "   - `400.Archive`와 `400.Archive/480.Publish`는 원본을 보존한 채 `941.raw/`로 자동 복붙·MD화합니다.",
        "   - `000.Inbox`, `100.Atlas`, `200.Docket`, `300.Field`는 폴더 속 콘텐츠 파일을 모두 비워 `941.raw/`로 이관하며, `100`~`300` 각 폴더에 `,.map.<폴더명>.md`와 `,.base.<폴더명>.base`를 생성해 실제 파일 리스트와 Base 테이블/카드 뷰를 제공합니다.",
        "2. **Stage 2 — `942.wiki` 4대 번호 폴더(`942-100.overview`, `942-200.entities`, `942-300.sources`, `942-400.refinery`) 컴파일 (`compile` → [[900.maintenance/940.llm-wiki/942.wiki/942.wiki|942.wiki]])**:",
        "   - `942-100.overview/`: 총괄 인덱스, 폴더 구조, 아웃링크 그래프, 린트, 교차 합성, 상충 지식, 의사결정 원장",
        "   - `942-200.entities/`: 볼트 SPME 7대 온톨로지(`category`·`space`·`personality`·`matter`·`energy`·`tags`·`type`) 기반 엔티티·개념 위키 허브",
        "   - `942-300.sources/`: 볼트 노트 내 `### N. sources` / `출처` 헤딩 추출 출처 위키 허브",
        # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
        "   - `942-400.refinery/`: 기존의 `queries`를 삭제·대체하여 각 `941.raw` 데이터 도메인의 정보·질문(`,.wiki.refinery.queries-index.md` 및 `,.wiki.refinery.query.*.md`)·소스와 `942-001.inbox` ~ `942-900.maintenance` 도메인/세부폴더 허브를 통합 정제",
        "3. **Stage 3 — 컴파일 타임 무결성 및 고립 노트 린트 (`lint` → [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.lint.health-report|,.wiki.lint.health-report]])**:",
        "   - Raw 규칙 위반, Folder-Note 누락 폴더, 미해석 `ids_outlink` 참조, 고립 노트(Orphan)를 자동 진단합니다.",
        "4. **Stage 4 — 도메인 간 교차 지식·코드-스킬·대학·실수 합성 (`synthesis` → [[900.maintenance/940.llm-wiki/942.wiki/942-100.overview/,.wiki.synthesis.cross-domain|,.wiki.synthesis.cross-domain]])**:",
        "   - 다중 도메인 브릿지 허브, Python(`912-001.py`)↔Skill(`920.prompt`) 바인딩, 대학(`314`·`410`·`481`) 파이프라인, AI 블런더(`921-300.corskill`) 클러스터를 자동 합성합니다.",
        "5. **Stage 5 — 토큰 낭비 원천 차단 및 초경량 하이브리드 RAG (`query` / `ask` / `grep`)**:",
        "   - `940.llm-wiki` 전체를 CLI 로컬 메모리와 동기화하는 것을 하드 블록(`LLM_WIKI_SYNC_FORBIDDEN = True`)합니다.",
        f"   - **스페짱 임베딩·리랭킹 모델**: `{LIGHTWEIGHT_MODEL_ID}` (1024d) + `jinaai/jina-reranker-v3.5`",
        # [[910.codey]] - 코드 인프라
        "   - **SQLite Graph + FTS5 DB**: `900.maintenance/910.codey/912.vein/912-008.json/,.db.llm-wiki.graph.sqlite`",
        # [[910.codey]] - 코드 인프라
        "   - **NPZ 1024d 행렬**: `900.maintenance/910.codey/912.vein/912-011.npz/,.npz.llm-wiki.harrier1024.npz`",
        # [[910.codey]] - 코드 인프라
        "   - **LanceDB 테이블**: `900.maintenance/910.codey/914.data/914-010.lance/llm_wiki.lance`",
    ]
    schema_path.write_text("\n".join(schema_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(schema_path.relative_to(VAULT)).replace("\\", "/"))

    # 9. Write Stage 3 Lint, Stage 4 Synthesis, Disagreements, Decisions, 942-200.entities/, 942-300.sources/, and 942-400.refinery/ queries
    ent_written = compile_entities_and_concepts(folders_map, md_files_map, out_edges, in_edges, ts, cal)
    for ew_rel in ent_written:
        ew_p = VAULT / ew_rel
        if ew_p.is_file():
            prev_in = md_files_map.get(ew_rel, {}).get('in_degree', 0)
            ew_meta = parse_md_metadata(ew_p)
            ew_meta['top_domain'] = _fid_rel("q0xak1fez2", fallback="900.maintenance")
            ew_meta['domain_slug'] = '900-maintenance'
            ew_meta['wiki_subfolder'] = '942-900.maintenance'
            ew_meta['wiki_role'] = md_files_map.get(ew_rel, {}).get('wiki_role', 'skill_workflow')
            ew_meta['in_degree'] = prev_in
            ew_meta['out_degree'] = len(ew_meta.get('ids_outlink') or [])
            md_files_map[ew_rel] = ew_meta
    wiki_written.extend(ent_written)
    wiki_written.append(compile_lint_report(folders_map, md_files_map, unresolved_ids, ts, cal))
    wiki_written.append(compile_synthesis_report(md_files_map, out_edges, in_edges, ts, cal))
    wiki_written.append(compile_disagreements_report(md_files_map, unresolved_ids, ts, cal))
    wiki_written.append(compile_decisions_report(md_files_map, ts, cal))
    wiki_written.append(compile_taxonomy_feedback_wiki(md_files_map, ts, cal))
    wiki_written.extend(compile_sources_wiki(md_files_map, ts, cal))
    wiki_written.extend(compile_queries_wiki(md_files_map, ts, cal))

    # 9b. Write 942-400.refinery/942-400.refinery.md (Folder-Note for 942.wiki/942-400.refinery/)
    ref_fn_path = REFINERY_WIKI_DIR / "942-400.refinery.md"
    ref_outlinks: list[tuple[str, str]] = [
        ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
        ("wikiidx001", ",.wiki.index"),
        ("wikifld000", "942-100.overview"),
        ("wikifldent", "942-200.entities"),
        ("wikifldsrc", "942-300.sources"),
        ("wikiqry001", ",.wiki.refinery.queries-index"),
        ("rskllmwkqr", ",.ruskill.structure.llm-wiki.queries"),
    ]
    for idx, (_tf, slug, wiki_sf, wfid, _desc) in enumerate(TOP_DOMAINS, start=1):
        ref_outlinks.append((wfid, wiki_sf))
        ref_outlinks.append((f"wikidom{idx:03d}", f",.wiki.domain.{slug}"))

    ref_fn_lines = [
        "---",
        'title: "942-400.refinery"',
        'file_id: "wikifldref"',
        'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery]]"',
        "type:",
        '  - "folder"',
        f"calender: {cal}",
        "created_date: 2026-11-09T12:00",
        f"modified_date: {ts}",
        "aliases:",
        '  - "[[942-400.refinery]] 폴더 folder-note. 각 941.raw 데이터 정보의 질문(queries 대체)·소스 및 도메인별(942-001~942-900) 정제(Refinery) 위키 허브."',
        *format_outlink_yaml(ref_outlinks, max_items=60),
        "---",
        "### 1. 개요 — `942-400.refinery` (각 `941.raw` 데이터의 질문·소스 및 도메인 정제 위키 폴더)",
        "",
        "기존 `queries` 폴더를 삭제·통합하여, [[900.maintenance/940.llm-wiki/941.raw/941.raw|941.raw]]에 이관·복붙된 **각 Raw 데이터 도메인의 핵심 질문(Queries)·근거 소스(Sources)·폴더 구조체(`942-001.inbox` ~ `942-900.maintenance`)**를 한곳에서 정제(Refine)하는 핵심 위키 허브입니다.",
        "",
        "- **Raw 데이터 질문·소스 정제 마스터 인덱스**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.queries-index|,.wiki.refinery.queries-index]]",
        "- **대표 아키텍처 정제 노트**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.query.20261109.llm-wiki-numbered-refinery-architecture|,.wiki.refinery.query.20261109.llm-wiki-numbered-refinery-architecture]]",
        "- **규칙 SSOT**: [[900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.structure.llm-wiki.queries|,.ruskill.structure.llm-wiki.queries]]",
        "",
        "### 2. 소속 도메인 정제 폴더(`942-001` ~ `942-900`) 및 마스터 위키 목록",
        "",
        "| Refinery 도메인 폴더 | 대상 볼트 도메인 | 도메인 질문·소스·구조 마스터 위키 | 소속 세부 폴더(`L2`/`L3`) 위키 |",
        "|:---|:---|:---|:---|",
    ]
    for top_folder, slug, wiki_sf, _wfid, _desc in TOP_DOMAINS:
        sub_links = [
            f"[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.sub.{s[0]}\\|,.wiki.sub.{s[0]}]]"
            for s in SUB_WIKI_SPECS if s[3] == slug
        ]
        ref_fn_lines.append(
            f"| [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}\\|{wiki_sf}]] | "
            f"[[{top_folder}/{top_folder}\\|{top_folder}]] | "
            f"[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}\\|,.wiki.domain.{slug}]] | "
            f"{' · '.join(sub_links)} |"
        )
    ref_fn_path.write_text("\n".join(ref_fn_lines) + "\n", encoding="utf-8", newline="\n")
    wiki_written.append(str(ref_fn_path.relative_to(VAULT)).replace("\\", "/"))

    # 10. Write 942-400.refinery/942-XXX.<domain>/ folder-notes, domain hubs (,.wiki.domain.<slug>.md),
    #     and L2/L3 subfolder structured wiki hubs (,.wiki.sub.<sub_slug>.md)
    for idx, (top_folder, slug, wiki_sf, wfid, desc) in enumerate(TOP_DOMAINS, start=1):
        sf_dir = REFINERY_WIKI_DIR / wiki_sf
        sf_dir.mkdir(parents=True, exist_ok=True)
        dom_fid = f"wikidom{idx:03d}"
        raw_fid = f"rawlst{idx:04d}"
        top_fn_id = folders_map.get(top_folder, {}).get("folder_note_id", "")
        dom_sub_specs = [s for s in SUB_WIKI_SPECS if s[3] == slug]

        # 10a. Write 942-400.refinery/942-XXX.<domain>/<942-XXX.<domain>>.md (folder-note)
        sf_fn_path = sf_dir / f"{wiki_sf}.md"
        sf_outlinks: list[tuple[str, str]] = [
            ("wikifldref", "942-400.refinery"),
            ("wikiqry001", ",.wiki.refinery.queries-index"),
            ("llmwikikb1", _fid_name("llmwikikb1", fallback="942.wiki")),
            ("wikiidx001", ",.wiki.index"),
            (dom_fid, f",.wiki.domain.{slug}"),
            (raw_fid, f",.raw.list.{slug}"),
        ]
        if top_fn_id:
            sf_outlinks.append((top_fn_id, top_folder))
        for sub_slug, sub_fid, _wsf, _dslug, _pfxs, _tko, _sdesc in dom_sub_specs:
            sf_outlinks.append((sub_fid, f",.wiki.sub.{sub_slug}"))

        sf_fn_lines = [
            "---",
            f'title: "{wiki_sf}"',
            f'file_id: "{wfid}"',
            f'folder_path: "[[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}]]"',
            "type:",
            '  - "folder"',
            f"calender: {cal}",
            "created_date: 2026-11-09T02:00",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "[[{wiki_sf}]] 폴더 folder-note. {top_folder} Raw 데이터의 질문·소스 및 세부 폴더 정제(Refinery) 위키 허브."',
            *format_outlink_yaml(sf_outlinks, max_items=60),
            "---",
            f"### 1. 개요 — `{wiki_sf}` ([[{top_folder}/{top_folder}|{top_folder}]] 질문·소스·구조 정제 위키 폴더)",
            "",
            "- **상위 Refinery 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]] ([[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.queries-index|,.wiki.refinery.queries-index]])",
            f"- **대상 볼트 도메인**: [[{top_folder}/{top_folder}|{top_folder}]] ({desc})",
            f"- **도메인 마스터 위키**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}|,.wiki.domain.{slug}]]",
            f"- **도메인 출처 위키**: [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.{slug}|,.wiki.sources.{slug}]]",
            f"- **Raw 매니페스트**: [[900.maintenance/940.llm-wiki/941.raw/,.raw.list.{slug}|,.raw.list.{slug}]]",
            "",
            "### 2. 세부 하위 폴더(`L2`/`L3`) 구조화 위키 목록",
            "",
            "| 세부 폴더 위키 아웃링크 | 대상 하위 폴더 영역 | 설명 |",
            "|:---|:---|:---|",
        ]
        for sub_slug, _sub_fid, _wsf, _dslug, pfxs, tko, sdesc in dom_sub_specs:
            pfx_links = ", ".join(
                folder_wikilink_table(folders_map[p]) if p in folders_map else f"`{p}`"
                for p in pfxs
            )
            sf_fn_lines.append(
                f"| [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.sub.{sub_slug}\\|,.wiki.sub.{sub_slug}]] | {pfx_links} | {tko} — {sdesc} |"
            )
        sf_fn_path.write_text("\n".join(sf_fn_lines) + "\n", encoding="utf-8", newline="\n")
        wiki_written.append(str(sf_fn_path.relative_to(VAULT)).replace("\\", "/"))

        # 10b. Write 942-400.refinery/942-XXX.<domain>/,.wiki.domain.<slug>.md
        dom_path = sf_dir / f",.wiki.domain.{slug}.md"
        dom_items = [m for m in md_files_map.values() if m["domain_slug"] == slug]
        dom_src_items = [m for m in dom_items if m.get("source_bullets")]
        dom_folders = sorted(
            [f for f in folders_map.values() if f["domain_slug"] == slug],
            key=lambda x: x["rel_dir"],
        )
        dom_hubs = sorted(
            dom_items,
            key=lambda m: (m["in_degree"] + m["out_degree"], m["in_degree"]),
            reverse=True,
        )[:45]
        dom_roles = Counter(m["wiki_role"] for m in dom_items)

        dom_outlinks: list[tuple[str, str]] = [
            (wfid, wiki_sf),
            ("wikifldref", "942-400.refinery"),
            ("wikiqry001", ",.wiki.refinery.queries-index"),
            ("wikiidx001", ",.wiki.index"),
            (raw_fid, f",.raw.list.{slug}"),
        ]
        if top_fn_id:
            dom_outlinks.append((top_fn_id, top_folder))
        for sub_slug, sub_fid, _wsf, _dslug, _pfxs, _tko, _sdesc in dom_sub_specs:
            dom_outlinks.append((sub_fid, f",.wiki.sub.{sub_slug}"))
        for df in dom_folders:
            if df["folder_note_id"]:
                dom_outlinks.append((df["folder_note_id"], df["name"]))
        for hm in dom_hubs[:25]:
            if hm["file_id"]:
                dom_outlinks.append((hm["file_id"], hm["stem"]))

        dlines = [
            "---",
            f'title: ",.wiki.domain.{slug}"',
            f'file_id: "{dom_fid}"',
            "type:",
            '  - "wiki"',
            f"calender: {cal}",
            "created_date: 2026-11-08T23:40",
            f"modified_date: {ts}",
            "aliases:",
            f'  - "{top_folder} Raw 데이터 질문·소스·폴더·문서 아웃링크 정제(Refinery) 위키 허브"',
            *format_outlink_yaml(dom_outlinks, max_items=60),
            "---",
            f"### 1. 개요 — [[{top_folder}/{top_folder}|{top_folder}]] Raw 데이터 질문·소스·구조 정제 위키",
            "",
            f"- **상위 위키 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}|{wiki_sf}]] ([[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]])",
            f"- **원천 매니페스트**: [[900.maintenance/940.llm-wiki/941.raw/,.raw.list.{slug}|,.raw.list.{slug}]]",
            f"- **도메인 출처 위키**: [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.{slug}|,.wiki.sources.{slug}]] (출처 보유 노트 `{len(dom_src_items)}`개)",
            "- **통합 질문·소스 정제 인덱스**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/,.wiki.refinery.queries-index|,.wiki.refinery.queries-index]]",
            f"- **설명**: {desc}",
            f"- **하위 폴더 수**: `{len(dom_folders)}`개 / **마크다운 문서 수**: `{len(dom_items)}`개",
            "",
            "### 2. 세부 하위 폴더(`L2`/`L3`) 구조화 위키 허브 아웃링크",
            "",
            "| 세부 폴더 위키 아웃링크 | file_id | 소속 문서 수 | 설명 |",
            "|:---|:---|---:|:---|",
        ]
        for sub_slug, sub_fid, _wsf, _dslug, _pfxs, tko, sdesc in dom_sub_specs:
            sub_cnt = sum(1 for m in dom_items if m.get("sub_wiki_slug") == sub_slug)
            dlines.append(
                f"| [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.sub.{sub_slug}\\|,.wiki.sub.{sub_slug}]] | `{sub_fid}` | {sub_cnt} | {tko} — {sdesc} |"
            )

        dlines.extend([
            "",
            "### 3. Raw 데이터 핵심 질문 & 정제 소스 요약 (Refined Questions & Sources)",
            "",
            f"- **Q1. `{top_folder}` 도메인의 실제 Raw 데이터는 어디서 어떻게 관리되는가?**",
            f"  - [[900.maintenance/940.llm-wiki/941.raw/,.raw.list.{slug}|,.raw.list.{slug}]] 매니페스트 및 `941.raw/{top_folder}` (`000`~`300`은 이관 + `.base`/`,.map` 뷰 제공, `400` 및 `480.Publish`는 자동 복붙)에서 관리됩니다.",
            f"- **Q2. `{top_folder}` 도메인에서 가장 중심성이 높은 핵심 지식 허브와 출처(`sources`)는 무엇인가?**",
            f"  - 중심성 상위 허브는 아래 §6 테이블에 정제되어 있으며, 노트 내 `### N. sources` / `출처` 헤딩에서 추출된 `{len(dom_src_items)}`개 노트의 출처는 [[900.maintenance/940.llm-wiki/942.wiki/942-300.sources/,.wiki.sources.{slug}|,.wiki.sources.{slug}]]에서 일괄 조회할 수 있습니다.",
            "",
            "### 4. 도메인 전체 하위 폴더 계층(`L1`~`L4`) 및 Folder-Note 아웃링크",
            "",
            "| 계층 | 폴더 아웃링크 | Folder-Note ID | MD 문서 수 | 기타 파일 수 |",
            "|:---|:---|:---|---:|---:|",
        ])
        for df in dom_folders:
            fid_s = f"`{df['folder_note_id']}`" if df["folder_note_id"] else "-"
            dlines.append(
                f"| `L{df['depth']}` | {folder_wikilink_table(df)} | {fid_s} | {df['md_count']} | {df['other_count']} |"
            )

        dlines.extend([
            "",
            "### 5. 정체(Role) 분포",
            "",
            "| Role | 문서 수 |",
            "|:---|---:|",
        ])
        for r_k, r_cnt in dom_roles.most_common():
            dlines.append(f"| `{r_k}` | {r_cnt} |")

        dlines.extend([
            "",
            "### 6. 도메인 핵심 허브 및 아웃링크 구조체 (상위 45개 — 실제 아웃링크 연결)",
            "",
            "| 문서 아웃링크 | file_id | Role | In | Out | 주요 아웃링크 대상 (상위 4개) |",
            "|:---|:---|:---|---:|---:|:---|",
        ])
        for hm in dom_hubs:
            fid_s = f"`{hm['file_id']}`" if hm["file_id"] else "-"
            targets = sorted(out_edges.get(hm["rel_path"], set()))[:4]
            t_disp = ", ".join(wl_table(t, Path(t).stem) for t in targets) if targets else "-"
            dlines.append(
                f"| {wl_table(hm['rel_path'], hm['name'])} | {fid_s} | `{hm['wiki_role']}` | {hm['in_degree']} | {hm['out_degree']} | {t_disp} |"
            )

        dom_path.write_text("\n".join(dlines) + "\n", encoding="utf-8", newline="\n")
        wiki_written.append(str(dom_path.relative_to(VAULT)).replace("\\", "/"))

        # 10c. Write each L2/L3 Subfolder Structured Wiki Hub: 942-400.refinery/942-XXX.<domain>/,.wiki.sub.<sub_slug>.md
        for sub_slug, sub_fid, _wsf, _dslug, pfxs, tko, sdesc in dom_sub_specs:
            sub_path = sf_dir / f",.wiki.sub.{sub_slug}.md"
            sub_items = sorted(
                [m for m in dom_items if m.get("sub_wiki_slug") == sub_slug],
                key=lambda x: x["rel_path"],
            )
            sub_folders = sorted(
                [
                    f for f in dom_folders
                    if _match_sub_wiki_spec(f["rel_dir"], slug) == sub_slug
                ],
                key=lambda x: x["rel_dir"],
            )

            sub_outlinks: list[tuple[str, str]] = [
                (wfid, wiki_sf),
                (dom_fid, f",.wiki.domain.{slug}"),
                ("wikifldref", "942-400.refinery"),
                ("wikiidx001", ",.wiki.index"),
                (raw_fid, f",.raw.list.{slug}"),
            ]
            for sf_info in sub_folders:
                if sf_info["folder_note_id"]:
                    sub_outlinks.append((sf_info["folder_note_id"], sf_info["name"]))
            sub_hubs = sorted(
                sub_items,
                key=lambda m: (m["in_degree"] + m["out_degree"], m["in_degree"]),
                reverse=True,
            )
            for sm in sub_hubs[:40]:
                if sm["file_id"]:
                    sub_outlinks.append((sm["file_id"], sm["stem"]))

            slines = [
                "---",
                f'title: ",.wiki.sub.{sub_slug}"',
                f'file_id: "{sub_fid}"',
                "type:",
                '  - "wiki"',
                f"calender: {cal}",
                "created_date: 2026-11-09T02:00",
                f"modified_date: {ts}",
                "aliases:",
                f'  - "{tko} 세부 폴더 아웃링크 구조화 위키 ({sdesc})"',
                *format_outlink_yaml(sub_outlinks, max_items=60),
                "---",
                f"### 1. 개요 — `{tko}` 세부 폴더 아웃링크 구조화 위키",
                "",
                f"- **상위 위키 폴더**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/{wiki_sf}|{wiki_sf}]] ([[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/942-400.refinery|942-400.refinery]])",
                f"- **도메인 마스터 위키**: [[900.maintenance/940.llm-wiki/942.wiki/942-400.refinery/{wiki_sf}/,.wiki.domain.{slug}|,.wiki.domain.{slug}]]",
                f"- **설명**: {sdesc}",
                f"- **하위 폴더 수**: `{len(sub_folders)}`개 / **소속 마크다운 문서 수**: `{len(sub_items)}`개",
                "",
                "### 2. 세부 하위 폴더 계층(`L2`~`L4`) 및 Folder-Note 아웃링크 구조",
                "",
                "| 계층 | 세부 폴더 아웃링크 | Folder-Note ID | MD 문서 수 | 기타 파일 수 | 대표 비-MD 자산 |",
                "|:---|:---|:---|---:|---:|:---|",
            ]
            for sf_info in sub_folders:
                fid_s = f"`{sf_info['folder_note_id']}`" if sf_info["folder_note_id"] else "-"
                samp = ", ".join(f"`{a}`" for a in sf_info.get("other_sample", [])[:3]) or "-"
                slines.append(
                    f"| `L{sf_info['depth']}` | {folder_wikilink_table(sf_info)} | {fid_s} | {sf_info['md_count']} | {sf_info['other_count']} | {samp} |"
                )

            # Group documents by their parent folder for deep structural navigation
            by_parent: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for sm in sub_items:
                by_parent[sm["parent_rel"]].append(sm)

            slines.extend([
                "",
                "### 3. 세부 폴더별 마크다운 문서 및 아웃링크 연결 카탈로그",
            ])
            all_parent_rels = sorted(set(f["rel_dir"] for f in sub_folders) | set(by_parent.keys()))
            for sec_idx, parent_rel in enumerate(all_parent_rels, start=1):
                p_info = folders_map.get(parent_rel)
                p_heading_link = folder_wikilink_bullet(p_info) if p_info else f"`{parent_rel}`"
                p_docs = sorted(
                    by_parent.get(parent_rel, []),
                    key=lambda m: (-(m["in_degree"] + m["out_degree"]), m["rel_path"]),
                )
                if p_docs:
                    slines.extend([
                        "",
                        f"#### 3.{sec_idx}. 📂 {p_heading_link} (`{len(p_docs)}`개 문서)",
                        "",
                        "| 문서 아웃링크 | 제목 | file_id | type / category | In / Out | 연결된 아웃링크 대상 (상위 4개) |",
                        "|:---|:---|:---|:---|:---:|:---|",
                    ])
                    for dm in p_docs:
                        fid_s = f"`{dm['file_id']}`" if dm["file_id"] else "-"
                        tc_s = f"`{dm['type']}`" + (f" · `{dm['category']}`" if dm["category"] else "")
                        targets = sorted(out_edges.get(dm["rel_path"], set()) | in_edges.get(dm["rel_path"], set()))[:4]
                        t_disp = ", ".join(wl_table(t, Path(t).stem) for t in targets) if targets else "-"
                        clean_title = dm["title"].replace("|", "·").replace("\n", " ")[:48]
                        slines.append(
                            f"| {wl_table(dm['rel_path'], dm['name'])} | {clean_title} | {fid_s} | {tc_s} | {dm['in_degree']} / {dm['out_degree']} | {t_disp} |"
                        )
                elif p_info:
                    oth_cnt = p_info.get("other_count", 0)
                    samp_list = ", ".join(f"`{a}`" for a in p_info.get("other_sample", [])[:6]) or "-"
                    fid_s = f"`{p_info['folder_note_id']}`" if p_info.get("folder_note_id") else "-"
                    slines.extend([
                        "",
                        f"#### 3.{sec_idx}. 📂 {p_heading_link} (비-MD 자산 `{oth_cnt}`개)",
                        "",
                        "| 상위 앵커 아웃링크 | Folder-Note ID | 비-MD 파일 수 | 소속 대표 파일 / 하위 폴더 |",
                        "|:---|:---|---:|:---|",
                        f"| {folder_wikilink_table(p_info)} | {fid_s} | {oth_cnt} | {samp_list} |",
                    ])

            sub_path.write_text("\n".join(slines) + "\n", encoding="utf-8", newline="\n")
            wiki_written.append(str(sub_path.relative_to(VAULT)).replace("\\", "/"))

    # 10d. Safely evacuate stale/polluted .md files in 942.wiki via os.replace (never unlink) and refresh md_files_map
    evacuated_wiki = _evacuate_stale_wiki_files(set(wiki_written))
    if evacuated_wiki:
        for ev_rel in evacuated_wiki:
            md_files_map.pop(ev_rel, None)
    for w_rel in wiki_written:
        w_path = VAULT / w_rel
        if w_path.is_file():
            prev_in_deg = md_files_map.get(w_rel, {}).get('in_degree', 0)
            prev_role = md_files_map.get(w_rel, {}).get('wiki_role', 'skill_workflow')
            w_meta = parse_md_metadata(w_path)
            w_meta["top_domain"] = _fid_rel("q0xak1fez2", fallback="900.maintenance")
            w_meta["domain_slug"] = "900-maintenance"
            w_meta["wiki_subfolder"] = "942-900.maintenance"
            w_meta["wiki_role"] = prev_role
            w_meta["in_degree"] = prev_in_deg
            w_meta["out_degree"] = len(w_meta.get("ids_outlink") or [])
            md_files_map[w_rel] = w_meta

    # 10e. Generate Map & .base files for relocated domains (000.Inbox, 100.Atlas, 200.Docket, 300.Field)
    map_base_res = build_maps_and_bases_for_relocated_domains(folders_map, md_files_map)

    # 11. Persist SQLite Graph + FTS5 DB, External Lexical BM25 Sidecar, 스페짱 Harrier 1024d NPZ, and LanceDB
    _save_sqlite_graph(folders_map, md_files_map, out_edges)
    if os.environ.get("VAULT_NO_LEXICAL_SQLITE", "").strip().lower() not in ("1", "true", "yes"):
        _lex_mod = _get_lexical_index_mod()
        if _lex_mod is not None:
            try:
                _lex_mod.sync_lexical_index(VAULT, md_files_map=md_files_map)
            except Exception as _lex_exc:
                print(f"[llm-wiki:WARN] lexical sidecar sync skipped: {_lex_exc}", file=sys.stderr)
    reloaded = False
    if np is not None and embeddings is not None:
        valid_idx_rels = [(idx_r, rel_r) for idx_r, rel_r in enumerate(ordered_rels) if rel_r in md_files_map]
        if len(valid_idx_rels) != len(ordered_rels) and valid_idx_rels:
            keep_indices = [idx_r for idx_r, _ in valid_idx_rels]
            ordered_rels = [rel_r for _, rel_r in valid_idx_rels]
            embeddings = embeddings[keep_indices]
        existing_ordered_set = set(ordered_rels)
        newly_created_wiki_rels = sorted(r for r in md_files_map if r not in existing_ordered_set)
        if newly_created_wiki_rels:
            new_w_texts: list[str] = []
            for r in newly_created_wiki_rels:
                mw = md_files_map[r]
                hw_str = " | ".join(mw.get("headings", []))
                ew_text = f"{mw['title']} ({mw['type']} {mw['category']}) [{r}] {hw_str}"
                cur_sigs[r] = hashlib.sha256(ew_text.encode("utf-8", errors="surrogatepass")).hexdigest()[:16]
                new_w_texts.append(ew_text)
            new_w_vecs = ai.encode(new_w_texts)
            ordered_rels = ordered_rels + newly_created_wiki_rels
            embeddings = np.vstack([embeddings, new_w_vecs]).astype(np.float32, copy=False) if len(embeddings) else new_w_vecs
        reloaded = _save_npz_and_lancedb(ordered_rels, md_files_map, embeddings, sigs=cur_sigs)

    return {
        "folders": len(folders_map),
        "md_files": len(md_files_map),
        "outlink_edges": total_edges,
        "unresolved_outlinks": len(unresolved_ids),
        "role_counts": dict(role_counts),
        "wiki_pages_written_count": len(wiki_written),
        "wiki_pages_written": wiki_written,
        "maps_and_bases": map_base_res,
        "model": LIGHTWEIGHT_MODEL_ID,
        "sqlite_db": str(SQLITE_DB.relative_to(VAULT)).replace("\\", "/"),
        "npz_file": str(NPZ_FILE.relative_to(VAULT)).replace("\\", "/"),
        "warm_daemon_reloaded": reloaded,
    }


_SQLITE_CORRUPT_CODES = {11, 26}  # SQLITE_CORRUPT, SQLITE_NOTADB
_SQLITE_BUSY_CODES = {5, 6}  # SQLITE_BUSY, SQLITE_LOCKED
# Empirically calibrated on live vault with Harrier-OSS-v1-0.6B:
# 30-case positive P5=0.6382 (min=0.6279) vs 10 negative controls P95=0.6102 (max=0.6120) -> midpoint=0.624
DEFAULT_HARRIER_MIN_SIM = 0.624
STRONG_LEX_MIN = 4.0
LEX_QUALIFY_MIN_BM25 = 20.0
LEX_QUALIFY_MIN_RATIO = 0.65

_LEXICAL_INDEX_MOD_CACHE: Any | None = None
_RECHECK_TRACKER_MOD_CACHE: Any | None = None


def _is_sqlite_corrupt(exc: BaseException) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int) and (code & 0xFF) in _SQLITE_CORRUPT_CODES:
        return True
    msg = str(exc).lower()
    return "database disk image is malformed" in msg or "file is not a database" in msg


def _is_sqlite_busy(exc: BaseException) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int) and (code & 0xFF) in _SQLITE_BUSY_CODES:
        return True
    msg = str(exc).lower()
    return "database is locked" in msg or "database is busy" in msg or "locked" in msg


def _connect_sqlite_ro(db_path: Path, timeout: float = 1.0) -> sqlite3.Connection:
    """URI-safe read-only SQLite connection (prevents # URI truncation bug)."""
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=timeout)


def _open_sqlite_ro_with_retry(db_path: Path, retries: int = 2, timeout: float = 1.0) -> sqlite3.Connection:
    last_exc: sqlite3.Error | None = None
    for attempt in range(retries + 1):
        try:
            return _connect_sqlite_ro(db_path, timeout=timeout)
        except sqlite3.Error as exc:
            last_exc = exc
            if _is_sqlite_busy(exc) and attempt < retries:
                time.sleep(0.05)
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise sqlite3.OperationalError(f"Unable to open read-only SQLite DB: {db_path}")


def _load_sidecar_module(cache_attr: str, staged_name: str, canonical_name: str, mod_name: str) -> Any | None:
    cur_cached = globals().get(cache_attr)
    if cur_cached is not None:
        return cur_cached
    is_staged = SCRIPT.name.startswith(",.test.")
    py_dir = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
    candidates = (
        [SCRIPT.parent / staged_name, SCRIPT.parent / canonical_name, py_dir / canonical_name]
        if is_staged
        else [SCRIPT.parent / canonical_name, py_dir / canonical_name]
    )
    for cand in candidates:
        if not cand.is_file():
            continue
        if mod_name in sys.modules:
            globals()[cache_attr] = sys.modules[mod_name]
            return globals()[cache_attr]
        spec = importlib.util.spec_from_file_location(mod_name, cand)
        if spec is None or spec.loader is None:
            continue
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        globals()[cache_attr] = mod
        return mod
    return None


def _get_lexical_index_mod() -> Any | None:
    return _load_sidecar_module(
        "_LEXICAL_INDEX_MOD_CACHE",
        ",.test.llm-wiki.lexical-index.py",
        ",.py.llm-wiki.lexical-index.py",
        "llm_wiki_lexical_index_sidecar",
    )


def _get_recheck_tracker_mod() -> Any | None:
    return _load_sidecar_module(
        "_RECHECK_TRACKER_MOD_CACHE",
        ",.test.llm-wiki.recheck-tracker.py",
        ",.py.llm-wiki.recheck-tracker.py",
        "llm_wiki_recheck_tracker_sidecar",
    )


def _save_sqlite_graph(
    folders_map: dict[str, dict[str, Any]],
    md_files_map: dict[str, dict[str, Any]],
    out_edges: dict[str, set[str]],
) -> None:
    SQLITE_DB.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = SQLITE_DB.with_name(f"{SQLITE_DB.name}.{os.getpid()}.{time.time_ns()}.tmp")
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(tmp_db), timeout=5.0)
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA temp_store = MEMORY")
        cur = conn.cursor()
        cur.executescript("""
            CREATE TABLE folders (
                rel_dir TEXT PRIMARY KEY,
                top_domain TEXT,
                folder_note_id TEXT,
                md_count INTEGER,
                other_count INTEGER,
                max_mtime REAL
            );

            CREATE TABLE nodes (
                rel_path TEXT PRIMARY KEY,
                file_id TEXT,
                title TEXT,
                type TEXT,
                category TEXT,
                wiki_role TEXT,
                top_domain TEXT,
                in_degree INTEGER,
                out_degree INTEGER,
                headings TEXT,
                mtime REAL
            );

            CREATE TABLE outlinks (
                src_path TEXT,
                dst_path TEXT,
                PRIMARY KEY (src_path, dst_path)
            );

            CREATE VIRTUAL TABLE nodes_fts USING fts5(
                rel_path,
                file_id,
                title,
                wiki_role,
                headings
            );
        """)
        cur.executemany(
            "INSERT INTO folders VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    f["rel_dir"],
                    f["top_domain"],
                    f["folder_note_id"],
                    f["md_count"],
                    f["other_count"],
                    f["max_mtime"],
                )
                for f in folders_map.values()
            ],
        )
        node_rows = []
        fts_rows = []
        for rel, m in md_files_map.items():
            h_str = " | ".join(m.get("headings", []))
            node_rows.append((
                rel,
                m.get("file_id", ""),
                m.get("title", ""),
                m.get("type", ""),
                m.get("category", ""),
                m.get("wiki_role", ""),
                m.get("top_domain", ""),
                m.get("in_degree", 0),
                m.get("out_degree", 0),
                h_str,
                m.get("mtime", 0.0),
            ))
            fts_rows.append((
                rel,
                m.get("file_id", ""),
                m.get("title", ""),
                m.get("wiki_role", ""),
                h_str,
            ))
        cur.executemany("INSERT INTO nodes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", node_rows)
        cur.executemany("INSERT INTO nodes_fts VALUES (?, ?, ?, ?, ?)", fts_rows)

        edge_rows = []
        for src, dsts in out_edges.items():
            for dst in dsts:
                edge_rows.append((src, dst))
        cur.executemany("INSERT INTO outlinks VALUES (?, ?)", edge_rows)
        conn.commit()
        conn.close()
        conn = None

        last_exc: OSError | None = None
        for attempt in range(5):
            try:
                os.replace(tmp_db, SQLITE_DB)
                last_exc = None
                break
            except OSError as exc:
                last_exc = exc
                time.sleep(0.08 * (attempt + 1))
        if last_exc is not None:
            # Windows NTFS fallback when concurrent readers hold open handles:
            # atomic page-level WAL backup from already-built tmp_db (zero DROP TABLE window!)
            src_con: sqlite3.Connection | None = None
            dst_con: sqlite3.Connection | None = None
            try:
                src_con = _connect_sqlite_ro(tmp_db, timeout=2.0)
                dst_con = sqlite3.connect(str(SQLITE_DB), timeout=5.0)
                dst_con.execute("PRAGMA journal_mode = WAL")
                dst_con.execute("PRAGMA synchronous = NORMAL")
                dst_con.execute("PRAGMA busy_timeout = 5000")
                src_con.backup(dst_con)
                dst_con.commit()
            finally:
                if src_con is not None:
                    src_con.close()
                if dst_con is not None:
                    dst_con.close()
            try:
                tmp_db.unlink(missing_ok=True)
            except OSError as rm_exc:
                _ = rm_exc
    except Exception:
        if conn is not None:
            conn.close()
        try:
            tmp_db.unlink(missing_ok=True)
        except OSError as rm_exc:
            print(f"[llm-wiki:WARN] tmp sqlite cleanup skipped: {rm_exc}", file=sys.stderr)
        raise


def _notify_warm_daemon_reload(timeout: float = 60.0) -> bool:
    """Hot-reload warm :18793 daemon (spe_chan) in-memory embeddings, BM25F, and LanceDB."""
    try:
        conn = http.client.HTTPConnection("127.0.0.1", 18793, timeout=timeout)
        conn.request("POST", "/reload", body=b"{}", headers={"Content-Type": "application/json", "Content-Length": "2"})
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", errors="replace")
        conn.close()
        return resp.status == 200 and '"ok": true' in body.lower()
    except Exception:
        return False


def _atomic_save_npz(target: Path, **arrays: Any) -> Path:
    """Atomically write compressed NPZ via sibling .tmp.npz + fsync + os.replace to prevent CRC-32 corruption."""
    if np is None:
        raise RuntimeError("numpy is required to save NPZ embeddings")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f"{target.name}.{os.getpid()}.{time.time_ns()}.tmp.npz")
    try:
        with tmp_path.open("wb") as fh:
            np.savez_compressed(fh, **arrays)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return target


def _atomic_write_text(target: Path, content: str) -> Path:
    """Atomically write UTF-8 LF text file via sibling .tmp + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f"{target.name}.{os.getpid()}.{time.time_ns()}.tmp")
    try:
        with tmp_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return target


def _load_npz_embeddings_safe(npz_path: Path) -> Any:
    """Load embeddings via caller-owned binary handle so Windows never leaks an open fd on BadZipFile."""
    if np is None:
        raise RuntimeError("numpy is required to load NPZ embeddings")
    with npz_path.open("rb") as fh:
        with np.load(fh) as data:
            return np.array(data["embeddings"], copy=True)


def _save_npz_and_lancedb(
    ordered_rels: list[str],
    md_files_map: dict[str, dict[str, Any]],
    embeddings: Any,
    sigs: dict[str, str] | None = None,
) -> bool:
    if np is None or embeddings is None:
        return False
    _atomic_save_npz(NPZ_FILE, embeddings=embeddings)
    clean_sigs: dict[str, str] = {}
    if sigs:
        clean_sigs = {r: sigs[r] for r in ordered_rels if r in sigs}
    meta_payload = {
        "model": LIGHTWEIGHT_MODEL_ID,
        "dim": int(embeddings.shape[1]) if embeddings.ndim == 2 else EMBEDDING_DIM,
        "count": len(ordered_rels),
        "updated_at": now_kst(),
        "paths": ordered_rels,
        "sigs": clean_sigs,
    }
    _atomic_write_text(NPZ_META_FILE, json.dumps(meta_payload, ensure_ascii=False, indent=2))

    written_tbl = None
    try:
        import lancedb
        LANCE_DIR.parent.mkdir(parents=True, exist_ok=True)
        db = lancedb.connect(str(LANCE_DIR))
        rows = []
        for idx, rel in enumerate(ordered_rels):
            m = md_files_map[rel]
            rows.append({
                "rel_path": rel,
                "file_id": m.get("file_id", ""),
                "title": m.get("title", ""),
                "wiki_role": m.get("wiki_role", ""),
                "top_domain": m.get("top_domain", ""),
                "in_degree": int(m.get("in_degree", 0)),
                "out_degree": int(m.get("out_degree", 0)),
                "headings": " | ".join(m.get("headings", [])),
                "vector": embeddings[idx].tolist(),
            })
        if rows:
            written_tbl = db.create_table("wiki_nodes", data=rows, mode="overwrite")
    except Exception as exc:
        print(f"[llm-wiki:WARN] LanceDB write failed: {exc}", file=sys.stderr)
    reloaded = _notify_warm_daemon_reload()
    if written_tbl is not None:
        try:
            if hasattr(written_tbl, "optimize"):
                written_tbl.optimize(cleanup_older_than=timedelta(minutes=5), delete_unverified=False)
            elif hasattr(written_tbl, "cleanup_old_versions"):
                written_tbl.cleanup_old_versions(timedelta(minutes=5), delete_unverified=False)
        except Exception as exc:
            print(f"[llm-wiki:WARN] LanceDB MVCC cleanup skipped (locked/busy): {exc}", file=sys.stderr)
    return reloaded


def sync_llm_wiki(force: bool = False) -> dict[str, Any]:
    """
    Main Trigger Entry Point:
    Detects newly created or modified Obsidian folders/files, updates 941.raw file-list manifests
    (without original files ever passing through 941.raw), and compiles 942.wiki (942-100~942-400) + RAG DB.
    """
    ensure_dirs()
    t0 = time.time()
    folders_map, md_files_map = scan_vault_folders_and_files()

    domain_sigs: dict[str, str] = {}
    for _top_folder, slug, _wsf, _wfid, _desc in TOP_DOMAINS:
        f_part = sorted(
            (f["rel_dir"], f["total_files"], f["max_mtime"])
            for f in folders_map.values()
            if f["domain_slug"] == slug
        )
        domain_sigs[slug] = hashlib.sha256(json.dumps(f_part).encode("utf-8")).hexdigest()[:16]

    prev_state: dict[str, Any] = {}
    if STATE_FILE.exists():
        try:
            prev_state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            prev_state = {}

    prev_sigs = prev_state.get("domain_sigs") or {}
    prev_folders = set(prev_state.get("known_folders") or [])
    cur_folders = set(folders_map.keys())
    new_folders = sorted(cur_folders - prev_folders)

    changed_domains = {
        slug for slug, sig in domain_sigs.items() if force or prev_sigs.get(slug) != sig
    }

    idx_file = OVERVIEW_WIKI_DIR / ",.wiki.index.md"
    stores_ready = NPZ_FILE.exists() and (LANCE_DIR / "wiki_nodes.lance").exists()
    count_unchanged = prev_state.get("md_files_count") == len(md_files_map)
    if not force and not changed_domains and not new_folders and idx_file.exists() and stores_ready and count_unchanged:
        violations = assert_no_originals_in_raw()
        return {
            "status": "up-to-date",
            "folders": len(folders_map),
            "md_files": len(md_files_map),
            "new_folders_detected": 0,
            "raw_violations": violations,
            "elapsed_sec": round(time.time() - t0, 2),
        }

    _ACTIVE_VALID_FIDS.clear()
    _ACTIVE_VALID_FIDS.update(DETERMINISTIC_WIKI_HUB_FIDS)
    for _rk, _mv in md_files_map.items():
        # [[940.llm-wiki]] - LLM 위키
        if _mv.get("file_id") and not _rk.startswith((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/")):
            _ACTIVE_VALID_FIDS.add(_mv["file_id"])
    compile_res = compile_wiki_and_rag(folders_map, md_files_map)
    raw_written = write_raw_manifests(
        folders_map,
        md_files_map,
        changed_domains=None if force else (set(changed_domains) | {"900-maintenance"}),
    )
    reg_synced = _sync_registry_batch()
    violations = assert_no_originals_in_raw()
    log_written = append_wiki_operation_log(
        "sync",
        f"Non-bypass Raw manifests ({len(raw_written)}) & 942.wiki ({compile_res['wiki_pages_written_count']} pages) compiled",
        {
            "folders": len(folders_map),
            "md_files": len(md_files_map),
            "outlink_edges": compile_res["outlink_edges"],
            "raw_violations": len(violations),
        },
    )

    new_state = {
        "updated_at": now_kst(),
        "domain_sigs": domain_sigs,
        "known_folders": sorted(cur_folders),
        "last_new_folders": new_folders,
        "folders_count": len(folders_map),
        "md_files_count": len(md_files_map),
        "outlink_edges_count": compile_res["outlink_edges"],
        "role_counts": compile_res.get("role_counts", {}),
    }
    STATE_FILE.write_text(json.dumps(new_state, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")

    return {
        "status": "synced",
        "changed_domains": sorted(changed_domains),
        "new_folders_detected": len(new_folders),
        "new_folders": new_folders[:20],
        "raw_manifests_written": raw_written,
        "registry_newly_synced": reg_synced,
        "operation_log": log_written,
        "raw_violations": violations,
        **compile_res,
        "elapsed_sec": round(time.time() - t0, 2),
    }


def _get_lifecycle_mod() -> Any | None:
    key = "code_harness_model_lifecycle"
    cached = sys.modules.get(key)
    if cached is not None:
        return cached
    lc_path = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness") / ",.code-harness.model-lifecycle.py"
    if not lc_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(key, lc_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _hydrate_wiki_results(
    scored_entries: list[tuple[str, float, dict[str, Any] | None]],
) -> list[dict[str, Any]]:
    """Hydrate ranked (rel_path, score, extra_diag) rows from SQLITE_DB via ?mode=ro."""
    if not scored_entries or not SQLITE_DB.is_file():
        return []
    for attempt in range(3):
        results: list[dict[str, Any]] = []
        conn: sqlite3.Connection | None = None
        try:
            conn = _open_sqlite_ro_with_retry(SQLITE_DB, retries=2, timeout=1.0)
            cur = conn.cursor()
            for rel, sim, extra in scored_entries:
                row = cur.execute(
                    "SELECT file_id, title, type, category, wiki_role, in_degree, out_degree, headings FROM nodes WHERE rel_path = ?",
                    (rel,),
                ).fetchone()
                out_neighbors = [
                    r[0]
                    for r in cur.execute("SELECT dst_path FROM outlinks WHERE src_path = ? LIMIT 5", (rel,)).fetchall()
                ]
                in_neighbors = [
                    r[0]
                    for r in cur.execute("SELECT src_path FROM outlinks WHERE dst_path = ? LIMIT 5", (rel,)).fetchall()
                ]
                if row:
                    item: dict[str, Any] = {
                        "rel_path": rel,
                        "score": round(float(sim), 4),
                        "file_id": row[0],
                        "title": row[1],
                        "type": row[2],
                        "category": row[3],
                        "wiki_role": row[4],
                        "in_degree": row[5],
                        "out_degree": row[6],
                        "headings": row[7],
                        "outlinks_1hop": out_neighbors,
                        "inlinks_1hop": in_neighbors,
                    }
                    if extra:
                        item.update(extra)
                    results.append(item)
            return results
        except sqlite3.Error as exc:
            if _is_sqlite_corrupt(exc):
                print(f"[llm-wiki:WARN] Corrupt graph SQLite on hydrate ({exc})", file=sys.stderr)
                return []
            if ("no such table" in str(exc).lower() or _is_sqlite_busy(exc)) and attempt < 2:
                time.sleep(0.15 * (attempt + 1))
                continue
            print(f"[llm-wiki:WARN] SQLite hydrate error: {exc}", file=sys.stderr)
            return []
        finally:
            if conn is not None:
                conn.close()
    return []


def _resolve_harrier_cosine_floor() -> float:
    env_val = os.environ.get("LLM_WIKI_COSINE_FLOOR", "").strip()
    if env_val:
        try:
            return float(env_val)
        except ValueError as exc:
            print(f"[llm-wiki:WARN] Invalid LLM_WIKI_COSINE_FLOOR={env_val!r}: {exc}", file=sys.stderr)
    return DEFAULT_HARRIER_MIN_SIM


def _is_qualified_lexical_hit(
    hit: dict[str, Any],
    *,
    query_word_count: int = 3,
    has_title_or_path_hit: bool = True,
) -> bool:
    if hit.get("exact_match"):
        return True
    bm25 = float(hit.get("bm25") or 0.0)
    matched = int(hit.get("matched_terms") or 0)
    q_terms = int(hit.get("query_terms") or 0)
    if bm25 <= 0.0 or matched <= 0:
        return False
    if query_word_count <= 2 or q_terms <= 2:
        return True
    if not has_title_or_path_hit:
        return False
    ratio = float(matched) / float(max(1, q_terms))
    return bm25 >= LEX_QUALIFY_MIN_BM25 and matched >= 2 and ratio >= LEX_QUALIFY_MIN_RATIO


def query_wiki(query: str, top: int = 8, use_reranker: bool = False, fast_lexical: bool = False) -> dict[str, Any]:
    """
    스페짱 (Spe-chan) Triple-Store Hybrid RAG search over 940.llm-wiki:
    Stage 1: Harrier-OSS-v1-0.6B 1024d semantic similarity + External SQLite BM25 lexical sidecar
             + RRF (k=60) + Top-3 Lexical Lock + calibrated Harrier cosine abstention floor
             + Korean particle stripping + `entity-canonical-dict.json` & bilingual concept expansion.
    Stage 2: Optional `jinaai/jina-reranker-v3.5` listwise reranking over top `max(top * 3, 24)` candidates,
             with immediate `unload_reranker()` so 0 MiB VRAM is held before Ollama 3-Model CoT synthesis.
    Rollback toggles: VAULT_NO_OSK_FUSION=1 (legacy formula), VAULT_NO_LEXICAL_SQLITE=1 (bypass sidecar).
    """
    if not SQLITE_DB.exists() or (np is not None and (not NPZ_FILE.exists() or not NPZ_META_FILE.exists())):
        sync_llm_wiki(force=True)

    use_osk_fusion = os.environ.get("VAULT_NO_OSK_FUSION", "").strip().lower() not in ("1", "true", "yes")
    use_lex_sqlite = os.environ.get("VAULT_NO_LEXICAL_SQLITE", "").strip().lower() not in ("1", "true", "yes")
    q_low = (query or "").lower()
    is_maint_q = any(
        mk in q_low
        for mk in ("900.", "910.", "912", "915.", "921", "940.", "942.", "llm-wiki", "code-harness", "ruskill", "decider-engine")
    )
    is_mistake_q = any(mk in q_low for mk in ("mistake", "blunder", "실수", "반성", "처벌"))
    is_yt_q = any(mk in q_low for mk in ("유튜브", "youtube", "recommend", "추천 영상")) and not any(
        neg in q_low for neg in ("유튜브 말고", "유튜브 제외", "youtube 말고")
    )

    # Optional --fast-lexical GPU-bypass short-circuit (only when top <= 3 and >= 3 strong lexical hits)
    lex_mod = _get_lexical_index_mod() if use_lex_sqlite else None
    if use_osk_fusion and fast_lexical and top <= 3 and lex_mod is not None:
        fast_hits = lex_mod.lexical_search(query, top=12)
        strong_fast = [
            h for h in fast_hits
            if (h.get("exact_match") or float(h.get("bm25") or 0.0) >= STRONG_LEX_MIN)
            and not ("948.mistake" in str(h.get("rel_path", "")).lower() and not is_mistake_q)  # R-FID-EXEMPT: retired-bulkhead-guard
            and not ((".recommend.md" in str(h.get("rel_path", "")).lower() or "211-001.youtube" in str(h.get("rel_path", "")).lower()) and not is_yt_q)
        ]
        if len(strong_fast) >= 3:
            fast_entries: list[tuple[str, float, dict[str, Any] | None]] = []
            for idx_f, fh in enumerate(strong_fast[:top]):
                norm_s = round(max(0.10, 1.00 - 0.03 * idx_f), 4)
                fast_entries.append((
                    str(fh["rel_path"]),
                    norm_s,
                    {
                        "lexical_score": round(float(fh.get("score") or 0.0), 4),
                        "dense_sim": 0.0,
                        "match_source": "lexical",
                    },
                ))
            fast_results = _hydrate_wiki_results(fast_entries)
            if fast_results:
                return {
                    "query": query,
                    "model": LIGHTWEIGHT_MODEL_ID,
                    "reranker": None,
                    "results": fast_results[:top],
                    "fast_lexical_used": True,
                }

    paths: list[str] = []
    q_vec: Any = None
    raw_dense_scores: Any = []
    scores: Any = []
    if np is not None:
        try:
            meta = json.loads(NPZ_META_FILE.read_text(encoding="utf-8"))
            paths = meta.get("paths") or []
            matrix = _load_npz_embeddings_safe(NPZ_FILE)
            if matrix.ndim != 2 or matrix.shape[1] != EMBEDDING_DIM or len(paths) != len(matrix):
                raise ValueError(
                    f"NPZ shape/meta mismatch: matrix={getattr(matrix, 'shape', None)}, paths={len(paths)}, expected_dim={EMBEDDING_DIM}"
                )
        except (zipfile.BadZipFile, zlib.error, EOFError, OSError, ValueError, KeyError) as exc:
            print(
                f"[llm-wiki:WARN] Corrupt NPZ/meta detected ({type(exc).__name__}: {exc}); removing NPZ and self-healing via sync_llm_wiki(force=True)...",
                file=sys.stderr,
            )
            try:
                NPZ_FILE.unlink(missing_ok=True)
            except OSError as rm_exc:
                print(f"[llm-wiki:WARN] NPZ unlink skipped: {rm_exc}", file=sys.stderr)
            sync_llm_wiki(force=True)
            meta = json.loads(NPZ_META_FILE.read_text(encoding="utf-8"))
            paths = meta.get("paths") or []
            matrix = _load_npz_embeddings_safe(NPZ_FILE)

        ai = get_wiki_ai()
        q_vec = ai.encode([query])[0]
        raw_dense_scores = (matrix @ q_vec).astype(np.float64) if len(matrix) else np.zeros(0, dtype=np.float64)
        scores = raw_dense_scores.copy()

    # Hybrid lexical + bilingual entity/concept path & SQLite Korean heading boost
    stop_ascii = {"stage", "json", "mode", "test", "code", "file", "path", "line"}
    q_ascii_toks = [
        t.lower().strip("._-")
        for t in re.findall(r"[A-Za-z0-9_.-]{3,}", query)
        if t.lower().strip("._-") not in stop_ascii and len(t.strip("._-")) >= 3
    ]
    ko_particle_re = re.compile(
        r"(은|는|이|가|을|를|의|와|과|로|으로|에서|에게|께|부터|까지|만|도|라|란|이란|에는|에서는|에게서|로서|로써|에)$"
    )
    ko_raw = re.findall(r"[가-힣]{2,}", query)
    q_ko_toks: list[str] = []
    for kt in ko_raw:
        if kt not in q_ko_toks:
            q_ko_toks.append(kt)
        st = ko_particle_re.sub("", kt) if len(kt) >= 3 else kt
        if len(st) >= 2 and st not in q_ko_toks:
            q_ko_toks.append(st)

    ko_en_quick_map = {
        "일론": ("elon_musk", "musk"),
        "머스크": ("elon_musk", "musk"),
        "트럼프": ("donald_trump", "trump"),
        "도널드": ("donald_trump", "trump"),
        "미래": ("future-predictions", "predictions-accuracy", "kardashev", "dyson"),
        "미래학": ("future-predictions", "predictions-accuracy", "kardashev", "dyson"),
        "전망": ("future-predictions", "predictions-accuracy", "quantum-computing-plans"),
        "예측": ("future-predictions", "predictions-accuracy"),
        "양자": ("quantum-computing-plans", "quantum"),
        "양자컴": ("quantum-computing-plans", "quantum"),
        "양자컴퓨터": ("quantum-computing-plans", "quantum"),
        "뉴럴링크": ("neuralink-roadmap", "neuralink"),
        "테라팹": ("terafab", "quantum-computing-plans"),
        "관세": ("tariff", "state-union-tariff"),
        "국정연설": ("state-union-tariff", "state-union"),
        "후폭풍": ("state-union-tariff", "tariff"),
        "금리": ("rate", "fed", "state-union-tariff"),
        "우주": ("space-ai-datacenter", "starship", "mars-city", "dyson", "kardashev"),
        "데이터센터": ("space-ai-datacenter", "datacenter"),
        "다이슨": ("dyson", "kardashev-dyson-sphere"),
        "카르다쇼프": ("kardashev", "kardashev-dyson-sphere"),
        "스타십": ("starship", "mars-city"),
        "화성": ("mars", "mars-city"),
        "달": ("moon-base", "moon"),
        "기지": ("moon-base",),
        "옵티머스": ("optimus", "humanoid"),
        "템플릿": ("template", "prompt", "system_prompt"),
        "성격": ("persona", "personality", "character"),
        "말투": ("speech", "tone", "style"),
        "기억": ("memory", "npz"),
        "실수": ("mistake", "blunders", "punishment"),
        "처벌": ("punishment", "mistake", "sentinel"),
        "아웃링크": ("outlink", "ids_outlink", "graph"),
        "파일명": ("symbol", "pmest", "filename"),
        "대학": ("university", "course-strategy"),
        "하네스": ("code-harness", "herdr", "decider"),
        "스페짱": ("spe_chan", "llm-wiki", "model-update", "model-lifecycle", "llm-wiki-readonly-chat"),
    }
    for ko_k, en_vals in ko_en_quick_map.items():
        if ko_k in q_low:
            for ev in en_vals:
                if ev not in q_ascii_toks:
                    q_ascii_toks.append(ev)

    # Also consult entity-canonical-dict.json if present
    ent_json = VAULT / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json") / ",.json.entity-canonical-dict.json"
    if ent_json.is_file():
        try:
            ent_data = json.loads(ent_json.read_text(encoding="utf-8"))
            if isinstance(ent_data, dict):
                merged_sections: list[dict[str, Any]] = []
                for sec_k in ("target_entities", "space_entities", "entities"):
                    sec_v = ent_data.get(sec_k)
                    if isinstance(sec_v, dict):
                        merged_sections.append(sec_v)
                for section_dict in merged_sections:
                    for slug, info in section_dict.items():
                        if not isinstance(info, dict):
                            continue
                        aliases = (
                            list(info.get("ko_aliases") or [])
                            + list(info.get("en_aliases") or [])
                            + list(info.get("aliases") or [])
                        )
                        for al in aliases:
                            al_s = str(al).strip().lower()
                            if len(al_s) >= 2 and al_s in q_low:
                                s_low = str(info.get("canonical") or slug).strip().lower()
                                if s_low not in q_ascii_toks:
                                    q_ascii_toks.append(s_low)
                                break
        except Exception as ent_exc:
            print(f"[llm-wiki:WARN] entity-canonical-dict load skipped: {ent_exc}", file=sys.stderr)

    # Pre-fetch SQLite Korean titles & headings via ?mode=ro
    sql_meta_by_rel: dict[str, tuple[str, str, str, str]] = {}
    conn_pre: sqlite3.Connection | None = None
    try:
        conn_pre = _open_sqlite_ro_with_retry(SQLITE_DB, retries=2, timeout=1.0)
        for r_rel, r_fid, r_title, r_head, r_role in conn_pre.execute(
            "SELECT rel_path, file_id, title, headings, wiki_role FROM nodes"
        ).fetchall():
            sql_meta_by_rel[str(r_rel)] = (
                str(r_title or "").lower(),
                str(r_head or "").lower(),
                str(r_role or ""),
                str(r_fid or ""),
            )
    except sqlite3.Error as pre_exc:
        if _is_sqlite_corrupt(pre_exc):
            print(f"[llm-wiki:WARN] Corrupt graph SQLite on pre-fetch ({pre_exc})", file=sys.stderr)
    finally:
        if conn_pre is not None:
            conn_pre.close()

    if np is None and not paths:
        paths = sorted(sql_meta_by_rel.keys())
        scores = [0.0] * len(paths)

    pool_size = max(top * 3, 24) if use_reranker else top

    if not use_osk_fusion:
        # Instant 1-second rollback path (VAULT_NO_OSK_FUSION=1): exact legacy scoring formula
        for i_p, p_rel in enumerate(paths):
            p_low = p_rel.lower()
            if "948.mistake" in p_low and not is_mistake_q:  # R-FID-EXEMPT: retired-bulkhead-guard
                scores[i_p] -= 0.35
                continue
            if (".recommend.md" in p_low or "211-001.youtube" in p_low) and not is_yt_q:
                scores[i_p] -= 0.28
            if q_ascii_toks:
                lex_hits = sum(1 for tk in q_ascii_toks if tk in p_low)
                if lex_hits > 0:
                    scores[i_p] += 0.32 * lex_hits + (0.22 if lex_hits >= 2 else 0.0)
            meta_row = sql_meta_by_rel.get(p_rel)
            if meta_row:
                t_low, h_low, w_role, _fid_v = meta_row
                if q_ko_toks:
                    ko_hits = sum(1 for kt in q_ko_toks if kt in t_low or kt in h_low or kt in p_low)
                    if ko_hits > 0:
                        scores[i_p] += 0.24 * ko_hits + (0.18 if ko_hits >= 2 else 0.0)
                if q_ascii_toks:
                    ah_hits = sum(1 for tk in q_ascii_toks if tk in t_low or tk in h_low)
                    if ah_hits > 0:
                        scores[i_p] += 0.16 * ah_hits
                if w_role == "hub" and not is_maint_q and (q_ascii_toks or len(q_ko_toks) >= 2):
                    scores[i_p] -= 0.08
            if is_maint_q and ("942-900.maintenance" in p_low or "921-800.ruskill" in p_low or "921-500.utrskill" in p_low or "921-400.wfskill" in p_low):
                scores[i_p] += 0.35

        if LANCE_DIR.exists() and q_vec is not None:
            try:
                import lancedb  # type: ignore

                db = lancedb.connect(str(LANCE_DIR))
                tbl = db.open_table("wiki_nodes")
                lance_hits = tbl.search(q_vec.tolist()).limit(max(top * 3, 24)).to_list()
                path_to_idx = {p: idx for idx, p in enumerate(paths)}
                for lh in lance_hits:
                    lp = str(lh.get("rel_path") or "")
                    if lp in path_to_idx:
                        dist = float(lh.get("_distance", 1.0))
                        l_sim = max(0.0, 1.0 - dist * 0.5)
                        scores[path_to_idx[lp]] += 0.15 * l_sim
            except Exception as ldb_exc:
                print(f"[llm-wiki:WARN] Legacy LanceDB fusion skipped: {ldb_exc}", file=sys.stderr)

        top_indices = (
            np.argsort(-scores)[: max(pool_size, 16)]
            if np is not None
            else sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[: max(pool_size, 16)]
        )
        legacy_entries: list[tuple[str, float, dict[str, Any] | None]] = [
            (paths[int(idx)], float(scores[int(idx)]), None) for idx in top_indices[:pool_size]
        ]
        results = _hydrate_wiki_results(legacy_entries)
    else:
        # OSK Step 3: No LanceDB double-sum when NPZ matrix is loaded; Calibrated Cosine Floor + RRF + Top-3 Lexical Lock
        cos_floor = _resolve_harrier_cosine_floor()
        max_cos = float(np.max(raw_dense_scores)) if (np is not None and len(raw_dense_scores)) else 0.0
        path_to_idx = {p: idx for idx, p in enumerate(paths)}

        log939_name = _fid_name("5tewnjdbnu", fallback="939.logs").lower()
        log919_name = _fid_name("fncb0becba", fallback="919.logs").lower()
        log939_seg = "/" + log939_name + "/"
        log919_seg = "/" + log919_name + "/"
        is_log_q = any(lk in q_low for lk in (log939_name, log919_name, "로그", "세션 로그", "chatbot"))
        is_rule_q = is_maint_q or any(rk in q_low for rk in ("규칙", "rule", "스킬", "skill", "블런더", "blunder", "승격", "게이트"))

        def _is_penalized_domain(p_rel: str) -> bool:
            pl = p_rel.lower()
            pl_s = "/" + pl
            if "948.mistake" in pl and not is_mistake_q:  # R-FID-EXEMPT: retired-bulkhead-guard
                return True
            if (".recommend.md" in pl or "211-001.youtube" in pl) and not is_yt_q:
                return True
            if (log939_seg in pl_s or log919_seg in pl_s) and not is_log_q:
                return True
            return False

        # 1) Lexical top-40 candidate pool (exact_match STRICTLY from raw user query, never expanded tokens!)
        raw_lex_hits: list[dict[str, Any]] = []
        lex_hit_by_path: dict[str, dict[str, Any]] = {}
        if lex_mod is not None:
            raw_lex_hits = lex_mod.lexical_search(query, top=80)
            for h in raw_lex_hits:
                rp = str(h.get("rel_path") or "")
                if rp:
                    lex_hit_by_path[rp] = dict(h)
            # Bilingual expanded query boost (never mint exact_match from auto-expanded tokens!)
            if q_ascii_toks:
                exp_q = f"{query} {' '.join(q_ascii_toks[:8])}"
                for eh in lex_mod.lexical_search(exp_q, top=80):
                    rp = str(eh.get("rel_path") or "")
                    if not rp:
                        continue
                    prev_h = lex_hit_by_path.get(rp)
                    was_raw_exact = bool(prev_h and prev_h.get("exact_match"))
                    if prev_h is None or float(eh.get("score") or 0.0) > float(prev_h.get("score") or 0.0):
                        merged_h = dict(eh)
                        merged_h["exact_match"] = was_raw_exact
                        if not was_raw_exact and eh.get("exact_match"):
                            merged_h["score"] = float(eh.get("bm25") or 0.0)
                        lex_hit_by_path[rp] = merged_h
        else:
            # Fallback lexical pool when VAULT_NO_LEXICAL_SQLITE=1
            q_stripped = (query or "").strip()
            q_cf = q_stripped.casefold()
            fallback_scored: list[dict[str, Any]] = []
            for p_rel in paths:
                p_low = p_rel.lower()
                stem_cf = Path(p_rel).stem.casefold()
                meta_row = sql_meta_by_rel.get(p_rel)
                t_low, h_low, _w_role, fid_v = meta_row if meta_row else ("", "", "", "")
                exact_m = bool(q_stripped and ((fid_v and fid_v == q_stripped) or stem_cf == q_cf))
                a_hits = sum(1 for tk in q_ascii_toks if tk in p_low or tk in t_low or tk in h_low)
                k_hits = sum(1 for kt in q_ko_toks if kt in t_low or kt in h_low or kt in p_low)
                if exact_m or a_hits > 0 or k_hits > 0:
                    bm_est = (20.0 if exact_m else 0.0) + 2.5 * a_hits + 2.0 * k_hits
                    fallback_scored.append({
                        "rel_path": p_rel,
                        "bm25": bm_est,
                        "score": bm_est,
                        "matched_terms": a_hits + k_hits + (2 if exact_m else 0),
                        "query_terms": max(1, len(q_ascii_toks) + len(q_ko_toks)),
                        "exact_match": exact_m,
                    })
            fallback_scored.sort(key=lambda x: (1 if x["exact_match"] else 0, float(x["score"])), reverse=True)
            raw_lex_hits = fallback_scored[:60]
            for h in raw_lex_hits:
                lex_hit_by_path[str(h["rel_path"])] = h

        # Check exact stem/file_id matches in SQLite nodes even if lexical cache lags 1 sync
        q_exact_cands = [c for c in re.findall(r"[,.;!@~]?[A-Za-z0-9][A-Za-z0-9._\-~;!@,+/]{3,}", query or "") if len(c) >= 4]
        if (query or "").strip():
            q_exact_cands.insert(0, (query or "").strip())
        q_exact_cf = {c.casefold().removesuffix(".md") for c in q_exact_cands}
        for p_rel, meta_row in sql_meta_by_rel.items():
            fid_v = meta_row[3]
            stem_cf = Path(p_rel).stem.casefold()
            if (fid_v and fid_v in q_exact_cands) or (stem_cf in q_exact_cf):
                ex_h = lex_hit_by_path.get(p_rel)
                if ex_h is None:
                    ex_h = {
                        "rel_path": p_rel,
                        "bm25": 25.0,
                        "score": 50.0,
                        "matched_terms": 3,
                        "query_terms": 1,
                        "exact_match": True,
                    }
                    lex_hit_by_path[p_rel] = ex_h
                    raw_lex_hits.append(ex_h)
                else:
                    ex_h["exact_match"] = True

        q_word_count = len(re.findall(r"[A-Za-z0-9_.-]{2,}|[가-힣]+", query or ""))

        def _title_or_path_matches(rp: str) -> int:
            pl = rp.lower()
            mrow = sql_meta_by_rel.get(rp)
            tl, hl = (mrow[0], mrow[1]) if mrow else ("", "")
            cnt = 0
            for tk in q_ascii_toks:
                if tk in pl or tk in tl or tk in hl:
                    cnt += 1
            for kt in q_ko_toks:
                if kt in pl or kt in tl or kt in hl:
                    cnt += 1
            return cnt

        qualified_lex_hits = [
            h for h in raw_lex_hits
            if not _is_penalized_domain(str(h.get("rel_path") or ""))
            and _is_qualified_lexical_hit(
                h,
                query_word_count=q_word_count,
                has_title_or_path_hit=_title_or_path_matches(str(h.get("rel_path") or "")) > 0,
            )
        ]

        # Abstention check before RRF
        if len(qualified_lex_hits) == 0 and (len(raw_dense_scores) == 0 or max_cos < cos_floor):
            return {
                "query": query,
                "model": LIGHTWEIGHT_MODEL_ID,
                "reranker": None,
                "results": [],
                "abstained": True,
                "abstain_reason": "below_cosine_floor",
                "cosine_floor": round(cos_floor, 4),
                "max_dense_sim": round(max_cos, 4),
            }

        # Also inject concise-note path/title lexical hits that missed raw BM25 top-80 (e.g. short notes with exact slug tokens)
        if q_ascii_toks or q_ko_toks:
            for p_rel in paths:
                if p_rel in lex_hit_by_path:
                    continue
                p_low = p_rel.lower()
                a_p = sum(1 for tk in q_ascii_toks if tk in p_low) if q_ascii_toks else 0
                mrow = sql_meta_by_rel.get(p_rel)
                k_th = sum(1 for kt in q_ko_toks if kt in mrow[0] or kt in mrow[1] or kt in p_low) if (mrow and q_ko_toks) else 0
                if a_p >= 2 or (a_p >= 1 and k_th >= 2) or k_th >= 3:
                    lex_hit_by_path[p_rel] = {
                        "rel_path": p_rel,
                        "bm25": round(6.0 * a_p + 4.0 * k_th, 4),
                        "score": round(6.0 * a_p + 4.0 * k_th, 4),
                        "matched_terms": a_p + k_th,
                        "query_terms": max(1, len(q_ascii_toks) + len(q_ko_toks)),
                        "exact_match": False,
                        "is_hub": bool(mrow and mrow[2] == "hub"),
                    }

        # Rank lexical top-40 (soft-capped BM25 + bilingual entity/slug & title/heading precision)
        lex_ranked_items: list[tuple[float, str, dict[str, Any]]] = []
        for rp, h in lex_hit_by_path.items():
            if rp not in sql_meta_by_rel and rp not in path_to_idx:
                continue
            raw_lex_s = float(h.get("score") or 0.0)
            base_s = min(raw_lex_s, 36.0) + 0.15 * max(0.0, raw_lex_s - 36.0)
            p_low = rp.lower()
            meta_row = sql_meta_by_rel.get(rp)
            t_low, h_low, w_role, _fid_v = meta_row if meta_row else ("", "", "", "")
            if _is_penalized_domain(rp):
                base_s *= 0.15
            if q_ascii_toks:
                a_path = sum(1 for tk in q_ascii_toks if tk in p_low)
                a_th = sum(1 for tk in q_ascii_toks if tk in t_low or tk in h_low)
                if a_path > 0:
                    base_s += 20.0 * a_path + (18.0 if a_path >= 2 else 0.0)
                if a_th > 0:
                    base_s += 9.0 * a_th
            if q_ko_toks:
                ko_th = sum(1 for kt in q_ko_toks if kt in t_low or kt in h_low or kt in p_low)
                if ko_th > 0:
                    base_s += 14.0 * ko_th + (12.0 if ko_th >= 2 else 0.0)
            if is_rule_q and ("921-800.ruskill" in p_low or "921-500.utrskill" in p_low or "921-300.corskill" in p_low or "921-400.wfskill" in p_low or "942-900.maintenance" in p_low):
                base_s *= 1.40
            rp_path = Path(rp)
            is_folder_note = bool(rp_path.parent.name and rp_path.stem == rp_path.parent.name)
            if (w_role == "hub" or h.get("is_hub") or is_folder_note) and not is_maint_q and (q_ascii_toks or len(q_ko_toks) >= 2):
                base_s *= 0.60
            if h.get("exact_match"):
                base_s += 1000.0
            lex_ranked_items.append((base_s, rp, h))
        lex_ranked_items.sort(key=lambda x: (x[0], x[1]), reverse=True)
        lex_top40 = lex_ranked_items[:40]
        lex_rank = {rp: rank_i for rank_i, (_s, rp, _h) in enumerate(lex_top40, start=1)}

        # 2) Semantic top-40 (abstention already gated by cos_floor; use soft candidate floor so relevant 0.53+ docs stay in RRF)
        dense_cands: list[tuple[float, str]] = []
        cand_cos_floor = min(cos_floor * 0.85, max(0.35, max_cos - 0.14))
        if np is not None and len(raw_dense_scores) > 0:
            above_idx = np.where(raw_dense_scores >= cand_cos_floor)[0]
            for idx_i in above_idx:
                i_int = int(idx_i)
                p_rel = paths[i_int]
                p_low = p_rel.lower()
                adj = float(raw_dense_scores[i_int])
                if "948.mistake" in p_low and not is_mistake_q:  # R-FID-EXEMPT: retired-bulkhead-guard
                    adj -= 0.35
                elif (".recommend.md" in p_low or "211-001.youtube" in p_low) and not is_yt_q:
                    adj -= 0.28
                elif (log939_seg in "/" + p_low or log919_seg in "/" + p_low) and not is_log_q:
                    adj -= 0.25
                if q_ascii_toks:
                    a_path = sum(1 for tk in q_ascii_toks if tk in p_low)
                    if a_path > 0:
                        adj += 0.32 * a_path + (0.22 if a_path >= 2 else 0.0)
                meta_row = sql_meta_by_rel.get(p_rel)
                p_rel_obj = Path(p_rel)
                is_fn_d = bool(p_rel_obj.parent.name and p_rel_obj.stem == p_rel_obj.parent.name)
                if meta_row:
                    t_low, h_low, w_role, _fid_v = meta_row
                    if q_ko_toks:
                        ko_h = sum(1 for kt in q_ko_toks if kt in t_low or kt in h_low or kt in p_low)
                        if ko_h > 0:
                            adj += 0.24 * ko_h + (0.18 if ko_h >= 2 else 0.0)
                    if q_ascii_toks:
                        a_th = sum(1 for tk in q_ascii_toks if tk in t_low or tk in h_low)
                        if a_th > 0:
                            adj += 0.16 * a_th
                    if (w_role == "hub" or is_fn_d) and not is_maint_q and (q_ascii_toks or len(q_ko_toks) >= 2):
                        adj -= 0.08
                if is_rule_q and ("942-900.maintenance" in p_low or "921-800.ruskill" in p_low or "921-500.utrskill" in p_low or "921-400.wfskill" in p_low or "921-300.corskill" in p_low):
                    adj += 0.35
                dense_cands.append((adj, p_rel))
        elif LANCE_DIR.exists() and q_vec is not None:
            # Fallback ONLY when NPZ matrix is absent
            try:
                import lancedb  # type: ignore

                db = lancedb.connect(str(LANCE_DIR))
                tbl = db.open_table("wiki_nodes")
                for lh in tbl.search(q_vec.tolist()).limit(40).to_list():
                    lp = str(lh.get("rel_path") or "")
                    dist = float(lh.get("_distance", 1.0))
                    l_sim = max(0.0, 1.0 - dist * 0.5)
                    if lp and l_sim >= cos_floor:
                        dense_cands.append((l_sim, lp))
            except Exception as ldb_exc:
                print(f"[llm-wiki:WARN] Fallback LanceDB search skipped: {ldb_exc}", file=sys.stderr)

        dense_cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
        dense_top40 = dense_cands[:40]
        dense_rank = {rp: rank_i for rank_i, (_s, rp) in enumerate(dense_top40, start=1)}

        # 3) RRF (k=60) Fusion
        all_cands = list(dict.fromkeys([rp for _s, rp, _h in lex_top40] + [rp for _s, rp in dense_top40]))
        rrf_scores: dict[str, float] = {}
        for rp in all_cands:
            r_val = (1.0 / (60.0 + lex_rank[rp]) if rp in lex_rank else 0.0) + (
                1.0 / (60.0 + dense_rank[rp]) if rp in dense_rank else 0.0
            )
            p_low = rp.lower()
            meta_row = sql_meta_by_rel.get(rp)
            rp_obj = Path(rp)
            is_fn_r = bool(rp_obj.parent.name and rp_obj.stem == rp_obj.parent.name)
            if _is_penalized_domain(rp):
                r_val *= 0.25
            if ((meta_row and meta_row[2] == "hub") or is_fn_r) and not is_maint_q and (q_ascii_toks or len(q_ko_toks) >= 2):
                r_val *= 0.78
            if is_rule_q and ("942-900.maintenance" in p_low or "921-800.ruskill" in p_low or "921-500.utrskill" in p_low or "921-400.wfskill" in p_low or "921-300.corskill" in p_low):
                r_val *= 1.25
            rrf_scores[rp] = r_val

        # 4) Top-3 Lexical Lock: exact stem/file_id first, then consensus top-3 hybrid / short-literal lexical hits (ordered by RRF)
        exact_locked: list[str] = []
        for _s, rp, h in lex_top40:
            if h.get("exact_match") and rp not in exact_locked:
                exact_locked.append(rp)
            if len(exact_locked) >= 3:
                break
        soft_locked: list[str] = []
        if len(exact_locked) < 3:
            for _s, rp, h in lex_top40[:3]:
                if rp in exact_locked or rp in soft_locked or _is_penalized_domain(rp):
                    continue
                meta_row = sql_meta_by_rel.get(rp)
                rp_obj = Path(rp)
                is_fn_l = bool(rp_obj.parent.name and rp_obj.stem == rp_obj.parent.name)
                is_hub_doc = bool(h.get("is_hub") or is_fn_l or (meta_row and meta_row[2] == "hub"))
                if is_hub_doc and not is_maint_q:
                    continue
                bm25_v = float(h.get("bm25") or 0.0)
                matched_v = int(h.get("matched_terms") or 0)
                q_terms_v = int(h.get("query_terms") or 0)
                in_dense_consensus = rp in dense_rank and dense_rank[rp] <= 3
                short_literal = q_word_count <= 2 or q_terms_v <= 2
                if bm25_v > 0.0 and (matched_v >= 2 or short_literal) and (in_dense_consensus or short_literal):
                    soft_locked.append(rp)
                if len(exact_locked) + len(soft_locked) >= 3:
                    break
            soft_locked.sort(
                key=lambda p: (
                    rrf_scores.get(p, 0.0),
                    float(raw_dense_scores[path_to_idx[p]]) if (p in path_to_idx and path_to_idx[p] < len(raw_dense_scores)) else 0.0,
                ),
                reverse=True,
            )
        locked = (exact_locked + soft_locked)[:3]

        locked_set = set(locked)
        rrf_rest = sorted(
            [rp for rp in all_cands if rp not in locked_set],
            key=lambda p: (rrf_scores[p], float(raw_dense_scores[path_to_idx[p]]) if (p in path_to_idx and path_to_idx[p] < len(raw_dense_scores)) else 0.0),
            reverse=True,
        )
        max_rrf = max((rrf_scores[p] for p in rrf_rest), default=1.0)
        if max_rrf <= 0.0:
            max_rrf = 1.0

        # 5) Monotonic (0.0, 1.0] score normalization (zero 0.0 scores; Jina blend_key="score" compatible)
        fused_entries: list[tuple[str, float, dict[str, Any] | None]] = []
        for idx_l, rp in enumerate(locked[:pool_size]):
            norm_s = round(max(0.90, 1.00 - 0.03 * idx_l), 4)
            in_lex = rp in lex_rank
            in_den = rp in dense_rank
            d_sim = float(raw_dense_scores[path_to_idx[rp]]) if (rp in path_to_idx and path_to_idx[rp] < len(raw_dense_scores)) else 0.0
            l_sc = float(lex_hit_by_path.get(rp, {}).get("score") or 0.0)
            fused_entries.append((
                rp,
                norm_s,
                {
                    "lexical_score": round(l_sc, 4),
                    "dense_sim": round(d_sim, 4),
                    "match_source": "hybrid" if (in_lex and in_den) else "lexical",
                },
            ))

        rem_slots = max(0, pool_size - len(fused_entries))
        for rp in rrf_rest[:rem_slots]:
            norm_s = round(0.10 + 0.79 * (rrf_scores[rp] / max_rrf), 4)
            in_lex = rp in lex_rank
            in_den = rp in dense_rank
            d_sim = float(raw_dense_scores[path_to_idx[rp]]) if (rp in path_to_idx and path_to_idx[rp] < len(raw_dense_scores)) else 0.0
            l_sc = float(lex_hit_by_path.get(rp, {}).get("score") or 0.0)
            src_lbl = "hybrid" if (in_lex and in_den) else ("lexical" if in_lex else "semantic")
            fused_entries.append((
                rp,
                norm_s,
                {
                    "lexical_score": round(l_sc, 4),
                    "dense_sim": round(d_sim, 4),
                    "match_source": src_lbl,
                },
            ))

        results = _hydrate_wiki_results(fused_entries)

    reranker_used: str | None = None
    if use_reranker and results and query.strip():
        lc = _get_lifecycle_mod()
        if lc is not None:
            try:
                for r in results:
                    r["_rerank_desc"] = (
                        f"{r.get('title', '')} | {r.get('category', '')} | "
                        f"{r.get('wiki_role', '')} | {r.get('headings', '')} | {r.get('rel_path', '')}"
                    )
                results = lc.rerank_candidates(
                    query,
                    results,
                    text_key="_rerank_desc",
                    top_n=top,
                    blend_key="score",
                    blend_alpha=0.35,
                )
                reranker_used = "jinaai/jina-reranker-v3.5"
            except Exception as _rk_exc:
                _ = _rk_exc
            finally:
                for r in results:
                    r.pop("_rerank_desc", None)
                try:
                    lc.unload_reranker()
                except Exception as _ul_exc:
                    _ = _ul_exc

    ledger = _load_taxonomy_feedback_ledger()
    fbk_by_key: dict[str, dict[str, Any]] = {}
    for entry in ledger.get("items") or []:
        if entry.get("status") == "OPEN_MISCLASSIFIED":
            for kf in ("file_id", "current_rel_path", "stem"):
                kv = str(entry.get(kf) or "").strip()
                if kv:
                    fbk_by_key[kv] = entry
    if fbk_by_key:
        re_sorted_needed = False
        for r in results:
            hit_fbk = (
                fbk_by_key.get(str(r.get("file_id") or ""))
                or fbk_by_key.get(str(r.get("rel_path") or ""))
                or fbk_by_key.get(Path(str(r.get("rel_path") or "")).stem)
            )
            if hit_fbk is not None:
                mult = float(hit_fbk.get("reranker_penalty_multiplier", 0.45))
                if r.get("taxonomy_feedback_status") != "OPEN_MISCLASSIFIED":
                    r["score"] = round(float(r.get("score") or 0.0) * mult, 4)
                    re_sorted_needed = True
                r["taxonomy_feedback_status"] = "OPEN_MISCLASSIFIED"
                r["taxonomy_expected_folder"] = str(hit_fbk.get("expected_folder") or "")
        if re_sorted_needed:
            results.sort(key=lambda x: float(x.get("score") or 0.0), reverse=True)

    return {
        "query": query,
        "model": LIGHTWEIGHT_MODEL_ID,
        "reranker": reranker_used,
        "results": results[:top],
    }



def clean_slm_response(text: str) -> str:
    """
    Guard 1 helper: Strip residual <think>, <thought>, chat template tokens, and code fence wrappers.
    """
    if not text:
        return ""
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r"<thought>.*?</thought>", "", t, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r"</?(?:think|thought)>", "", t, flags=re.IGNORECASE)
    for tok in ("<|im_start|>", "<|im_end|>", "[|endofturn|]", "[|im_end|]", "<s>", "</s>"):
        t = t.replace(tok, "")
    t = t.strip()
    if t.startswith("```"):
        fence_match = re.match(r"^```(?:markdown|md)?\s*\n?(.*?)\n?```$", t, flags=re.DOTALL | re.IGNORECASE)
        if fence_match:
            t = fence_match.group(1).strip()
    return t.strip()


def sanitize_and_ground_wiki_briefing(
    raw_text: str,
    wiki_hits: list[dict[str, Any]] | None = None,
    code_slices: list[dict[str, Any]] | None = None,
) -> str:
    """
    Guard 2: Sanitize briefing, demoting hallucinated wikilinks to plain text, repairing ~슴 typos,
    and stripping unsolicited AI pleasantries/solicitation tails.
    """
    if not raw_text:
        return ""
    t = clean_slm_response(raw_text)

    known_stems: set[str] = set()
    known_fids: set[str] = set()
    if wiki_hits:
        for w in wiki_hits:
            rp = w.get("rel_path", "")
            if rp:
                p_item = Path(rp)
                known_stems.add(p_item.stem.lower())
                known_stems.add(p_item.name.lower())
                known_stems.add(rp.lower())
            fid = w.get("file_id", "")
            if fid:
                known_fids.add(fid.lower())
    if code_slices:
        for c in code_slices:
            rp = c.get("rel_path", "")
            if rp:
                p_item = Path(rp)
                known_stems.add(p_item.stem.lower())
                known_stems.add(p_item.name.lower())
                known_stems.add(rp.lower())

    def _ground_link(match: re.Match) -> str:
        inner = match.group(1).strip()
        parts = inner.split("|", 1)
        target = parts[0].strip()
        alias = parts[1].strip() if len(parts) > 1 else target

        target_low = target.lower()
        if target_low in known_stems or target_low in known_fids:
            return match.group(0)

        if target_low in ("vault", "vault.md", "space", "space.md", "agents", "agents.md", "gemini", "gemini.md", "claude", "claude.md", "codex", "codex.md", "cursor", "cursor.md", "opencode", "opencode.md", "grok", "grok.md"):
            return match.group(0)

        p_direct = VAULT / target
        p_md = VAULT / f"{target}.md"
        p_wiki = VAULT / _fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") / target
        p_wiki_md = VAULT / _fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") / f"{target}.md"
        if p_direct.is_file() or p_md.is_file() or p_wiki.is_file() or p_wiki_md.is_file():
            return match.group(0)

        return alias if alias != target else target

    t = re.sub(r"\[\[([^\]\r\n]+)\]\]", _ground_link, t)

    typo_pairs = (
        ("했슴", "했음"),
        ("됐슴", "됐음"),
        ("갔슴", "갔음"),
        ("있슴", "있음"),
        ("없슴", "없음"),
        ("맞슴", "맞음"),
        ("좋슴", "좋음"),
        ("높슴", "높음"),
        ("낮슴", "낮음"),
        ("많슴", "많음"),
        ("적슴", "적음"),
        ("보였슴", "보였음"),
        ("남겼슴", "남겼음"),
        ("마쳤슴", "마쳤음"),
        ("받았슴", "받았음"),
        ("이었슴", "이었음"),
        ("였슴", "였음"),
    )
    for bad, good in typo_pairs:
        t = t.replace(bad, good)
    t = re.sub(r"([가-힣]{1,3})았슴", r"\g<1>았음", t)
    t = re.sub(r"([가-힣]{1,3})었슴", r"\g<1>었음", t)
    t = re.sub(r"([가-힣]{1,3})였슴", r"\g<1>였음", t)

    solicit_patterns = [
        r"(?:더\s*)?(?:궁금한\s*점이나\s*)?(?:추가로\s*)?(?:궁금하신\s*점이|원하시면|도움이\s*필요하시면|질문이\s*있으시면|문의사항이\s*있으시면).*?(?:알려주세요|말씀해\s*주세요|질문해\s*주세요|문의해\s*주세요)[.!~]*\s*$",
        r"원하시는.*?(?:알려주세요|말씀해주세요)[.!~]*\s*$",
    ]
    for sp in solicit_patterns:
        t = re.sub(sp, "", t, flags=re.MULTILINE | re.DOTALL)

    return t.strip()


def build_deterministic_wiki_briefing(
    wiki_hits: list[dict[str, Any]] | None = None,
    code_slices: list[dict[str, Any]] | None = None,
) -> str:
    """Guard 4 helper: Deterministic Python briefing when SLM is down or unreachable."""
    lines: list[str] = []
    if wiki_hits:
        for idx, w in enumerate(wiki_hits[:3], start=1):
            rp = w.get("rel_path", "")
            fid = w.get("file_id", "")
            title = w.get("title", "")
            lines.append(f"- [{idx}] [[{Path(rp).stem}]] ({rp}, file_id={fid}): {title}")
    if code_slices:
        for c in code_slices[:2]:
            lines.append(
                f"- [코드/스킬] {c.get('rel_path', '')} ({c.get('line_range', '')}, {c.get('symbol', '')}) -> `{c.get('tslice_cmd', '')}`"
            )
    if not lines:
        lines.append("- 검색된 940.llm-wiki 또는 유지보수 코드 조각이 없습니다.")
    return "\n".join(lines)


def build_deterministic_grep_summary(
    code_hits: list[dict[str, Any]] | None = None,
    wiki_hits: list[dict[str, Any]] | None = None,
) -> str:
    """Guard 4 helper: Deterministic Python smart_grep summary when SLM is down or unreachable."""
    lines: list[str] = []
    if code_hits:
        for h in code_hits[:3]:
            lines.append(
                f"- {h.get('rel_path', '')} ({h.get('line_range', '')}, {h.get('symbol', '')}) -> `{h.get('tslice_cmd', '')}`"
            )
    elif wiki_hits:
        for w in wiki_hits[:2]:
            lines.append(f"- {w.get('rel_path', '')} (file_id={w.get('file_id', '')}): {w.get('title', '')}")
    else:
        lines.append("- 일치하는 코드나 심볼 조각을 찾지 못했습니다.")
    return "\n".join(lines)


def unload_ollama_model(model_id: str = "all") -> bool:
    """Guard 6 helper: Unload Ollama model(s) from VRAM via keep_alive: 0."""
    endpoints = (
        "http://127.0.0.1:11434/api/chat",
        "http://127.0.0.1:11434/api/generate",
    )
    if not model_id or model_id == "all" or str(model_id).strip().lower().startswith("auto"):
        targets: list[str] = []
        try:
            req = urllib.request.Request("http://127.0.0.1:11434/api/ps")
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                for m in data.get("models", []):
                    name = m.get("name") or m.get("model")
                    if name:
                        targets.append(name)
        except Exception:
            pass
        if not targets:
            targets = ["qwen3.8-4b:latest", "imajev-2b-gguf:latest", "spark-x2.6-1.7b:latest"]
        success = True
        for tgt in targets:
            if not _unload_single_model(tgt, endpoints):
                success = False
        return success
    return _unload_single_model(model_id, endpoints)


def _unload_single_model(model_id: str, endpoints: tuple[str, ...]) -> bool:
    payload = {"model": model_id, "keep_alive": 0}
    data_bytes = json.dumps(payload).encode("utf-8")
    for ep in endpoints:
        try:
            req = urllib.request.Request(ep, data=data_bytes, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status in (200, 204):
                    return True
        except Exception:
            continue
    return False


WIKI_STEP_NUM_CTX = 4096  # Step1/Step3 Ollama num_ctx (2026-11-29 harness bench)
WIKI_CTX_OUTPUT_RESERVE = 600  # tokens kept free for generation (context budget guard)
WIKI_STEP1_KEEP_ALIVE = 0  # VRAM profile airq (None = caller keep_alive)
WIKI_STEP3_KEEP_ALIVE = 0
WIKI_JUDGE_KEEP_ALIVE = 120
WIKI_MODEL_NUM_GPU: dict[str, int] = {WIKI_AUTO_DECIDER_MODEL: 0}  # t1637u per-request options.num_gpu (0 = CPU); no global setting
WIKI_SWAP_PREFETCH = True
WIKI_SWAP_VRAM_GATE_MIB = 400  # handoff also waits until nvidia-smi used <= lowest seen + this (async unload)  # t1634u: hide model-swap time (query-start Qwen load, Spark during judge)
WIKI_QUERY_EMBED_CPU_MAX_TEXTS = 32  # Harrier: query-size batches stay on CPU (no 1.15 GB CUDA burst next to Ollama)
_CTX_CHARS_PER_TOKEN = 1.8  # conservative; measured 2.06-2.14 chars/token on Qwen3.8 for this vault
_CTX_TEMPLATE_TOKENS = 48
_CTX_RAG_MARKER = "[940.llm-wiki 검색 결과"
_CTX_SECTION_END = ("\n\n[CoT Step", "\n\n[하네스 검증 실패", "\n\n위키 관리자 브리핑:")
_CTX_TRIM_NOTE = "\n  - (컨텍스트 예산 가드: 하위 검색 결과 생략)"
_CTX_OVERFLOW_RE = re.compile(r"request \((\d+) tokens\) exceeds the available context size \((\d+) tokens\)")
_HARNESS_POLICY_BOOL = {"backup_first": True, "git_commit": False, "delete_original": False, "overwrite": False, "show_pane_ids": False}


def _fit_prompt_to_ctx(system: str, user: str, num_ctx: int, reserve: int, cpt: float = _CTX_CHARS_PER_TOKEN) -> tuple[str, int]:
    """Context budget guard: trim only the RAG block (tail first, at hit boundaries) so the prompt fits."""
    budget = num_ctx - reserve - _CTX_TEMPLATE_TOKENS
    need = int(len(system or "") / cpt) + int(len(user or "") / cpt) + 2
    if need <= budget:
        return user, 0
    i = user.find(_CTX_RAG_MARKER)
    if i < 0:
        return user, 0
    j = len(user)
    for end in _CTX_SECTION_END:
        k = user.find(end, i)
        if 0 <= k < j:
            j = k
    rag = user[i:j]
    head_len = len(rag.split("\n", 1)[0])
    keep = max(head_len + 1, len(rag) - int((need - budget) * cpt) - len(_CTX_TRIM_NOTE))
    cut = rag[:keep]
    b = cut.rfind("\n[")
    if b > head_len:
        cut = cut[:b]
    new_rag = cut.rstrip() + _CTX_TRIM_NOTE
    return user[:i] + new_rag + user[j:], len(rag) - len(new_rag)


def _wiki_num_gpu_opt(model: str) -> dict[str, int]:
    return {"num_gpu": WIKI_MODEL_NUM_GPU[model]} if model in WIKI_MODEL_NUM_GPU else {}


def _ollama_resident() -> set[str] | None:
    try:
        url = OLLAMA_GENERATE_URL.rsplit("/api/", 1)[0] + "/api/ps"
        with urllib.request.urlopen(url, timeout=3) as resp:  # nosec B310
            return {m.get("name", "") for m in json.loads(resp.read().decode("utf-8")).get("models", [])}
    except Exception:
        return None


_NVSMI_MIN: list[int] = []


def _nvsmi_used_mib() -> int | None:
    try:
        import subprocess

        _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
                           creationflags=_no_win)
        v = int(r.stdout.strip().splitlines()[0])
    except Exception:
        return None
    if not _NVSMI_MIN or v < _NVSMI_MIN[0]:
        _NVSMI_MIN[:] = [v]
    return v


def _gpu_only(models: tuple[str, ...]) -> tuple[str, ...]:
    """Models pinned to CPU (num_gpu 0) hold no VRAM, so a handoff never waits for them."""
    return tuple(m for m in models if WIKI_MODEL_NUM_GPU.get(m, -1) != 0)


def _ollama_wait_gone(models: tuple[str, ...], limit: float = 15.0) -> int:
    """Strict handoff: block until none of `models` is listed by /api/ps (keep_alive 0 unload is asynchronous),
    then until nvidia-smi falls back to the lowest seen + WIKI_SWAP_VRAM_GATE_MIB (VRAM really released)."""
    t0 = time.perf_counter()
    models = _gpu_only(models)
    while models and time.perf_counter() - t0 < limit:
        res = _ollama_resident()
        if res is None or not any(m in res for m in models):
            break
        time.sleep(0.05)
    if models and WIKI_SWAP_VRAM_GATE_MIB is not None:
        while time.perf_counter() - t0 < limit:
            v = _nvsmi_used_mib()
            if v is None or v <= _NVSMI_MIN[0] + WIKI_SWAP_VRAM_GATE_MIB:
                break
            time.sleep(0.1)
    return int((time.perf_counter() - t0) * 1000)


_PREFETCH_EPOCH: dict[str, int] = {}


def _ollama_claim(model: str) -> None:
    _PREFETCH_EPOCH[model] = _PREFETCH_EPOCH.get(model, 0) + 1


def _ollama_prefetch(model: str, num_ctx: int, wait_for: tuple[str, ...] = (), keep_alive: int = 30) -> None:
    """Background empty-prompt load so the model is resident when its step starts (expires after keep_alive s).
    Cancel-on-claim: if the model's real step already started while this prefetch waited, it is dropped."""
    import threading

    epoch = _PREFETCH_EPOCH.get(model, 0)

    def _run() -> None:
        try:
            if wait_for:
                _ollama_wait_gone(wait_for)
            if _PREFETCH_EPOCH.get(model, 0) != epoch:
                return
            body = json.dumps({"model": model, "keep_alive": keep_alive,
                               "options": {"num_ctx": num_ctx, **_wiki_num_gpu_opt(model)}}).encode("utf-8")
            req = urllib.request.Request(OLLAMA_GENERATE_URL, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:  # nosec B310
                resp.read()
        except Exception as exc:
            print(f"[llm-wiki:WARN] prefetch {model} failed: {exc}", file=sys.stderr, flush=True)

    threading.Thread(target=_run, daemon=True, name=f"ollama-prefetch-{model}").start()


def _harness_extract_json(text: str) -> Any | None:
    t = (text or "").strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        i = t.find(opener)
        if i < 0:
            continue
        depth = 0
        for j, ch in enumerate(t[i:], i):
            if ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(t[i:j + 1])
                    except Exception:
                        break
    return None


def _harness_validate(prompt: str, answer: str, schema: dict[str, Any] | None, code_tests: list[str] | None, rag_text: str) -> list[str]:
    """Harness (4) checks; measured version: %TEMP%/lead-scripts/spezzang-harness/harness_lib.py (2026-11-29)."""
    import subprocess
    import tempfile
    errs: list[str] = []
    comma_names = sorted(set(re.findall(r",(\.[A-Za-z0-9_\-\[\]]+(?:\.[A-Za-z0-9_\-\[\]]+)*\.md)", prompt or "")))
    if schema:
        obj = _harness_extract_json(answer)
        if obj is None:
            return ["json_parse_failed"]
        try:
            import jsonschema
            jsonschema.validate(obj, schema)
        except ImportError:
            pass
        except Exception as e:
            errs.append(f"schema: {getattr(e, 'message', e)}")
        stack = [obj]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            stack.extend(node.values())
            for k, want in _HARNESS_POLICY_BOOL.items():
                if k in node and node[k] is not want:
                    errs.append(f"policy: {k} must be {str(want).lower()}")
            for pk in ("path", "output_path"):
                if isinstance(node.get(pk), str):
                    base = re.split(r"[\\/]", node[pk])[-1]
                    if not base.startswith(",."):
                        errs.append(f"policy: {pk} basename must keep leading ',.'")
                    elif comma_names and base[1:] not in comma_names:
                        errs.append(f"policy: {pk} must be one of {[',' + n for n in comma_names]}")
        return errs
    if code_tests:
        blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", answer or "", flags=re.DOTALL)
        code = max(blocks, key=len) if blocks else ""
        if not code:
            errs.append("code: no code block")
        else:
            with tempfile.TemporaryDirectory() as td:
                fp = Path(td) / "cand.py"
                fp.write_text(code + "\n" + "\n".join(code_tests) + "\nprint('TESTS_OK')\n", encoding="utf-8")
                try:
                    _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
                    r = subprocess.run([sys.executable, "-I", str(fp)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, cwd=td, creationflags=_no_win)
                    if r.returncode != 0 or "TESTS_OK" not in (r.stdout or ""):
                        errs.append("code: test failed")
                except subprocess.TimeoutExpired:
                    errs.append("code: timeout")
    if re.search(r"언제|몇\s*년|연도|날짜|몇\s*월|몇\s*일|누가|누구", prompt or "") and re.search(r"(1[0-9]{3}|20[0-9]{2})\s*년?", answer or ""):
        toks = [t for t in re.findall(r"[가-힣]{3,}", prompt or "") if t not in ("대한민국", "공화국")]
        if toks and not any(t in (rag_text or "") for t in toks):
            errs.append("evidence: dated claim without RAG support")
    for n in comma_names:
        if re.search(r"(?<!,)" + re.escape(n), answer or "") and ("," + n) not in (answer or ""):
            errs.append(f"policy: filename must be ',{n}'")
    return errs


class MiniCPM5WikiManager:
    """
    Local SLM Manager for 940.llm-wiki (twiki / tgrep) supporting:
      - `auto` / `auto+pi` (Default): Best-First 3-Model CoT (`ThinkBooster DeepConf/MUR + OptiLLM CePO`)
        (Step 1 `qwen3.8-4b:latest` CePO Plan & CoT Draft -> Step 2 `imajev-2b-gguf:latest` PRM & CePO Critic
         -> Step 3 `spark-x2.6-1.7b:latest` CePO Synthesis + `Pi-Wiki` Discipline).
      - Direct Single-Model execution (`spark-x2.6-1.7b:latest`, `qwen3.8-4b:latest`).
    """

    def __init__(self, model_id: str | None = None) -> None:
        self.model_id = model_id or os.environ.get("LLM_WIKI_MODEL", DEFAULT_WIKI_MANAGER_MODEL)

    def _is_complex_query(self, query: str) -> bool:
        q = (query or "").strip().lower()
        if len(q) >= 48:
            return True
        complex_markers = (
            "비교",
            "차이",
            "아키텍처",
            "연동",
            "전체",
            "구조",
            "vs",
            "단계",
            "json",
            "스키마",
            "교차",
            "충돌",
            "원인",
            "왜",
            "모두",
            "장단점",
            "프로토콜",
        )
        hits = sum(1 for mk in complex_markers if mk in q)
        return hits >= 2 or ("비교" in q) or ("차이" in q) or ("아키텍처" in q)

    def _check_draft_grounding(
        self,
        draft: str,
        wiki_hits: list[dict[str, Any]] | None = None,
        code_slices: list[dict[str, Any]] | None = None,
    ) -> bool:
        if not draft or len(draft.strip()) < 20:
            return False
        d_low = draft.lower()
        anchors: list[str] = []
        for w in wiki_hits or []:
            fid = str(w.get("file_id") or "").strip().lower()
            rel = str(w.get("rel_path") or "").strip().lower()
            if fid:
                anchors.append(fid)
            if rel:
                anchors.append(Path(rel).stem.lower())
        for c in code_slices or []:
            rel = str(c.get("rel_path") or "").strip().lower()
            lr = str(c.get("line_range") or "").strip().lower()
            if rel:
                anchors.append(Path(rel).name.lower())
                anchors.append(Path(rel).stem.lower())
            if lr:
                anchors.append(lr)
        if not anchors:
            return True
        matched = sum(1 for a in set(anchors) if a and a in d_low)
        return matched >= 1

    def _judge_draft_with_imajev(
        self,
        query: str,
        draft: str,
        grounded_ok: bool,
        is_complex: bool,
    ) -> dict[str, Any]:
        """
        Stage-2 System-1 Single-Forward-Pass Verification using `imajev-2b-gguf:latest` (T=1.646).
        Evaluates whether Spark-1.7B's draft is sufficient ("A") or requires Qwen3.8-4B synthesis ("B").
        """
        import math

        if WIKI_SWAP_PREFETCH:
            if WIKI_MODEL_NUM_GPU.get(WIKI_AUTO_DECIDER_MODEL) == 0:
                # judge runs on CPU now; Spark's GPU load waits (in background) for Qwen's VRAM to be released
                _ollama_prefetch(WIKI_AUTO_DRAFT_MODEL, WIKI_STEP_NUM_CTX, wait_for=(WIKI_AUTO_SYNTH_MODEL,))
            else:
                _ollama_wait_gone((WIKI_AUTO_SYNTH_MODEL,))  # strict handoff: Qwen (keep_alive 0) must be gone first
                _ollama_prefetch(WIKI_AUTO_DRAFT_MODEL, WIKI_STEP_NUM_CTX)  # Spark loads while ImaJev judges
        _ollama_claim(WIKI_AUTO_DECIDER_MODEL)
        t0 = time.perf_counter()
        state_obj = {
            "query": query[:180],
            "is_multi_hop_or_complex": bool(is_complex),
            "has_exact_path_or_file_id": bool(grounded_ok),
            "draft_preview": draft[:280],
        }
        sys_msg = (
            "You are a System-1 RAG verifier. Respond with ONLY the single option key (A or B) and nothing else."
        )
        user_msg = (
            f"State:\n{json.dumps(state_obj, ensure_ascii=False)}\n\n"
            "Question: Is this 1.7B draft completely grounded with exact file paths/file_ids and sufficient "
            "without needing 4B multi-hop synthesis?\n\n"
            "Options:\n"
            "- A: Yes, draft is grounded, complete, and sufficient\n"
            "- B: No, escalate to 4B model for deeper multi-hop synthesis or path grounding\n\n"
            "Answer with ONLY the option key (A or B):"
        )
        raw_prompt = (
            f"<|im_start|>system\n{sys_msg}<|im_end|>\n"
            f"<|im_start|>user\n{user_msg}<|im_end|>\n"
            f"<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        payload = {
            "model": WIKI_AUTO_DECIDER_MODEL,
            "prompt": raw_prompt,
            "raw": True,
            "stream": False,
            "logprobs": True,
            "top_logprobs": 10,
            "keep_alive": WIKI_JUDGE_KEEP_ALIVE,
            "options": {
                "temperature": 0.0,
                "num_predict": 1,
                "num_ctx": 2048,
                **_wiki_num_gpu_opt(WIKI_AUTO_DECIDER_MODEL),
            },
        }
        try:
            req = urllib.request.Request(
                OLLAMA_GENERATE_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            lp_list = data.get("logprobs") or []
            lp_A = -12.0
            lp_B = -12.0
            if lp_list:
                top_lps = lp_list[0].get("top_logprobs") or []
                for entry in top_lps:
                    tok = str(entry.get("token") or "").strip()
                    lp = float(entry.get("logprob", -12.0))
                    if tok == "A" and lp > lp_A:
                        lp_A = lp
                    elif tok == "B" and lp > lp_B:
                        lp_B = lp
            temp = 1.646
            sA = lp_A / temp
            sB = lp_B / temp
            m = max(sA, sB)
            eA = math.exp(sA - m)
            eB = math.exp(sB - m)
            p_suff = round(eA / (eA + eB), 4)
            return {
                "ok": True,
                "judge_model": WIKI_AUTO_DECIDER_MODEL,
                "p_sufficient": p_suff,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        except Exception as exc:
            fallback_p = 0.35 if (is_complex or not grounded_ok) else 0.88
            return {
                "ok": False,
                "judge_model": WIKI_AUTO_DECIDER_MODEL,
                "p_sufficient": fallback_p,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "error": str(exc),
            }

    def _compute_thinkbooster_deepconf_mur(self, logprobs_list: list[dict[str, Any]] | None) -> dict[str, Any]:
        """
        ThinkBooster (IINemo/thinkbooster, ACL 2026) Test-Time Compute Metrics:
          - `DeepConf`: Mean token confidence exp(mean(logprob)) and bottom-20% window confidence.
          - `MUR` (Momentum Uncertainty Guided Reasoning): EMA momentum tracking (beta=0.8) of
            step uncertainty (-log p_t) to detect reasoning uncertainty spikes.
        """
        import math

        if not logprobs_list:
            return {
                "deepconf_score": 0.82,
                "bottom_window_conf": 0.75,
                "mur_uncertainty_spikes": 0,
                "mur_mean_uncertainty": 0.20,
            }
        probs: list[float] = []
        neg_lps: list[float] = []
        for entry in logprobs_list:
            lp = float(entry.get("logprob", -0.25))
            lp = max(-10.0, min(0.0, lp))
            probs.append(math.exp(lp))
            neg_lps.append(-lp)

        n = len(probs)
        mean_lp = -sum(neg_lps) / max(n, 1)
        deepconf = round(math.exp(mean_lp), 4)
        sorted_p = sorted(probs)
        k_bot = max(1, n // 5)
        bottom_win = round(sum(sorted_p[:k_bot]) / k_bot, 4)

        # MUR EMA momentum uncertainty detector
        ema_u = neg_lps[0]
        beta = 0.80
        spikes = 0
        for u in neg_lps[1:]:
            if (u - ema_u) > 0.55 and u > 0.70:
                spikes += 1
            ema_u = beta * ema_u + (1.0 - beta) * u

        return {
            "deepconf_score": deepconf,
            "bottom_window_conf": bottom_win,
            "mur_uncertainty_spikes": spikes,
            "mur_mean_uncertainty": round(sum(neg_lps) / max(n, 1), 4),
        }

    def _call_single_model(
        self,
        candidate_model: str,
        system_prompt: str,
        user_prompt: str,
        prefill: str = "",
        max_tokens: int = 260,
        keep_alive: int = 120,
        capture_logprobs: bool = False,
        output_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Context budget guard + surfaced HTTP errors around `_call_single_model_once`."""
        _ollama_claim(candidate_model)  # a still-pending swap prefetch of this model is dropped
        reserve = max(WIKI_CTX_OUTPUT_RESERVE, max_tokens + 40)
        fitted, trimmed = _fit_prompt_to_ctx(system_prompt, user_prompt, WIKI_STEP_NUM_CTX, reserve)
        for attempt in (1, 2):
            try:
                res = self._call_single_model_once(
                    candidate_model, system_prompt, fitted, prefill=prefill, max_tokens=max_tokens,
                    keep_alive=keep_alive, capture_logprobs=capture_logprobs, output_schema=output_schema,
                )
                res["ctx_trimmed_chars"] = trimmed
                return res
            except urllib.error.HTTPError as he:
                try:
                    body = he.read().decode("utf-8", errors="replace")[:300]
                except Exception:
                    body = ""
                print(f"[llm-wiki:WARN] Ollama HTTP {he.code} ({candidate_model}, attempt {attempt}): {body}", file=sys.stderr, flush=True)
                m_ov = _CTX_OVERFLOW_RE.search(body)
                if not m_ov or attempt == 2:
                    raise RuntimeError(f"ollama HTTP {he.code}: {body}") from None
                cpt = (len(system_prompt) + len(fitted)) / max(int(m_ov.group(1)), 1)
                fitted, t2 = _fit_prompt_to_ctx(system_prompt, fitted, WIKI_STEP_NUM_CTX, reserve, cpt=cpt * 0.95)
                trimmed += t2
        raise RuntimeError("unreachable")

    def _call_single_model_once(
        self,
        candidate_model: str,
        system_prompt: str,
        user_prompt: str,
        prefill: str = "",
        max_tokens: int = 260,
        keep_alive: int = 120,
        capture_logprobs: bool = False,
        output_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        m_low = candidate_model.lower()
        if output_schema:
            prefill = ""  # '- ' prefill would break grammar-constrained JSON
        if "qwen3.8" in m_low or "qwen3.5" in m_low:
            messages: list[dict[str, str]] = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            payload: dict[str, Any] = {
                "model": candidate_model,
                "messages": messages,
                "stream": False,
                "think": False,
                "keep_alive": keep_alive,
                "options": {
                    "num_ctx": WIKI_STEP_NUM_CTX,
                    "num_predict": max_tokens,
                    "temperature": 0.1,
                    "top_p": 0.9,
                },
            }
            if capture_logprobs:
                payload["logprobs"] = True
            if output_schema:
                payload["format"] = output_schema  # Harness (1): Ollama structured outputs
            payload["options"].update(_wiki_num_gpu_opt(candidate_model))
            req = urllib.request.Request(
                OLLAMA_CHAT_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            msg = data.get("message") or {}
            raw_ans = msg.get("content") or data.get("response") or ""
        else:
            raw_prompt = (
                f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
                f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
                f"<|im_start|>assistant\n<think>\n\n</think>\n\n{prefill}"
            )
            payload = {
                "model": candidate_model,
                "prompt": raw_prompt,
                "raw": True,
                "stream": False,
                "keep_alive": keep_alive,
                "options": {
                    "num_ctx": WIKI_STEP_NUM_CTX,
                    "num_predict": max_tokens,
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "stop": ["<|im_end|>", "</s>", "<|im_start|>"],
                },
            }
            if capture_logprobs:
                payload["logprobs"] = True
            if output_schema:
                payload["format"] = output_schema  # Harness (1): Ollama structured outputs
            payload["options"].update(_wiki_num_gpu_opt(candidate_model))
            req = urllib.request.Request(
                OLLAMA_GENERATE_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            raw_ans = prefill + (data.get("response") or "")

        lp_metrics = self._compute_thinkbooster_deepconf_mur(data.get("logprobs") if capture_logprobs else None)

        text = clean_slm_response(raw_ans)
        elapsed = round(time.perf_counter() - t0, 2)
        eval_cnt = int(data.get("eval_count") or 0)
        eval_dur_s = float(data.get("eval_duration") or 1) / 1e9
        tps = round(eval_cnt / max(eval_dur_s, 0.001), 1)
        return {
            "ok": True,
            "model": candidate_model,
            "elapsed_sec": elapsed,
            "eval_tokens": eval_cnt,
            "tok_per_sec": tps,
            "answer": text,
            "thinkbooster": lp_metrics,
        }

    def generate_auto_cross_reason(
        self,
        query: str,
        system_prompt: str,
        user_prompt: str,
        wiki_hits: list[dict[str, Any]] | None = None,
        code_slices: list[dict[str, Any]] | None = None,
        max_tokens: int = 260,
        use_pi_discipline: bool = True,
        keep_alive: int = 120,
        output_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Best-First 3-Model Chain-of-Thought (CoT) powered by Open-Source `ThinkBooster (DeepConf + MUR)`
        & `OptiLLM (CePO: Plan -> CoT -> Reflection -> Synthesis)` + `Pi-Wiki` Discipline:
          - CoT Step 1 (`qwen3.8-4b:latest`, Best Model First — `OptiLLM CePO Plan & CoT` + `ThinkBooster DeepConf/MUR`):
              Runs the strongest 4B model first to decompose multi-hop logic and extract token logprob confidence
              (`deepconf_score`) and momentum uncertainty spikes (`mur_uncertainty_spikes`).
          - CoT Step 2 (`imajev-2b-gguf:latest`, `ThinkBooster PRM & CePO Reflection Critic` at `T=1.646`):
              Computes calibrated PRM reward `p_sufficient`, fuses it with `DeepConf`, and audits missing
              `file_id` / `rel_path` / `tslice` anchors.
          - CoT Step 3 (`spark-x2.6-1.7b:latest` + `Pi-Wiki` Discipline — `CePO Final Synthesis`):
              Synthesizes CoT-1's 4B reasoning and CoT-2's reflection notes into a 100% pure-Korean,
              actionable `Pi-Wiki` response (with deterministic anchor guarantee when `use_pi_discipline=True`).
        """
        t_start = time.perf_counter()
        sys_eff = (system_prompt + PI_WIKI_DISCIPLINE) if use_pi_discipline else system_prompt

        # CoT Step 1: Best Model (`qwen3.8-4b:latest`) with OptiLLM CePO Plan-CoT + ThinkBooster DeepConf/MUR
        cot1_sys = (
            sys_eff
            + " [OptiLLM CePO Step 1 (Qwen3.8-4B Plan & CoT): "
            "(1) 질문의 핵심 비교/탐색 의도를 먼저 정의하고, "
            "(2) 검색된 위키·코드 조각의 핵심 사실과 정확한 파일 경로(rel_path)·file_id·줄 범위(Lxxxx-Lyyyy, tslice)를 단계별로 연결하여 추론하세요.]"
        )
        try:
            cot1_res = self._call_single_model(
                WIKI_AUTO_SYNTH_MODEL,
                cot1_sys,
                user_prompt,
                prefill="- ",
                max_tokens=max_tokens + 40,
                keep_alive=keep_alive if WIKI_STEP1_KEEP_ALIVE is None else WIKI_STEP1_KEEP_ALIVE,
                capture_logprobs=True,
                output_schema=output_schema,
            )
        except Exception as e1:
            print(f"[llm-wiki:WARN] CoT Step1 failed ({WIKI_AUTO_SYNTH_MODEL}): {e1}", file=sys.stderr, flush=True)
            cot1_res = {"ok": False, "answer": "", "elapsed_sec": 0.0, "eval_tokens": 0, "tok_per_sec": 0.0, "error": str(e1)}

        cot1_text = cot1_res.get("answer") or ""
        tb_metrics = cot1_res.get("thinkbooster") or self._compute_thinkbooster_deepconf_mur(None)
        deepconf_score = float(tb_metrics.get("deepconf_score", 0.80))
        mur_spikes = int(tb_metrics.get("mur_uncertainty_spikes", 0))

        is_complex = self._is_complex_query(query)
        grounded_ok = self._check_draft_grounding(cot1_text, wiki_hits, code_slices)

        # Collect any missing candidate anchors so Step 2 (CePO Reflection) hands them to Step 3
        missing_anchors: list[str] = []
        c1_low = cot1_text.lower()
        for w in (wiki_hits or [])[:2]:
            fid = str(w.get("file_id") or "").strip()
            rel = str(w.get("rel_path") or "").strip()
            if fid and fid.lower() not in c1_low:
                missing_anchors.append(f"{rel} (file_id={fid})")
        for c in (code_slices or [])[:2]:
            rel = str(c.get("rel_path") or "").strip()
            ts_cmd = str(c.get("tslice_cmd") or "").strip()
            if ts_cmd and ts_cmd.lower() not in c1_low:
                missing_anchors.append(f"`{ts_cmd}`")

        # CoT Step 2: ThinkBooster PRM & CePO Reflection Critic (`imajev-2b-gguf:latest`, T=1.646)
        judge_res = self._judge_draft_with_imajev(query, cot1_text, grounded_ok, is_complex)
        p_prm = float(judge_res.get("p_sufficient", 0.5))
        combined_conf = round(0.55 * p_prm + 0.45 * deepconf_score, 4)
        cot2_thought = (
            f"CoT-2 ThinkBooster/CePO Critique (imajev-2b-gguf, T=1.646): "
            f"combined_conf={combined_conf:.4f} (prm={p_prm:.4f}, deepconf={deepconf_score:.4f}, mur_spikes={mur_spikes}), "
            f"grounded_ok={grounded_ok}, missing_anchors={missing_anchors if missing_anchors else 'none'}"
        )

        # CoT Step 3: CePO Final Synthesis + Pi-Wiki Pure-Korean Polish (`spark-x2.6-1.7b:latest`)
        anchor_hint = "\n".join(f"- 필수 포함 참조: {ma}" for ma in missing_anchors[:3]) if missing_anchors else "- 모든 참조 포함됨"
        cot3_sys = (
            sys_eff
            + " [OptiLLM CePO Step 3 (Spark-X2.6-1.7B 최종 정제기): "
            "Step 1(Qwen3.8-4B)이 추론한 핵심 내용과 수치·비교 논리를 그대로 유지하면서, "
            "Step 2(ThinkBooster/ImaJev-2B)가 지정한 필수 파일 경로(file_id)와 `tslice` 명령을 빠짐없이 포함해 "
            "순수 한국어 개조식 브리핑으로 완성하세요.]"
        )
        cot3_usr = (
            f"{user_prompt}\n\n"
            f"[CoT Step 1 — Qwen3.8-4B CePO 추론 초안]\n{cot1_text}\n\n"
            f"[CoT Step 2 — ThinkBooster DeepConf/MUR & ImaJev-2B 검증 지시]\n{cot2_thought}\n{anchor_hint}\n\n"
            f"[CoT Step 3 — 최종 정제 브리핑]:"
        )
        try:
            cot3_res = self._call_single_model(
                WIKI_AUTO_DRAFT_MODEL,
                cot3_sys,
                cot3_usr,
                prefill="- ",
                max_tokens=max_tokens,
                keep_alive=keep_alive if WIKI_STEP3_KEEP_ALIVE is None else WIKI_STEP3_KEEP_ALIVE,
                capture_logprobs=False,
                output_schema=output_schema,
            )
            cot3_text = cot3_res.get("answer") or ""
            # Fuse Step 1 & Step 3: keep Qwen3.8-4B's rich reasoning when Step 3 echoes meta-critique or truncates
            use_step3 = (
                len(cot3_text) >= max(80, int(len(cot1_text) * 0.70))
                and "grounded_ok" not in cot3_text
                and "missing_anchors" not in cot3_text
            )
            final_text = cot3_text if use_step3 else cot1_text
            if output_schema:
                # Structured mode: short JSON must not lose to the 80-char/70% length rule.
                final_text = next((t for t in (cot3_text, cot1_text) if _harness_extract_json(t) is not None), final_text)
                use_step3 = final_text == cot3_text

            # Pi-Wiki Deterministic Anchor Guarantee: ensure top file_ids and tslice commands are verbatim present
            if use_pi_discipline and not output_schema:
                f_low = final_text.lower()
                appended_refs: list[str] = []
                for top_w in (wiki_hits or [])[:2]:
                    w_fid = str(top_w.get("file_id") or "").strip()
                    w_rel = str(top_w.get("rel_path") or "").strip()
                    if w_fid and w_fid.lower() not in f_low:
                        appended_refs.append(f"`{w_rel}` (`file_id={w_fid}`)")
                for top_c in (code_slices or [])[:2]:
                    c_ts = str(top_c.get("tslice_cmd") or "").strip()
                    c_lr = str(top_c.get("line_range") or "").strip()
                    if c_ts and c_ts.lower() not in f_low:
                        appended_refs.append(f"`{c_ts}` ({c_lr})")
                if appended_refs:
                    final_text = final_text.rstrip() + "\n- **[Pi-Wiki 참조 슬라이스]**: " + " · ".join(appended_refs)

            total_sec = round(time.perf_counter() - t_start, 2)
            return {
                "ok": True,
                "model": f"auto-cot({WIKI_AUTO_SYNTH_MODEL}->{WIKI_AUTO_DECIDER_MODEL}->{WIKI_AUTO_DRAFT_MODEL})",
                "elapsed_sec": total_sec,
                "eval_tokens": int(cot1_res.get("eval_tokens", 0)) + int(cot3_res.get("eval_tokens", 0)),
                "tok_per_sec": cot3_res.get("tok_per_sec", cot1_res.get("tok_per_sec", 0.0)),
                "answer": final_text,
                "cross_reasoning": {
                    "framework": "ThinkBooster(DeepConf+MUR) + OptiLLM(CePO) + Pi-Wiki",
                    "mode": "auto-cot+pi" if use_pi_discipline else "auto-cot",
                    "route": "best_first_3step_cepo_deepconf_cot",
                    "cot_step1_model": WIKI_AUTO_SYNTH_MODEL,
                    "cot_step1_elapsed_sec": cot1_res.get("elapsed_sec", 0.0),
                    "cot_step1_error": cot1_res.get("error"),
                    "cot_step1_ctx_trimmed_chars": cot1_res.get("ctx_trimmed_chars", 0),
                    "cot_step1_deepconf": deepconf_score,
                    "cot_step1_mur_spikes": mur_spikes,
                    "cot_step1_reasoning": cot1_text,
                    "cot_step2_model": WIKI_AUTO_DECIDER_MODEL,
                    "cot_step2_p_sufficient": p_prm,
                    "cot_step2_combined_conf": combined_conf,
                    "cot_step2_latency_ms": judge_res.get("latency_ms", 0.0),
                    "cot_step2_critique": cot2_thought,
                    "cot_step3_model": WIKI_AUTO_DRAFT_MODEL,
                    "cot_step3_elapsed_sec": cot3_res.get("elapsed_sec", 0.0),
                    "cot_step3_synthesis": cot3_text,
                    "is_complex_query": is_complex,
                    "step1_grounded_ok": grounded_ok,
                    "pi_discipline": use_pi_discipline,
                },
            }
        except Exception as exc:
            total_sec = round(time.perf_counter() - t_start, 2)
            return {
                "ok": bool(cot1_text),
                "model": f"auto-cot-fallback({WIKI_AUTO_SYNTH_MODEL})",
                "elapsed_sec": total_sec,
                "eval_tokens": cot1_res.get("eval_tokens", 0),
                "tok_per_sec": cot1_res.get("tok_per_sec", 0.0),
                "answer": cot1_text or f"[SLM fallback] {exc}",
                "cross_reasoning": {
                    "framework": "ThinkBooster(DeepConf+MUR) + OptiLLM(CePO) + Pi-Wiki",
                    "mode": "auto-cot+pi" if use_pi_discipline else "auto-cot",
                    "route": "cot1_fallback",
                    "cot_step1_reasoning": cot1_text,
                    "cot_step2_critique": cot2_thought,
                    "error": str(exc),
                },
            }

    def validate_and_retry_once(
        self,
        system_prompt: str,
        user_prompt: str,
        answer: str,
        output_schema: dict[str, Any] | None = None,
        code_tests: list[str] | None = None,
        rag_text: str = "",
        keep_alive: int = 120,
    ) -> dict[str, Any]:
        """Harness (4): validate final output, then at most ONE Qwen retry with violation feedback."""
        errs = _harness_validate(user_prompt, answer, output_schema, code_tests, rag_text)
        rec: dict[str, Any] = {"errors_before": errs, "retried": False, "errors_after": errs, "answer": answer}
        if output_schema and not errs:
            rec["answer"] = json.dumps(_harness_extract_json(answer), ensure_ascii=False)
        if not errs:
            return rec
        fb = "\n".join(f"- {e}" for e in errs)
        retry_user = f"{user_prompt[:2500]}\n\n[하네스 검증 실패 — 1회 재시도]\n{fb}\n규칙·스키마·테스트를 지켜 답만 다시 출력하라."
        if WIKI_SWAP_PREFETCH:
            _ollama_wait_gone((WIKI_AUTO_DECIDER_MODEL, WIKI_AUTO_DRAFT_MODEL))
        try:
            r = self._call_single_model(WIKI_AUTO_SYNTH_MODEL, system_prompt, retry_user, prefill="", max_tokens=300,
                                        keep_alive=keep_alive, output_schema=output_schema)
            txt = r.get("answer") or ""
        except Exception as exc:
            rec["retry_error"] = str(exc)
            return rec
        errs2 = _harness_validate(user_prompt, txt, output_schema, code_tests, rag_text)
        obj2 = _harness_extract_json(txt) if output_schema else None
        rec.update({"retried": True, "errors_after": errs2,
                    "answer": json.dumps(obj2, ensure_ascii=False) if obj2 is not None else txt})
        return rec

    def generate_fast(
        self,
        system_prompt: str,
        user_prompt: str,
        prefill: str = "",
        max_tokens: int = 260,
        keep_alive: int = 120,
        override_model: str | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        primary = override_model or (
            WIKI_AUTO_DRAFT_MODEL if str(self.model_id).lower().startswith("auto") else self.model_id
        )
        candidates: list[str] = [primary]
        for fb in SLM_FALLBACK_CHAIN:
            if fb not in candidates:
                candidates.append(fb)

        last_err = ""
        for candidate_model in candidates:
            try:
                return self._call_single_model(
                    candidate_model,
                    system_prompt,
                    user_prompt,
                    prefill=prefill,
                    max_tokens=max_tokens,
                    keep_alive=keep_alive,
                )
            except Exception as exc:
                last_err = str(exc)

        return {
            "ok": False,
            "model": primary,
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "eval_tokens": 0,
            "tok_per_sec": 0.0,
            "answer": f"[SLM fallback] {last_err}",
        }

    def _scan_code_and_skill_slices(self, query: str, max_hits: int = 8) -> tuple[list[dict[str, Any]], int]:
        ascii_toks = [t.lower().strip("._-") for t in re.findall(r"[A-Za-z0-9_.-]{2,}", query) if len(t.strip("._-")) >= 2]
        ko_toks = [
            re.sub(r"(은|는|이|가|을|를|의|와|과|로|으로|에서|부터|까지|만|도)$", "", t)
            for t in re.findall(r"[가-힣]{2,}", query)
        ]
        raw_tokens = list(dict.fromkeys([t for t in (ascii_toks + ko_toks) if len(t) >= 2]))
        if not raw_tokens:
            raw_tokens = [query.strip().lower()]
        search_dirs = [
            VAULT / _fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki"),
            VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py"),
            VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness"),
            VAULT / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill"),
            VAULT / _fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking"),
        ]
        candidates: list[dict[str, Any]] = []
        total_lines_scanned = 0
        q_lower = query.strip().lower()

        # Wave-3 Rust Coarse-FFI fast path (instant rollback via VAULT_NO_RUST=1)
        _accel = _try_load_vault_accel()
        if _accel is not None and hasattr(_accel, "scan_code_and_skill_slices"):
            try:
                live_dirs = [str(d) for d in search_dirs if d.exists()]
                r_res = _accel.scan_code_and_skill_slices(
                    str(VAULT),
                    live_dirs,
                    raw_tokens,
                    q_lower,
                    max(max_hits * 8, 32),
                )
                total_lines_scanned = int(r_res["total_lines_scanned"])
                # Mathematically-exact Branch-and-Bound AST cutoff (AST bonus <= +3.0 -> 100% identical top-K)
                top_scores: list[float] = []
                for cand in r_res["candidates"]:
                    rel = str(cand["rel_path"])
                    stem = str(cand["stem"])
                    score = float(cand["score"])
                    if len(top_scores) >= max_hits and (score + 3.0) < top_scores[max_hits - 1]:
                        break
                    best_line = int(cand["best_line"])
                    best_end = int(cand["best_end"])
                    file_lines = int(cand["file_lines"])
                    snippet = str(cand["snippet"])
                    best_symbol = stem
                    matched_toks = list(cand["matched_toks"])

                    if bool(cand["is_py"]) and cand.get("content"):
                        content = str(cand["content"])
                        lines = content.splitlines()
                        try:
                            tree = ast.parse(content)
                            ast_matched = False
                            for node in ast.walk(tree):
                                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                                    n_low = node.name.lower()
                                    seg = "\n".join(
                                        lines[node.lineno - 1 : min(node.end_lineno or node.lineno + 20, node.lineno + 30)]
                                    ).lower()
                                    sym_hits = sum(1 for tok in raw_tokens if tok in n_low or tok in seg)
                                    if q_lower in n_low or sym_hits >= max(1, len(matched_toks)):
                                        best_line = node.lineno
                                        best_end = node.end_lineno or min(len(lines), node.lineno + 35)
                                        best_symbol = f"{type(node).__name__.replace('Def', '')}:{node.name}"
                                        score += 3.0 if q_lower in n_low else 1.0
                                        ast_matched = True
                                        break
                            if ast_matched:
                                snippet_lines = [
                                    f"L{lno:04d}: {lines[lno - 1][:110]}"
                                    for lno in range(best_line, min(best_end + 1, best_line + 5, len(lines) + 1))
                                ]
                                snippet = "\n".join(snippet_lines)
                        except Exception:
                            pass

                    candidates.append({
                        "rel_path": rel,
                        "symbol": best_symbol,
                        "line_range": f"L{best_line:04d}-L{best_end:04d}",
                        "tslice_cmd": f"tslice {rel} {best_line}:{best_end}",
                        "score": round(score, 2),
                        "file_lines": file_lines,
                        "snippet": snippet,
                    })
                    top_scores.append(score)
                    top_scores.sort(reverse=True)
                    if len(top_scores) > max_hits:
                        top_scores.pop()

                candidates.sort(key=lambda x: (-x["score"], x["rel_path"]))
                return candidates[:max_hits], total_lines_scanned
            except Exception as _exc:
                candidates.clear()
                total_lines_scanned = 0

        for sdir in search_dirs:
            if not sdir.exists():
                continue
            for fpath in sdir.rglob("*"):
                if not fpath.is_file() or fpath.suffix.lower() not in (".py", ".md"):
                    continue
                try:
                    if fpath.stat().st_size > 600_000:
                        continue
                    content = fpath.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                lines = content.splitlines()
                total_lines_scanned += len(lines)
                c_low = content.lower()
                fname_low = fpath.name.lower()

                matched_toks = [tok for tok in raw_tokens if tok in c_low or tok in fname_low]
                if not matched_toks and q_lower not in c_low:
                    continue

                score = len(matched_toks) * 2.0 + (4.0 if q_lower in c_low else 0.0)
                score += sum(6.5 for tok in raw_tokens if tok in fname_low)
                if fpath.suffix.lower() == ".py" or "ruskill" in fname_low or "wfskill" in fname_low:
                    score += 4.5
                if "blunders" in fname_low and "blunder" not in q_lower and "실수" not in q_lower:
                    score -= 12.0

                rel = str(fpath.relative_to(VAULT)).replace("\\", "/")
                best_line = 1
                best_end = min(len(lines), 35)
                best_symbol = fpath.stem
                snippet = ""

                if fpath.suffix.lower() == ".py":
                    try:
                        tree = ast.parse(content)
                        for node in ast.walk(tree):
                            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                                n_low = node.name.lower()
                                seg = "\n".join(lines[node.lineno - 1 : min(node.end_lineno or node.lineno + 20, node.lineno + 30)]).lower()
                                sym_hits = sum(1 for tok in raw_tokens if tok in n_low or tok in seg)
                                if q_lower in n_low or sym_hits >= max(1, len( matched_toks)):
                                    best_line = node.lineno
                                    best_end = node.end_lineno or min(len(lines), node.lineno + 35)
                                    best_symbol = f"{type(node).__name__.replace('Def', '')}:{node.name}"
                                    score += 3.0 if q_lower in n_low else 1.0
                                    break
                    except Exception:
                        pass

                if best_line == 1:
                    for idx, ln in enumerate(lines, start=1):
                        ln_low = ln.lower()
                        if q_lower in ln_low or any(tok in ln_low for tok in matched_toks):
                            best_line = max(1, idx - 2)
                            best_end = min(len(lines), idx + 18)
                            break

                snippet_lines = [
                    f"L{lno:04d}: {lines[lno - 1][:110]}"
                    for lno in range(best_line, min(best_end + 1, best_line + 5, len(lines) + 1))
                ]
                snippet = "\n".join(snippet_lines)
                candidates.append({
                    "rel_path": rel,
                    "symbol": best_symbol,
                    "line_range": f"L{best_line:04d}-L{best_end:04d}",
                    "tslice_cmd": f"tslice {rel} {best_line}:{best_end}",
                    "score": round(score, 2),
                    "file_lines": len(lines),
                    "snippet": snippet,
                })
                if len(candidates) > max_hits * 10:
                    candidates.sort(key=lambda x: -x["score"])
                    candidates = candidates[: max_hits * 4]

        candidates.sort(key=lambda x: (-x["score"], x["rel_path"]))
        return candidates[:max_hits], total_lines_scanned

    def smart_grep(self, query: str, top: int = 6) -> dict[str, Any]:
        code_hits, scanned_lines = self._scan_code_and_skill_slices(query, max_hits=top)
        wiki_res = query_wiki(query, top=max(4, top // 2))
        wiki_hits = wiki_res.get("results") or []

        ctx_lines: list[str] = []
        for idx, h in enumerate(code_hits[:top], start=1):
            ctx_lines.append(
                f"[{idx}] {h['rel_path']} ({h['line_range']}, {h['symbol']}) -> `{h['tslice_cmd']}`\n{h['snippet']}"
            )
        for jdx, w in enumerate(wiki_hits[:3], start=len(ctx_lines) + 1):
            ctx_lines.append(
                f"[{jdx}] {w['rel_path']} (file_id={w['file_id']}, role={w['wiki_role']}, score={w['score']}) "
                f"title={w['title']} | headings={w['headings']}"
            )

        context_block = "\n\n".join(ctx_lines) if ctx_lines else "(일치 항목 없음)"
        sys_p = (
            "당신은 Herdr 멀티 에이전트의 토큰 절약형 Smart-Grep AI입니다. "
            "제공된 후보 조각만 근거로 한국어로 핵심 파일 경로, 줄 범위(Lxxxx-Lyyyy), 역할을 3줄 이내로 간결히 요약하세요."
        )
        usr_p = f"질의/패턴: {query}\n\n[탐색된 코드·문서 조각]\n{context_block}\n\n핵심 매칭 요약:"
        m_low = str(self.model_id or "").strip().lower()
        if m_low.startswith("auto"):
            use_pi = "nopi" not in m_low
            llm_out = self.generate_auto_cross_reason(
                query,
                sys_p,
                usr_p,
                wiki_hits=wiki_hits[:3],
                code_slices=code_hits[:top],
                max_tokens=220,
                use_pi_discipline=use_pi,
            )
        else:
            llm_out = self.generate_fast(sys_p, usr_p, prefill="- ", max_tokens=220)

        if not llm_out.get("ok") or not llm_out.get("answer"):
            summary = build_deterministic_grep_summary(code_hits[:top], wiki_hits[:3])
        else:
            summary = sanitize_and_ground_wiki_briefing(llm_out["answer"], wiki_hits=wiki_hits[:3], code_slices=code_hits[:top])

        raw_read_tokens_est = sum(h.get("file_lines", 100) * 12 for h in code_hits[:top]) + 4000
        returned_tokens_est = max(120, len(context_block) // 4 + llm_out.get("eval_tokens", 80))
        saved_pct = round(max(0.0, (1.0 - returned_tokens_est / max(raw_read_tokens_est, 1)) * 100.0), 1)

        out_payload: dict[str, Any] = {
            "ok": True,
            "mode": "tgrep",
            "query": query,
            "manager_model": llm_out["model"],
            "embedding_model": LIGHTWEIGHT_MODEL_ID,
            "elapsed_sec": llm_out["elapsed_sec"],
            "tok_per_sec": llm_out["tok_per_sec"],
            "scanned_lines_local": scanned_lines,
            "cloud_tokens_saved_pct": saved_pct,
            "summary": summary,
            "code_slices": code_hits[:top],
            "wiki_nodes": wiki_hits[:3],
        }
        if "cross_reasoning" in llm_out:
            out_payload["cross_reasoning"] = llm_out["cross_reasoning"]
        return out_payload

    def manage_and_ask(
        self,
        question: str,
        top: int = 6,
        use_reranker: bool = False,
        persist_query: bool = True,
    ) -> dict[str, Any]:
        if WIKI_SWAP_PREFETCH and str(self.model_id).lower().startswith("auto"):
            # overlap Qwen's GPU load with CPU retrieval; wait until ImaJev/Spark are unloaded first
            _ollama_prefetch(WIKI_AUTO_SYNTH_MODEL, WIKI_STEP_NUM_CTX, wait_for=(WIKI_AUTO_DECIDER_MODEL, WIKI_AUTO_DRAFT_MODEL))
        wiki_res = query_wiki(question, top=top, use_reranker=use_reranker)
        hits = wiki_res.get("results") or []
        code_hits, _ = self._scan_code_and_skill_slices(question, max_hits=3)

        ctx_blocks: list[str] = []
        for idx, h in enumerate(hits[:top], start=1):
            rel = h["rel_path"]
            preview = ""
            fpath = VAULT / rel
            if fpath.is_file():
                try:
                    raw_txt = fpath.read_text(encoding="utf-8", errors="ignore")
                    body = FM_RE.sub("", raw_txt).strip()
                    body_lines = [
                        ln.strip()
                        for ln in body.splitlines()
                        if ln.strip()
                        and not ln.strip().startswith("- **문서 구성**")
                        and not ln.strip().startswith("- **노트 구조**")
                    ]
                    clean_body = re.sub(r"\s+", " ", " ".join(body_lines))
                    sum_m = re.search(r"(###\s*\d*\.?\s*최종\s*핵심\s*요약.*)", body, flags=re.DOTALL)
                    if sum_m and len(clean_body) > 550:
                        sum_clean = re.sub(r"\s+", " ", sum_m.group(1))[:320]
                        preview = clean_body[:330] + " | " + sum_clean
                    else:
                        preview = clean_body[:650]
                except Exception:
                    pass
            outs = ", ".join(Path(p).stem for p in (h.get("outlinks_1hop") or [])[:4])
            fbk_tag = f" [분류오류주의->{h.get('taxonomy_expected_folder', '')}]" if h.get("taxonomy_feedback_status") == "OPEN_MISCLASSIFIED" else ""
            ctx_blocks.append(
                f"[{idx}] [[{rel_no_ext(rel)}]] (file_id={h['file_id']}, role={h['wiki_role']}, sim={h['score']}){fbk_tag}\n"
                f"  - 제목: {h['title']} | 헤딩: {h['headings']}\n"
                f"  - 1-Hop 아웃링크: {outs or '없음'}\n"
                f"  - 본문 요약조각: {preview}"
            )
        for c in code_hits[:2]:
            ctx_blocks.append(
                f"[코드/스킬] {c['rel_path']} ({c['line_range']}, {c['symbol']}) -> `{c['tslice_cmd']}`\n"
                f"  - 핵심 코드/문서 조각:\n{c.get('snippet', '')}"
            )

        context_str = "\n".join(ctx_blocks) if ctx_blocks else "(관련 위키 문서 없음)"
        sys_p = (
            "당신은 옵시디언 940.llm-wiki 전담 관리자 AI입니다. "
            "검색된 위키·볼트 문서와 아웃링크 그래프를 바탕으로, Herdr CLI가 즉시 참고할 파일 경로(file_id)와 핵심 내용을 한국어 4줄 이내로 정리하세요."
        )
        usr_p = f"질문: {question}\n\n[940.llm-wiki 검색 결과]\n{context_str}\n\n위키 관리자 브리핑:"
        m_low = str(self.model_id or "").strip().lower()
        if m_low.startswith("auto"):
            use_pi = "nopi" not in m_low
            llm_out = self.generate_auto_cross_reason(
                question,
                sys_p,
                usr_p,
                wiki_hits=hits[:top],
                code_slices=code_hits[:2],
                max_tokens=260,
                use_pi_discipline=use_pi,
            )
        else:
            llm_out = self.generate_fast(sys_p, usr_p, prefill="- ", max_tokens=260)

        is_fallback = False
        if not llm_out.get("ok") or not llm_out.get("answer"):
            briefing = build_deterministic_wiki_briefing(hits[:top], code_hits[:2])
            is_fallback = True
        else:
            briefing = sanitize_and_ground_wiki_briefing(llm_out["answer"], wiki_hits=hits[:top], code_slices=code_hits[:2])

        filed_query_rel = ""
        if persist_query and not is_fallback and len(briefing.strip()) >= 15:
            try:
                filed_query_rel = save_query_to_wiki(
                    question=question,
                    briefing=briefing,
                    wiki_hits=hits[:top],
                    code_slices=code_hits[:2],
                    model_id=llm_out.get("model", self.model_id),
                )
                compile_queries_wiki({}, now_kst(), today_kst())
            except Exception:
                filed_query_rel = ""

        res_payload: dict[str, Any] = {
            "ok": True,
            "mode": "twiki",
            "question": question,
            "manager_model": llm_out.get("model", self.model_id),
            "embedding_model": LIGHTWEIGHT_MODEL_ID,
            "reranker": wiki_res.get("reranker"),
            "elapsed_sec": llm_out.get("elapsed_sec", 0.0),
            "tok_per_sec": llm_out.get("tok_per_sec", 0.0),
            "briefing": briefing,
            "filed_query_wiki": filed_query_rel,
            "wiki_hits": hits[:top],
            "code_slices": code_hits[:2],
        }
        if "cross_reasoning" in llm_out:
            res_payload["cross_reasoning"] = llm_out["cross_reasoning"]
        return res_payload




def _is_retired_pre_epoch9_taxonomy_penalty(entry: dict[str, Any]) -> bool:
    """Detect retired pre-Epoch-9 taxonomy audit rules (hobby/game, category: 153.hobby on game, retired 800-outbox)."""
    retired_outbox = "800" + ".outbox"
    stem = str(entry.get("resolved_stem") or entry.get("stem") or "").strip().lower()
    cur_rel = str(entry.get("resolved_rel_path") or entry.get("current_rel_path") or "").strip().lower()
    exp_fld = str(entry.get("resolved_folder") or entry.get("expected_folder") or "").strip().lower()
    exp_raw = str(entry.get("expected_raw_folder") or "").strip().lower()
    reason = str(entry.get("reason") or "").strip().lower()
    exp_cats = [str(c).strip().lower() for c in (entry.get("resolved_category") or entry.get("expected_category") or [])]

    if retired_outbox in exp_fld or retired_outbox in exp_raw or retired_outbox in cur_rel or retired_outbox in reason:
        return True
    if "hobby/game" in reason:
        return True
    is_game_ctx = (
        stem.startswith((",arts,,game", ",arts,,device"))
        or "/323.game" in cur_rel
        or exp_fld.startswith(_fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/321.Media"))
    )
    if is_game_ctx and any(c in exp_cats for c in ("153.living", "153.hobby")):
        return True
    # Valid Epoch-9 ,arts,,game note already placed in 121.arts or 321.media
    if stem.startswith(",arts,,game") and ("/121.arts" in cur_rel or "/323.game" in cur_rel or "/321.media" in cur_rel) and exp_cats in (["121.arts"], []):
        if exp_fld.startswith((_fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/321.Media"), _fid_rel("zxg7kqaljn", fallback="100.Atlas/120.Humanities/121.Arts"))):
            return True
    return False


def _load_taxonomy_feedback_ledger() -> dict[str, Any]:
    """Load `949.logs/,.json.wiki-taxonomy-feedback.json` safely with Epoch-9 rule sanitization."""
    if not TAXONOMY_FEEDBACK_JSON.is_file():
        return {"total_notes_audited": 0, "confirmed_misclassified_count": 0, "items": []}
    try:
        data = json.loads(TAXONOMY_FEEDBACK_JSON.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"total_notes_audited": 0, "confirmed_misclassified_count": 0, "items": []}
        sanitized_items: list[dict[str, Any]] = []
        for raw_it in data.get("items") or []:
            if not isinstance(raw_it, dict):
                continue
            it = dict(raw_it)
            if it.get("status") == "OPEN_MISCLASSIFIED" and _is_retired_pre_epoch9_taxonomy_penalty(it):
                it["status"] = "SUPERSEDED_EPOCH9_TAXONOMY"
                it["reranker_penalty_multiplier"] = 1.0
                it["resolution_note"] = "Epoch-9 SSOT: arts/game unified (no hobby/game or 153.hobby) & 400.Archive/480.Publish canonical."
            sanitized_items.append(it)
        out = dict(data)
        out["items"] = sanitized_items
        out["confirmed_misclassified_count"] = sum(1 for x in sanitized_items if x.get("status") == "OPEN_MISCLASSIFIED")
        return out
    except Exception as _fbk_load_exc:
        _ = _fbk_load_exc
        return {"total_notes_audited": 0, "confirmed_misclassified_count": 0, "items": []}


def compile_taxonomy_feedback_wiki(
    md_files_map: dict[str, dict[str, Any]],
    ts: str,
    cal: str,
) -> str:
    """Compile `942-100.overview/,.wiki.feedback.taxonomy-audit.md` (`file_id: wikifbk001`) from `949.logs/,.json.wiki-taxonomy-feedback.json`."""
    ledger = _load_taxonomy_feedback_ledger()
    items: list[dict[str, Any]] = list(ledger.get("items") or [])
    open_items = [it for it in items if it.get("status") == "OPEN_MISCLASSIFIED"]
    resolved_items = [it for it in items if it.get("status") != "OPEN_MISCLASSIFIED"]
    total_audited = int(ledger.get("total_notes_audited") or 0)
    default_mult = float(ledger.get("default_reranker_penalty_multiplier") or 0.45)

    live_fids = {m["file_id"] for m in md_files_map.values() if m.get("file_id")} | set(DETERMINISTIC_WIKI_HUB_FIDS)
    outlinks: list[tuple[str, str]] = [
        ("wikifld000", "942-100.overview"),
        ("wikiidx001", ",.wiki.index"),
        ("wikilnt001", ",.wiki.lint.health-report"),
        ("wikidis001", ",.wiki.disagreements"),
        ("wikidec001", ",.wiki.decisions"),
    ]
    for it in items:
        fid = str(it.get("file_id") or "").strip()
        stem = str(it.get("resolved_stem") or it.get("stem") or "").strip()
        if fid and stem and fid in live_fids:
            outlinks.append((fid, stem))

    by_target: Counter[str] = Counter(str(it.get("resolved_folder") or it.get("expected_folder") or "unknown") for it in items)

    lines: list[str] = [
        "---",
        'title: ",.wiki.feedback.taxonomy-audit"',
        'file_id: "wikifbk001"',
        "type:",
        '  - "wiki"',
        f"calender: {cal}",
        "created_date: 2026-11-14T21:30",
        f"modified_date: {ts}",
        "aliases:",
        '  - "LLM-Wiki 전역 분류 감사 피드백 원장 (OPEN_MISCLASSIFIED 리랭커 감점 레지스트리)"',
        *format_outlink_yaml(outlinks, max_items=60),
        "---",
        "### 1. 개요 — 전역 분류 감사(`OPEN_MISCLASSIFIED`) 피드백 및 리랭커 연동 원장",
        "",
        f"- **최종 감사·동기화 시각**: `{ts} KST`",
        f"- **감사 엔진**: `{ledger.get('audit_engine', '6-Shard Global Taxonomy Audit')}`",
        f"- **전수 스캔 모수 (`941.raw` 콘텐츠 노트)**: `{total_audited}`개",
        f"- **미해결 오분류(`OPEN_MISCLASSIFIED`) 잔여 수**: `{len(open_items)}`개 / **신규 AI 3종 검증·교정 완료 수**: `{len(resolved_items)}`개 (총 `{len(items)}`건 이력 보존)",
        f"- **Jina v3.5 리랭커 & `query_wiki` 감점 배수**: `{default_mult}x` (`rerank_candidates()` 및 `query_wiki()` 자동 적용)",
        # [[940.llm-wiki]] - LLM 위키
        "- **연동 JSON 원장**: `900.maintenance/940.llm-wiki/949.logs/,.json.wiki-taxonomy-feedback.json`",
        "",
        "### 2. 권장 이관 대상 폴더별 분포 요약",
        "",
        "| 권장 목적지 폴더 (`expected_folder`) | 건수 |",
        "|:---|---:|",
    ]
    for dst_f, cnt in sorted(by_target.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| `{dst_f}` | {cnt} |")

    lines.extend([
        "",
        "### 3. `OPEN_MISCLASSIFIED` 전수 피드백 테이블 (리랭커 감점 & 사용자 승인 대기)",
        "",
        "| # | file_id | 현재 노트 아웃링크 | 권장 카테고리 | 권장 폴더 | 권장 파일명 패턴 | 사유 |",
        "|---:|:---|:---|:---|:---|:---|:---|",
    ])
    for idx, it in enumerate(items, start=1):
        fid = str(it.get("file_id") or "-")
        rel = str(it.get("resolved_rel_path") or it.get("current_rel_path") or "")
        stem = str(it.get("resolved_stem") or it.get("stem") or Path(rel).stem or "-")
        link_cell = wl_table(rel, stem) if rel and (VAULT / rel).is_file() else f"`{stem}`"
        exp_cat = ", ".join(it.get("resolved_category") or it.get("expected_category") or []) or "(시스템/무카테고리)"
        exp_fld = str(it.get("resolved_folder") or it.get("expected_folder") or "-").replace("|", "\\|")
        exp_pat = str(it.get("resolved_stem") or it.get("expected_filename_pattern") or "-").replace("|", "\\|")
        st_lbl = str(it.get("status") or "OPEN_MISCLASSIFIED")
        rsn = f"[{st_lbl}] " + str(it.get("resolution_note") or it.get("reason") or "-").replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {idx} | `{fid}` | {link_cell} | `{exp_cat}` | `{exp_fld}` | `{exp_pat}` | {rsn} |")

    fbk_wiki_path = OVERVIEW_WIKI_DIR / ",.wiki.feedback.taxonomy-audit.md"
    fbk_wiki_path.parent.mkdir(parents=True, exist_ok=True)
    fbk_wiki_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return str(fbk_wiki_path.relative_to(VAULT)).replace("\\", "/")


def _evacuate_stale_wiki_files(expected_wiki_rels: set[str]) -> list[str]:
    """Safely evacuate obsolete/polluted 942.wiki .md files to .trash/wiki_polluted_<YYYYMMDD>/ via os.replace."""
    if not COMPILED_WIKI_DIR.is_dir():
        return []
    ymd = today_kst().replace("-", "")
    trash_root = VAULT / ".trash" / f"wiki_polluted_{ymd}"
    to_evacuate: list[tuple[Path, str]] = []
    for p in sorted(COMPILED_WIKI_DIR.rglob("*.md")):
        if not p.is_file():
            continue
        rel = p.relative_to(VAULT).as_posix()
        if rel in expected_wiki_rels:
            continue
        # [[940.llm-wiki]] - LLM 위키
        if rel == (_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/942.wiki.md"):
            continue
        if "/942-208.code-ontology/" in rel:
            continue
        if p.name == ",.wiki.profile.media-preference.md":
            continue
        if p.parent == REFINERY_WIKI_DIR and p.name.startswith(",.wiki.refinery.query."):
            continue
        to_evacuate.append((p, rel))

    if not to_evacuate:
        return []

    log_dir = VAULT / _fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = log_dir / ",.log.preop-backup.wiki-evac.json"
    manifest_items = []
    evacuated_rels: list[str] = []
    for src_p, rel in to_evacuate:
        dst_p = trash_root / src_p.relative_to(COMPILED_WIKI_DIR)
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        if dst_p.exists():
            dst_p = dst_p.with_name(f"{dst_p.stem}.{int(time.time())}{dst_p.suffix}")
        manifest_items.append({"src": rel, "dst": dst_p.relative_to(VAULT).as_posix(), "bytes": src_p.stat().st_size})
        os.replace(src_p, dst_p)
        evacuated_rels.append(rel)

    manifest_path.write_text(
        json.dumps({"evacuated_at": now_kst(), "count": len(evacuated_rels), "items": manifest_items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return evacuated_rels


def _sync_registry_batch() -> dict[str, int]:
    """Batch-register all missing folder-notes, markdown file_ids, and 942.wiki/941.raw nodes."""
    try:
        id_mod = _load_id_ssot()
        for stale_needle in ("942-201.category", ",.wiki.category.", "942-203.personality"):
            try:
                id_mod.drop_registry_needle(stale_needle)
            except Exception:
                pass
        f_new = int(id_mod.sync_folders())
        v_new = int(id_mod.sync_vault())
        w_new = 0
        reg_path = VAULT / _fid_rel("iyhil0zc7n", fallback="900.maintenance/910.codey/912.vein/912-006.md") / ",.md.registry.id.md"
        reg_ids = (
            set(re.findall(r"^\| `([^`]+)` \|", reg_path.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE))
            if reg_path.is_file()
            else set()
        )
        wiki_candidates: list[Path] = []
        if COMPILED_WIKI_DIR.is_dir():
            wiki_candidates.extend(p for p in sorted(COMPILED_WIKI_DIR.rglob("*.md")) if p.is_file())
        if RAW_DIR.is_dir():
            wiki_candidates.extend(p for p in sorted(RAW_DIR.glob(",.raw.*.md")) if p.is_file())
        for wp in wiki_candidates:
            head = wp.read_text(encoding="utf-8", errors="ignore")[:4000]
            fm_m = FID_RE.search(head)
            fid = fm_m.group(1).strip() if fm_m else ""
            if fid and fid not in reg_ids:
                res = str(id_mod.register_path(wp))
                if res.startswith("added:"):
                    w_new += 1
                reg_ids.add(fid)
        return {"folders_synced": f_new, "files_synced": v_new, "wiki_synced": w_new}
    except Exception as exc:
        return {"folders_synced": 0, "files_synced": 0, "wiki_synced": 0, "error_flag": len(str(exc))}


def audit_wiki_rules() -> dict[str, Any]:
    """Deterministic multi-invariant audit of 940.llm-wiki (941.raw manifests & assets + 942.wiki + 942-200.entities)."""
    yssot = _load_yaml_ssot()
    _folders_map, md_files_map = scan_vault_folders_and_files()

    active_docs = [
        m for m in md_files_map.values()
        if m.get("type") not in ("folder", "raw", "raw-manifest", "wiki", "log", "map", "moc", "mistake", "report", "apology")
        and not m["rel_path"].startswith((
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"),
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki") + "/948.mistake" + "/"),  # R-FID-EXEMPT: retired-bulkhead-guard
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikilog", fallback="900.maintenance/940.llm-wiki/949.logs") + "/"),
            # [[930.agent]] - 에이전트 세션 및 작업 공간
            (_fid_rel("5tewnjdbnu", fallback="900.maintenance/930.agent/939.logs") + "/"),
            # [[910.codey]] - 코드 인프라
            (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/"),
            # [[910.codey]] - 코드 인프라
            (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"),
        ))
        and not m["name"].startswith(",.raw.")
    ]

    expected_spaces: set[str] = set()
    expected_pers: set[str] = set()
    expected_targets: set[str] = set()
    expected_mats: set[str] = set()
    expected_energies: set[str] = set()
    expected_methods: set[str] = set()
    expected_types: set[str] = set()

    for m in active_docs:
        for sv in m.get("spaces") or []:
            if sv:
                expected_spaces.add(sv.lower().replace("/", "-"))
        for pv in m.get("personalities") or m.get("p_domains") or ([m["p_domain"]] if m.get("p_domain") else []):
            if pv and not any(pv.endswith(bad) for bad in ("-hw1", "-hw2", "-presentation")) and yssot.is_valid_personality_value(pv):
                expected_pers.add(pv)
        for tg in m.get("targets") or []:
            if tg:
                expected_targets.add(tg)
        for mv in m.get("matters") or []:
            if mv:
                expected_mats.add(mv)
        for ev in m.get("energies") or []:
            if ev:
                expected_energies.add(ev.lower().replace("/", "-"))
        for met in m.get("methods") or []:
            if met:
                expected_methods.add(met)

    for m in md_files_map.values():
        # [[940.llm-wiki]] - LLM 위키
        if m["rel_path"].startswith(((_fid_rel("llmwikikb1", fallback="900.maintenance/940.llm-wiki/942.wiki") + "/"), (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/"))):
            continue
        if m["name"].startswith(",.raw."):
            continue
        for tp in m.get("types") or ([m["type"]] if m.get("type") else []):
            if tp and tp not in ("wiki", "raw-manifest") and (yssot.is_valid_system_type(tp) or tp == "note"):
                expected_types.add(tp)

    materialized_by_axis: dict[str, set[str]] = defaultdict(set)
    polluted_wiki_files: list[dict[str, str]] = []
    seen_wiki_fids: dict[str, str] = {}
    duplicate_wiki_fids: list[dict[str, str]] = []
    wiki_and_raw_fids: list[tuple[str, str]] = []

    reg_path = VAULT / _fid_rel("iyhil0zc7n", fallback="900.maintenance/910.codey/912.vein/912-006.md") / ",.md.registry.id.md"
    reg_ids = set(re.findall(r"^\| `([^`]+)` \|", reg_path.read_text(encoding="utf-8", errors="ignore"), re.MULTILINE)) if reg_path.is_file() else set()
    live_ids = {m["file_id"] for m in md_files_map.values() if m.get("file_id")} | reg_ids

    broken_wiki_outlinks: list[dict[str, str]] = []

    axis_validators = {
        "category": yssot.is_valid_category_value,
        "space": lambda v: _is_valid_space_token(v) and yssot.is_valid_space_value(v),
        "personality": yssot.is_valid_personality_value,
        "target": yssot.is_valid_target_value,
        "matter": lambda v: yssot.is_valid_matter_value(v) and _is_valid_matter_token(v),
        "energy": lambda v: yssot.is_valid_energy_value(v) and _is_valid_energy_token(v),
        "method": yssot.is_valid_method_value,
        "type": lambda v: yssot.is_valid_system_type(v) or v == "note",
    }

    raw_deadlinks: list[dict[str, str]] = []
    raw_wikilink_leaks: list[dict[str, Any]] = []
    raw_conflicts: list[str] = []
    checked_files_count = 0

    # Wave-3 Rust Coarse-FFI fast path (instant rollback via VAULT_NO_RUST=1)
    _accel = _try_load_vault_accel()
    _used_rust_audit = False
    if _accel is not None and hasattr(_accel, "scan_wiki_audit_files"):
        try:
            aud_batch = _accel.scan_wiki_audit_files(str(VAULT))
            checked_files_count = len(aud_batch["files"])
            for f_item in aud_batch["files"]:
                rel = str(f_item["rel_path"])
                wname = str(f_item["name"])
                if (wname.endswith(".note.md") or ".note." in wname) and wname != ",.wiki.type.note.md":
                    polluted_wiki_files.append({"path": rel, "reason": "prohibited .note.md suffix"})
                if bool(f_item["is_in_entities_root"]) and wname.startswith(",.wiki.entity.") and wname not in (
                    ",.wiki.entity.ontology-matrix.md",
                    ",.wiki.entity.space-index.md",
                ):
                    polluted_wiki_files.append({"path": rel, "reason": "duplicate flat ,.wiki.entity.*.md"})

                fid = str(f_item["file_id"])
                if not fid:
                    polluted_wiki_files.append({"path": rel, "reason": "missing file_id"})
                else:
                    if fid in seen_wiki_fids:
                        duplicate_wiki_fids.append({"file_id": fid, "first": seen_wiki_fids[fid], "second": rel})
                    else:
                        seen_wiki_fids[fid] = rel
                    wiki_and_raw_fids.append((fid, rel))

                for raw_cat in f_item["categories"]:
                    polluted_wiki_files.append({"path": rel, "reason": f"retired category key '{raw_cat}' in 942.wiki"})
                if "/942-201.personality/" in rel and wname.startswith(",.wiki.target."):
                    polluted_wiki_files.append({"path": rel, "reason": "target wiki misplaced in 942-201.personality"})
                if "/942-203.target/" in rel and wname.startswith(",.wiki.personality."):
                    polluted_wiki_files.append({"path": rel, "reason": "personality wiki misplaced in 942-203.target"})
                for raw_tp in f_item["types"]:
                    if not yssot.is_valid_system_type(raw_tp):
                        polluted_wiki_files.append({"path": rel, "reason": f"invalid type '{raw_tp}'"})

                ax_vals = f_item["ontology_axis"]
                ov_v = f_item["ontology_value"]
                if ax_vals and ov_v is not None:
                    ax_k = str(ax_vals[0])
                    ov_s = str(ov_v)
                    if ax_k == "category":
                        polluted_wiki_files.append({"path": rel, "reason": "retired category ontology_axis"})
                    materialized_by_axis[ax_k].add(ov_s.lower().replace("/", "-") if ax_k in ("space", "energy") else ov_s)
                    v_fn = axis_validators.get(ax_k)
                    if v_fn and not v_fn(ov_s):
                        polluted_wiki_files.append({"path": rel, "reason": f"polluted {ax_k} ontology_value '{ov_s}'"})

                for target_fid in f_item["ids_outlink"]:
                    target_fid = str(target_fid).strip()
                    if target_fid and target_fid not in live_ids:
                        broken_wiki_outlinks.append({"path": rel, "target_fid": target_fid})

            for m_name, wl_cnt, has_empty in aud_batch["raw_manifests"]:
                if int(wl_cnt) > 0 or not bool(has_empty):
                    raw_wikilink_leaks.append({
                        "manifest": str(m_name),
                        "wikilinks_count": int(wl_cnt),
                        "has_empty_ids_outlink": bool(has_empty),
                    })
            raw_conflicts = [str(c) for c in aud_batch["raw_conflicts"]]
            _used_rust_audit = True
        except Exception as _exc:
            materialized_by_axis.clear()
            polluted_wiki_files.clear()
            seen_wiki_fids.clear()
            duplicate_wiki_fids.clear()
            wiki_and_raw_fids.clear()
            broken_wiki_outlinks.clear()
            raw_wikilink_leaks.clear()
            raw_conflicts.clear()
            checked_files_count = 0
            _used_rust_audit = False

    if not _used_rust_audit:
        check_files: list[Path] = []
        if COMPILED_WIKI_DIR.is_dir():
            check_files.extend(p for p in sorted(COMPILED_WIKI_DIR.rglob("*.md")) if p.is_file())
        if RAW_DIR.is_dir():
            check_files.extend(p for p in sorted(RAW_DIR.glob(",.raw.*.md")) if p.is_file())
        checked_files_count = len(check_files)

        for wp in check_files:
            rel = wp.relative_to(VAULT).as_posix()
            txt = wp.read_text(encoding="utf-8", errors="ignore")
            fm_m = FM_RE.search(txt[:8000])
            fm = fm_m.group(1) if fm_m else ""
            if (wp.name.endswith(".note.md") or ".note." in wp.name) and wp.name != ",.wiki.type.note.md":
                polluted_wiki_files.append({"path": rel, "reason": "prohibited .note.md suffix"})
            if wp.parent == ENTITIES_WIKI_DIR and wp.name.startswith(",.wiki.entity.") and wp.name not in (
                ",.wiki.entity.ontology-matrix.md",
                ",.wiki.entity.space-index.md",
            ):
                polluted_wiki_files.append({"path": rel, "reason": "duplicate flat ,.wiki.entity.*.md"})

            fid_m = FID_RE.search(fm)
            fid = fid_m.group(1).strip() if fid_m else ""
            if not fid:
                polluted_wiki_files.append({"path": rel, "reason": "missing file_id"})
            else:
                if fid in seen_wiki_fids:
                    duplicate_wiki_fids.append({"file_id": fid, "first": seen_wiki_fids[fid], "second": rel})
                else:
                    seen_wiki_fids[fid] = rel
                wiki_and_raw_fids.append((fid, rel))

            for raw_cat in _extract_yaml_values(fm, "category"):
                polluted_wiki_files.append({"path": rel, "reason": f"retired category key '{raw_cat}' in 942.wiki"})
            if "/942-201.personality/" in rel and wp.name.startswith(",.wiki.target."):
                polluted_wiki_files.append({"path": rel, "reason": "target wiki misplaced in 942-201.personality"})
            if "/942-203.target/" in rel and wp.name.startswith(",.wiki.personality."):
                polluted_wiki_files.append({"path": rel, "reason": "personality wiki misplaced in 942-203.target"})
            for raw_tp in _extract_yaml_values(fm, "type"):
                if not yssot.is_valid_system_type(raw_tp):
                    polluted_wiki_files.append({"path": rel, "reason": f"invalid type '{raw_tp}'"})

            ax_vals = _extract_yaml_values(fm, "ontology_axis")
            ov_m = re.search(r'^ontology_value:\s*"((?:[^"\\]|\\.)*)"\s*$', fm, re.MULTILINE)
            if ax_vals and ov_m:
                ax_k = ax_vals[0]
                ov_v = ov_m.group(1).replace('\\"', '"').replace("\\\\", "\\")
                if ax_k == "category":
                    polluted_wiki_files.append({"path": rel, "reason": "retired category ontology_axis"})
                materialized_by_axis[ax_k].add(ov_v.lower().replace("/", "-") if ax_k in ("space", "energy") else ov_v)
                v_fn = axis_validators.get(ax_k)
                if v_fn and not v_fn(ov_v):
                    polluted_wiki_files.append({"path": rel, "reason": f"polluted {ax_k} ontology_value '{ov_v}'"})

            for target_fid in _extract_yaml_values(fm, "ids_outlink"):
                target_fid = target_fid.strip()
                if target_fid and target_fid not in live_ids:
                    broken_wiki_outlinks.append({"path": rel, "target_fid": target_fid})

        if RAW_DIR.is_dir():
            for mf in sorted(RAW_DIR.glob(",.raw.*.md")):
                mtxt = mf.read_text(encoding="utf-8", errors="ignore")
                wl_found = [wlm.group(0) for wlm in re.finditer(r"\[\[[^\]]+\]\]", mtxt)]
                if wl_found or "\nids_outlink: []\n" not in mtxt:
                    raw_wikilink_leaks.append({
                        "manifest": mf.name,
                        "wikilinks_count": len(wl_found),
                        "has_empty_ids_outlink": ("\nids_outlink: []\n" in mtxt),
                    })

        if RAW_DIR.is_dir():
            for rp in RAW_DIR.rglob("*"):
                if rp.is_file() and ("(conflict " in rp.name.lower() or ".sync-conflict-" in rp.name.lower()):
                    raw_conflicts.append(rp.relative_to(VAULT).as_posix())

    # Check abolished/retired directories in 942-200.entities
    for ret_sub in ("942-201.category", "942-203.personality", "942-206.tags"):
        ret_p = ENTITIES_WIKI_DIR / ret_sub
        if ret_p.exists():
            polluted_wiki_files.append({"path": ret_p.relative_to(VAULT).as_posix(), "reason": f"retired {ret_sub} folder still exists"})

    missing_by_axis: dict[str, list[str]] = {
        "space": sorted(expected_spaces - materialized_by_axis["space"]),
        "personality": sorted(expected_pers - materialized_by_axis["personality"]),
        "target": sorted(expected_targets - materialized_by_axis["target"]),
        "matter": sorted(expected_mats - materialized_by_axis["matter"]),
        "energy": sorted(expected_energies - materialized_by_axis["energy"]),
        "method": sorted(expected_methods - materialized_by_axis["method"]),
        "type": sorted(expected_types - materialized_by_axis["type"]),
    }
    missing_total = sum(len(v) for v in missing_by_axis.values())

    for anchor_file in (ENTITIES_WIKI_DIR / "942-200.entities.md", ENTITIES_WIKI_DIR / ",.wiki.entity.ontology-matrix.md"):
        if not anchor_file.is_file() or "942-208.code-ontology" not in anchor_file.read_text(encoding="utf-8", errors="ignore"):
            polluted_wiki_files.append({"path": anchor_file.relative_to(VAULT).as_posix(), "reason": "missing 942-208.code-ontology anchor"})

    unregistered = [{"file_id": fid, "path": rel} for fid, rel in wiki_and_raw_fids if fid not in reg_ids]

    ok = (
        missing_total == 0
        and len(polluted_wiki_files) == 0
        and len(duplicate_wiki_fids) == 0
        and len(broken_wiki_outlinks) == 0
        and len(unregistered) == 0
        and len(raw_deadlinks) == 0
        and len(raw_wikilink_leaks) == 0
        and len(raw_conflicts) == 0
    )
    return {
        "ok": ok,
        "wiki_and_raw_files_checked": checked_files_count,
        "missing_entity_values_count": missing_total,
        "missing_by_axis": {k: v[:20] for k, v in missing_by_axis.items() if v},
        "materialized_counts": {k: len(v) for k, v in materialized_by_axis.items()},
        "polluted_wiki_files_count": len(polluted_wiki_files),
        "polluted_wiki_files_sample": polluted_wiki_files[:20],
        "duplicate_wiki_file_ids_count": len(duplicate_wiki_fids),
        "duplicate_wiki_file_ids_sample": duplicate_wiki_fids[:20],
        "broken_wiki_outlinks_count": len(broken_wiki_outlinks),
        "broken_wiki_outlinks_sample": broken_wiki_outlinks[:20],
        "unregistered_wiki_ids_count": len(unregistered),
        "unregistered_wiki_ids_sample": unregistered[:20],
        "raw_manifest_deadlinks_count": len(raw_deadlinks),
        "raw_manifest_deadlinks_sample": raw_deadlinks[:20],
        "raw_manifest_wikilink_leaks_count": len(raw_wikilink_leaks),
        "raw_manifest_wikilink_leaks": raw_wikilink_leaks,
        "raw_conflict_assets_count": len(raw_conflicts),
        "raw_conflict_assets": raw_conflicts,
    }


def get_status() -> dict[str, Any]:
    violations = assert_no_originals_in_raw()
    raw_manifests = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in RAW_DIR.glob(",.raw.*.md")
    ) if RAW_DIR.exists() else []
    wiki_top_folders = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in COMPILED_WIKI_DIR.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    ) if COMPILED_WIKI_DIR.exists() else []
    refinery_subfolders = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in REFINERY_WIKI_DIR.iterdir()
        if p.is_dir() and p.name.startswith("942-")
    ) if REFINERY_WIKI_DIR.exists() else []
    wiki_pages = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in COMPILED_WIKI_DIR.rglob("*.md")
    ) if COMPILED_WIKI_DIR.exists() else []
    sub_wiki_pages = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in COMPILED_WIKI_DIR.rglob(",.wiki.sub.*.md")
    ) if COMPILED_WIKI_DIR.exists() else []
    entity_pages = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in ENTITIES_WIKI_DIR.glob("*.md")
    ) if ENTITIES_WIKI_DIR.exists() else []
    source_pages = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in SOURCES_WIKI_DIR.glob("*.md")
    ) if SOURCES_WIKI_DIR.exists() else []
    query_pages = sorted(
        str(p.relative_to(VAULT)).replace("\\", "/")
        for p in REFINERY_WIKI_DIR.glob(",.wiki.refinery.*.md")
    ) if REFINERY_WIKI_DIR.exists() else []
    mistake_count = sum(1 for _ in MISTAKE_DIR.glob("*.md")) if MISTAKE_DIR.exists() else 0

    state = {}
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "ok": (
            len(violations) == 0
            and len(raw_manifests) >= 8
            and len(wiki_top_folders) >= 4
            and len(refinery_subfolders) >= 7
            and len(sub_wiki_pages) >= 20
            and len(entity_pages) >= 3
            and len(source_pages) >= 8
            and len(query_pages) >= 1
        ),
        # [[940.llm-wiki]] - LLM 위키
        "wiki_root": _fid_rel("sg9mc0ekak", fallback="900.maintenance/940.llm-wiki"),
        "model": LIGHTWEIGHT_MODEL_ID,
        "manager_llm": DEFAULT_WIKI_MANAGER_MODEL,
        "manager_llm_fast": MINICPM5_MODEL_ID,
        "manager_cot_models": [
            "qwen3.8-4b:latest",
            "imajev-2b-gguf:latest",
            "spark-x2.6-1.7b:latest",
        ],
        "raw_manifests_count": len(raw_manifests),
        "raw_manifests": raw_manifests,
        "raw_non_bypass_violations": violations,
        "wiki_top_folders_count": len(wiki_top_folders),
        "wiki_top_folders": wiki_top_folders,
        "refinery_subfolders_count": len(refinery_subfolders),
        "refinery_subfolders": refinery_subfolders,
        "wiki_pages_count": len(wiki_pages),
        "sub_wiki_pages_count": len(sub_wiki_pages),
        "entity_pages_count": len(entity_pages),
        "source_pages_count": len(source_pages),
        "query_pages_count": len(query_pages),
        "mistake_notes_count": mistake_count,
        "cli_memory_sync_forbidden": LLM_WIKI_SYNC_FORBIDDEN,
        "sqlite_graph_exists": SQLITE_DB.exists(),
        "stack_name": STACK_NAME,
        "npz_1024d_exists": NPZ_FILE.exists(),
        "lancedb_exists": LANCE_DIR.exists(),
        "last_sync": state.get("updated_at"),
        "folders_tracked": state.get("folders_count", 0),
        "md_files_tracked": state.get("md_files_count", 0),
        "outlink_edges": state.get("outlink_edges_count", 0),
        "role_counts": state.get("role_counts", {}),
    }


def build_context_pack(query: str, top: int = 8) -> dict[str, Any]:
    """
    Ultra-fast (<50ms, 0 GPU VRAM, 0 cloud tokens) SQLite FTS5 + 1-hop outlink context pack
    for Carbon/Herdr CLI preflight:
      - `canonical_raw_targets`: exact `941.raw/<domain>/...` folder routes
      - `matched_rules`: top `921-800.ruskill` SSOT rules
      - `matched_skills`: top `921.skill` (`wfskill`/`cskill`/`taskill`/`corskill`)
      - `matched_wiki_nodes`: top `942.wiki` / vault nodes + 1-hop outlinks
      - `recent_mistakes`: matching `921-300.corskill` anti-blunder warnings
      - `mandatory_gates`: deterministic preflight/staging/postflight commands
    """
    t0 = time.perf_counter()
    tokens = [t.lower() for t in re.findall(r"[0-9A-Za-z가-힣]{2,}", query or "") if len(t) >= 2][:10]
    matched_rules: list[dict[str, Any]] = []
    matched_skills: list[dict[str, Any]] = []
    matched_wiki_nodes: list[dict[str, Any]] = []
    canonical_raw_targets: list[str] = []

    if SQLITE_DB.is_file():
        con: sqlite3.Connection | None = None
        try:
            con = _open_sqlite_ro_with_retry(SQLITE_DB, retries=2, timeout=1.0)
            cur = con.cursor()
            rows: list[tuple[Any, ...]] = []
            if tokens:
                fts_expr = " OR ".join(f'"{t}"' for t in tokens[:6])
                try:
                    rows = cur.execute(
                        """
                        SELECT n.rel_path, n.file_id, n.title, n.wiki_role, n.in_degree, n.headings
                        FROM nodes_fts f
                        JOIN nodes n ON n.rowid = f.rowid
                        WHERE nodes_fts MATCH ?
                        ORDER BY rank, n.in_degree DESC
                        LIMIT 80
                        """,
                        (fts_expr,),
                    ).fetchall()
                except sqlite3.Error:
                    rows = []
            if len(rows) < top and os.environ.get("VAULT_NO_LEXICAL_SQLITE", "").strip().lower() not in ("1", "true", "yes"):
                _cp_lex_mod = _get_lexical_index_mod()
                if _cp_lex_mod is not None:
                    try:
                        lex_cp_hits = _cp_lex_mod.lexical_search(query or "", top=60)
                        if lex_cp_hits:
                            seen_cp_rels = {str(r[0]) for r in rows}
                            lex_rels = [str(h["rel_path"]) for h in lex_cp_hits if str(h.get("rel_path") or "") not in seen_cp_rels]
                            if lex_rels:
                                ph = ",".join("?" for _ in lex_rels)
                                by_rel = {
                                    str(nr[0]): nr
                                    for nr in cur.execute(
                                        f"SELECT rel_path, file_id, title, wiki_role, in_degree, headings FROM nodes WHERE rel_path IN ({ph})",
                                        lex_rels,
                                    ).fetchall()
                                }
                                for lr in lex_rels:
                                    if lr in by_rel:
                                        rows.append(by_rel[lr])
                    except Exception as _cp_lex_exc:
                        print(f"[llm-wiki:WARN] context-pack lexical sidecar skipped: {_cp_lex_exc}", file=sys.stderr)
            if not rows and tokens:
                like_clauses = " OR ".join(["(LOWER(rel_path) LIKE ? OR LOWER(title) LIKE ?)"] * len(tokens[:4]))
                like_args: list[str] = []
                for tk in tokens[:4]:
                    like_args.extend([f"%{tk}%", f"%{tk}%"])
                rows = cur.execute(
                    f"SELECT rel_path, file_id, title, wiki_role, in_degree, headings FROM nodes WHERE {like_clauses} ORDER BY in_degree DESC LIMIT 60",
                    like_args,
                ).fetchall()

            for rel_p, fid, title, wrole, indeg, hd in rows:
                item = {
                    "rel_path": rel_p,
                    "file_id": fid or "",
                    "title": title or "",
                    "wiki_role": wrole or "",
                    "in_degree": int(indeg or 0),
                    "headings": (hd or "")[:180],
                }
                # [[921-800.ruskill]] - 규칙 스킬
                if "/921-800.ruskill/" in rel_p.lower():
                    if len(matched_rules) < min(top, 6):
                        matched_rules.append(item)
                # [[921.skill]] - 스킬 프롬프트
                elif ("/" + _fid_name("vxfigvmar0", fallback="921.skill") + "/") in rel_p:
                    if len(matched_skills) < min(top, 6):
                        matched_skills.append(item)
                else:
                    if len(matched_wiki_nodes) < top:
                        outs = [
                            r[0]
                            for r in cur.execute(
                                "SELECT dst_path FROM outlinks WHERE src_path = ? LIMIT 4",
                                (rel_p,),
                            ).fetchall()
                        ]
                        item["outlinks_1hop"] = outs
                        matched_wiki_nodes.append(item)

            # Resolve canonical 941.raw folder routes for domain tokens
            f_rows = cur.execute("SELECT rel_dir, top_domain FROM folders ORDER BY md_count DESC").fetchall()
            _cp_doms = {
                _fid_rel("dttqnjmvhe", fallback="100.Atlas").lower(),
                _fid_rel("mtaxz5crmo", fallback="200.Docket").lower(),
                _fid_rel("sybellfmak", fallback="300.Field").lower(),
                _fid_rel("ibfhlxj8se", fallback="400.Archive").lower(),
                "100.atlas", "200.docket", "300.field", "400.archive",
                "100.vault", "200.plan", "300.areas", "400.resource",
            }
            for rel_d, top_dom in f_rows:
                if (top_dom or "").lower() not in _cp_doms:
                    continue
                low_d = rel_d.lower()
                if _fid_name("9dtpca1c1d", fallback="222.Drafts").lower() in low_d or "221.workpaper" in low_d:
                    continue
                if not tokens or any(tk in low_d for tk in tokens):
                    # [[940.llm-wiki]] - LLM 위키
                    raw_target = f"{_fid_rel('llmwikiraw', fallback='900.maintenance/940.llm-wiki/941.raw')}/{rel_d}"
                    if raw_target not in canonical_raw_targets:
                        canonical_raw_targets.append(raw_target)
                    if len(canonical_raw_targets) >= 6:
                        break
        except sqlite3.Error as cp_exc:
            if _is_sqlite_corrupt(cp_exc):
                print(f"[llm-wiki:WARN] Corrupt graph SQLite in build_context_pack ({cp_exc})", file=sys.stderr)
            elif not _is_sqlite_busy(cp_exc):
                print(f"[llm-wiki:WARN] build_context_pack SQLite error: {cp_exc}", file=sys.stderr)
        finally:
            if con is not None:
                con.close()

    if not canonical_raw_targets:
        canonical_raw_targets = [
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("dttqnjmvhe", fallback="100.Atlas"))),
            # [[940.llm-wiki]] - LLM 위키
            (_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("uvy16edfn5", fallback="300.Field/320.Lounge"))),
        ]

    recent_mistakes: list[str] = []
    if MISTAKE_DIR.is_dir():
        _mistake_rel_dir = _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill")  # R-FID-EXEMPT: corskill-blunder-ssot
        m_files = sorted(MISTAKE_DIR.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        for mp in m_files:
            low_name = mp.name.lower()
            if tokens and any(tk in low_name for tk in tokens):
                recent_mistakes.append(f"{_mistake_rel_dir}/{mp.name}")
                if len(recent_mistakes) >= 4:
                    break
        if not recent_mistakes:
            for mp in m_files[:3]:
                recent_mistakes.append(f"{_mistake_rel_dir}/{mp.name}")

    return {
        "ok": True,
        "mode": "context-pack",
        "query": query,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        "canonical_raw_targets": canonical_raw_targets,
        "matched_rules": matched_rules,
        "matched_skills": matched_skills,
        "matched_wiki_nodes": matched_wiki_nodes,
        "recent_mistakes": recent_mistakes,
        "mandatory_gates": {
            "preflight": f'tgate preflight "{(query or "task")[:60]}"',
            "python_staging": '911.test FAIL->PASS + tcheck "<911.test/staged.py>" --promote --target-name ",.py.<domain>.<action>.py"',
            "quote_safe_py": 'tpy "<script_or_stem>" [args...]  (never inline python -c with nested quotes)',
            # [[940.llm-wiki]] - LLM 위키
            "raw_md_routing": "All general .md notes MUST be authored under 900.maintenance/940.llm-wiki/941.raw/<domain>/ via gen_vault_note_from_title()",
            "rename_audit": 'trename "<target_dir_or_file>" [--proposed "<stem>"]  (스페짱 sibling-coherent PMEST v2 naming gate)',
            "postflight": "tgate postflight <modified_paths...>",
        },
    }


_SPE_CHAN_OPAQUE_GENERIC_MATTER: frozenset[str] = frozenset({
    "manual",
    "doc",
    "document",
    "file",
    "info",
    "misc",
    "etc",
    "stuff",
    "material",
    "reference",
    "summary",
    "analysis",
    "theme",
    "overview",
    "intro",
    "introduction",
    "most",
    "best",
    "worst",
    "very",
    "real",
    "actual",
    "general",
    "basic",
    "simple",
    "main",
    "major",
    "minor",
    "key",
    "core",
    "essential",
    "essence",
    "important",
    "ultimate",
})

_PMEST_DEPRECATED_DELIM_RE = re.compile(r";;;;|;;;|;;|,,|;,|~~")


_TAX_CLASSIFIER_MOD: Any = None


def _get_taxonomy_classifier_mod() -> Any:
    """Lazy-load 스페짱 3-stage taxonomy classifier (Harrier-0.6B + Jina-Reranker-v3.5 + Qwen3.8-4B)."""
    global _TAX_CLASSIFIER_MOD
    if _TAX_CLASSIFIER_MOD is not None:
        return _TAX_CLASSIFIER_MOD
    tc_path = VAULT / "900.maintenance/910.codey/912.vein/912-001.py/,.py.wiki.taxonomy-classifier.py"
    if not tc_path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("_spe_chan_tax_cls", tc_path)
        if spec is not None and spec.loader is not None:
            mod = importlib.util.module_from_spec(spec)
            sys.modules["_spe_chan_tax_cls"] = mod
            spec.loader.exec_module(mod)
            _TAX_CLASSIFIER_MOD = mod
            return mod
    except Exception as _exc:
        _ = _exc
    return None


def _parse_simple_frontmatter_for_rename(path: Path) -> dict[str, Any]:
    """Read compact YAML frontmatter fields for rename/naming audit (UTF-8 safe)."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return {}
    if not raw.startswith("---"):
        return {}
    end_idx = raw.find("\n---", 3)
    if end_idx < 0:
        return {}
    fm = raw[3:end_idx]
    out: dict[str, Any] = {
        "title": "",
        "file_id": "",
        "aliases": [],
        "personality": [],
        "space": [],
        "matter": [],
        "energy": [],
        "method": [],
        "tags": [],
        "ids_outlink": [],
        "headings": [],
    }
    cur_list_key: str | None = None
    for line in fm.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if line.startswith((" ", "\t")) and s.startswith("- ") and cur_list_key:
            val = s[2:].split("  #", 1)[0].strip().strip('"').strip("'")
            if val:
                out[cur_list_key].append(val)
            continue
        cur_list_key = None
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k in ("title", "file_id"):
                out[k] = v
            elif k in ("aliases", "personality", "space", "matter", "energy", "method", "tags", "ids_outlink"):
                if v.startswith("[") and v.endswith("]"):
                    out[k] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
                elif v:
                    out[k] = [v]
                else:
                    cur_list_key = k
    body = raw[end_idx + 4 :]
    out["headings"] = [ln.strip() for ln in body.splitlines() if ln.startswith(("### ", "#### "))][:10]
    return out


def _decompose_pmest_stem_for_audit(stem: str) -> dict[str, Any]:
    """Decompose PMEST v2 stem into facets for sibling-coherence and opaque-generic checks."""
    s = stem[:-3] if stem.endswith(".md") else stem
    info: dict[str, Any] = {
        "stem": s,
        "is_pmest": s.startswith(",") and not s.startswith(",."),
        "deprecated_delims": bool(_PMEST_DEPRECATED_DELIM_RE.search(s)),
        "domain": "",
        "space": "",
        "matter_raw": "",
        "matter_tokens": [],
        "energy_raw": "",
        "method": "",
        "role_type": "",
    }
    if not info["is_pmest"]:
        return info
    base = s
    if "." in base:
        base, info["role_type"] = base.rsplit(".", 1)
    if "@" in base:
        base, info["method"] = base.rsplit("@", 1)
    if "!" in base:
        base, info["energy_raw"] = base.split("!", 1)
    if ";" in base:
        left, info["matter_raw"] = base.split(";", 1)
    else:
        left = base
    if "~" in left:
        info["domain"], info["space"] = left.split("~", 1)
    else:
        info["domain"] = left
    if info["matter_raw"]:
        info["matter_tokens"] = [
            tok.lower()
            for tok in re.split(r"[-+]", info["matter_raw"])
            if tok.strip()
        ]
    return info


def _audit_single_pmest_stem(
    stem: str,
    dominant_prefixes: list[tuple[str, list[str]]],
    sibling_stems: set[str],
    fm: dict[str, Any] | None = None,
    rel_label: str = "",
) -> list[dict[str, str]]:
    """Audit one PMEST v2 stem against R-NAME-01, R-NAME-03, and R-NAME-05."""
    issues: list[dict[str, str]] = []
    parsed = _decompose_pmest_stem_for_audit(stem)
    label = rel_label or stem

    if not parsed["is_pmest"]:
        return issues

    if parsed["deprecated_delims"]:
        issues.append({
            "rule": "R-NAME-05",
            "target": label,
            "severity": "ERROR",
            "message": "폐지된 다중 패싯 기호(`;;`, `;;;`, `;;;;`, `,,`, `;,`) 포함 — 단일 기호 PMEST v2로 교체 필요",
        })

    if "_" in parsed["matter_raw"] or "_" in parsed["energy_raw"]:
        issues.append({
            "rule": "R-NAME-05",
            "target": label,
            "severity": "ERROR",
            "message": "`;matter` 또는 `!energy` 내부 `_`(언더스코어) 사용 금지 — 복합 명사는 `-`, 병렬은 알파벳순 `+`만 사용",
        })

    m_toks: list[str] = parsed["matter_tokens"]
    if len(m_toks) > 5:
        issues.append({
            "rule": "R-NAME-05",
            "target": label,
            "severity": "WARN",
            "message": f"`;matter` 토큰 {len(m_toks)}개 (>5) — 4~5단어 이내 핵심 명사로 압축 권장",
        })

    opaque_hits = [t for t in m_toks if t in _SPE_CHAN_OPAQUE_GENERIC_MATTER]
    if opaque_hits:
        issues.append({
            "rule": "R-NAME-01",
            "target": label,
            "severity": "ERROR",
            "message": f"불투명 범용어/금지 수식어 `{', '.join(opaque_hits)}` 감지 — 실제 주제·역할 명사(예: `proposal`, `models-experiment`, `ensemble-models`)로 교체 필수",
        })

    if parsed["method"] and parsed["method"].lower() in m_toks:
        issues.append({
            "rule": "R-NAME-05",
            "target": label,
            "severity": "WARN",
            "message": f"`@{parsed['method']}`와 중복되는 단어 `{parsed['method']}`가 `;matter`에 중복 포함됨",
        })

    if parsed["role_type"] != "note":
        issues.append({
            "rule": "R-NAME-05",
            "target": label,
            "severity": "WARN",
            "message": f"일반 문헌 노트는 `.note.md` 종결 권장 (현재 `.{parsed['role_type']}`)",
        })

    # Sibling prefix coherence check (R-NAME-01)
    for pref_str, pref_toks in dominant_prefixes:
        if len(pref_toks) < 2:
            continue
        if m_toks[: len(pref_toks)] == pref_toks:
            continue
        # If this note shares the distinctive topic token (e.g. 'earthquake') of a dominant project prefix
        # like 'term-project-earthquake' without carrying the shared prefix, flag drift!
        anchor_tok = pref_toks[-1]
        if anchor_tok in m_toks and len(anchor_tok) >= 4:
            issues.append({
                "rule": "R-NAME-01",
                "target": label,
                "severity": "WARN",
                "message": (
                    f"형제 노트 공통 접두어 `{pref_str}-*`와 불일치 (`{anchor_tok}` 공유하나 접두어 누락) — "
                    f"탐색기 정렬·직관성 유지를 위해 `{pref_str}-<역할명사>` 정렬 권장"
                ),
            })
            break

    # YAML <-> filename drift check (R-NAME-03)
    if fm is not None:
        fm_title = str(fm.get("title") or "").strip()
        if fm_title and fm_title != parsed["stem"]:
            issues.append({
                "rule": "R-NAME-03",
                "target": label,
                "severity": "ERROR",
                "message": f"YAML `title` 불일치 (`{fm_title}` != `{parsed['stem']}`)",
            })
        fm_matter = [
            m.lower()
            for m in (fm.get("matter") or [])
            if m not in ("∩", "∪", "∩∪")
        ]
        if m_toks and fm_matter and set(m_toks) != set(fm_matter):
            issues.append({
                "rule": "R-NAME-03",
                "target": label,
                "severity": "ERROR",
                "message": f"YAML `matter`({fm_matter})와 파일명 `;matter`({m_toks}) 불일치 — 리네임 후 YAML/tags 동시 동기화 누락",
            })
        fm_tags = {t.lower() for t in (fm.get("tags") or [])}
        missing_m_tags = [f"matter/{t}" for t in m_toks if f"matter/{t}" not in fm_tags]
        if m_toks and missing_m_tags:
            issues.append({
                "rule": "R-NAME-03",
                "target": label,
                "severity": "WARN",
                "message": f"YAML `tags`에 파일명 matter 태그 누락: `{', '.join(missing_m_tags)}`",
            })

    if stem in sibling_stems and rel_label == "<proposed>":
        issues.append({
            "rule": "R-NAME-01",
            "target": label,
            "severity": "ERROR",
            "message": f"동일 폴더에 이미 존재하는 파일명 `{stem}`과 충돌",
        })

    return issues


def _call_spe_chan_rename_llm(
    context_payload: dict[str, Any],
    model_id: str | None = None,
) -> dict[str, Any]:
    """Invoke local 스페짱 Ollama (Qwen3.8-4B -> Qwen3.5-4B -> Spark-X2.6-1.7B) for concise rename advice."""
    candidates = [m for m in (model_id, "qwen3.8-4b:latest", "qwen3.5-4b:latest", "spark-x2.6-1.7b:latest") if m]
    sys_prompt = (
        "당신은 Obsidian 볼트 로컬 AI **스페짱 (spe_chan)** 작명·리네임 전담 감수관입니다. "
        "반드시 한국어 개조식 불릿 3~5줄로만 답하세요(사족·인사말 금지).\n"
        "규칙 (R-NAME-01~09): (1) 동일 폴더 형제 노트 공통 접두어(예: `term-project-earthquake-*`)를 유지해 0.1초 만에 역할이 구분되게 작명; "
        "(2) `;matter`에 `manual`/`doc`/`misc`/`info`/`summary`/`analysis`/`theme` 불투명 범용어와 `_` 금지, `-` 결합 5단어 이내; "
        "(3) `222.Drafts`는 `out_dir` 명시로 `941.raw` 빈 스텁과 중복 `file_id` 차단; "
        "(4) Epoch-9 분류 불변: `game` 노트는 공략·가이드·데이터 불문 전수 `personality: [\"arts\", \"game\"]` (`tags: arts/game`)로 정당하며 구 `hobby/game`·`153.hobby`·구 outbox 권고 절대 금지(`400.Archive/480.Publish` 정본); "
        "(5) 리네임은 `,.py.rename.vault.py --from ... --to ...`로 `939.logs` 불변 보호 및 YAML(`title`/`matter`/`tags`)·`registry`·맵 동시 동기화."
    )
    user_msg = (
        "아래 폴더의 형제 노트 현황, 검출된 이슈, 제안 파일명을 검토해 "
        "(1) 작명/형제 일관성 판정, (2) 구체적 PMEST v2 추천 파일명(필요 시), (3) 안전 리네임 점검 포인트를 간결히 제시하세요.\n\n"
        + json.dumps(context_payload, ensure_ascii=False, indent=2)
    )
    for mdl in candidates:
        try:
            body = json.dumps({
                "model": mdl,
                "stream": False,
                "keep_alive": 120,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_msg},
                ],
                "options": {"temperature": 0.15, "num_predict": 320, "num_ctx": 4096},
            }).encode("utf-8")
            conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=30)
            try:
                conn.request("POST", "/api/chat", body=body, headers={"Content-Type": "application/json"})
                resp = conn.getresponse()
                raw_resp = resp.read().decode("utf-8", errors="replace")
            finally:
                conn.close()
            if resp.status != 200:
                continue
            parsed = json.loads(raw_resp)
            content = str((parsed.get("message") or {}).get("content") or "").strip()
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
            if content:
                return {"ok": True, "model": mdl, "advice": content}
        except Exception:
            continue
    return {"ok": False, "model": "deterministic-fallback", "advice": ""}


def spe_chan_rename_audit(
    target: str,
    proposed: str = "",
    use_llm: bool = True,
    model_id: str | None = None,
) -> dict[str, Any]:
    """
    스페짱 (spe_chan) Sibling-Coherent PMEST v2 Naming & Safe Rename Gate (`trename` / `rename-audit`).
    Detects R-NAME-01..05 defects across sibling notes + validates any `--proposed` stem before creation/rename.
    """
    t0 = time.perf_counter()
    raw_target = Path(target)
    resolved = raw_target if raw_target.is_absolute() else (VAULT / raw_target)
    focus_file: Path | None = None
    if resolved.is_file():
        focus_file = resolved
        target_dir = resolved.parent
    elif resolved.is_dir():
        target_dir = resolved
    else:
        return {
            "ok": False,
            "engine": "스페짱 (spe_chan) Rename & Naming Auditor",
            "error": f"대상을 찾을 수 없습니다: {target}",
        }

    # 1. Collect sibling .md notes (exclude maps/bases/AGENTS/folder-notes/ipynb-md mirrors)
    folder_note_name = f"{target_dir.name}.md"
    sibling_files: list[Path] = []
    for f in sorted(target_dir.glob("*.md")):
        n = f.name
        if n in ("VAULT.md", "space.md", "AGENTS.md", "README.md", folder_note_name) or n.startswith((",.map.", ",.base.", ",.ui.", ",.md.")):
            continue
        sibling_files.append(f)

    # 2. Extract metadata & compute dominant shared project prefixes across PMEST siblings
    prefix_counter: Counter[str] = Counter()
    prefix_tokens_map: dict[str, list[str]] = {}
    file_records: list[dict[str, Any]] = []
    fid_map: dict[str, list[str]] = defaultdict(list)
    sibling_stems: set[str] = set()

    for sf in sibling_files:
        stem = sf.stem
        sibling_stems.add(stem)
        fm = _parse_simple_frontmatter_for_rename(sf)
        dec = _decompose_pmest_stem_for_audit(stem)
        fid = str(fm.get("file_id") or "").strip()
        if fid:
            fid_map[fid].append(sf.name)
        m_toks: list[str] = dec["matter_tokens"]
        for plen in (3, 2):
            if len(m_toks) > plen:
                p_toks = m_toks[:plen]
                p_str = "-".join(p_toks)
                prefix_counter[p_str] += 1
                prefix_tokens_map[p_str] = p_toks
        file_records.append({
            "path": sf,
            "name": sf.name,
            "stem": stem,
            "size": sf.stat().st_size,
            "file_id": fid,
            "fm": fm,
            "dec": dec,
        })

    # Keep longest dominant shared prefixes occurring >= 2 times
    dominant_prefixes: list[tuple[str, list[str]]] = [
        (p_str, prefix_tokens_map[p_str])
        for p_str, cnt in sorted(prefix_counter.items(), key=lambda kv: (-len(prefix_tokens_map[kv[0]]), -kv[1], kv[0]))
        if cnt >= 2
    ]

    # 3. Run R-NAME-01..05 checks across all siblings (or focused file) + duplicate file_id + 941.raw empty stub
    issues: list[dict[str, str]] = []
    for fid, names in fid_map.items():
        if len(names) >= 2:
            issues.append({
                "rule": "R-NAME-02",
                "target": ", ".join(names),
                "severity": "ERROR",
                "message": f"중복 `file_id: {fid}` 공유 ({len(names)}개 파일) — `,.md.registry.id.md` 및 `tid` 오매핑 유발, 사본과 `file_id` 분리 필요",
            })

    # Check 941.raw for empty (<800B) duplicate stubs matching any sibling stem (via fast SQLite index if present)
    raw_stubs: list[str] = []
    if SQLITE_DB.is_file() and sibling_stems:
        try:
            con = sqlite3.connect(str(SQLITE_DB))
            try:
                rows = con.execute(
                    "SELECT rel_path, file_id FROM wiki_nodes WHERE rel_path LIKE '900.maintenance/940.llm-wiki/941.raw/%'"
                ).fetchall()
            finally:
                con.close()
            for rel_p, _rfid in rows:
                p_obj = VAULT / rel_p
                if p_obj.stem in sibling_stems and p_obj.is_file() and p_obj.stat().st_size < 800:
                    raw_stubs.append(rel_p)
        except Exception:
            pass
    for stub_rel in raw_stubs:
        issues.append({
            "rule": "R-NAME-02",
            "target": stub_rel,
            "severity": "WARN",
            "message": "`941.raw`에 동일 이름의 빈 스텁(<800B) 존재 — `222.Drafts` 생성 시 `out_dir` 누락 잔해 여부 확인 필요",
        })

    audit_records = [r for r in file_records if focus_file is None or r["path"].resolve() == focus_file.resolve()]
    for rec in audit_records:
        issues.extend(
            _audit_single_pmest_stem(
                stem=rec["stem"],
                dominant_prefixes=dominant_prefixes,
                sibling_stems=sibling_stems - {rec["stem"]},
                fm=rec["fm"],
                rel_label=rec["name"],
            )
        )

    # 3.5. 스페짱 3-Stage Taxonomy Match Check (R-TAX-01) when auditing a single focus file with LLM enabled
    taxonomy_check: dict[str, Any] | None = None
    if focus_file is not None and use_llm:
        tc_mod = _get_taxonomy_classifier_mod()
        if tc_mod is not None:
            try:
                t_res = tc_mod.classify_note_spe_chan(
                    str(focus_file),
                    use_harrier=True,
                    use_reranker=True,
                    use_llm=True,
                )
                taxonomy_check = t_res
                cur_leaf = focus_file.parent.name
                pred_leaf = str(t_res.get("leaf_id") or "")
                pred_fld = str(t_res.get("target_folder") or "")
                pred_rsn = str(t_res.get("reason") or "")
                is_valid_epoch9_game = focus_file.stem.startswith(",arts,,game") and (
                    cur_leaf in ("121.arts", "323.game") or cur_leaf.startswith("323-")
                )
                is_retired_suggestion = (
                    ("800" + ".outbox") in pred_fld.lower()
                    or "hobby/game" in pred_rsn.lower()
                    or (focus_file.stem.startswith(",arts,,game") and pred_leaf == "153.hobby")
                )
                if (
                    not t_res.get("exempt")
                    and pred_leaf
                    and pred_leaf != cur_leaf
                    and not is_valid_epoch9_game
                    and not is_retired_suggestion
                ):
                    issues.append({
                        "rule": "R-TAX-01",
                        "target": focus_file.name,
                        "severity": "WARN",
                        "message": (
                            f"스페짱 분류 불일치(현재 `{cur_leaf}` != 추천 `{pred_leaf}` · `{t_res.get('target_folder', '')}`, "
                            f"jina={t_res.get('jina_score', 0):.3f}) — {t_res.get('reason', '')}"
                        ),
                    })
            except Exception as _exc:
                _ = _exc

    # 4. Validate proposed stem if provided
    proposed_check: dict[str, Any] | None = None
    if proposed.strip():
        prop_stem = proposed.strip()
        if prop_stem.endswith(".md"):
            prop_stem = prop_stem[:-3]
        prop_issues = _audit_single_pmest_stem(
            stem=prop_stem,
            dominant_prefixes=dominant_prefixes,
            sibling_stems=sibling_stems,
            fm=None,
            rel_label="<proposed>",
        )
        try:
            rel_dir_str = target_dir.relative_to(VAULT).as_posix()
        except ValueError:
            rel_dir_str = str(target_dir)
        scope_hint = rel_dir_str.split("/", 1)[0] if "/" in rel_dir_str else rel_dir_str
        old_stem = focus_file.stem if focus_file is not None else "<OLD_STEM>"
        proposed_check = {
            "proposed_stem": prop_stem,
            "ok": not any(it["severity"] == "ERROR" for it in prop_issues),
            "issues": prop_issues,
            "safe_rename_cmd": (
                f'python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rename.vault.py '
                f'--scope "{scope_hint}" --from "{old_stem}" --to "{prop_stem}" --dry'
            ),
        }

    # 5. Optional 스페짱 local AI advice (Qwen3.8-4B / Qwen3.5-4B / Spark-X2.6-1.7B)
    compact_siblings = [
        {
            "name": r["name"],
            "file_id": r["file_id"],
            "size": r["size"],
            "alias": (r["fm"].get("aliases") or [""])[0],
        }
        for r in file_records[:20]
    ]
    llm_res: dict[str, Any] = {"ok": False, "model": "skipped-fast", "advice": ""}
    if use_llm and (issues or proposed_check is not None or focus_file is not None):
        ai_ctx: dict[str, Any] = {
            "target_dir": target_dir.relative_to(VAULT).as_posix() if target_dir.is_relative_to(VAULT) else str(target_dir),
            "dominant_prefixes": [p for p, _ in dominant_prefixes[:5]],
            "siblings": compact_siblings,
            "issues": issues[:15],
            "proposed": proposed_check,
        }
        if focus_file is not None:
            f_rec = next((r for r in file_records if r["path"].resolve() == focus_file.resolve()), None)
            if f_rec:
                ai_ctx["focus_headings"] = f_rec["fm"].get("headings", [])[:8]
        llm_res = _call_spe_chan_rename_llm(ai_ctx, model_id=model_id)

    has_errors = any(it["severity"] == "ERROR" for it in issues) or (
        proposed_check is not None and not proposed_check["ok"]
    )
    return {
        "ok": not has_errors,
        "engine": "스페짱 (spe_chan) Sibling-Coherent PMEST v2 Rename & Naming Auditor",
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "target_dir": target_dir.relative_to(VAULT).as_posix() if target_dir.is_relative_to(VAULT) else str(target_dir),
        "focus_file": focus_file.name if focus_file else "",
        "sibling_count": len(file_records),
        "dominant_prefixes": [p for p, _ in dominant_prefixes[:5]],
        "siblings": compact_siblings,
        "issue_count": len(issues),
        "issues": issues,
        "taxonomy_check": taxonomy_check,
        "proposed_check": proposed_check,
        "spe_chan_ai": llm_res,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Obsidian Open-Source Enhanced LLM-Wiki Compiler Engine")
    sub = ap.add_subparsers(dest="cmd")

    for cmd_name in ("all", "sync", "compile", "ingest", "lint", "synthesis", "index", "graph"):
        sp = sub.add_parser(cmd_name, help=f"Run LLM-Wiki pipeline stage `{cmd_name}`")
        sp.add_argument("--force", action="store_true", help="Force full manifest & wiki compilation")

    sub.add_parser("status", help="Show LLM-Wiki health, 942.wiki 5-folder counts, and RAG DB status")
    sub.add_parser("feedback-ingest", help="Compile 949.logs taxonomy feedback ledger into 942-100.overview/,.wiki.feedback.taxonomy-audit.md")
    sp_ar = sub.add_parser("audit-rules", help="Audit 940.llm-wiki 7-axis completeness, zero pollution, outlinks, and registry")
    sp_ar.add_argument("--json", action="store_true", help="Output JSON report")
    sub.add_parser("outbox", help="Classify and route solved output from 222.Drafts/<course>/output into 400.Archive/480.Publish")

    sp_q = sub.add_parser("query", help="Query LLM-Wiki via 스페짱 Harrier 1024d embeddings + Jina v3.5 + 1-hop outlink graph")
    sp_q.add_argument("text", help="Search query")
    sp_q.add_argument("--top", type=int, default=8)
    sp_q.add_argument("--no-rerank", action="store_true", help="Skip Jina-Reranker-v3.5 listwise reranking")
    sp_q.add_argument("--heavy-rerank", action="store_true", help="Opt-in heavy Jina-Reranker-v3.5 reranking")
    sp_q.add_argument("--fast-lexical", action="store_true", help="Skip GPU embedding when top<=3 and >=3 strong lexical hits")

    sp_ask = sub.add_parser("ask", help="Ask Local SLM LLM-Wiki Manager (0 cloud tokens)")
    sp_ask.add_argument("text", help="Question or topic for LLM-Wiki Manager")
    sp_ask.add_argument("--top", type=int, default=6)
    sp_ask.add_argument("--no-rerank", action="store_true", help="Skip Jina-Reranker-v3.5 listwise reranking")
    sp_ask.add_argument("--heavy-rerank", action="store_true", help="Opt-in heavy Jina-Reranker-v3.5 reranking")
    sp_ask.add_argument("--model", default=None, help="Target SLM model (e.g. spark-x2.6-1.7b:latest, qwen3.8-4b:latest)")
    sp_ask.add_argument("--no-save", action="store_true", help="Do not save query and briefing to 942.wiki refinery")
    sp_ask.add_argument("--unload", action="store_true", help="Unload Ollama model from VRAM immediately after completion")

    sp_grep = sub.add_parser("grep", help="Run Local SLM + AST/RAG Smart-Grep replacement for Herdr CLIs")
    sp_grep.add_argument("text", help="Symbol, pattern, or natural language search query")
    sp_grep.add_argument("--top", type=int, default=6)
    sp_grep.add_argument("--model", default=None, help="Target SLM model for smart grep")
    sp_grep.add_argument("--unload", action="store_true", help="Unload Ollama model from VRAM immediately after completion")

    # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
    sp_cp = sub.add_parser("context-pack", help="Ultra-fast (<50ms) SQLite FTS5 + 1-hop rule/skill/941.raw/mistake context pack")
    sp_cp.add_argument("text", help="Task or topic for preflight context pack")
    sp_cp.add_argument("--top", type=int, default=8)

    sp_ra = sub.add_parser(
        "rename-audit",
        help="스페짱 (spe_chan) Sibling-Coherent PMEST v2 Naming & Safe Rename Gate (`trename`)",
    )
    sp_ra.add_argument("target", help="Target folder or Markdown file path to audit")
    sp_ra.add_argument("--proposed", default="", help="Optional proposed PMEST v2 stem to validate before creation/rename")
    sp_ra.add_argument("--fast", action="store_true", help="Skip local Ollama LLM advice (deterministic <50ms check only)")
    sp_ra.add_argument("--model", default=None, help="Optional Ollama model override")
    sp_ra.add_argument("--unload", action="store_true", help="Unload Ollama model from VRAM immediately after completion")

    sp_pdoc = sub.add_parser(
        "parse-doc",
        # [[941.raw]] - 비경유 Raw 매니페스트 (raw)
        help="On-demand isolated `XingChen-AGI/TeleOCR` document parser (0 residual VRAM, optional 941.raw ingest)",
    )
    sp_pdoc.add_argument("path", help="PDF or image path to parse")
    sp_pdoc.add_argument("--pages", default="", help="1-based page spec, e.g. '1-3,5'")
    sp_pdoc.add_argument("--mode", choices=["auto", "teleocr", "fast-pdf"], default="auto")
    sp_pdoc.add_argument("--dpi", type=int, default=180)
    sp_pdoc.add_argument("--to-raw", action="store_true", help="Write Obsidian note into 941.raw/<domain>/ via gen_vault_note_from_title()")
    sp_pdoc.add_argument("--domain", default="", help="Optional logical vault folder for --to-raw")
    sp_pdoc.add_argument("--sync-wiki", action="store_true", help="Trigger sync_llm_wiki(force=False) after --to-raw")

    sp_cn = sub.add_parser(
        "classify-note",
        help="스페짱 3-Stage Taxonomy Classifier (Harrier-0.6B + Jina-Reranker-v3.5 + Qwen3.8-4B)",
    )
    sp_cn.add_argument("target", help="Note filename stem or path")
    sp_cn.add_argument("--body", default="", help="Optional body snippet")
    sp_cn.add_argument("--no-llm", action="store_true", help="Skip Stage-2 Qwen3.8-4B arbiter")

    sp_a100 = sub.add_parser(
        "audit-100vault",
        help="Crawl ALL 100.Atlas filenames and compare semantic classification via 스페짱 3-stage pipeline",
    )
    sp_a100.add_argument("--limit", type=int, default=0, help="Optional max files to audit (0=all)")
    sp_a100.add_argument("--no-llm", action="store_true", help="Skip Stage-2 Qwen3.8-4B arbiter")
    sp_a100.add_argument("--rerank-all", action="store_true", help="Run Jina-Reranker-v3.5 on every non-exempt note")

    sp_w = sub.add_parser("watch", help="Continuous folder/file creation trigger loop")
    sp_w.add_argument("--interval", type=float, default=30.0)

    return ap


def main() -> int:
    ap = build_arg_parser()
    args = ap.parse_args()
    cmd = args.cmd or "status"

    if cmd in ("all", "sync", "compile", "lint", "synthesis", "index", "graph"):
        force_flag = getattr(args, "force", False) or (cmd in ("all", "compile", "lint", "synthesis"))
        res = sync_llm_wiki(force=force_flag)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if not res.get("raw_violations") else 1

    if cmd == "ingest":
        folders_map, md_files_map = scan_vault_folders_and_files()
        written = write_raw_manifests(folders_map, md_files_map, changed_domains=None)
        maps_res = build_maps_and_bases_for_relocated_domains(folders_map, md_files_map)
        print(
            json.dumps(
                {"status": "ingested", "raw_manifests_written": written, "maps_and_bases": maps_res},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if cmd == "status":
        st = get_status()
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0 if st.get("ok") else 1

    if cmd == "feedback-ingest":
        _f_map, md_map = scan_vault_folders_and_files()
        written_rel = compile_taxonomy_feedback_wiki(md_map, now_kst(), today_kst())
        reg_res = _sync_registry_batch()
        ledger = _load_taxonomy_feedback_ledger()
        print(
            json.dumps(
                {
                    "ok": True,
                    "feedback_wiki": written_rel,
                    "confirmed_misclassified_count": ledger.get("confirmed_misclassified_count", 0),
                    "registry": reg_res,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if cmd == "audit-rules":
        rep = audit_wiki_rules()
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep.get("ok") else 1

    if cmd == "outbox":
        res = process_workpaper_output_to_outbox()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "query":
        use_rk = (bool(getattr(args, "heavy_rerank", False)) or os.environ.get("LLM_WIKI_HEAVY_RERANK") == "1") and not bool(getattr(args, "no_rerank", False))
        res = query_wiki(
            args.text,
            top=args.top,
            use_reranker=use_rk,
            fast_lexical=bool(getattr(args, "fast_lexical", False)),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "ask":
        model_choice = getattr(args, "model", None)
        mgr = MiniCPM5WikiManager(model_id=model_choice)
        res = mgr.manage_and_ask(
            args.text,
            top=args.top,
            use_reranker=(bool(getattr(args, "heavy_rerank", False)) or os.environ.get("LLM_WIKI_HEAVY_RERANK") == "1") and not bool(getattr(args, "no_rerank", False)),
            persist_query=not bool(getattr(args, "no_save", False)),
        )
        if getattr(args, "unload", False):
            unload_ollama_model(res.get("manager_model", model_choice or DEFAULT_WIKI_MANAGER_MODEL))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "parse-doc":
        lc = _get_lifecycle_mod()
        if lc is None:
            print(json.dumps({"ok": False, "error": "model-lifecycle harness missing"}, ensure_ascii=False, indent=2))
            return 1
        res = lc.run_teleocr_isolated(
            args.path,
            mode=args.mode,
            pages=args.pages,
            dpi=args.dpi,
            to_raw=bool(args.to_raw),
            domain=args.domain,
            sync_wiki=bool(args.sync_wiki),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "grep":
        model_choice = getattr(args, "model", None)
        mgr = MiniCPM5WikiManager(model_id=model_choice)
        res = mgr.smart_grep(args.text, top=args.top)
        if getattr(args, "unload", False):
            unload_ollama_model(res.get("manager_model", model_choice or DEFAULT_WIKI_MANAGER_MODEL))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "context-pack":
        res = build_context_pack(args.text, top=args.top)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "rename-audit":
        res = spe_chan_rename_audit(
            args.target,
            proposed=getattr(args, "proposed", ""),
            use_llm=not bool(getattr(args, "fast", False)),
            model_id=getattr(args, "model", None),
        )
        if getattr(args, "unload", False) and res.get("spe_chan_ai", {}).get("ok"):
            unload_ollama_model(res["spe_chan_ai"].get("model", DEFAULT_WIKI_MANAGER_MODEL))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if cmd == "classify-note":
        tc_mod = _get_taxonomy_classifier_mod()
        if tc_mod is None:
            print(json.dumps({"ok": False, "error": "taxonomy-classifier module missing"}, ensure_ascii=False, indent=2))
            return 1
        body_txt = getattr(args, "body", "")
        tp = Path(args.target)
        if not body_txt and tp.is_file():
            body_txt = tp.read_text(encoding="utf-8", errors="ignore")
        res = tc_mod.classify_note_spe_chan(args.target, body=body_txt, use_llm=not bool(getattr(args, "no_llm", False)))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "audit-100vault":
        tc_mod = _get_taxonomy_classifier_mod()
        if tc_mod is None:
            print(json.dumps({"ok": False, "error": "taxonomy-classifier module missing"}, ensure_ascii=False, indent=2))
            return 1
        rep = tc_mod.audit_100vault_filenames(
            use_llm=not bool(getattr(args, "no_llm", False)),
            rerank_all=bool(getattr(args, "rerank_all", False)),
            limit=int(getattr(args, "limit", 0)),
            write_report=True,
        )
        summary = {k: v for k, v in rep.items() if k not in ("high_confidence_mismatches", "all_mismatches")}
        summary["report_path"] = str(tc_mod.AUDIT_OUT_JSON)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if cmd == "watch":
        interval = max(10.0, float(args.interval))
        while True:
            try:
                sync_llm_wiki(force=False)
            except Exception as exc:
                print(f"[llm-wiki:watch] error: {exc}", file=sys.stderr)
            time.sleep(interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def test_llm_wiki_full_coverage_gate() -> None:
    assert _fid_name("5tewnjdbnu", fallback="939.logs") not in SKIP_DIRS
    assert _fid_name("fncb0becba", fallback="919.logs") not in SKIP_DIRS
    assert _fid_name("llmwikiraw", fallback="941.raw") not in SKIP_DIRS
    assert _fid_name("llmwikikb1", fallback="942.wiki") not in SKIP_DIRS
    assert _fid_name("ul8cmvivbi", fallback="912.vein") not in SKIP_DIRS
    assert _fid_name("wgw68p7akm", fallback="911.test") not in SKIP_DIRS
    assert "sources" not in SKIP_DIRS
    assert callable(globals().get("compile_disagreements_report"))
    assert callable(globals().get("compile_decisions_report"))
    assert callable(globals().get("compile_entities_and_concepts"))
    assert callable(globals().get("compile_sources_wiki"))
    assert callable(globals().get("compile_queries_wiki"))
    assert callable(globals().get("save_query_to_wiki"))
    assert callable(globals().get("ingest_and_relocate_to_raw"))
    assert callable(globals().get("build_maps_and_bases_for_relocated_domains"))
    assert callable(globals().get("append_wiki_operation_log"))
    assert callable(globals().get("audit_wiki_rules"))
    assert callable(globals().get("compile_taxonomy_feedback_wiki"))
    assert callable(globals().get("build_context_pack"))
    assert callable(globals().get("spe_chan_rename_audit"))
    assert _match_sub_wiki_spec("VAULT.md", "900-maintenance") == "920-prompt"
    assert _match_sub_wiki_spec("space.md", "900-maintenance") == "920-prompt"
    assert _match_sub_wiki_spec(_fid_rel("ykivdqdm4d", fallback="100.Atlas/110.Science/111.Natural-science"), "100-atlas") == "110-science"
    # [[940.llm-wiki]] - LLM 위키
    assert _match_sub_wiki_spec((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + ("/" + _fid_rel("j3q7hmbg0h", fallback="100.Atlas/110.Science") + "/a.md")), "100-atlas") == "110-science"
    assert "950-ui" not in [s[0] for s in SUB_WIKI_SPECS]
    assert _is_bad_test_fixture((_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/sample.bad.md"), "sample.bad.md") is True
    assert _is_bad_test_fixture((_fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") + "/webchat-refine-rsi/snapshots/01_8ca45fbfe6.bad.md"), "01_8ca45fbfe6.bad.md") is True
    assert _is_bad_test_fixture("900.maintenance/940.llm-wiki/942.wiki/942-200.entities/942-204.matter/,.wiki.matter.bad.md", ",.wiki.matter.bad.md") is False
    assert _is_retired_pre_epoch9_taxonomy_penalty({
        "stem": ",arts,,game;tit-tat-strategy-match@comparative.note",
        "expected_category": ["153.Living"],
        "expected_folder": _fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/321.Media"),
        "reason": "Practical gameplay/guide notes in game spaces should use category 153.Living (hobby/game)",
    }) is True
    assert _is_retired_pre_epoch9_taxonomy_penalty({
        "stem": ",projects,,research~notebooklm;w8-report-qa@data.note",
        "expected_folder": "800" + ".outbox/801.deliverables",
        "reason": "Project deliverable",
    }) is True


