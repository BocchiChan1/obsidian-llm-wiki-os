#!/usr/bin/env python3
"""
,.code-harness.yaml-frontmatter-layout.py — Audit and normalize YAML frontmatter key order and relation caps.
"""
# @spec-list:start
# - plane: guard
# - archetype: gate
# - mechanics: query, command
# - resource: vault-md
# - binding: obsidian
# - effect: effect/fs-read, effect/fs-write
# - contract: cli-argparse, json-report, anchor-vault-root, utf8-lf
# @spec-list:end

from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

_ATOMIC_REPLACE_RETRIES = 6
_FM_CLOSE_RE = re.compile(r"(?m)^---[ \t]*$")


def _write_text_atomic(
    path: Path | str,
    content: str,
    *,
    encoding: str = "utf-8",
    newline: str = "\n",
) -> None:
    """Atomically write UTF-8 text via same-dir PID+TID+ns temp file with Windows PermissionError retry."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.parent / f".{target.name}.tmp.{os.getpid()}.{threading.get_ident()}.{time.time_ns()}"
    try:
        with open(tmp_path, "w", encoding=encoding, newline=newline) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        for attempt in range(_ATOMIC_REPLACE_RETRIES):
            try:
                os.replace(tmp_path, target)
                return
            except PermissionError:
                if attempt == _ATOMIC_REPLACE_RETRIES - 1:
                    raise
                time.sleep(0.02 * (attempt + 1))
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _resolve_vault_root_universal(anchor_file: Path, fallback_depth: int) -> Path:
    for env_key in ("OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"):
        env_val = os.environ.get(env_key, "").strip()
        if env_val:
            ep = Path(env_val).expanduser()
            if ep.is_dir():
                return ep.resolve()
    for cand in anchor_file.resolve().parents:
        if (cand / "VAULT.md").is_file() or (cand / "space.md").is_file() or (cand / "900.maintenance").is_dir():
            return cand.resolve()
    parents = list(anchor_file.resolve().parents)
    return parents[min(fallback_depth, len(parents) - 1)]


def _load_fid_resolver_mod():
    import importlib.util as _fid_iu
    import sys as _fid_sys
    from pathlib import Path as _fid_Path

    if "hrn_folder_resolver" in _fid_sys.modules:
        return _fid_sys.modules["hrn_folder_resolver"]
    _v = _resolve_vault_root_universal(_fid_Path(__file__), 3)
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



VAULT = _resolve_vault_root_universal(Path(__file__), 3)
# [[921-800.ruskill]] - SSOT 규칙
RULE_ROOT = VAULT / _fid_rel("rusk1llfd7", fallback="900.maintenance/920.prompt/921.skill/921-800.ruskill")
# [[920.prompt]] - 프롬프트
SKILL_ROOT = VAULT / _fid_rel("vxfigvmar0", fallback="900.maintenance/920.prompt/921.skill")
CSKILL_ROOT = SKILL_ROOT / "921-000.cskill"
# [[920.prompt]] - 프롬프트
BAKING_ROOT = VAULT / _fid_rel("bakingfldr", fallback="900.maintenance/920.prompt/922.baking")
# [[911.test]] - 테스트 스테이징 및 리포트
TEST_DIR = VAULT / _fid_rel("wgw68p7akm", fallback="900.maintenance/910.codey/911.test")
# [[930.agent]] - AI 작업공간
LOG_DIR = VAULT / _fid_rel("5tewnjdbnu", fallback="900.maintenance/930.agent/939.logs")

SKIP_DIRS = {
    ".git",
    ".obsidian",
    ".trash",
    ".grok",
    ".makemd",
    ".smart-env",
    ".syncthing",
    "__pycache__",
    "917.vendor",
    _fid_name("fncb0becba", fallback="919.logs"),
    "931.tools",
    "999.log",
}

BASE_ORDER = ["title", "aliases", "file_id", "type", "ai_model", "lang", "calender", "created_date", "modified_date"]
ORDER_WITHOUT_CODE = BASE_ORDER + ["rule_id", "skill_id", "ids_outlink"]
ORDER_WITH_CODE = BASE_ORDER + ["rule_id", "skill_id", "code_id", "ids_outlink"]
RELATION_KEYS = {"code_id", "rule_id", "skill_id"}
ENSURE_LIST_KEYS = {"ids_outlink"}
SKILL_ENSURE_LIST_KEYS = {"ids_outlink"}
DROP_KEYS_BY_KIND = {
    "rule": {"sources"},
    "skill_no_code": set(),
    "skill_with_code": set(),
    "cskill": set(),
    "baking": set(),
}
KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:")


@dataclass
class LayoutIssue:
    code: str
    severity: str
    path: str
    detail: str


def rel(path: Path | str) -> str:
    try:
        return Path(path).resolve().relative_to(VAULT).as_posix()
    except (OSError, ValueError):
        return str(path).replace("\\", "/")


def _is_fm_delimiter_line(line: str) -> bool:
    """True only for a column-0 YAML frontmatter delimiter (`---` + optional trailing spaces/tabs)."""
    return line.rstrip(" \t\r") == "---"


def clean_frontmatter_boundaries(text: str) -> str:
    has_bom = text.startswith("\ufeff")
    if has_bom:
        text = text[1:]

    lines = text.splitlines()
    if not lines or not _is_fm_delimiter_line(lines[0]):
        return ("\ufeff" if has_bom else "") + text

    idx = 1
    while idx < len(lines) and _is_fm_delimiter_line(lines[idx]):
        idx += 1

    closing_idx = -1
    for i in range(idx, len(lines)):
        if _is_fm_delimiter_line(lines[i]):
            closing_idx = i
            break

    if closing_idx == -1:
        if idx >= 2:
            # Valid empty frontmatter (`---\n---\n<body>`) — preserve closing delimiter intact
            new_lines = ["---", "---", *lines[idx:]]
            cleaned = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
            return ("\ufeff" if has_bom else "") + cleaned
        cleaned = "\n".join(["---", *lines[idx:]]) + ("\n" if text.endswith("\n") else "")
        return ("\ufeff" if has_bom else "") + cleaned

    end_idx = closing_idx + 1
    while end_idx < len(lines) and _is_fm_delimiter_line(lines[end_idx]):
        end_idx += 1

    frontmatter_content = lines[idx:closing_idx]
    body_content = lines[end_idx:]

    new_lines = ["---", *frontmatter_content, "---", *body_content]
    cleaned = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
    return ("\ufeff" if has_bom else "") + cleaned

def split_frontmatter(text: str) -> tuple[str | None, str]:
    text = clean_frontmatter_boundaries(text)
    text = text.removeprefix("\ufeff")
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return None, text
    match = _FM_CLOSE_RE.search(text, 4)
    if match is None:
        return None, text
    return text[4 : match.start()].removesuffix("\n"), text[match.end() :]


def iter_md_files(root: Path) -> list[Path]:
    found: list[Path] = []
    if not root.exists():
        return found
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in files:
            if name.endswith(".md"):
                found.append(Path(current) / name)
    return sorted(found)


def _is_under_dir(path: Path, root: Path) -> bool:
    try:
        p_parts = tuple(s.lower() for s in path.resolve().parts)
        r_parts = tuple(s.lower() for s in root.resolve().parts)
        return len(p_parts) >= len(r_parts) and p_parts[: len(r_parts)] == r_parts
    except OSError:
        return False


def target_kind(path: Path) -> str | None:
    if _is_under_dir(path, RULE_ROOT):
        return "rule"
    if (
        _is_under_dir(path, CSKILL_ROOT)
        or (_is_under_dir(path, SKILL_ROOT) and any("921-000.cskill" in part.lower() for part in path.parts))
    ) and path.name.lower().startswith(",.cskill"):
        return "cskill"
    if _is_under_dir(path, BAKING_ROOT) and path.name.lower().startswith(",.baking"):
        return "baking"
    if _is_under_dir(path, SKILL_ROOT):
        for part in path.parts:
            part_low = part.lower()
            if "921-100.txskill" in part_low or "921-300.corskill" in part_low:
                return "skill_no_code"
            if (
                "921-200.taskill" in part_low
                or "921-400.wfskill" in part_low
                or "921-500.utrskill" in part_low
            ):
                return "skill_with_code"
        return "skill_no_code"
    return None


def split_blocks(frontmatter: str) -> tuple[dict[str, list[str]], list[list[str]], list[str]]:
    lines = frontmatter.splitlines()
    blocks: dict[str, list[str]] = {}
    duplicates: list[list[str]] = []
    preamble: list[str] = []
    i = 0
    while i < len(lines):
        match = KEY_RE.match(lines[i])
        if not match:
            preamble.append(lines[i])
            i += 1
            continue
        key = match.group(1)
        start = i
        i += 1
        while i < len(lines) and not KEY_RE.match(lines[i]):
            i += 1
        block = lines[start:i]
        if key in blocks:
            duplicates.append(block)
        else:
            blocks[key] = block
    return blocks, duplicates, preamble


def list_items(block: list[str]) -> list[list[str]]:
    if not block:
        return []
    if block[0].strip().endswith("[]"):
        return []
    items: list[list[str]] = []
    current: list[str] | None = None
    for line in block[1:]:
        if re.match(r"^\s*-\s+", line):
            if current is not None:
                items.append(current)
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        items.append(current)
    return items


def truncate_list_block(block: list[str], max_items: int) -> list[str]:
    if max_items <= 0:
        return block
    match = KEY_RE.match(block[0]) if block else None
    if not match:
        return block
    key = match.group(1)
    items = list_items(block)
    if not items or len(items) <= max_items:
        return block
    out = [f"{key}:"]
    for item in items[:max_items]:
        out.extend(item)
    return out


def default_block(key: str) -> list[str]:
    return [f"{key}: []"]


def normalize_frontmatter(frontmatter: str, kind: str, max_id_items: int) -> tuple[str, list[str]]:
    blocks, duplicates, preamble = split_blocks(frontmatter)
    if kind in ("rule", "skill_no_code"):
        order = ORDER_WITHOUT_CODE
        ensure_keys = ENSURE_LIST_KEYS
    elif kind in ("cskill", "skill_with_code", "baking"):
        order = ORDER_WITH_CODE
        ensure_keys = SKILL_ENSURE_LIST_KEYS
    else:
        order = ORDER_WITHOUT_CODE
        ensure_keys = ENSURE_LIST_KEYS
    changed_reasons: list[str] = []

    for key in DROP_KEYS_BY_KIND.get(kind, set()):
        if key in blocks:
            del blocks[key]
            changed_reasons.append(f"{key}_removed")

    normalized: list[str] = []
    if preamble:
        normalized.extend(preamble)
        changed_reasons.append("preamble_preserved")

    used: set[str] = set()
    for key in order:
        block = blocks.get(key) or (default_block(key) if key in ensure_keys else None)
        if block is None:
            continue
        if key in RELATION_KEYS:
            old_len = len(block)
            block = truncate_list_block(block, max_id_items)
            if len(block) != old_len:
                changed_reasons.append(f"{key}_capped")
        normalized.extend(block)
        used.add(key)

    for key, block in blocks.items():
        if key in used:
            continue
        normalized.extend(block)
        used.add(key)
    if duplicates:
        changed_reasons.append("duplicate_keys_removed")

    new_frontmatter = "\n".join(normalized).rstrip()
    if new_frontmatter != frontmatter.rstrip():
        changed_reasons.append("field_order")
    return new_frontmatter, sorted(set(changed_reasons))


def process_paths(paths: list[Path], apply: bool, max_id_items: int) -> dict:
    issues: list[LayoutIssue] = []
    changed: list[dict] = []
    scanned = 0
    for path in paths:
        kind = target_kind(path)
        if kind is None:
            continue
        scanned += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        frontmatter, body = split_frontmatter(text)
        if frontmatter is None:
            issues.append(LayoutIssue("frontmatter_missing", "warn", rel(path), "frontmatter block is missing"))
            continue
        _blocks, duplicates, _preamble = split_blocks(frontmatter)
        if duplicates:
            for dup_block in duplicates:
                m_dup = KEY_RE.match(dup_block[0]) if dup_block else None
                dup_key = m_dup.group(1) if m_dup else "<unknown>"
                issues.append(
                    LayoutIssue(
                        "duplicate_yaml_key",
                        "error",
                        rel(path),
                        f"duplicate top-level YAML key: {dup_key}",
                    )
                )
            continue
        new_frontmatter, reasons = normalize_frontmatter(frontmatter, kind, max_id_items)
        if not reasons:
            continue
        new_text = "---\n" + new_frontmatter + "\n---" + body
        if apply and new_text != text.replace("\r\n", "\n"):
            _write_text_atomic(path, new_text)
        changed.append({"path": rel(path), "kind": kind, "reasons": reasons})
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "ok": not any(item.severity == "error" for item in issues),
            "errors": sum(1 for item in issues if item.severity == "error"),
            "warnings": sum(1 for item in issues if item.severity == "warn"),
            "scanned": scanned,
            "changed": len(changed),
            "applied": apply,
            "max_id_items": max_id_items,
        },
        "changed": changed,
        "issues": [asdict(item) for item in issues],
    }


def write_report(payload: dict) -> dict[str, str]:
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    json_path = TEST_DIR / ",.test.yaml-frontmatter-layout.latest.json"
    md_path = TEST_DIR / ",.test.yaml-frontmatter-layout.latest.md"
    _write_text_atomic(json_path, json.dumps(payload, ensure_ascii=False, indent=2))
    summary = payload["summary"]
    lines = [
        "---",
        'title: ",.test.yaml-frontmatter-layout.latest"',
        "type:",
        '  - "test"',
        f"calender: {datetime.now().strftime('%Y-%m-%d')}",
        f"created_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        f"modified_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        "---",
        "",
        "### 0. Summary",
        "",
        f"- ok: {summary['ok']}",
        f"- errors: {summary['errors']}",
        f"- warnings: {summary['warnings']}",
        f"- scanned: {summary['scanned']}",
        f"- changed: {summary['changed']}",
        f"- applied: {summary['applied']}",
        f"- max_id_items: {summary['max_id_items']}",
        "",
        "### 1. Changed",
        "",
    ]
    for row in payload["changed"][:120]:
        lines.append(f"- [[{Path(row['path']).stem}]]: {', '.join(row['reasons'])}")
    if not payload["changed"]:
        lines.append("- none")
    _write_text_atomic(md_path, "\n".join(lines) + "\n")
    return {"json": rel(json_path), "md": rel(md_path)}


def write_log(payload: dict, phase: str) -> str:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d.%H%M%S")
    safe_phase = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in phase).strip("-") or "latest"
    path = LOG_DIR / f",.log.codex.{stamp}.yaml-frontmatter-layout.{safe_phase}.md"
    summary = payload["summary"]
    lines = [
        "---",
        f'title: ",.log.codex.{stamp}.yaml-frontmatter-layout.{safe_phase}"',
        "type:",
        '  - "test"',
        f"calender: {datetime.now().strftime('%Y-%m-%d')}",
        f"created_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        f"modified_date: {datetime.now().strftime('%Y-%m-%dT%H:%M')}",
        "---",
        "",
        "### 0. Summary",
        "",
        "- tool: [[,.code-harness.yaml-frontmatter-layout.py]]",
        f"- scanned: {summary['scanned']}",
        f"- changed: {summary['changed']}",
        f"- applied: {summary['applied']}",
        f"- max_id_items: {summary['max_id_items']}",
        "",
        "### 1. Issues",
        "",
    ]
    for item in payload["issues"][:80]:
        lines.append(f"- {item['severity']} {item['code']} [[{Path(item['path']).stem}]]: {item['detail']}")
    if not payload["issues"]:
        lines.append("- none")
    _write_text_atomic(path, "\n".join(lines) + "\n")
    return rel(path)


def run_self_test() -> dict:
    sample = """title: x
rule_id:
  - a
  - b
  - c
  - d
aliases:
  - y
file_id: z
calender: 2026-05-14
created_date: 2026-05-14T00:00
modified_date: 2026-05-14T00:00
lang: "en"
type:
  - rule
sources:
  - '[[legacy]]'"""
    normalized, reasons = normalize_frontmatter(sample, "rule", 3)
    cskill_norm, _ = normalize_frontmatter('title: "c"\ncode_id:\n  - "abc1234567"\n', "skill_no_code", 3)
    _dup_blocks, dup_list, _ = split_blocks('title: "a"\ntitle: "b"\n')
    fm_inline, body_inline = split_frontmatter("---\ntitle: \"a\"\nnote: |\n  ---foo\nkey: b\n---\nbody\n")
    fm_indented, body_indented = split_frontmatter("---\ntitle: \"a\"\nnote: |\n  ---\n  still scalar\nkey: b\n---\n\nbody\n")
    fm_empty, body_empty = split_frontmatter("---\n---\nbody\n")
    cases = [
        ("title_first", normalized.splitlines()[0] == "title: x"),
        ("type_before_created_date", normalized.index("type:") < normalized.index("created_date:")),
        ("lang_after_type_before_calender", normalized.index("type:") < normalized.index("lang:") < normalized.index("calender:")),
        ("retired_keys_not_inserted", "heading_id:" not in normalized and "skill_id:" not in normalized and "code_id:" not in normalized),
        ("rule_id_capped", "  - c" in normalized and "  - d" not in normalized),
        ("ids_outlink_inserted", "ids_outlink: []" in normalized),
        ("sources_removed", "sources:" not in normalized),
        ("code_id_preserved_on_skill", "code_id:" in cskill_norm),
        ("target_kind_case_insensitive", target_kind(SKILL_ROOT / "921-500.Utrskill" / ",.utrskill.demo.md") == "skill_with_code" and target_kind(SKILL_ROOT / "921-000.Cskill" / ",.cskill.demo.md") == "cskill"),
        ("duplicate_key_detected", len(dup_list) == 1),
        ("reasons_present", bool(reasons)),
        ("split_fm_ignores_inline_dashes", fm_inline is not None and "key: b" in fm_inline and body_inline == "\nbody\n"),
        ("split_fm_ignores_indented_block_dashes", fm_indented is not None and "key: b" in fm_indented and body_indented == "\n\nbody\n"),
        ("split_fm_preserves_empty_frontmatter", fm_empty == "" and body_empty == "\nbody\n"),
    ]
    failed = sum(1 for _name, ok in cases if not ok)
    return {"ok": failed == 0, "failed": failed, "cases": [{"name": name, "ok": ok} for name, ok in cases]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize rule/skill YAML frontmatter order and cap relation ID lists.")
    parser.add_argument("--root", choices=["both", "rule", "skill", "cskill", "baking"], default="both")
    parser.add_argument("--path", action="append", default=[])
    parser.add_argument("--max-id-items", type=int, default=3)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--write-log", action="store_true")
    parser.add_argument("--phase", default="latest")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        payload = run_self_test()
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            for row in payload["cases"]:
                print(f"{'PASS' if row['ok'] else 'FAIL'} {row['name']}")
            print(f"{len(payload['cases']) - payload['failed']}/{len(payload['cases'])} passed")
        return 0 if payload["ok"] else 1

    if args.path:
        paths = [Path(p if Path(p).is_absolute() else VAULT / p).resolve() for p in args.path]
    else:
        paths = []
        if args.root in {"both", "rule"}:
            paths.extend(iter_md_files(RULE_ROOT))
        if args.root in {"both", "skill"}:
            paths.extend(iter_md_files(SKILL_ROOT))
        if args.root in {"both", "baking"}:
            paths.extend(iter_md_files(BAKING_ROOT))
        if args.root == "cskill":
            paths.extend(path for path in iter_md_files(CSKILL_ROOT) if path.name.startswith(",.cskill"))
    payload = process_paths(paths, args.apply, args.max_id_items)
    if args.write_report:
        payload["reports"] = write_report(payload)
    if args.write_log:
        payload["log"] = write_log(payload, args.phase)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        summary = payload["summary"]
        print(
            f"ok={summary['ok']} errors={summary['errors']} warnings={summary['warnings']} "
            f"scanned={summary['scanned']} changed={summary['changed']} applied={summary['applied']} "
            f"max_id_items={summary['max_id_items']}"
        )
        if payload.get("reports"):
            print(f"report={payload['reports']['md']}")
        if payload.get("log"):
            print(f"log={payload['log']}")
    return 0 if payload["summary"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
