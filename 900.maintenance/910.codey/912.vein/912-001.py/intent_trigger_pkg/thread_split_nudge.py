#!/usr/bin/env python3
"""Non-blocking 1-line task-unit thread-split nudge for PreInvocation hooks.

# NEW_TOOL_JUSTIFIED: Ultra-light (<1ms, pure stdlib) conversation topic-shift & context-saturation tracker suggesting `/context` + `/new` (or `new-thread`) without ever blocking or auto-wiping active sessions.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

_STATE_TTL_SEC = 86400.0
_MAX_RULE_CHARS = 130
_TOPIC_SHIFT_COOLDOWN_SEC = 1800.0
_HEAVY_CONTEXT_COOLDOWN_SEC = 3600.0
_SHIFT_MIN_TURNS = 8
_SHIFT_MIN_STEPS = 40
_SHIFT_MIN_KB = 120.0
_HEAVY_MIN_TURNS = 25
_HEAVY_MIN_STEPS = 160
_HEAVY_MIN_KB = 400.0

_TOPIC_GROUPS: dict[str, str] = {
    "ai_image_best": "ai_image_gpu",
    "ai_image_preflight": "ai_image_gpu",
    "cloud_gpu_first": "ai_image_gpu",
    "M07-IMG": "ai_image_gpu",
    "storage_cold_tier": "windows_storage",
    "M06-BAT": "windows_storage",
    "M06-TMP": "windows_storage",
    "zero_ai_code_research": "vault_knowledge",
    "knowledge_pmest_raw_skill": "vault_knowledge",
    "M03-FID": "vault_knowledge",
    "M02-SYNC": "vault_knowledge",
    "sync_backup_mobile": "sync_backup",
    "M04-STIG": "sync_backup",
    "university_study_nlm": "university",
    "obsidian_ghost_ui_verify": "obsidian_ui",
    "M04-OBS": "obsidian_ui",
    "browseros_neo_web": "web_youtube",
    "M08-YTDLP": "web_youtube",
    "multi_cli_ops": "multi_cli",
    "M08-DAVE": "multi_cli",
    "M09-MCP": "multi_cli",
    "M10-EXT": "multi_cli",
    "security_oss_binary_vet": "maint_security",
    "daemon_scheduler_updater": "maint_security",
    "M01-LIVE": "maint_security",
    "M05-MOD": "maint_security",
    "M08-SEC": "maint_security",
    "media_studio_ops": "media_studio",
    "ai_media_pipeline": "ai_media",
    "market_memory_ops": "market_memory",
}


def default_thread_split_state_path() -> Path:
    """Return off-vault state JSON path for per-conversation turn & topic tracking."""
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "VaultCli" / "thread-split-state.json"


def normalize_topic_group(topic_id: str) -> str:
    """Map a pack_id or nudge_id to a coarse domain group so related sub-tasks never false-trigger."""
    key = str(topic_id or "").strip()
    if not key:
        return ""
    return _TOPIC_GROUPS.get(key, key.lower())


def _load_thread_state(state_path: Path | None) -> dict[str, dict[str, Any]]:
    if state_path is None or not state_path.is_file():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8-sig"))
        convs = raw.get("conversations") if isinstance(raw, dict) else None
        if isinstance(convs, dict):
            return {str(k): dict(v) for k, v in convs.items() if isinstance(v, dict)}
    except (OSError, ValueError):
        pass
    return {}


def _save_thread_state(state_path: Path | None, conversations: dict[str, dict[str, Any]], now: float) -> None:
    if state_path is None:
        return
    fresh = {
        k: v
        for k, v in conversations.items()
        if (now - float(v.get("updated_ts") or 0.0)) <= _STATE_TTL_SEC
    }
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{state_path.name}.", suffix=".tmp", dir=str(state_path.parent))
        tmp_p = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"schema_version": 1, "conversations": fresh}, ensure_ascii=False, indent=2) + "\n")
            os.replace(tmp_p, state_path)
        except OSError:
            tmp_p.unlink(missing_ok=True)
    except OSError:
        pass


def _measure_transcript_kb(transcript_path: str) -> float:
    if not transcript_path:
        return 0.0
    try:
        p = Path(transcript_path)
        if p.is_file():
            return round(p.stat().st_size / 1024.0, 1)
    except OSError:
        pass
    return 0.0


def _format_metric(turns: int, initial_steps: int, transcript_kb: float) -> str:
    if transcript_kb >= 100.0:
        return f"{int(round(transcript_kb))}KB/{turns}턴"
    if initial_steps >= 30:
        return f"{initial_steps}스텝/{turns}턴"
    return f"{turns}턴"


def evaluate_thread_split_nudge(
    payload: dict[str, Any],
    *,
    topic_id: str = "",
    state_path: Path | None = None,
    test_mode: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any] | None:
    """Track per-conversation topic/turns and emit a <=130-char non-blocking split suggestion when warranted."""
    if test_mode and state_path is None:
        return None
    conv_id = str(payload.get("conversationId") or "").strip()
    if not conv_id:
        return None

    now = float(now_ts) if now_ts is not None else time.time()
    eff_state = state_path if state_path is not None else default_thread_split_state_path()
    convs = _load_thread_state(eff_state)
    entry = dict(convs.get(conv_id) or {})

    turns = int(entry.get("turns") or 0) + 1
    prev_group = str(entry.get("last_topic") or "")
    cur_group = normalize_topic_group(topic_id)
    last_nudge_ts = float(entry.get("last_nudge_ts") or 0.0)
    nudge_count = int(entry.get("nudge_count") or 0)

    try:
        initial_steps = max(0, int(payload.get("initialNumSteps") or 0))
    except (TypeError, ValueError):
        initial_steps = 0
    transcript_kb = _measure_transcript_kb(str(payload.get("transcriptPath") or "").strip())

    reason = ""
    rule = ""
    metric = _format_metric(turns, initial_steps, transcript_kb)

    is_accumulated = (turns >= _SHIFT_MIN_TURNS) or (initial_steps >= _SHIFT_MIN_STEPS) or (transcript_kb >= _SHIFT_MIN_KB)
    is_heavy = (
        (turns >= _HEAVY_MIN_TURNS)
        or (initial_steps >= _HEAVY_MIN_STEPS)
        or (transcript_kb >= _HEAVY_MIN_KB and (turns >= 6 or initial_steps >= 60))
    )

    if prev_group and cur_group and (cur_group != prev_group) and is_accumulated:
        if (now - last_nudge_ts) >= _TOPIC_SHIFT_COOLDOWN_SEC:
            reason = "topic_shift"
            rule = (
                f"[RULE-1L:THREAD-SPLIT] 작업 주제 전환({prev_group}->{cur_group}, {metric}) — "
                "/context 확인 후 새 작업이면 /new 또는 new-thread로 분리 권장."
            )
    elif is_heavy and (now - last_nudge_ts) >= _HEAVY_CONTEXT_COOLDOWN_SEC:
        reason = "context_heavy"
        rule = (
            f"[RULE-1L:THREAD-SPLIT] 컨텍스트 누적({metric}) — "
            "/context 확인 후 이어갈 작업은 /compact, 새 작업은 /new로 스레드 분리 권장."
        )

    topics = list(entry.get("topic_history") or [])
    if cur_group and (not topics or topics[-1] != cur_group):
        topics.append(cur_group)
        topics = topics[-8:]

    entry.update({
        "turns": turns,
        "last_topic": cur_group or prev_group,
        "topic_history": topics,
        "last_transcript_kb": transcript_kb,
        "last_initial_steps": initial_steps,
        "updated_ts": now,
    })
    if rule:
        if len(rule) > _MAX_RULE_CHARS:
            rule = rule[: _MAX_RULE_CHARS - 1].rstrip() + "…"
        entry["last_nudge_ts"] = now
        entry["nudge_count"] = nudge_count + 1

    convs[conv_id] = entry
    _save_thread_state(eff_state, convs, now)

    if not rule:
        return None
    return {
        "id": "THREAD-SPLIT",
        "reason": reason,
        "prev_topic": prev_group,
        "cur_topic": cur_group,
        "turns": turns,
        "initial_steps": initial_steps,
        "transcript_kb": transcript_kb,
        "rule": rule,
    }


def append_thread_split_step(hook_result: dict[str, Any], split_nudge: dict[str, Any] | None) -> dict[str, Any]:
    """Attach a 1-line thread-split systemMessage step onto a valid PreInvocationHookResult dict."""
    if not isinstance(split_nudge, dict):
        return hook_result
    rule = str(split_nudge.get("rule") or "").strip()[:_MAX_RULE_CHARS]
    if not rule:
        return hook_result
    out = dict(hook_result) if isinstance(hook_result, dict) else {}
    steps = list(out.get("injectSteps") or [])
    steps.append({"systemMessage": {"systemMessage": rule}})
    out["injectSteps"] = steps
    return out


def apply_thread_split_to_trace(
    payload: dict[str, Any],
    topic_id: str,
    res: dict[str, Any],
    *,
    state_path: Path | None,
    audit_path: Path | None,
    test_mode: bool,
    write_audit: bool,
    t0: float,
    validate_fn: Any,
    audit_fn: Any,
    default_audit_path: Path,
) -> dict[str, Any]:
    """Evaluate topic-shift/saturation nudge and attach non-blocking 1-line step to trace."""
    ts_state = (
        state_path.with_name(f"{state_path.stem}.threads{state_path.suffix}")
        if state_path is not None
        else (None if test_mode else default_thread_split_state_path())
    )
    split = evaluate_thread_split_nudge(payload, topic_id=topic_id, state_path=ts_state, test_mode=test_mode)
    if not split:
        return res
    hr = append_thread_split_step(res.get("hook_result") or {}, split)
    if not validate_fn(hr):
        return res
    res["hook_result"] = hr
    res["triggered"] = True
    res["thread_split"] = split
    if write_audit:
        audit_fn(
            {
                "conversation_id": str(payload.get("conversationId") or ""),
                "pack_id": "nudge:THREAD-SPLIT",
                "mode": str(split.get("reason") or "topic_shift"),
                "confidence": 1.0,
                "engine": "thread-split-nudge",
                "action_status": "nudge_injected",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "test_mode": bool(test_mode),
            },
            audit_path=audit_path or default_audit_path,
        )
    return res


__all__ = [
    "append_thread_split_step",
    "apply_thread_split_to_trace",
    "default_thread_split_state_path",
    "evaluate_thread_split_nudge",
    "normalize_topic_group",
]
