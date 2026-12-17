#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bootstrap-ai-stack.py — Windows-First Local AI Stack & Vault Blueprint Verifier (v3.1.0)

Checks (read-only):
  1. Python runtime version (>= 3.12) & UTF-8 environment
  2. Installed AI & 10-Layer tcheck Python packages (including Turbo Hybrid BM25s+PPR+3-Way RRF)
  3. Canonical v3.1.0 vault directory layout (100.Atlas, 200.Docket, 300.Field, 400.Archive, 500.Hub,
     912.vein, 914.data, 921-500.utrskill, 921-800.ruskill, 941.raw, 480.Publish)
  4. Optional local loopback services (Ollama :11434, OpenDecider :8000, Windows Go vault-hub :17940, Wiki Chat :18793)
  5. Optional Ollama model manifest parity, airq 8GB VRAM profile, & `gscan` pre-push release guard
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

CORE_PACKAGES = ("lancedb", "onnxruntime", "pyarrow", "numpy", "httpx", "pydantic", "yaml")
GATE_PACKAGES = ("ruff", "pyflakes", "mypy", "bandit", "vulture", "pytest", "radon", "hypothesis")

CANONICAL_DIRS = (
    "000.Inbox",
    "100.Atlas",
    "200.Docket/220.Work/222.Drafts",
    "300.Field",
    "400.Archive/480.Publish/481.Deliverables",
    "400.Archive/480.Publish/482.Github",
    "500.Hub",
    "900.maintenance/910.codey/911.test",
    "900.maintenance/910.codey/912.vein/912-001.py",
    "900.maintenance/910.codey/912.vein/912-002.rs",
    "900.maintenance/910.codey/912.vein/912-003.go",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/910.codey/914.data",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/910.codey/914.data/914-009.onnx",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/910.codey/914.data/914-010.lance",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/920.prompt/921.skill/921-300.corskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/920.prompt/921.skill/921-500.utrskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/920.prompt/921.skill/921-800.ruskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/940.llm-wiki/941.raw",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/940.llm-wiki/942.wiki",  # R-FID-EXEMPT: canonical-blueprint-spec
)

CANONICAL_DIR_ALIASES: dict[str, tuple[str, ...]] = {
    "900.maintenance/910.codey/914.data/914-009.onnx": (  # R-FID-EXEMPT: canonical-blueprint-spec
        "900.maintenance/910.codey/914.data/onnx",  # R-FID-EXEMPT: canonical-blueprint-spec
    ),
    "900.maintenance/910.codey/914.data/914-010.lance": (  # R-FID-EXEMPT: canonical-blueprint-spec
        "900.maintenance/910.codey/914.data/lance",  # R-FID-EXEMPT: canonical-blueprint-spec
    ),
}

LOOPBACK_PROBES = (
    ("ollama", "http://127.0.0.1:11434/api/tags"),
    ("opendecider", "http://127.0.0.1:8000/health"),
    ("vault_hub_go", "http://127.0.0.1:17940/health"),
    ("wiki_readonly_chat", "http://127.0.0.1:18793/health"),
)


def _is_vault_root_candidate(path: Path) -> bool:
    if not path.is_dir():
        return False
    return (
        (path / "VAULT.md").is_file()
        or (path / "space.md").is_file()
        or (path / ".obsidian").is_dir()
        or (path / "900.maintenance").is_dir()  # R-FID-EXEMPT: root-anchor-check
        or ((path / "AGENTS.md").is_file() and (path / "900.maintenance").is_dir())  # R-FID-EXEMPT: root-anchor-check
    )


def find_vault_root(start: Path) -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root).expanduser()
            if _is_vault_root_candidate(ep):
                return ep.resolve()
    for candidate in (start, *start.parents):
        if (candidate / "900.maintenance").is_dir():  # R-FID-EXEMPT: root-anchor-check
            return candidate.resolve()
    for candidate in (start, *start.parents):
        if (
            (candidate / "VAULT.md").is_file()
            or (candidate / "space.md").is_file()
            or (candidate / ".obsidian").is_dir()
        ):
            return candidate.resolve()
    for candidate in (start, *start.parents):
        if (candidate / "AGENTS.md").is_file() and (candidate / "900.maintenance").is_dir():  # R-FID-EXEMPT: root-anchor-check
            return candidate.resolve()
    return start.resolve()


def normalize_ollama_model_name(name: str) -> str:
    clean = str(name or "").strip().lower()
    if clean.endswith(":latest"):
        clean = clean[: -len(":latest")]
    return clean


def probe_http(url: str, timeout: float = 1.5) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 (strictly 127.0.0.1)
            raw = resp.read().decode("utf-8", errors="replace")
            payload: Any = None
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = raw[:160]
            return {"reachable": True, "status": resp.status, "payload": payload}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"reachable": False, "status": None, "error": str(exc)}


def check_packages(names: tuple[str, ...]) -> dict[str, bool]:
    return {name: importlib.util.find_spec(name) is not None for name in names}


def run_no_window_version(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        return out.splitlines()[0] if out else None
    except (OSError, subprocess.SubprocessError):
        return None


def _dir_present(vault_root: Path, rel: str) -> bool:
    if (vault_root / rel).is_dir():
        return True
    return any((vault_root / alt).is_dir() for alt in CANONICAL_DIR_ALIASES.get(rel, ()))


def collect_report(vault_root: Path, manifest_path: Path) -> dict[str, Any]:
    py_ok = sys.version_info >= (3, 12)
    core_pkgs = check_packages(CORE_PACKAGES)
    gate_pkgs = check_packages(GATE_PACKAGES)
    dir_checks = {rel: _dir_present(vault_root, rel) for rel in CANONICAL_DIRS}
    services = {name: probe_http(url) for name, url in LOOPBACK_PROBES}

    installed_ollama: list[str] = []
    ollama_probe = services["ollama"]
    if ollama_probe["reachable"] and isinstance(ollama_probe.get("payload"), dict):
        installed_ollama = [
            str(m.get("name", ""))
            for m in ollama_probe["payload"].get("models", [])
            if isinstance(m, dict) and m.get("name")
        ]

    installed_norm = {normalize_ollama_model_name(m) for m in installed_ollama if str(m).strip()}

    manifest_models: list[str] = []
    required_models: list[str] = []
    optional_models: list[str] = []
    missing_required: list[str] = []
    missing_optional: list[str] = []
    airq_profile: dict[str, Any] = {}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("ollamaModels", []):
            if not isinstance(entry, dict):
                continue
            model_id = str(entry.get("id", "")).strip()
            if not model_id:
                continue
            manifest_models.append(model_id)
            raw_aliases = entry.get("aliases", [])
            aliases = (
                [str(a).strip() for a in raw_aliases if str(a).strip()]
                if isinstance(raw_aliases, list)
                else []
            )
            required = bool(entry.get("required", True))
            if required:
                required_models.append(model_id)
            else:
                optional_models.append(model_id)

            candidates = [model_id, *aliases]
            matched = any(normalize_ollama_model_name(c) in installed_norm for c in candidates)
            if not matched:
                if required:
                    missing_required.append(model_id)
                else:
                    missing_optional.append(model_id)
        if isinstance(manifest.get("airqProfile"), dict):
            airq_profile = manifest["airqProfile"]

    runtimes = {
        "python": platform.python_version(),
        "node": run_no_window_version(["node", "--version"]),
        "cargo": run_no_window_version(["cargo", "--version"]),
        "go": run_no_window_version(["go", "version"]),
    }

    missing_dirs = [k for k, v in dir_checks.items() if not v]
    audit_script_present = (vault_root / "scripts" / "audit_public_release.py").is_file()
    return {
        "ok": bool(py_ok and not missing_dirs),
        "version": "3.1.0",
        "vault_root": str(vault_root),
        "platform": platform.platform(),
        "python_ok": py_ok,
        "python_312_ok": py_ok,
        "runtimes": runtimes,
        "retrieval_engine": "turbo_hybrid_bm25s_ppr_3way_rrf",
        "pre_push_guard": {
            "command": "gscan",
            "audit_script": "scripts/audit_public_release.py",
            "present": audit_script_present,
        },
        "airq_profile": airq_profile,
        "packages": {"core": core_pkgs, "tcheck_10layer": gate_pkgs},
        "canonical_directories": {
            "present": sum(1 for v in dir_checks.values() if v),
            "total": len(dir_checks),
            "missing": missing_dirs,
        },
        "loopback_services": {k: {"reachable": v["reachable"], "status": v["status"]} for k, v in services.items()},
        "ollama_models": {
            "expected": manifest_models,
            "required_expected": required_models,
            "optional_expected": optional_models,
            "installed_count": len(installed_ollama),
            "required_ok": bool(ollama_probe["reachable"] and not missing_required),
            "missing_required": missing_required,
            "missing_optional": missing_optional,
            "missing": missing_required,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Obsidian LLM-Wiki AI Stack & Blueprint Bootstrap Verifier (v3.1.0)")
    parser.add_argument("--vault-root", type=Path, default=None, help="Explicit vault root directory")
    parser.add_argument(
        "--check",
        "--check-only",
        dest="check_only",
        action="store_true",
        help="Run non-destructive read-only health and layout verification (default behavior)",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    vault_root = args.vault_root.resolve() if args.vault_root else find_vault_root(script_dir)
    manifest_path = script_dir / "ollama-models.json"
    report = collect_report(vault_root, manifest_path)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Obsidian LLM-Wiki AI Stack Verifier v{report['version']}")
        print(f"  Vault Root : {report['vault_root']}")
        print(f"  Python OK  : {report['python_312_ok']} ({report['runtimes']['python']})")
        print(
            "  Runtimes   : "
            + ", ".join(f"{k}={v or 'not-found'}" for k, v in report["runtimes"].items())
        )
        dirs = report["canonical_directories"]
        print(f"  Skeleton   : {dirs['present']}/{dirs['total']} canonical directories present")
        if dirs["missing"]:
            print("  Missing    :", ", ".join(dirs["missing"]))
        core_ok = sum(1 for v in report["packages"]["core"].values() if v)
        gate_ok = sum(1 for v in report["packages"]["tcheck_10layer"].values() if v)
        print(f"  AI Pkgs    : {core_ok}/{len(CORE_PACKAGES)} installed")
        print(f"  Gate Pkgs  : {gate_ok}/{len(GATE_PACKAGES)} installed")
        svc_str = ", ".join(
            f"{k}={'UP' if v['reachable'] else 'offline'}"
            for k, v in report["loopback_services"].items()
        )
        print(f"  Loopback   : {svc_str}")
        om = report["ollama_models"]
        if om["missing_required"]:
            print("  Req Models : MISSING -> " + ", ".join(om["missing_required"]))
            print("  Next Step  : Register local GGUF/Modelfile models (ollama create / ollama pull) per packages/ai-stack/ollama-models.json")
        else:
            print(f"  Req Models : OK ({len(om['required_expected'])}/{len(om['required_expected'])} matched)")
        if om["missing_optional"]:
            print("  Opt Models : not installed (optional) -> " + ", ".join(om["missing_optional"]))

    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
