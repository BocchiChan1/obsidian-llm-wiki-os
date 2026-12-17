use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::borrow::Cow;
use std::collections::{HashMap, HashSet};
use std::fs::{self, File};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use vault_core::folder_id::{dir_by_id, name_by_id, rel_by_id};
use vault_core::{find_vault_root, normalize_slash, split_frontmatter};
use walkdir::WalkDir;

use crate::raw_guard_fp::{is_exempt_rel_dir, is_surface_allowed_file};
use crate::yaml_check::strip_inline_comment;
use crate::RuskillAuditReport;

pub const EXCLUDE_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".trash",
    ".checkpoints",
    ".smart-env",
    "node_modules",
    "__pycache__",
    "410.legacy-archive", // R-FID-EXEMPT: retired-folder-guard
    "webchat-promoted-archive",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "s42-4-fixture",
    "_superseded",
    // Non-vault vendored / worktree dirs (live vault folders resolved via `folder_id`)
    "audit-wt",
    "obsidian-llm-wiki-architecture",
    "obsidian-llm-wiki-os",
];

pub const SCIENCE_PREFIXES: &[&str] = &[
    "natural-science/",
    "formal-science/",
    "applied-science/",
    "social-science/",
];

struct RuskillPaths {
    surface_roots: [String; 5],
    surface_prefixes: [String; 5],
    knowledge_roots: [String; 3],
    vault_prefix: String,
    plan_prefix: String,
    areas_prefix: String,
    resource_prefix: String,
    raw_rel: String,
    raw_prefix: String,
    wiki_rel: String,
    prompt_rel: String,
    prompt_prefix: String,
    py_dir: PathBuf,
    prop_bases_dir: PathBuf,
    workpaper_prefix: String,
    workpaper_name: String,
    outbox_prefix: String,
    outbox_name: String,
    outbox_uni_prefix: String,
    outbox_uni_name: String,
    task_uni_name: String,
    areas_uni_name: String,
    work_uni_name: String,
    occ_prefix: String,
    fiction_prefix: String,
    stock_prefix: String,
    practice_name: String,
    lifestyle_name: String,
    game_name: String,
    data_name: String,
    skill_log_name: String,
}

impl RuskillPaths {
    fn resolve(vault: &Path) -> Self {
        let inbox = rel_by_id(vault, "7axvmt6wzn", "000.Inbox");
        let v100 = rel_by_id(vault, "dttqnjmvhe", "100.Atlas");
        let plan = rel_by_id(vault, "mtaxz5crmo", "200.Docket");
        let areas = rel_by_id(vault, "sybellfmak", "300.Field");
        let resource = rel_by_id(vault, "ibfhlxj8se", "400.Archive");
        let raw_rel = rel_by_id(vault, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let wiki_rel = rel_by_id(vault, "llmwikikb1", "900.maintenance/940.llm-wiki/942.wiki");
        let prompt_rel = rel_by_id(vault, "kcrbjvfrab", "900.maintenance/920.prompt");
        let workpaper_rel = rel_by_id(vault, "9dtpca1c1d", "200.Docket/220.Work/222.Drafts");
        let outbox_rel = rel_by_id(vault, "zxysyas47h", "400.Archive/480.Publish");
        let outbox_uni_rel = rel_by_id(vault, "qlz39uerzy", "");
        let occ_rel = rel_by_id(vault, "p1ofuioaii", "100.Atlas/150.Practice");

        let surface_prefixes = [
            format!("{inbox}/"),
            format!("{v100}/"),
            format!("{plan}/"),
            format!("{areas}/"),
            format!("{resource}/"),
        ];
        let knowledge_roots = [inbox.clone(), v100.clone(), areas.clone()];
        let surface_roots = [
            inbox,
            v100.clone(),
            plan.clone(),
            areas.clone(),
            resource.clone(),
        ];
        Self {
            surface_roots,
            surface_prefixes,
            knowledge_roots,
            vault_prefix: format!("{v100}/"),
            plan_prefix: format!("{plan}/"),
            areas_prefix: format!("{areas}/"),
            resource_prefix: format!("{resource}/"),
            raw_prefix: format!("{raw_rel}/"),
            raw_rel,
            wiki_rel,
            prompt_prefix: format!("{prompt_rel}/"),
            prompt_rel,
            py_dir: dir_by_id(vault, "jykjezukut", ""),
            prop_bases_dir: dir_by_id(vault, "ncunbmn3io", ""),
            workpaper_prefix: format!("{workpaper_rel}/"),
            workpaper_name: name_by_id(vault, "9dtpca1c1d", "222.Drafts"),
            outbox_prefix: format!("{outbox_rel}/"),
            outbox_name: name_by_id(vault, "zxysyas47h", "480.Publish"),
            outbox_uni_prefix: format!("{outbox_uni_rel}/"),
            outbox_uni_name: name_by_id(vault, "qlz39uerzy", "481.Deliverables"),
            task_uni_name: name_by_id(vault, "8eu8aje1jx", "411.Crawls"),
            areas_uni_name: name_by_id(vault, "1zv6ku6sdm", "311.Projects"),
            work_uni_name: name_by_id(vault, "unvwork001", "152.Career"),
            occ_prefix: format!("{occ_rel}/"),
            fiction_prefix: format!("{}/", name_by_id(vault, "6lxskssgdj", "312.Writing")),
            stock_prefix: format!("{}/", name_by_id(vault, "3j8i3c9p", "151-001.engineering")),
            practice_name: name_by_id(vault, "pract321fn", "324.Practice"),
            lifestyle_name: name_by_id(vault, "m7ya9m0kgp", "322.Culture"),
            game_name: name_by_id(vault, "04wq12dbkv", "321.Media"),
            data_name: name_by_id(vault, "8rhnifpzxq", "914.data"),
            skill_log_name: name_by_id(vault, "v3rbn6790m", "921-900.logs"),
        }
    }
}

static FM_KEY_VAL_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$").expect("valid regex"));

static H1_H2_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^#{1,2}\s+\S").expect("valid regex"));

fn is_excluded_dir(name: &str, paths: &RuskillPaths) -> bool {
    name.starts_with('.')
        || name.ends_with(".lance")
        || name == paths.data_name
        || name == paths.skill_log_name
        || name == "921-900.log"
        || name == "921-900.logs"
        || EXCLUDE_DIRS.contains(&name)
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_strip_fenced_code`.
pub(crate) fn strip_fenced_code(body: &str) -> String {
    let mut out: Vec<&str> = Vec::new();
    let mut fence: Option<&str> = None;

    for ln in body.lines() {
        let s = ln.trim_start();
        if s.starts_with("```") || s.starts_with("~~~") {
            let mark = if s.starts_with("```") { "```" } else { "~~~" };
            match fence {
                None => fence = Some(mark),
                Some(active) if active == mark => fence = None,
                Some(_) => {}
            }
            continue;
        }
        if fence.is_none() {
            out.push(ln);
        }
    }
    out.join("\n")
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_is_double_quoted`.
pub(crate) fn is_double_quoted(raw_value: &str) -> bool {
    let value = strip_inline_comment(raw_value);
    let Some(inner) = value.strip_prefix('"').and_then(|s| s.strip_suffix('"')) else {
        return false;
    };
    let escaped = inner.replace("\\\"", "");
    !escaped.contains('"') && !inner.ends_with('\\')
}

fn match_yaml_key_line<'a>(trimmed_line: &'a str, key: &str) -> Option<&'a str> {
    let rest = trimmed_line.strip_prefix(key)?;
    let rest = rest.trim_start();
    let after_colon = rest.strip_prefix(':')?;
    Some(after_colon.trim())
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_extract_fm_values`.
pub(crate) fn extract_fm_values(fm: &str, key: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    let lines: Vec<&str> = fm.lines().collect();
    let mut idx = 0;

    while idx < lines.len() {
        let s = lines[idx].trim();
        let Some(raw_rhs) = match_yaml_key_line(s, key) else {
            idx += 1;
            continue;
        };
        let val = strip_inline_comment(raw_rhs);
        if val.is_empty() {
            let mut j = idx + 1;
            while j < lines.len() {
                let sj = lines[j].trim();
                if sj.is_empty() || sj.starts_with('#') {
                    j += 1;
                    continue;
                }
                if let Some(after_dash) = sj.strip_prefix('-') {
                    let iv = strip_inline_comment(after_dash.trim())
                        .trim_matches(|c| c == '"' || c == '\'');
                    if !iv.is_empty() {
                        out.push(iv.to_string());
                    }
                    j += 1;
                } else {
                    break;
                }
            }
            idx = j;
            continue;
        }

        if let Some(inner) = val.strip_prefix('[').and_then(|x| x.strip_suffix(']')) {
            for part in inner.split(',') {
                let pv = part.trim().trim_matches(|c| c == '"' || c == '\'');
                if !pv.is_empty() {
                    out.push(pv.to_string());
                }
            }
        } else {
            let sv = val.trim_matches(|c| c == '"' || c == '\'');
            if !sv.is_empty() {
                out.push(sv.to_string());
            }
        }
        idx += 1;
    }

    out
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_is_surface_leak_exempt`,
/// exempting all 5 canonical v3.1 `RAW_EXEMPT_PREFIXES` (case-insensitive) alongside legacy fallbacks.
fn is_surface_leak_exempt(rel_path: &str, paths: &RuskillPaths) -> bool {
    let norm = rel_path.replace('\\', "/");
    let norm = norm.trim_matches('/');
    let norm_low = norm.to_ascii_lowercase();
    let plan_low = paths.plan_prefix.to_ascii_lowercase();
    let wp_low = paths.workpaper_name.to_ascii_lowercase();
    if (norm_low.starts_with(plan_low.as_str())
        || norm_low.starts_with("200.docket/")
        || norm_low.starts_with("200.plan/"))
        && norm_low
            .split('/')
            .any(|seg| seg == wp_low || seg == "222.drafts" || seg == "221.workpaper")
    {
        return true;
    }
    let legacy_arch_low = format!(
        "{}410.legacy-archive/",
        paths.resource_prefix.to_ascii_lowercase()
    ); // R-FID-EXEMPT: retired-folder-guard
    let outbox_low = paths.outbox_prefix.to_ascii_lowercase();
    if norm_low.starts_with(legacy_arch_low.as_str())
        || norm_low.starts_with(outbox_low.as_str())
        || norm_low.starts_with("400.archive/480.publish/")
        || norm_low.starts_with("400.resource/480.outbox/")
    {
        return true;
    }
    // Sync all 5 canonical v3.1 RAW_EXEMPT_PREFIXES (221.Mats, 222.Drafts, 223.Deliverables,
    // 411.Crawls, 482.Github) plus 500.Hub & legacy fallbacks (case-insensitive).
    if is_exempt_rel_dir(norm) {
        return true;
    }
    if let Some((parent_dir, _)) = norm.rsplit_once('/') {
        if is_exempt_rel_dir(parent_dir) {
            return true;
        }
    }
    false
}

struct FileAuditResult {
    deprecated_keys: Vec<String>,
    retired_tags: Vec<String>,
    unquoted: Vec<String>,
    h1_h2: Option<String>,
    surface_leak: Option<String>,
    file_id: Option<(String, String)>,
}

fn scan_frontmatter_rows(
    fm: &str,
    rel_path: &str,
    deprecated_keys: &mut Vec<String>,
    unquoted: &mut Vec<String>,
) {
    let rows: Vec<&str> = fm
        .lines()
        .map(str::trim)
        .filter(|row| !row.is_empty() && !row.starts_with('#'))
        .collect();

    let mut i = 0;
    while i < rows.len() {
        let line = rows[i];
        let Some(caps) = FM_KEY_VAL_RE.captures(line) else {
            if let Some(after_dash) = line.strip_prefix('-') {
                if !is_double_quoted(after_dash.trim()) {
                    unquoted.push(format!(
                        "{rel_path}: list item not in double quotes: {line}"
                    ));
                }
            }
            i += 1;
            continue;
        };

        let key = &caps[1];
        let raw_val = caps[2].trim();
        let val = strip_inline_comment(raw_val);

        if key == "form" {
            deprecated_keys.push(format!(
                "{rel_path}: deprecated YAML key 'form' (use 'type')"
            ));
        } else if key == "info" {
            deprecated_keys.push(format!(
                "{rel_path}: deprecated YAML key 'info' (use 'type')"
            ));
        }

        if val.is_empty() {
            let mut j = i + 1;
            let mut items: Vec<&str> = Vec::new();
            while j < rows.len() && rows[j].starts_with('-') {
                items.push(rows[j]);
                j += 1;
            }
            if !items.is_empty() {
                for item in items {
                    let after_dash = item.strip_prefix('-').unwrap_or(item);
                    if !is_double_quoted(after_dash.trim()) {
                        unquoted.push(format!(
                            "{rel_path}: list item not in double quotes: {item}"
                        ));
                    }
                }
                if key == "spaced-repetition" {
                    deprecated_keys.push(format!(
                        "{rel_path}: deprecated key 'spaced-repetition' still has a value"
                    ));
                }
                i = j;
                continue;
            }
            i += 1;
            continue;
        }

        let is_empty_marker = matches!(val, "[]" | "[ ]" | "\"\"" | "''");
        if !is_empty_marker && key == "file_id" && !is_double_quoted(val) {
            unquoted.push(format!("{rel_path}: file_id not in double quotes"));
        }
        if key == "spaced-repetition" && !is_empty_marker {
            deprecated_keys.push(format!(
                "{rel_path}: deprecated key 'spaced-repetition' still has a value"
            ));
        }

        i += 1;
    }
}

fn audit_single_file(full_path: &Path, rel_path: &str, paths: &RuskillPaths) -> FileAuditResult {
    let mut deprecated_keys = Vec::new();
    let mut retired_tags = Vec::new();
    let mut unquoted = Vec::new();
    let mut h1_h2 = None;
    let mut surface_leak = None;
    let mut file_id = None;

    let file_name = full_path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let parent_name = full_path
        .parent()
        .and_then(|p| p.file_name())
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let parent_rel_dir = rel_path.rsplit_once('/').map(|(p, _)| p).unwrap_or("");

    // 1. Surface leak check
    if paths
        .surface_prefixes
        .iter()
        .any(|root| rel_path.starts_with(root.as_str()))
        && !is_surface_leak_exempt(rel_path, paths)
        && !is_exempt_rel_dir(parent_rel_dir)
        && !is_surface_allowed_file(&parent_name, &file_name)
    {
        surface_leak = Some(rel_path.to_string());
    }

    let Ok(bytes) = fs::read(full_path) else {
        return FileAuditResult {
            deprecated_keys,
            retired_tags,
            unquoted,
            h1_h2,
            surface_leak,
            file_id,
        };
    };
    let text = String::from_utf8_lossy(&bytes);
    let (fm, body) = split_frontmatter(&text);

    let logical_rel = rel_path
        .strip_prefix(paths.raw_prefix.as_str())
        .unwrap_or(rel_path);

    if !fm.is_empty() {
        // 2 & 3. Deprecated keys & unquoted issues
        scan_frontmatter_rows(fm, rel_path, &mut deprecated_keys, &mut unquoted);

        // 4. Duplicate file_id candidate
        let fids = extract_fm_values(fm, "file_id");
        if let Some(fid) = fids.into_iter().next() {
            file_id = Some((fid, rel_path.to_string()));
        }

        // 5. Retired tags (filmo / filmo/* and university science tags)
        let tags = extract_fm_values(fm, "tags");
        let is_prompt = rel_path.starts_with(paths.prompt_prefix.as_str());
        if !is_prompt {
            for tg in &tags {
                let low = tg.trim_start_matches('#').to_lowercase();
                if low == "filmo" || low.starts_with("filmo/") {
                    retired_tags.push(format!("{rel_path}: retired filmo tag '{tg}'"));
                    break;
                }
            }
        }

        let is_uni = logical_rel.contains(paths.task_uni_name.as_str())
            || logical_rel.contains(paths.outbox_uni_name.as_str())
            || logical_rel.contains(paths.areas_uni_name.as_str())
            || logical_rel.contains(paths.work_uni_name.as_str())
            || file_name.starts_with(",university")
            || fm.contains("filmo/university");
        if is_uni {
            for tg in &tags {
                let low = tg.trim_start_matches('#').to_lowercase();
                if SCIENCE_PREFIXES.iter().any(|sp| low.starts_with(sp)) {
                    retired_tags.push(format!(
                        "{rel_path}: forbidden science tag in university note '{tg}'"
                    ));
                    break;
                }
            }
        }
    }

    // 6. H1 / H2 headings outside fenced code blocks in `,` vault notes (excluding `,.` system notes)
    let is_comma_vault_note = file_name.starts_with(',')
        && !file_name.starts_with(",.")
        && !file_name.ends_with(".excalidraw.md");
    let is_oa_loc = logical_rel.contains(paths.fiction_prefix.as_str())
        && format!("/{logical_rel}").contains("/OA/")
        && file_name.ends_with(".location.md");
    let is_stock_rt = logical_rel.contains(paths.stock_prefix.as_str())
        && (file_name == "live-dashboard.latest.md"
            || logical_rel.contains("/outcomes/")
            || logical_rel.contains("/ledger/")
            || logical_rel.contains("/logs/"));
    let is_novel_os = format!("/{logical_rel}").contains("/_studio-projects/");

    if is_comma_vault_note && !is_oa_loc && !is_stock_rt && !is_novel_os {
        let nofence = strip_fenced_code(body);
        for bl in nofence.lines() {
            if H1_H2_RE.is_match(bl) {
                h1_h2 = Some(rel_path.to_string());
                break;
            }
        }
    }

    FileAuditResult {
        deprecated_keys,
        retired_tags,
        unquoted,
        h1_h2,
        surface_leak,
        file_id,
    }
}

/// Fast Rayon-parallel vault audit for ruskill compliance.
pub fn audit_ruskill_fast(vault: &Path, limit: usize) -> RuskillAuditReport {
    if !vault.is_dir() {
        return RuskillAuditReport::default();
    }
    let paths = RuskillPaths::resolve(vault);

    let md_files: Vec<(PathBuf, String)> = WalkDir::new(vault)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                let name = e.file_name().to_string_lossy();
                return !is_excluded_dir(&name, &paths);
            }
            true
        })
        .flatten()
        .filter_map(|entry| {
            if !entry.file_type().is_file() {
                return None;
            }
            let name = entry.file_name().to_string_lossy();
            if !name.ends_with(".md") {
                return None;
            }
            let path = entry.into_path();
            let rel = path
                .strip_prefix(vault)
                .ok()
                .map(|r| normalize_slash(&r.to_string_lossy()))?;
            Some((path, rel))
        })
        .collect();

    let scanned_files = md_files.len();

    let results: Vec<FileAuditResult> = md_files
        .par_iter()
        .map(|(path, rel)| audit_single_file(path, rel, &paths))
        .collect();

    let mut deprecated_key_hits: Vec<String> = Vec::new();
    let mut retired_tag_hits: Vec<String> = Vec::new();
    let mut unquoted_issues: Vec<String> = Vec::new();
    let mut h1_h2_hits: Vec<String> = Vec::new();
    let mut surface_leak_hits: Vec<String> = Vec::new();
    let mut fid_groups: HashMap<String, Vec<String>> = HashMap::new();

    for res in results {
        deprecated_key_hits.extend(res.deprecated_keys);
        retired_tag_hits.extend(res.retired_tags);
        unquoted_issues.extend(res.unquoted);
        if let Some(h) = res.h1_h2 {
            h1_h2_hits.push(h);
        }
        if let Some(s) = res.surface_leak {
            surface_leak_hits.push(s);
        }
        if let Some((fid, rel)) = res.file_id {
            fid_groups.entry(fid).or_default().push(rel);
        }
    }

    let mut duplicate_file_ids: HashMap<String, Vec<String>> = HashMap::new();
    for (fid, mut paths) in fid_groups {
        if paths.len() > 1 {
            paths.sort();
            duplicate_file_ids.insert(fid, paths);
        }
    }

    deprecated_key_hits.sort();
    retired_tag_hits.sort();
    unquoted_issues.sort();
    h1_h2_hits.sort();
    surface_leak_hits.sort();

    let total_issues = deprecated_key_hits.len()
        + retired_tag_hits.len()
        + unquoted_issues.len()
        + h1_h2_hits.len()
        + surface_leak_hits.len()
        + duplicate_file_ids.len();

    if limit > 0 {
        deprecated_key_hits.truncate(limit);
        retired_tag_hits.truncate(limit);
        unquoted_issues.truncate(limit);
        h1_h2_hits.truncate(limit);
        surface_leak_hits.truncate(limit);
    }

    RuskillAuditReport {
        scanned_files,
        total_issues,
        deprecated_key_hits,
        retired_tag_hits,
        unquoted_issues,
        h1_h2_hits,
        surface_leak_hits,
        duplicate_file_ids,
    }
}

// ============================================================================
// Full-Parity Accelerators for `,.py.audit.ruskill-and-py-tools.py`
// ============================================================================

/// Exact `EXCLUDE_DIRS` from `,.py.audit.ruskill-and-py-tools.py`.
const PY_EXCLUDE_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".trash",
    ".checkpoints",
    ".smart-env",
    "node_modules",
    "__pycache__",
    "410.legacy-archive", // R-FID-EXEMPT: retired-folder-guard
    "webchat-promoted-archive",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "s42-4-fixture",
    "_superseded",
];

const PROHIBITED_EMPTY_LIST_KEYS: &[&str] = &[
    "type",
    "category",
    "target",
    "space",
    "personality",
    "matter",
    "energy",
    "method",
    "form",
];

const POLLUTED_WEBCHAT_KEYS: &[&str] = &["site:", "conversation_id:", "message_count:"];

const PY_TOOLS_EXCLUDED_SCRIPTS: &[&str] = &[
    ",.py.graph.color-and-map.py",
    ",.py.setting.graph.colors.py",
];

const CANONICAL_BASE_ORDER_STD: &[&str] = &[
    "file.name",
    "aliases",
    "tags",
    "type",
    "created_date",
    "modified_date",
];

const CANONICAL_BASE_SIZE_STD: &[(&str, i64)] = &[
    ("file.name", 300),
    ("note.aliases", 145),
    ("note.tags", 228),
    ("note.type", 84),
    ("note.created_date", 134),
    ("note.modified_date", 127),
];

const CANONICAL_BASE_ORDER_SURF: &[&str] = &[
    "file.name",
    "personality",
    "target",
    "space",
    "matter",
    "energy",
    "method",
    "type",
    "modified_date",
    "created_date",
];

const CANONICAL_BASE_SIZE_SURF: &[(&str, i64)] = &[
    ("file.name", 340),
    ("note.personality", 130),
    ("note.target", 135),
    ("note.space", 110),
    ("note.matter", 210),
    ("note.energy", 115),
    ("note.method", 105),
    ("note.type", 80),
    ("note.modified_date", 134),
    ("note.created_date", 127),
];

const RETIRED_BASE_COLUMNS: &[&str] = &[
    "info",
    "form",
    "category",
    "filmo",
    "note.info",
    "note.form",
    "note.category",
    "note.filmo",
];

static H6_PLUS_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^#{6,}\s+\S").expect("valid regex"));

static FOOTNOTE_SYNTAX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\[\^\d+\]").expect("valid regex"));

static WEBCHAT_DUMP_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r"(?i)상세\s*대화\s*기록|GUARDIAN\s*무손실\s*보존|대화\s*개요\s*및\s*출처\s*안내|대화\s*원문\s*보강",
    )
    .expect("valid regex")
});

static REAL_TURN_HEADER_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r"(?mi)^#{2,5}\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:user|assistant|human|chatgpt|claude|gemini|grok)(?:\s*[·:|—-]|\s+\d{4}-\d{2}-\d{2}|\s*$)",
    )
    .expect("valid regex")
});

/// Result of `audit_py_tools_adoption`, matching `,.py.audit.ruskill-and-py-tools.py::audit_py_tools_adoption`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct PyToolsAdoptionReport {
    pub checked: usize,
    pub compliant: Vec<String>,
    pub bypassing: Vec<String>,
}

/// Violation entry for a single `.base` file.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BaseViolation {
    pub path: String,
    pub issues: Vec<String>,
}

/// Result of `audit_base_files_fast`, matching `,.py.audit.ruskill-and-py-tools.py::audit_base_files`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct BaseAuditReport {
    pub checked: usize,
    pub violations: Vec<BaseViolation>,
}

/// Pre-extracted metadata and deterministic rule flags for one checked `.md` file across the 4 audit zones.
///
/// All zone/category-gated flags (`has_unbox_key`, `has_polluted_webchat_keys`, `has_science_tag_in_uni`,
/// `missing_uni_parent_tag`, `has_legacy_occ_skill_tag`, `has_prohibited_heading_100_300`,
/// `has_footnote_syntax_100_300`, `has_webchat_dump_body`, `has_legacy_practice_tag`, `has_legacy_lifestyle_tag`,
/// `has_hobby_game_tag`, `has_surface_leak`) apply the exact guard conditions of
/// `,.py.audit.ruskill-and-py-tools.py::audit_ruskill_compliance()`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RuskillZoneEntry {
    pub rel_path: String,
    pub logical_rel: String,
    pub file_name: String,
    pub stem: String,
    pub zone: String,
    pub is_plain_meta: bool,
    pub is_folder_note: bool,
    pub is_struct_note: bool,
    pub is_knowledge: bool,
    pub is_uni: bool,
    pub read_ok: bool,
    pub has_frontmatter: bool,
    pub malformed_frontmatter: bool,
    pub yaml_issues: Vec<String>,
    pub file_ids: Vec<String>,
    pub raw_source_ids: Vec<String>,
    pub categories: Vec<String>,
    pub personalities: Vec<String>,
    pub types: Vec<String>,
    pub tags: Vec<String>,
    pub has_webchat_promoted_tag: bool,
    pub has_polluted_webchat_keys: Vec<String>,
    pub has_unbox_key: bool,
    pub has_science_tag_in_uni: Option<String>,
    pub missing_uni_parent_tag: bool,
    pub has_legacy_occ_skill_tag: Vec<String>,
    pub has_prohibited_heading_100_300: bool,
    pub has_footnote_syntax_100_300: bool,
    pub has_webchat_dump_body: bool,
    pub has_legacy_practice_tag: bool,
    pub has_legacy_lifestyle_tag: bool,
    pub has_hobby_game_tag: bool,
    pub has_surface_leak: bool,
}

/// Full 4-zone pre-scan output for zero-I/O Python parity in `,.py.audit.ruskill-and-py-tools.py`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RuskillZoneScanResult {
    pub raw_files_scanned: usize,
    pub wiki_files_scanned: usize,
    pub total_checked_md: usize,
    pub entries: Vec<RuskillZoneEntry>,
}

fn is_py_excluded_dir(name: &str) -> bool {
    name.starts_with('.') || PY_EXCLUDE_DIRS.contains(&name)
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_yaml_tag_label`.
fn yaml_tag_label(line: &str) -> &str {
    let mut text = line.trim();
    if let Some(rest) = text.strip_prefix('-') {
        text = strip_inline_comment(rest.trim());
    }
    if let Some(inner) = text.strip_prefix('"').and_then(|s| s.strip_suffix('"')) {
        text = inner;
    }
    text
}

/// Exact zero-regex equivalent of `^([A-Za-z0-9_-]+)\s*:\s*(.*)$`.
fn split_fm_key_val(line: &str) -> Option<(&str, &str)> {
    let bytes = line.as_bytes();
    let mut k_end = 0usize;
    while k_end < bytes.len()
        && (bytes[k_end].is_ascii_alphanumeric() || bytes[k_end] == b'_' || bytes[k_end] == b'-')
    {
        k_end += 1;
    }
    if k_end == 0 {
        return None;
    }
    let rest = line[k_end..].trim_start();
    let after_colon = rest.strip_prefix(':')?;
    Some((&line[..k_end], after_colon.trim()))
}

/// Fast single-pass `extract_fm_values` operating on pre-trimmed frontmatter lines.
fn extract_fm_values_from_trimmed_lines(lines: &[&str], key: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    let mut idx = 0;

    while idx < lines.len() {
        let s = lines[idx];
        let Some(raw_rhs) = match_yaml_key_line(s, key) else {
            idx += 1;
            continue;
        };
        let val = strip_inline_comment(raw_rhs);
        if val.is_empty() {
            let mut j = idx + 1;
            while j < lines.len() {
                let sj = lines[j];
                if sj.is_empty() || sj.starts_with('#') {
                    j += 1;
                    continue;
                }
                if let Some(after_dash) = sj.strip_prefix('-') {
                    let iv = strip_inline_comment(after_dash.trim())
                        .trim_matches(|c| c == '"' || c == '\'');
                    if !iv.is_empty() {
                        out.push(iv.to_string());
                    }
                    j += 1;
                } else {
                    break;
                }
            }
            idx = j;
            continue;
        }

        if let Some(inner) = val.strip_prefix('[').and_then(|x| x.strip_suffix(']')) {
            for part in inner.split(',') {
                let pv = part.trim().trim_matches(|c| c == '"' || c == '\'');
                if !pv.is_empty() {
                    out.push(pv.to_string());
                }
            }
        } else {
            let sv = val.trim_matches(|c| c == '"' || c == '\'');
            if !sv.is_empty() {
                out.push(sv.to_string());
            }
        }
        idx += 1;
    }

    out
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::yaml_frontmatter_issues`.
pub fn yaml_frontmatter_issues(fm: &str) -> Vec<String> {
    let mut issues: Vec<String> = Vec::new();
    let rows: Vec<&str> = fm
        .lines()
        .map(str::trim)
        .filter(|row| !row.is_empty() && !row.starts_with('#'))
        .collect();

    let mut i = 0;
    while i < rows.len() {
        let line = rows[i];
        let Some((key, raw_val)) = split_fm_key_val(line) else {
            if let Some(after_dash) = line.strip_prefix('-') {
                if !is_double_quoted(after_dash.trim()) {
                    issues.push(format!("list item not in double quotes: {line}"));
                }
            }
            i += 1;
            continue;
        };

        let val = strip_inline_comment(raw_val);

        if key == "form" {
            issues.push("deprecated YAML key 'form' (use 'type')".to_string());
        } else if key == "info" {
            issues.push("deprecated YAML key 'info' (use 'type')".to_string());
        }

        if val.is_empty() {
            let mut j = i + 1;
            let mut items: Vec<&str> = Vec::new();
            while j < rows.len() && rows[j].starts_with('-') {
                items.push(rows[j]);
                j += 1;
            }
            if !items.is_empty() {
                for item in items {
                    let after_dash = item.strip_prefix('-').unwrap_or(item);
                    if !is_double_quoted(after_dash.trim()) {
                        issues.push(format!("list item not in double quotes: {item}"));
                    }
                }
                if key == "spaced-repetition" {
                    issues.push("deprecated key 'spaced-repetition' still has a value".to_string());
                }
                i = j;
                continue;
            }
            issues.push(format!("empty YAML key '{key}'"));
            i += 1;
            continue;
        }

        let is_empty_marker = matches!(val, "[]" | "[ ]" | "\"\"" | "''");
        if is_empty_marker {
            if PROHIBITED_EMPTY_LIST_KEYS.contains(&key) && matches!(val, "[]" | "[ ]") {
                issues.push(format!(
                    "prohibited empty list key '{key}: []' (omit key when empty)"
                ));
            } else {
                issues.push(format!("empty YAML key '{key}'"));
            }
        } else if key == "file_id" && !is_double_quoted(val) {
            issues.push("file_id not in double quotes".to_string());
        }

        if key == "spaced-repetition" && !is_empty_marker {
            issues.push("deprecated key 'spaced-repetition' still has a value".to_string());
        }

        i += 1;
    }

    issues
}

/// Deterministic Rayon-parallel pre-order directory walker matching Python `os.walk` + `sorted(files)` with `PY_EXCLUDE_DIRS`.
fn walk_dir_sorted_ext(
    dir: &Path,
    ext: &str,
    skip_files_in_dir_names: &[&str],
    out: &mut Vec<PathBuf>,
) {
    let Ok(read_dir) = fs::read_dir(dir) else {
        return;
    };
    let skip_here = !skip_files_in_dir_names.is_empty()
        && dir.file_name().is_some_and(|n| {
            let ns = n.to_string_lossy();
            skip_files_in_dir_names.iter().any(|&s| ns == s)
        });

    let mut subdirs: Vec<(String, PathBuf)> = Vec::new();
    let mut files: Vec<(String, PathBuf)> = Vec::new();

    for entry in read_dir.flatten() {
        let path = entry.path();
        let name = entry.file_name().to_string_lossy().into_owned();
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        if ft.is_dir() {
            if !is_py_excluded_dir(&name) {
                subdirs.push((name, path));
            }
        } else if !skip_here
            && name.ends_with(ext)
            && (ft.is_file() || (ft.is_symlink() && path.is_file()))
        {
            files.push((name, path));
        }
    }

    files.sort_by(|a, b| a.0.cmp(&b.0));
    for (_, fp) in files {
        out.push(fp);
    }

    subdirs.sort_by(|a, b| a.0.cmp(&b.0));
    if subdirs.len() > 1 {
        let child_vecs: Vec<Vec<PathBuf>> = subdirs
            .par_iter()
            .map(|(_, sd)| {
                let mut sub_out = Vec::new();
                walk_dir_sorted_ext(sd, ext, skip_files_in_dir_names, &mut sub_out);
                sub_out
            })
            .collect();
        for sub in child_vecs {
            out.extend(sub);
        }
    } else if let Some((_, sd)) = subdirs.into_iter().next() {
        walk_dir_sorted_ext(&sd, ext, skip_files_in_dir_names, out);
    }
}

/// High-speed parallel port of `,.py.audit.ruskill-and-py-tools.py::audit_py_tools_adoption`.
pub fn audit_py_tools_adoption(vault: &Path) -> PyToolsAdoptionReport {
    let paths = RuskillPaths::resolve(vault);
    let code_dir = &paths.py_dir;
    if !code_dir.is_dir() {
        return PyToolsAdoptionReport::default();
    }

    let Ok(read_dir) = fs::read_dir(code_dir) else {
        return PyToolsAdoptionReport::default();
    };

    let mut py_files: Vec<(String, PathBuf)> = read_dir
        .flatten()
        .filter_map(|entry| {
            let name = entry.file_name().to_string_lossy().into_owned();
            if !name.ends_with(".py") {
                return None;
            }
            let path = entry.path();
            if path.is_file() {
                Some((name, path))
            } else {
                None
            }
        })
        .collect();

    py_files.sort_by(|a, b| a.0.cmp(&b.0));
    let checked = py_files.len();

    enum AdoptionStatus {
        Ignored,
        Compliant(String),
        Bypassing(String),
    }

    let vault_root_name = paths.surface_roots[1].as_str();
    let statuses: Vec<AdoptionStatus> = py_files
        .par_iter()
        .map(|(name, path)| {
            if PY_TOOLS_EXCLUDED_SCRIPTS.contains(&name.as_str()) {
                return AdoptionStatus::Ignored;
            }
            let Ok(bytes) = fs::read(path) else {
                return AdoptionStatus::Ignored;
            };
            let text = String::from_utf8_lossy(&bytes);
            if text.contains(vault_root_name)
                && (text.contains("write_text") || text.contains("open("))
            {
                if text.contains("gen_vault_note_from_title")
                    || text.contains("gen_file")
                    || text.contains("load_frame")
                {
                    AdoptionStatus::Compliant(name.clone())
                } else {
                    AdoptionStatus::Bypassing(name.clone())
                }
            } else {
                AdoptionStatus::Ignored
            }
        })
        .collect();

    let mut compliant: Vec<String> = Vec::new();
    let mut bypassing: Vec<String> = Vec::new();
    for st in statuses {
        match st {
            AdoptionStatus::Compliant(n) => compliant.push(n),
            AdoptionStatus::Bypassing(n) => bypassing.push(n),
            AdoptionStatus::Ignored => {}
        }
    }

    compliant.sort();
    bypassing.sort();

    PyToolsAdoptionReport {
        checked,
        compliant,
        bypassing,
    }
}

// ----------------------------------------------------------------------------
// `.base` YAML Parser and Parallel Audit (`audit_base_files_fast`)
// ----------------------------------------------------------------------------

#[derive(Debug, Default)]
struct ParsedBaseView {
    is_mapping: bool,
    view_type: Option<String>,
    name: Option<String>,
    order: Option<Vec<String>>,
    column_size: Option<HashMap<String, Option<i64>>>,
}

fn line_indent(line: &str) -> usize {
    line.bytes().take_while(|&b| b == b' ').count()
}

/// Strip YAML inline `#` comment (only outside quotes and when `#` is at start or preceded by whitespace).
fn strip_yaml_inline_comment(s: &str) -> &str {
    let bytes = s.as_bytes();
    let mut in_dq = false;
    let mut in_sq = false;
    let mut esc = false;
    for (idx, &b) in bytes.iter().enumerate() {
        if esc {
            esc = false;
            continue;
        }
        if in_dq {
            if b == b'\\' {
                esc = true;
            } else if b == b'"' {
                in_dq = false;
            }
            continue;
        }
        if in_sq {
            if b == b'\'' {
                in_sq = false;
            }
            continue;
        }
        match b {
            b'"' => in_dq = true,
            b'\'' => in_sq = true,
            b'#' if idx == 0 || bytes[idx - 1] == b' ' || bytes[idx - 1] == b'\t' => {
                return s[..idx].trim_end();
            }
            _ => {}
        }
    }
    s.trim_end()
}

/// Split a YAML mapping `key: value` line outside quotes where `:` is followed by whitespace or EOL.
fn split_yaml_mapping_kv(trimmed: &str) -> Option<(&str, &str)> {
    let bytes = trimmed.as_bytes();
    let mut in_dq = false;
    let mut in_sq = false;
    let mut esc = false;
    for (idx, &b) in bytes.iter().enumerate() {
        if esc {
            esc = false;
            continue;
        }
        if in_dq {
            if b == b'\\' {
                esc = true;
            } else if b == b'"' {
                in_dq = false;
            }
            continue;
        }
        if in_sq {
            if b == b'\'' {
                in_sq = false;
            }
            continue;
        }
        match b {
            b'"' => in_dq = true,
            b'\'' => in_sq = true,
            b':' if idx + 1 == bytes.len() || bytes[idx + 1] == b' ' || bytes[idx + 1] == b'\t' => {
                let key = trimmed[..idx].trim();
                let val = trimmed[idx + 1..].trim();
                return Some((key, val));
            }
            _ => {}
        }
    }
    None
}

fn parse_yaml_scalar_str(raw: &str) -> Result<String, String> {
    let s = raw.trim();
    if let Some(after_open) = s.strip_prefix('"') {
        let mut out = String::new();
        let mut chars = after_open.chars();
        let mut closed = false;
        while let Some(ch) = chars.next() {
            if ch == '\\' {
                match chars.next() {
                    Some('"') => out.push('"'),
                    Some('\\') => out.push('\\'),
                    Some('n') => out.push('\n'),
                    Some('t') => out.push('\t'),
                    Some('r') => out.push('\r'),
                    Some('/') => out.push('/'),
                    Some(other) => {
                        out.push('\\');
                        out.push(other);
                    }
                    None => return Err("unterminated escape in double-quoted string".to_string()),
                }
            } else if ch == '"' {
                closed = true;
                break;
            } else {
                out.push(ch);
            }
        }
        if !closed {
            return Err("unterminated double-quoted string".to_string());
        }
        let rest = chars.as_str().trim();
        if !rest.is_empty() && !rest.starts_with('#') {
            return Err(format!("unexpected trailing tokens after quote: {rest}"));
        }
        return Ok(out);
    }

    if let Some(after_open) = s.strip_prefix('\'') {
        let mut out = String::new();
        let mut chars = after_open.chars().peekable();
        let mut closed = false;
        while let Some(ch) = chars.next() {
            if ch == '\'' {
                if chars.peek() == Some(&'\'') {
                    chars.next();
                    out.push('\'');
                } else {
                    closed = true;
                    break;
                }
            } else {
                out.push(ch);
            }
        }
        if !closed {
            return Err("unterminated single-quoted string".to_string());
        }
        let rest: String = chars.collect();
        let rest_t = rest.trim();
        if !rest_t.is_empty() && !rest_t.starts_with('#') {
            return Err(format!("unexpected trailing tokens after quote: {rest_t}"));
        }
        return Ok(out);
    }

    Ok(strip_yaml_inline_comment(s).trim().to_string())
}

fn split_top_level_commas(inner: &str) -> Result<Vec<&str>, String> {
    let mut parts: Vec<&str> = Vec::new();
    let bytes = inner.as_bytes();
    let mut in_dq = false;
    let mut in_sq = false;
    let mut esc = false;
    let mut depth_sq: i32 = 0;
    let mut depth_cu: i32 = 0;
    let mut start = 0usize;

    for (idx, &b) in bytes.iter().enumerate() {
        if esc {
            esc = false;
            continue;
        }
        if in_dq {
            if b == b'\\' {
                esc = true;
            } else if b == b'"' {
                in_dq = false;
            }
            continue;
        }
        if in_sq {
            if b == b'\'' {
                in_sq = false;
            }
            continue;
        }
        match b {
            b'"' => in_dq = true,
            b'\'' => in_sq = true,
            b'[' => depth_sq += 1,
            b']' => {
                depth_sq -= 1;
                if depth_sq < 0 {
                    return Err("unmatched ']' in flow collection".to_string());
                }
            }
            b'{' => depth_cu += 1,
            b'}' => {
                depth_cu -= 1;
                if depth_cu < 0 {
                    return Err("unmatched '}' in flow collection".to_string());
                }
            }
            b',' if depth_sq == 0 && depth_cu == 0 => {
                parts.push(inner[start..idx].trim());
                start = idx + 1;
            }
            _ => {}
        }
    }

    if in_dq || in_sq || depth_sq != 0 || depth_cu != 0 {
        return Err("unclosed quote or bracket in flow collection".to_string());
    }

    let tail = inner[start..].trim();
    if !tail.is_empty() {
        parts.push(tail);
    }
    Ok(parts)
}

fn parse_flow_list(raw: &str) -> Result<Vec<String>, String> {
    let clean = strip_yaml_inline_comment(raw).trim();
    let Some(inner) = clean.strip_prefix('[').and_then(|x| x.strip_suffix(']')) else {
        return Err("unclosed flow list".to_string());
    };
    let inner_t = inner.trim();
    if inner_t.is_empty() {
        return Ok(Vec::new());
    }
    let parts = split_top_level_commas(inner_t)?;
    let mut out = Vec::with_capacity(parts.len());
    for part in parts {
        if part.is_empty() {
            continue;
        }
        out.push(parse_yaml_scalar_str(part)?);
    }
    Ok(out)
}

fn parse_flow_col_size(raw: &str) -> Result<HashMap<String, Option<i64>>, String> {
    let clean = strip_yaml_inline_comment(raw).trim();
    let Some(inner) = clean.strip_prefix('{').and_then(|x| x.strip_suffix('}')) else {
        return Err("unclosed flow mapping".to_string());
    };
    let inner_t = inner.trim();
    let mut out = HashMap::new();
    if inner_t.is_empty() {
        return Ok(out);
    }
    let parts = split_top_level_commas(inner_t)?;
    for part in parts {
        if part.is_empty() {
            continue;
        }
        let Some((k_raw, v_raw)) = split_yaml_mapping_kv(part) else {
            return Err(format!("invalid flow mapping entry: {part}"));
        };
        let k = parse_yaml_scalar_str(k_raw)?;
        let v_str = parse_yaml_scalar_str(v_raw)?;
        out.insert(k, v_str.parse::<i64>().ok());
    }
    Ok(out)
}

fn parse_flow_view_mapping(raw: &str) -> Result<ParsedBaseView, String> {
    let clean = strip_yaml_inline_comment(raw).trim();
    let Some(inner) = clean.strip_prefix('{').and_then(|x| x.strip_suffix('}')) else {
        return Err("unclosed flow view mapping".to_string());
    };
    let mut view = ParsedBaseView {
        is_mapping: true,
        ..Default::default()
    };
    let inner_t = inner.trim();
    if inner_t.is_empty() {
        return Ok(view);
    }
    let parts = split_top_level_commas(inner_t)?;
    for part in parts {
        if part.is_empty() {
            continue;
        }
        let Some((k_raw, v_raw)) = split_yaml_mapping_kv(part) else {
            return Err(format!("invalid flow view entry: {part}"));
        };
        let key = parse_yaml_scalar_str(k_raw)?;
        match key.as_str() {
            "type" => view.view_type = Some(parse_yaml_scalar_str(v_raw)?),
            "name" => view.name = Some(parse_yaml_scalar_str(v_raw)?),
            "order" => {
                let vc = strip_yaml_inline_comment(v_raw).trim();
                if vc.starts_with('[') {
                    view.order = Some(parse_flow_list(vc)?);
                }
            }
            "columnSize" => {
                let vc = strip_yaml_inline_comment(v_raw).trim();
                if vc.starts_with('{') {
                    view.column_size = Some(parse_flow_col_size(vc)?);
                }
            }
            _ => {}
        }
    }
    Ok(view)
}

fn apply_view_kv(
    view: &mut ParsedBaseView,
    k_raw: &str,
    v_raw: &str,
    lines: &[&str],
    idx: &mut usize,
    prop_indent: usize,
) -> Result<(), String> {
    let key = parse_yaml_scalar_str(k_raw)?;
    let v_clean = strip_yaml_inline_comment(v_raw).trim();

    match key.as_str() {
        "type" => {
            if !v_clean.is_empty() {
                view.view_type = Some(parse_yaml_scalar_str(v_raw)?);
            }
        }
        "name" => {
            if !v_clean.is_empty() {
                view.name = Some(parse_yaml_scalar_str(v_raw)?);
            }
        }
        "order" => {
            if v_clean.is_empty() {
                let mut items: Vec<String> = Vec::new();
                let mut found_list = false;
                let mut j = *idx + 1;
                while j < lines.len() {
                    let lt = lines[j].trim();
                    if lt.is_empty() || lt.starts_with('#') {
                        j += 1;
                        continue;
                    }
                    let lj = line_indent(lines[j]);
                    if lj < prop_indent {
                        break;
                    }
                    if lt == "-" || lt.starts_with("- ") {
                        found_list = true;
                        let item_raw = lt.strip_prefix('-').unwrap_or("").trim();
                        items.push(parse_yaml_scalar_str(item_raw)?);
                        *idx = j;
                        j += 1;
                    } else {
                        break;
                    }
                }
                if found_list {
                    view.order = Some(items);
                }
            } else if v_clean.starts_with('[') {
                view.order = Some(parse_flow_list(v_clean)?);
            }
        }
        "columnSize" => {
            if v_clean.is_empty() {
                let mut map: HashMap<String, Option<i64>> = HashMap::new();
                let mut found_map = false;
                let mut j = *idx + 1;
                while j < lines.len() {
                    let lt = lines[j].trim();
                    if lt.is_empty() || lt.starts_with('#') {
                        j += 1;
                        continue;
                    }
                    let lj = line_indent(lines[j]);
                    if lj <= prop_indent {
                        break;
                    }
                    let Some((ck, cv)) = split_yaml_mapping_kv(lt) else {
                        return Err(format!("invalid columnSize entry: {lt}"));
                    };
                    let ck_str = parse_yaml_scalar_str(ck)?;
                    let cv_str = parse_yaml_scalar_str(cv)?;
                    map.insert(ck_str, cv_str.parse::<i64>().ok());
                    found_map = true;
                    *idx = j;
                    j += 1;
                }
                if found_map {
                    view.column_size = Some(map);
                }
            } else if v_clean.starts_with('{') {
                view.column_size = Some(parse_flow_col_size(v_clean)?);
            }
        }
        _ => {}
    }

    Ok(())
}

/// Parse `.base` YAML file and extract its `views` list.
///
/// Returns:
/// - `Err(msg)` when the file contains malformed YAML syntax.
/// - `Ok(None)` when the YAML is valid but root is not a mapping or `views` is missing / not a list.
/// - `Ok(Some(views))` when `views` is a valid YAML sequence.
fn parse_base_yaml(raw: &str) -> Result<Option<Vec<ParsedBaseView>>, String> {
    let text = raw.strip_prefix('\u{feff}').unwrap_or(raw);
    let lines: Vec<&str> = text.lines().collect();

    // YAML prohibits tab characters for indentation.
    for line in &lines {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let leading = &line[..line.len() - line.trim_start().len()];
        if leading.contains('\t') {
            return Err("tab character not allowed for indentation".to_string());
        }
    }

    let mut parsed_views: Option<Vec<ParsedBaseView>> = None;
    let mut root_is_non_mapping = false;
    let mut i = 0usize;

    while i < lines.len() {
        let line = lines[i];
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') || trimmed == "---" || trimmed == "..." {
            i += 1;
            continue;
        }
        let ind = line_indent(line);
        if ind > 0 {
            i += 1;
            continue;
        }

        if trimmed == "-" || trimmed.starts_with("- ") {
            root_is_non_mapping = true;
            i += 1;
            continue;
        }

        if trimmed.starts_with(':') {
            return Err("empty mapping key at top level".to_string());
        }

        let Some((k_raw, v_raw)) = split_yaml_mapping_kv(trimmed) else {
            if trimmed.starts_with('[') && !trimmed.ends_with(']') {
                return Err("unclosed flow sequence at top level".to_string());
            }
            if trimmed.starts_with('{') && !trimmed.ends_with('}') {
                return Err("unclosed flow mapping at top level".to_string());
            }
            if trimmed.starts_with(']') || trimmed.starts_with('}') {
                return Err(format!("unexpected closing token at top level: {trimmed}"));
            }
            // Validate quoted scalar if root starts with quote
            if trimmed.starts_with('"') || trimmed.starts_with('\'') {
                let _ = parse_yaml_scalar_str(trimmed)?;
            }
            root_is_non_mapping = true;
            i += 1;
            continue;
        };

        let key = parse_yaml_scalar_str(k_raw)?;
        if key != "views" {
            let vc = strip_yaml_inline_comment(v_raw).trim();
            if vc.starts_with('[') && !vc.ends_with(']') {
                return Err(format!("unclosed flow list on key '{key}'"));
            }
            if vc.starts_with('{') && !vc.ends_with('}') {
                return Err(format!("unclosed flow mapping on key '{key}'"));
            }
            if vc.starts_with('"') || vc.starts_with('\'') {
                let _ = parse_yaml_scalar_str(v_raw)?;
            }
            i += 1;
            continue;
        }

        // Top-level `views:` key
        let v_clean = strip_yaml_inline_comment(v_raw).trim();
        if !v_clean.is_empty() {
            if v_clean.starts_with('[') {
                let Some(inner) = v_clean.strip_prefix('[').and_then(|x| x.strip_suffix(']'))
                else {
                    return Err("unclosed flow sequence in views".to_string());
                };
                let inner_t = inner.trim();
                let mut views = Vec::new();
                if !inner_t.is_empty() {
                    for part in split_top_level_commas(inner_t)? {
                        if part.is_empty() {
                            continue;
                        }
                        if part.starts_with('{') {
                            views.push(parse_flow_view_mapping(part)?);
                        } else {
                            let _ = parse_yaml_scalar_str(part)?;
                            views.push(ParsedBaseView {
                                is_mapping: false,
                                ..Default::default()
                            });
                        }
                    }
                }
                parsed_views = Some(views);
            } else if v_clean.starts_with('{') {
                if !v_clean.ends_with('}') {
                    return Err("unclosed flow mapping in views".to_string());
                }
                parsed_views = None;
            } else {
                if v_clean.starts_with('"') || v_clean.starts_with('\'') {
                    let _ = parse_yaml_scalar_str(v_raw)?;
                }
                parsed_views = None;
            }
            i += 1;
            continue;
        }

        // Block value following `views:`
        i += 1;
        while i < lines.len() {
            let lt = lines[i].trim();
            if lt.is_empty() || lt.starts_with('#') {
                i += 1;
                continue;
            }
            break;
        }

        if i >= lines.len() {
            parsed_views = None;
            break;
        }

        let first_t = lines[i].trim();
        if !(first_t == "-" || first_t.starts_with("- ")) {
            parsed_views = None;
            continue;
        }

        let dash_indent = line_indent(lines[i]);
        let mut views: Vec<ParsedBaseView> = Vec::new();

        while i < lines.len() {
            let lt = lines[i].trim();
            if lt.is_empty() || lt.starts_with('#') {
                i += 1;
                continue;
            }
            let li = line_indent(lines[i]);
            if li < dash_indent || (li == dash_indent && !(lt == "-" || lt.starts_with("- "))) {
                break;
            }
            if li > dash_indent {
                return Err("unexpected indentation in views list".to_string());
            }

            // Start of a new `- ...` item at `dash_indent`
            let after_dash = &lines[i][dash_indent + 1..];
            let spaces_after = after_dash.bytes().take_while(|&b| b == b' ').count();
            let rest_trimmed = after_dash.trim();

            let mut view = ParsedBaseView {
                is_mapping: true,
                ..Default::default()
            };
            let mut item_prop_indent: Option<usize> = None;

            if !rest_trimmed.is_empty() && !rest_trimmed.starts_with('#') {
                if rest_trimmed.starts_with('{') {
                    view = parse_flow_view_mapping(rest_trimmed)?;
                } else if let Some((k_raw, v_raw)) = split_yaml_mapping_kv(rest_trimmed) {
                    let prop_ind = dash_indent + 1 + spaces_after;
                    item_prop_indent = Some(prop_ind);
                    apply_view_kv(&mut view, k_raw, v_raw, &lines, &mut i, prop_ind)?;
                } else {
                    let _ = parse_yaml_scalar_str(rest_trimmed)?;
                    view.is_mapping = false;
                }
            }

            i += 1;

            while i < lines.len() {
                let sub_t = lines[i].trim();
                if sub_t.is_empty() || sub_t.starts_with('#') {
                    i += 1;
                    continue;
                }
                let sub_ind = line_indent(lines[i]);
                if sub_ind <= dash_indent {
                    break;
                }
                if !view.is_mapping {
                    i += 1;
                    continue;
                }
                let prop_ind = *item_prop_indent.get_or_insert(sub_ind);
                if sub_ind == prop_ind {
                    if let Some((k_raw, v_raw)) = split_yaml_mapping_kv(sub_t) {
                        apply_view_kv(&mut view, k_raw, v_raw, &lines, &mut i, prop_ind)?;
                    }
                    i += 1;
                } else if sub_ind > prop_ind {
                    i += 1;
                } else {
                    return Err("inconsistent indentation inside view mapping".to_string());
                }
            }

            views.push(view);
        }

        parsed_views = Some(views);
    }

    if root_is_non_mapping {
        return Ok(None);
    }
    Ok(parsed_views)
}

fn matches_canonical_order(order: &[String], expected: &[&str]) -> bool {
    order.len() == expected.len() && order.iter().zip(expected.iter()).all(|(a, b)| a == b)
}

fn matches_canonical_sizes(
    col_size: &HashMap<String, Option<i64>>,
    expected: &[(&str, i64)],
) -> bool {
    col_size.len() == expected.len()
        && expected
            .iter()
            .all(|(k, v)| col_size.get(*k) == Some(&Some(*v)))
}

fn audit_single_base_file(fp: &Path, rel_path: &str, is_prop_base: bool) -> Option<BaseViolation> {
    let raw_txt = match fs::read_to_string(fp) {
        Ok(s) => s,
        Err(exc) => {
            return Some(BaseViolation {
                path: rel_path.to_string(),
                issues: vec![format!("invalid .base YAML: {exc}")],
            });
        }
    };

    let views = match parse_base_yaml(&raw_txt) {
        Ok(Some(v)) => v,
        Ok(None) => {
            return Some(BaseViolation {
                path: rel_path.to_string(),
                issues: vec!["missing 'views' list in .base file".to_string()],
            });
        }
        Err(exc) => {
            return Some(BaseViolation {
                path: rel_path.to_string(),
                issues: vec![format!("invalid .base YAML: {exc}")],
            });
        }
    };

    let file_name = fp
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let enforce_6col = is_prop_base || file_name.starts_with(",.base.");

    let mut b_issues: Vec<String> = Vec::new();
    let empty_order: Vec<String> = Vec::new();
    let empty_col_size: HashMap<String, Option<i64>> = HashMap::new();

    for (idx, vw) in views.iter().enumerate() {
        if !vw.is_mapping {
            continue;
        }
        let default_name = format!("view#{idx}");
        let vname = vw.name.as_deref().unwrap_or(&default_name);
        let order = vw.order.as_deref().unwrap_or(&empty_order);
        let col_size = vw.column_size.as_ref().unwrap_or(&empty_col_size);

        for &bad_col in RETIRED_BASE_COLUMNS {
            if order.iter().any(|c| c == bad_col) {
                b_issues.push(format!(
                    "retired column '{bad_col}' in view '{vname}' order"
                ));
            }
        }
        for &bad_ck in RETIRED_BASE_COLUMNS {
            if col_size.contains_key(bad_ck) {
                b_issues.push(format!(
                    "retired column '{bad_ck}' in view '{vname}' columnSize"
                ));
            }
        }

        if enforce_6col && vw.view_type.as_deref() == Some("table") {
            let is_std = matches_canonical_order(order, CANONICAL_BASE_ORDER_STD)
                && matches_canonical_sizes(col_size, CANONICAL_BASE_SIZE_STD);
            let valid_pair = if is_prop_base {
                is_std
            } else {
                is_std
                    || (matches_canonical_order(order, CANONICAL_BASE_ORDER_SURF)
                        && matches_canonical_sizes(col_size, CANONICAL_BASE_SIZE_SURF))
            };
            if !valid_pair {
                b_issues.push(format!(
                    "non-canonical PMEST v2 table layout in view '{vname}'"
                ));
            }
        }
    }

    if b_issues.is_empty() {
        None
    } else {
        Some(BaseViolation {
            path: rel_path.to_string(),
            issues: b_issues,
        })
    }
}

/// High-speed parallel port of `,.py.audit.ruskill-and-py-tools.py::audit_base_files`.
pub fn audit_base_files_fast(vault: &Path) -> BaseAuditReport {
    if !vault.is_dir() {
        return BaseAuditReport::default();
    }
    let paths = RuskillPaths::resolve(vault);

    let surface_batches: Vec<Vec<(PathBuf, String, bool)>> = paths
        .surface_roots
        .par_iter()
        .map(|sr| {
            let sp = vault.join(sr);
            let mut batch = Vec::new();
            if !sp.is_dir() {
                return batch;
            }
            let mut found: Vec<PathBuf> = Vec::new();
            walk_dir_sorted_ext(&sp, ".base", &[], &mut found);
            for fp in found {
                if let Ok(rel) = fp.strip_prefix(vault) {
                    batch.push((fp.clone(), normalize_slash(&rel.to_string_lossy()), false));
                }
            }
            batch
        })
        .collect();

    let mut base_candidates: Vec<(PathBuf, String, bool)> =
        surface_batches.into_iter().flatten().collect();

    let prop_bases_dir = &paths.prop_bases_dir;
    if prop_bases_dir.is_dir() {
        if let Ok(read_dir) = fs::read_dir(prop_bases_dir) {
            let mut prop_files: Vec<(String, PathBuf)> = read_dir
                .flatten()
                .filter_map(|entry| {
                    let name = entry.file_name().to_string_lossy().into_owned();
                    if !name.ends_with(".base") {
                        return None;
                    }
                    let path = entry.path();
                    if path.is_file() {
                        Some((name, path))
                    } else {
                        None
                    }
                })
                .collect();
            prop_files.sort_by(|a, b| a.0.cmp(&b.0));
            for (_, fp) in prop_files {
                if let Ok(rel) = fp.strip_prefix(vault) {
                    base_candidates.push((
                        fp.clone(),
                        normalize_slash(&rel.to_string_lossy()),
                        true,
                    ));
                }
            }
        }
    }

    let checked = base_candidates.len();
    let violations: Vec<BaseViolation> = base_candidates
        .par_iter()
        .filter_map(|(fp, rel_p, is_prop_base)| audit_single_base_file(fp, rel_p, *is_prop_base))
        .collect();

    BaseAuditReport {
        checked,
        violations,
    }
}

// ----------------------------------------------------------------------------
// 4-Zone Compliance Pre-Scanner (`scan_ruskill_compliance_zones`)
// ----------------------------------------------------------------------------

struct ZoneWorkItem {
    path: PathBuf,
    rel_path: String,
    logical_rel: String,
    file_name: String,
    stem: String,
    zone: &'static str,
    is_folder_note: bool,
    is_struct_note: bool,
}

fn scan_single_zone_item(item: &ZoneWorkItem, paths: &RuskillPaths) -> RuskillZoneEntry {
    let is_knowledge = paths
        .knowledge_roots
        .iter()
        .any(|kr| item.logical_rel.starts_with(kr.as_str()));

    let has_surface_leak = !item.is_folder_note
        && !item.is_struct_note
        && item.zone == "surface"
        && paths
            .surface_prefixes
            .iter()
            .any(|root| item.rel_path.starts_with(root.as_str()))
        && !is_surface_leak_exempt(&item.rel_path, paths);

    let mut entry = RuskillZoneEntry {
        rel_path: item.rel_path.clone(),
        logical_rel: item.logical_rel.clone(),
        file_name: item.file_name.clone(),
        stem: item.stem.clone(),
        zone: item.zone.to_string(),
        is_plain_meta: false,
        is_folder_note: item.is_folder_note,
        is_struct_note: item.is_struct_note,
        is_knowledge,
        has_surface_leak,
        ..Default::default()
    };

    let Ok(bytes) = fs::read(&item.path) else {
        return entry;
    };
    entry.read_ok = true;
    let text = String::from_utf8_lossy(&bytes);

    if !text.starts_with("---") {
        return entry;
    }
    entry.has_frontmatter = true;

    let mut parts = text.splitn(3, "---");
    let _before = parts.next();
    let (Some(fm), Some(body_text)) = (parts.next(), parts.next()) else {
        entry.malformed_frontmatter = true;
        return entry;
    };

    let fm_lines: Vec<&str> = fm.lines().map(str::trim).collect();

    entry.yaml_issues = yaml_frontmatter_issues(fm);
    entry.categories = extract_fm_values_from_trimmed_lines(&fm_lines, "category");
    entry.personalities = extract_fm_values_from_trimmed_lines(&fm_lines, "personality");
    entry.types = extract_fm_values_from_trimmed_lines(&fm_lines, "type");

    if item.is_folder_note || item.is_struct_note {
        return entry;
    }

    entry.file_ids = extract_fm_values_from_trimmed_lines(&fm_lines, "file_id");
    entry.raw_source_ids = extract_fm_values_from_trimmed_lines(&fm_lines, "raw_source_id");
    entry.tags = extract_fm_values_from_trimmed_lines(&fm_lines, "tags");

    entry.has_webchat_promoted_tag = fm.contains("tags:") && fm.contains("webchat/promoted");

    let f = item.file_name.as_str();
    let logical_rel = item.logical_rel.as_str();

    let is_uni = logical_rel.contains(paths.task_uni_name.as_str())
        || logical_rel.contains(paths.outbox_uni_name.as_str())
        || logical_rel.contains(paths.areas_uni_name.as_str())
        || f.contains(",university;")
        || f.contains(",university,")
        || fm.contains("filmo/university")
        || logical_rel.contains(paths.work_uni_name.as_str());
    entry.is_uni = is_uni;

    if is_uni {
        for &line_s in &fm_lines {
            if line_s.starts_with('-') && SCIENCE_PREFIXES.iter().any(|sp| line_s.contains(sp)) {
                entry.has_science_tag_in_uni =
                    Some(line_s.trim_start_matches('-').trim().to_string());
                break;
            }
        }
        if fm.contains("tags:")
            && !fm_lines.iter().any(|&ln| {
                let lbl = yaml_tag_label(ln);
                lbl == "university" || lbl.starts_with("university/")
            })
        {
            entry.missing_uni_parent_tag = true;
        }
    }

    let is_occ = logical_rel.starts_with(paths.occ_prefix.as_str());
    if is_occ && !is_uni {
        for &ln in &fm_lines {
            if ln.starts_with('-') {
                let lbl = yaml_tag_label(ln);
                if lbl.starts_with("skill/") {
                    entry.has_legacy_occ_skill_tag.push(lbl.to_string());
                }
            }
        }
    }

    let nofence_body = if is_knowledge {
        strip_fenced_code(body_text)
    } else {
        String::new()
    };

    if is_knowledge {
        entry.has_unbox_key = fm_lines.iter().any(|ln| ln.starts_with("unbox:"));
        for &wk in POLLUTED_WEBCHAT_KEYS {
            if fm_lines.iter().any(|ln| ln.starts_with(wk)) {
                entry
                    .has_polluted_webchat_keys
                    .push(wk.trim_end_matches(':').to_string());
            }
        }
        if !f.starts_with(",.log.")
            && (WEBCHAT_DUMP_RE.is_match(&nofence_body)
                || REAL_TURN_HEADER_RE.is_match(&nofence_body))
        {
            entry.has_webchat_dump_body = true;
        }
    }

    let is_100_300 = logical_rel.starts_with(paths.vault_prefix.as_str())
        || logical_rel.starts_with(paths.areas_prefix.as_str());
    if is_100_300 {
        let slashed_logical = format!("/{logical_rel}");
        let is_oa_loc = logical_rel.contains(paths.fiction_prefix.as_str())
            && slashed_logical.contains("/OA/")
            && f.ends_with(".location.md");
        let is_stock_rt = logical_rel.contains(paths.stock_prefix.as_str())
            && (f == "live-dashboard.latest.md"
                || logical_rel.contains("/outcomes/")
                || logical_rel.contains("/ledger/")
                || logical_rel.contains("/logs/"));
        let is_novel_os = slashed_logical.contains("/_studio-projects/");
        let is_media_sidecar =
            f.starts_with(",.webp.") || f.starts_with(",.png.") || f.starts_with(",.jpg.");

        if !(f.ends_with(".excalidraw.md")
            || is_oa_loc
            || is_stock_rt
            || is_novel_os
            || is_media_sidecar)
        {
            for bl in nofence_body.lines() {
                if H1_H2_RE.is_match(bl) || H6_PLUS_RE.is_match(bl) {
                    entry.has_prohibited_heading_100_300 = true;
                    break;
                }
            }
            if FOOTNOTE_SYNTAX_RE.is_match(&nofence_body) {
                entry.has_footnote_syntax_100_300 = true;
            }
        }
    }

    let is_practice = logical_rel.contains(paths.practice_name.as_str())
        || f.contains(",practice;")
        || f.contains(",,practice;")
        || f.contains(",,practice,");
    let is_lifestyle = logical_rel.contains(paths.lifestyle_name.as_str())
        || f.contains(",lifestyle;")
        || f.contains(",,lifestyle;")
        || f.contains(",,lifestyle,");
    if is_practice
        && fm_lines
            .iter()
            .any(|&ln| yaml_tag_label(ln) == "arts/practice")
    {
        entry.has_legacy_practice_tag = true;
    }
    if is_lifestyle
        && fm_lines
            .iter()
            .any(|&ln| yaml_tag_label(ln) == "arts/lifestyle")
    {
        entry.has_legacy_lifestyle_tag = true;
    }

    let is_game_note = logical_rel.contains(paths.game_name.as_str())
        || f.contains(",game;")
        || f.contains(",,game;")
        || f.contains(",,game,")
        || f.contains(",,game{")
        || f.contains(",,game~");
    if is_game_note
        && fm_lines
            .iter()
            .any(|&ln| yaml_tag_label(ln) == "hobby/game")
    {
        entry.has_hobby_game_tag = true;
    }

    entry
}

/// High-speed 4-zone parallel pre-scanner for `,.py.audit.ruskill-and-py-tools.py::audit_ruskill_compliance`.
///
/// Walks the exact 4 zones (`surface`, `raw`, `wiki`, `prompt` excluding `921-900.log` and `921-900.logs`), deduplicates
/// by `rel_path` in traversal order, and extracts all frontmatter fields and deterministic body/YAML
/// rule flags in parallel with Rayon so Python performs zero `.md` disk reads.
pub fn scan_ruskill_compliance_zones(vault: &Path) -> RuskillZoneScanResult {
    if !vault.is_dir() {
        return RuskillZoneScanResult::default();
    }
    let paths = RuskillPaths::resolve(vault);

    let raw_root = vault.join(&paths.raw_rel);
    let wiki_root = vault.join(&paths.wiki_rel);
    let prompt_root = vault.join(&paths.prompt_rel);

    // Walk all 8 zone roots in parallel while preserving exact deterministic zone order:
    // [surface(000..400), raw(941.raw), wiki(942.wiki), prompt(920.prompt)].
    enum ZoneRootSpec<'a> {
        Surface(&'a str),
        Raw,
        Wiki,
        Prompt,
    }
    let root_specs = [
        ZoneRootSpec::Surface(paths.surface_roots[0].as_str()),
        ZoneRootSpec::Surface(paths.surface_roots[1].as_str()),
        ZoneRootSpec::Surface(paths.surface_roots[2].as_str()),
        ZoneRootSpec::Surface(paths.surface_roots[3].as_str()),
        ZoneRootSpec::Surface(paths.surface_roots[4].as_str()),
        ZoneRootSpec::Raw,
        ZoneRootSpec::Wiki,
        ZoneRootSpec::Prompt,
    ];

    let zone_batches: Vec<Vec<(PathBuf, String, String, &'static str)>> = root_specs
        .par_iter()
        .map(|spec| {
            let mut batch: Vec<(PathBuf, String, String, &'static str)> = Vec::new();
            match spec {
                ZoneRootSpec::Surface(sr) => {
                    let sp = vault.join(sr);
                    if sp.is_dir() {
                        let mut found: Vec<PathBuf> = Vec::new();
                        walk_dir_sorted_ext(&sp, ".md", &[], &mut found);
                        for fp in found {
                            if let Ok(rel) = fp.strip_prefix(vault) {
                                let rel_s = normalize_slash(&rel.to_string_lossy());
                                batch.push((fp, rel_s.clone(), rel_s, "surface"));
                            }
                        }
                    }
                }
                ZoneRootSpec::Raw => {
                    if raw_root.is_dir() {
                        let mut found: Vec<PathBuf> = Vec::new();
                        walk_dir_sorted_ext(&raw_root, ".md", &[], &mut found);
                        for fp in found {
                            if let Ok(rel) = fp.strip_prefix(vault) {
                                let rel_s = normalize_slash(&rel.to_string_lossy());
                                let logical_rel = if fp.parent() != Some(raw_root.as_path()) {
                                    fp.strip_prefix(&raw_root)
                                        .ok()
                                        .map(|r| normalize_slash(&r.to_string_lossy()))
                                        .unwrap_or_else(|| rel_s.clone())
                                } else {
                                    rel_s.clone()
                                };
                                batch.push((fp, rel_s, logical_rel, "raw"));
                            }
                        }
                    }
                }
                ZoneRootSpec::Wiki => {
                    if wiki_root.is_dir() {
                        let mut found: Vec<PathBuf> = Vec::new();
                        walk_dir_sorted_ext(&wiki_root, ".md", &[], &mut found);
                        for fp in found {
                            if let Ok(rel) = fp.strip_prefix(vault) {
                                let rel_s = normalize_slash(&rel.to_string_lossy());
                                batch.push((fp, rel_s.clone(), rel_s, "wiki"));
                            }
                        }
                    }
                }
                ZoneRootSpec::Prompt => {
                    if prompt_root.is_dir() {
                        let mut found: Vec<PathBuf> = Vec::new();
                        walk_dir_sorted_ext(
                            &prompt_root,
                            ".md",
                            &[paths.skill_log_name.as_str(), "921-900.log", "921-900.logs"],
                            &mut found,
                        );
                        for fp in found {
                            if let Ok(rel) = fp.strip_prefix(vault) {
                                let rel_s = normalize_slash(&rel.to_string_lossy());
                                batch.push((fp, rel_s.clone(), rel_s, "prompt"));
                            }
                        }
                    }
                }
            }
            batch
        })
        .collect();

    let raw_candidates: Vec<(PathBuf, String, String, &'static str)> =
        zone_batches.into_iter().flatten().collect();

    let mut seen_files: HashSet<String> = HashSet::with_capacity(raw_candidates.len());
    let mut raw_files_scanned = 0usize;
    let mut wiki_files_scanned = 0usize;
    let mut work_items: Vec<ZoneWorkItem> = Vec::with_capacity(raw_candidates.len());

    let outbox_note_name = format!("{}.md", paths.outbox_name);
    for (path, rel_path, logical_rel, zone) in raw_candidates {
        if !seen_files.insert(rel_path.clone()) {
            continue;
        }

        let file_name = path
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();
        let parent_name = path
            .parent()
            .and_then(|p| p.file_name())
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();

        let is_folder_note = (file_name == format!("{parent_name}.md"))
            || (parent_name == paths.outbox_name && file_name == outbox_note_name);
        let is_plain_meta = matches!(
            file_name.as_str(),
            "VAULT.md"
                | "space.md"
                | "AGENTS.md"
                | "CLAUDE.md"
                | "GEMINI.md"
                | "CURSOR.md"
                | "CODEX.md"
                | "OPENCODE.md"
                | "GROK.md"
                | "README.md"
        )
            || file_name.starts_with(",.base.")
            || file_name.starts_with(",.md.,.ipynb.")
            || file_name.starts_with(",.digest.")
            || (file_name == "SKILL.md" && zone != "surface");
        let is_struct_note = file_name.starts_with(",.map.")
            || file_name.starts_with(",.ui.")
            || file_name.starts_with(",.dashboard.");

        if zone == "raw" {
            raw_files_scanned += 1;
        } else if zone == "wiki" {
            wiki_files_scanned += 1;
        }

        if is_plain_meta {
            continue;
        }

        let stem = Path::new(&file_name)
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();

        work_items.push(ZoneWorkItem {
            path,
            rel_path,
            logical_rel,
            file_name,
            stem,
            zone,
            is_folder_note,
            is_struct_note,
        });
    }

    let total_checked_md = work_items.len();
    let entries: Vec<RuskillZoneEntry> = work_items
        .par_iter()
        .map(|item| scan_single_zone_item(item, &paths))
        .collect();

    RuskillZoneScanResult {
        raw_files_scanned,
        wiki_files_scanned,
        total_checked_md,
        entries,
    }
}

// ============================================================================
// Complete Single-Pass Compliance Auditor (`audit_ruskill_compliance_complete`)
// ============================================================================

/// Single file violation entry matching `,.py.audit.ruskill-and-py-tools.py::audit_ruskill_compliance`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuskillComplianceViolation {
    pub path: String,
    pub issues: Vec<String>,
}

/// Complete audit report matching every key of `,.py.audit.ruskill-and-py-tools.py::audit_ruskill_compliance(limit)`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RuskillComplianceCompleteReport {
    pub total_checked: usize,
    pub raw_files_scanned: usize,
    pub wiki_files_scanned: usize,
    pub wiki_violation_count: usize,
    pub base_files_checked: usize,
    pub base_violation_count: usize,
    pub surface_leak_count: usize,
    pub legacy_raw_webchat_body_notes_count: usize,
    pub total_violation_count: usize,
    pub violations_count: usize,
    pub violations: Vec<RuskillComplianceViolation>,
}

/// Sorted SSOT `CANONICAL_VAULT_CATEGORIES` resolved via permanent folder `file_id`.
static CANONICAL_VAULT_CATEGORIES: OnceLock<Vec<String>> = OnceLock::new();

fn canonical_vault_categories() -> &'static [String] {
    CANONICAL_VAULT_CATEGORIES.get_or_init(|| {
        let v = find_vault_root();
        let mut cats = vec![
            name_by_id(&v, "ykivdqdm4d", "111.Natural-science"),
            name_by_id(&v, "gdhgxpyawg", "112.Formal-science"),
            name_by_id(&v, "rycvsls5mn", "113.Applied-science"),
            name_by_id(&v, "lihzrgb0sl", "114.Social-science"),
            name_by_id(&v, "zxg7kqaljn", "121.Arts"),
            name_by_id(&v, "btl9jiwjoc", "122.Thought"),
            name_by_id(&v, "jkrnprxqqr", "130.Protoscience"),
            name_by_id(&v, "5uzfokgign", "141.Pseudo"),
            name_by_id(&v, "tly6kksjho", "142.Myths"),
            name_by_id(&v, "3j8i3c9p", "151-001.engineering"),
            name_by_id(&v, "hx0dyz5su3", "151.Expertise"),
            name_by_id(&v, "152work", "152.Career"),
            name_by_id(&v, "153hobby", "153.Living"),
            name_by_id(&v, "154friends", "154.Peers"),
        ];
        cats.sort();
        cats.dedup();
        cats
    })
}

/// Sorted SSOT `BANNED_AMBIGUOUS_TYPES` from `,.code-harness.yaml.py`.
const BANNED_AMBIGUOUS_TYPES: &[&str] = &[
    "analysis",
    "career",
    "default",
    "draft",
    "etc",
    "folder-note",
    "form",
    "handover",
    "info",
    "map",
    "matlab",
    "md",
    "misc",
    "none",
    "null",
    "raw",
    "session-log",
    "summary",
    "task",
    "task-report",
    "tbd",
    "temp",
    "test-report",
    "theme",
    "todo",
    "unknown",
    "untitled",
    "webp",
];

/// Sorted SSOT `NON_TYPE_FILE_EXTENSIONS` from `,.code-harness.yaml.py`.
const NON_TYPE_FILE_EXTENSIONS: &[&str] = &[
    "7z",
    "ahk",
    "apk",
    "asar",
    "bat",
    "bmp",
    "cmd",
    "css",
    "csv",
    "db",
    "dll",
    "doc",
    "docx",
    "exe",
    "flac",
    "gif",
    "gz",
    "html",
    "hwp",
    "hwpx",
    "ico",
    "ipynb",
    "jpeg",
    "jpg",
    "js",
    "json",
    "jsonl",
    "jsx",
    "lance",
    "log",
    "m4a",
    "mjs",
    "mp3",
    "mp4",
    "msi",
    "npy",
    "npz",
    "onnx",
    "pdf",
    "png",
    "ppt",
    "pptx",
    "ps1",
    "pt",
    "pth",
    "py",
    "pyc",
    "rar",
    "safetensors",
    "sh",
    "sql",
    "sqlite",
    "svg",
    "tar",
    "ts",
    "tsv",
    "tsx",
    "txt",
    "vbs",
    "wav",
    "xls",
    "xlsx",
    "xml",
    "zip",
];

/// Sorted SSOT `UNIVERSITY_COURSE_SLUGS` from `,.code-harness.yaml.py`.
const UNIVERSITY_COURSE_SLUGS: &[&str] = &[
    "course-alpha",
    "course-beta",
    "course-gamma",
    "general",
    "notice",
    "project-alpha",
    "project-beta",
    "research",
    "seminar",
    "university",
];

/// Sorted SSOT `ALLOWED_METHODS` from `,.code-harness.yaml.py`.
const ALLOWED_METHODS: &[&str] = &[
    "case_study",
    "catalog",
    "causal",
    "checklist",
    "chronological",
    "comparative",
    "critical",
    "data",
    "deductive",
    "dic",
    "empirical",
    "guide",
    "inductive",
    "lecture",
    "news",
    "profile",
    "qa",
    "review",
    "solution",
    "spec",
    "statistical",
    "structural",
    "taxonomic",
    "term",
];

/// Sorted SSOT `ABOLISHED_METHODS` from `,.code-harness.yaml.py`.
const ABOLISHED_METHODS: &[&str] = &["analysis", "summary", "theme"];

static BANNED_AMBIGUOUS_TYPES_PY_REPR: Lazy<String> =
    Lazy::new(|| py_slice_repr(BANNED_AMBIGUOUS_TYPES));

static ALLOWED_METHODS_PY_REPR: Lazy<String> = Lazy::new(|| py_slice_repr(ALLOWED_METHODS));

static TEMPORAL_EXACT_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r"(?i)^(?:~?\d{4}[-./_]\d{1,2}(?:[-./_]\d{1,2})?(?:[T_ ]\d{1,2}:\d{2}.*)?|~?20\d{6}|\d{1,2}:\d{2}(?:[-~]\d{1,2}:\d{2})?|(?:utc|kst|gmt|pst|est|cst|jst)(?:[+-]\d{1,2}(?::\d{2})?)?|[+-]\d{2}:?\d{2})$",
    )
    .expect("valid regex")
});

static TEMPORAL_SUBSTR_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r"(?i)(?:~?20\d{2}[-_./]\d{2}[-_./]\d{2}|20\d{6}|\b\d{1,2}:\d{2}[-~]\d{1,2}:\d{2}\b)",
    )
    .expect("valid regex")
});

static WEEK_EXACT_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?i)^(?:w\d{1,2}(?:-\d+)?|week-?\d{1,2})$").expect("valid regex"));

static COURSE_WEEK_SUFFIX_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?i)(?:^|/|-)(?:w\d{1,2}(?:-\d+)?(?:-w\d{1,2}(?:-\d+)?)?)$").expect("valid regex")
});

static ROUTINE_CLASS_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?i)(?:(?:course-alpha|course-beta|project-alpha|project-beta|university|routine|lecture)-class(?:-(?:mon|tue|wed|thu|fri|sat|sun))?|-class-(?:mon|tue|wed|thu|fri|sat|sun))$")
        .expect("valid regex")
});

static NUM_PREFIX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^\d{3}(?:-\d{3})?\.").expect("valid regex"));

static PMEST_V2_DOMAIN_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?i)^,([a-z0-9_-]+)(?:,,([a-z0-9_+-]+))?(.*)$").expect("valid regex")
});

static COLLISION_VER_SUFFIX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?i)^([a-z0-9][a-z0-9-]{1,})-v\d+$").expect("valid regex"));

static UNI_WEEK_SUFFIX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"-w\d+(?:-\d+)?$").expect("valid regex"));

static OUTBOX_LEGACY_EXT_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"/801-(\d{3}\.)").expect("valid regex"));

static MULTI_DASH_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"-{2,}").expect("valid regex"));

/// Format a string identically to Python `repr(s)` for error message parity.
fn push_py_str_repr(out: &mut String, s: &str) {
    let use_dq = s.contains('\'') && !s.contains('"');
    let quote = if use_dq { '"' } else { '\'' };
    out.push(quote);
    for ch in s.chars() {
        match ch {
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c == quote => {
                out.push('\\');
                out.push(c);
            }
            c => out.push(c),
        }
    }
    out.push(quote);
}

fn py_str_list_repr(items: &[String]) -> String {
    let mut out = String::from("[");
    for (idx, item) in items.iter().enumerate() {
        if idx > 0 {
            out.push_str(", ");
        }
        push_py_str_repr(&mut out, item);
    }
    out.push(']');
    out
}

fn py_slice_repr(items: &[&str]) -> String {
    let mut out = String::from("[");
    for (idx, item) in items.iter().enumerate() {
        if idx > 0 {
            out.push_str(", ");
        }
        push_py_str_repr(&mut out, item);
    }
    out.push(']');
    out
}

/// Exact port of `,.code-harness.yaml.py::_clean_scalar_token`.
fn clean_scalar_token(raw: &str) -> Cow<'_, str> {
    let trimmed = raw.trim();
    if !trimmed.contains('\\')
        && !trimmed.starts_with(['`', '"', '\''])
        && !trimmed.ends_with(['`', '"', '\''])
    {
        return Cow::Borrowed(trimmed);
    }
    let s = trimmed.replace("\\\"", "").replace("\\'", "");
    Cow::Owned(
        s.trim()
            .trim_matches('`')
            .trim_matches('"')
            .trim_matches('\'')
            .trim()
            .to_string(),
    )
}

/// Exact port of `,.code-harness.yaml.py::clean_category_token`.
fn clean_category_token(raw: &str) -> String {
    let cleaned = clean_scalar_token(raw);
    let mut s = cleaned.as_ref();
    if let Some(inner) = s.strip_prefix("[[").and_then(|x| x.strip_suffix("]]")) {
        s = inner.trim();
    } else if let Some(rest) = s.strip_prefix("[[") {
        s = rest.trim();
    }
    if let Some((left, _)) = s.split_once('|') {
        s = left.trim();
    }
    if let Some((_, right)) = s.rsplit_once('/') {
        s = right.trim();
    }
    s.to_string()
}

/// Exact port of `,.code-harness.yaml.py::is_valid_category_value`.
pub fn is_valid_category_value(val: &str) -> bool {
    let tok = clean_category_token(val);
    !tok.is_empty()
        && canonical_vault_categories()
            .iter()
            .any(|s| s.eq_ignore_ascii_case(tok.as_str()))
}

#[inline]
fn has_operational_pollution_lower(low: &str) -> bool {
    low.starts_with("[plan/maint]")
        || low.contains("webchat")
        || low.contains("chatbot-log")
        || low.contains("sortbase")
}

/// Exact port of `,.code-harness.yaml.py::is_temporal_or_timezone_token`.
fn is_temporal_or_timezone_token(val: &str) -> bool {
    let tok = clean_scalar_token(val);
    if tok.is_empty() {
        return false;
    }
    let has_digit_or_non_ascii = tok.bytes().any(|b| b.is_ascii_digit() || b >= 0x80);
    if !has_digit_or_non_ascii {
        return matches!(
            tok.to_ascii_lowercase().as_str(),
            "utc" | "kst" | "gmt" | "pst" | "est" | "cst" | "jst"
        );
    }
    TEMPORAL_EXACT_RE.is_match(&tok) || TEMPORAL_SUBSTR_RE.is_match(&tok)
}

/// Exact zero-regex equivalent of `FLEXIBLE_TYPE_KEBAB_RE = ^[a-z][a-z0-9]*(?:[-_][a-z0-9]+){0,2}$`.
#[inline]
fn is_flexible_type_kebab(tok: &str) -> bool {
    let bytes = tok.as_bytes();
    if bytes.is_empty() || !bytes[0].is_ascii_lowercase() {
        return false;
    }
    let mut i = 1usize;
    while i < bytes.len() && (bytes[i].is_ascii_lowercase() || bytes[i].is_ascii_digit()) {
        i += 1;
    }
    let mut groups = 0usize;
    while i < bytes.len() {
        if bytes[i] != b'-' && bytes[i] != b'_' {
            return false;
        }
        groups += 1;
        if groups > 2 {
            return false;
        }
        i += 1;
        let seg_start = i;
        while i < bytes.len() && (bytes[i].is_ascii_lowercase() || bytes[i].is_ascii_digit()) {
            i += 1;
        }
        if i == seg_start {
            return false;
        }
    }
    true
}

/// Exact port of `,.code-harness.yaml.py::is_valid_personality_value`.
pub fn is_valid_personality_value(val: &str) -> bool {
    let tok = clean_scalar_token(val);
    if tok.is_empty() || tok.chars().count() > 90 {
        return false;
    }
    if tok.contains("[[") || tok.contains("]]") {
        return false;
    }
    let low = tok.to_lowercase();
    if matches!(
        low.as_str(),
        "none" | "null" | "unknown" | "todo" | "tbd" | "note"
    ) {
        return false;
    }
    if is_temporal_or_timezone_token(&tok) {
        return false;
    }
    let has_digit_or_non_ascii = tok.bytes().any(|b| b.is_ascii_digit() || b >= 0x80);
    if has_digit_or_non_ascii
        && (WEEK_EXACT_RE.is_match(&tok) || COURSE_WEEK_SUFFIX_RE.is_match(&tok))
    {
        return false;
    }
    if low.contains("-class") && ROUTINE_CLASS_RE.is_match(&tok) {
        return false;
    }
    if has_operational_pollution_lower(&low) {
        return false;
    }
    if tok
        .as_bytes()
        .first()
        .is_some_and(|&b| b.is_ascii_digit() || b >= 0x80)
        && NUM_PREFIX_RE.is_match(&tok)
    {
        return false;
    }
    true
}

/// Exact port of `,.code-harness.yaml.py::is_valid_type_value`.
pub fn is_valid_type_value(val: &str) -> bool {
    let cleaned = clean_scalar_token(val);
    if cleaned.is_empty() {
        return false;
    }
    let tok = cleaned.to_lowercase();
    if tok.len() < 2 || tok.len() > 40 || !is_flexible_type_kebab(&tok) {
        return false;
    }
    if BANNED_AMBIGUOUS_TYPES.binary_search(&tok.as_str()).is_ok()
        || NON_TYPE_FILE_EXTENSIONS
            .binary_search(&tok.as_str())
            .is_ok()
        || UNIVERSITY_COURSE_SLUGS.binary_search(&tok.as_str()).is_ok()
    {
        return false;
    }
    if is_temporal_or_timezone_token(&tok) {
        return false;
    }
    if tok.bytes().any(|b| b.is_ascii_digit())
        && (WEEK_EXACT_RE.is_match(&tok) || COURSE_WEEK_SUFFIX_RE.is_match(&tok))
    {
        return false;
    }
    if tok.contains("-class") && ROUTINE_CLASS_RE.is_match(&tok) {
        return false;
    }
    if has_operational_pollution_lower(&tok) {
        return false;
    }
    true
}

/// Pre-indexed `,.json.entity-canonical-dict.json` for O(1) `canonicalize_entity_slug` and `canonicalize_method_token`.
#[derive(Debug, Default)]
struct EntityCanonicalDict {
    typo_correction_map: HashMap<String, String>,
    target_key_map: HashMap<String, String>,
    target_alias_map: HashMap<String, String>,
    space_key_map: HashMap<String, String>,
    space_alias_map: HashMap<String, String>,
    legacy_to_v2_method_map: HashMap<String, Option<String>>,
}

impl EntityCanonicalDict {
    fn load(vault: &Path) -> Self {
        let dict_path =
            dir_by_id(vault, "poqfus22ai", "").join(",.json.entity-canonical-dict.json");
        let Ok(bytes) = fs::read(&dict_path) else {
            return Self::default();
        };
        let Ok(root) = serde_json::from_slice::<serde_json::Value>(&bytes) else {
            return Self::default();
        };
        let mut dict = Self::default();

        if let Some(typos) = root.get("typo_correction_map").and_then(|v| v.as_object()) {
            dict.typo_correction_map.reserve(typos.len());
            for (k, v) in typos {
                if let Some(vs) = v.as_str() {
                    dict.typo_correction_map.insert(k.clone(), vs.to_string());
                }
            }
        }

        let load_section = |section_name: &str,
                            key_map: &mut HashMap<String, String>,
                            alias_map: &mut HashMap<String, String>| {
            let Some(sec) = root.get(section_name).and_then(|v| v.as_object()) else {
                return;
            };
            key_map.reserve(sec.len());
            for (canon_k, meta) in sec {
                let canonical = meta
                    .get("canonical")
                    .and_then(|v| v.as_str())
                    .unwrap_or(canon_k.as_str())
                    .to_string();
                key_map.insert(canon_k.clone(), canonical.clone());
                for alias_field in ["en_aliases", "ko_aliases"] {
                    if let Some(arr) = meta.get(alias_field).and_then(|v| v.as_array()) {
                        for a in arr {
                            if let Some(as_str) = a.as_str() {
                                alias_map
                                    .entry(as_str.to_lowercase())
                                    .or_insert_with(|| canonical.clone());
                            }
                        }
                    }
                }
            }
        };

        load_section(
            "target_entities",
            &mut dict.target_key_map,
            &mut dict.target_alias_map,
        );
        load_section(
            "space_entities",
            &mut dict.space_key_map,
            &mut dict.space_alias_map,
        );

        if let Some(lmap) = root
            .get("allowed_methods")
            .and_then(|v| v.get("legacy_to_v2_method_map"))
            .and_then(|v| v.as_object())
        {
            dict.legacy_to_v2_method_map.reserve(lmap.len());
            for (k, v) in lmap {
                let mapped = v.as_str().map(String::from);
                dict.legacy_to_v2_method_map.insert(k.clone(), mapped);
            }
        }

        dict
    }

    fn lookup_entity_maps(&self, s: &str) -> Option<&str> {
        if let Some(v) = self.target_key_map.get(s) {
            return Some(v.as_str());
        }
        if let Some(v) = self.target_alias_map.get(s) {
            return Some(v.as_str());
        }
        if let Some(v) = self.space_key_map.get(s) {
            return Some(v.as_str());
        }
        if let Some(v) = self.space_alias_map.get(s) {
            return Some(v.as_str());
        }
        None
    }

    /// Exact port of `,.code-harness.yaml.py::canonicalize_entity_slug`.
    fn canonicalize_entity_slug(&self, raw: &str) -> String {
        let raw_s = raw.trim().to_lowercase();
        if raw_s.is_empty() {
            return String::new();
        }
        if let Some(fixed) = self.typo_correction_map.get(&raw_s) {
            return fixed.clone();
        }
        if let Some(canon) = self.lookup_entity_maps(&raw_s) {
            return canon.to_string();
        }

        let mut s = clean_scalar_token(raw).trim().to_lowercase();
        if s.is_empty() {
            return String::new();
        }
        if let Some(fixed) = self.typo_correction_map.get(&s) {
            s = fixed.clone();
        }
        if s.contains('+') {
            let mut parts: Vec<String> = Vec::new();
            for p in s.split('+') {
                if !p.trim().is_empty() {
                    let cp = self.canonicalize_entity_slug(p);
                    if !cp.is_empty() && !parts.contains(&cp) {
                        parts.push(cp);
                    }
                }
            }
            parts.sort();
            return parts.join("+");
        }
        if let Some(fixed) = self.typo_correction_map.get(&s) {
            return fixed.clone();
        }
        if let Some(canon) = self.lookup_entity_maps(&s) {
            return canon.to_string();
        }
        s
    }

    /// Exact port of `,.code-harness.yaml.py::canonicalize_method_token`.
    fn canonicalize_method_token(&self, raw: &str) -> Option<String> {
        let s = clean_scalar_token(raw)
            .trim()
            .trim_start_matches('@')
            .to_lowercase();
        if s.is_empty() || ABOLISHED_METHODS.binary_search(&s.as_str()).is_ok() {
            return None;
        }
        if let Some(mapped) = self.legacy_to_v2_method_map.get(&s) {
            return mapped
                .as_deref()
                .filter(|v| !v.is_empty())
                .map(String::from);
        }
        let s_under = s.replace('-', "_");
        if ALLOWED_METHODS.binary_search(&s_under.as_str()).is_ok() {
            return Some(s_under);
        }
        if ALLOWED_METHODS.binary_search(&s.as_str()).is_ok() {
            return Some(s);
        }
        None
    }
}

/// Exact port of `,.code-harness.yaml.py::_strip_collision_version`.
fn strip_collision_version(tok: &str) -> &str {
    let cleaned = tok.trim();
    if let Some(caps) = COLLISION_VER_SUFFIX_RE.captures(cleaned) {
        if let Some(base) = caps.get(1) {
            return base.as_str();
        }
    }
    cleaned
}

/// Exact port of `,.code-harness.yaml.py::parse_vault_filename` returning `Ok(is_pmest_v2)` or `Err(exact_value_error_msg)`.
fn parse_vault_filename_pmest_v2(
    stem_in: &str,
    dict: &EntityCanonicalDict,
) -> Result<bool, String> {
    let stem = stem_in.strip_suffix(".md").unwrap_or(stem_in);
    if !stem.starts_with(',') {
        return Err(format!(
            "Vault note filename must start with comma (','): {stem}"
        ));
    }
    let Some((body_without_type, info_part)) = stem.rsplit_once('.') else {
        return Err(format!(
            "Vault note filename must end with '.<type>': {stem}"
        ));
    };
    if info_part.contains(';') || body_without_type.is_empty() {
        return Err(format!(
            "Vault note filename must end with '.<type>' after facet segments: {stem}"
        ));
    }

    let info_low = info_part.trim().to_lowercase();
    let is_legacy_multi_semi = body_without_type.contains(";;")
        || body_without_type.contains(",,,")
        || body_without_type.contains(";,");

    let top_cat: String;

    if !is_legacy_multi_semi {
        if BANNED_AMBIGUOUS_TYPES
            .binary_search(&info_low.as_str())
            .is_ok()
            || !is_valid_type_value(&info_low)
        {
            return Err(format!(
                "Invalid or banned role type '{info_part}' (general notes must use '.note', banned={}) in {stem}",
                *BANNED_AMBIGUOUS_TYPES_PY_REPR
            ));
        }

        let Some(caps) = PMEST_V2_DOMAIN_RE.captures(body_without_type) else {
            return Err(format!("Invalid PMEST v2 domain prefix in {stem}"));
        };
        top_cat = caps
            .get(1)
            .map(|m| m.as_str().trim().to_lowercase())
            .unwrap_or_default();
        let mut rest = caps.get(3).map(|m| m.as_str()).unwrap_or("");

        let mut has_target = false;
        let mut has_space = false;
        let mut has_matter = false;
        let mut has_energy = false;
        let mut has_time = false;
        let mut has_alias = false;

        while let Some(after_open) = rest.strip_prefix('{') {
            let Some(end_brace) = after_open.find('}') else {
                return Err(format!("Unclosed '{{target}}' brace in {stem}"));
            };
            let tg_block = after_open[..end_brace].trim();
            for t_part in tg_block.split('+') {
                let t_clean = dict.canonicalize_entity_slug(t_part);
                if !t_clean.is_empty() && t_clean.split('+').any(|sub_t| !sub_t.is_empty()) {
                    has_target = true;
                }
            }
            rest = &after_open[end_brace + 1..];
        }

        if !rest.is_empty() {
            let first = rest.as_bytes()[0];
            if !matches!(first, b'~' | b';' | b'!' | b'=' | b'@' | b'$') {
                return Err(format!(
                    "Unexpected characters '{rest}' after domain/target in PMEST v2 filename {stem}"
                ));
            }

            let mut pairs: Vec<(char, &str)> = Vec::new();
            let mut cur_sep: Option<char> = None;
            let mut seg_start = 0usize;
            for (byte_idx, ch) in rest.char_indices() {
                if matches!(ch, '~' | ';' | '!' | '=' | '@' | '$') {
                    if let Some(prev_sep) = cur_sep {
                        pairs.push((prev_sep, &rest[seg_start..byte_idx]));
                    }
                    cur_sep = Some(ch);
                    seg_start = byte_idx + ch.len_utf8();
                }
            }
            if let Some(prev_sep) = cur_sep {
                pairs.push((prev_sep, &rest[seg_start..]));
            }

            let mut last_ord: u8 = 0;
            let mut raw_pmest_matter_segs: Vec<&str> = Vec::new();
            for (sep, val_slice) in pairs {
                let val_raw = val_slice.trim();
                if val_raw.is_empty() {
                    return Err(format!("Empty facet value after '{sep}' in {stem}"));
                }
                let cur_ord: u8 = match sep {
                    '~' => 1,
                    ';' => 2,
                    '!' => 3,
                    '=' => 4,
                    '@' => 5,
                    '$' => 6,
                    _ => unreachable!(),
                };
                if cur_ord < last_ord {
                    return Err(format!(
                        "PMEST v2 facet order violation ('{sep}' appeared after higher facet; must follow ~ -> ; -> ! -> = -> @ -> $) in {stem}"
                    ));
                }
                last_ord = cur_ord;

                if sep == ';' {
                    raw_pmest_matter_segs.push(val_raw);
                    continue;
                }

                // PMEST-KEBAB-AMP-DOLLAR-01: `$alias` non-tag descriptive slot (max 1; never leaks into matter/energy/method/tags).
                if sep == '$' {
                    if has_alias {
                        return Err(format!("Duplicate '$alias' slot in PMEST v2 filename {stem}"));
                    }
                    let al_clean = val_raw.trim_matches(['-', '_']);
                    if al_clean.is_empty() {
                        return Err(format!("Empty '$alias' slug in PMEST v2 filename {stem}"));
                    }
                    has_alias = true;
                    continue;
                }

                for sub_v in val_raw.split('+') {
                    if sep == '=' {
                        let t_raw = sub_v.trim().to_lowercase().replace('_', "-");
                        let t_collapsed = MULTI_DASH_RE.replace_all(&t_raw, "-");
                        let t_clean = t_collapsed.trim_matches('-');
                        if t_clean.is_empty()
                            || t_clean.contains("..")
                            || !t_clean
                                .bytes()
                                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
                            || !t_clean
                                .as_bytes()
                                .first()
                                .is_some_and(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
                        {
                            return Err(format!(
                                "Invalid '=T' time facet token '{sub_v}' in {stem} (must match [0-9a-z-]+ without '..')"
                            ));
                        }
                        has_time = true;
                        continue;
                    }
                    let sub_low = sub_v.trim().to_lowercase();
                    let v_clean = strip_collision_version(&sub_low);
                    if v_clean.is_empty() {
                        continue;
                    }
                    match sep {
                        '~' => {
                            let c_sp = dict.canonicalize_entity_slug(v_clean);
                            if c_sp.split('+').any(|sp_p| !sp_p.is_empty()) {
                                has_space = true;
                            }
                        }
                        '!' => {
                            for amp_e in v_clean.split('&') {
                                let replaced = amp_e.trim().replace('_', "-");
                                let collapsed = MULTI_DASH_RE.replace_all(&replaced, "-");
                                let e_clean = collapsed.trim_matches('-');
                                if !e_clean.is_empty() {
                                    has_energy = true;
                                }
                            }
                        }
                        '@' if dict.canonicalize_method_token(v_clean).is_none() => {
                            return Err(format!(
                                "Invalid or abolished '@{v_clean}' method/info token in {stem} (allowed={})",
                                *ALLOWED_METHODS_PY_REPR
                            ));
                        }
                        _ => {}
                    }
                }
            }

            if !raw_pmest_matter_segs.is_empty() {
                if top_cat == "routine" {
                    let combined = raw_pmest_matter_segs.join("+");
                    for sub_v in combined.split('+') {
                        let sub_low = sub_v.trim().to_lowercase();
                        let vc = strip_collision_version(&sub_low).replace(['.', '_'], "-");
                        let collapsed = MULTI_DASH_RE.replace_all(&vc, "-");
                        if !collapsed.trim_matches('-').is_empty() {
                            has_matter = true;
                            break;
                        }
                    }
                } else {
                    // For non-routine notes, `expand_pmest_v2_matter_raw` always yields
                    // at least one matter atom (falling back to `[subfields[0]]` or `["record"]`).
                    has_matter = true;
                }
            }
        }

        if !has_target && !has_matter && !has_energy && !has_space && !has_time {
            return Err(format!(
                "PMEST v2 filename must contain at least one '{{target}}', ';matter', or '!energy' facet: {stem}"
            ));
        }
    } else {
        // Legacy multi-semicolon mode: extract `top_cat` to enforce legacy prefix ban and return `is_pmest_v2 = false`.
        let cat_seg = body_without_type
            .split(';')
            .next()
            .unwrap_or(body_without_type);
        let cat_body = cat_seg.strip_prefix(',').unwrap_or(cat_seg);
        let first_tok = if let Some((l1, _)) = cat_body.split_once(",,,") {
            l1.split_once(",,").map_or(l1, |(t, _)| t)
        } else if let Some((t, _)) = cat_body.split_once(",,") {
            t
        } else {
            cat_body
        };
        top_cat = first_tok.trim().to_lowercase();
    }

    if top_cat == "skill" || top_cat == "occupation" {
        return Err(format!(
            "Legacy prefix ',{top_cat}' is prohibited in vault notes ({stem}). Use ',occ,,spec', ',occ,,work', ',occ,,hobby', or ',occ,,friends'."
        ));
    }

    Ok(!is_legacy_multi_semi)
}

/// Exact port of `,.py.audit.ruskill-and-py-tools.py::_canonical_outbox_norm`.
fn canonical_outbox_norm_with(rel_p: &str, paths: &RuskillPaths) -> String {
    let mut norm = rel_p
        .strip_prefix(paths.raw_prefix.as_str())
        .unwrap_or(rel_p)
        .to_string();
    if let Some(rest) = norm.strip_prefix("800.outbox/") {
        // R-FID-EXEMPT: retired-folder-guard
        norm = format!("{}{rest}", paths.outbox_prefix);
    }
    if norm.contains("/801.university/") {
        // R-FID-EXEMPT: retired-folder-guard
        norm = norm.replace(
            "/801.university/", // R-FID-EXEMPT: retired-folder-guard
            &format!("/{}/", paths.outbox_uni_name),
        );
    }
    if norm.contains("/801-") {
        norm = OUTBOX_LEGACY_EXT_RE
            .replace_all(&norm, "/481-$1")
            .into_owned();
    }
    norm
}

#[cfg(test)]
fn canonical_outbox_norm(rel_p: &str) -> String {
    canonical_outbox_norm_with(rel_p, &RuskillPaths::resolve(&find_vault_root()))
}

/// Zero-regex exact equivalent of `re.match(r"^#{1,2}\s+\S", bl) or re.match(r"^#{6,}\s+\S", bl)`.
#[inline]
fn is_prohibited_heading_line(line: &str) -> bool {
    if !line.starts_with('#') {
        return false;
    }
    let hashes = line.bytes().take_while(|&b| b == b'#').count();
    if !((1..=2).contains(&hashes) || hashes >= 6) {
        return false;
    }
    let rest = &line[hashes..];
    let trimmed = rest.trim_start();
    trimmed.len() < rest.len() && !trimmed.is_empty()
}

/// Single-pass extractor for the 6 audited YAML frontmatter keys, 100% identical to 6 calls to `extract_fm_values_from_trimmed_lines`.
#[derive(Default)]
struct FmFields {
    categories: Vec<String>,
    personalities: Vec<String>,
    types: Vec<String>,
    file_ids: Vec<String>,
    raw_source_ids: Vec<String>,
    tags: Vec<String>,
}

fn extract_all_fm_fields(lines: &[&str], need_extra: bool) -> FmFields {
    let mut fields = FmFields::default();
    let mut idx = 0usize;

    while idx < lines.len() {
        let s = lines[idx];
        let Some((key, raw_rhs)) = split_fm_key_val(s) else {
            idx += 1;
            continue;
        };

        let target: Option<&mut Vec<String>> = match key {
            "category" => Some(&mut fields.categories),
            "personality" => Some(&mut fields.personalities),
            "type" => Some(&mut fields.types),
            "file_id" if need_extra => Some(&mut fields.file_ids),
            "raw_source_id" if need_extra => Some(&mut fields.raw_source_ids),
            "tags" if need_extra => Some(&mut fields.tags),
            _ => None,
        };

        let Some(out) = target else {
            idx += 1;
            continue;
        };

        let val = strip_inline_comment(raw_rhs);
        if val.is_empty() {
            let mut j = idx + 1;
            while j < lines.len() {
                let sj = lines[j];
                if sj.is_empty() || sj.starts_with('#') {
                    j += 1;
                    continue;
                }
                if let Some(after_dash) = sj.strip_prefix('-') {
                    let iv = strip_inline_comment(after_dash.trim())
                        .trim_matches(|c| c == '"' || c == '\'');
                    if !iv.is_empty() {
                        out.push(iv.to_string());
                    }
                    j += 1;
                } else {
                    break;
                }
            }
            idx = j;
            continue;
        }

        if let Some(inner) = val.strip_prefix('[').and_then(|x| x.strip_suffix(']')) {
            for part in inner.split(',') {
                let pv = part.trim().trim_matches(|c| c == '"' || c == '\'');
                if !pv.is_empty() {
                    out.push(pv.to_string());
                }
            }
        } else {
            let sv = val.trim_matches(|c| c == '"' || c == '\'');
            if !sv.is_empty() {
                out.push(sv.to_string());
            }
        }
        idx += 1;
    }

    fields
}

/// Single-pass dual-extension Rayon directory walker matching `walk_dir_sorted_ext` for both `.md` and `.base` in one traversal.
fn walk_dir_sorted_md_and_base(dir: &Path, md_out: &mut Vec<PathBuf>, base_out: &mut Vec<PathBuf>) {
    let Ok(read_dir) = fs::read_dir(dir) else {
        return;
    };

    let mut subdirs: Vec<(String, PathBuf)> = Vec::new();
    let mut md_files: Vec<(String, PathBuf)> = Vec::new();
    let mut base_files: Vec<(String, PathBuf)> = Vec::new();

    for entry in read_dir.flatten() {
        let path = entry.path();
        let name = entry.file_name().to_string_lossy().into_owned();
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        if ft.is_dir() {
            if !is_py_excluded_dir(&name) {
                subdirs.push((name, path));
            }
        } else if name.ends_with(".md") {
            if ft.is_file() || (ft.is_symlink() && path.is_file()) {
                md_files.push((name, path));
            }
        } else if name.ends_with(".base") && (ft.is_file() || (ft.is_symlink() && path.is_file())) {
            base_files.push((name, path));
        }
    }

    md_files.sort_by(|a, b| a.0.cmp(&b.0));
    for (_, fp) in md_files {
        md_out.push(fp);
    }

    base_files.sort_by(|a, b| a.0.cmp(&b.0));
    for (_, fp) in base_files {
        base_out.push(fp);
    }

    subdirs.sort_by(|a, b| a.0.cmp(&b.0));
    if subdirs.len() > 1 {
        let child_vecs: Vec<(Vec<PathBuf>, Vec<PathBuf>)> = subdirs
            .par_iter()
            .map(|(_, sd)| {
                let mut sub_md = Vec::new();
                let mut sub_base = Vec::new();
                walk_dir_sorted_md_and_base(sd, &mut sub_md, &mut sub_base);
                (sub_md, sub_base)
            })
            .collect();
        for (sub_md, sub_base) in child_vecs {
            md_out.extend(sub_md);
            base_out.extend(sub_base);
        }
    } else if let Some((_, sd)) = subdirs.into_iter().next() {
        walk_dir_sorted_md_and_base(&sd, md_out, base_out);
    }
}

enum FmSlice<'a> {
    ReadErr,
    Missing,
    Malformed,
    Found(&'a str),
}

#[inline]
fn find_triple_dash(haystack: &[u8]) -> Option<usize> {
    haystack.windows(3).position(|w| w == b"---")
}

/// Read ONLY the YAML frontmatter slice of a `.md` file into a stack buffer (zero heap allocs on the 99.9% path),
/// falling back to `read_to_end` only if a valid frontmatter exceeds 8 KiB.
///
/// Exact byte-level match to `head.startswith("---")` + `head.split("---", 2)` because `b"---"` is pure ASCII
/// and can never appear inside multi-byte UTF-8 sequences.
fn with_frontmatter_only<R>(path: &Path, f: impl FnOnce(FmSlice<'_>) -> R) -> R {
    let Ok(mut file) = File::open(path) else {
        return f(FmSlice::ReadErr);
    };
    let mut stack_buf = [0u8; 8192];
    let mut filled = 0usize;
    let mut hit_eof = false;

    while filled < 3 {
        match file.read(&mut stack_buf[filled..]) {
            Ok(0) => {
                hit_eof = true;
                break;
            }
            Ok(n) => filled += n,
            Err(_) => return f(FmSlice::ReadErr),
        }
    }
    if filled < 3 || &stack_buf[..3] != b"---" {
        return f(FmSlice::Missing);
    }
    if let Some(rel_end) = find_triple_dash(&stack_buf[3..filled]) {
        let fm = String::from_utf8_lossy(&stack_buf[3..3 + rel_end]);
        return f(FmSlice::Found(&fm));
    }

    while !hit_eof && filled < stack_buf.len() {
        let prev = filled;
        match file.read(&mut stack_buf[filled..]) {
            Ok(0) => {
                hit_eof = true;
                break;
            }
            Ok(n) => {
                filled += n;
                let scan_from = prev.saturating_sub(2).max(3);
                if let Some(rel_end) = find_triple_dash(&stack_buf[scan_from..filled]) {
                    let fm = String::from_utf8_lossy(&stack_buf[3..scan_from + rel_end]);
                    return f(FmSlice::Found(&fm));
                }
            }
            Err(_) => return f(FmSlice::ReadErr),
        }
    }

    if hit_eof {
        return f(FmSlice::Malformed);
    }

    let mut full = Vec::with_capacity(16384);
    full.extend_from_slice(&stack_buf[..filled]);
    if file.read_to_end(&mut full).is_err() {
        return f(FmSlice::ReadErr);
    }
    if let Some(rel_end) = find_triple_dash(&full[3..]) {
        let fm = String::from_utf8_lossy(&full[3..3 + rel_end]);
        f(FmSlice::Found(&fm))
    } else {
        f(FmSlice::Malformed)
    }
}

struct CompleteItemOutcome {
    rel_path: String,
    zone: &'static str,
    dup_fid: Option<String>,
    dup_fid_insert_idx: usize,
    surface_leak: bool,
    legacy_raw_webchat_body: bool,
    issues: Vec<String>,
}

fn evaluate_zone_item_complete(
    item: ZoneWorkItem,
    dict: &EntityCanonicalDict,
    paths: &RuskillPaths,
) -> CompleteItemOutcome {
    if item.is_folder_note || item.is_struct_note {
        return with_frontmatter_only(&item.path, |fm_slice| {
            let mut struct_issues: Vec<String> = Vec::new();
            match fm_slice {
                FmSlice::ReadErr => {
                    return CompleteItemOutcome {
                        rel_path: String::new(),
                        zone: item.zone,
                        dup_fid: None,
                        dup_fid_insert_idx: 0,
                        surface_leak: false,
                        legacy_raw_webchat_body: false,
                        issues: Vec::new(),
                    };
                }
                FmSlice::Missing => {
                    struct_issues.push("missing YAML frontmatter".to_string());
                }
                FmSlice::Malformed => {
                    struct_issues.push("malformed YAML frontmatter delimiter".to_string());
                }
                FmSlice::Found(fm) => {
                    let fm_lines: Vec<&str> = fm.lines().map(str::trim).collect();
                    let fields = extract_all_fm_fields(&fm_lines, false);
                    struct_issues.extend(yaml_frontmatter_issues(fm));
                    if item.zone == "surface" && !fields.categories.is_empty() {
                        struct_issues.push(
                            "deprecated YAML key 'category' on structural note (use 'personality')"
                                .to_string(),
                        );
                    }
                    for sp_val in &fields.personalities {
                        if !is_valid_personality_value(sp_val) {
                            struct_issues.push(format!("invalid personality '{sp_val}'"));
                        }
                    }
                    if fields.types.is_empty() {
                        struct_issues
                            .push("missing 'type' in structural note frontmatter".to_string());
                    }
                    for st_val in &fields.types {
                        if !is_valid_type_value(st_val) {
                            struct_issues.push(format!("invalid or banned type '{st_val}'"));
                        }
                    }
                    if item.is_folder_note
                        && !fields.types.is_empty()
                        && !fields
                            .types
                            .iter()
                            .any(|t| t.eq_ignore_ascii_case("folder"))
                    {
                        struct_issues.push(format!(
                            "folder note must use type 'folder' (got {})",
                            py_str_list_repr(&fields.types)
                        ));
                    }
                    if item.file_name.starts_with(",.map.")
                        && !fields.types.is_empty()
                        && !fields.types.iter().any(|t| t.eq_ignore_ascii_case("moc"))
                    {
                        struct_issues.push(format!(
                            ",.map.* note must use type 'moc' (got {})",
                            py_str_list_repr(&fields.types)
                        ));
                    }
                }
            }
            CompleteItemOutcome {
                rel_path: if struct_issues.is_empty() {
                    String::new()
                } else {
                    item.rel_path
                },
                zone: item.zone,
                dup_fid: None,
                dup_fid_insert_idx: 0,
                surface_leak: false,
                legacy_raw_webchat_body: false,
                issues: struct_issues,
            }
        });
    }

    let raw_short = paths
        .raw_rel
        .split_once('/')
        .map_or(paths.raw_rel.as_str(), |(_, rest)| rest);
    let task_uni_prefix = format!("{}/", paths.task_uni_name);
    let areas_uni_low = paths.areas_uni_name.to_lowercase();
    let occ_name = paths
        .occ_prefix
        .trim_end_matches('/')
        .rsplit('/')
        .next()
        .unwrap_or("");

    let is_knowledge = paths
        .knowledge_roots
        .iter()
        .any(|kr| item.logical_rel.starts_with(kr.as_str()));
    let has_surface_leak = item.zone == "surface"
        && paths
            .surface_prefixes
            .iter()
            .any(|root| item.rel_path.starts_with(root.as_str()))
        && !is_surface_leak_exempt(&item.rel_path, paths);

    // Non-knowledge files (wiki, prompt, plan, resource) NEVER inspect markdown body:
    // read ONLY frontmatter bytes into a stack buffer for massive NTFS I/O & allocation savings.
    if !is_knowledge {
        return with_frontmatter_only(&item.path, |fm_slice| {
            let mut file_issues: Vec<String> = Vec::new();
            let mut dup_fid: Option<String> = None;
            let mut dup_fid_insert_idx = 0usize;

            if matches!(fm_slice, FmSlice::ReadErr) {
                return CompleteItemOutcome {
                    rel_path: String::new(),
                    zone: item.zone,
                    dup_fid: None,
                    dup_fid_insert_idx: 0,
                    surface_leak: has_surface_leak,
                    legacy_raw_webchat_body: false,
                    issues: Vec::new(),
                };
            }

            if has_surface_leak {
                file_issues.push(format!(
                    "visible surface .md leak (must reside in {raw_short}/)"
                ));
            }

            match fm_slice {
                FmSlice::ReadErr => unreachable!(),
                FmSlice::Missing => {
                    file_issues.push("missing YAML frontmatter".to_string());
                }
                FmSlice::Malformed => {
                    file_issues.push("malformed YAML frontmatter delimiter".to_string());
                }
                FmSlice::Found(fm) => {
                    let f = item.file_name.as_str();
                    let logical_rel = item.logical_rel.as_str();
                    let fm_lines: Vec<&str> = fm.lines().map(str::trim).collect();
                    let fields = extract_all_fm_fields(&fm_lines, true);

                    let fids: &[String] = if fields.file_ids.is_empty()
                        && item.zone == "raw"
                        && (logical_rel.starts_with(paths.resource_prefix.as_str())
                            || logical_rel.starts_with(paths.outbox_prefix.as_str()))
                    {
                        &fields.raw_source_ids
                    } else {
                        &fields.file_ids
                    };
                    if fids.is_empty() {
                        file_issues.push("missing file_id in frontmatter".to_string());
                    } else {
                        dup_fid = Some(fids[0].clone());
                        dup_fid_insert_idx = file_issues.len();
                    }

                    let yaml_issues = yaml_frontmatter_issues(fm);
                    if matches!(item.zone, "wiki" | "prompt") {
                        file_issues.extend(yaml_issues);
                    } else {
                        for extra_iss in yaml_issues {
                            if extra_iss.contains("deprecated YAML key")
                                || extra_iss.contains("prohibited empty list key 'type: []'")
                            {
                                file_issues.push(extra_iss);
                            }
                        }
                    }

                    for c_val in &fields.categories {
                        if !is_valid_category_value(c_val) {
                            file_issues.push(format!("invalid category '{c_val}'"));
                        }
                    }
                    for p_val in &fields.personalities {
                        if !is_valid_personality_value(p_val) {
                            let base_course = UNI_WEEK_SUFFIX_RE.replace(p_val, "");
                            if !(logical_rel.contains(task_uni_prefix.as_str())
                                && is_valid_personality_value(&base_course))
                            {
                                file_issues.push(format!("invalid personality '{p_val}'"));
                            }
                        }
                    }

                    for t_val in &fields.types {
                        if !is_valid_type_value(t_val) {
                            file_issues.push(format!("invalid or banned type '{t_val}'"));
                        }
                    }

                    if item.zone != "prompt" {
                        for tg_val in &fields.tags {
                            let tg_low = tg_val.to_lowercase();
                            if tg_low == "filmo" || tg_low.starts_with("filmo/") {
                                file_issues.push(format!("retired filmo tag '{tg_val}'"));
                                break;
                            }
                        }
                    }

                    if fm.contains("tags:") && fm.contains("webchat/promoted") {
                        file_issues.push("polluted tag: webchat/promoted".to_string());
                    }

                    let is_uni = logical_rel.contains(paths.task_uni_name.as_str())
                        || logical_rel.contains(paths.outbox_uni_name.as_str())
                        || logical_rel.contains(paths.areas_uni_name.as_str())
                        || f.contains(",university;")
                        || f.contains(",university,")
                        || fm.contains("filmo/university")
                        || logical_rel.contains(paths.work_uni_name.as_str());

                    if is_uni {
                        for &line_s in &fm_lines {
                            if line_s.starts_with('-')
                                && SCIENCE_PREFIXES.iter().any(|sp| line_s.contains(sp))
                            {
                                file_issues.push(format!(
                                    "forbidden science tag in uni note: {}",
                                    line_s.trim_start_matches('-').trim()
                                ));
                                break;
                            }
                        }
                        for up_val in &fields.personalities {
                            let up_low = up_val.trim().to_lowercase();
                            if matches!(
                                up_low.as_str(),
                                "natural-science"
                                    | "formal-science"
                                    | "applied-science"
                                    | "social-science"
                            ) || up_low == areas_uni_low
                            {
                                file_issues.push(format!(
                                    "forbidden academic science personality '{up_val}' in university note"
                                ));
                            }
                        }
                        if fm.contains("tags:")
                            && !fm_lines.iter().any(|&ln| {
                                let lbl = yaml_tag_label(ln);
                                lbl == "university" || lbl.starts_with("university/")
                            })
                        {
                            file_issues.push(
                                "missing parent tag 'university' in university note".to_string(),
                            );
                        }
                    }

                    let is_practice = logical_rel.contains(paths.practice_name.as_str())
                        || f.contains(",practice;")
                        || f.contains(",,practice;")
                        || f.contains(",,practice,");
                    let is_lifestyle = logical_rel.contains(paths.lifestyle_name.as_str())
                        || f.contains(",lifestyle;")
                        || f.contains(",,lifestyle;")
                        || f.contains(",,lifestyle,");
                    if is_practice
                        && fm_lines
                            .iter()
                            .any(|&ln| yaml_tag_label(ln) == "arts/practice")
                    {
                        file_issues.push(
                            "residual arts/practice tag in practice note (must be hobby/practice)"
                                .to_string(),
                        );
                    }
                    if is_lifestyle
                        && fm_lines
                            .iter()
                            .any(|&ln| yaml_tag_label(ln) == "arts/lifestyle")
                    {
                        file_issues.push(
                            "residual arts/lifestyle tag in lifestyle note (must be hobby/lifestyle)"
                                .to_string(),
                        );
                    }

                    let is_game_note = logical_rel.contains(paths.game_name.as_str())
                        || f.contains(",game;")
                        || f.contains(",,game;")
                        || f.contains(",,game,")
                        || f.contains(",,game{")
                        || f.contains(",,game~");
                    if is_game_note
                        && fm_lines
                            .iter()
                            .any(|&ln| yaml_tag_label(ln) == "hobby/game")
                    {
                        file_issues.push(
                            "residual hobby/game tag in game note (must be arts/game)".to_string(),
                        );
                    }
                }
            }

            let keep_path = dup_fid.is_some() || !file_issues.is_empty();
            CompleteItemOutcome {
                rel_path: if keep_path {
                    item.rel_path
                } else {
                    String::new()
                },
                zone: item.zone,
                dup_fid,
                dup_fid_insert_idx,
                surface_leak: has_surface_leak,
                legacy_raw_webchat_body: false,
                issues: file_issues,
            }
        });
    }

    let Ok(bytes) = fs::read(&item.path) else {
        // Matches Python: `surface_leak_count` increments before `try: read_text() except OSError: continue`,
        // while unreadable files do not emit violation entries.
        return CompleteItemOutcome {
            rel_path: String::new(),
            zone: item.zone,
            dup_fid: None,
            dup_fid_insert_idx: 0,
            surface_leak: has_surface_leak,
            legacy_raw_webchat_body: false,
            issues: Vec::new(),
        };
    };

    let f = item.file_name.as_str();
    let stem = item.stem.as_str();
    let logical_rel = item.logical_rel.as_str();
    let mut file_issues: Vec<String> = Vec::new();
    let mut dup_fid: Option<String> = None;
    let mut dup_fid_insert_idx = 0usize;
    let mut legacy_raw_webchat_body = false;

    if has_surface_leak {
        file_issues.push(format!(
            "visible surface .md leak (must reside in {raw_short}/)"
        ));
    }

    let is_comma_content_fn = f.starts_with(',')
        && !f.starts_with(",.")
        && !f.starts_with(",routine")
        && !f.starts_with(",tasknote")
        && !f.starts_with(",task")
        && !f.starts_with(",unbox");

    if is_knowledge && is_comma_content_fn {
        if f.contains(";;") || f.contains(",,,") || f.contains(";,") {
            file_issues.push(format!("legacy multi-char delimiter in filename '{f}'"));
        } else {
            match parse_vault_filename_pmest_v2(stem, dict) {
                Ok(is_pmest_v2) => {
                    if !is_pmest_v2 {
                        file_issues.push(format!("filename '{f}' is not PMEST v2 compliant"));
                    }
                }
                Err(exc) => {
                    file_issues.push(format!("invalid PMEST v2 filename: {exc}"));
                }
            }
        }
        if let Some((_, suffix)) = stem.rsplit_once('.') {
            let real_info = suffix.to_lowercase();
            if !is_valid_type_value(&real_info) {
                file_issues.push(format!("unrecognized or banned type suffix '{real_info}'"));
            }
        }
    }

    let text = String::from_utf8_lossy(&bytes);
    if !text.starts_with("---") {
        file_issues.push("missing YAML frontmatter".to_string());
    } else {
        let mut parts = text.splitn(3, "---");
        let _before = parts.next();
        let (Some(fm), Some(body_text)) = (parts.next(), parts.next()) else {
            file_issues.push("malformed YAML frontmatter delimiter".to_string());
            return CompleteItemOutcome {
                rel_path: item.rel_path,
                zone: item.zone,
                dup_fid: None,
                dup_fid_insert_idx: 0,
                surface_leak: has_surface_leak,
                legacy_raw_webchat_body: false,
                issues: file_issues,
            };
        };

        let fm_lines: Vec<&str> = fm.lines().map(str::trim).collect();
        let fields = extract_all_fm_fields(&fm_lines, true);

        let fids: &[String] = if fields.file_ids.is_empty()
            && item.zone == "raw"
            && (logical_rel.starts_with(paths.resource_prefix.as_str())
                || logical_rel.starts_with(paths.outbox_prefix.as_str()))
        {
            &fields.raw_source_ids
        } else {
            &fields.file_ids
        };
        if fids.is_empty() {
            file_issues.push("missing file_id in frontmatter".to_string());
        } else {
            dup_fid = Some(fids[0].clone());
            dup_fid_insert_idx = file_issues.len();
        }

        let yaml_issues = yaml_frontmatter_issues(fm);
        if matches!(item.zone, "wiki" | "prompt") || is_knowledge {
            file_issues.extend(yaml_issues);
        } else {
            for extra_iss in yaml_issues {
                if extra_iss.contains("deprecated YAML key")
                    || extra_iss.contains("prohibited empty list key 'type: []'")
                {
                    file_issues.push(extra_iss);
                }
            }
        }

        if is_knowledge && !fields.categories.is_empty() {
            file_issues.push(
                "deprecated YAML key 'category' on content note (use 'personality')".to_string(),
            );
        }
        for c_val in &fields.categories {
            if !is_valid_category_value(c_val) {
                file_issues.push(format!("invalid category '{c_val}'"));
            }
        }
        for p_val in &fields.personalities {
            if !is_valid_personality_value(p_val) {
                let base_course = UNI_WEEK_SUFFIX_RE.replace(p_val, "");
                if !(logical_rel.contains(task_uni_prefix.as_str())
                    && is_valid_personality_value(&base_course))
                {
                    file_issues.push(format!("invalid personality '{p_val}'"));
                }
            }
        }

        for t_val in &fields.types {
            if !is_valid_type_value(t_val) {
                file_issues.push(format!("invalid or banned type '{t_val}'"));
            }
        }
        if is_knowledge && fields.types.len() > 1 {
            file_issues.push(format!(
                "prohibited multiple type values on content note (must be 1:1 with suffix, got {})",
                py_str_list_repr(&fields.types)
            ));
        }
        if is_knowledge && is_comma_content_fn && fields.types.len() == 1 {
            if let Some((_, suf)) = stem.rsplit_once('.') {
                let suf_info = suf.to_lowercase();
                if fields.types[0].to_lowercase() != suf_info {
                    file_issues.push(format!(
                        "type '{}' does not match filename suffix '.{suf_info}.md'",
                        fields.types[0]
                    ));
                }
            }
        }

        if item.zone != "prompt" {
            for tg_val in &fields.tags {
                let tg_low = tg_val.to_lowercase();
                if tg_low == "filmo" || tg_low.starts_with("filmo/") {
                    file_issues.push(format!("retired filmo tag '{tg_val}'"));
                    break;
                }
            }
        }

        if fm.contains("tags:") && fm.contains("webchat/promoted") {
            file_issues.push("polluted tag: webchat/promoted".to_string());
        }

        let is_uni = logical_rel.contains(paths.task_uni_name.as_str())
            || logical_rel.contains(paths.outbox_uni_name.as_str())
            || logical_rel.contains(paths.areas_uni_name.as_str())
            || f.contains(",university;")
            || f.contains(",university,")
            || fm.contains("filmo/university")
            || logical_rel.contains(paths.work_uni_name.as_str());

        if is_uni {
            for &line_s in &fm_lines {
                if line_s.starts_with('-') && SCIENCE_PREFIXES.iter().any(|sp| line_s.contains(sp))
                {
                    file_issues.push(format!(
                        "forbidden science tag in uni note: {}",
                        line_s.trim_start_matches('-').trim()
                    ));
                    break;
                }
            }
            if is_knowledge && !fields.categories.is_empty() {
                file_issues.push(
                    "forbidden category key in university note (university notes omit category)"
                        .to_string(),
                );
            }
            for up_val in &fields.personalities {
                let up_low = up_val.trim().to_lowercase();
                if matches!(
                    up_low.as_str(),
                    "natural-science" | "formal-science" | "applied-science" | "social-science"
                ) || up_low == areas_uni_low
                {
                    file_issues.push(format!(
                        "forbidden academic science personality '{up_val}' in university note"
                    ));
                }
            }
            if fm.contains("tags:")
                && !fm_lines.iter().any(|&ln| {
                    let lbl = yaml_tag_label(ln);
                    lbl == "university" || lbl.starts_with("university/")
                })
            {
                file_issues.push("missing parent tag 'university' in university note".to_string());
            }
        }

        let is_occ = logical_rel.starts_with(paths.occ_prefix.as_str());
        let has_legacy_occ_prefix = f.starts_with(",skill,") || f.starts_with(",occupation;");
        if is_occ {
            let occ_sub = &logical_rel[paths.occ_prefix.len()..];
            if !occ_sub.contains('/') {
                file_issues.push(format!("prohibited root placement in {occ_name}"));
            }
            if has_legacy_occ_prefix {
                file_issues.push(format!(
                    "prohibited legacy prefix ',skill,' or ',occupation;' in {occ_name}"
                ));
            }
        } else if is_knowledge && has_legacy_occ_prefix {
            if item.zone == "surface" {
                file_issues.push(
                    "prohibited legacy prefix ',skill,' or ',occupation;' in knowledge note"
                        .to_string(),
                );
            } else {
                legacy_raw_webchat_body = true;
            }
        }

        let nofence_body: Cow<'_, str> = if is_knowledge {
            if body_text.contains("```") || body_text.contains("~~~") {
                Cow::Owned(strip_fenced_code(body_text))
            } else {
                Cow::Borrowed(body_text)
            }
        } else {
            Cow::Borrowed("")
        };

        if is_knowledge {
            if fm_lines.iter().any(|ln| ln.starts_with("unbox:")) {
                file_issues.push("deprecated YAML key 'unbox'".to_string());
            }
            for &wk in POLLUTED_WEBCHAT_KEYS {
                if fm_lines.iter().any(|ln| ln.starts_with(wk)) {
                    file_issues.push(format!(
                        "polluted webchat YAML key '{}'",
                        wk.trim_end_matches(':')
                    ));
                }
            }
            if !f.starts_with(",.log.")
                && (((nofence_body.contains("대화") || nofence_body.contains("무손실"))
                    && WEBCHAT_DUMP_RE.is_match(&nofence_body))
                    || (nofence_body.contains("##") && REAL_TURN_HEADER_RE.is_match(&nofence_body)))
            {
                file_issues.push(
                    "unconverted raw webchat/chatbot dialog dump or turn header in body"
                        .to_string(),
                );
            }
        }

        if is_occ && !is_uni {
            for &ln in &fm_lines {
                if ln.starts_with('-') {
                    let lbl = yaml_tag_label(ln);
                    if lbl.starts_with("skill/") {
                        file_issues.push(format!("prohibited legacy tag '{lbl}' in {occ_name}"));
                    }
                }
            }
        }

        let is_100_300 = logical_rel.starts_with(paths.vault_prefix.as_str())
            || logical_rel.starts_with(paths.areas_prefix.as_str());
        if is_100_300 {
            let is_oa_loc = logical_rel.contains(paths.fiction_prefix.as_str())
                && (logical_rel.starts_with("OA/") || logical_rel.contains("/OA/"))
                && f.ends_with(".location.md");
            let is_stock_rt = logical_rel.contains(paths.stock_prefix.as_str())
                && (f == "live-dashboard.latest.md"
                    || logical_rel.contains("/outcomes/")
                    || logical_rel.contains("/ledger/")
                    || logical_rel.contains("/logs/"));
            let is_novel_os = logical_rel.starts_with("_studio-projects/")
                || logical_rel.contains("/_studio-projects/");
            let is_media_sidecar =
                f.starts_with(",.webp.") || f.starts_with(",.png.") || f.starts_with(",.jpg.");

            if !(f.ends_with(".excalidraw.md")
                || is_oa_loc
                || is_stock_rt
                || is_novel_os
                || is_media_sidecar)
            {
                if nofence_body.lines().any(is_prohibited_heading_line) {
                    file_issues.push(format!(
                        "prohibited H1/H2/H6 heading in {}/{} body",
                        paths.surface_roots[1], paths.surface_roots[3]
                    ));
                }
                if nofence_body.contains("[^") && FOOTNOTE_SYNTAX_RE.is_match(&nofence_body) {
                    file_issues.push(format!(
                        "prohibited footnote syntax [^N] in {}/{} body",
                        paths.surface_roots[1], paths.surface_roots[3]
                    ));
                }
            }
        }

        let is_practice = logical_rel.contains(paths.practice_name.as_str())
            || f.contains(",practice;")
            || f.contains(",,practice;")
            || f.contains(",,practice,");
        let is_lifestyle = logical_rel.contains(paths.lifestyle_name.as_str())
            || f.contains(",lifestyle;")
            || f.contains(",,lifestyle;")
            || f.contains(",,lifestyle,");
        if is_practice
            && fm_lines
                .iter()
                .any(|&ln| yaml_tag_label(ln) == "arts/practice")
        {
            file_issues.push(
                "residual arts/practice tag in practice note (must be hobby/practice)".to_string(),
            );
        }
        if is_lifestyle
            && fm_lines
                .iter()
                .any(|&ln| yaml_tag_label(ln) == "arts/lifestyle")
        {
            file_issues.push(
                "residual arts/lifestyle tag in lifestyle note (must be hobby/lifestyle)"
                    .to_string(),
            );
        }

        let is_game_note = logical_rel.contains(paths.game_name.as_str())
            || f.contains(",game;")
            || f.contains(",,game;")
            || f.contains(",,game,")
            || f.contains(",,game{")
            || f.contains(",,game~");
        if is_game_note
            && fm_lines
                .iter()
                .any(|&ln| yaml_tag_label(ln) == "hobby/game")
        {
            file_issues
                .push("residual hobby/game tag in game note (must be arts/game)".to_string());
        }
    }

    let keep_path = dup_fid.is_some() || !file_issues.is_empty();
    CompleteItemOutcome {
        rel_path: if keep_path {
            item.rel_path
        } else {
            String::new()
        },
        zone: item.zone,
        dup_fid,
        dup_fid_insert_idx,
        surface_leak: has_surface_leak,
        legacy_raw_webchat_body,
        issues: file_issues,
    }
}

/// Complete, zero-FFI-chatter Rust implementation of `,.py.audit.ruskill-and-py-tools.py::audit_ruskill_compliance(limit)`.
///
/// Walks all 4 `.md` zones + `.base` files in a single parallel pass (combining surface `.md` and `.base`
/// discovery, loading `,.json.entity-canonical-dict.json` concurrently, and executing all per-file SSOT
/// validation rules across Rayon workers) before running the exact sequential duplicate-`file_id` mirror
/// check and `limit` truncation.
pub fn audit_ruskill_compliance_complete(
    vault: &Path,
    limit: usize,
) -> RuskillComplianceCompleteReport {
    if !vault.is_dir() {
        return RuskillComplianceCompleteReport::default();
    }
    let paths = RuskillPaths::resolve(vault);

    let raw_root = vault.join(&paths.raw_rel);
    let wiki_root = vault.join(&paths.wiki_rel);
    let prompt_root = vault.join(&paths.prompt_rel);
    let prop_bases_dir = &paths.prop_bases_dir;

    enum WalkSpec<'a> {
        Surface(&'a str),
        Raw,
        Wiki,
        Prompt,
        PropBases,
    }

    let walk_specs = [
        WalkSpec::Surface(paths.surface_roots[0].as_str()),
        WalkSpec::Surface(paths.surface_roots[1].as_str()),
        WalkSpec::Surface(paths.surface_roots[2].as_str()),
        WalkSpec::Surface(paths.surface_roots[3].as_str()),
        WalkSpec::Surface(paths.surface_roots[4].as_str()),
        WalkSpec::Raw,
        WalkSpec::Wiki,
        WalkSpec::Prompt,
        WalkSpec::PropBases,
    ];

    // Load canonical entity/method dictionary concurrently with all directory walks.
    let (entity_dict, walk_batches) = rayon::join(
        || EntityCanonicalDict::load(vault),
        || {
            walk_specs
                .par_iter()
                .map(|spec| {
                    let mut md_batch: Vec<(PathBuf, String, String, &'static str)> = Vec::new();
                    let mut base_batch: Vec<(PathBuf, String, bool)> = Vec::new();
                    match spec {
                        WalkSpec::Surface(sr) => {
                            let sp = vault.join(sr);
                            if sp.is_dir() {
                                let mut found_md: Vec<PathBuf> = Vec::new();
                                let mut found_base: Vec<PathBuf> = Vec::new();
                                walk_dir_sorted_md_and_base(&sp, &mut found_md, &mut found_base);
                                for fp in found_md {
                                    if let Ok(rel) = fp.strip_prefix(vault) {
                                        let rel_s = normalize_slash(&rel.to_string_lossy());
                                        md_batch.push((fp, rel_s.clone(), rel_s, "surface"));
                                    }
                                }
                                for fp in found_base {
                                    if let Ok(rel) = fp.strip_prefix(vault) {
                                        let rel_s = normalize_slash(&rel.to_string_lossy());
                                        base_batch.push((fp, rel_s, false));
                                    }
                                }
                            }
                        }
                        WalkSpec::Raw => {
                            if raw_root.is_dir() {
                                let mut found: Vec<PathBuf> = Vec::new();
                                walk_dir_sorted_ext(&raw_root, ".md", &[], &mut found);
                                for fp in found {
                                    if let Ok(rel) = fp.strip_prefix(vault) {
                                        let rel_s = normalize_slash(&rel.to_string_lossy());
                                        let logical_rel = if fp.parent() != Some(raw_root.as_path())
                                        {
                                            fp.strip_prefix(&raw_root)
                                                .ok()
                                                .map(|r| normalize_slash(&r.to_string_lossy()))
                                                .unwrap_or_else(|| rel_s.clone())
                                        } else {
                                            rel_s.clone()
                                        };
                                        md_batch.push((fp, rel_s, logical_rel, "raw"));
                                    }
                                }
                            }
                        }
                        WalkSpec::Wiki => {
                            if wiki_root.is_dir() {
                                let mut found: Vec<PathBuf> = Vec::new();
                                walk_dir_sorted_ext(&wiki_root, ".md", &[], &mut found);
                                for fp in found {
                                    if let Ok(rel) = fp.strip_prefix(vault) {
                                        let rel_s = normalize_slash(&rel.to_string_lossy());
                                        md_batch.push((fp, rel_s.clone(), rel_s, "wiki"));
                                    }
                                }
                            }
                        }
                        WalkSpec::Prompt => {
                            if prompt_root.is_dir() {
                                let mut found: Vec<PathBuf> = Vec::new();
                                walk_dir_sorted_ext(
                                    &prompt_root,
                                    ".md",
                                    &[
                                        paths.skill_log_name.as_str(),
                                        "921-900.log",
                                        "921-900.logs",
                                    ],
                                    &mut found,
                                );
                                for fp in found {
                                    if let Ok(rel) = fp.strip_prefix(vault) {
                                        let rel_s = normalize_slash(&rel.to_string_lossy());
                                        md_batch.push((fp, rel_s.clone(), rel_s, "prompt"));
                                    }
                                }
                            }
                        }
                        WalkSpec::PropBases => {
                            if prop_bases_dir.is_dir() {
                                if let Ok(read_dir) = fs::read_dir(prop_bases_dir) {
                                    let mut prop_files: Vec<(String, PathBuf)> = read_dir
                                        .flatten()
                                        .filter_map(|entry| {
                                            let name =
                                                entry.file_name().to_string_lossy().into_owned();
                                            if !name.ends_with(".base") {
                                                return None;
                                            }
                                            let path = entry.path();
                                            if path.is_file() {
                                                Some((name, path))
                                            } else {
                                                None
                                            }
                                        })
                                        .collect();
                                    prop_files.sort_by(|a, b| a.0.cmp(&b.0));
                                    for (_, fp) in prop_files {
                                        if let Ok(rel) = fp.strip_prefix(vault) {
                                            let rel_s = normalize_slash(&rel.to_string_lossy());
                                            base_batch.push((fp, rel_s, true));
                                        }
                                    }
                                }
                            }
                        }
                    }
                    (md_batch, base_batch)
                })
                .collect::<Vec<_>>()
        },
    );

    let mut raw_md_candidates: Vec<(PathBuf, String, String, &'static str)> = Vec::new();
    let mut base_candidates: Vec<(PathBuf, String, bool)> = Vec::new();
    for (md_b, base_b) in walk_batches {
        raw_md_candidates.extend(md_b);
        base_candidates.extend(base_b);
    }

    let mut seen_files: HashSet<String> = HashSet::with_capacity(raw_md_candidates.len());
    let mut raw_files_scanned = 0usize;
    let mut wiki_files_scanned = 0usize;
    let mut work_items: Vec<ZoneWorkItem> = Vec::with_capacity(raw_md_candidates.len());

    let outbox_note_name = format!("{}.md", paths.outbox_name);
    for (path, rel_path, logical_rel, zone) in raw_md_candidates {
        if !seen_files.insert(rel_path.clone()) {
            continue;
        }

        let file_name = path
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();
        let parent_name = path
            .parent()
            .and_then(|p| p.file_name())
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default();

        let is_folder_note = (file_name == format!("{parent_name}.md"))
            || (parent_name == paths.outbox_name && file_name == outbox_note_name);
        let is_plain_meta = matches!(
            file_name.as_str(),
            "VAULT.md"
                | "space.md"
                | "AGENTS.md"
                | "CLAUDE.md"
                | "GEMINI.md"
                | "CURSOR.md"
                | "CODEX.md"
                | "OPENCODE.md"
                | "GROK.md"
                | "README.md"
        )
            || file_name.starts_with(",.base.")
            || file_name.starts_with(",.md.,.ipynb.")
            || file_name.starts_with(",.digest.")
            || (file_name == "SKILL.md" && zone != "surface");
        let is_struct_note = file_name.starts_with(",.map.")
            || file_name.starts_with(",.ui.")
            || file_name.starts_with(",.dashboard.");

        if zone == "raw" {
            raw_files_scanned += 1;
        } else if zone == "wiki" {
            wiki_files_scanned += 1;
        }

        if is_plain_meta {
            continue;
        }

        let stem = Path::new(&file_name)
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();

        work_items.push(ZoneWorkItem {
            path,
            rel_path,
            logical_rel,
            file_name,
            stem,
            zone,
            is_folder_note,
            is_struct_note,
        });
    }

    let total_checked_md = work_items.len();
    let base_files_checked = base_candidates.len();

    // Evaluate all `.md` files and all `.base` files concurrently across Rayon workers.
    let (md_outcomes, base_violations): (Vec<CompleteItemOutcome>, Vec<BaseViolation>) =
        rayon::join(
            || {
                work_items
                    .into_par_iter()
                    .map(|item| evaluate_zone_item_complete(item, &entity_dict, &paths))
                    .collect()
            },
            || {
                base_candidates
                    .par_iter()
                    .filter_map(|(fp, rel_p, is_prop_base)| {
                        audit_single_base_file(fp, rel_p, *is_prop_base)
                    })
                    .collect()
            },
        );

    let mut wiki_violation_count = 0usize;
    let mut surface_leak_count = 0usize;
    let mut legacy_raw_webchat_body_count = 0usize;
    let mut all_violations: Vec<RuskillComplianceViolation> = Vec::new();
    let mut fid_first_seen: HashMap<String, String> = HashMap::with_capacity(total_checked_md);

    for mut outcome in md_outcomes {
        if outcome.surface_leak {
            surface_leak_count += 1;
        }
        if outcome.legacy_raw_webchat_body {
            legacy_raw_webchat_body_count += 1;
        }
        if let Some(fid) = outcome.dup_fid {
            match fid_first_seen.get(fid.as_str()) {
                None => {
                    fid_first_seen.insert(fid, outcome.rel_path.clone());
                }
                Some(prev_rel) => {
                    let norm_a = canonical_outbox_norm_with(&outcome.rel_path, &paths);
                    let norm_b = canonical_outbox_norm_with(prev_rel, &paths);
                    let name_a = norm_a.rsplit('/').next().unwrap_or(&norm_a);
                    let name_b = norm_b.rsplit('/').next().unwrap_or(&norm_b);
                    let is_outbox_ext_mirror = norm_a.starts_with(paths.outbox_uni_prefix.as_str())
                        && norm_b.starts_with(paths.outbox_uni_prefix.as_str())
                        && name_a == name_b;
                    let is_workpaper_deliverable_mirror = (norm_a
                        .starts_with(paths.workpaper_prefix.as_str())
                        || norm_a.starts_with(paths.outbox_prefix.as_str()))
                        && (norm_b.starts_with(paths.workpaper_prefix.as_str())
                            || norm_b.starts_with(paths.outbox_prefix.as_str()))
                        && name_a == name_b;
                    let is_mirror_pair =
                        norm_a == norm_b || is_outbox_ext_mirror || is_workpaper_deliverable_mirror;
                    if !is_mirror_pair {
                        outcome.issues.insert(
                            outcome.dup_fid_insert_idx,
                            format!("duplicate file_id '{fid}' (already on {prev_rel})"),
                        );
                    }
                }
            }
        }
        if !outcome.issues.is_empty() {
            if outcome.zone == "wiki" {
                wiki_violation_count += 1;
            }
            all_violations.push(RuskillComplianceViolation {
                path: outcome.rel_path,
                issues: outcome.issues,
            });
        }
    }

    let base_violation_count = base_violations.len();
    for bv in base_violations {
        all_violations.push(RuskillComplianceViolation {
            path: bv.path,
            issues: bv.issues,
        });
    }

    let total_checked = total_checked_md + base_files_checked;
    let total_violation_count = all_violations.len();
    if limit > 0 && all_violations.len() > limit {
        all_violations.truncate(limit);
    }
    let violations_count = all_violations.len();

    RuskillComplianceCompleteReport {
        total_checked,
        raw_files_scanned,
        wiki_files_scanned,
        wiki_violation_count,
        base_files_checked,
        base_violation_count,
        surface_leak_count,
        legacy_raw_webchat_body_notes_count: legacy_raw_webchat_body_count,
        total_violation_count,
        violations_count,
        violations: all_violations,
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
                "vault_audit_ruskill_{tag}_{}_{}",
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
    fn test_quote_comment_stripping_and_fenced_code() {
        assert!(is_double_quoted(
            "\"ruskcst013\"  # ,.ruskill.constitution.13-yaml-system-and-domain-frames"
        ));
        assert!(!is_double_quoted("unquoted_item"));
        assert!(!is_double_quoted("'single_quoted'"));

        let body = "### Valid H3\n```markdown\n# Heading inside fence\n## Also inside fence\n```\n~~~text\n# Tilde fence\n~~~\nBody text\n";
        let stripped = strip_fenced_code(body);
        assert!(!stripped.contains("# Heading inside fence"));
        assert!(!stripped.contains("# Tilde fence"));
        assert!(stripped.contains("### Valid H3"));
    }

    #[test]
    fn test_audit_ruskill_fast_all_checks_and_limit() {
        let tv = TempVault::new("all");
        let v = tv.path();
        let raw_rel = rel_by_id(v, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let sci_rel = rel_by_id(v, "j3q7hmbg0h", "100.Atlas/110.Science");
        let sci_name = name_by_id(v, "j3q7hmbg0h", "110.Science");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");
        let task_uni_name = name_by_id(v, "8eu8aje1jx", "411.Crawls");
        let wp_rel = rel_by_id(v, "9dtpca1c1d", "200.Docket/220.Work/222.Drafts");

        let raw_sci = v.join(&raw_rel).join(&sci_rel);
        let raw_uni = v.join(&raw_rel).join(&res_rel).join(&task_uni_name);
        let surf_vault = v.join(&sci_rel);
        let surf_workpaper = v.join(&wp_rel);
        let excluded_dir = v.join("410.legacy-archive"); // R-FID-EXEMPT: retired-folder-guard
        fs::create_dir_all(&raw_sci).unwrap();
        fs::create_dir_all(&raw_uni).unwrap();
        fs::create_dir_all(&surf_vault).unwrap();
        fs::create_dir_all(&surf_workpaper).unwrap();
        fs::create_dir_all(&excluded_dir).unwrap();

        // Excluded dir should not be scanned at all.
        fs::write(
            excluded_dir.join(",ignored.note.md"),
            "---\nform: bad\nfile_id: dup1234567\n---\n# Bad\n",
        )
        .unwrap();

        // Clean note with heading inside fenced code block -> ZERO issues.
        fs::write(
            raw_sci.join(",n_sci,,phys;clean.note.md"),
            "---\ntitle: \"Clean\"\nfile_id: \"cln1234567\"\ntype:\n  - \"note\"\ntags:\n  - \"natural-science/physics\"\n---\n### 1. Intro\n```md\n# Code H1\n```\n",
        )
        .unwrap();

        // Note 1: deprecated keys (`form`, `spaced-repetition`), unquoted `file_id`, unquoted list item, retired `filmo/vt`, H1 heading, duplicate file_id.
        fs::write(
            raw_sci.join(",arts,,vt;bad1.note.md"),
            "---\ntitle: \"Bad1\"\nfile_id: dup1234567\nform: \"guide\"\nspaced-repetition: \"2026-11-20\"\ntags:\n  - \"filmo/vt\"\n  - unquoted_tag\n---\n# Forbidden H1\n",
        )
        .unwrap();

        // Note 2: university note with science prefix tag + duplicate file_id + `info:` deprecated key + H2 heading.
        fs::write(
            raw_uni.join(",university;eng_math.note.md"),
            "---\ntitle: \"EngMath\"\nfile_id: \"dup1234567\"\ninfo: \"lecture\"\ntags:\n  - \"formal-science/math\"\n---\n## Forbidden H2\n",
        )
        .unwrap();

        // Surface allowed folder note (NOT a leak).
        fs::write(
            surf_vault.join(format!("{sci_name}.md")),
            "---\ntitle: \"Science\"\nfile_id: \"fld1100001\"\ntype: \"folder\"\n---\n# Folder H1 Allowed\n",
        )
        .unwrap();

        // Surface leak: regular .md in surface vault dir.
        fs::write(
            surf_vault.join("leaked.md"),
            "---\ntitle: \"Leak\"\nfile_id: \"lek1234567\"\n---\n",
        )
        .unwrap();

        // Exempt workpaper .md (NOT a surface leak).
        fs::write(
            surf_workpaper.join("draft.md"),
            "---\ntitle: \"Draft\"\nfile_id: \"drf1234567\"\n---\n",
        )
        .unwrap();

        let full = audit_ruskill_fast(v, 0);
        assert_eq!(full.scanned_files, 6);
        assert_eq!(full.deprecated_key_hits.len(), 3); // form, spaced-repetition, info
        assert_eq!(full.retired_tag_hits.len(), 2); // filmo/vt + formal-science/math in uni
        assert_eq!(full.unquoted_issues.len(), 2); // file_id + unquoted_tag
        assert_eq!(full.h1_h2_hits.len(), 2); // bad1 + eng_math (NOT clean, NOT folder note)
        assert_eq!(full.surface_leak_hits, vec![format!("{sci_rel}/leaked.md")]);
        assert_eq!(full.duplicate_file_ids.len(), 1);
        assert_eq!(full.duplicate_file_ids.get("dup1234567").unwrap().len(), 2);
        assert_eq!(full.total_issues, 3 + 2 + 2 + 2 + 1 + 1);

        // With limit = 1, vectors are capped to 1 while scanned_files and total_issues remain exact!
        let capped = audit_ruskill_fast(v, 1);
        assert_eq!(capped.scanned_files, 6);
        assert_eq!(capped.total_issues, full.total_issues);
        assert_eq!(capped.deprecated_key_hits.len(), 1);
        assert_eq!(capped.retired_tag_hits.len(), 1);
        assert_eq!(capped.unquoted_issues.len(), 1);
        assert_eq!(capped.h1_h2_hits.len(), 1);
        assert_eq!(capped.surface_leak_hits.len(), 1);
        assert_eq!(capped.duplicate_file_ids.len(), 1);
    }

    #[test]
    fn test_yaml_frontmatter_issues_exact_parity() {
        let fm = "\n\
title: \"Good\"\n\
file_id: bare123456\n\
form: []\n\
info: \"legacy\"\n\
type: [ ]\n\
empty_scalar:\n\
empty_quotes: \"\"\n\
spaced-repetition: \"2026-11-26\"\n\
tags:\n\
  - \"good/tag\"  # inline comment allowed\n\
  - bad_unquoted_tag\n\
";
        let issues = yaml_frontmatter_issues(fm);
        assert_eq!(
            issues,
            vec![
                "file_id not in double quotes".to_string(),
                "deprecated YAML key 'form' (use 'type')".to_string(),
                "prohibited empty list key 'form: []' (omit key when empty)".to_string(),
                "deprecated YAML key 'info' (use 'type')".to_string(),
                "prohibited empty list key 'type: []' (omit key when empty)".to_string(),
                "empty YAML key 'empty_scalar'".to_string(),
                "empty YAML key 'empty_quotes'".to_string(),
                "deprecated key 'spaced-repetition' still has a value".to_string(),
                "list item not in double quotes: - bad_unquoted_tag".to_string(),
            ]
        );

        let sr_list = "spaced-repetition:\n  - \"2026-11-26\"\n";
        assert_eq!(
            yaml_frontmatter_issues(sr_list),
            vec!["deprecated key 'spaced-repetition' still has a value".to_string()]
        );

        let clean =
            "title: \"Ok\"\nfile_id: \"ok12345678\"\nids_outlink:\n  - \"ruskcst013\"  # comment\n";
        assert!(yaml_frontmatter_issues(clean).is_empty());
    }

    #[test]
    fn test_audit_py_tools_adoption() {
        let tv = TempVault::new("py_tools");
        let v = tv.path();

        // Missing directory returns empty default cleanly.
        assert_eq!(audit_py_tools_adoption(v), PyToolsAdoptionReport::default());

        let v100 = name_by_id(v, "dttqnjmvhe", "100.Atlas");
        let code_dir = dir_by_id(v, "jykjezukut", "");
        fs::create_dir_all(&code_dir).unwrap();

        // Excluded scripts still increment `checked`!
        fs::write(
            code_dir.join(",.py.graph.color-and-map.py"),
            format!("p = '{v100}/x.md'; open(p, 'w')\n"),
        )
        .unwrap();
        fs::write(
            code_dir.join(",.py.setting.graph.colors.py"),
            format!("p = '{v100}/y.md'; p.write_text('hi')\n"),
        )
        .unwrap();

        // Compliant via gen_vault_note_from_title / gen_file / load_frame
        fs::write(
            code_dir.join(",.py.z_compliant.py"),
            format!("# writes to {v100} via write_text and gen_vault_note_from_title\n"),
        )
        .unwrap();
        fs::write(
            code_dir.join(",.py.a_compliant.py"),
            format!("# writes to {v100} via open( and load_frame\n"),
        )
        .unwrap();

        // Bypassing scripts
        fs::write(
            code_dir.join(",.py.z_bypass.py"),
            format!("target = '{v100}/note.md'\nopen(target, 'w').write('raw')\n"),
        )
        .unwrap();
        fs::write(
            code_dir.join(",.py.a_bypass.py"),
            format!("Path('{v100}/note.md').write_text('raw')\n"),
        )
        .unwrap();

        // Non-writing script (checked, neither compliant nor bypassing)
        fs::write(
            code_dir.join(",.py.readonly.py"),
            format!("print('{v100} read only')\n"),
        )
        .unwrap();

        // Non-.py file ignored completely
        fs::write(code_dir.join("notes.txt"), format!("{v100} write_text")).unwrap();

        let rep = audit_py_tools_adoption(v);
        assert_eq!(rep.checked, 7);
        assert_eq!(
            rep.compliant,
            vec![
                ",.py.a_compliant.py".to_string(),
                ",.py.z_compliant.py".to_string(),
            ]
        );
        assert_eq!(
            rep.bypassing,
            vec![
                ",.py.a_bypass.py".to_string(),
                ",.py.z_bypass.py".to_string(),
            ]
        );
        let _ = serde_json::to_string(&rep).unwrap();
    }

    #[test]
    fn test_audit_base_files_fast() {
        let tv = TempVault::new("bases");
        let v = tv.path();

        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let sci_rel = rel_by_id(v, "j3q7hmbg0h", "100.Atlas/110.Science");
        let sci_name = name_by_id(v, "j3q7hmbg0h", "110.Science");
        let prop_rel = rel_by_id(v, "ncunbmn3io", "");
        let surf_dir = v.join(&sci_rel);
        let prop_dir = v.join(&prop_rel);
        let excl_dir = v.join(&v100).join("410.legacy-archive"); // R-FID-EXEMPT: retired-folder-guard
        fs::create_dir_all(&surf_dir).unwrap();
        fs::create_dir_all(&prop_dir).unwrap();
        fs::create_dir_all(&excl_dir).unwrap();

        // Excluded dir should not be counted
        fs::write(excl_dir.join(",.base.ignored.base"), "not_views: true\n").unwrap();

        // 1. Canonical SURF layout in surface `,.base.*` (plus cards view exempt from table layout)
        fs::write(
            surf_dir.join(format!(",.base.{sci_name}.base")),
            concat!(
                "views:\n",
                "  - type: table\n",
                "    name: \"All\"\n",
                "    order:\n",
                "      - file.name\n",
                "      - personality\n",
                "      - target\n",
                "      - space\n",
                "      - matter\n",
                "      - energy\n",
                "      - method\n",
                "      - type\n",
                "      - modified_date\n",
                "      - created_date\n",
                "    columnSize:\n",
                "      file.name: 340\n",
                "      note.personality: 130\n",
                "      note.target: 135\n",
                "      note.space: 110\n",
                "      note.matter: 210\n",
                "      note.energy: 115\n",
                "      note.method: 105\n",
                "      note.type: 80\n",
                "      note.modified_date: 134\n",
                "      note.created_date: 127\n",
                "  - type: cards\n",
                "    name: \"Cards\"\n",
                "    order: []\n",
            ),
        )
        .unwrap();

        // 2. Non-canonical surface `,.base.*` with retired columns in order & columnSize
        fs::write(
            surf_dir.join(",.base.broken.base"),
            concat!(
                "views:\n",
                "  - type: table\n",
                "    name: \"BadView\"\n",
                "    order:\n",
                "      - file.name\n",
                "      - info\n",
                "      - form\n",
                "    columnSize:\n",
                "      file.name: 300\n",
                "      note.category: 100\n",
            ),
        )
        .unwrap();

        // 3. Non-`,.base.` custom surface base: table layout exempt, only retired cols checked -> clean!
        fs::write(
            surf_dir.join(",base;custom.base"),
            concat!(
                "views:\n",
                "  - type: table\n",
                "    name: \"Custom\"\n",
                "    order: [file.name, tags]\n",
            ),
        )
        .unwrap();

        // 4. Missing `views` list
        fs::write(surf_dir.join("noviews.base"), "filters:\n  and: []\n").unwrap();

        // 5. Invalid YAML (tab indentation)
        fs::write(surf_dir.join("badtab.base"), "views:\n\t- type: table\n").unwrap();

        // 6. Canonical STD prop base in `912-009-001.bases`
        fs::write(
            prop_dir.join(",.base.ok.base"),
            concat!(
                "views:\n",
                "  - type: table\n",
                "    name: all\n",
                "    order:\n",
                "      - file.name\n",
                "      - aliases\n",
                "      - tags\n",
                "      - type\n",
                "      - created_date\n",
                "      - modified_date\n",
                "    columnSize:\n",
                "      file.name: 300\n",
                "      note.aliases: 145\n",
                "      note.tags: 228\n",
                "      note.type: 84\n",
                "      note.created_date: 134\n",
                "      note.modified_date: 127\n",
            ),
        )
        .unwrap();

        // 7. Prop base using SURF layout (NOT allowed in prop_bases_dir, only STD allowed!)
        fs::write(
            prop_dir.join(",.base.wrong_surf.base"),
            concat!(
                "views:\n",
                "  - type: table\n",
                "    name: surf_in_prop\n",
                "    order: [file.name, personality, target, space, matter, energy, method, type, modified_date, created_date]\n",
                "    columnSize: {file.name: 340, note.personality: 130, note.target: 135, note.space: 110, note.matter: 210, note.energy: 115, note.method: 105, note.type: 80, note.modified_date: 134, note.created_date: 127}\n",
            ),
        )
        .unwrap();

        let rep = audit_base_files_fast(v);
        assert_eq!(rep.checked, 7);
        assert_eq!(rep.violations.len(), 4);

        let by_path: HashMap<&str, &Vec<String>> = rep
            .violations
            .iter()
            .map(|bv| (bv.path.as_str(), &bv.issues))
            .collect();

        assert_eq!(
            by_path
                .get(format!("{sci_rel}/,.base.broken.base").as_str())
                .unwrap(),
            &&vec![
                "retired column 'info' in view 'BadView' order".to_string(),
                "retired column 'form' in view 'BadView' order".to_string(),
                "retired column 'note.category' in view 'BadView' columnSize".to_string(),
                "non-canonical PMEST v2 table layout in view 'BadView'".to_string(),
            ]
        );
        assert_eq!(
            by_path
                .get(format!("{sci_rel}/noviews.base").as_str())
                .unwrap(),
            &&vec!["missing 'views' list in .base file".to_string()]
        );
        assert!(by_path
            .get(format!("{sci_rel}/badtab.base").as_str())
            .unwrap()[0]
            .starts_with("invalid .base YAML:"));
        assert_eq!(
            by_path
                .get(format!("{prop_rel}/,.base.wrong_surf.base").as_str())
                .unwrap(),
            &&vec!["non-canonical PMEST v2 table layout in view 'surf_in_prop'".to_string()]
        );
        let _ = serde_json::to_string(&rep).unwrap();
    }

    #[test]
    fn test_scan_ruskill_compliance_zones_full_parity() {
        let tv = TempVault::new("zones");
        let v = tv.path();

        let sci_rel = rel_by_id(v, "j3q7hmbg0h", "100.Atlas/110.Science");
        let sci_name = name_by_id(v, "j3q7hmbg0h", "110.Science");
        let wp_rel = rel_by_id(v, "9dtpca1c1d", "200.Docket/220.Work/222.Drafts");
        let raw_rel = rel_by_id(v, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let spec_rel = rel_by_id(v, "hx0dyz5su3", "100.Atlas/150.Practice/151.Expertise");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");
        let task_uni_name = name_by_id(v, "8eu8aje1jx", "411.Crawls");
        let practice_rel = rel_by_id(v, "pract321fn", "300.Field/320.Lounge/324.Practice");
        let lifestyle_rel = rel_by_id(v, "m7ya9m0kgp", "300.Field/320.Lounge/322.Culture");
        let game_rel = rel_by_id(v, "04wq12dbkv", "300.Field/320.Lounge/321.Media");
        let stock_rel = rel_by_id(v, "3j8i3c9p", "");
        let wiki_rel = rel_by_id(v, "llmwikikb1", "");
        let ruskill_rel = rel_by_id(v, "rusk1llfd7", "");
        let skill_log_rel = rel_by_id(v, "v3rbn6790m", "");

        let surf_vault = v.join(&sci_rel);
        let surf_wp = v.join(&wp_rel);
        let raw_root = v.join(&raw_rel);
        let raw_sci = raw_root.join(&sci_rel);
        let raw_occ = raw_root.join(&spec_rel);
        let raw_uni = raw_root.join(&res_rel).join(&task_uni_name);
        let raw_practice = raw_root.join(&practice_rel);
        let raw_lifestyle = raw_root.join(&lifestyle_rel);
        let raw_game = raw_root.join(&game_rel);
        let raw_stock = raw_root.join(&stock_rel).join("logs");
        let wiki_root = v.join(&wiki_rel);
        let prompt_skill = v.join(&ruskill_rel);
        let prompt_log = v.join(&skill_log_rel);

        for d in [
            &surf_vault,
            &surf_wp,
            &raw_sci,
            &raw_occ,
            &raw_uni,
            &raw_practice,
            &raw_lifestyle,
            &raw_game,
            &raw_stock,
            &wiki_root,
            &prompt_skill,
            &prompt_log,
        ] {
            fs::create_dir_all(d).unwrap();
        }

        // Surface folder note + struct note + surface leak + exempt workpaper with `unbox:` (NOT knowledge!)
        fs::write(
            surf_vault.join(format!("{sci_name}.md")),
            "---\ntitle: \"Sci\"\nfile_id: \"fld001\"\ntype:\n  - \"folder\"\n---\n",
        )
        .unwrap();
        fs::write(
            surf_vault.join(format!(",.map.{sci_name}.md")),
            "---\ntitle: \"Map\"\nfile_id: \"map001\"\ntype:\n  - \"moc\"\n---\n",
        )
        .unwrap();
        fs::write(
            surf_vault.join("leaked.md"),
            "---\ntitle: \"Leak\"\nfile_id: \"lek001\"\n---\n",
        )
        .unwrap();
        fs::write(
            surf_wp.join("draft.md"),
            "---\ntitle: \"WP\"\nfile_id: \"wp0001\"\nunbox: \"legacy\"\n---\n",
        )
        .unwrap();

        // Direct child of 941.raw: `logical_rel` must stay full `rel_path`! Also AGENTS.md plain meta counted in raw_files_scanned.
        fs::write(
            raw_root.join(",.raw.overview.md"),
            "---\ntitle: \"RawOverview\"\nfile_id: \"raw000\"\n---\n",
        )
        .unwrap();
        fs::write(raw_root.join("AGENTS.md"), "# agents\n").unwrap();

        // Knowledge note with unbox, polluted webchat keys, webchat/promoted tag, H6 heading, footnote, webchat dump body
        fs::write(
            raw_sci.join(",n_sci,,phys;bad.note.md"),
            "---\ntitle: \"Bad\"\nfile_id: \"bad001\"\nunbox: \"yes\"\nsite: \"chatgpt\"\nconversation_id: \"c1\"\nmessage_count: \"5\"\ntags:\n  - \"webchat/promoted\"\n---\n```md\n# Fence H1 ignored\n[^1]\n### User:\n```\n###### Bad H6\nRef[^2]\n### Assistant:\nHello\n",
        )
        .unwrap();

        // 150.occupation note with legacy `skill/` tag
        fs::write(
            raw_occ.join(",occ,,spec;rust.note.md"),
            "---\ntitle: \"Rust\"\nfile_id: \"occ001\"\ntags:\n  - \"skill/rust\"\n---\n### Good H3\n",
        )
        .unwrap();

        // Stock runtime log exempt from H1/H2/H6 & footnote checks!
        fs::write(
            raw_stock.join("run.md"),
            "---\ntitle: \"Log\"\nfile_id: \"stk001\"\n---\n# Allowed Stock H1\nFoot[^1]\n",
        )
        .unwrap();

        // University raw note using raw_source_id fallback, forbidden science tag, missing parent university tag
        fs::write(
            raw_uni.join("lecture.md"),
            "---\ntitle: \"Lec\"\nraw_source_id: \"uni001\"\ntags:\n  - \"formal-science/math\"\n---\n",
        )
        .unwrap();

        // Practice / lifestyle / media residual tags
        fs::write(
            raw_practice.join(",hobby,,practice;scale.note.md"),
            "---\ntitle: \"Practice\"\nfile_id: \"prc001\"\ntags:\n  - \"arts/practice\"\n---\n",
        )
        .unwrap();
        fs::write(
            raw_lifestyle.join(",hobby,,lifestyle;coat.note.md"),
            "---\ntitle: \"Lifestyle\"\nfile_id: \"lfs001\"\ntags:\n  - \"arts/lifestyle\"\n---\n",
        )
        .unwrap();
        fs::write(
            raw_game.join(",arts,,game{example_title};guide.note.md"),
            "---\ntitle: \"Game\"\nfile_id: \"gam001\"\ntags:\n  - \"hobby/game\"\n---\n",
        )
        .unwrap();

        // Wiki note + README plain meta counted in wiki_files_scanned
        fs::write(
            wiki_root.join("index.md"),
            "---\ntitle: \"Wiki\"\nfile_id: \"wik001\"\n---\n",
        )
        .unwrap();
        fs::write(wiki_root.join("README.md"), "# readme\n").unwrap();

        // Prompt skill note + SKILL.md plain meta + excluded 921-900.logs & legacy 921-900.log files
        fs::write(
            prompt_skill.join(",.ruskill.test.md"),
            "---\ntitle: \"Rule\"\nfile_id: \"rus001\"\n---\n",
        )
        .unwrap();
        fs::write(prompt_skill.join("SKILL.md"), "# skill meta\n").unwrap();
        fs::write(prompt_log.join("changelog.md"), "no fm ignored\n").unwrap();
        let legacy_prompt_log = v.join("900.maintenance/920.prompt/921.skill/921-900.log");
        fs::create_dir_all(&legacy_prompt_log).unwrap();
        fs::write(legacy_prompt_log.join("legacy-changelog.md"), "no fm ignored\n").unwrap();

        let scan = scan_ruskill_compliance_zones(v);
        // Raw: overview + AGENTS + bad + occ + finance + proj + practice + lifestyle + media = 9 (1 plain meta)
        assert_eq!(scan.raw_files_scanned, 9);
        // Wiki: index + README = 2 (1 plain meta)
        assert_eq!(scan.wiki_files_scanned, 2);
        // Checked md: 4 surface + 8 raw + 1 wiki + 1 prompt = 14
        assert_eq!(scan.total_checked_md, 14);
        assert_eq!(scan.entries.len(), 14);

        let by_rel: HashMap<&str, &RuskillZoneEntry> = scan
            .entries
            .iter()
            .map(|e| (e.rel_path.as_str(), e))
            .collect();

        // Both 921-900.logs AND legacy 921-900.log excluded
        assert!(!by_rel.contains_key(format!("{skill_log_rel}/changelog.md").as_str()));
        assert!(!by_rel.contains_key("900.maintenance/920.prompt/921.skill/921-900.log/legacy-changelog.md"));

        // Surface checks
        assert!(by_rel[format!("{sci_rel}/{sci_name}.md").as_str()].is_folder_note);
        assert!(!by_rel[format!("{sci_rel}/{sci_name}.md").as_str()].has_surface_leak);
        assert!(by_rel[format!("{sci_rel}/,.map.{sci_name}.md").as_str()].is_struct_note);
        assert!(by_rel[format!("{sci_rel}/leaked.md").as_str()].has_surface_leak);

        // Workpaper exempt from surface leak AND `unbox:` gated on `is_knowledge` (false here!)
        let wp = by_rel[format!("{wp_rel}/draft.md").as_str()];
        assert!(!wp.has_surface_leak);
        assert!(!wp.is_knowledge);
        assert!(!wp.has_unbox_key);

        // Direct child of 941.raw preserves full rel_path as logical_rel
        let raw_ov = by_rel[format!("{raw_rel}/,.raw.overview.md").as_str()];
        assert_eq!(raw_ov.logical_rel, raw_ov.rel_path);

        // Knowledge bad note checks
        let bad = by_rel[format!("{raw_rel}/{sci_rel}/,n_sci,,phys;bad.note.md").as_str()];
        assert!(bad.is_knowledge);
        assert!(bad.has_unbox_key);
        assert_eq!(
            bad.has_polluted_webchat_keys,
            vec![
                "site".to_string(),
                "conversation_id".to_string(),
                "message_count".to_string(),
            ]
        );
        assert!(bad.has_webchat_promoted_tag);
        assert!(bad.has_prohibited_heading_100_300);
        assert!(bad.has_footnote_syntax_100_300);
        assert!(bad.has_webchat_dump_body);

        // Occupation legacy skill tag
        let occ = by_rel[format!("{raw_rel}/{spec_rel}/,occ,,spec;rust.note.md").as_str()];
        assert_eq!(occ.has_legacy_occ_skill_tag, vec!["skill/rust".to_string()]);

        // Stock log exempt from H1 & footnote
        let stk = by_rel[format!("{raw_rel}/{stock_rel}/logs/run.md").as_str()];
        assert!(!stk.has_prohibited_heading_100_300);
        assert!(!stk.has_footnote_syntax_100_300);

        // University checks
        let uni = by_rel[format!("{raw_rel}/{res_rel}/{task_uni_name}/lecture.md").as_str()];
        assert!(uni.is_uni);
        assert!(uni.file_ids.is_empty());
        assert_eq!(uni.raw_source_ids, vec!["uni001".to_string()]);
        assert_eq!(
            uni.has_science_tag_in_uni.as_deref(),
            Some("\"formal-science/math\"")
        );
        assert!(uni.missing_uni_parent_tag);

        // Residual practice/lifestyle/media tags
        assert!(
            by_rel[format!("{raw_rel}/{practice_rel}/,hobby,,practice;scale.note.md").as_str()]
                .has_legacy_practice_tag
        );
        assert!(
            by_rel[format!("{raw_rel}/{lifestyle_rel}/,hobby,,lifestyle;coat.note.md").as_str()]
                .has_legacy_lifestyle_tag
        );
        assert!(
            by_rel[format!("{raw_rel}/{game_rel}/,arts,,game{{example_title}};guide.note.md").as_str()]
                .has_hobby_game_tag
        );

        let _ = serde_json::to_string(&scan).unwrap();
    }

    #[test]
    fn test_is_surface_leak_exempt_all_canonical_v31_prefixes() {
        let tv = TempVault::new("surface_exempt_v31");
        let v = tv.path();
        let paths = RuskillPaths::resolve(v);

        let exempt_cases = [
            "200.Docket/220.Work/221.Mats/notes.md",
            "200.docket/220.work/221.mats/sub/spec.md",
            "200.Docket/220.Work/222.Drafts/draft.md",
            "200.docket/220.work/222.drafts/sub/wip.md",
            "200.Docket/220.Work/223.Deliverables/report.md",
            "200.docket/220.work/223.deliverables/final/deck.md",
            "400.Archive/410.Library/411.Crawls/clip.md",
            "400.archive/410.library/411.crawls/web/article.md",
            "400.Archive/480.Publish/482.Github/README.md",
            "400.archive/480.publish/482.github/repo/doc.md",
            "200.plan/220.tasks/221.workpaper/legacy.md",
            "400.resource/480.outbox/482.github/legacy.md",
            "500.Hub/home.md",
        ];
        for rel in exempt_cases {
            assert!(
                is_surface_leak_exempt(rel, &paths),
                "expected '{rel}' to be surface-leak exempt"
            );
        }

        let non_exempt_cases = [
            "100.Atlas/110.Science/leak.md",
            "200.Docket/210.Routine/leak.md",
            "400.Archive/410.Library/412.Records/leak.md",
        ];
        for rel in non_exempt_cases {
            assert!(
                !is_surface_leak_exempt(rel, &paths),
                "expected '{rel}' NOT to be surface-leak exempt"
            );
        }

        // End-to-end check with `audit_ruskill_fast` & `scan_ruskill_compliance_zones`
        for rel in [
            "200.Docket/220.Work/221.Mats/mat.md",
            "200.Docket/220.Work/222.Drafts/drf.md",
            "200.Docket/220.Work/223.Deliverables/deliv.md",
            "400.Archive/410.Library/411.Crawls/crawl.md",
            "400.Archive/480.Publish/482.Github/gh.md",
        ] {
            let p = v.join(rel);
            fs::create_dir_all(p.parent().unwrap()).unwrap();
            fs::write(&p, "---\ntitle: \"Exempt\"\nfile_id: \"ex000001\"\n---\n").unwrap();
        }
        let leak_p = v.join("400.Archive/410.Library/412.Records/leak.md");
        fs::create_dir_all(leak_p.parent().unwrap()).unwrap();
        fs::write(&leak_p, "---\ntitle: \"Leak\"\nfile_id: \"lk000001\"\n---\n").unwrap();

        let fast = audit_ruskill_fast(v, 0);
        assert_eq!(
            fast.surface_leak_hits,
            vec!["400.Archive/410.Library/412.Records/leak.md".to_string()]
        );

        let zones = scan_ruskill_compliance_zones(v);
        let zone_leaks: Vec<&str> = zones
            .entries
            .iter()
            .filter(|e| e.has_surface_leak)
            .map(|e| e.rel_path.as_str())
            .collect();
        assert_eq!(zone_leaks, vec!["400.Archive/410.Library/412.Records/leak.md"]);
    }

    #[test]
    fn test_live_vault_parity_smoke() {
        let vault_buf = std::env::var("VAULT_ROOT").map(std::path::PathBuf::from).unwrap_or_default();
        let vault = vault_buf.as_path();
        if !vault_core::has_vault_marker(vault) {
            return;
        }
        let t0 = std::time::Instant::now();
        let py_tools = audit_py_tools_adoption(vault);
        let t1 = std::time::Instant::now();
        let bases = audit_base_files_fast(vault);
        let t2 = std::time::Instant::now();
        let zones = scan_ruskill_compliance_zones(vault);
        let t3 = std::time::Instant::now();

        eprintln!(
            "RS_PY_TOOLS: checked={} compliant={} bypassing={} ({:?})",
            py_tools.checked,
            py_tools.compliant.len(),
            py_tools.bypassing.len(),
            t1 - t0
        );
        eprintln!(
            "RS_BASES: checked={} violations={} ({:?})",
            bases.checked,
            bases.violations.len(),
            t2 - t1
        );
        eprintln!(
            "RS_ZONES: total_checked_md={} raw={} wiki={} ({:?})",
            zones.total_checked_md,
            zones.raw_files_scanned,
            zones.wiki_files_scanned,
            t3 - t2
        );
        assert!(py_tools.checked > 0);
        assert!(bases.checked > 0);
        assert!(zones.total_checked_md > 0);
    }

    #[test]
    fn test_ssot_constant_slices_sorted_and_py_repr() {
        let cats = canonical_vault_categories();
        assert!(
            cats.windows(2).all(|w| w[0] < w[1]),
            "CANONICAL_VAULT_CATEGORIES must be strictly sorted: {cats:?}"
        );
        for slice in [
            BANNED_AMBIGUOUS_TYPES,
            NON_TYPE_FILE_EXTENSIONS,
            UNIVERSITY_COURSE_SLUGS,
            ALLOWED_METHODS,
            ABOLISHED_METHODS,
        ] {
            assert!(
                slice.windows(2).all(|w| w[0] < w[1]),
                "SSOT slice must be strictly sorted for binary_search: {slice:?}"
            );
        }

        assert_eq!(
            py_str_list_repr(&["note".to_string(), "guide".to_string()]),
            "['note', 'guide']"
        );
        assert_eq!(py_str_list_repr(&["it's".to_string()]), "[\"it's\"]");
        assert!(BANNED_AMBIGUOUS_TYPES_PY_REPR.starts_with("['analysis', 'career',"));
        assert!(ALLOWED_METHODS_PY_REPR.starts_with("['case_study', 'catalog',"));
    }

    #[test]
    fn test_ssot_validators_and_parse_vault_filename() {
        let v = find_vault_root();
        let nat_sci = name_by_id(&v, "ykivdqdm4d", "111.Natural-science");
        let hobby_occ = name_by_id(&v, "153hobby", "153.Living");
        let occ_rel = rel_by_id(&v, "p1ofuioaii", "100.Atlas/150.Practice");
        let occ_name = name_by_id(&v, "p1ofuioaii", "150.Practice");
        let stock_name = name_by_id(&v, "3j8i3c9p", "151-001.engineering");
        let areas_uni = name_by_id(&v, "1zv6ku6sdm", "311.Projects");
        let raw_rel = rel_by_id(&v, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let outbox_uni_rel = rel_by_id(&v, "qlz39uerzy", "400.Archive/480.Publish/481.Deliverables");
        let outbox_ipynb = name_by_id(&v, "fn7cbbfe2a", "481-025.ipynb");

        // is_valid_category_value
        assert!(is_valid_category_value(&nat_sci));
        assert!(is_valid_category_value(&format!("[[{hobby_occ}]]")));
        assert!(is_valid_category_value(&format!(
            "[[{occ_rel}/{stock_name}|Stock]]"
        )));
        assert!(!is_valid_category_value(&occ_name));
        assert!(!is_valid_category_value(&areas_uni));
        assert!(!is_valid_category_value(""));

        // is_valid_personality_value
        assert!(is_valid_personality_value("arts"));
        assert!(is_valid_personality_value("natural-science"));
        assert!(is_valid_personality_value("course-alpha"));
        assert!(!is_valid_personality_value(""));
        assert!(!is_valid_personality_value(&format!("[[{nat_sci}]]")));
        assert!(!is_valid_personality_value("none"));
        assert!(!is_valid_personality_value("note"));
        assert!(!is_valid_personality_value("2026-11-26"));
        assert!(!is_valid_personality_value("kst"));
        assert!(!is_valid_personality_value("w10-1"));
        assert!(!is_valid_personality_value("course-alpha-w10-1"));
        assert!(!is_valid_personality_value("course-alpha-class-mon"));
        assert!(!is_valid_personality_value("webchat-dump"));
        assert!(!is_valid_personality_value(&nat_sci));

        // is_valid_type_value
        assert!(is_valid_type_value("note"));
        assert!(is_valid_type_value("folder"));
        assert!(is_valid_type_value("moc"));
        assert!(is_valid_type_value("note-card"));
        assert!(is_valid_type_value("case_study"));
        assert!(!is_valid_type_value("a"));
        assert!(!is_valid_type_value("theme"));
        assert!(!is_valid_type_value("analysis"));
        assert!(!is_valid_type_value("summary"));
        assert!(!is_valid_type_value("task"));
        assert!(!is_valid_type_value("pdf"));
        assert!(!is_valid_type_value("py"));
        assert!(!is_valid_type_value("course-alpha"));
        assert!(!is_valid_type_value("kst"));
        assert!(!is_valid_type_value("w10"));
        assert!(!is_valid_type_value("a-b-c-d"));
        assert!(!is_valid_type_value(&nat_sci));

        // canonical_outbox_norm
        assert_eq!(
            canonical_outbox_norm(&format!(
                "{raw_rel}/800.outbox/801.university/801-025.ipynb/a.md" // R-FID-EXEMPT: retired-folder-guard
            )),
            format!("{outbox_uni_rel}/{outbox_ipynb}/a.md")
        );

        // parse_vault_filename_pmest_v2
        let mut dict = EntityCanonicalDict::default();
        dict.legacy_to_v2_method_map
            .insert("comparison".to_string(), Some("comparative".to_string()));
        dict.legacy_to_v2_method_map
            .insert("idea".to_string(), None);

        assert_eq!(
            parse_vault_filename_pmest_v2(
                ",f_sci,,cs{example_entity}~example_org;ai!release@news.note",
                &dict
            ),
            Ok(true)
        );
        assert_eq!(
            parse_vault_filename_pmest_v2(",arts,,game{nte};guide@comparison.note", &dict),
            Ok(true)
        );
        // PMEST-KEBAB-AMP-DOLLAR-01: `&` intersection + `$alias` non-tag slot
        assert_eq!(
            parse_vault_filename_pmest_v2(
                ",n_sci,,astro;dyson-swarm&game-model@comparison$mercury-disassembly.note",
                &dict
            ),
            Ok(true)
        );
        assert!(
            parse_vault_filename_pmest_v2(",n_sci,,astro;dyson-swarm$a$b.note", &dict)
                .unwrap_err()
                .contains("Duplicate '$alias'")
        );
        assert!(parse_vault_filename_pmest_v2("no_comma.note", &dict)
            .unwrap_err()
            .contains("must start with comma"));
        assert!(parse_vault_filename_pmest_v2(",arts,,vt;ai", &dict)
            .unwrap_err()
            .contains("must end with '.<type>'"));
        assert!(parse_vault_filename_pmest_v2(",arts,,vt;ai.theme", &dict)
            .unwrap_err()
            .contains("Invalid or banned role type 'theme'"));
        assert!(
            parse_vault_filename_pmest_v2(",arts,,vt{unclosed;ai.note", &dict)
                .unwrap_err()
                .contains("Unclosed '{target}' brace")
        );
        assert!(
            parse_vault_filename_pmest_v2(",arts,,vt!leak;ai.note", &dict)
                .unwrap_err()
                .contains("PMEST v2 facet order violation")
        );
        assert!(
            parse_vault_filename_pmest_v2(",arts,,vt;ai@idea.note", &dict)
                .unwrap_err()
                .contains("Invalid or abolished '@idea'")
        );
        assert!(parse_vault_filename_pmest_v2(",arts,,vt@news.note", &dict)
            .unwrap_err()
            .contains("must contain at least one '{target}', ';matter', or '!energy' facet"));
        assert!(parse_vault_filename_pmest_v2(",skill;rust.note", &dict)
            .unwrap_err()
            .contains("Legacy prefix ',skill' is prohibited"));
        assert_eq!(
            parse_vault_filename_pmest_v2(",arts,,vt;;legacy.note", &dict),
            Ok(false)
        );
    }

    #[test]
    fn test_audit_ruskill_compliance_complete_synthetic_all_rules() {
        // Missing vault returns clean empty default.
        let missing = Path::new(r"C:\nonexistent_vault_complete_999999");
        assert_eq!(
            audit_ruskill_compliance_complete(missing, 0),
            RuskillComplianceCompleteReport::default()
        );

        let tv = TempVault::new("complete_all");
        let v = tv.path();

        let v100 = name_by_id(v, "dttqnjmvhe", "100.Atlas");
        let v300 = name_by_id(v, "sybellfmak", "300.Field");
        let sci_rel = rel_by_id(v, "j3q7hmbg0h", "100.Atlas/110.Science");
        let sci_name = name_by_id(v, "j3q7hmbg0h", "110.Science");
        let nat_sci = name_by_id(v, "ykivdqdm4d", "111.Natural-science");
        let wp_sq_rel = rel_by_id(v, "wp221sq001", "");
        let outbox_uni_rel = rel_by_id(v, "qlz39uerzy", "");
        let outbox_ipynb_rel = rel_by_id(v, "fn7cbbfe2a", "");
        let raw_rel = rel_by_id(v, "llmwikiraw", "");
        let occ_rel = rel_by_id(v, "p1ofuioaii", "");
        let occ_name = name_by_id(v, "p1ofuioaii", "150.Practice");
        let spec_name = name_by_id(v, "hx0dyz5su3", "151.Expertise");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");
        let task_uni_name = name_by_id(v, "8eu8aje1jx", "411.Crawls");
        let practice_rel = rel_by_id(v, "pract321fn", "");
        let game_rel = rel_by_id(v, "04wq12dbkv", "");
        let wiki_rel = rel_by_id(v, "llmwikikb1", "");
        let ruskill_rel = rel_by_id(v, "rusk1llfd7", "");
        let json_dir = dir_by_id(v, "poqfus22ai", "");

        let surf_sci = v.join(&sci_rel);
        let surf_wp = v.join(&wp_sq_rel);
        let surf_outbox = v.join(&outbox_uni_rel).join("481-001.md"); // R-FID-EXEMPT: test-fixture
        let raw_sci = v.join(&raw_rel).join(&sci_rel);
        let raw_occ_root = v.join(&raw_rel).join(&occ_rel);
        let raw_occ_spec = raw_occ_root.join(&spec_name);
        let raw_uni = v.join(&raw_rel).join(&res_rel).join(&task_uni_name);
        let raw_outbox = v.join(&raw_rel).join(&outbox_ipynb_rel);
        let raw_practice = v.join(&raw_rel).join(&practice_rel);
        let raw_game = v.join(&raw_rel).join(&game_rel);
        let wiki_dir = v.join(&wiki_rel);
        let prompt_dir = v.join(&ruskill_rel);

        for d in [
            &surf_sci,
            &surf_wp,
            &surf_outbox,
            &raw_sci,
            &raw_occ_spec,
            &raw_uni,
            &raw_outbox,
            &raw_practice,
            &raw_game,
            &wiki_dir,
            &prompt_dir,
            &json_dir,
        ] {
            fs::create_dir_all(d).unwrap();
        }

        // Write minimal entity dict with legacy method mapping
        fs::write(
            json_dir.join(",.json.entity-canonical-dict.json"),
            r#"{"allowed_methods":{"legacy_to_v2_method_map":{"comparison":"comparative","idea":null}}}"#,
        )
        .unwrap();

        // 1. Folder note with wrong type + category key on surface structural note
        fs::write(
            surf_sci.join(format!("{sci_name}.md")),
            format!("---\ntitle: \"Sci\"\ncategory:\n  - \"{nat_sci}\"\ntype:\n  - \"moc\"\n---\n"),
        )
        .unwrap();

        // 2. ,.map.* note with wrong type
        fs::write(
            surf_sci.join(format!(",.map.{sci_name}.md")),
            "---\ntitle: \"Map\"\ntype:\n  - \"note\"\n---\n",
        )
        .unwrap();

        // 3. Surface leak note
        fs::write(
            surf_sci.join("leaked.md"),
            "---\ntitle: \"Leak\"\nfile_id: \"lek0000001\"\ntype:\n  - \"note\"\n---\n### OK\n",
        )
        .unwrap();

        // 4. Workpaper + outbox mirror pair sharing same file_id (EXEMPT from duplicate file_id!)
        fs::write(
            surf_wp.join("report.md"),
            "---\ntitle: \"WP\"\nfile_id: \"mir0000001\"\ntype:\n  - \"workpaper\"\n---\n",
        )
        .unwrap();
        fs::write(
            surf_outbox.join("report.md"),
            "---\ntitle: \"Outbox\"\nfile_id: \"mir0000001\"\ntype:\n  - \"output\"\n---\n",
        )
        .unwrap();
        fs::write(
            raw_outbox.join("report.md"),
            "---\ntitle: \"OutboxExt\"\nfile_id: \"mir0000001\"\ntype:\n  - \"output\"\n---\n",
        )
        .unwrap();

        // 5. Clean PMEST v2 note with `dup0000001` (first occurrence alphabetically: `a_quantum` < `z_broken`)
        fs::write(
            raw_sci.join(",n_sci,,phys;a_quantum@comparison.note.md"),
            "---\ntitle: \"Q\"\nfile_id: \"dup0000001\"\npersonality:\n  - \"natural-science\"\ntype:\n  - \"note\"\ntags:\n  - \"natural-science/physics\"\n---\n### Intro\n",
        )
        .unwrap();

        // 6. Content note with duplicate file_id, multiple types, bad category, banned suffix, H1 + footnote
        fs::write(
            raw_sci.join(",n_sci,,phys;z_broken.theme.md"),
            format!("---\ntitle: \"Broken\"\nfile_id: \"dup0000001\"\ncategory:\n  - \"{occ_name}\"\ntype:\n  - \"note\"\n  - \"guide\"\ntags:\n  - \"filmo/phys\"\n---\n# Bad H1\nNote[^1]\n"),
        )
        .unwrap();

        // 7. 150.occupation root placement + legacy prefix + legacy skill/ tag
        fs::write(
            raw_occ_root.join(",skill,rust.note.md"),
            "---\ntitle: \"Rust\"\nfile_id: \"occ0000001\"\ntype:\n  - \"note\"\ntags:\n  - \"skill/rust\"\n---\n### Body\n",
        )
        .unwrap();

        // 8. Raw knowledge note with `,skill,` outside 150.occupation -> increments legacy_raw_webchat_body_notes_count
        fs::write(
            raw_sci.join(",skill,legacy_raw.note.md"),
            "---\ntitle: \"Legacy\"\nfile_id: \"leg0000001\"\ntype:\n  - \"note\"\n---\n### Body\n",
        )
        .unwrap();

        // 9. University note: `410-100.projects/` week personality exemption + raw_source_id fallback + forbidden science tag + missing parent tag
        fs::write(
            raw_uni.join("lecture.md"),
            "---\ntitle: \"Lec\"\nraw_source_id: \"uni0000001\"\npersonality:\n  - \"course-alpha-w10-1\"\n  - \"formal-science\"\ntype:\n  - \"lecture\"\ntags:\n  - \"formal-science/math\"\n---\n",
        )
        .unwrap();

        // 10. Residual arts/practice + hobby/media tags
        fs::write(
            raw_practice.join(",hobby,,practice;scale.note.md"),
            "---\ntitle: \"P\"\nfile_id: \"prc0000001\"\ntype:\n  - \"note\"\ntags:\n  - \"arts/practice\"\n---\n### OK\n",
        )
        .unwrap();
        fs::write(
            raw_game.join(",arts,,game{example_title};build.note.md"),
            "---\ntitle: \"G\"\nfile_id: \"gam0000001\"\ntype:\n  - \"note\"\ntags:\n  - \"hobby/game\"\n---\n### OK\n",
        )
        .unwrap();

        // 11. Wiki violation -> increments wiki_violation_count
        fs::write(wiki_dir.join("broken_wiki.md"), "no frontmatter here\n").unwrap();

        // 12. Prompt note with filmo/ tag (exempt from retired filmo tag check!)
        fs::write(
            prompt_dir.join(",.ruskill.sample.md"),
            "---\ntitle: \"Rule\"\nfile_id: \"rus0000001\"\ntype:\n  - \"rule\"\ntags:\n  - \"filmo/example\"\n---\n",
        )
        .unwrap();

        // 13. Broken .base file
        fs::write(surf_sci.join("broken.base"), "filters:\n  and: []\n").unwrap();

        let rep = audit_ruskill_compliance_complete(v, 0);
        assert_eq!(rep.base_files_checked, 1);
        assert_eq!(rep.base_violation_count, 1);
        assert_eq!(rep.surface_leak_count, 1);
        assert_eq!(rep.wiki_files_scanned, 1);
        assert_eq!(rep.wiki_violation_count, 1);
        assert_eq!(rep.legacy_raw_webchat_body_notes_count, 1);
        assert_eq!(rep.violations_count, rep.total_violation_count);

        let by_path: HashMap<&str, &Vec<String>> = rep
            .violations
            .iter()
            .map(|x| (x.path.as_str(), &x.issues))
            .collect();

        // Mirror pair + clean note + prompt filmo-exempt note must NOT be in violations!
        assert!(!by_path.contains_key(format!("{wp_sq_rel}/report.md").as_str()));
        assert!(!by_path.contains_key(format!("{outbox_uni_rel}/481-001.md/report.md").as_str())); // R-FID-EXEMPT: test-fixture
        assert!(!by_path.contains_key(format!("{raw_rel}/{outbox_ipynb_rel}/report.md").as_str()));
        assert!(!by_path.contains_key(
            format!("{raw_rel}/{sci_rel}/,n_sci,,phys;a_quantum@comparison.note.md").as_str()
        ));
        assert!(!by_path.contains_key(format!("{ruskill_rel}/,.ruskill.sample.md").as_str()));

        // Folder & map structural checks
        let fld_iss = by_path[format!("{sci_rel}/{sci_name}.md").as_str()];
        assert!(fld_iss
            .iter()
            .any(|s| s == "deprecated YAML key 'category' on structural note (use 'personality')"));
        assert!(fld_iss
            .iter()
            .any(|s| s == "folder note must use type 'folder' (got ['moc'])"));
        let map_iss = by_path[format!("{sci_rel}/,.map.{sci_name}.md").as_str()];
        assert!(map_iss
            .iter()
            .any(|s| s == ",.map.* note must use type 'moc' (got ['note'])"));

        // Broken knowledge note: verify duplicate file_id appears AFTER filename issues and BEFORE category/type issues!
        let brk_iss =
            by_path[format!("{raw_rel}/{sci_rel}/,n_sci,,phys;z_broken.theme.md").as_str()];
        let dup_idx = brk_iss
            .iter()
            .position(|s| s.starts_with("duplicate file_id 'dup0000001'"))
            .expect("duplicate file_id issue present");
        let suf_idx = brk_iss
            .iter()
            .position(|s| s == "unrecognized or banned type suffix 'theme'")
            .expect("banned suffix issue present");
        let cat_idx = brk_iss
            .iter()
            .position(|s| s == "deprecated YAML key 'category' on content note (use 'personality')")
            .expect("deprecated category issue present");
        assert!(suf_idx < dup_idx && dup_idx < cat_idx);
        assert!(brk_iss.iter().any(|s| {
            s == "prohibited multiple type values on content note (must be 1:1 with suffix, got ['note', 'guide'])"
        }));
        assert!(brk_iss
            .iter()
            .any(|s| s == "retired filmo tag 'filmo/phys'"));
        assert!(brk_iss
            .iter()
            .any(|s| s == &format!("prohibited H1/H2/H6 heading in {v100}/{v300} body")));
        assert!(brk_iss
            .iter()
            .any(|s| s == &format!("prohibited footnote syntax [^N] in {v100}/{v300} body")));

        // University week personality exemption verified (no invalid personality for course-alpha-w10-1!)
        let uni_iss = by_path[format!("{raw_rel}/{res_rel}/{task_uni_name}/lecture.md").as_str()];
        assert!(!uni_iss.iter().any(|s| s.contains("course-alpha-w10-1")));
        assert!(uni_iss
            .iter()
            .any(|s| s
                == "forbidden academic science personality 'formal-science' in university note"));
        assert!(uni_iss
            .iter()
            .any(|s| s == "missing parent tag 'university' in university note"));

        // Base violation merged at tail
        assert_eq!(
            rep.violations.last().unwrap().path,
            format!("{sci_rel}/broken.base")
        );

        // Limit slicing preserves total_violation_count while capping violations_count & violations.len()
        let capped = audit_ruskill_compliance_complete(v, 3);
        assert_eq!(capped.total_violation_count, rep.total_violation_count);
        assert_eq!(capped.violations_count, 3);
        assert_eq!(capped.violations.len(), 3);
        let _ = serde_json::to_string(&rep).unwrap();
    }

    #[test]
    fn test_live_vault_complete_parity_and_perf() {
        let vault_buf = std::env::var("VAULT_ROOT").map(std::path::PathBuf::from).unwrap_or_default();
        let vault = vault_buf.as_path();
        if !vault_core::has_vault_marker(vault) {
            return;
        }
        let t0 = std::time::Instant::now();
        let rep = audit_ruskill_compliance_complete(vault, 0);
        let elapsed = t0.elapsed();
        eprintln!(
            "RS_COMPLETE: total_checked={} raw={} wiki={} wiki_viol={} bases={} base_viol={} leaks={} legacy_raw={} total_viol={} ({:?})",
            rep.total_checked,
            rep.raw_files_scanned,
            rep.wiki_files_scanned,
            rep.wiki_violation_count,
            rep.base_files_checked,
            rep.base_violation_count,
            rep.surface_leak_count,
            rep.legacy_raw_webchat_body_notes_count,
            rep.total_violation_count,
            elapsed
        );
        if let Ok(out_path) = std::env::var("DUMP_COMPLETE_AUDIT_JSON") {
            let json_text = serde_json::to_string_pretty(&rep).expect("serialize complete report");
            fs::write(out_path, json_text).expect("write complete report json");
        }
        assert!(rep.total_checked > 10_000);
        assert_eq!(rep.violations_count, rep.total_violation_count);

        let t1 = std::time::Instant::now();
        let capped = audit_ruskill_compliance_complete(vault, 5);
        let warm_elapsed = t1.elapsed();
        eprintln!("RS_COMPLETE_WARM: ({warm_elapsed:?})");
        assert_eq!(capped.total_violation_count, rep.total_violation_count);
        assert_eq!(capped.violations_count, rep.total_violation_count.min(5));
    }
}
