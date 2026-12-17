"""
,.code-harness.file-resolver.py (DEPRECATED — delegates to ,.code-harness.file-tracker.py).

로직은 ,.code-harness.file-tracker.py 로 통합/원자화됨.
본 파일은 하위 호환성을 위해 file-tracker 를 sys.modules 안전 캐시로 위임 호출하는 래퍼 역할만 수행.
"""
# @spec-list:start
# - plane: data
# - archetype: adapter
# - mechanics: query
# - resource: vault-md, ast-code
# - binding: obsidian
# - effect: effect/fs-read
# - contract: anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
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
_FT_PATH = Path(__file__).resolve().with_name(",.code-harness.file-tracker.py")

if "hrn_ft" in sys.modules:
    _hrn_ft = sys.modules["hrn_ft"]
else:
    _spec = spec_from_file_location("hrn_ft", _FT_PATH)
    assert _spec is not None and _spec.loader is not None
    _hrn_ft = module_from_spec(_spec)
    sys.modules[_spec.name] = _hrn_ft
    _spec.loader.exec_module(_hrn_ft)

resolve = _hrn_ft.resolve
resolve_rel = _hrn_ft.resolve_rel
resolve_folder = _hrn_ft.resolve_folder
resolve_folder_rel = _hrn_ft.resolve_folder_rel
get_id = _hrn_ft.get_id
is_excluded = _hrn_ft.is_excluded
iter_md_files = _hrn_ft.iter_md_files
iter_all_files = _hrn_ft.iter_all_files
build_file_id_index = _hrn_ft.build_file_id_index
build_folder_index = _hrn_ft.build_folder_index
