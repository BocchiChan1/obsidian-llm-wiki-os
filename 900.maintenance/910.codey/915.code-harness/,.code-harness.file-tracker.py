"""
Shared vault file and folder resolution helpers.

Exports:
  is_excluded(path, extra=None) -> bool
  iter_md_files(extra_exclude=None)
  iter_all_files(exts=None, extra_exclude=None)
  build_file_id_index() -> dict[file_id, Path]
  build_folder_index() -> dict[name_key, Path]
  resolve(key_or_id) -> Path
  resolve_folder(name_key_or_id) -> Path
  get_id(name_key) -> str
"""
# @spec-list:start
# - plane: data
# - archetype: system
# - mechanics: query
# - resource: vault-md, ast-code
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import os
import re
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _resolve_vault_root() -> Path:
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
    for p in Path(__file__).resolve().parents:
        if (
            (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((p / "900.maintenance").is_dir() and (p / "AGENTS.md").is_file())  # file-id-bootstrap
            or (p / "900.maintenance" / "910.codey").is_dir()  # file-id-bootstrap
        ):
            return p
    return Path(__file__).resolve().parents[3]


VAULT = _resolve_vault_root()

if "hrn_id" in sys.modules:
    _id_mod = sys.modules["hrn_id"]
else:
    _ID_PATH = Path(__file__).resolve().parent / ",.code-harness.id.py"
    _spec_id = spec_from_file_location("hrn_id", _ID_PATH)
    assert _spec_id is not None and _spec_id.loader is not None
    _id_mod = module_from_spec(_spec_id)
    sys.modules[_spec_id.name] = _id_mod
    _spec_id.loader.exec_module(_id_mod)

PRESERVE_DIRS = {
    "911.test",
    "933" + ".test",
    "931.tools",
    "932.tasks",
    "939.logs",
}

EXCLUDE_DIRS = {
    ".obsidian",
    ".git",
    ".claude",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "914.data",
    "_runtime",
    "audit-wt",
    "919.logs",
    "913-007.npz",
    "914-009.onnx",
    "914-010.lance",
    ".syncthing",
    ".extracted",
    ".trash",
    ".grok",
    ".makemd",
    ".vscode",
    "vault_chunks.lance",
} | PRESERVE_DIRS

FOLDER_EXCLUDE_DIRS = EXCLUDE_DIRS - PRESERVE_DIRS

_FILE_INDEX_CACHE: dict[str, Path] | None = None
_FOLDER_INDEX_CACHE: dict[str, Path] | None = None
_FOLDER_RESOLVER_MOD = None

# 디스크 영속 캐시 (file_id → vault-상대경로). VAULT 하위 919.logs 에 고정하여
# 모의 볼트 테스트 시 레포 919.logs 오염을 차단하고, 919.logs 는 EXCLUDE_DIRS 라
# build_file_id_index 의 os.walk 가 절대 들어오지 않아 인덱스 오염이 없다.
# [[919.logs]] - 실행 로그
_DISK_CACHE_PATH = VAULT / "900.maintenance" / "910.codey" / "919.logs" / ".file-id-index.cache.json"


def _load_folder_resolver():
    global _FOLDER_RESOLVER_MOD
    if _FOLDER_RESOLVER_MOD is None:
        if "hrn_folder_resolver" in sys.modules:
            _FOLDER_RESOLVER_MOD = sys.modules["hrn_folder_resolver"]
        else:
            resolver_path = Path(__file__).resolve().parent / ",.code-harness.folder-resolver.py"
            spec = spec_from_file_location("hrn_folder_resolver", resolver_path)
            assert spec is not None and spec.loader is not None
            mod = module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            _FOLDER_RESOLVER_MOD = mod
    return _FOLDER_RESOLVER_MOD


def is_excluded(path: Path, extra: set[str] | None = None) -> bool:
    excluded = EXCLUDE_DIRS | (extra or set())
    return any(part in excluded or part.startswith(".") for part in path.parts)


_CONFLICT_NAME_RE = re.compile(r" \(conflict [^/()]*\)(\.[^./]*)?$", re.IGNORECASE)


def _is_conflict_filename(name: str) -> bool:
    low = name.lower()
    return " (conflict " in low or ".sync-conflict-" in low or bool(_CONFLICT_NAME_RE.search(name))


def iter_md_files(extra_exclude: set[str] | None = None):
    excluded = EXCLUDE_DIRS | (extra_exclude or set())
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in excluded and not d.startswith(".")]
        root_path = Path(root)
        for name in files:
            if name.endswith(".md") and not _is_conflict_filename(name):
                yield root_path / name


def iter_all_files(exts: set[str] | None = None, extra_exclude: set[str] | None = None):
    excluded = EXCLUDE_DIRS | (extra_exclude or set())
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in excluded and not d.startswith(".")]
        root_path = Path(root)
        for name in files:
            if _is_conflict_filename(name):
                continue
            if exts and not any(name.lower().endswith(ext) for ext in exts):
                continue
            yield root_path / name


def _load_vault_accel():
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


_RE_YAML_FID = re.compile(r"^file_id:\s*[\"']?([A-Za-z0-9_-]{6,32})[\"']?\s*$", re.MULTILINE)
_RE_FID_TOKEN = re.compile(r"[A-Za-z0-9_-]{6,32}")


def _scan_file_id_index() -> dict[str, Path]:
    """전체 vault 를 1회 스캔하여 file_id → Path 인덱스를 빌드한다 (Rust PyO3 가속 + Python fallback)."""
    index: dict[str, Path] = {}
    effective_store = _id_mod._load_effective()
    for file_id, path in _load_code_alias_paths().items():
        index[file_id] = path

    rust_loaded = False
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "scan_file_id_index"):
        try:
            rs_map = accel.scan_file_id_index(str(VAULT))
            if isinstance(rs_map, dict) and rs_map:
                for fid, rel in rs_map.items():
                    index[str(fid)] = VAULT / str(rel)
                rust_loaded = True
        except Exception:
            rust_loaded = False

    covered_norm: set[str] = (
        {os.path.normcase(os.path.normpath(str(p))) for p in index.values()} if rust_loaded else set()
    )

    for path in iter_all_files():
        if not rust_loaded or os.path.normcase(os.path.normpath(str(path))) not in covered_norm:
            if path.suffix in (".md", ".yaml"):
                try:
                    with path.open("rb") as _fh:
                        head = _fh.read(1500).decode("utf-8", errors="ignore")
                except Exception:
                    head = ""
                match = _RE_YAML_FID.search(head)
                if match:
                    index[match.group(1)] = path

            if path.name.startswith(".file-id."):
                file_id = path.suffix[1:]
                target_name = path.name.replace(".file-id.", "").replace("." + file_id, "")
                target_path = path.parent / target_name
                if target_path.exists():
                    index[file_id] = target_path

        for name_key in _id_mod.file_name_to_name_key_candidates(path.name):
            file_id = effective_store.get(name_key) or _id_mod.lookup(name_key)
            if file_id and file_id not in index:
                index[file_id] = path
                break

    return index


_DISK_CACHE_RAW_MEM: dict[tuple[Path, Path], dict[str, str]] = {}


def _disk_cache_raw() -> dict[str, str]:
    key = (VAULT, _DISK_CACHE_PATH)
    if key in _DISK_CACHE_RAW_MEM:
        return _DISK_CACHE_RAW_MEM[key]
    data = None
    for attempt in range(3):
        try:
            data = json.loads(_DISK_CACHE_PATH.read_text(encoding="utf-8"))
            break
        except FileNotFoundError:
            return {}
        except Exception:
            if attempt < 2:
                import time as _t
                _t.sleep(0.015 * (attempt + 1))
    if not isinstance(data, dict):
        return {}
    entries = data.get("index")
    if not isinstance(entries, dict):
        return {}
    raw = {
        k: v
        for k, v in entries.items()
        if isinstance(k, str) and isinstance(v, str) and v
    }
    _DISK_CACHE_RAW_MEM[key] = raw
    return raw


def _disk_cache_load() -> dict[str, Path]:
    """디스크 영속 캐시 로드 → {file_id: Path}. 실패 시 {} (자가치유는 호출부에서 .exists()로)."""
    return {file_id: VAULT / rel for file_id, rel in _disk_cache_raw().items()}


def _disk_cache_save(index: dict[str, Path]) -> None:
    """file_id → vault-상대경로 인덱스를 919.logs 에 원자적(atomic os.replace)으로 영속화."""
    import os as _os
    import threading as _th
    import time as _t

    entries: dict[str, str] = {}
    for file_id, path in index.items():
        try:
            entries[file_id] = path.relative_to(VAULT).as_posix()
        except ValueError:
            continue  # VAULT 밖 경로는 저장하지 않음
    _DISK_CACHE_RAW_MEM[(VAULT, _DISK_CACHE_PATH)] = entries
    try:
        _DISK_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"index": entries}, ensure_ascii=False, sort_keys=True)
        tmp_path = _DISK_CACHE_PATH.with_name(f".file-id-index.cache.{_os.getpid()}.{_th.get_ident()}.tmp")
        tmp_path.write_text(payload, encoding="utf-8", newline="\n")
        for attempt in range(4):
            try:
                _os.replace(tmp_path, _DISK_CACHE_PATH)
                break
            except PermissionError:
                if attempt == 3:
                    tmp_path.unlink(missing_ok=True)
                else:
                    _t.sleep(0.015 * (attempt + 1))
    except Exception:
        pass


_CODE_ALIAS_RAW_MEM: dict[Path, dict] = {}


def _code_alias_path_for(file_id: str) -> Path | None:
    """code-alias 캐시에서 단일 file_id 의 경로만 조회 (전체 stat 회피). 미존재 경로는 None."""
    cache_path = Path(getattr(_id_mod, "CODE_ALIAS_CACHE", ""))
    if cache_path not in _CODE_ALIAS_RAW_MEM:
        if not cache_path.exists():
            _CODE_ALIAS_RAW_MEM[cache_path] = {}
        else:
            try:
                data = json.loads(cache_path.read_text(encoding="utf-8"))
                aliases = data.get("aliases", {}) if isinstance(data, dict) else {}
                _CODE_ALIAS_RAW_MEM[cache_path] = aliases if isinstance(aliases, dict) else {}
            except Exception:
                _CODE_ALIAS_RAW_MEM[cache_path] = {}
    item = _CODE_ALIAS_RAW_MEM[cache_path].get(file_id)
    if not isinstance(item, dict):
        return None
    rel = item.get("path")
    if not isinstance(rel, str) or not rel:
        return None
    path = VAULT / rel
    return path if path.exists() else None


def _resolve_file_id_fast(file_id: str) -> Path | None:
    """단일 file_id 를 풀스캔 없이 해석. 순서: 인메모리 → code-alias → 디스크 캐시.
    캐시 경로가 .exists() 일 때만 신뢰(자가치유) — 미스 시 None 반환해 호출부가 풀스캔.
    """
    if _FILE_INDEX_CACHE is not None:
        return _FILE_INDEX_CACHE.get(file_id)
    hit = _code_alias_path_for(file_id)
    if hit is not None:
        return hit
    rel = _disk_cache_raw().get(file_id)
    if rel:
        hit = VAULT / rel
        if hit.exists():
            return hit
    return None


def build_file_id_index() -> dict[str, Path]:
    global _FILE_INDEX_CACHE
    if _FILE_INDEX_CACHE is not None:
        return _FILE_INDEX_CACHE

    index = _scan_file_id_index()
    _FILE_INDEX_CACHE = index
    _disk_cache_save(index)
    return index


def _load_code_alias_paths() -> dict[str, Path]:
    cache_path = Path(getattr(_id_mod, "CODE_ALIAS_CACHE", ""))
    if not cache_path.exists():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    aliases = data.get("aliases", {})
    if not isinstance(aliases, dict):
        return {}
    out: dict[str, Path] = {}
    for file_id, item in aliases.items():
        if not isinstance(item, dict):
            continue
        rel = item.get("path")
        if not isinstance(rel, str) or not rel:
            continue
        path = VAULT / rel
        if path.exists():
            out[str(file_id)] = path
    return out


def build_folder_index() -> dict[str, Path]:
    global _FOLDER_INDEX_CACHE
    if _FOLDER_INDEX_CACHE is not None:
        return _FOLDER_INDEX_CACHE

    def _norm(value: str) -> str:
        return value.replace(".", "-").replace(",", "").replace(";", "-").lower()

    index: dict[str, Path] = {}
    for root, dirs, _files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in FOLDER_EXCLUDE_DIRS and not d.startswith(".")]
        folder_path = Path(root)
        if folder_path == VAULT:
            continue
        rel = folder_path.relative_to(VAULT)
        parts = [_norm(part) for part in rel.parts]
        last_raw = rel.parts[-1]
        full_name_key = "folder-" + "-".join(parts)
        stem_full = "folder-" + parts[-1]
        stem_no_suffix = "folder-" + _norm(last_raw.split(".", 1)[0]) if "." in last_raw else None
        index[full_name_key] = folder_path
        index.setdefault(stem_full, folder_path)
        if stem_no_suffix:
            index.setdefault(stem_no_suffix, folder_path)

    _FOLDER_INDEX_CACHE = index
    return index


def resolve(key_or_id: str) -> Path:
    if key_or_id.startswith("folder-"):
        folder_index = build_folder_index()
        if key_or_id in folder_index:
            return folder_index[key_or_id]
        file_id = _id_mod.lookup(key_or_id)
        if file_id:
            raise KeyError(f"folder name_key is registered but unresolved in vault: {key_or_id}")
        raise KeyError(f"unknown folder name_key: {key_or_id}")

    is_fid_shape = bool(_RE_FID_TOKEN.fullmatch(key_or_id))
    if is_fid_shape:
        fast_direct = _resolve_file_id_fast(key_or_id)
        if fast_direct is not None:
            return fast_direct

    looked_up = _id_mod.lookup(key_or_id)
    if looked_up is None and not is_fid_shape:
        raise KeyError(f"unresolved file id or name_key: {key_or_id}")
    file_id = looked_up or key_or_id
    fast = _resolve_file_id_fast(file_id)
    if fast is not None:
        return fast
    file_index = build_file_id_index()
    if file_id in file_index:
        return file_index[file_id]
    raise KeyError(f"unresolved file id or name_key: {key_or_id} (fid={file_id})")


def resolve_rel(key_or_id: str) -> str:
    return resolve(key_or_id).relative_to(VAULT).as_posix()


def resolve_folder(name_key_or_id: str) -> Path:
    resolver = _load_folder_resolver()
    # O(1) fast path for raw permanent folder file_id (zero full-vault walk!)
    if (
        not name_key_or_id.startswith("folder-")
        and "." not in name_key_or_id
        and "/" not in name_key_or_id
        and _RE_FID_TOKEN.fullmatch(name_key_or_id)
    ):
        try:
            return resolver.resolve(VAULT, name_key_or_id)
        except KeyError:
            pass

    folder_index = build_folder_index()
    if name_key_or_id in folder_index:
        return folder_index[name_key_or_id]

    legacy_path = resolver.legacy_path(VAULT, name_key_or_id)
    if legacy_path:
        return legacy_path
    for candidate in (
        _id_mod.lookup(name_key_or_id),
        resolver.legacy_id(VAULT, name_key_or_id),
        name_key_or_id,
    ):
        if not candidate:
            continue
        try:
            return resolver.resolve(VAULT, candidate)
        except KeyError:
            pass

    store = _id_mod._load()
    for key, value in store.items():
        if value == name_key_or_id and key.startswith("folder-") and key in folder_index:
            return folder_index[key]

    raise KeyError(f"unresolved folder name_key or file_id: {name_key_or_id}")


def resolve_folder_rel(name_key_or_id: str) -> str:
    return resolve_folder(name_key_or_id).relative_to(VAULT).as_posix()


def dir_by_id(file_id: str, *, fallback: str | None = None, vault: Path | None = None) -> Path:
    """Resolve a live vault directory strictly by its permanent folder-note file_id (O(1) cached, rename-immune).

    If the folder was renamed on disk, automatically re-scans folder notes and returns the new path.
    `fallback` is ONLY consulted as last-resort recovery when `file_id` is absent from the vault.
    """
    target_vault = vault or VAULT
    resolver = _load_folder_resolver()
    try:
        return resolver.resolve(target_vault, file_id)
    except KeyError:
        pass
    # Support flat-hub anchor notes (e.g. 500.Hub/home.md file_id -> parent directory)
    if target_vault == VAULT:
        fast = _resolve_file_id_fast(file_id)
        if fast is not None:
            return fast if fast.is_dir() else fast.parent
    if fallback:
        apply_fn = getattr(resolver, "_apply_profile_fallback", None) if resolver is not None else None
        resolved_fb = apply_fn(target_vault, file_id, fallback) if callable(apply_fn) else fallback
        return target_vault / resolved_fb
    raise KeyError(f"unresolved folder file_id: {file_id} (vault={target_vault})")


def path_by_id(file_id: str, *parts: str, fallback: str | None = None, vault: Path | None = None) -> Path:
    """Resolve a file or subfolder under a permanent folder file_id (folder-rename immune)."""
    base = dir_by_id(file_id, fallback=fallback, vault=vault)
    return base.joinpath(*parts) if parts else base


def rel_dir_by_id(file_id: str, *, fallback: str | None = None, vault: Path | None = None) -> str:
    """Return POSIX vault-relative path for a permanent folder file_id."""
    target_vault = vault or VAULT
    return dir_by_id(file_id, fallback=fallback, vault=target_vault).relative_to(target_vault).as_posix()


def folder_name_by_id(file_id: str, *, fallback: str | None = None, vault: Path | None = None) -> str:
    """Return the live leaf folder name for a permanent folder file_id."""
    rel = rel_dir_by_id(file_id, fallback=fallback, vault=vault)
    return rel.rsplit("/", 1)[-1] if rel else (fallback.rsplit("/", 1)[-1] if fallback else "")


def get_id(name_key: str) -> str:
    file_id = _id_mod.lookup(name_key)
    if not file_id:
        raise KeyError(f"unknown name_key: {name_key}")
    return file_id
