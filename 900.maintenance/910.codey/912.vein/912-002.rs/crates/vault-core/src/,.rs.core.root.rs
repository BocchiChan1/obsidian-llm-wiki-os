use std::env;
use std::path::{Path, PathBuf};

use crate::folder_id::dir_by_id;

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
    dir_by_id(p, "q0xak1fez2", "900.maintenance").is_dir()
}

fn is_valid_vault_root(p: &Path) -> bool {
    p.is_dir() && (is_vault_anchor(p) || p.join("AGENTS.md").is_file())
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
            if anc.join("AGENTS.md").is_file() {
                return strip_win_verbatim(anc);
            }
        }
    }

    PathBuf::from(DEFAULT_VAULT_ROOT)
}

/// Locate vault root containing `900.maintenance/` (or `AGENTS.md`), honoring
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
        let nested_maint = grafted.join("900.maintenance").join("910.codey");
        let agents_only = base.join("agents_only_vault");
        std::fs::create_dir_all(&nested_maint).expect("create grafted maintenance dir");
        std::fs::write(grafted.join("900.maintenance").join("AGENTS.md"), "# sub\n")
            .expect("write nested sub AGENTS.md");
        std::fs::create_dir_all(&agents_only).expect("create agents_only dir");
        std::fs::write(agents_only.join("AGENTS.md"), "# root\n").expect("write root AGENTS.md");

        // 1. OBSIDIAN_VAULT_ROOT takes precedence and accepts 900.maintenance without root AGENTS.md.
        let got_obs = resolve_vault_root_from(
            Some(grafted.to_string_lossy().as_ref()),
            Some(agents_only.to_string_lossy().as_ref()),
            None,
            None,
        );
        assert_eq!(got_obs, grafted);

        // 2. VAULT_ROOT fallback works and accepts AGENTS.md without 900.maintenance.
        let got_vr = resolve_vault_root_from(
            None,
            Some(agents_only.to_string_lossy().as_ref()),
            None,
            None,
        );
        assert_eq!(got_vr, agents_only);

        // 3. Ancestor walk-up finds grafted root via 900.maintenance and ignores nested 900.maintenance/AGENTS.md.
        let got_walk = resolve_vault_root_from(None, None, Some(&nested_maint), None);
        assert_eq!(got_walk, grafted);

        let _ = std::fs::remove_dir_all(&base);
    }
}
