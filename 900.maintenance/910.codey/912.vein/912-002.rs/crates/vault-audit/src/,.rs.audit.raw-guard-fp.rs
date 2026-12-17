use rayon::prelude::*;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

use crate::RawGuardFingerprint;

pub const GUARDED_DOMAINS: &[&str] = &[
    "000.Inbox",
    "100.Atlas",
    "200.Docket",
    "300.Field",
    "400.Archive",
];

pub const MAP_AND_BASE_DOMAINS: &[&str] = &[
    "000.Inbox",
    "100.Atlas",
    "200.Docket",
    "300.Field",
    "400.Archive",
];

pub const OUTBOX_REL_ROOT: &str = "400.Archive/480.Publish";

pub const RAW_EXEMPT_PREFIXES: &[&str] = &[
    "200.Docket/220.Work/221.Mats",
    "200.Docket/220.Work/222.Drafts",
    "200.Docket/220.Work/223.Deliverables",
    "200.plan/220.tasks/221.workpaper",
    "400.Archive/410.Library/411.Crawls",
    "400.Archive/480.Publish/482.Github",
    "400.resource/480.outbox/482.github",
    "500.Hub",
];

pub const SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".cursor",
    ".gemini",
    ".codex",
    ".grok",
    ".smart-env",
    ".syncthing",
    ".trash",
    "__pycache__",
    "node_modules",
    "917.vendor",
    "914-010.lance",
    "versions",
    "_inbox",
    "_superseded",
    "481-999.log",
    "_folder-notes-from-220-workpaper",
    "_folder-notes-from-230-output",
    "obsidian-llm-wiki-architecture",
    "obsidian-llm-wiki-os",
];

const EXEMPT_DIR_SUBSTRINGS: &[&str] = &[
    "470.private",
    "480.private",
    "410.legacy-archive",
    "_folder-notes-from-220-workpaper",
    "_folder-notes-from-230-output",
    "obsidian-llm-wiki-architecture",
    "obsidian-llm-wiki-os",
];

fn ends_with_ascii_ci(s: &str, suffix: &str) -> bool {
    let sb = s.as_bytes();
    let suffb = suffix.as_bytes();
    sb.len() >= suffb.len() && sb[sb.len() - suffb.len()..].eq_ignore_ascii_case(suffb)
}

fn starts_with_path_prefix_ci(norm: &str, pfx: &str) -> bool {
    if norm.eq_ignore_ascii_case(pfx) {
        return true;
    }
    norm.len() > pfx.len()
        && norm.is_char_boundary(pfx.len())
        && norm[..pfx.len()].eq_ignore_ascii_case(pfx)
        && norm.as_bytes().get(pfx.len()) == Some(&b'/')
}

pub(crate) fn is_skipped_dir_name(name: &str) -> bool {
    SKIP_DIRS.contains(&name) || name.starts_with('.') || name.ends_with("_files")
}

pub(crate) fn is_outbox_rel(rel_str: &str) -> bool {
    let norm = rel_str.replace('\\', "/");
    let norm = norm.trim_matches('/');
    starts_with_path_prefix_ci(norm, OUTBOX_REL_ROOT)
}

pub(crate) fn is_exempt_rel_dir(rel_dir: &str) -> bool {
    let norm = rel_dir.replace('\\', "/");
    let norm = norm.trim_matches('/');
    let norm_low = norm.to_ascii_lowercase();
    if EXEMPT_DIR_SUBSTRINGS
        .iter()
        .any(|seg| norm_low.contains(&seg.to_ascii_lowercase()))
    {
        return true;
    }
    for &pfx in RAW_EXEMPT_PREFIXES {
        if starts_with_path_prefix_ci(norm, pfx) {
            return true;
        }
    }
    false
}

/// Exact parity with `,.code-harness.raw-guard.py::is_surface_allowed_file`.
pub(crate) fn is_surface_allowed_file(dir_name: &str, file_name: &str) -> bool {
    if matches!(
        file_name,
        ".gitkeep" | "desktop.ini" | ".stignore" | "AGENTS.md" | "README.md" | "SKILL.md"
    ) {
        return true;
    }
    if ends_with_ascii_ci(file_name, ".annot.json") {
        return true;
    }
    if file_name
        .strip_suffix(".md")
        .or_else(|| file_name.strip_suffix(".MD"))
        .is_some_and(|stem| stem.eq_ignore_ascii_case(dir_name))
    {
        return true;
    }
    if file_name.starts_with(",.map.")
        || file_name.starts_with(",.base.")
        || file_name.starts_with(",.ui.")
        || file_name.starts_with(",.dashboard.")
    {
        return true;
    }
    let ext = Path::new(file_name).extension().and_then(|e| e.to_str());
    if ext.is_some_and(|e| e.eq_ignore_ascii_case("base")) {
        return true;
    }
    if !ext.is_some_and(|e| e.eq_ignore_ascii_case("md")) {
        return true;
    }
    false
}

fn phys_is_dir(p: &Path) -> bool {
    fs::symlink_metadata(p).map(|m| m.is_dir()).unwrap_or(false)
}

fn mtime_ns(meta: &fs::Metadata) -> u128 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_nanos())
        .unwrap_or(0)
}

fn walk_surface_strays(dir: &Path, rel_dir: &str, dir_name: &str) -> Vec<String> {
    if is_exempt_rel_dir(rel_dir) || is_outbox_rel(rel_dir) {
        return Vec::new();
    }
    let Ok(read_dir) = fs::read_dir(dir) else {
        return Vec::new();
    };

    let mut subdirs: Vec<(PathBuf, String, String)> = Vec::new();
    let mut found_stray = false;

    for entry in read_dir.flatten() {
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        let name = entry.file_name().to_string_lossy().into_owned();
        let entry_path = entry.path();
        if ft.is_dir() {
            if !is_skipped_dir_name(&name) {
                let child_rel = format!("{rel_dir}/{name}");
                subdirs.push((entry_path, child_rel, name));
            }
        } else if !found_stray {
            let is_file = ft.is_file() || (ft.is_symlink() && entry_path.is_file());
            if is_file && !is_surface_allowed_file(dir_name, &name) {
                found_stray = true;
            }
        }
    }

    let mut out: Vec<String> = subdirs
        .into_par_iter()
        .flat_map(|(path, child_rel, child_name)| {
            walk_surface_strays(&path, &child_rel, &child_name)
        })
        .collect();

    if found_stray {
        out.push(rel_dir.to_string());
    }
    out
}

fn walk_raw_dir_fp(dir: &Path, rel_dir: &str) -> Vec<(String, (usize, u128))> {
    let Ok(read_dir) = fs::read_dir(dir) else {
        return Vec::new();
    };

    let mut subdirs: Vec<(PathBuf, String)> = Vec::new();
    let mut md_count: usize = 0;
    let mut max_mt: u128 = 0;

    for entry in read_dir.flatten() {
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        let name = entry.file_name().to_string_lossy().into_owned();
        let entry_path = entry.path();
        if ft.is_dir() {
            if !is_skipped_dir_name(&name) {
                let child_rel = format!("{rel_dir}/{name}");
                subdirs.push((entry_path, child_rel));
            }
            continue;
        }
        // In Python `os.walk(..., followlinks=False)`, symlinks to directories are excluded from `filenames`.
        if ft.is_symlink() && entry_path.is_dir() {
            continue;
        }
        if !name.ends_with(".md") {
            continue;
        }
        if let Ok(meta) = fs::metadata(&entry_path) {
            md_count += 1;
            let mt = mtime_ns(&meta);
            if mt > max_mt {
                max_mt = mt;
            }
        }
    }

    let mut entries: Vec<(String, (usize, u128))> = subdirs
        .into_par_iter()
        .flat_map(|(path, child_rel)| walk_raw_dir_fp(&path, &child_rel))
        .collect();

    entries.push((rel_dir.to_string(), (md_count, max_mt)));
    entries
}

fn walk_outbox_surface_fp(
    dir: &Path,
    rel_dir: &str,
    dir_name: &str,
) -> Vec<(String, (usize, u128))> {
    let Ok(read_dir) = fs::read_dir(dir) else {
        return Vec::new();
    };

    let mut subdirs: Vec<(PathBuf, String, String)> = Vec::new();
    let mut s_cnt: usize = 0;
    let mut s_mt: u128 = 0;

    for entry in read_dir.flatten() {
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        let name = entry.file_name().to_string_lossy().into_owned();
        let entry_path = entry.path();
        if ft.is_dir() {
            if !is_skipped_dir_name(&name) {
                let child_rel = format!("{rel_dir}/{name}");
                subdirs.push((entry_path, child_rel, name));
            }
            continue;
        }
        if ft.is_symlink() && entry_path.is_dir() {
            continue;
        }
        if name.starts_with(",.map.")
            || name.starts_with(",.base.")
            || name.starts_with(",.ui.")
            || name.starts_with(",.dashboard.")
            || name.ends_with(".base")
        {
            continue;
        }
        if matches!(
            name.as_str(),
            ".gitkeep" | "desktop.ini" | ".stignore" | "AGENTS.md" | "README.md" | "SKILL.md"
        ) || name.strip_suffix(".md") == Some(dir_name)
        {
            continue;
        }
        if let Ok(meta) = fs::metadata(&entry_path) {
            s_cnt += 1;
            let mt = mtime_ns(&meta);
            if mt > s_mt {
                s_mt = mt;
            }
        }
    }

    let mut entries: Vec<(String, (usize, u128))> = subdirs
        .into_par_iter()
        .flat_map(|(path, child_rel, child_name)| {
            walk_outbox_surface_fp(&path, &child_rel, &child_name)
        })
        .collect();

    entries.push((rel_dir.to_string(), (s_cnt, s_mt)));
    entries
}

type FolderFpMap = HashMap<String, (usize, u128)>;
type DomainScanResult = (FolderFpMap, Vec<String>);

/// Exact parity with `,.code-harness.raw-guard.py::_compute_raw_and_surface_fingerprint()`.
pub fn compute_raw_guard_fingerprint(vault: &Path) -> RawGuardFingerprint {
    let raw_root = vault
        .join("900.maintenance")
        .join("940.llm-wiki")
        .join("941.raw");

    let per_domain: Vec<DomainScanResult> = MAP_AND_BASE_DOMAINS
        .par_iter()
        .map(|&top_folder| {
            let mut local_fp: FolderFpMap = HashMap::new();
            let mut local_strays: Vec<String> = Vec::new();

            let top_path = vault.join(top_folder);
            if GUARDED_DOMAINS.contains(&top_folder) && top_path.is_dir() {
                local_strays = walk_surface_strays(&top_path, top_folder, top_folder);
            }

            let raw_top = raw_root.join(top_folder);
            if phys_is_dir(&raw_top) {
                for (rel_dir, stats) in walk_raw_dir_fp(&raw_top, top_folder) {
                    local_fp.insert(rel_dir, stats);
                }
            }

            if top_folder.eq_ignore_ascii_case("400.Archive") {
                let outbox_fp_top = vault.join(OUTBOX_REL_ROOT);
                if outbox_fp_top.is_dir() {
                    for (rel_dir, (s_cnt, s_mt)) in
                        walk_outbox_surface_fp(&outbox_fp_top, OUTBOX_REL_ROOT, "480.Publish")
                    {
                        let (prev_cnt, prev_mt) = local_fp.get(&rel_dir).copied().unwrap_or((0, 0));
                        local_fp.insert(rel_dir, (prev_cnt + s_cnt, prev_mt.max(s_mt)));
                    }
                }
            }

            (local_fp, local_strays)
        })
        .collect();

    let mut folder_fp: HashMap<String, (usize, u128)> = HashMap::new();
    let mut stray_dirs: Vec<String> = Vec::new();

    for (local_fp, local_strays) in per_domain {
        folder_fp.extend(local_fp);
        stray_dirs.extend(local_strays);
    }

    stray_dirs.sort();
    stray_dirs.dedup();

    RawGuardFingerprint {
        folder_fp,
        stray_dirs,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempVault(PathBuf);

    impl TempVault {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_rawguard_{tag}_{}_{}",
                std::process::id(),
                id
            ));
            let _ = fs::remove_dir_all(&dir);
            fs::create_dir_all(&dir).expect("create temp vault");
            Self(dir)
        }

        fn path(&self) -> &Path {
            &self.0
        }
    }

    impl Drop for TempVault {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn test_surface_allowed_and_exempt_rules() {
        assert!(is_surface_allowed_file("110.Science", "110.Science.md"));
        assert!(is_surface_allowed_file("110.Science", "110.science.md"));
        assert!(is_surface_allowed_file("110.Science", ",.map.science.md"));
        assert!(is_surface_allowed_file(
            "110.Science",
            ",.base.science.base"
        ));
        assert!(is_surface_allowed_file("110.Science", "custom.BASE"));
        assert!(is_surface_allowed_file("110.Science", "AGENTS.md"));
        assert!(is_surface_allowed_file("110.Science", "photo.png"));
        assert!(is_surface_allowed_file("110.Science", "note.annot.json"));
        assert!(!is_surface_allowed_file(
            "110.Science",
            ",n_sci,,phys;leak.note.md"
        ));
        assert!(!is_surface_allowed_file("110.Science", "random.md"));

        assert!(is_exempt_rel_dir("200.Docket/220.Work/221.Mats"));
        assert!(is_exempt_rel_dir("200.Docket/220.Work/221.Mats/sub"));
        assert!(is_exempt_rel_dir("200.docket/220.work/221.mats/sub"));
        assert!(is_exempt_rel_dir("200.Docket/220.Work/222.Drafts"));
        assert!(is_exempt_rel_dir("200.Docket/220.Work/222.Drafts/sub"));
        assert!(is_exempt_rel_dir("200.docket/220.work/222.drafts/sub"));
        assert!(is_exempt_rel_dir("200.Docket/220.Work/223.Deliverables"));
        assert!(is_exempt_rel_dir("200.docket/220.work/223.deliverables/final"));
        assert!(is_exempt_rel_dir("400.Archive/410.Library/411.Crawls"));
        assert!(is_exempt_rel_dir("400.archive/410.library/411.crawls/web"));
        assert!(is_exempt_rel_dir("400.Archive/480.Publish/482.Github"));
        assert!(is_exempt_rel_dir("400.archive/480.publish/482.github/repo"));
        assert!(is_exempt_rel_dir("500.Hub"));
        assert!(is_exempt_rel_dir("400.Archive/410.legacy-archive/foo"));
        assert!(is_exempt_rel_dir("400.Archive/470.private/keys"));
        assert!(!is_exempt_rel_dir("200.Docket/210.Routine"));
        assert!(!is_exempt_rel_dir("400.Archive/410.Library/412.Records"));
        assert!(!is_exempt_rel_dir("100.Atlas/110.Science"));
        assert!(is_outbox_rel("400.Archive/480.Publish"));
        assert!(is_outbox_rel("400.Archive/480.Publish/481.Deliverables"));
        assert!(is_outbox_rel("400.archive/480.publish/481.deliverables"));
        assert!(is_skipped_dir_name(".obsidian"));
        assert!(is_skipped_dir_name("page_files"));
        assert!(is_skipped_dir_name("_superseded"));
    }

    #[test]
    fn test_compute_raw_guard_fingerprint_empty_dirs_strays_and_outbox_merge() {
        let tv = TempVault::new("full");
        let v = tv.path();

        // Surface dirs: one clean, one stray, one exempt drafts workpaper, one skipped _files.
        let s_clean = v.join("100.Atlas/110.Science");
        let s_stray = v.join("100.Atlas/120.Humanities");
        let s_exempt = v.join("200.Docket/220.Work/222.Drafts/sub");
        let s_skipped = v.join("100.Atlas/saved_files");
        fs::create_dir_all(&s_clean).unwrap();
        fs::create_dir_all(&s_stray).unwrap();
        fs::create_dir_all(&s_exempt).unwrap();
        fs::create_dir_all(&s_skipped).unwrap();

        fs::write(s_clean.join("110.Science.md"), "folder note").unwrap();
        fs::write(s_clean.join(",.map.sci.md"), "map").unwrap();
        fs::write(s_clean.join("diagram.png"), "binary").unwrap();
        fs::write(s_stray.join("stray.md"), "stray note").unwrap();
        fs::write(s_exempt.join("draft.md"), "exempt drafts").unwrap();
        fs::write(s_skipped.join("ignored.md"), "skipped dir").unwrap();

        // Raw dirs: include empty dir (must appear as (0, 0)), populated dir, and publish raw mirror.
        let raw_root = v.join("900.maintenance/940.llm-wiki/941.raw");
        let raw_empty = raw_root.join("100.Atlas/empty_sub");
        let raw_sci = raw_root.join("100.Atlas/110.Science");
        let raw_outbox = raw_root.join("400.Archive/480.Publish/481.Deliverables");
        fs::create_dir_all(&raw_empty).unwrap();
        fs::create_dir_all(&raw_sci).unwrap();
        fs::create_dir_all(&raw_outbox).unwrap();

        fs::write(raw_sci.join("a.md"), "note a").unwrap();
        fs::write(raw_sci.join("ignored.txt"), "non-md").unwrap();
        fs::write(raw_outbox.join("summary.md"), "raw publish md").unwrap();

        // Surface publish: should merge count & max mtime into folder_fp (and NOT be flagged as stray).
        let surf_outbox = v.join("400.Archive/480.Publish/481.Deliverables");
        fs::create_dir_all(&surf_outbox).unwrap();
        fs::write(
            surf_outbox.join("481.Deliverables.md"),
            "folder note excluded",
        )
        .unwrap();
        fs::write(surf_outbox.join(",.map.uni.md"), "map excluded").unwrap();
        fs::write(surf_outbox.join("report.pdf"), "pdf deliverable").unwrap();
        fs::write(surf_outbox.join("slides.pptx"), "pptx deliverable").unwrap();

        let fp = compute_raw_guard_fingerprint(v);

        assert_eq!(fp.stray_dirs, vec!["100.Atlas/120.Humanities".to_string()]);

        // Every visited raw directory must exist in folder_fp, including empty dirs with (0, 0).
        assert_eq!(fp.folder_fp.get("100.Atlas"), Some(&(0, 0)));
        assert_eq!(fp.folder_fp.get("100.Atlas/empty_sub"), Some(&(0, 0)));

        let sci_fp = fp.folder_fp.get("100.Atlas/110.Science").expect("sci fp");
        assert_eq!(sci_fp.0, 1);
        assert!(sci_fp.1 > 0);

        // Publish merged: 1 raw md + 2 surface deliverables (pdf + pptx) = 3.
        let outbox_fp = fp
            .folder_fp
            .get("400.Archive/480.Publish/481.Deliverables")
            .expect("outbox fp");
        assert_eq!(outbox_fp.0, 3);
        assert!(outbox_fp.1 > 0);

        // Parent publish dir was also visited (0 files).
        assert_eq!(fp.folder_fp.get("400.Archive/480.Publish"), Some(&(0, 0)));
    }

    #[test]
    fn test_all_canonical_raw_exempt_prefixes_never_flagged_as_strays() {
        let tv = TempVault::new("all_exempt");
        let v = tv.path();

        let exempt_dirs = [
            "200.Docket/220.Work/221.Mats",
            "200.Docket/220.Work/221.Mats/nested",
            "200.Docket/220.Work/222.Drafts",
            "200.Docket/220.Work/222.Drafts/nested",
            "200.Docket/220.Work/223.Deliverables",
            "200.Docket/220.Work/223.Deliverables/nested",
            "400.Archive/410.Library/411.Crawls",
            "400.Archive/410.Library/411.Crawls/nested",
            "400.Archive/480.Publish/482.Github",
            "400.Archive/480.Publish/482.Github/nested",
        ];
        for rel in exempt_dirs {
            let dir = v.join(rel);
            fs::create_dir_all(&dir).unwrap();
            fs::write(dir.join("regular-note.md"), "# Exempt note\n").unwrap();
        }

        // Control: a non-exempt surface directory MUST still be flagged as a stray.
        let non_exempt = v.join("400.Archive/410.Library/412.Records");
        fs::create_dir_all(&non_exempt).unwrap();
        fs::write(non_exempt.join("stray-record.md"), "# Stray\n").unwrap();

        let fp = compute_raw_guard_fingerprint(v);
        assert_eq!(
            fp.stray_dirs,
            vec!["400.Archive/410.Library/412.Records".to_string()],
            "none of the 5 canonical RAW_EXEMPT_PREFIXES may be flagged as stray_dirs"
        );
    }
}
