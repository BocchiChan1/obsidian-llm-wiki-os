# -*- coding: utf-8 -*-
"""
file_id: "pyd62890cd"
@{912.vein} — Block Cursor/Grok from implementing the thing the user just rejected.

Korean `아니라 X` / `말고 X` / `하지 마` is extracted from herdr-share user lines.
Cursor: `.cursor/hooks.json` preToolUse (Write/StrReplace/Shell).
CLI: `python ,.py.intent.constraint-gate.py check --path FILE`
     `python ,.py.intent.constraint-gate.py extract`
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    import os as _fid_os
    _env_r = _fid_os.environ.get("OBSIDIAN_VAULT_ROOT", "").strip() or _fid_os.environ.get("VAULT_ROOT", "").strip()
    def _is_vr(_p):
        return _p.is_dir() and (
            (_p / "VAULT.md").is_file()
            or (_p / "space.md").is_file()
            or ((_p / "900.maintenance").is_dir() and (_p / ".obsidian").is_dir())  # file-id-bootstrap
            or ((_p / "AGENTS.md").is_file() and (_p / "900.maintenance").is_dir())  # file-id-bootstrap
        )
    _v = (
        _fid_Path(_env_r)
        if _env_r and (_is_vr(_fid_Path(_env_r)) or (_fid_Path(_env_r) / "900.maintenance").is_dir())  # file-id-bootstrap
        else next(
            (p for p in _fid_Path(__file__).resolve().parents if _is_vr(p)),
            _fid_Path(__file__).resolve().parents[4],
        )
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


def _detect_vault_root() -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            ep = Path(raw)
            if _is_vault_root(ep) or (ep / "900.maintenance").is_dir():  # file-id-bootstrap
                return ep
    return next(
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


VAULT = _detect_vault_root()
# [[930.agent]] - AI 작업공간
HERDR_DIR = VAULT / _fid_rel("h9e3r4d1v7", fallback="900.maintenance/930.agent/931.session/931-001.multi-cli")
STATE = HERDR_DIR / ",.herdr.intent-constraints.json"
SHARE = {
    "cursor": HERDR_DIR / ",.herdr.share.cursor.md",
    "grok": HERDR_DIR / ",.herdr.share.grok.md",
}

USER_LINE = re.compile(
    r"(?:^|\n)[ \t]*→[ \t]+(.+?)(?=\n[ \t]*→|\n```|\Z)",
    re.S,
)
HARNESS_NOISE = re.compile(
    r"\[harness:|constraint-gate|Request failed \(402\)|usage balance exhausted|Grok Build usage",
    re.I,
)
BEFORE_NOT = re.compile(
    r"(.{0,80}?)(?:하는게|하는 게|로 하는게|로 하는 게)?\s*아니라",
    re.S,
)
MALGO = re.compile(r"말고\s+(.+?)(?:로|에|를|을|,|\.|$)", re.S)

FORBID_MAP = (
    (("api", "서버", "fastapi", "http", "uvicorn", "8765"), (
        "fastapi", "uvicorn", "local.api.server", "local.api.bat",
        ":8765", "127.0.0.1:8765", "create_app(", "uvicorn.run",
    )),
    (("대시보드", "dashboard"), ("dashboard",)),
    (("채팅기록", "가로채", "chat log", "cli-ingest"), (
        "ingest_chat_logs", "cli-ingest.py",
    )),
)

# Always-on: rejected product paths + CLI chat intercept.
HARD_DENY_TOKENS = (
    "ingest_chat_logs",
    "cli-ingest.py",
    "fastapi",
    "uvicorn",
    ":8765",
    "127.0.0.1:8765",
    "create_app(",
    "uvicorn.run",
    "unpin-tabs",
    "unpin-ui",
    "unpin_tabs",
    "unpin_ui",
)
HARD_DENY_SKIP_PATH = (
    "intent.constraint-gate",
    "cursor-blunders",
    "corskill.cli.agents-md",
    "vault.agents-map",
    "yaml.vault.agents-map",
    "herdr.cursor-loop",
    "skills/loop",
    "skill.code-freshness",
    "grok.md",
    "vault.md",
    "space.md",
    "agents.md",
    "claude.md",
    "gemini.md",
    "codex.md",
    "cursor.md",
    "opencode.md",
)

OSS_NAMES = ("letitloop", "loopd", "agentsge", "loop-guard", "loop_guard")
OSS_INSTALL_RE = re.compile(
    r"(?:pip(?:3)?|uv|poetry|npm|pnpm|yarn|bun)\s+(?:install|add|i)\b[^\n]*"
    r"(?:letitloop|loopd|agentsge|loop-guard|loop_guard)"
    r"|git\s+clone[^\n]*(?:letitloop|loopd|agentsge|loop-guard)"
    r"|914\.data[/\\][^/\n]*(?:letitloop|loopd|agentsge|loop-guard)",
    re.I,
)
L1_AGENTS = (
    _fid_rel("7axvmt6wzn", fallback="000.Inbox"),
    _fid_rel("dttqnjmvhe", fallback="100.Atlas"),
    _fid_rel("mtaxz5crmo", fallback="200.Docket"),
    _fid_rel("sybellfmak", fallback="300.Field"),
    _fid_rel("ibfhlxj8se", fallback="400.Archive"),
    _fid_name("zxysyas47h", fallback="480.Publish"),
    _fid_rel("q0xak1fez2", fallback="900.maintenance"),  # file-id-bootstrap
)


def vault_root() -> Path:
    for key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT", "CURSOR_PROJECT_DIR", "CLAUDE_PROJECT_DIR"):
        raw = os.environ.get(key, "").strip()
        if raw and (_is_vault_root(Path(raw)) or (Path(raw) / "900.maintenance").is_dir()):  # file-id-bootstrap
            return Path(raw)
    return VAULT


def _share_user_texts() -> list[str]:
    out: list[str] = []
    root = vault_root()
    for name, rel in SHARE.items():
        path = root / rel.relative_to(VAULT)
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found = [x.strip() for x in USER_LINE.findall(text) if x.strip() and not HARNESS_NOISE.search(x)]
        if found:
            out.append(found[-1])
        # last 2k of fence often has the live composer
        tail = text[-2500:]
        if tail not in out and not HARNESS_NOISE.search(tail):
            out.append(tail)
    return out


def extract_constraints(texts: list[str] | None = None) -> dict:
    blobs = texts if texts is not None else _share_user_texts()
    forbidden: list[str] = []
    quotes: list[str] = []
    for blob in blobs:
        if HARNESS_NOISE.search(blob):
            continue
        compact = re.sub(r"\s+", " ", blob)
        if len(compact) > 40:
            quotes.append(compact[:400])
        for m in BEFORE_NOT.finditer(blob):
            clause = m.group(1).lower()
            for keys, tokens in FORBID_MAP:
                if any(k in clause for k in keys):
                    forbidden.extend(tokens)
        for m in MALGO.finditer(blob):
            clause = m.group(1).lower()
            for keys, tokens in FORBID_MAP:
                if any(k in clause for k in keys):
                    forbidden.extend(tokens)
        low = blob.lower()
        if "아니라" in blob and any(k in low for k in ("api", "서버", "fastapi")):
            forbidden.extend(FORBID_MAP[0][1])
        if re.search(r"하지\s*마|하지마|금지", blob):
            if any(k in low for k in ("api", "서버", "fastapi")):
                forbidden.extend(FORBID_MAP[0][1])
    # unique preserve order
    seen: set[str] = set()
    uniq = []
    for tok in forbidden:
        if tok not in seen:
            seen.add(tok)
            uniq.append(tok)
    for tok in HARD_DENY_TOKENS:
        if tok not in uniq:
            uniq.append(tok)
    payload = {
        "updated": datetime.now().isoformat(timespec="seconds"),
        "forbidden": uniq,
        "quotes": quotes[-4:],
    }
    state = vault_root() / STATE.relative_to(VAULT)
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_state() -> dict:
    path = vault_root() / STATE.relative_to(VAULT)
    if not path.is_file():
        return extract_constraints()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return extract_constraints()


def _haystack(path: str, content: str, command: str) -> str:
    return " ".join([path or "", content or "", command or ""]).lower()


ALLOW_SUBSTR = (
    "intent.constraint-gate",
    "cursor-blunders",
    "hooks.json",
    "intent-constraint-gate.cmd",
    "share-transcripts",
    "corskill.cli.agents-md",
    "vault.agents-map",
    "herdr.cursor-loop",
    "skill.code-freshness",
    "grok.md",
    "vault.md",
    "space.md",
    "agents.md",
    "claude.md",
    "gemini.md",
    "codex.md",
    "cursor.md",
    "opencode.md",
)


def _oss_install_hit(path: str, content: str, command: str) -> str | None:
    hay = "\n".join([path or "", content or "", command or ""])
    if OSS_INSTALL_RE.search(hay):
        return "forbidden-oss-install"
    low_path = (path or "").replace("\\", "/").lower()
    if "914.data" in low_path and any(tok in low_path for tok in OSS_NAMES):
        return "914.data-forbidden-oss"
    return None


def _agents_md_contract(path: str, content: str) -> str | None:
    if not content:
        return None
    norm = (path or "").replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return None
    base = parts[-1]
    name = "/".join(parts[-2:]) if len(parts) >= 2 else parts[-1]
    root_name = vault_root().name
    if base in ("VAULT.md", "space.md") and (
        len(parts) == 1 or (root_name and norm.endswith(f"/{root_name}/{base}"))
    ):
        if "### 0. Load map" not in content or "vault.agents-map.py" not in content:
            return "root-vault-md-load-map"
        return None
    if not norm.endswith("AGENTS.md"):
        return None
    if name == "AGENTS.md" or (root_name and norm.endswith(f"/{root_name}/AGENTS.md")):
        if "### 0. Load map" not in content or "vault.agents-map.py" not in content:
            return "root-agents-md-load-map"
        return None
    folder = parts[-2] if len(parts) >= 2 else ""
    if folder not in L1_AGENTS:
        return None
    if "### 1. Do" not in content or "### 2. Don't" not in content:
        return "l1-agents-md-do-dont"
    if len(content.splitlines()) > 80:
        return "l1-agents-md-too-long"
    return None


def _chat_intercept_hit(path: str, content: str, command: str) -> str | None:
    low_path = (path or "").replace("\\", "/").lower()
    if (
        # [[932.temporary-tools]] - 작업 계획서 (tasks)
        "940.llm-wiki/932.temporary-tools/" in low_path
        and not low_path.endswith("932.temporary-tools.md")
        # [[932.temporary-tools]] - 작업 계획서 (tasks)
        and not low_path.endswith("932.temporary-tools/932.temporary-tools.md")
    ):
        return "932.temporary-tools"
    if any(tok in low_path for tok in HARD_DENY_SKIP_PATH):
        return None
    hay = _haystack(path, content, command)
    if "cli-ingest" in low_path:
        return "cli-ingest"
    for tok in HARD_DENY_TOKENS:
        if tok.lower() in hay:
            return tok
    return None


def _is_skill_or_baking(path: str) -> bool:
    low = (path or "").replace("\\", "/").lower()
    if any(tok in low for tok in ("921-300.corskill", "921-500.utrskill", "921-800.ruskill", "921-900.log", "921-900.logs", "blunders", "mistake")):
        return False
    # [[921.skill]] - 스킬 프롬프트
    return ("/" + _fid_name("vxfigvmar0", fallback="921.skill") + "/") in low or ("/" + _fid_name("bakingfldr", fallback="922.baking") + "/") in low


def _code_freshness_hit(path: str) -> str | None:
    if not _is_skill_or_baking(path):
        return None
    low = (path or "").replace("\\", "/").lower()
    if "skill.code-freshness" in low or "intent.constraint-gate" in low:
        return None
    target = Path(path)
    if not target.is_absolute():
        target = vault_root() / path
    if not target.is_file():
        return None
    script = Path(__file__).with_name(",.py.skill.code-freshness.py")
    if not script.is_file():
        return None
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(script), "check-path", "--path", str(target), "--assume-now"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            cwd=str(vault_root()),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        return None
    if proc.returncode == 0:
        return None
    blob = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    try:
        data = json.loads(proc.stdout or "{}")
        pairs = data.get("pairs") or []
        if not pairs:
            return None
        head = "; ".join(f"{r.get('status')} {r.get('code')}" for r in pairs[:4])
    except json.JSONDecodeError:
        head = blob[-400:]
    return (
        "constraint-gate DENY: skill/baking is newer than linked py/bat/json. "
        "Edit the code this turn. Skill-only is Fail. "
        f"hits=[{head}]"
    )


def _tag_guard_hit(path: str, content: str) -> str | None:
    low = (path or "").replace("\\", "/").lower()
    if not low.endswith(".md") or not content:
        return None
    script = Path(__file__).with_name(",.py.yaml.tag-lint.py")
    if not script.is_file():
        return None
    try:
        from importlib.util import spec_from_file_location, module_from_spec
        spec = spec_from_file_location("tag_lint", script)
        if spec and spec.loader:
            mod = module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            clean_content = re.sub(r"[\x80-\x9f]", "", content)
            errs = mod.validate_markdown_text(clean_content, path)
            if errs:
                bullets = "; ".join(errs)
                return (
                    "constraint-gate DENY: YAML 태그 규칙 위반 (SSOT: ,.ruskill.yaml.vault.prop.tags.double.md). "
                    f"hits=[{bullets}]. 태그는 파일당 최대 1~2개이며 이중태그/폴더명 복제/game/ prefix 금지."
                )
    except Exception:
        pass
    return None



def _mistake_index_guard_hit(path: str, content: str, command: str) -> str | None:
    script = Path(__file__).with_name(",.py.memory.mistake-index-guard.py")
    if not script.is_file():
        return None
    try:
        from importlib.util import module_from_spec, spec_from_file_location
        spec = spec_from_file_location("mistake_index_guard_cg", script)
        if spec and spec.loader:
            mod = module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            return mod.check_tool_violation(path=path, content=content, command=command)
    except Exception:
        pass
    return None


# --- TIER_0 physical guard for Cursor tools (2026-12-04, P2 coverage matrix rec #4) -------------------
# Additive only: nothing below weakens the OSS / agents-md / chat-intercept / forbidden-token checks.
# Bypass: user-set env VAULT_USER_CONSENT_DELETE=1 on the hook process (same switch as safety-governor).
_TIER0_SPINE = ("vault", "space", "agents", "claude", "codex", "cursor", "gemini", "grok", "opencode", "instruction")
_TIER0_SPINE_RE = re.compile(r"([^\s\"'=,;()<>|&]*?)\b(" + "|".join(_TIER0_SPINE) + r")\.md\b")
_Z_LOGS = _fid_name("5tewnjdbnu", fallback="939.logs")
_Z_TASK = _fid_name("z1ryouqrtj", fallback="410.Library")
_Z_UNIV = _fid_name("qlz39uerzy", fallback="481.deliverables")
_TIER0_ZONES = (
    (_Z_LOGS, re.compile(re.escape(_Z_LOGS))),
    (_Z_TASK, re.compile(re.escape(_Z_TASK))),
    (_Z_UNIV, re.compile(re.escape(_Z_UNIV))),
    ("*.annot.json", re.compile(r"\.annot\.json")),
    (".obsidian plugin list", re.compile(r"(?:community|core)-plugins\.json")),
)
_SHELL_DELETE_RE = re.compile(
    r"(?<![\w.-])(?:rm|del|erase|rd|rmdir|remove-item|unlink|rimraf)(?![\w-])|git\s+(?:rm|clean)\b",
    re.IGNORECASE,
)
_PY_DELETE_RE = re.compile(
    r"shutil\.rmtree|\brmtree\(|os\.(?:remove|unlink|rmdir|removedirs)\(|\.unlink\(|send2trash", re.IGNORECASE
)
_SHELL_WRITE_RE = re.compile(
    r"(?<![\w.-])(?:set-content|add-content|out-file|clear-content|tee-object|tee)(?![\w-])", re.IGNORECASE
)
_PY_WRITE_RE = re.compile(r"write_text\(|write_bytes\(|open\([^)]*['\"][wax+]", re.IGNORECASE)


def _tier0_norm(text: str) -> str:
    return re.sub(r"/+", "/", (text or "").replace("\\", "/")).lower()


def _tier0_spine_hit(text: str) -> bool:
    """True when text names a ROOT spine file (bare `AGENTS.md`, `./AGENTS.md`, `<VAULT_ROOT>/AGENTS.md`), not an L1 AGENTS.md."""
    v_norm = _tier0_norm(str(vault_root())).rstrip("/") + "/"
    v_name = (vault_root().name or "").lower() + "/"
    for m in _TIER0_SPINE_RE.finditer(text):
        prefix = m.group(1)
        if prefix in ("", "./") or (v_norm != "/" and prefix.endswith(v_norm)) or (v_name != "/" and prefix == v_name):
            return True
    return False


def _tier0_zone(text: str) -> str | None:
    low = _tier0_norm(text)
    for label, rx in _TIER0_ZONES:
        if rx.search(low):
            return label
    if _tier0_spine_hit(low):
        return "root-spine"
    return None


def _tier0_path_zone(path: str) -> str | None:
    """Zone for a concrete tool path (not free text): spine only when the file sits directly in the vault root."""
    npath = _tier0_norm(path)
    if npath.endswith(".annot.json"):
        return "*.annot.json"
    if npath.endswith((".obsidian/community-plugins.json", ".obsidian/core-plugins.json")):
        return ".obsidian plugin list"
    if f"/{_Z_TASK}/" in npath or npath.startswith(f"{_Z_TASK}/"):
        return _Z_TASK
    if f"/{_Z_UNIV}/" in npath or npath.startswith(f"{_Z_UNIV}/"):
        return _Z_UNIV
    base = npath.rsplit("/", 1)[-1]
    if base.endswith(".md") and base[:-3] in _TIER0_SPINE:
        parent = npath.rsplit("/", 1)[0] if "/" in npath else ""
        if parent in ("", _tier0_norm(str(vault_root()))):
            return "root-spine"
    return None


def _tier0_deny(zone: str, how: str) -> str:
    return (
        f"constraint-gate DENY: TIER_0 protected zone `{zone}` ({how}). "
        "No agent may delete/wipe/directly write this without explicit user consent. "
        f"{_Z_LOGS} = GUARDIAN (use ,.py.memory.harness.py auto-capture / harness). "
        "User consent switch: VAULT_USER_CONSENT_DELETE=1 on the hook process."
    )


def _tier0_is_wipe(path: str, content: str) -> bool:
    if (content or "").strip():
        return False
    try:
        return Path(path).is_file() and Path(path).stat().st_size > 0
    except OSError:
        return False


def _tier0_path_hit(path: str, content: str, tool: str) -> str | None:
    tool_l = (tool or "").lower()
    if f"{_Z_LOGS}/" in _tier0_norm(path) and tool_l not in ("read", "readfile"):
        return _tier0_deny(_Z_LOGS, "direct write")
    zone = _tier0_path_zone(path)
    if not zone:
        return None
    if tool_l == "delete":
        return _tier0_deny(zone, "delete")
    if tool_l in ("write", "writefile") and _tier0_is_wipe(path, content):
        return _tier0_deny(zone, "Write with empty content wipes the file")
    return None


def _tier0_sub_hit(sub: str) -> str | None:
    zone = _tier0_zone(sub)
    if not zone:
        return None
    if _SHELL_DELETE_RE.search(sub):
        return _tier0_deny(zone, "shell delete")
    low = _tier0_norm(sub)
    if _Z_LOGS in low and (_SHELL_WRITE_RE.search(sub) or re.search(r">>?\s*[\"']?[^\s\"'|&;]*" + re.escape(_Z_LOGS), low)):
        return _tier0_deny(_Z_LOGS, "shell write")
    return None


def _tier0_line_hit(line: str) -> str | None:
    zone = _tier0_zone(line)
    if not zone:
        return None
    if _PY_DELETE_RE.search(line):
        return _tier0_deny(zone, "python delete call")
    if _PY_WRITE_RE.search(line) and _Z_LOGS in _tier0_norm(line):
        return _tier0_deny(_Z_LOGS, "python write call")
    for sub in line.split(";"):
        hit = _tier0_sub_hit(sub)
        if hit:
            return hit
    return None


def _tier0_command_hit(command: str) -> str | None:
    for line in re.split(r"&&|\|\||\||\r?\n", command):
        hit = _tier0_line_hit(line) if line.strip() else None
        if hit:
            return hit
    return None


def _tier0_hit(path: str, content: str, command: str, tool: str = "") -> str | None:
    if os.environ.get("VAULT_USER_CONSENT_DELETE") == "1":
        return None
    if path and not command:
        hit = _tier0_path_hit(path, content, tool)
        if hit:
            return hit
    return _tier0_command_hit(command) if command else None


def violation(state: dict, path: str = "", content: str = "", command: str = "", tool: str = "") -> str | None:
    tier0 = _tier0_hit(path, content, command, tool)
    if tier0:
        return tier0
    mig_hit = _mistake_index_guard_hit(path, content, command)
    if mig_hit:
        return mig_hit
    tag_hit = _tag_guard_hit(path, content)
    if tag_hit:
        return tag_hit
    quote = (state.get("quotes") or ["(no quote)"])[-1]
    oss = _oss_install_hit(path, content, command)
    if oss:
        return (
            "constraint-gate DENY: 4-element OSS is banned. "
            f"hits=[{oss}]. Use ,.py.vault.agents-map.py + /loop prove + "
            "existing sync.cli / verify-loop / constraint-gate. "
            "Do not pip/git install letitloop, loopd, agentsge, loop-guard."
        )
    agents_hit = _agents_md_contract(path, content)
    if agents_hit:
        return (
            "constraint-gate DENY: AGENTS.md contract. "
            f"hits=[{agents_hit}]. Keep root §0 Load map + L1 Do/Don't (≤80 lines). "
            "SSOT: ,.yaml.vault.agents-map.yaml"
        )
    fresh = _code_freshness_hit(path)
    if fresh:
        return fresh
    hard = _chat_intercept_hit(path, content, command)
    if hard == "932.temporary-tools":
        return (
            "constraint-gate DENY: in-vault 932.temporary-tools is retired. "
            "Do not Write helper .py there. Use python -c or 912-001.py."
        )
    if hard:
        return (
            "constraint-gate DENY: Cursor CLI chat intercept is blocked. "
            f"hits=[{hard}]. last user: {quote[:240]} "
            "herdr-share dump stays; do not ingest CLI chat transcripts."
        )
    forbidden = state.get("forbidden") or []
    if not forbidden:
        return None
    low_path = (path or "").replace("\\", "/").lower()
    if any(tok in low_path for tok in ALLOW_SUBSTR):
        return None
    hay = _haystack(path, content, command)
    hits = [tok for tok in forbidden if tok.lower() in hay]
    if not hits:
        return None
    return (
        "constraint-gate DENY: user rejected this path. "
        f"hits={hits}. last user: {quote[:240]} "
        "Use in-vault local CLI modules, not rejected HTTP/API server or cli-ingest."
    )


def check_path(path: str, content: str = "", command: str = "", tool: str = "") -> int:
    state = load_state()
    msg = violation(state, path, content, command, tool=tool)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "forbidden": state.get("forbidden")}, ensure_ascii=False))
    return 0


def handle_hook(payload: dict) -> dict:
    if payload.get("hook_event_name") or payload.get("event"):
        pass
    tool = str(payload.get("tool_name") or "")
    if tool not in {"Write", "write", "StrReplace", "str_replace", "search_replace", "Shell", "Bash", "run_terminal_command", "Delete"}:
        event = str(payload.get("hook_event_name") or payload.get("event") or "")
        if event and event not in {"preToolUse"}:
            return {}
        if tool and tool not in {
            "Write", "WriteFile", "StrReplace", "SearchReplace", "Shell", "Bash", "Delete",
        }:
            return {}
    inp = payload.get("tool_input") or {}
    path = str(inp.get("path") or inp.get("file_path") or inp.get("target_file") or "")
    content = str(inp.get("contents") or inp.get("new_string") or inp.get("content") or "")
    if path.lower().endswith(".md") and "old_string" in inp and "new_string" in inp and Path(path).is_file():
        try:
            cur_txt = Path(path).read_text(encoding="utf-8", errors="replace")
            content = cur_txt.replace(str(inp["old_string"]), str(inp["new_string"]), 1)
        except Exception:
            pass
    command = str(inp.get("command") or "")
    extract_constraints()
    state = load_state()
    msg = violation(state, path, content, command, tool=tool)
    if not msg:
        return {}
    return {
        "permission": "deny",
        "user_message": msg,
        "agent_message": msg,
    }


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "extract":
        print(json.dumps(extract_constraints(), ensure_ascii=False, indent=2))
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        path = ""
        content = ""
        command = ""
        tool = ""
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == "--path" and i + 1 < len(args):
                path = args[i + 1]
                i += 2
                continue
            if args[i] == "--content" and i + 1 < len(args):
                content = args[i + 1]
                i += 2
                continue
            if args[i] == "--command" and i + 1 < len(args):
                command = args[i + 1]
                i += 2
                continue
            if args[i] == "--tool" and i + 1 < len(args):
                tool = args[i + 1]
                i += 2
                continue
            i += 1
        if path and Path(path).is_file() and not content and tool.lower() not in ("write", "writefile", "delete"):
            content = Path(path).read_text(encoding="utf-8", errors="replace")[:8000]
        return check_path(path, content, command, tool)
    # hook mode: stdin JSON
    raw = sys.stdin.buffer.read()
    if not raw.strip():
        print("{}")
        return 0
    try:
        payload = json.loads(raw.decode("utf-8-sig"))
    except json.JSONDecodeError:
        print("{}")
        return 0
    out = handle_hook(payload)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
