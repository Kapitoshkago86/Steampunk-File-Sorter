use crate::domain::entities::{
    CategoryId, CategoryStatsMap, HardwareInfo, LogEntry, LogLevel, SortResult,
};
use crate::presentation::theme::{C, draw_led_dot, format_bytes};
use eframe::egui::{self, Color32, CornerRadius, FontId, Pos2, Stroke, Vec2};

/// Clickable steampunk category progress bar row in the right-hand register.
pub fn draw_category_row(
    ui: &mut egui::Ui,
    category: CategoryId,
    count: usize,
    bytes: u64,
    total_files: usize,
    selected: bool,
) -> egui::Response {
    let width = ui.available_width().max(120.0);
    let (rect, response) = ui.allocate_exact_size(Vec2::new(width, 32.0), egui::Sense::click());
    let painter = ui.painter();

    let bg = if selected {
        C::BG_HOVER
    } else if response.hovered() {
        C::BG_CARD
    } else {
        C::BG_PANEL
    };

    let (r, g, b) = category.rgb();
    let accent = Color32::from_rgb(r, g, b);

    painter.rect_filled(rect, CornerRadius::same(4), bg);
    painter.rect_stroke(
        rect,
        CornerRadius::same(4),
        Stroke::new(if selected { 1.4 } else { 0.9_f32 }, if selected { accent } else { C::BR_DARK }),
        egui::StrokeKind::Inside,
    );

    // Top row: LED dot + steampunk label + count / size
    draw_led_dot(painter, Pos2::new(rect.left() + 10.0, rect.top() + 11.0), 3.6, accent, count > 0);

    painter.text(
        Pos2::new(rect.left() + 20.0, rect.top() + 11.0),
        egui::Align2::LEFT_CENTER,
        category.steampunk_label(),
        FontId::proportional(11.0),
        C::TXT_PARCH,
    );

    let stat_txt = if count > 0 {
        format!("{count} · {}", format_bytes(bytes))
    } else {
        "0".to_owned()
    };
    painter.text(
        Pos2::new(rect.right() - 8.0, rect.top() + 11.0),
        egui::Align2::RIGHT_CENTER,
        stat_txt,
        FontId::monospace(10.0),
        if count > 0 { C::TXT_GOLD } else { C::TXT_DIM },
    );

    // Mini proportional gauge bar
    let bar_rect = egui::Rect::from_min_size(
        Pos2::new(rect.left() + 10.0, rect.bottom() - 8.0),
        Vec2::new((rect.width() - 20.0).max(20.0), 4.0),
    );
    painter.rect_filled(bar_rect, 2.0, C::BG_ABYSS);
    if total_files > 0 && count > 0 {
        let frac = (count as f32 / total_files as f32).clamp(0.02, 1.0);
        let fill = egui::Rect::from_min_size(bar_rect.min, Vec2::new(bar_rect.width() * frac, 4.0));
        painter.rect_filled(fill, 2.0, accent);
    }

    response.on_hover_text(format!("Папка: {}", category.as_str()))
}

/// Renders the 2x4 `ВЕДОМОСТЬ МАШИНЫ` metrics grid.
pub fn draw_metrics_grid(ui: &mut egui::Ui, result: &SortResult, eta_text: &str) {
    let items = [
        ("Учтено перфокарт:", format!("{}", result.total_files), C::TXT_GOLD),
        ("Общий тоннаж:", format_bytes(result.total_size_bytes), C::TXT_PARCH),
        ("Выявлено двойников:", format!("{}", result.duplicates_found), C::LED_AMBER),
        ("Сброшено балласта:", format!("{}", result.duplicates_removed), C::LED_PURPLE),
        ("Темп хода:", format!("{:.1} МБ/с", result.average_speed_mb_per_sec), C::LED_TEAL),
        ("До станции:", eta_text.to_owned(), C::TXT_CREAM),
        (
            "Сбоев клапана:",
            format!("{}", result.errors_count),
            if result.errors_count > 0 { C::LED_HOT } else { C::LED_GREEN },
        ),
        ("Уложено в отсеки:", format!("{}", result.files_moved), C::LED_LIME),
    ];

    egui::Grid::new("machine_metrics_grid")
        .num_columns(4)
        .spacing(Vec2::new(14.0, 6.0))
        .show(ui, |ui| {
            for (idx, (label, val, color)) in items.iter().enumerate() {
                ui.horizontal(|ui| {
                    ui.label(egui::RichText::new(*label).size(10.5).color(C::TXT_DIM));
                    ui.label(egui::RichText::new(val).monospace().strong().size(11.5).color(*color));
                });
                if idx % 2 == 1 {
                    ui.end_row();
                }
            }
        });
}

/// Renders clickable storage bunker cards (`БУНКЕРЫ ХРАНЕНИЯ`) in the right panel.
pub fn draw_disks_list(ui: &mut egui::Ui, hw: &HardwareInfo) -> Option<String> {
    let mut selected_mount = None;
    if hw.disks.is_empty() {
        ui.label(egui::RichText::new("Нет данных о томах...").size(10.5).color(C::TXT_DIM));
        return None;
    }

    for disk in &hw.disks {
        let width = ui.available_width().max(100.0);
        let (rect, resp) = ui.allocate_exact_size(Vec2::new(width, 34.0), egui::Sense::click());
        let painter = ui.painter();

        painter.rect_filled(
            rect,
            CornerRadius::same(4),
            if resp.hovered() { C::BG_HOVER } else { C::BG_PANEL },
        );
        painter.rect_stroke(rect, CornerRadius::same(4), Stroke::new(1.0_f32, C::BR_DARK), egui::StrokeKind::Inside);

        let title = if disk.label.is_empty() {
            format!("{} ({})", disk.mount_point, disk.disk_kind)
        } else {
            format!("{} [{}]", disk.mount_point, disk.label)
        };
        painter.text(
            Pos2::new(rect.left() + 8.0, rect.top() + 10.0),
            egui::Align2::LEFT_CENTER,
            title,
            FontId::proportional(10.5),
            C::TXT_GOLD,
        );
        painter.text(
            Pos2::new(rect.right() - 8.0, rect.top() + 10.0),
            egui::Align2::RIGHT_CENTER,
            format!("{:.0}/{:.0} ГБ", disk.free_gb, disk.total_gb),
            FontId::monospace(9.5),
            C::TXT_CREAM,
        );

        let bar = egui::Rect::from_min_size(
            Pos2::new(rect.left() + 8.0, rect.bottom() - 9.0),
            Vec2::new((rect.width() - 16.0).max(20.0), 4.5),
        );
        painter.rect_filled(bar, 2.0, C::BG_ABYSS);
        let fill_col = if disk.used_percent > 90.0 {
            C::LED_HOT
        } else if disk.used_percent > 75.0 {
            C::LED_AMBER
        } else {
            C::LED_GREEN
        };
        let fill_w = bar.width() * (disk.used_percent / 100.0).clamp(0.02, 1.0);
        painter.rect_filled(egui::Rect::from_min_size(bar.min, Vec2::new(fill_w, 4.5)), 2.0, fill_col);

        if resp.clicked() {
            selected_mount = Some(disk.mount_point.clone());
        }
        let _ = resp.on_hover_text(format!(
            "ФС: {} · Свободно {:.1} ГБ\nНажмите, чтобы выбрать как склад отправления",
            disk.fs_type, disk.free_gb
        ));
    }
    selected_mount
}

/// Renders engineer optimization hints (`ЗАМЕТКИ ИНЖЕНЕРА`).
pub fn draw_optimizer_tips(ui: &mut egui::Ui, hw: &HardwareInfo, stats: &CategoryStatsMap) {
    let mut tips = Vec::new();
    tips.push(format!(
        "• Потоков: реком. {} (ядер {} логич.)",
        hw.recommended_threads, hw.logical_cores
    ));
    tips.push(format!(
        "• Буфер I/O: {} КБ (RAM {:.1} ГБ)",
        hw.recommended_buffer_kb, hw.ram_total_gb
    ));
    if let Some(low_disk) = hw.disks.iter().find(|d| d.free_gb < 5.0 && d.total_gb > 1.0) {
        tips.push(format!(
            "• Мало места на {}: {:.1} ГБ свободно!",
            low_disk.mount_point, low_disk.free_gb
        ));
    }
    if let Some((count, _)) = stats.get(&CategoryId::Other)
        && *count > 50
    {
        tips.push(format!(
            "• В «Разной клади» {} файлов — проверьте сигнатуры.",
            count
        ));
    }

    for tip in tips {
        ui.label(egui::RichText::new(tip).size(10.0).color(C::TXT_CREAM));
    }
}

/// Filter state for the center onboard log panel.
#[derive(Debug, Clone)]
pub struct LogFilters {
    pub search: String,
    pub show_error: bool,
    pub show_warning: bool,
    pub show_info: bool,
    pub show_success: bool,
}

impl Default for LogFilters {
    fn default() -> Self {
        Self {
            search: String::new(),
            show_error: true,
            show_warning: true,
            show_info: true,
            show_success: true,
        }
    }
}

impl LogFilters {
    #[must_use]
    pub fn matches(&self, entry: &LogEntry) -> bool {
        let level_ok = match entry.level {
            LogLevel::Error => self.show_error,
            LogLevel::Warning => self.show_warning,
            LogLevel::Info => self.show_info,
            LogLevel::Success => self.show_success,
        };
        if !level_ok {
            return false;
        }
        if self.search.trim().is_empty() {
            return true;
        }
        let needle = self.search.trim().to_ascii_lowercase();
        entry.message.to_ascii_lowercase().contains(&needle)
    }
}

/// Renders the onboard log stream (`БОРТОВОЙ ЖУРНАЛ`) with search & 4 LED filters.
pub fn draw_log_panel(ui: &mut egui::Ui, logs: &[LogEntry], filters: &mut LogFilters) {
    ui.horizontal(|ui| {
        ui.add(
            egui::TextEdit::singleline(&mut filters.search)
                .hint_text("Поиск по телеграфным записям...")
                .desired_width(210.0),
        );
        led_checkbox(ui, &mut filters.show_error, "Сбои", C::LED_HOT);
        led_checkbox(ui, &mut filters.show_warning, "Тревоги", C::LED_AMBER);
        led_checkbox(ui, &mut filters.show_info, "Депеши", C::LED_BLUE);
        led_checkbox(ui, &mut filters.show_success, "Рейс", C::LED_GREEN);
    });

    ui.add_space(4.0);
    egui::Frame::new()
        .fill(C::BG_ABYSS)
        .stroke(Stroke::new(1.0_f32, C::BR_DARK))
        .corner_radius(CornerRadius::same(4))
        .inner_margin(egui::Margin::same(6))
        .show(ui, |ui| {
            let avail_h = ui.available_height().max(90.0);
            egui::ScrollArea::vertical()
                .max_height(avail_h)
                .auto_shrink([false, false])
                .stick_to_bottom(true)
                .show(ui, |ui| {
                    let mut shown = 0_usize;
                    for entry in logs.iter().rev().take(250).collect::<Vec<_>>().into_iter().rev() {
                        if !filters.matches(entry) {
                            continue;
                        }
                        shown += 1;
                        let col = match entry.level {
                            LogLevel::Error => C::LED_HOT,
                            LogLevel::Warning => C::LED_AMBER,
                            LogLevel::Info => C::TXT_PARCH,
                            LogLevel::Success => C::LED_GREEN,
                        };
                        ui.label(
                            egui::RichText::new(format!(
                                "[{}] {}",
                                entry.timestamp.format("%H:%M:%S"),
                                entry.message
                            ))
                            .monospace()
                            .size(10.5)
                            .color(col),
                        );
                    }
                    if shown == 0 {
                        ui.label(
                            egui::RichText::new("Записей, удовлетворяющих фильтру, нет.")
                                .monospace()
                                .size(10.5)
                                .color(C::TXT_DIM),
                        );
                    }
                });
        });
}

fn led_checkbox(ui: &mut egui::Ui, value: &mut bool, label: &str, color: Color32) {
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(72.0, 20.0), egui::Sense::click());
    if resp.clicked() {
        *value = !*value;
    }
    let painter = ui.painter();
    draw_led_dot(painter, Pos2::new(rect.left() + 8.0, rect.center().y), 4.0, color, *value);
    painter.text(
        Pos2::new(rect.left() + 17.0, rect.center().y),
        egui::Align2::LEFT_CENTER,
        label,
        FontId::proportional(10.5),
        if *value { C::TXT_PARCH } else { C::TXT_DIM },
    );
}
