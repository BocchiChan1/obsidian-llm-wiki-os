#[path = ",.rs.cli.cmd-accel.rs"]
mod cmd_accel;
#[path = ",.rs.cli.cmd-tdiff.rs"]
mod cmd_tdiff;
#[path = ",.rs.cli.cmd-tid.rs"]
mod cmd_tid;
#[path = ",.rs.cli.cmd-tlinks.rs"]
mod cmd_tlinks;
#[path = ",.rs.cli.cmd-tsha.rs"]
mod cmd_tsha;
#[path = ",.rs.cli.cmd-tskeleton.rs"]
mod cmd_tskeleton;
#[path = ",.rs.cli.cmd-tslice.rs"]
mod cmd_tslice;
#[path = ",.rs.cli.py-parser.rs"]
mod py_parser;

use clap::{Parser, Subcommand};
use std::process::ExitCode;

#[derive(Parser, Debug)]
#[command(
    name = "vault-rs",
    version,
    about = "High-performance Rust CLI for Obsidian Vault token-tools & audit acceleration"
)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand, Debug)]
enum Commands {
    /// Compact SHA12/SHA256 + encoding/EOL check
    #[command(alias = "sha")]
    Tsha {
        /// One or more file paths, stems, or file_ids
        #[arg(required = true)]
        targets: Vec<String>,
    },

    /// O(1) file_id <-> live path & stem resolver
    #[command(alias = "id")]
    Tid {
        /// file_id, file stem, wikilink, or path
        query: String,
    },

    /// Inspect and resolve ids_outlink entries of a skill/rule/note
    #[command(alias = "links")]
    Tlinks {
        /// File path, stem, or file_id
        target: String,
    },

    /// Token-saving Markdown heading / Python structure outline
    #[command(alias = "skeleton")]
    Tskeleton {
        /// File path, stem, or file_id
        target: String,
        /// Maximum top-level symbols or headings to display
        #[arg(long, default_value_t = 100)]
        max_lines: usize,
    },

    /// Extract specific heading section, Python def/class, YAML, or start:end lines
    #[command(alias = "slice")]
    Tslice {
        /// File path, stem, or file_id
        target: String,
        /// Heading text, Python def/class name, 'yaml', or 'start:end'
        selector: String,
    },

    /// Compact git status & diff summary
    #[command(alias = "diff")]
    Tdiff {
        /// Include trailing git diff --stat lines
        #[arg(long)]
        stat: bool,
    },

    /// Parallel scan of all vault file_id entries
    ScanIds {
        /// Output JSON object
        #[arg(long)]
        json: bool,
    },

    /// Scan vault graph notes, tags, categories, and optional outlinks
    GraphScan {
        /// Also extract outlinks from note bodies
        #[arg(long)]
        parse_links: bool,
        /// Output JSON object
        #[arg(long)]
        json: bool,
    },

    /// Compute 941.raw guard folder fingerprints and detect stray directories
    RawGuardFp {
        /// Output JSON object
        #[arg(long)]
        json: bool,
    },

    /// Audit required YAML frontmatter keys across vault or target paths
    AuditYaml {
        /// Optional target file or directory paths
        targets: Vec<String>,
        /// Include folder notes in audit
        #[arg(long)]
        include_folder_notes: bool,
        /// Output JSON array
        #[arg(long)]
        json: bool,
    },

    /// Complete 4-zone ruskill compliance + py-tools audit (exact parity with ,.py.audit.ruskill-and-py-tools.py)
    AuditRuskill {
        /// Max violations to display (0 = unlimited)
        #[arg(long, default_value_t = 50)]
        limit: usize,
        /// Output JSON report
        #[arg(long)]
        json: bool,
        /// Return exit code 0 even when violations exist
        #[arg(long)]
        warn_only: bool,
    },

    /// Coarse-FFI YAML frame, rule, heading, and relation ID drift audit (exact parity with ,.code-harness.yaml-rule-drift.py)
    AuditYamlDrift {
        /// Maximum relation IDs threshold
        #[arg(long, default_value_t = 3)]
        max_relation_ids: usize,
        /// Output JSON report
        #[arg(long)]
        json: bool,
    },

    /// Coarse-FFI vault outlink & ids_outlink ghost scanner (exact parity with ,.code-harness.outlink-healer.py)
    ScanOutlinks {
        /// Optional target file or directory path
        #[arg(long)]
        target: Option<String>,
        /// Output JSON report
        #[arg(long)]
        json: bool,
    },

    /// 4-element AGENTS.md spine contract check (exact parity with ,.py.vault.agents-map.py)
    #[command(alias = "tagents")]
    AgentsMap {
        /// Output JSON object
        #[arg(long)]
        json: bool,
    },

    /// Multi-core Rayon literal/regex search across vault text & code files
    #[command(alias = "tfastgrep")]
    SearchText {
        /// Search query (literal or regex with --regex)
        query: String,
        /// Optional scope directory relative to vault or absolute
        #[arg(long)]
        scope: Option<String>,
        /// Comma-separated file extensions (e.g. .py,.md,.rs)
        #[arg(long)]
        ext: Option<String>,
        /// Maximum hits to return (0 = unlimited)
        #[arg(long, default_value_t = 50)]
        top: usize,
        /// Treat query as case-sensitive
        #[arg(long)]
        case_sensitive: bool,
        /// Treat query as regular expression
        #[arg(long)]
        regex: bool,
        /// Output JSON array
        #[arg(long)]
        json: bool,
    },

    /// Collect 500.hub KPI counters & practice stats in parallel Rust
    HomeStats {
        /// Days of mtime activity to scan
        #[arg(long, default_value_t = 182)]
        days: i64,
        /// Output JSON object
        #[arg(long)]
        json: bool,
    },

    /// Coarse-FFI vault wikilink & missing file_id audit (exact parity with ,.code-harness.id.py::audit_note_links)
    AuditLinks {
        /// Output JSON report
        #[arg(long)]
        json: bool,
    },

    /// Coarse-FFI surface recovery, PDF sidecar & .base repair audit (exact parity with ,.code-harness.recovery-harness.py)
    AuditRecovery {
        /// Optional relative domain prefix filter
        #[arg(long, default_value = "")]
        domain: String,
        /// Output JSON report
        #[arg(long)]
        json: bool,
    },

    /// Quick internal timing summary across core & audit engines
    #[command(alias = "trbench")]
    Bench,
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    let vault = vault_core::find_vault_root();

    let code = match cli.command {
        Commands::Tsha { targets } => cmd_tsha::run(&vault, &targets),
        Commands::Tid { query } => cmd_tid::run(&vault, &query),
        Commands::Tlinks { target } => cmd_tlinks::run(&vault, &target),
        Commands::Tskeleton { target, max_lines } => cmd_tskeleton::run(&vault, &target, max_lines),
        Commands::Tslice { target, selector } => cmd_tslice::run(&vault, &target, &selector),
        Commands::Tdiff { stat } => cmd_tdiff::run(&vault, stat),
        Commands::ScanIds { json } => cmd_accel::run_scan_ids(&vault, json),
        Commands::GraphScan { parse_links, json } => {
            cmd_accel::run_graph_scan(&vault, parse_links, json)
        }
        Commands::RawGuardFp { json } => cmd_accel::run_raw_guard_fp(&vault, json),
        Commands::AuditYaml {
            targets,
            include_folder_notes,
            json,
        } => cmd_accel::run_audit_yaml(&vault, &targets, include_folder_notes, json),
        Commands::AuditRuskill {
            limit,
            json,
            warn_only,
        } => cmd_accel::run_audit_ruskill(&vault, limit, warn_only, json),
        Commands::AuditYamlDrift {
            max_relation_ids,
            json,
        } => cmd_accel::run_audit_yaml_drift(&vault, max_relation_ids, json),
        Commands::ScanOutlinks { target, json } => {
            cmd_accel::run_scan_outlinks(&vault, target.as_deref(), json)
        }
        Commands::AgentsMap { json } => cmd_accel::run_agents_map(&vault, json),
        Commands::SearchText {
            query,
            scope,
            ext,
            top,
            case_sensitive,
            regex,
            json,
        } => cmd_accel::run_search_text(
            &vault,
            &query,
            scope.as_deref(),
            ext.as_deref(),
            top,
            !case_sensitive,
            regex,
            json,
        ),
        Commands::HomeStats { days, json } => cmd_accel::run_home_stats(&vault, days, json),
        Commands::AuditLinks { json } => cmd_accel::run_audit_links(&vault, json),
        Commands::AuditRecovery { domain, json } => {
            cmd_accel::run_audit_recovery(&vault, &domain, json)
        }
        Commands::Bench => cmd_accel::run_bench(&vault),
    };

    ExitCode::from(code)
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::CommandFactory;

    #[test]
    fn verify_cli_definition() {
        Cli::command().debug_assert();
    }

    #[test]
    fn verify_bare_aliases_parse() {
        assert!(Cli::try_parse_from(["vault-rs", "sha", "AGENTS.md"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "id", "gh2tj6tq7o"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "links", "AGENTS.md"]).is_ok());
        assert!(
            Cli::try_parse_from(["vault-rs", "skeleton", "AGENTS.md", "--max-lines", "50"]).is_ok()
        );
        assert!(Cli::try_parse_from(["vault-rs", "slice", "AGENTS.md", "1:10"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "diff", "--stat"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "scan-ids", "--json"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "graph-scan", "--parse-links", "--json"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "raw-guard-fp", "--json"]).is_ok());
        assert!(Cli::try_parse_from([
            "vault-rs",
            "audit-yaml",
            "--include-folder-notes",
            "--json"
        ])
        .is_ok());
        assert!(Cli::try_parse_from([
            "vault-rs",
            "audit-ruskill",
            "--limit",
            "10",
            "--json",
            "--warn-only"
        ])
        .is_ok());
        assert!(Cli::try_parse_from([
            "vault-rs",
            "audit-yaml-drift",
            "--max-relation-ids",
            "3",
            "--json"
        ])
        .is_ok());
        assert!(Cli::try_parse_from([
            "vault-rs",
            "scan-outlinks",
            "--target",
            "900.maintenance/920.prompt", // R-FID-EXEMPT: test-fixture
            "--json"
        ])
        .is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "audit-links", "--json"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "audit-recovery", "--json"]).is_ok());
        assert!(Cli::try_parse_from(["vault-rs", "bench"]).is_ok());
    }
}
