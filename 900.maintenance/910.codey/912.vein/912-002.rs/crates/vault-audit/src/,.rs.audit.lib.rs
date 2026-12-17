#[path = ",.rs.audit.agents-map.rs"]
pub mod agents_map;
#[path = ",.rs.audit.fast-grep.rs"]
pub mod fast_grep;
#[path = ",.rs.audit.graph-scan.rs"]
pub mod graph_scan;
#[path = ",.rs.audit.home-stats.rs"]
pub mod home_stats;
#[path = ",.rs.audit.id-scan.rs"]
pub mod id_scan;
#[path = ",.rs.audit.outlink-scan.rs"]
pub mod outlink_scan;
#[path = ",.rs.audit.path-heal-scan.rs"]
pub mod path_heal_scan;
#[path = ",.rs.audit.raw-guard-fp.rs"]
pub mod raw_guard_fp;
#[path = ",.rs.audit.recovery-scan.rs"]
pub mod recovery_scan;
#[path = ",.rs.audit.registry-scan.rs"]
pub mod registry_scan;
#[path = ",.rs.audit.rename-vault.rs"]
pub mod rename_vault;
#[path = ",.rs.audit.ruskill-audit.rs"]
pub mod ruskill_audit;
#[path = ",.rs.audit.spe-chan-scan.rs"]
pub mod spe_chan_scan;
#[path = ",.rs.audit.yaml-check.rs"]
pub mod yaml_check;
#[path = ",.rs.audit.yaml-drift.rs"]
pub mod yaml_drift;

pub use agents_map::{check_agents_map, AgentsMapReport};
pub use fast_grep::{fast_grep, FastGrepHit};
pub use home_stats::{collect_home_dashboard_stats, HomeDashboardStats};
pub use id_scan::{
    audit_note_links_fast, scan_id_frontmatter_and_aliases, IdFrontmatterScanReport,
    NoteLinksAuditReport,
};
pub use outlink_scan::{
    build_live_vault_index, scan_outlink_index_and_dirty_paths, scan_vault_outlinks,
    scan_vault_outlinks_with_index, GhostLinkOccurrence, OutlinkFileFinding,
    OutlinkIndexAndScanResult, OutlinkScanReport, VaultLiveIndexSnapshot,
};
pub use path_heal_scan::{
    build_vault_filename_index, scan_path_healer_codey_dirty, FilenameIndexResult,
    PathHealerCodeyScanReport,
};
pub use recovery_scan::{
    base_yaml_needs_repair, is_raw_asset_stub_name, scan_bases_needing_repair,
    scan_pdf_annot_sidecars, scan_recovery_surface_assets, BaseRepairScanReport,
    MisroutedRawBinaryItem, MissingRawStubItem, OrphanPdfAnnotItem, PdfAnnotScanReport,
    RecoverySurfaceAuditReport,
};
pub use registry_scan::{
    scan_live_file_metadata, scan_md_modified_since, scan_parent_depth_bugs, LiveFileMeta,
    ModifiedMdHit, ParentDepthHit,
};
pub use rename_vault::{run_rename_vault_one, RenameVaultResult};
pub use ruskill_audit::{
    audit_base_files_fast, audit_py_tools_adoption, audit_ruskill_compliance_complete,
    scan_ruskill_compliance_zones, BaseAuditReport, BaseViolation, PyToolsAdoptionReport,
    RuskillComplianceCompleteReport, RuskillComplianceViolation, RuskillZoneEntry,
    RuskillZoneScanResult,
};
pub use spe_chan_scan::{
    build_bm25f_csr, extract_yaml_list_field_rsi, extract_yaml_values, is_bad_test_fixture,
    scan_code_and_skill_slices, scan_llm_wiki_vault_batch, scan_rsi_py_opportunities,
    scan_rsi_raw_notes, scan_wiki_audit_files, scandir_markdown_catalog, Bm25fCsrResult,
    CatalogMdEntry, CodeSkillSliceCandidate, CodeSkillSlicesResult, CskillOpportunityIssue,
    LlmWikiVaultScanBatch, RsiPyOpportunitiesScan, RsiRawNoteRecord, SpeChanCatalogScanResult,
    WikiAuditFileEntry, WikiAuditFilesBatch, WikiFolderRecord, WikiMdRecord,
};
pub use yaml_check::extract_pmest_dollar_alias;
pub use yaml_drift::{
    scan_yaml_rule_drift, YamlDriftFieldRule, YamlDriftFrameDetail, YamlDriftHeadingFileRow,
    YamlDriftHeadingMismatchItem, YamlDriftIssue, YamlDriftRelationFileRow,
    YamlDriftRelationMismatchItem, YamlDriftRequiredCheckDetail, YamlDriftRetiredFormDetail,
    YamlDriftScanReport,
};

use serde::Serialize;
use std::collections::HashMap;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct GraphNoteEntry {
    pub path: String,
    pub logical_path: String,
    pub domain_dir: String,
    pub name: String,
    pub stem: String,
    pub tags: Vec<String>,
    pub category: String,
    pub outlinks: Vec<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RawGuardFingerprint {
    pub folder_fp: HashMap<String, (usize, u128)>,
    pub stray_dirs: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct YamlCheckIssue {
    pub path: String,
    pub name: String,
    pub status: String,
    pub missing: Vec<String>,
    pub invalid_info: Vec<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct RuskillAuditReport {
    pub scanned_files: usize,
    pub total_issues: usize,
    pub deprecated_key_hits: Vec<String>,
    pub retired_tag_hits: Vec<String>,
    pub unquoted_issues: Vec<String>,
    pub h1_h2_hits: Vec<String>,
    pub surface_leak_hits: Vec<String>,
    pub duplicate_file_ids: HashMap<String, Vec<String>>,
}

pub fn scan_vault_graph(vault: &Path, parse_links: bool) -> HashMap<String, GraphNoteEntry> {
    graph_scan::scan_vault_graph(vault, parse_links)
}

pub fn compute_raw_guard_fingerprint(vault: &Path) -> RawGuardFingerprint {
    raw_guard_fp::compute_raw_guard_fingerprint(vault)
}

pub fn audit_yaml_required(
    vault: &Path,
    targets: &[PathBuf],
    include_folder_notes: bool,
) -> Vec<YamlCheckIssue> {
    yaml_check::audit_yaml_required(vault, targets, include_folder_notes)
}

pub fn audit_ruskill_fast(vault: &Path, limit: usize) -> RuskillAuditReport {
    ruskill_audit::audit_ruskill_fast(vault, limit)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::sync::atomic::{AtomicU64, Ordering};

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_lib_{tag}_{}_{}",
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

    #[test]
    fn test_missing_vault_returns_empty_without_panic() {
        let missing = Path::new(r"C:\nonexistent_vault_audit_path_999999999");
        assert!(scan_vault_graph(missing, true).is_empty());
        let fp = compute_raw_guard_fingerprint(missing);
        assert!(fp.folder_fp.is_empty());
        assert!(fp.stray_dirs.is_empty());
        assert!(audit_yaml_required(missing, &[PathBuf::from("nope.md")], false).is_empty());
        let rep = audit_ruskill_fast(missing, 10);
        assert_eq!(rep.scanned_files, 0);
        assert_eq!(rep.total_issues, 0);
    }

    #[test]
    fn test_public_api_serialization_and_relative_targets() {
        let td = TempDir::new("api");
        let v = td.path();
        let raw_rel = vault_core::folder_id::rel_by_id(v, "llmwikiraw", "");
        let hum_rel = vault_core::folder_id::rel_by_id(v, "7g9xxo9itw", "");
        let raw_dir = v.join(&raw_rel).join(&hum_rel);
        fs::create_dir_all(&raw_dir).unwrap();

        // System note with `,.` prefix allows multiple types without triggering multiple-type error.
        let sys_note = raw_dir.join(",.taskill.sample.md");
        fs::write(
            &sys_note,
            "---\ntitle: \"Sample\"\nfile_id: \"sys1234567\"\ncalender: 2026-11-25\ncreated_date: 2026-11-25T00:00\nmodified_date: 2026-11-25T00:00\ntype: [\"taskill\", \"guide\"]\nmatter: [\"ops\"]\ntags: [\"ops/test\"]\nspaced-repetition: []\n---\n# System H1 allowed\n",
        )
        .unwrap();

        let rel_target = PathBuf::from(format!("{raw_rel}/{hum_rel}/,.taskill.sample.md"));
        let issues = audit_yaml_required(v, &[rel_target], false);
        assert!(issues.is_empty(), "expected no issues, got: {issues:?}");

        // `spaced-repetition: []` must NOT count as deprecated_key_hits, and `,.` note H1 must NOT trigger h1_h2_hits.
        let rep = audit_ruskill_fast(v, 50);
        assert_eq!(rep.scanned_files, 1);
        assert_eq!(rep.total_issues, 0);

        // Verify all public structs serialize cleanly to JSON.
        let _ = serde_json::to_string(&scan_vault_graph(v, false)).unwrap();
        let _ = serde_json::to_string(&compute_raw_guard_fingerprint(v)).unwrap();
        let _ = serde_json::to_string(&issues).unwrap();
        let _ = serde_json::to_string(&rep).unwrap();
    }

    #[test]
    fn test_live_vault_readonly_smoke() {
        let vault_buf = std::env::var("VAULT_ROOT").map(std::path::PathBuf::from).unwrap_or_default();
        let vault = vault_buf.as_path();
        if !vault_core::has_vault_marker(vault) {
            return;
        }
        let notes = scan_vault_graph(vault, true);
        let tot_links: usize = notes.values().map(|e| e.outlinks.len()).sum();
        let tot_cats: usize = notes.values().filter(|e| !e.category.is_empty()).count();
        eprintln!(
            "RS_GRAPH: {} outlinks= {} cats= {}",
            notes.len(),
            tot_links,
            tot_cats
        );
        assert!(!notes.is_empty());

        let fp = compute_raw_guard_fingerprint(vault);
        let tot_cnt: usize = fp.folder_fp.values().map(|(c, _)| *c).sum();
        let zero_dirs: usize = fp
            .folder_fp
            .values()
            .filter(|(c, m)| *c == 0 && *m == 0)
            .count();
        eprintln!(
            "RS_RAWGUARD: {} tot_cnt= {} zero_dirs= {} strays= {:?}",
            fp.folder_fp.len(),
            tot_cnt,
            zero_dirs,
            fp.stray_dirs
        );
        assert!(!fp.folder_fp.is_empty());

        let rep = audit_ruskill_fast(vault, 50);
        eprintln!(
            "RS_RUSKILL: scanned={} total_issues={} dep={} ret={} unq={} h12={} leak={} dup={}",
            rep.scanned_files,
            rep.total_issues,
            rep.deprecated_key_hits.len(),
            rep.retired_tag_hits.len(),
            rep.unquoted_issues.len(),
            rep.h1_h2_hits.len(),
            rep.surface_leak_hits.len(),
            rep.duplicate_file_ids.len(),
        );
        assert!(rep.scanned_files > 0);
    }
}
