use crate::application::pipeline::{RuntimePaths, compute_target_path};
use crate::domain::categories::{SKIP_DIRS, SKIP_FILES};
use crate::domain::categorizer::Categorizer;
use crate::domain::entities::{AppSettings, FileItem, LogLevel};
use crate::infrastructure::detector::detect_mime;
use crate::infrastructure::fs_ops::{
    JournalRecord, append_journal_record, is_file_locked, move_file_safe, resolve_conflict,
    shorten_target_path,
};
use crate::infrastructure::metadata::read_media_date;
use chrono::{DateTime, Local};
use notify::{EventKind, RecommendedWatcher, RecursiveMode, Watcher};
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, mpsc};
use std::thread::JoinHandle;
use std::time::{Duration, Instant, SystemTime};

const TEMP_DOWNLOAD_SUFFIXES: &[&str] = &[
    ".crdownload",
    ".part",
    ".tmp",
    ".temp",
    ".opdownload",
    ".download",
    ".!ut",
];

/// Background event-driven folder watcher (`Zed worktree` / `Hazel` style)
/// that sorts newly arrived files after a 2-second stability window.
pub struct AutopilotWatcher {
    stop: Arc<AtomicBool>,
    handle: Option<JoinHandle<()>>,
    pub rx: mpsc::Receiver<(LogLevel, String)>,
    pub watch_dir: PathBuf,
}

impl AutopilotWatcher {
    /// Starts watching `source_dir` and sorting new files into `dest_dir`.
    pub fn start(
        source_dir: PathBuf,
        dest_dir: PathBuf,
        settings: AppSettings,
        paths: RuntimePaths,
    ) -> Result<Self, String> {
        let (log_tx, log_rx) = mpsc::channel();
        let (fs_tx, fs_rx) = mpsc::channel();
        let stop = Arc::new(AtomicBool::new(false));
        let stop_clone = Arc::clone(&stop);

        let mut watcher: RecommendedWatcher = notify::recommended_watcher(move |res| {
            if let Ok(event) = res {
                let _ = fs_tx.send(event);
            }
        })
        .map_err(|e| format!("Не удалось запустить наблюдатель: {e}"))?;

        watcher
            .watch(&source_dir, RecursiveMode::NonRecursive)
            .map_err(|e| format!("Не удалось подписаться на папку: {e}"))?;

        let watch_clone = source_dir.clone();
        let handle = std::thread::spawn(move || {
            // Keep watcher alive inside worker thread
            let _watcher = watcher;
            let categorizer = Categorizer::new(&settings.custom_extension_rules);
            let mut pending: HashMap<PathBuf, (Instant, u64)> = HashMap::new();
            let mut reserved: HashSet<PathBuf> = HashSet::new();
            let session_id = format!("auto_{}", Local::now().format("%Y%m%d_%H%M%S"));

            while !stop_clone.load(Ordering::Relaxed) {
                while let Ok(ev) = fs_rx.try_recv() {
                    if matches!(
                        ev.kind,
                        EventKind::Create(_) | EventKind::Modify(_)
                    ) {
                        for p in ev.paths {
                            if is_eligible_for_autopilot(&watch_clone, &p)
                                && let Ok(meta) = std::fs::metadata(&p)
                                && meta.is_file()
                            {
                                pending.insert(p, (Instant::now(), meta.len()));
                            }
                        }
                    }
                }

                let now = Instant::now();
                let ready: Vec<PathBuf> = pending
                    .iter()
                    .filter(|(p, (seen_at, prev_len))| {
                        now.duration_since(*seen_at) >= Duration::from_secs(2)
                            && std::fs::metadata(p)
                                .map(|m| m.len() == *prev_len)
                                .unwrap_or(false)
                    })
                    .map(|(p, _)| p.clone())
                    .collect();

                for p in ready {
                    pending.remove(&p);
                    if !p.exists() || is_file_locked(&p) {
                        continue;
                    }
                    process_arrived_file(
                        &watch_clone,
                        &dest_dir,
                        &p,
                        &categorizer,
                        &settings,
                        &paths,
                        &session_id,
                        &mut reserved,
                        &log_tx,
                    );
                }

                std::thread::sleep(Duration::from_millis(250));
            }
        });

        Ok(Self {
            stop,
            handle: Some(handle),
            rx: log_rx,
            watch_dir: source_dir,
        })
    }

    /// Stops the background watcher thread cleanly.
    pub fn stop(mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(h) = self.handle.take() {
            let _ = h.join();
        }
    }
}

impl Drop for AutopilotWatcher {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

fn is_eligible_for_autopilot(root: &Path, path: &Path) -> bool {
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if name.is_empty()
        || SKIP_FILES.contains(&name.as_str())
        || SKIP_DIRS.contains(&name.as_str())
        || TEMP_DOWNLOAD_SUFFIXES.iter().any(|s| name.ends_with(s))
    {
        return false;
    }
    path.parent() == Some(root)
}

#[allow(clippy::too_many_arguments)]
fn process_arrived_file(
    source_root: &Path,
    dest_dir: &Path,
    path: &Path,
    categorizer: &Categorizer,
    settings: &AppSettings,
    paths: &RuntimePaths,
    session_id: &str,
    reserved: &mut HashSet<PathBuf>,
    log_tx: &mpsc::Sender<(LogLevel, String)>,
) {
    let Ok(meta) = std::fs::metadata(path) else {
        return;
    };
    let size = meta.len();
    let mod_dt = DateTime::<Local>::from(meta.modified().unwrap_or(SystemTime::UNIX_EPOCH));
    let cre_dt = DateTime::<Local>::from(meta.created().unwrap_or(SystemTime::UNIX_EPOCH));

    let (cat, sub) =
        categorizer.categorize_with(path, settings.deep_signature_detection, detect_mime);
    let date_taken = if cat.is_media() {
        read_media_date(path, settings.preserve_exif, mod_dt, cre_dt)
    } else {
        None
    };

    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("file")
        .to_owned();
    let extension = Categorizer::extract_extension(&name);
    let relative_parent = path
        .parent()
        .and_then(|p| p.strip_prefix(source_root).ok())
        .filter(|p| !p.as_os_str().is_empty())
        .map(Path::to_path_buf);

    let item = FileItem {
        path: path.to_path_buf(),
        name,
        size,
        extension,
        modified_time: mod_dt,
        created_time: cre_dt,
        relative_parent,
        is_hidden: false,
        is_system: false,
        category: cat,
        subcategory: sub,
        date_taken,
        error: None,
    };

    let desired = compute_target_path(&item, dest_dir, settings);
    let desired = if settings.auto_shorten_long_paths {
        shorten_target_path(&desired, settings.max_path_length)
    } else {
        desired
    };

    let Ok(Some(target)) = resolve_conflict(&desired, settings.conflict_strategy, reserved) else {
        return;
    };

    if settings.preview_mode || settings.read_only_mode {
        let _ = log_tx.send((
            LogLevel::Info,
            format!("Автопилот [осмотр]: {} -> {}", item.name, target.display()),
        ));
        return;
    }

    match move_file_safe(path, &target, false, settings.io_buffer_size_kb) {
        Ok(()) => {
            let _ = append_journal_record(
                &paths.log_dir,
                &JournalRecord {
                    timestamp: Local::now().to_rfc3339(),
                    session_id: session_id.to_owned(),
                    op: "move".to_owned(),
                    src: Some(path.to_string_lossy().into_owned()),
                    dst: Some(target.to_string_lossy().into_owned()),
                },
            );
            let _ = log_tx.send((
                LogLevel::Success,
                format!("Автопилот уложил: {} → {}", item.name, cat.as_str()),
            ));
        }
        Err(err) => {
            let _ = log_tx.send((
                LogLevel::Warning,
                format!("Автопилот не смог переместить {}: {err}", item.name),
            ));
        }
    }
}
