#!/usr/bin/env python3
"""
Schema, rename-proof path resolvers, shard definitions, and bilingual synonym table.
# NEW_TOOL_JUSTIFIED: Package submodule defining 0-AI outlink RAG registry shard specs and synonym table (distinct from legacy LanceDB ,.py.rag.schema.py).
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from datetime import timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))


def resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            cand = Path(raw).expanduser().resolve()
            if cand.is_dir():
                return cand
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if (p / "VAULT.md").is_file() or (p / "space.md").is_file() or (p / "900.maintenance").is_dir():
            return p
    return Path.cwd().resolve()


def _load_fid_resolver_mod() -> Any | None:
    import importlib.util as _fid_iu

    if "hrn_folder_resolver" in sys.modules:
        return sys.modules["hrn_folder_resolver"]
    _v = resolve_vault_root()
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    if not _fr_p.is_file():
        return None
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        return None
    _m = _fid_iu.module_from_spec(_sp)
    sys.modules[_sp.name] = _m
    try:
        _sp.loader.exec_module(_m)
    except Exception:  # noqa: BLE001 - fail-open fallback to caller path when bootstrap module fails
        sys.modules.pop(_sp.name, None)
        return None
    return _m


def fid_rel(fid: str, fallback: str = "", vault: Path | None = None) -> str:
    mod = _load_fid_resolver_mod()
    if mod is not None and hasattr(mod, "rel_dir_by_id"):
        try:
            return str(mod.rel_dir_by_id(fid, fallback=fallback, vault=vault or resolve_vault_root())).replace("\\", "/")
        except Exception:  # noqa: BLE001 - fail-open fallback string when resolver lookup errors
            return fallback.replace("\\", "/")
    return fallback.replace("\\", "/")


def win_long_path(path: Path) -> str:
    """Return Windows extended-length path when needed (R-WIN-MAXPATH-01 safe)."""
    s = os.path.abspath(str(path))
    if os.name == "nt" and not s.startswith("\\\\?\\") and len(s) >= 240:
        return "\\\\?\\" + s
    return s


VAULT_ROOT: Path = resolve_vault_root()
DATA_REL: str = fid_rel("8rhnifpzxq", vault=VAULT_ROOT)
JSON_DIR_REL: str = fid_rel("poqfus22ai", vault=VAULT_ROOT)
RAG_REG_DIR: Path = VAULT_ROOT / DATA_REL / "rag-registry"
FTS_DB_PATH: Path = RAG_REG_DIR / ",.sqlite.rag-registry.fts5.db"
TSV_INDEX_PATH: Path = RAG_REG_DIR / ",.tsv.rag-registry.tsv"
DF_JSON_PATH: Path = RAG_REG_DIR / ",.json.rag-registry-df.json"
CONCEPTS_JSON_PATH: Path = RAG_REG_DIR / ",.json.rag-registry-concepts.json"
META_JSON_PATH: Path = RAG_REG_DIR / ",.json.rag-registry-meta.json"

SKIP_DIRS: frozenset[str] = frozenset({
    ".git",
    ".obsidian",
    ".trash",
    ".stversions",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    "out",
    "target",
    ".next",
    "vendor",
    "audit-wt",
    ".inspector_queue",
    "_archive",
    "_archived_mobile_plugins_20261220",
    "htmlcov",
    "cold-archive",
    "921-900.log",
})

TEXT_EXTS: frozenset[str] = frozenset({
    ".md", ".py", ".rs", ".go", ".mjs", ".ts", ".tsx", ".js",
    ".bat", ".ps1", ".vbs", ".ahk", ".yaml", ".yml", ".base",
    ".toml", ".html", ".xml",
})

GENERIC_HEADINGS: frozenset[str] = frozenset({
    "개요", "1. 개요", "0. 개요", "목차", "요약",
    "세부 분석 내용", "세부 분석 내용 (1단계)",
    "폴더 특징", "보존 색인 (guardian)", "보존 색인",
})

SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    "네이밍": ("naming", "pmest", "txskill", "ruskcst003", "rename"),
    "파일명": ("naming", "pmest", "filename", "rename"),
    "규칙": ("ruskill", "constitution", "rule", "policy"),
    "헌법": ("ruskill", "constitution"),
    "폴더": ("folder", "agents", "restructure", "directory"),
    "아웃링크": ("outlink", "ids_outlink", "wikilink", "registry"),
    "노래": ("vocal", "music", "jpop", "coaching"),
    "음악": ("music", "tmedia", "ace-step", "jpop"),
    "이미지": (
        "ai-illustration-mastery",
        "utrimgai01",
        "preflight",
        "illustration",
        "image",
        "comfyui",
        "wai",
        "tcloud",
        "lora",
        "illustrious",
    ),
    "이미지생성": (
        "ai-illustration-mastery",
        "utrimgai01",
        "preflight",
        "illustration",
        "image",
        "comfyui",
        "wai",
        "tcloud",
        "lora",
        "illustrious",
    ),
    "일러스트": (
        "ai-illustration-mastery",
        "utrimgai01",
        "preflight",
        "illustration",
        "image",
        "comfyui",
        "wai",
        "tcloud",
        "lora",
        "illustrious",
    ),
    "그림": (
        "ai-illustration-mastery",
        "utrimgai01",
        "preflight",
        "illustration",
        "image",
        "comfyui",
        "wai",
        "tcloud",
        "lora",
        "illustrious",
    ),
    "프리플라이트": (
        "preflight",
        "agy-preflight-01",
        "preflight-gate",
        "ai-illustration-mastery",
        "utrimgai01",
        "checklist",
        "gate",
    ),
    "애니": ("anime", "video", "wan", "tcloud"),
    "영상": ("video", "anime", "youtube"),
    "유튜브": ("youtube", "inbox", "playlist", "classifier"),
    "디스코드": ("discord", "bridge", "notify", "consent", "rail17"),
    "디코": ("discord", "bridge", "recorder"),
    "백업": ("backup", "kopia", "syncthing", "tsync"),
    "동기화": ("sync", "syncthing", "tsync", "mobile"),
    "용량": ("storage", "tstorage", "tdisk", "tier", "disk"),
    "모바일": ("mobile", "obsidian", "ssm", "projection"),
    "대학": ("university", "tstudy", "notebooklm", "anki"),
    "노트북": ("notebooklm", "tstudy", "nlm"),
    "스킬": ("skill", "utrskill", "taskill", "cskill", "corskill", "wfskill"),
    "훅": ("hook", "blunder-guard", "rail", "governor"),
    "가드": ("guard", "blunder-guard", "safety-governor", "tgovern", "raw-guard"),
    "검색": ("research", "rag", "registry", "tfastgrep", "tresearch", "tlist"),
    "리서치": ("research", "tresearch", "tfastgrep", "rag"),
    "깃": ("git", "github", "publish", "guard"),
    "브라우저": ("browseros", "neo", "mcp"),
    "그래프": ("graph", "color", "outlink"),
    "플러그인": ("plugin", "obsidian", "vault-file-tree"),
    "클라우드": ("cloud", "tcloud", "tgpu", "colab", "modal", "vserver"),
    "에이전트": ("agent", "tops", "leader", "builder", "worker", "drone"),
    "전역": ("global", "vault", "constitution", "audit"),
    "파이썬": ("python", "py", "tcheck", "inspector"),
    "테스트": ("test", "tcheck", "pytest", "protocol-gate", "test-code-inspector"),
    "검수": ("inspector", "tcheck", "protocol-gate", "test-code-inspector", "audit"),
    "14단계": ("test-code-inspector", "protocol-gate", "tcheck", "14-layer"),
}

SHARD_SPECS: tuple[dict[str, Any], ...] = (
    {"id": "000", "file": ",.md.rag.registry.000.md", "fid": "ragreg0001", "title": "000 (Inbox)", "desc": "임시 수신함·분류 대기 인박스 (000 + Raw 미러 통합)", "agents_fid": "000inbox00", "rules": ("ruskcst001",)},
    {"id": "100", "file": ",.md.rag.registry.100.md", "fid": "ragreg0100", "title": "100 (Atlas)", "desc": "학문(110·120)·실무(150) 지식 본체 (Raw 미러 통합)", "agents_fid": "dttqnjmvhe", "rules": ("ruskcst001", "ruskcst003", "ruskcst005")},
    {"id": "200", "file": ",.md.rag.registry.200.md", "fid": "ragreg0200", "title": "200 (Docket)", "desc": "루틴(210)·실무/대학 산출물(220)·프로젝트(230)·계획(240)", "agents_fid": "200docket0", "rules": ("ruskcst001", "ruskcst007")},
    {"id": "300", "file": ",.md.rag.registry.300.md", "fid": "ragreg0300", "title": "300 (Field)", "desc": "집중 영역(310: 프로젝트·학습)·관심 공간(320)", "agents_fid": "300field00", "rules": ("ruskcst001", "ruskcst003")},
    {"id": "400", "file": ",.md.rag.registry.400.md", "fid": "ragreg0400", "title": "400 (Archive)", "desc": "자료실(410)·비주얼(420)·확정 산출물(470)·배포(480)·로그(490)", "agents_fid": "ibfhlxj8se", "rules": ("ruskcst002",)},
    {"id": "500", "file": ",.md.rag.registry.500.md", "fid": "ragreg0500", "title": "500 (Hub)", "desc": "플랫 Bento 대시보드 허브 (home·today·university·spaces·knowledge)", "agents_fid": "", "rules": ("ruskcst002",)},
    {"id": "900", "file": ",.md.rag.registry.900.md", "fid": "ragreg0900", "title": "900 (Maintenance 마스터)", "desc": "900번대 유지보수 마스터 목차·공통 규칙 및 세분화 샤드 허브", "agents_fid": "q0xak1fez2", "rules": ("ruskcst002", "ruskcst010")},
    {"id": "911", "file": ",.md.rag.registry.911.test.md", "fid": "ragreg0911", "title": "911 (Test)", "desc": "테스트 스위트·스테이징·멀티 CLI 공용 상태판", "agents_fid": "q0xak1fez2", "rules": ("ruskcst009",)},
    {"id": "912-001", "file": ",.md.rag.registry.912-001.py.md", "fid": "ragreg9121", "title": "912-001 (Python 엔진)", "desc": "핵심 Python 자동화 엔진 및 *_pkg 모듈 전체 (도메인별 그룹)", "agents_fid": "q0xak1fez2", "rules": ("ruskcst009", "ruskcst010")},
    {"id": "912-vein", "file": ",.md.rag.registry.912.vein-assets.md", "fid": "ragreg9122", "title": "912 (Vein 자산: rs/go/yaml/json/base)", "desc": "Rust(912-002)·Go(912-003)·Node·YAML·MD·JSON·Base·TXT·NPZ·CSV 정본", "agents_fid": "q0xak1fez2", "rules": ("ruskcst009",)},
    {"id": "913", "file": ",.md.rag.registry.913.shell.md", "fid": "ragreg0913", "title": "913 (Shell 런처)", "desc": "BAT·VBS·XML·PS1(Multi-CLI 런처)·AHK·아이콘 실행 래퍼 전체", "agents_fid": "q0xak1fez2", "rules": ("ruskcst009",)},
    {"id": "914", "file": ",.md.rag.registry.914.data.md", "fid": "ragreg0914", "title": "914 (Data)", "desc": "SQLite DB·카탈로그·매니페스트·RAG 레지스트리·AI 소비 데이터", "agents_fid": "q0xak1fez2", "rules": ("ruskcst002",)},
    {"id": "915", "file": ",.md.rag.registry.915.code-harness.md", "fid": "ragreg0915", "title": "915 (Code-harness)", "desc": "전역 커널 가드·raw-guard·safety-governor·id·yaml·virtual-fs 하네스", "agents_fid": "q0xak1fez2", "rules": ("ruskcst009",)},
    {"id": "916", "file": ",.md.rag.registry.916.tools.md", "fid": "ragreg0916", "title": "916 (Tools 통합 도구군)", "desc": "10대 통합 t* CLI 도구군·독립 앱·옵시디언 플러그인 소스", "agents_fid": "q0xak1fez2", "rules": ("ruskcst002", "ruskcst009")},
    {"id": "921-core", "file": ",.md.rag.registry.921.skill-core.md", "fid": "ragreg9210", "title": "921 (Skill Core · Baking · Custom)", "desc": "헌법(800)·울트라(500)·코어(300)·워크플로우(400)·작업(200)·규격(100)·Baking", "agents_fid": "q0xak1fez2", "rules": ("ruskcst011", "ruskcst012")},
    {"id": "921-000", "file": ",.md.rag.registry.921-000.cskill.md", "fid": "ragreg9211", "title": "921-000 (Cskill)", "desc": "코드/런처 1:1 매핑 커맨드 스킬(Cskill) 전체 인덱스", "agents_fid": "q0xak1fez2", "rules": ("ruskcst011",)},
    {"id": "930", "file": ",.md.rag.registry.930.agent.md", "fid": "ragreg0930", "title": "930 (Agent)", "desc": "Multi-CLI 세션 공유판(931)·에이전트 작업/QA 리포트(932)·로그(939 요약)", "agents_fid": "q0xak1fez2", "rules": ("ruskcst008",)},
    {"id": "940", "file": ",.md.rag.registry.940.llm-wiki.md", "fid": "ragreg0940", "title": "940 (Llm-wiki)", "desc": "941 Raw 매니페스트·942 Wiki 5대 아웃링크 정제 허브·949 로그 요약", "agents_fid": "q0xak1fez2", "rules": ("ruskcst002",)},
)

SHARD_BY_ID: dict[str, dict[str, Any]] = {s["id"]: s for s in SHARD_SPECS}


@dataclass
class Entry:
    shard_id: str
    logical_folder: str
    rel_path: str
    filename: str
    stem: str
    ext: str
    fid: str = ""
    doc_type: str = ""
    alias: str = ""
    desc: str = ""
    headings_tags: str = ""
    body_keywords: str = ""
    outlinks: list[str] = field(default_factory=list)
    authority: float = 1.0
    size_bytes: int = 0
    mtime_epoch: float = 0.0
    struct_score: float = 0.0
    view_count: int = 0
    in_degree: int = 0
    quality_score: float = 1.0
    grade: str = "B"
