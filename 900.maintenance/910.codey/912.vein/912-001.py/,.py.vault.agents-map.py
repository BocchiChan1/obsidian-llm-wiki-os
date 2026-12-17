#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""4-element VAULT.md / L1 AGENTS.md contract. exit 0 = map + wiring + no forbidden OSS.
file_id: "pyd67490c1"

  python -X utf8 ,.py.vault.agents-map.py
  python -X utf8 ,.py.vault.agents-map.py json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())
    )


def _resolve_vault_root(explicit_vault: str | None = None) -> Path:
    if explicit_vault and explicit_vault.strip():
        return Path(explicit_vault.strip())
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            return Path(env_root)
    for p in Path(__file__).resolve().parents:
        if _is_vault_root(p):
            return p
    for p in Path(__file__).resolve().parents:
        if (p / "900.maintenance").is_dir():
            return p
    parents = Path(__file__).resolve().parents
    return parents[4] if len(parents) > 4 else Path(__file__).resolve().parent


VAULT = _resolve_vault_root()
# [[910.codey]] - 코드 인프라
CFG_REL = "900.maintenance/910.codey/912.vein/912-005.yaml/,.yaml.vault.agents-map.yaml"
CFG = VAULT / CFG_REL


def _load_vault_accel() -> Any | None:
    if os.environ.get("VAULT_NO_RUST", "").strip() == "1":
        return None
    rt = VAULT / "900.maintenance" / "910.codey" / "914.data" / "_runtime" / "vault-rs"
    if not ((rt / "vault_accel.pyd").is_file() or (rt / "vault_accel.so").is_file()):
        return None
    rt_s = str(rt)
    if rt_s not in sys.path:
        sys.path.insert(0, rt_s)
    try:
        import vault_accel  # type: ignore[import-not-found]
        return vault_accel
    except Exception:
        return None


def _is_mock_enabled(argv: list[str] | None = None) -> bool:
    args = argv if argv is not None else sys.argv[1:]
    if "--mock" in args:
        return True
    return os.environ.get("VAULT_AGENTS_MAP_MOCK", "").strip() == "1"


def load_cfg(*, allow_mock: bool = False) -> dict:
    if not CFG.is_file():
        if not allow_mock:
            raise ValueError(
                f"missing required config {CFG_REL} (pass --mock or set VAULT_AGENTS_MAP_MOCK=1 for synthetic fallback)"
            )
        canonical_l1 = (
            "000.Inbox",
            "100.Atlas",
            "200.Docket",
            "300.Field",
            "400.Archive",
            "400.Archive/480.Publish",
            "900.maintenance",
        )
        legacy_aliases: dict[str, tuple[str, ...]] = {
            "000.Inbox": ("000.inbox",),
            "100.Atlas": ("100.vault",),
            "200.Docket": ("200.plan",),
            "300.Field": ("300.areas",),
            "400.Archive": ("400.resource",),
            "400.Archive/480.Publish": ("400.resource/480.outbox",),
        }
        default_l1: list[str] = []
        seen_low: set[str] = set()
        for d in canonical_l1:
            if (VAULT / d / "AGENTS.md").is_file():
                default_l1.append(d)
                seen_low.add(d.lower())
                continue
            for alt in legacy_aliases.get(d, ()):
                if alt.lower() not in seen_low and (VAULT / alt / "AGENTS.md").is_file():
                    default_l1.append(alt)
                    seen_low.add(alt.lower())
                    break
        if not default_l1:
            raise ValueError("empty l1 in synthetic mock fallback (no L1 AGENTS.md found)")
        return {
            "max_lines": 80,
            "root_file": "VAULT.md",
            "root_needles": [],
            "l1_headings": [],
            "l1": [{"name": d} for d in default_l1],
            "wiring": {},
            "needles": {},
            "forbidden_oss": ["letitloop", "loopd", "loop-guard", "agentsge"],
            "vendor_roots": ["900.maintenance/910.codey/914.data"],
            "_mock_fallback": True,
        }
    if yaml is None:
        raise ValueError("PyYAML missing")
    data = yaml.safe_load(CFG.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict) or not data.get("l1"):
        raise ValueError("empty l1 in yaml")
    return data


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check(cfg: dict) -> list[str]:
    errors: list[str] = []
    max_lines = int(cfg.get("max_lines") or 80)
    root_name = str(cfg.get("root_file") or "VAULT.md")
    root = VAULT / root_name
    if not root.is_file() and root_name != "space.md" and (VAULT / "space.md").is_file():
        root_name = "space.md"
        root = VAULT / root_name
    if not root.is_file() and cfg.get("_mock_fallback") and (VAULT / "AGENTS.md").is_file():
        root_name = "AGENTS.md"
        root = VAULT / root_name
    if not root.is_file():
        errors.append(f"missing root {root_name}")
    else:
        text = _read(root)
        for needle in cfg.get("root_needles") or []:
            if needle not in text:
                errors.append(f"root {root_name} missing {needle!r}")
    headings = list(cfg.get("l1_headings") or [])
    l1_rows = list(cfg.get("l1") or [])
    if not l1_rows:
        errors.append("empty l1 domain list")
    for row in l1_rows:
        name = str(row.get("name") or "")
        path = VAULT / name / "AGENTS.md"
        if not path.is_file():
            errors.append(f"missing {name}/AGENTS.md")
            continue
        text = _read(path)
        n = len(text.splitlines())
        if n > max_lines:
            errors.append(f"{name}/AGENTS.md too long ({n}>{max_lines})")
        for needle in headings + list(row.get("needles") or []):
            if needle not in text:
                errors.append(f"{name}/AGENTS.md missing {needle!r}")
    wiring = cfg.get("wiring") or {}
    for group, paths in wiring.items():
        for rel in paths or []:
            if not (VAULT / rel).is_file():
                errors.append(f"wiring {group} missing {rel}")
    needles = cfg.get("needles") or {}
    pairs = (
        # [[910.codey]] - 코드 인프라
        ("constraint_gate", "900.maintenance/910.codey/912.vein/912-001.py/,.py.intent.constraint-gate.py"),
        ("hooks", ".cursor/hooks.json"),
        # [[910.codey]] - 코드 인프라
        ("cursor_loop", "900.maintenance/910.codey/912.vein/912-001.py/,.py.herdr.cursor-loop.py"),
    )
    for key, rel in pairs:
        path = VAULT / rel
        if not path.is_file():
            continue
        text = _read(path)
        for needle in needles.get(key) or []:
            if needle not in text:
                errors.append(f"{rel} missing {needle!r}")
    forbidden = [str(x).lower() for x in (cfg.get("forbidden_oss") or [])]
    for rel in cfg.get("vendor_roots") or []:
        root_dir = VAULT / rel
        if not root_dir.is_dir():
            continue
        for child in root_dir.iterdir():
            low = child.name.lower()
            if any(tok in low for tok in forbidden):
                errors.append(f"forbidden OSS present: {rel}/{child.name}")
    return errors


def main() -> int:
    global VAULT, CFG
    args = sys.argv[1:]
    want_json = "json" in args or "--json" in args
    allow_mock = _is_mock_enabled(args)
    if "--vault" in args:
        idx = args.index("--vault")
        if idx + 1 < len(args):
            VAULT = _resolve_vault_root(args[idx + 1])
            CFG = VAULT / CFG_REL
    errors: list[str] = []
    l1: list[str] = []
    accel = _load_vault_accel()
    if not allow_mock and CFG.is_file() and accel is not None and hasattr(accel, "check_agents_map"):
        rep = accel.check_agents_map(str(VAULT))
        l1 = list(rep.get("l1") or [])
        errors = list(rep.get("errors") or [])
        if not l1:
            errors.append("empty l1 domain list")
    else:
        try:
            cfg = load_cfg(allow_mock=allow_mock)
        except ValueError as exc:
            errors = [str(exc)]
        else:
            errors = check(cfg)
            l1 = [str(r.get("name") or "") for r in (cfg.get("l1") or [])]
            if not l1 and "empty l1 domain list" not in errors:
                errors.append("empty l1 domain list")
    if want_json:
        print(json.dumps({"ok": not errors, "l1": l1, "errors": errors}, ensure_ascii=False))
        return 1 if errors else 0
    if errors:
        print("[agents-map] FAIL")
        for item in errors:
            print(f"- {item}")
        return 1
    print("[agents-map] ok l1=" + ",".join(l1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# code-freshness aligned 2026-10-06: linked skill/baking was newer than this implementation.
