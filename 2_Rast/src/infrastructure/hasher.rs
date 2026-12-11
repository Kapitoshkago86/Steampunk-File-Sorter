use crate::domain::entities::{CategoryId, FileItem, HashAlgorithm, KeepStrategy};
use md5::Md5;
use rayon::prelude::*;
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::Path;
use xxhash_rust::xxh64::Xxh64;

const FAST_HEAD_BYTES: usize = 8192;

/// A group of duplicate files (`keep` + `duplicates` to remove).
#[derive(Debug, Clone)]
pub struct DuplicateGroup {
    pub hash_hex: String,
    pub keep: FileItem,
    pub duplicates: Vec<FileItem>,
}

/// Finds duplicate file groups using Version 1's 3-stage pipeline:
/// 1. Group by exact file size (skipping unique sizes and 0-byte files).
/// 2. Quick head-byte compare (first 8 KB).
/// 3. Parallel full hashing (`xxh64`, `sha256`, or `md5`) via `rayon`.
#[must_use]
pub fn find_duplicates(
    files: &[FileItem],
    strategy: KeepStrategy,
    algorithm: HashAlgorithm,
    buffer_kb: usize,
    protect_unknown: bool,
) -> Vec<DuplicateGroup> {
    let mut by_size: HashMap<u64, Vec<&FileItem>> = HashMap::new();
    for item in files {
        if item.size == 0 {
            continue;
        }
        if protect_unknown && item.category == CategoryId::Other {
            continue;
        }
        by_size.entry(item.size).or_default().push(item);
    }

    let size_candidates: Vec<Vec<&FileItem>> = by_size
        .into_values()
        .filter(|group| group.len() > 1)
        .collect();

    // Stage 2: quick head hash
    let mut head_candidates: Vec<Vec<&FileItem>> = Vec::new();
    for group in size_candidates {
        let mut by_head: HashMap<u64, Vec<&FileItem>> = HashMap::new();
        for item in group {
            if let Some(h) = hash_head(&item.path) {
                by_head.entry(h).or_default().push(item);
            }
        }
        for sub in by_head.into_values() {
            if sub.len() > 1 {
                head_candidates.push(sub);
            }
        }
    }

    // Stage 3: parallel full hash with selected algorithm
    let buf_bytes = buffer_kb.clamp(32, 4096) * 1024;
    let items_to_hash: Vec<&FileItem> = head_candidates.into_iter().flatten().collect();

    let hashed: Vec<(String, &FileItem)> = items_to_hash
        .par_iter()
        .filter_map(|&item| hash_full(&item.path, algorithm, buf_bytes).map(|h| (h, item)))
        .collect();

    let mut by_full: HashMap<(u64, String), Vec<FileItem>> = HashMap::new();
    for (h, item) in hashed {
        by_full.entry((item.size, h)).or_default().push(item.clone());
    }

    let mut groups = Vec::new();
    for ((_, hash_hex), mut group) in by_full {
        if group.len() < 2 {
            continue;
        }
        let keep_idx = select_keep_index(&group, strategy);
        let keep = group.swap_remove(keep_idx);
        groups.push(DuplicateGroup {
            hash_hex,
            keep,
            duplicates: group,
        });
    }
    groups
}

fn hash_head(path: &Path) -> Option<u64> {
    let mut file = File::open(path).ok()?;
    let mut buf = [0_u8; FAST_HEAD_BYTES];
    let n = file.read(&mut buf).ok()?;
    Some(xxhash_rust::xxh64::xxh64(&buf[..n], 0))
}

fn hash_full(path: &Path, algorithm: HashAlgorithm, buf_size: usize) -> Option<String> {
    let file = File::open(path).ok()?;
    let mut reader = BufReader::with_capacity(buf_size, file);
    let mut buf = vec![0_u8; buf_size];

    match algorithm {
        HashAlgorithm::XxHash64 => {
            let mut hasher = Xxh64::new(0);
            loop {
                let n = reader.read(&mut buf).ok()?;
                if n == 0 {
                    break;
                }
                hasher.update(&buf[..n]);
            }
            Some(format!("{:016x}", hasher.digest()))
        }
        HashAlgorithm::Sha256 => {
            let mut hasher = Sha256::new();
            loop {
                let n = reader.read(&mut buf).ok()?;
                if n == 0 {
                    break;
                }
                hasher.update(&buf[..n]);
            }
            Some(bytes_to_hex(&hasher.finalize()))
        }
        HashAlgorithm::Md5 => {
            let mut hasher = Md5::new();
            loop {
                let n = reader.read(&mut buf).ok()?;
                if n == 0 {
                    break;
                }
                hasher.update(&buf[..n]);
            }
            Some(bytes_to_hex(&hasher.finalize()))
        }
    }
}

fn bytes_to_hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        let _ = write!(out, "{b:02x}");
    }
    out
}

/// Selects the index of the file to keep using Version 1's exact rules.
#[must_use]
pub fn select_keep_index(group: &[FileItem], strategy: KeepStrategy) -> usize {
    if group.is_empty() {
        return 0;
    }
    match strategy {
        KeepStrategy::First => 0,
        KeepStrategy::Newest => group
            .iter()
            .enumerate()
            .max_by_key(|(_, f)| f.modified_time)
            .map_or(0, |(i, _)| i),
        KeepStrategy::Oldest => group
            .iter()
            .enumerate()
            .min_by_key(|(_, f)| (f.modified_time, f.path.as_os_str().len()))
            .map_or(0, |(i, _)| i),
        KeepStrategy::Largest => group
            .iter()
            .enumerate()
            .max_by_key(|(_, f)| f.size)
            .map_or(0, |(i, _)| i),
        KeepStrategy::BestQuality => group
            .iter()
            .enumerate()
            .max_by_key(|(_, f)| {
                (
                    score_filename_quality(&f.name),
                    std::cmp::Reverse(f.path.as_os_str().len()),
                )
            })
            .map_or(0, |(i, _)| i),
    }
}

/// Version 1's filename quality heuristic.
#[must_use]
fn score_filename_quality(name: &str) -> i32 {
    let lower = name.to_ascii_lowercase();
    let mut score = 100_i32;
    if lower.contains(" копия") || lower.contains(" copy") {
        score -= 50;
    }
    if lower.contains('(') && lower.contains(')') {
        score -= 40;
    }
    if lower.starts_with('~')
        || lower.starts_with('.')
        || lower.ends_with(".tmp")
        || lower.ends_with(".temp")
    {
        score -= 30;
    }
    if !lower.starts_with("img_") && !lower.starts_with("dsc") {
        score += 10;
    }
    score
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::Local;
    use std::path::PathBuf;
    use tempfile::TempDir;

    fn make_item(path: PathBuf, name: &str, size: u64) -> FileItem {
        let now = Local::now();
        FileItem {
            path,
            name: name.to_owned(),
            size,
            extension: "txt".to_owned(),
            modified_time: now,
            created_time: now,
            relative_parent: None,
            is_hidden: false,
            is_system: false,
            category: CategoryId::Documents,
            subcategory: "Текстовые документы".to_owned(),
            date_taken: None,
            error: None,
        }
    }

    #[test]
    fn best_quality_and_all_hash_algorithms_detect_duplicates() {
        let dir = TempDir::new().expect("tempdir");
        let p1 = dir.path().join("photo (1).jpg");
        let p2 = dir.path().join("vacation_sunset.jpg");
        std::fs::write(&p1, b"identical-payload-12345").expect("write");
        std::fs::write(&p2, b"identical-payload-12345").expect("write");

        let items = vec![
            make_item(p1, "photo (1).jpg", 23),
            make_item(p2.clone(), "vacation_sunset.jpg", 23),
        ];
        for algo in [HashAlgorithm::XxHash64, HashAlgorithm::Sha256, HashAlgorithm::Md5] {
            let groups = find_duplicates(&items, KeepStrategy::BestQuality, algo, 64, false);
            assert_eq!(groups.len(), 1);
            assert_eq!(groups[0].keep.path, p2);
            assert_eq!(groups[0].duplicates.len(), 1);
        }
    }
}
