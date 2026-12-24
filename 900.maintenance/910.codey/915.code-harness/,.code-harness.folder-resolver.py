"""
Resolve folder-note file_ids to live folder paths.
"""
# @spec-list:start
# - plane: data
# - archetype: system
# - mechanics: query
# - resource: vault-md
# - binding: obsidian
# - effect: effect/fs-read
# - contract: anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import os
import re
import time
from pathlib import Path


_FID_RE = re.compile(r"^file_id:\s*[\"']?([A-Za-z0-9_-]{6,32})[\"']?\s*$", re.MULTILINE)
_RAW_FID_RE = re.compile(r"^raw_source_id:\s*[\"']?([A-Za-z0-9_-]{6,32})[\"']?\s*$", re.MULTILINE)
_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*", re.DOTALL)
_TITLE_RE = re.compile(r"^title:\s*[\"']?(.+?)[\"']?\s*$", re.MULTILINE)
_FOLDER_PATH_RE = re.compile(r"^folder_path:\s*[\"']?\[\[([^\]]+)\]\][\"']?\s*$", re.MULTILINE)
_TYPE_INLINE_RE = re.compile(r"^type:\s*[\"']?folder[\"']?\s*$", re.MULTILINE)
_TYPE_LIST_RE = re.compile(r"^type:\s*$", re.MULTILINE)
_TYPE_ITEM_RE = re.compile(r"^\s*-\s*[\"']?folder[\"']?\s*$", re.MULTILINE)
_ALIASES_LIST_RE = re.compile(r"^aliases:\s*$", re.MULTILINE)
_LIST_ITEM_VAL_RE = re.compile(r"^\s*-\s*[\"']?(.+?)[\"']?\s*$")
_FOLDER_SLUG_RE = re.compile(r"^\d{3}(?:-\d{3})?\.[A-Za-z0-9_-]+$")
_SKIP = {
    ".git",
    "__pycache__",
    ".trash",
    "node_modules",
    ".node_modules",
    ".obsidian",
    ".smart-env",
    ".space",
    ".claude",
    ".grok",
    ".makemd",
    ".vscode",
    "vault_chunks.lance",
    "localbackup",
    "audit-wt",
    "_runtime",
    "914-009.onnx",
    "914-010.lance",
    "411.Crawls",
    "480.source",
    "490.source",
    "911.test",
    "912.vein",
    "914.data",
    "919.logs",
    "939.logs",
    "948.mistake",  # R-FID-EXEMPT: retired-bulkhead-guard
    "949.logs",
    "921-900" + ".maskill",
    "999.modularize",
    "930" + ".llm-wiki",
    "910" + ".code",
    "911.logic",
    "918" + ".code-center",
    "940" + ".UI",
    "950" + ".UI",
    "951" + ".map",
    "952" + ".homepage",
}

_TRAVERSE_DESPITE_SKIP = {"411.Crawls", "911.test", "912.vein", "914.data", "919.logs", "939.logs", "949.logs"}

_cache: dict[Path, dict[str, Path]] = {}

def _skip_dir_name(name: str) -> bool:
    if name in _TRAVERSE_DESPITE_SKIP:
        return False
    return (
        name in _SKIP
        or name.startswith("921-900" + ".maskill")
        or name.startswith("999" + ".modularize")
        or name.startswith(".")
    )


LEGACY_FOLDER_IDS = {
    "FOLDER_ID_BAT_SCRIPTS": "wae1xpafyt",
    "FOLDER_ID_CODE_CENTER": "febnhxds",
    "FOLDER_ID_DATA_JSON": "poqfus22ai",
    "FOLDER_ID_DATA_MD": "iyhil0zc7n",
    "FOLDER_ID_DATA_YAML": "812bacj472",
    "FOLDER_ID_EMBEDDING": "epnk3p2mt8",
    "FOLDER_ID_PY_SCRIPTS": "jykjezukut",
    "FOLDER_ID_SKILL": "vxfigvmar0",
    "FOLDER_ID_AGENT_LOGS": "5tewnjdbnu",
    "FOLDER_ID_TASKS": "laa62tqohp",
    "FOLDER_ID_VBS_SCRIPTS": "5rcwgnucci",
}

LEGACY_FOLDER_PATHS = {
    # [[420.Visuals]] - 미디어 에셋 아카이브 (assets)
    "FOLDER_ID_ASSETS_INBOX": "400.Archive/420.Visuals/_inbox",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_LOGS": "900.maintenance/910.codey/919.logs",
    "FOLDER_ID_MAINTENANCE": "900.maintenance",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_NOTEBOOKLM": "900.maintenance/910.codey/912.vein/912-010.txt/notebooklm-bundled",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_NOTEBOOKLM_MERGED": "900.maintenance/910.codey/912.vein/912-010.txt/notebooklm-merged",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_OUTLINK": "900.maintenance/910.codey/912.vein/912-008.json",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_ORCHESTRATION": "900.maintenance/910.codey/914.data",
    # [[910.codey]] - 코드 인프라
    "FOLDER_ID_RAG": "900.maintenance/910.codey/914.data",
    # [[410.Library]] - 원본 소스 아카이브 (source)
    "FOLDER_ID_SOURCE": "400.Archive/410.Library",
    "FOLDER_ID_RESOURCE_LOG": "400.Archive/490.logs",
    # [[home|500.Hub]] - 통합 허브 대시보드 (hub)
    "FOLDER_ID_HUB": "500.Hub",
    "FOLDER_ID_UI_MAP": "500.Hub",
    "FOLDER_ID_UI_HOMEPAGE": "500.Hub",
}


def _folder_note_path(folder: Path) -> Path:
    return folder / f"{folder.name}.md"


def _read_head(note_path: Path) -> str:
    try:
        return note_path.read_text(encoding="utf-8", errors="ignore")[:4000]
    except Exception:
        return ""


def _read_folder_note_id(note_path: Path) -> str | None:
    head = _read_head(note_path)
    match = _FID_RE.search(head) or _RAW_FID_RE.search(head)
    return match.group(1) if match else None


def _frontmatter(text: str) -> str:
    match = _FRONTMATTER_RE.search(text)
    return match.group(1) if match else ""


def _has_folder_type(frontmatter: str) -> bool:
    if _TYPE_INLINE_RE.search(frontmatter):
        return True
    type_match = _TYPE_LIST_RE.search(frontmatter)
    if not type_match:
        return False
    tail = frontmatter[type_match.end():]
    for line in tail.splitlines():
        if not line.strip():
            continue
        if line.startswith(" ") or line.startswith("\t"):
            if _TYPE_ITEM_RE.match(line):
                return True
            continue
        break
    return False


def _folder_path_matches(vault: Path | None, folder: Path, value: str) -> bool:
    normalized = value.replace("\\", "/")
    if vault is not None:
        try:
            rel = folder.relative_to(vault).as_posix()
        except ValueError:
            rel = folder.as_posix()
        if rel and rel != "." and rel in normalized and normalized.rstrip("/").endswith(folder.name):
            return True
    return normalized.rstrip("/").endswith(f"/{folder.name}") or normalized.rstrip("/").endswith(folder.name)


def _has_folder_alias(frontmatter: str, folder_name: str) -> bool:
    if not _FOLDER_SLUG_RE.match(folder_name):
        return False
    alias_match = _ALIASES_LIST_RE.search(frontmatter)
    if not alias_match:
        return False
    tail = frontmatter[alias_match.end():]
    for line in tail.splitlines():
        if not line.strip():
            continue
        if line.startswith(" ") or line.startswith("\t"):
            m = _LIST_ITEM_VAL_RE.match(line)
            if m and m.group(1).strip() == folder_name:
                return True
            continue
        break
    return False


def _folder_note_score(vault: Path | None, folder: Path, note_path: Path) -> tuple[int, str | None]:
    text = _read_head(note_path)
    if not text:
        return 0, None
    frontmatter = _frontmatter(text)
    if not frontmatter:
        return 0, None

    match = _FID_RE.search(frontmatter) or _RAW_FID_RE.search(frontmatter)
    if not match:
        return 0, None

    score = 0
    if note_path.stem == folder.name:
        score += 1

    title_match = _TITLE_RE.search(frontmatter)
    if title_match and title_match.group(1).strip() == folder.name:
        score += 2
    elif _has_folder_alias(frontmatter, folder.name):
        score += 2

    folder_path_match = _FOLDER_PATH_RE.search(frontmatter)
    if folder_path_match and _folder_path_matches(vault, folder, folder_path_match.group(1).strip()):
        score += 3

    if _has_folder_type(frontmatter):
        score += 4

    return score, match.group(1)


def _find_folder_note(
    vault: Path | None, folder: Path, files: list[str] | None = None
) -> tuple[Path, str] | None:
    exact_name = f"{folder.name}.md"
    if files is not None:
        if exact_name in files:
            exact = folder / exact_name
            folder_id = _read_folder_note_id(exact)
            if folder_id:
                return exact, folder_id
        note_paths = [
            folder / fname
            for fname in sorted(files)
            if fname.endswith(".md") and not fname.startswith(",")
        ]
    else:
        exact = _folder_note_path(folder)
        if exact.is_file():
            folder_id = _read_folder_note_id(exact)
            if folder_id:
                return exact, folder_id
        note_paths = [
            p for p in sorted(folder.glob("*.md")) if not p.name.startswith(",")
        ]

    if not note_paths:
        return None

    candidates: list[tuple[int, str, Path]] = []
    for note_path in note_paths:
        score, folder_id = _folder_note_score(vault, folder, note_path)
        if score > 0 and folder_id:
            candidates.append((score, folder_id, note_path))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (-item[0], item[2].name))
    best_score, best_id, best_path = candidates[0]
    if len(candidates) > 1 and candidates[1][0] == best_score and candidates[1][1] != best_id:
        raise RuntimeError(
            f"ambiguous folder note for {folder}: {best_path.name} vs {candidates[1][2].name}"
        )
    return best_path, best_id


def _canonical_folder_rank(vault: Path, folder: Path, note_path: Path) -> int:
    score, _ = _folder_note_score(vault, folder, note_path)
    try:
        rel_parts = folder.relative_to(vault).parts
    except ValueError:
        return score - 20
    if len(rel_parts) >= 3 and rel_parts[0] == "900.maintenance":
        m_l2 = re.match(r"^9(\d)0\.", rel_parts[1])
        m_l3 = re.match(r"^9(\d)\d\.", rel_parts[2])
        if m_l2 and m_l3:
            if m_l2.group(1) == m_l3.group(1):
                score += 10
            else:
                score -= 10
    return score


_duplicates: dict[Path, list[tuple[str, Path, Path]]] = {}
_disk_cache_mem: dict[Path, dict[str, str]] = {}


def _disk_cache_file(vault: Path) -> Path | None:
    logs_dir = vault / "900.maintenance" / "910.codey" / "919.logs"
    if logs_dir.is_dir():
        return logs_dir / ".folder-id-index.cache.json"
    return None


def _save_disk_cache(vault: Path, index: dict[str, Path]) -> None:
    cfile = _disk_cache_file(vault)
    if cfile is None:
        return
    try:
        import json

        payload: dict[str, str] = {}
        for fid, fpath in index.items():
            try:
                payload[fid] = fpath.relative_to(vault).as_posix()
            except ValueError:
                continue
        _disk_cache_mem[vault] = payload
        tmp_cfile = cfile.with_suffix(f".tmp.{os.getpid()}")
        tmp_cfile.write_text(
            json.dumps({"folders": payload}, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
            newline="\n",
        )
        os.replace(tmp_cfile, cfile)
    except Exception:
        pass


def _resolve_fast_from_disk_cache(vault: Path, folder_id: str) -> Path | None:
    if vault not in _disk_cache_mem:
        cfile = _disk_cache_file(vault)
        if cfile is None or not cfile.is_file():
            _disk_cache_mem[vault] = {}
        else:
            try:
                import json

                data = json.loads(cfile.read_text(encoding="utf-8"))
                folders = data.get("folders") if isinstance(data, dict) else None
                _disk_cache_mem[vault] = folders if isinstance(folders, dict) else {}
            except Exception:
                _disk_cache_mem[vault] = {}
    rel = _disk_cache_mem.get(vault, {}).get(folder_id)
    if not rel or not isinstance(rel, str):
        return None
    cand = vault / rel
    if not cand.is_dir():
        return None
    found = _find_folder_note(vault, cand)
    if found and found[1] == folder_id:
        return cand
    return None


def build_index(vault: Path, force: bool = False) -> dict[str, Path]:
    if not force and vault in _cache:
        return _cache[vault]

    index: dict[str, Path] = {}
    ranks: dict[str, int] = {}
    dups: list[tuple[str, Path, Path]] = []
    for root, dirs, _files in os.walk(vault):
        folder = Path(root)
        if folder.name in (
            "933" + ".test",
            "911.test",
            "941.raw",
            "942.wiki",
            "919.logs",
            "939.logs",
            "948.mistake",  # R-FID-EXEMPT: retired-bulkhead-guard
            "949.logs",
        ):
            dirs[:] = []
        else:
            dirs[:] = [d for d in dirs if not _skip_dir_name(d)]
        if folder == vault:
            continue
        resolved = _find_folder_note(vault, folder, _files)
        if not resolved:
            continue
        note_path, folder_id = resolved
        rank = _canonical_folder_rank(vault, folder, note_path)
        if folder_id in index:
            prev_folder = index[folder_id]
            prev_rank = ranks[folder_id]
            if rank > prev_rank:
                dups.append((folder_id, prev_folder, folder))
                index[folder_id] = folder
                ranks[folder_id] = rank
            else:
                dups.append((folder_id, folder, prev_folder))
            continue
        index[folder_id] = folder
        ranks[folder_id] = rank

    _cache[vault] = index
    _duplicates[vault] = dups
    _save_disk_cache(vault, index)
    return index


def find_duplicate_folders(vault: Path, force: bool = False) -> list[tuple[str, Path, Path]]:
    """Return list of (folder_id, misplaced_duplicate_dir, canonical_ssot_dir) sharing the same file_id."""
    if force or vault not in _duplicates:
        build_index(vault, force=True)
    return list(_duplicates.get(vault, []))


def resolve(vault: Path, folder_id: str) -> Path:
    if vault in _cache and folder_id in _cache[vault]:
        cached_hit = _cache[vault][folder_id]
        if cached_hit.is_dir():
            found = _find_folder_note(vault, cached_hit)
            if found and found[1] == folder_id:
                return cached_hit
        # Folder was renamed/moved mid-process -> force live self-heal!
        index = build_index(vault, force=True)
        if folder_id in index:
            return index[folder_id]
    if vault not in _cache:
        fast = _resolve_fast_from_disk_cache(vault, folder_id)
        if fast is not None:
            return fast
    index = build_index(vault)
    if folder_id not in index:
        index = build_index(vault, force=True)
    if folder_id not in index:
        raise KeyError(f"unknown folder id: {folder_id} (vault={vault})")
    return index[folder_id]


def write_canonical_folder_map(vault: Path, force: bool = False) -> Path:
    """Write canonical cross-language O(1) folder file_id <-> rel_path map JSON atomically."""
    import json

    index = build_index(vault, force=force)
    id_to_path: dict[str, str] = {}
    path_to_id: dict[str, str] = {}
    for fid, fpath in sorted(index.items()):
        try:
            rel = fpath.relative_to(vault).as_posix()
        except ValueError:
            continue
        id_to_path[fid] = rel
        path_to_id[rel] = fid
    # Target 912-008.json via its own permanent file_id ("poqfus22ai")!
    json_dir = index.get("poqfus22ai") or (vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json")
    json_dir.mkdir(parents=True, exist_ok=True)
    out_path = json_dir / ",.json.folder-file-id-map.json"
    payload = {
        "schema_version": 1,
        "count": len(id_to_path),
        "id_to_path": id_to_path,
        "path_to_id": path_to_id,
    }
    tmp = out_path.with_suffix(f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, out_path)
    return out_path


def get_id(folder: Path) -> str | None:
    if not folder.is_dir():
        return None
    resolved = _find_folder_note(None, folder)
    return resolved[1] if resolved else None


def legacy_id(vault: Path, key: str) -> str | None:
    if key in LEGACY_FOLDER_IDS:
        return LEGACY_FOLDER_IDS[key]
    rel = LEGACY_FOLDER_PATHS.get(key)
    if rel:
        return get_id(vault / rel)
    if key in build_index(vault):
        return key
    return None


def legacy_path(vault: Path, key: str) -> Path | None:
    mapped_id = LEGACY_FOLDER_IDS.get(key)
    if mapped_id:
        try:
            return resolve(vault, mapped_id)
        except KeyError:
            return None
    rel = LEGACY_FOLDER_PATHS.get(key)
    if rel:
        path = vault / rel
        return path if path.exists() else None
    try:
        return resolve(vault, key)
    except KeyError:
        return None


class LegacyFolderIdMap:
    def __init__(self, vault: Path):
        self.vault = vault

    def __getitem__(self, key: str) -> str | None:
        return legacy_id(self.vault, key)


def legacy_ids(vault: Path) -> LegacyFolderIdMap:
    return LegacyFolderIdMap(vault)


_DEFAULT_VAULT_CACHED: tuple[str, str, Path] | None = None
_FAST_REL_CACHE: dict[tuple[Path, str], tuple[str, float]] = {}
_PROFILE_DOMAINS_CACHE: dict[Path, tuple[float, dict[str, str]]] = {}

_PROFILE_DOMAIN_SPECS: tuple[tuple[str, str | None, str], ...] = (
    ("raw", None, "900.maintenance/940.llm-wiki/941.raw"),
    ("wiki", None, "900.maintenance/940.llm-wiki/942.wiki"),
    ("maintenance", None, "900.maintenance"),
    ("publish", "outbox", "400.Archive/480.Publish"),
    ("inbox", None, "000.Inbox"),
    ("atlas", "vault", "100.Atlas"),
    ("docket", "plan", "200.Docket"),
    ("field", "areas", "300.Field"),
    ("archive", "resource", "400.Archive"),
    ("hub", None, "500.Hub"),
)

_FID_PROFILE_SPECS: dict[str, tuple[str, str | None, str]] = {
    "7axvmt6wzn": ("inbox", None, "000.Inbox"),
    "dttqnjmvhe": ("atlas", "vault", "100.Atlas"),
    "mtaxz5crmo": ("docket", "plan", "200.Docket"),
    "sybellfmak": ("field", "areas", "300.Field"),
    "ibfhlxj8se": ("archive", "resource", "400.Archive"),
    "zxysyas47h": ("publish", "outbox", "400.Archive/480.Publish"),
    "2qyjuircti": ("hub", None, "500.Hub"),
    "q0xak1fez2": ("maintenance", None, "900.maintenance"),
    "b1m355u6r8": ("raw", None, "900.maintenance/940.llm-wiki/941.raw"),
    "sg9mc0ekal": ("wiki", None, "900.maintenance/940.llm-wiki/942.wiki"),
}


def _load_profile_domains(vault: Path) -> dict[str, str]:
    """Load cached domain overrides from vault-profile.json if present."""
    import json

    cand: Path | None = None
    for p in (
        vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json",
        vault / "vault-profile.json",
    ):
        if p.is_file():
            cand = p
            break
    if cand is None:
        return {}
    try:
        mtime = cand.stat().st_mtime
    except OSError:
        return {}
    cached = _PROFILE_DOMAINS_CACHE.get(vault)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    domains: dict[str, str] = {}
    try:
        parsed = json.loads(cand.read_text(encoding="utf-8-sig"))
        raw = parsed.get("domains") if isinstance(parsed, dict) else None
        if isinstance(raw, dict):
            domains = {str(k): str(v).strip().strip("/") for k, v in raw.items() if isinstance(v, str) and v.strip()}
    except Exception:
        domains = {}
    _PROFILE_DOMAINS_CACHE[vault] = (mtime, domains)
    return domains


def _pick_profile_domain(domains: dict[str, str], primary: str, legacy: str | None, default_val: str) -> str:
    p_val = domains.get(primary, "")
    l_val = domains.get(legacy, "") if legacy else ""
    if p_val and p_val != default_val:
        return p_val
    if l_val and l_val != default_val:
        return l_val
    return p_val or l_val or default_val


def _apply_profile_fallback(vault: Path, file_id: str, fallback: str) -> str:
    domains = _load_profile_domains(vault)
    if not domains:
        return fallback
    norm = fallback.replace("\\", "/").strip("/")
    fid_spec = _FID_PROFILE_SPECS.get(file_id)
    if fid_spec is not None:
        picked = _pick_profile_domain(domains, *fid_spec)
        if "/" not in norm and "/" in picked:
            return picked
        if norm.lower() in {fid_spec[2].lower(), fid_spec[2].rsplit("/", 1)[-1].lower()}:
            return picked
    norm_low = norm.lower()
    for primary, legacy, canonical in _PROFILE_DOMAIN_SPECS:
        c_low = canonical.lower()
        if norm_low == c_low or norm_low.startswith(c_low + "/"):
            picked = _pick_profile_domain(domains, primary, legacy, canonical)
            return picked + norm[len(canonical):]
    return norm


def _default_vault_root() -> Path:
    global _DEFAULT_VAULT_CACHED
    env_obs = os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip()
    env_vr = os.environ.get("VAULT_ROOT", "").strip()
    if _DEFAULT_VAULT_CACHED is not None and _DEFAULT_VAULT_CACHED[0] == env_obs and _DEFAULT_VAULT_CACHED[1] == env_vr:
        return _DEFAULT_VAULT_CACHED[2]
    for env_root in (env_obs, env_vr):
        if env_root:
            ep = Path(env_root).expanduser()
            if ep.is_dir() and (
                (ep / "VAULT.md").is_file()
                or (ep / "space.md").is_file()
                or (ep / "900.maintenance").is_dir()  # file-id-bootstrap
                or (ep / ".obsidian").is_dir()
                or ((ep / "AGENTS.md").is_file() and (ep / "900.maintenance").is_dir())  # file-id-bootstrap
            ):
                resolved = ep.resolve()
                _DEFAULT_VAULT_CACHED = (env_obs, env_vr, resolved)
                return resolved
    for parent in Path(__file__).resolve().parents:
        if (
            (parent / "VAULT.md").is_file()
            or (parent / "space.md").is_file()
            or ((parent / "900.maintenance").is_dir() and (parent / ".obsidian").is_dir())  # file-id-bootstrap
            or ((parent / "AGENTS.md").is_file() and (parent / "900.maintenance").is_dir())  # file-id-bootstrap
            or (parent / "900.maintenance").is_dir()  # file-id-bootstrap
        ):
            _DEFAULT_VAULT_CACHED = (env_obs, env_vr, parent)
            return parent
    fallback_root = Path(__file__).resolve().parents[3]
    _DEFAULT_VAULT_CACHED = (env_obs, env_vr, fallback_root)
    return fallback_root


def dir_by_id(file_id: str, *, fallback: str | None = None, vault: Path | str | None = None) -> Path:
    """Zero-dependency O(1) permanent folder file_id -> live Path resolver (auto-heals on rename)."""
    default_v = _default_vault_root()
    target_vault = Path(vault) if vault is not None else default_v
    ckey = (target_vault, file_id)
    hit = _FAST_REL_CACHE.get(ckey)
    now = time.monotonic()
    if hit is not None:
        cached_rel, checked_ts = hit
        if target_vault == default_v and (now - checked_ts) < 2.0:
            return target_vault / cached_rel
        cand = target_vault / cached_rel
        if cand.is_dir():
            _FAST_REL_CACHE[ckey] = (cached_rel, now)
            return cand
        _FAST_REL_CACHE.pop(ckey, None)
    try:
        resolved = resolve(target_vault, file_id)
        try:
            _FAST_REL_CACHE[ckey] = (resolved.relative_to(target_vault).as_posix(), now)
        except ValueError:
            pass
        return resolved
    except KeyError:
        pass
    if fallback:
        return target_vault / _apply_profile_fallback(target_vault, file_id, fallback)
    raise KeyError(f"unresolved folder file_id: {file_id} (vault={target_vault})")


def path_by_id(file_id: str, *parts: str, fallback: str | None = None, vault: Path | str | None = None) -> Path:
    """Resolve a file or child path inside a folder identified by its permanent file_id."""
    base = dir_by_id(file_id, fallback=fallback, vault=vault)
    return base.joinpath(*parts) if parts else base


def rel_dir_by_id(file_id: str, *, fallback: str | None = None, vault: Path | str | None = None) -> str:
    """Return POSIX vault-relative path for a permanent folder file_id."""
    default_v = _default_vault_root()
    target_vault = Path(vault) if vault is not None else default_v
    ckey = (target_vault, file_id)
    hit = _FAST_REL_CACHE.get(ckey)
    now = time.monotonic()
    if hit is not None:
        cached_rel, checked_ts = hit
        if target_vault == default_v and (now - checked_ts) < 2.0:
            return cached_rel
        if (target_vault / cached_rel).is_dir():
            _FAST_REL_CACHE[ckey] = (cached_rel, now)
            return cached_rel
        _FAST_REL_CACHE.pop(ckey, None)
    resolved = dir_by_id(file_id, fallback=fallback, vault=target_vault)
    try:
        rel = resolved.relative_to(target_vault).as_posix()
        _FAST_REL_CACHE[ckey] = (rel, now)
        return rel
    except ValueError:
        return fallback or resolved.as_posix()


def folder_name_by_id(file_id: str, *, fallback: str | None = None, vault: Path | str | None = None) -> str:
    """Return the live leaf folder name for a permanent folder file_id (e.g. '941.raw')."""
    rel = rel_dir_by_id(file_id, fallback=fallback, vault=vault)
    return rel.rsplit("/", 1)[-1] if rel else (fallback.rsplit("/", 1)[-1] if fallback else "")
