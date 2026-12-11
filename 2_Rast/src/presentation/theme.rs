use eframe::egui::{self, Color32, CornerRadius, FontData, FontDefinitions, FontFamily, Pos2, Rect, Stroke, Vec2};
use std::sync::Arc;

/// Exact Steampunk color palette ported 1:1 from Version 1 (`src/presentation/gui/theme.py`).
pub struct C;

impl C {
    // Backgrounds
    pub const BG_ABYSS: Color32 = Color32::from_rgb(0x0d, 0x08, 0x04);
    pub const BG_DEEP: Color32 = Color32::from_rgb(0x15, 0x0c, 0x04);
    pub const BG_DARK: Color32 = Color32::from_rgb(0x1e, 0x10, 0x06);
    pub const BG_MID: Color32 = Color32::from_rgb(0x2c, 0x16, 0x08);
    pub const BG_PANEL: Color32 = Color32::from_rgb(0x38, 0x18, 0x0a);
    pub const BG_CARD: Color32 = Color32::from_rgb(0x42, 0x1c, 0x0c);
    pub const BG_HOVER: Color32 = Color32::from_rgb(0x50, 0x22, 0x0e);

    // Brass
    pub const BR_SHADOW: Color32 = Color32::from_rgb(0x2a, 0x1c, 0x06);
    pub const BR_DARK: Color32 = Color32::from_rgb(0x4a, 0x30, 0x08);
    pub const BR_MID: Color32 = Color32::from_rgb(0x7a, 0x50, 0x10);
    pub const BR_BASE: Color32 = Color32::from_rgb(0xc8, 0x90, 0x20);
    pub const BR_LIGHT: Color32 = Color32::from_rgb(0xe8, 0xc0, 0x30);
    pub const BR_SHINE: Color32 = Color32::from_rgb(0xf8, 0xe0, 0x40);
    pub const BR_GLOW: Color32 = Color32::from_rgb(0xff, 0xe8, 0x78);

    // Copper
    pub const CU_DARK: Color32 = Color32::from_rgb(0x7a, 0x3a, 0x10);
    pub const CU_MID: Color32 = Color32::from_rgb(0xb8, 0x58, 0x20);
    pub const CU_LIGHT: Color32 = Color32::from_rgb(0xe0, 0x78, 0x30);
    pub const CU_BRIGHT: Color32 = Color32::from_rgb(0xf0, 0x98, 0x40);

    // Text
    pub const TXT_GOLD: Color32 = Color32::from_rgb(0xf5, 0xe0, 0x60);
    pub const TXT_PARCH: Color32 = Color32::from_rgb(0xe8, 0xc8, 0x78);
    pub const TXT_CREAM: Color32 = Color32::from_rgb(0xd0, 0xa8, 0x58);
    pub const TXT_DIM: Color32 = Color32::from_rgb(0x90, 0x70, 0x40);
    pub const TXT_FADED: Color32 = Color32::from_rgb(0x60, 0x48, 0x28);

    // LEDs
    pub const LED_HOT: Color32 = Color32::from_rgb(0xff, 0x3a, 0x10);
    pub const LED_WARM: Color32 = Color32::from_rgb(0xff, 0x88, 0x20);
    pub const LED_AMBER: Color32 = Color32::from_rgb(0xff, 0xb8, 0x30);
    pub const LED_LIME: Color32 = Color32::from_rgb(0x80, 0xe8, 0x20);
    pub const LED_GREEN: Color32 = Color32::from_rgb(0x30, 0xd0, 0x60);
    pub const LED_TEAL: Color32 = Color32::from_rgb(0x20, 0xc8, 0xa0);
    pub const LED_BLUE: Color32 = Color32::from_rgb(0x40, 0x90, 0xe0);
    pub const LED_PURPLE: Color32 = Color32::from_rgb(0x90, 0x40, 0xd0);

    // Steam
    pub const STEAM1: Color32 = Color32::from_rgba_premultiplied(220, 200, 180, 80);
    pub const STEAM2: Color32 = Color32::from_rgba_premultiplied(200, 180, 160, 50);
}

/// Applies steampunk dark espresso & brass visuals and loads Cyrillic fonts (Georgia / Courier New).
pub fn configure_steampunk_style(ctx: &egui::Context) {
    load_windows_fonts(ctx);

    let mut visuals = egui::Visuals::dark();
    visuals.window_fill = C::BG_DEEP;
    visuals.panel_fill = C::BG_DEEP;
    visuals.faint_bg_color = C::BG_DARK;
    visuals.extreme_bg_color = C::BG_ABYSS;
    visuals.code_bg_color = C::BG_ABYSS;

    visuals.widgets.noninteractive.bg_fill = C::BG_PANEL;
    visuals.widgets.noninteractive.bg_stroke = Stroke::new(1.0_f32, C::BR_DARK);
    visuals.widgets.noninteractive.fg_stroke = Stroke::new(1.0_f32, C::TXT_PARCH);
    visuals.widgets.noninteractive.corner_radius = CornerRadius::same(4);

    visuals.widgets.inactive.bg_fill = C::BG_CARD;
    visuals.widgets.inactive.bg_stroke = Stroke::new(1.0_f32, C::BR_MID);
    visuals.widgets.inactive.fg_stroke = Stroke::new(1.0_f32, C::TXT_GOLD);
    visuals.widgets.inactive.corner_radius = CornerRadius::same(4);

    visuals.widgets.hovered.bg_fill = C::BG_HOVER;
    visuals.widgets.hovered.bg_stroke = Stroke::new(1.2_f32, C::BR_BASE);
    visuals.widgets.hovered.fg_stroke = Stroke::new(1.0_f32, C::BR_GLOW);

    visuals.widgets.active.bg_fill = C::BR_DARK;
    visuals.widgets.active.bg_stroke = Stroke::new(1.5_f32, C::BR_LIGHT);
    visuals.widgets.active.fg_stroke = Stroke::new(1.0_f32, C::TXT_GOLD);

    visuals.selection.bg_fill = C::CU_MID;
    visuals.selection.stroke = Stroke::new(1.0_f32, C::BR_LIGHT);
    visuals.window_stroke = Stroke::new(2.0_f32, C::BR_BASE);
    visuals.window_corner_radius = CornerRadius::same(6);

    ctx.set_visuals(visuals);
}

fn load_windows_fonts(ctx: &egui::Context) {
    let mut fonts = FontDefinitions::default();
    let candidates = [
        ("georgia", r"C:\Windows\Fonts\georgia.ttf", FontFamily::Proportional),
        ("segoeui", r"C:\Windows\Fonts\segoeui.ttf", FontFamily::Proportional),
        ("cour", r"C:\Windows\Fonts\cour.ttf", FontFamily::Monospace),
        ("consolas", r"C:\Windows\Fonts\consola.ttf", FontFamily::Monospace),
    ];

    for (name, path, family) in candidates {
        if let Ok(bytes) = std::fs::read(path) {
            fonts
                .font_data
                .insert(name.to_owned(), Arc::new(FontData::from_owned(bytes)));
            fonts
                .families
                .entry(family)
                .or_default()
                .insert(0, name.to_owned());
        }
    }
    ctx.set_fonts(fonts);
}

/// Draws a riveted brass-bordered steampunk card container and runs `add_contents` inside it.
pub fn brass_panel<R>(
    ui: &mut egui::Ui,
    title: Option<&str>,
    add_contents: impl FnOnce(&mut egui::Ui) -> R,
) -> R {
    let frame = egui::Frame::new()
        .fill(C::BG_DARK)
        .stroke(Stroke::new(1.5_f32, C::BR_MID))
        .corner_radius(CornerRadius::same(5))
        .inner_margin(egui::Margin::symmetric(10, 8));

    let resp = frame.show(ui, |ui| {
        if let Some(title_text) = title {
            draw_section_header(ui, title_text);
            ui.add_space(4.0);
        }
        add_contents(ui)
    });

    // Corner slotted brass screws & Victorian filigree
    let rect = resp.response.rect;
    let painter = ui.painter();
    draw_victorian_corners(painter, rect, C::BR_MID);
    let offset = 6.5_f32;
    for pos in [
        Pos2::new(rect.left() + offset, rect.top() + offset),
        Pos2::new(rect.right() - offset, rect.top() + offset),
        Pos2::new(rect.left() + offset, rect.bottom() - offset),
        Pos2::new(rect.right() - offset, rect.bottom() - offset),
    ] {
        draw_slotted_screw(painter, pos, 2.5);
    }

    resp.inner
}

/// Draws a Victorian chassis backdrop with 32px technical grid, top gas-lamp glow, and verdigris patina.
pub fn draw_chassis_background(painter: &egui::Painter, rect: Rect) {
    painter.rect_filled(rect, 0.0, C::BG_DEEP);

    // Subtle 32px Victorian engineering grid
    let grid_col = Color32::from_rgba_unmultiplied(0x50, 0x30, 0x10, 22);
    let mut x = rect.left();
    while x < rect.right() {
        painter.line_segment(
            [Pos2::new(x, rect.top()), Pos2::new(x, rect.bottom())],
            Stroke::new(1.0_f32, grid_col),
        );
        x += 32.0;
    }
    let mut y = rect.top();
    while y < rect.bottom() {
        painter.line_segment(
            [Pos2::new(rect.left(), y), Pos2::new(rect.right(), y)],
            Stroke::new(1.0_f32, grid_col),
        );
        y += 32.0;
    }

    // Subtle verdigris copper patina glow in bottom corners
    let patina = Color32::from_rgba_unmultiplied(0x20, 0x70, 0x58, 18);
    painter.circle_filled(Pos2::new(rect.left() + 40.0, rect.bottom() - 40.0), 140.0, patina);
    painter.circle_filled(Pos2::new(rect.right() - 40.0, rect.bottom() - 40.0), 140.0, patina);
}

/// Draws Victorian filigree corner brackets inside `rect`.
pub fn draw_victorian_corners(painter: &egui::Painter, rect: Rect, color: Color32) {
    let len = 10.0_f32;
    let stroke = Stroke::new(1.1_f32, color);
    let corners = [
        (rect.left_top() + Vec2::new(2.0, 2.0), Vec2::new(1.0, 0.0), Vec2::new(0.0, 1.0)),
        (rect.right_top() + Vec2::new(-2.0, 2.0), Vec2::new(-1.0, 0.0), Vec2::new(0.0, 1.0)),
        (rect.left_bottom() + Vec2::new(2.0, -2.0), Vec2::new(1.0, 0.0), Vec2::new(0.0, -1.0)),
        (rect.right_bottom() + Vec2::new(-2.0, -2.0), Vec2::new(-1.0, 0.0), Vec2::new(0.0, -1.0)),
    ];
    for (p, dx, dy) in corners {
        painter.line_segment([p, p + dx * len], stroke);
        painter.line_segment([p, p + dy * len], stroke);
    }
}

/// Draws a slotted brass screw head with metallic highlight and diagonal slot.
pub fn draw_slotted_screw(painter: &egui::Painter, center: Pos2, radius: f32) {
    draw_rivet(painter, center, radius);
    let d = radius * 0.65;
    painter.line_segment(
        [center - Vec2::new(d, d), center + Vec2::new(d, d)],
        Stroke::new(0.8_f32, C::BG_ABYSS),
    );
}

/// Draws a single metallic brass rivet with highlight and slot.
pub fn draw_rivet(painter: &egui::Painter, center: Pos2, radius: f32) {
    painter.circle_filled(center + Vec2::new(0.6, 0.8), radius, C::BG_ABYSS);
    painter.circle_filled(center, radius, C::BR_BASE);
    painter.circle_stroke(center, radius, Stroke::new(0.7_f32, C::BR_DARK));
    painter.circle_filled(center - Vec2::new(radius * 0.28, radius * 0.28), radius * 0.35, C::BR_GLOW);
}

/// Draws a riveted section header bar matching Version 1's `RivetedSectionHeader`.
pub fn draw_section_header(ui: &mut egui::Ui, title: &str) {
    let width = ui.available_width().max(60.0);
    let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 22.0), egui::Sense::hover());
    let painter = ui.painter();
    painter.rect_filled(rect, CornerRadius::same(3), C::BG_PANEL);
    painter.rect_stroke(
        rect,
        CornerRadius::same(3),
        Stroke::new(1.0_f32, C::BR_MID),
        egui::StrokeKind::Inside,
    );
    draw_rivet(painter, Pos2::new(rect.left() + 8.0, rect.center().y), 2.2);
    draw_rivet(painter, Pos2::new(rect.right() - 8.0, rect.center().y), 2.2);

    painter.text(
        rect.center(),
        egui::Align2::CENTER_CENTER,
        title,
        egui::FontId::proportional(11.5),
        C::TXT_GOLD,
    );
}

/// Draws a horizontal copper pipe divider.
pub fn draw_copper_divider(ui: &mut egui::Ui) {
    let width = ui.available_width().max(40.0);
    let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 8.0), egui::Sense::hover());
    let painter = ui.painter();
    let y = rect.center().y;
    painter.line_segment(
        [Pos2::new(rect.left() + 4.0, y), Pos2::new(rect.right() - 4.0, y)],
        Stroke::new(3.0_f32, C::CU_DARK),
    );
    painter.line_segment(
        [Pos2::new(rect.left() + 4.0, y - 0.7), Pos2::new(rect.right() - 4.0, y - 0.7)],
        Stroke::new(1.0_f32, C::CU_LIGHT),
    );
    draw_rivet(painter, Pos2::new(rect.left() + 6.0, y), 2.5);
    draw_rivet(painter, Pos2::new(rect.right() - 6.0, y), 2.5);
}

/// Formats byte count into compact human-readable Russian string.
#[must_use]
pub fn format_bytes(bytes: u64) -> String {
    const KB: f64 = 1024.0;
    const MB: f64 = KB * 1024.0;
    const GB: f64 = MB * 1024.0;
    let b = bytes as f64;
    if b >= GB {
        format!("{:.2} ГБ", b / GB)
    } else if b >= MB {
        format!("{:.1} МБ", b / MB)
    } else if b >= KB {
        format!("{:.0} КБ", b / KB)
    } else {
        format!("{bytes} Б")
    }
}

/// Paints a small glowing LED indicator dot.
pub fn draw_led_dot(painter: &egui::Painter, center: Pos2, radius: f32, color: Color32, lit: bool) {
    if lit {
        painter.circle_filled(center, radius * 1.9, Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), 45));
        painter.circle_filled(center, radius, color);
        painter.circle_filled(center - Vec2::new(radius * 0.28, radius * 0.28), radius * 0.35, Color32::WHITE);
    } else {
        painter.circle_filled(center, radius, C::BG_ABYSS);
        painter.circle_stroke(center, radius, Stroke::new(1.0_f32, C::BR_DARK));
    }
}

/// Helper to create a `Rect` safely without unused warnings.
#[must_use]
pub fn padded_rect(rect: Rect, pad: f32) -> Rect {
    rect.shrink(pad)
}
