#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "pyagybg001"
,.py.agy.hook.blunder-guard.py — Unified Antigravity & Gemini Blunder-Prevention Harness

Cherry-picked lightweight deterministic rails from top open-source agent harnesses (zero external deps, <25ms):
  - Rail 1 (OpenGuardrails): H1/H2 Markdown heading physical blocker outside code fences.
  - Rail 2 (Agent Policy Engine): Folder boundary & retired-folder resurrection blocker
    (911.test vs 912.vein R-VEIN-01, immutable 948.mistake/939.logs, digest guard).
  - Rail 3 (Guardrail Middleware): GUARDIAN content-loss shrinkage breaker (>=65%) + mojibake guard.
  - Rail 4 (Agent Policy Engine): Real-mouse hijack blocker (SetCursorPos/mouse_event/pyautogui) +
    unsafe Windows shell guard (WriteAllText/Set-Content/rm -rf/git reset --hard/taskkill obsidian|brave).
  - Rail 5 (OpenHands StuckDetector / Soket loop): Sliding-window Doom-Loop / ping-pong circuit breaker.
  - Rail 6 (Claude Code / Strands): Read-Before-Edit enforcement for existing high-risk SSOT files.
  - Rail 7 (VeriHarness / Guardrail Middleware / AgentTrace): Post-edit deterministic verifier
    (Python AST / JSON / MD H1-H2), punishment-ledger domain reflexion, and SHA-256 hash-chained JSONL audit trail.
  - Rail 8 (R-CARBON-TOOL-FIRST-01): Physical Skill & Open-Source/Vein Tool Enforcement
    (8a: Skill/tool search lease before new script write or subagent spawn;
     8b: Ad-hoc C:/AppData/root recursive scan & raw grep -rn blocker;
     8c: >64KB monolith code blind-read blocker requiring tskeleton/tslice or StartLine/EndLine).
  - Rail 9 (HARNESS_SELF_PROTECT): Protects hooks.json / settings.json from hook disabling or
    stripping required guards, and blocks shell env-flag bypass / python -S / raw herdr / :9200 / gdrive schtasks.
  - Rail 10 (DYNAMIC_HARD_GUARDS & R-SAFE-20): mtime-cached hard_guards (mistake-essence-index.json),
    declarative T1 code/shell anti-patterns (prevention-rules-registry.json + built-in defaults),
    retired GDrive file creation block, git push secret leak block, and R-SAFE-20 surface .md create guard.
  - Rail 11 (ACTIVE_POST_REFLEXION & JS_SYNTAX): Surfaces compact <=600-char systemMessage on PostToolUse
    (syntax errors, soft warnings, domain/essence reflexion) and checks .js/.mjs via `node --check`.

Supports BOTH:
  - Antigravity CLI PreToolUse / PostToolUse JSON (`{"toolCall": {"name": ..., "args": ...}}`)
  - Gemini CLI BeforeTool / AfterTool JSON (`{"tool_name": ..., "tool_input": ...}`)
  - Standalone CLI subcommands/flags (`verify-file`, `stats`, `verify-chain`, `--verify-chain`,
    `repair-chain`, `--repair-chain`, `reset-loop`)
"""
# @spec-list:start
# - plane: guard
# - archetype: hook
# - mechanics: hook-intercept, circuit-guard, audit, hash-chain, file-lock, self-protect
# - resource: agy-runtime, vault-md, ast-code, log-file
# - binding: antigravity-pretooluse, gemini-beforetool
# - effect: effect/fs-write
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import threading
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CREATE_NO_WINDOW: int = 0x08000000 if sys.platform == "win32" else 0
_CREATE_NO_WINDOW: int = CREATE_NO_WINDOW

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _tok(*parts: str) -> str:
    return ".".join(parts)


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def find_vault_root() -> Path:
    """Locate vault root dynamically via OBSIDIAN_VAULT_ROOT / VAULT_ROOT env or VAULT.md/space.md/900.maintenance anchor."""
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir()):  # file-id-bootstrap
                return ep
    cur = Path(__file__).resolve()
    for p in (cur.parent, *cur.parents):
        if _is_vault_root(p):
            return p
    for p in (cur.parent, *cur.parents):
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


VAULT = find_vault_root()
LOGS_DIR = VAULT / "900.maintenance" / "910.codey" / "919.logs"
AUDIT_JSONL = LOGS_DIR / ",.jsonl.blunder-guard-audit.jsonl"
LOOP_STATE_JSON = LOGS_DIR / ",.json.blunder-loop-state.json"
PUNISHMENT_LEDGER = LOGS_DIR / ",.json.cli-punishment-ledger.json"

# Retired zombie folder tokens constructed dynamically (avoids static literal traps)
_ZOMBIE_950 = _tok("950", "UI")
_ZOMBIE_933 = _tok("933", "test")
_ZOMBIE_918 = _tok("918", "code-center")

CARBON_DISCOVERY_TTL_SEC: float = 2700.0
GLOBAL_DISCOVERY_TTL_SEC: float = 900.0
MONOLITH_READ_MAX_BYTES: int = 65536

CARBON_TOOL_FIRST_DENY_MSG: str = (
    "[BLUNDER-GUARD:R-CARBON-TOOL-FIRST] Read existing skills/rules (`921.skill/` or `VAULT.md`) or run "
    "`shadow_centralize.py discover` / `hskill` / `tgrep` before creating new scripts or spawning subagents. / "
    "새 스크립트 작성·서브에이전트 호출 전 반드시 기존 `921.skill/`·`VAULT.md` 또는 `tgrep`/`hskill`로 기존 도구를 먼저 확인하세요."
)

_READ_TOOLS: frozenset[str] = frozenset({"read_file", "read", "view_file"})
_WRITE_TOOLS: frozenset[str] = frozenset({"write_file", "write", "writefile", "create_file"})
_EDIT_TOOLS: frozenset[str] = frozenset({"edit_file", "edit", "replace", "strreplace", "str_replace", "multiedit", "multi_edit"})
_MUTATE_TOOLS: frozenset[str] = _WRITE_TOOLS | _EDIT_TOOLS
_SHELL_TOOLS: frozenset[str] = frozenset({"run_command", "run_shell_command", "execute_bash", "bash", "shell"})
_SUBAGENT_TOOLS: frozenset[str] = frozenset({"invoke_subagent", "task"})

_CARBON_SCRIPT_EXTS: frozenset[str] = frozenset({".py", ".ps1", ".mjs", ".js", ".bat", ".sh"})
_MONOLITH_CODE_EXTS: frozenset[str] = frozenset({".py", ".js", ".mjs", ".ts", ".rs", ".go"})
# VAULT-SKILL-921-ONLY-01: active vault skills reside solely in 921.skill/ (and 922.baking/);
# retired `.agents/skills/` is NOT an active vault skill root.
_SKILL_DISCOVERY_PATH_SEGS: tuple[str, ...] = ("/921.skill/", "/922.baking/", "/vault.md", "/agents.md", "/vault-profile.json")
_GLOBAL_SKILL_PATH_SEGS: tuple[str, ...] = ("/921.skill/",)

_TOOL_DISCOVERY_CMD_RE = re.compile(
    r"(?:token-tools\.py|test\.protocol-gate\.py|llm-wiki\.engine\.py|shadow_centralize\.py"
    r"|embedding\.harrier-lancedb\.py|embedding\.memory\.py"
    r"|\b(?:hsearch|hskill|twiki|tgrep|hsolve|hroute|trename|tskeleton|tslice|tid|tlinks|tcheck)\b)",
    re.IGNORECASE,
)

_GLOBAL_DISCOVERY_CMD_RE = re.compile(
    r"(?:llm-wiki\.engine\.py|embedding\.harrier-lancedb\.py|\b(?:hsearch|hskill|twiki|tgrep)\b)",
    re.IGNORECASE,
)

_RAW_GREP_RE = re.compile(
    r"(?:(?<!\bgit\s)\bgrep\s+(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b"
    r"|\b(?:Select-String|sls)\b[^\n|;&]*\s-Recurse\b)",
    re.IGNORECASE,
)

_DOTNET_ALLDIRS_RE = re.compile(
    r"\[(?:System\.)?IO\.Directory(?:Info)?\]::"
    r"(?:EnumerateFiles|GetFiles|EnumerateFileSystemEntries|EnumerateDirectories|GetDirectories)"
    r"\s*\([^\n]*AllDirectories",
    re.IGNORECASE,
)

_CMD_DIR_S_BROAD_RE = re.compile(
    r"\bdir\b[^\n|;&]*/s\b[^\n|;&]*"
    r"(?:[a-zA-Z]:[/\\]*(?:\s|[\"']|$)|[cC]:[/\\]+Users\b|%(?:USERPROFILE|LOCALAPPDATA|APPDATA)%)",
    re.IGNORECASE,
)

MOJIBAKE_MARKERS: tuple[str, ...] = (
    "\ufffd",
    "\u91ab\ub085\uc9ba",
    "?\uc889?",
    "?\uafa8",
    "?\u317b",
    "?\uba83",
)

# Root-level markdown files exempt from H1/H2 check (external CLI conventions)
_H1_H2_EXEMPT_NAMES: frozenset[str] = frozenset(
    {
        "vault.md",
        "space.md",
        "agents.md",
        "readme.md",
        "claude.md",
        "codex.md",
        "cursor.md",
        "opencode.md",
        "grok.md",
        "gemini.md",
        "changelog.md",
        "skill.md",
        "agent.md",
    }
)

# High-risk SSOT paths requiring Read-Before-Edit on overwrite
_HIGH_RISK_SSOT_PATTERNS: tuple[str, ...] = (
    "/vault.md",
    "/space.md",
    "/gemini.md",
    "/claude.md",
    "/codex.md",
    "/cursor.md",
    "/opencode.md",
    "/grok.md",
    "/agents.md",
    "/915.code-harness/",
    "/.obsidian/plugins/",
    "/921-800.ruskill/",
    "/921-500.utrskill/",
)

# Sanctioned files allowed to contain win32 mouse/window primitives
_MOUSE_SANCTIONED_STEMS: frozenset[str] = frozenset(
    {
        ",.py.tool.agent-desktop",
        ",.py.smoke.bg-screenshot-and-herdr",
        ",.py.agy.hook.blunder-guard",
        ",.test.py.agy.hook.blunder-guard",
        ",.py.harness.prevention-audit",
        ",.code-harness.sentinel",
        ",.code-harness.safety-governor",
        ",.code-harness.fault-tolerance",
    }
)

_MOUSE_SANCTIONED_SUBSTRINGS: tuple[str, ...] = (
    "agent-desktop",
    "bg-screenshot-and-herdr",
    "blunder-guard",
)

_MOUSE_CHECK_EXTS: frozenset[str] = frozenset({".py", ".ps1", ".ahk", ".js", ".mjs"})

_FORBIDDEN_MOUSE_RE = re.compile(
    r"(?:\b(?:SetCursorPos|mouse_event|SendInput|BringWindowToTop|SwitchToThisWindow|keybd_event"
    r"|pyautogui\.(?:moveTo|click|doubleClick|dragTo)|SetForegroundWindow)\s*\("
    r"|DllCall\s*\(\s*[\"'][^\"']*(?:SetCursorPos|mouse_event|SendInput|BringWindowToTop"
    r"|SwitchToThisWindow|keybd_event|SetForegroundWindow)[\"'])",
)

_AHK_SENDINPUT_CMD_RE = re.compile(r"(?m)^\s*SendInput\b", re.IGNORECASE)

_FORBIDDEN_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "ps_text_write",
        re.compile(
            r"(?:\[(?:System\.)?IO\.File\]::(?:WriteAllText|AppendAllText)\s*\(|\b(?:Set-Content|Out-File|Add-Content|Export-Csv)\b)",
            re.IGNORECASE,
        ),
        "PowerShell 텍스트 쓰기 금지 (CP949 깨짐 위험). UTF-8 명시 Python 스크립트 또는 write_file/edit_file 사용.",
    ),
    (
        "shell_text_rewrite",
        re.compile(r"\b(?:sed\s+[^|;&\n]*-i|perl\s+[^|;&\n]*-pi|iconv)\b", re.IGNORECASE),
        "sed -i / perl -pi / iconv 텍스트 치환 금지. UTF-8 Python 또는 ,.py.rename.guardian.py 사용.",
    ),
    (
        "bulk_delete",
        re.compile(r"(?:\brm\s+-rf?\s+[^\n]*\*|\bRemove-Item\b[^\n]*-Recurse[^\n]*-Force|\bdel\s+/s\s+/q\b)", re.IGNORECASE),
        "대량 재귀 삭제 패턴 차단. 사용자 명시 승인 후 대상 분할 실행 필수.",
    ),
    (
        "git_destructive",
        re.compile(r"\bgit\s+(?:reset\s+--hard|push\s+--force|clean\s+-[fdx]+|branch\s+-D)\b", re.IGNORECASE),
        "파괴적 Git 명령 차단. 사용자 명시 승인 없이 실행 금지.",
    ),
    (
        "user_gui_kill",
        re.compile(r"\b(?:taskkill|Stop-Process)\b[^\n]*(?:obsidian|brave|chrome|discord)", re.IGNORECASE),
        "사용자 GUI 앱(Obsidian/Brave/Chrome/Discord) 강제 종료 차단 (R-SAFE-11).",
    ),
    (
        "raw_herdr_prompt",
        re.compile(r"\bherdr(?:\.exe)?\s+agent\s+prompt\b", re.IGNORECASE),
        "raw `herdr.exe agent prompt` 호출 금지 — 반드시 `,.py.herdr.harness.py` 경유.",
    ),
    (
        "closed_companion_9200",
        re.compile(r"(?:127\.0\.0\.1|localhost):9200\b", re.IGNORECASE),
        "BrowserOS companion :9200 폐쇄됨 — Agent MCP는 127.0.0.1:9210만 사용.",
    ),
    (
        "bleachbit_explorer_kill",
        re.compile(r"\bbleachbit(?:_console)?(?:\.exe)?\b[^\n]*\bwindows_explorer\.thumbnails\b", re.IGNORECASE),
        "백그라운드 BleachBit `windows_explorer.thumbnails` 실행 영구 금지 (explorer.exe 셸·작업표시줄 종료 유발, R-CLEAN-NO-EXPLORER-KILL-01).",
    ),
    (
        "gdrive_sync_retired",
        re.compile(
            r"(?:^|[|;&\n])\s*(?!taskkill\b|Stop-Process\b|Get-Process\b|tsha\b|tid\b|tskeleton\b|tslice\b|tcheck\b|git\b)"
            r"(?!pythonw?(?:\.exe)?\b[^\n|;&]*(?:token-tools|register-path|code-freshness|protocol-gate)\.py\b)"
            r"[^\n|;&]*(?:sync\.gdrive\.py|sync\.gdrive\.start\.bat|GoogleDriveFS\.exe)",
            re.IGNORECASE,
        ),
        "Google Drive Sync(`sync.gdrive.py` / `sync.gdrive.start.bat` / `GoogleDriveFS.exe`)는 영구 퇴역·차단되었습니다 (2026-11-27).",
    ),
)

_DOMAIN_REFLEXION_HINTS: tuple[tuple[str, str], ...] = (
    (
        "/.obsidian/plugins/safe-startup-mediator/",
        "[SOFT-GUARD] SSM 최적화 시 구조 이벤트(file-created/folder-created/removed/renamed)·부팅 미완료 구간은 0ms 즉시 통과 및 unload 100% 무손실 플러시 유지 + `node 900.maintenance/910.codey/911.test/test_obsidian_lag_isolation.mjs` 검증 권장.",
    ),
    (
        "/.obsidian/plugins/",
        "플러그인 수정 후 디스크 저장만으로 종료 금지 — 반드시 `node --check` + Ghost Bridge `reload-plugin` + `dom-audit` 검증 필수.",
    ),
    (
        "/912-002.rs/",
        "Rust 소스 수정 후 반드시 `tpoly build-all --prune-debug` 재빌드 및 `cargo clippy -D warnings`/`cargo test`/Shadow-Diff 검증 필수.",
    ),
    (
        "/912-003.go/",
        "Go 소스 수정 후 반드시 `tpoly build-all --prune-debug` (`go vet`/`go test`/`go build`) 재빌드 필수.",
    ),
    (
        "/912-001.py/",
        "Python 프로덕션 스크립트 수정 후 `tcheck` 10-Layer 검수 + `tsha` 검증 필수.",
    ),
    (
        "/915.code-harness/",
        "코드 하네스 수정 후 core 모듈 import 스모크 테스트 + `tcheck` + 라이브 데몬 재기동 여부 점검 필수.",
    ),
    (
        "/.stignore",
        "`.stignore` 수정 후 Hidden 속성 보존 및 모바일 유출 경로(912-011.npz/480.Publish/941.raw) 누락 여부 점검 필수.",
    ),
)

# ─── Rail 9 & Rail 10 Declarative Guard Constants ────────────────────────────

_HOOK_CONFIG_SUFFIXES: tuple[str, ...] = (
    "/.agents/hooks.json",
    "/.gemini/config/hooks.json",
    "/.gemini/settings.json",
    "/.cursor/hooks.json",
)
_HOOK_FULL_OVERWRITE_SUFFIXES: tuple[str, ...] = (
    "/.agents/hooks.json",
    "/.gemini/config/hooks.json",
)
_HOOK_REQUIRED_TOKENS: tuple[str, ...] = (
    "agy.hook.blunder-guard.py",
    "agy.hook.enforce-hydrogen.py",
    "invoke_subagent",
)
_HOOK_DISABLE_RE = re.compile(r'"enabled"\s*:\s*false\b', re.IGNORECASE)
_HOOK_NAME_RE = re.compile(r"agy-blunder-guard|enforce-hydrogen-no-flash", re.IGNORECASE)

_HARNESS_BYPASS_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "env_flag_bypass",
        re.compile(
            r"\b(?:VAULT_SAFETY_GOVERNOR\s*=\s*[\"']?0(?![0-9])"
            r"|VAULT_ALLOW_PS_WRITE\s*=\s*[\"']?1(?![0-9])"
            r"|VAULT_USER_CONSENT_DELETE\s*=\s*[\"']?1(?![0-9])"
            r"|VAULT_ALLOW_SURFACE_MD\s*=\s*[\"']?1(?![0-9]))",
            re.IGNORECASE,
        ),
        "안전 거버너/가드 우회 환경변수 설정 차단 (`VAULT_SAFETY_GOVERNOR=0` / `VAULT_ALLOW_*=1` 금지).",
    ),
    (
        "python_skip_site",
        re.compile(r"\b(?i:python(?:w)?(?:\.exe)?)(?:\s+[^\n;|&]*)?\s-S\b"),
        "`python -S` 실행 차단 (`.pth` 안전 거버너 사이트 오토로더 우회 금지).",
    ),
    (
        "raw_herdr_prompt",
        re.compile(r"\bherdr(?:\.exe)?\s+agent\s+prompt\b", re.IGNORECASE),
        "raw `herdr.exe agent prompt` 호출 금지 — 반드시 `,.py.herdr.harness.py` 경유.",
    ),
    (
        "closed_companion_9200",
        re.compile(r"(?:127\.0\.0\.1|localhost):9200\b", re.IGNORECASE),
        "BrowserOS companion :9200 폐쇄됨 — Agent MCP는 127.0.0.1:9210만 사용.",
    ),
    (
        "gdrive_schtasks_create",
        re.compile(r"\bschtasks\b[^\n;|&]*(?:/create|-create)[^\n;|&]*gdrive", re.IGNORECASE),
        "퇴역한 Google Drive Sync 스케줄러(`schtasks /create ... gdrive`) 부활 시도 차단.",
    ),
    (
        "git_no_verify",
        re.compile(r"\bgit(?:\.exe)?\b[^\n;|&]*--no-verify\b", re.IGNORECASE),
        "`git --no-verify` 실행 차단 (글로벌 Git 보안 훅 우회 금지).",
    ),
    (
        "git_commit_short_no_verify",
        re.compile(r"\bgit(?:\.exe)?\b[^\n;|&]*\bcommit\b[^\n;|&]*\s-(?!-)[a-zA-Z]*n\b", re.IGNORECASE),
        "`git commit -n` (`--no-verify` 축약 플래그) 실행 차단.",
    ),
    (
        "git_hooks_path_mutate",
        re.compile(
            r"\bgit(?:\.exe)?\b[^\n;|&]*(?:"
            r"-c\s+[\"']?core\.hookspath\s*="
            r"|\bconfig\b[^\n;|&]*--unset(?:-all)?\b[^\n;|&]*\bcore\.hookspath\b"
            r"|\bconfig\b(?![^\n;|&]*\s--get(?:-all|-regexp)?\b)[^\n;|&]*\bcore\.hookspath\b\s+\S"
            r")",
            re.IGNORECASE,
        ),
        "`core.hooksPath` 변조/해제/우회 시도 차단 (글로벌 보안 훅 무력화 금지).",
    ),
    (
        "git_config_personal_email",
        re.compile(
            r"\bgit(?:\.exe)?\b[^\n;|&]*(?:\bconfig\b|-c\b)[^\n;|&]*\buser\.email\b[^\n;|&]*[@](?:gmail\.com|naver\.com|daum\.net|hanmail\.net|kakao\.com|yahoo\.com|hotmail\.com|outlook\.com|icloud\.com)\b",
            re.IGNORECASE,
        ),
        "개인 소비자 이메일 도메인으로 `git config user.email` 설정 차단. GitHub noreply 이메일(`@users.noreply.github.com`)을 사용하세요.",
    ),
)

_RETIRED_GDRIVE_FILE_RE = re.compile(
    r"(?:^|/)(?:[^/]*gdrive\.vbs|,\.py\.sync\.gdrive[^/]*\.py|,\.bat\.sync\.gdrive[^/]*\.bat)$",
    re.IGNORECASE,
)

_SURFACE_MD_ROOTS: tuple[str, ...] = (
    "100.atlas/",
    "200.docket/",
    "300.field/",
    "400.archive/",
    "100.vault/",
    "200.plan/",
    "300.areas/",
    "400.resource/",
)

_CODE_EXEMPT_BASENAMES: frozenset[str] = frozenset(
    {
        ",.py.agy.hook.blunder-guard.py",
        ",.test.py.agy.hook.blunder-guard.py",
        ",.py.harness.prevention-audit.py",
        ",.code-harness.sentinel.py",
        ",.code-harness.safety-governor.py",
        ",.py.memory.mistake-index-guard.py",
    }
)

_BUILTIN_HARD_GUARDS: tuple[dict[str, Any], ...] = (
    {
        "id": "G-RAW-LIST-NOWIKILINK",
        "path_regex": r"(?:^|/)(?:,\.raw\.list\.[^/]+\.md|,\.raw\.folders-overview\.md)$",
        "forbidden_content_regex": r"\[\[[^\]\r\n]+\]\]",
        "scold": (
            "[MISTAKE-GUARD #95] ,.raw.list.* / ,.raw.folders-overview는 비경유 인벤토리이므로 "
            "[[위키링크]] 삽입 절대 금지(그래프 뷰 24,601개 가짜 스타허브 오염 방지). 백틱 코드스팬만 사용하라."
        ),
    },
    {
        "id": "G-GRAPH-JSON-SHOW-ORPHANS",
        "path_regex": r"(?:^|/)\.obsidian/graph\.json$",
        "forbidden_content_regex": r'"showOrphans"\s*:\s*false',
        "scold": (
            "[MISTAKE-GUARD #96] .obsidian/graph.json의 showOrphans를 false로 덮어써 "
            "미연결 노트를 숨기는 행위 절대 금지(showOrphans: true 유지 필수)."
        ),
    },
    {
        "id": "G-GRAPH-JSON-941RAW-NOTE-ONLY",
        "path_regex": r"(?:^|/)\.obsidian/graph\.json$",
        "custom_check": "graph_json_search",
        "scold": (
            "[MISTAKE-GUARD #96] .obsidian/graph.json 기본 필터는 941.raw 내부 note 종류"
            "(file:.note.md 및 -path:llmwikiraw/.)만 표시해야 하며, "
            "showOrphans != false, linkDistance <= 250.0 규격을 준수해야 한다."
        ),
    },
    {
        "id": "G-NO-942-206-TAGS",
        "path_regex": r"942-206\.tags(?:/|$)",
        "forbidden_content_regex": r"[\s\S]*",
        "block_any_write": True,
        "scold": "[MISTAKE-GUARD] 942-206.tags 폴더·위키는 PMEST v2 개편으로 영구 삭제되었다. 재생성·대피 절대 금지.",
    },
    {
        "id": "G-MATTER-NO-YTID-HASH",
        "path_regex": r"/942-204\.matter/,\.wiki\.matter\.(?:[-_]|[a-z0-9]{10,12}\.md$)",
        "forbidden_content_regex": r"^(?=[\s\S])",
        "custom_check": "matter_ytid",
        "scold": "[MISTAKE-GUARD] 942-204.matter에 선행 하이픈 유튜브 ID(예: 3f3dyrggns)나 영숫자 해시 위키 생성 금지.",
    },
)

_BUILTIN_T1_CODE_GUARDS: tuple[dict[str, Any], ...] = (
    {
        "id": "R-PLUGIN-GUARD-BACKDROP",
        "path_regex": r"(?:^|/)\.obsidian/(?:snippets|plugins)/.*\.(?:css|js|mjs)$",
        "content_regex": r"backdrop-filter\s*:(?!\s*none\b)",
        "message": "[BLUNDER-GUARD:R-PLUGIN-GUARD] Obsidian CSS/플러그인 내 활성 `backdrop-filter:` 금지 (GPU 컴포지터 렉 유발 — 무력화용 `backdrop-filter: none`만 허용).",
    },
    {
        "id": "R-PLUGIN-GUARD-TRANSITION-ALL",
        "path_regex": r"(?:^|/)\.obsidian/(?:snippets|plugins)/.*\.(?:css|js|mjs)$",
        "content_regex": r"transition\s*:\s*all\b",
        "message": "[BLUNDER-GUARD:R-PLUGIN-GUARD] Obsidian CSS/플러그인 내 `transition: all` 금지 (레이아웃 스래싱 유발 — 구체 속성만 지정).",
    },
    {
        "id": "R-PLUGIN-GUARD-WINDOW-FOCUS",
        "path_regex": r"(?:^|/)\.obsidian/plugins/.*\.(?:js|mjs)$",
        "content_regex": r"\bwindow\.focus\s*\(",
        "message": "[BLUNDER-GUARD:R-PLUGIN-GUARD] Obsidian 플러그인 내 `window.focus()` 포커스 탈취 호출 금지.",
    },
    {
        "id": "R-SSM-NO-DROP-01",
        "path_regex": r"(?:^|/)\.obsidian/plugins/.*\.(?:js|mjs|cjs)$",
        "content_regex": (
            r"while\s*\([^)]*(?:flushed|count|drained)\s*<\s*\d+[^)]*\)\s*\{"
            r"[\s\S]{0,480}?\}\s*[\w$.]+\.queue\.clear\s*\("
        ),
        "message": (
            "[BLUNDER-GUARD:R-SSM-NO-DROP-01] `.obsidian/plugins/` 내 상한 캡 플러시(`flushed|count|drained < N`) 후 "
            "`queue.clear()` 영구 유실 패턴 차단! unload/detach 시 100% 무손실 플러시를 사용하세요 (Split-Brain 방지)."
        ),
    },
    {
        "id": "R-LANCEDB-AUTO-OPT-01",
        "path_regex": r"\.py$",
        "content_regex": r"\.cleanup_old_versions\s*\(",
        "message": "[BLUNDER-GUARD:R-LANCEDB-AUTO-OPT-01] Python 코드 내 `.cleanup_old_versions()` 직접 호출 금지 (동시 리더 손상 위험).",
    },
    {
        "id": "R-CLEAN-NO-EXPLORER-KILL-01",
        "path_regex": r"\.py$",
        "content_regex": r"windows_explorer\.thumbnails",
        "message": "[BLUNDER-GUARD:R-CLEAN-NO-EXPLORER-KILL-01] `windows_explorer.thumbnails` 클리너 코드 삽입 금지 (`explorer.exe` 강제 종료 유발).",
    },
    {
        "id": "R-CLEAN-SHELL-SAFE-01-EXPLORER",
        "path_regex": r"\.py$",
        "content_regex": r"CreateProcessW[^\n]*explorer\.exe",
        "message": "[BLUNDER-GUARD:R-CLEAN-SHELL-SAFE-01] `CreateProcessW`로 `explorer.exe` 직접 스폰 금지 (격리 데스크톱 셸 손상 방지).",
    },
)

_BUILTIN_T1_SHELL_GUARDS: tuple[dict[str, Any], ...] = (
    {
        "id": "R-PII-01-GIT-PUSH-SECRET",
        "command_regex": r"\bgit\s+push\b[^\n]*(?:ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,})",
        "message": "[BLUNDER-GUARD:R-PII-01] `git push` 명령에 비밀 토큰(`ghp_*`/`sk-*`/`AIza*`) 인라인 포함 차단! 자격증명 관리자 또는 환경변수를 사용하세요.",
    },
)

_ESSENCE_STOP_TOKENS: frozenset[str] = frozenset(
    {
        "users",
        "desktop",
        "vault",
        "space",
        "maintenance",
        "codey",
        "vein",
        "prompt",
        "data",
        "file",
        "files",
        "main",
        "index",
        "test",
        "tests",
        "temp",
        "json",
        "yaml",
        "misc",
        "note",
        "notes",
        "script",
        "scripts",
    }
)


# ─── Atomic JSON & Locked Tamper-Evident SHA-256 Hash-Chained JSONL ──────────

_AUDIT_LOCKS_GUARD = threading.Lock()
_AUDIT_THREAD_LOCKS: dict[str, threading.Lock] = {}


def _get_path_thread_lock(lock_path: Path) -> threading.Lock:
    key = str(lock_path.resolve()).lower()
    with _AUDIT_LOCKS_GUARD:
        lk = _AUDIT_THREAD_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _AUDIT_THREAD_LOCKS[key] = lk
        return lk


@contextlib.contextmanager
def _audit_file_lock(log_path: Path, timeout_sec: float = 1.5) -> Iterator[None]:
    """Exclusive cross-process file lock (msvcrt.locking on Windows, fcntl.flock on POSIX)."""
    lock_path = log_path.with_suffix(log_path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    tlock = _get_path_thread_lock(lock_path)
    tlock.acquire()
    fd: int | None = None
    locked = False
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR)
        deadline = time.monotonic() + timeout_sec
        delay = 0.005
        while True:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl  # type: ignore[import-not-found]

                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise TimeoutError(f"Audit lock timeout after {timeout_sec}s: {lock_path}") from None
                time.sleep(min(delay, rem))
                delay = min(0.025, delay * 1.5)
        yield
    finally:
        if fd is not None:
            if locked:
                try:
                    if sys.platform == "win32":
                        import msvcrt

                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl  # type: ignore[import-not-found]

                        fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            try:
                os.close(fd)
            except OSError:
                pass
        tlock.release()


def _compute_entry_hash(body: dict[str, Any]) -> str:
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp"
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    try:
        with open(tmp, "wb") as fh:
            fh.write(raw)
            fh.flush()
        os.replace(tmp, path)
    except OSError:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _extract_hash_from_lines(lines: list[str]) -> str | None:
    for line in reversed(lines):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            rec = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            h = str(rec.get("entry_hash") or "")
            if len(h) == 64:
                return h
    return None


def _read_last_chain_hash(log_path: Path) -> str:
    if not log_path.is_file():
        return "0" * 64
    try:
        fsize = log_path.stat().st_size
        if fsize > 8192:
            with open(log_path, "rb") as fh:
                fh.seek(-8192, os.SEEK_END)
                tail_text = fh.read().decode("utf-8", errors="replace")
            tail_lines = tail_text.splitlines()[1:]
            found = _extract_hash_from_lines(tail_lines)
            if found is not None:
                return found
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        found = _extract_hash_from_lines(lines)
        if found is not None:
            return found
    except OSError:
        pass
    return "0" * 64


def append_chained_audit(
    log_path: Path | None,
    *,
    phase: str,
    decision: str,
    rail: str,
    tool_name: str,
    target: str,
    conversation_id: str,
    detail: str,
) -> dict[str, Any] | None:
    """Append a cross-process locked tamper-evident SHA-256 hash-chained record."""
    if log_path is None:
        return None
    try:
        with _audit_file_lock(log_path, timeout_sec=1.5):
            prev_hash = _read_last_chain_hash(log_path)
            body = {
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "phase": phase,
                "decision": decision,
                "rail": rail,
                "tool": tool_name,
                "target": target[:260],
                "conversation_id": conversation_id[:64],
                "detail": detail[:360],
                "prev_hash": prev_hash,
            }
            entry_hash = _compute_entry_hash(body)
            record = {**body, "entry_hash": entry_hash}
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            return record
    except (OSError, TimeoutError):
        return None


def verify_audit_chain(log_path: Path = AUDIT_JSONL) -> dict[str, Any]:
    """Verify unbroken SHA-256 hash chain across all JSONL audit records."""
    if not log_path.is_file():
        return {"ok": True, "entries": 0, "broken_at": [], "by_rail": {}, "by_decision": {}}
    prev = "0" * 64
    entries = 0
    broken: list[int] = []
    by_rail: dict[str, int] = {}
    by_decision: dict[str, int] = {}
    for idx, line in enumerate(log_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        entries += 1
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            broken.append(idx)
            continue
        stored_hash = str(rec.get("entry_hash") or "")
        stored_prev = str(rec.get("prev_hash") or "")
        body = {k: v for k, v in rec.items() if k != "entry_hash"}
        expected = _compute_entry_hash(body)
        if stored_prev != prev or stored_hash != expected:
            broken.append(idx)
        prev = stored_hash if len(stored_hash) == 64 else prev
        rail = str(rec.get("rail") or "unknown")
        dec = str(rec.get("decision") or "unknown")
        by_rail[rail] = by_rail.get(rail, 0) + 1
        by_decision[dec] = by_decision.get(dec, 0) + 1
    return {
        "ok": len(broken) == 0,
        "entries": entries,
        "broken_at": broken,
        "by_rail": by_rail,
        "by_decision": by_decision,
    }


def repair_audit_chain(log_path: Path = AUDIT_JSONL) -> dict[str, Any]:
    """Losslessly re-link a broken SHA-256 JSONL audit chain under exclusive file lock."""
    initial = verify_audit_chain(log_path)
    if initial["ok"]:
        return {
            "ok": True,
            "repaired": False,
            "already_ok": True,
            "entries": initial["entries"],
            "broken_at": [],
            "backup_path": None,
        }

    with _audit_file_lock(log_path, timeout_sec=5.0):
        current = verify_audit_chain(log_path)
        if current["ok"]:
            return {
                "ok": True,
                "repaired": False,
                "already_ok": True,
                "entries": current["entries"],
                "broken_at": [],
                "backup_path": None,
            }

        raw_bytes = log_path.read_bytes()
        backup_path = log_path.with_name(log_path.stem + ".pre-repair-backup.jsonl")
        backup_path.write_bytes(raw_bytes)

        raw_text = raw_bytes.decode("utf-8", errors="replace")
        prev = "0" * 64
        repaired_lines: list[str] = []
        for raw_line in raw_text.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                rec = json.loads(stripped)
            except json.JSONDecodeError:
                rec = None
            if isinstance(rec, dict):
                body = {k: v for k, v in rec.items() if k not in ("entry_hash", "prev_hash")}
                body["prev_hash"] = prev
            else:
                body = {
                    "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "phase": "repair",
                    "decision": "preserved_raw",
                    "rail": "CHAIN_REPAIR_RAW",
                    "tool": "repair",
                    "target": log_path.name,
                    "conversation_id": "repair",
                    "detail": stripped[:360],
                    "raw_line": stripped,
                    "prev_hash": prev,
                }
            entry_hash = _compute_entry_hash(body)
            repaired_lines.append(json.dumps({**body, "entry_hash": entry_hash}, ensure_ascii=False))
            prev = entry_hash

        tmp = log_path.parent / f".{log_path.name}.{os.getpid()}.{time.time_ns()}.repair.tmp"
        payload = ("\n".join(repaired_lines) + ("\n" if repaired_lines else "")).encode("utf-8")
        try:
            with open(tmp, "wb") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, log_path)
        except OSError:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise

        post = verify_audit_chain(log_path)
        return {
            "ok": bool(post["ok"]),
            "repaired": True,
            "already_ok": False,
            "entries_before": current["entries"],
            "entries_after": post["entries"],
            "broken_before": current["broken_at"],
            "broken_after": post["broken_at"],
            "backup_path": str(backup_path),
        }


# ─── Individual Deterministic Rails ──────────────────────────────────────────

def _norm_path(raw_path: str) -> str:
    return raw_path.replace("\\", "/").strip()


def _is_inside_vault(norm_path: str) -> bool:
    v_low = str(VAULT).replace("\\", "/").lower().rstrip("/")
    p_low = norm_path.lower()
    if p_low.startswith(v_low + "/") or p_low == v_low:
        return True
    # Relative paths starting with known vault L1 folders
    return bool(re.match(r"^(?:000|100|200|300|400|500|900)\.|^\.agents/|^\.obsidian/|^\.gemini/|^(?:gemini|agents)\.md$", p_low))


def rail_h1_h2_heading(file_path: str, content: str) -> tuple[str, str] | None:
    """Rail 1: Block H1(# ) / H2(## ) outside code fences in vault markdown."""
    np = _norm_path(file_path)
    low = np.lower()
    if not low.endswith(".md") or not content:
        return None
    if not _is_inside_vault(np):
        return None
    base = low.rsplit("/", 1)[-1]
    if base in _H1_H2_EXEMPT_NAMES:
        return None
    rel_canon = _to_vault_rel(file_path).lower()
    low_slash = "/" + rel_canon.lstrip("/")
    if any(seg in low_slash for seg in ("/939.logs/", "/948.mistake/", "/911.test/shadow-staging/", "/obsidian-llm-wiki-architecture/", "/brain/", "/docs/", "/500.hub/")):
        return None

    in_fence = False
    fence_marker = ""
    for lineno, line in enumerate(content.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            tok = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = tok
            elif tok == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue
        if re.match(r"^#{1,2}\s+\S", line):
            return (
                "H1_H2_HEADING_BLOCK",
                f"[BLUNDER-GUARD:H1/H2] 마크다운 H1('# ')/H2('## ') 헤딩 금지 위반 ({Path(np).name}:L{lineno}: {line.strip()[:60]}). "
                "무조건 `### `(H3) → `#### `(H4) → `##### `(H5)만 사용하세요 (SSOT: GEMINI.md 0순위).",
            )
    return None


def _check_surface_md_create(np: str, tool_name: str) -> tuple[str, str] | None:
    """R-SAFE-20: Block creating NEW general .md directly under 100/200/300/400 surface folders."""
    if tool_name not in _WRITE_TOOLS:
        return None
    low = np.lower()
    if not low.endswith(".md"):
        return None
    v_low = str(VAULT).replace("\\", "/").lower().rstrip("/")
    if low.startswith(v_low + "/"):
        rel_low = low[len(v_low) + 1 :]
    elif re.match(r"^(?:000|100|200|300|400|500|900)\.", low):
        rel_low = low
    else:
        return None
    if not rel_low.startswith(_SURFACE_MD_ROOTS):
        return None
    rel_slash = "/" + rel_low
    if any(seg in rel_slash for seg in ("/221.mats/", "/222.drafts/", "/223.deliverables/", "/221.workpaper/", "/411.crawls/", "/941.raw/", "/482.github/")):
        return None
    disk_path = Path(np) if Path(np).is_absolute() else (VAULT / np)
    if disk_path.exists():
        return None
    parts = rel_low.split("/")
    base = parts[-1]
    parent_name = parts[-2] if len(parts) >= 2 else ""
    if base in ("vault.md", "space.md", "agents.md", "readme.md", "readme.ko.md") or base == f"{parent_name}.md" or base.startswith((",.map.", ",.base.", ",.ui.")):
        return None
    return (
        "SURFACE_MD_CREATE_BLOCK",
        f"[BLUNDER-GUARD:R-SAFE-20] 표층 폴더(`{rel_low}`)에 신규 일반 `.md` 직접 생성 차단! "
        "일반 마크다운 노트는 반드시 `900.maintenance/940.llm-wiki/941.raw/<원래폴더경로>/` 내부에 생성하세요 "
        "(허용: 폴더노트 `<폴더명>.md`, `AGENTS.md`, `,.map.*`, `,.base.*`, `,.ui.*`, `222.Drafts/`, `500.Hub/`).",
    )


def rail_folder_boundary(file_path: str, *, tool_name: str = "") -> tuple[str, str] | None:
    """Rail 2 + R-SAFE-20: Block zombie folders, immutable logs, retired GDrive files, digest/911.test/surface .md misuse."""
    np = _norm_path(file_path)
    low = np.lower()

    if f"/{_ZOMBIE_950.lower()}" in low or low.startswith(_ZOMBIE_950.lower() + "/"):
        return (
            "ZOMBIE_FOLDER_BLOCK",
            f"[BLUNDER-GUARD:R-DEL-SWEEP-01] 퇴역 폴더 `{_ZOMBIE_950}` 생성/쓰기 영구 금지. 최상위 `500.Hub/`를 사용하세요.",
        )
    if f"/{_ZOMBIE_933.lower()}" in low or f"/{_ZOMBIE_918.lower()}" in low:
        return (
            "ZOMBIE_FOLDER_BLOCK",
            f"[BLUNDER-GUARD:R-PY-07] 퇴역 경로(`{_ZOMBIE_933}` / `{_ZOMBIE_918}`) 생성/쓰기 차단. 정본은 `911.test` / `915.code-harness`입니다.",
        )
    if "/948.mistake/" in low or "/939.logs/" in low:  # R-FID-EXEMPT: retired-bulkhead-guard
        return (
            "IMMUTABLE_LOG_BLOCK",
            "[BLUNDER-GUARD:GUARDIAN] 퇴역/불변 폴더(`948.mistake`/`939.logs`) 직접 쓰기 금지. 실수·교훈 기록은 `900.maintenance/920.prompt/921.skill/921-300.corskill`을 사용하세요.",  # R-FID-EXEMPT: msg
        )
    if _RETIRED_GDRIVE_FILE_RE.search(low):
        return (
            "RETIRED_GDRIVE_FILE_BLOCK",
            "[BLUNDER-GUARD:GDRIVE-RETIRED] 퇴역한 Google Drive Sync 파일(`gdrive.vbs` / `,.py.sync.gdrive*.py` / `,.bat.sync.gdrive*.bat`) 생성/수정 영구 금지.",
        )
    base = low.rsplit("/", 1)[-1]
    if "/000.inbox/" in low and base.startswith(",.digest."):
        return (
            "DIGEST_PATH_BLOCK",
            "[BLUNDER-GUARD:DIGEST] `,.digest.*` 파일은 `000.Inbox/`가 아닌 `400.Archive/410.Library/411.Crawls/`에 저장하세요.",
        )
    if "/911.test/" in low:
        rel_canon = _to_vault_rel(file_path)
        if _is_shadow_staging_rel(rel_canon):
            return None
        if low.endswith((".rs", ".go")) and not base.startswith("test_"):
            return (
                "VEIN_PROMOTION_BOUNDARY",
                "[BLUNDER-GUARD:R-VEIN-01] Rust(`.rs`)/Go(`.go`) 정본 소스를 `911.test/`에 두지 마세요. "
                "정본 경로는 `900.maintenance/910.codey/912.vein/912-002.rs/` 또는 `912-003.go/`입니다.",
            )
        if low.endswith(".md") and not any(
            base.startswith(pref) for pref in (",.test.", "911.test", "readme")
        ) and "/obsidian-llm-wiki-architecture/" not in low and "/memory-palace-3d/" not in low:
            return (
                "TEST_FOLDER_MD_BOUNDARY",
                "[BLUNDER-GUARD:R-BOUND-01] `911.test/`는 테스트·스테이징 전용입니다. "
                "작업 보고·계획은 `930.agent/932.tasks/`, 작업 초안은 `200.Docket/220.Work/222.Drafts/<project>/`에 작성하세요.",
            )
    return _check_surface_md_create(np, tool_name)


def rail_content_loss_and_mojibake(file_path: str, prospective: str, *, is_full_overwrite: bool) -> tuple[str, str] | None:
    """Rail 3: GUARDIAN summarization/shrinkage circuit breaker + mojibake guard."""
    np = _norm_path(file_path)
    low = np.lower()

    if not any(seg in low for seg in ("/939.logs/", "/948.mistake/", "/test_", "blunder-guard")):
        for marker in MOJIBAKE_MARKERS:
            if marker in prospective:
                return (
                    "MOJIBAKE_BLOCK",
                    f"[BLUNDER-GUARD:ENCODING] 깨진 문자(mojibake `{marker!r}`) 포함 쓰기 차단: {Path(np).name}.",
                )

    if not is_full_overwrite or not _is_inside_vault(np):
        return None
    rel_canon = "/" + _to_vault_rel(file_path).lower().lstrip("/")
    if any(seg in rel_canon for seg in ("/919.logs/", "/911.test/", "/932.tasks/", "/scratch/", ".tmp", ".bak")):
        return None

    p = Path(file_path)
    if not p.is_file():
        return None
    try:
        old_bytes = p.stat().st_size
        old_text = p.read_text(encoding="utf-8", errors="replace")
        old_lines = old_text.count("\n") + 1
    except OSError:
        return None

    if old_bytes < 200 or old_lines < 10:
        return None
    new_bytes = len(prospective.encode("utf-8"))
    new_lines = prospective.count("\n") + 1
    loss_b = max(0.0, (old_bytes - new_bytes) / old_bytes)
    loss_l = max(0.0, (old_lines - new_lines) / old_lines)
    if loss_b >= 0.65 or loss_l >= 0.65:
        return (
            "GUARDIAN_SHRINK_BLOCK",
            f"[BLUNDER-GUARD:GUARDIAN] 요약/대량 삭제 의심 차단 ({Path(np).name}): "
            f"bytes {old_bytes}->{new_bytes} (-{loss_b*100:.1f}%), lines {old_lines}->{new_lines} (-{loss_l*100:.1f}%). "
            "'정리 != 요약' 원칙 — 전체 덮어쓰기 대신 소단위 edit_file을 사용하세요.",
        )
    return None


def rail_mouse_hijack_in_code(file_path: str, content: str) -> tuple[str, str] | None:
    """Rail 4a: Block raw OS real-mouse/foreground-hijack primitives across .py/.ps1/.ahk/.js/.mjs."""
    np = _norm_path(file_path)
    suf = Path(np).suffix.lower()
    if suf not in _MOUSE_CHECK_EXTS or not content:
        return None
    stem = Path(np).stem.lower()
    if (
        stem in _MOUSE_SANCTIONED_STEMS
        or stem.startswith("test_")
        or any(sub in stem for sub in _MOUSE_SANCTIONED_SUBSTRINGS)
    ):
        return None
    m = _FORBIDDEN_MOUSE_RE.search(content)
    if m is None and suf == ".ahk":
        m = _AHK_SENDINPUT_CMD_RE.search(content)
    if m:
        return (
            "REAL_MOUSE_HIJACK_BLOCK",
            f"[BLUNDER-GUARD:GHOST-CURSOR] 실물 OS 마우스/키보드/포커스 탈취 호출(`{m.group(0).strip()}`) 차단. "
            "독립 가상/Ghost 커서(`agent-desktop.py` UIA / `PostMessageW` Ghost)만 사용하세요.",
        )
    return None


_FID_ENFORCE_EXTS = frozenset({".py", ".mjs", ".rs", ".go", ".js"})
_FID_EXEMPT_SUBSTRINGS = (
    "file-tracker",
    "folder-resolver",
    "code-harness.variable",
    "virtual-fs",
    "path-healer",
    "rename.guardian",
    "rename.vault",
    "blunder-guard",
    "protocol-gate",
    "sentinel",
    "agents-map",
    "file-id-path-enforcer",
    "history-pattern-evolution",
    "raw-guard",
    "sync.cli",
    "stignore-gen",
    "folder.init",
    "structure-100-300",
    "ruskill-and-py-tools",
    "daily-mesh-audit",
    "anti-update-guard",
    "routine-timeline",
    "rss-dashboard",
    "folder-id",
)
_HARDCODED_VAULT_FOLDER_RE = re.compile(
    r"""(?P<q>['"])(?P<val>(?:(?:000\.Inbox|100\.Atlas|200\.Docket|300\.Field|400\.Archive|500\.Hub|000\.inbox|100\.vault|200\.plan|300\.areas|400\.resource|500\.hub|900\.maintenance)(?:/[A-Za-z0-9._-]+)*|(?:1[1-5]0\.[A-Za-z-]+|2[1-3]0\.[A-Za-z-]+|222\.Drafts|221\.workpaper|3[1-2]0\.[A-Za-z-]+|325\.vocal|4[1-8]0\.[A-Za-z-]+|91[0-9]\.[a-z-]+|912-\d{3}\.[a-z]+|92[0-8]\.[a-z-]+|93[0-9]\.[a-z-]+|94[0-9]\.[a-z-]+)(?:/[A-Za-z0-9._-]+)*))(?P=q)"""
)
_FID_CALL_FALLBACK_RE = re.compile(
    r"""(?:_?fid_(?:dir|rel|name)|_?dir_by_id|_?path_by_id|_?rel_dir_by_id|_?rel_by_id|_?folder_name_by_id|_?name_by_id|resolve_folder|resolveFolderById|resolveRelById|resolveNameById|dirById|relById|nameById|DirByID|RelByID|NameByID|folder_id::(?:dir_by_id|rel_by_id|name_by_id))\s*\("""
)
_FOLDER_MAP_CACHE: dict[str, Any] = {"mtime": -1.0, "path_to_id": {}, "basename_to_id": {}}


def _lookup_folder_fid_hint(raw_path: str) -> str:
    """Fast mtime-cached lookup from ,.json.folder-file-id-map.json for actionable deny hints."""
    map_path = VAULT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / ",.json.folder-file-id-map.json"
    try:
        st = map_path.stat()
        if st.st_mtime != _FOLDER_MAP_CACHE["mtime"]:
            raw = json.loads(map_path.read_text(encoding="utf-8"))
            p2i = raw.get("path_to_id") if isinstance(raw, dict) else {}
            if not isinstance(p2i, dict):
                p2i = {}
            b2i: dict[str, str] = {}
            for rel_p, fid in p2i.items():
                base = str(rel_p).rsplit("/", 1)[-1]
                b2i.setdefault(base, str(fid))
            _FOLDER_MAP_CACHE["mtime"] = st.st_mtime
            _FOLDER_MAP_CACHE["path_to_id"] = p2i
            _FOLDER_MAP_CACHE["basename_to_id"] = b2i
    except OSError:
        return ""
    norm = raw_path.strip().strip("/").replace("\\", "/")
    p2i = _FOLDER_MAP_CACHE["path_to_id"]
    b2i = _FOLDER_MAP_CACHE["basename_to_id"]
    if norm in p2i:
        return str(p2i[norm])
    # Try longest prefix matching a folder path (when raw_path includes a trailing filename)
    parts = norm.split("/")
    for cut in range(len(parts), 0, -1):
        cand = "/".join(parts[:cut])
        if cand in p2i:
            return str(p2i[cand])
        if parts[cut - 1] in b2i:
            return str(b2i[parts[cut - 1]])
    return ""


def rail_hardcoded_folder_path_in_code(file_path: str, content: str) -> tuple[str, str] | None:
    """Rail 4b (R-FID-PATH-01): Enforce permanent file_id folder resolution in vault code (immune to folder renames)."""
    if not file_path or not content:
        return None
    np = _norm_path(file_path)
    low = "/" + np.lower().lstrip("/")
    p = Path(np)
    if p.suffix.lower() not in _FID_ENFORCE_EXTS:
        return None
    if not any(seg in low for seg in ("/911.test/", "/912.vein/", "/915.code-harness/", "/.obsidian/plugins/")):
        return None
    if _is_shadow_staging_rel(_to_vault_rel(file_path)):
        return None
    stem = p.stem.lower()
    if stem.startswith("test_") or stem.startswith(",.test.") or any(ex in stem for ex in _FID_EXEMPT_SUBSTRINGS):
        return None
    # Skip non-gemini third-party upstream Obsidian plugins
    if "/.obsidian/plugins/" in low:
        try:
            mf = p.parent / "manifest.json"
            if mf.is_file():
                mf_text = mf.read_text(encoding="utf-8", errors="ignore")
                if '"gemini"' not in mf_text and "Obsidian LLM-Wiki OS Contributors" not in mf_text:
                    return None
        except OSError:
            pass

    in_triple = False
    for raw_line in content.splitlines():
        s = raw_line.strip()
        if not s:
            continue
        # Track simple Python docstring blocks
        triple_cnt = s.count('"""') + s.count("'''")
        if triple_cnt % 2 == 1:
            in_triple = not in_triple
            continue
        if in_triple or s.startswith(("#", "//", "*", "/*")):
            continue
        if any(
            ex in raw_line
            for ex in (
                "# file-id-bootstrap",
                "// file-id-bootstrap",
                "# R-FID-EXEMPT",
                "// R-FID-EXEMPT",
                ",.code-harness.file-tracker.py",
                ",.code-harness.folder-resolver.py",
                ",.json.folder-file-id-map.json",
                "help=",
                "description=",
            )
        ):
            continue
        for m in _HARDCODED_VAULT_FOLDER_RE.finditer(raw_line):
            val = m.group("val")
            # Allow fallback="..." inside dir_by_id/path_by_id/rel_dir_by_id/folder_name_by_id/resolve_folder/resolveFolderById
            prefix = raw_line[: m.start()]
            if _FID_CALL_FALLBACK_RE.search(prefix):
                continue
            # Allow pure log/print display strings when not joined as a filesystem path
            if re.search(r"\b(?:print|logger\.\w+|console\.\w+|Notice)\s*\(", prefix) and "/" not in prefix[max(0, len(prefix) - 24):]:
                continue
            fid = _lookup_folder_fid_hint(val)
            # Do not false-positive on retired/deleted historical folder names absent from the live 255-folder canonical map
            if not fid:
                continue
            hint = f'`dir_by_id("{fid}")` / `path_by_id("{fid}", ...)`' if fid else '`dir_by_id("<folder_file_id>")` (`tid` / `,.json.folder-file-id-map.json` 조회)'
            return (
                "HARDCODED_FOLDER_PATH_BLOCK",
                f"[BLUNDER-GUARD:R-FID-PATH-01] 하드코딩 볼트 폴더 경로 `{val}` 쓰기 차단({p.name})! "
                f"폴더 이름이 바뀌어도 깨지지 않도록 `file_id` 리졸버를 사용하세요 → {hint}. "
                "(단 1줄 로더는 `# file-id-bootstrap`, 불가피한 예외만 `# R-FID-EXEMPT:` 명시)",
            )
    return None


def _redact_mistake_log_cmd(cmd_line: str) -> str:
    """Redact --content payloads in mistake-logging commands to avoid false positives."""
    if re.search(r"(?:memory\.harness\.py|yaml\.mistake\.py)\s+(?:auto-capture|mistake)\b", cmd_line, re.IGNORECASE):
        return re.sub(r"--content\s+(?:\"(?:\\.|[^\"])*\"|'[^']*')", "--content <redacted>", cmd_line)
    return cmd_line


def rail_harness_self_protect(
    tool_name: str,
    file_path: str,
    content: str,
    cmd_line: str,
    is_overwrite: bool,
) -> tuple[str, str] | None:
    """Rail 9 (HARNESS_SELF_PROTECT): Block hook config disabling/stripping and shell bypass flags."""
    if tool_name in _MUTATE_TOOLS and file_path:
        np = _norm_path(file_path)
        np_low = "/" + np.lower().lstrip("/")
        if any(np_low.endswith(sfx) for sfx in _HOOK_CONFIG_SUFFIXES):
            for m_dis in _HOOK_DISABLE_RE.finditer(content):
                win = content[max(0, m_dis.start() - 200) : min(len(content), m_dis.end() + 200)]
                if _HOOK_NAME_RE.search(win):
                    return (
                        "HARNESS_SELF_PROTECT",
                        f"[BLUNDER-GUARD:HARNESS-SELF-PROTECT] 하네스 핵심 훅(`agy-blunder-guard` / `enforce-hydrogen-no-flash`) "
                        f"비활성화(`\"enabled\": false`) 시도 차단: {Path(np).name}.",
                    )
            if is_overwrite and any(np_low.endswith(sfx) for sfx in _HOOK_FULL_OVERWRITE_SUFFIXES):
                missing = [tok for tok in _HOOK_REQUIRED_TOKENS if tok not in content]
                if missing:
                    return (
                        "HARNESS_SELF_PROTECT",
                        f"[BLUNDER-GUARD:HARNESS-SELF-PROTECT] `{Path(np).name}` 전체 덮어쓰기 시 필수 하네스 항목 누락 차단: "
                        f"{', '.join(missing)}.",
                    )
        return None

    if tool_name in _SHELL_TOOLS and cmd_line:
        scan_line = _redact_mistake_log_cmd(cmd_line)
        for tag, rx, reason in _HARNESS_BYPASS_SHELL_PATTERNS:
            if rx.search(scan_line):
                return ("HARNESS_SELF_PROTECT", f"[BLUNDER-GUARD:HARNESS-SELF-PROTECT:{tag}] {reason}")
    return None


# ─── Rail 10: Dynamic hard_guards + Declarative T1 Code/Shell Anti-Patterns ──

_EXTERNAL_RULES_CACHE: dict[str, Any] = {"key": None, "data": None}


def _safe_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


def _merge_guard_list(
    primary: list[dict[str, Any]],
    fallback: tuple[dict[str, Any], ...],
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in primary:
        if not isinstance(item, dict) or item.get("enabled") is False:
            continue
        rid = str(item.get("id") or item.get("rule_id") or "")
        if rid:
            seen.add(rid)
        merged.append(item)
    for item in fallback:
        rid = str(item.get("id") or "")
        if rid and rid in seen:
            continue
        merged.append(dict(item))
    return merged


def _load_external_guard_rules(vault: Path | None = None) -> dict[str, Any]:
    """mtime-cached loader for mistake-essence-index.json & prevention-rules-registry.json."""
    root = vault or VAULT
    json_dir = root / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json"
    essence_path = json_dir / ",.json.mistake-essence-index.json"
    registry_path = json_dir / ",.json.prevention-rules-registry.json"
    cache_key = (
        str(essence_path),
        _safe_mtime(essence_path),
        str(registry_path),
        _safe_mtime(registry_path),
    )
    if _EXTERNAL_RULES_CACHE.get("key") == cache_key and _EXTERNAL_RULES_CACHE.get("data") is not None:
        return _EXTERNAL_RULES_CACHE["data"]

    essence_hard: list[dict[str, Any]] = []
    cards: list[dict[str, Any]] = []
    inverted: dict[str, list[int]] = {}
    if essence_path.is_file():
        try:
            raw_ess = json.loads(essence_path.read_text(encoding="utf-8"))
            if isinstance(raw_ess, dict):
                if isinstance(raw_ess.get("hard_guards"), list):
                    essence_hard = raw_ess["hard_guards"]
                if isinstance(raw_ess.get("cards"), list):
                    cards = raw_ess["cards"]
                if isinstance(raw_ess.get("inverted"), dict):
                    inverted = raw_ess["inverted"]
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    reg_code: list[dict[str, Any]] = []
    reg_shell: list[dict[str, Any]] = []
    if registry_path.is_file():
        try:
            raw_reg = json.loads(registry_path.read_text(encoding="utf-8"))
            if isinstance(raw_reg, dict):
                if isinstance(raw_reg.get("t1_code_guards"), list):
                    reg_code = raw_reg["t1_code_guards"]
                if isinstance(raw_reg.get("t1_shell_guards"), list):
                    reg_shell = raw_reg["t1_shell_guards"]
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    data = {
        "hard_guards": _merge_guard_list(essence_hard, _BUILTIN_HARD_GUARDS),
        "t1_code_guards": _merge_guard_list(list(_BUILTIN_T1_CODE_GUARDS), tuple(reg_code)),
        "t1_shell_guards": _merge_guard_list(list(_BUILTIN_T1_SHELL_GUARDS), tuple(reg_shell)),
        "cards": cards,
        "inverted": inverted,
    }
    _EXTERNAL_RULES_CACHE["key"] = cache_key
    _EXTERNAL_RULES_CACHE["data"] = data
    return data


def _is_suspect_matter_hash_filename(norm_path: str) -> bool:
    m = re.search(r"/942-204\.matter/,\.wiki\.matter\.([^/]+)\.md$", norm_path, re.IGNORECASE)
    if not m:
        return False
    slug = m.group(1)
    if slug.startswith(("-", "_")):
        return True
    if "-" not in slug and 9 <= len(slug) <= 13:
        has_digit = any(ch.isdigit() for ch in slug)
        has_alpha = any(ch.isalpha() for ch in slug)
        if has_digit and has_alpha and slug.lower() not in {"playstation5", "thunderbolt4"}:
            return True
    return False


def _check_graph_selector_ok(vault_root: Path) -> bool:
    selector_path = vault_root / ".obsidian" / "graph-tag-selector.json"
    if not selector_path.is_file():
        return False
    try:
        cfg = json.loads(selector_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return False
    if not isinstance(cfg, dict) or not cfg.get("selectiveEnabled"):
        return False
    facets = cfg.get("facets") or {}
    try:
        max_links = int(cfg.get("maxLinks", 65))
    except (ValueError, TypeError):
        max_links = 65
    if cfg.get("mode", "smart") == "smart" and facets.get("method") is True and (max_links == 0 or max_links > 200):
        return False
    return True


def _check_graph_json_search(content: str, vault_root: Path) -> bool:
    """Return True if .obsidian/graph.json content violates showOrphans/search/linkDistance/showTags invariants."""
    if not content:
        return False
    data: Any = None
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        data = None

    if isinstance(data, dict):
        if data.get("showOrphans") is False:
            return True
        if "linkDistance" in data:
            try:
                if float(data["linkDistance"]) > 250.0:
                    return True
            except (ValueError, TypeError):
                pass
        search_val = str(data.get("search", "")).strip()
        if search_val and ("-path:llmwikiraw/." not in search_val or "file:.note.md" not in search_val):
            return True
        if "file:.note.md" in search_val and data.get("showTags") is True:
            if not _check_graph_selector_ok(vault_root):
                return True
        return False

    if re.search(r'"showOrphans"\s*:\s*false\b', content):
        return True
    m_dist = re.search(r'"linkDistance"\s*:\s*([0-9.]+)', content)
    if m_dist:
        try:
            if float(m_dist.group(1)) > 250.0:
                return True
        except ValueError:
            pass
    m_search = re.search(r'"search"\s*:\s*"([^"]*)"', content)
    if m_search:
        search_val = m_search.group(1).strip()
        if search_val and ("-path:llmwikiraw/." not in search_val or "file:.note.md" not in search_val):
            return True
    return False


def _is_code_antipattern_exempt(np_slash_low: str) -> bool:
    base = np_slash_low.rsplit("/", 1)[-1]
    if base in _CODE_EXEMPT_BASENAMES:
        return True
    if "/911.test/" in np_slash_low and base.startswith("test_") and base.endswith(".py"):
        return True
    if "/921.skill/" in np_slash_low and base.endswith(".md"):
        return True
    if "/912-008.json/" in np_slash_low and base.endswith(".json"):
        return True
    return False


def _eval_hard_guards(
    np_slash: str,
    content: str,
    hard_guards: list[dict[str, Any]],
    vault_root: Path,
) -> tuple[str, str] | None:
    for guard in hard_guards:
        pat = str(guard.get("path_regex") or "")
        if not pat:
            continue
        try:
            if not re.search(pat, np_slash, re.IGNORECASE):
                continue
        except re.error:
            continue
        gid = str(guard.get("id") or "HARD_GUARD")
        scold = str(guard.get("scold") or guard.get("message") or f"[BLUNDER-GUARD:{gid}] Blocked by hard guard.")
        custom = str(guard.get("custom_check") or "")
        if custom == "matter_ytid":
            if _is_suspect_matter_hash_filename(np_slash):
                return (f"HARD_GUARD_{gid}", scold)
            continue
        if custom == "graph_json_search":
            if _check_graph_json_search(content, vault_root):
                return (f"HARD_GUARD_{gid}", scold)
            continue
        if guard.get("block_any_write"):
            return (f"HARD_GUARD_{gid}", scold)
        forb = str(guard.get("forbidden_content_regex") or "")
        if forb and content:
            try:
                if re.search(forb, content):
                    return (f"HARD_GUARD_{gid}", scold)
            except re.error:
                continue
    return None


def _safe_re_search(pat: str, text: str, flags: int = 0) -> bool:
    if not pat or not text:
        return False
    try:
        return bool(re.search(pat, text, flags))
    except re.error:
        return False


def _match_single_t1_code_rule(
    rule: dict[str, Any],
    np_slash: str,
    content: str,
) -> tuple[str, str] | None:
    pat_path = str(rule.get("path_regex") or "")
    if pat_path and not _safe_re_search(pat_path, np_slash, re.IGNORECASE):
        return None
    excl = str(rule.get("exclude_path_regex") or "")
    if excl and _safe_re_search(excl, np_slash, re.IGNORECASE):
        return None
    rid = str(rule.get("id") or rule.get("rule_id") or "T1_CODE")
    msg = str(rule.get("message") or rule.get("reason") or rule.get("scold") or f"[BLUNDER-GUARD:{rid}] 금지된 코드 패턴 차단.")
    if rule.get("block_any_write"):
        return ("CODE_ANTIPATTERN_BLOCK", msg)
    pat_content = str(rule.get("content_regex") or rule.get("forbidden_content_regex") or rule.get("pattern") or "")
    if _safe_re_search(pat_content, content, re.IGNORECASE | re.MULTILINE):
        return ("CODE_ANTIPATTERN_BLOCK", msg)
    return None


def _eval_t1_code_guards(
    np_slash: str,
    np_slash_low: str,
    content: str,
    t1_code_guards: list[dict[str, Any]],
) -> tuple[str, str] | None:
    if _is_code_antipattern_exempt(np_slash_low):
        return None
    if np_slash_low.endswith(".py") and content:
        m_dpi = re.search(r"\bSetProcessDPIAware\s*\(", content)
        m_desk = re.search(r"\bSetThreadDesktop\s*\(", content)
        if m_dpi and m_desk and m_dpi.start() < m_desk.start():
            return (
                "CODE_ANTIPATTERN_BLOCK",
                "[BLUNDER-GUARD:R-CLEAN-SHELL-SAFE-01] `SetProcessDPIAware()`가 `SetThreadDesktop()`보다 먼저 호출되었습니다! "
                "반드시 `SetThreadDesktop()`을 먼저 호출한 뒤 DPI API를 호출하세요.",
            )
    for rule in t1_code_guards:
        hit = _match_single_t1_code_rule(rule, np_slash, content)
        if hit is not None:
            return hit
    return None


def rail_dynamic_code_and_hard_guards(file_path: str, content: str) -> tuple[str, str] | None:
    """Rail 10a: Evaluate mtime-cached hard_guards and declarative T1 code anti-patterns."""
    if not file_path:
        return None
    np = _norm_path(file_path)
    np_slash = "/" + np.lstrip("/")
    np_slash_low = np_slash.lower()
    rules = _load_external_guard_rules(VAULT)
    hit = _eval_hard_guards(np_slash, content, rules["hard_guards"], VAULT)
    if hit is not None:
        return hit
    return _eval_t1_code_guards(np_slash, np_slash_low, content, rules["t1_code_guards"])


def rail_dynamic_shell_guards(cmd_line: str) -> tuple[str, str] | None:
    """Rail 10b: Evaluate declarative T1 shell guards (git push inline secret leak, registry rules)."""
    if not cmd_line:
        return None
    scan_line = _redact_mistake_log_cmd(cmd_line)
    rules = _load_external_guard_rules(VAULT)
    for rule in rules["t1_shell_guards"]:
        pat = str(rule.get("command_regex") or rule.get("forbidden_command_regex") or rule.get("pattern") or "")
        if not pat:
            continue
        try:
            if re.search(pat, scan_line):
                rid = str(rule.get("id") or rule.get("rule_id") or "T1_SHELL")
                msg = str(rule.get("message") or rule.get("reason") or rule.get("scold") or f"[BLUNDER-GUARD:{rid}] 금지된 셸 패턴 차단.")
                return (f"SHELL_{rid.upper().replace('-', '_')}", msg)
        except re.error:
            continue
    return None


def _is_broad_or_unscoped_ps_recurse(seg: str) -> bool:
    """Detect Get-ChildItem/gci/ls/dir -Recurse on C:\\, Users, USERPROFILE, AppData, or unscoped vault root."""
    m_cmd = re.search(r"\b(?:Get-ChildItem|gci|ls|dir)\b", seg, re.IGNORECASE)
    if m_cmd is None or not re.search(r"(?:^|\s)-(?:Recurse|r)\b", seg, re.IGNORECASE):
        return False
    tail = seg[m_cmd.end():]
    if re.search(
        r"(?:\$env:(?:LOCALAPPDATA|APPDATA|USERPROFILE|HOMEPATH)\b"
        r"|%(?:LOCALAPPDATA|APPDATA|USERPROFILE)%"
        r"|(?:^|[\s\"'/\\])AppData(?:[/\\]|[\"'\s]|$)"
        r"|(?:^|[\s\"'])[a-zA-Z]:[/\\]*(?:[\"'\s]|$))",
        tail,
        re.IGNORECASE,
    ):
        return True
    vault_pat = re.escape(str(VAULT.resolve())).replace(r"\\", r"[/\\]+").replace("/", r"[/\\]+")
    if re.search(r"[a-zA-Z]:[/\\]+Users\b", tail) and not re.search(
        rf"{vault_pat}[/\\]+[^/\\\s\"']+",
        tail,
        re.IGNORECASE,
    ):
        return True
    cleaned = re.sub(r"\b\d*>>?\s*[^\s]+", " ", tail)
    cleaned = re.sub(
        r"-(?:Filter|Include|Exclude|Depth|ErrorAction|ea|WarningAction|wa|OutVariable|ov)\s+"
        r"(?:\"[^\"]*\"|'[^']*'|[^\s]+)",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"-(?:Path|LiteralPath)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?:^|\s)-[A-Za-z]+\b", " ", cleaned)
    tokens = [t.strip("\"'") for t in re.findall(r"\"[^\"]+\"|'[^']+'|[^\s\"']+", cleaned) if t.strip("\"'")]
    if not tokens:
        return True
    for tok in tokens:
        if tok in (".", "./", ".\\", "~", "~/", "~\\", "*", "*.*", "/", "\\") or re.match(r"^\.[\\/]\*", tok):
            return True
    return False


def _check_adhoc_scan_or_raw_grep(cmd_line: str) -> tuple[str, str] | None:
    """Rail 8b: Hard-block slow ad-hoc recursive walks and raw grep / Select-String -Recurse."""
    if _RAW_GREP_RE.search(cmd_line):
        return (
            "SHELL_ADHOC_SCAN_AND_RAW_GREP_BLOCK",
            "[BLUNDER-GUARD:R-CARBON-TOOL-FIRST] 볼트 전역 raw `grep -rn` / 무범위 `Select-String -Recurse` 호출이 물리 차단되었습니다! "
            "반드시 로컬 AI + AST + LanceDB 스마트 검색인 `tgrep` / `hsearch` / `twiki` (`,.py.cli.token-tools.py`)를 1순위로 사용하세요.",
        )
    has_piped_sls = bool(re.search(r"\|\s*(?:Select-String|sls)\b", cmd_line, re.IGNORECASE))
    segments = [s for s in re.split(r"[|;\n]+", cmd_line) if s.strip()]
    broad_ps_recurse = any(_is_broad_or_unscoped_ps_recurse(seg) for seg in segments)
    if broad_ps_recurse and has_piped_sls:
        return (
            "SHELL_ADHOC_SCAN_AND_RAW_GREP_BLOCK",
            "[BLUNDER-GUARD:R-CARBON-TOOL-FIRST] 무범위 `Get-ChildItem -Recurse | Select-String` 전체 스캔이 물리 차단되었습니다! "
            "`tgrep` / `hsearch` / `twiki` (`,.py.cli.token-tools.py`)를 사용하세요.",
        )
    if broad_ps_recurse or _DOTNET_ALLDIRS_RE.search(cmd_line) or _CMD_DIR_S_BROAD_RE.search(cmd_line):
        return (
            "SHELL_ADHOC_SCAN_AND_RAW_GREP_BLOCK",
            "[BLUNDER-GUARD:R-CARBON-TOOL-FIRST] 느린 즉석 전체 재귀 스캔(`Get-ChildItem -Recurse` / `IO.Directory` `AllDirectories`)이 물리 차단되었습니다! "
            "C드라이브·AppData 용량 점검/정리는 `,.py.system.c-drive-cleanup.py` / `[[,.taskill.system.c-drive-storage-audit]]` / "
            "`bleachbit_console.exe`를 사용하고, 볼트 탐색은 `tgrep` / `hsearch` / `twiki`를 사용하세요.",
        )
    return None


def rail_shell_command(cmd_line: str) -> tuple[str, str] | None:
    """Rail 4b + Rail 8b: Deterministic shell command safety & tool-first firewall."""
    if not cmd_line:
        return None
    scan_line = _redact_mistake_log_cmd(cmd_line)
    for tag, rx, reason in _FORBIDDEN_SHELL_PATTERNS:
        if rx.search(scan_line):
            return (f"SHELL_{tag.upper()}", f"[BLUNDER-GUARD:{tag}] {reason}")
    # Block shell writes to retired zombie folders
    if (
        re.search(rf"(?:{_ZOMBIE_950}|{_ZOMBIE_933}|{_ZOMBIE_918})", scan_line, re.IGNORECASE)
        and re.search(r"\b(?:mkdir|New-Item|md\s|ni\s|touch|git\s+add)\b", scan_line, re.IGNORECASE)
    ):
        return (
            "SHELL_ZOMBIE_FOLDER",
            f"[BLUNDER-GUARD:R-DEL-SWEEP-01] 퇴역 폴더(`{_ZOMBIE_950}`/`{_ZOMBIE_933}`/`{_ZOMBIE_918}`) 생성 명령 차단.",
        )
    return _check_adhoc_scan_or_raw_grep(scan_line)


def rail_monolith_blind_read(tool_name: str, file_path: str, args: dict[str, Any]) -> tuple[str, str] | None:
    """Rail 8c: Block un-sliced full read_file on existing >64KB vault code files."""
    if tool_name not in ("read_file", "read", "view_file") or not file_path:
        return None
    np = _norm_path(file_path)
    low = "/" + np.lower().lstrip("/")
    if any(seg in low for seg in _SKILL_DISCOVERY_PATH_SEGS):
        return None
    if Path(np).suffix.lower() not in _MONOLITH_CODE_EXTS:
        return None
    p = Path(file_path) if Path(file_path).is_absolute() else (VAULT / file_path)
    if not (_is_inside_vault(np) or _is_inside_vault(_norm_path(str(p)))):
        return None
    if not p.is_file():
        return None
    try:
        fsize = p.stat().st_size
    except OSError:
        return None
    if fsize <= MONOLITH_READ_MAX_BYTES:
        return None
    has_start = (
        args.get("StartLine") is not None
        or args.get("start_line") is not None
        or args.get("offset") is not None
    )
    has_end = (
        args.get("EndLine") is not None
        or args.get("end_line") is not None
        or args.get("limit") is not None
    )
    if not has_start and not has_end:
        return (
            "MONOLITH_BLIND_READ_BLOCK",
            f"[BLUNDER-GUARD:MONOLITH-READ] 대용량 볼트 코드 파일(`{p.name}`, {fsize:,} bytes > 64KB)을 줄 범위 없이 통째로 `read_file` 시도 차단! "
            f"`tskeleton \"{np}\"` / `tslice \"{np}\" <심볼|시작줄:끝줄>`을 먼저 호출하거나 명시적 `StartLine`/`EndLine`을 지정하세요.",
        )
    return None


_SKILLS_POPULATED_CACHE: tuple[Path, bool] | None = None


def _has_populated_skills(vault_root: Path) -> bool:
    """Return True if 921.skill/ contains at least one real skill .md (avoids fresh-vault deadlock)."""
    global _SKILLS_POPULATED_CACHE
    resolved = vault_root.resolve()
    if _SKILLS_POPULATED_CACHE is not None and _SKILLS_POPULATED_CACHE[0] == resolved:
        return _SKILLS_POPULATED_CACHE[1]
    skill_root = resolved / "900.maintenance" / "920.prompt" / "921.skill"
    found = False
    if skill_root.is_dir():
        for fp in skill_root.rglob("*.md"):
            name = fp.name.lower()
            if not name.startswith((",.map.", ",.base.")):
                found = True
                break
    _SKILLS_POPULATED_CACHE = (resolved, found)
    return found


def rail_carbon_tool_first(
    tool_name: str,
    file_path: str,
    *,
    conv_tool_searches: list[float],
    last_global_discovery_ts: float,
    now_ts: float | None = None,
    has_explicit_conv: bool = True,
) -> tuple[str, str] | None:
    """Rail 8a (R-CARBON-TOOL-FIRST-01): Require skill/vein discovery before writing new scripts or spawning subagents."""
    if not has_explicit_conv:
        return None
    if not _has_populated_skills(VAULT):
        return None
    now = time.time() if now_ts is None else now_ts
    requires_discovery = False
    if tool_name in _SUBAGENT_TOOLS:
        requires_discovery = True
    elif tool_name in _WRITE_TOOLS and file_path:
        if _is_shadow_staging_rel(_to_vault_rel(file_path)):
            return None
        np = _norm_path(file_path)
        if Path(np).suffix.lower() in _CARBON_SCRIPT_EXTS:
            p = Path(file_path) if Path(file_path).is_absolute() else (VAULT / file_path)
            if not p.is_file():
                requires_discovery = True
    if not requires_discovery:
        return None

    has_conv_discovery = any((now - float(ts)) <= CARBON_DISCOVERY_TTL_SEC for ts in conv_tool_searches)
    has_global_discovery = (
        last_global_discovery_ts > 0.0
        and (now - float(last_global_discovery_ts)) <= GLOBAL_DISCOVERY_TTL_SEC
    )
    if has_conv_discovery or has_global_discovery:
        return None
    return ("CARBON_SKILL_SEARCH_REQUIRED", CARBON_TOOL_FIRST_DENY_MSG)


# ─── Stateful Rails: Doom-Loop Detector, Read-Before-Edit & Tool-First ───────

def _load_loop_state(state_path: Path | None) -> dict[str, Any]:
    if state_path is None or not state_path.is_file():
        return {"conversations": {}, "last_global_discovery_ts": 0.0}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("conversations"), dict):
            return data
    except Exception:
        pass
    return {"conversations": {}, "last_global_discovery_ts": 0.0}


def _prune_conv_state(conv: dict[str, Any], now_ts: float, ttl_sec: float = 900.0) -> dict[str, Any]:
    calls = [c for c in conv.get("calls", []) if now_ts - float(c.get("ts", 0)) <= ttl_sec][-16:]
    reads = {k: v for k, v in (conv.get("reads") or {}).items() if now_ts - float(v) <= 3600.0}
    tool_searches = [
        float(ts)
        for ts in (conv.get("tool_searches") or [])
        if now_ts - float(ts) <= CARBON_DISCOVERY_TTL_SEC
    ][-16:]
    return {"calls": calls, "reads": reads, "tool_searches": tool_searches, "updated": now_ts}


def _call_fingerprint(tool_name: str, args: dict[str, Any]) -> str:
    canonical = json.dumps({"t": tool_name, "a": args}, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def _extract_read_targets_from_cmd(cmd_line: str) -> list[str]:
    """Detect tslice/tskeleton/read commands so token-saving CLI reads count as Read-Before-Edit."""
    found: list[str] = []
    m = re.search(
        r"(?:token-tools\.py\s+(?:slice|skeleton)|\b(?:tslice|tskeleton))\s+([^\s\"']+|\"[^\"]+\"|'[^']+')",
        cmd_line,
    )
    if m:
        raw = m.group(1).strip("\"'")
        found.append(_norm_path(raw).lower())
    return found


def check_and_update_session_rails(
    state_path: Path | None,
    *,
    conversation_id: str,
    tool_name: str,
    args: dict[str, Any],
    file_path: str,
    is_full_overwrite: bool,
    has_explicit_conv: bool = True,
) -> tuple[str, str] | None:
    """Rail 5 (Doom-Loop) + Rail 6 (Read-Before-Edit) + Rail 8a (Carbon Tool-First Discovery Lease)."""
    if state_path is None:
        return None
    conv_key = conversation_id or "default"
    now_ts = time.time()
    store = _load_loop_state(state_path)
    last_global_ts = float(store.get("last_global_discovery_ts") or 0.0)
    # Prune stale conversations (>2h) to keep state tiny (<10KB)
    convs = {
        k: v
        for k, v in store.get("conversations", {}).items()
        if now_ts - float(v.get("updated", 0)) <= 7200.0
    }
    conv = _prune_conv_state(convs.get(conv_key, {}), now_ts)

    def _persist() -> None:
        convs[conv_key] = conv
        _atomic_write_json(
            state_path,
            {"conversations": convs, "last_global_discovery_ts": last_global_ts},
        )

    # Track Read-Before-Edit & Skill-Read Discovery state
    if tool_name in _READ_TOOLS:
        if file_path:
            np = _norm_path(file_path).lower()
            np_slash = "/" + np.lstrip("/")
            conv["reads"][np] = now_ts
            conv["reads"][Path(np).name] = now_ts
            if any(seg in np_slash for seg in _SKILL_DISCOVERY_PATH_SEGS):
                conv["tool_searches"] = [*conv.get("tool_searches", []), now_ts][-16:]
                if any(seg in np_slash for seg in _GLOBAL_SKILL_PATH_SEGS):
                    last_global_ts = now_ts
        _persist()
        return None

    if tool_name in _SHELL_TOOLS:
        cmd = _extract_cmd_line(args)
        for rt in _extract_read_targets_from_cmd(cmd):
            conv["reads"][rt] = now_ts
            conv["reads"][Path(rt).name] = now_ts
        if _TOOL_DISCOVERY_CMD_RE.search(cmd):
            conv["tool_searches"] = [*conv.get("tool_searches", []), now_ts][-16:]
        if _GLOBAL_DISCOVERY_CMD_RE.search(cmd):
            last_global_ts = now_ts

    # Rail 6: Read-Before-Edit check on high-risk existing SSOT full overwrite
    if is_full_overwrite and file_path:
        np_low = _norm_path(file_path).lower()
        p = Path(file_path)
        is_ssot = any(pat in ("/" + np_low.lstrip("/")) for pat in _HIGH_RISK_SSOT_PATTERNS)
        if is_ssot and p.is_file():
            reads = conv.get("reads") or {}
            base = Path(np_low).name
            if np_low not in reads and base not in reads:
                _persist()
                return (
                    "READ_BEFORE_EDIT_BLOCK",
                    f"[BLUNDER-GUARD:READ-BEFORE-EDIT] 핵심 SSOT 파일(`{Path(np_low).name}`)을 읽기 없이 전체 덮어쓰기 시도 차단. "
                    "반드시 `read_file` 또는 `tslice`로 먼저 확인한 뒤 `edit_file`을 사용하세요.",
                )

    # Rail 8a: Carbon Skill & Vein Tool-First check before creating new scripts or invoking subagents
    r8a_hit = rail_carbon_tool_first(
        tool_name,
        file_path,
        conv_tool_searches=list(conv.get("tool_searches") or []),
        last_global_discovery_ts=last_global_ts,
        now_ts=now_ts,
        has_explicit_conv=has_explicit_conv,
    )
    if r8a_hit is not None:
        _persist()
        return r8a_hit

    # Rail 5: OpenHands-style Doom-Loop / ping-pong detector (skip benign status polling)
    skip_loop = tool_name in ("manage_task", "manage_subagents", "list_resources")
    if tool_name in _SHELL_TOOLS:
        cmd_low = _extract_cmd_line(args).lower()
        if "herdr.harness.py status" in cmd_low or "get-process" in cmd_low:
            skip_loop = True

    if not skip_loop:
        fp = _call_fingerprint(tool_name, args)
        calls = list(conv.get("calls") or [])
        same_count = sum(1 for c in calls[-8:] if c.get("fp") == fp)
        # Detect A-B-A-B ping-pong pattern
        ping_pong = (
            len(calls) >= 4
            and calls[-1].get("fp") != fp
            and calls[-2].get("fp") == fp
            and calls[-3].get("fp") == calls[-1].get("fp")
            and calls[-4].get("fp") == fp
        )
        calls.append({"ts": now_ts, "t": tool_name, "fp": fp})
        conv["calls"] = calls[-16:]
        _persist()

        if same_count >= 3 or ping_pong:
            return (
                "DOOM_LOOP_BREAK",
                f"[BLUNDER-GUARD:DOOM-LOOP] 동일/교차 도구 호출 반복 감지 (`{tool_name}`, count={same_count + 1}, ping_pong={ping_pong}). "
                "무한 재시도를 중단하고 실패 로그·원인을 직접 읽은 뒤 전략을 변경하세요.",
            )
    else:
        _persist()

    return None


# ─── Rail 7 & Rail 11: Post-Edit Verifier, JS Syntax Check & Active Reflexion ──

def _tokenize_path_for_essence(file_path: str) -> set[str]:
    np = _norm_path(file_path)
    low = np.lower()
    v_low = str(VAULT).replace("\\", "/").lower().rstrip("/")
    rel = low[len(v_low) + 1 :] if low.startswith(v_low + "/") else low
    tokens: set[str] = set()
    for part in re.findall(r"[a-z0-9가-힣][a-z0-9가-힣._-]{2,}", rel):
        if part not in _ESSENCE_STOP_TOKENS and len(part) >= 3:
            tokens.add(part)
        for sub in re.split(r"[._-]+", part):
            if len(sub) >= 3 and sub not in _ESSENCE_STOP_TOKENS and not sub.isdigit():
                tokens.add(sub)
    return tokens


def _score_essence_tokens(
    tokens: set[str],
    inverted: dict[str, list[int]],
    n_docs: int,
) -> dict[int, float]:
    scores: dict[int, float] = {}
    for tok in tokens:
        postings = inverted.get(tok)
        if not postings:
            continue
        idf = math.log(1.0 + (n_docs - len(postings) + 0.5) / (len(postings) + 0.5))
        for doc_idx in postings:
            scores[doc_idx] = scores.get(doc_idx, 0.0) + max(0.5, idf)
    return scores


def _match_essence_cards(file_path: str, max_cards: int = 2) -> list[str]:
    """Pull top relevant historical mistake essence cards from mtime-cached mistake-essence-index.json."""
    rules = _load_external_guard_rules(VAULT)
    cards: list[dict[str, Any]] = rules.get("cards") or []
    inverted: dict[str, list[int]] = rules.get("inverted") or {}
    if not cards or not inverted or not file_path:
        return []
    tokens = _tokenize_path_for_essence(file_path)
    if not tokens:
        return []
    scores = _score_essence_tokens(tokens, inverted, max(1, len(cards)))
    ranked: list[tuple[float, dict[str, Any]]] = []
    for doc_idx, score in scores.items():
        if score < 2.8 or not (0 <= doc_idx < len(cards)):
            continue
        card = cards[doc_idx]
        ess = str(card.get("essence") or "").strip()
        if ess and not (ess.startswith(",.memory.mistake.") and "—" not in ess):
            ranked.append((score, card))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [
        f"[ESSENCE:{card.get('id') or 'essence'}] {str(card.get('essence') or '').strip()[:180]}"
        for _score, card in ranked[:max_cards]
    ]


def lookup_domain_reflexion(file_path: str, ledger_path: Path = PUNISHMENT_LEDGER) -> list[str]:
    """Return up to 2 concise post-edit reflexion hints (domain rules + essence index + punishment ledger)."""
    np_low = "/" + _norm_path(file_path).lower().lstrip("/")
    domain_hits: list[str] = [msg for pat, msg in _DOMAIN_REFLEXION_HINTS if pat in np_low]
    essence_hits: list[str] = _match_essence_cards(file_path, max_cards=2)

    ledger_hit: str | None = None
    if ledger_path.is_file():
        stem_tokens = [t for t in re.split(r"[^a-z0-9]+", Path(np_low).stem) if len(t) >= 4]
        if stem_tokens:
            try:
                raw = json.loads(ledger_path.read_text(encoding="utf-8"))
                events = raw if isinstance(raw, list) else raw.get("events", raw.get("entries", []))
                matched: list[str] = []
                for ev in reversed(events[-80:]):
                    subj = str(ev.get("subject") or "").lower()
                    if any(tok in subj for tok in stem_tokens):
                        if subj not in matched:
                            matched.append(subj)
                        if len(matched) >= 2:
                            break
                if matched:
                    ledger_hit = f"유사 과거 블런더 주의: {', '.join(matched)}"
            except (OSError, json.JSONDecodeError, ValueError, TypeError):
                pass

    combined: list[str] = []
    if domain_hits:
        combined.append(domain_hits[0][:260])
    if essence_hits and len(combined) < 2:
        combined.append(essence_hits[0][:260])
    if ledger_hit and len(combined) < 2:
        combined.append(ledger_hit[:260])
    for extra in essence_hits[1:] + domain_hits[1:]:
        if len(combined) >= 2:
            break
        if extra[:260] not in combined:
            combined.append(extra[:260])
    return combined[:2]


_OBS_GOV_WRAP_RE = re.compile(
    r"(?:createGovernorTarget\s*\(|adapter\s*\.\s*onChange\s*=|vault\s*\.\s*onChange\s*=)",
    re.IGNORECASE,
)
_OBS_GOV_QUEUE_RE = re.compile(r"(?:\bqueue\s*\.\s*set\s*\(|scheduleGovernorDrain\b)")
_OBS_GOV_STRUCTURAL_PASS_RE = re.compile(
    r"(?:kind\s*!==\s*['\"]modify['\"]|file-created|folder-created|layoutReady\s*===\s*false)"
)
_OBS_GOV_CAPPED_CLEAR_RE = re.compile(
    r"while\s*\([^)]*(?:flushed|count|drained)\s*<\s*\d+[^)]*\)\s*\{[\s\S]{0,480}?\}\s*[\w$.]+\.queue\.clear\s*\(",
    re.MULTILINE,
)


def inspect_obsidian_governor_soft(file_path: str, text: str) -> list[str]:
    """Flexible, non-blocking soft guard for Obsidian vault/adapter onChange governor edits.

    Never denies optimization work; emits targeted advisory warnings only when a concrete
    split-brain risk pattern (queuing structural/startup events or capped unload queue.clear)
    appears in `.obsidian/plugins/**/*.js`.
    """
    np_low = "/" + _norm_path(file_path).lower().lstrip("/")
    if "/.obsidian/plugins/" not in np_low or not np_low.endswith((".js", ".mjs", ".cjs")):
        return []
    warnings: list[str] = []
    if _OBS_GOV_WRAP_RE.search(text) and _OBS_GOV_QUEUE_RE.search(text):
        if not _OBS_GOV_STRUCTURAL_PASS_RE.search(text):
            warnings.append(
                "[SOFT-GUARD | 최적화 안전 권고] vault/adapter.onChange 거버너에 구조 이벤트(file-created/folder-created) "
                "또는 부팅 미완료(layoutReady===false) 0ms 통과 가드가 보이지 않습니다. 구조 이벤트가 큐에 갇히면 "
                "adapter.files vs vault.fileMap Split-Brain(941.raw·TaskNotes 0건) 위험이 있습니다 (차단 아님)."
            )
    if _OBS_GOV_CAPPED_CLEAR_RE.search(text):
        warnings.append(
            "[SOFT-GUARD | 최적화 안전 권고] unload/detach 시 상한 캡(flushed < N) 후 queue.clear()는 대기 중인 "
            "실파일 이벤트를 영구 유실시켜 Split-Brain을 유발할 수 있습니다. 100% 무손실 플러시를 권장합니다 (차단 아님)."
        )
    return warnings


_LOCAL_PLUGIN_AUTHORS: frozenset[str] = frozenset(
    {"gemini", "vault-local", "vault", "local", "antigravity", "obsidian llm-wiki os contributors"}
)


def inspect_upstream_plugin_direct_edit_soft(file_path: str) -> list[str]:
    """Flexible, non-blocking soft guard (R-PLUGIN-FORK-01) when editing official upstream plugins.

    Never denies edits; gently reminds the agent when editing `main.js` or `styles.css` inside
    an official third-party plugin folder that Obsidian 'Update all' will overwrite direct edits.
    """
    p = Path(file_path)
    np_low = "/" + _norm_path(file_path).lower().lstrip("/")
    if "/.obsidian/plugins/" not in np_low:
        return []
    if p.name.lower() not in ("main.js", "styles.css"):
        return []
    plugin_dir = p.parent
    plugin_id = plugin_dir.name.lower()
    if plugin_id.startswith("vault-"):
        return []
    manifest_p = plugin_dir / "manifest.json"
    if not manifest_p.is_file():
        return []
    try:
        man = json.loads(manifest_p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return []
    author = str(man.get("author") or "").strip().lower()
    if not author or author in _LOCAL_PLUGIN_AUTHORS:
        return []
    return [
        f"[SOFT-GUARD | R-PLUGIN-FORK-01] 공식 업스트림 플러그인 `{plugin_dir.name}` (author={man.get('author')})의 "
        f"`{p.name}` 직접 수정 감지: Obsidian '전체 업데이트' 시 덮어쓰기 위험이 있습니다. "
        "대수술 포크(Tier B)는 독립 ID(`vault-*`, author=gemini)로 승격하고, 경미한 패치(Tier C)는 "
        "외부 CSS 스니펫(`.obsidian/snippets/`) 또는 `vault-upstream-patches` 센티널 등록을 권장합니다 (차단 아님)."
    ]


def _check_js_syntax_with_node(path: Path) -> str | None:
    """Run `node --check` (CREATE_NO_WINDOW, 2s timeout) for Obsidian plugins & 912-004.mjs."""
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    try:
        proc = subprocess.run(  # nosec B603
            [node_bin, "--check", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=2.0,
            creationflags=_CREATE_NO_WINDOW,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode == 0:
        return None
    err_raw = (proc.stderr or proc.stdout or "syntax error").strip()
    err_lines = [ln.strip() for ln in err_raw.splitlines() if ln.strip()]
    snippet = " | ".join(err_lines[:3])[:240]
    return f"JS SyntaxError (node --check): {snippet}"


def _compact_system_message(prefix: str, items: list[str], max_chars: int = 600) -> str:
    body = " | ".join(s.strip() for s in items if s and s.strip())
    if not body:
        return ""
    msg = body if (not prefix or body.startswith(prefix.strip())) else f"{prefix}{body}"
    msg = re.sub(r"\s+", " ", msg).strip()
    if len(msg) <= max_chars:
        return msg
    return msg[: max_chars - 3].rstrip() + "..."


def verify_written_file(file_path: str) -> dict[str, Any]:
    """Post-edit deterministic check: syntax (Python AST / JSON / Node JS-MJS) + MD H1/H2 + UTF-8 + soft guard + reflexion."""
    p = Path(file_path)
    issues: list[str] = []
    if not p.is_file():
        return {"ok": False, "path": file_path, "issues": ["file does not exist on disk"], "hints": [], "soft_warnings": []}
    try:
        raw = p.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"ok": False, "path": file_path, "issues": [f"UTF-8 decode failed: {exc}"], "hints": [], "soft_warnings": []}

    suf = p.suffix.lower()
    np_low = "/" + _norm_path(str(p)).lower().lstrip("/")
    if suf == ".py":
        try:
            ast.parse(text, filename=str(p))
        except SyntaxError as exc:
            issues.append(f"Python SyntaxError L{exc.lineno}: {exc.msg}")
    elif suf == ".json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            issues.append(f"JSONDecodeError L{exc.lineno}: {exc.msg}")
    elif suf == ".md":
        h_hit = rail_h1_h2_heading(str(p), text)
        if h_hit is not None:
            issues.append(h_hit[1])
    elif (
        ("/.obsidian/plugins/" in np_low and suf in (".js", ".mjs"))
        or ("/912-004.mjs/" in np_low and suf == ".mjs")
    ):
        js_err = _check_js_syntax_with_node(p)
        if js_err is not None:
            issues.append(js_err)

    soft_warnings = inspect_obsidian_governor_soft(str(p), text) + inspect_upstream_plugin_direct_edit_soft(str(p))
    hints = lookup_domain_reflexion(str(p))
    return {"ok": len(issues) == 0, "path": str(p), "issues": issues, "hints": hints, "soft_warnings": soft_warnings}


# ─── Rail 13: Protected-System, Contributor-Zone & Beginner Dual Guard (v3.2.0) ──

_PROFILE_GUARD_CACHE: dict[str, Any] = {"key": None, "data": None}

_DEFAULT_PROTECTED_ZONES: tuple[str, ...] = (
    "900.maintenance/910.codey/912.vein/",
    "900.maintenance/910.codey/913.shell/",
    "900.maintenance/910.codey/915.code-harness/",
    "900.maintenance/920.prompt/921.skill/921-800.ruskill/",
    ".agents/hooks.json",
)

_SECRET_WRITE_SCAN_EXTS: tuple[str, ...] = (
    ".md", ".py", ".json", ".yaml", ".yml", ".toml", ".js", ".mjs", ".cjs",
    ".ts", ".tsx", ".txt", ".sh", ".ps1", ".bat", ".ini", ".cfg", ".conf",
)

_SECRET_WRITE_EXEMPT_RE = re.compile(
    r"(?:^|/)(?:\.env(?:\.[^/]+)?|[^/]*variable\.api\.md|[^/]*\.local\.json|"
    r"git_secret_guard_pkg\.py|audit_public_release\.py|shadow_centralize\.py|"
    r",\.py\.agy\.hook\.blunder-guard\.py|test_[^/]+\.py|,\.test\.[^/]+\.py|"
    r"911\.test/shadow-staging/|939\.logs/chatbot/|919\.logs/chatbot/|\.obsidian/plugins/[^/]+/data\.json$)",
    re.IGNORECASE,
)

_RAIL13_DESTRUCTIVE_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "recursive_delete",
        re.compile(
            r"(?:"
            r"(?<!git\s)\brm\b[^\n;|&]*(?:-[a-zA-Z]*r[a-zA-Z]*\b|--recursive\b)"
            r"|\b(?:Remove-Item|ri|del|erase)\b[^\n;|&]*-(?:r|re|rec|recu|recur|recurs|recurse)\b"
            r"|\b(?:rd|rmdir|del)\b[^\n;|&]*/s\b"
            r")",
            re.IGNORECASE,
        ),
        "Recursive delete command blocked to protect live user systems / 재귀 삭제 명령 차단",
    ),
    (
        "scheduler_or_service_mutation",
        re.compile(
            r"(?:"
            r"\bschtasks(?:\.exe)?\b[^\n;|&]*/(?:delete|change|end)\b"
            r"|\bschtasks(?:\.exe)?\b[^\n;|&]*/create\b[^\n;|&]*/f\b"
            r"|\bschtasks(?:\.exe)?\b[^\n;|&]*/f\b[^\n;|&]*/create\b"
            r"|\b(?:Unregister-ScheduledTask|Disable-ScheduledTask|Set-ScheduledTask)\b"
            r"|\bcrontab\b[^\n;|&]*-r\b"
            r"|\bsystemctl\b[^\n;|&]*\b(?:disable|stop|mask)\b"
            r"|\blaunchctl\b[^\n;|&]*\b(?:unload|remove|bootout)\b"
            r")",
            re.IGNORECASE,
        ),
        "OS scheduler/service mutation blocked / 예약 작업·시스템 서비스 변경/삭제 차단",
    ),
    (
        "destructive_sync_or_move",
        re.compile(
            r"(?:"
            r"\brobocopy(?:\.exe)?\b[^\n;|&]*/(?:mir|move|mov|purge)\b"
            r"|\brsync\b[^\n;|&]*--delete\b"
            r"|\brclone\b[^\n;|&]*\b(?:sync|purge|delete|deletefile|move)\b"
            r"|\bdiskpart\b"
            r")",
            re.IGNORECASE,
        ),
        "Destructive mirror/sync/move command blocked (use Copy-First shadow staging) / 파괴적 미러링·이동 차단(복붙 스테이징 사용)",
    ),
)

_RAIL13_SHELL_MUTATION_RE = re.compile(
    r"(?:\b(?:Move-Item|mv|mi|Remove-Item|ri|rm|del|erase|rd|rmdir|Rename-Item|rni|ren|"
    r"Set-Content|sc|Out-File|Add-Content|ac|Copy-Item|cp|ci|chmod|icacls|sed\s+-i)\b|>>?)",
    re.IGNORECASE,
)

_RAIL13_PROFILE_DISABLE_RE = re.compile(
    r'(?:"beginner_safe_mode"\s*:\s*false|"protected_zones"\s*:\s*\[\s*\])',
    re.IGNORECASE,
)

_RAIL13_FALLBACK_SECRET_RE = re.compile(
    r"(?:"
    r"\b" + "sk" + r"-(?:proj|svcacct|admin|ant)-[A-Za-z0-9_-]{20,}\b"
    r"|\b" + "xai" + r"-[A-Za-z0-9_-]{20,}\b"
    r"|\b" + "AI" + r"zaSy[A-Za-z0-9_-]{28,}\b"
    r"|\b" + "gsk" + r"_[A-Za-z0-9]{24,}\b"
    r"|\b" + "hf" + r"_[A-Za-z0-9]{28,}\b"
    r"|\b(?:" + "gh" + r"p|" + "gh" + r"o|" + "github_" + r"pat)_[A-Za-z0-9_]{24,}\b"
    r"|\b[MN][A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b"
    r"|-----BEGIN [A-Z ]*PRIVATE " + "KEY-----"
    r")"
)


def _to_vault_rel(file_path: str) -> str:
    """Canonicalize file_path to POSIX vault-relative path (resolving '..' to prevent traversal)."""
    if not file_path:
        return ""
    import posixpath

    raw = file_path.replace("\\", "/").strip()
    try:
        v_res = VAULT.resolve()
        p = Path(raw)
        cand = p.resolve() if p.is_absolute() else (v_res / raw).resolve()
        if cand.is_relative_to(v_res):
            return cand.relative_to(v_res).as_posix()
    except OSError:
        pass
    norm = posixpath.normpath(raw).lstrip("/")
    if norm.startswith(".."):
        return norm
    return norm


def _is_shadow_staging_rel(rel_path: str) -> bool:
    low = rel_path.replace("\\", "/").strip("/").lower()
    return low == "900.maintenance/910.codey/911.test/shadow-staging" or low.startswith(
        "900.maintenance/910.codey/911.test/shadow-staging/"
    )


def _load_git_secret_guard_pkg():
    cached = sys.modules.get("pub_blunder_secret_guard_pkg")
    if cached is not None:
        return cached
    pkg_path = Path(__file__).resolve().parent / "git_secret_guard_pkg.py"
    if not pkg_path.is_file():
        return None
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location("pub_blunder_secret_guard_pkg", pkg_path)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        sys.modules["pub_blunder_secret_guard_pkg"] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _load_profile_guard_config() -> dict[str, Any]:
    prof_path = VAULT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json"
    mtime = prof_path.stat().st_mtime if prof_path.is_file() else -1.0
    cache_key = (str(prof_path), mtime)
    if _PROFILE_GUARD_CACHE.get("key") == cache_key and _PROFILE_GUARD_CACHE.get("data") is not None:
        return _PROFILE_GUARD_CACHE["data"]

    cfg: dict[str, Any] = {
        "beginner_safe_mode": False,
        "protected_zones": _DEFAULT_PROTECTED_ZONES,
        "active_zone": "",
        "contributor_zones": {},
    }
    if prof_path.is_file():
        try:
            raw = json.loads(prof_path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                safety = raw.get("safety") if isinstance(raw.get("safety"), dict) else {}
                zones = raw.get("zones") if isinstance(raw.get("zones"), dict) else {}
                cfg["beginner_safe_mode"] = bool(safety.get("beginner_safe_mode", False))
                pz = zones.get("protected_zones")
                if isinstance(pz, list):
                    cfg["protected_zones"] = tuple(str(x).replace("\\", "/").lstrip("/") for x in pz if str(x).strip())
                cfg["active_zone"] = str(zones.get("active_zone") or "").strip().lower()
                cz = zones.get("contributor_zones")
                if isinstance(cz, dict):
                    cfg["contributor_zones"] = cz
        except (OSError, json.JSONDecodeError):
            pass
    _PROFILE_GUARD_CACHE["key"] = cache_key
    _PROFILE_GUARD_CACHE["data"] = cfg
    return cfg


def _format_dual_guard_msg(tag: str, why: str, target_hint: str) -> str:
    return (
        f"[BLUNDER-GUARD:RAIL13:{tag}] {why} ({target_hint}).\n"
        "  • Plan A (Safe Production / 보수적 유지보수): Run read-only discovery "
        "(`scripts/shadow_centralize.py discover`) and hand off to the zone maintainer, "
        "or approve explicitly with `VAULT_ALLOW_PROTECTED_EDIT=1` (human operator only).\n"
        "  • Plan B (Isolated Sandbox / 안전한 복붙 실험): Copy-First stage into "
        "`900.maintenance/910.codey/911.test/shadow-staging/` via `scripts/shadow_centralize.py stage` "
        "or experiment inside `900.maintenance/910.codey/911.test/`."
    )


def _redact_secrets_for_log(text: str) -> str:
    if not text:
        return ""
    out = _RAIL13_FALLBACK_SECRET_RE.sub("<REDACTED_SECRET>", text)
    sg = _load_git_secret_guard_pkg()
    if sg is not None:
        for _det, pat, _grp in sg.SECRET_PATTERNS:
            out = pat.sub("<REDACTED_SECRET>", out)
    return out


def _shell_references_zone(scan_line: str, zone_prefix: str) -> bool:
    zp = zone_prefix.replace("\\", "/").strip("/").lower()
    if not zp:
        return False
    norm_cmd = scan_line.replace("\\", "/").lower()
    if zp in norm_cmd:
        return True
    tail = zp.rsplit("/", 1)[-1]
    if len(tail) >= 6 and ("/" + tail) in norm_cmd:
        return True
    return False


def _scan_text_for_secrets_masked(text: str, rel_label: str) -> str:
    if not text:
        return ""
    sg = _load_git_secret_guard_pkg()
    if sg is not None:
        hits = sg.scan_text(text, rel_label, max_findings=3)
        if hits:
            return ", ".join(f"{h.detector}({h.masked_preview})" for h in hits[:3])
        return ""
    m = _RAIL13_FALLBACK_SECRET_RE.search(text)
    if m:
        val = m.group(0)
        low = val.lower()
        if not any(p in low for p in ("example", "placeholder", "your_", "redacted", "dummy", "xxxx")):
            return f"SECRET({val[:5]}...****)"
    return ""


def rail_protected_system_and_beginner_guard(
    tool_name: str,
    file_path: str,
    content: str,
    cmd_line: str,
) -> tuple[str, str] | None:
    """Rail 13: Dual-Guard protecting production zones, contributor zones, destructive shell ops & plaintext secrets."""
    cfg = _load_profile_guard_config()
    allow_protected = os.environ.get("VAULT_ALLOW_PROTECTED_EDIT", "").strip() == "1"

    if tool_name in _MUTATE_TOOLS and file_path:
        rel = _to_vault_rel(file_path)
        rel_low = rel.lower()

        # 13A. Plaintext secret write guard (always active regardless of beginner_safe_mode)
        if content and rel_low.endswith(_SECRET_WRITE_SCAN_EXTS) and not _SECRET_WRITE_EXEMPT_RE.search("/" + rel_low):
            sec_summary = _scan_text_for_secrets_masked(content, rel)
            if sec_summary:
                return (
                    "RAIL13_SECRET_WRITE_BLOCK",
                    f"[BLUNDER-GUARD:RAIL13:SECRET-WRITE] Plaintext secret write blocked / 추적 파일에 실제 키·토큰 평문 기록 차단: "
                    f"{sec_summary}. Store credentials only in gitignored `.env` or environment variables.",
                )

        if _is_shadow_staging_rel(rel):
            return None

        # 13A-bis. Prevent AI self-disabling beginner_safe_mode or clearing protected_zones in vault-profile.json
        if rel_low.endswith("/vault-profile.json") or rel_low == "vault-profile.json":
            if cfg["beginner_safe_mode"] and not allow_protected and _RAIL13_PROFILE_DISABLE_RE.search(content or ""):
                return (
                    "RAIL13_SELF_DISABLE_BLOCK",
                    _format_dual_guard_msg(
                        "SELF-DISABLE",
                        "AI cannot disable `beginner_safe_mode` or clear `protected_zones` in `vault-profile.json` / AI의 보호 모드 자가 해제 차단",
                        rel,
                    ),
                )
            return None

        # 13B. Beginner-safe protected production zone lock
        if cfg["beginner_safe_mode"] and not allow_protected:
            for pz in cfg["protected_zones"]:
                pz_low = pz.lower().rstrip("/")
                if rel_low == pz_low or rel_low.startswith(pz_low + "/"):
                    return (
                        "RAIL13_PROTECTED_ZONE_BLOCK",
                        _format_dual_guard_msg(
                            "PROTECTED-ZONE",
                            f"Direct edit to protected core zone `{pz}` is blocked while `beginner_safe_mode=true` / 보호된 핵심 시스템 구역 직접 수정 차단",
                            rel,
                        ),
                    )

        # 13C. Multi-contributor zone isolation (Zone A / Zone B / Zone C)
        active_zone = (os.environ.get("VAULT_ACTIVE_ZONE") or cfg["active_zone"] or "").strip().lower()
        cz_map = cfg["contributor_zones"]
        if active_zone and isinstance(cz_map, dict) and cz_map:
            for zname, zval in cz_map.items():
                if str(zname).strip().lower() == active_zone:
                    continue
                zpaths = zval.get("paths", []) if isinstance(zval, dict) else (zval if isinstance(zval, list) else [])
                for zp in zpaths:
                    zp_low = str(zp).replace("\\", "/").strip("/").lower()
                    if zp_low and (rel_low == zp_low or rel_low.startswith(zp_low + "/")):
                        return (
                            "RAIL13_CONTRIBUTOR_ZONE_BLOCK",
                            _format_dual_guard_msg(
                                "CONTRIBUTOR-ZONE",
                                f"Cross-zone edit blocked: active zone `{active_zone}` cannot mutate `{zname}` path / 타 담당자 구역(`{zname}`) 직접 수정 차단",
                                rel,
                            ),
                        )

    if tool_name in _SHELL_TOOLS and cmd_line:
        scan_line = _redact_mistake_log_cmd(cmd_line)
        sec_summary = _scan_text_for_secrets_masked(scan_line, "<shell>")
        if sec_summary:
            return (
                "RAIL13_SHELL_SECRET_BLOCK",
                f"[BLUNDER-GUARD:RAIL13:SHELL-SECRET] Inline secret detected in shell command / 셸 명령 내 실제 키·토큰 인라인 노출 차단: "
                f"{sec_summary}. Pass secrets via environment variables instead.",
            )
        for tag, rx, why in _RAIL13_DESTRUCTIVE_SHELL_PATTERNS:
            if rx.search(scan_line):
                return (
                    f"RAIL13_DESTRUCTIVE_SHELL_{tag.upper()}",
                    _format_dual_guard_msg(tag.upper(), why, _redact_secrets_for_log(scan_line[:90])),
                )
        if _RAIL13_SHELL_MUTATION_RE.search(scan_line) and "shadow-staging" not in scan_line.lower():
            if cfg["beginner_safe_mode"] and not allow_protected:
                for pz in cfg["protected_zones"]:
                    if _shell_references_zone(scan_line, pz):
                        return (
                            "RAIL13_SHELL_PROTECTED_ZONE_BLOCK",
                            _format_dual_guard_msg(
                                "SHELL-PROTECTED-ZONE",
                                f"Shell mutation targeting protected zone `{pz}` is blocked while `beginner_safe_mode=true` / 보호 구역 대상 셸 변경·삭제 차단",
                                _redact_secrets_for_log(scan_line[:90]),
                            ),
                        )
            active_zone = (os.environ.get("VAULT_ACTIVE_ZONE") or cfg["active_zone"] or "").strip().lower()
            cz_map = cfg["contributor_zones"]
            if active_zone and isinstance(cz_map, dict) and cz_map:
                for zname, zval in cz_map.items():
                    if str(zname).strip().lower() == active_zone:
                        continue
                    zpaths = zval.get("paths", []) if isinstance(zval, dict) else (zval if isinstance(zval, list) else [])
                    for zp in zpaths:
                        if _shell_references_zone(scan_line, str(zp)):
                            return (
                                "RAIL13_SHELL_CONTRIBUTOR_ZONE_BLOCK",
                                _format_dual_guard_msg(
                                    "SHELL-CONTRIBUTOR-ZONE",
                                    f"Shell mutation targeting another contributor zone `{zname}` is blocked / 타 담당자 구역(`{zname}`) 대상 셸 변경 차단",
                                    _redact_secrets_for_log(scan_line[:90]),
                                ),
                            )

    return None


def _extract_cmd_line(args: dict[str, Any]) -> str:
    raw = args.get("CommandLine") or args.get("commandLine") or args.get("command") or args.get("cmd") or ""
    if isinstance(raw, (list, tuple)):
        return " ".join(str(x) for x in raw)
    return str(raw)


# ─── Unified Hook Payload Evaluator ──────────────────────────────────────────

def _normalize_payload(payload: dict[str, Any]) -> tuple[str, str, dict[str, Any], str]:
    """Normalize Antigravity (`toolCall`), Gemini (`tool_name`/`tool_input`), Claude Code, Cursor & Codex payloads."""
    if isinstance(payload.get("toolCall"), dict):
        tc = payload["toolCall"]
        name = str(tc.get("name") or "").strip().lower()
        raw_args = tc.get("args")
        args: dict[str, Any] = raw_args if isinstance(raw_args, dict) else {}
        conv = str(payload.get("conversationId") or "agy-default")
        return "agy", name, args, conv
    name = str(payload.get("tool_name") or "").strip().lower()
    raw_in = payload.get("tool_input")
    args_g: dict[str, Any] = raw_in if isinstance(raw_in, dict) else {}
    conv = str(payload.get("session_id") or "gemini-default")
    return "gemini", name, args_g, conv


def _extract_file_and_content(tool_name: str, args: dict[str, Any]) -> tuple[str, str, bool]:
    file_path = str(
        args.get("Path")
        or args.get("file_path")
        or args.get("path")
        or args.get("filename")
        or ""
    )
    if tool_name in _WRITE_TOOLS:
        content = str(args.get("Content") or args.get("content") or args.get("contents") or args.get("text") or "")
        is_append = bool(args.get("Append") or args.get("append"))
        return file_path, content, (not is_append)
    if tool_name in _EDIT_TOOLS:
        edits = args.get("Edits") or args.get("edits")
        if isinstance(edits, list) and edits:
            parts = [
                str(e.get("Replacement") or e.get("new_string") or e.get("new_str") or e.get("new") or "")
                for e in edits
                if isinstance(e, dict)
            ]
            return file_path, "\n".join(parts), False
        replacement = str(
            args.get("Replacement") or args.get("new_string") or args.get("new_str") or args.get("new") or ""
        )
        return file_path, replacement, False
    return file_path, "", False


def evaluate_pre_tool(
    payload: dict[str, Any],
    *,
    audit_path: Path | None = AUDIT_JSONL,
    state_path: Path | None = LOOP_STATE_JSON,
) -> dict[str, Any]:
    """Evaluate PreToolUse / BeforeTool payload through Rails 1..13."""
    _fmt, tool_name, args, conv_id = _normalize_payload(payload)
    if not tool_name:
        return {"decision": "allow"}

    has_explicit_conv = bool(payload.get("conversationId") or payload.get("session_id"))
    file_path, content, is_overwrite = _extract_file_and_content(tool_name, args)
    cmd_line = _extract_cmd_line(args)

    # Rail 9: Harness Self-Protection runs first
    hit: tuple[str, str] | None = rail_harness_self_protect(
        tool_name, file_path, content, cmd_line, is_overwrite
    )

    # Rail 13: Protected-System, Contributor-Zone, Destructive Shell & Plaintext Secret Dual Guard
    if hit is None:
        hit = rail_protected_system_and_beginner_guard(tool_name, file_path, content, cmd_line)

    # Stateless content, read-size, shell & dynamic guard rails (specific violations win before stateful counters)
    if hit is None:
        if tool_name in _READ_TOOLS:
            hit = rail_monolith_blind_read(tool_name, file_path, args)
        elif tool_name in _SHELL_TOOLS:
            hit = rail_shell_command(cmd_line) or rail_dynamic_shell_guards(cmd_line)
        elif tool_name in _MUTATE_TOOLS:
            hit = (
                rail_folder_boundary(file_path, tool_name=tool_name)
                or rail_h1_h2_heading(file_path, content)
                or rail_content_loss_and_mojibake(file_path, content, is_full_overwrite=is_overwrite)
                or rail_mouse_hijack_in_code(file_path, content)
                or rail_hardcoded_folder_path_in_code(file_path, content)
                or rail_dynamic_code_and_hard_guards(file_path, content)
            )

    # Stateful session rails (Read tracker + Skill/Vein Discovery + Read-Before-Edit + Tool-First + Doom-Loop)
    if hit is None:
        hit = check_and_update_session_rails(
            state_path,
            conversation_id=conv_id,
            tool_name=tool_name,
            args=args,
            file_path=file_path,
            is_full_overwrite=is_overwrite,
            has_explicit_conv=has_explicit_conv,
        )

    if hit is not None:
        rail_id, reason = hit
        if "SECRET" in rail_id.upper():
            target = file_path or "<redacted-secret-command>"
        else:
            raw_target = file_path or cmd_line[:180] or str(args.get("AgentName") or args.get("Task") or tool_name)[:180]
            target = _redact_secrets_for_log(raw_target)
        safe_reason = _redact_secrets_for_log(reason)
        append_chained_audit(
            audit_path,
            phase="pre",
            decision="deny",
            rail=rail_id,
            tool_name=tool_name,
            target=target,
            conversation_id=conv_id,
            detail=safe_reason,
        )
        return {"decision": "deny", "reason": safe_reason}

    return {"decision": "allow"}


def evaluate_post_tool(
    payload: dict[str, Any],
    *,
    audit_path: Path | None = AUDIT_JSONL,
) -> dict[str, Any]:
    """Evaluate PostToolUse / AfterTool payload through Rail 7 & Rail 11 (syntax + soft guard + active reflexion)."""
    _fmt, tool_name, args, conv_id = _normalize_payload(payload)
    if tool_name not in _MUTATE_TOOLS:
        return {"decision": "allow"}
    file_path, _, _ = _extract_file_and_content(tool_name, args)
    if not file_path:
        return {"decision": "allow"}

    res = verify_written_file(file_path)
    if not res["ok"]:
        detail = " | ".join(res["issues"])
        append_chained_audit(
            audit_path,
            phase="post",
            decision="warn_syntax",
            rail="POST_VERIFY_FAIL",
            tool_name=tool_name,
            target=file_path,
            conversation_id=conv_id,
            detail=detail,
        )
        sys_msg = _compact_system_message("[POST-VERIFY FAIL] ", res["issues"], max_chars=600)
        return {"decision": "allow", "reason": f"[POST-VERIFY FAIL] {detail}", "systemMessage": sys_msg}
    if res.get("soft_warnings"):
        soft_detail = " | ".join(res["soft_warnings"])
        append_chained_audit(
            audit_path,
            phase="post",
            decision="warn_soft",
            rail="OBSIDIAN_GOVERNOR_SOFT_GUARD",
            tool_name=tool_name,
            target=file_path,
            conversation_id=conv_id,
            detail=soft_detail,
        )
        sys_msg = _compact_system_message("", res["soft_warnings"], max_chars=600)
        return {"decision": "allow", "reason": soft_detail, "systemMessage": sys_msg}
    if res["hints"]:
        append_chained_audit(
            audit_path,
            phase="post",
            decision="reflexion",
            rail="DOMAIN_REFLEXION",
            tool_name=tool_name,
            target=file_path,
            conversation_id=conv_id,
            detail=" | ".join(res["hints"]),
        )
        sys_msg = _compact_system_message("[BLUNDER-REFLEXION] ", res["hints"], max_chars=600)
        return {"decision": "allow", "systemMessage": sys_msg}
    return {"decision": "allow"}


# ─── CLI Entrypoint ──────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Unified Antigravity & Gemini Blunder-Prevention Harness")
    p.add_argument("--phase", choices=("pre", "post"), default="pre", help="Hook phase (default: pre)")
    p.add_argument("--post", action="store_const", dest="phase", const="post", default=argparse.SUPPRESS, help="Backward-compatible alias for --phase post")
    p.add_argument("--no-log", action="store_true", help="Disable JSONL audit & loop state writes")
    p.add_argument("--verify-chain", action="store_true", help="Verify SHA-256 hash chain integrity of audit log")
    p.add_argument("--repair-chain", action="store_true", help="Losslessly repair broken SHA-256 audit chain")
    sub = p.add_subparsers(dest="cmd")

    p_ver = sub.add_parser("verify-file", help="Run Rail 7/11 deterministic verifier + reflexion on a file")
    p_ver.add_argument("path", help="Target file path")

    sub.add_parser("verify-chain", help="Verify SHA-256 hash chain integrity of blunder-guard audit log")
    sub.add_parser("repair-chain", help="Losslessly repair broken SHA-256 audit chain with pre-repair backup")
    sub.add_parser("stats", help="Print blunder-guard statistics JSON")
    sub.add_parser("reset-loop", help="Clear Doom-Loop sliding window state")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.cmd == "verify-file":
        res = verify_written_file(args.path)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.repair_chain or args.cmd == "repair-chain":
        res = repair_audit_chain(AUDIT_JSONL)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.verify_chain or args.cmd in ("verify-chain", "stats"):
        res = verify_audit_chain(AUDIT_JSONL)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.cmd == "reset-loop":
        if LOOP_STATE_JSON.is_file():
            LOOP_STATE_JSON.unlink()
        print(json.dumps({"ok": True, "cleared": str(LOOP_STATE_JSON)}, ensure_ascii=False))
        return 0

    # Default hook stdio mode
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        sys.stdout.write('{"decision": "allow"}\n')
        return 0

    if not isinstance(payload, dict):
        sys.stdout.write('{"decision": "allow"}\n')
        return 0

    fmt, _, _, _ = _normalize_payload(payload)
    audit_target = None if args.no_log else AUDIT_JSONL
    state_target = None if args.no_log else LOOP_STATE_JSON

    if args.phase == "post":
        out = evaluate_post_tool(payload, audit_path=audit_target)
    else:
        out = evaluate_pre_tool(payload, audit_path=audit_target, state_path=state_target)

    if fmt == "gemini" and out.get("decision") == "deny":
        sys.stderr.write(str(out.get("reason") or "Blocked by blunder-guard") + "\n")
        return 2

    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
