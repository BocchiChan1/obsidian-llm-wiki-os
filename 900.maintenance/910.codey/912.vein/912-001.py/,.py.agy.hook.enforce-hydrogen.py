#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "pyagyhkh2g"
,.py.agy.hook.enforce-hydrogen.py — Native CLI PreToolUse Subagent Model Routing Guard

Physically blocks deprecated `Model="flash"|"flash_lite"` / legacy fast-model usage at runtime
before any tool executes, and rewrites shell `--model *flash*` or `sub-flash` commands to the
configured fast subagent model (`VAULT_FAST_SUBAGENT_MODEL`, default `fast-subagent-model`).

Hook registration (both workspace `.agents/hooks.json` and global `~/.gemini/config/hooks.json`):
  PreToolUse matcher: "invoke_subagent|run_command|swarm"
  command: pythonw.exe -B -X utf8 <vault>/900.maintenance/910.codey/912.vein/912-001.py/,.py.agy.hook.enforce-hydrogen.py
"""
# @spec-list:start
# - plane: guard
# - archetype: hook
# - mechanics: gate, rewrite, audit
# - resource: agy-runtime, log-file
# - binding: antigravity-pretooluse
# - effect: effect/fs-write
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    import os as _fid_os
    _env_r = _fid_os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip() or _fid_os.environ.get("VAULT_ROOT", "").strip()
    def _is_vr(_p):
        return _p.is_dir() and (
            (_p / "VAULT.md").is_file()
            or (_p / "space.md").is_file()
            or ((_p / "900.maintenance").is_dir() and (_p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((_p / "AGENTS.md").is_file() and (_p / "900.maintenance").is_dir())  # file-id-bootstrap
        )
    _v = (
        _fid_Path(_env_r)
        if _env_r and (_is_vr(_fid_Path(_env_r)) or (_fid_Path(_env_r) / "900.maintenance").is_dir())  # file-id-bootstrap
        else next(
            (p for p in _fid_Path(__file__).resolve().parents if _is_vr(p)),
            _fid_Path(__file__).resolve().parents[4],
        )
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



def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    return next(
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


VAULT = _resolve_vault()
GUARD_LOG = VAULT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/agy-no-flash-guard.log")

FAST_SUBAGENT_MODEL = os.environ.get("VAULT_FAST_SUBAGENT_MODEL", "fast-subagent-model")
FAST_SUBAGENT_PROFILE = os.environ.get("VAULT_FAST_SUBAGENT_PROFILE", "sub-fast")

DENY_REASON_SUBAGENT = (
    "[SYSTEM HARD-BLOCK: NO-FLASH / CONFIGURED-FAST-ONLY] Model='flash'/'flash_lite' is banned "
    f"by vault model-routing policy. Use `{FAST_SUBAGENT_MODEL}` via configured fast subagent profile "
    f"(`{FAST_SUBAGENT_PROFILE}`) or `invoke_subagent(..., Model='inherit')`."
)

DENY_REASON_SWARM = (
    "[SYSTEM HARD-BLOCK: NO-FLASH / CONFIGURED-FAST-ONLY] Legacy Flash / preview-fast models are "
    f"banned for swarm workers. Use `{FAST_SUBAGENT_MODEL}` (or omit model to inherit active session)."
)

DENY_REASON_SHELL = (
    "[SYSTEM HARD-BLOCK: NO-FLASH / CONFIGURED-FAST-ONLY] Running CLI with a deprecated Flash model is "
    f"banned. Use `--model {FAST_SUBAGENT_MODEL}` or `{FAST_SUBAGENT_PROFILE}` instead."
)

_BANNED_MODEL_RE = re.compile(r"(?:^flash(?:_lite)?$|flash|legacy-flash|preview-fast-model)", re.I)
_AGY_CMD_RE = re.compile(r"\b(?:agy(?:\.exe)?|antigravity(?:\.bat)?)\b", re.I)
_MODEL_OR_SUBFLASH_RE = re.compile(r"(?:--model\b|\bsub-flash\b)", re.I)
_FLASH_TOKEN_RE = re.compile(r"(?:flash|preview-fast-model)", re.I)

_REWRITE_KNOWN_FLASH_MODEL_RE = re.compile(
    r"(?:legacy-flash[a-z0-9-]*|preview-fast-model[a-z0-9-]*)",
    re.I,
)
_REWRITE_BARE_FLASH_MODEL_RE = re.compile(
    r"(--model(?:\s+|=)[\"']?)flash(?:_lite)?([\"']?)(?=\s|$)",
    re.I,
)
_REWRITE_SUBFLASH_RE = re.compile(r"\bsub-flash\b", re.I)
_REMAINING_FLASH_MODEL_RE = re.compile(r"--model(?:\s+|=)\S*(?:flash|preview-fast-model)\S*", re.I)


def _is_banned_model_value(raw_val: Any) -> bool:
    if raw_val is None:
        return False
    val = str(raw_val).strip().lower()
    if not val:
        return False
    return bool(_BANNED_MODEL_RE.search(val))


def _append_guard_log(
    log_path: Path | None,
    *,
    action: str,
    tool_name: str,
    model_name: str,
    conversation_id: str,
    detail: str,
) -> None:
    if log_path is None:
        return
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action": action,
        "tool": tool_name,
        "session_model": model_name,
        "conversation_id": conversation_id,
        "detail": detail[:320],
    }
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        return


def _rewrite_agy_command(cmd_line: str) -> str:
    rewritten = _REWRITE_KNOWN_FLASH_MODEL_RE.sub(FAST_SUBAGENT_MODEL, cmd_line)
    rewritten = _REWRITE_BARE_FLASH_MODEL_RE.sub(rf"\1{FAST_SUBAGENT_MODEL}\2", rewritten)
    rewritten = _REWRITE_SUBFLASH_RE.sub(FAST_SUBAGENT_PROFILE, rewritten)
    return rewritten


def evaluate_hook_payload(payload: dict[str, Any], log_path: Path | None = GUARD_LOG) -> dict[str, Any]:
    """Evaluate a PreToolUse JSON payload and return allow / deny / allow+overwrite."""
    tc = payload.get("toolCall")
    if not isinstance(tc, dict):
        return {"decision": "allow"}

    tool_name = str(tc.get("name") or "").strip().lower()
    args = tc.get("args")
    if not isinstance(args, dict):
        args = {}

    session_model = str(payload.get("modelName") or "")
    conv_id = str(payload.get("conversationId") or "")

    # 1. Native invoke_subagent hard-block on flash / flash_lite / legacy 3.8-flash / hydrogen-preview
    if tool_name == "invoke_subagent":
        requested_model = args.get("Model") if "Model" in args else args.get("model")
        if _is_banned_model_value(requested_model):
            _append_guard_log(
                log_path,
                action="deny",
                tool_name=tool_name,
                model_name=session_model,
                conversation_id=conv_id,
                detail=f"Model={requested_model!r} Role={args.get('Role')!r}",
            )
            return {"decision": "deny", "reason": DENY_REASON_SUBAGENT}
        return {"decision": "allow"}

    # 2. Native swarm hard-block on flash / hydrogen-preview
    if tool_name == "swarm":
        requested_model = args.get("model") if "model" in args else args.get("Model")
        if _is_banned_model_value(requested_model):
            _append_guard_log(
                log_path,
                action="deny",
                tool_name=tool_name,
                model_name=session_model,
                conversation_id=conv_id,
                detail=f"swarm model={requested_model!r} name={args.get('name')!r}",
            )
            return {"decision": "deny", "reason": DENY_REASON_SWARM}
        return {"decision": "allow"}

    # 3. Shell run_command: rewrite or deny agy/antigravity invocations targeting flash
    if tool_name == "run_command":
        cmd_key = "CommandLine" if "CommandLine" in args else "commandLine"
        cmd_line = str(args.get(cmd_key) or "")
        if (
            cmd_line
            and _AGY_CMD_RE.search(cmd_line)
            and _MODEL_OR_SUBFLASH_RE.search(cmd_line)
            and _FLASH_TOKEN_RE.search(cmd_line)
        ):
            rewritten = _rewrite_agy_command(cmd_line)
            if rewritten != cmd_line and not _REMAINING_FLASH_MODEL_RE.search(rewritten):
                _append_guard_log(
                    log_path,
                    action="overwrite",
                    tool_name=tool_name,
                    model_name=session_model,
                    conversation_id=conv_id,
                    detail=f"{cmd_line[:140]} => {rewritten[:140]}",
                )
                return {"decision": "allow", "overwrite": {cmd_key: rewritten}}
            _append_guard_log(
                log_path,
                action="deny",
                tool_name=tool_name,
                model_name=session_model,
                conversation_id=conv_id,
                detail=f"unrewritable flash cmd: {cmd_line[:220]}",
            )
            return {"decision": "deny", "reason": DENY_REASON_SHELL}
        return {"decision": "allow"}

    return {"decision": "allow"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Antigravity PreToolUse NO-FLASH / HYDROGEN-ONLY hook")
    parser.add_argument("--no-log", action="store_true", help="Disable writing audit lines to guard log")
    args = parser.parse_args(argv)

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        sys.stdout.write('{"decision": "allow"}\n')
        return 0

    if not isinstance(payload, dict):
        sys.stdout.write('{"decision": "allow"}\n')
        return 0

    log_target = None if args.no_log else GUARD_LOG
    result = evaluate_hook_payload(payload, log_path=log_target)
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
