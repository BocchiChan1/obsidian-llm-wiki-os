#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bootstrap-ai-stack.py — Zero-VRAM 0-AI RAG v3, Free-API Cascade & Vault Blueprint Verifier (v3.4.0)

Checks (strictly read-only — never prints secret values):
  1. Python runtime version (>= 3.12) & UTF-8 environment
  2. Lightweight core packages (httpx, pydantic, pyyaml) & 10-Layer tcheck packages
  3. Canonical v3.4.0 vault directory layout (000.Inbox ~ 500.Hub ~ 900.maintenance)
  4. Zero-VRAM $0 Free-API provider readiness (GROQ / CEREBRAS / OPENROUTER / GEMINI / optional CUSTOM_OPENAI)
  5. Optional local loopback services (Go vault-hub :17940, Read-Only Wiki Chat :18793)
  6. 0-AI Outlink RAG v3 engine & 9-Layer `gscan --deep` pre-push release guard presence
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

CORE_PACKAGES = ("httpx", "pydantic", "yaml")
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
    "900.maintenance/920.prompt/921.skill/921-300.corskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/920.prompt/921.skill/921-500.utrskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/920.prompt/921.skill/921-800.ruskill",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/940.llm-wiki/941.raw",  # R-FID-EXEMPT: canonical-blueprint-spec
    "900.maintenance/940.llm-wiki/942.wiki",  # R-FID-EXEMPT: canonical-blueprint-spec
)

LOOPBACK_PROBES = (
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
    return start.resolve()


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


def inspect_free_api_manifest(manifest_path: Path) -> dict[str, Any]:
    providers_out: list[dict[str, Any]] = []
    manifest_loaded = False
    default_tier = "balanced"

    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_loaded = True
            default_tier = str(manifest.get("defaultTier") or "balanced")
            for entry in manifest.get("providers", []):
                if not isinstance(entry, dict):
                    continue
                pid = str(entry.get("id", "")).strip()
                env_var = str(entry.get("envVar", "")).strip()
                if not pid or not env_var:
                    continue
                tier_models = entry.get("tierModels") if isinstance(entry.get("tierModels"), dict) else {}
                providers_out.append({
                    "id": pid,
                    "env_var": env_var,
                    "configured": bool(os.environ.get(env_var, "").strip()),
                    "zdr_capable": bool(entry.get("zdrCapable", False)),
                    "default_model": str(tier_models.get(default_tier) or ""),
                })
        except (OSError, json.JSONDecodeError):
            manifest_loaded = False

    custom_configured = bool(os.environ.get("CUSTOM_OPENAI_BASE_URL", "").strip())
    configured_count = sum(1 for p in providers_out if p["configured"]) + (1 if custom_configured else 0)
    return {
        "manifest_loaded": manifest_loaded,
        "manifest_file": manifest_path.name,
        "default_tier": default_tier,
        "configured_count": configured_count,
        "ready": configured_count > 0,
        "providers": providers_out,
        "custom_openai_configured": custom_configured,
    }


def collect_report(vault_root: Path, manifest_path: Path) -> dict[str, Any]:
    py_ok = sys.version_info >= (3, 12)
    core_pkgs = check_packages(CORE_PACKAGES)
    gate_pkgs = check_packages(GATE_PACKAGES)
    dir_checks = {rel: (vault_root / rel).is_dir() for rel in CANONICAL_DIRS}
    services = {name: probe_http(url) for name, url in LOOPBACK_PROBES}
    free_api = inspect_free_api_manifest(manifest_path)

    runtimes = {
        "python": platform.python_version(),
        "node": run_no_window_version(["node", "--version"]),
        "cargo": run_no_window_version(["cargo", "--version"]),
        "go": run_no_window_version(["go", "version"]),
    }

    missing_dirs = [k for k, v in dir_checks.items() if not v]
    audit_script_present = (vault_root / "scripts" / "audit_public_release.py").is_file()
    rag_engine_present = (
        vault_root
        / "900.maintenance"
        / "910.codey"
        / "912.vein"
        / "912-001.py"
        / ",.py.rag.registry-engine.py"
    ).is_file()
    cascade_present = (
        vault_root
        / "900.maintenance"
        / "910.codey"
        / "915.code-harness"
        / ",.code-harness.free-api-cascade.py"
    ).is_file()

    return {
        "ok": bool(py_ok and not missing_dirs),
        "version": "3.4.0",
        "architecture": "zero-vram-free-api-cascade",
        "gpu_required": False,
        "vault_root": str(vault_root),
        "platform": platform.platform(),
        "python_ok": py_ok,
        "python_312_ok": py_ok,
        "runtimes": runtimes,
        "retrieval_engine": "0_ai_quality_ranked_outlink_rag_v3",
        "zero_ai_rag_present": rag_engine_present,
        "free_api_cascade_present": cascade_present,
        "free_api_providers": free_api,
        "pre_push_guard": {
            "command": "gscan --deep",
            "audit_script": "scripts/audit_public_release.py",
            "present": audit_script_present,
        },
        "packages": {"core": core_pkgs, "tcheck_10layer": gate_pkgs},
        "canonical_directories": {
            "present": sum(1 for v in dir_checks.values() if v),
            "total": len(dir_checks),
            "missing": missing_dirs,
        },
        "loopback_services": {k: {"reachable": v["reachable"], "status": v["status"]} for k, v in services.items()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Obsidian LLM-Wiki Zero-VRAM 0-AI RAG & Free-API Stack Verifier (v3.4.0)"
    )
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
    manifest_path = script_dir / "free-api-providers.json"
    report = collect_report(vault_root, manifest_path)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Obsidian LLM-Wiki Zero-VRAM Stack Verifier v{report['version']}")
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
        print(f"  Core Pkgs  : {core_ok}/{len(CORE_PACKAGES)} installed (0 VRAM / no GPU deps)")
        print(f"  Gate Pkgs  : {gate_ok}/{len(GATE_PACKAGES)} installed")
        fa = report["free_api_providers"]
        prov_str = ", ".join(
            f"{p['id']}={'READY' if p['configured'] else 'unset'}"
            for p in fa["providers"]
        )
        print(f"  Free APIs  : {fa['configured_count']} configured ({prov_str})")
        if not fa["ready"]:
            print("  Next Step  : Export GROQ_API_KEY (or CEREBRAS/OPENROUTER/GEMINI_API_KEY) per packages/ai-stack/env.free-api.example")
        svc_str = ", ".join(
            f"{k}={'UP' if v['reachable'] else 'offline'}"
            for k, v in report["loopback_services"].items()
        )
        print(f"  Loopback   : {svc_str}")

    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
