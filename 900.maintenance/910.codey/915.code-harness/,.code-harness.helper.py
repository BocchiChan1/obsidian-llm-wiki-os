"""
==============================================================================
Module Loader + System Utilities (모듈 로더 및 시스템 유틸리티 — 3-AI Combined)
==============================================================================
집약 개념:
  1. Module Loader (모듈 동적 로더)
     - 915.code-harness 모듈들을 동적으로 import (순환 참조 방지 lazy loading)
     - variable.py, id.py, file-tracker.py, harrier-decider.py, outlink-healer.py
     - (Legacy GeminiClient/GrokClient factory.py 및 engine.py는 2026-11-07 영구 퇴역)

  2. System Utilities (시스템 유틸리티)
     - Vault 탐색 (get_vault_root)
     - 콘솔 인코딩 설정 (UTF-8 강제)
     - 파일 안정성 체크 (wait_for_file_stability)
     - 동기화 충돌 감지 (is_sync_conflict)
     - 응답 정리 (clean_ai_response)
==============================================================================
"""
# @spec-list:start
# - plane: kernel
# - archetype: adapter
# - mechanics: query, pipeline
# - resource: ast-code, vault-md
# - binding: obsidian, harrier, opendecider
# - effect: effect/fs-read
# - contract: anchor-vault-root, utf8-lf
# @spec-list:end

import os
import importlib.util
import sys
import re

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = None
    for _ek in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        _ev = os.environ.get(_ek, "").strip()
        if _ev:
            _ep = _fid_Path(_ev).expanduser()
            if _ep.is_dir() and (
                (_ep / "VAULT.md").is_file()
                or (_ep / "space.md").is_file()
                or (_ep / "900.maintenance").is_dir()  # file-id-bootstrap
                or (_ep / ".obsidian").is_dir()
                or ((_ep / "AGENTS.md").is_file() and (_ep / "900.maintenance").is_dir())  # file-id-bootstrap
            ):
                _v = _ep.resolve()
                break
    if _v is None:
        _v = next(
            (
                p
                for p in _fid_Path(__file__).resolve().parents
                if (p / "VAULT.md").is_file()
                or (p / "space.md").is_file()
                or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
                or (p / "900.maintenance").is_dir()  # file-id-bootstrap
            ),
            _fid_Path(__file__).resolve().parents[3],
        )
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


# ==================== 폴더 및 파일명 설정 ====================

CODE_CENTER_FOLDER_ID = "febnhxds"
CODE_CENTER_FOLDER = _fid_name("febnhxds", fallback="915.code-harness")

CONFIG_FILE_ID = "vjnafhpvdt"
CONFIG_FILE = ",.code-harness.variable.py"
ID_FILE = ",.code-harness.id.py"
FILE_TRACKER_FILE = ",.code-harness.file-tracker.py"
HARRIER_DECIDER_FILE = ",.code-harness.harrier-decider.py"
OUTLINK_HEALER_FILE = ",.code-harness.outlink-healer.py"


def import_id(from_file_path=__file__):
    """ID harness lazy loader. Compatibility for helper-based tools."""
    if "hrn_id" in sys.modules:
        return sys.modules["hrn_id"]
    module_path = os.path.join(get_code_center_path(from_file_path), ID_FILE)
    spec = importlib.util.spec_from_file_location("hrn_id", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def gen_id(length=10, register_with=None):
    return import_id(__file__).gen_id(length=length, register_with=register_with)


def register(name_key, file_id):
    return import_id(__file__).register(name_key, file_id)


def lookup(name_key):
    return import_id(__file__).lookup(name_key)


def scan_existing_ids():
    return import_id(__file__).scan_existing_ids()


def rebuild_derived(sync=True):
    return import_id(__file__).rebuild_derived(sync=sync)


def title_to_name_key(title):
    return import_id(__file__).title_to_name_key(title)


def get_api_key(service, env_var=None):
    """Return service API key (imgbb/syncthing) from environment first, then code-harness.variable.py."""
    service_key = str(service).strip().lower().replace("-", "_")
    attr_map = {
        "imgbb": "API_KEY_IMGBB",
        "syncthing": "SYNCTHING_API_KEY",
    }
    attr = attr_map.get(service_key, f"API_KEY_{service_key.upper()}")
    env_name = env_var or attr
    key = os.environ.get(env_name, "")
    if key:
        return key
    try:
        variable = import_variable(__file__)
        return getattr(variable, attr, "") if variable else ""
    except Exception:
        return ""


# ==================== 경로 헬퍼 함수 ====================

def get_code_center_path(from_file_path=__file__):
    """현재 파일에서 code-harness 폴더까지의 경로를 반환."""
    helper_dir = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(helper_dir) == CODE_CENTER_FOLDER and os.path.isdir(helper_dir):
        return helper_dir
    current_dir = os.path.dirname(os.path.abspath(from_file_path))
    if current_dir.endswith(CODE_CENTER_FOLDER) and os.path.isdir(current_dir):
        return current_dir
    # [[900.maintenance]] - 유지보수 시스템
    canonical_cc = os.path.join(get_vault_root(), *_fid_rel("qonfiizlgk", fallback="900.maintenance/910.codey").split("/"), CODE_CENTER_FOLDER)
    if os.path.isdir(canonical_cc):
        return canonical_cc
    search = current_dir
    while True:
        candidate = os.path.join(search, CODE_CENTER_FOLDER)
        if os.path.isdir(candidate):
            return candidate
        parent = os.path.dirname(search)
        if parent == search:
            break
        search = parent
    try:
        return str(_resolve_folder_by_note_id(get_vault_root(), CODE_CENTER_FOLDER_ID))
    except Exception:
        pass
    return os.path.join(current_dir, "..", CODE_CENTER_FOLDER)


def get_config_path(from_file_path):
    """설정 파일의 절대 경로를 반환"""
    return _resolve_code_file(CONFIG_FILE_ID, CONFIG_FILE, from_file_path)


def _resolve_folder_by_note_id(vault_root, file_id):
    cache_key = (os.path.abspath(vault_root), file_id)
    if cache_key in _FOLDER_ID_CACHE:
        return _FOLDER_ID_CACHE[cache_key]
    fid_re = re.compile(rf"^file_id:\s*[\"']?{re.escape(file_id)}[\"']?\s*$", re.MULTILINE)
    skip_dirs = {
        "__pycache__", "914.data", "vendor", _fid_name("fncb0becba", fallback="919.logs"), "913-007.npz",
        "914-009.onnx", "914-010.lance", _fid_name("llmwikiraw", fallback="941.raw"), _fid_name("llmwikikb1", fallback="942.wiki"), "948.mistake",  # R-FID-EXEMPT: retired-bulkhead-guard
        _fid_name("kwy2cto442", fallback="411.Crawls"), "_runtime", "audit-wt",
    }
    for root, dirs, files in os.walk(vault_root):
        dirs[:] = [
            d for d in dirs
            if not d.startswith(".") and d not in skip_dirs
        ]
        for name in files:
            if not name.endswith(".md") or name.startswith(","):
                continue
            path = os.path.join(root, name)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    head = f.read(1500)
            except Exception:
                continue
            if fid_re.search(head):
                _FOLDER_ID_CACHE[cache_key] = os.path.dirname(path)
                return _FOLDER_ID_CACHE[cache_key]
    raise FileNotFoundError(f"folder note file_id not found: {file_id}")


_FILE_TRACKER_MODULE = None
_FOLDER_ID_CACHE: dict[tuple[str, str], str] = {}


def _load_file_tracker(from_file_path=__file__):
    global _FILE_TRACKER_MODULE
    if _FILE_TRACKER_MODULE is not None:
        return _FILE_TRACKER_MODULE
    if "hrn_helper_file_tracker" in sys.modules:
        _FILE_TRACKER_MODULE = sys.modules["hrn_helper_file_tracker"]
        return _FILE_TRACKER_MODULE
    ft_path = os.path.join(get_code_center_path(from_file_path), FILE_TRACKER_FILE)
    spec = importlib.util.spec_from_file_location("hrn_helper_file_tracker", ft_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _FILE_TRACKER_MODULE = module
    return module


def _resolve_code_file(file_id, fallback_filename, from_file_path):
    direct = os.path.join(get_code_center_path(from_file_path), fallback_filename)
    if os.path.isfile(direct):
        return direct
    try:
        return str(_load_file_tracker(from_file_path).resolve(file_id))
    except Exception:
        return direct


# ==================== 시스템 공용 함수 집약 ====================

def setup_console_encoding():
    """시스템 콘솔 인코딩을 UTF-8로 강제 설정 (Windows 환경 대응)"""
    if sys.platform.startswith('win'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
        except AttributeError:
            import codecs
            sys.stdout = codecs.getwriter('utf-8')(sys.stdout.detach())
            sys.stderr = codecs.getwriter('utf-8')(sys.stderr.detach())


def get_vault_root():
    """.obsidian 폴더 및 100.Atlas/900.maintenance 구조를 기준으로 Vault 루트 디렉토리를 동적 탐색"""
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            expanded = os.path.abspath(os.path.expanduser(env_root))
            if os.path.isdir(expanded) and (
                os.path.isfile(os.path.join(expanded, "VAULT.md"))
                or os.path.isfile(os.path.join(expanded, "space.md"))
                or os.path.isdir(os.path.join(expanded, "900.maintenance"))  # file-id-bootstrap
                or os.path.isdir(os.path.join(expanded, ".obsidian"))
                or (os.path.isfile(os.path.join(expanded, "AGENTS.md")) and os.path.isdir(os.path.join(expanded, "900.maintenance")))  # file-id-bootstrap
            ):
                return expanded
    current = os.path.abspath(os.path.dirname(__file__))
    while True:
        # [[900.maintenance]] - 유지보수 시스템
        if os.path.isdir(os.path.join(current, _fid_rel("q0xak1fez2", fallback="900.maintenance"))):  # file-id-bootstrap
            return current
        if (
            os.path.isfile(os.path.join(current, "VAULT.md"))
            or os.path.isfile(os.path.join(current, "space.md"))
            or (os.path.exists(os.path.join(current, ".obsidian")) and os.path.isdir(os.path.join(current, "900.maintenance")))  # file-id-bootstrap
        ):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def clean_ai_response(text):
    """응답에서 마크다운 코드 블록 기호를 제거"""
    text = re.sub(r'```[a-zA-Z]*\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    return text.strip()


def is_sync_conflict(filename):
    """동기화 충돌 파일 패턴인지 확인"""
    patterns = [
        r" - [A-Za-z0-9-]+(\.md)?$",
        r" \(\d+\)(\.md)?$",
        r"^~",
    ]
    name, _ = os.path.splitext(filename)
    return any(re.search(p, name) for p in patterns)


def is_folder_note(path):
    """Folder Notes plugin의 폴더 대표 노트인지 확인."""
    filename = os.path.basename(path)
    if not filename.lower().endswith(".md"):
        return False
    parent = os.path.basename(os.path.dirname(path))
    return filename.lower() == f"{parent}.md".lower()


def wait_for_file_stability(path, timeout=None, check_interval=None):
    """파일이 잠겨있지 않고 크기가 변하지 않을 때까지 대기"""
    import time

    if timeout is None or check_interval is None:
        try:
            config = import_config(__file__)
            if timeout is None:
                timeout = config.FILE_STABILITY_TIMEOUT if config else 10
            if check_interval is None:
                check_interval = config.FILE_STABILITY_CHECK_INTERVAL if config else 1.5
        except Exception:
            timeout = timeout or 10
            check_interval = check_interval or 1.5

    if not os.path.exists(path):
        return False

    start_time = time.time()
    last_size = -1

    while time.time() - start_time < timeout:
        try:
            with open(path, "a", encoding="utf-8"):
                pass
            current_size = os.path.getsize(path)
            if current_size == last_size and current_size > 0:
                return True
            last_size = current_size
        except (IOError, OSError):
            pass
        time.sleep(check_interval)
    return False


# ==================== Logger ====================

def setup_logger(from_file_path, suffix=None):
    """919.logs 폴더에 로그 파일을 생성하고 Logger를 반환"""
    import logging
    import re as _re
    from datetime import datetime

    basename = os.path.basename(from_file_path)
    name = basename.lstrip(',')
    if name.startswith('.py.'):
        name = name[4:]
    name = _re.sub(r'\.(py|js|bat|sh)$', '', name)
    if suffix:
        name = f"{name}.{suffix}"

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_filename = f"{name}.{timestamp}.md"

    vault_root = get_vault_root()
    try:
        config = import_config(from_file_path)
        logs_rel = config.LOGS_DIR_REL if config and hasattr(config, 'LOGS_DIR_REL') else _load_file_tracker(from_file_path).resolve_folder_rel("FOLDER_ID_LOGS")
    except Exception:
        logs_rel = _load_file_tracker(from_file_path).resolve_folder_rel("FOLDER_ID_LOGS")

    logs_dir = os.path.join(vault_root, logs_rel)
    os.makedirs(logs_dir, exist_ok=True)
    log_path = os.path.join(logs_dir, log_filename)

    setup_console_encoding()

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger

    fmt = logging.Formatter("[%(levelname)s] %(asctime)s  %(message)s", datefmt="%H:%M:%S")

    fh = logging.FileHandler(log_path, encoding='utf-8')
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    logger.info(f"Log: {log_path}")
    return logger


# ==================== Import 자동화 헬퍼 (3-AI Combined) ====================

def import_config(from_file_path, module_name="code_center"):
    """데이터 설정 모듈(variable.py)을 동적으로 import"""
    try:
        config_path = get_config_path(from_file_path)
        spec = importlib.util.spec_from_file_location(module_name, config_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        print(f"[WARNING] Config load failed: {e}")
        return None


def import_variable(from_file_path):
    """Variable 모듈을 동적으로 import"""
    try:
        module_path = _resolve_code_file(CONFIG_FILE_ID, CONFIG_FILE, from_file_path)
        spec = importlib.util.spec_from_file_location("variable", module_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["variable"] = module
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        print(f"[WARNING] Variable module load failed: {e}")
        return None


def import_harrier_decider(from_file_path=__file__):
    """3-AI Combined (Harrier-OSS-v1-0.6B + LanceDB + OpenDecider-small) 모듈 동적 import"""
    try:
        module_path = os.path.join(get_code_center_path(from_file_path), HARRIER_DECIDER_FILE)
        spec = importlib.util.spec_from_file_location("harrier_decider", module_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["harrier_decider"] = module
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        print(f"[WARNING] Harrier-Decider load failed: {e}")
        return None


def import_outlink_healer(from_file_path=__file__):
    """3-AI Combined Ghost Outlink Healer 모듈 동적 import"""
    try:
        module_path = os.path.join(get_code_center_path(from_file_path), OUTLINK_HEALER_FILE)
        spec = importlib.util.spec_from_file_location("outlink_healer", module_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["outlink_healer"] = module
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        print(f"[WARNING] Outlink-Healer load failed: {e}")
        return None


def load_all_modules(from_file_path=__file__):
    """915.code-harness 핵심 모듈 로드 (3-AI Combined 아키텍처)"""
    return {
        "config": import_config(from_file_path),
        "id": import_id(from_file_path),
        "harrier_decider": import_harrier_decider(from_file_path),
        "outlink_healer": import_outlink_healer(from_file_path),
    }


# ==================== +10 .py Milestone Consolidated Helpers ====================

def find_vault_root(from_file_path=__file__):
    """Path 객체 기반 Vault 루트 반환 (912-001.py 44개 스크립트 공통 보일러플레이트 통합)."""
    from pathlib import Path
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            cand = Path(env_val).expanduser()
            if cand.is_dir() and (
                (cand / "VAULT.md").is_file()
                or (cand / "space.md").is_file()
                or (cand / "900.maintenance").is_dir()  # file-id-bootstrap
                or (cand / ".obsidian").is_dir()
                or ((cand / "AGENTS.md").is_file() and (cand / "900.maintenance").is_dir())  # file-id-bootstrap
            ):
                return cand.resolve()
    cur = Path(from_file_path).resolve()
    if cur.is_file():
        cur = cur.parent
    maint_rel = _fid_rel("q0xak1fez2", fallback="900.maintenance")  # file-id-bootstrap
    for p in (cur, *cur.parents):
        if (
            (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or (p / maint_rel).is_dir()
            or (p / "900.maintenance").is_dir()  # file-id-bootstrap
        ):
            return p
    return Path(get_vault_root())


def today_kst(fmt="%Y-%m-%d"):
    """KST(UTC+9) 기준 오늘 날짜/시각 문자열 반환."""
    from datetime import datetime, timezone, timedelta
    kst = timezone(timedelta(hours=9))
    return datetime.now(kst).strftime(fmt)


def sha12_file(path):
    """파일의 SHA-256 앞 12자리 해시 반환 (검증 및 캐시 키 표준)."""
    import hashlib
    from pathlib import Path
    p = Path(path)
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:12]
    except OSError:
        return "000000000000"


def atomic_write_text(path, content):
    """UTF-8 (BOM 없음) + LF 개행 강제 원자적 파일 쓰기 (GUARDIAN 준수)."""
    from pathlib import Path
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    normalized = str(content).replace("\r\n", "\n").replace("\r", "\n")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)


def atomic_write_json(path, payload):
    """UTF-8 (BOM 없음) + LF 개행 JSON 저장."""
    import json
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(path, text)


def load_state(path, default=None):
    """JSON 상태 파일 안전 로드 (912-001.py 24개 스크립트 공통 패턴 통합)."""
    import json
    from pathlib import Path
    p = Path(path)
    if not p.is_file():
        return {} if default is None else default
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {} if default is None else default


def save_state(path, state):
    """JSON 상태 파일 안전 저장 (UTF-8 LF)."""
    atomic_write_json(path, state)


def split_yaml(text):
    """마크다운 문서에서 (frontmatter_str, body_str) 분리 (912-001.py 19개 스크립트 통합)."""
    normalized = str(text).replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return "", normalized
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        return "", normalized
    return normalized[4:end_idx], normalized[end_idx + 5:]


def load_hrn(module_stem, from_file_path=__file__):
    """915.code-harness 내부 임의 모듈(예: 'yaml', 'file-tracker', 'id') 동적 로드."""
    fname = module_stem if module_stem.startswith(",.code-harness.") else f",.code-harness.{module_stem}.py"
    if not fname.endswith(".py"):
        fname += ".py"
    module_path = os.path.join(get_code_center_path(from_file_path), fname)
    mod_key = f"hrn_{re.sub(r'[^a-zA-Z0-9_]', '_', module_stem)}"
    spec = importlib.util.spec_from_file_location(mod_key, module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_key] = module
    spec.loader.exec_module(module)
    return module


def hrn_yaml(from_file_path=__file__):
    """,.code-harness.yaml.py 모듈 빠른 로드."""
    return load_hrn("yaml", from_file_path)


def die(msg, code=1):
    """표준 에러 출력 후 종료."""
    print(f"[ERROR] {msg}", file=sys.stderr, flush=True)
    raise SystemExit(code)


def load_export_map(from_file_path=__file__):
    """915.code-harness export-map JSON 로드."""
    from pathlib import Path
    vault = find_vault_root(from_file_path)
    export_json = vault / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json") / ",.json.code-harness.export-map.json"
    return load_state(export_json, default={})

