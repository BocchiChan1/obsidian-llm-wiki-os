"""
file_id: "eaiafgh5sb"
,.py.yaml.strict-validator.py — vault 전체 .md 파일의 yaml frontmatter 엄격 검증.

기능:
  - PyYAML 로 frontmatter 파싱 시도
  - 실패 시 파일·줄·에러메시지 보고
  - 추가 lint: 닫히지 않은 [[ , 떠다니는 ]] , 비어있는 키, 중복 키, 태그 규칙 위반 (SSOT: ,.ruskill.yaml.vault.prop.tags.double)

사용법:
  python ,.py.yaml.strict-validator.py            # 전체 보고
  python ,.py.yaml.strict-validator.py --json     # 머신 가독 출력
  python ,.py.yaml.strict-validator.py --path 900.maintenance/920.prompt/921.skill/921-800.ruskill  # 특정 경로만
"""
import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

for _stream_name in ("stdout", "stderr"):
    _stream = getattr(sys, _stream_name, None)
    if _stream is not None and hasattr(_stream, "reconfigure"):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            _stream.reconfigure(encoding="utf-8", errors="replace")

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
    _v = _resolve_vault_root_universal(_fid_Path(__file__), 4)
    _fr_p = _v / "900.maintenance" / "910.codey" / "915.code-harness" / ",.code-harness.folder-resolver.py"  # file-id-bootstrap
    _sp = _fid_iu.spec_from_file_location("hrn_folder_resolver", _fr_p)
    if _sp is None or _sp.loader is None:
        raise RuntimeError("folder-resolver spec missing")
    _m = _fid_iu.module_from_spec(_sp)
    _fid_sys.modules[_sp.name] = _m
    _sp.loader.exec_module(_m)
    return _m


def _fid_name(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().folder_name_by_id(fid, fallback=fallback, vault=vault)


VAULT = _resolve_vault_root_universal(Path(__file__), 4)
EXCLUDE = {".obsidian", ".git", ".claude", ".smart-env", "node_modules", ".node_modules",
           "__pycache__", _fid_name("fncb0becba", fallback="919.logs"), _fid_name("5tewnjdbnu", fallback="939.logs"), "memory-npz", "onnx", "lance", ".syncthing", ".extracted",
           ".trash", ".grok", ".makemd", ".vscode", "vault_chunks.lance",
           "490.logs", "914-006.ops-audit", "github_raw", "_bundled", ".scratch", "scratch",
           "917.vendor", "audit-wt",
           # templater 파일은 yaml 안 `<% ... %>` 표현 합법 — PyYAML 파싱 실패는 false-positive
           "914-001.templater"}

# templater 파일명 패턴 — 위 EXCLUDE 디렉토리 밖에 templater 가 있어도 skip
TEMPLATER_FILENAME_RE = re.compile(r"^,\.tmpl\.")

_TAG_LINT_LOADED = False
_TAG_LINT_MOD = None


def _get_tag_lint_mod():
    global _TAG_LINT_LOADED, _TAG_LINT_MOD
    if _TAG_LINT_LOADED:
        return _TAG_LINT_MOD
    _TAG_LINT_LOADED = True
    try:
        from importlib.util import module_from_spec, spec_from_file_location
        tag_lint_script = Path(__file__).with_name(",.py.yaml.tag-lint.py")
        if tag_lint_script.is_file():
            spec = spec_from_file_location("tag_lint", tag_lint_script)
            if spec and spec.loader:
                mod = module_from_spec(spec)
                spec.loader.exec_module(mod)
                _TAG_LINT_MOD = mod
    except (ImportError, OSError, RuntimeError, AttributeError, SyntaxError, ValueError):
        _TAG_LINT_MOD = None
    return _TAG_LINT_MOD


_FM_OPEN_RE = re.compile(r"^\ufeff?---[ \t]*(?:\r?\n|\Z)")
_FM_LEADING_WS_RE = re.compile(r"^\ufeff?(?:[ \t]*\r?\n)+---[ \t]*(?:\r?\n|\Z)")
_FM_EMPTY_RE = re.compile(r"^\ufeff?---[ \t]*\r?\n---[ \t]*(?:\r?\n|\Z)")
_FM_FULL_RE = re.compile(r"^\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_FM_DOT_CLOSE_RE = re.compile(r"^\ufeff?---[ \t]*\r?\n(.*?)\r?\n\.\.\.[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_INV_UNICODE_RE = re.compile(r"[\u200b\u200c\u200d\u202a-\u202e\ufeff]")
_FULLWIDTH_COLON_KEY_RE = re.compile(r"^[ \t]*[A-Za-z0-9_.-]+\uff1a")
_ANCHOR_MERGE_RE = re.compile(r"(?:^|[\s:\[,])([&*][A-Za-z0-9_-]+|<<[ \t]*:)")
_SMART_QUOTE_VAL_RE = re.compile(r"^[ \t]*(?:[A-Za-z0-9_.-]+[ \t]*:|-[ \t]+)[ \t]*[\u201c\u201d\u2018\u2019]")
_DEPRECATED_MD_KEYS = frozenset({"category", "form", "info", "spaced-repetition", "tag"})
_STRING_NO_BOOL_KEYS = ("title", "file_id")
_EMBEDDED_SPEC_RE = re.compile(
    r"<!--\s*(skill_spec|rule_spec|baking_spec):start\s*-->\s*```ya?ml[ \t]*\r?\n(.*?)\r?\n```[ \t]*\r?\n?\s*<!--\s*\1:end\s*-->",
    re.DOTALL,
)
_NUMERIC_FLOW_LIST_RE = re.compile(r"^\s*-?\d+(?:\.\d+)?(?:\s*,\s*-?\d+(?:\.\d+)?)*\s*$")
_DUP_LOADER_CACHE = None
ALL_YAML_EXTS = (".md", ".yaml", ".yml", ".base", ".mdc")


def _get_dup_check_loader(yaml_mod):
    global _DUP_LOADER_CACHE
    if _DUP_LOADER_CACHE is not None:
        return _DUP_LOADER_CACHE

    base_loader = getattr(yaml_mod, "CSafeLoader", yaml_mod.SafeLoader)

    class DupCheckSafeLoader(base_loader):
        pass

    def _construct_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            try:
                is_dup = key in mapping
            except TypeError as exc:
                raise yaml_mod.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"unhashable key: {key!r}",
                    key_node.start_mark,
                ) from exc
            if is_dup:
                raise yaml_mod.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"duplicate_yaml_key: {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    DupCheckSafeLoader.add_constructor(
        yaml_mod.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        _construct_mapping,
    )
    _DUP_LOADER_CACHE = DupCheckSafeLoader
    return _DUP_LOADER_CACHE


def _parse_yaml_strict(
    yaml_text,
    *,
    multi_doc: bool = False,
    line_offset: int = 0,
    label: str = "",
    require_mapping: bool = False,
):
    errors = []
    parsed_obj = None
    try:
        import yaml as _yaml
    except ImportError:
        return [("yaml_module_missing", 0, "PyYAML not installed")], None
    loader = _get_dup_check_loader(_yaml)
    try:
        if multi_doc:
            parsed_obj = list(_yaml.load_all(yaml_text, Loader=loader))
        else:
            parsed_obj = _yaml.load(yaml_text, Loader=loader)
            if require_mapping and parsed_obj is not None and not isinstance(parsed_obj, dict):
                detail = f"expected YAML mapping, got {type(parsed_obj).__name__}"
                errors.append(("frontmatter_not_mapping", line_offset + 1, f"[{label}] {detail}" if label else detail))
    except _yaml.YAMLError as e:
        mark_line = getattr(getattr(e, "problem_mark", None), "line", -1)
        line_no = (mark_line + 1 + line_offset) if mark_line >= 0 else (line_offset or 0)
        msg = str(e)
        code = "duplicate_yaml_key" if "duplicate_yaml_key:" in msg else "yaml_parse_error"
        detail = f"[{label}] {msg}" if label else msg
        errors.append((code, line_no, detail[:200]))
    return errors, parsed_obj


def _strip_quoted_for_anchor_scan(line: str) -> str:
    """Blank out single/double quoted substrings and inline comments so anchors inside strings don't trigger."""
    out = []
    in_dq = False
    in_sq = False
    esc = False
    for idx, ch in enumerate(line):
        if in_dq:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_dq = False
        elif in_sq:
            if ch == "'":
                in_sq = False
        else:
            if ch == "#" and (idx == 0 or line[idx - 1] in (" ", "\t")):
                break
            if ch == '"':
                in_dq = True
            elif ch == "'":
                in_sq = True
            else:
                out.append(ch)
    return "".join(out)


def extract_yaml(text):
    if _FM_EMPTY_RE.match(text):
        return ""
    m = _FM_FULL_RE.match(text)
    if not m:
        return None
    return m.group(1)


def custom_lint(yaml_text):
    """PyYAML 외 추가 vault 규칙 검증."""
    issues = []
    block_indent = None
    for i, line in enumerate(yaml_text.splitlines(), 1):
        stripped = line.strip()
        if block_indent is not None:
            if not stripped:
                continue
            cur_indent = len(line) - len(line.lstrip(" "))
            if cur_indent > block_indent:
                continue
            block_indent = None
        if re.match(r"^\s*(?:-\s+)?[A-Za-z0-9_.-]+\s*:\s*[|>][+-]?\d*\s*(?:#.*)?$", line):
            block_indent = len(line) - len(line.lstrip(" "))
            continue
        if not stripped or stripped.startswith("#"):
            continue
        # Invisible Unicode / NBSP indentation / fullwidth colon / smart quotes / YAML anchors
        if _INV_UNICODE_RE.search(line):
            issues.append((i, "invisible_unicode_yaml", stripped))
        if line.startswith("\u00a0") or re.match(r"^[ \t]*\u00a0", line):
            issues.append((i, "nbsp_indent_yaml", stripped))
        if _FULLWIDTH_COLON_KEY_RE.match(line):
            issues.append((i, "fullwidth_colon_key", stripped))
        if _SMART_QUOTE_VAL_RE.match(line):
            issues.append((i, "smart_quote_yaml", stripped))
        unquoted_line = _strip_quoted_for_anchor_scan(line)
        if _ANCHOR_MERGE_RE.search(unquoted_line):
            issues.append((i, "yaml_anchor_alias_forbidden", stripped))
        # unquoted wikilink: `key: [[foo]]` or `- [[foo]]` (PyYAML parses as nested list [['foo']])
        m_uw = re.match(
            r'^\s*(?:[A-Za-z0-9_.-]+\s*:\s*|-\s+)\[\[(?![\s"\'\[])([^\[\]"\r\n]+)\]\](?:\s*(?:#.*)?)?$',
            line,
        )
        if m_uw and not _NUMERIC_FLOW_LIST_RE.match(m_uw.group(1)):
            issues.append((i, "unquoted_wikilink", stripped))
        # unbalanced wikilink: [[ without ]] on same line (single-value key)
        if re.search(r':\s*"?\[\[[^\]]*$', line) and "]]" not in line:
            issues.append((i, "unbalanced_wikilink_open", stripped))
        # dangling ]] without [[ on same line
        if "]]" in line and "[[" not in line and not re.match(r"^\s*-\s+", line):
            issues.append((i, "dangling_wikilink_close", stripped))
        # value with embedded quote breaking yaml: e.g., '"foo"bar"'.
        # Ignore valid YAML flow lists/maps (`key: ["a"]`, `key: {"a": "b"}`) and inline comments (`key: "v" # c`).
        m_dq = re.match(r'^\s*(?:-\s+)?[A-Za-z0-9_.-]+\s*:\s*"(?:\\.|[^"\\])*"(.*)$', line)
        if m_dq is None:
            m_dq = re.match(r'^\s*-\s+"(?:\\.|[^"\\])*"(.*)$', line)
        if m_dq is not None:
            tail = m_dq.group(1)
            if tail and not re.match(r"^\s*(?:#.*)?$", tail):
                issues.append((i, "embedded_quote", stripped))
    return issues


def validate_embedded_specs(text):
    errors = []
    for m in _EMBEDDED_SPEC_RE.finditer(text):
        spec_kind = m.group(1)
        spec_yaml = m.group(2)
        base_line = text[: m.start(2)].count("\n")
        spec_errs, _ = _parse_yaml_strict(
            spec_yaml, multi_doc=False, line_offset=base_line, label=spec_kind, require_mapping=True
        )
        errors.extend(spec_errs)
    return errors


def _validate_md_semantics(parsed, norm_path_low):
    """Semantic checks on parsed Markdown frontmatter dict."""
    errs = []
    if not isinstance(parsed, dict):
        return errs
    is_agent_cfg = "/.agents/" in norm_path_low or "/.cursor/" in norm_path_low
    if not is_agent_cfg:
        for dk in sorted(_DEPRECATED_MD_KEYS):
            if dk in parsed:
                errs.append(("deprecated_yaml_key", 0, f"deprecated/forbidden key '{dk}' in frontmatter"))
    for sk in _STRING_NO_BOOL_KEYS:
        if isinstance(parsed.get(sk), bool):
            errs.append(("yaml_bool_coercion_trap", 0, f"key '{sk}' parsed as bool ({parsed[sk]!r}); wrap in double quotes"))
    for lk in ("aliases", "tags", "ids_outlink"):
        lv = parsed.get(lk)
        if isinstance(lv, list) and any(isinstance(x, bool) for x in lv):
            errs.append(("yaml_bool_coercion_trap", 0, f"key '{lk}' contains boolean item (unquoted yes/no/on/off)"))
    outs = parsed.get("ids_outlink")
    if isinstance(outs, list):
        fid_low = str(parsed.get("file_id") or "").strip().lower()
        for item in outs:
            if isinstance(item, str):
                if "[[" in item or "]]" in item:
                    errs.append(("bracketed_ids_outlink", 0, f"ids_outlink entry must be bare file_id, not wikilink: {item!r}"))
                elif fid_low and item.strip().lower() == fid_low:
                    errs.append(("self_loop_ids_outlink", 0, f"ids_outlink references own file_id {fid_low!r}"))
    return errs


def validate(p):
    try:
        raw_bytes = Path(p).read_bytes()
        text = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [("read_error", 0, str(e))]
    errors = []
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append(("utf8_bom", 1, "UTF-8 BOM is forbidden (use pure UTF-8 LF)"))
    if "\r" in text and "\r\n" not in text:
        errors.append(("bare_cr_line_ending", 1, "Bare CR (\\r) line endings detected; normalize to LF (\\n)"))

    yaml_text = extract_yaml(text)
    if yaml_text is None:
        if _FM_DOT_CLOSE_RE.match(text):
            errors.append(("dot_frontmatter_closer", 1, "Frontmatter closed with '...' instead of Obsidian '---'"))
            return errors
        if _FM_OPEN_RE.match(text):
            errors.append(("unclosed_frontmatter", 1, "Frontmatter starts with '---' without a closing column-0 '---'"))
            return errors
        if _FM_LEADING_WS_RE.match(text):
            errors.append(("leading_before_frontmatter", 1, "Blank line or whitespace precedes opening '---' frontmatter"))
            return errors
        return errors  # no frontmatter — 무시

    parsed = None
    if yaml_text.strip():
        parse_errs, parsed = _parse_yaml_strict(yaml_text, multi_doc=False, require_mapping=True)
        errors.extend(parse_errs)

    # custom lint
    for line_no, code, snippet in custom_lint(yaml_text):
        errors.append((code, line_no, snippet[:150]))

    norm_low = "/" + str(p).replace("\\", "/").lower().lstrip("/")
    errors.extend(_validate_md_semantics(parsed, norm_low))

    # tag lint (SSOT: ,.ruskill.yaml.vault.prop.tags.double.md) — FAIL-CLOSED & reuse parsed dict (no double YAML parse!)
    try:
        mod = _get_tag_lint_mod()
        if mod is not None:
            if isinstance(parsed, dict):
                tag_errs = []
                if "tag" in parsed:
                    tag_errs.append("singular_tag_key: Obsidian 'tag:' singular key is forbidden; use canonical plural 'tags:' list")
                    tag_errs.extend(mod.validate_tags(parsed.get("tag"), parsed, str(p)))
                if parsed.get("tags") is not None:
                    tag_errs.extend(mod.validate_tags(parsed.get("tags"), parsed, str(p)))
            else:
                tag_errs = mod.validate_markdown_text(text, str(p))
            for terr in tag_errs:
                errors.append(("tag_rule_violation", 0, terr))
    except Exception as exc:
        errors.append(("tag_lint_internal_error", 0, f"{type(exc).__name__}: {exc}"[:160]))

    return errors


def validate_any(p):
    """Validate .md (frontmatter + embedded spec blocks), .mdc, .yaml, .yml, and .base files."""
    p = Path(p)
    ext = p.suffix.lower()
    if ext == ".md":
        errs = validate(p)
        with contextlib.suppress(OSError, UnicodeDecodeError):
            text = p.read_text(encoding="utf-8")
            errs.extend(validate_embedded_specs(text))
        return errs
    try:
        raw_bytes = p.read_bytes()
        text = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [("read_error", 0, str(e))]
    errs = []
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errs.append(("utf8_bom", 1, "UTF-8 BOM is forbidden (use pure UTF-8 LF)"))
    if "\r" in text and "\r\n" not in text:
        errs.append(("bare_cr_line_ending", 1, "Bare CR (\\r) line endings detected; normalize to LF (\\n)"))
    if ext == ".mdc":
        yaml_text = extract_yaml(text)
        if yaml_text is None:
            if _FM_DOT_CLOSE_RE.match(text):
                errs.append(("dot_frontmatter_closer", 1, "Frontmatter closed with '...' instead of '---'"))
                return errs
            if _FM_OPEN_RE.match(text):
                errs.append(("unclosed_frontmatter", 1, "Frontmatter starts with '---' without a closing column-0 '---'"))
                return errs
            if _FM_LEADING_WS_RE.match(text):
                errs.append(("leading_before_frontmatter", 1, "Blank line or whitespace precedes opening '---'"))
                return errs
            return errs
        if yaml_text.strip():
            p_errs, _ = _parse_yaml_strict(yaml_text, multi_doc=False, require_mapping=True)
            errs.extend(p_errs)
        for line_no, code, snippet in custom_lint(yaml_text):
            errs.append((code, line_no, snippet[:150]))
        return errs
    if ext in (".yaml", ".yml", ".base"):
        clean = text.removeprefix("\ufeff")
        if not clean.strip():
            return errs
        p_errs, _ = _parse_yaml_strict(clean, multi_doc=(ext != ".base"), require_mapping=(ext == ".base"))
        errs.extend(p_errs)
        if ext == ".base":
            for lineno, line in enumerate(clean.splitlines(), 1):
                if re.match(r"^\s*imageAspectRatio\s*:\s*\d+:\d+\s*(?:#.*)?$", line):
                    errs.append(("base_sexagesimal_ratio", lineno, line.strip()[:120]))
                if _INV_UNICODE_RE.search(line):
                    errs.append(("invisible_unicode_yaml", lineno, line.strip()[:120]))
        return errs
    return errs


def iter_md(scan_root, *, all_types: bool = False):
    exts = ALL_YAML_EXTS if all_types else (".md",)
    if scan_root.is_file():
        if scan_root.suffix.lower() in exts and not TEMPLATER_FILENAME_RE.match(scan_root.name):
            yield scan_root
        return
    exclude_low = {d.lower() for d in EXCLUDE}
    allow_dot_roots = {".cursor", ".agents"} if all_types else set()
    for root, dirs, files in os.walk(scan_root):
        dirs[:] = [
            d for d in dirs
            if d.lower() not in exclude_low and (not d.startswith(".") or d.lower() in allow_dot_roots)
        ]
        for f in files:
            if not f.lower().endswith(exts):
                continue
            if TEMPLATER_FILENAME_RE.match(f):
                continue
            yield Path(root) / f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--path", default=None)
    ap.add_argument("--all-types", action="store_true", help="Also validate .yaml, .yml, .base, .mdc, and embedded spec blocks")
    ap.add_argument("--check-refs", action="store_true", help="Also audit vault-wide duplicate file_ids across scanned .md files")
    ap.add_argument("--strict-exit", action="store_true", help="Return exit code 1 when validation errors exist")
    args = ap.parse_args()

    scan_root = Path(args.path) if (args.path and Path(args.path).is_absolute()) else (VAULT / args.path if args.path else VAULT)
    if not scan_root.exists():
        print(f"[ERROR] scan_root not found: {scan_root}", file=sys.stderr)
        return 2
    report = {}
    fid_owners: dict[str, list[str]] = {}
    validator_fn = validate_any if args.all_types else validate
    for p in iter_md(scan_root, all_types=args.all_types):
        try:
            key_path = str(p.resolve().relative_to(VAULT.resolve())).replace("\\", "/")
        except ValueError:
            key_path = str(p).replace("\\", "/")
        errs = validator_fn(p)
        if errs:
            report[key_path] = errs
        if args.check_refs and p.suffix.lower() == ".md":
            with contextlib.suppress(OSError, UnicodeDecodeError):
                head = p.read_text(encoding="utf-8")[:2048]
                m_fid = re.search(r'^file_id:\s*["\']?([A-Za-z0-9_-]{8,24})["\']?', head, re.M)
                if m_fid:
                    fid_owners.setdefault(m_fid.group(1).lower(), []).append(key_path)

    if args.check_refs:
        for fid, owners in fid_owners.items():
            if len(owners) > 1:
                for owner in owners:
                    report.setdefault(owner, []).append(
                        ("duplicate_file_id", 0, f"file_id {fid!r} duplicated in {owners}")
                    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if (args.strict_exit and report) else 0

    try:
        rel_scan = scan_root.resolve().relative_to(VAULT.resolve()) if scan_root.resolve() != VAULT.resolve() else "vault"
    except ValueError:
        rel_scan = str(scan_root)
    print(f"[INFO] scan_root: {rel_scan}")
    print(f"[INFO] files with issues: {len(report)}")
    counts = {}
    for errs in report.values():
        for code, _, _ in errs:
            counts[code] = counts.get(code, 0) + 1
    print("[INFO] error type counts:")
    for code, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"   {code}: {n}")
    print()
    for path, errs in list(report.items())[:10]:
        print(f"   {path}")
        for code, line, snippet in errs[:3]:
            print(f"     L{line} [{code}] {snippet}")
    if len(report) > 10:
        print(f"   ... and {len(report) - 10} more files")
    return 1 if (args.strict_exit and report) else 0


if __name__ == "__main__":
    raise SystemExit(main() or 0)
