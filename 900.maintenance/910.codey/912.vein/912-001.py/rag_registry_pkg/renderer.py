#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown shard renderer (with S/A/B/C quality grades + Top Highlights), TSV/DF exporter, and SQLite FTS5 builder."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .atlas import render_atlas_markdown
from .concepts import build_concept_thesaurus
from .quality import assign_quality_scores, build_df_table
from .scanner import clean_cell, read_head, scan_vault
from .schema import (
    CONCEPTS_JSON_PATH,
    DATA_REL,
    DF_JSON_PATH,
    FTS_DB_PATH,
    KST,
    META_JSON_PATH,
    RAG_REG_DIR,
    SHARD_BY_ID,
    SHARD_SPECS,
    TSV_INDEX_PATH,
    VAULT_ROOT,
    Entry,
    fid_rel,
    win_long_path,
)

_SHARD_RULE_TOKENS: dict[str, tuple[str, ...]] = {
    "911": ("911", "tcheck", "상태판"),
    "912-001": ("912", "research-tools", "912-001"),
    "912-vein": ("912", "vault-rs", "vault-hub", "vein"),
    "913": ("913", "multi-cli-tabs"),
    "914": ("914", "data"),
    "915": ("915", "code-harness", "raw-guard"),
    "916": ("916", "tools"),
    "921-core": ("920", "921", "skill", "baking"),
    "921-000": ("921", "cskill"),
    "930": ("930", "multi-cli", "932", "939"),
    "940": ("940", "941", "942", "llm-wiki"),
}


def _find_agents_path(shard_id: str, agents_fid: str) -> Path | None:
    if agents_fid:
        rel_dir = fid_rel(agents_fid, vault=VAULT_ROOT)
        if rel_dir and (VAULT_ROOT / rel_dir / "AGENTS.md").is_file():
            return VAULT_ROOT / rel_dir / "AGENTS.md"
    pfx = f"{shard_id[:1]}00." if shard_id[:1].isdigit() else ""
    if pfx:
        for item in VAULT_ROOT.iterdir():
            if item.is_dir() and item.name.startswith(pfx) and (item / "AGENTS.md").is_file():
                return item / "AGENTS.md"
    return None


def _extract_agents_rules(shard_id: str, agents_fid: str) -> list[str]:
    agents_path = _find_agents_path(shard_id, agents_fid)
    if agents_path is None:
        return []
    txt = re.sub(r"^---[\s\S]*?---\s*", "", read_head(agents_path, 8192))
    filter_toks = _SHARD_RULE_TOKENS.get(shard_id, ())
    out: list[str] = []
    in_dont = False
    for raw in txt.splitlines():
        s = re.sub(r"`,\.map\.\*`,?\s*", "", raw.strip())
        if not s or s.startswith("# "):
            continue
        if s.startswith("### "):
            in_dont = "don't" in s.lower()
            out.append(f"- **{s.lstrip('# ').strip()}**")
            continue
        if not s.startswith("- "):
            continue
        if not filter_toks or in_dont or any(t in s.lower() for t in filter_toks):
            out.append(s)
    return out[:14]


def _format_entry_outlink(e: Entry) -> str:
    label = clean_cell(e.alias if (e.alias and len(e.alias) <= 56 and "폴더 folder-note" not in e.alias) else e.filename, 64)
    if e.ext == ".md":
        return f"[[{e.fid}\\|{label}]]" if e.fid else f"[[{e.stem}\\|{label}]]"
    return f"`{e.filename}` (`{e.fid}`)" if e.fid else f"`{e.filename}`"


def _build_shard_frontmatter(spec: dict[str, Any], folders: list[str], folder_fids: dict[str, str], now_str: str, cal_str: str) -> list[str]:
    stem = Path(spec["file"]).stem
    ids_ol: list[str] = ['  - "ragreg0000"  # ,.md.rag.registry.000-index']
    seen = {"ragreg0000"}
    for rfid in spec.get("rules", ()):
        if rfid not in seen:
            ids_ol.append(f'  - "{rfid}"  # constitution')
            seen.add(rfid)
    for fld in folders[:24]:
        ffid = folder_fids.get(fld.lower(), "")
        if ffid and ffid not in seen:
            ids_ol.append(f'  - "{ffid}"  # {fld}')
            seen.add(ffid)
    return [
        "---",
        f'title: "{stem}"',
        "aliases:",
        f'  - "{spec["title"]} 아웃링크 RAG 레지스트리 ({spec["desc"]})"',
        f'file_id: "{spec["fid"]}"',
        "type:",
        '  - "registry"',
        f"calender: {cal_str}",
        f"created_date: {now_str}",
        f'modified_date: "{now_str}"',
        "ids_outlink:",
        *ids_ol,
        "---",
    ]


def _top_quality_lines(entries: list[Entry], limit: int = 12) -> list[str]:
    cands = [e for e in entries if e.doc_type != "folder" and e.grade in ("S", "A")]
    cands.sort(key=lambda x: (-x.quality_score, -x.mtime_epoch, x.filename))
    if not cands:
        return []
    rows = ["", f"### 2. 핵심 고품질 기록 Top {min(limit, len(cands))} (S/A 등급)", "", "| 등급 | 점수 | 파일 아웃링크 | file_id | 1줄 설명 |", "|:---:|---:|:---|:---|:---|"]
    for e in cands[:limit]:
        rows.append(f"| `{e.grade}` | `{e.quality_score:.2f}` | {_format_entry_outlink(e)} | `{e.fid or '-'}` | {clean_cell(e.desc, 100) or '-'} |")
    return rows


def _folder_map_lines(all_folders: list[str], by_folder: dict[str, list[Entry]], skipped_map: dict[str, Counter[str]], folder_fids: dict[str, str]) -> list[str]:
    rows = ["", "### 3. 하위 폴더 아웃링크 지도 (Folder Map)", "", "| 폴더 경로 | Folder ID | 수록 파일 | S/A 고품질 | 비문서/요약 | 대표 설명 |", "|:---|:---|---:|---:|:---|:---|"]
    for fld in all_folders:
        flist = by_folder.get(fld, [])
        ffid = folder_fids.get(fld.lower(), "")
        fld_link = f"[[{ffid}\\|{fld}]]" if ffid else f"`{fld}`"
        sa_cnt = sum(1 for x in flist if x.grade in ("S", "A"))
        sk = skipped_map.get(fld)
        sk_txt = ", ".join(f"{k}:{v}" for k, v in sk.most_common(3)) if sk else "-"
        fnote_desc = next((it.desc or it.alias for it in flist if it.ext == ".md" and it.stem.lower() == fld.rsplit("/", 1)[-1].lower()), "")
        if not fnote_desc and flist:
            fnote_desc = flist[0].desc
        rows.append(f"| {fld_link} | `{ffid or '-'}` | {len(flist)} | {sa_cnt} | `{sk_txt}` | {clean_cell(fnote_desc, 70) or '-'} |")
    return rows


def _render_shard_md(spec: dict[str, Any], entries: list[Entry], skipped_map: dict[str, Counter[str]], folder_fids: dict[str, str], now_str: str, cal_str: str) -> str:
    sid = spec["id"]
    by_folder: dict[str, list[Entry]] = defaultdict(list)
    for e in entries:
        by_folder[e.logical_folder].append(e)
    all_folders = sorted(set(by_folder.keys()) | set(skipped_map.keys()))
    gcnt = Counter(e.grade for e in entries)

    lines = _build_shard_frontmatter(spec, all_folders, folder_fids, now_str, cal_str)
    lines.extend([
        "",
        f"### 1. 도메인 개요 및 규칙 — {spec['title']}",
        "",
        f"- **역할**: {spec['desc']}",
        "- **마스터 목차**: [[ragreg0000|,.md.rag.registry.000-index]]",
        f"- **수록**: `{len(entries)}`건 (S:`{gcnt['S']}` · A:`{gcnt['A']}` · B:`{gcnt['B']}` · C:`{gcnt['C']}`) · **폴더**: `{len(all_folders)}`개 · **갱신**: `{now_str} KST`",
    ])
    rule_links = [f"[[{r}]]" for r in spec.get("rules", ())]
    if rule_links:
        lines.append(f"- **연결 헌법 규칙**: {' · '.join(rule_links)}")

    if sid == "900":
        lines.extend(["", "#### 900번대 세분화 레지스트리 바로가기", "", "| 샤드 번호 | 아웃링크 | 대상 영역 | 설명 |", "|:---|:---|:---|:---|"])
        lines.extend(
            f"| `{sp['id']}` | [[{sp['fid']}\\|{Path(sp['file']).stem}]] | `{sp['title']}` | {clean_cell(sp['desc'], 90)} |"
            for sp in SHARD_SPECS if sp["id"].startswith("9") and sp["id"] != "900"
        )

    agent_rules = _extract_agents_rules(sid, spec.get("agents_fid", ""))
    if agent_rules:
        lines.extend(["", "#### 폴더 규칙 요약 (AGENTS.md 연동)", "", *agent_rules])

    lines.extend(_top_quality_lines(entries))
    lines.extend(_folder_map_lines(all_folders, by_folder, skipped_map, folder_fids))
    lines.extend(["", "### 4. 폴더별 파일 아웃링크 & 1줄 설명 (품질순 정렬)"])
    for fld in all_folders:
        flist = sorted(by_folder.get(fld, []), key=lambda x: (-x.quality_score, -x.mtime_epoch, x.filename))
        if not flist:
            continue
        ffid = folder_fids.get(fld.lower(), "")
        hdr = f"[[{ffid}|{fld}]]" if ffid else f"`{fld}`"
        lines.extend(["", f"#### {hdr} ({len(flist)}건)", "", "| 등급 | 파일 아웃링크 | file_id | 유형 | 1줄 설명 | 연결 아웃링크 |", "|:---:|:---|:---|:---|:---|:---|"])
        for e in flist:
            ol_txt = " · ".join(f"[[{x.split('|', 1)[0]}]]" for x in e.outlinks[:3]) if e.outlinks else "-"
            lines.append(f"| `{e.grade}` | {_format_entry_outlink(e)} | `{e.fid or '-'}` | `{e.doc_type or '-'}` | {clean_cell(e.desc, 105) or '-'} | {ol_txt} |")
    return "\n".join(lines) + "\n"


def _render_master_index(shard_entries: dict[str, list[Entry]], grade_counts: dict[str, int], now_str: str, cal_str: str) -> str:
    total = sum(len(v) for v in shard_entries.values())
    ids_ol = [f'  - "{sp["fid"]}"  # {Path(sp["file"]).stem}' for sp in SHARD_SPECS]
    lines = [
        "---", 'title: ",.md.rag.registry.000-index"', "aliases:",
        '  - "볼트 0-AI 아웃링크 RAG 레지스트리 마스터 목차 (000~500 + 900 세분화 · S/A/B/C 품질 랭킹)"',
        'file_id: "ragreg0000"', "type:", '  - "registry"',
        f"calender: {cal_str}", f"created_date: {now_str}", f'modified_date: "{now_str}"',
        "ids_outlink:", *ids_ol, "---", "",
        "### 1. 0-AI 초고속 아웃링크 RAG 레지스트리 마스터 목차 (6-Axis Quality Ranking)", "",
        "- **목적**: 벡터 DB·임베딩·리랭커 AI·로컬 AI 없이 **IDF 핵심어 정밀도 + 6축 품질 점수(밀도·구조·2-hop PageRank·최신성·조회/기억활성화·껍데기 감점)** 로 가장 질 좋은 기록을 `<100ms` 안에 조회하는 단일 정본.",
        f"- **총 수록**: `{total}`건 (S:`{grade_counts.get('S', 0)}` · A:`{grade_counts.get('A', 0)}` · B:`{grade_counts.get('B', 0)}` · C:`{grade_counts.get('C', 0)}`) · **갱신**: `{now_str} KST`",
        '- **즉시 명령**: `trag "<검색어>"` · `trag "<검색어>" --min-grade A` · `trag "<검색어>" --shard 921-core` · `trag shard 916`',
        "", "### 2. 번호별 레지스트리 샤드 라우팅 표 (000~500 · 900 세분화)", "",
        "| 샤드 ID | 아웃링크 (클릭 열람) | file_id | 수록 | S/A 고품질 | 대상 폴더 & 역할 |", "|:---|:---|:---|---:|---:|:---|",
    ]
    for sp in SHARD_SPECS:
        elist = shard_entries.get(sp["id"], [])
        sa = sum(1 for x in elist if x.grade in ("S", "A"))
        stem = Path(sp["file"]).stem
        lines.append(f"| `{sp['id']}` | [[{sp['fid']}\\|{stem}]] | `{sp['fid']}` | {len(elist)} | {sa} | **{sp['title']}** — {sp['desc']} |")
    lines.extend(render_atlas_markdown())
    return "\n".join(lines) + "\n"


def _render_folder_note(now_str: str, cal_str: str) -> str:
    return (
        f'---\ntitle: "rag-registry"\naliases:\n  - "rag-registry 폴더 folder-note. 0-AI 아웃링크 RAG 레지스트리 보관소."\n'
        f'file_id: "ragregdir0"\nfolder_path: "[[{DATA_REL}/rag-registry/rag-registry]]"\ntype:\n  - "folder"\n'
        f'calender: {cal_str}\ncreated_date: {now_str}\nmodified_date: "{now_str}"\nids_outlink:\n'
        f'  - "8rhnifpzxq"  # data-root\n  - "ragreg0000"  # ,.md.rag.registry.000-index\n---\n\n'
        "### 1. 개요\n\n"
        "- 벡터 DB·임베딩·리랭커·로컬 AI 없이 볼트 전체 폴더 규칙·파일명·1줄 설명·S/A/B/C 품질 랭킹을 초고속 조회하는 번호별 마크다운 RAG 레지스트리 보관소입니다.\n"
        "- 마스터 목차: [[ragreg0000|,.md.rag.registry.000-index]]\n"
    )


def _build_derived_indexes(shard_entries: dict[str, list[Entry]], now_str: str) -> tuple[int, int]:
    df_payload = build_df_table(shard_entries)
    tmp_df = DF_JSON_PATH.with_suffix(".json.tmp")
    tmp_df.write_text(json.dumps(df_payload, ensure_ascii=False), encoding="utf-8", newline="\n")
    os.replace(win_long_path(tmp_df), win_long_path(DF_JSON_PATH))

    concepts_map = build_concept_thesaurus(shard_entries)

    rows: list[tuple[Any, ...]] = []
    tsv_lines: list[str] = []
    for sid, entries in shard_entries.items():
        sfile = SHARD_BY_ID[sid]["file"]
        for e in entries:
            ol_str = " ".join(e.outlinks)
            mtime_day = int(e.mtime_epoch // 86400) if e.mtime_epoch > 0 else 0
            rows.append((sid, sfile, e.logical_folder, e.rel_path, e.filename, e.stem, e.fid, e.doc_type, e.alias, e.desc, e.headings_tags, e.body_keywords, ol_str, e.authority, e.in_degree, e.quality_score, e.grade, mtime_day))
            safe = [str(x).replace("\t", " ").replace("\r", " ").replace("\n", " ") for x in (sid, sfile, e.logical_folder, e.rel_path, e.filename, e.fid, e.doc_type, e.alias, e.desc, e.headings_tags, ol_str, f"{e.authority:.2f}", str(e.in_degree), f"{e.quality_score:.3f}", e.grade, str(mtime_day), e.body_keywords)]
            tsv_lines.append("\t".join(safe))

    tmp_tsv = TSV_INDEX_PATH.with_suffix(".tsv.tmp")
    tmp_tsv.write_text("\n".join(tsv_lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(win_long_path(tmp_tsv), win_long_path(TSV_INDEX_PATH))

    tmp_db = FTS_DB_PATH.with_suffix(".db.tmp")
    if tmp_db.exists():
        tmp_db.unlink()
    conn = sqlite3.connect(str(tmp_db))
    try:
        conn.execute("PRAGMA journal_mode=OFF")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("CREATE TABLE docs (id INTEGER PRIMARY KEY, shard_id TEXT NOT NULL, shard_file TEXT NOT NULL, logical_folder TEXT NOT NULL, rel_path TEXT NOT NULL, filename TEXT NOT NULL, stem TEXT NOT NULL, file_id TEXT NOT NULL, doc_type TEXT NOT NULL, alias TEXT NOT NULL, desc TEXT NOT NULL, headings_tags TEXT NOT NULL, body_keywords TEXT NOT NULL, outlinks TEXT NOT NULL, authority REAL NOT NULL, in_degree INTEGER NOT NULL, quality_score REAL NOT NULL, grade TEXT NOT NULL, mtime_day INTEGER NOT NULL)")
        conn.execute("CREATE VIRTUAL TABLE docs_fts USING fts5(filename, stem, alias, desc, headings_tags, body_keywords, logical_folder, outlinks, file_id, content='docs', content_rowid='id', tokenize='unicode61 remove_diacritics 2 tokenchars ''-_''')")
        conn.execute("CREATE INDEX idx_docs_shard ON docs(shard_id)")
        conn.execute("CREATE INDEX idx_docs_fid ON docs(file_id)")
        conn.execute("CREATE INDEX idx_docs_grade ON docs(grade)")
        conn.executemany("INSERT INTO docs(shard_id, shard_file, logical_folder, rel_path, filename, stem, file_id, doc_type, alias, desc, headings_tags, body_keywords, outlinks, authority, in_degree, quality_score, grade, mtime_day) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        conn.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
        conn.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        conn.execute("INSERT INTO meta(k, v) VALUES ('built_at', ?), ('total_docs', ?), ('concept_keys', ?)", (now_str, str(len(rows)), str(len(concepts_map))))
        conn.commit()
    finally:
        conn.close()
    os.replace(win_long_path(tmp_db), win_long_path(FTS_DB_PATH))
    return len(rows), len(concepts_map)


def build_all() -> dict[str, Any]:
    t0 = time.perf_counter()
    now_dt = datetime.now(KST)
    now_str = now_dt.strftime("%Y-%m-%dT%H:%M")
    cal_str = now_dt.strftime("%Y-%m-%d")

    shard_entries, folder_skipped, folder_fids = scan_vault()
    _, grade_counts = assign_quality_scores(shard_entries)
    RAG_REG_DIR.mkdir(parents=True, exist_ok=True)
    (RAG_REG_DIR / "rag-registry.md").write_text(_render_folder_note(now_str, cal_str), encoding="utf-8", newline="\n")

    written: list[dict[str, Any]] = []
    idx_txt = _render_master_index(shard_entries, grade_counts, now_str, cal_str)
    (RAG_REG_DIR / ",.md.rag.registry.000-index.md").write_text(idx_txt, encoding="utf-8", newline="\n")
    written.append({"id": "000-index", "file": ",.md.rag.registry.000-index.md", "bytes": len(idx_txt.encode("utf-8")), "entries": sum(len(v) for v in shard_entries.values())})

    for sp in SHARD_SPECS:
        sid = sp["id"]
        entries = shard_entries.get(sid, [])
        md_txt = _render_shard_md(sp, entries, folder_skipped.get(sid, {}), folder_fids, now_str, cal_str)
        (RAG_REG_DIR / sp["file"]).write_text(md_txt, encoding="utf-8", newline="\n")
        written.append({"id": sid, "file": sp["file"], "bytes": len(md_txt.encode("utf-8")), "entries": len(entries)})

    total, concept_keys = _build_derived_indexes(shard_entries, now_str)
    meta = {
        "ok": True,
        "mode": "0-ai-outlink-rag-registry-v3-semantic-graph",
        "built_at_kst": now_str,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "registry_dir": str(RAG_REG_DIR.relative_to(VAULT_ROOT)).replace("\\", "/"),
        "tsv_index": str(TSV_INDEX_PATH.relative_to(VAULT_ROOT)).replace("\\", "/"),
        "tsv_kb": round(TSV_INDEX_PATH.stat().st_size / 1024.0, 1) if TSV_INDEX_PATH.is_file() else 0.0,
        "df_kb": round(DF_JSON_PATH.stat().st_size / 1024.0, 1) if DF_JSON_PATH.is_file() else 0.0,
        "concepts_kb": round(CONCEPTS_JSON_PATH.stat().st_size / 1024.0, 1) if CONCEPTS_JSON_PATH.is_file() else 0.0,
        "concept_keys": concept_keys,
        "fts_db": str(FTS_DB_PATH.relative_to(VAULT_ROOT)).replace("\\", "/"),
        "fts_db_kb": round(FTS_DB_PATH.stat().st_size / 1024.0, 1) if FTS_DB_PATH.is_file() else 0.0,
        "total_docs": total,
        "grade_counts": grade_counts,
        "shards": written,
    }
    META_JSON_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return meta
