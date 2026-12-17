use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::HashSet;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;
use vault_core::folder_id::{dir_by_id, name_by_id};
use vault_core::{
    excluded_dir_set, is_conflict_filename, is_excluded_dir_in, normalize_slash, strip_win_verbatim,
};
use walkdir::WalkDir;

/// Static `_SKIP_INC_DIRS` from `,.py.registry.fast-rebuild.py` (live folders resolved by `file_id`).
pub const SKIP_INC_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".trash",
    ".venv",
    "__pycache__",
    "node_modules",
    "target",
    "audit-wt",
];

static INC_FID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:\s*["']?([a-z0-9]{8,32})["']?\s*$"#).expect("valid regex")
});

static REFRESH_FID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:\s*["']?([a-z0-9]{8,10})["']?\s*$"#).expect("valid regex")
});

static REFRESH_TITLE_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r#"(?m)^title:\s*["']?([^"'\r\n]+)["']?\s*$"#).expect("valid regex"));

static PARENTS_IDX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"parents\[(\d+)\]").expect("valid regex"));

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ModifiedMdHit {
    pub rel_path: String,
    pub file_id: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct LiveFileMeta {
    pub rel_path: String,
    pub stem: String,
    pub name: String,
    pub file_id: Option<String>,
    pub title: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ParentDepthHit {
    pub rel_path: String,
    pub bad_indices: Vec<usize>,
    pub canonical_index: usize,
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

fn metadata_mtime_secs(meta: &fs::Metadata) -> Option<f64> {
    let modified = meta.modified().ok()?;
    match modified.duration_since(UNIX_EPOCH) {
        Ok(d) => Some(d.as_secs_f64()),
        Err(e) => Some(-e.duration().as_secs_f64()),
    }
}

fn read_head_into(path: &Path, buf: &mut [u8]) -> Option<usize> {
    let mut file = fs::File::open(path).ok()?;
    let mut total = 0usize;
    while total < buf.len() {
        match file.read(&mut buf[total..]) {
            Ok(0) => break,
            Ok(n) => total += n,
            Err(ref e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(_) => return None,
        }
    }
    Some(total)
}

fn ends_with_ascii_ci(name: &str, suffix: &[u8]) -> bool {
    let b = name.as_bytes();
    b.len() >= suffix.len() && b[b.len() - suffix.len()..].eq_ignore_ascii_case(suffix)
}

fn resolved_skip_inc_dirs(vault: &Path) -> HashSet<String> {
    let mut set: HashSet<String> = SKIP_INC_DIRS.iter().map(|s| (*s).to_string()).collect();
    set.insert(name_by_id(vault, "8rhnifpzxq", "914.data"));
    set.insert(name_by_id(vault, "fncb0becba", "919.logs"));
    set.insert(name_by_id(vault, "5tewnjdbnu", "939.logs"));
    set.insert(name_by_id(vault, "llmwikilog", "949.logs"));
    set.insert(name_by_id(vault, "v3rbn6790m", "921-900.logs"));
    set.insert("921-900.log".to_string());
    set.insert("921-900.logs".to_string());
    set
}

fn is_skip_inc_dir(name: &str, skip_set: &HashSet<String>) -> bool {
    name.starts_with('.') || skip_set.contains(name)
}

/// Rayon parallel scanner matching `,.py.registry.fast-rebuild.py::incremental_sync_since`.
pub fn scan_md_modified_since(vault: &Path, cutoff_epoch_secs: f64) -> Vec<ModifiedMdHit> {
    if !vault.is_dir() {
        return Vec::new();
    }
    let vault_canon = canon_stripped(vault);
    let skip_set = resolved_skip_inc_dirs(&vault_canon);

    let md_paths: Vec<PathBuf> = WalkDir::new(&vault_canon)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                return !is_skip_inc_dir(&e.file_name().to_string_lossy(), &skip_set);
            }
            true
        })
        .flatten()
        .filter(|e| {
            if !e.file_type().is_file() {
                return false;
            }
            let name = e.file_name().to_string_lossy();
            ends_with_ascii_ci(&name, b".md") && name != ",.md.registry.id.md"
        })
        .map(|e| e.into_path())
        .collect();

    let mut hits: Vec<ModifiedMdHit> = md_paths
        .par_iter()
        .filter_map(|path| {
            let meta = fs::metadata(path).ok()?;
            let mtime = metadata_mtime_secs(&meta)?;
            if mtime < cutoff_epoch_secs {
                return None;
            }
            let rel_path = rel_posix(&vault_canon, path)?;
            let mut buf = [0u8; 4000];
            let file_id = read_head_into(path, &mut buf).and_then(|n| {
                let head = String::from_utf8_lossy(&buf[..n]);
                INC_FID_RE.captures(&head).map(|c| c[1].to_string())
            });
            Some(ModifiedMdHit { rel_path, file_id })
        })
        .collect();

    hits.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
    hits
}

/// Rayon parallel scanner matching `,.py.registry.path.refresh.py::build_live_indexes`
/// + `,.code-harness.file-tracker.py::iter_all_files`.
pub fn scan_live_file_metadata(vault: &Path, exts: &[String]) -> Vec<LiveFileMeta> {
    if !vault.is_dir() {
        return Vec::new();
    }
    let vault_canon = canon_stripped(vault);
    let excluded = excluded_dir_set(&vault_canon);

    let norm_exts: Vec<String> = exts
        .iter()
        .filter(|e| !e.is_empty())
        .map(|e| {
            let low = e.to_ascii_lowercase();
            if low.starts_with('.') {
                low
            } else {
                format!(".{low}")
            }
        })
        .collect();

    let paths: Vec<PathBuf> = WalkDir::new(&vault_canon)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                return !is_excluded_dir_in(&excluded, &e.file_name().to_string_lossy());
            }
            true
        })
        .flatten()
        .filter(|e| {
            if !e.file_type().is_file() {
                return false;
            }
            let name = e.file_name().to_string_lossy();
            if is_conflict_filename(&name) {
                return false;
            }
            if !norm_exts.is_empty() {
                let low = name.to_ascii_lowercase();
                if !norm_exts.iter().any(|ext| low.ends_with(ext.as_str())) {
                    return false;
                }
            }
            true
        })
        .map(|e| e.into_path())
        .collect();

    let mut out: Vec<LiveFileMeta> = paths
        .par_iter()
        .filter_map(|path| {
            let rel_path = rel_posix(&vault_canon, path)?;
            let name = path.file_name()?.to_string_lossy().into_owned();
            let stem = path
                .file_stem()
                .map(|s| s.to_string_lossy().into_owned())
                .unwrap_or_default();

            let low = name.to_ascii_lowercase();
            let is_fm_ext = low.ends_with(".md") || low.ends_with(".yaml") || low.ends_with(".yml");

            let (file_id, title) = if is_fm_ext {
                let mut buf = [0u8; 2000];
                if let Some(n) = read_head_into(path, &mut buf) {
                    let head = String::from_utf8_lossy(&buf[..n]);
                    let fid = REFRESH_FID_RE.captures(&head).map(|c| c[1].to_string());
                    let title = REFRESH_TITLE_RE.captures(&head).and_then(|c| {
                        let t = c[1].trim();
                        if t.is_empty() {
                            None
                        } else {
                            Some(t.to_string())
                        }
                    });
                    (fid, title)
                } else {
                    (None, None)
                }
            } else {
                (None, None)
            };

            Some(LiveFileMeta {
                rel_path,
                stem,
                name,
                file_id,
                title,
            })
        })
        .collect();

    out.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
    out
}

/// Rayon parallel scanner matching `,.code-harness.sentinel.py::scan_and_fix_parent_depth_bugs`.
pub fn scan_parent_depth_bugs(vault: &Path) -> Vec<ParentDepthHit> {
    if !vault.is_dir() {
        return Vec::new();
    }
    let vault_canon = canon_stripped(vault);
    let test_dir = dir_by_id(&vault_canon, "wgw68p7akm", "");
    if !test_dir.is_dir() {
        return Vec::new();
    }

    let vault_parent = vault_canon.parent().map(Path::to_path_buf);
    let vault_grandparent = vault_parent
        .as_deref()
        .and_then(Path::parent)
        .map(Path::to_path_buf);

    let py_paths: Vec<PathBuf> = WalkDir::new(&test_dir)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                let name = e.file_name().to_string_lossy();
                return !matches!(
                    name.as_ref(),
                    "target" | "audit-wt" | ".git" | ".venv" | "__pycache__" | "node_modules"
                ) && !name.starts_with('.');
            }
            true
        })
        .flatten()
        .filter(|e| {
            if !e.file_type().is_file() {
                return false;
            }
            let name = e.file_name().to_string_lossy();
            ends_with_ascii_ci(&name, b".py")
        })
        .map(|e| e.into_path())
        .collect();

    let mut hits: Vec<ParentDepthHit> = py_paths
        .par_iter()
        .filter_map(|path| {
            let bytes = fs::read(path).ok()?;
            let text = String::from_utf8_lossy(&bytes);
            if !text.contains("parents[") {
                return None;
            }

            let p_canon = canon_stripped(path);
            let parents: Vec<&Path> = p_canon.ancestors().skip(1).collect();
            let canonical_index = parents
                .iter()
                .position(|&anc| anc == vault_canon.as_path())?;

            let mut bad_indices: Vec<usize> = Vec::new();
            for cap in PARENTS_IDX_RE.captures_iter(&text) {
                let Ok(idx) = cap[1].parse::<usize>() else {
                    continue;
                };
                if let Some(&target) = parents.get(idx) {
                    if target != vault_canon.as_path()
                        && (vault_parent.as_deref() == Some(target)
                            || vault_grandparent.as_deref() == Some(target))
                    {
                        bad_indices.push(idx);
                    }
                }
            }

            if bad_indices.is_empty() {
                return None;
            }
            bad_indices.sort_unstable();
            bad_indices.dedup();

            let rel_path = rel_posix(&vault_canon, &p_canon)?;
            Some(ParentDepthHit {
                rel_path,
                bad_indices,
                canonical_index,
            })
        })
        .collect();

    hits.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
    hits
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::time::SystemTime;

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_registry_scan_{tag}_{}_{}",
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
    fn test_scan_md_modified_since() {
        let td = TempDir::new("mod_since");
        let v = td.path();
        let v100 = vault_core::folder_id::rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let maint = vault_core::folder_id::rel_by_id(v, "q0xak1fez2", "900.maintenance");
        let logs =
            vault_core::folder_id::rel_by_id(v, "fncb0becba", "900.maintenance/910.codey/919.logs");

        write_file(
            v,
            &format!("{v100}/note_a.md"),
            "---\nfile_id: \"abc1234567\"\n---\nbody\n",
        );
        write_file(v, &format!("{v100}/no_id.md"), "# plain\n");
        write_file(v, &format!("{v100}/한글노트.h"), "non-md utf8\n");
        write_file(
            v,
            &format!("{maint}/,.md.registry.id.md"),
            "---\nfile_id: \"idreg00001\"\n---\n",
        );
        write_file(v, &format!("{logs}/skip.md"), "file_id: \"skip123456\"\n");
        write_file(v, ".obsidian/hidden.md", "file_id: \"hid1234567\"\n");

        let hits = scan_md_modified_since(v, 0.0);
        assert_eq!(
            hits,
            vec![
                ModifiedMdHit {
                    rel_path: format!("{v100}/no_id.md"),
                    file_id: None,
                },
                ModifiedMdHit {
                    rel_path: format!("{v100}/note_a.md"),
                    file_id: Some("abc1234567".to_string()),
                },
            ]
        );

        // Future cutoff excludes everything
        let future = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs_f64()
            + 3600.0;
        assert!(scan_md_modified_since(v, future).is_empty());
    }

    #[test]
    fn test_scan_live_file_metadata() {
        let td = TempDir::new("live_meta");
        let v = td.path();
        let v100 = vault_core::folder_id::rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let maint = vault_core::folder_id::rel_by_id(v, "q0xak1fez2", "900.maintenance");
        let test_rel =
            vault_core::folder_id::rel_by_id(v, "wgw68p7akm", "900.maintenance/910.codey/911.test");

        write_file(
            v,
            &format!("{v100}/alpha.md"),
            "---\r\ntitle: \"Alpha Note\"\r\nfile_id: \"fid12345ab\"\r\n---\r\n",
        );
        write_file(
            v,
            &format!("{maint}/cfg.yaml"),
            "title: 'YAML Config'\nfile_id: yaml0001\n",
        );
        write_file(
            v,
            &format!("{maint}/script.py"),
            "file_id: \"py00000001\"\nprint('hi')\n",
        );
        // Should be excluded: conflict file, 911.test (PRESERVE_DIRS), and .git
        write_file(
            v,
            &format!("{v100}/alpha (conflict 2026-11-26).md"),
            "file_id: \"conf000001\"\n",
        );
        write_file(v, &format!("{test_rel}/ignored.py"), "print('skip')\n");
        write_file(v, ".git/ignored.md", "file_id: \"git0000001\"\n");

        let exts = vec![".md".to_string(), ".yaml".to_string(), ".py".to_string()];
        let items = scan_live_file_metadata(v, &exts);
        assert_eq!(items.len(), 3);
        assert_eq!(
            items[0],
            LiveFileMeta {
                rel_path: format!("{v100}/alpha.md"),
                stem: "alpha".to_string(),
                name: "alpha.md".to_string(),
                file_id: Some("fid12345ab".to_string()),
                title: Some("Alpha Note".to_string()),
            }
        );
        assert_eq!(
            items[1],
            LiveFileMeta {
                rel_path: format!("{maint}/cfg.yaml"),
                stem: "cfg".to_string(),
                name: "cfg.yaml".to_string(),
                file_id: Some("yaml0001".to_string()),
                title: Some("YAML Config".to_string()),
            }
        );
        // .py does not read frontmatter (only .md/.yaml/.yml)
        assert_eq!(
            items[2],
            LiveFileMeta {
                rel_path: format!("{maint}/script.py"),
                stem: "script".to_string(),
                name: "script.py".to_string(),
                file_id: None,
                title: None,
            }
        );
    }

    #[test]
    fn test_scan_parent_depth_bugs() {
        let td = TempDir::new("parent_depth");
        // Create nested outer/vault/space structure so parent and grandparent are distinct.
        let space = td.path().join("obsidian").join("vault").join("space");
        let test_rel = vault_core::folder_id::rel_by_id(&space, "wgw68p7akm", "");
        let test_dir = space.join(&test_rel);
        fs::create_dir_all(&test_dir).unwrap();

        // At 911.test/bad.py:
        // parents[0]=911.test, [1]=910.codey, [2]=900.maintenance, [3]=space (canonical),
        // parents[4]=vault (BAD), parents[5]=obsidian (BAD)
        write_file(
            &space,
            &format!("{test_rel}/bad.py"),
            "V1 = Path(__file__).resolve().parents[4]\nV2 = Path(__file__).resolve().parents[5]\nV3 = Path(__file__).resolve().parents[4]\n",
        );
        write_file(
            &space,
            &format!("{test_rel}/good.py"),
            "VAULT = Path(__file__).resolve().parents[3]\n",
        );
        // Nested subdir: canonical = 4, bad = 5 (vault)
        write_file(
            &space,
            &format!("{test_rel}/sub/nested_bad.py"),
            "VAULT = Path(__file__).resolve().parents[5]\n",
        );

        let hits = scan_parent_depth_bugs(&space);
        assert_eq!(
            hits,
            vec![
                ParentDepthHit {
                    rel_path: format!("{test_rel}/bad.py"),
                    bad_indices: vec![4, 5],
                    canonical_index: 3,
                },
                ParentDepthHit {
                    rel_path: format!("{test_rel}/sub/nested_bad.py"),
                    bad_indices: vec![5],
                    canonical_index: 4,
                },
            ]
        );
    }
}
