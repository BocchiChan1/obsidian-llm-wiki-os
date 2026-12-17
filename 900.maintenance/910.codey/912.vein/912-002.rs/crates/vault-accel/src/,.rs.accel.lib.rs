//! PyO3 native Python 3.12 extension module exposing multi-core Rust vault
//! accelerators (`vault-core` and `vault-audit`) with GIL release.

use pyo3::exceptions::{PyFileNotFoundError, PyOSError, PyPermissionError, PyValueError};
use pyo3::intern;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyList, PySet};
use std::collections::{HashMap, HashSet};
use std::io::ErrorKind;
use std::path::PathBuf;
use vault_audit::{
    AgentsMapReport, BaseAuditReport, FastGrepHit, GraphNoteEntry, HomeDashboardStats,
    LiveFileMeta, ModifiedMdHit, OutlinkIndexAndScanResult, OutlinkScanReport, ParentDepthHit,
    PyToolsAdoptionReport, RenameVaultResult, RuskillAuditReport, RuskillComplianceCompleteReport,
    RuskillZoneEntry, RuskillZoneScanResult, VaultLiveIndexSnapshot, YamlCheckIssue,
    YamlDriftIssue, YamlDriftScanReport,
};
use vault_core::ShaFileInfo;

fn sha_info_to_pydict(py: Python<'_>, info: ShaFileInfo) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "sha12"), info.sha12)?;
    dict.set_item(intern!(py, "sha256"), info.sha256)?;
    dict.set_item(intern!(py, "lines"), info.lines)?;
    dict.set_item(intern!(py, "bytes"), info.bytes)?;
    dict.set_item(intern!(py, "bom"), info.bom)?;
    dict.set_item(intern!(py, "eol"), info.eol)?;
    dict.set_item(intern!(py, "rel_path"), info.rel_path)?;
    Ok(dict.into_any().unbind())
}

fn graph_entry_to_pydict<'py>(
    py: Python<'py>,
    entry: GraphNoteEntry,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "path"), entry.path)?;
    dict.set_item(intern!(py, "logical_path"), entry.logical_path)?;
    dict.set_item(intern!(py, "domain_dir"), entry.domain_dir)?;
    dict.set_item(intern!(py, "name"), entry.name)?;
    dict.set_item(intern!(py, "stem"), entry.stem)?;
    dict.set_item(intern!(py, "tags"), PyList::new(py, entry.tags)?)?;
    dict.set_item(intern!(py, "category"), entry.category)?;
    dict.set_item(intern!(py, "outlinks"), PyList::new(py, entry.outlinks)?)?;
    Ok(dict)
}

fn yaml_issue_to_pydict<'py>(
    py: Python<'py>,
    issue: YamlCheckIssue,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "path"), issue.path)?;
    dict.set_item(intern!(py, "name"), issue.name)?;
    dict.set_item(intern!(py, "status"), issue.status)?;
    dict.set_item(intern!(py, "missing"), PyList::new(py, issue.missing)?)?;
    dict.set_item(
        intern!(py, "invalid_info"),
        PyList::new(py, issue.invalid_info)?,
    )?;
    Ok(dict)
}

fn ruskill_report_to_pydict(py: Python<'_>, report: RuskillAuditReport) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "scanned_files"), report.scanned_files)?;
    dict.set_item(intern!(py, "total_issues"), report.total_issues)?;
    dict.set_item(
        intern!(py, "deprecated_key_hits"),
        PyList::new(py, report.deprecated_key_hits)?,
    )?;
    dict.set_item(
        intern!(py, "retired_tag_hits"),
        PyList::new(py, report.retired_tag_hits)?,
    )?;
    dict.set_item(
        intern!(py, "unquoted_issues"),
        PyList::new(py, report.unquoted_issues)?,
    )?;
    dict.set_item(
        intern!(py, "h1_h2_hits"),
        PyList::new(py, report.h1_h2_hits)?,
    )?;
    dict.set_item(
        intern!(py, "surface_leak_hits"),
        PyList::new(py, report.surface_leak_hits)?,
    )?;

    let dup_dict = PyDict::new(py);
    for (fid, paths) in report.duplicate_file_ids {
        dup_dict.set_item(fid, PyList::new(py, paths)?)?;
    }
    dict.set_item(intern!(py, "duplicate_file_ids"), dup_dict)?;
    Ok(dict.into_any().unbind())
}

fn agents_map_to_pydict(py: Python<'_>, rep: AgentsMapReport) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "ok"), rep.ok)?;
    dict.set_item(intern!(py, "l1"), PyList::new(py, rep.l1)?)?;
    dict.set_item(intern!(py, "errors"), PyList::new(py, rep.errors)?)?;
    Ok(dict.into_any().unbind())
}

fn rename_result_to_pydict(py: Python<'_>, res: RenameVaultResult) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(
        intern!(py, "content_hits"),
        PyList::new(py, res.content_hits)?,
    )?;
    dict.set_item(
        intern!(py, "protected_hits"),
        PyList::new(py, res.protected_hits)?,
    )?;
    dict.set_item(
        intern!(py, "rename_hits"),
        PyList::new(py, res.rename_hits)?,
    )?;
    dict.set_item(intern!(py, "content_changed"), res.content_changed)?;
    dict.set_item(intern!(py, "name_changed"), res.name_changed)?;
    dict.set_item(intern!(py, "refused_reason"), res.refused_reason)?;
    dict.set_item(
        intern!(py, "non_utf8_candidates"),
        PyList::new(py, res.non_utf8_candidates)?,
    )?;
    dict.set_item(intern!(py, "errors"), PyList::new(py, res.errors)?)?;
    Ok(dict.into_any().unbind())
}

fn home_stats_to_pydict(py: Python<'_>, stats: HomeDashboardStats) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "vault_100"), stats.vault_100)?;
    dict.set_item(intern!(py, "plan_200"), stats.plan_200)?;
    dict.set_item(intern!(py, "spaces_320"), stats.spaces_320)?;
    dict.set_item(intern!(py, "projects_310"), stats.projects_310)?;
    dict.set_item(intern!(py, "outbox_800"), stats.outbox_800)?;
    dict.set_item(intern!(py, "wiki_hubs"), stats.wiki_hubs)?;
    dict.set_item(intern!(py, "total_raw"), stats.total_raw)?;
    dict.set_item(intern!(py, "today_digests"), stats.today_digests)?;
    dict.set_item(intern!(py, "practice_sessions"), stats.practice_sessions)?;
    dict.set_item(
        intern!(py, "practice_points"),
        PyList::new(py, stats.practice_points)?,
    )?;
    let mtime_dict = PyDict::new(py);
    for (day, count) in stats.daily_mtime_counts {
        mtime_dict.set_item(day, count)?;
    }
    dict.set_item(intern!(py, "daily_mtime_counts"), mtime_dict)?;
    Ok(dict.into_any().unbind())
}

fn modified_hit_to_pydict<'py>(
    py: Python<'py>,
    hit: ModifiedMdHit,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "rel_path"), hit.rel_path)?;
    dict.set_item(intern!(py, "file_id"), hit.file_id)?;
    Ok(dict)
}

fn live_file_meta_to_pydict<'py>(
    py: Python<'py>,
    meta: LiveFileMeta,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "rel_path"), meta.rel_path)?;
    dict.set_item(intern!(py, "stem"), meta.stem)?;
    dict.set_item(intern!(py, "name"), meta.name)?;
    dict.set_item(intern!(py, "file_id"), meta.file_id)?;
    dict.set_item(intern!(py, "title"), meta.title)?;
    Ok(dict)
}

fn parent_depth_hit_to_pydict<'py>(
    py: Python<'py>,
    hit: ParentDepthHit,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "rel_path"), hit.rel_path)?;
    dict.set_item(
        intern!(py, "bad_indices"),
        PyList::new(py, hit.bad_indices)?,
    )?;
    dict.set_item(intern!(py, "canonical_index"), hit.canonical_index)?;
    Ok(dict)
}

fn fast_grep_hit_to_pydict<'py>(py: Python<'py>, hit: FastGrepHit) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "rel_path"), hit.rel_path)?;
    dict.set_item(intern!(py, "line_no"), hit.line_no)?;
    dict.set_item(intern!(py, "line_text"), hit.line_text)?;
    Ok(dict)
}

fn py_tools_report_to_pydict(py: Python<'_>, rep: PyToolsAdoptionReport) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "checked"), rep.checked)?;
    dict.set_item(intern!(py, "compliant"), PyList::new(py, rep.compliant)?)?;
    dict.set_item(intern!(py, "bypassing"), PyList::new(py, rep.bypassing)?)?;
    Ok(dict.into_any().unbind())
}

fn base_audit_report_to_pydict(py: Python<'_>, rep: BaseAuditReport) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "checked"), rep.checked)?;
    let mut viols = Vec::with_capacity(rep.violations.len());
    for v in rep.violations {
        let vd = PyDict::new(py);
        vd.set_item(intern!(py, "path"), v.path)?;
        vd.set_item(intern!(py, "issues"), PyList::new(py, v.issues)?)?;
        viols.push(vd);
    }
    dict.set_item(intern!(py, "violations"), PyList::new(py, viols)?)?;
    Ok(dict.into_any().unbind())
}

fn ruskill_zone_entry_to_pydict<'py>(
    py: Python<'py>,
    e: RuskillZoneEntry,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "rel_path"), e.rel_path)?;
    dict.set_item(intern!(py, "logical_rel"), e.logical_rel)?;
    dict.set_item(intern!(py, "file_name"), e.file_name)?;
    dict.set_item(intern!(py, "stem"), e.stem)?;
    dict.set_item(intern!(py, "zone"), e.zone)?;
    dict.set_item(intern!(py, "is_plain_meta"), e.is_plain_meta)?;
    dict.set_item(intern!(py, "is_folder_note"), e.is_folder_note)?;
    dict.set_item(intern!(py, "is_struct_note"), e.is_struct_note)?;
    dict.set_item(intern!(py, "is_knowledge"), e.is_knowledge)?;
    dict.set_item(intern!(py, "is_uni"), e.is_uni)?;
    dict.set_item(intern!(py, "read_ok"), e.read_ok)?;
    dict.set_item(intern!(py, "has_frontmatter"), e.has_frontmatter)?;
    dict.set_item(
        intern!(py, "malformed_frontmatter"),
        e.malformed_frontmatter,
    )?;
    dict.set_item(intern!(py, "yaml_issues"), PyList::new(py, e.yaml_issues)?)?;
    dict.set_item(intern!(py, "file_ids"), PyList::new(py, e.file_ids)?)?;
    dict.set_item(
        intern!(py, "raw_source_ids"),
        PyList::new(py, e.raw_source_ids)?,
    )?;
    dict.set_item(intern!(py, "categories"), PyList::new(py, e.categories)?)?;
    dict.set_item(
        intern!(py, "personalities"),
        PyList::new(py, e.personalities)?,
    )?;
    dict.set_item(intern!(py, "types"), PyList::new(py, e.types)?)?;
    dict.set_item(intern!(py, "tags"), PyList::new(py, e.tags)?)?;
    dict.set_item(
        intern!(py, "has_webchat_promoted_tag"),
        e.has_webchat_promoted_tag,
    )?;
    dict.set_item(
        intern!(py, "has_polluted_webchat_keys"),
        PyList::new(py, e.has_polluted_webchat_keys)?,
    )?;
    dict.set_item(intern!(py, "has_unbox_key"), e.has_unbox_key)?;
    dict.set_item(
        intern!(py, "has_science_tag_in_uni"),
        e.has_science_tag_in_uni,
    )?;
    dict.set_item(
        intern!(py, "missing_uni_parent_tag"),
        e.missing_uni_parent_tag,
    )?;
    dict.set_item(
        intern!(py, "has_legacy_occ_skill_tag"),
        PyList::new(py, e.has_legacy_occ_skill_tag)?,
    )?;
    dict.set_item(
        intern!(py, "has_prohibited_heading_100_300"),
        e.has_prohibited_heading_100_300,
    )?;
    dict.set_item(
        intern!(py, "has_footnote_syntax_100_300"),
        e.has_footnote_syntax_100_300,
    )?;
    dict.set_item(
        intern!(py, "has_webchat_dump_body"),
        e.has_webchat_dump_body,
    )?;
    dict.set_item(intern!(py, "has_legacy_practice_tag"), e.has_legacy_practice_tag)?;
    dict.set_item(intern!(py, "has_legacy_lifestyle_tag"), e.has_legacy_lifestyle_tag)?;
    dict.set_item(intern!(py, "has_hobby_game_tag"), e.has_hobby_game_tag)?;
    dict.set_item(intern!(py, "has_surface_leak"), e.has_surface_leak)?;
    Ok(dict)
}

fn ruskill_zone_scan_to_pydict(py: Python<'_>, res: RuskillZoneScanResult) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "raw_files_scanned"), res.raw_files_scanned)?;
    dict.set_item(intern!(py, "wiki_files_scanned"), res.wiki_files_scanned)?;
    dict.set_item(intern!(py, "total_checked_md"), res.total_checked_md)?;
    let mut entries = Vec::with_capacity(res.entries.len());
    for e in res.entries {
        entries.push(ruskill_zone_entry_to_pydict(py, e)?);
    }
    dict.set_item(intern!(py, "entries"), PyList::new(py, entries)?)?;
    Ok(dict.into_any().unbind())
}

fn ruskill_complete_to_pydict(
    py: Python<'_>,
    rep: RuskillComplianceCompleteReport,
) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "total_checked"), rep.total_checked)?;
    dict.set_item(intern!(py, "raw_files_scanned"), rep.raw_files_scanned)?;
    dict.set_item(intern!(py, "wiki_files_scanned"), rep.wiki_files_scanned)?;
    dict.set_item(
        intern!(py, "wiki_violation_count"),
        rep.wiki_violation_count,
    )?;
    dict.set_item(intern!(py, "base_files_checked"), rep.base_files_checked)?;
    dict.set_item(
        intern!(py, "base_violation_count"),
        rep.base_violation_count,
    )?;
    dict.set_item(intern!(py, "surface_leak_count"), rep.surface_leak_count)?;
    dict.set_item(
        intern!(py, "legacy_raw_webchat_body_notes_count"),
        rep.legacy_raw_webchat_body_notes_count,
    )?;
    dict.set_item(
        intern!(py, "total_violation_count"),
        rep.total_violation_count,
    )?;
    dict.set_item(intern!(py, "violations_count"), rep.violations_count)?;
    let mut viols = Vec::with_capacity(rep.violations.len());
    for v in rep.violations {
        let vd = PyDict::new(py);
        vd.set_item(intern!(py, "path"), v.path)?;
        vd.set_item(intern!(py, "issues"), PyList::new(py, v.issues)?)?;
        viols.push(vd);
    }
    dict.set_item(intern!(py, "violations"), PyList::new(py, viols)?)?;
    Ok(dict.into_any().unbind())
}

/// Return the `vault-accel` crate version string.
#[pyfunction]
fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

/// Compute SHA-256, SHA12, line count, byte count, UTF-8 BOM, EOL style, and vault-relative path.
#[pyfunction]
fn sha256_file_info(py: Python<'_>, vault_root: PathBuf, path: PathBuf) -> PyResult<PyObject> {
    let info = py
        .allow_threads(|| vault_core::sha256_file_info(&vault_root, &path))
        .map_err(|err| {
            let msg = format!("{err:#}");
            match err
                .downcast_ref::<std::io::Error>()
                .map(std::io::Error::kind)
            {
                Some(ErrorKind::NotFound) => PyFileNotFoundError::new_err(msg),
                Some(ErrorKind::PermissionDenied) => PyPermissionError::new_err(msg),
                _ => PyOSError::new_err(msg),
            }
        })?;
    sha_info_to_pydict(py, info)
}

/// Resolve a file path, stem, wikilink, or `file_id` to an absolute path string.
#[pyfunction]
fn resolve_target_path(py: Python<'_>, vault_root: PathBuf, target: &str) -> PyResult<String> {
    let resolved = py
        .allow_threads(|| vault_core::resolve_target_path(&vault_root, target, None))
        .map_err(|err| PyFileNotFoundError::new_err(format!("{err:#}")))?;
    Ok(resolved.to_string_lossy().into_owned())
}

/// Parallel Rayon scan of vault `file_id` -> vault-relative POSIX path mapping.
#[pyfunction]
fn scan_file_id_index(py: Python<'_>, vault_root: PathBuf) -> PyResult<HashMap<String, String>> {
    let index = py.allow_threads(|| vault_core::scan_file_id_index(&vault_root));
    Ok(index)
}

/// Scan `.note.md` entries under `941.raw` matching `,.py.graph.color-and-map.py::scan_vault`.
#[pyfunction]
#[pyo3(signature = (vault_root, parse_links = false))]
fn scan_vault_graph(py: Python<'_>, vault_root: PathBuf, parse_links: bool) -> PyResult<PyObject> {
    let notes = py.allow_threads(|| vault_audit::scan_vault_graph(&vault_root, parse_links));
    let out = PyDict::new(py);
    for (rel, entry) in notes {
        out.set_item(rel, graph_entry_to_pydict(py, entry)?)?;
    }
    Ok(out.into_any().unbind())
}

/// Compute raw/surface folder fingerprints `(folder_fp_dict, stray_dirs_list)` for `raw-guard`.
#[pyfunction]
fn compute_raw_guard_fingerprint(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let fp = py.allow_threads(|| vault_audit::compute_raw_guard_fingerprint(&vault_root));
    let folder_fp_dict = PyDict::new(py);
    for (rel_dir, (md_count, max_mt_ns)) in fp.folder_fp {
        folder_fp_dict.set_item(rel_dir, (md_count, max_mt_ns))?;
    }
    let stray_dirs_list = PyList::new(py, fp.stray_dirs)?;
    Ok((folder_fp_dict, stray_dirs_list)
        .into_pyobject(py)?
        .into_any()
        .unbind())
}

/// Audit required YAML frontmatter keys across target paths.
#[pyfunction]
#[pyo3(signature = (vault_root, targets, include_folder_notes = false))]
fn audit_yaml_required(
    py: Python<'_>,
    vault_root: PathBuf,
    targets: Vec<PathBuf>,
    include_folder_notes: bool,
) -> PyResult<PyObject> {
    let issues = py.allow_threads(|| {
        vault_audit::audit_yaml_required(&vault_root, &targets, include_folder_notes)
    });
    let mut dicts = Vec::with_capacity(issues.len());
    for issue in issues {
        dicts.push(yaml_issue_to_pydict(py, issue)?);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Fast multi-core ruskill compliance audit returning a summary report dictionary.
#[pyfunction]
#[pyo3(signature = (vault_root, limit = 0))]
fn audit_ruskill_fast(py: Python<'_>, vault_root: PathBuf, limit: usize) -> PyResult<PyObject> {
    let report = py.allow_threads(|| vault_audit::audit_ruskill_fast(&vault_root, limit));
    ruskill_report_to_pydict(py, report)
}

/// Phase 2: Check 4-element AGENTS.md spine contract.
#[pyfunction]
fn check_agents_map(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::check_agents_map(&vault_root));
    agents_map_to_pydict(py, rep)
}

/// Phase 2: Rayon-parallel global safe vault string replacement & rename.
#[pyfunction]
#[pyo3(signature = (vault_root, scope, old, new, dry = true, do_content = true, do_names = true, skip_logs = true, include_protected = false))]
#[allow(clippy::too_many_arguments)]
fn run_rename_vault_one(
    py: Python<'_>,
    vault_root: PathBuf,
    scope: PathBuf,
    old: &str,
    new: &str,
    dry: bool,
    do_content: bool,
    do_names: bool,
    skip_logs: bool,
    include_protected: bool,
) -> PyResult<PyObject> {
    let old_s = old.to_string();
    let new_s = new.to_string();
    let res = py.allow_threads(|| {
        vault_audit::run_rename_vault_one(
            &vault_root,
            &scope,
            &old_s,
            &new_s,
            dry,
            do_content,
            do_names,
            skip_logs,
            include_protected,
        )
    });
    rename_result_to_pydict(py, res)
}

/// Phase 2: Parallel 500.Hub KPI counters, practice scores, and daily mtime heatmap scan.
#[pyfunction]
#[pyo3(signature = (vault_root, today_str, activity_days = 182, now_epoch_secs = 0.0, tz_offset_secs = 32400))]
fn collect_home_dashboard_stats(
    py: Python<'_>,
    vault_root: PathBuf,
    today_str: &str,
    activity_days: i64,
    now_epoch_secs: f64,
    tz_offset_secs: i64,
) -> PyResult<PyObject> {
    let today_s = today_str.to_string();
    let stats = py.allow_threads(|| {
        vault_audit::collect_home_dashboard_stats(
            &vault_root,
            &today_s,
            activity_days,
            now_epoch_secs,
            tz_offset_secs,
        )
    });
    home_stats_to_pydict(py, stats)
}

/// Phase 2: Parallel scan of `.md` files modified since `cutoff_epoch_secs` for incremental registry sync.
#[pyfunction]
fn scan_md_modified_since(
    py: Python<'_>,
    vault_root: PathBuf,
    cutoff_epoch_secs: f64,
) -> PyResult<PyObject> {
    let hits =
        py.allow_threads(|| vault_audit::scan_md_modified_since(&vault_root, cutoff_epoch_secs));
    let mut dicts = Vec::with_capacity(hits.len());
    for hit in hits {
        dicts.push(modified_hit_to_pydict(py, hit)?);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Phase 2: Parallel frontmatter `file_id` + `title` metadata scan for registry path refresh.
#[pyfunction]
fn scan_live_file_metadata(
    py: Python<'_>,
    vault_root: PathBuf,
    exts: Vec<String>,
) -> PyResult<PyObject> {
    let metas = py.allow_threads(|| vault_audit::scan_live_file_metadata(&vault_root, &exts));
    let mut dicts = Vec::with_capacity(metas.len());
    for meta in metas {
        dicts.push(live_file_meta_to_pydict(py, meta)?);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Phase 2: Parallel `parents[N]` root-escape detector for `sentinel.py`.
#[pyfunction]
fn scan_parent_depth_bugs(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let hits = py.allow_threads(|| vault_audit::scan_parent_depth_bugs(&vault_root));
    let mut dicts = Vec::with_capacity(hits.len());
    for hit in hits {
        dicts.push(parent_depth_hit_to_pydict(py, hit)?);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Phase 2: Multi-core Rayon literal/regex search across vault text/code files.
#[pyfunction]
#[pyo3(signature = (vault_root, query, scope = None, exts = None, max_hits = 100, ignore_case = true, use_regex = false))]
#[allow(clippy::too_many_arguments)]
fn fast_grep(
    py: Python<'_>,
    vault_root: PathBuf,
    query: &str,
    scope: Option<PathBuf>,
    exts: Option<Vec<String>>,
    max_hits: usize,
    ignore_case: bool,
    use_regex: bool,
) -> PyResult<PyObject> {
    let q = query.to_string();
    let hits = py
        .allow_threads(|| {
            vault_audit::fast_grep(
                &vault_root,
                &q,
                scope.as_deref(),
                exts.as_deref(),
                max_hits,
                ignore_case,
                use_regex,
            )
        })
        .map_err(|err| PyValueError::new_err(format!("{err:#}")))?;
    let mut dicts = Vec::with_capacity(hits.len());
    for hit in hits {
        dicts.push(fast_grep_hit_to_pydict(py, hit)?);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Phase 2: Parallel audit of 912-001.py scripts adopting code-harness generators.
#[pyfunction]
fn audit_py_tools_adoption(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::audit_py_tools_adoption(&vault_root));
    py_tools_report_to_pydict(py, rep)
}

/// Phase 2: Parallel `.base` schema compliance audit.
#[pyfunction]
fn audit_base_files_fast(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::audit_base_files_fast(&vault_root));
    base_audit_report_to_pydict(py, rep)
}

/// Phase 2: Parallel 4-zone pre-scanner for zero-I/O Python parity in `audit.ruskill-and-py-tools.py`.
#[pyfunction]
fn scan_ruskill_compliance_zones(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let res = py.allow_threads(|| vault_audit::scan_ruskill_compliance_zones(&vault_root));
    ruskill_zone_scan_to_pydict(py, res)
}

fn yaml_drift_issues_to_pylist<'py>(
    py: Python<'py>,
    issues: Vec<YamlDriftIssue>,
) -> PyResult<Bound<'py, PyList>> {
    let mut rows = Vec::with_capacity(issues.len());
    for it in issues {
        let d = PyDict::new(py);
        d.set_item(intern!(py, "code"), it.code)?;
        d.set_item(intern!(py, "severity"), it.severity)?;
        d.set_item(intern!(py, "path"), it.path)?;
        d.set_item(intern!(py, "detail"), it.detail)?;
        rows.push(d);
    }
    PyList::new(py, rows)
}

fn yaml_drift_report_to_pydict(py: Python<'_>, rep: YamlDriftScanReport) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item(intern!(py, "ok"), rep.ok)?;
    dict.set_item(intern!(py, "errors_count"), rep.errors_count)?;
    dict.set_item(intern!(py, "warnings_count"), rep.warnings_count)?;
    dict.set_item(
        intern!(py, "existing_file_ids_count"),
        rep.existing_file_ids_count,
    )?;
    dict.set_item(intern!(py, "md_indexed_count"), rep.md_indexed_count)?;
    dict.set_item(intern!(py, "frames_count"), rep.frames_count)?;
    dict.set_item(intern!(py, "scanned_files"), rep.scanned_files)?;
    dict.set_item(intern!(py, "max_relation_ids"), rep.max_relation_ids)?;
    dict.set_item(intern!(py, "modularize_retired"), rep.modularize_retired)?;
    dict.set_item(
        intern!(py, "missing_modularize_file_ids"),
        PyList::new(py, rep.missing_modularize_file_ids)?,
    )?;
    dict.set_item(
        intern!(py, "vault_rule_missing_fields"),
        PyList::new(py, rep.vault_rule_missing_fields)?,
    )?;

    let rf = PyDict::new(py);
    rf.set_item(
        intern!(py, "form_active_in_frame_all"),
        rep.retired_form_detail.form_active_in_frame_all,
    )?;
    rf.set_item(
        intern!(py, "form_deprecated"),
        rep.retired_form_detail.form_deprecated,
    )?;
    rf.set_item(
        intern!(py, "form_renamed_to_type"),
        rep.retired_form_detail.form_renamed_to_type,
    )?;
    dict.set_item(intern!(py, "retired_form_detail"), rf)?;

    let frames_dict = PyDict::new(py);
    for (fname, fd) in rep.frame_details {
        let fdd = PyDict::new(py);
        fdd.set_item(intern!(py, "frame"), fd.frame)?;
        fdd.set_item(intern!(py, "path"), fd.path)?;
        fdd.set_item(intern!(py, "keys"), PyList::new(py, fd.keys)?)?;
        fdd.set_item(intern!(py, "coverage"), fd.coverage)?;
        fdd.set_item(intern!(py, "exists"), fd.exists)?;
        let mut fr_list = Vec::with_capacity(fd.field_rules.len());
        for fr in fd.field_rules {
            let frd = PyDict::new(py);
            frd.set_item(intern!(py, "frame"), fr.frame)?;
            frd.set_item(intern!(py, "key"), fr.key)?;
            frd.set_item(intern!(py, "rule_stem"), fr.rule_stem)?;
            frd.set_item(intern!(py, "rule_path"), fr.rule_path)?;
            frd.set_item(intern!(py, "exists"), fr.exists)?;
            fr_list.push(frd);
        }
        fdd.set_item(intern!(py, "field_rules"), PyList::new(py, fr_list)?)?;
        frames_dict.set_item(fname, fdd)?;
    }
    dict.set_item(intern!(py, "frame_details"), frames_dict)?;

    let mut placements_list = Vec::with_capacity(rep.rule_placements.len());
    for rp in rep.rule_placements {
        let rpd = PyDict::new(py);
        rpd.set_item(intern!(py, "frame"), rp.frame)?;
        rpd.set_item(intern!(py, "key"), rp.key)?;
        rpd.set_item(intern!(py, "rule_stem"), rp.rule_stem)?;
        rpd.set_item(intern!(py, "rule_path"), rp.rule_path)?;
        rpd.set_item(intern!(py, "exists"), rp.exists)?;
        placements_list.push(rpd);
    }
    dict.set_item(
        intern!(py, "rule_placements"),
        PyList::new(py, placements_list)?,
    )?;

    let mut heading_rows = Vec::with_capacity(rep.heading_mismatches.len());
    for hr in rep.heading_mismatches {
        let hrd = PyDict::new(py);
        hrd.set_item(intern!(py, "path"), hr.path)?;
        hrd.set_item(intern!(py, "count"), hr.count)?;
        let mut items = Vec::with_capacity(hr.issues.len());
        for hi in hr.issues {
            let hid = PyDict::new(py);
            hid.set_item(intern!(py, "line"), hi.line)?;
            hid.set_item(intern!(py, "heading"), hi.heading)?;
            hid.set_item(intern!(py, "problem"), hi.problem)?;
            items.push(hid);
        }
        hrd.set_item(intern!(py, "issues"), PyList::new(py, items)?)?;
        heading_rows.push(hrd);
    }
    dict.set_item(
        intern!(py, "heading_mismatches"),
        PyList::new(py, heading_rows)?,
    )?;

    let mut rel_rows = Vec::with_capacity(rep.relation_mismatches.len());
    for rr in rep.relation_mismatches {
        let rrd = PyDict::new(py);
        rrd.set_item(intern!(py, "path"), rr.path)?;
        rrd.set_item(intern!(py, "count"), rr.count)?;
        let mut items = Vec::with_capacity(rr.mismatches.len());
        for ri in rr.mismatches {
            let rid = PyDict::new(py);
            rid.set_item(intern!(py, "target"), ri.target)?;
            rid.set_item(intern!(py, "expected"), ri.expected)?;
            rid.set_item(intern!(py, "field"), ri.field)?;
            items.push(rid);
        }
        rrd.set_item(intern!(py, "mismatches"), PyList::new(py, items)?)?;
        rel_rows.push(rrd);
    }
    dict.set_item(
        intern!(py, "relation_mismatches"),
        PyList::new(py, rel_rows)?,
    )?;

    let rc = PyDict::new(py);
    rc.set_item(intern!(py, "path"), rep.required_check_detail.path)?;
    rc.set_item(intern!(py, "exists"), rep.required_check_detail.exists)?;
    rc.set_item(
        intern!(py, "stale_frame_path"),
        rep.required_check_detail.stale_frame_path,
    )?;
    rc.set_item(
        intern!(py, "required"),
        PyList::new(py, rep.required_check_detail.required)?,
    )?;
    rc.set_item(
        intern!(py, "missing_required_from_vault_frame"),
        PyList::new(
            py,
            rep.required_check_detail.missing_required_from_vault_frame,
        )?,
    )?;
    dict.set_item(intern!(py, "required_check_detail"), rc)?;

    dict.set_item(
        intern!(py, "retired_form_issues"),
        yaml_drift_issues_to_pylist(py, rep.retired_form_issues)?,
    )?;
    dict.set_item(
        intern!(py, "frame_coverage_issues"),
        yaml_drift_issues_to_pylist(py, rep.frame_coverage_issues)?,
    )?;
    dict.set_item(
        intern!(py, "modularize_issues"),
        yaml_drift_issues_to_pylist(py, rep.modularize_issues)?,
    )?;
    dict.set_item(
        intern!(py, "heading_issues"),
        yaml_drift_issues_to_pylist(py, rep.heading_issues)?,
    )?;
    dict.set_item(
        intern!(py, "relation_issues"),
        yaml_drift_issues_to_pylist(py, rep.relation_issues)?,
    )?;
    dict.set_item(
        intern!(py, "required_check_issues"),
        yaml_drift_issues_to_pylist(py, rep.required_check_issues)?,
    )?;
    dict.set_item(
        intern!(py, "all_issues"),
        yaml_drift_issues_to_pylist(py, rep.all_issues)?,
    )?;
    Ok(dict.into_any().unbind())
}

/// Phase 2 Coarse-FFI: Complete 4-zone ruskill compliance + `.base` audit executed 100% in Rust.
#[pyfunction]
#[pyo3(signature = (vault_root, limit = 0))]
fn audit_ruskill_compliance_complete(
    py: Python<'_>,
    vault_root: PathBuf,
    limit: usize,
) -> PyResult<PyObject> {
    let rep =
        py.allow_threads(|| vault_audit::audit_ruskill_compliance_complete(&vault_root, limit));
    ruskill_complete_to_pydict(py, rep)
}

/// Wave-1 Coarse-FFI: Complete YAML frame, rule coverage, heading numbers, and relation ID drift audit.
#[pyfunction]
#[pyo3(signature = (vault_root, max_relation_ids = 3))]
fn scan_yaml_rule_drift(
    py: Python<'_>,
    vault_root: PathBuf,
    max_relation_ids: usize,
) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::scan_yaml_rule_drift(&vault_root, max_relation_ids));
    yaml_drift_report_to_pydict(py, rep)
}

fn str_map_to_pydict<'py>(
    py: Python<'py>,
    map: HashMap<String, String>,
) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    for (k, v) in map {
        d.set_item(k, v)?;
    }
    Ok(d)
}

fn str_set_to_pyset<'py>(py: Python<'py>, set: HashSet<String>) -> PyResult<Bound<'py, PySet>> {
    PySet::new(py, set)
}

fn vault_live_index_to_pydict<'py>(
    py: Python<'py>,
    idx: VaultLiveIndexSnapshot,
) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(intern!(py, "vault_root"), idx.vault_root)?;
    d.set_item(intern!(py, "indexed_files"), idx.indexed_files)?;
    d.set_item(intern!(py, "indexed_md_files"), idx.indexed_md_files)?;
    d.set_item(intern!(py, "indexed_file_ids"), idx.indexed_file_ids)?;
    d.set_item(
        intern!(py, "md_stems"),
        str_map_to_pydict(py, idx.md_stems)?,
    )?;
    d.set_item(
        intern!(py, "md_stems_cf"),
        str_map_to_pydict(py, idx.md_stems_cf)?,
    )?;
    d.set_item(
        intern!(py, "rel_paths"),
        str_set_to_pyset(py, idx.rel_paths)?,
    )?;
    d.set_item(
        intern!(py, "rel_paths_cf"),
        str_set_to_pyset(py, idx.rel_paths_cf)?,
    )?;
    d.set_item(
        intern!(py, "asset_names"),
        str_set_to_pyset(py, idx.asset_names)?,
    )?;
    d.set_item(
        intern!(py, "asset_names_cf"),
        str_set_to_pyset(py, idx.asset_names_cf)?,
    )?;
    d.set_item(
        intern!(py, "folder_names"),
        str_set_to_pyset(py, idx.folder_names)?,
    )?;
    d.set_item(
        intern!(py, "fid_to_stem"),
        str_map_to_pydict(py, idx.fid_to_stem)?,
    )?;
    d.set_item(
        intern!(py, "stem_to_fid"),
        str_map_to_pydict(py, idx.stem_to_fid)?,
    )?;
    Ok(d)
}

fn outlink_scan_report_to_pydict<'py>(
    py: Python<'py>,
    rep: OutlinkScanReport,
) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(intern!(py, "indexed_files"), rep.indexed_files)?;
    d.set_item(intern!(py, "indexed_md_files"), rep.indexed_md_files)?;
    d.set_item(intern!(py, "indexed_file_ids"), rep.indexed_file_ids)?;
    d.set_item(intern!(py, "scanned_md_files"), rep.scanned_md_files)?;
    d.set_item(intern!(py, "clean_files"), rep.clean_files)?;
    d.set_item(intern!(py, "dirty_files_count"), rep.dirty_files_count)?;
    d.set_item(intern!(py, "total_ghost_links"), rep.total_ghost_links)?;
    d.set_item(
        intern!(py, "total_missing_ids_outlink"),
        rep.total_missing_ids_outlink,
    )?;
    d.set_item(
        intern!(py, "total_stale_ids_outlink"),
        rep.total_stale_ids_outlink,
    )?;
    d.set_item(
        intern!(py, "total_stale_comment_ids_outlink"),
        rep.total_stale_comment_ids_outlink,
    )?;

    let mut finding_dicts = Vec::with_capacity(rep.findings.len());
    for f in rep.findings {
        let fd = PyDict::new(py);
        fd.set_item(intern!(py, "rel_path"), f.rel_path)?;
        let mut ghosts = Vec::with_capacity(f.ghost_links.len());
        for g in f.ghost_links {
            let gd = PyDict::new(py);
            gd.set_item(intern!(py, "location"), g.location)?;
            gd.set_item(intern!(py, "raw_target"), g.raw_target)?;
            gd.set_item(intern!(py, "normalized_target"), g.normalized_target)?;
            gd.set_item(intern!(py, "line_no"), g.line_no)?;
            gd.set_item(intern!(py, "context_snippet"), g.context_snippet)?;
            ghosts.push(gd);
        }
        fd.set_item(intern!(py, "ghost_links"), PyList::new(py, ghosts)?)?;
        fd.set_item(
            intern!(py, "missing_ids_outlink"),
            PyList::new(py, f.missing_ids_outlink)?,
        )?;
        fd.set_item(
            intern!(py, "stale_ids_outlink"),
            PyList::new(py, f.stale_ids_outlink)?,
        )?;
        fd.set_item(
            intern!(py, "stale_comment_ids_outlink"),
            PyList::new(py, f.stale_comment_ids_outlink)?,
        )?;
        fd.set_item(
            intern!(py, "duplicate_ids_outlink"),
            PyList::new(py, f.duplicate_ids_outlink)?,
        )?;
        fd.set_item(intern!(py, "needs_heal"), f.needs_heal)?;
        finding_dicts.push(fd);
    }
    d.set_item(intern!(py, "findings"), PyList::new(py, finding_dicts)?)?;
    Ok(d)
}

fn outlink_index_and_scan_to_pydict(
    py: Python<'_>,
    res: OutlinkIndexAndScanResult,
) -> PyResult<PyObject> {
    let d = PyDict::new(py);
    d.set_item(
        intern!(py, "index"),
        vault_live_index_to_pydict(py, res.index)?,
    )?;
    d.set_item(
        intern!(py, "report"),
        outlink_scan_report_to_pydict(py, res.report)?,
    )?;
    d.set_item(
        intern!(py, "dirty_rel_paths"),
        PyList::new(py, res.dirty_rel_paths)?,
    )?;
    Ok(d.into_any().unbind())
}

/// Wave-1 Coarse-FFI: Build the live vault file/stem/asset/file_id index snapshot in Rust.
#[pyfunction]
fn build_live_vault_index(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let idx = py.allow_threads(|| vault_audit::build_live_vault_index(&vault_root));
    Ok(vault_live_index_to_pydict(py, idx)?.into_any().unbind())
}

/// Wave-1 Coarse-FFI: Scan vault markdown files in parallel for ghost links and stale ids_outlink.
#[pyfunction]
#[pyo3(signature = (vault_root, target_path = None, min_mtime_ns = None))]
fn scan_vault_outlinks(
    py: Python<'_>,
    vault_root: PathBuf,
    target_path: Option<PathBuf>,
    min_mtime_ns: Option<u128>,
) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| {
        vault_audit::scan_vault_outlinks(&vault_root, target_path.as_deref(), min_mtime_ns)
    });
    Ok(outlink_scan_report_to_pydict(py, rep)?.into_any().unbind())
}

/// Wave-1 Coarse-FFI: Single-call combined live vault index + parallel dirty-file outlink scanner.
#[pyfunction]
#[pyo3(signature = (vault_root, target_path = None, min_mtime_ns = None))]
fn scan_outlink_index_and_dirty_paths(
    py: Python<'_>,
    vault_root: PathBuf,
    target_path: Option<PathBuf>,
    min_mtime_ns: Option<u128>,
) -> PyResult<PyObject> {
    let res = py.allow_threads(|| {
        vault_audit::scan_outlink_index_and_dirty_paths(
            &vault_root,
            target_path.as_deref(),
            min_mtime_ns,
        )
    });
    outlink_index_and_scan_to_pydict(py, res)
}

/// Wave-2 Coarse-FFI: Build vault filename/stem index in parallel Rust for path-healer.
#[pyfunction]
#[pyo3(signature = (vault_root, skip_dirs = None))]
fn build_vault_filename_index(
    py: Python<'_>,
    vault_root: PathBuf,
    skip_dirs: Option<Vec<String>>,
) -> PyResult<PyObject> {
    let skips = skip_dirs.unwrap_or_default();
    let res = py.allow_threads(|| vault_audit::build_vault_filename_index(&vault_root, &skips));
    let out = PyDict::new(py);
    for (k, vals) in res.entries {
        out.set_item(k, PyList::new(py, vals)?)?;
    }
    Ok(out.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel prefilter scan of 910.codey for stale-path candidates (zero false negatives).
#[pyfunction]
#[pyo3(signature = (vault_root, skip_dirs, protected_names, needles))]
fn scan_path_healer_codey_dirty(
    py: Python<'_>,
    vault_root: PathBuf,
    skip_dirs: Vec<String>,
    protected_names: Vec<String>,
    needles: Vec<String>,
) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| {
        vault_audit::scan_path_healer_codey_dirty(
            &vault_root,
            &skip_dirs,
            &protected_names,
            &needles,
        )
    });
    let d = PyDict::new(py);
    d.set_item(intern!(py, "scanned_files"), rep.scanned_files)?;
    d.set_item(
        intern!(py, "dirty_rel_paths"),
        PyList::new(py, rep.dirty_rel_paths)?,
    )?;
    d.set_item(intern!(py, "skipped_protected"), rep.skipped_protected)?;
    Ok(d.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel 3-checkpoint surface asset missing detector for recovery-harness.
#[pyfunction]
#[pyo3(signature = (vault_root, domain_rel = ""))]
fn scan_recovery_surface_assets(
    py: Python<'_>,
    vault_root: PathBuf,
    domain_rel: &str,
) -> PyResult<PyObject> {
    let dom = domain_rel.to_string();
    let rep = py.allow_threads(|| vault_audit::scan_recovery_surface_assets(&vault_root, &dom));
    let d = PyDict::new(py);
    let mut stubs = Vec::with_capacity(rep.missing_from_raw_stubs.len());
    for it in rep.missing_from_raw_stubs {
        let item = PyDict::new(py);
        item.set_item(intern!(py, "stub_rel"), it.stub_rel)?;
        item.set_item(intern!(py, "expected_surface_rel"), it.expected_surface_rel)?;
        stubs.push(item);
    }
    let mut misrouted = Vec::with_capacity(rep.misrouted_raw_binaries.len());
    for it in rep.misrouted_raw_binaries {
        let item = PyDict::new(py);
        item.set_item(intern!(py, "raw_rel"), it.raw_rel)?;
        item.set_item(intern!(py, "expected_surface_rel"), it.expected_surface_rel)?;
        misrouted.push(item);
    }
    let mut orphans = Vec::with_capacity(rep.orphan_pdf_annots.len());
    for it in rep.orphan_pdf_annots {
        let item = PyDict::new(py);
        item.set_item(intern!(py, "annot_rel"), it.annot_rel)?;
        item.set_item(intern!(py, "expected_surface_rel"), it.expected_surface_rel)?;
        orphans.push(item);
    }
    d.set_item(
        intern!(py, "missing_from_raw_stubs"),
        PyList::new(py, stubs)?,
    )?;
    d.set_item(
        intern!(py, "misrouted_raw_binaries"),
        PyList::new(py, misrouted)?,
    )?;
    d.set_item(intern!(py, "orphan_pdf_annots"), PyList::new(py, orphans)?)?;
    Ok(d.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel PDF annotation sidecar & checkpoint pointer audit for recovery-harness.
#[pyfunction]
fn scan_pdf_annot_sidecars(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::scan_pdf_annot_sidecars(&vault_root));
    let d = PyDict::new(py);
    d.set_item(
        intern!(py, "relocated_from_raw_rels"),
        PyList::new(py, rep.relocated_from_raw_rels)?,
    )?;
    d.set_item(
        intern!(py, "dirty_sidecar_rels"),
        PyList::new(py, rep.dirty_sidecar_rels)?,
    )?;
    d.set_item(
        intern!(py, "dirty_checkpoint_rels"),
        PyList::new(py, rep.dirty_checkpoint_rels)?,
    )?;
    let canon = PyDict::new(py);
    for (k, v) in rep.canonical_by_pdf_name {
        canon.set_item(k, v)?;
    }
    d.set_item(intern!(py, "canonical_by_pdf_name"), canon)?;
    Ok(d.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel Obsidian .base folded-filter repair scanner for recovery-harness.
#[pyfunction]
fn scan_bases_needing_repair(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::scan_bases_needing_repair(&vault_root));
    let d = PyDict::new(py);
    d.set_item(intern!(py, "scanned_bases"), rep.scanned_bases)?;
    d.set_item(
        intern!(py, "dirty_base_rels"),
        PyList::new(py, rep.dirty_base_rels)?,
    )?;
    Ok(d.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel wikilink & missing file_id auditor (exact parity with ,.code-harness.id.py::audit_note_links).
#[pyfunction]
fn audit_note_links_fast(py: Python<'_>, root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::audit_note_links_fast(&root));
    let d = PyDict::new(py);
    d.set_item(intern!(py, "missing_target"), rep.missing_target)?;
    d.set_item(intern!(py, "multiple"), rep.multiple)?;
    d.set_item(intern!(py, "broken"), rep.broken)?;
    d.set_item(intern!(py, "missing_file_id"), rep.missing_file_id)?;
    let missing_d = PyDict::new(py);
    for (k, vals) in rep.missing {
        missing_d.set_item(k, PyList::new(py, vals)?)?;
    }
    let mult_d = PyDict::new(py);
    for (k, vals) in rep.multiple_map {
        mult_d.set_item(k, PyList::new(py, vals)?)?;
    }
    d.set_item(intern!(py, "missing"), missing_d)?;
    d.set_item(intern!(py, "multiple_map"), mult_d)?;
    d.set_item(intern!(py, "notes"), PyList::new(py, rep.notes)?)?;
    Ok(d.into_any().unbind())
}

/// Wave-2 Coarse-FFI: Parallel frontmatter key + markdown alias extractor (exact parity with ,.code-harness.id.py).
#[pyfunction]
fn scan_id_frontmatter_and_aliases(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let rep = py.allow_threads(|| vault_audit::scan_id_frontmatter_and_aliases(&vault_root));
    let d = PyDict::new(py);
    let fk = PyDict::new(py);
    for (k, v) in rep.frontmatter_key_by_fid {
        fk.set_item(k, v)?;
    }
    let ma = PyDict::new(py);
    for (k, v) in rep.md_alias_by_fid {
        ma.set_item(k, v)?;
    }
    d.set_item(intern!(py, "frontmatter_key_by_fid"), fk)?;
    d.set_item(intern!(py, "md_alias_by_fid"), ma)?;
    Ok(d.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Non-symlink markdown catalog & unique parent dir_mtimes scanner for Spe-chan chat.
#[pyfunction]
fn scandir_markdown_catalog(
    py: Python<'_>,
    vault_root: PathBuf,
    roots: Vec<String>,
    skip_parts: Vec<String>,
) -> PyResult<PyObject> {
    let res = py
        .allow_threads(|| vault_audit::scandir_markdown_catalog(&vault_root, &roots, &skip_parts));
    let d = PyDict::new(py);
    let files_tuples: Vec<(String, String, String, String, u128, u64)> = res
        .files
        .into_iter()
        .map(|f| (f.rel_path, f.stem, f.name, f.parent_rel, f.mtime_ns, f.size))
        .collect();
    d.set_item(intern!(py, "files"), PyList::new(py, files_tuples)?)?;
    let dm = PyDict::new(py);
    for (k, v) in res.dir_mtimes {
        dm.set_item(k, v)?;
    }
    d.set_item(intern!(py, "dir_mtimes"), dm)?;
    Ok(d.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Zero-copy Rust 4-field BM25F CSR inverted index compiler returning raw LE binary buffers.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn build_bm25f_csr(
    py: Python<'_>,
    doc_ids_blobs: &Bound<'_, PyList>,
    doc_vals_blobs: &Bound<'_, PyList>,
    doc_dls: Vec<(u32, u32, u32, u32)>,
    n_vocab: usize,
    field_weights: (f64, f64, f64, f64),
    b: f64,
    b_body: f64,
) -> PyResult<PyObject> {
    // Zero-copy PyBytes slice extraction avoids PyO3's O(N_bytes) Python int iterator on Vec<Vec<u8>>!
    let mut id_holders: Vec<Bound<'_, PyBytes>> = Vec::with_capacity(doc_ids_blobs.len());
    for item in doc_ids_blobs.iter() {
        id_holders.push(item.downcast_into::<PyBytes>()?);
    }
    let mut val_holders: Vec<Bound<'_, PyBytes>> = Vec::with_capacity(doc_vals_blobs.len());
    for item in doc_vals_blobs.iter() {
        val_holders.push(item.downcast_into::<PyBytes>()?);
    }
    let id_slices: Vec<&[u8]> = id_holders.iter().map(|b| b.as_bytes()).collect();
    let val_slices: Vec<&[u8]> = val_holders.iter().map(|b| b.as_bytes()).collect();

    let res = vault_audit::build_bm25f_csr(
        &id_slices,
        &val_slices,
        &doc_dls,
        n_vocab,
        field_weights,
        b,
        b_body,
    );
    let d = PyDict::new(py);
    d.set_item(
        intern!(py, "active_tids"),
        PyList::new(py, res.active_tids)?,
    )?;
    d.set_item(intern!(py, "indptr"), PyBytes::new(py, &res.indptr_bytes))?;
    d.set_item(
        intern!(py, "flat_docs"),
        PyBytes::new(py, &res.flat_docs_bytes),
    )?;
    d.set_item(
        intern!(py, "flat_packed"),
        PyBytes::new(py, &res.flat_packed_bytes),
    )?;
    d.set_item(intern!(py, "nw0"), PyList::new(py, res.nw0)?)?;
    d.set_item(intern!(py, "nw1"), PyList::new(py, res.nw1)?)?;
    d.set_item(intern!(py, "nw2"), PyList::new(py, res.nw2)?)?;
    d.set_item(intern!(py, "nw3"), PyList::new(py, res.nw3)?)?;
    Ok(d.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Parallel 4-phase vault folder topology & markdown metadata batch scanner for llm-wiki.engine.py.
#[pyfunction]
fn scan_llm_wiki_vault_batch(
    py: Python<'_>,
    vault_root: PathBuf,
    top_domains: Vec<(String, String, String)>,
    raw_domains: Vec<String>,
    skip_dirs: Vec<String>,
    raw_skip_subdirs: Vec<String>,
) -> PyResult<PyObject> {
    let batch = py.allow_threads(|| {
        vault_audit::scan_llm_wiki_vault_batch(
            &vault_root,
            &top_domains,
            &raw_domains,
            &skip_dirs,
            &raw_skip_subdirs,
        )
    });
    let out = PyDict::new(py);

    let mut folder_dicts = Vec::with_capacity(batch.folders.len());
    for f in batch.folders {
        let fd = PyDict::new(py);
        fd.set_item(intern!(py, "rel_dir"), f.rel_dir)?;
        fd.set_item(intern!(py, "name"), f.name)?;
        fd.set_item(intern!(py, "depth"), f.depth)?;
        fd.set_item(intern!(py, "top_domain"), f.top_domain)?;
        fd.set_item(intern!(py, "domain_slug"), f.domain_slug)?;
        fd.set_item(intern!(py, "wiki_subfolder"), f.wiki_subfolder)?;
        fd.set_item(intern!(py, "folder_note_rel"), f.folder_note_rel)?;
        fd.set_item(intern!(py, "folder_note_id"), f.folder_note_id)?;
        fd.set_item(intern!(py, "has_folder_note"), f.has_folder_note)?;
        fd.set_item(intern!(py, "md_count"), f.md_count)?;
        fd.set_item(intern!(py, "other_count"), f.other_count)?;
        fd.set_item(intern!(py, "direct_other_count"), f.direct_other_count)?;
        fd.set_item(
            intern!(py, "other_files_meta"),
            PyList::new(py, f.other_files_meta)?,
        )?;
        fd.set_item(
            intern!(py, "other_sample"),
            PyList::new(py, f.other_sample)?,
        )?;
        fd.set_item(intern!(py, "total_files"), f.total_files)?;
        fd.set_item(intern!(py, "max_mtime_secs"), f.max_mtime_secs)?;
        folder_dicts.push(fd);
    }
    out.set_item(intern!(py, "folders"), PyList::new(py, folder_dicts)?)?;

    let mut md_dicts = Vec::with_capacity(batch.md_files.len());
    for m in batch.md_files {
        let md = PyDict::new(py);
        md.set_item(intern!(py, "rel_path"), m.rel_path)?;
        md.set_item(intern!(py, "logical_rel_path"), m.logical_rel_path)?;
        md.set_item(intern!(py, "name"), m.name)?;
        md.set_item(intern!(py, "stem"), m.stem)?;
        md.set_item(intern!(py, "parent_rel"), m.parent_rel)?;
        md.set_item(intern!(py, "top_domain"), m.top_domain)?;
        md.set_item(intern!(py, "domain_slug"), m.domain_slug)?;
        md.set_item(intern!(py, "wiki_subfolder"), m.wiki_subfolder)?;
        md.set_item(intern!(py, "file_id"), m.file_id)?;
        md.set_item(intern!(py, "title"), m.title)?;
        md.set_item(intern!(py, "raw_type"), PyList::new(py, m.raw_type)?)?;
        md.set_item(
            intern!(py, "raw_category"),
            PyList::new(py, m.raw_category)?,
        )?;
        md.set_item(intern!(py, "raw_tags"), PyList::new(py, m.raw_tags)?)?;
        md.set_item(intern!(py, "raw_target"), PyList::new(py, m.raw_target)?)?;
        md.set_item(intern!(py, "raw_space"), PyList::new(py, m.raw_space)?)?;
        md.set_item(
            intern!(py, "raw_personality"),
            PyList::new(py, m.raw_personality)?,
        )?;
        md.set_item(intern!(py, "raw_matter"), PyList::new(py, m.raw_matter)?)?;
        md.set_item(intern!(py, "raw_energy"), PyList::new(py, m.raw_energy)?)?;
        md.set_item(intern!(py, "raw_method"), PyList::new(py, m.raw_method)?)?;
        md.set_item(intern!(py, "raw_form"), PyList::new(py, m.raw_form)?)?;
        md.set_item(intern!(py, "raw_info"), PyList::new(py, m.raw_info)?)?;
        md.set_item(intern!(py, "source_heading"), m.source_heading)?;
        md.set_item(
            intern!(py, "source_bullets"),
            PyList::new(py, m.source_bullets)?,
        )?;
        md.set_item(intern!(py, "ids_outlink"), PyList::new(py, m.ids_outlink)?)?;
        md.set_item(intern!(py, "wikilinks"), PyList::new(py, m.wikilinks)?)?;
        md.set_item(intern!(py, "py_refs"), PyList::new(py, m.py_refs)?)?;
        md.set_item(intern!(py, "headings"), PyList::new(py, m.headings)?)?;
        md.set_item(intern!(py, "size"), m.size)?;
        md.set_item(intern!(py, "mtime_secs"), m.mtime_secs)?;
        md_dicts.push(md);
    }
    out.set_item(intern!(py, "md_files"), PyList::new(py, md_dicts)?)?;

    Ok(out.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Parallel 942.wiki & 941.raw manifest/conflict audit pre-scanner for llm-wiki.engine.py.
#[pyfunction]
fn scan_wiki_audit_files(py: Python<'_>, vault_root: PathBuf) -> PyResult<PyObject> {
    let batch = py.allow_threads(|| vault_audit::scan_wiki_audit_files(&vault_root));
    let out = PyDict::new(py);

    let mut file_dicts = Vec::with_capacity(batch.files.len());
    for f in batch.files {
        let fd = PyDict::new(py);
        fd.set_item(intern!(py, "rel_path"), f.rel_path)?;
        fd.set_item(intern!(py, "name"), f.name)?;
        fd.set_item(intern!(py, "is_in_entities_root"), f.is_in_entities_root)?;
        fd.set_item(intern!(py, "file_id"), f.file_id)?;
        fd.set_item(intern!(py, "categories"), PyList::new(py, f.categories)?)?;
        fd.set_item(intern!(py, "types"), PyList::new(py, f.types)?)?;
        fd.set_item(
            intern!(py, "ontology_axis"),
            PyList::new(py, f.ontology_axis)?,
        )?;
        fd.set_item(intern!(py, "ontology_value"), f.ontology_value)?;
        fd.set_item(intern!(py, "ids_outlink"), PyList::new(py, f.ids_outlink)?)?;
        file_dicts.push(fd);
    }
    out.set_item(intern!(py, "files"), PyList::new(py, file_dicts)?)?;
    out.set_item(
        intern!(py, "raw_manifests"),
        PyList::new(py, batch.raw_manifests)?,
    )?;
    out.set_item(
        intern!(py, "raw_conflicts"),
        PyList::new(py, batch.raw_conflicts)?,
    )?;
    Ok(out.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Parallel code & skill slice scorer for llm-wiki.engine.py smart grep.
#[pyfunction]
#[pyo3(signature = (vault_root, search_dirs, raw_tokens, q_lower, max_candidates = 32))]
fn scan_code_and_skill_slices(
    py: Python<'_>,
    vault_root: PathBuf,
    search_dirs: Vec<String>,
    raw_tokens: Vec<String>,
    q_lower: &str,
    max_candidates: usize,
) -> PyResult<PyObject> {
    let q_low = q_lower.to_string();
    let res = py.allow_threads(|| {
        vault_audit::scan_code_and_skill_slices(
            &vault_root,
            &search_dirs,
            &raw_tokens,
            &q_low,
            max_candidates,
        )
    });
    let out = PyDict::new(py);
    out.set_item(intern!(py, "total_lines_scanned"), res.total_lines_scanned)?;

    let mut cand_dicts = Vec::with_capacity(res.candidates.len());
    for c in res.candidates {
        let cd = PyDict::new(py);
        cd.set_item(intern!(py, "rel_path"), c.rel_path)?;
        cd.set_item(intern!(py, "stem"), c.stem)?;
        cd.set_item(intern!(py, "is_py"), c.is_py)?;
        cd.set_item(intern!(py, "score"), c.score)?;
        cd.set_item(intern!(py, "best_line"), c.best_line)?;
        cd.set_item(intern!(py, "best_end"), c.best_end)?;
        cd.set_item(intern!(py, "file_lines"), c.file_lines)?;
        cd.set_item(intern!(py, "snippet"), c.snippet)?;
        cd.set_item(
            intern!(py, "matched_toks"),
            PyList::new(py, c.matched_toks)?,
        )?;
        cd.set_item(intern!(py, "content"), c.content)?;
        cand_dicts.push(cd);
    }
    out.set_item(intern!(py, "candidates"), PyList::new(py, cand_dicts)?)?;
    Ok(out.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Parallel 941.raw note scanner for rsi-engine.py.
#[pyfunction]
#[pyo3(signature = (raw_dir, excluded_dirs, need_full_body = false))]
fn scan_rsi_raw_notes(
    py: Python<'_>,
    raw_dir: PathBuf,
    excluded_dirs: Vec<String>,
    need_full_body: bool,
) -> PyResult<PyObject> {
    let recs = py.allow_threads(|| {
        vault_audit::scan_rsi_raw_notes(&raw_dir, &excluded_dirs, need_full_body)
    });
    let mut dicts = Vec::with_capacity(recs.len());
    for r in recs {
        let d = PyDict::new(py);
        d.set_item(intern!(py, "stem"), r.stem)?;
        d.set_item(intern!(py, "title"), r.title)?;
        d.set_item(intern!(py, "aliases"), PyList::new(py, r.aliases)?)?;
        d.set_item(intern!(py, "targets"), PyList::new(py, r.targets)?)?;
        d.set_item(intern!(py, "spaces"), PyList::new(py, r.spaces)?)?;
        d.set_item(intern!(py, "matters"), PyList::new(py, r.matters)?)?;
        d.set_item(intern!(py, "personality"), PyList::new(py, r.personality)?)?;
        d.set_item(intern!(py, "blob"), r.blob)?;
        dicts.push(d);
    }
    Ok(PyList::new(py, dicts)?.into_any().unbind())
}

/// Wave-3 Coarse-FFI: Parallel CUDA/cskill/subprocess opportunity pre-scanner for rsi-engine.py.
#[pyfunction]
fn scan_rsi_py_opportunities(
    py: Python<'_>,
    py_dir: PathBuf,
    cskill_dir: PathBuf,
) -> PyResult<PyObject> {
    let res = py.allow_threads(|| vault_audit::scan_rsi_py_opportunities(&py_dir, &cskill_dir));
    let out = PyDict::new(py);
    out.set_item(
        intern!(py, "cuda_missing_alloc_conf"),
        PyList::new(py, res.cuda_missing_alloc_conf)?,
    )?;
    let mut cskill_dicts = Vec::with_capacity(res.stale_or_missing_cskills.len());
    for item in res.stale_or_missing_cskills {
        let cd = PyDict::new(py);
        cd.set_item(intern!(py, "py"), item.py)?;
        cd.set_item(intern!(py, "issue"), item.issue)?;
        cskill_dicts.push(cd);
    }
    out.set_item(
        intern!(py, "stale_or_missing_cskills"),
        PyList::new(py, cskill_dicts)?,
    )?;
    out.set_item(
        intern!(py, "subprocess_candidates"),
        PyList::new(py, res.subprocess_candidates)?,
    )?;
    Ok(out.into_any().unbind())
}

#[pymodule]
fn vault_accel(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(sha256_file_info, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_target_path, m)?)?;
    m.add_function(wrap_pyfunction!(scan_file_id_index, m)?)?;
    m.add_function(wrap_pyfunction!(scan_vault_graph, m)?)?;
    m.add_function(wrap_pyfunction!(compute_raw_guard_fingerprint, m)?)?;
    m.add_function(wrap_pyfunction!(audit_yaml_required, m)?)?;
    m.add_function(wrap_pyfunction!(audit_ruskill_fast, m)?)?;
    m.add_function(wrap_pyfunction!(check_agents_map, m)?)?;
    m.add_function(wrap_pyfunction!(run_rename_vault_one, m)?)?;
    m.add_function(wrap_pyfunction!(collect_home_dashboard_stats, m)?)?;
    m.add_function(wrap_pyfunction!(scan_md_modified_since, m)?)?;
    m.add_function(wrap_pyfunction!(scan_live_file_metadata, m)?)?;
    m.add_function(wrap_pyfunction!(scan_parent_depth_bugs, m)?)?;
    m.add_function(wrap_pyfunction!(fast_grep, m)?)?;
    m.add_function(wrap_pyfunction!(audit_py_tools_adoption, m)?)?;
    m.add_function(wrap_pyfunction!(audit_base_files_fast, m)?)?;
    m.add_function(wrap_pyfunction!(scan_ruskill_compliance_zones, m)?)?;
    m.add_function(wrap_pyfunction!(audit_ruskill_compliance_complete, m)?)?;
    m.add_function(wrap_pyfunction!(scan_yaml_rule_drift, m)?)?;
    m.add_function(wrap_pyfunction!(build_live_vault_index, m)?)?;
    m.add_function(wrap_pyfunction!(scan_vault_outlinks, m)?)?;
    m.add_function(wrap_pyfunction!(scan_outlink_index_and_dirty_paths, m)?)?;
    m.add_function(wrap_pyfunction!(build_vault_filename_index, m)?)?;
    m.add_function(wrap_pyfunction!(scan_path_healer_codey_dirty, m)?)?;
    m.add_function(wrap_pyfunction!(scan_recovery_surface_assets, m)?)?;
    m.add_function(wrap_pyfunction!(scan_pdf_annot_sidecars, m)?)?;
    m.add_function(wrap_pyfunction!(scan_bases_needing_repair, m)?)?;
    m.add_function(wrap_pyfunction!(audit_note_links_fast, m)?)?;
    m.add_function(wrap_pyfunction!(scan_id_frontmatter_and_aliases, m)?)?;
    m.add_function(wrap_pyfunction!(scandir_markdown_catalog, m)?)?;
    m.add_function(wrap_pyfunction!(build_bm25f_csr, m)?)?;
    m.add_function(wrap_pyfunction!(scan_llm_wiki_vault_batch, m)?)?;
    m.add_function(wrap_pyfunction!(scan_wiki_audit_files, m)?)?;
    m.add_function(wrap_pyfunction!(scan_code_and_skill_slices, m)?)?;
    m.add_function(wrap_pyfunction!(scan_rsi_raw_notes, m)?)?;
    m.add_function(wrap_pyfunction!(scan_rsi_py_opportunities, m)?)?;
    Ok(())
}
