use once_cell::sync::Lazy;
use regex::Regex;
use std::fmt::Write as _;
use std::fs;
use std::path::Path;

use crate::py_parser::{self, PyTopItem};

static YAML_KEY_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"^(title|file_id|type|category|aliases|skill_spec|rule_spec):").unwrap()
});
static FENCE_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^\s*(`{3,}|~{3,})").unwrap());
static HEADING_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"^(#{1,6})\s+(.+)$").unwrap());

fn truncate_chars(s: &str, max_chars: usize) -> String {
    s.chars().take(max_chars).collect()
}

pub fn render_skeleton(
    rel: &str,
    text: &str,
    file_size: usize,
    is_py: bool,
    max_lines: usize,
) -> String {
    let lines: Vec<&str> = text.lines().collect();
    let mut out = String::new();
    let _ = writeln!(
        out,
        "=== SKELETON: {rel} ({} lines, {file_size} bytes) ===",
        lines.len()
    );

    if is_py {
        let outline = py_parser::parse_python_outline(&lines);
        if let Some(doc) = outline.module_doc {
            let _ = writeln!(out, "  [module doc] \"{}\"", truncate_chars(&doc, 100));
        }
        let mut shown = 0usize;
        for item in &outline.top_items {
            if max_lines == 0 {
                let _ = writeln!(out, "  ... (truncated at 0 top-level symbols)");
                break;
            }
            match item {
                PyTopItem::Func(f) => {
                    let _ = writeln!(
                        out,
                        "  L{:04}-L{:04}  def {}({})",
                        f.start_line,
                        f.end_line,
                        f.name,
                        f.args.join(", ")
                    );
                    shown += 1;
                }
                PyTopItem::Class(c) => {
                    let _ = writeln!(
                        out,
                        "  L{:04}-L{:04}  class {}:",
                        c.symbol.start_line, c.symbol.end_line, c.symbol.name
                    );
                    shown += 1;
                    for m in &c.methods {
                        let _ = writeln!(
                            out,
                            "    L{:04}-L{:04}  .{}({})",
                            m.start_line,
                            m.end_line,
                            m.name,
                            m.args.join(", ")
                        );
                    }
                }
            }
            if shown >= max_lines {
                let _ = writeln!(out, "  ... (truncated at {max_lines} top-level symbols)");
                break;
            }
        }
        return out;
    }

    // Markdown / YAML / general text skeleton
    let mut fm_end = 0usize;
    if !lines.is_empty() && lines[0].trim() == "---" {
        let limit = lines.len().min(120);
        for (idx, ln) in lines.iter().enumerate().take(limit).skip(1) {
            if ln.trim() == "---" {
                fm_end = idx + 1;
                break;
            }
        }
        let _ = writeln!(out, "  L0001-L{fm_end:04}  [YAML Frontmatter]");
        for ln in lines.iter().take(fm_end.saturating_sub(1)).skip(1) {
            if YAML_KEY_RE.is_match(ln) {
                let _ = writeln!(out, "    {}", truncate_chars(ln, 100));
            }
        }
    }

    let mut in_fence = false;
    let mut headings: Vec<(usize, usize, String)> = Vec::new();
    for (idx, ln) in lines.iter().enumerate().skip(fm_end) {
        if FENCE_RE.is_match(ln) {
            in_fence = !in_fence;
            continue;
        }
        if in_fence {
            continue;
        }
        if let Some(caps) = HEADING_RE.captures(ln) {
            let lvl = caps[1].len();
            let title = caps[2].trim().to_string();
            headings.push((idx + 1, lvl, title));
        }
    }

    for (i, (start_ln, lvl, title)) in headings.iter().take(max_lines).enumerate() {
        let end_ln = if i + 1 < headings.len() {
            headings[i + 1].0 - 1
        } else {
            lines.len()
        };
        let indent = "  ".repeat(lvl.saturating_sub(1));
        let hashes = "#".repeat(*lvl);
        let _ = writeln!(
            out,
            "  L{start_ln:04}-L{end_ln:04}  {indent}{hashes} {title}"
        );
    }

    if headings.is_empty() && fm_end == 0 {
        for (idx, ln) in lines.iter().take(30.min(max_lines)).enumerate() {
            let _ = writeln!(out, "  L{:04}: {}", idx + 1, truncate_chars(ln, 100));
        }
    }

    out
}

pub fn run(vault: &Path, target: &str, max_lines: usize) -> u8 {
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
    print!(
        "{}",
        render_skeleton(&rel, &text, raw.len(), is_py, max_lines)
    );
    0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_markdown_skeleton_with_fences_and_korean() {
        let md = "\
---
title: \"한국어 제목 테스트\"
file_id: \"abc1234567\"
type: \"note\"
ignored_key: \"skip\"
---
### 1. 개요
```python
# not a heading
```
#### 1.1 세부 내용
내용 줄
### 2. 결론
끝
";
        let out = render_skeleton("test.md", md, md.len(), false, 100);
        let expected = format!(
            concat!(
                "=== SKELETON: test.md (14 lines, {} bytes) ===\n",
                "  L0001-L0006  [YAML Frontmatter]\n",
                "    title: \"한국어 제목 테스트\"\n",
                "    file_id: \"abc1234567\"\n",
                "    type: \"note\"\n",
                "  L0007-L0010      ### 1. 개요\n",
                "  L0011-L0012        #### 1.1 세부 내용\n",
                "  L0013-L0014      ### 2. 결론\n",
            ),
            md.len()
        );
        assert_eq!(out, expected);
    }

    #[test]
    fn test_python_skeleton_format_and_korean_truncation() {
        let long_korean = "가".repeat(120);
        let py = format!(
            "\"\"\"\n{long_korean}\n\"\"\"\ndef alpha(x: int, y: str = \"a\") -> int:\n    return x\n\nclass Beta:\n    def run(self, item: str, *, flag: bool = False):\n        pass\n"
        );
        let out = render_skeleton("demo.py", &py, py.len(), true, 100);
        assert!(out.contains(&format!("  [module doc] \"{}\"\n", "가".repeat(100))));
        assert!(out.contains("  L0004-L0005  def alpha(x, y)\n"));
        assert!(out.contains("  L0007-L0009  class Beta:\n"));
        assert!(out.contains("    L0008-L0009  .run(self, item)\n"));
    }

    #[test]
    fn test_plain_text_fallback_skeleton() {
        let txt = "line one\nline two\n";
        let out = render_skeleton("plain.txt", txt, txt.len(), false, 100);
        assert_eq!(
            out,
            format!(
                "=== SKELETON: plain.txt (2 lines, {} bytes) ===\n  L0001: line one\n  L0002: line two\n",
                txt.len()
            )
        );
    }

    #[test]
    fn test_python_skeleton_max_lines_truncation() {
        let py = "def a():\n    pass\n\ndef b():\n    pass\n\ndef c():\n    pass\n";
        let out = render_skeleton("trunc.py", py, py.len(), true, 2);
        assert!(out.contains("  L0001-L0002  def a()\n"));
        assert!(out.contains("  L0004-L0005  def b()\n"));
        assert!(out.contains("  ... (truncated at 2 top-level symbols)\n"));
        assert!(!out.contains("def c()"));
    }
}
