use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::fs;
use std::io::{ErrorKind, Read};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use std::time::UNIX_EPOCH;
use vault_core::folder_id::{dir_by_id, name_by_id, rel_by_id};
use vault_core::{find_vault_root, normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

const CODE_SKILL_MAX_BYTES: u64 = 600_000;

static BAD_TEST_DIR_SEG: OnceLock<String> = OnceLock::new();

fn resolved_raw_rel(vault: &Path) -> String {
    rel_by_id(vault, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw")
}

fn resolved_compiled_wiki_rel(vault: &Path) -> String {
    rel_by_id(vault, "llmwikikb1", "900.maintenance/940.llm-wiki/942.wiki")
}

static FM_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?s)\A---\s*\n(.*?)\n---\s*").expect("valid FM_RE"));
static FID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:[^\S\n]*["']?([A-Za-z0-9_-]{6,32})["']?[^\S\n]*$"#)
        .expect("valid FID_RE")
});
static RAW_SOURCE_ID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^[ \t]*raw_source_id:[ \t]*["']?([A-Za-z0-9_-]+)["']?"#)
        .expect("valid RAW_SOURCE_ID_RE")
});
static TITLE_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^title:[^\S\n]*["']?(.+?)["']?[^\S\n]*$"#).expect("valid TITLE_RE")
});
static OUTLINK_ID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"^\s*-\s*["']([A-Za-z0-9_-]{6,32})["'](?:\s*#\s*(.+))?$"#)
        .expect("valid OUTLINK_ID_RE")
});
static WIKILINK_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]").expect("valid WIKILINK_RE"));
static RAW_MANIFEST_WL_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\[\[[^\]]+\]\]").expect("valid RAW_MANIFEST_WL_RE"));
static PY_REF_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r",\.py\.[A-Za-z0-9_.-]+\.py").expect("valid PY_REF_RE"));
static HEADING_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?m)^(#{1,4})\s+(.+?)\s*$").expect("valid HEADING_RE"));
static SOURCE_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r"(?mi)^(#{2,5}[^\S\n]+[^\n]*(?:\bsources\b|출처|참고문헌|References)[^\n]*)\n((?:[ \t]*[-*0-9>][^\n]*\n|[^\S\n]*\n)+)",
    )
    .expect("valid SOURCE_RE")
});
static ONTOLOGY_VALUE_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^ontology_value:[^\S\n]*"((?:[^"\\]|\\.)*)"[^\S\n]*$"#)
        .expect("valid ONTOLOGY_VALUE_RE")
});

/// Single markdown catalog entry returned by `scandir_markdown_catalog`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CatalogMdEntry {
    pub rel_path: String,
    pub stem: String,
    pub name: String,
    pub parent_rel: String,
    pub mtime_ns: u128,
    pub size: u64,
}

/// Result returned by `scandir_markdown_catalog`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct SpeChanCatalogScanResult {
    pub files: Vec<CatalogMdEntry>,
    pub dir_mtimes: HashMap<String, u128>,
}

/// Result returned by `build_bm25f_csr`.
#[derive(Debug, Clone, Default, PartialEq, Serialize)]
pub struct Bm25fCsrResult {
    pub active_tids: Vec<u32>,
    pub indptr_bytes: Vec<u8>,
    pub flat_docs_bytes: Vec<u8>,
    pub flat_packed_bytes: Vec<u8>,
    pub nw0: Vec<f64>,
    pub nw1: Vec<f64>,
    pub nw2: Vec<f64>,
    pub nw3: Vec<f64>,
}

/// Folder metadata record returned by `scan_llm_wiki_vault_batch`.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct WikiFolderRecord {
    pub rel_dir: String,
    pub name: String,
    pub depth: usize,
    pub top_domain: String,
    pub domain_slug: String,
    pub wiki_subfolder: String,
    pub folder_note_rel: String,
    pub folder_note_id: String,
    pub has_folder_note: bool,
    pub md_count: usize,
    pub other_count: usize,
    pub direct_other_count: usize,
    /// `(file_name, ext_lower_or_dash, size_bytes)` — Python computes `round(size_bytes / 1024.0, 1)`.
    pub other_files_meta: Vec<(String, String, u64)>,
    pub other_sample: Vec<String>,
    pub total_files: usize,
    pub max_mtime_secs: f64,
}

/// Markdown metadata record returned by `scan_llm_wiki_vault_batch`.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct WikiMdRecord {
    pub rel_path: String,
    pub logical_rel_path: String,
    pub name: String,
    pub stem: String,
    pub parent_rel: String,
    pub top_domain: String,
    pub domain_slug: String,
    pub wiki_subfolder: String,
    pub file_id: String,
    pub title: String,
    pub raw_type: Vec<String>,
    pub raw_category: Vec<String>,
    pub raw_tags: Vec<String>,
    pub raw_target: Vec<String>,
    pub raw_space: Vec<String>,
    pub raw_personality: Vec<String>,
    pub raw_matter: Vec<String>,
    pub raw_energy: Vec<String>,
    pub raw_method: Vec<String>,
    pub raw_form: Vec<String>,
    pub raw_info: Vec<String>,
    pub source_heading: String,
    pub source_bullets: Vec<String>,
    pub ids_outlink: Vec<(String, String)>,
    pub wikilinks: Vec<String>,
    pub py_refs: Vec<String>,
    pub headings: Vec<String>,
    pub size: u64,
    pub mtime_secs: f64,
}

/// Combined folder topology + parallel markdown metadata batch for `llm-wiki.engine.py`.
#[derive(Debug, Clone, Default, PartialEq, Serialize)]
pub struct LlmWikiVaultScanBatch {
    pub folders: Vec<WikiFolderRecord>,
    pub md_files: Vec<WikiMdRecord>,
}

/// Single wiki/raw-manifest record for `audit_wiki_rules`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct WikiAuditFileEntry {
    pub rel_path: String,
    pub name: String,
    pub is_in_entities_root: bool,
    pub file_id: String,
    pub categories: Vec<String>,
    pub types: Vec<String>,
    pub ontology_axis: Vec<String>,
    pub ontology_value: Option<String>,
    pub ids_outlink: Vec<String>,
}

/// Batch returned by `scan_wiki_audit_files`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct WikiAuditFilesBatch {
    pub files: Vec<WikiAuditFileEntry>,
    pub raw_manifests: Vec<(String, usize, bool)>,
    pub raw_conflicts: Vec<String>,
}

/// Single ranked code/skill slice candidate returned by `scan_code_and_skill_slices`.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct CodeSkillSliceCandidate {
    pub rel_path: String,
    pub stem: String,
    pub is_py: bool,
    pub score: f64,
    pub best_line: usize,
    pub best_end: usize,
    pub file_lines: usize,
    pub snippet: String,
    pub matched_toks: Vec<String>,
    /// Populated ONLY for `.py` finalists; always empty for `.md`.
    pub content: String,
}

/// Result returned by `scan_code_and_skill_slices`.
#[derive(Debug, Clone, Default, PartialEq, Serialize)]
pub struct CodeSkillSlicesResult {
    pub total_lines_scanned: usize,
    pub candidates: Vec<CodeSkillSliceCandidate>,
}

/// Single raw note record returned by `scan_rsi_raw_notes`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RsiRawNoteRecord {
    pub stem: String,
    pub title: String,
    pub aliases: Vec<String>,
    pub targets: Vec<String>,
    pub spaces: Vec<String>,
    pub matters: Vec<String>,
    pub personality: Vec<String>,
    pub blob: String,
}

/// Missing/stale cskill issue item returned by `scan_rsi_py_opportunities`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CskillOpportunityIssue {
    pub py: String,
    pub issue: String,
}

/// Result returned by `scan_rsi_py_opportunities`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RsiPyOpportunitiesScan {
    pub cuda_missing_alloc_conf: Vec<String>,
    pub stale_or_missing_cskills: Vec<CskillOpportunityIssue>,
    pub subprocess_candidates: Vec<(String, String)>,
}

#[inline]
fn py_path_stem_suffix(name: &str) -> (&str, &str) {
    if let Some(i) = name.rfind('.') {
        if i > 0 && i < name.len() - 1 {
            return (&name[..i], &name[i..]);
        }
    }
    (name, "")
}

#[inline]
fn take_chars_slice(s: &str, max_chars: usize) -> &str {
    match s.char_indices().nth(max_chars) {
        Some((idx, _)) => &s[..idx],
        None => s,
    }
}

fn meta_mtime_ns(meta: &fs::Metadata) -> u128 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_nanos())
        .unwrap_or(0)
}

fn meta_mtime_secs(meta: &fs::Metadata) -> f64 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

fn rel_posix_from(base: &Path, path: &Path) -> Option<String> {
    if let Ok(rel) = path.strip_prefix(base) {
        return Some(normalize_slash(&rel.to_string_lossy()));
    }
    let b_str = normalize_slash(&base.to_string_lossy());
    let p_str = normalize_slash(&path.to_string_lossy());
    let b_trimmed = b_str.trim_end_matches('/');
    let b_low = b_trimmed.to_lowercase();
    let p_low = p_str.to_lowercase();
    if p_low.starts_with(&format!("{b_low}/")) {
        if b_trimmed.len() == b_low.len() {
            if let Some(rest) = p_str.get(b_trimmed.len() + 1..) {
                return Some(rest.to_string());
            }
        } else {
            let skip_chars = b_trimmed.chars().count() + 1;
            return Some(p_str.chars().skip(skip_chars).collect());
        }
    }
    if p_low == b_low {
        return Some(String::new());
    }
    None
}

fn rel_posix_with_fallback(vault_stripped: &Path, vault_canon: &Path, path: &Path) -> String {
    if let Some(rel) = rel_posix_from(vault_stripped, path) {
        return rel;
    }
    if let Some(rel) = rel_posix_from(vault_canon, path) {
        return rel;
    }
    let p_canon =
        strip_win_verbatim(&fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf()));
    rel_posix_from(vault_canon, &p_canon)
        .unwrap_or_else(|| normalize_slash(&path.to_string_lossy()))
}

/// Decode UTF-8 dropping invalid byte sequences, matching Python `errors="ignore"`.
fn decode_utf8_ignore(bytes: &[u8]) -> String {
    match std::str::from_utf8(bytes) {
        Ok(s) => s.to_string(),
        Err(_) => {
            let mut out = String::with_capacity(bytes.len());
            let mut rest = bytes;
            while !rest.is_empty() {
                match std::str::from_utf8(rest) {
                    Ok(valid) => {
                        out.push_str(valid);
                        break;
                    }
                    Err(err) => {
                        let valid_up_to = err.valid_up_to();
                        if valid_up_to > 0 {
                            if let Ok(valid) = std::str::from_utf8(&rest[..valid_up_to]) {
                                out.push_str(valid);
                            }
                        }
                        let skip = err.error_len().unwrap_or(rest.len() - valid_up_to);
                        rest = &rest[valid_up_to + skip..];
                    }
                }
            }
            out
        }
    }
}

/// Universal newline translation matching Python text mode (`\r\n` -> `\n`, lone `\r` -> `\n`).
fn normalize_universal_newlines(s: String) -> String {
    if !s.contains('\r') {
        return s;
    }
    let mut out = String::with_capacity(s.len());
    let mut chars = s.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\r' {
            if chars.peek() == Some(&'\n') {
                let _ = chars.next();
            }
            out.push('\n');
        } else {
            out.push(c);
        }
    }
    out
}

fn read_text_utf8_ignore_lf(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    Some(normalize_universal_newlines(decode_utf8_ignore(&bytes)))
}

fn read_text_prefix_chars(path: &Path, max_chars: usize) -> Option<String> {
    if max_chars == 0 {
        return Some(String::new());
    }
    let mut file = fs::File::open(path).ok()?;
    let byte_cap = max_chars.saturating_mul(4).saturating_add(4096);
    let mut buf = Vec::with_capacity(byte_cap.min(65536));
    let mut chunk = [0u8; 8192];
    let mut hit_eof = false;
    while buf.len() < byte_cap {
        let want = (byte_cap - buf.len()).min(chunk.len());
        match file.read(&mut chunk[..want]) {
            Ok(0) => {
                hit_eof = true;
                break;
            }
            Ok(n) => buf.extend_from_slice(&chunk[..n]),
            Err(e) if e.kind() == ErrorKind::Interrupted => continue,
            Err(_) => return None,
        }
    }
    let decoded = normalize_universal_newlines(decode_utf8_ignore(&buf));
    if hit_eof {
        return Some(take_chars_slice(&decoded, max_chars).to_string());
    }
    if let Some((byte_idx, _)) = decoded.char_indices().nth(max_chars) {
        return Some(decoded[..byte_idx].to_string());
    }
    // Rare fallback when heavy invalid byte runs caused fewer than `max_chars` decoded chars.
    let full = read_text_utf8_ignore_lf(path)?;
    Some(take_chars_slice(&full, max_chars).to_string())
}

fn u32_slice_to_le_bytes(vals: &[u32]) -> Vec<u8> {
    let mut out = Vec::with_capacity(vals.len() * 4);
    for &v in vals {
        out.extend_from_slice(&v.to_le_bytes());
    }
    out
}

/// Exact port of `llm-wiki.engine.py::_is_bad_test_fixture`.
pub fn is_bad_test_fixture(rel_path: &str, name: &str) -> bool {
    let low_name = name.to_lowercase();
    if low_name.starts_with(",.wiki.") {
        return false;
    }
    let stem_low = low_name.strip_suffix(".md").unwrap_or(&low_name);
    if low_name.ends_with(".bad.md") || stem_low.ends_with(".bad") || low_name.contains(".bad.") {
        return true;
    }
    let norm_rel = format!(
        "/{}/",
        rel_path.replace('\\', "/").to_lowercase().trim_matches('/')
    );
    let test_seg = BAD_TEST_DIR_SEG.get_or_init(|| {
        let test_name = name_by_id(&find_vault_root(), "wgw68p7akm", "911.test").to_lowercase();
        format!("/{test_name}/")
    });
    if norm_rel.contains(test_seg.as_str())
        && (low_name.contains(".bad") || low_name.starts_with("bad_"))
    {
        return true;
    }
    false
}

/// Exact port of `llm-wiki.engine.py::_extract_yaml_values`.
pub fn extract_yaml_values(fm_text: &str, key: &str) -> Vec<String> {
    let key_colon = format!("{key}:");
    if fm_text.is_empty() || !fm_text.contains(&key_colon) {
        return Vec::new();
    }

    let mut out: Vec<String> = Vec::new();
    let mut seen: HashSet<String> = HashSet::new();

    let mut add_item = |raw_item: &str| {
        let before_hash = raw_item.split('#').next().unwrap_or("");
        let mut val = before_hash.trim().trim_matches(&['"', '\'', '`'][..]);
        if let Some(rest) = val.strip_prefix("- ") {
            val = rest.trim().trim_matches(&['"', '\'', '`'][..]);
        }
        if !val.is_empty()
            && !matches!(val, "[]" | "null" | "None" | "~")
            && seen.insert(val.to_string())
        {
            out.push(val.to_string());
        }
    };

    let lines: Vec<&str> = fm_text.lines().map(|l| l.trim_end_matches('\r')).collect();

    // Pass 1: inline values (`^[ \t]*<key>:[ \t]*([^\r\n#]+)$`)
    for &line in &lines {
        let trimmed_start = line.trim_start_matches([' ', '\t']);
        if let Some(after_key) = trimmed_start.strip_prefix(&key_colon) {
            let after_ws = after_key.trim_start_matches([' ', '\t']);
            if after_ws.is_empty() || after_ws.contains('#') {
                continue;
            }
            let raw_line = after_ws.trim();
            if raw_line.is_empty() {
                continue;
            }
            if raw_line.starts_with('[') && raw_line.ends_with(']') && raw_line.len() >= 2 {
                for part in raw_line[1..raw_line.len() - 1].split(',') {
                    add_item(part);
                }
            } else if !raw_line.starts_with('-') {
                add_item(raw_line);
            }
        }
    }

    // Pass 2: first matching block list (`^[ \t]*<key>:[ \t]*\r?\n((?:[ \t]*-[ \t]*[^\r\n]+\r?\n?)+)`)
    let mut i = 0;
    while i + 1 < lines.len() {
        let trimmed_start = lines[i].trim_start_matches([' ', '\t']);
        if let Some(after_key) = trimmed_start.strip_prefix(&key_colon) {
            if after_key.trim_matches([' ', '\t']).is_empty() {
                let first_item = lines[i + 1].trim_start_matches([' ', '\t']);
                if let Some(after_dash) = first_item.strip_prefix('-') {
                    if !after_dash.is_empty() {
                        let mut j = i + 1;
                        while j < lines.len() {
                            let cand = lines[j].trim_start_matches([' ', '\t']);
                            if let Some(rest_dash) = cand.strip_prefix('-') {
                                if !rest_dash.is_empty() {
                                    let val = rest_dash.trim_start_matches([' ', '\t']);
                                    if !val.is_empty() {
                                        add_item(val);
                                    }
                                    j += 1;
                                    continue;
                                }
                            }
                            break;
                        }
                        break;
                    }
                }
            }
        }
        i += 1;
    }

    out
}

/// Exact port of `rsi-engine.py::_extract_yaml_list_field`.
pub fn extract_yaml_list_field_rsi(fm: &str, key: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    let mut in_block = false;
    let key_colon = format!("{key}:");

    for raw_line in fm.lines() {
        let line = raw_line.trim_end_matches('\r');
        if in_block {
            let trimmed_start = line.trim_start();
            if let Some(after_dash) = trimmed_start.strip_prefix('-') {
                if !after_dash.is_empty() {
                    let val = after_dash.trim().trim_matches(&['"', '\''][..]);
                    if !val.is_empty() && val != "∩" {
                        out.push(val.to_string());
                    }
                    continue;
                }
            }
            if !line.trim().is_empty() && !line.starts_with(' ') {
                break;
            }
        } else if let Some(rest) = line.strip_prefix(&key_colon) {
            let trimmed = rest.trim();
            if trimmed.is_empty() {
                in_block = true;
            } else {
                let raw_v = trimmed.trim_matches(&['[', ']', '"', '\''][..]);
                for part in raw_v.split(',') {
                    let cl = part.trim().trim_matches(&['"', '\''][..]);
                    if !cl.is_empty() && cl != "∩" {
                        out.push(cl.to_string());
                    }
                }
                break;
            }
        }
    }

    out
}

/// 1. Fast non-symlink markdown catalog scanner for `llm-wiki-readonly-chat.py`.
pub fn scandir_markdown_catalog(
    vault_root: &Path,
    roots: &[String],
    skip_parts: &[String],
) -> SpeChanCatalogScanResult {
    let vault_stripped = strip_win_verbatim(vault_root);
    let vault_canon = strip_win_verbatim(
        &fs::canonicalize(&vault_stripped).unwrap_or_else(|_| vault_stripped.clone()),
    );
    let skip_set: HashSet<&str> = skip_parts.iter().map(String::as_str).collect();

    let mut all_files: Vec<CatalogMdEntry> = Vec::new();
    let mut unique_parents: HashMap<String, PathBuf> = HashMap::new();

    for root in roots {
        let rp = Path::new(root);
        let root_path = if rp.is_absolute() {
            strip_win_verbatim(rp)
        } else {
            vault_stripped.join(rp)
        };
        if !root_path.is_dir() {
            continue;
        }

        let mut root_files: Vec<CatalogMdEntry> = Vec::new();
        let walker = WalkDir::new(&root_path)
            .follow_links(false)
            .into_iter()
            .filter_entry(|e| {
                if e.depth() == 0 {
                    return true;
                }
                let name = e.file_name().to_string_lossy();
                !skip_set.contains(name.as_ref()) && !name.starts_with(".git")
            });

        for entry in walker.flatten() {
            if entry.depth() == 0 || !entry.file_type().is_file() {
                continue;
            }
            let name = entry.file_name().to_string_lossy().into_owned();
            if !name.ends_with(".md") {
                continue;
            }
            let Ok(meta) = entry.metadata() else {
                continue;
            };
            let path = entry.path();
            let rel_path = rel_posix_with_fallback(&vault_stripped, &vault_canon, path);
            let stem = path
                .file_stem()
                .map(|s| s.to_string_lossy().into_owned())
                .unwrap_or_else(|| py_path_stem_suffix(&name).0.to_string());
            let parent_rel = match path.parent() {
                Some(parent) => {
                    let prel = rel_posix_with_fallback(&vault_stripped, &vault_canon, parent);
                    unique_parents
                        .entry(prel.clone())
                        .or_insert_with(|| parent.to_path_buf());
                    prel
                }
                None => String::new(),
            };
            root_files.push(CatalogMdEntry {
                rel_path,
                stem,
                name,
                parent_rel,
                mtime_ns: meta_mtime_ns(&meta),
                size: meta.len(),
            });
        }

        root_files.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
        all_files.extend(root_files);
    }

    let mut dir_mtimes: HashMap<String, u128> = HashMap::with_capacity(unique_parents.len());
    for (parent_rel, parent_path) in unique_parents {
        if let Ok(meta) = fs::metadata(&parent_path) {
            dir_mtimes.insert(parent_rel, meta_mtime_ns(&meta));
        }
    }

    SpeChanCatalogScanResult {
        files: all_files,
        dir_mtimes,
    }
}

/// 2. Exact Rust CSR compiler for `llm-wiki-readonly-chat.py::_rebuild_bm25f_inverted_index()`.
pub fn build_bm25f_csr<B: AsRef<[u8]>>(
    doc_ids_blobs: &[B],
    doc_vals_blobs: &[B],
    doc_dls: &[(u32, u32, u32, u32)],
    n_vocab: usize,
    field_weights: (f64, f64, f64, f64),
    b: f64,
    b_body: f64,
) -> Bm25fCsrResult {
    let n_docs = doc_dls.len();
    if n_docs == 0 {
        return Bm25fCsrResult {
            active_tids: Vec::new(),
            indptr_bytes: 0u32.to_le_bytes().to_vec(),
            flat_docs_bytes: Vec::new(),
            flat_packed_bytes: Vec::new(),
            nw0: Vec::new(),
            nw1: Vec::new(),
            nw2: Vec::new(),
            nw3: Vec::new(),
        };
    }

    let n_blobs = n_docs.min(doc_ids_blobs.len()).min(doc_vals_blobs.len());

    // Pass 1: count document frequency per vocab term ID
    let mut df = vec![0u32; n_vocab];
    for doc_id in 0..n_blobs {
        let ids_b = doc_ids_blobs[doc_id].as_ref();
        let vals_b = doc_vals_blobs[doc_id].as_ref();
        let pairs = ids_b.len().min(vals_b.len()) / 4;
        let (id_chunks, _) = ids_b[..pairs * 4].as_chunks::<4>();
        for chunk in id_chunks {
            let tid = u32::from_le_bytes(*chunk) as usize;
            if tid < n_vocab {
                df[tid] += 1;
            }
        }
    }

    let mut active_tids: Vec<u32> = Vec::new();
    let mut tid_to_slot = vec![u32::MAX; n_vocab];
    let mut indptr: Vec<u32> = Vec::new();
    indptr.push(0u32);
    let mut running: u32 = 0;

    for (tid, &count) in df.iter().enumerate() {
        if count > 0 {
            let slot = active_tids.len() as u32;
            tid_to_slot[tid] = slot;
            active_tids.push(tid as u32);
            running = running.saturating_add(count);
            indptr.push(running);
        }
    }

    // Pass 2: scatter doc_ids and packed TF words into CSR flat arrays
    let total_nnz = running as usize;
    let mut flat_docs = vec![0u32; total_nnz];
    let mut flat_packed = vec![0u32; total_nnz];
    let mut cursor = indptr[..active_tids.len()].to_vec();

    for doc_id in 0..n_blobs {
        let ids_b = doc_ids_blobs[doc_id].as_ref();
        let vals_b = doc_vals_blobs[doc_id].as_ref();
        let pairs = ids_b.len().min(vals_b.len()) / 4;
        let (id_chunks, _) = ids_b[..pairs * 4].as_chunks::<4>();
        let (val_chunks, _) = vals_b[..pairs * 4].as_chunks::<4>();
        for (id_chunk, val_chunk) in id_chunks.iter().zip(val_chunks.iter()) {
            let tid = u32::from_le_bytes(*id_chunk) as usize;
            if tid < n_vocab {
                let slot = tid_to_slot[tid] as usize;
                if slot < cursor.len() {
                    let pos = cursor[slot] as usize;
                    if pos < total_nnz {
                        flat_docs[pos] = doc_id as u32;
                        flat_packed[pos] = u32::from_le_bytes(*val_chunk);
                        cursor[slot] += 1;
                    }
                }
            }
        }
    }

    let n_docs_f = n_docs as f64;
    let avg0 = (doc_dls.iter().map(|d| d.0 as f64).sum::<f64>() / n_docs_f).max(1.0);
    let avg1 = (doc_dls.iter().map(|d| d.1 as f64).sum::<f64>() / n_docs_f).max(1.0);
    let avg2 = (doc_dls.iter().map(|d| d.2 as f64).sum::<f64>() / n_docs_f).max(1.0);
    let avg3 = (doc_dls.iter().map(|d| d.3 as f64).sum::<f64>() / n_docs_f).max(1.0);

    let (w0, w1, w2, w3) = field_weights;
    let om_b = 1.0 - b;
    let om_b_body = 1.0 - b_body;

    let nw0: Vec<f64> = doc_dls
        .iter()
        .map(|d| w0 / (om_b + b * (d.0 as f64 / avg0)))
        .collect();
    let nw1: Vec<f64> = doc_dls
        .iter()
        .map(|d| w1 / (om_b + b * (d.1 as f64 / avg1)))
        .collect();
    let nw2: Vec<f64> = doc_dls
        .iter()
        .map(|d| w2 / (om_b + b * (d.2 as f64 / avg2)))
        .collect();
    let nw3: Vec<f64> = doc_dls
        .iter()
        .map(|d| w3 / (om_b_body + b_body * (d.3 as f64 / avg3)))
        .collect();

    Bm25fCsrResult {
        active_tids,
        indptr_bytes: u32_slice_to_le_bytes(&indptr),
        flat_docs_bytes: u32_slice_to_le_bytes(&flat_docs),
        flat_packed_bytes: u32_slice_to_le_bytes(&flat_packed),
        nw0,
        nw1,
        nw2,
        nw3,
    }
}

struct QueuedWikiMd {
    path: PathBuf,
    top_domain: String,
    domain_slug: String,
    wiki_subfolder: String,
    override_parent_rel: Option<String>,
}

struct WikiWalkCtx<'a> {
    vault_stripped: &'a Path,
    vault_canon: &'a Path,
    raw_dir: PathBuf,
    llm_wiki_name: String,
    raw_name: String,
    session_name: String,
    agent_logs_name: String,
    maint_name: String,
    top_domain_names: HashSet<&'a str>,
    skip_set: HashSet<&'a str>,
    raw_skip_set: HashSet<&'a str>,
    folders_order: Vec<String>,
    folders_map: HashMap<String, WikiFolderRecord>,
    queued_md: Vec<QueuedWikiMd>,
}

fn read_dir_partitioned(dp: &Path) -> Option<(Vec<String>, Vec<String>)> {
    let entries = fs::read_dir(dp).ok()?;
    let mut dirnames: Vec<String> = Vec::new();
    let mut filenames: Vec<String> = Vec::new();
    for entry in entries.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        let is_dir = match entry.file_type() {
            Ok(ft) if ft.is_dir() => true,
            Ok(ft) if ft.is_symlink() => entry.path().is_dir(),
            _ => false,
        };
        if is_dir {
            dirnames.push(name);
        } else {
            filenames.push(name);
        }
    }
    Some((dirnames, filenames))
}

fn read_folder_note_id(fn_path: &Path) -> String {
    if !fn_path.is_file() {
        return String::new();
    }
    let Some(head) = read_text_prefix_chars(fn_path, 2000) else {
        return String::new();
    };
    FID_RE
        .captures(&head)
        .and_then(|c| c.get(1))
        .map(|m| m.as_str().trim().to_string())
        .unwrap_or_default()
}

fn walk_wiki_phase_a(
    ctx: &mut WikiWalkCtx<'_>,
    dp: &Path,
    top_folder: &str,
    slug: &str,
    wiki_sf: &str,
) {
    let Some((raw_dirs, filenames)) = read_dir_partitioned(dp) else {
        return;
    };

    let dp_posix = normalize_slash(&dp.to_string_lossy());
    let ends_940 = dp_posix.ends_with(ctx.llm_wiki_name.as_str());
    let ends_941 = dp_posix.ends_with(ctx.raw_name.as_str());

    let mut dirnames: Vec<String> = raw_dirs
        .into_iter()
        .filter(|d| {
            !ctx.skip_set.contains(d.as_str())
                && !d.starts_with('.')
                && !(ends_940 && (d == &ctx.session_name || d == &ctx.agent_logs_name))
                && !(ends_941 && ctx.top_domain_names.contains(d.as_str()))
        })
        .collect();
    dirnames.sort();

    let rel_dir = rel_posix_with_fallback(ctx.vault_stripped, ctx.vault_canon, dp);
    if !rel_dir.split('/').any(|part| ctx.skip_set.contains(part)) {
        let mut md_names: Vec<String> = filenames
            .iter()
            .filter(|f| {
                f.ends_with(".md")
                    && !(f.starts_with(",.map.") && f.ends_with(".md"))
                    && !is_bad_test_fixture(&format!("{rel_dir}/{f}"), f)
            })
            .cloned()
            .collect();
        md_names.sort();

        let mut other_names: Vec<String> = filenames
            .iter()
            .filter(|f| {
                !f.ends_with(".md")
                    && f.as_str() != "desktop.ini"
                    && f.as_str() != ".gitkeep"
                    && !(f.starts_with(",.base.") && f.ends_with(".base"))
            })
            .cloned()
            .collect();
        other_names.sort();

        let dp_name = dp
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();
        let fn_path = dp.join(format!("{dp_name}.md"));
        let has_folder_note = fn_path.is_file();
        let fn_rel = if has_folder_note {
            format!("{rel_dir}/{dp_name}.md")
        } else {
            String::new()
        };
        let fn_id = if has_folder_note {
            read_folder_note_id(&fn_path)
        } else {
            String::new()
        };

        let mut max_mtime: f64 = 0.0;
        for fn_name in &filenames {
            if let Ok(meta) = fs::metadata(dp.join(fn_name)) {
                let mt = meta_mtime_secs(&meta);
                if mt > max_mtime {
                    max_mtime = mt;
                }
            }
        }

        let mut other_files_meta: Vec<(String, String, u64)> =
            Vec::with_capacity(other_names.len().min(400));
        for ofn in other_names.iter().take(400) {
            let sz_bytes = fs::metadata(dp.join(ofn)).map(|m| m.len()).unwrap_or(0);
            let (_, suf) = py_path_stem_suffix(ofn);
            let ext_s = if suf.is_empty() {
                "-".to_string()
            } else {
                suf.to_lowercase()
            };
            other_files_meta.push((ofn.clone(), ext_s, sz_bytes));
        }

        let md_count = md_names.len();
        let other_count = other_names.len();
        let record = WikiFolderRecord {
            rel_dir: rel_dir.clone(),
            name: dp_name,
            depth: rel_dir.split('/').count(),
            top_domain: top_folder.to_string(),
            domain_slug: slug.to_string(),
            wiki_subfolder: wiki_sf.to_string(),
            folder_note_rel: fn_rel,
            folder_note_id: fn_id,
            has_folder_note,
            md_count,
            other_count,
            direct_other_count: other_count,
            other_files_meta,
            other_sample: other_names.iter().take(8).cloned().collect(),
            total_files: md_count + other_count,
            max_mtime_secs: max_mtime,
        };
        if !ctx.folders_map.contains_key(&rel_dir) {
            ctx.folders_order.push(rel_dir.clone());
        }
        ctx.folders_map.insert(rel_dir, record);

        for fn_name in md_names {
            let fp = dp.join(&fn_name);
            if !fp.is_file() {
                continue;
            }
            ctx.queued_md.push(QueuedWikiMd {
                path: fp,
                top_domain: top_folder.to_string(),
                domain_slug: slug.to_string(),
                wiki_subfolder: wiki_sf.to_string(),
                override_parent_rel: None,
            });
        }
    }

    for sub in dirnames {
        walk_wiki_phase_a(ctx, &dp.join(sub), top_folder, slug, wiki_sf);
    }
}

fn walk_wiki_phase_b(
    ctx: &mut WikiWalkCtx<'_>,
    rdp: &Path,
    top_folder: &str,
    slug: &str,
    wiki_sf: &str,
) {
    let Some((raw_dirs, r_files)) = read_dir_partitioned(rdp) else {
        return;
    };

    let mut r_dirs: Vec<String> = raw_dirs
        .into_iter()
        .filter(|d| {
            !ctx.skip_set.contains(d.as_str())
                && !ctx.raw_skip_set.contains(d.as_str())
                && !d.starts_with('.')
        })
        .collect();
    r_dirs.sort();

    let logical_rel_dir = rel_posix_from(&ctx.raw_dir, rdp).unwrap_or_default();
    let skip_logical = logical_rel_dir.is_empty()
        || logical_rel_dir
            .split('/')
            .any(|part| ctx.skip_set.contains(part) || ctx.raw_skip_set.contains(part));

    if !skip_logical {
        let mut r_md_names: Vec<String> = r_files
            .iter()
            .filter(|f| {
                f.ends_with(".md") && !is_bad_test_fixture(&format!("{logical_rel_dir}/{f}"), f)
            })
            .cloned()
            .collect();
        r_md_names.sort();

        let mut r_other_names: Vec<String> = r_files
            .iter()
            .filter(|f| {
                !f.ends_with(".md") && f.as_str() != "desktop.ini" && f.as_str() != ".gitkeep"
            })
            .cloned()
            .collect();
        r_other_names.sort();

        let mut allow_merge = ctx.folders_map.contains_key(&logical_rel_dir);
        if !allow_merge {
            let orig_dp = ctx.vault_stripped.join(&logical_rel_dir);
            if orig_dp.is_dir() {
                let rdp_name = rdp
                    .file_name()
                    .map(|n| n.to_string_lossy().into_owned())
                    .unwrap_or_default();
                let fn_p = orig_dp.join(format!("{rdp_name}.md"));
                let has_fn = fn_p.is_file();
                let rec = WikiFolderRecord {
                    rel_dir: logical_rel_dir.clone(),
                    name: rdp_name.clone(),
                    depth: logical_rel_dir.split('/').count(),
                    top_domain: top_folder.to_string(),
                    domain_slug: slug.to_string(),
                    wiki_subfolder: wiki_sf.to_string(),
                    folder_note_rel: if has_fn {
                        format!("{logical_rel_dir}/{rdp_name}.md")
                    } else {
                        String::new()
                    },
                    folder_note_id: String::new(),
                    has_folder_note: has_fn,
                    md_count: 0,
                    other_count: 0,
                    direct_other_count: 0,
                    other_files_meta: Vec::new(),
                    other_sample: Vec::new(),
                    total_files: 0,
                    max_mtime_secs: 0.0,
                };
                ctx.folders_order.push(logical_rel_dir.clone());
                ctx.folders_map.insert(logical_rel_dir.clone(), rec);
                allow_merge = true;
            }
        }

        if allow_merge {
            if let Some(f_entry) = ctx.folders_map.get_mut(&logical_rel_dir) {
                f_entry.md_count += r_md_names.len();
                f_entry.other_count += r_other_names.len();
                f_entry.direct_other_count += r_other_names.len();
                f_entry.total_files = f_entry.md_count + f_entry.other_count;

                for rofn in r_other_names.iter().take(200) {
                    let sz_bytes = fs::metadata(rdp.join(rofn)).map(|m| m.len()).unwrap_or(0);
                    let (_, suf) = py_path_stem_suffix(rofn);
                    let ext_s = if suf.is_empty() {
                        "-".to_string()
                    } else {
                        suf.to_lowercase()
                    };
                    f_entry
                        .other_files_meta
                        .push((rofn.clone(), ext_s, sz_bytes));
                }
                if f_entry.other_sample.is_empty() && !r_other_names.is_empty() {
                    f_entry.other_sample = r_other_names.iter().take(8).cloned().collect();
                }

                for rfn in &r_md_names {
                    let rfp = rdp.join(rfn);
                    if !rfp.is_file() {
                        continue;
                    }
                    if let Ok(meta) = fs::metadata(&rfp) {
                        let rmt = meta_mtime_secs(&meta);
                        if rmt > f_entry.max_mtime_secs {
                            f_entry.max_mtime_secs = rmt;
                        }
                    }
                    ctx.queued_md.push(QueuedWikiMd {
                        path: rfp,
                        top_domain: top_folder.to_string(),
                        domain_slug: slug.to_string(),
                        wiki_subfolder: wiki_sf.to_string(),
                        override_parent_rel: Some(logical_rel_dir.clone()),
                    });
                }
            }
        }
    }

    for sub in r_dirs {
        walk_wiki_phase_b(ctx, &rdp.join(sub), top_folder, slug, wiki_sf);
    }
}

fn walk_wiki_phase_d(ctx: &mut WikiWalkCtx<'_>, dp: &Path) {
    let Some((raw_dirs, filenames)) = read_dir_partitioned(dp) else {
        return;
    };

    let mut dirnames: Vec<String> = raw_dirs
        .into_iter()
        .filter(|d| !ctx.skip_set.contains(d.as_str()) && !d.starts_with(".git"))
        .collect();
    dirnames.sort();

    let mut md_names: Vec<String> = filenames
        .iter()
        .filter(|f| f.ends_with(".md"))
        .cloned()
        .collect();
    md_names.sort();

    let mut other_names: Vec<String> = filenames
        .iter()
        .filter(|f| !f.ends_with(".md") && f.as_str() != "desktop.ini" && f.as_str() != ".gitkeep")
        .cloned()
        .collect();
    other_names.sort();

    if !md_names.is_empty() || !other_names.is_empty() {
        let rel_dir = rel_posix_with_fallback(ctx.vault_stripped, ctx.vault_canon, dp);
        let dp_name = dp
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();
        let mut fn_cand = dp.join(format!("{dp_name}.md"));
        if !fn_cand.is_file() {
            for alt in ["AGENTS.md", "SKILL.md", "README.md"] {
                let alt_p = dp.join(alt);
                if alt_p.is_file() {
                    fn_cand = alt_p;
                    break;
                }
            }
        }
        let has_fn = fn_cand.is_file();
        let fn_rel = if has_fn {
            rel_posix_with_fallback(ctx.vault_stripped, ctx.vault_canon, &fn_cand)
        } else {
            String::new()
        };
        let fn_id = if has_fn {
            read_folder_note_id(&fn_cand)
        } else {
            String::new()
        };
        let max_mtime_secs = fs::metadata(dp).map(|m| meta_mtime_secs(&m)).unwrap_or(0.0);

        let md_count = md_names.len();
        let other_count = other_names.len();
        let record = WikiFolderRecord {
            rel_dir: rel_dir.clone(),
            name: dp_name,
            depth: rel_dir.split('/').count(),
            top_domain: ctx.maint_name.clone(),
            domain_slug: "900-maintenance".to_string(),
            wiki_subfolder: "942-900.maintenance".to_string(),
            folder_note_rel: fn_rel,
            folder_note_id: fn_id,
            has_folder_note: has_fn,
            md_count,
            other_count,
            direct_other_count: 0,
            other_files_meta: Vec::new(),
            other_sample: other_names.iter().take(8).cloned().collect(),
            total_files: md_count + other_count,
            max_mtime_secs,
        };
        if !ctx.folders_map.contains_key(&rel_dir) {
            ctx.folders_order.push(rel_dir.clone());
        }
        ctx.folders_map.insert(rel_dir, record);

        for fn_name in md_names {
            let fp = dp.join(&fn_name);
            if !fp.is_file() {
                continue;
            }
            ctx.queued_md.push(QueuedWikiMd {
                path: fp,
                top_domain: ctx.maint_name.clone(),
                domain_slug: "900-maintenance".to_string(),
                wiki_subfolder: "942-900.maintenance".to_string(),
                override_parent_rel: None,
            });
        }
    }

    for sub in dirnames {
        walk_wiki_phase_d(ctx, &dp.join(sub));
    }
}

fn parse_single_wiki_md(
    item: &QueuedWikiMd,
    vault_stripped: &Path,
    vault_canon: &Path,
    raw_prefix: &str,
) -> WikiMdRecord {
    let path = &item.path;
    let rel_path = rel_posix_with_fallback(vault_stripped, vault_canon, path);
    let name = path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let stem = py_path_stem_suffix(&name).0.to_string();

    let logical_rel_path = if rel_path.starts_with(raw_prefix) && !name.starts_with(",.raw.") {
        rel_path[raw_prefix.len()..].to_string()
    } else {
        rel_path.clone()
    };

    let logical_parent = match logical_rel_path.rsplit_once('/') {
        Some((p, _)) => p.to_string(),
        None => String::new(),
    };

    let parent_rel = if let Some(ref ov) = item.override_parent_rel {
        ov.clone()
    } else if !logical_parent.is_empty() {
        logical_parent
    } else {
        match path.parent() {
            Some(p) => {
                let pr = rel_posix_with_fallback(vault_stripped, vault_canon, p);
                if pr.is_empty() {
                    ".".to_string()
                } else {
                    pr
                }
            }
            None => ".".to_string(),
        }
    };

    let (size, mtime_secs) = match fs::metadata(path) {
        Ok(m) => (m.len(), meta_mtime_secs(&m)),
        Err(_) => (0, 0.0),
    };

    let text = read_text_utf8_ignore_lf(path).unwrap_or_default();
    let head = take_chars_slice(&text, 8000);
    let (fm_text, body_text) = if let Some(caps) = FM_RE.captures(head) {
        let full_m = caps.get(0).map(|m| m.end()).unwrap_or(0);
        let fm = caps.get(1).map(|m| m.as_str()).unwrap_or("");
        (fm, &text[full_m..])
    } else {
        ("", text.as_str())
    };

    let mut file_id = FID_RE
        .captures(fm_text)
        .and_then(|c| c.get(1))
        .map(|m| m.as_str().trim().to_string())
        .unwrap_or_default();
    if file_id.is_empty() && fm_text.contains("raw_source_id:") {
        if let Some(rs_m) = RAW_SOURCE_ID_RE.captures(fm_text).and_then(|c| c.get(1)) {
            file_id = rs_m.as_str().trim().to_string();
        }
    }

    let title = TITLE_RE
        .captures(fm_text)
        .and_then(|c| c.get(1))
        .map(|m| m.as_str().trim().trim_matches(&['"', '\''][..]).to_string())
        .unwrap_or_else(|| stem.clone());

    let raw_type = extract_yaml_values(fm_text, "type");
    let raw_category = extract_yaml_values(fm_text, "category");
    let raw_tags = extract_yaml_values(fm_text, "tags");
    let raw_target = extract_yaml_values(fm_text, "target");
    let raw_space = extract_yaml_values(fm_text, "space");
    let raw_personality = extract_yaml_values(fm_text, "personality");
    let raw_matter = extract_yaml_values(fm_text, "matter");
    let raw_energy = extract_yaml_values(fm_text, "energy");
    let raw_method = extract_yaml_values(fm_text, "method");
    let raw_form = extract_yaml_values(fm_text, "form");
    let raw_info = extract_yaml_values(fm_text, "info");

    let mut source_heading = String::new();
    let mut source_bullets: Vec<String> = Vec::new();
    if let Some(src_m) = SOURCE_RE.captures(body_text) {
        if let Some(h) = src_m.get(1) {
            source_heading = h.as_str().trim().to_string();
        }
        if let Some(blk) = src_m.get(2) {
            for sln in blk.as_str().lines() {
                let s_clean = sln.trim();
                if !s_clean.is_empty() && source_bullets.len() < 25 {
                    source_bullets.push(take_chars_slice(s_clean, 240).to_string());
                }
            }
        }
    }

    let mut ids_outlink: Vec<(String, String)> = Vec::new();
    if let Some(out_idx) = fm_text.find("ids_outlink:") {
        let tail = &fm_text[out_idx + "ids_outlink:".len()..];
        for line in tail.lines().skip(1) {
            if !line.trim().is_empty()
                && !line.starts_with(' ')
                && !line.starts_with('\t')
                && !line.starts_with('-')
            {
                break;
            }
            if let Some(om) = OUTLINK_ID_RE.captures(line) {
                let id = om
                    .get(1)
                    .map(|m| m.as_str().trim().to_string())
                    .unwrap_or_default();
                let comment = om
                    .get(2)
                    .map(|m| m.as_str().trim().to_string())
                    .unwrap_or_default();
                ids_outlink.push((id, comment));
            }
        }
    }

    let mut wikilinks: Vec<String> = Vec::new();
    let mut seen_wl: HashSet<String> = HashSet::new();
    let body_wl_slice = take_chars_slice(body_text, 15_000);
    for wm in WIKILINK_RE.captures_iter(body_wl_slice) {
        if let Some(t) = wm.get(1) {
            let target = t.as_str().trim();
            if !target.is_empty() && seen_wl.insert(target.to_string()) {
                wikilinks.push(target.to_string());
                if wikilinks.len() >= 30 {
                    break;
                }
            }
        }
    }

    let text_py_slice = take_chars_slice(&text, 20_000);
    let py_refs_set: BTreeSet<String> = PY_REF_RE
        .find_iter(text_py_slice)
        .map(|m| m.as_str().to_string())
        .collect();
    let py_refs: Vec<String> = py_refs_set.into_iter().take(20).collect();

    let mut headings: Vec<String> = Vec::new();
    let body_hd_slice = take_chars_slice(body_text, 12_000);
    for hm in HEADING_RE.captures_iter(body_hd_slice) {
        let hashes = hm.get(1).map(|m| m.as_str()).unwrap_or("");
        let h_txt = hm.get(2).map(|m| m.as_str().trim()).unwrap_or("");
        if !h_txt.is_empty() && headings.len() < 6 {
            headings.push(format!("{hashes} {h_txt}"));
        }
    }

    WikiMdRecord {
        rel_path,
        logical_rel_path,
        name,
        stem,
        parent_rel,
        top_domain: item.top_domain.clone(),
        domain_slug: item.domain_slug.clone(),
        wiki_subfolder: item.wiki_subfolder.clone(),
        file_id,
        title,
        raw_type,
        raw_category,
        raw_tags,
        raw_target,
        raw_space,
        raw_personality,
        raw_matter,
        raw_energy,
        raw_method,
        raw_form,
        raw_info,
        source_heading,
        source_bullets,
        ids_outlink,
        wikilinks,
        py_refs,
        headings,
        size,
        mtime_secs,
    }
}

/// 3. Parallel vault folder + markdown metadata batch scanner for `llm-wiki.engine.py`.
pub fn scan_llm_wiki_vault_batch(
    vault_root: &Path,
    top_domains: &[(String, String, String)],
    raw_domains: &[String],
    skip_dirs: &[String],
    raw_skip_subdirs: &[String],
) -> LlmWikiVaultScanBatch {
    let vault_stripped = strip_win_verbatim(vault_root);
    let vault_canon = strip_win_verbatim(
        &fs::canonicalize(&vault_stripped).unwrap_or_else(|_| vault_stripped.clone()),
    );
    if !vault_stripped.is_dir() {
        return LlmWikiVaultScanBatch::default();
    }

    let raw_rel = resolved_raw_rel(&vault_stripped);
    let raw_prefix = format!("{raw_rel}/");
    let maint_name = name_by_id(&vault_stripped, "q0xak1fez2", "900.maintenance");
    let raw_domain_set: HashSet<&str> = raw_domains.iter().map(String::as_str).collect();
    let mut ctx = WikiWalkCtx {
        vault_stripped: &vault_stripped,
        vault_canon: &vault_canon,
        raw_dir: vault_stripped.join(&raw_rel),
        llm_wiki_name: name_by_id(&vault_stripped, "sg9mc0ekak", "940.llm-wiki"),
        raw_name: name_by_id(&vault_stripped, "llmwikiraw", "941.raw"),
        session_name: name_by_id(&vault_stripped, "s7m8k2px4e", "931.session"),
        agent_logs_name: name_by_id(&vault_stripped, "5tewnjdbnu", "939.logs"),
        maint_name: maint_name.clone(),
        top_domain_names: top_domains.iter().map(|t| t.0.as_str()).collect(),
        skip_set: skip_dirs.iter().map(String::as_str).collect(),
        raw_skip_set: raw_skip_subdirs.iter().map(String::as_str).collect(),
        folders_order: Vec::new(),
        folders_map: HashMap::new(),
        queued_md: Vec::new(),
    };

    // Phases A & B per top domain (exact match to Python loop order)
    for (top_folder, slug, wiki_sf) in top_domains {
        let top_path = vault_stripped.join(top_folder);
        if !top_path.exists() {
            continue;
        }
        walk_wiki_phase_a(&mut ctx, &top_path, top_folder, slug, wiki_sf);

        if raw_domain_set.contains(top_folder.as_str()) {
            let raw_top = ctx.raw_dir.join(top_folder);
            if raw_top.exists() {
                walk_wiki_phase_b(&mut ctx, &raw_top, top_folder, slug, wiki_sf);
            }
        }
    }

    // Phase C: Vault root `.md` files
    if let Ok(entries) = fs::read_dir(&vault_stripped) {
        let mut root_md_names: Vec<String> = entries
            .flatten()
            .filter_map(|e| {
                let p = e.path();
                if p.is_file() {
                    let name = e.file_name().to_string_lossy().into_owned();
                    if name.ends_with(".md") {
                        return Some(name);
                    }
                }
                None
            })
            .collect();
        root_md_names.sort();
        for fn_name in root_md_names {
            ctx.queued_md.push(QueuedWikiMd {
                path: vault_stripped.join(fn_name),
                top_domain: maint_name.clone(),
                domain_slug: "900-maintenance".to_string(),
                wiki_subfolder: "942-900.maintenance".to_string(),
                override_parent_rel: None,
            });
        }
    }

    // Phase D: Legacy/retired extra roots (`-ㅤㅤ` and `.agents`; retired/excluded as active skill root per VAULT-SKILL-921-ONLY-01)
    for extra_root in ["-ㅤㅤ", ".agents"] {
        let ep = vault_stripped.join(extra_root);
        if ep.exists() {
            walk_wiki_phase_d(&mut ctx, &ep);
        }
    }

    let md_files: Vec<WikiMdRecord> = ctx
        .queued_md
        .par_iter()
        .map(|item| parse_single_wiki_md(item, &vault_stripped, &vault_canon, &raw_prefix))
        .collect();

    let mut folders: Vec<WikiFolderRecord> = Vec::with_capacity(ctx.folders_order.len());
    for key in ctx.folders_order {
        if let Some(rec) = ctx.folders_map.remove(&key) {
            folders.push(rec);
        }
    }

    LlmWikiVaultScanBatch { folders, md_files }
}

/// 4. Parallel wiki + raw-manifest + raw-conflict scanner for `llm-wiki.engine.py::audit_wiki_rules()`.
pub fn scan_wiki_audit_files(vault_root: &Path) -> WikiAuditFilesBatch {
    let vault_stripped = strip_win_verbatim(vault_root);
    let vault_canon = strip_win_verbatim(
        &fs::canonicalize(&vault_stripped).unwrap_or_else(|_| vault_stripped.clone()),
    );
    let compiled_wiki_rel = resolved_compiled_wiki_rel(&vault_stripped);
    let entities_wiki_rel = format!("{compiled_wiki_rel}/942-200.entities");
    let compiled_wiki_dir = vault_stripped.join(&compiled_wiki_rel);
    let raw_dir = dir_by_id(&vault_stripped, "llmwikiraw", "");

    let mut check_files: Vec<(PathBuf, bool)> = Vec::new();

    if compiled_wiki_dir.is_dir() {
        let mut wiki_paths: Vec<PathBuf> = WalkDir::new(&compiled_wiki_dir)
            .into_iter()
            .flatten()
            .filter(|e| e.file_type().is_file() && e.file_name().to_string_lossy().ends_with(".md"))
            .map(|e| e.into_path())
            .collect();
        wiki_paths.sort();
        for p in wiki_paths {
            check_files.push((p, false));
        }
    }

    if raw_dir.is_dir() {
        let mut manifest_paths: Vec<PathBuf> = fs::read_dir(&raw_dir)
            .ok()
            .into_iter()
            .flatten()
            .flatten()
            .filter_map(|e| {
                let p = e.path();
                if p.is_file() {
                    let fname = e.file_name();
                    let name = fname.to_string_lossy();
                    if name.starts_with(",.raw.") && name.ends_with(".md") {
                        return Some(p);
                    }
                }
                None
            })
            .collect();
        manifest_paths.sort();
        for p in manifest_paths {
            check_files.push((p, true));
        }
    }

    type RawManifestSummary = (String, usize, bool);
    let parsed: Vec<(WikiAuditFileEntry, Option<RawManifestSummary>)> = check_files
        .par_iter()
        .map(|(wp, is_raw_manifest)| {
            let rel_path = rel_posix_with_fallback(&vault_stripped, &vault_canon, wp);
            let name = wp
                .file_name()
                .map(|n| n.to_string_lossy().into_owned())
                .unwrap_or_default();
            let parent_rel = wp
                .parent()
                .map(|p| rel_posix_with_fallback(&vault_stripped, &vault_canon, p))
                .unwrap_or_default();
            let is_in_entities_root = parent_rel == entities_wiki_rel;

            let text = read_text_utf8_ignore_lf(wp).unwrap_or_default();
            let head = take_chars_slice(&text, 8000);
            let fm = FM_RE
                .captures(head)
                .and_then(|c| c.get(1))
                .map(|m| m.as_str())
                .unwrap_or("");

            let file_id = FID_RE
                .captures(fm)
                .and_then(|c| c.get(1))
                .map(|m| m.as_str().trim().to_string())
                .unwrap_or_default();
            let categories = extract_yaml_values(fm, "category");
            let types = extract_yaml_values(fm, "type");
            let ontology_axis = extract_yaml_values(fm, "ontology_axis");
            let ontology_value = ONTOLOGY_VALUE_RE
                .captures(fm)
                .and_then(|c| c.get(1))
                .map(|m| m.as_str().replace("\\\"", "\"").replace("\\\\", "\\"));
            let ids_outlink = extract_yaml_values(fm, "ids_outlink");

            let raw_manifest_info = if *is_raw_manifest {
                let wl_count = RAW_MANIFEST_WL_RE.find_iter(&text).count();
                let has_empty = text.contains("\nids_outlink: []\n");
                Some((name.clone(), wl_count, has_empty))
            } else {
                None
            };

            let entry = WikiAuditFileEntry {
                rel_path,
                name,
                is_in_entities_root,
                file_id,
                categories,
                types,
                ontology_axis,
                ontology_value,
                ids_outlink,
            };
            (entry, raw_manifest_info)
        })
        .collect();

    let mut files = Vec::with_capacity(parsed.len());
    let mut raw_manifests = Vec::new();
    for (entry, manifest_opt) in parsed {
        files.push(entry);
        if let Some(m) = manifest_opt {
            raw_manifests.push(m);
        }
    }

    let mut raw_conflicts: Vec<String> = Vec::new();
    if raw_dir.is_dir() {
        for entry in WalkDir::new(&raw_dir).into_iter().flatten() {
            if !entry.file_type().is_file() {
                continue;
            }
            let low_name = entry.file_name().to_string_lossy().to_lowercase();
            if low_name.contains("(conflict ") || low_name.contains(".sync-conflict-") {
                raw_conflicts.push(rel_posix_with_fallback(
                    &vault_stripped,
                    &vault_canon,
                    entry.path(),
                ));
            }
        }
        raw_conflicts.sort();
    }

    WikiAuditFilesBatch {
        files,
        raw_manifests,
        raw_conflicts,
    }
}

/// 5. Parallel code & skill slice scanner for `llm-wiki.engine.py::_scan_code_and_skill_slices()`.
pub fn scan_code_and_skill_slices(
    vault_root: &Path,
    search_dirs: &[String],
    raw_tokens: &[String],
    q_lower: &str,
    max_candidates: usize,
) -> CodeSkillSlicesResult {
    let vault_stripped = strip_win_verbatim(vault_root);
    let vault_canon = strip_win_verbatim(
        &fs::canonicalize(&vault_stripped).unwrap_or_else(|_| vault_stripped.clone()),
    );

    let mut file_tasks: Vec<(PathBuf, bool)> = Vec::new();
    for sdir in search_dirs {
        let sp = Path::new(sdir);
        let dir_path = if sp.is_absolute() {
            strip_win_verbatim(sp)
        } else {
            vault_stripped.join(sp)
        };
        if !dir_path.is_dir() {
            continue;
        }
        for entry in WalkDir::new(&dir_path).into_iter().flatten() {
            if !entry.file_type().is_file() {
                continue;
            }
            let name = entry.file_name().to_string_lossy();
            let (_, suf) = py_path_stem_suffix(&name);
            let is_py = suf.eq_ignore_ascii_case(".py");
            let is_md = suf.eq_ignore_ascii_case(".md");
            if !is_py && !is_md {
                continue;
            }
            let Ok(meta) = entry.metadata() else {
                continue;
            };
            if meta.len() > CODE_SKILL_MAX_BYTES {
                continue;
            }
            file_tasks.push((entry.into_path(), is_py));
        }
    }

    let q_has_blunder = q_lower.contains("blunder") || q_lower.contains("실수");

    let results: Vec<(usize, Option<CodeSkillSliceCandidate>)> = file_tasks
        .par_iter()
        .map(|(fpath, is_py)| {
            let Some(content) = read_text_utf8_ignore_lf(fpath) else {
                return (0usize, None);
            };
            let lines: Vec<&str> = content.lines().collect();
            let file_lines = lines.len();
            let c_low = content.to_lowercase();
            let name = fpath
                .file_name()
                .map(|n| n.to_string_lossy().into_owned())
                .unwrap_or_default();
            let fname_low = name.to_lowercase();

            let matched_toks: Vec<String> = raw_tokens
                .iter()
                .filter(|tok| c_low.contains(tok.as_str()) || fname_low.contains(tok.as_str()))
                .cloned()
                .collect();

            let q_in_content = c_low.contains(q_lower);
            if matched_toks.is_empty() && !q_in_content {
                return (file_lines, None);
            }

            let mut score = matched_toks.len() as f64 * 2.0 + if q_in_content { 4.0 } else { 0.0 };
            score += raw_tokens
                .iter()
                .filter(|tok| fname_low.contains(tok.as_str()))
                .count() as f64
                * 6.5;
            if *is_py || fname_low.contains("ruskill") || fname_low.contains("wfskill") {
                score += 4.5;
            }
            if fname_low.contains("blunders") && !q_has_blunder {
                score -= 12.0;
            }

            let mut best_line: usize = 1;
            let mut best_end: usize = file_lines.min(35);
            for (i, ln) in lines.iter().enumerate() {
                let ln_low = ln.to_lowercase();
                if ln_low.contains(q_lower)
                    || matched_toks.iter().any(|tok| ln_low.contains(tok.as_str()))
                {
                    let idx = i + 1;
                    best_line = idx.saturating_sub(2).max(1);
                    best_end = file_lines.min(idx + 18);
                    break;
                }
            }

            let snippet_end = (best_end + 1).min(best_line + 5).min(file_lines + 1);
            let mut snippet_lines: Vec<String> = Vec::with_capacity(5);
            for lno in best_line..snippet_end {
                let trunc = take_chars_slice(lines[lno - 1], 110);
                snippet_lines.push(format!("L{lno:04}: {trunc}"));
            }
            let snippet = snippet_lines.join("\n");
            let rel_path = rel_posix_with_fallback(&vault_stripped, &vault_canon, fpath);
            let stem = py_path_stem_suffix(&name).0.to_string();

            let attached_content = if *is_py { content } else { String::new() };
            (
                file_lines,
                Some(CodeSkillSliceCandidate {
                    rel_path,
                    stem,
                    is_py: *is_py,
                    score,
                    best_line,
                    best_end,
                    file_lines,
                    snippet,
                    matched_toks,
                    content: attached_content,
                }),
            )
        })
        .collect();

    let mut total_lines_scanned: usize = 0;
    let mut candidates: Vec<CodeSkillSliceCandidate> = Vec::new();
    for (line_cnt, cand_opt) in results {
        total_lines_scanned += line_cnt;
        if let Some(cand) = cand_opt {
            candidates.push(cand);
        }
    }

    candidates.sort_by(|a, b| {
        b.score
            .total_cmp(&a.score)
            .then_with(|| a.rel_path.cmp(&b.rel_path))
    });
    candidates.truncate(max_candidates.max(1));

    CodeSkillSlicesResult {
        total_lines_scanned,
        candidates,
    }
}

/// 6. Parallel raw-vault note scanner for `rsi-engine.py::_scan_raw_vault_notes()`.
pub fn scan_rsi_raw_notes(
    raw_dir: &Path,
    excluded_dirs: &[String],
    need_full_body: bool,
) -> Vec<RsiRawNoteRecord> {
    let raw_stripped = strip_win_verbatim(raw_dir);
    if !raw_stripped.is_dir() {
        return Vec::new();
    }
    let raw_canon = strip_win_verbatim(
        &fs::canonicalize(&raw_stripped).unwrap_or_else(|_| raw_stripped.clone()),
    );
    let excl_set: HashSet<&str> = excluded_dirs.iter().map(String::as_str).collect();

    let raw_leaf = raw_stripped
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let raw_folder_note = format!(
        "{}.md",
        name_by_id(&find_vault_root(), "llmwikiraw", "941.raw")
    );
    let raw_leaf_note = format!("{raw_leaf}.md");

    let paths: Vec<PathBuf> = WalkDir::new(&raw_stripped)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                return !excl_set.contains(e.file_name().to_string_lossy().as_ref());
            }
            true
        })
        .flatten()
        .filter(|e| {
            if !e.file_type().is_file() {
                return false;
            }
            let name = e.file_name().to_string_lossy();
            name.ends_with(".md")
                && name.as_ref() != raw_folder_note.as_str()
                && name.as_ref() != raw_leaf_note.as_str()
                && !matches!(
                    name.as_ref(),
                    "VAULT.md"
                        | "space.md"
                        | "AGENTS.md"
                        | "CLAUDE.md"
                        | "GEMINI.md"
                        | "CURSOR.md"
                        | "CODEX.md"
                        | "OPENCODE.md"
                        | "GROK.md"
                )
        })
        .map(|e| e.into_path())
        .collect();

    let mut keyed_records: Vec<(String, RsiRawNoteRecord)> = paths
        .par_iter()
        .filter_map(|fpath| {
            let txt = if need_full_body {
                read_text_utf8_ignore_lf(fpath)?
            } else {
                read_text_prefix_chars(fpath, 2400)?
            };

            let fm = if let Some(after_open) = txt.strip_prefix("---\n") {
                if let Some(end_idx) = after_open.find("\n---") {
                    &after_open[..end_idx]
                } else {
                    ""
                }
            } else {
                ""
            };

            let name = fpath
                .file_name()
                .map(|n| n.to_string_lossy().into_owned())
                .unwrap_or_default();
            let stem = py_path_stem_suffix(&name).0.to_string();
            let titles = extract_yaml_list_field_rsi(fm, "title");
            let title = titles.into_iter().next().unwrap_or_else(|| stem.clone());
            let aliases = extract_yaml_list_field_rsi(fm, "aliases");
            let targets = extract_yaml_list_field_rsi(fm, "target");
            let spaces = extract_yaml_list_field_rsi(fm, "space");
            let matters = extract_yaml_list_field_rsi(fm, "matter");
            let personality = extract_yaml_list_field_rsi(fm, "personality");
            let blob = format!("{stem}\n{txt}").to_lowercase();
            let rel_path = rel_posix_with_fallback(&raw_stripped, &raw_canon, fpath);

            Some((
                rel_path,
                RsiRawNoteRecord {
                    stem,
                    title,
                    aliases,
                    targets,
                    spaces,
                    matters,
                    personality,
                    blob,
                },
            ))
        })
        .collect();

    keyed_records.sort_by(|a, b| a.0.cmp(&b.0));
    keyed_records.into_iter().map(|(_, rec)| rec).collect()
}

/// 7. Parallel Python AST/CUDA/cskill opportunity pre-scanner for `rsi-engine.py::collect_ast_opportunities()`.
pub fn scan_rsi_py_opportunities(py_dir: &Path, cskill_dir: &Path) -> RsiPyOpportunitiesScan {
    if !py_dir.is_dir() {
        return RsiPyOpportunitiesScan::default();
    }

    let mut py_files: Vec<(String, PathBuf)> = fs::read_dir(py_dir)
        .ok()
        .into_iter()
        .flatten()
        .flatten()
        .filter_map(|e| {
            let p = e.path();
            if !p.is_file() {
                return None;
            }
            let name = e.file_name().to_string_lossy().into_owned();
            if name.starts_with(",.py.")
                && name.ends_with(".py")
                && !name.to_lowercase().contains("vendor")
            {
                Some((name, p))
            } else {
                None
            }
        })
        .collect();
    py_files.sort_by(|a, b| a.0.cmp(&b.0));

    type PerFileOpp = (
        Option<String>,
        Option<CskillOpportunityIssue>,
        Option<(String, String)>,
    );

    let per_file: Vec<PerFileOpp> = py_files
        .par_iter()
        .map(|(name, path)| {
            let Some(content) = read_text_utf8_ignore_lf(path) else {
                return (None, None, None);
            };

            let cuda_hit = if content.contains("torch") && content.to_lowercase().contains("cuda") {
                let has_alloc = content.contains("PYTORCH_CUDA_ALLOC_CONF")
                    || content.contains("expandable_segments");
                let has_inf = content.contains("inference_mode") || content.contains("no_grad");
                if !(has_alloc && has_inf) {
                    Some(name.clone())
                } else {
                    None
                }
            } else {
                None
            };

            let prefix_len = ",.py.".len();
            let suffix_len = ".py".len();
            let domain_action = if name.len() >= prefix_len + suffix_len {
                &name[prefix_len..name.len() - suffix_len]
            } else {
                ""
            };
            let cskill_path = cskill_dir.join(format!(",.cskill.py.{domain_action}.md"));
            let cskill_hit = if !cskill_path.is_file() {
                Some(CskillOpportunityIssue {
                    py: name.clone(),
                    issue: "MISSING_CSKILL".to_string(),
                })
            } else if let (Ok(cm), Ok(pm)) = (fs::metadata(&cskill_path), fs::metadata(path)) {
                match (cm.modified(), pm.modified()) {
                    (Ok(ct), Ok(pt)) if ct < pt => Some(CskillOpportunityIssue {
                        py: name.clone(),
                        issue: "STALE_CSKILL_MTIME".to_string(),
                    }),
                    _ => None,
                }
            } else {
                None
            };

            let subproc_hit = if content.contains("subprocess.")
                && (content.contains(".run") || content.contains(".Popen"))
            {
                Some((name.clone(), content))
            } else {
                None
            };

            (cuda_hit, cskill_hit, subproc_hit)
        })
        .collect();

    let mut out = RsiPyOpportunitiesScan::default();
    for (cuda_hit, cskill_hit, subproc_hit) in per_file {
        if let Some(c) = cuda_hit {
            out.cuda_missing_alloc_conf.push(c);
        }
        if let Some(cs) = cskill_hit {
            out.stale_or_missing_cskills.push(cs);
        }
        if let Some(sp) = subproc_hit {
            out.subprocess_candidates.push(sp);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::thread;
    use std::time::Duration;

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_spe_chan_{tag}_{}_{}",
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

    fn write_bytes(base: &Path, rel: &str, data: &[u8]) {
        let p = base.join(rel);
        if let Some(parent) = p.parent() {
            fs::create_dir_all(parent).expect("create parent");
        }
        fs::write(p, data).expect("write file");
    }

    fn write_text(base: &Path, rel: &str, content: &str) {
        write_bytes(base, rel, content.as_bytes());
    }

    #[test]
    fn test_scandir_markdown_catalog_order_skip_and_dir_mtimes() {
        let td = TempDir::new("catalog");
        let v = td.path();

        write_text(v, "root_b/z.md", "# Z\n");
        write_text(v, "root_b/a.md", "# A\n");
        write_text(v, "root_b/sub/m.md", "# M\n");
        write_text(v, "root_b/SKIP_ME/hidden.md", "# Hidden\n");
        write_text(v, "root_b/.git/ignored.md", "# Git\n");
        write_text(v, "root_b/.github/ignored.md", "# GitHub\n");
        write_text(v, "root_b/upper.MD", "# Case sensitive skip\n");
        write_text(v, "root_a/only.md", "# Only\n");

        let res = scandir_markdown_catalog(
            v,
            &[
                "root_b".to_string(),
                "nonexistent".to_string(),
                "root_a".to_string(),
            ],
            &["SKIP_ME".to_string()],
        );

        let rels: Vec<&str> = res.files.iter().map(|f| f.rel_path.as_str()).collect();
        // Per-root sorted, concatenated in exact input roots order (root_b then root_a).
        assert_eq!(
            rels,
            vec![
                "root_b/a.md",
                "root_b/sub/m.md",
                "root_b/z.md",
                "root_a/only.md"
            ]
        );
        assert_eq!(res.files[0].stem, "a");
        assert_eq!(res.files[0].name, "a.md");
        assert_eq!(res.files[0].parent_rel, "root_b");
        assert_eq!(res.files[0].size, 4);
        assert!(res.files[0].mtime_ns > 0);
        assert_eq!(res.files[1].parent_rel, "root_b/sub");
        assert_eq!(res.dir_mtimes.len(), 3);
        assert!(res.dir_mtimes["root_b"] > 0);
        assert!(res.dir_mtimes["root_b/sub"] > 0);
        assert!(res.dir_mtimes["root_a"] > 0);
    }

    #[test]
    fn test_build_bm25f_csr_exact_math_and_empty() {
        // Empty input case
        let empty = build_bm25f_csr::<&[u8]>(&[], &[], &[], 5, (4.5, 3.8, 2.6, 1.3), 0.75, 0.5);
        assert!(empty.active_tids.is_empty());
        assert_eq!(empty.indptr_bytes, 0u32.to_le_bytes());
        assert!(empty.flat_docs_bytes.is_empty());
        assert!(empty.flat_packed_bytes.is_empty());
        assert!(empty.nw0.is_empty());

        // 2 docs, vocab size 5:
        // doc 0: tid 1 -> 0x01020304, tid 3 -> 0x00000005, plus out-of-vocab tid 99 ignored
        // doc 1: tid 3 -> 0x00010002, tid 0 -> 0x02000000
        let doc0_ids = u32_slice_to_le_bytes(&[1, 3, 99]);
        let doc0_vals = u32_slice_to_le_bytes(&[0x0102_0304, 0x0000_0005, 0xDEAD_BEEF]);
        let doc1_ids = u32_slice_to_le_bytes(&[3, 0]);
        let doc1_vals = u32_slice_to_le_bytes(&[0x0001_0002, 0x0200_0000]);

        let dls = vec![(10u32, 20u32, 30u32, 100u32), (30u32, 0u32, 10u32, 300u32)];
        let res = build_bm25f_csr(
            &[doc0_ids, doc1_ids],
            &[doc0_vals, doc1_vals],
            &dls,
            5,
            (4.5, 3.8, 2.6, 1.3),
            0.75,
            0.5,
        );

        assert_eq!(res.active_tids, vec![0, 1, 3]);
        let read_u32s = |b: &[u8]| -> Vec<u32> {
            b.as_chunks::<4>()
                .0
                .iter()
                .map(|c| u32::from_le_bytes(*c))
                .collect()
        };
        assert_eq!(read_u32s(&res.indptr_bytes), vec![0, 1, 2, 4]);
        assert_eq!(read_u32s(&res.flat_docs_bytes), vec![1, 0, 0, 1]);
        assert_eq!(
            read_u32s(&res.flat_packed_bytes),
            vec![0x0200_0000, 0x0102_0304, 0x0000_0005, 0x0001_0002]
        );

        // Exact BM25F length normalization weights:
        // avg0 = 20, avg1 = 10, avg2 = 20, avg3 = 200
        let expected_nw0_0 = 4.5 / (0.25 + 0.75 * (10.0 / 20.0));
        let expected_nw0_1 = 4.5 / (0.25 + 0.75 * (30.0 / 20.0));
        let expected_nw3_0 = 1.3 / (0.5 + 0.5 * (100.0 / 200.0));
        let expected_nw3_1 = 1.3 / (0.5 + 0.5 * (300.0 / 200.0));
        assert!((res.nw0[0] - expected_nw0_0).abs() < 1e-12);
        assert!((res.nw0[1] - expected_nw0_1).abs() < 1e-12);
        assert!((res.nw3[0] - expected_nw3_0).abs() < 1e-12);
        assert!((res.nw3[1] - expected_nw3_1).abs() < 1e-12);
    }

    #[test]
    fn test_extract_yaml_values_and_bad_test_fixture() {
        let empty_v = Path::new("");
        let r_wiki = name_by_id(empty_v, "llmwikikb1", "942.wiki");
        let r100 = rel_by_id(empty_v, "dttqnjmvhe", "100.Atlas");
        let r_test = rel_by_id(empty_v, "wgw68p7akm", "900.maintenance/910.codey/911.test");
        // Bad test fixture checks
        assert!(!is_bad_test_fixture(
            &format!("{r_wiki}/,.wiki.bad.md"),
            ",.wiki.bad.md"
        ));
        assert!(is_bad_test_fixture(
            &format!("{r100}/sample.bad.md"),
            "sample.bad.md"
        ));
        assert!(is_bad_test_fixture(
            &format!("{r100}/a.bad.note.md"),
            "a.bad.note.md"
        ));
        assert!(is_bad_test_fixture(
            &format!("{r_test}/bad_case.md"),
            "bad_case.md"
        ));
        assert!(!is_bad_test_fixture(
            &format!("{r100}/bad_case.md"),
            "bad_case.md"
        ));

        // Inline, inline list, block list, comments, null filtering, CRLF
        let fm = "tags: [\"f_sci/cs\", 'target/example_entity', null, ~, None, []]\r\n\
                  matter:\r\n\
                    - \"ai\" # inline comment\r\n\
                    - `voice`\r\n\
                    - \"ai\"\r\n\
                  type: note\r\n\
                  ignored_comment: val # hash prevents inline match\r\n";
        assert_eq!(
            extract_yaml_values(fm, "tags"),
            vec!["f_sci/cs", "target/example_entity"]
        );
        assert_eq!(extract_yaml_values(fm, "matter"), vec!["ai", "voice"]);
        assert_eq!(extract_yaml_values(fm, "type"), vec!["note"]);
        assert!(extract_yaml_values(fm, "ignored_comment").is_empty());
    }

    #[test]
    fn test_scan_llm_wiki_vault_batch_phases_crlf_and_metadata() {
        let td = TempDir::new("wiki_batch");
        let v = td.path();
        let r100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let r900 = rel_by_id(v, "q0xak1fez2", "900.maintenance");
        let r_raw = resolved_raw_rel(v);
        let r_logs = name_by_id(v, "fncb0becba", "919.logs");

        // Phase A: vault root folder note + other files + skipped map/base/bad fixture
        write_text(
            v,
            &format!("{r100}/{r100}.md"),
            "---\r\ntitle: \"Vault Root\"\r\nfile_id: \"fld100001\"\r\n---\r\n# Heading\r\n",
        );
        write_text(v, &format!("{r100}/,.map.{r100}.md"), "# map skipped\n");
        write_text(v, &format!("{r100}/,.base.100.base"), "views: []\n");
        write_text(
            v,
            &format!("{r100}/sample.bad.md"),
            "# bad fixture skipped\n",
        );
        write_bytes(v, &format!("{r100}/chart.png"), &[0u8; 2048]);
        write_text(v, &format!("{r100}/desktop.ini"), "[.ShellClassInfo]\n");

        // Phase B: relocated note in 941.raw/100.Atlas with CRLF, sources, outlinks, wikilinks, py_refs
        write_text(
            v,
            &format!("{r_raw}/{r100}/,f_sci,,cs{{example_entity}};ai.note.md"),
            "---\r\n\
             title: \"Neuro AI\"\r\n\
             raw_source_id: \"rawsrc999\"\r\n\
             type: [\"note\"]\r\n\
             personality:\r\n\
               - \"arts\"\r\n\
               - \"vt\"\r\n\
             target: [\"example_entity\"]\r\n\
             matter: [\"ai\"]\r\n\
             ids_outlink:\r\n\
               - \"abc12345\"  # target_note\r\n\
               - \"def67890\"\r\n\
             tags: [\"f_sci/cs\", \"target/example_entity\"]\r\n\
             ---\r\n\
             ### 1. Overview\r\n\
             See [[LinkedNote|alias]] and [[LinkedNote]] and ,.py.llm-wiki.engine.py.\r\n\
             ### 2. Sources\r\n\
             - https://example.com/a\r\n\
             - https://example.com/b\r\n\
             \r\n\
             ### 3. Tail\r\n",
        );
        // Orphan raw dir whose original folder doesn't exist -> must NOT be added
        write_text(
            v,
            &format!("{r_raw}/{r100}/nonexistent_orig/ghost.md"),
            "---\ntitle: \"Ghost\"\n---\n",
        );

        // Phase C: Vault root .md
        write_text(
            v,
            "VAULT.md",
            "---\ntitle: \"VAULT\"\nfile_id: \"vlt000001\"\n---\n",
        );

        // Phase D: Legacy/retired `.agents/skills/demo` fixture (retired/excluded from active
        // skill root — active skills live exclusively under `900.maintenance/920.prompt/921.skill/`
        // per VAULT-SKILL-921-ONLY-01; Phase D only inventories retired `.agents` roots if present).
        write_text(
            v,
            ".agents/skills/demo/SKILL.md",
            "---\ntitle: \"Retired Demo Fixture\"\nfile_id: \"skdemo001\"\n---\n",
        );

        let batch = scan_llm_wiki_vault_batch(
            v,
            &[
                (
                    r100.clone(),
                    "100-atlas".to_string(),
                    "942-100.Atlas".to_string(), // R-FID-EXEMPT: test-fixture
                ),
                (
                    r900.clone(),
                    "900-maintenance".to_string(),
                    "942-900.maintenance".to_string(), // R-FID-EXEMPT: test-fixture
                ),
            ],
            std::slice::from_ref(&r100),
            &[".git".to_string()],
            &[r_logs],
        );

        let f100 = batch
            .folders
            .iter()
            .find(|f| f.rel_dir == r100)
            .expect("100.Atlas folder");
        assert_eq!(f100.folder_note_id, "fld100001");
        assert_eq!(f100.md_count, 2); // 100.Atlas.md + 1 relocated note
        assert_eq!(f100.other_count, 1); // chart.png only
        assert_eq!(
            f100.other_files_meta,
            vec![("chart.png".to_string(), ".png".to_string(), 2048)]
        );

        assert!(batch
            .folders
            .iter()
            .all(|f| f.rel_dir != format!("{r100}/nonexistent_orig")));

        let relocated = batch
            .md_files
            .iter()
            .find(|m| m.name == ",f_sci,,cs{example_entity};ai.note.md")
            .expect("relocated note");
        assert_eq!(relocated.file_id, "rawsrc999");
        assert_eq!(relocated.title, "Neuro AI");
        assert_eq!(relocated.parent_rel, r100);
        assert_eq!(
            relocated.logical_rel_path,
            format!("{r100}/,f_sci,,cs{{example_entity}};ai.note.md")
        );
        assert_eq!(relocated.raw_personality, vec!["arts", "vt"]);
        assert_eq!(relocated.raw_target, vec!["example_entity"]);
        assert_eq!(relocated.source_heading, "### 2. Sources");
        assert_eq!(
            relocated.source_bullets,
            vec!["- https://example.com/a", "- https://example.com/b"]
        );
        assert_eq!(
            relocated.ids_outlink,
            vec![
                ("abc12345".to_string(), "target_note".to_string()),
                ("def67890".to_string(), String::new())
            ]
        );
        assert_eq!(relocated.wikilinks, vec!["LinkedNote"]);
        assert_eq!(relocated.py_refs, vec![",.py.llm-wiki.engine.py"]);
        assert_eq!(
            relocated.headings,
            vec!["### 1. Overview", "### 2. Sources", "### 3. Tail"]
        );

        let root_vault = batch
            .md_files
            .iter()
            .find(|m| m.rel_path == "VAULT.md")
            .expect("root VAULT.md");
        assert_eq!(root_vault.parent_rel, ".");
        assert_eq!(root_vault.top_domain, r900);

        // Phase D legacy/retired `.agents` inventory check (retired/excluded as active skill root)
        let retired_extra_folder = batch
            .folders
            .iter()
            .find(|f| f.rel_dir == ".agents/skills/demo")
            .expect("Phase D retired extra-root folder");
        assert_eq!(
            retired_extra_folder.folder_note_rel,
            ".agents/skills/demo/SKILL.md"
        );
        assert_eq!(retired_extra_folder.folder_note_id, "skdemo001");
    }

    #[test]
    fn test_scan_wiki_audit_files_ontology_manifests_and_conflicts() {
        let td = TempDir::new("wiki_audit");
        let v = td.path();
        let r100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let r_raw = resolved_raw_rel(v);
        let r_wiki = resolved_compiled_wiki_rel(v);

        write_text(
            v,
            &format!("{r_wiki}/942-200.entities/,.wiki.entity.sample.md"), // R-FID-EXEMPT: test-fixture
            "---\r\n\
             file_id: \"ent000001\"\r\n\
             type: [\"wiki\"]\r\n\
             ontology_axis: [\"target\"]\r\n\
             ontology_value: \"neuro\\\"\\\\sama\"\r\n\
             ids_outlink:\r\n\
               - \"fid111111\"  # ref1\r\n\
             ---\r\n\
             Body\r\n",
        );
        write_text(
            v,
            &format!("{r_raw}/,.raw.list.vault.md"),
            "---\r\nfile_id: \"raw000001\"\r\nids_outlink: []\r\n---\r\nNo links here\r\n",
        );
        write_text(
            v,
            &format!("{r_raw}/,.raw.list.leak.md"),
            "---\nfile_id: \"raw000002\"\n---\nLeak [[BadLink]] and [[Second]]\n",
        );
        write_text(
            v,
            &format!("{r_raw}/{r100}/note.sync-conflict-20261127.md"),
            "conflict\n",
        );
        write_text(
            v,
            &format!("{r_raw}/{r100}/note (conflict 2026).md"),
            "conflict 2\n",
        );

        let batch = scan_wiki_audit_files(v);
        assert_eq!(batch.files.len(), 3);

        let ent = &batch.files[0];
        assert!(ent.is_in_entities_root);
        assert_eq!(ent.file_id, "ent000001");
        assert_eq!(ent.ontology_axis, vec!["target"]);
        assert_eq!(ent.ontology_value.as_deref(), Some("neuro\"\\sama"));
        assert_eq!(ent.ids_outlink, vec!["fid111111"]);

        assert_eq!(
            batch.raw_manifests,
            vec![
                (",.raw.list.leak.md".to_string(), 2, false),
                (",.raw.list.vault.md".to_string(), 0, true),
            ]
        );
        assert_eq!(batch.raw_conflicts.len(), 2);
        assert!(batch.raw_conflicts[0].ends_with("note (conflict 2026).md"));
        assert!(batch.raw_conflicts[1].ends_with("note.sync-conflict-20261127.md"));
    }

    #[test]
    fn test_scan_code_and_skill_slices_scoring_and_py_content() {
        let td = TempDir::new("code_skill");
        let v = td.path();
        let r_py = name_by_id(v, "jykjezukut", "912-001.py");
        let r_skill = name_by_id(v, "vxfigvmar0", "921.skill");

        write_text(
            v,
            &format!("{r_py}/,.py.alpha.runner.py"),
            "# header\n\ndef alpha_runner():\n    return 'alpha token'\n",
        );
        write_text(
            v,
            &format!("{r_skill}/,.ruskill.alpha.md"),
            "line 1\nalpha runner rule here\nline 3\n",
        );
        write_text(
            v,
            &format!("{r_skill}/,.corskill.gemini-blunders.md"),
            "alpha runner blunder note\n",
        );
        write_text(
            v,
            &format!("{r_skill}/unrelated.md"),
            "nothing matches here\nline two\n",
        );

        let res = scan_code_and_skill_slices(
            v,
            &[r_py.clone(), r_skill.clone()],
            &["alpha".to_string(), "runner".to_string()],
            "alpha runner",
            2,
        );

        // Total lines scanned includes unrelated.md (4 + 3 + 1 + 2 = 10)
        assert_eq!(res.total_lines_scanned, 10);
        assert_eq!(res.candidates.len(), 2);

        // .py file scores highest: matched_toks(2*2=4) + fname_hits(2*6.5=13) + py(4.5) = 21.5
        let top = &res.candidates[0];
        assert_eq!(top.rel_path, format!("{r_py}/,.py.alpha.runner.py"));
        assert!(top.is_py);
        assert!((top.score - 21.5).abs() < 1e-9);
        assert!(!top.content.is_empty());
        assert!(top.snippet.contains("L0001:"));

        // .ruskill.md scores second: matched_toks(4) + q_in_c(4) + fname(6.5) + ruskill(4.5) = 19.0
        // and .md finalist MUST have empty content
        let second = &res.candidates[1];
        assert_eq!(second.rel_path, format!("{r_skill}/,.ruskill.alpha.md"));
        assert!(!second.is_py);
        assert!((second.score - 19.0).abs() < 1e-9);
        assert!(second.content.is_empty());
    }

    #[test]
    fn test_scan_rsi_raw_notes_2400_char_boundary_and_yaml() {
        let td = TempDir::new("rsi_raw");
        let raw = td.path();
        let r_raw_name = name_by_id(raw, "llmwikiraw", "941.raw");
        let r100 = rel_by_id(raw, "dttqnjmvhe", "100.Atlas");

        write_text(
            raw,
            &format!("{r_raw_name}.md"),
            "---\ntitle: SkipMe\n---\n",
        );
        write_text(raw, "VAULT.md", "---\ntitle: SkipVault\n---\n");
        write_text(raw, "AGENTS.md", "---\ntitle: SkipAgents\n---\n");
        write_text(raw, "skip_dir/ignored.md", "---\ntitle: Ignored\n---\n");

        let filler = "가".repeat(2500);
        let note_body = format!(
            "---\r\n\
             title: \"RSI Note\"\r\n\
             aliases:\r\n\
               - \"별칭1\"\r\n\
               - \"∩\"\r\n\
             target: [\"example_entity\", \"∩\"]\r\n\
             space: [\"example_org\"]\r\n\
             matter: \"ai\"\r\n\
             personality:\r\n\
               - \"arts\"\r\n\
               - \"vt\"\r\n\
             ---\r\n\
             {filler}TAIL_MARKER\r\n"
        );
        write_text(raw, &format!("{r100}/sample.note.md"), &note_body);

        let short_recs = scan_rsi_raw_notes(raw, &["skip_dir".to_string()], false);
        assert_eq!(short_recs.len(), 1);
        let r = &short_recs[0];
        assert_eq!(r.stem, "sample.note");
        assert_eq!(r.title, "RSI Note");
        assert_eq!(r.aliases, vec!["별칭1"]);
        assert_eq!(r.targets, vec!["example_entity"]);
        assert_eq!(r.spaces, vec!["example_org"]);
        assert_eq!(r.matters, vec!["ai"]);
        assert_eq!(r.personality, vec!["arts", "vt"]);
        // 2400-char read must NOT contain TAIL_MARKER
        assert!(!r.blob.contains("tail_marker"));

        let full_recs = scan_rsi_raw_notes(raw, &["skip_dir".to_string()], true);
        assert_eq!(full_recs.len(), 1);
        assert!(full_recs[0].blob.contains("tail_marker"));
    }

    #[test]
    fn test_scan_rsi_py_opportunities_cuda_cskill_and_subprocess() {
        let td = TempDir::new("rsi_py");
        let py_dir = td.path().join("py");
        let cskill_dir = td.path().join("cskill");
        fs::create_dir_all(&py_dir).unwrap();
        fs::create_dir_all(&cskill_dir).unwrap();

        // Older cskill -> STALE_CSKILL_MTIME
        write_text(&cskill_dir, ",.cskill.py.cuda.bad.md", "# stale cskill\n");
        thread::sleep(Duration::from_millis(30));

        // 1. Missing alloc conf + subprocess + stale cskill
        write_text(
            &py_dir,
            ",.py.cuda.bad.py",
            "import torch\nimport subprocess\nx = torch.tensor([1]).to('cuda')\nsubprocess.run(['echo'])\n",
        );
        // 2. Proper CUDA (has alloc conf + inference_mode), missing cskill
        write_text(
            &py_dir,
            ",.py.cuda.good.py",
            "import torch\n# PYTORCH_CUDA_ALLOC_CONF\nwith torch.inference_mode():\n    d = 'CUDA'\n",
        );
        // 3. Vendor file ignored
        write_text(
            &py_dir,
            ",.py.vendor.skip.py",
            "import torch\nimport subprocess\nx = 'cuda'\nsubprocess.run(['x'])\n",
        );

        let res = scan_rsi_py_opportunities(&py_dir, &cskill_dir);
        assert_eq!(res.cuda_missing_alloc_conf, vec![",.py.cuda.bad.py"]);
        assert_eq!(res.stale_or_missing_cskills.len(), 2);
        assert_eq!(res.stale_or_missing_cskills[0].py, ",.py.cuda.bad.py");
        assert_eq!(res.stale_or_missing_cskills[0].issue, "STALE_CSKILL_MTIME");
        assert_eq!(res.stale_or_missing_cskills[1].py, ",.py.cuda.good.py");
        assert_eq!(res.stale_or_missing_cskills[1].issue, "MISSING_CSKILL");
        assert_eq!(res.subprocess_candidates.len(), 1);
        assert_eq!(res.subprocess_candidates[0].0, ",.py.cuda.bad.py");
        assert!(res.subprocess_candidates[0].1.contains("subprocess.run"));
    }

    #[test]
    fn test_non_utf8_lone_cr_missing_roots_and_blunder_query_waiver() {
        let td = TempDir::new("edge_cases");
        let v = td.path();

        // Missing roots never panic across any scanner
        let missing = v.join("does_not_exist");
        assert!(
            scandir_markdown_catalog(&missing, &["sub".to_string()], &[])
                .files
                .is_empty()
        );
        assert!(scan_llm_wiki_vault_batch(&missing, &[], &[], &[], &[])
            .md_files
            .is_empty());
        assert!(scan_wiki_audit_files(&missing).files.is_empty());
        assert!(scan_rsi_raw_notes(&missing, &[], false).is_empty());
        assert!(scan_rsi_py_opportunities(&missing, &missing)
            .stale_or_missing_cskills
            .is_empty());

        // Invalid UTF-8 bytes dropped (no U+FFFD) + lone CR normalized to LF
        let mut raw_bytes = b"---\rtitle: \"Clean".to_vec();
        raw_bytes.extend_from_slice(&[0xFF, 0xFE]);
        raw_bytes.extend_from_slice(b"Title\"\rtarget: [\"foo\"]\r---\rBody line\r");
        write_bytes(v, "raw/bad_utf8.md", &raw_bytes);

        let recs = scan_rsi_raw_notes(&v.join("raw"), &[], false);
        assert_eq!(recs.len(), 1);
        assert_eq!(recs[0].title, "CleanTitle");
        assert_eq!(recs[0].targets, vec!["foo"]);
        assert!(!recs[0].blob.contains('\u{FFFD}'));
        assert!(!recs[0].blob.contains('\r'));

        // Blunders penalty waived when query contains "실수"
        write_text(v, "skills/,.corskill.blunders.md", "실수 방지 규칙\n");
        let penalized = scan_code_and_skill_slices(
            v,
            &["skills".to_string()],
            &["방지".to_string()],
            "방지",
            5,
        );
        let waived = scan_code_and_skill_slices(
            v,
            &["skills".to_string()],
            &["실수".to_string()],
            "실수",
            5,
        );
        assert_eq!(penalized.candidates.len(), 1);
        assert_eq!(waived.candidates.len(), 1);
        assert!(waived.candidates[0].score > penalized.candidates[0].score + 10.0);
    }
}
