#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
0-AI weighted Jaccard + shared-outlink similarity and near-duplicate detector.
# NEW_TOOL_JUSTIFIED: Replaces embedding-based similarity/dedup with deterministic <200ms 0-AI registry scoring.
"""
from __future__ import annotations

import re
import sqlite3
import time
from typing import Any

from .concepts import stem_ko_token
from .schema import FTS_DB_PATH, SHARD_BY_ID

_TOK_RE = re.compile(r"[가-힣a-zA-Z0-9_-]{2,}")
_STOP: frozenset[str] = frozenset({
    "md", "py", "note", "folder", "file", "the", "and", "for", "with", "from",
    "this", "that", "have", "into", "using", "based", "default", "config",
    "폴더", "문서", "노트", "정리", "개요", "요약", "folder-note",
})


def _tok_set(text: str) -> set[str]:
    out: set[str] = set()
    for raw in _TOK_RE.findall((text or "").lower()):
        for part in re.split(r"[_-]+", raw):
            if len(part) < 2 or part in _STOP:
                continue
            out.add(part)
            st = stem_ko_token(part)
            if st != part and len(st) >= 2:
                out.add(st)
    return out


def _outlink_set(ol_str: str) -> set[str]:
    return {x.split("|", 1)[0].strip().lower() for x in (ol_str or "").split() if x.strip()}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / float(len(a | b))


def _row_features(r: sqlite3.Row) -> tuple[set[str], set[str], set[str], set[str]]:
    name_s = _tok_set(f"{r['stem']} {r['alias']} {r['desc']}")
    head_s = _tok_set(r["headings_tags"])
    body_s = _tok_set(r["body_keywords"] if "body_keywords" in r.keys() else "")
    ol_s = _outlink_set(r["outlinks"])
    return name_s, head_s, body_s, ol_s


def _sim_score(
    fa: tuple[set[str], set[str], set[str], set[str]],
    fb: tuple[set[str], set[str], set[str], set[str]],
) -> float:
    j_name = _jaccard(fa[0], fb[0])
    j_head = _jaccard(fa[1], fb[1])
    j_body = _jaccard(fa[2], fb[2])
    j_ol = _jaccard(fa[3], fb[3])
    # Re-normalize weights over non-empty feature pairs
    w_sum = 0.0
    acc = 0.0
    for w, j, sa, sb in ((0.38, j_name, fa[0], fb[0]), (0.27, j_head, fa[1], fb[1]), (0.25, j_body, fa[2], fb[2]), (0.10, j_ol, fa[3], fb[3])):
        if sa and sb:
            acc += w * j
            w_sum += w
    return round(acc / w_sum, 4) if w_sum > 0 else 0.0


def find_similar(target: str, *, shard: str = "", top: int = 8) -> dict[str, Any]:
    """Find top-K semantically/structurally similar notes to a file_id, filename, or rel_path (0-AI)."""
    t0 = time.perf_counter()
    if not FTS_DB_PATH.is_file():
        return {"ok": False, "error": "FTS5 index missing; run `build` first", "hits": []}
    q = (target or "").strip().replace("\\", "/")
    q_low = q.lower()
    conn = sqlite3.connect(f"file:{FTS_DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cols = {c[1] for c in conn.execute("PRAGMA table_info(docs)").fetchall()}
        bk_col = "body_keywords" if "body_keywords" in cols else "'' AS body_keywords"
        base_sql = (
            f"SELECT shard_id, rel_path, filename, stem, file_id, doc_type, alias, desc, "
            f"headings_tags, {bk_col}, outlinks, quality_score, grade FROM docs"
        )
        src = conn.execute(
            f"{base_sql} WHERE lower(file_id)=? "
            f"ORDER BY CASE "
            f"WHEN doc_type IN ('utrskill','wfskill','ruskill','taskill','corskill','cskill','txskill','note','folder') THEN 0 "
            f"WHEN doc_type IN ('py','rs','go','mjs','js','bat','ps1') THEN 2 ELSE 1 END, "
            f"quality_score DESC LIMIT 1",
            (q_low,),
        ).fetchone()
        if src is None:
            src = conn.execute(
                f"{base_sql} WHERE lower(rel_path)=? OR lower(filename)=? OR lower(stem)=? "
                f"ORDER BY quality_score DESC LIMIT 1",
                (q_low, q_low, q_low),
            ).fetchone()
        if src is None:
            src = conn.execute(
                f"{base_sql} WHERE lower(rel_path) LIKE ? OR lower(filename) LIKE ? "
                f"ORDER BY quality_score DESC LIMIT 1",
                (f"%{q_low}%", f"%{q_low}%"),
            ).fetchone()
        if src is None:
            return {"ok": False, "error": f"target not found in registry: {target}", "hits": []}

        src_feat = _row_features(src)
        src_all = src_feat[0] | src_feat[1] | src_feat[2]
        if not src_all and not src_feat[3]:
            return {"ok": True, "engine": "0-ai-jaccard-graph", "source": dict(src), "elapsed_ms": 0.0, "hits": []}

        where = "WHERE rel_path != ? AND doc_type != 'folder'"
        params: list[Any] = [src["rel_path"]]
        if shard:
            if shard in SHARD_BY_ID:
                where += " AND shard_id = ?"
                params.append(shard)
            else:
                where += " AND shard_id LIKE ?"
                params.append(f"{shard}%")

        scored: list[tuple[float, dict[str, Any]]] = []
        for r in conn.execute(f"{base_sql} {where}", params):
            fb = _row_features(r)
            # Fast prefilter: require at least 1 shared token or outlink
            if not ((src_feat[0] & fb[0]) or (src_feat[1] & fb[1]) or (src_feat[2] & fb[2]) or (src_feat[3] & fb[3])):
                continue
            sim = _sim_score(src_feat, fb)
            if sim <= 0.04:
                continue
            shared_terms = sorted((src_all & (fb[0] | fb[1] | fb[2])))[:6]
            scored.append((
                sim,
                {
                    "similarity": sim,
                    "grade": r["grade"],
                    "quality_score": round(float(r["quality_score"]), 3),
                    "shard": r["shard_id"],
                    "file_id": r["file_id"],
                    "rel_path": r["rel_path"],
                    "filename": r["filename"],
                    "desc": r["desc"] or r["alias"],
                    "shared_terms": shared_terms,
                },
            ))
        scored.sort(key=lambda x: (x[0], x[1]["quality_score"]), reverse=True)
        hits = [item for _, item in scored[: max(1, int(top))]]
    finally:
        conn.close()

    return {
        "ok": True,
        "engine": "0-ai-jaccard-graph",
        "source": {
            "file_id": src["file_id"],
            "rel_path": src["rel_path"],
            "filename": src["filename"],
            "grade": src["grade"],
        },
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "hit_count": len(hits),
        "hits": hits,
    }


def find_near_duplicates(*, shard: str = "100", threshold: float = 0.55, limit: int = 25) -> dict[str, Any]:
    """Detect near-duplicate markdown notes inside a shard using inverted-index candidate pruning + 0-AI Jaccard."""
    t0 = time.perf_counter()
    if not FTS_DB_PATH.is_file():
        return {"ok": False, "error": "FTS5 index missing; run `build` first", "pairs": []}
    conn = sqlite3.connect(f"file:{FTS_DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cols = {c[1] for c in conn.execute("PRAGMA table_info(docs)").fetchall()}
        bk_col = "body_keywords" if "body_keywords" in cols else "'' AS body_keywords"
        where = "WHERE doc_type != 'folder' AND filename LIKE '%.md'"
        params: list[Any] = []
        if shard and shard != "all":
            where += " AND shard_id = ?" if shard in SHARD_BY_ID else " AND shard_id LIKE ?"
            params.append(shard if shard in SHARD_BY_ID else f"{shard}%")
        rows = list(conn.execute(
            f"SELECT shard_id, rel_path, filename, stem, file_id, alias, desc, headings_tags, {bk_col}, outlinks, quality_score, grade FROM docs {where}",
            params,
        ).fetchall())
    finally:
        conn.close()

    feats = [_row_features(r) for r in rows]
    inv: dict[str, list[int]] = {}
    for idx, f in enumerate(feats):
        sig_toks = f[0] | f[1]
        for t in sig_toks:
            inv.setdefault(t, []).append(idx)

    # Prune hyper-common tokens (>60 docs) to keep candidate pairs ultra-fast
    cand_pairs: dict[tuple[int, int], int] = {}
    for idxs in inv.values():
        if len(idxs) < 2 or len(idxs) > 60:
            continue
        for i_pos in range(len(idxs)):
            a = idxs[i_pos]
            for j_pos in range(i_pos + 1, len(idxs)):
                b = idxs[j_pos]
                key = (a, b) if a < b else (b, a)
                cand_pairs[key] = cand_pairs.get(key, 0) + 1

    pairs: list[dict[str, Any]] = []
    for (a, b), shared_cnt in cand_pairs.items():
        if shared_cnt < 2:
            continue
        sim = _sim_score(feats[a], feats[b])
        if sim >= threshold:
            ra, rb = rows[a], rows[b]
            pairs.append({
                "similarity": sim,
                "a": {"file_id": ra["file_id"], "grade": ra["grade"], "rel_path": ra["rel_path"]},
                "b": {"file_id": rb["file_id"], "grade": rb["grade"], "rel_path": rb["rel_path"]},
                "shared_terms": sorted(((feats[a][0] | feats[a][1] | feats[a][2]) & (feats[b][0] | feats[b][1] | feats[b][2])))[:6],
            })
    pairs.sort(key=lambda x: x["similarity"], reverse=True)
    pairs = pairs[: max(1, int(limit))]
    return {
        "ok": True,
        "engine": "0-ai-jaccard-dupes",
        "shard": shard or "all",
        "threshold": threshold,
        "docs_scanned": len(rows),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "pair_count": len(pairs),
        "pairs": pairs,
    }
