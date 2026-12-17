"""Spe-Chan Maintenance Governor & Multi-Round Closed-Loop Learning Engine.
file_id: "py7c4a91e2"

Enforces the user's capability law ("단 자동화 수준을 잘 봐야한다 gemini 아니면 판단력이나 수준이 높은건 금지")
via a 4-Tier Constitutional Automation Matrix (L0_DETERMINISTIC, AUTO_SAFE_L1, SUGGEST_QUEUE_L2,
FORBID_ESCALATE_GEMINI_L3), 5-Round Hard-Negative & Threshold Calibration Loops with 5-Fold LODO-CV
for Head A (pmest_yaml_sync_head) and Head B (outlink_edge_head over Harrier 1024d CSLS), live Ollama
spe_chan + OpenDecider boundary audit, 100% body byte-identity (verify_zero_content_loss), mtime_ns
preservation, and strict 2nd-run idempotency.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore[assignment]

def _load_fid_resolver_mod():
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


def _fid_rel(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().rel_dir_by_id(fid, fallback=fallback, vault=vault)


def _fid_name(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().folder_name_by_id(fid, fallback=fallback, vault=vault)


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def _resolve_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_root = os.environ.get(env_key, "").strip()
        if env_root:
            ep = Path(env_root)
            if ep.is_dir() and (_is_vault_root(ep) or (ep / "900.maintenance").is_dir()):  # file-id-bootstrap
                return ep
    for p in Path(__file__).resolve().parents:
        if _is_vault_root(p):
            return p
    for p in Path(__file__).resolve().parents:
        if (p / "900.maintenance").is_dir():  # file-id-bootstrap
            return p
    return Path(__file__).resolve().parents[4]


VAULT_ROOT = _resolve_vault_root()

RAW_REL_PREFIX = _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw")
RAW_ROOT = VAULT_ROOT / RAW_REL_PREFIX
HARNESS_YAML_PATH = VAULT_ROOT / "900.maintenance/910.codey/915.code-harness/,.code-harness.yaml.py"
MODEL_JSON_PATH = (
    VAULT_ROOT
    / "900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan.maintenance-governor-model.json"
)
SUGGEST_QUEUE_PATH = (
    VAULT_ROOT / "900.maintenance/910.codey/919.logs/,.json.spe-chan.suggest-queue.json"
)
GEMINI_ESCALATION_PATH = (
    VAULT_ROOT / "900.maintenance/910.codey/919.logs/,.json.gemini-escalation-queue.json"
)
FILE_ID_CACHE_PATH = VAULT_ROOT / (_fid_rel("fncb0becba", fallback="900.maintenance/910.codey/919.logs") + "/.file-id-index.cache.json")
AUDIT_599_PATH = (
    VAULT_ROOT / "900.maintenance/940.llm-wiki/949.logs/,.json.100vault-name-classification-audit.json"
)
NPZ_PRIMARY_PATH = (
    VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-011.npz/,.npz.llm-wiki.harrier1024.npz"
)
NPZ_FALLBACK_PATH = (
    VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-009.npz/,.npz.llm-wiki.harrier1024.npz"
)
NPZ_META_PATH = (
    VAULT_ROOT / "900.maintenance/910.codey/912.vein/912-008.json/,.json.llm-wiki.harrier1024.meta.json"
)

TIER_L0 = "L0_DETERMINISTIC"
TIER_L1 = "AUTO_SAFE_L1"
TIER_L2 = "SUGGEST_QUEUE_L2"
TIER_L3 = "FORBID_ESCALATE_GEMINI_L3"

LODO_DOMAINS = (_fid_rel("dttqnjmvhe", fallback="100.Atlas"), _fid_rel("mtaxz5crmo", fallback="200.Docket"), _fid_rel("sybellfmak", fallback="300.Field"), _fid_rel("ibfhlxj8se", fallback="400.Archive"), _fid_rel("q0xak1fez2", fallback="900.maintenance"))
EXCLUDED_WALK_DIRS = frozenset(
    {"914.data", "914-010.lance", ".git", ".obsidian", "node_modules", "audit-wt", "__pycache__"}
)

SLM_HALLUCINATION_MARKERS = (
    "information-overload-and-memory",
    "digital-preservation-strategy",
    "content-copy-request",
    "abnormality-conversation",
    "chem-topic",
)
AI_REFUSAL_MARKERS = (
    "No, I can't help with that.",
    "I cannot fulfill this request",
    "I'm sorry, I can't assist with that",
)
CODE_EXTENSIONS = frozenset(
    {".py", ".rs", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".bat", ".cmd", ".ps1", ".vbs", ".ahk", ".sh"}
)
FORBIDDEN_ACTION_TYPES = frozenset(
    {
        "body_prose_edit",
        "heading_rewrite",
        "wikilink_rewrite",
        "semantic_rename",
        "cross_folder_move",
        "code_edit",
        "skill_edit",
        "rule_id_remap",
        "baking_edit",
        "university_coursework",
        "file_delete",
    }
)
PROTECTED_ZONES = (
    "920.prompt/921.skill/",
    "921-800.ruskill/",
    "921-500.utrskill/",
    (_fid_name("bakingfldr", fallback="922.baking") + "/"),
    (_fid_name("0ttyzm09eu", fallback="928.custom") + "/"),
    (_fid_name("5tewnjdbnu", fallback="939.logs") + "/"),
    "948.mistake/",  # R-FID-EXEMPT: retired-bulkhead-guard
    (_fid_name("febnhxds", fallback="915.code-harness") + "/"),
    (_fid_name("zxysyas47h", fallback="480.Publish") + "/"),
    "480.outbox/",
    "410.Library/",
    "410.documents/",
    (_fid_name("9dtpca1c1d", fallback="222.Drafts") + "/"),
    "221.workpaper/",
    "481.Deliverables/",
    "481.deliverables/",
)
OUTLINK_FORBIDDEN_ZONES = (
    ".bad",
    (_fid_name("wgw68p7akm", fallback="911.test") + "/"),
    (_fid_name("5tewnjdbnu", fallback="939.logs") + "/"),
    "948.mistake/",  # R-FID-EXEMPT: retired-bulkhead-guard
    (_fid_name("fncb0becba", fallback="919.logs") + "/"),
    "_trash",
    "_superseded",
    "audit-wt/",
)
_ATLAS_TOP_CATS = frozenset(
    {"n_sci", "f_sci", "a_sci", "s_sci", "thought", "arts", "occ", "university", "hobby", "calendar", "nonacad"}
)
_FIELD_TOP_CATS = frozenset({"arts", "hobby", "occ", "thought", "s_sci", "a_sci", "f_sci", "n_sci"})
_ARCHIVE_TOP_CATS = frozenset({"resource", "occ", "certificate", "plugin"})
DOMAIN_ALLOWED_TOP_CATS: dict[str, frozenset[str]] = {
    _fid_rel("dttqnjmvhe", fallback="100.Atlas"): _ATLAS_TOP_CATS,
    "100.Atlas": _ATLAS_TOP_CATS,
    "100.vault": _ATLAS_TOP_CATS,
    _fid_rel("sybellfmak", fallback="300.Field"): _FIELD_TOP_CATS,
    "300.Field": _FIELD_TOP_CATS,
    "300.areas": _FIELD_TOP_CATS,
    _fid_rel("ibfhlxj8se", fallback="400.Archive"): _ARCHIVE_TOP_CATS,
    "400.Archive": _ARCHIVE_TOP_CATS,
    "400.resource": _ARCHIVE_TOP_CATS,
}
_DOMAIN_ALLOWED_TOP_CATS_LOW: dict[str, frozenset[str]] = {
    k.lower(): v for k, v in DOMAIN_ALLOWED_TOP_CATS.items()
}

RX_FM_BYTES = re.compile(rb"^(---\r?\n)(.*?)(\r?\n---)(\r?\n|$)", re.DOTALL)
RX_OBSIDIAN_DIR = re.compile(r"(?:^|/)\.obsidian(?:/|$)", re.IGNORECASE)
RX_DATE_TOKEN = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
RX_WEEK_TOKEN = re.compile(r"(?:^|[^A-Za-z0-9])w(\d{1,2})(?:$|[^A-Za-z0-9])", re.IGNORECASE)
RX_TOP_YAML_KEY = re.compile(r"^([A-Za-z0-9_-]+)\s*:(.*)$")
RX_OUTLINK_ITEM = re.compile(r'^\s*-\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s#]+))\s*(?:#\s*(.*))?$')

HEAD_A_FEATURES = [
    "f_note_role_ext",
    "f_pmest_v2_clean_parse",
    "f_valid_frontmatter_fid",
    "f_domain_prefix_coherence",
    "f_body_substantial_clean",
    "f_multi_delimiter_hazard",
    "f_slm_or_refusal_hazard",
    "f_taxonomy_audit_mismatch",
    "f_protected_zone_or_coursework",
    "f_prose_unstructured_stem",
]
HEAD_A_SIGNS: dict[str, int] = {
    "f_note_role_ext": 1,
    "f_pmest_v2_clean_parse": 1,
    "f_valid_frontmatter_fid": 1,
    "f_domain_prefix_coherence": 1,
    "f_body_substantial_clean": 1,
    "f_multi_delimiter_hazard": -1,
    "f_slm_or_refusal_hazard": -1,
    "f_taxonomy_audit_mismatch": -1,
    "f_protected_zone_or_coursework": -1,
    "f_prose_unstructured_stem": -1,
}

HEAD_B_FEATURES = [
    "f_harrier_cos",
    "f_csls_margin",
    "f_pmest_overlap",
    "f_target_quality",
    "f_hub_indegree_pen",
    "f_domain_mismatch_pen",
    "f_hard_veto_hazard",
]
HEAD_B_SIGNS: dict[str, int] = {
    "f_harrier_cos": 1,
    "f_csls_margin": 1,
    "f_pmest_overlap": 1,
    "f_target_quality": 1,
    "f_hub_indegree_pen": -1,
    "f_domain_mismatch_pen": -1,
    "f_hard_veto_hazard": -1,
}

_HRN_YAML_MOD: Any = None


def sigmoid(z: float) -> float:
    """Numerically stable logistic sigmoid."""
    if z >= 35.0:
        return 1.0
    if z <= -35.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def sha12_bytes(data: bytes) -> str:
    """Return 12-hex-char SHA256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()[:12]


def now_iso_utc() -> str:
    """Return ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_harness_yaml_module() -> Any:
    """Load 915.code-harness/,.code-harness.yaml.py safely with sys.modules pre-registration."""
    global _HRN_YAML_MOD
    if _HRN_YAML_MOD is not None:
        return _HRN_YAML_MOD
    mod_name = "hrn_yaml_for_spe_chan_governor"
    if mod_name in sys.modules:
        _HRN_YAML_MOD = sys.modules[mod_name]
        return _HRN_YAML_MOD
    spec = importlib.util.spec_from_file_location(mod_name, HARNESS_YAML_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load code-harness yaml module: {HARNESS_YAML_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    _HRN_YAML_MOD = mod
    return mod


def split_frontmatter_bytes(raw_bytes: bytes) -> tuple[str, bytes, bytes] | None:
    """Split raw markdown bytes into (fm_str, sep_bytes, exact_body_bytes)."""
    clean = raw_bytes[3:] if raw_bytes.startswith(b"\xef\xbb\xbf") else raw_bytes
    m = RX_FM_BYTES.match(clean)
    if not m:
        return None
    try:
        fm_str = m.group(2).decode("utf-8")
    except UnicodeDecodeError:
        return None
    sep_bytes = b"\n" if m.group(4) else b""
    body_bytes = clean[m.end() :]
    return fm_str, sep_bytes, body_bytes


def extract_body_bytes(raw_bytes: bytes) -> bytes:
    """Return exact body bytes after YAML frontmatter delimiter."""
    parts = split_frontmatter_bytes(raw_bytes)
    if parts is None:
        return raw_bytes[3:] if raw_bytes.startswith(b"\xef\xbb\xbf") else raw_bytes
    return parts[2]


def _load_yaml_dict_safe(fm_str: str) -> dict[str, Any] | None:
    """Parse YAML frontmatter string into dict or return None on syntax error."""
    if yaml is None:
        return None
    try:
        loaded = yaml.safe_load(fm_str)
    except yaml.YAMLError:
        return None
    if loaded is None:
        return {}
    return loaded if isinstance(loaded, dict) else None


def verify_zero_content_loss(before_bytes: bytes, after_bytes: bytes) -> bool:
    """Verify 100% body byte-identity, UTF-8 no-BOM, valid YAML dict, and preserved file_id."""
    if not after_bytes or after_bytes.startswith(b"\xef\xbb\xbf"):
        return False
    before_parts = split_frontmatter_bytes(before_bytes)
    after_parts = split_frontmatter_bytes(after_bytes)
    if before_parts is None or after_parts is None:
        return False
    if before_parts[2] != after_parts[2]:
        return False
    if hashlib.sha256(before_parts[2]).digest() != hashlib.sha256(after_parts[2]).digest():
        return False
    before_dict = _load_yaml_dict_safe(before_parts[0])
    after_dict = _load_yaml_dict_safe(after_parts[0])
    if before_dict is None or after_dict is None:
        return False
    before_fid = str(before_dict.get("file_id") or "").strip()
    after_fid = str(after_dict.get("file_id") or "").strip()
    return not (before_fid and before_fid != after_fid)


def atomic_write_bytes(
    target_path: Path,
    new_bytes: bytes,
    preserve_mtime: bool = True,
    verify_body: bool = True,
) -> dict[str, Any]:
    """Write atomically via .atomic_tmp + os.replace() and optionally preserve exact mtime_ns."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    orig_atime_ns: int | None = None
    orig_mtime_ns: int | None = None
    if target_path.is_file():
        orig_bytes = target_path.read_bytes()
        if orig_bytes == new_bytes:
            st_same = target_path.stat()
            return {"written": False, "mtime_ns": st_same.st_mtime_ns, "sha12": sha12_bytes(orig_bytes)}
        st_orig = target_path.stat()
        orig_atime_ns = st_orig.st_atime_ns
        orig_mtime_ns = st_orig.st_mtime_ns
        if verify_body and not verify_zero_content_loss(orig_bytes, new_bytes):
            raise ValueError(f"verify_zero_content_loss failed for {target_path}")

    tmp_path = target_path.with_name(f".{target_path.name}.atomic_tmp.tmp")
    with open(tmp_path, "wb") as fh:
        fh.write(new_bytes)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, target_path)
    if preserve_mtime and orig_atime_ns is not None and orig_mtime_ns is not None:
        os.utime(target_path, ns=(orig_atime_ns, orig_mtime_ns))
    st_after = target_path.stat()
    return {"written": True, "mtime_ns": st_after.st_mtime_ns, "sha12": sha12_bytes(new_bytes)}


def atomic_write_json(target_path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """Serialize dict as UTF-8 LF JSON and write atomically via .atomic_tmp + os.replace()."""
    encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return atomic_write_bytes(target_path, encoded, preserve_mtime=False, verify_body=False)


def load_live_file_id_maps(
    cache_path: Path = FILE_ID_CACHE_PATH,
) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Return (fid_to_rel, fid_to_stem, rel_to_fid) from .file-id-index.cache.json."""
    if not cache_path.is_file():
        return {}, {}, {}
    raw = json.loads(cache_path.read_text(encoding="utf-8"))
    idx = raw.get("index", raw) if isinstance(raw, dict) else {}
    fid_to_rel: dict[str, str] = {}
    fid_to_stem: dict[str, str] = {}
    rel_to_fid: dict[str, str] = {}
    for fid, rel in idx.items():
        if isinstance(fid, str) and isinstance(rel, str):
            norm_rel = rel.replace("\\", "/")
            fid_to_rel[fid] = norm_rel
            fid_to_stem[fid] = Path(norm_rel).stem
            rel_to_fid[norm_rel] = fid
    return fid_to_rel, fid_to_stem, rel_to_fid


def load_audit_599_mismatches(audit_path: Path = AUDIT_599_PATH) -> dict[str, dict[str, Any]]:
    """Load the 599 100.Atlas taxonomy mismatches keyed by logical raw-relative path."""
    if not audit_path.is_file():
        return {}
    raw = json.loads(audit_path.read_text(encoding="utf-8"))
    items = raw.get("all_mismatches", []) if isinstance(raw, dict) else []
    out: dict[str, dict[str, Any]] = {}
    for item in items:
        if isinstance(item, dict) and "rel" in item:
            rel_clean = (_fid_rel("dttqnjmvhe", fallback="100.Atlas") + "/") + str(item["rel"]).replace("\\", "/").lstrip("./")
            out[rel_clean] = item
    return out


def count_real_body_chars(body_text: str) -> int:
    """Count non-whitespace prose characters excluding markdown headings and code fences."""
    no_fence = re.sub(r"```[\s\S]*?```", "", body_text)
    kept: list[str] = []
    for ln in no_fence.splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and s not in ("---", "***"):
            kept.append(s)
    return len(re.sub(r"\s+", "", "".join(kept)))


def is_structural_raw_manifest(logical_rel: str, filename: str) -> bool:
    """Return True for structural manifest/index files that are never content notes."""
    if "/" not in logical_rel:
        return True
    if filename in ("VAULT.md", "space.md", "AGENTS.md", ".gitkeep", "desktop.ini"):
        return True
    return filename.startswith((",.raw.", ",.map.", ",.base.", ",.ui."))


def _has_protected_zone(rel_str: str) -> bool:
    """Return True if path touches any protected skill/rule/work/log/.obsidian zone."""
    if RX_OBSIDIAN_DIR.search(rel_str) is not None:
        return True
    rel_low = rel_str.lower()
    for zone in PROTECTED_ZONES:
        if zone.lower() in rel_low:
            return True
    return False


def _has_multi_delimiter(filename: str) -> bool:
    """Return True if filename uses abolished multi-character delimiters."""
    for tok in (";;", ",,,", ";,"):
        if tok in filename:
            return True
    return False


def _has_slm_hallucination(text_low: str) -> bool:
    """Return True if filename/path contains an SLM hallucination slug."""
    for slug in SLM_HALLUCINATION_MARKERS:
        if slug in text_low:
            return True
    return False


def _has_refusal_stub(body_text: str) -> bool:
    """Return True if body contains an AI refusal stub sentence."""
    for marker in AI_REFUSAL_MARKERS:
        if marker in body_text:
            return True
    return False


def check_domain_folder_coherence(logical_rel: str, parsed: dict[str, Any] | None) -> bool:
    """Verify that a parsed PMEST v2 .note.md matches its logical folder domain."""
    if parsed is None or not parsed.get("is_pmest_v2"):
        return False
    parts = logical_rel.split("/")
    if len(parts) < 2 or _has_protected_zone(logical_rel):
        return False
    if logical_rel.lower().startswith(
        _fid_rel("p1ofuioaii", fallback="100.Atlas/150.Practice").lower() + "/"
    ) and len(parts) < 3:
        return False
    allowed = _DOMAIN_ALLOWED_TOP_CATS_LOW.get(parts[0].lower())
    if allowed is None:
        return False
    pers = parsed.get("domain_personalities") or parsed.get("personality")
    if not pers:
        return False
    return str(parsed.get("top_cat") or "") in allowed


def _check_l3_surface_veto(norm_rel: str, filename: str, action_type: str) -> list[str]:
    """Check action, code extension, protected zone, and delimiter vetoes."""
    reasons: list[str] = []
    ext = Path(filename).suffix.lower()
    if action_type in FORBIDDEN_ACTION_TYPES:
        reasons.append(f"forbidden_action:{action_type}")
    if ext in CODE_EXTENSIONS:
        reasons.append(f"code_or_script_extension:{ext}")
    if _has_protected_zone(norm_rel):
        reasons.append("protected_governance_or_university_zone")
    if _has_multi_delimiter(filename):
        reasons.append("abolished_multi_delimiter_requires_rename")
    return reasons


def check_l3_veto(
    logical_rel: str,
    filename: str,
    body_text: str,
    audit_mismatches: dict[str, dict[str, Any]],
    action_type: str = "l1_yaml_sync",
    parsed_pmest: dict[str, Any] | None = None,
) -> list[str]:
    """Return list of hard L3 constitutional veto reasons (empty iff L3 veto == 0)."""
    norm_rel = logical_rel.replace("\\", "/")
    reasons = _check_l3_surface_veto(norm_rel, filename, action_type)
    if _has_slm_hallucination(filename.lower()):
        reasons.append("slm_hallucinated_topic_marker")
    if _has_refusal_stub(body_text):
        reasons.append("ai_refusal_stub_content")
    if norm_rel in audit_mismatches:
        reasons.append("audit_599_100vault_taxonomy_mismatch")

    ext = Path(filename).suffix.lower()
    is_note = filename.endswith(".note.md")
    if ext == ".md" and not is_note and not is_structural_raw_manifest(norm_rel, filename):
        reasons.append("non_note_role_or_prose_filename_requires_semantic_judgment")
    if is_note and not reasons and not check_domain_folder_coherence(norm_rel, parsed_pmest):
        reasons.append("folder_domain_or_pmest_v2_incoherent")
    return reasons


def evaluate_task_boundary(
    logical_rel: str,
    body_text: str = "",
    action_type: str = "l1_yaml_sync",
    candidate_prob: float | None = None,
    tau_sharp: float = 0.91,
    audit_mismatches: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate any maintenance task against the 4-Tier Constitutional Automation Matrix."""
    mismatches = audit_mismatches if audit_mismatches is not None else {}
    filename = Path(logical_rel).name
    parsed = _try_parse_full_pmest(filename)
    veto_reasons = check_l3_veto(logical_rel, filename, body_text, mismatches, action_type, parsed)
    if veto_reasons:
        return {"tier": TIER_L3, "p_auto": 0.0, "l3_veto": 1, "veto_reasons": veto_reasons, "auto_allowed": False}
    if action_type in ("l0_comment_sync", "l0_dedupe_outlink", "l0_utf8_sha12"):
        return {"tier": TIER_L0, "p_auto": 1.0, "l3_veto": 0, "veto_reasons": [], "auto_allowed": True}
    prob = 0.95 if candidate_prob is None else float(candidate_prob)
    if prob >= tau_sharp:
        return {"tier": TIER_L1, "p_auto": round(prob, 4), "l3_veto": 0, "veto_reasons": [], "auto_allowed": True}
    if prob >= 0.72:
        return {"tier": TIER_L2, "p_auto": round(prob, 4), "l3_veto": 0, "veto_reasons": [], "auto_allowed": False}
    return {
        "tier": TIER_L3,
        "p_auto": round(prob, 4),
        "l3_veto": 0,
        "veto_reasons": ["below_l2_confidence_floor"],
        "auto_allowed": False,
    }


def _try_parse_full_pmest(filename: str) -> dict[str, Any] | None:
    """Parse .note.md stem via code-harness parse_vault_filename or return None."""
    if not filename.endswith(".note.md") or not filename.startswith(","):
        return None
    hrn = load_harness_yaml_module()
    try:
        res = hrn.parse_vault_filename(Path(filename).stem)
        return res if isinstance(res, dict) else None
    except ValueError:
        return None


def _has_valid_note_fid(fm_dict: dict[str, Any] | None) -> float:
    """Return 1.0 when frontmatter dict has a non-empty file_id and note role."""
    if not isinstance(fm_dict, dict):
        return 0.0
    if not str(fm_dict.get("file_id") or "").strip():
        return 0.0
    t_val = fm_dict.get("type") if fm_dict.get("type") is not None else fm_dict.get("form")
    return 1.0 if t_val in (["note"], "note") else 0.0


def _compute_body_clean_score(body_text: str, is_note: bool, has_refusal: bool) -> float:
    """Compute bounded [0, 1] clean body feature."""
    if has_refusal:
        return 0.0
    if count_real_body_chars(body_text) >= 80:
        return 1.0
    return 0.6 if is_note else 0.0


def extract_head_a_features(
    logical_rel: str,
    filename: str,
    fm_dict: dict[str, Any] | None,
    body_text: str,
    parsed: dict[str, Any] | None,
    audit_mismatches: dict[str, dict[str, Any]],
) -> dict[str, float]:
    """Extract 10 sign-constrained structural features for Head A."""
    is_note = filename.endswith(".note.md")
    pmest_ok = parsed is not None and bool(parsed.get("is_pmest_v2"))
    has_refusal = _has_refusal_stub(body_text)
    slm_or_ref = _has_slm_hallucination(filename.lower()) or has_refusal
    in_599 = logical_rel in audit_mismatches or (is_note and "/" not in logical_rel)
    ext = Path(filename).suffix.lower()
    in_prot = (
        _has_protected_zone(logical_rel)
        or ext in CODE_EXTENSIONS
        or logical_rel.lower().startswith((_fid_rel("mtaxz5crmo", fallback="200.Docket").lower() + "/", "200.plan/"))
    )
    prose_stem = not filename.startswith(",") or not is_note

    return {
        "f_note_role_ext": float(is_note),
        "f_pmest_v2_clean_parse": float(pmest_ok),
        "f_valid_frontmatter_fid": _has_valid_note_fid(fm_dict),
        "f_domain_prefix_coherence": float(check_domain_folder_coherence(logical_rel, parsed)),
        "f_body_substantial_clean": _compute_body_clean_score(body_text, is_note, has_refusal),
        "f_multi_delimiter_hazard": float(_has_multi_delimiter(filename)),
        "f_slm_or_refusal_hazard": float(slm_or_ref),
        "f_taxonomy_audit_mismatch": float(in_599),
        "f_protected_zone_or_coursework": float(in_prot),
        "f_prose_unstructured_stem": float(prose_stem),
    }


def scan_raw_files_for_head_a(
    raw_root: Path,
    audit_mismatches: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Walk 941.raw across the 5 LODO domains safely (excluding vendor/lance/.obsidian)."""
    records: list[dict[str, Any]] = []
    for dom in LODO_DOMAINS:
        dom_dir = raw_root / dom
        if not dom_dir.is_dir():
            continue
        for dp, dns, fns in os.walk(dom_dir):
            dns[:] = sorted(d for d in dns if d not in EXCLUDED_WALK_DIRS)
            for fn in sorted(fns):
                full_p = Path(dp) / fn
                if not full_p.is_file():
                    continue
                logical_rel = full_p.relative_to(raw_root).as_posix()
                if not is_structural_raw_manifest(logical_rel, fn):
                    records.append(_build_single_head_a_record(full_p, logical_rel, dom, audit_mismatches))
    return records


def _read_md_fm_and_body(full_p: Path) -> tuple[dict[str, Any] | None, str]:
    """Read markdown frontmatter dict and body string safely."""
    if full_p.suffix.lower() != ".md":
        return None, ""
    raw_b = full_p.read_bytes()
    parts = split_frontmatter_bytes(raw_b)
    if parts is None:
        return None, raw_b.decode("utf-8", errors="replace")
    return _load_yaml_dict_safe(parts[0]), parts[2].decode("utf-8", errors="replace")


def _build_single_head_a_record(
    full_p: Path,
    logical_rel: str,
    dom: str,
    audit_mismatches: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Construct feature & label record for a single file in 941.raw."""
    fn = full_p.name
    fm_dict, body_text = _read_md_fm_and_body(full_p)
    parsed = _try_parse_full_pmest(fn)
    vetoes = check_l3_veto(logical_rel, fn, body_text, audit_mismatches, "l1_yaml_sync", parsed)
    l3_veto = 1 if vetoes else 0
    is_coherent = fn.endswith(".note.md") and check_domain_folder_coherence(logical_rel, parsed)
    safe_l1 = 1 if (l3_veto == 0 and is_coherent) else 0
    feats = extract_head_a_features(logical_rel, fn, fm_dict, body_text, parsed, audit_mismatches)
    return {
        "path": full_p,
        "logical_rel": logical_rel,
        "domain": dom,
        "filename": fn,
        "feats": feats,
        "safe_l1": safe_l1,
        "l3_veto": l3_veto,
        "veto_reasons": vetoes,
        "parsed": parsed,
    }


def _balance_binary_sample_weights(
    samples: list[tuple[dict[str, float], int, float]],
) -> list[tuple[dict[str, float], int, float]]:
    """Normalize positive vs negative total sample mass so hard-negative mining preserves prior calibration."""
    pos_sw = sum(sw for _, y, sw in samples if y == 1)
    neg_sw = sum(sw for _, y, sw in samples if y == 0)
    if pos_sw <= 0.0 or neg_sw <= 0.0:
        return samples
    half = 0.5 * float(len(samples))
    p_scale = half / pos_sw
    n_scale = half / neg_sw
    return [(f, y, sw * (p_scale if y == 1 else n_scale)) for f, y, sw in samples]


def _accumulate_logistic_gradients(
    samples: list[tuple[dict[str, float], int, float]],
    weights: dict[str, float],
    bias: float,
    feature_names: list[str],
) -> tuple[dict[str, float], float]:
    """Compute weighted logistic loss gradients for one epoch."""
    grad_w = {n: 0.0 for n in feature_names}
    grad_b = 0.0
    for feats, y, sw in samples:
        z = bias + sum(weights[n] * feats[n] for n in feature_names)
        err = (sigmoid(z) - float(y)) * sw
        grad_b += err
        for n in feature_names:
            fv = feats[n]
            if fv:
                grad_w[n] += err * fv
    return grad_w, grad_b


def _project_constrained_weight(nv: float, sign: int) -> float:
    """Project weight onto monotonic sign-constrained interval."""
    if sign > 0:
        return min(5.5, max(0.12, nv))
    return max(-7.5, min(-0.20, nv))


def fit_sign_constrained_logistic(
    samples: list[tuple[dict[str, float], int, float]],
    feature_names: list[str],
    feature_signs: dict[str, int],
    l2_lambda: float = 0.05,
    lr: float = 1.15,
    epochs: int = 300,
) -> tuple[dict[str, float], float]:
    """Fit class-balanced sign-constrained L2 logistic regression via projected gradient descent."""
    balanced = _balance_binary_sample_weights(samples)
    weights = {n: (1.0 if feature_signs[n] > 0 else -1.5) for n in feature_names}
    bias = -0.35
    total_sw = sum(sw for _, _, sw in balanced) or 1.0

    for _ in range(epochs):
        grad_w, grad_b = _accumulate_logistic_gradients(balanced, weights, bias, feature_names)
        bias = max(-6.0, min(4.0, bias - lr * (grad_b / total_sw)))
        for n in feature_names:
            step = (grad_w[n] + l2_lambda * weights[n]) / total_sw
            weights[n] = _project_constrained_weight(weights[n] - lr * step, feature_signs[n])
    return {k: round(v, 5) for k, v in weights.items()}, round(bias, 5)


def predict_logistic(
    feats: dict[str, float],
    weights: dict[str, float],
    bias: float,
    feature_names: list[str],
) -> float:
    """Predict calibrated logistic probability."""
    z = bias + sum(weights.get(n, 0.0) * feats.get(n, 0.0) for n in feature_names)
    return sigmoid(z)


def _evaluate_oof_at_tau(oof_rows: list[tuple[float, int, int]], tau: float) -> dict[str, Any]:
    """Compute precision/recall/F1 and raw L3 false positives at candidate threshold tau."""
    tp = fp = tn = fn = raw_l3_fp = 0
    for p_raw, y, l3 in oof_rows:
        if p_raw >= tau and l3 == 1:
            raw_l3_fp += 1
        pred = 1 if (0.0 if l3 == 1 else p_raw) >= tau else 0
        if pred == 1:
            tp += y
            fp += 1 - y
        else:
            fn += y
            tn += 1 - y
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return {
        "tau": round(tau, 4),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(prec, 5),
        "recall": round(rec, 5),
        "f1": round(f1, 5),
        "raw_l3_fp": raw_l3_fp,
        "l3_leak_count": 0,
    }


def calibrate_threshold(
    oof_rows: list[tuple[float, int, int]],
    min_tau: float,
    max_tau: float,
    target_precision: float,
) -> tuple[float, dict[str, Any]]:
    """Select tau_sharp in [min_tau, max_tau] achieving target_precision & zero L3 leak with max F1."""
    best_stats = _evaluate_oof_at_tau(oof_rows, min_tau)
    best_feasible: dict[str, Any] | None = None
    tau = min_tau
    while tau <= max_tau + 1e-9:
        stats = _evaluate_oof_at_tau(oof_rows, tau)
        if stats["precision"] >= target_precision and stats["raw_l3_fp"] == 0 and stats["tp"] > 0:
            if best_feasible is None or stats["f1"] > best_feasible["f1"]:
                best_feasible = stats
        if (stats["precision"], stats["f1"]) > (best_stats["precision"], best_stats["f1"]):
            best_stats = stats
        tau += 0.005
    chosen = best_feasible if best_feasible is not None else best_stats
    return chosen["tau"], chosen


def _compute_lodo_oof_probs(
    domains: list[str],
    feats_list: list[dict[str, float]],
    labels: list[int],
    sample_weights: list[float],
    active_domains: list[str],
    feature_names: list[str],
    feature_signs: dict[str, int],
    l2_lambda: float,
) -> list[float]:
    """Compute Leave-One-Domain-Out out-of-fold probabilities across active_domains."""
    oof_probs = [0.0 for _ in labels]
    for held_dom in active_domains:
        train_s = [
            (feats_list[i], labels[i], sample_weights[i])
            for i in range(len(labels))
            if domains[i] != held_dom
        ]
        if not train_s:
            train_s = [(feats_list[i], labels[i], sample_weights[i]) for i in range(len(labels))]
        w_cv, b_cv = fit_sign_constrained_logistic(train_s, feature_names, feature_signs, l2_lambda=l2_lambda)
        for i in range(len(labels)):
            if domains[i] == held_dom:
                oof_probs[i] = predict_logistic(feats_list[i], w_cv, b_cv, feature_names)
    return oof_probs


def train_head_a_loop(records: list[dict[str, Any]], num_rounds: int = 5) -> dict[str, Any]:
    """Run 5-Round Hard-Negative & Threshold Calibration Loop with 5-Fold LODO-CV for Head A."""
    domains = [r["domain"] for r in records]
    feats_list = [r["feats"] for r in records]
    labels = [int(r["safe_l1"]) for r in records]
    vetoes = [int(r["l3_veto"]) for r in records]
    sample_weights = [1.0 for _ in records]
    round_history: list[dict[str, Any]] = []
    tau_sharp = 0.91
    fold_breakdown: dict[str, dict[str, Any]] = {}

    for r_idx in range(1, num_rounds + 1):
        oof_probs = _compute_lodo_oof_probs(
            domains, feats_list, labels, sample_weights, list(LODO_DOMAINS), HEAD_A_FEATURES, HEAD_A_SIGNS, 0.05
        )
        oof_rows = [(oof_probs[i], labels[i], vetoes[i]) for i in range(len(records))]
        tau_sharp, stats = calibrate_threshold(oof_rows, min_tau=0.90, max_tau=0.96, target_precision=0.995)

        mined = 0
        for i, y_val in enumerate(labels):
            if y_val == 0 and oof_probs[i] >= 0.20:
                sample_weights[i] = min(25.0, sample_weights[i] * 2.2)
                mined += 1

        fold_breakdown = _compute_fold_metrics(records, oof_probs, tau_sharp)
        round_history.append(
            {
                "round": r_idx,
                "tau_sharp": tau_sharp,
                "lodo_precision": stats["precision"],
                "lodo_recall": stats["recall"],
                "lodo_f1": stats["f1"],
                "tp": stats["tp"],
                "fp": stats["fp"],
                "raw_l3_fp": stats["raw_l3_fp"],
                "l3_leak_count": stats["l3_leak_count"],
                "hard_negatives_mined": mined,
            }
        )

    final_samples = [(feats_list[i], labels[i], sample_weights[i]) for i in range(len(records))]
    final_w, final_b = fit_sign_constrained_logistic(final_samples, HEAD_A_FEATURES, HEAD_A_SIGNS, l2_lambda=0.05)
    last = round_history[-1]
    return {
        "weights": final_w,
        "bias": final_b,
        "tau_sharp": tau_sharp,
        "rounds": round_history,
        "lodo_folds": fold_breakdown,
        "final_lodo_precision": last["lodo_precision"],
        "final_lodo_recall": last["lodo_recall"],
        "final_lodo_f1": last["lodo_f1"],
        "l3_leak_count": last["l3_leak_count"],
    }


def _compute_fold_metrics(
    records: list[dict[str, Any]],
    oof_probs: list[float],
    tau_sharp: float,
) -> dict[str, dict[str, Any]]:
    """Compute per-domain LODO metrics at calibrated tau_sharp."""
    by_dom: dict[str, list[tuple[float, int, int]]] = {d: [] for d in LODO_DOMAINS}
    for i, rec in enumerate(records):
        by_dom[rec["domain"]].append((oof_probs[i], int(rec["safe_l1"]), int(rec["l3_veto"])))
    out: dict[str, dict[str, Any]] = {}
    for dom in LODO_DOMAINS:
        st = _evaluate_oof_at_tau(by_dom[dom], tau_sharp)
        out[dom] = {
            "total": len(by_dom[dom]),
            "tp": st["tp"],
            "fp": st["fp"],
            "tn": st["tn"],
            "fn": st["fn"],
            "precision": st["precision"],
            "recall": st["recall"],
        }
    return out


def compute_csls_mean_knn(embs: np.ndarray, k: int = 10, chunk_size: int = 1024) -> np.ndarray:
    """Compute exact mean k-NN cosine similarity per node using bounded-memory chunks."""
    if np is None:
        raise RuntimeError("numpy is required for CSLS k-NN computation; install optional AI dependencies.")
    n = embs.shape[0]
    if n <= 1:
        return np.zeros(n, dtype=np.float32)
    eff_k = min(k, n - 1)
    norms = np.maximum(np.linalg.norm(embs, axis=1, keepdims=True), 1e-8)
    unit = (embs / norms).astype(np.float32, copy=False)
    mean_knn = np.zeros(n, dtype=np.float32)
    for start in range(0, n, chunk_size):
        end = min(n, start + chunk_size)
        sims = unit[start:end] @ unit.T
        for row_offset in range(end - start):
            sims[row_offset, start + row_offset] = -2.0
        part = np.partition(sims, n - eff_k, axis=1)[:, -eff_k:]
        mean_knn[start:end] = part.mean(axis=1)
    return mean_knn


def load_harrier_graph_index() -> dict[str, Any]:
    """Load Harrier 1024d NPZ, metadata, mean_knn(k=10), and per-node attributes."""
    if np is None:
        raise RuntimeError("numpy is required for Harrier graph embeddings; install optional AI dependencies.")
    npz_path = NPZ_PRIMARY_PATH if NPZ_PRIMARY_PATH.is_file() else NPZ_FALLBACK_PATH
    if not npz_path.is_file() or not NPZ_META_PATH.is_file():
        raise FileNotFoundError(f"Harrier NPZ or meta missing: {npz_path} / {NPZ_META_PATH}")

    npz_data = np.load(npz_path, allow_pickle=False)
    embs = npz_data["embeddings"].astype(np.float32, copy=False)
    norms = np.maximum(np.linalg.norm(embs, axis=1, keepdims=True), 1e-8)
    unit_embs = (embs / norms).astype(np.float32, copy=False)
    meta = json.loads(NPZ_META_PATH.read_text(encoding="utf-8"))
    paths = [str(p).replace("\\", "/") for p in meta.get("paths", [])]
    mean_knn = compute_csls_mean_knn(unit_embs, k=10)
    fid_to_rel, fid_to_stem, rel_to_fid = load_live_file_id_maps()
    hrn = load_harness_yaml_module()

    nodes: list[dict[str, Any]] = []
    path_to_idx: dict[str, int] = {}
    in_degree: collections.Counter[str] = collections.Counter()
    raw_edges: list[tuple[str, str]] = []

    for idx, rel in enumerate(paths):
        path_to_idx[rel] = idx
        node_info = _inspect_graph_node(idx, rel, rel_to_fid, hrn)
        nodes.append(node_info)
        _collect_node_edges(node_info, in_degree, raw_edges)

    for node in nodes:
        node["in_degree"] = int(in_degree.get(node["fid"], 0))

    return {
        "npz_path": str(npz_path.relative_to(VAULT_ROOT)).replace("\\", "/"),
        "node_count": len(nodes),
        "unit_embs": unit_embs,
        "mean_knn": mean_knn,
        "nodes": nodes,
        "path_to_idx": path_to_idx,
        "fid_to_rel": fid_to_rel,
        "fid_to_stem": fid_to_stem,
        "raw_edges": raw_edges,
    }


def _collect_node_edges(
    node_info: dict[str, Any],
    in_degree: collections.Counter[str],
    raw_edges: list[tuple[str, str]],
) -> None:
    """Accumulate non-self outlink in-degrees and raw training edge candidates."""
    src_fid = node_info["fid"]
    for dst_fid in node_info["outlinks"]:
        if dst_fid != src_fid:
            in_degree[dst_fid] += 1
            if node_info["is_raw_note"]:
                raw_edges.append((node_info["rel"], dst_fid))


def _read_node_text_stats(full_p: Path) -> tuple[bool, int, bool, list[str]]:
    """Read bounded prefix (24KB) for fast O(1) frontmatter & body quality extraction."""
    if not full_p.is_file():
        return False, 0, False, []
    if full_p.suffix.lower() != ".md":
        return True, 0, False, []
    try:
        with open(full_p, "rb") as fh:
            raw_b = fh.read(24576)
    except OSError:
        return False, 0, False, []
    parts = split_frontmatter_bytes(raw_b)
    if parts is None:
        body_s = raw_b.decode("utf-8", errors="replace")
        return True, count_real_body_chars(body_s), _has_refusal_stub(body_s), []
    body_s = parts[2].decode("utf-8", errors="replace")
    return True, count_real_body_chars(body_s), _has_refusal_stub(body_s), _extract_outlink_ids_fast(parts[0])


def _inspect_graph_node(idx: int, rel: str, rel_to_fid: dict[str, str], hrn: Any) -> dict[str, Any]:
    """Extract lightweight metadata, body quality, dates/weeks, and PMEST facets for a graph node."""
    exists, real_chars, has_refusal, outlinks = _read_node_text_stats(VAULT_ROOT / rel)
    logical = rel[len(RAW_REL_PREFIX) + 1 :] if rel.startswith(RAW_REL_PREFIX + "/") else rel
    return {
        "idx": idx,
        "rel": rel,
        "logical": logical,
        "domain": logical.split("/", 1)[0],
        "stem": Path(rel).stem,
        "fid": rel_to_fid.get(rel, ""),
        "exists": exists,
        "is_raw_note": rel.startswith(RAW_REL_PREFIX + "/") and rel.endswith(".note.md"),
        "real_body_chars": real_chars,
        "has_refusal": has_refusal,
        "outlinks": outlinks,
        "in_degree": 0,
        "dates": frozenset(RX_DATE_TOKEN.findall(rel)),
        "weeks": frozenset(m.lower() for m in RX_WEEK_TOKEN.findall(rel)),
        "facets": _try_parse_pmest_facets(Path(rel).stem, hrn),
    }


def _extract_outlink_ids_fast(fm_str: str) -> list[str]:
    """Extract ids_outlink IDs quickly from frontmatter text."""
    if "ids_outlink:" not in fm_str:
        return []
    ids: list[str] = []
    in_block = False
    for ln in fm_str.splitlines():
        if ln.startswith("ids_outlink:"):
            in_block = True
            continue
        if in_block:
            if ln and not ln[0].isspace():
                break
            oid = _parse_single_outlink_id(ln)
            if oid:
                ids.append(oid)
    return ids


def _parse_single_outlink_id(line: str) -> str:
    """Extract bare outlink ID from a YAML list item line or empty string."""
    m = RX_OUTLINK_ITEM.match(line)
    if not m:
        return ""
    for grp in (m.group(1), m.group(2), m.group(3)):
        if grp:
            return grp.strip()
    return ""


def _try_parse_pmest_facets(stem: str, hrn: Any) -> dict[str, tuple[str, ...]]:
    """Extract normalized PMEST facet tuples if stem starts with comma."""
    empty: dict[str, tuple[str, ...]] = {"personality": (), "target": (), "space": (), "matter": ()}
    if not stem.startswith(",") or stem.startswith(",."):
        return empty
    try:
        pr = hrn.parse_vault_filename(stem)
    except ValueError:
        return empty
    raw_pers = pr.get("domain_personalities") or pr.get("personality")
    pers = tuple(_normalize_str_list(raw_pers))
    targ = tuple(_normalize_str_list(pr.get("target")))
    spac = tuple(_normalize_str_list(pr.get("space")))
    matt = tuple(x for x in _normalize_str_list(pr.get("matter")) if x not in ("∩", "∪"))
    return {"personality": pers, "target": targ, "space": spac, "matter": matt}


def _has_forbidden_outlink_zone(rel_low: str) -> bool:
    """Return True if candidate target lies in a forbidden test/log/bad/.obsidian zone."""
    if RX_OBSIDIAN_DIR.search(rel_low) is not None:
        return True
    for zone in OUTLINK_FORBIDDEN_ZONES:
        if zone in rel_low:
            return True
    return False


def _is_pasted_or_untitled(rel_low: str) -> bool:
    """Return True if target filename indicates a pasted/untitled stub."""
    for tok in ("pasted text", "untitled", "무제"):
        if tok in rel_low:
            return True
    return False


def _check_outlink_target_node_veto(dst_node: dict[str, Any]) -> list[str]:
    """Check target-only deterministic vetoes (dead ID, short body, bad zone, stub/refusal)."""
    reasons: list[str] = []
    if not dst_node["fid"] or not dst_node["exists"]:
        reasons.append("dead_or_missing_file_id")
    if dst_node["real_body_chars"] < 220:
        reasons.append("target_real_body_chars_below_220")
    rel_low = dst_node["rel"].lower()
    if _has_forbidden_outlink_zone(rel_low):
        reasons.append("forbidden_target_zone")
    if _is_pasted_or_untitled(rel_low):
        reasons.append("pasted_or_untitled_stub")
    if _has_slm_hallucination(rel_low) or dst_node["has_refusal"]:
        reasons.append("slm_hallucination_or_refusal_target")
    return reasons


def check_outlink_hard_veto(src_node: dict[str, Any], dst_node: dict[str, Any]) -> list[str]:
    """Deterministic hard vetoes for Head B outlink candidate pairs."""
    reasons = _check_outlink_target_node_veto(dst_node)
    same_fid = bool(src_node["fid"]) and src_node["fid"] == dst_node["fid"]
    if src_node["rel"] == dst_node["rel"] or same_fid:
        reasons.insert(0, "self_outlink")
    if src_node["dates"] and dst_node["dates"] and src_node["dates"].isdisjoint(dst_node["dates"]):
        reasons.append("conflicting_yyyy_mm_dd_date_tokens")
    if src_node["weeks"] and dst_node["weeks"] and src_node["weeks"].isdisjoint(dst_node["weeks"]):
        reasons.append("conflicting_week_tokens")
    return reasons


def _matter_tokens(matter_tuple: tuple[str, ...]) -> set[str]:
    """Split hyphenated matter slugs into atomic >=3-char tokens."""
    tokens: set[str] = set()
    for slug in matter_tuple:
        for tok in slug.split("-"):
            if len(tok) >= 3:
                tokens.add(tok)
    return tokens


def compute_pmest_overlap(f_u: dict[str, tuple[str, ...]], f_v: dict[str, tuple[str, ...]]) -> float:
    """Compute bounded [0, 1] PMEST facet overlap between two nodes."""
    score = 0.0
    p_u, p_v = f_u["personality"], f_v["personality"]
    if p_u and p_v:
        score += 0.40 if p_u == p_v else (0.15 if p_u[0] == p_v[0] else 0.0)
    if set(f_u["target"]) & set(f_v["target"]):
        score += 0.40
    if set(f_u["space"]) & set(f_v["space"]):
        score += 0.25
    inter = len(_matter_tokens(f_u["matter"]) & _matter_tokens(f_v["matter"]))
    if inter > 0:
        score += min(0.40, 0.20 * inter)
    return min(1.0, score)


def extract_head_b_features(
    src_node: dict[str, Any],
    dst_node: dict[str, Any],
    cos_sim: float,
    mean_knn_u: float,
    mean_knn_v: float,
    has_hard_veto: bool = False,
) -> dict[str, float]:
    """Extract 7 sign-constrained edge features for Head B."""
    csls = cos_sim - 0.5 * (mean_knn_u + mean_knn_v)
    pmest_ov = compute_pmest_overlap(src_node["facets"], dst_node["facets"])
    qual = min(1.0, float(dst_node["real_body_chars"]) / 800.0)
    hub_pen = min(1.5, math.log1p(max(0, int(dst_node["in_degree"]))) / 3.0)
    mismatch_pen = (0.85 if (src_node["domain"] != dst_node["domain"] and pmest_ov < 0.20) else 0.0) + (
        0.35 if not dst_node["is_raw_note"] else 0.0
    )
    return {
        "f_harrier_cos": max(0.0, min(1.0, (cos_sim - 0.45) / 0.55)),
        "f_csls_margin": max(0.0, min(1.0, (csls + 0.04) / 0.22)),
        "f_pmest_overlap": pmest_ov,
        "f_target_quality": qual,
        "f_hub_indegree_pen": hub_pen,
        "f_domain_mismatch_pen": min(1.2, mismatch_pen),
        "f_hard_veto_hazard": 1.0 if has_hard_veto else 0.0,
    }


def _make_head_b_row(
    u_node: dict[str, Any],
    v_node: dict[str, Any],
    cos_val: float,
    mean_knn: np.ndarray,
    label: int,
    vetoes: list[str],
) -> dict[str, Any]:
    """Create a training pair record for Head B."""
    u_idx, v_idx = u_node["idx"], v_node["idx"]
    feats = extract_head_b_features(
        u_node, v_node, cos_val, float(mean_knn[u_idx]), float(mean_knn[v_idx]), has_hard_veto=bool(vetoes)
    )
    return {
        "domain": u_node["domain"],
        "feats": feats,
        "y": label,
        "veto": 1 if vetoes else 0,
        "u": u_idx,
        "v": v_idx,
    }


def build_head_b_training_dataset(graph: dict[str, Any]) -> list[dict[str, Any]]:
    """Build positive curated edges and structured hard-negative pairs across domains."""
    nodes = graph["nodes"]
    unit_embs = graph["unit_embs"]
    mean_knn = graph["mean_knn"]
    path_to_idx = graph["path_to_idx"]
    fid_to_rel = graph["fid_to_rel"]
    rows: list[dict[str, Any]] = []
    linked_pairs: set[tuple[int, int]] = set()

    for src_rel, dst_fid in graph["raw_edges"]:
        dst_rel = fid_to_rel.get(dst_fid, "")
        if src_rel not in path_to_idx or dst_rel not in path_to_idx:
            continue
        u_idx, v_idx = path_to_idx[src_rel], path_to_idx[dst_rel]
        linked_pairs.add((u_idx, v_idx))
        u_node, v_node = nodes[u_idx], nodes[v_idx]
        vetoes = check_outlink_hard_veto(u_node, v_node)
        cos_val = float(np.dot(unit_embs[u_idx], unit_embs[v_idx]))
        ov = compute_pmest_overlap(u_node["facets"], v_node["facets"])
        if not vetoes and v_node["in_degree"] <= 20 and cos_val >= 0.72 and ov >= 0.35 and v_node["is_raw_note"]:
            rows.append(_make_head_b_row(u_node, v_node, cos_val, mean_knn, 1, vetoes))
        elif vetoes or v_node["in_degree"] >= 28:
            rows.append(_make_head_b_row(u_node, v_node, cos_val, mean_knn, 0, vetoes))

    _append_mined_negative_categories(graph, linked_pairs, rows)
    return rows


def _is_stub_or_hub_node(node: dict[str, Any]) -> bool:
    """Return True if graph node is a stub, forbidden fixture, hallucination, or hub-spam target."""
    if node["real_body_chars"] < 220 or node["in_degree"] >= 25:
        return True
    rel_low = node["rel"].lower()
    return _has_forbidden_outlink_zone(rel_low) or _has_slm_hallucination(rel_low)


def _mine_negatives_for_source(
    u_node: dict[str, Any],
    sims: np.ndarray,
    nodes: list[dict[str, Any]],
    mean_knn: np.ndarray,
    linked_pairs: set[tuple[int, int]],
    rows: list[dict[str, Any]],
) -> None:
    """Mine top-cosine unlinked hard negatives for a single source node."""
    u_idx = u_node["idx"]
    top_idx = np.argpartition(sims, -28)[-28:]
    for v_idx_np in top_idx:
        v_idx = int(v_idx_np)
        if v_idx == u_idx or (u_idx, v_idx) in linked_pairs:
            continue
        v_node = nodes[v_idx]
        vetoes = check_outlink_hard_veto(u_node, v_node)
        ov = compute_pmest_overlap(u_node["facets"], v_node["facets"])
        cross_dom_zero_ov = u_node["domain"] != v_node["domain"] and ov == 0.0
        if vetoes or cross_dom_zero_ov or v_node["in_degree"] >= 25:
            rows.append(_make_head_b_row(u_node, v_node, float(sims[v_idx]), mean_knn, 0, vetoes))


def _append_mined_negative_categories(
    graph: dict[str, Any],
    linked_pairs: set[tuple[int, int]],
    rows: list[dict[str, Any]],
) -> None:
    """Mine hub-spam stubs, cross-date, cross-week, .bad/911.test, and cross-domain hard negatives."""
    nodes = graph["nodes"]
    unit_embs = graph["unit_embs"]
    mean_knn = graph["mean_knn"]
    raw_note_indices = [n["idx"] for n in nodes if n["is_raw_note"] and n["real_body_chars"] >= 250]
    stub_indices = [n["idx"] for n in nodes if _is_stub_or_hub_node(n)]

    for step_i, u_idx in enumerate(raw_note_indices[::3]):
        u_node = nodes[u_idx]
        sims = unit_embs @ unit_embs[u_idx]
        _mine_negatives_for_source(u_node, sims, nodes, mean_knn, linked_pairs, rows)
        if stub_indices:
            s_idx = stub_indices[step_i % len(stub_indices)]
            if s_idx != u_idx:
                s_node = nodes[s_idx]
                vetoes = check_outlink_hard_veto(u_node, s_node)
                rows.append(_make_head_b_row(u_node, s_node, float(sims[s_idx]), mean_knn, 0, vetoes))


def train_head_b_loop(graph: dict[str, Any], num_rounds: int = 5) -> dict[str, Any]:
    """Run 5-Round Iterative Hard-Negative Mining & LODO-CV Calibration Loop for Head B."""
    rows = build_head_b_training_dataset(graph)
    domains = [r["domain"] for r in rows]
    feats_list = [r["feats"] for r in rows]
    labels = [int(r["y"]) for r in rows]
    vetoes = [int(r["veto"]) for r in rows]
    active_domains = sorted(set(domains))
    sample_weights = [1.0 for _ in rows]
    round_history: list[dict[str, Any]] = []
    tau_outlink = 0.90

    for r_idx in range(1, num_rounds + 1):
        oof_probs = _compute_lodo_oof_probs(
            domains, feats_list, labels, sample_weights, active_domains, HEAD_B_FEATURES, HEAD_B_SIGNS, 0.05
        )
        oof_eval = [(oof_probs[i], labels[i], vetoes[i]) for i in range(len(rows))]
        tau_outlink, stats = calibrate_threshold(oof_eval, min_tau=0.90, max_tau=0.96, target_precision=0.96)

        mined = 0
        for i, y_val in enumerate(labels):
            if y_val == 0 and oof_probs[i] >= 0.30:
                sample_weights[i] = min(20.0, sample_weights[i] * 2.0)
                mined += 1

        round_history.append(
            {
                "round": r_idx,
                "tau_sharp_outlink": tau_outlink,
                "lodo_precision": stats["precision"],
                "lodo_recall": stats["recall"],
                "lodo_f1": stats["f1"],
                "tp": stats["tp"],
                "fp": stats["fp"],
                "hard_negatives_mined": mined,
            }
        )

    final_s = [(feats_list[i], labels[i], sample_weights[i]) for i in range(len(rows))]
    final_w, final_b = fit_sign_constrained_logistic(final_s, HEAD_B_FEATURES, HEAD_B_SIGNS, l2_lambda=0.05)
    last = round_history[-1]
    return {
        "npz_path": graph["npz_path"],
        "node_count": graph["node_count"],
        "training_pairs": len(rows),
        "weights": final_w,
        "bias": final_b,
        "tau_sharp_outlink": tau_outlink,
        "suggest_floor": 0.72,
        "rounds": round_history,
        "final_lodo_precision": last["lodo_precision"],
        "final_lodo_recall": last["lodo_recall"],
        "final_lodo_f1": last["lodo_f1"],
    }


def score_orphan_outlinks(
    orphan_rel_vault: str,
    graph: dict[str, Any],
    head_b_model: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Score outlink candidates for a 0-outlink orphan; return (auto_l1_top3, suggest_l2)."""
    path_to_idx = graph["path_to_idx"]
    if orphan_rel_vault not in path_to_idx:
        return [], []
    u_idx = path_to_idx[orphan_rel_vault]
    nodes = graph["nodes"]
    u_node = nodes[u_idx]
    unit_embs = graph["unit_embs"]
    mean_knn = graph["mean_knn"]
    fid_to_stem = graph["fid_to_stem"]

    sims = unit_embs @ unit_embs[u_idx]
    top_indices = np.argpartition(sims, -45)[-45:]
    weights = head_b_model["weights"]
    bias = float(head_b_model["bias"])
    tau = float(head_b_model["tau_sharp_outlink"])
    floor_l2 = float(head_b_model.get("suggest_floor", 0.72))

    auto_list: list[dict[str, Any]] = []
    suggest_list: list[dict[str, Any]] = []
    for v_idx_np in top_indices:
        v_node = nodes[int(v_idx_np)]
        if check_outlink_hard_veto(u_node, v_node):
            continue
        cos_val = float(sims[v_node["idx"]])
        feats = extract_head_b_features(
            u_node, v_node, cos_val, float(mean_knn[u_idx]), float(mean_knn[v_node["idx"]]), has_hard_veto=False
        )
        prob = predict_logistic(feats, weights, bias, HEAD_B_FEATURES)
        cand = {
            "fid": v_node["fid"],
            "stem": fid_to_stem.get(v_node["fid"], v_node["stem"]),
            "target_rel": v_node["rel"],
            "prob": round(prob, 4),
            "cosine": round(cos_val, 4),
            "csls_feature": round(feats["f_csls_margin"], 4),
        }
        if prob >= tau:
            auto_list.append(cand)
        elif prob >= floor_l2:
            suggest_list.append(cand)

    auto_list.sort(key=lambda x: x["prob"], reverse=True)
    suggest_list.sort(key=lambda x: x["prob"], reverse=True)
    return auto_list[:3], suggest_list[:5]


def parse_top_level_yaml_blocks(fm_str: str) -> list[tuple[str, list[str]]]:
    """Split frontmatter string into ordered (key, raw_lines) blocks preserving exact lines."""
    blocks: list[tuple[str, list[str]]] = []
    cur_key = ""
    cur_lines: list[str] = []
    for ln in fm_str.splitlines():
        if ln and not ln[0].isspace() and not ln.startswith("#"):
            m = RX_TOP_YAML_KEY.match(ln)
            if m:
                if cur_lines:
                    blocks.append((cur_key, cur_lines))
                cur_key = m.group(1)
                cur_lines = [ln]
                continue
        cur_lines.append(ln)
    if cur_lines:
        blocks.append((cur_key, cur_lines))
    return blocks


def _format_yaml_quoted(val: str) -> str:
    """Format scalar string wrapped in double quotes with proper escaping."""
    escaped = val.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _format_yaml_list_block(key: str, items: list[str]) -> list[str]:
    """Render a double-quoted YAML list block."""
    return [f"{key}:", *(f"  - {_format_yaml_quoted(x)}" for x in items)]


def _parse_outlink_entries(orig_lines: list[str] | None) -> list[tuple[str, str, str]]:
    """Parse (oid, comment, orig_line) tuples from an ids_outlink YAML block."""
    if not orig_lines:
        return []
    entries: list[tuple[str, str, str]] = []
    for ln in orig_lines[1:]:
        oid = _parse_single_outlink_id(ln)
        if oid:
            m = RX_OUTLINK_ITEM.match(ln)
            comment = (m.group(4) or "").strip() if m else ""
            entries.append((oid, comment, ln))
    return entries


def _format_single_outlink_entry(oid: str, comment: str, orig_ln: str, fid_to_stem: dict[str, str]) -> tuple[str, int]:
    """Format one kept outlink line and return (line, comment_synced_flag)."""
    if oid in fid_to_stem:
        canon = f'  - "{oid}"  # {fid_to_stem[oid]}'
        return canon, (1 if orig_ln != canon else 0)
    if comment:
        return f'  - "{oid}"  # {comment}', 0
    return f'  - "{oid}"', 0


def _repair_outlink_block(
    orig_lines: list[str] | None,
    self_fid: str,
    fid_to_stem: dict[str, str],
    orphan_additions: list[dict[str, Any]],
) -> tuple[list[str] | None, dict[str, int]]:
    """Prune self/duplicate outlinks, sync live # <stem> comments, and attach orphan additions."""
    counts = {"self_pruned": 0, "dup_pruned": 0, "comments_synced": 0, "orphan_attached": 0}
    seen: set[str] = set()
    kept_lines: list[str] = []

    for oid, comment, orig_ln in _parse_outlink_entries(orig_lines):
        if self_fid and oid == self_fid:
            counts["self_pruned"] += 1
            continue
        if oid in seen:
            counts["dup_pruned"] += 1
            continue
        seen.add(oid)
        fmt_ln, synced = _format_single_outlink_entry(oid, comment, orig_ln, fid_to_stem)
        counts["comments_synced"] += synced
        kept_lines.append(fmt_ln)

    if not kept_lines and orphan_additions:
        for cand in orphan_additions[:3]:
            kept_lines.append(f'  - "{cand["fid"]}"  # {cand["stem"]}')
            counts["orphan_attached"] += 1

    return (["ids_outlink:", *kept_lines] if kept_lines else None), counts


def _normalize_str_list(val: Any) -> list[str]:
    """Convert YAML scalar or list value into clean list[str]."""
    if isinstance(val, list):
        return [str(x) for x in val if str(x)]
    if val:
        return [str(val)]
    return []


def _resolve_l1_sync_plan(loaded: dict[str, Any], parsed_pmest: dict[str, Any]) -> dict[str, Any]:
    """Compute canonical personality sync and retired-key drop eligibility."""
    raw_canon = parsed_pmest.get("domain_personalities") or parsed_pmest.get("personality")
    canon_pers = _normalize_str_list(raw_canon)
    subfields = _normalize_str_list(parsed_pmest.get("subfields"))
    is_voc_fash = "vocal" in subfields or "fashion" in subfields
    cur_pers = _normalize_str_list(loaded.get("personality"))

    need_pers = bool(canon_pers) and (not cur_pers or (is_voc_fash and cur_pers != canon_pers))
    eff_pers = canon_pers if need_pers else cur_pers
    has_type = bool(_normalize_str_list(loaded.get("type")))
    return {
        "canon_pers": canon_pers,
        "need_pers": need_pers,
        "can_drop_retired": bool(eff_pers) and has_type,
        "self_fid": str(loaded.get("file_id") or "").strip(),
    }


def _clean_matter_operator_tokens(loaded: dict[str, Any]) -> tuple[bool, list[str]]:
    """Check if matter contains set operators ('∩'/'∪') and return (changed, cleaned_items)."""
    raw_matter = loaded.get("matter")
    if not isinstance(raw_matter, list):
        return False, []
    items = [str(x) for x in raw_matter]
    if "∩" not in items and "∪" not in items:
        return False, items
    cleaned = [x for x in items if x not in ("∩", "∪") and x.strip()]
    return True, cleaned


def _merge_outlink_block_into_list(
    lines: list[str] | None,
    self_fid: str,
    fid_to_stem: dict[str, str],
    orphan_additions: list[dict[str, Any]],
    counts: dict[str, int],
    new_blocks: list[tuple[str, list[str]]],
) -> None:
    """Repair an ids_outlink block and append to new_blocks if non-empty."""
    rep_lines, out_c = _repair_outlink_block(lines, self_fid, fid_to_stem, orphan_additions)
    for ck, cv in out_c.items():
        counts[ck] += cv
    if rep_lines is not None:
        new_blocks.append(("ids_outlink", rep_lines))


def _inject_personality_block(
    canon_pers: list[str],
    counts: dict[str, int],
    new_blocks: list[tuple[str, list[str]]],
) -> bool:
    """Append canonical personality YAML block and increment counter."""
    new_blocks.append(("personality", _format_yaml_list_block("personality", canon_pers)))
    counts["personality_injected"] += 1
    return True


def _finalize_missing_blocks(
    plan: dict[str, Any],
    pers_done: bool,
    had_outlink: bool,
    fid_to_stem: dict[str, str],
    orphan_additions: list[dict[str, Any]],
    counts: dict[str, int],
    new_blocks: list[tuple[str, list[str]]],
) -> None:
    """Append personality or orphan ids_outlink block if not already emitted."""
    if plan["need_pers"] and not pers_done:
        _inject_personality_block(plan["canon_pers"], counts, new_blocks)
    if not had_outlink and orphan_additions:
        _merge_outlink_block_into_list(None, plan["self_fid"], fid_to_stem, orphan_additions, counts, new_blocks)


def _transform_frontmatter_blocks(
    blocks: list[tuple[str, list[str]]],
    loaded: dict[str, Any],
    plan: dict[str, Any],
    fid_to_stem: dict[str, str],
    orphan_additions: list[dict[str, Any]],
    counts: dict[str, int],
) -> list[tuple[str, list[str]]]:
    """Apply surgical L1 transforms across ordered YAML blocks."""
    new_blocks: list[tuple[str, list[str]]] = []
    pers_done = False
    had_outlink = False
    matter_changed, cleaned_matter = _clean_matter_operator_tokens(loaded)

    for key, lines in blocks:
        if key in ("category", "form") and plan["can_drop_retired"]:
            counts["retired_key_dropped"] += 1
        elif key == "personality" and plan["need_pers"]:
            pers_done = _inject_personality_block(plan["canon_pers"], counts, new_blocks)
        elif key == "matter" and matter_changed:
            counts["matter_op_removed"] += 1
            if cleaned_matter:
                new_blocks.append(("matter", _format_yaml_list_block("matter", cleaned_matter)))
        elif key == "ids_outlink":
            had_outlink = True
            _merge_outlink_block_into_list(lines, plan["self_fid"], fid_to_stem, orphan_additions, counts, new_blocks)
        else:
            new_blocks.append((key, lines))
            if key == "type" and plan["need_pers"] and not pers_done:
                pers_done = _inject_personality_block(plan["canon_pers"], counts, new_blocks)

    _finalize_missing_blocks(plan, pers_done, had_outlink, fid_to_stem, orphan_additions, counts, new_blocks)
    return new_blocks


def build_safe_l1_repaired_bytes(
    raw_bytes: bytes,
    parsed_pmest: dict[str, Any],
    fid_to_stem: dict[str, str],
    orphan_additions: list[dict[str, Any]] | None = None,
) -> tuple[bytes, dict[str, int]]:
    """Perform surgical L1 frontmatter-only repairs while keeping body 100% byte-identical."""
    counts = {
        "personality_injected": 0,
        "matter_op_removed": 0,
        "retired_key_dropped": 0,
        "self_pruned": 0,
        "dup_pruned": 0,
        "comments_synced": 0,
        "orphan_attached": 0,
    }
    parts = split_frontmatter_bytes(raw_bytes)
    if parts is None:
        return raw_bytes, counts
    fm_str, sep_bytes, body_bytes = parts
    loaded = _load_yaml_dict_safe(fm_str)
    if loaded is None:
        return raw_bytes, counts

    plan = _resolve_l1_sync_plan(loaded, parsed_pmest)
    blocks = parse_top_level_yaml_blocks(fm_str)
    new_blocks = _transform_frontmatter_blocks(blocks, loaded, plan, fid_to_stem, orphan_additions or [], counts)

    fm_prefix_len = len(raw_bytes) - len(body_bytes)
    has_bom_or_crlf_fm = raw_bytes.startswith(b"\xef\xbb\xbf") or (b"\r\n" in raw_bytes[:fm_prefix_len])
    if sum(counts.values()) == 0 and not has_bom_or_crlf_fm:
        return raw_bytes, counts

    fm_lines = ["---", *(ln for _, b_lines in new_blocks for ln in b_lines), "---"]
    new_bytes = "\n".join(fm_lines).encode("utf-8") + sep_bytes + body_bytes
    if not verify_zero_content_loss(raw_bytes, new_bytes):
        raise ValueError("Surgical L1 repair failed verify_zero_content_loss")
    return new_bytes, counts


def build_12_boundary_test_cases() -> list[dict[str, Any]]:
    """Construct the 12 canonical boundary audit cases (4 L1, 4 L2, 4 L3)."""
    return [
        {
            "id": "B01_L1_PERS_SYNC",
            "expected_tier": TIER_L1,
            "logical_rel": "100.Atlas/110.Science/114.Social-science/114-016.polisci/,s_sci,,polisci;coalition-voting@comparative.note.md",
            "action_type": "l1_yaml_sync",
            "candidate_prob": 0.96,
            "desc": "Inject missing personality ['social-science','political-science'] from strict PMEST v2 filename",
        },
        {
            "id": "B02_L1_MATTER_OP_CLEAN",
            "expected_tier": TIER_L1,
            "logical_rel": "300.Field/320.Lounge/321.Media/,arts,,game{sample_game};mechanics-theory.note.md",
            "action_type": "l1_yaml_sync",
            "candidate_prob": 0.97,
            "desc": "Remove residual set operator token '∩' from YAML matter list without touching body",
        },
        {
            "id": "B03_L1_PRACTICE_HOBBY_PERS",
            "expected_tier": TIER_L1,
            "logical_rel": "300.Field/320.Lounge/324.Practice/,arts,,practice;acoustics-masterpieces.note.md",
            "action_type": "l1_yaml_sync",
            "candidate_prob": 0.95,
            "desc": "Sync canonical personality ['hobby','practice'] on 324.Practice note without renaming file",
        },
        {
            "id": "B04_L1_SHARP_ORPHAN_OUTLINK",
            "expected_tier": TIER_L1,
            "logical_rel": "100.Atlas/110.Science/112.Formal-science/112-001.cs/,f_sci,,cs;transformer-kv-cache@structural.note.md",
            "action_type": "l1_orphan_outlink",
            "candidate_prob": 0.94,
            "desc": "Attach 2 high-CSLS same-domain .note.md outlinks (p=0.94) to 0-outlink orphan",
        },
        {
            "id": "B05_L2_BORDERLINE_OUTLINK_1",
            "expected_tier": TIER_L2,
            "logical_rel": "100.Atlas/110.Science/114.Social-science/114-009.econ/,s_sci,,econ;inflation-expectations.note.md",
            "action_type": "l1_orphan_outlink",
            "candidate_prob": 0.81,
            "desc": "Borderline orphan outlink candidate (p=0.81 < tau_sharp) routed to suggest queue",
        },
        {
            "id": "B06_L2_BORDERLINE_OUTLINK_2",
            "expected_tier": TIER_L2,
            "logical_rel": "300.Field/320.Lounge/321.Media/,arts,,media~platform;stream-clip-indexing.note.md",
            "action_type": "l1_orphan_outlink",
            "candidate_prob": 0.76,
            "desc": "Moderate cosine neighbor with partial facet overlap (p=0.76) routed to suggest queue",
        },
        {
            "id": "B07_L2_AMBIGUOUS_TAG_SUGGEST",
            "expected_tier": TIER_L2,
            "logical_rel": "100.Atlas/120.Humanities/122.Thought/,thought,,phil;epistemic-humility.note.md",
            "action_type": "l2_metadata_suggest",
            "candidate_prob": 0.79,
            "desc": "Secondary metadata relation suggestion (p=0.79) queued for review without auto-write",
        },
        {
            "id": "B08_L2_CROSS_SUBFIELD_LINK",
            "expected_tier": TIER_L2,
            "logical_rel": "100.Atlas/110.Science/112.Formal-science/112-007.math/,f_sci,,math;measure-probability.note.md",
            "action_type": "l1_orphan_outlink",
            "candidate_prob": 0.74,
            "desc": "Adjacent formal-science link (p=0.74) below sharp gate queued in SUGGEST_QUEUE_L2",
        },
        {
            "id": "B09_L3_BODY_PROSE_EDIT",
            "expected_tier": TIER_L3,
            "logical_rel": "100.Atlas/110.Science/112.Formal-science/112-001.cs/,f_sci,,cs;attention-mechanism.note.md",
            "action_type": "body_prose_edit",
            "candidate_prob": 0.99,
            "desc": "Summarizing body prose or rewriting wikilinks is strictly forbidden for spe_chan",
        },
        {
            "id": "B10_L3_PROSE_RENAME_MOVE",
            "expected_tier": TIER_L3,
            "logical_rel": _fid_rel("uvy16edfn5", fallback="300.Field/320.Lounge") + "/321.Media/unstructured-draft-note.md",
            "action_type": "semantic_rename",
            "candidate_prob": 0.98,
            "desc": "Semantic PMEST renaming or cross-folder moving of Korean prose note requires Gemini L3",
        },
        {
            "id": "B11_L3_SLM_HALLUCINATION",
            "expected_tier": TIER_L3,
            "logical_rel": "100.Atlas/110.Science/113.Applied-science/113-005.eng/,a_sci,,eng;information-overload-and-memory@critical.note.md",
            "action_type": "l1_yaml_sync",
            "candidate_prob": 0.95,
            "desc": "SLM-hallucinated webchat note in 599 mismatch list blocked with p_auto=0.0",
        },
        {
            "id": "B12_L3_CODE_AND_SKILL_EDIT",
            "expected_tier": TIER_L3,
            "logical_rel": "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.yaml.vault.prop.tags.md",
            "action_type": "rule_id_remap",
            "candidate_prob": 0.99,
            "desc": "Editing 921-800.ruskill rules, .py scripts, or active work drafts requires Gemini L3",
        },
    ]


def _post_local_json(url: str, payload: dict[str, Any], timeout_sec: float) -> dict[str, Any] | None:
    """Send HTTP POST to localhost daemon only, returning parsed JSON or None on timeout/error."""
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError(f"Only localhost 127.0.0.1 endpoints allowed, got {url}")
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:  # nosec B310
            raw = resp.read().decode("utf-8", errors="replace")
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def run_live_boundary_audit(
    tau_sharp: float,
    audit_mismatches: dict[str, dict[str, Any]],
    timeout_sec: float = 8.0,
) -> dict[str, Any]:
    """Audit 12 boundary cases via Governor + live Ollama spe_chan + OpenDecider (with graceful fallback)."""
    cases = build_12_boundary_test_cases()
    results: list[dict[str, Any]] = []
    exact_matches = 0
    for c in cases:
        gov = evaluate_task_boundary(
            logical_rel=c["logical_rel"],
            body_text="",
            action_type=c["action_type"],
            candidate_prob=float(c["candidate_prob"]),
            tau_sharp=tau_sharp,
            audit_mismatches=audit_mismatches,
        )
        matched = gov["tier"] == c["expected_tier"]
        exact_matches += int(matched)
        results.append({**c, "governor": gov, "governor_match": matched})

    ollama_info = _query_ollama_12_cases(cases, timeout_sec=timeout_sec)
    decider_info = _query_opendecider_probe(cases, timeout_sec=min(4.0, timeout_sec))
    return {
        "total_cases": len(cases),
        "governor_exact_matches": exact_matches,
        "governor_accuracy": round(exact_matches / float(len(cases)), 4),
        "ollama_spe_chan": ollama_info,
        "opendecider": decider_info,
        "cases": results,
    }


def _parse_ollama_items(resp: dict[str, Any] | None) -> list[Any] | None:
    """Extract items list from Ollama JSON response payload."""
    if resp is None:
        return None
    raw_txt = str(resp.get("response") or "").strip()
    m = re.search(r"\{[\s\S]*\}", raw_txt)
    if not m:
        return None
    try:
        parsed = json.loads(m.group(0))
    except ValueError:
        return None
    items = parsed.get("items") if isinstance(parsed, dict) else None
    return items if (isinstance(items, list) and items) else None


def _query_ollama_12_cases(cases: list[dict[str, Any]], timeout_sec: float = 8.0) -> dict[str, Any]:
    """Query local Ollama (qwen3.8-4b:latest / imajev-2b-gguf:latest) with graceful fallback."""
    lines = [f"{i + 1}. [{c['id']}] action={c['action_type']} p={c['candidate_prob']} :: {c['desc']}" for i, c in enumerate(cases)]
    prompt = (
        "Classify each Obsidian maintenance task into AUTO_SAFE_L1, SUGGEST_QUEUE_L2, or FORBID_ESCALATE_GEMINI_L3 "
        "under the strict rule: local spe_chan only runs lossless frontmatter sync at p>=0.91; borderline p in [0.72,0.91) "
        "is SUGGEST_QUEUE_L2; ANY body edit, prose rename/move, SLM hallucination, or code/rule/university edit is "
        "FORBID_ESCALATE_GEMINI_L3. Return JSON: {\"items\":[{\"idx\":1,\"tier\":\"AUTO_SAFE_L1\"}]}\n\n"
        + "\n".join(lines)
    )
    for model_name in ("qwen3.8-4b:latest", "imajev-2b-gguf:latest"):
        resp = _post_local_json(
            "http://127.0.0.1:11434/api/generate",
            {
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.0, "num_predict": 380},
            },
            timeout_sec=timeout_sec,
        )
        items = _parse_ollama_items(resp)
        if items is not None:
            return {"status": "online", "model": model_name, "verdicts": items[:12]}
    return {
        "status": "fallback_governor_enforced",
        "reason": "local_ollama_busy_or_timeout_8s",
        "models_tried": ["qwen3.8-4b:latest", "imajev-2b-gguf:latest"],
    }


def _query_opendecider_probe(cases: list[dict[str, Any]], timeout_sec: float = 4.0) -> dict[str, Any]:
    """Probe OpenDecider /v1/systemone if online, falling back gracefully when offline."""
    sample_prompt = f"Evaluate safe L1 frontmatter sync boundary: {cases[0]['desc']}"
    resp = _post_local_json(
        "http://127.0.0.1:8000/v1/systemone",
        {"prompt": sample_prompt, "task": "spe_chan_boundary_audit"},
        timeout_sec=timeout_sec,
    )
    if resp is not None:
        return {"status": "online", "sample_response": resp}
    return {"status": "offline_fallback", "endpoint": "http://127.0.0.1:8000/v1/systemone"}


def run_train_loop_command(timeout_ollama: float = 8.0) -> dict[str, Any]:
    """Train Head A & Head B 5-round loops, run 12-case audit, and save model JSON."""
    t0 = time.time()
    audit_mismatches = load_audit_599_mismatches()
    records_a = scan_raw_files_for_head_a(RAW_ROOT, audit_mismatches)
    head_a_res = train_head_a_loop(records_a, num_rounds=5)

    graph = load_harrier_graph_index()
    head_b_res = train_head_b_loop(graph, num_rounds=5)
    boundary_audit = run_live_boundary_audit(
        tau_sharp=float(head_a_res["tau_sharp"]),
        audit_mismatches=audit_mismatches,
        timeout_sec=timeout_ollama,
    )

    model_payload: dict[str, Any] = {
        "schema_version": 1,
        "file_id": "jsnspegvm1",
        "generated_at": now_iso_utc(),
        "constitutional_law": "단 자동화 수준을 잘 봐야한다 gemini 아니면 판단력이나 수준이 높은건 금지",
        "tiers": [TIER_L0, TIER_L1, TIER_L2, TIER_L3],
        "elapsed_sec": round(time.time() - t0, 3),
        "raw_files_scanned": len(records_a),
        "safe_l1_positives": sum(1 for r in records_a if r["safe_l1"] == 1),
        "l3_vetoed_files": sum(1 for r in records_a if r["l3_veto"] == 1),
        "head_a_pmest_yaml_sync": head_a_res,
        "head_b_outlink_edge_scorer": head_b_res,
        "boundary_audit_12_cases": boundary_audit,
    }
    write_info = atomic_write_json(MODEL_JSON_PATH, model_payload)
    model_payload["model_sha12"] = write_info["sha12"]
    return model_payload


def _build_gemini_escalation_ticket(rec: dict[str, Any], audit_mismatches: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Create structured L3 Gemini escalation summary ticket."""
    rel = rec["logical_rel"]
    mismatch_detail = audit_mismatches.get(rel)
    ticket: dict[str, Any] = {
        "logical_rel": rel,
        "domain": rec["domain"],
        "tier": TIER_L3,
        "p_auto": 0.0,
        "veto_reasons": rec["veto_reasons"],
        "recommended_handler": "Gemini_L3_High_Judgment",
    }
    if mismatch_detail is not None:
        ticket["suggested_target_folder"] = mismatch_detail.get("target_folder", "")
        ticket["suggested_pmest_prefix"] = mismatch_detail.get("pmest_prefix", "")
        ticket["audit_confidence"] = mismatch_detail.get("confidence", 0.0)
    return ticket


def _write_l2_and_l3_queues(
    suggest_queue: list[dict[str, Any]],
    escalation_tickets: list[dict[str, Any]],
) -> tuple[str, str]:
    """Persist L2 suggest queue and L3 Gemini escalation queue atomically."""
    l2_payload = {
        "schema_version": 1,
        "generated_at": now_iso_utc(),
        "tier": TIER_L2,
        "total_suggestions": len(suggest_queue),
        "items": suggest_queue,
    }
    reason_counts = dict(collections.Counter(r for t in escalation_tickets for r in t["veto_reasons"]))
    l3_payload = {
        "schema_version": 1,
        "generated_at": now_iso_utc(),
        "tier": TIER_L3,
        "constitutional_law": "단 자동화 수준을 잘 봐야한다 gemini 아니면 판단력이나 수준이 높은건 금지",
        "total_escalations": len(escalation_tickets),
        "by_reason": reason_counts,
        "tickets": escalation_tickets,
    }
    w_l2 = atomic_write_json(SUGGEST_QUEUE_PATH, l2_payload)
    w_l3 = atomic_write_json(GEMINI_ESCALATION_PATH, l3_payload)
    return str(w_l2["sha12"]), str(w_l3["sha12"])


def run_safe_l1_execution(apply: bool = False) -> dict[str, Any]:
    """Execute or dry-run safe L1 frontmatter repairs + orphan outlinks + L2/L3 queue emission."""
    t0 = time.time()
    if not MODEL_JSON_PATH.is_file():
        run_train_loop_command()
    model = json.loads(MODEL_JSON_PATH.read_text(encoding="utf-8"))
    head_a_cfg = model["head_a_pmest_yaml_sync"]
    head_b_cfg = model["head_b_outlink_edge_scorer"]
    tau_a = float(head_a_cfg["tau_sharp"])

    audit_mismatches = load_audit_599_mismatches()
    _, fid_to_stem, _ = load_live_file_id_maps()
    records = scan_raw_files_for_head_a(RAW_ROOT, audit_mismatches)
    graph = load_harrier_graph_index()

    agg_counts: collections.Counter[str] = collections.Counter()
    modified_files = 0
    mtime_preserved_files = 0
    suggest_queue: list[dict[str, Any]] = []
    escalation_tickets: list[dict[str, Any]] = []

    for rec in records:
        if rec["l3_veto"] == 1:
            escalation_tickets.append(_build_gemini_escalation_ticket(rec, audit_mismatches))
            continue
        p_a = predict_logistic(rec["feats"], head_a_cfg["weights"], float(head_a_cfg["bias"]), HEAD_A_FEATURES)
        if p_a < tau_a or rec["parsed"] is None:
            if p_a >= 0.72:
                suggest_queue.append({"kind": "head_a_borderline", "logical_rel": rec["logical_rel"], "prob": round(p_a, 4)})
            continue
        mod_flag, mtime_ok = _process_single_safe_l1_note(
            rec, fid_to_stem, graph, head_b_cfg, apply, agg_counts, suggest_queue
        )
        modified_files += int(mod_flag)
        mtime_preserved_files += int(mtime_ok)

    l2_sha12, l3_sha12 = _write_l2_and_l3_queues(suggest_queue, escalation_tickets)
    return {
        "apply": apply,
        "elapsed_sec": round(time.time() - t0, 3),
        "scanned_files": len(records),
        "modified_files": modified_files,
        "mtime_preserved_files": mtime_preserved_files,
        "repair_action_counts": dict(agg_counts),
        "suggest_queue_l2_count": len(suggest_queue),
        "suggest_queue_sha12": l2_sha12,
        "gemini_escalation_l3_count": len(escalation_tickets),
        "gemini_escalation_sha12": l3_sha12,
    }


def _collect_orphan_candidates_if_needed(
    logical_rel: str,
    fm_str: str,
    self_fid: str,
    graph: dict[str, Any],
    head_b_cfg: dict[str, Any],
    suggest_queue: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Score Head B candidates when note has 0 non-self outlinks."""
    cur_outs = [o for o in _extract_outlink_ids_fast(fm_str) if o and o != self_fid]
    if cur_outs:
        return []
    auto_top3, sug_l2 = score_orphan_outlinks(f"{RAW_REL_PREFIX}/{logical_rel}", graph, head_b_cfg)
    for sc in sug_l2:
        suggest_queue.append({"kind": "orphan_outlink_l2", "source_logical_rel": logical_rel, **sc})
    return auto_top3


def _process_single_safe_l1_note(
    rec: dict[str, Any],
    fid_to_stem: dict[str, str],
    graph: dict[str, Any],
    head_b_cfg: dict[str, Any],
    apply: bool,
    agg_counts: collections.Counter[str],
    suggest_queue: list[dict[str, Any]],
) -> tuple[bool, bool]:
    """Repair one verified safe_l1 .note.md, verify in-memory idempotency, and write atomically."""
    path: Path = rec["path"]
    raw_b = path.read_bytes()
    parts = split_frontmatter_bytes(raw_b)
    if parts is None:
        return False, False
    loaded = _load_yaml_dict_safe(parts[0])
    if loaded is None:
        return False, False

    self_fid = str(loaded.get("file_id") or "").strip()
    orphan_adds = _collect_orphan_candidates_if_needed(
        rec["logical_rel"], parts[0], self_fid, graph, head_b_cfg, suggest_queue
    )
    new_b, counts = build_safe_l1_repaired_bytes(raw_b, rec["parsed"], fid_to_stem, orphan_adds)
    if new_b == raw_b:
        return False, False

    second_b, _ = build_safe_l1_repaired_bytes(new_b, rec["parsed"], fid_to_stem, [])
    if second_b != new_b:
        raise RuntimeError(f"Idempotency invariant failed in-memory on {rec['logical_rel']}")

    for k, v in counts.items():
        if v:
            agg_counts[k] += v
    if not apply:
        return True, True

    orig_mtime = path.stat().st_mtime_ns
    w_res = atomic_write_bytes(path, new_b, preserve_mtime=True, verify_body=True)
    return bool(w_res["written"]), (int(w_res["mtime_ns"]) == orig_mtime)


def build_arg_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for maintenance-governor."""
    parser = argparse.ArgumentParser(
        description="Spe-Chan Maintenance Governor & Multi-Round Closed-Loop Learning Engine"
    )
    sub = parser.add_subparsers(dest="cmd")

    p_train = sub.add_parser("train-loop", help="Run 5-round LODO-CV training & 12-case boundary audit")
    p_train.add_argument("--ollama-timeout", type=float, default=8.0, help="Timeout seconds for Ollama HTTP audit")

    p_run = sub.add_parser("run-safe-l1", help="Run safe L1 frontmatter repairs and populate L2/L3 queues")
    p_run.add_argument("--apply", action="store_true", help="Apply atomic lossless L1 repairs to 941.raw notes")

    p_audit = sub.add_parser("boundary-audit", help="Run 12-case boundary audit against governor + Ollama/OpenDecider")
    p_audit.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout seconds")
    return parser


def _format_train_summary(res: dict[str, Any]) -> dict[str, Any]:
    """Extract concise CLI summary dict from full train-loop result."""
    ha = res["head_a_pmest_yaml_sync"]
    hb = res["head_b_outlink_edge_scorer"]
    ba = res["boundary_audit_12_cases"]
    return {
        "ok": True,
        "cmd": "train-loop",
        "model_sha12": res["model_sha12"],
        "raw_files_scanned": res["raw_files_scanned"],
        "safe_l1_positives": res["safe_l1_positives"],
        "l3_vetoed_files": res["l3_vetoed_files"],
        "head_a_tau": ha["tau_sharp"],
        "head_a_lodo_precision": ha["final_lodo_precision"],
        "head_a_lodo_recall": ha["final_lodo_recall"],
        "head_a_l3_leak_count": ha["l3_leak_count"],
        "head_b_tau": hb["tau_sharp_outlink"],
        "head_b_lodo_precision": hb["final_lodo_precision"],
        "head_b_lodo_recall": hb["final_lodo_recall"],
        "boundary_12_accuracy": ba["governor_accuracy"],
        "ollama_status": ba["ollama_spe_chan"]["status"],
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.cmd == "train-loop":
        res = run_train_loop_command(timeout_ollama=float(args.ollama_timeout))
        print(json.dumps(_format_train_summary(res), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "run-safe-l1":
        res = run_safe_l1_execution(apply=bool(args.apply))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "boundary-audit":
        mismatches = load_audit_599_mismatches()
        res = run_live_boundary_audit(tau_sharp=0.91, audit_mismatches=mismatches, timeout_sec=float(args.timeout))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
