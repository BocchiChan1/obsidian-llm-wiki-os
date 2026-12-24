#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
6-Axis 0-AI Document Quality Scoring (Density, PageRank, Freshness, Telemetry, Penalties) + Corpus DF Builder.
# NEW_TOOL_JUSTIFIED: Package submodule computing deterministic 6-axis S/A/B/C quality scores and IDF document frequencies for rag_registry_pkg.
"""
from __future__ import annotations

import math
import re
import sqlite3
import time
from collections import Counter
from pathlib import Path
from typing import Any

from .schema import DATA_REL, VAULT_ROOT, Entry

_EXEMPT_FRESHNESS_PREFIXES: tuple[str, ...] = ("921-800.", "921-500.", "921-300.", "921-100.")
_ARCHIVE_MARKERS: tuple[str, ...] = ("legacy", "deprecated", "_archive", "932-099", "draft", "한국어로 번역", "non-informative", ",.wiki.refinery.query.")
_DATE_IN_NAME_RE = re.compile(r"(?:=|-|_|\b)(20\d{2}-\d{2}-\d{2})(?:\b|@|\.|_)")
_TOKEN_RE = re.compile(r"[가-힣a-zA-Z0-9._-]{2,}")


def load_memory_salience() -> dict[str, tuple[float, int]]:
    """Read-only load of memory-activation study_worthiness & card counts keyed by file_id."""
    db_path = VAULT_ROOT / DATA_REL / "memory-activation" / ",.sqlite.memory-activation.db"
    if not db_path.is_file():
        return {}
    out: dict[str, tuple[float, int]] = {}
    try:
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, timeout=2.0)
        try:
            rows = conn.execute(
                "SELECT file_id, COALESCE(study_worthiness, 0.0), "
                "COALESCE(vocab_count, 0) + COALESCE(mnemonic_count, 0) + COALESCE(summary_count, 0) "
                "FROM memory_items WHERE file_id IS NOT NULL AND file_id != ''"
            ).fetchall()
            for fid, worth, cards in rows:
                k = str(fid).strip()
                if k:
                    out[k] = (float(worth or 0.0), int(cards or 0))
        finally:
            conn.close()
    except sqlite3.Error:
        return {}
    return out


def compute_graph_metrics(shard_entries: dict[str, list[Entry]]) -> tuple[Counter[str], dict[str, float]]:
    """Compute raw in_degree and 2-hop authority-weighted Outlink PageRank over all entries."""
    in_deg: Counter[str] = Counter()
    all_entries: list[Entry] = []
    by_fid: dict[str, Entry] = {}
    for entries in shard_entries.values():
        for e in entries:
            all_entries.append(e)
            if e.fid:
                by_fid[e.fid] = e

    out_edges: dict[str, list[str]] = {}
    for e in all_entries:
        targets = [ol.split("|", 1)[0] for ol in e.outlinks if ol]
        for t in targets:
            in_deg[t] += 1
        if e.fid and targets:
            out_edges[e.fid] = targets

    # 2-iteration authority-seeded PageRank (fast <15ms over 13.7k nodes)
    pr: dict[str, float] = {fid: e.authority * 0.5 for fid, e in by_fid.items()}
    for _ in range(2):
        nxt: dict[str, float] = {fid: 0.15 * e.authority for fid, e in by_fid.items()}
        for src, tgts in out_edges.items():
            share = (0.85 * pr.get(src, 0.5)) / max(1, len(tgts))
            for t in tgts:
                if t in nxt:
                    nxt[t] += share
        pr = nxt
    return in_deg, pr


def _density_score(e: Entry) -> float:
    sz = e.size_bytes
    if sz < 250:
        base = -0.35
    elif sz < 800:
        base = 0.05
    elif sz < 4000:
        base = 0.30
    elif sz <= 45000:
        base = 0.55
    elif sz <= 120000:
        base = 0.35
    else:
        base = 0.15
    struct_bonus = min(0.35, e.struct_score)
    return base + struct_bonus


def _effective_epoch(e: Entry) -> float:
    m = _DATE_IN_NAME_RE.search(e.filename)
    if m:
        try:
            import datetime as _dt

            d_ts = _dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=_dt.timezone(_dt.timedelta(hours=9))).timestamp()
            return min(e.mtime_epoch, d_ts) if e.mtime_epoch > 0 else d_ts
        except ValueError:
            pass
    return e.mtime_epoch


def _freshness_score(e: Entry, now_epoch: float) -> float:
    parts = e.rel_path.split("/")
    is_exempt = (
        e.filename.lower() == "agents.md"
        or e.doc_type in ("rule", "utrskill", "txskill", "corskill")
        or (len(parts) >= 4 and parts[3].startswith(_EXEMPT_FRESHNESS_PREFIXES))
    )
    eff_ts = _effective_epoch(e)
    e.mtime_epoch = eff_ts
    age_days = max(0.0, (now_epoch - eff_ts) / 86400.0) if eff_ts > 0 else 90.0
    if age_days <= 7.0:
        score = 0.35
    elif age_days <= 30.0:
        score = 0.22
    elif age_days <= 90.0:
        score = 0.10
    elif age_days <= 180.0:
        score = 0.0
    else:
        score = -0.10
    return max(0.18, score) if is_exempt else score


def _noise_penalty(e: Entry) -> float:
    pen = 0.0
    low_blob = f"{e.rel_path} {e.alias} {e.desc}".lower()
    is_rich_folder = e.size_bytes >= 2500 and e.struct_score >= 0.15
    if (e.doc_type == "folder" or "폴더 folder-note" in low_blob) and not is_rich_folder:
        pen -= 0.65
    if "automated 1:1 command skill" in low_blob:
        pen -= 0.35
    if not e.desc and not e.alias and e.size_bytes < 700:
        pen -= 0.35
    if any(m in low_blob for m in _ARCHIVE_MARKERS):
        pen -= 0.35
    return pen


def assign_quality_scores(
    shard_entries: dict[str, list[Entry]],
) -> tuple[Counter[str], dict[str, int]]:
    """Populate `in_degree`, `quality_score`, and `grade` (S/A/B/C) on every Entry in-place."""
    in_deg, pr = compute_graph_metrics(shard_entries)
    mem_sal = load_memory_salience()
    now_epoch = time.time()
    grade_counts: Counter[str] = Counter()

    for entries in shard_entries.values():
        for e in entries:
            deg = in_deg.get(e.fid, 0) if e.fid else 0
            e.in_degree = deg
            pr_val = pr.get(e.fid, 0.2) if e.fid else 0.15
            graph_bonus = min(0.65, math.log1p(pr_val) * 0.42 + min(0.20, deg * 0.012))

            view_bonus = min(0.25, math.log1p(max(0, e.view_count)) * 0.12)
            worth, cards = mem_sal.get(e.fid, (0.0, 0)) if e.fid else (0.0, 0)
            mem_bonus = min(0.22, worth * 0.18 + min(0.08, cards * 0.008))

            raw_q = (
                0.75
                + _density_score(e)
                + graph_bonus
                + _freshness_score(e, now_epoch)
                + view_bonus
                + mem_bonus
                + (e.authority - 1.0) * 0.30
                + _noise_penalty(e)
            )
            e.quality_score = round(max(0.20, min(2.80, raw_q)), 3)
            if e.quality_score >= 2.25:
                e.grade = "S"
            elif e.quality_score >= 1.80:
                e.grade = "A"
            elif e.quality_score >= 1.40:
                e.grade = "B"
            else:
                e.grade = "C"
            grade_counts[e.grade] += 1

    return in_deg, dict(grade_counts)


def build_df_table(shard_entries: dict[str, list[Entry]], max_terms: int = 12000) -> dict[str, Any]:
    """Build compact corpus document-frequency (DF) map for sub-1ms IDF weighting in Go & Python."""
    df: Counter[str] = Counter()
    total_docs = 0
    for entries in shard_entries.values():
        for e in entries:
            total_docs += 1
            blob = f"{e.filename} {e.alias} {e.desc} {e.headings_tags} {e.logical_folder}".lower()
            seen = set(_TOKEN_RE.findall(blob))
            for tok in seen:
                df[tok] += 1
    top_df = {k: v for k, v in df.most_common(max_terms) if v >= 2}
    return {"total_docs": total_docs, "df": top_df}
