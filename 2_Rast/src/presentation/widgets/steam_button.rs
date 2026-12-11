use crate::presentation::theme::C;
use eframe::egui::{self, Color32, CornerRadius, FontId, Stroke, Vec2};

/// Button styles matching Version 1's `SteamButton`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SteamStyle {
    Brass,
    Green,
    Red,
    Dark,
    Teal,
    Orange,
}

impl SteamStyle {
    fn palette(self) -> (Color32, Color32, Color32, Color32) {
        match self {
            Self::Brass => (C::BR_MID, C::BR_BASE, C::BR_SHINE, C::BG_ABYSS),
            Self::Green => (
                Color32::from_rgb(0x1f, 0x5c, 0x2e),
                Color32::from_rgb(0x2f, 0x85, 0x42),
                C::LED_GREEN,
                Color32::from_rgb(0xf4, 0xf7, 0xd8),
            ),
            Self::Red => (
                Color32::from_rgb(0x6e, 0x1a, 0x12),
                Color32::from_rgb(0x9a, 0x26, 0x18),
                C::LED_HOT,
                Color32::from_rgb(0xff, 0xe8, 0xd8),
            ),
            Self::Dark => (C::BG_CARD, C::BG_HOVER, C::BR_BASE, C::TXT_PARCH),
            Self::Teal => (
                Color32::from_rgb(0x12, 0x4e, 0x46),
                Color32::from_rgb(0x1b, 0x76, 0x6a),
                C::LED_TEAL,
                Color32::from_rgb(0xe8, 0xff, 0xf4),
            ),
            Self::Orange => (C::CU_DARK, C::CU_MID, C::CU_BRIGHT, C::TXT_GOLD),
        }
    }
}

/// Renders a custom beveled steampunk button with metallic highlight.
pub fn steam_button(
    ui: &mut egui::Ui,
    text: &str,
    style: SteamStyle,
    min_size: Vec2,
    enabled: bool,
) -> egui::Response {
    let desired = Vec2::new(min_size.x.max(ui.available_width().min(min_size.x)), min_size.y);
    let sense = if enabled {
        egui::Sense::click()
    } else {
        egui::Sense::hover()
    };
    let (rect, response) = ui.allocate_exact_size(desired, sense);
    let painter = ui.painter();

    let (fill, hover_fill, border, text_color) = style.palette();
    let bg = if !enabled {
        C::BG_MID
    } else if response.is_pointer_button_down_on() {
        fill.linear_multiply(0.85)
    } else if response.hovered() {
        hover_fill
    } else {
        fill
    };

    let stroke_col = if !enabled {
        C::BR_SHADOW
    } else if response.hovered() {
        border
    } else {
        C::BR_MID
    };

    let txt_col = if enabled { text_color } else { C::TXT_FADED };

    painter.rect_filled(rect, CornerRadius::same(4), bg);
    painter.rect_stroke(rect, CornerRadius::same(4), Stroke::new(1.3_f32, stroke_col), egui::StrokeKind::Inside);

    // Top specular brass highlight
    if enabled {
        painter.line_segment(
            [
                rect.left_top() + Vec2::new(4.0, 2.0),
                rect.right_top() + Vec2::new(-4.0, 2.0),
            ],
            Stroke::new(1.0_f32, Color32::from_rgba_unmultiplied(255, 232, 140, 65)),
        );
    }

    painter.text(
        rect.center(),
        egui::Align2::CENTER_CENTER,
        text,
        FontId::proportional(11.5),
        txt_col,
    );

    response
}
