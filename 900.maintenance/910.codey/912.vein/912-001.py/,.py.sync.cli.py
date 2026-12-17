"""
file_id: "pyf9fe55a6"
CLI 전체 동기화 허브
- Memory:   DISABLED (2026-08-04) — 922.memory ↔ CLI memory hubs no-op
- Commands: ~/.claude/commands/ ↔ 921-000.cskill/ (양방향, hash 기준)
- Skills:   ~/.claude/skills/  ↔ 921-100~400/ (양방향, hash 기준)
- 동기화 기준: 내용 해시 비교 (mtime 무시 — git/obsidian이 mtime을 변경하므로)
  ※ Gemini/Codex/Grok/Cursor 허브는 mtime 최신 우선 (해시 동일 시 skip) — memory OFF
"""

import os
import re
import sys
import shutil
import hashlib
import json
import argparse
from pathlib import Path
from datetime import datetime

# Vault 루트: 환경변수 > __file__ 위치 추정 (절대경로 하드코딩 제거)
# script: vault/900.maintenance/910.codey/912.vein/912-001.py/,.py.sync.cli.py
# parents: [0]=912-001.py [1]=912.vein [2]=910.codey [3]=900.maintenance [4]=vault
_VAULT = Path(os.environ.get("OBSIDIAN_VAULT_ROOT") or next((p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir()), Path(__file__).resolve().parents[4]))

# ── 자동 탐지 (접미사 기반 — 번호 변경 시 코드 수정 불필요) ──
import importlib.util as _ilu
# [[910.codey]] - 코드 인프라
_CC = _VAULT / "900.maintenance/910.codey/915.code-harness"
_FT_SPEC = _ilu.spec_from_file_location("sync_cli_ft", str(_CC / ",.code-harness.file-tracker.py"))
_FT = _ilu.module_from_spec(_FT_SPEC)
sys.modules[_FT_SPEC.name] = _FT
_FT_SPEC.loader.exec_module(_FT)


def _resolve_tool_fast(file_id: str):
    """알려진 도구 file_id 를 file-tracker 디스크/별칭 캐시로 즉시 해석.
    캐시 히트 시 비싼 식별자 레지스트리 _load()(수만 회 nt._getfinalpathname realpath
    스캔)를 건너뛴다. 캐시 미스 시 기존 _FT.resolve() 로 폴백 — 반환 경로 동일."""
    hit = _FT._resolve_file_id_fast(file_id)
    return hit if hit is not None else _FT.resolve(file_id)


def _no_window_kwargs() -> dict:
    import subprocess
    kw = {}
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kw["startupinfo"] = si
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kw


_spec = _ilu.spec_from_file_location("discover",
    # @910.codey — 코드 인프라
    str(_resolve_tool_fast("rxwg5b5556")))
_disc = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_disc)

_SKILL = _VAULT / _disc.find("920.prompt", "skill")

_CC_PROJECT_SLUG = str(_VAULT).replace(":\\", "--").replace("\\", "-").replace("/", "-").strip("-")
CC_MEMORY = Path.home() / ".claude" / "projects" / _CC_PROJECT_SLUG / "memory"
# 948.mistake: 로컬 에이전트 실수·교훈 SSOT (Claude/Gemini/Codex/Grok/Cursor 공유)
# [[930.agent]] - AI 작업공간
VAULT_MEMORY = _VAULT / "900.maintenance/940.llm-wiki/948.mistake"
MANIFEST = VAULT_MEMORY / ".sync_manifest.json"

GEMINI_MEMORY = Path.home() / ".gemini" / "memory"
GEMINI_VAULT = VAULT_MEMORY
GEMINI_FILE = "GEMINI.md"

CODEX_MEMORY = Path.home() / ".codex" / "memories"
CODEX_VAULT = VAULT_MEMORY
CODEX_AGENTS = _VAULT / "AGENTS.md"

GROK_VAULT = VAULT_MEMORY

# Cursor: project-scoped memory next to agent-transcripts (Claude/Grok와 동일 패턴)
CURSOR_PROJECT_SLUG = str(_VAULT).replace(":\\", "-").replace("\\", "-").replace("/", "-").strip("-")
CURSOR_MEMORY = Path.home() / ".cursor" / "projects" / CURSOR_PROJECT_SLUG / "memory"
CURSOR_VAULT = VAULT_MEMORY

CODEX_SKILLS = Path.home() / ".codex" / "skills"
CODEX_SKILL_VALIDATOR = CODEX_SKILLS / ".system" / "skill-creator" / "scripts" / "quick_validate.py"
CODEX_SKILL_MIRROR = Path.home() / ".codex" / "workspaces" / "obsidian-space" / "931.tools" / "codex-skill-mirror"
CODEX_SKILL_ALLOWLIST = ("obsidian-vault-workspace",)
CODEX_WORKSPACE_SKILL = CODEX_SKILLS / "obsidian-vault-workspace"
CODEX_SKILLS_MANIFEST = _SKILL / ".codex_skills_sync_manifest.json"
_CODEX_SKILL_SKIP_DIRS = {"__pycache__", ".git", ".mypy_cache", ".pytest_cache", "node_modules"}
_CODEX_SKILL_SKIP_SUFFIXES = {".pyc", ".pyo", ".tmp", ".log"}
_CODEX_921_FLAT_PREFIX = "921.skill--"

CC_COMMANDS = Path.home() / ".claude" / "commands"
VAULT_COMMANDS_DIRS = [
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "cskill"),
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "taskill"),
]
COMMANDS_MANIFEST = _SKILL / ".commands_sync_manifest.json"

CC_SKILLS = Path.home() / ".claude" / "skills"
VAULT_SKILL_DIRS = [
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "wfskill"),
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "txskill"),
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "taskill"),
    _VAULT / _disc.find_sub(_disc.find("920.prompt", "skill"), "corskill"),
]
SKILLS_MANIFEST = _SKILL / ".skills_sync_manifest.json"

SYNC_PATTERN = ",.memory.*.md"
INDEX_FILE = "MEMORY.md"
_SKIP_FILES = {"desktop.ini", ".gitkeep", "948.mistake.md", ".sync_manifest.json"}
_SKIP_PREFIX = "README."

# 922.memory is retired. Memory hub sync stays off. Skills and commands sync still run.
MEMORY_SYNC_ENABLED = False
# 2026-11-08: 940.llm-wiki (931.raw, 933.wiki, 948.mistake) MUST NEVER sync with CLI local memories
# (~/.claude, ~/.gemini, ~/.codex, ~/.cursor, ~/.grok) to prevent massive token waste on every CLI turn.
LLM_WIKI_SYNC_FORBIDDEN = True


def _memory_sync_disabled(label: str, dry_run: bool = False) -> int:
    prefix = "[DRY] " if dry_run else ""
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] {prefix}{label}: DISABLED (MEMORY_SYNC_ENABLED=False)")
    return 0


def file_hash(path: Path) -> str:
    """파일 내용의 SHA-256 해시."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest() -> dict:
    """마지막 동기화 시점의 해시 기록 로드."""
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def save_manifest(manifest: dict):
    """동기화 해시 기록 저장."""
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def get_memory_files(folder: Path) -> dict[str, Path]:
    """폴더에서 메모리 파일 목록."""
    files = {}
    for f in folder.glob(SYNC_PATTERN):
        files[f.name] = f
    idx = folder / INDEX_FILE
    if idx.exists():
        files[INDEX_FILE] = idx
    return files


def run_sync(dry_run: bool = False, direction: str = "both"):
    """양방향 동기화 실행. 내용 해시 기반."""
    if not MEMORY_SYNC_ENABLED:
        return _memory_sync_disabled("memory sync (CC↔vault)", dry_run)
    if not CC_MEMORY.parent.exists():
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] Memory sync: skipped (.claude removed)")
        return 0
    VAULT_MEMORY.mkdir(parents=True, exist_ok=True)

    cc_files = get_memory_files(CC_MEMORY)
    vault_files = get_memory_files(VAULT_MEMORY)
    all_names = sorted(set(cc_files.keys()) | set(vault_files.keys()))
    manifest = load_manifest()

    actions = []
    prefix = "[DRY] " if dry_run else ""
    new_manifest = {}

    for name in all_names:
        cc_path = CC_MEMORY / name
        vault_path = VAULT_MEMORY / name
        cc_exists = cc_path.exists()
        vault_exists = vault_path.exists()

        # MEMORY.md: 양방향 동기화 (mtime 최신 우선)
        if name == INDEX_FILE:
            if cc_exists and vault_exists:
                cc_h = file_hash(cc_path)
                vault_h = file_hash(vault_path)
                if cc_h != vault_h:
                    if vault_path.stat().st_mtime >= cc_path.stat().st_mtime:
                        actions.append(f"{prefix}UPDATE {name} → cc/ (vault SSOT)")
                        if not dry_run:
                            shutil.copy2(vault_path, cc_path)
                        new_manifest[name] = vault_h
                    else:
                        actions.append(f"{prefix}UPDATE {name} → vault/ (CC newer)")
                        if not dry_run:
                            shutil.copy2(cc_path, vault_path)
                        new_manifest[name] = cc_h
                else:
                    new_manifest[name] = vault_h
            elif vault_exists:
                actions.append(f"{prefix}NEW  {name} → cc/")
                if not dry_run:
                    shutil.copy2(vault_path, cc_path)
                new_manifest[name] = file_hash(vault_path)
            elif cc_exists:
                actions.append(f"{prefix}NEW  {name} → vault/")
                if not dry_run:
                    shutil.copy2(cc_path, vault_path)
                new_manifest[name] = file_hash(cc_path)
            continue

        cc_h = file_hash(cc_path) if cc_exists else None
        vault_h = file_hash(vault_path) if vault_exists else None
        prev_h = manifest.get(name)

        # 양쪽 내용 동일 → 스킵
        if cc_h and vault_h and cc_h == vault_h:
            new_manifest[name] = cc_h
            continue

        # 한쪽만 존재
        if cc_exists and not vault_exists:
            actions.append(f"{prefix}PRUNE {name} from cc/ (pruned)")
            if not dry_run:
                cc_path.unlink()
            continue
        if vault_exists and not cc_exists:
            if direction in ("both", "vault-to-cc"):
                actions.append(f"{prefix}NEW  {name} → cc/")
                if not dry_run:
                    shutil.copy2(vault_path, cc_path)
                new_manifest[name] = vault_h
            continue

        # 양쪽 다르고 양쪽 존재 → manifest로 변경 측 판별
        cc_changed = (prev_h is None) or (cc_h != prev_h)
        vault_changed = (prev_h is None) or (vault_h != prev_h)

        if cc_changed and not vault_changed:
            # CC만 변경
            if direction in ("both", "cc-to-vault"):
                actions.append(f"{prefix}UPDATE {name} → vault/ (CC changed)")
                if not dry_run:
                    shutil.copy2(cc_path, vault_path)
                new_manifest[name] = cc_h
        elif vault_changed and not cc_changed:
            # Vault만 변경
            if direction in ("both", "vault-to-cc"):
                actions.append(f"{prefix}UPDATE {name} → cc/ (vault changed)")
                if not dry_run:
                    shutil.copy2(vault_path, cc_path)
                new_manifest[name] = vault_h
        else:
            # 양쪽 다 변경 (충돌) → mtime 최신 우선
            cc_mt = cc_path.stat().st_mtime
            vault_mt = vault_path.stat().st_mtime
            if cc_mt >= vault_mt:
                actions.append(f"{prefix}CONFLICT {name} → vault/ (CC newer mtime)")
                if not dry_run:
                    shutil.copy2(cc_path, vault_path)
                new_manifest[name] = cc_h
            else:
                actions.append(f"{prefix}CONFLICT {name} → cc/ (vault newer mtime)")
                if not dry_run:
                    shutil.copy2(vault_path, cc_path)
                new_manifest[name] = vault_h

    # 결과 출력
    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Memory sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Memory sync: no changes")

    if not dry_run:
        save_manifest(new_manifest)

    return len(actions)


def run_gemini_sync(dry_run: bool = False) -> int:
    """948.mistake/ ↔ ~/.gemini/memory/ 전체 파일 양방향 동기화 (mtime 최신 우선)."""
    if not MEMORY_SYNC_ENABLED:
        return _memory_sync_disabled("gemini memory sync", dry_run)
    GEMINI_VAULT.mkdir(parents=True, exist_ok=True)
    GEMINI_MEMORY.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    actions = []

    vault_files = get_memory_files(GEMINI_VAULT)
    mem_files   = get_memory_files(GEMINI_MEMORY)
    all_names   = sorted(set(vault_files.keys()) | set(mem_files.keys()))

    for name in all_names:
        vf = GEMINI_VAULT / name
        mf = GEMINI_MEMORY / name
        v_exists = vf.exists()
        m_exists = mf.exists()

        if v_exists and m_exists:
            if file_hash(vf) == file_hash(mf):
                continue
            if vf.stat().st_mtime >= mf.stat().st_mtime:
                actions.append(f"{prefix}UPDATE {name} (vault→gemini)")
                if not dry_run:
                    shutil.copy2(vf, mf)
            else:
                actions.append(f"{prefix}UPDATE {name} (gemini→vault)")
                if not dry_run:
                    shutil.copy2(mf, vf)
        elif v_exists:
            actions.append(f"{prefix}NEW {name} (vault→gemini)")
            if not dry_run:
                shutil.copy2(vf, mf)
        else:
            actions.append(f"{prefix}PRUNE {name} (gemini→pruned)")
            if not dry_run:
                mf.unlink()

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Gemini sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Gemini sync: no changes")
    return len(actions)


def run_codex_sync(dry_run: bool = False) -> int:
    """948.mistake/ ↔ ~/.codex/memories/ 전체 파일 양방향 동기화 (mtime 최신 우선)."""
    if not MEMORY_SYNC_ENABLED:
        return _memory_sync_disabled("codex memory sync", dry_run)
    if not CODEX_MEMORY.parent.exists():
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] Codex sync: skipped (.codex removed)")
        return 0
    CODEX_VAULT.mkdir(parents=True, exist_ok=True)
    CODEX_MEMORY.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    actions = []

    vault_files = get_memory_files(CODEX_VAULT)
    mem_files   = get_memory_files(CODEX_MEMORY)
    all_names   = sorted(set(vault_files.keys()) | set(mem_files.keys()))

    for name in all_names:
        vf = CODEX_VAULT / name
        mf = CODEX_MEMORY / name
        v_exists = vf.exists()
        m_exists = mf.exists()

        if v_exists and m_exists:
            if file_hash(vf) == file_hash(mf):
                continue
            if vf.stat().st_mtime >= mf.stat().st_mtime:
                actions.append(f"{prefix}UPDATE {name} (vault→codex)")
                if not dry_run:
                    shutil.copy2(vf, mf)
            else:
                actions.append(f"{prefix}UPDATE {name} (codex→vault)")
                if not dry_run:
                    shutil.copy2(mf, vf)
        elif v_exists:
            actions.append(f"{prefix}NEW {name} (vault→codex)")
            if not dry_run:
                shutil.copy2(vf, mf)
        else:
            actions.append(f"{prefix}PRUNE {name} (codex→pruned)")
            if not dry_run:
                mf.unlink()

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Codex sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Codex sync: no changes")
    return len(actions)


def find_grok_memory_dir() -> Path:
    grok_base = Path.home() / ".grok" / "memory"
    grok_base.mkdir(parents=True, exist_ok=True)
    
    # 1. 기존 폴더 탐색
    vault_slug = _VAULT.name or "obsidian-llm-wiki-os"
    for p in grok_base.iterdir():
        if p.is_dir() and p.name.startswith(vault_slug):
            return p
            
    # 2. 없을 경우 해시를 활용해 생성 규칙에 맞게 반환
    import hashlib
    id_source = str(_VAULT.resolve())
    digest8 = hashlib.sha256(id_source.encode("utf-8")).hexdigest()[:8]
    target_dir = grok_base / f"{vault_slug}-{digest8}"
    return target_dir


def run_grok_sync(dry_run: bool = False) -> int:
    """948.mistake/ ↔ ~/.grok/memory/<project-slug>-<hash8>/ 전체 파일 양방향 동기화 (mtime 최신 우선)."""
    if not MEMORY_SYNC_ENABLED:
        return _memory_sync_disabled("grok memory sync", dry_run)
    GROK_VAULT.mkdir(parents=True, exist_ok=True)
    grok_mem_dir = find_grok_memory_dir()
    grok_mem_dir.mkdir(parents=True, exist_ok=True)
    
    prefix = "[DRY] " if dry_run else ""
    actions = []
    
    vault_files = get_memory_files(GROK_VAULT)
    mem_files   = get_memory_files(grok_mem_dir)
    all_names   = sorted(set(vault_files.keys()) | set(mem_files.keys()))
    
    for name in all_names:
        vf = GROK_VAULT / name
        mf = grok_mem_dir / name
        v_exists = vf.exists()
        m_exists = mf.exists()
        
        if v_exists and m_exists:
            if file_hash(vf) == file_hash(mf):
                continue
            if vf.stat().st_mtime >= mf.stat().st_mtime:
                actions.append(f"{prefix}UPDATE {name} (vault→grok)")
                if not dry_run:
                    shutil.copy2(vf, mf)
            else:
                actions.append(f"{prefix}UPDATE {name} (grok→vault)")
                if not dry_run:
                    shutil.copy2(mf, vf)
        elif vf.exists():
            actions.append(f"{prefix}NEW {name} (vault→grok)")
            if not dry_run:
                shutil.copy2(vf, mf)
        else:
            actions.append(f"{prefix}PRUNE {name} (grok→pruned)")
            if not dry_run:
                mf.unlink()
                
    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Grok sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Grok sync: no changes")
    return len(actions)


def run_cursor_sync(dry_run: bool = False) -> int:
    """948.mistake/ ↔ ~/.cursor/projects/<slug>/memory/ 전체 파일 양방향 동기화 (mtime 최신 우선)."""
    if not MEMORY_SYNC_ENABLED:
        return _memory_sync_disabled("cursor memory sync", dry_run)
    CURSOR_VAULT.mkdir(parents=True, exist_ok=True)
    CURSOR_MEMORY.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    actions = []

    vault_files = get_memory_files(CURSOR_VAULT)
    mem_files   = get_memory_files(CURSOR_MEMORY)
    all_names   = sorted(set(vault_files.keys()) | set(mem_files.keys()))

    for name in all_names:
        vf = CURSOR_VAULT / name
        mf = CURSOR_MEMORY / name
        v_exists = vf.exists()
        m_exists = mf.exists()

        if v_exists and m_exists:
            if file_hash(vf) == file_hash(mf):
                continue
            if vf.stat().st_mtime >= mf.stat().st_mtime:
                actions.append(f"{prefix}UPDATE {name} (vault→cursor)")
                if not dry_run:
                    shutil.copy2(vf, mf)
            else:
                actions.append(f"{prefix}UPDATE {name} (cursor→vault)")
                if not dry_run:
                    shutil.copy2(mf, vf)
        elif v_exists:
            actions.append(f"{prefix}NEW {name} (vault→cursor)")
            if not dry_run:
                shutil.copy2(vf, mf)
        else:
            actions.append(f"{prefix}PRUNE {name} (cursor→pruned)")
            if not dry_run:
                mf.unlink()

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Cursor sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Cursor sync: no changes")
    return len(actions)


def _iter_codex_skill_files(root: Path):
    """Yield syncable files for an allow-listed folder-shaped Codex skill."""
    for path in sorted(root.rglob("*")):
        rel_parts = set(path.relative_to(root).parts)
        if rel_parts & _CODEX_SKILL_SKIP_DIRS:
            continue
        if not path.is_file():
            continue
        if path.name in _SKIP_FILES:
            continue
        if path.suffix.lower() in _CODEX_SKILL_SKIP_SUFFIXES:
            continue
        yield path


def _codex_skill_tree_hash(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): file_hash(p)
        for p in _iter_codex_skill_files(root)
    }


def _iter_921_skill_files(root: Path):
    """Yield vault 921.skill markdown files that should be mirrored into Codex."""
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if any(part.endswith(".log") or part.startswith("921-900.maskill") for part in rel.parts):
            continue
        if path.name in _SKIP_FILES:
            continue
        if path.suffix.lower() not in {".md"}:
            continue
        yield path


def _flat_921_name(rel: str) -> str:
    """Encode a 921.skill relative path as a root-level mirror filename."""
    return _CODEX_921_FLAT_PREFIX + rel.replace("\\", "/").replace("/", "--")


def _sync_921_flat_files(dry_run: bool) -> list[str]:
    """Mirror vault 921.skill/*.md into root-level files in obsidian-vault-workspace."""
    actions: list[str] = []
    prefix = "[DRY] " if dry_run else ""
    src_root = _SKILL
    dst_root = CODEX_WORKSPACE_SKILL

    if not dry_run:
        dst_root.mkdir(parents=True, exist_ok=True)

    src_files = {p.relative_to(src_root).as_posix(): p for p in _iter_921_skill_files(src_root)}
    dst_files = {}
    if dst_root.exists():
        dst_files = {
            p.name: p
            for p in sorted(dst_root.glob(f"{_CODEX_921_FLAT_PREFIX}*.md"))
            if p.is_file()
        }

    for rel, sp in src_files.items():
        flat_name = _flat_921_name(rel)
        dp = dst_root / flat_name
        if not dp.exists():
            actions.append(f"{prefix}NEW  921.skill/{rel} -> obsidian-vault-workspace/")
            if not dry_run:
                shutil.copy2(sp, dp)
            continue
        if file_hash(sp) != file_hash(dp):
            actions.append(f"{prefix}UPDATE 921.skill/{rel} -> obsidian-vault-workspace/")
            if not dry_run:
                shutil.copy2(sp, dp)

    valid_flat_names = {_flat_921_name(rel) for rel in src_files}
    for flat_name, dp in sorted(dst_files.items()):
        if flat_name in valid_flat_names:
            continue
        actions.append(f"{prefix}DELETE stale flat 921.skill mirror {flat_name}")
        if not dry_run:
            resolved = dp.resolve()
            ref_root = dst_root.resolve()
            if ref_root not in resolved.parents and resolved != ref_root:
                raise RuntimeError(f"Refusing stale flat mirror delete outside {ref_root}: {resolved}")
            dp.unlink()

    return actions


def _validate_codex_skill(skill_dir: Path) -> str:
    if not CODEX_SKILL_VALIDATOR.exists():
        return f"validator missing: {CODEX_SKILL_VALIDATOR}"
    import subprocess
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(CODEX_SKILL_VALIDATOR), str(skill_dir)],
        cwd=str(_VAULT),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        **_no_window_kwargs(),
    )
    message = (result.stdout or result.stderr or "").strip()
    if result.returncode != 0:
        raise RuntimeError(f"Codex skill validation failed for {skill_dir}: {message}")
    return message or "Skill is valid!"


def _mirror_codex_skill(src: Path, dst: Path, dry_run: bool) -> list[str]:
    """Mirror live allow-listed Codex skill folder to external workspace only."""
    actions: list[str] = []
    prefix = "[DRY] " if dry_run else ""

    if not dry_run:
        dst.mkdir(parents=True, exist_ok=True)

    src_files = {p.relative_to(src).as_posix(): p for p in _iter_codex_skill_files(src)}
    dst_files = {}
    if dst.exists():
        dst_files = {p.relative_to(dst).as_posix(): p for p in _iter_codex_skill_files(dst)}

    for rel, sp in src_files.items():
        dp = dst / rel
        if not dp.exists():
            actions.append(f"{prefix}NEW  {src.name}/{rel} -> codex-skill-mirror/")
            if not dry_run:
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(sp, dp)
            continue
        if file_hash(sp) != file_hash(dp):
            actions.append(f"{prefix}UPDATE {src.name}/{rel} -> codex-skill-mirror/")
            if not dry_run:
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(sp, dp)

    for rel, dp in sorted(dst_files.items()):
        if rel in src_files:
            continue
        actions.append(f"{prefix}DELETE mirror stale {src.name}/{rel}")
        if not dry_run:
            # Only delete stale files inside the allow-listed mirror subtree.
            resolved = dp.resolve()
            mirror_root = dst.resolve()
            if mirror_root not in resolved.parents and resolved != mirror_root:
                raise RuntimeError(f"Refusing stale mirror delete outside {mirror_root}: {resolved}")
            dp.unlink()

    return actions


def run_codex_skills_sync(dry_run: bool = False) -> int:
    """Validate and mirror explicitly allow-listed global Codex runtime skills.

    This intentionally does not sync the whole ~/.codex/skills tree. The live
    runtime skill is the source of truth; the mirror is only an external
    workspace copy for inspection/recovery and Obsidian-safe tracking.
    """
    actions: list[str] = []
    if not CODEX_SKILLS.parent.exists():
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] Codex skills sync: skipped (.codex removed)")
        return 0
    manifest = _load_manifest(CODEX_SKILLS_MANIFEST)
    new_manifest = {}

    for name in CODEX_SKILL_ALLOWLIST:
        src = CODEX_SKILLS / name
        if not src.is_dir():
            actions.append(f"{'[DRY] ' if dry_run else ''}MISSING codex skill: {src}")
            continue
        if name == "obsidian-vault-workspace":
            actions.extend(_sync_921_flat_files(dry_run=dry_run))
        validation = _validate_codex_skill(src)
        tree_hash = _codex_skill_tree_hash(src)
        prev_hash = manifest.get(name)
        if prev_hash != tree_hash:
            actions.append(f"{'[DRY] ' if dry_run else ''}TRACK {name} ({len(tree_hash)} files; {validation})")
        mirror_dst = CODEX_SKILL_MIRROR / name
        actions.extend(_mirror_codex_skill(src, mirror_dst, dry_run=dry_run))
        new_manifest[name] = tree_hash

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] Codex skills sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] Codex skills sync: no changes")

    if not dry_run:
        _save_manifest(CODEX_SKILLS_MANIFEST, new_manifest)
    return len(actions)


def _load_manifest(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8-sig"))
    return {}


def _save_manifest(path: Path, manifest: dict):
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def _get_flat_files(folder: Path) -> dict[str, Path]:
    """폴더에서 동기화 대상 .md 파일 목록 (README, desktop.ini 제외)."""
    result = {}
    for f in folder.glob("*.md"):
        if f.name in _SKIP_FILES or f.name.startswith(_SKIP_PREFIX):
            continue
        result[f.name] = f
    return result


def _run_flat_sync(
    label: str,
    src_dir: Path,
    dst_dir: Path,
    manifest_path: Path,
    dry_run: bool = False,
    vault_ssot: bool = False,
) -> int:
    """두 폴더 간 .md 파일 양방향 동기화 (hash 기준). src/dst 대칭.

    vault_ssot=True: src(vault)에 없는 파일은 dst(.claude)에서 무조건 삭제 (manifest 무시).
    """
    src_dir.mkdir(parents=True, exist_ok=True)
    dst_dir.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    manifest = _load_manifest(manifest_path)
    new_manifest = {}
    actions = []

    src_files = _get_flat_files(src_dir)
    dst_files = _get_flat_files(dst_dir)
    all_names = sorted(set(src_files) | set(dst_files))

    for name in all_names:
        sp = src_dir / name
        dp = dst_dir / name
        s_exists = sp.exists()
        d_exists = dp.exists()
        s_h = file_hash(sp) if s_exists else None
        d_h = file_hash(dp) if d_exists else None
        prev_h = manifest.get(name)

        if s_h and d_h and s_h == d_h:
            new_manifest[name] = s_h
            continue

        if s_exists and not d_exists:
            if name in manifest:
                actions.append(f"{prefix}DELETE {name} ← {label}-src (dst deleted)")
                if not dry_run:
                    sp.unlink()
            else:
                actions.append(f"{prefix}NEW  {name} → {label}-dst/")
                if not dry_run:
                    shutil.copy2(sp, dp)
                new_manifest[name] = s_h
        elif d_exists and not s_exists:
            if vault_ssot or name in manifest:
                reason = "vault SSOT" if vault_ssot else "src deleted"
                actions.append(f"{prefix}DELETE {name} ← {label}-dst ({reason})")
                if not dry_run:
                    dp.unlink()
            else:
                actions.append(f"{prefix}NEW  {name} → {label}-src/")
                if not dry_run:
                    shutil.copy2(dp, sp)
                new_manifest[name] = d_h
        else:
            s_changed = (prev_h is None) or (s_h != prev_h)
            d_changed = (prev_h is None) or (d_h != prev_h)
            if s_changed and not d_changed:
                actions.append(f"{prefix}UPDATE {name} → {label}-dst/ (src changed)")
                if not dry_run:
                    shutil.copy2(sp, dp)
                new_manifest[name] = s_h
            elif d_changed and not s_changed:
                actions.append(f"{prefix}UPDATE {name} → {label}-src/ (dst changed)")
                if not dry_run:
                    shutil.copy2(dp, sp)
                new_manifest[name] = d_h
            else:
                # 충돌 — mtime 최신 우선
                if sp.stat().st_mtime >= dp.stat().st_mtime:
                    actions.append(f"{prefix}CONFLICT {name} → {label}-dst/ (src newer)")
                    if not dry_run:
                        shutil.copy2(sp, dp)
                    new_manifest[name] = s_h
                else:
                    actions.append(f"{prefix}CONFLICT {name} → {label}-src/ (dst newer)")
                    if not dry_run:
                        shutil.copy2(dp, sp)
                    new_manifest[name] = d_h

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] {label} sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] {label} sync: no changes")

    if not dry_run:
        _save_manifest(manifest_path, new_manifest)
    return len(actions)


def run_commands_sync(dry_run: bool = False, allow_cc_new: bool = False) -> int:
    """vault 921-000.cskill + 921-200.taskill → ~/.claude/commands/ 동기화. **vault SSOT 기본 모드**.

    skills sync와 동일 정책:
      - vault = SSOT, .claude/commands는 미러
      - prefix-routed (`,.cskill.*` / `,.taskill.*`)이 .claude만 있으면 → 즉시 삭제
      - prefix 없는 global command (init, review 등 .claude 직접 작성)는 보호
      - allow_cc_new=True 시 옛 push 동작
    """
    _PREFIX_COMMANDS_MAP = {
        ",.cskill.":  VAULT_COMMANDS_DIRS[0],  # 921-000
        ",.taskill.": VAULT_COMMANDS_DIRS[1],  # 921-200
    }
    if not CC_COMMANDS.parent.exists():
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] commands sync: skipped (.claude removed)")
        return 0
    CC_COMMANDS.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    manifest = _load_manifest(COMMANDS_MANIFEST)
    actions: list[str] = []

    # --- vault → cc (forward) ---
    vault_files: dict[str, Path] = {}
    for vdir in VAULT_COMMANDS_DIRS:
        vault_files.update(_get_flat_files(vdir))

    for fname, src in vault_files.items():
        dst = CC_COMMANDS / fname
        h = file_hash(src)
        if not dst.exists():
            if not dry_run:
                shutil.copy2(src, dst)
                manifest[fname] = h
            actions.append(f"  ADD {fname} → commands/")
        elif file_hash(dst) != h:
            if not dry_run:
                shutil.copy2(src, dst)
                manifest[fname] = h
            actions.append(f"  UPDATE {fname} → commands/ (src changed)")

    # --- cc → vault (reverse, prefix routing) ---
    # vault SSOT 정책: 옵션 allow_cc_new 없으면 cc에만 있는 prefix-routed 파일은 즉시 삭제
    for cc_file in CC_COMMANDS.iterdir():
        if not cc_file.is_file() or cc_file.name in _SKIP_FILES or cc_file.name.startswith(_SKIP_PREFIX):
            continue
        if cc_file.name in vault_files:
            continue  # already handled above
        # route by prefix
        target_dir = next((d for pfx, d in _PREFIX_COMMANDS_MAP.items() if cc_file.name.startswith(pfx)), None)
        if target_dir is None:
            continue  # global command 보호 (init, review 등)
        if allow_cc_new and cc_file.name not in manifest:
            # 명시적 옵트인 + 진짜 신규 → vault로 push
            dst = target_dir / cc_file.name
            h = file_hash(cc_file)
            if not dst.exists():
                if not dry_run:
                    shutil.copy2(cc_file, dst)
                    manifest[cc_file.name] = h
                actions.append(f"  ADD {cc_file.name} → vault/{target_dir.name}/ (cc-new opt-in)")
            elif file_hash(dst) != h:
                if not dry_run:
                    shutil.copy2(cc_file, dst)
                    manifest[cc_file.name] = h
                actions.append(f"  UPDATE {cc_file.name} → vault/{target_dir.name}/ (cc changed)")
        else:
            # default: vault SSOT — .claude 잔존 즉시 삭제
            reason = "vault deleted" if cc_file.name in manifest else "vault SSOT (no manifest)"
            if not dry_run:
                cc_file.unlink()
                manifest.pop(cc_file.name, None)
            actions.append(f"  DELETE {cc_file.name} ← commands/ ({reason})")

    # --- orphan cleanup ---
    for fname in list(manifest):
        if fname not in vault_files and not (CC_COMMANDS / fname).exists():
            if not dry_run:
                del manifest[fname]

    if not dry_run:
        _save_manifest(COMMANDS_MANIFEST, manifest)
    now = datetime.now().strftime("%H:%M:%S")
    label = "commands sync"
    if actions:
        print(f"[{now}] {prefix}{label}: {len(actions)} changes")
        for a in actions:
            print(a)
    else:
        print(f"[{now}] {prefix}{label}: no changes")
    return len(actions)


def run_skills_sync(dry_run: bool = False, allow_cc_new: bool = False) -> int:
    """vault 921-* → ~/.claude/skills/ 동기화. **vault SSOT 기본 모드**.

    설계 원칙 (2026-04-19 gdrive-style 강화):
      1. vault = SSOT. .claude/skills는 미러.
      2. prefix-routed 파일 (`,.{type}skill.*`)이 .claude만 있으면 → 즉시 삭제 (OLD 잔존 방지).
      3. prefix 없는 global skill (debug-protocol, lecture-notes 등 .claude 직접 작성)은 보호.
      4. allow_cc_new=True 시 옛 동작 (`.claude → vault push`)으로 회귀 (수동 옵트인).

    이 정책으로 .claude의 OLD 파일이 vault rename 후 vault로 다시 복원되는 사고 원천 차단.
    """
    if not CC_SKILLS.parent.exists():
        now = datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] skills sync: skipped (.claude removed)")
        return 0
    CC_SKILLS.mkdir(parents=True, exist_ok=True)
    prefix = "[DRY] " if dry_run else ""
    manifest = _load_manifest(SKILLS_MANIFEST)
    new_manifest = {}
    actions = []

    _PREFIX_MAP = {
        ",.wfskill.": VAULT_SKILL_DIRS[0],  # 921-800 (워크플로우)
        ",.txskill.": VAULT_SKILL_DIRS[1],  # 921-100 (,.txskill.ob.plugin.* 포함)
        ",.taskill.": VAULT_SKILL_DIRS[2],  # 921-200
        ",.corskill.":  VAULT_SKILL_DIRS[3],  # 921-300 (페르소나)
    }

    # vault 파일 수집 (4개 폴더 통합, 이름 중복 시 마지막 우선)
    vault_files: dict[str, Path] = {}
    for d in VAULT_SKILL_DIRS:
        vault_files.update(_get_flat_files(d))

    cc_files = _get_flat_files(CC_SKILLS)
    all_names = sorted(set(vault_files) | set(cc_files))

    for name in all_names:
        vp = vault_files.get(name)
        cp = CC_SKILLS / name
        v_exists = vp is not None and vp.exists()
        c_exists = cp.exists()
        v_h = file_hash(vp) if v_exists else None
        c_h = file_hash(cp) if c_exists else None
        prev_h = manifest.get(name)

        if v_h and c_h and v_h == c_h:
            new_manifest[name] = v_h
            continue

        if v_exists and not c_exists:
            actions.append(f"{prefix}NEW  {name} → skills-cc/")
            if not dry_run:
                shutil.copy2(vp, cp)
            new_manifest[name] = v_h
        elif c_exists and not v_exists:
            # global skill (서브폴더형, prefix 없음)은 .claude 직접 작성된 것이라 보호
            is_prefix_routed = any(name.startswith(pfx) for pfx in _PREFIX_MAP)
            if not is_prefix_routed:
                continue  # global skill 보호
            if allow_cc_new and name not in manifest:
                # 명시적 옵트인 + 진짜 신규 (manifest에 없음) → vault로 push
                dst_dir = next((d for pfx, d in _PREFIX_MAP.items() if name.startswith(pfx)), None)
                dst_path = dst_dir / name
                actions.append(f"{prefix}NEW  {name} → skills-vault({dst_dir.name})/ (cc-new opt-in)")
                if not dry_run:
                    dst_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cp, dst_path)
                new_manifest[name] = c_h
            else:
                # default: vault SSOT — .claude 잔존 즉시 삭제
                reason = "vault deleted" if name in manifest else "vault SSOT (no manifest)"
                actions.append(f"{prefix}DELETE {name} ← skills-cc/ ({reason})")
                if not dry_run:
                    cp.unlink()
        else:
            v_changed = (prev_h is None) or (v_h != prev_h)
            c_changed = (prev_h is None) or (c_h != prev_h)
            if v_changed and not c_changed:
                actions.append(f"{prefix}UPDATE {name} → skills-cc/ (vault changed)")
                if not dry_run:
                    shutil.copy2(vp, cp)
                new_manifest[name] = v_h
            elif c_changed and not v_changed:
                dst_dir = next((d for pfx, d in _PREFIX_MAP.items() if name.startswith(pfx)), None)
                if dst_dir is None:
                    continue
                dst_path = dst_dir / name
                actions.append(f"{prefix}UPDATE {name} → skills-vault({dst_dir.name})/ (cc changed)")
                if not dry_run:
                    shutil.copy2(cp, dst_path)
                new_manifest[name] = c_h
            else:
                # 충돌 — mtime 최신 우선
                if vp.stat().st_mtime >= cp.stat().st_mtime:
                    actions.append(f"{prefix}CONFLICT {name} → skills-cc/ (vault newer)")
                    if not dry_run:
                        shutil.copy2(vp, cp)
                    new_manifest[name] = v_h
                else:
                    dst_dir = next((d for pfx, d in _PREFIX_MAP.items() if name.startswith(pfx)), None)
                    if dst_dir is None:
                        continue
                    dst_path = dst_dir / name
                    actions.append(f"{prefix}CONFLICT {name} → skills-vault({dst_dir.name})/ (cc newer)")
                    if not dry_run:
                        shutil.copy2(cp, dst_path)
                    new_manifest[name] = c_h

    now = datetime.now().strftime("%H:%M:%S")
    if actions:
        print(f"[{now}] skills sync: {len(actions)} changes")
        for a in actions:
            print(f"  {a}")
    else:
        print(f"[{now}] skills sync: no changes")

    if not dry_run:
        _save_manifest(SKILLS_MANIFEST, new_manifest)
    return len(actions)


# Root CLI handoff → 928.custom mirror. Root stays the CLI load path.
# Custom copy keeps its own file_id; body after the mirror mark is the root file.
ROOT_CUSTOM_MIRRORS = (
    ("GEMINI.md", ",.custom.cli.gemini.md", "custgemcli1"),
    ("GROK.md", ",.custom.cli.grok.md", "custgrkcli1"),
    ("CLAUDE.md", ",.custom.cli.claude.md", "custcldcli1"),
    ("CODEX.md", ",.custom.cli.codex.md", "custcdxcli1"),
    ("AGENTS.md", ",.custom.cli.agents.md", "custagtcli1"),
    ("CURSOR.md", ",.custom.cli.cursor.md", "custcurcli1"),
)
# [[920.prompt]] - 프롬프트
_CUSTOM_DIR = _VAULT / "900.maintenance/920.prompt/928.custom"


def _front_file_id(text: str) -> str:
    m = re.search(r'^file_id:\s*"([^"]+)"', text, re.M)
    return m.group(1) if m else ""


def run_custom_prompt_mirror(dry_run: bool = False) -> int:
    """Copy GEMINI/GROK/CLAUDE/CODEX/AGENTS.md into 928.custom under ,.custom.cli.* names."""
    now = datetime.now().strftime("%Y-%m-%dT%H:%M")
    n = 0
    for root_name, custom_name, seed_id in ROOT_CUSTOM_MIRRORS:
        src = _VAULT / root_name
        dst = _CUSTOM_DIR / custom_name
        if not src.is_file():
            print(f"[custom-mirror] missing {root_name}")
            continue
        payload = src.read_text(encoding="utf-8")
        mark = f"<!-- mirror: {root_name} -->"
        fid = seed_id
        if dst.is_file():
            old = dst.read_text(encoding="utf-8")
            fid = _front_file_id(old) or seed_id
            if mark in old and old.split(mark, 1)[1].lstrip("\r\n") == payload:
                continue
        stem = root_name[:-3].lower()
        header = (
            "---\n"
            f'title: ",.custom.cli.{stem}"\n'
            "aliases:\n"
            f'  - "{root_name} custom-prompt copy"\n'
            f'file_id: "{fid}"\n'
            "type:\n"
            '  - "custom"\n'
            f'source_file: "{root_name}"\n'
            "calender: 2026-10-02\n"
            "created_date: 2026-10-02T01:55\n"
            f"modified_date: {now}\n"
            "---\n\n"
            f"{mark}\n"
        )
        print(f"[custom-mirror] {root_name} -> {custom_name}")
        n += 1
        if dry_run:
            continue
        dst.write_text(header + payload, encoding="utf-8", newline="\n")
    return n


def run_herdr_agent_model_ssot_sync(dry_run: bool = False) -> int:
    """Enforce Gemini 4 Carbon/Neon/Argon/Hydrogen SSOT across .agents/agents/*/agent.md and %LOCALAPPDATA%/VaultCli/prompts."""
    n = 0
    agents_dir = _VAULT / ".agents" / "agents"
    if agents_dir.is_dir():
        for ag_md in sorted(agents_dir.glob("*/agent.md")):
            txt = ag_md.read_text(encoding="utf-8", errors="replace")
            updated = txt.replace("gemini-4-hydrogen-preview", "gemini-4-hydrogen-high").replace(
                "gemini-3.8-flash-high", "gemini-4-hydrogen-high"
            )
            if ag_md.parent.name == "leader":
                updated = (
                    updated.replace("(Gemini 4 Carbon High)", "(Gemini 4 Neon XHigh)")
                    .replace("(Gemini 4 Argon High)", "(Gemini 4 Neon XHigh)")
                    .replace(
                        "`gemini-4-carbon-high` (`Gemini 4 Carbon (High)`)",
                        "`gemini-4-neon-xhigh` (`Gemini 4 Neon (XHigh)`)",
                    )
                    .replace(
                        "`gemini-4-argon-high` (`Gemini 4 Argon (High)`)",
                        "`gemini-4-neon-xhigh` (`Gemini 4 Neon (XHigh)`)",
                    )
                )
            elif ag_md.parent.name in ("builder", "worker"):
                updated = (
                    updated.replace("Gemini 4 Argon High", "Gemini 4 Neon XHigh")
                    .replace("Gemini 4 Argon (High)", "Gemini 4 Neon (XHigh)")
                    .replace("Gemini 4 Neon High", "Gemini 4 Neon XHigh")
                    .replace("Gemini 4 Neon (High)", "Gemini 4 Neon (XHigh)")
                    .replace("`gemini-4-neon-high`", "`gemini-4-neon-xhigh`")
                )
                if ag_md.parent.name == "worker":
                    updated = updated.replace("`gemini-4-argon-high`", "`gemini-4-neon-xhigh`")
            updated = re.sub(r"^model:\s*flash\s*$", "model: inherit", updated, flags=re.M)
            if updated != txt:
                print(f"[agent-ssot] normalized {ag_md.relative_to(_VAULT).as_posix()} -> gemini-4-neon-xhigh / gemini-4-hydrogen-high / model: inherit")
                n += 1
                if not dry_run:
                    ag_md.write_text(updated, encoding="utf-8", newline="\n")
            if re.search(r"invoke_subagent\([^)]*Model\s*=\s*['\"]flash['\"]", updated):
                if "금지" not in updated and "never" not in updated.lower() and "회피" not in updated:
                    print(f"[WARN] [R-PY-23] {ag_md.name} contains active invoke_subagent Model='flash' call!")

    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        pdir = Path(local_app) / "VaultCli" / "prompts"
        if pdir.is_dir():
            for pf in sorted(pdir.glob("*.prompt.md")):
                ptxt = pf.read_text(encoding="utf-8", errors="replace")
                pnew = (
                    ptxt.replace("gemini-4-hydrogen-preview", "gemini-4-hydrogen-high")
                    .replace("gemini-3.8-flash-high", "gemini-4-hydrogen-high")
                    .replace("gemini-3.7-flash-high", "gemini-4-hydrogen-high")
                    .replace("Gemini 3.7 Flash High", "Gemini 4 Hydrogen High")
                    .replace(
                        "**`Worker`** (`w3:p7P`, `gemini-4-argon-high`), and **`Drone`** (`w3:p7R`, `gemini-4-argon-high`).",
                        "**`Worker`** (`w3:p7P`, `gemini-4-neon-xhigh`), and **`Drone`** (`w3:p7R`, `gemini-4-neon-xhigh`).",
                    )
                    .replace(
                        "and **`Worker`** (`w3:p7P`, `gemini-4-argon-high`).",
                        "**`Worker`** (`w3:p7P`, `gemini-4-neon-xhigh`), and **`Drone`** (`w3:p7R`, `gemini-4-neon-xhigh`).",
                    )
                )
                if pnew != ptxt:
                    print(f"[prompt-ssot] normalized {pf.name} -> gemini-4-neon-xhigh / gemini-4-hydrogen-high")
                    n += 1
                    if not dry_run:
                        pf.write_text(pnew, encoding="utf-8", newline="\n")
    return n


def sync_hook_parity(
    dry_run: bool = False,
    *,
    vault_root: Path | None = None,
    gemini_home: Path | None = None,
) -> dict:
    """Verify & sync .agents/hooks.json <-> ~/.gemini/config/hooks.json parity for core prevention hooks."""
    vroot = vault_root if vault_root is not None else _VAULT
    ghome = gemini_home if gemini_home is not None else (Path.home() / ".gemini")
    agents_hooks = vroot / ".agents" / "hooks.json"
    gemini_hooks = ghome / "config" / "hooks.json"
    backup_dir = vroot / "900.maintenance" / "910.codey" / "914.data" / "presets" / "hook-backups"
    parity_keys = ("enforce-hydrogen-no-flash", "agy-blunder-guard")

    def _read_dict(p: Path) -> dict | None:
        if not p.is_file():
            return None
        try:
            obj = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[hook-parity] invalid json {p}: {exc}")
            return None
        return obj if isinstance(obj, dict) else None

    def _atomic_write(p: Path, data: dict) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.parent / f".{p.name}.{os.getpid()}.tmp"
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        try:
            with tmp.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
                fh.flush()
            os.replace(tmp, p)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError as exc:
                    print(f"[hook-parity] temp cleanup warning {tmp}: {exc}")

    agents_orig = _read_dict(agents_hooks)
    gemini_orig = _read_dict(gemini_hooks)
    if agents_orig is None and gemini_orig is None:
        return {"ok": False, "dry_run": dry_run, "in_parity": False, "changed": [], "backups": []}

    agents_out = dict(agents_orig) if agents_orig is not None else {}
    gemini_out = dict(gemini_orig) if gemini_orig is not None else {}

    for key in parity_keys:
        src_blk = agents_out.get(key) if isinstance(agents_out.get(key), dict) else gemini_out.get(key)
        if not isinstance(src_blk, dict):
            continue
        norm_blk = json.loads(json.dumps(src_blk))
        norm_blk["enabled"] = True
        agents_out[key] = norm_blk
        gemini_out[key] = json.loads(json.dumps(norm_blk))

    changed: list[str] = []
    backups: list[str] = []
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for label, path_obj, orig_data, new_data in (
        ("agents-hooks", agents_hooks, agents_orig, agents_out),
        ("gemini-hooks", gemini_hooks, gemini_orig, gemini_out),
    ):
        if orig_data != new_data:
            changed.append(str(path_obj))
            if dry_run:
                print(f"[DRY] [hook-parity] would sync {path_obj}")
            else:
                if path_obj.is_file():
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    bpath = backup_dir / f"{stamp}_{label}_{path_obj.name}"
                    bpath.write_bytes(path_obj.read_bytes())
                    backups.append(str(bpath))
                _atomic_write(path_obj, new_data)
                print(f"[hook-parity] synced {path_obj}")

    in_parity = all(
        isinstance(agents_out.get(k), dict)
        and agents_out.get(k) == gemini_out.get(k)
        and agents_out[k].get("enabled") is True
        for k in parity_keys
    )
    return {
        "ok": in_parity if not dry_run else True,
        "dry_run": dry_run,
        "in_parity": in_parity if not dry_run else (len(changed) == 0 and in_parity),
        "changed": changed,
        "backups": backups,
    }


def run_watchdog(interval: int = 30):
    """폴링 기반 watchdog."""
    import time
    print(f"CLI sync watchdog started (interval: {interval}s)")
    print(f"  Memory hubs: {'ON' if MEMORY_SYNC_ENABLED else 'DISABLED'}")
    print("  Press Ctrl+C to stop\n")

    while True:
        try:
            run_sync()
            run_gemini_sync()
            run_codex_sync()
            run_grok_sync()
            run_cursor_sync()
            run_codex_skills_sync()
            run_commands_sync()
            run_skills_sync()
            run_custom_prompt_mirror()
            run_herdr_agent_model_ssot_sync()
            sync_hook_parity()
            time.sleep(interval)
        except KeyboardInterrupt:
            print("\nWatchdog stopped.")
            break
        except Exception as e:
            print(f"[ERROR] {e}")
            time.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CLI ↔ Vault Memory/Skill Sync")
    parser.add_argument("command", choices=["sync", "watch", "dry"],
                        help="sync=1회 동기화, watch=폴링 감시, dry=변경 미리보기")
    parser.add_argument("--direction", choices=["both", "cc-to-vault", "vault-to-cc"],
                        default="both", help="동기화 방향")
    parser.add_argument("--interval", type=int, default=30, help="watchdog 폴링 간격(초)")
    parser.add_argument("--allow-cc-new", action="store_true",
                        help="(옛 동작) .claude에만 있는 prefix-routed 파일을 vault로 push. "
                             "기본은 vault SSOT — .claude 잔존을 즉시 삭제.")
    parser.add_argument("--summary", action="store_true",
                        help="folder-export 같은 대량 목록 출력을 요약해 cmd 렉을 줄인다.")
    args = parser.parse_args()

    def _folder_export(dry: bool, summary: bool = False):
        """Claude Code 가 활성 인식하는 폴더 형식(SKILL.md) 자동 export."""
        import subprocess
        if not (Path.home() / ".claude").exists():
            return
        # @910.codey — 코드 인프라
        tool = _resolve_tool_fast("kjku5g4wk3")
        if not tool.exists():
            return
        cmd = [sys.executable, str(tool), "--prefix", "wfskill,corskill,txskill"]
        if dry:
            cmd.append("--dry-run")
        if summary:
            cmd.append("--summary")
        subprocess.run(cmd, cwd=str(_VAULT), **_no_window_kwargs())

    def _ensure_routine_today_fresh(dry: bool = False):
        """KST 오늘 기준 210.routine/,routine;;00-{dow}-today.md 및 ,tasks;;variable-schedule.md 최신 상태 보장."""
        import subprocess
        from datetime import timedelta, timezone
        kst = timezone(timedelta(hours=9))
        now_dt = datetime.now(kst)
        day_iso = now_dt.strftime("%Y-%m-%d")
        dow_en = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")[now_dt.weekday()]
        routine_dir = _VAULT / "200.Docket" / "210.Routine"
        if not routine_dir.is_dir():
            legacy_routine = _VAULT / "200.plan" / "210.routine"
            if legacy_routine.is_dir():
                routine_dir = legacy_routine
        today_path = routine_dir / f",routine;;00-{dow_en}-today.md"
        var_path = routine_dir / ",tasks;;variable-schedule.md"
        router_py = Path(__file__).resolve().parent / ",.py.schedule.variable-router.py"
        if not router_py.is_file():
            return
        fresh = (
            today_path.is_file()
            and var_path.is_file()
            and f"calender: {day_iso}" in today_path.read_text(encoding="utf-8", errors="replace")
            and f"calender: {day_iso}" in var_path.read_text(encoding="utf-8", errors="replace")
        )
        if fresh:
            return
        if dry:
            print(f"[DRY] routine sync needed for {day_iso} ({today_path.name})")
            return
        subprocess.run(
            [sys.executable, "-X", "utf8", str(router_py), "--date", day_iso, "--export", "--sync-routine"],
            cwd=str(_VAULT),
            **_no_window_kwargs(),
        )

    if args.command == "sync":
        run_sync(direction=args.direction)
        run_gemini_sync()
        run_codex_sync()
        run_grok_sync()
        run_cursor_sync()
        run_codex_skills_sync()
        run_commands_sync(allow_cc_new=args.allow_cc_new)
        run_skills_sync(allow_cc_new=args.allow_cc_new)
        run_custom_prompt_mirror()
        run_herdr_agent_model_ssot_sync(dry_run=False)
        sync_hook_parity(dry_run=False)
        _folder_export(dry=False, summary=args.summary)
        _ensure_routine_today_fresh(dry=False)
    elif args.command == "dry":
        run_sync(dry_run=True, direction=args.direction)
        run_gemini_sync(dry_run=True)
        run_codex_sync(dry_run=True)
        run_grok_sync(dry_run=True)
        run_cursor_sync(dry_run=True)
        run_codex_skills_sync(dry_run=True)
        run_commands_sync(dry_run=True, allow_cc_new=args.allow_cc_new)
        run_skills_sync(dry_run=True, allow_cc_new=args.allow_cc_new)
        run_custom_prompt_mirror(dry_run=True)
        run_herdr_agent_model_ssot_sync(dry_run=True)
        sync_hook_parity(dry_run=True)
        _folder_export(dry=True, summary=args.summary)
        _ensure_routine_today_fresh(dry=True)
    elif args.command == "watch":
        run_watchdog(args.interval)

# code-freshness aligned 2026-10-06: linked skill/baking was newer than this implementation.
