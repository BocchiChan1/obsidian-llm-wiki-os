use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use vault_core::folder_id::name_by_id;
#[cfg(test)]
use vault_core::folder_id::rel_by_id;
use vault_core::{find_vault_root, parse_yaml_keys, split_frontmatter, to_vault_rel, YamlValue};

use crate::YamlCheckIssue;

pub const REQUIRED: &[&str] = &[
    "title",
    "file_id",
    "calender",
    "created_date",
    "modified_date",
    "type",
    "matter",
    "tags",
];

pub const FOLDER_NOTE_REQUIRED: &[&str] = &[
    "title",
    "aliases",
    "file_id",
    "folder_path",
    "type",
    "calender",
    "created_date",
    "modified_date",
];

pub const DEPREC_FIELDS: &[&str] = &["form", "info"];

/// Banned ambiguous types matching `,.code-harness.yaml.py` (PMEST v2 2026-11-15: `note` is ALLOWED).
pub const BANNED_AMBIGUOUS_TYPES: &[&str] = &[
    "theme",
    "analysis",
    "summary",
    "map",
    "md",
    "webp",
    "raw",
    "matlab",
    "career",
    "folder-note",
    "task",
    "test-report",
    "task-report",
    "session-log",
    "handover",
    "unknown",
    "none",
    "null",
    "misc",
    "etc",
    "default",
    "todo",
    "tbd",
    "temp",
    "draft",
    "untitled",
    "info",
    "form",
];

pub const NON_TYPE_FILE_EXTENSIONS: &[&str] = &[
    "pdf",
    "pptx",
    "ppt",
    "docx",
    "doc",
    "xlsx",
    "xls",
    "csv",
    "tsv",
    "hwp",
    "hwpx",
    "ipynb",
    "py",
    "pyc",
    "mjs",
    "js",
    "ts",
    "jsx",
    "tsx",
    "bat",
    "cmd",
    "ps1",
    "vbs",
    "ahk",
    "sh",
    "exe",
    "dll",
    "msi",
    "apk",
    "asar",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "svg",
    "bmp",
    "ico",
    "mp3",
    "mp4",
    "m4a",
    "wav",
    "flac",
    "zip",
    "7z",
    "rar",
    "tar",
    "gz",
    "lance",
    "npz",
    "npy",
    "onnx",
    "pt",
    "pth",
    "safetensors",
    "json",
    "jsonl",
    "xml",
    "html",
    "css",
    "sql",
    "sqlite",
    "db",
    "txt",
    "log",
];

pub const UNIVERSITY_COURSE_SLUGS: &[&str] = &[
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

static CANONICAL_VAULT_CATEGORIES: OnceLock<HashSet<String>> = OnceLock::new();

fn canonical_vault_categories() -> &'static HashSet<String> {
    CANONICAL_VAULT_CATEGORIES.get_or_init(|| {
        let v = find_vault_root();
        [
            name_by_id(&v, "ykivdqdm4d", "111.Natural-science"),
            name_by_id(&v, "gdhgxpyawg", "112.Formal-science"),
            name_by_id(&v, "rycvsls5mn", "113.Applied-science"),
            name_by_id(&v, "lihzrgb0sl", "114.Social-science"),
            name_by_id(&v, "zxg7kqaljn", "121.Arts"),
            name_by_id(&v, "btl9jiwjoc", "122.Thought"),
            name_by_id(&v, "jkrnprxqqr", "130.Protoscience"),
            name_by_id(&v, "5uzfokgign", "141.Pseudo"),
            name_by_id(&v, "tly6kksjho", "142.Myths"),
            name_by_id(&v, "hx0dyz5su3", "151.Expertise"),
            name_by_id(&v, "152work", "152.Career"),
            name_by_id(&v, "153hobby", "153.Living"),
            name_by_id(&v, "154friends", "154.Peers"),
            name_by_id(&v, "3j8i3c9p", "151-001.engineering"),
        ]
        .into_iter()
        .collect()
    })
}

static FLEXIBLE_TYPE_KEBAB_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^[a-z][a-z0-9]*(?:[-_][a-z0-9]+){0,2}$").expect("valid regex"));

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
    Regex::new(
        r"(?i)(?:(?:course-alpha|course-beta|project-alpha|project-beta|university|routine|lecture)-class(?:-(?:mon|tue|wed|thu|fri|sat|sun))?|-class-(?:mon|tue|wed|thu|fri|sat|sun))$",
    )
    .expect("valid regex")
});

static OPERATIONAL_POLLUTION_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?i)(?:^\[plan/maint\]|webchat|chatbot-log|sortbase|digest-webchat)")
        .expect("valid regex")
});

static NUMERIC_FOLDER_PREFIX_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^\d{3}(?:-\d{3})?\.").expect("valid regex"));

/// Strip inline YAML `# ...` comment outside double quotes.
pub(crate) fn strip_inline_comment(value: &str) -> &str {
    let mut in_dq = false;
    let mut esc = false;
    for (idx, ch) in value.char_indices() {
        if esc {
            esc = false;
            continue;
        }
        if ch == '\\' {
            esc = true;
            continue;
        }
        if ch == '"' {
            in_dq = !in_dq;
        } else if ch == '#' && !in_dq {
            return value[..idx].trim();
        }
    }
    value.trim()
}

fn clean_scalar_token(raw: &str) -> String {
    let stripped = strip_inline_comment(raw)
        .replace("\\\"", "")
        .replace("\\'", "");
    stripped
        .trim()
        .trim_matches('`')
        .trim_matches('"')
        .trim_matches('\'')
        .trim()
        .to_string()
}

fn clean_category_token(raw: &str) -> String {
    let mut s = clean_scalar_token(raw);
    if let Some(inner) = s.strip_prefix("[[").and_then(|x| x.strip_suffix("]]")) {
        s = inner.trim().to_string();
    } else if let Some(rest) = s.strip_prefix("[[") {
        s = rest.trim().to_string();
    }
    if let Some((left, _)) = s.split_once('|') {
        s = left.trim().to_string();
    }
    if let Some((_, right)) = s.rsplit_once('/') {
        s = right.trim().to_string();
    }
    s
}

fn is_valid_category_value(val: &str) -> bool {
    let tok = clean_category_token(val);
    !tok.is_empty()
        && canonical_vault_categories()
            .iter()
            .any(|c| c.eq_ignore_ascii_case(tok.as_str()))
}

/// Extract the optional `PMEST-KEBAB-AMP-DOLLAR-01` non-tag `$alias` slot from a vault note filename/stem.
///
/// The `$alias` slot is strictly descriptive (never injected into `matter:`, `energy:`, `type:`, or `tags:`).
pub fn extract_pmest_dollar_alias(stem_or_name: &str) -> Option<String> {
    let s = stem_or_name
        .trim()
        .strip_suffix(".md")
        .unwrap_or(stem_or_name.trim());
    let (_, after_dollar) = s.split_once('$')?;
    let before_type = after_dollar
        .rsplit_once('.')
        .map_or(after_dollar, |(head, _)| head);
    let raw = before_type
        .split(['~', ';', '!', '=', '@', '$'])
        .next()
        .unwrap_or("")
        .trim()
        .to_lowercase()
        .replace('_', "-");
    let trimmed = raw.trim_matches('-').to_string();
    if trimmed.is_empty() {
        None
    } else {
        Some(trimmed)
    }
}

fn is_temporal_or_timezone_token(tok: &str) -> bool {
    if tok.is_empty() {
        return false;
    }
    TEMPORAL_EXACT_RE.is_match(tok) || TEMPORAL_SUBSTR_RE.is_match(tok)
}

/// Exact port of `,.code-harness.yaml.py::is_valid_type_value` (allows `note` per PMEST v2 2026-11-15).
pub(crate) fn is_valid_type_value(val: &str) -> bool {
    let tok = clean_scalar_token(val).to_lowercase();
    if tok.len() < 2 || tok.len() > 40 {
        return false;
    }
    if BANNED_AMBIGUOUS_TYPES.contains(&tok.as_str())
        || NON_TYPE_FILE_EXTENSIONS.contains(&tok.as_str())
    {
        return false;
    }
    if UNIVERSITY_COURSE_SLUGS.contains(&tok.as_str()) {
        return false;
    }
    if is_temporal_or_timezone_token(&tok)
        || WEEK_EXACT_RE.is_match(&tok)
        || COURSE_WEEK_SUFFIX_RE.is_match(&tok)
    {
        return false;
    }
    if ROUTINE_CLASS_RE.is_match(&tok) || OPERATIONAL_POLLUTION_RE.is_match(&tok) {
        return false;
    }
    if is_valid_category_value(&tok) || NUMERIC_FOLDER_PREFIX_RE.is_match(&tok) {
        return false;
    }
    FLEXIBLE_TYPE_KEBAB_RE.is_match(&tok)
}

fn is_folder_note(path: &Path, props: &HashMap<String, YamlValue>) -> bool {
    let stem = path.file_stem().and_then(|s| s.to_str()).unwrap_or("");
    let parent_name = path
        .parent()
        .and_then(|p| p.file_name())
        .and_then(|s| s.to_str())
        .unwrap_or("");
    if !stem.is_empty() && stem == parent_name {
        return true;
    }
    if let Some(type_val) = props.get("type") {
        let items = expand_yaml_items(Some(type_val));
        if items.len() == 1 && clean_scalar_token(&items[0]) == "folder" {
            return true;
        }
        let scalar = type_val.scalar_text();
        let cleaned = strip_inline_comment(&scalar)
            .trim()
            .trim_matches('"')
            .trim_matches('\'');
        if cleaned == "folder" {
            return true;
        }
    }
    if let Some(fp_val) = props.get("folder_path") {
        if !fp_val.scalar_text().trim().is_empty() {
            return true;
        }
    }
    false
}

fn check_missing(props: &HashMap<String, YamlValue>, required: &[&str]) -> Vec<String> {
    let mut missing = Vec::new();
    for &key in required {
        match props.get(key) {
            None => missing.push(key.to_string()),
            Some(val) if val.is_empty() => missing.push(key.to_string()),
            Some(_) => {}
        }
    }
    missing
}

/// Expand a `YamlValue` into trimmed string items (supporting block lists, scalars, and inline `[...]`).
fn expand_yaml_items(val: Option<&YamlValue>) -> Vec<String> {
    let Some(v) = val else {
        return Vec::new();
    };
    match v {
        YamlValue::List(items) => items
            .iter()
            .map(|s| strip_inline_comment(s).to_string())
            .filter(|s| !s.is_empty())
            .collect(),
        YamlValue::Scalar(s) => {
            let trimmed = strip_inline_comment(s);
            if trimmed.is_empty() {
                return Vec::new();
            }
            if let Some(inner) = trimmed.strip_prefix('[').and_then(|x| x.strip_suffix(']')) {
                let parts: Vec<String> = inner
                    .split(',')
                    .map(|p| p.trim().to_string())
                    .filter(|p| !p.is_empty())
                    .collect();
                if !parts.is_empty() {
                    return parts;
                }
            }
            vec![trimmed.to_string()]
        }
    }
}

fn check_single_target(
    vault: &Path,
    target: &Path,
    include_folder_notes: bool,
) -> Option<YamlCheckIssue> {
    let full_path = if target.is_absolute() {
        target.to_path_buf()
    } else {
        vault.join(target)
    };

    let text = fs::read_to_string(&full_path).ok()?;
    let (yaml_text, _) = split_frontmatter(&text);
    let props = parse_yaml_keys(yaml_text);

    let folder_note = is_folder_note(&full_path, &props);
    if !include_folder_notes && folder_note {
        return None;
    }

    let req_keys = if folder_note {
        FOLDER_NOTE_REQUIRED
    } else {
        REQUIRED
    };
    let missing = check_missing(&props, req_keys);

    let name = full_path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();

    let mut invalid_info: Vec<String> = Vec::new();
    for &dep_k in DEPREC_FIELDS {
        if props.contains_key(dep_k) {
            invalid_info.push(format!("deprecated key '{dep_k}' (use 'type')"));
        }
    }

    if !folder_note {
        let raw_types = expand_yaml_items(props.get("type"));
        let clean_types: Vec<String> = raw_types
            .iter()
            .map(|inf| {
                inf.trim()
                    .trim_matches(|c| c == '\'' || c == '"')
                    .to_lowercase()
            })
            .filter(|s| !s.is_empty())
            .collect();

        if clean_types.len() > 1 && name.starts_with(',') && !name.starts_with(",.") {
            let formatted = clean_types
                .iter()
                .map(|s| format!("'{s}'"))
                .collect::<Vec<_>>()
                .join(", ");
            invalid_info.push(format!("multiple types prohibited ([{formatted}])"));
        }

        for inf_str in &clean_types {
            if BANNED_AMBIGUOUS_TYPES.contains(&inf_str.as_str()) || !is_valid_type_value(inf_str) {
                invalid_info.push(inf_str.clone());
            }
        }

        let raw_tags = expand_yaml_items(props.get("tags"));
        for tg in &raw_tags {
            let tg_str = tg
                .trim()
                .trim_matches(|c| c == '\'' || c == '"')
                .trim_start_matches('#')
                .to_lowercase();
            if tg_str == "legacy_cat" || tg_str.starts_with("legacy_cat/") {
                invalid_info.push(format!("retired tag '{tg_str}'"));
            }
        }
    }

    if missing.is_empty() && invalid_info.is_empty() {
        return None;
    }

    let status = if !missing.is_empty() { "miss" } else { "warn" }.to_string();
    let rel_path = to_vault_rel(vault, &full_path);

    Some(YamlCheckIssue {
        path: rel_path,
        name,
        status,
        missing,
        invalid_info,
    })
}

/// Parallel audit of required YAML frontmatter keys, deprecated fields, type validity, and retired tags.
pub fn audit_yaml_required(
    vault: &Path,
    targets: &[PathBuf],
    include_folder_notes: bool,
) -> Vec<YamlCheckIssue> {
    let mut issues: Vec<YamlCheckIssue> = targets
        .par_iter()
        .filter_map(|target| check_single_target(vault, target, include_folder_notes))
        .collect();
    issues.sort_by(|a, b| a.path.cmp(&b.path));
    issues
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
                "vault_audit_yaml_{tag}_{}_{}",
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
    fn test_audit_yaml_required_valid_pmest_v2_note_and_issues() {
        let tv = TempVault::new("cases");
        let dir =
            vault_core::folder_id::dir_by_id(tv.path(), "j3q7hmbg0h", "100.Atlas/110.Science");
        fs::create_dir_all(&dir).unwrap();

        // 1. Valid PMEST v2 `.note.md` with `type: ["note"]` -> ZERO issues.
        let valid_note = dir.join(",n_sci,,phys;quantum.note.md");
        fs::write(
            &valid_note,
            "---\ntitle: \"Quantum\"\nfile_id: \"abc1234567\"\ncalender: 2026-11-15\ncreated_date: 2026-11-15T10:00\nmodified_date: 2026-11-15T10:00\ntype:\n  - \"note\"\nmatter:\n  - \"quantum\"\ntags:\n  - \"natural-science/physics\"\n---\n### 1. Body\n",
        )
        .unwrap();

        // 2. Folder note missing `aliases` -> skipped when include_folder_notes=false, flagged when true.
        let sci_rel = rel_by_id(tv.path(), "j3q7hmbg0h", "");
        let folder_note = dir.join("110.Science.md");
        fs::write(
            &folder_note,
            format!("---\ntitle: \"Science\"\nfile_id: \"fld1234567\"\nfolder_path: \"{sci_rel}\"\ntype: \"folder\"\ncalender: 2026-11-15\ncreated_date: 2026-11-15T10:00\nmodified_date: 2026-11-15T10:00\n---\n"),
        )
        .unwrap();

        // 3. Note with deprecated `form:`, multiple types, banned type `map`, and retired `legacy_cat/example` tag.
        let bad_note = dir.join(",f_sci,,cs;bad.note.md");
        fs::write(
            &bad_note,
            "---\ntitle: \"Bad\"\nfile_id: \"bad1234567\"\ncalender: 2026-11-15\ncreated_date: 2026-11-15T10:00\nmodified_date: 2026-11-15T10:00\nform: \"guide\"\ntype:\n  - \"map\"\n  - \"note\"\nmatter:\n  - \"cs\"\ntags:\n  - \"legacy_cat/example\"\n---\n",
        )
        .unwrap();

        // 4. Note missing required keys (`matter`, `tags`).
        let miss_note = dir.join(",f_sci,,cs;miss.note.md");
        fs::write(
            &miss_note,
            "---\ntitle: \"Miss\"\nfile_id: \"mis1234567\"\ncalender: 2026-11-15\ncreated_date: 2026-11-15T10:00\nmodified_date: 2026-11-15T10:00\ntype:\n  - \"note\"\n---\n",
        )
        .unwrap();

        let targets = vec![
            valid_note.clone(),
            folder_note.clone(),
            bad_note.clone(),
            miss_note.clone(),
        ];

        let res_no_folders = audit_yaml_required(tv.path(), &targets, false);
        assert_eq!(res_no_folders.len(), 2);

        let bad_issue = res_no_folders
            .iter()
            .find(|i| i.name == ",f_sci,,cs;bad.note.md")
            .expect("bad note issue");
        assert_eq!(bad_issue.status, "warn");
        assert!(bad_issue.missing.is_empty());
        assert!(bad_issue
            .invalid_info
            .iter()
            .any(|s| s == "deprecated key 'form' (use 'type')"));
        assert!(bad_issue
            .invalid_info
            .iter()
            .any(|s| s.starts_with("multiple types prohibited")));
        assert!(bad_issue.invalid_info.iter().any(|s| s == "map"));
        assert!(bad_issue
            .invalid_info
            .iter()
            .any(|s| s == "retired tag 'legacy_cat/example'"));

        let miss_issue = res_no_folders
            .iter()
            .find(|i| i.name == ",f_sci,,cs;miss.note.md")
            .expect("miss note issue");
        assert_eq!(miss_issue.status, "miss");
        assert_eq!(miss_issue.missing, vec!["matter", "tags"]);

        let res_with_folders = audit_yaml_required(tv.path(), &targets, true);
        assert_eq!(res_with_folders.len(), 3);
        let folder_issue = res_with_folders
            .iter()
            .find(|i| i.name == "110.Science.md")
            .expect("folder note issue");
        assert_eq!(folder_issue.status, "miss");
        assert_eq!(folder_issue.missing, vec!["aliases"]);
    }

    #[test]
    fn test_v3_canonical_categories_and_pmest_dollar_alias() {
        // Active v3 categories (case-insensitive)
        for cat in [
            "141.Pseudo",
            "141.pseudo",
            "142.Myths",
            "151.Expertise",
            "152.Career",
            "153.Living",
            "154.Peers",
            "[[141.Pseudo]]",
        ] {
            assert!(is_valid_category_value(cat), "expected valid v3 category: {cat}");
        }
        // Retired v2 category names must not be accepted as canonical
        for stale in [
            "141.pathological-science",
            "142.junk-science",
            "143.pseudoscience",
            "144.antiscience",
            "151.specialized",
            "154.friends",
        ] {
            assert!(!is_valid_category_value(stale), "stale v2 category should not match: {stale}");
        }

        // PMEST-KEBAB-AMP-DOLLAR-01 `$alias` extraction & non-tag isolation
        assert_eq!(
            extract_pmest_dollar_alias(
                ",n_sci,,astro;dyson-swarm&game-model$mercury-disassembly.note.md"
            ),
            Some("mercury-disassembly".to_string())
        );
        assert_eq!(extract_pmest_dollar_alias(",n_sci,,phys;quantum.note.md"), None);
        assert!(!is_valid_type_value("$mercury-disassembly"));

        // Vault note using `$alias` + `&` passes `audit_yaml_required` with ZERO issues
        let tv = TempVault::new("dollar_alias");
        let dir =
            vault_core::folder_id::dir_by_id(tv.path(), "j3q7hmbg0h", "100.Atlas/110.Science");
        fs::create_dir_all(&dir).unwrap();
        let alias_note =
            dir.join(",n_sci,,astro;dyson-swarm&game-model$mercury-disassembly.note.md");
        fs::write(
            &alias_note,
            "---\ntitle: \"Dyson Swarm\"\nfile_id: \"dys1234567\"\ncalender: 2026-12-18\ncreated_date: 2026-12-18T00:00\nmodified_date: 2026-12-18T00:00\ntype:\n  - \"note\"\nmatter:\n  - \"dyson-swarm\"\n  - \"game-model\"\ntags:\n  - \"natural-science/astronomy\"\n---\n### 1. Body\n",
        )
        .unwrap();
        let issues = audit_yaml_required(tv.path(), &[alias_note], false);
        assert!(issues.is_empty(), "expected zero issues for $alias note, got: {issues:?}");
    }
}
