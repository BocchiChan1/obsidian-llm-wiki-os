#!/usr/bin/env python3
"""Non-blocking 1-line auto-rule nudge matcher for PreInvocation & CLI hint surfaces.

# NEW_TOOL_JUSTIFIED: Ultra-light (<3ms, pure stdlib) 1-line rule reminder module with per-session 600s cooldown and strict PreInvocationHookResult protojson output (zero blocking, zero casual-chat false positives).
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from . import SCRIPTS_DIR, resolve_folder_by_id

_ASCII_SHORT_RE = re.compile(r"^[a-z0-9._:-]+$", re.IGNORECASE)
_PUNCT_TRIM_RE = re.compile(r"^[\s!?.~,~`\"'()\[\]{}]+|[\s!?.~,~`\"'()\[\]{}]+$")
_NUDGE_CACHE: dict[str, Any] = {"key": None, "data": None}
_STATE_TTL_SEC = 86400.0
_MAX_RULE_CHARS = 130


def default_nudges_json_path() -> Path:
    """Resolve Ring-2 declarative 1-line nudges JSON via permanent folder file_id."""
    json_dir = resolve_folder_by_id("poqfus22ai", SCRIPTS_DIR.parent / "912-008.json")  # file-id-bootstrap
    live = json_dir / ",.json.one-line-rule-nudges.json"
    return live if live.is_file() else (json_dir / ",.json.one-line-rule-nudges.template.json")


def default_nudge_state_path() -> Path:
    """Return outside-vault cooldown state file path."""
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "VaultCli" / "one-line-nudge-state.json"


def load_nudges_config(path: Path | None = None) -> dict[str, Any]:
    """Load and mtime-cache declarative 1-line nudges JSON."""
    target = path or default_nudges_json_path()
    try:
        st = target.stat()
        key = (str(target), st.st_mtime_ns, st.st_size)
    except OSError:
        return {"nudges": [], "default_cooldown_sec": 600, "max_rule_chars": _MAX_RULE_CHARS}
    if _NUDGE_CACHE.get("key") == key and isinstance(_NUDGE_CACHE.get("data"), dict):
        return _NUDGE_CACHE["data"]
    try:
        raw = json.loads(target.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            _NUDGE_CACHE["key"] = key
            _NUDGE_CACHE["data"] = raw
            return raw
    except (OSError, ValueError):
        pass
    return {"nudges": [], "default_cooldown_sec": 600, "max_rule_chars": _MAX_RULE_CHARS}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", _norm(text))


def _term_match(term: str, norm_text: str, compact_text: str) -> bool:
    t = _norm(term)
    if not t or not norm_text:
        return False
    if _ASCII_SHORT_RE.match(t) and len(t) <= 5:
        return re.search(r"(?<![a-z0-9_])" + re.escape(t) + r"(?![a-z0-9_])", norm_text) is not None
    if t in norm_text:
        return True
    tc = re.sub(r"\s+", "", t)
    return len(tc) >= 4 and (not _ASCII_SHORT_RE.match(tc)) and (tc in compact_text)


def _load_cooldown_state(state_path: Path | None) -> dict[str, float]:
    if state_path is None or not state_path.is_file():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("shown"), dict):
            return {str(k): float(v) for k, v in raw["shown"].items() if isinstance(v, (int, float))}
    except (OSError, ValueError, TypeError):
        pass
    return {}


def _save_cooldown_state(state_path: Path | None, shown: dict[str, float]) -> None:
    if state_path is None:
        return
    now = time.time()
    fresh = {k: v for k, v in shown.items() if now - v <= _STATE_TTL_SEC}
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{state_path.name}.", suffix=".tmp", dir=str(state_path.parent))
        tmp_p = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"shown": fresh}, ensure_ascii=False, indent=2) + "\n")
            os.replace(tmp_p, state_path)
        except OSError:
            tmp_p.unlink(missing_ok=True)
    except OSError:
        pass


def match_one_line_nudge(
    prompt: str,
    *,
    file_path: str = "",
    cmd_line: str = "",
    state_path: Path | None = None,
    conv_id: str = "",
    test_mode: bool = False,
    config_path: Path | None = None,
) -> dict[str, Any] | None:
    """Match at most 1 concise non-blocking 1-line rule nudge (<3ms) with per-session cooldown."""
    cfg = load_nudges_config(config_path)
    nudges = [n for n in (cfg.get("nudges") or []) if isinstance(n, dict) and n.get("id") and n.get("rule")]
    if not nudges:
        return None

    norm_p = _norm(prompt)
    comp_p = _compact(prompt)
    norm_path = _norm(file_path).replace("\\", "/")
    norm_cmd = _norm(cmd_line)

    if not norm_path and not norm_cmd:
        trimmed = _PUNCT_TRIM_RE.sub("", norm_p)
        min_chars = int(cfg.get("min_prompt_chars", 6))
        casual = {_norm(str(x)) for x in (cfg.get("casual_exclusions") or [])}
        if len(re.sub(r"\s+", "", trimmed)) < min_chars or trimmed in casual:
            return None

    best_score = 0.0
    best_item: dict[str, Any] | None = None
    best_via: list[str] = []

    for item in nudges:
        negs = [str(x) for x in (item.get("negative_exclusions") or [])]
        if any(_term_match(neg, norm_p, comp_p) for neg in negs):
            continue

        score = 0.0
        via: list[str] = []
        if norm_path:
            for ph in item.get("path_hints") or []:
                ph_low = _norm(str(ph)).replace("\\", "/")
                if ph_low and ph_low in norm_path:
                    score += 5.0
                    via.append(f"path:{ph}")
                    break
        if norm_cmd:
            for ch in item.get("cmd_hints") or []:
                ch_low = _norm(str(ch))
                if ch_low and ch_low in norm_cmd:
                    score += 4.5
                    via.append(f"cmd:{ch}")
                    break
        if norm_p:
            kw_hits = 0
            for kw in item.get("keywords") or []:
                kw_s = str(kw)
                if _term_match(kw_s, norm_p, comp_p):
                    kw_hits += 1
                    score += 3.5 if len(kw_s) >= 8 else 3.0
                    via.append(f"kw:{kw_s}")
                    if kw_hits >= 3:
                        break

        if score > best_score:
            best_score = score
            best_item = item
            best_via = via

    if best_item is None or best_score < 3.0:
        return None

    nid = str(best_item["id"])
    cooldown = float(best_item.get("cooldown_sec", cfg.get("default_cooldown_sec", 600)))
    eff_state = None if test_mode else (state_path if state_path is not None else default_nudge_state_path())
    if not test_mode and conv_id and cooldown > 0 and eff_state is not None:
        shown = _load_cooldown_state(eff_state)
        ckey = f"{conv_id}:{nid}"
        last_ts = shown.get(ckey)
        now = time.time()
        if last_ts is not None and (now - last_ts) < cooldown:
            return None
        shown[ckey] = now
        _save_cooldown_state(eff_state, shown)

    max_chars = int(cfg.get("max_rule_chars", _MAX_RULE_CHARS))
    rule_line = re.sub(r"[\r\n]+", " ", str(best_item["rule"])).strip()
    if len(rule_line) > max_chars:
        rule_line = rule_line[: max_chars - 1].rstrip() + "…"
    return {
        "id": nid, "archetype": str(best_item.get("archetype") or ""),
        "factory_id": str(best_item.get("factory_id") or ""), "rule": rule_line,
        "score": round(best_score, 2), "matched_via": best_via[:4], "cooldown_sec": int(cooldown),
    }


def build_nudge_preinvocation_result(nudge: dict[str, Any] | None) -> dict[str, Any]:
    """Build strict non-blocking PreInvocationHookResult protojson (zero terminationBehavior)."""
    if not isinstance(nudge, dict):
        return {}
    rule = re.sub(r"[\r\n]+", " ", str(nudge.get("rule") or "")).strip()
    return {"injectSteps": [{"systemMessage": {"systemMessage": rule[:_MAX_RULE_CHARS]}}]} if rule else {}


__all__ = ["build_nudge_preinvocation_result", "default_nudge_state_path", "default_nudges_json_path", "load_nudges_config", "match_one_line_nudge"]
