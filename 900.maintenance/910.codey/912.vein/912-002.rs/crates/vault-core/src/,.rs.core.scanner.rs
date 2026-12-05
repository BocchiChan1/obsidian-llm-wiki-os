use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use walkdir::WalkDir;

use crate::folder_id::{dir_by_id, name_by_id};
use crate::frontmatter::extract_file_id_from_head;
use crate::root::{find_vault_root, normalize_slash, to_vault_rel};

pub const STATIC_EXCLUDE_DIRS: &[&str] = &[
    ".obsidian",
    ".git",
    ".claude",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "913-007.npz",
    "914-009.onnx",
    "914-010.lance",
    ".syncthing",
    ".extracted",
    ".trash",
    ".grok",
    ".makemd",
    ".vscode",
    "vault_chunks.lance",
    "target",
    "audit-wt",
    // Retired historical PRESERVE_DIRS guards
    "933.test",       // R-FID-EXEMPT: retired-folder-guard
    "931.tools",      // R-FID-EXEMPT: retired-folder-guard
    "410.legacy-archive", // R-FID-EXEMPT: retired-folder-guard
];

static DEFAULT_EXCLUDED_SET: OnceLock<HashSet<String>> = OnceLock::new();

static CONFLICT_NAME_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?i) \(conflict [^/()]*\)(\.[^./]*)?$").unwrap());

/// Build the full excluded directory name set for `vault`, resolving live folders by `file_id`.
pub fn excluded_dir_set(vault: &Path) -> HashSet<String> {
    let mut set: HashSet<String> = STATIC_EXCLUDE_DIRS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    set.insert(name_by_id(vault, "fncb0becba", "919.logs"));
    set.insert(name_by_id(vault, "wgw68p7akm", "911.test"));
    set.insert(name_by_id(vault, "laa62tqohp", "932.tasks"));
    set.insert(name_by_id(vault, "5tewnjdbnu", "939.logs"));
    set
}

pub fn is_excluded_dir_in(excluded: &HashSet<String>, name: &str) -> bool {
    name.starts_with('.') || excluded.contains(name)
}

pub fn is_excluded_dir(name: &str) -> bool {
    if name.starts_with('.') {
        return true;
    }
    let set = DEFAULT_EXCLUDED_SET.get_or_init(|| excluded_dir_set(&find_vault_root()));
    set.contains(name)
}

pub fn is_conflict_filename(name: &str) -> bool {
    let low = name.to_lowercase();
    low.contains(" (conflict ")
        || low.contains(".sync-conflict-")
        || CONFLICT_NAME_RE.is_match(name)
}

/// Iterate non-excluded, non-conflict `.md` files matching `file-tracker.py::iter_md_files`.
pub fn iter_md_files(vault: &Path) -> Vec<PathBuf> {
    let excluded = excluded_dir_set(vault);
    WalkDir::new(vault)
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
            name.ends_with(".md") && !is_conflict_filename(&name)
        })
        .map(|e| e.into_path())
        .collect()
}

fn load_code_alias_paths(vault: &Path) -> HashMap<String, String> {
    let mut out = HashMap::new();
    let json_dir = dir_by_id(vault, "poqfus22ai", "");
    let logs_dir = dir_by_id(vault, "fncb0becba", "");
    let candidates = [
        json_dir.join(",.json.code-alias-cache.json"),
        logs_dir.join(".code-alias-cache.json"),
    ];
    for p in &candidates {
        let Ok(text) = fs::read_to_string(p) else {
            continue;
        };
        let Ok(val) = serde_json::from_str::<Value>(&text) else {
            continue;
        };
        if let Some(aliases) = val.get("aliases").and_then(|v| v.as_object()) {
            for (fid, item) in aliases {
                if let Some(rel) = item.get("path").and_then(|v| v.as_str()) {
                    if !rel.is_empty() && vault.join(rel).exists() {
                        out.insert(fid.clone(), normalize_slash(rel));
                    }
                }
            }
        }
    }
    out
}

/// Ultra-fast Rayon parallel scan of vault `file_id`s matching `file-tracker.py::_scan_file_id_index()`.
/// Returns `HashMap<file_id, vault_relative_posix_path>`.
pub fn scan_file_id_index(vault: &Path) -> HashMap<String, String> {
    let mut index = load_code_alias_paths(vault);
    let excluded = excluded_dir_set(vault);

    let files: Vec<PathBuf> = WalkDir::new(vault)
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
            e.file_type().is_file() && !is_conflict_filename(&e.file_name().to_string_lossy())
        })
        .map(|e| e.into_path())
        .collect();

    let hits: Vec<(String, String)> = files
        .par_iter()
        .filter_map(|path| {
            let fname = path.file_name()?.to_string_lossy();
            // Sidecar .file-id.<name>.<fid>
            if let Some(rest) = fname.strip_prefix(".file-id.") {
                if let Some((target_name, fid)) = rest.rsplit_once('.') {
                    let target_path = path.parent()?.join(target_name);
                    if target_path.exists() {
                        return Some((fid.to_string(), to_vault_rel(vault, &target_path)));
                    }
                }
            }
            let ext = path.extension().and_then(|e| e.to_str()).unwrap_or("");
            if ext != "md" && ext != "yaml" {
                return None;
            }
            let mut f = fs::File::open(path).ok()?;
            let mut buf = [0u8; 1500];
            let n = f.read(&mut buf).ok()?;
            let head = String::from_utf8_lossy(&buf[..n]);
            let fid = extract_file_id_from_head(&head)?;
            if fid.len() >= 8
                && fid.len() <= 10
                && fid
                    .bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
            {
                return Some((fid, to_vault_rel(vault, path)));
            }
            None
        })
        .collect();

    for (fid, rel) in hits {
        index.insert(fid, rel);
    }

    index
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_conflict_filename() {
        assert!(is_conflict_filename("note (conflict 2026-11-20).md"));
        assert!(is_conflict_filename("foo.sync-conflict-20261120.md"));
        assert!(!is_conflict_filename(
            ",f_sci,,cs;graph-indexing-2026-11-25@spec.note.md"
        ));
    }
}
