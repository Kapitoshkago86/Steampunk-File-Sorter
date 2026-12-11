use crate::domain::entities::PipelineStage;
use crate::presentation::theme::{C, draw_rivet};
use eframe::egui::{self, Color32, CornerRadius, FontId, Pos2, Stroke, Vec2};

/// Telegraph punch-tape displaying the currently inspected file path.
pub fn draw_ticker_tape(ui: &mut egui::Ui, current_path: &str, time_secs: f64, active: bool) {
    let width = ui.available_width().max(120.0);
    let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 30.0), egui::Sense::hover());
    let painter = ui.painter();

    // Parchment paper strip inside brass guide
    painter.rect_filled(rect, CornerRadius::same(3), Color32::from_rgb(0x28, 0x1b, 0x0e));
    painter.rect_stroke(
        rect,
        CornerRadius::same(3),
        Stroke::new(1.2_f32, C::BR_MID),
        egui::StrokeKind::Inside,
    );

    // Perforated sprocket holes along top and bottom
    let scroll = if active { ((time_secs * 48.0) as f32) % 14.0 } else { 0.0 };
    let mut x = rect.left() + 8.0 - scroll;
    while x < rect.right() - 6.0 {
        if x > rect.left() + 4.0 {
            painter.circle_filled(Pos2::new(x, rect.top() + 4.5), 1.3, C::BG_ABYSS);
            painter.circle_filled(Pos2::new(x, rect.bottom() - 4.5), 1.3, C::BG_ABYSS);
        }
        x += 14.0;
    }

    let display_text = if current_path.is_empty() {
        "ОЖИДАНИЕ ДЕПЕШИ · СИСТЕМА ГОТОВА К РАБОТЕ"
    } else {
        current_path
    };

    // Ellipsize long paths from the left so the filename stays visible
    let max_chars = ((width - 28.0) / 7.2).max(16.0) as usize;
    let clipped: String = if display_text.chars().count() > max_chars {
        let tail: String = display_text
            .chars()
            .rev()
            .take(max_chars.saturating_sub(3))
            .collect::<String>()
            .chars()
            .rev()
            .collect();
        format!("...{tail}")
    } else {
        display_text.to_owned()
    };

    painter.text(
        rect.center(),
        egui::Align2::CENTER_CENTER,
        clipped,
        FontId::monospace(11.0),
        if current_path.is_empty() {
            C::TXT_DIM
        } else {
            C::TXT_GOLD
        },
    );
}

/// Riveted brass status plaque (`НА СТОЯНКЕ`, `СНЯТИЕ ОПИСИ`, etc.).
pub fn draw_status_plaque(ui: &mut egui::Ui, stage: PipelineStage) {
    let text = stage.plaque_text();
    let accent = match stage {
        PipelineStage::Idle => C::TXT_CREAM,
        PipelineStage::Scanning => C::LED_LIME,
        PipelineStage::Deduplicating => C::LED_PURPLE,
        PipelineStage::Sorting => C::BR_SHINE,
        PipelineStage::Undoing => C::LED_TEAL,
        PipelineStage::Paused => C::LED_AMBER,
        PipelineStage::Completed => C::LED_GREEN,
        PipelineStage::Cancelled | PipelineStage::Failed => C::LED_HOT,
    };

    let (rect, _) = ui.allocate_exact_size(Vec2::new(172.0, 24.0), egui::Sense::hover());
    let painter = ui.painter();
    painter.rect_filled(rect, CornerRadius::same(3), C::BG_ABYSS);
    painter.rect_stroke(
        rect,
        CornerRadius::same(3),
        Stroke::new(1.2_f32, accent),
        egui::StrokeKind::Inside,
    );
    draw_rivet(painter, Pos2::new(rect.left() + 7.0, rect.center().y), 2.0);
    draw_rivet(painter, Pos2::new(rect.right() - 7.0, rect.center().y), 2.0);
    painter.text(
        rect.center(),
        egui::Align2::CENTER_CENTER,
        text,
        FontId::proportional(10.5),
        accent,
    );
}

/// Glass boiler-tube progress bar with brass end-caps and percent readout.
pub fn draw_steam_progress_bar(
    ui: &mut egui::Ui,
    label: &str,
    sublabel: &str,
    fraction: f32,
    fill_color: Color32,
    time_secs: f64,
    active: bool,
) {
    let clamped = fraction.clamp(0.0, 1.0);
    ui.horizontal(|ui| {
        ui.allocate_ui_with_layout(
            Vec2::new(78.0, 22.0),
            egui::Layout::left_to_right(egui::Align::Center),
            |ui| {
                ui.label(
                    egui::RichText::new(label)
                        .size(11.0)
                        .strong()
                        .color(C::TXT_PARCH),
                );
            },
        );

        let bar_w = (ui.available_width() - 48.0).max(80.0);
        let (rect, _) = ui.allocate_exact_size(Vec2::new(bar_w, 18.0), egui::Sense::hover());
        let painter = ui.painter();

        painter.rect_filled(rect, CornerRadius::same(4), C::BG_ABYSS);
        if clamped > 0.005 {
            let fill_rect = egui::Rect::from_min_size(
                rect.min + Vec2::new(1.5, 1.5),
                Vec2::new((rect.width() - 3.0) * clamped, rect.height() - 3.0),
            );
            painter.rect_filled(fill_rect, CornerRadius::same(3), fill_color);

            // Animated steam highlight stripe when running
            if active {
                let offset = ((time_secs * 60.0) as f32) % 24.0;
                let mut sx = fill_rect.left() + offset;
                while sx < fill_rect.right() - 6.0 {
                    painter.line_segment(
                        [Pos2::new(sx, fill_rect.bottom()), Pos2::new(sx + 6.0, fill_rect.top())],
                        Stroke::new(2.0_f32, Color32::from_rgba_unmultiplied(255, 255, 255, 42)),
                    );
                    sx += 24.0;
                }
            }
        }
        painter.rect_stroke(
            rect,
            CornerRadius::same(4),
            Stroke::new(1.2_f32, C::BR_MID),
            egui::StrokeKind::Inside,
        );

        ui.label(
            egui::RichText::new(format!("{:.0}%", clamped * 100.0))
                .monospace()
                .size(11.0)
                .color(C::TXT_GOLD),
        );
    });

    if !sublabel.is_empty() {
        ui.label(
            egui::RichText::new(format!("    {sublabel}"))
                .monospace()
                .size(9.5)
                .color(C::TXT_DIM),
        );
    }
}
