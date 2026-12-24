#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "ragregeng1"
,.py.rag.registry-engine.py — 0-AI Outlink Folder-File RAG Registry Builder & Ultra-Fast FTS5 Search CLI.

# @promote-candidate
# NEW_TOOL_JUSTIFIED: Deterministic 0-AI outlink folder-file RAG registry generator (000-500 + fine-grained 900 shards) and sub-35ms Go/FTS5 search engine replacing slow Vector/Embedding/Reranker/Ollama hot-paths.

Usage:
  python -B -X utf8 ,.py.rag.registry-engine.py build
  python -B -X utf8 ,.py.rag.registry-engine.py search "<query>" [--shard 921] [--top 8] [--json]
  python -B -X utf8 ,.py.rag.registry-engine.py shard <id> [--head 90]
  python -B -X utf8 ,.py.rag.registry-engine.py status [--json]
"""
# @spec-list:start
# - plane: tool
# - archetype: engine
# - mechanics: index, query, command
# - resource: vault-md, sqlite-fts5
# - binding: obsidian, sqlite
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


def _ensure_vein_on_path() -> None:
    cur = Path(__file__).resolve()
    vault = next((p for p in (cur.parent, *cur.parents) if (p / "VAULT.md").is_file() or (p / "space.md").is_file() or (p / "900.maintenance").is_dir()), None)
    if vault is None:
        return
    # Resolve 912-001.py via folder-resolver bootstrap
    fr_p = vault / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    py_dir = cur.parent
    if fr_p.is_file():
        import importlib.util as iu

        sp = iu.spec_from_file_location("hrn_folder_resolver", fr_p)
        if sp and sp.loader:
            mod = iu.module_from_spec(sp)
            try:
                sys.modules[sp.name] = mod
                sp.loader.exec_module(mod)
                py_dir = vault / mod.rel_dir_by_id("jykjezukut", vault=vault)
            except Exception:  # fail-open: use script parent when resolver unavailable
                py_dir = cur.parent
    s = str(py_dir)
    if s not in sys.path:
        sys.path.insert(0, s)


_ensure_vein_on_path()

from rag_registry_pkg import build_all, cmd_shard, find_near_duplicates, find_similar, get_status, print_atlas_cli, search_registry  # noqa: E402


def _print_search(res: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    print(f"[0-AI Quality RAG] '{res.get('query', '')}' ({res.get('hit_count', 0)} hits in {res.get('elapsed_ms', 0)} ms)")
    for i, h in enumerate(res.get("hits", []), 1):
        fid_tag = f"[{h['file_id']}] " if h.get("file_id") else ""
        g_tag = f"{h.get('grade', 'B')}|Q={h.get('quality_score', 1.0):.2f}|{h['shard']}"
        print(f"  {i}. [{g_tag}] {h['rel_path']} {fid_tag}(score={h['score']})")
        if h.get("desc"):
            print(f"     {h['desc'][:120]}")
    rel = res.get("related_1hop") or []
    if rel:
        print("  [1-hop 연결 문서]")
        for r in rel:
            print(f"    -> [{r['grade']}|{r['shard']}] {r['rel_path']} [{r['file_id']}]")
    return 0 if res.get("ok") else 1


def _print_similar(res: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if not res.get("ok"):
        print(f"[ERROR] {res.get('error', 'unknown')}")
        return 1
    src = res.get("source") or {}
    print(f"[0-AI Similar] {src.get('rel_path', '')} ({res.get('hit_count', 0)} hits in {res.get('elapsed_ms', 0)} ms)")
    for i, h in enumerate(res.get("hits", []), 1):
        terms = ", ".join(h.get("shared_terms") or ())
        print(f"  {i}. [sim={h['similarity']:.3f}|{h['grade']}|{h['shard']}] {h['rel_path']} [{h['file_id']}] ({terms})")
    return 0


def _print_dupes(res: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    print(f"[0-AI Near-Dupes] shard={res.get('shard')} scanned={res.get('docs_scanned')} pairs={res.get('pair_count')} ({res.get('elapsed_ms')} ms)")
    for i, p in enumerate(res.get("pairs", []), 1):
        print(f"  {i}. [sim={p['similarity']:.3f}] {p['a']['rel_path']}  <->  {p['b']['rel_path']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="0-AI Quality-Ranked Outlink Folder-File RAG Registry Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="Rebuild all 19 numbered outlink RAG registry .md shards + TSV + DF + SQLite FTS5 index")

    p_s = sub.add_parser("search", help="Ultra-fast 0-AI quality-ranked search across outlink RAG registry")
    p_s.add_argument("query", help="Search query (Korean/English)")
    p_s.add_argument("--shard", default="", help="Optional shard filter (e.g. 100, 912-001, 916, 921-core)")
    p_s.add_argument("--min-grade", "-g", default="", help="Minimum quality grade (S, A, B)")
    p_s.add_argument("--top", "-k", type=int, default=8, help="Max results")
    p_s.add_argument("--json", action="store_true", help="Print JSON output")

    p_sh = sub.add_parser("shard", help="Display a numbered RAG registry shard (rules + Top S/A + folder map)")
    p_sh.add_argument("shard_id", help="Shard id (000-index, 000..500, 900, 911..940)")
    p_sh.add_argument("--head", type=int, default=150, help="Lines to print")

    p_sim = sub.add_parser("similar", help="0-AI similar notes finder by file_id, filename, or rel_path")
    p_sim.add_argument("target", help="Target file_id, filename, or rel_path")
    p_sim.add_argument("--shard", default="", help="Optional shard filter")
    p_sim.add_argument("--top", "-k", type=int, default=8, help="Max results")
    p_sim.add_argument("--json", action="store_true")

    p_dup = sub.add_parser("dupes", help="0-AI near-duplicate note detector inside a shard")
    p_dup.add_argument("--shard", default="100", help="Shard to scan (default: 100, or 'all')")
    p_dup.add_argument("--threshold", type=float, default=0.55, help="Similarity threshold (0..1)")
    p_dup.add_argument("--limit", "--top", "-k", dest="limit", type=int, default=25, help="Max pairs")
    p_dup.add_argument("--json", action="store_true")

    p_st = sub.add_parser("status", help="Show RAG registry status & S/A/B/C grade distribution")
    p_st.add_argument("--json", action="store_true", help="Print JSON output")

    p_at = sub.add_parser("atlas", help="Show 1-Shot 7-Plane System Architecture Map, Essential Habits, MCPs, 4-Ring Core Protection & Extension Slots")
    p_at.add_argument("--json", action="store_true", help="Print JSON output")
    p_at.add_argument("--compact", action="store_true", help="Ultra-compact <=2.5KB 1-shot All-in-One overview")
    p_at.add_argument("--plane", default="", help="Surgical zoom on a single plane (P1..P7)")
    p_at.add_argument("--habits", action="store_true", help="Print 12 Always-Known Essential Behavioral Invariants")
    p_at.add_argument("--mcp", action="store_true", help="Print integrated MCP servers & bridges")
    p_at.add_argument("--rings", action="store_true", help="Print 4-Ring Core Protection & extension slots")
    p_at.add_argument("--no-ports", action="store_true", help="Skip live localhost TCP port probes (<20ms)")

    args = ap.parse_args(argv)
    if args.cmd == "build":
        print(json.dumps(build_all(), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "atlas":
        return print_atlas_cli(
            as_json=args.json,
            compact=args.compact,
            plane=args.plane,
            habits=args.habits,
            mcp=args.mcp,
            rings=args.rings,
            no_ports=args.no_ports,
        )
    if args.cmd == "search":
        return _print_search(search_registry(args.query, shard=args.shard, min_grade=args.min_grade, top=args.top), args.json)
    if args.cmd == "similar":
        return _print_similar(find_similar(args.target, shard=args.shard, top=args.top), args.json)
    if args.cmd == "dupes":
        return _print_dupes(find_near_duplicates(shard=args.shard, threshold=args.threshold, limit=args.limit), args.json)
    if args.cmd == "shard":
        return cmd_shard(args.shard_id, args.head)
    if args.cmd == "status":
        st = get_status()
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0 if st.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
