use std::path::Path;

pub fn run(vault: &Path, targets: &[String]) -> u8 {
    let mut rc = 0u8;
    for target in targets {
        match vault_core::resolve_target_path(vault, target, None)
            .and_then(|path| vault_core::sha256_file_info(vault, &path))
        {
            Ok(info) => println!("{}", info.format_cli_line()),
            Err(err) => {
                eprintln!("[ERR] {target}: {err}");
                rc = 1;
            }
        }
    }
    rc
}
