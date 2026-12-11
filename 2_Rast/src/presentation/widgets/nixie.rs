use crate::presentation::theme::C;
use eframe::egui::{self, Color32, CornerRadius, FontId, Pos2, Stroke, Vec2};

/// Vintage glowing Nixie vacuum-tube counter display matching Version 1's header meters.
pub fn draw_nixie_display(
    ui: &mut egui::Ui,
    caption: &str,
    value: u64,
    digits: usize,
    time_secs: f64,
    active: bool,
) {
    let tube_w = 17.0;
    let total_w = (digits as f32) * (tube_w + 2.0) + 10.0;
    let total_h = 48.0;

    let (rect, _) = ui.allocate_exact_size(Vec2::new(total_w, total_h), egui::Sense::hover());
    let painter = ui.painter();

    // Brass enclosure
    painter.rect_filled(rect, CornerRadius::same(4), C::BG_ABYSS);
    painter.rect_stroke(
        rect,
        CornerRadius::same(4),
        Stroke::new(1.3_f32, C::BR_MID),
        egui::StrokeKind::Inside,
    );

    let formatted = format!("{:0width$}", value.min(10_u64.saturating_pow(digits as u32) - 1), width = digits);
    let flicker = if active {
        ((time_secs * 18.0).sin() * 0.08 + 0.92) as f32
    } else {
        1.0
    };

    let start_x = rect.left() + 6.0;
    let tube_top = rect.top() + 5.0;
    let tube_h = 26.0;

    for (idx, (byte_idx, ch)) in formatted.char_indices().enumerate() {
        let tx = start_x + (idx as f32) * (tube_w + 2.0);
        let tube_rect = egui::Rect::from_min_size(Pos2::new(tx, tube_top), Vec2::new(tube_w, tube_h));

        // Glass tube body
        painter.rect_filled(tube_rect, CornerRadius::same(3), Color32::from_rgb(0x16, 0x0b, 0x05));
        painter.rect_stroke(
            tube_rect,
            CornerRadius::same(3),
            Stroke::new(0.8_f32, C::CU_DARK),
            egui::StrokeKind::Inside,
        );

        let is_leading_zero =
            ch == '0' && idx < digits - 1 && formatted[..byte_idx].chars().all(|c| c == '0');
        let glow_alpha = if is_leading_zero { 20 } else { (110.0 * flicker) as u8 };

        painter.circle_filled(
            tube_rect.center(),
            tube_w * 0.46,
            Color32::from_rgba_unmultiplied(255, 115, 25, glow_alpha),
        );

        let digit_color = if is_leading_zero {
            Color32::from_rgb(0x55, 0x2a, 0x10)
        } else {
            Color32::from_rgb(255, (150.0 * flicker) as u8, 40)
        };

        painter.text(
            tube_rect.center(),
            egui::Align2::CENTER_CENTER,
            ch.to_string(),
            FontId::monospace(15.0),
            digit_color,
        );
    }

    // Bottom caption
    painter.text(
        Pos2::new(rect.center().x, rect.bottom() - 8.0),
        egui::Align2::CENTER_CENTER,
        caption,
        FontId::proportional(9.0),
        C::TXT_CREAM,
    );
}
