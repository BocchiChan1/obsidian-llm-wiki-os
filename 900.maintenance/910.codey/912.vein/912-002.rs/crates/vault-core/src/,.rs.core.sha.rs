use anyhow::{Context, Result};
use memchr::{memchr_iter, memmem};
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::fs;
use std::path::Path;

use crate::root::to_vault_rel;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ShaFileInfo {
    pub sha12: String,
    pub sha256: String,
    pub lines: usize,
    pub bytes: usize,
    pub bom: bool,
    pub eol: String,
    pub rel_path: String,
}

/// Compute SHA-256, SHA12, line count, byte size, UTF-8 BOM flag, and EOL style
/// matching `,.py.cli.token-tools.py::cmd_tsha` byte-for-byte.
pub fn sha256_file_info(vault: &Path, path: &Path) -> Result<ShaFileInfo> {
    let raw = fs::read(path).with_context(|| format!("Failed to read {}", path.display()))?;
    let mut hasher = Sha256::new();
    hasher.update(&raw);
    let digest = hasher.finalize();
    let sha256 = hex_lower(&digest);
    let sha12 = sha256[..12].to_string();
    let bom = raw.starts_with(b"\xef\xbb\xbf");
    let crlf = memmem::find(&raw, b"\r\n").is_some();
    let nl_count = memchr_iter(b'\n', &raw).count();
    let lines = nl_count + usize::from(!raw.is_empty() && !raw.ends_with(b"\n"));
    let rel_path = to_vault_rel(vault, path);

    Ok(ShaFileInfo {
        sha12,
        sha256,
        lines,
        bytes: raw.len(),
        bom,
        eol: if crlf { "CRLF" } else { "LF" }.to_string(),
        rel_path,
    })
}

fn hex_lower(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for &b in bytes {
        out.push(HEX[(b >> 4) as usize] as char);
        out.push(HEX[(b & 0x0f) as usize] as char);
    }
    out
}

impl ShaFileInfo {
    /// Format identically to `token-tools.py::cmd_tsha`.
    pub fn format_cli_line(&self) -> String {
        let bom_str = if self.bom { "True" } else { "False" };
        format!(
            "{}  full={}  lines={}  bytes={}  bom={}  eol={}  {}",
            self.sha12, self.sha256, self.lines, self.bytes, bom_str, self.eol, self.rel_path
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::env;

    #[test]
    fn test_sha_file_info_lf_and_crlf() {
        let dir = env::temp_dir().join("vault_core_sha_test");
        let _ = fs::create_dir_all(&dir);
        let p = dir.join("sample.txt");
        fs::write(&p, b"hello\nworld\n").unwrap();
        let info = sha256_file_info(&dir, &p).unwrap();
        assert_eq!(info.lines, 2);
        assert_eq!(info.bytes, 12);
        assert!(!info.bom);
        assert_eq!(info.eol, "LF");
        assert_eq!(info.rel_path, "sample.txt");
        assert_eq!(info.sha12.len(), 12);
        let _ = fs::remove_dir_all(&dir);
    }
}
