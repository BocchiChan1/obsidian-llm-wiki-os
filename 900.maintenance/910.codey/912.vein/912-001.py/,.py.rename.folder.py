#!/usr/bin/env python3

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


def _fid_name(fid: str, fallback: str, vault=None) -> str:
    return _load_fid_resolver_mod().folder_name_by_id(fid, fallback=fallback, vault=vault)

# -*- coding: utf-8 -*-
r"""
file_id: "py51ad48a9"
,.py.rename.folder.py -- 폴더 리네임 전체 참조 동기화

Usage:
    python ,.py.rename.folder.py OLD NEW [--root PATH] [--dry-run] [--rename-files]

Examples:
    python ,.py.rename.folder.py 921-000.cskill 921-000.tools --dry-run
    python ,.py.rename.folder.py 910.codey 910.scripts
    python ,.py.rename.folder.py 921-000.cskill 921-000.tools --rename-files

전략: 번호 앵커(number-anchor)
    폴더명 = {번호}.{접미사}  예: 921-000.cskill
    번호(921-000)는 고정, 접미사(cskill)만 변경될 수 있음.
    매칭 패턴: r'921-000\.[A-Za-z0-9-]+'  -- 어떤 접미사도 캐치

업데이트 대상:
    [A] .md  -- Content from 마커, 헤딩 행, 파일 테이블
    [B] .py  -- 문자열 리터럴, sys.path, os.path
    [C] .bat -- SET VAR=경로, cd 경로, call 경로
    [D] .json/.yaml -- 설정 값
"""

import re
import sys
import os
import argparse
from pathlib import Path

# Windows 콘솔 UTF-8 강제 설정
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# [설정] 스캔 루트 기본값 — vault 루트(현재 작업 디렉터리)
ROOT_DEFAULT = os.environ.get("VAULT_ROOT", ".")

# [설정] 스캔 대상 확장자
SCAN_EXTENSIONS = {".md", ".py", ".bat", ".js", ".json", ".yaml", ".yml"}

# [설정] 스킵할 경로 패턴 (git, node_modules 등)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".obsidian", ".claude", ".trash"}

# [설정] 기록 폴더(로그/사과/보고서) — 과거 기록 보존을 위해 기본 스킵
SKIP_LOG_DIRS = {_fid_name("5tewnjdbnu", fallback="939.logs")}

# GUARDIAN: 경로 상수·API 키·스케줄러 런처 등 치환 시 깨지는 파일.
# rename.folder 실행 시 기본 보호 — 명시적 --include-protected 로만 포함.
# Why: legacy maintenance folder renames left variable.py/wf.* path constants
#      중첩 오염되어 sync.cli, yaml.apology, backup 전부 실패.
PROTECTED_GLOBS = {
    ",.code-harness.variable.py",
    ",.code-harness.variable.js",
    ",.code-harness.variable.api.md",
    ",.code-harness.plugin.variable.py",
    ",.py.backup.robocopy.py",
    ",.py.sync.cli.py",
    ",.py.sync.git.py",
    ",.py.sync.gdrive.py",
    ",.py.resync.py",
    ",.py.schedule.checker.py",
    ",.py.folder.discover.py",
    ",.py.maintenance.update.py",
    ",.py.rule.fix.py",
    ",.py.rule.sync.folders.py",
    ",.py.stem-leaf.lint.py",
    ",.py.stem-leaf.lint.bat.py",
    ",.py.plugin.templater.auto-register.py",
    ",.vbs.backup.robocopy.vbs",
}


def is_protected(path: Path) -> bool:
    return path.name in PROTECTED_GLOBS


def extract_number(name: str) -> str | None:
    """폴더명에서 번호 앵커 추출.
    '921-000.cskill' → '921-000'
    '910.codey'       → '910'
    '914-001.templater' → '913-001'
    번호가 없으면 None 반환 (정확 매칭으로 폴백).
    """
    m = re.match(r"^(\d+(?:-\d+)*)", name)
    return m.group(1) if m else None


def build_pattern(old: str) -> str:
    """번호 앵커 기반 정규식 패턴 생성.
    @? — 주석·헤딩의 @ 기호 유무 모두 매칭 (경로 문자열은 @ 없음, 주석은 @ 있음).
    BUG FIX (2026-04-26): 이전 `@?{num}\\.[A-Za-z0-9-]+` 패턴은 너무 넓어
    `old=400.Archive/520.image` 시 첫 segment `500` 만 anchor 로 잡고
    `400.Archive` 전체를 매치 → `new=400.Archive/420.Visuals` 통째로 삽입하여
    `"400.Archive"` → `"400.Archive/420.Visuals"` 같이 path 중복 사고 발생.
    수정: old 의 LAST segment 의 number anchor 만 사용, 그리고 old 자체를 exact 로 match.
    """
    # 다중 segment (`/` 포함) 면 exact literal match 만 허용 — 번호 앵커 휴리스틱 적용 금지
    if "/" in old or "\\" in old:
        return rf"@?{re.escape(old)}"
    num = extract_number(old)
    if num:
        # 번호 앵커 + 정확한 old 후미 매칭 (단순 [A-Za-z0-9-]+ 는 다른 형제 폴더까지 매치하던 버그)
        rest = old[len(num):]  # 예: "520.image" → num="520", rest=".image"
        return rf"@?{re.escape(num)}{re.escape(rest)}"
    # 번호 없는 경우 정확 매칭으로 폴백
    return rf"@?{re.escape(old)}"


def replace_in_content(content: str, pattern: str, new: str) -> tuple[str, int]:
    """내용에서 패턴을 new로 치환. (새 내용, 변경 횟수) 반환.
    @ 접두사 보존: 주석·헤딩의 @{num}.name → @{new}, 경로 문자열의 {num}.name → {new}.
    """
    count = 0

    def replacer(m: re.Match) -> str:
        nonlocal count
        prefix = "@" if m.group(0).startswith("@") else ""
        replacement = f"{prefix}{new}"
        if m.group(0) != replacement:
            count += 1
        return replacement

    new_content = re.sub(pattern, replacer, content)
    return new_content, count


def process_file(
    fp: Path,
    pattern: str,
    new: str,
    dry_run: bool,
    root_display: Path,
) -> int:
    """파일 처리. 변경된 횟수 반환."""
    try:
        content = fp.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return 0

    new_content, count = replace_in_content(content, pattern, new)
    if count == 0:
        return 0

    rel = fp.relative_to(root_display) if root_display in fp.parents else fp
    tag = "DRY" if dry_run else "FIX"
    print(f"  [{tag}] {rel}  ({count}건)")

    if not dry_run:
        fp.write_text(new_content, encoding="utf-8")

    return count


def audit_references(root: Path, folder: str) -> None:
    """--audit 모드: 표준 주석 없이 문자열만 있는 비표준 참조를 탐지.

    표준 포맷 (995.stem-leaf 규칙):
        README  : ### N. @{num}.{name} — {고정명사}
        Python  : # @{num}.{name} — {고정명사}
        BAT     : :: @{num}.{name} — {고정명사}
        JS      : // @{num}.{name} — {고정명사}

    표준 참조 = '@{num}.{name} — ' 형태 (@ + 폴더명 + ' — ')
    비표준 참조 = ' — ' 없이 경로 문자열 속에 폴더명만 등장 (주석 미적용)
    """
    num = extract_number(folder)
    if not num:
        print(f"[audit] 번호 앵커 없음 — 정확 매칭 사용: {folder!r}")
        std_pattern = re.compile(rf"@?{re.escape(folder)} — ")
        raw_pattern = re.compile(re.escape(folder))
    else:
        std_pattern = re.compile(rf"@{re.escape(num)}\.[A-Za-z0-9-]+ — ")
        raw_pattern = re.compile(rf"{re.escape(num)}\.[A-Za-z0-9-]+")

    print(f"[audit] 비표준 참조 탐지: {folder!r}")
    print(f"  표준 패턴: r'{std_pattern.pattern}'")
    print()

    non_standard: list[tuple[Path, int, str]] = []

    for fp in sorted(root.rglob("*")):
        if not fp.is_file():
            continue
        if any(skip in fp.parts for skip in SKIP_DIRS):
            continue
        if any(skip in fp.parts for skip in SKIP_LOG_DIRS):
            continue
        if fp.suffix.lower() not in SCAN_EXTENSIONS:
            continue

        try:
            content = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        for i, line in enumerate(content.splitlines(), 1):
            if raw_pattern.search(line) and not std_pattern.search(line):
                non_standard.append((fp, i, line.strip()))

    if not non_standard:
        print("  비표준 참조 없음 — 모두 표준 포맷 준수")
        return

    print(f"  비표준 참조 {len(non_standard)}건:")
    for fp, lineno, line in non_standard:
        rel = fp.relative_to(root.parent) if root.parent in fp.parents else fp
        print(f"  {rel}:{lineno}")
        print(f"    {line[:100]}")
    print()
    print("  → 경로 상수 위에 '# @{num}.{name} — {고정명사}' 주석 추가 권장")


def rename_readme_files(root: Path, old: str, new: str, dry_run: bool) -> int:
    """README 파일명 자체를 리네임 (--rename-files 플래그 사용 시).
    README.{old}.md → README.{new}.md
    """
    renamed = 0
    old_readme = f"README.{old}.md"
    new_readme = f"README.{new}.md"

    for fp in root.rglob(old_readme):
        new_fp = fp.parent / new_readme
        rel = fp.relative_to(root.parent)
        if dry_run:
            print(f"  [DRY] 파일 리네임: {rel} → {new_fp.name}")
        else:
            fp.rename(new_fp)
            print(f"  [REN] 파일 리네임: {rel} → {new_fp.name}")
        renamed += 1

    return renamed


def main() -> None:
    parser = argparse.ArgumentParser(
        description="폴더 리네임 시 모든 참조를 자동 동기화 (번호 앵커 방식)"
    )
    parser.add_argument("old", help="변경 전 폴더명 (예: 921-000.cskill)")
    parser.add_argument("new", help="변경 후 폴더명 (예: 921-000.tools)")
    parser.add_argument(
        "--root",
        default=ROOT_DEFAULT,
        help=f"스캔 루트 경로 (기본: {ROOT_DEFAULT})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="실제 변경 없이 미리 보기",
    )
    parser.add_argument(
        "--rename-files",
        action="store_true",
        help="README.{old}.md 파일명도 리네임 (--dry-run과 함께 미리 확인 권장)",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="표준 주석 없이 경로 문자열만 있는 비표준 참조 탐지 (변경 없음)",
    )
    parser.add_argument(
        "--include-protected",
        action="store_true",
        default=False,
        help="경로 상수·API 키 파일(PROTECTED_GLOBS)도 포함 (기본: 스킵)",
    )
    args = parser.parse_args()

    old, new = args.old, args.new

    # 루트 경로 결정
    root = Path(args.root)
    if not root.exists():
        root = Path.cwd() / args.root
    if not root.exists():
        print(f"[오류] 루트 경로를 찾을 수 없음: {args.root}", file=sys.stderr)
        sys.exit(1)

    # --audit 모드: 비표준 참조 탐지만 하고 종료
    if args.audit:
        root = Path(args.root)
        if not root.exists():
            root = Path.cwd() / args.root
        audit_references(root, old)
        return

    pattern = build_pattern(old)
    num = extract_number(old)

    print(f"폴더 리네임 싱크: {old!r} → {new!r}")
    print(f"  번호 앵커: {num!r}  |  패턴: {pattern!r}")
    print(f"  스캔 루트: {root}")
    if args.dry_run:
        print("  (dry-run 모드 — 실제 변경 없음)")
    print()

    # [A~D] 파일 내용 업데이트
    total_files = 0
    changed_files = 0
    total_changes = 0

    for fp in sorted(root.rglob("*")):
        if not fp.is_file():
            continue
        # 스킵 디렉토리 필터
        if any(skip in fp.parts for skip in SKIP_DIRS):
            continue
        if any(skip in fp.parts for skip in SKIP_LOG_DIRS):
            continue
        if fp.suffix.lower() not in SCAN_EXTENSIONS:
            continue
        if not args.include_protected and is_protected(fp):
            print(f"  [PROTECT] {fp.name}  (보호 대상 — --include-protected 시 포함)")
            continue

        total_files += 1
        n = process_file(fp, pattern, new, args.dry_run, root.parent)
        if n > 0:
            changed_files += 1
            total_changes += n

    print()
    print(
        f"{'(dry-run) ' if args.dry_run else ''}내용 업데이트: "
        f"{changed_files}개 파일, {total_changes}건 치환"
    )

    # [E] README 파일명 리네임 (옵션)
    if args.rename_files:
        print()
        renamed = rename_readme_files(root, old, new, args.dry_run)
        if renamed == 0:
            print(f"  README.{old}.md 파일 없음 (스킵)")
        else:
            print(f"  파일 리네임: {renamed}건")

    if not args.dry_run and (changed_files > 0 or (args.rename_files)):
        print()
        print("다음 단계:")
        print("  1. modularize 재실행: python ,.py.rule.fix.py modularize")
        print("  2. readme-module 재실행: python ,.py.readme.module.py --force")
        print("  3. 폴더 자체 리네임은 OS/git에서 직접 수행 후 위 명령 실행")

        # [F] smoke test — 보호 대상 도구 import 검증 (Task #15)
        print()
        print("smoke test (보호 대상 import 검증):")
        import subprocess
        py_dir = Path(__file__).parent
        smoke_targets = [
            ",.py.backup.robocopy.py",
            ",.py.sync.cli.py",
            ",.py.maintenance.update.py",
        ]
        failed = []
        for name in smoke_targets:
            target = py_dir / name
            if not target.exists():
                print(f"  [SKIP] {name}  (파일 없음)")
                continue
            _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
            r = subprocess.run(
                [sys.executable, "-c",
                 f"import importlib.util,sys;"
                 f"s=importlib.util.spec_from_file_location('m',r'{target}');"
                 f"m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                creationflags=_no_win,
            )
            if r.returncode == 0:
                print(f"  [OK]   {name}")
            else:
                print(f"  [FAIL] {name}")
                print(f"         {r.stderr.strip().splitlines()[-1] if r.stderr else ''}")
                failed.append(name)
        if failed:
            print()
            print(f"⚠ smoke test 실패 {len(failed)}건 — rename rollback 검토 필요:")
            for n in failed:
                print(f"  - {n}")


if __name__ == "__main__":
    main()
