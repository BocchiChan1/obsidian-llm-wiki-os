use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::{Regex, RegexSet, RegexSetBuilder};
use serde::Serialize;
use std::borrow::Cow;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use vault_core::folder_id::{dir_by_id, name_by_id};
use vault_core::{normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

/// Static `WALK_SKIP_DIRS` from `,.code-harness.path-healer.py` (live folders resolved via `folder_id::name_by_id`).
pub const DEFAULT_WALK_SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".cursor",
    ".grok",
    ".makemd",
    ".smart-env",
    ".syncthing",
    ".trash",
    ".vscode",
    "__pycache__",
    "node_modules",
    ".node_modules",
    "vault_chunks.lance",
    "914-009.onnx",
    "914-010.lance",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "vendor",
    "_runtime",
    "npm-cache",
    "948.mistake",    // R-FID-EXEMPT: retired-folder-guard
    "410.legacy-archive", // R-FID-EXEMPT: retired-folder-guard
    "950.UI",         // R-FID-EXEMPT: retired-folder-guard
    "951.map",        // R-FID-EXEMPT: retired-folder-guard
    "952.homepage",   // R-FID-EXEMPT: retired-folder-guard
];

/// Resolved default walk skip dirs for `vault`, combining static entries with permanent folder `file_id`s.
pub fn default_walk_skip_dirs(vault: &Path) -> Vec<String> {
    let mut dirs: Vec<String> = DEFAULT_WALK_SKIP_DIRS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    dirs.push(name_by_id(vault, "epnk3p2mt8", "912-011.npz"));
    dirs.push(name_by_id(vault, "fncb0becba", "919.logs"));
    dirs.push(name_by_id(vault, "wgw68p7akm", "911.test"));
    dirs.push(name_by_id(vault, "0ttyzm09eu", "928.custom"));
    dirs.push(name_by_id(vault, "5tewnjdbnu", "939.logs"));
    dirs
}

/// Exact `PROTECTED_FILENAMES` from `,.code-harness.path-healer.py`.
pub const DEFAULT_PROTECTED_FILENAMES: &[&str] = &[
    ",.ps1.cli.herdr-tabs.ps1",
    "herdr-tabs.ps1",
    ",.py.herdr.activate-session-cli.py",
    "VAULT.md",
    "space.md",
    "AGENTS.md",
    "CLAUDE.md",
    "GROK.md",
    "GEMINI.md",
    "CODEX.md",
    "CURSOR.md",
    "OPENCODE.md",
    "INSTRUCTION.md",
    ",.code-harness.path-healer.py",
    ",.test.code-harness.path-healer.py",
    ",.code-harness.folder-resolver.py",
    ",.test.code-harness.folder-resolver.py",
    ",.code-harness.virtual-fs.py",
    ",.test.code-harness.virtual-fs.py",
    ",.code-harness.fault-tolerance.py",
    ",.test.code-harness.fault-tolerance.py",
    ",.code-harness.safety-governor.py",
    ",.code-harness.safety-governor.shadow.py",
    ",.test.code-harness.safety-governor.py",
    ",.code-harness.sentinel.py",
    ",.test.code-harness.sentinel.py",
    ",.code-harness.recovery-harness.py",
    ",.code-harness.harness.py",
    ",.code-harness.test-gate.py",
    ",.code-harness.outcome-verifier.py",
    ",.code-harness.smoke-verifier.py",
    ",.code-harness.raw-guard.py",
    ",.test.code-harness.raw-guard.py",
    ",.json.stignore-spec.json",
    ",.json.sync-ban-file-ids.json",
    ".stignore",
    ".stignore-shared",
    ",.code-harness.mobile-sync-governor.py",
    "mobile-sync-governor.py",
];

/// Exact `EXEMPT_GUARD_OR_MIGRATION_SCRIPTS` from `,.code-harness.path-healer.py`.
pub const DEFAULT_EXEMPT_GUARD_OR_MIGRATION_SCRIPTS: &[&str] = &[
    ",.py.code-harness.daily-mesh-audit.py",
    ",.py.gemini.hook.shell-guard.py",
    ",.py.test.protocol-gate.py",
    ",.py.maintenance.autonomous-loop.py",
    ",.py.test.update-custom-prompts-900-maintenance.py",
];

/// Extensions scanned by `scan_and_heal_codey()` (without leading dot).
pub const CODEY_TARGET_EXTS: &[&str] = &["py", "bat", "ps1", "vbs", "xml", "json"];

/// Static retired/unmapped path segments that unconditionally protect a file in `is_protected_path()`.
pub const STATIC_PROTECTED_PATH_SEGMENTS: &[&str] = &[
    "948.mistake", // R-FID-EXEMPT: retired-folder-guard
];

fn resolved_protected_segments(vault: &Path) -> HashSet<String> {
    let mut set: HashSet<String> = STATIC_PROTECTED_PATH_SEGMENTS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    set.insert(name_by_id(vault, "wgw68p7akm", "911.test"));
    set.insert(name_by_id(vault, "0ttyzm09eu", "928.custom"));
    set.insert(name_by_id(vault, "5tewnjdbnu", "939.logs"));
    set
}

/// Exact `_GUARD_SPEC_PLANE_RE` from `,.code-harness.path-healer.py` lines 1008-1011.
static GUARD_SPEC_PLANE_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?si)#\s*@spec-list:start\b.*?#\s*-\s*plane\s*:\s*guard\b.*?#\s*@spec-list:end\b")
        .expect("valid guard spec plane regex")
});

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct FilenameIndexResult {
    pub entries: HashMap<String, Vec<String>>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct PathHealerCodeyScanReport {
    pub scanned_files: usize,
    pub dirty_rel_paths: Vec<String>,
    pub skipped_protected: usize,
}

fn canon_stripped(p: &Path) -> PathBuf {
    strip_win_verbatim(&fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf()))
}

fn rel_posix(base: &Path, path: &Path) -> Option<String> {
    if let Ok(rel) = path.strip_prefix(base) {
        return Some(normalize_slash(&rel.to_string_lossy()));
    }
    let b_str = normalize_slash(&base.to_string_lossy());
    let p_str = normalize_slash(&path.to_string_lossy());
    let b_low = b_str.trim_end_matches('/').to_lowercase();
    let p_low = p_str.to_lowercase();
    if p_low.starts_with(&format!("{b_low}/")) {
        if let Some(rest) = p_str.get(b_low.len() + 1..) {
            return Some(rest.to_string());
        }
    }
    if p_low == b_low {
        return Some(String::new());
    }
    None
}

fn ends_with_ascii_ci(name: &str, suffix: &[u8]) -> bool {
    let b = name.as_bytes();
    b.len() >= suffix.len() && b[b.len() - suffix.len()..].eq_ignore_ascii_case(suffix)
}

fn is_skipped_dir_name(name: &str, skip_set: &HashSet<&str>) -> bool {
    name.starts_with('.') || skip_set.contains(name)
}

/// Parallel 2-level fanout directory walker that mirrors `os.walk` with
/// `dirs[:] = [d for d in dirs if d not in skip_set and not d.startswith(".")]`.
fn walk_files_parallel(root: &Path, skip_set: &HashSet<&str>) -> Vec<PathBuf> {
    if !root.is_dir() {
        return Vec::new();
    }

    let mut level0_files = Vec::new();
    let mut level1_dirs = Vec::new();

    if let Ok(rd) = fs::read_dir(root) {
        for entry in rd.flatten() {
            let Ok(ft) = entry.file_type() else {
                continue;
            };
            let path = entry.path();
            if ft.is_file() {
                level0_files.push(path);
            } else if ft.is_dir() {
                let name = entry.file_name();
                let name_s = name.to_string_lossy();
                if !is_skipped_dir_name(&name_s, skip_set) {
                    level1_dirs.push(path);
                }
            }
        }
    }

    let level1_split: Vec<(Vec<PathBuf>, Vec<PathBuf>)> = level1_dirs
        .par_iter()
        .map(|d1| {
            let mut files = Vec::new();
            let mut dirs = Vec::new();
            if let Ok(rd) = fs::read_dir(d1) {
                for entry in rd.flatten() {
                    let Ok(ft) = entry.file_type() else {
                        continue;
                    };
                    let path = entry.path();
                    if ft.is_file() {
                        files.push(path);
                    } else if ft.is_dir() {
                        let name = entry.file_name();
                        let name_s = name.to_string_lossy();
                        if !is_skipped_dir_name(&name_s, skip_set) {
                            dirs.push(path);
                        }
                    }
                }
            }
            (files, dirs)
        })
        .collect();

    let mut level2_dirs = Vec::new();
    for (mut files, mut dirs) in level1_split {
        level0_files.append(&mut files);
        level2_dirs.append(&mut dirs);
    }

    let mut deep_files: Vec<PathBuf> = level2_dirs
        .par_iter()
        .flat_map_iter(|d2| {
            WalkDir::new(d2)
                .into_iter()
                .filter_entry(|e| {
                    if e.depth() == 0 {
                        return true;
                    }
                    if e.file_type().is_dir() {
                        return !is_skipped_dir_name(&e.file_name().to_string_lossy(), skip_set);
                    }
                    true
                })
                .flatten()
                .filter(|e| e.file_type().is_file())
                .map(|e| e.into_path())
                .collect::<Vec<_>>()
        })
        .collect();

    level0_files.append(&mut deep_files);
    level0_files
}

fn push_dedup_sorted(entries: &mut HashMap<String, Vec<String>>, key: String, rel: &str) {
    let list = entries.entry(key).or_default();
    if list.last().map(|s| s.as_str()) != Some(rel) {
        list.push(rel.to_string());
    }
}

/// Parallel vault filename index mirroring `,.code-harness.path-healer.py::_build_filename_index()`.
///
/// Walks `vault`, skipping `skip_dirs` and any dot-prefixed directory (`d.starts_with('.')`).
/// Inserts vault-relative POSIX paths under `fname`, `fname.to_lowercase()`, and for `.md` files
/// also under `stem` (`fname[:-3]`) and `stem.to_lowercase()`. Each bucket is sorted deterministically
/// without duplicate identical paths.
pub fn build_vault_filename_index(vault: &Path, skip_dirs: &[String]) -> FilenameIndexResult {
    if !vault.is_dir() {
        return FilenameIndexResult::default();
    }
    let vault_canon = canon_stripped(vault);
    let skip_set: HashSet<&str> = skip_dirs.iter().map(|s| s.as_str()).collect();

    let all_files = walk_files_parallel(&vault_canon, &skip_set);

    let mut rel_items: Vec<(String, String)> = all_files
        .par_iter()
        .filter_map(|path| {
            let fname = path.file_name()?.to_string_lossy().into_owned();
            let rel = rel_posix(&vault_canon, path)?;
            Some((rel, fname))
        })
        .collect();

    rel_items.sort_by(|a, b| a.0.cmp(&b.0));

    let mut entries: HashMap<String, Vec<String>> = HashMap::with_capacity(rel_items.len() * 2);
    for (rel, fname) in rel_items {
        let fname_low = fname.to_lowercase();
        let is_md = ends_with_ascii_ci(&fname, b".md");
        push_dedup_sorted(&mut entries, fname.clone(), &rel);
        if fname_low != fname {
            push_dedup_sorted(&mut entries, fname_low, &rel);
        }
        if is_md {
            let stem = &fname[..fname.len() - 3];
            let stem_low = stem.to_lowercase();
            push_dedup_sorted(&mut entries, stem.to_string(), &rel);
            if stem_low != stem {
                push_dedup_sorted(&mut entries, stem_low, &rel);
            }
        }
    }

    FilenameIndexResult { entries }
}

/// Decode first `max_chars` Unicode characters ignoring invalid UTF-8 bytes,
/// matching Python `path.read_text(encoding="utf-8", errors="ignore")[:3072]`.
fn decode_utf8_ignore_head(bytes: &[u8], max_chars: usize) -> String {
    let mut out = String::with_capacity(max_chars.min(bytes.len()));
    let mut char_count = 0usize;
    let mut rest = bytes;
    while !rest.is_empty() && char_count < max_chars {
        match std::str::from_utf8(rest) {
            Ok(valid) => {
                for ch in valid.chars().take(max_chars - char_count) {
                    out.push(ch);
                }
                break;
            }
            Err(err) => {
                let valid_len = err.valid_up_to();
                if valid_len > 0 {
                    if let Ok(valid) = std::str::from_utf8(&rest[..valid_len]) {
                        for ch in valid.chars().take(max_chars - char_count) {
                            out.push(ch);
                            char_count += 1;
                        }
                    }
                }
                let skip = err.error_len().unwrap_or(rest.len() - valid_len);
                rest = &rest[valid_len + skip..];
            }
        }
    }
    out
}

/// Decode file bytes matching Python `_read_file_preserving_encoding()` so UTF-16 Task Scheduler
/// XMLs (`0xFF 0xFE` / `0xFE 0xFF`), UTF-8 BOM, and UTF-8/CP949 ASCII tokens never false-negative.
fn decode_file_bytes_for_scan(raw: &[u8]) -> Cow<'_, str> {
    if raw.len() >= 2 && raw[0] == 0xFF && raw[1] == 0xFE {
        let units = raw[2..]
            .as_chunks::<2>()
            .0
            .iter()
            .map(|c| u16::from_le_bytes(*c));
        let decoded: String = char::decode_utf16(units)
            .map(|r| r.unwrap_or('\u{FFFD}'))
            .collect();
        return Cow::Owned(decoded);
    }
    if raw.len() >= 2 && raw[0] == 0xFE && raw[1] == 0xFF {
        let units = raw[2..]
            .as_chunks::<2>()
            .0
            .iter()
            .map(|c| u16::from_be_bytes(*c));
        let decoded: String = char::decode_utf16(units)
            .map(|r| r.unwrap_or('\u{FFFD}'))
            .collect();
        return Cow::Owned(decoded);
    }
    let slice = if raw.starts_with(&[0xEF, 0xBB, 0xBF]) {
        &raw[3..]
    } else {
        raw
    };
    String::from_utf8_lossy(slice)
}

fn is_target_codey_ext(path: &Path) -> bool {
    let Some(ext) = path.extension().and_then(|e| e.to_str()) else {
        return false;
    };
    CODEY_TARGET_EXTS
        .iter()
        .any(|allowed| ext.eq_ignore_ascii_case(allowed))
}

fn is_py_ext(path: &Path) -> bool {
    path.extension()
        .and_then(|e| e.to_str())
        .map(|e| e.eq_ignore_ascii_case("py"))
        .unwrap_or(false)
}

fn is_statically_protected(
    fname: &str,
    rel: &str,
    protected_set: &HashSet<&str>,
    protected_segments: &HashSet<String>,
) -> bool {
    if protected_set.contains(fname) {
        return true;
    }
    let fname_low = fname.to_lowercase();
    if fname_low.ends_with(".shadow.py") || fname_low.contains(".shadow.") {
        return true;
    }
    for part in rel.split('/') {
        if protected_segments.contains(part) {
            return true;
        }
    }
    false
}

enum NeedleMatcher {
    Empty,
    Set(RegexSet),
    Fallback {
        literals_lower: Vec<String>,
        regexes: Vec<Regex>,
    },
}

impl NeedleMatcher {
    /// Build a case-insensitive matcher from `needles`.
    /// Plain entries are matched literally (`regex::escape`) to guarantee zero false negatives on
    /// metacharacters like `parents[4]`, `911-00\d`, and `.`. Entries prefixed with `"re:"` are
    /// compiled as regex triggers (falling back to literal if invalid).
    fn from_needles(needles: &[String]) -> Self {
        let mut patterns: Vec<String> = Vec::new();
        let mut literals_lower: Vec<String> = Vec::new();
        let mut regexes: Vec<Regex> = Vec::new();
        let mut all_ascii = true;
        let mut has_regex = false;

        for raw in needles {
            if raw.is_empty() {
                continue;
            }
            if let Some(pat) = raw.strip_prefix("re:") {
                if !pat.is_empty() {
                    if let Ok(re) = regex::RegexBuilder::new(pat).case_insensitive(true).build() {
                        patterns.push(pat.to_string());
                        regexes.push(re);
                        has_regex = true;
                        if !pat.is_ascii() {
                            all_ascii = false;
                        }
                        continue;
                    }
                }
            }
            if !raw.is_ascii() {
                all_ascii = false;
            }
            patterns.push(regex::escape(raw));
            literals_lower.push(raw.to_lowercase());
        }

        if patterns.is_empty() {
            return NeedleMatcher::Empty;
        }

        match RegexSetBuilder::new(&patterns)
            .case_insensitive(true)
            .unicode(!all_ascii || has_regex)
            .size_limit(1 << 25)
            .build()
        {
            Ok(set) => NeedleMatcher::Set(set),
            Err(_) => NeedleMatcher::Fallback {
                literals_lower,
                regexes,
            },
        }
    }

    fn is_empty(&self) -> bool {
        matches!(self, NeedleMatcher::Empty)
    }

    fn is_match(&self, text: &str) -> bool {
        match self {
            NeedleMatcher::Empty => false,
            NeedleMatcher::Set(set) => set.is_match(text),
            NeedleMatcher::Fallback {
                literals_lower,
                regexes,
            } => {
                if regexes.iter().any(|re| re.is_match(text)) {
                    return true;
                }
                let low = text.to_lowercase();
                literals_lower.iter().any(|lit| low.contains(lit.as_str()))
            }
        }
    }
}

enum FileScanOutcome {
    SkippedProtected,
    Clean,
    Dirty(String),
}

/// Parallel prefilter scanner mirroring `,.code-harness.path-healer.py::scan_and_heal_codey()`.
///
/// Walks `vault/900.maintenance/910.codey` (skipping `skip_dirs` and dot-dirs), filters to
/// `{.py, .bat, .ps1, .vbs, .xml, .json}`, applies exact `is_protected_path()` semantics
/// (`protected_names`, `.shadow.py`/`.shadow.`, path segments `{911.test, 928.custom, 948.mistake,
/// 939.logs}`, and `_GUARD_SPEC_PLANE_RE` on the first 3072 characters of `.py` files), and runs a
/// multi-core case-insensitive needle/regex scan across all non-protected candidates (including
/// UTF-16 Task Scheduler XMLs).
pub fn scan_path_healer_codey_dirty(
    vault: &Path,
    skip_dirs: &[String],
    protected_names: &[String],
    needles: &[String],
) -> PathHealerCodeyScanReport {
    let codey_dir = dir_by_id(vault, "qonfiizlgk", "900.maintenance/910.codey");
    if !codey_dir.is_dir() {
        return PathHealerCodeyScanReport::default();
    }

    let vault_canon = canon_stripped(vault);
    let codey_canon = canon_stripped(&codey_dir);
    let skip_set: HashSet<&str> = skip_dirs.iter().map(|s| s.as_str()).collect();
    let protected_set: HashSet<&str> = protected_names.iter().map(|s| s.as_str()).collect();
    let protected_segments = resolved_protected_segments(&vault_canon);
    let matcher = NeedleMatcher::from_needles(needles);

    let candidates: Vec<PathBuf> = walk_files_parallel(&codey_canon, &skip_set)
        .into_iter()
        .filter(|p| is_target_codey_ext(p))
        .collect();

    let outcomes: Vec<FileScanOutcome> = candidates
        .par_iter()
        .filter_map(|path| {
            let fname = path.file_name()?.to_string_lossy().into_owned();
            let rel = rel_posix(&vault_canon, path)?;

            if is_statically_protected(&fname, &rel, &protected_set, &protected_segments) {
                return Some(FileScanOutcome::SkippedProtected);
            }

            if is_py_ext(path) {
                let Ok(mut file) = fs::File::open(path) else {
                    return Some(FileScanOutcome::Clean);
                };
                // 3072 UTF-8 chars occupy at most 12288 bytes; 16384 covers BOM + slack in 1 read.
                let mut buf = vec![0u8; 16384];
                let mut n_read = 0usize;
                let mut hit_eof = false;
                while n_read < buf.len() {
                    match file.read(&mut buf[n_read..]) {
                        Ok(0) => {
                            hit_eof = true;
                            break;
                        }
                        Ok(n) => n_read += n,
                        Err(ref e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
                        Err(_) => return Some(FileScanOutcome::Clean),
                    }
                }
                buf.truncate(n_read);

                let head_txt = decode_utf8_ignore_head(&buf, 3072);
                if GUARD_SPEC_PLANE_RE.is_match(&head_txt) {
                    return Some(FileScanOutcome::SkippedProtected);
                }

                if matcher.is_empty() {
                    return Some(FileScanOutcome::Clean);
                }

                if !hit_eof && file.read_to_end(&mut buf).is_err() {
                    return Some(FileScanOutcome::Clean);
                }

                let text = decode_file_bytes_for_scan(&buf);
                if matcher.is_match(&text) {
                    return Some(FileScanOutcome::Dirty(rel));
                }
                return Some(FileScanOutcome::Clean);
            }

            if matcher.is_empty() {
                return Some(FileScanOutcome::Clean);
            }

            let Ok(raw) = fs::read(path) else {
                return Some(FileScanOutcome::Clean);
            };
            let text = decode_file_bytes_for_scan(&raw);
            if matcher.is_match(&text) {
                Some(FileScanOutcome::Dirty(rel))
            } else {
                Some(FileScanOutcome::Clean)
            }
        })
        .collect();

    let mut report = PathHealerCodeyScanReport::default();
    for outcome in outcomes {
        match outcome {
            FileScanOutcome::SkippedProtected => report.skipped_protected += 1,
            FileScanOutcome::Clean => report.scanned_files += 1,
            FileScanOutcome::Dirty(rel) => {
                report.scanned_files += 1;
                report.dirty_rel_paths.push(rel);
            }
        }
    }
    report.dirty_rel_paths.sort();
    report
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
                "vault_audit_path_heal_{tag}_{}_{}",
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

        fn write(&self, rel: &str, content: &str) {
            let full = self.0.join(rel);
            if let Some(parent) = full.parent() {
                fs::create_dir_all(parent).expect("create parent dirs");
            }
            fs::write(full, content).expect("write test file");
        }

        fn write_bytes(&self, rel: &str, content: &[u8]) {
            let full = self.0.join(rel);
            if let Some(parent) = full.parent() {
                fs::create_dir_all(parent).expect("create parent dirs");
            }
            fs::write(full, content).expect("write test bytes");
        }
    }

    impl Drop for TempVault {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn str_vec(items: &[&str]) -> Vec<String> {
        items.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn test_build_vault_filename_index_parity_and_skips() {
        let tv = TempVault::new("idx");
        let v = tv.path();
        let v100 = vault_core::folder_id::rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let v200 = vault_core::folder_id::rel_by_id(v, "mtaxz5crmo", "200.Docket");
        let v300 = vault_core::folder_id::rel_by_id(v, "sybellfmak", "300.Field");
        let logs =
            vault_core::folder_id::rel_by_id(v, "fncb0becba", "900.maintenance/910.codey/919.logs");
        let py_rel = vault_core::folder_id::rel_by_id(v, "jykjezukut", "");

        tv.write("VAULT.md", "# root\n");
        tv.write(".stignore", "*.tmp\n");
        tv.write(
            &format!("{v100}/MyNote.MD"),
            "---\ntitle: \"MyNote\"\n---\n",
        );
        tv.write(&format!("{v200}/sub/deep/Tool.py"), "print(1)\n");
        tv.write(&format!("{v300}/mynote.md"), "second copy\n");
        tv.write(".git/HEAD", "ref: refs/heads/main\n");
        tv.write(".hidden_dir/secret.md", "hidden\n");
        tv.write(&format!("{logs}/run.json"), "{}\n");
        tv.write(&format!("{py_rel}/script.py"), "x = 1\n");

        let skips = default_walk_skip_dirs(v);
        let res = build_vault_filename_index(v, &skips);

        // Dot-files at root ARE indexed; dot-dirs and skip_dirs are NOT indexed.
        assert_eq!(
            res.entries.get(".stignore"),
            Some(&vec![".stignore".to_string()])
        );
        assert!(!res.entries.contains_key("HEAD"));
        assert!(!res.entries.contains_key("secret.md"));
        assert!(!res.entries.contains_key("run.json"));

        // Exact + lowercase + stem + stem-lowercase for .md files
        assert_eq!(
            res.entries.get("VAULT.md"),
            Some(&vec!["VAULT.md".to_string()])
        );
        assert_eq!(
            res.entries.get("vault.md"),
            Some(&vec!["VAULT.md".to_string()])
        );
        assert_eq!(
            res.entries.get("VAULT"),
            Some(&vec!["VAULT.md".to_string()])
        );
        assert_eq!(
            res.entries.get("vault"),
            Some(&vec!["VAULT.md".to_string()])
        );

        // Case collision across dirs merges cleanly in deterministic sorted order
        assert_eq!(
            res.entries.get("MyNote.MD"),
            Some(&vec![format!("{v100}/MyNote.MD")])
        );
        assert_eq!(
            res.entries.get("mynote.md"),
            Some(&vec![
                format!("{v100}/MyNote.MD"),
                format!("{v300}/mynote.md"),
            ])
        );
        assert_eq!(
            res.entries.get("mynote"),
            Some(&vec![
                format!("{v100}/MyNote.MD"),
                format!("{v300}/mynote.md"),
            ])
        );

        // Non-md file has no stem key
        assert_eq!(
            res.entries.get("Tool.py"),
            Some(&vec![format!("{v200}/sub/deep/Tool.py")])
        );
        assert_eq!(
            res.entries.get("tool.py"),
            Some(&vec![format!("{v200}/sub/deep/Tool.py")])
        );
        assert!(!res.entries.contains_key("Tool"));
        assert_eq!(
            res.entries.get("script.py"),
            Some(&vec![format!("{py_rel}/script.py")])
        );
    }

    #[test]
    fn test_codey_dirty_scan_protections_and_utf16_xml() {
        let tv = TempVault::new("codey");
        let v = tv.path();
        let codey = vault_core::folder_id::rel_by_id(v, "qonfiizlgk", "900.maintenance/910.codey");
        let py_rel = vault_core::folder_id::rel_by_id(v, "jykjezukut", "");

        // 1. Dirty .py with legacy path token
        tv.write(
            &format!("{py_rel}/,.py.dirty.py"),
            "OLD = '900.maintenance/910.code/911.vein/911-001.py'\n", // R-FID-EXEMPT: retired-folder-guard
        );

        // 2. Dirty .py with regex metacharacters in literal needle (`parents[4]`)
        tv.write(
            &format!("{py_rel}/,.py.parents4.py"),
            "VAULT = Path(__file__).resolve().parents[4]\n",
        );

        // 3. Clean .py
        tv.write(
            &format!("{py_rel}/,.py.clean.py"),
            &format!("OK = '{py_rel}'\n"),
        );

        // 4. Protected by filename
        tv.write(
            &format!("{codey}/915.code-harness/,.code-harness.sentinel.py"),
            "STALE = '911.vein'\n", // R-FID-EXEMPT: retired-folder-guard
        );

        // 5. Protected by .shadow.py / .shadow.
        tv.write(
            &format!("{codey}/915.code-harness/,.code-harness.custom.shadow.py"),
            "STALE = '911.vein'\n", // R-FID-EXEMPT: retired-folder-guard
        );
        tv.write(
            &format!("{codey}/912.vein/912-008.json/config.shadow.json"),
            "{\"old\": \"911.vein\"}\n", // R-FID-EXEMPT: retired-folder-guard
        );

        // 6. Protected by @spec-list plane: guard (even with Korean comments before spec-list)
        let korean_pad = format!("# {}\n", "한글주석".repeat(200));
        tv.write(
            &format!("{py_rel}/,.py.guard-plane.py"),
            &format!(
                "{korean_pad}# @spec-list:start\n# - plane: guard\n# @spec-list:end\nOLD = '911.vein'\n" // R-FID-EXEMPT: retired-folder-guard
            ),
        );

        // 7. Protected by path segment 911.test (even if skip_dirs is empty!)
        tv.write(
            &format!("{codey}/911.test/test_old.py"),
            "OLD = '911.vein'\n", // R-FID-EXEMPT: retired-folder-guard
        );

        // 8. UTF-16 LE BOM Task Scheduler XML containing legacy path
        let xml_text = "<Task><Command>C:\\vault\\911.vein\\911-001.py\\run.py</Command></Task>";
        let mut utf16_bytes = vec![0xFFu8, 0xFEu8];
        for u in xml_text.encode_utf16() {
            utf16_bytes.extend_from_slice(&u.to_le_bytes());
        }
        tv.write_bytes(
            &format!("{codey}/913.shell/913-003.xml/task_sched.xml"),
            &utf16_bytes,
        );

        // 9. Ignored extension (.md) should not count in scanned_files or skipped_protected
        tv.write(&format!("{codey}/910.codey.md"), "mentions 911.vein\n");

        // 10. Regex needle trigger (`re:...`) matching case-insensitively
        tv.write(
            &format!("{codey}/913.shell/913-001.bat/run.bat"),
            "set P=C:\\Users\\example\\ObsidianVault\\900.maintenance\\x\r\n",
        );

        let protected: Vec<String> = DEFAULT_PROTECTED_FILENAMES
            .iter()
            .chain(DEFAULT_EXEMPT_GUARD_OR_MIGRATION_SCRIPTS.iter())
            .map(|s| s.to_string())
            .collect();
        let needles = str_vec(&[
            "911.vein", // R-FID-EXEMPT: retired-folder-guard
            "parents[4]",
            r"re:C:[/\\]+Users[/\\]+example[/\\]+ObsidianVault[/\\]+900\.maintenance\b",
        ]);

        // Pass empty skip_dirs so 911.test exercises path-segment protection directly.
        let rep = scan_path_healer_codey_dirty(v, &[], &protected, &needles);

        assert_eq!(rep.skipped_protected, 5);
        assert_eq!(rep.scanned_files, 5);
        assert_eq!(
            rep.dirty_rel_paths,
            vec![
                format!("{py_rel}/,.py.dirty.py"),
                format!("{py_rel}/,.py.parents4.py"),
                format!("{codey}/913.shell/913-001.bat/run.bat"),
                format!("{codey}/913.shell/913-003.xml/task_sched.xml"),
            ]
        );

        // Verify JSON serialization works cleanly.
        let _ = serde_json::to_string(&rep).expect("serialize report");
    }

    #[test]
    fn test_missing_vault_returns_empty() {
        let missing = Path::new(r"C:\nonexistent_path_heal_scan_vault_999999");
        let idx = build_vault_filename_index(missing, &[]);
        assert!(idx.entries.is_empty());

        let rep = scan_path_healer_codey_dirty(
            missing,
            &[],
            &[],
            &[String::from("911.vein")], // R-FID-EXEMPT: retired-folder-guard
        );
        assert_eq!(rep.scanned_files, 0);
        assert_eq!(rep.skipped_protected, 0);
        assert!(rep.dirty_rel_paths.is_empty());
    }
}
