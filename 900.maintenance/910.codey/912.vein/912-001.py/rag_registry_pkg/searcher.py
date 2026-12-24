#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ultra-fast 0-AI SQLite FTS5 + IDF + Auto-Mined Concepts + Full-Body Keywords + 1-Hop Graph Searcher."""
from __future__ import annotations

import json
import math
import re
import sqlite3
import time
from typing import Any

from .concepts import load_concept_map, match_phrase_triggers, split_ko_compounds, stem_ko_token
from .schema import DATA_REL, DF_JSON_PATH, FTS_DB_PATH, META_JSON_PATH, RAG_REG_DIR, SHARD_BY_ID, SHARD_SPECS

_GRADE_ORDER: dict[str, int] = {"S": 4, "A": 3, "B": 2, "C": 1}
_DF_CACHE: tuple[int, dict[str, int]] | None = None
_QUERY_FILLER: frozenset[str] = frozenset({
    "하는", "되는", "있는", "없는", "모으는", "찾는", "쓰는", "보는", "만드는",
    "어떻게", "어디", "무엇", "관련", "대해", "대한", "에서", "으로", "거야", "뭐야",
})


def _load_df() -> tuple[int, dict[str, int]]:
    global _DF_CACHE
    if _DF_CACHE is not None:
        return _DF_CACHE
    if DF_JSON_PATH.is_file():
        try:
            d = json.loads(DF_JSON_PATH.read_text(encoding="utf-8"))
            _DF_CACHE = (int(d.get("total_docs") or 13000), dict(d.get("df") or {}))
            return _DF_CACHE
        except (OSError, ValueError):
            pass
    _DF_CACHE = (13000, {})
    return _DF_CACHE


def _idf(tok: str, total_n: int, df_map: dict[str, int]) -> float:
    df = df_map.get(tok, 1)
    return math.log((total_n + 1.0) / (df + 1.0)) + 1.0


def expand_query_tokens(query: str) -> tuple[list[str], dict[str, list[str]], list[str]]:
    concepts = load_concept_map()
    primary: list[str] = []
    per_tok_syns: dict[str, list[str]] = {}
    expanded: list[str] = []
    seen_p: set[str] = set()
    seen_e: set[str] = set()

    raw_toks = [t.lower() for t in re.findall(r"[가-힣a-zA-Z0-9._-]{2,}", query)]
    for raw in raw_toks:
        if raw in _QUERY_FILLER:
            continue
        stemmed = stem_ko_token(raw)
        tok = stemmed if stemmed else raw
        if tok in _QUERY_FILLER:
            continue
        if tok not in seen_p:
            primary.append(tok)
            seen_p.add(tok)
        syns_for: list[str] = []
        if raw != tok:
            syns_for.append(raw)
        lookup_keys = [tok]
        if raw != tok:
            lookup_keys.append(raw)
        lookup_keys.extend(split_ko_compounds(tok))
        for lk in lookup_keys:
            if lk in concepts:
                for sy in concepts[lk]:
                    if sy not in syns_for:
                        syns_for.append(sy)
                    if sy not in seen_p and sy not in seen_e:
                        expanded.append(sy)
                        seen_e.add(sy)
            else:
                for k, syns in concepts.items():
                    if len(k) >= 2 and k in lk and len(syns_for) < 10:
                        for sy in syns[:5]:
                            if sy not in syns_for:
                                syns_for.append(sy)
                            if sy not in seen_p and sy not in seen_e:
                                expanded.append(sy)
                                seen_e.add(sy)
                        break
        per_tok_syns[tok] = syns_for[:12]

    # Inject multi-word conceptual phrase triggers at the front of expanded list
    phrase_boosts = match_phrase_triggers(raw_toks + primary)
    for pb in reversed(phrase_boosts):
        if pb not in seen_p and pb not in seen_e:
            expanded.insert(0, pb)
            seen_e.add(pb)
        for pt in primary:
            if pb not in per_tok_syns.get(pt, ()):
                per_tok_syns.setdefault(pt, []).insert(0, pb)

    return primary, per_tok_syns, expanded


def _fts_term(tok: str) -> str:
    clean = tok.replace('"', "").strip()
    if not clean:
        return ""
    return f'"{clean}"' if re.search(r"[^가-힣a-zA-Z0-9_]", clean) else f'"{clean}"*'


def _fetch_candidates(conn: sqlite3.Connection, primary: list[str], expanded: list[str], shard: str, min_grade: str, top: int) -> list[sqlite3.Row]:
    clauses: list[str] = []
    params_pfx: list[Any] = []
    if shard:
        if shard in SHARD_BY_ID:
            clauses.append("AND d.shard_id = ?")
            params_pfx.append(shard)
        else:
            clauses.append("AND d.shard_id LIKE ?")
            params_pfx.append(f"{shard}%")
    if min_grade and min_grade.upper() in _GRADE_ORDER:
        allowed = [g for g, v in _GRADE_ORDER.items() if v >= _GRADE_ORDER[min_grade.upper()]]
        clauses.append("AND d.grade IN (" + ",".join("?" for _ in allowed) + ")")
        params_pfx.extend(allowed)
    where_extra = " ".join(clauses)

    cols = {c[1] for c in conn.execute("PRAGMA table_info(docs)").fetchall()}
    has_bk = "body_keywords" in cols
    bk_sel = "d.body_keywords" if has_bk else "'' AS body_keywords"
    bm25_weights = "4.0, 4.0, 3.5, 2.5, 2.2, 1.9, 1.8, 1.4, 5.0" if has_bk else "4.0, 4.0, 3.5, 2.5, 2.2, 1.8, 1.4, 5.0"

    all_terms = [_fts_term(t) for t in (primary + expanded[:14]) if _fts_term(t)]
    fts_q = " OR ".join(all_terms)
    sql = (
        f"SELECT d.shard_id, d.shard_file, d.logical_folder, d.rel_path, d.filename, d.stem, "
        f"d.file_id, d.doc_type, d.alias, d.desc, d.headings_tags, {bk_sel}, d.outlinks, d.authority, "
        f"d.in_degree, d.quality_score, d.grade, d.mtime_day, "
        f"bm25(docs_fts, {bm25_weights}) AS rank_score "
        f"FROM docs_fts JOIN docs d ON docs_fts.rowid = d.id WHERE docs_fts MATCH ? {where_extra} "
        "ORDER BY rank_score LIMIT 140"
    )
    rows = list(conn.execute(sql, [fts_q, *params_pfx]).fetchall())
    if len(rows) >= top:
        return rows

    pats = [f"%{t}%" for t in (primary + expanded[:4])[:6]]
    cond_one = "(lower(d.filename) LIKE ? OR lower(d.alias) LIKE ? OR lower(d.desc) LIKE ? OR lower(d.headings_tags) LIKE ? OR lower(d.body_keywords) LIKE ?)" if has_bk else "(lower(d.filename) LIKE ? OR lower(d.alias) LIKE ? OR lower(d.desc) LIKE ? OR lower(d.headings_tags) LIKE ?)"
    n_rep = 5 if has_bk else 4
    conds = " OR ".join([cond_one] * len(pats))
    like_params = [pat for pat in pats for _ in range(n_rep)]
    fb_sql = (
        f"SELECT d.shard_id, d.shard_file, d.logical_folder, d.rel_path, d.filename, d.stem, "
        f"d.file_id, d.doc_type, d.alias, d.desc, d.headings_tags, {bk_sel}, d.outlinks, d.authority, "
        f"d.in_degree, d.quality_score, d.grade, d.mtime_day, -1.0 AS rank_score "
        f"FROM docs d WHERE ({conds}) {where_extra} LIMIT 60"
    )
    seen = {r["rel_path"] for r in rows}
    for r in conn.execute(fb_sql, [*like_params, *params_pfx]).fetchall():
        if r["rel_path"] not in seen:
            rows.append(r)
            seen.add(r["rel_path"])
    return rows


def _score_row(
    r: sqlite3.Row,
    q_low: str,
    primary: list[str],
    per_tok_syns: dict[str, list[str]],
    expanded: list[str],
    total_n: int,
    df_map: dict[str, int],
) -> tuple[float, dict[str, Any]]:
    fn_l, al_l, de_l = r["filename"].lower(), r["alias"].lower(), r["desc"].lower()
    ht_l, fl_l, fid_l = r["headings_tags"].lower(), r["logical_folder"].lower(), r["file_id"].lower()
    bk_l = (r["body_keywords"] or "").lower()
    blob = f"{fn_l} {al_l} {de_l} {ht_l} {bk_l} {fl_l} {fid_l}"

    total_idf = 0.0
    matched_idf = 0.0
    stem_idf = 0.0
    matched_cnt = 0
    for t in primary:
        w = _idf(t, total_n, df_map)
        total_idf += w
        syns = per_tok_syns.get(t, ())
        direct_in_name = (t in fn_l) or (t in al_l)
        direct_in_blob = direct_in_name or (t in blob)
        syn_in_name = any((s in fn_l or s in al_l) for s in syns)
        syn_in_blob = syn_in_name or any((s in blob) for s in syns)
        if direct_in_blob:
            matched_idf += w
            matched_cnt += 1
            if direct_in_name:
                stem_idf += w * 0.45
        elif syn_in_blob:
            matched_idf += w * 0.74
            matched_cnt += 1
            if syn_in_name:
                stem_idf += w * 0.30

    coverage = matched_idf / max(0.1, total_idf)
    cov_curve = coverage**1.55
    bm25_pos = min(14.0, max(0.1, -float(r["rank_score"])))
    e_hits = sum(1 for s in expanded[:14] if s in blob)
    exact_bonus = (5.0 if q_low and (q_low in fn_l or q_low in al_l) else 0.0) + (14.0 if q_low and q_low == fid_l else 0.0)

    rel_score = bm25_pos * 0.40 + cov_curve * 14.5 + stem_idf * 0.95 + min(4.2, e_hits * 0.75) + exact_bonus
    if len(primary) >= 3 and matched_cnt <= 1:
        rel_score *= 0.40

    q_mult = 0.55 + 0.45 * float(r["quality_score"])
    folder_mult = 0.42 if (r["doc_type"] == "folder" and "folder" not in q_low and "폴더노트" not in q_low) else 1.0
    ephemeral_mult = 0.42 if ",.wiki.refinery.query." in fn_l else 1.0
    fresh_tie = float(r["mtime_day"]) * 1e-6
    score = rel_score * q_mult * folder_mult * ephemeral_mult + fresh_tie
    return score, {
        "score": round(score, 3),
        "grade": r["grade"],
        "quality_score": round(float(r["quality_score"]), 3),
        "shard": r["shard_id"],
        "registry_file": f"{DATA_REL}/rag-registry/{r['shard_file']}",
        "file_id": r["file_id"],
        "rel_path": r["rel_path"],
        "logical_folder": r["logical_folder"],
        "filename": r["filename"],
        "doc_type": r["doc_type"],
        "desc": r["desc"] or r["alias"],
        "outlinks": r["outlinks"].split() if r["outlinks"] else [],
    }


def _collect_1hop_related(conn: sqlite3.Connection, top_hits: list[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
    """Fetch top-quality 1-hop `ids_outlink` neighbors of top direct hits in <2ms."""
    seen_paths = {h["rel_path"] for h in top_hits}
    cand_fids: list[str] = []
    for h in top_hits[:3]:
        for raw_ol in h.get("outlinks") or ():
            fid = str(raw_ol).split("|", 1)[0].strip()
            if fid and fid not in cand_fids:
                cand_fids.append(fid)
    if not cand_fids:
        return []
    placeholders = ",".join("?" for _ in cand_fids[:24])
    q_sql = (
        f"SELECT shard_id, rel_path, filename, file_id, doc_type, alias, desc, quality_score, grade "
        f"FROM docs WHERE file_id IN ({placeholders}) AND doc_type != 'folder' "
        f"ORDER BY quality_score DESC LIMIT ?"
    )
    related: list[dict[str, Any]] = []
    for r in conn.execute(q_sql, [*cand_fids[:24], limit + len(seen_paths)]):
        if r["rel_path"] in seen_paths:
            continue
        seen_paths.add(r["rel_path"])
        related.append({
            "grade": r["grade"],
            "quality_score": round(float(r["quality_score"]), 3),
            "shard": r["shard_id"],
            "file_id": r["file_id"],
            "rel_path": r["rel_path"],
            "filename": r["filename"],
            "desc": r["desc"] or r["alias"],
        })
        if len(related) >= limit:
            break
    return related


def search_registry(query: str, *, shard: str = "", min_grade: str = "", top: int = 8) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not FTS_DB_PATH.is_file():
        return {"ok": False, "error": "FTS5 index missing; run `build` first", "hits": []}
    primary, per_tok_syns, expanded = expand_query_tokens(query)
    if not primary:
        return {"ok": True, "engine": "0-ai-outlink-fts5-v3", "query": query, "elapsed_ms": 0.0, "hit_count": 0, "hits": [], "related_1hop": []}

    total_n, df_map = _load_df()
    conn = sqlite3.connect(f"file:{FTS_DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = _fetch_candidates(conn, primary, expanded, shard, min_grade, top)
        q_low = query.lower().strip()
        scored = [_score_row(r, q_low, primary, per_tok_syns, expanded, total_n, df_map) for r in rows]
        scored.sort(key=lambda x: x[0], reverse=True)
        # Apply light 1-hop graph boost for candidates linked from the #1 hit
        if scored:
            top1_ols = {str(x).split("|", 1)[0].lower() for x in (scored[0][1].get("outlinks") or ())}
            if top1_ols:
                boosted: list[tuple[float, dict[str, Any]]] = []
                for sc, item in scored:
                    if item["file_id"] and item["file_id"].lower() in top1_ols:
                        sc += 1.25
                        item["score"] = round(sc, 3)
                    boosted.append((sc, item))
                boosted.sort(key=lambda x: x[0], reverse=True)
                scored = boosted
        hits = [item for _, item in scored[: max(1, int(top))]]
        related_1hop = _collect_1hop_related(conn, hits, limit=3)
    finally:
        conn.close()

    return {
        "ok": True,
        "engine": "0-ai-outlink-fts5-v3",
        "query": query,
        "shard_filter": shard or "all",
        "min_grade": min_grade.upper() if min_grade else "all",
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "hit_count": len(hits),
        "hits": hits,
        "related_1hop": related_1hop,
    }


def cmd_shard(shard_id: str, head_lines: int) -> int:
    if shard_id in ("index", "000-index", "master"):
        p = RAG_REG_DIR / ",.md.rag.registry.000-index.md"
    elif shard_id in SHARD_BY_ID:
        p = RAG_REG_DIR / SHARD_BY_ID[shard_id]["file"]
    else:
        matches = [sp for sp in SHARD_SPECS if sp["id"].startswith(shard_id)]
        if not matches:
            print(f"Unknown shard '{shard_id}'. Available: 000-index, " + ", ".join(s["id"] for s in SHARD_SPECS))
            return 2
        p = RAG_REG_DIR / matches[0]["file"]
    if not p.is_file():
        print(f"Shard file missing: {p}. Run `build` first.")
        return 1
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    for ln in lines[: max(1, head_lines)]:
        print(ln)
    if len(lines) > head_lines:
        print(f"... ({len(lines) - head_lines} more lines in {p.name})")
    return 0


def get_status() -> dict[str, Any]:
    if META_JSON_PATH.is_file():
        return dict(json.loads(META_JSON_PATH.read_text(encoding="utf-8")))
    return {"ok": False, "error": "Not built yet"}
