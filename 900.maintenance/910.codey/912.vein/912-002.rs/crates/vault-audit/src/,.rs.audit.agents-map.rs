use serde::Serialize;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

pub const AGENTS_MAP_CFG_REL: &str =
    "900.maintenance/910.codey/912.vein/912-005.yaml/,.yaml.vault.agents-map.yaml";

const NEEDLE_PAIRS: &[(&str, &str)] = &[
    (
        "constraint_gate",
        "900.maintenance/910.codey/912.vein/912-001.py/,.py.intent.constraint-gate.py",
    ),
    ("hooks", ".cursor/hooks.json"),
    (
        "cursor_loop",
        "900.maintenance/910.codey/912.vein/912-001.py/,.py.herdr.cursor-loop.py",
    ),
];

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct AgentsMapReport {
    pub ok: bool,
    pub l1: Vec<String>,
    pub errors: Vec<String>,
}

#[derive(Debug, Clone, Default)]
struct L1Entry {
    name: String,
    needles: Vec<String>,
}

#[derive(Debug, Clone)]
struct AgentsMapConfig {
    max_lines: usize,
    root_file: Option<String>,
    root_needles: Vec<String>,
    l1_headings: Vec<String>,
    l1: Vec<L1Entry>,
    forbidden_oss: Vec<String>,
    vendor_roots: Vec<String>,
    wiring: Vec<(String, Vec<String>)>,
    needles: HashMap<String, Vec<String>>,
}

impl Default for AgentsMapConfig {
    fn default() -> Self {
        Self {
            max_lines: 80,
            root_file: None,
            root_needles: Vec::new(),
            l1_headings: Vec::new(),
            l1: Vec::new(),
            forbidden_oss: Vec::new(),
            vendor_roots: Vec::new(),
            wiring: Vec::new(),
            needles: HashMap::new(),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Section {
    None,
    RootNeedles,
    L1Headings,
    L1,
    ForbiddenOss,
    VendorRoots,
    Wiring,
    Needles,
}

/// Format a string identically to Python's `repr(s)` (`{s!r}`).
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

/// Strip an unquoted trailing YAML `# comment` (only when preceded by whitespace or at start).
fn strip_yaml_comment(raw: &str) -> &str {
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

/// Unquote a YAML scalar value (single-quoted, double-quoted, or bare).
fn unquote_yaml_scalar(raw: &str) -> String {
    let s = strip_yaml_comment(raw).trim();
    if let Some(inner) = s.strip_prefix('"').and_then(|v| v.strip_suffix('"')) {
        let mut out = String::with_capacity(inner.len());
        let mut chars = inner.chars();
        while let Some(ch) = chars.next() {
            if ch == '\\' {
                match chars.next() {
                    Some('n') => out.push('\n'),
                    Some('r') => out.push('\r'),
                    Some('t') => out.push('\t'),
                    Some('"') => out.push('"'),
                    Some('\\') => out.push('\\'),
                    Some(other) => {
                        out.push('\\');
                        out.push(other);
                    }
                    None => out.push('\\'),
                }
            } else {
                out.push(ch);
            }
        }
        return out;
    }
    if let Some(inner) = s.strip_prefix('\'').and_then(|v| v.strip_suffix('\'')) {
        return inner.replace("''", "'");
    }
    s.to_string()
}

/// Parse an inline YAML flow sequence such as `["digest", "GUARDIAN"]`.
fn parse_inline_list(raw: &str) -> Vec<String> {
    let s = strip_yaml_comment(raw).trim();
    let Some(inner) = s.strip_prefix('[').and_then(|v| v.strip_suffix(']')) else {
        return Vec::new();
    };
    let mut items = Vec::new();
    let mut cur = String::new();
    let mut in_single = false;
    let mut in_double = false;
    let mut escaped = false;

    for ch in inner.chars() {
        if in_double {
            cur.push(ch);
            if escaped {
                escaped = false;
            } else if ch == '\\' {
                escaped = true;
            } else if ch == '"' {
                in_double = false;
            }
            continue;
        }
        if in_single {
            cur.push(ch);
            if ch == '\'' {
                in_single = false;
            }
            continue;
        }
        match ch {
            '"' => {
                in_double = true;
                cur.push(ch);
            }
            '\'' => {
                in_single = true;
                cur.push(ch);
            }
            ',' => {
                let val = unquote_yaml_scalar(&cur);
                if !val.is_empty() {
                    items.push(val);
                }
                cur.clear();
            }
            _ => cur.push(ch),
        }
    }
    let tail = unquote_yaml_scalar(&cur);
    if !tail.is_empty() {
        items.push(tail);
    }
    items
}

/// Split a YAML mapping line (`key: value`) on the first `:` outside quotes.
fn split_yaml_kv(line: &str) -> Option<(&str, &str)> {
    let mut in_single = false;
    let mut in_double = false;
    let mut escaped = false;

    for (idx, ch) in line.char_indices() {
        if in_double {
            if escaped {
                escaped = false;
            } else if ch == '\\' {
                escaped = true;
            } else if ch == '"' {
                in_double = false;
            }
            continue;
        }
        if in_single {
            if ch == '\'' {
                in_single = false;
            }
            continue;
        }
        match ch {
            '"' => in_double = true,
            '\'' => in_single = true,
            ':' => {
                let after = &line[idx + 1..];
                if after.is_empty() || after.starts_with(|c: char| c.is_whitespace()) {
                    return Some((line[..idx].trim(), after.trim()));
                }
            }
            _ => {}
        }
    }
    None
}

fn strip_list_dash(trimmed: &str) -> Option<&str> {
    if let Some(rest) = trimmed.strip_prefix("- ") {
        Some(rest.trim())
    } else if trimmed == "-" {
        Some("")
    } else {
        None
    }
}

fn parse_agents_map_yaml(text: &str) -> AgentsMapConfig {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let mut cfg = AgentsMapConfig::default();
    let mut section = Section::None;
    let mut l1_item_indent: usize = 0;
    let mut in_l1_needles = false;
    let mut current_wiring_idx: Option<usize> = None;
    let mut current_needle_key: Option<String> = None;

    for raw_line in text.lines() {
        let cleaned = strip_yaml_comment(raw_line);
        let trimmed = cleaned.trim();
        if trimmed.is_empty() {
            continue;
        }
        let indent = raw_line.len() - raw_line.trim_start_matches([' ', '\t']).len();

        if indent == 0 {
            in_l1_needles = false;
            current_wiring_idx = None;
            current_needle_key = None;

            let Some((raw_key, raw_val)) = split_yaml_kv(trimmed) else {
                section = Section::None;
                continue;
            };
            let key = unquote_yaml_scalar(raw_key);
            let val = raw_val.trim();

            match key.as_str() {
                "max_lines" => {
                    if let Ok(parsed) = unquote_yaml_scalar(val).parse::<usize>() {
                        if parsed > 0 {
                            cfg.max_lines = parsed;
                        }
                    }
                    section = Section::None;
                }
                "root_file" => {
                    let parsed = unquote_yaml_scalar(val);
                    if !parsed.is_empty() {
                        cfg.root_file = Some(parsed);
                    }
                    section = Section::None;
                }
                "root_needles" => {
                    if val.starts_with('[') {
                        cfg.root_needles = parse_inline_list(val);
                        section = Section::None;
                    } else {
                        section = Section::RootNeedles;
                    }
                }
                "l1_headings" => {
                    if val.starts_with('[') {
                        cfg.l1_headings = parse_inline_list(val);
                        section = Section::None;
                    } else {
                        section = Section::L1Headings;
                    }
                }
                "l1" => {
                    section = Section::L1;
                }
                "forbidden_oss" => {
                    if val.starts_with('[') {
                        cfg.forbidden_oss = parse_inline_list(val);
                        section = Section::None;
                    } else {
                        section = Section::ForbiddenOss;
                    }
                }
                "vendor_roots" => {
                    if val.starts_with('[') {
                        cfg.vendor_roots = parse_inline_list(val);
                        section = Section::None;
                    } else {
                        section = Section::VendorRoots;
                    }
                }
                "wiring" => {
                    section = Section::Wiring;
                }
                "needles" => {
                    section = Section::Needles;
                }
                _ => {
                    section = Section::None;
                }
            }
            continue;
        }

        match section {
            Section::RootNeedles => {
                if let Some(item) = strip_list_dash(trimmed) {
                    cfg.root_needles.push(unquote_yaml_scalar(item));
                }
            }
            Section::L1Headings => {
                if let Some(item) = strip_list_dash(trimmed) {
                    cfg.l1_headings.push(unquote_yaml_scalar(item));
                }
            }
            Section::ForbiddenOss => {
                if let Some(item) = strip_list_dash(trimmed) {
                    cfg.forbidden_oss.push(unquote_yaml_scalar(item));
                }
            }
            Section::VendorRoots => {
                if let Some(item) = strip_list_dash(trimmed) {
                    cfg.vendor_roots.push(unquote_yaml_scalar(item));
                }
            }
            Section::L1 => {
                if let Some(after_dash) = strip_list_dash(trimmed) {
                    if in_l1_needles && indent > l1_item_indent {
                        if let Some(last) = cfg.l1.last_mut() {
                            last.needles.push(unquote_yaml_scalar(after_dash));
                        }
                    } else {
                        l1_item_indent = indent;
                        in_l1_needles = false;
                        let mut entry = L1Entry::default();
                        if let Some((k, v)) = split_yaml_kv(after_dash) {
                            let k = unquote_yaml_scalar(k);
                            if k == "name" {
                                entry.name = unquote_yaml_scalar(v);
                            } else if k == "needles" {
                                if v.starts_with('[') {
                                    entry.needles = parse_inline_list(v);
                                } else if v.is_empty() {
                                    in_l1_needles = true;
                                }
                            }
                        }
                        cfg.l1.push(entry);
                    }
                } else if let Some((k, v)) = split_yaml_kv(trimmed) {
                    let k = unquote_yaml_scalar(k);
                    if let Some(last) = cfg.l1.last_mut() {
                        if k == "name" {
                            last.name = unquote_yaml_scalar(v);
                            in_l1_needles = false;
                        } else if k == "needles" {
                            if v.starts_with('[') {
                                last.needles = parse_inline_list(v);
                                in_l1_needles = false;
                            } else if v.is_empty() {
                                in_l1_needles = true;
                            }
                        }
                    }
                }
            }
            Section::Wiring => {
                if let Some(item) = strip_list_dash(trimmed) {
                    if let Some(idx) = current_wiring_idx {
                        cfg.wiring[idx].1.push(unquote_yaml_scalar(item));
                    }
                } else if let Some((group_raw, val)) = split_yaml_kv(trimmed) {
                    let group = unquote_yaml_scalar(group_raw);
                    let items = if val.starts_with('[') {
                        parse_inline_list(val)
                    } else {
                        Vec::new()
                    };
                    cfg.wiring.push((group, items));
                    current_wiring_idx = Some(cfg.wiring.len() - 1);
                }
            }
            Section::Needles => {
                if let Some(item) = strip_list_dash(trimmed) {
                    if let Some(ref key) = current_needle_key {
                        cfg.needles
                            .entry(key.clone())
                            .or_default()
                            .push(unquote_yaml_scalar(item));
                    }
                } else if let Some((key_raw, val)) = split_yaml_kv(trimmed) {
                    let key = unquote_yaml_scalar(key_raw);
                    let items = if val.starts_with('[') {
                        parse_inline_list(val)
                    } else {
                        Vec::new()
                    };
                    cfg.needles.insert(key.clone(), items);
                    current_needle_key = Some(key);
                }
            }
            Section::None => {}
        }
    }

    cfg
}

fn resolve_with_legacy_fallback(vault: &Path, rel: &str) -> PathBuf {
    let direct = vault.join(rel);
    if direct.exists() {
        return direct;
    }
    // Mirror `,.code-harness.virtual-fs.py` Tier-1 legacy segment rewrites
    // so live-vault wiring/vendor checks match Python `,.py.vault.agents-map.py` byte-for-byte.
    let healed = rel
        .replace("911.vein/911-001.py", "912.vein/912-001.py") // R-FID-EXEMPT: legacy-rewrite
        .replace("911.vein/911-003.yaml", "912.vein/912-005.yaml") // R-FID-EXEMPT: legacy-rewrite
        .replace("911.vein/", "912.vein/") // R-FID-EXEMPT: legacy-rewrite
        .replace("913.data/", "914.data/") // R-FID-EXEMPT: legacy-rewrite
        .replace("917.vendor", "914.data"); // R-FID-EXEMPT: legacy-rewrite
    if healed != rel {
        let cand = vault.join(&healed);
        if cand.exists() {
            return cand;
        }
    }
    direct
}

/// Exact port of `,.py.vault.agents-map.py::check`.
pub fn check_agents_map(vault: &Path) -> AgentsMapReport {
    let cfg_path = vault.join(AGENTS_MAP_CFG_REL);
    if !cfg_path.is_file() {
        return AgentsMapReport {
            ok: false,
            l1: Vec::new(),
            errors: vec!["missing ,.yaml.vault.agents-map.yaml".to_string()],
        };
    }

    let cfg_text = match fs::read_to_string(&cfg_path) {
        Ok(text) => text,
        Err(err) => {
            return AgentsMapReport {
                ok: false,
                l1: Vec::new(),
                errors: vec![format!(
                    "failed reading ,.yaml.vault.agents-map.yaml: {err}"
                )],
            };
        }
    };

    let cfg = parse_agents_map_yaml(&cfg_text);
    if cfg.l1.is_empty() {
        return AgentsMapReport {
            ok: false,
            l1: Vec::new(),
            errors: vec!["empty l1 in yaml".to_string()],
        };
    }

    let l1_names: Vec<String> = cfg.l1.iter().map(|row| row.name.clone()).collect();
    let mut errors: Vec<String> = Vec::new();
    let max_lines = if cfg.max_lines == 0 {
        80
    } else {
        cfg.max_lines
    };

    // 1. Root anchor doc (root_file from YAML defaulting to VAULT.md, fallback space.md / legacy AGENTS.md)
    let primary_root = cfg
        .root_file
        .as_deref()
        .filter(|s| !s.is_empty())
        .unwrap_or("VAULT.md");
    let primary_path = vault.join(primary_root);
    let (root_name, root_path) = if primary_path.is_file() {
        (primary_root.to_string(), primary_path)
    } else if primary_root == "VAULT.md" && vault.join("space.md").is_file() {
        ("space.md".to_string(), vault.join("space.md"))
    } else if cfg.root_file.is_none() && vault.join("AGENTS.md").is_file() {
        ("AGENTS.md".to_string(), vault.join("AGENTS.md"))
    } else {
        (primary_root.to_string(), primary_path)
    };
    if !root_path.is_file() {
        errors.push(format!("missing root {root_name}"));
    } else {
        match fs::read_to_string(&root_path) {
            Ok(text) => {
                for needle in &cfg.root_needles {
                    if !text.contains(needle.as_str()) {
                        errors.push(format!("root {root_name} missing {}", py_repr(needle)));
                    }
                }
            }
            Err(err) => {
                errors.push(format!("failed reading root {root_name}: {err}"));
            }
        }
    }

    // 2. L1 AGENTS.md files
    for row in &cfg.l1 {
        let path = vault.join(&row.name).join("AGENTS.md");
        if !path.is_file() {
            errors.push(format!("missing {}/AGENTS.md", row.name));
            continue;
        }
        let text = match fs::read_to_string(&path) {
            Ok(t) => t,
            Err(err) => {
                errors.push(format!("failed reading {}/AGENTS.md: {err}", row.name));
                continue;
            }
        };
        let n = text.lines().count();
        if n > max_lines {
            errors.push(format!("{}/AGENTS.md too long ({n}>{max_lines})", row.name));
        }
        for needle in cfg.l1_headings.iter().chain(row.needles.iter()) {
            if !text.contains(needle.as_str()) {
                errors.push(format!(
                    "{}/AGENTS.md missing {}",
                    row.name,
                    py_repr(needle)
                ));
            }
        }
    }

    // 3. Wiring files
    for (group, paths) in &cfg.wiring {
        for rel in paths {
            if !resolve_with_legacy_fallback(vault, rel).is_file() {
                errors.push(format!("wiring {group} missing {rel}"));
            }
        }
    }

    // 4. Needles on the exact 4 pairs
    for &(key, rel) in NEEDLE_PAIRS {
        let path = vault.join(rel);
        if !path.is_file() {
            continue;
        }
        let Ok(text) = fs::read_to_string(&path) else {
            continue;
        };
        if let Some(expected_needles) = cfg.needles.get(key) {
            for needle in expected_needles {
                if !text.contains(needle.as_str()) {
                    errors.push(format!("{rel} missing {}", py_repr(needle)));
                }
            }
        }
    }

    // 5. Forbidden OSS under vendor_roots
    let forbidden: Vec<String> = cfg.forbidden_oss.iter().map(|s| s.to_lowercase()).collect();
    for rel in &cfg.vendor_roots {
        let root_dir = resolve_with_legacy_fallback(vault, rel);
        if !root_dir.is_dir() {
            continue;
        }
        let Ok(entries) = fs::read_dir(&root_dir) else {
            continue;
        };
        let mut names: Vec<String> = entries
            .flatten()
            .map(|entry| entry.file_name().to_string_lossy().into_owned())
            .collect();
        names.sort();
        for child_name in names {
            let low = child_name.to_lowercase();
            if forbidden.iter().any(|tok| low.contains(tok.as_str())) {
                errors.push(format!("forbidden OSS present: {rel}/{child_name}"));
            }
        }
    }

    AgentsMapReport {
        ok: errors.is_empty(),
        l1: l1_names,
        errors,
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
                "vault_audit_agents_map_{tag}_{}_{}",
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
    fn test_py_repr_matches_python() {
        assert_eq!(py_repr("### 1. Do"), "'### 1. Do'");
        assert_eq!(py_repr("### 2. Don't"), "\"### 2. Don't\"");
        assert_eq!(py_repr("a'b\"c"), r#"'a\'b"c'"#);
        assert_eq!(py_repr("기본 로드 금지"), "'기본 로드 금지'");
    }

    #[test]
    fn test_missing_config_returns_error() {
        let td = TempDir::new("missing_cfg");
        let rep = check_agents_map(td.path());
        assert!(!rep.ok);
        assert!(rep.l1.is_empty());
        assert_eq!(rep.errors, vec!["missing ,.yaml.vault.agents-map.yaml"]);
    }

    #[test]
    fn test_full_pass_and_failure_cases_on_temp_dir() {
        let td = TempDir::new("cases");
        let v = td.path();
        let inbox_rel = vault_core::folder_id::rel_by_id(v, "7axvmt6wzn", "000.Inbox");
        let maint_rel = vault_core::folder_id::rel_by_id(v, "q0xak1fez2", "900.maintenance");
        let data_rel = vault_core::folder_id::rel_by_id(v, "8rhnifpzxq", "");
        let py_rel = vault_core::folder_id::rel_by_id(v, "jykjezukut", "");

        let yaml = format!(
            r####"
# test config
max_lines: 5
root_file: "VAULT.md"
root_needles:
  - "### 0. Load map"
  - "letitloop"
l1_headings:
  - "### 1. Do"
  - "### 2. Don't"
l1:
  - name: {inbox_rel}
    needles: ["digest", "GUARDIAN"]
  - name: {maint_rel}
    needles: ["verify-loop"]
forbidden_oss:
  - letitloop
  - loop-guard
vendor_roots:
  - {data_rel}
wiring:
  knowledge:
    - {py_rel}/,.py.sync.cli.py
  guard:
    - .cursor/hooks.json
needles:
  constraint_gate:
    - letitloop
  hooks:
    - intent-constraint-gate
  cursor_loop:
    - prove
"####
        );
        write_file(v, AGENTS_MAP_CFG_REL, &yaml);
        write_file(v, "VAULT.md", "### 0. Load map\nno letitloop allowed\n");
        write_file(
            v,
            &format!("{inbox_rel}/AGENTS.md"),
            "### 1. Do\ndigest\n### 2. Don't\nGUARDIAN\n",
        );
        write_file(
            v,
            &format!("{maint_rel}/AGENTS.md"),
            "### 1. Do\nverify-loop\n### 2. Don't\n",
        );
        write_file(v, &format!("{py_rel}/,.py.sync.cli.py"), "# sync\n");
        write_file(
            v,
            &format!("{py_rel}/,.py.intent.constraint-gate.py"),
            "FORBIDDEN = ['letitloop']\n",
        );
        write_file(
            v,
            ".cursor/hooks.json",
            "{\"hook\": \"intent-constraint-gate\"}\n",
        );
        write_file(
            v,
            &format!("{py_rel}/,.py.herdr.cursor-loop.py"),
            "def prove(): pass\n",
        );

        let ok_rep = check_agents_map(v);
        assert!(ok_rep.ok, "expected ok, got: {:?}", ok_rep.errors);
        assert_eq!(ok_rep.l1, vec![inbox_rel.clone(), maint_rel.clone()]);
        assert!(ok_rep.errors.is_empty());

        // Trigger multiple failures: too long, missing heading with apostrophe, missing needle, forbidden OSS under 914.data
        write_file(
            v,
            &format!("{inbox_rel}/AGENTS.md"),
            "line1\nline2\nline3\nline4\nline5\nline6\n### 1. Do\ndigest\n",
        );
        write_file(v, ".cursor/hooks.json", "{}\n");
        fs::create_dir_all(v.join(&data_rel).join("My-Loop-Guard-v2")).unwrap();

        let fail_rep = check_agents_map(v);
        assert!(!fail_rep.ok);
        assert!(fail_rep
            .errors
            .contains(&format!("{inbox_rel}/AGENTS.md too long (8>5)")));
        assert!(fail_rep
            .errors
            .contains(&format!("{inbox_rel}/AGENTS.md missing \"### 2. Don't\"")));
        assert!(fail_rep
            .errors
            .contains(&format!("{inbox_rel}/AGENTS.md missing 'GUARDIAN'")));
        assert!(fail_rep
            .errors
            .contains(&".cursor/hooks.json missing 'intent-constraint-gate'".to_string()));
        assert!(fail_rep
            .errors
            .contains(&format!("forbidden OSS present: {data_rel}/My-Loop-Guard-v2")));
    }

    #[test]
    fn test_root_file_default_vault_md_and_space_md_fallback() {
        let td = TempDir::new("root_fallback");
        let v = td.path();
        let inbox_rel = vault_core::folder_id::rel_by_id(v, "7axvmt6wzn", "000.Inbox");

        // No explicit root_file -> defaults to VAULT.md, falls back to space.md.
        let yaml = format!(
            r####"
max_lines: 10
root_needles:
  - "### 0. Load map"
l1_headings:
  - "### 1. Do"
l1:
  - name: {inbox_rel}
    needles: ["digest"]
"####
        );
        write_file(v, AGENTS_MAP_CFG_REL, &yaml);
        write_file(v, "space.md", "### 0. Load map\n");
        write_file(v, &format!("{inbox_rel}/AGENTS.md"), "### 1. Do\ndigest\n");

        let rep = check_agents_map(v);
        assert!(rep.ok, "expected space.md fallback ok, got: {:?}", rep.errors);

        // Removing space.md reports missing root VAULT.md (the default).
        fs::remove_file(v.join("space.md")).unwrap();
        let miss_rep = check_agents_map(v);
        assert!(!miss_rep.ok);
        assert!(miss_rep.errors.contains(&"missing root VAULT.md".to_string()));
    }

    #[test]
    fn test_live_vault_agents_map_smoke() {
        let vault_buf = std::env::var("VAULT_ROOT").map(std::path::PathBuf::from).unwrap_or_default();
        let vault = vault_buf.as_path();
        if !vault.join(AGENTS_MAP_CFG_REL).is_file() {
            return;
        }
        let rep = check_agents_map(vault);
        assert_eq!(
            rep.l1,
            vec![
                "000.Inbox",
                "100.Atlas",
                "200.Docket",
                "300.Field",
                "400.Archive",
                "400.Archive/480.Publish",
                "900.maintenance",
            ]
        );
        assert!(
            rep.ok,
            "expected live agents-map ok, errors: {:?}",
            rep.errors
        );
    }
}
