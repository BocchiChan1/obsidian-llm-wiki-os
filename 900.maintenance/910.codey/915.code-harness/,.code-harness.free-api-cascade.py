#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-VRAM Multi-Provider $0 Free-API Cascade Client (Pure Python Stdlib, v3.4.0).

# NEW_TOOL_JUSTIFIED: Universal zero-dependency $0 Free-API cascade router (Groq ZDR -> Cerebras -> OpenRouter Free -> Google Gemini, plus opt-in CUSTOM_OPENAI_BASE_URL) with 3-tier routing (fast/balanced/deep), System-1 calibrated JSON decision routing, <think> tag stripping, JSON extraction, cooldown circuit breaker, and dry-run health inspection using standard environment variables (zero hardcoded secrets, zero local GPU/VRAM required).

Usage:
  python -B -X utf8 ,.code-harness.free-api-cascade.py --status
  python -B -X utf8 ,.code-harness.free-api-cascade.py --ask "Summarize this architecture" --tier balanced --dry-run
  python -B -X utf8 ,.code-harness.free-api-cascade.py --ask "Return JSON keys" --tier fast --json-mode
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

USER_AGENT = "obsidian-llm-wiki-os/3.4.0"
VALID_TIERS: tuple[str, ...] = ("fast", "balanced", "deep")
_THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>\s*", re.IGNORECASE)
_COOLDOWN_UNTIL: dict[str, float] = {}


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    env_key: str
    base_url: str
    default_model: str
    api_style: str  # "openai" | "gemini"
    tier_models: dict[str, str] | None = None
    requires_key: bool = True
    zdr_capable: bool = False

    def model_for_tier(self, tier: str) -> str:
        t = (tier or "balanced").strip().lower()
        if self.tier_models and t in self.tier_models:
            return self.tier_models[t]
        return self.default_model


DEFAULT_CASCADE: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        name="groq",
        env_key="GROQ_API_KEY",
        base_url="https://api.groq.com/openai/v1/chat/completions",
        default_model="qwen/qwen3.8-27b",
        api_style="openai",
        tier_models={
            "fast": "openai/gpt-oss-20b",
            "balanced": "qwen/qwen3.8-27b",
            "deep": "openai/gpt-oss-120b",
        },
        zdr_capable=True,
    ),
    ProviderSpec(
        name="cerebras",
        env_key="CEREBRAS_API_KEY",
        base_url="https://api.cerebras.ai/v1/chat/completions",
        default_model="llama-3.3-70b",
        api_style="openai",
        tier_models={
            "fast": "llama-3.3-70b",
            "balanced": "llama-3.3-70b",
            "deep": "llama-3.3-70b",
        },
    ),
    ProviderSpec(
        name="openrouter",
        env_key="OPENROUTER_API_KEY",
        base_url="https://openrouter.ai/api/v1/chat/completions",
        default_model="google/gemma-3-27b-it:free",
        api_style="openai",
        tier_models={
            "fast": "google/gemma-3-27b-it:free",
            "balanced": "google/gemma-3-27b-it:free",
            "deep": "nvidia/nemotron-3-ultra-550b-a55b:free",
        },
    ),
    ProviderSpec(
        name="gemini",
        env_key="GEMINI_API_KEY",
        base_url="https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        default_model="gemini-2.5-flash",
        api_style="gemini",
        tier_models={
            "fast": "gemini-2.5-flash",
            "balanced": "gemini-2.5-flash",
            "deep": "gemini-2.5-flash",
        },
    ),
)


def _active_cascade(base_cascade: tuple[ProviderSpec, ...] = DEFAULT_CASCADE) -> list[ProviderSpec]:
    """Return default $0 Free-API cascade plus optional opt-in CUSTOM_OPENAI_BASE_URL if set."""
    items = list(base_cascade)
    custom_url = os.environ.get("CUSTOM_OPENAI_BASE_URL", "").strip()
    if custom_url:
        custom_model = os.environ.get("CUSTOM_OPENAI_MODEL", "").strip() or "default"
        items.append(
            ProviderSpec(
                name="custom-openai",
                env_key="CUSTOM_OPENAI_API_KEY",
                base_url=custom_url,
                default_model=custom_model,
                api_style="openai",
                requires_key=False,
            )
        )
    return items


def strip_think_tags(text: str) -> str:
    """Remove <think>...</think> chain-of-thought wrappers emitted by reasoning models."""
    cleaned = _THINK_BLOCK_RE.sub("", text or "")
    if "</think>" in cleaned:
        cleaned = cleaned.rsplit("</think>", 1)[-1]
    return cleaned.strip()


def extract_json_object(text: str) -> Any | None:
    """Extract first valid JSON object or array from model output (raw, fenced, or embedded)."""
    t = strip_think_tags(text)
    if not t:
        return None
    try:
        return json.loads(t)
    except ValueError:
        pass
    m_fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", t, re.IGNORECASE)
    if m_fence:
        try:
            return json.loads(m_fence.group(1).strip())
        except ValueError:
            pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start = t.find(opener)
        if start < 0:
            continue
        depth = 0
        in_str = False
        esc = False
        for idx in range(start, len(t)):
            ch = t[idx]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(t[start : idx + 1])
                    except ValueError:
                        break
    return None


def inspect_providers(
    cascade: tuple[ProviderSpec, ...] = DEFAULT_CASCADE,
    *,
    tier: str = "balanced",
) -> list[dict[str, Any]]:
    """Inspect configured providers without ever exposing secret values."""
    eff_tier = tier if tier in VALID_TIERS else "balanced"
    now = time.monotonic()
    rows: list[dict[str, Any]] = []
    for spec in _active_cascade(cascade):
        raw_env = os.environ.get(spec.env_key, "").strip()
        configured = bool(raw_env) if spec.requires_key else True
        cd_rem = max(0.0, _COOLDOWN_UNTIL.get(spec.name, 0.0) - now)
        rows.append({
            "provider": spec.name,
            "env_var": spec.env_key,
            "configured": configured,
            "tier": eff_tier,
            "default_model": spec.model_for_tier(eff_tier),
            "api_style": spec.api_style,
            "zdr_capable": spec.zdr_capable,
            "cooldown_remaining_sec": round(cd_rem, 1),
        })
    return rows


def _call_openai_compat(
    spec: ProviderSpec,
    api_key: str,
    prompt: str,
    *,
    system: str,
    model: str,
    json_mode: bool,
    timeout: float,
    max_tokens: int,
) -> dict[str, Any]:
    messages: list[dict[str, str]] = []
    if system.strip():
        messages.append({"role": "system", "content": system.strip()})
    messages.append({"role": "user", "content": prompt})

    body: dict[str, Any] = {
        "model": model or spec.default_model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max(64, int(max_tokens)),
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        spec.base_url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 (HTTPS provider URLs)
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    choices = data.get("choices") or []
    raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""
    clean_text = strip_think_tags(raw_text)
    return {
        "ok": True,
        "provider": spec.name,
        "model": model or spec.default_model,
        "zdr_capable": spec.zdr_capable,
        "text": clean_text,
        "json": extract_json_object(clean_text) if json_mode else None,
    }


def _call_gemini(
    spec: ProviderSpec,
    api_key: str,
    prompt: str,
    *,
    system: str,
    model: str,
    json_mode: bool,
    timeout: float,
    max_tokens: int,
) -> dict[str, Any]:
    chosen_model = model or spec.default_model
    url = spec.base_url.format(model=chosen_model)
    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": max(64, int(max_tokens))},
    }
    if system.strip():
        payload["systemInstruction"] = {"parts": [{"text": system.strip()}]}
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
        "User-Agent": USER_AGENT,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 (HTTPS Gemini endpoint)
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    cands = data.get("candidates") or []
    parts = (((cands[0] or {}).get("content") or {}).get("parts") or []) if cands else []
    raw_text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
    clean_text = strip_think_tags(raw_text)
    return {
        "ok": True,
        "provider": spec.name,
        "model": chosen_model,
        "zdr_capable": spec.zdr_capable,
        "text": clean_text,
        "json": extract_json_object(clean_text) if json_mode else None,
    }


def ask_cascade(
    prompt: str,
    *,
    system: str = "",
    tier: str = "balanced",
    provider_filter: str = "",
    model_override: str = "",
    json_mode: bool = False,
    max_tokens: int = 1024,
    timeout: float = 30.0,
    cooldown_sec: float = 60.0,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Route a prompt through configured $0 free-tier providers with automatic failover."""
    t0 = time.perf_counter()
    eff_tier = tier if tier in VALID_TIERS else "balanced"
    selected = [
        spec
        for spec in _active_cascade()
        if not provider_filter or spec.name == provider_filter.strip().lower()
    ]
    if dry_run:
        plan = [
            {
                "provider": s.name,
                "tier": eff_tier,
                "model": model_override or s.model_for_tier(eff_tier),
                "ready": bool(os.environ.get(s.env_key, "").strip()) if s.requires_key else True,
                "zdr_capable": s.zdr_capable,
            }
            for s in selected
        ]
        return {
            "ok": True,
            "dry_run": True,
            "tier": eff_tier,
            "prompt_chars": len(prompt),
            "json_mode": json_mode,
            "cascade_plan": plan,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    eff_system = system.strip()
    if json_mode and "json" not in eff_system.lower():
        eff_system = (eff_system + "\nRespond with ONLY one valid JSON object and no markdown prose.").strip()

    now = time.monotonic()
    errors: list[dict[str, str]] = []
    for spec in selected:
        if _COOLDOWN_UNTIL.get(spec.name, 0.0) > now:
            errors.append({"provider": spec.name, "error": "circuit_breaker_cooldown"})
            continue
        api_key = os.environ.get(spec.env_key, "").strip()
        if spec.requires_key and not api_key:
            errors.append({"provider": spec.name, "error": f"{spec.env_key} not set"})
            continue
        chosen_model = model_override or spec.model_for_tier(eff_tier)
        try:
            if spec.api_style == "gemini":
                res = _call_gemini(
                    spec,
                    api_key,
                    prompt,
                    system=eff_system,
                    model=chosen_model,
                    json_mode=json_mode,
                    timeout=timeout,
                    max_tokens=max_tokens,
                )
            else:
                res = _call_openai_compat(
                    spec,
                    api_key,
                    prompt,
                    system=eff_system,
                    model=chosen_model,
                    json_mode=json_mode,
                    timeout=timeout,
                    max_tokens=max_tokens,
                )
            res["tier"] = eff_tier
            res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            res["failover_errors"] = errors
            return res
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError) as exc:
            if cooldown_sec > 0:
                _COOLDOWN_UNTIL[spec.name] = time.monotonic() + float(cooldown_sec)
            errors.append({"provider": spec.name, "error": str(exc)[:180]})

    return {
        "ok": False,
        "tier": eff_tier,
        "error": "All configured free-API providers failed or had no credentials.",
        "failover_errors": errors,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def decide_systemone_free(
    state_payload: dict[str, Any] | str,
    questions: dict[str, dict[str, Any]],
    *,
    dry_run: bool = False,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Zero-VRAM $0 Free-API calibrated System-1 JSON router (replaces retired local OpenDecider)."""
    state_str = (
        state_payload[:3000]
        if isinstance(state_payload, str)
        else json.dumps(state_payload, ensure_ascii=False)[:3000]
    )
    sys_prompt = (
        "You are a calibrated System-1 decision router. For each question key, select the best "
        'option key and probability (0.50-0.99). Output ONLY valid JSON: '
        '{"answers": {"<key>": {"choice": "<option>", "probability": 0.90, "reason": "<brief>"}}}.'
    )
    user_prompt = (
        f"State:\n{state_str}\n\n"
        f"Questions:\n{json.dumps(questions, ensure_ascii=False)}\n\n"
        "Return ONLY the JSON object:"
    )
    return ask_cascade(
        user_prompt,
        system=sys_prompt,
        tier="fast",
        json_mode=True,
        max_tokens=700,
        timeout=timeout,
        dry_run=dry_run,
    )


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Zero-VRAM Multi-Provider $0 Free-API Cascade Client (pure stdlib, v3.4.0)."
    )
    ap.add_argument("--status", action="store_true", help="Show configured providers without printing keys.")
    ap.add_argument("--ask", default="", help="Prompt text to send through the cascade.")
    ap.add_argument("--system", default="", help="Optional system instruction.")
    ap.add_argument("--tier", default="balanced", choices=VALID_TIERS, help="Model tier (fast|balanced|deep).")
    ap.add_argument(
        "--provider",
        default="",
        help="Pin to a single provider (groq|cerebras|openrouter|gemini|custom-openai).",
    )
    ap.add_argument("--model", default="", help="Optional model name override.")
    ap.add_argument("--json-mode", action="store_true", help="Request strict JSON output and parse into `json`.")
    ap.add_argument("--max-tokens", type=int, default=1024, help="Maximum completion tokens.")
    ap.add_argument("--timeout", type=float, default=30.0, help="Per-provider HTTP timeout seconds.")
    ap.add_argument("--dry-run", action="store_true", help="Return planned cascade route without network calls.")
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
    args = build_parser().parse_args(argv)
    if args.status or not args.ask:
        print(
            json.dumps(
                {
                    "ok": True,
                    "version": "3.4.0",
                    "architecture": "zero-vram-free-api-cascade",
                    "tier": args.tier,
                    "providers": inspect_providers(tier=args.tier),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    res = ask_cascade(
        args.ask,
        system=args.system,
        tier=args.tier,
        provider_filter=args.provider,
        model_override=args.model,
        json_mode=bool(args.json_mode),
        max_tokens=int(args.max_tokens),
        timeout=float(args.timeout),
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
