#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""4-element AGENTS.md contract. exit 0 = map + wiring + no forbidden OSS.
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

def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and ((ep / "900.maintenance").is_dir() or (ep / "AGENTS.md").is_file()):
                return ep
    for p in Path(__file__).resolve().parents:
        if (p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir():
            return p
    for p in Path(__file__).resolve().parents:
        if (p / "900.maintenance").is_dir():
            return p
    return Path(__file__).resolve().parents[4]


VAULT = _resolve_vault_root()
# [[910.codey]] - 코드 인프라
CFG = VAULT / "900.maintenance/910.codey/912.vein/912-005.yaml/,.yaml.vault.agents-map.yaml"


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


def load_cfg() -> dict:
    if not CFG.is_file():
        canonical_l1 = (
            "000.Inbox",
            "100.Atlas",
            "200.Docket",
            "300.Field",
            "400.Archive",
            "400.Archive/480.Publish",
            "500.Hub",
            "900.maintenance",
            ".agents",
        )
        legacy_aliases: dict[str, tuple[str, ...]] = {
            "000.Inbox": ("000.inbox",),
            "100.Atlas": ("100.vault",),
            "200.Docket": ("200.plan",),
            "300.Field": ("300.areas",),
            "400.Archive": ("400.resource",),
            "400.Archive/480.Publish": ("400.resource/480.outbox",),
            "500.Hub": ("500.hub",),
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
        return {
            "max_lines": 80,
            "root_needles": [],
            "l1_headings": [],
            "l1": [{"name": d} for d in default_l1],
            "wiring": {},
            "needles": {},
            "forbidden_oss": ["letitloop", "loopd", "loop-guard", "agentsge"],
            "vendor_roots": ["900.maintenance/910.codey/917.vendor"],
        }
    if yaml is None:
        raise SystemExit("[agents-map] FAIL\n- PyYAML missing")
    data = yaml.safe_load(CFG.read_text(encoding="utf-8")) or {}
    if not data.get("l1"):
        raise SystemExit("[agents-map] FAIL\n- empty l1 in yaml")
    return data


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check(cfg: dict) -> list[str]:
    errors: list[str] = []
    max_lines = int(cfg.get("max_lines") or 80)
    root = VAULT / "AGENTS.md"
    if not root.is_file():
        errors.append("missing root AGENTS.md")
    else:
        text = _read(root)
        for needle in cfg.get("root_needles") or []:
            if needle not in text:
                errors.append(f"root AGENTS.md missing {needle!r}")
    headings = list(cfg.get("l1_headings") or [])
    for row in cfg.get("l1") or []:
        name = str(row.get("name") or "")
        path = VAULT / name / "AGENTS.md"
        if not path.is_file() and name.lower() == "500.hub":
            alt_name = "500.hub" if name == "500.Hub" else "500.Hub"
            alt_path = VAULT / alt_name / "AGENTS.md"
            if alt_path.is_file():
                path = alt_path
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
        ("loop_skill", ".agents/skills/loop/SKILL.md"),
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
    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "check_agents_map"):
        rep = accel.check_agents_map(str(VAULT))
        l1 = list(rep.get("l1") or [])
        errors = list(rep.get("errors") or [])
    else:
        cfg = load_cfg()
        errors = check(cfg)
        l1 = [str(r.get("name") or "") for r in (cfg.get("l1") or [])]
    if len(sys.argv) > 1 and sys.argv[1] == "json":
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
