"""
file_id: "0pfhjbeien"
,.code-harness.yaml.py — YAML 영역 단일 책임 모듈.

흡수: ,.py.yaml.gen.py (frame load/fill) + YAML 파싱/빌드 공통 로직.
ID 관련 로직은 hrn.id (code-harness.id) 에 의존한다.

기능:
  load_frame(name: str) → str
  list_frames() → list[str]
  fill_frame(frame: str, **values) → str
  gen_file(frame_name: str, out_path: Path, force: bool = False, register: bool = True, **values) → Path
  parse_frontmatter(text: str) → dict
  build_frontmatter(data: dict) → str
  now_iso() → tuple[str, str]
"""
# @spec-list:start
# - plane: kernel
# - archetype: system
# - mechanics: query, command, pipeline
# - resource: vault-md, vector-db
# - binding: obsidian, harrier, opendecider
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: no-window, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import os
import re
import json
import sys
from datetime import datetime
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec

def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            cand = Path(env_val).expanduser()
            if cand.is_dir() and (
                (cand / "VAULT.md").is_file()
                or (cand / "space.md").is_file()
                or ((cand / "900.maintenance").is_dir() and (cand / ".obsidian").is_dir())  # file-id-bootstrap
                or ((cand / "900.maintenance").is_dir() and (cand / "AGENTS.md").is_file())  # file-id-bootstrap
                or (cand / "900.maintenance").is_dir()  # file-id-bootstrap
            ):
                return cand.resolve()
    for p in Path(__file__).resolve().parents:
        if (p / "VAULT.md").is_file() or (p / "space.md").is_file() or (
            (p / "900.maintenance").is_dir()  # file-id-bootstrap
            and (
                (p / ".obsidian").is_dir()
                or (p / "900.maintenance" / "910.codey").is_dir()  # file-id-bootstrap
                or (p / "AGENTS.md").is_file()
            )
        ):
            return p
    return Path(__file__).resolve().parents[3]


def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = _resolve_vault_root()
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    if not _fr_p.is_file():
        _fr_p = _fid_Path(__file__).resolve().parent / ",.code-harness.folder-resolver.py"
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


VAULT = _resolve_vault_root()

# 같은 폴더 내 파일 — 자기 위치 기반 (file-tracker 부트스트랩 chicken-egg, 모의 볼트 시 sibling 폴백)
# [[910.codey]] - 코드 인프라
_CC_DIR = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness", vault=VAULT)
_SIBLING_CC_DIR = Path(__file__).resolve().parent
if "hrn_id" in sys.modules:
    _id_mod = sys.modules["hrn_id"]
else:
    _ID_PATH = _CC_DIR / ",.code-harness.id.py"
    if not _ID_PATH.is_file():
        _ID_PATH = _SIBLING_CC_DIR / ",.code-harness.id.py"
    _spec_id = spec_from_file_location("hrn_id", _ID_PATH)
    assert _spec_id is not None and _spec_id.loader is not None
    _id_mod = module_from_spec(_spec_id)
    sys.modules[_spec_id.name] = _id_mod
    _spec_id.loader.exec_module(_id_mod)

# file-tracker singleton — sys.modules 공유로 vault walk 1회만
_FT_NAME = "_hrn_ft_shared"
if _FT_NAME in sys.modules:
    _ft_mod = sys.modules[_FT_NAME]
else:
    _FT_PATH = _CC_DIR / ",.code-harness.file-tracker.py"
    if not _FT_PATH.is_file():
        _FT_PATH = _SIBLING_CC_DIR / ",.code-harness.file-tracker.py"
    _spec_ft = spec_from_file_location(_FT_NAME, _FT_PATH)
    assert _spec_ft is not None and _spec_ft.loader is not None
    _ft_mod = module_from_spec(_spec_ft)
    sys.modules[_spec_ft.name] = _ft_mod
    _spec_ft.loader.exec_module(_ft_mod)

# file_id 로 동적 해석
if "hrn_folder_resolver" in sys.modules:
    _fr_mod = sys.modules["hrn_folder_resolver"]
else:
    try:
        _FR_PATH = _ft_mod.resolve("bshpzqgnwe")
    except Exception:
        _FR_PATH = _CC_DIR / ",.code-harness.folder-resolver.py"
    _spec_fr = spec_from_file_location("hrn_folder_resolver", _FR_PATH)
    assert _spec_fr is not None and _spec_fr.loader is not None
    _fr_mod = module_from_spec(_spec_fr)
    sys.modules[_spec_fr.name] = _fr_mod
    _spec_fr.loader.exec_module(_fr_mod)

def _resolve_tracked_folder(alias: str, fallback_rel: str) -> Path:
    """Resolve by live tracker/legacy alias first, then fall back to vault-relative path."""
    candidates = [alias]
    try:
        leg = _fr_mod.legacy_id(VAULT, alias)
        if leg:
            candidates.append(leg)
    except Exception:
        pass
    for candidate in candidates:
        if not candidate:
            continue
        try:
            return _ft_mod.resolve_folder(candidate)
        except Exception:
            try:
                return _fr_mod.resolve(VAULT, candidate)
            except Exception:
                pass
    return VAULT / fallback_rel

# Resolve folders through semantic aliases instead of stale folder-note file_ids.
# [[910.codey]] - 코드 인프라
FRAME_DIR = _resolve_tracked_folder("FOLDER_ID_DATA_YAML", _fid_rel("812bacj472", fallback="900.maintenance/910.codey/912.vein/912-005.yaml"))
# [[910.codey]] - 코드 인프라
EMBED_DIR = _resolve_tracked_folder("FOLDER_ID_EMBEDDING", (_fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") + "/913-007.npz"))
EMBED_NPZ = EMBED_DIR / ",.npz.embedding.data.npz"
# [[910.codey]] - 코드 인프라
EMBED_PATHS = VAULT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.embedding.data.paths.json"
SKILL_DIR_REL = _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill") + "/"
RULE_DIR_REL = _fid_rel("rusk1llfd7", fallback="900.maintenance/920.prompt/921.skill/921-800.ruskill") + "/"
CODE_DIR_REL = _fid_rel("qonfiizlgk", fallback="900.maintenance/910.codey") + "/"

_EMBED_SYNC_CACHE = None
def _resolve_embed_sync():
    """lazy resolve — vault file_id index 빌드는 호출 시점에만 (import cost 회피)."""
    global _EMBED_SYNC_CACHE
    if _EMBED_SYNC_CACHE is None:
        try:
            _EMBED_SYNC_CACHE = _ft_mod.resolve("pyxmubxv0o")
        except Exception:
            _EMBED_SYNC_CACHE = False
    return _EMBED_SYNC_CACHE if _EMBED_SYNC_CACHE else None

class _LazyPath:
    def __getattr__(self, name): return getattr(_resolve_embed_sync(), name)
    def __fspath__(self): p = _resolve_embed_sync(); return str(p) if p else ""
    def __bool__(self): return _resolve_embed_sync() is not None
    def __str__(self): p = _resolve_embed_sync(); return str(p) if p else ""
    def __truediv__(self, other): return _resolve_embed_sync() / other
EMBED_SYNC_PATH = _LazyPath()


def list_frames() -> list[str]:
    """사용 가능한 YAML 프레임 목록 반환."""
    if not FRAME_DIR.exists():
        return []
    return sorted(p.stem.replace(",.yaml.frame.", "")
                  for p in FRAME_DIR.glob(",.yaml.frame.*.yaml"))


def load_frame(name: str) -> str:
    """프레임 파일 내용 로드."""
    fp = FRAME_DIR / f",.yaml.frame.{name}.yaml"
    if not fp.exists():
        available = list_frames()
        raise FileNotFoundError(f"Frame not found: {name}\nAvailable: {available}")
    return fp.read_text(encoding="utf-8")


def now_iso() -> tuple[str, str]:
    """현재 날짜 및 일시 (YYYY-MM-DD, YYYY-MM-DD HH:MM)."""
    n = datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%Y-%m-%dT%H:%M")


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    if not text or text == "[]":
        return []
    if "\n" not in text:
        return [text]
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("- "):
            s = s[2:].strip()
        if s and s != "[]":
            out.append(s)
    return out


def _dedupe(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = str(item).strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


# ==============================================================================
# Ruskill SSOT Ontology Constants & Validators (2026-11-11)
# ==============================================================================
CANONICAL_VAULT_CATEGORIES: frozenset[str] = frozenset({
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
    "151-001.stock",
})
_CANONICAL_VAULT_CATEGORIES_LOW: frozenset[str] = frozenset(c.lower() for c in CANONICAL_VAULT_CATEGORIES)

CANONICAL_TYPES: frozenset[str] = frozenset({
    # 0. 일반 문헌·지식 노트 기본 역할 (PMEST v2 Content Note Role)
    "note",
    # 1. 구조·목차·UI 허브 계열 (System / Structure)
    "folder",
    "moc",
    "wiki",
    "raw-manifest",
    "ui",
    # 2. 시스템·프롬프트·운영 도구 계열 (900.maintenance)
    "rule",
    "skill",
    "cskill",
    "txskill",
    "taskill",
    "corskill",
    "wfskill",
    "utrskill",
    "baking",
    "custom",
    "cli",
    "yaml",
    "vault-prop",
    "config",
    "registry",
    "memory",
    "mistake",
    "apology",
    "report",
    "test",
    "tasks",
    # 3. 시스템·아카이브·산출물·암기카드 계열 (200.Docket · 400.Archive · 400.Archive/480.Publish · Anki · OA)
    "source",
    "reference",
    "digest",
    "media-asset",
    "template",
    "location",
    "faction",
    "character",
    "event",
    "clue",
    "item",
    "routine",
    "recommend",
    "tasknote",
    "plan",
    "workpaper",
    "workpiece",
    "output",
    "daily",
    "anki",
    "flashcards",
    "simple-anki",
    "aas",
    "note-card",
    # 하위 호환: @method 로 이관되기 전 레거시 파서 호환용 (신규 일반 노트는 .note.md + @method 사용)
    "term",
    "dic",
    "news",
    "data",
    "lecture",
    "solution",
    "idea",
    "lore",
    "profile",
    "review",
    "guide",
    "study-guide",
    "checklist",
    "qa",
    "faq",
    "table",
    "matrix",
    "ranking",
    "tier-list",
    "timeline",
    "roadmap",
    "protocol",
    "specification",
    "cheatsheet",
    "recipe",
    "walkthrough",
    "catalog",
    "rubric",
    "comparison",
    "critique",
    "evaluation",
    "fact-check",
    "case-study",
    "benchmark",
    "troubleshooting",
    "taxonomy",
    "synthesis",
    "simulation",
    "prediction",
    "interpretation",
    "coaching",
    "audit",
    "verification",
    "retrospective",
    "forensics",
    "postmortem",
})

FLEXIBLE_TYPE_KEBAB_RE = re.compile(r"^[a-z][a-z0-9]*(?:[-_][a-z0-9]+){0,2}$")

BANNED_AMBIGUOUS_TYPES: frozenset[str] = frozenset({
    "theme",
    "analysis",
    "summary",
    "map",
    "md",
    "webp",
    "raw",
    "matlab",
    "career",
    "folder-note",
    "task",
    "test-report",
    "task-report",
    "session-log",
    "handover",
    "unknown",
    "none",
    "null",
    "misc",
    "etc",
    "default",
    "todo",
    "tbd",
    "temp",
    "draft",
    "untitled",
    "info",
    "form",
})

NON_TYPE_FILE_EXTENSIONS: frozenset[str] = frozenset({
    "pdf", "pptx", "ppt", "docx", "doc", "xlsx", "xls", "csv", "tsv",
    "hwp", "hwpx", "ipynb", "py", "pyc", "mjs", "js", "ts", "jsx", "tsx",
    "bat", "cmd", "ps1", "vbs", "ahk", "sh", "exe", "dll", "msi", "apk", "asar",
    "png", "jpg", "jpeg", "gif", "svg", "bmp", "ico", "mp3", "mp4", "m4a", "wav", "flac",
    "zip", "7z", "rar", "tar", "gz", "lance", "npz", "npy", "onnx", "pt", "pth", "safetensors",
    "json", "jsonl", "xml", "html", "css", "sql", "sqlite", "db", "txt", "log",
})

SYSTEM_EXCLUSIVE_TYPES: frozenset[str] = frozenset({
    "folder", "moc", "wiki", "raw-manifest", "ui",
    "rule", "skill", "cskill", "txskill", "taskill", "corskill", "wfskill", "utrskill",
    "baking", "custom", "cli", "yaml", "vault-prop", "config", "registry",
    "memory", "mistake", "apology", "report", "test", "tasks",
    "routine", "tasknote", "daily", "media-asset",
    "anki", "flashcards", "simple-anki", "aas", "note-card",
})

AMBIGUOUS_TYPE_REMAP: dict[str, str] = {
    "map": "moc",
    "folder-note": "folder",
    "md": "template",
    "webp": "media-asset",
    "raw": "source",
    "task": "tasks",
    "test-report": "report",
    "task-report": "report",
    "session-log": "tasks",
    "handover": "tasks",
}

# 하위 호환 별칭 (2026-11-13 type: 단일 키 통일 & 4차원 유연 확장)
CANONICAL_SYSTEM_TYPES: frozenset[str] = CANONICAL_TYPES
CANONICAL_VAULT_FORMS: frozenset[str] = CANONICAL_TYPES

UNIVERSITY_COURSE_SLUGS: frozenset[str] = frozenset({
    "course-strategy",
    "general",
    "notice",
    "university",
})

_TEMPORAL_EXACT_RE = re.compile(
    r"^(?:~?\d{4}[-./_]\d{1,2}(?:[-./_]\d{1,2})?(?:[T_ ]\d{1,2}:\d{2}.*)?|"
    r"~?20\d{6}|"
    r"\d{1,2}:\d{2}(?:[-~]\d{1,2}:\d{2})?|"
    r"(?:utc|kst|gmt|pst|est|cst|jst)(?:[+-]\d{1,2}(?::\d{2})?)?|"
    r"[+-]\d{2}:?\d{2})$",
    re.IGNORECASE,
)
_TEMPORAL_SUBSTR_RE = re.compile(
    r"(?:~?20\d{2}[-_./]\d{2}[-_./]\d{2}|20\d{6}|\b\d{1,2}:\d{2}[-~]\d{1,2}:\d{2}\b)",
    re.IGNORECASE,
)
_WEEK_EXACT_RE = re.compile(r"^(?:w\d{1,2}(?:-\d+)?|week-?\d{1,2})$", re.IGNORECASE)
_COURSE_WEEK_SUFFIX_RE = re.compile(r"(?:^|/|-)(?:w\d{1,2}(?:-\d+)?(?:-w\d{1,2}(?:-\d+)?)?)$", re.IGNORECASE)
_ROUTINE_CLASS_RE = re.compile(
    r"(?:(?:course|university|routine|lecture)-class(?:-(?:mon|tue|wed|thu|fri|sat|sun))?|-class-(?:mon|tue|wed|thu|fri|sat|sun))$",
    re.IGNORECASE,
)
_OPERATIONAL_POLLUTION_RE = re.compile(
    r"(?:^\[plan/maint\]|webchat|chatbot-log|sortbase|digest-webchat)",
    re.IGNORECASE,
)
_BAD_WIKI_TAG_RE = re.compile(
    r"^(?:filmo/|routine/|digest/|tasks/|tasknotes/|chatbot-log/|baking/|test/|skill/)|"
    r"(?:webchat|sortbase-daily|paper-only|draft|alert|checklist|plugin-demo|tasknote)|"
    r"/w\d{1,2}(?:-\d+)?$",
    re.IGNORECASE,
)


def _clean_scalar_token(raw: str) -> str:
    s = str(raw or "").strip()
    s = s.replace('\\"', "").replace("\\'", "").strip().strip("`").strip('"').strip("'").strip()
    return s


def clean_category_token(raw: str) -> str:
    s = _clean_scalar_token(raw)
    if s.startswith("[[") and s.endswith("]]"):
        s = s[2:-2].strip()
    elif s.startswith("[["):
        s = s[2:].strip()
    if "|" in s:
        s = s.split("|", 1)[0].strip()
    if "/" in s:
        s = s.rsplit("/", 1)[-1].strip()
    return s


def is_valid_category_value(val: str) -> bool:
    tok = clean_category_token(val)
    return bool(tok) and tok.lower() in _CANONICAL_VAULT_CATEGORIES_LOW


def is_temporal_or_timezone_token(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if not tok:
        return False
    return bool(_TEMPORAL_EXACT_RE.match(tok) or _TEMPORAL_SUBSTR_RE.search(tok))


def is_valid_filmo_entity(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok.lower().startswith("filmo/"):
        tok = tok[6:].strip()
    if not tok or len(tok) > 80:
        return False
    low = tok.lower()
    if low in {"filmo", "stream", "routine", "tasknote", "tasks", "digest", "webchat", "unknown", "none", "null"}:
        return False
    if low in UNIVERSITY_COURSE_SLUGS:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok) or _COURSE_WEEK_SUFFIX_RE.search(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if is_valid_category_value(tok) or re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


def is_valid_personality_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if not tok or len(tok) > 90:
        return False
    if "[[" in tok or "]]" in tok:
        return False
    low = tok.lower()
    if low in {"none", "null", "unknown", "todo", "tbd", "note"}:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok) or _COURSE_WEEK_SUFFIX_RE.search(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


MATTER_SET_OPERATORS: frozenset[str] = frozenset({"∩", "∪", "∩∪"})


def is_matter_set_operator(val: str) -> bool:
    return _clean_scalar_token(val).strip() in MATTER_SET_OPERATORS


def is_valid_matter_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok in MATTER_SET_OPERATORS:
        return True
    if tok.lower().startswith("matter/"):
        tok = tok[7:].strip()
    if not tok or len(tok) > 120 or tok in MATTER_SET_OPERATORS:
        return False
    if "_" in tok:
        return False
    low = tok.lower()
    if low.isdigit() or len(low) <= 1:
        return False
    if low in BANNED_SLUG_MODIFIERS:
        return False
    if low in UNAMBIGUOUS_NON_MATTER_ALIASES:
        return False
    if low in {"none", "null", "unknown", "todo", "tbd", "note", "matter", "theme", "analysis", "summary"}:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


def is_valid_space_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok.lower().startswith("space/"):
        tok = tok[6:].strip()
    if not tok or len(tok) > 80:
        return False
    low = tok.lower()
    if low in {"none", "null", "unknown", "todo", "tbd", "note", "space", "filmo"}:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok) or _COURSE_WEEK_SUFFIX_RE.search(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if is_valid_category_value(tok) or re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


def is_valid_energy_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok.lower().startswith("energy/"):
        tok = tok[7:].strip()
    if not tok or len(tok) > 80:
        return False
    if "_" in tok:
        return False
    low = tok.lower()
    if low in {"none", "null", "unknown", "todo", "tbd", "note", "energy", "filmo", "theme", "analysis", "summary"}:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


# [[910.codey]] - 코드 인프라
ENTITY_CANONICAL_DICT_JSON = VAULT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.entity-canonical-dict.json"
_ENTITY_DICT_CACHE: dict | None = None

ALLOWED_METHODS: frozenset[str] = frozenset({
    # Methodology (학술·탐구 방법론)
    "comparative", "structural", "causal", "case_study", "empirical",
    "chronological", "critical", "taxonomic", "statistical", "deductive", "inductive",
    # Info Kind (정보성 문헌 종류)
    "news", "profile", "term", "dic", "spec", "guide", "data",
    "catalog", "qa", "checklist", "lecture", "solution", "review",
})
ABOLISHED_METHODS: frozenset[str] = frozenset({"theme", "analysis", "summary"})


def _load_entity_canonical_dict() -> dict:
    global _ENTITY_DICT_CACHE
    if _ENTITY_DICT_CACHE is not None:
        return _ENTITY_DICT_CACHE
    if ENTITY_CANONICAL_DICT_JSON.is_file():
        try:
            _ENTITY_DICT_CACHE = json.loads(ENTITY_CANONICAL_DICT_JSON.read_text(encoding="utf-8"))
            return _ENTITY_DICT_CACHE
        except Exception:
            pass
    _ENTITY_DICT_CACHE = {}
    return _ENTITY_DICT_CACHE


def canonicalize_entity_slug(raw: str) -> str:
    """Canonicalize a proper-noun or facet slug using `,.json.entity-canonical-dict.json`."""
    raw_s = str(raw or "").strip().lower()
    if not raw_s:
        return ""
    ed = _load_entity_canonical_dict()
    typos = ed.get("typo_correction_map") or {}
    # Direct check before stripping dots, dashes or quotes (e.g. example.edu, example.org)
    if raw_s in typos:
        return typos[raw_s]
    for section in ("target_entities", "space_entities"):
        sec_map = ed.get(section) or {}
        if raw_s in sec_map:
            return sec_map[raw_s].get("canonical", raw_s)
        for canon_k, meta in sec_map.items():
            if raw_s in [a.lower() for a in (meta.get("en_aliases") or [])]:
                return meta.get("canonical", canon_k)
            if raw_s in [a.lower() for a in (meta.get("ko_aliases") or [])]:
                return meta.get("canonical", canon_k)
    s = _clean_scalar_token(raw).strip().lower()
    if not s:
        return ""
    if s in typos:
        s = typos[s]
    if "+" in s:
        parts = [canonicalize_entity_slug(p) for p in s.split("+") if p.strip()]
        return "+".join(sorted(_dedupe([p for p in parts if p])))
    if s in typos:
        return typos[s]
    # Check target_entities and space_entities alias tables
    for section in ("target_entities", "space_entities"):
        sec_map = ed.get(section) or {}
        if s in sec_map:
            return sec_map[s].get("canonical", s)
        for canon_k, meta in sec_map.items():
            if s in [a.lower() for a in (meta.get("en_aliases") or [])]:
                return meta.get("canonical", canon_k)
            if s in [a.lower() for a in (meta.get("ko_aliases") or [])]:
                return meta.get("canonical", canon_k)
    return s


def is_known_target_entity(raw: str) -> bool:
    s = canonicalize_entity_slug(raw)
    if not s:
        return False
    ed = _load_entity_canonical_dict()
    t_map = ed.get("target_entities") or {}
    if "+" in s:
        return any(p in t_map for p in s.split("+"))
    if "-" in s:
        base = s.split("-", 1)[0]
        if base in t_map:
            return True
    return s in t_map


def is_known_space_entity(raw: str) -> bool:
    s = canonicalize_entity_slug(raw)
    if not s:
        return False
    ed = _load_entity_canonical_dict()
    sp_map = ed.get("space_entities") or {}
    if "+" in s:
        return any(p in sp_map for p in s.split("+"))
    if "-" in s:
        base = s.split("-", 1)[0]
        if base in sp_map:
            return True
    return s in sp_map


def canonicalize_method_token(raw: str) -> str | None:
    """Canonicalize a PMEST v2 `@method` token; returns None for abolished (`theme`, `analysis`, `summary`) or empty tokens."""
    s = _clean_scalar_token(raw).strip().lstrip("@").lower()
    if not s or s in ABOLISHED_METHODS:
        return None
    ed = _load_entity_canonical_dict()
    lmap = (ed.get("allowed_methods") or {}).get("legacy_to_v2_method_map") or {}
    if s in lmap:
        return lmap[s]
    s_under = s.replace("-", "_")
    if s_under in ALLOWED_METHODS:
        return s_under
    if s in ALLOWED_METHODS:
        return s
    return None


def is_valid_target_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok.lower().startswith("target/"):
        tok = tok[7:].strip()
    if not tok or len(tok) > 100:
        return False
    low = tok.lower()
    if low in {"none", "null", "unknown", "todo", "tbd", "note", "target", "filmo"}:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok):
        return False
    if re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


def is_valid_method_value(val: str) -> bool:
    tok = _clean_scalar_token(val)
    if tok.lower().startswith("method/"):
        tok = tok[7:].strip()
    if not tok:
        return False
    low = tok.lower().replace("-", "_")
    if low in ABOLISHED_METHODS:
        return False
    return low in ALLOWED_METHODS


# ── PMEST v2 Linguistic Slug Normalization SSOT (Rules A, B, C, D) ──
BANNED_SLUG_MODIFIERS: frozenset[str] = frozenset({
    "most", "more", "less", "least", "best", "worst", "very", "top", "many", "much",
    "some", "any", "all", "every", "various", "several", "other", "another",
    "latest", "recent", "recently", "current", "currently", "previously", "formerly",
    "actual", "actually", "real", "reality", "true", "truly", "full", "fully",
    "complete", "completely", "total", "totally", "general", "generally",
    "basic", "basics", "basically", "simple", "simply", "main", "mainly",
    "major", "minor", "key", "core", "essential", "essence", "important",
    "ultimate", "ultimately", "strongest", "hardest", "highest", "lowest",
    "biggest", "smallest", "fastest", "slowest", "newest", "oldest", "better",
    "worse", "higher", "lower", "bigger", "smaller", "faster",
    "how", "why", "what", "when", "where", "who", "which", "about", "regarding",
    "overview", "intro", "introduction", "theme", "analysis", "summary",
    "and", "or", "nor", "not", "vs", "versus", "as", "of", "in", "to", "for", "from", "by", "with",
    "on", "at", "into", "onto", "upon", "between", "through", "under", "over", "above",
    "below", "behind", "beyond", "within", "without", "against", "after", "before", "during",
    "since", "until", "is", "are", "was", "were", "be", "it", "its", "you", "your",
    "my", "our", "their", "this", "that", "these", "those", "the", "a", "an",
    "exists", "etc",
})

UNAMBIGUOUS_NON_MATTER_ALIASES: frozenset[str] = frozenset({
    "amodei", "lecun", "schopenhauer", "dijkstra",
    "openai", "anthropic", "xai", "nvidia", "amd",
    "youtube", "discord", "github", "obsidian",
})

NATIONALITY_TO_SPACE_MAP: dict[str, str] = {
    "korean": "korea",
    "japanese": "japan",
    "japanesee": "japan",
    "chinese": "china",
    "taiwanese": "taiwan",
    "american": "usa",
    "british": "uk",
    "russian": "russia",
    "german": "germany",
    "french": "france",
    "australian": "australia",
    "vietnamese": "vietnam",
    "lebanese": "lebanon",
    "israeli": "israel",
    "palestinian": "palestine",
    "indian": "india",
    "hungarian": "hungary",
    "european": "europe",
    "canadian": "canada",
    "iranian": "iran",
    "singaporean": "singapore",
    "venezuelan": "venezuela",
    "ukrainian": "ukraine",
}

ADJECTIVE_TO_NOUN_MAP: dict[str, str] = {
    "controversial": "controversition",
    "feminine": "femininity",
    "masculine": "masculinity",
    "historical": "history",
    "political": "politics",
    "geopolitical": "geopolitics",
    "economic": "economy",
    "socioeconomic": "socioeconomy",
    "macroeconomic": "macroeconomy",
    "microeconomic": "microeconomy",
    "psychological": "psychology",
    "mathematical": "math",
    "statistical": "statistics",
    "logical": "logic",
    "structural": "structure",
    "cultural": "culture",
    "subcultural": "subculture",
    "musical": "music",
    "financial": "finance",
    "legal": "law",
    "illegal": "illegality",
    "medical": "medicine",
    "clinical": "clinic",
    "surgical": "surgery",
    "anatomical": "anatomy",
    "physiological": "physiology",
    "neurological": "neurology",
    "psychiatric": "psychiatry",
    "technical": "tech",
    "technological": "technology",
    "scientific": "science",
    "social": "society",
    "sociological": "sociology",
    "strategic": "strategy",
    "tactical": "tactics",
    "experimental": "experiment",
    "theoretical": "theory",
    "practical": "practice",
    "philosophical": "philosophy",
    "metaphysical": "metaphysics",
    "ontological": "ontology",
    "epistemological": "epistemology",
    "ethical": "ethics",
    "moral": "morality",
    "religious": "religion",
    "spiritual": "spirituality",
    "emotional": "emotion",
    "cognitive": "cognition",
    "behavioral": "behavior",
    "biological": "biology",
    "evolutionary": "evolution",
    "genetic": "genetics",
    "chemical": "chemistry",
    "biochemical": "biochemistry",
    "electrochemical": "electrochemistry",
    "astronomical": "astronomy",
    "cosmological": "cosmology",
    "astrophysical": "astrophysics",
    "geological": "geology",
    "geographical": "geography",
    "ecological": "ecology",
    "environmental": "environment",
    "agricultural": "agriculture",
    "industrial": "industry",
    "commercial": "commerce",
    "managerial": "management",
    "organizational": "organization",
    "operational": "operation",
    "institutional": "institution",
    "constitutional": "constitution",
    "legislative": "legislation",
    "judicial": "judiciary",
    "presidential": "presidency",
    "electoral": "election",
    "diplomatic": "diplomacy",
    "ideological": "ideology",
    "educational": "education",
    "academic": "academia",
    "pedagogical": "pedagogy",
    "linguistic": "linguistics",
    "grammatical": "grammar",
    "phonetic": "phonetics",
    "semantic": "semantics",
    "syntactic": "syntax",
    "morphological": "morphology",
    "literary": "literature",
    "poetic": "poetry",
    "theatrical": "theater",
    "cinematic": "cinema",
    "artistic": "art",
    "aesthetic": "aesthetics",
    "architectural": "architecture",
    "culinary": "cuisine",
    "nutritional": "nutrition",
    "computational": "computation",
    "algorithmic": "algorithm",
    "probabilistic": "probability",
    "combinatorial": "combinatorics",
    "topological": "topology",
    "geometric": "geometry",
    "algebraic": "algebra",
    "mechanical": "mechanics",
    "electrical": "electricity",
    "electronic": "electronics",
    "optical": "optics",
    "acoustic": "acoustics",
    "thermodynamic": "thermodynamics",
    "aerodynamic": "aerodynamics",
    "magnetic": "magnetism",
    "electromagnetic": "electromagnetism",
    "cybernetic": "cybernetics",
    "robotic": "robotics",
    "diagnostic": "diagnosis",
    "therapeutic": "therapy",
    "pharmaceutical": "pharmacology",
    "epidemiological": "epidemiology",
    "immunological": "immunology",
    "hierarchical": "hierarchy",
    "symmetrical": "symmetry",
    "asymmetrical": "asymmetry",
    "asymmetric": "asymmetry",
    "ambiguous": "ambiguity",
    "autonomous": "autonomy",
    "anonymous": "anonymity",
    "anomalous": "anomaly",
    "abnormal": "abnormality",
    "dysfunctional": "dysfunction",
    "functional": "function",
    "destructive": "destruction",
    "constructive": "construction",
    "selective": "selection",
    "adaptive": "adaptation",
    "creative": "creativity",
    "innovative": "innovation",
    "disruptive": "disruption",
    "competitive": "competition",
    "cooperative": "cooperation",
    "collaborative": "collab",
    "quantitative": "quantity",
    "qualitative": "quality",
    "subjective": "subjectivity",
    "objective": "objectivity",
    "effective": "effectiveness",
    "efficient": "efficiency",
    "stable": "stability",
    "unstable": "instability",
    "vulnerable": "vulnerability",
    "reliable": "reliability",
    "flexible": "flexibility",
    "compatible": "compatibility",
    "feasible": "feasibility",
    "accessible": "accessibility",
    "accurate": "accuracy",
    "precise": "precision",
    "complex": "complexity",
    "diverse": "diversity",
    "dense": "density",
    "scarce": "scarcity",
    "popular": "popularity",
    "famous": "fame",
    "lonely": "loneliness",
    "happy": "happiness",
    "unhappy": "unhappiness",
    "anxious": "anxiety",
    "depressed": "depression",
    "crazy": "madness",
    "cute": "cuteness",
    "sexual": "sexuality",
    "sexy": "sexiness",
    "introvert": "introversion",
}

ENERGY_ACTION_NOUN_MAP: dict[str, str] = {
    "controversy": "controversy",
    "controversies": "controversy",
    "failure": "failure",
    "failures": "failure",
    "suspension": "suspension",
    "purchase": "purchase",
    "leak": "leak",
    "leaks": "leak",
    "broadcast": "broadcast",
    "debut": "debut",
    "graduation": "graduation",
    "reincarnation": "reincarnation",
    "diagnosis": "diagnosis",
    "migration": "migration",
    "optimization": "optimization",
    "verification": "verification",
    "setup": "setup",
    "install": "install",
    "installation": "install",
    "comparison": "comparison",
    "fix": "fix",
    "fixing": "fix",
    "update": "update",
    "restore": "restore",
    "troubleshooting": "troubleshooting",
    "debugging": "debugging",
    "refactoring": "refactoring",
    "deployment": "deployment",
    "audit": "audit",
    "censorship": "censorship",
    "boycott": "boycott",
    "scandal": "scandal",
    "lawsuit": "lawsuit",
    "fraud": "fraud",
    "bypass": "bypass",
    "outage": "outage",
}


def normalize_energy_slug(raw: str) -> str:
    """Normalize a PMEST v2 `!energy` slug (`PMEST-KEBAB-AMP-DOLLAR-01`): `-` kebab single concept, `&` intersection, `+` union, zero `_`."""
    s = _strip_collision_version(_clean_scalar_token(raw).strip().lower())
    if not s:
        return ""
    if "+" in s:
        parts = [normalize_energy_slug(p) for p in s.split("+") if p.strip()]
        return "+".join(_dedupe([p for p in parts if p]))
    if "&" in s:
        parts = [normalize_energy_slug(p) for p in s.split("&") if p.strip()]
        return "&".join(_dedupe([p for p in parts if p]))
    s = re.sub(r"[^a-z0-9_-]+", "-", s).strip("-_").replace("_", "-")
    s = re.sub(r"-{2,}", "-", s)
    if s in ("fact-check", "factcheck", "reality-check"):
        return "fact-check"
    if s in ("bug-fix", "bugfix"):
        return "bug-fix"
    if s in ("real-time", "realtime"):
        return "real-time"
    raw_toks = [t for t in s.split("-") if t]
    out_toks: list[str] = []
    for tok in raw_toks:
        if tok in BANNED_SLUG_MODIFIERS:
            continue
        mapped = ENERGY_ACTION_NOUN_MAP.get(tok, ADJECTIVE_TO_NOUN_MAP.get(tok, tok)).replace("_", "-")
        for sub_t in mapped.split("-"):
            if sub_t and sub_t not in out_toks:
                out_toks.append(sub_t)
    if not out_toks and raw_toks:
        fallback_tok = raw_toks[-1]
        if fallback_tok not in ("theme", "analysis", "summary"):
            out_toks = [fallback_tok]
    return "-".join(out_toks[:4])


BANNED_PLACEHOLDER_MATTER_SLUGS: frozenset[str] = frozenset({
    "highlight-start",
    "highlight-end",
    "highlight",
    "information-overload-memory",
    "information-overload-and-memory",
    "digital-preservation-accessibility",
    "digital-preservation-strategy",
    "accessibility",
    "regulation-framework",
    "regulation-ethics",
    "community-ecosystem",
    "information-architecture",
    "fandom-culture",
    "fandom",
    "area-info",
    "response",
    "quote",
    "tech",
    "content",
    "topic",
    "untitled",
    "unknown",
    "general",
    "misc",
    "other",
    "default",
    "fallback",
    "summary",
    "note",
    "notes",
    "conversation",
    "chat",
    "discussion",
    "query",
    "question",
    "answer",
    "placeholder",
    "undefined",
    "null",
    "none",
    "empty",
    "content-copy-request",
    "abnormality-conversation",
})

BANNED_HALLUCINATED_ALIAS_SUBSTRINGS: tuple[str, ...] = (
    "디지털 아카이브",
    "정보 과부하와 기억 전략",
    "정보 보존과 접근성",
    "정보 보존 및 접근성",
    "정보 보존 접근성",
    "정보 보존 전략 분석",
    "정보 접근성 분석",
    "정보 구조화 전략 분석",
    "AI 윤리 및 규제 프레임워크 분석",
    "디지털 콘텐츠 플랫폼 커뮤니티 생태계 분석",
)

PROTECTED_ALNUM6_SLUGS: frozenset[str] = frozenset({
    "sigma2",
    "first5",
    "last5",
    "dlss5",
    "llama3",
    "gpt4o",
    "2stage",
    "3stage",
    "4stage",
    "2layer",
    "3layer",
    "python3",
    "win11",
    "macos",
    "minpts",
    "pctgrr",
    "skills",
})

DOM_HIGHLIGHT_MARKER_RE = re.compile(r"\[Highlight\s+(?:start|end)\]", re.IGNORECASE)
RANDOM_HASH_SUFFIX_RE = re.compile(r"^(?:[a-z0-9]{6})$")


def strip_dom_highlight_markers(text: str) -> str:
    """Remove screen-reader `[Highlight start]` / `[Highlight end]` markers cleanly."""
    if not text or "highlight" not in text.lower():
        return text
    out_lines: list[str] = []
    for ln in text.splitlines():
        if ln.strip() == "Highlight.":
            continue
        if "[highlight " in ln.lower():
            m_ind = re.match(r"^([ \t]*)(.*)$", ln)
            indent = m_ind.group(1) if m_ind else ""
            body = m_ind.group(2) if m_ind else ln
            body = re.sub(r"\[Highlight\s+start\]\s*", "", body, flags=re.IGNORECASE)
            body = re.sub(r"\s*\[Highlight\s+end\]", "", body, flags=re.IGNORECASE)
            body = re.sub(r" {2,}", " ", body)
            body = re.sub(r"\s+([.,!?;:])", r"\1", body)
            out_lines.append(indent + body)
        else:
            out_lines.append(ln)
    return "\n".join(out_lines)


def is_random_collision_hash_token(tok: str, origin_chat: str = "") -> bool:
    """Return True if a trailing hyphen token is a 6-char random `mtid`/`chat_id`/UUID hash suffix."""
    t = str(tok or "").strip().lower()
    if not t or t in PROTECTED_ALNUM6_SLUGS:
        return False
    if origin_chat and 5 <= len(t) <= 8:
        for idt in re.findall(
            r"(?:mtid=|/c/|/chat/|/app/|/share/|/s/|/conversations/)([A-Za-z0-9_-]{6,})",
            origin_chat,
        ):
            clean_id = re.sub(r"[^a-zA-Z0-9]", "", idt).lower()
            if clean_id.startswith(t) or clean_id.endswith(t):
                return True
    if len(t) == 6 and RANDOM_HASH_SUFFIX_RE.match(t):
        if re.search(r"[a-z]", t) and re.search(r"\d", t):
            if re.fullmatch(r"(?:v\d+|w\d+|20\d{4}|19\d{4})", t):
                return False
            if re.fullmatch(r"[a-z]{4,5}\d", t) or re.fullmatch(r"\d[a-z]{5}", t):
                return False
            return True
        # Catch obvious 6-char all-alpha random id strings with rare leading consonant clusters
        if re.fullmatch(r"[a-z]{6}", t) and re.search(r"^([bcdfghjklmnpqrstvwxz])\1[bcdfghjklmnpqrstvwxz]", t):
            return True
    return False


def validate_pmest_slug_quality(
    stem: str,
    *,
    aliases: list[str] | None = None,
    origin_chat: str = "",
) -> list[str]:
    """Validate PMEST v2 filename hygiene (R-NAME-HYGIENE-01). Returns list of violation codes (empty = PASS)."""
    violations: list[str] = []
    s = str(stem or "").strip()
    if s.endswith(".md"):
        s = s[:-3]
    if ";" in s:
        after_semi = s.split(";", 1)[1]
        if "." in after_semi:
            after_semi = after_semi.rsplit(".", 1)[0]
        core = re.split(r"[!=@$]", after_semi, maxsplit=1)[0].strip().lower()
    else:
        core = ""

    alias_part = ""
    if "$" in s:
        after_dollar = s.split("$", 1)[1]
        if "." in after_dollar:
            after_dollar = after_dollar.rsplit(".", 1)[0]
        alias_part = re.split(r"[~;!=@]", after_dollar, maxsplit=1)[0].strip().lower()

    if core:
        for sub_m in [p.strip() for p in re.split(r"[+&]", core) if p.strip()]:
            sub_m_cmp = sub_m.replace("_", "-")
            if (
                sub_m_cmp in ("highlight", "highlight-start", "highlight-end")
                or sub_m_cmp.startswith(("highlight-start-", "highlight-end-"))
                or sub_m_cmp.endswith("-highlight")
            ):
                violations.append(f"highlight_dom_leak:{sub_m}")
            if sub_m_cmp in BANNED_PLACEHOLDER_MATTER_SLUGS:
                violations.append(f"banned_placeholder_slug:{sub_m}")
            if re.search(r"(?:^|-)topic$", sub_m_cmp) or sub_m_cmp == "area-info":
                violations.append(f"domain_topic_placeholder:{sub_m}")
            parts = [p for p in re.split(r"[-_]+", sub_m) if p]
            if len(parts) >= 2 and is_random_collision_hash_token(parts[-1], origin_chat=origin_chat):
                violations.append(f"random_hash6_suffix:{parts[-1]}")
                base_without_hash = "-".join(parts[:-1])
                if base_without_hash in BANNED_PLACEHOLDER_MATTER_SLUGS:
                    violations.append(f"banned_placeholder_slug:{base_without_hash}")
                elif re.search(r"(?:^|-)topic$", base_without_hash):
                    violations.append(f"domain_topic_placeholder:{base_without_hash}")

    if alias_part:
        al_cmp = alias_part.replace("_", "-")
        if (
            al_cmp in ("highlight", "highlight-start", "highlight-end")
            or al_cmp.startswith(("highlight-start-", "highlight-end-"))
            or al_cmp.endswith("-highlight")
        ):
            violations.append(f"highlight_dom_leak:{alias_part}")
        al_parts = [p for p in re.split(r"[-_]+", alias_part) if p]
        if len(al_parts) >= 2 and is_random_collision_hash_token(al_parts[-1], origin_chat=origin_chat):
            violations.append(f"random_hash6_suffix:{al_parts[-1]}")

    for al in aliases or []:
        al_s = str(al or "").strip()
        if any(h in al_s for h in BANNED_HALLUCINATED_ALIAS_SUBSTRINGS):
            violations.append(f"hallucinated_alias:{al_s[:48]}")
    return list(dict.fromkeys(violations))


def normalize_matter_slug(raw: str, *, max_tokens: int = 5) -> str:
    """Normalize a single `;matter` item (`PMEST-KEBAB-AMP-DOLLAR-01`): `-` kebab single concept, `&` intersection, `+` union, zero `_`."""
    s = _strip_collision_version(_clean_scalar_token(strip_dom_highlight_markers(str(raw or ""))).strip().lower())
    if not s:
        return ""
    if "+" in s:
        parts = [normalize_matter_slug(p, max_tokens=max_tokens) for p in s.split("+") if p.strip()]
        return "+".join(_dedupe([p for p in parts if p]))
    if "&" in s:
        parts = [normalize_matter_slug(p, max_tokens=max_tokens) for p in s.split("&") if p.strip()]
        return "&".join(_dedupe([p for p in parts if p]))

    # Preserve week prefix and trailing ISO date suffix
    s_norm = re.sub(r"[^a-z0-9_-]+", "-", s).strip("-_")
    # Strip trailing 6-char random collision/mtid hashes before tokenizing
    _dash_parts = [p for p in re.split(r"[-_]+", s_norm) if p]
    while len(_dash_parts) >= 2 and is_random_collision_hash_token(_dash_parts[-1]):
        _dash_parts.pop()
    s_norm = "-".join(_dash_parts)
    week_pfx = ""
    m_wk = re.match(r"^(w\d{1,2}(?:[-_](?:w?\d{1,2}))?)[-_]+(.+)$", s_norm)
    if m_wk:
        week_pfx = m_wk.group(1).replace("_", "-")
        s_norm = m_wk.group(2)

    date_sfx = ""
    m_dt = re.search(r"[-_]+((?:19|20)\d{2}(?:[-_]\d{1,2}){1,2}|(?:19|20)\d{6}(?:t\d{2,6})?)$", s_norm)
    if m_dt:
        date_sfx = m_dt.group(1).replace("_", "-")
        s_norm = s_norm[:m_dt.start()]

    # Protect inseparable multi-word technical nouns before token splitting
    s_prot = s_norm.replace("-", "_")
    PROTECTED_PHRASES = (
        ("virtual_reality", "virtualxref"),
        ("augmented_reality", "augmentedxref"),
        ("mixed_reality", "mixedxref"),
        ("real_estate", "estatexref"),
        ("real_time", "realtimexref"),
        ("real_number", "realnumxref"),
        ("api_key", "apikeyxref"),
        ("alt_key", "altkeyxref"),
        ("ctrl_key", "ctrlkeyxref"),
        ("enter_key", "enterkeyxref"),
        ("public_key", "pubkeyxref"),
        ("private_key", "privkeyxref"),
        ("primary_key", "primkeyxref"),
        ("foreign_key", "fkeyxref"),
        ("key_input", "keyinpxref"),
        ("democratic_party", "dempartyxref"),
        ("social_media", "socmediaxref"),
        ("social_security", "socsecxref"),
        ("social_work", "socworkxref"),
        ("physical_power", "physstrengthxref"),
        ("a_lifes", "alifexref"),
        ("a_life", "alifexref"),
        ("a_priori", "apriorixref"),
    )
    RESTORE_PHRASES = {
        "virtualxref": ["virtual", "reality"],
        "augmentedxref": ["augmented", "reality"],
        "mixedxref": ["mixed", "reality"],
        "estatexref": ["real", "estate"],
        "realtimexref": ["real", "time"],
        "realnumxref": ["real", "number"],
        "apikeyxref": ["api", "key"],
        "altkeyxref": ["alt", "key"],
        "ctrlkeyxref": ["ctrl", "key"],
        "enterkeyxref": ["enter", "key"],
        "pubkeyxref": ["public", "key"],
        "privkeyxref": ["private", "key"],
        "primkeyxref": ["primary", "key"],
        "fkeyxref": ["foreign", "key"],
        "keyinpxref": ["key", "input"],
        "dempartyxref": ["democratic", "party"],
        "socmediaxref": ["social", "media"],
        "socsecxref": ["social", "security"],
        "socworkxref": ["social", "work"],
        "physstrengthxref": ["physique", "strength"],
        "alifexref": ["alife"],
        "apriorixref": ["apriori"],
    }
    for src_p, placeholder in PROTECTED_PHRASES:
        s_prot = re.sub(rf"(?<![a-z0-9]){src_p}(?![a-z0-9])", placeholder, s_prot)

    raw_toks = [t for t in s_prot.split("_") if t]
    out_toks: list[str] = []
    for tok in raw_toks:
        if tok in RESTORE_PHRASES:
            for rt in RESTORE_PHRASES[tok]:
                if rt not in out_toks:
                    out_toks.append(rt)
            continue
        if tok in BANNED_SLUG_MODIFIERS:
            continue
        mapped = ADJECTIVE_TO_NOUN_MAP.get(tok, tok)
        for sub_tok in re.split(r"[-_]+", mapped):
            if sub_tok and sub_tok not in out_toks:
                out_toks.append(sub_tok)

    if not out_toks and raw_toks:
        FALLBACK_SOLE_NOUN = {
            "introduction": "orientation",
            "intro": "foundation",
            "overview": "outline",
            "basics": "foundation",
            "basic": "foundation",
            "summary": "digest",
            "analysis": "mechanism",
            "theme": "motif",
            "essence": "quiddity",
            "core": "foundation",
            "top": "ranking",
            "complete": "completeness",
            "actual": "record",
            "real": "record",
            "reality": "verity",
            "current": "status",
        }
        for rt in raw_toks:
            if rt in FALLBACK_SOLE_NOUN:
                out_toks = [FALLBACK_SOLE_NOUN[rt]]
                break
        if not out_toks:
            out_toks = ["record"]

    capped = out_toks[:max_tokens]
    core_str = "-".join(capped)
    if week_pfx:
        core_str = f"{week_pfx}-{core_str}" if core_str else week_pfx
    if date_sfx:
        core_str = f"{core_str}-{date_sfx}" if core_str else date_sfx
    return re.sub(r"-{2,}", "-", core_str.replace("_", "-")).strip("-")


def normalize_pmest_v2_facets(
    top_cat: str,
    subfields: list[str] | None = None,
    targets: list[str] | None = None,
    spaces: list[str] | None = None,
    matters: list[str] | None = None,
    energies: list[str] | None = None,
    methods: list[str] | None = None,
    *,
    max_matter_tokens: int = 5,
) -> dict[str, list[str]]:
    """
    SSOT PMEST v2 facet orthogonalizer & linguistic normalizer (`PMEST-KEBAB-AMP-DOLLAR-01` · Rules A, B, C, D):
    - Extracts embedded `{target}` entities, nationality/known `~space` tokens, and `!energy` action nouns from `;matter`.
    - Strips domain echo words (`anime` in `,arts,,ani`, etc.) and `@method` echo words (`terms` when `@dic`, etc.).
    - Uses `-` kebab-case for single concepts (zero `_` in `;matter`/`!energy`/`$alias`), `&` for intersection (`∩`),
      and `+` for union (`∪`); nominalizes adjectives (`controversial` -> `controversition`) and drops banned modifiers.
    """
    subs = [s.strip().lower() for s in (subfields or []) if s and s.strip()]
    tg_out: list[str] = []
    for t in (targets or []):
        for p in canonicalize_entity_slug(t).split("+"):
            if p and p not in tg_out:
                tg_out.append(p)

    sp_out: list[str] = []
    for sp in (spaces or []):
        for p in canonicalize_entity_slug(sp).split("+"):
            if p and p not in sp_out:
                sp_out.append(p)

    mt_out: list[str] = []
    for mt in (methods or []):
        c_mt = canonicalize_method_token(mt)
        if c_mt and c_mt not in mt_out:
            mt_out.append(c_mt)

    en_out: list[str] = []
    for en in (energies or []):
        for p in str(en).split("+"):
            n_en = normalize_energy_slug(p)
            if n_en and n_en not in en_out:
                en_out.append(n_en)

    ed = _load_entity_canonical_dict()
    t_map = ed.get("target_entities") or {}
    sp_map = ed.get("space_entities") or {}
    typos = ed.get("typo_correction_map") or {}

    # Build multi-token lookup for target/space extraction inside `;matter`
    phrase_targets: dict[tuple[str, ...], str] = {}
    phrase_spaces: dict[tuple[str, ...], str] = {}
    for canon_k, meta in t_map.items():
        for al in [canon_k, *(meta.get("en_aliases") or [])]:
            toks_al = tuple(t for t in re.split(r"[-_]+", al.lower()) if t)
            if toks_al:
                phrase_targets[toks_al] = canon_k
    for canon_k, meta in sp_map.items():
        for al in [canon_k, *(meta.get("en_aliases") or [])]:
            toks_al = tuple(t for t in re.split(r"[-_]+", al.lower()) if t)
            if toks_al:
                phrase_spaces[toks_al] = canon_k
    for k_ty, v_ty in typos.items():
        toks_ty = tuple(t for t in re.split(r"[-_]+", k_ty.lower()) if t)
        if not toks_ty:
            continue
        if v_ty in t_map or "+" in v_ty:
            phrase_targets[toks_ty] = v_ty
        elif v_ty in sp_map:
            phrase_spaces[toks_ty] = v_ty

    domain_echo: set[str] = set()
    if "ani" in subs:
        domain_echo.update({"anime", "animes"})
    if "manga" in subs:
        domain_echo.update({"manga", "mangas"})

    method_echo: set[str] = set()
    for mt in mt_out:
        if mt in ("dic", "term"):
            method_echo.update({"term", "terms", "dictionary", "glossary", "definition", "definitions"})
        elif mt == "guide":
            method_echo.update({"guide", "guides", "tutorial", "walkthrough"})
        elif mt == "comparative":
            method_echo.update({"comparison", "comparisons", "difference", "differences"})
        elif mt == "checklist":
            method_echo.update({"checklist", "checklists"})
        elif mt == "catalog":
            method_echo.update({"catalog", "catalogs"})
        elif mt == "profile":
            method_echo.update({"profile", "profiles", "biography"})
        elif mt == "spec":
            method_echo.update({"spec", "specs", "specification"})
        elif mt == "solution":
            method_echo.update({"solution", "solutions"})
        elif mt == "review":
            method_echo.update({"review", "reviews"})

    ma_out: list[str] = []
    pending_energies: list[str] = []

    for raw_m in (matters or []):
        for sub_m in str(raw_m).split("+"):
            amp_raw_parts = [p for p in sub_m.split("&") if p.strip()]
            if len(amp_raw_parts) >= 2:
                amp_norm_parts: list[str] = []
                for amp_sub in amp_raw_parts:
                    sub_res = normalize_pmest_v2_facets(
                        top_cat=top_cat,
                        subfields=subfields,
                        targets=[],
                        spaces=[],
                        matters=[amp_sub],
                        energies=[],
                        methods=mt_out,
                        max_matter_tokens=max_matter_tokens,
                    )
                    for _tg in sub_res.get("targets") or []:
                        if _tg not in tg_out:
                            tg_out.append(_tg)
                    for _sp in sub_res.get("spaces") or []:
                        if _sp not in sp_out:
                            sp_out.append(_sp)
                    for _en in sub_res.get("energies") or []:
                        if _en not in pending_energies:
                            pending_energies.append(_en)
                    for _ma in sub_res.get("matters") or []:
                        if _ma and _ma not in amp_norm_parts:
                            amp_norm_parts.append(_ma)
                if amp_norm_parts:
                    joined_amp = "&".join(amp_norm_parts)
                    if joined_amp not in ma_out:
                        ma_out.append(joined_amp)
                continue
            s_item = _strip_collision_version(sub_m.strip().lower())
            if not s_item:
                continue
            # Strip non-ASCII Hangul echo suffixes if ASCII tokens exist
            ascii_probe = re.sub(r"[^a-z0-9_-]+", "-", s_item).strip("-_")
            if ascii_probe:
                s_item = ascii_probe

            # Extract week prefix & trailing date
            week_pfx = ""
            m_wk = re.match(r"^(w\d{1,2}(?:[-_](?:w?\d{1,2}))?)[-_]+(.+)$", s_item)
            if m_wk:
                week_pfx = m_wk.group(1).replace("_", "-")
                s_item = m_wk.group(2)

            date_sfx = ""
            m_dt = re.search(r"[-_]+((?:19|20)\d{2}(?:[-_]\d{1,2}){1,2}|(?:19|20)\d{6}(?:t\d{2,6})?)$", s_item)
            if m_dt:
                date_sfx = m_dt.group(1).replace("_", "-")
                s_item = s_item[:m_dt.start()]

            toks = [t for t in re.split(r"[-_]+", s_item) if t]
            idx = 0
            rem_toks: list[str] = []
            while idx < len(toks):
                matched_len = 0
                for span in (4, 3, 2, 1):
                    if idx + span > len(toks):
                        continue
                    chunk = tuple(toks[idx:idx + span])
                    # Compound energy detection (`fact_check`, `reality_check`, `bug_fix`)
                    if span == 2 and chunk in (("fact", "check"), ("reality", "check")):
                        pending_energies.append("fact-check")
                        matched_len = 2
                        break
                    if span == 2 and chunk == ("bug", "fix"):
                        pending_energies.append("bug-fix")
                        matched_len = 2
                        break
                    if chunk in phrase_targets:
                        # Single-token ambiguous words check
                        if span == 1 and chunk[0] in ("oa", "gta", "cs2") and top_cat not in ("arts",):
                            continue
                        for p_t in phrase_targets[chunk].split("+"):
                            if p_t and p_t not in tg_out:
                                tg_out.append(p_t)
                        matched_len = span
                        break
                    if chunk in phrase_spaces:
                        # For ANY span == 1 match, only promote if target/energy/other core noun exists
                        if span == 1:
                            if chunk == ("x",) and idx + 1 < len(toks) and toks[idx + 1] in ("ray", "rays"):
                                pass
                            else:
                                other_core = [
                                    t for i_t, t in enumerate(toks)
                                    if i_t != idx and t not in BANNED_SLUG_MODIFIERS
                                ]
                                if not tg_out and not en_out and not pending_energies and not other_core:
                                    continue
                                for p_s in phrase_spaces[chunk].split("+"):
                                    if p_s and p_s not in sp_out:
                                        sp_out.append(p_s)
                                matched_len = span
                                break
                        else:
                            for p_s in phrase_spaces[chunk].split("+"):
                                if p_s and p_s not in sp_out:
                                    sp_out.append(p_s)
                            matched_len = span
                            break
                if matched_len > 0:
                    idx += matched_len
                    continue
                tok = toks[idx]
                if tok in NATIONALITY_TO_SPACE_MAP:
                    sp_canon = NATIONALITY_TO_SPACE_MAP[tok]
                    if sp_canon not in sp_out:
                        sp_out.append(sp_canon)
                    idx += 1
                    continue
                rem_toks.append(tok)
                idx += 1

            # Dynamic domain echo set once `sp_out` has been populated
            dyn_dom_echo = set(domain_echo)

            # Extract single-token action/energy nouns into pending_energies ONLY at tail position
            TRAILING_EVENT_FILLERS = {
                "event", "events", "case", "cases", "status", "info", "incident", "incidents",
            }
            non_energy_toks: list[str] = []
            item_energies: list[str] = []
            for i_rt, r_tok in enumerate(rem_toks):
                after_rt = rem_toks[i_rt + 1:]
                is_tail_energy = all(
                    (a in TRAILING_EVENT_FILLERS)
                    or (a in ENERGY_ACTION_NOUN_MAP)
                    or (a in BANNED_SLUG_MODIFIERS)
                    or (a in method_echo)
                    or (a in dyn_dom_echo)
                    for a in after_rt
                )
                if r_tok in ENERGY_ACTION_NOUN_MAP and is_tail_energy:
                    item_energies.append(ENERGY_ACTION_NOUN_MAP[r_tok])
                else:
                    non_energy_toks.append(r_tok)

            # Strip filler `event`/`events` when an energy like `!controversy` was extracted
            if (item_energies or pending_energies) and len(non_energy_toks) >= 1:
                cand_ev = [t for t in non_energy_toks if t not in ("event", "events")]
                if cand_ev or tg_out:
                    non_energy_toks = cand_ev

            # Strip domain & `@method` echo tokens ONLY if >=1 non-banned core token remains (or `{target}` exists)
            filtered_toks = list(non_energy_toks)
            cand_no_dom = [t for t in filtered_toks if t not in dyn_dom_echo]
            if any(t not in BANNED_SLUG_MODIFIERS for t in cand_no_dom) or (tg_out and not cand_no_dom and (item_energies or pending_energies)):
                filtered_toks = cand_no_dom
            cand_no_mth = [t for t in filtered_toks if t not in method_echo]
            if any(t not in BANNED_SLUG_MODIFIERS for t in cand_no_mth) or (
                tg_out and not cand_no_mth and set(filtered_toks) <= {"profile", "profiles", "biography"}
            ):
                filtered_toks = cand_no_mth

            # Target echo and space echo deduplication
            GENERIC_EXEMPT_NOUNS = {
                "game", "games", "world", "worlds", "dream", "star", "blue", "dark",
                "light", "girl", "girls", "art", "arts", "science", "studio", "hall",
                "card", "live", "phase", "green", "zone", "zero", "project", "blade",
                "impact", "archive", "shell",
            }
            echo_tokens: set[str] = set()
            for ent in tg_out + sp_out:
                ent_toks = [t for t in re.split(r"[-_]+", ent.lower()) if len(t) >= 2]
                co_occurring = [t for t in ent_toks if t in rem_toks]
                if len(co_occurring) >= 2:
                    echo_tokens.update(co_occurring)
                else:
                    for t in ent_toks:
                        if t not in GENERIC_EXEMPT_NOUNS:
                            echo_tokens.add(t)

            if echo_tokens:
                cand_no_echo = [t for t in filtered_toks if t not in echo_tokens]
                has_rem_core = any(t not in BANNED_SLUG_MODIFIERS for t in cand_no_echo)
                if has_rem_core or tg_out or en_out or pending_energies:
                    filtered_toks = cand_no_echo

            # Decide whether `item_energies` can move to `!energy`:
            # Safe if `{target}` is present OR at least 1 core noun remains in `;matter`!
            has_remaining_core = any(t not in BANNED_SLUG_MODIFIERS for t in filtered_toks)
            if has_remaining_core or tg_out:
                pending_energies.extend(item_energies)
            else:
                # Keep the primary energy noun in `;matter` so `matter|target` required check stays non-empty
                if item_energies:
                    filtered_toks.append(item_energies[0])
                    pending_energies.extend(item_energies[1:])

            if filtered_toks or week_pfx or date_sfx:
                rejoined = "_".join(filtered_toks)
                if week_pfx:
                    rejoined = f"{week_pfx}-{rejoined}" if rejoined else week_pfx
                if date_sfx:
                    rejoined = f"{rejoined}-{date_sfx}" if rejoined else date_sfx
                norm_m = normalize_matter_slug(rejoined, max_tokens=max_matter_tokens)
                if norm_m and norm_m not in ma_out:
                    ma_out.append(norm_m)

    for p_en in pending_energies:
        n_en = normalize_energy_slug(p_en)
        if n_en and n_en not in en_out:
            en_out.append(n_en)

    # Guarantee REQUIRED_FACET_ANY (`matter` or `target` must be non-empty!)
    if not tg_out and not ma_out:
        if en_out:
            ma_out.append(en_out.pop(0))
        elif matters:
            ma_out.append(normalize_matter_slug(matters[0], max_tokens=max_matter_tokens) or "record")

    tg_out = sorted(_dedupe(tg_out))
    sp_out = sorted(_dedupe(sp_out)) if len(sp_out) > 1 else _dedupe(sp_out)
    return {
        "targets": tg_out,
        "spaces": sp_out,
        "matters": ma_out,
        "energies": _dedupe(en_out),
        "methods": _dedupe(mt_out),
    }


# [[910.codey]] - 코드 인프라
TYPE_ONTOLOGY_JSON = VAULT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.type-ontology.json"

_TEMPLATE_AXIS_TYPES: frozenset[str] = frozenset({
    "guide", "study-guide", "checklist", "qa", "faq", "table", "matrix", "ranking",
    "tier-list", "timeline", "roadmap", "protocol", "specification", "cheatsheet",
    "template", "recipe", "walkthrough", "catalog", "rubric", "manual", "tutorial",
    "playbook", "scorecard", "worksheet", "handout", "syllabus", "chronology",
})

_METHODOLOGY_AXIS_TYPES: frozenset[str] = frozenset({
    "comparison", "analysis", "critique", "evaluation", "fact-check", "case-study",
    "benchmark", "troubleshooting", "taxonomy", "synthesis", "simulation", "prediction",
    "interpretation", "coaching", "audit", "verification", "retrospective", "forensics",
    "postmortem", "diagnosis", "experiment", "ablation", "root-cause", "meta-analysis",
    "derivation", "proof",
})


def classify_type_axis(val: str) -> str:
    """Classify any valid kebab-case `type` token into one of the 4 ontology axes: content, template, methodology, system."""
    tok = _clean_scalar_token(val).lower()
    if (
        tok in SYSTEM_EXCLUSIVE_TYPES
        or tok in {"recommend", "plan", "workpaper", "workpiece", "output"}
        or tok.endswith(("skill", "-manifest", "-card"))
    ):
        return "system"
    if tok in _TEMPLATE_AXIS_TYPES or tok.endswith((
        "-guide", "-list", "-table", "-matrix", "-sheet", "-roadmap",
        "-chart", "-template", "-protocol", "-spec", "-manual", "-rubric",
    )):
        return "template"
    if tok in _METHODOLOGY_AXIS_TYPES or tok.endswith((
        "-analysis", "-study", "-check", "-audit", "-test", "-comparison",
        "-troubleshooting", "-coaching", "-critique", "-benchmark", "-evaluation",
    )):
        return "methodology"
    return "content"


def resolve_or_register_type(
    val: str,
    axis: str | None = None,
    persist: bool = False,
    ontology_path: Path | None = None,
) -> str | None:
    """Validate flexible 4-axis kebab-case type token and optionally auto-categorize & persist unseen tokens to ,.json.type-ontology.json."""
    canon = canonicalize_type_token(val)
    if not canon:
        return None
    target_json = ontology_path or TYPE_ONTOLOGY_JSON
    if persist and target_json.is_file():
        try:
            payload = json.loads(target_json.read_text(encoding="utf-8"))
            dims = payload.setdefault("dimensions", {})
            known_in_dims = {
                str(item).strip().lower()
                for items in dims.values()
                if isinstance(items, list)
                for item in items
            }
            if canon not in known_in_dims:
                inferred_axis = axis if axis in ("content", "template", "methodology", "system") else classify_type_axis(canon)
                dim_list = dims.setdefault(inferred_axis, [])
                if canon not in dim_list:
                    dim_list.append(canon)
                auto_reg = payload.setdefault("auto_registered", {})
                if canon not in auto_reg:
                    auto_reg[canon] = {"axis": inferred_axis, "registered_at": now_iso()[1]}
                payload["updated_at"] = now_iso()[1]
                target_json.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
        except (OSError, ValueError, TypeError):
            pass
    return canon


def is_valid_wiki_tag(val: str) -> bool:
    tok = _clean_scalar_token(val).lstrip("#").strip()
    if not tok or len(tok) > 100:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok):
        return False
    if _BAD_WIKI_TAG_RE.search(tok):
        return False
    if re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return True


def is_valid_type_value(val: str) -> bool:
    tok = _clean_scalar_token(val).lower()
    if not tok or len(tok) < 2 or len(tok) > 40:
        return False
    if tok in BANNED_AMBIGUOUS_TYPES or tok in NON_TYPE_FILE_EXTENSIONS:
        return False
    if tok in UNIVERSITY_COURSE_SLUGS:
        return False
    if is_temporal_or_timezone_token(tok) or _WEEK_EXACT_RE.match(tok) or _COURSE_WEEK_SUFFIX_RE.search(tok):
        return False
    if _ROUTINE_CLASS_RE.search(tok) or _OPERATIONAL_POLLUTION_RE.search(tok):
        return False
    if is_valid_category_value(tok) or re.match(r"^\d{3}(?:-\d{3})?\.", tok):
        return False
    return bool(FLEXIBLE_TYPE_KEBAB_RE.match(tok))


def is_valid_system_type(val: str) -> bool:
    return is_valid_type_value(val)


def is_valid_form_value(val: str) -> bool:
    return is_valid_type_value(val)


def canonicalize_type_token(val: str) -> str | None:
    tok = _clean_scalar_token(val).lower()
    if not tok:
        return None
    if tok == "ruskill":
        return "rule"
    if tok in AMBIGUOUS_TYPE_REMAP:
        return AMBIGUOUS_TYPE_REMAP[tok]
    if tok in BANNED_AMBIGUOUS_TYPES or tok in NON_TYPE_FILE_EXTENSIONS:
        return None
    if is_valid_type_value(tok):
        return tok
    return None


def _strip_fenced_code_blocks(text: str) -> str:
    if not text:
        return ""
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        s = line.lstrip()
        if s.startswith(("```", "~~~")):
            mark = s[:3]
            if fence is None:
                fence = mark
            elif mark == fence:
                fence = None
            continue
        if fence is None:
            out.append(line)
    return "\n".join(out)


_COMPANION_TYPE_BY_PRIMARY: dict[str, tuple[str, ...]] = {
    "comparison": ("analysis",),
    "critique": ("analysis",),
    "evaluation": ("analysis",),
    "fact-check": ("analysis",),
    "case-study": ("analysis",),
    "interpretation": ("analysis",),
    "synthesis": ("analysis",),
    "benchmark": ("comparison",),
    "tier-list": ("ranking",),
    "walkthrough": ("guide",),
    "cheatsheet": ("guide",),
    "recipe": ("guide",),
}


def infer_flexible_types(
    stem: str = "",
    title_or_aliases: list[str] | str = "",
    body: str = "",
    explicit_types: list[str] | None = None,
    *,
    max_types: int = 1,
    upgrade_generic_analysis: bool = False,
    persist_new_type: bool = False,
) -> list[str]:
    """
    4차원(내용 성격 · 템플릿/서식 · 방법론 · 시스템/일정) 유연 단일 `type` 추론기 (2026-11-13 확정: 노트당 무조건 1개, 파일명 접미사와 1:1 일치).
    - 이미 확정된 패싯 파일명(`.<type>`)이 있고 `upgrade_generic_analysis=False`이면 무조건 파일명 접미사 `[suf_canon]` 단 1개를 반환한다 (복수 병기 절대 금지).
    - 신규 생성 또는 리네임 단계(`upgrade_generic_analysis=True`)에서 기존 접미사가 없거나 포괄적 `analysis`일 때는 `explicit_types`·제목·별칭·본문 구조에서 가장 구체적인 단일 `type` 1개를 선정하고 필요 시 `,.json.type-ontology.json`에 자동 등록한다.
    """
    cap = max(1, int(max_types))
    clean_stem = str(stem or "").strip()
    if clean_stem.endswith(".md"):
        clean_stem = clean_stem[:-3]

    low_stem = clean_stem.lower()
    suf_canon: str | None = None
    if "." in low_stem and not low_stem.startswith((",.map.", ",.ui.", ",.dashboard.", ",.raw.", ",.wiki.")):
        suf_raw = low_stem.rsplit(".", 1)[-1]
        is_comma_content = clean_stem.startswith(",") and not clean_stem.startswith(",.")
        if is_comma_content or suf_raw in CANONICAL_TYPES:
            suf_canon = canonicalize_type_token(suf_raw)

    # Strict 1:1 lockstep with filename suffix on named content notes unless explicitly upgrading generic `.analysis`
    if suf_canon and not (upgrade_generic_analysis and suf_canon == "analysis"):
        if persist_new_type:
            resolve_or_register_type(suf_canon, persist=True)
        return [suf_canon]

    seed: list[str] = []
    for raw_t in _as_list(explicit_types):
        ct = canonicalize_type_token(raw_t)
        if ct and ct not in seed:
            seed.append(ct)

    if any(t in SYSTEM_EXCLUSIVE_TYPES for t in seed) or low_stem.startswith(
        (
            ",.map.",
            ",.ui.",
            ",.dashboard.",
            ",.raw.",
            ",.wiki.",
            ",.ruskill.",
            ",.cskill.",
            ",.txskill.",
            ",.taskill.",
            ",.corskill.",
            ",.wfskill.",
            ",.utrskill.",
            ",.baking.",
            ",.custom.",
            ",tasknote",
            ",routine",
        )
    ):
        if low_stem.startswith(",routine") and low_stem.endswith(".recommend"):
            return ["recommend"]
        sys_pick = seed[0] if seed else ("moc" if low_stem.startswith(",.map.") else "tasks")
        return [sys_pick]

    # Prefer specific non-'analysis' explicit types first when upgrading generic analysis
    specific_seed = [t for t in seed if t != "analysis" and t not in SYSTEM_EXCLUSIVE_TYPES]
    candidates: list[str] = list(specific_seed)

    def _add(tok: str) -> None:
        c = canonicalize_type_token(tok)
        if c and c not in candidates and c not in SYSTEM_EXCLUSIVE_TYPES:
            if c == "qa" and "faq" in candidates:
                return
            if c == "faq" and "qa" in candidates:
                return
            candidates.append(c)

    alias_texts = _as_list(title_or_aliases) if isinstance(title_or_aliases, (list, tuple, set)) else (
        [str(title_or_aliases)] if title_or_aliases else []
    )
    stem_tail = clean_stem.split(";;", 1)[-1] if ";;" in clean_stem else clean_stem
    meta_blob = " ".join([stem_tail, *alias_texts]).lower()
    nofence = _strip_fenced_code_blocks(body or "")

    # 1. Lexical signals from stem / title / aliases
    if re.search(r"(?:\bvs\b|\bversus\b|\bcomparison\b|비교|대조|차이점)", meta_blob):
        _add("comparison")
    if re.search(r"(?:\btroubleshooting\b|\bdebug(?:ging)?\b|\bbugfix\b|트러블슈팅|오류\s*해결|에러\s*해결|디버깅)", meta_blob):
        _add("troubleshooting")
    if re.search(r"(?:\bcase-study\b|(?:^|-)case(?:\.|$)|사례\s*연구|케이스\s*스터디)", meta_blob):
        _add("case-study")
    if re.search(r"(?:\bfact-check\b|팩트체크|사실\s*검증)", meta_blob):
        _add("fact-check")
    if re.search(r"(?:\bbenchmark\b|벤치마크|성능\s*측정|성능\s*비교)", meta_blob):
        _add("benchmark")
    if re.search(r"(?:\bchecklist\b|체크리스트|점검표)", meta_blob):
        _add("checklist")
    if re.search(r"(?:\bfaq\b|자주\s*묻는\s*질문)", meta_blob):
        _add("faq")
    elif re.search(r"(?:\bqa\b|\bq&a\b|문답|질의응답)", meta_blob):
        _add("qa")
    if re.search(r"(?:\btier-list\b|티어표|티어\s*리스트)", meta_blob):
        _add("tier-list")
    elif re.search(r"(?:\branking\b|\btop-?\d+\b|순위|랭킹)", meta_blob):
        _add("ranking")
    if re.search(r"(?:\broadmap\b|로드맵)", meta_blob):
        _add("roadmap")
    if re.search(r"(?:\bsummary\b|요약|총정리)", meta_blob):
        _add("summary")
    if re.search(r"(?:\btimeline\b|\bchronology\b|타임라인|연대기|변천사)", meta_blob):
        _add("timeline")
    if re.search(r"(?:\bstudy-guide\b|학습\s*가이드|시험\s*대비)", meta_blob):
        _add("study-guide")
    if re.search(r"(?:\bwalkthrough\b|공략)", meta_blob):
        _add("walkthrough")
    if re.search(r"(?:\bcheatsheet\b|치트시트|요약표)", meta_blob):
        _add("cheatsheet")
    if re.search(r"(?:\bprotocol\b|프로토콜|규약)", meta_blob):
        _add("protocol")
    if re.search(r"(?:\bguide\b|\bhowto\b|\btutorial\b|\bmanual\b|가이드|매뉴얼|사용법|설치법)", meta_blob):
        _add("guide")
    if re.search(r"(?:\bprofile\b|프로필|인물\s*정보)", meta_blob):
        _add("profile")
    if re.search(r"(?:\blore\b|세계관|설정집|로어)", meta_blob):
        _add("lore")
    if re.search(r"(?:\breview\b|리뷰|후기|감상평)", meta_blob):
        _add("review")
    if re.search(r"(?:\bglossary\b|용어집|용어\s*사전)", meta_blob):
        _add("glossary")

    # 2. Structural Markdown signals from body (outside code fences)
    if nofence and not candidates:
        chk_hits = len(re.findall(r"(?m)^\s*-\s*\[[ xX]\]\s+\S", nofence))
        if chk_hits >= 2:
            _add("checklist")

        qa_hits = len(
            re.findall(
                r"(?m)^(?:#{2,5}\s*)?(?:\*{0,2}Q\d*[.:]\s+|\*{0,2}질문\s*\d*[.:]\s+)",
                nofence,
            )
        )
        if qa_hits >= 2:
            _add("qa")

        has_cause = bool(
            re.search(r"(?m)^#{2,5}\s*.*(?:원인|증상|오류|에러|root\s*cause|symptom)", nofence, re.I)
        )
        has_fix = bool(
            re.search(r"(?m)^#{2,5}\s*.*(?:해결|조치|복구|우회|패치|fix|resolution|workaround)", nofence, re.I)
        )
        if has_cause and has_fix:
            _add("troubleshooting")

        step_hits = len(
            re.findall(r"(?:(?:\bstep\s*\d+\b)|(?:\d+\s*단계)|(?:설치\s*절차)|(?:실행\s*순서))", nofence, re.I)
        )
        if step_hits >= 2 and "study-guide" not in candidates and "walkthrough" not in candidates:
            _add("guide")

        sep_match = re.search(r"(?m)^\s*\|?(?:\s*:?-{3,}:?\s*\|){2,}\s*:?-{3,}:?\s*\|?\s*$", nofence)
        has_any_sep = bool(re.search(r"(?m)^\s*\|?\s*:?-{3,}:?\s*\|", nofence))
        pipe_rows = len(re.findall(r"(?m)^\s*\|.+\|.+\|\s*$", nofence))
        has_comp_heading = bool(re.search(r"(?m)^#{2,5}\s*.*(?:비교|대조|차이|\bvs\b|장단점)", nofence, re.I))
        if pipe_rows >= 3 and (sep_match is not None or (has_any_sep and has_comp_heading)):
            _add("comparison")

        yr_hits = len(re.findall(r"(?m)^\s*[-*]\s*\*{0,2}(?:19|20)\d{2}(?:년|[./-]\d{1,2})", nofence))
        if yr_hits >= 3:
            _add("timeline")

    if not candidates:
        candidates.append(suf_canon or (seed[0] if seed else "note"))

    picked = candidates[:cap]
    if persist_new_type and picked:
        resolve_or_register_type(picked[0], persist=True)
    return picked


def infer_primary_type(
    stem: str = "",
    title_or_aliases: list[str] | str = "",
    body: str = "",
    explicit_types: list[str] | None = None,
    *,
    upgrade_generic_analysis: bool = True,
    persist_new_type: bool = True,
) -> str:
    """Return the SINGLE canonical primary `type` for a note (default `'note'` for general literature notes under PMEST v2)."""
    res = infer_flexible_types(
        stem=stem,
        title_or_aliases=title_or_aliases,
        body=body,
        explicit_types=explicit_types,
        max_types=1,
        upgrade_generic_analysis=upgrade_generic_analysis,
        persist_new_type=persist_new_type,
    )
    return res[0] if res else "note"


def _yaml_item(value: str) -> str:
    value = str(value).strip()
    m_cmt = re.match(r'^["\']?([^"\'#\s]+)["\']?\s+#\s*(.+)$', value)
    if m_cmt:
        return f'"{m_cmt.group(1)}"  # {m_cmt.group(2).strip()}'
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        value = value[1:-1].strip()
    # 2026-10-31: 모든 YAML 리스트 아이템을 큰따옴표("...")로 감싸도록 강제 (,.py.audit.ruskill-and-py-tools.py quote 규칙 100% 일치)
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _yaml_list_block(key: str, values) -> str:
    items = _dedupe(_as_list(values))
    if not items:
        return ""
    lines = [f"{key}:"]
    lines.extend(f"  - {_yaml_item(item)}" for item in items)
    return "\n".join(lines) + "\n"


def _yaml_list_value(values) -> str:
    items = _dedupe(_as_list(values))
    if not items:
        return "[]"
    return "\n" + "\n".join(f"  - {_yaml_item(item)}" for item in items)


DEFAULT_RELATION_IDS = {
    "rule_id": [
        '"ukdjy2rrmh"  # ,.ruskill.format.link',
        '"eibiks4awt"  # ,.ruskill.name.file.source.assignment',
        '"mvy3kll9og"  # ,.ruskill.format.quote',
    ],
    "skill_id": [
        '"nzuvaxzczw"  # ,.cskill.py.agent.logger',
        '"fyojvwji0z"  # ,.cskill.py.tools-catalog',
        '"hituk5omho"  # ,.corskill.yaml.frame.generator',
    ],
    "code_id": [
        '"n6qfiynu6w"  # ,.py.mkdn.edit.py',
        '"1aemgqxlqi"  # ,.py.outlink.by-embedding.py',
        '"jin9xgpm21"  # ,.py.yaml.required-check.py',
    ],
}
DEFAULT_RELATION_OUTLINKS = {
    "rule_id": [
        '"ukdjy2rrmh"  # ,.ruskill.format.link',
        '"eibiks4awt"  # ,.ruskill.name.file.source.assignment',
        '"mvy3kll9og"  # ,.ruskill.format.quote',
    ],
    "skill_id": [
        '"nzuvaxzczw"  # ,.cskill.py.agent.logger',
        '"fyojvwji0z"  # ,.cskill.py.tools-catalog',
        '"hituk5omho"  # ,.corskill.yaml.frame.generator',
    ],
    "code_id": [
        '"n6qfiynu6w"  # ,.py.mkdn.edit.py',
        '"1aemgqxlqi"  # ,.py.outlink.by-embedding.py',
        '"jin9xgpm21"  # ,.py.yaml.required-check.py',
    ],
}
COMMON_LIST_KEYS = (
    "aliases",
    "type",
    "form",  # 2026-10-30 22:52: info→form 개명; 2026-11-13: type 단일 키 통일(레거시 입력 흡수용)
    "category",
    "target",
    "space",
    "personality",
    "matter",
    "energy",
    "method",
    "tags",
)
FRAME_DEFAULT_LIST_VALUES = {
    "daily": {"type": ["daily"]},  # 2026-11-13: form→type 단일 키 통일 (이전 문구: "daily": {"form": ["daily"]},)
}


def _values_for_list_block(frame_name: str, key: str, values: dict) -> list[str]:
    if key == "type":
        merged_raw = (
            _as_list(values.get("type"))
            + _as_list(values.get("form"))
            + _as_list(values.get("info"))
        )
        normalized: list[str] = []
        for raw_tok in merged_raw:
            canon = canonicalize_type_token(raw_tok)
            if canon and canon not in normalized:
                normalized.append(canon)
        if not normalized:
            defaults = FRAME_DEFAULT_LIST_VALUES.get(frame_name, {}).get("type", [])
            for d_tok in defaults:
                canon_d = canonicalize_type_token(d_tok)
                if canon_d and canon_d not in normalized:
                    normalized.append(canon_d)
        if not normalized and frame_name != "vault":
            canon_fn = canonicalize_type_token(frame_name)
            if canon_fn:
                normalized.append(canon_fn)
        return normalized

    items = _as_list(values.get(key))
    if key == "form" and not items:
        items = _as_list(values.get("info"))
    if key == "aliases" and not items and values.get("description"):
        return [str(values["description"])]
    if not items:
        items = FRAME_DEFAULT_LIST_VALUES.get(frame_name, {}).get(key, [])
    return items


def _prepare_common_list_blocks(frame_name: str, values: dict) -> None:
    for key in COMMON_LIST_KEYS:
        values.setdefault(f"{key}_block", _yaml_list_value(_values_for_list_block(frame_name, key, values)))
    values.setdefault("info_block", values.get("type_block"))  # 2026-11-13: 레거시 {info_block} 자리표시자도 type_block과 동기화


def _frontmatter_text(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.DOTALL)
    return m.group(1) if m else ""


def _frontmatter_scalar(path: Path, key: str) -> str:
    fm = _frontmatter_text(path)
    if not fm:
        return ""
    m = re.search(rf"^{re.escape(key)}:[ \t]*([^\r\n#]+)?", fm, re.MULTILINE)
    if not m:
        return ""
    return (m.group(1) or "").strip().strip('"').strip("'")


def _frontmatter_list(path: Path, key: str) -> list[str]:
    fm = _frontmatter_text(path)
    if not fm:
        return []
    m = re.search(
        rf"^{re.escape(key)}:[ \t]*(?:\r?\n(?P<block>(?:[ \t]+-\s*.*(?:\r?\n|$))+)|(?P<inline>[^\r\n]*))",
        fm,
        re.MULTILINE,
    )
    if not m:
        return []
    block = m.group("block")
    if block:
        out = []
        for line in block.splitlines():
            s = re.sub(r"^[ \t]+-\s*", "", line).strip()
            if " #" in s:
                s = s.split(" #", 1)[0].strip()
            s = s.strip('"').strip("'")
            if s and s != "[]":
                out.append(s)
        return _dedupe(out)
    inline = (m.group("inline") or "").strip()
    if not inline or inline == "[]":
        return []
    if inline.startswith("[") and inline.endswith("]"):
        inline = inline[1:-1].strip()
        if not inline:
            return []
        return _dedupe([p.strip().strip('"').strip("'") for p in inline.split(",") if p.strip()])
    return [inline.strip('"').strip("'")]


def _relpath(path: Path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(VAULT).as_posix()
    except ValueError:
        posix = p.as_posix().replace("\\", "/")
        v_seg = f"/{VAULT.name}/" if VAULT.name else ""
        if v_seg and v_seg in posix:
            return posix.rsplit(v_seg, 1)[-1]
        return posix


def _load_embedding_index():
    _sync_embedding_index_if_needed()
    if not EMBED_NPZ.exists() or not EMBED_PATHS.exists():
        raise RuntimeError(
            "Smart Connections embedding index is missing. "
            "Run ,.py.sync.embedding.py sync after Smart Connections indexing."
        )
    import numpy as np

    vectors = np.load(EMBED_NPZ)["vectors"]
    paths = json.loads(EMBED_PATHS.read_text(encoding="utf-8"))
    alive = np.array([(VAULT / p).exists() for p in paths])
    return vectors[alive], [p for p, ok in zip(paths, alive) if ok]


def _sync_embedding_index_if_needed() -> None:
    """Skill YAML ID 자동 산출 직전 915-005.embedding stale 여부를 확인하고 sync."""
    if not EMBED_SYNC_PATH.exists():
        raise RuntimeError(f"Embedding sync script missing: {EMBED_SYNC_PATH}")
    if "hrn_embedding_sync" in sys.modules:
        sync_mod = sys.modules["hrn_embedding_sync"]
    else:
        spec = spec_from_file_location("hrn_embedding_sync", EMBED_SYNC_PATH)
        assert spec is not None and spec.loader is not None
        sync_mod = module_from_spec(spec)
        sys.modules[spec.name] = sync_mod
        spec.loader.exec_module(sync_mod)
    rc = sync_mod.cmd_sync(force=False)
    if rc:
        raise RuntimeError(f"Embedding sync failed before skill YAML generation: rc={rc}")


def _find_embedding_index(paths: list[str], out_path: Path, values: dict) -> int | None:
    rel = _relpath(out_path)
    title = str(values.get("title") or "").strip().strip('"').strip("'")
    candidates = [rel]
    if title:
        candidates.append(title)
        candidates.append(title + ".md")
    stems = {Path(c).stem for c in candidates if c}
    for i, p in enumerate(paths):
        if p == rel or p in candidates:
            return i
        if Path(p).stem in stems:
            return i
    return None


def _is_skill_path(rel: str) -> bool:
    name = Path(rel).name
    return (
        # @920.prompt — 프롬프트
        rel.startswith(SKILL_DIR_REL)
        and name.startswith((",.cskill.", ",.taskill.", ",.wfskill.", ",.txskill.", ",.corskill.", ",.utrskill."))
        and rel.endswith(".md")
    )


def _is_rule_path(rel: str) -> bool:
    return (
        # @921-800.ruskill — SSOT 규칙
        rel.startswith(RULE_DIR_REL)
        and Path(rel).name.startswith(",.ruskill.")
        and rel.endswith(".md")
    )


def _is_code_ref_path(rel: str) -> bool:
    name = Path(rel).name
    # @910.codey — 코드 인프라
    return rel.startswith(CODE_DIR_REL) and name.startswith(",.") and rel.endswith(".md")


def _registry_id_for_rel(rel: str) -> str:
    stem = Path(rel).stem
    key = _id_mod.registry_key_from_outlink(f"[[{stem}]]")
    return _id_mod.lookup(key) if key else ""


def _top_embedding_paths(vectors, paths: list[str], target_idx: int,
                         predicate, limit: int, min_score: float = 0.50) -> list[tuple[str, float]]:
    import numpy as np

    scores = vectors @ vectors[target_idx]
    order = np.argsort(-scores)
    out = []
    for idx in order:
        idx = int(idx)
        if idx == target_idx:
            continue
        rel = paths[idx]
        if not predicate(rel):
            continue
        score = float(scores[idx])
        if score < min_score:
            continue
        out.append((rel, score))
        if len(out) >= limit:
            break
    return out


_HARRIER_DECIDER_MOD = None


def _get_harrier_decider():
    """Load Harrier-OSS-v1-0.6B + LanceDB + OpenDecider-small once via `,.code-harness.stack.py`."""
    global _HARRIER_DECIDER_MOD
    if _HARRIER_DECIDER_MOD is not None:
        return _HARRIER_DECIDER_MOD
    stack_path = Path(__file__).parent / ",.code-harness.stack.py"
    if stack_path.is_file():
        if "code_harness_stack_yaml" in sys.modules:
            _HARRIER_DECIDER_MOD = sys.modules["code_harness_stack_yaml"].load()
            return _HARRIER_DECIDER_MOD
        spec = spec_from_file_location("code_harness_stack_yaml", stack_path)
        if spec and spec.loader:
            mod = module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            _HARRIER_DECIDER_MOD = mod.load()
            return _HARRIER_DECIDER_MOD
    return None


def _id_with_comment(file_id: str, rel: str) -> str:
    return f'"{file_id}"  # {Path(rel).stem}' if file_id else ""


def _infer_skill_ids_by_embedding(out_path: Path, values: dict) -> dict[str, list[str]]:
    # 1순위: Harrier-OSS-v1-0.6B (1024d) + LanceDB + OpenDecider-small 3단계 파이프라인
    hd = _get_harrier_decider()
    if hd is not None:
        try:
            hint_text = " ".join(
                str(values.get(k) or "") for k in ("title", "aliases", "description", "type", "tags")
            )
            rels = hd.infer_relations_for_file(out_path, text=hint_text, use_decider=True)
            if any(rels.get(k) for k in ("rule_id", "skill_id", "code_id", "ids_outlink")):
                return {
                    "code_id": rels.get("code_id", [])[:3],
                    "rule_id": rels.get("rule_id", [])[:3],
                    "skill_id": rels.get("skill_id", [])[:3],
                    "ids_outlink": rels.get("ids_outlink", [])[:6],
                }
        except Exception:
            pass

    # Fallback: legacy NPZ if LanceDB is unavailable
    vectors, paths = _load_embedding_index()
    target_idx = _find_embedding_index(paths, out_path, values)
    if target_idx is None:
        raise RuntimeError(
            "Skill auto-id requires the target file in embedding index: "
            f"{_relpath(out_path)}"
        )

    skill_refs = _top_embedding_paths(vectors, paths, target_idx, _is_skill_path, limit=3)
    rule_refs = _top_embedding_paths(vectors, paths, target_idx, _is_rule_path, limit=3)
    code_refs = _top_embedding_paths(vectors, paths, target_idx, _is_code_ref_path, limit=3)

    skill_ids = []
    rule_ids = []
    code_ids = []
    ids_outlink = []

    for rel, _score in skill_refs:
        path = VAULT / rel
        fid = _frontmatter_scalar(path, "file_id") or _registry_id_for_rel(rel)
        if fid:
            entry = _id_with_comment(fid, rel)
            skill_ids.append(entry)
            ids_outlink.append(entry)
        code_ids.extend(_frontmatter_list(path, "code_id"))

    for rel, _score in rule_refs:
        path = VAULT / rel
        fid = _frontmatter_scalar(path, "file_id") or _registry_id_for_rel(rel)
        if fid:
            entry = _id_with_comment(fid, rel)
            rule_ids.append(entry)
            ids_outlink.append(entry)
        code_ids.extend(_frontmatter_list(path, "code_id"))

    for rel, _score in code_refs:
        fid = _registry_id_for_rel(rel) or _frontmatter_scalar(VAULT / rel, "file_id")
        if fid:
            entry = _id_with_comment(fid, rel)
            code_ids.append(entry)
            ids_outlink.append(entry)

    inferred = {
        "code_id": _dedupe(code_ids)[:3],
        "rule_id": _dedupe(rule_ids)[:3],
        "skill_id": _dedupe(skill_ids)[:3],
        "ids_outlink": _dedupe(ids_outlink)[:6],
    }
    if not any(inferred.values()):
        raise RuntimeError(
            "Embedding found no usable code/rule/skill ID candidates "
            f"for {_relpath(out_path)}"
        )
    return inferred


def _default_relation_items(key: str, include_code: bool) -> list[str]:
    if key == "ids_outlink":
        groups = ["rule_id", "skill_id"] + (["code_id"] if include_code else [])
        out: list[str] = []
        for group in groups:
            out.extend(DEFAULT_RELATION_OUTLINKS[group])
        return out
    if key == "code_id" and not include_code:
        return []
    return DEFAULT_RELATION_IDS.get(key, [])


def _prepare_relation_blocks(
    out_path: Path,
    values: dict,
    *,
    include_code: bool,
    infer_missing: bool,
) -> None:
    keys = ["heading_id", "rule_id", "skill_id"]
    if include_code:
        keys.append("code_id")
    keys.append("ids_outlink")
    if all(values.get(f"{key}_block") is not None for key in keys):
        return

    explicit = {key: _as_list(values.get(key)) for key in keys}
    inferred: dict[str, list[str]] = {}
    if infer_missing and any(not items for items in explicit.values()):
        try:
            inferred = _infer_skill_ids_by_embedding(out_path, values)
        except RuntimeError:
            inferred = {}

    for key in keys:
        items = explicit.get(key) or inferred.get(key, []) or _default_relation_items(key, include_code)
        values.setdefault(f"{key}_block", _yaml_list_value(items))


def fill_frame(frame: str, **values) -> str:
    """프레임 내 {placeholder} 치환 및 빈 선택 속성(category: [], personality: [] 등) 줄 제거."""
    result = frame
    for k, v in values.items():
        result = result.replace("{" + k + "}", "" if v is None else str(v))
    result = result.replace(": \n", ":\n")
    # 남은 placeholder {any} 제거
    result = re.sub(r"\{[a-zA-Z_][\w]*\}", "", result)
    # 값이 없는 빈 리스트 속성(type: [], category: [], target: [], space: [], personality: [], form: [], matter: [], energy: [], method: []) 줄 완전 생략
    result = re.sub(r"^(?:type|category|target|space|personality|form|matter|energy|method):\s*\[\]\s*\r?\n", "", result, flags=re.MULTILINE)
    return result


def gen_file(frame_name: str, out_path: Path, force: bool = False,
             register: bool = True, **values) -> Path:
    """프레임 기반 파일 생성 및 ID 등록."""
    if frame_name == "vault":
        out_path = coerce_to_raw_vault_path(out_path)
    frame_text = load_frame(frame_name)

    # 기본값 보강
    if "file_id" not in values:
        values["file_id"] = _id_mod.gen_id()
    if "calender" not in values or "created_date" not in values or "modified_date" not in values:
        c, dt = now_iso()
        values.setdefault("calender", values.get("created", c))
        values.setdefault("created_date", dt)
        values.setdefault("modified_date", dt)
    _prepare_common_list_blocks(frame_name, values)
    if frame_name in {"rule", "skill", "cskill", "baking", "test"}:
        _prepare_relation_blocks(
            out_path,
            values,
            include_code=(frame_name != "rule"),
            infer_missing=True,
        )

    body = fill_frame(frame_text, **values)

    if out_path.exists() and not force:
        raise FileExistsError(f"{out_path} already exists. Use force=True to overwrite.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body, encoding="utf-8", newline="\n")

    # ID 등록 (ID SSOT 활용)
    if register and values.get("title") and values.get("file_id"):
        name_key = _id_mod.title_to_name_key(str(values["title"]))
        _id_mod.register(name_key, str(values["file_id"]))

    return out_path


def parse_frontmatter(text: str) -> dict:
    """YAML Frontmatter 추출 및 파싱 (간이).
    복잡한 YAML 은 외부 라이브러리 권장하나, 하네스 기본은 정규식/json 활용.
    """
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.DOTALL)
    if not m:
        return {}
    content = m.group(1)
    data = {}
    # 단순 key: value 파싱
    for line in content.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            # 따옴표 제거 및 strip
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def build_frontmatter(data: dict) -> str:
    """데이터 딕셔너리를 YAML Frontmatter 블록으로 변환."""
    lines = ["---"]
    for k, v in data.items():
        if isinstance(v, list):
            lines.append(f"{k}:")
            for item in v:
                lines.append(f'  - "{item}"')
        else:
            # 텍스트 값은 항상 따옴표 포함 (vault 룰)
            lines.append(f'{k}: "{v}"')
    lines.append("---")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────
# Bulk-apply 검증 helper — apply 직후 strict-validator 자동 호출 의무화
# Why: ,.memory.fb.bulk-regex-multiline-risk (153파일 사고 방지).
#      Obsidian UI 파싱 캐시 갱신 느려서 망가진 yaml 즉시 안 보임 → apply
#      직후 PyYAML safe_load + custom lint 0건 검증.
# ─────────────────────────────────────────────────────────────────────

# @910.codey — 코드 인프라
try:
    _VALIDATOR_PATH = _ft_mod.resolve("qkslz8saip")
except Exception:
    _VALIDATOR_PATH = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.yaml.strict-validator.py"


def _baseline_issues(scan_path: Path | None = None) -> dict:
    """validator 호출 전 vault 의 기존 issue 스냅샷 (apply 직후 신규 issue만 검출)."""
    import subprocess, json as _json
    cmd = [sys.executable, "-B", "-X", "utf8", str(_VALIDATOR_PATH), "--json"]
    if scan_path is not None:
        cmd += ["--path", str(scan_path.relative_to(VAULT) if scan_path.is_absolute() else scan_path)]
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            cwd=str(VAULT),
            creationflags=(0x08000000 if sys.platform == "win32" else 0),
        )
        return _json.loads(r.stdout) if r.stdout.strip() else {}
    except Exception:
        return {}


def apply_with_validation(apply_fn, scan_path: Path | None = None,
                          name: str = "<bulk-apply>", verbose: bool = True) -> dict:
    """
    bulk yaml 변환 도구 표준 wrapper.

    1. baseline 스냅샷 (apply 전 vault 의 기존 yaml issue)
    2. apply_fn() 실행 — 사용자 변환 로직 (return: 변경된 path 리스트 또는 None)
    3. validator 재실행 → 신규 issue 0건 확인
    4. 신규 issue 발견 시: stdout 보고 + dict 반환 (호출측에서 git restore 결정)

    의무 사용 대상: ,.memory.fb.bulk-regex-multiline-risk · ,.corskill.yaml.bulk-edit-safe.

    Returns:
        dict: {"new_issues": {path: errs}, "changed_files": [...]}.
              new_issues 비면 OK, 1건+면 호출측 abort 권장.
    """
    if verbose:
        print(f"[apply_with_validation:{name}] 1/3 baseline scan...")
    before = _baseline_issues(scan_path)

    if verbose:
        print(f"[apply_with_validation:{name}] 2/3 applying...")
    changed = apply_fn() or []

    if verbose:
        print(f"[apply_with_validation:{name}] 3/3 validating ({len(changed)} files changed)...")
    after = _baseline_issues(scan_path)

    new_issues = {}
    for path, errs in after.items():
        if path not in before:
            new_issues[path] = errs
        else:
            # 같은 파일에서 신규 에러 코드만 추출
            old_codes = {(c, l) for c, l, _ in before[path]}
            fresh = [e for e in errs if (e[0], e[1]) not in old_codes]
            if fresh:
                new_issues[path] = fresh

    if new_issues:
        print(f"\n[FAIL apply_with_validation:{name}] {len(new_issues)} files have NEW yaml issues:")
        for path, errs in list(new_issues.items())[:10]:
            print(f"   {path}")
            for code, line, snippet in errs[:3]:
                print(f"     L{line} [{code}] {snippet[:120]}")
        if len(new_issues) > 10:
            print(f"   ... and {len(new_issues) - 10} more files")
        print("\n[ACTION] git restore 권장 또는 repair 도구 작성 후 재시도.")
    elif verbose:
        print(f"[OK apply_with_validation:{name}] no new yaml issues.")

    return {"new_issues": new_issues, "changed_files": changed}


# ─── Vault Filename Parser & Vault Note Generator (SSOT) ─────────────────────

VALID_VAULT_INFO = {
    t for t in CANONICAL_TYPES if t not in SYSTEM_EXCLUSIVE_TYPES
}

VAULT_CATEGORY_MAP = {
    "n_sci": "111.natural-science",
    "n-sci": "111.natural-science",
    "f_sci": "112.formal-science",
    "f-sci": "112.formal-science",
    "a_sci": "113.applied-science",
    "a-sci": "113.applied-science",
    "s_sci": "114.social-science",
    "s-sci": "114.social-science",
    "arts": "121.arts",
    "thought": "122.thought",
    "history": "114.social-science",
    "occ": _fid_name("p1ofuioaii", fallback="150.Practice"),
}

VAULT_DISCIPLINE_ABBREV = {
    # 111.natural-science (5)
    "astro": "astronomy",
    "biol": "biology",
    "chem": "chemistry",
    "earth": "earth-science",
    "phys": "physics",
    # 112.formal-science (9)
    "cs": "computer-science",
    "dec": "decision-theory",
    "dsci": "data-science",
    "gt": "game-theory",
    "info": "information-theory",
    "logic": "logic",
    "math": "mathematics",
    "stat": "statistics",
    "syst": "systems-science",
    # 113.applied-science (13)
    "actuar": "actuarial-science",
    "agri": "agriculture",
    "arch": "architecture",
    "dent": "dentistry",
    "eng": "engineering",
    "envsci": "environmental-science",
    "foodsci": "food-science",
    "forens": "forensic-science",
    "hsci": "health-science",
    "lis": "library-and-information-science",
    "med": "medicine",
    "mil": "military-science",
    # 114.social-science (19)
    "anthro": "anthropology",
    "archaeo": "archaeology",
    "busadm": "business-administration",
    "bizadm": "business-administration",
    "biz-adm": "business-administration",
    "comm": "communication-studies",
    "crim": "criminology",
    "cultst": "cultural-studies",
    "demo": "demography",
    "devst": "development-studies",
    "econ": "economics",
    "edsci": "education-science",
    "geog": "human-geography",
    "hist": "history",
    "juris": "jurisprudence",
    "ling": "linguistics",
    "mgmt": "management",
    "polisci": "political-science",
    "pol": "political-science",
    "psych": "psychology",
    "soc": "sociology",
    "socwk": "social-work",
    # 121.arts & 122.thought
    "phil": "philosophy",
    "rel": "religious-studies",
    "myth": "mythology",
    "lit": "literature",
    "music": "music",
    "v_arts": "visual-arts",
    "perf": "performing-arts",
    "film": "film",
    "arch_d": "architecture-design",
    "game": "game",
    "ani": "anime-manga",
    "manga": "anime-manga",
    "webcast": "webcast",
    "fict": "fiction",
    "subc": "subculture",
    # 150.Practice
    "spec": "expertise",
    "expertise": "expertise",
    "work": "career",
    "career": "career",
    "hobby": "living",
    "living": "living",
    "friends": "peers",
    "peers": "peers",
    "stock": "stock",
    "cli": "cli",
    "fintech": "fintech",
    "mnem": "mnemonic",
    "kdata": "kdata-cert",
    "kdata_cert": "kdata-cert",
    "obsidian": "obsidian",
    # Sub-branches
    "qm": "quantum-mechanics",
    "ml": "machine-learning",
    "cardio": "cardiology",
    "metaphys": "metaphysics",
    "episte": "epistemology",
    "ethics": "ethics",
    "geopolitics": "geopolitics",
    "ai": "artificial-intelligence",
    "llm": "large-language-models",
}

# ==============================================================================
# SPME 4-Facet & Legacy `filmo/*` 100% Orthogonal Abolition Routing Tables
# ==============================================================================
_COLLISION_VER_SUFFIX_RE = re.compile(r"^(?P<base>[a-z0-9][a-z0-9-]{1,})-v\d+$", re.IGNORECASE)

PRACTICAL_GAME_TYPES: frozenset[str] = frozenset({
    "guide", "data", "walkthrough", "cheatsheet", "tier-list", "ranking", "checklist", "troubleshooting", "recipe",
})

OA_TOOL_TO_TYPE_MAP: dict[str, str] = {
    "domain": "theme",
    "location": "location",
    "faction": "faction",
    "character": "profile",
    "event": "event",
    "clue": "clue",
    "item": "item",
    "timeline": "timeline",
}

# Bucket A: Universal sub-discipline & media tags -> 3rd-level `,,,`
LEGACY_FILMO_IP_3RD_MAP: dict[str, tuple[str, str, str]] = {
    "ai": ("f-sci", "cs", "ai"),
    "llm": ("f-sci", "cs", "llm"),
    "quantum-mechanics": ("n-sci", "phys", "qm"),
}

# Bucket B: Places, countries, organizations, companies, platforms -> `~space` (`space/*`)
LEGACY_FILMO_SPACE_SET: frozenset[str] = frozenset({
    "china", "korea", "usa", "taiwan", "france", "canada", "japan", "uk", "eu", "germany",
    "anthropic", "openai", "deepseek", "nvidia", "amd", "google", "microsoft",
    "cursor", "notebooklm", "obsidian", "github", "youtube", "steam",
    "nasa", "ieee", "acm", "arxiv",
})

# Bucket C: Individual figures / concepts -> `;matter` (`matter/*`)
LEGACY_FILMO_MATTER_SET: frozenset[str] = frozenset({
    "model-collapse", "dario-amodei", "demis-hassabis", "henri-poincare",
})


def _strip_collision_version(tok: str) -> str:
    cleaned = tok.strip()
    m = _COLLISION_VER_SUFFIX_RE.match(cleaned)
    return m.group("base") if m else cleaned


def convert_legacy_filmo_tag(raw_tag: str, is_hobby_game: bool = False) -> tuple[list[str], str | None]:
    """Convert any legacy `filmo/*` YAML tag into orthogonal domain / `space/*` / `matter/*` tags (0 `filmo/*` leftovers)."""
    t = _clean_scalar_token(raw_tag).strip()
    if not t.lower().startswith("filmo/"):
        return ([t] if t else []), None
    payload = t[6:].strip().strip("/")
    if not payload:
        return [], None
    low = payload.lower()

    # Handle `filmo/OA/<tool>`
    if low == "oa" or low.startswith("oa/"):
        sub_tool = low[3:].strip("/") if low.startswith("oa/") else ""
        oa_type = OA_TOOL_TO_TYPE_MAP.get(sub_tool)
        return ["arts/fiction/oa"], oa_type

    if low in ("프랜차이즈", "filmo", "942-202.filmo", "virtual", "multi-cli"):
        if low == "virtual":
            return ["matter/virtual"], None
        if low == "multi-cli":
            return ["matter/multi-cli"], None
        return [], None

    if low in LEGACY_FILMO_IP_3RD_MAP:
        tcat, sub2, ip_slug = LEGACY_FILMO_IP_3RD_MAP[low]
        if sub2 == "game":
            pfx = "arts/game"
            return ([f"{pfx}/{ip_slug}"] if ip_slug else [pfx]), None
        if sub2 == "vocal":
            return ([f"hobby/vocal/{ip_slug}"] if ip_slug else ["hobby/vocal"]), None
        top_full = VAULT_CATEGORY_MAP.get(tcat, tcat).split(".")[-1]
        sub2_full = VAULT_DISCIPLINE_ABBREV.get(sub2, sub2)
        ip_full = VAULT_DISCIPLINE_ABBREV.get(ip_slug, ip_slug) if ip_slug else ""
        return ([f"{top_full}/{sub2_full}/{ip_full}"] if ip_full else [f"{top_full}/{sub2_full}"]), None

    slug_norm = re.sub(r"[^a-z0-9-]+", "-", low).strip("-")
    if not slug_norm:
        return [], None
    if slug_norm in UNIVERSITY_COURSE_SLUGS:
        return [f"university/{slug_norm}"], None
    if slug_norm in LEGACY_FILMO_SPACE_SET or slug_norm.endswith(("-corp", "-inc", "-agency", "-studio", "-org")):
        return [f"space/{slug_norm}"], None
    return [f"matter/{slug_norm}"], None


def format_pmest_v2_filename(
    top_cat: str,
    subfields: list[str] | None = None,
    targets: list[str] | None = None,
    spaces: list[str] | None = None,
    matters: list[str] | None = None,
    energies: list[str] | None = None,
    methods: list[str] | None = None,
    role_type: str = "note",
    *,
    times: list[str] | None = None,
    alias_slug: str | None = None,
    subfield: str | None = None,
    note_type: str | None = None,
) -> str:
    """
    Deterministically build a canonical PMEST v2 filename stem (without .md):
    `,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][={시간}][@{방법론_또는_정보성종류}][${별칭}].{역할type}`
    - `PMEST-KEBAB-AMP-DOLLAR-01`: `-` single-concept kebab-case (never split), `&` intersection (`∩`), `+` union (`∪`), `$` non-tag alias.
    (`={시간}` is an optional modular Time facet active only in temporal archetypes; 0 impact on evergreen PMEST v2.)
    """
    if subfield and not subfields:
        subfields = [subfield]
    if note_type and role_type == "note":
        role_type = note_type
    tcat = top_cat.strip().lstrip(",").lower().replace("-", "_")
    subs = [s.strip().lower() for s in (subfields or []) if s and s.strip()]
    cat_part = f",{tcat}"
    if len(subs) == 1:
        cat_part += f",,{subs[0]}"
    elif len(subs) >= 2:
        cat_part += f",,{subs[0]}-{'-'.join(subs[1:])}"

    tg_items: list[str] = []
    for raw_tg in (targets or []):
        for sub_t in str(raw_tg).split("+"):
            c_tg = canonicalize_entity_slug(sub_t)
            if c_tg:
                for p_tg in c_tg.split("+"):
                    if p_tg and p_tg not in tg_items:
                        tg_items.append(p_tg)
    tg_items = sorted(tg_items)

    sp_items: list[str] = []
    for raw_sp in (spaces or []):
        for sub_s in str(raw_sp).split("+"):
            c_sp = canonicalize_entity_slug(sub_s)
            if c_sp and c_sp not in sp_items:
                sp_items.append(c_sp)
    if len(sp_items) > 1:
        sp_items = sorted(sp_items)

    raw_matters_in = list(matters or [])
    has_inter_op = any(_clean_scalar_token(str(m)).strip() in ("∩", "∩∪") for m in raw_matters_in)
    has_union_op = any(_clean_scalar_token(str(m)).strip() in ("∪", "∩∪") for m in raw_matters_in)

    ma_items: list[str] = []
    for raw_ma in raw_matters_in:
        if is_matter_set_operator(str(raw_ma)):
            continue
        for sub_m in str(raw_ma).split("+"):
            if is_matter_set_operator(sub_m):
                continue
            amp_chunks: list[str] = []
            for amp_piece in sub_m.split("&"):
                c_piece = _strip_collision_version(amp_piece.strip().lower()).replace("_", "-")
                c_piece = re.sub(r"-{2,}", "-", c_piece).strip("-")
                if c_piece and c_piece not in amp_chunks:
                    amp_chunks.append(c_piece)
            c_ma = "&".join(amp_chunks)
            if c_ma and c_ma not in ma_items:
                ma_items.append(c_ma)

    en_items: list[str] = []
    for raw_en in (energies or []):
        for sub_e in str(raw_en).split("+"):
            amp_en_chunks: list[str] = []
            for amp_e in sub_e.split("&"):
                c_ep = _strip_collision_version(amp_e.strip().lower()).replace("_", "-")
                c_ep = re.sub(r"-{2,}", "-", c_ep).strip("-")
                if c_ep and c_ep not in amp_en_chunks:
                    amp_en_chunks.append(c_ep)
            c_en = "&".join(amp_en_chunks)
            if c_en and c_en not in en_items:
                en_items.append(c_en)

    tm_items: list[str] = []
    for raw_tm in (times or []):
        for sub_tm in str(raw_tm).split("+"):
            c_tm = sub_tm.strip().lstrip("=").lower().replace("_", "-")
            c_tm = re.sub(r"-{2,}", "-", c_tm).strip("-")
            if not c_tm:
                continue
            if ".." in c_tm or not re.match(r"^[0-9a-z][0-9a-z-]*$", c_tm):
                raise ValueError(f"Invalid '=T' time facet token '{sub_tm}' (must match [0-9a-z-]+ without '..')")
            if c_tm not in tm_items:
                tm_items.append(c_tm)

    mt_items: list[str] = []
    for raw_mt in (methods or []):
        for sub_mt in str(raw_mt).split("+"):
            c_mt = canonicalize_method_token(sub_mt)
            if c_mt and c_mt not in mt_items:
                mt_items.append(c_mt)

    if not tg_items and not ma_items and not en_items and not tm_items:
        raise ValueError("PMEST v2 filename requires at least one `{target}`, `;matter`, `!energy`, or `=time` token.")

    rtype_raw = role_type.strip().lower() if role_type else "note"
    if rtype_raw not in SYSTEM_EXCLUSIVE_TYPES and rtype_raw not in ("workpaper", "workpiece", "plan", "output", "recommend", "digest", "source", "reference", "template", "location", "faction", "character", "event", "clue", "item"):
        # If caller passed a method/info token as role_type, move it to `@method` and set role_type="note"
        maybe_m = canonicalize_method_token(rtype_raw)
        if maybe_m and maybe_m not in mt_items:
            mt_items.append(maybe_m)
        rtype = "note"
    else:
        rtype = canonicalize_type_token(rtype_raw) or "note"

    al_clean = ""
    if alias_slug:
        al_raw = str(alias_slug).strip().lstrip("$").lower()
        al_raw = re.sub(r"[^a-z0-9가-힣_-]+", "-", al_raw).replace("_", "-")
        al_clean = re.sub(r"-{2,}", "-", al_raw).strip("-")

    ma_joiner = "&" if (has_inter_op and not has_union_op) else "+"
    tg_part = "{" + "+".join(tg_items) + "}" if tg_items else ""
    sp_part = "~" + "+".join(sp_items) if sp_items else ""
    ma_part = ";" + ma_joiner.join(ma_items) if ma_items else ""
    en_part = "!" + "+".join(en_items) if en_items else ""
    tm_part = "=" + "+".join(tm_items) if tm_items else ""
    mt_part = "@" + "+".join(mt_items) if mt_items else ""
    al_part = f"${al_clean}" if al_clean else ""
    return f"{cat_part}{tg_part}{sp_part}{ma_part}{en_part}{tm_part}{mt_part}{al_part}.{rtype}"


def format_spme_filename(
    top_cat: str,
    subfields: list[str] | None = None,
    spaces: list[str] | None = None,
    personalities: list[str] | None = None,
    matters: list[str] | None = None,
    energies: list[str] | None = None,
    primary_type: str = "note",
    targets: list[str] | None = None,
    methods: list[str] | None = None,
) -> str:
    """Backward-compatible wrapper around `format_pmest_v2_filename`."""
    tg_list = list(targets or [])
    ma_list = list(matters or [])
    if not tg_list and ma_list:
        new_ma: list[str] = []
        for m in ma_list:
            if is_matter_set_operator(str(m)):
                new_ma.append(m)
            elif is_known_target_entity(m):
                tg_list.append(canonicalize_entity_slug(m))
            else:
                new_ma.append(m)
        if tg_list:
            non_ops = [x for x in new_ma if not is_matter_set_operator(str(x))]
            ma_list = new_ma if len(non_ops) >= 2 else non_ops
    for p in (personalities or []):
        p_clean = p.strip().lower().replace("_", "-")
        if p_clean and not _WEEK_EXACT_RE.match(p_clean) and p_clean not in ma_list:
            ins_idx = 1 if (ma_list and is_matter_set_operator(str(ma_list[0]))) else 0
            ma_list.insert(ins_idx, p_clean)
    return format_pmest_v2_filename(
        top_cat=top_cat,
        subfields=subfields,
        targets=tg_list,
        spaces=spaces,
        matters=ma_list,
        energies=energies,
        methods=methods,
        role_type=primary_type,
    )


def parse_vault_filename(stem: str) -> dict:
    """
    파일명(확장자 제외)을 파싱하여 PMEST v2 6-패싯(category, subfield, target, space, matter, energy, method) + type, tags 추출.
    - PMEST v2 정본: `,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][@{방법론_또는_정보성종류}].{역할type}`
    - 레거시 SPME(`;;;`) 및 구 `,category;,filmo;personality;;matter.{type}` 도 자동 직교 분해 지원.
    SSOT: 921-800.ruskill/,.ruskill.name.file.vault.symbol.md, ,.ruskill.yaml.vault.prop.tags.md
    """
    if stem.endswith(".md"):
        stem = stem[:-3]
    if not stem.startswith(","):
        raise ValueError(f"Vault note filename must start with comma (','): {stem}")
    if "." not in stem:
        raise ValueError(f"Vault note filename must end with '.<type>': {stem}")

    body_without_type, info_part = stem.rsplit(".", 1)
    if ";" in info_part or not body_without_type:
        raise ValueError(f"Vault note filename must end with '.<type>' after facet segments: {stem}")

    info_low = info_part.strip().lower()
    semi_runs = [len(m.group(0)) for m in re.finditer(r";+", body_without_type)]
    max_semi = max(semi_runs, default=0)
    is_legacy_multi_semi = max_semi >= 2 or ",,," in body_without_type or ";," in body_without_type

    targets: list[str] = []
    spaces: list[str] = []
    personalities: list[str] = []
    matters: list[str] = []
    energies: list[str] = []
    times: list[str] = []
    methods: list[str] = []
    alias_slug: str = ""
    legacy_filmos: list[str] = []

    has_modern_matter = False
    if not is_legacy_multi_semi:
        # ── PMEST v2 Native Single-Char Facet Mode (`{target}`, `~space`, `;matter`, `!energy`, `=time`, `@method`) ──
        if info_low in BANNED_AMBIGUOUS_TYPES or not is_valid_type_value(info_low):
            raise ValueError(
                f"Invalid or banned role type '{info_part}' (general notes must use '.note', "
                f"banned={sorted(BANNED_AMBIGUOUS_TYPES)}) in {stem}"
            )
        info = info_low

        m_dom = re.match(r"^,([a-z0-9_-]+)(?:,,([a-z0-9_+-]+))?(.*)$", body_without_type, re.IGNORECASE)
        if not m_dom:
            raise ValueError(f"Invalid PMEST v2 domain prefix in {stem}")
        top_cat = m_dom.group(1).strip().lower()
        sub_raw = (m_dom.group(2) or "").strip().lower()
        rest = m_dom.group(3) or ""

        subfields = [s for s in sub_raw.split("-") if s] if sub_raw else []

        # Extract leading `{target}` blocks
        while rest.startswith("{"):
            end_brace = rest.find("}")
            if end_brace < 0:
                raise ValueError(f"Unclosed '{{target}}' brace in {stem}")
            tg_block = rest[1:end_brace].strip()
            for t_part in tg_block.split("+"):
                t_clean = canonicalize_entity_slug(t_part)
                if t_clean:
                    for sub_t in t_clean.split("+"):
                        if sub_t and sub_t not in targets:
                            targets.append(sub_t)
            rest = rest[end_brace + 1:]

        if rest:
            if rest[0] not in "~;!=@$":
                raise ValueError(f"Unexpected characters '{rest}' after domain/target in PMEST v2 filename {stem}")
            facet_tokens = re.split(r"([~;!=@$])", rest)
            order_map = {"~": 1, ";": 2, "!": 3, "=": 4, "@": 5, "$": 6}
            last_ord = 0
            raw_pmest_matter_segs: list[str] = []
            for idx in range(1, len(facet_tokens), 2):
                sep = facet_tokens[idx]
                val_raw = facet_tokens[idx + 1].strip() if idx + 1 < len(facet_tokens) else ""
                if not val_raw:
                    raise ValueError(f"Empty facet value after '{sep}' in {stem}")
                cur_ord = order_map[sep]
                if cur_ord < last_ord:
                    raise ValueError(
                        f"PMEST v2 facet order violation ('{sep}' appeared after higher facet; must follow ~ -> ; -> ! -> = -> @ -> $) in {stem}"
                    )
                last_ord = cur_ord
                if sep == ";":
                    raw_pmest_matter_segs.append(val_raw)
                    continue
                if sep == "$":
                    if alias_slug:
                        raise ValueError(f"Duplicate '$alias' slot in PMEST v2 filename {stem}")
                    al_norm = re.sub(r"[^a-z0-9가-힣_-]+", "-", val_raw.strip().lower()).replace("_", "-")
                    al_norm = re.sub(r"-{2,}", "-", al_norm).strip("-")
                    if not al_norm:
                        raise ValueError(f"Empty '$alias' slug in PMEST v2 filename {stem}")
                    alias_slug = al_norm
                    continue
                for sub_v in val_raw.split("+"):
                    if sep == "=":
                        t_clean = sub_v.strip().lower().replace("_", "-")
                        t_clean = re.sub(r"-{2,}", "-", t_clean).strip("-")
                        if not t_clean or ".." in t_clean or not re.match(r"^[0-9a-z][0-9a-z-]*$", t_clean):
                            raise ValueError(
                                f"Invalid '=T' time facet token '{sub_v}' in {stem} (must match [0-9a-z-]+ without '..')"
                            )
                        if t_clean not in times:
                            times.append(t_clean)
                        continue
                    v_clean = _strip_collision_version(sub_v.strip().lower())
                    if not v_clean:
                        continue
                    if sep == "~":
                        c_sp = canonicalize_entity_slug(v_clean)
                        for sp_p in c_sp.split("+"):
                            if sp_p and sp_p not in spaces:
                                spaces.append(sp_p)
                    elif sep == "!":
                        for amp_e in v_clean.split("&"):
                            e_clean = re.sub(r"-{2,}", "-", amp_e.strip().replace("_", "-")).strip("-")
                            if e_clean and e_clean not in energies:
                                energies.append(e_clean)
                    elif sep == "@":
                        c_mt = canonicalize_method_token(v_clean)
                        if not c_mt:
                            raise ValueError(
                                f"Invalid or abolished '@{v_clean}' method/info token in {stem} (allowed={sorted(ALLOWED_METHODS)})"
                            )
                        if c_mt not in methods:
                            methods.append(c_mt)
            if raw_pmest_matter_segs:
                has_modern_matter = True
                matters.extend(
                    expand_pmest_v2_matter_raw(
                        raw_pmest_matter_segs,
                        subfields=subfields,
                        is_routine=(top_cat == "routine"),
                    )
                )
            elif times and not matters:
                fallback_m = ((subfields[0] if subfields else top_cat) or "record").replace("_", "-")
                matters.append(fallback_m if is_valid_matter_value(fallback_m) else "record")

        if not targets and not matters and not energies and not spaces and not times:
            raise ValueError(f"PMEST v2 filename must contain at least one '{{target}}', ';matter', '!energy', or '=time' facet: {stem}")
    else:
        # ── Legacy SPME (`;;;`) or Transitional (`;;`) Mode (Auto-migrates to PMEST v2 fields) ──
        if info_low in SYSTEM_EXCLUSIVE_TYPES or info_low in ("workpaper", "workpiece", "plan", "output", "recommend", "digest", "source", "reference", "template", "location", "faction", "character", "event", "clue", "item"):
            info = info_low
        else:
            m_from_suf = canonicalize_method_token(info_low)
            if m_from_suf and m_from_suf not in methods:
                methods.append(m_from_suf)
            info = "note"

        if max_semi >= 3:
            tokens_and_seps = re.split(r"(;+)", body_without_type)
            cat_seg = tokens_and_seps[0]
            for idx in range(1, len(tokens_and_seps), 2):
                sep = tokens_and_seps[idx]
                val_raw = tokens_and_seps[idx + 1].strip() if idx + 1 < len(tokens_and_seps) else ""
                lvl = len(sep)
                if not val_raw:
                    continue
                val_clean = _strip_collision_version(val_raw)
                if lvl == 1:
                    spaces.append(canonicalize_entity_slug(val_clean))
                elif lvl == 2:
                    personalities.append(val_clean)
                elif lvl == 3:
                    if is_known_target_entity(val_clean):
                        for p_tg in canonicalize_entity_slug(val_clean).split("+"):
                            if p_tg and p_tg not in targets:
                                targets.append(p_tg)
                    else:
                        matters.append(val_clean.replace("_", "-"))
                elif lvl == 4:
                    energies.append(val_clean.replace("_", "-"))
        else:
            prefix_part, after_matter = body_without_type.split(";;", 1) if ";;" in body_without_type else (body_without_type, "")
            raw_matters = [m.strip() for m in after_matter.split(";;") if m.strip()]
            for m in raw_matters:
                vc = _strip_collision_version(m)
                if is_known_target_entity(vc):
                    for p_tg in canonicalize_entity_slug(vc).split("+"):
                        if p_tg and p_tg not in targets:
                            targets.append(p_tg)
                else:
                    matters.append(vc.replace("_", "-"))
            segments = prefix_part.split(";")
            cat_seg = segments[0]
            for seg in segments[1:]:
                if not seg:
                    continue
                if seg.startswith(","):
                    f_tok = seg[1:].strip()
                    if f_tok:
                        legacy_filmos.append(f_tok)
                else:
                    personalities.append(_strip_collision_version(seg.strip()))

        cat_body = cat_seg[1:]
        cat_tokens: list[str] = []
        if ",,," in cat_body:
            l1, rest_c = cat_body.split(",,,", 1)
            if ",," in l1:
                l1_top, l2 = l1.split(",,", 1)
                cat_tokens = [l1_top, l2]
            else:
                cat_tokens = [l1]
            # 3rd-level `,,,` IP or sub-discipline
            rest_low = rest_c.strip().lower()
            if rest_low in ("qm", "ml", "ai", "llm", "cardio", "metaphys", "episte", "ethics", "geopolitics"):
                cat_tokens.append(rest_low)
            elif rest_low:
                c_ip = canonicalize_entity_slug(rest_low)
                if c_ip and c_ip not in targets:
                    targets.append(c_ip)
        elif ",," in cat_body:
            cat_tokens = cat_body.split(",,")
        else:
            cat_tokens = [cat_body]

        top_cat = cat_tokens[0].strip().lower()
        subfields = [t.strip().lower() for t in cat_tokens[1:] if t.strip()]

    if top_cat in ("skill", "occupation"):
        raise ValueError(
            f"Legacy prefix ',{top_cat}' is prohibited in vault notes ({stem}). "
            "Use ',occ,,spec', ',occ,,work', ',occ,,hobby', or ',occ,,friends'."
        )

    # Route any legacy `;,filmo` tokens
    uni_course_from_legacy = ""
    for lf in legacy_filmos:
        lf_low = lf.lower()
        if top_cat == "university":
            if lf_low != "university" and not uni_course_from_legacy:
                uni_course_from_legacy = lf_low
            continue
        if lf_low in ("vocal", "fashion", "game"):
            if lf_low not in subfields:
                subfields.insert(0, lf_low)
            continue
        if is_known_target_entity(lf_low) or lf_low in LEGACY_FILMO_IP_3RD_MAP:
            c_tg = canonicalize_entity_slug(lf_low)
            for p_tg in c_tg.split("+"):
                if p_tg and p_tg not in targets:
                    targets.append(p_tg)
        elif is_known_space_entity(lf_low) or lf_low in LEGACY_FILMO_SPACE_SET or lf_low.endswith(("-corp", "-inc", "-agency", "-studio", "-org")):
            c_sp = canonicalize_entity_slug(lf_low)
            if c_sp not in spaces:
                spaces.append(c_sp)
        else:
            lf_clean = lf_low.replace("_", "-")
            if lf_clean not in matters:
                matters.insert(0, lf_clean)

    canonical_cat: str | None = VAULT_CATEGORY_MAP.get(top_cat, VAULT_CATEGORY_MAP.get(top_cat.replace("_", "-"), top_cat))

    tags: list[str] = []
    domain_personalities: list[str] = []
    matter_joined = "-".join(m for m in matters if not is_matter_set_operator(m))
    if top_cat == "university":
        canonical_cat = None
        course_slug = uni_course_from_legacy or "general"
        if course_slug == "general" and subfields:
            course_slug = "-".join(subfields) if "-".join(subfields) in UNIVERSITY_COURSE_SLUGS else subfields[0]
        if course_slug == "general" and spaces:
            for sp in spaces:
                sp_hyph = sp.replace("_", "-")
                if sp in UNIVERSITY_COURSE_SLUGS or sp_hyph in UNIVERSITY_COURSE_SLUGS:
                    course_slug = sp_hyph if sp_hyph in UNIVERSITY_COURSE_SLUGS else sp
                    break
        if course_slug == "general" and personalities:
            cand_c = personalities[0].split("-")[0]
            if cand_c in UNIVERSITY_COURSE_SLUGS:
                course_slug = cand_c
            else:
                course_slug = personalities[0]
        course_slug = course_slug.replace("_", "-")
        spaces = [sp for sp in spaces if sp.replace("_", "-") != course_slug and sp != "university"]
        tags.append(f"university/{course_slug}")
        domain_personalities = ["university", course_slug] if (course_slug != "general" or subfields) else ["university"]
    elif (
        any(sf in ("vocal", "fashion") for sf in subfields)
        or top_cat in ("vocal", "fashion")
        or ((not subfields or subfields == ["hobby"]) and matter_joined and any(m in ("fashion", "vocal") for m in re.split(r"[-._]", matter_joined)))
    ):
        disc = "vocal" if ("vocal" in subfields or top_cat == "vocal" or "vocal" in matter_joined) else "fashion"
        canonical_cat = "153.living"
        extra_subs = [VAULT_DISCIPLINE_ABBREV.get(sf, sf) for sf in subfields if sf not in ("vocal", "fashion", "hobby", "living")]
        if extra_subs:
            tags.append(f"hobby/{disc}/{'/'.join(extra_subs)}")
        else:
            tags.append(f"hobby/{disc}")
        domain_personalities = ["hobby", disc, *extra_subs]
    elif "game" in subfields or top_cat == "game":
        canonical_cat = "121.arts"
        base_game_tag = "arts/game"
        tags.append(base_game_tag)
        domain_personalities = ["arts", "game"]
    elif top_cat in ("occ", "occupation", "practice") or (canonical_cat or "").lower() in (_fid_name("p1ofuioaii", fallback="150.Practice").lower(), "150.practice", "150.occupation", "150.modus"):
        if any(sf in ("hobby", "living") for sf in subfields):
            canonical_cat = "153.living"
        elif any(sf in ("work", "career", "office", "workflow") for sf in subfields):
            canonical_cat = "152.career"
        elif any(sf in ("friends", "peers", "folks") for sf in subfields):
            canonical_cat = "154.peers"
        else:
            canonical_cat = "151.expertise"
        top_clean = canonical_cat.split(".")[-1]
        full_subs = [VAULT_DISCIPLINE_ABBREV.get(sf, sf) for sf in subfields if VAULT_DISCIPLINE_ABBREV.get(sf, sf) != top_clean]
        if full_subs:
            tags.append(f"{top_clean}/{'/'.join(full_subs)}")
        elif top_clean:
            tags.append(top_clean)
        domain_personalities = ([top_clean] if top_clean else []) + full_subs
    else:
        top_clean = canonical_cat.split(".")[-1] if (canonical_cat and "." in canonical_cat) else (canonical_cat or top_cat)
        full_subs = [
            VAULT_DISCIPLINE_ABBREV.get(sf, sf).lower() if sf.upper() == "OA" else VAULT_DISCIPLINE_ABBREV.get(sf, sf)
            for sf in subfields
        ]
        if full_subs:
            tags.append(f"{top_clean}/{'/'.join(full_subs)}")
        elif top_clean:
            tags.append(top_clean)
        domain_personalities = ([top_clean] if top_clean else []) + [s for s in full_subs if s != top_clean]

    domain_personalities = [p for p in _dedupe(domain_personalities) if is_valid_personality_value(p)]

    # Emit orthogonal PMEST v2 hierarchical tags: `target/*`, `space/*`, `matter/*`, `energy/*`, `method/*`
    for tg in targets:
        tg_low = tg.lower()
        if is_valid_target_value(tg_low):
            tags.append(f"target/{tg_low}")
    for sp in spaces:
        sp_low = sp.lower()
        if is_valid_space_value(sp_low):
            tags.append(f"space/{sp_low}")
    is_routine_fn = (top_cat == "routine")
    for ma in matters:
        if has_modern_matter:
            if not is_matter_set_operator(ma) and is_valid_matter_value(ma):
                tags.append(f"matter/{ma}")
        else:
            tags.extend(expand_atomic_facet_tags("matter", ma, is_routine=is_routine_fn))
    for en in energies:
        tags.extend(expand_atomic_facet_tags("energy", en, is_routine=is_routine_fn))
    for mt in methods:
        mt_low = mt.lower()
        if is_valid_method_value(mt_low):
            tags.append(f"method/{mt_low}")
    tags = _dedupe(tags)

    cat_link = None
    if canonical_cat:
        cat_link = canonical_cat if canonical_cat.startswith("[[") else f"[[{canonical_cat}]]"

    is_pmest_v2 = not is_legacy_multi_semi
    out_personality = domain_personalities if is_pmest_v2 else (personalities or domain_personalities)
    inferred_calender = ""
    for tm in times:
        m_cal = re.match(r"^((?:19|20)\d{2}-\d{2}-\d{2})(?:$|t\d+|-v\d+$)", tm)
        if m_cal:
            inferred_calender = m_cal.group(1)
            break

    return {
        "title": stem,
        "type": [info],
        "form": [info],
        "info": [info],
        "category": [] if is_pmest_v2 else ([cat_link] if cat_link else []),
        "cat_folder": canonical_cat or "",
        "domain_personalities": domain_personalities,
        "target": targets,
        "space": spaces,
        "personality": out_personality,
        "matter": matters,
        "energy": energies,
        "time_facet": times,
        "inferred_calender": inferred_calender,
        "method": methods,
        "alias_slug": alias_slug,
        "filmo": [],
        "is_pmest_v2": is_pmest_v2,
        "is_spme": True,
        "subfields": subfields,
        "top_cat": top_cat,
        "tags": tags,
    }



ATOMIC_TAG_COMPOUND_ALLOWLIST: frozenset[str] = frozenset({
    "k-pop",
    "j-pop",
    "wi-fi",
    "utf-8",
    "sha-256",
    "llm-wiki",
    "bm25-f",
})


def split_atomic_facet_slug(slug: str) -> list[str]:
    """Split PMEST v2 `;matter` or `!energy` slug into concept tokens (`PMEST-KEBAB-AMP-DOLLAR-01`: split ONLY on `+` and `&`; keep kebab `-` single concepts intact)."""
    s = _clean_scalar_token(slug).strip().lower()
    if not s:
        return []
    out: list[str] = []
    for part in re.split(r"[+&]", s):
        sub = re.sub(r"-{2,}", "-", part.strip().replace("_", "-")).strip("-")
        if sub and sub not in out:
            out.append(sub)
    return out


def expand_pmest_v2_matter_raw(
    raw_segments: list[str],
    *,
    subfields: list[str] | None = None,
    is_routine: bool = False,
) -> list[str]:
    """Expand PMEST v2 `;matter` segment(s) into YAML `matter:` values (`['dyson-swarm']`, `['∩', ...]`, `['∪', ...]`).
    `PMEST-KEBAB-AMP-DOLLAR-01`: `-` joins words within ONE single concept (NEVER split into `∩`); ONLY `&` triggers `∩` and ONLY `+` triggers `∪`.
    """
    combined = "+".join(s.strip() for s in raw_segments if s and s.strip())
    if not combined:
        return []
    if is_routine:
        rt_out: list[str] = []
        for sub_v in combined.split("+"):
            vc = _strip_collision_version(sub_v.strip().lower()).replace(".", "-").replace("_", "-")
            vc = re.sub(r"-{2,}", "-", vc).strip("-")
            if vc and vc not in rt_out:
                rt_out.append(vc)
        return rt_out

    plus_groups: list[list[str]] = []
    used_intersection = False
    for sub_v in combined.split("+"):
        amp_atoms: list[str] = []
        for amp_raw in sub_v.split("&"):
            v_clean = _strip_collision_version(amp_raw.strip().lower())
            if not v_clean:
                continue
            m_clean = re.sub(
                r"[._-]+(?:19|20)\d{2}(?:[._-]?\d{2})?(?:[._-]?\d{2})?(?:t\d{2,6})?$",
                "",
                v_clean,
            ).strip("._-")
            m_clean = re.sub(r"[._-]+w\d{1,2}(?:[._-]\d+)?$", "", m_clean).strip("._-")
            m_clean = re.sub(r"^w\d{1,2}(?:[._-]w?\d{1,2})?[._-]+", "", m_clean).strip("._-")
            m_clean = m_clean.replace(".", "-").replace("_", "-")
            m_clean = re.sub(r"-{2,}", "-", m_clean).strip("-")
            if m_clean.startswith("webchat-"):
                m_clean = "chat-" + m_clean[8:]
            if m_clean and not is_matter_set_operator(m_clean) and is_valid_matter_value(m_clean):
                if m_clean not in amp_atoms:
                    amp_atoms.append(m_clean)
        if amp_atoms:
            plus_groups.append(amp_atoms)
            if len(amp_atoms) >= 2:
                used_intersection = True

    all_atoms: list[str] = []
    for grp in plus_groups:
        for atom in grp:
            if atom not in all_atoms:
                all_atoms.append(atom)

    if not all_atoms:
        fallback = ((subfields[0] if subfields else "record") or "record").replace("_", "-")
        return [fallback] if is_valid_matter_value(fallback) else ["record"]

    if len(all_atoms) == 1:
        return all_atoms

    used_union = len(plus_groups) >= 2
    if used_intersection and used_union:
        op = "∩∪"
    elif used_union:
        op = "∪"
    else:
        op = "∩"
    return [op, *all_atoms]


def expand_atomic_facet_tags(axis: str, slug: str, *, is_routine: bool = False) -> list[str]:
    """Expand `matter/<slug>` or `energy/<slug>` into atomic single-noun YAML tags (preserving routine IDs)."""
    clean_s = _clean_scalar_token(slug).strip()
    if not clean_s or is_matter_set_operator(clean_s):
        return []
    if is_routine:
        low_r = clean_s.lower()
        return [f"{axis}/{low_r}"]
    validator = is_valid_matter_value if axis == "matter" else is_valid_energy_value
    tags_out: list[str] = []
    for part in split_atomic_facet_slug(clean_s):
        if is_matter_set_operator(part):
            continue
        if validator(part):
            cand = f"{axis}/{part}"
            if cand not in tags_out:
                tags_out.append(cand)
    return tags_out

SUBFIELD_SUBDIR_MAP = {
    # 111.Natural-science (5)
    "astro": _fid_rel("hflcdbpxxs", fallback="100.Atlas/110.Science/111.Natural-science/111-001.astro"),
    "biol": _fid_rel("111-001bio", fallback="100.Atlas/110.Science/111.Natural-science/111-002.biol"),
    "chem": _fid_rel("vwrxiaqxp2", fallback="100.Atlas/110.Science/111.Natural-science/111-003.chem"),
    "earth": _fid_rel("4vly7uoucn", fallback="100.Atlas/110.Science/111.Natural-science/111-004.earth"),
    "phys": _fid_rel("111-002phy", fallback="100.Atlas/110.Science/111.Natural-science/111-005.phys"),
    # 112.Formal-science (9)
    "cs": _fid_rel("112-001cs", fallback="100.Atlas/110.Science/112.Formal-science/112-001.cs"),
    "dec": _fid_rel("rl9tkvikwg", fallback="100.Atlas/110.Science/112.Formal-science/112-002.dec"),
    "decis": _fid_rel("rl9tkvikwg", fallback="100.Atlas/110.Science/112.Formal-science/112-002.dec"),
    "dsci": _fid_rel("xstei0fhra", fallback="100.Atlas/110.Science/112.Formal-science/112-003.dsci"),
    "data": _fid_rel("xstei0fhra", fallback="100.Atlas/110.Science/112.Formal-science/112-003.dsci"),
    "gt": _fid_rel("oreimdfol4", fallback="100.Atlas/110.Science/112.Formal-science/112-004.gt"),
    "info": _fid_rel("sh2vdy9vdl", fallback="100.Atlas/110.Science/112.Formal-science/112-005.info"),
    "logic": _fid_rel("jedzlopgyd", fallback="100.Atlas/110.Science/112.Formal-science/112-006.logic"),
    "log": _fid_rel("jedzlopgyd", fallback="100.Atlas/110.Science/112.Formal-science/112-006.logic"),
    "math": _fid_rel("112-002mat", fallback="100.Atlas/110.Science/112.Formal-science/112-007.math"),
    "stat": _fid_rel("112-003sta", fallback="100.Atlas/110.Science/112.Formal-science/112-008.stat"),
    "syst": _fid_rel("fu8d1juwbg", fallback="100.Atlas/110.Science/112.Formal-science/112-009.syst"),
    # 113.Applied-science (13)
    "actuar": _fid_rel("lkfxqbikt3", fallback="100.Atlas/110.Science/113.Applied-science/113-001.actuar"),
    "agri": _fid_rel("ato4trif0m", fallback="100.Atlas/110.Science/113.Applied-science/113-002.agri"),
    "agr": _fid_rel("ato4trif0m", fallback="100.Atlas/110.Science/113.Applied-science/113-002.agri"),
    "arch": _fid_rel("113-001arc", fallback="100.Atlas/110.Science/113.Applied-science/113-003.arch"),
    "dent": _fid_rel("t3fdiukuuz", fallback="100.Atlas/110.Science/113.Applied-science/113-004.dent"),
    "eng": _fid_rel("113-002eng", fallback="100.Atlas/110.Science/113.Applied-science/113-005.eng"),
    "envsci": _fid_rel("bkecbpyotr", fallback="100.Atlas/110.Science/113.Applied-science/113-006.envsci"),
    "ergon": _fid_rel("nwqjvvfenc", fallback="100.Atlas/110.Science/113.Applied-science/113-007.ergon"),
    "foodsci": _fid_rel("s4wzvlzz9w", fallback="100.Atlas/110.Science/113.Applied-science/113-008.foodsci"),
    "forens": _fid_rel("cxxgqefep5", fallback="100.Atlas/110.Science/113.Applied-science/113-009.forens"),
    "foren": _fid_rel("cxxgqefep5", fallback="100.Atlas/110.Science/113.Applied-science/113-009.forens"),
    "hsci": _fid_rel("6prn08t2go", fallback="100.Atlas/110.Science/113.Applied-science/113-010.hsci"),
    "hlth": _fid_rel("6prn08t2go", fallback="100.Atlas/110.Science/113.Applied-science/113-010.hsci"),
    "lis": _fid_rel("lyx6gua6gy", fallback="100.Atlas/110.Science/113.Applied-science/113-011.lis"),
    "med": _fid_rel("3bbumd9aik", fallback="100.Atlas/110.Science/113.Applied-science/113-012.med"),
    "mil": _fid_rel("msinuf7ixk", fallback="100.Atlas/110.Science/113.Applied-science/113-013.mil"),
    # 114.Social-science (19)
    "anthro": _fid_rel("3o8mb2rcv5", fallback="100.Atlas/110.Science/114.Social-science/114-001.anthro"),
    "archaeo": _fid_rel("mxayfzx10g", fallback="100.Atlas/110.Science/114.Social-science/114-002.archaeo"),
    "busadm": _fid_rel("114-001bus", fallback="100.Atlas/110.Science/114.Social-science/114-003.busadm"),
    "bus": _fid_rel("114-001bus", fallback="100.Atlas/110.Science/114.Social-science/114-003.busadm"),
    "bizadm": _fid_rel("114-001bus", fallback="100.Atlas/110.Science/114.Social-science/114-003.busadm"),
    "biz-adm": _fid_rel("114-001bus", fallback="100.Atlas/110.Science/114.Social-science/114-003.busadm"),
    "comm": _fid_rel("futaoniq4j", fallback="100.Atlas/110.Science/114.Social-science/114-004.comm"),
    "crim": _fid_rel("arntfhwckh", fallback="100.Atlas/110.Science/114.Social-science/114-005.crim"),
    "cultst": _fid_rel("1ljunfwzfa", fallback="100.Atlas/110.Science/114.Social-science/114-006.cultst"),
    "demo": _fid_rel("boay0k8ioq", fallback="100.Atlas/110.Science/114.Social-science/114-007.demo"),
    "devst": _fid_rel("4usyzrlxzq", fallback="100.Atlas/110.Science/114.Social-science/114-008.devst"),
    "econ": _fid_rel("114-002eco", fallback="100.Atlas/110.Science/114.Social-science/114-009.econ"),
    "edsci": _fid_rel("lbmpudetke", fallback="100.Atlas/110.Science/114.Social-science/114-010.edsci"),
    "educ": _fid_rel("lbmpudetke", fallback="100.Atlas/110.Science/114.Social-science/114-010.edsci"),
    "geog": _fid_rel("tn1ijbeg37", fallback="100.Atlas/110.Science/114.Social-science/114-011.geog"),
    "hist": _fid_rel("mc529bs2sx", fallback="100.Atlas/110.Science/114.Social-science/114-012.hist"),
    "juris": _fid_rel("114-003jur", fallback="100.Atlas/110.Science/114.Social-science/114-013.juris"),
    "law": _fid_rel("114-003jur", fallback="100.Atlas/110.Science/114.Social-science/114-013.juris"),
    "ling": _fid_rel("wusfsznr5g", fallback="100.Atlas/110.Science/114.Social-science/114-014.ling"),
    "mgmt": _fid_rel("114-004mgm", fallback="100.Atlas/110.Science/114.Social-science/114-015.mgmt"),
    "polisci": _fid_rel("114-005pol", fallback="100.Atlas/110.Science/114.Social-science/114-016.polisci"),
    "pol": _fid_rel("114-005pol", fallback="100.Atlas/110.Science/114.Social-science/114-016.polisci"),
    "psych": _fid_rel("114-006psy", fallback="100.Atlas/110.Science/114.Social-science/114-017.psych"),
    "soc": _fid_rel("114-007soc", fallback="100.Atlas/110.Science/114.Social-science/114-018.soc"),
    "socwk": _fid_rel("bseigrvdmw", fallback="100.Atlas/110.Science/114.Social-science/114-019.socwk"),
    # 151.Expertise
    "stock": _fid_rel("3j8i3c9p", fallback="100.Atlas/150.Practice/151.Expertise/151-001.stock"),
    "cli": _fid_rel("clispec151", fallback="100.Atlas/150.Practice/151.Expertise/151-002.cli"),
    "fintech": _fid_rel("fntch1513", fallback="100.Atlas/150.Practice/151.Expertise/151-003.fintech"),
    "mnemonic": _fid_rel("mnem151004", fallback="100.Atlas/150.Practice/151.Expertise/151-004.mnemonic"),
    "mnem": _fid_rel("mnem151004", fallback="100.Atlas/150.Practice/151.Expertise/151-004.mnemonic"),
    "kdata-cert": _fid_rel("k5foldnote", fallback="100.Atlas/150.Practice/151.Expertise/151-005.kdata-cert"),
    "kdata_cert": _fid_rel("k5foldnote", fallback="100.Atlas/150.Practice/151.Expertise/151-005.kdata-cert"),
    "kdata": _fid_rel("k5foldnote", fallback="100.Atlas/150.Practice/151.Expertise/151-005.kdata-cert"),
    "obsidian": _fid_rel("issytbq5wr", fallback="100.Atlas/150.Practice/151.Expertise/151-003.obsidian"),
    # 310.Focus & 320.Lounge
    "fict": _fid_rel("6lxskssgdj", fallback="300.Field/310.Focus/312.Writing"),
    "fiction": _fid_rel("6lxskssgdj", fallback="300.Field/310.Focus/312.Writing"),
    "media": _fid_rel("yy5tajilib", fallback="300.Field/320.Lounge/321.Media"),
    "game": _fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/323.Hobbies"),
    "hobby": _fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/323.Hobbies"),
    "practice": _fid_rel("vocal325fn", fallback="300.Field/320.Lounge/324.Practice"),
}

GAME_FILMO_SUBDIR_MAP: dict[str, str] = {}


# [[940.llm-wiki]] - LLM 위키
RAW_VAULT_ROOT = VAULT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw")
_RAW_GUARDED_DOMAINS = (
    _fid_rel("7axvmt6wzn", fallback="000.Inbox"),
    _fid_rel("dttqnjmvhe", fallback="100.Atlas"),
    _fid_rel("mtaxz5crmo", fallback="200.Docket"),
    _fid_rel("sybellfmak", fallback="300.Field"),
    _fid_rel("ibfhlxj8se", fallback="400.Archive"),
)
_RAW_GUARDED_DOMAINS_LOW = frozenset(
    {*(d.lower() for d in _RAW_GUARDED_DOMAINS), "000.inbox", "100.atlas", "100.vault", "200.docket", "200.plan", "300.field", "300.areas", "400.archive", "400.resource"}
)
_RAW_EXEMPT_PREFIXES = (
    _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts"),
    "200.Docket/220.Work/221.Mats",
    "200.Docket/220.Work/223.Deliverables",
    "200.plan/220.tasks/221.workpaper",
    _fid_rel("kwy2cto442", fallback="400.Archive/410.Library/411.Crawls"),
    "400.Archive/410.Library/411.Crawls",
    "400.Archive/480.Publish/482.Github",
    "400.Archive/480.Publish/github",
)


def coerce_to_raw_vault_path(target_path: Path | str) -> Path:
    """
    기존 폴더(100.Atlas, 200.Docket, 300.Field, 400.Archive, 400.Archive/480.Publish)에 일반 .md 노트를 생성하려 할 때
    폴더노트(<folder>.md), ,.map.*, ,.base.*, ,.ui.*, AGENTS.md가 아니면
    무조건 900.maintenance/940.llm-wiki/941.raw/<상대경로>로 강제 라우팅한다.
    단, 400.Archive(480.Publish 포함)의 비-마크다운 원본 자료물(PDF, PPTX, M4A, PNG 등)은
    절대 941.raw에 넣지 않고 항상 표면(400.Archive / 400.Archive/480.Publish)으로 고정한다.
    """
    p = Path(target_path)
    if not p.is_absolute():
        p = VAULT / p
    try:
        rel = p.resolve().relative_to(VAULT.resolve()).as_posix()
    except ValueError:
        return p
    # [[940.llm-wiki]] - LLM 위키
    _raw_pfx = _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/"
    if rel.lower().startswith(_raw_pfx.lower()):
        # [[940.llm-wiki]] - LLM 위키
        raw_sub = rel[len(_raw_pfx):]
        raw_sub_low = raw_sub.lower()
        for ex in _RAW_EXEMPT_PREFIXES:
            ex_l = ex.lower()
            if raw_sub_low == ex_l or raw_sub_low.startswith(ex_l + "/"):
                return VAULT / raw_sub
        raw_top = raw_sub.split("/", 1)[0].lower()
        if raw_top in {_fid_rel("ibfhlxj8se", fallback="400.Archive").lower(), "400.archive", "400.resource"} and p.suffix and p.suffix.lower() != ".md":
            return VAULT / raw_sub
        return p
    rel_low = rel.lower()
    for ex in _RAW_EXEMPT_PREFIXES:
        ex_l = ex.lower()
        if rel_low == ex_l or rel_low.startswith(ex_l + "/"):
            return p
    top = rel.split("/", 1)[0].lower()
    if top not in _RAW_GUARDED_DOMAINS_LOW:
        return p

    # Directory path
    if p.is_dir() or (not p.suffix and not p.name.startswith(".")):
        return RAW_VAULT_ROOT / rel

    fn = p.name
    if fn in (".gitkeep", "desktop.ini", ".stignore", "VAULT.md", "space.md", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md", "README.md", "SKILL.md"):
        return p
    if fn == f"{p.parent.name}.md":
        return p
    if fn.startswith((",.map.", ",.base.", ",.ui.", ",.dashboard.")) or p.suffix.lower() == ".base":
        return p
    if p.suffix and p.suffix.lower() != ".md":
        return p
    return RAW_VAULT_ROOT / rel


def _trigger_raw_guard_refresh(written_path: Path) -> None:
    """941.raw 또는 222.Drafts 표면에 노트가 생성·갱신되면 해당 폴더의 ,.map.* 및 ,.base.*를 즉시 코드로 갱신."""
    logical_dir = ""
    try:
        rel = written_path.resolve().relative_to(RAW_VAULT_ROOT.resolve()).as_posix()
        logical_dir = str(Path(rel).parent).replace("\\", "/")
    except ValueError:
        try:
            surf_rel = written_path.resolve().relative_to(VAULT.resolve()).as_posix()
            for ex in _RAW_EXEMPT_PREFIXES:
                if surf_rel == ex or surf_rel.startswith(ex + "/"):
                    logical_dir = str(Path(surf_rel).parent).replace("\\", "/")
                    break
        except ValueError:
            return
    if not logical_dir or logical_dir == ".":
        return
    guard_py = _CC_DIR / ",.code-harness.raw-guard.py"
    if not guard_py.is_file():
        return
    try:
        if "_hrn_raw_guard" in sys.modules:
            rg_mod = sys.modules["_hrn_raw_guard"]
        else:
            spec_rg = spec_from_file_location("_hrn_raw_guard", guard_py)
            if spec_rg and spec_rg.loader:
                rg_mod = module_from_spec(spec_rg)
                sys.modules[spec_rg.name] = rg_mod
                spec_rg.loader.exec_module(rg_mod)
            else:
                rg_mod = None
        if rg_mod is not None:
            rg_mod.refresh_folder_and_ancestors(logical_dir)
    except Exception:
        pass


_UNI_ACTIVE_COURSES_SET: frozenset[str] = frozenset()
_UNI_COURSE_ALIAS_MAP: dict[str, str] = {}
_UNI_WORKPAPER_NOTE_RE = re.compile(
    r"(?:term[-_]project|hw\d|homework|과제|기말과제|기말프로젝트|"
    r"final[-_](?:exam|project|cheatsheet)|quiz|exam|test[-_]prep|study|prep|theory[-_]concepts|"
    r"cheatsheet|시험|총정리|요약집|기출|예상문제|workpaper)",
    re.I,
)


def _resolve_university_note_target_dir(parsed: dict) -> Path:
    """Route active project workpaper notes to `222.Drafts/<slug>`, and general notes to `941.raw/300.Field/310.Focus/311.Projects`."""
    stem = str(parsed.get("title") or "")
    dom_pers = [str(x).lower() for x in (parsed.get("domain_personalities") or parsed.get("personality") or [])]
    course_slug = ""
    for tok in dom_pers:
        norm_tok = _UNI_COURSE_ALIAS_MAP.get(tok, tok)
        if norm_tok in _UNI_ACTIVE_COURSES_SET:
            course_slug = norm_tok
            break
    if not course_slug:
        stem_low = stem.lower()
        for cand in _UNI_ACTIVE_COURSES_SET:
            if cand in stem_low or cand.replace("-", "_") in stem_low:
                course_slug = cand
                break

    if course_slug and _UNI_WORKPAPER_NOTE_RE.search(stem):
        return VAULT / _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts") / course_slug

    return RAW_VAULT_ROOT / _fid_rel("1zv6ku6sdm", fallback="300.Field/310.Focus/311.Projects")


def resolve_vault_target_dir(parsed: dict) -> Path:
    """Resolve the canonical Vault directory (`222.Drafts/<slug>` for active workpapers, else `941.raw/*`) from parsed filename tokens."""
    top_cat = str(parsed.get("top_cat") or "").lower()
    dom_pers = [str(x).lower() for x in (parsed.get("domain_personalities") or parsed.get("personality") or [])]
    if top_cat == "university" or "university" in dom_pers:
        return _resolve_university_note_target_dir(parsed)

    cat_folder = str(parsed.get("cat_folder") or (parsed["category"][0] if parsed.get("category") else "")).strip("[]")
    if not cat_folder:
        return RAW_VAULT_ROOT / _fid_rel("1zv6ku6sdm", fallback="300.Field/310.Focus/311.Projects")

    subfields = parsed.get("subfields") or []
    targets = parsed.get("target") or []
    spaces = parsed.get("space") or []
    filmos = parsed.get("filmo") or []
    top_cat = parsed.get("top_cat") or ""

    # Check game IP / platform subfolder first if game domain (`,,,nte` in subfields or `{nte}` in target or `~steam` in space)
    if "game" in subfields or top_cat == "game" or "game" in filmos:
        for cand_g in list(targets) + list(subfields) + list(spaces) + list(filmos):
            for part_g in cand_g.lower().replace("+", " ").split():
                if part_g in GAME_FILMO_SUBDIR_MAP:
                    return RAW_VAULT_ROOT / GAME_FILMO_SUBDIR_MAP[part_g]
                if part_g.replace("_", "-") in GAME_FILMO_SUBDIR_MAP:
                    return RAW_VAULT_ROOT / GAME_FILMO_SUBDIR_MAP[part_g.replace("_", "-")]
        return RAW_VAULT_ROOT / _fid_rel("04wq12dbkv", fallback="300.Field/320.Lounge/321.Media")

    # Check subfield / top_cat / target / space / filmo against SUBFIELD_SUBDIR_MAP
    for token in list(subfields) + ([top_cat] if top_cat else []) + list(targets) + list(spaces) + list(filmos):
        for cand_tok in (token, token.replace("_", "-"), token.replace("-", "_")):
            if cand_tok in SUBFIELD_SUBDIR_MAP:
                return RAW_VAULT_ROOT / SUBFIELD_SUBDIR_MAP[cand_tok]

    if cat_folder.startswith(("111.", "112.", "113.", "114.")):
        return RAW_VAULT_ROOT / _fid_rel("j3q7hmbg0h", fallback="100.Atlas/110.Science") / cat_folder
    if cat_folder.startswith(("121.", "122.")):
        return RAW_VAULT_ROOT / _fid_rel("7g9xxo9itw", fallback="100.Atlas/120.Humanities") / cat_folder
    if cat_folder.startswith(("140.", "141.", "142.")):
        return RAW_VAULT_ROOT / "100.Atlas/140.Unproven" / cat_folder
    if cat_folder.startswith(("150.", "151.", "152.", "153.", "154.")):
        return RAW_VAULT_ROOT / _fid_rel("p1ofuioaii", fallback="100.Atlas/150.Practice") / cat_folder
    return RAW_VAULT_ROOT / _fid_rel("dttqnjmvhe", fallback="100.Atlas")


def gen_vault_note_from_title(
    title: str,
    body: str = "",
    aliases: list[str] | None = None,
    out_dir: Path | None = None,
    force: bool = False,
    register: bool = True,
    **extra_values,
) -> Path:
    """
    제목(파일명)만으로 YAML frontmatter를 자동 구성하여 정본 Vault 노트(.md)를 941.raw 내부에 생성.
    frame: 912.vein/912-005.yaml/,.yaml.frame.vault.yaml
    """
    parsed = parse_vault_filename(title)
    stem = parsed["title"]
    allow_placeholder = bool(extra_values.pop("allow_placeholder", False))
    if not allow_placeholder:
        hygiene_errs = validate_pmest_slug_quality(
            stem,
            aliases=aliases,
            origin_chat=str(extra_values.get("origin_chat") or ""),
        )
        if hygiene_errs:
            raise ValueError(
                f"R-NAME-HYGIENE-01 violation for stem={stem!r}: {', '.join(hygiene_errs)}"
            )
    if body:
        body = strip_dom_highlight_markers(body)

    if out_dir is None:
        out_dir = resolve_vault_target_dir(parsed)
    else:
        out_dir = coerce_to_raw_vault_path(out_dir)

    out_path = coerce_to_raw_vault_path(out_dir / f"{stem}.md")

    extra_clean = dict(extra_values)
    extra_form = extra_clean.pop("form", None)
    extra_info = extra_clean.pop("info", None)
    extra_clean.pop("category", None)

    alias_from_stem = (parsed.get("alias_slug") or "").strip()
    resolved_aliases = list(aliases or [])
    if not resolved_aliases:
        resolved_aliases = [alias_from_stem.replace("-", " ")] if alias_from_stem else [stem]

    values = {
        "title": stem,
        "aliases": resolved_aliases,
        "type": parsed.get("type") or parsed.get("form") or parsed.get("info") or ["note"],
        "personality": parsed.get("domain_personalities") or parsed.get("personality") or [],
        "target": parsed.get("target") or [],
        "space": parsed.get("space") or [],
        "matter": parsed["matter"],
        "energy": parsed.get("energy") or [],
        "method": parsed.get("method") or [],
        "tags": parsed["tags"],
    }
    if parsed.get("inferred_calender"):
        values["calender"] = parsed["inferred_calender"]
    values.update(extra_clean)
    if extra_form is not None:
        if "type" in extra_clean:
            values["type"] = _dedupe(_as_list(values.get("type")) + _as_list(extra_form))
        else:
            values["type"] = extra_form
    elif extra_info is not None and "type" not in extra_clean:
        values["type"] = extra_info
    values.pop("form", None)
    values.pop("info", None)
    seed_types = _as_list(values.get("type"))
    if not any(t in SYSTEM_EXCLUSIVE_TYPES for t in seed_types):
        values["type"] = infer_flexible_types(
            stem=stem,
            title_or_aliases=_as_list(values.get("aliases")),
            body=body,
            explicit_types=seed_types,
        )
    if not values.get("ids_outlink"):
        hd = _get_harrier_decider()
        if hd is not None:
            try:
                cl = hd.classify_vault_note(stem, body=body, use_decider=True)
                if cl.get("ids_outlink"):
                    values["ids_outlink"] = cl["ids_outlink"]
            except Exception:
                pass
    if values.get("ids_outlink") and "ids_outlink_block" not in values:
        values["ids_outlink_block"] = _yaml_list_value(values["ids_outlink"])

    written = gen_file("vault", out_path, force=force, register=register, **values)

    if body:
        # Append markdown body after frontmatter
        text = written.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
        text += f"\n{body.strip()}\n"
        written.write_text(text, encoding="utf-8", newline="\n")

    _trigger_raw_guard_refresh(written)
    return written


_SUFFIX_SLOT_TYPES: frozenset[str] = frozenset(
    t for t in CANONICAL_TYPES if t not in SYSTEM_EXCLUSIVE_TYPES
)


def _infer_fallback_types_for_note(
    path: Path,
    stem: str,
    logical_rel: str,
    parsed: dict | None,
) -> list[str]:
    """파일명·경로 기반 결정론적 type 추론 (PMEST v2 일반 문헌 노트는 'note' 기본)."""
    fname = path.name
    low_fn = fname.lower()
    low_stem = stem.lower()
    parent_name = path.parent.name

    if low_fn == f"{parent_name}.md".lower():
        return ["folder"]
    if fname.startswith(",.map."):
        return ["moc"]
    if fname.startswith((",.ui.", ",.dashboard.")):
        return ["ui"]
    if fname.startswith(",.raw."):
        return ["raw-manifest"]
    # [[942.wiki]] - 정제 위키 허브 (wiki)
    if fname.startswith(",.wiki.") or ("/" + _fid_name("llmwikikb1", fallback="942.wiki") + "/") in f"/{logical_rel}/":
        return ["wiki"]
    if fname.startswith(",tasknote") or ((_fid_name("0zt7zez7qr", fallback="230.timeline") + "/") in logical_rel and fname.startswith(",tasknotes")):
        return ["tasknote"]
    if fname.startswith(",routine"):
        if low_stem.endswith(".recommend") or ".recommend." in low_fn:
            return ["recommend"]
        return ["routine"]
    _lrel_low = logical_rel.lower()
    _wp_name_low = _fid_name("9dtpca1c1d", fallback="222.Drafts").lower()
    if (_wp_name_low + "/") in _lrel_low or _lrel_low.endswith("/" + _wp_name_low) or "221.workpaper/" in _lrel_low or _lrel_low.endswith("/221.workpaper"):
        return ["workpaper"]
    _tasks_name_low = _fid_name("cknpytvscg", fallback="220.Work").lower()
    if ((_tasks_name_low + "/") in _lrel_low or "220.tasks/" in _lrel_low) and fname.startswith(",task"):
        return ["tasks"]
    if fname.startswith(",.digest."):
        return ["digest"]
    if fname.startswith(",.test.report."):
        return ["report"]
    # [[932.tasks]] - 작업 계획서 (tasks)
    if fname.startswith(",.tasks.") or (_fid_name("laa62tqohp", fallback="932.tasks") + "/") in logical_rel:
        return ["tasks"]
    if fname.startswith(",.notebooklm_sources_"):
        return ["source"]

    if parsed and parsed.get("type"):
        from_parsed = [c for c in (canonicalize_type_token(x) for x in parsed["type"]) if c]
        if from_parsed:
            return from_parsed

    if "." in low_stem:
        suf = low_stem.rsplit(".", 1)[-1]
        if suf in _SUFFIX_SLOT_TYPES or (
            stem.startswith(",") and not stem.startswith(",.") and is_valid_type_value(suf)
        ):
            return [suf]

    if low_fn.endswith((".webp.md", ".png.md", ".jpg.md", ".jpeg.md")):
        return ["media-asset"]
    # [[151-001.stock]] - stock paper 런타임 (ledger/outcomes/dashboard)
    if "151-001.stock/ledger" in logical_rel or "151-001.stock/outcomes" in logical_rel or "jsonl" in low_stem:
        return ["data"]
    if _lrel_low.startswith((_fid_rel("zxysyas47h", fallback="400.Archive/480.Publish").lower() + "/", "400.resource/480.outbox/")):
        return ["output"]
    # [[400.Archive]] - 외부 자원 아카이브 (archive/resource)
    if _lrel_low.startswith((_fid_rel("ibfhlxj8se", fallback="400.Archive").lower() + "/", "400.resource/")):
        return ["source"]
    if "_writing-projects" in logical_rel:
        return ["plan"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("rusk1llfd7", fallback="900.maintenance/920.prompt/921.skill/921-800.ruskill").lower() + "/")):  # file-id-bootstrap
        return ["rule"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("jyu0e5spbk", fallback="900.maintenance/920.prompt/921.skill/921-000.cskill").lower() + "/")):  # file-id-bootstrap
        return ["cskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("4yqbk2nfpz", fallback="900.maintenance/920.prompt/921.skill/921-100.txskill").lower() + "/")):  # file-id-bootstrap
        return ["txskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("qvtvt3wdof", fallback="900.maintenance/920.prompt/921.skill/921-200.taskill").lower() + "/")):  # file-id-bootstrap
        return ["taskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill").lower() + "/")):  # file-id-bootstrap
        return ["corskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("v66arrioeo", fallback="900.maintenance/920.prompt/921.skill/921-400.wfskill").lower() + "/")):  # file-id-bootstrap
        return ["wfskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("utrsk1llfd", fallback="900.maintenance/920.prompt/921.skill/921-500.utrskill").lower() + "/")):
        return ["utrskill"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking").lower() + "/")):
        return ["baking"]
    # [[920.prompt]] - 프롬프트
    if _lrel_low.startswith((_fid_rel("0ttyzm09eu", fallback="900.maintenance/920.prompt/928.custom").lower() + "/")):
        return ["custom"]
    if _lrel_low.startswith((_fid_rel("mtaxz5crmo", fallback="200.Docket").lower() + "/", "200.plan/")):
        return ["plan"]
    return ["note"]


def normalize_vault_note_frontmatter(
    path: Path,
    dry_run: bool = False,
) -> bool:
    """
    기존 Vault 노트(100.Atlas, 300.Field 등)의 YAML frontmatter를 최신 PMEST v2 ruskill 규격에 맞게 정규화하되,
    본문(body)은 단 1글자도 변경하지 않고 그대로 보존한다 (GUARDIAN).

    적용 규칙:
      1. 모든 리스트 아이템(aliases, type, category, target, space, personality, matter, energy, method, tags, ids_outlink, sources 등)을
         큰따옴표("...")로 감싼 블록 리스트(`_yaml_list_block`)로 정규화.
      2. file_id 값을 큰따옴표("...")로 감싸고, 누락/빈 값이면 레지스트리 조회 또는 신규 생성.
         `file_id: "xxxcalend"` + `er: YYYY-MM-DD` 또는 `file_id: "xxxtyp"` + `e: [...]` 줄바꿈 파손 자동 복구.
      3. 레거시 키 `info`/`form` -> `type`, `calendar` -> `calender` 정규화.
      4. 폐기/오염 키(`unbox`, `spaced-repetition`, `sr-due`, `sr-interval`, `sr-ease`, `env-share`,
         `mnemonic`, `description`, `site`, `conversation_id`, `message_count`, `crawl`) 및
         빈 선택 속성(`category: []`, `target: []`, `space: []`, `personality: []`, `matter: []`, `energy: []`, `method: []`),
         오염 태그(`webchat/promoted`) 제거.
      5. 파일명(`parse_vault_filename`) 기준으로 누락된 필수 키(`title`, `type`, `category`, `target`/`matter`, `tags`) 및
         취미·실천 arts(`vocal`, `fashion`, `game` guide/data -> `[[153.living]]` & `hobby/*`),
         대학 노트(`category` 생략 & `university` 상위 태그 필수) 규칙 동기화.
    """
    import yaml as _pyyaml

    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError:
        return False

    has_bom = raw_text.startswith("\ufeff")
    text = raw_text[1:] if has_bom else raw_text

    raw_m = re.match(r"^(---\s*\r?\n.*?\r?\n---\s*)(\r?\n|$)", text, re.DOTALL)
    if not raw_m:
        return False

    fm_block_with_sep = raw_m.group(1) + (raw_m.group(2) or "")
    body = text[raw_m.end():]
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", fm_block_with_sep, re.DOTALL)
    fm_raw = m.group(1) if m else ""

    try:
        loaded = _pyyaml.safe_load(fm_raw)
    except Exception:
        fixed_fm = re.sub(r"^(\s*(?:[A-Za-z0-9_-]+\s*:|-)\s+)(,[^\n\"']*)$", r'\1"\2"', fm_raw, flags=re.M)
        try:
            loaded = _pyyaml.safe_load(fixed_fm)
        except Exception:
            return False
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        return False

    data = dict(loaded)

    # 1. Fix corrupted file_id + er / e split (keep full file_id intact for registry match)
    fid_val = str(data.get("file_id") or "").strip()
    if fid_val.endswith("calend") and "er" in data:
        if "calender" not in data:
            data["calender"] = data.pop("er")
        else:
            data.pop("er", None)
    elif fid_val.endswith("typ") and "e" in data:
        if "type" not in data:
            data["type"] = data.pop("e")
        else:
            data.pop("e", None)

    # 2. Rename legacy key: calendar -> calender (form & info are unified into type in step 8)
    if "calendar" in data:
        cal_v = data.pop("calendar")
        if not data.get("calender") and cal_v:
            data["calender"] = cal_v

    # 3. Remove deprecated / polluted keys
    for dep_k in (
        "unbox", "spaced-repetition", "sr-due", "sr-interval", "sr-ease",
        "env-share", "mnemonic", "description", "site", "conversation_id",
        "message_count", "crawl",
    ):
        data.pop(dep_k, None)

    # 4. Parse filename if standard comma-prefixed vault note (PMEST v2 or legacy SPME)
    stem = path.stem
    parsed = None
    if stem.startswith(",") and not stem.startswith((",.", ",routine", ",tasknote", ",task", ",unbox")):
        try:
            parsed = parse_vault_filename(stem)
        except ValueError:
            parsed = None

    rel_posix = _relpath(path)
    # [[940.llm-wiki]] - LLM 위키
    logical_rel = rel_posix.removeprefix((_fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") + "/"))
    is_uni = (
        ("410.documents" in logical_rel)
        or ("481.deliverables" in logical_rel)
        or (",university;" in path.name)
        or (",university," in path.name)
        or (",university~" in path.name)
    )
    is_vocal = ",vocal;" in path.name or ",,vocal" in path.name
    is_fashion = ",fashion;" in path.name or ",,fashion" in path.name
    is_stream_routine = ",stream;" in path.name

    # 5. Ensure title (sync to PMEST v2 filename stem if comma-prefixed)
    cur_title = str(data.get("title") or "").strip()
    if not cur_title or (parsed and parsed.get("is_pmest_v2") and cur_title.startswith(",")):
        data["title"] = parsed["title"] if parsed else stem

    # 6. Ensure file_id
    fid_val = str(data.get("file_id") or "").strip()
    if not fid_val:
        fid_val = _id_mod.gen_id()
    data["file_id"] = fid_val

    # 7. Ensure date fields (calender, created_date, modified_date)
    def _fmt_date_str(v) -> str:
        if v is None:
            return ""
        s = str(v).strip()
        return s

    cal_s = _fmt_date_str(data.get("calender"))
    cdate_s = _fmt_date_str(data.get("created_date"))
    mdate_s = _fmt_date_str(data.get("modified_date"))
    if not cal_s and cdate_s:
        cal_s = cdate_s[:10]
    if not cal_s and mdate_s:
        cal_s = mdate_s[:10]
    if not cal_s:
        cal_s, dt_now = now_iso()
        if not cdate_s:
            cdate_s = dt_now
    if not cdate_s and cal_s:
        cdate_s = f"{cal_s[:10]}T00:00"
    if not mdate_s and cdate_s:
        mdate_s = cdate_s
    data["calender"] = cal_s
    data["created_date"] = cdate_s
    data["modified_date"] = mdate_s

    # 8. Unify type + form + info into single canonical `type` list (pop form & info completely)
    raw_type_val = data.pop("type", None)
    raw_form_val = data.pop("form", None)
    raw_info_val = data.pop("info", None)
    combined_type_inputs = _dedupe(
        _as_list(raw_type_val) + _as_list(raw_form_val) + _as_list(raw_info_val)
    )
    type_list: list[str] = []
    migrated_formats: list[str] = []
    for t_item in combined_type_inputs:
        t_clean = _clean_scalar_token(t_item).lower()
        if not t_clean:
            continue
        # [[920.prompt]] - 프롬프트
        if t_clean == "scheduler" and logical_rel.startswith((_fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking") + "/")):
            canon_tok: str | None = "baking"
        # [[920.prompt]] - 프롬프트
        elif t_clean in {"cli-mirror", "chatbot-prompt", "prompt"} and logical_rel.startswith((_fid_rel("0ttyzm09eu", fallback="900.maintenance/920.prompt/928.custom") + "/")):
            canon_tok = "custom"
        # [[920.prompt]] - 프롬프트
        elif t_clean == "command" and logical_rel.startswith((_fid_rel("jyu0e5spbk", fallback="900.maintenance/920.prompt/921.skill/921-000.cskill") + "/")):
            canon_tok = "cskill"
        else:
            canon_tok = canonicalize_type_token(t_clean)
        if canon_tok is not None:
            if canon_tok not in type_list:
                type_list.append(canon_tok)
        elif t_clean not in BANNED_AMBIGUOUS_TYPES:
            migrated_formats.append(t_clean)

    if migrated_formats and not data.get("source_format"):
        data["source_format"] = migrated_formats[0] if len(migrated_formats) == 1 else migrated_formats

    if not type_list:
        type_list = _infer_fallback_types_for_note(path, stem, logical_rel, parsed)

    # [[920.prompt]] - 프롬프트
    is_prompt_zone = logical_rel.startswith((_fid_rel("kcrbjvfrab", fallback="900.maintenance/920.prompt") + "/"))
    if not is_prompt_zone and parsed and parsed.get("type"):
        p_t = resolve_or_register_type(parsed["type"][0], persist=not dry_run) or parsed["type"][0]
        type_list = [p_t]
    elif (
        not is_prompt_zone
        and not any(t in SYSTEM_EXCLUSIVE_TYPES for t in type_list)
    ):
        type_list = infer_flexible_types(
            stem=stem,
            title_or_aliases=[str(data.get("title") or ""), *_as_list(data.get("aliases"))],
            body=body,
            explicit_types=type_list,
            max_types=1,
            upgrade_generic_analysis=False,
        )
    elif len(type_list) > 1 and not is_prompt_zone:
        type_list = type_list[:1]

    raw_cats = _dedupe(_as_list(data.get("category")))
    if is_stream_routine and raw_cats and not data.get("stream_group"):
        non_jd = [_clean_scalar_token(c) for c in raw_cats if not is_valid_category_value(c) and not re.match(r"^\d{3}", _clean_scalar_token(c))]
        if non_jd:
            data["stream_group"] = non_jd[0]
    legacy_valid_cats = [clean_category_token(c) for c in raw_cats if is_valid_category_value(c)]

    # Target (`{target}`)
    raw_targets = [canonicalize_entity_slug(_clean_scalar_token(tg)) for tg in _dedupe(_as_list(data.get("target")))]
    if parsed and parsed.get("is_pmest_v2"):
        target_list = [tg for tg in (parsed.get("target") or []) if is_valid_target_value(tg)]
    else:
        target_list = [tg for tg in _dedupe(raw_targets) if is_valid_target_value(tg)]
        if parsed and parsed.get("target"):
            for p_tg in parsed["target"]:
                if is_valid_target_value(p_tg) and p_tg not in target_list:
                    target_list.append(p_tg)

    # Space (`~space`)
    raw_spaces = [canonicalize_entity_slug(_clean_scalar_token(sp)) for sp in _dedupe(_as_list(data.get("space")))]
    if parsed and parsed.get("is_pmest_v2"):
        space_list = [sp for sp in (parsed.get("space") or []) if is_valid_space_value(sp)]
    else:
        space_list = [sp for sp in _dedupe(raw_spaces) if is_valid_space_value(sp)]
        if parsed and parsed.get("space"):
            for p_sp in parsed["space"]:
                if is_valid_space_value(p_sp) and p_sp not in space_list:
                    space_list.append(p_sp)

    # Personality (`,P,,subP` — canonical L1 + L2 domain hierarchy replacing YAML `category`)
    raw_pers = [re.sub(r"^\[PLAN/MAINT\]\s*", "", _clean_scalar_token(p), flags=re.IGNORECASE) for p in _dedupe(_as_list(data.get("personality")))]
    if parsed and parsed.get("domain_personalities"):
        pers_list = [p for p in parsed["domain_personalities"] if is_valid_personality_value(p)]
        for rp in raw_pers:
            if rp and is_valid_personality_value(rp) and rp not in pers_list and not (parsed.get("is_pmest_v2")):
                pers_list.append(rp)
    elif parsed and parsed.get("personality"):
        pers_list = [p for p in parsed["personality"] if is_valid_personality_value(p)]
    else:
        pers_list = [p for p in _dedupe(raw_pers) if is_valid_personality_value(p)]

    # Matter (`;matter`)
    raw_mats = [re.sub(r"^\[PLAN/MAINT\]\s*", "", _clean_scalar_token(m), flags=re.IGNORECASE) for m in _dedupe(_as_list(data.get("matter")))]
    raw_mats = [re.sub(r"^webchat[-_]synthesis[-_]\d{8}$", "chat-synthesis", m, flags=re.IGNORECASE) for m in raw_mats]
    raw_mats = [m.replace("webchat-", "chat-").replace("webchat_", "chat-").replace("_", "-") if m.lower().startswith(("webchat-", "webchat_")) else m.replace("_", "-") for m in raw_mats]
    if parsed and parsed.get("is_pmest_v2"):
        matter_list = [m for m in (parsed.get("matter") or []) if is_valid_matter_value(m)]
    elif parsed and parsed.get("is_spme") and parsed.get("matter"):
        matter_list = [m for m in parsed["matter"] if is_valid_matter_value(m)]
    else:
        matter_list = [m for m in _dedupe(raw_mats) if is_valid_matter_value(m)]
        if not matter_list and parsed and parsed.get("matter"):
            matter_list = [m for m in parsed["matter"] if is_valid_matter_value(m)]

    # Energy (`!energy`)
    raw_energies = [_clean_scalar_token(en) for en in _dedupe(_as_list(data.get("energy")))]
    if parsed and parsed.get("is_pmest_v2"):
        energy_list = [en for en in (parsed.get("energy") or []) if is_valid_energy_value(en)]
    else:
        energy_list = [en for en in _dedupe(raw_energies) if is_valid_energy_value(en)]
        if parsed and parsed.get("energy"):
            for p_en in parsed["energy"]:
                if is_valid_energy_value(p_en) and p_en not in energy_list:
                    energy_list.append(p_en)

    # Method (`@method`)
    raw_methods = [_clean_scalar_token(md) for md in _dedupe(_as_list(data.get("method")))]
    if parsed and parsed.get("is_pmest_v2"):
        method_list = [md for md in (parsed.get("method") or []) if is_valid_method_value(md)]
    else:
        method_list = []
        for r_md in raw_methods:
            c_md = canonicalize_method_token(r_md)
            if c_md and is_valid_method_value(c_md) and c_md not in method_list:
                method_list.append(c_md)
        if parsed and parsed.get("method"):
            for p_md in parsed["method"]:
                c_md = canonicalize_method_token(p_md)
                if c_md and is_valid_method_value(c_md) and c_md not in method_list:
                    method_list.append(c_md)

    is_hobby_game_note = bool(
        "323.game" in logical_rel and (any(t in PRACTICAL_GAME_TYPES for t in type_list) or any(m in PRACTICAL_GAME_TYPES for m in method_list))
    ) or (("153.living" in legacy_valid_cats or "153.hobby" in legacy_valid_cats) and "game" in logical_rel)

    raw_tags = [_clean_scalar_token(t) for t in _dedupe(_as_list(data.get("tags")))]
    cleaned_tags: list[str] = []
    had_webchat_tag = False
    for t_val in raw_tags:
        if not t_val:
            continue
        if "webchat" in t_val.lower() or t_val.lower() == "sortbase-daily":
            had_webchat_tag = True
            continue
        if t_val.startswith("chatbot-log/"):
            if not data.get("source_channel"):
                data["source_channel"] = t_val
            continue
        if t_val.startswith("skill/"):
            t_val = f"occupation/{t_val[len('skill/'):]}"
        if t_val == "hobby/game":
            t_val = "arts/game"
        elif t_val.startswith("hobby/game/"):
            t_val = f"arts/game/{t_val[len('hobby/game/'):]}"
        m_uni_wk = re.match(r"^(university/[A-Za-z0-9_-]+)/w\d{1,2}(?:-\d+)?$", t_val, flags=re.IGNORECASE)
        if m_uni_wk:
            t_val = m_uni_wk.group(1)
        if t_val.lower().startswith("filmo/"):
            conv_tags, oa_inferred_type = convert_legacy_filmo_tag(t_val, is_hobby_game=is_hobby_game_note)
            for ct in conv_tags:
                cleaned_tags.append(ct)
                if ct.startswith("space/"):
                    sp_slug = ct[6:]
                    if is_valid_space_value(sp_slug) and sp_slug not in space_list:
                        space_list.append(sp_slug)
                elif ct.startswith("matter/"):
                    ma_slug = ct[7:]
                    if is_valid_matter_value(ma_slug) and ma_slug not in matter_list:
                        matter_list.append(ma_slug)
            if oa_inferred_type and (not parsed or not parsed.get("type")):
                type_list = [oa_inferred_type]
            continue
        is_routine_norm = (_fid_name("ejncel2gzg", fallback="210.routine") in logical_rel or stem.startswith(",routine"))
        if t_val.lower().startswith("matter/"):
            cleaned_tags.extend(expand_atomic_facet_tags("matter", t_val.split("/", 1)[1], is_routine=is_routine_norm))
            continue
        if t_val.lower().startswith("energy/"):
            cleaned_tags.extend(expand_atomic_facet_tags("energy", t_val.split("/", 1)[1], is_routine=is_routine_norm))
            continue
        cleaned_tags.append(t_val)
    if had_webchat_tag and not data.get("source_channel"):
        data["source_channel"] = "webchat"

    if parsed and parsed.get("is_pmest_v2") and parsed.get("tags"):
        tags_list = _dedupe(list(parsed["tags"]) + [t for t in cleaned_tags if t.startswith("university")])
    elif parsed and parsed.get("is_spme") and parsed.get("tags"):
        tags_list = _dedupe(list(parsed["tags"]) + [t for t in cleaned_tags if t.startswith(("university", "target/", "space/", "matter/", "energy/", "method/"))])
    else:
        tags_list = _dedupe(cleaned_tags)
        if not tags_list and parsed and parsed.get("tags"):
            tags_list = list(parsed["tags"])
        elif parsed and parsed.get("tags"):
            for pt in parsed["tags"]:
                if pt.startswith(("target/", "space/", "matter/", "energy/", "method/")) and pt not in tags_list:
                    tags_list.append(pt)

    # Drop parent domain tag if a more specific 3-level IP tag is also present (e.g. `arts/fiction` + `arts/fiction/oa`)
    non_uni_specific = [t for t in tags_list if not t.startswith("university")]
    tags_list = [
        t for t in tags_list
        if t.startswith("university")
        or not any(other != t and other.lower().startswith(t.lower() + "/") for other in non_uni_specific)
    ]

    if is_vocal:
        tags_list = ["hobby/vocal" if t == "arts/vocal" else t for t in tags_list]
        if not any(t == "hobby/vocal" or t.startswith("hobby/vocal/") for t in tags_list):
            tags_list.insert(0, "hobby/vocal")
        if not pers_list:
            pers_list = ["hobby", "vocal"]
    if is_fashion:
        tags_list = ["hobby/fashion" if t == "arts/fashion" else t for t in tags_list]
        if not any(t == "hobby/fashion" or t.startswith("hobby/fashion/") for t in tags_list):
            tags_list.insert(0, "hobby/fashion")
        if not pers_list:
            pers_list = ["hobby", "fashion"]
    if is_uni:
        SCIENCE_PFX = ("natural-science/", "formal-science/", "applied-science/", "social-science/", "science/")
        tags_list = [t for t in tags_list if not any(t.startswith(sp) for sp in SCIENCE_PFX) and t != "draft"]
        if "university" not in tags_list:
            tags_list.append("university")
    tags_list = _dedupe(tags_list)

    # Populate fallback L1/L2 `pers_list` from canonical domain tags or legacy `category` when filename wasn't comma-prefixed
    if not pers_list and not is_prompt_zone:
        for dom_t in tags_list:
            if dom_t.lower().startswith(("target/", "space/", "matter/", "energy/", "method/", "filmo/")):
                continue
            parts_t = [seg.strip() for seg in dom_t.split("/") if seg.strip() and seg.strip() != "occupation"]
            if parts_t and all(is_valid_personality_value(seg) for seg in parts_t):
                pers_list.extend(parts_t)
                break
    if not pers_list and legacy_valid_cats and not is_uni:
        for lc in legacy_valid_cats:
            lc_slug = lc.split(".")[-1].strip()
            if lc_slug and lc_slug != "occupation" and is_valid_personality_value(lc_slug):
                pers_list.append(lc_slug)
    if not pers_list and logical_rel.lower().startswith(
        (_fid_rel("issytbq5wr", fallback="100.Atlas/150.Practice/151.Expertise/151-003.obsidian").lower() + "/",)
    ):
        pers_list = ["expertise", "obsidian"]
    if is_uni:
        BANNED_UNI_PERS = {"natural-science", "formal-science", "applied-science", "social-science", "science"}
        pers_list = [p for p in pers_list if p.lower() not in BANNED_UNI_PERS]
        if pers_list and pers_list[0] != "university":
            pers_list.insert(0, "university")
    if "game" in pers_list and "hobby" in pers_list:
        pers_list = ["arts" if p == "hobby" else p for p in pers_list]
    pers_list = _dedupe([p for p in pers_list if is_valid_personality_value(p)])

    aliases_list = _dedupe(_as_list(data.get("aliases")))
    if not aliases_list and parsed:
        alias_from_stem = (parsed.get("alias_slug") or "").strip()
        aliases_list = [alias_from_stem.replace("-", " ")] if alias_from_stem else [stem]

    data["aliases"] = aliases_list
    data["type"] = _dedupe(type_list)
    data.pop("form", None)
    data.pop("info", None)
    data.pop("category", None)
    if pers_list:
        data["personality"] = pers_list
    else:
        data.pop("personality", None)
    if target_list:
        data["target"] = target_list
    else:
        data.pop("target", None)
    if space_list:
        data["space"] = space_list
    else:
        data.pop("space", None)
    if matter_list:
        data["matter"] = matter_list
    else:
        data.pop("matter", None)
    if energy_list:
        data["energy"] = energy_list
    else:
        data.pop("energy", None)
    if method_list:
        data["method"] = method_list
    else:
        data.pop("method", None)
    if tags_list:
        data["tags"] = tags_list
    else:
        data.pop("tags", None)

    # 9. Serialize frontmatter cleanly in canonical key order
    PREFERRED_ORDER = [
        "title", "aliases", "file_id", "calender", "created_date", "modified_date",
        "type", "personality", "target", "space", "matter", "energy", "method", "tags",
    ]
    DATE_SCALAR_KEYS = {"calender", "created_date", "modified_date", "date", "created", "due"}

    ordered_keys = [k for k in PREFERRED_ORDER if k in data]
    ordered_keys.extend(k for k in data.keys() if k not in PREFERRED_ORDER)

    outlink_comments: dict[str, str] = {}
    for raw_ln in fm_raw.splitlines():
        m_oc = re.match(r'^\s*-\s*["\']?([A-Za-z0-9_-]+)["\']?\s+(#\s*.+)$', raw_ln)
        if m_oc:
            outlink_comments[m_oc.group(1)] = m_oc.group(2).rstrip()

    fm_lines = ["---"]
    for k in ordered_keys:
        val = data[k]
        if val is None or val == "" or val == []:
            continue
        if isinstance(val, list) or k in ("aliases", "type", "category", "target", "space", "personality", "matter", "energy", "method", "tags", "ids_outlink", "sources", "plugins_required", "mnemonics"):
            items = _dedupe(_as_list(val))
            if not items:
                continue
            fm_lines.append(f"{k}:")
            for item in items:
                s_item = str(item)
                if k == "ids_outlink" and s_item in outlink_comments:
                    fm_lines.append(f"  - {_yaml_item(item)}  {outlink_comments[s_item]}")
                else:
                    fm_lines.append(f"  - {_yaml_item(item)}")
        elif isinstance(val, bool):
            fm_lines.append(f"{k}: {'true' if val else 'false'}")
        elif isinstance(val, (int, float)) and k not in ("file_id", "title"):
            fm_lines.append(f"{k}: {val}")
        elif k in DATE_SCALAR_KEYS:
            fm_lines.append(f"{k}: {str(val).strip()}")
        else:
            fm_lines.append(f"{k}: {_yaml_item(str(val))}")
    fm_lines.append("---")

    new_fm = "\n".join(fm_lines) + "\n"
    new_text = new_fm + body

    if new_text == raw_text:
        return False

    if not dry_run:
        path.write_text(new_text, encoding="utf-8", newline="\n")
    return True


