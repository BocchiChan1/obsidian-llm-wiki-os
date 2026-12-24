#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-VRAM Multi-Provider Free-API Cascade Client (Pure Python Stdlib).

# NEW_TOOL_JUSTIFIED: Universal zero-dependency LLM cascade router (Groq -> Cerebras -> OpenRouter -> Gemini -> Local Ollama) with circuit-breaker failover, JSON mode, and dry-run health inspection using standard environment variables (zero hardcoded secrets).

Usage:
  python -B -X utf8 ,.code-harness.free-api-cascade.py --status
  python -B -X utf8 ,.code-harness.free-api-cascade.py --ask "Summarize this architecture" --dry-run
  python -B -X utf8 ,.code-harness.free-api-cascade.py --ask "Return JSON keys" --json-mode
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    env_key: str
    base_url: str
    default_model: str
    api_style: str  # "openai" | "gemini"
    requires_key: bool = True


DEFAULT_CASCADE: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        name="groq",
        env_key="GROQ_API_KEY",
        base_url="https://api.groq.com/openai/v1/chat/completions",
        default_model="openai/gpt-oss-20b",
        api_style="openai",
    ),
    ProviderSpec(
        name="cerebras",
        env_key="CEREBRAS_API_KEY",
        base_url="https://api.cerebras.ai/v1/chat/completions",
        default_model="llama-3.3-70b",
        api_style="openai",
    ),
    ProviderSpec(
        name="openrouter",
        env_key="OPENROUTER_API_KEY",
        base_url="https://openrouter.ai/api/v1/chat/completions",
        default_model="google/gemma-3-27b-it:free",
        api_style="openai",
    ),
    ProviderSpec(
        name="gemini",
        env_key="GEMINI_API_KEY",
        base_url="https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        default_model="gemini-2.5-flash",
        api_style="gemini",
    ),
    ProviderSpec(
        name="ollama-local",
        env_key="OLLAMA_BASE_URL",
        base_url="http://127.0.0.1:11434/v1/chat/completions",
        default_model="qwen2.5:7b",
        api_style="openai",
        requires_key=False,
    ),
)


def inspect_providers(cascade: tuple[ProviderSpec, ...] = DEFAULT_CASCADE) -> list[dict[str, Any]]:
    """Inspect configured providers without ever exposing secret values."""
    rows: list[dict[str, Any]] = []
    for spec in cascade:
        raw_env = os.environ.get(spec.env_key, "").strip()
        configured = bool(raw_env) if spec.requires_key else True
        rows.append({
            "provider": spec.name,
            "env_var": spec.env_key,
            "configured": configured,
            "default_model": spec.default_model,
            "api_style": spec.api_style,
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
) -> dict[str, Any]:
    url = spec.base_url
    if spec.name == "ollama-local":
        custom_base = os.environ.get("OLLAMA_BASE_URL", "").strip().rstrip("/")
        if custom_base:
            url = custom_base + "/v1/chat/completions"

    messages: list[dict[str, str]] = []
    if system.strip():
        messages.append({"role": "system", "content": system.strip()})
    messages.append({"role": "user", "content": prompt})

    body: dict[str, Any] = {
        "model": model or spec.default_model,
        "messages": messages,
        "temperature": 0.2,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    headers = {"Content-Type": "application/json", "User-Agent": "obsidian-llm-wiki-os/3.3.0"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    choices = data.get("choices") or []
    text = str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""
    return {"ok": True, "provider": spec.name, "model": model or spec.default_model, "text": text}


def _call_gemini(
    spec: ProviderSpec,
    api_key: str,
    prompt: str,
    *,
    system: str,
    model: str,
    json_mode: bool,
    timeout: float,
) -> dict[str, Any]:
    chosen_model = model or spec.default_model
    url = spec.base_url.format(model=chosen_model)
    payload: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    if system.strip():
        payload["systemInstruction"] = {"parts": [{"text": system.strip()}]}
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
        "User-Agent": "obsidian-llm-wiki-os/3.3.0",
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    cands = data.get("candidates") or []
    parts = (((cands[0] or {}).get("content") or {}).get("parts") or []) if cands else []
    text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
    return {"ok": True, "provider": spec.name, "model": chosen_model, "text": text}


def ask_cascade(
    prompt: str,
    *,
    system: str = "",
    provider_filter: str = "",
    model_override: str = "",
    json_mode: bool = False,
    timeout: float = 30.0,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Route a prompt through configured free-tier providers with automatic failover."""
    t0 = time.perf_counter()
    selected = [
        spec
        for spec in DEFAULT_CASCADE
        if not provider_filter or spec.name == provider_filter.strip().lower()
    ]
    if dry_run:
        plan = [
            {
                "provider": s.name,
                "model": model_override or s.default_model,
                "ready": bool(os.environ.get(s.env_key, "").strip()) if s.requires_key else True,
            }
            for s in selected
        ]
        return {
            "ok": True,
            "dry_run": True,
            "prompt_chars": len(prompt),
            "json_mode": json_mode,
            "cascade_plan": plan,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    errors: list[dict[str, str]] = []
    for spec in selected:
        api_key = os.environ.get(spec.env_key, "").strip()
        if spec.requires_key and not api_key:
            errors.append({"provider": spec.name, "error": f"{spec.env_key} not set"})
            continue
        try:
            if spec.api_style == "gemini":
                res = _call_gemini(spec, api_key, prompt, system=system, model=model_override, json_mode=json_mode, timeout=timeout)
            else:
                res = _call_openai_compat(spec, api_key, prompt, system=system, model=model_override, json_mode=json_mode, timeout=timeout)
            res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            res["failover_errors"] = errors
            return res
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError) as exc:
            errors.append({"provider": spec.name, "error": str(exc)[:180]})

    return {
        "ok": False,
        "error": "All configured providers failed or had no credentials.",
        "failover_errors": errors,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Zero-VRAM Multi-Provider Free-API Cascade Client (pure stdlib).")
    ap.add_argument("--status", action="store_true", help="Show configured providers without printing keys.")
    ap.add_argument("--ask", default="", help="Prompt text to send through the cascade.")
    ap.add_argument("--system", default="", help="Optional system instruction.")
    ap.add_argument("--provider", default="", help="Pin to a single provider (groq|cerebras|openrouter|gemini|ollama-local).")
    ap.add_argument("--model", default="", help="Optional model name override.")
    ap.add_argument("--json-mode", action="store_true", help="Request strict JSON output.")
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
        print(json.dumps({"ok": True, "providers": inspect_providers()}, ensure_ascii=False, indent=2))
        return 0
    res = ask_cascade(
        args.ask,
        system=args.system,
        provider_filter=args.provider,
        model_override=args.model,
        json_mode=bool(args.json_mode),
        timeout=float(args.timeout),
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
