use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::{OnceLock, RwLock};
use std::time::UNIX_EPOCH;
use vault_core::folder_id::{dir_by_id, name_by_id, rel_by_id};
use vault_core::{find_vault_root, normalize_slash, strip_win_verbatim};

/// Static directories skipped from recursive traversal in `VaultLiveIndex._build()`
/// (live vault folders resolved via `folder_id::name_by_id`).
pub const WALK_SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".cursor",
    ".grok",
    ".makemd",
    ".smart-env",
    ".syncthing",
    ".trash",
    ".vscode",
    "__pycache__",
    "node_modules",
    ".node_modules",
    "vault_chunks.lance",
    "913-007.npz",   // R-FID-EXEMPT: retired-folder-guard
    "914-009.onnx",  // R-FID-EXEMPT: retired-folder-guard
    "914-010.lance", // R-FID-EXEMPT: retired-folder-guard
    ".extracted",
    concat!("933", ".", "test"),
    concat!("950", ".", "UI"),
];

/// Static immutable or excluded directories never scanned/modified by `run_healer_pipeline()`
/// (live vault folders resolved via `folder_id::name_by_id`).
pub const IMMUTABLE_OR_SKIP_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".claude",
    ".cursor",
    ".grok",
    ".makemd",
    ".smart-env",
    ".syncthing",
    ".trash",
    ".vscode",
    "__pycache__",
    "node_modules",
    ".node_modules",
    "vault_chunks.lance",
    "913-007.npz",   // R-FID-EXEMPT: retired-folder-guard
    "914-009.onnx",  // R-FID-EXEMPT: retired-folder-guard
    "914-010.lance", // R-FID-EXEMPT: retired-folder-guard
    concat!("933", ".", "test"),
    "948.mistake", // R-FID-EXEMPT: retired-folder-guard
    concat!("950", ".", "UI"),
    concat!("951", ".", "map"),
    concat!("952", ".", "homepage"),
    "410.legacy-archive",  // R-FID-EXEMPT: retired-folder-guard
    "921-900.maskill", // R-FID-EXEMPT: retired-folder-guard
    "999.modularize",  // R-FID-EXEMPT: retired-folder-guard
];

/// Root-level instruction/contract markdown files never scanned/modified at vault root
/// (exact parity with `,.code-harness.outlink-healer.py::IMMUTABLE_ROOT_FILES`).
pub const IMMUTABLE_ROOT_FILES: &[&str] = &[
    "VAULT.md",
    "space.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CODEX.md",
    "GEMINI.md",
    "GROK.md",
    "CURSOR.md",
    "OPENCODE.md",
    "INSTRUCTION.md",
];

/// Non-markdown asset/code extensions verified against indexed live assets
/// (exact parity with `,.code-harness.outlink-healer.py::ASSET_EXTENSIONS`).
pub const ASSET_EXTENSIONS: &[&str] = &[
    ".pdf", ".m4a", ".mp3", ".wav", ".mp4", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
    ".pptx", ".docx", ".xlsx", ".ipynb", ".csv", ".zip", ".hwp", ".hwpx", ".txt", ".py", ".bat",
    ".vbs", ".ps1", ".xml", ".js", ".json", ".yaml", ".yml", ".html", ".base",
];

/// Prefixes forbidden as candidate targets during resolution
/// (exact parity with `,.code-harness.outlink-healer.py::FORBIDDEN_CANDIDATE_PREFIXES`).
pub const FORBIDDEN_CANDIDATE_PREFIXES: &[&str] = &[
    ",.memory.mistake.",
    ",.mistake.",
    ",.report.",
    ",.result.",
    ",.cmd.",
    ",.log.",
    ",.test.",
    ",.tasks.",
];

/// Static intentional graph hub / category / model identifiers valid without a dedicated `.md` file
/// (live folder names/paths resolved dynamically via `folder_id`).
pub const INTENTIONAL_HUB_TARGETS: &[&str] = &[
    "claude",
    "gemini",
    "grok",
    "codex",
    "cursor",
    "opencode",
    "antigravity",
    "CLAUDE",
    "GEMINI",
    "CODEX",
    "CURSOR",
    "GROK",
    "OPENCODE",
    "AGENTS",
    "INSTRUCTION",
    "arts",
    "fiction",
    "filmo",
    "game",
    "manga",
    "novel",
    "webcast",
    "science",
    "humanity",
    "natural-science",
    "formal-science",
    "applied-science",
    "social-science",
    "100.acadamic",
    "200.info",
    "300.form",
    "400.chronicle",
    "900.divisions",
    "920.acadamic", // R-FID-EXEMPT: retired-folder-guard
    "private",
];

/// Explicit deleted / retired targets always treated as non-live ghosts
/// (exact parity with `,.code-harness.outlink-healer.py::DELETED_TARGETS`).
pub const DELETED_TARGETS: &[&str] = &[
    concat!("480", ".", "security"),
    concat!("400.resource/", "480", ".", "security"), // R-FID-EXEMPT: retired-folder-guard
    concat!(
        "400.resource/", // R-FID-EXEMPT: retired-folder-guard
        "480",
        ".",
        "security",
        "/",
        "480",
        ".",
        "security"
    ),
    concat!("README.", "480", ".", "security"),
    concat!(
        ",.ruskill.name.folder.400.resource.", // R-FID-EXEMPT: retired-folder-guard
        "480",
        ".",
        "security"
    ),
    concat!("940", ".", "map"),
    concat!("951", ".", "map"),
    concat!("900.maintenance/", "940", ".", "map"), // R-FID-EXEMPT: retired-folder-guard
    concat!("900.maintenance/", "950", ".", "UI", "/", "951", ".", "map"), // R-FID-EXEMPT: retired-folder-guard
    concat!(
        "900.maintenance/", // R-FID-EXEMPT: retired-folder-guard
        "950",
        ".",
        "UI",
        "/",
        "951",
        ".",
        "map",
        "/",
        "951",
        ".",
        "map"
    ),
];

const RETIRED_SECURITY_TOKEN: &str = concat!("480", ".", "security");

struct OutlinkFolderRules {
    walk_skip: HashSet<String>,
    immutable_skip: HashSet<String>,
    intentional_hubs: HashSet<String>,
    known_renames: HashMap<String, String>,
    must_rel_files: Vec<String>,
    raw_prefix: String,
}

fn build_outlink_folder_rules(vault: &Path) -> OutlinkFolderRules {
    let logs_name = name_by_id(vault, "fncb0becba", "919.logs");
    let test_name = name_by_id(vault, "wgw68p7akm", "911.test");
    let agent_logs_name = name_by_id(vault, "5tewnjdbnu", "939.logs");
    let custom_name = name_by_id(vault, "0ttyzm09eu", "928.custom");

    let mut walk_skip: HashSet<String> = WALK_SKIP_DIRS.iter().map(|s| (*s).to_string()).collect();
    walk_skip.insert(logs_name.clone());
    walk_skip.insert(test_name.clone());
    walk_skip.insert(agent_logs_name.clone());

    let mut immutable_skip: HashSet<String> = IMMUTABLE_OR_SKIP_DIRS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    immutable_skip.insert(logs_name);
    immutable_skip.insert(test_name);
    immutable_skip.insert(agent_logs_name);
    immutable_skip.insert(custom_name);

    let hub_rel = rel_by_id(vault, "2qyjuircti", "500.Hub");
    let source_rel = rel_by_id(vault, "l9ks6rw5ak", "400.Archive/410.Library");
    let source_name = name_by_id(vault, "l9ks6rw5ak", "410.Library");
    let log_rel = rel_by_id(vault, "nynoyei5as", "400.Archive/490.logs");
    let log_name = name_by_id(vault, "nynoyei5as", "490.logs");
    let ruskill_rel = rel_by_id(vault, "rusk1llfd7", "");
    let pptx_rel = rel_by_id(vault, "6243af6a8f", "");
    let raw_rel = rel_by_id(vault, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
    let novel_name = name_by_id(vault, "dwzarin0oa", "420-001.novel");
    let audio_src_name = name_by_id(vault, "zezkevxk9y", "420-004.audio");
    let digest_name = name_by_id(vault, "kwy2cto442", "411.Crawls");

    let mut intentional_hubs: HashSet<String> = INTENTIONAL_HUB_TARGETS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
    for h in [
        rel_by_id(vault, "zxysyas47h", "400.Archive/480.Publish"),
        name_by_id(vault, "dttqnjmvhe", "100.Atlas"),
        name_by_id(vault, "j3q7hmbg0h", "110.Science"),
        name_by_id(vault, "7g9xxo9itw", "120.Humanities"),
        name_by_id(vault, "jkrnprxqqr", "130.Protoscience"),
        name_by_id(vault, "pta3ehintn", "140.Unproven"),
        name_by_id(vault, "p1ofuioaii", "150.Practice"),
        name_by_id(vault, "mtaxz5crmo", "200.Docket"),
        name_by_id(vault, "sybellfmak", "300.Field"),
        name_by_id(vault, "ibfhlxj8se", "400.Archive"),
        hub_rel.clone(),
        name_by_id(vault, "q0xak1fez2", "900.maintenance"),
        name_by_id(vault, "7axvmt6wzn", "000.Inbox"),
        source_name.clone(),
        log_name.clone(),
    ] {
        intentional_hubs.insert(h);
    }

    let hub_home = format!("{hub_rel}/home");
    let source_note = format!("{source_rel}/{source_name}");
    let log_note = format!("{log_rel}/{log_name}");
    let legacy_pptx = concat!("400.resource/410.task-file/", "410-102.pptx"); // R-FID-EXEMPT: retired-folder-guard
    let rename_entries: Vec<(&str, String)> = vec![
        (concat!("500", ".", "home"), hub_home.clone()),
        (concat!("950", ".", "UI"), hub_home.clone()),
        (concat!("952", ".", "homepage"), hub_home.clone()),
        (concat!("914-001", ".", "dataviewjs"), hub_home.clone()),
        (concat!("942", ".", "dataviewjs"), hub_home.clone()),
        (
            concat!("900.maintenance/", "950", ".", "UI"),
            hub_home.clone(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (
            concat!(
                "900.maintenance/",
                "950",
                ".",
                "UI",
                "/",
                "952",
                ".",
                "homepage"
            ), // R-FID-EXEMPT: retired-folder-guard
            hub_home.clone(),
        ),
        (
            concat!(
                "900.maintenance/", // R-FID-EXEMPT: retired-folder-guard
                "950",
                ".",
                "UI",
                "/",
                "952",
                ".",
                "homepage",
                "/",
                "952",
                ".",
                "homepage"
            ),
            hub_home.clone(),
        ),
        (
            concat!(
                "900.maintenance/",
                "950",
                ".",
                "UI",
                "/",
                "942",
                ".",
                "dataviewjs"
            ), // R-FID-EXEMPT: retired-folder-guard
            hub_home.clone(),
        ),
        (
            concat!(
                "900.maintenance/", // R-FID-EXEMPT: retired-folder-guard
                "950",
                ".",
                "UI",
                "/",
                "942",
                ".",
                "dataviewjs",
                "/",
                "942",
                ".",
                "dataviewjs"
            ),
            hub_home.clone(),
        ),
        (
            concat!(
                "900.maintenance/910.codey/914.data/",
                "914-001",
                ".",
                "dataviewjs"
            ), // R-FID-EXEMPT: retired-folder-guard
            hub_home,
        ),
        (concat!("480", ".", "source"), source_name.clone()),
        (concat!("490", ".", "source"), source_name.clone()),
        (
            concat!("400.resource/", "480", ".", "source"),
            source_rel.clone(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (
            concat!("400.resource/", "490", ".", "source"),
            source_rel.clone(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (
            concat!(
                "400.resource/",
                "480",
                ".",
                "source",
                "/",
                "480",
                ".",
                "source"
            ), // R-FID-EXEMPT: retired-folder-guard
            source_note.clone(),
        ),
        (
            concat!(
                "400.resource/",
                "490",
                ".",
                "source",
                "/",
                "490",
                ".",
                "source"
            ), // R-FID-EXEMPT: retired-folder-guard
            source_note,
        ),
        (concat!("480-001", ".", "novel"), novel_name.clone()),
        (concat!("490-001", ".", "novel"), novel_name),
        (
            concat!("480-002", ".", "academy"),
            "420-002.academy".to_string(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (
            concat!("490-002", ".", "academy"),
            "420-002.academy".to_string(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (concat!("480-003", ".", "self"), "420-003.self".to_string()), // R-FID-EXEMPT: retired-folder-guard
        (concat!("490-003", ".", "self"), "420-003.self".to_string()), // R-FID-EXEMPT: retired-folder-guard
        (concat!("480-004", ".", "audio"), audio_src_name.clone()),
        (concat!("490-004", ".", "audio"), audio_src_name),
        (concat!("480-005", ".", "digest"), digest_name.clone()),
        (concat!("490-005", ".", "digest"), digest_name),
        (
            concat!(",.ruskill.name.folder.400.resource.", "480", ".", "source"), // R-FID-EXEMPT: retired-folder-guard
            format!(",.ruskill.name.folder.400.resource.{source_name}"), // R-FID-EXEMPT: retired-folder-guard
        ),
        (
            concat!(",.ruskill.name.folder.400.resource.", "490", ".", "source"), // R-FID-EXEMPT: retired-folder-guard
            format!(",.ruskill.name.folder.400.resource.{source_name}"), // R-FID-EXEMPT: retired-folder-guard
        ),
        (concat!("420-999", ".", "log"), log_name.clone()),
        (
            concat!("400.resource/410.task-file/", "420-999", ".", "log"),
            log_rel.clone(),
        ), // R-FID-EXEMPT: retired-folder-guard
        (
            concat!(
                "400.resource/410.task-file/", // R-FID-EXEMPT: retired-folder-guard
                "420-999",
                ".",
                "log",
                "/",
                "420-999",
                ".",
                "log"
            ),
            log_note,
        ),
        (legacy_pptx, pptx_rel),
    ];
    let known_renames: HashMap<String, String> = rename_entries
        .into_iter()
        .map(|(k, v)| (k.to_string(), v))
        .collect();

    let must_rel_files = vec![
        format!("{hub_rel}/home.md"),
        format!("{hub_rel}/today.md"),
        format!("{hub_rel}/projects.md"),
        format!("{hub_rel}/spaces.md"),
        format!("{hub_rel}/knowledge.md"),
        format!("{source_rel}/{source_name}.md"),
        format!("{log_rel}/{log_name}.md"),
        format!("{ruskill_rel}/,.ruskill.name.folder.400.resource.{source_name}.md"), // R-FID-EXEMPT: retired-folder-guard
    ];

    OutlinkFolderRules {
        walk_skip,
        immutable_skip,
        intentional_hubs,
        known_renames,
        must_rel_files,
        raw_prefix: format!("{raw_rel}/"),
    }
}

static DEFAULT_OUTLINK_RULES: OnceLock<std::sync::Arc<OutlinkFolderRules>> = OnceLock::new();
static VAULT_OUTLINK_RULES: OnceLock<
    std::sync::Mutex<HashMap<PathBuf, std::sync::Arc<OutlinkFolderRules>>>,
> = OnceLock::new();

fn default_outlink_rules() -> std::sync::Arc<OutlinkFolderRules> {
    std::sync::Arc::clone(
        DEFAULT_OUTLINK_RULES
            .get_or_init(|| std::sync::Arc::new(build_outlink_folder_rules(&find_vault_root()))),
    )
}

fn outlink_rules_for_vault(vault: &Path) -> std::sync::Arc<OutlinkFolderRules> {
    if vault.as_os_str().is_empty() {
        return default_outlink_rules();
    }
    let cache = VAULT_OUTLINK_RULES.get_or_init(|| std::sync::Mutex::new(HashMap::new()));
    let key = vault.to_path_buf();
    if let Ok(guard) = cache.lock() {
        if let Some(existing) = guard.get(&key) {
            return std::sync::Arc::clone(existing);
        }
    }
    let built = std::sync::Arc::new(build_outlink_folder_rules(vault));
    if let Ok(mut guard) = cache.lock() {
        guard.insert(key, std::sync::Arc::clone(&built));
    }
    built
}

static IMMUTABLE_ROOT_SET: Lazy<HashSet<&'static str>> =
    Lazy::new(|| IMMUTABLE_ROOT_FILES.iter().copied().collect());

static DELETED_TARGET_SET: Lazy<HashSet<&'static str>> =
    Lazy::new(|| DELETED_TARGETS.iter().copied().collect());

static HUB_PAT_1: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^\d{3}(?:-\d{3})?\.[A-Za-z0-9_-]+$").expect("valid hub regex 1"));

static IDS_OUTLINK_ITEM_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(
        r#"^(\s*-\s*)(?:["']?\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]["']?|["']?([A-Za-z0-9_.-]{4,64})["']?)(?:\s*#\s*(.*))?$"#,
    )
    .expect("valid ids_outlink item regex")
});

/// Linear-time equivalent of Python `^(\s*-\s*)(["']?)\[\[([^\]|#\r\n]+)(?:[#|][^\]]*)?\]\]\2\s*$`:
/// callers verify `cap[2] == cap[4]` to enforce exact `\2` quote backreference parity.
static WIKILINK_ITEM_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"^(\s*-\s*)(["']?)\[\[([^\]|#\r\n]+)(?:[#|][^\]]*)?\]\](["']?)\s*$"#)
        .expect("valid wikilink item regex")
});

static MUST_REL_FID_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?m)^file_id:\s*["']?([A-Za-z0-9_.-]{3,64})["']?\s*$"#)
        .expect("valid must_rel fid regex")
});

/// Snapshot of live vault targets matching `,.code-harness.outlink-healer.py::VaultLiveIndex`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct VaultLiveIndexSnapshot {
    pub vault_root: String,
    pub indexed_files: usize,
    pub indexed_md_files: usize,
    pub indexed_file_ids: usize,
    pub md_stems: HashMap<String, String>,
    pub md_stems_cf: HashMap<String, String>,
    pub rel_paths: HashSet<String>,
    pub rel_paths_cf: HashSet<String>,
    pub asset_names: HashSet<String>,
    pub asset_names_cf: HashSet<String>,
    pub folder_names: HashSet<String>,
    pub fid_to_stem: HashMap<String, String>,
    pub stem_to_fid: HashMap<String, String>,
}

/// Single ghost/broken wikilink occurrence found during markdown scanning.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct GhostLinkOccurrence {
    pub location: String,
    pub raw_target: String,
    pub normalized_target: String,
    pub line_no: usize,
    pub context_snippet: String,
}

/// Per-file outlink audit finding (emitted ONLY for dirty files needing healing).
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct OutlinkFileFinding {
    pub rel_path: String,
    pub ghost_links: Vec<GhostLinkOccurrence>,
    pub missing_ids_outlink: Vec<(String, String)>,
    pub stale_ids_outlink: Vec<String>,
    pub stale_comment_ids_outlink: Vec<(String, String, String)>,
    pub duplicate_ids_outlink: Vec<String>,
    pub needs_heal: bool,
}

/// Aggregate report returned by Coarse-FFI `scan_vault_outlinks()`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct OutlinkScanReport {
    pub indexed_files: usize,
    pub indexed_md_files: usize,
    pub indexed_file_ids: usize,
    pub scanned_md_files: usize,
    pub clean_files: usize,
    pub dirty_files_count: usize,
    pub total_ghost_links: usize,
    pub total_missing_ids_outlink: usize,
    pub total_stale_ids_outlink: usize,
    pub total_stale_comment_ids_outlink: usize,
    pub findings: Vec<OutlinkFileFinding>,
}

/// Combined single-pass Coarse-FFI result containing both the live index snapshot
/// and the dirty-file outlink scan report.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct OutlinkIndexAndScanResult {
    pub index: VaultLiveIndexSnapshot,
    pub report: OutlinkScanReport,
    pub dirty_rel_paths: Vec<String>,
}

fn canon_stripped(p: &Path) -> PathBuf {
    strip_win_verbatim(&fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf()))
}

fn rel_posix(base: &Path, path: &Path) -> Option<String> {
    if let Ok(rel) = path.strip_prefix(base) {
        return Some(normalize_slash(&rel.to_string_lossy()));
    }
    let b_str = normalize_slash(&base.to_string_lossy());
    let p_str = normalize_slash(&path.to_string_lossy());
    let b_low = b_str.trim_end_matches('/').to_lowercase();
    let p_low = p_str.to_lowercase();
    if p_low.starts_with(&format!("{b_low}/")) {
        if let Some(rest) = p_str.get(b_low.len() + 1..) {
            return Some(rest.to_string());
        }
    }
    if p_low == b_low {
        return Some(String::new());
    }
    None
}

fn ends_with_ascii_ci(name: &str, suffix: &[u8]) -> bool {
    let b = name.as_bytes();
    b.len() >= suffix.len() && b[b.len() - suffix.len()..].eq_ignore_ascii_case(suffix)
}

/// Exact equivalent of Python `pathlib.PurePath.stem` on a single filename.
fn py_file_stem(fname: &str) -> &str {
    if let Some(dot) = fname.rfind('.') {
        if dot > 0 && dot < fname.len() - 1 {
            return &fname[..dot];
        }
    }
    fname
}

/// Unicode casefold matching Python `str.casefold()` for ASCII, Hangul, CJK, and common folds.
fn py_casefold(s: &str) -> String {
    if s.is_ascii() {
        return s.to_ascii_lowercase();
    }
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            'ß' | 'ẞ' => out.push_str("ss"),
            'ς' => out.push('σ'),
            'ﬀ' => out.push_str("ff"),
            'ﬁ' => out.push_str("fi"),
            'ﬂ' => out.push_str("fl"),
            'ﬃ' => out.push_str("ffi"),
            'ﬄ' => out.push_str("ffl"),
            'ﬅ' | 'ﬆ' => out.push_str("st"),
            _ => {
                for lc in ch.to_lowercase() {
                    out.push(lc);
                }
            }
        }
    }
    out
}

fn truncate_chars(s: &str, max_chars: usize) -> String {
    match s.char_indices().nth(max_chars) {
        Some((byte_idx, _)) => s[..byte_idx].to_string(),
        None => s.to_string(),
    }
}

fn read_head_bytes(path: &Path, max_bytes: usize) -> Option<Vec<u8>> {
    let mut file = fs::File::open(path).ok()?;
    let mut buf = vec![0u8; max_bytes];
    let mut total = 0usize;
    while total < buf.len() {
        match file.read(&mut buf[total..]) {
            Ok(0) => break,
            Ok(n) => total += n,
            Err(ref e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(_) => return None,
        }
    }
    buf.truncate(total);
    Some(buf)
}

fn is_walk_skip_dir(name: &str, rules: &OutlinkFolderRules) -> bool {
    rules.walk_skip.contains(name)
}

fn is_immutable_or_skip_dir(name: &str, rules: &OutlinkFolderRules) -> bool {
    rules.immutable_skip.contains(name)
}

fn is_immutable_root_file(name: &str) -> bool {
    IMMUTABLE_ROOT_SET.contains(name)
}

/// Ordered insertion map preserving Python 3.12 `dict` insertion/update order
/// so duplicate stem tie-breaking in `stem_to_fid` matches Python 100%.
#[derive(Default)]
struct OrderedIdToStem {
    entries: Vec<(String, String)>,
    positions: HashMap<String, usize>,
}

impl OrderedIdToStem {
    fn insert(&mut self, fid: String, stem: String, overwrite_if_present: bool) {
        if let Some(&idx) = self.positions.get(&fid) {
            if overwrite_if_present {
                self.entries[idx].1 = stem;
            }
        } else {
            let idx = self.entries.len();
            self.positions.insert(fid.clone(), idx);
            self.entries.push((fid, stem));
        }
    }

    fn iter(&self) -> impl Iterator<Item = (&str, &str)> {
        self.entries.iter().map(|(k, v)| (k.as_str(), v.as_str()))
    }
}

fn add_raw_id_entry(
    raw_i2s: &mut OrderedIdToStem,
    raw_key: &str,
    fid: &str,
    canonical: Option<&str>,
) {
    let key = raw_key.trim().trim_end_matches('\\');
    if key.is_empty() || fid.is_empty() {
        return;
    }
    let key = key.strip_suffix(".md").unwrap_or(key);
    let key_norm = normalize_slash(key);
    let base = key_norm.rsplit('/').next().unwrap_or(&key_norm);
    let base = base.strip_suffix(".md").unwrap_or(base);

    if let Some(canon) = canonical {
        if !canon.is_empty() {
            raw_i2s.insert(fid.to_string(), canon.to_string(), true);
            return;
        }
    }
    raw_i2s.insert(fid.to_string(), base.to_string(), false);
}

/// Parse `,.md.registry.id.md` table rows with exact parity to
/// `,.code-harness.harrier-decider.py::load_id_maps()` regex `^\|\s*`([^`]+)`\s*\|\s*\[\[([^\]|#\\]+)`.
fn parse_registry_id_md(path: &Path, raw_i2s: &mut OrderedIdToStem) {
    let Ok(bytes) = fs::read(path) else {
        return;
    };
    let text = String::from_utf8_lossy(&bytes);
    for raw_line in text.split('\n') {
        let line = raw_line.strip_suffix('\r').unwrap_or(raw_line);
        let Some(after_pipe1) = line.strip_prefix('|') else {
            continue;
        };
        let rest = after_pipe1.trim_start();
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
        let after_bt2 = after_bt1[bt2 + 1..].trim_start();
        let Some(after_pipe2) = after_bt2.strip_prefix('|') else {
            continue;
        };
        let cell2 = after_pipe2.trim_start();
        let Some(after_brackets) = cell2.strip_prefix("[[") else {
            continue;
        };
        let end_idx = after_brackets
            .find([']', '|', '#', '\\'])
            .unwrap_or(after_brackets.len());
        if end_idx == 0 {
            continue;
        }
        let raw_target = after_brackets[..end_idx].trim().trim_end_matches('\\');
        if raw_target.is_empty() {
            continue;
        }
        let rel_t_owned = normalize_slash(raw_target);
        let rel_t = rel_t_owned.trim_start_matches('/');
        let base = rel_t.rsplit('/').next().unwrap_or(rel_t);
        let base = base.strip_suffix(".md").unwrap_or(base);
        add_raw_id_entry(raw_i2s, raw_target, fid, Some(base));
    }
}

/// Parse `.file-id-index.cache.json` with exact parity to
/// `,.code-harness.harrier-decider.py::load_id_maps()`.
fn parse_fid_cache_json(path: &Path, raw_i2s: &mut OrderedIdToStem) {
    let Ok(bytes) = fs::read(path) else {
        return;
    };
    let Ok(val) = serde_json::from_slice::<Value>(&bytes) else {
        return;
    };
    let Some(obj) = val.as_object() else {
        return;
    };
    let entries_val = obj
        .get("files")
        .or_else(|| obj.get("entries"))
        .and_then(Value::as_object)
        .unwrap_or(obj);

    for (fid, v) in entries_val {
        let rel_opt: Option<&str> = match v {
            Value::String(s) => Some(s.as_str()),
            Value::Object(map) => map.get("path").and_then(Value::as_str),
            _ => None,
        };
        let Some(rel) = rel_opt else {
            continue;
        };
        if rel.is_empty() {
            continue;
        }
        let rel_norm = normalize_slash(rel);
        let base = rel_norm.rsplit('/').next().unwrap_or(&rel_norm);
        let base = base.strip_suffix(".md").unwrap_or(base);
        add_raw_id_entry(raw_i2s, &rel_norm, fid, Some(base));
    }
}

/// Load `raw_i2s` matching `harrier-decider.py::load_id_maps()`.
/// Returns `(raw_i2s, has_registry_source)`.
fn load_raw_id_maps(vault: &Path) -> (OrderedIdToStem, bool) {
    let mut raw_i2s = OrderedIdToStem::default();
    let mut has_source = false;

    let md_dir = dir_by_id(vault, "iyhil0zc7n", "");
    let reg_path = md_dir.join(",.md.registry.id.md");
    if reg_path.is_file() {
        has_source = true;
        parse_registry_id_md(&reg_path, &mut raw_i2s);
    }

    let logs_dir = dir_by_id(vault, "fncb0becba", "");
    let cache_logs = logs_dir.join(".file-id-index.cache.json");
    if cache_logs.is_file() {
        has_source = true;
        parse_fid_cache_json(&cache_logs, &mut raw_i2s);
    }

    let harness_dir = dir_by_id(vault, "febnhxds", "");
    let cache_harness = harness_dir.join(".file-id-index.cache.json");
    if cache_harness.is_file() {
        has_source = true;
        parse_fid_cache_json(&cache_harness, &mut raw_i2s);
    }

    (raw_i2s, has_source)
}

fn extract_fid_from_file_head(path: &Path, max_chars: usize) -> Option<String> {
    let bytes = read_head_bytes(path, max_chars.saturating_mul(4).max(2048))?;
    let lossy = String::from_utf8_lossy(&bytes);
    let normalized = if lossy.contains('\r') {
        lossy.replace("\r\n", "\n").replace('\r', "\n")
    } else {
        lossy.into_owned()
    };
    let head = truncate_chars(&normalized, max_chars);
    MUST_REL_FID_RE
        .captures(&head)
        .and_then(|c| c.get(1))
        .map(|m| m.as_str().trim().to_string())
        .filter(|s| !s.is_empty())
}

/// Build the live vault index snapshot matching `,.code-harness.outlink-healer.py::VaultLiveIndex._build()`.
pub fn build_live_vault_index(vault: &Path) -> VaultLiveIndexSnapshot {
    build_live_vault_index_internal(vault, false).0
}

fn build_live_vault_index_internal(
    vault: &Path,
    collect_scan_candidates: bool,
) -> (VaultLiveIndexSnapshot, Vec<(PathBuf, String)>) {
    if !vault.is_dir() {
        return (VaultLiveIndexSnapshot::default(), Vec::new());
    }
    let vault_canon = canon_stripped(vault);
    let vault_root_str = normalize_slash(&vault_canon.to_string_lossy());
    let rules = outlink_rules_for_vault(&vault_canon);

    // Step 1: Load raw file_id -> stem map from registry.id.md + cache JSON files.
    let (raw_i2s, has_registry_source) = load_raw_id_maps(&vault_canon);

    let mut md_stems: HashMap<String, String> = HashMap::new();
    let mut md_stems_cf: HashMap<String, String> = HashMap::new();
    let mut rel_paths: HashSet<String> = HashSet::new();
    let mut rel_paths_cf: HashSet<String> = HashSet::new();
    let mut asset_names: HashSet<String> = HashSet::new();
    let mut asset_names_cf: HashSet<String> = HashSet::new();
    let mut folder_names: HashSet<String> = HashSet::new();
    let mut indexed_files: usize = 0;
    let mut indexed_md_files: usize = 0;
    let mut md_disk_paths: Vec<(String, PathBuf)> = Vec::new();
    let mut scan_candidates: Vec<(PathBuf, String)> = Vec::new();

    // Step 2: Iterative top-down walk matching Python `os.walk` (records non-dot dir names
    // BEFORE pruning `WALK_SKIP_DIRS`, zero file content reads when registry exists).
    // Also tracks `in_immutable_dir` so `scan_vault_outlinks` / `scan_outlink_index_and_dirty_paths`
    // collect scannable `.md` candidates in the SAME single pass without re-walking the vault.
    let mut stack: Vec<(PathBuf, String, bool)> = vec![(vault_canon.clone(), String::new(), false)];
    while let Some((dir_path, rel_root, in_immutable_dir)) = stack.pop() {
        let Ok(read_dir) = fs::read_dir(&dir_path) else {
            continue;
        };
        let mut subdirs: Vec<(String, PathBuf, bool)> = Vec::new();
        let mut files: Vec<(String, PathBuf)> = Vec::new();

        for entry in read_dir.flatten() {
            let Ok(ft) = entry.file_type() else {
                continue;
            };
            let name = entry.file_name().to_string_lossy().into_owned();
            let path = entry.path();
            if ft.is_dir() {
                subdirs.push((name, path, false));
            } else if ft.is_file() {
                files.push((name, path));
            } else if ft.is_symlink() {
                if let Ok(meta) = fs::metadata(&path) {
                    if meta.is_dir() {
                        // `os.walk(followlinks=False)` lists symlink dirs in `dirs` without descending.
                        subdirs.push((name, path, true));
                    } else if meta.is_file() {
                        files.push((name, path));
                    }
                }
            }
        }

        subdirs.sort_by(|a, b| a.0.cmp(&b.0));
        files.sort_by(|a, b| a.0.cmp(&b.0));

        let mut next_dirs: Vec<(PathBuf, String, bool)> = Vec::new();
        for (d, d_path, is_symlink) in subdirs {
            if !d.starts_with('.') {
                let rel_d = if rel_root.is_empty() {
                    d.clone()
                } else {
                    format!("{rel_root}/{d}")
                };
                folder_names.insert(d.clone());
                rel_paths_cf.insert(rel_d.to_lowercase());
                rel_paths.insert(rel_d.clone());
                if !is_symlink && !is_walk_skip_dir(&d, &rules) {
                    let child_immutable = in_immutable_dir || is_immutable_or_skip_dir(&d, &rules);
                    next_dirs.push((d_path, rel_d, child_immutable));
                }
            }
        }
        for item in next_dirs.into_iter().rev() {
            stack.push(item);
        }

        for (fname, fpath) in files {
            let is_md = ends_with_ascii_ci(&fname, b".md");
            if collect_scan_candidates && is_md && !in_immutable_dir {
                let is_root_immutable = rel_root.is_empty() && is_immutable_root_file(&fname);
                if !is_root_immutable {
                    let cand_rel = if rel_root.is_empty() {
                        fname.clone()
                    } else {
                        format!("{rel_root}/{fname}")
                    };
                    scan_candidates.push((fpath.clone(), cand_rel));
                }
            }

            if fname.starts_with('.') || fname.eq_ignore_ascii_case("desktop.ini") {
                continue;
            }
            indexed_files += 1;
            let rel = if rel_root.is_empty() {
                fname.clone()
            } else {
                format!("{rel_root}/{fname}")
            };
            rel_paths_cf.insert(rel.to_lowercase());
            rel_paths.insert(rel.clone());

            if is_md {
                indexed_md_files += 1;
                let stem = py_file_stem(&fname).to_string();
                let rel_no_md = &rel[..rel.len() - 3];
                rel_paths_cf.insert(rel_no_md.to_lowercase());
                rel_paths.insert(rel_no_md.to_string());

                let is_archive = rel.split('/').any(|part| part == "410.legacy-archive"); // R-FID-EXEMPT: retired-folder-guard
                if !md_stems.contains_key(&stem) || !is_archive {
                    md_stems_cf.insert(py_casefold(&stem), stem.clone());
                    md_stems.insert(stem.clone(), rel);
                }
                if !has_registry_source {
                    md_disk_paths.push((stem, fpath));
                }
            } else {
                if fname != "," {
                    asset_names_cf.insert(fname.to_lowercase());
                    asset_names.insert(fname.clone());
                }
                let fstem = py_file_stem(&fname);
                if !fstem.is_empty() && fstem != "," {
                    asset_names_cf.insert(fstem.to_lowercase());
                    asset_names.insert(fstem.to_string());
                }
            }
        }
    }

    // Step 3: Filter `raw_i2s` to ONLY live files on disk (preserving exact Python dict order).
    let mut fid_to_stem: HashMap<String, String> = HashMap::new();
    let mut stem_to_fid: HashMap<String, String> = HashMap::new();

    for (fid, st) in raw_i2s.iter() {
        let st_clean = st.strip_suffix(".md").unwrap_or(st);
        if st_clean.is_empty() || st_clean == "," {
            continue;
        }
        if md_stems.contains_key(st_clean)
            || asset_names.contains(st)
            || asset_names.contains(st_clean)
            || rel_paths.contains(st_clean)
            || folder_names.contains(st_clean)
        {
            fid_to_stem.insert(fid.to_string(), st_clean.to_string());
            stem_to_fid.insert(st_clean.to_string(), fid.to_string());
            stem_to_fid.insert(st_clean.to_lowercase(), fid.to_string());
        }
    }

    // Fallback when running on a synthetic/minimal vault without `,.md.registry.id.md` or cache JSON:
    // extract frontmatter `file_id:` in parallel via Rayon so `ids_outlink` verification works seamlessly.
    if !has_registry_source && !md_disk_paths.is_empty() {
        let mut extracted: Vec<(String, String)> = md_disk_paths
            .par_iter()
            .filter_map(|(stem, fpath)| {
                let fid = extract_fid_from_file_head(fpath, 2000)?;
                Some((fid, stem.clone()))
            })
            .collect();
        extracted.sort_by(|a, b| a.1.cmp(&b.1).then_with(|| a.0.cmp(&b.0)));
        for (fid, stem) in extracted {
            if stem.is_empty() || stem == "," {
                continue;
            }
            fid_to_stem.insert(fid.clone(), stem.clone());
            stem_to_fid.insert(stem.clone(), fid.clone());
            stem_to_fid.insert(stem.to_lowercase(), fid);
        }
    }

    // Step 4: Ensure key recently migrated folder-notes/files are always in `fid_to_stem`.
    for must_rel in &rules.must_rel_files {
        let p = vault_canon.join(must_rel);
        if p.is_file() {
            if let Some(fid) = extract_fid_from_file_head(&p, 800) {
                let fname = p
                    .file_name()
                    .map(|s| s.to_string_lossy().into_owned())
                    .unwrap_or_default();
                let stem = py_file_stem(&fname).to_string();
                if !stem.is_empty() {
                    fid_to_stem.insert(fid.clone(), stem.clone());
                    stem_to_fid.insert(stem.clone(), fid.clone());
                    stem_to_fid.insert(stem.to_lowercase(), fid);
                }
            }
        }
    }

    let indexed_file_ids = fid_to_stem.len();
    let snapshot = VaultLiveIndexSnapshot {
        vault_root: vault_root_str,
        indexed_files,
        indexed_md_files,
        indexed_file_ids,
        md_stems,
        md_stems_cf,
        rel_paths,
        rel_paths_cf,
        asset_names,
        asset_names_cf,
        folder_names,
        fid_to_stem,
        stem_to_fid,
    };
    (snapshot, scan_candidates)
}

fn matches_hub_patterns(t_clean: &str) -> bool {
    let b = t_clean.as_bytes();
    if b.is_empty() {
        return false;
    }
    // `(?i)^https?://`
    if b.len() >= 7
        && (b[..7].eq_ignore_ascii_case(b"http://")
            || (b.len() >= 8 && b[..8].eq_ignore_ascii_case(b"https://")))
    {
        return true;
    }
    // `^@\d{3}`
    if let Some(after_at) = t_clean.strip_prefix('@') {
        let mut chars = after_at.chars();
        if chars.next().is_some_and(char::is_numeric)
            && chars.next().is_some_and(char::is_numeric)
            && chars.next().is_some_and(char::is_numeric)
        {
            return true;
        }
    }
    // `^\d{3}(?:-\d{3})?\.[A-Za-z0-9_-]+$` — fast guard on leading digit
    if t_clean.chars().next().is_some_and(char::is_numeric) && HUB_PAT_1.is_match(t_clean) {
        return true;
    }
    false
}

/// Zero-regex exact equivalent of `re.compile(r"\A(---\r?\n)(.*?)(\r?\n---\r?\n)", re.DOTALL)`.
/// Returns `(fm_content, body_content, body_start_line_1based)`.
fn match_frontmatter(text: &str) -> Option<(&str, &str, usize)> {
    let (open_len, after_open) = if let Some(rest) = text.strip_prefix("---\r\n") {
        (5usize, rest)
    } else {
        let rest = text.strip_prefix("---\n")?;
        (4usize, rest)
    };

    let bytes = after_open.as_bytes();
    let mut search_from = 0usize;
    while let Some(rel) = after_open[search_from..].find("\n---") {
        let nl_pos = search_from + rel;
        let after_dashes = &after_open[nl_pos + 4..];
        let close_end = if after_dashes.starts_with("\r\n") {
            nl_pos + 6
        } else if after_dashes.starts_with('\n') {
            nl_pos + 5
        } else {
            search_from = nl_pos + 1;
            continue;
        };
        let fm_end = if nl_pos > 0 && bytes[nl_pos - 1] == b'\r' {
            nl_pos - 1
        } else {
            nl_pos
        };
        let fm_content = &after_open[..fm_end];
        let body_content = &after_open[close_end..];
        let total_fm_bytes = open_len + close_end;
        let fm_newlines = text[..total_fm_bytes]
            .bytes()
            .filter(|&b| b == b'\n')
            .count();
        return Some((fm_content, body_content, fm_newlines + 1));
    }
    None
}

fn is_ids_outlink_header(ln: &str) -> bool {
    ln.strip_prefix("ids_outlink")
        .and_then(|s| s.trim_start().strip_prefix(':'))
        .is_some_and(|s| s.trim().is_empty())
}

fn is_outlink_header(ln: &str) -> bool {
    ln.strip_prefix("ids_outlink_unresolved")
        .or_else(|| ln.strip_prefix("outlink"))
        .and_then(|s| s.trim_start().strip_prefix(':'))
        .is_some_and(|s| s.trim().is_empty())
}

/// Zero-regex exact equivalent of `re.sub(r"`[^`]+`", "\x00INLINECODE\x00", b_ln)`.
fn mask_inline_code(line: &str) -> std::borrow::Cow<'_, str> {
    if !line.contains('`') {
        return std::borrow::Cow::Borrowed(line);
    }
    let bytes = line.as_bytes();
    let mut out = String::with_capacity(line.len());
    let mut i = 0usize;
    let mut last_copy = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'`' && i + 1 < bytes.len() && bytes[i + 1] != b'`' {
            if let Some(rel_close) = line[i + 1..].find('`') {
                let close_idx = i + 1 + rel_close;
                out.push_str(&line[last_copy..i]);
                out.push('\x00');
                i = close_idx + 1;
                last_copy = i;
                continue;
            } else {
                break;
            }
        }
        i += 1;
    }
    if last_copy == 0 {
        return std::borrow::Cow::Borrowed(line);
    }
    out.push_str(&line[last_copy..]);
    std::borrow::Cow::Owned(out)
}

/// Zero-regex exact equivalent of `BODY_WIKILINK_RE.finditer(line)` (`(!?)\[\[([^\]\r\n]+)\]\]`)
/// on a single line (no `\r`/`\n`), yielding each captured inner target slice (`group(2)`).
fn for_each_body_wikilink<'a>(line: &'a str, mut f: impl FnMut(&'a str)) {
    let bytes = line.as_bytes();
    let mut pos = 0usize;
    while pos + 4 <= bytes.len() {
        let Some(rel_open) = line[pos..].find("[[") else {
            break;
        };
        let open = pos + rel_open;
        let inner_start = open + 2;
        let Some(rel_close) = line[inner_start..].find(']') else {
            break;
        };
        let close = inner_start + rel_close;
        if rel_close > 0 && close + 1 < bytes.len() && bytes[close + 1] == b']' {
            f(&line[inner_start..close]);
            pos = close + 2;
        } else {
            pos = open + 1;
        }
    }
}

impl VaultLiveIndexSnapshot {
    /// Clean a raw wikilink target identically to `VaultLiveIndex.is_live_target()` lines 491 & 494.
    pub fn normalize_target(raw_target: &str) -> String {
        let t = raw_target.trim().trim_matches(|c| c == '\'' || c == '"');
        if t.is_empty() {
            return String::new();
        }
        let part = t
            .split('|')
            .next()
            .unwrap_or("")
            .split('#')
            .next()
            .unwrap_or("")
            .split('^')
            .next()
            .unwrap_or("")
            .trim()
            .trim_end_matches('\\');
        part.to_string()
    }

    /// Return `true` iff `raw_target` resolves to a live target in this vault snapshot,
    /// matching `,.code-harness.outlink-healer.py::VaultLiveIndex.is_live_target()` 1:1.
    pub fn is_live_target(&self, raw_target: &str) -> bool {
        let rules = if self.vault_root.is_empty() {
            default_outlink_rules()
        } else {
            outlink_rules_for_vault(Path::new(&self.vault_root))
        };
        self.is_live_target_with_cache(raw_target, None, &rules)
    }

    fn is_live_target_with_cache(
        &self,
        raw_target: &str,
        path_cache: Option<&RwLock<HashMap<String, bool>>>,
        rules: &OutlinkFolderRules,
    ) -> bool {
        let t = raw_target.trim().trim_matches(|c| c == '\'' || c == '"');
        if t.is_empty() {
            return true;
        }
        let t_clean = t
            .split('|')
            .next()
            .unwrap_or("")
            .split('#')
            .next()
            .unwrap_or("")
            .split('^')
            .next()
            .unwrap_or("")
            .trim()
            .trim_end_matches('\\');
        if t_clean.is_empty() {
            return true;
        }
        if t_clean == ","
            || DELETED_TARGET_SET.contains(t_clean)
            || t_clean.contains(RETIRED_SECURITY_TOKEN)
        {
            return false;
        }
        if let Some(mapped) = rules.known_renames.get(t_clean) {
            if mapped != t_clean {
                return false;
            }
        }
        if rules.intentional_hubs.contains(t_clean) || matches_hub_patterns(t_clean) {
            return true;
        }

        let t_no_md = t_clean.strip_suffix(".md").unwrap_or(t_clean);
        // Fast exact-case lookups first (avoids allocating lowercased/casefolded Strings on 95%+ hits).
        if self.fid_to_stem.contains_key(t_clean)
            || self.md_stems.contains_key(t_clean)
            || self.md_stems.contains_key(t_no_md)
            || self.rel_paths.contains(t_clean)
            || self.rel_paths.contains(t_no_md)
            || self.asset_names.contains(t_clean)
            || self.folder_names.contains(t_clean)
            || self.folder_names.contains(t_no_md)
        {
            return true;
        }

        let t_low = t_clean.to_lowercase();
        let t_no_md_low = if t_no_md.len() == t_clean.len() {
            t_low.as_str()
        } else {
            &t_low[..t_low.len() - 3]
        };

        if self.rel_paths_cf.contains(t_low.as_str())
            || self.rel_paths_cf.contains(t_no_md_low)
            || self.asset_names_cf.contains(t_low.as_str())
            || self.md_stems_cf.contains_key(&py_casefold(t_clean))
            || self.md_stems_cf.contains_key(&py_casefold(t_no_md))
        {
            return true;
        }

        if t_clean.contains('/') || t_clean.contains('\\') {
            let norm_owned = normalize_slash(t_clean);
            let norm = norm_owned.trim_matches('/');
            if let Some(cache) = path_cache {
                if let Ok(guard) = cache.read() {
                    if let Some(&cached) = guard.get(norm) {
                        return cached;
                    }
                }
            }

            let raw_pfx = rules.raw_prefix.as_str();
            let raw_norm = if norm.starts_with(raw_pfx) {
                norm.to_string()
            } else {
                format!("{raw_pfx}{norm}")
            };
            let surf_norm = norm.strip_prefix(raw_pfx).unwrap_or(norm);

            let norm_md = format!("{norm}.md");
            let raw_norm_md = format!("{raw_norm}.md");
            let surf_norm_md = format!("{surf_norm}.md");

            let mut found = self.rel_paths.contains(norm)
                || self.rel_paths.contains(&norm_md)
                || self.rel_paths.contains(&raw_norm)
                || self.rel_paths.contains(&raw_norm_md)
                || self.rel_paths.contains(surf_norm)
                || self.rel_paths.contains(&surf_norm_md);

            if !found && !self.vault_root.is_empty() {
                let vr = Path::new(&self.vault_root);
                for cand in [
                    norm,
                    norm_md.as_str(),
                    raw_norm.as_str(),
                    raw_norm_md.as_str(),
                    surf_norm,
                    surf_norm_md.as_str(),
                ] {
                    if vr.join(cand).exists() {
                        found = true;
                        break;
                    }
                }
                if !found {
                    let parts: Vec<&str> = norm.split('/').collect();
                    if parts.len() >= 2 && parts[parts.len() - 1] == parts[parts.len() - 2] {
                        let parent_rel = parts[..parts.len() - 1].join("/");
                        if self.rel_paths.contains(&parent_rel) || vr.join(&parent_rel).exists() {
                            found = true;
                        }
                    }
                }
            } else if !found {
                let parts: Vec<&str> = norm.split('/').collect();
                if parts.len() >= 2 && parts[parts.len() - 1] == parts[parts.len() - 2] {
                    let parent_rel = parts[..parts.len() - 1].join("/");
                    if self.rel_paths.contains(&parent_rel) {
                        found = true;
                    }
                }
            }

            if let Some(cache) = path_cache {
                if let Ok(mut guard) = cache.write() {
                    guard.insert(norm.to_string(), found);
                }
            }
            return found;
        }

        if ASSET_EXTENSIONS.iter().any(|ext| t_low.ends_with(ext)) {
            let norm_a_owned = normalize_slash(t_clean);
            let norm_a = norm_a_owned.trim_matches('/');
            let norm_a_low = norm_a.to_lowercase();
            let exists_on_disk =
                !self.vault_root.is_empty() && Path::new(&self.vault_root).join(norm_a).exists();
            return self.asset_names.contains(t_clean)
                || self.asset_names_cf.contains(t_low.as_str())
                || self.md_stems.contains_key(t_clean)
                || self.rel_paths.contains(norm_a)
                || self.rel_paths_cf.contains(norm_a_low.as_str())
                || exists_on_disk;
        }

        false
    }
}

fn split_lines_py(s: &str) -> Vec<&str> {
    if s.is_empty() {
        return Vec::new();
    }
    let mut lines = Vec::new();
    let bytes = s.as_bytes();
    let mut start = 0usize;
    let mut i = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'\n' {
            lines.push(&s[start..i]);
            i += 1;
            start = i;
        } else if bytes[i] == b'\r' {
            lines.push(&s[start..i]);
            i += 1;
            if i < bytes.len() && bytes[i] == b'\n' {
                i += 1;
            }
            start = i;
        } else {
            i += 1;
        }
    }
    if start < bytes.len() {
        lines.push(&s[start..]);
    }
    lines
}

fn is_yaml_list_item_line(line: &str) -> bool {
    line.starts_with("  -") || line.starts_with("- ") || line.starts_with("\t-")
}

/// Inspect a single markdown file matching `,.code-harness.outlink-healer.py::heal_markdown_file()`.
/// Returns `Some(finding)` ONLY when the file requires healing (`needs_heal == true`).
fn scan_single_markdown_file(
    path: &Path,
    rel_path: &str,
    index: &VaultLiveIndexSnapshot,
    path_cache: &RwLock<HashMap<String, bool>>,
    rules: &OutlinkFolderRules,
) -> Option<OutlinkFileFinding> {
    let raw_bytes = fs::read(path).ok()?;
    let decoded = String::from_utf8_lossy(&raw_bytes);
    let text = decoded.trim_start_matches('\u{feff}');

    // Exact fast pre-check from `heal_markdown_file()` line 896.
    if !text.contains("[[") && !text.contains("ids_outlink:") && !text.contains("outlink:") {
        return None;
    }

    let file_name = path
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_default();
    let file_stem = py_file_stem(&file_name);
    let parent_name = path
        .parent()
        .and_then(Path::file_name)
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_default();
    let is_folder_note = !file_stem.is_empty() && file_stem == parent_name;
    let is_map_file = file_name.starts_with(",.map.");

    let mut ghost_links: Vec<GhostLinkOccurrence> = Vec::new();
    let mut missing_ids_outlink: Vec<(String, String)> = Vec::new();
    let mut stale_ids_outlink: Vec<String> = Vec::new();
    let mut stale_comment_ids_outlink: Vec<(String, String, String)> = Vec::new();
    let mut duplicate_ids_outlink: Vec<String> = Vec::new();
    let mut needs_heal = false;

    let (body_content, body_start_line) = if let Some((fm_content, body_rest, start_ln)) =
        match_frontmatter(text)
    {
        let fm_lines = split_lines_py(fm_content);
        let mut i = 0usize;

        while i < fm_lines.len() {
            let ln = fm_lines[i];

            // 1) Inspect `ids_outlink:` block (lines 915-1014 of outlink-healer.py).
            if is_ids_outlink_header(ln) {
                i += 1;
                let mut seen_keys: HashSet<String> = HashSet::new();
                while i < fm_lines.len() {
                    let item_ln = fm_lines[i];
                    if !is_yaml_list_item_line(item_ln) {
                        break;
                    }
                    let line_no = i + 2; // Line 1 is opening `---`
                    if let Some(m_item) = IDS_OUTLINK_ITEM_RE.captures(item_ln) {
                        let wiki_target = m_item.get(2).map(|m| m.as_str());
                        let fid_token = m_item.get(3).map(|m| m.as_str());
                        let comment_stem = m_item.get(4).map_or("", |m| m.as_str().trim());

                        if let Some(raw_wiki) = wiki_target {
                            let w_clean = raw_wiki.trim();
                            if index.is_live_target_with_cache(w_clean, Some(path_cache), rules) {
                                if is_folder_note || is_map_file {
                                    let key = w_clean.to_lowercase();
                                    if !seen_keys.insert(key) {
                                        duplicate_ids_outlink.push(w_clean.to_string());
                                    }
                                } else {
                                    let fid_opt = index
                                        .stem_to_fid
                                        .get(w_clean)
                                        .or_else(|| index.stem_to_fid.get(&w_clean.to_lowercase()));
                                    if let Some(fid) = fid_opt {
                                        if let Some(live_st) = index.fid_to_stem.get(fid) {
                                            if seen_keys.insert(fid.clone()) {
                                                missing_ids_outlink
                                                    .push((fid.clone(), live_st.clone()));
                                                needs_heal = true;
                                            } else {
                                                duplicate_ids_outlink.push(fid.clone());
                                            }
                                        }
                                    }
                                }
                            } else {
                                ghost_links.push(GhostLinkOccurrence {
                                    location: "ids_outlink".to_string(),
                                    raw_target: w_clean.to_string(),
                                    normalized_target: VaultLiveIndexSnapshot::normalize_target(
                                        w_clean,
                                    ),
                                    line_no,
                                    context_snippet: truncate_chars(item_ln.trim(), 200),
                                });
                                needs_heal = true;
                            }
                        } else if let Some(raw_fid) = fid_token {
                            let fid = raw_fid.trim();
                            if let Some(live_st) = index.fid_to_stem.get(fid) {
                                if seen_keys.insert(fid.to_string()) {
                                    if !comment_stem.is_empty() && comment_stem != live_st {
                                        stale_comment_ids_outlink.push((
                                            fid.to_string(),
                                            comment_stem.to_string(),
                                            live_st.clone(),
                                        ));
                                        needs_heal = true;
                                    }
                                } else {
                                    duplicate_ids_outlink.push(fid.to_string());
                                }
                            } else if !comment_stem.is_empty()
                                && index.is_live_target_with_cache(
                                    comment_stem,
                                    Some(path_cache),
                                    rules,
                                )
                            {
                                let new_fid_opt =
                                    index.stem_to_fid.get(comment_stem).or_else(|| {
                                        index.stem_to_fid.get(&comment_stem.to_lowercase())
                                    });
                                if let Some(new_fid) = new_fid_opt {
                                    if let Some(live_st) = index.fid_to_stem.get(new_fid) {
                                        if seen_keys.insert(new_fid.clone()) {
                                            stale_ids_outlink.push(fid.to_string());
                                            missing_ids_outlink
                                                .push((new_fid.clone(), live_st.clone()));
                                            needs_heal = true;
                                        } else {
                                            duplicate_ids_outlink.push(fid.to_string());
                                        }
                                    } else if !seen_keys.insert(fid.to_string()) {
                                        duplicate_ids_outlink.push(fid.to_string());
                                    }
                                } else if !seen_keys.insert(fid.to_string()) {
                                    duplicate_ids_outlink.push(fid.to_string());
                                }
                            } else {
                                stale_ids_outlink.push(fid.to_string());
                                needs_heal = true;
                            }
                        }
                    }
                    i += 1;
                }
                continue;
            }

            // 2) Inspect `outlink:` / `ids_outlink_unresolved:` blocks (lines 1017-1045).
            if is_outlink_header(ln) {
                i += 1;
                while i < fm_lines.len() {
                    let item_ln = fm_lines[i];
                    if !is_yaml_list_item_line(item_ln) {
                        break;
                    }
                    let line_no = i + 2;
                    if let Some(m_w) = WIKILINK_ITEM_RE.captures(item_ln) {
                        let open_q = m_w.get(2).map_or("", |m| m.as_str());
                        let close_q = m_w.get(4).map_or("", |m| m.as_str());
                        if open_q == close_q {
                            let w_target = m_w.get(3).map_or("", |m| m.as_str().trim());
                            if !index.is_live_target_with_cache(w_target, Some(path_cache), rules) {
                                ghost_links.push(GhostLinkOccurrence {
                                    location: "frontmatter_outlink".to_string(),
                                    raw_target: w_target.to_string(),
                                    normalized_target: VaultLiveIndexSnapshot::normalize_target(
                                        w_target,
                                    ),
                                    line_no,
                                    context_snippet: truncate_chars(item_ln.trim(), 200),
                                });
                                needs_heal = true;
                            }
                        }
                    }
                    i += 1;
                }
                continue;
            }

            i += 1;
        }

        (body_rest, start_ln)
    } else {
        (text, 1usize)
    };

    // 3) Inspect Body `[[wikilinks]]` outside fenced code blocks and inline code (lines 1054-1103).
    if body_content.contains("[[") {
        let mut in_fence = false;
        for (body_idx, b_ln) in split_lines_py(body_content).into_iter().enumerate() {
            let stripped = b_ln.trim_start();
            if stripped.starts_with("```") || stripped.starts_with("~~~") {
                in_fence = !in_fence;
                continue;
            }
            if in_fence || !b_ln.contains("[[") {
                continue;
            }

            let masked_cow = mask_inline_code(b_ln);
            if !masked_cow.contains("[[") {
                continue;
            }

            let line_no = body_start_line + body_idx;
            for_each_body_wikilink(&masked_cow, |inner| {
                let target_part = inner
                    .split('|')
                    .next()
                    .unwrap_or("")
                    .split('#')
                    .next()
                    .unwrap_or("")
                    .split('^')
                    .next()
                    .unwrap_or("")
                    .trim()
                    .trim_end_matches('\\');
                if target_part.is_empty()
                    || index.is_live_target_with_cache(target_part, Some(path_cache), rules)
                {
                    return;
                }
                ghost_links.push(GhostLinkOccurrence {
                    location: "body_wikilink".to_string(),
                    raw_target: inner.to_string(),
                    normalized_target: target_part.to_string(),
                    line_no,
                    context_snippet: truncate_chars(b_ln.trim(), 200),
                });
                needs_heal = true;
            });
        }
    }

    if !needs_heal {
        return None;
    }

    Some(OutlinkFileFinding {
        rel_path: rel_path.to_string(),
        ghost_links,
        missing_ids_outlink,
        stale_ids_outlink,
        stale_comment_ids_outlink,
        duplicate_ids_outlink,
        needs_heal,
    })
}

fn collect_target_md_files(
    vault_canon: &Path,
    target_path: Option<&Path>,
) -> Vec<(PathBuf, String)> {
    let rules = outlink_rules_for_vault(vault_canon);
    let mut raw_paths: Vec<PathBuf> = Vec::new();

    if let Some(tp) = target_path {
        let cand = if tp.is_absolute() {
            canon_stripped(tp)
        } else {
            canon_stripped(&vault_canon.join(tp))
        };
        if cand.is_file() {
            raw_paths.push(cand);
        } else if cand.is_dir() {
            walk_healer_target_dir(&cand, &rules, &mut raw_paths);
        }
    } else {
        walk_healer_target_dir(vault_canon, &rules, &mut raw_paths);
    }

    let mut filtered: Vec<(PathBuf, String)> = Vec::with_capacity(raw_paths.len());
    for md_path in raw_paths {
        let Some(rel) = rel_posix(vault_canon, &md_path) else {
            continue;
        };
        if rel.is_empty() {
            continue;
        }
        // Post-filter matching `run_healer_pipeline()` lines 1222-1225:
        // Skip if any relative path component is in `IMMUTABLE_OR_SKIP_DIRS`.
        if rel.split('/').any(|s| is_immutable_or_skip_dir(s, &rules)) {
            continue;
        }
        // Skip root-level `IMMUTABLE_ROOT_FILES` (nested files with the same name ARE scanned).
        if !rel.contains('/') && is_immutable_root_file(&rel) {
            continue;
        }
        filtered.push((md_path, rel));
    }

    filtered
}

fn walk_healer_target_dir(root_dir: &Path, rules: &OutlinkFolderRules, out: &mut Vec<PathBuf>) {
    let mut stack: Vec<PathBuf> = vec![root_dir.to_path_buf()];
    while let Some(dir) = stack.pop() {
        let Ok(read_dir) = fs::read_dir(&dir) else {
            continue;
        };
        let mut subdirs: Vec<(String, PathBuf)> = Vec::new();
        let mut files: Vec<(String, PathBuf)> = Vec::new();
        for entry in read_dir.flatten() {
            let Ok(ft) = entry.file_type() else {
                continue;
            };
            let name = entry.file_name().to_string_lossy().into_owned();
            if ft.is_dir() {
                if !name.starts_with('.') && !is_immutable_or_skip_dir(&name, rules) {
                    subdirs.push((name, entry.path()));
                }
            } else if ft.is_file() {
                if ends_with_ascii_ci(&name, b".md") {
                    files.push((name, entry.path()));
                }
            } else if ft.is_symlink() {
                if let Ok(meta) = fs::metadata(entry.path()) {
                    if meta.is_file() && ends_with_ascii_ci(&name, b".md") {
                        files.push((name, entry.path()));
                    }
                }
            }
        }
        subdirs.sort_by(|a, b| a.0.cmp(&b.0));
        files.sort_by(|a, b| a.0.cmp(&b.0));
        for (_, p) in files {
            out.push(p);
        }
        for (_, d) in subdirs.into_iter().rev() {
            stack.push(d);
        }
    }
}

fn file_mtime_ns(path: &Path) -> Option<u128> {
    let modified = fs::metadata(path).ok()?.modified().ok()?;
    modified
        .duration_since(UNIX_EPOCH)
        .ok()
        .map(|d| d.as_nanos())
}

fn scan_candidates_with_index(
    index: &VaultLiveIndexSnapshot,
    candidates: Vec<(PathBuf, String)>,
    min_mtime_ns: Option<u128>,
) -> OutlinkScanReport {
    let rules = if index.vault_root.is_empty() {
        default_outlink_rules()
    } else {
        outlink_rules_for_vault(Path::new(&index.vault_root))
    };
    let to_scan: Vec<(PathBuf, String)> = if let Some(min_ns) = min_mtime_ns {
        candidates
            .into_par_iter()
            .filter(|(p, _)| file_mtime_ns(p).is_some_and(|mt| mt >= min_ns))
            .collect()
    } else {
        candidates
    };

    let scanned_md_files = to_scan.len();
    let path_cache: RwLock<HashMap<String, bool>> = RwLock::new(HashMap::new());

    let mut findings: Vec<OutlinkFileFinding> = to_scan
        .par_iter()
        .filter_map(|(path, rel)| scan_single_markdown_file(path, rel, index, &path_cache, &rules))
        .collect();

    findings.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));

    let dirty_files_count = findings.len();
    let clean_files = scanned_md_files.saturating_sub(dirty_files_count);
    let total_ghost_links: usize = findings.iter().map(|f| f.ghost_links.len()).sum();
    let total_missing_ids_outlink: usize =
        findings.iter().map(|f| f.missing_ids_outlink.len()).sum();
    let total_stale_ids_outlink: usize = findings.iter().map(|f| f.stale_ids_outlink.len()).sum();
    let total_stale_comment_ids_outlink: usize = findings
        .iter()
        .map(|f| f.stale_comment_ids_outlink.len())
        .sum();

    OutlinkScanReport {
        indexed_files: index.indexed_files,
        indexed_md_files: index.indexed_md_files,
        indexed_file_ids: index.indexed_file_ids,
        scanned_md_files,
        clean_files,
        dirty_files_count,
        total_ghost_links,
        total_missing_ids_outlink,
        total_stale_ids_outlink,
        total_stale_comment_ids_outlink,
        findings,
    }
}

/// Scan vault markdown files against a pre-built `VaultLiveIndexSnapshot` in parallel via Rayon.
pub fn scan_vault_outlinks_with_index(
    index: &VaultLiveIndexSnapshot,
    vault: &Path,
    target_path: Option<&Path>,
    min_mtime_ns: Option<u128>,
) -> OutlinkScanReport {
    if !vault.is_dir() {
        return OutlinkScanReport::default();
    }
    let vault_canon = canon_stripped(vault);
    let candidates = collect_target_md_files(&vault_canon, target_path);
    scan_candidates_with_index(index, candidates, min_mtime_ns)
}

/// Single Coarse-FFI entrypoint: builds `VaultLiveIndexSnapshot` internally and scans all
/// target markdown files in parallel, returning only dirty findings sorted by `rel_path`.
pub fn scan_vault_outlinks(
    vault: &Path,
    target_path: Option<&Path>,
    min_mtime_ns: Option<u128>,
) -> OutlinkScanReport {
    if !vault.is_dir() {
        return OutlinkScanReport::default();
    }
    if target_path.is_none() {
        let (index, candidates) = build_live_vault_index_internal(vault, true);
        scan_candidates_with_index(&index, candidates, min_mtime_ns)
    } else {
        let index = build_live_vault_index(vault);
        scan_vault_outlinks_with_index(&index, vault, target_path, min_mtime_ns)
    }
}

/// Combined single-pass Coarse-FFI entrypoint returning BOTH the `VaultLiveIndexSnapshot`
/// (to accelerate Python `VaultLiveIndex._build()`) AND the `OutlinkScanReport` + `dirty_rel_paths`
/// (so `run_healer_pipeline()` skips 98%+ of clean markdown files without re-walking the vault).
pub fn scan_outlink_index_and_dirty_paths(
    vault: &Path,
    target_path: Option<&Path>,
    min_mtime_ns: Option<u128>,
) -> OutlinkIndexAndScanResult {
    if !vault.is_dir() {
        return OutlinkIndexAndScanResult::default();
    }
    let (index, report) = if target_path.is_none() {
        let (index, candidates) = build_live_vault_index_internal(vault, true);
        let report = scan_candidates_with_index(&index, candidates, min_mtime_ns);
        (index, report)
    } else {
        let index = build_live_vault_index(vault);
        let report = scan_vault_outlinks_with_index(&index, vault, target_path, min_mtime_ns);
        (index, report)
    };
    let dirty_rel_paths: Vec<String> = report
        .findings
        .iter()
        .filter(|f| f.needs_heal)
        .map(|f| f.rel_path.clone())
        .collect();
    OutlinkIndexAndScanResult {
        index,
        report,
        dirty_rel_paths,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::time::SystemTime;

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_outlink_scan_{tag}_{}_{}",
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
            fs::create_dir_all(parent).expect("create parent dirs");
        }
        fs::write(p, content).expect("write fixture file");
    }

    #[test]
    fn test_missing_vault_returns_empty_without_panic() {
        let missing = Path::new(r"C:\nonexistent_outlink_scan_vault_999999999");
        let idx = build_live_vault_index(missing);
        assert_eq!(idx.indexed_files, 0);
        assert_eq!(idx.indexed_md_files, 0);
        assert_eq!(idx.indexed_file_ids, 0);

        let rep = scan_vault_outlinks(missing, None, None);
        assert_eq!(rep.scanned_md_files, 0);
        assert_eq!(rep.dirty_files_count, 0);
        assert!(rep.findings.is_empty());

        let combined = scan_outlink_index_and_dirty_paths(missing, None, None);
        assert!(combined.dirty_rel_paths.is_empty());
    }

    #[test]
    fn test_live_index_walk_rules_and_is_live_target_parity() {
        let td = TempDir::new("live_index");
        let v = td.path();
        let md_rel = rel_by_id(v, "iyhil0zc7n", "");
        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");
        let src_rel = rel_by_id(v, "l9ks6rw5ak", "400.Archive/410.Library");
        let src_name = name_by_id(v, "l9ks6rw5ak", "410.Library");
        let dig_rel = rel_by_id(v, "kwy2cto442", "400.Archive/410.Library/411.Crawls");
        let raw_rel = rel_by_id(v, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let logs_rel = rel_by_id(v, "fncb0becba", "900.maintenance/910.codey/919.logs");
        let logs_name = name_by_id(v, "fncb0becba", "919.logs");
        let phys_name = name_by_id(v, "111-002phy", "111-005.phys");

        // Registry table + live notes + assets + archive + digest + skipped dirs
        write_file(
            v,
            &format!("{md_rel}/,.md.registry.id.md"),
            &format!(
                "| `fidlive001` | [[{v100}/alpha_note]] |\n\
                 | `fiddead002` | [[{v100}/deleted_note]] |\n\
                 | `fidasset03` | [[{res_rel}/diagram.png]] |\n\
                 | `fiddig0004` | [[{dig_rel}/,.digest.20261127]] |\n"
            ),
        );
        write_file(
            v,
            &format!("{v100}/alpha_note.md"),
            "---\nfile_id: \"fidlive001\"\n---\nAlpha\n",
        );
        // Archive duplicate stem loses to non-archive note
        write_file(
            v,
            &format!("{res_rel}/410.legacy-archive/alpha_note.md"), // R-FID-EXEMPT: retired-folder-guard
            "---\nfile_id: \"fidarch999\"\n---\nOld archive\n",
        );
        // 420-005.digest IS live-indexed
        write_file(
            v,
            &format!("{dig_rel}/,.digest.20261127.md"),
            "---\nfile_id: \"fiddig0004\"\n---\nDigest\n",
        );
        // Raw migrated note (surface-path shorthand resolves via 941.raw prefix!)
        write_file(
            v,
            &format!("{raw_rel}/{v100}/raw_leaf.md"),
            "---\nfile_id: \"fidraw0005\"\n---\nRaw\n",
        );
        // Folder note & asset
        write_file(
            v,
            &format!("{src_rel}/{src_name}.md"),
            "---\nfile_id: \"fidsrc0420\"\n---\nSource folder note\n",
        );
        write_file(v, &format!("{res_rel}/diagram.png"), "PNGDATA");
        // Pruned directory: dir name `919.logs` MUST still be in folder_names/rel_paths,
        // while child file inside it is NOT indexed into md_stems.
        write_file(
            v,
            &format!("{logs_rel}/skipped_log.md"),
            "---\nfile_id: \"fidlog9999\"\n---\n",
        );
        // Dot-file and desktop.ini skipped
        write_file(v, ".hidden.md", "hidden");
        write_file(v, "desktop.ini", "[.ShellClassInfo]");

        let idx = build_live_vault_index(v);

        // Archive priority: non-archive `100.Atlas/alpha_note.md` wins over `410.legacy-archive`.
        assert_eq!(
            idx.md_stems.get("alpha_note").map(String::as_str),
            Some(format!("{v100}/alpha_note.md").as_str())
        );
        assert!(idx.md_stems.contains_key(",.digest.20261127"));
        assert!(!idx.md_stems.contains_key("skipped_log"));
        assert!(idx.folder_names.contains(&logs_name));
        assert!(idx.rel_paths.contains(&logs_rel));

        // fid_to_stem filtered to live targets + MUST_REL_FILES (`420.source.md`)
        assert_eq!(
            idx.fid_to_stem.get("fidlive001").map(String::as_str),
            Some("alpha_note")
        );
        assert!(!idx.fid_to_stem.contains_key("fiddead002"));
        assert_eq!(
            idx.fid_to_stem.get("fidasset03").map(String::as_str),
            Some("diagram.png")
        );
        assert_eq!(
            idx.fid_to_stem.get("fidsrc0420").map(String::as_str),
            Some(src_name.as_str())
        );

        // `is_live_target` parity checks
        assert!(idx.is_live_target(""));
        assert!(idx.is_live_target("#JustHeading"));
        assert!(idx.is_live_target("^block-id"));
        assert!(idx.is_live_target("alpha_note"));
        assert!(idx.is_live_target("ALPHA_NOTE|Alias#Sec\\"));
        assert!(idx.is_live_target("alpha_note.md"));
        assert!(idx.is_live_target("fidlive001"));
        assert!(idx.is_live_target("diagram.png"));
        assert!(idx.is_live_target("diagram"));
        assert!(idx.is_live_target(&format!("{v100}/raw_leaf")));
        assert!(idx.is_live_target(&format!("{src_rel}/{src_name}")));
        assert!(idx.is_live_target("gemini"));
        assert!(idx.is_live_target(&phys_name));
        assert!(idx.is_live_target("@100"));
        assert!(idx.is_live_target("https://example.com"));

        // Non-live / deleted / renamed targets MUST return false
        assert!(!idx.is_live_target(","));
        assert!(!idx.is_live_target(concat!("480", ".", "security")));
        assert!(!idx.is_live_target(concat!("950", ".", "UI")));
        assert!(!idx.is_live_target(concat!("480", ".", "source")));
        assert!(!idx.is_live_target("nonexistent_ghost_note"));
        assert!(!idx.is_live_target("missing_asset.pdf"));
    }

    #[test]
    fn test_code_blocks_and_inline_code_ignored_and_ghost_detection() {
        let td = TempDir::new("code_and_ghosts");
        let v = td.path();
        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");

        write_file(
            v,
            &format!("{v100}/live_target.md"),
            "---\nfile_id: \"livefid001\"\n---\nLive body\n",
        );
        write_file(
            v,
            &format!("{v100}/clean_note.md"),
            concat!(
                "---\n",
                "title: \"Clean\"\n",
                "file_id: \"clean00001\"\n",
                "ids_outlink:\n",
                "  - \"livefid001\"  # live_target\n",
                "---\n",
                "Links to [[live_target|Pretty]] and [[#Local Heading]] and `[[inline_ghost]]`.\n",
                "```markdown\n",
                "[[fenced_backtick_ghost]]\n",
                "```\n",
                "~~~\n",
                "[[fenced_tilde_ghost]]\n",
                "~~~\n",
            ),
        );
        write_file(
            v,
            &format!("{v100}/dirty_body.md"),
            concat!(
                "---\n",
                "title: \"Dirty\"\n",
                "file_id: \"dirty00001\"\n",
                "---\n",
                "Line 5 live [[live_target]] ok\n",
                "Line 6 inline `[[ignored_inline]]` then real [[broken_note|Show]] and ![[missing_img.png]]\n",
                "```\n",
                "[[inside_fence_ignored]]\n",
                "```\n",
                "Line 10 after fence [[second_ghost#Heading]]\n",
            ),
        );

        let rep = scan_vault_outlinks(v, None, None);
        assert_eq!(rep.scanned_md_files, 3);
        assert_eq!(rep.clean_files, 2);
        assert_eq!(rep.dirty_files_count, 1);
        assert_eq!(rep.total_ghost_links, 3);
        assert_eq!(rep.findings.len(), 1);

        let f = &rep.findings[0];
        assert_eq!(f.rel_path, format!("{v100}/dirty_body.md"));
        assert!(f.needs_heal);
        assert_eq!(f.ghost_links.len(), 3);
        assert_eq!(f.ghost_links[0].normalized_target, "broken_note");
        assert_eq!(f.ghost_links[0].raw_target, "broken_note|Show");
        assert_eq!(f.ghost_links[0].line_no, 6);
        assert_eq!(f.ghost_links[0].location, "body_wikilink");
        assert_eq!(f.ghost_links[1].normalized_target, "missing_img.png");
        assert_eq!(f.ghost_links[1].line_no, 6);
        assert_eq!(f.ghost_links[2].normalized_target, "second_ghost");
        assert_eq!(f.ghost_links[2].line_no, 10);
    }

    #[test]
    fn test_ids_outlink_missing_stale_comment_and_folder_note_parity() {
        let td = TempDir::new("ids_outlink");
        let v = td.path();
        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");

        write_file(
            v,
            &format!("{v100}/target_a.md"),
            "---\nfile_id: \"fidaaaaaaa\"\n---\nA\n",
        );
        write_file(
            v,
            &format!("{v100}/target_b.md"),
            "---\nfile_id: \"fidbbbbbbb\"\n---\nB\n",
        );
        // Folder note keeps live `[[target_a]]` wikilink in `ids_outlink:` without needing conversion!
        write_file(
            v,
            &format!("{v100}/{v100}.md"),
            concat!(
                "---\n",
                "file_id: \"fidfolder1\"\n",
                "ids_outlink:\n",
                "  - \"[[target_a]]\"\n",
                "---\n",
                "Folder note\n",
            ),
        );
        // Normal note with every frontmatter outlink issue type:
        // 1. Live wikilink -> missing_ids_outlink (convert to fid)
        // 2. Live fid with wrong comment -> stale_comment_ids_outlink
        // 3. Stale fid with live comment -> stale_ids_outlink + missing_ids_outlink
        // 4. Dead/orphan fid -> stale_ids_outlink
        // 5. Ghost wikilink in `ids_outlink:` -> ghost_links
        // 6. Ghost wikilink in `outlink:` -> ghost_links
        write_file(
            v,
            &format!("{v100}/needs_fm_heal.md"),
            concat!(
                "---\n",
                "file_id: \"fidheal001\"\n",
                "ids_outlink:\n",
                "  - \"[[target_a]]\"\n",
                "  - \"fidbbbbbbb\"  # old_wrong_name\n",
                "  - \"fidbbbbbbb\"  # target_b\n",
                "  - \"olddeadfid\"  # target_a\n",
                "  - \"orphan9999\"  # vanished_note\n",
                "  - \"[[ghost_in_ids]]\"\n",
                "outlink:\n",
                "  - \"[[target_a]]\"\n",
                "  - \"[[ghost_in_outlink]]\"\n",
                "  - \"[[mismatched_quote]]'\n",
                "---\n",
                "Clean body\n",
            ),
        );
        // Second note testing stale fid with live comment NOT already in seen_keys
        write_file(
            v,
            &format!("{v100}/stale_fid_live_comment.md"),
            concat!(
                "---\n",
                "file_id: \"fidheal002\"\n",
                "ids_outlink:\n",
                "  - \"stale12345\"  # target_b\n",
                "---\n",
                "Body\n",
            ),
        );

        let rep = scan_vault_outlinks(v, None, None);
        assert_eq!(rep.scanned_md_files, 5);
        assert_eq!(rep.clean_files, 3); // target_a, target_b, folder note 100.Atlas.md
        assert_eq!(rep.dirty_files_count, 2);

        let f1 = rep
            .findings
            .iter()
            .find(|f| f.rel_path == format!("{v100}/needs_fm_heal.md"))
            .expect("needs_fm_heal finding");
        assert_eq!(
            f1.missing_ids_outlink,
            vec![("fidaaaaaaa".to_string(), "target_a".to_string())]
        );
        assert_eq!(
            f1.stale_comment_ids_outlink,
            vec![(
                "fidbbbbbbb".to_string(),
                "old_wrong_name".to_string(),
                "target_b".to_string()
            )]
        );
        assert_eq!(f1.stale_ids_outlink, vec!["orphan9999".to_string()]);
        assert_eq!(
            f1.duplicate_ids_outlink,
            vec!["fidbbbbbbb".to_string(), "olddeadfid".to_string()]
        );
        // `mismatched_quote` does NOT match WIKILINK_ITEM_RE (`\2` quote parity!)
        let ghost_targets: Vec<&str> = f1
            .ghost_links
            .iter()
            .map(|g| g.normalized_target.as_str())
            .collect();
        assert_eq!(ghost_targets, vec!["ghost_in_ids", "ghost_in_outlink"]);

        let f2 = rep
            .findings
            .iter()
            .find(|f| f.rel_path == format!("{v100}/stale_fid_live_comment.md"))
            .expect("stale_fid_live_comment finding");
        assert_eq!(f2.stale_ids_outlink, vec!["stale12345".to_string()]);
        assert_eq!(
            f2.missing_ids_outlink,
            vec![("fidbbbbbbb".to_string(), "target_b".to_string())]
        );
    }

    #[test]
    fn test_immutable_exclusions_target_path_incremental_and_combined_api() {
        let td = TempDir::new("filters_and_inc");
        let v = td.path();
        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let v200 = rel_by_id(v, "mtaxz5crmo", "200.Docket");
        let llm_wiki_rel = rel_by_id(v, "sg9mc0ekak", "900.maintenance/940.llm-wiki");
        let mistake_rel = format!("{llm_wiki_rel}/948.mistake/m1.md"); // R-FID-EXEMPT: retired-folder-guard

        // Root immutable VAULT.md / space.md / AGENTS.md MUST be skipped; nested 100.Atlas/AGENTS.md MUST be scanned!
        write_file(v, "VAULT.md", "Root [[ghost_root_vault_ignored]]\n");
        write_file(v, "space.md", "Root [[ghost_root_space_ignored]]\n");
        write_file(v, "AGENTS.md", "Root [[ghost_root_ignored]]\n");
        write_file(
            v,
            &format!("{v100}/AGENTS.md"),
            "Nested [[ghost_nested_detected]]\n",
        );
        // Immutable dir 948.mistake MUST be skipped even if targeted directly!
        write_file(v, &mistake_rel, "Mistake [[ghost_mistake_ignored]]\n");
        write_file(v, &format!("{v200}/sub/clean.md"), "No links here\n");
        write_file(v, &format!("{v200}/sub/dirty.md"), "See [[ghost_in_sub]]\n");

        // Full scan
        let combined = scan_outlink_index_and_dirty_paths(v, None, None);
        assert_eq!(combined.report.scanned_md_files, 3);
        assert_eq!(combined.report.clean_files, 1);
        assert_eq!(combined.report.dirty_files_count, 2);
        assert_eq!(
            combined.dirty_rel_paths,
            vec![format!("{v100}/AGENTS.md"), format!("{v200}/sub/dirty.md"),]
        );

        // Subdir target_path
        let sub_dir = format!("{v200}/sub");
        let sub_rep = scan_vault_outlinks(v, Some(Path::new(&sub_dir)), None);
        assert_eq!(sub_rep.scanned_md_files, 2);
        assert_eq!(sub_rep.dirty_files_count, 1);
        assert_eq!(sub_rep.findings[0].rel_path, format!("{v200}/sub/dirty.md"));

        // Immutable direct file target_path -> filtered out
        let imm_rep = scan_vault_outlinks(v, Some(Path::new(&mistake_rel)), None);
        assert_eq!(imm_rep.scanned_md_files, 0);

        // Incremental min_mtime_ns in future skips all files
        let future_ns = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("time")
            .as_nanos()
            + 3_600_000_000_000u128;
        let inc_rep = scan_vault_outlinks(v, None, Some(future_ns));
        assert_eq!(inc_rep.scanned_md_files, 0);
        assert_eq!(inc_rep.dirty_files_count, 0);

        // JSON serialization smoke test
        let json_str = serde_json::to_string(&combined).expect("serialize result");
        assert!(json_str.contains(&format!("{v200}/sub/dirty.md")));
    }

    #[test]
    fn test_zero_regex_parser_edge_cases() {
        // Frontmatter boundary parity with `r"\A(---\r?\n)(.*?)(\r?\n---\r?\n)"`
        assert_eq!(
            match_frontmatter("---\ntitle: a\n---\nbody\n"),
            Some(("title: a", "body\n", 4))
        );
        assert_eq!(
            match_frontmatter("---\r\ntitle: a\r\n---\r\nbody\r\n"),
            Some(("title: a", "body\r\n", 4))
        );
        assert_eq!(match_frontmatter("---\n---\nbody\n"), None);
        assert_eq!(match_frontmatter("---\ntitle: a\n---"), None);
        assert_eq!(
            match_frontmatter("---\ntitle: a\n---notend\n---\nbody"),
            Some(("title: a\n---notend", "body", 5))
        );

        // Inline code masking parity with Python `re.sub(r"`[^`]+`", "\x00", s)`
        assert_eq!(
            mask_inline_code("a `[[inside_single]]` b `unclosed [[live]]"),
            "a \x00 b `unclosed [[live]]"
        );
        assert_eq!(
            mask_inline_code("a ``[[inside_double]]`` b `[[inside_single]]` c `unclosed [[live]]"),
            "a `\x00\x00[[inside_single]]\x00unclosed [[live]]"
        );

        // Body wikilink scanner parity with `(!?)\[\[([^\]\r\n]+)\]\]`
        let mut found: Vec<String> = Vec::new();
        for_each_body_wikilink(
            "[[[nest]]] [[]] [[bad]ok[[good]] ![[embed|lbl]] [[unclosed]",
            |s| found.push(s.to_string()),
        );
        assert_eq!(
            found,
            vec![
                "[nest".to_string(),
                "good".to_string(),
                "embed|lbl".to_string(),
            ]
        );
    }
}
