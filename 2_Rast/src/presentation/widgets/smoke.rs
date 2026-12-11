use crate::presentation::theme::{C, draw_rivet};
use eframe::egui::{self, Color32, Pos2, Stroke, Vec2};

#[derive(Debug, Clone)]
pub struct SmokeParticle {
    pub x: f32,
    pub y: f32,
    pub vx: f32,
    pub vy: f32,
    pub radius: f32,
    pub life: f32,
    pub max_life: f32,
}

/// Dual copper steam manifold row with central red valve wheel and rising steam emitters.
#[derive(Debug, Default)]
pub struct SmokeManifold {
    pub particles: Vec<SmokeParticle>,
    spawn_accum: f32,
    valve_angle: f32,
    seed: u32,
}

impl SmokeManifold {
    fn next_rand(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        ((self.seed >> 16) as f32) / 65535.0
    }

    pub fn update(&mut self, dt: f32, steaming: bool, width: f32) {
        let dt = dt.min(0.1);
        if steaming {
            self.valve_angle += dt * 1.4;
            self.spawn_accum += dt * 26.0;
            let left_nozzle = width * 0.14;
            let right_nozzle = width * 0.86;
            while self.spawn_accum >= 1.0 && self.particles.len() < 90 {
                self.spawn_accum -= 1.0;
                for nx in [left_nozzle, right_nozzle] {
                    let jitter_x = (self.next_rand() - 0.5) * 8.0;
                    let vx = (self.next_rand() - 0.5) * 14.0;
                    let vy = -18.0 - self.next_rand() * 14.0;
                    let radius = 4.5 + self.next_rand() * 4.5;
                    let max_life = 1.0 + self.next_rand() * 0.7;
                    self.particles.push(SmokeParticle {
                        x: nx + jitter_x,
                        y: 16.0,
                        vx,
                        vy,
                        radius,
                        life: 0.0,
                        max_life,
                    });
                }
            }
        }

        for p in &mut self.particles {
            p.life += dt;
            p.x += p.vx * dt;
            p.y += p.vy * dt;
            p.radius += dt * 6.5;
        }
        self.particles.retain(|p| p.life < p.max_life);
    }

    /// Renders the 36px copper manifold bar with valve wheel and steam particles.
    pub fn show(&mut self, ui: &mut egui::Ui, steaming: bool, animations_enabled: bool, dt: f32) -> bool {
        let width = ui.available_width().max(200.0);
        if animations_enabled {
            self.update(dt, steaming, width);
        } else {
            self.particles.clear();
        }

        let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 34.0), egui::Sense::hover());
        let painter = ui.painter();

        // Main copper manifold pipe
        let y = rect.center().y + 4.0;
        painter.line_segment(
            [Pos2::new(rect.left() + 18.0, y), Pos2::new(rect.right() - 18.0, y)],
            Stroke::new(8.0_f32, C::CU_DARK),
        );
        painter.line_segment(
            [Pos2::new(rect.left() + 18.0, y - 1.5), Pos2::new(rect.right() - 18.0, y - 1.5)],
            Stroke::new(3.0_f32, C::CU_MID),
        );
        painter.line_segment(
            [Pos2::new(rect.left() + 18.0, y - 2.4), Pos2::new(rect.right() - 18.0, y - 2.4)],
            Stroke::new(1.0_f32, C::CU_BRIGHT),
        );

        // Left & right brass nozzles + flanges
        for frac in [0.14_f32, 0.86_f32] {
            let nx = rect.left() + width * frac;
            let flange = egui::Rect::from_center_size(Pos2::new(nx, y), Vec2::new(14.0, 14.0));
            painter.rect_filled(flange, 2.0, C::BR_BASE);
            painter.rect_stroke(flange, 2.0, Stroke::new(1.0_f32, C::BR_DARK), egui::StrokeKind::Inside);

            let chimney = egui::Rect::from_min_size(Pos2::new(nx - 6.0, rect.top() + 4.0), Vec2::new(12.0, 12.0));
            painter.rect_filled(chimney, 2.0, C::CU_MID);
            painter.rect_stroke(chimney, 2.0, Stroke::new(1.0_f32, C::BR_BASE), egui::StrokeKind::Inside);
        }

        // Steam particles rising from nozzles
        for p in &self.particles {
            let t = (p.life / p.max_life).clamp(0.0, 1.0);
            let alpha = ((1.0 - t) * 95.0) as u8;
            painter.circle_filled(
                Pos2::new(rect.left() + p.x, rect.top() + p.y),
                p.radius,
                Color32::from_rgba_unmultiplied(225, 208, 188, alpha),
            );
        }

        // Center clickable red valve wheel
        let valve_center = Pos2::new(rect.center().x, y - 2.0);
        let valve_rect = egui::Rect::from_center_size(valve_center, Vec2::splat(26.0));
        let valve_resp = ui.interact(valve_rect, ui.make_persistent_id("steam_valve"), egui::Sense::click());
        let wheel_color = if valve_resp.hovered() {
            C::LED_WARM
        } else {
            Color32::from_rgb(0xb8, 0x2a, 0x16)
        };
        painter.circle_stroke(valve_center, 11.0, Stroke::new(3.2_f32, wheel_color));
        for i in 0..4 {
            let a = self.valve_angle + (i as f32) * std::f32::consts::FRAC_PI_2;
            painter.line_segment(
                [valve_center, valve_center + Vec2::angled(a) * 10.0],
                Stroke::new(1.8_f32, C::BR_BASE),
            );
        }
        draw_rivet(painter, valve_center, 3.2);

        let clicked = valve_resp.clicked();
        let _ = valve_resp.on_hover_text("Паровой коллектор — нажмите на вентиль для проверки давления");
        clicked
    }
}
