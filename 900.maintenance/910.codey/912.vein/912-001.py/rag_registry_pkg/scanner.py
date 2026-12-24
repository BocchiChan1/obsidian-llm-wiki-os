#!/usr/bin/env python3
"""Fast single-pass vault scanner and lightweight 8KB metadata/structure extractor."""
from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from .schema import (
    GENERIC_HEADINGS,
    JSON_DIR_REL,
    SKIP_DIRS,
    TEXT_EXTS,
    VAULT_ROOT,
    Entry,
)

_SYSTEM_FILES: frozenset[str] = frozenset({"desktop.ini", ".gitkeep", ".nomedia", ".stignore", "thumbs.db"})
_CODE_EXTS: frozenset[str] = frozenset({".py", ".rs", ".go", ".mjs", ".ts", ".tsx", ".js", ".bat", ".ps1", ".vbs", ".ahk"})
_TOOLS_SKIP_SUFFIXES: tuple[str, ...] = (".min.js", ".min.css", ".map", ".lock", ".wasm", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".woff2", ".ttf")
_TOOLS_KEEP_EXTS: frozenset[str] = frozenset({".py", ".ts", ".tsx", ".js", ".mjs", ".go", ".rs", ".md", ".yaml", ".yml", ".json", ".bat", ".ps1"})
_DATA_PRUNED: frozenset[str] = frozenset({"lance", "onnx", "_runtime", "handwriting-research-samples", "mnemonic-corpus", "wd-eva", "kagami-24k"})
_MD_SHARDS: frozenset[str] = frozenset({"000", "100", "200", "300", "400", "500", "900", "921-core", "921-000", "930", "940"})


def clean_cell(text: str, max_len: int = 130) -> str:
    s = re.sub(r"[\r\n\t]+", " ", text or "")
    s = s.replace("|", "/").replace("`", "'")
    s = re.sub(r"\s{2,}", " ", s).strip()
    return (s[: max_len - 1].rstrip() + "…") if len(s) > max_len else s


def read_head(path: Path, max_bytes: int = 8192) -> str:
    try:
        with path.open("rb") as fh:
            return fh.read(max_bytes).decode("utf-8", errors="replace")
    except OSError:
        return ""


def _parse_yaml_type(fm: str) -> str:
    m_blk = re.search(r'(?m)^type\s*:\s*\r?\n\s*-\s*["\']?([a-zA-Z0-9_-]+)', fm)
    if m_blk:
        return m_blk.group(1).lower()
    m_inl = re.search(r'(?m)^type\s*:\s*\[?\s*["\']?([a-zA-Z0-9_-]+)', fm)
    return m_inl.group(1).lower() if m_inl else ""


def _parse_yaml_list_tokens(fm: str, key: str, limit: int = 6) -> list[str]:
    out: list[str] = []
    m_blk = re.search(rf"(?m)^{key}\s*:\s*\r?\n((?:\s*-\s*.+\r?\n?)+)", fm)
    if m_blk:
        for ln in m_blk.group(1).splitlines()[:limit]:
            val = re.sub(r"^\s*-\s*", "", ln).strip().strip('"').strip("'")
            if val and not val.startswith("file_id:"):
                out.append(val)
    else:
        m_inl = re.search(rf'(?m)^{key}\s*:\s*\[([^\]]+)\]', fm)
        if m_inl:
            for item in m_inl.group(1).split(",")[:limit]:
                val = item.strip().strip('"').strip("'")
                if val:
                    out.append(val)
    return out


def _parse_fm_fields(fm: str, stem: str) -> tuple[str, str, str, list[str], list[str], int, list[str]]:
    m_fid = re.search(r'(?m)^file_id\s*:\s*["\']?([a-zA-Z0-9_-]{4,32})["\']?', fm)
    fid = m_fid.group(1) if m_fid else ""
    doc_type = _parse_yaml_type(fm)

    m_title = re.search(r'(?m)^title\s*:\s*["\']?(.+?)["\']?\s*$', fm)
    fm_title = m_title.group(1).strip().strip('"').strip("'") if m_title else ""

    raw_aliases = _parse_yaml_list_tokens(fm, "aliases", limit=24)
    valid_aliases: list[str] = [
        val
        for val in raw_aliases
        if val != stem and len(val) >= 3 and not re.fullmatch(r"[a-z0-9]{8,12}", val)
    ]

    alias = valid_aliases[0] if valid_aliases else ""
    if not alias and fm_title and fm_title != stem and len(fm_title) >= 3:
        alias = fm_title
    elif alias and not re.search(r"[가-힣]", alias):
        ko_cand = ""
        if fm_title and re.search(r"[가-힣]", fm_title) and "폴더 folder-note" not in fm_title:
            ko_cand = re.sub(r"\s*\([^)]*\)\s*$", "", fm_title).strip()
        if not ko_cand:
            for val in valid_aliases[1:]:
                if re.search(r"[가-힣]", val) and "폴더 folder-note" not in val:
                    ko_cand = val
                    break
        if ko_cand:
            if alias.lower() in ko_cand.lower():
                alias = clean_cell(ko_cand, 56)
            else:
                alias = clean_cell(f"{alias} · {ko_cand}", 56)

    extra_aliases: list[str] = []
    if fm_title and fm_title != stem and "폴더 folder-note" not in fm_title:
        extra_aliases.append(fm_title)
    for val in raw_aliases:
        if val != stem and len(val) >= 3 and "폴더 folder-note" not in val:
            extra_aliases.append(val)

    outlinks: list[str] = []
    m_ol = re.search(r"(?m)^ids_outlink\s*:\s*\r?\n((?:\s*-\s*.+\r?\n?)+)", fm)
    if m_ol:
        for ln in m_ol.group(1).splitlines()[:8]:
            m_id = re.search(r'^\s*-\s*["\']?([a-zA-Z0-9_-]{4,24})["\']?(?:\s*#\s*(.+))?', ln)
            if m_id:
                cmt = (m_id.group(2) or "").strip()
                outlinks.append(f"{m_id.group(1)}|{cmt}" if cmt else m_id.group(1))

    m_vc = re.search(r'(?m)^(?:view_count|views)\s*:\s*["\']?(\d+)', fm)
    view_count = int(m_vc.group(1)) if m_vc else 0

    tags: list[str] = []
    for k in ("tags", "matter", "personality"):
        tags.extend(_parse_yaml_list_tokens(fm, k, limit=4))
    return fid, doc_type, alias, extra_aliases, outlinks, view_count, tags


def _extract_headings_and_struct(body: str) -> tuple[list[str], float]:
    headings: list[str] = []
    tables = 0
    fences = 0
    callouts = 0
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("#"):
            htxt = re.sub(r"^#+\s*", "", s).strip()
            hclean = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", htxt).strip()
            if hclean.lower() not in GENERIC_HEADINGS and len(hclean) >= 3 and len(headings) < 6:
                headings.append(htxt[:65])
        elif s.startswith(("|:---", "|---")):
            tables += 1
        elif s.startswith("```"):
            fences += 1
        elif s.startswith("> [!"):
            callouts += 1
    body_low = body.lower()
    verified_bonus = 0.08 if any(m in body_low for m in ("ssot", "guardian", "final_pass", "verified", "정본")) else 0.0
    struct = min(0.35, len(headings) * 0.04 + min(2, tables) * 0.07 + min(2, fences // 2) * 0.05 + min(2, callouts) * 0.04 + verified_bonus)
    return headings, round(struct, 3)


_BODY_STOP: frozenset[str] = frozenset({
    "https", "http", "www", "com", "org", "true", "false", "none", "null", "note", "file",
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "have", "not", "can",
    "use", "using", "into", "your", "more", "than", "also", "when", "what", "which", "will",
    "should", "must", "only", "about", "been", "were", "their", "they", "them", "then",
    "그리고", "하지만", "또는", "대한", "위해", "있는", "하는", "입니다", "합니다", "에서",
    "으로", "통해", "경우", "기준", "내용", "관련", "사용", "진행", "확인", "적용", "필요",
    "가능", "문제", "방식", "단계", "결과", "목록", "요약", "설명", "정리", "예시", "참고",
    "있다", "없다", "된다", "한다", "해야", "않고", "때문", "모든", "가장", "매우", "직접",
})
_BODY_TOK_RE = re.compile(r"[가-힣]{2,12}|[a-zA-Z][a-zA-Z0-9_-]{2,26}")


def _extract_body_keywords(body: str, already_low: str, limit: int = 20) -> str:
    """Extract top-N distinctive full-body keywords (up to 64KB) excluding code blocks, URLs, and heading duplicates."""
    if not body:
        return ""
    cleaned = re.sub(r"```[\s\S]*?```", " ", body)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"\[\[[^\]]+\]\]", " ", cleaned)
    cnt: Counter[str] = Counter()
    for raw in _BODY_TOK_RE.findall(cleaned):
        t = raw.lower().strip("_-")
        if len(t) < 2 or t in _BODY_STOP or t.isdigit():
            continue
        if len(t) >= 3 and re.search(r"[가-힣]", t):
            for sfx in ("에서는", "으로는", "에서", "으로", "에게", "까지", "부터", "은", "는", "이", "가", "을", "를", "의", "에", "도", "만", "로"):
                if t.endswith(sfx) and len(t) - len(sfx) >= 2:
                    t = t[: -len(sfx)]
                    break
        if t in _BODY_STOP or t in already_low:
            continue
        cnt[t] += 1
    if not cnt:
        return ""
    # Prefer terms appearing >=2 times, or longer distinctive terms when note is short
    top = [w for w, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))[:limit]]
    return clean_cell(" ".join(top), 240)


def _extract_alias_keywords(extra_aliases: list[str], already_low: str, limit: int = 12) -> list[str]:
    """Extract unique bilingual tokens from YAML title & secondary aliases not yet in primary metadata."""
    if not extra_aliases:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in _BODY_TOK_RE.findall(" ".join(extra_aliases)):
        t = raw.lower().strip("_-")
        if len(t) < 2 or t in _BODY_STOP or t.isdigit() or t in seen or t in already_low:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def parse_md_meta(path: Path) -> tuple[str, str, str, str, str, str, list[str], float, int]:
    head = read_head(path, 65536)
    if not head:
        return "", "", "", "", "", "", [], 0.0, 0
    fid, doc_type, alias, view_count, body = "", "", "", 0, head
    extra_aliases: list[str] = []
    outlinks: list[str] = []
    tags: list[str] = []
    if head.startswith("---"):
        m_fm = re.match(r"^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)", head[:12288])
        if m_fm:
            fid, doc_type, alias, extra_aliases, outlinks, view_count, tags = _parse_fm_fields(m_fm.group(1), path.stem)
            body = head[m_fm.end() :]
    headings, struct_score = _extract_headings_and_struct(body[:16384])
    top_heading = headings[0] if headings else ""
    parts: list[str] = []
    if alias and "폴더 folder-note" not in alias:
        parts.append(alias)
    if top_heading and top_heading not in alias:
        parts.append(top_heading)
    if not parts and alias:
        parts.append(alias)
    ht_tokens = list(dict.fromkeys([*headings[:5], *tags[:8]]))
    headings_tags = clean_cell(" | ".join(ht_tokens), 260)
    desc_str = clean_cell(" · ".join(parts), 130)
    already_low = f"{path.stem} {alias} {desc_str} {headings_tags}".lower()
    alias_kw = _extract_alias_keywords(extra_aliases, already_low, limit=12)
    body_only_kw = _extract_body_keywords(body, f"{already_low} {' '.join(alias_kw)}", limit=20)
    body_kw = clean_cell(" ".join([*alias_kw, *body_only_kw.split()]), 240) if alias_kw else body_only_kw
    return fid, doc_type, alias, desc_str, headings_tags, body_kw, outlinks, struct_score, view_count


def _extract_py_doc(head: str, filename: str) -> str:
    m_doc = re.search(r'(?:"""|\'\'\')([\s\S]{3,600}?)(?:"""|\'\'\')', head)
    if not m_doc:
        return ""
    skip_pfx = ("file_id", "usage:", "사용법", "=====", "-----", "# @", "[1. spec")
    for ln in m_doc.group(1).splitlines():
        s = ln.strip()
        if not s or s.lower().startswith(skip_pfx) or s.lower() == filename.lower() or s.endswith("==="):
            continue
        s = re.sub(r"^" + re.escape(filename) + r"\s*[—–-]+\s*", "", s, flags=re.IGNORECASE)
        if len(s) >= 4:
            return s
    return ""


def _extract_code_header_file_id(head: str, ext: str, filename: str) -> str:
    """Extract canonical file_id strictly from leading module docstring or top comment headers (never test/code string literals)."""
    if filename.lower().startswith("test_"):
        return ""
    if ext == ".py":
        m_doc = re.match(
            r'\A\ufeff?(?:#![^\n]*\r?\n)?(?:#[^\n]*\r?\n|[ \t]*\r?\n)*(?:[rRuUfF]?"""([\s\S]{1,2000}?)"""|[rRuUfF]?\'\'\'([\s\S]{1,2000}?)\'\'\')',
            head,
        )
        if m_doc:
            doc_body = m_doc.group(1) or m_doc.group(2) or ""
            m_fid = re.search(r'(?m)^[ \t]*file_id\s*:\s*["\']([a-zA-Z0-9_-]{4,32})["\'][ \t]*$', doc_body)
            if m_fid:
                return m_fid.group(1)
        for ln in head.splitlines()[:25]:
            s = ln.strip()
            if not s:
                continue
            if not s.startswith("#"):
                break
            m_fid = re.match(r'^#\s*file_id\s*[:=]\s*["\']([a-zA-Z0-9_-]{4,32})["\']\s*$', s)
            if m_fid:
                return m_fid.group(1)
        return ""
    for ln in head.splitlines()[:25]:
        s = ln.strip()
        if not s:
            continue
        m_fid = re.match(r'^(?:#|//|--|;|REM\s+|::)\s*file_id\s*[:=]\s*["\']([a-zA-Z0-9_-]{4,32})["\']', s, re.IGNORECASE)
        if m_fid:
            return m_fid.group(1)
    return ""


def parse_code_meta(path: Path) -> tuple[str, str, str, float]:
    head = read_head(path, 4096)
    if not head:
        return "", "", "", 0.0
    ext = path.suffix.lower()
    fid = _extract_code_header_file_id(head, ext, path.name)
    desc = _extract_py_doc(head, path.name) if ext == ".py" else ""
    if not desc:
        skip_s = ("#!", "# -*-", "@echo", "setlocal", "from __future__", "import ", "package ", "use ", "// @", "# @")
        for ln in head.splitlines()[:30]:
            s = ln.strip()
            if not s or s.startswith(skip_s):
                continue
            cand = ""
            if ext in (".bat", ".cmd"):
                m_r = re.match(r"^(?:REM|::)\s*(.+)$", s, re.IGNORECASE)
                cand = m_r.group(1).strip(" =-") if m_r else ""
            elif s.startswith(("#", "//", ";", "--")):
                cand = s.lstrip("#/; -=").strip()
            if len(cand) >= 4 and not cand.lower().startswith(("file_id", "coding", "spec-list", "plane:", "archetype:")):
                desc = cand
                break
    defs = re.findall(r"(?m)^(?:def|class|func|pub fn|fn)\s+([a-zA-Z_][a-zA-Z0-9_]{2,32})", head)[:6]
    has_spec = 0.12 if "@spec-list:start" in head else 0.0
    struct = min(0.32, len(defs) * 0.04 + has_spec + (0.08 if desc else 0.0))
    return fid, clean_cell(desc, 120), clean_cell(" ".join(defs), 140), round(struct, 3)


def load_folder_id_map() -> dict[str, str]:
    p = VAULT_ROOT / JSON_DIR_REL / ",.json.folder-file-id-map.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, ValueError):
        return {}
    by_path: dict[str, str] = {}
    id_map = data.get("id_to_path") if isinstance(data, dict) else None
    if isinstance(id_map, dict):
        for fid, rel in id_map.items():
            rp = str(rel or "").replace("\\", "/").strip("/")
            if rp:
                by_path[rp.lower()] = str(fid)
        return by_path
    return by_path


def _classify_910(parts: list[str], folder_rel: str) -> tuple[str, str]:
    if len(parts) == 3:
        return "900", folder_rel
    l3 = parts[2]
    for pfx, sid in (("911.", "911"), ("913.", "913"), ("914.", "914"), ("915.", "915"), ("916.", "916")):
        if l3.startswith(pfx):
            return sid, folder_rel
    if l3.startswith("912."):
        return ("912-001" if len(parts) >= 4 and parts[3].startswith("912-001.") else "912-vein"), folder_rel
    return "900", folder_rel


def classify_shard(rel_posix: str) -> tuple[str, str]:
    parts = rel_posix.split("/")
    top = parts[0]
    if top.startswith("900.") and len(parts) >= 5 and parts[1].startswith("940.") and parts[2].startswith("941."):
        raw_dom = parts[3]
        logical = "/".join(parts[3:-1])
        for num in ("000", "100", "200", "300", "400"):
            if raw_dom.startswith(f"{num}."):
                return num, logical
        return "940", "/".join(parts[:-1])

    folder_rel = "/".join(parts[:-1]) if len(parts) > 1 else "."
    for num in ("000", "100", "200", "300", "400", "500"):
        if top.startswith(f"{num}."):
            return num, folder_rel
    if not top.startswith("900."):
        return "", ""
    if len(parts) == 2:
        return "900", top
    l2 = parts[1]
    if l2.startswith("910."):
        return _classify_910(parts, folder_rel)
    if l2.startswith("920."):
        is_cskill = len(parts) >= 4 and parts[2].startswith("921.") and parts[3].startswith("921-000.")
        return ("921-000" if is_cskill else "921-core"), folder_rel
    if l2.startswith("930."):
        return "930", folder_rel
    if l2.startswith("940."):
        return "940", folder_rel
    return "900", folder_rel


def authority_for(shard_id: str, parts: list[str], fn_low: str) -> float:
    if fn_low == "agents.md":
        return 2.3
    if len(parts) >= 4 and parts[2].startswith("921."):
        l4 = parts[3]
        for pfx, score in (("921-800.", 2.2), ("921-500.", 2.05), ("921-300.", 1.85), ("921-400.", 1.85), ("921-200.", 1.65), ("921-100.", 1.65)):
            if l4.startswith(pfx):
                return score
    if shard_id in ("916", "915"):
        return 1.7
    if shard_id == "912-001" and fn_low.startswith(",.py."):
        return 1.55
    return 1.5 if shard_id == "500" else (1.15 if shard_id == "921-000" else 1.0)


def _skip_for_shard(shard_id: str, low_parts: list[str], fn_low: str, ext: str) -> tuple[bool, str]:
    if shard_id == "914":
        if ext in (".sqlite", ".db", ".json", ".yaml", ".yml", ".md", ".xml") and not any(p in _DATA_PRUNED for p in low_parts) and not fn_low.endswith((".jsonl", ".manifest.json")):
            return False, ""
        return True, f"data_{ext or 'bin'}"
    if shard_id == "916":
        if fn_low.endswith(_TOOLS_SKIP_SUFFIXES) or any(p in ("public", "assets", "icons") for p in low_parts) or ext not in _TOOLS_KEEP_EXTS:
            return True, "asset"
        return (True, "asset") if (fn_low in ("package-lock.json", "tsconfig.json", "manifest.json") and "mobile-plugins" in low_parts) else (False, "")
    if shard_id in ("912-001", "915", "911"):
        if ext in (".py", ".md", ".json", ".yaml", ".yml") and not (shard_id == "911" and ext == ".json"):
            return False, ""
        return True, f"other_{ext or 'bin'}"
    if shard_id == "912-vein":
        return (False, "") if (ext in TEXT_EXTS or ext in (".json", ".txt", ".csv", ".npz")) else (True, f"other_{ext or 'bin'}")
    if shard_id == "913":
        return (False, "") if ext in (".bat", ".ps1", ".vbs", ".xml", ".ahk", ".md") else (True, f"other_{ext or 'bin'}")
    if shard_id in _MD_SHARDS:
        if ext in (".md", ".base") or (shard_id == "921-core" and ext in (".yaml", ".yml", ".json")) or (shard_id == "900" and ext == ".py"):
            return False, ""
        return True, f"media_{ext or 'bin'}"
    return True, "other"


def should_skip_file(shard_id: str, parts: list[str], filename: str) -> tuple[bool, str]:
    fn_low = filename.lower()
    ext = Path(filename).suffix.lower()
    low_parts = [p.lower() for p in parts[:-1]]
    if fn_low in _SYSTEM_FILES:
        return True, "system"
    if "rag-registry" in low_parts and (fn_low.startswith((",.md.rag.registry.", ",.json.rag-registry-")) or ext in (".db", ".tsv")):
        return True, "self"
    if any(p.startswith("919.") for p in low_parts):
        return True, "logs"
    if any(p.startswith("921-900.") or p == "cold-archive" for p in low_parts):
        return True, "skill_cold_archive_or_logs"
    if shard_id == "930" and any(p.startswith(("939.", "932-099.")) or p == "dispatch" for p in low_parts):
        return True, "agent_archive_or_logs"
    if shard_id == "940" and any(p.startswith("949.") for p in low_parts):
        return True, "logs"
    if any(re.search(r"(?:^|-)backup-\d{8}", p) for p in low_parts):
        return True, "backup_snapshot"
    if "webchat-refine-rsi" in low_parts and "snapshots" in low_parts:
        return True, "rsi_snapshot"
    return _skip_for_shard(shard_id, low_parts, fn_low, ext)


def _pruned_subtree(parts: tuple[str, ...]) -> str:
    if len(parts) < 3 or not parts[0].startswith("900."):
        return ""
    if parts[1].startswith("910.") and parts[2].startswith("919."):
        return "900"
    if len(parts) >= 4 and parts[1].startswith("920.") and parts[2].startswith("921.") and parts[3].lower().startswith("921-900."):
        return "921-core"
    if parts[1].startswith("930.") and parts[2].startswith("939."):
        return "930"
    if len(parts) >= 4 and parts[1].startswith("910.") and parts[2].startswith("914.") and parts[3].lower() in _DATA_PRUNED:
        return "914"
    return ""


def _build_entry(full_path: Path, rel_posix: str, shard_id: str, logical_folder: str, folder_fids: dict[str, str]) -> Entry:
    ext = full_path.suffix.lower()
    fn = full_path.name
    stem = full_path.stem
    try:
        st = full_path.stat()
        sz, mt = int(st.st_size), float(st.st_mtime)
    except OSError:
        sz, mt = 0, 0.0

    fid, dtype, alias, desc, htags, bkw, struct_s, views = "", "", "", "", "", "", 0.0, 0
    outlinks: list[str] = []
    if ext == ".md":
        fid, dtype, alias, desc, htags, bkw, outlinks, struct_s, views = parse_md_meta(full_path)
        if stem.lower() == full_path.parent.name.lower():
            if not dtype:
                dtype = "folder"
            if fid:
                folder_fids.setdefault(logical_folder.lower(), fid)
    elif ext in _CODE_EXTS:
        fid, desc, htags, struct_s = parse_code_meta(full_path)
        dtype = ext.lstrip(".")
    else:
        dtype = ext.lstrip(".") or "file"
    auth = authority_for(shard_id, rel_posix.split("/"), fn.lower())
    return Entry(shard_id, logical_folder, rel_posix, fn, stem, ext, fid, dtype, alias, desc, htags, bkw, outlinks, auth, sz, mt, struct_s, views)


def scan_vault() -> tuple[dict[str, list[Entry]], dict[str, dict[str, Counter[str]]], dict[str, str]]:
    folder_fids = load_folder_id_map()
    shard_entries: dict[str, list[Entry]] = defaultdict(list)
    folder_skipped: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))

    for root_fn in ("VAULT.md", "space.md", "GEMINI.md", "CLAUDE.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
        rp = VAULT_ROOT / root_fn
        if rp.is_file():
            st = rp.stat()
            rfid, dtype, alias, desc, htags, bkw, r_ols, struct_s, views = parse_md_meta(rp)
            shard_entries["900"].append(Entry("900", "(vault-root)", root_fn, root_fn, rp.stem, ".md", rfid, dtype or "cli", alias, desc or f"루트 전역 규칙 ({root_fn})", htags, bkw, r_ols, 2.5, int(st.st_size), float(st.st_mtime), struct_s, views))

    for dirpath, dirnames, filenames in os.walk(VAULT_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d.lower() not in SKIP_DIRS and not d.startswith((".", "_archived")))
        parts = Path(dirpath).relative_to(VAULT_ROOT).parts
        if not parts:
            continue
        if not re.match(r"^(?:000|100|200|300|400|500|900)\.", parts[0]):
            dirnames[:] = []
            continue
        rel_dir_posix = Path(dirpath).relative_to(VAULT_ROOT).as_posix()
        pruned_sid = _pruned_subtree(parts)
        if pruned_sid:
            folder_skipped[pruned_sid][rel_dir_posix]["summarized_subtree"] += sum(len(fs) for _, _, fs in os.walk(dirpath))
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            rel_posix = f"{rel_dir_posix}/{fn}"
            shard_id, logical_folder = classify_shard(rel_posix)
            if not shard_id:
                continue
            skip, bucket = should_skip_file(shard_id, rel_posix.split("/"), fn)
            if skip:
                if bucket not in ("system", "self"):
                    folder_skipped[shard_id][logical_folder][bucket] += 1
                continue
            shard_entries[shard_id].append(_build_entry(Path(dirpath) / fn, rel_posix, shard_id, logical_folder, folder_fids))

    return shard_entries, folder_skipped, folder_fids
