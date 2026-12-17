#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "chgate0001"
,.code-harness.test-gate.py — Strict `911.test` verification gate for `915.code-harness`, `921.skill`, and `921-800.ruskill`.
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: query, command, pipeline
# - resource: ast-code, vault-md, os-proc
# - binding: obsidian, pytest-ruff
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, json-report, exit-012, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = next(
        (
            p
            for p in _fid_Path(__file__).resolve().parents
            if (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
        ),
        _fid_Path(__file__).resolve().parents[3],
    )
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
IDLE_PRIORITY_CLASS: int = 0x00000040 if os.name == "nt" else 0


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if _is_vault_root(p) and (p / _fid_rel("q0xak1fez2", fallback="900.maintenance")).is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[3]


VAULT = _resolve_vault_root()
# [[910.codey]] - 코드 인프라
CODE_HARNESS_DIR = VAULT / _fid_rel("febnhxds", fallback="900.maintenance/910.codey/915.code-harness")
# [[910.codey]] - 코드 인프라
PY_TOOLS_DIR = VAULT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py")
# [[921-800.ruskill]] - SSOT 규칙
RULE_DIR = VAULT / _fid_rel("rusk1llfd7", fallback="900.maintenance/920.prompt/921.skill/921-800.ruskill")
# [[920.prompt]] - 프롬프트
SKILL_DIR = VAULT / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill")
# [[921-300.corskill]] - 에이전트 블런더·교훈 SSOT
MEMORY_DIR = VAULT / _fid_rel("3u2ab9yc7q", fallback="900.maintenance/920.prompt/921.skill/921-300.corskill")
# [[911.test]] - 메인 샌드박스
TEST_DIR = VAULT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test")
# [[930.agent]] - AI 작업공간
LOG_DIR = VAULT / _fid_rel("5tewnjdbnu", fallback="900.maintenance/930.agent/939.logs")
# [[930.agent]] - AI 작업공간
_LEGACY_VAULT_TOOLS = VAULT / (_fid_rel("sg9mc0ekaj", fallback="900.maintenance/930.agent") + "/931.tools")
# [[930.agent]] - 에이전트 세션 및 작업 공간
VAULT_TEMP_TOOLS_POINTER_DIR = _LEGACY_VAULT_TOOLS if _LEGACY_VAULT_TOOLS.is_dir() else (VAULT / _fid_rel("s7m8k2px4e", fallback="900.maintenance/930.agent/931.session"))
# [[931.tools]] - 임시 도구
_LEGACY_EXT_TOOLS = Path.home() / ".codex/workspaces/obsidian-space/931.tools"
EXTERNAL_TEMP_TOOLS_DIR = _LEGACY_EXT_TOOLS
STALE_REFERENCE_EXCEPTION_FILES: set[str] = set()

ALLOWED_POINTER_FILES = {
    ".gitignore",
    ".gitkeep",
    ".nomedia",
    ".obsidianignore",
    "WORKSPACE_MOVED.txt",
    "desktop.ini",
}

WALK_SKIP_DIRS = {
    ".git",
    ".obsidian",
    ".claude",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    _fid_name("fncb0becba", fallback="919.logs"),
    _fid_name("epnk3p2mt8", fallback="912-011.npz"),
    "913-007.npz",
    "914-009.onnx",
    "914-010.lance",
    "914.data",
    "audit-wt",
    ".syncthing",
    ".trash",
    ".grok",
    ".makemd",
    ".vscode",
    "vault_chunks.lance",
}


@dataclass
class GateIssue:
    code: str
    severity: str
    path: str
    detail: str


@dataclass
class CommandResult:
    name: str
    ok: bool
    returncode: int
    elapsed_ms: int
    command: list[str]
    stdout_tail: str
    stderr_tail: str


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(VAULT).as_posix()
    except Exception:
        return str(path).replace("\\", "/")


def issue(code: str, severity: str, path: Path | str, detail: str) -> GateIssue:
    return GateIssue(code=code, severity=severity, path=rel(Path(path)) if path else "", detail=detail)


def tail(text: str, max_chars: int = 4000) -> str:
    text = text or ""
    if len(text) <= max_chars:
        return text
    return text[-max_chars:]


def run_command(name: str, args: list[str], cwd: Path = VAULT, timeout: int = 120) -> CommandResult:
    started = datetime.now()
    si = None
    creationflags = 0
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        creationflags = CREATE_NO_WINDOW | IDLE_PRIORITY_CLASS
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd),
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
            startupinfo=si,
            creationflags=creationflags,
        )
        elapsed_ms = int((datetime.now() - started).total_seconds() * 1000)
        return CommandResult(
            name=name,
            ok=proc.returncode == 0,
            returncode=proc.returncode,
            elapsed_ms=elapsed_ms,
            command=args,
            stdout_tail=tail(proc.stdout),
            stderr_tail=tail(proc.stderr),
        )
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = int((datetime.now() - started).total_seconds() * 1000)
        return CommandResult(
            name=name,
            ok=False,
            returncode=124,
            elapsed_ms=elapsed_ms,
            command=args,
            stdout_tail=tail(exc.stdout if isinstance(exc.stdout, str) else ""),
            stderr_tail=tail(exc.stderr if isinstance(exc.stderr, str) else f"timeout after {timeout}s"),
        )


def classify_temp_tools_path(path: Path) -> str:
    resolved = path.resolve()
    external = EXTERNAL_TEMP_TOOLS_DIR.resolve()
    pointer = VAULT_TEMP_TOOLS_POINTER_DIR.resolve()

    if resolved == external:
        return "external-root"
    if external in resolved.parents:
        return "external-child"
    if resolved == pointer:
        return "vault-pointer"
    if resolved.name == "931.tools":
        return "misplaced-vault-temp-tools"
    return "not-temp-tools"


def iter_932_dirs_under(root: Path) -> list[Path]:
    found: list[Path] = []
    for current, dirs, _files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in WALK_SKIP_DIRS and not d.startswith(".")]
        current_path = Path(current)
        for name in list(dirs):
            if name == "931.tools":
                found.append(current_path / name)
    return sorted(found)


def check_required_paths() -> tuple[list[GateIssue], dict[str, str]]:
    issues: list[GateIssue] = []
    paths = {
        "vault": VAULT,
        "code_harness": CODE_HARNESS_DIR,
        "py_tools": PY_TOOLS_DIR,
        "rule_dir": RULE_DIR,
        "skill_dir": SKILL_DIR,
        "test_dir": TEST_DIR,
        "vault_temp_pointer": VAULT_TEMP_TOOLS_POINTER_DIR,
    }
    optional_paths = {
        "external_temp_tools": EXTERNAL_TEMP_TOOLS_DIR,
    }
    for label, path in paths.items():
        if not path.exists():
            issues.append(issue("required_path_missing", "error", path, label))
        elif not path.is_dir():
            issues.append(issue("required_path_not_directory", "error", path, label))
    for label, path in optional_paths.items():
        if path.exists() and not path.is_dir():
            issues.append(issue("required_path_not_directory", "error", path, label))
    merged = {**paths, **optional_paths}
    return issues, {label: rel(path) for label, path in merged.items()}


def check_temp_tools_layout() -> tuple[list[GateIssue], dict[str, Any]]:
    issues: list[GateIssue] = []
    found = iter_932_dirs_under(VAULT)
    allowed = {VAULT_TEMP_TOOLS_POINTER_DIR.resolve()}
    misplaced = []
    for path in found:
        resolved = path.resolve()
        if resolved not in allowed:
            misplaced.append(path)
            issues.append(
                issue(
                    "misplaced_932_temporary_tools",
                    "error",
                    path,
                    "Only the external workspace and the small vault pointer are allowed.",
                )
            )

    pointer_files = []
    pointer_dirs = []
    if VAULT_TEMP_TOOLS_POINTER_DIR.exists():
        for child in sorted(VAULT_TEMP_TOOLS_POINTER_DIR.iterdir()):
            if child.is_dir():
                pointer_dirs.append(child)
                issues.append(issue("vault_932_pointer_contains_directory", "error", child, "Pointer must not contain work dirs."))
            elif child.name not in ALLOWED_POINTER_FILES:
                pointer_files.append(child)
                issues.append(issue("vault_932_pointer_unexpected_file", "warn", child, "Unexpected file in pointer folder."))

    return issues, {
        "found_932_dirs": [rel(path) for path in found],
        "misplaced_932_dirs": [rel(path) for path in misplaced],
        "pointer_unexpected_files": [rel(path) for path in pointer_files],
        "pointer_unexpected_dirs": [rel(path) for path in pointer_dirs],
        "external_temp_tools": str(EXTERNAL_TEMP_TOOLS_DIR),
    }


def split_frontmatter(text: str) -> tuple[str | None, str]:
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.startswith("---"):
        return None, text
    marker = "\n---"
    end = text.find(marker, 3)
    if end == -1:
        return None, text
    return text[3:end].strip(), text[end + len(marker):]


def scan_markdown_frontmatter(root: Path, label: str) -> tuple[list[GateIssue], dict[str, Any]]:
    issues: list[GateIssue] = []
    files = sorted(path for path in root.rglob("*.md") if path.is_file())
    with_frontmatter = 0
    missing_title = 0
    missing_file_id = 0
    parse_errors = 0

    yaml_mod = None
    try:
        import yaml as yaml_mod  # type: ignore
    except Exception:
        yaml_mod = None

    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            issues.append(issue(f"{label}_decode_error", "error", path, str(exc)))
            continue
        yaml_text, _body = split_frontmatter(text)
        if yaml_text is None:
            issues.append(issue(f"{label}_frontmatter_missing", "error", path, "missing YAML frontmatter"))
            continue
        with_frontmatter += 1
        if "title:" not in yaml_text:
            missing_title += 1
            issues.append(issue(f"{label}_title_missing", "warn", path, "frontmatter has no title key"))
        if "file_id:" not in yaml_text:
            missing_file_id += 1
            issues.append(issue(f"{label}_file_id_missing", "warn", path, "frontmatter has no file_id key"))
        if yaml_mod is not None:
            try:
                loaded = yaml_mod.safe_load(yaml_text) or {}
                if not isinstance(loaded, dict):
                    raise ValueError("frontmatter root is not a mapping")
            except Exception as exc:
                parse_errors += 1
                issues.append(issue(f"{label}_yaml_parse_error", "error", path, str(exc)))

    return issues, {
        "root": rel(root),
        "files": len(files),
        "with_frontmatter": with_frontmatter,
        "missing_title": missing_title,
        "missing_file_id": missing_file_id,
        "parse_errors": parse_errors,
    }


def iter_markdown_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.rglob("*.md") if path.is_file())


def normalize_text_for_policy(text: str) -> str:
    return text.replace("\\", "/")


def read_policy_text(path: Path) -> str:
    try:
        return normalize_text_for_policy(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return ""


def find_unapproved_vault_932_lines(text: str, needle: str) -> list[int]:
    allowed_lower_terms = (
        "pointer",
        "ignore",
        "placeholder",
        "do not",
        "never",
        "only",
        "external",
        "scratch",
    )
    allowed_terms = (
        "포인터",
        "허용",
        "금지",
        "외부",
        "실작업",
        "작은",
        "실제",
    )
    hits: list[int] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if needle not in line:
            continue
        lowered = line.lower()
        if any(term in lowered for term in allowed_lower_terms):
            continue
        if any(term in line for term in allowed_terms):
            continue
        hits.append(lineno)
    return hits


def find_same_line_test_932_lines(text: str) -> list[int]:
    hits: list[int] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if "931.tools" in line and "test_{tool}.py" in line:
            hits.append(lineno)
    return hits


def is_stale_reference_exception(path: Path, text: str) -> bool:
    rel_path = rel(path)
    return rel_path in STALE_REFERENCE_EXCEPTION_FILES and "do not edit it" in text


def markdown_policy_value(value: str) -> str:
    normalized = value.replace("\\", "/")
    # [[900.maintenance]] - 유지보수 시스템
    if normalized.startswith((_fid_rel("q0xak1fez2", fallback="900.maintenance") + "/")):
        return f"[[{normalized}]]"
    return value


def scan_policy_alignment() -> tuple[list[GateIssue], dict[str, Any]]:
    issues: list[GateIssue] = []
    rule_files = iter_markdown_files(RULE_DIR)
    rule_text_by_file = {path: read_policy_text(path) for path in rule_files}
    combined_rule_text = "\n".join(rule_text_by_file.values())
    external_temp = str(EXTERNAL_TEMP_TOOLS_DIR).replace("\\", "/")

    required_rule_policies = [
        (
            "rule_external_temp_tools_policy",
            "external 932 tools workspace",
            [external_temp],
        ),
        (
            "rule_strict_931_test_policy",
            # [[911.test]] - 메인 샌드박스
            "strict test specs/reports in 911.test",
            [_fid_name("wgw68p7akm", fallback="911.test"), "933" + ".test"],
        ),
        (
            "rule_code_harness_test_gate_policy",
            "code-harness test gate command",
            [",.code-harness.test-gate.py", "test-gate"],
        ),
    ]

    rule_required_rows = []
    for code, label, needles in required_rule_policies:
        hits = [needle for needle in needles if needle in combined_rule_text]
        ok = bool(hits)
        if not ok:
            issues.append(issue("rule_policy_not_reflected", "error", RULE_DIR, f"{label} is present in Python policy but missing from rule text."))
        rule_required_rows.append({"code": code, "label": label, "ok": ok, "hits": hits})

    stale_rows = []
    stale_exception_rows = []
    # [[930.agent]] - AI 작업공간
    stale_full_vault_932 = (_fid_rel("sg9mc0ekaj", fallback="900.maintenance/930.agent") + "/931.tools")
    for label, root in (("rule", RULE_DIR), ("skill", SKILL_DIR), ("memory", MEMORY_DIR)):
        for path in iter_markdown_files(root):
            text = read_policy_text(path)
            if not text:
                continue
            if is_stale_reference_exception(path, text):
                stale_exception_rows.append({"label": label, "path": rel(path), "reason": "immutable generated diff snapshot"})
                continue
            stale_codes: list[str] = []
            stale_lines = find_unapproved_vault_932_lines(text, stale_full_vault_932)
            if stale_lines:
                stale_codes.append(f"in_vault_932_path_reference:L{','.join(str(item) for item in stale_lines[:5])}")
            test_lines = find_same_line_test_932_lines(text)
            if test_lines:
                stale_codes.append(f"unit_test_py_points_to_932:L{','.join(str(item) for item in test_lines[:5])}")
            if stale_codes:
                stale_rows.append({"label": label, "path": rel(path), "codes": stale_codes})
                issues.append(
                    issue(
                        "stale_policy_reference",
                        "warn",
                        path,
                        ", ".join(stale_codes),
                    )
                )

    return issues, {
        "python_policy": {
            "external_temp_tools": str(EXTERNAL_TEMP_TOOLS_DIR),
            "vault_temp_pointer": rel(VAULT_TEMP_TOOLS_POINTER_DIR),
            "strict_test_dir": rel(TEST_DIR),
            "gate_module": rel(CODE_HARNESS_DIR / ",.code-harness.test-gate.py"),
        },
        "rule_required": rule_required_rows,
        "stale_references": stale_rows[:120],
        "stale_reference_exceptions": stale_exception_rows,
        "stale_reference_count": len(stale_rows),
    }


def run_builtin_commands(extra_py: list[Path] | None = None) -> tuple[list[GateIssue], list[CommandResult]]:
    issues: list[GateIssue] = []
    commands: list[CommandResult] = []

    py_paths = [
        CODE_HARNESS_DIR / ",.code-harness.harness.py",
        CODE_HARNESS_DIR / ",.code-harness.test-gate.py",
    ]
    if extra_py:
        py_paths.extend(extra_py)
    for path in py_paths:
        if path.exists():
            commands.append(run_command(f"py_compile:{path.name}", [sys.executable, "-m", "py_compile", str(path)]))
        else:
            issues.append(issue("py_compile_target_missing", "error", path, "compile target does not exist"))

    harness = CODE_HARNESS_DIR / ",.code-harness.harness.py"
    if harness.exists():
        commands.append(run_command("code-harness --check", [sys.executable, "-X", "utf8", str(harness), "--check"]))
    sentinel_py = CODE_HARNESS_DIR / ",.code-harness.sentinel.py"
    if sentinel_py.exists():
        commands.append(run_command("code-harness sentinel self-test", [sys.executable, "-X", "utf8", str(sentinel_py), "self-test"]))
        commands.append(run_command("code-harness sentinel audit-anti-incidents", [sys.executable, "-X", "utf8", str(sentinel_py), "audit-anti-incidents"]))

    skill_audit = PY_TOOLS_DIR / ",.py.skill.yaml-list.audit.py"
    if skill_audit.exists():
        commands.append(
            run_command(
                "skill yaml-list audit",
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(skill_audit),
                    "--path",
                    str(SKILL_DIR),
                    "--fail-on-error",
                    "--sample",
                    "5",
                ],
                timeout=180,
            )
        )
    else:
        issues.append(issue("skill_yaml_audit_missing", "warn", skill_audit, "optional audit script missing"))

    # Harness connectivity feedback loop (import/resolve/data/tools)
    harness_smoke = PY_TOOLS_DIR / ",.py.harness.connectivity-smoke.py"
    if harness_smoke.exists():
        commands.append(
            run_command(
                "harness connectivity-smoke",
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(harness_smoke),
                    "--invalidate-cache",
                ],
                timeout=300,
            )
        )
    else:
        issues.append(
            issue(
                "harness_connectivity_smoke_missing",
                "warn",
                harness_smoke,
                "optional harness smoke tool missing",
            )
        )

    for result in commands:
        if not result.ok:
            issues.append(issue("command_failed", "error", result.name, f"exit={result.returncode}"))
    return issues, commands


def write_report(payload: dict[str, Any]) -> dict[str, str]:
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    json_path = TEST_DIR / ",.test.rule-skill-gate.latest.json"
    md_path = TEST_DIR / ",.test.rule-skill-gate.latest.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")

    summary = payload["summary"]
    lines = [
        "---",
        'title: ",.test.rule-skill-gate.latest"',
        "type:",
        '  - "test"',
        f"calender: {datetime.now().strftime('%Y-%m-%d')}",
        f"created_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        f"modified_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        "---",
        "",
        "### 1. summary",
        "",
        f"- ok: {summary['ok']}",
        f"- errors: {summary['errors']}",
        f"- warnings: {summary['warnings']}",
        f"- commands: {len(payload.get('commands', []))}",
        "",
        "### 2. issues",
        "",
    ]
    issues = payload.get("issues", [])
    if not issues:
        lines.append("- none")
    else:
        for row in issues[:80]:
            lines.append(f"- {row['severity']} {row['code']}: {row['path']} - {row['detail']}")
        if len(issues) > 80:
            lines.append(f"- ... {len(issues) - 80} more")
    lines.extend(["", "### 3. command results", ""])
    for row in payload.get("commands", []):
        lines.append(f"- {'PASS' if row['ok'] else 'FAIL'} {row['name']} ({row['elapsed_ms']} ms)")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return {"json": rel(json_path), "markdown": rel(md_path)}


def write_evidence_log(payload: dict[str, Any], phase: str = "latest") -> str:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d.%H%M%S")
    safe_phase = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in phase).strip("-") or "latest"
    log_path = LOG_DIR / f",.log.codex.{stamp}.rule-skill-gate.{safe_phase}.md"
    summary = payload["summary"]
    policy = payload.get("details", {}).get("policy_alignment", {})
    lines = [
        "---",
        f'title: ",.log.codex.{stamp}.rule-skill-gate.{safe_phase}"',
        "type:",
        '  - "test"',
        f"calender: {datetime.now().strftime('%Y-%m-%d')}",
        f"created_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        f"modified_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        "---",
        "",
        "### 1. gate summary",
        "",
        f"- phase: {safe_phase}",
        f"- ok: {summary['ok']}",
        f"- errors: {summary['errors']}",
        f"- warnings: {summary['warnings']}",
        "",
        "### 2. python policy evidence",
        "",
    ]
    for key, value in policy.get("python_policy", {}).items():
        lines.append(f"- {key}: {markdown_policy_value(str(value))}")
    lines.extend(["", "### 3. rule reflection check", ""])
    for row in policy.get("rule_required", []):
        lines.append(f"- {'PASS' if row['ok'] else 'FAIL'} {row['label']}: hits={row['hits']}")
    lines.extend(["", "### 4. stale reference samples", ""])
    stale = policy.get("stale_references", [])
    if not stale:
        lines.append("- none")
    else:
        for row in stale[:80]:
            lines.append(f"- {row['label']} {row['path']}: {', '.join(row['codes'])}")
        if len(stale) > 80:
            lines.append(f"- ... {len(stale) - 80} more")
    lines.extend(["", "### 5. command results", ""])
    for row in payload.get("commands", []):
        lines.append(f"- {'PASS' if row['ok'] else 'FAIL'} {row['name']} ({row['elapsed_ms']} ms)")
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return rel(log_path)


def run_gate(write: bool = False, extra_py: list[Path] | None = None) -> dict[str, Any]:
    all_issues: list[GateIssue] = []
    details: dict[str, Any] = {}

    issues, paths = check_required_paths()
    all_issues.extend(issues)
    details["paths"] = paths

    issues, temp_details = check_temp_tools_layout()
    all_issues.extend(issues)
    details["temporary_tools"] = temp_details

    for label, root in (("rule", RULE_DIR), ("skill", SKILL_DIR)):
        if root.exists():
            issues, scan = scan_markdown_frontmatter(root, label)
            all_issues.extend(issues)
            details[f"{label}_frontmatter"] = scan

    issues, policy = scan_policy_alignment()
    all_issues.extend(issues)
    details["policy_alignment"] = policy

    command_issues, commands = run_builtin_commands(extra_py=extra_py)
    all_issues.extend(command_issues)

    errors = sum(1 for item in all_issues if item.severity == "error")
    warnings = sum(1 for item in all_issues if item.severity != "error")
    payload: dict[str, Any] = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "ok": errors == 0,
            "errors": errors,
            "warnings": warnings,
        },
        "details": details,
        "issues": [asdict(item) for item in all_issues],
        "commands": [asdict(item) for item in commands],
    }
    if write:
        payload["reports"] = write_report(payload)
    return payload


def run_self_test() -> dict[str, Any]:
    cases = [
        ("01_external_root", EXTERNAL_TEMP_TOOLS_DIR, "external-root"),
        ("02_external_child", EXTERNAL_TEMP_TOOLS_DIR / "plugin-dev-artifacts", "external-child"),
        ("03_vault_pointer", VAULT_TEMP_TOOLS_POINTER_DIR, "vault-pointer"),
        ("04_vault_root_duplicate", VAULT / "931.tools", "misplaced-vault-temp-tools"),
        # [[931.tools]] - 임시 도구
        ("05_vault_nested_duplicate", VAULT / "300.project/931.tools", "misplaced-vault-temp-tools"),
        ("06_test_dir", TEST_DIR, "not-temp-tools"),
        ("07_suffix_not_match", VAULT / "931.tools-old", "not-temp-tools"),
        ("08_external_quarantine_child", EXTERNAL_TEMP_TOOLS_DIR / "misplaced-vault-root-932-test", "external-child"),
    ]
    rows = []
    failed = 0
    for name, path, expected in cases:
        actual = classify_temp_tools_path(path)
        ok = actual == expected
        if not ok:
            failed += 1
        rows.append({"name": name, "expected": expected, "actual": actual, "ok": ok})
    return {
        "ok": failed == 0,
        "failed": failed,
        "cases": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strict 911.test gate for rule/skill/code-harness work.")
    parser.add_argument("--json", action="store_true", help="print JSON payload")
    parser.add_argument("--write-report", action="store_true", help="write latest report files into 911.test")
    parser.add_argument("--write-log", action="store_true", help="write evidence log into 939.logs")
    parser.add_argument("--phase", default="latest", help="label for evidence log file")
    parser.add_argument("--self-test", action="store_true", help="run embedded 8-case classifier test")
    parser.add_argument("--extra-py", action="append", default=[], help="extra Python file to compile")
    args = parser.parse_args(argv)

    if args.self_test:
        payload = run_self_test()
        if args.write_report:
            payload["reports"] = write_report({
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "summary": {"ok": payload["ok"], "errors": payload["failed"], "warnings": 0},
                "details": {"self_test": payload},
                "issues": [],
                "commands": [],
            })
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            for row in payload["cases"]:
                print(f"{'PASS' if row['ok'] else 'FAIL'} {row['name']}: {row['actual']}")
            print(f"{len(payload['cases']) - payload['failed']}/{len(payload['cases'])} passed")
        return 0 if payload["ok"] else 1

    extra_py = [Path(item).resolve() for item in args.extra_py]
    payload = run_gate(write=args.write_report, extra_py=extra_py)
    if args.write_log:
        payload["logs"] = {"evidence": write_evidence_log(payload, phase=args.phase)}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        summary = payload["summary"]
        print(f"ok={summary['ok']} errors={summary['errors']} warnings={summary['warnings']}")
        for row in payload["issues"][:40]:
            print(f"{row['severity']} {row['code']}: {row['path']} - {row['detail']}")
        reports = payload.get("reports")
        if reports:
            print(f"report={reports['markdown']}")
        logs = payload.get("logs")
        if logs:
            print(f"log={logs['evidence']}")
    return 0 if payload["summary"]["ok"] else 1


_self_mod = sys.modules.get(__name__)
if _self_mod is not None:
    sys.modules.setdefault("code_harness_test_gate", _self_mod)


if __name__ == "__main__":
    raise SystemExit(main())
