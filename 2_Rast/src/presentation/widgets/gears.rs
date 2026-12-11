use crate::presentation::theme::C;
use eframe::egui::{self, Color32, Pos2, Stroke, Vec2};
use std::f32::consts::TAU;

/// Style and interaction definition for an animated interlocking steampunk gear.
#[derive(Debug, Clone, Copy)]
pub struct GearSpec {
    pub radius: f32,
    pub teeth: usize,
    pub speed_rad: f32,
    pub is_copper: bool,
    pub tooltip: &'static str,
}

/// Draws a detailed rotating gear with teeth, rim, 5 spokes, and brass axle, returning click response.
pub fn draw_gear(
    ui: &mut egui::Ui,
    center: Pos2,
    spec: GearSpec,
    time_secs: f64,
    id_salt: &str,
) -> egui::Response {
    let hit_rect = egui::Rect::from_center_size(center, Vec2::splat(spec.radius * 2.25));
    let response = ui.interact(hit_rect, ui.make_persistent_id(id_salt), egui::Sense::click());
    let hovered = response.hovered();

    let angle = (time_secs as f32) * spec.speed_rad;
    let painter = ui.painter();

    let (base, light, dark) = if spec.is_copper {
        (C::CU_MID, C::CU_BRIGHT, C::CU_DARK)
    } else {
        (C::BR_BASE, C::BR_SHINE, C::BR_DARK)
    };

    if hovered {
        painter.circle_filled(
            center,
            spec.radius * 1.18,
            Color32::from_rgba_unmultiplied(C::BR_GLOW.r(), C::BR_GLOW.g(), C::BR_GLOW.b(), 36),
        );
    }

    // Build outer gear tooth polygon
    let outer_r = spec.radius;
    let inner_r = spec.radius * 0.80;
    let step = TAU / (spec.teeth as f32);
    let mut points = Vec::with_capacity(spec.teeth * 4);

    for i in 0..spec.teeth {
        let a0 = angle + (i as f32) * step;
        let a1 = a0 + step * 0.18;
        let a2 = a0 + step * 0.48;
        let a3 = a0 + step * 0.66;

        points.push(center + Vec2::angled(a0) * inner_r);
        points.push(center + Vec2::angled(a1) * outer_r);
        points.push(center + Vec2::angled(a2) * outer_r);
        points.push(center + Vec2::angled(a3) * inner_r);
    }

    painter.add(egui::Shape::convex_polygon(
        points,
        if hovered { light } else { base },
        Stroke::new(1.0_f32, dark),
    ));

    // Inner hollow cutout + spokes
    let cutout_r = spec.radius * 0.54;
    painter.circle_filled(center, cutout_r, C::BG_ABYSS);
    painter.circle_stroke(center, cutout_r, Stroke::new(1.2_f32, dark));

    let spoke_count = 5_usize;
    for s in 0..spoke_count {
        let sa = angle + (s as f32) * (TAU / spoke_count as f32);
        painter.line_segment(
            [center, center + Vec2::angled(sa) * cutout_r],
            Stroke::new((spec.radius * 0.14).max(2.0), base),
        );
    }

    // Center hub + axle rivet
    painter.circle_filled(center, spec.radius * 0.24, light);
    painter.circle_stroke(center, spec.radius * 0.24, Stroke::new(1.0_f32, dark));
    painter.circle_filled(center, spec.radius * 0.10, C::BG_DEEP);

    if hovered {
        response.clone().on_hover_text(spec.tooltip)
    } else {
        response
    }
}
