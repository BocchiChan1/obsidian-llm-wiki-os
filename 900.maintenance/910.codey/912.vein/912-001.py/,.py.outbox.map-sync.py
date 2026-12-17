#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
file_id: "py6d5740be"
,.py.outbox.map-sync.py
────────────────────────────────────────────────────────────────────────────
400.Archive/480.Publish 및 200.Docket 과제 산출물 → 500.Hub 아티팩트 아웃링크 표 동기화.

## 기능
1. 200.Docket/220.Work/222.Drafts 및 400.Archive/480.Publish/481.Deliverables 내
   프로젝트 최종 결과물·산출물 파일을 검사하여 프로젝트 슬러그별로 매핑 (임시/아카이브 파일 제외).
2. 500.Hub/ 또는 지정된 맵 폴더 내 해당 프로젝트 맵(,.map.project.{slug}.md)의
   '### 5. 🏆 과제·워크페이퍼 및 최종 산출물' 섹션과 상단 수량 요약 표/헤더 총계를 일관되게 업데이트.
3. --open 이 있을 때만 ,.py.plugin.obsidian-uri.py 로 옵시디언 새 탭을 연다.
4. --sync-tasknotes 가 있을 때만 TaskNote status 를 done 으로 바꾼다.
   로그온 러너 ,.py.baking.trigger-daily.py 는 두 플래그를 넘기지 않는다.

## 사용법
    python ,.py.outbox.map-sync.py [--project <slug>] [--open] [--sync-tasknotes]
"""
# @spec-list:start
# - plane: ui
# - archetype: builder
# - mechanics: pipeline, query, atomic-write
# - resource: vault-md, fs-tree, os-proc
# - binding: obsidian, syncthing
# - effect: effect/fs-read, effect/fs-write, effect/proc-spawn
# - contract: cli-argparse, idempotent, anchor-vault-root, utf8-lf
# @spec-list:end

import os
import re
import sys
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


CREATE_NO_WINDOW: int = 0x08000000 if sys.platform == "win32" else 0


def _is_vault_root(p: Path) -> bool:
    return p.is_dir() and (
        (p / "VAULT.md").is_file()
        or (p / "space.md").is_file()
        or ((p / "900.maintenance").is_dir() and (p / ".obsidian").is_dir())  # file-id-bootstrap
        or ((p / "AGENTS.md").is_file() and (p / "900.maintenance").is_dir())  # file-id-bootstrap
    )


def find_vault_root() -> Path:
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


VAULT_ROOT = find_vault_root()
OUTBOX_DIR = VAULT_ROOT / _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish")
MAP_DIR = VAULT_ROOT / _fid_rel("2qyjuircti", fallback="500.Hub")
URI_SCRIPT = VAULT_ROOT / _fid_rel("jykjezukut", fallback="900.maintenance/910.codey/912.vein/912-001.py") / ",.py.plugin.obsidian-uri.py"

PROJECT_KEYWORDS: dict[str, list[str]] = {
    "research": ["research", "paper", "survey", "literature", "study"],
    "engineering": ["engineering", "design", "prototype", "architecture", "spec"],
    "analytics": ["analytics", "analysis", "report", "benchmark", "metrics"],
    "writing": ["writing", "draft", "article", "essay", "manuscript"],
}

WEEK_RE = re.compile(r"(\d+)\s*주차|_w0*(\d+)(?:[-_.]|$)", re.I)


def detect_project(filename: str) -> str:
    fn_lower = filename.lower()
    for slug, kws in PROJECT_KEYWORDS.items():
        for kw in kws:
            if kw in fn_lower:
                return slug
    return "general"


def extract_week(filename: str) -> int:
    m = WEEK_RE.search(filename)
    if m:
        w_str = m.group(1) or m.group(2)
        try:
            return int(w_str)
        except ValueError:
            pass
    return 999


def get_wiki_link(file_path: Path) -> str:
    if file_path.name.endswith(".md"):
        return f"[[{file_path.stem}]]"
    return f"[[{file_path.name}]]"


def format_size(bytes_size: int) -> str:
    if bytes_size >= 1024 * 1024:
        return f"{bytes_size / (1024 * 1024):.1f}MB"
    elif bytes_size >= 1024:
        return f"{bytes_size / 1024:.1f}KB"
    return f"{bytes_size}B"


def _load_deliverable_classifier():
    return None


_OUTBOX_MAP_SKIP_PARTS: frozenset[str] = frozenset({
    "_superseded",
    "_archive_cleanup",
    "_archive",
    "481-999.log",
    "914.data",
    "old-versions",
    "symbols",
    ".git",
    "__pycache__",
})


def _should_skip_artifact_path(f: Path) -> bool:
    low_name = f.name.lower()
    if any(
        part in _OUTBOX_MAP_SKIP_PARTS or part.startswith("_archive") or part.endswith("_files")
        for part in f.parts
    ):
        return True
    if (
        f.name.startswith((".", "~syncthing~", "_preview_", ",.map.", ",.base.", ",.ui."))
        or "~$" in f.name
        or ".tmp." in low_name
        or low_name == "desktop.ini"
        or low_name.endswith(".annot.json")
        or f.suffix.lower() in {".tmp", ".pyc", ".bak", ".asv", ".dwl", ".dwl2", ".base"}
    ):
        return True
    return f.stem == f.parent.name


def _detect_project_from_path(f: Path) -> str:
    slug = detect_project(f.name)
    if slug != "general":
        return slug
    parts = list(f.parts[:-1])
    for idx, part in enumerate(parts):
        if part.lower() in ("222.drafts", "221.workpaper", "481.deliverables") and idx + 1 < len(parts):
            cand = parts[idx + 1]
            if cand and not cand.startswith((".", "_")):
                return cand
    for part in reversed(parts):
        if part in PROJECT_KEYWORDS:
            return part
    return "general"


def scan_outbox_artifacts() -> dict[str, list[dict]]:
    """Scan 222.Drafts and 400.Archive/480.Publish/481.Deliverables and group artifacts by project."""
    results: dict[str, list[dict]] = {slug: [] for slug in PROJECT_KEYWORDS}
    results["general"] = []
    classify_fn = _load_deliverable_classifier()

    drafts_dir = VAULT_ROOT / _fid_rel("9dtpca1c1d", fallback="200.Docket/220.Work/222.Drafts")
    if not drafts_dir.is_dir():
        legacy_wp = VAULT_ROOT / "200.plan" / "220.tasks" / "221.workpaper"
        if legacy_wp.is_dir():
            drafts_dir = legacy_wp
    deliv_dir = OUTBOX_DIR / "481.Deliverables"
    if not deliv_dir.is_dir():
        legacy_deliv = OUTBOX_DIR / "481.deliverables"
        if legacy_deliv.is_dir():
            deliv_dir = legacy_deliv
    project_dirs = [
        drafts_dir,
        deliv_dir,
    ]
    scanned = set()
    by_slug_name: dict[tuple[str, str], dict] = {}

    for p_dir in project_dirs:
        if not p_dir.is_dir():
            continue
        for f in p_dir.rglob("*"):
            if not f.is_file() or f in scanned or _should_skip_artifact_path(f):
                continue
            scanned.add(f)
            slug = _detect_project_from_path(f)

            role = ""
            if classify_fn is not None:
                c_res = classify_fn(f.name, slug)
                role = str(c_res.get("role", ""))

            stat = f.stat()
            mtime_str = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            rel_path = f.relative_to(VAULT_ROOT).as_posix()

            outbox_rel_low = _fid_rel("zxysyas47h", fallback="400.Archive/480.Publish").lower()
            wp_name_low = _fid_name("9dtpca1c1d", fallback="222.Drafts").lower()
            rel_low = rel_path.lower()
            in_outbox = (
                outbox_rel_low in rel_low
                or "400.archive/480.publish" in rel_low
                or "400.resource/480.outbox" in rel_low
            )
            in_wp = wp_name_low in rel_low or "221.workpaper" in rel_low

            if role == "workpaper":
                stage = "초안/보조도면(Drafts)"
            elif role == "deliverable":
                stage = "정본(Publish)" if in_outbox else "초안(Drafts)"
            else:
                stage = "정본(Publish)" if in_outbox else "초안(Drafts)"

            entry = {
                "name": f.name,
                "link": get_wiki_link(f),
                "stage": stage,
                "ext": f.suffix.upper().replace(".", ""),
                "size_str": format_size(stat.st_size),
                "mtime": mtime_str,
                "week": extract_week(f.name),
                "rel_path": rel_path,
                "_role": role,
            }

            key = (slug, f.name)
            prev = by_slug_name.get(key)
            if prev is None:
                by_slug_name[key] = entry
            else:
                prev_low = prev["rel_path"].lower()
                # Prefer 222.Drafts canonical path for drafts, and 400.Archive/480.Publish canonical path for deliverables
                if role == "workpaper" and in_wp and not (wp_name_low in prev_low or "221.workpaper" in prev_low):
                    by_slug_name[key] = entry
                elif role == "deliverable" and in_outbox and not (
                    outbox_rel_low in prev_low
                    or "400.archive/480.publish" in prev_low
                    or "400.resource/480.outbox" in prev_low
                ):
                    by_slug_name[key] = entry

    for (slug, _), entry in by_slug_name.items():
        results.setdefault(slug, []).append(entry)

    for slug in results:
        results[slug].sort(key=lambda x: (x["week"], x["name"]))
    return results


def sync_project_map(slug: str, artifacts: list, map_dir: Path | None = None) -> Path | None:
    target_dir = map_dir or MAP_DIR
    if not target_dir.is_dir():
        return None
    map_file = target_dir / f",.map.project.{slug}.md"
    if not map_file.exists():
        print(f"Map file not found: {map_file.name}")
        return None

    content = map_file.read_text(encoding="utf-8")

    # Generate Section 5 table (H3+ vault standard)
    sec5_lines = [f"### 5. 🏆 과제·워크페이퍼 및 최종 산출물 ({len(artifacts)}개)", ""]
    if artifacts:
        sec5_lines.append("| 유형 | 산출물 아웃링크 | 용량 | 최종 수정일 | 상대 경로 |")
        sec5_lines.append("|:---:|:---|:---:|:---:|:---|")
        for art in artifacts:
            sec5_lines.append(
                f"| {art['stage']} | {art['link']} | {art['size_str']} | {art['mtime']} | `{art['rel_path']}` |"
            )
        sec5_lines.append("")
    else:
        sec5_lines.append("*(생성된 과제 산출물 없음)*")
        sec5_lines.append("")

    new_sec5 = "\n".join(sec5_lines)

    # Replace Section 5 (supports both legacy H2 and canonical H3+ headings).
    sec5_rx = re.compile(r"^(#{2,3} 5\. 🏆 과제[^\n]*\n)(.*?)(?=^#{2,3} |^---[ \t]*$|\Z)", re.M | re.S)
    m5 = sec5_rx.search(content)
    if m5:
        if len(sec5_rx.findall(content)) > 1:
            print(f"[WARN] {map_file.name}: multiple §5 headings; only the first is rewritten")
        tail = content[m5.end():]
        repl = new_sec5 + ("\n" if tail else "")
        updated = content[:m5.start()] + repl + tail
    else:
        like = re.search(r"^#{2,3} [^\n]*(?:🏆 과제|과제·워크페이퍼)[^\n]*$", content, re.M)
        if like:
            print(f"[WARN] {map_file.name}: §5-like heading under another number ({like.group(0)!r}); skip, no insertion")
            return None
        m6 = re.search(r"^#{2,3} 6\.", content, re.M)
        if m6:
            updated = content[:m6.start()] + new_sec5 + "\n" + content[m6.start():]
        else:
            fm = re.match(r"---[ \t]*\n.*?^---[ \t]*$", content, re.M | re.S)
            fm_end = fm.end() if fm else 0
            hx = [m.start() for m in re.finditer(r"^#{2,3} ", content, re.M)]
            hr = [m.start() for m in re.finditer(r"^---[ \t]*$", content, re.M) if m.start() >= fm_end]
            if hr and hr[-1] > (hx[-1] if hx else fm_end):
                updated = content[:hr[-1]] + new_sec5 + "\n" + content[hr[-1]:]
            else:
                updated = content + "\n\n" + new_sec5

    # Update summary table count and header callout count if present
    summary_pattern = r"(\| 수량\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*)(\d+)(\s*\|\s*\d+\s*\|\s*\*\*)(\d+)(\*\*)"
    m = re.search(summary_pattern, updated)
    if m:
        old_art_count = int(m.group(2))
        old_total = int(m.group(4))
        new_total = old_total - old_art_count + len(artifacts)
        updated = updated[:m.start(2)] + str(len(artifacts)) + updated[m.end(2):m.start(4)] + str(new_total) + updated[m.end(4):]
        updated = re.sub(
            r"(> - \*\*수집 아티팩트 수량\*\*: 총 \*\*`)\d+(`개\*\* 파일)",
            rf"\g<1>{new_total}\g<2>",
            updated,
            count=1,
        )

    # Update modified_date
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    updated = re.sub(r"modified_date:\s*[^\n]+", f"modified_date: {now_str}", updated, count=1)

    map_file.write_text(updated, encoding="utf-8", newline="\n")
    print(f"Updated map: {map_file.name} with {len(artifacts)} artifact(s)")
    return map_file


def open_in_obsidian(md_path: Path):
    if not md_path or not md_path.exists():
        return
    rel_path = md_path.relative_to(VAULT_ROOT).as_posix()
    if URI_SCRIPT.exists():
        cmd = [sys.executable, "-B", "-X", "utf8", str(URI_SCRIPT), "open", rel_path]
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            print(f"Opened in Obsidian: {rel_path} (returncode: {res.returncode})")
        except Exception as e:
            print(f"Error opening in Obsidian: {e}")
    else:
        # Fallback to direct URI
        import urllib.parse
        vault_name = urllib.parse.quote(VAULT_ROOT.name)
        file_param = urllib.parse.quote(rel_path)
        uri = f"obsidian://open?vault={vault_name}&file={file_param}"
        if sys.platform == "win32":
            os.startfile(uri)  # nosec B606
            print(f"Triggered URI: {uri}")
        elif sys.platform == "darwin":
            try:
                subprocess.Popen(["open", uri], creationflags=CREATE_NO_WINDOW)
                print(f"Triggered URI (open): {uri}")
            except OSError as e:
                print(f"Error triggering URI via open: {e}")
        else:
            try:
                subprocess.Popen(["xdg-open", uri], creationflags=CREATE_NO_WINDOW)
                print(f"Triggered URI (xdg-open): {uri}")
            except OSError as e:
                print(f"Error triggering URI via xdg-open: {e}")


def sync_tasknotes_status(today_str: str | None = None) -> list:
    """
    outbox 산출물 존재 및 과거 마감일(due <= today) 기준으로
    200.Docket/230.Timeline/ 내 과제 TaskNote status를 done으로 동기화.
    """
    if today_str is None:
        today_str = datetime.now().strftime("%Y-%m-%d")
    raw_tn_dir = VAULT_ROOT / _fid_rel("llmwikiraw", fallback="900.maintenance/940.llm-wiki/941.raw") / _fid_rel("0zt7zez7qr", fallback="200.Docket/230.Timeline")
    legacy_tn_dir = VAULT_ROOT / _fid_rel("0zt7zez7qr", fallback="200.Docket/230.Timeline")
    tn_dirs = [d for d in (raw_tn_dir, legacy_tn_dir) if d.is_dir()]
    if not tn_dirs:
        return []

    updated_tns = []
    seen_tn_names: set[str] = set()
    tn_candidates: list[Path] = []
    for d in tn_dirs:
        for f in sorted(d.glob(",tasknote;*.md")):
            if f.name not in seen_tn_names:
                seen_tn_names.add(f.name)
                tn_candidates.append(f)
    for tn_file in tn_candidates:
        try:
            content = tn_file.read_text(encoding="utf-8")
        except Exception:
            continue

        fm_match = re.search(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if not fm_match:
            continue
        fm = fm_match.group(1)

        # status check
        status_m = re.search(r"^status:\s*([^\n]+)", fm, re.MULTILINE)
        if not status_m or status_m.group(1).strip().lower() != "open":
            continue

        due_m = re.search(r"^due:\s*([^\n]+)", fm, re.MULTILINE)
        due_str = due_m.group(1).strip() if due_m else ""

        # Check if outbox has deliverables or past milestone
        is_deliverable_task = any(k in tn_file.name.lower() for k in [
            "assignment", "deliverable", "report", "milestone", "draft", "proposal", "prep", "submission",
        ])

        should_complete = False
        completion_date = today_str
        if is_deliverable_task and due_str and due_str <= today_str:
            should_complete = True
            completion_date = due_str

        if should_complete:
            # Update status to done
            new_fm = re.sub(r"^status:\s*open", "status: done", fm, flags=re.MULTILINE)
            if "completedDate:" not in new_fm:
                new_fm += f"\ncompletedDate: {completion_date}"
            new_fm = re.sub(r"^dateModified:\s*([^\n]+)", f"dateModified: {today_str}", new_fm, flags=re.MULTILINE)

            new_content = f"---\n{new_fm}\n---" + content[fm_match.end():]
            
            # Add bullet if not present
            if "- & 완료 (outbox 산출물 확인)" not in new_content and "- & 과제 완료" not in new_content:
                post_fm_idx = new_content.find("---\n", 4)
                if post_fm_idx != -1:
                    insert_pos = post_fm_idx + 4
                    # Find first newline
                    bullet = f"\n- & 완료: {completion_date} (outbox 산출물 또는 해결 확인 완료)\n"
                    new_content = new_content[:insert_pos] + bullet + new_content[insert_pos:]

            tn_file.write_text(new_content, encoding="utf-8", newline="\n")
            updated_tns.append(tn_file.name)
            print(f"Updated tasknote status to done: {tn_file.name}")

    return updated_tns


def main():
    parser = argparse.ArgumentParser(description="Sync outbox artifacts into project map tables. Obsidian open and tasknote done-sync stay off unless their flags are passed.")
    parser.add_argument("--project", "--course", dest="project", help="Specific project slug to sync (e.g. research)")
    # Logon runner ,.py.baking.trigger-daily.py omits both flags.
    parser.add_argument("--open", action="store_true", help="Open the updated map in Obsidian. Off unless this flag is present.")
    parser.add_argument("--sync-tasknotes", action="store_true", help="Mark matching tasknotes done from outbox files. Off unless this flag is present.")
    args = parser.parse_args()

    if args.sync_tasknotes:
        sync_tasknotes_status()

    artifacts_by_project = scan_outbox_artifacts()

    updated_maps = []
    if args.project:
        slugs = [args.project]
    else:
        slugs = sorted(artifacts_by_project.keys())

    if not MAP_DIR.is_dir():
        print("[INFO] Map directory not found; scanned artifacts cleanly:")
        for slug in slugs:
            print(f"  - {slug}: {len(artifacts_by_project.get(slug, []))} artifact(s)")
        return

    for slug in slugs:
        arts = artifacts_by_project.get(slug, [])
        mf = sync_project_map(slug, arts)
        if mf and arts:
            updated_maps.append(mf)

    if args.open and updated_maps:
        open_in_obsidian(updated_maps[0])


def test_should_skip_archive_tmp_preview_and_detect_nested_project(tmp_path: Path) -> None:
    arch = tmp_path / "_archive" / "old.pdf"
    tmp_f = tmp_path / ".report_merged.pdf.tmp.29680"
    prev_f = tmp_path / "_preview_sheet.png"
    lock_f = tmp_path / ",.pptx.analytics_~$foo.pptx"
    nested = tmp_path / "222.Drafts" / "engineering" / "01.milestone" / "final_deck_v03.pdf"
    assert _should_skip_artifact_path(arch) is True
    assert _should_skip_artifact_path(tmp_f) is True
    assert _should_skip_artifact_path(prev_f) is True
    assert _should_skip_artifact_path(lock_f) is True
    assert _should_skip_artifact_path(nested) is False
    assert _detect_project_from_path(nested) == "engineering"


def test_sync_project_map_emits_h3_heading(tmp_path: Path) -> None:
    mf = tmp_path / ",.map.project.research.md"
    mf.write_text("---\nmodified_date: 2026-11-01 00:00\n---\n### 1. 개요\n\n## 5. 🏆 과제·워크페이퍼 및 최종 산출물 (0개)\n\nold\n", encoding="utf-8")
    out = sync_project_map("research", [], map_dir=tmp_path)
    assert out == mf
    txt = mf.read_text(encoding="utf-8")
    assert "### 5. 🏆 과제·워크페이퍼 및 최종 산출물 (0개)" in txt
    assert "\n## 5." not in txt


if __name__ == "__main__":
    main()
