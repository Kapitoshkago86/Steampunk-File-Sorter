use crate::domain::entities::{CategoryId, FileItem};
use image::imageops::FilterType;
use rayon::prelude::*;
use std::fs::File;
use std::path::{Path, PathBuf};
use std::sync::mpsc;

const MAX_HAMMING_DISTANCE: u32 = 6;

/// A group of visually similar images found via perceptual 8x8 dHash (`czkawka`-style).
#[derive(Debug, Clone)]
pub struct SimilarImageGroup {
    pub representative: FileItem,
    pub members: Vec<(FileItem, u32)>,
}

/// A corrupted or unreadable image/archive detected during quality inspection.
#[derive(Debug, Clone)]
pub struct BrokenFileEntry {
    pub path: PathBuf,
    pub reason: String,
}

/// Read-only archive quality report produced by background inspection.
#[derive(Debug, Clone, Default)]
pub struct InspectionReport {
    pub similar_groups: Vec<SimilarImageGroup>,
    pub broken_files: Vec<BrokenFileEntry>,
    pub checked_images: usize,
    pub checked_archives: usize,
}

/// Computes a 64-bit difference hash (dHash) over a 9x8 grayscale thumbnail.
#[must_use]
pub fn compute_dhash(path: &Path) -> Option<u64> {
    let img = image::open(path).ok()?;
    let gray = img.resize_exact(9, 8, FilterType::Triangle).to_luma8();
    let mut hash = 0_u64;
    let mut bit = 0_u32;

    for y in 0..8_u32 {
        for x in 0..8_u32 {
            let left = gray.get_pixel(x, y)[0];
            let right = gray.get_pixel(x + 1, y)[0];
            if left > right {
                hash |= 1_u64 << bit;
            }
            bit += 1;
        }
    }
    Some(hash)
}

/// Launches read-only perceptual image similarity + broken image/ZIP check on a background thread.
pub fn spawn_quality_inspection(
    files: Vec<FileItem>,
    thread_count: usize,
) -> mpsc::Receiver<InspectionReport> {
    let (tx, rx) = mpsc::channel();
    std::thread::spawn(move || {
        let report = run_quality_inspection(&files, thread_count);
        let _ = tx.send(report);
    });
    rx
}

/// Runs perceptual dHash clustering and image/ZIP integrity checks in parallel.
#[must_use]
pub fn run_quality_inspection(files: &[FileItem], thread_count: usize) -> InspectionReport {
    enum ItemCheck {
        ImageOk(usize, u64),
        Broken(BrokenFileEntry),
        ArchiveOk,
        Skipped,
    }

    let check_fn = || {
        files
            .par_iter()
            .enumerate()
            .map(|(idx, item)| {
                let ext = item.extension.as_str();
                if matches!(
                    ext,
                    "jpg" | "jpeg" | "png" | "gif" | "bmp" | "webp" | "ico"
                ) {
                    if let Some(h) = compute_dhash(&item.path) {
                        ItemCheck::ImageOk(idx, h)
                    } else {
                        ItemCheck::Broken(BrokenFileEntry {
                            path: item.path.clone(),
                            reason: "повреждённое или нечитаемое изображение".to_owned(),
                        })
                    }
                } else if item.category == CategoryId::Archives
                    && matches!(ext, "zip" | "docx" | "xlsx" | "pptx" | "epub" | "apk" | "jar")
                {
                    match File::open(&item.path).ok().and_then(|f| zip::ZipArchive::new(f).ok()) {
                        Some(_) => ItemCheck::ArchiveOk,
                        None => ItemCheck::Broken(BrokenFileEntry {
                            path: item.path.clone(),
                            reason: "повреждённый ZIP-контейнер".to_owned(),
                        }),
                    }
                } else {
                    ItemCheck::Skipped
                }
            })
            .collect::<Vec<ItemCheck>>()
    };

    let results = match rayon::ThreadPoolBuilder::new()
        .num_threads(thread_count.clamp(1, 32))
        .build()
    {
        Ok(pool) => pool.install(check_fn),
        Err(_) => check_fn(),
    };

    let mut image_hashes: Vec<(&FileItem, u64)> = Vec::new();
    let mut broken_files = Vec::new();
    let mut checked_archives = 0_usize;

    for res in results {
        match res {
            ItemCheck::ImageOk(idx, h) => image_hashes.push((&files[idx], h)),
            ItemCheck::Broken(entry) => broken_files.push(entry),
            ItemCheck::ArchiveOk => checked_archives += 1,
            ItemCheck::Skipped => {}
        }
    }

    let checked_images = image_hashes.len();
    let mut visited = vec![false; checked_images];
    let mut similar_groups = Vec::new();

    for i in 0..checked_images {
        if visited[i] {
            continue;
        }
        let (rep, h_i) = image_hashes[i];
        let mut members = Vec::new();

        for j in (i + 1)..checked_images {
            if visited[j] {
                continue;
            }
            let (cand, h_j) = image_hashes[j];
            let dist = (h_i ^ h_j).count_ones();
            if dist <= MAX_HAMMING_DISTANCE {
                visited[j] = true;
                members.push((cand.clone(), dist));
            }
        }

        if !members.is_empty() {
            visited[i] = true;
            similar_groups.push(SimilarImageGroup {
                representative: rep.clone(),
                members,
            });
        }
    }

    InspectionReport {
        similar_groups,
        broken_files,
        checked_images,
        checked_archives,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::domain::entities::CategoryId;
    use chrono::Local;
    use image::{Rgb, RgbImage};
    use tempfile::TempDir;

    fn make_item(path: PathBuf, name: &str, ext: &str, cat: CategoryId) -> FileItem {
        let now = Local::now();
        FileItem {
            path,
            name: name.to_owned(),
            size: 100,
            extension: ext.to_owned(),
            modified_time: now,
            created_time: now,
            relative_parent: None,
            is_hidden: false,
            is_system: false,
            category: cat,
            subcategory: String::new(),
            date_taken: None,
            error: None,
        }
    }

    #[test]
    fn finds_similar_resized_images_and_broken_zip() {
        let dir = TempDir::new().expect("tempdir");
        let p1 = dir.path().join("pic1.png");
        let p2 = dir.path().join("pic2.png");
        let bad_zip = dir.path().join("corrupt.zip");

        let mut img = RgbImage::new(32, 32);
        for (x, y, px) in img.enumerate_pixels_mut() {
            *px = Rgb([(x * 7) as u8, (y * 7) as u8, ((x + y) * 3) as u8]);
        }
        img.save(&p1).expect("save p1");
        let resized = image::DynamicImage::ImageRgb8(img).resize_exact(16, 16, FilterType::Triangle);
        resized.save(&p2).expect("save p2");
        std::fs::write(&bad_zip, b"not-a-valid-zip").expect("write bad zip");

        let items = vec![
            make_item(p1, "pic1.png", "png", CategoryId::PhotoVideo),
            make_item(p2, "pic2.png", "png", CategoryId::PhotoVideo),
            make_item(bad_zip, "corrupt.zip", "zip", CategoryId::Archives),
        ];

        let report = run_quality_inspection(&items, 2);
        assert_eq!(report.checked_images, 2);
        assert_eq!(report.similar_groups.len(), 1);
        assert_eq!(report.broken_files.len(), 1);
    }
}
