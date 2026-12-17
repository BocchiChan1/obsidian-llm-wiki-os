use once_cell::sync::Lazy;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::{BTreeMap, HashMap};
use std::fs;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;
use vault_core::folder_id::{dir_by_id, rel_by_id};
use walkdir::WalkDir;

pub const SKIP_DIRS: &[&str] = &[
    "917.vendor", // R-FID-EXEMPT: retired-folder-guard
    ".git",
    ".obsidian",
    ".trash",
];

static SCORE_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(\d{3})\s*/\s*600").expect("valid score regex"));
static DATE_RE: Lazy<Regex> =
    Lazy::new(|| Regex::new(r"(2026-\d{2}-\d{2})").expect("valid date regex"));

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize)]
pub struct HomeDashboardStats {
    pub vault_100: usize,
    pub plan_200: usize,
    pub spaces_320: usize,
    pub projects_310: usize,
    pub outbox_800: usize,
    pub wiki_hubs: usize,
    pub total_raw: usize,
    pub today_digests: usize,
    pub practice_sessions: usize,
    pub practice_points: Vec<(String, u32)>,
    pub daily_mtime_counts: HashMap<String, usize>,
}

/// Howard Hinnant's civil-from-days algorithm (days since 1970-01-01 -> proleptic Gregorian Y-M-D).
pub fn civil_from_days(z: i64) -> (i64, u32, u32) {
    let z = z + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = (z - era * 146_097) as u64;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let y = yoe as i64 + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = if m <= 2 { y + 1 } else { y };
    (y, m as u32, d as u32)
}

/// Convert a Unix timestamp (seconds) plus timezone offset (seconds) into `YYYY-MM-DD`.
pub fn epoch_secs_to_ymd(epoch_secs: f64, tz_offset_secs: i64) -> String {
    let local_secs = (epoch_secs.floor() as i64).saturating_add(tz_offset_secs);
    let days = local_secs.div_euclid(86_400);
    let (y, m, d) = civil_from_days(days);
    format!("{y:04}-{m:02}-{d:02}")
}

fn is_skip_dir(name: &str) -> bool {
    SKIP_DIRS.contains(&name)
}

fn path_starts_with_ci(path: &Path, prefix: &Path) -> bool {
    let p_norm = path.to_string_lossy().replace('\\', "/");
    let pfx_norm = prefix
        .to_string_lossy()
        .replace('\\', "/")
        .trim_end_matches('/')
        .to_string();
    if pfx_norm.is_empty() {
        return true;
    }
    if p_norm.eq_ignore_ascii_case(&pfx_norm) {
        return true;
    }
    p_norm.len() > pfx_norm.len()
        && p_norm.is_char_boundary(pfx_norm.len())
        && p_norm[..pfx_norm.len()].eq_ignore_ascii_case(&pfx_norm)
        && p_norm.as_bytes().get(pfx_norm.len()) == Some(&b'/')
}

fn is_md_filename(name: &str) -> bool {
    let b = name.as_bytes();
    b.len() >= 3 && b[b.len() - 3..].eq_ignore_ascii_case(b".md")
}

fn metadata_mtime_secs(meta: &fs::Metadata) -> Option<f64> {
    let modified = meta.modified().ok()?;
    match modified.duration_since(UNIX_EPOCH) {
        Ok(d) => Some(d.as_secs_f64()),
        Err(e) => Some(-e.duration().as_secs_f64()),
    }
}

fn collect_md_paths(root: &Path) -> Vec<PathBuf> {
    if !root.is_dir() {
        return Vec::new();
    }
    WalkDir::new(root)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                return !is_skip_dir(&e.file_name().to_string_lossy());
            }
            true
        })
        .flatten()
        .filter(|e| e.file_type().is_file() && is_md_filename(&e.file_name().to_string_lossy()))
        .map(|e| e.into_path())
        .collect()
}

fn count_md(root: &Path) -> usize {
    if !root.is_dir() {
        return 0;
    }
    WalkDir::new(root)
        .into_iter()
        .filter_entry(|e| {
            if e.depth() == 0 {
                return true;
            }
            if e.file_type().is_dir() {
                return !is_skip_dir(&e.file_name().to_string_lossy());
            }
            true
        })
        .flatten()
        .filter(|e| e.file_type().is_file() && is_md_filename(&e.file_name().to_string_lossy()))
        .count()
}

fn collect_daily_counts_for_paths(
    paths: &[PathBuf],
    cutoff: f64,
    tz_offset_secs: i64,
) -> HashMap<String, usize> {
    paths
        .par_iter()
        .filter_map(|p| {
            let meta = fs::metadata(p).ok()?;
            let mt = metadata_mtime_secs(&meta)?;
            if mt >= cutoff {
                Some(epoch_secs_to_ymd(mt, tz_offset_secs))
            } else {
                None
            }
        })
        .fold(HashMap::new, |mut acc, day| {
            *acc.entry(day).or_insert(0) += 1;
            acc
        })
        .reduce(HashMap::new, |mut a, b| {
            for (k, v) in b {
                *a.entry(k).or_insert(0) += v;
            }
            a
        })
}

fn collect_practice_stats(practice_raw_dir: &Path) -> (usize, Vec<(String, u32)>) {
    if !practice_raw_dir.is_dir() {
        return (0, Vec::new());
    }
    let Ok(entries) = fs::read_dir(practice_raw_dir) else {
        return (0, Vec::new());
    };

    let mut matched_paths: Vec<PathBuf> = entries
        .flatten()
        .map(|e| e.path())
        .filter(|p| {
            p.file_name()
                .map(|n| {
                    n.to_string_lossy()
                        .to_ascii_lowercase()
                        .contains("daily-feedback")
                })
                .unwrap_or(false)
        })
        .collect();
    matched_paths.sort();

    let practice_sessions = matched_paths.len();
    let mut points: BTreeMap<String, u32> = BTreeMap::new();

    for path in matched_paths {
        if !path.is_file() {
            continue;
        }
        let Some(fname) = path.file_name().map(|n| n.to_string_lossy().into_owned()) else {
            continue;
        };
        let Some(date_cap) = DATE_RE.captures(&fname) else {
            continue;
        };
        let Ok(bytes) = fs::read(&path) else {
            continue;
        };
        let txt = String::from_utf8_lossy(&bytes);
        let first_score = SCORE_RE.captures_iter(&txt).find_map(|cap| {
            let val = cap[1].parse::<u32>().ok()?;
            (250..=600).contains(&val).then_some(val)
        });
        if let Some(score) = first_score {
            points.insert(date_cap[1].to_string(), score);
        }
    }

    (practice_sessions, points.into_iter().collect())
}

/// Exact port of `,.py.home.sync-dashboard.py` (`collect_vault_stats`, `collect_practice_scores`,
/// and the live mtime portion of `collect_daily_activity`).
pub fn collect_home_dashboard_stats(
    vault: &Path,
    today_str: &str,
    activity_days: i64,
    now_epoch_secs: f64,
    tz_offset_secs: i64,
) -> HomeDashboardStats {
    let raw_dir = dir_by_id(vault, "llmwikiraw", "");
    let wiki_dir = dir_by_id(vault, "llmwikikb1", "");
    let workpaper_dir = dir_by_id(vault, "9dtpca1c1d", "");
    let home_dir = dir_by_id(vault, "2qyjuircti", "");
    let practice_raw_dir = raw_dir.join(rel_by_id(vault, "pract321fn", ""));
    let surface_outbox_dir = dir_by_id(vault, "zxysyas47h", "");

    // Collect paths in parallel across independent roots
    let (
        (raw_md_files, workpaper_md_files),
        ((home_md_files, wiki_hubs), (surface_outbox_cnt, practice_res)),
    ) = rayon::join(
        || {
            rayon::join(
                || collect_md_paths(&raw_dir),
                || collect_md_paths(&workpaper_dir),
            )
        },
        || {
            rayon::join(
                || rayon::join(|| collect_md_paths(&home_dir), || count_md(&wiki_dir)),
                || {
                    rayon::join(
                        || count_md(&surface_outbox_dir),
                        || collect_practice_stats(&practice_raw_dir),
                    )
                },
            )
        },
    );

    let sub_vault_100 = raw_dir.join(rel_by_id(vault, "dttqnjmvhe", ""));
    let sub_plan_200 = raw_dir.join(rel_by_id(vault, "mtaxz5crmo", ""));
    let sub_spaces_320 = raw_dir.join(rel_by_id(vault, "uvy16edfn5", ""));
    let sub_projects_310 = raw_dir.join(rel_by_id(vault, "1zv6ku6sdm", ""));
    let sub_outbox_raw = raw_dir.join(rel_by_id(vault, "zxysyas47h", ""));

    let media_rel = rel_by_id(vault, "2ehb4j186w", "");
    let feed_rel = rel_by_id(vault, "feed00001a", "");
    let media_today_dir = if today_str.is_empty() {
        None
    } else {
        Some(raw_dir.join(&media_rel).join(today_str))
    };
    let feed_today_dir = if today_str.is_empty() {
        None
    } else {
        Some(raw_dir.join(&feed_rel).join(today_str))
    };

    let mut vault_100 = 0usize;
    let mut raw_plan_200 = 0usize;
    let mut spaces_320 = 0usize;
    let mut raw_projects_310 = 0usize;
    let mut raw_outbox = 0usize;
    let mut today_digests = 0usize;

    for p in &raw_md_files {
        if path_starts_with_ci(p, &sub_vault_100) {
            vault_100 += 1;
        }
        if path_starts_with_ci(p, &sub_plan_200) {
            raw_plan_200 += 1;
            if media_today_dir
                .as_ref()
                .is_some_and(|d| p != d && path_starts_with_ci(p, d))
                || feed_today_dir
                    .as_ref()
                    .is_some_and(|d| p != d && path_starts_with_ci(p, d))
            {
                today_digests += 1;
            }
        }
        if path_starts_with_ci(p, &sub_spaces_320) {
            spaces_320 += 1;
        }
        if path_starts_with_ci(p, &sub_projects_310) {
            raw_projects_310 += 1;
        }
        if path_starts_with_ci(p, &sub_outbox_raw) {
            raw_outbox += 1;
        }
    }

    let workpaper_cnt = workpaper_md_files.len();
    let total_raw = raw_md_files.len() + workpaper_cnt;
    let plan_200 = raw_plan_200 + workpaper_cnt;
    let projects_310 = raw_projects_310 + workpaper_cnt;
    let outbox_800 = raw_outbox + surface_outbox_cnt;

    let cutoff = now_epoch_secs - (activity_days as f64) * 86_400.0;
    let mut all_activity_paths =
        Vec::with_capacity(raw_md_files.len() + workpaper_md_files.len() + home_md_files.len());
    all_activity_paths.extend(raw_md_files);
    all_activity_paths.extend(workpaper_md_files);
    all_activity_paths.extend(home_md_files);

    let daily_mtime_counts =
        collect_daily_counts_for_paths(&all_activity_paths, cutoff, tz_offset_secs);
    let (practice_sessions, practice_points) = practice_res;

    HomeDashboardStats {
        vault_100,
        plan_200,
        spaces_320,
        projects_310,
        outbox_800,
        wiki_hubs,
        total_raw,
        today_digests,
        practice_sessions,
        practice_points,
        daily_mtime_counts,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};
    use std::time::SystemTime;

    static COUNTER: AtomicU64 = AtomicU64::new(0);

    struct TempDir(PathBuf);

    impl TempDir {
        fn new(tag: &str) -> Self {
            let id = COUNTER.fetch_add(1, Ordering::Relaxed);
            let dir = std::env::temp_dir().join(format!(
                "vault_audit_home_stats_{tag}_{}_{}",
                std::process::id(),
                id
            ));
            let _ = fs::remove_dir_all(&dir);
            fs::create_dir_all(&dir).expect("create temp dir");
            Self(dir)
        }

        fn path(&self) -> &Path {
            &self.0
        }
    }

    impl Drop for TempDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn write_file(base: &Path, rel: &str, content: &str) {
        let p = base.join(rel);
        if let Some(parent) = p.parent() {
            fs::create_dir_all(parent).unwrap();
        }
        fs::write(p, content).unwrap();
    }

    #[test]
    fn test_civil_from_days_and_epoch_to_ymd() {
        assert_eq!(civil_from_days(0), (1970, 1, 1));
        assert_eq!(civil_from_days(-1), (1969, 12, 31));
        assert_eq!(civil_from_days(19_782), (2024, 2, 29)); // leap day
        assert_eq!(civil_from_days(19_783), (2024, 3, 1));
        assert_eq!(civil_from_days(10_957), (2000, 1, 1)); // Y2K

        // 2026-11-26 15:30:00 UTC -> 2026-11-27 00:30:00 KST (+9h = +32400s)
        // Days from 1970-01-01 to 2026-11-26:
        // 56 years (1972..2024 = 14 leap years) -> 56*365 + 14 = 20454 (2026-01-01)
        // Jan..Oct in non-leap year = 31+28+31+30+31+30+31+31+30+31 = 304
        // + 25 days = 20783 (2026-11-26)
        assert_eq!(civil_from_days(20_783), (2026, 11, 26));
        let ts_utc = (20_783_i64 * 86_400 + 15 * 3600 + 30 * 60) as f64;
        assert_eq!(epoch_secs_to_ymd(ts_utc, 0), "2026-11-26");
        assert_eq!(epoch_secs_to_ymd(ts_utc, 9 * 3600), "2026-11-27");
        assert_eq!(epoch_secs_to_ymd(-1.0, 0), "1969-12-31");
    }

    #[test]
    fn test_collect_counts_practice_and_daily_activity() {
        let td = TempDir::new("stats");
        let v = td.path();
        let raw = rel_by_id(v, "llmwikiraw", "900.maintenance/940.llm-wiki/941.raw");
        let wp_rel = rel_by_id(v, "9dtpca1c1d", "200.Docket/220.Work/222.Drafts");
        let outbox_rel = rel_by_id(v, "zxysyas47h", "400.Archive/480.Publish");
        let wiki_rel = rel_by_id(v, "llmwikikb1", "900.maintenance/940.llm-wiki/942.wiki");
        let hub_rel = rel_by_id(v, "2qyjuircti", "500.Hub");

        // 100.Atlas (2 notes + 1 skipped in .trash + 1 Korean non-md filename for UTF-8 boundary safety)
        write_file(v, &format!("{raw}/100.Atlas/a.md"), "# a\n");
        write_file(v, &format!("{raw}/100.Atlas/sub/b.md"), "# b\n");
        write_file(
            v,
            &format!("{raw}/100.Atlas/.trash/ignored.md"),
            "# trash\n",
        );
        write_file(v, &format!("{raw}/100.Atlas/한글노트.h"), "non-md utf8\n");

        // 200.Docket + today digests
        write_file(
            v,
            &format!("{raw}/200.Docket/210.Routine/211.Rest/211-001.media/2026-11-26/yt1.md"),
            "yt\n",
        );
        write_file(
            v,
            &format!("{raw}/200.Docket/210.Routine/211.Rest/211-002.feeds/2026-11-26/cz1.md"),
            "cz\n",
        );
        write_file(
            v,
            &format!("{raw}/200.Docket/210.Routine/211.Rest/211-001.media/2026-11-25/old.md"),
            "old\n",
        );

        // 320.Lounge + 324.Practice daily-feedback notes
        write_file(
            v,
            &format!("{raw}/300.Field/320.Lounge/324.Practice/,hobby,,practice;daily-feedback-2026-11-24.note.md"),
            "bad 120/600 then real 495 / 600 and 520/600\n",
        );
        write_file(
            v,
            &format!("{raw}/300.Field/320.Lounge/324.Practice/,hobby,,practice;daily-feedback-2026-11-22.note.md"),
            "score: 510/600\n",
        );
        write_file(
            v,
            &format!("{raw}/300.Field/320.Lounge/324.Practice/,hobby,,practice;daily-feedback-2026-11-25.note.md"),
            "no valid score 999/600\n",
        );

        // 311.Projects + drafts
        write_file(
            v,
            &format!("{raw}/300.Field/310.Focus/311.Projects/proj1.md"),
            "lec\n",
        );
        write_file(v, &format!("{wp_rel}/wp1.md"), "wp\n");

        // 480.Publish (both raw + surface)
        write_file(v, &format!("{raw}/{outbox_rel}/o1.md"), "o1\n");
        write_file(v, &format!("{outbox_rel}/o2.md"), "o2\n");

        // 942.wiki & 500.Hub
        write_file(v, &format!("{wiki_rel}/hub1.md"), "hub\n");
        write_file(v, &format!("{hub_rel}/home.md"), "home\n");

        let now_secs = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs_f64();
        let stats = collect_home_dashboard_stats(v, "2026-11-26", 7, now_secs + 10.0, 9 * 3600);

        assert_eq!(stats.vault_100, 2);
        assert_eq!(stats.plan_200, 4); // 3 in raw/200.Docket + 1 draft
        assert_eq!(stats.spaces_320, 3); // 3 practice md notes
        assert_eq!(stats.projects_310, 2); // 1 raw project + 1 workpaper
        assert_eq!(stats.outbox_800, 2); // 1 raw + 1 surface
        assert_eq!(stats.wiki_hubs, 1);
        assert_eq!(stats.total_raw, 11); // 10 raw (excluding .trash) + 1 workpaper
        assert_eq!(stats.today_digests, 2);
        assert_eq!(stats.practice_sessions, 3);
        assert_eq!(
            stats.practice_points,
            vec![
                ("2026-11-22".to_string(), 510),
                ("2026-11-24".to_string(), 495),
            ]
        );
        // All 12 active md files (10 raw + 1 workpaper + 1 home) were just created now
        let total_daily: usize = stats.daily_mtime_counts.values().sum();
        assert_eq!(total_daily, 12);
    }
}
