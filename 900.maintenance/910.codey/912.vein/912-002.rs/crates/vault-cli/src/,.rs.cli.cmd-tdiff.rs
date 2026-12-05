use std::fmt::Write as _;
use std::path::Path;
use std::process::Command;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

fn run_git(vault: &Path, args: &[&str]) -> std::io::Result<String> {
    let mut cmd = Command::new("git");
    cmd.args(args).current_dir(vault);
    #[cfg(windows)]
    {
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    let output = cmd.output()?;
    Ok(String::from_utf8_lossy(&output.stdout).into_owned())
}

pub fn format_status_compact(status_out: &str) -> String {
    let lines: Vec<&str> = status_out
        .lines()
        .filter(|ln| !ln.trim().is_empty())
        .collect();
    let mut out = String::new();
    let _ = writeln!(
        out,
        "=== GIT STATUS COMPACT ({} modified/untracked) ===",
        lines.len()
    );
    for ln in lines.iter().take(60) {
        let _ = writeln!(out, "  {ln}");
    }
    if lines.len() > 60 {
        let _ = writeln!(out, "  ... (+{} more)", lines.len() - 60);
    }
    out
}

pub fn format_diff_stat_tail(diff_out: &str) -> String {
    let diff_lines: Vec<&str> = diff_out.lines().collect();
    let start = diff_lines.len().saturating_sub(25);
    let mut out = String::new();
    for ln in &diff_lines[start..] {
        let _ = writeln!(out, "  {ln}");
    }
    out
}

pub fn run(vault: &Path, stat: bool) -> u8 {
    let status_out = match run_git(vault, &["status", "--short"]) {
        Ok(s) => s,
        Err(err) => {
            eprintln!("[ERR] git status: {err}");
            return 1;
        }
    };

    print!("{}", format_status_compact(&status_out));

    if stat {
        match run_git(vault, &["diff", "--stat"]) {
            Ok(diff_out) => {
                print!("{}", format_diff_stat_tail(&diff_out));
            }
            Err(err) => {
                eprintln!("[ERR] git diff --stat: {err}");
                return 1;
            }
        }
    }

    0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_format_status_compact_prefix_and_truncation() {
        let mut raw = String::new();
        for i in 1..=65 {
            raw.push_str(&format!(" M file_{i:02}.md\n"));
        }
        raw.push_str("\n   \n");
        let out = format_status_compact(&raw);
        let out_lines: Vec<&str> = out.lines().collect();
        assert_eq!(
            out_lines[0],
            "=== GIT STATUS COMPACT (65 modified/untracked) ==="
        );
        // Two leading spaces before ` M file_01.md` (matching Python `print(" ", ln)`)
        assert_eq!(out_lines[1], "   M file_01.md");
        assert_eq!(out_lines[60], "   M file_60.md");
        assert_eq!(out_lines[61], "  ... (+5 more)");
        assert_eq!(out_lines.len(), 62);
    }

    #[test]
    fn test_format_diff_stat_tail_keeps_last_25() {
        let mut raw = String::new();
        for i in 1..=30 {
            raw.push_str(&format!(" file_{i:02}.rs | {i} +\n"));
        }
        let out = format_diff_stat_tail(&raw);
        let out_lines: Vec<&str> = out.lines().collect();
        assert_eq!(out_lines.len(), 25);
        assert_eq!(out_lines[0], "   file_06.rs | 6 +");
        assert_eq!(out_lines[24], "   file_30.rs | 30 +");
    }
}
