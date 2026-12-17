"""Create-time registry row (no vault scan). Logon still runs full rebuild.
file_id: "pyaf5d7798"

  python -X utf8 ,.py.registry.register-path.py --path <file.md>
  python -X utf8 ,.py.registry.register-path.py --drop <needle>
"""
# @spec-list:start
# - plane: kernel
# - archetype: registry
# - mechanics: command, index
# - resource: vault-md, fs-tree
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import re
import sys
import os
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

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
        Path(__file__).resolve().parents[4],
    )


VAULT = _resolve_vault_root()
def _hrn_id():
    # [[910.codey]] - 코드 인프라
    p = VAULT / "900.maintenance/910.codey/915.code-harness/,.code-harness.id.py"
    spec = spec_from_file_location("hrn_id_regpath", str(p))
    m = module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser(description="Incremental registry row on file create")
    ap.add_argument("--path")
    ap.add_argument("--drop", help="remove table rows containing this outlink/id needle")
    ap.add_argument("--auto-gen", action="store_true", help="Auto-generate and insert file_id if missing in frontmatter")
    args = ap.parse_args()
    hrn = _hrn_id()
    if args.drop:
        n = hrn.drop_registry_needle(args.drop)
        print(f"[registry] dropped={n} needle={args.drop}")
        return 0
    if not args.path:
        print("[FAIL] --path or --drop required", file=sys.stderr)
        return 2

    p = Path(args.path).resolve()
    if not p.is_file():
        print(f"[FAIL] file not found: {p}", file=sys.stderr)
        return 1

    # Auto-gen file_id if missing and requested (strictly guarded by file extension so .py/.bat are never corrupted with YAML ---)
    if args.auto_gen and p.suffix.lower() == ".md":
        content = p.read_text(encoding="utf-8")
        head = content[:2000]
        if not re.search(r"^file_id:\s*[\"']?[a-zA-Z0-9_-]+[\"']?", head, re.MULTILINE):
            new_id = hrn.gen_id(10)
            if content.startswith("---"):
                # Insert right after opening ---
                new_content = re.sub(r"^---\s*\n", f'---\nfile_id: "{new_id}"\n', content, count=1)
            else:
                new_content = f'---\nfile_id: "{new_id}"\n---\n\n' + content
            p.write_text(new_content, encoding="utf-8", newline="\n")
            print(f"[registry] auto-gen inserted file_id={new_id} into {p.name}")

    print(f"[registry] {hrn.register_path(p)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# code-freshness aligned 2026-10-06: linked skill/baking was newer than this implementation.
