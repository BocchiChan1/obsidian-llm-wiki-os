use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::HashMap;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use vault_core::folder_id::name_by_id;

/// Exact `_AUDIT_SKIP_DIRS` from `,.code-harness.id.py`.
pub const AUDIT_SKIP_DIRS: &[&str] =
    &[".git", ".obsidian", "node_modules", "__pycache__", ".trash"];

/// Static `TECH_EXCLUDE_DIRS` from `,.code-harness.id.py` (live folders resolved via `folder_id::name_by_id`).
pub const TECH_EXCLUDE_DIRS: &[&str] = &[
    ".obsidian",
    ".git",
    ".claude",
    ".smart-env",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "target",
    "audit-wt",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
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
];

/// Exact `_AUDIT_EXTS` from `,.code-harness.id.py`.
pub const AUDIT_EXTS: &[&str] = &[
    ".markdown",
    ".jpeg",
    ".json",
    ".yaml",
    ".yml",
    ".html",
    ".ipynb",
    ".webp",
    ".md",
    ".py",
    ".txt",
    ".m4a",
    ".bat",
    ".vbs",
    ".csv",
    ".png",
    ".jpg",
    ".pdf",
    ".js",
    ".css",
    ".xml",
    ".ps1",
    ".cs",
    ".gif",
    ".svg",
];

/// Exact `_AUDIT_LINK_RE` from `,.code-harness.id.py`.
static AUDIT_LINK_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"\[\[([^\]|#^\n\r"`$*]+)(?:[#^|][^\]\n\r]*)?\]\]"#).expect("valid regex")
});

/// Exact regexes from `_frontmatter_key_by_file_id()` in `,.code-harness.id.py`.
static FM_KEY_FID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:\s*["']?([a-z0-9]{8,32})["']?\s*$"#).expect("valid regex")
});

static FM_KEY_TITLE_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r#"(?m)^title:\s*["']?([^"'\n]+)["']?\s*$"#).expect("valid regex"));

/// Exact regex for `_frontmatter_scalar(block, "file_id")` in `,.code-harness.id.py`.
static FM_SCALAR_FILE_ID_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(?m)^file_id:\s*(.*?)\s*$").expect("valid regex"));

/// Exact next-key guard from `_frontmatter_list()` in `,.code-harness.id.py`.
static FM_NEXT_KEY_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^[A-Za-z0-9_-]+:\s*").expect("valid regex"));

/// Exact regex from `_alias_display()` in `,.code-harness.id.py`.
static ALIAS_DISPLAY_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"\[\[([^\]|#^]+)(?:[\]|#^]([^\]]+))?\]\]").expect("valid regex"));

/// Report returned by `audit_note_links_fast`, matching `,.code-harness.id.py::audit_note_links`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct NoteLinksAuditReport {
    pub missing_target: usize,
    pub multiple: usize,
    pub broken: usize,
    pub missing_file_id: usize,
    pub missing: HashMap<String, Vec<String>>,
    pub multiple_map: HashMap<String, Vec<String>>,
    pub notes: Vec<String>,
}

/// Report returned by `scan_id_frontmatter_and_aliases`, matching
/// `,.code-harness.id.py::_frontmatter_key_by_file_id` and `_collect_md_alias_by_file_id`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct IdFrontmatterScanReport {
    pub frontmatter_key_by_fid: HashMap<String, String>,
    pub md_alias_by_fid: HashMap<String, String>,
}

/// Exact parity with Python `pathlib.PurePath.stem` and `PurePath.suffix`:
/// ```python
/// i = name.rfind('.')
/// if 0 < i < len(name) - 1:
///     return (name[:i], name[i:])
/// else:
///     return (name, '')
/// ```
#[inline]
pub fn py_path_stem_suffix(name: &str) -> (&str, &str) {
    if let Some(i) = name.rfind('.') {
        if i > 0 && i < name.len() - 1 {
            return (&name[..i], &name[i..]);
        }
    }
    (name, "")
}

#[inline]
fn ends_with_ascii_ci(s: &str, suffix: &[u8]) -> bool {
    let b = s.as_bytes();
    b.len() >= suffix.len() && b[b.len() - suffix.len()..].eq_ignore_ascii_case(suffix)
}

/// Unicode full case-folding matching Python `str.casefold()`.
/// Fast-paths pure ASCII strings without extra tables.
fn py_casefold(s: &str) -> String {
    if s.is_ascii() {
        return s.to_ascii_lowercase();
    }
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        if ch.is_ascii() {
            out.push(ch.to_ascii_lowercase());
            continue;
        }
        match ch {
            '\u{00B5}' => out.push('\u{03BC}'),            // µ -> μ
            '\u{00DF}' | '\u{1E9E}' => out.push_str("ss"), // ß / ẞ -> ss
            '\u{0149}' => out.push_str("\u{02BC}n"),       // ŉ
            '\u{017F}' => out.push('s'),                   // ſ -> s
            '\u{01F0}' => out.push_str("j\u{030C}"),       // ǰ
            '\u{0345}' => out.push('\u{03B9}'),            // ypogegrammeni -> ι
            '\u{0390}' => out.push_str("\u{03B9}\u{0308}\u{0301}"),
            '\u{03B0}' => out.push_str("\u{03C5}\u{0308}\u{0301}"),
            '\u{03C2}' => out.push('\u{03C3}'), // ς -> σ
            '\u{03D0}' => out.push('\u{03B2}'), // ϐ -> β
            '\u{03D1}' => out.push('\u{03B8}'), // ϑ -> θ
            '\u{03D5}' => out.push('\u{03C6}'), // ϕ -> φ
            '\u{03D6}' => out.push('\u{03C0}'), // ϖ -> π
            '\u{03F0}' => out.push('\u{03BA}'), // ϰ -> κ
            '\u{03F1}' => out.push('\u{03C1}'), // ϱ -> ρ
            '\u{03F5}' => out.push('\u{03B5}'), // ϵ -> ε
            '\u{0587}' => out.push_str("\u{0565}\u{0582}"),
            '\u{13A0}'..='\u{13F5}' => out.push(ch), // Cherokee casefold stays uppercase
            '\u{AB70}'..='\u{ABBF}' => {
                if let Some(mapped) = char::from_u32((ch as u32) - 0xAB70 + 0x13A0) {
                    out.push(mapped);
                } else {
                    out.push(ch);
                }
            }
            '\u{1E96}' => out.push_str("h\u{0331}"),
            '\u{1E97}' => out.push_str("t\u{0308}"),
            '\u{1E98}' => out.push_str("w\u{030A}"),
            '\u{1E99}' => out.push_str("y\u{030A}"),
            '\u{1E9A}' => out.push_str("a\u{02BE}"),
            '\u{1E9B}' => out.push('\u{1E61}'),
            '\u{1FBE}' => out.push('\u{03B9}'),
            '\u{FB00}' => out.push_str("ff"),
            '\u{FB01}' => out.push_str("fi"),
            '\u{FB02}' => out.push_str("fl"),
            '\u{FB03}' => out.push_str("ffi"),
            '\u{FB04}' => out.push_str("ffl"),
            '\u{FB05}' | '\u{FB06}' => out.push_str("st"),
            '\u{FB13}' => out.push_str("\u{0574}\u{0576}"),
            '\u{FB14}' => out.push_str("\u{0574}\u{0565}"),
            '\u{FB15}' => out.push_str("\u{0574}\u{056B}"),
            '\u{FB16}' => out.push_str("\u{057E}\u{0576}"),
            '\u{FB17}' => out.push_str("\u{0574}\u{056D}"),
            _ => {
                for lc in ch.to_lowercase() {
                    out.push(lc);
                }
            }
        }
    }
    out
}

/// Iterator matching Python `str.splitlines(keepends=...)`.
/// Handles `\r\n`, `\n`, `\r`, `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, `\u{0085}`, `\u{2028}`, `\u{2029}`.
struct PySplitLines<'a> {
    rest: &'a str,
    keepends: bool,
}

impl<'a> Iterator for PySplitLines<'a> {
    type Item = &'a str;

    fn next(&mut self) -> Option<Self::Item> {
        if self.rest.is_empty() {
            return None;
        }
        let bytes = self.rest.as_bytes();
        let mut i = 0;
        while i < bytes.len() {
            let b = bytes[i];
            match b {
                b'\n' | b'\x0b' | b'\x0c' | b'\x1c' | b'\x1d' | b'\x1e' => {
                    let end = if self.keepends { i + 1 } else { i };
                    let line = &self.rest[..end];
                    self.rest = &self.rest[i + 1..];
                    return Some(line);
                }
                b'\r' => {
                    let sep_len = if i + 1 < bytes.len() && bytes[i + 1] == b'\n' {
                        2
                    } else {
                        1
                    };
                    let end = if self.keepends { i + sep_len } else { i };
                    let line = &self.rest[..end];
                    self.rest = &self.rest[i + sep_len..];
                    return Some(line);
                }
                // UTF-8 for U+0085 (NEL): 0xC2 0x85
                0xC2 if i + 1 < bytes.len() && bytes[i + 1] == 0x85 => {
                    let end = if self.keepends { i + 2 } else { i };
                    let line = &self.rest[..end];
                    self.rest = &self.rest[i + 2..];
                    return Some(line);
                }
                // UTF-8 for U+2028 / U+2029: 0xE2 0x80 (0xA8 | 0xA9)
                0xE2 if i + 2 < bytes.len()
                    && bytes[i + 1] == 0x80
                    && (bytes[i + 2] == 0xA8 || bytes[i + 2] == 0xA9) =>
                {
                    let end = if self.keepends { i + 3 } else { i };
                    let line = &self.rest[..end];
                    self.rest = &self.rest[i + 3..];
                    return Some(line);
                }
                _ => i += 1,
            }
        }
        let line = self.rest;
        self.rest = "";
        Some(line)
    }
}

fn py_splitlines(s: &str) -> PySplitLines<'_> {
    PySplitLines {
        rest: s,
        keepends: false,
    }
}

fn py_splitlines_keepends(s: &str) -> PySplitLines<'_> {
    PySplitLines {
        rest: s,
        keepends: true,
    }
}

/// Normalize `\r\n` and bare `\r` to `\n`, matching Python universal newlines in `Path.read_text()`.
fn normalize_universal_newlines(s: &str) -> String {
    if !s.as_bytes().contains(&b'\r') {
        return s.to_string();
    }
    let mut out = String::with_capacity(s.len());
    let bytes = s.as_bytes();
    let mut start = 0;
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'\r' {
            out.push_str(&s[start..i]);
            out.push('\n');
            if i + 1 < bytes.len() && bytes[i + 1] == b'\n' {
                i += 2;
            } else {
                i += 1;
            }
            start = i;
        } else {
            i += 1;
        }
    }
    if start < s.len() {
        out.push_str(&s[start..]);
    }
    out
}

/// Decode UTF-8 with `errors="replace"` + universal newline translation,
/// matching `path.read_text(encoding="utf-8", errors="replace")`.
fn decode_utf8_replace_universal_nl(bytes: &[u8]) -> String {
    let lossy = String::from_utf8_lossy(bytes);
    normalize_universal_newlines(&lossy)
}

/// Decode UTF-8 with `errors="ignore"` + universal newline translation,
/// matching `path.read_text(encoding="utf-8", errors="ignore")`.
fn decode_utf8_ignore_universal_nl(mut bytes: &[u8]) -> String {
    let mut raw = String::with_capacity(bytes.len());
    while !bytes.is_empty() {
        match std::str::from_utf8(bytes) {
            Ok(valid) => {
                raw.push_str(valid);
                break;
            }
            Err(err) => {
                let valid_up_to = err.valid_up_to();
                if valid_up_to > 0 {
                    // SAFETY: guaranteed valid UTF-8 by `Utf8Error::valid_up_to`.
                    let valid = unsafe { std::str::from_utf8_unchecked(&bytes[..valid_up_to]) };
                    raw.push_str(valid);
                }
                match err.error_len() {
                    Some(skip) => bytes = &bytes[valid_up_to + skip..],
                    None => break,
                }
            }
        }
    }
    normalize_universal_newlines(&raw)
}

/// Take up to `max_chars` Unicode scalar values from `s` (matching Python `s[:max_chars]`).
fn take_chars(s: &str, max_chars: usize) -> &str {
    match s.char_indices().nth(max_chars) {
        Some((byte_idx, _)) => &s[..byte_idx],
        None => s,
    }
}

// ---------------------------------------------------------------------------
// Part 1: `audit_note_links_fast` (exact parity with `id.py::audit_note_links`)
// ---------------------------------------------------------------------------

/// Exact parity with `,.code-harness.id.py::_frontmatter_has_file_id`.
fn frontmatter_has_file_id(text: &str) -> bool {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let mut lines = py_splitlines(text);
    let Some(first) = lines.next() else {
        return false;
    };
    if first.trim() != "---" {
        return false;
    }
    for line in lines {
        if line.trim() == "---" {
            return false;
        }
        let Some(rest) = line.strip_prefix("file_id:") else {
            continue;
        };
        let mut value = rest.trim();
        if value.len() >= 2 {
            let bytes = value.as_bytes();
            let first_b = bytes[0];
            let last_b = bytes[bytes.len() - 1];
            if first_b == last_b && (first_b == b'"' || first_b == b'\'') {
                value = value[1..value.len() - 1].trim();
            }
        }
        if !value.is_empty() {
            return true;
        }
    }
    false
}

/// Exact parity with `,.code-harness.id.py::_without_fenced_code`.
/// Note: intentionally toggles ONLY on leading-whitespace-stripped ```` ``` ````
/// (NOT `~~~`), matching Python `id.py` line 1410 and avoiding false toggles on
/// Python traceback underline carets (`    ~~~~~^^^^`) in vault log files.
fn without_fenced_code(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut in_code = false;
    for line in py_splitlines_keepends(text) {
        if line.trim_start().starts_with("```") {
            in_code = !in_code;
            if line.ends_with('\n') {
                out.push('\n');
            }
            continue;
        }
        if in_code {
            if line.ends_with('\n') {
                out.push('\n');
            }
            continue;
        }
        out.push_str(line);
    }
    out
}

/// Exact parity with `,.code-harness.id.py::_audit_link_target`.
fn audit_link_target(raw: &str) -> String {
    let replaced = raw.replace('\\', "/");
    let name = replaced.trim().trim_matches('/').trim();
    if name.is_empty() || name.starts_with(", ") {
        return String::new();
    }
    if name
        .bytes()
        .any(|b| matches!(b, b'"' | b'[' | b']' | b'`' | b'*' | b'$' | b'\n' | b'\r'))
    {
        return String::new();
    }
    name.to_string()
}

/// Exact parity with `,.code-harness.id.py::_stem_key`.
fn stem_key(name: &str) -> &str {
    for ext in AUDIT_EXTS {
        if name.len() > ext.len() && ends_with_ascii_ci(name, ext.as_bytes()) {
            return &name[..name.len() - ext.len()];
        }
    }
    name
}

struct AuditLinkIndex {
    by_stem: HashMap<String, usize>,
    by_rel: HashMap<String, usize>,
    by_name: HashMap<String, usize>,
    by_stem_cf: HashMap<String, usize>,
    by_rel_cf: HashMap<String, usize>,
    by_name_cf: HashMap<String, usize>,
}

impl AuditLinkIndex {
    fn new() -> Self {
        Self {
            by_stem: HashMap::new(),
            by_rel: HashMap::new(),
            by_name: HashMap::new(),
            by_stem_cf: HashMap::new(),
            by_rel_cf: HashMap::new(),
            by_name_cf: HashMap::new(),
        }
    }

    fn add_file(&mut self, rel: &str, filename: &str) {
        let (stem, suffix) = py_path_stem_suffix(filename);

        *self.by_rel.entry(rel.to_string()).or_insert(0) += 1;
        *self.by_rel_cf.entry(py_casefold(rel)).or_insert(0) += 1;

        if !suffix.is_empty() {
            let no_suf = &rel[..rel.len() - suffix.len()];
            if no_suf != rel {
                *self.by_rel.entry(no_suf.to_string()).or_insert(0) += 1;
                *self.by_rel_cf.entry(py_casefold(no_suf)).or_insert(0) += 1;
            }
        }

        *self.by_stem.entry(stem.to_string()).or_insert(0) += 1;
        *self.by_stem_cf.entry(py_casefold(stem)).or_insert(0) += 1;

        *self.by_name.entry(filename.to_string()).or_insert(0) += 1;
        *self.by_name_cf.entry(py_casefold(filename)).or_insert(0) += 1;
    }

    /// Exact parity with `,.code-harness.id.py::_resolve_link` (returning hit count).
    fn resolve_count(
        name: &str,
        by_stem: &HashMap<String, usize>,
        by_rel: &HashMap<String, usize>,
        by_name: &HashMap<String, usize>,
    ) -> usize {
        if let Some(&cnt) = by_rel.get(name) {
            return cnt;
        }
        if ends_with_ascii_ci(name, b".md") {
            let trimmed = &name[..name.len() - 3];
            if let Some(&cnt) = by_rel.get(trimmed) {
                return cnt;
            }
        }
        if name.contains('/') {
            return 0;
        }
        if let Some(&cnt) = by_name.get(name) {
            if cnt > 0 {
                return cnt;
            }
        }
        by_stem.get(stem_key(name)).copied().unwrap_or(0)
    }

    /// Exact parity with `len(_link_hits(...))` in `,.code-harness.id.py`.
    fn link_hit_count(&self, target: &str) -> usize {
        let name = audit_link_target(target);
        if name.is_empty() {
            return 0;
        }
        let hits = Self::resolve_count(&name, &self.by_stem, &self.by_rel, &self.by_name);
        if hits > 0 {
            return hits;
        }
        let cf = py_casefold(&name);
        Self::resolve_count(&cf, &self.by_stem_cf, &self.by_rel_cf, &self.by_name_cf)
    }
}

fn is_audit_skip_dir(name: &str) -> bool {
    AUDIT_SKIP_DIRS.contains(&name)
}

/// Detect Windows NTFS directory junctions (`IO_REPARSE_TAG_MOUNT_POINT`).
/// Python's `os.walk(followlinks=False)` on Windows treats NTFS junctions as normal
/// directories (`is_symlink() == False`, `is_junction() == True`) and descends into them,
/// whereas Rust's `DirEntry::file_type()` classifies both symlinks and junctions as symlinks.
#[cfg(windows)]
fn is_windows_junction(path: &Path) -> bool {
    use std::os::windows::ffi::OsStrExt;

    const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0400;
    const IO_REPARSE_TAG_MOUNT_POINT: u32 = 0xA000_0003;
    const INVALID_HANDLE_VALUE: isize = -1;

    #[repr(C)]
    struct FileTime {
        dw_low_date_time: u32,
        dw_high_date_time: u32,
    }

    #[repr(C)]
    struct Win32FindDataW {
        dw_file_attributes: u32,
        ft_creation_time: FileTime,
        ft_last_access_time: FileTime,
        ft_last_write_time: FileTime,
        n_file_size_high: u32,
        n_file_size_low: u32,
        dw_reserved0: u32,
        dw_reserved1: u32,
        c_file_name: [u16; 260],
        c_alternate_file_name: [u16; 14],
    }

    extern "system" {
        fn FindFirstFileW(
            lp_file_name: *const u16,
            lp_find_file_data: *mut Win32FindDataW,
        ) -> isize;
        fn FindClose(h_find_file: isize) -> i32;
    }

    let mut wide: Vec<u16> = path.as_os_str().encode_wide().collect();
    while matches!(wide.last(), Some(&0x5C | &0x2F)) {
        wide.pop();
    }
    wide.push(0);

    let mut data = std::mem::MaybeUninit::<Win32FindDataW>::zeroed();
    // SAFETY: `wide` is NUL-terminated UTF-16 and `data` is valid writable storage for `Win32FindDataW`.
    let handle = unsafe { FindFirstFileW(wide.as_ptr(), data.as_mut_ptr()) };
    if handle == INVALID_HANDLE_VALUE {
        return false;
    }
    // SAFETY: `handle` is valid and `FindFirstFileW` initialized `data`.
    unsafe {
        FindClose(handle);
        let d = data.assume_init();
        (d.dw_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0
            && d.dw_reserved0 == IO_REPARSE_TAG_MOUNT_POINT
    }
}

#[cfg(not(windows))]
fn is_windows_junction(_path: &Path) -> bool {
    false
}

/// Top-down `os.walk(followlinks=False)` equivalent collecting the audit link index and `.md` paths.
fn walk_audit_tree(
    dir: &Path,
    rel_prefix: &str,
    index: &mut AuditLinkIndex,
    md_files: &mut Vec<(String, PathBuf)>,
) {
    let Ok(rd) = fs::read_dir(dir) else {
        return;
    };
    let mut subdirs: Vec<(String, PathBuf)> = Vec::new();
    for entry in rd.flatten() {
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        let fname = entry.file_name().to_string_lossy().into_owned();
        let path = entry.path();
        if ft.is_dir() || (ft.is_symlink() && is_windows_junction(&path)) {
            if !is_audit_skip_dir(&fname) {
                subdirs.push((fname, path));
            }
            continue;
        }
        // Match Python `os.walk(followlinks=False)`: symlinks to dirs are treated as dirs
        // (and not followed), never as files; symlinks to files are treated as files.
        if ft.is_symlink() && path.is_dir() {
            continue;
        }
        if fname == "registry-link-audit.md" {
            continue;
        }
        let rel = if rel_prefix.is_empty() {
            fname.clone()
        } else {
            format!("{rel_prefix}/{fname}")
        };
        index.add_file(&rel, &fname);
        let (_, suffix) = py_path_stem_suffix(&fname);
        if suffix.eq_ignore_ascii_case(".md") {
            md_files.push((rel, path));
        }
    }
    for (sub_name, sub_path) in subdirs {
        let next_prefix = if rel_prefix.is_empty() {
            sub_name
        } else {
            format!("{rel_prefix}/{sub_name}")
        };
        walk_audit_tree(&sub_path, &next_prefix, index, md_files);
    }
}

struct PerMdAuditResult {
    rel: String,
    missing_file_id: bool,
    missing_targets: Vec<String>,
    multiple_targets: Vec<String>,
}

/// Rayon-parallel note link and `file_id` auditor with 100% parity to
/// `,.code-harness.id.py::audit_note_links`.
pub fn audit_note_links_fast(root: &Path) -> NoteLinksAuditReport {
    if !root.is_dir() {
        return NoteLinksAuditReport::default();
    }

    let mut index = AuditLinkIndex::new();
    let mut md_files: Vec<(String, PathBuf)> = Vec::new();
    walk_audit_tree(root, "", &mut index, &mut md_files);

    // Sort by relative path for 100% deterministic ordering in `missing`, `multiple_map`, and `notes`.
    md_files.sort_by(|a, b| a.0.cmp(&b.0));

    // Rayon `par_iter().map().collect()` preserves input slice order.
    let per_file: Vec<Option<PerMdAuditResult>> = md_files
        .par_iter()
        .map(|(rel, path)| {
            let bytes = fs::read(path).ok()?;
            let text = decode_utf8_replace_universal_nl(&bytes);
            let missing_file_id = !frontmatter_has_file_id(&text);

            let mut missing_targets = Vec::new();
            let mut multiple_targets = Vec::new();
            if text.contains("[[") {
                let stripped = without_fenced_code(&text);
                if stripped.contains("[[") {
                    for caps in AUDIT_LINK_RE.captures_iter(&stripped) {
                        let target = audit_link_target(&caps[1]);
                        if target.is_empty() {
                            continue;
                        }
                        let hits = index.link_hit_count(&target);
                        if hits == 0 {
                            missing_targets.push(target);
                        } else if hits > 1 {
                            multiple_targets.push(target);
                        }
                    }
                }
            }

            Some(PerMdAuditResult {
                rel: rel.clone(),
                missing_file_id,
                missing_targets,
                multiple_targets,
            })
        })
        .collect();

    let mut missing: HashMap<String, Vec<String>> = HashMap::new();
    let mut multiple_map: HashMap<String, Vec<String>> = HashMap::new();
    let mut notes: Vec<String> = Vec::new();

    for item in per_file.into_iter().flatten() {
        if item.missing_file_id {
            notes.push(item.rel.clone());
        }
        for target in item.missing_targets {
            missing.entry(target).or_default().push(item.rel.clone());
        }
        for target in item.multiple_targets {
            multiple_map
                .entry(target)
                .or_default()
                .push(item.rel.clone());
        }
    }

    notes.sort();

    let missing_target = missing.len();
    let multiple = multiple_map.len();
    let broken = missing_target + multiple;
    let missing_file_id = notes.len();

    NoteLinksAuditReport {
        missing_target,
        multiple,
        broken,
        missing_file_id,
        missing,
        multiple_map,
        notes,
    }
}

// ---------------------------------------------------------------------------
// Part 2: `scan_id_frontmatter_and_aliases`
// (exact parity with `id.py::_frontmatter_key_by_file_id` & `_collect_md_alias_by_file_id`)
// ---------------------------------------------------------------------------

#[inline]
fn is_tech_excluded_dir(name: &str, extra_excluded: &[String]) -> bool {
    name.starts_with('.')
        || TECH_EXCLUDE_DIRS.contains(&name)
        || extra_excluded.iter().any(|s| s == name)
}

/// Exact parity with `,.code-harness.id.py::_file_sort_key`.
fn file_sort_key(filename: &str) -> (u8, String) {
    let (_, suffix) = py_path_stem_suffix(filename);
    let order = if suffix.eq_ignore_ascii_case(".py") {
        0
    } else if suffix.eq_ignore_ascii_case(".bat") {
        1
    } else if suffix.eq_ignore_ascii_case(".vbs") {
        2
    } else if suffix.eq_ignore_ascii_case(".ps1") {
        3
    } else if suffix.eq_ignore_ascii_case(".js") {
        4
    } else if suffix.eq_ignore_ascii_case(".ts") {
        5
    } else if suffix.eq_ignore_ascii_case(".json") {
        6
    } else if suffix.eq_ignore_ascii_case(".yaml") {
        7
    } else if suffix.eq_ignore_ascii_case(".yml") {
        8
    } else if suffix.eq_ignore_ascii_case(".xml") {
        9
    } else if suffix.eq_ignore_ascii_case(".html") {
        10
    } else if suffix.eq_ignore_ascii_case(".css") {
        11
    } else if suffix.eq_ignore_ascii_case(".md") {
        12
    } else {
        99
    };
    (order, filename.to_lowercase())
}

/// Exact parity with `,.code-harness.id.py::title_to_name_key`.
pub fn title_to_name_key(title: &str) -> String {
    let s = title.trim_start_matches(',').trim_start_matches('.');
    s.replace('.', "-")
        .replace(',', "")
        .replace(';', "-")
        .to_lowercase()
}

/// Extract YAML frontmatter block from decoded text identically to
/// `,.code-harness.id.py::_frontmatter_block`.
/// Returns `Some(block)` when a closing `---` or `...` delimiter line is found,
/// or `None` when not starting with `---` or unclosed.
fn frontmatter_block_from_text(text: &str) -> Option<String> {
    if !text.starts_with("---") {
        return None;
    }
    let mut lines = py_splitlines(text);
    let _first = lines.next()?;
    let mut out: Vec<&str> = Vec::new();
    for line in lines {
        let trimmed = line.trim();
        if trimmed == "---" || trimmed == "..." {
            return Some(out.join("\n"));
        }
        out.push(line);
    }
    None
}

/// Exact parity with `,.code-harness.id.py::_clean_yaml_scalar`.
fn clean_yaml_scalar(value: &str) -> String {
    let mut v = value.trim().trim_matches(',');
    if v.is_empty() || v == "[]" {
        return String::new();
    }
    if let Some(rest) = v.strip_prefix('-') {
        v = rest.trim();
    }
    if (v.starts_with('"') && v.ends_with('"')) || (v.starts_with('\'') && v.ends_with('\'')) {
        v = if v.len() >= 2 { &v[1..v.len() - 1] } else { "" };
    }
    v.trim().to_string()
}

/// Exact parity with `,.code-harness.id.py::_frontmatter_scalar`.
fn frontmatter_scalar(block: &str, key: &str) -> Option<String> {
    let raw = if key == "file_id" {
        FM_SCALAR_FILE_ID_RE
            .captures(block)
            .and_then(|c| c.get(1))
            .map(|m| m.as_str())?
    } else {
        let pat = format!(r"(?m)^{}:\s*(.*?)\s*$", regex::escape(key));
        let re = Regex::new(&pat).ok()?;
        let m = re.captures(block)?.get(1)?;
        let cleaned = clean_yaml_scalar(m.as_str());
        return if cleaned.is_empty() {
            None
        } else {
            Some(cleaned)
        };
    };
    let cleaned = clean_yaml_scalar(raw);
    if cleaned.is_empty() {
        None
    } else {
        Some(cleaned)
    }
}

/// Exact parity with `,.code-harness.id.py::_split_inline_yaml_list`.
fn split_inline_yaml_list(value: &str) -> Vec<String> {
    let trimmed = value.trim();
    if !(trimmed.starts_with('[') && trimmed.ends_with(']')) {
        let cleaned = clean_yaml_scalar(trimmed);
        return if cleaned.is_empty() {
            Vec::new()
        } else {
            vec![cleaned]
        };
    }
    let inner = trimmed[1..trimmed.len() - 1].trim();
    if inner.is_empty() {
        return Vec::new();
    }
    let mut items: Vec<String> = Vec::new();
    let mut cur = String::new();
    let mut quote: Option<char> = None;
    let mut escape = false;
    for ch in inner.chars() {
        if escape {
            cur.push(ch);
            escape = false;
            continue;
        }
        if ch == '\\' {
            cur.push(ch);
            escape = true;
            continue;
        }
        if let Some(q) = quote {
            cur.push(ch);
            if ch == q {
                quote = None;
            }
            continue;
        }
        if ch == '\'' || ch == '"' {
            quote = Some(ch);
            cur.push(ch);
            continue;
        }
        if ch == ',' {
            let cleaned = clean_yaml_scalar(&cur);
            if !cleaned.is_empty() {
                items.push(cleaned);
            }
            cur.clear();
            continue;
        }
        cur.push(ch);
    }
    let cleaned = clean_yaml_scalar(&cur);
    if !cleaned.is_empty() {
        items.push(cleaned);
    }
    items
}

/// Exact parity with `,.code-harness.id.py::_frontmatter_list`.
fn frontmatter_list(block: &str, key: &str) -> Vec<String> {
    let lines: Vec<&str> = py_splitlines(block).collect();
    let key_prefix = format!("{key}:");
    for (i, line) in lines.iter().enumerate() {
        let Some(after_colon) = line.strip_prefix(&key_prefix) else {
            continue;
        };
        let rest = after_colon.trim();
        if !rest.is_empty() {
            return split_inline_yaml_list(rest);
        }
        let mut values: Vec<String> = Vec::new();
        for item in &lines[i + 1..] {
            if item.trim().is_empty() {
                continue;
            }
            if FM_NEXT_KEY_RE.is_match(item) {
                break;
            }
            if let Some(after_dash) = item.trim_start().strip_prefix('-') {
                let cleaned = clean_yaml_scalar(after_dash.trim());
                if !cleaned.is_empty() {
                    values.push(cleaned);
                }
                continue;
            }
            if !item.starts_with(' ') && !item.starts_with('\t') {
                break;
            }
        }
        return values;
    }
    Vec::new()
}

/// Exact parity with `,.code-harness.id.py::_table_cell`.
fn table_cell(value: &str) -> String {
    value
        .replace(['\r', '\n'], " ")
        .replace('|', r"\|")
        .trim()
        .to_string()
}

/// Exact parity with `,.code-harness.id.py::_alias_display`.
fn alias_display(value: &str) -> String {
    ALIAS_DISPLAY_RE
        .replace_all(value, |caps: &regex::Captures| {
            caps.get(2)
                .map(|m| m.as_str())
                .filter(|s| !s.is_empty())
                .unwrap_or_else(|| &caps[1])
                .to_string()
        })
        .into_owned()
}

/// Exact parity with `,.code-harness.id.py::_alias_wikilink`.
fn alias_wikilink(target: &str, alias: &str) -> String {
    let safe_target = target
        .replace('\\', "/")
        .replace('|', r"\|")
        .replace("]]", "] ]");
    let safe_alias = table_cell(&alias_display(alias)).replace("]]", "] ]");
    format!(r"[[{safe_target}\|{safe_alias}]]")
}

/// Exact parity with `,.code-harness.id.py::_alias_links_for_target`.
fn alias_links_for_target(target: &str, aliases: &[String]) -> String {
    aliases
        .iter()
        .map(|alias| alias_wikilink(target, alias))
        .collect::<Vec<_>>()
        .join("<br>")
}

struct OrderedScanFile {
    path: PathBuf,
    filename: String,
    is_md: bool,
}

/// Top-down `os.walk` equivalent matching `_frontmatter_key_by_file_id()` and
/// `_collect_md_alias_by_file_id()` (`TECH_EXCLUDE_DIRS` + dot-dir pruning,
/// files sorted per directory with `_file_sort_key`).
fn walk_tech_md_yaml(dir: &Path, extra_excluded: &[String], out: &mut Vec<OrderedScanFile>) {
    let Ok(rd) = fs::read_dir(dir) else {
        return;
    };
    let mut subdirs: Vec<PathBuf> = Vec::new();
    let mut files: Vec<(String, PathBuf)> = Vec::new();

    for entry in rd.flatten() {
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        let fname = entry.file_name().to_string_lossy().into_owned();
        let path = entry.path();
        if ft.is_dir() || (ft.is_symlink() && is_windows_junction(&path)) {
            if !is_tech_excluded_dir(&fname, extra_excluded) {
                subdirs.push(path);
            }
            continue;
        }
        if ft.is_symlink() && path.is_dir() {
            continue;
        }
        if fname.ends_with(".md") || fname.ends_with(".yaml") {
            files.push((fname, path));
        }
    }

    files.sort_by_key(|a| file_sort_key(&a.0));

    for (filename, path) in files {
        let is_md = filename.ends_with(".md");
        out.push(OrderedScanFile {
            path,
            filename,
            is_md,
        });
    }

    for sub in subdirs {
        walk_tech_md_yaml(&sub, extra_excluded, out);
    }
}

/// Read up to `initial_cap` bytes from `file`. Returns `(buf, hit_eof)`.
fn read_initial_chunk(file: &mut fs::File, initial_cap: usize) -> std::io::Result<(Vec<u8>, bool)> {
    let mut buf = vec![0u8; initial_cap];
    let mut total = 0;
    while total < initial_cap {
        match file.read(&mut buf[total..]) {
            Ok(0) => {
                buf.truncate(total);
                return Ok((buf, true));
            }
            Ok(n) => total += n,
            Err(ref e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        }
    }
    Ok((buf, false))
}

struct PerFileFrontmatterScan {
    fm_key_entry: Option<(String, String)>,
    md_alias_entry: Option<(String, String)>,
}

/// Single-open fast extractor for both `_frontmatter_key_by_file_id()` (first 2000 chars)
/// and `_collect_md_alias_by_file_id()` (YAML frontmatter block) with 100% Python parity.
fn scan_one_file(item: &OrderedScanFile) -> Option<PerFileFrontmatterScan> {
    let mut file = fs::File::open(&item.path).ok()?;
    const INITIAL_READ: usize = 8192;
    let (mut buf, mut hit_eof) = read_initial_chunk(&mut file, INITIAL_READ).ok()?;

    // Ensure we have either EOF or enough safe prefix bytes to decode >= 2000 Unicode chars.
    let mut safe_decoded_prefix = if hit_eof {
        decode_utf8_ignore_universal_nl(&buf)
    } else {
        // Leave a 4-byte margin so we never split a UTF-8 char or a `\r\n` pair across the read boundary.
        let safe_end = buf.len().saturating_sub(4);
        decode_utf8_ignore_universal_nl(&buf[..safe_end])
    };

    if !hit_eof && safe_decoded_prefix.chars().count() < 2000 {
        let _ = file.read_to_end(&mut buf);
        hit_eof = true;
        safe_decoded_prefix = decode_utf8_ignore_universal_nl(&buf);
    }

    // 1) `_frontmatter_key_by_file_id`: first 2000 Unicode chars on `.md` or `.yaml`.
    let head_2000 = take_chars(&safe_decoded_prefix, 2000);
    let fm_key_entry = match (
        FM_KEY_FID_RE.captures(head_2000),
        FM_KEY_TITLE_RE.captures(head_2000),
    ) {
        (Some(fid_c), Some(ttl_c)) => {
            let fid = fid_c[1].trim().to_string();
            let key = title_to_name_key(ttl_c[1].trim());
            Some((fid, key))
        }
        _ => None,
    };

    // 2) `_collect_md_alias_by_file_id`: `.md` files only.
    let md_alias_entry = if item.is_md {
        let block_opt = if hit_eof {
            frontmatter_block_from_text(&safe_decoded_prefix)
        } else if !safe_decoded_prefix.starts_with("---") {
            // Even with more bytes, `startswith("---")` cannot become true.
            None
        } else {
            // Check complete lines within the already-decoded safe prefix (up to last `\n`).
            let complete_prefix = match safe_decoded_prefix.rfind('\n') {
                Some(pos) => &safe_decoded_prefix[..=pos],
                None => "",
            };
            if let Some(found) = frontmatter_block_from_text(complete_prefix) {
                Some(found)
            } else {
                // Closing `---`/`...` was not in the first 8KB; read the rest of the file.
                let _ = file.read_to_end(&mut buf);
                let full_text = decode_utf8_ignore_universal_nl(&buf);
                frontmatter_block_from_text(&full_text)
            }
        };

        block_opt.and_then(|block| {
            if block.is_empty() {
                return None;
            }
            let fid = frontmatter_scalar(&block, "file_id")?;
            let aliases = frontmatter_list(&block, "aliases");
            if aliases.is_empty() {
                return None;
            }
            let (target, _) = py_path_stem_suffix(&item.filename);
            Some((fid, alias_links_for_target(target, &aliases)))
        })
    } else {
        None
    };

    Some(PerFileFrontmatterScan {
        fm_key_entry,
        md_alias_entry,
    })
}

/// Rayon-parallel frontmatter key + markdown alias scanner with 100% parity to
/// `,.code-harness.id.py::_frontmatter_key_by_file_id` and `_collect_md_alias_by_file_id`.
pub fn scan_id_frontmatter_and_aliases(vault: &Path) -> IdFrontmatterScanReport {
    if !vault.is_dir() {
        return IdFrontmatterScanReport::default();
    }

    let extra_excluded = [
        name_by_id(vault, "fncb0becba", "919.logs"),
        name_by_id(vault, "epnk3p2mt8", "912-011.npz"),
    ];
    let mut ordered_files: Vec<OrderedScanFile> = Vec::new();
    walk_tech_md_yaml(vault, &extra_excluded, &mut ordered_files);

    // Rayon `par_iter().map().collect()` preserves `ordered_files` sequence order,
    // guaranteeing exact `setdefault` (first-wins) and dict overwrite (last-wins) parity.
    let scanned: Vec<Option<PerFileFrontmatterScan>> =
        ordered_files.par_iter().map(scan_one_file).collect();

    let mut frontmatter_key_by_fid: HashMap<String, String> = HashMap::new();
    let mut md_alias_by_fid: HashMap<String, String> = HashMap::new();

    for entry in scanned.into_iter().flatten() {
        if let Some((fid, key)) = entry.fm_key_entry {
            frontmatter_key_by_fid.entry(fid).or_insert(key);
        }
        if let Some((fid, alias_html)) = entry.md_alias_entry {
            md_alias_by_fid.insert(fid, alias_html);
        }
    }

    IdFrontmatterScanReport {
        frontmatter_key_by_fid,
        md_alias_by_fid,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    static TEST_COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = TEST_COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_id_scan_{tag}_{}_{}",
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

        fn write(&self, rel: &str, content: &[u8]) {
            let full = self.0.join(rel);
            if let Some(parent) = full.parent() {
                fs::create_dir_all(parent).expect("create parent dirs");
            }
            fs::write(full, content).expect("write test file");
        }
    }

    impl Drop for TempDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn test_py_path_stem_suffix_edge_cases() {
        let cases = [
            (",.py.a.b.py", ",.py.a.b", ".py"),
            (".gitignore", ".gitignore", ""),
            ("..gitignore", ".", ".gitignore"),
            ("a.", "a.", ""),
            (".a.", ".a.", ""),
            ("..a", ".", ".a"),
            ("...", "...", ""),
            ("foo.note.md", "foo.note", ".md"),
            ("plain", "plain", ""),
            ("a..b", "a.", ".b"),
            (".hidden.md", ".hidden", ".md"),
            (".md", ".md", ""),
            (",.", ",.", ""),
            (",.rs.audit.id-scan.rs", ",.rs.audit.id-scan", ".rs"),
            ("한글.노트.md", "한글.노트", ".md"),
            ("한글.", "한글.", ""),
            ("", "", ""),
        ];
        for (input, expected_stem, expected_suffix) in cases {
            let (stem, suffix) = py_path_stem_suffix(input);
            assert_eq!(
                (stem, suffix),
                (expected_stem, expected_suffix),
                "mismatch for {input:?}"
            );
        }
    }

    #[test]
    fn test_without_fenced_code_backticks_and_tildes() {
        // Backtick fences (including indented / language-tagged) MUST be stripped,
        // preserving line breaks identically to `id.py::_without_fenced_code`.
        let src = concat!(
            "before [[keep_one]]\n",
            "```python\n",
            "inside [[skip_bt_1]]\n",
            "```\n",
            "  ```markdown\n",
            "indented [[skip_bt_2]]\n",
            "  ```\n",
            "~~~\n",
            "tilde [[keep_tilde_parity]]\n",
            "~~~\n",
            "    ~~~~~^^^^\n",
            "after traceback [[keep_after_traceback]]\n",
        );
        let stripped = without_fenced_code(src);
        assert!(stripped.contains("[[keep_one]]"));
        assert!(!stripped.contains("[[skip_bt_1]]"));
        assert!(!stripped.contains("[[skip_bt_2]]"));
        // `id.py::_without_fenced_code` intentionally does NOT treat `~~~` as a fence
        // (crucial because Python traceback carets like `    ~~~~~^^^^` start with `~~~`).
        assert!(stripped.contains("[[keep_tilde_parity]]"));
        assert!(stripped.contains("[[keep_after_traceback]]"));
        assert_eq!(stripped.matches('\n').count(), src.matches('\n').count());

        // Unclosed backtick fence strips until EOF without adding trailing newline if absent.
        let unclosed = "ok [[a]]\n```\nhidden [[b]]";
        let unclosed_out = without_fenced_code(unclosed);
        assert_eq!(unclosed_out, "ok [[a]]\n\n");
    }

    #[test]
    fn test_frontmatter_has_file_id_edge_cases() {
        assert!(frontmatter_has_file_id("---\nfile_id: abc1234567\n---\n"));
        assert!(frontmatter_has_file_id(
            "\u{feff}---\nfile_id: \"abc1234567\"\n---\n"
        ));
        assert!(frontmatter_has_file_id("---\nfile_id: 'abc1234567'\n---\n"));
        assert!(!frontmatter_has_file_id("---\nfile_id: \"\"\n---\n"));
        assert!(!frontmatter_has_file_id("---\nfile_id:   \n---\n"));
        assert!(!frontmatter_has_file_id(
            "---\ntitle: x\n---\nfile_id: late\n"
        ));
        assert!(!frontmatter_has_file_id("no frontmatter\nfile_id: abc\n"));
        // Mismatched quotes remain non-empty in Python.
        assert!(frontmatter_has_file_id("---\nfile_id: \"abc'\n---\n"));
    }

    #[test]
    fn test_audit_note_links_missing_multiple_casefold_and_file_id() {
        let td = TempDir::new("links");
        // Live targets
        td.write("AlphaNote.md", b"---\nfile_id: \"alpha12345\"\n---\nbody\n");
        td.write(
            "Straße.md",
            "---\nfile_id: \"stras12345\"\n---\nbody\n".as_bytes(),
        );
        td.write("dir1/Dup.md", b"---\nfile_id: \"dup1111111\"\n---\nbody\n");
        td.write("dir2/Dup.md", b"---\nfile_id: \"dup2222222\"\n---\nbody\n");
        td.write("scripts/,.py.tool.demo.py", b"print('hi')\n");
        // Ignored dir and ignored report file
        td.write(".git/Ignored.md", b"no fid [[never_counted]]\n");
        td.write("node_modules/Pkg.md", b"no fid [[never_counted_2]]\n");
        td.write("registry-link-audit.md", b"[[ghost_in_audit_report]]\n");

        // Notes with links (note_b and note_a to test deterministic rel sorting)
        td.write(
            "z_note.md",
            concat!(
                "---\n",
                "file_id: \"znote12345\"\n",
                "---\n",
                "Valid exact: [[AlphaNote]]\n",
                "Valid casefold ASCII: [[alphanote]]\n",
                "Valid casefold sharp-s: [[strasse]]\n",
                "Valid rel path: [[dir1/Dup]] and [[dir2/Dup.md]]\n",
                "Valid dotted python stem: [[,.py.tool.demo]] and [[,.py.tool.demo.py]]\n",
                "Missing link: [[NoSuchTarget]] and [[NoSuchTarget]]\n",
                "Multiple link: [[Dup]]\n",
                "Fenced ignored:\n",
                "```\n",
                "[[FencedGhost]]\n",
                "```\n",
                "Invalid targets skipped: [[, space]] [[bad`tick]] [[bad$var]]\n",
            )
            .as_bytes(),
        );
        td.write(
            "a_no_fid.md",
            b"# Missing frontmatter file_id\n[[NoSuchTarget]]\n[[Dup]]\n[[AlphaNote#Heading|Alias]]\n",
        );

        let rep = audit_note_links_fast(td.path());
        assert_eq!(rep.missing_target, 1, "missing={:?}", rep.missing);
        assert_eq!(rep.multiple, 1, "multiple={:?}", rep.multiple_map);
        assert_eq!(rep.broken, 2);
        assert_eq!(rep.missing_file_id, 1, "notes={:?}", rep.notes);
        assert_eq!(rep.notes, vec!["a_no_fid.md".to_string()]);
        // Deterministic relative-path order + duplicate preservation within z_note.md
        assert_eq!(
            rep.missing.get("NoSuchTarget"),
            Some(&vec![
                "a_no_fid.md".to_string(),
                "z_note.md".to_string(),
                "z_note.md".to_string(),
            ])
        );
        assert_eq!(
            rep.multiple_map.get("Dup"),
            Some(&vec!["a_no_fid.md".to_string(), "z_note.md".to_string()])
        );

        // Verify JSON serialization produces exact expected top-level keys.
        let v: serde_json::Value = serde_json::to_value(&rep).expect("serialize");
        assert_eq!(v["missing_target"], 1);
        assert_eq!(v["multiple"], 1);
        assert_eq!(v["broken"], 2);
        assert_eq!(v["missing_file_id"], 1);
    }

    #[test]
    fn test_frontmatter_alias_parsing_and_formatting() {
        // Inline list with quoted commas, escaped quote, plain item
        let block_inline = concat!(
            "title: \",.cskill.sample\"\n",
            "file_id: \"fid0000001\"\n",
            "aliases: [\"Alpha, Beta\", 'Gamma | Delta', [[TargetNote|DisplayLabel]], plain]\n",
        );
        assert_eq!(
            frontmatter_scalar(block_inline, "file_id").as_deref(),
            Some("fid0000001")
        );
        let inline_aliases = frontmatter_list(block_inline, "aliases");
        assert_eq!(
            inline_aliases,
            vec![
                "Alpha, Beta".to_string(),
                "Gamma | Delta".to_string(),
                "[[TargetNote|DisplayLabel]]".to_string(),
                "plain".to_string(),
            ]
        );
        assert_eq!(
            alias_links_for_target(",.cskill.sample", &inline_aliases),
            concat!(
                r"[[,.cskill.sample\|Alpha, Beta]]<br>",
                r"[[,.cskill.sample\|Gamma \| Delta]]<br>",
                r"[[,.cskill.sample\|DisplayLabel]]<br>",
                r"[[,.cskill.sample\|plain]]",
            )
        );

        // Block list + empty blank lines + stopping at next key
        let block_list = concat!(
            "file_id: short_id\n",
            "aliases:\n",
            "  - \"First Alias\"\n",
            "\n",
            "  - 'Second [[RawTarget]] Alias]]'\n",
            "  - []\n",
            "tags:\n",
            "  - \"should-not-be-alias\"\n",
        );
        assert_eq!(
            frontmatter_scalar(block_list, "file_id").as_deref(),
            Some("short_id")
        );
        let parsed = frontmatter_list(block_list, "aliases");
        assert_eq!(
            parsed,
            vec![
                "First Alias".to_string(),
                "Second [[RawTarget]] Alias]]".to_string(),
            ]
        );
        assert_eq!(
            alias_links_for_target("my|target]]", &parsed),
            concat!(
                r"[[my\|target] ]\|First Alias]]<br>",
                r"[[my\|target] ]\|Second RawTarget Alias] ]]]",
            )
        );

        // Single scalar alias (not bracketed)
        let block_scalar = "file_id: fid0000002\naliases: \"Solo Alias\"\n";
        assert_eq!(
            frontmatter_list(block_scalar, "aliases"),
            vec!["Solo Alias".to_string()]
        );

        // Single quote scalar edge case (must not panic)
        assert_eq!(clean_yaml_scalar("\""), "");
        assert_eq!(clean_yaml_scalar("'"), "");
        assert_eq!(clean_yaml_scalar("[]"), "");
    }

    #[test]
    fn test_title_to_name_key() {
        assert_eq!(title_to_name_key(",.ruskill.format.X"), "ruskill-format-x");
        assert_eq!(
            title_to_name_key(",.cskill.code-harness.yaml"),
            "cskill-code-harness-yaml"
        );
        assert_eq!(title_to_name_key(",arts,,game;foo"), "artsgame-foo");
        assert_eq!(title_to_name_key(",.,foo"), "foo");
    }

    #[test]
    fn test_scan_id_frontmatter_and_aliases_end_to_end() {
        let td = TempDir::new("fm_scan");

        // Regular .md with CRLF, block aliases, and valid 10-char file_id
        td.write(
            "notes/,.cskill.demo.md",
            concat!(
                "---\r\n",
                "title: \",.cskill.demo\"\r\n",
                "file_id: \"abc1234567\"\r\n",
                "aliases:\r\n",
                "  - \"데모 스킬\"\r\n",
                "  - \"Demo [[Ref|Link]]\"\r\n",
                "---\r\n",
                "body\r\n",
            )
            .as_bytes(),
        );

        // .yaml file contributes to frontmatter_key_by_fid (and beats .md via `_file_sort_key`
        // `.yaml`=7 < `.md`=12 on same file_id collision in same directory).
        td.write(
            "notes/frame.yaml",
            b"title: \",.yaml.frame.first\"\nfile_id: \"collid1234\"\n",
        );
        td.write(
            "notes/frame.md",
            b"---\ntitle: \",.md.second\"\nfile_id: \"collid1234\"\naliases: [\"Second Only\"]\n---\n",
        );

        // Non-narrow file_id (e.g. hyphenated) is ignored by frontmatter_key_by_fid
        // (`[a-z0-9]{8,32}`) but INCLUDED in md_alias_by_fid (`_frontmatter_scalar`).
        td.write(
            "notes/custom.md",
            b"---\ntitle: \"Custom\"\nfile_id: \"nte-zero001\"\naliases: [\"Zero Alias\"]\n...\n",
        );

        // Excluded directories (TECH_EXCLUDE_DIRS & dot-dirs) must be pruned.
        let logs_dir = name_by_id(td.path(), "fncb0becba", "919.logs");
        td.write(
            &format!("{logs_dir}/excluded.md"),
            b"---\ntitle: \"Excluded\"\nfile_id: \"excl123456\"\naliases: [\"Nope\"]\n---\n",
        );
        td.write(
            ".hidden/excluded2.md",
            b"---\ntitle: \"Excluded2\"\nfile_id: \"excl234567\"\naliases: [\"Nope2\"]\n---\n",
        );

        let report = scan_id_frontmatter_and_aliases(td.path());

        assert_eq!(
            report
                .frontmatter_key_by_fid
                .get("abc1234567")
                .map(String::as_str),
            Some("cskill-demo")
        );
        // `.yaml` (order 7) wins over `.md` (order 12) due to `setdefault` (first-wins).
        assert_eq!(
            report
                .frontmatter_key_by_fid
                .get("collid1234")
                .map(String::as_str),
            Some("yaml-frame-first")
        );
        assert!(!report.frontmatter_key_by_fid.contains_key("nte-zero001"));
        assert!(!report.frontmatter_key_by_fid.contains_key("excl123456"));
        assert!(!report.frontmatter_key_by_fid.contains_key("excl234567"));

        assert_eq!(
            report.md_alias_by_fid.get("abc1234567").map(String::as_str),
            Some(r"[[,.cskill.demo\|데모 스킬]]<br>[[,.cskill.demo\|Demo Link]]")
        );
        assert_eq!(
            report.md_alias_by_fid.get("collid1234").map(String::as_str),
            Some(r"[[frame\|Second Only]]")
        );
        assert_eq!(
            report
                .md_alias_by_fid
                .get("nte-zero001")
                .map(String::as_str),
            Some(r"[[custom\|Zero Alias]]")
        );
        assert!(!report.md_alias_by_fid.contains_key("excl123456"));
        assert!(!report.md_alias_by_fid.contains_key("excl234567"));

        // Verify JSON serialization
        let v: serde_json::Value = serde_json::to_value(&report).expect("serialize");
        assert!(v["frontmatter_key_by_fid"].is_object());
        assert!(v["md_alias_by_fid"].is_object());
    }

    #[test]
    fn test_missing_root_returns_empty_without_panic() {
        let missing = Path::new(r"C:\nonexistent_vault_id_scan_999999999");
        let a = audit_note_links_fast(missing);
        assert_eq!(a.missing_target, 0);
        assert_eq!(a.multiple, 0);
        assert_eq!(a.broken, 0);
        assert_eq!(a.missing_file_id, 0);
        assert!(a.missing.is_empty());
        assert!(a.multiple_map.is_empty());
        assert!(a.notes.is_empty());

        let b = scan_id_frontmatter_and_aliases(missing);
        assert!(b.frontmatter_key_by_fid.is_empty());
        assert!(b.md_alias_by_fid.is_empty());
    }
}
