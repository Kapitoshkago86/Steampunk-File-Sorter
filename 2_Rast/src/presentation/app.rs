use crate::application::pipeline::{
    PipelineControl, PipelineEvent, PipelineOperation, PipelineOperationKind, RuntimePaths,
    spawn_pipeline,
};
use crate::domain::entities::{
    AppSettings, CategoryId, HardwareInfo, LampState, LocomotiveState, LogEntry, LogLevel,
    PipelineStage, SortResult,
};
use crate::infrastructure::fs_ops::is_forbidden_sort_nesting;
use crate::infrastructure::hardware::{HardwareMonitor, apply_hardware_auto_tuning};
use crate::infrastructure::inspector::{InspectionReport, export_doubtful_files, spawn_quality_inspection};
use crate::infrastructure::settings::{
    WindowState, load_settings, play_sound_notification, save_settings_atomic, save_window_state,
};
use crate::infrastructure::watcher::AutopilotWatcher;
use crate::presentation::theme::{
    C, brass_panel, configure_steampunk_style, draw_chassis_background, draw_copper_divider,
    format_bytes,
};
use crate::presentation::widgets::dialogs::{
    DialogAction, DialogContext, DialogsState, ModalConfirmKind, SteamModal, export_logs,
};
use crate::presentation::widgets::gears::{GearSpec, draw_gear};
use crate::presentation::widgets::gnome::GnomeAssistant;
use crate::presentation::widgets::lamps::draw_edison_lamp;
use crate::presentation::widgets::locomotive::LocomotiveBar;
use crate::presentation::widgets::manometer::draw_manometer;
use crate::presentation::widgets::nixie::draw_nixie_display;
use crate::presentation::widgets::panels::{
    LogFilters, draw_category_row, draw_disks_list, draw_log_panel, draw_metrics_grid,
    draw_optimizer_tips,
};
use crate::presentation::widgets::progress::{
    draw_status_plaque, draw_steam_progress_bar, draw_ticker_tape,
};
use crate::presentation::widgets::smoke::SmokeManifold;
use crate::presentation::widgets::steam_button::{SteamStyle, steam_button};
use chrono::Local;
use eframe::egui::{self, CornerRadius, FontId, Pos2, Stroke, Vec2};
use std::path::PathBuf;
use std::sync::mpsc;
use std::time::{Duration, Instant};

/// Main eframe application implementing the 1:1 Steampunk Analytical Engine UI (`2 Rast`).
pub struct SteampunkSorterApp {
    source_path: String,
    extra_sources: Vec<String>,
    dest_path: String,
    cached_scan_source: Option<String>,
    settings: AppSettings,
    paths: RuntimePaths,

    hw_monitor: HardwareMonitor,
    hw: HardwareInfo,
    last_hw_poll: Instant,

    stage: PipelineStage,
    current_file_path: String,
    scan_progress: f32,
    dedup_progress: f32,
    sort_progress: f32,
    scan_sublabel: String,
    dedup_sublabel: String,
    sort_sublabel: String,

    result: SortResult,
    logs: Vec<LogEntry>,
    log_filters: LogFilters,
    selected_category: Option<CategoryId>,
    drive_picker_open: bool,

    control: PipelineControl,
    worker_rx: Option<mpsc::Receiver<PipelineEvent>>,
    autopilot: Option<AutopilotWatcher>,
    inspection_rx: Option<mpsc::Receiver<InspectionReport>>,
    op_started_at: Option<Instant>,
    eta_seconds: Option<u64>,

    smoke: SmokeManifold,
    locomotive: LocomotiveBar,
    gnome: GnomeAssistant,
    dialogs: DialogsState,

    last_frame_time: Instant,
    last_saved_window: (f32, f32),
}

impl SteampunkSorterApp {
    /// Initializes hardware telemetry, loads settings, and applies steampunk visuals.
    #[must_use]
    pub fn new(
        cc: &eframe::CreationContext<'_>,
        base_dir: PathBuf,
        initial_source: Option<String>,
    ) -> Self {
        configure_steampunk_style(&cc.egui_ctx);

        let paths = RuntimePaths {
            cache_dir: base_dir.join("cache"),
            log_dir: base_dir.join("logs"),
            settings_path: base_dir.join("config").join("settings.json"),
            presets_dir: base_dir.join("config").join("presets"),
            window_state_path: base_dir.join("config").join("window_state.json"),
        };

        let mut settings = load_settings(&paths.settings_path);
        let mut hw_monitor = HardwareMonitor::new();
        let hw = hw_monitor.refresh_full();
        apply_hardware_auto_tuning(&mut settings, &hw);

        let initial_logs = vec![
            LogEntry {
                timestamp: Local::now(),
                level: LogLevel::Info,
                message: format!(
                    "Паровая машина 2 Rast запущена: {} ({} логич. потоков, {:.1} ГБ RAM)",
                    hw.cpu_brand, hw.logical_cores, hw.ram_total_gb
                ),
            },
            LogEntry {
                timestamp: Local::now(),
                level: LogLevel::Success,
                message: "Укажите «Склад отправления» и «Архив назначения» для начала работы."
                    .to_owned(),
            },
        ];

        Self {
            source_path: initial_source.unwrap_or_default(),
            extra_sources: Vec::new(),
            dest_path: String::new(),
            cached_scan_source: None,
            settings,
            paths,
            hw_monitor,
            hw,
            last_hw_poll: Instant::now(),
            stage: PipelineStage::Idle,
            current_file_path: String::new(),
            scan_progress: 0.0,
            dedup_progress: 0.0,
            sort_progress: 0.0,
            scan_sublabel: String::new(),
            dedup_sublabel: String::new(),
            sort_sublabel: String::new(),
            result: SortResult::default(),
            logs: initial_logs,
            log_filters: LogFilters::default(),
            selected_category: None,
            drive_picker_open: false,
            control: PipelineControl::default(),
            worker_rx: None,
            autopilot: None,
            inspection_rx: None,
            op_started_at: None,
            eta_seconds: None,
            smoke: SmokeManifold::default(),
            locomotive: LocomotiveBar::default(),
            gnome: GnomeAssistant::default(),
            dialogs: DialogsState::default(),
            last_frame_time: Instant::now(),
            last_saved_window: (1440.0, 920.0),
        }
    }

    fn is_busy(&self) -> bool {
        self.worker_rx.is_some()
    }

    fn all_sources(&self) -> Vec<PathBuf> {
        let mut out = Vec::new();
        if !self.source_path.trim().is_empty() {
            out.push(PathBuf::from(self.source_path.trim()));
        }
        for s in &self.extra_sources {
            if !s.trim().is_empty() {
                out.push(PathBuf::from(s.trim()));
            }
        }
        out
    }

    fn sources_cache_key(&self) -> String {
        let mut parts = vec![self.source_path.trim().to_owned()];
        parts.extend(self.extra_sources.iter().map(|s| s.trim().to_owned()));
        parts.join("|")
    }

    fn has_forbidden_nesting(&self) -> bool {
        let d = self.dest_path.trim();
        if d.is_empty() {
            return false;
        }
        let dst = PathBuf::from(d);
        self.all_sources()
            .iter()
            .any(|src| is_forbidden_sort_nesting(src, &dst))
    }

    fn push_log(&mut self, level: LogLevel, message: impl Into<String>) {
        self.logs.push(LogEntry {
            timestamp: Local::now(),
            level,
            message: message.into(),
        });
        if self.logs.len() > 2000 {
            let drain_count = self.logs.len() - 2000;
            self.logs.drain(0..drain_count);
        }
    }

    fn start_operation(&mut self, op: PipelineOperation) {
        if self.is_busy() {
            return;
        }
        let sources = self.all_sources();
        let is_undo_or_delete = matches!(
            op,
            PipelineOperation::Undo | PipelineOperation::DeleteDuplicates(_)
        );

        if !is_undo_or_delete && !sources.iter().any(|p| p.is_dir()) {
            self.push_log(
                LogLevel::Warning,
                "Укажите существующую папку «Склад отправления».",
            );
            return;
        }

        if matches!(op, PipelineOperation::Sort) {
            if self.dest_path.trim().is_empty()
                && let Some(first) = sources.first()
                && let Some(parent) = first.parent()
            {
                let auto_dst =
                    parent.join(format!("Sorted_{}", Local::now().format("%Y%m%d_%H%M")));
                self.dest_path = auto_dst.to_string_lossy().into_owned();
                self.push_log(
                    LogLevel::Info,
                    format!("Автоматически выбран архив назначения: {}", self.dest_path),
                );
            }
            if self.has_forbidden_nesting() {
                self.dialogs.modal = Some(SteamModal {
                    title: "Опасный путь назначения".to_owned(),
                    body: "Архив назначения не может совпадать со складом отправления или находиться внутри него."
                        .to_owned(),
                    is_error: true,
                    confirm_action: None,
                });
                return;
            }
        }

        let dst = PathBuf::from(self.dest_path.trim());
        let cache_key = self.sources_cache_key();
        let reusable_scan = if !matches!(op, PipelineOperation::Scan)
            && !is_undo_or_delete
            && self.cached_scan_source.as_deref() == Some(cache_key.as_str())
            && !self.result.scanned_files.is_empty()
        {
            Some(self.result.scanned_files.clone())
        } else {
            None
        };

        if matches!(op, PipelineOperation::Scan) {
            self.scan_progress = 0.0;
            self.dedup_progress = 0.0;
            self.sort_progress = 0.0;
            self.scan_sublabel.clear();
            self.dedup_sublabel.clear();
            self.sort_sublabel.clear();
        } else if !is_undo_or_delete {
            if reusable_scan.is_none() {
                self.scan_progress = 0.0;
                self.scan_sublabel.clear();
            } else {
                self.scan_progress = 1.0;
            }
            self.dedup_progress = 0.0;
            self.sort_progress = 0.0;
            self.dedup_sublabel.clear();
            self.sort_sublabel.clear();
        }
        self.eta_seconds = None;

        self.op_started_at = Some(Instant::now());
        self.worker_rx = Some(spawn_pipeline(
            op,
            sources,
            dst,
            self.settings.clone(),
            self.paths.clone(),
            self.control.clone(),
            reusable_scan,
        ));
    }

    fn poll_autopilot_and_inspector(&mut self) {
        let pending_logs: Vec<(LogLevel, String)> = if let Some(watcher) = &self.autopilot {
            watcher.rx.try_iter().collect()
        } else {
            Vec::new()
        };
        for (lvl, msg) in pending_logs {
            self.push_log(lvl, msg);
        }
        if let Some(rx) = self.inspection_rx.take() {
            match rx.try_recv() {
                Ok(report) => {
                    self.push_log(
                        LogLevel::Success,
                        format!(
                            "Инспекция качества завершена: похожих групп {}, битых файлов {}.",
                            report.similar_groups.len(),
                            report.broken_files.len()
                        ),
                    );
                    self.dialogs.inspection_busy = false;
                    self.dialogs.inspection_report = Some(report);
                }
                Err(mpsc::TryRecvError::Empty) => {
                    self.inspection_rx = Some(rx);
                }
                Err(mpsc::TryRecvError::Disconnected) => {
                    self.dialogs.inspection_busy = false;
                }
            }
        }
    }

    fn toggle_autopilot(&mut self) {
        if let Some(existing) = self.autopilot.take() {
            let dir = existing.watch_dir.clone();
            existing.stop();
            self.push_log(
                LogLevel::Info,
                format!("Автопилот остановлен для папки: {}", dir.display()),
            );
            return;
        }

        let src = PathBuf::from(self.source_path.trim());
        if !src.is_dir() {
            self.push_log(
                LogLevel::Warning,
                "Для запуска Автопилота укажите существующий «Склад отправления».",
            );
            return;
        }
        if self.dest_path.trim().is_empty()
            && let Some(parent) = src.parent()
        {
            let auto_dst = parent.join(format!("Sorted_{}", Local::now().format("%Y%m%d_%H%M")));
            self.dest_path = auto_dst.to_string_lossy().into_owned();
        }
        if self.has_forbidden_nesting() {
            self.push_log(
                LogLevel::Error,
                "Автопилот отклонён: папка назначения не может находиться внутри источника.",
            );
            return;
        }
        let dst = PathBuf::from(self.dest_path.trim());
        match AutopilotWatcher::start(src.clone(), dst.clone(), self.settings.clone(), self.paths.clone()) {
            Ok(w) => {
                self.autopilot = Some(w);
                self.push_log(
                    LogLevel::Success,
                    format!(
                        "Автопилот запущен: слежение за {} → {}",
                        src.display(),
                        dst.display()
                    ),
                );
            }
            Err(err) => {
                self.push_log(LogLevel::Error, err);
            }
        }
    }

    fn poll_worker(&mut self) {
        let Some(rx) = self.worker_rx.take() else {
            return;
        };
        let mut finished = false;

        while let Ok(event) = rx.try_recv() {
            match event {
                PipelineEvent::StageChanged(st) => {
                    self.stage = st;
                }
                PipelineEvent::Progress(snap) => {
                    self.current_file_path = snap.current_path;
                    let frac = (snap.processed as f32 / snap.total.max(1) as f32).clamp(0.0, 1.0);
                    let info = format!("{} / {} · {:.1} МБ/с", snap.processed, snap.total, snap.speed_mb_s);

                    // Live telemetry updates for Nixie counters and category bars
                    self.result.average_speed_mb_per_sec = snap.speed_mb_s;
                    if snap.bytes_processed > 0 {
                        self.result.total_size_bytes = snap.bytes_processed;
                    }
                    if snap.dupes_found > 0 {
                        self.result.duplicates_found = snap.dupes_found;
                    }
                    if snap.moved > 0 {
                        self.result.files_moved = snap.moved;
                    }
                    if let Some(stats) = snap.live_stats {
                        self.result.total_files = stats.values().map(|(c, _)| *c).sum();
                        self.result.category_stats = stats;
                    }

                    match snap.stage {
                        PipelineStage::Scanning => {
                            self.scan_progress = frac;
                            self.scan_sublabel = info;
                        }
                        PipelineStage::Deduplicating => {
                            self.dedup_progress = frac;
                            self.dedup_sublabel = info;
                        }
                        PipelineStage::Sorting | PipelineStage::Undoing => {
                            self.sort_progress = frac;
                            self.sort_sublabel = info;
                        }
                        _ => {}
                    }
                    if let Some(started) = self.op_started_at
                        && snap.processed > 2
                        && snap.total > snap.processed
                    {
                        let elapsed = started.elapsed().as_secs_f64();
                        let rate = snap.processed as f64 / elapsed.max(0.05);
                        self.eta_seconds =
                            Some(((snap.total - snap.processed) as f64 / rate.max(0.01)) as u64);
                    }
                }
                PipelineEvent::Log { level, message } => {
                    self.push_log(level, message);
                }
                PipelineEvent::Finished { operation, result } => {
                    finished = true;
                    self.op_started_at = None;
                    self.eta_seconds = None;
                    match result {
                        Ok(res) => {
                            if res.cancelled {
                                self.stage = PipelineStage::Cancelled;
                                self.push_log(LogLevel::Warning, "Операция остановлена стоп-краном.");
                                if self.settings.sound_notifications {
                                    play_sound_notification(true);
                                }
                            } else {
                                self.stage = PipelineStage::Completed;
                                match operation {
                                    PipelineOperationKind::Scan => {
                                        self.scan_progress = 1.0;
                                        self.cached_scan_source = Some(self.sources_cache_key());
                                    }
                                    PipelineOperationKind::FindDuplicates => {
                                        self.scan_progress = 1.0;
                                        self.dedup_progress = 1.0;
                                        self.cached_scan_source = Some(self.sources_cache_key());
                                        if res.pending_duplicates.is_empty() {
                                            self.dialogs.modal = Some(SteamModal {
                                                title: "Двойников не обнаружено".to_owned(),
                                                body: "100% побайтовых копий среди описанных файлов не найдено."
                                                    .to_owned(),
                                                is_error: false,
                                                confirm_action: None,
                                            });
                                        } else {
                                            self.dialogs.modal = Some(SteamModal {
                                                title: "Подтверждение удаления 100% копий".to_owned(),
                                                body: format!(
                                                    "Найдено стопроцентных побайтовых копий: {} (объём {}).\nОригиналы (с самой ранней датой) будут сохранены.\nУдалить найденные копии в Корзину?",
                                                    res.pending_duplicates.len(),
                                                    format_bytes(res.duplicates_size_bytes)
                                                ),
                                                is_error: false,
                                                confirm_action: Some(
                                                    ModalConfirmKind::ConfirmDeleteDuplicates,
                                                ),
                                            });
                                        }
                                    }
                                    PipelineOperationKind::DeleteDuplicates => {
                                        self.dedup_progress = 1.0;
                                        self.cached_scan_source = None;
                                        self.result.duplicates_removed = res.duplicates_removed;
                                        self.result.space_saved_bytes = res.space_saved_bytes;
                                        self.result.pending_duplicates.clear();
                                        self.dialogs.modal = Some(SteamModal {
                                            title: "Копии удалены".to_owned(),
                                            body: format!(
                                                "Удалено 100% копий: {} (освобождено {}).\nОшибок: {}",
                                                res.duplicates_removed,
                                                format_bytes(res.space_saved_bytes),
                                                res.errors_count
                                            ),
                                            is_error: res.errors_count > 0,
                                            confirm_action: None,
                                        });
                                        if self.settings.sound_notifications {
                                            play_sound_notification(res.errors_count > 0);
                                        }
                                        continue;
                                    }
                                    PipelineOperationKind::Sort => {
                                        self.scan_progress = 1.0;
                                        if self.settings.remove_duplicates {
                                            self.dedup_progress = 1.0;
                                        }
                                        self.sort_progress = 1.0;
                                        self.cached_scan_source = None;
                                        self.dialogs.modal = Some(SteamModal {
                                            title: "Рейс сортировки завершён".to_owned(),
                                            body: format!(
                                                "Уложено в отсеки: {}\nПропущено: {}\nУдалено двойников: {} (сбережено {})\nСбоев: {}\nВремя: {:.2} с",
                                                res.files_moved,
                                                res.files_skipped,
                                                res.duplicates_removed,
                                                format_bytes(res.space_saved_bytes),
                                                res.errors_count,
                                                res.duration_seconds
                                            ),
                                            is_error: res.errors_count > 0,
                                            confirm_action: None,
                                        });
                                    }
                                    PipelineOperationKind::Undo => {
                                        self.sort_progress = 1.0;
                                        self.cached_scan_source = None;
                                        self.dialogs.modal = Some(SteamModal {
                                            title: "Реверс · Откат завершён".to_owned(),
                                            body: format!(
                                                "Возвращено файлов: {}\nПропущено: {}\nСбоев: {}",
                                                res.files_moved, res.files_skipped, res.errors_count
                                            ),
                                            is_error: res.errors_count > 0,
                                            confirm_action: None,
                                        });
                                    }
                                }
                                if self.settings.sound_notifications {
                                    play_sound_notification(res.errors_count > 0);
                                }
                                self.result = *res;
                            }
                        }
                        Err(err) => {
                            self.stage = PipelineStage::Failed;
                            self.push_log(LogLevel::Error, format!("Аварийный сбой: {err}"));
                            if self.settings.sound_notifications {
                                play_sound_notification(true);
                            }
                            self.dialogs.modal = Some(SteamModal {
                                title: "Аварийная остановка".to_owned(),
                                body: err,
                                is_error: true,
                                confirm_action: None,
                            });
                        }
                    }
                }
            }
        }

        if !finished {
            self.worker_rx = Some(rx);
        }
    }

    fn handle_hotkeys(&mut self, ctx: &egui::Context) {
        if ctx.wants_keyboard_input() {
            return;
        }
        ctx.input(|i| {
            if i.key_pressed(egui::Key::F1) {
                self.dialogs.show_about = true;
            }
            if i.key_pressed(egui::Key::F5) {
                self.hw = self.hw_monitor.refresh_full();
                self.push_log(LogLevel::Info, "Телеметрия оборудования обновлена (F5).");
            }
            if i.key_pressed(egui::Key::Escape) && self.is_busy() {
                self.control.cancel();
            }
            if i.modifiers.ctrl
                && i.key_pressed(egui::Key::O)
                && let Some(p) = rfd::FileDialog::new().pick_folder()
            {
                self.source_path = p.to_string_lossy().into_owned();
                self.cached_scan_source = None;
            }
            if i.modifiers.ctrl && i.key_pressed(egui::Key::E) {
                self.dialogs
                    .open_expert_mode(&self.settings, &self.paths.presets_dir);
            }
            if i.modifiers.ctrl && i.key_pressed(egui::Key::L) {
                self.dialogs.show_event_log = true;
            }
            if i.modifiers.ctrl && i.key_pressed(egui::Key::S) && !self.is_busy() {
                self.trigger_sort_with_warning();
            }
            if i.modifiers.ctrl && i.key_pressed(egui::Key::Z) && !self.is_busy() {
                self.request_undo_confirmation();
            }
        });

        let dropped: Vec<PathBuf> = ctx.input(|i| {
            i.raw
                .dropped_files
                .iter()
                .filter_map(|f| f.path.clone())
                .collect()
        });
        if let Some(first) = dropped.first() {
            let folder = if first.is_dir() {
                first.clone()
            } else {
                first
                    .parent()
                    .map(PathBuf::from)
                    .unwrap_or_else(|| first.clone())
            };
            self.source_path = folder.to_string_lossy().into_owned();
            self.cached_scan_source = None;
            self.push_log(
                LogLevel::Info,
                format!("Загружен склад перетаскиванием: {}", self.source_path),
            );
        }
    }

    fn trigger_sort_with_warning(&mut self) {
        if self.settings.confirm_large_operations
            && self.result.total_files >= self.settings.large_operation_threshold
        {
            self.dialogs.modal = Some(SteamModal {
                title: "Подтверждение крупного рейса".to_owned(),
                body: format!(
                    "В очереди {} файлов (порог {}). Продолжить сортировку?",
                    self.result.total_files, self.settings.large_operation_threshold
                ),
                is_error: false,
                confirm_action: Some(ModalConfirmKind::StartLargeSort),
            });
            return;
        }
        if self.settings.show_backup_warning
            && !self.settings.skip_backup_warning
            && !self.settings.preview_mode
            && !self.settings.read_only_mode
        {
            self.dialogs.show_backup_warning = true;
        } else {
            self.start_operation(PipelineOperation::Sort);
        }
    }

    fn request_undo_confirmation(&mut self) {
        self.dialogs.modal = Some(SteamModal {
            title: "Подтверждение реверса".to_owned(),
            body: "Вернуть все файлы из последней завершённой сессии сортировки на их исходные места?"
                .to_owned(),
            is_error: false,
            confirm_action: Some(ModalConfirmKind::ConfirmUndo),
        });
    }

    fn overall_progress(&self) -> f32 {
        if self.stage == PipelineStage::Completed {
            return 1.0;
        }
        (self.scan_progress * 0.25 + self.dedup_progress * 0.25 + self.sort_progress * 0.50)
            .clamp(0.0, 1.0)
    }

    fn locomotive_state(&self) -> LocomotiveState {
        if self.control.is_cancelled() {
            LocomotiveState::Stopping
        } else if self.control.is_paused() {
            LocomotiveState::Paused
        } else if self.is_busy() {
            LocomotiveState::Running
        } else if self.stage == PipelineStage::Completed {
            LocomotiveState::Complete
        } else {
            LocomotiveState::Cold
        }
    }

    fn lamp_states(&self) -> (LampState, LampState, LampState, LampState) {
        let scan = match self.stage {
            PipelineStage::Scanning => LampState::Active,
            PipelineStage::Deduplicating | PipelineStage::Sorting | PipelineStage::Completed => {
                LampState::Done
            }
            PipelineStage::Failed if self.scan_progress < 1.0 => LampState::Error,
            _ if self.scan_progress >= 1.0 => LampState::Done,
            _ => LampState::Idle,
        };
        let dedup = match self.stage {
            PipelineStage::Deduplicating => LampState::Active,
            PipelineStage::Sorting | PipelineStage::Completed if self.settings.remove_duplicates => {
                LampState::Done
            }
            _ if self.dedup_progress >= 1.0 => LampState::Done,
            _ => LampState::Idle,
        };
        let sort = match self.stage {
            PipelineStage::Sorting | PipelineStage::Undoing => LampState::Active,
            PipelineStage::Completed => LampState::Done,
            PipelineStage::Failed => LampState::Error,
            _ => LampState::Idle,
        };
        let boiler = if self.hw.cpu_usage_percent > 88.0 || self.stage == PipelineStage::Failed {
            LampState::Error
        } else if self.is_busy() {
            LampState::Active
        } else {
            LampState::Done
        };
        (scan, dedup, sort, boiler)
    }

    fn draw_header(&mut self, ui: &mut egui::Ui, time_secs: f64) {
        let width = ui.available_width().max(800.0);
        let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 86.0), egui::Sense::hover());
        let painter = ui.painter();

        painter.rect_filled(rect, CornerRadius::same(4), C::BG_DARK);
        painter.rect_stroke(
            rect,
            CornerRadius::same(4),
            Stroke::new(1.5_f32, C::BR_MID),
            egui::StrokeKind::Inside,
        );

        let speed_mul = if !self.settings.enable_animations {
            0.0
        } else if self.is_busy() {
            2.4
        } else {
            0.55
        };

        let g1 = draw_gear(
            ui,
            Pos2::new(rect.left() + 34.0, rect.center().y),
            GearSpec {
                radius: 26.0,
                teeth: 12,
                speed_rad: 0.7 * speed_mul,
                is_copper: false,
                tooltip: "Мастерская механика (Ctrl+E)",
            },
            time_secs,
            "hdr_gear_l1",
        );
        let g2 = draw_gear(
            ui,
            Pos2::new(rect.left() + 74.0, rect.center().y - 16.0),
            GearSpec {
                radius: 17.0,
                teeth: 9,
                speed_rad: -1.1 * speed_mul,
                is_copper: true,
                tooltip: "Бортовой самописец (Ctrl+L)",
            },
            time_secs,
            "hdr_gear_l2",
        );
        let g3 = draw_gear(
            ui,
            Pos2::new(rect.left() + 76.0, rect.center().y + 18.0),
            GearSpec {
                radius: 13.0,
                teeth: 8,
                speed_rad: 1.4 * speed_mul,
                is_copper: false,
                tooltip: "О машине и горячие клавиши (F1)",
            },
            time_secs,
            "hdr_gear_l3",
        );

        let g4 = draw_gear(
            ui,
            Pos2::new(rect.right() - 34.0, rect.center().y),
            GearSpec {
                radius: 26.0,
                teeth: 12,
                speed_rad: -0.7 * speed_mul,
                is_copper: false,
                tooltip: "Мастерская механика (Ctrl+E)",
            },
            time_secs,
            "hdr_gear_r1",
        );
        let g5 = draw_gear(
            ui,
            Pos2::new(rect.right() - 74.0, rect.center().y - 16.0),
            GearSpec {
                radius: 17.0,
                teeth: 9,
                speed_rad: 1.1 * speed_mul,
                is_copper: true,
                tooltip: "Бортовой самописец (Ctrl+L)",
            },
            time_secs,
            "hdr_gear_r2",
        );
        let g6 = draw_gear(
            ui,
            Pos2::new(rect.right() - 76.0, rect.center().y + 18.0),
            GearSpec {
                radius: 13.0,
                teeth: 8,
                speed_rad: -1.4 * speed_mul,
                is_copper: false,
                tooltip: "О машине и горячие клавиши (F1)",
            },
            time_secs,
            "hdr_gear_r3",
        );

        if g1.clicked() || g4.clicked() {
            self.dialogs
                .open_expert_mode(&self.settings, &self.paths.presets_dir);
        }
        if g2.clicked() || g5.clicked() {
            self.dialogs.show_event_log = true;
        }
        if g3.clicked() || g6.clicked() {
            self.dialogs.show_about = true;
        }

        let inner = rect.shrink2(Vec2::new(102.0, 10.0));
        let mut child = ui.new_child(egui::UiBuilder::new().max_rect(inner));
        child.horizontal_centered(|ui| {
            let active = self.is_busy();
            draw_nixie_display(
                ui,
                "ПЕРФОКАРТ",
                self.result.total_files as u64,
                6,
                time_secs,
                active,
            );
            draw_nixie_display(
                ui,
                "ТОННАЖ · МБ",
                self.result.total_size_bytes / (1024 * 1024),
                5,
                time_secs,
                active,
            );

            let plate_w = (ui.available_width() - 235.0).max(240.0);
            let (plate_rect, _) =
                ui.allocate_exact_size(Vec2::new(plate_w, 60.0), egui::Sense::hover());
            let p = ui.painter();
            p.rect_filled(plate_rect, CornerRadius::same(5), C::BG_PANEL);
            p.rect_stroke(
                plate_rect,
                CornerRadius::same(5),
                Stroke::new(2.0_f32, C::BR_BASE),
                egui::StrokeKind::Inside,
            );
            p.text(
                Pos2::new(plate_rect.center().x, plate_rect.center().y - 10.0),
                egui::Align2::CENTER_CENTER,
                "МЕХАНИЧЕСКИЙ СОРТИРОВЩИК ФАЙЛОВ · 2 RAST",
                FontId::proportional(16.5),
                C::TXT_GOLD,
            );
            p.text(
                Pos2::new(plate_rect.center().x, plate_rect.center().y + 13.0),
                egui::Align2::CENTER_CENTER,
                "ПАРОВАЯ АНАЛИТИЧЕСКАЯ МАШИНА  ·  ОБРАЗЕЦ № 427  ·  v2.0.0-RUST  ·  Яковлев Антон",
                FontId::proportional(9.8),
                C::TXT_CREAM,
            );

            draw_nixie_display(
                ui,
                "ДВОЙНИКИ",
                self.result.duplicates_found as u64,
                5,
                time_secs,
                active,
            );
            draw_nixie_display(
                ui,
                "ТЯГА · КБ/С",
                (self.result.average_speed_mb_per_sec * 1024.0) as u64,
                5,
                time_secs,
                active,
            );
        });
    }

    fn draw_left_panel(&mut self, ui: &mut egui::Ui, time_secs: f64) {
        let busy = self.is_busy();

        brass_panel(ui, Some("СКЛАД ОТПРАВЛЕНИЯ"), |ui| {
            let src_resp = ui.add(
                egui::TextEdit::singleline(&mut self.source_path)
                    .hint_text("Укажите склад или том (напр. D:\\)...")
                    .desired_width(f32::INFINITY),
            );
            if src_resp.changed() {
                self.cached_scan_source = None;
            }
            ui.add_space(4.0);
            ui.horizontal(|ui| {
                if steam_button(
                    ui,
                    "КАРТОТЕКА",
                    SteamStyle::Brass,
                    Vec2::new(84.0, 26.0),
                    !busy,
                )
                .clicked()
                    && let Some(p) = rfd::FileDialog::new().pick_folder()
                {
                    self.source_path = p.to_string_lossy().into_owned();
                    self.cached_scan_source = None;
                }
                if steam_button(ui, "+ СКЛАД", SteamStyle::Teal, Vec2::new(72.0, 26.0), !busy)
                    .on_hover_text("Добавить ещё одну папку/диск для общего разбора и поиска перекрёстных копий")
                    .clicked()
                    && let Some(p) = rfd::FileDialog::new().pick_folder()
                {
                    let s = p.to_string_lossy().into_owned();
                    if s != self.source_path && !self.extra_sources.contains(&s) {
                        self.extra_sources.push(s);
                        self.cached_scan_source = None;
                    }
                }
                if steam_button(ui, "ТОМ", SteamStyle::Dark, Vec2::new(46.0, 26.0), !busy).clicked()
                {
                    self.drive_picker_open = !self.drive_picker_open;
                }
                if steam_button(ui, "✕", SteamStyle::Dark, Vec2::new(28.0, 26.0), !busy).clicked() {
                    self.source_path.clear();
                    self.extra_sources.clear();
                    self.cached_scan_source = None;
                }
            });
            if !self.extra_sources.is_empty() {
                ui.add_space(3.0);
                let mut remove_idx = None;
                for (idx, path_str) in self.extra_sources.iter().enumerate() {
                    ui.horizontal(|ui| {
                        ui.label(
                            egui::RichText::new(format!("+ {path_str}"))
                                .monospace()
                                .size(9.5)
                                .color(C::LED_TEAL),
                        );
                        if !busy && ui.small_button("✕").clicked() {
                            remove_idx = Some(idx);
                        }
                    });
                }
                if let Some(i) = remove_idx {
                    self.extra_sources.remove(i);
                    self.cached_scan_source = None;
                }
            }
            if self.drive_picker_open {
                ui.add_space(4.0);
                ui.horizontal_wrapped(|ui| {
                    for d in &self.hw.disks {
                        let lbl = format!("{} ({:.0} ГБ св.)", d.mount_point, d.free_gb);
                        if ui.small_button(lbl).clicked() {
                            self.source_path = d.mount_point.clone();
                            self.cached_scan_source = None;
                            self.drive_picker_open = false;
                        }
                    }
                });
            }
        });

        ui.add_space(6.0);
        let invalid_nesting = self.has_forbidden_nesting();
        brass_panel(ui, Some("АРХИВ НАЗНАЧЕНИЯ"), |ui| {
            let mut edit = egui::TextEdit::singleline(&mut self.dest_path)
                .hint_text("Укажите отсек приёмки (или авто)...")
                .desired_width(f32::INFINITY);
            if invalid_nesting {
                edit = edit.text_color(C::LED_HOT);
            }
            ui.add(edit);
            if invalid_nesting {
                ui.label(
                    egui::RichText::new("⚠ Нельзя сортировать внутрь исходной папки!")
                        .size(9.5)
                        .color(C::LED_HOT),
                );
            }
            ui.add_space(4.0);
            ui.horizontal(|ui| {
                if steam_button(ui, "ОТСЕК", SteamStyle::Dark, Vec2::new(112.0, 26.0), !busy)
                    .clicked()
                    && let Some(p) = rfd::FileDialog::new().pick_folder()
                {
                    self.dest_path = p.to_string_lossy().into_owned();
                }
                if steam_button(
                    ui,
                    "📂",
                    SteamStyle::Dark,
                    Vec2::new(66.0, 26.0),
                    !self.dest_path.trim().is_empty(),
                )
                .clicked()
                {
                    let _ = std::process::Command::new("explorer")
                        .arg(self.dest_path.trim())
                        .spawn();
                }
                if steam_button(ui, "✕", SteamStyle::Dark, Vec2::new(34.0, 26.0), !busy).clicked() {
                    self.dest_path.clear();
                }
            });
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("ЛАМПЫ ЭДИСОНА"), |ui| {
            let (s_lamp, d_lamp, u_lamp, b_lamp) = self.lamp_states();
            ui.horizontal(|ui| {
                let _ = draw_edison_lamp(ui, "ОПИСЬ", s_lamp, time_secs, "l_scan");
                let _ = draw_edison_lamp(ui, "ОТСЕВ", d_lamp, time_secs, "l_dedup");
                let _ = draw_edison_lamp(ui, "УКЛАД", u_lamp, time_secs, "l_sort");
                if draw_edison_lamp(ui, "КОТЁЛ", b_lamp, time_secs, "l_boiler")
                    .on_hover_text("Нажмите, чтобы открыть «Паспорт машины»")
                    .clicked()
                {
                    self.hw = self.hw_monitor.refresh_full();
                    self.dialogs.show_system_summary = true;
                }
            });
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("ПРИБОРНАЯ ПАЛУБА"), |ui| {
            if steam_button(
                ui,
                "ПАСПОРТ МАШИНЫ",
                SteamStyle::Brass,
                Vec2::new(240.0, 28.0),
                true,
            )
            .clicked()
            {
                self.hw = self.hw_monitor.refresh_full();
                self.dialogs.show_system_summary = true;
            }
            ui.add_space(4.0);
            if steam_button(
                ui,
                "МАСТЕРСКАЯ МЕХАНИКА",
                SteamStyle::Orange,
                Vec2::new(240.0, 28.0),
                true,
            )
            .clicked()
            {
                self.dialogs
                    .open_expert_mode(&self.settings, &self.paths.presets_dir);
            }
            ui.add_space(4.0);
            if steam_button(
                ui,
                "БОРТОВОЙ САМОПИСЕЦ",
                SteamStyle::Teal,
                Vec2::new(240.0, 28.0),
                true,
            )
            .clicked()
            {
                self.dialogs.show_event_log = true;
            }
            ui.add_space(4.0);
            if steam_button(
                ui,
                "ИНСПЕКЦИЯ КАЧЕСТВА",
                SteamStyle::Dark,
                Vec2::new(240.0, 28.0),
                true,
            )
            .clicked()
            {
                self.dialogs.show_quality_inspection = true;
            }
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("ПУЛЬТ МАШИНИСТА"), |ui| {
            if steam_button(
                ui,
                "СНЯТЬ ОПИСЬ",
                SteamStyle::Green,
                Vec2::new(240.0, 30.0),
                !busy,
            )
            .clicked()
            {
                self.start_operation(PipelineOperation::Scan);
            }
            ui.add_space(4.0);
            if steam_button(
                ui,
                "ОТСЕЯТЬ ДВОЙНИКИ",
                SteamStyle::Orange,
                Vec2::new(240.0, 30.0),
                !busy,
            )
            .clicked()
            {
                self.start_operation(PipelineOperation::FindDuplicates);
            }
            ui.add_space(3.0);
            ui.checkbox(
                &mut self.settings.copy_instead_of_move,
                "Безопасное копирование (исходники не трогать)",
            );
            ui.add_space(4.0);
            if steam_button(
                ui,
                "ДАТЬ ПАР · СОРТИРОВКА",
                SteamStyle::Brass,
                Vec2::new(240.0, 34.0),
                !busy && !invalid_nesting,
            )
            .clicked()
            {
                self.trigger_sort_with_warning();
            }
            ui.add_space(5.0);
            ui.horizontal(|ui| {
                let pause_lbl = if self.control.is_paused() {
                    "ПОЛНЫЙ ХОД"
                } else {
                    "МАЛЫЙ ХОД"
                };
                if steam_button(ui, pause_lbl, SteamStyle::Teal, Vec2::new(116.0, 28.0), busy)
                    .clicked()
                {
                    let paused = self.control.toggle_pause();
                    self.stage = if paused {
                        PipelineStage::Paused
                    } else {
                        PipelineStage::Sorting
                    };
                }
                if steam_button(ui, "СТОП-КРАН", SteamStyle::Red, Vec2::new(116.0, 28.0), busy)
                    .clicked()
                {
                    self.control.cancel();
                }
            });
            ui.add_space(4.0);
            ui.horizontal(|ui| {
                if steam_button(
                    ui,
                    "РЕВЕРС · ОТКАТ",
                    SteamStyle::Dark,
                    Vec2::new(116.0, 28.0),
                    !busy,
                )
                .clicked()
                {
                    self.request_undo_confirmation();
                }
                if steam_button(
                    ui,
                    "ОКУЛЯР · ОСМОТР",
                    SteamStyle::Teal,
                    Vec2::new(116.0, 28.0),
                    true,
                )
                .clicked()
                {
                    self.dialogs.show_preview = true;
                }
            });
            ui.add_space(4.0);
            let auto_lbl = if self.autopilot.is_some() {
                "📡 АВТОПИЛОТ: ВКЛ (СТОП)"
            } else {
                "📡 АВТОПИЛОТ (ЗАГРУЗКИ)"
            };
            let auto_style = if self.autopilot.is_some() {
                SteamStyle::Green
            } else {
                SteamStyle::Dark
            };
            if steam_button(ui, auto_lbl, auto_style, Vec2::new(240.0, 28.0), !busy).clicked() {
                self.toggle_autopilot();
            }
        });
    }

    fn draw_center_panel(&mut self, ui: &mut egui::Ui, time_secs: f64) {
        let busy = self.is_busy();

        brass_panel(ui, Some("ТЕЛЕГРАФНАЯ ПЕРФОЛЕНТА"), |ui| {
            draw_ticker_tape(ui, &self.current_file_path, time_secs, busy);
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("ПАРОВОЙ КОНВЕЙЕР"), |ui| {
            ui.horizontal(|ui| {
                ui.label(
                    egui::RichText::new("СОСТОЯНИЕ КЛАПАНА:")
                        .size(10.5)
                        .color(C::TXT_DIM),
                );
                draw_status_plaque(ui, self.stage);
            });
            ui.add_space(6.0);

            ui.horizontal(|ui| {
                ui.vertical(|ui| {
                    ui.set_width((ui.available_width() - 236.0).max(200.0));
                    draw_steam_progress_bar(
                        ui,
                        "ОПИСЬ:",
                        &self.scan_sublabel,
                        self.scan_progress,
                        C::LED_LIME,
                        time_secs,
                        self.stage == PipelineStage::Scanning,
                    );
                    ui.add_space(4.0);
                    draw_steam_progress_bar(
                        ui,
                        "ОТСЕВ:",
                        &self.dedup_sublabel,
                        self.dedup_progress,
                        C::LED_PURPLE,
                        time_secs,
                        self.stage == PipelineStage::Deduplicating,
                    );
                    ui.add_space(4.0);
                    draw_steam_progress_bar(
                        ui,
                        "УКЛАДКА:",
                        &self.sort_sublabel,
                        self.sort_progress,
                        C::BR_BASE,
                        time_secs,
                        matches!(self.stage, PipelineStage::Sorting | PipelineStage::Undoing),
                    );
                });

                let disk_pressure = self
                    .hw
                    .disks
                    .first()
                    .map_or(self.hw.ram_used_percent, |d| d.used_percent);
                if draw_manometer(
                    ui,
                    "ТЯГА",
                    self.hw.cpu_usage_percent,
                    "CPU",
                    C::LED_AMBER,
                    104.0,
                    "man_cpu",
                )
                .on_hover_text("Загрузка CPU — нажмите для «Паспорта машины»")
                .clicked()
                {
                    self.hw = self.hw_monitor.refresh_full();
                    self.dialogs.show_system_summary = true;
                }
                if draw_manometer(
                    ui,
                    "ПАР",
                    disk_pressure,
                    "ТОМ",
                    C::LED_TEAL,
                    104.0,
                    "man_disk",
                )
                .on_hover_text("Заполненность тома — нажмите для «Паспорта машины»")
                .clicked()
                {
                    self.hw = self.hw_monitor.refresh_full();
                    self.dialogs.show_system_summary = true;
                }
            });
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("ВЕДОМОСТЬ МАШИНЫ"), |ui| {
            let eta_text = match self.eta_seconds {
                Some(s) => format!("{:02}:{:02}", s / 60, s % 60),
                None => "--:--".to_owned(),
            };
            draw_metrics_grid(ui, &self.result, &eta_text);
        });

        ui.add_space(6.0);
        brass_panel(ui, Some("БОРТОВОЙ ЖУРНАЛ"), |ui| {
            draw_log_panel(ui, &self.logs, &mut self.log_filters);
            ui.add_space(4.0);
            let auto_lbl = if self.autopilot.is_some() {
                "📡 АВТОПИЛОТ: ВКЛ (СТОП)"
            } else {
                "📡 АВТОПИЛОТ (ЗАГРУЗКИ)"
            };
            let auto_style = if self.autopilot.is_some() {
                SteamStyle::Green
            } else {
                SteamStyle::Dark
            };
            if steam_button(ui, auto_lbl, auto_style, Vec2::new(240.0, 28.0), !busy).clicked() {
                self.toggle_autopilot();
            }
        });
    }

    fn draw_right_panel(&mut self, ui: &mut egui::Ui, time_secs: f64) {
        brass_panel(ui, None, |ui| {
            ui.horizontal(|ui| {
                let speed = if self.settings.enable_animations { 0.8 } else { 0.0 };
                let _ = draw_gear(
                    ui,
                    ui.cursor().min + Vec2::new(14.0, 14.0),
                    GearSpec {
                        radius: 12.0,
                        teeth: 8,
                        speed_rad: speed,
                        is_copper: false,
                        tooltip: "Аналитический регистр",
                    },
                    time_secs,
                    "reg_gear",
                );
                ui.add_space(28.0);
                ui.vertical(|ui| {
                    ui.label(
                        egui::RichText::new("АНАЛИТИЧЕСКИЙ РЕГИСТР")
                            .strong()
                            .size(11.5)
                            .color(C::TXT_GOLD),
                    );
                    ui.label(
                        egui::RichText::new("ИНСПЕКТОР ПАРОВОЙ МАШИНЫ")
                            .size(9.0)
                            .color(C::TXT_DIM),
                    );
                });
            });

            draw_copper_divider(ui);
            ui.label(
                egui::RichText::new("ОПИСЬ ОТСЕКОВ")
                    .strong()
                    .size(11.0)
                    .color(C::TXT_GOLD),
            );
            ui.add_space(3.0);

            for cat in CategoryId::ALL {
                let (count, bytes) = self.result.category_stats.get(&cat).copied().unwrap_or((0, 0));
                let selected = self.selected_category == Some(cat);
                if draw_category_row(ui, cat, count, bytes, self.result.total_files, selected)
                    .clicked()
                {
                    self.selected_category = if selected { None } else { Some(cat) };
                    self.dialogs.preview_filter_cat = Some(cat);
                    self.dialogs.show_preview = true;
                }
                ui.add_space(3.0);
            }

            draw_copper_divider(ui);
            ui.label(
                egui::RichText::new("БУНКЕРЫ ХРАНЕНИЯ")
                    .strong()
                    .size(11.0)
                    .color(C::TXT_GOLD),
            );
            ui.add_space(3.0);
            if let Some(mount) = draw_disks_list(ui, &self.hw) {
                self.source_path = mount;
                self.cached_scan_source = None;
            }

            draw_copper_divider(ui);
            ui.label(
                egui::RichText::new("ЗАМЕТКИ ИНЖЕНЕРА")
                    .strong()
                    .size(11.0)
                    .color(C::TXT_GOLD),
            );
            draw_optimizer_tips(ui, &self.hw, &self.result.category_stats);

            ui.add_space(6.0);
            ui.horizontal(|ui| {
                if steam_button(
                    ui,
                    "СНЯТЬ ПОКАЗАНИЯ",
                    SteamStyle::Dark,
                    Vec2::new(124.0, 26.0),
                    true,
                )
                .clicked()
                {
                    self.hw = self.hw_monitor.refresh_full();
                    self.push_log(LogLevel::Info, "Показания датчиков обновлены.");
                }
                if steam_button(
                    ui,
                    "ПАСПОРТ МАШИНЫ",
                    SteamStyle::Brass,
                    Vec2::new(124.0, 26.0),
                    true,
                )
                .clicked()
                {
                    self.hw = self.hw_monitor.refresh_full();
                    self.dialogs.show_system_summary = true;
                }
            });
        });
    }
}

impl eframe::App for SteampunkSorterApp {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        let now = Instant::now();
        let dt = now.duration_since(self.last_frame_time).as_secs_f32();
        self.last_frame_time = now;

        self.poll_worker();
        self.poll_autopilot_and_inspector();
        self.handle_hotkeys(ctx);

        // Persist window dimensions when resized noticeably
        let screen = ctx.screen_rect();
        if (screen.width() - self.last_saved_window.0).abs() > 24.0
            || (screen.height() - self.last_saved_window.1).abs() > 24.0
        {
            self.last_saved_window = (screen.width(), screen.height());
            let _ = save_window_state(
                &self.paths.window_state_path,
                &WindowState {
                    width: screen.width(),
                    height: screen.height(),
                },
            );
        }

        if self.last_hw_poll.elapsed() >= Duration::from_millis(2500) {
            self.hw = self.hw_monitor.refresh_fast();
            self.last_hw_poll = Instant::now();
        }

        let time_secs = ctx.input(|i| i.time);
        // Event-driven repaint cadence (Zed GPUI style): 30 FPS when working,
        // gentle 20 FPS when hovering with animations on, ~0% CPU (1 Hz clock tick) when idle.
        let pointer_active = ctx.input(|i| i.pointer.has_pointer() && i.focused);
        if self.is_busy() {
            ctx.request_repaint_after(Duration::from_millis(33));
        } else if self.settings.enable_animations && pointer_active {
            ctx.request_repaint_after(Duration::from_millis(50));
        } else {
            ctx.request_repaint_after(Duration::from_millis(1000));
        }

        // Top Header + Copper Smoke Manifold
        egui::TopBottomPanel::top("steampunk_header")
            .frame(egui::Frame::new().fill(C::BG_DEEP).inner_margin(egui::Margin::symmetric(8, 6)))
            .show(ctx, |ui| {
                self.draw_header(ui, time_secs);
                ui.add_space(4.0);
                if self
                    .smoke
                    .show(ui, self.is_busy(), self.settings.enable_animations, dt)
                {
                    self.push_log(
                        LogLevel::Info,
                        format!(
                            "Клапан пара в норме · память процесса 2 Rast: {:.1} МБ · {}",
                            self.hw.process_memory_mb,
                            format_bytes(self.result.total_size_bytes)
                        ),
                    );
                }
            });

        // Bottom Locomotive Track & 7-Segment Clocks
        egui::TopBottomPanel::bottom("steampunk_bottom")
            .frame(egui::Frame::new().fill(C::BG_DEEP).inner_margin(egui::Margin::symmetric(8, 6)))
            .show(ctx, |ui| {
                let progress = self.overall_progress();
                let loco_state = self.locomotive_state();
                self.locomotive.show(
                    ui,
                    progress,
                    loco_state,
                    self.eta_seconds,
                    self.settings.enable_animations,
                    dt,
                );
            });

        // Left Control Deck
        egui::SidePanel::left("steampunk_left")
            .resizable(true)
            .default_width(275.0)
            .width_range(250.0..=350.0)
            .frame(egui::Frame::new().fill(C::BG_DEEP).inner_margin(egui::Margin::symmetric(8, 4)))
            .show(ctx, |ui| {
                egui::ScrollArea::vertical().show(ui, |ui| {
                    self.draw_left_panel(ui, time_secs);
                });
            });

        // Right Analytical Register
        egui::SidePanel::right("steampunk_right")
            .resizable(true)
            .default_width(285.0)
            .width_range(250.0..=345.0)
            .frame(egui::Frame::new().fill(C::BG_DEEP).inner_margin(egui::Margin::symmetric(8, 4)))
            .show(ctx, |ui| {
                egui::ScrollArea::vertical().show(ui, |ui| {
                    self.draw_right_panel(ui, time_secs);
                });
            });

        // Center Conveyor & Telemetry Deck with Victorian chassis grid backdrop
        egui::CentralPanel::default()
            .frame(egui::Frame::new().fill(C::BG_DEEP).inner_margin(egui::Margin::symmetric(6, 4)))
            .show(ctx, |ui| {
                draw_chassis_background(ui.painter(), ui.max_rect());
                self.draw_center_panel(ui, time_secs);
            });

        // Floating Gnome Assistant overlay
        self.gnome.show(ctx, self.stage);

        // Modal Dialogs
        let dest_dir = PathBuf::from(self.dest_path.trim());
        let action = {
            let mut dctx = DialogContext {
                hw: &self.hw,
                settings: &mut self.settings,
                logs: &self.logs,
                scanned_files: &self.result.scanned_files,
                dest_dir: &dest_dir,
                presets_dir: &self.paths.presets_dir,
            };
            self.dialogs.show_all(ctx, &mut dctx)
        };
        match action {
            DialogAction::None => {}
            DialogAction::RefreshHardware => {
                self.hw = self.hw_monitor.refresh_full();
                self.push_log(LogLevel::Info, "Паспорт машины: данные оборудования обновлены.");
            }
            DialogAction::ApplyRecommendedSettings => {
                self.settings.auto_hardware_tuning = true;
                apply_hardware_auto_tuning(&mut self.settings, &self.hw);
                let _ = save_settings_atomic(&self.paths.settings_path, &self.settings);
                self.push_log(
                    LogLevel::Success,
                    format!(
                        "Применены рекомендации: {} потоков, буфер {} КБ.",
                        self.settings.thread_count, self.settings.io_buffer_size_kb
                    ),
                );
            }
            DialogAction::SaveSettings(updated) => {
                self.settings = updated;
                if let Err(err) = save_settings_atomic(&self.paths.settings_path, &self.settings) {
                    self.push_log(LogLevel::Error, format!("Ошибка сохранения настроек: {err}"));
                } else {
                    self.push_log(LogLevel::Success, "Калибровка узлов сохранена.");
                }
            }
            DialogAction::ConfirmStartSort => {
                let _ = save_settings_atomic(&self.paths.settings_path, &self.settings);
                self.start_operation(PipelineOperation::Sort);
            }
            DialogAction::ConfirmDeleteDuplicates => {
                let pending = std::mem::take(&mut self.result.pending_duplicates);
                if !pending.is_empty() {
                    self.start_operation(PipelineOperation::DeleteDuplicates(pending));
                }
            }
            DialogAction::ConfirmUndo => {
                self.start_operation(PipelineOperation::Undo);
            }
            DialogAction::ExportDoubtfulFiles => {
                if let Some(report) = &self.dialogs.inspection_report {
                    let dst = if self.dest_path.trim().is_empty() {
                        PathBuf::from(self.source_path.trim())
                    } else {
                        PathBuf::from(self.dest_path.trim())
                    };
                    if dst.as_os_str().is_empty() {
                        self.push_log(
                            LogLevel::Warning,
                            "Укажите «Архив назначения» для сохранения папки «Сомнительные файлы».",
                        );
                    } else if let Ok(copied) =
                        export_doubtful_files(report, &dst, self.settings.io_buffer_size_kb)
                    {
                        self.push_log(
                            LogLevel::Success,
                            format!(
                                "Скопировано {} спорных файлов в «{}\\Сомнительные файлы».",
                                copied,
                                dst.display()
                            ),
                        );
                    }
                }
            }
            DialogAction::RunQualityInspection => {
                if !self.result.scanned_files.is_empty() && self.inspection_rx.is_none() {
                    self.inspection_rx = Some(spawn_quality_inspection(
                        self.result.scanned_files.clone(),
                        self.settings.thread_count,
                    ));
                    self.push_log(
                        LogLevel::Info,
                        "Запущена инспекция качества (dHash + проверка ZIP/изображений)...",
                    );
                }
            }
            DialogAction::ClearLogs => {
                self.logs.clear();
            }
            DialogAction::ExportLogsCsv => {
                if let Some(p) = export_logs(&self.logs, false) {
                    self.push_log(
                        LogLevel::Success,
                        format!("Журнал экспортирован в CSV: {}", p.display()),
                    );
                }
            }
            DialogAction::ExportLogsHtml => {
                if let Some(p) = export_logs(&self.logs, true) {
                    self.push_log(
                        LogLevel::Success,
                        format!("Журнал экспортирован в HTML: {}", p.display()),
                    );
                }
            }
        }
    }
}
