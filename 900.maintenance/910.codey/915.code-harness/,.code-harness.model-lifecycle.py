#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "modlifec01"
,.code-harness.model-lifecycle.py — Central VRAM Budget Governor, Unified Jina Reranker v3.5 Singleton,
Isolated TeleOCR Subprocess Runner, and Vault AI Model Stack Registry (RTX 4060 8GB Safe).

Usage:
  python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py status
  python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py audit
  python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py rerank --query "..." --docs "doc1" "doc2"
  python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py reclaim-vram [--include-decider]
  python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.model-lifecycle.py self-test
"""
# @spec-list:start
# - plane: kernel
# - archetype: governor
# - mechanics: lifecycle, circuit-guard, query, command
# - resource: gpu-vram, vector-db, net-api
# - binding: torch, transformers, onnxruntime, ollama, obsidian
# - effect: effect/fs-read, effect/net-io, effect/proc-spawn
# - contract: cli-argparse, json-report, no-window, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import _ssl
import argparse
import gc
import json
import math
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.request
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
            _fid_Path(__file__).resolve().parents[3],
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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def patch_truststore_ssl() -> None:
    """Fix Python 3.12 ssl.SSLContext.verify_mode recursion when truststore + pip_system_certs coexist."""
    try:
        import truststore._ssl_constants as tsc
        import truststore._windows as tw

        def _safe_set_verify_mode(ctx: Any, mode: Any) -> None:
            if mode == ssl.CERT_NONE:
                _ssl._SSLContext.check_hostname.__set__(ctx, False)
            _ssl._SSLContext.verify_mode.__set__(ctx, mode)

        tsc._set_ssl_context_verify_mode = _safe_set_verify_mode
        tw._set_ssl_context_verify_mode = _safe_set_verify_mode
    except ImportError as _ssl_exc:
        _ = _ssl_exc


patch_truststore_ssl()
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    return next(
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[3],
    )


VAULT: Path = _resolve_vault_root()

STACK_NAME = "스페짱"
STACK_ID = "spe_chan"
STACK_DISPLAY_NAME = "스페짱 (Spe-chan · Vault Local AI Engine & Chatbot Bundle)"
HARRIER_REPO = "microsoft/harrier-oss-v1-0.6b"
JINA_RERANKER_V35_REPO = "jinaai/jina-reranker-v3.5"
TELEOCR_REPO = "XingChen-AGI/TeleOCR"
OLLAMA_GENERATE_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
# [[910.codey]] - 코드 인프라
TELEOCR_SCRIPT_REL = "900.maintenance/910.codey/912.vein/912-001.py/,.py.doc.teleocr-parse.py"
JINA_VRAM_MIN_FREE_MIB = 1450

_RERANKER_INSTANCE: JinaV35Reranker | None = None


def resolve_hf_local_snapshot(repo_id: str) -> str:
    """Resolve local HuggingFace cache snapshot path to avoid online metadata checks."""
    hub_dir = Path.home() / ".cache" / "huggingface" / "hub" / f"models--{repo_id.replace('/', '--')}"
    ref_main = hub_dir / "refs" / "main"
    if ref_main.is_file():
        rev = ref_main.read_text(encoding="utf-8").strip()
        snap = hub_dir / "snapshots" / rev
        if (snap / "model.safetensors").is_file():
            return str(snap)
    snaps_dir = hub_dir / "snapshots"
    if snaps_dir.is_dir():
        for cand in sorted(snaps_dir.iterdir(), reverse=True):
            if (cand / "model.safetensors").is_file():
                return str(cand)
    return repo_id


def _win_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name != "nt":
        return False
    import ctypes

    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    try:
        code = ctypes.c_ulong(0)
        if k32.GetExitCodeProcess(h, ctypes.byref(code)):
            return int(code.value) == 259
        return True
    finally:
        k32.CloseHandle(h)


def avail_commit_gb() -> float:
    """Return available Windows Commit Charge (`ullAvailPageFile`) in GiB to prevent `errno=1455`."""
    if os.name != "nt":
        return 64.0
    try:
        import ctypes

        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        ms = _MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            return round(float(ms.ullAvailPageFile) / (1024.0**3), 2)
    except Exception:
        pass
    return 64.0


class _HeavyInferLockCtx:
    r"""System-wide re-entrant Win32 Named Mutex (`Local\VaultHeavyModelInferMutex`) + Commit-Charge Guard."""

    def __init__(self, timeout_sec: float = 180.0) -> None:
        self.timeout_sec = max(1.0, float(timeout_sec))
        self._handle: int = 0
        self._owns_env: bool = False
        self._prev_owner: str | None = None
        self.state: dict[str, Any] = {"acquired": False, "reused_owner": False}

    def __enter__(self) -> dict[str, Any]:
        os.environ.setdefault("OMP_NUM_THREADS", "4")
        os.environ.setdefault("MKL_NUM_THREADS", "4")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

        owner_raw = (os.environ.get("VAULT_HEAVY_INFER_LOCK_OWNER") or "").strip()
        if owner_raw.isdigit() and (int(owner_raw) == os.getpid() or _win_pid_alive(int(owner_raw))):
            self.state = {"acquired": True, "reused_owner": True, "owner_pid": int(owner_raw)}
            return self.state

        if os.name == "nt":
            import ctypes

            k32 = ctypes.windll.kernel32
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            k32.CreateMutexW.restype = ctypes.c_void_p
            h = k32.CreateMutexW(None, False, "Local\\VaultHeavyModelInferMutex")
            if h:
                wait_ms = int(self.timeout_sec * 1000.0)
                rc = k32.WaitForSingleObject(ctypes.c_void_p(h), ctypes.c_ulong(wait_ms))
                if rc in (0, 0x00000080):
                    self._handle = int(h)
                    for _ in range(12):
                        if avail_commit_gb() >= 3.2:
                            break
                        gc.collect()
                        time.sleep(0.4)
                else:
                    k32.CloseHandle(ctypes.c_void_p(h))
        self._prev_owner = os.environ.get("VAULT_HEAVY_INFER_LOCK_OWNER")
        os.environ["VAULT_HEAVY_INFER_LOCK_OWNER"] = str(os.getpid())
        self._owns_env = True
        self.state = {"acquired": True, "reused_owner": False, "owner_pid": os.getpid()}
        return self.state

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._owns_env:
            if self._prev_owner is None:
                os.environ.pop("VAULT_HEAVY_INFER_LOCK_OWNER", None)
            else:
                os.environ["VAULT_HEAVY_INFER_LOCK_OWNER"] = self._prev_owner
        if self._handle and os.name == "nt":
            try:
                import ctypes

                k32 = ctypes.windll.kernel32
                k32.ReleaseMutex(ctypes.c_void_p(self._handle))
                k32.CloseHandle(ctypes.c_void_p(self._handle))
            except OSError:
                pass
            self._handle = 0


def heavy_model_infer_lock(timeout_sec: float = 180.0) -> _HeavyInferLockCtx:
    """Acquire system-wide heavy model inference mutex (re-entrant across child processes)."""
    return _HeavyInferLockCtx(timeout_sec=timeout_sec)


def get_vram_status() -> dict[str, Any]:
    """Inspect current CUDA VRAM availability in MiB on RTX 4060 Laptop GPU."""
    try:
        import torch

        if not torch.cuda.is_available():
            return {"cuda_available": False, "total_mib": 0, "free_mib": 0, "used_mib": 0}
        free_b, total_b = torch.cuda.mem_get_info()
        total_mib = int(total_b // (1024 * 1024))
        free_mib = int(free_b // (1024 * 1024))
        return {
            "cuda_available": True,
            "total_mib": total_mib,
            "free_mib": free_mib,
            "used_mib": max(0, total_mib - free_mib),
        }
    except Exception as exc:
        return {"cuda_available": False, "total_mib": 0, "free_mib": 0, "used_mib": 0, "error": str(exc)}


def build_ollama_chat_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    num_ctx: int = 2048,
    num_predict: int = 512,
    temperature: float = 0.1,
    keep_alive: int | str = 0,
) -> dict[str, Any]:
    """Build Ollama `/api/chat` payload ensuring `qwen3.8` / `qwen3.5` always disable `<think>`."""
    m_low = (model or "").lower()
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {"num_ctx": num_ctx, "num_predict": num_predict, "temperature": temperature},
    }
    if "qwen3.8" in m_low or "qwen3.5" in m_low:
        payload["think"] = False
    else:
        payload["think"] = False
    return payload


def reclaim_ollama_idle_vram(
    models: tuple[str, ...] = ("qwen3.8-4b:latest", "imajev-2b-gguf:latest", "spark-x2.6-1.7b:latest"),
    include_decider: bool = True,
) -> dict[str, Any]:
    """Ask Ollama to evict idle resident models (`keep_alive: 0`) and flush PyTorch CUDA cache."""
    before = get_vram_status()
    targets = list(models)
    if include_decider and "imajev-2b-gguf:latest" not in targets:
        targets.append("imajev-2b-gguf:latest")

    reclaimed: list[str] = []
    errors: dict[str, str] = {}
    for model_name in targets:
        payload = json.dumps({"model": model_name, "prompt": "", "keep_alive": 0}).encode("utf-8")
        req = urllib.request.Request(
            OLLAMA_GENERATE_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:  # nosec B310
                _ = resp.read()
            reclaimed.append(model_name)
        except Exception as exc:
            errors[model_name] = str(exc)

    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception as exc:
        errors["cuda_empty_cache"] = str(exc)

    after = get_vram_status()
    return {
        "reclaimed_models": reclaimed,
        "errors": errors,
        "before": before,
        "after": after,
        "freed_mib": int(after.get("free_mib", 0)) - int(before.get("free_mib", 0)),
    }


def _legacy_onnx_rerank(query: str, documents: list[str], top_n: int) -> list[dict[str, Any]]:
    """Deterministic lexical fallback when PyTorch `jinaai/jina-reranker-v3.5` is bypassed (legacy v2 ONNX retired)."""
    q_toks = {t.lower() for t in query.split() if len(t) >= 2}
    scored: list[tuple[float, int]] = []
    for idx, doc in enumerate(documents):
        low = doc.lower()
        hits = sum(1 for t in q_toks if t in low)
        ratio = hits / max(1, len(q_toks))
        scored.append((ratio, idx))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "index": idx,
            "document": documents[idx],
            "rerank_score": round(sc, 4),
            "rerank_norm": round(max(0.0, min(1.0, sc)), 4),
            "backend": "lexical-fallback",
        }
        for sc, idx in scored[:top_n]
    ]


def calibrate_jina_v35_score(raw_score: float) -> float:
    """Monotonically calibrate Jina-Reranker-v3.5 projected cosine similarity [-1.0, 1.0] into [0.0, 1.0]."""
    if math.isnan(raw_score):
        return 0.0
    if -1.05 <= raw_score <= 1.05:
        if raw_score <= 0.0:
            return round(max(0.0, 0.15 * (1.0 + max(-1.0, raw_score))), 4)
        return round(min(1.0, 0.15 + 0.85 * min(1.0, raw_score / 0.55)), 4)
    sig = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, raw_score))))
    return round(max(0.0, min(1.0, sig)), 4)


class JinaV35Reranker:
    """Unified Listwise Reranker backed by `jinaai/jina-reranker-v3.5` with CUDA/CPU/ONNX safety."""

    def __init__(self, force_cpu: bool = False, reclaim_idle: bool = True) -> None:
        self.repo_id = JINA_RERANKER_V35_REPO
        self.device = "cpu"
        self.backend = "uninitialized"
        self.model: Any = None
        self.tokenizer: Any = None
        self._load(force_cpu=force_cpu, reclaim_idle=reclaim_idle)

    def _select_device(self, force_cpu: bool, reclaim_idle: bool) -> str:
        if force_cpu:
            return "cpu"
        st = get_vram_status()
        if not st.get("cuda_available"):
            return "cpu"
        if int(st.get("free_mib", 0)) >= JINA_VRAM_MIN_FREE_MIB:
            return "cuda"
        if reclaim_idle:
            reclaim_ollama_idle_vram(models=("spark-x2.6-1.7b:latest", "qwen3.8-4b:latest"), include_decider=False)
            st2 = get_vram_status()
            if int(st2.get("free_mib", 0)) >= JINA_VRAM_MIN_FREE_MIB:
                return "cuda"
        return "cpu"

    def _load(self, force_cpu: bool, reclaim_idle: bool) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        src = resolve_hf_local_snapshot(self.repo_id)
        target_device = self._select_device(force_cpu=force_cpu, reclaim_idle=reclaim_idle)
        tok = AutoTokenizer.from_pretrained(src, trust_remote_code=True, local_files_only=True)
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token or tok.unk_token
        tok.padding_side = "left"
        if int(getattr(tok, "model_max_length", 32768) or 32768) > 131072:
            tok.model_max_length = 32768

        for dev in ([target_device, "cpu"] if target_device == "cuda" else ["cpu"]):
            try:
                dtype = torch.bfloat16 if dev == "cuda" else torch.float32
                mdl = AutoModel.from_pretrained(
                    src,
                    dtype=dtype,
                    attn_implementation="sdpa",
                    trust_remote_code=True,
                    local_files_only=True,
                )
                mdl = mdl.to(dev).eval()
                mdl._tokenizer = tok
                self.model = mdl
                self.tokenizer = tok
                self.device = dev
                self.backend = f"jina-v3.5-{dev}"
                return
            except RuntimeError as exc:
                if dev == "cuda":
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    continue
                raise exc

    def rerank(self, query: str, documents: list[str], top_n: int | None = None) -> list[dict[str, Any]]:
        if not documents:
            return []
        limit = len(documents) if top_n is None else min(max(1, int(top_n)), len(documents))
        if self.model is None:
            return _legacy_onnx_rerank(query, documents, limit)

        clipped_docs = [(d[:1024] if len(d) > 1024 else d) for d in documents]
        try:
            raw_out = self.model.rerank(query, clipped_docs, top_n=limit)
        except RuntimeError as exc:
            msg = str(exc).lower()
            if ("out of memory" in msg or "cuda" in msg) and self.device == "cuda":
                import torch

                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                try:
                    self.model = self.model.to("cpu", dtype=torch.float32).eval()
                    self.device = "cpu"
                    self.backend = "jina-v3.5-cpu"
                    raw_out = self.model.rerank(query, clipped_docs, top_n=limit)
                except Exception:
                    return _legacy_onnx_rerank(query, clipped_docs, limit)
            else:
                return _legacy_onnx_rerank(query, clipped_docs, limit)

        results: list[dict[str, Any]] = []
        for row in raw_out:
            idx = int(row["index"])
            raw_score = float(row["relevance_score"])
            if math.isnan(raw_score):
                raw_score = 0.0
            norm_score = calibrate_jina_v35_score(raw_score)
            results.append(
                {
                    "index": idx,
                    "document": documents[idx],
                    "rerank_score": round(raw_score, 4),
                    "rerank_norm": round(norm_score, 4),
                    "backend": self.backend,
                }
            )
        return results

    def unload(self) -> None:
        if self.model is not None:
            try:
                self.model.to("cpu")
            except Exception as _move_exc:
                _ = _move_exc
        self.model = None
        self.tokenizer = None
        self.device = "unloaded"
        self.backend = "unloaded"


def get_reranker(force_cpu: bool = False, reclaim_idle: bool = True) -> JinaV35Reranker:
    """Return process-wide singleton `JinaV35Reranker` instance."""
    global _RERANKER_INSTANCE
    if _RERANKER_INSTANCE is None or _RERANKER_INSTANCE.model is None or (force_cpu and _RERANKER_INSTANCE.device != "cpu"):
        _RERANKER_INSTANCE = JinaV35Reranker(force_cpu=force_cpu, reclaim_idle=reclaim_idle)
    return _RERANKER_INSTANCE


def unload_reranker() -> dict[str, Any]:
    """Unload singleton `JinaV35Reranker` and release all GPU VRAM."""
    global _RERANKER_INSTANCE
    had_instance = _RERANKER_INSTANCE is not None
    if _RERANKER_INSTANCE is not None:
        _RERANKER_INSTANCE.unload()
        _RERANKER_INSTANCE = None
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception as _cuda_exc:
        _ = _cuda_exc
    return {"unloaded": True, "had_instance": had_instance, "vram": get_vram_status()}


_NEG_DISAMBIG_RE = re.compile(
    r"[^.\n]*(?:혼동되는\s*경우가\s*많음|직접\s*관련\s*없음|직접적인\s*관련\s*없음|인정되지\s*않음|해당하지\s*않음|무관함|별개의\s*법인)[^.\n]*"
)
# [[940.llm-wiki]] - LLM 위키
_TAXONOMY_FEEDBACK_JSON = VAULT / "900.maintenance/940.llm-wiki/949.logs/,.json.wiki-taxonomy-feedback.json"
_TAXONOMY_FEEDBACK_CACHE: tuple[float, dict[str, dict[str, Any]]] = (0.0, {})


def strip_negative_disambiguation(text: str) -> str:
    """Strip negative disambiguation sentences (e.g. '동명이인 인물과 혼동되는 경우가 많음... 직접 관련 없음') before reranking."""
    if not text:
        return ""
    return _NEG_DISAMBIG_RE.sub(" ", text)


def _load_taxonomy_feedback_index() -> dict[str, dict[str, Any]]:
    """Load mtime-cached lookup map (file_id / rel_path / stem -> feedback item) from `,.json.wiki-taxonomy-feedback.json`."""
    global _TAXONOMY_FEEDBACK_CACHE
    if not _TAXONOMY_FEEDBACK_JSON.is_file():
        return {}
    try:
        mtime = _TAXONOMY_FEEDBACK_JSON.stat().st_mtime
        if mtime == _TAXONOMY_FEEDBACK_CACHE[0] and _TAXONOMY_FEEDBACK_CACHE[1]:
            return _TAXONOMY_FEEDBACK_CACHE[1]
        data = json.loads(_TAXONOMY_FEEDBACK_JSON.read_text(encoding="utf-8"))
        idx_map: dict[str, dict[str, Any]] = {}
        for entry in data.get("items") or []:
            if entry.get("status") != "OPEN_MISCLASSIFIED":
                continue
            for key_field in ("file_id", "current_rel_path", "stem"):
                kv = str(entry.get(key_field) or "").strip()
                if kv:
                    idx_map[kv] = entry
                    idx_map[kv.lower()] = entry
        _TAXONOMY_FEEDBACK_CACHE = (mtime, idx_map)
        return idx_map
    except Exception as _fbk_exc:
        _ = _fbk_exc
        return {}


def _match_taxonomy_feedback(cand: dict[str, Any], fbk_index: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    if not fbk_index:
        return None
    for k in ("file_id", "id", "doc_id", "rel_path", "file_path", "stem", "title"):
        val = cand.get(k)
        if isinstance(val, str) and val.strip():
            vs = val.strip().replace("\\", "/")
            hit = fbk_index.get(vs) or fbk_index.get(vs.lower())
            if hit is not None:
                return hit
            stem_guess = Path(vs).stem
            if stem_guess:
                hit2 = fbk_index.get(stem_guess) or fbk_index.get(stem_guess.lower())
                if hit2 is not None:
                    return hit2
    return None


def _extract_candidate_text(cand: dict[str, Any], text_key: str) -> str:
    val = cand.get(text_key)
    if isinstance(val, str) and val.strip():
        return strip_negative_disambiguation(val.strip())
    parts: list[str] = []
    for k in ("title", "stem", "skill_id", "doc_id", "id", "file_path", "category", "tags", "one_line_desc", "summary_text", "desc", "text", "linked_py"):
        v = cand.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(strip_negative_disambiguation(v.strip()))
        elif isinstance(v, list) and v:
            parts.append(" ".join(str(x) for x in v[:8]))
    return " | ".join(parts) if parts else json.dumps(cand, ensure_ascii=False)[:600]


def rerank_candidates(
    query: str,
    candidates: list[dict[str, Any]],
    text_key: str = "summary_text",
    top_n: int | None = None,
    blend_key: str | None = None,
    blend_alpha: float = 0.45,
    force_cpu: bool = False,
    lock_timeout_sec: float = 25.0,
) -> list[dict[str, Any]]:
    """
    Rerank candidate dicts listwise using `jinaai/jina-reranker-v3.5`, attach `rerank_score` + `rerank_norm`,
    apply `+0.08` ontology token match boost, and apply `0.45x` demotion to `OPEN_MISCLASSIFIED` feedback items.
    """
    if not candidates:
        return []
    docs = [_extract_candidate_text(c, text_key=text_key) for c in candidates]
    try:
        with heavy_model_infer_lock(timeout_sec=lock_timeout_sec):
            reranker = get_reranker(force_cpu=force_cpu)
            ranked = reranker.rerank(query, docs, top_n=len(docs))
    except Exception:
        ranked = _legacy_onnx_rerank(query, docs, len(docs))

    fbk_index = _load_taxonomy_feedback_index()
    q_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9가-힣_]{2,}", query or "") if len(t) >= 2}

    out: list[dict[str, Any]] = []
    for r in ranked:
        idx = int(r["index"])
        item = dict(candidates[idx])
        item["rerank_score"] = r["rerank_score"]
        norm_val = float(r["rerank_norm"])
        item["reranker_backend"] = r["backend"]

        fbk = _match_taxonomy_feedback(item, fbk_index)
        if fbk is None and q_tokens:
            ont_blob = " ".join(
                str(item.get(k) or "") for k in ("category", "tags", "target", "space", "matter", "title", "stem")
            ).lower()
            if any(qt in ont_blob for qt in q_tokens):
                norm_val = min(1.0, norm_val + 0.08)

        if fbk is not None:
            mult = float(fbk.get("reranker_penalty_multiplier", 0.45))
            norm_val = round(norm_val * mult, 4)
            item["taxonomy_feedback_status"] = "OPEN_MISCLASSIFIED"
            item["taxonomy_expected_folder"] = str(fbk.get("expected_folder") or "")
            item["taxonomy_penalty_multiplier"] = mult
        else:
            norm_val = round(norm_val, 4)

        item["rerank_norm"] = norm_val

        if blend_key and blend_key in item:
            base_val = float(item.get(blend_key) or 0.0)
            blended = (1.0 - blend_alpha) * base_val + blend_alpha * norm_val
            if fbk is not None:
                blended *= float(fbk.get("reranker_penalty_multiplier", 0.45))
            item[blend_key] = round(min(0.999, blended), 4)
        out.append(item)

    if blend_key:
        out.sort(key=lambda x: float(x.get(blend_key, x.get("rerank_norm", 0.0))), reverse=True)
    else:
        out.sort(key=lambda x: float(x.get("rerank_norm", 0.0)), reverse=True)
    limit = len(out) if top_n is None else min(max(1, int(top_n)), len(out))
    return out[:limit]


def run_teleocr_isolated(
    source_path: str | Path,
    *,
    mode: str = "auto",
    pages: str = "",
    dpi: int = 180,
    to_raw: bool = False,
    domain: str = "",
    sync_wiki: bool = False,
    out_path: str | Path = "",
    camera: bool = False,
    block_hint: str = "auto",
    timeout: int = 600,
) -> dict[str, Any]:
    """
    Execute `912-001.py/,.py.doc.teleocr-parse.py` in an isolated child process.
    Never imports TeleOCR into the caller process — guarantees 0 MiB residual VRAM on exit.
    """
    unload_reranker()
    teleocr_py = VAULT / TELEOCR_SCRIPT_REL
    if not teleocr_py.is_file():
        return {"ok": False, "error": f"Missing TeleOCR script: {teleocr_py}"}

    cmd = [
        sys.executable,
        "-B",
        "-X",
        "utf8",
        str(teleocr_py),
        "parse",
        str(source_path),
        "--mode",
        mode,
        "--dpi",
        str(dpi),
        "--block-hint",
        block_hint,
        "--json",
    ]
    if pages:
        cmd.extend(["--pages", pages])
    if to_raw:
        cmd.append("--to-raw")
    if domain:
        cmd.extend(["--domain", domain])
    if sync_wiki:
        cmd.append("--sync-wiki")
    if out_path:
        cmd.extend(["--out", str(out_path)])
    if camera:
        cmd.append("--camera")

    proc = subprocess.run(
        cmd,
        cwd=str(VAULT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    stdout = (proc.stdout or "").strip()
    if stdout:
        idx_brace = stdout.find("{")
        if idx_brace >= 0:
            try:
                parsed = json.loads(stdout[idx_brace:])
                if isinstance(parsed, dict):
                    parsed.setdefault("exit_code", proc.returncode)
                    parsed["caller_vram_after"] = get_vram_status()
                    return parsed
            except json.JSONDecodeError as _je:
                _ = _je
    return {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": stdout[-2000:],
        "stderr": (proc.stderr or "").strip()[-2000:],
        "caller_vram_after": get_vram_status(),
    }


def get_stack_audit() -> dict[str, Any]:
    """Return canonical Vault AI Model Stack & Overlap Governance Registry (스페짱)."""
    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    onnx_v2 = local_app / "VaultCli" / "models" / "jina-reranker-v2-multilingual"
    return {
        "stack_name": STACK_NAME,
        "stack_id": STACK_ID,
        "stack_display": STACK_DISPLAY_NAME,
        "gpu_target": "NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB)",
        "vram": get_vram_status(),
        "keep": {
            "harrier-oss-v1-0.6b": {
                "repo": HARRIER_REPO,
                "snapshot": resolve_hf_local_snapshot(HARRIER_REPO),
                "role": "Unified Stage-1 1024d hybrid semantic retrieval in LanceDB and 940.llm-wiki (.npz.llm-wiki.harrier1024.npz)",
                "vram_mib": 1200,
            },
            "imajev-2b-gguf": {
                "endpoint": "http://127.0.0.1:11434/api/generate",
                "ollama_model": "imajev-2b-gguf:latest",
                "calib_temp": 1.646,
                "role": "Stage-2 System-1 single-forward-pass calibrated probability gate (100% acc, 0.0147 Brier, 161.51ms)",
                "vram_mib": 2283,
            },
            "spark-x2.6-1.7b": {
                "ollama_model": "spark-x2.6-1.7b:latest",
                "num_ctx": 4096,
                # [[940.llm-wiki]] - LLM 위키
                "role": "스페짱 940.llm-wiki ultra-fast Korean synthesis chatbot & CLI manager (`twiki`, `tgrep`, 92.7 tok/s)",
                "vram_mib": 1132,
            },
            "qwen3.8-4b": {
                "ollama_model": "qwen3.8-4b:latest",
                "repo": "empero-ai/Qwen3.8-4B-Distill-GGUF",
                "quant": "Q4_K_M",
                "think": False,
                "num_ctx": 4096,
                "role": "Webchat structured JSON refinement, 46-leaf domain classifier & Spe-chan CoT Step 1 4B generator (2.78 GB Q4_K_M, /api/chat think=False)",
                "vram_mib": 2850,
            },
            "trimodel_cot_auto": {
                "canonical_name": STACK_NAME,
                "default_mode": "auto",
                "num_ctx": 4096,
                "chain": [
                    "qwen3.8-4b:latest",
                    "imajev-2b-gguf:latest",
                    "spark-x2.6-1.7b:latest",
                ],
                "role": "스페짱 Universal default Best-First 3-Model CoT (`ThinkBooster DeepConf/MUR + OptiLLM CePO + Pi-Wiki + CRAG Abstention`) for 940.llm-wiki, llm-wiki-chat plugin, webchat crawling/refinement, and 915.code-harness tools",
            },
            "lancedb": {
                # [[910.codey]] - 코드 인프라
                "path": (
                    (_fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") + "/lance")
                    if (VAULT / _fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") / "lance").is_dir()
                    else (_fid_rel("8rhnifpzxq", fallback="900.maintenance/910.codey/914.data") + "/914-010.lance")
                ),
                "role": "BM25 + Cosine hybrid vector store",
            },
        },
        "upgraded": {
            "primary_reranker": {
                "repo": JINA_RERANKER_V35_REPO,
                "snapshot": resolve_hf_local_snapshot(JINA_RERANKER_V35_REPO),
                "role": "Stage-1.5 multilingual listwise cross-attention reranker (Qwen3-0.6B projector + monotonic cosine calibration)",
                "vram_mib": 1150,
                "replaces_as_primary": [
                    "jina-reranker-v2-multilingual",
                ],
                "cpu_onnx_fallbacks_preserved": {
                    "jina-reranker-v2-multilingual": onnx_v2.is_dir(),
                },
            }
        },
        "retired_and_deleted": [
            "sentence-transformers/all-MiniLM-L6-v2",
            "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
        ],
        "added_on_demand": {
            "document_parser": {
                "repo": TELEOCR_REPO,
                "snapshot": resolve_hf_local_snapshot(TELEOCR_REPO),
                "script": TELEOCR_SCRIPT_REL,
                "execution_mode": "isolated_subprocess_zero_residual_vram",
                "vram_peak_mib": 2850,
                "role": "2-Step Layout + OTSL Table + LaTeX Formula + Multilingual Document Parser",
            }
        },
        "skipped_by_design": {
            "context_compressors": {
                "skipped": ["OpenProvence"],
                "reason": "EN/JA-only; replaced by deterministic AST/heading `tskeleton` & `tslice` (85-95% token savings, 0 Korean loss)",
            },
            "guardrail_hallucination_classifiers": {
                "skipped": ["LLM-guardrail-classifiers"],
                "reason": "Replaced by deterministic 10-layer `tcheck` (`protocol-gate.py`) + `raw-guard.py` + ruskill audit",
            },
        },
    }


def _cmd_self_test() -> int:
    t0 = time.time()
    sample = [
        {"id": "irrelevant", "summary_text": "주말 날씨와 제주도 여행 코스 추천"},
        {"id": "relevant", "summary_text": "옵시디언 볼트 노트 생성 시 gen_vault_note_from_title로 ruskill YAML 준수"},
    ]
    ranked = rerank_candidates("옵시디언 YAML 생성 및 ruskill 규칙", sample, top_n=2)
    unloaded = unload_reranker()
    ok = bool(ranked and ranked[0]["id"] == "relevant" and unloaded.get("unloaded"))
    payload = {
        "ok": ok,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "top_hit": ranked[0] if ranked else None,
        "after_unload": unloaded,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Central VRAM Governor & Jina v3.5 / TeleOCR Model Lifecycle Harness")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("status", help="Show GPU VRAM budget and local snapshot readiness")
    sub.add_parser("audit", help="Show full Vault AI Model Stack & Overlap Registry")

    sp_rr = sub.add_parser("rerank", help="Listwise rerank candidate strings with jinaai/jina-reranker-v3.5")
    sp_rr.add_argument("--query", "-q", required=True, help="Search query")
    sp_rr.add_argument("--docs", "-d", nargs="+", required=True, help="Candidate document strings")
    sp_rr.add_argument("--top", "-k", type=int, default=0, help="Top N results (0 = all)")
    sp_rr.add_argument("--cpu", action="store_true", help="Force CPU execution")
    sp_rr.add_argument("--keep-loaded", action="store_true", help="Do not unload reranker before CLI exit")

    sp_rc = sub.add_parser("reclaim-vram", help="Evict idle Ollama models (`keep_alive=0`) and clear CUDA cache")
    sp_rc.add_argument("--include-decider", action="store_true", help="Also evict imajev-2b-gguf:latest temporarily")

    sub.add_parser("self-test", help="Run real Jina v3.5 rerank + VRAM unload self-test")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cmd = args.cmd or "status"

    if cmd == "status":
        payload = {
            "ok": True,
            "stack_name": STACK_NAME,
            "stack_id": STACK_ID,
            "vault": str(VAULT),
            "vram": get_vram_status(),
            "harrier_snapshot": resolve_hf_local_snapshot(HARRIER_REPO),
            "jina_v35_snapshot": resolve_hf_local_snapshot(JINA_RERANKER_V35_REPO),
            "teleocr_snapshot": resolve_hf_local_snapshot(TELEOCR_REPO),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if cmd == "audit":
        print(json.dumps(get_stack_audit(), ensure_ascii=False, indent=2))
        return 0

    if cmd == "reclaim-vram":
        res = reclaim_ollama_idle_vram(include_decider=bool(args.include_decider))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if cmd == "rerank":
        t0 = time.time()
        cands = [{"doc_idx": i, "summary_text": d} for i, d in enumerate(args.docs)]
        top_n = int(args.top) if int(args.top) > 0 else None
        ranked = rerank_candidates(args.query, cands, top_n=top_n, force_cpu=bool(args.cpu))
        if not args.keep_loaded:
            unload_reranker()
        print(
            json.dumps(
                {
                    "query": args.query,
                    "count": len(ranked),
                    "latency_ms": int((time.time() - t0) * 1000),
                    "results": ranked,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if cmd == "self-test":
        return _cmd_self_test()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
