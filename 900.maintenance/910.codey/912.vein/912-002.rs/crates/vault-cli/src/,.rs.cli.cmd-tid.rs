use std::fs::File;
use std::io::Read;
use std::path::Path;

fn normalize_query(raw_query: &str) -> String {
    let mut q = raw_query.trim().to_string();
    if q.starts_with("[[") && q.ends_with("]]") && q.len() >= 4 {
        let inner = &q[2..q.len() - 2];
        let inner = inner.split('|').next().unwrap_or(inner);
        let inner = inner.split('#').next().unwrap_or(inner);
        q = inner.trim().to_string();
    }
    if let Some(stripped) = q.strip_suffix(".md") {
        q = stripped.to_string();
    }
    q
}

fn read_head_bytes(path: &Path, max_bytes: usize) -> Option<String> {
    let mut f = File::open(path).ok()?;
    let mut buf = vec![0u8; max_bytes];
    let mut total = 0usize;
    while total < max_bytes {
        match f.read(&mut buf[total..]) {
            Ok(0) => break,
            Ok(n) => total += n,
            Err(_) => break,
        }
    }
    Some(String::from_utf8_lossy(&buf[..total]).into_owned())
}

pub fn format_tid_block(fid: &str, stem: &str, rel: &str) -> String {
    format!("file_id : {fid}\nstem    : {stem}\npath    : {rel}\noutlink : - \"{fid}\"  # {stem}\n")
}

pub fn run(vault: &Path, raw_query: &str) -> u8 {
    let mut maps = vault_core::load_fast_cache_only(vault);
    let q = normalize_query(raw_query);

    let resolved = vault_core::resolve_target_path(vault, &q, Some(&maps)).or_else(|_| {
        vault_core::merge_registry_md(vault, &mut maps);
        vault_core::resolve_target_path(vault, &q, Some(&maps))
    });

    if let Ok(p) = resolved {
        let rel = vault_core::to_vault_rel(vault, &p);
        let stem = p
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();
        let fname = p
            .file_name()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();

        let mut fid = String::new();
        if p.extension()
            .and_then(|e| e.to_str())
            .is_some_and(|e| e.eq_ignore_ascii_case("md"))
        {
            if let Some(head) = read_head_bytes(&p, 2500) {
                if let Some(found) = vault_core::extract_file_id_from_head(&head) {
                    fid = found;
                }
            }
        }
        if fid.is_empty() {
            let lookup = |m: &vault_core::IdMaps| {
                m.stem_to_id
                    .get(&stem)
                    .filter(|s| !s.is_empty())
                    .or_else(|| m.stem_to_id.get(&fname).filter(|s| !s.is_empty()))
                    .cloned()
            };
            fid = lookup(&maps).unwrap_or_else(|| {
                vault_core::merge_registry_md(vault, &mut maps);
                lookup(&maps).unwrap_or_else(|| "N/A".to_string())
            });
        }

        print!("{}", format_tid_block(&fid, &stem, &rel));
        return 0;
    }

    if maps.id_to_stem.contains_key(&q) || maps.id_to_rel.contains_key(&q) {
        let st = maps.id_to_stem.get(&q).map(String::as_str).unwrap_or("N/A");
        let rel = maps.id_to_rel.get(&q).map(String::as_str).unwrap_or("N/A");
        print!("{}", format_tid_block(&q, st, rel));
        return 0;
    }

    eprintln!("[MISS] Not found in registry or vault: {raw_query}");
    1
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_normalize_query() {
        assert_eq!(
            normalize_query("  [[,.ruskill.test|alias#sec]]  "),
            ",.ruskill.test"
        );
        assert_eq!(normalize_query("note.md"), "note");
        assert_eq!(normalize_query("[[note.md#H1]]"), "note");
        assert_eq!(normalize_query("gh2tj6tq7o"), "gh2tj6tq7o");
    }

    #[test]
    fn test_format_tid_block_spacing() {
        let out = format_tid_block("gh2tj6tq7o", "AGENTS", "AGENTS.md");
        assert_eq!(
            out,
            "file_id : gh2tj6tq7o\nstem    : AGENTS\npath    : AGENTS.md\noutlink : - \"gh2tj6tq7o\"  # AGENTS\n"
        );
    }
}
