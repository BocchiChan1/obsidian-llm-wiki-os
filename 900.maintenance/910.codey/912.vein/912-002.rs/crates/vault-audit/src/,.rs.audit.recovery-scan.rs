use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use vault_core::folder_id::{dir_by_id, name_by_id, rel_by_id};
use vault_core::{normalize_slash, strip_win_verbatim};
use walkdir::WalkDir;

/// Static `BOUNDED_SKIP_DIRS` from `,.code-harness.recovery-harness.py` (live dirs resolved via `folder_id::name_by_id`).
pub const BOUNDED_SKIP_DIRS: &[&str] = &[
    ".git",
    ".trash",
    "node_modules",
    "__pycache__",
    ".smart-env",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "vendor",
    ".pytest_cache",
    ".ruff_cache",
];

/// Exact `RAW_ASSET_STUB_EXTS` from `,.code-harness.recovery-harness.py`.
pub const RAW_ASSET_STUB_EXTS: &[&str] = &[
    ".pdf", ".pptx", ".docx", ".hwpx", ".doc", ".dwg", ".dxf", ".jpg", ".jpeg", ".png", ".webp",
    ".gif", ".svg", ".bmp", ".ico", ".py", ".txt", ".html", ".ipynb", ".log", ".json", ".bak",
    ".csv", ".xlsx", ".zip", ".m4a", ".wav", ".stl", ".hwp",
];

/// Freedraw-PDF annotation checkpoint directory relative to vault root.
pub const FREEDRAW_CHECKPOINT_REL_DIR: &str =
    ".obsidian/plugins/freedraw-pdf/annotation-checkpoints";

fn resolved_raw_rel(vault: &Path) -> String {
    rel_by_id(vault, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw")
}

fn resolved_surface_domains(vault: &Path) -> [String; 5] {
    [
        rel_by_id(vault, "7axvmt6wzn", "000.Inbox"),
        rel_by_id(vault, "dttqnjmvhe", "100.Atlas"),
        rel_by_id(vault, "mtaxz5crmo", "200.Docket"),
        rel_by_id(vault, "sybellfmak", "300.Field"),
        rel_by_id(vault, "ibfhlxj8se", "400.Archive"),
    ]
}

fn resolved_bounded_skip_set(vault: &Path) -> HashSet<String> {
    let mut set: HashSet<String> = BOUNDED_SKIP_DIRS.iter().map(|s| (*s).to_string()).collect();
    set.insert(name_by_id(vault, "8rhnifpzxq", "914.data"));
    set
}

static RAW_ASSET_STUB_EXT_SET: Lazy<HashSet<&'static str>> =
    Lazy::new(|| RAW_ASSET_STUB_EXTS.iter().copied().collect());

static AND_HEADER_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"^\s*and:\s*$").expect("valid and header regex"));

/// Exact `_FOLDED_BASE_FILTER_RE` from `,.code-harness.recovery-harness.py` line 605.
static FOLDED_BASE_FILTER_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"^(\s*)-\s+([^\n]+?)\s+-\s+((?:status|archived|file\.|tag)[^\n]+)$")
        .expect("valid folded base filter regex")
});

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MissingRawStubItem {
    pub stub_rel: String,
    pub expected_surface_rel: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MisroutedRawBinaryItem {
    pub raw_rel: String,
    pub expected_surface_rel: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct OrphanPdfAnnotItem {
    pub annot_rel: String,
    pub expected_surface_rel: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RecoverySurfaceAuditReport {
    pub missing_from_raw_stubs: Vec<MissingRawStubItem>,
    pub misrouted_raw_binaries: Vec<MisroutedRawBinaryItem>,
    pub orphan_pdf_annots: Vec<OrphanPdfAnnotItem>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct PdfAnnotScanReport {
    pub relocated_from_raw_rels: Vec<String>,
    pub dirty_sidecar_rels: Vec<String>,
    pub dirty_checkpoint_rels: Vec<String>,
    pub canonical_by_pdf_name: HashMap<String, String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct BaseRepairScanReport {
    pub scanned_bases: usize,
    pub dirty_base_rels: Vec<String>,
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

fn suffix_lower(filename: &str) -> Option<String> {
    Path::new(filename)
        .extension()
        .and_then(|e| e.to_str())
        .filter(|e| !e.is_empty())
        .map(|e| format!(".{}", e.to_ascii_lowercase()))
}

fn is_nonempty_file(path: &Path) -> bool {
    match fs::metadata(path) {
        Ok(meta) => meta.is_file() && meta.len() > 0,
        Err(_) => false,
    }
}

fn is_raw_asset_ext(filename: &str) -> bool {
    suffix_lower(filename)
        .map(|ext| RAW_ASSET_STUB_EXT_SET.contains(ext.as_str()))
        .unwrap_or(false)
}

/// Exact mirror of `,.code-harness.recovery-harness.py::_is_raw_asset_stub_name()`.
pub fn is_raw_asset_stub_name(filename: &str) -> bool {
    if !ends_with_ascii_ci(filename, b".md") {
        return false;
    }
    let inner = &filename[..filename.len() - 3];
    is_raw_asset_ext(inner)
}

fn is_bounded_skip_dir(name: &str, skip_dot_dirs: bool, skip_set: &HashSet<String>) -> bool {
    if skip_dot_dirs && name.starts_with('.') {
        return true;
    }
    skip_set.contains(name)
}

/// Parallel bounded walk matching `os.walk` with `BOUNDED_SKIP_DIRS` (and optional dot-dir skip).
fn walk_bounded_files(
    root: &Path,
    skip_dot_dirs: bool,
    skip_set: &HashSet<String>,
) -> Vec<PathBuf> {
    if !root.is_dir() {
        return Vec::new();
    }

    let mut level0_files = Vec::new();
    let mut level1_dirs = Vec::new();

    if let Ok(rd) = fs::read_dir(root) {
        for entry in rd.flatten() {
            let Ok(ft) = entry.file_type() else {
                continue;
            };
            let path = entry.path();
            if ft.is_file() {
                level0_files.push(path);
            } else if ft.is_dir() {
                let name = entry.file_name();
                let name_s = name.to_string_lossy();
                if !is_bounded_skip_dir(&name_s, skip_dot_dirs, skip_set) {
                    level1_dirs.push(path);
                }
            }
        }
    }

    let mut deep_files: Vec<PathBuf> = level1_dirs
        .par_iter()
        .flat_map_iter(|d1| {
            WalkDir::new(d1)
                .into_iter()
                .filter_entry(|e| {
                    if e.depth() == 0 {
                        return true;
                    }
                    if e.file_type().is_dir() {
                        return !is_bounded_skip_dir(
                            &e.file_name().to_string_lossy(),
                            skip_dot_dirs,
                            skip_set,
                        );
                    }
                    true
                })
                .flatten()
                .filter(|e| e.file_type().is_file())
                .map(|e| e.into_path())
                .collect::<Vec<_>>()
        })
        .collect();

    level0_files.append(&mut deep_files);
    level0_files
}

fn is_pdf_annot_filename(name: &str) -> bool {
    ends_with_ascii_ci(name, b".pdf.annot.json") || ends_with_ascii_ci(name, b".pdf.annot")
}

fn posix_basename(s: &str) -> &str {
    let trimmed = s.trim_end_matches('/');
    if trimmed.is_empty() {
        ""
    } else {
        trimmed.rsplit('/').next().unwrap_or(trimmed)
    }
}

fn pdf_stem_from_name(pdf_name: &str) -> String {
    if ends_with_ascii_ci(pdf_name, b".pdf") {
        pdf_name[..pdf_name.len() - 4].to_string()
    } else {
        Path::new(pdf_name)
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or(pdf_name)
            .to_string()
    }
}

/// Mirror of `_expected_pdf_rel_for_annot()` returning `(pdf_rel, pdf_name, pdf_stem)`.
fn expected_pdf_spec_for_annot_rel(
    rel_annot: &str,
    raw_rel_prefix: &str,
) -> Option<(String, String, String)> {
    let raw_pfx = format!("{raw_rel_prefix}/");
    let stripped = rel_annot.strip_prefix(&raw_pfx).unwrap_or(rel_annot);
    let pdf_rel = if ends_with_ascii_ci(stripped, b".pdf.annot.json") {
        &stripped[..stripped.len() - ".annot.json".len()]
    } else if ends_with_ascii_ci(stripped, b".pdf.annot") {
        &stripped[..stripped.len() - ".annot".len()]
    } else {
        return None;
    };
    let pdf_name = posix_basename(pdf_rel).to_string();
    let pdf_stem = pdf_stem_from_name(&pdf_name);
    Some((pdf_rel.to_string(), pdf_name, pdf_stem))
}

fn json_matches_expected_pdf(
    map: &serde_json::Map<String, Value>,
    pdf_rel: &str,
    pdf_name: &str,
    pdf_stem: &str,
) -> bool {
    let source_file_ok = map
        .get("sourceFile")
        .and_then(|v| v.as_str())
        .map(|s| s == pdf_rel)
        .unwrap_or(false);
    if !source_file_ok {
        return false;
    }
    match map.get("sourcePdf").and_then(|v| v.as_object()) {
        Some(sp) if sp.len() == 3 => {
            sp.get("path").and_then(|v| v.as_str()) == Some(pdf_rel)
                && sp.get("name").and_then(|v| v.as_str()) == Some(pdf_name)
                && sp.get("basename").and_then(|v| v.as_str()) == Some(pdf_stem)
        }
        _ => false,
    }
}

enum RawFileFinding {
    MissingStub(MissingRawStubItem),
    MisroutedBinary(MisroutedRawBinaryItem),
}

/// Parallel filesystem audit mirroring `,.code-harness.recovery-harness.py::audit_missing_surface_assets()`.
///
/// Computes `missing_from_raw_stubs`, `misrouted_raw_binaries`, and `orphan_pdf_annots` across
/// `domain_rel` (or all domains when `domain_rel` is empty), sorted deterministically.
pub fn scan_recovery_surface_assets(vault: &Path, domain_rel: &str) -> RecoverySurfaceAuditReport {
    if !vault.is_dir() {
        return RecoverySurfaceAuditReport::default();
    }
    let vault_canon = canon_stripped(vault);
    let raw_rel_prefix = resolved_raw_rel(&vault_canon);
    let raw_root = vault_canon.join(&raw_rel_prefix);
    let skip_set = resolved_bounded_skip_set(&vault_canon);
    let clean_dom = domain_rel.replace('\\', "/").trim_matches('/').to_string();

    let raw_scan_root = if clean_dom.is_empty() {
        raw_root.clone()
    } else {
        raw_root.join(&clean_dom)
    };

    // Checkpoint 1: 941.raw stubs + misrouted binaries (skips BOUNDED_SKIP_DIRS + dot-dirs)
    let raw_files = walk_bounded_files(&raw_scan_root, true, &skip_set);
    let raw_findings: Vec<RawFileFinding> = raw_files
        .par_iter()
        .filter_map(|fpath| {
            let fname = fpath.file_name()?.to_string_lossy();
            let rel_under_raw = rel_posix(&raw_root, fpath)?;
            if ends_with_ascii_ci(&fname, b".md") {
                if is_raw_asset_stub_name(&fname) && rel_under_raw.len() >= 3 {
                    let expected_bin_rel = rel_under_raw[..rel_under_raw.len() - 3].to_string();
                    let bin_path = vault_canon.join(&expected_bin_rel);
                    if !is_nonempty_file(&bin_path) {
                        return Some(RawFileFinding::MissingStub(MissingRawStubItem {
                            stub_rel: format!("{raw_rel_prefix}/{rel_under_raw}"),
                            expected_surface_rel: expected_bin_rel,
                        }));
                    }
                }
            } else if is_raw_asset_ext(&fname) {
                let surf_cand = vault_canon.join(&rel_under_raw);
                if !surf_cand.is_file() {
                    return Some(RawFileFinding::MisroutedBinary(MisroutedRawBinaryItem {
                        raw_rel: format!("{raw_rel_prefix}/{rel_under_raw}"),
                        expected_surface_rel: rel_under_raw,
                    }));
                }
            }
            None
        })
        .collect();

    let mut missing_from_raw_stubs = Vec::new();
    let mut misrouted_raw_binaries = Vec::new();
    for finding in raw_findings {
        match finding {
            RawFileFinding::MissingStub(item) => missing_from_raw_stubs.push(item),
            RawFileFinding::MisroutedBinary(item) => misrouted_raw_binaries.push(item),
        }
    }
    missing_from_raw_stubs.sort_by(|a, b| a.stub_rel.cmp(&b.stub_rel));
    misrouted_raw_binaries.sort_by(|a, b| a.raw_rel.cmp(&b.raw_rel));

    // Checkpoint 3: Orphan surface `.pdf.annot` / `.pdf.annot.json` sidecars
    let scan_domains: Vec<PathBuf> = if !clean_dom.is_empty() {
        vec![vault_canon.join(&clean_dom)]
    } else {
        resolved_surface_domains(&vault_canon)
            .into_iter()
            .map(|d| vault_canon.join(d))
            .collect()
    };

    let annot_paths: Vec<PathBuf> = scan_domains
        .par_iter()
        .flat_map_iter(|dom_dir| {
            walk_bounded_files(dom_dir, false, &skip_set)
                .into_iter()
                .filter(|p| {
                    p.file_name()
                        .map(|n| is_pdf_annot_filename(&n.to_string_lossy()))
                        .unwrap_or(false)
                })
                .collect::<Vec<_>>()
        })
        .collect();

    let mut orphan_pdf_annots: Vec<OrphanPdfAnnotItem> = annot_paths
        .par_iter()
        .filter_map(|annot| {
            let fname = annot.file_name()?.to_string_lossy();
            let suffix_len = if ends_with_ascii_ci(&fname, b".annot.json") {
                ".annot.json".len()
            } else {
                ".annot".len()
            };
            if fname.len() <= suffix_len {
                return None;
            }
            let expected_pdf = annot.with_file_name(&fname[..fname.len() - suffix_len]);
            if !is_nonempty_file(&expected_pdf) {
                let annot_rel = rel_posix(&vault_canon, annot)?;
                let expected_surface_rel = rel_posix(&vault_canon, &expected_pdf)?;
                return Some(OrphanPdfAnnotItem {
                    annot_rel,
                    expected_surface_rel,
                });
            }
            None
        })
        .collect();

    orphan_pdf_annots.sort_by(|a, b| a.annot_rel.cmp(&b.annot_rel));

    RecoverySurfaceAuditReport {
        missing_from_raw_stubs,
        misrouted_raw_binaries,
        orphan_pdf_annots,
    }
}

/// Parallel Freedraw-PDF sidecar & checkpoint scanner mirroring
/// `,.code-harness.recovery-harness.py::heal_pdf_annot_sidecars()`.
///
/// All returned `*_rels` vectors contain sorted vault-relative POSIX paths.
pub fn scan_pdf_annot_sidecars(vault: &Path) -> PdfAnnotScanReport {
    if !vault.is_dir() {
        return PdfAnnotScanReport::default();
    }
    let vault_canon = canon_stripped(vault);
    let raw_rel_prefix = resolved_raw_rel(&vault_canon);
    let raw_root = vault_canon.join(&raw_rel_prefix);
    let skip_set = resolved_bounded_skip_set(&vault_canon);
    let surface_domains = resolved_surface_domains(&vault_canon);

    // 1. Raw sidecars stranded in 941.raw that are missing on surface
    let raw_annots: Vec<PathBuf> = walk_bounded_files(&raw_root, false, &skip_set)
        .into_iter()
        .filter(|p| {
            p.file_name()
                .map(|n| is_pdf_annot_filename(&n.to_string_lossy()))
                .unwrap_or(false)
        })
        .collect();

    let mut relocated_from_raw_rels: Vec<String> = raw_annots
        .par_iter()
        .filter_map(|raw_annot| {
            let rel_under_raw = rel_posix(&raw_root, raw_annot)?;
            let surf_annot = vault_canon.join(&rel_under_raw);
            if !surf_annot.is_file() {
                Some(format!("{raw_rel_prefix}/{rel_under_raw}"))
            } else {
                None
            }
        })
        .collect();
    relocated_from_raw_rels.sort();

    // 2. Surface sidecars across resolved surface domains
    let surface_annots: Vec<PathBuf> = surface_domains
        .par_iter()
        .flat_map_iter(|dom| {
            walk_bounded_files(&vault_canon.join(dom), false, &skip_set)
                .into_iter()
                .filter(|p| {
                    p.file_name()
                        .map(|n| is_pdf_annot_filename(&n.to_string_lossy()))
                        .unwrap_or(false)
                })
                .collect::<Vec<_>>()
        })
        .collect();

    let mut surface_specs: Vec<(PathBuf, String, String, String, String)> = surface_annots
        .into_iter()
        .filter_map(|annot| {
            let annot_rel = rel_posix(&vault_canon, &annot)?;
            let (pdf_rel, pdf_name, pdf_stem) =
                expected_pdf_spec_for_annot_rel(&annot_rel, &raw_rel_prefix)?;
            Some((annot, annot_rel, pdf_rel, pdf_name, pdf_stem))
        })
        .collect();

    // Sort deterministically before populating canonical_by_pdf_name
    surface_specs.sort_by(|a, b| a.1.cmp(&b.1));

    let mut canonical_tuples: HashMap<String, (String, String, String)> =
        HashMap::with_capacity(surface_specs.len());
    let mut canonical_by_pdf_name: HashMap<String, String> =
        HashMap::with_capacity(surface_specs.len());
    for (_, _, pdf_rel, pdf_name, pdf_stem) in &surface_specs {
        canonical_tuples.insert(
            pdf_name.clone(),
            (pdf_rel.clone(), pdf_name.clone(), pdf_stem.clone()),
        );
        canonical_by_pdf_name.insert(pdf_name.clone(), pdf_rel.clone());
    }

    let mut dirty_sidecar_rels: Vec<String> = surface_specs
        .par_iter()
        .filter_map(|(annot, annot_rel, pdf_rel, pdf_name, pdf_stem)| {
            let txt = fs::read_to_string(annot).ok()?;
            let val: Value = serde_json::from_str(&txt).ok()?;
            let map = val.as_object()?;
            if !json_matches_expected_pdf(map, pdf_rel, pdf_name, pdf_stem) {
                Some(annot_rel.clone())
            } else {
                None
            }
        })
        .collect();
    dirty_sidecar_rels.sort();

    // 3. Annotation checkpoints under `.obsidian/plugins/freedraw-pdf/annotation-checkpoints/*.json`
    let ckpt_dir = vault_canon.join(FREEDRAW_CHECKPOINT_REL_DIR);
    let mut dirty_checkpoint_rels = Vec::new();
    if ckpt_dir.is_dir() {
        let mut ckpt_paths: Vec<PathBuf> = fs::read_dir(&ckpt_dir)
            .ok()
            .into_iter()
            .flatten()
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                p.is_file()
                    && p.file_name()
                        .map(|n| ends_with_ascii_ci(&n.to_string_lossy(), b".json"))
                        .unwrap_or(false)
            })
            .collect();
        ckpt_paths.sort();

        let raw_pfx = format!("{raw_rel_prefix}/");
        dirty_checkpoint_rels = ckpt_paths
            .par_iter()
            .filter_map(|ckpt| {
                let txt = fs::read_to_string(ckpt).ok()?;
                let val: Value = serde_json::from_str(&txt).ok()?;
                let map = val.as_object()?;
                let src_file = map
                    .get("sourceFile")
                    .and_then(|v| v.as_str())
                    .map(|s| s.replace('\\', "/"))
                    .unwrap_or_default();

                let target_tuple: Option<(String, String, String)> =
                    if let Some(stripped) = src_file.strip_prefix(&raw_pfx) {
                        let p_name = posix_basename(stripped).to_string();
                        let p_stem = pdf_stem_from_name(&p_name);
                        Some((stripped.to_string(), p_name, p_stem))
                    } else if !src_file.is_empty() {
                        let base_name = posix_basename(&src_file);
                        canonical_tuples.get(base_name).cloned()
                    } else {
                        None
                    };

                let (pdf_rel, pdf_name, pdf_stem) = target_tuple?;
                if !json_matches_expected_pdf(map, &pdf_rel, &pdf_name, &pdf_stem) {
                    rel_posix(&vault_canon, ckpt)
                } else {
                    None
                }
            })
            .collect();
        dirty_checkpoint_rels.sort();
    }

    PdfAnnotScanReport {
        relocated_from_raw_rels,
        dirty_sidecar_rels,
        dirty_checkpoint_rels,
        canonical_by_pdf_name,
    }
}

/// Exact folded YAML filter detector mirroring `,.code-harness.recovery-harness.py::_repair_base_yaml_text()`.
pub fn base_yaml_needs_repair(text: &str) -> bool {
    let mut in_filters_and = false;
    for raw_line in text.lines() {
        for line in raw_line.split('\r') {
            let stripped = line.trim();
            if AND_HEADER_RE.is_match(line) {
                in_filters_and = true;
                continue;
            }
            if in_filters_and && !stripped.is_empty() && !stripped.starts_with('-') {
                in_filters_and = false;
            }
            if in_filters_and && FOLDED_BASE_FILTER_RE.is_match(line) {
                return true;
            }
        }
    }
    false
}

/// Parallel `.base` folded-filter scanner mirroring
/// `,.code-harness.recovery-harness.py::heal_obsidian_bases_and_workspace()`.
pub fn scan_bases_needing_repair(vault: &Path) -> BaseRepairScanReport {
    if !vault.is_dir() {
        return BaseRepairScanReport::default();
    }
    let vault_canon = canon_stripped(vault);
    let skip_set = resolved_bounded_skip_set(&vault_canon);

    let mut scan_roots: Vec<PathBuf> = resolved_surface_domains(&vault_canon)
        .into_iter()
        .map(|d| vault_canon.join(d))
        .collect();
    scan_roots.push(dir_by_id(&vault_canon, "base400000", ""));

    let base_paths: Vec<PathBuf> = scan_roots
        .par_iter()
        .flat_map_iter(|sroot| {
            walk_bounded_files(sroot, false, &skip_set)
                .into_iter()
                .filter(|p| {
                    p.file_name()
                        .map(|n| ends_with_ascii_ci(&n.to_string_lossy(), b".base"))
                        .unwrap_or(false)
                })
                .collect::<Vec<_>>()
        })
        .collect();

    let outcomes: Vec<Option<Option<String>>> = base_paths
        .par_iter()
        .map(|base_path| {
            let Ok(raw_text) = fs::read_to_string(base_path) else {
                return None;
            };
            if base_yaml_needs_repair(&raw_text) {
                Some(rel_posix(&vault_canon, base_path))
            } else {
                Some(None)
            }
        })
        .collect();

    let mut report = BaseRepairScanReport::default();
    for item in outcomes.into_iter().flatten() {
        report.scanned_bases += 1;
        if let Some(rel) = item {
            report.dirty_base_rels.push(rel);
        }
    }
    report.dirty_base_rels.sort();
    report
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
                "vault_audit_recovery_{tag}_{}_{}",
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

        fn write(&self, rel: &str, content: &str) {
            let full = self.0.join(rel);
            if let Some(parent) = full.parent() {
                fs::create_dir_all(parent).expect("create parent dirs");
            }
            fs::write(full, content).expect("write test file");
        }
    }

    impl Drop for TempVault {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn test_is_raw_asset_stub_name_parity() {
        assert!(is_raw_asset_stub_name("lecture.pdf.md"));
        assert!(is_raw_asset_stub_name("PHOTO.JPG.MD"));
        assert!(is_raw_asset_stub_name("data.v2.json.md"));
        assert!(!is_raw_asset_stub_name("normal-note.md"));
        assert!(!is_raw_asset_stub_name(".pdf.md"));
        assert!(!is_raw_asset_stub_name(".md"));
        assert!(!is_raw_asset_stub_name("lecture.pdf"));
        assert!(!is_raw_asset_stub_name("archive.unknownext.md"));
    }

    #[test]
    fn test_scan_recovery_surface_assets_all_three_checkpoints() {
        let tv = TempVault::new("surface");
        let v = tv.path();
        let raw = resolved_raw_rel(v);
        let task_rel = rel_by_id(v, "z1ryouqrtj", "400.Archive/410.Library");
        let img_rel = rel_by_id(v, "bism7egfyn", "400.Archive/420.Visuals");
        let plan_rel = rel_by_id(v, "mtaxz5crmo", "200.Docket");

        // 1a. Missing raw stub (surface binary absent)
        tv.write(&format!("{raw}/{task_rel}/hw1.pdf.md"), "# stub\n");
        // 1b. Missing raw stub (surface binary exists but 0 bytes!)
        tv.write(&format!("{raw}/{task_rel}/zero.png.md"), "# stub\n");
        tv.write(&format!("{task_rel}/zero.png"), "");
        // 1c. Healthy raw stub (surface binary exists and non-empty)
        tv.write(&format!("{raw}/{task_rel}/ok.pdf.md"), "# stub\n");
        tv.write(&format!("{task_rel}/ok.pdf"), "%PDF-1.7");
        // 1d. Normal markdown note inside 941.raw (not a stub)
        tv.write(&format!("{raw}/{task_rel}/summary.md"), "# note\n");

        // 2a. Misrouted raw binary missing on surface
        tv.write(&format!("{raw}/{img_rel}/pic.webp"), "WEBP");
        // 2b. Misrouted raw binary that DOES exist on surface (even 0-byte -> not flagged, matching Python)
        tv.write(&format!("{raw}/{img_rel}/dup.webp"), "WEBP");
        tv.write(&format!("{img_rel}/dup.webp"), "");

        // 3a. Orphan .pdf.annot.json (no PDF)
        tv.write(&format!("{task_rel}/missing_slide.pdf.annot.json"), "{}");
        // 3b. Orphan .pdf.annot (0-byte PDF)
        tv.write(&format!("{plan_rel}/deck.pdf.annot"), "{}");
        tv.write(&format!("{plan_rel}/deck.pdf"), "");
        // 3c. Healthy .pdf.annot.json (non-empty PDF present)
        tv.write(&format!("{task_rel}/ok.pdf.annot.json"), "{}");

        // Full vault scan
        let rep = scan_recovery_surface_assets(v, "");
        assert_eq!(
            rep.missing_from_raw_stubs,
            vec![
                MissingRawStubItem {
                    stub_rel: format!("{raw}/{task_rel}/hw1.pdf.md"),
                    expected_surface_rel: format!("{task_rel}/hw1.pdf"),
                },
                MissingRawStubItem {
                    stub_rel: format!("{raw}/{task_rel}/zero.png.md"),
                    expected_surface_rel: format!("{task_rel}/zero.png"),
                },
            ]
        );
        assert_eq!(
            rep.misrouted_raw_binaries,
            vec![MisroutedRawBinaryItem {
                raw_rel: format!("{raw}/{img_rel}/pic.webp"),
                expected_surface_rel: format!("{img_rel}/pic.webp"),
            }]
        );
        assert_eq!(
            rep.orphan_pdf_annots,
            vec![
                OrphanPdfAnnotItem {
                    annot_rel: format!("{plan_rel}/deck.pdf.annot"),
                    expected_surface_rel: format!("{plan_rel}/deck.pdf"),
                },
                OrphanPdfAnnotItem {
                    annot_rel: format!("{task_rel}/missing_slide.pdf.annot.json"),
                    expected_surface_rel: format!("{task_rel}/missing_slide.pdf"),
                },
            ]
        );

        // Domain-scoped scan (`200.Docket`) returns ONLY 200.Docket findings
        let scoped = scan_recovery_surface_assets(v, &format!("{plan_rel}/"));
        assert!(scoped.missing_from_raw_stubs.is_empty());
        assert!(scoped.misrouted_raw_binaries.is_empty());
        assert_eq!(scoped.orphan_pdf_annots.len(), 1);
        assert_eq!(
            scoped.orphan_pdf_annots[0].annot_rel,
            format!("{plan_rel}/deck.pdf.annot")
        );

        let _ = serde_json::to_string(&rep).expect("serialize surface audit report");
    }

    #[test]
    fn test_scan_pdf_annot_sidecars_and_checkpoints() {
        let tv = TempVault::new("annots");
        let v = tv.path();
        let raw = resolved_raw_rel(v);
        let task_rel = rel_by_id(v, "z1ryouqrtj", "400.Archive/410.Library");
        let areas_rel = rel_by_id(v, "sybellfmak", "300.Field");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");

        // 1. Stranded raw sidecar (missing on surface)
        tv.write(
            &format!("{raw}/{task_rel}/stranded.pdf.annot.json"),
            r#"{"sourceFile":"x"}"#,
        );
        // Raw sidecar that ALREADY exists on surface -> not relocated
        tv.write(
            &format!("{raw}/{task_rel}/clean.pdf.annot.json"),
            r#"{"sourceFile":"x"}"#,
        );

        // 2a. Clean surface sidecar
        let clean_pdf = format!("{task_rel}/clean.pdf");
        tv.write(
            &format!("{task_rel}/clean.pdf.annot.json"),
            &format!(
                "{{\n  \"sourceFile\": \"{clean_pdf}\",\n  \"sourcePdf\": {{\n    \"path\": \"{clean_pdf}\",\n    \"name\": \"clean.pdf\",\n    \"basename\": \"clean\"\n  }}\n}}"
            ),
        );

        // 2b. Dirty surface sidecar (poisoned with 941.raw path)
        tv.write(
            &format!("{task_rel}/poisoned.pdf.annot"),
            &format!(
                r#"{{"sourceFile":"{raw}/{task_rel}/poisoned.pdf","sourcePdf":{{"path":"x","name":"poisoned.pdf","basename":"poisoned"}}}}"#
            ),
        );

        // 2c. Dirty surface sidecar (extra unexpected key in sourcePdf -> != expected_dict!)
        let extra_pdf = format!("{areas_rel}/extra_key.pdf");
        tv.write(
            &format!("{areas_rel}/extra_key.pdf.annot.json"),
            &format!(
                r#"{{"sourceFile":"{extra_pdf}","sourcePdf":{{"path":"{extra_pdf}","name":"extra_key.pdf","basename":"extra_key","extra":1}}}}"#
            ),
        );

        // 3a. Checkpoint with poisoned 941.raw sourceFile -> dirty
        tv.write(
            &format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_raw.json"),
            &format!(
                r#"{{"sourceFile":"{raw}/{res_rel}/w1.pdf","sourcePdf":{{"path":"{raw}/{res_rel}/w1.pdf","name":"w1.pdf","basename":"w1"}}}}"#
            ),
        );
        // 3b. Checkpoint referencing canonical pdf_name via wrong path -> dirty
        tv.write(
            &format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_moved.json"),
            r#"{"sourceFile":"old/folder/clean.pdf","sourcePdf":{"path":"old/folder/clean.pdf","name":"clean.pdf","basename":"clean"}}"#,
        );
        // 3c. Clean checkpoint matching canonical surface PDF -> clean
        tv.write(
            &format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_clean.json"),
            &format!(
                r#"{{"sourceFile":"{clean_pdf}","sourcePdf":{{"path":"{clean_pdf}","name":"clean.pdf","basename":"clean"}}}}"#
            ),
        );
        // 3d. Unrelated checkpoint (not 941.raw and name not in canonical map) -> ignored
        tv.write(
            &format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_unknown.json"),
            r#"{"sourceFile":"other/unknown.pdf"}"#,
        );

        let rep = scan_pdf_annot_sidecars(v);
        assert_eq!(
            rep.relocated_from_raw_rels,
            vec![format!("{raw}/{task_rel}/stranded.pdf.annot.json")]
        );
        assert_eq!(
            rep.dirty_sidecar_rels,
            vec![
                format!("{areas_rel}/extra_key.pdf.annot.json"),
                format!("{task_rel}/poisoned.pdf.annot"),
            ]
        );
        assert_eq!(
            rep.dirty_checkpoint_rels,
            vec![
                format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_moved.json"),
                format!("{FREEDRAW_CHECKPOINT_REL_DIR}/ckpt_raw.json"),
            ]
        );
        assert_eq!(rep.canonical_by_pdf_name.get("clean.pdf"), Some(&clean_pdf));

        let _ = serde_json::to_string(&rep).expect("serialize annot report");
    }

    #[test]
    fn test_scan_bases_needing_repair_folded_and_blocks() {
        let tv = TempVault::new("bases");
        let v = tv.path();
        let v100 = rel_by_id(v, "dttqnjmvhe", "100.Atlas");
        let plan_rel = rel_by_id(v, "mtaxz5crmo", "200.Docket");
        let areas_rel = rel_by_id(v, "sybellfmak", "300.Field");
        let res_rel = rel_by_id(v, "ibfhlxj8se", "400.Archive");
        let base_extra = rel_by_id(v, "base400000", "");

        // 1. Folded filter inside `and:` block under surface domain -> dirty
        tv.write(
            &format!("{plan_rel}/tasks.base"),
            "filters:\n  and:\n    - file.inFolder(\"200.Docket\") - status != \"done\"\nviews:\n  - type: table\n",
        );

        // 2. Folded filter inside `912-009.base` -> dirty
        tv.write(
            &format!("{base_extra}/,.base.hub-today.base"),
            "filters:\n  and:\n    - file.ext == \"md\" - tag.contains(\"active\")\n",
        );

        // 3. Properly unfolded `and:` block -> clean
        tv.write(
            &format!("{areas_rel}/clean.base"),
            "filters:\n  and:\n    - file.inFolder(\"300.Field\")\n    - status != \"archived\"\n",
        );

        // 4. Folded-looking line OUTSIDE `and:` block (after key resets `in_filters_and`) -> clean
        tv.write(
            &format!("{v100}/outside_and.base"),
            "filters:\n  and:\n    - file.ext == \"md\"\n  or:\n    - foo - status == \"open\"\n",
        );

        // 5. Skipped dir (`node_modules`) -> ignored completely
        tv.write(
            &format!("{res_rel}/node_modules/ignored.base"),
            "filters:\n  and:\n    - a - status == \"bad\"\n",
        );

        let rep = scan_bases_needing_repair(v);
        assert_eq!(rep.scanned_bases, 4);
        assert_eq!(
            rep.dirty_base_rels,
            vec![
                format!("{plan_rel}/tasks.base"),
                format!("{base_extra}/,.base.hub-today.base"),
            ]
        );

        let _ = serde_json::to_string(&rep).expect("serialize base report");
    }

    #[test]
    fn test_missing_vault_returns_empty() {
        let missing = Path::new(r"C:\nonexistent_recovery_scan_vault_999999");
        let r1 = scan_recovery_surface_assets(missing, "");
        assert!(r1.missing_from_raw_stubs.is_empty());
        assert!(r1.misrouted_raw_binaries.is_empty());
        assert!(r1.orphan_pdf_annots.is_empty());

        let r2 = scan_pdf_annot_sidecars(missing);
        assert!(r2.relocated_from_raw_rels.is_empty());
        assert!(r2.dirty_sidecar_rels.is_empty());
        assert!(r2.dirty_checkpoint_rels.is_empty());

        let r3 = scan_bases_needing_repair(missing);
        assert_eq!(r3.scanned_bases, 0);
        assert!(r3.dirty_base_rels.is_empty());
    }
}
