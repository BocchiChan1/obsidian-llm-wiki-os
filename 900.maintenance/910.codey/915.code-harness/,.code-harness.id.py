"""
,.code-harness.id.py — ID 영역 단일 책임 모듈.

흡수: ,.py.id.helper.py (912-001) 의 모든 로직을 본체로 통합.
이제 912-001 의 id.helper 는 본 모듈을 호출하는 래퍼가 된다.

기능:
  gen_id(length=10, register_with=None) → str
  register(name_key, file_id) → None
  lookup(name_key) → str | None
  scan_existing_ids() → set[str]
  reset_cache() → None
  rebuild_derived() → dict[str, int]
  title_to_name_key(title) → str
  write_registry_link_audit() → dict  # list only; does not edit [[name]] links
"""
# @spec-list:start
# - plane: kernel
# - archetype: system
# - mechanics: query, command, circuit-guard
# - resource: vault-md, ast-code
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cooldown-lock, anchor-vault-root, utf8-lf
# @spec-list:end

import json
import re
import os
import shutil
import hashlib
import functools
import sys
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import unquote
from importlib.util import module_from_spec as _mfs, spec_from_file_location as _sffl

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


def _load_registry_lock():
    """Shared registry lock + atomic write helper (same file for every registry writer)."""
    if "hrn_registry_lock" in sys.modules:
        return sys.modules["hrn_registry_lock"]
    p = Path(__file__).resolve().parent / ",.code-harness.registry-lock.py"
    spec = _sffl("hrn_registry_lock", str(p))
    assert spec is not None and spec.loader is not None
    mod = _mfs(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_RL = _load_registry_lock()
registry_lock = _RL.registry_lock
RegistryLockTimeout = _RL.RegistryLockTimeout
atomic_write_text = _RL.atomic_write_text
locked_update_text = _RL.locked_update_text


def _discover_by_file_id(target_fid: str) -> Path:
    """frontmatter file_id 로 vault 전체 walk 검색. SSOT 자기 부트스트랩 (file-tracker 의존 회피).
    file-tracker 가 id.py 에 의존하므로 id.py 는 file-tracker 를 호출 못 함 (circular).
    빠른 경로: 910.codey/*.data/*.md 우선 시도 (대부분 케이스).
    """
    import os as _os
    fid_pat = re.compile(rf'^file_id:\s*[\"\']?{re.escape(target_fid)}[\"\']?\s*$', re.MULTILINE)
    EXCL = {".obsidian", ".git", ".claude", ".smart-env", "node_modules", ".node_modules",
            "__pycache__", _fid_name("fncb0becba", fallback="919.logs"), "913-007.npz", "914-009.onnx", "914-010.lance", ".syncthing", ".extracted",
            ".trash", ".grok", ".makemd", ".vscode", "vault_chunks.lance"}

    # 1) 빠른 경로 — 910.codey/*.data/*.md 직접 시도
    code_root = VAULT / _fid_rel("qonfiizlgk", fallback="900.maintenance/910.codey")
    if code_root.is_dir():
        for sub in sorted(code_root.iterdir()):
            if not sub.is_dir() or not (sub.name.endswith(".vein") or sub.name.endswith(".data")):
                continue
            for md_sub in sorted(sub.iterdir()):
                if not md_sub.is_dir() or not md_sub.name.endswith(".md"):
                    continue
                for cand in md_sub.glob("*.md"):
                    try:
                        head = cand.read_text(encoding="utf-8", errors="ignore")[:1500]
                    except Exception:
                        continue
                    if fid_pat.search(head):
                        return cand

    # 2) 폴백 — vault 전체 walk
    for root, dirs, files in _os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in EXCL and not d.startswith(".")]
        for f in files:
            if not (f.endswith(".md") or f.endswith(".yaml")):
                continue
            p = Path(root) / f
            try:
                head = p.read_text(encoding="utf-8", errors="ignore")[:1500]
            except Exception:
                continue
            if fid_pat.search(head):
                return p
    raise FileNotFoundError(f"file_id 미발견: {target_fid}")


# registry.id.md SSOT — file_id 로 자기 자신 위치 검색
try:
    MD_REGISTRY = _discover_by_file_id("idreg00001")
except FileNotFoundError:
    MD_REGISTRY = VAULT / _fid_rel("qonfiizlgk", fallback="900.maintenance/910.codey") / "912.vein" / "912-006.md" / ",.md.registry.id.md"


def _discover_registry_target(target_fid: str) -> Path:
    """Resolve a registry row target by file_id without hardcoded vault paths."""
    row_re = re.compile(
        rf"^\|\s*`{re.escape(target_fid)}`\s*\|\s*(.+?)\s*\|",
        re.MULTILINE,
    )
    if not MD_REGISTRY.is_file():
        raise FileNotFoundError(f"registry file missing: {MD_REGISTRY}")
    match = row_re.search(MD_REGISTRY.read_text(encoding="utf-8", errors="ignore"))
    if not match:
        raise FileNotFoundError(f"registry row not found for file_id: {target_fid}")
    col2 = match.group(1).strip()
    outlink = re.search(r"\[\[([^\]|#^]+)(?:[\]|#^].*)?\]\]", col2)
    if outlink:
        target = outlink.group(1).strip()
    elif col2.startswith("@"):
        target = col2.lstrip("@").strip()
    else:
        target = col2
    direct = VAULT / target
    if direct.exists():
        return direct
    name = target.replace("\\", "/").split("/")[-1]
    vein_root = VAULT / _fid_rel("ul8cmvivbi", fallback="900.maintenance/910.codey/912.vein")
    if vein_root.is_dir():
        for sub in sorted(vein_root.iterdir()):
            if sub.is_dir():
                cand = sub / name
                if cand.is_file():
                    return cand
    excl = {
        ".obsidian", ".git", ".claude", ".smart-env", "node_modules", ".node_modules",
        "__pycache__", "914.data", _fid_name("fncb0becba", fallback="919.logs"), _fid_name("epnk3p2mt8", fallback="912-011.npz"), "913-007.npz", "914-009.onnx", "914-010.lance", ".syncthing", ".extracted",
        ".trash", ".grok", ".makemd", ".vscode", "vault_chunks.lance",
        _fid_name("wgw68p7akm", fallback="911.test"), "933" + ".test", "931.tools", _fid_name("laa62tqohp", fallback="932.tasks"),
        _fid_name("5tewnjdbnu", fallback="939.logs"),
    }
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in excl and not d.startswith(".")]
        if name in files:
            return Path(root) / name
    raise FileNotFoundError(f"registry target not found for file_id: {target_fid} ({target})")


try:
    CODE_ALIAS_CACHE = _discover_registry_target("sptsmurud6")
except FileNotFoundError:
    try:
        CODE_ALIAS_CACHE = _discover_registry_target("yvhh9inxzj")
    except FileNotFoundError:
        CODE_ALIAS_CACHE = VAULT / _fid_rel("poqfus22ai", fallback="900.maintenance/910.codey/912.vein/912-008.json") / ",.json.registry.code-aliases.json"

# === ID 카테고리 prefix ===
SKILL_PREFIXES = ("cskill-", "wfskill-", "taskill-", "txskill-", "pskill-")
CODE_PREFIXES = ("py-", "bat-", "vbs-", "dv-", "tmpl-", "js-", "ts-",
                 "sh-", "ps1-", "json-", "yaml-", "yml-", "html-", "css-",
                 "code-",)
RULE_PREFIXES = ("rule-",)
MEMORY_PREFIXES = ("memory-",)
AGENT_PREFIXES = ("apology-", "report-", "log-", "tasks-")
SOURCE_SECTION_CATEGORIES = {
    "rule", "skill", "code", "memory", "agent", "file", "config",
    "folder", "folder-note",
}
CODE_FILE_SUFFIXES = {
    ".py", ".bat", ".vbs", ".ps1", ".js", ".ts", ".sh",
    ".json", ".yaml", ".yml", ".xml", ".html", ".css", ".md",
}

_CACHE: dict[str, str] | None = None
_FOLDER_OUTLINK_CANDIDATES: dict[str, list[str]] | None = None
_FOLDER_OUTLINK_CURSOR: dict[str, int] = {}
_FRONTMATTER_KEY_BY_FID: dict[str, str] | None = None

OUTLINK_RE = re.compile(r"\[\[([^\]|#^]+)(?:[\]|#^].*)?\]\]")

PRESERVE_DIRS = {
    _fid_name("wgw68p7akm", fallback="911.test"), "933" + ".test", "931.tools", _fid_name("laa62tqohp", fallback="932.tasks"),
    _fid_name("5tewnjdbnu", fallback="939.logs"),
}

TECH_EXCLUDE_DIRS = {
    ".obsidian", ".git", ".claude", ".smart-env", "node_modules", ".node_modules",
    "__pycache__", "target", "audit-wt", "914.data", _fid_name("fncb0becba", fallback="919.logs"), _fid_name("epnk3p2mt8", fallback="912-011.npz"), "913-007.npz", "914-009.onnx", "914-010.lance", ".syncthing", ".extracted",
    ".trash", ".grok", ".makemd", ".vscode", "vault_chunks.lance",
}

SYNC_EXCLUDE_DIRS = TECH_EXCLUDE_DIRS | PRESERVE_DIRS
# 2026-10-30 Builder (registry same-title fix): sync_vault registers every frontmatter
# file_id the file-id dedupe scan sees. 932.tasks notes carry real ids (read-only here).
SYNC_VAULT_ID_EXCLUDE_DIRS = SYNC_EXCLUDE_DIRS - {_fid_name("laa62tqohp", fallback="932.tasks")}
# Frontmatter id as written by notes: also hyphen/underscore/short ids (152work, nte-zero001).
_FM_FILE_ID_ANY_RE = re.compile(r"^file_id:[ \t]*[\"']?([A-Za-z0-9][A-Za-z0-9_.-]{2,63})[\"']?[ \t]*$", re.MULTILINE)
_FM_FILE_ID_NARROW_RE = re.compile(r"[a-z0-9]{8,32}")
_NUMBERED_DIR_RE = re.compile(r"^\d{3}-\d{3}\.")


def _excluded_dir_folder_notes(rp: Path, all_dirs: list[str], kept: list[str]) -> list[tuple[str, Path]]:
    """Folder notes (<d>/<d>.md) of numbered vault dirs pruned as tech data (913-007.npz ...).
    The dir itself is not walked; only its folder note is read."""
    out = []
    for d in all_dirs:
        if d in kept or not _NUMBERED_DIR_RE.match(d):
            continue
        note = rp / d / f"{d}.md"
        if note.is_file():
            out.append((note.name, note))
    return out

PATH_REGISTRY_EXCLUDE_DIRS = {
    ".git", ".claude", ".smart-env", "node_modules", ".node_modules",
    "__pycache__", "target", "audit-wt", _fid_name("fncb0becba", fallback="919.logs"), "931.tools", _fid_name("5tewnjdbnu", fallback="939.logs"),
    "913-007.npz", "914-009.onnx", "914-010.lance", ".syncthing", ".extracted",
    ".trash", ".grok", ".makemd", ".vscode", "vault_chunks.lance",
}
# vault-relative dirs (posix, lower-case compare) pruned from the path registry with everything below.
# 911.test/s42-4-fixture: test fixture copies (fake fx42a* file_ids), never real notes. 2026-10-22 Builder.
PATH_REGISTRY_EXCLUDE_REL_DIRS = {
    # [[911.test]] - 테스트 스테이징
    (_fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test") + "/s42-4-fixture"),
    # [[910.codey]] - 코드 인프라
    (_fid_rel("ul8cmvivbi", fallback="900.maintenance/910.codey/912.vein") + "/s42-4-fixture"),
}
PATH_REGISTRY_EXCLUDE_FILE_NAMES = {"desktop.ini", "Thumbs.db", ".DS_Store"}
PATH_REGISTRY_EXCLUDE_FILE_SUFFIXES = {".pyc"}


def reset_cache() -> None:
    global _CACHE, _FOLDER_OUTLINK_CANDIDATES, _FOLDER_OUTLINK_CURSOR, _FRONTMATTER_KEY_BY_FID
    _CACHE = None
    _FOLDER_OUTLINK_CANDIDATES = None
    _FOLDER_OUTLINK_CURSOR = {}
    _FRONTMATTER_KEY_BY_FID = None


def _registry_rmw(fn):
    """Read-modify-write under the shared registry lock.
    The outermost entry drops _CACHE so the store is re-read from disk; a cache
    loaded before another process wrote would save stale rows (lost update)."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        global _CACHE
        with registry_lock():
            if _RL.lock_depth() == 1:
                _CACHE = None
            return fn(*args, **kwargs)
    return wrapper


def _put_registry_key(store: dict[str, str], name_key: str, file_id: str) -> None:
    if name_key not in store or store[name_key] == file_id:
        store[name_key] = file_id
        return
    # A file-path key is one path. A second id on the same key was re-minted
    # with token_urlsafe on the next rebuild. Keep the first id.
    if name_key.startswith("file-path-"):
        return
    store[f"{name_key}-{file_id}"] = file_id


def _load() -> dict[str, str]:
    """master MD (registry.id.md) 로드 및 파싱."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    _CACHE = {}
    _reset_folder_outlink_resolution()
    if not MD_REGISTRY.exists():
        return _CACHE
    
    text = MD_REGISTRY.read_text(encoding="utf-8")
    category = ""
    for line in text.splitlines():
        sm = re.match(r"^###\s+\d+\.\s+([a-z][a-z\- ]*[a-z])\s+\(\d+\)", line)
        if sm:
            parsed_category = sm.group(1).replace(" ", "-")
            category = parsed_category if parsed_category in SOURCE_SECTION_CATEGORIES else ""
            continue
        if category and line.startswith("| `"):
            parsed = parse_registry_row(line, category)
            if parsed:
                name_key, file_id, _outlink = parsed
                _put_registry_key(_CACHE, name_key, file_id)
    return _CACHE


def _split_registry_table_row(line: str) -> list[str] | None:
    text = line.strip()
    if not (text.startswith("|") and text.endswith("|")):
        return None
    cells: list[str] = []
    cur: list[str] = []
    escape = False
    for ch in text[1:-1]:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if ch == "\\":
            cur.append(ch)
            escape = True
            continue
        if ch == "|":
            cells.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


def parse_registry_row(line: str, category: str = "") -> tuple[str, str, str] | None:
    """Parse registry rows in the 2-column or 3-column display form.

    Returns (derived_key, file_id, outlink_cell).
    """
    cells = _split_registry_table_row(line)
    if cells and len(cells) >= 2:
        id_match = re.match(r"^`([^`]+)`$", cells[0])
        if not id_match:
            return None
        file_id, outlink_cell = id_match.group(1), cells[1].strip()
        if category in ("folder", "folder note", "folder-note"):
            # outlink 기반 우선 (vault walk 회피). 매 행 folder_key_from_file_id 호출 시 O(N²) 회귀.
            derived_key = _folder_key_from_registry_outlink(outlink_cell)
            if derived_key and not derived_key.startswith("folder-"):
                derived_key = f"folder-{derived_key}"
        else:
            derived_key = (
                _file_path_key_from_registry_outlink(outlink_cell)
                if category == "file"
                else None
            )
            derived_key = derived_key or _frontmatter_key_from_file_id(file_id) or registry_key_from_outlink(outlink_cell)
        if not derived_key:
            derived_key = f"{category or 'registry'}-{file_id}"
        return derived_key, file_id, outlink_cell
    return None


def registry_outlink_target(cell: str) -> str | None:
    """Registry third-column outlink cell -> bare target, if present."""
    match = OUTLINK_RE.search(cell.strip())
    if not match:
        return None
    target = _decode_registry_link_target(match.group(1).strip())
    if target.lower().endswith(".md"):
        target = target[:-3]
    return target


def registry_key_from_outlink(cell: str) -> str | None:
    """Registry outlink cell -> current filename-derived lookup key."""
    target = registry_outlink_target(cell)
    if not target:
        return None
    name = target.replace("\\", "/").split("/")[-1]
    logical = _registry_outlink_logical_name(name)
    return title_to_name_key(logical) if logical else None


def _registry_rel(path: Path) -> str:
    return path.relative_to(VAULT).as_posix()


def _encode_registry_link_target(target: str) -> str:
    return (
        target.replace("%", "%25")
        .replace("|", "%7C")
        .replace("[", "%5B")
        .replace("]", "%5D")
        .replace("#", "%23")
        .replace("^", "%5E")
    )


def _decode_registry_link_target(target: str) -> str:
    return unquote(target)


def _registry_path_slug(rel_path: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", rel_path.lower()).strip("-")
    return slug[:80].strip("-") or "path"


def _registry_path_digest(rel_path: str) -> str:
    return hashlib.sha1(rel_path.encode("utf-8"), usedforsecurity=False).hexdigest()[:10]


def _stable_registry_id(rel_path: str, existing: set[str]) -> str:
    """Same path always gets the same unused 10-char id. Rebuilds must not mint a new one."""
    digest = hashlib.sha1(rel_path.encode("utf-8"), usedforsecurity=False).hexdigest()
    for start in range(0, len(digest) - 9):
        cand = digest[start:start + 10]
        if cand not in existing:
            existing.add(cand)
            return cand
    for n in range(2, 50):
        cand = hashlib.sha1(f"{rel_path}\n{n}".encode("utf-8"), usedforsecurity=False).hexdigest()[:10]
        if cand not in existing:
            existing.add(cand)
            return cand
    raise RuntimeError(f"stable id exhausted for {rel_path}")


def _file_path_name_key(path: Path) -> str:
    rel = _registry_rel(path)
    return f"file-path-{_registry_path_slug(rel)}-{_registry_path_digest(rel)}"


def _registry_file_from_outlink(cell: str) -> Path | None:
    match = OUTLINK_RE.search(cell.strip())
    if not match:
        return None
    target = _decode_registry_link_target(match.group(1).strip()).replace("\\", "/").strip("/")
    if not target:
        return None
    if ".." in Path(target).parts:
        return None
    path = VAULT.joinpath(*Path(target).parts)
    try:
        # absolute() does not follow symlinks. resolve() sent .codegraph outside
        # the vault, the file-path key was lost, and the next rebuild minted a new id.
        path.absolute().relative_to(VAULT.absolute())
    except ValueError:
        return None
    return path if path.is_file() else None


def _file_path_key_from_registry_outlink(cell: str) -> str | None:
    path = _registry_file_from_outlink(cell)
    return _file_path_name_key(path) if path else None


def _registry_outlink_logical_name(name: str) -> str:
    """Bare outlink target -> logical filename used for registry key derivation."""
    suffix = Path(name).suffix.lower()
    stem_prefix = name.lstrip(",").lstrip(".").split(".", 1)[0].lower()
    semantic_prefixes = {
        "cskill", "wfskill", "taskill", "txskill", "pskill",
        "rule", "memory", "apology", "report", "log", "tasks", "baking",
    }
    if suffix in CODE_FILE_SUFFIXES and stem_prefix not in semantic_prefixes:
        return name[: -len(suffix)]
    if name.lower().endswith(".md"):
        return name[:-3]
    return name


def _folder_name_key(folder: Path) -> str:
    rel = folder.relative_to(VAULT)
    if str(rel) == ".":
        return "folder-root-vault"
    parts = [p.replace(".", "-").replace(",", "").replace(";", "-").lower() for p in rel.parts]
    return "folder-" + "-".join(parts)


def _is_registry_dir(name: str, parent: Path | None = None) -> bool:
    if name in PATH_REGISTRY_EXCLUDE_DIRS:
        return False
    if parent is not None and PATH_REGISTRY_EXCLUDE_REL_DIRS:
        try:
            rel = (Path(parent) / name).relative_to(VAULT).as_posix().lower()
        except ValueError:
            return True
        if rel in {d.lower() for d in PATH_REGISTRY_EXCLUDE_REL_DIRS}:
            return False
    return True


def _is_registry_file(path: Path) -> bool:
    if path.name in PATH_REGISTRY_EXCLUDE_FILE_NAMES:
        return False
    if path.suffix.lower() in PATH_REGISTRY_EXCLUDE_FILE_SUFFIXES:
        return False
    if path.name.startswith("~syncthing~") or ".sync-conflict-" in path.name:
        return False
    return True


def _iter_registry_folders():
    for root, dirs, _files in os.walk(VAULT):
        dirs[:] = sorted([d for d in dirs if _is_registry_dir(d, Path(root))], key=str.lower)
        rp = Path(root)
        if rp != VAULT:
            yield rp


def _iter_registry_files():
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = sorted([d for d in dirs if _is_registry_dir(d, Path(root))], key=str.lower)
        rp = Path(root)
        for filename in sorted(files, key=_file_sort_key):
            path = rp / filename
            if _is_registry_file(path):
                yield path


def _reset_folder_outlink_resolution() -> None:
    global _FOLDER_OUTLINK_CANDIDATES, _FOLDER_OUTLINK_CURSOR
    _FOLDER_OUTLINK_CANDIDATES = None
    _FOLDER_OUTLINK_CURSOR = {}


def _folder_outlink_candidates() -> dict[str, list[str]]:
    global _FOLDER_OUTLINK_CANDIDATES
    if _FOLDER_OUTLINK_CANDIDATES is not None:
        return _FOLDER_OUTLINK_CANDIDATES
    out: dict[str, list[str]] = {}
    for name_key, (_fid, rel_path) in sorted(_build_live_folder_index().items()):
        folder_name = rel_path.replace("\\", "/").split("/")[-1].lower()
        out.setdefault(folder_name, []).append(name_key)
    _FOLDER_OUTLINK_CANDIDATES = out
    return out


def _folder_key_from_registry_outlink(cell: str) -> str | None:
    match = OUTLINK_RE.search(cell.strip())
    if not match:
        return None
    target = _decode_registry_link_target(match.group(1).strip())
    normalized = target.replace("\\", "/").strip("/")
    if not normalized:
        return None
    parts = [p for p in normalized.split("/") if p]

    if len(parts) > 1:
        if parts[-1].lower() == parts[-2].lower():
            folder = VAULT.joinpath(*parts[:-1])
            if folder.is_dir():
                return _folder_name_key(folder)
        folder = VAULT.joinpath(*parts)
        if folder.is_dir():
            return _folder_name_key(folder)

    folder_name = parts[-1].lower()
    candidates = _folder_outlink_candidates().get(folder_name)
    if not candidates:
        folder_name = _registry_outlink_logical_name(parts[-1]).lower()
        candidates = _folder_outlink_candidates().get(folder_name)
    if candidates:
        cursor = _FOLDER_OUTLINK_CURSOR.get(folder_name, 0)
        if cursor < len(candidates):
            _FOLDER_OUTLINK_CURSOR[folder_name] = cursor + 1
            return candidates[cursor]
        return candidates[-1]
    return f"folder-{title_to_name_key(folder_name)}"


def _frontmatter_key_from_file_id(file_id: str) -> str | None:
    return _frontmatter_key_by_file_id().get(file_id)


def _try_load_vault_accel_id():
    if os.environ.get("VAULT_NO_RUST", "").strip().lower() in ("1", "true", "yes"):
        return None
    rt_path = VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "_runtime" / "vault-rs"
    if not rt_path.is_dir() or not any(
        rt_path.glob(pat) for pat in ("vault_accel*.pyd", "vault_accel*.so", "vault_accel*.dylib")
    ):
        return None
    rt_dir = str(rt_path)
    if rt_dir not in sys.path:
        sys.path.insert(0, rt_dir)
    try:
        import vault_accel  # type: ignore[import-not-found]

        return vault_accel
    except Exception:
        return None


def _frontmatter_key_by_file_id() -> dict[str, str]:
    global _FRONTMATTER_KEY_BY_FID
    if _FRONTMATTER_KEY_BY_FID is not None:
        return _FRONTMATTER_KEY_BY_FID
    va = _try_load_vault_accel_id()
    if va is not None and hasattr(va, "scan_id_frontmatter_and_aliases"):
        try:
            rep = va.scan_id_frontmatter_and_aliases(str(VAULT))
            _FRONTMATTER_KEY_BY_FID = dict(rep.get("frontmatter_key_by_fid", {}))
            return _FRONTMATTER_KEY_BY_FID
        except Exception:
            pass
    out: dict[str, str] = {}
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in TECH_EXCLUDE_DIRS and not d.startswith(".")]
        rp = Path(root)
        for f in sorted(files, key=_file_sort_key):
            if not (f.endswith(".md") or f.endswith(".yaml")):
                continue
            try:
                head = (rp / f).read_text(encoding="utf-8", errors="ignore")[:2000]
            except Exception:
                continue
            fid_m = re.search(r"^file_id:\s*[\"']?([a-z0-9]{8,32})[\"']?\s*$", head, re.MULTILINE)
            ttl_m = re.search(r"^title:\s*[\"']?([^\"'\n]+)[\"']?\s*$", head, re.MULTILINE)
            if not (fid_m and ttl_m):
                continue
            out.setdefault(fid_m.group(1).strip(), title_to_name_key(ttl_m.group(1).strip()))
    _FRONTMATTER_KEY_BY_FID = out
    return out


def folder_key_from_file_id(file_id: str) -> str | None:
    if not file_id:
        return None
    live = _build_live_folder_index()
    for name_key, (fid, _path) in live.items():
        if fid == file_id:
            return name_key
    return None


def _load_effective() -> dict[str, str]:
    """Registry view for consumers that should key rows by current outlink."""
    out: dict[str, str] = {}
    if not MD_REGISTRY.exists():
        return out
    _reset_folder_outlink_resolution()
    text = MD_REGISTRY.read_text(encoding="utf-8")
    category = ""
    for line in text.splitlines():
        sm = re.match(r"^###\s+\d+\.\s+([a-z][a-z\- ]*[a-z])\s+\(\d+\)", line)
        if sm:
            parsed_category = sm.group(1).replace(" ", "-")
            category = parsed_category if parsed_category in SOURCE_SECTION_CATEGORIES else ""
            continue
        if not category or not line.startswith("| `"):
            continue
        parsed = parse_registry_row(line, category)
        if not parsed:
            continue
        name_key, file_id, _outlink = parsed
        _put_registry_key(out, name_key, file_id)
    return out


def _categorize(name_key: str) -> str:
    """name_key → ID 카테고리 (rule/skill/code/memory/agent/file/config/folder-note).
    name_key prefix 'folder-' 는 그대로 SSOT key 형식이지만 카테고리 명칭은 'folder-note'.
    """
    if name_key.startswith(RULE_PREFIXES):
        return "rule"
    if name_key.startswith(MEMORY_PREFIXES):
        return "memory"
    if name_key.startswith(SKILL_PREFIXES):
        return "skill"
    if name_key.startswith(CODE_PREFIXES):
        return "code"
    if name_key.startswith(AGENT_PREFIXES):
        return "agent"
    if name_key.startswith("config-") or name_key.startswith("yaml-config"):
        return "config"
    if name_key.startswith("folder-"):
        return "folder-note"
    return "file"


def _prune_folder_note_shadow_rows(store: dict[str, str], live: dict[str, tuple[str | None, str]]) -> int:
    """Remove legacy file-section rows for IDs now owned by folder-note rows."""
    folder_note_ids = {fid for fid, _path in live.values() if fid}
    removed = 0
    for name_key, file_id in list(store.items()):
        if file_id in folder_note_ids and not name_key.startswith("folder-"):
            del store[name_key]
            removed += 1
    return removed


def _frontmatter_block(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""
    if not text.startswith("---"):
        return ""
    lines = text.splitlines()
    out: list[str] = []
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            return "\n".join(out)
        out.append(line)
    return ""


def _clean_yaml_scalar(value: str) -> str:
    value = value.strip().strip(",")
    if not value or value == "[]":
        return ""
    if value.startswith("-"):
        value = value[1:].strip()
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        value = value[1:-1]
    return value.strip()


def _frontmatter_scalar(block: str, key: str) -> str | None:
    m = re.search(rf"^{re.escape(key)}:\s*(.*?)\s*$", block, re.MULTILINE)
    if not m:
        return None
    value = _clean_yaml_scalar(m.group(1))
    return value or None


def _split_inline_yaml_list(value: str) -> list[str]:
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        cleaned = _clean_yaml_scalar(value)
        return [cleaned] if cleaned else []
    inner = value[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    cur: list[str] = []
    quote = ""
    escape = False
    for ch in inner:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if ch == "\\":
            cur.append(ch)
            escape = True
            continue
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in ("'", '"'):
            quote = ch
            cur.append(ch)
            continue
        if ch == ",":
            cleaned = _clean_yaml_scalar("".join(cur))
            if cleaned:
                items.append(cleaned)
            cur = []
            continue
        cur.append(ch)
    cleaned = _clean_yaml_scalar("".join(cur))
    if cleaned:
        items.append(cleaned)
    return items


def _frontmatter_list(block: str, key: str) -> list[str]:
    lines = block.splitlines()
    values: list[str] = []
    key_re = re.compile(rf"^{re.escape(key)}:\s*(.*?)\s*$")
    for i, line in enumerate(lines):
        m = key_re.match(line)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest:
            return _split_inline_yaml_list(rest)
        for item in lines[i + 1:]:
            if not item.strip():
                continue
            if re.match(r"^[A-Za-z0-9_-]+:\s*", item):
                break
            lm = re.match(r"^\s*-\s*(.*?)\s*$", item)
            if lm:
                cleaned = _clean_yaml_scalar(lm.group(1))
                if cleaned:
                    values.append(cleaned)
                continue
            if not item.startswith((" ", "\t")):
                break
        return values
    return []


def _table_cell(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()


def _alias_display(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return match.group(2) or match.group(1)

    return re.sub(r"\[\[([^\]|#^]+)(?:[\]|#^]([^\]]+))?\]\]", repl, value)


def _alias_wikilink(target: str, alias: str) -> str:
    safe_target = target.replace("\\", "/").replace("|", "\\|").replace("]]", "] ]")
    safe_alias = _table_cell(_alias_display(alias)).replace("]]", "] ]")
    return f"[[{safe_target}\\|{safe_alias}]]"


def _alias_links_for_target(target: str, aliases: list[str]) -> str:
    return "<br>".join(_alias_wikilink(target, alias) for alias in aliases)


def _collect_md_alias_by_file_id() -> dict[str, str]:
    va = _try_load_vault_accel_id()
    if va is not None and hasattr(va, "scan_id_frontmatter_and_aliases"):
        try:
            rep = va.scan_id_frontmatter_and_aliases(str(VAULT))
            return dict(rep.get("md_alias_by_fid", {}))
        except Exception:
            pass
    out: dict[str, str] = {}
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in TECH_EXCLUDE_DIRS and not d.startswith(".")]
        rp = Path(root)
        for filename in sorted(files, key=_file_sort_key):
            if not filename.endswith(".md"):
                continue
            path = rp / filename
            block = _frontmatter_block(path)
            if not block:
                continue
            file_id = _frontmatter_scalar(block, "file_id")
            aliases = _frontmatter_list(block, "aliases")
            if not file_id or not aliases:
                continue
            target = path.stem
            out[file_id] = _alias_links_for_target(target, aliases)
    return out


def _load_code_alias_cache() -> dict[str, list[str]]:
    if not CODE_ALIAS_CACHE.exists():
        return {}
    try:
        data = json.loads(CODE_ALIAS_CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    aliases = data.get("aliases", {})
    out: dict[str, list[str]] = {}
    if not isinstance(aliases, dict):
        return out
    for file_id, item in aliases.items():
        raw = item.get("aliases") if isinstance(item, dict) else item
        if not isinstance(raw, list):
            continue
        vals = [_clean_yaml_scalar(str(v)) for v in raw]
        vals = [v for v in vals if v]
        if vals:
            out[str(file_id)] = vals
    return out


def _collect_code_alias_by_file_id(
    code_items: list[tuple[str, str]],
    fid_idx: dict[str, Path],
) -> dict[str, str]:
    cache = _load_code_alias_cache()
    out: dict[str, str] = {}
    for _name_key, file_id in code_items:
        path = fid_idx.get(file_id)
        if not path or path.suffix.lower() == ".md":
            continue
        aliases = cache.get(file_id)
        if not aliases:
            continue
        target = path.name
        out[file_id] = _alias_links_for_target(target, aliases)
    return out


def _build_path_index(store: dict[str, str]) -> tuple[dict[str, "Path"], dict[str, str]]:
    """Single vault scan → (file_id→Path, folder-name_key→rel_path)."""
    import os as _os
    # Registry display index is read-only: keep existing preserve-zone path links visible.
    EXCL = TECH_EXCLUDE_DIRS
    fid_idx: dict[str, Path] = {}
    folder_idx: dict[str, str] = {}
    
    # name_key -> file_id 역참조용 (코드 파일 매핑용).
    # Raw store는 보존하고, 코드 파일 매칭에는 outlink-derived effective key를 우선 사용한다.
    effective_store = _load_effective()
    for key, file_id in store.items():
        effective_store.setdefault(key, file_id)
    
    for root, dirs, files in _os.walk(VAULT):
        _all_dirs = list(dirs)
        dirs[:] = [d for d in dirs if d not in EXCL and not d.startswith(".")]
        rp = Path(root)
        for _fn, _note in _excluded_dir_folder_notes(rp, _all_dirs, dirs):
            try:
                _m = _FM_FILE_ID_ANY_RE.search(_note.read_text(encoding="utf-8", errors="ignore")[:2000])
            except Exception:
                _m = None
            if _m:
                fid_idx.setdefault(_m.group(1), _note)
        # folder index
        if rp != VAULT:
            folder_idx[_folder_name_key(rp)] = str(rp.relative_to(VAULT)).replace("\\", "/")
        
        # file index
        for f in sorted(files, key=_file_sort_key):
            p = rp / f
            # 1. md/yaml: frontmatter file_id 우선
            if f.endswith(".md") or f.endswith(".yaml"):
                try:
                    head = p.read_text(encoding="utf-8", errors="ignore")[:2000]
                    m = re.search(r"^file_id:\s*[\"']?([a-z0-9]{8,32})[\"']?\s*$", head, re.MULTILINE)
                    if m:
                        fid_idx[m.group(1)] = p
                        continue
                    # hyphen/short/upper-case frontmatter id: index it too, but keep the
                    # legacy name-key mapping below so older rows for this file stay live.
                    wm = _FM_FILE_ID_ANY_RE.search(head)
                    if wm:
                        fid_idx.setdefault(wm.group(1), p)
                except Exception:
                    pass
            
            # 2. 코드/데이터 파일: 파일명 기반 registry name_key 매핑
            for nk in file_name_to_name_key_candidates(f):
                fid = effective_store.get(nk)
                if fid and fid not in fid_idx:
                    fid_idx[fid] = p
                    break

    for folder in _iter_registry_folders():
        folder_idx.setdefault(_folder_name_key(folder), _registry_rel(folder))

    for path in _iter_registry_files():
        fid = effective_store.get(_file_path_name_key(path))
        if fid and fid not in fid_idx:
            fid_idx[fid] = path
                
    return fid_idx, folder_idx


def _folder_note_file_id(folder: Path) -> str | None:
    """folder note frontmatter 에서 file_id 읽기. 없으면 None."""
    note_path = folder / f"{folder.name}.md"
    if not note_path.is_file():
        return None
    try:
        head = note_path.read_text(encoding="utf-8", errors="ignore")[:2000]
    except Exception:
        return None
    m = re.search(r"^file_id:\s*[\"']?([a-z0-9]{8,32})[\"']?\s*$", head, re.MULTILINE)
    return m.group(1) if m else None


def _best_folder_note_file_id(folder: Path) -> str | None:
    """Read the best folder-note file_id for a folder, including legacy note names."""
    candidates: list[tuple[int, str, str]] = []
    rel = folder.relative_to(VAULT).as_posix()

    for note_path in sorted(folder.glob("*.md")):
        try:
            head = note_path.read_text(encoding="utf-8", errors="ignore")[:4000]
        except Exception:
            continue

        fid_m = re.search(r"^file_id:\s*[\"']?([a-z0-9]{8,32})[\"']?\s*$", head, re.MULTILINE)
        if not fid_m:
            continue

        score = 0
        if note_path.stem == folder.name:
            score += 1

        title_m = re.search(r"^title:\s*[\"']?([^\"'\n]+)[\"']?\s*$", head, re.MULTILINE)
        if title_m and title_m.group(1).strip() == folder.name:
            score += 2

        folder_path_m = re.search(r"^folder_path:\s*[\"']?\[\[([^\]]+)\]\][\"']?\s*$", head, re.MULTILINE)
        if folder_path_m:
            folder_path = folder_path_m.group(1).strip().replace("\\", "/")
            if rel in folder_path and folder_path.rstrip("/").endswith(folder.name):
                score += 3

        if re.search(r"^type:\s*[\"']?folder[\"']?\s*$", head, re.MULTILINE):
            score += 4
        else:
            type_m = re.search(r"^type:\s*$", head, re.MULTILINE)
            if type_m:
                tail = head[type_m.end():]
                for line in tail.splitlines():
                    if not line.strip():
                        continue
                    if line.startswith(" ") or line.startswith("\t"):
                        if re.match(r"^\s*-\s*[\"']?folder[\"']?\s*$", line):
                            score += 4
                        continue
                    break

        if score > 0:
            candidates.append((score, fid_m.group(1), note_path.name))

    if candidates:
        candidates.sort(key=lambda item: (-item[0], item[2]))
        return candidates[0][1]

    return _folder_note_file_id(folder)


def _build_live_folder_index() -> dict[str, tuple[str | None, str]]:
    """{folder-name_key: (folder-note file_id | None, rel_path)}.
    PRESERVE_DIRS 도 등록 (file_id 만 사용 정책 — harness 가 그 폴더 file_id 로 resolve 해야 함).
    """
    out: dict[str, tuple[str | None, str]] = {}

    for rp in _iter_registry_folders():
        fid = _best_folder_note_file_id(rp)
        name_key = _folder_name_key(rp)
        out[name_key] = (fid, _registry_rel(rp))
    return out


def _save(store: dict[str, str]) -> None:
    """master MD (registry 형식) 갱신. 1회 vault scan.
    카테고리 진열 순서: rule / skill / code / memory / agent / file / config / folder-note
    - dead entry (outlink 매핑 실패) 는 자동 skip.
    - 카테고리 'file' = 일반 vault 노트, 'folder-note' = vault 폴더 자체 (folder note SSOT).
    """
    global _CACHE
    sorted_store = dict(sorted(store.items()))
    live_folder_idx = _build_live_folder_index()
    folder_note_ids = {fid for fid, _path in live_folder_idx.values() if fid}
    groups: dict[str, list[tuple[str, str]]] = {
        "rule": [], "skill": [], "code": [], "memory": [], "agent": [],
        "file": [], "config": [], "folder-note": [],
    }
    for k, fid in sorted_store.items():
        cat = _categorize(k)
        if cat != "folder-note" and fid in folder_note_ids:
            continue
        groups[cat].append((k, fid))

    fid_idx, folder_idx = _build_path_index(sorted_store)
    alias_by_file_id = _collect_md_alias_by_file_id()
    alias_by_file_id.update(_collect_code_alias_by_file_id(groups["code"], fid_idx))

    _stem_count: dict[str, int] = {}
    for _cat, _items in groups.items():
        if _cat in ("code", "folder-note"):
            continue
        for _k, _fid in _items:
            _p = fid_idx.get(_fid)
            if _p is not None and not _k.startswith("file-path-"):
                _stem_count[_p.stem.lower()] = _stem_count.get(_p.stem.lower(), 0) + 1

    def _outlink_for(cat: str, k: str, fid: str) -> str:
        if cat == "folder-note" and k in folder_idx:
            rel_path = folder_idx[k]
            stem = rel_path.split("/")[-1]
            return f"[[{_encode_registry_link_target(f'{rel_path}/{stem}')}]]"
        p = fid_idx.get(fid)
        if not p:
            return ""  # dead entry
        if cat == "file" and k.startswith("file-path-"):
            return f"[[{_encode_registry_link_target(_registry_rel(p))}]]"
        if cat == "code":
            return f"[[{p.name}]]"
        if k.endswith(f"-{fid}") and _stem_count.get(p.stem.lower(), 0) > 1:
            # extra same-title row whose file name also exists elsewhere (dedupe copy):
            # vault path link keeps it distinct; existing rows keep their [[stem]] link.
            return f"[[{_encode_registry_link_target(_registry_rel(p.with_suffix('')))}]]"
        return f"[[{p.stem}]]"

    def _materialize(cat: str) -> list[tuple[str, str, str]]:
        result = []
        for k, fid in groups[cat]:
            link = _outlink_for(cat, k, fid)
            if not link:
                continue
            result.append((k, fid, link))
        return result

    sections: list[tuple[str, list[tuple[str, str, str]]]] = [
        ("rule",        _materialize("rule")),
        ("skill",       _materialize("skill")),
        ("code",        _materialize("code")),
        ("memory",      _materialize("memory")),
        ("agent",       _materialize("agent")),
        ("file",        _materialize("file")),
        ("config",      _materialize("config")),
        ("folder note", _materialize("folder-note")),
    ]

    total_kept = sum(len(items) for _, items in sections)

    lines = ['---',
             'title: ",.md.registry.id"',
             'aliases:',
             '- "Vault 전체 file_id 통합 registry. MD SSOT — 카테고리별 표."',
             'file_id: idreg00001',
             'type:',
             '- "registry"',
             'modified_date: "2026-04-28"',
             '---', '',
             '### 0. 개요', '',
             f'총 {total_kept} ID 등록.', '']

    section_num = 1
    for label, items in sections:
        if not items:
            continue
        lines.append(f'### {section_num}. {label} ({len(items)})')
        lines.append('')
        lines.append('| file_id | outlink | alias_outlink |')
        lines.append('|:---|:---|:---|')
        for _, fid, link in items:
            alias_links = alias_by_file_id.get(fid, "")
            lines.append(f'| `{fid}` | {link} | {alias_links} |')
        lines.append('')
        section_num += 1
    body = "\n".join(lines) + "\n"

    with registry_lock():
        atomic_write_text(MD_REGISTRY, body)
    # Cache only rows that were written. Dead keys left in the store blocked the
    # next sync from registering the frontmatter id, so the following rebuild
    # added them and the ids looked unstable.
    _CACHE = {k: fid for _label, items in sections for k, fid, _link in items}


@_registry_rmw
def sync_vault() -> int:
    """vault 의 모든 .md/.yaml frontmatter file_id → registry 등록 (누락분만). 반환: 신규 등록 수.

    2026-10-30 Builder: every frontmatter file_id gets its own row. Same title as an
    existing row -> key "<name_key>-<file_id>" (same rule as _put_registry_key); no title ->
    key from the file stem; hyphen/short ids and 932.tasks notes included.
    """
    EXCL = SYNC_VAULT_ID_EXCLUDE_DIRS
    store = _load()
    existing_ids = set(store.values())
    new = 0
    for root, dirs, files in os.walk(VAULT):
        all_dirs = list(dirs)
        dirs[:] = [d for d in dirs if d not in EXCL and not d.startswith(".")]
        rp = Path(root)
        entries = [(f, rp / f) for f in files] + _excluded_dir_folder_notes(rp, all_dirs, dirs)
        for f, path in entries:
            if not (f.endswith(".md") or f.endswith(".yaml")):
                continue
            try:
                head = path.read_text(encoding="utf-8", errors="ignore")[:2000]
            except Exception:
                continue
            fid_m = _FM_FILE_ID_ANY_RE.search(head)
            if not fid_m:
                continue
            fid = fid_m.group(1).strip()
            if fid in existing_ids:
                continue
            ttl_m = re.search(r"^title:\s*[\"']?([^\"'\n]+)[\"']?\s*$", head, re.MULTILINE)
            if ttl_m:
                nk = title_to_name_key(ttl_m.group(1).strip().strip('"').strip("'"))
            else:
                nk = title_to_name_key(Path(f).stem)
            if not nk:
                continue
            if nk in store and store[nk] != fid:
                nk = f"{nk}-{fid}"
                if nk in store:
                    continue
            store[nk] = fid
            existing_ids.add(fid)
            new += 1
    if new:
        _save(store)
    return new


@_registry_rmw
def sync_folders() -> int:
    """vault 의 모든 폴더를 registry 에 일괄 등록 (누락분만). 반환: 신규 등록 수."""
    store = _load()
    live = _build_live_folder_index()
    changed = _prune_folder_note_shadow_rows(store, live)
    existing_ids = set(store.values())

    live_by_fid = {fid: nk for nk, (fid, _path) in live.items() if fid}

    # 1) registry 에 남아 있지만 현재 folder note 와 연결되지 않는 항목은 제거.
    #    같은 file_id 가 현재 다른 name_key 로 살아 있으면 새 name_key 로 옮긴다.
    for nk, fid in list(store.items()):
        if not nk.startswith("folder-"):
            continue
        if nk in live:
            live_fid = live[nk][0]
            if live_fid and live_fid != fid:
                store[nk] = live_fid
                changed += 1
            continue
        live_nk = live_by_fid.get(fid)
        if live_nk:
            if live_nk not in store:
                store[live_nk] = fid
                changed += 1
            del store[nk]
            changed += 1
            continue
        del store[nk]
        changed += 1

    existing_ids = set(store.values())

    # 2) 현재 folder note 를 기준으로 빠진 항목만 추가.
    new = 0
    for nk, (fid, _path) in live.items():
        if nk in store:
            continue
        if fid:
            store[nk] = fid
            existing_ids.add(fid)
            new += 1
            continue
        cand = _stable_registry_id(_path, existing_ids)
        store[nk] = cand
        new += 1
    if changed or new:
        _save(store)
    return new


@_registry_rmw
def sync_all_files() -> int:
    """Register every current registry-eligible file not already covered by a live file_id."""
    store = _load()
    live_files = {_file_path_name_key(path): path for path in _iter_registry_files()}
    changed = 0

    for nk in list(store):
        if nk.startswith("file-path-") and nk not in live_files:
            del store[nk]
            changed += 1

    existing_ids = set(store.values())

    fid_idx, _folder_idx = _build_path_index(store)
    covered_rel: set[str] = set()
    shadow_rel: set[str] = set()
    for fid, path in fid_idx.items():
        rel = _registry_rel(path)
        covered_rel.add(rel)
        if not _FM_FILE_ID_NARROW_RE.fullmatch(fid):
            continue  # hyphen/short frontmatter id: keep its legacy file-path row (no id loss)
        if store.get(_file_path_name_key(path)) != fid:
            shadow_rel.add(rel)

    new = 0
    for nk, path in sorted(live_files.items(), key=lambda item: _registry_rel(item[1]).lower()):
        rel = _registry_rel(path)
        if rel in shadow_rel:
            if nk in store:
                del store[nk]
                changed += 1
            continue
        if nk in store or rel in covered_rel:
            continue
        store[nk] = _stable_registry_id(rel, existing_ids)
        covered_rel.add(rel)
        new += 1

    if changed or new:
        _save(store)
    return new


# 정식 코드 폴더 (typed). 이 폴더 안의 미등록 코드 파일만 file_id 자동 부여.
# 범위를 좁게 둬서 임시/실험 스크립트나 다른 위치의 코드엔 id 안 생기게 한다.
CODE_SYNC_DIRS = [
    # [[910.codey]] - 코드 인프라
    _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py"),
    # [[910.codey]] - 코드 인프라
    _fid_rel("wae1xpafyt", fallback="900.maintenance/910.codey/913.shell/913-001.bat"),
    # [[910.codey]] - 코드 인프라
    _fid_rel("5rcwgnucci", fallback="900.maintenance/910.codey/913.shell/913-002.vbs"),
    # [[910.codey]] - 코드 인프라
    _fid_rel("5xyyiksfky", fallback="900.maintenance/910.codey/913.shell/913-004.ps1"),
]
CODE_SYNC_EXTS = {".py", ".bat", ".vbs", ".ps1"}


def _code_alias_name_key_to_id() -> dict[str, str]:
    """code-alias JSON 캐시에서 name_key -> file_id 역매핑 (id 재사용용).

    이미 캐시에 있던 코드 파일(예: pixiv/grok MCP)은 SSOT 등록 시 캐시와 동일한
    file_id 를 재사용해야 alias 표시·MCP 경로 캐시가 SSOT 와 어긋나지 않는다.
    """
    if not CODE_ALIAS_CACHE.exists():
        return {}
    try:
        data = json.loads(CODE_ALIAS_CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, str] = {}
    for fid, item in (data.get("aliases") or {}).items():
        if isinstance(item, dict):
            nk = item.get("name_key")
            if nk:
                out[str(nk)] = str(fid)
    return out


@_registry_rmw
def sync_code_files() -> int:
    """CODE_SYNC_DIRS 안의 미등록 코드 파일에 file_id 부여 (additive).

    - 대상 확장자: CODE_SYNC_EXTS (.py/.bat/.vbs/.ps1)
    - 제외: __pycache__, dotfile/dir, 백업(.bak*)
    - 기존 등록은 보존(이미 store 에 name_key 가 있으면 skip)
    - 캐시에 file_id 가 있으면 재사용, 없으면 신규 생성
    삭제/rename 으로 죽은 코드 엔트리는 _save 가 MD 재기록 시 자동 정리한다.
    """
    import os as _os
    store = _load()
    existing_ids = set(store.values())
    cache_ids = _code_alias_name_key_to_id()

    new = 0
    for rel in CODE_SYNC_DIRS:
        base = VAULT / rel
        if not base.is_dir():
            continue
        for root, dirs, files in _os.walk(base):
            dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
            for f in sorted(files):
                if Path(f).suffix.lower() not in CODE_SYNC_EXTS:
                    continue
                if ".bak" in f.lower():
                    continue
                cands = file_name_to_name_key_candidates(f)
                if not cands or any(c in store for c in cands):
                    continue
                nk = cands[-1]
                fid = None
                for c in cands:
                    cid = cache_ids.get(c)
                    if cid and cid not in existing_ids:
                        nk, fid = c, cid
                        break
                if fid is None:
                    fid = _stable_registry_id(_registry_rel(Path(root) / f), existing_ids)
                store[nk] = fid
                existing_ids.add(fid)
                new += 1

    if new:
        _save(store)
    return new


_AUDIT_SKIP_DIRS = {
    ".git",
    ".obsidian",
    "node_modules",
    "__pycache__",
    ".trash",
}
# [[910.codey]] - 코드 인프라
AUDIT_REPORT = VAULT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/registry-link-audit.md")


def _frontmatter_has_file_id(text: str) -> bool:
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        if not line.startswith("file_id:"):
            continue
        value = line.split(":", 1)[1].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        if value:
            return True
    return False


_AUDIT_LINK_RE = re.compile(r"\[\[([^\]|#^\n\r\"`$*]+)(?:[#^|][^\]\n\r]*)?\]\]")


def _audit_link_target(raw: str) -> str:
    name = raw.replace("\\", "/").strip().strip("/").strip()
    if not name or name.startswith(", "):
        return ""
    if any(ch in name for ch in "\"[]`*$\n\r"):
        return ""
    return name


def _link_hits(
    target: str,
    by_stem: dict[str, list[str]],
    by_rel: dict[str, list[str]],
    by_name: dict[str, list[str]],
    by_stem_cf: dict[str, list[str]] | None = None,
    by_rel_cf: dict[str, list[str]] | None = None,
    by_name_cf: dict[str, list[str]] | None = None,
) -> list[str]:
    name = _audit_link_target(target)
    if not name:
        return []
    hits = _resolve_link(name, by_stem, by_rel, by_name)
    if hits or by_stem_cf is None:
        return hits
    return _resolve_link(name.casefold(), by_stem_cf, by_rel_cf, by_name_cf)


def _stem_key(name: str) -> str:
    lower = name.lower()
    for ext in _AUDIT_EXTS:
        if lower.endswith(ext) and len(name) > len(ext):
            return name[: -len(ext)]
    return name

def _resolve_link(
    name: str,
    by_stem: dict[str, list[str]],
    by_rel: dict[str, list[str]],
    by_name: dict[str, list[str]],
) -> list[str]:
    if name in by_rel:
        return by_rel[name]
    if name.lower().endswith(".md") and name[:-3] in by_rel:
        return by_rel[name[:-3]]
    if "/" in name:
        return []
    named = by_name.get(name, [])
    if named:
        return named
    return by_stem.get(_stem_key(name), [])

def _without_fenced_code(text: str) -> str:
    out = []
    in_code = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            out.append("\n" if line.endswith("\n") else "")
            continue
        if in_code:
            out.append("\n" if line.endswith("\n") else "")
            continue
        out.append(line)
    return "".join(out)

def audit_note_links(root: Path | None = None) -> dict[str, object]:
    """List [[name]] links with no target or several same names, and notes without file_id.

    Does not create, rename, or rewrite any note.
    """
    root = Path(root) if root is not None else VAULT
    va = _try_load_vault_accel_id()
    if va is not None and hasattr(va, "audit_note_links_fast"):
        try:
            rep = va.audit_note_links_fast(str(root))
            return {
                "missing_target": int(rep["missing_target"]),
                "multiple": int(rep["multiple"]),
                "broken": int(rep["broken"]),
                "missing_file_id": int(rep["missing_file_id"]),
                "missing": dict(rep["missing"]),
                "multiple_map": dict(rep["multiple_map"]),
                "notes": list(rep["notes"]),
            }
        except Exception:
            pass
    by_stem: dict[str, list[str]] = {}
    by_rel: dict[str, list[str]] = {}
    by_name: dict[str, list[str]] = {}
    by_stem_cf: dict[str, list[str]] = {}
    by_rel_cf: dict[str, list[str]] = {}
    by_name_cf: dict[str, list[str]] = {}
    md_files: list[Path] = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _AUDIT_SKIP_DIRS]
        base = Path(dirpath)
        for filename in files:
            if filename == "registry-link-audit.md":
                continue
            path = base / filename
            rel = path.relative_to(root).as_posix()
            by_rel.setdefault(rel, []).append(rel)
            by_rel_cf.setdefault(rel.casefold(), []).append(rel)
            no_suf = rel[: -len(path.suffix)] if path.suffix else rel
            if no_suf != rel:
                by_rel.setdefault(no_suf, []).append(rel)
                by_rel_cf.setdefault(no_suf.casefold(), []).append(rel)
            by_stem.setdefault(path.stem, []).append(rel)
            by_stem_cf.setdefault(path.stem.casefold(), []).append(rel)
            by_name.setdefault(filename, []).append(rel)
            by_name_cf.setdefault(filename.casefold(), []).append(rel)
            if path.suffix.lower() == ".md":
                md_files.append(path)
    missing: dict[str, list[str]] = {}
    multiple: dict[str, list[str]] = {}
    notes: list[str] = []
    for path in md_files:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        if not _frontmatter_has_file_id(text):
            notes.append(rel)
        for match in _AUDIT_LINK_RE.finditer(_without_fenced_code(text)):
            target = _audit_link_target(match.group(1))
            if not target:
                continue
            hits = _link_hits(
                target, by_stem, by_rel, by_name, by_stem_cf, by_rel_cf, by_name_cf
            )
            if len(hits) == 0:
                missing.setdefault(target, []).append(rel)
            elif len(hits) > 1:
                multiple.setdefault(target, []).append(rel)
    notes.sort()
    return {
        "missing_target": len(missing),
        "multiple": len(multiple),
        "broken": len(missing) + len(multiple),
        "missing_file_id": len(notes),
        "missing": missing,
        "multiple_map": multiple,
        "notes": notes,
    }


def write_registry_link_audit(root: Path | None = None, dest: Path | None = None) -> dict[str, object]:
    """Write the list-only audit. Link text stays [[name]]. No note edits."""
    root = Path(root) if root is not None else VAULT
    if dest is None:
        dest = AUDIT_REPORT if root.resolve() == VAULT.resolve() else root / "registry-link-audit.md"
    report = audit_note_links(root)
    lines = [
        "# registry link audit",
        "",
        f"missing_target: {report['missing_target']}",
        f"multiple: {report['multiple']}",
        f"missing_file_id: {report['missing_file_id']}",
        "",
        "## missing",
    ]
    for name in sorted(report["missing"]):
        lines.append(f"- [[{name}]]")
    lines.append("")
    lines.append("## multiple")
    for name in sorted(report["multiple_map"]):
        lines.append(f"- [[{name}]]")
    lines.append("")
    lines.append("## missing file_id")
    for rel in report["notes"]:
        lines.append(f"- {rel}")
    lines.append("")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    report["path"] = str(dest)
    return report


@_registry_rmw
def rebuild_derived(sync: bool = True) -> dict[str, int]:
    """MD registry 재생성. sync=True 시 vault yaml file_id + folder + 코드 파일 일괄 동기화."""
    if sync:
        sync_vault()
        sync_folders()
        sync_all_files()
        sync_code_files()
        store = _load()
        _save(store)
        reset_cache()
        sync_vault()
    store = _load()
    _save(store)
    counts = {"rule": 0, "skill": 0, "code": 0, "memory": 0, "agent": 0, "file": 0, "config": 0, "folder-note": 0}
    for k in store:
        counts[_categorize(k)] += 1
    try:
        audit = write_registry_link_audit()
    except Exception as exc:  # list-only report; the registry above is already saved
        import sys
        print(
            "[WARN] rebuild_derived: write_registry_link_audit() failed; "
            f"audit counts skipped: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return counts
    counts["broken_outlink"] = int(audit["broken"])
    counts["missing_file_id"] = int(audit["missing_file_id"])
    return counts


def scan_existing_ids() -> set[str]:
    return set(_load().values())


def lookup(name_key: str) -> str | None:
    return _load().get(name_key)


@_registry_rmw
def register(name_key: str, file_id: str) -> None:
    store = _load()
    if name_key in store:
        if store[name_key] != file_id:
            raise ValueError(
                f"name '{name_key}' already mapped to {store[name_key]} (got {file_id})"
            )
        return  # 동일 매핑 — idempotent
    store[name_key] = file_id
    _save(store)


_FM_FILE_ID = re.compile(r'^file_id:\s*["\']?([a-z0-9]{8,32})["\']?\s*$', re.M)
_SEC_HEAD = re.compile(r"^###\s+(\d+)\.\s+([a-z][a-z\- ]*[a-z])\s+\((\d+)\)\s*$")


def _category_for_path(path: Path) -> str:
    rel = path.resolve().relative_to(VAULT).as_posix().replace("\\", "/")
    # [[921-800.ruskill]] - 규칙 스킬
    if "/921-800.ruskill/" in rel.lower():
        return "rule"
    # [[921.skill]] - 스킬 프롬프트
    if ("/" + _fid_name("vxfigvmar0", fallback="921.skill") + "/") in rel:
        return "skill"
    # [[948.mistake]] - 퇴역 로컬 에이전트 메모리 (legacy guard)
    if "/948.mistake/" in rel:  # R-FID-EXEMPT: retired-bulkhead-guard
        return "memory"
    # [[930.agent]] - AI 작업공간
    if ("/" + _fid_name("sg9mc0ekak", fallback="940.llm-wiki") + "/") in rel:
        return "agent"
    # [[910.codey]] - 코드 인프라
    if ("/" + _fid_name("qonfiizlgk", fallback="910.codey") + "/") in rel:
        return "code"
    return "file"


@_registry_rmw
def register_path(path: Path) -> str:
    """Create-time registry row. One-line insert. No vault-wide scan (logon rebuild still exists)."""
    global _CACHE
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    head = path.read_text(encoding="utf-8", errors="replace")[:4000]
    mid = _FM_FILE_ID.search(head)
    if not mid:
        raise ValueError(f"no file_id in {path}")
    fid = mid.group(1)
    md = MD_REGISTRY.read_text(encoding="utf-8")
    if f"`{fid}`" in md:
        return f"exists:{fid}"
    cat = _category_for_path(path)
    label = "folder note" if cat == "folder-note" else cat
    row = f"| `{fid}` | [[{path.stem}]] |  |"
    lines = md.splitlines()
    insert_at = None
    last_row_in_sec = None
    current = ""
    for i, line in enumerate(lines):
        hm = _SEC_HEAD.match(line)
        if hm:
            current = hm.group(2)
            continue
        if current == label and line.startswith("| `"):
            last_row_in_sec = i
    if last_row_in_sec is not None:
        insert_at = last_row_in_sec + 1
    if insert_at is None:
        lines.extend(["", f"### 99. {label} (1)", "", "| file_id | outlink | alias_outlink |", "|:---|:---|:---|", row])
    else:
        lines.insert(insert_at, row)
    atomic_write_text(MD_REGISTRY, "\n".join(lines) + "\n")
    _CACHE = None
    return f"added:{fid}:{cat}"


@_registry_rmw
def drop_registry_needle(needle: str) -> int:
    """Remove table rows whose outlink/id contains needle. No vault scan."""
    global _CACHE
    if not needle or needle in {"|", "`", "[["}:
        raise ValueError("needle too short")
    lines = MD_REGISTRY.read_text(encoding="utf-8").splitlines()
    kept: list[str] = []
    dropped = 0
    for line in lines:
        if line.startswith("| `") and needle in line:
            dropped += 1
            continue
        kept.append(line)
    if dropped:
        atomic_write_text(MD_REGISTRY, "\n".join(kept) + "\n")
        _CACHE = None
    return dropped


def gen_id(length: int = 10, register_with: str | None = None) -> str:
    """랜덤 ID 생성. register_with=name_key 시 SSOT 자동 등록."""
    if register_with:
        # scan + register in one lock: no other process can take the same id in between.
        return _registry_rmw(_gen_id_impl)(length, register_with)
    return _gen_id_impl(length, None)


def _gen_id_impl(length: int, register_with: str | None) -> str:
    existing = scan_existing_ids()
    for _ in range(100):
        candidate = re.sub(r"[^a-z0-9]", "", token_urlsafe(24).lower())[:length]
        if len(candidate) < length:
            continue
        if candidate not in existing:
            if register_with:
                register(register_with, candidate)
            return candidate
    raise RuntimeError(f"ID generation failed (100 collisions). length={length}")


def title_to_name_key(title: str) -> str:
    """,.ruskill.format.X / ,.cskill.py.X 형식 title → 'rule-format-X' / 'cskill-py-X' name key.
    title 은 확장자 없는 논리 이름(파일명에서 .md 등 제거된 형태) 이라고 가정 — 추가 확장자 제거 X.
    예: ',.cskill.code-harness.yaml' → 'cskill-code-harness-yaml' (yaml 보존)
    """
    s = title.lstrip(",").lstrip(".")
    s = s.replace(".", "-").replace(",", "").replace(";", "-")
    return s.lower()


def _file_sort_key(filename: str) -> tuple[int, str]:
    """동일 stem 다중 확장자(.py/.js 등) 중 대표 구현을 안정적으로 먼저 선택."""
    suffix = Path(filename).suffix.lower()
    order = {
        ".py": 0,
        ".bat": 1,
        ".vbs": 2,
        ".ps1": 3,
        ".js": 4,
        ".ts": 5,
        ".json": 6,
        ".yaml": 7,
        ".yml": 8,
        ".xml": 9,
        ".html": 10,
        ".css": 11,
        ".md": 12,
    }
    return (order.get(suffix, 99), filename.lower())


def file_name_to_name_key_candidates(filename: str) -> list[str]:
    """실제 파일명 → registry name_key 후보.

    title_to_name_key()는 title 논리명용이라 `.yaml` 같은 의미 토큰을 보존한다.
    반면 실제 코드/데이터 파일명은 마지막 확장자(.py/.bat/.json 등)를 제거해야
    `### 3. code`의 name_key와 매칭된다.
    """
    name = Path(filename).name
    suffix = Path(name).suffix.lower()
    code_exts = {
        ".py", ".bat", ".vbs", ".ps1", ".js", ".ts", ".sh",
        ".json", ".yaml", ".yml", ".xml", ".html", ".css", ".md",
    }

    logical = name
    if suffix in code_exts:
        logical = name[: -len(suffix)]

    base = logical.lstrip(",").lstrip(".")
    normalized = base.replace(".", "-").replace(",", "").replace(";", "-").lower()
    candidates = [normalized]

    # `marine.py` 같은 bare code file 은 registry 에서 `py-marine` 형태가 표준.
    ext_prefix = suffix.lstrip(".")
    if suffix in code_exts and normalized and not normalized.startswith(f"{ext_prefix}-"):
        candidates.append(f"{ext_prefix}-{normalized}")

    # 중복 제거, 순서 보존
    seen = set()
    return [c for c in candidates if c and not (c in seen or seen.add(c))]

_AUDIT_EXTS = (
    ".markdown", ".jpeg", ".json", ".yaml", ".yml", ".html", ".ipynb", ".webp",
    ".md", ".py", ".txt", ".m4a", ".bat", ".vbs", ".csv", ".png", ".jpg",
    ".pdf", ".js", ".css", ".xml", ".ps1", ".cs", ".gif", ".svg",
)

_CASE_ID_RE = re.compile(r"^[a-z0-9]{8,32}$")
_CASE_LINK_RE = re.compile(r"\[\[([^\]|#^\n\r\"`$*]+)([#^|][^\]\n\r]*)?\]\]")
CASE_BULK_LIMIT = 20

def _case_file_id(text: str) -> str | None:
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        if not line.startswith("file_id:"):
            continue
        value = line.split(":", 1)[1].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        return value or None
    return None

def _case_set_file_id(text: str, fid: str) -> str:
    nl = "\r\n" if "\r\n" in text else "\n"
    bom = ""
    body = text
    if body.startswith("\ufeff"):
        bom, body = "\ufeff", body[1:]
    ends = body.endswith("\n") or body.endswith("\r\n")
    lines = body.splitlines()
    if lines and lines[0].strip() == "---":
        out = []
        replaced = False
        for index, line in enumerate(lines):
            if not replaced and line.startswith("file_id:"):
                out.append("file_id: %s" % fid)
                replaced = True
                continue
            if not replaced and index > 0 and line.strip() == "---":
                out.append("file_id: %s" % fid)
                replaced = True
            out.append(line)
        if not replaced:
            out.insert(1, "file_id: %s" % fid)
        new = nl.join(out)
        if ends:
            new += nl
        return bom + new
    return bom + "---%sfile_id: %s%s---%s%s" % (nl, fid, nl, nl, body)

def _case_rewrite(text: str, rename: dict[str, str]) -> str:
    nl = "\r\n" if "\r\n" in text else "\n"
    ends = text.endswith("\n") or text.endswith("\r\n")
    in_code = False
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if not in_code:
            def repl(match: re.Match[str]) -> str:
                target = _audit_link_target(match.group(1))
                if target not in rename:
                    return match.group(0)
                tail = match.group(2) or ""
                return "[[%s%s]]" % (rename[target], tail)
            line = _CASE_LINK_RE.sub(repl, line)
        out.append(line)
    body = nl.join(out)
    if ends:
        body += nl
    return body

def split_id_cases(root, registry, backup_dir, bulk_limit: int = CASE_BULK_LIMIT, dry_run: bool = False) -> dict:
    """Apply the automatic id cases inside root. Lead cases are listed and left unchanged."""
    root = Path(root).resolve()
    backup_dir = Path(backup_dir).resolve()
    if root == VAULT.resolve():
        raise RuntimeError("refusing vault root")
    if not root.is_dir():
        raise FileNotFoundError(root)
    if backup_dir == root or root in backup_dir.parents or backup_dir in root.parents:
        raise RuntimeError("backup dir must sit outside root")

    original = {
        fid: {
            "name": row["name"],
            "path": row["path"],
            "old_names": list(row.get("old_names") or []),
        }
        for fid, row in registry.items()
    }
    by_stem: dict[str, list[str]] = {}
    by_rel: dict[str, list[str]] = {}
    by_name: dict[str, list[str]] = {}
    by_stem_cf: dict[str, list[str]] = {}
    by_rel_cf: dict[str, list[str]] = {}
    by_name_cf: dict[str, list[str]] = {}
    notes: dict[str, dict] = {}
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _AUDIT_SKIP_DIRS]
        base = Path(dirpath)
        for filename in files:
            if filename == "registry-link-audit.md":
                continue
            path = base / filename
            rel = path.relative_to(root).as_posix()
            by_rel.setdefault(rel, []).append(rel)
            by_rel_cf.setdefault(rel.casefold(), []).append(rel)
            no_suf = rel[: -len(path.suffix)] if path.suffix else rel
            if no_suf != rel:
                by_rel.setdefault(no_suf, []).append(rel)
                by_rel_cf.setdefault(no_suf.casefold(), []).append(rel)
            by_stem.setdefault(path.stem, []).append(rel)
            by_stem_cf.setdefault(path.stem.casefold(), []).append(rel)
            by_name.setdefault(filename, []).append(rel)
            by_name_cf.setdefault(filename.casefold(), []).append(rel)
            if path.suffix.lower() != ".md":
                continue
            text = path.read_text(encoding="utf-8")
            notes[rel] = {"path": path, "text": text, "fid": _case_file_id(text), "stem": path.stem}

    id_paths: dict[str, list[str]] = {}
    for rel, info in notes.items():
        fid = info["fid"]
        if fid and _CASE_ID_RE.fullmatch(fid):
            id_paths.setdefault(fid, []).append(rel)
    dup_ids = {fid for fid, rels in id_paths.items() if len(rels) > 1}

    lead = []
    for fid in sorted(dup_ids):
        lead.append({"reason": "duplicate", "file_id": fid, "paths": sorted(id_paths[fid])})

    assigns = []
    registers = []
    updates = []
    matches = []
    used = set(original)
    for info in notes.values():
        fid = info["fid"]
        if fid and _CASE_ID_RE.fullmatch(fid):
            used.add(fid)
    for rel in sorted(notes):
        info = notes[rel]
        fid = info["fid"]
        stem = info["stem"]
        if not fid:
            assigns.append((rel, _stable_registry_id(rel, used)))
            continue
        if not _CASE_ID_RE.fullmatch(fid):
            lead.append({"reason": "format", "path": rel, "value": fid})
            continue
        if fid in dup_ids:
            continue
        row = original.get(fid)
        if row is None:
            registers.append((rel, fid, stem))
            continue
        if row["name"] == stem and row["path"] == rel:
            matches.append((rel, fid))
            continue
        updates.append((fid, row["name"], row["path"], stem, rel))

    planned = {
        fid: {"name": row["name"], "path": row["path"], "old_names": list(row["old_names"])}
        for fid, row in original.items()
    }
    for fid, old_name, _old_path, stem, rel in updates:
        row = planned[fid]
        if old_name != stem and old_name not in row["old_names"]:
            row["old_names"].append(old_name)
        row["name"] = stem
        row["path"] = rel
    for rel, fid, stem in registers:
        planned[fid] = {"name": stem, "path": rel, "old_names": []}
    for rel, fid in assigns:
        planned[fid] = {"name": notes[rel]["stem"], "path": rel, "old_names": []}

    rename: dict[str, str] = {}
    ambiguous = set()
    for fid, row in planned.items():
        if fid in dup_ids:
            continue
        for old in row["old_names"]:
            if not old or old == row["name"]:
                continue
            prev = rename.get(old)
            if prev is not None and prev != row["name"]:
                ambiguous.add(old)
            else:
                rename[old] = row["name"]
    for old in ambiguous:
        rename.pop(old, None)

    rewrites: dict[str, dict[str, int]] = {}
    leaves = []
    seen_leave = set()
    for rel in sorted(notes):
        in_code = False
        for line in notes[rel]["text"].splitlines():
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            for match in _CASE_LINK_RE.finditer(line):
                target = _audit_link_target(match.group(1))
                if not target:
                    continue
                hits = _link_hits(
                    target, by_stem, by_rel, by_name, by_stem_cf, by_rel_cf, by_name_cf
                )
                if target in rename and len(hits) <= 1:
                    bucket = rewrites.setdefault(rel, {})
                    bucket[target] = bucket.get(target, 0) + 1
                    continue
                if len(hits) == 1:
                    if target not in seen_leave:
                        seen_leave.add(target)
                        leaves.append(target)
                    continue
                if len(hits) == 0:
                    lead.append({"reason": "missing-target", "target": target, "path": rel})
                else:
                    lead.append({"reason": "multiple", "target": target, "path": rel})

    change_count = len(assigns) + sum(sum(counts.values()) for counts in rewrites.values())
    auto = []
    for rel, fid in assigns:
        auto.append({"action": "assign", "path": rel, "file_id": fid})
    for rel, fid, stem in registers:
        auto.append({"action": "register", "file_id": fid, "name": stem, "path": rel})
    for fid, old_name, old_path, stem, rel in updates:
        auto.append({
            "action": "update-registry",
            "file_id": fid,
            "old_name": old_name,
            "old_path": old_path,
            "name": stem,
            "path": rel,
        })
    for rel, fid in matches:
        auto.append({"action": "match", "path": rel, "file_id": fid})
    for rel, counts in rewrites.items():
        for old, count in counts.items():
            auto.append({
                "action": "rewrite-link",
                "path": rel,
                "old": old,
                "new": rename[old],
                "count": count,
            })
    for target in leaves:
        auto.append({"action": "leave", "target": target})

    stopped = change_count > bulk_limit
    if stopped:
        reg = {}
        for fid, row in registry.items():
            reg[fid] = {
                key: (list(value) if isinstance(value, list) else value)
                for key, value in row.items()
            }
    else:
        reg = planned
    if not stopped and not dry_run:
        pending = {rel: info["text"] for rel, info in notes.items()}
        for rel, fid in assigns:
            pending[rel] = _case_set_file_id(pending[rel], fid)
        for rel in rewrites:
            pending[rel] = _case_rewrite(pending[rel], rename)
        for rel, new_text in pending.items():
            if new_text == notes[rel]["text"]:
                continue
            dest = backup_dir / Path(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notes[rel]["path"], dest)
            notes[rel]["path"].write_text(new_text, encoding="utf-8", newline="\n")
    return {
        "stopped": stopped,
        "auto": auto,
        "lead": lead,
        "registry": reg,
        "changes": change_count,
    }


def _case_registry_names() -> dict[str, str]:
    """file_id -> wikilink stem in the registry markdown. Read-only."""
    out: dict[str, str] = {}
    for line in MD_REGISTRY.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| `"):
            continue
        cells = _split_registry_table_row(line)
        if not cells or len(cells) < 2 or not cells[0].startswith("`"):
            continue
        fid = cells[0].strip("`")
        if not _CASE_ID_RE.fullmatch(fid):
            continue
        link = cells[1]
        if link.startswith("[[") and "]]" in link:
            link = link[2:link.index("]]")]
            link = link.split("|", 1)[0].split("#", 1)[0].strip()
        if link:
            out[fid] = Path(link).stem
    return out


def _registry_view_for_root(root: Path) -> dict:
    """Names from the registry. Path is the file's current path under root (read-only)."""
    names = _case_registry_names()
    reg: dict = {}
    root = Path(root).resolve()
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _AUDIT_SKIP_DIRS]
        base = Path(dirpath)
        for filename in files:
            if not filename.lower().endswith(".md"):
                continue
            path = base / filename
            fid = _case_file_id(path.read_text(encoding="utf-8"))
            if not fid or not _CASE_ID_RE.fullmatch(fid) or fid not in names or fid in reg:
                continue
            rel = path.relative_to(root).as_posix()
            reg[fid] = {"name": names[fid], "path": rel, "old_names": []}
    return reg


def _print_case_plan(result: dict) -> None:
    counts = {"assign": 0, "match": 0, "update": 0, "register": 0, "lead": len(result.get("lead") or [])}
    for item in result.get("auto") or []:
        action = item.get("action")
        if action == "update-registry":
            action = "update"
        if action in counts:
            counts[action] += 1
    print(
        "assign={assign} match={match} update={update} register={register} lead={lead}".format(**counts)
    )
    for item in result.get("auto") or []:
        if item.get("action") == "leave":
            continue
        print("plan\t" + json.dumps(item, ensure_ascii=False))
    for item in result.get("lead") or []:
        print("lead\t" + json.dumps(item, ensure_ascii=False))


def _unregistered_rows(root: Path) -> list[dict]:
    """Md under root whose file_id is absent from the registry. Read-only.

    no_id rows carry a gen_id() candidate and are not written.
    has_id rows keep the id already in the file. gen_id is not asked to register.
    """
    registered = set(_case_registry_names())
    used = set(registered)
    rows = []
    root = Path(root).resolve()
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _AUDIT_SKIP_DIRS]
        base = Path(dirpath)
        for filename in files:
            if not filename.lower().endswith(".md"):
                continue
            path = base / filename
            rel = path.relative_to(root).as_posix()
            fid = _case_file_id(path.read_text(encoding="utf-8"))
            if fid and _CASE_ID_RE.fullmatch(fid):
                if fid in registered:
                    continue
                rows.append({"path": rel, "kind": "has_id", "file_id": fid})
                continue
            candidate = ""
            for _ in range(100):
                candidate = gen_id(length=10)
                if candidate not in used:
                    used.add(candidate)
                    break
            else:
                raise RuntimeError("gen_id candidate collided")
            rows.append({"path": rel, "kind": "no_id", "candidate": candidate})
    rows.sort(key=lambda row: row["path"])
    return rows


def _print_unregistered(rows: list[dict]) -> None:
    no_id = sum(1 for row in rows if row["kind"] == "no_id")
    has_id = sum(1 for row in rows if row["kind"] == "has_id")
    print(f"no_id={no_id} has_id={has_id}")
    for row in rows:
        if row["kind"] == "no_id":
            print(f"plan\t{row['path']}\t{row['candidate']}")
        else:
            print(f"has_id\t{row['path']}\t{row['file_id']}")


def main(argv=None) -> int:
    """split-cases and unregistered are dry-run only. --apply writes nothing."""
    import argparse
    import sys
    import tempfile
    ap = argparse.ArgumentParser(prog="code-harness.id")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("split-cases", "unregistered"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--path", required=True)
        cmd.add_argument("--dry-run", action="store_true", help="accepted; this command is always read-only")
        cmd.add_argument("--apply", action="store_true", help="refused")
    args = ap.parse_args(argv)
    if args.apply:
        print(f"refused: {args.cmd} --apply is not implemented; dry-run only", file=sys.stderr)
        return 2
    if args.cmd == "unregistered":
        root = Path(args.path).resolve()
        if not root.is_dir():
            print(f"refused: not a directory: {root}", file=sys.stderr)
            return 2
        _print_unregistered(_unregistered_rows(root))
        return 0
    if args.cmd != "split-cases":
        return 2
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"refused: not a directory: {root}", file=sys.stderr)
        return 2
    backup = Path(tempfile.mkdtemp(prefix="split-cases-dry-"))
    try:
        result = split_id_cases(root, _registry_view_for_root(root), backup, dry_run=True)
    except RuntimeError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    finally:
        try:
            backup.rmdir()
        except OSError:
            print(f"refused: dry-run left files in {backup}", file=sys.stderr)
            return 2
    _print_case_plan(result)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
