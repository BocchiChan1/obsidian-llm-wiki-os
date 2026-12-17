"""
,.code-harness.registry.py — Registry 표 작성 및 인덱싱 단일 책임 모듈.

흡수: registry.id, folder-registry 등 Vault 내 주요 인덱스 파일
읽기/쓰기 및 표(Table) 포맷팅 로직 통합.

기능:
  load_registry_text() → str
  save_registry_text(text: str) → None   # shared lock + atomic replace
  update_registry_text(fn) → bool        # read-modify-write under the lock
  format_markdown_table(headers, rows) → str
"""
# @spec-list:start
# - plane: data
# - archetype: adapter
# - mechanics: query, command, circuit-guard
# - resource: vault-md
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cooldown-lock, anchor-vault-root, utf8-lf
# @spec-list:end

from pathlib import Path
import importlib.util as _ilu
import sys
import os

def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    return next(
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[3],
    )


VAULT = _resolve_vault_root()


def _load_local(name: str, filename: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = _ilu.spec_from_file_location(name, str(Path(__file__).resolve().parent / filename))
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# file-tracker 부트스트랩 후 file_id 로 registry.id.md 해석
_ft = _load_local("ft", ",.code-harness.file-tracker.py")
MASTER_MD = _ft.resolve("idreg00001")

# shared registry lock + atomic write (same helper as ,.code-harness.id.py)
_rl = _load_local("hrn_registry_lock", ",.code-harness.registry-lock.py")
registry_lock = _rl.registry_lock

def load_registry_text() -> str:
    """Master registry 파일 텍스트 로드."""
    if not MASTER_MD.exists():
        return ""
    return MASTER_MD.read_text(encoding="utf-8")

def save_registry_text(text: str) -> None:
    """Master 파일에 저장. mirror 폐지 (2026-04-28)."""
    with registry_lock():
        _rl.atomic_write_text(MASTER_MD, text)

def update_registry_text(fn) -> bool:
    """fn(old_text) -> new_text | None. load + fn + save under one lock (no lost update)."""
    return _rl.locked_update_text(MASTER_MD, fn)

def format_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    """2차원 배열 데이터를 Markdown Table 형식 문자열로 변환."""
    if not headers or not rows:
        return ""
    
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("|" + "|".join([":---"] * len(headers)) + "|")
    
    for row in rows:
        # 안전한 문자열 변환 및 None 처리
        safe_row = [str(item) if item is not None else "—" for item in row]
        # 셀 개수가 헤더보다 모자라면 빈 칸 채우기
        if len(safe_row) < len(headers):
            safe_row.extend(["—"] * (len(headers) - len(safe_row)))
        lines.append("| " + " | ".join(safe_row) + " |")
        
    return "\n".join(lines) + "\n"
