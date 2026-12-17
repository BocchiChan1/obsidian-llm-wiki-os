#[path = ",.rs.core.folder-id.rs"]
pub mod folder_id;
#[path = ",.rs.core.frontmatter.rs"]
pub mod frontmatter;
#[path = ",.rs.core.id-maps.rs"]
pub mod id_maps;
#[path = ",.rs.core.root.rs"]
pub mod root;
#[path = ",.rs.core.scanner.rs"]
pub mod scanner;
#[path = ",.rs.core.sha.rs"]
pub mod sha;

pub use folder_id::{dir_by_id, name_by_id, rel_by_id};
pub use frontmatter::{
    extract_file_id_from_head, extract_ids_outlink, parse_yaml_keys, split_frontmatter,
    OutlinkEntry, YamlValue,
};
pub use id_maps::{
    load_fast_cache_only, load_id_maps, merge_registry_md, resolve_target_path, IdMaps,
};
pub use root::{
    find_vault_root, has_vault_marker, normalize_slash, strip_win_verbatim, to_vault_rel,
};
pub use scanner::{
    excluded_dir_set, is_conflict_filename, is_excluded_dir, is_excluded_dir_in, iter_md_files,
    scan_file_id_index, STATIC_EXCLUDE_DIRS,
};
pub use sha::{sha256_file_info, ShaFileInfo};
