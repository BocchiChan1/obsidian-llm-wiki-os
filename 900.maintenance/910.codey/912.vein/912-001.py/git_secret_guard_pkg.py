#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared zero-dependency Git Secret & Credential Guard engine (universal public edition, v3.2.0).

Used across:
  - `,.py.git.pre-push-guard.py` (pre-commit / pre-push / scan / audit-tracked)
  - `,.py.agy.hook.blunder-guard.py` (Rail 13 plaintext secret-write & inline-shell guard)

Strictly fail-closed; never echoes raw secrets (all findings are masked).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
ALERTS_FILENAME = ",.json.git-secret-guard-alerts.json"
MAX_ALERTS_STORED = 200
DEFAULT_MAX_SCAN_BYTES = 2 * 1024 * 1024

# Prefix strings split cleanly so external secret scanners / Layer-2 audits never self-trigger on this module.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], int], ...] = (
    ("ANTHROPIC_KEY", re.compile(r"\b" + "sk" + r"-ant-(?:api\d+-)?[A-Za-z0-9_-]{20,}\b"), 0),
    ("OPENROUTER_KEY", re.compile(r"\b" + "sk" + r"-or-v1-[A-Za-z0-9]{32,}\b"), 0),
    ("OPENAI_KEY", re.compile(r"\b" + "sk" + r"-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}\b"), 0),
    ("OPENAI_LEGACY_KEY", re.compile(r"\b" + "sk" + r"-[A-Za-z0-9]{44,}\b"), 0),
    ("XAI_KEY", re.compile(r"\b" + "xai" + r"-[A-Za-z0-9_-]{20,}\b"), 0),
    ("GOOGLE_API_KEY", re.compile(r"\b" + "AI" + r"zaSy[A-Za-z0-9_-]{28,}\b"), 0),
    ("GROQ_KEY", re.compile(r"\b" + "gsk" + r"_[A-Za-z0-9]{24,}\b"), 0),
    ("HUGGINGFACE_TOKEN", re.compile(r"\b" + "hf" + r"_[A-Za-z0-9]{28,}\b"), 0),
    ("GITHUB_PAT", re.compile(r"\b(?:" + "gh" + r"p|" + "gh" + r"o|" + "gh" + r"u|" + "gh" + r"s|" + "gh" + r"r)_[A-Za-z0-9]{30,}\b"), 0),
    ("GITHUB_FINE_GRAINED_PAT", re.compile(r"\b" + "github_" + r"pat_[A-Za-z0-9_]{30,}\b"), 0),
    ("DISCORD_TOKEN", re.compile(r"\b[MN][A-Za-z0-9_-]{23,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b"), 0),
    ("DISCORD_MFA_TOKEN", re.compile(r"\b" + "mfa" + r"\.[A-Za-z0-9_-]{80,}\b"), 0),
    ("SLACK_TOKEN", re.compile(r"\b" + "xox" + r"[baprs]-[0-9A-Za-z-]{16,}\b"), 0),
    ("AWS_ACCESS_KEY_ID", re.compile(r"\b(?:" + "AK" + r"IA|" + "AS" + r"IA|" + "AB" + r"IA|" + "AC" + r"CA)[0-9A-Z]{16}\b"), 0),
    ("STRIPE_LIVE_KEY", re.compile(r"\b(?:" + "sk" + r"|" + "rk" + r")_live_[A-Za-z0-9]{20,}\b"), 0),
    ("TELEGRAM_BOT_TOKEN", re.compile(r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b"), 0),
    ("PERPLEXITY_KEY", re.compile(r"\b" + "pplx" + r"-[A-Za-z0-9]{32,}\b"), 0),
    ("REPLICATE_TOKEN", re.compile(r"\b" + "r8" + r"_[A-Za-z0-9]{32,}\b"), 0),
    ("SENDGRID_KEY", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{24,}\b"), 0),
    ("NPM_TOKEN", re.compile(r"\b" + "npm" + r"_[A-Za-z0-9]{30,}\b"), 0),
    ("PYPI_TOKEN", re.compile(r"\b" + "pypi-" + r"AgEIcHlwaS5vcmc[A-Za-z0-9_-]{30,}\b"), 0),
    ("PRIVATE_KEY_PEM", re.compile("-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE " + "KEY-----"), 0),
    (
        "DB_URL_WITH_PASSWORD",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|amqp)://"
            r"[^:\s/\"'`<>]+:([^@\s\"'`<>]{8,})@[^\s\"'`<>]+"
        ),
        1,
    ),
    (
        "GENERIC_ASSIGNED_SECRET",
        re.compile(
            r"(?i)\b(?:openai|anthropic|gemini|google|xai|grok|groq|discord|"
            r"telegram|slack|github|stripe|aws)[_-]?(?:api[_-]?key|secret[_-]?key|"
            r"bot[_-]?token|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*[\"']"
            r"([A-Za-z0-9_./+=-]{24,})[\"']"
        ),
        1,
    ),
)

_PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "example",
    "placeholder",
    "your_",
    "your-",
    "yourkey",
    "yourtoken",
    "dummy",
    "redacted",
    "changeme",
    "change_me",
    "replace_me",
    "insert_here",
    "xxxx",
    "00000000",
    "1234567890",
    "abcdef123456",
)

_SAFE_EXAMPLE_SUFFIXES: tuple[str, ...] = (
    ".example",
    ".sample",
    ".template",
    ".dist",
    ".schema",
)

_FORBIDDEN_BINARY_KEYSTORE_EXTS: tuple[str, ...] = (".p12", ".pfx", ".jks", ".keystore")
_FORBIDDEN_KEY_EXTS: tuple[str, ...] = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")

_FORBIDDEN_EXACT_NAMES: frozenset[str] = frozenset({
    ".env",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "grok.local.json",
    "auth.local.json",
    "vault-profile.local.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "secrets.toml",
    "credentials.json",
})

_CHATBOT_LOG_DIR_RE = re.compile(r"(?:^|/)(?:939|919)\.logs/chatbot(?:/|$)", re.IGNORECASE)
_DIFF_FILE_B_RE = re.compile(r"^\+\+\+\s+b/(.+)$")
_DIFF_HUNK_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@")


@dataclass(frozen=True)
class SecretFinding:
    detector: str
    file: str
    line: int
    masked_preview: str
    kind: str = "content"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def mask_secret(value: str, detector: str = "") -> str:
    """Return a non-reversible masked preview safe for terminal output and logs."""
    clean = value.strip()
    if detector == "PRIVATE_KEY_PEM" or clean.startswith("-----BEGIN "):
        return "-----BEGIN [PRIVATE " + "KEY REDACTED]-----"
    if len(clean) <= 10:
        return f"****(len={len(clean)})"
    return f"{clean[:6]}...****(len={len(clean)})"


def _is_placeholder_value(val: str, detector: str) -> bool:
    if detector == "PRIVATE_KEY_PEM":
        return False
    low = val.lower()
    if any(marker in low for marker in _PLACEHOLDER_MARKERS):
        return True
    if "${" in val or "{{" in val or "<" in val:
        return True
    body = val
    for sep in ("-", "_", ":", "."):
        if sep in body:
            tail = body.rsplit(sep, 1)[-1]
            if len(tail) >= 12:
                body = tail
                break
    return len(set(body)) <= 4


def _norm_rel(rel_path: str) -> str:
    p = rel_path.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def _is_explicit_example_file(base: str) -> bool:
    """Only exempt files whose trailing suffix is explicitly .example/.sample/.template/.dist/.schema."""
    if base.endswith(_FORBIDDEN_BINARY_KEYSTORE_EXTS):
        return False
    if base.endswith(_SAFE_EXAMPLE_SUFFIXES):
        return True
    for sfx in _SAFE_EXAMPLE_SUFFIXES:
        if base.endswith(sfx + ".json") or base.endswith(sfx + ".yaml") or base.endswith(sfx + ".yml") or base.endswith(sfx + ".toml"):
            return True
    return False


def check_forbidden_secret_path(rel_path: str) -> str | None:
    """Return a short reason tag if `rel_path` is a forbidden secret/credential/local-only path."""
    norm = _norm_rel(rel_path)
    if not norm:
        return None
    low = norm.lower()
    base = low.rsplit("/", 1)[-1]

    if _CHATBOT_LOG_DIR_RE.search(low):
        return "chatbot_raw_log"
    if base.endswith("variable.api.md"):
        return "vault_api_secret_file"
    if base.endswith(_FORBIDDEN_BINARY_KEYSTORE_EXTS):
        return "private_key_or_keystore"
    if _is_explicit_example_file(base):
        return None
    if base == ".env" or (base.startswith(".env.") and not base.endswith(".md")):
        return "dotenv_file"
    if base in _FORBIDDEN_EXACT_NAMES:
        return "credential_or_local_config_file"
    if base.endswith(_FORBIDDEN_KEY_EXTS):
        if base in {"cacert.pem", "ca-bundle.pem", "roots.pem"}:
            return None
        return "private_key_or_keystore"
    if base.endswith(".json") and (
        base.startswith("client_secret")
        or base.startswith("service-account")
        or "service_account" in base
    ):
        return "credential_or_local_config_file"
    return None


def scan_line(line: str, rel_path: str, line_no: int) -> list[SecretFinding]:
    """Scan a single line of text for high-confidence secrets."""
    if not line or len(line) < 12:
        return []
    findings: list[SecretFinding] = []
    seen_spans: list[tuple[int, int]] = []
    for detector, pattern, grp in SECRET_PATTERNS:
        for match in pattern.finditer(line):
            span = match.span(grp)
            if any(not (span[1] <= s0 or span[0] >= s1) for s0, s1 in seen_spans):
                continue
            raw_val = match.group(grp)
            if _is_placeholder_value(raw_val, detector):
                continue
            seen_spans.append(span)
            findings.append(
                SecretFinding(
                    detector=detector,
                    file=_norm_rel(rel_path),
                    line=line_no,
                    masked_preview=mask_secret(raw_val, detector),
                    kind="content",
                )
            )
    return findings


def scan_text(text: str, rel_path: str = "<memory>", max_findings: int = 50) -> list[SecretFinding]:
    """Scan multi-line text for secrets."""
    if not text:
        return []
    out: list[SecretFinding] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        hits = scan_line(line, rel_path, idx)
        if hits:
            out.extend(hits)
            if len(out) >= max_findings:
                return out[:max_findings]
    return out


def scan_file(
    full_path: Path,
    rel_path: str,
    *,
    max_bytes: int = DEFAULT_MAX_SCAN_BYTES,
    max_findings: int = 20,
    check_path: bool = True,
) -> list[SecretFinding]:
    """Scan a file path and (if text <= max_bytes) its contents for secrets."""
    norm = _norm_rel(rel_path)
    out: list[SecretFinding] = []
    if check_path:
        path_reason = check_forbidden_secret_path(norm)
        if path_reason:
            out.append(
                SecretFinding(
                    detector=f"FORBIDDEN_PATH:{path_reason}",
                    file=norm,
                    line=0,
                    masked_preview=f"path blocked ({path_reason})",
                    kind="forbidden_path",
                )
            )
            return out
    try:
        if not full_path.is_file():
            return out
        size = full_path.stat().st_size
        if size <= 0 or size > max_bytes:
            return out
        raw = full_path.read_bytes()
    except OSError:
        return out
    if not raw.startswith((b"\xff\xfe", b"\xfe\xff")) and b"\x00" in raw[:8192]:
        return out
    text = raw.decode("utf-16", errors="replace") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8", errors="replace")
    out.extend(scan_text(text, norm, max_findings=max_findings))
    return out


def _run_git_bytes(repo_root: Path, args: list[str], timeout: int = 60) -> tuple[int, bytes, str]:
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args],
            cwd=str(repo_root),
            capture_output=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        return proc.returncode, proc.stdout or b"", (proc.stderr or b"").decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return 124, b"", f"git {' '.join(args)} timed out after {timeout}s"
    except OSError as exc:
        return 127, b"", f"git execution failed: {exc}"


def _scan_unified_diff_text(diff_text: str, max_findings: int = 100) -> list[SecretFinding]:
    """Scan ONLY newly added ('+') lines in a unified diff (`-U0 --no-color`)."""
    findings: list[SecretFinding] = []
    cur_file = "<unknown>"
    cur_line = 0
    for raw_line in diff_text.splitlines():
        if raw_line.startswith("+++ "):
            m_file = _DIFF_FILE_B_RE.match(raw_line)
            if m_file:
                cur_file = m_file.group(1).strip().strip('"')
            continue
        if raw_line.startswith("@@ "):
            m_hunk = _DIFF_HUNK_RE.match(raw_line)
            if m_hunk:
                cur_line = int(m_hunk.group(1))
            continue
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            hits = scan_line(raw_line[1:], cur_file, cur_line)
            if hits:
                findings.extend(hits)
                if len(findings) >= max_findings:
                    return findings[:max_findings]
            cur_line += 1
        elif raw_line.startswith(" "):
            cur_line += 1
    return findings


def scan_staged_git_diff(repo_root: Path, timeout: int = 45) -> tuple[bool, list[SecretFinding], str]:
    """Scan staged files (forbidden paths + added diff lines + UTF-16 staged blobs). Fail-closed on git error."""
    rc_names, out_names, err_names = _run_git_bytes(
        repo_root,
        ["diff", "--cached", "--no-renames", "--name-only", "-z", "--diff-filter=ACMRT"],
        timeout=timeout,
    )
    if rc_names != 0:
        return False, [], f"Failed to inspect staged file names (rc={rc_names}): {err_names.strip()}"

    findings: list[SecretFinding] = []
    staged_rels: list[str] = []
    for raw_tok in out_names.split(b"\x00"):
        if not raw_tok:
            continue
        rel = raw_tok.decode("utf-8", errors="replace")
        staged_rels.append(rel)
        reason = check_forbidden_secret_path(rel)
        if reason:
            findings.append(
                SecretFinding(
                    detector=f"FORBIDDEN_PATH:{reason}",
                    file=_norm_rel(rel),
                    line=0,
                    masked_preview=f"staged path blocked ({reason})",
                    kind="forbidden_path",
                )
            )

    rc_diff, out_diff, err_diff = _run_git_bytes(
        repo_root,
        ["diff", "--cached", "--no-renames", "-U0", "--diff-filter=ACMRT", "--no-color", "--no-ext-diff"],
        timeout=timeout,
    )
    if rc_diff != 0:
        return False, findings, f"Failed to inspect staged diff (rc={rc_diff}): {err_diff.strip()}"

    diff_text = out_diff.decode("utf-8", errors="replace")
    findings.extend(_scan_unified_diff_text(diff_text))

    # Git treats UTF-16LE/BE files (e.g., PowerShell 5.1 Out-File / >) as binary in diff output.
    # Inspect staged blob bytes directly for any staged file flagged as binary in diff output.
    if "Binary files " in diff_text or "GIT binary patch" in diff_text:
        for rel in staged_rels:
            norm = _norm_rel(rel)
            rc_show, blob, _err_show = _run_git_bytes(repo_root, ["show", f":{norm}"], timeout=15)
            if rc_show != 0 or not blob or len(blob) > DEFAULT_MAX_SCAN_BYTES:
                continue
            if blob.startswith((b"\xff\xfe", b"\xfe\xff")):
                text = blob.decode("utf-16", errors="replace")
                findings.extend(scan_text(text, norm, max_findings=20))

    return (len(findings) == 0), findings, ""


def scan_git_range(repo_root: Path, rev_range: str, timeout: int = 90) -> tuple[bool, list[SecretFinding], str]:
    """Scan commit range for forbidden filenames and newly added secret lines."""
    rc_names, out_names, err_names = _run_git_bytes(
        repo_root,
        ["log", "--no-renames", "--name-only", "--pretty=format:", "--diff-filter=ACMRT", rev_range],
        timeout=timeout,
    )
    if rc_names != 0:
        if "does not have any commits yet" in err_names.lower():
            return True, [], ""
        return False, [], f"Failed to inspect git range files (rc={rc_names}): {err_names.strip()}"

    findings: list[SecretFinding] = []
    seen_paths: set[str] = set()
    for raw_line in out_names.decode("utf-8", errors="replace").splitlines():
        rel = raw_line.strip().strip('"')
        if not rel or rel in seen_paths:
            continue
        seen_paths.add(rel)
        reason = check_forbidden_secret_path(rel)
        if reason:
            findings.append(
                SecretFinding(
                    detector=f"FORBIDDEN_PATH:{reason}",
                    file=_norm_rel(rel),
                    line=0,
                    masked_preview=f"committed path blocked ({reason})",
                    kind="forbidden_path",
                )
            )

    rc_diff, out_diff, err_diff = _run_git_bytes(
        repo_root,
        ["log", "-p", "--no-renames", "-U0", "--diff-filter=ACMRT", "--no-color", "--no-ext-diff", rev_range],
        timeout=timeout,
    )
    if rc_diff != 0:
        return False, findings, f"Failed to inspect git range patch (rc={rc_diff}): {err_diff.strip()}"

    findings.extend(_scan_unified_diff_text(out_diff.decode("utf-8", errors="replace")))
    return (len(findings) == 0), findings, ""


def scan_tracked_repo(
    repo_root: Path,
    *,
    max_bytes: int = DEFAULT_MAX_SCAN_BYTES,
    max_findings: int = 200,
) -> tuple[bool, list[SecretFinding], str]:
    """Scan all currently Git-tracked files on disk (read-only audit)."""
    rc, out, err = _run_git_bytes(repo_root, ["ls-files", "-z"], timeout=60)
    if rc != 0:
        return False, [], f"git ls-files failed (rc={rc}): {err.strip()}"
    findings: list[SecretFinding] = []
    for raw_tok in out.split(b"\x00"):
        if not raw_tok:
            continue
        rel = raw_tok.decode("utf-8", errors="replace")
        hits = scan_file(repo_root / Path(rel), rel, max_bytes=max_bytes, max_findings=10)
        if hits:
            findings.extend(hits)
            if len(findings) >= max_findings:
                break
    return (len(findings) == 0), findings[:max_findings], ""


def format_findings(findings: list[SecretFinding], max_show: int = 25) -> str:
    """Format findings with strictly masked previews for stderr/logs."""
    lines: list[str] = []
    for f in findings[:max_show]:
        loc = f"{f.file}:{f.line}" if f.line > 0 else f.file
        lines.append(f"  - [{f.detector}] {loc} | {f.masked_preview}")
    extra = len(findings) - max_show
    if extra > 0:
        lines.append(f"  ... (+{extra} more finding(s) omitted)")
    return "\n".join(lines)


def record_secret_guard_alert(
    log_dir: Path,
    findings: list[SecretFinding],
    *,
    source: str,
) -> Path | None:
    """Atomically append strictly masked secret-guard alerts to 919.logs alert JSON."""
    if not findings:
        return None
    alert_path = Path(log_dir) / ALERTS_FILENAME
    try:
        alert_path.parent.mkdir(parents=True, exist_ok=True)
        existing: list[dict[str, Any]] = []
        if alert_path.is_file():
            try:
                loaded = json.loads(alert_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("alerts"), list):
                    existing = loaded["alerts"]
            except (OSError, json.JSONDecodeError):
                existing = []
        entry = {
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": source,
            "count": len(findings),
            "findings": [f.to_dict() for f in findings[:30]],
        }
        existing.append(entry)
        payload = {
            "schema": "git-secret-guard-alerts/v1",
            "updated_utc": entry["ts_utc"],
            "total_recorded": len(existing[-MAX_ALERTS_STORED:]),
            "alerts": existing[-MAX_ALERTS_STORED:],
        }
        tmp = alert_path.parent / f".{alert_path.name}.{os.getpid()}.{time.time_ns()}.tmp"
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, alert_path)
        return alert_path
    except OSError:
        return None
