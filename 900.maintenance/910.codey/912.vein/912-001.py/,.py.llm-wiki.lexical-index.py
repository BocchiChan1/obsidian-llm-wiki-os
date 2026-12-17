#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
,.py.llm-wiki.lexical-index.py — External SQLite BM25 Lexical Index Sidecar for 940.llm-wiki
file_id: "pyllmwklex"

Stores inverted postings & packed TF blobs strictly OUTSIDE the vault at:
  %LOCALAPPDATA%\\VaultCli\\cache\\llm_wiki_lexical.sqlite3
so Git, Syncthing, raw-guard, and mobile projection see zero churn.

Key design guarantees (SPEC-LLM-WIKI-OSK-UPGRADE.md Step 2):
  - Windows msvcrt.locking exclusive write lock + URI ?mode=ro concurrent reads
  - 0-parse fast skip for sealed unchanged files + 2s racy-mtime window
  - O(|V|) avg_idf calculation directly from terms(df) (zero full-corpus BLOB unpack)
  - Korean 1-syllable preservation + particle stripping + 2-char bigrams + PMEST v2 dual-slug tokens
  - Normative body_sha256 cached per file for Step 4 recheck-tracker reuse
  - Instant 1-second rollback via VAULT_NO_LEXICAL_SQLITE=1
"""
# @spec-list:start
# - plane: data
# - archetype: engine
# - mechanics: index, query, cache
# - resource: vault-md, sqlite-cache
# - binding: obsidian, llm-wiki
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, exit-012, anchor-vault-root, utf8-lf
# @spec-list:end
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import struct
import sys
import tempfile
import time
import uuid
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def _load_fid_resolver_mod() -> Any:
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = next(
        (
            p
            for p in _fid_Path(__file__).resolve().parents
            if (p / "VAULT.md").is_file()
            or (p / "space.md").is_file()
            or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
        ),
        _fid_Path(__file__).resolve().parents[4],
    )
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    _m = _fid_iu.module_from_spec(_sp)
    _fid_sys.modules[_sp.name] = _m
    _sp.loader.exec_module(_m)
    return _m


def _fid_rel(fid: str, fallback: str, vault: Path | None = None) -> str:
    return str(_load_fid_resolver_mod().rel_dir_by_id(fid, fallback=fallback, vault=vault))


def _fid_name(fid: str, fallback: str, vault: Path | None = None) -> str:
    return str(_load_fid_resolver_mod().folder_name_by_id(fid, fallback=fallback, vault=vault))


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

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
        (p for p in SCRIPT.parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


SCRIPT = Path(__file__).resolve()
VAULT = _resolve_vault_root()

SCHEMA_VERSION = "1"
RACY_WINDOW_NS = 2_000_000_000
MAX_BODY_TOKENIZE_CHARS = 24576
MAX_HUB_BODY_TOKENIZE_CHARS = 4096
MAX_TOKEN_LEN = 48
BM25_K1 = 1.5
BM25_B = 0.75
BM25_EPSILON = 0.25
SQLITE_IN_CHUNK = 800

_TF_STRUCT = struct.Struct("<QQ")
_SQLITE_CORRUPT_CODES = {11, 26}  # SQLITE_CORRUPT, SQLITE_NOTADB
_SQLITE_BUSY_CODES = {5, 6}  # SQLITE_BUSY, SQLITE_LOCKED

_FM_STRIP_RE = re.compile(r"\A---\n.*?\n---(?:\n|\Z)", re.DOTALL)
_GUARDIAN_TAIL_RE = re.compile(r"(?ms)^####\s+보존\s*색인\s*\(GUARDIAN\).*\Z")
_SOURCES_SEC_RE = re.compile(
    r"(?mis)^###\s+\d+\.\s*(?:출처|참고문헌|sources)\b.*?(?=^###\s+|\Z)"
)
_PY_FILE_ID_LINE_RE = re.compile(
    r"(?m)^[ \t]*#?[ \t]*file_id:[ \t]*[\"']?[A-Za-z0-9_-]+[\"']?[ \t]*\n?"
)
_DATA_URI_NOISE_RE = re.compile(r"data:[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]{24,}", re.IGNORECASE)
_BASE64_NOISE_RE = re.compile(r"[A-Za-z0-9+/=]{48,}")
_HEX_HASH_RE = re.compile(r"^[0-9a-f]{16,}$")
_LONG_DIGITS_RE = re.compile(r"^[0-9]{9,}$")

_COMPOUND_TOKEN_RE = re.compile(r"[,.;!@~]?[A-Za-z0-9][A-Za-z0-9._\-~;!@,+/]*")
_SUBTOKEN_SPLIT_RE = re.compile(r"[._\-~;!@,+/]+")
_DOT_SEGMENT_SPLIT_RE = re.compile(r"[.,/!@~;]+")
_KO_WORD_RE = re.compile(r"[가-힣]+")
_KO_PARTICLE_RE = re.compile(
    r"(에서는|에게서|으로서|으로써|이라는|에서|에게|으로|부터|까지|이란|라는|처럼|보다|마다|에는|은|는|이|가|을|를|의|와|과|로|에|만|도|라|란|께)$"
)
_KO_SINGLE_PARTICLES = frozenset("은는이가을를의와과로에만도")

_WALK_SKIP_DIRS = frozenset({
    ".git",
    ".obsidian",
    ".trash",
    ".agents",
    ".cursor",
    ".Gmaid",
    ".node_modules",
    ".codex-automation-memory",
    ".pytest_cache",
    "node_modules",
    "_runtime",
    "914.data",
    "914-010.lance",
    "__pycache__",
})

_DDL_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rel_path TEXT UNIQUE NOT NULL,
    file_id TEXT NOT NULL,
    stem TEXT NOT NULL,
    stem_cf TEXT NOT NULL,
    top_domain TEXT NOT NULL,
    wiki_role TEXT NOT NULL,
    is_hub INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    size INTEGER NOT NULL,
    sealed INTEGER NOT NULL,
    body_sha256 TEXT NOT NULL,
    doc_len INTEGER NOT NULL,
    in_degree INTEGER NOT NULL DEFAULT 0,
    tfs BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lex_files_stem ON files(stem);
CREATE INDEX IF NOT EXISTS idx_lex_files_stem_cf ON files(stem_cf);
CREATE INDEX IF NOT EXISTS idx_lex_files_fid ON files(file_id);
CREATE INDEX IF NOT EXISTS idx_lex_files_doclen ON files(doc_id, doc_len);

CREATE TABLE IF NOT EXISTS terms (
    tid INTEGER PRIMARY KEY AUTOINCREMENT,
    term TEXT UNIQUE NOT NULL,
    df INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lex_terms_df ON terms(df);

CREATE TABLE IF NOT EXISTS df_hist (
    df INTEGER PRIMARY KEY,
    cnt INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS postings (
    tid INTEGER NOT NULL,
    doc_id INTEGER NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (tid, doc_id)
) WITHOUT ROWID;
"""


def is_lexical_disabled() -> bool:
    return os.environ.get("VAULT_NO_LEXICAL_SQLITE", "").strip().lower() in ("1", "true", "yes")


def get_lexical_db_path(override: Path | None = None) -> Path:
    if override is not None:
        return Path(override)
    env_p = os.environ.get("VAULT_LEXICAL_CACHE_PATH", "").strip()
    if env_p:
        return Path(env_p)
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    base = Path(local_app) if local_app else Path(tempfile.gettempdir())
    return base / "VaultCli" / "cache" / "llm_wiki_lexical.sqlite3"


def get_lexical_lock_path(db_path: Path | None = None) -> Path:
    target = get_lexical_db_path(db_path)
    return target.with_suffix(".lock")


def is_sqlite_corrupt(exc: BaseException) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int) and (code & 0xFF) in _SQLITE_CORRUPT_CODES:
        return True
    msg = str(exc).lower()
    return "database disk image is malformed" in msg or "file is not a database" in msg


def is_sqlite_busy(exc: BaseException) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int) and (code & 0xFF) in _SQLITE_BUSY_CODES:
        return True
    msg = str(exc).lower()
    return "database is locked" in msg or "database is busy" in msg or "locked" in msg


def connect_sqlite_ro(db_path: Path, timeout: float = 1.0) -> sqlite3.Connection:
    """URI-safe read-only SQLite connection (prevents # URI truncation bug)."""
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=timeout)


def _atomic_replace_with_backoff(src: Path, dst: Path, attempts: int = 5) -> None:
    last_exc: OSError | None = None
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except OSError as exc:
            last_exc = exc
            time.sleep(0.08 * (attempt + 1))
    if last_exc is not None:
        raise last_exc


@contextmanager
def _exclusive_file_lock(lock_path: Path, timeout: float = 10.0) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+b")
    locked = False
    try:
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            fh.write(b"\x00")
            fh.flush()
        deadline = time.monotonic() + max(0.2, timeout)
        while True:
            try:
                fh.seek(0)
                if sys.platform == "win32":
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out acquiring lexical cache lock: {lock_path}")
                time.sleep(0.05)
        yield
    finally:
        if locked and sys.platform == "win32":
            try:
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError as exc:
                print(f"[lexical-index:WARN] lock release error: {exc}", file=sys.stderr)
        fh.close()


def compute_body_sha256_from_text(text: str, *, is_py: bool = False) -> str:
    """Compute normative body-only SHA-256 (ignores YAML frontmatter, GUARDIAN, sources)."""
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    if is_py:
        lines = norm.split("\n")
        head = "\n".join(lines[:40])
        tail = "\n".join(lines[40:])
        head_clean = _PY_FILE_ID_LINE_RE.sub("", head)
        cleaned = (head_clean + ("\n" + tail if tail else "")).strip()
    else:
        body = _FM_STRIP_RE.sub("", norm, count=1)
        body = _GUARDIAN_TAIL_RE.sub("", body)
        body = _SOURCES_SEC_RE.sub("", body)
        cleaned = body.strip()
    return hashlib.sha256(cleaned.encode("utf-8", errors="surrogatepass")).hexdigest()


def _is_valid_ascii_token(tok: str) -> bool:
    if len(tok) < 2 or len(tok) > MAX_TOKEN_LEN:
        return False
    if _HEX_HASH_RE.match(tok) or _LONG_DIGITS_RE.match(tok):
        return False
    return True


def tokenize_vault_lexical(text: str) -> list[str]:
    """
    Vault-tuned lexical tokenizer:
      1. Strips embedded base64/data-URI blobs and long hashes before tokenization.
      2. Preserves PMEST v2 & technical compound slugs (940.llm-wiki, pmest-v2, ,.py.llm-wiki.engine.py, file_id)
         together with their dot-segments and fine subtokens.
      3. Preserves 1-syllable Korean nouns verbatim (갱/밈/팁/꿈) and strips particles on >=2 char words.
      4. Emits Korean 2-char sliding bigrams for compound Korean recall.
    """
    if not text:
        return []
    cleaned = _DATA_URI_NOISE_RE.sub(" ", text)
    cleaned = _BASE64_NOISE_RE.sub(" ", cleaned)
    out: list[str] = []

    for m in _COMPOUND_TOKEN_RE.finditer(cleaned):
        raw = m.group(0).strip(".,;:!@~)/")
        if not raw:
            continue
        low = raw.lower()
        span_seen: set[str] = set()
        if _is_valid_ascii_token(low):
            span_seen.add(low)
            out.append(low)
        stripped = low.lstrip(",.;!@~")
        if _is_valid_ascii_token(stripped) and stripped not in span_seen:
            span_seen.add(stripped)
            out.append(stripped)
        if any(ch in low for ch in ".,/!@~;"):
            for seg in _DOT_SEGMENT_SPLIT_RE.split(low):
                seg_c = seg.strip("-_")
                if _is_valid_ascii_token(seg_c) and seg_c not in span_seen:
                    span_seen.add(seg_c)
                    out.append(seg_c)
        if any(ch in low for ch in "._-~;!@,+/"):
            for sub in _SUBTOKEN_SPLIT_RE.split(low):
                if _is_valid_ascii_token(sub) and sub not in span_seen:
                    span_seen.add(sub)
                    out.append(sub)

    for w in _KO_WORD_RE.findall(cleaned):
        w_len = len(w)
        if w_len == 1:
            out.append(w)
            continue
        word_seen: set[str] = {w}
        out.append(w)
        if w_len == 2 and w[1] in _KO_SINGLE_PARTICLES:
            stem1 = w[0]
            if stem1 not in word_seen:
                word_seen.add(stem1)
                out.append(stem1)
        elif w_len >= 3:
            stem = _KO_PARTICLE_RE.sub("", w)
            if stem and stem not in word_seen:
                word_seen.add(stem)
                out.append(stem)
        if w_len >= 3:
            for idx in range(w_len - 1):
                bg = w[idx : idx + 2]
                if bg not in word_seen:
                    word_seen.add(bg)
                    out.append(bg)

    return out


def _pack_tfs(tf_pairs: list[tuple[int, int]]) -> bytes:
    buf = bytearray(len(tf_pairs) * _TF_STRUCT.size)
    for idx, (tid, tf) in enumerate(tf_pairs):
        _TF_STRUCT.pack_into(buf, idx * _TF_STRUCT.size, tid, tf)
    return bytes(buf)


def _unpack_tfs(blob: bytes) -> list[tuple[int, int]]:
    if not blob:
        return []
    return list(_TF_STRUCT.iter_unpack(blob))


def _init_db_schema(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 1000")
    conn.executescript(_DDL_SQL)
    cur = conn.cursor()
    existing = dict(cur.execute("SELECT key, value FROM meta").fetchall())
    defaults = {
        "schema_version": SCHEMA_VERSION,
        "db_id": str(uuid.uuid4()),
        "generation": "1",
        "corpus_size": "0",
        "total_len": "0",
        "avg_idf": "0.0",
        "max_in_degree": "0",
        "last_sync_ns": str(time.time_ns()),
    }
    for k, v in defaults.items():
        if k not in existing:
            cur.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (k, v))
    conn.commit()


def _ensure_df_hist_and_indexes(conn: sqlite3.Connection) -> None:
    """Ensure covering doclen index & df_hist table exist on upgraded v1 DBs."""
    conn.execute("CREATE INDEX IF NOT EXISTS idx_lex_files_doclen ON files(doc_id, doc_len)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_lex_terms_df ON terms(df)")
    conn.execute("CREATE TABLE IF NOT EXISTS df_hist (df INTEGER PRIMARY KEY, cnt INTEGER NOT NULL)")
    cur = conn.cursor()
    has_terms = cur.execute("SELECT 1 FROM terms WHERE df > 0 LIMIT 1").fetchone()
    has_hist = cur.execute("SELECT 1 FROM df_hist LIMIT 1").fetchone()
    if has_terms and not has_hist:
        cur.execute("INSERT OR REPLACE INTO df_hist(df, cnt) SELECT df, COUNT(*) FROM terms WHERE df > 0 GROUP BY df")
        conn.commit()


def _apply_df_updates_and_hist(cur: sqlite3.Cursor, df_delta: Counter[int]) -> None:
    """Incrementally update terms.df and df_hist(df, cnt) so avg_idf stays <5ms."""
    df_updates = [(delta, tid) for tid, delta in df_delta.items() if delta != 0]
    if not df_updates:
        return
    tids = [tid for _delta, tid in df_updates]
    old_df_by_tid: dict[int, int] = {}
    for i in range(0, len(tids), SQLITE_IN_CHUNK):
        chunk = tids[i : i + SQLITE_IN_CHUNK]
        ph = ",".join("?" for _ in chunk)
        for tid_v, df_v in cur.execute(f"SELECT tid, df FROM terms WHERE tid IN ({ph})", chunk).fetchall():
            old_df_by_tid[int(tid_v)] = int(df_v)

    cur.executemany("UPDATE terms SET df = df + ? WHERE tid = ?", df_updates)
    cur.execute("DELETE FROM terms WHERE df <= 0")

    hist_delta: Counter[int] = Counter()
    for delta, tid_v in df_updates:
        old_d = old_df_by_tid.get(tid_v, 0)
        new_d = old_d + delta
        if old_d > 0:
            hist_delta[old_d] -= 1
        if new_d > 0:
            hist_delta[new_d] += 1

    hist_rows = [(d_k, d_cnt) for d_k, d_cnt in hist_delta.items() if d_cnt != 0]
    if hist_rows:
        cur.executemany(
            "INSERT INTO df_hist(df, cnt) VALUES (?, ?) ON CONFLICT(df) DO UPDATE SET cnt = cnt + excluded.cnt",
            hist_rows,
        )
        cur.execute("DELETE FROM df_hist WHERE cnt <= 0")


def _schema_valid(conn: sqlite3.Connection) -> bool:
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        return bool(row and str(row[0]) == SCHEMA_VERSION)
    except sqlite3.Error:
        return False


def _scan_vault_md_fallback(vault_root: Path) -> dict[str, dict[str, Any]]:
    """Lightweight fallback scanner when md_files_map is not supplied by engine.py."""
    md_map: dict[str, dict[str, Any]] = {}
    fid_re = re.compile(r'^[ \t]*file_id:[ \t]*["\']?([A-Za-z0-9_-]+)["\']?', re.MULTILINE)
    title_re = re.compile(r'^[ \t]*title:[ \t]*(.+)$', re.MULTILINE)
    wiki_dir_name = _fid_name("llmwikikb1", fallback="942.wiki", vault=vault_root)

    for dirpath, dirnames, filenames in os.walk(vault_root):
        dirnames[:] = [d for d in dirnames if d not in _WALK_SKIP_DIRS and not d.startswith(".")]
        dp = Path(dirpath)
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            fp = dp / fn
            try:
                rel = fp.relative_to(vault_root).as_posix()
            except ValueError:
                continue
            top_domain = rel.split("/", 1)[0] if "/" in rel else ""
            is_wiki_hub = f"/{wiki_dir_name}/" in f"/{rel}"
            md_map[rel] = {
                "rel_path": rel,
                "stem": fp.stem,
                "file_id": "",
                "title": fp.stem,
                "top_domain": top_domain,
                "wiki_role": "hub" if is_wiki_hub else "note",
                "type": "wiki" if is_wiki_hub else ("folder" if fp.stem == fp.parent.name else "note"),
                "in_degree": 0,
                "headings": [],
                "_extract_header": True,
                "_fid_re": fid_re,
                "_title_re": title_re,
            }
    return md_map


def _compute_avg_idf_fast(cur: sqlite3.Cursor, corpus_size: int) -> tuple[float, float]:
    """O(distinct_df) <= O(|V|) avg_idf from df_hist (<5ms, exact match to full terms scan, zero BLOB unpack)."""
    t0 = time.perf_counter()
    if corpus_size <= 0:
        return 0.0, 0.0
    try:
        rows = cur.execute(
            "SELECT df, cnt FROM df_hist WHERE df > 0 AND df <= ?",
            (corpus_size,),
        ).fetchall()
    except sqlite3.OperationalError:
        rows = cur.execute(
            "SELECT df, COUNT(*) FROM terms WHERE df > 0 AND df <= ? GROUP BY df",
            (corpus_size,),
        ).fetchall()
    if not rows:
        return 0.0, round((time.perf_counter() - t0) * 1000.0, 3)
    n = float(corpus_size)
    total_idf = 0.0
    total_terms = 0
    for df_val, cnt in rows:
        d = float(df_val)
        c = int(cnt)
        total_idf += c * (math.log(n - d + 0.5) - math.log(d + 0.5))
        total_terms += c
    avg_idf = (total_idf / float(total_terms)) if total_terms > 0 else 0.0
    return avg_idf, round((time.perf_counter() - t0) * 1000.0, 3)


_EPHEMERAL_DIR_CACHE: tuple[str, str, str] | None = None


def _get_ephemeral_dir_names(vault_root: Path) -> tuple[str, str, str]:
    global _EPHEMERAL_DIR_CACHE
    if _EPHEMERAL_DIR_CACHE is None:
        _EPHEMERAL_DIR_CACHE = (
            _fid_name("5tewnjdbnu", fallback="939.logs", vault=vault_root),
            _fid_name("fncb0becba", fallback="919.logs", vault=vault_root),
            _fid_name("8rhnifpzxq", fallback="914.data", vault=vault_root),
        )
    return _EPHEMERAL_DIR_CACHE


def _extract_doc_payload(
    abs_path: Path,
    rel_path: str,
    meta: dict[str, Any],
    wiki_dir_name: str,
) -> tuple[str, str, str, str, str, int, str, Counter[str], int]:
    text = abs_path.read_text(encoding="utf-8", errors="ignore")
    body_sha = compute_body_sha256_from_text(text, is_py=False)

    file_id = str(meta.get("file_id") or "")
    title = str(meta.get("title") or abs_path.stem)
    if meta.get("_extract_header"):
        head = text[:4096]
        fid_re = meta.get("_fid_re")
        title_re = meta.get("_title_re")
        if fid_re is not None:
            fm = fid_re.search(head)
            if fm:
                file_id = fm.group(1).strip()
        if title_re is not None:
            tm = title_re.search(head)
            if tm:
                title = tm.group(1).strip().strip("\"'")

    stem = str(meta.get("stem") or abs_path.stem)
    top_domain = str(meta.get("top_domain") or (rel_path.split("/", 1)[0] if "/" in rel_path else ""))
    wiki_role = str(meta.get("wiki_role") or "")
    doc_type = str(meta.get("type") or "").lower()
    is_hub = 1 if (
        wiki_role == "hub"
        or doc_type in ("folder", "wiki", "moc", "raw")
        or f"/{wiki_dir_name}/" in f"/{rel_path}"
    ) else 0

    headings_raw = meta.get("headings") or []
    headings_str = " ".join(str(h) for h in headings_raw) if isinstance(headings_raw, list) else str(headings_raw)
    log_dir_939, log_dir_919, data_dir_914 = _get_ephemeral_dir_names(VAULT)
    rel_slash = f"/{rel_path}"
    is_ephemeral_log = (
        f"/{log_dir_939}/" in rel_slash
        or f"/{log_dir_919}/" in rel_slash
        or f"/{data_dir_914}/" in rel_slash
        or doc_type == "log"
    )
    if is_ephemeral_log:
        body_cap = 0
    elif is_hub == 1:
        body_cap = MAX_HUB_BODY_TOKENIZE_CHARS
    else:
        body_cap = MAX_BODY_TOKENIZE_CHARS
    body_only = _FM_STRIP_RE.sub("", text.replace("\r\n", "\n"), count=1)[:body_cap] if body_cap > 0 else ""

    header_tokens = tokenize_vault_lexical(f"{stem} {title} {file_id} {headings_str}")
    body_tokens = tokenize_vault_lexical(body_only) if body_only else []
    counts: Counter[str] = Counter(body_tokens)
    for ht in header_tokens:
        counts[ht] += 2
    doc_len = sum(counts.values())
    return file_id, stem, top_domain, wiki_role, title, is_hub, body_sha, counts, doc_len


def sync_single_file(
    vault_root: Path,
    rel_path: str,
    meta: dict[str, Any] | None = None,
    *,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """O(1) single-file incremental update (no full-vault stat walk) for sub-50ms hot updates."""
    if is_lexical_disabled():
        return {"ok": True, "skipped": True, "reason": "VAULT_NO_LEXICAL_SQLITE"}
    t0 = time.perf_counter()
    v_root = Path(vault_root)
    target_db = get_lexical_db_path(db_path)
    if not target_db.is_file():
        return sync_lexical_index(v_root, db_path=target_db)

    norm_rel = rel_path.replace("\\", "/").strip("/")
    abs_p = v_root / norm_rel
    lock_path = get_lexical_lock_path(target_db)
    wiki_dir_name = _fid_name("llmwikikb1", fallback="942.wiki", vault=v_root)

    with _exclusive_file_lock(lock_path, timeout=10.0):
        conn = sqlite3.connect(str(target_db), timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.execute("PRAGMA busy_timeout = 1000")
            _ensure_df_hist_and_indexes(conn)
            cur = conn.cursor()
            ex_row = cur.execute(
                "SELECT doc_id, mtime_ns, size, sealed, tfs, doc_len FROM files WHERE rel_path = ?",
                (norm_rel,),
            ).fetchone()
            meta_prev = dict(cur.execute("SELECT key, value FROM meta").fetchall())
            prev_corpus = int(meta_prev.get("corpus_size") or "0")
            prev_total_len = int(meta_prev.get("total_len") or "0")
            prev_max_indeg = int(meta_prev.get("max_in_degree") or "0")
            old_dlen = int(ex_row[5]) if ex_row is not None else 0
            df_delta: Counter[int] = Counter()
            delta_corpus = 0
            new_dlen = 0
            new_in_deg = 0

            if not abs_p.is_file():
                if ex_row is None:
                    return {"ok": True, "action": "noop", "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
                doc_id = int(ex_row[0])
                old_tfs = _unpack_tfs(ex_row[4])
                del_keys: list[tuple[int, int]] = []
                for tid, _tf in old_tfs:
                    df_delta[tid] -= 1
                    del_keys.append((tid, doc_id))
                if del_keys:
                    cur.executemany("DELETE FROM postings WHERE tid = ? AND doc_id = ?", del_keys)
                cur.execute("DELETE FROM files WHERE doc_id = ?", (doc_id,))
                delta_corpus = -1
                action = "deleted"
            else:
                st = abs_p.stat()
                now_ns = time.time_ns()
                sealed = 0 if st.st_mtime_ns >= now_ns - RACY_WINDOW_NS else 1
                if ex_row is not None and int(ex_row[3]) == 1 and int(ex_row[1]) == st.st_mtime_ns and int(ex_row[2]) == st.st_size:
                    return {
                        "ok": True,
                        "action": "skipped",
                        "avg_idf_ms": 0.0,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
                doc_meta = meta or {
                    "rel_path": norm_rel,
                    "stem": abs_p.stem,
                    "title": abs_p.stem,
                    "top_domain": norm_rel.split("/", 1)[0] if "/" in norm_rel else "",
                    "wiki_role": "note",
                    "type": "note",
                    "in_degree": 0,
                    "headings": [],
                    "_extract_header": True,
                    "_fid_re": re.compile(r'^[ \t]*file_id:[ \t]*["\']?([A-Za-z0-9_-]+)["\']?', re.MULTILINE),
                    "_title_re": re.compile(r'^[ \t]*title:[ \t]*(.+)$', re.MULTILINE),
                }
                fid, stem, top_dom, wrole, _title, is_hub, body_sha, counts, dlen = _extract_doc_payload(
                    abs_p, norm_rel, doc_meta, wiki_dir_name
                )
                new_dlen = dlen
                if ex_row is not None:
                    doc_id = int(ex_row[0])
                    old_tfs = _unpack_tfs(ex_row[4])
                    del_keys_upd: list[tuple[int, int]] = []
                    for tid, _tf in old_tfs:
                        df_delta[tid] -= 1
                        del_keys_upd.append((tid, doc_id))
                    if del_keys_upd:
                        cur.executemany("DELETE FROM postings WHERE tid = ? AND doc_id = ?", del_keys_upd)
                else:
                    doc_id = -1
                    delta_corpus = 1

                term_list = sorted(counts.keys())
                term_to_tid: dict[str, int] = {}
                if term_list:
                    cur.executemany("INSERT OR IGNORE INTO terms(term, df) VALUES (?, 0)", [(t,) for t in term_list])
                    for i in range(0, len(term_list), SQLITE_IN_CHUNK):
                        chunk = term_list[i : i + SQLITE_IN_CHUNK]
                        ph = ",".join("?" for _ in chunk)
                        for tid, ts in cur.execute(f"SELECT tid, term FROM terms WHERE term IN ({ph})", chunk).fetchall():
                            term_to_tid[str(ts)] = int(tid)

                tf_pairs = sorted((term_to_tid[t], int(tf)) for t, tf in counts.items() if t in term_to_tid)
                blob = _pack_tfs(tf_pairs)
                in_deg = int(doc_meta.get("in_degree") or 0)
                new_in_deg = in_deg
                if doc_id >= 0:
                    cur.execute(
                        """
                        UPDATE files
                        SET file_id = ?, stem = ?, stem_cf = ?, top_domain = ?, wiki_role = ?,
                            is_hub = ?, mtime_ns = ?, size = ?, sealed = ?, body_sha256 = ?,
                            doc_len = ?, in_degree = ?, tfs = ?
                        WHERE doc_id = ?
                        """,
                        (fid, stem, stem.casefold(), top_dom, wrole, is_hub, st.st_mtime_ns, st.st_size, sealed, body_sha, dlen, in_deg, blob, doc_id),
                    )
                    action = "updated"
                else:
                    cur.execute(
                        """
                        INSERT INTO files(
                            rel_path, file_id, stem, stem_cf, top_domain, wiki_role,
                            is_hub, mtime_ns, size, sealed, body_sha256, doc_len, in_degree, tfs
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (norm_rel, fid, stem, stem.casefold(), top_dom, wrole, is_hub, st.st_mtime_ns, st.st_size, sealed, body_sha, dlen, in_deg, blob),
                    )
                    doc_id = int(cur.lastrowid or 0)
                    action = "inserted"

                new_postings = [(tid, doc_id, tf) for tid, tf in tf_pairs]
                if new_postings:
                    cur.executemany("INSERT INTO postings(tid, doc_id, tf) VALUES (?, ?, ?)", new_postings)
                    for tid, _tf in tf_pairs:
                        df_delta[tid] += 1

            _apply_df_updates_and_hist(cur, df_delta)

            corpus_size = max(0, prev_corpus + delta_corpus)
            total_len = max(0, prev_total_len - old_dlen + new_dlen)
            max_indeg = max(prev_max_indeg, new_in_deg)
            avg_idf, avg_idf_ms = _compute_avg_idf_fast(cur, corpus_size)
            next_gen = int(meta_prev.get("generation") or "0") + 1
            cur.executemany(
                "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
                [
                    ("generation", str(next_gen)),
                    ("corpus_size", str(corpus_size)),
                    ("total_len", str(total_len)),
                    ("avg_idf", repr(avg_idf)),
                    ("max_in_degree", str(max_indeg)),
                    ("last_sync_ns", str(time.time_ns())),
                ],
            )
            conn.commit()
            return {
                "ok": True,
                "action": action,
                "rel_path": norm_rel,
                "corpus_size": corpus_size,
                "avg_idf": round(avg_idf, 6),
                "avg_idf_ms": avg_idf_ms,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        finally:
            conn.close()


def _sync_into_connection(
    conn: sqlite3.Connection,
    vault_root: Path,
    md_files_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    now_ns = time.time_ns()
    wiki_dir_name = _fid_name("llmwikikb1", fallback="942.wiki", vault=vault_root)
    cur = conn.cursor()

    existing: dict[str, tuple[int, int, int, int, int, int]] = {}
    for row in cur.execute(
        "SELECT doc_id, rel_path, mtime_ns, size, sealed, doc_len, in_degree FROM files"
    ).fetchall():
        existing[str(row[1])] = (
            int(row[0]),
            int(row[2]),
            int(row[3]),
            int(row[4]),
            int(row[5]),
            int(row[6]),
        )

    live_rels = set(md_files_map.keys())
    deleted_rels = [r for r in existing if r not in live_rels]

    to_parse: list[tuple[str, Path, int, int, int, int]] = []
    indeg_updates: list[tuple[int, int]] = []
    unseal_ids: list[tuple[int,]] = []
    skipped_count = 0
    stat_error_count = 0

    for rel, meta in md_files_map.items():
        abs_p = vault_root / rel
        in_deg = int(meta.get("in_degree") or 0)
        try:
            st = abs_p.stat()
        except OSError:
            stat_error_count += 1
            if rel in existing:
                unseal_ids.append((existing[rel][0],))
            continue

        mtime_ns = st.st_mtime_ns
        size = st.st_size
        sealed = 0 if mtime_ns >= now_ns - RACY_WINDOW_NS else 1
        ex = existing.get(rel)
        if ex is not None and ex[3] == 1 and ex[1] == mtime_ns and ex[2] == size:
            skipped_count += 1
            if ex[5] != in_deg:
                indeg_updates.append((in_deg, ex[0]))
            continue
        to_parse.append((rel, abs_p, mtime_ns, size, sealed, in_deg))

    parsed_docs: list[tuple[str, int, int, int, int, str, str, str, str, int, str, Counter[str], int]] = []
    for rel, abs_p, mtime_ns, size, sealed, in_deg in to_parse:
        try:
            fid, stem, top_dom, wrole, _title, is_hub, body_sha, counts, dlen = _extract_doc_payload(
                abs_p, rel, md_files_map[rel], wiki_dir_name
            )
            parsed_docs.append((rel, mtime_ns, size, sealed, in_deg, fid, stem, top_dom, wrole, is_hub, body_sha, counts, dlen))
        except OSError:
            stat_error_count += 1
            if rel in existing:
                unseal_ids.append((existing[rel][0],))

    if not deleted_rels and not parsed_docs and not indeg_updates and not unseal_ids:
        c_row = cur.execute("SELECT value FROM meta WHERE key = 'corpus_size'").fetchone()
        return {
            "ok": True,
            "corpus_size": int(c_row[0]) if c_row else len(existing),
            "parsed_count": 0,
            "skipped_count": skipped_count,
            "deleted_count": 0,
            "stat_error_count": stat_error_count,
            "avg_idf_ms": 0.0,
        }

    affected_doc_ids: list[int] = [existing[r][0] for r in deleted_rels]
    for item in parsed_docs:
        if item[0] in existing:
            affected_doc_ids.append(existing[item[0]][0])

    df_delta: Counter[int] = Counter()
    del_posting_keys: list[tuple[int, int]] = []
    for i in range(0, len(affected_doc_ids), SQLITE_IN_CHUNK):
        chunk = affected_doc_ids[i : i + SQLITE_IN_CHUNK]
        ph = ",".join("?" for _ in chunk)
        for did_v, blob in cur.execute(
            f"SELECT doc_id, tfs FROM files WHERE doc_id IN ({ph})", chunk
        ).fetchall():
            did_int = int(did_v)
            for tid, _tf in _unpack_tfs(blob):
                df_delta[tid] -= 1
                del_posting_keys.append((tid, did_int))
    if del_posting_keys:
        del_posting_keys.sort()
        cur.executemany("DELETE FROM postings WHERE tid = ? AND doc_id = ?", del_posting_keys)

    if deleted_rels:
        del_ids = [existing[r][0] for r in deleted_rels]
        for i in range(0, len(del_ids), SQLITE_IN_CHUNK):
            chunk = del_ids[i : i + SQLITE_IN_CHUNK]
            ph = ",".join("?" for _ in chunk)
            cur.execute(f"DELETE FROM files WHERE doc_id IN ({ph})", chunk)

    if unseal_ids:
        cur.executemany("UPDATE files SET sealed = 0 WHERE doc_id = ?", unseal_ids)
    if indeg_updates:
        cur.executemany("UPDATE files SET in_degree = ? WHERE doc_id = ?", indeg_updates)

    all_new_terms: set[str] = set()
    for item in parsed_docs:
        all_new_terms.update(item[11].keys())

    term_to_tid: dict[str, int] = {}
    if all_new_terms:
        new_term_list = sorted(all_new_terms)
        cur.executemany(
            "INSERT OR IGNORE INTO terms(term, df) VALUES (?, 0)",
            [(t,) for t in new_term_list],
        )
        for i in range(0, len(new_term_list), SQLITE_IN_CHUNK):
            t_chunk = new_term_list[i : i + SQLITE_IN_CHUNK]
            ph = ",".join("?" for _ in t_chunk)
            for tid, term_s in cur.execute(
                f"SELECT tid, term FROM terms WHERE term IN ({ph})", t_chunk
            ).fetchall():
                term_to_tid[str(term_s)] = int(tid)

    new_postings: list[tuple[int, int, int]] = []
    for (
        rel,
        mtime_ns,
        size,
        sealed,
        in_deg,
        fid,
        stem,
        top_dom,
        wrole,
        is_hub,
        body_sha,
        counts,
        dlen,
    ) in parsed_docs:
        tf_pairs = sorted((term_to_tid[t], int(tf)) for t, tf in counts.items() if t in term_to_tid)
        blob = _pack_tfs(tf_pairs)
        if rel in existing:
            doc_id = existing[rel][0]
            cur.execute(
                """
                UPDATE files
                SET file_id = ?, stem = ?, stem_cf = ?, top_domain = ?, wiki_role = ?,
                    is_hub = ?, mtime_ns = ?, size = ?, sealed = ?, body_sha256 = ?,
                    doc_len = ?, in_degree = ?, tfs = ?
                WHERE doc_id = ?
                """,
                (
                    fid,
                    stem,
                    stem.casefold(),
                    top_dom,
                    wrole,
                    is_hub,
                    mtime_ns,
                    size,
                    sealed,
                    body_sha,
                    dlen,
                    in_deg,
                    blob,
                    doc_id,
                ),
            )
        else:
            cur.execute(
                """
                INSERT INTO files(
                    rel_path, file_id, stem, stem_cf, top_domain, wiki_role,
                    is_hub, mtime_ns, size, sealed, body_sha256, doc_len, in_degree, tfs
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rel,
                    fid,
                    stem,
                    stem.casefold(),
                    top_dom,
                    wrole,
                    is_hub,
                    mtime_ns,
                    size,
                    sealed,
                    body_sha,
                    dlen,
                    in_deg,
                    blob,
                ),
            )
            doc_id = int(cur.lastrowid or 0)
        for tid, tf in tf_pairs:
            new_postings.append((tid, doc_id, tf))
            df_delta[tid] += 1

    if new_postings:
        new_postings.sort(key=lambda x: (x[0], x[1]))
        cur.executemany("INSERT INTO postings(tid, doc_id, tf) VALUES (?, ?, ?)", new_postings)

    _ensure_df_hist_and_indexes(conn)
    _apply_df_updates_and_hist(cur, df_delta)

    stat_row = cur.execute("SELECT COUNT(*), COALESCE(SUM(doc_len), 0), COALESCE(MAX(in_degree), 0) FROM files").fetchone()
    corpus_size = int(stat_row[0]) if stat_row else 0
    total_len = int(stat_row[1]) if stat_row else 0
    max_indeg = int(stat_row[2]) if stat_row else 0
    avg_idf, avg_idf_ms = _compute_avg_idf_fast(cur, corpus_size)

    gen_row = cur.execute("SELECT value FROM meta WHERE key = 'generation'").fetchone()
    next_gen = (int(gen_row[0]) if gen_row else 0) + 1
    meta_updates = [
        ("schema_version", SCHEMA_VERSION),
        ("generation", str(next_gen)),
        ("corpus_size", str(corpus_size)),
        ("total_len", str(total_len)),
        ("avg_idf", repr(avg_idf)),
        ("max_in_degree", str(max_indeg)),
        ("last_sync_ns", str(now_ns)),
    ]
    cur.executemany("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", meta_updates)
    conn.commit()

    return {
        "ok": True,
        "corpus_size": corpus_size,
        "total_len": total_len,
        "avg_idf": round(avg_idf, 6),
        "avg_idf_ms": avg_idf_ms,
        "generation": next_gen,
        "parsed_count": len(parsed_docs),
        "skipped_count": skipped_count,
        "deleted_count": len(deleted_rels),
        "stat_error_count": stat_error_count,
    }


def _rebuild_clean_db(
    target_db: Path,
    vault_root: Path,
    md_files_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    target_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = target_db.with_name(f"{target_db.name}.rebuild-{os.getpid()}-{uuid.uuid4().hex[:8]}.tmp")
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(tmp_db), timeout=5.0)
        _init_db_schema(conn)
        res = _sync_into_connection(conn, vault_root, md_files_map)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        conn = None
        for suffix in ("-wal", "-shm"):
            side = Path(str(target_db) + suffix)
            try:
                side.unlink(missing_ok=True)
            except OSError as rm_exc:
                _ = rm_exc
        _atomic_replace_with_backoff(tmp_db, target_db)
        for suffix in ("-wal", "-shm"):
            side_tmp = Path(str(tmp_db) + suffix)
            try:
                side_tmp.unlink(missing_ok=True)
            except OSError as rm_exc:
                _ = rm_exc
        res["rebuilt"] = True
        return res
    except Exception:
        if conn is not None:
            conn.close()
        for suffix in ("", "-wal", "-shm"):
            try:
                Path(str(tmp_db) + suffix).unlink(missing_ok=True)
            except OSError as rm_exc:
                _ = rm_exc
        raise


def sync_lexical_index(
    vault_root: Path | None = None,
    md_files_map: dict[str, dict[str, Any]] | None = None,
    *,
    db_path: Path | None = None,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    if is_lexical_disabled():
        return {"ok": True, "skipped": True, "reason": "VAULT_NO_LEXICAL_SQLITE"}

    t0 = time.perf_counter()
    v_root = Path(vault_root) if vault_root is not None else VAULT
    target_db = get_lexical_db_path(db_path)
    target_db.parent.mkdir(parents=True, exist_ok=True)
    lock_path = get_lexical_lock_path(target_db)
    live_map = md_files_map if md_files_map is not None else _scan_vault_md_fallback(v_root)

    with _exclusive_file_lock(lock_path, timeout=15.0):
        need_rebuild = force_rebuild or not target_db.is_file()
        if not need_rebuild:
            conn: sqlite3.Connection | None = None
            try:
                conn = sqlite3.connect(str(target_db), timeout=5.0)
                if not _schema_valid(conn):
                    need_rebuild = True
                else:
                    res = _sync_into_connection(conn, v_root, live_map)
                    res["rebuilt"] = False
                    res["db_path"] = str(target_db)
                    res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                    return res
            except sqlite3.Error as exc:
                if is_sqlite_corrupt(exc):
                    print(f"[lexical-index:WARN] Corrupt cache detected ({exc}); rebuilding...", file=sys.stderr)
                    need_rebuild = True
                else:
                    raise
            finally:
                if conn is not None:
                    conn.close()

        res = _rebuild_clean_db(target_db, v_root, live_map)
        res["db_path"] = str(target_db)
        res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return res


def _open_ro_with_retry(db_path: Path, retries: int = 2) -> sqlite3.Connection:
    last_exc: sqlite3.Error | None = None
    for attempt in range(retries + 1):
        try:
            return connect_sqlite_ro(db_path, timeout=1.0)
        except sqlite3.Error as exc:
            last_exc = exc
            if is_sqlite_busy(exc) and attempt < retries:
                time.sleep(0.05)
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise sqlite3.OperationalError("Unable to open lexical cache")


def _extract_exact_candidates(query: str) -> list[str]:
    q = (query or "").strip()
    if not q:
        return []
    cands: list[str] = [q]
    if q.lower().endswith(".md"):
        cands.append(q[:-3])
    for tok in re.findall(r"[,.;!@~]?[A-Za-z0-9][A-Za-z0-9._\-~;!@,+/]{3,}", q):
        t_clean = tok.strip(".,;:!@~)/")
        if t_clean and t_clean not in cands:
            cands.append(t_clean)
        if t_clean.lower().endswith(".md") and t_clean[:-3] not in cands:
            cands.append(t_clean[:-3])
    return cands[:12]


def _run_lexical_query_on_conn(
    conn: sqlite3.Connection,
    query: str,
    top: int,
) -> list[dict[str, Any]]:
    cur = conn.cursor()
    meta_rows = dict(cur.execute("SELECT key, value FROM meta").fetchall())
    corpus_size = int(meta_rows.get("corpus_size") or "0")
    total_len = int(meta_rows.get("total_len") or "0")
    avg_idf = float(meta_rows.get("avg_idf") or "0.0")
    if corpus_size <= 0:
        return []
    avgdl = max(1.0, total_len / float(corpus_size))

    exact_doc_ids: set[int] = set()
    exact_cands = _extract_exact_candidates(query)
    if exact_cands:
        ph = ",".join("?" for _ in exact_cands)
        cf_cands = [c.casefold() for c in exact_cands]
        for (did,) in cur.execute(f"SELECT doc_id FROM files WHERE file_id IN ({ph})", exact_cands).fetchall():
            exact_doc_ids.add(int(did))
        for (did,) in cur.execute(f"SELECT doc_id FROM files WHERE stem_cf IN ({ph})", cf_cands).fetchall():
            exact_doc_ids.add(int(did))

    q_tokens = list(dict.fromkeys(tokenize_vault_lexical(query)))
    if not q_tokens and not exact_doc_ids:
        return []

    term_rows: list[tuple[int, str, int]] = []
    for i in range(0, len(q_tokens), SQLITE_IN_CHUNK):
        chunk = q_tokens[i : i + SQLITE_IN_CHUNK]
        ph = ",".join("?" for _ in chunk)
        for tid, term_s, df_val in cur.execute(
            f"SELECT tid, term, df FROM terms WHERE term IN ({ph})", chunk
        ).fetchall():
            term_rows.append((int(tid), str(term_s), int(df_val)))

    idf_by_tid: dict[int, float] = {}
    df_by_tid: dict[int, int] = {}
    n_f = float(corpus_size)
    for tid, _term_s, df_val in term_rows:
        d_int = max(1, df_val)
        d_f = float(d_int)
        raw_idf = math.log(n_f - d_f + 0.5) - math.log(d_f + 0.5)
        idf_by_tid[tid] = raw_idf if raw_idf >= 0.0 else (BM25_EPSILON * avg_idf)
        df_by_tid[tid] = d_int

    # Prune ultra-high-DF boilerplate terms (>25% of corpus) when selective query terms exist
    if len(idf_by_tid) > 2 and corpus_size >= 100:
        high_df_cutoff = max(25, int(corpus_size * 0.25))
        selective = {t: v for t, v in idf_by_tid.items() if df_by_tid[t] <= high_df_cutoff}
        if selective:
            idf_by_tid = selective

    if not idf_by_tid and not exact_doc_ids:
        return []

    if "max_in_degree" in meta_rows:
        max_in_degree = int(meta_rows.get("max_in_degree") or "0")
    else:
        max_indeg_row = cur.execute("SELECT MAX(in_degree) FROM files").fetchone()
        max_in_degree = int(max_indeg_row[0]) if (max_indeg_row and max_indeg_row[0] is not None) else 0
    log_denom = math.log1p(max(1, max_in_degree)) if max_in_degree > 0 else 1.0
    now_ns = time.time_ns()

    cand_limit = max(top * 4, 80)
    bm25_by_did: dict[int, tuple[float, int]] = {}

    if idf_by_tid:
        # Phase 1: Covering index scan over postings + idx_lex_files_doclen (never touches tfs BLOB pages!)
        tid_idf_items = list(idf_by_tid.items())[:120]
        val_placeholders = ",".join("(?, ?)" for _ in tid_idf_items)
        sql_params: list[Any] = []
        for tid_v, idf_v in tid_idf_items:
            sql_params.extend([tid_v, idf_v])
        sql_params.extend([BM25_K1 + 1.0, BM25_K1 * (1.0 - BM25_B), BM25_K1 * BM25_B / avgdl, cand_limit])
        bm25_sql_indexed = (
            f"WITH q_terms(tid, idf) AS (VALUES {val_placeholders}) "
            "SELECT p.doc_id, "
            "       SUM(q.idf * ((p.tf * ?) / (p.tf + ? + ? * CASE WHEN f.doc_len > 0 THEN f.doc_len ELSE 1 END))) AS bm25, "
            "       COUNT(*) AS matched_terms "
            "FROM postings p "
            "JOIN q_terms q ON q.tid = p.tid "
            "JOIN files f INDEXED BY idx_lex_files_doclen ON f.doc_id = p.doc_id "
            "GROUP BY p.doc_id "
            "ORDER BY bm25 DESC "
            "LIMIT ?"
        )
        try:
            phase1_rows = cur.execute(bm25_sql_indexed, sql_params).fetchall()
        except sqlite3.OperationalError:
            bm25_sql_plain = bm25_sql_indexed.replace(" INDEXED BY idx_lex_files_doclen", "")
            phase1_rows = cur.execute(bm25_sql_plain, sql_params).fetchall()
        for did_v, bm_v, mc_v in phase1_rows:
            bm25_by_did[int(did_v)] = (float(bm_v), int(mc_v))

    # Phase 2: Hydrate metadata ONLY for top <= cand_limit + exact matches
    needed_dids = sorted(set(bm25_by_did.keys()) | exact_doc_ids)
    if not needed_dids:
        return []

    scored: list[dict[str, Any]] = []
    max_bm25_seen = 0.0
    for i in range(0, len(needed_dids), SQLITE_IN_CHUNK):
        d_chunk = needed_dids[i : i + SQLITE_IN_CHUNK]
        ph = ",".join("?" for _ in d_chunk)
        for row in cur.execute(
            f"""
            SELECT doc_id, rel_path, file_id, stem, top_domain, wiki_role, is_hub, mtime_ns, doc_len, in_degree
            FROM files WHERE doc_id IN ({ph})
            """,
            d_chunk,
        ).fetchall():
            did = int(row[0])
            rel_path = str(row[1])
            file_id = str(row[2])
            stem = str(row[3])
            top_domain = str(row[4])
            wiki_role = str(row[5])
            is_hub = int(row[6])
            mtime_ns = int(row[7])
            in_deg = max(0, int(row[9]))
            bm25, matched_cnt = bm25_by_did.get(did, (0.0, 0))

            if is_hub == 1:
                factor = 1.0
            else:
                age_days = max(0.0, (now_ns - mtime_ns) / 86_400_000_000_000.0)
                r_boost = 0.15 * (0.5 ** (age_days / 30.0))
                c_boost = (0.15 * math.log1p(in_deg) / log_denom) if max_in_degree > 0 else 0.0
                factor = min(1.30, 1.0 + r_boost + c_boost)

            final_score = (bm25 * factor) if bm25 >= 0.0 else (bm25 / factor)
            if final_score > max_bm25_seen:
                max_bm25_seen = final_score
            is_exact = did in exact_doc_ids
            scored.append({
                "rel_path": rel_path,
                "file_id": file_id,
                "stem": stem,
                "top_domain": top_domain,
                "wiki_role": wiki_role,
                "is_hub": bool(is_hub),
                "bm25": round(bm25, 6),
                "score": round(final_score, 6),
                "matched_terms": matched_cnt,
                "query_terms": len(q_tokens),
                "exact_match": is_exact,
            })

    for item in scored:
        if item["exact_match"]:
            item["score"] = round(max(float(item["score"]), max_bm25_seen + 10.0), 6)

    scored.sort(key=lambda x: (1 if x["exact_match"] else 0, float(x["score"]), x["rel_path"]), reverse=True)
    return scored[: max(1, top)]


def lexical_search(
    query: str,
    top: int = 40,
    *,
    db_path: Path | None = None,
    vault_root: Path | None = None,
    auto_heal: bool = False,
) -> list[dict[str, Any]]:
    if is_lexical_disabled():
        return []
    target_db = get_lexical_db_path(db_path)
    if not target_db.is_file():
        return []

    conn: sqlite3.Connection | None = None
    try:
        conn = _open_ro_with_retry(target_db, retries=2)
        return _run_lexical_query_on_conn(conn, query, top)
    except sqlite3.Error as exc:
        if is_sqlite_busy(exc):
            return []
        if is_sqlite_corrupt(exc):
            print(f"[lexical-index:WARN] Corrupt cache on read ({exc})", file=sys.stderr)
            if conn is not None:
                conn.close()
                conn = None
            if auto_heal:
                try:
                    sync_lexical_index(vault_root=vault_root, db_path=target_db, force_rebuild=True)
                    conn = _open_ro_with_retry(target_db, retries=1)
                    return _run_lexical_query_on_conn(conn, query, top)
                except Exception as heal_exc:
                    print(f"[lexical-index:WARN] Auto-heal failed: {heal_exc}", file=sys.stderr)
            return []
        return []
    finally:
        if conn is not None:
            conn.close()


def lookup_cached_body_sha256(
    rel_paths: list[str],
    *,
    db_path: Path | None = None,
) -> dict[str, tuple[int, int, str]]:
    """Read cached (mtime_ns, size, body_sha256) via ?mode=ro for Step 4 reuse."""
    if is_lexical_disabled() or not rel_paths:
        return {}
    target_db = get_lexical_db_path(db_path)
    if not target_db.is_file():
        return {}
    out: dict[str, tuple[int, int, str]] = {}
    conn: sqlite3.Connection | None = None
    try:
        conn = _open_ro_with_retry(target_db, retries=1)
        cur = conn.cursor()
        for i in range(0, len(rel_paths), SQLITE_IN_CHUNK):
            chunk = rel_paths[i : i + SQLITE_IN_CHUNK]
            ph = ",".join("?" for _ in chunk)
            for rel, mtime_ns, size, sha in cur.execute(
                f"SELECT rel_path, mtime_ns, size, body_sha256 FROM files WHERE rel_path IN ({ph})",
                chunk,
            ).fetchall():
                out[str(rel)] = (int(mtime_ns), int(size), str(sha))
    except sqlite3.Error as exc:
        print(f"[lexical-index:WARN] sha lookup fallback: {exc}", file=sys.stderr)
        return {}
    finally:
        if conn is not None:
            conn.close()
    return out


def get_lexical_status(*, db_path: Path | None = None) -> dict[str, Any]:
    target_db = get_lexical_db_path(db_path)
    if not target_db.is_file():
        return {"exists": False, "db_path": str(target_db), "disabled": is_lexical_disabled()}
    conn: sqlite3.Connection | None = None
    try:
        conn = _open_ro_with_retry(target_db, retries=1)
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        terms_cnt = int(conn.execute("SELECT COUNT(*) FROM terms").fetchone()[0])
        postings_cnt = int(conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0])
        return {
            "exists": True,
            "disabled": is_lexical_disabled(),
            "db_path": str(target_db),
            "bytes": target_db.stat().st_size,
            "terms": terms_cnt,
            "postings": postings_cnt,
            "meta": meta,
        }
    except sqlite3.Error as exc:
        return {"exists": True, "error": str(exc), "db_path": str(target_db)}
    finally:
        if conn is not None:
            conn.close()


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="External SQLite BM25 lexical index sidecar for 940.llm-wiki")
    sub = ap.add_subparsers(dest="cmd")

    sp_sync = sub.add_parser("sync", help="Incrementally sync lexical BM25 cache")
    sp_sync.add_argument("--force", action="store_true", help="Force full clean rebuild")
    sp_sync.add_argument("--file", default="", help="Optional single rel_path for O(1) incremental sync")

    sp_q = sub.add_parser("search", help="Search lexical BM25 cache")
    sp_q.add_argument("query", help="Query text")
    sp_q.add_argument("--top", type=int, default=15)
    sp_q.add_argument("--auto-heal", action="store_true")

    sub.add_parser("status", help="Show external lexical cache status")

    sp_sha = sub.add_parser("sha", help="Lookup cached body_sha256 for given rel_path")
    sp_sha.add_argument("rel_paths", nargs="+")
    return ap


def main() -> int:
    ap = build_arg_parser()
    args = ap.parse_args()
    cmd = args.cmd or "status"

    if cmd == "sync":
        if getattr(args, "file", ""):
            res = sync_single_file(VAULT, str(args.file))
        else:
            res = sync_lexical_index(force_rebuild=bool(args.force))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    if cmd == "search":
        t0 = time.perf_counter()
        hits = lexical_search(args.query, top=args.top, auto_heal=bool(args.auto_heal))
        print(
            json.dumps(
                {"query": args.query, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2), "hits": hits},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if cmd == "sha":
        res = lookup_cached_body_sha256(list(args.rel_paths))
        print(json.dumps({k: {"mtime_ns": v[0], "size": v[1], "body_sha256": v[2]} for k, v in res.items()}, ensure_ascii=False, indent=2))
        return 0

    print(json.dumps(get_lexical_status(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
