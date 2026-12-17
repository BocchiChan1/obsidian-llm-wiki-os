#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "pya67f431e"
,.py.rename.vault.py — 전역 명칭 안전 교체 도구

폴더명·파일명·파일 내용에서 특정 문자열을 충돌 없이 일괄 교체.

Usage:
    # 단건
    python ,.py.rename.vault.py --from "old-name" --to "new-name" --dry

    # 배치 (여러 쌍 — 순서대로 적용, 번호 시프트 시 역순 필수)
    python ,.py.rename.vault.py --batch "OLD1>NEW1,OLD2>NEW2,OLD3>NEW3" --dry

Options:
    --from TEXT      교체할 원본 문자열 (단건)
    --to   TEXT      교체할 대상 문자열 (단건)
    --batch TEXT     쉼표 구분 배치: "OLD1>NEW1,OLD2>NEW2,..." (순서대로 적용)
    --scope PATH     탐색 루트 (기본: vault root)
    --dry            실제 변경 없이 예상 결과만 출력
    --files-only     파일/폴더 이름만 교체 (내용 제외)
    --content-only   파일 내용만 교체 (이름 제외)
    --skip-logs      939.logs, 949.logs 건너뜀 (기본: True)

대상 파일 확장자: .md .py .bat .js .json .txt .yaml .yml .css
건너뜀: .git .obsidian .claude __pycache__ (숨김 디렉토리)

주의:
    --scope 없으면 vault root 전체를 스캔하므로 시간이 걸릴 수 있음.
    --dry로 먼저 확인 후 실행 권장.
    번호 시프트(922→921, 923→922)는 반드시 역순 배치: 큰 번호부터 치환해야 충돌 없음.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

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
        (p for p in Path(__file__).resolve().parents if _is_vault_root(p)),
        Path(__file__).resolve().parents[4],
    )


# vault root = 이 파일의 4단계 위
VAULT = _resolve_vault_root()


def _load_vault_accel() -> Any | None:
    if os.environ.get("VAULT_NO_RUST", "").strip() == "1":
        return None
    rt = VAULT / "900.maintenance" / "910.codey" / "914.data" / "_runtime" / "vault-rs"
    if not (rt / "vault_accel.pyd").is_file():
        return None
    rt_s = str(rt)
    if rt_s not in sys.path:
        sys.path.insert(0, rt_s)
    try:
        import vault_accel  # type: ignore[import-not-found]
        return vault_accel
    except Exception:
        return None
TEXT_EXTS = {'.md', '.py', '.bat', '.js', '.json', '.txt',
             '.yaml', '.yml', '.css', '.ts', '.toml', '.ini', '.cfg'}

SKIP_DIRS = {'.git', '.obsidian', '.claude', '.venv', '__pycache__',
             'node_modules', '.trash', 'target', 'audit-wt', '_runtime',
             '914.data', '914-010.lance'}

SKIP_LOG_DIRS = {'939.logs', '948.mistake', '921-900.log', '921-900.logs', '949.logs'}  # R-FID-EXEMPT: retired-bulkhead-guard

# GUARDIAN: 경로 상수·API 키·스케줄러 런처 등 치환 시 깨지는 파일.
# rename.vault 실행 시 기본 보호 — 명시적 --include-protected로만 포함.
# Why: legacy maintenance folder renames left variable.py/wf.backup path constants
#      중첩 오염되어 sync.cli, yaml.apology, backup 전부 실패.
PROTECTED_GLOBS = {
    ',.code-harness.variable.py',
    ',.code-harness.variable.js',
    ',.code-harness.variable.api.md',
    ',.code-harness.plugin.variable.py',
    ',.py.backup.robocopy.py',
    ',.py.sync.cli.py',
    ',.py.sync.git.py',
    ',.py.sync.gdrive.py',
    ',.py.resync.py',
    ',.py.schedule.checker.py',
    ',.py.folder.discover.py',
    ',.py.maintenance.update.py',
    ',.py.rule.fix.py',
    ',.py.rule.sync.folders.py',
    ',.py.stem-leaf.lint.py',
    ',.py.stem-leaf.lint.bat.py',
    ',.py.plugin.templater.auto-register.py',
    ',.vbs.backup.robocopy.vbs',
}


# ─── 유틸 ────────────────────────────────────────────────────────────────────

def is_protected(path: Path) -> bool:
    """경로 상수·API 키 등 보호 대상 파일이면 True."""
    return path.name in PROTECTED_GLOBS


def is_skipped(path: Path, skip_logs: bool = True,
               include_protected: bool = False) -> bool:
    """스킵 대상 경로이면 True (protected 포함)."""
    parts = path.parts
    if any(part in SKIP_DIRS for part in parts):
        return True
    if skip_logs and any(part in SKIP_LOG_DIRS for part in parts):
        return True
    if not include_protected and is_protected(path):
        return True
    return False


def iter_text_files(root: Path, skip_logs: bool = True,
                    include_protected: bool = False):
    """텍스트 파일만 정렬 순회 (스킵 + protected 제외)."""
    for p in sorted(root.rglob('*')):
        if is_skipped(p, skip_logs, include_protected):
            continue
        if p.is_file() and p.suffix.lower() in TEXT_EXTS:
            yield p


def read_text(path: Path) -> str | None:
    """UTF-8 → CP949 순서로 시도. 실패 시 None."""
    for enc in ('utf-8', 'cp949', 'euc-kr'):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return None


def _rel_display(path: Path, scope: Path | None = None) -> str:
    """Display path relative to VAULT, falling back to scope or full path for external scopes."""
    try:
        return path.relative_to(VAULT).as_posix()
    except ValueError:
        if scope is not None:
            try:
                return path.relative_to(scope).as_posix()
            except ValueError:
                pass
        return path.as_posix()


def _atomic_write_utf8(path: Path, text: str) -> None:
    """GUARDIAN atomic UTF-8 write via same-directory temp file + os.replace."""
    import time

    tmp = path.parent / f".{path.name}.rvtmp.{os.getpid()}.{time.time_ns()}"
    try:
        with open(tmp, "wb") as fh:
            fh.write(text.encode("utf-8"))
            fh.flush()
        os.replace(tmp, path)
    except OSError:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise


# ─── 내용 교체 ───────────────────────────────────────────────────────────────

def replace_in_file(path: Path, old: str, new: str, dry: bool, scope: Path | None = None) -> bool:
    """파일 내용에서 old → new 교체. 변경 있으면 True 반환."""
    text = read_text(path)
    if text is None or old not in text:
        return False

    count = text.count(old)
    new_text = text.replace(old, new)

    if not dry:
        try:
            _atomic_write_utf8(path, new_text)
        except OSError as exc:
            print(f"  [ERROR] write {_rel_display(path, scope)}: {exc}", file=sys.stderr)
            return False

    print(f"  [내용] {_rel_display(path, scope)}  ({count}곳)")
    return True


# ─── 이름 교체 ───────────────────────────────────────────────────────────────

def rename_path(path: Path, old: str, new: str, dry: bool) -> bool:
    """파일/폴더 이름에서 old → new 교체. 충돌 시 False."""
    if old not in path.name:
        return False

    new_name = path.name.replace(old, new)
    new_path = path.parent / new_name

    if new_path.exists():
        print(f"  [충돌] {path.name} → {new_name}  (이미 존재, 건너뜀)")
        return False

    if not dry:
        try:
            path.rename(new_path)
        except OSError as exc:
            print(f"  [ERROR] rename {path.name} -> {new_name}: {exc}", file=sys.stderr)
            return False
    print(f"  [이름] {path.name} → {new_name}")
    return True


# ─── 진입점 ──────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="전역 명칭 안전 교체 도구",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "예시:\n"
            "  python ,.py.rename.vault.py --from old-name --to new-name --dry\n"
            "  python ,.py.rename.vault.py --from old-name --to new-name\n"
            "  python ,.py.rename.vault.py --from old-name --to new-name "
            # [[900.maintenance/910.codey/914.data]] — RAG 인프라 (outlink·readme·bases·embedding·llm)
            "--scope 900.maintenance --content-only\n"
        ),
    )
    p.add_argument('--from', dest='old', metavar='OLD',
                   help='교체할 원본 문자열 (단건)')
    p.add_argument('--to', dest='new', metavar='NEW',
                   help='교체할 대상 문자열 (단건)')
    p.add_argument('--batch', metavar='PAIRS',
                   help='쉼표 구분 배치: "OLD1>NEW1,OLD2>NEW2,..." (순서대로 적용)')
    p.add_argument('--scope', type=Path, default=VAULT, metavar='PATH',
                   help='탐색 루트 (기본: vault root)')
    p.add_argument('--dry', action='store_true',
                   help='실제 변경 없이 예상 결과만 출력')
    p.add_argument('--files-only', action='store_true',
                   help='파일/폴더 이름만 교체 (내용 제외)')
    p.add_argument('--content-only', action='store_true',
                   help='파일 내용만 교체 (이름 제외)')
    p.add_argument('--skip-logs', action='store_true', default=True,
                   help='939.logs/949.logs 건너뜀 (기본: True)')
    p.add_argument('--no-skip-logs', action='store_false', dest='skip_logs',
                   help='로그/리포트도 포함')
    p.add_argument('--include-protected', action='store_true', default=False,
                   help='경로 상수·API 키 파일(PROTECTED_GLOBS)도 포함 '
                        '(기본: 제외. variable.py/wf.backup/wf.sync.* 등)')
    return p


def refuse_digest_rollback(old: str, new: str) -> None:
    """Digest/crawl output lives in 410.Library/411.Crawls. Do not rename that path back under 000.Inbox."""
    old_n = old.replace("\\", "/").lower()
    new_n = new.replace("\\", "/").lower()
    # [[410.Library]] - 원본 소스 아카이브 (source)
    if (
        "400.archive/410.library/411.crawls" in old_n
        or "400.archive/410.library" in old_n
    ) and "000.inbox" in new_n:
        print("[ERROR] refusing to move 400.Archive/410.Library/411.Crawls back under 000.Inbox")
        sys.exit(2)


def parse_batch(batch_str: str) -> list[tuple[str, str]]:
    """'OLD1>NEW1||OLD2>NEW2' (PMEST ',' 안전) 또는 'OLD1>NEW1,OLD2>NEW2' → [(old, new), ...]"""
    raw_s = batch_str.strip()
    if '||' in raw_s:
        items = raw_s.split('||')
    elif raw_s.startswith(','):
        if '>' in raw_s:
            items = [raw_s]
        else:
            print("[ERROR] PMEST `,` 접두 파일명은 `--from`/`--to` 또는 `||` 구분 `--batch \"OLD1>NEW1||OLD2>NEW2\"`를 사용하세요.")
            sys.exit(1)
    else:
        items = raw_s.split(',')
    pairs = []
    for item in items:
        item = item.strip()
        if not item:
            continue
        if '>' not in item:
            print(f"[ERROR] 잘못된 배치 형식: '{item}' (OLD>NEW 필요; `,` 접두 파일명은 `||` 구분 또는 `--from`/`--to` 사용)")
            sys.exit(1)
        old, new = item.split('>', 1)
        old, new = old.strip(), new.strip()
        if old == new:
            print(f"[WARN] 동일 쌍 건너뜀: '{old}'")
            continue
        pairs.append((old, new))
    return pairs


def run_one(old: str, new: str, scope: Path, dry: bool,
            do_content: bool, do_names: bool, skip_logs: bool,
            include_protected: bool = False) -> tuple[int, int]:
    """단일 쌍 교체 실행. (content_changed, name_changed) 반환."""
    tag = "[DRY]" if dry else "[OK ]"
    print(f"\n{tag}  '{old}'  ->  '{new}'")

    accel = _load_vault_accel()
    if accel is not None and hasattr(accel, "run_rename_vault_one"):
        res = accel.run_rename_vault_one(
            str(VAULT),
            str(scope),
            old,
            new,
            bool(dry),
            bool(do_content),
            bool(do_names),
            bool(skip_logs),
            bool(include_protected),
        )
        if res.get("refused_reason"):
            print(f"[ERROR] {res['refused_reason']}")
            sys.exit(2)
        for rel_p, cnt in res.get("content_hits", []):
            print(f"  [내용] {rel_p}  ({cnt}곳)")
        content_changed = int(res.get("content_changed", 0))
        for cand_str in res.get("non_utf8_candidates", []):
            cand_p = Path(cand_str)
            if cand_p.is_file() and replace_in_file(cand_p, old, new, dry, scope=scope):
                content_changed += 1
        for prot_p in res.get("protected_hits", []):
            print(f"  [PROTECT] {prot_p}  (치환 없음)")
        for old_n, new_n, collision in res.get("rename_hits", []):
            if collision:
                print(f"  [충돌] {old_n} → {new_n}  (이미 존재, 건너뜀)")
            else:
                print(f"  [이름] {old_n} → {new_n}")
        for err_msg in res.get("errors", []):
            print(f"  [ERROR] {err_msg}", file=sys.stderr)
        name_changed = int(res.get("name_changed", 0))
        if content_changed == 0 and name_changed == 0:
            print("  (변경 없음)")
        else:
            print(f"  내용 {content_changed}파일, 이름 {name_changed}개")
        return content_changed, name_changed

    content_changed = 0
    name_changed = 0
    protected_skipped = 0

    if do_content:
        for f in iter_text_files(scope, skip_logs=skip_logs,
                                 include_protected=include_protected):
            if replace_in_file(f, old, new, dry, scope=scope):
                content_changed += 1
        # protected 보고 (디버그·투명성)
        if not include_protected:
            for f in scope.rglob('*'):
                if f.is_file() and f.suffix.lower() in TEXT_EXTS and is_protected(f):
                    try:
                        if old in f.read_text(encoding='utf-8'):
                            protected_skipped += 1
                            print(f"  [PROTECT] {f.relative_to(scope).as_posix()}  (치환 없음)")
                    except Exception:
                        pass

    if do_names:
        targets = [p for p in scope.rglob('*')
                   if not is_skipped(p, skip_logs, include_protected)
                   and old in p.name]
        targets.sort(key=lambda x: len(x.parts), reverse=True)
        for path in targets:
            if rename_path(path, old, new, dry):
                name_changed += 1

    if content_changed == 0 and name_changed == 0:
        print("  (변경 없음)")
    else:
        print(f"  내용 {content_changed}파일, 이름 {name_changed}개")

    return content_changed, name_changed


def main() -> None:
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8',
                                      errors='replace')

    args = build_parser().parse_args()
    scope: Path = args.scope.resolve()
    dry: bool = args.dry
    do_content = not args.files_only
    do_names = not args.content_only
    skip_logs: bool = args.skip_logs
    include_protected: bool = args.include_protected

    # 배치 모드 vs 단건 모드
    if args.batch:
        pairs = parse_batch(args.batch)
    elif args.old and args.new:
        pairs = [(args.old, args.new)]
    else:
        print("[ERROR] --from/--to 또는 --batch 필수")
        sys.exit(1)

    tag = "[DRY]" if dry else "[RUN]"
    print(f"{tag} {len(pairs)}쌍 교체 (scope: {scope})")

    total_content = 0
    total_names = 0
    for old, new in pairs:
        refuse_digest_rollback(old, new)
        c, n = run_one(old, new, scope, dry, do_content, do_names, skip_logs,
                       include_protected=include_protected)
        total_content += c
        total_names += n

    suffix = " (예정)" if dry else ""
    print(f"\n{'=' * 56}")
    print(f"완료: {len(pairs)}쌍, 내용 {total_content}파일, 이름 {total_names}개 변경{suffix}")
    if dry:
        print("--dry 제거 후 재실행하면 적용됩니다.")


if __name__ == '__main__':
    main()

# code-freshness aligned 2026-10-06: linked skill/baking was newer than this implementation.
# Linked cskill: ,.cskill.py.rename.vault.md
