use once_cell::sync::Lazy;
use regex::Regex;
use serde::Serialize;
use std::collections::HashMap;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(untagged)]
pub enum YamlValue {
    Scalar(String),
    List(Vec<String>),
}

impl YamlValue {
    pub fn is_empty(&self) -> bool {
        match self {
            YamlValue::Scalar(s) => s.trim().is_empty(),
            YamlValue::List(v) => v.is_empty(),
        }
    }

    pub fn scalar_text(&self) -> String {
        match self {
            YamlValue::Scalar(s) => s.clone(),
            YamlValue::List(v) => v.join(" "),
        }
    }

    pub fn as_list(&self) -> Vec<String> {
        match self {
            YamlValue::Scalar(s) => {
                if s.trim().is_empty() {
                    Vec::new()
                } else {
                    vec![s.clone()]
                }
            }
            YamlValue::List(v) => v.clone(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct OutlinkEntry {
    pub raw_line: String,
    pub fid: Option<String>,
    pub comment_stem: Option<String>,
}

/// Split YAML frontmatter and body matching Python `split_frontmatter`.
pub fn split_frontmatter(text: &str) -> (&str, &str) {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    if !text.starts_with("---") {
        return ("", text);
    }
    let after_open = if let Some(rest) = text.strip_prefix("---\r\n") {
        rest
    } else if let Some(rest) = text.strip_prefix("---\n") {
        rest
    } else {
        return ("", text);
    };

    if let Some(pos) = after_open.find("\n---") {
        let fm_slice = &after_open[..pos];
        let fm_trimmed = fm_slice.strip_suffix('\r').unwrap_or(fm_slice);
        let body_start = pos + 4;
        let body = &after_open[body_start..];
        return (fm_trimmed, body);
    }
    ("", text)
}

static LIST_ITEM_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^\s+-\s+(.+)$").unwrap());
static KEY_VAL_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^([\w][\w-]*)\s*:\s*(.*)$").unwrap());
static OUTLINK_FID_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r#"^-\s*["']?([A-Za-z0-9_.-]+)["']?(?:\s*#\s*(.+))?$"#).unwrap());

/// Parse top-level YAML keys and scalar/list values identically to `yaml.required-check.py::parse_yaml_keys`.
pub fn parse_yaml_keys(yaml_text: &str) -> HashMap<String, YamlValue> {
    let mut props: HashMap<String, YamlValue> = HashMap::new();
    let mut current_key: Option<String> = None;
    let mut list_items: Vec<String> = Vec::new();

    for line in yaml_text.lines() {
        if let Some(caps) = LIST_ITEM_RE.captures(line) {
            if current_key.is_some() {
                list_items.push(caps[1].trim().to_string());
            }
        } else if let Some(caps) = KEY_VAL_RE.captures(line) {
            if let Some(prev_key) = current_key.take() {
                if !list_items.is_empty() {
                    props.insert(prev_key, YamlValue::List(std::mem::take(&mut list_items)));
                }
            }
            let k = caps[1].to_string();
            let v = caps[2].trim().to_string();
            props.insert(k.clone(), YamlValue::Scalar(v));
            current_key = Some(k);
            list_items.clear();
        }
    }

    if let Some(prev_key) = current_key {
        if !list_items.is_empty() {
            props.insert(prev_key, YamlValue::List(list_items));
        }
    }

    props
}

/// Fast zero-regex extraction of `file_id:` from the top of a Markdown/YAML file.
pub fn extract_file_id_from_head(head: &str) -> Option<String> {
    for raw_line in head.lines() {
        let line = raw_line.trim_end_matches('\r');
        if let Some(rest) = line.strip_prefix("file_id:") {
            let trimmed = rest.trim();
            let unquoted = trimmed
                .strip_prefix('"')
                .and_then(|s| s.strip_suffix('"'))
                .or_else(|| {
                    trimmed
                        .strip_prefix('\'')
                        .and_then(|s| s.strip_suffix('\''))
                })
                .unwrap_or(trimmed)
                .trim();
            if !unquoted.is_empty()
                && unquoted
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'.' || b == b'-')
            {
                return Some(unquoted.to_string());
            }
        }
    }
    None
}

/// Extract `ids_outlink:` items from YAML frontmatter matching `token-tools.py::cmd_tlinks`.
pub fn extract_ids_outlink(text: &str) -> Option<Vec<OutlinkEntry>> {
    let (fm, _) = split_frontmatter(text);
    if fm.is_empty() {
        return None;
    }

    let mut in_block = false;
    let mut entries = Vec::new();
    for raw_line in fm.lines() {
        let line = raw_line.trim_end_matches('\r');
        if !in_block {
            if line.starts_with("ids_outlink:") {
                in_block = true;
            }
            continue;
        }
        // Stop at next top-level key
        if let Some(first) = line.bytes().next() {
            if (first.is_ascii_alphabetic() || first == b'_') && line.contains(':') {
                break;
            }
        }
        let s = line.trim();
        if !s.starts_with('-') {
            continue;
        }
        if let Some(caps) = OUTLINK_FID_RE.captures(s) {
            let fid = caps[1].trim().to_string();
            let comment = caps
                .get(2)
                .map(|m| m.as_str().trim().to_string())
                .filter(|c| !c.is_empty());
            entries.push(OutlinkEntry {
                raw_line: s.to_string(),
                fid: Some(fid),
                comment_stem: comment,
            });
        } else {
            entries.push(OutlinkEntry {
                raw_line: s.to_string(),
                fid: None,
                comment_stem: None,
            });
        }
    }

    if in_block {
        Some(entries)
    } else {
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_frontmatter_and_outlinks() {
        let doc = "---\ntitle: \"test\"\nfile_id: \"abc1234567\"\nids_outlink:\n  - \"exnote0261\"  # ,.taskill.vault.indexing-guide\n  - \"[[other]]\"\ntags:\n  - \"f_sci/cs\"\n---\n### 1. Body\n";
        let (fm, body) = split_frontmatter(doc);
        assert!(fm.contains("file_id"));
        assert!(body.contains("### 1. Body"));
        assert_eq!(
            extract_file_id_from_head(fm),
            Some("abc1234567".to_string())
        );
        let keys = parse_yaml_keys(fm);
        assert_eq!(
            keys.get("tags"),
            Some(&YamlValue::List(vec!["\"f_sci/cs\"".to_string()]))
        );
        let links = extract_ids_outlink(doc).unwrap();
        assert_eq!(links.len(), 2);
        assert_eq!(links[0].fid.as_deref(), Some("exnote0261"));
        assert_eq!(
            links[0].comment_stem.as_deref(),
            Some(",.taskill.vault.indexing-guide")
        );
        assert_eq!(links[1].fid, None);
    }
}
