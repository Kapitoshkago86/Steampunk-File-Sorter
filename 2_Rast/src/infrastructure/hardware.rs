use crate::domain::entities::{
    AppSettings, DiskInfo, HardwareInfo, NetworkAdapterInfo, ProcessInfo, TemperatureInfo,
};
use sysinfo::{Components, Disks, Networks, Pid, ProcessRefreshKind, ProcessesToUpdate, System};

/// Collects live CPU (aggregate + per-core), RAM, OS, Disks, Networks, Processes, and Temperatures via `sysinfo`.
pub struct HardwareMonitor {
    sys: System,
    disks: Disks,
    networks: Networks,
    components: Components,
}

impl Default for HardwareMonitor {
    fn default() -> Self {
        Self::new()
    }
}

impl HardwareMonitor {
    #[must_use]
    pub fn new() -> Self {
        let mut sys = System::new_all();
        sys.refresh_cpu_all();
        sys.refresh_memory();
        let disks = Disks::new_with_refreshed_list();
        let networks = Networks::new_with_refreshed_list();
        let components = Components::new_with_refreshed_list();
        Self {
            sys,
            disks,
            networks,
            components,
        }
    }

    /// Lightweight refresh used every ~2.5s for live Manometer gauges.
    pub fn refresh_fast(&mut self) -> HardwareInfo {
        self.sys.refresh_cpu_usage();
        self.sys.refresh_memory();
        self.disks.refresh(true);
        let pid = Pid::from_u32(std::process::id());
        self.sys.refresh_processes_specifics(
            ProcessesToUpdate::Some(&[pid]),
            true,
            ProcessRefreshKind::nothing().with_memory(),
        );
        self.snapshot(false)
    }

    /// Full refresh including networks, top processes, and thermal sensors (for System Summary dialog).
    pub fn refresh_full(&mut self) -> HardwareInfo {
        self.sys.refresh_all();
        self.disks.refresh(true);
        self.networks.refresh(true);
        self.components.refresh(true);
        self.snapshot(true)
    }

    #[must_use]
    pub fn snapshot(&self, include_heavy: bool) -> HardwareInfo {
        let cpus = self.sys.cpus();
        let logical_cores = cpus.len().max(1);
        let physical_cores = self
            .sys
            .physical_core_count()
            .unwrap_or(logical_cores / 2)
            .max(1);
        let cpu_brand = cpus
            .first()
            .map(|c| c.brand().trim().to_owned())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| "Неизвестный процессор".to_owned());
        let cpu_freq_mhz = cpus.first().map_or(0, sysinfo::Cpu::frequency);
        let cpu_usage_percent = self.sys.global_cpu_usage();
        let per_core_usage = cpus.iter().map(sysinfo::Cpu::cpu_usage).collect();

        let bytes_per_gb = 1024_f64 * 1024_f64 * 1024_f64;
        let bytes_per_mb = 1024_f64 * 1024_f64;
        let ram_total_gb = self.sys.total_memory() as f64 / bytes_per_gb;
        let ram_used_gb = self.sys.used_memory() as f64 / bytes_per_gb;
        let ram_available_gb = self.sys.available_memory() as f64 / bytes_per_gb;
        let ram_used_percent = if ram_total_gb > 0.0 {
            ((ram_used_gb / ram_total_gb) * 100.0) as f32
        } else {
            0.0
        };

        let disks: Vec<DiskInfo> = self
            .disks
            .list()
            .iter()
            .map(|d| {
                let total_b = d.total_space() as f64;
                let avail_b = d.available_space() as f64;
                let used_b = (total_b - avail_b).max(0.0);
                let used_percent = if total_b > 0.0 {
                    ((used_b / total_b) * 100.0) as f32
                } else {
                    0.0
                };
                let disk_kind = if d.is_removable() {
                    "USB / Сменный".to_owned()
                } else {
                    format!("{:?}", d.kind())
                };
                DiskInfo {
                    mount_point: d.mount_point().to_string_lossy().into_owned(),
                    label: d.name().to_string_lossy().into_owned(),
                    fs_type: d.file_system().to_string_lossy().into_owned(),
                    disk_kind,
                    total_gb: total_b / bytes_per_gb,
                    used_gb: used_b / bytes_per_gb,
                    free_gb: avail_b / bytes_per_gb,
                    used_percent,
                    is_removable: d.is_removable(),
                }
            })
            .collect();

        let has_ssd = disks.iter().any(|d| d.disk_kind.contains("SSD"));
        let recommended_threads = if has_ssd {
            (logical_cores.saturating_sub(1)).clamp(4, 16)
        } else {
            (logical_cores / 2).clamp(2, 6)
        };
        let recommended_buffer_kb = if ram_total_gb >= 16.0 {
            256
        } else if ram_total_gb >= 8.0 {
            128
        } else {
            64
        };

        let networks = if include_heavy {
            self.networks
                .list()
                .iter()
                .map(|(name, data)| NetworkAdapterInfo {
                    name: name.clone(),
                    mac_address: data.mac_address().to_string(),
                    received_mb: data.total_received() as f64 / bytes_per_mb,
                    transmitted_mb: data.total_transmitted() as f64 / bytes_per_mb,
                })
                .collect()
        } else {
            Vec::new()
        };

        let top_processes = if include_heavy {
            let mut procs: Vec<ProcessInfo> = self
                .sys
                .processes()
                .iter()
                .map(|(pid, p)| ProcessInfo {
                    pid: pid.as_u32(),
                    name: p.name().to_string_lossy().into_owned(),
                    cpu_usage: p.cpu_usage(),
                    memory_mb: p.memory() as f64 / bytes_per_mb,
                    status: format!("{:?}", p.status()),
                })
                .collect();
            procs.sort_by(|a, b| {
                b.memory_mb
                    .total_cmp(&a.memory_mb)
                    .then_with(|| b.cpu_usage.total_cmp(&a.cpu_usage))
            });
            procs.truncate(20);
            procs
        } else {
            Vec::new()
        };

        let temperatures = if include_heavy {
            self.components
                .list()
                .iter()
                .filter_map(|c| {
                    c.temperature().map(|t| TemperatureInfo {
                        label: c.label().to_owned(),
                        temp_c: t,
                        max_c: c.max(),
                    })
                })
                .collect()
        } else {
            Vec::new()
        };

        let pid = Pid::from_u32(std::process::id());
        let process_memory_mb = self
            .sys
            .process(pid)
            .map_or(0.0, |p| p.memory() as f64 / bytes_per_mb);

        HardwareInfo {
            cpu_brand,
            cpu_arch: std::env::consts::ARCH.to_owned(),
            physical_cores,
            logical_cores,
            cpu_freq_mhz,
            cpu_usage_percent,
            per_core_usage,
            recommended_threads,
            ram_total_gb,
            ram_used_gb,
            ram_available_gb,
            ram_used_percent,
            recommended_buffer_kb,
            os_name: System::name().unwrap_or_else(|| std::env::consts::OS.to_owned()),
            os_version: System::os_version().unwrap_or_default(),
            host_name: System::host_name().unwrap_or_default(),
            disks,
            networks,
            top_processes,
            temperatures,
            process_memory_mb,
        }
    }
}

/// Applies disk- and CPU-aware hardware auto-tuning to `AppSettings`.
pub fn apply_hardware_auto_tuning(settings: &mut AppSettings, hw: &HardwareInfo) {
    if !settings.auto_hardware_tuning {
        return;
    }
    settings.thread_count = hw.recommended_threads;
    settings.io_buffer_size_kb = hw.recommended_buffer_kb;
    settings.enable_cache = true;
}

/// Queries available free space in bytes for the mount matching `path`.
#[must_use]
pub fn available_space_bytes_for(path: &PathHint) -> Option<u64> {
    let disks = Disks::new_with_refreshed_list();
    let norm = path.0.to_ascii_lowercase();
    disks
        .list()
        .iter()
        .filter(|d| {
            let m = d.mount_point().to_string_lossy().to_ascii_lowercase();
            !m.is_empty() && norm.starts_with(&m)
        })
        .max_by_key(|d| d.mount_point().as_os_str().len())
        .map(sysinfo::Disk::available_space)
}

/// Newtype wrapper avoiding raw string ambiguity for disk space queries.
pub struct PathHint(pub String);
