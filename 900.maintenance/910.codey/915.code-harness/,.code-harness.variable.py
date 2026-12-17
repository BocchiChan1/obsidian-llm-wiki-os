# ==============================================================================
# Configuration Repository (설정 저장소)
# ==============================================================================
"""
이 파일은 915.code-harness의 중앙 설정 저장소입니다.
모든 상수, 경로, 메타데이터를 한곳에서 관리하여 하드코딩을 방지합니다.

[참조 규칙 파일]
  - 폴더 구조: 921-800.ruskill/,.ruskill.folder.name.space.md
  - Atlas 폴더: 921-800.ruskill/,.ruskill.folder.name.100.atlas.md
  - 카테고리: 921-800.ruskill/,.ruskill.yaml.vault.prop.category.md
  - 파일명: 921-800.ruskill/,.ruskill.file.name.vault.md

[Vault 폴더 구조 - 921-800.ruskill v3.0.0 기준]

  ┌─────────────────────────────────────────────────────────┐
  │ 최상위 폴더 (Root Level)                                │
  ├─────────────────────────────────────────────────────────┤
  │ 000.Inbox       : 임시 보관소 (수집/가공/미분류)        │
  │ 100.Atlas       : 영구 지식 (학문/과학/스킬)            │
  │ 200.Docket      : 계획/실행 허브 (루틴/작업/타임라인)   │
  │ 300.Field       : 지속적 활동 (프로젝트/도메인)         │
  │ 400.Archive     : 과거 자료/외부 리소스 보관            │
  │ 400.Archive/480.Publish/481.Deliverables : 외부 전송 자료 │
  │ 500.Hub         : 통합 홈·대시보드 허브                 │
  │ 900.maintenance : 시스템 관리 (코드/템플릿/규칙)        │
  └─────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────┐
  │ 100.Atlas (영구 지식)                                   │
  ├─────────────────────────────────────────────────────────┤
  │ 110.science                                             │
  │   ├─ 111.natural-science    (n-sci: 물리/화학/생물)    │
  │   ├─ 112.formal-science     (f-sci: 수학/컴퓨터과학)   │
  │   ├─ 113.applied-science    (a-sci: 공학/의학)         │
  │   └─ 114.social-science     (s-sci: 심리/경제/정치)    │
  │                                                         │
  │ 120.humanity                                            │
  │   ├─ 121.arts               (예술/서브컬처)            │
  │   ├─ 122.thought            (철학/종교)                │
  │   ├─ 123.history            (역사)                     │
  │   └─ 124.language           (언어학)                   │
  │                                                         │
  │ 130.protoscience            (원시과학: 연금술/점성술)  │
  │                                                         │
  │ 140.nonacademic             (비학문)                   │
  │   ├─ 141.pathological-science                          │
  │   ├─ 142.junk-science                                  │
  │   ├─ 143.pseudoscience                                 │
  │   └─ 144.antiscience                                   │
  │                                                         │
  │ 150.occupation              (능력·실무; ≠ 921.skill)   │
  │   ├─ 151.specialized        (전문·특화: stock 등)     │
  │   ├─ 152.work               (업무·작업 효율)           │
  │   └─ 153.hobby              (취미·여가)                │
  └─────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────┐
  │ 300.Field (지속 영역 · 프로젝트 / 도메인)               │
  ├─────────────────────────────────────────────────────────┤
  │ 310.Focus                   (진행 프로젝트)             │
  │   ├─ 311.Projects           (활성 프로젝트)             │
  │   └─ 312.Writing            (집필/문서화)               │
  │                                                         │
  │ 320.Lounge                  (지속 관심 도메인)          │
  │   ├─ 321.Media              (미디어/콘텐츠)             │
  │   ├─ 323.Hobbies            (취미/여가)                 │
  │   └─ 324.Practice           (실천/훈련)                 │
  └─────────────────────────────────────────────────────────┘

[파일명 패턴 - 921-800.ruskill/994.file 기준]

  1. 표준 패턴:
     ,category;personality;;matter.info.md
     예: ,arts,,music;history;;classical-era@note.md

  2. 단순 패턴 (관점 불필요):
     ,category;;matter.info.md
     예: ,f-sci,,cs;algorithm@term.note.md

  3. 과학 패턴 (이중 콤마):
     ,abbreviation,,sub-field;personality;;matter.info.md
     ,, 위치: DISCIPLINE_ABBREVIATIONS의 약어(phys) 또는 풀네임(physics) 모두 허용
     예: ,n-sci,,physics;;quantum.term.md        (풀네임, 규칙 공식 예시)
     예: ,n-sci,,phys;;quantum.term.md           (약어, 축약형)
     예: ,s-sci,,business-administration;strategy;;palantir.analysis.md

  3-1. 과학 세부 패턴 (트리플 콤마, 선택적):
     ,abbreviation,,sub-field,,,sub-subfield;personality;;matter.info.md
     ,, 위치: 약어 또는 풀네임 허용 / ,,, 위치: 자유 텍스트 (독립 학문 분야 이름 권장)
     예: ,n-sci,,phys,,,astrophysics;;black-hole.theme.md
     예: ,f-sci,,cs,,,machine-learning;;neural-network.term.md
     중요: ,,,는 선택적이며, 더 구체적인 분류가 필요할 때만 사용

  4. Filmo 패턴 (고유명사 태그):
     ,category;,filmo-tag;personality;;matter.info.md
     예: ,game;,zelda;;breath-of-the-wild.analysis.md
     예: ,fiction;,orionsarm;;term.md

  특수 기호:
    - ,    : 파일명 시작, category 구분
    - ,,   : 과학 하위 분야 구분 (sub-field)
    - ,,,  : 과학 세부 하위 분야 구분 (sub-subfield, 선택적)
    - ;,   : Filmo 태그 표시
    - ;    : category와 personality 구분
    - ;;   : matter(주제) 시작 (필수!)
    - .    : matter와 type 구분
    - -    : 단어 연결 (공백 대체)

[이 파일의 역할]

  1. 워크플로우 메타데이터 (SCRIPT_METADATA)
     - 12개 단계 정의 (000to081 ~ 089report)
     - 각 단계의 입출력 폴더 매핑
     - 스크립트 파일명 명시

  2. AI 모델 설정
     - Grok 4.1 Fast, Gemini 2.0 Flash
     - Temperature, Max Tokens, Retry 설정

  3. 경로 관리 (PROMPT_PATHS, SKILL_PATHS 등)
     - Vault 내 모든 상대 경로
     - 하드코딩 방지

  4. 도메인 매핑 (SCIENTIFIC_DOMAINS, AREAS_DOMAINS)
     - 과학 4대 분류 (n-sci, f-sci, a-sci, s-sci)
     - 예술/엔터테인먼트 분류
     - 파일명 → YAML 카테고리 변환 테이블

  5. Vault 배포 설정 (VAULT_CATEGORY_KEYWORDS, VAULT_CATEGORY_PATHS)
     - 088toVault 단계에서 사용
     - 파일명 파싱 → 폴더 분류 자동화

  6. 네이밍 템플릿 & YAML 생성 상수
     - 파일명/YAML/마크다운 패턴: {} 플레이스홀더 (FILENAME_PATTERNS, MAINTENANCE_PATTERNS)
     - YAML 생성 상수: YAML_BULLET_INDENT, YAML_DEFAULTS, ALIAS_SUFFIX 등
     - YAML 프레임 4종: YAML_FRAMES["vault_space"|"cli"|"rule"|"tasks"]
     - 파싱 정규식: FILENAME_REGEX["vault_full"|"science_parse"|...]
     - 마크다운 포맷: MARKDOWN_FORMAT_SETTINGS (087to088 F_SETTINGS)
     - 통합 진입점: config.TEMPLATES["fn_standard"].format(category=..., matter=...)

[작동 방식]

  ┌──────────────────────────────────────────────────┐
  │ 1. helper.py의 import_config()가 이 파일 로드   │
  └──────────────────────────────────────────────────┘
                      ↓
  ┌──────────────────────────────────────────────────┐
  │ 2. engine.py/factory.py가 상수 참조             │
  │    - SCRIPT_METADATA로 단계 설정 자동 로드       │
  │    - API 키로 클라이언트 초기화                  │
  │    - PROMPT_PATHS로 프롬프트 파일 로드           │
  └──────────────────────────────────────────────────┘
                      ↓
  ┌──────────────────────────────────────────────────┐
  │ 3. 워크플로우 스크립트가 간접 사용               │
  │    - Python 도구가 engine 호출                   │
  │    - engine이 variable.py 설정 활용              │
  └──────────────────────────────────────────────────┘

[설계 원칙]

  1. 단일 진실 공급원 (Single Source of Truth)
     - 모든 설정은 이 파일에만 존재
     - 중복 정의 금지

  2. 규칙 동기화
     - 카테고리, 파일명 규칙 반영
     - 규칙 변경 시 이 파일도 업데이트

  3. 함수 최소화
     - 순수 상수 정의 중심
     - 유틸리티 함수는 helper.py로

  4. 하드코딩 금지
     - engine.py, factory.py에서 직접 경로 쓰지 않음
     - 모든 경로는 여기서 가져옴
"""
# @spec-list:start
# - plane: kernel
# - archetype: token
# - mechanics: query
# - resource: ast-code, vault-md
# - binding: obsidian
# - effect: effect/fs-read
# - contract: anchor-vault-root, utf8-lf
# @spec-list:end
# ==============================================================================


# --- 외부 설정 데이터 동적 로드 (file_id 기반) ---
import importlib.util as _ilu
import ast as _ast
import base64 as _base64
import os as _os_boot
import ssl as _ssl_boot
import sys
import tempfile as _tempfile
from pathlib import Path as _Path

def _load_hrn(name, path):
    if name in sys.modules:
        return sys.modules[name]
    _spec = _ilu.spec_from_file_location(name, str(path))
    assert _spec is not None and _spec.loader is not None, f"Spec load failed: {name} ({path})"
    _mod = _ilu.module_from_spec(_spec)
    sys.modules[_spec.name] = _mod
    _spec.loader.exec_module(_mod)
    return _mod

_SENTINEL_PATH = _Path(__file__).resolve().with_name(",.code-harness.sentinel.py")
_hrn_sentinel = _load_hrn("hrn_sentinel", _SENTINEL_PATH) if _SENTINEL_PATH.is_file() else None


def _is_valid_vault_root(cand: _Path) -> bool:
    return cand.is_dir() and (
        (cand / "AGENTS.md").is_file()
        or (cand / "900.maintenance").is_dir()
        or (cand / ".obsidian").is_dir()
        or (cand / "vault-profile.json").is_file()
    )


def _resolve_vault_root() -> _Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = _os_boot.environ.get(env_key, "").strip()
        if env_val:
            cand = _Path(env_val).expanduser()
            if _is_valid_vault_root(cand):
                return cand.resolve()
    if _hrn_sentinel is not None:
        try:
            sentinel_root = _Path(_hrn_sentinel.resolve_vault_space_root(__file__))
            if _is_valid_vault_root(sentinel_root):
                return sentinel_root
        except Exception:
            pass
    for parent in _Path(__file__).resolve().parents:
        if (parent / "900.maintenance").is_dir() and (
            (parent / "AGENTS.md").is_file()
            or (parent / ".obsidian").is_dir()
            or (parent / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json").is_file()
        ):
            return parent
    return _Path(__file__).resolve().parents[3]


_VAULT_ROOT = _resolve_vault_root()
VAULT_ROOT = _VAULT_ROOT

# 부트스트랩 — file_id resolve 본체와 yaml 파서. chicken-egg 라 로컬 폴백 포함.
_hrn_ft = _load_hrn("hrn_ft", _Path(__file__).resolve().with_name(",.code-harness.file-tracker.py"))
try:
    _yaml_mod_path = _hrn_ft.resolve("0pfhjbeien")
except (KeyError, FileNotFoundError):
    _yaml_mod_path = _Path(__file__).resolve().with_name(",.code-harness.yaml.py")
_hrn_yaml = _load_hrn("hrn_yaml", _yaml_mod_path)

def _ensure_windows_ca_bundle() -> None:
    if _os_boot.name != "nt":
        return
    try:
        bundle = _Path(_tempfile.gettempdir()) / "obsidian-windows-ca-bundle.pem"
        if not bundle.exists():
            cert_blocks = []
            for store_name in ("ROOT", "CA"):
                for cert_bytes, encoding, _trust in _ssl_boot.enum_certificates(store_name):
                    if encoding != "x509_asn":
                        continue
                    b64 = _base64.encodebytes(cert_bytes).decode("ascii")
                    cert_blocks.append("-----BEGIN CERTIFICATE-----\n" + b64 + "-----END CERTIFICATE-----\n")
            if cert_blocks:
                bundle.write_text("".join(cert_blocks), encoding="ascii")
        if bundle.exists():
            _os_boot.environ.setdefault("REQUESTS_CA_BUNDLE", str(bundle))
            _os_boot.environ.setdefault("SSL_CERT_FILE", str(bundle))
            _os_boot.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", str(bundle))
    except Exception as e:
        print(f"[WARN] Failed to prepare Windows CA bundle: {e}")

_ensure_windows_ca_bundle()

_CONFIG_YAML_FIDS = {
    "config-api": "xazvx5qhki",
    "config-settings": "kdfnue1pvz",
}


def _warn_debug(msg: str) -> None:
    if _os_boot.environ.get("VAULT_VERBOSE_WARNINGS", "").strip() == "1":
        print(msg, file=sys.stderr)


def _load_config_yaml(name_key: str) -> dict:
    last_error = None
    direct_fid = _CONFIG_YAML_FIDS.get(name_key)
    candidates = ([direct_fid] if direct_fid else []) + [name_key, f"yaml-{name_key}"]
    for candidate in candidates:
        if not candidate:
            continue
        if candidate != direct_fid and not _hrn_ft._id_mod.lookup(candidate):
            continue
        try:
            path = _hrn_ft.resolve(candidate)
            text = path.read_text(encoding="utf-8")
            return _hrn_yaml.parse_frontmatter(text)
        except Exception as e:
            last_error = e

    if name_key == "config-api":
        try:
            fallback = _hrn_ft.resolve("fdnrkcnsrr")
            import re as _re_cfg
            text = fallback.read_text(encoding="utf-8")
            data = {}
            for key, value in _re_cfg.findall(r"^\s*([A-Z][A-Z0-9_]*)\s*=\s*[\"']([^\"']*)[\"']", text, _re_cfg.MULTILINE):
                normalized = key.lower()
                data[normalized] = value
                if normalized.startswith("api_key_"):
                    data[normalized[len("api_key_"):]] = value
            return data
        except Exception:
            return {}
    if name_key in {"config-settings", "config-paths"}:
        return {}
    if last_error is not None:
        _warn_debug(f"[WARN] Failed to load config '{name_key}': {last_error}")
    return {}

def _normalize_config_api(raw: dict) -> dict:
    data = dict(raw or {})
    nested = data.get("api_keys")
    parsed = {}
    if isinstance(nested, str) and nested.strip():
        try:
            parsed = _ast.literal_eval(nested)
        except (SyntaxError, ValueError):
            parsed = {}
    elif isinstance(nested, dict):
        parsed = nested

    if isinstance(parsed, dict):
        for key, value in parsed.items():
            normalized = str(key).strip().lower().replace("-", "_")
            if normalized and not data.get(normalized):
                data[normalized] = value
    return data

_config_api = _normalize_config_api(_load_config_yaml("config-api"))
_config_settings = _load_config_yaml("config-settings")

# --- harness-extra.json (P1-V 잔여 inline 외부화, 2026-04-28) ---
import json as _json_he
from pathlib import Path as _Path_he
# file_id 기반 동적 해석 (registry.id.md SSOT; 미등록/모의 볼트에서는 912-008.json 직접 폴백 후 빈 dict)
try:
    _HARNESS_EXTRA_PATH = _hrn_ft.resolve("is41yjpbaz")
    _HARNESS_EXTRA = _json_he.loads(_HARNESS_EXTRA_PATH.read_text(encoding="utf-8"))
except Exception:
    _HARNESS_EXTRA_PATH = _VAULT_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / ",.json.harness-extra.json"
    if _HARNESS_EXTRA_PATH.is_file():
        try:
            _HARNESS_EXTRA = _json_he.loads(_HARNESS_EXTRA_PATH.read_text(encoding="utf-8"))
        except Exception:
            _HARNESS_EXTRA = {}
    else:
        _HARNESS_EXTRA = {}

# --- vault-profile.json (이식성·기존 볼트 리패치 안전 폴백 프로파일, v3.0.0+) ---
_DEFAULT_VAULT_DOMAINS = {
    "inbox": "000.Inbox",
    "atlas": "100.Atlas",
    "vault": "100.Atlas",
    "docket": "200.Docket",
    "plan": "200.Docket",
    "field": "300.Field",
    "areas": "300.Field",
    "archive": "400.Archive",
    "resource": "400.Archive",
    "publish": "400.Archive/480.Publish",
    "outbox": "400.Archive/480.Publish",
    "hub": "500.Hub",
    "maintenance": "900.maintenance",
    "raw": "900.maintenance/940.llm-wiki/941.raw",
    "wiki": "900.maintenance/940.llm-wiki/942.wiki",
}
_DEFAULT_VAULT_PORTS = {
    "ollama": 11434,
    "opendecider": 8000,
    "vault_hub": 17940,
    "mission_control": 17945,
    "llm_wiki_chat": 18793,
    "ghost_bridge": 27129,
}


def load_vault_profile(vault_root: _Path_he | str | None = None) -> dict:
    """Safely load per-vault `vault-profile.json` with empty-dict fallback on missing/invalid JSON."""
    base = _Path_he(vault_root) if vault_root is not None else _VAULT_ROOT
    candidates = (
        base / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json",
        base / "vault-profile.json",
    )
    for cand in candidates:
        if not cand.is_file():
            continue
        try:
            parsed = _json_he.loads(cand.read_text(encoding="utf-8-sig"))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue
    return {}


def _merge_vault_domains(raw_domains: dict | None) -> dict[str, str]:
    merged = dict(_DEFAULT_VAULT_DOMAINS)
    if not isinstance(raw_domains, dict):
        return merged
    cleaned = {str(k): str(v) for k, v in raw_domains.items() if isinstance(v, str) and v.strip()}
    merged.update(cleaned)
    for v3_key, v2_key in (
        ("atlas", "vault"),
        ("docket", "plan"),
        ("field", "areas"),
        ("archive", "resource"),
        ("publish", "outbox"),
    ):
        if v2_key in cleaned and v3_key not in cleaned:
            merged[v3_key] = cleaned[v2_key]
        elif v3_key in cleaned and v2_key not in cleaned:
            merged[v2_key] = cleaned[v3_key]
    return merged


VAULT_PROFILE_PATH = _VAULT_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json"
VAULT_PROFILE = load_vault_profile(_VAULT_ROOT)
VAULT_RAW_MODE = str(VAULT_PROFILE.get("raw_mode") or "strict_941_raw")
VAULT_DOMAINS = _merge_vault_domains(
    VAULT_PROFILE.get("domains") if isinstance(VAULT_PROFILE.get("domains"), dict) else None
)
VAULT_PORTS = {
    **_DEFAULT_VAULT_PORTS,
    **(VAULT_PROFILE.get("ports") if isinstance(VAULT_PROFILE.get("ports"), dict) else {}),
}

import os
import re

# ------------------------------------------------------------------------------
# 1. 3-AI Combined Architecture (Harrier-OSS-v1-0.6B + LanceDB + OpenDecider-small)
# ------------------------------------------------------------------------------
# Legacy GeminiClient/GrokClient factory.py & engine.py retired on 2026-11-07.
HARRIER_EMBEDDING_MODEL = "microsoft/harrier-oss-v1-0.6b"
JINA_RERANKER_V35_MODEL = "jinaai/jina-reranker-v3.5"
TELEOCR_DOC_PARSER_MODEL = "XingChen-AGI/TeleOCR"
# [[910.codey]] - 코드 인프라
MODEL_LIFECYCLE_HARNESS_REL = "900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py"
# [[910.codey]] - 코드 인프라
TELEOCR_PARSE_SCRIPT_REL = "900.maintenance/910.codey/912.vein/912-001.py/,.py.doc.teleocr-parse.py"
LANCEDB_HYBRID_ENGINE = "lancedb-bm25-vector-1024d"
OPENDECIDER_SMALL_ENDPOINT = f"http://127.0.0.1:{int(VAULT_PORTS.get('opendecider', 8000))}/v1/systemone"

# File Stability Parameters
FILE_STABILITY_TIMEOUT = int(_config_settings.get("timeout", 10))
FILE_STABILITY_CHECK_INTERVAL = float(_config_settings.get("check_interval", 1.5))

# Vault Section Names
_section_names = _HARNESS_EXTRA.get("section_names", {})
SECTION_ANKI = _section_names.get("anki", "anki")
SECTION_SPACED_REPETITION = _section_names.get("spaced_repetition", "spaced-repetition")
SECTION_MNEMONICS = _section_names.get("mnemonics", "mnemonics")
SECTION_SOURCES = _section_names.get("sources", "sources")


# ------------------------------------------------------------------------------
# 4. Directory Paths
# ------------------------------------------------------------------------------

# 폴더 자동 탐지 — discover 모듈 (folder.discover.py file_id; 미등록/모의 볼트 시 표준 경로 폴백)
class _FallbackDiscover:
    _MAP = {
        ("910.codey", "code-harness"): "900.maintenance/910.codey/915.code-harness",
        ("910.codey", "logs"): "900.maintenance/910.codey/919.logs",
        ("910.codey", "data"): "900.maintenance/910.codey/914.data",
        ("910.codey", "vein"): "900.maintenance/910.codey/912.vein",
        ("920.prompt", "skill"): "900.maintenance/920.prompt/921.skill",
    }
    _SUB = {
        "py": "912-001.py",
        "md": "912-006.md",
        "yaml": "912-005.yaml",
        "ruskill": "921-800.ruskill",
        "wfskill": "921-400.wfskill",
        "utrskill": "921-500.utrskill",
        "txskill": "921-100.txskill",
    }

    def find(self, parent: str, key: str) -> str:
        return self._MAP.get((parent, key), f"900.maintenance/{parent}/{key}")

    def find_sub(self, base: str, key: str) -> str:
        prefix = base if base.startswith("900.maintenance/") else f"900.maintenance/{base}"
        return f"{prefix}/{self._SUB.get(key, key)}"


try:
    _disc = _load_hrn("discover", _hrn_ft.resolve("rxwg5b5556"))
except Exception:
    _disc = _FallbackDiscover()

# [[912.vein]] - 로직
SCRIPT_ROOT_REL = _disc.find_sub("910.codey/912.vein", "py")
API_KEY_DIR_REL = _disc.find("910.codey", "code-harness")
LOGS_DIR_REL = _disc.find("910.codey", "logs")
JSON_DIR_REL = _disc.find("910.codey", "data") + "/presets"
# 2026-10-24: 000.Inbox/080.factory 단계 폴더는 없다. 라이브 수집은 000.Inbox.
# v3.0.0: SSOT 규칙은 921.skill/921-800.ruskill 평탄 파일(및 921-500.utrskill).
RULE_DIR_REL = _disc.find_sub(_disc.find("920.prompt", "skill"), "ruskill")
SKILL_DIR_REL = _disc.find("920.prompt", "skill")

# 플러그인 프리셋 / system exclude / rule files (외부화 → harness-extra.json)
_preset_dirs = _HARNESS_EXTRA.get("preset_dirs", {})
PRESET_DIR_BACKGROUND = _preset_dirs.get("background", "")
PRESET_DIR_COLOR = _preset_dirs.get("color", "")
PRESET_DIR_ACCENT = _preset_dirs.get("accent", "")
PRESET_DIR_BUNDLE = _preset_dirs.get("bundle", "")

SYSTEM_EXCLUDE_FOLDERS = _HARNESS_EXTRA.get("system_exclude_folders", [])

_rule_files = _HARNESS_EXTRA.get("rule_files", {})
FILE_RULE_AREAS = _rule_files.get("areas", "")
FILE_RULE_STRUCTURE = _rule_files.get("structure", "")
# txskill — file_id 기반 동적 해석
_TXSKILL_DIR = _disc.find_sub(SKILL_DIR_REL, "txskill")
def _skill_rel(fid: str) -> str:
    try:
        return str(_hrn_ft.resolve(fid).relative_to(_VAULT_ROOT)).replace("\\", "/")
    except Exception:
        return ""
FILE_SKILL_NAMING    = _skill_rel("lcf60n0cm8")
FILE_SKILL_MNEMONICS = _skill_rel("zjvmocibg6")
FILE_SKILL_FORMULA   = _skill_rel("uthl50yqr6")

# 데이터 하위 폴더 자동 탐지
_VEIN_DIR = _disc.find("910.codey", "vein")
_DATA_DIR = _disc.find("910.codey", "data")
_MD_DIR = _disc.find_sub(_VEIN_DIR, "md")
_YAML_DIR = _disc.find_sub(_VEIN_DIR, "yaml")
FRAME_DIR_REL = _YAML_DIR

# YAML 프레임 — file_id 기반 동적 해석 (registry.id.md SSOT, 미등록 시 표준 경로 폴백)
def _frame_rel(fid: str, fallback: str = "") -> str:
    try:
        return str(_hrn_ft.resolve(fid).relative_to(_VAULT_ROOT)).replace("\\", "/")
    except Exception:
        return fallback
FRAME_YAML_CLI_REL          = _frame_rel("icd1zgdjob", f"{_YAML_DIR}/,.yaml.frame.cli.yaml")
FRAME_YAML_VAULT_SPACE_REL  = _frame_rel("97cmzcshaq", f"{_YAML_DIR}/,.yaml.frame.vault.yaml")
FRAME_YAML_RULE_REL         = _frame_rel("sx6bavm6bc", f"{_YAML_DIR}/,.yaml.frame.rule.yaml")
FRAME_YAML_TASKS_REL        = _frame_rel("bdysyrnqja", f"{_YAML_DIR}/,.yaml.frame.tasks.yaml")

# SKILL_PATHS - [AUTOMATED_UPDATE_START:SKILLS]
SKILL_IDS = {
    "GUARDIAN.gemini": "ctcyifjjrd",
    "GUARDIAN.public": "6rg38tkyav",
    "ahk.cli-keybinding-scope": "ahkcliscp0",
    "ai.collaboration": "fa5ia6g4ew",
    "anki": "u05qntrru4",
    "antigravity.llm-wiki": "agywikiwf1",
    "bat.agent.run": "dhrhwqdprb",
    "bat.plugin.graph.color": "v7fixhlvlf",
    "bat.robocopy.sync": "brtgjzzw0y",
    "bat.run.cli": "6qf6lcwksm",
    "bat.run.obsidian": "qsto96saxm",
    "bat.setup.shortcut": "1uu5iwtadl",
    "bat.task.scheduler": "ic5htbt6ig",
    "catbox": "kwsiljmjzx",
    "cheatsheet.code-table": "pd735hm3la",
    "chrome.bookmark-knowledge-codex-surgery": "chrmbkcdx1",
    "claude.ops": "gxpvrr710a",
    "claude.tasks": "2snnkzqpee",
    "cli-bat-launcher": "nffpupejlm",
    "cli-process-ime": "zq7m8pf4nt",
    "code.ref.standard": "cm9ptpzinm",
    "code.update": "lc6ogzgfak",
    "code.variable.config": "ygxrrnumnc",
    "code-harness.embedding-registry": "rnkcmntcw4",
    "code-harness.file-id-only": "lwt5tu1oav",
    "code-harness.file-tracker": "4n88mny2jg",
    "code-harness.folder": "vc8rpbuuuh",
    "code-harness.id": "lixquw6nef",
    "code-harness.mkdn": "zhhpa9bxv4",
    "code-harness.registry": "smlrnoj2aw",
    "code-harness.yaml": "td5jupo4nc",
    "codex.skill-md-yaml": "cdxsklyml1",
    "content": "vuvtf9o48f",
    "context.loading": "hza2txaeew",
    "cskill.ahk.cli-keybinding-scope": "ahkcliscp0",
    "cskill.bat.agent.run": "dhrhwqdprb",
    "cskill.bat.plugin.graph.color": "v7fixhlvlf",
    "cskill.bat.robocopy.sync": "brtgjzzw0y",
    "cskill.bat.run.cli": "6qf6lcwksm",
    "cskill.bat.run.obsidian": "qsto96saxm",
    "cskill.bat.setup.shortcut": "1uu5iwtadl",
    "cskill.bat.task.scheduler": "ic5htbt6ig",
    "cskill.chrome.bookmark-knowledge-codex-surgery": "chrmbkcdx1",
    "cskill.code-harness.embedding-registry": "rnkcmntcw4",
    "cskill.code-harness.file-id-only": "lwt5tu1oav",
    "cskill.code-harness.file-tracker": "4n88mny2jg",
    "cskill.code-harness.folder": "vc8rpbuuuh",
    "cskill.code-harness.id": "lixquw6nef",
    "cskill.code-harness.mkdn": "zhhpa9bxv4",
    "cskill.code-harness.registry": "smlrnoj2aw",
    "cskill.code-harness.yaml": "td5jupo4nc",
    "cskill.codex.skill-md-yaml": "cdxsklyml1",
    "cskill.engine.components": "3xycyps6w8",
    "cskill.git.history.recover": "cxt4gmej3k",
    "cskill.obsidian.performance.triage": "blnl1p2c73",
    "cskill.obsidian.theme-runtime.optimization": "thmrun6q2z",
    "cskill.openclaw.gcp.admin": "qhopafcdj5",
    "cskill.openclaw.servers": "pdjzddm8wi",
    "cskill.openclaw.skill.creation": "4z1c4ts6q0",
    "cskill.openclaw.troubleshooting": "v11m3ugktn",
    "cskill.pipeline.overview": "dwrvnje0kz",
    "cskill.plugin.catbox-uploader": "pzrayhrqsv",
    "cskill.plugin.cmd-flash-trace": "cmdflash01",
    "cskill.plugin.combo-input-hook": "dze1doqsgy",
    "cskill.plugin.controller-flow-machine": "5mymbrrpfd",
    "cskill.plugin.data-persistence-migration": "s2xaxeuosn",
    "cskill.plugin.external-patch": "vidcbzo09p",
    "cskill.plugin.itemview-pattern": "kh7pluyas9",
    "cskill.plugin.jest-obsidian-mock": "71pno4nrvz",
    "cskill.plugin.maintenance-filter": "uajnhjfnq8",
    "cskill.plugin.minimal-style-settings": "vksz8njdub",
    "cskill.plugin.pixel-sprite-system": "qa6bchb67x",
    "cskill.plugin.remotely-save.patch": "szidhdmaud",
    "cskill.plugin.safe-startup-mediator": "xu4jicllz0",
    "cskill.plugin.style-settings": "gg06podcmi",
    "cskill.plugin.templater.guard": "w94xahqurl",
    "cskill.py.agent.logger": "nzuvaxzczw",
    "cskill.py.base.generate": "mq4kvfy9fn",
    "cskill.py.code-harness.import": "pyulse9jom",
    "cskill.py.dbfolder-to-bases": "sd4lu87akt",
    "cskill.py.embedding.query": "2n3zbntyag",
    "cskill.py.folder.notes.create": "khcpboqueu",
    "cskill.py.folder.rename.sync": "3mvnuihv0o",
    "cskill.py.gemini.hook.shell-guard": "7ondzzbffl",
    "cskill.py.hook": "memppbjwrw",
    "cskill.py.inbox.activity-log": "b9ibikvhm3",
    "cskill.py.llm.infranodus": "gidtsf7iqh",
    "cskill.py.llm.notebooklm": "1bplfwjgib",
    "cskill.py.llm.notebooklm-artifact-extract": "qzfcxtr7p2",
    "cskill.py.llm.routing": "llmroute1",
    "cskill.py.log.session-export": "vzuurpuz3q",
    "cskill.py.maintenance": "fhpegsilfh",
    "cskill.py.mcp.antigravity": "agymcpcsk1",
    "cskill.py.mcp.grok-research": "gbdw39hgsg",
    "cskill.py.memory.create": "jgxxtcopxm",
    "cskill.py.memory.sync": "l1aqawnzhq",
    "cskill.py.mkdn.edit": "ppndtgjgn5",
    "cskill.py.mkdn.outlink": "amd5xysqyq",
    "cskill.py.newbox.convert": "fseenbofmc",
    "cskill.py.no-window-subprocess": "6sfdk71u5r",
    "cskill.py.outlink.by-embedding": "v3mulfiydi",
    "cskill.py.pdf.convert": "wvtjcdzhos",
    "cskill.py.plugin.anki-sync-suite": "3v8m2n1qka",
    "cskill.py.plugin.graph.hybrid-detector": "rr9giiishc",
    "cskill.py.plugin.settings": "5qze3ix6ed",
    "cskill.py.plugin.style.theme-bundle": "luktk4qcyh",
    "cskill.py.pomodoro-timethings": "tnwsnytfwu",
    "cskill.py.registry.fast-rebuild": "pskejzfvy8",
    "cskill.py.rename.protected-guard": "2ybalddnfh",
    "cskill.py.rename.vault": "7cemtht4hh",
    "cskill.py.rule.fix": "maostkiww5",
    "cskill.py.rule.fix.encoding": "bmbnr27smm",
    "cskill.py.rule.normalize": "iamo3lbuoo",
    "cskill.py.rule.sync": "a3jloztdxc",
    "cskill.py.sync.gdrive": "hstnhw3ueu",
    "cskill.py.sync.git": "ntkeo3uw7l",
    "cskill.py.sync.openclaw": "1ari5nytro",
    "cskill.py.sync.syncthing.stignore": "ijppflwroc",
    "cskill.py.tools": "fyojvwji0z",
    "cskill.py.txt.convert": "siekgplqw6",
    "cskill.py.variable.templates": "q2yyghinmi",
    "cskill.py.vault.cli": "yzs2occayj",
    "cskill.py.yaml": "od1jknutll",
    "cskill.py.yaml.required.check": "7womdvrndg",
    "cskill.py.youtube.playlist.auto": "lcvt4bzg4d",
    "cskill.variable.config": "ygxrrnumnc",
    "cskill.vault.audit": "8xlsjkrc6w",
    "cskill.vault.file.move": "mgwwrn5omn",
    "cskill.vault.sync": "ir2yoc8yem",
    "css.scope-discipline": "rerurcdnku",
    "debug.protocol": "tu27pzftkq",
    "elon.deletion": "c9dkpy9ztm",
    "engine.components": "3xycyps6w8",
    "factory.run": "j9mbj52w5e",
    "folder.restructure": "wqotdi8atm",
    "folder-note.convention": "z9lxxry7aw",
    "git.history.recover": "cxt4gmej3k",
    "graph.color.hybrid": "9nb14iee9t",
    "graph.color.logic": "hhlymwg3nz",
    "heading.skill": "w4xk9voptz",
    "identifier.architecture": "k1pmeguazn",
    "image.classify": "3pzhb7ijb2",
    "kakao": "y6a6upvjgv",
    "maintenance.engineering": "fhgg3dk6yt",
    "maintenance.modernize": "tvvbg5dghu",
    "maintenance.scheduler": "rdf3heajwx",
    "maintenance.update": "mcl7l4ksly",
    "markdown.formula": "uthl50yqr6",
    "mcp.usage.guard": "wvoqtxxaas",
    "memory.sync": "odic7ry7i3",
    "mkdn.clean.outlink": "i1givin5ga",
    "mkdn.wrap.outlink": "3qip2m4w15",
    "mnemonic": "zjvmocibg6",
    "mnemonic.abstract-concrete": "he1r2upsu1",
    "mnemonic.acronym": "mzd72opmrx",
    "mnemonic.causal-linking": "kye3ywwxz3",
    "mnemonic.chunking": "drmeivngd6",
    "mnemonic.dual-coding": "fgdh9taluc",
    "mnemonic.elaborative": "w4q1l5pnfk",
    "mnemonic.image-interaction": "a4vdp464ka",
    "mnemonic.keyword": "g6jgae4uud",
    "mnemonic.korean-consonant": "dzul3i1bj4",
    "mnemonic.link-story": "ko9zlwwnhb",
    "mnemonic.loci": "yfyljkg7nq",
    "mnemonic.major-system": "ihjgreum33",
    "mnemonic.method-selection": "vdyq5gqbpy",
    "mnemonic.multi-sensory": "9fhyljjgpe",
    "mnemonic.pao": "qh5nnzum9d",
    "mnemonic.peg": "ilswbz7imc",
    "mnemonic.phonetic-symbolism": "7dp2j9dase",
    "mnemonic.substitution-table": "lzmssltxra",
    "naming": "lcf60n0cm8",
    "notebooklm": "wugmwjbk0r",
    "notebooklm.audit": "gnmyzihi5r",
    "obsidian.performance.triage": "blnl1p2c73",
    "obsidian.theme-runtime.optimization": "thmrun6q2z",
    "obsidian-plugin-dev": "dajd7jivv7",
    "obsidian-plugin-lag-triage": "7pofjn4zku",
    "openclaw.gcp.admin": "qhopafcdj5",
    "openclaw.servers": "pdjzddm8wi",
    "openclaw.skill.creation": "4z1c4ts6q0",
    "openclaw.troubleshooting": "v11m3ugktn",
    "outlink.staleness": "lwhqhg9wdk",
    "pipeline.overview": "dwrvnje0kz",
    "pixel-art-sprite-pipeline": "vsrchibi01",
    "plugin.activity-graph": "mjenp2jpxv",
    "plugin.anki-sync-suite": "6y3hl2wsnz",
    "plugin.api.polyfill": "sljgfwwco7",
    "plugin.bases.dbfolder.convert": "6wsetcjf4w",
    "plugin.catbox-uploader": "pzrayhrqsv",
    "plugin.cmd-flash-trace": "cmdflash01",
    "plugin.combo-input-hook": "dze1doqsgy",
    "plugin.controller-flow-machine": "5mymbrrpfd",
    "plugin.data-persistence-migration": "s2xaxeuosn",
    "plugin.excalidraw": "kmlagyous9",
    "plugin.excalidraw.skills-sh.index": "x6ef25fe0e",
    "plugin.excalidraw.visual-study-board": "z8tq4n6vpb",
    "plugin.external-patch": "vidcbzo09p",
    "plugin.flowcharts": "ebxc5stdf4",
    "plugin.folder-notes": "vtvwti1osk",
    "plugin.grafika": "l6gaxys8p5",
    "plugin.graphviz": "tw9hoypdew",
    "plugin.itemview-pattern": "kh7pluyas9",
    "plugin.jest-obsidian-mock": "71pno4nrvz",
    "plugin.maintenance-filter": "uajnhjfnq8",
    "plugin.markmind": "6eqt6c8ebw",
    "plugin.markwhen": "xsqjuutvhw",
    "plugin.minimal-style-settings": "vksz8njdub",
    "plugin.pixel-sprite-system": "qa6bchb67x",
    "plugin.plotly": "se2nusp0no",
    "plugin.remotely-save.patch": "szidhdmaud",
    "plugin.safe-startup-mediator": "xu4jicllz0",
    "plugin.smart-connections.patch": "jzxfriccun",
    "plugin.spaced-repetition": "qaq4fc8q7h",
    "plugin.spaced-repetition.formula": "wjchiry4eq",
    "plugin.style-settings": "gg06podcmi",
    "plugin.tasknotes": "ku9znt8q4p",
    "plugin.tasks": "lniuhmkmwz",
    "plugin.templater.guard": "w94xahqurl",
    "plugin.vscode-editor": "x4c5lmct7d",
    "pptx": "pegqt7eltx",
    "pskill.GUARDIAN.gemini": "ctcyifjjrd",
    "pskill.GUARDIAN.public": "6rg38tkyav",
    "pskill.ai.collaboration": "fa5ia6g4ew",
    "pskill.claude.ops": "gxpvrr710a",
    "pskill.context.loading": "hza2txaeew",
    "pskill.debug.protocol": "tu27pzftkq",
    "pskill.elon.deletion": "c9dkpy9ztm",
    "pskill.identifier.architecture": "k1pmeguazn",
    "pskill.maintenance.engineering": "fhgg3dk6yt",
    "pskill.mcp.usage.guard": "wvoqtxxaas",
    "pskill.test.protocol": "ebrddywbvp",
    "pskill.university.beginner-principle-study": "psubps2605",
    "py.agent.logger": "nzuvaxzczw",
    "py.base.generate": "mq4kvfy9fn",
    "py.code-harness.import": "pyulse9jom",
    "py.dbfolder-to-bases": "sd4lu87akt",
    "py.embedding.query": "2n3zbntyag",
    "py.folder.notes.create": "khcpboqueu",
    "py.folder.rename.sync": "3mvnuihv0o",
    "py.gemini.hook.shell-guard": "7ondzzbffl",
    "py.hook": "memppbjwrw",
    "py.inbox.activity-log": "b9ibikvhm3",
    "py.llm.infranodus": "gidtsf7iqh",
    "py.llm.notebooklm": "1bplfwjgib",
    "py.llm.notebooklm-artifact-extract": "qzfcxtr7p2",
    "py.llm.routing": "llmroute1",
    "py.log.session-export": "vzuurpuz3q",
    "py.maintenance": "fhpegsilfh",
    "py.mcp.antigravity": "agymcpcsk1",
    "py.mcp.grok-research": "gbdw39hgsg",
    "py.memory.create": "jgxxtcopxm",
    "py.memory.sync": "l1aqawnzhq",
    "py.mkdn.edit": "ppndtgjgn5",
    "py.mkdn.outlink": "amd5xysqyq",
    "py.newbox.convert": "fseenbofmc",
    "py.no-window-subprocess": "6sfdk71u5r",
    "py.outlink.by-embedding": "v3mulfiydi",
    "py.pdf.convert": "wvtjcdzhos",
    "py.plugin.anki-sync-suite": "3v8m2n1qka",
    "py.plugin.graph.hybrid-detector": "rr9giiishc",
    "py.plugin.settings": "5qze3ix6ed",
    "py.plugin.style.theme-bundle": "luktk4qcyh",
    "py.pomodoro-timethings": "tnwsnytfwu",
    "py.registry.fast-rebuild": "pskejzfvy8",
    "py.rename.protected-guard": "2ybalddnfh",
    "py.rename.vault": "7cemtht4hh",
    "py.rule.fix": "maostkiww5",
    "py.rule.fix.encoding": "bmbnr27smm",
    "py.rule.normalize": "iamo3lbuoo",
    "py.rule.sync": "a3jloztdxc",
    "py.sync.gdrive": "hstnhw3ueu",
    "py.sync.git": "ntkeo3uw7l",
    "py.sync.openclaw": "1ari5nytro",
    "py.sync.syncthing.stignore": "ijppflwroc",
    "py.tools": "fyojvwji0z",
    "py.txt.convert": "siekgplqw6",
    "py.variable.templates": "q2yyghinmi",
    "py.vault.cli": "yzs2occayj",
    "py.yaml": "od1jknutll",
    "py.yaml.required.check": "7womdvrndg",
    "py.youtube.playlist.auto": "lcvt4bzg4d",
    "rename": "5zpcqmk8qw",
    "rule.maintenance": "cdxrm92101",
    "science.abbreviations": "pmdh5zx1hx",
    "skill.troubleshooting": "ktf6cay2rj",
    "spaced-repetition": "qaq4fc8q7h",
    "syncthing": "5u6wbnpw7z",
    "taskill.anki": "u05qntrru4",
    "taskill.catbox": "kwsiljmjzx",
    "taskill.claude.tasks": "2snnkzqpee",
    "taskill.cli-bat-launcher": "nffpupejlm",
    "taskill.cli-process-ime": "zq7m8pf4nt",
    "taskill.heading.skill": "w4xk9voptz",
    "taskill.image.classify": "3pzhb7ijb2",
    "taskill.kakao": "y6a6upvjgv",
    "taskill.notebooklm": "wugmwjbk0r",
    "taskill.notebooklm.audit": "gnmyzihi5r",
    "taskill.obsidian-plugin-dev": "dajd7jivv7",
    "taskill.plugin.anki-sync-suite": "6y3hl2wsnz",
    "taskill.plugin.excalidraw.visual-study-board": "z8tq4n6vpb",
    "taskill.plugin.folder-notes": "vtvwti1osk",
    "taskill.plugin.smart-connections.patch": "jzxfriccun",
    "taskill.plugin.vscode-editor": "x4c5lmct7d",
    "taskill.pptx": "pegqt7eltx",
    "taskill.syncthing": "5u6wbnpw7z",
    "taskill.university.exam.compression": "f3xasvvknl",
    "taskill.university.lecture-note": "o5qvo4yp5j",
    "taskill.university.photo.classification": "dflfipaqcr",
    "taskill.vault-agent-recovery": "hqjecwt9av",
    "taskill.vault-spaced-repetition": "pehk4yrluc",
    "taskill.vault.recovery-stability": "vrs9qk2mdp",
    "taskill.vsr-rpg-game": "3f8vynwvpq",
    "taskill.wfskill.authoring": "hc2z9nhaa7",
    "taskill.windows.cleanup": "gavvy9vmne",
    "taskill.windows.keyboard-modifier-stuck": "kbmodstuck",
    "test.protocol": "ebrddywbvp",
    "tool.mandate": "vr3lxsfsin",
    "tool.test": "4pikluobsi",
    "txskill.cheatsheet.code-table": "pd735hm3la",
    "txskill.code.ref.standard": "cm9ptpzinm",
    "txskill.content": "vuvtf9o48f",
    "txskill.css.scope-discipline": "rerurcdnku",
    "txskill.graph.color.hybrid": "9nb14iee9t",
    "txskill.graph.color.logic": "hhlymwg3nz",
    "txskill.markdown.formula": "uthl50yqr6",
    "txskill.mnemonic": "zjvmocibg6",
    "txskill.mnemonic.abstract-concrete": "he1r2upsu1",
    "txskill.mnemonic.acronym": "mzd72opmrx",
    "txskill.mnemonic.causal-linking": "kye3ywwxz3",
    "txskill.mnemonic.chunking": "drmeivngd6",
    "txskill.mnemonic.dual-coding": "fgdh9taluc",
    "txskill.mnemonic.elaborative": "w4q1l5pnfk",
    "txskill.mnemonic.image-interaction": "a4vdp464ka",
    "txskill.mnemonic.keyword": "g6jgae4uud",
    "txskill.mnemonic.korean-consonant": "dzul3i1bj4",
    "txskill.mnemonic.link-story": "ko9zlwwnhb",
    "txskill.mnemonic.loci": "yfyljkg7nq",
    "txskill.mnemonic.major-system": "ihjgreum33",
    "txskill.mnemonic.method-selection": "vdyq5gqbpy",
    "txskill.mnemonic.multi-sensory": "9fhyljjgpe",
    "txskill.mnemonic.pao": "qh5nnzum9d",
    "txskill.mnemonic.peg": "ilswbz7imc",
    "txskill.mnemonic.phonetic-symbolism": "7dp2j9dase",
    "txskill.mnemonic.substitution-table": "lzmssltxra",
    "txskill.naming": "lcf60n0cm8",
    "txskill.plugin.activity-graph": "mjenp2jpxv",
    "txskill.plugin.api.polyfill": "sljgfwwco7",
    "txskill.plugin.bases.dbfolder.convert": "6wsetcjf4w",
    "txskill.plugin.excalidraw": "kmlagyous9",
    "txskill.plugin.excalidraw.skills-sh.index": "x6ef25fe0e",
    "txskill.plugin.flowcharts": "ebxc5stdf4",
    "txskill.plugin.grafika": "l6gaxys8p5",
    "txskill.plugin.graphviz": "tw9hoypdew",
    "txskill.plugin.markmind": "6eqt6c8ebw",
    "txskill.plugin.markwhen": "xsqjuutvhw",
    "txskill.plugin.plotly": "se2nusp0no",
    "txskill.plugin.spaced-repetition": "qaq4fc8q7h",
    "txskill.plugin.spaced-repetition.formula": "wjchiry4eq",
    "txskill.plugin.tasknotes": "ku9znt8q4p",
    "txskill.plugin.tasks": "lniuhmkmwz",
    "txskill.science.abbreviations": "pmdh5zx1hx",
    "txskill.spaced-repetition": "qaq4fc8q7h",
    "txskill.university.exam.scope-with-understanding": "p7uyuzaeek",
    "txskill.yaml": "tffdwqdpvg",
    "university.beginner-principle-study": "psubps2605",
    "university.exam.compression": "f3xasvvknl",
    "university.exam.scope-with-understanding": "p7uyuzaeek",
    "university.lecture-note": "o5qvo4yp5j",
    "university.photo.classification": "dflfipaqcr",
    "variable.config": "ygxrrnumnc",
    "vault.audit": "8xlsjkrc6w",
    "vault.file.move": "mgwwrn5omn",
    "vault.recovery-stability": "vrs9qk2mdp",
    "vault.sync": "ir2yoc8yem",
    "vault-agent-recovery": "hqjecwt9av",
    "vault-bulk-md-transform": "gezkkwxtjp",
    "vault-spaced-repetition": "pehk4yrluc",
    "vsr-rpg-game": "3f8vynwvpq",
    "wfskill.antigravity.llm-wiki": "agywikiwf1",
    "wfskill.authoring": "hc2z9nhaa7",
    "wfskill.claude.tasks": "2snnkzqpee",
    "wfskill.code.update": "lc6ogzgfak",
    "wfskill.code.variable.config": "ygxrrnumnc",
    "wfskill.factory.run": "j9mbj52w5e",
    "wfskill.folder-note.convention": "z9lxxry7aw",
    "wfskill.folder.restructure": "wqotdi8atm",
    "wfskill.maintenance.modernize": "tvvbg5dghu",
    "wfskill.maintenance.scheduler": "rdf3heajwx",
    "wfskill.maintenance.update": "mcl7l4ksly",
    "wfskill.memory.sync": "odic7ry7i3",
    "wfskill.mkdn.clean.outlink": "i1givin5ga",
    "wfskill.mkdn.wrap.outlink": "3qip2m4w15",
    "wfskill.obsidian-plugin-lag-triage": "7pofjn4zku",
    "wfskill.outlink.staleness": "lwhqhg9wdk",
    "wfskill.pixel-art-sprite-pipeline": "vsrchibi01",
    "wfskill.rename": "5zpcqmk8qw",
    "wfskill.rule.maintenance": "cdxrm92101",
    "wfskill.skill.troubleshooting": "ktf6cay2rj",
    "wfskill.tool.mandate": "vr3lxsfsin",
    "wfskill.tool.test": "4pikluobsi",
    "wfskill.vault-bulk-md-transform": "gezkkwxtjp",
    "wfskill.yaml-bulk-fields-pipeline": "kzkvgu1aok",
    "wfskill.yaml.bulk-edit-safe": "2erjdw6pvz",
    "wfskill.yaml.frame.generator": "hituk5omho",
    "wfskill.yaml.regular-md-000-499": "l1luttun1z",
    "windows.cleanup": "gavvy9vmne",
    "windows.keyboard-modifier-stuck": "kbmodstuck",
    "yaml": "tffdwqdpvg",
    "yaml.bulk-edit-safe": "2erjdw6pvz",
    "yaml.frame.generator": "hituk5omho",
    "yaml.regular-md-000-499": "l1luttun1z",
    "yaml-bulk-fields-pipeline": "kzkvgu1aok",
}
class _LazySkillPaths(dict):
    """import 시 410+ 사설 SKILL_IDS stdout [WARN] 폭탄을 제거하고 요청 시 지연 해석한다."""

    def __init__(self, initial: dict[str, str]):
        super().__init__(initial)
        self._unresolved: set[str] = set()

    def _resolve_on_demand(self, skill_name: str) -> str | None:
        if skill_name in self._unresolved:
            return None
        fid = SKILL_IDS.get(skill_name)
        if not fid:
            return None
        try:
            fast_p = _hrn_ft._resolve_file_id_fast(fid) if hasattr(_hrn_ft, "_resolve_file_id_fast") else None
            if fast_p is not None:
                rel = fast_p.relative_to(_VAULT_ROOT).as_posix()
                super().__setitem__(skill_name, rel)
                return rel
            rel = _hrn_ft.resolve_rel(fid)
            super().__setitem__(skill_name, rel)
            return rel
        except Exception as e:
            self._unresolved.add(skill_name)
            _warn_debug(f"[WARN] SKILL_PATHS resolution failed for {skill_name} (fid: {fid}): {e}")
            return None

    def __missing__(self, key: str) -> str:
        resolved = self._resolve_on_demand(key)
        if resolved is not None:
            return resolved
        raise KeyError(key)

    def get(self, key: str, default=None):
        if super().__contains__(key):
            return super().__getitem__(key)
        resolved = self._resolve_on_demand(key)
        return resolved if resolved is not None else default


_initial_skill_paths: dict[str, str] = {}
_fast_skill_map = _hrn_ft._disk_cache_raw() if hasattr(_hrn_ft, "_disk_cache_raw") else {}
if _fast_skill_map:
    for _skill_name, _fid in SKILL_IDS.items():
        _rel = _fast_skill_map.get(_fid)
        if _rel:
            _initial_skill_paths[_skill_name] = _rel
SKILL_PATHS: dict[str, str] = _LazySkillPaths(_initial_skill_paths)
# [AUTOMATED_UPDATE_END:SKILLS]

# ------------------------------------------------------------------------------
# 5. Service Keys (ImgBB / Catbox / Syncthing)
# ------------------------------------------------------------------------------
API_KEY_IMGBB = os.environ.get("API_KEY_IMGBB") or _config_api.get("imgbb", "")
CATBOX_USERHASH = os.environ.get("CATBOX_USERHASH") or _config_api.get("catbox_userhash", "")
SYNCTHING_API_KEY = os.environ.get("SYNCTHING_API_KEY") or _config_api.get("syncthing", "")

# ------------------------------------------------------------------------------
# 6. Helper Functions
# ------------------------------------------------------------------------------

def calculate_next_heading(content):
    """Calculate the next heading number based on existing H3 headings"""
    # FILENAME_REGEX["heading_number"] 와 동일하지만, 정의 순서상 직접 참조 불가
    # (이 함수는 Section 7, FILENAME_REGEX는 Section 12에 정의)
    matches = re.findall(FILENAME_REGEX["heading_number"], content, re.MULTILINE)
    return max([int(m) for m in matches]) + 1 if matches else 1

def load_file_content(path):
    """Safely read text file content"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"[WARN] Failed to read {path}: {e}")
        return None

# ------------------------------------------------------------------------------
# 8. Category & Domain Mappings
# ------------------------------------------------------------------------------
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.prop.category.md
# [참조] 921-800.ruskill/,.ruskill.folder.name.100.atlas.md
# [참조] 921-800.ruskill/,.ruskill.folder.name.300.field.md

# ── 데이터/엔진 분리: 23 dict → 912-008.json 4 json 로드 (변수 코드 상수만 유지) ─
import json as _json
_VAULT_ROOT_FOR_DATA = _VAULT_ROOT

# JSON 데이터 file_id 매핑 (registry.id.md SSOT)
_JSON_DATA_IDS = {
    ",.json.taxonomy.json":         "dp3wsthf1n",
    ",.json.vault-categories.json": "vbz2xzwczs",
    ",.json.graph-colors.json":     "cxxo9jajx9",
    ",.json.naming-patterns.json":  "m6iscwcp0f",
}

def _load_json_data(filename: str) -> dict:
    fid = _JSON_DATA_IDS.get(filename)
    if fid:
        try:
            # file_id 기반 동적 해석
            p = _hrn_ft.resolve(fid)
            with open(p, 'r', encoding='utf-8') as f:
                return _json.load(f)
        except Exception:
            pass
    # 직접 폴백: VAULT_ROOT/900.maintenance/910.codey/912.vein/912-008.json/<filename>
    direct_candidates = (
        _VAULT_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / filename,
        _Path(__file__).resolve().parent.parent / "912.vein" / "912-008.json" / filename,
    )
    for cand in direct_candidates:
        if cand.is_file():
            try:
                with open(cand, 'r', encoding='utf-8') as f:
                    return _json.load(f)
            except Exception as e:
                _warn_debug(f"[WARN] data load 실패 {filename} ({cand}): {e}")
                return {}
    _warn_debug(f"[WARN] data load 실패 {filename} (fid={fid or 'unregistered'})")
    return {}

_TAXONOMY         = _load_json_data(",.json.taxonomy.json")
_VAULT_CATEGORIES = _load_json_data(",.json.vault-categories.json")
_GRAPH_COLORS     = _load_json_data(",.json.graph-colors.json")
_NAMING_PATTERNS  = _load_json_data(",.json.naming-patterns.json")
# 짧은 별칭 (파일 안 다른 위치에서 _VCATS / _GCOLORS / _NPATTERNS / _NAMING 로 참조)
_VCATS     = _VAULT_CATEGORIES
_GCOLORS   = _GRAPH_COLORS
_NPATTERNS = _NAMING_PATTERNS
_NAMING    = _NAMING_PATTERNS

# 110.science - 과학 4대 분류 (파일명 약어 → YAML 카테고리 변환)
SCIENTIFIC_DOMAINS = _TAXONOMY.get("SCIENTIFIC_DOMAINS", {})

# 학문 분야 약어 매핑 (Discipline Abbreviation Mapping)
# 약어 → 전체 명칭 변환 (카테고리별로 분리하여 겹침 방지)
DISCIPLINE_ABBREVIATIONS = _TAXONOMY.get("DISCIPLINE_ABBREVIATIONS", {})

# 300.Field/310.Focus - 활성 프로젝트 영역
# 키 = ,arts,,{sub-field} 또는 ,projects 등 파일명의 sub-field/category
# 088toVault에서 sub-field 기반 라우팅에 사용
AREAS_DOMAINS = _TAXONOMY.get("AREAS_DOMAINS", {})

# 파일명 category 키 → YAML category 필드 링크 변환 테이블
# [사용처] 086to087 (_build_metadata), 085to086 (파일명 검증)
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.prop.category.md
#
# 규칙:
#   - 파일명의 첫 번째 세그먼트(,category;;...)를 YAML [[링크]]로 변환
#   - 모든 Obsidian 내부 링크는 실제 존재하는 폴더/파일을 가리켜야 함
#   - 매핑 없는 키는 [[키]] 형식으로 폴백되어 깨진 링크 생성 → 반드시 여기 추가 필요
CATEGORY_MAPPING = _TAXONOMY.get("CATEGORY_MAPPING", {})

# category 키 → 태그 접두사 변환 테이블
# [사용처] 086to087 (_build_metadata) — main_tag = f"{prefix}/{resolved_cat}" 형식으로 태그 생성
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.prop.tags.md
#
# 규칙:
#   - 이 테이블에 있는 키: tags = "prefix/category" 형식 (예: arts/music)
#   - 이 테이블에 없는 키(과학 등): prefix 없이 resolved_cat 자체가 태그 prefix로 사용
#     예: n-sci → resolved_cat = 'natural-science' → tags = natural-science/physics
#   - 과학 카테고리(n-sci, f-sci, a-sci, s-sci)는 의도적으로 제외
CATEGORY_TO_TAG_PREFIX = _TAXONOMY.get("CATEGORY_TO_TAG_PREFIX", {})

# ------------------------------------------------------------------------------
# 9. Vault Category Keywords (088toVault)
# ------------------------------------------------------------------------------
# [참조] 921-800.ruskill/,.ruskill.folder.name.100.atlas.md
# [사용처] 088toVault 단계에서 파일명 파싱 후 폴더 분류
#
# 작동 방식:
#   파일명: ,n-sci,,physics;;quantum.term.md
#     ↓
#   category 추출: "n-sci"
#     ↓
#   sub-field 추출: "physics" (이중 콤마 뒤)
#     ↓
#   VAULT_CATEGORY_KEYWORDS에서 "physics" 검색
#     ↓
#   매칭: 'natural-science' 카테고리
#     ↓
#   VAULT_CATEGORY_PATHS에서 경로 조회
#     ↓
#   최종 경로: 100.Atlas\110.Science\111.Natural-science

# 각 카테고리에 속하는 키워드 리스트 (학술적 분류명 포함)
VAULT_CATEGORY_KEYWORDS = _VCATS.get("VAULT_CATEGORY_KEYWORDS", {})

# 카테고리 → Vault 경로 매핑 (Windows 경로 구분자 사용)
# [참조] 921-800.ruskill/,.ruskill.folder.name.space.md
VAULT_CATEGORY_PATHS = _VCATS.get("VAULT_CATEGORY_PATHS", {})

# 300.Field/310.Focus 우선순위 태그 (파일명에 포함되면 100.Atlas 대신 Field로 이동)
# [참조] 921-800.ruskill/,.ruskill.file.name.vault.md
#
# 작동 방식:
#   파일명: ,writing,,draft;worldbuilding.note.md
#     ↓
#   AREAS_PRIORITY_TAGS에서 키워드 검색
#     ↓
#   매칭: 300.Field/310.Focus/312.Writing
#     ↓
#   100.Atlas가 아닌 300.Field/310.Focus 하위 영역으로 이동 (우선순위!)
AREAS_PRIORITY_TAGS = _HARNESS_EXTRA.get("areas_priority_tags", {})

# ------------------------------------------------------------------------------
# 10. Tag Validation & Filtering (Spaced Repetition)
# ------------------------------------------------------------------------------
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.prop.category.md
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.prop.tags.md
# [사용처] Spaced Repetition 플러그인의 태그 유효성 검증
#
# 유효한 태그 접두사 정의 (100.Atlas 폴더 구조 기반)
VALID_TAG_PREFIXES = _VCATS.get("VALID_TAG_PREFIXES", [])

# 파일에 없더라도 data.json에 항상 유지할 태그 목록
ALWAYS_KEEP_TAGS = _VCATS.get("ALWAYS_KEEP_TAGS", [])

# ------------------------------------------------------------------------------
# 11. Graph View Color System (SSOT for v11)
# ------------------------------------------------------------------------------
# [Scenario 1] 사용자의 기준 색상 성역화 (Absolute SSOT)
GRAPH_BASE_COLORS = _GCOLORS.get("GRAPH_BASE_COLORS", {})

# [Scenario 4] 레이어 기반 명암 고정 (Deterministic Contrast)
# "진한 건 진하고, 연한 건 적당히"를 시스템적으로 강제
GRAPH_COLOR_LAYERS = _GCOLORS.get("GRAPH_COLOR_LAYERS", {})

# [Scenario 2] 결정론적 변이 폭 (Hash-based Range)
GRAPH_HUE_VARIANCE = _GCOLORS.get("GRAPH_HUE_VARIANCE", 0.0)

# ------------------------------------------------------------------------------
# 12. Naming Templates (네이밍 템플릿 SSOT)
# ------------------------------------------------------------------------------
# [참조] 921-800.ruskill/,.ruskill.file.name.vault.md
# [참조] 921-800.ruskill/,.ruskill.file.name.maintenance.md
# [참조] 921-800.ruskill/,.ruskill.file.name.cli.md
# [참조] 921-800.ruskill/,.ruskill.yaml.vault.md
#
# 모든 파일명·YAML·프롬프트 템플릿을 코드에서 불러올 수 있도록 집약.
# 사용법: config.TEMPLATES["yaml_frontmatter"].format(title=..., created_date=...)

# --- 12-1. Vault 파일명 패턴 ---
# 기호 정의:
#   ,    = 파일 시작 + category 구분
#   ,,   = 과학 sub-field 구분
#   ,,,  = 과학 sub-subfield 구분 (선택)
#   ;,   = filmo 태그 마커
#   ;    = personality 구분
#   ;;   = matter(주제) 시작 (필수!)
#   .    = matter → type 구분
#   -    = 단어 연결 (공백 대체)

FILENAME_PATTERNS = _NAMING.get("FILENAME_PATTERNS", {})

# 유효 type 값 (info 필드와 동일)
VALID_INFO_TYPES = _NAMING.get("VALID_INFO_TYPES", [])

# --- 12-2. YAML Frontmatter 템플릿 (SSOT: ,.yaml.frame.vault.yaml) ---
# 인라인 triple-quote 폐지 (2026-04-28). frame 파일이 단일 SSOT.
def _load_vault_frame():
    try:
        # file_id 기반 동적 해석
        return _hrn_ft.resolve("97cmzcshaq").read_text(encoding="utf-8")
    except Exception:
        direct = _VAULT_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-005.yaml" / ",.yaml.frame.vault.yaml"
        if direct.is_file():
            try:
                return direct.read_text(encoding="utf-8")
            except Exception:
                pass
        return ""
YAML_FRONTMATTER = _load_vault_frame()

# YAML 개별 필드 포맷
YAML_FIELD_FORMATS = _NAMING.get("YAML_FIELD_FORMATS", {})

# --- 12-3. 900.maintenance 파일명 패턴 ---
MAINTENANCE_PATTERNS = _NAMING.get("MAINTENANCE_PATTERNS", {})

# --- 12-4. 마크다운 본문 구조 ---
MARKDOWN_STRUCTURE = _NAMING.get("MARKDOWN_STRUCTURE", {})

# 문서 순서 (섹션 배치 기준)
DOCUMENT_ORDER = _NAMING.get("DOCUMENT_ORDER", [])

# --- 12-5. Spaced Repetition 포맷 ---
SR_FORMATS = _NAMING.get("SR_FORMATS", {})

# --- 12-6. Mnemonic 포맷 ---
MNEMONIC_SYMBOLS = _NAMING.get("MNEMONIC_SYMBOLS", {})

# --- 12-7. YAML 생성 상수 (format_vault_yaml / _build_metadata 사용) ---
# [참조] 915.code-harness/,.code-harness.factory.py  format_vault_yaml()
# [참조] 915.code-harness/,.code-harness.engine.py   run_086to087()._build_metadata()

_yaml_consts = _HARNESS_EXTRA.get("yaml_constants", {})
YAML_BULLET_INDENT = _yaml_consts.get("bullet_indent", "  - ")
YAML_PERSONALITY_BLOCK = _yaml_consts.get("personality_block", "")
YAML_DEFAULTS = _yaml_consts.get("defaults", {})
ALIAS_SUFFIX = _yaml_consts.get("alias_suffix", ".001")
FILMO_TAG_PREFIX = _yaml_consts.get("filmo_tag_prefix", "filmo")

# --- 12-8. 파일명 파싱 정규식 ---
# [참조] engine.py run_086to087()._parse_filename()
# [참조] factory.py validate_scientific_abbreviation()

FILENAME_REGEX = _NAMING.get("FILENAME_REGEX", {})

# --- 12-9. YAML 프레임 (912-005.yaml 프레임 파일에서 직접 로드) ---
# [SSOT] 910.codey/912.vein/912-005.yaml/,.yaml.frame.*.yaml (프레임 파일이 원본)
# 이 딕셔너리는 import 시 파일에서 자동 로드됨 → 프레임 수정 시 자동 동기화

_FRAME_FILE_MAP = {
    "vault_space": FRAME_YAML_VAULT_SPACE_REL,
    "cli":         FRAME_YAML_CLI_REL,
    "rule":        FRAME_YAML_RULE_REL,
    "tasks":       FRAME_YAML_TASKS_REL,
}

def _load_yaml_frames():
    """912-005.yaml 프레임 파일에서 직접 로드 (SSOT = frame 파일, _VAULT_ROOT 기준)"""
    _vault = str(_VAULT_ROOT)
    frames = {}
    for key, rel_path in _FRAME_FILE_MAP.items():
        if not rel_path:
            frames[key] = ""
            continue
        full_path = os.path.join(_vault, rel_path)
        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                frames[key] = f.read().strip()
        except Exception:
            frames[key] = ""
    return frames

YAML_FRAMES = _load_yaml_frames()

# --- 12-10. 마크다운 포맷팅 설정 (087to088) ---
# [참조] engine.py run_087to088() F_SETTINGS

MARKDOWN_FORMAT_SETTINGS = _NAMING.get("MARKDOWN_FORMAT_SETTINGS", {})

# --- 12-11. 통합 템플릿 딕셔너리 (단일 진입점) ---
TEMPLATES = {
    **{f"fn_{k}": v for k, v in FILENAME_PATTERNS.items()},
    **{f"mt_{k}": v for k, v in MAINTENANCE_PATTERNS.items()},
    **{f"md_{k}": v for k, v in MARKDOWN_STRUCTURE.items()},
    **{f"sr_{k}": v for k, v in SR_FORMATS.items()},
    **{f"frame_{k}": v for k, v in YAML_FRAMES.items()},
    **{f"re_{k}": v for k, v in FILENAME_REGEX.items()},
    "yaml_frontmatter": YAML_FRONTMATTER,
}

# get_step_context() moved to helper.py to avoid circular import with get_vault_root()
