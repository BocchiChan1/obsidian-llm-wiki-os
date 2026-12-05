use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::time::Instant;

pub fn run_scan_ids(vault: &Path, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let index = vault_core::scan_file_id_index(vault);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;

    if as_json {
        let ordered: BTreeMap<_, _> = index.into_iter().collect();
        match serde_json::to_string(&ordered) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize scan-ids: {err}");
                1
            }
        }
    } else {
        println!("=== SCAN-IDS ({} entries, {:.1} ms) ===", index.len(), ms);
        let ordered: BTreeMap<_, _> = index.into_iter().collect();
        for (fid, rel) in ordered.iter().take(20) {
            println!("  {fid}  {rel}");
        }
        if ordered.len() > 20 {
            println!("  ... (+{} more)", ordered.len() - 20);
        }
        0
    }
}

pub fn run_graph_scan(vault: &Path, parse_links: bool, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let graph = vault_audit::scan_vault_graph(vault, parse_links);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;

    if as_json {
        let ordered: BTreeMap<_, _> = graph.into_iter().collect();
        match serde_json::to_string(&ordered) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize graph-scan: {err}");
                1
            }
        }
    } else {
        let total_tags: usize = graph.values().map(|e| e.tags.len()).sum();
        let total_links: usize = graph.values().map(|e| e.outlinks.len()).sum();
        println!(
            "=== GRAPH-SCAN ({} notes, {} tags, {} outlinks, parse_links={}, {:.1} ms) ===",
            graph.len(),
            total_tags,
            total_links,
            parse_links,
            ms
        );
        0
    }
}

pub fn run_raw_guard_fp(vault: &Path, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let fp = vault_audit::compute_raw_guard_fingerprint(vault);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;

    if as_json {
        match serde_json::to_string(&fp) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize raw-guard-fp: {err}");
                1
            }
        }
    } else {
        println!(
            "=== RAW-GUARD-FP ({} folders, {} stray_dirs, {:.1} ms) ===",
            fp.folder_fp.len(),
            fp.stray_dirs.len(),
            ms
        );
        for d in fp.stray_dirs.iter().take(30) {
            println!("  [stray] {d}");
        }
        if fp.stray_dirs.len() > 30 {
            println!("  ... (+{} more)", fp.stray_dirs.len() - 30);
        }
        0
    }
}

pub fn run_audit_yaml(
    vault: &Path,
    targets: &[String],
    include_folder_notes: bool,
    as_json: bool,
) -> u8 {
    let resolved_targets: Vec<PathBuf> = targets
        .iter()
        .map(|t| {
            let p = PathBuf::from(t);
            if p.is_absolute() || p.exists() {
                p
            } else {
                let v = vault.join(t);
                if v.exists() {
                    v
                } else {
                    vault_core::resolve_target_path(vault, t, None).unwrap_or(v)
                }
            }
        })
        .collect();

    let t0 = Instant::now();
    let issues = vault_audit::audit_yaml_required(vault, &resolved_targets, include_folder_notes);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;

    if as_json {
        match serde_json::to_string_pretty(&issues) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize audit-yaml: {err}");
                1
            }
        }
    } else {
        println!("=== AUDIT-YAML ({} issues, {:.1} ms) ===", issues.len(), ms);
        for issue in issues.iter().take(50) {
            println!(
                "  [{}] {}  missing=[{}]  invalid=[{}]",
                issue.status,
                issue.path,
                issue.missing.join(", "),
                issue.invalid_info.join(", ")
            );
        }
        if issues.len() > 50 {
            println!("  ... (+{} more)", issues.len() - 50);
        }
        0
    }
}

pub fn run_audit_ruskill(vault: &Path, limit: usize, warn_only: bool, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let ruskill_res = vault_audit::audit_ruskill_compliance_complete(vault, limit);
    let tools_res = vault_audit::audit_py_tools_adoption(vault);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    let exit_code: u8 = if warn_only || ruskill_res.total_violation_count == 0 {
        0
    } else {
        1
    };

    if as_json {
        #[derive(serde::Serialize)]
        struct CombinedReport<'a> {
            ruskill_compliance: &'a vault_audit::RuskillComplianceCompleteReport,
            py_tools_adoption: &'a vault_audit::PyToolsAdoptionReport,
        }
        let payload = CombinedReport {
            ruskill_compliance: &ruskill_res,
            py_tools_adoption: &tools_res,
        };
        match serde_json::to_string_pretty(&payload) {
            Ok(json) => {
                println!("{json}");
                exit_code
            }
            Err(err) => {
                eprintln!("[ERR] serialize audit-ruskill: {err}");
                1
            }
        }
    } else {
        println!(
            "=== AUDIT-RUSKILL 4-ZONE ({} checked, {} violations, {:.1} ms) ===",
            ruskill_res.total_checked, ruskill_res.total_violation_count, ms
        );
        println!(
            "  941.raw={}  942.wiki={} (wiki_violations={})  bases={} (base_violations={})  surface_leaks={}",
            ruskill_res.raw_files_scanned,
            ruskill_res.wiki_files_scanned,
            ruskill_res.wiki_violation_count,
            ruskill_res.base_files_checked,
            ruskill_res.base_violation_count,
            ruskill_res.surface_leak_count
        );
        for v in ruskill_res.violations.iter().take(15) {
            println!("  * {} -> {}", v.path, v.issues.join(", "));
        }
        if ruskill_res.total_violation_count > 15 {
            println!(
                "  ... (+{} more violations)",
                ruskill_res.total_violation_count - 15
            );
        }
        println!(
            "  py_tools_adoption: checked={} compliant={} bypassing={}",
            tools_res.checked,
            tools_res.compliant.len(),
            tools_res.bypassing.len()
        );
        exit_code
    }
}

pub fn run_bench(vault: &Path) -> u8 {
    println!("=== VAULT-RS BENCH ({}) ===", vault.display());

    let t0 = Instant::now();
    let maps = vault_core::load_id_maps(vault);
    println!(
        "  load_id_maps             : {:>7.2} ms  (ids={}, stems={})",
        t0.elapsed().as_secs_f64() * 1000.0,
        maps.id_to_rel.len(),
        maps.stem_to_id.len()
    );

    let t1 = Instant::now();
    let md_files = vault_core::iter_md_files(vault);
    println!(
        "  iter_md_files            : {:>7.2} ms  (files={})",
        t1.elapsed().as_secs_f64() * 1000.0,
        md_files.len()
    );

    let t2 = Instant::now();
    let id_idx = vault_core::scan_file_id_index(vault);
    println!(
        "  scan_file_id_index       : {:>7.2} ms  (entries={})",
        t2.elapsed().as_secs_f64() * 1000.0,
        id_idx.len()
    );

    let t3 = Instant::now();
    let graph = vault_audit::scan_vault_graph(vault, false);
    println!(
        "  scan_vault_graph         : {:>7.2} ms  (notes={})",
        t3.elapsed().as_secs_f64() * 1000.0,
        graph.len()
    );

    let t4 = Instant::now();
    let fp = vault_audit::compute_raw_guard_fingerprint(vault);
    println!(
        "  raw_guard_fingerprint    : {:>7.2} ms  (folders={}, stray={})",
        t4.elapsed().as_secs_f64() * 1000.0,
        fp.folder_fp.len(),
        fp.stray_dirs.len()
    );

    let t5 = Instant::now();
    let ruskill = vault_audit::audit_ruskill_fast(vault, 0);
    println!(
        "  audit_ruskill_fast       : {:>7.2} ms  (scanned={}, issues={})",
        t5.elapsed().as_secs_f64() * 1000.0,
        ruskill.scanned_files,
        ruskill.total_issues
    );

    let t6 = Instant::now();
    let am = vault_audit::check_agents_map(vault);
    println!(
        "  check_agents_map         : {:>7.2} ms  (ok={}, l1={}, errors={})",
        t6.elapsed().as_secs_f64() * 1000.0,
        am.ok,
        am.l1.len(),
        am.errors.len()
    );

    let t7 = Instant::now();
    let now_secs = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0);
    let today_str = vault_audit::home_stats::epoch_secs_to_ymd(now_secs, 32400);
    let hs = vault_audit::collect_home_dashboard_stats(vault, &today_str, 182, now_secs, 32400);
    println!(
        "  collect_home_stats       : {:>7.2} ms  (raw={}, wiki={}, practice={})",
        t7.elapsed().as_secs_f64() * 1000.0,
        hs.total_raw,
        hs.wiki_hubs,
        hs.practice_sessions
    );

    let t8 = Instant::now();
    let rc = vault_audit::audit_ruskill_compliance_complete(vault, 0);
    println!(
        "  audit_ruskill_complete   : {:>7.2} ms  (checked={}, raw={}, wiki={}, violations={})",
        t8.elapsed().as_secs_f64() * 1000.0,
        rc.total_checked,
        rc.raw_files_scanned,
        rc.wiki_files_scanned,
        rc.total_violation_count
    );

    0
}

pub fn run_agents_map(vault: &Path, as_json: bool) -> u8 {
    let rep = vault_audit::check_agents_map(vault);
    if as_json {
        match serde_json::to_string(&rep) {
            Ok(json) => {
                println!("{json}");
                if rep.ok {
                    0
                } else {
                    1
                }
            }
            Err(err) => {
                eprintln!("[ERR] serialize agents-map: {err}");
                1
            }
        }
    } else if !rep.errors.is_empty() {
        println!("[agents-map] FAIL");
        for item in &rep.errors {
            println!("- {item}");
        }
        1
    } else {
        println!("[agents-map] ok l1={}", rep.l1.join(","));
        0
    }
}

#[allow(clippy::too_many_arguments)]
pub fn run_search_text(
    vault: &Path,
    query: &str,
    scope: Option<&str>,
    ext_csv: Option<&str>,
    top: usize,
    ignore_case: bool,
    use_regex: bool,
    as_json: bool,
) -> u8 {
    let scope_pb = scope.map(|s| {
        let p = PathBuf::from(s);
        if p.is_absolute() {
            p
        } else {
            vault.join(s)
        }
    });
    let exts: Option<Vec<String>> = ext_csv.map(|csv| {
        csv.split(',')
            .map(|s| s.trim().to_ascii_lowercase())
            .filter(|s| !s.is_empty())
            .map(|s| {
                if s.starts_with('.') {
                    s
                } else {
                    format!(".{s}")
                }
            })
            .collect()
    });
    let t0 = Instant::now();
    match vault_audit::fast_grep(
        vault,
        query,
        scope_pb.as_deref(),
        exts.as_deref(),
        top,
        ignore_case,
        use_regex,
    ) {
        Ok(hits) => {
            let ms = t0.elapsed().as_secs_f64() * 1000.0;
            if as_json {
                match serde_json::to_string_pretty(&hits) {
                    Ok(json) => {
                        println!("{json}");
                        0
                    }
                    Err(err) => {
                        eprintln!("[ERR] serialize search-text: {err}");
                        1
                    }
                }
            } else {
                println!(
                    "=== SEARCH-TEXT {:?} ({} hits, {:.1} ms) ===",
                    query,
                    hits.len(),
                    ms
                );
                for h in &hits {
                    println!("  {}:L{}  {}", h.rel_path, h.line_no, h.line_text);
                }
                0
            }
        }
        Err(err) => {
            eprintln!("[ERR] search-text: {err:#}");
            1
        }
    }
}

pub fn run_home_stats(vault: &Path, days: i64, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let now_secs = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0);
    let today_str = vault_audit::home_stats::epoch_secs_to_ymd(now_secs, 32400);
    let stats = vault_audit::collect_home_dashboard_stats(vault, &today_str, days, now_secs, 32400);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    if as_json {
        match serde_json::to_string_pretty(&stats) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize home-stats: {err}");
                1
            }
        }
    } else {
        println!("=== HOME-STATS (today={}, {:.1} ms) ===", today_str, ms);
        println!(
            "  vault_100={} plan_200={} spaces_320={} projects_310={} outbox_800={} wiki={} raw={} digests={} practice={}",
            stats.vault_100,
            stats.plan_200,
            stats.spaces_320,
            stats.projects_310,
            stats.outbox_800,
            stats.wiki_hubs,
            stats.total_raw,
            stats.today_digests,
            stats.practice_sessions
        );
        0
    }
}

pub fn run_audit_yaml_drift(vault: &Path, max_relation_ids: usize, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let rep = vault_audit::scan_yaml_rule_drift(vault, max_relation_ids);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    let exit_code: u8 = if rep.ok { 0 } else { 1 };
    if as_json {
        match serde_json::to_string_pretty(&rep) {
            Ok(json) => {
                println!("{json}");
                exit_code
            }
            Err(err) => {
                eprintln!("[ERR] serialize audit-yaml-drift: {err}");
                1
            }
        }
    } else {
        println!(
            "=== AUDIT-YAML-DRIFT (ok={} errors={} warnings={} frames={} md_indexed={} scanned={} {:.1} ms) ===",
            rep.ok,
            rep.errors_count,
            rep.warnings_count,
            rep.frames_count,
            rep.md_indexed_count,
            rep.scanned_files,
            ms
        );
        for item in rep.all_issues.iter().take(25) {
            println!(
                "  [{}] {} — {} — {}",
                item.severity, item.code, item.path, item.detail
            );
        }
        if rep.all_issues.len() > 25 {
            println!("  ... (+{} more)", rep.all_issues.len() - 25);
        }
        exit_code
    }
}

pub fn run_scan_outlinks(vault: &Path, target: Option<&str>, as_json: bool) -> u8 {
    let target_pb = target.map(|t| {
        let p = PathBuf::from(t);
        if p.is_absolute() {
            p
        } else {
            vault.join(t)
        }
    });
    let t0 = Instant::now();
    let rep = vault_audit::scan_vault_outlinks(vault, target_pb.as_deref(), None);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    if as_json {
        match serde_json::to_string_pretty(&rep) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize scan-outlinks: {err}");
                1
            }
        }
    } else {
        println!(
            "=== SCAN-OUTLINKS (indexed_md={} fids={} scanned={} clean={} dirty={} ghosts={} {:.1} ms) ===",
            rep.indexed_md_files,
            rep.indexed_file_ids,
            rep.scanned_md_files,
            rep.clean_files,
            rep.dirty_files_count,
            rep.total_ghost_links,
            ms
        );
        for f in rep.findings.iter().take(25) {
            println!(
                "  * {}  ghosts={} missing_id={} stale_id={} stale_comment={}",
                f.rel_path,
                f.ghost_links.len(),
                f.missing_ids_outlink.len(),
                f.stale_ids_outlink.len(),
                f.stale_comment_ids_outlink.len()
            );
        }
        if rep.findings.len() > 25 {
            println!("  ... (+{} more dirty files)", rep.findings.len() - 25);
        }
        0
    }
}
pub fn run_audit_links(vault: &Path, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let rep = vault_audit::audit_note_links_fast(vault);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    if as_json {
        match serde_json::to_string_pretty(&rep) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize audit-links: {err}");
                1
            }
        }
    } else {
        println!(
            "=== AUDIT-LINKS (missing={} multiple={} broken={} missing_file_id={} {:.1} ms) ===",
            rep.missing_target, rep.multiple, rep.broken, rep.missing_file_id, ms
        );
        0
    }
}

pub fn run_audit_recovery(vault: &Path, domain: &str, as_json: bool) -> u8 {
    let t0 = Instant::now();
    let surf = vault_audit::scan_recovery_surface_assets(vault, domain);
    let pdf = vault_audit::scan_pdf_annot_sidecars(vault);
    let bases = vault_audit::scan_bases_needing_repair(vault);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    if as_json {
        let payload = serde_json::json!({
            "ok": true,
            "elapsed_ms": (ms * 10.0).round() / 10.0,
            "surface": surf,
            "pdf_annots": pdf,
            "bases": bases,
        });
        match serde_json::to_string_pretty(&payload) {
            Ok(json) => {
                println!("{json}");
                0
            }
            Err(err) => {
                eprintln!("[ERR] serialize audit-recovery: {err}");
                1
            }
        }
    } else {
        println!(
            "=== AUDIT-RECOVERY (missing_stubs={} misrouted_raw={} orphan_annots={} dirty_sidecars={} dirty_bases={}/{} {:.1} ms) ===",
            surf.missing_from_raw_stubs.len(),
            surf.misrouted_raw_binaries.len(),
            surf.orphan_pdf_annots.len(),
            pdf.dirty_sidecar_rels.len(),
            bases.dirty_base_rels.len(),
            bases.scanned_bases,
            ms
        );
        0
    }
}
