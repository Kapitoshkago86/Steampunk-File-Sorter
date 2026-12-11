use crate::domain::entities::LocomotiveState;
use crate::presentation::theme::{C, draw_rivet};
use chrono::Local;
use eframe::egui::{self, Color32, CornerRadius, FontId, Pos2, Stroke, Vec2};

#[derive(Debug, Clone)]
struct ChuffPuff {
    x: f32,
    y: f32,
    vx: f32,
    vy: f32,
    radius: f32,
    life: f32,
    max_life: f32,
    is_steam: bool,
}

/// Detailed Victorian steam locomotive with coal tender, glowing firebox, mahogany cab `"427"`,
/// riveted boiler, swinging brass bell, 4 spoked wheels with counterweights & coupling rods,
/// steam cylinder/piston, brake shoes, headlamp beam, and 3 bottom-right 7-segment instruments.
pub struct LocomotiveBar {
    wheel_angle: f32,
    bell_phase: f32,
    puffs: Vec<ChuffPuff>,
    puff_accum: f32,
    seed: u32,
}

impl Default for LocomotiveBar {
    fn default() -> Self {
        Self {
            wheel_angle: 0.0,
            bell_phase: 0.0,
            puffs: Vec::new(),
            puff_accum: 0.0,
            seed: 427,
        }
    }
}

impl LocomotiveBar {
    fn rand01(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        ((self.seed >> 16) as f32) / 65535.0
    }

    pub fn show(
        &mut self,
        ui: &mut egui::Ui,
        progress_01: f32,
        state: LocomotiveState,
        eta_seconds: Option<u64>,
        animations_enabled: bool,
        dt: f32,
    ) {
        let clamped = progress_01.clamp(0.0, 1.0);
        let dt = dt.min(0.1);

        if animations_enabled {
            let speed_mul = match state {
                LocomotiveState::Running => 6.2,
                LocomotiveState::Paused => 0.8,
                LocomotiveState::Stopping => 1.8,
                LocomotiveState::Cold | LocomotiveState::Complete => 0.0,
            };
            self.wheel_angle += dt * speed_mul;
            if matches!(state, LocomotiveState::Running | LocomotiveState::Complete) {
                self.bell_phase += dt * 7.5;
            }

            let puff_rate = match state {
                LocomotiveState::Running => 20.0,
                LocomotiveState::Paused => 5.0,
                LocomotiveState::Stopping => 8.0,
                LocomotiveState::Complete => 4.0,
                LocomotiveState::Cold => 0.0,
            };
            self.puff_accum += dt * puff_rate;
        } else {
            self.puffs.clear();
        }

        let total_w = ui.available_width().max(420.0);
        let gauges_w = 278.0_f32;
        let track_w = (total_w - gauges_w - 12.0).max(220.0);
        let bar_h = 88.0_f32;

        ui.horizontal(|ui| {
            let (rect, _) = ui.allocate_exact_size(Vec2::new(track_w, bar_h), egui::Sense::hover());
            let painter = ui.painter();
            painter.rect_filled(rect, CornerRadius::same(4), C::BG_ABYSS);
            painter.rect_stroke(
                rect,
                CornerRadius::same(4),
                Stroke::new(1.4_f32, C::BR_MID),
                egui::StrokeKind::Inside,
            );

            // Rails & wooden sleepers
            let rail_y = rect.bottom() - 13.0;
            let mut sx = rect.left() + 8.0;
            while sx < rect.right() - 10.0 {
                painter.rect_filled(
                    egui::Rect::from_min_size(Pos2::new(sx, rail_y + 1.0), Vec2::new(9.0, 5.0)),
                    1.0,
                    Color32::from_rgb(0x3a, 0x20, 0x0e),
                );
                sx += 19.0;
            }
            painter.line_segment(
                [Pos2::new(rect.left() + 6.0, rail_y), Pos2::new(rect.right() - 6.0, rail_y)],
                Stroke::new(2.6_f32, C::BR_BASE),
            );

            // Locomotive + Tender total width ~ 148px
            let loco_min_x = rect.left() + 14.0;
            let loco_max_x = (rect.right() - 160.0).max(loco_min_x + 20.0);
            let origin_x = loco_min_x + (loco_max_x - loco_min_x) * clamped;
            let bounce = if animations_enabled && state == LocomotiveState::Running {
                (self.wheel_angle * 2.0).sin() * 1.1
            } else {
                0.0
            };

            if clamped > 0.01 {
                painter.line_segment(
                    [Pos2::new(rect.left() + 6.0, rail_y), Pos2::new(origin_x + 70.0, rail_y)],
                    Stroke::new(3.0_f32, C::LED_AMBER),
                );
            }

            // Coal tender starts at origin_x; engine cab starts at origin_x + 40
            let engine_x = origin_x + 40.0;
            let chimney_top = Pos2::new(engine_x + 76.0, rail_y - 58.0 + bounce);
            let cylinder_exhaust = Pos2::new(engine_x + 74.0, rail_y - 12.0 + bounce);

            if animations_enabled {
                while self.puff_accum >= 1.0 && self.puffs.len() < 70 {
                    self.puff_accum -= 1.0;
                    let r = self.rand01();
                    let is_steam = r > 0.72;
                    let spawn_pos = if is_steam { cylinder_exhaust } else { chimney_top };
                    let vx = if is_steam {
                        -18.0 - self.rand01() * 14.0
                    } else {
                        -30.0 - self.rand01() * 20.0
                    };
                    let vy = if is_steam {
                        -6.0 - self.rand01() * 8.0
                    } else {
                        -16.0 - self.rand01() * 14.0
                    };
                    let radius = 3.5 + self.rand01() * 3.5;
                    let max_life = 0.8 + self.rand01() * 0.6;
                    self.puffs.push(ChuffPuff {
                        x: spawn_pos.x + (r - 0.5) * 4.0,
                        y: spawn_pos.y,
                        vx,
                        vy,
                        radius,
                        life: 0.0,
                        max_life,
                        is_steam,
                    });
                }
            }
            for p in &mut self.puffs {
                p.life += dt;
                p.x += p.vx * dt;
                p.y += p.vy * dt;
                p.radius += dt * 7.2;
            }
            self.puffs
                .retain(|p| p.life < p.max_life && p.x > rect.left() + 4.0 && p.y > rect.top() + 2.0);
            for p in &self.puffs {
                let alpha = ((1.0 - p.life / p.max_life) * if p.is_steam { 125.0 } else { 95.0 }) as u8;
                let col = if p.is_steam {
                    Color32::from_rgba_unmultiplied(240, 232, 220, alpha)
                } else {
                    Color32::from_rgba_unmultiplied(150, 138, 128, alpha)
                };
                painter.circle_filled(Pos2::new(p.x, p.y), p.radius, col);
            }

            // Headlamp beam + dust motes
            if matches!(state, LocomotiveState::Running | LocomotiveState::Complete) {
                let lamp = Pos2::new(engine_x + 92.0, rail_y - 36.0 + bounce);
                let beam_end_x = (lamp.x + 95.0).min(rect.right() - 6.0);
                painter.add(egui::Shape::convex_polygon(
                    vec![
                        lamp,
                        Pos2::new(beam_end_x, lamp.y - 18.0),
                        Pos2::new(beam_end_x, lamp.y + 20.0),
                    ],
                    Color32::from_rgba_unmultiplied(255, 224, 110, 42),
                    Stroke::NONE,
                ));
                painter.circle_filled(lamp, 4.2, C::BR_GLOW);
            }

            // --- COAL TENDER (rear) ---
            let tender_rect = egui::Rect::from_min_size(
                Pos2::new(origin_x, rail_y - 34.0 + bounce),
                Vec2::new(34.0, 21.0),
            );
            painter.rect_filled(tender_rect, CornerRadius::same(2), Color32::from_rgb(0x32, 0x18, 0x0a));
            painter.rect_stroke(
                tender_rect,
                CornerRadius::same(2),
                Stroke::new(1.2_f32, C::BR_MID),
                egui::StrokeKind::Inside,
            );
            // Coal heap
            painter.add(egui::Shape::convex_polygon(
                vec![
                    Pos2::new(origin_x + 3.0, rail_y - 34.0 + bounce),
                    Pos2::new(origin_x + 12.0, rail_y - 42.0 + bounce),
                    Pos2::new(origin_x + 24.0, rail_y - 41.0 + bounce),
                    Pos2::new(origin_x + 32.0, rail_y - 34.0 + bounce),
                ],
                Color32::from_rgb(0x18, 0x14, 0x12),
                Stroke::new(0.8_f32, C::BR_DARK),
            ));
            // Coupling bar between tender & cab
            painter.line_segment(
                [
                    Pos2::new(origin_x + 34.0, rail_y - 17.0 + bounce),
                    Pos2::new(engine_x, rail_y - 17.0 + bounce),
                ],
                Stroke::new(2.4_f32, C::BR_BASE),
            );
            // Glowing flickering firebox between tender and cab
            if state != LocomotiveState::Cold {
                let flicker = (self.wheel_angle * 5.0).sin() * 0.25 + 0.75;
                let fire_pos = Pos2::new(engine_x + 2.0, rail_y - 21.0 + bounce);
                painter.circle_filled(
                    fire_pos,
                    7.0 * flicker,
                    Color32::from_rgba_unmultiplied(255, 110, 20, 120),
                );
                painter.circle_filled(fire_pos, 3.6, C::BR_SHINE);
            }
            // Tender wheels
            for twx in [origin_x + 9.0, origin_x + 25.0] {
                let wc = Pos2::new(twx, rail_y - 7.0);
                painter.circle_filled(wc, 6.2, C::BG_DARK);
                painter.circle_stroke(wc, 6.2, Stroke::new(1.6_f32, C::BR_BASE));
                draw_rivet(painter, wc, 1.8);
            }

            // --- MAHOGANY CAB ---
            let cab = egui::Rect::from_min_size(
                Pos2::new(engine_x, rail_y - 50.0 + bounce),
                Vec2::new(34.0, 36.0),
            );
            painter.rect_filled(cab, CornerRadius::same(2), Color32::from_rgb(0x46, 0x1d, 0x0c));
            painter.rect_stroke(
                cab,
                CornerRadius::same(2),
                Stroke::new(1.4_f32, C::BR_BASE),
                egui::StrokeKind::Inside,
            );
            // Cab roof overhang
            painter.rect_filled(
                egui::Rect::from_min_size(Pos2::new(engine_x - 4.0, rail_y - 54.0 + bounce), Vec2::new(42.0, 5.0)),
                2.0,
                C::CU_MID,
            );
            // 2 framed cab windows
            let win_col = if matches!(state, LocomotiveState::Running | LocomotiveState::Complete) {
                C::LED_AMBER
            } else {
                C::BG_ABYSS
            };
            for wx in [engine_x + 5.0, engine_x + 19.0] {
                let wr = egui::Rect::from_min_size(Pos2::new(wx, rail_y - 44.0 + bounce), Vec2::new(10.0, 12.0));
                painter.rect_filled(wr, 1.5, win_col);
                painter.rect_stroke(wr, 1.5, Stroke::new(1.0_f32, C::BR_LIGHT), egui::StrokeKind::Inside);
            }
            // Brass number plate "427"
            painter.text(
                Pos2::new(engine_x + 17.0, rail_y - 23.0 + bounce),
                egui::Align2::CENTER_CENTER,
                "427",
                FontId::monospace(8.5),
                C::TXT_GOLD,
            );

            // --- RIVETED BOILER ---
            let boiler = egui::Rect::from_min_size(
                Pos2::new(engine_x + 34.0, rail_y - 42.0 + bounce),
                Vec2::new(56.0, 27.0),
            );
            painter.rect_filled(boiler, CornerRadius::same(3), Color32::from_rgb(0x28, 0x16, 0x0a));
            painter.rect_stroke(
                boiler,
                CornerRadius::same(3),
                Stroke::new(1.4_f32, C::CU_MID),
                egui::StrokeKind::Inside,
            );
            for bx in [engine_x + 45.0, engine_x + 59.0, engine_x + 73.0] {
                painter.line_segment(
                    [Pos2::new(bx, rail_y - 42.0 + bounce), Pos2::new(bx, rail_y - 15.0 + bounce)],
                    Stroke::new(2.0_f32, C::BR_BASE),
                );
            }

            // Steam dome, sand dome, swinging brass bell & balloon chimney
            painter.circle_filled(Pos2::new(engine_x + 44.0, rail_y - 44.0 + bounce), 6.0, C::BR_BASE);
            painter.circle_filled(Pos2::new(engine_x + 57.0, rail_y - 43.0 + bounce), 4.5, C::CU_LIGHT);
            // Swinging bell
            let bell_pivot = Pos2::new(engine_x + 66.0, rail_y - 47.0 + bounce);
            let bell_sway = self.bell_phase.sin() * 2.5;
            painter.line_segment(
                [bell_pivot, Pos2::new(bell_pivot.x + bell_sway, bell_pivot.y + 4.5)],
                Stroke::new(2.2_f32, C::BR_SHINE),
            );
            // Chimney
            let chimney = egui::Rect::from_min_size(
                Pos2::new(engine_x + 71.0, rail_y - 59.0 + bounce),
                Vec2::new(10.0, 18.0),
            );
            painter.rect_filled(chimney, 1.5, C::CU_DARK);
            painter.rect_stroke(chimney, 1.5, Stroke::new(1.0_f32, C::BR_BASE), egui::StrokeKind::Inside);
            painter.rect_filled(
                egui::Rect::from_min_size(Pos2::new(engine_x + 69.0, rail_y - 61.0 + bounce), Vec2::new(14.0, 4.0)),
                1.5,
                C::BR_BASE,
            );

            // Steam cylinder & cowcatcher
            let cyl = egui::Rect::from_min_size(
                Pos2::new(engine_x + 74.0, rail_y - 19.0 + bounce),
                Vec2::new(14.0, 10.0),
            );
            painter.rect_filled(cyl, 2.0, C::CU_MID);
            painter.rect_stroke(cyl, 2.0, Stroke::new(1.0_f32, C::BR_BASE), egui::StrokeKind::Inside);

            painter.add(egui::Shape::convex_polygon(
                vec![
                    Pos2::new(engine_x + 90.0, rail_y - 16.0 + bounce),
                    Pos2::new(engine_x + 102.0, rail_y - 2.0),
                    Pos2::new(engine_x + 90.0, rail_y - 2.0),
                ],
                C::CU_MID,
                Stroke::new(1.0_f32, C::BR_DARK),
            ));

            // 4 spoked drive wheels + coupling rod + clamping brake shoes on Pause/Stopping
            let wheel_centers = [
                Pos2::new(engine_x + 12.0, rail_y - 9.0),
                Pos2::new(engine_x + 32.0, rail_y - 9.0),
                Pos2::new(engine_x + 52.0, rail_y - 9.0),
                Pos2::new(engine_x + 72.0, rail_y - 9.0),
            ];
            let mut rod_pins = [Pos2::ZERO; 4];
            let braking = matches!(state, LocomotiveState::Paused | LocomotiveState::Stopping);
            for (idx, wc) in wheel_centers.iter().enumerate() {
                painter.circle_filled(*wc, 8.2, C::BG_DARK);
                painter.circle_stroke(*wc, 8.2, Stroke::new(2.0_f32, C::BR_LIGHT));
                for s in 0..6 {
                    let a = self.wheel_angle + (s as f32) * (std::f32::consts::TAU / 6.0);
                    painter.line_segment(
                        [*wc, *wc + Vec2::angled(a) * 7.2],
                        Stroke::new(1.0_f32, C::BR_MID),
                    );
                }
                let pin = *wc + Vec2::angled(self.wheel_angle) * 4.5;
                rod_pins[idx] = pin;
                if braking {
                    painter.line_segment(
                        [*wc + Vec2::new(-8.5, -4.0), *wc + Vec2::new(-8.5, 4.0)],
                        Stroke::new(2.4_f32, C::LED_HOT),
                    );
                }
                draw_rivet(painter, *wc, 2.1);
            }
            for pair in rod_pins.windows(2) {
                painter.line_segment([pair[0], pair[1]], Stroke::new(2.2_f32, C::CU_BRIGHT));
            }
            // Piston rod from front wheel pin into cylinder
            painter.line_segment(
                [rod_pins[3], Pos2::new(engine_x + 80.0, rail_y - 14.0 + bounce)],
                Stroke::new(1.8_f32, C::BR_SHINE),
            );

            // Right: 3 digital steampunk instruments (ХОД РЕЙСА, ДО СТАНЦИИ, ХРОНОМЕТР)
            ui.vertical(|ui| {
                ui.set_width(gauges_w);
                ui.horizontal(|ui| {
                    draw_instrument_tile(
                        ui,
                        "ХОД РЕЙСА",
                        &format!("{:.1}%", clamped * 100.0),
                        C::LED_AMBER,
                        86.0,
                    );
                    let eta_text = match eta_seconds {
                        Some(secs) => {
                            let h = secs / 3600;
                            let m = (secs % 3600) / 60;
                            let s = secs % 60;
                            format!("{h:02}:{m:02}:{s:02}")
                        }
                        None => "--:--:--".to_owned(),
                    };
                    draw_instrument_tile(ui, "ДО СТАНЦИИ", &eta_text, C::LED_TEAL, 90.0);
                    let now = Local::now();
                    draw_instrument_tile(
                        ui,
                        "ХРОНОМЕТР",
                        &now.format("%H:%M:%S").to_string(),
                        C::TXT_GOLD,
                        90.0,
                    );
                });
                let date_line = Local::now().format("ДАТА: %d | %m | %Y").to_string();
                ui.centered_and_justified(|ui| {
                    ui.label(
                        egui::RichText::new(date_line)
                            .monospace()
                            .size(10.0)
                            .color(C::TXT_CREAM),
                    );
                });
            });
        });
    }
}

fn draw_instrument_tile(ui: &mut egui::Ui, caption: &str, value: &str, color: Color32, width: f32) {
    let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 56.0), egui::Sense::hover());
    let painter = ui.painter();
    painter.rect_filled(rect, CornerRadius::same(4), C::BG_ABYSS);
    painter.rect_stroke(
        rect,
        CornerRadius::same(4),
        Stroke::new(1.2_f32, C::BR_MID),
        egui::StrokeKind::Inside,
    );
    painter.text(
        Pos2::new(rect.center().x, rect.top() + 11.0),
        egui::Align2::CENTER_CENTER,
        caption,
        FontId::proportional(8.8),
        C::TXT_DIM,
    );
    painter.text(
        Pos2::new(rect.center().x, rect.center().y + 7.0),
        egui::Align2::CENTER_CENTER,
        value,
        FontId::monospace(14.0),
        color,
    );
}
