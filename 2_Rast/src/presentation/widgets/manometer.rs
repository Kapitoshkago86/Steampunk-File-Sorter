use crate::presentation::theme::{C, draw_rivet};
use eframe::egui::{self, Color32, FontId, Pos2, Stroke, Vec2};

/// Clickable analog steampunk Manometer dial gauge (`ТЯГА` CPU % and `ПАР` Disk/Pressure %).
pub fn draw_manometer(
    ui: &mut egui::Ui,
    title: &str,
    value_percent: f32,
    unit_text: &str,
    accent: Color32,
    size: f32,
    id_salt: &str,
) -> egui::Response {
    let (rect, response) = ui.allocate_exact_size(Vec2::splat(size), egui::Sense::click());
    let painter = ui.painter();
    let center = rect.center();
    let radius = size * 0.45;

    // Outer brass bezel
    painter.circle_filled(center, radius + 3.0, C::BR_DARK);
    painter.circle_stroke(
        center,
        radius + 3.0,
        Stroke::new(2.0_f32, if response.hovered() { C::BR_SHINE } else { C::BR_BASE }),
    );
    painter.circle_filled(center, radius - 2.0, Color32::from_rgb(0x1b, 0x10, 0x08));

    // Scale ticks from 135° to 405° (270° sweep)
    let start_ang = 135.0_f32.to_radians();
    let sweep = 270.0_f32.to_radians();

    for i in 0..=20 {
        let frac = (i as f32) / 20.0;
        let ang = start_ang + frac * sweep;
        let dir = Vec2::angled(ang);
        let is_major = i % 5 == 0;
        let inner = radius * if is_major { 0.70 } else { 0.80 };
        let outer = radius * 0.90;
        let tick_col = if frac >= 0.8 { C::LED_HOT } else { C::TXT_PARCH };
        painter.line_segment(
            [center + dir * inner, center + dir * outer],
            Stroke::new(if is_major { 1.8 } else { 1.0_f32 }, tick_col),
        );
    }

    // Dial title & digital readout
    painter.text(
        Pos2::new(center.x, center.y - radius * 0.34),
        egui::Align2::CENTER_CENTER,
        title,
        FontId::proportional(10.0),
        C::TXT_GOLD,
    );
    painter.text(
        Pos2::new(center.x, center.y + radius * 0.45),
        egui::Align2::CENTER_CENTER,
        format!("{value_percent:.0}% {unit_text}"),
        FontId::monospace(9.5),
        accent,
    );

    // Needle
    let clamped = value_percent.clamp(0.0, 100.0) / 100.0;
    let needle_ang = start_ang + clamped * sweep;
    let needle_tip = center + Vec2::angled(needle_ang) * (radius * 0.72);
    let needle_tail = center - Vec2::angled(needle_ang) * (radius * 0.16);
    painter.line_segment([needle_tail, needle_tip], Stroke::new(2.2_f32, C::LED_HOT));
    draw_rivet(painter, center, 4.5);

    let _ = id_salt;
    response
}
