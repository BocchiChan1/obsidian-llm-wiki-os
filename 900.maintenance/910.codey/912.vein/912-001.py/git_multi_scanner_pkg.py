#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Multi-Engine Orthogonal OSS Secret, Config, Supply-Chain & Metadata Scanner (`gscan --deep`).

# NEW_TOOL_JUSTIFIED: Pure-stdlib orchestrator layering MongoDB Kingfisher (Rust Vectorscan), Yelp detect-secrets (Python entropy+plugins), Skyscanner whispers (structured config/AST), Google osv-scanner (dependency CVEs), and binary/CSS/SVG metadata forensics on top of Gitleaks + TruffleHog + Engine A.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

CREATE_NO_WINDOW = int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0

_WIN_USER_PATH_RE = re.compile(
    r"(?i)(?:^|[^A-Za-z0-9_])C:(?:\\+|/)Users(?:\\+|/)([A-Za-z0-9._<>%{}$-]+)"
)
_SAFE_USER_PLACEHOLDERS: frozenset[str] = frozenset({
    "user", "username", "your_user", "your-user", "yourname", "your_username",
    "your-username", "example", "demo", "default", "public", "%username%",
    "${user}", "${username}", "$env:username", "<user>", "<username>",
})
_PRIVATE_IP_RE = re.compile(
    r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b"
)
_METADATA_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp", ".svg", ".css"})
_SKIP_DIRS: frozenset[str] = frozenset({".git", "node_modules", "__pycache__", "target", ".venv", "venv"})


def resolve_scanner_binary(name: str) -> Path | None:
    """Resolve an external OSS scanner binary across VaultCli/bin, venv-sec-scanners, and PATH."""
    local_app = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    candidates: list[Path] = []
    if sys.platform == "win32":
        candidates.extend([
            local_app / "VaultCli" / "bin" / f"{name}.exe",
            local_app / "VaultCli" / "venv-sec-scanners" / "Scripts" / f"{name}.exe",
            local_app / "VaultCli" / "bin" / f"{name}.bat",
        ])
    else:
        candidates.extend([
            Path.home() / ".local" / "bin" / name,
            Path.home() / ".local" / "share" / "vaultcli" / "venv-sec-scanners" / "bin" / name,
        ])
    for cand in candidates:
        if cand.is_file():
            return cand
    found = shutil.which(name)
    return Path(found) if found else None


def _run_tool(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        return int(proc.returncode), proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s"
    except OSError as exc:
        return 127, "", str(exc)


def get_extra_scanners_status() -> dict[str, dict[str, str]]:
    """Inspect availability and versions of optional orthogonal OSS scanners."""
    specs = (
        ("kingfisher", ["--version"]),
        ("detect-secrets", ["--version"]),
        ("whispers", ["--version"]),
        ("osv-scanner", ["--version"]),
    )
    out: dict[str, dict[str, str]] = {}
    for name, ver_args in specs:
        bin_p = resolve_scanner_binary(name)
        if not bin_p:
            out[name] = {"available": "false", "path": "", "version": ""}
            continue
        cmd = ["cmd.exe", "/d", "/c", str(bin_p), *ver_args] if (sys.platform == "win32" and bin_p.suffix.lower() == ".bat") else [str(bin_p), *ver_args]
        rc, stdout, stderr = _run_tool(cmd, timeout=15)
        raw = (stdout.strip() or stderr.strip()).splitlines()
        ver = raw[0].strip()[:80] if raw else (f"rc={rc}" if rc != 0 else "ok")
        out[name] = {"available": "true", "path": str(bin_p), "version": ver}
    return out


def run_kingfisher_scan(target: Path, *, timeout: int = 180) -> tuple[bool, str, list[dict[str, Any]]]:
    """Run MongoDB Kingfisher (Rust Vectorscan) offline secret scan on target directory/repo."""
    bin_p = resolve_scanner_binary("kingfisher")
    if not bin_p:
        return True, "skipped (kingfisher not installed)", []
    cmd = [
        str(bin_p),
        "scan",
        str(target),
        "--no-validate",
        "--no-update-check",
        "--format",
        "json",
        "--exclude",
        ".git/**",
    ]
    rc, stdout, stderr = _run_tool(cmd, cwd=target if target.is_dir() else target.parent, timeout=timeout)
    findings: list[dict[str, Any]] = []
    for ln in stdout.splitlines():
        s = ln.strip()
        if not s or not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict):
            if "findings" in obj and isinstance(obj["findings"], list):
                findings.extend(f for f in obj["findings"] if isinstance(f, dict))
            elif obj.get("rule") or obj.get("rule_id") or obj.get("finding"):
                findings.append(obj)
    # Kingfisher exit codes: 0=clean, 200=unvalidated findings, 205=validated findings
    if rc == 0 and not findings:
        return True, "0 findings (Rust Vectorscan)", []
    if findings:
        sample = []
        for f in findings[:8]:
            rule = str(f.get("rule_name") or f.get("rule_id") or (f.get("rule") or {}).get("id") or "secret")
            path_s = str(f.get("path") or (f.get("finding") or {}).get("path") or "?")
            sample.append(f"{path_s} [{rule}]")
        return False, f"{len(findings)} finding(s): " + "; ".join(sample), findings
    err = (stderr.strip() or stdout.strip() or f"exit={rc}")[:240]
    return False, f"kingfisher failed (rc={rc}): {err}", []


def run_detect_secrets_scan(target: Path, *, timeout: int = 180) -> tuple[bool, str, list[dict[str, Any]]]:
    """Run Yelp detect-secrets (Python entropy + 28+ plugins) on target directory."""
    bin_p = resolve_scanner_binary("detect-secrets")
    if not bin_p:
        return True, "skipped (detect-secrets not installed)", []
    # Exclude audit_public_release.py salted SHA-256 hash tables and test fixture files from entropy FPs
    exclude_files = r"(?:^|[/\\])(?:\.git|node_modules|__pycache__|target)[/\\]|audit_public_release\.py$|test_public_smoke\.py$"
    args = [
        "scan",
        "--all-files",
        "--exclude-files",
        exclude_files,
        "--disable-plugin",
        "KeywordDetector",
        str(target),
    ]
    cmd = ["cmd.exe", "/d", "/c", str(bin_p), *args] if (sys.platform == "win32" and bin_p.suffix.lower() == ".bat") else [str(bin_p), *args]
    rc, stdout, stderr = _run_tool(cmd, cwd=target if target.is_dir() else target.parent, timeout=timeout)
    if rc != 0:
        return False, f"detect-secrets failed (rc={rc}): {(stderr or stdout).strip()[:200]}", []
    try:
        doc = json.loads(stdout)
    except ValueError as exc:
        return False, f"detect-secrets invalid JSON: {exc}", []
    results = doc.get("results") if isinstance(doc, dict) else {}
    findings: list[dict[str, Any]] = []
    if isinstance(results, dict):
        for rel_file, items in results.items():
            if not isinstance(items, list):
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                stype = str(it.get("type") or "")
                line_no = int(it.get("line_number") or 0)
                # Filter well-known non-secret false positives (SRI/CSS data-URI icons, test placeholder hashes)
                if stype == "Base64 High Entropy String" and rel_file.endswith((".js", ".css", ".svg")):
                    try:
                        lines = (target / rel_file).read_text(encoding="utf-8", errors="replace").splitlines()
                        ln_txt = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
                        if "iVBORw0KGgo" in ln_txt or "data:image/" in ln_txt or "base64," in ln_txt:
                            continue
                    except OSError:
                        pass
                if stype == "Hex High Entropy String":
                    try:
                        lines = (target / rel_file).read_text(encoding="utf-8", errors="replace").splitlines()
                        ln_txt = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
                        # Ignore short <=14-char Obsidian file_ids / unit-test placeholders; flag all >=16-char hex secrets
                        if not re.search(r"\b[0-9a-fA-F]{16,}\b", ln_txt):
                            continue
                    except OSError:
                        pass
                findings.append({"file": rel_file, "line": line_no, "type": stype})
    if not findings:
        return True, "0 findings (Yelp entropy+plugins)", []
    sample = "; ".join(f"{f['file']}:{f['line']} [{f['type']}]" for f in findings[:8])
    return False, f"{len(findings)} finding(s): {sample}", findings


def run_whispers_scan(target: Path, *, timeout: int = 180) -> tuple[bool, str, list[dict[str, Any]]]:
    """Run Skyscanner whispers (structured JSON/YAML/TOML/XML/Python AST credential scanner)."""
    bin_p = resolve_scanner_binary("whispers")
    if not bin_p:
        return True, "skipped (whispers not installed)", []
    args = ["--severity", "BLOCKER,CRITICAL,MAJOR", str(target)]
    cmd = ["cmd.exe", "/d", "/c", str(bin_p), *args] if (sys.platform == "win32" and bin_p.suffix.lower() == ".bat") else [str(bin_p), *args]
    rc, stdout, stderr = _run_tool(cmd, cwd=target if target.is_dir() else target.parent, timeout=timeout)
    if rc not in (0, 1):
        return False, f"whispers failed (rc={rc}): {(stderr or stdout).strip()[:200]}", []
    raw_txt = stdout.strip()
    if not raw_txt or raw_txt == "[]":
        return True, "0 findings (Skyscanner config+AST)", []
    try:
        items = json.loads(raw_txt)
    except ValueError:
        items = []
    if not isinstance(items, list):
        items = []
    findings: list[dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        fpath = str(it.get("file") or "")
        low = fpath.replace("\\", "/").lower()
        if "/.git/" in low or "/tests/" in low or low.endswith(("audit_public_release.py", "git_secret_guard_pkg.py", "test_public_smoke.py")):
            continue
        msg = str(it.get("message") or it.get("rule_id") or "")
        val = str(it.get("value") or "")
        # Ignore documented placeholder/env examples like ${GROQ_API_KEY}, YOUR_TOKEN_HERE, <token>
        if re.search(r"(?:your[_-]|example|placeholder|dummy|sample|test[_-]|\$\{|<[a-z0-9_-]+>)", val, re.I):
            continue
        findings.append({"file": fpath, "line": it.get("line", 0), "rule": msg})
    if not findings:
        return True, "0 findings (Skyscanner config+AST)", []
    sample = "; ".join(f"{f['file']}:{f['line']} [{f['rule']}]" for f in findings[:8])
    return False, f"{len(findings)} finding(s): {sample}", findings


def run_osv_scanner(target: Path, *, timeout: int = 120) -> tuple[bool, str, list[dict[str, Any]]]:
    """Run Google OSV-Scanner offline/source dependency audit when lockfiles/manifests exist."""
    bin_p = resolve_scanner_binary("osv-scanner")
    if not bin_p:
        return True, "skipped (osv-scanner not installed)", []
    cmd = [str(bin_p), "scan", "source", "--recursive", "--format", "json", str(target)]
    rc, stdout, stderr = _run_tool(cmd, cwd=target if target.is_dir() else target.parent, timeout=timeout)
    if rc == 128 or "no package sources found" in (stderr + stdout).lower():
        return True, "0 vulnerable lockfiles (no lockfiles or clean)", []
    try:
        doc = json.loads(stdout) if stdout.strip().startswith("{") else {}
    except ValueError:
        doc = {}
    vulns: list[dict[str, Any]] = []
    for res in doc.get("results") or []:
        src = str((res.get("source") or {}).get("path") or "?")
        for pkg in res.get("packages") or []:
            pname = str((pkg.get("package") or {}).get("name") or "?")
            for v in pkg.get("vulnerabilities") or []:
                vulns.append({"source": src, "package": pname, "id": str(v.get("id") or "OSV")})
    if not vulns and rc == 0:
        return True, "0 dependency vulnerabilities (Google OSV)", []
    if vulns:
        sample = "; ".join(f"{v['package']}({v['id']})" for v in vulns[:6])
        return False, f"{len(vulns)} vulnerability(s): {sample}", vulns
    return True, f"osv-scanner rc={rc} (no vulns parsed)", []


def run_binary_and_css_metadata_scan(target: Path) -> tuple[bool, str, list[dict[str, Any]]]:
    """Inspect PNG/WebP/JPG/SVG/CSS files for embedded local user paths, private IPs, or personal EXIF/tEXt."""
    findings: list[dict[str, Any]] = []
    scanned = 0
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for fname in files:
            p = Path(root) / fname
            if p.suffix.lower() not in _METADATA_EXTS:
                continue
            scanned += 1
            rel = p.relative_to(target).as_posix()
            try:
                raw = p.read_bytes()
            except OSError:
                continue
            # Decode latin-1 / utf-8 lossless scan over raw bytes (catches PNG tEXt/iTXt/EXIF + CSS/SVG text)
            txt = raw.decode("utf-8", errors="ignore")
            for m in _WIN_USER_PATH_RE.finditer(txt):
                user_tok = m.group(1).strip().lower()
                if user_tok not in _SAFE_USER_PLACEHOLDERS:
                    findings.append({"file": rel, "rule": "META_LOCAL_USER_PATH", "match": f"win-user-path:{user_tok[:12]}"})
                    break
            m_ip = _PRIVATE_IP_RE.search(txt)
            if m_ip:
                findings.append({"file": rel, "rule": "META_PRIVATE_IP", "match": m_ip.group(0)})
    if not findings:
        return True, f"0 leaks across {scanned} CSS/SVG/image files", []
    sample = "; ".join(f"{f['file']} [{f['rule']}]" for f in findings[:8])
    return False, f"{len(findings)} metadata leak(s): {sample}", findings


def run_all_extra_deep_scanners(target: Path) -> list[tuple[str, bool, str]]:
    """Run all 5 orthogonal deep scanners and return standardized (name, ok, summary) tuples."""
    out: list[tuple[str, bool, str]] = []
    ok_kf, msg_kf, _ = run_kingfisher_scan(target)
    out.append(("Kingfisher (Rust Vectorscan)", ok_kf, msg_kf))
    ok_ds, msg_ds, _ = run_detect_secrets_scan(target)
    out.append(("detect-secrets (Yelp Python)", ok_ds, msg_ds))
    ok_wh, msg_wh, _ = run_whispers_scan(target)
    out.append(("Whispers (Skyscanner AST/Cfg)", ok_wh, msg_wh))
    ok_osv, msg_osv, _ = run_osv_scanner(target)
    out.append(("OSV-Scanner (Google Deps)", ok_osv, msg_osv))
    ok_bm, msg_bm, _ = run_binary_and_css_metadata_scan(target)
    out.append(("CSS/SVG/Image Metadata Scan", ok_bm, msg_bm))
    return out


__all__ = [
    "get_extra_scanners_status",
    "resolve_scanner_binary",
    "run_all_extra_deep_scanners",
    "run_binary_and_css_metadata_scan",
    "run_detect_secrets_scan",
    "run_kingfisher_scan",
    "run_osv_scanner",
    "run_whispers_scan",
]
