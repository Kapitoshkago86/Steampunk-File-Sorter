use crate::domain::entities::{CategoryId, FileItem};
use crate::domain::error::SorterError;
use crate::infrastructure::fs_ops::copy_with_buffer;
use image::imageops::FilterType;
use rayon::prelude::*;
use std::collections::HashMap;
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

/// Files sharing the exact same filename (case-insensitive) yet differing in size or content.
#[derive(Debug, Clone)]
pub struct SameNameConflictGroup {
    pub name: String,
    pub files: Vec<FileItem>,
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
    pub same_name_groups: Vec<SameNameConflictGroup>,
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

/// Launches read-only perceptual image similarity, same-name conflict, and broken file check.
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

/// Runs perceptual dHash clustering, same-name/different-size grouping, and image/ZIP integrity checks.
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

    // Detect same-filename conflicts with different file sizes (classic "same name, different video/photo")
    let mut by_name: HashMap<String, Vec<&FileItem>> = HashMap::new();
    for item in files {
        by_name
            .entry(item.name.to_ascii_lowercase())
            .or_default()
            .push(item);
    }
    let mut same_name_groups = Vec::new();
    for (_, list) in by_name {
        if list.len() < 2 {
            continue;
        }
        let first_size = list[0].size;
        if list.iter().any(|f| f.size != first_size) {
            same_name_groups.push(SameNameConflictGroup {
                name: list[0].name.clone(),
                files: list.into_iter().cloned().collect(),
            });
        }
    }

    InspectionReport {
        similar_groups,
        same_name_groups,
        broken_files,
        checked_images,
        checked_archives,
    }
}

/// Safely COPIES (never deletes) doubtful similar photos and same-name conflicting files
/// into `<dest_root>/Сомнительные файлы/` for manual visual inspection.
pub fn export_doubtful_files(
    report: &InspectionReport,
    dest_root: &Path,
    buffer_kb: usize,
) -> Result<usize, SorterError> {
    let base = dest_root.join("Сомнительные файлы");
    let mut copied = 0_usize;

    for (idx, group) in report.similar_groups.iter().enumerate() {
        let dir = base.join("Похожие_фото").join(format!("Группа_{:03}", idx + 1));
        let mut items = vec![&group.representative];
        for (m, _) in &group.members {
            items.push(m);
        }
        for (n, item) in items.into_iter().enumerate() {
            if item.path.exists() {
                let dst = dir.join(format!("{:02}_{}", n + 1, item.name));
                if copy_with_buffer(&item.path, &dst, buffer_kb).is_ok() {
                    copied += 1;
                }
            }
        }
    }

    for (idx, group) in report.same_name_groups.iter().enumerate() {
        let dir = base
            .join("Одинаковые_имена")
            .join(format!("Группа_{:03}", idx + 1));
        for (n, item) in group.files.iter().enumerate() {
            if item.path.exists() {
                let dst = dir.join(format!("{:02}_{}", n + 1, item.name));
                if copy_with_buffer(&item.path, &dst, buffer_kb).is_ok() {
                    copied += 1;
                }
            }
        }
    }

    Ok(copied)
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::Local;
    use image::{Rgb, RgbImage};
    use tempfile::TempDir;

    fn make_item(path: PathBuf, name: &str, ext: &str, size: u64, cat: CategoryId) -> FileItem {
        let now = Local::now();
        FileItem {
            path,
            name: name.to_owned(),
            size,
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
    fn finds_similar_resized_images_broken_zip_and_exports_doubtful_files() {
        let dir = TempDir::new().expect("tempdir");
        let p1 = dir.path().join("pic1.png");
        let p2 = dir.path().join("pic2.png");
        let bad_zip = dir.path().join("corrupt.zip");
        let dup_a = dir.path().join("a").join("clip.mp4");
        let dup_b = dir.path().join("b").join("clip.mp4");
        std::fs::create_dir_all(dup_a.parent().expect("p")).expect("mkdir");
        std::fs::create_dir_all(dup_b.parent().expect("p")).expect("mkdir");

        let mut img = RgbImage::new(32, 32);
        for (x, y, px) in img.enumerate_pixels_mut() {
            *px = Rgb([(x * 7) as u8, (y * 7) as u8, ((x + y) * 3) as u8]);
        }
        img.save(&p1).expect("save p1");
        let resized =
            image::DynamicImage::ImageRgb8(img).resize_exact(16, 16, FilterType::Triangle);
        resized.save(&p2).expect("save p2");
        std::fs::write(&bad_zip, b"not-a-valid-zip").expect("write bad zip");
        std::fs::write(&dup_a, b"video-one").expect("write dup_a");
        std::fs::write(&dup_b, b"video-two-longer").expect("write dup_b");

        let items = vec![
            make_item(p1, "pic1.png", "png", 100, CategoryId::PhotoVideo),
            make_item(p2, "pic2.png", "png", 90, CategoryId::PhotoVideo),
            make_item(bad_zip, "corrupt.zip", "zip", 15, CategoryId::Archives),
            make_item(dup_a, "clip.mp4", "mp4", 9, CategoryId::PhotoVideo),
            make_item(dup_b, "clip.mp4", "mp4", 16, CategoryId::PhotoVideo),
        ];

        let report = run_quality_inspection(&items, 2);
        assert_eq!(report.checked_images, 2);
        assert_eq!(report.similar_groups.len(), 1);
        assert_eq!(report.same_name_groups.len(), 1);
        assert_eq!(report.broken_files.len(), 1);

        let dest = dir.path().join("archive_out");
        let copied = export_doubtful_files(&report, &dest, 64).expect("export");
        assert_eq!(copied, 4);
        assert!(dest.join("Сомнительные файлы").join("Похожие_фото").join("Группа_001").exists());
        assert!(dest.join("Сомнительные файлы").join("Одинаковые_имена").join("Группа_001").exists());
    }
}
