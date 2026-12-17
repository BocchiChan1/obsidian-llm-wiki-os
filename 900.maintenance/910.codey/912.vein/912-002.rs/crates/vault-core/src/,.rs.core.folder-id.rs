use serde::Deserialize;
use std::collections::HashMap;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

use crate::frontmatter::extract_file_id_from_head;
use crate::root::{normalize_slash, strip_win_verbatim};

const BOOTSTRAP_MAP_REL: &str =
    "900.maintenance/910.codey/912.vein/912-008.json/,.json.folder-file-id-map.json"; // file-id-bootstrap

/// Heavy/non-folder-note directories pruned during live rename self-heal scan.
const SELF_HEAL_PRUNE_DIRS: &[&str] = &[
    ".git",
    ".obsidian",
    ".trash",
    ".smart-env",
    ".syncthing",
    ".claude",
    ".cursor",
    ".grok",
    ".makemd",
    ".vscode",
    ".venv",
    ".extracted",
    "node_modules",
    ".node_modules",
    "__pycache__",
    "target",
    "audit-wt",
    "_runtime",
    "npm-cache",
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    "914-009.onnx",
    "914-010.lance",
    "vault_chunks.lance",
];

/// Permanent folder `file_id`s whose children contain bulk notes/logs rather than mapped folder notes.
const SELF_HEAL_NO_DESCEND_FIDS: &[&str] = &[
    "llmwikiraw", // 941.raw
    "fncb0becba", // 919.logs
    "5tewnjdbnu", // 939.logs
    "llmwikilog", // 949.logs
];

#[derive(Deserialize)]
struct FolderMapJson {
    #[serde(default)]
    id_to_path: HashMap<String, String>,
}

#[derive(Default)]
struct VaultFolderCache {
    id_to_path: HashMap<String, String>,
    scanned_live: bool,
}

static FOLDER_MAP_CACHE: OnceLock<Mutex<HashMap<PathBuf, VaultFolderCache>>> = OnceLock::new();

fn vault_cache_key(vault: &Path) -> PathBuf {
    strip_win_verbatim(&fs::canonicalize(vault).unwrap_or_else(|_| vault.to_path_buf()))
}

fn clean_rel(raw: &str) -> String {
    normalize_slash(raw).trim_matches('/').to_string()
}

fn load_map_for_vault(vault: &Path) -> VaultFolderCache {
    let map_path = vault.join(BOOTSTRAP_MAP_REL);
    let Ok(bytes) = fs::read(&map_path) else {
        return VaultFolderCache::default();
    };
    let Ok(parsed) = serde_json::from_slice::<FolderMapJson>(&bytes) else {
        return VaultFolderCache::default();
    };
    let mut id_to_path = HashMap::with_capacity(parsed.id_to_path.len());
    for (fid, rel) in parsed.id_to_path {
        let norm = clean_rel(&rel);
        if !fid.is_empty() && !norm.is_empty() {
            id_to_path.insert(fid, norm);
        }
    }
    VaultFolderCache {
        id_to_path,
        scanned_live: false,
    }
}

fn read_head_1500(path: &Path) -> Option<String> {
    let mut f = fs::File::open(path).ok()?;
    let mut buf = [0u8; 1500];
    let n = f.read(&mut buf).ok()?;
    Some(String::from_utf8_lossy(&buf[..n]).into_owned())
}

fn looks_like_folder_note(head: &str) -> bool {
    head.contains("folder_path:")
        || head.contains("type: \"folder\"")
        || head.contains("type: 'folder'")
        || head.contains("type: folder")
        || head.contains("- \"folder\"")
        || head.contains("- 'folder'")
}

fn is_self_heal_pruned_dir(name: &str) -> bool {
    name.starts_with('.') || name.ends_with(".lance") || SELF_HEAL_PRUNE_DIRS.contains(&name)
}

/// Scan vault directories for folder-note `file_id`s to recover from live folder renames.
fn scan_live_folder_notes(vault: &Path) -> HashMap<String, String> {
    let mut out = HashMap::new();
    if !vault.is_dir() {
        return out;
    }

    let mut stack: Vec<(PathBuf, String)> = vec![(vault.to_path_buf(), String::new())];
    while let Some((dir_path, rel_dir)) = stack.pop() {
        let Ok(read_dir) = fs::read_dir(&dir_path) else {
            continue;
        };

        let mut subdirs: Vec<(String, PathBuf)> = Vec::new();
        let mut md_files: Vec<(String, PathBuf)> = Vec::new();
        for entry in read_dir.flatten() {
            let Ok(ft) = entry.file_type() else {
                continue;
            };
            let name = entry.file_name().to_string_lossy().into_owned();
            if ft.is_dir() {
                if !is_self_heal_pruned_dir(&name) {
                    subdirs.push((name, entry.path()));
                }
            } else if ft.is_file() && name.ends_with(".md") {
                md_files.push((name, entry.path()));
            }
        }

        let mut dir_fid: Option<String> = None;
        if !rel_dir.is_empty() {
            let dir_name = dir_path
                .file_name()
                .map(|n| n.to_string_lossy().into_owned())
                .unwrap_or_default();
            let exact_note = format!("{dir_name}.md");

            // 1. Fast path: canonical `<dir_name>/<dir_name>.md` folder note (case-insensitive).
            if let Some((_, note_path)) = md_files
                .iter()
                .find(|(n, _)| n.eq_ignore_ascii_case(&exact_note))
            {
                if let Some(head) = read_head_1500(note_path) {
                    if let Some(fid) = extract_file_id_from_head(&head) {
                        out.insert(fid.clone(), rel_dir.clone());
                        dir_fid = Some(fid);
                    }
                }
            } else {
                // 2. Folder renamed without renaming its inner folder note yet: check small set of non-comma `.md` files.
                let mut checked = 0usize;
                for (fname, fpath) in &md_files {
                    if fname.starts_with(',')
                        || matches!(
                            fname.as_str(),
                            "VAULT.md" | "space.md" | "AGENTS.md" | "README.md" | "SKILL.md"
                        )
                    {
                        continue;
                    }
                    checked += 1;
                    if checked > 8 {
                        break;
                    }
                    if let Some(head) = read_head_1500(fpath) {
                        if looks_like_folder_note(&head) {
                            if let Some(fid) = extract_file_id_from_head(&head) {
                                out.insert(fid.clone(), rel_dir.clone());
                                dir_fid = Some(fid);
                                break;
                            }
                        }
                    }
                }
            }
        }

        if dir_fid
            .as_deref()
            .is_some_and(|fid| SELF_HEAL_NO_DESCEND_FIDS.contains(&fid))
        {
            continue;
        }

        for (sub_name, sub_path) in subdirs {
            let child_rel = if rel_dir.is_empty() {
                sub_name
            } else {
                format!("{rel_dir}/{sub_name}")
            };
            stack.push((sub_path, child_rel));
        }
    }

    out
}

/// Canonical built-in relative path fallback for known permanent folder `file_id`s.
/// Used automatically by `rel_by_id`/`dir_by_id`/`name_by_id` when `fallback` is empty `""`
/// and the vault does not contain a `,.json.folder-file-id-map.json` (e.g., synthetic tests).
fn default_rel_for_id(fid: &str) -> &'static str {
    match fid {
        "7axvmt6wzn" => "000.Inbox",
        "dttqnjmvhe" => "100.Atlas",
        "j3q7hmbg0h" => "100.Atlas/110.Science",
        "ykivdqdm4d" => "100.Atlas/110.Science/111.Natural-science",
        "7g9xxo9itw" => "100.Atlas/120.Humanities",
        "p1ofuioaii" => "100.Atlas/150.Practice",
        "hx0dyz5su3" => "100.Atlas/150.Practice/151.Expertise",
        "3j8i3c9p" => "100.Atlas/150.Practice/151.Expertise/151-001.engineering",
        "mtaxz5crmo" => "200.Docket",
        "2ehb4j186w" => "200.Docket/210.Routine/211.Rest/211-001.media",
        "feed00001a" => "200.Docket/210.Routine/211.Rest/211-002.feeds",
        "9dtpca1c1d" => "200.Docket/220.Work/222.Drafts",
        "wp221ex001" => "200.Docket/220.Work/222.Drafts/project-alpha",
        "sybellfmak" => "300.Field",
        "1zv6ku6sdm" => "300.Field/310.Focus/311.Projects",
        "uvy16edfn5" => "300.Field/320.Lounge",
        "04wq12dbkv" => "300.Field/320.Lounge/321.Media",
        "pract321fn" => "300.Field/320.Lounge/324.Practice",
        "m7ya9m0kgp" => "300.Field/320.Lounge/322.Culture",
        "ibfhlxj8se" => "400.Archive",
        "8eu8aje1jx" => "400.Archive/410.Library/411.Crawls",
        "6243af6a8f" => "400.Archive/410.Library/412.Records",
        "l9ks6rw5ak" => "400.Archive/410.Library",
        "kwy2cto442" => "400.Archive/410.Library/411.Crawls",
        "zxysyas47h" => "400.Archive/480.Publish",
        "qlz39uerzy" => "400.Archive/480.Publish/481.Deliverables",
        "fn7cbbfe2a" => "400.Archive/480.Publish/481.Deliverables/481-025.ipynb",
        "nynoyei5as" => "400.Archive/490.logs",
        "2qyjuircti" => "500.Hub",
        "q0xak1fez2" => "900.maintenance",
        "qonfiizlgk" => "900.maintenance/910.codey",
        "wgw68p7akm" => "900.maintenance/910.codey/911.test",
        "ul8cmvivbi" => "900.maintenance/910.codey/912.vein",
        "jykjezukut" => "900.maintenance/910.codey/912.vein/912-001.py",
        "812bacj472" => "900.maintenance/910.codey/912.vein/912-005.yaml",
        "iyhil0zc7n" => "900.maintenance/910.codey/912.vein/912-006.md",
        "poqfus22ai" => "900.maintenance/910.codey/912.vein/912-008.json",
        "base400000" => "900.maintenance/910.codey/912.vein/912-009.base",
        "ncunbmn3io" => "900.maintenance/910.codey/912.vein/912-009.base/912-009-001.bases",
        "epnk3p2mt8" => "900.maintenance/910.codey/912.vein/912-011.npz",
        "8rhnifpzxq" => "900.maintenance/910.codey/914.data",
        "febnhxds" => "900.maintenance/910.codey/915.code-harness",
        "fncb0becba" => "900.maintenance/910.codey/919.logs",
        "kcrbjvfrab" => "900.maintenance/920.prompt",
        "vxfigvmar0" => "900.maintenance/920.prompt/921.skill",
        "jyu0e5spbk" => "900.maintenance/920.prompt/921.skill/921-000.cskill",
        "rusk1llfd7" => "900.maintenance/920.prompt/921.skill/921-800.ruskill",
        "v3rbn6790m" => "900.maintenance/920.prompt/921.skill/921-900.logs",
        "0ttyzm09eu" => "900.maintenance/920.prompt/928.custom",
        "5tewnjdbnu" => "900.maintenance/930.agent/939.logs",
        "sg9mc0ekak" => "900.maintenance/940.llm-wiki",
        "llmwikiraw" => "900.maintenance/940.llm-wiki/941.raw",
        "llmwikikb1" => "900.maintenance/940.llm-wiki/942.wiki",
        "llmwikilog" => "900.maintenance/940.llm-wiki/949.logs",
        _ => "",
    }
}

/// Resolve a vault folder's relative POSIX path by permanent folder `file_id`.
///
/// Looks up `fid` in the per-vault `OnceLock` cache loaded from
/// `,.json.folder-file-id-map.json`. If `<vault>/<rel>` does not exist on disk
/// (live folder rename!), automatically runs a folder-note self-heal scan and
/// updates the cache, or falls back to `fallback` (or `default_rel_for_id(fid)` when empty).
pub fn rel_by_id(vault: &Path, fid: &str, fallback: &str) -> String {
    let raw_fb = if fallback.is_empty() {
        default_rel_for_id(fid)
    } else {
        fallback
    };
    let clean_fb = clean_rel(raw_fb);
    if fid.is_empty() {
        return clean_fb;
    }

    let key = vault_cache_key(vault);
    let cache = FOLDER_MAP_CACHE.get_or_init(|| Mutex::new(HashMap::new()));

    let (cached_rel, already_scanned) = {
        let mut guard = cache.lock().unwrap_or_else(|e| e.into_inner());
        let entry = guard
            .entry(key.clone())
            .or_insert_with(|| load_map_for_vault(vault));
        (entry.id_to_path.get(fid).cloned(), entry.scanned_live)
    };

    if let Some(rel) = cached_rel {
        if !rel.is_empty() && vault.join(&rel).is_dir() {
            return rel;
        }
        // Cached path is gone on disk -> live folder rename self-heal scan.
        if vault.is_dir() {
            let scanned = scan_live_folder_notes(vault);
            let mut guard = cache.lock().unwrap_or_else(|e| e.into_inner());
            let entry = guard.entry(key).or_default();
            for (k, v) in scanned {
                entry.id_to_path.insert(k, v);
            }
            entry.scanned_live = true;
            if let Some(healed) = entry.id_to_path.get(fid) {
                if !healed.is_empty() && vault.join(healed).is_dir() {
                    return healed.clone();
                }
            }
        }
        return if !clean_fb.is_empty() { clean_fb } else { rel };
    }

    if !vault.is_dir() {
        return clean_fb;
    }
    if !clean_fb.is_empty() && vault.join(&clean_fb).is_dir() {
        return clean_fb;
    }

    if !already_scanned {
        let scanned = scan_live_folder_notes(vault);
        let mut guard = cache.lock().unwrap_or_else(|e| e.into_inner());
        let entry = guard.entry(key).or_default();
        for (k, v) in scanned {
            entry.id_to_path.insert(k, v);
        }
        entry.scanned_live = true;
        if let Some(found) = entry.id_to_path.get(fid) {
            if !found.is_empty() && vault.join(found).is_dir() {
                return found.clone();
            }
        }
    }

    clean_fb
}

/// Resolve a vault folder's full `PathBuf` by permanent folder `file_id`.
pub fn dir_by_id(vault: &Path, fid: &str, fallback: &str) -> PathBuf {
    let rel = rel_by_id(vault, fid, fallback);
    if rel.is_empty() {
        vault.to_path_buf()
    } else {
        vault.join(rel)
    }
}

/// Resolve a vault folder's leaf folder name (`rel.rsplit('/').next()`) by permanent folder `file_id`.
pub fn name_by_id(vault: &Path, fid: &str, fallback: &str) -> String {
    let rel = rel_by_id(vault, fid, fallback);
    let trimmed = rel.trim_end_matches('/');
    trimmed
        .rsplit('/')
        .next()
        .filter(|s| !s.is_empty())
        .unwrap_or_else(|| {
            fallback
                .trim_end_matches('/')
                .rsplit('/')
                .next()
                .unwrap_or(fallback)
        })
        .to_string()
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
                "vault_core_folder_id_{tag}_{}_{}",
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
    }

    impl Drop for TempVault {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn test_o1_cached_lookup_and_live_rename_self_heal() {
        let tv = TempVault::new("rename_heal");
        let v = tv.path();

        // Write bootstrap folder-file-id-map.json mapping permanent id -> initial folder path.
        let map_path = v.join(BOOTSTRAP_MAP_REL);
        fs::create_dir_all(map_path.parent().unwrap()).unwrap();
        let initial_rel = "900.maintenance/910.codey/912.vein/912-001.py"; // R-FID-EXEMPT: test-fixture
        let json = format!(
            "{{\"schema_version\": 1, \"count\": 1, \"id_to_path\": {{\"testfid001\": \"{initial_rel}\"}}}}"
        );
        fs::write(&map_path, json).unwrap();

        let initial_dir = v.join(initial_rel);
        fs::create_dir_all(&initial_dir).unwrap();
        fs::write(
            initial_dir.join("912-001.py.md"),
            "---\ntitle: \"912-001.py\"\nfile_id: \"testfid001\"\ntype:\n  - \"folder\"\n---\n",
        )
        .unwrap();

        // 1. Initial lookup loads JSON into OnceLock cache.
        assert_eq!(rel_by_id(v, "testfid001", "fallback/path"), initial_rel);
        assert_eq!(dir_by_id(v, "testfid001", "fallback/path"), initial_dir);
        assert_eq!(name_by_id(v, "testfid001", "fallback_leaf"), "912-001.py"); // R-FID-EXEMPT: test-fixture

        // 2. Remove JSON map to prove subsequent lookup is served O(1) from OnceLock cache.
        fs::remove_file(&map_path).unwrap();
        assert_eq!(rel_by_id(v, "testfid001", "fallback/path"), initial_rel);

        // 3. Simulate live folder rename (with renamed folder note) WITHOUT updating JSON or cache.
        let renamed_rel = "900.maintenance/910.codey/912.vein/912-099.python"; // R-FID-EXEMPT: test-fixture
        let renamed_dir = v.join(renamed_rel);
        fs::rename(&initial_dir, &renamed_dir).unwrap();
        fs::rename(
            renamed_dir.join("912-001.py.md"),
            renamed_dir.join("912-099.python.md"),
        )
        .unwrap();

        assert_eq!(rel_by_id(v, "testfid001", "fallback/path"), renamed_rel);
        assert_eq!(dir_by_id(v, "testfid001", "fallback/path"), renamed_dir);
        assert_eq!(
            name_by_id(v, "testfid001", "fallback_leaf"),
            "912-099.python"
        );

        // 4. Simulate second live rename WITHOUT renaming the inner folder note yet.
        let renamed2_rel = "900.maintenance/910.codey/912.vein/912-100.py-moved"; // R-FID-EXEMPT: test-fixture
        let renamed2_dir = v.join(renamed2_rel);
        fs::rename(&renamed_dir, &renamed2_dir).unwrap();

        assert_eq!(rel_by_id(v, "testfid001", "fallback/path"), renamed2_rel);
        assert_eq!(
            name_by_id(v, "testfid001", "fallback_leaf"),
            "912-100.py-moved"
        );

        // 5. Deleted folder gracefully falls back to `fallback`.
        fs::remove_dir_all(&renamed2_dir).unwrap();
        assert_eq!(rel_by_id(v, "testfid001", "fallback/path"), "fallback/path");
        assert_eq!(name_by_id(v, "testfid001", "fallback/path"), "path");
    }

    #[test]
    fn test_missing_vault_and_empty_fid_fallback() {
        let missing = Path::new(r"C:\nonexistent_vault_folder_id_test_999999");
        assert_eq!(rel_by_id(missing, "anyfid1234", "a/b/c"), "a/b/c");
        assert_eq!(
            dir_by_id(missing, "anyfid1234", "a/b/c"),
            missing.join("a/b/c")
        );
        assert_eq!(name_by_id(missing, "anyfid1234", "a/b/c"), "c");
        assert_eq!(rel_by_id(missing, "", "x/y"), "x/y");
    }
}
