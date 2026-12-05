use std::fmt::Write as _;
use std::fs;
use std::path::Path;
use vault_core::IdMaps;

pub fn render_links(rel: &str, text: &str, maps: &IdMaps) -> String {
    let mut out = String::new();
    let _ = writeln!(out, "=== LINKS: {rel} ===");
    if let Some(entries) = vault_core::extract_ids_outlink(text) {
        let _ = writeln!(out, "[ids_outlink]");
        for entry in entries {
            if let Some(fid) = entry.fid {
                let resolved_stem = maps
                    .id_to_stem
                    .get(&fid)
                    .map(String::as_str)
                    .or(entry.comment_stem.as_deref())
                    .unwrap_or("UNRESOLVED");
                let resolved_path = maps
                    .id_to_rel
                    .get(&fid)
                    .map(String::as_str)
                    .filter(|s| !s.is_empty())
                    .unwrap_or("registry");
                let _ = writeln!(out, "  - {fid} -> {resolved_stem} ({resolved_path})");
            } else {
                let _ = writeln!(out, "  {}", entry.raw_line);
            }
        }
    }
    out
}

pub fn run(vault: &Path, target: &str) -> u8 {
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
    let text = String::from_utf8_lossy(&raw);
    let mut maps = vault_core::load_fast_cache_only(vault);
    if let Some(entries) = vault_core::extract_ids_outlink(&text) {
        let needs_reg = entries.iter().any(|e| {
            e.fid
                .as_ref()
                .is_some_and(|f| !maps.id_to_rel.contains_key(f))
        });
        if needs_reg {
            vault_core::merge_registry_md(vault, &mut maps);
        }
    }
    print!("{}", render_links(&rel, &text, &maps));
    0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_render_links_format() {
        let mut maps = IdMaps::default();
        maps.id_to_stem
            .insert("abc1234567".to_string(), "target_stem".to_string());
        maps.id_to_rel.insert(
            "abc1234567".to_string(),
            "100.vault/target_stem.md".to_string(), // R-FID-EXEMPT: test-fixture
        );

        let doc = "---\ntitle: \"Sample\"\nids_outlink:\n  - \"abc1234567\"  # old_comment\n  - \"missing999\"  # fallback_stem\n  - \"orphan0000\"\n  - \"[[wikilink]]\"\n---\nBody\n";
        let out = render_links("sample.md", doc, &maps);
        let expected = "\
=== LINKS: sample.md ===
[ids_outlink]
  - abc1234567 -> target_stem (100.vault/target_stem.md)
  - missing999 -> fallback_stem (registry)
  - orphan0000 -> UNRESOLVED (registry)
  - \"[[wikilink]]\"
";
        assert_eq!(out, expected);
    }
}
