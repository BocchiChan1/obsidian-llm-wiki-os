#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Git Pre-Push / Pre-Commit / Manual Security Gate powered by Gitleaks & TruffleHog.

Enforces five hard security gates before any code leaves this workstation:
  1. Private Obsidian Vault outbound push kill-switch (dynamic vault root discovery).
  2. Git Author/Committer noreply identity & local policy enforcement.
  3. Open-source Gitleaks v8 secret + personal PII/local-path scanning.
  4. Open-source TruffleHog v3 deep secret scanning.
  5. Automatic repository public-release audit (`scripts/audit_public_release.py`).

Personal denylist rules and banned names are loaded strictly from
`~/.config/git/` outside any repository so this script stays 100% universal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ZERO_SHA = "0" * 40
DEFAULT_NOREPLY_RE = r"^(?:[0-9]+\+)?[A-Za-z0-9_-]+@users\.noreply\.github\.com$"
DEFAULT_BANNED_DOMAINS: tuple[str, ...] = (
    "gmail.com",
    "naver.com",
    "daum.net",
    "hanmail.net",
)
EXPECTED_HOOKS: tuple[str, ...] = (
    "pre-push",
    "pre-commit",
    "post-commit",
    "post-checkout",
    "post-merge",
)
NETWORK_REMOTE_RE = re.compile(
    r"(?:^(?:https?|ssh|git|ftps?)://|^git@|github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|dev\.azure\.com)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CmdResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class RefUpdate:
    local_ref: str
    local_sha: str
    remote_ref: str
    remote_sha: str


@dataclass(frozen=True)
class IdentityPolicy:
    require_noreply_email: bool
    allowed_email_re: re.Pattern[str]
    allowed_names: frozenset[str]
    banned_names: frozenset[str]
    banned_domains: frozenset[str]
    policy_path: Path
    loaded_from_file: bool


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _creation_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> CmdResult:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_creation_flags(),
            check=False,
        )
        return CmdResult(proc.returncode, proc.stdout or "", proc.stderr or "")
    except subprocess.TimeoutExpired:
        return CmdResult(124, "", f"Command timed out after {timeout}s: {' '.join(cmd)}")
    except OSError as exc:
        return CmdResult(127, "", f"Failed to execute {cmd[0]}: {exc}")


def _sha12(path: Path) -> str:
    if not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()[:12]


def _is_public_blueprint_repo(path: Path) -> bool:
    """Return True if path is the public obsidian-llm-wiki-os blueprint repo (not a private personal vault)."""
    return (
        (path / "scripts" / "audit_public_release.py").is_file()
        and (path / "VERSION").is_file()
        and (path / "packages" / "ai-stack" / "bootstrap-ai-stack.py").is_file()
    )


def find_vault_root() -> Path | None:
    """Locate the private Obsidian vault root dynamically without hardcoded usernames."""
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            cand = Path(raw).expanduser().resolve()
            if cand.is_dir() and not _is_public_blueprint_repo(cand):
                return cand
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if _is_public_blueprint_repo(parent):
            continue
        if (
            (parent / "VAULT.md").is_file()
            or (parent / "space.md").is_file()
            or ((parent / "900.maintenance").is_dir() and (parent / ".obsidian").is_dir())  # file-id-bootstrap
            or ((parent / "AGENTS.md").is_file() and (parent / "900.maintenance").is_dir())  # file-id-bootstrap
        ):
            return parent
    return None


def _norm_key(path: Path) -> str:
    return os.path.normcase(str(path.resolve()))


def _git_config_dir() -> Path:
    return Path.home() / ".config" / "git"


def _gitleaks_config_path() -> Path:
    return _git_config_dir() / "gitleaks.personal.toml"


def _gitleaks_vault_config_path(repo_root: Path | None = None) -> Path:
    primary = _git_config_dir() / "gitleaks.vault-secrets-only.toml"
    if primary.is_file():
        return primary
    candidates: list[Path] = []
    if repo_root is not None:
        candidates.append(repo_root / "packages" / "ai-stack" / "templates" / "gitleaks.vault-secrets-only.toml")
    try:
        candidates.append(
            Path(__file__).resolve().parents[4] / "packages" / "ai-stack" / "templates" / "gitleaks.vault-secrets-only.toml"
        )
    except IndexError:
        pass
    for cand in candidates:
        if cand.is_file():
            return cand
    return primary


def _load_secret_guard_pkg():
    cached = sys.modules.get("pub_git_secret_guard_pkg")
    if cached is not None:
        return cached
    import importlib.util

    pkg_path = Path(__file__).resolve().parent / "git_secret_guard_pkg.py"
    spec = importlib.util.spec_from_file_location("pub_git_secret_guard_pkg", pkg_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"git_secret_guard_pkg.py not found at {pkg_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pub_git_secret_guard_pkg"] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_multi_scanner_pkg():
    cached = sys.modules.get("pub_git_multi_scanner_pkg")
    if cached is not None:
        return cached
    import importlib.util

    pkg_path = Path(__file__).resolve().parent / "git_multi_scanner_pkg.py"
    if not pkg_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("pub_git_multi_scanner_pkg", pkg_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pub_git_multi_scanner_pkg"] = mod
    spec.loader.exec_module(mod)
    return mod


def _vault_log_dir(repo_root: Path | None = None) -> Path | None:
    candidates: list[Path] = []
    if repo_root is not None:
        candidates.append(repo_root / "900.maintenance" / "910.codey" / "919.logs")
    try:
        candidates.append(Path(__file__).resolve().parents[2] / "919.logs")
    except IndexError:
        pass
    for cand in candidates:
        if cand.is_dir():
            return cand
    return None


def _run_engine_a_staged(repo_root: Path, *, record_alert: bool = False) -> tuple[bool, str]:
    try:
        sg = _load_secret_guard_pkg()
    except Exception as exc:
        return False, f"[BLOCK:ENGINE-A] git_secret_guard_pkg import failed (fail-closed): {exc}"
    ok, findings, err = sg.scan_staged_git_diff(repo_root)
    if err:
        return False, f"[BLOCK:ENGINE-A] Staged secret scan error (fail-closed): {err}"
    if ok:
        return True, "0 secrets/forbidden paths"
    if record_alert:
        ldir = _vault_log_dir(repo_root)
        if ldir is not None:
            sg.record_secret_guard_alert(ldir, findings, source="git-pre-commit")
    detail = sg.format_findings(findings)
    return (
        False,
        f"[BLOCK:ENGINE-A] Secret or forbidden credential path detected in staged changes ({len(findings)} finding(s)):\n{detail}",
    )


def _run_engine_a_range(repo_root: Path, rev_range: str) -> tuple[bool, str]:
    try:
        sg = _load_secret_guard_pkg()
    except Exception as exc:
        return False, f"[BLOCK:ENGINE-A] git_secret_guard_pkg import failed (fail-closed): {exc}"
    ok, findings, err = sg.scan_git_range(repo_root, rev_range)
    if err:
        return False, f"[BLOCK:ENGINE-A] Range secret scan error (fail-closed): {err}"
    if ok:
        return True, "0 secrets/forbidden paths"
    detail = sg.format_findings(findings)
    return (
        False,
        f"[BLOCK:ENGINE-A] Secret or forbidden credential path detected in range {rev_range} ({len(findings)} finding(s)):\n{detail}",
    )


def _identity_policy_path() -> Path:
    return _git_config_dir() / "identity-policy.json"


def _resolve_binary(name: str) -> Path | None:
    found = shutil.which(name)
    if found:
        return Path(found).resolve()
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        exe_name = f"{name}.exe" if os.name == "nt" and not name.lower().endswith(".exe") else name
        cand = Path(local_app) / "VaultCli" / "bin" / exe_name
        if cand.is_file():
            return cand.resolve()
    return None


def _load_identity_policy() -> IdentityPolicy:
    policy_path = _identity_policy_path()
    require_noreply = True
    email_pat = DEFAULT_NOREPLY_RE
    allowed_names: set[str] = set()
    banned_names: set[str] = set()
    banned_domains: set[str] = set(DEFAULT_BANNED_DOMAINS)
    loaded = False

    if policy_path.is_file():
        try:
            raw = json.loads(policy_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                loaded = True
                require_noreply = bool(raw.get("require_noreply_email", True))
                raw_re = str(raw.get("allowed_email_regex") or DEFAULT_NOREPLY_RE).strip()
                if raw_re:
                    email_pat = raw_re
                for item in raw.get("allowed_names") or []:
                    val = str(item).strip()
                    if val:
                        allowed_names.add(val.lower())
                for item in raw.get("banned_names") or []:
                    val = str(item).strip()
                    if val:
                        banned_names.add(val.lower())
                for item in raw.get("banned_email_domains") or []:
                    val = str(item).strip().lower().lstrip("@")
                    if val:
                        banned_domains.add(val)
        except (OSError, json.JSONDecodeError):
            loaded = False

    env_user = (os.environ.get("USERNAME") or os.environ.get("USER") or "").strip().lower()
    if env_user:
        banned_names.add(env_user)

    return IdentityPolicy(
        require_noreply_email=require_noreply,
        allowed_email_re=re.compile(email_pat),
        allowed_names=frozenset(allowed_names),
        banned_names=frozenset(banned_names),
        banned_domains=frozenset(banned_domains),
        policy_path=policy_path,
        loaded_from_file=loaded,
    )


def _get_git_toplevel(cwd: Path) -> Path | None:
    res = _run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=cwd, timeout=20)
    if res.returncode != 0:
        return None
    out = res.stdout.strip()
    return Path(out).resolve() if out else None


def _git_config_get(key: str, cwd: Path | None = None, global_only: bool = False) -> str:
    cmd = ["git", "config"]
    if global_only:
        cmd.append("--global")
    cmd.extend(["--get", key])
    res = _run_cmd(cmd, cwd=cwd, timeout=15)
    return res.stdout.strip() if res.returncode == 0 else ""


def _is_temp_local_remote(remote_url: str) -> bool:
    url = remote_url.strip()
    if not url:
        return False
    if NETWORK_REMOTE_RE.search(url):
        return False
    raw_path = url
    if url.lower().startswith("file://"):
        raw_path = url[7:]
        if os.name == "nt" and raw_path.startswith("/") and len(raw_path) > 2 and raw_path[2] == ":":
            raw_path = raw_path[1:]
    try:
        resolved = Path(raw_path).resolve()
        temp_root = Path(tempfile.gettempdir()).resolve()
        resolved.relative_to(temp_root)
        return True
    except (OSError, ValueError):
        return False


def _check_private_vault_kill_switch(repo_root: Path, remote_name: str, remote_url: str) -> tuple[bool, str]:
    if _is_public_blueprint_repo(repo_root):
        return True, "Public blueprint repository detected; vault kill-switch not triggered."
    vault_root = find_vault_root()
    if vault_root is None:
        return True, "Vault root anchor not detected; skipping vault kill-switch."
    if _norm_key(repo_root) != _norm_key(vault_root):
        return True, "Non-vault repository; vault kill-switch not triggered."
    if _is_temp_local_remote(remote_url):
        return True, "Private vault push targets isolated TEMP test remote."
    msg = (
        f"[BLOCK:CHECK-1:PRIVATE-VAULT-KILL-SWITCH] Private Obsidian vault outbound push DENIED!\n"
        f"  Remote : {remote_name} -> {remote_url}\n"
        f"  Reason : The personal Obsidian vault must NEVER be pushed to an external Git remote.\n"
        f"  Action : Publish sanitized universal repos only from their dedicated isolated Git clone."
    )
    return False, msg


def _validate_identity_pair(name: str, email: str, label: str, policy: IdentityPolicy) -> list[str]:
    issues: list[str] = []
    clean_name = name.strip()
    clean_email = email.strip()
    low_name = clean_name.lower()
    low_email = clean_email.lower()

    if not clean_name:
        issues.append(f"{label}: git user/author name is empty")
    elif low_name in policy.banned_names:
        issues.append(f"{label}: personal/banned name blocked by identity policy")
    elif policy.allowed_names and low_name not in policy.allowed_names:
        issues.append(f"{label}: name '{clean_name}' is not in identity-policy allowed_names")

    if not clean_email:
        issues.append(f"{label}: git email is empty")
    else:
        domain = low_email.rsplit("@", 1)[-1] if "@" in low_email else ""
        if domain in policy.banned_domains:
            issues.append(f"{label}: personal consumer email domain '@{domain}' is blocked")
        elif policy.require_noreply_email and not policy.allowed_email_re.match(clean_email):
            issues.append(
                f"{label}: non-noreply email blocked (must match '@users.noreply.github.com')"
            )
    return issues


def _check_effective_git_config_identity(repo_root: Path, policy: IdentityPolicy) -> list[str]:
    cfg_name = os.environ.get("GIT_AUTHOR_NAME") or _git_config_get("user.name", cwd=repo_root)
    cfg_email = os.environ.get("GIT_AUTHOR_EMAIL") or _git_config_get("user.email", cwd=repo_root)
    issues = _validate_identity_pair(cfg_name, cfg_email, "effective git config", policy)

    committer_name = os.environ.get("GIT_COMMITTER_NAME", "").strip()
    committer_email = os.environ.get("GIT_COMMITTER_EMAIL", "").strip()
    if committer_name or committer_email:
        issues.extend(
            _validate_identity_pair(
                committer_name or cfg_name,
                committer_email or cfg_email,
                "GIT_COMMITTER env",
                policy,
            )
        )
    return issues


def _inspect_commit_log_identity(repo_root: Path, log_args: list[str], policy: IdentityPolicy) -> list[str]:
    res = _run_cmd(
        ["git", "log", "--format=%H|%an|%ae|%cn|%ce", *log_args],
        cwd=repo_root,
        timeout=60,
    )
    if res.returncode != 0:
        err = res.stderr.strip() or res.stdout.strip()
        if "does not have any commits yet" in err.lower():
            return []
        return [f"git log identity inspection failed: {err}"]

    issues: list[str] = []
    for raw_line in res.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split("|", 4)
        if len(parts) != 5:
            continue
        sha, an, ae, cn, ce = parts
        short_sha = sha[:10]
        issues.extend(_validate_identity_pair(an, ae, f"commit {short_sha} author", policy))
        issues.extend(_validate_identity_pair(cn, ce, f"commit {short_sha} committer", policy))
    return issues


def _parse_pre_push_stdin(raw_stdin: str) -> list[RefUpdate]:
    updates: list[RefUpdate] = []
    for raw_line in raw_stdin.splitlines():
        parts = raw_line.strip().split()
        if len(parts) >= 4:
            updates.append(RefUpdate(parts[0], parts[1], parts[2], parts[3]))
    return updates


def _peel_to_commit(repo_root: Path, sha: str) -> str | None:
    res = _run_cmd(["git", "rev-parse", "--verify", f"{sha}^{{commit}}"], cwd=repo_root, timeout=15)
    return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else None


def _is_ancestor(repo_root: Path, ancestor_sha: str, descendant_sha: str) -> bool:
    if not ancestor_sha or ancestor_sha == ZERO_SHA:
        return False
    res = _run_cmd(
        ["git", "merge-base", "--is-ancestor", ancestor_sha, descendant_sha],
        cwd=repo_root,
        timeout=15,
    )
    return res.returncode == 0


def _resolve_push_ranges(repo_root: Path, updates: list[RefUpdate]) -> list[tuple[str, str | None, str]]:
    """Return list of (gitleaks_log_opt, since_commit_or_none, target_commit_sha)."""
    ranges: list[tuple[str, str | None, str]] = []
    seen: set[tuple[str, str | None, str]] = set()
    for upd in updates:
        if upd.local_sha == ZERO_SHA:
            continue
        commit_sha = _peel_to_commit(repo_root, upd.local_sha)
        if not commit_sha:
            continue
        if upd.remote_sha != ZERO_SHA and upd.remote_sha == commit_sha:
            continue
        entry: tuple[str, str | None, str]
        if upd.remote_sha != ZERO_SHA and _is_ancestor(repo_root, upd.remote_sha, commit_sha):
            entry = (f"{upd.remote_sha}..{commit_sha}", upd.remote_sha, commit_sha)
        else:
            entry = (commit_sha, None, commit_sha)
        if entry not in seen:
            seen.add(entry)
            ranges.append(entry)
    return ranges


def _run_gitleaks(
    mode: str,
    target: Path,
    log_opts: str | None = None,
    staged: bool = False,
    config_path: Path | None = None,
    allow_default_config: bool = False,
) -> tuple[bool, str]:
    gl_bin = _resolve_binary("gitleaks")
    if gl_bin is None:
        return False, "[BLOCK:GITLEAKS] gitleaks executable not found on PATH or VaultCli/bin."
    cfg = config_path if config_path is not None else _gitleaks_config_path()
    cmd = [str(gl_bin), mode, "--redact", "--no-banner"]
    if cfg.is_file():
        cmd.extend(["--config", str(cfg)])
    elif not allow_default_config:
        return False, f"[BLOCK:GITLEAKS] Gitleaks config missing: {cfg}"

    if staged:
        cmd.append("--staged")
    if log_opts:
        cmd.append(f"--log-opts={log_opts}")
    cmd.append(str(target))

    res = _run_cmd(cmd, cwd=target if target.is_dir() else target.parent, timeout=180)
    combined = "\n".join(part for part in (res.stdout.strip(), res.stderr.strip()) if part)
    if res.returncode == 0:
        return True, combined or "no leaks found"
    return False, f"[BLOCK:GITLEAKS] Secret/PII finding detected (exit={res.returncode}):\n{combined}"


def _format_trufflehog_findings(stdout_text: str) -> list[str]:
    summaries: list[str] = []
    for raw_line in stdout_text.splitlines():
        line = raw_line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict) or "DetectorName" not in item:
            continue
        det = str(item.get("DetectorName", "Unknown"))
        verified = bool(item.get("Verified", False))
        meta = item.get("SourceMetadata", {}).get("Data", {})
        src = meta.get("Git") or meta.get("Filesystem") or {}
        fpath = str(src.get("file", "<unknown>"))
        fline = src.get("line", "?")
        commit = str(src.get("commit", ""))[:10]
        tag = f" commit={commit}" if commit else ""
        summaries.append(f"  - detector={det} verified={verified} file={fpath}:{fline}{tag}")
    return summaries


def _run_trufflehog_git(repo_root: Path, since_commit: str | None = None, branch_ref: str | None = None) -> tuple[bool, str]:
    th_bin = _resolve_binary("trufflehog")
    if th_bin is None:
        return False, "[BLOCK:TRUFFLEHOG] trufflehog executable not found on PATH or VaultCli/bin."

    uri = f"file://{repo_root.resolve().as_posix()}"
    cmd = [
        str(th_bin),
        "git",
        "--json",
        "--fail",
        "--no-update",
        "--no-verification",
        "--no-color",
    ]
    if since_commit:
        cmd.append(f"--since-commit={since_commit}")
    if branch_ref:
        cmd.append(f"--branch={branch_ref}")
    cmd.append(uri)

    res = _run_cmd(cmd, cwd=repo_root, timeout=240)
    if res.returncode == 0:
        return True, "0 secrets found"
    findings = _format_trufflehog_findings(res.stdout)
    if findings:
        detail = "\n".join(findings[:20])
        return False, f"[BLOCK:TRUFFLEHOG] Deep secret scan detected {len(findings)} finding(s) (exit={res.returncode}):\n{detail}"
    err = res.stderr.strip() or res.stdout.strip()
    return False, f"[BLOCK:TRUFFLEHOG] Scanner failed (exit={res.returncode}): {err}"


def _run_trufflehog_filesystem(target: Path) -> tuple[bool, str]:
    th_bin = _resolve_binary("trufflehog")
    if th_bin is None:
        return False, "[BLOCK:TRUFFLEHOG] trufflehog executable not found on PATH or VaultCli/bin."

    cmd = [
        str(th_bin),
        "filesystem",
        "--json",
        "--fail",
        "--no-update",
        "--no-verification",
        "--no-color",
        str(target.resolve()),
    ]
    res = _run_cmd(cmd, cwd=target if target.is_dir() else target.parent, timeout=240)
    if res.returncode == 0:
        return True, "0 secrets found"
    findings = _format_trufflehog_findings(res.stdout)
    if findings:
        detail = "\n".join(findings[:20])
        return False, f"[BLOCK:TRUFFLEHOG-FS] Deep filesystem scan detected {len(findings)} finding(s) (exit={res.returncode}):\n{detail}"
    err = res.stderr.strip() or res.stdout.strip()
    return False, f"[BLOCK:TRUFFLEHOG-FS] Scanner failed (exit={res.returncode}): {err}"


def _run_repo_public_audit(repo_root: Path) -> tuple[bool, str]:
    audit_script = repo_root / "scripts" / "audit_public_release.py"
    if not audit_script.is_file():
        return True, "not present (skipped)"
    cmd = [
        sys.executable,
        "-B",
        "-X",
        "utf8",
        str(audit_script),
        "--root",
        str(repo_root),
        "--strict-layer5",
    ]
    res = _run_cmd(cmd, cwd=repo_root, timeout=180)
    if res.returncode == 0:
        return True, "PASS (audit_public_release.py --strict-layer5)"
    combined = "\n".join(part for part in (res.stdout.strip(), res.stderr.strip()) if part)
    return False, f"[BLOCK:CHECK-5:REPO-AUDIT] audit_public_release.py failed (exit={res.returncode}):\n{combined}"


def _print_remediation_footer(vault_mode: bool = False) -> None:
    if vault_mode:
        sys.stderr.write(
            "\n[REMEDIATION] Private Obsidian vault commit blocked by Vault Secret Guard.\n"
            "  1. Unstage the offending file: git restore --staged <file> (or git rm --cached <file> on first commit)\n"
            "  2. Redact or externalize the API key / token / private key into a gitignored .env file.\n"
            "  3. Re-stage clean files and commit normally.\n"
            "  4. NEVER bypass hooks with --no-verify or git commit -n.\n"
        )
        return
    sys.stderr.write(
        "\n[REMEDIATION] Push/commit blocked by Global Git Security Gate.\n"
        "  1. Fix Git identity: git config --local user.name \"<YOUR_GITHUB_HANDLE>\" && "
        "git config --local user.email \"<ID>+<YOUR_GITHUB_HANDLE>@users.noreply.github.com\"\n"
        "  2. Remove leaked secrets/PII from working tree AND commit history (amend or orphan rewrite).\n"
        "  3. Re-verify locally with: gscan .\n"
        "  4. Never bypass hooks with --no-verify.\n"
    )


def cmd_pre_push(args: argparse.Namespace) -> int:
    start_dir = Path(args.repo).resolve() if args.repo else Path.cwd().resolve()
    repo_root = _get_git_toplevel(start_dir)
    if repo_root is None:
        sys.stderr.write(f"[BLOCK:PRE-PUSH] Not inside a Git repository: {start_dir}\n")
        return 1

    # Check 1: Private Vault Push Kill-Switch (runs even before stdin ref parsing)
    ok_vault, msg_vault = _check_private_vault_kill_switch(repo_root, args.remote_name, args.remote_url)
    if not ok_vault:
        sys.stderr.write(msg_vault + "\n")
        return 1

    raw_stdin = "" if sys.stdin.isatty() else sys.stdin.read()
    updates = _parse_pre_push_stdin(raw_stdin)
    if updates and all(u.local_sha == ZERO_SHA for u in updates):
        print("[pre-push-guard] Pure branch deletion detected; security gates skipped (PASS).")
        return 0

    ranges = _resolve_push_ranges(repo_root, updates)
    policy = _load_identity_policy()

    # Check 2: Effective Git config + every outgoing commit identity
    id_issues = _check_effective_git_config_identity(repo_root, policy)
    if ranges:
        for log_opt, _, _ in ranges:
            id_issues.extend(_inspect_commit_log_identity(repo_root, [log_opt], policy))
    elif not updates:
        id_issues.extend(_inspect_commit_log_identity(repo_root, ["HEAD"], policy))

    if id_issues:
        sys.stderr.write("[BLOCK:CHECK-2:IDENTITY-GATE] Commit/config identity policy violation:\n")
        for issue in id_issues[:25]:
            sys.stderr.write(f"  - {issue}\n")
        _print_remediation_footer()
        return 1

    # Check 3A: Zero-Dependency Engine A Secret + Forbidden Path Gate
    gl_targets = [log_opt for log_opt, _, _ in ranges] if ranges else (["HEAD"] if not updates else [])
    for log_opt in gl_targets:
        ok_ea, msg_ea = _run_engine_a_range(repo_root, log_opt)
        if not ok_ea:
            sys.stderr.write(msg_ea + "\n")
            _print_remediation_footer()
            return 1

    # Check 3B: Open-Source Gitleaks v8 Gate
    for log_opt in gl_targets:
        ok_gl, msg_gl = _run_gitleaks("git", repo_root, log_opts=log_opt)
        if not ok_gl:
            sys.stderr.write(msg_gl + "\n")
            _print_remediation_footer()
            return 1

    # Check 4: Open-Source TruffleHog v3 Deep Secret Gate
    th_targets: list[tuple[str | None, str | None]] = (
        [(since_sha, target_sha) for _, since_sha, target_sha in ranges]
        if ranges
        else ([(None, None)] if not updates else [])
    )
    for since_sha, target_sha in th_targets:
        ok_th, msg_th = _run_trufflehog_git(repo_root, since_commit=since_sha, branch_ref=target_sha)
        if not ok_th:
            sys.stderr.write(msg_th + "\n")
            _print_remediation_footer()
            return 1

    # Check 5: Repository Public Release Audit Auto-Trigger
    ok_aud, msg_aud = _run_repo_public_audit(repo_root)
    if not ok_aud:
        sys.stderr.write(msg_aud + "\n")
        _print_remediation_footer()
        return 1

    print(
        f"[pre-push-guard] PASS (5/5 gates cleared: vault-killswitch, identity, gitleaks, trufflehog, repo-audit={msg_aud})."
    )
    return 0


def cmd_pre_commit(args: argparse.Namespace) -> int:
    start_dir = Path(args.repo).resolve() if args.repo else Path.cwd().resolve()
    repo_root = _get_git_toplevel(start_dir)
    if repo_root is None:
        sys.stderr.write(f"[BLOCK:PRE-COMMIT] Not inside a Git repository: {start_dir}\n")
        return 1

    vault_root = find_vault_root()
    if (
        vault_root is not None
        and not _is_public_blueprint_repo(repo_root)
        and _norm_key(repo_root) == _norm_key(vault_root)
    ):
        ok_ea, msg_ea = _run_engine_a_staged(repo_root, record_alert=True)
        if not ok_ea:
            sys.stderr.write(msg_ea + "\n")
            _print_remediation_footer(vault_mode=True)
            return 1

        gl_bin = _resolve_binary("gitleaks")
        if gl_bin is not None:
            ok_gl, msg_gl = _run_gitleaks(
                "git",
                repo_root,
                staged=True,
                config_path=_gitleaks_vault_config_path(repo_root),
                allow_default_config=True,
            )
            if not ok_gl:
                sys.stderr.write(msg_gl + "\n")
                _print_remediation_footer(vault_mode=True)
                return 1
            gl_tag = "Engine A + gitleaks --staged"
        else:
            sys.stderr.write(
                "[WARN:PRE-COMMIT] Optional gitleaks binary not installed yet; Engine A built-in secret guard enforced.\n"
            )
            gl_tag = "Engine A built-in secret guard"

        print(
            f"[pre-commit-guard] PASS (Obsidian vault secrets-only gate: {gl_tag} cleared; "
            "external push remains hard-blocked)."
        )
        return 0

    policy = _load_identity_policy()
    id_issues = _check_effective_git_config_identity(repo_root, policy)
    if id_issues:
        sys.stderr.write("[BLOCK:PRE-COMMIT:IDENTITY] Git identity policy violation:\n")
        for issue in id_issues:
            sys.stderr.write(f"  - {issue}\n")
        _print_remediation_footer()
        return 1

    ok_ea, msg_ea = _run_engine_a_staged(repo_root, record_alert=False)
    if not ok_ea:
        sys.stderr.write(msg_ea + "\n")
        _print_remediation_footer()
        return 1

    ok_gl, msg_gl = _run_gitleaks("git", repo_root, staged=True)
    if not ok_gl:
        sys.stderr.write(msg_gl + "\n")
        _print_remediation_footer()
        return 1

    print("[pre-commit-guard] PASS (identity + Engine A + gitleaks --staged cleared).")
    return 0


def cmd_audit_tracked(args: argparse.Namespace) -> int:
    raw_repo = (getattr(args, "repo", "") or getattr(args, "repo_path", "") or "").strip()
    start_dir = Path(raw_repo).resolve() if raw_repo else Path.cwd().resolve()
    repo_root = _get_git_toplevel(start_dir)
    if repo_root is None:
        sys.stderr.write(f"[audit-tracked] Not inside a Git repository: {start_dir}\n")
        return 1
    try:
        sg = _load_secret_guard_pkg()
    except Exception as exc:
        sys.stderr.write(f"[audit-tracked] git_secret_guard_pkg import failed: {exc}\n")
        return 1

    ok, findings, err = sg.scan_tracked_repo(repo_root, max_findings=args.max_findings)
    if err:
        sys.stderr.write(f"[audit-tracked] Scan failed: {err}\n")
        return 1

    if args.json:
        payload = {
            "repo": str(repo_root),
            "clean": ok,
            "finding_count": len(findings),
            "findings": [f.to_dict() for f in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if ok else 1

    print(f"=== Tracked Working-Tree Secret Audit: {repo_root} ===")
    if ok:
        print("  [PASS] 0 secret or forbidden-path findings across tracked files.")
        return 0
    print(f"  [FAIL] Detected {len(findings)} finding(s) (masked):")
    print(sg.format_findings(findings, max_show=args.max_findings))
    return 1


def cmd_scan(args: argparse.Namespace) -> int:
    target = Path(args.repo_path).resolve()
    if not target.exists():
        sys.stderr.write(f"[gscan] Target path does not exist: {target}\n")
        return 1

    repo_root = _get_git_toplevel(target) if target.is_dir() else None
    results: list[tuple[str, bool, str]] = []

    if repo_root is not None:
        policy = _load_identity_policy()
        id_issues = _check_effective_git_config_identity(repo_root, policy)
        id_issues.extend(_inspect_commit_log_identity(repo_root, ["--all"], policy))
        if id_issues:
            results.append(("Identity (config + git log --all)", False, "; ".join(id_issues[:5])))
        else:
            results.append(("Identity (config + git log --all)", True, "100% noreply & policy compliant"))

        ok_ea_staged, msg_ea_staged = _run_engine_a_staged(repo_root, record_alert=False)
        results.append(("Engine A (staged secrets)", ok_ea_staged, msg_ea_staged))

        ok_gl_git, msg_gl_git = _run_gitleaks("git", repo_root)
        results.append(("Gitleaks (git history)", ok_gl_git, "0 leaks" if ok_gl_git else msg_gl_git))

        ok_gl_dir, msg_gl_dir = _run_gitleaks("dir", target)
        results.append(("Gitleaks (working tree)", ok_gl_dir, "0 leaks" if ok_gl_dir else msg_gl_dir))

        ok_th_git, msg_th_git = _run_trufflehog_git(repo_root)
        results.append(("TruffleHog (git history)", ok_th_git, msg_th_git))

        if args.deep:
            ok_th_fs, msg_th_fs = _run_trufflehog_filesystem(target)
            results.append(("TruffleHog (filesystem --deep)", ok_th_fs, msg_th_fs))
            ms = _load_multi_scanner_pkg()
            if ms is not None:
                results.extend(ms.run_all_extra_deep_scanners(target))

        ok_aud, msg_aud = _run_repo_public_audit(repo_root)
        results.append(("Repo Public Audit", ok_aud, msg_aud))
    else:
        ok_gl_dir, msg_gl_dir = _run_gitleaks("dir", target)
        results.append(("Gitleaks (directory)", ok_gl_dir, "0 leaks" if ok_gl_dir else msg_gl_dir))

        ok_th_fs, msg_th_fs = _run_trufflehog_filesystem(target)
        results.append(("TruffleHog (filesystem)", ok_th_fs, msg_th_fs))

        if args.deep:
            ms = _load_multi_scanner_pkg()
            if ms is not None:
                results.extend(ms.run_all_extra_deep_scanners(target))

    all_ok = all(ok for _, ok, _ in results)
    print(f"=== gscan Security Audit: {target} ===")
    for name, ok, detail in results:
        status_tag = "PASS" if ok else "FAIL"
        first_line = detail.splitlines()[0] if detail else ""
        print(f"  [{status_tag}] {name:<34} | {first_line}")
        if not ok and len(detail.splitlines()) > 1:
            for extra in detail.splitlines()[1:15]:
                print(f"         {extra}")
    print(f"=== VERDICT: {'PASS' if all_ok else 'FAIL'} ===")
    return 0 if all_ok else 1


def _collect_status_data() -> dict[str, Any]:
    gl_bin = _resolve_binary("gitleaks")
    th_bin = _resolve_binary("trufflehog")
    gl_ver = _run_cmd([str(gl_bin), "version"], timeout=15).stdout.strip() if gl_bin else ""
    th_res = _run_cmd([str(th_bin), "--version"], timeout=15) if th_bin else CmdResult(1, "", "")
    th_ver = (th_res.stdout.strip() or th_res.stderr.strip()) if th_bin else ""

    g_name = _git_config_get("user.name", global_only=True)
    g_email = _git_config_get("user.email", global_only=True)
    g_hooks = _git_config_get("core.hooksPath", global_only=True)

    gl_cfg = _gitleaks_config_path()
    gl_vault_cfg = _gitleaks_vault_config_path()
    policy = _load_identity_policy()
    hooks_dir = Path(g_hooks) if g_hooks else (_git_config_dir() / "hooks")

    engine_a_ok = False
    engine_a_detectors = 0
    try:
        sg = _load_secret_guard_pkg()
        engine_a_detectors = len(sg.SECRET_PATTERNS)
        engine_a_ok = engine_a_detectors >= 15
    except Exception:
        engine_a_ok = False

    hook_info: dict[str, dict[str, Any]] = {}
    all_hooks_ok = True
    for hname in EXPECTED_HOOKS:
        hpath = hooks_dir / hname
        exists = hpath.is_file()
        lf_only = False
        if exists:
            raw = hpath.read_bytes()
            lf_only = (b"\r\n" not in raw) and (not raw.startswith(b"\xef\xbb\xbf"))
        else:
            all_hooks_ok = False
        if exists and not lf_only:
            all_hooks_ok = False
        hook_info[hname] = {
            "exists": exists,
            "lf_only": lf_only,
            "sha12": _sha12(hpath),
        }

    id_issues = _validate_identity_pair(g_name, g_email, "global git config", policy)
    healthy = bool(
        gl_bin
        and th_bin
        and gl_cfg.is_file()
        and engine_a_ok
        and policy.loaded_from_file
        and g_hooks
        and all_hooks_ok
        and not id_issues
    )

    extra_scanners: dict[str, dict[str, str]] = {}
    ms = _load_multi_scanner_pkg()
    if ms is not None:
        try:
            extra_scanners = ms.get_extra_scanners_status()
        except Exception:
            extra_scanners = {}

    return {
        "healthy": healthy,
        "gitleaks": {
            "path": str(gl_bin) if gl_bin else "",
            "version": gl_ver,
            "sha12": _sha12(gl_bin) if gl_bin else "",
        },
        "trufflehog": {
            "path": str(th_bin) if th_bin else "",
            "version": th_ver,
            "sha12": _sha12(th_bin) if th_bin else "",
        },
        "extra_scanners": extra_scanners,
        "global_git": {
            "user_name": g_name,
            "user_email": g_email,
            "core_hooksPath": g_hooks,
            "identity_ok": not id_issues,
            "identity_issues": id_issues,
        },
        "configs": {
            "gitleaks_personal_toml": {
                "path": str(gl_cfg),
                "exists": gl_cfg.is_file(),
                "sha12": _sha12(gl_cfg),
            },
            "gitleaks_vault_secrets_toml": {
                "path": str(gl_vault_cfg),
                "exists": gl_vault_cfg.is_file(),
                "sha12": _sha12(gl_vault_cfg),
            },
            "secret_guard_engine_a": {
                "available": engine_a_ok,
                "detectors": engine_a_detectors,
            },
            "identity_policy_json": {
                "path": str(policy.policy_path),
                "exists": policy.loaded_from_file,
                "sha12": _sha12(policy.policy_path),
                "allowed_names_count": len(policy.allowed_names),
                "banned_names_count": len(policy.banned_names),
                "require_noreply_email": policy.require_noreply_email,
            },
        },
        "hooks_dir": str(hooks_dir),
        "hooks": hook_info,
        "vault_root_detected": find_vault_root() is not None,
    }


def cmd_status(args: argparse.Namespace) -> int:
    data = _collect_status_data()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if data["healthy"] else 1

    print("=== Global Git Security Gate Status ===")
    gl = data["gitleaks"]
    th = data["trufflehog"]
    gg = data["global_git"]
    cf = data["configs"]
    print(f"  gitleaks       : {gl['version'] or 'MISSING'} | sha12={gl['sha12'] or '-'} | {gl['path']}")
    print(f"  trufflehog     : {th['version'] or 'MISSING'} | sha12={th['sha12'] or '-'} | {th['path']}")
    for sname, smeta in (data.get("extra_scanners") or {}).items():
        avail = smeta.get("available") == "true"
        ver_s = smeta.get("version") or ("OK" if avail else "NOT INSTALLED")
        print(f"  {sname:<15}: {ver_s} | {smeta.get('path') or '-'}")
    print(f"  git user.name  : {gg['user_name'] or 'UNSET'}")
    print(f"  git user.email : {gg['user_email'] or 'UNSET'} (policy_ok={gg['identity_ok']})")
    print(f"  core.hooksPath : {gg['core_hooksPath'] or 'UNSET'}")
    glc = cf["gitleaks_personal_toml"]
    glv = cf["gitleaks_vault_secrets_toml"]
    ea = cf["secret_guard_engine_a"]
    ipc = cf["identity_policy_json"]
    print(f"  gitleaks.toml  : exists={glc['exists']} | sha12={glc['sha12'] or '-'} | {glc['path']}")
    print(f"  vault-sec.toml : exists={glv['exists']} | sha12={glv['sha12'] or '-'} | {glv['path']}")
    print(f"  engine-a guard : available={ea['available']} | detectors={ea['detectors']}")
    print(
        f"  identity.json  : exists={ipc['exists']} | sha12={ipc['sha12'] or '-'} | "
        f"noreply={ipc['require_noreply_email']} allowed={ipc['allowed_names_count']} banned={ipc['banned_names_count']}"
    )
    print(f"  hooks dir      : {data['hooks_dir']}")
    for hname, hmeta in data["hooks"].items():
        print(f"    - {hname:<14}: exists={hmeta['exists']} lf_only={hmeta['lf_only']} sha12={hmeta['sha12'] or '-'}")
    print(f"  vault anchor   : detected={data['vault_root_detected']}")
    print(f"=== OVERALL HEALTH: {'OK' if data['healthy'] else 'DEGRADED'} ===")
    return 0 if data["healthy"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Global Git Pre-Push / Pre-Commit / Manual Security Gate (Gitleaks + TruffleHog + Identity Policy)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_push = sub.add_parser("pre-push", help="Run 5-layer pre-push security gate (invoked by global Git hook).")
    p_push.add_argument("remote_name", help="Remote name passed by Git pre-push hook.")
    p_push.add_argument("remote_url", help="Remote URL passed by Git pre-push hook.")
    p_push.add_argument("--repo", default="", help="Optional repository path override (defaults to current working dir).")

    p_commit = sub.add_parser("pre-commit", help="Run pre-commit identity + staged gitleaks gate.")
    p_commit.add_argument("--repo", default="", help="Optional repository path override (defaults to current working dir).")

    p_scan = sub.add_parser("scan", help="Run full manual security scan (identity, gitleaks, trufflehog, repo audit).")
    p_scan.add_argument("repo_path", nargs="?", default=".", help="Target repository or directory path (default: '.').")
    p_scan.add_argument("--deep", action="store_true", help="Also run TruffleHog filesystem scan across working tree.")

    p_status = sub.add_parser("status", help="Inspect health of Gitleaks, TruffleHog, global Git config, and hooks.")
    p_status.add_argument("--json", action="store_true", help="Emit status report as JSON.")

    p_audit = sub.add_parser("audit-tracked", help="Scan currently Git-tracked files on disk for secrets (read-only).")
    p_audit.add_argument("repo_path", nargs="?", default="", help="Optional repository path (default: current working dir).")
    p_audit.add_argument("--repo", default="", help="Optional repository path override (defaults to repo_path or current working dir).")
    p_audit.add_argument("--max-findings", type=int, default=200, help="Maximum findings to report (default: 200).")
    p_audit.add_argument("--json", action="store_true", help="Emit audit report as JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = build_parser().parse_args(argv)
    if args.cmd == "pre-push":
        return cmd_pre_push(args)
    if args.cmd == "pre-commit":
        return cmd_pre_commit(args)
    if args.cmd == "scan":
        return cmd_scan(args)
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "audit-tracked":
        return cmd_audit_tracked(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
