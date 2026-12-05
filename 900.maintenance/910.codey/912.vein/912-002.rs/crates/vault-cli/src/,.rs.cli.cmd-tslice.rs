use once_cell::sync::Lazy;
use regex::Regex;
use std::collections::BTreeSet;
use std::fmt::Write as _;
use std::fs;
use std::path::Path;

use crate::py_parser;

static LINE_RANGE_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?i)^L?(\d+)\s*[:\-]\s*L?(\d+)$").unwrap());
static FENCE_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^\s*(`{3,}|~{3,})").unwrap());
static HEADING_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^(#{1,6})\s+(.+)$").unwrap());

pub fn render_slice(rel: &str, text: &str, is_py: bool, selector: &str) -> Option<String> {
    let lines: Vec<&str> = text.lines().collect();
    let spec = selector.trim();
    let mut out = String::new();

    // 1) Line range selector: "10:50" or "L10-L50" or "10-50"
    if let Some(caps) = LINE_RANGE_RE.captures(spec) {
        let raw_s: usize = caps[1].parse().unwrap_or(1);
        let raw_e: usize = caps[2].parse().unwrap_or(0);
        let s_ln = raw_s.max(1);
        let e_ln = raw_e.min(lines.len());
        let _ = writeln!(out, "=== SLICE {rel} L{s_ln}-L{e_ln} ===");
        for idx in s_ln..=e_ln {
            let _ = writeln!(out, "{idx:04}: {}", lines[idx - 1]);
        }
        return Some(out);
    }

    // 2) Python symbol selector
    if is_py {
        if let Some(sym) = py_parser::find_python_symbol(&lines, spec) {
            let s_ln = sym.start_line.max(1);
            let e_ln = sym.end_line.min(lines.len());
            let _ = writeln!(out, "=== SLICE {rel} symbol={spec} (L{s_ln}-L{e_ln}) ===");
            for idx in s_ln..=e_ln {
                let _ = writeln!(out, "{idx:04}: {}", lines[idx - 1]);
            }
            return Some(out);
        }
    }

    // 3a) YAML frontmatter selector
    let q_low = spec.to_lowercase();
    if matches!(q_low.as_str(), "yaml" | "frontmatter" | "fm")
        && !lines.is_empty()
        && lines[0].trim() == "---"
    {
        let limit = lines.len().min(150);
        for (idx, ln) in lines.iter().enumerate().take(limit).skip(1) {
            if ln.trim() == "---" {
                let end = idx + 1;
                let _ = writeln!(out, "=== SLICE {rel} YAML (L1-L{end}) ===");
                for k in 1..=end {
                    let _ = writeln!(out, "{k:04}: {}", lines[k - 1]);
                }
                return Some(out);
            }
        }
    }

    // 3b) Markdown heading selector
    let prefix_re = Regex::new(&format!(r"^{}\b", regex::escape(spec))).ok();
    let mut in_fence = false;
    let mut match_start: Option<usize> = None;
    let mut match_lvl = 0usize;
    let mut match_end = lines.len();

    for (i, ln) in lines.iter().enumerate() {
        let idx = i + 1;
        if FENCE_RE.is_match(ln) {
            in_fence = !in_fence;
            continue;
        }
        if in_fence {
            continue;
        }
        if let Some(caps) = HEADING_RE.captures(ln) {
            let lvl = caps[1].len();
            let htext = caps[2].trim();
            if match_start.is_none() {
                let contains_ci = htext.to_lowercase().contains(&q_low);
                let prefix_match = prefix_re.as_ref().is_some_and(|re| re.is_match(htext));
                if contains_ci || prefix_match {
                    match_start = Some(idx);
                    match_lvl = lvl;
                }
            } else if lvl <= match_lvl {
                match_end = idx - 1;
                break;
            }
        }
    }

    if let Some(s_ln) = match_start {
        let _ = writeln!(
            out,
            "=== SLICE {rel} heading='{spec}' (L{s_ln}-L{match_end}) ==="
        );
        for idx in s_ln..=match_end {
            let _ = writeln!(out, "{idx:04}: {}", lines[idx - 1]);
        }
        return Some(out);
    }

    // 4) Fallback: keyword context window (-5..=+6 lines around first 5 hits, max 80 lines)
    let hit_indices: Vec<usize> = lines
        .iter()
        .enumerate()
        .filter_map(|(i, ln)| {
            if ln.to_lowercase().contains(&q_low) {
                Some(i + 1)
            } else {
                None
            }
        })
        .collect();

    if !hit_indices.is_empty() {
        let mut shown_lines = BTreeSet::new();
        for &h in hit_indices.iter().take(5) {
            let start = h.saturating_sub(5).max(1);
            let end = (h + 6).min(lines.len());
            for k in start..=end {
                shown_lines.insert(k);
            }
        }
        let _ = writeln!(
            out,
            "=== SLICE {rel} keyword='{spec}' ({} hits) ===",
            hit_indices.len()
        );
        let mut prev = 0usize;
        for idx in shown_lines.into_iter().take(80) {
            if prev != 0 && idx > prev + 1 {
                let _ = writeln!(out, "  ...");
            }
            let _ = writeln!(out, "{idx:04}: {}", lines[idx - 1]);
            prev = idx;
        }
        return Some(out);
    }

    None
}

pub fn run(vault: &Path, target: &str, selector: &str) -> u8 {
    let path = match vault_core::resolve_target_path(vault, target, None) {
        Ok(p) => p,
        Err(err) => {
            eprintln!("[ERR] {target}: {err}");
            return 1;
        }
    };
    let raw = match fs::read(&path) {
        Ok(bytes) => bytes,
        Err(err) => {
            eprintln!("[ERR] {target}: {err}");
            return 1;
        }
    };
    let rel = vault_core::to_vault_rel(vault, &path);
    let is_py = path
        .extension()
        .and_then(|e| e.to_str())
        .is_some_and(|e| e.eq_ignore_ascii_case("py"));
    let text = String::from_utf8_lossy(&raw);
    match render_slice(&rel, &text, is_py, selector) {
        Some(out) => {
            print!("{out}");
            0
        }
        None => {
            eprintln!("[MISS] Selector '{}' not found in {rel}", selector.trim());
            1
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_slice_line_range_and_yaml_and_heading() {
        let md = "\
---
title: \"테스트\"
file_id: \"fid0000001\"
---
### 1. 소개
첫 줄
#### 1.1 하위
둘째 줄
### 2. 다음
셋째 줄
";
        let range_out = render_slice("doc.md", md, false, "L5-L6").unwrap();
        assert_eq!(
            range_out,
            "=== SLICE doc.md L5-L6 ===\n0005: ### 1. 소개\n0006: 첫 줄\n"
        );

        let yaml_out = render_slice("doc.md", md, false, "YAML").unwrap();
        assert_eq!(
            yaml_out,
            "=== SLICE doc.md YAML (L1-L4) ===\n0001: ---\n0002: title: \"테스트\"\n0003: file_id: \"fid0000001\"\n0004: ---\n"
        );

        let head_out = render_slice("doc.md", md, false, "소개").unwrap();
        assert_eq!(
            head_out,
            "=== SLICE doc.md heading='소개' (L5-L8) ===\n0005: ### 1. 소개\n0006: 첫 줄\n0007: #### 1.1 하위\n0008: 둘째 줄\n"
        );
    }

    #[test]
    fn test_slice_python_symbol_and_keyword_and_miss() {
        let py = "\
class Runner:
    def execute(self, cmd: str) -> int:
        # 한국어 주석
        return 0

def standalone():
    pass
";
        let sym_out = render_slice("app.py", py, true, "execute").unwrap();
        assert_eq!(
            sym_out,
            "=== SLICE app.py symbol=execute (L2-L4) ===\n0002:     def execute(self, cmd: str) -> int:\n0003:         # 한국어 주석\n0004:         return 0\n"
        );

        let kw_out = render_slice("app.py", py, true, "한국어").unwrap();
        assert!(kw_out.starts_with("=== SLICE app.py keyword='한국어' (1 hits) ===\n"));
        assert!(kw_out.contains("0003:         # 한국어 주석\n"));

        assert!(render_slice("app.py", py, true, "nonexistent_xyz").is_none());
    }

    #[test]
    fn test_slice_keyword_gap_marker_and_fence_ignored_in_heading() {
        let mut lines = vec![
            "```md".to_string(),
            "## 가짜 헤딩".to_string(),
            "```".to_string(),
        ];
        for i in 4..=40 {
            if i == 5 || i == 30 {
                lines.push(format!("line {i} TARGET_TOKEN 한글"));
            } else {
                lines.push(format!("line {i} filler"));
            }
        }
        let doc = lines.join("\n") + "\n";

        // Fenced heading must NOT match as heading; falls back to keyword match
        let fake_head = render_slice("note.md", &doc, false, "가짜 헤딩").unwrap();
        assert!(fake_head.starts_with("=== SLICE note.md keyword='가짜 헤딩' (1 hits) ===\n"));

        // Distant keyword hits must emit gap marker `  ...`
        let kw_gap = render_slice("note.md", &doc, false, "target_token").unwrap();
        assert!(kw_gap.starts_with("=== SLICE note.md keyword='target_token' (2 hits) ===\n"));
        assert!(kw_gap.contains("\n  ...\n"));
        assert!(kw_gap.contains("0005: line 5 TARGET_TOKEN 한글\n"));
        assert!(kw_gap.contains("0030: line 30 TARGET_TOKEN 한글\n"));
    }
}
