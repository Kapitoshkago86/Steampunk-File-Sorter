use crate::domain::categories::{SKIP_DIRS, SKIP_FILES, genitive_month};
use crate::domain::categorizer::Categorizer;
use crate::domain::entities::{
    AppSettings, CategoryId, CategoryStatsMap, ConfirmedDuplicate, ConflictStrategy, FileItem,
    LogLevel, PipelineStage, SortResult,
};
use crate::domain::error::SorterError;
use crate::infrastructure::cache::{CachedFileEntry, ScanCache};
use crate::infrastructure::detector::detect_mime;
use crate::infrastructure::fs_ops::{
    JournalRecord, append_journal_record, copy_with_buffer, is_file_locked,
    is_forbidden_sort_nesting, is_system_protected_path, log_deleted_duplicate, move_file_safe,
    read_last_undoable_session, remove_empty_subdirectories, remove_file_safe, resolve_conflict,
    sanitize_filename, shorten_target_path,
};
use crate::infrastructure::hardware::{PathHint, available_space_bytes_for};
use crate::infrastructure::hasher::find_duplicates;
use crate::infrastructure::metadata::read_media_date;
use crate::infrastructure::report::write_archive_chronicle_html;
use chrono::{DateTime, Datelike, Local};
use jwalk::WalkDir;
use rayon::prelude::*;
use std::collections::{BTreeMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, mpsc};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

/// Live telemetry payload emitted periodically to the GUI thread during execution.
#[derive(Debug, Clone)]
pub struct ProgressSnapshot {
    pub stage: PipelineStage,
    pub processed: usize,
    pub total: usize,
    pub current_path: String,
    pub bytes_processed: u64,
    pub speed_mb_s: f64,
    pub moved: usize,
    pub dupes_found: usize,
    pub live_stats: Option<CategoryStatsMap>,
}

/// Events emitted by background pipeline tasks to the GUI thread.
#[derive(Debug, Clone)]
pub enum PipelineEvent {
    StageChanged(PipelineStage),
    Progress(Box<ProgressSnapshot>),
    Log {
        level: LogLevel,
        message: String,
    },
    Finished {
        operation: PipelineOperationKind,
        result: Result<Box<SortResult>, String>,
    },
}

/// Lightweight operation tag reported in `PipelineEvent::Finished`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PipelineOperationKind {
    Scan,
    FindDuplicates,
    DeleteDuplicates,
    Sort,
    Undo,
}

/// Operation payload passed to `spawn_pipeline`.
#[derive(Debug, Clone)]
pub enum PipelineOperation {
    Scan,
    FindDuplicates,
    DeleteDuplicates(Vec<ConfirmedDuplicate>),
    Sort,
    Undo,
}

impl PipelineOperation {
    #[must_use]
    const fn kind(&self) -> PipelineOperationKind {
        match self {
            Self::Scan => PipelineOperationKind::Scan,
            Self::FindDuplicates => PipelineOperationKind::FindDuplicates,
            Self::DeleteDuplicates(_) => PipelineOperationKind::DeleteDuplicates,
            Self::Sort => PipelineOperationKind::Sort,
            Self::Undo => PipelineOperationKind::Undo,
        }
    }
}

/// Thread-safe pause/cancel controls shared between UI and worker thread.
#[derive(Debug, Clone, Default)]
pub struct PipelineControl {
    pub cancelled: Arc<AtomicBool>,
    pub paused: Arc<AtomicBool>,
}

impl PipelineControl {
    pub fn reset(&self) {
        self.cancelled.store(false, Ordering::Relaxed);
        self.paused.store(false, Ordering::Relaxed);
    }

    pub fn cancel(&self) {
        self.cancelled.store(true, Ordering::Relaxed);
        self.paused.store(false, Ordering::Relaxed);
    }

    pub fn toggle_pause(&self) -> bool {
        let next = !self.paused.load(Ordering::Relaxed);
        self.paused.store(next, Ordering::Relaxed);
        next
    }

    #[must_use]
    pub fn is_paused(&self) -> bool {
        self.paused.load(Ordering::Relaxed)
    }

    #[must_use]
    pub fn is_cancelled(&self) -> bool {
        self.cancelled.load(Ordering::Relaxed)
    }

    fn wait_if_paused(&self) -> Result<(), SorterError> {
        while self.paused.load(Ordering::Relaxed) {
            if self.cancelled.load(Ordering::Relaxed) {
                return Err(SorterError::Cancelled);
            }
            std::thread::sleep(Duration::from_millis(80));
        }
        if self.cancelled.load(Ordering::Relaxed) {
            return Err(SorterError::Cancelled);
        }
        Ok(())
    }
}

/// Paths where `2_Rast` stores its SQLite cache, presets, window state, and JSONL logs.
#[derive(Debug, Clone)]
pub struct RuntimePaths {
    pub cache_dir: PathBuf,
    pub log_dir: PathBuf,
    pub settings_path: PathBuf,
    pub presets_dir: PathBuf,
    pub window_state_path: PathBuf,
}

/// Launches a background pipeline operation across one or more `source_dirs`.
pub fn spawn_pipeline(
    operation: PipelineOperation,
    source_dirs: Vec<PathBuf>,
    dest_dir: PathBuf,
    settings: AppSettings,
    paths: RuntimePaths,
    control: PipelineControl,
    cached_scan: Option<Vec<FileItem>>,
) -> mpsc::Receiver<PipelineEvent> {
    let (tx, rx) = mpsc::channel();
    control.reset();
    let kind = operation.kind();

    std::thread::spawn(move || {
        let outcome = match operation {
            PipelineOperation::Scan => run_scan(&source_dirs, &settings, &paths, &control, &tx),
            PipelineOperation::FindDuplicates => {
                run_find_duplicates(&source_dirs, &settings, &paths, &control, &tx, cached_scan)
            }
            PipelineOperation::DeleteDuplicates(pending) => {
                run_delete_confirmed_duplicates(&pending, &settings, &paths, &control, &tx)
            }
            PipelineOperation::Sort => run_full_sort(
                &source_dirs,
                &dest_dir,
                &settings,
                &paths,
                &control,
                &tx,
                cached_scan,
            ),
            PipelineOperation::Undo => run_undo(&paths, &control, &tx),
        };

        let result_for_ui = match outcome {
            Ok(res) => Ok(Box::new(res)),
            Err(SorterError::Cancelled) => Ok(Box::new(SortResult {
                cancelled: true,
                ..SortResult::default()
            })),
            Err(err) => Err(err.to_string()),
        };

        let _ = tx.send(PipelineEvent::Finished {
            operation: kind,
            result: result_for_ui,
        });
    });

    rx
}

fn emit_log(tx: &mpsc::Sender<PipelineEvent>, level: LogLevel, message: impl Into<String>) {
    let _ = tx.send(PipelineEvent::Log {
        level,
        message: message.into(),
    });
}

fn emit_progress(tx: &mpsc::Sender<PipelineEvent>, snap: ProgressSnapshot) {
    let _ = tx.send(PipelineEvent::Progress(Box::new(snap)));
}

/// Executes Step 1 across one or more `source_dirs`: early directory pruning,
/// extension filtering before `stat()`, SQLite WAL cache, and bounded parallel classification/dates.
pub fn run_scan(
    source_dirs: &[PathBuf],
    settings: &AppSettings,
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
) -> Result<SortResult, SorterError> {
    let valid_roots: Vec<PathBuf> = source_dirs
        .iter()
        .filter(|p| p.is_dir())
        .cloned()
        .collect();
    if valid_roots.is_empty() {
        let missing = source_dirs
            .first()
            .cloned()
            .unwrap_or_else(|| PathBuf::from("."));
        return Err(SorterError::PathNotFound(missing));
    }

    let started = Instant::now();
    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Scanning));
    for root in &valid_roots {
        emit_log(tx, LogLevel::Info, format!("Начата опись склада: {}", root.display()));
    }

    let excluded: HashSet<String> = settings
        .excluded_extensions
        .split_whitespace()
        .map(|s| s.trim().trim_start_matches('.').to_ascii_lowercase())
        .filter(|s| !s.is_empty())
        .collect();

    let max_bytes = if settings.max_file_size_mb > 0 {
        Some(settings.max_file_size_mb.saturating_mul(1024 * 1024))
    } else {
        None
    };

    let mut seen_paths: HashSet<PathBuf> = HashSet::new();
    let mut raw_paths: Vec<RawScannedFile> = Vec::new();
    let skip_sys = settings.skip_system_files;

    for source_dir in &valid_roots {
        let mut walker = WalkDir::new(source_dir)
            .skip_hidden(false)
            .follow_links(false)
            .process_read_dir(move |_depth, _path, _state, children| {
                for entry in children.iter_mut().flatten() {
                    if entry.file_type.is_dir() {
                        let lower = entry.file_name.to_string_lossy().to_ascii_lowercase();
                        if SKIP_DIRS.contains(&lower.as_str())
                            || (skip_sys && lower.starts_with('.'))
                        {
                            entry.read_children_path = None;
                        }
                    }
                }
            });
        if settings.max_scan_depth > 0 {
            walker = walker.max_depth(settings.max_scan_depth);
        }

        for entry in walker.into_iter().flatten() {
            control.wait_if_paused()?;
            let path = entry.path();
            if entry.file_type().is_dir() {
                continue;
            }
            if is_skipped_path(source_dir, &path, settings.skip_system_files) {
                continue;
            }
            // Check excluded extensions BEFORE calling metadata()
            let ext = Categorizer::extract_extension(
                path.file_name().and_then(|n| n.to_str()).unwrap_or(""),
            );
            if !ext.is_empty() && excluded.contains(&ext) {
                continue;
            }
            if !seen_paths.insert(path.clone()) {
                continue;
            }
            let Ok(meta) = entry.metadata() else {
                continue;
            };
            let size = meta.len();
            if let Some(limit) = max_bytes
                && size > limit
            {
                continue;
            }
            let modified_sys = meta.modified().unwrap_or(SystemTime::UNIX_EPOCH);
            let created_sys = meta.created().unwrap_or(modified_sys);
            let mtime_secs = modified_sys
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_secs_f64())
                .unwrap_or(0.0);
            raw_paths.push(RawScannedFile {
                source_root: source_dir.clone(),
                path,
                size,
                modified: DateTime::<Local>::from(modified_sys),
                created: DateTime::<Local>::from(created_sys),
                mtime_secs,
            });
        }
    }

    let total = raw_paths.len();
    let categorizer = Categorizer::new(&settings.custom_extension_rules);
    let cache_key_root = &valid_roots[0];
    let mut cache = if settings.enable_cache {
        ScanCache::open_for_folder(&paths.cache_dir, cache_key_root).ok()
    } else {
        None
    };

    let mut cached_items = Vec::with_capacity(total);
    let mut uncached = Vec::new();
    let mut live_stats: CategoryStatsMap = BTreeMap::new();
    let mut processed_bytes = 0_u64;

    for (idx, raw) in raw_paths.into_iter().enumerate() {
        control.wait_if_paused()?;
        processed_bytes = processed_bytes.saturating_add(raw.size);

        if let Some(c) = cache.as_ref()
            && let Ok(Some(hit)) = c.get(&raw.path, raw.mtime_secs, raw.size)
        {
            let entry = live_stats.entry(hit.category).or_insert((0, 0));
            entry.0 += 1;
            entry.1 = entry.1.saturating_add(raw.size);
            if idx % 150 == 0 || idx + 1 == total {
                let elapsed = started.elapsed().as_secs_f64().max(0.01);
                emit_progress(
                    tx,
                    ProgressSnapshot {
                        stage: PipelineStage::Scanning,
                        processed: idx + 1,
                        total: total.max(1),
                        current_path: raw.path.to_string_lossy().into_owned(),
                        bytes_processed: processed_bytes,
                        speed_mb_s: (processed_bytes as f64 / (1024.0 * 1024.0)) / elapsed,
                        moved: 0,
                        dupes_found: 0,
                        live_stats: Some(live_stats.clone()),
                    },
                );
            }
            cached_items.push(build_file_item(raw, hit.category, hit.subcategory, hit.date_taken));
            continue;
        }
        if idx % 150 == 0 || idx + 1 == total {
            let elapsed = started.elapsed().as_secs_f64().max(0.01);
            emit_progress(
                tx,
                ProgressSnapshot {
                    stage: PipelineStage::Scanning,
                    processed: idx + 1,
                    total: total.max(1),
                    current_path: raw.path.to_string_lossy().into_owned(),
                    bytes_processed: processed_bytes,
                    speed_mb_s: (processed_bytes as f64 / (1024.0 * 1024.0)) / elapsed,
                    moved: 0,
                    dupes_found: 0,
                    live_stats: None,
                },
            );
        }
        uncached.push(raw);
    }

    let classify_par = || {
        uncached
            .into_par_iter()
            .map(|raw| {
                let (cat, sub) = categorizer.categorize_with(
                    &raw.path,
                    settings.deep_signature_detection,
                    detect_mime,
                );
                let date_taken = if cat.is_media() {
                    read_media_date(&raw.path, settings.preserve_exif, raw.modified, raw.created)
                } else {
                    None
                };
                let mtime_secs = raw.mtime_secs;
                let item = build_file_item(raw, cat, sub, date_taken);
                (item, mtime_secs)
            })
            .collect::<Vec<(FileItem, f64)>>()
    };

    let newly_classified = match rayon::ThreadPoolBuilder::new()
        .num_threads(settings.thread_count.clamp(1, 32))
        .build()
    {
        Ok(pool) => pool.install(classify_par),
        Err(_) => classify_par(),
    };

    if let Some(c) = cache.as_mut() {
        let batch: Vec<CachedFileEntry> = newly_classified
            .iter()
            .map(|(item, mtime_secs)| CachedFileEntry {
                path: item.path.clone(),
                mtime_secs: *mtime_secs,
                size: item.size,
                category: item.category,
                subcategory: item.subcategory.clone(),
                date_taken: item.date_taken,
            })
            .collect();
        let _ = c.upsert_batch(&batch);
    }

    cached_items.extend(newly_classified.into_iter().map(|(item, _)| item));

    let (stats, total_size) = summarize_items(&cached_items);
    let duration = started.elapsed().as_secs_f64().max(0.001);
    let speed_mb = (total_size as f64 / (1024.0 * 1024.0)) / duration;

    emit_progress(
        tx,
        ProgressSnapshot {
            stage: PipelineStage::Scanning,
            processed: cached_items.len(),
            total: cached_items.len().max(1),
            current_path: String::new(),
            bytes_processed: total_size,
            speed_mb_s: speed_mb,
            moved: 0,
            dupes_found: 0,
            live_stats: Some(stats.clone()),
        },
    );

    emit_log(
        tx,
        LogLevel::Success,
        format!(
            "Опись завершена: {} перфокарт ({:.2} МБ) за {:.2} с",
            cached_items.len(),
            total_size as f64 / (1024.0 * 1024.0),
            duration
        ),
    );

    Ok(SortResult {
        total_files: cached_items.len(),
        total_size_bytes: total_size,
        duration_seconds: duration,
        average_speed_mb_per_sec: speed_mb,
        category_stats: stats,
        scanned_files: cached_items,
        ..SortResult::default()
    })
}

/// Step 1 of two-step dedup: scans (or reuses scan) and finds 100% duplicates WITHOUT deleting them.
pub fn run_find_duplicates(
    source_dirs: &[PathBuf],
    settings: &AppSettings,
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
    cached_scan: Option<Vec<FileItem>>,
) -> Result<SortResult, SorterError> {
    let mut result = match cached_scan {
        Some(items) if !items.is_empty() => {
            emit_log(
                tx,
                LogLevel::Info,
                format!("Использована готовая опись ({} файлов).", items.len()),
            );
            result_from_scanned(items)
        }
        _ => run_scan(source_dirs, settings, paths, control, tx)?,
    };

    control.wait_if_paused()?;
    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Deduplicating));
    emit_log(
        tx,
        LogLevel::Info,
        format!("Поиск 100% копий ({})...", settings.hash_algorithm.label()),
    );

    let groups = find_duplicates(
        &result.scanned_files,
        settings.duplicate_keep_strategy,
        settings.hash_algorithm,
        settings.io_buffer_size_kb,
        settings.thread_count,
        settings.protect_unknown_from_dedup,
    );

    let mut pending = Vec::new();
    let mut total_bytes = 0_u64;
    for group in groups {
        for dupe in group.duplicates {
            total_bytes = total_bytes.saturating_add(dupe.size);
            pending.push(ConfirmedDuplicate {
                keep_path: group.keep.path.clone(),
                dupe_path: dupe.path,
                size: dupe.size,
                name: dupe.name,
            });
        }
    }

    result.duplicates_found = pending.len();
    result.duplicates_size_bytes = total_bytes;
    result.pending_duplicates = pending;

    emit_log(
        tx,
        LogLevel::Info,
        format!(
            "Найдено 100% копий: {} (ожидают подтверждения «Да, удалить копии»).",
            result.duplicates_found
        ),
    );
    Ok(result)
}

/// Step 2 of two-step dedup: deletes confirmed 100% duplicates after user clicked "Да, удалить копии".
pub fn run_delete_confirmed_duplicates(
    pending: &[ConfirmedDuplicate],
    settings: &AppSettings,
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
) -> Result<SortResult, SorterError> {
    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Deduplicating));
    let total = pending.len();
    let mut result = SortResult {
        duplicates_found: total,
        duplicates_size_bytes: pending.iter().map(|d| d.size).sum(),
        ..SortResult::default()
    };

    for (idx, dupe) in pending.iter().enumerate() {
        control.wait_if_paused()?;
        emit_progress(
            tx,
            ProgressSnapshot {
                stage: PipelineStage::Deduplicating,
                processed: idx + 1,
                total: total.max(1),
                current_path: dupe.dupe_path.to_string_lossy().into_owned(),
                bytes_processed: result.duplicates_size_bytes,
                speed_mb_s: 0.0,
                moved: 0,
                dupes_found: total,
                live_stats: None,
            },
        );

        if settings.read_only_mode || settings.preview_mode {
            continue;
        }
        if settings.backup_before_duplicate_removal {
            let backup_root = if settings.backup_folder.trim().is_empty() {
                dupe.dupe_path
                    .parent()
                    .unwrap_or_else(|| Path::new("."))
                    .join("_BACKUP_DUPES")
            } else {
                PathBuf::from(settings.backup_folder.trim()).join("_BACKUP_DUPES")
            };
            let _ = copy_with_buffer(&dupe.dupe_path, &backup_root.join(&dupe.name), settings.io_buffer_size_kb);
        }

        match remove_file_safe(&dupe.dupe_path, settings.use_recycle_bin) {
            Ok(()) => {
                result.duplicates_removed += 1;
                result.space_saved_bytes = result.space_saved_bytes.saturating_add(dupe.size);
                let _ = log_deleted_duplicate(
                    &paths.log_dir,
                    &dupe.dupe_path,
                    &dupe.keep_path,
                    dupe.size,
                    settings.use_recycle_bin,
                );
            }
            Err(err) => {
                result.errors_count += 1;
                result
                    .error_files
                    .push(format!("{}: {err}", dupe.dupe_path.display()));
            }
        }
    }

    emit_log(
        tx,
        LogLevel::Success,
        format!(
            "Удалено 100% копий: {} из {} (сбережено {:.2} МБ)",
            result.duplicates_removed,
            total,
            result.space_saved_bytes as f64 / (1024.0 * 1024.0)
        ),
    );
    Ok(result)
}

fn dedup_items_inline(
    result: &mut SortResult,
    settings: &AppSettings,
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
) -> Result<(), SorterError> {
    control.wait_if_paused()?;
    let started = Instant::now();
    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Deduplicating));
    emit_log(
        tx,
        LogLevel::Info,
        format!("Отсев 100% двойников ({})...", settings.hash_algorithm.label()),
    );

    let groups = find_duplicates(
        &result.scanned_files,
        settings.duplicate_keep_strategy,
        settings.hash_algorithm,
        settings.io_buffer_size_kb,
        settings.thread_count,
        settings.protect_unknown_from_dedup,
    );

    let total_dupes: usize = groups.iter().map(|g| g.duplicates.len()).sum();
    result.duplicates_found = total_dupes;
    result.duplicates_size_bytes = groups
        .iter()
        .flat_map(|g| g.duplicates.iter())
        .map(|d| d.size)
        .sum();

    let mut doomed_paths = HashSet::new();
    let mut processed = 0_usize;
    let mut processed_bytes = 0_u64;

    for group in &groups {
        for dupe in &group.duplicates {
            control.wait_if_paused()?;
            processed += 1;
            processed_bytes = processed_bytes.saturating_add(dupe.size);
            let elapsed = started.elapsed().as_secs_f64().max(0.01);
            emit_progress(
                tx,
                ProgressSnapshot {
                    stage: PipelineStage::Deduplicating,
                    processed,
                    total: total_dupes.max(1),
                    current_path: dupe.path.to_string_lossy().into_owned(),
                    bytes_processed: result.total_size_bytes,
                    speed_mb_s: (processed_bytes as f64 / (1024.0 * 1024.0)) / elapsed,
                    moved: 0,
                    dupes_found: total_dupes,
                    live_stats: None,
                },
            );

            if settings.remove_duplicates
                && !settings.copy_instead_of_move
                && !settings.read_only_mode
                && !settings.preview_mode
            {
                match remove_file_safe(&dupe.path, settings.use_recycle_bin) {
                    Ok(()) => {
                        result.duplicates_removed += 1;
                        result.space_saved_bytes =
                            result.space_saved_bytes.saturating_add(dupe.size);
                        doomed_paths.insert(dupe.path.clone());
                        let _ = log_deleted_duplicate(
                            &paths.log_dir,
                            &dupe.path,
                            &group.keep.path,
                            dupe.size,
                            settings.use_recycle_bin,
                        );
                    }
                    Err(err) => {
                        result.errors_count += 1;
                        result
                            .error_files
                            .push(format!("{}: {err}", dupe.path.display()));
                    }
                }
            } else {
                // In safe copy mode, skip copying duplicates into archive while preserving originals!
                doomed_paths.insert(dupe.path.clone());
            }
        }
    }

    if !doomed_paths.is_empty() {
        result
            .scanned_files
            .retain(|f| !doomed_paths.contains(&f.path));
        let (stats, bytes) = summarize_items(&result.scanned_files);
        result.category_stats = stats;
        result.total_files = result.scanned_files.len();
        result.total_size_bytes = bytes;
    }
    Ok(())
}

/// Executes full pipeline across `source_dirs`: Scan -> Dedup -> Move or Safe Copy (+ sidecars + HTML report).
pub fn run_full_sort(
    source_dirs: &[PathBuf],
    dest_dir: &Path,
    settings: &AppSettings,
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
    cached_scan: Option<Vec<FileItem>>,
) -> Result<SortResult, SorterError> {
    if is_system_protected_path(dest_dir)
        || source_dirs
            .iter()
            .any(|src| is_forbidden_sort_nesting(src, dest_dir))
    {
        return Err(SorterError::UnsafeDestination(dest_dir.to_path_buf()));
    }

    let started = Instant::now();
    let mut result = match cached_scan {
        Some(items) if !items.is_empty() => {
            emit_log(
                tx,
                LogLevel::Info,
                format!("Использована готовая опись ({} файлов).", items.len()),
            );
            result_from_scanned(items)
        }
        _ => run_scan(source_dirs, settings, paths, control, tx)?,
    };

    if settings.remove_duplicates {
        dedup_items_inline(&mut result, settings, paths, control, tx)?;
    }

    if !settings.preview_mode && !settings.read_only_mode {
        let required_bytes = (result.total_size_bytes as f64 * 1.2) as u64
            + settings.min_free_space_mb.saturating_mul(1024 * 1024);
        if let Some(avail) =
            available_space_bytes_for(&PathHint(dest_dir.to_string_lossy().into_owned()))
            && avail < required_bytes
        {
            return Err(SorterError::InsufficientSpace {
                required_mb: required_bytes as f64 / (1024.0 * 1024.0),
                available_mb: avail as f64 / (1024.0 * 1024.0),
            });
        }
    }

    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Sorting));
    if settings.copy_instead_of_move {
        emit_log(
            tx,
            LogLevel::Info,
            "Включён режим «Безопасное копирование»: исходные файлы останутся нетронутыми.",
        );
    }

    let session_id = format!("sess_{}", Local::now().format("%Y%m%d_%H%M%S"));
    result.session_id = Some(session_id.clone());
    result.destination_path = Some(dest_dir.to_path_buf());

    // Identify standalone camera sidecars (.moi, .thm, .xmp) whose main media file is in the scan
    // so they are transferred cleanly together with their parent media file.
    let media_stems: HashSet<(PathBuf, String)> = result
        .scanned_files
        .iter()
        .filter(|f| {
            f.category.is_media() && !matches!(f.extension.as_str(), "moi" | "thm" | "xmp")
        })
        .filter_map(|f| {
            let parent = f.path.parent()?.to_path_buf();
            let stem = f.path.file_stem()?.to_str()?.to_ascii_lowercase();
            Some((parent, stem))
        })
        .collect();

    let total = result.scanned_files.len();
    let reserved = Mutex::new(HashSet::<PathBuf>::new());
    let moved_history = Mutex::new(Vec::<(PathBuf, PathBuf)>::new());
    let created_dirs = Mutex::new(HashSet::<PathBuf>::new());
    let original_map = Mutex::new(Vec::<(String, String)>::new());
    let mut moved_bytes = 0_u64;

    for (idx, item) in result.scanned_files.iter().enumerate() {
        control.wait_if_paused()?;
        moved_bytes = moved_bytes.saturating_add(item.size);
        let elapsed = started.elapsed().as_secs_f64().max(0.01);
        emit_progress(
            tx,
            ProgressSnapshot {
                stage: PipelineStage::Sorting,
                processed: idx + 1,
                total: total.max(1),
                current_path: item.path.to_string_lossy().into_owned(),
                bytes_processed: result.total_size_bytes,
                speed_mb_s: (moved_bytes as f64 / (1024.0 * 1024.0)) / elapsed,
                moved: result.files_moved + result.files_overwritten,
                dupes_found: result.duplicates_found,
                live_stats: None,
            },
        );

        if item.path.starts_with(dest_dir) {
            result.files_skipped += 1;
            continue;
        }

        // Skip standalone sidecar if its parent media file is handled in this batch
        if matches!(item.extension.as_str(), "moi" | "thm" | "xmp")
            && let (Some(parent), Some(stem)) = (
                item.path.parent(),
                item.path.file_stem().and_then(|s| s.to_str()),
            )
            && media_stems.contains(&(parent.to_path_buf(), stem.to_ascii_lowercase()))
        {
            continue;
        }

        if settings.skip_locked_files
            && !settings.preview_mode
            && !settings.read_only_mode
            && is_file_locked(&item.path)
        {
            result.files_skipped += 1;
            emit_log(
                tx,
                LogLevel::Warning,
                format!("Пропущен занятый файл: {}", item.path.display()),
            );
            continue;
        }

        let desired = compute_target_path(item, dest_dir, settings);
        let desired = if settings.auto_shorten_long_paths {
            shorten_target_path(&desired, settings.max_path_length)
        } else {
            desired
        };

        let resolved = {
            let mut guard = reserved
                .lock()
                .map_err(|_| SorterError::InvalidPath("reserved lock poisoned".to_owned()))?;
            resolve_conflict(&desired, settings.conflict_strategy, &mut guard)?
        };

        let Some(target) = resolved else {
            result.files_skipped += 1;
            continue;
        };

        if settings.preview_mode || settings.read_only_mode {
            result.files_moved += 1;
            continue;
        }

        if settings.backup_before_processing && !settings.copy_instead_of_move {
            let backup_root = if settings.backup_folder.trim().is_empty() {
                dest_dir.join("_BACKUP")
            } else {
                PathBuf::from(settings.backup_folder.trim())
            };
            let _ = copy_with_buffer(&item.path, &backup_root.join(&item.name), settings.io_buffer_size_kb);
        }

        if let Some(parent) = target.parent() {
            let mut dirs = created_dirs
                .lock()
                .map_err(|_| SorterError::InvalidPath("dirs lock poisoned".to_owned()))?;
            if !parent.exists() && dirs.insert(parent.to_path_buf()) {
                result.folders_created += 1;
            }
        }

        let overwrite =
            matches!(settings.conflict_strategy, ConflictStrategy::Overwrite) && target.exists();
        let transfer_res = if settings.copy_instead_of_move {
            copy_with_buffer(&item.path, &target, settings.io_buffer_size_kb)
        } else {
            move_file_safe(&item.path, &target, overwrite, settings.io_buffer_size_kb)
        };

        match transfer_res {
            Ok(()) => {
                if overwrite {
                    result.files_overwritten += 1;
                } else {
                    result.files_moved += 1;
                }
                if item.category.is_media() {
                    transfer_camera_sidecars(
                        &item.path,
                        &target,
                        settings.copy_instead_of_move,
                        settings.io_buffer_size_kb,
                    );
                }
                if !settings.copy_instead_of_move {
                    let _ = append_journal_record(
                        &paths.log_dir,
                        &JournalRecord {
                            timestamp: Local::now().to_rfc3339(),
                            session_id: session_id.clone(),
                            op: "move".to_owned(),
                            src: Some(item.path.to_string_lossy().into_owned()),
                            dst: Some(target.to_string_lossy().into_owned()),
                        },
                    );
                    if let Ok(mut hist) = moved_history.lock() {
                        hist.push((item.path.clone(), target.clone()));
                    }
                }
                if settings.save_original_locations
                    && let Ok(mut orig) = original_map.lock()
                {
                    orig.push((
                        item.path.to_string_lossy().into_owned(),
                        target.to_string_lossy().into_owned(),
                    ));
                }
            }
            Err(err) => {
                result.errors_count += 1;
                result
                    .error_files
                    .push(format!("{}: {err}", item.path.display()));
                emit_log(
                    tx,
                    LogLevel::Error,
                    format!("Сбой переноса {}: {err}", item.path.display()),
                );
                if settings.rollback_on_error && !settings.copy_instead_of_move {
                    if let Ok(hist) = moved_history.lock() {
                        for (src, dst) in hist.iter().rev() {
                            let _ = move_file_safe(dst, src, false, settings.io_buffer_size_kb);
                        }
                    }
                    result.rolled_back = true;
                    emit_log(tx, LogLevel::Warning, "Выполнен автоматический откат сессии.");
                    break;
                }
            }
        }
    }

    if settings.save_original_locations
        && !settings.preview_mode
        && !settings.read_only_mode
        && let Ok(orig) = original_map.lock()
        && !orig.is_empty()
    {
        let _ = write_original_locations(dest_dir, settings, &orig);
    }

    if settings.remove_empty_dirs
        && !settings.copy_instead_of_move
        && !settings.preview_mode
        && !settings.read_only_mode
        && !result.rolled_back
    {
        let mut cleaned = 0_usize;
        for src in source_dirs {
            if src.is_dir() {
                cleaned += remove_empty_subdirectories(src);
            }
        }
        if cleaned > 0 {
            emit_log(
                tx,
                LogLevel::Info,
                format!("Очищено пустых подпапок в складах: {cleaned}"),
            );
        }
    }

    result.duration_seconds = started.elapsed().as_secs_f64().max(0.001);
    result.average_speed_mb_per_sec =
        (result.total_size_bytes as f64 / (1024.0 * 1024.0)) / result.duration_seconds;

    if !settings.preview_mode
        && !settings.read_only_mode
        && !result.rolled_back
        && let Ok(chronicle) = write_archive_chronicle_html(dest_dir, &result)
    {
        emit_log(
            tx,
            LogLevel::Info,
            format!("Создана «Летопись архива»: {}", chronicle.display()),
        );
    }

    emit_log(
        tx,
        LogLevel::Success,
        format!(
            "Рейс завершён: уложено {}, пропущено {}, сбоев {} ({:.2} с)",
            result.files_moved, result.files_skipped, result.errors_count, result.duration_seconds
        ),
    );
    Ok(result)
}

/// Transfers sibling camera sidecars (`.MOI`, `.THM`, `.XMP`) alongside the main media file.
pub fn transfer_camera_sidecars(src_media: &Path, dst_media: &Path, copy_mode: bool, buffer_kb: usize) {
    let Some(dst_parent) = dst_media.parent() else {
        return;
    };
    let Some(dst_stem) = dst_media.file_stem().and_then(|s| s.to_str()) else {
        return;
    };
    for ext in ["MOI", "moi", "THM", "thm", "XMP", "xmp"] {
        let sidecar_src = src_media.with_extension(ext);
        if sidecar_src.is_file() {
            let sidecar_dst = dst_parent.join(format!("{dst_stem}.{ext}"));
            let _ = if copy_mode {
                copy_with_buffer(&sidecar_src, &sidecar_dst, buffer_kb)
            } else {
                move_file_safe(&sidecar_src, &sidecar_dst, false, buffer_kb)
            };
        }
    }
}

/// Reverses the most recent non-undone sort session from `file_operations.jsonl`.
pub fn run_undo(
    paths: &RuntimePaths,
    control: &PipelineControl,
    tx: &mpsc::Sender<PipelineEvent>,
) -> Result<SortResult, SorterError> {
    let _ = tx.send(PipelineEvent::StageChanged(PipelineStage::Undoing));
    let (session_id, moves) = read_last_undoable_session(&paths.log_dir)?;
    let total = moves.len();
    let mut result = SortResult {
        total_files: total,
        rolled_back: true,
        session_id: Some(session_id.clone()),
        ..SortResult::default()
    };

    for (idx, (src, dst)) in moves.into_iter().rev().enumerate() {
        control.wait_if_paused()?;
        emit_progress(
            tx,
            ProgressSnapshot {
                stage: PipelineStage::Undoing,
                processed: idx + 1,
                total: total.max(1),
                current_path: dst.to_string_lossy().into_owned(),
                bytes_processed: 0,
                speed_mb_s: 0.0,
                moved: result.files_moved,
                dupes_found: 0,
                live_stats: None,
            },
        );
        if !dst.exists() {
            result.files_skipped += 1;
            continue;
        }
        match move_file_safe(&dst, &src, false, 128) {
            Ok(()) => result.files_moved += 1,
            Err(err) => {
                result.errors_count += 1;
                result
                    .error_files
                    .push(format!("{}: {err}", dst.display()));
            }
        }
    }

    let _ = append_journal_record(
        &paths.log_dir,
        &JournalRecord {
            timestamp: Local::now().to_rfc3339(),
            session_id,
            op: "undo".to_owned(),
            src: None,
            dst: None,
        },
    );

    emit_log(
        tx,
        LogLevel::Success,
        format!("Реверс выполнен: возвращено {} файлов.", result.files_moved),
    );
    Ok(result)
}

/// Computes destination path matching Version 1's `MediaProcessor` & `GenericProcessor`.
#[must_use]
pub fn compute_target_path(item: &FileItem, dest_root: &Path, settings: &AppSettings) -> PathBuf {
    let cat_dir = dest_root.join(item.category.as_str());
    let safe_name = sanitize_filename(&item.name);

    if item.category.is_media() {
        let now_year = Local::now().year();
        if let Some(dt) = item.date_taken
            && dt.year() >= 1990
            && dt.year() <= now_year + 1
        {
            let year_dir = cat_dir.join(format!("{:04}", dt.year()));
            let month_dir =
                year_dir.join(format!("{:02}_{}", dt.month(), genitive_month(dt.month())));
            let day_dir = month_dir.join(format!("{:02}", dt.day()));
            let file_name = if settings.rename_media {
                let ext = if item.extension.is_empty() {
                    String::new()
                } else {
                    format!(".{}", item.extension)
                };
                format!("{}{ext}", dt.format("%Y_%m_%d-%H_%M_%S"))
            } else {
                safe_name
            };
            return day_dir.join(file_name);
        }
        return cat_dir
            .join(format!("{now_year:04}"))
            .join("📅 Проверить дату")
            .join(safe_name);
    }

    if item.category == CategoryId::Other && settings.group_unknown_by_extension {
        let bucket = if item.extension.is_empty() {
            "Без_расширения".to_owned()
        } else {
            item.extension.to_ascii_uppercase()
        };
        return cat_dir.join("По_расширению").join(bucket).join(safe_name);
    }

    let mut target = cat_dir;
    if !item.subcategory.is_empty() {
        target = target.join(&item.subcategory);
    }
    if settings.keep_subfolders
        && let Some(rel) = &item.relative_parent
        && !rel.as_os_str().is_empty()
    {
        target = target.join(rel);
    }
    target.join(safe_name)
}

fn summarize_items(items: &[FileItem]) -> (CategoryStatsMap, u64) {
    let mut stats: CategoryStatsMap = BTreeMap::new();
    let mut total_size = 0_u64;
    for item in items {
        total_size = total_size.saturating_add(item.size);
        let entry = stats.entry(item.category).or_insert((0, 0));
        entry.0 += 1;
        entry.1 = entry.1.saturating_add(item.size);
    }
    (stats, total_size)
}

fn result_from_scanned(items: Vec<FileItem>) -> SortResult {
    let (stats, total_size) = summarize_items(&items);
    SortResult {
        total_files: items.len(),
        total_size_bytes: total_size,
        category_stats: stats,
        scanned_files: items,
        ..SortResult::default()
    }
}

struct RawScannedFile {
    source_root: PathBuf,
    path: PathBuf,
    size: u64,
    modified: DateTime<Local>,
    created: DateTime<Local>,
    mtime_secs: f64,
}

fn build_file_item(
    raw: RawScannedFile,
    category: CategoryId,
    subcategory: String,
    date_taken: Option<DateTime<Local>>,
) -> FileItem {
    let name = raw
        .path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("file")
        .to_owned();
    let extension = Categorizer::extract_extension(&name);
    let relative_parent = raw
        .path
        .parent()
        .and_then(|p| p.strip_prefix(&raw.source_root).ok())
        .filter(|p| !p.as_os_str().is_empty())
        .map(Path::to_path_buf);

    FileItem {
        path: raw.path,
        name,
        size: raw.size,
        extension,
        modified_time: raw.modified,
        created_time: raw.created,
        relative_parent,
        is_hidden: false,
        is_system: false,
        category,
        subcategory,
        date_taken,
        error: None,
    }
}

fn is_skipped_path(source_root: &Path, path: &Path, skip_system: bool) -> bool {
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if SKIP_FILES.contains(&name.as_str()) {
        return true;
    }
    if skip_system && name.starts_with('.') {
        return true;
    }
    if let Ok(rel) = path.strip_prefix(source_root) {
        for comp in rel.components() {
            let s = comp.as_os_str().to_string_lossy().to_ascii_lowercase();
            if SKIP_DIRS.contains(&s.as_str()) {
                return true;
            }
            if skip_system && s.starts_with('.') {
                return true;
            }
        }
    }
    false
}

fn write_original_locations(
    dest_dir: &Path,
    settings: &AppSettings,
    pairs: &[(String, String)],
) -> Result<(), SorterError> {
    std::fs::create_dir_all(dest_dir).map_err(|e| SorterError::io(dest_dir, e))?;
    match settings.original_location_format {
        crate::domain::entities::OriginalLocationFormat::JSON => {
            let path = dest_dir.join("_original_locations.json");
            let json = serde_json::to_string_pretty(pairs)?;
            std::fs::write(&path, json).map_err(|e| SorterError::io(&path, e))?;
        }
        crate::domain::entities::OriginalLocationFormat::CSV => {
            let path = dest_dir.join("_original_locations.csv");
            let mut out = String::from("source,destination\n");
            for (src, dst) in pairs {
                out.push_str(&format!(
                    "\"{}\",\"{}\"\n",
                    src.replace('"', "\"\""),
                    dst.replace('"', "\"\"")
                ));
            }
            std::fs::write(&path, out).map_err(|e| SorterError::io(&path, e))?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    fn test_paths(root: &Path) -> RuntimePaths {
        RuntimePaths {
            cache_dir: root.join("cache"),
            log_dir: root.join("logs"),
            settings_path: root.join("settings.json"),
            presets_dir: root.join("presets"),
            window_state_path: root.join("window_state.json"),
        }
    }

    #[test]
    fn sort_and_undo_roundtrip_works() {
        let root = TempDir::new().expect("tempdir");
        let src = root.path().join("src");
        let dst = root.path().join("dst");
        std::fs::create_dir_all(&src).expect("mkdir src");
        std::fs::create_dir_all(&dst).expect("mkdir dst");

        let f1 = src.join("report.pdf");
        let f2 = src.join("main.rs");
        std::fs::write(&f1, b"%PDF-1.4 sample").expect("write f1");
        std::fs::write(&f2, b"fn main() {}").expect("write f2");

        let settings = AppSettings {
            remove_duplicates: false,
            save_original_locations: false,
            ..AppSettings::default()
        };

        let paths = test_paths(root.path());
        let control = PipelineControl::default();
        let (tx, _rx) = mpsc::channel();

        let sort_res = run_full_sort(
            &[src],
            &dst,
            &settings,
            &paths,
            &control,
            &tx,
            None,
        )
        .expect("sort");
        assert_eq!(sort_res.files_moved, 2);
        assert!(!f1.exists());
        assert!(!f2.exists());
        assert!(dst.join("Документы").join("PDF").join("report.pdf").exists());
        assert!(dst.join("Код").join("Исходный код").join("main.rs").exists());
        assert!(dst.join("_Летопись_архива.html").exists());

        let undo_res = run_undo(&paths, &control, &tx).expect("undo");
        assert_eq!(undo_res.files_moved, 2);
        assert!(f1.exists());
        assert!(f2.exists());
    }

    #[test]
    fn rejects_nested_destination_inside_source() {
        let root = TempDir::new().expect("tempdir");
        let src = root.path().join("warehouse");
        let nested = src.join("sorted");
        std::fs::create_dir_all(&nested).expect("mkdir");
        assert!(is_forbidden_sort_nesting(&src, &src));
        assert!(is_forbidden_sort_nesting(&src, &nested));
        assert!(!is_forbidden_sort_nesting(&src, &root.path().join("other")));
    }

    #[test]
    fn early_pruning_skips_node_modules_and_git_dirs() {
        let root = TempDir::new().expect("tempdir");
        let src = root.path().join("project");
        let nm = src.join("node_modules").join("pkg");
        let git = src.join(".git").join("objects");
        std::fs::create_dir_all(&nm).expect("mkdir nm");
        std::fs::create_dir_all(&git).expect("mkdir git");
        std::fs::write(src.join("notes.txt"), b"hello").expect("write notes");
        std::fs::write(nm.join("index.js"), b"module.exports = 1").expect("write nm");
        std::fs::write(git.join("blob"), b"gitdata").expect("write git");

        let settings = AppSettings {
            enable_cache: false,
            ..AppSettings::default()
        };
        let (tx, _rx) = mpsc::channel();
        let res = run_scan(
            &[src],
            &settings,
            &test_paths(root.path()),
            &PipelineControl::default(),
            &tx,
        )
        .expect("scan");
        assert_eq!(res.total_files, 1);
        assert_eq!(res.scanned_files[0].name, "notes.txt");
    }

    #[test]
    fn copy_instead_of_move_preserves_sources() {
        let root = TempDir::new().expect("tempdir");
        let src = root.path().join("src");
        let dst = root.path().join("dst");
        std::fs::create_dir_all(&src).expect("mkdir");
        let f = src.join("keep_me.txt");
        std::fs::write(&f, b"important family text").expect("write");

        let settings = AppSettings {
            copy_instead_of_move: true,
            remove_duplicates: false,
            save_original_locations: false,
            ..AppSettings::default()
        };
        let (tx, _rx) = mpsc::channel();
        let res = run_full_sort(
            &[src],
            &dst,
            &settings,
            &test_paths(root.path()),
            &PipelineControl::default(),
            &tx,
            None,
        )
        .expect("copy sort");
        assert_eq!(res.files_moved, 1);
        assert!(f.exists());
        assert!(dst.join("Документы").join("Текстовые документы").join("keep_me.txt").exists());
    }

    #[test]
    fn scans_and_deduplicates_across_multiple_sources() {
        let root = TempDir::new().expect("tempdir");
        let s1 = root.path().join("disk_c");
        let s2 = root.path().join("disk_d");
        std::fs::create_dir_all(&s1).expect("mkdir s1");
        std::fs::create_dir_all(&s2).expect("mkdir s2");
        std::fs::write(s1.join("doc_orig.txt"), b"identical-cross-drive-data").expect("w1");
        std::fs::write(s2.join("doc_orig (1).txt"), b"identical-cross-drive-data").expect("w2");

        let settings = AppSettings {
            enable_cache: false,
            ..AppSettings::default()
        };
        let (tx, _rx) = mpsc::channel();
        let res = run_find_duplicates(
            &[s1, s2],
            &settings,
            &test_paths(root.path()),
            &PipelineControl::default(),
            &tx,
            None,
        )
        .expect("find dupes");
        assert_eq!(res.total_files, 2);
        assert_eq!(res.duplicates_found, 1);
        assert_eq!(res.pending_duplicates.len(), 1);
    }

    #[test]
    fn transfers_moi_sidecar_alongside_mod_video() {
        let root = TempDir::new().expect("tempdir");
        let src = root.path().join("cam");
        let dst = root.path().join("archive");
        std::fs::create_dir_all(&src).expect("mkdir");
        let mod_file = src.join("MOV001.MOD");
        let moi_file = src.join("MOV001.MOI");
        // MPEG-2 Program Stream header so detector classifies .MOD as video
        std::fs::write(&mod_file, [0x00, 0x00, 0x01, 0xBA, 0x21, 0x00, 0x01, 0x00]).expect("mod");
        let mut moi = [0_u8; 16];
        let yr = 2009_u16.to_be_bytes();
        moi[6] = yr[0];
        moi[7] = yr[1];
        moi[8] = 6;
        moi[9] = 15;
        moi[10] = 11;
        moi[11] = 22;
        std::fs::write(&moi_file, moi).expect("moi");

        let settings = AppSettings {
            remove_duplicates: false,
            save_original_locations: false,
            rename_media: false,
            enable_cache: false,
            ..AppSettings::default()
        };
        let (tx, _rx) = mpsc::channel();
        run_full_sort(
            &[src],
            &dst,
            &settings,
            &test_paths(root.path()),
            &PipelineControl::default(),
            &tx,
            None,
        )
        .expect("sort cam");

        let target_dir = dst
            .join("Фото и Видео")
            .join("2009")
            .join("06_Июня")
            .join("15");
        assert!(target_dir.join("MOV001.MOD").exists());
        assert!(target_dir.join("MOV001.MOI").exists());
    }
}
