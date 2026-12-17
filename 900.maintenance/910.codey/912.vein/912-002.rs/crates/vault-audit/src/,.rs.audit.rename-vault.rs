use rayon::prelude::*;
use serde::Serialize;
use std::collections::HashSet;
use std::fs;
use std::io::Write;
use std::path::{Component, Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use vault_core::folder_id::{name_by_id, rel_by_id};
use vault_core::{normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

static TMP_COUNTER: AtomicU64 = AtomicU64::new(0);

pub const TEXT_EXTS: &[&str] = &[
    ".md", ".py", ".bat", ".js", ".json", ".txt", ".yaml", ".yml", ".css", ".ts", ".toml", ".ini",
    ".cfg",
];

pub const SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".venv",
    "__pycache__",
    "node_modules",
    ".trash",
    "target",
    "audit-wt",
    "_runtime",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "914-010.lance",
];

pub const STATIC_SKIP_LOG_DIRS: &[&str] = &[
    "948.mistake", // R-FID-EXEMPT: retired-folder-guard
];

pub const PROTECTED_GLOBS: &[&str] = &[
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
];

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RenameVaultResult {
    pub content_hits: Vec<(String, usize)>,
    pub protected_hits: Vec<String>,
    pub rename_hits: Vec<(String, String, bool)>,
    pub content_changed: usize,
    pub name_changed: usize,
    pub refused_reason: Option<String>,
    pub non_utf8_candidates: Vec<String>,
    pub errors: Vec<String>,
}

#[cfg(windows)]
fn decode_win_codepage_strict(bytes: &[u8], codepage: u32) -> Option<String> {
    const MB_ERR_INVALID_CHARS: u32 = 0x0000_0008;
    extern "system" {
        fn MultiByteToWideChar(
            code_page: u32,
            dw_flags: u32,
            lp_multi_byte_str: *const u8,
            cb_multi_byte: i32,
            lp_wide_char_str: *mut u16,
            cch_wide_char: i32,
        ) -> i32;
    }
    if bytes.is_empty() {
        return Some(String::new());
    }
    let in_len = i32::try_from(bytes.len()).ok()?;
    // SAFETY: `bytes` is valid for `in_len` bytes; null output buffer queries required UTF-16 length.
    let needed = unsafe {
        MultiByteToWideChar(
            codepage,
            MB_ERR_INVALID_CHARS,
            bytes.as_ptr(),
            in_len,
            std::ptr::null_mut(),
            0,
        )
    };
    if needed <= 0 {
        return None;
    }
    let mut wide = vec![0u16; needed as usize];
    // SAFETY: `wide` is allocated to exact length `needed` queried above.
    let written = unsafe {
        MultiByteToWideChar(
            codepage,
            MB_ERR_INVALID_CHARS,
            bytes.as_ptr(),
            in_len,
            wide.as_mut_ptr(),
            needed,
        )
    };
    if written <= 0 {
        return None;
    }
    wide.truncate(written as usize);
    String::from_utf16(&wide).ok()
}

#[cfg(not(windows))]
fn decode_win_codepage_strict(_bytes: &[u8], _codepage: u32) -> Option<String> {
    None
}

/// Exact encoding parity with Python `read_text`: UTF-8 -> CP949 (949) -> EUC-KR (51949).
fn decode_text_utf8_cp949_euckr(bytes: Vec<u8>) -> Option<String> {
    match String::from_utf8(bytes) {
        Ok(s) => Some(s),
        Err(e) => {
            let raw = e.into_bytes();
            decode_win_codepage_strict(&raw, 949)
                .or_else(|| decode_win_codepage_strict(&raw, 51949))
        }
    }
}

/// GUARDIAN atomic write: write full payload to same-directory temp file, flush, then atomically replace target.
/// On lock/read-only/I/O error, temp file is removed and the original file stays 100% intact.
fn atomic_write_bytes(path: &Path, data: &[u8]) -> std::io::Result<()> {
    let parent = path.parent().unwrap_or_else(|| Path::new("."));
    let fname = path.file_name().and_then(|n| n.to_str()).unwrap_or("file");
    let seq = TMP_COUNTER.fetch_add(1, Ordering::Relaxed);
    let tmp = parent.join(format!(".{fname}.vrstmp.{}.{seq}", std::process::id()));
    let write_res = (|| -> std::io::Result<()> {
        let mut f = fs::File::create(&tmp)?;
        f.write_all(data)?;
        f.flush()?;
        Ok(())
    })();
    if let Err(e) = write_res {
        let _ = fs::remove_file(&tmp);
        return Err(e);
    }
    match fs::rename(&tmp, path) {
        Ok(()) => Ok(()),
        Err(e) => {
            let _ = fs::remove_file(&tmp);
            Err(e)
        }
    }
}

enum ContentOutcome {
    Hit(String, usize),
    NonUtf8(String),
    Error(String),
}

pub fn is_protected(path: &Path) -> bool {
    path.file_name()
        .and_then(|n| n.to_str())
        .is_some_and(|name| PROTECTED_GLOBS.contains(&name))
}

fn resolved_skip_log_dirs(vault: &Path) -> HashSet<String> {
    let mut set: HashSet<String> = STATIC_SKIP_LOG_DIRS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    set.insert(name_by_id(vault, "5tewnjdbnu", "939.logs"));
    set.insert(name_by_id(vault, "v3rbn6790m", "921-900.logs"));
    set.insert("921-900.log".to_string());
    set.insert("921-900.logs".to_string());
    set.insert(name_by_id(vault, "llmwikilog", "949.logs"));
    set
}

fn is_skipped_dir_name(name: &str, skip_logs: bool, skip_log_set: &HashSet<String>) -> bool {
    SKIP_DIRS.contains(&name) || (skip_logs && skip_log_set.contains(name))
}

fn has_skipped_ancestor(path: &Path, skip_logs: bool, skip_log_set: &HashSet<String>) -> bool {
    path.components().any(|comp| {
        if let Component::Normal(os) = comp {
            if let Some(name) = os.to_str() {
                return is_skipped_dir_name(name, skip_logs, skip_log_set);
            }
        }
        false
    })
}

fn has_text_ext(path: &Path) -> bool {
    let Some(ext) = path.extension().and_then(|e| e.to_str()) else {
        return false;
    };
    let dotted = format!(".{}", ext.to_ascii_lowercase());
    TEXT_EXTS.contains(&dotted.as_str())
}

fn canon_stripped(p: &Path) -> PathBuf {
    strip_win_verbatim(&fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf()))
}

fn rel_posix_from(base: &Path, path: &Path) -> Option<String> {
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

fn rel_from_vault_or_scope(vault_canon: &Path, scope_canon: &Path, path: &Path) -> String {
    rel_posix_from(vault_canon, path)
        .or_else(|| rel_posix_from(scope_canon, path))
        .unwrap_or_else(|| normalize_slash(&path.to_string_lossy()))
}

fn check_digest_rollback(vault: &Path, old: &str, new: &str) -> Option<String> {
    let old_n = normalize_slash(old).to_ascii_lowercase();
    let new_n = normalize_slash(new).to_ascii_lowercase();
    let digest_rel = rel_by_id(vault, "kwy2cto442", "");
    let inbox_rel = rel_by_id(vault, "7axvmt6wzn", "");
    if old_n.contains(&digest_rel.to_ascii_lowercase())
        && new_n.contains(&inbox_rel.to_ascii_lowercase())
    {
        return Some(format!(
            "refusing to move {digest_rel} back under {inbox_rel}"
        ));
    }
    None
}

/// Exact port of `,.py.rename.vault.py::run_one` (with `refuse_digest_rollback` enforced).
#[allow(clippy::too_many_arguments)]
pub fn run_rename_vault_one(
    vault: &Path,
    scope: &Path,
    old: &str,
    new: &str,
    dry: bool,
    do_content: bool,
    do_names: bool,
    skip_logs: bool,
    include_protected: bool,
) -> RenameVaultResult {
    if let Some(reason) = check_digest_rollback(vault, old, new) {
        return RenameVaultResult {
            refused_reason: Some(reason),
            ..Default::default()
        };
    }

    if old.is_empty() || !scope.exists() {
        return RenameVaultResult::default();
    }

    let vault_canon = canon_stripped(vault);
    let scope_canon = canon_stripped(scope);
    let skip_log_set = resolved_skip_log_dirs(&vault_canon);
    let scope_is_skipped = has_skipped_ancestor(&scope_canon, skip_logs, &skip_log_set);

    let mut result = RenameVaultResult::default();

    if do_content {
        let mut text_candidates: Vec<PathBuf> = Vec::new();
        let mut protected_candidates: Vec<PathBuf> = Vec::new();

        if !scope_is_skipped {
            for entry in WalkDir::new(&scope_canon)
                .into_iter()
                .filter_entry(|e| {
                    if e.depth() == 0 {
                        return true;
                    }
                    if e.file_type().is_dir() {
                        return !is_skipped_dir_name(
                            &e.file_name().to_string_lossy(),
                            skip_logs,
                            &skip_log_set,
                        );
                    }
                    true
                })
                .flatten()
            {
                if !entry.file_type().is_file() {
                    continue;
                }
                let p = entry.into_path();
                if !has_text_ext(&p) {
                    continue;
                }
                if !include_protected && is_protected(&p) {
                    protected_candidates.push(p);
                } else {
                    text_candidates.push(p);
                }
            }
        }

        // Parallel scan & content replacement across UTF-8 / CP949 / EUC-KR text files (atomic write)
        let outcomes: Vec<ContentOutcome> = text_candidates
            .par_iter()
            .filter_map(|path| {
                let rel = rel_from_vault_or_scope(&vault_canon, &scope_canon, path);
                let raw_bytes = match fs::read(path) {
                    Ok(b) => b,
                    Err(e) => return Some(ContentOutcome::Error(format!("read {rel}: {e}"))),
                };
                let Some(text) = decode_text_utf8_cp949_euckr(raw_bytes) else {
                    return Some(ContentOutcome::NonUtf8(path.to_string_lossy().into_owned()));
                };
                if !text.contains(old) {
                    return None;
                }
                let count = text.matches(old).count();
                if dry {
                    return Some(ContentOutcome::Hit(rel, count));
                }
                let updated = text.replace(old, new);
                match atomic_write_bytes(path, updated.as_bytes()) {
                    Ok(()) => Some(ContentOutcome::Hit(rel, count)),
                    Err(e) => Some(ContentOutcome::Error(format!("write {rel}: {e}"))),
                }
            })
            .collect();

        let mut content_hits: Vec<(String, usize)> = Vec::new();
        let mut non_utf8_candidates: Vec<String> = Vec::new();
        for outcome in outcomes {
            match outcome {
                ContentOutcome::Hit(rel, count) => {
                    content_hits.push((rel, count));
                }
                ContentOutcome::NonUtf8(p) => {
                    non_utf8_candidates.push(p);
                }
                ContentOutcome::Error(err) => {
                    result.errors.push(err);
                }
            }
        }
        content_hits.sort_by(|a, b| a.0.cmp(&b.0));
        non_utf8_candidates.sort();
        result.content_changed = content_hits.len();
        result.content_hits = content_hits;
        result.non_utf8_candidates = non_utf8_candidates;

        // Report protected files containing `old` without modifying them
        if !include_protected && !protected_candidates.is_empty() {
            let mut prot_hits: Vec<String> = protected_candidates
                .par_iter()
                .filter_map(|path| {
                    let raw = fs::read(path).ok()?;
                    let text = decode_text_utf8_cp949_euckr(raw)?;
                    if text.contains(old) {
                        let rel = rel_posix_from(&scope_canon, path)
                            .unwrap_or_else(|| normalize_slash(&path.to_string_lossy()));
                        Some(rel)
                    } else {
                        None
                    }
                })
                .collect();
            prot_hits.sort();
            result.protected_hits = prot_hits;
        }
    }

    if do_names && !scope_is_skipped {
        let mut targets: Vec<PathBuf> = WalkDir::new(&scope_canon)
            .into_iter()
            .filter_entry(|e| {
                if e.depth() == 0 {
                    return true;
                }
                if e.file_type().is_dir() {
                    return !is_skipped_dir_name(
                        &e.file_name().to_string_lossy(),
                        skip_logs,
                        &skip_log_set,
                    );
                }
                true
            })
            .flatten()
            .filter(|e| e.depth() > 0)
            .map(|e| e.into_path())
            .filter(|p| {
                if !include_protected && is_protected(p) {
                    return false;
                }
                p.file_name()
                    .map(|n| n.to_string_lossy().contains(old))
                    .unwrap_or(false)
            })
            .collect();

        // Deepest paths first so children are renamed before ancestor directories.
        targets.sort_by(|a, b| {
            b.components()
                .count()
                .cmp(&a.components().count())
                .then_with(|| a.cmp(b))
        });

        for path in targets {
            let Some(old_name_os) = path.file_name() else {
                continue;
            };
            let old_name = old_name_os.to_string_lossy().into_owned();
            if !old_name.contains(old) {
                continue;
            }
            let new_name = old_name.replace(old, new);
            let Some(parent) = path.parent() else {
                continue;
            };
            let new_path = parent.join(&new_name);
            let collision = new_path.exists();
            if collision {
                result.rename_hits.push((old_name, new_name, true));
            } else if dry {
                result.rename_hits.push((old_name, new_name, false));
                result.name_changed += 1;
            } else {
                match fs::rename(&path, &new_path) {
                    Ok(()) => {
                        result.rename_hits.push((old_name, new_name, false));
                        result.name_changed += 1;
                    }
                    Err(e) => {
                        let rel = rel_from_vault_or_scope(&vault_canon, &scope_canon, &path);
                        result
                            .errors
                            .push(format!("rename {rel} -> {new_name}: {e}"));
                    }
                }
            }
        }
    }

    result.errors.sort();
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_rename_vault_{tag}_{}_{}",
                std::process::id(),
                id
            ));
            let _ = fs::remove_dir_all(&dir);
            fs::create_dir_all(&dir).expect("create temp dir");
            Self(dir)
        }

        fn path(&self) -> &Path {
            &self.0
        }
    }

    impl Drop for TempDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn write_file(base: &Path, rel: &str, content: &str) {
        let p = base.join(rel);
        if let Some(parent) = p.parent() {
            fs::create_dir_all(parent).unwrap();
        }
        fs::write(p, content).unwrap();
    }

    #[test]
    fn test_protected_globs_count_is_18() {
        assert_eq!(PROTECTED_GLOBS.len(), 18);
    }

    #[test]
    fn test_skip_log_dirs_includes_both_921_900_log_and_logs() {
        let td = TempDir::new("skill_log_skip");
        let set = resolved_skip_log_dirs(td.path());
        assert!(set.contains("921-900.log"));
        assert!(set.contains("921-900.logs"));
    }

    #[test]
    fn test_digest_rollback_refused_with_zero_writes() {
        let td = TempDir::new("rollback");
        let v = td.path();
        let digest_rel = rel_by_id(v, "kwy2cto442", "400.Archive/410.Library/411.Crawls");
        let inbox_rel = rel_by_id(v, "7axvmt6wzn", "000.Inbox");
        write_file(v, "note.md", &format!("path: {digest_rel}/item.md\n"));

        let res = run_rename_vault_one(
            v,
            v,
            &digest_rel.replace('/', "\\"),
            &format!("{inbox_rel}/digest"),
            false,
            true,
            true,
            true,
            false,
        );
        assert!(res.refused_reason.is_some());
        assert_eq!(res.content_changed, 0);
        assert_eq!(res.name_changed, 0);
        let after = fs::read_to_string(v.join("note.md")).unwrap();
        assert!(after.contains(&digest_rel));
    }

    #[test]
    fn test_dry_run_vs_live_replace_and_deepest_first_rename() {
        let td = TempDir::new("live");
        let v = td.path();
        write_file(
            v,
            "old_dir/old_note.md",
            "old_dir and old_note and old_dir again\n",
        );
        // Non-UTF-8 file should be skipped cleanly without panic.
        fs::write(v.join("old_dir/bad.txt"), [0xFFu8, 0xFE, 0x00, 0x01]).unwrap();

        let dry_res = run_rename_vault_one(v, v, "old", "new", true, true, true, true, false);
        assert!(dry_res.refused_reason.is_none());
        assert_eq!(dry_res.content_changed, 1);
        assert_eq!(
            dry_res.content_hits,
            vec![("old_dir/old_note.md".to_string(), 3)]
        );
        assert_eq!(dry_res.name_changed, 2);
        assert_eq!(
            dry_res.rename_hits,
            vec![
                ("old_note.md".to_string(), "new_note.md".to_string(), false),
                ("old_dir".to_string(), "new_dir".to_string(), false),
            ]
        );
        // Dry-run must leave filesystem untouched
        assert!(v.join("old_dir/old_note.md").is_file());
        assert!(!v.join("new_dir").exists());

        // Live run applies both content and deepest-first renames
        let live_res = run_rename_vault_one(v, v, "old", "new", false, true, true, true, false);
        assert_eq!(live_res.content_changed, 1);
        assert_eq!(live_res.name_changed, 2);
        assert!(!v.join("old_dir").exists());
        let updated = fs::read_to_string(v.join("new_dir/new_note.md")).unwrap();
        assert_eq!(updated, "new_dir and new_note and new_dir again\n");
    }

    #[test]
    fn test_protected_skip_and_skip_logs_and_collision_guard() {
        let td = TempDir::new("guards");
        let v = td.path();
        let logs_dir = name_by_id(v, "5tewnjdbnu", "939.logs");

        write_file(v, "sub/,.code-harness.variable.py", "ROOT = 'alpha_val'\n");
        write_file(
            v,
            &format!("{logs_dir}/alpha_log.md"),
            "alpha_val in logs\n",
        );
        write_file(
            v,
            "948.mistake/alpha_mistake.md", // R-FID-EXEMPT: retired-folder-guard
            "alpha_val in mistake\n",
        );
        write_file(v, ".git/alpha.txt", "alpha_val in git\n");
        write_file(v, "alpha_file.md", "alpha_val in normal\n");
        write_file(v, "beta_file.md", "already exists collision\n");

        let res = run_rename_vault_one(v, v, "alpha", "beta", false, true, true, true, false);
        assert_eq!(res.content_changed, 1);
        assert_eq!(res.content_hits, vec![("alpha_file.md".to_string(), 1)]);
        assert_eq!(
            res.protected_hits,
            vec!["sub/,.code-harness.variable.py".to_string()]
        );
        // Collision on alpha_file.md -> beta_file.md must skip rename
        assert_eq!(res.name_changed, 0);
        assert_eq!(
            res.rename_hits,
            vec![(
                "alpha_file.md".to_string(),
                "beta_file.md".to_string(),
                true
            )]
        );
        assert!(v.join("alpha_file.md").is_file());
        // Protected file and skipped log dirs must be untouched
        assert_eq!(
            fs::read_to_string(v.join("sub/,.code-harness.variable.py")).unwrap(),
            "ROOT = 'alpha_val'\n"
        );
        assert_eq!(
            fs::read_to_string(v.join(format!("{logs_dir}/alpha_log.md"))).unwrap(),
            "alpha_val in logs\n"
        );
        assert_eq!(
            fs::read_to_string(v.join(".git/alpha.txt")).unwrap(),
            "alpha_val in git\n"
        );

        // Now run with skip_logs=false and include_protected=true
        let res_all = run_rename_vault_one(v, v, "alpha", "gamma", false, true, false, false, true);
        assert_eq!(res_all.content_changed, 3);
        assert!(res_all.protected_hits.is_empty());
        assert_eq!(
            fs::read_to_string(v.join("sub/,.code-harness.variable.py")).unwrap(),
            "ROOT = 'gamma_val'\n"
        );
        assert_eq!(
            fs::read_to_string(v.join(format!("{logs_dir}/alpha_log.md"))).unwrap(),
            "gamma_val in logs\n"
        );
    }

    #[test]
    fn test_cp949_native_replace_and_undecodable_binary_reported() {
        let td = TempDir::new("cp949");
        let v = td.path();
        // "old_토큰\r\n" encoded in CP949 (Windows-949)
        let cp949_bytes: [u8; 10] = [111, 108, 100, 95, 197, 228, 197, 171, 13, 10];
        fs::write(v.join("legacy_cp949.txt"), cp949_bytes).unwrap();
        // Invalid byte sequence (neither UTF-8 nor CP949/EUC-KR)
        fs::write(v.join("binary_junk.txt"), [0xFFu8, 0xFE, 0x00, 0x01]).unwrap();

        let res = run_rename_vault_one(
            v,
            v,
            "old_토큰",
            "new_토큰",
            false,
            true,
            false,
            true,
            false,
        );
        assert!(res.errors.is_empty(), "unexpected errors: {:?}", res.errors);
        assert_eq!(res.non_utf8_candidates.len(), 1);
        assert!(res.non_utf8_candidates[0].ends_with("binary_junk.txt"));
        #[cfg(windows)]
        {
            assert_eq!(res.content_changed, 1);
            assert_eq!(res.content_hits, vec![("legacy_cp949.txt".to_string(), 1)]);
            let updated = fs::read_to_string(v.join("legacy_cp949.txt")).unwrap();
            assert_eq!(updated, "new_토큰\r\n");
        }
    }

    #[test]
    fn test_atomic_write_readonly_error_reported_and_original_intact() {
        let td = TempDir::new("readonly");
        let v = td.path();
        let ro_path = v.join("locked.md");
        fs::write(&ro_path, "old_value stays intact\n").unwrap();
        let mut perms = fs::metadata(&ro_path).unwrap().permissions();
        perms.set_readonly(true);
        fs::set_permissions(&ro_path, perms).unwrap();

        let res = run_rename_vault_one(
            v,
            v,
            "old_value",
            "new_value",
            false,
            true,
            false,
            true,
            false,
        );

        // Restore writable so TempDir::drop can clean up cleanly
        let mut perms_restore = fs::metadata(&ro_path).unwrap().permissions();
        #[allow(clippy::permissions_set_readonly_false)]
        perms_restore.set_readonly(false);
        fs::set_permissions(&ro_path, perms_restore).unwrap();

        // Write failure must NEVER disguise itself as a hit or corrupt the original file
        assert_eq!(res.content_changed, 0);
        assert!(res.content_hits.is_empty());
        assert_eq!(
            res.errors.len(),
            1,
            "expected 1 write error, got {:?}",
            res.errors
        );
        assert!(res.errors[0].contains("locked.md"));
        assert_eq!(
            fs::read_to_string(&ro_path).unwrap(),
            "old_value stays intact\n"
        );
        let leftovers: Vec<_> = fs::read_dir(v)
            .unwrap()
            .flatten()
            .filter(|e| e.file_name().to_string_lossy().contains(".vrstmp."))
            .collect();
        assert!(leftovers.is_empty(), "temp file leaked: {leftovers:?}");
    }
}
