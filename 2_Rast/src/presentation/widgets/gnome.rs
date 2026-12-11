use crate::domain::entities::PipelineStage;
use crate::presentation::theme::C;
use eframe::egui::{self, Color32, CornerRadius, FontId, Pos2, Stroke, TextureHandle, Vec2};

const GNOME_PNG_BYTES: &[u8] = include_bytes!("../../../assets/gnome_assistant.png");

const TOUR_STEPS: &[(&str, &str)] = &[
    (
        "Добро пожаловать в 2 Rast!",
        "Я — Гном-механик! Эта паровая машина переписана на чистом Rust: один автономный .exe, мгновенный старт и минимум RAM.",
    ),
    (
        "Склад отправления",
        "Укажите исходную папку кнопкой «КАРТОТЕКА», выберите диск кнопкой «ТОМ» или просто перетащите папку прямо в окно.",
    ),
    (
        "Архив назначения",
        "Выберите папку приёмки кнопкой «ОТСЕК». Машина не позволит выбрать вложенную в источник папку, чтобы избежать зацикливания.",
    ),
    (
        "Лампы Эдисона",
        "4 стеклянные лампы показывают статус этапов: Опись, Отсев, Уклад и Котёл. Клик по «КОТЁЛ» открывает Паспорт машины.",
    ),
    (
        "Снять опись",
        "Сканирует файлы, использует SQLite WAL-кэш, читает EXIF фото, даты MP4/MOV и сигнатуры ZIP-контейнеров (DOCX/XLSX/EPUB/APK).",
    ),
    (
        "Отсеять двойники",
        "3-этапный поиск дубликатов: размер → первые 8 КБ → многопоточный хэш (xxHash64, SHA-256 или MD5). Удаляет безопасно в Корзину.",
    ),
    (
        "Дать пар · Сортировка",
        "Раскладывает фото/видео по «Год/Месяц/День» и общие файлы по категориям. Если уже снята опись — использует её без повторного скана.",
    ),
    (
        "Малый ход и Стоп-кран",
        "Во время работы можно поставить конвейер на паузу («МАЛЫЙ ХОД») или экстренно остановить («СТОП-КРАН» / Esc).",
    ),
    (
        "Реверс · Откат (Ctrl+Z)",
        "Каждое перемещение пишется в журнал file_operations.jsonl. Нажмите «РЕВЕРС · ОТКАТ», чтобы вернуть файлы на прежние места.",
    ),
    (
        "Окуляр · Осмотр",
        "Инспектор файлов: показывает миниатюры изображений, EXIF-теги, содержимое ZIP без распаковки, аудио-теги и будущий путь сортировки!",
    ),
    (
        "Мастерская механика (Ctrl+E)",
        "Гибкие настройки, профили-пресеты, выбор алгоритма хэша, пропуск занятых файлов и автокалибровка под ваш ПК.",
    ),
    (
        "Шестерёнки и Бортовой самописец",
        "Шестерёнки в шапке кликабельны! Большие открывают настройки, средние — журнал событий с экспортом в CSV/HTML, малые — справку (F1).",
    ),
];

const KNOWLEDGE_TOPICS: &[(&[&str], &str)] = &[
    (
        &["дубл", "двойн", "хэш", "hash", "xxhash", "sha", "md5"],
        "Поиск двойников идёт в 3 этапа: сначала группировка по размеру, затем сравнение первых 8 КБ, затем полный хэш (xxHash64, SHA-256 или MD5). Удалённые копии по умолчанию отправляются в Корзину.",
    ),
    (
        &["откат", "реверс", "вернуть", "undo", "ctrl+z"],
        "Нажмите «РЕВЕРС · ОТКАТ» или Ctrl+Z — машина прочитает последнюю сессию из logs/file_operations.jsonl и вернёт все перемещённые файлы обратно.",
    ),
    (
        &["фото", "видео", "exif", "дата", "mp4", "медиа"],
        "Для фото читается EXIF (DateTimeOriginal), для MP4/MOV — атом mvhd, для аудио — теги lofty. Файлы раскладываются в «Фото и Видео/Год/Месяц/День».",
    ),
    (
        &["пресет", "профил", "настройк", "мастерск", "поток"],
        "Откройте «МАСТЕРСКАЯ МЕХАНИКА» (Ctrl+E): там можно сохранять и загружать пресеты настроек, а также нажать «Автонастройка под ПК».",
    ),
    (
        &["ошиб", "занят", "лок", "lock", "сбой"],
        "Если файлы заняты другой программой, включите в Мастерской опцию «Пропускать занятые файлы» — конвейер аккуратно обойдёт их без сбоя.",
    ),
    (
        &["горяч", "клавиш", "hotkey", "f1", "f5"],
        "Ctrl+O — источник, Ctrl+S — сортировка, Esc — отмена, Ctrl+Z — откат, Ctrl+E — настройки, Ctrl+L — журнал, F5 — обновить датчики, F1 — справка.",
    ),
];

/// Floating Gnome Assistant overlay with 12-step guided tour, interactive Q&A search,
/// and mood-colored speech bubble synced to `PipelineStage`.
pub struct GnomeAssistant {
    pub visible: bool,
    pub expanded: bool,
    pub tour_index: usize,
    pub question_input: String,
    pub qa_answer: Option<String>,
    texture: Option<TextureHandle>,
}

impl Default for GnomeAssistant {
    fn default() -> Self {
        Self {
            visible: true,
            expanded: false,
            tour_index: 0,
            question_input: String::new(),
            qa_answer: None,
            texture: None,
        }
    }
}

impl GnomeAssistant {
    fn ensure_texture(&mut self, ctx: &egui::Context) -> Option<&TextureHandle> {
        if self.texture.is_none()
            && let Ok(img) = image::load_from_memory(GNOME_PNG_BYTES)
        {
            let rgba = img.to_rgba8();
            let size = [rgba.width() as usize, rgba.height() as usize];
            let color_img = egui::ColorImage::from_rgba_unmultiplied(size, rgba.as_raw());
            self.texture = Some(ctx.load_texture(
                "gnome_assistant",
                color_img,
                egui::TextureOptions::LINEAR,
            ));
        }
        self.texture.as_ref()
    }

    fn answer_question(&mut self) {
        let q = self.question_input.trim().to_ascii_lowercase();
        if q.is_empty() {
            self.qa_answer = None;
            return;
        }
        for (keywords, answer) in KNOWLEDGE_TOPICS {
            if keywords.iter().any(|kw| q.contains(kw)) {
                self.qa_answer = Some((*answer).to_owned());
                return;
            }
        }
        self.qa_answer = Some(
            "Попробуйте спросить про «дубликаты», «откат», «фото/EXIF», «пресеты», «занятые файлы» или «горячие клавиши»."
                .to_owned(),
        );
    }

    /// Draws the floating assistant in the bottom-right corner above the locomotive bar.
    pub fn show(&mut self, ctx: &egui::Context, stage: PipelineStage) {
        if !self.visible {
            return;
        }
        let screen = ctx.screen_rect();
        let anchor = Pos2::new(screen.right() - 24.0, screen.bottom() - 110.0);

        let mood_border = match stage {
            PipelineStage::Scanning | PipelineStage::Deduplicating | PipelineStage::Sorting => {
                C::LED_AMBER
            }
            PipelineStage::Paused => C::LED_TEAL,
            PipelineStage::Completed => C::LED_GREEN,
            PipelineStage::Failed | PipelineStage::Cancelled => C::LED_HOT,
            _ => C::BR_BASE,
        };

        if self.expanded {
            let (title, body) = TOUR_STEPS[self.tour_index];
            egui::Area::new(egui::Id::new("gnome_speech_bubble"))
                .order(egui::Order::Foreground)
                .fixed_pos(Pos2::new(
                    (anchor.x - 415.0).max(12.0),
                    (anchor.y - 230.0).max(12.0),
                ))
                .show(ctx, |ui| {
                    egui::Frame::new()
                        .fill(Color32::from_rgba_unmultiplied(0x1e, 0x10, 0x06, 248))
                        .stroke(Stroke::new(1.8_f32, mood_border))
                        .corner_radius(CornerRadius::same(8))
                        .inner_margin(egui::Margin::same(10))
                        .show(ui, |ui| {
                            ui.set_width(320.0);
                            ui.horizontal(|ui| {
                                ui.label(
                                    egui::RichText::new(format!("⚙ {title}"))
                                        .strong()
                                        .size(12.5)
                                        .color(C::TXT_GOLD),
                                );
                                ui.with_layout(
                                    egui::Layout::right_to_left(egui::Align::Center),
                                    |ui| {
                                        if ui.small_button("✕").clicked() {
                                            self.expanded = false;
                                        }
                                    },
                                );
                            });
                            ui.add_space(4.0);
                            if let Some(ans) = &self.qa_answer {
                                ui.label(
                                    egui::RichText::new(ans)
                                        .size(11.0)
                                        .color(C::LED_LIME),
                                );
                            } else {
                                ui.label(
                                    egui::RichText::new(body)
                                        .size(11.0)
                                        .color(C::TXT_PARCH),
                                );
                            }

                            ui.add_space(6.0);
                            ui.horizontal(|ui| {
                                let resp = ui.add(
                                    egui::TextEdit::singleline(&mut self.question_input)
                                        .hint_text("Спросите гнома (напр. откат, exif)...")
                                        .desired_width(220.0),
                                );
                                if resp.lost_focus()
                                    && ui.input(|i| i.key_pressed(egui::Key::Enter))
                                    || ui.small_button("Спросить").clicked()
                                {
                                    self.answer_question();
                                }
                            });

                            ui.add_space(6.0);
                            ui.horizontal(|ui| {
                                if ui.small_button("◀ Назад").clicked() {
                                    self.qa_answer = None;
                                    self.tour_index = if self.tour_index == 0 {
                                        TOUR_STEPS.len() - 1
                                    } else {
                                        self.tour_index - 1
                                    };
                                }
                                ui.label(
                                    egui::RichText::new(format!(
                                        "{}/{}",
                                        self.tour_index + 1,
                                        TOUR_STEPS.len()
                                    ))
                                    .monospace()
                                    .size(10.5)
                                    .color(C::TXT_DIM),
                                );
                                if ui.small_button("Далее ▶").clicked() {
                                    self.qa_answer = None;
                                    self.tour_index = (self.tour_index + 1) % TOUR_STEPS.len();
                                }
                                if ui.small_button("Скрыть").clicked() {
                                    self.visible = false;
                                    self.expanded = false;
                                }
                            });
                        });
                });
        }

        let size = if self.expanded {
            Vec2::new(76.0, 82.0)
        } else {
            Vec2::new(54.0, 58.0)
        };
        let tex_id = self.ensure_texture(ctx).map(|t| t.id());

        egui::Area::new(egui::Id::new("gnome_avatar_area"))
            .order(egui::Order::Foreground)
            .fixed_pos(Pos2::new(anchor.x - size.x, anchor.y - size.y))
            .show(ctx, |ui| {
                let (rect, resp) = ui.allocate_exact_size(size, egui::Sense::click());
                let painter = ui.painter();
                painter.circle_filled(
                    rect.center(),
                    size.x * 0.52,
                    Color32::from_rgba_unmultiplied(0x15, 0x0c, 0x04, 215),
                );
                painter.circle_stroke(
                    rect.center(),
                    size.x * 0.52,
                    Stroke::new(if resp.hovered() { 2.0_f32 } else { 1.4_f32 }, mood_border),
                );

                if let Some(id) = tex_id {
                    painter.image(
                        id,
                        rect.shrink(3.0),
                        egui::Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)),
                        Color32::WHITE,
                    );
                } else {
                    painter.text(
                        rect.center(),
                        egui::Align2::CENTER_CENTER,
                        "🧔",
                        FontId::proportional(24.0),
                        C::TXT_GOLD,
                    );
                }

                if resp.clicked() {
                    self.expanded = !self.expanded;
                }
                let hover_tip = match stage {
                    PipelineStage::Scanning => "Снимаем опись склада! Нажмите для подсказок.",
                    PipelineStage::Deduplicating => "Ищем двойники через быстрое хэширование!",
                    PipelineStage::Sorting => "Паровоз везёт файлы по отсекам!",
                    PipelineStage::Completed => "Рейс завершён! Можно осмотреть результат.",
                    PipelineStage::Failed => "Произошёл сбой — загляните в Бортовой журнал!",
                    _ => "Гном-механик 2 Rast: нажмите для тура (12 шагов) или вопросов.",
                };
                let _ = resp.on_hover_text(hover_tip);
            });
    }
}
