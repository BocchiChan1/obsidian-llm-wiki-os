use std::env;
use std::path::{Path, PathBuf};

pub const DEFAULT_VAULT_ROOT: &str = ".";

/// Strip Windows extended-length path prefix (`\\?\`) if present.
pub fn strip_win_verbatim(p: &Path) -> PathBuf {
    let s = p.to_string_lossy();
    if let Some(rest) = s.strip_prefix(r"\\?\UNC\") {
        PathBuf::from(format!(r"\\{rest}"))
    } else if let Some(rest) = s.strip_prefix(r"\\?\") {
        PathBuf::from(rest)
    } else {
        p.to_path_buf()
    }
}

pub fn normalize_slash(s: &str) -> String {
    s.replace('\\', "/")
}

fn is_vault_anchor(p: &Path) -> bool {
    // O(1) stat-only check: NEVER trigger recursive `folder_id::scan_live_folder_notes`
    // while walking ancestor paths up toward filesystem root (`C:\` / `/`).
    p.join("900.maintenance").is_dir() // R-FID-EXEMPT: root-anchor-stat
}

/// Return true when `p` is an Obsidian LLM-Wiki OS vault root directory:
/// contains `VAULT.md`, `space.md`, `.obsidian/` directory, the maintenance
/// anchor directory (`is_vault_anchor`), or legacy root `AGENTS.md` paired with
/// the maintenance anchor directory.
///
/// A bare nested `AGENTS.md` (such as an L1 domain `AGENTS.md`) without a
/// vault maintenance anchor underneath does NOT qualify as a vault root.
pub fn has_vault_marker(p: &Path) -> bool {
    if !p.is_dir() {
        return false;
    }
    p.join("VAULT.md").is_file()
        || p.join("space.md").is_file()
        || p.join(".obsidian").is_dir()
        || is_vault_anchor(p)
        || (p.join("AGENTS.md").is_file() && is_vault_anchor(p))
}

fn is_valid_vault_root(p: &Path) -> bool {
    has_vault_marker(p)
}

fn resolve_vault_root_from(
    obsidian_env: Option<&str>,
    vault_env: Option<&str>,
    cwd: Option<&Path>,
    exe: Option<&Path>,
) -> PathBuf {
    for raw in [obsidian_env, vault_env].into_iter().flatten() {
        let trimmed = raw.trim();
        if !trimmed.is_empty() {
            let p = PathBuf::from(trimmed);
            if is_valid_vault_root(&p) {
                return strip_win_verbatim(&p);
            }
        }
    }

    if let Some(dir) = cwd {
        for anc in dir.ancestors() {
            if is_vault_anchor(anc) {
                return strip_win_verbatim(anc);
            }
        }
    }

    if let Some(exe_path) = exe {
        for anc in exe_path.ancestors() {
            if is_vault_anchor(anc) {
                return strip_win_verbatim(anc);
            }
        }
    }

    if let Some(dir) = cwd {
        for anc in dir.ancestors() {
            if has_vault_marker(anc) {
                return strip_win_verbatim(anc);
            }
        }
    }

    if let Some(exe_path) = exe {
        for anc in exe_path.ancestors() {
            if has_vault_marker(anc) {
                return strip_win_verbatim(anc);
            }
        }
    }

    PathBuf::from(DEFAULT_VAULT_ROOT)
}

/// Locate vault root containing the maintenance anchor, `VAULT.md`, `space.md`,
/// `.obsidian/`, or legacy root `AGENTS.md` (with maintenance anchor), honoring
/// `OBSIDIAN_VAULT_ROOT` and `VAULT_ROOT`.
pub fn find_vault_root() -> PathBuf {
    let obsidian_env = env::var("OBSIDIAN_VAULT_ROOT").ok();
    let vault_env = env::var("VAULT_ROOT").ok();
    let cwd = env::current_dir().ok();
    let exe = env::current_exe().ok();
    resolve_vault_root_from(
        obsidian_env.as_deref(),
        vault_env.as_deref(),
        cwd.as_deref(),
        exe.as_deref(),
    )
}

/// Convert `path` into a vault-relative forward-slash string matching Python `Path.relative_to(VAULT).as_posix()`.
pub fn to_vault_rel(vault: &Path, path: &Path) -> String {
    let v_canon =
        strip_win_verbatim(&std::fs::canonicalize(vault).unwrap_or_else(|_| vault.to_path_buf()));
    let p_canon =
        strip_win_verbatim(&std::fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf()));

    if let Ok(rel) = p_canon.strip_prefix(&v_canon) {
        return normalize_slash(&rel.to_string_lossy());
    }

    // Case-insensitive Windows prefix fallback
    let v_str = normalize_slash(&v_canon.to_string_lossy());
    let p_str = normalize_slash(&p_canon.to_string_lossy());
    let v_low = v_str.trim_end_matches('/').to_lowercase();
    let p_low = p_str.to_lowercase();
    if p_low.starts_with(&format!("{v_low}/")) {
        if let Some(rest) = p_str.get(v_low.len() + 1..) {
            return rest.to_string();
        }
    }
    if p_low == v_low {
        return String::new();
    }
    p_str
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::folder_id::dir_by_id;

    #[test]
    fn test_strip_verbatim() {
        let p = Path::new(r"\\?\C:\Users\<USER>\vault\space");
        assert_eq!(
            strip_win_verbatim(p),
            PathBuf::from(r"C:\Users\<USER>\vault\space")
        );
    }

    #[test]
    fn test_normalize_slash() {
        assert_eq!(
            normalize_slash(r"900.maintenance\910.codey"), // R-FID-EXEMPT: test-fixture
            "900.maintenance/910.codey"                    // R-FID-EXEMPT: test-fixture
        );
    }

    #[test]
    fn test_resolve_vault_root_env_and_grafted() {
        let base = env::temp_dir().join(format!("vault_core_root_test_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        let grafted = base.join("grafted_vault");
        let grafted_maint = dir_by_id(&grafted, "q0xak1fez2", "");
        let nested_maint = dir_by_id(&grafted, "qonfiizlgk", "");
        let vault_md_root = base.join("vault_md_root");
        let vault_md_sub = dir_by_id(&vault_md_root, "7axvmt6wzn", "");
        let space_md_root = base.join("space_md_root");
        let obsidian_root = base.join("obsidian_only_root");
        let bare_agents_only = base.join("bare_agents_only");
        let legacy_agents_root = base.join("legacy_agents_root");

        std::fs::create_dir_all(&nested_maint).expect("create grafted maintenance dir");
        std::fs::write(grafted_maint.join("AGENTS.md"), "# sub\n")
            .expect("write nested sub AGENTS.md");

        std::fs::create_dir_all(&vault_md_sub).expect("create vault_md_sub");
        std::fs::write(vault_md_root.join("VAULT.md"), "# root\n").expect("write VAULT.md");
        std::fs::write(vault_md_sub.join("AGENTS.md"), "# L1\n").expect("write L1 AGENTS.md");

        std::fs::create_dir_all(&space_md_root).expect("create space_md_root");
        std::fs::write(space_md_root.join("space.md"), "# space\n").expect("write space.md");

        std::fs::create_dir_all(obsidian_root.join(".obsidian")).expect("create .obsidian");

        std::fs::create_dir_all(&bare_agents_only).expect("create bare_agents_only");
        std::fs::write(bare_agents_only.join("AGENTS.md"), "# L1 only\n")
            .expect("write bare AGENTS.md");

        std::fs::create_dir_all(dir_by_id(&legacy_agents_root, "q0xak1fez2", ""))
            .expect("create legacy maintenance dir");
        std::fs::write(legacy_agents_root.join("AGENTS.md"), "# legacy root\n")
            .expect("write legacy AGENTS.md");

        // 1. has_vault_marker accepts VAULT.md, space.md, .obsidian, maintenance anchor, and legacy AGENTS.md + maintenance anchor.
        assert!(has_vault_marker(&grafted));
        assert!(has_vault_marker(&vault_md_root));
        assert!(has_vault_marker(&space_md_root));
        assert!(has_vault_marker(&obsidian_root));
        assert!(has_vault_marker(&legacy_agents_root));
        // Bare AGENTS.md without maintenance anchor (e.g. L1 domain folder) MUST NOT qualify.
        assert!(!has_vault_marker(&bare_agents_only));
        assert!(!has_vault_marker(&vault_md_sub));

        // 2. OBSIDIAN_VAULT_ROOT takes precedence over VAULT_ROOT.
        let got_obs = resolve_vault_root_from(
            Some(grafted.to_string_lossy().as_ref()),
            Some(vault_md_root.to_string_lossy().as_ref()),
            None,
            None,
        );
        assert_eq!(got_obs, grafted);

        // 3. VAULT_ROOT fallback works for VAULT.md, space.md, and .obsidian roots.
        assert_eq!(
            resolve_vault_root_from(
                None,
                Some(vault_md_root.to_string_lossy().as_ref()),
                None,
                None
            ),
            vault_md_root
        );
        assert_eq!(
            resolve_vault_root_from(
                None,
                Some(space_md_root.to_string_lossy().as_ref()),
                None,
                None
            ),
            space_md_root
        );
        assert_eq!(
            resolve_vault_root_from(
                None,
                Some(obsidian_root.to_string_lossy().as_ref()),
                None,
                None
            ),
            obsidian_root
        );

        // 4. Ancestor walk-up finds grafted root via maintenance anchor and ignores nested sub AGENTS.md.
        assert_eq!(
            resolve_vault_root_from(None, None, Some(&nested_maint), None),
            grafted
        );

        // 5. Ancestor walk-up from L1 dir with AGENTS.md skips bare AGENTS.md and reaches parent VAULT.md root.
        assert_eq!(
            resolve_vault_root_from(None, None, Some(&vault_md_sub), None),
            vault_md_root
        );

        let _ = std::fs::remove_dir_all(&base);
    }
}
