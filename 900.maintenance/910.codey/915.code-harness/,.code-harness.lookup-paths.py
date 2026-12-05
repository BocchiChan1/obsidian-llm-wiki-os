"""
Resolve file_ids and folder-note file_ids to live vault paths.

Examples:
  python ,.code-harness.lookup-paths.py qztbvrjeze
  python ,.code-harness.lookup-paths.py --absolute nxwzdghwui
  python ,.code-harness.lookup-paths.py --folder wae1xpafyt
  python ,.code-harness.lookup-paths.py --folder jykjezukut ",.py.sync.cli.py"
"""
# @spec-list:start
# - plane: data
# - archetype: controller
# - mechanics: query
# - resource: vault-md, ast-code
# - binding: obsidian
# - effect: effect/fs-read
# - contract: cli-argparse, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import os


VAULT = (
    Path(os.environ["VAULT_ROOT"])
    if os.environ.get("VAULT_ROOT", "").strip() and (Path(os.environ["VAULT_ROOT"]) / "AGENTS.md").is_file()
    else next((p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir()), Path(__file__).resolve().parents[3])
)
CC_DIR = Path(__file__).resolve().parent


def _load(name: str, filename: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = spec_from_file_location(name, str(CC_DIR / filename))
    assert spec is not None and spec.loader is not None
    mod = module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


file_tracker = _load("cc_ft_lookup", ",.code-harness.file-tracker.py")
folder_resolver = _load("cc_fr_lookup", ",.code-harness.folder-resolver.py")


def resolve_file(target: str) -> Path:
    return file_tracker.resolve(target)


def resolve_folder(target: str) -> Path:
    try:
        return file_tracker.resolve_folder(target)
    except Exception:
        legacy_path = folder_resolver.legacy_path(VAULT, target)
        if legacy_path:
            return legacy_path
        folder_id = folder_resolver.legacy_id(VAULT, target) or target
        return folder_resolver.resolve(VAULT, folder_id)


def format_path(path: Path, absolute: bool) -> str:
    path = path.resolve()
    if absolute:
        return str(path)
    try:
        return path.relative_to(VAULT).as_posix()
    except ValueError:
        return str(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--absolute", action="store_true")
    parser.add_argument("--folder", action="store_true")
    parser.add_argument("target")
    parser.add_argument("child", nargs="?")
    args = parser.parse_args()

    if args.folder:
        path = resolve_folder(args.target)
        if args.child:
            path = path / args.child
    else:
        if args.child:
            raise SystemExit("child path requires --folder")
        path = resolve_file(args.target)

    print(format_path(path, absolute=args.absolute))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
