use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
#[cfg(test)]
use vault_core::folder_id::rel_by_id;
use vault_core::folder_id::{dir_by_id, name_by_id};
use vault_core::normalize_slash;
use walkdir::WalkDir;

use crate::GraphNoteEntry;

pub const PRUNED_WALK_DIRNAMES: &[&str] = &[
    ".git",
    ".obsidian",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "localbackup",
    "vault_chunks.lance",
    "audit-wt",
    ".trash",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "914-010.lance",
];

static CATEGORY_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r#"(?m)^category:\s*['"]?([^'"\n]+)['"]?"#).expect("valid regex"));

static WIKILINK_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"\[\[([^\]\|#]+)(?:#[^\]\|]+)?(?:\|[^\]]+)?\]\]").expect("valid regex")
});

fn is_pruned_walk_dir(name: &str, data_dir_name: &str) -> bool {
    PRUNED_WALK_DIRNAMES.contains(&name) || name == data_dir_name || name.ends_with(".lance")
}

fn extract_folder_role(dirname: &str) -> String {
    match dirname.split_once('.') {
        Some((_, rest)) => rest.to_lowercase(),
        None => dirname.to_lowercase(),
    }
}

fn collect_raw_dir_candidates(
    dir: &Path,
    depth: usize,
    data_dir_name: &str,
    candidates: &mut Vec<(usize, PathBuf)>,
) {
    let Ok(read_dir) = fs::read_dir(dir) else {
        return;
    };
    let mut subdirs: Vec<(String, PathBuf)> = read_dir
        .flatten()
        .filter_map(|entry| {
            let ft = entry.file_type().ok()?;
            if !ft.is_dir() {
                return None;
            }
            let name = entry.file_name().to_string_lossy().into_owned();
            Some((name, entry.path()))
        })
        .collect();
    subdirs.sort_by(|a, b| a.0.cmp(&b.0));

    for (name, path) in subdirs {
        if name.starts_with('.')
            || name.starts_with('-')
            || name.starts_with('`')
            || is_pruned_walk_dir(&name, data_dir_name)
        {
            continue;
        }
        let role = extract_folder_role(&name);
        if role == "raw" {
            candidates.push((depth + 1, path));
            continue;
        }
        if depth < 2 && matches!(role.as_str(), "maintenance" | "llm-wiki") {
            collect_raw_dir_candidates(&path, depth + 1, data_dir_name, candidates);
        }
    }
}

/// Locate `900.maintenance/940.llm-wiki/941.raw` with dynamic fallback matching
/// `,.py.graph.color-and-map.py::discover_raw_dir`.
pub fn discover_raw_dir(vault: &Path) -> Option<PathBuf> {
    if !vault.is_dir() {
        return None;
    }
    let canonical = dir_by_id(vault, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
    if canonical.is_dir() {
        return Some(canonical);
    }

    let data_dir_name = name_by_id(vault, "8rhnifpzxq", "914.data");
    let mut candidates: Vec<(usize, PathBuf)> = Vec::new();
    collect_raw_dir_candidates(vault, 0, &data_dir_name, &mut candidates);
    if candidates.is_empty() {
        return None;
    }
    // Stable sort descending by depth (matching Python `sorted(..., key=len(parts), reverse=True)[0]`).
    candidates.sort_by_key(|a| std::cmp::Reverse(a.0));
    Some(candidates.remove(0).1)
}

fn parse_links_and_category(full_path: &Path) -> (String, Vec<String>) {
    let Ok(bytes) = fs::read(full_path) else {
        return (String::new(), Vec::new());
    };
    let lossy = String::from_utf8_lossy(&bytes);
    let content = if lossy.contains('\r') {
        lossy.replace("\r\n", "\n").replace('\r', "\n")
    } else {
        lossy.into_owned()
    };

    let mut category = String::new();
    if let Some(after_open) = content.strip_prefix("---") {
        if let Some(rel_end) = after_open.find("\n---") {
            let fm = &after_open[..rel_end];
            if let Some(caps) = CATEGORY_RE.captures(fm) {
                if let Some(m) = caps.get(1) {
                    category = m.as_str().trim().to_string();
                }
            }
        }
    }

    let outlinks: Vec<String> = WIKILINK_RE
        .captures_iter(&content)
        .filter_map(|caps| {
            let trimmed = caps.get(1)?.as_str().trim();
            if trimmed.is_empty() {
                None
            } else {
                Some(trimmed.to_string())
            }
        })
        .collect();

    (category, outlinks)
}

struct ScannedCandidate {
    full_path: PathBuf,
    rel: String,
    logical_path: String,
    domain_dir: String,
    name: String,
    stem: String,
}

/// Scan all `.note.md` notes inside `941.raw` matching `,.py.graph.color-and-map.py::scan_vault`.
pub fn scan_vault_graph(vault: &Path, parse_links: bool) -> HashMap<String, GraphNoteEntry> {
    let Some(raw_dir) = discover_raw_dir(vault) else {
        return HashMap::new();
    };
    if raw_dir == vault || !raw_dir.is_dir() {
        return HashMap::new();
    }

    let Ok(raw_rel_path) = raw_dir.strip_prefix(vault) else {
        return HashMap::new();
    };
    let raw_rel = normalize_slash(&raw_rel_path.to_string_lossy());
    if raw_rel.is_empty() {
        return HashMap::new();
    }

    let data_dir_name = name_by_id(vault, "8rhnifpzxq", "914.data");
    let mut candidates: Vec<ScannedCandidate> = Vec::new();
    for entry in WalkDir::new(&raw_dir)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                let name = e.file_name().to_string_lossy();
                return !is_pruned_walk_dir(&name, &data_dir_name);
            }
            true
        })
        .flatten()
    {
        if !entry.file_type().is_file() {
            continue;
        }
        // Skip shallow root files directly under `raw_dir` where `dom_rel` is empty.
        if entry.depth() <= 1 {
            continue;
        }
        let name = entry.file_name().to_string_lossy().into_owned();
        if !name.ends_with(".note.md") || name.starts_with(",.raw.") {
            continue;
        }
        let Some(parent) = entry.path().parent() else {
            continue;
        };
        let Ok(dom_rel_path) = parent.strip_prefix(&raw_dir) else {
            continue;
        };
        let domain_dir = normalize_slash(&dom_rel_path.to_string_lossy());
        if domain_dir.is_empty() {
            continue;
        }

        let rel = format!("{raw_rel}/{domain_dir}/{name}");
        let logical_path = format!("{domain_dir}/{name}");
        let stem = name.strip_suffix(".md").unwrap_or(&name).to_string();

        candidates.push(ScannedCandidate {
            full_path: entry.into_path(),
            rel,
            logical_path,
            domain_dir,
            name,
            stem,
        });
    }

    if parse_links {
        candidates
            .into_par_iter()
            .map(|c| {
                let (category, outlinks) = parse_links_and_category(&c.full_path);
                let key = c.rel.clone();
                let entry = GraphNoteEntry {
                    path: c.rel,
                    logical_path: c.logical_path,
                    domain_dir: c.domain_dir,
                    name: c.name,
                    stem: c.stem,
                    tags: Vec::new(),
                    category,
                    outlinks,
                };
                (key, entry)
            })
            .collect()
    } else {
        candidates
            .into_iter()
            .map(|c| {
                let key = c.rel.clone();
                let entry = GraphNoteEntry {
                    path: c.rel,
                    logical_path: c.logical_path,
                    domain_dir: c.domain_dir,
                    name: c.name,
                    stem: c.stem,
                    tags: Vec::new(),
                    category: String::new(),
                    outlinks: Vec::new(),
                };
                (key, entry)
            })
            .collect()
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
                "vault_audit_graph_{tag}_{}_{}",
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
    fn test_scan_vault_graph_filters_and_parses_links() {
        let tv = TempVault::new("basic");
        let raw_rel = rel_by_id(tv.path(), "llmwikiraw", "");
        let sci_rel = rel_by_id(tv.path(), "j3q7hmbg0h", "");
        let v_rel = rel_by_id(tv.path(), "dttqnjmvhe", "");
        let nat_sci = name_by_id(tv.path(), "ykivdqdm4d", "");
        let raw = tv.path().join(&raw_rel);
        let sci = raw.join(&sci_rel);
        let pruned_git = raw.join(format!("{v_rel}/.git"));
        let pruned_lance = raw.join(format!("{v_rel}/custom.lance"));
        fs::create_dir_all(&sci).unwrap();
        fs::create_dir_all(&pruned_git).unwrap();
        fs::create_dir_all(&pruned_lance).unwrap();

        // Shallow root files under 941.raw must be skipped.
        fs::write(raw.join("shallow.note.md"), "[[ignored]]").unwrap();
        fs::write(raw.join(",.raw.folders-overview.note.md"), "[[ignored]]").unwrap();

        // Non-.note.md and ,.raw.* files in domain dirs must be skipped.
        fs::write(sci.join(",.raw.list.science.note.md"), "[[ignored]]").unwrap();
        fs::write(sci.join("110.science.md"), "[[ignored]]").unwrap();

        // Files inside pruned dirs must be skipped.
        fs::write(pruned_git.join("hidden.note.md"), "[[ignored]]").unwrap();
        fs::write(pruned_lance.join("vec.note.md"), "[[ignored]]").unwrap();

        // Valid .note.md with CRLF line endings, category, and wikilinks (with heading & alias).
        let note_content = format!(
            "---\r\ntitle: \"Quantum\"\r\ncategory: \"[[{nat_sci}]]\"\r\n---\r\nSee [[Target One#Sec 1|Alias]] and [[Target Two]] and [[   ]].\r\n"
        );
        fs::write(sci.join(",n_sci,,phys;quantum.note.md"), note_content).unwrap();

        let no_links = scan_vault_graph(tv.path(), false);
        assert_eq!(no_links.len(), 1);
        let key = format!("{raw_rel}/{sci_rel}/,n_sci,,phys;quantum.note.md");
        let e0 = no_links.get(&key).expect("expected entry");
        assert_eq!(e0.path, key);
        assert_eq!(
            e0.logical_path,
            format!("{sci_rel}/,n_sci,,phys;quantum.note.md")
        );
        assert_eq!(e0.domain_dir, sci_rel);
        assert_eq!(e0.name, ",n_sci,,phys;quantum.note.md");
        assert_eq!(e0.stem, ",n_sci,,phys;quantum.note");
        assert!(e0.tags.is_empty());
        assert!(e0.category.is_empty());
        assert!(e0.outlinks.is_empty());

        let with_links = scan_vault_graph(tv.path(), true);
        let e1 = with_links.get(&key).expect("expected entry with links");
        assert_eq!(e1.category, format!("[[{nat_sci}]]"));
        assert_eq!(
            e1.outlinks,
            vec![nat_sci, "Target One".to_string(), "Target Two".to_string(),]
        );
    }

    #[test]
    fn test_discover_raw_dir_dynamic_fallback() {
        let tv = TempVault::new("dynamic");
        let custom_raw = tv
            .path()
            .join("999.maintenance/999.llm-wiki/999.raw/100.vault");
        fs::create_dir_all(&custom_raw).unwrap();
        fs::write(
            custom_raw.join(",arts,,vt;test.note.md"),
            "---\n---\n[[LinkA]]\n",
        )
        .unwrap();

        let found = scan_vault_graph(tv.path(), true);
        assert_eq!(found.len(), 1);
        let key = "999.maintenance/999.llm-wiki/999.raw/100.vault/,arts,,vt;test.note.md";
        assert_eq!(found[key].outlinks, vec!["LinkA".to_string()]);
    }
}
