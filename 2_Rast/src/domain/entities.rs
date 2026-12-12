use chrono::{DateTime, Local};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::PathBuf;

/// Canonical top-level file categories matching Version 1 folder names and UI aliases.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum CategoryId {
    PhotoVideo,
    Documents,
    Audio,
    Archives,
    Programs,
    Code,
    Other,
}

impl CategoryId {
    /// Ordered list of all 7 categories in the analytical register.
    pub const ALL: [Self; 7] = [
        Self::PhotoVideo,
        Self::Documents,
        Self::Audio,
        Self::Archives,
        Self::Programs,
        Self::Code,
        Self::Other,
    ];

    /// Canonical folder and domain name (matches Version 1 `CATEGORIES` keys).
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::PhotoVideo => "Фото и Видео",
            Self::Documents => "Документы",
            Self::Audio => "Аудио и Музыка",
            Self::Archives => "Архивы",
            Self::Programs => "Программы",
            Self::Code => "Код",
            Self::Other => "Прочее",
        }
    }

    /// Steampunk display name used in the right-hand register (`right_panel.py`).
    #[must_use]
    pub const fn steampunk_label(self) -> &'static str {
        match self {
            Self::PhotoVideo => "Дагеротипы и Кино",
            Self::Documents => "Манускрипты",
            Self::Audio => "Фонограф",
            Self::Archives => "Сундуки",
            Self::Programs => "Механизмы",
            Self::Code => "Чертежи",
            Self::Other => "Разная кладь",
        }
    }

    /// Hex color string matching Version 1 `CATEGORIES`.
    #[must_use]
    pub const fn hex_color(self) -> &'static str {
        match self {
            Self::PhotoVideo => "#ffb830",
            Self::Documents => "#4090e0",
            Self::Audio => "#9040d0",
            Self::Archives => "#f09840",
            Self::Programs => "#80e820",
            Self::Code => "#20c8a0",
            Self::Other => "#907040",
        }
    }

    /// RGB triplet matching `hex_color`.
    #[must_use]
    pub const fn rgb(self) -> (u8, u8, u8) {
        match self {
            Self::PhotoVideo => (0xff, 0xb8, 0x30),
            Self::Documents => (0x40, 0x90, 0xe0),
            Self::Audio => (0x90, 0x40, 0xd0),
            Self::Archives => (0xf0, 0x98, 0x40),
            Self::Programs => (0x80, 0xe8, 0x20),
            Self::Code => (0x20, 0xc8, 0xa0),
            Self::Other => (0x90, 0x70, 0x40),
        }
    }

    /// Whether files in this category use media date-based folder organization.
    #[must_use]
    pub const fn is_media(self) -> bool {
        matches!(self, Self::PhotoVideo)
    }

    /// Parses a category from its canonical Russian name or custom-rule alias.
    #[must_use]
    pub fn from_name(name: &str) -> Option<Self> {
        let trimmed = name.trim();
        Self::ALL
            .into_iter()
            .find(|c| c.as_str().eq_ignore_ascii_case(trimmed))
    }
}

/// Discovered file metadata and classification.
#[derive(Debug, Clone)]
pub struct FileItem {
    pub path: PathBuf,
    pub name: String,
    pub size: u64,
    pub extension: String,
    pub modified_time: DateTime<Local>,
    pub created_time: DateTime<Local>,
    pub relative_parent: Option<PathBuf>,
    pub is_hidden: bool,
    pub is_system: bool,
    pub category: CategoryId,
    pub subcategory: String,
    pub date_taken: Option<DateTime<Local>>,
    pub error: Option<String>,
}

/// Strategy for selecting which duplicate file to keep.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum KeepStrategy {
    #[default]
    BestQuality,
    Newest,
    Oldest,
    Largest,
    First,
}

impl KeepStrategy {
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::BestQuality => "Лучшее качество имени",
            Self::Newest => "Самый новый",
            Self::Oldest => "Самый старый",
            Self::Largest => "Наибольший размер",
            Self::First => "Первый по списку",
        }
    }
}

/// Strategy when a destination file already exists.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum ConflictStrategy {
    #[default]
    Suffix,
    Overwrite,
    Skip,
}

impl ConflictStrategy {
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Suffix => "Добавить суффикс (1)",
            Self::Overwrite => "Перезаписать",
            Self::Skip => "Пропустить",
        }
    }
}

/// Supported hash algorithms for duplicate detection.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum HashAlgorithm {
    #[serde(alias = "xxhash")]
    XxHash64,
    #[default]
    #[serde(alias = "blake3")]
    Blake3,
    #[serde(alias = "sha256")]
    Sha256,
    #[serde(alias = "md5")]
    Md5,
}

impl HashAlgorithm {
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::XxHash64 => "xxHash64 (макс. скорость)",
            Self::Blake3 => "BLAKE3 (SIMD, криптостойкий)",
            Self::Sha256 => "SHA-256 (криптостойкий)",
            Self::Md5 => "MD5 (совместимый)",
        }
    }
}

/// Format for saving `_original_locations`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
pub enum OriginalLocationFormat {
    #[default]
    JSON,
    CSV,
}

/// Complete application settings matching `config/settings.json` from Version 1.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct AppSettings {
    pub remove_duplicates: bool,
    pub rename_media: bool,
    pub preserve_exif: bool,
    pub keep_subfolders: bool,
    pub remove_empty_dirs: bool,
    pub copy_instead_of_move: bool,
    pub preview_mode: bool,
    pub backup_before_processing: bool,
    pub rollback_on_error: bool,
    pub show_backup_warning: bool,
    pub skip_backup_warning: bool,
    pub duplicate_keep_strategy: KeepStrategy,
    pub auto_hardware_tuning: bool,
    pub thread_count: usize,
    pub io_buffer_size_kb: usize,
    pub use_gpu: bool,
    pub hash_algorithm: HashAlgorithm,
    pub max_path_length: usize,
    pub auto_shorten_long_paths: bool,
    pub skip_system_files: bool,
    pub skip_locked_files: bool,
    pub excluded_extensions: String,
    pub max_file_size_mb: u64,
    pub max_scan_depth: usize,
    pub conflict_strategy: ConflictStrategy,
    pub min_free_space_mb: u64,
    pub enable_cache: bool,
    pub use_recycle_bin: bool,
    pub protect_unknown_from_dedup: bool,
    pub group_unknown_by_extension: bool,
    pub deep_signature_detection: bool,
    pub custom_extension_rules: String,
    pub create_system_restore_point: bool,
    pub enable_detailed_logging: bool,
    pub log_max_size_mb: u64,
    pub backup_before_duplicate_removal: bool,
    pub backup_folder: String,
    pub save_original_locations: bool,
    pub original_location_format: OriginalLocationFormat,
    pub log_retention_days: u32,
    pub confirm_large_operations: bool,
    pub large_operation_threshold: usize,
    pub read_only_mode: bool,
    pub enable_animations: bool,
    pub sound_notifications: bool,
    pub minimize_to_tray: bool,
    pub close_to_tray: bool,
    pub scheduler_check_interval_min: u32,
    pub background_priority: bool,
    pub auto_start_with_windows: bool,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            remove_duplicates: true,
            rename_media: true,
            preserve_exif: true,
            keep_subfolders: true,
            remove_empty_dirs: false,
            copy_instead_of_move: false,
            preview_mode: false,
            backup_before_processing: false,
            rollback_on_error: false,
            show_backup_warning: true,
            skip_backup_warning: false,
            duplicate_keep_strategy: KeepStrategy::BestQuality,
            auto_hardware_tuning: true,
            thread_count: 8,
            io_buffer_size_kb: 128,
            use_gpu: false,
            hash_algorithm: HashAlgorithm::Blake3,
            max_path_length: 260,
            auto_shorten_long_paths: true,
            skip_system_files: false,
            skip_locked_files: false,
            excluded_extensions: ".tmp .temp .bak .old .backup".to_owned(),
            max_file_size_mb: 0,
            max_scan_depth: 0,
            conflict_strategy: ConflictStrategy::Suffix,
            min_free_space_mb: 500,
            enable_cache: true,
            use_recycle_bin: true,
            protect_unknown_from_dedup: true,
            group_unknown_by_extension: true,
            deep_signature_detection: true,
            custom_extension_rules: String::new(),
            create_system_restore_point: false,
            enable_detailed_logging: true,
            log_max_size_mb: 100,
            backup_before_duplicate_removal: false,
            backup_folder: String::new(),
            save_original_locations: true,
            original_location_format: OriginalLocationFormat::JSON,
            log_retention_days: 30,
            confirm_large_operations: false,
            large_operation_threshold: 1000,
            read_only_mode: false,
            enable_animations: true,
            sound_notifications: false,
            minimize_to_tray: false,
            close_to_tray: false,
            scheduler_check_interval_min: 5,
            background_priority: true,
            auto_start_with_windows: false,
        }
    }
}

/// Summary statistics for a category `(count, total_bytes)`.
pub type CategoryStatsMap = BTreeMap<CategoryId, (usize, u64)>;

/// A verified 100% byte-identical duplicate queued for explicit user confirmation.
#[derive(Debug, Clone)]
pub struct ConfirmedDuplicate {
    pub keep_path: PathBuf,
    pub dupe_path: PathBuf,
    pub size: u64,
    pub name: String,
}

/// Result returned by scan / deduplicate / sort / undo operations.
#[derive(Debug, Clone, Default)]
pub struct SortResult {
    pub total_files: usize,
    pub total_size_bytes: u64,
    pub duplicates_found: usize,
    pub duplicates_size_bytes: u64,
    pub duplicates_removed: usize,
    pub space_saved_bytes: u64,
    pub folders_created: usize,
    pub files_moved: usize,
    pub files_skipped: usize,
    pub files_overwritten: usize,
    pub errors_count: usize,
    pub error_files: Vec<String>,
    pub duration_seconds: f64,
    pub average_speed_mb_per_sec: f64,
    pub destination_path: Option<PathBuf>,
    pub category_stats: CategoryStatsMap,
    pub scanned_files: Vec<FileItem>,
    pub pending_duplicates: Vec<ConfirmedDuplicate>,
    pub rolled_back: bool,
    pub cancelled: bool,
    pub session_id: Option<String>,
}

/// Live disk telemetry shown in the right panel and System Summary dialog.
#[derive(Debug, Clone)]
pub struct DiskInfo {
    pub mount_point: String,
    pub label: String,
    pub fs_type: String,
    pub disk_kind: String,
    pub total_gb: f64,
    pub used_gb: f64,
    pub free_gb: f64,
    pub used_percent: f32,
    pub is_removable: bool,
}

/// Network interface summary for System Summary dialog.
#[derive(Debug, Clone)]
pub struct NetworkAdapterInfo {
    pub name: String,
    pub mac_address: String,
    pub received_mb: f64,
    pub transmitted_mb: f64,
}

/// Top running OS process entry for System Summary dialog.
#[derive(Debug, Clone)]
pub struct ProcessInfo {
    pub pid: u32,
    pub name: String,
    pub cpu_usage: f32,
    pub memory_mb: f64,
    pub status: String,
}

/// Thermal sensor reading for System Summary dialog.
#[derive(Debug, Clone)]
pub struct TemperatureInfo {
    pub label: String,
    pub temp_c: f32,
    pub max_c: Option<f32>,
}

/// Live hardware snapshot gathered via `sysinfo`.
#[derive(Debug, Clone)]
pub struct HardwareInfo {
    pub cpu_brand: String,
    pub cpu_arch: String,
    pub physical_cores: usize,
    pub logical_cores: usize,
    pub cpu_freq_mhz: u64,
    pub cpu_usage_percent: f32,
    pub per_core_usage: Vec<f32>,
    pub recommended_threads: usize,
    pub ram_total_gb: f64,
    pub ram_used_gb: f64,
    pub ram_available_gb: f64,
    pub ram_used_percent: f32,
    pub recommended_buffer_kb: usize,
    pub os_name: String,
    pub os_version: String,
    pub host_name: String,
    pub disks: Vec<DiskInfo>,
    pub networks: Vec<NetworkAdapterInfo>,
    pub top_processes: Vec<ProcessInfo>,
    pub temperatures: Vec<TemperatureInfo>,
    pub process_memory_mb: f64,
}

impl Default for HardwareInfo {
    fn default() -> Self {
        Self {
            cpu_brand: "Не определено".to_owned(),
            cpu_arch: std::env::consts::ARCH.to_owned(),
            physical_cores: 4,
            logical_cores: 8,
            cpu_freq_mhz: 0,
            cpu_usage_percent: 0.0,
            per_core_usage: Vec::new(),
            recommended_threads: 6,
            ram_total_gb: 0.0,
            ram_used_gb: 0.0,
            ram_available_gb: 0.0,
            ram_used_percent: 0.0,
            recommended_buffer_kb: 128,
            os_name: std::env::consts::OS.to_owned(),
            os_version: String::new(),
            host_name: String::new(),
            disks: Vec::new(),
            networks: Vec::new(),
            top_processes: Vec::new(),
            temperatures: Vec::new(),
            process_memory_mb: 0.0,
        }
    }
}

/// Log entry severity matching the 4 LED filter checkboxes in the log panel.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum LogLevel {
    Error,
    Warning,
    Info,
    Success,
}

impl LogLevel {
    #[must_use]
    pub const fn russian_label(self) -> &'static str {
        match self {
            Self::Error => "Сбой",
            Self::Warning => "Тревога",
            Self::Info => "Депеша",
            Self::Success => "Рейс",
        }
    }
}

/// A single timestamped entry in the onboard event recorder.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LogEntry {
    pub timestamp: DateTime<Local>,
    pub level: LogLevel,
    pub message: String,
}

/// Status of an Edison indicator lamp.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LampState {
    Off,
    Idle,
    Active,
    Done,
    Error,
}

/// Active pipeline stage.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PipelineStage {
    Idle,
    Scanning,
    Deduplicating,
    Sorting,
    Undoing,
    Paused,
    Completed,
    Cancelled,
    Failed,
}

impl PipelineStage {
    #[must_use]
    pub const fn plaque_text(self) -> &'static str {
        match self {
            Self::Idle => "НА СТОЯНКЕ",
            Self::Scanning => "СНЯТИЕ ОПИСИ",
            Self::Deduplicating => "ОТСЕВ ДВОЙНИКОВ",
            Self::Sorting => "УКЛАДКА ПО ОТСЕКАМ",
            Self::Undoing => "РЕВЕРС · ОТКАТ",
            Self::Paused => "МАЛЫЙ ХОД",
            Self::Completed => "РЕЙС ЗАВЕРШЁН",
            Self::Cancelled => "СТОП-КРАН",
            Self::Failed => "АВАРИЙНАЯ ОСТАНОВКА",
        }
    }
}

/// Visual state of the bottom steam locomotive.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LocomotiveState {
    Cold,
    Running,
    Paused,
    Stopping,
    Complete,
}
