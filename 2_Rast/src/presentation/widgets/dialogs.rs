use crate::application::pipeline::compute_target_path;
use crate::domain::entities::{
    AppSettings, CategoryId, ConflictStrategy, FileItem, HardwareInfo, HashAlgorithm, KeepStrategy,
    LogEntry, LogLevel, OriginalLocationFormat,
};
use crate::infrastructure::detector::{detect_mime, list_zip_entries};
use crate::infrastructure::hardware::apply_hardware_auto_tuning;
use crate::infrastructure::inspector::InspectionReport;
use crate::infrastructure::metadata::{read_audio_summary, read_exif_summary};
use crate::infrastructure::settings::{delete_preset, list_presets, load_preset, save_preset};
use crate::infrastructure::windows_shell::{
    install_context_menu, is_context_menu_installed, uninstall_context_menu,
};
use crate::presentation::theme::{C, format_bytes};
use chrono::{Duration, Local};
use eframe::egui::{self, Color32, TextureHandle, Vec2};
use std::path::{Path, PathBuf};

/// Date range presets for `EventLogDialog`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum LogDateRange {
    #[default]
    All,
    Today,
    Yesterday,
    Last7Days,
    Last30Days,
}

impl LogDateRange {
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::All => "Все записи",
            Self::Today => "Сегодня",
            Self::Yesterday => "Вчера",
            Self::Last7Days => "Последние 7 дней",
            Self::Last30Days => "Последние 30 дней",
        }
    }

    #[must_use]
    pub fn matches(self, ts: chrono::DateTime<Local>) -> bool {
        let now = Local::now();
        match self {
            Self::All => true,
            Self::Today => ts.date_naive() == now.date_naive(),
            Self::Yesterday => ts.date_naive() == (now - Duration::days(1)).date_naive(),
            Self::Last7Days => ts >= now - Duration::days(7),
            Self::Last30Days => ts >= now - Duration::days(30),
        }
    }
}

/// Modal alert/confirmation box (`SteamMessageBox`).
#[derive(Debug, Clone)]
pub struct SteamModal {
    pub title: String,
    pub body: String,
    pub is_error: bool,
    pub confirm_action: Option<ModalConfirmKind>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ModalConfirmKind {
    StartLargeSort,
    ConfirmDeleteDuplicates,
    ConfirmUndo,
    ConfirmClearLogs,
}

/// Cached rich preview data for the currently selected file in `PreviewDialog`.
#[derive(Default)]
struct CachedPreview {
    path: Option<PathBuf>,
    texture: Option<TextureHandle>,
    image_dims: Option<(u32, u32)>,
    exif_tags: Vec<(String, String)>,
    zip_entries: Option<(usize, Vec<(String, u64)>)>,
    audio_info: Option<crate::infrastructure::metadata::AudioSummary>,
    mime: Option<String>,
    text_snippet: Option<String>,
}

/// Tracks which steampunk modal/window is currently open.
#[derive(Default)]
pub struct DialogsState {
    pub show_system_summary: bool,
    pub system_tab: usize,

    pub show_expert_mode: bool,
    pub expert_tab: usize,
    pub draft_settings: AppSettings,
    pub preset_name_input: String,
    pub available_presets: Vec<String>,
    pub selected_preset: Option<String>,

    pub show_event_log: bool,
    pub log_search: String,
    pub log_level_filter: Option<LogLevel>,
    pub log_date_range: LogDateRange,

    pub show_preview: bool,
    pub preview_filter_cat: Option<CategoryId>,
    pub selected_preview_idx: Option<usize>,
    cached_preview: CachedPreview,

    pub show_backup_warning: bool,
    pub show_about: bool,
    pub show_quality_inspection: bool,
    pub inspection_busy: bool,
    pub inspection_report: Option<InspectionReport>,
    pub context_menu_installed: bool,
    pub modal: Option<SteamModal>,
}

/// Actions emitted by dialogs back to the main app.
pub enum DialogAction {
    None,
    RefreshHardware,
    ApplyRecommendedSettings,
    SaveSettings(AppSettings),
    ConfirmStartSort,
    ConfirmDeleteDuplicates,
    ConfirmUndo,
    RunQualityInspection,
    ExportDoubtfulFiles,
    ClearLogs,
    ExportLogsCsv,
    ExportLogsHtml,
}

/// Context passed into `DialogsState::show_all` to avoid excessive function arguments.
pub struct DialogContext<'a> {
    pub hw: &'a HardwareInfo,
    pub settings: &'a mut AppSettings,
    pub logs: &'a [LogEntry],
    pub scanned_files: &'a [FileItem],
    pub dest_dir: &'a Path,
    pub presets_dir: &'a Path,
}

impl DialogsState {
    pub fn open_expert_mode(&mut self, settings: &AppSettings, presets_dir: &Path) {
        self.draft_settings = settings.clone();
        self.available_presets = list_presets(presets_dir);
        self.context_menu_installed = is_context_menu_installed();
        self.show_expert_mode = true;
    }

    pub fn show_all(&mut self, ctx: &egui::Context, dctx: &mut DialogContext<'_>) -> DialogAction {
        let mut action = DialogAction::None;

        if self.show_system_summary
            && let Some(a) = self.draw_system_summary(ctx, dctx.hw, dctx.settings)
        {
            action = a;
        }
        if self.show_expert_mode
            && let Some(a) = self.draw_expert_mode(ctx, dctx.hw, dctx.presets_dir)
        {
            action = a;
        }
        if self.show_event_log
            && let Some(a) = self.draw_event_log(ctx, dctx.logs)
        {
            action = a;
        }
        if self.show_preview {
            self.draw_preview_dialog(ctx, dctx.scanned_files, dctx.dest_dir, dctx.settings);
        }
        if self.show_quality_inspection
            && let Some(a) = self.draw_quality_inspection(ctx, dctx.scanned_files)
        {
            action = a;
        }
        if self.show_backup_warning
            && let Some(a) = self.draw_backup_warning(ctx, dctx.settings, dctx.scanned_files)
        {
            action = a;
        }
        if self.show_about {
            self.draw_about_dialog(ctx);
        }
        if let Some(a) = self.draw_steam_modal(ctx) {
            action = a;
        }

        action
    }

    fn draw_system_summary(
        &mut self,
        ctx: &egui::Context,
        hw: &HardwareInfo,
        settings: &AppSettings,
    ) -> Option<DialogAction> {
        let mut open = self.show_system_summary;
        let mut action = None;

        egui::Window::new("⚙ ПАСПОРТ МАШИНЫ — СВОДКА СИСТЕМЫ")
            .open(&mut open)
            .default_size([780.0, 520.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.label(
                    egui::RichText::new("ПАСПОРТ ПАРОВОЙ МАШИНЫ (2 RAST)")
                        .strong()
                        .size(14.0)
                        .color(C::TXT_GOLD),
                );
                ui.add_space(4.0);

                let tabs = [
                    "💻 Конфигурация",
                    "⚙ CPU",
                    "🧠 RAM",
                    "🎮 GPU / Процесс",
                    "💾 Диски",
                    "🌐 Сеть",
                    "⚡ Процессы",
                    "🌡 Температуры",
                    "🔧 Рекомендации",
                ];
                ui.horizontal_wrapped(|ui| {
                    for (idx, title) in tabs.iter().enumerate() {
                        if ui.selectable_label(self.system_tab == idx, *title).clicked() {
                            self.system_tab = idx;
                        }
                    }
                });
                ui.separator();

                egui::ScrollArea::vertical()
                    .max_height(345.0)
                    .show(ui, |ui| match self.system_tab {
                        0 => {
                            kv(ui, "ОС:", &format!("{} {}", hw.os_name, hw.os_version));
                            kv(ui, "Имя узла:", &hw.host_name);
                            kv(ui, "Архитектура:", &hw.cpu_arch);
                            kv(ui, "Процессор:", &hw.cpu_brand);
                            kv(ui, "Оперативная память:", &format!("{:.2} ГБ", hw.ram_total_gb));
                            kv(ui, "Томов обнаружено:", &format!("{}", hw.disks.len()));
                            kv(ui, "Сетевых интерфейсов:", &format!("{}", hw.networks.len()));
                        }
                        1 => {
                            kv(ui, "Модель CPU:", &hw.cpu_brand);
                            kv(ui, "Физических ядер:", &format!("{}", hw.physical_cores));
                            kv(ui, "Логических потоков:", &format!("{}", hw.logical_cores));
                            kv(ui, "Частота:", &format!("{} МГц", hw.cpu_freq_mhz));
                            kv(ui, "Общая тяга (CPU):", &format!("{:.1}%", hw.cpu_usage_percent));
                            ui.add_space(6.0);
                            ui.label(
                                egui::RichText::new("Загрузка по логическим ядрам:")
                                    .strong()
                                    .color(C::TXT_GOLD),
                            );
                            egui::Grid::new("per_core_grid")
                                .num_columns(4)
                                .spacing([12.0, 4.0])
                                .show(ui, |ui| {
                                    for (i, &usage) in hw.per_core_usage.iter().enumerate() {
                                        let col = if usage > 85.0 {
                                            C::LED_HOT
                                        } else if usage > 55.0 {
                                            C::LED_AMBER
                                        } else {
                                            C::LED_GREEN
                                        };
                                        ui.label(
                                            egui::RichText::new(format!("Ядро #{i:02}: {usage:5.1}%"))
                                                .monospace()
                                                .size(10.5)
                                                .color(col),
                                        );
                                        if i % 4 == 3 {
                                            ui.end_row();
                                        }
                                    }
                                });
                        }
                        2 => {
                            kv(ui, "Всего RAM:", &format!("{:.2} ГБ", hw.ram_total_gb));
                            kv(
                                ui,
                                "Занято:",
                                &format!("{:.2} ГБ ({:.1}%)", hw.ram_used_gb, hw.ram_used_percent),
                            );
                            kv(ui, "Доступно:", &format!("{:.2} ГБ", hw.ram_available_gb));
                            kv(ui, "Реком. буфер I/O:", &format!("{} КБ", hw.recommended_buffer_kb));
                        }
                        3 => {
                            kv(ui, "Рендерер UI:", "OpenGL / eframe-glow (аппаратное ускорение)");
                            kv(
                                ui,
                                "Память процесса 2 Rast:",
                                &format!("{:.1} МБ", hw.process_memory_mb),
                            );
                            kv(ui, "Активных потоков:", &format!("{}", settings.thread_count));
                            kv(ui, "Алгоритм хэша:", settings.hash_algorithm.label());
                            kv(
                                ui,
                                "Кэш SQLite:",
                                if settings.enable_cache {
                                    "Включён (WAL)"
                                } else {
                                    "Отключён"
                                },
                            );
                        }
                        4 => {
                            for d in &hw.disks {
                                ui.group(|ui| {
                                    ui.label(
                                        egui::RichText::new(format!(
                                            "{} [{}] — {} ({})",
                                            d.mount_point, d.label, d.disk_kind, d.fs_type
                                        ))
                                        .strong()
                                        .color(C::TXT_GOLD),
                                    );
                                    ui.label(format!(
                                        "Всего: {:.1} ГБ | Занято: {:.1} ГБ ({:.1}%) | Свободно: {:.1} ГБ",
                                        d.total_gb, d.used_gb, d.used_percent, d.free_gb
                                    ));
                                });
                            }
                        }
                        5 => {
                            if hw.networks.is_empty() {
                                ui.label("Нажмите «ОБНОВИТЬ ДАННЫЕ» для опроса сетевых интерфейсов.");
                            } else {
                                egui::Grid::new("net_table")
                                    .num_columns(4)
                                    .striped(true)
                                    .spacing([12.0, 4.0])
                                    .show(ui, |ui| {
                                        ui.strong("Интерфейс");
                                        ui.strong("MAC-адрес");
                                        ui.strong("Принято (МБ)");
                                        ui.strong("Отправлено (МБ)");
                                        ui.end_row();
                                        for n in &hw.networks {
                                            ui.label(&n.name);
                                            ui.label(egui::RichText::new(&n.mac_address).monospace());
                                            ui.label(format!("{:.1}", n.received_mb));
                                            ui.label(format!("{:.1}", n.transmitted_mb));
                                            ui.end_row();
                                        }
                                    });
                            }
                        }
                        6 => {
                            if hw.top_processes.is_empty() {
                                ui.label("Нажмите «ОБНОВИТЬ ДАННЫЕ» для списка процессов.");
                            } else {
                                egui::Grid::new("proc_table")
                                    .num_columns(5)
                                    .striped(true)
                                    .spacing([12.0, 4.0])
                                    .show(ui, |ui| {
                                        ui.strong("PID");
                                        ui.strong("Процесс");
                                        ui.strong("CPU %");
                                        ui.strong("RAM (МБ)");
                                        ui.strong("Статус");
                                        ui.end_row();
                                        for p in &hw.top_processes {
                                            ui.label(egui::RichText::new(p.pid.to_string()).monospace());
                                            ui.label(&p.name);
                                            ui.label(format!("{:.1}%", p.cpu_usage));
                                            ui.label(format!("{:.1}", p.memory_mb));
                                            ui.label(&p.status);
                                            ui.end_row();
                                        }
                                    });
                            }
                        }
                        7 => {
                            if hw.temperatures.is_empty() {
                                ui.label(
                                    egui::RichText::new(
                                        "Датчики температуры не отдаются ОС без прав администратора или драйвера WMI.",
                                    )
                                    .color(C::TXT_DIM),
                                );
                            } else {
                                for t in &hw.temperatures {
                                    let max_str = t
                                        .max_c
                                        .map_or_else(String::new, |m| format!(" (макс. {m:.1}°C)"));
                                    kv(ui, &t.label, &format!("{:.1}°C{max_str}", t.temp_c));
                                }
                            }
                        }
                        _ => {
                            ui.label(
                                egui::RichText::new("Оптимальная калибровка под ваш ПК:")
                                    .strong()
                                    .color(C::TXT_GOLD),
                            );
                            ui.add_space(4.0);
                            kv(ui, "Рекомендуемые потоки:", &format!("{}", hw.recommended_threads));
                            kv(ui, "Рекомендуемый буфер I/O:", &format!("{} КБ", hw.recommended_buffer_kb));
                            kv(ui, "Рекомендуемый хэш:", "xxHash64 (SIMD-ускорение)");
                            kv(ui, "Кэш сканирования:", "SQLite WAL (вкл.)");
                            ui.add_space(8.0);
                            if ui.button("✓ ПРИМЕНИТЬ РЕКОМЕНДАЦИИ В 1 КЛИК").clicked() {
                                action = Some(DialogAction::ApplyRecommendedSettings);
                            }
                        }
                    });

                ui.separator();
                ui.horizontal(|ui| {
                    if ui.button("🔄 ОБНОВИТЬ ДАННЫЕ").clicked() {
                        action = Some(DialogAction::RefreshHardware);
                    }
                    if ui.button("ЗАКРЫТЬ").clicked() {
                        self.show_system_summary = false;
                    }
                });
            });

        self.show_system_summary = open;
        action
    }

    fn draw_expert_mode(
        &mut self,
        ctx: &egui::Context,
        hw: &HardwareInfo,
        presets_dir: &Path,
    ) -> Option<DialogAction> {
        let mut open = self.show_expert_mode;
        let mut action = None;

        egui::Window::new("⚙ ЭКСПЕРТНЫЙ РЕЖИМ — МАСТЕРСКАЯ МЕХАНИКА")
            .open(&mut open)
            .default_size([700.0, 560.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.label(
                    egui::RichText::new("МАСТЕРСКАЯ МЕХАНИКА · КАЛИБРОВКА УЗЛОВ")
                        .strong()
                        .size(13.5)
                        .color(C::TXT_GOLD),
                );

                // Preset profiles bar
                ui.horizontal(|ui| {
                    ui.label("Пресет:");
                    egui::ComboBox::from_id_salt("preset_selector")
                        .selected_text(self.selected_preset.as_deref().unwrap_or("— выберите —"))
                        .show_ui(ui, |ui| {
                            for name in &self.available_presets {
                                ui.selectable_value(
                                    &mut self.selected_preset,
                                    Some(name.clone()),
                                    name,
                                );
                            }
                        });
                    if ui.button("Загрузить").clicked()
                        && let Some(name) = &self.selected_preset
                        && let Ok(loaded) = load_preset(presets_dir, name)
                    {
                        self.draft_settings = loaded;
                    }
                    if ui.button("Удалить").clicked()
                        && let Some(name) = self.selected_preset.take()
                    {
                        let _ = delete_preset(presets_dir, &name);
                        self.available_presets = list_presets(presets_dir);
                    }
                    ui.add(
                        egui::TextEdit::singleline(&mut self.preset_name_input)
                            .hint_text("Имя нового пресета...")
                            .desired_width(135.0),
                    );
                    if ui.button("Сохранить").clicked()
                        && save_preset(presets_dir, &self.preset_name_input, &self.draft_settings)
                            .is_ok()
                    {
                        self.selected_preset = Some(self.preset_name_input.trim().to_owned());
                        self.preset_name_input.clear();
                        self.available_presets = list_presets(presets_dir);
                    }
                });

                ui.horizontal(|ui| {
                    for (idx, name) in ["📋 Основные", "⚡ Производительность", "📷 Медиа и форматы"]
                        .iter()
                        .enumerate()
                    {
                        if ui.selectable_label(self.expert_tab == idx, *name).clicked() {
                            self.expert_tab = idx;
                        }
                    }
                });
                ui.separator();

                {
                    let s = &mut self.draft_settings;
                    egui::ScrollArea::vertical()
                        .max_height(355.0)
                        .show(ui, |ui| match self.expert_tab {
                            0 => {
                                ui.checkbox(&mut s.remove_duplicates, "Удалять найденные дубликаты");
                                ui.checkbox(&mut s.use_recycle_bin, "Удалять дубликаты в Корзину (безопасно)");
                                ui.checkbox(&mut s.protect_unknown_from_dedup, "Не удалять неизвестные файлы при отсеве");
                                ui.checkbox(&mut s.keep_subfolders, "Сохранять структуру подпапок для общих файлов");
                                ui.checkbox(&mut s.copy_instead_of_move, "Безопасное копирование (исходники не трогать)");
                                ui.checkbox(&mut s.remove_empty_dirs, "Удалять пустые подпапки после сортировки (осторожно)");
                                ui.checkbox(&mut s.preview_mode, "Режим осмотра (Dry-run без перемещения)");
                                ui.checkbox(&mut s.read_only_mode, "Строгий режим только чтения");
                                ui.checkbox(&mut s.backup_before_processing, "Резервная копия (_BACKUP) перед сортировкой");
                                ui.checkbox(&mut s.backup_before_duplicate_removal, "Копировать двойники в _BACKUP_DUPES перед удалением");
                                ui.horizontal(|ui| {
                                    ui.label("Папка для бэкапов (пусто = авто):");
                                    ui.text_edit_singleline(&mut s.backup_folder);
                                });
                                ui.checkbox(&mut s.rollback_on_error, "Откатывать всю сессию при ошибке");
                                ui.checkbox(&mut s.save_original_locations, "Сохранять карту исходных путей");
                                ui.checkbox(&mut s.confirm_large_operations, "Подтверждать крупные операции");
                                if s.confirm_large_operations {
                                    ui.horizontal(|ui| {
                                        ui.label("Порог файлов для подтверждения:");
                                        ui.add(
                                            egui::DragValue::new(&mut s.large_operation_threshold)
                                                .range(50..=500_000),
                                        );
                                    });
                                }

                                ui.add_space(6.0);
                                ui.horizontal(|ui| {
                                    ui.label("Стратегия выбора оригинала:");
                                    egui::ComboBox::from_id_salt("keep_strategy")
                                        .selected_text(s.duplicate_keep_strategy.label())
                                        .show_ui(ui, |ui| {
                                            for st in [
                                                KeepStrategy::BestQuality,
                                                KeepStrategy::Newest,
                                                KeepStrategy::Oldest,
                                                KeepStrategy::Largest,
                                                KeepStrategy::First,
                                            ] {
                                                ui.selectable_value(
                                                    &mut s.duplicate_keep_strategy,
                                                    st,
                                                    st.label(),
                                                );
                                            }
                                        });
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Конфликты имён:");
                                    egui::ComboBox::from_id_salt("conflict_strategy")
                                        .selected_text(s.conflict_strategy.label())
                                        .show_ui(ui, |ui| {
                                            for st in [
                                                ConflictStrategy::Suffix,
                                                ConflictStrategy::Overwrite,
                                                ConflictStrategy::Skip,
                                            ] {
                                                ui.selectable_value(
                                                    &mut s.conflict_strategy,
                                                    st,
                                                    st.label(),
                                                );
                                            }
                                        });
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Формат карты путей:");
                                    ui.selectable_value(
                                        &mut s.original_location_format,
                                        OriginalLocationFormat::JSON,
                                        "JSON",
                                    );
                                    ui.selectable_value(
                                        &mut s.original_location_format,
                                        OriginalLocationFormat::CSV,
                                        "CSV",
                                    );
                                });
                            }
                            1 => {
                                ui.checkbox(&mut s.auto_hardware_tuning, "Автокалибровка под железо при старте");
                                ui.horizontal(|ui| {
                                    ui.label("Потоков обработки:");
                                    ui.add(egui::Slider::new(&mut s.thread_count, 1..=32));
                                    rec_badge(ui, &format!("реком. {}", hw.recommended_threads));
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Буфер I/O (КБ):");
                                    ui.add(egui::Slider::new(&mut s.io_buffer_size_kb, 32..=2048));
                                    rec_badge(ui, &format!("реком. {} КБ", hw.recommended_buffer_kb));
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Алгоритм хэширования:");
                                    egui::ComboBox::from_id_salt("hash_algo_combo")
                                        .selected_text(s.hash_algorithm.label())
                                        .show_ui(ui, |ui| {
                                            for algo in [
                                                HashAlgorithm::XxHash64,
                                                HashAlgorithm::Blake3,
                                                HashAlgorithm::Sha256,
                                                HashAlgorithm::Md5,
                                            ] {
                                                ui.selectable_value(
                                                    &mut s.hash_algorithm,
                                                    algo,
                                                    algo.label(),
                                                );
                                            }
                                        });
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Мин. свободное место на диске (МБ):");
                                    ui.add(
                                        egui::DragValue::new(&mut s.min_free_space_mb)
                                            .range(0..=50_000),
                                    );
                                });
                                ui.checkbox(&mut s.enable_cache, "Использовать SQLite WAL кэш сканирования");
                                ui.checkbox(&mut s.skip_locked_files, "Пропускать занятые другими программами файлы");
                                ui.checkbox(&mut s.enable_animations, "Включить анимации паровоза и дыма (60 FPS)");
                                ui.checkbox(&mut s.sound_notifications, "Звуковые оповещения по завершении рейса");
                                ui.checkbox(&mut s.show_backup_warning, "Предупреждение перед запуском сортировки");
                                ui.add_space(6.0);
                                ui.horizontal(|ui| {
                                    ui.label("Контекстное меню Windows (Проводник):");
                                    if self.context_menu_installed {
                                        if ui.button("✕ Удалить пункт").clicked()
                                            && uninstall_context_menu().is_ok()
                                        {
                                            self.context_menu_installed = false;
                                        }
                                    } else if ui.button("➕ Добавить «Разобрать в 2 Rast»").clicked()
                                        && let Ok(exe) = std::env::current_exe()
                                        && install_context_menu(&exe).is_ok()
                                    {
                                        self.context_menu_installed = true;
                                    }
                                });
                            }
                            _ => {
                                ui.checkbox(
                                    &mut s.rename_media,
                                    "Переименовывать медиафайлы по дате (YYYY_MM_DD-HH_MM_SS)",
                                );
                                ui.checkbox(
                                    &mut s.preserve_exif,
                                    "Читать EXIF, MP4/MOV даты и теги аудио",
                                );
                                ui.checkbox(
                                    &mut s.deep_signature_detection,
                                    "Глубокое определение по сигнатурам байтов и ZIP-контейнерам",
                                );
                                ui.checkbox(
                                    &mut s.group_unknown_by_extension,
                                    "Группировать «Прочее» по расширениям",
                                );
                                ui.checkbox(
                                    &mut s.auto_shorten_long_paths,
                                    "Авто-укорачивание длинных путей",
                                );
                                ui.checkbox(
                                    &mut s.skip_system_files,
                                    "Пропускать скрытые/системные файлы",
                                );
                                ui.horizontal(|ui| {
                                    ui.label("Макс. размер файла в МБ (0=без лимита):");
                                    ui.add(
                                        egui::DragValue::new(&mut s.max_file_size_mb)
                                            .range(0..=500_000),
                                    );
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Макс. длина пути:");
                                    ui.add(
                                        egui::DragValue::new(&mut s.max_path_length)
                                            .range(80..=1024),
                                    );
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Макс. глубина скана (0=без лимита):");
                                    ui.add(
                                        egui::DragValue::new(&mut s.max_scan_depth).range(0..=64),
                                    );
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Исключённые расширения:");
                                    ui.text_edit_singleline(&mut s.excluded_extensions);
                                });
                                ui.horizontal(|ui| {
                                    ui.label("Свои правила (.ext=Категория):");
                                    ui.text_edit_singleline(&mut s.custom_extension_rules);
                                });
                            }
                        });
                }

                ui.separator();
                ui.horizontal(|ui| {
                    if ui.button("⚡ Автонастройка под ПК").clicked() {
                        self.draft_settings.auto_hardware_tuning = true;
                        apply_hardware_auto_tuning(&mut self.draft_settings, hw);
                    }
                    if ui.button("↺ Сбросить к заводским").clicked() {
                        self.draft_settings = AppSettings::default();
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui.button("Отмена").clicked() {
                            self.show_expert_mode = false;
                        }
                        if ui.button("✓ Применить").clicked() {
                            action = Some(DialogAction::SaveSettings(self.draft_settings.clone()));
                            self.show_expert_mode = false;
                        }
                    });
                });
            });

        self.show_expert_mode = open;
        action
    }

    fn draw_event_log(&mut self, ctx: &egui::Context, logs: &[LogEntry]) -> Option<DialogAction> {
        let mut open = self.show_event_log;
        let mut action = None;

        egui::Window::new("📜 БОРТОВОЙ САМОПИСЕЦ — ЖУРНАЛ СОБЫТИЙ")
            .open(&mut open)
            .default_size([780.0, 500.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.horizontal_wrapped(|ui| {
                    ui.label("Период:");
                    egui::ComboBox::from_id_salt("log_date_range")
                        .selected_text(self.log_date_range.label())
                        .show_ui(ui, |ui| {
                            for dr in [
                                LogDateRange::All,
                                LogDateRange::Today,
                                LogDateRange::Yesterday,
                                LogDateRange::Last7Days,
                                LogDateRange::Last30Days,
                            ] {
                                ui.selectable_value(&mut self.log_date_range, dr, dr.label());
                            }
                        });
                    ui.label("Поиск:");
                    ui.add(
                        egui::TextEdit::singleline(&mut self.log_search).desired_width(170.0),
                    );
                    ui.selectable_value(&mut self.log_level_filter, None, "Все");
                    ui.selectable_value(&mut self.log_level_filter, Some(LogLevel::Error), "Ошибки");
                    ui.selectable_value(
                        &mut self.log_level_filter,
                        Some(LogLevel::Warning),
                        "Тревоги",
                    );
                    ui.selectable_value(&mut self.log_level_filter, Some(LogLevel::Info), "Инфо");
                    ui.selectable_value(
                        &mut self.log_level_filter,
                        Some(LogLevel::Success),
                        "Завершено",
                    );
                });

                let needle = self.log_search.trim().to_ascii_lowercase();
                let visible: Vec<&LogEntry> = logs
                    .iter()
                    .filter(|e| {
                        if !self.log_date_range.matches(e.timestamp) {
                            return false;
                        }
                        if let Some(lvl) = self.log_level_filter
                            && e.level != lvl
                        {
                            return false;
                        }
                        needle.is_empty() || e.message.to_ascii_lowercase().contains(&needle)
                    })
                    .collect();

                ui.label(
                    egui::RichText::new(format!("Записей: {} / {}", visible.len(), logs.len()))
                        .monospace()
                        .size(10.5)
                        .color(C::TXT_DIM),
                );
                ui.separator();

                egui::ScrollArea::vertical().max_height(320.0).show(ui, |ui| {
                    egui::Grid::new("event_log_table")
                        .num_columns(3)
                        .striped(true)
                        .spacing([12.0, 4.0])
                        .show(ui, |ui| {
                            ui.strong("⏰ Время");
                            ui.strong("📊 Уровень");
                            ui.strong("📝 Сообщение");
                            ui.end_row();

                            for entry in &visible {
                                let col = match entry.level {
                                    LogLevel::Error => C::LED_HOT,
                                    LogLevel::Warning => C::LED_AMBER,
                                    LogLevel::Info => C::TXT_PARCH,
                                    LogLevel::Success => C::LED_GREEN,
                                };
                                ui.label(
                                    egui::RichText::new(
                                        entry.timestamp.format("%Y-%m-%d %H:%M:%S").to_string(),
                                    )
                                    .monospace()
                                    .size(10.5),
                                );
                                ui.label(egui::RichText::new(entry.level.russian_label()).color(col));
                                ui.label(egui::RichText::new(&entry.message).color(col));
                                ui.end_row();
                            }
                        });
                });

                ui.separator();
                ui.horizontal(|ui| {
                    if ui.button("📋 Копировать видимые").clicked() {
                        let text: String = visible
                            .iter()
                            .map(|e| {
                                format!(
                                    "[{}] [{}] {}",
                                    e.timestamp.format("%Y-%m-%d %H:%M:%S"),
                                    e.level.russian_label(),
                                    e.message
                                )
                            })
                            .collect::<Vec<_>>()
                            .join("\n");
                        ctx.copy_text(text);
                    }
                    if ui.button("Экспорт в CSV").clicked() {
                        action = Some(DialogAction::ExportLogsCsv);
                    }
                    if ui.button("Экспорт в HTML").clicked() {
                        action = Some(DialogAction::ExportLogsHtml);
                    }
                    if ui.button("Очистить журнал").clicked() {
                        self.modal = Some(SteamModal {
                            title: "Очистка бортового самописца".to_owned(),
                            body: "Удалить все записи из текущего журнала событий?".to_owned(),
                            is_error: false,
                            confirm_action: Some(ModalConfirmKind::ConfirmClearLogs),
                        });
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui.button("Закрыть").clicked() {
                            self.show_event_log = false;
                        }
                    });
                });
            });

        self.show_event_log = open;
        action
    }

    fn ensure_preview_loaded(&mut self, ctx: &egui::Context, item: &FileItem) {
        if self.cached_preview.path.as_ref() == Some(&item.path) {
            return;
        }
        let mut next = CachedPreview {
            path: Some(item.path.clone()),
            mime: detect_mime(&item.path),
            ..CachedPreview::default()
        };

        // Image thumbnail + EXIF
        if matches!(
            item.extension.as_str(),
            "jpg" | "jpeg" | "png" | "gif" | "bmp" | "webp" | "ico"
        ) {
            if let Ok(img) = image::open(&item.path) {
                next.image_dims = Some((img.width(), img.height()));
                let thumb = img.thumbnail(320, 220);
                let rgba = thumb.to_rgba8();
                let size = [rgba.width() as usize, rgba.height() as usize];
                let color_img = egui::ColorImage::from_rgba_unmultiplied(size, rgba.as_raw());
                next.texture =
                    Some(ctx.load_texture("preview_thumb", color_img, egui::TextureOptions::LINEAR));
            }
            next.exif_tags = read_exif_summary(&item.path);
        }

        // ZIP archive listing
        if matches!(item.extension.as_str(), "zip" | "docx" | "xlsx" | "pptx" | "epub" | "apk" | "jar") {
            next.zip_entries = list_zip_entries(&item.path, 200);
        }

        // Audio tags & properties
        if item.category == CategoryId::Audio {
            next.audio_info = read_audio_summary(&item.path);
        }

        // Text/code snippet
        if item.size <= 128 * 1024
            && next.texture.is_none()
            && next.zip_entries.is_none()
            && let Ok(text) = std::fs::read_to_string(&item.path)
        {
            next.text_snippet = Some(text.chars().take(4000).collect());
        }

        self.cached_preview = next;
    }

    fn draw_preview_dialog(
        &mut self,
        ctx: &egui::Context,
        files: &[FileItem],
        dest_dir: &Path,
        settings: &AppSettings,
    ) {
        let mut open = self.show_preview;
        egui::Window::new("👁 ОКУЛЯР · ОСМОТР ФАЙЛОВ И ПЛАНА УКЛАДКИ")
            .open(&mut open)
            .default_size([840.0, 540.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.horizontal_wrapped(|ui| {
                    ui.selectable_value(&mut self.preview_filter_cat, None, "Все категории");
                    for cat in CategoryId::ALL {
                        ui.selectable_value(&mut self.preview_filter_cat, Some(cat), cat.as_str());
                    }
                });
                ui.separator();

                if files.is_empty() {
                    ui.label(
                        egui::RichText::new(
                            "Сначала выполните «СНЯТЬ ОПИСЬ», чтобы увидеть найденные файлы и план их сортировки.",
                        )
                        .color(C::TXT_DIM),
                    );
                } else {
                    if let Some(idx) = self.selected_preview_idx
                        && let Some(item) = files.get(idx)
                    {
                        self.ensure_preview_loaded(ctx, item);
                    }

                    ui.columns(2, |cols| {
                        egui::ScrollArea::vertical()
                            .max_height(395.0)
                            .show(&mut cols[0], |ui| {
                                for (idx, item) in files.iter().enumerate().take(2000) {
                                    if let Some(cat) = self.preview_filter_cat
                                        && item.category != cat
                                    {
                                        continue;
                                    }
                                    let selected = self.selected_preview_idx == Some(idx);
                                    let label =
                                        format!("{} ({})", item.name, format_bytes(item.size));
                                    if ui.selectable_label(selected, label).clicked() {
                                        self.selected_preview_idx = Some(idx);
                                    }
                                }
                            });

                        egui::ScrollArea::vertical()
                            .max_height(395.0)
                            .show(&mut cols[1], |ui| {
                                if let Some(idx) = self.selected_preview_idx
                                    && let Some(item) = files.get(idx)
                                {
                                    kv(ui, "Имя:", &item.name);
                                    kv(ui, "Категория:", item.category.as_str());
                                    kv(ui, "Подкатегория:", &item.subcategory);
                                    kv(ui, "Размер:", &format_bytes(item.size));
                                    if let Some(mime) = &self.cached_preview.mime {
                                        kv(ui, "Сигнатура MIME:", mime);
                                    }
                                    if let Some(dt) = item.date_taken {
                                        kv(
                                            ui,
                                            "Дата съёмки:",
                                            &dt.format("%Y-%m-%d %H:%M:%S").to_string(),
                                        );
                                    }
                                    if !dest_dir.as_os_str().is_empty() {
                                        let planned = compute_target_path(item, dest_dir, settings);
                                        ui.label(
                                            egui::RichText::new("Планируемый путь укладки:")
                                                .strong()
                                                .color(C::LED_TEAL),
                                        );
                                        ui.label(
                                            egui::RichText::new(
                                                planned.to_string_lossy().as_ref(),
                                            )
                                            .monospace()
                                            .size(10.0)
                                            .color(C::LED_LIME),
                                        );
                                    }

                                    ui.separator();
                                    if let Some(tex) = &self.cached_preview.texture {
                                        if let Some((w, h)) = self.cached_preview.image_dims {
                                            kv(ui, "Разрешение:", &format!("{w}×{h} px"));
                                        }
                                        let sz = tex.size_vec2();
                                        let scale = (300.0 / sz.x.max(1.0)).min(210.0 / sz.y.max(1.0)).min(1.0);
                                        ui.image((tex.id(), Vec2::new(sz.x * scale, sz.y * scale)));
                                    }
                                    if !self.cached_preview.exif_tags.is_empty() {
                                        ui.label(
                                            egui::RichText::new("EXIF-метаданные:")
                                                .strong()
                                                .color(C::TXT_GOLD),
                                        );
                                        for (k, v) in &self.cached_preview.exif_tags {
                                            kv(ui, &format!("{k}:"), v);
                                        }
                                    }
                                    if let Some(audio) = &self.cached_preview.audio_info {
                                        ui.label(
                                            egui::RichText::new("Аудио-параметры:")
                                                .strong()
                                                .color(C::TXT_GOLD),
                                        );
                                        kv(
                                            ui,
                                            "Длительность:",
                                            &format!(
                                                "{}:{:02}",
                                                audio.duration_secs / 60,
                                                audio.duration_secs % 60
                                            ),
                                        );
                                        if let Some(br) = audio.bitrate_kbps {
                                            kv(ui, "Битрейт:", &format!("{br} кбит/с"));
                                        }
                                        if let Some(sr) = audio.sample_rate_hz {
                                            kv(ui, "Частота:", &format!("{sr} Гц"));
                                        }
                                        if let Some(t) = &audio.title {
                                            kv(ui, "Название:", t);
                                        }
                                        if let Some(a) = &audio.artist {
                                            kv(ui, "Исполнитель:", a);
                                        }
                                        if let Some(al) = &audio.album {
                                            kv(ui, "Альбом:", al);
                                        }
                                    }
                                    if let Some((total, entries)) = &self.cached_preview.zip_entries {
                                        ui.label(
                                            egui::RichText::new(format!(
                                                "Содержимое архива ({total} элементов):"
                                            ))
                                            .strong()
                                            .color(C::TXT_GOLD),
                                        );
                                        for (name, sz) in entries.iter().take(60) {
                                            ui.label(
                                                egui::RichText::new(format!(
                                                    "• {name} ({})",
                                                    format_bytes(*sz)
                                                ))
                                                .monospace()
                                                .size(10.0)
                                                .color(C::TXT_PARCH),
                                            );
                                        }
                                    }
                                    if let Some(snippet) = &self.cached_preview.text_snippet {
                                        ui.label(
                                            egui::RichText::new(snippet)
                                                .monospace()
                                                .size(10.5)
                                                .color(C::TXT_PARCH),
                                        );
                                    }
                                } else {
                                    ui.label(
                                        egui::RichText::new("Выберите файл слева для инспекции.")
                                            .color(C::TXT_DIM),
                                    );
                                }
                            });
                    });
                }

                ui.separator();
                if ui.button("ЗАКРЫТЬ").clicked() {
                    self.show_preview = false;
                }
            });
        self.show_preview = open;
    }

    fn draw_backup_warning(
        &mut self,
        ctx: &egui::Context,
        settings: &mut AppSettings,
        files: &[FileItem],
    ) -> Option<DialogAction> {
        let mut open = self.show_backup_warning;
        let mut action = None;

        egui::Window::new("⚠ ВАЖНОЕ ПРЕДУПРЕЖДЕНИЕ")
            .open(&mut open)
            .default_size([460.0, 240.0])
            .collapsible(false)
            .show(ctx, |ui| {
                let total_bytes: u64 = files.iter().map(|f| f.size).sum();
                ui.label(
                    egui::RichText::new(
                        "Вы собираетесь запустить перемещение файлов и удаление дубликатов.",
                    )
                    .strong()
                    .color(C::LED_AMBER),
                );
                ui.add_space(6.0);
                if !files.is_empty() {
                    ui.label(format!(
                        "• Описано файлов: {} ({})",
                        files.len(),
                        format_bytes(total_bytes)
                    ));
                }
                ui.label(format!(
                    "• Удаление дубликатов: {}",
                    if settings.remove_duplicates {
                        "ВКЛ (в Корзину)"
                    } else {
                        "ОТКЛ"
                    }
                ));
                ui.label(
                    "• При необходимости сессию можно отменить кнопкой «РЕВЕРС · ОТКАТ» (Ctrl+Z).",
                );
                ui.add_space(6.0);

                ui.checkbox(
                    &mut settings.skip_backup_warning,
                    "Больше не показывать это предупреждение",
                );
                ui.separator();
                ui.horizontal(|ui| {
                    if ui.button("ОТМЕНА").clicked() {
                        self.show_backup_warning = false;
                    }
                    if ui.button("✓ ПРОДОЛЖИТЬ").clicked() {
                        self.show_backup_warning = false;
                        action = Some(DialogAction::ConfirmStartSort);
                    }
                });
            });

        self.show_backup_warning = open;
        action
    }

    fn draw_quality_inspection(
        &mut self,
        ctx: &egui::Context,
        files: &[FileItem],
    ) -> Option<DialogAction> {
        let mut open = self.show_quality_inspection;
        let mut action = None;

        egui::Window::new("🔍 ИНСПЕКЦИЯ КАЧЕСТВА — ПОХОЖИЕ ФОТО И БИТЫЕ ФАЙЛЫ")
            .open(&mut open)
            .default_size([760.0, 500.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.label(
                    egui::RichText::new(
                        "Безопасный отчёт (только чтение): поиск визуально похожих фото (dHash) и повреждённых изображений/ZIP-архивов.",
                    )
                    .size(11.0)
                    .color(C::TXT_PARCH),
                );
                ui.add_space(4.0);
                ui.horizontal(|ui| {
                    let can_run = !files.is_empty() && !self.inspection_busy;
                    if ui
                        .add_enabled(can_run, egui::Button::new("🔍 ЗАПУСТИТЬ ИНСПЕКЦИЮ"))
                        .clicked()
                    {
                        self.inspection_busy = true;
                        action = Some(DialogAction::RunQualityInspection);
                    }
                    if files.is_empty() {
                        ui.label(
                            egui::RichText::new("Сначала нажмите «СНЯТЬ ОПИСЬ».")
                                .color(C::LED_AMBER),
                        );
                    } else if self.inspection_busy {
                        ui.label(
                            egui::RichText::new("⏳ Идёт анализ изображений и архивов...")
                                .color(C::LED_TEAL),
                        );
                    }
                });
                ui.separator();

                if let Some(report) = &self.inspection_report {
                    ui.label(
                        egui::RichText::new(format!(
                            "Фото: {} | Архивы: {} | Похожих фото: {} | Споры имён: {} | Битых: {}",
                            report.checked_images,
                            report.checked_archives,
                            report.similar_groups.len(),
                            report.same_name_groups.len(),
                            report.broken_files.len()
                        ))
                        .monospace()
                        .size(11.0)
                        .color(C::TXT_GOLD),
                    );
                    if !report.similar_groups.is_empty() || !report.same_name_groups.is_empty() {
                        ui.add_space(4.0);
                        if ui
                            .button("📁 Сложить спорные в папку «Сомнительные файлы»")
                            .clicked()
                        {
                            action = Some(DialogAction::ExportDoubtfulFiles);
                        }
                    }
                    ui.add_space(4.0);

                    egui::ScrollArea::vertical().max_height(315.0).show(ui, |ui| {
                        ui.label(
                            egui::RichText::new("Похожие изображения (перцептивный dHash):")
                                .strong()
                                .color(C::LED_TEAL),
                        );
                        if report.similar_groups.is_empty() {
                            ui.label("Похожих изображений не найдено.");
                        } else {
                            for (idx, g) in report.similar_groups.iter().enumerate() {
                                ui.group(|ui| {
                                    ui.label(
                                        egui::RichText::new(format!(
                                            "Группа #{}: {} ({})",
                                            idx + 1,
                                            g.representative.name,
                                            format_bytes(g.representative.size)
                                        ))
                                        .strong()
                                        .color(C::TXT_GOLD),
                                    );
                                    for (m, dist) in &g.members {
                                        ui.label(
                                            egui::RichText::new(format!(
                                                "  • {} (различие dHash: {dist}/64) — {}",
                                                m.name,
                                                m.path.display()
                                            ))
                                            .size(10.5)
                                            .color(C::TXT_PARCH),
                                        );
                                    }
                                });
                            }
                        }

                        ui.add_space(8.0);
                        ui.label(
                            egui::RichText::new("Одинаковые имена при разном размере/содержимом:")
                                .strong()
                                .color(C::LED_AMBER),
                        );
                        if report.same_name_groups.is_empty() {
                            ui.label("Конфликтов имён не найдено.");
                        } else {
                            for (idx, g) in report.same_name_groups.iter().enumerate().take(60) {
                                ui.group(|ui| {
                                    ui.label(
                                        egui::RichText::new(format!("Имя #{}: {}", idx + 1, g.name))
                                            .strong()
                                            .color(C::TXT_GOLD),
                                    );
                                    for f in &g.files {
                                        ui.label(
                                            egui::RichText::new(format!(
                                                "  • {} — {}",
                                                format_bytes(f.size),
                                                f.path.display()
                                            ))
                                            .size(10.0)
                                            .color(C::TXT_PARCH),
                                        );
                                    }
                                });
                            }
                        }

                        ui.add_space(8.0);
                        ui.label(
                            egui::RichText::new("Повреждённые файлы:")
                                .strong()
                                .color(C::LED_HOT),
                        );
                        if report.broken_files.is_empty() {
                            ui.label("Повреждённых фото и ZIP-архивов не обнаружено.");
                        } else {
                            for b in &report.broken_files {
                                ui.label(
                                    egui::RichText::new(format!(
                                        "✕ {} — {}",
                                        b.path.display(),
                                        b.reason
                                    ))
                                    .size(10.5)
                                    .color(C::LED_HOT),
                                );
                            }
                        }
                    });
                }

                ui.separator();
                if ui.button("ЗАКРЫТЬ").clicked() {
                    self.show_quality_inspection = false;
                }
            });

        self.show_quality_inspection = open;
        action
    }

    fn draw_about_dialog(&mut self, ctx: &egui::Context) {
        let mut open = self.show_about;
        egui::Window::new("⚙ О МАШИНЕ — МЕХАНИЧЕСКИЙ СОРТИРОВЩИК (2 RAST)")
            .open(&mut open)
            .default_size([440.0, 310.0])
            .collapsible(false)
            .show(ctx, |ui| {
                ui.label(
                    egui::RichText::new("МЕХАНИЧЕСКИЙ СОРТИРОВЩИК ФАЙЛОВ · 2 RAST")
                        .strong()
                        .size(14.0)
                        .color(C::TXT_GOLD),
                );
                ui.label("Версия: 2.0.0 (чистый Rust Edition 2024 + egui/eframe)");
                ui.label("Автор: Яковлев Антон | Лицензия: MIT");
                ui.separator();
                ui.label(egui::RichText::new("Горячие клавиши:").strong().color(C::TXT_GOLD));
                ui.label("• Ctrl+O — выбрать склад отправления");
                ui.label("• Ctrl+S — дать пар (запуск сортировки)");
                ui.label("• Esc — стоп-кран (отмена)");
                ui.label("• Ctrl+Z — реверс · откат последнего рейса");
                ui.label("• Ctrl+E — мастерская механика (настройки и пресеты)");
                ui.label("• Ctrl+L — бортовой самописец (журнал)");
                ui.label("• F5 — обновить телеметрию железа");
                ui.label("• F1 — справка о машине");
                ui.separator();
                if ui.button("ЗАКРЫТЬ").clicked() {
                    self.show_about = false;
                }
            });
        self.show_about = open;
    }

    fn draw_steam_modal(&mut self, ctx: &egui::Context) -> Option<DialogAction> {
        let modal = self.modal.clone()?;
        let mut close = false;
        let mut action = None;

        egui::Window::new(format!("⚙ {}", modal.title))
            .collapsible(false)
            .resizable(false)
            .anchor(egui::Align2::CENTER_CENTER, Vec2::ZERO)
            .default_size([440.0, 180.0])
            .show(ctx, |ui| {
                let col = if modal.is_error { C::LED_HOT } else { C::TXT_PARCH };
                ui.label(egui::RichText::new(&modal.body).size(12.0).color(col));
                ui.add_space(10.0);
                ui.separator();
                ui.horizontal(|ui| {
                    if let Some(kind) = modal.confirm_action {
                        if ui.button("ОТМЕНА").clicked() {
                            close = true;
                        }
                        let confirm_lbl = if kind == ModalConfirmKind::ConfirmDeleteDuplicates {
                            "✓ Да, удалить копии"
                        } else {
                            "✓ ПОДТВЕРДИТЬ"
                        };
                        if ui.button(confirm_lbl).clicked() {
                            close = true;
                            action = Some(match kind {
                                ModalConfirmKind::StartLargeSort => DialogAction::ConfirmStartSort,
                                ModalConfirmKind::ConfirmDeleteDuplicates => {
                                    DialogAction::ConfirmDeleteDuplicates
                                }
                                ModalConfirmKind::ConfirmUndo => DialogAction::ConfirmUndo,
                                ModalConfirmKind::ConfirmClearLogs => DialogAction::ClearLogs,
                            });
                        }
                    } else if ui.button("ПРИНЯТО").clicked() {
                        close = true;
                    }
                });
            });

        if close {
            self.modal = None;
        }
        action
    }
}

fn kv(ui: &mut egui::Ui, k: &str, v: &str) {
    ui.horizontal(|ui| {
        ui.label(egui::RichText::new(k).strong().color(C::TXT_CREAM));
        ui.label(
            egui::RichText::new(v)
                .monospace()
                .color(Color32::from_rgb(0xf5, 0xe0, 0x60)),
        );
    });
}

fn rec_badge(ui: &mut egui::Ui, text: &str) {
    ui.label(
        egui::RichText::new(format!("[{text}]"))
            .monospace()
            .size(10.0)
            .color(C::LED_GREEN),
    );
}

/// Exports event logs to a CSV or HTML file chosen by the user.
pub fn export_logs(logs: &[LogEntry], html: bool) -> Option<PathBuf> {
    let ext = if html { "html" } else { "csv" };
    let path = rfd::FileDialog::new()
        .add_filter(ext.to_uppercase(), &[ext])
        .set_file_name(format!("steampunk_log.{ext}"))
        .save_file()?;

    let content = if html {
        let mut s = String::from(
            "<!DOCTYPE html><html><meta charset='utf-8'><body style='background:#150c04;color:#e8c878;font-family:monospace'><h2>Бортовой самописец 2 Rast</h2><table border='1' cellpadding='6'><tr><th>Время</th><th>Уровень</th><th>Сообщение</th></tr>",
        );
        for l in logs {
            s.push_str(&format!(
                "<tr><td>{}</td><td>{}</td><td>{}</td></tr>",
                l.timestamp.format("%Y-%m-%d %H:%M:%S"),
                l.level.russian_label(),
                l.message.replace('<', "&lt;").replace('>', "&gt;")
            ));
        }
        s.push_str("</table></body></html>");
        s
    } else {
        let mut s = String::from("timestamp,level,message\n");
        for l in logs {
            s.push_str(&format!(
                "\"{}\",\"{}\",\"{}\"\n",
                l.timestamp.format("%Y-%m-%d %H:%M:%S"),
                l.level.russian_label(),
                l.message.replace('"', "\"\"")
            ));
        }
        s
    };

    if std::fs::write(&path, content).is_ok() {
        Some(path)
    } else {
        None
    }
}
