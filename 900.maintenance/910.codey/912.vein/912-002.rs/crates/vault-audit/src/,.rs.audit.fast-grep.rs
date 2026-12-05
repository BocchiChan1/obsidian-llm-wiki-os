use anyhow::Result;
use rayon::prelude::*;
use regex::{Regex, RegexBuilder};
use serde::Serialize;
use std::fs;
use std::path::{Path, PathBuf};
use vault_core::{normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

pub const FAST_GREP_SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".trash",
    "node_modules",
    "__pycache__",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "914-010.lance",
    "914-009.onnx",
    "_runtime",
    "target",
    "_backups",
    "_superseded",
    "audit-wt",
];

pub const FAST_GREP_DEFAULT_EXTS: &[&str] = &[
    ".md", ".py", ".rs", ".js", ".mjs", ".ts", ".json", ".yaml", ".yml", ".toml", ".bat", ".ps1",
    ".css", ".html", ".txt",
];

const MAX_LINE_CHARS: usize = 240;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct FastGrepHit {
    pub rel_path: String,
    pub line_no: usize,
    pub line_text: String,
}

enum Matcher {
    LiteralExact(String),
    Regex(Regex),
}

impl Matcher {
    fn is_match(&self, line: &str) -> bool {
        match self {
            Matcher::LiteralExact(q) => line.contains(q.as_str()),
            Matcher::Regex(re) => re.is_match(line),
        }
    }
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

fn truncate_chars(s: &str, max_chars: usize) -> String {
    match s.char_indices().nth(max_chars) {
        Some((byte_idx, _)) => s[..byte_idx].to_string(),
        None => s.to_string(),
    }
}

fn is_skip_dir(name: &str) -> bool {
    FAST_GREP_SKIP_DIRS.contains(&name)
}

fn has_allowed_ext(name: &str, allowed_exts: &[String]) -> bool {
    let low = name.to_ascii_lowercase();
    allowed_exts.iter().any(|ext| low.ends_with(ext.as_str()))
}

/// Multi-core Rayon literal/regex search across vault text/code files.
pub fn fast_grep(
    vault: &Path,
    query: &str,
    scope: Option<&Path>,
    exts: Option<&[String]>,
    max_hits: usize,
    ignore_case: bool,
    use_regex: bool,
) -> Result<Vec<FastGrepHit>> {
    if query.is_empty() {
        return Ok(Vec::new());
    }

    let matcher = if use_regex {
        Matcher::Regex(
            RegexBuilder::new(query)
                .case_insensitive(ignore_case)
                .build()?,
        )
    } else if ignore_case {
        Matcher::Regex(
            RegexBuilder::new(&regex::escape(query))
                .case_insensitive(true)
                .build()?,
        )
    } else {
        Matcher::LiteralExact(query.to_string())
    };

    let search_root = match scope {
        Some(s) if s.is_absolute() => s.to_path_buf(),
        Some(s) => vault.join(s),
        None => vault.to_path_buf(),
    };
    if !search_root.exists() {
        return Ok(Vec::new());
    }

    let vault_canon = canon_stripped(vault);
    let root_canon = canon_stripped(&search_root);

    let allowed_exts: Vec<String> = match exts {
        Some(list) if !list.is_empty() => list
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
            .collect(),
        _ => FAST_GREP_DEFAULT_EXTS
            .iter()
            .map(|e| (*e).to_string())
            .collect(),
    };

    let files: Vec<PathBuf> = if root_canon.is_file() {
        vec![root_canon.clone()]
    } else {
        WalkDir::new(&root_canon)
            .into_iter()
            .filter_entry(|e| {
                if e.depth() == 0 {
                    return true;
                }
                if e.file_type().is_dir() {
                    return !is_skip_dir(&e.file_name().to_string_lossy());
                }
                true
            })
            .flatten()
            .filter(|e| {
                e.file_type().is_file()
                    && has_allowed_ext(&e.file_name().to_string_lossy(), &allowed_exts)
            })
            .map(|e| e.into_path())
            .collect()
    };

    let mut hits: Vec<FastGrepHit> = files
        .par_iter()
        .flat_map_iter(|path| {
            let Ok(bytes) = fs::read(path) else {
                return Vec::new();
            };
            // Skip binary files containing NUL in the initial probe window
            let probe = bytes.len().min(4096);
            if bytes[..probe].contains(&0u8) {
                return Vec::new();
            }

            let text = String::from_utf8_lossy(&bytes);
            let rel_path = rel_posix_from(&vault_canon, path)
                .or_else(|| rel_posix_from(&root_canon, path))
                .unwrap_or_else(|| normalize_slash(&path.to_string_lossy()));

            let mut file_hits: Vec<FastGrepHit> = Vec::new();
            for (idx, line) in text.lines().enumerate() {
                if matcher.is_match(line) {
                    file_hits.push(FastGrepHit {
                        rel_path: rel_path.clone(),
                        line_no: idx + 1,
                        line_text: truncate_chars(line, MAX_LINE_CHARS),
                    });
                    if max_hits > 0 && file_hits.len() >= max_hits {
                        break;
                    }
                }
            }
            file_hits
        })
        .collect();

    hits.sort_by(|a, b| {
        a.rel_path
            .cmp(&b.rel_path)
            .then_with(|| a.line_no.cmp(&b.line_no))
    });

    if max_hits > 0 && hits.len() > max_hits {
        hits.truncate(max_hits);
    }

    Ok(hits)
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
                "vault_audit_fast_grep_{tag}_{}_{}",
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
    fn test_literal_case_insensitive_regex_ext_and_max_hits() {
        let td = TempDir::new("search");
        let v = td.path();

        write_file(v, "a.md", "Hello World\nhello world\nneedle_123\n");
        write_file(v, "b.py", "def hello():\n    return 'NEEDLE_999'\n");
        write_file(v, "c.bin", "Hello World should be skipped by ext\n");
        write_file(v, ".git/ignored.md", "Hello World in git\n");
        write_file(v, "audit-wt/ignored.py", "Hello World in audit-wt\n");
        write_file(v, "target/ignored.rs", "Hello World in target\n");

        // Exact literal
        let exact = fast_grep(v, "Hello", None, None, 0, false, false).unwrap();
        assert_eq!(
            exact,
            vec![FastGrepHit {
                rel_path: "a.md".to_string(),
                line_no: 1,
                line_text: "Hello World".to_string(),
            }]
        );

        // Case-insensitive literal
        let ci = fast_grep(v, "hello", None, None, 0, true, false).unwrap();
        assert_eq!(ci.len(), 3);
        assert_eq!(ci[0].rel_path, "a.md");
        assert_eq!(ci[0].line_no, 1);
        assert_eq!(ci[1].rel_path, "a.md");
        assert_eq!(ci[1].line_no, 2);
        assert_eq!(ci[2].rel_path, "b.py");
        assert_eq!(ci[2].line_no, 1);

        // Regex + case-insensitive
        let rx = fast_grep(v, r"needle_\d+", None, None, 0, true, true).unwrap();
        assert_eq!(rx.len(), 2);
        assert_eq!(rx[0].rel_path, "a.md");
        assert_eq!(rx[0].line_no, 3);
        assert_eq!(rx[1].rel_path, "b.py");
        assert_eq!(rx[1].line_no, 2);

        // Extension filter (only .py)
        let py_only =
            fast_grep(v, "hello", None, Some(&[".py".to_string()]), 0, true, false).unwrap();
        assert_eq!(py_only.len(), 1);
        assert_eq!(py_only[0].rel_path, "b.py");

        // max_hits limit preserves deterministic order
        let capped = fast_grep(v, "hello", None, None, 2, true, false).unwrap();
        assert_eq!(capped.len(), 2);
        assert_eq!(capped[0].line_no, 1);
        assert_eq!(capped[1].line_no, 2);

        // Invalid regex returns Err
        assert!(fast_grep(v, "[unclosed", None, None, 0, false, true).is_err());
    }

    #[test]
    fn test_utf8_multibyte_truncation_to_240_chars() {
        let td = TempDir::new("trunc");
        let v = td.path();
        let long_kr = format!("한글검색{}", "가".repeat(300));
        write_file(v, "kr.md", &long_kr);

        let hits = fast_grep(v, "한글검색", None, None, 0, false, false).unwrap();
        assert_eq!(hits.len(), 1);
        assert_eq!(hits[0].line_text.chars().count(), 240);
        assert!(hits[0].line_text.starts_with("한글검색"));
    }
}
