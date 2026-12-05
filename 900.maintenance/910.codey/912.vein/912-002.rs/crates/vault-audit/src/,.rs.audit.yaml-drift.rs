//! High-speed Coarse-FFI audit scanner with 100% parity to
//! `900.maintenance/910.codey/915.code-harness/,.code-harness.yaml-rule-drift.py`.

use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs::{self, File};
use std::io::Read;
use std::path::{Component, Path, PathBuf};
use vault_core::folder_id::{dir_by_id, name_by_id, rel_by_id};
use vault_core::{normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

pub const FRAME_DIR_FALLBACK_REL: &str = "900.maintenance/910.codey/912.vein/912-003.yaml"; // R-FID-EXEMPT: retired-folder-guard
pub const DEFAULT_MAX_RELATION_IDS: usize = 3;

pub const SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "913-007.npz",
    "914-009.onnx",
    "914-010.lance",
    ".syncthing",
    ".trash",
    ".grok",
    ".makemd",
    ".vscode",
    "vault_chunks.lance",
];

struct DriftPaths {
    frame_dir_rel: String,
    ruskill_rel: String,
    skill_rel: String,
    modularize_rel: String,
    py_tools_dir: PathBuf,
    maint_rel: String,
    logs_dir_name: String,
    md_dir_name: String,
}

impl DriftPaths {
    fn resolve(vault: &Path) -> Self {
        let ruskill_rel = rel_by_id(vault, "rusk1llfd7", "");
        let modularize_rel = format!("{ruskill_rel}/999.modularize");
        Self {
            frame_dir_rel: rel_by_id(vault, "812bacj472", ""),
            ruskill_rel,
            skill_rel: rel_by_id(vault, "vxfigvmar0", ""),
            modularize_rel,
            py_tools_dir: dir_by_id(vault, "jykjezukut", ""),
            maint_rel: rel_by_id(vault, "q0xak1fez2", ""),
            logs_dir_name: name_by_id(vault, "fncb0becba", ""),
            md_dir_name: name_by_id(vault, "iyhil0zc7n", ""),
        }
    }
}

pub const FRAME_BLOCK_KEYS: &[(&str, &str)] = &[
    ("info_block", "type"),
    ("type_block", "type"),
    ("space_block", "space"),
    ("personality_block", "personality"),
    ("energy_block", "energy"),
    ("code_id_block", "code_id"),
    ("rule_id_block", "rule_id"),
    ("skill_id_block", "skill_id"),
    ("ids_outlink_block", "ids_outlink"),
    ("heading_id_block", "heading_id"),
];

/// Sorted required keys from `,.yaml.frame.vault.yaml`.
pub const VAULT_REQUIRED_FROM_FRAME: &[&str] = &[
    "calender",
    "created_date",
    "file_id",
    "matter",
    "modified_date",
    "tags",
    "title",
    "type",
];

static PLACEHOLDER_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\{[A-Za-z_][A-Za-z0-9_]*\}").expect("valid regex"));
static TOP_KEY_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:").expect("valid regex"));
static PLACEMENT_ITEM_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^\s*-\s*frame:\s*(.+?)\s*$").expect("valid regex"));
static PLACEMENT_FIELD_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"^\s+([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.+?)\s*$").expect("valid regex")
});
static FORM_LINE_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"(?m)^form\s*:").expect("valid regex"));
static FILE_ID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:\s*['"]?([A-Za-z0-9_-]+)['"]?\s*$"#).expect("valid regex")
});
static HEADING_NUM_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^(#{2,6})\s+([0-9]+(?:\.[0-9]+)*)\.\s+(.+)$").expect("valid regex"));
static WIKILINK_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\[\[([^\]|#^]+)").expect("valid regex"));
static REQUIRED_LIST_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"REQUIRED\s*=\s*\[([^\]]*)\]").expect("valid regex"));
static QUOTED_TOKEN_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r#"['"]([^'"]+)['"]"#).expect("valid regex"));

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftIssue {
    pub code: String,
    pub severity: String,
    pub path: String,
    pub detail: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftRetiredFormDetail {
    pub form_active_in_frame_all: bool,
    pub form_deprecated: bool,
    pub form_renamed_to_type: bool,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftFieldRule {
    pub frame: String,
    pub key: String,
    pub rule_stem: String,
    pub rule_path: String,
    pub exists: bool,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftFrameDetail {
    pub frame: String,
    pub path: String,
    pub keys: Vec<String>,
    pub coverage: String,
    pub exists: bool,
    pub field_rules: Vec<YamlDriftFieldRule>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftHeadingMismatchItem {
    pub line: usize,
    pub heading: String,
    pub problem: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftHeadingFileRow {
    pub path: String,
    pub issues: Vec<YamlDriftHeadingMismatchItem>,
    pub count: usize,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftRelationMismatchItem {
    pub target: String,
    pub expected: String,
    pub field: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftRelationFileRow {
    pub path: String,
    pub mismatches: Vec<YamlDriftRelationMismatchItem>,
    pub count: usize,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftRequiredCheckDetail {
    pub path: String,
    pub exists: bool,
    pub stale_frame_path: bool,
    pub required: Vec<String>,
    pub missing_required_from_vault_frame: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(untagged)]
pub enum FrontmatterValue {
    Scalar(String),
    List(Vec<String>),
}

impl FrontmatterValue {
    /// Matches Python truthiness (`bool(value)`).
    pub fn is_truthy(&self) -> bool {
        match self {
            FrontmatterValue::Scalar(s) => !s.is_empty(),
            FrontmatterValue::List(v) => !v.is_empty(),
        }
    }

    /// Matches Python `str(value or "")`.
    pub fn as_py_str(&self) -> String {
        match self {
            FrontmatterValue::Scalar(s) => s.clone(),
            FrontmatterValue::List(v) => {
                if v.is_empty() {
                    String::new()
                } else {
                    let items: Vec<String> = v.iter().map(|item| py_repr(item)).collect();
                    format!("[{}]", items.join(", "))
                }
            }
        }
    }
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct YamlDriftScanReport {
    pub retired_form_issues: Vec<YamlDriftIssue>,
    pub retired_form_detail: YamlDriftRetiredFormDetail,
    pub frame_coverage_issues: Vec<YamlDriftIssue>,
    pub frame_details: BTreeMap<String, YamlDriftFrameDetail>,
    pub vault_rule_missing_fields: Vec<String>,
    pub rule_placements: Vec<YamlDriftFieldRule>,
    pub modularize_issues: Vec<YamlDriftIssue>,
    pub missing_modularize_file_ids: Vec<String>,
    pub modularize_retired: bool,
    pub heading_issues: Vec<YamlDriftIssue>,
    pub heading_mismatches: Vec<YamlDriftHeadingFileRow>,
    pub relation_issues: Vec<YamlDriftIssue>,
    pub relation_mismatches: Vec<YamlDriftRelationFileRow>,
    pub required_check_issues: Vec<YamlDriftIssue>,
    pub required_check_detail: YamlDriftRequiredCheckDetail,
    pub existing_file_ids_count: usize,
    pub md_indexed_count: usize,
    pub frames_count: usize,
    pub scanned_files: usize,
    pub max_relation_ids: usize,
    pub errors_count: usize,
    pub warnings_count: usize,
    pub ok: bool,
    pub all_issues: Vec<YamlDriftIssue>,
}

#[derive(Debug, Clone)]
struct LoadedFrame {
    name: String,
    rel_path: String,
    keys: Vec<String>,
}

#[derive(Debug, Clone)]
struct MdIndexEntry {
    rel_path: String,
    file_id: String,
}

#[derive(Debug, Clone)]
struct ScannedMdFile {
    rel_path: String,
    file_id_regex: Option<String>,
    index_keys: Vec<String>,
    fm_file_id: String,
    in_maintenance: bool,
    in_ruskill: bool,
    in_skill: bool,
    links: Vec<String>,
    rule_ids: HashSet<String>,
    skill_ids: HashSet<String>,
}

fn py_repr(s: &str) -> String {
    let use_double = s.contains('\'') && !s.contains('"');
    let quote = if use_double { '"' } else { '\'' };
    let mut out = String::with_capacity(s.len() + 2);
    out.push(quote);
    for ch in s.chars() {
        match ch {
            '\\' => out.push_str(r"\\"),
            '\n' => out.push_str(r"\n"),
            '\r' => out.push_str(r"\r"),
            '\t' => out.push_str(r"\t"),
            c if c == quote => {
                out.push('\\');
                out.push(c);
            }
            c => out.push(c),
        }
    }
    out.push(quote);
    out
}

fn lexical_normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for comp in path.components() {
        match comp {
            Component::CurDir => {}
            Component::ParentDir => {
                if !out.pop() {
                    out.push(comp.as_os_str());
                }
            }
            other => out.push(other.as_os_str()),
        }
    }
    out
}

/// Resolve existing or non-existing paths identically to Python `Path.resolve()`.
fn resolve_like_python(path: &Path) -> PathBuf {
    if let Ok(canon) = fs::canonicalize(path) {
        return strip_win_verbatim(&canon);
    }
    let normalized = lexical_normalize(path);
    let mut tail = Vec::new();
    let mut cur: &Path = &normalized;
    while let Some(parent) = cur.parent() {
        if let Some(name) = cur.file_name() {
            tail.push(name.to_os_string());
        }
        if parent.as_os_str().is_empty() {
            break;
        }
        if let Ok(canon) = fs::canonicalize(parent) {
            let mut resolved = strip_win_verbatim(&canon);
            for comp in tail.into_iter().rev() {
                resolved.push(comp);
            }
            return resolved;
        }
        cur = parent;
    }
    strip_win_verbatim(&normalized)
}

fn rel_to_vault(vault_canon: &Path, path: &Path) -> String {
    let p_resolved = resolve_like_python(path);
    if let Ok(rel) = p_resolved.strip_prefix(vault_canon) {
        let s = normalize_slash(&rel.to_string_lossy());
        return if s.is_empty() { ".".to_string() } else { s };
    }

    // Component-level case-insensitive Windows prefix fallback.
    let v_comps: Vec<String> = vault_canon
        .components()
        .map(|c| c.as_os_str().to_string_lossy().into_owned())
        .collect();
    let p_comps: Vec<String> = p_resolved
        .components()
        .map(|c| c.as_os_str().to_string_lossy().into_owned())
        .collect();
    if p_comps.len() >= v_comps.len()
        && v_comps
            .iter()
            .zip(p_comps.iter())
            .all(|(vc, pc)| vc.to_lowercase() == pc.to_lowercase())
    {
        let rest = &p_comps[v_comps.len()..];
        if rest.is_empty() {
            return ".".to_string();
        }
        return rest.join("/");
    }

    normalize_slash(&p_resolved.to_string_lossy())
}

fn make_issue(
    code: &str,
    severity: &str,
    vault_canon: &Path,
    path: &Path,
    detail: String,
) -> YamlDriftIssue {
    YamlDriftIssue {
        code: code.to_string(),
        severity: severity.to_string(),
        path: rel_to_vault(vault_canon, path),
        detail,
    }
}

fn path_sort_key(path: &Path) -> Vec<String> {
    path.components()
        .map(|c| {
            let s = c.as_os_str().to_string_lossy();
            if cfg!(windows) {
                s.to_lowercase()
            } else {
                s.into_owned()
            }
        })
        .collect()
}

fn sort_paths_py(paths: &mut [PathBuf]) {
    if paths.len() >= 256 {
        paths.par_sort_by_cached_key(|p| path_sort_key(p));
    } else {
        paths.sort_by_cached_key(|p| path_sort_key(p));
    }
}

fn read_utf8_replace(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    Some(match String::from_utf8(bytes) {
        Ok(s) => s,
        Err(err) => String::from_utf8_lossy(&err.into_bytes()).into_owned(),
    })
}

fn bytes_to_utf8_ignore(raw: Vec<u8>) -> String {
    match String::from_utf8(raw) {
        Ok(s) => s,
        Err(err) => {
            let raw = err.into_bytes();
            let mut out = String::with_capacity(raw.len());
            let mut slice: &[u8] = &raw;
            while !slice.is_empty() {
                match std::str::from_utf8(slice) {
                    Ok(valid) => {
                        out.push_str(valid);
                        break;
                    }
                    Err(e) => {
                        let valid_len = e.valid_up_to();
                        if valid_len > 0 {
                            if let Ok(prefix) = std::str::from_utf8(&slice[..valid_len]) {
                                out.push_str(prefix);
                            }
                        }
                        let skip = e.error_len().unwrap_or(slice.len() - valid_len);
                        slice = &slice[valid_len + skip..];
                    }
                }
            }
            out
        }
    }
}

fn read_utf8_ignore(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    Some(bytes_to_utf8_ignore(bytes))
}

fn find_bytes(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || haystack.len() < needle.len() {
        return None;
    }
    haystack.windows(needle.len()).position(|w| w == needle)
}

/// Fast head-only YAML frontmatter reader with 100% parity to
/// `split_frontmatter(path.read_text(encoding="utf-8", errors="ignore"))[0]`.
/// Avoids reading multi-megabyte markdown bodies when only frontmatter is needed.
fn read_frontmatter_only_ignore(path: &Path) -> Option<Option<String>> {
    const INITIAL_CHUNK: usize = 4096;
    const GROW_CHUNK: usize = 8192;

    let mut file = File::open(path).ok()?;
    let mut buf = Vec::with_capacity(INITIAL_CHUNK);
    let mut chunk = [0u8; INITIAL_CHUNK];
    let mut eof = false;

    while buf.len() < INITIAL_CHUNK {
        let n = file.read(&mut chunk[..INITIAL_CHUNK - buf.len()]).ok()?;
        if n == 0 {
            eof = true;
            break;
        }
        buf.extend_from_slice(&chunk[..n]);
    }

    let after_bom = if buf.starts_with(&[0xEF, 0xBB, 0xBF]) {
        3
    } else {
        0
    };

    // Rare case: invalid UTF-8 leading byte before `---` that `errors="ignore"` would strip.
    if after_bom < buf.len() && buf[after_bom] >= 0x80 {
        let text = read_utf8_ignore(path)?;
        return Some(split_frontmatter(&text).0);
    }

    let rest = &buf[after_bom..];
    let fm_start = if rest.starts_with(b"---\n") {
        after_bom + 4
    } else if rest.starts_with(b"---\r\n") {
        after_bom + 5
    } else {
        return Some(None);
    };

    let mut search_from = fm_start;
    let end_nl_pos = loop {
        if let Some(rel_pos) = find_bytes(&buf[search_from..], b"\n---") {
            break search_from + rel_pos;
        }
        if eof {
            return Some(None);
        }
        let prev_len = buf.len();
        let mut grow = [0u8; GROW_CHUNK];
        let n = file.read(&mut grow).ok()?;
        if n == 0 {
            eof = true;
            continue;
        }
        buf.extend_from_slice(&grow[..n]);
        search_from = prev_len.saturating_sub(3).max(fm_start);
    };

    // Include the `\n` of `\n---` so a preceding `\r` folds via `\r\n -> \n`,
    // then strip that trailing `\n` — matching `normalized[4..end]` identically.
    let raw_slice = buf[fm_start..=end_nl_pos].to_vec();
    let decoded = bytes_to_utf8_ignore(raw_slice).replace("\r\n", "\n");
    let fm = decoded.strip_suffix('\n').unwrap_or(&decoded).to_string();
    Some(Some(fm))
}

fn is_ident_byte(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_' || b == b'-'
}

/// Exact equivalent of Python `re.search(rf"(?<![A-Za-z0-9_-]){re.escape(key)}(?![A-Za-z0-9_-])", text)`.
fn contains_ident_token(text: &str, token: &str) -> bool {
    if token.is_empty() {
        return true;
    }
    let bytes = text.as_bytes();
    let tok_len = token.len();
    let mut start = 0;
    while let Some(pos) = text[start..].find(token) {
        let abs = start + pos;
        let end = abs + tok_len;
        let left_ok = abs == 0 || !is_ident_byte(bytes[abs - 1]);
        let right_ok = end == bytes.len() || !is_ident_byte(bytes[end]);
        if left_ok && right_ok {
            return true;
        }
        start = abs + 1;
        while start < bytes.len() && !text.is_char_boundary(start) {
            start += 1;
        }
    }
    false
}

/// Exact port of `yaml-rule-drift.py::split_frontmatter`.
pub fn split_frontmatter(text: &str) -> (Option<String>, String) {
    let stripped = text.strip_prefix('\u{feff}').unwrap_or(text);
    let normalized = stripped.replace("\r\n", "\n");
    if !normalized.starts_with("---\n") {
        return (None, normalized);
    }
    if let Some(rel_end) = normalized[4..].find("\n---") {
        let end = 4 + rel_end;
        let fm = normalized[4..end].to_string();
        let body = normalized[end + 4..].to_string();
        (Some(fm), body)
    } else {
        (None, normalized)
    }
}

/// Exact port of `yaml-rule-drift.py::clean_scalar`.
pub fn clean_scalar(value: &str) -> String {
    let v = value.trim();
    if v.len() >= 2 {
        let bytes = v.as_bytes();
        if (bytes[0] == b'\'' && bytes[bytes.len() - 1] == b'\'')
            || (bytes[0] == b'"' && bytes[bytes.len() - 1] == b'"')
        {
            return v[1..v.len() - 1].to_string();
        }
    }
    v.to_string()
}

/// Exact port of `yaml-rule-drift.py::parse_top_level_keys`.
pub fn parse_top_level_keys(yaml_text: Option<&str>) -> Vec<String> {
    let Some(yaml_text) = yaml_text else {
        return Vec::new();
    };
    if yaml_text.is_empty() {
        return Vec::new();
    }
    let mut keys: Vec<String> = Vec::new();
    let mut seen: HashSet<String> = HashSet::new();
    for line in yaml_text.lines() {
        let mut placeholder_hits: Vec<(usize, &str)> = Vec::new();
        for &(name, key) in FRAME_BLOCK_KEYS {
            let needle = format!("{{{name}}}");
            if let Some(pos) = line.find(&needle) {
                placeholder_hits.push((pos, key));
            }
        }
        placeholder_hits.sort_unstable();
        for (_pos, key) in placeholder_hits {
            if seen.insert(key.to_string()) {
                keys.push(key.to_string());
            }
        }
        let cleaned = PLACEHOLDER_RE.replace_all(line, "");
        let line_for_key = cleaned.trim();
        if let Some(caps) = TOP_KEY_RE.captures(line_for_key) {
            let key = caps[1].to_string();
            if seen.insert(key.clone()) {
                keys.push(key);
            }
        }
    }
    keys
}

fn match_fm_key_val(line: &str) -> Option<(&str, &str)> {
    let bytes = line.as_bytes();
    if bytes.is_empty() || !(bytes[0].is_ascii_alphabetic() || bytes[0] == b'_') {
        return None;
    }
    let mut i = 1;
    while i < bytes.len() && is_ident_byte(bytes[i]) {
        i += 1;
    }
    let key = &line[..i];
    let after_ws = line[i..].trim_start();
    let after_colon = after_ws.strip_prefix(':')?;
    Some((key, after_colon.trim()))
}

/// Exact port of `yaml-rule-drift.py::parse_frontmatter_values`.
pub fn parse_frontmatter_values(yaml_text: Option<&str>) -> BTreeMap<String, FrontmatterValue> {
    let mut values: BTreeMap<String, FrontmatterValue> = BTreeMap::new();
    let Some(yaml_text) = yaml_text else {
        return values;
    };
    if yaml_text.is_empty() {
        return values;
    }
    let mut current: Option<String> = None;
    for line in yaml_text.lines() {
        if let Some((key_str, raw_val)) = match_fm_key_val(line) {
            let key = key_str.to_string();
            if raw_val == "[]" || raw_val.is_empty() {
                values.insert(key.clone(), FrontmatterValue::List(Vec::new()));
            } else {
                values.insert(key.clone(), FrontmatterValue::Scalar(clean_scalar(raw_val)));
            }
            current = Some(key);
            continue;
        }
        if let Some(after_dash) = line.trim_start().strip_prefix('-') {
            if let Some(ref cur) = current {
                let item = clean_scalar(after_dash.trim());
                match values.get_mut(cur) {
                    Some(FrontmatterValue::List(list)) => list.push(item),
                    _ => {
                        values.insert(cur.clone(), FrontmatterValue::List(vec![item]));
                    }
                }
            }
        }
    }
    values
}

/// Exact port of `yaml-rule-drift.py::in_fence`.
pub fn in_fence(line: &str, fenced: bool) -> bool {
    if line.trim().starts_with("```") {
        !fenced
    } else {
        fenced
    }
}

/// Exact port of `yaml-rule-drift.py::extract_wikilinks`.
pub fn extract_wikilinks(value: &FrontmatterValue) -> Vec<String> {
    let mut links = Vec::new();
    match value {
        FrontmatterValue::Scalar(s) => {
            for caps in WIKILINK_RE.captures_iter(s) {
                links.push(caps[1].trim().to_string());
            }
        }
        FrontmatterValue::List(items) => {
            for item in items {
                for caps in WIKILINK_RE.captures_iter(item) {
                    links.push(caps[1].trim().to_string());
                }
            }
        }
    }
    links
}

fn collect_ids_from_str(text: &str, out: &mut HashSet<String>) {
    let bytes = text.as_bytes();
    let len = bytes.len();
    let mut i = 0;
    while i < len {
        if !is_ident_byte(bytes[i]) {
            i += 1;
            continue;
        }
        let start = i;
        while i < len && is_ident_byte(bytes[i]) {
            i += 1;
        }
        let run_len = i - start;
        if (8..=32).contains(&run_len) && bytes[start].is_ascii_alphanumeric() {
            let token = &text[start..i];
            if token != "rule_id" && token != "skill_id" && token != "ids_outlink" {
                out.insert(token.to_string());
            }
        }
    }
}

/// Exact port of `yaml-rule-drift.py::extract_ids`.
pub fn extract_ids(value: &FrontmatterValue) -> HashSet<String> {
    let mut ids = HashSet::new();
    match value {
        FrontmatterValue::Scalar(s) => collect_ids_from_str(s, &mut ids),
        FrontmatterValue::List(items) => {
            for item in items {
                collect_ids_from_str(item, &mut ids);
            }
        }
    }
    ids
}

/// Exact port of `yaml-rule-drift.py::iter_files`.
pub fn iter_files(root: &Path, suffix: &str) -> Vec<PathBuf> {
    let logs_dir_name = name_by_id(root, "fncb0becba", "919.logs");
    iter_files_with_logs_skip(root, suffix, &logs_dir_name)
}

fn iter_files_with_logs_skip(root: &Path, suffix: &str, logs_dir_name: &str) -> Vec<PathBuf> {
    if !root.exists() {
        return Vec::new();
    }
    let mut found = Vec::new();
    let walker = WalkDir::new(root).into_iter().filter_entry(|entry| {
        if entry.depth() == 0 {
            return true;
        }
        if entry.file_type().is_dir() {
            let name = entry.file_name().to_string_lossy();
            return !name.starts_with('.')
                && name.as_ref() != logs_dir_name
                && !SKIP_DIRS.contains(&name.as_ref());
        }
        true
    });
    for entry in walker.flatten() {
        if entry.file_type().is_file() {
            let name = entry.file_name().to_string_lossy();
            if name.ends_with(suffix) {
                found.push(entry.into_path());
            }
        }
    }
    sort_paths_py(&mut found);
    found
}

fn resolve_frame_dir(vault: &Path, paths: &DriftPaths) -> PathBuf {
    let primary = vault.join(&paths.frame_dir_rel);
    if primary.is_dir() {
        return primary;
    }
    let fallback = vault.join(FRAME_DIR_FALLBACK_REL);
    if fallback.is_dir() {
        return fallback;
    }
    primary
}

fn frame_name(path: &Path) -> String {
    let name = path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let prefix = ",.yaml.frame.";
    let suffix = ".yaml";
    if name.starts_with(prefix)
        && name.ends_with(suffix)
        && name.len() >= prefix.len() + suffix.len()
    {
        return name[prefix.len()..name.len() - suffix.len()].to_string();
    }
    path.file_stem()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_default()
}

fn list_glob_dir(dir: &Path, prefix: &str, suffix: &str) -> Vec<PathBuf> {
    let Ok(rd) = fs::read_dir(dir) else {
        return Vec::new();
    };
    let min_len = prefix.len() + suffix.len();
    let mut paths = Vec::new();
    for entry in rd.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        if name.len() >= min_len && name.starts_with(prefix) && name.ends_with(suffix) {
            let path = entry.path();
            if path.is_file() {
                paths.push(path);
            }
        }
    }
    sort_paths_py(&mut paths);
    paths
}

fn load_frames(frame_dir: &Path, vault_canon: &Path) -> Vec<LoadedFrame> {
    let frame_paths = list_glob_dir(frame_dir, ",.yaml.frame.", ".yaml");
    frame_paths
        .par_iter()
        .filter_map(|path| {
            let text = read_utf8_replace(path)?;
            let (fm, body) = split_frontmatter(&text);
            let yaml_text = fm.as_deref().unwrap_or(&body);
            Some(LoadedFrame {
                name: frame_name(path),
                rel_path: rel_to_vault(vault_canon, path),
                keys: parse_top_level_keys(Some(yaml_text)),
            })
        })
        .collect()
}

fn strip_inline_yaml_comment(raw: &str) -> &str {
    let mut in_single = false;
    let mut in_double = false;
    let mut escaped = false;
    let mut prev_ws = true;

    for (idx, ch) in raw.char_indices() {
        if in_double {
            if escaped {
                escaped = false;
            } else if ch == '\\' {
                escaped = true;
            } else if ch == '"' {
                in_double = false;
            }
            prev_ws = false;
            continue;
        }
        if in_single {
            if ch == '\'' {
                in_single = false;
            }
            prev_ws = false;
            continue;
        }
        match ch {
            '"' => {
                in_double = true;
                prev_ws = false;
            }
            '\'' => {
                in_single = true;
                prev_ws = false;
            }
            '#' if prev_ws => return raw[..idx].trim_end(),
            c if c.is_whitespace() => prev_ws = true,
            _ => prev_ws = false,
        }
    }
    raw.trim_end()
}

fn parse_yaml_kv_into(raw_kv: &str, map: &mut HashMap<String, String>) {
    if let Some((k, v)) = raw_kv.split_once(':') {
        let key = k.trim();
        if !key.is_empty() {
            let val = clean_scalar(strip_inline_yaml_comment(v).trim());
            map.insert(key.to_string(), val);
        }
    }
}

fn parse_deprecated_vault_props(body: &str) -> (bool, bool) {
    #[derive(Clone, Copy, PartialEq, Eq)]
    enum DepSection {
        Other,
        DeprecatedVaultProps,
        LegacyVaultProps,
    }

    let body = body.strip_prefix('\u{feff}').unwrap_or(body);
    let mut section = DepSection::Other;
    let mut deprecated_items: Vec<HashMap<String, String>> = Vec::new();
    let mut legacy_items: Vec<HashMap<String, String>> = Vec::new();
    let mut current_item: Option<HashMap<String, String>> = None;

    let flush_item = |sec: DepSection,
                      cur: &mut Option<HashMap<String, String>>,
                      dep: &mut Vec<HashMap<String, String>>,
                      leg: &mut Vec<HashMap<String, String>>| {
        if let Some(item) = cur.take() {
            match sec {
                DepSection::DeprecatedVaultProps => dep.push(item),
                DepSection::LegacyVaultProps => leg.push(item),
                DepSection::Other => {}
            }
        }
    };

    for raw_line in body.lines() {
        let trimmed = raw_line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let indent = raw_line.len() - raw_line.trim_start_matches([' ', '\t']).len();

        // Top-level mapping key (indent == 0, not a sequence item `-`).
        if indent == 0 && !trimmed.starts_with('-') {
            if let Some(caps) = TOP_KEY_RE.captures(trimmed) {
                flush_item(
                    section,
                    &mut current_item,
                    &mut deprecated_items,
                    &mut legacy_items,
                );
                section = match &caps[1] {
                    "deprecated_vault_props" => DepSection::DeprecatedVaultProps,
                    "legacy_vault_props" => DepSection::LegacyVaultProps,
                    _ => DepSection::Other,
                };
                continue;
            }
        }

        if section == DepSection::Other {
            continue;
        }

        if let Some(rest) = trimmed.strip_prefix('-') {
            let is_seq_item = rest.is_empty() || rest.starts_with([' ', '\t']);
            if is_seq_item {
                flush_item(
                    section,
                    &mut current_item,
                    &mut deprecated_items,
                    &mut legacy_items,
                );
                let mut item = HashMap::new();
                let after = strip_inline_yaml_comment(rest.trim()).trim();
                if let Some(inner) = after.strip_prefix('{').and_then(|s| s.strip_suffix('}')) {
                    for part in inner.split(',') {
                        parse_yaml_kv_into(part, &mut item);
                    }
                } else if !after.is_empty() {
                    parse_yaml_kv_into(after, &mut item);
                }
                current_item = Some(item);
                continue;
            }
        }

        if let Some(ref mut item) = current_item {
            parse_yaml_kv_into(trimmed, item);
        }
    }

    flush_item(
        section,
        &mut current_item,
        &mut deprecated_items,
        &mut legacy_items,
    );

    let mut form_deprecated = false;
    let mut form_renamed_to_type = false;

    for item in &deprecated_items {
        if item.get("key").map(String::as_str) == Some("form") {
            form_deprecated = true;
            if item.get("renamed_to").map(String::as_str) == Some("type") {
                form_renamed_to_type = true;
            }
        }
    }
    for item in &legacy_items {
        if item.get("key").map(String::as_str) == Some("form")
            && item.get("renamed_to").map(String::as_str) == Some("type")
        {
            form_renamed_to_type = true;
        }
    }

    (form_deprecated, form_renamed_to_type)
}

fn audit_retired_form_prop(
    frame_dir: &Path,
    vault_canon: &Path,
    frames: &[LoadedFrame],
) -> (Vec<YamlDriftIssue>, YamlDriftRetiredFormDetail, usize) {
    let mut issues = Vec::new();
    let mut extra_scanned = 0;

    let all_frame_path = frame_dir.join(",.yaml.frame.all.yaml");
    let mut form_active_in_all = frames
        .iter()
        .any(|row| row.name == "all" && row.keys.iter().any(|k| k == "form"));
    if all_frame_path.is_file() {
        if let Some(raw) = read_utf8_replace(&all_frame_path) {
            let all_txt = raw.replace("\r\n", "\n");
            if FORM_LINE_RE.is_match(&all_txt) {
                form_active_in_all = true;
            }
        }
    }
    if form_active_in_all {
        issues.push(make_issue(
            "yaml_frame_all_retired_form_active",
            "error",
            vault_canon,
            &all_frame_path,
            "retired property 'form' is still active in ,.yaml.frame.all.yaml".to_string(),
        ));
    }

    let dep_path = frame_dir.join(",.yaml.deprecated.vault-props.yaml");
    let mut form_deprecated = false;
    let mut form_renamed_to_type = false;
    if dep_path.is_file() {
        extra_scanned += 1;
        if let Some(raw) = read_utf8_replace(&dep_path) {
            let dep_raw = raw.replace("\r\n", "\n");
            let (fm, dep_body) = split_frontmatter(&dep_raw);
            let body_to_parse = if fm.is_some() {
                dep_body.as_str()
            } else {
                dep_raw.as_str()
            };
            let (dep_flag, ren_flag) = parse_deprecated_vault_props(body_to_parse);
            form_deprecated = dep_flag;
            form_renamed_to_type = ren_flag;
        }
    }

    if !(form_deprecated && form_renamed_to_type) {
        issues.push(make_issue(
            "yaml_deprecated_form_missing",
            "error",
            vault_canon,
            &dep_path,
            "retired 'form' -> 'type' deprecation entry missing in ,.yaml.deprecated.vault-props.yaml"
                .to_string(),
        ));
    }

    (
        issues,
        YamlDriftRetiredFormDetail {
            form_active_in_frame_all: form_active_in_all,
            form_deprecated,
            form_renamed_to_type,
        },
        extra_scanned,
    )
}

type RulePlacementMap = HashMap<(String, String), HashMap<String, String>>;

fn load_rule_placements(frame_dir: &Path) -> (RulePlacementMap, usize) {
    let mut placements = HashMap::new();
    let rule_placement_file = frame_dir.join(",.yaml.rule-placement.yaml");
    if !rule_placement_file.exists() {
        return (placements, 0);
    }
    let Some(raw) = read_utf8_replace(&rule_placement_file) else {
        return (placements, 1);
    };
    let text = raw.replace("\r\n", "\n");
    let (_fm, body) = split_frontmatter(&text);
    let mut current: Option<HashMap<String, String>> = None;

    for line in body.lines() {
        if let Some(item_caps) = PLACEMENT_ITEM_RE.captures(line) {
            if let Some(cur) = current.take() {
                if let (Some(f), Some(k)) = (cur.get("frame"), cur.get("key")) {
                    if !f.is_empty() && !k.is_empty() {
                        placements.insert((f.clone(), k.clone()), cur);
                    }
                }
            }
            let mut next = HashMap::new();
            next.insert("frame".to_string(), clean_scalar(&item_caps[1]));
            current = Some(next);
            continue;
        }
        if let Some(field_caps) = PLACEMENT_FIELD_RE.captures(line) {
            if let Some(ref mut cur) = current {
                cur.insert(field_caps[1].to_string(), clean_scalar(&field_caps[2]));
            }
        }
    }
    if let Some(cur) = current.take() {
        if let (Some(f), Some(k)) = (cur.get("frame"), cur.get("key")) {
            if !f.is_empty() && !k.is_empty() {
                placements.insert((f.clone(), k.clone()), cur);
            }
        }
    }

    (placements, 1)
}

struct FrameCoverageResult {
    issues: Vec<YamlDriftIssue>,
    frame_details: BTreeMap<String, YamlDriftFrameDetail>,
    vault_rule_missing_fields: Vec<String>,
    rule_placements: Vec<YamlDriftFieldRule>,
    extra_scanned: usize,
}

fn audit_frame_rule_coverage(
    vault: &Path,
    vault_canon: &Path,
    frame_dir: &Path,
    frames: &[LoadedFrame],
    paths: &DriftPaths,
) -> FrameCoverageResult {
    let mut issues = Vec::new();
    let mut frame_details = BTreeMap::new();
    let mut placement_rows = Vec::new();
    let (placements, extra_scanned) = load_rule_placements(frame_dir);
    let rule_yaml_dir = vault.join(&paths.ruskill_rel);

    for row in frames {
        let name = &row.name;
        let (coverage, exists) = if name == "all" || name.starts_with("prop.") {
            ("rollup-or-prop".to_string(), true)
        } else {
            let target_name = format!(",.ruskill.yaml.{name}.md");
            let target = rule_yaml_dir.join(&target_name);
            let exists = target.exists();
            let coverage = if exists {
                rel_to_vault(vault_canon, &target)
            } else {
                format!("missing:{target_name}")
            };
            if !exists {
                issues.push(make_issue(
                    "yaml_frame_rule_missing",
                    "warn",
                    vault_canon,
                    &target,
                    format!("no dedicated YAML rule for frame {name}"),
                ));
            }
            (coverage, exists)
        };

        let mut field_rules = Vec::new();
        for key in &row.keys {
            let Some(placement) = placements.get(&(name.clone(), key.clone())) else {
                continue;
            };
            let rule_path_rel = placement.get("rule_path").map(String::as_str).unwrap_or("");
            let rule_path = vault.join(rule_path_rel);
            let rule_exists = rule_path.exists();
            let field_row = YamlDriftFieldRule {
                frame: name.clone(),
                key: key.clone(),
                rule_stem: placement.get("rule_stem").cloned().unwrap_or_default(),
                rule_path: rel_to_vault(vault_canon, &rule_path),
                exists: rule_exists,
            };
            if !rule_exists {
                issues.push(make_issue(
                    "yaml_key_rule_placement_missing",
                    "warn",
                    vault_canon,
                    &rule_path,
                    format!("{name}.{key} placement target missing"),
                ));
            }
            field_rules.push(field_row.clone());
            placement_rows.push(field_row);
        }

        frame_details.insert(
            name.clone(),
            YamlDriftFrameDetail {
                frame: name.clone(),
                path: row.rel_path.clone(),
                keys: row.keys.clone(),
                coverage,
                exists,
                field_rules,
            },
        );
    }

    let vault_rule = rule_yaml_dir.join(",.ruskill.yaml.vault.md");
    let vault_text = if vault_rule.exists() {
        read_utf8_replace(&vault_rule).unwrap_or_default()
    } else {
        String::new()
    };
    let has_vault_frame = frames.iter().any(|row| row.name == "vault");
    let mut missing_vault_fields = Vec::new();
    if has_vault_frame {
        for &key in VAULT_REQUIRED_FROM_FRAME {
            if !contains_ident_token(&vault_text, key) {
                missing_vault_fields.push(key.to_string());
                issues.push(make_issue(
                    "yaml_vault_rule_missing_frame_field",
                    "warn",
                    vault_canon,
                    &vault_rule,
                    key.to_string(),
                ));
            }
        }
    }

    FrameCoverageResult {
        issues,
        frame_details,
        vault_rule_missing_fields: missing_vault_fields,
        rule_placements: placement_rows,
        extra_scanned,
    }
}

fn audit_modularize_file_ids(
    vault: &Path,
    vault_canon: &Path,
    paths: &DriftPaths,
) -> (Vec<YamlDriftIssue>, Vec<String>, bool) {
    let mod_dir = vault.join(&paths.modularize_rel);
    if !mod_dir.exists() {
        return (Vec::new(), Vec::new(), true);
    }
    let md_files = list_glob_dir(&mod_dir, "", ".md");
    let parsed: Vec<(PathBuf, bool)> = md_files
        .par_iter()
        .map(|path| {
            let text = read_utf8_replace(path).unwrap_or_default();
            let (fm, _body) = split_frontmatter(&text);
            let values = parse_frontmatter_values(fm.as_deref());
            let has_id = values
                .get("file_id")
                .is_some_and(FrontmatterValue::is_truthy);
            (path.clone(), has_id)
        })
        .collect();

    let mut issues = Vec::new();
    let mut missing = Vec::new();
    for (path, has_id) in parsed {
        if has_id {
            continue;
        }
        missing.push(rel_to_vault(vault_canon, &path));
        issues.push(make_issue(
            "modularize_file_id_missing",
            "warn",
            vault_canon,
            &path,
            "frontmatter file_id is missing".to_string(),
        ));
    }

    (issues, missing, false)
}

fn audit_heading_numbers(
    vault: &Path,
    vault_canon: &Path,
    paths: &DriftPaths,
) -> (Vec<YamlDriftIssue>, Vec<YamlDriftHeadingFileRow>) {
    let mod_dir = vault.join(&paths.modularize_rel);
    if !mod_dir.exists() {
        return (Vec::new(), Vec::new());
    }
    let md_files = list_glob_dir(&mod_dir, "", ".md");
    let per_file: Vec<(Vec<YamlDriftIssue>, Option<YamlDriftHeadingFileRow>)> = md_files
        .par_iter()
        .map(|path| {
            let raw = read_utf8_replace(path)
                .unwrap_or_default()
                .replace("\r\n", "\n");
            let (_fm, body) = split_frontmatter(&raw);
            let mut fenced = false;
            let mut current_h3: Option<i64> = None;
            let mut last_h3: i64 = -1;
            let mut file_issues = Vec::new();
            let mut file_rows = Vec::new();

            for (idx, line) in body.lines().enumerate() {
                let lineno = idx + 1;
                fenced = in_fence(line, fenced);
                if fenced {
                    continue;
                }
                let Some(caps) = HEADING_NUM_RE.captures(line) else {
                    continue;
                };
                let level = caps[1].len();
                let num_str = &caps[2];
                let parts: Vec<i64> = num_str
                    .split('.')
                    .filter_map(|p| p.parse::<i64>().ok())
                    .collect();
                if parts.is_empty() {
                    continue;
                }
                if level == 3 {
                    let first = parts[0];
                    current_h3 = Some(first);
                    if first != 0 && first != last_h3 + 1 {
                        file_issues.push(make_issue(
                            "heading_h3_sequence_mismatch",
                            "warn",
                            vault_canon,
                            path,
                            format!("line {lineno}: {num_str} after {last_h3}"),
                        ));
                        file_rows.push(YamlDriftHeadingMismatchItem {
                            line: lineno,
                            heading: line.to_string(),
                            problem: "h3-sequence".to_string(),
                        });
                    }
                    last_h3 = first;
                } else if level > 3 {
                    if let Some(ch3) = current_h3 {
                        if parts[0] != ch3 {
                            file_issues.push(make_issue(
                                "heading_child_parent_mismatch",
                                "warn",
                                vault_canon,
                                path,
                                format!("line {lineno}: child {num_str} under h3 {ch3}"),
                            ));
                            file_rows.push(YamlDriftHeadingMismatchItem {
                                line: lineno,
                                heading: line.to_string(),
                                problem: "child-parent".to_string(),
                            });
                        }
                    }
                }
            }

            let row = if file_rows.is_empty() {
                None
            } else {
                let total = file_rows.len();
                file_rows.truncate(50);
                Some(YamlDriftHeadingFileRow {
                    path: rel_to_vault(vault_canon, path),
                    issues: file_rows,
                    count: total,
                })
            };
            (file_issues, row)
        })
        .collect();

    let mut issues = Vec::new();
    let mut rows = Vec::new();
    for (file_issues, row) in per_file {
        issues.extend(file_issues);
        if let Some(r) = row {
            rows.push(r);
        }
    }
    (issues, rows)
}

fn scan_all_markdown_parallel(vault_canon: &Path, paths: &DriftPaths) -> Vec<ScannedMdFile> {
    let md_paths = iter_files_with_logs_skip(vault_canon, ".md", &paths.logs_dir_name);
    let maint_prefix = format!("{}/", paths.maint_rel);
    let ruskill_prefix = format!("{}/", paths.ruskill_rel);
    let skill_prefix = format!("{}/", paths.skill_rel);

    md_paths
        .par_iter()
        .filter_map(|path| {
            let fm = read_frontmatter_only_ignore(path)?;
            let rel_path = match path.strip_prefix(vault_canon) {
                Ok(r) => {
                    let s = normalize_slash(&r.to_string_lossy());
                    if s.is_empty() {
                        ".".to_string()
                    } else {
                        s
                    }
                }
                Err(_) => rel_to_vault(vault_canon, path),
            };

            let file_id_regex = fm
                .as_deref()
                .filter(|s| !s.is_empty())
                .and_then(|fm_str| FILE_ID_RE.captures(fm_str).map(|caps| caps[1].to_string()));

            let in_maintenance = rel_path.starts_with(&maint_prefix);
            let in_ruskill = rel_path.starts_with(&ruskill_prefix);
            let in_skill = rel_path.starts_with(&skill_prefix);

            let mut index_keys = Vec::new();
            let mut fm_file_id = String::new();
            let mut links = Vec::new();
            let mut rule_ids = HashSet::new();
            let mut skill_ids = HashSet::new();

            if in_maintenance || in_ruskill || in_skill {
                let values = parse_frontmatter_values(fm.as_deref());
                if in_maintenance {
                    fm_file_id = values
                        .get("file_id")
                        .map(FrontmatterValue::as_py_str)
                        .unwrap_or_default();

                    let stem = path
                        .file_stem()
                        .map(|s| s.to_string_lossy().into_owned())
                        .unwrap_or_default();
                    let name = path
                        .file_name()
                        .map(|s| s.to_string_lossy().into_owned())
                        .unwrap_or_default();
                    let name_no_md = name.strip_suffix(".md").unwrap_or(&name).to_string();
                    let rel_no_md = rel_path
                        .strip_suffix(".md")
                        .unwrap_or(&rel_path)
                        .to_string();
                    let title = values
                        .get("title")
                        .map(|v| v.as_py_str().trim().to_string())
                        .unwrap_or_default();

                    for k in [stem, name_no_md, rel_no_md, title] {
                        if !k.is_empty() && !index_keys.contains(&k) {
                            index_keys.push(k);
                        }
                    }
                }
                if in_ruskill || in_skill {
                    if let Some(v) = values.get("ids_outlink") {
                        links = extract_wikilinks(v);
                    }
                    if let Some(v) = values.get("rule_id") {
                        rule_ids = extract_ids(v);
                    }
                    if let Some(v) = values.get("skill_id") {
                        skill_ids = extract_ids(v);
                    }
                }
            }

            Some(ScannedMdFile {
                rel_path,
                file_id_regex,
                index_keys,
                fm_file_id,
                in_maintenance,
                in_ruskill,
                in_skill,
                links,
                rule_ids,
                skill_ids,
            })
        })
        .collect()
}

fn evaluate_relation_ids(
    scanned: &[ScannedMdFile],
    paths: &DriftPaths,
) -> (
    Vec<YamlDriftIssue>,
    Vec<YamlDriftRelationFileRow>,
    usize,
    usize,
) {
    let mut existing_ids: HashSet<&str> = HashSet::new();
    let mut md_index: HashMap<&str, MdIndexEntry> = HashMap::new();
    let mut md_indexed_count = 0usize;

    for file in scanned {
        if let Some(ref fid) = file.file_id_regex {
            existing_ids.insert(fid.as_str());
        }
        if file.in_maintenance {
            md_indexed_count += 1;
            for key in &file.index_keys {
                md_index
                    .entry(key.as_str())
                    .or_insert_with(|| MdIndexEntry {
                        rel_path: file.rel_path.clone(),
                        file_id: file.fm_file_id.clone(),
                    });
            }
        }
    }

    let mut issues = Vec::new();
    let mut rows = Vec::new();

    // Matches Python `roots = [RULE_YAML_DIR, SKILL_DIR]` in exact order
    // (including visiting `921-700.ruskill` under both roots as Python does).
    for pass in 0..2 {
        for file in scanned {
            let selected = if pass == 0 {
                file.in_ruskill
            } else {
                file.in_skill
            };
            if !selected || file.links.is_empty() {
                continue;
            }

            let mut file_rows = Vec::new();
            for target in &file.links {
                let normalized_target = target.replace('\\', "/");
                let tail = normalized_target
                    .rsplit('/')
                    .next()
                    .unwrap_or(normalized_target.as_str());
                let clean = tail.strip_suffix(".md").unwrap_or(tail);

                let Some(resolved) = md_index
                    .get(target.as_str())
                    .or_else(|| md_index.get(clean))
                else {
                    continue;
                };
                if resolved.file_id.is_empty() {
                    continue;
                }
                let target_rel = &resolved.rel_path;
                let target_id = &resolved.file_id;

                if target_rel.contains(paths.ruskill_rel.as_str())
                    && !file.rule_ids.contains(target_id)
                {
                    issues.push(YamlDriftIssue {
                        code: "ids_outlink_rule_id_mismatch".to_string(),
                        severity: "warn".to_string(),
                        path: file.rel_path.clone(),
                        detail: format!("{target} resolves to {target_id}, absent from rule_id"),
                    });
                    file_rows.push(YamlDriftRelationMismatchItem {
                        target: target.clone(),
                        expected: target_id.clone(),
                        field: "rule_id".to_string(),
                    });
                }

                if target_rel.contains(paths.skill_rel.as_str())
                    && !file.skill_ids.contains(target_id)
                {
                    issues.push(YamlDriftIssue {
                        code: "ids_outlink_skill_id_mismatch".to_string(),
                        severity: "warn".to_string(),
                        path: file.rel_path.clone(),
                        detail: format!("{target} resolves to {target_id}, absent from skill_id"),
                    });
                    file_rows.push(YamlDriftRelationMismatchItem {
                        target: target.clone(),
                        expected: target_id.clone(),
                        field: "skill_id".to_string(),
                    });
                }
            }

            if !file_rows.is_empty() {
                let total = file_rows.len();
                file_rows.truncate(50);
                rows.push(YamlDriftRelationFileRow {
                    path: file.rel_path.clone(),
                    mismatches: file_rows,
                    count: total,
                });
            }
        }
    }

    (issues, rows, existing_ids.len(), md_indexed_count)
}

fn audit_required_check_py(
    vault_canon: &Path,
    paths: &DriftPaths,
) -> (Vec<YamlDriftIssue>, YamlDriftRequiredCheckDetail, usize) {
    let path = paths.py_tools_dir.join(",.py.yaml.required-check.py");
    let rel_path = rel_to_vault(vault_canon, &path);
    let exists = path.exists();
    let mut issues = Vec::new();

    if !exists {
        issues.push(make_issue(
            "yaml_required_check_missing",
            "warn",
            vault_canon,
            &path,
            "tool is missing".to_string(),
        ));
        return (
            issues,
            YamlDriftRequiredCheckDetail {
                path: rel_path,
                exists: false,
                stale_frame_path: false,
                required: Vec::new(),
                missing_required_from_vault_frame: Vec::new(),
            },
            0,
        );
    }

    let text = read_utf8_replace(&path).unwrap_or_default();
    let stale_frame_path = text.contains(paths.md_dir_name.as_str());
    if stale_frame_path {
        issues.push(make_issue(
            "yaml_required_check_stale_frame_path",
            "warn",
            vault_canon,
            &path,
            format!("mentions retired {} frame path", paths.md_dir_name),
        ));
    }

    let mut required_set: HashSet<String> = HashSet::new();
    if let Some(caps) = REQUIRED_LIST_RE.captures(&text) {
        for tok in QUOTED_TOKEN_RE.captures_iter(&caps[1]) {
            required_set.insert(tok[1].to_string());
        }
    }

    let mut required: Vec<String> = required_set.iter().cloned().collect();
    required.sort();

    let mut missing = Vec::new();
    for &key in VAULT_REQUIRED_FROM_FRAME {
        if !required_set.contains(key) {
            missing.push(key.to_string());
            issues.push(make_issue(
                "yaml_required_check_missing_required_key",
                "warn",
                vault_canon,
                &path,
                key.to_string(),
            ));
        }
    }

    (
        issues,
        YamlDriftRequiredCheckDetail {
            path: rel_path,
            exists: true,
            stale_frame_path,
            required,
            missing_required_from_vault_frame: missing,
        },
        1,
    )
}

/// Execute all read-only audit passes from `,.code-harness.yaml-rule-drift.py`
/// in Rust with parallel file scanning and 100% deterministic parity.
pub fn scan_yaml_rule_drift(vault: &Path, max_relation_ids: usize) -> YamlDriftScanReport {
    let vault_canon = resolve_like_python(vault);
    let paths = DriftPaths::resolve(vault);
    let frame_dir = resolve_frame_dir(vault, &paths);

    let frames = load_frames(&frame_dir, &vault_canon);
    let frames_count = frames.len();

    let (retired_form_issues, retired_form_detail, form_extra) =
        audit_retired_form_prop(&frame_dir, &vault_canon, &frames);

    let coverage = audit_frame_rule_coverage(vault, &vault_canon, &frame_dir, &frames, &paths);

    let (modularize_issues, missing_modularize_file_ids, modularize_retired) =
        audit_modularize_file_ids(vault, &vault_canon, &paths);

    let (heading_issues, heading_mismatches) = audit_heading_numbers(vault, &vault_canon, &paths);

    let scanned_mds = scan_all_markdown_parallel(&vault_canon, &paths);
    let md_total_count = scanned_mds.len();
    let (relation_issues, relation_mismatches, existing_file_ids_count, md_indexed_count) =
        evaluate_relation_ids(&scanned_mds, &paths);

    let (required_check_issues, required_check_detail, req_extra) =
        audit_required_check_py(&vault_canon, &paths);

    // Combine issues in exact Python `run_audit()` order.
    let mut all_issues = Vec::with_capacity(
        retired_form_issues.len()
            + coverage.issues.len()
            + modularize_issues.len()
            + heading_issues.len()
            + relation_issues.len()
            + required_check_issues.len(),
    );
    all_issues.extend(retired_form_issues.iter().cloned());
    all_issues.extend(coverage.issues.iter().cloned());
    all_issues.extend(modularize_issues.iter().cloned());
    all_issues.extend(heading_issues.iter().cloned());
    all_issues.extend(relation_issues.iter().cloned());
    all_issues.extend(required_check_issues.iter().cloned());

    let errors_count = all_issues.iter().filter(|i| i.severity == "error").count();
    let warnings_count = all_issues.iter().filter(|i| i.severity == "warn").count();
    let ok = errors_count == 0;
    let scanned_files =
        md_total_count + frames_count + form_extra + coverage.extra_scanned + req_extra;

    YamlDriftScanReport {
        retired_form_issues,
        retired_form_detail,
        frame_coverage_issues: coverage.issues,
        frame_details: coverage.frame_details,
        vault_rule_missing_fields: coverage.vault_rule_missing_fields,
        rule_placements: coverage.rule_placements,
        modularize_issues,
        missing_modularize_file_ids,
        modularize_retired,
        heading_issues,
        heading_mismatches,
        relation_issues,
        relation_mismatches,
        required_check_issues,
        required_check_detail,
        existing_file_ids_count,
        md_indexed_count,
        frames_count,
        scanned_files,
        max_relation_ids,
        errors_count,
        warnings_count,
        ok,
        all_issues,
    }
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
                "vault_audit_yaml_drift_{tag}_{}_{}",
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

    fn write_fixture(root: &Path, rel: &str, content: &str) {
        let full = root.join(rel);
        if let Some(parent) = full.parent() {
            fs::create_dir_all(parent).expect("create parent dirs");
        }
        fs::write(&full, content).expect("write fixture file");
    }

    #[test]
    fn test_frontmatter_parsing_helpers() {
        let bom_crlf = "\u{feff}---\r\ntitle: \"Sample\"\r\nfile_id: 'abc1234567'\r\ntags:\r\n  - \"a/b\"\r\n  - 'c/d'\r\nempty_list: []\r\n---\r\n### 0. Intro\r\n";
        let (fm, body) = split_frontmatter(bom_crlf);
        assert!(fm.is_some());
        let fm_str = fm.as_deref().unwrap();
        assert!(fm_str.contains("title: \"Sample\""));
        assert_eq!(body, "\n### 0. Intro\n");

        let vals = parse_frontmatter_values(Some(fm_str));
        assert_eq!(
            vals.get("title"),
            Some(&FrontmatterValue::Scalar("Sample".to_string()))
        );
        assert_eq!(
            vals.get("file_id"),
            Some(&FrontmatterValue::Scalar("abc1234567".to_string()))
        );
        assert_eq!(
            vals.get("tags"),
            Some(&FrontmatterValue::List(vec![
                "a/b".to_string(),
                "c/d".to_string()
            ]))
        );
        assert_eq!(
            vals.get("empty_list"),
            Some(&FrontmatterValue::List(vec![]))
        );

        let frame_yaml = "title: \"{title}\"\n{space_block} {info_block}\ntype: {type_block}\n{energy_block}\nmatter: {matter_block}\n";
        let keys = parse_top_level_keys(Some(frame_yaml));
        assert_eq!(keys, vec!["title", "space", "type", "energy", "matter"]);

        assert_eq!(clean_scalar("  \"quoted\"  "), "quoted");
        assert_eq!(clean_scalar("  'single' "), "single");
        assert_eq!(clean_scalar("  'mismatched\" "), "'mismatched\"");

        // Unclosed or empty frontmatter returns None
        let (no_fm, unchanged) = split_frontmatter("---\n---\nbody");
        assert!(no_fm.is_none());
        assert_eq!(unchanged, "---\n---\nbody");
    }

    #[test]
    fn test_retired_form_and_frame_coverage_and_required_check() {
        let td = TempDir::new("retired_and_coverage");
        let v = td.path();
        let yaml_rel = rel_by_id(v, "812bacj472", "");
        let ruskill_rel = rel_by_id(v, "rusk1llfd7", "");
        let py_rel = rel_by_id(v, "jykjezukut", "");
        let md_name = name_by_id(v, "iyhil0zc7n", "");

        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.frame.all.yaml"),
            "---\ntitle:\nform:\ntype:\n---\n",
        );
        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.frame.vault.yaml"),
            "---\ntitle: \"{title}\"\nfile_id: \"{file_id}\"\ncalender: {calender}\ncreated_date: {created_date}\nmodified_date: {modified_date}\ntype: {type_block}\nmatter: {matter_block}\ntags: {tags_block}\nspaced-repetition:\n---\n",
        );
        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.frame.custom.yaml"),
            "---\ntitle:\n---\n",
        );
        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.frame.prop.hide.yaml"),
            "---\ncssclasses:\n---\n",
        );
        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.deprecated.vault-props.yaml"),
            "---\ntitle: dep\n---\ndeprecated_vault_props:\n  # - key: form\n  - key: unbox\n",
        );
        write_fixture(
            v,
            &format!("{yaml_rel}/,.yaml.rule-placement.yaml"),
            &format!(
                "---\ntitle: placements\n---\nrule_placements:\n  - frame: vault\n    key: spaced-repetition\n    rule_stem: \",.ruskill.format.spaced-repetition\"\n    rule_path: \"{ruskill_rel}/,.ruskill.format.spaced-repetition.md\"\n"
            ),
        );
        write_fixture(
            v,
            &format!("{ruskill_rel}/,.ruskill.yaml.vault.md"),
            "---\ntitle: vault\nfile_id: \"vlt1234567\"\n---\nFields: title, file_id, calender, created_date, modified_date, type, tags (no m_a_t_t_e_r here, only my_matter).\n",
        );
        write_fixture(
            v,
            &format!("{py_rel}/,.py.yaml.required-check.py"),
            &format!(
                "# mentions {md_name}\nREQUIRED = ['title', 'file_id', 'calender', 'created_date', 'modified_date', 'type', 'tags']\n"
            ),
        );

        let rep = scan_yaml_rule_drift(v, DEFAULT_MAX_RELATION_IDS);
        assert!(!rep.ok);
        assert_eq!(rep.errors_count, 2);
        assert_eq!(rep.frames_count, 4);

        // Retired form checks
        let form_codes: Vec<&str> = rep
            .retired_form_issues
            .iter()
            .map(|i| i.code.as_str())
            .collect();
        assert_eq!(
            form_codes,
            vec![
                "yaml_frame_all_retired_form_active",
                "yaml_deprecated_form_missing"
            ]
        );
        assert!(rep.retired_form_detail.form_active_in_frame_all);
        assert!(!rep.retired_form_detail.form_deprecated);
        assert!(!rep.retired_form_detail.form_renamed_to_type);

        // Frame coverage: custom rule missing, placement missing, vault rule missing `matter`
        assert_eq!(rep.frame_details["all"].coverage, "rollup-or-prop");
        assert_eq!(rep.frame_details["prop.hide"].coverage, "rollup-or-prop");
        assert!(!rep.frame_details["custom"].exists);
        assert!(rep.frame_details["vault"].exists);
        assert_eq!(rep.vault_rule_missing_fields, vec!["matter"]);

        let cov_tuples: Vec<(&str, &str)> = rep
            .frame_coverage_issues
            .iter()
            .map(|i| (i.code.as_str(), i.detail.as_str()))
            .collect();
        assert_eq!(
            cov_tuples,
            vec![
                (
                    "yaml_frame_rule_missing",
                    "no dedicated YAML rule for frame custom"
                ),
                (
                    "yaml_key_rule_placement_missing",
                    "vault.spaced-repetition placement target missing"
                ),
                ("yaml_vault_rule_missing_frame_field", "matter"),
            ]
        );

        // required-check.py: stale 912-006.md + missing 'matter'
        let req_tuples: Vec<(&str, &str)> = rep
            .required_check_issues
            .iter()
            .map(|i| (i.code.as_str(), i.detail.as_str()))
            .collect();
        assert_eq!(
            req_tuples,
            vec![
                (
                    "yaml_required_check_stale_frame_path",
                    "mentions retired 912-006.md frame path"
                ),
                ("yaml_required_check_missing_required_key", "matter"),
            ]
        );
        assert!(rep.required_check_detail.stale_frame_path);
        assert_eq!(
            rep.required_check_detail.missing_required_from_vault_frame,
            vec!["matter"]
        );
    }

    #[test]
    fn test_heading_numbers_and_modularize_file_ids() {
        let td = TempDir::new("headings_and_mod");
        let v = td.path();
        let ruskill_rel = rel_by_id(v, "rusk1llfd7", "");
        let mod_rel = format!("{ruskill_rel}/999.modularize");

        write_fixture(
            v,
            &format!("{mod_rel}/a_missing_id.md"),
            "---\ntitle: \"Mod A\"\n---\n### 0. Overview\n#### 0.1. Sub\n```md\n### 99. Inside fence ignored\n#### 88.1. Also ignored\n```\n### 2. Jumped\n#### 1.1. Wrong parent\n",
        );
        write_fixture(
            v,
            &format!("{mod_rel}/b_has_id.md"),
            "---\ntitle: \"Mod B\"\nfile_id: \"mod1234567\"\n---\n### 0. Good\n### 1. Next\n#### 1.1. Child\n",
        );

        let rep = scan_yaml_rule_drift(v, DEFAULT_MAX_RELATION_IDS);
        assert!(!rep.modularize_retired);
        assert_eq!(
            rep.missing_modularize_file_ids,
            vec![format!("{mod_rel}/a_missing_id.md")]
        );
        assert_eq!(rep.modularize_issues.len(), 1);
        assert_eq!(rep.modularize_issues[0].code, "modularize_file_id_missing");
        assert_eq!(rep.existing_file_ids_count, 1);

        let heading_tuples: Vec<(&str, &str)> = rep
            .heading_issues
            .iter()
            .map(|i| (i.code.as_str(), i.detail.as_str()))
            .collect();
        // Body starts with `\n`, so `### 0. Overview` is line 2, `### 2. Jumped` is line 8, `#### 1.1. Wrong parent` is line 9.
        assert_eq!(
            heading_tuples,
            vec![
                ("heading_h3_sequence_mismatch", "line 8: 2 after 0"),
                (
                    "heading_child_parent_mismatch",
                    "line 9: child 1.1 under h3 2"
                ),
            ]
        );
        assert_eq!(rep.heading_mismatches.len(), 1);
        assert_eq!(rep.heading_mismatches[0].count, 2);
    }

    #[test]
    fn test_relation_ids_matching_and_overlap() {
        let td = TempDir::new("relation_ids");
        let v = td.path();
        let ruskill_rel = rel_by_id(v, "rusk1llfd7", "");
        let cskill_rel = rel_by_id(v, "jyu0e5spbk", "");
        let caller_rel = format!("{cskill_rel}/,.cskill.caller.md");

        // Target rule note under 921-700.ruskill
        write_fixture(
            v,
            &format!("{ruskill_rel}/,.ruskill.target.md"),
            "---\ntitle: ',.ruskill.target'\nfile_id: \"rul1234567\"\n---\n",
        );
        // Target skill note under 921-000.cskill (not ruskill)
        write_fixture(
            v,
            &format!("{cskill_rel}/,.cskill.helper.md"),
            "---\ntitle: ',.cskill.helper'\nfile_id: \"skl1234567\"\n---\n",
        );
        // Skill note referencing both target rule (missing from rule_id & skill_id) and target skill (present in skill_id)
        write_fixture(
            v,
            &caller_rel,
            "---\ntitle: ',.cskill.caller'\nfile_id: \"cal1234567\"\nrule_id: []\nskill_id:\n  - \"skl1234567\"  # ,.cskill.helper\nids_outlink:\n  - \"[[,.ruskill.target]]\"\n  - \"[[,.cskill.helper#sec|Helper]]\"\n---\n",
        );

        let rep = scan_yaml_rule_drift(v, DEFAULT_MAX_RELATION_IDS);
        assert_eq!(rep.md_indexed_count, 3);
        assert_eq!(rep.existing_file_ids_count, 3);

        let rel_tuples: Vec<(&str, &str, &str)> = rep
            .relation_issues
            .iter()
            .map(|i| (i.code.as_str(), i.path.as_str(), i.detail.as_str()))
            .collect();
        assert_eq!(
            rel_tuples,
            vec![
                (
                    "ids_outlink_rule_id_mismatch",
                    caller_rel.as_str(),
                    ",.ruskill.target resolves to rul1234567, absent from rule_id",
                ),
                (
                    "ids_outlink_skill_id_mismatch",
                    caller_rel.as_str(),
                    ",.ruskill.target resolves to rul1234567, absent from skill_id",
                ),
            ]
        );
    }

    #[test]
    fn test_frame_dir_912_003_fallback() {
        let td = TempDir::new("fallback_003");
        let v = td.path();
        let vein_rel = rel_by_id(v, "ul8cmvivbi", "");
        let legacy_yaml = format!("{vein_rel}/912-003.yaml"); // R-FID-EXEMPT: retired-folder-guard

        write_fixture(
            v,
            &format!("{legacy_yaml}/,.yaml.frame.all.yaml"),
            "---\ntitle:\ntype:\n---\n",
        );
        write_fixture(
            v,
            &format!("{legacy_yaml}/,.yaml.deprecated.vault-props.yaml"),
            "---\ntitle: dep\n---\ndeprecated_vault_props:\n  - key: form\n    renamed_to: type\n",
        );

        let rep = scan_yaml_rule_drift(v, DEFAULT_MAX_RELATION_IDS);
        assert!(rep.ok);
        assert_eq!(rep.frames_count, 1);
        assert!(rep.retired_form_issues.is_empty());
        assert!(rep.retired_form_detail.form_deprecated);
        assert!(rep.retired_form_detail.form_renamed_to_type);
        assert_eq!(
            rep.frame_details["all"].path,
            format!("{legacy_yaml}/,.yaml.frame.all.yaml")
        );
    }

    #[test]
    fn test_head_frontmatter_chunk_boundary_parity() {
        let td = TempDir::new("chunk_boundary");
        let v = td.path();

        // Frontmatter whose closing `\n---` straddles the 4096-byte initial chunk boundary.
        let pad = "a".repeat(4080);
        let content =
            format!("\u{feff}---\r\ntitle: \"{pad}\"\r\nfile_id: \"bnd1234567\"\r\n---\r\nbody");
        let path = v.join("boundary.md");
        fs::write(&path, content.as_bytes()).expect("write boundary fixture");

        let fast_fm = read_frontmatter_only_ignore(&path).expect("read ok");
        let full_fm = split_frontmatter(&read_utf8_ignore(&path).expect("full read")).0;
        assert_eq!(fast_fm, full_fm);
        assert!(fast_fm
            .as_deref()
            .unwrap()
            .contains("file_id: \"bnd1234567\""));

        // Empty frontmatter (`---\n---`) must yield None in both paths.
        let empty_path = v.join("empty.md");
        fs::write(&empty_path, "---\n---\nbody").expect("write empty");
        assert_eq!(read_frontmatter_only_ignore(&empty_path), Some(None));
    }

    #[test]
    fn test_missing_vault_does_not_panic_and_serializes() {
        let missing = Path::new(r"C:\nonexistent_vault_yaml_drift_999999999");
        let rep = scan_yaml_rule_drift(missing, DEFAULT_MAX_RELATION_IDS);
        assert_eq!(rep.scanned_files, 0);
        assert_eq!(rep.frames_count, 0);
        assert!(rep.modularize_retired);
        let json = serde_json::to_string(&rep).expect("serialize report");
        assert!(json.contains("yaml_deprecated_form_missing"));
    }
}
