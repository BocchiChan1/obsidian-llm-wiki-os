use anyhow::{anyhow, Result};
use once_cell::sync::Lazy;
use regex::Regex;
use serde::Deserialize;
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use walkdir::WalkDir;

use crate::folder_id::{dir_by_id, name_by_id};
use crate::frontmatter::extract_file_id_from_head;
use crate::root::{normalize_slash, strip_win_verbatim};

#[derive(Debug, Default, Clone)]
pub struct IdMaps {
    pub id_to_rel: HashMap<String, String>,
    pub stem_to_id: HashMap<String, String>,
    pub id_to_stem: HashMap<String, String>,
}

#[derive(Deserialize)]
struct TypedIndexCache {
    index: Option<HashMap<String, String>>,
}

const CODE_EXTS: &[&str] = &[
    ".py", ".bat", ".vbs", ".ps1", ".yaml", ".yml", ".json", ".xml",
];

fn insert_entry(fid: String, rel: &str, maps: &mut IdMaps) {
    if rel.is_empty() {
        return;
    }
    let rel_norm = normalize_slash(rel);
    let base = rel_norm.rsplit('/').next().unwrap_or(&rel_norm);
    let stem_owned = base.strip_suffix(".md").unwrap_or(base).to_string();
    let stem_low = stem_owned.to_lowercase();
    maps.id_to_rel.entry(fid.clone()).or_insert(rel_norm);
    maps.id_to_stem
        .entry(fid.clone())
        .or_insert_with(|| stem_owned.clone());
    maps.stem_to_id
        .entry(stem_owned.clone())
        .or_insert_with(|| fid.clone());
    maps.stem_to_id
        .entry(stem_low)
        .or_insert_with(|| fid.clone());

    for ext in CODE_EXTS {
        if let Some(stripped) = stem_owned.strip_suffix(ext) {
            maps.stem_to_id
                .entry(stripped.to_string())
                .or_insert_with(|| fid.clone());
            maps.stem_to_id
                .entry(stripped.to_lowercase())
                .or_insert_with(|| fid.clone());
        }
    }
}

fn insert_cache_json(path: &Path, maps: &mut IdMaps) {
    let Ok(bytes) = fs::read(path) else {
        return;
    };
    if let Ok(typed) = serde_json::from_slice::<TypedIndexCache>(&bytes) {
        if let Some(idx) = typed.index {
            let cap = idx.len();
            maps.id_to_rel.reserve(cap);
            maps.id_to_stem.reserve(cap);
            maps.stem_to_id.reserve(cap * 2);
            for (fid, rel) in idx {
                insert_entry(fid, &rel, maps);
            }
            return;
        }
    }
    let Ok(val) = serde_json::from_slice::<Value>(&bytes) else {
        return;
    };
    let Some(obj) = val.as_object() else {
        return;
    };
    let entries = obj
        .get("entries")
        .or_else(|| obj.get("index"))
        .and_then(|v| v.as_object())
        .unwrap_or(obj);

    for (fid, v) in entries {
        let rel_opt = v.as_str().or_else(|| {
            v.as_object()
                .and_then(|m| m.get("path"))
                .and_then(|p| p.as_str())
        });
        let Some(rel) = rel_opt else { continue };
        insert_entry(fid.clone(), rel, maps);
    }
}

/// Parse `,.md.registry.id.md` table rows (`| \`fid\` | [[target...]]`) with zero regex overhead.
fn insert_registry_md(path: &Path, maps: &mut IdMaps) {
    let Ok(text) = fs::read_to_string(path) else {
        return;
    };
    for line in text.lines() {
        let s = line.trim_start();
        if !s.starts_with('|') {
            continue;
        }
        let rest = s[1..].trim_start();
        let Some(after_bt1) = rest.strip_prefix('`') else {
            continue;
        };
        let Some(bt2) = after_bt1.find('`') else {
            continue;
        };
        let fid = after_bt1[..bt2].trim();
        if fid.is_empty() {
            continue;
        }
        let after_fid = &after_bt1[bt2 + 1..];
        let Some(pipe_pos) = after_fid.find('|') else {
            continue;
        };
        let cell2 = after_fid[pipe_pos + 1..].trim_start();
        let Some(after_link) = cell2.strip_prefix("[[") else {
            continue;
        };
        // Match [^\]|#\\]+
        let end_idx = after_link
            .find([']', '|', '#', '\\'])
            .unwrap_or(after_link.len());
        let raw_target = after_link[..end_idx].trim().trim_end_matches('\\');
        if raw_target.is_empty() {
            continue;
        }

        let rel_norm = normalize_slash(raw_target);
        let base = rel_norm.rsplit('/').next().unwrap_or(&rel_norm);
        let stem = base.strip_suffix(".md").unwrap_or(base);

        maps.id_to_stem
            .entry(fid.to_string())
            .or_insert_with(|| stem.to_string());
        if rel_norm.contains('/') {
            maps.id_to_rel
                .entry(fid.to_string())
                .or_insert_with(|| rel_norm.clone());
        }
        maps.stem_to_id
            .entry(stem.to_string())
            .or_insert_with(|| fid.to_string());
        maps.stem_to_id
            .entry(stem.to_lowercase())
            .or_insert_with(|| fid.to_string());

        for ext in CODE_EXTS {
            if let Some(stripped) = stem.strip_suffix(ext) {
                maps.stem_to_id
                    .entry(stripped.to_string())
                    .or_insert_with(|| fid.to_string());
                maps.stem_to_id
                    .entry(stripped.to_lowercase())
                    .or_insert_with(|| fid.to_string());
            }
        }
    }
}

/// Load only the fast JSON disk caches (~15ms), skipping the 4MB Markdown registry table.
pub fn load_fast_cache_only(vault: &Path) -> IdMaps {
    let mut maps = IdMaps::default();

    let harness_dir = dir_by_id(vault, "febnhxds", "");
    let cache_harness = harness_dir.join(".file-id-index.cache.json");
    if cache_harness.is_file() {
        insert_cache_json(&cache_harness, &mut maps);
    }

    let logs_dir = dir_by_id(vault, "fncb0becba", "");
    let cache_logs = logs_dir.join(".file-id-index.cache.json");
    if cache_logs.is_file() {
        insert_cache_json(&cache_logs, &mut maps);
    }

    maps
}

/// Merge `912-006.md/,.md.registry.id.md` entries into an existing `IdMaps`.
pub fn merge_registry_md(vault: &Path, maps: &mut IdMaps) {
    let md_dir = dir_by_id(vault, "iyhil0zc7n", "");
    let registry_md = md_dir.join(",.md.registry.id.md");
    if registry_md.is_file() {
        insert_registry_md(&registry_md, maps);
    }
}

/// Load `file_id` ↔ relative-path/stem maps matching `token-tools.py::_load_id_maps()`
/// plus the live `919.logs/.file-id-index.cache.json` cache.
pub fn load_id_maps(vault: &Path) -> IdMaps {
    let mut maps = load_fast_cache_only(vault);
    merge_registry_md(vault, &mut maps);
    maps
}

static VALID_FID_QUERY_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^[A-Za-z0-9_.-]{6,32}$").unwrap());

const RESOLVE_EXCL_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    "node_modules",
    "__pycache__",
    "914-010.lance",
    "914-009.onnx",
];

fn canon(p: &Path) -> PathBuf {
    strip_win_verbatim(&fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf()))
}

/// Resolve a file path, stem, wikilink, or `file_id` identically to `token-tools.py::resolve_target_path`.
pub fn resolve_target_path(
    vault: &Path,
    target: &str,
    preloaded_maps: Option<&IdMaps>,
) -> Result<PathBuf> {
    let cand = Path::new(target);
    if cand.is_file() {
        return Ok(canon(cand));
    }
    let cand_v = vault.join(target);
    if cand_v.is_file() {
        return Ok(canon(&cand_v));
    }
    if !target.ends_with(".md") {
        let cand_md = vault.join(format!("{target}.md"));
        if cand_md.is_file() {
            return Ok(canon(&cand_md));
        }
    }

    let mut key = target.trim().to_string();
    if key.starts_with("[[") && key.ends_with("]]") && key.len() >= 4 {
        let inner = &key[2..key.len() - 2];
        let inner = inner.split('|').next().unwrap_or(inner);
        let inner = inner.split('#').next().unwrap_or(inner);
        key = inner.trim().to_string();
    }

    let mut key_variants = vec![key.clone()];
    if key.starts_with('.') {
        key_variants.push(format!(",{key}"));
    } else if !key.starts_with(',') {
        key_variants.push(format!(",.{key}"));
        key_variants.push(format!(",{key}"));
    }

    let fast_dirs = [
        dir_by_id(vault, "jykjezukut", ""),
        dir_by_id(vault, "febnhxds", ""),
        dir_by_id(vault, "wgw68p7akm", ""),
    ];
    for dir in &fast_dirs {
        for kv in &key_variants {
            for cand_name in [kv.clone(), format!("{kv}.py")] {
                let fp = dir.join(&cand_name);
                if fp.is_file() {
                    return Ok(canon(&fp));
                }
            }
        }
    }

    let mut owned_maps;
    let mut merged_registry = preloaded_maps.is_some();
    let maps: &IdMaps = match preloaded_maps {
        Some(m) => m,
        None => {
            owned_maps = load_fast_cache_only(vault);
            // Check fast cache hit first before reading the 4MB Markdown registry
            let mut fast_fid: Option<String> = None;
            for kv in &key_variants {
                if owned_maps.id_to_rel.contains_key(kv) {
                    fast_fid = Some(kv.clone());
                    break;
                }
                if let Some(found) = owned_maps
                    .stem_to_id
                    .get(kv)
                    .or_else(|| owned_maps.stem_to_id.get(&kv.to_lowercase()))
                {
                    fast_fid = Some(found.clone());
                    break;
                }
            }
            if let Some(ref f) = fast_fid {
                if let Some(rel) = owned_maps.id_to_rel.get(f) {
                    let p = vault.join(rel);
                    if p.is_file() {
                        return Ok(canon(&p));
                    }
                }
            }
            if !merged_registry {
                merge_registry_md(vault, &mut owned_maps);
                merged_registry = true;
            }
            let _ = merged_registry;
            &owned_maps
        }
    };

    let mut fid: Option<String> = None;
    for kv in &key_variants {
        if maps.id_to_rel.contains_key(kv) || maps.id_to_stem.contains_key(kv) {
            fid = Some(kv.clone());
            break;
        }
        if let Some(found) = maps
            .stem_to_id
            .get(kv)
            .or_else(|| maps.stem_to_id.get(&kv.to_lowercase()))
        {
            fid = Some(found.clone());
            key = kv.clone();
            break;
        }
    }

    if let Some(ref f) = fid {
        if let Some(rel) = maps.id_to_rel.get(f) {
            let p = vault.join(rel);
            if p.is_file() {
                return Ok(canon(&p));
            }
        }
    }

    let mut search_names: HashSet<String> = HashSet::new();
    let mut search_names_lower: HashSet<String> = HashSet::new();
    for kv in &key_variants {
        search_names.insert(kv.clone());
        search_names.insert(format!("{kv}.md"));
        search_names_lower.insert(kv.to_lowercase());
        search_names_lower.insert(format!("{}.md", kv.to_lowercase()));
    }
    if let Some(ref f) = fid {
        if let Some(st) = maps.id_to_stem.get(f) {
            search_names.insert(st.clone());
            search_names.insert(format!("{st}.md"));
            search_names_lower.insert(st.to_lowercase());
            search_names_lower.insert(format!("{}.md", st.to_lowercase()));
        }
    }

    let npz_dir_name = name_by_id(vault, "epnk3p2mt8", "912-011.npz");

    for entry in WalkDir::new(vault)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                let name = e.file_name().to_string_lossy();
                return !name.starts_with('.')
                    && name.as_ref() != npz_dir_name.as_str()
                    && !RESOLVE_EXCL_DIRS.contains(&name.as_ref());
            }
            true
        })
        .flatten()
    {
        if !entry.file_type().is_file() {
            continue;
        }
        let fname = entry.file_name().to_string_lossy();
        if search_names.contains(fname.as_ref())
            || search_names_lower.contains(&fname.to_lowercase())
        {
            return Ok(canon(entry.path()));
        }
    }

    if VALID_FID_QUERY_RE.is_match(&key) {
        let mut buf = [0u8; 2500];
        for entry in WalkDir::new(vault)
            .into_iter()
            .filter_entry(|e| {
                if e.depth() == 0 {
                    return true;
                }
                if e.file_type().is_dir() {
                    let name = e.file_name().to_string_lossy();
                    return !name.starts_with('.')
                        && name.as_ref() != npz_dir_name.as_str()
                        && !RESOLVE_EXCL_DIRS.contains(&name.as_ref());
                }
                true
            })
            .flatten()
        {
            if !entry.file_type().is_file() {
                continue;
            }
            if !entry.file_name().to_string_lossy().ends_with(".md") {
                continue;
            }
            if let Ok(mut f) = fs::File::open(entry.path()) {
                if let Ok(n) = f.read(&mut buf) {
                    let head = String::from_utf8_lossy(&buf[..n]);
                    if extract_file_id_from_head(&head).as_deref() == Some(key.as_str()) {
                        return Ok(canon(entry.path()));
                    }
                }
            }
        }
    }

    Err(anyhow!("Cannot resolve target file or file_id: {target}"))
}
