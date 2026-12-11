use crate::domain::entities::LampState;
use crate::presentation::theme::C;
use eframe::egui::{self, Color32, FontId, Pos2, Stroke, Vec2};

/// Glowing Edison filament indicator lamp with brass socket.
pub fn draw_edison_lamp(
    ui: &mut egui::Ui,
    label: &str,
    state: LampState,
    time_secs: f64,
    id_salt: &str,
) -> egui::Response {
    let (rect, response) = ui.allocate_exact_size(Vec2::new(56.0, 62.0), egui::Sense::click());
    let painter = ui.painter();

    let (bulb_color, filament_color, glow_alpha) = match state {
        LampState::Off => (Color32::from_rgb(0x28, 0x1a, 0x10), C::TXT_FADED, 0),
        LampState::Idle => (Color32::from_rgb(0x4a, 0x34, 0x18), C::TXT_DIM, 25),
        LampState::Active => {
            let pulse = ((time_secs * 6.0).sin() * 0.22 + 0.78) as f32;
            (C::LED_AMBER, C::BR_GLOW, (115.0 * pulse) as u8)
        }
        LampState::Done => (C::LED_GREEN, Color32::from_rgb(0xc8, 0xff, 0xd8), 75),
        LampState::Error => {
            let blink = if (time_secs * 4.0).sin() > 0.0 { 110 } else { 35 };
            (C::LED_HOT, C::BR_GLOW, blink)
        }
    };

    let center = Pos2::new(rect.center().x, rect.top() + 21.0);
    if glow_alpha > 0 {
        painter.circle_filled(
            center,
            20.0,
            Color32::from_rgba_unmultiplied(bulb_color.r(), bulb_color.g(), bulb_color.b(), glow_alpha),
        );
    }

    // Glass dome
    painter.circle_filled(
        center,
        13.0,
        Color32::from_rgba_unmultiplied(bulb_color.r(), bulb_color.g(), bulb_color.b(), 150),
    );
    painter.circle_stroke(
        center,
        13.0,
        Stroke::new(if response.hovered() { 1.8 } else { 1.1_f32 }, C::BR_BASE),
    );

    // Glowing filament arch
    painter.line_segment(
        [center + Vec2::new(-4.0, 6.0), center + Vec2::new(-2.0, -4.0)],
        Stroke::new(1.5_f32, filament_color),
    );
    painter.line_segment(
        [center + Vec2::new(-2.0, -4.0), center + Vec2::new(2.0, -4.0)],
        Stroke::new(1.5_f32, filament_color),
    );
    painter.line_segment(
        [center + Vec2::new(2.0, -4.0), center + Vec2::new(4.0, 6.0)],
        Stroke::new(1.5_f32, filament_color),
    );

    // Brass screw base
    let base_rect = egui::Rect::from_center_size(Pos2::new(center.x, center.y + 15.0), Vec2::new(14.0, 8.0));
    painter.rect_filled(base_rect, 2.0, C::BR_BASE);
    painter.rect_stroke(base_rect, 2.0, Stroke::new(1.0_f32, C::BR_DARK), egui::StrokeKind::Inside);

    // Label below socket
    painter.text(
        Pos2::new(rect.center().x, rect.bottom() - 8.0),
        egui::Align2::CENTER_CENTER,
        label,
        FontId::proportional(10.0),
        if state == LampState::Active || response.hovered() {
            C::TXT_GOLD
        } else {
            C::TXT_CREAM
        },
    );

    let _ = id_salt;
    response
}
