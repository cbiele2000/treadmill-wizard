use crate::{
    ble::{Command, Event, Link},
    config::{METRICS, Settings},
    design, export,
    store::{self, Recorder, Store, Totals, Workout},
    tray::{self, Action, Tray},
};
use eframe::egui::{self, Color32, RichText, Vec2};
use std::{
    io::Write,
    path::PathBuf,
    sync::mpsc::{self, Receiver, Sender},
    time::{Duration, Instant},
};

pub struct App {
    dir: PathBuf,
    settings: Settings,
    draft: Settings,
    store: Store,
    recorder: Recorder,
    today: Totals,
    link: Option<Link>,
    tx: Sender<Event>,
    rx: Receiver<Event>,
    tray: Option<Tray>,
    menu_rx: Receiver<tray_icon::menu::MenuId>,
    click_rx: Receiver<()>,
    connected: bool,
    control: bool,
    busy: bool,
    armed: bool,
    speed: Option<f64>,
    range: (f64, f64),
    step: f64,
    target: f64,
    stage: u8,
    visible: bool,
    settings_open: bool,
    history_open: bool,
    diagnostics_open: bool,
    quit_confirm: bool,
    quitting: bool,
    quit_deadline: Option<Instant>,
    error: String,
    logs: Vec<String>,
    period: usize,
    selected: Option<i64>,
    rows: Vec<Workout>,
    last_refresh: Instant,
    born: Instant,
    smoke: bool,
    demo: bool,
    theme_key: String,
    screenshot_requested: bool,
    previous_goal: Option<(String, u64, u64)>,
    log_file: std::fs::File,
}
impl App {
    pub fn new(
        cc: &eframe::CreationContext<'_>,
        dir: PathBuf,
        settings: Settings,
        store: Store,
        smoke: bool,
        demo: bool,
    ) -> Self {
        design::fonts(&cc.egui_ctx);
        let (tx, rx) = mpsc::channel();
        let (menu_rx, click_rx) = tray::channels();
        let result = Tray::new(&cc.egui_ctx, &settings);
        let (tray, error) = match result {
            Ok(t) => (Some(t), String::new()),
            Err(e) => (None, format!("Menu bar: {e}")),
        };
        let visible = !settings.start_minimized || tray.is_none() || demo;
        cc.egui_ctx
            .send_viewport_cmd(egui::ViewportCommand::Visible(visible));
        let log_file = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(dir.join("gymtek.log"))
            .expect("writable data directory");
        let mut a = Self {
            draft: settings.clone(),
            armed: settings.auto_control,
            target: settings.start_speed_kmh,
            settings,
            store,
            dir,
            recorder: Recorder::default(),
            today: Totals::default(),
            link: None,
            tx,
            rx,
            tray,
            menu_rx,
            click_rx,
            connected: false,
            control: false,
            busy: false,
            speed: None,
            range: (1., 8.),
            step: 0.1,
            stage: 0,
            visible,
            settings_open: false,
            history_open: false,
            diagnostics_open: false,
            quit_confirm: false,
            quitting: false,
            quit_deadline: None,
            error,
            logs: Vec::new(),
            period: 0,
            selected: None,
            rows: Vec::new(),
            last_refresh: Instant::now() - Duration::from_secs(2),
            born: Instant::now(),
            smoke,
            demo,
            theme_key: String::new(),
            screenshot_requested: false,
            previous_goal: None,
            log_file,
        };
        if smoke {
            match std::env::var("GYMTEK_PREVIEW").as_deref() {
                Ok("settings") => a.settings_open = true,
                Ok("history") => a.history_open = true,
                Ok("quit") => a.quit_confirm = true,
                _ => (),
            }
        }
        if smoke
            && std::env::var_os("GYMTEK_SMOKE_QUIT").is_some()
            && let Some(tray) = &a.tray
        {
            tray.smoke_quit(&cc.egui_ctx);
        }
        a.target = a.settings.start_speed_kmh;
        a.refresh();
        if a.settings.auto_connect && !smoke && !demo {
            a.connect(&cc.egui_ctx);
        }
        a
    }
    fn text<'a>(&self, en: &'a str, pl: &'a str) -> &'a str {
        self.settings.t(en, pl)
    }
    fn log(&mut self, msg: String) {
        let line = format!("[{}] {}", chrono::Local::now().format("%H:%M:%S"), msg);
        let _ = writeln!(self.log_file, "{line}");
        self.logs.push(line);
        if self.logs.len() > 1000 {
            self.logs.remove(0);
        }
    }
    fn fail(&mut self, e: impl std::fmt::Display) {
        self.error = e.to_string();
        self.log(self.error.clone());
    }
    fn save(&mut self) -> bool {
        match self.settings.save(&self.dir) {
            Ok(()) => true,
            Err(e) => {
                self.fail(e);
                false
            }
        }
    }
    fn connect(&mut self, ctx: &egui::Context) {
        if self.link.is_some() || self.demo {
            return;
        }
        self.error.clear();
        self.busy = true;
        self.stage = 1;
        self.armed = self.settings.auto_control;
        self.speed = None;
        self.link = Some(Link::connect(
            self.settings.device.clone(),
            self.dir.clone(),
            self.tx.clone(),
            ctx.clone(),
        ));
    }
    fn send(&mut self, cmd: Command) {
        if let Some(link) = &self.link {
            link.send(cmd);
        }
    }
    fn session(&self) -> Totals {
        self.recorder
            .latest
            .as_ref()
            .map(|w| Totals {
                duration: w.duration,
                distance: w.distance,
                steps: w.steps.round(),
            })
            .unwrap_or_default()
    }
    fn refresh(&mut self) {
        match self.store.daily(chrono::Local::now().date_naive()) {
            Ok(t) => self.today = t,
            Err(e) => self.fail(e),
        };
        match self.store.rows(store::period_start(self.period)) {
            Ok(r) => self.rows = r,
            Err(e) => self.fail(e),
        };
        self.last_refresh = Instant::now();
        let day = chrono::Local::now().date_naive().to_string();
        let steps = self.today.steps as u64;
        let goal = self.settings.goal_steps;
        if let Some((previous_day, before, old_goal)) = &self.previous_goal {
            let before = if *previous_day == day { *before } else { 0 };
            if *old_goal == goal
                && before < goal
                && steps >= goal
                && self.settings.daily_goal_sound_date != day
            {
                self.settings.daily_goal_sound_date = day.clone();
                if self.save() {
                    let sound = self.dir.join("daily-goal.wav");
                    if std::fs::write(&sound, include_bytes!("../assets/daily-goal.wav")).is_ok() {
                        std::thread::spawn(move || {
                            let _ = std::process::Command::new("/usr/bin/afplay")
                                .arg(sound)
                                .status();
                        });
                    }
                }
            }
        }
        self.previous_goal = Some((day, steps, goal));
    }
    fn show(&mut self, ctx: &egui::Context) {
        self.visible = true;
        ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
        ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
    }
    fn act(&mut self, a: Action, ctx: &egui::Context) {
        match a {
            Action::Toggle => {
                if self.visible && self.tray.is_some() {
                    self.visible = false;
                    ctx.send_viewport_cmd(egui::ViewportCommand::Visible(false));
                } else {
                    self.show(ctx);
                }
            }
            Action::Connect => self.connect(ctx),
            Action::Disconnect => {
                if let Some(l) = &self.link {
                    l.disconnect();
                }
            }
            Action::Arm => self.armed = !self.armed,
            Action::Start => {
                if self.connected
                    && self.control
                    && self.armed
                    && self.speed.is_none_or(|s| s <= 0.05)
                {
                    let v = self
                        .settings
                        .start_speed_kmh
                        .clamp(self.range.0, self.range.1);
                    self.target = v;
                    self.send(Command::Start(v));
                }
            }
            Action::Stop => {
                if self.connected && self.control {
                    self.send(Command::Stop);
                }
            }
            Action::Preset(v) => {
                if self.connected
                    && self.control
                    && self.armed
                    && v >= self.range.0
                    && v <= self.range.1
                {
                    self.settings.start_speed_kmh = v;
                    self.target = v;
                    self.save();
                    if self.speed.is_some_and(|s| s > 0.05) {
                        self.send(Command::Speed(v));
                    }
                }
            }
            Action::Minus | Action::Plus => {
                if self.connected
                    && self.control
                    && self.armed
                    && let Some(v) = self.speed.filter(|v| *v > 0.05)
                {
                    let v = (v + if a == Action::Plus {
                        self.step
                    } else {
                        -self.step
                    })
                    .clamp(self.range.0, self.range.1);
                    self.target = v;
                    self.send(Command::Speed(v));
                }
            }
            Action::Settings => {
                self.history_open = false;
                self.draft = self.settings.clone();
                self.settings_open = true;
                self.show(ctx);
            }
            Action::History => {
                self.settings_open = false;
                self.history_open = true;
                self.refresh();
                self.show(ctx);
            }
            Action::Quit => {
                if self.link.is_some() {
                    self.quit_confirm = true;
                    self.show(ctx);
                } else {
                    self.exit(ctx);
                }
            }
        }
    }
    fn exit(&mut self, ctx: &egui::Context) {
        if self.quitting {
            return;
        }
        self.quitting = true;
        self.quit_confirm = false;
        self.quit_deadline = Some(Instant::now() + Duration::from_secs(4));
        // A hidden macOS window may not draw the next frame which consumes Close.
        self.show(ctx);
        if let Err(e) = self.recorder.finish(&mut self.store, "interrupted") {
            self.fail(e);
        }
        if let Some(l) = &self.link {
            l.disconnect();
        }
        ctx.request_repaint();
    }
    fn events(&mut self, ctx: &egui::Context) {
        while let Ok(id) = self.menu_rx.try_recv() {
            if let Some(a) = self.tray.as_ref().and_then(|t| t.action(&id)) {
                self.act(a, ctx);
            }
        }
        while self.click_rx.try_recv().is_ok() {
            self.act(Action::Toggle, ctx);
        }
        while let Ok(e) = self.rx.try_recv() {
            match e {
                Event::Progress(s) => self.stage = s,
                Event::Connected(control) => {
                    self.connected = true;
                    self.busy = false;
                    self.control = control;
                    self.log("Bluetooth connected".into());
                }
                Event::Range(min, max, step) => {
                    self.range = (min, max);
                    self.step = step;
                    self.target = self.target.clamp(min, max);
                }
                Event::Data(m) => {
                    if self.quitting {
                        continue;
                    }
                    self.speed = m.speed;
                    if let Err(e) = self.recorder.observe(
                        &mut self.store,
                        m,
                        &self.settings.device,
                        self.settings.stride_cm,
                    ) {
                        self.fail(e);
                    }
                }
                Event::Log(s) => self.log(s),
                Event::Error(e) => self.fail(e),
                Event::Disconnected => {
                    self.link = None;
                    self.busy = false;
                    self.connected = false;
                    self.control = false;
                    self.speed = None;
                    if let Err(e) = self.recorder.finish(&mut self.store, "interrupted") {
                        self.fail(e);
                    }
                    self.refresh();
                    if self.quitting {
                        ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    }
                }
            }
        }
        if self.last_refresh.elapsed() > Duration::from_secs(1) {
            self.refresh();
        }
        if let Some(t) = &self.tray {
            t.update(
                &self.settings,
                &self.today,
                &self.session(),
                tray::State {
                    connected: self.connected,
                    busy: self.busy,
                    armed: self.armed,
                    speed: self.speed,
                    range: self.range,
                    can_control: self.control,
                },
            );
        }
    }
    fn theme(&mut self, ctx: &egui::Context) {
        let key = format!("{}-{:?}", self.settings.theme, ctx.system_theme());
        if key != self.theme_key {
            self.theme_key = key;
            design::apply(ctx, &self.settings.theme);
        }
    }
    fn colors(&self, ctx: &egui::Context) -> design::Palette {
        design::palette(&self.settings.theme, ctx.system_theme())
    }
    fn metric_card(
        &self,
        ui: &mut egui::Ui,
        p: design::Palette,
        title: &str,
        values: (String, String),
        unit: &str,
        goal: bool,
    ) {
        design::panel(p).show(ui, |ui| {
            ui.set_min_height(202.);
            ui.spacing_mut().item_spacing.y = 7.;
            ui.label(design::label(title.to_uppercase()).color(p.muted));
            ui.add_space(1.);
            ui.label(
                RichText::new(self.text("TODAY", "DZISIAJ"))
                    .size(12.)
                    .color(p.muted),
            );
            ui.label(design::title(values.0, 28.).color(p.text));
            let caption = if goal {
                format!(
                    "{}: {}",
                    self.text("Daily goal", "Dzienny cel"),
                    design::steps(self.settings.goal_steps as f64)
                )
            } else {
                unit.into()
            };
            ui.label(RichText::new(caption).size(11.).color(p.muted));
            ui.add_space(1.);
            ui.separator();
            ui.label(design::label(self.text("THIS SESSION", "TA SESJA")).color(p.accent));
            ui.label(design::title(values.1, 25.).color(p.accent));
            ui.label(RichText::new(unit).size(11.).color(p.muted));
        });
    }
    fn dashboard(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let p = self.colors(ctx);
        let labels = self.settings.clone();
        let pl = labels.language == "pl";
        ui.horizontal(|ui| {
            let (r, _) = ui.allocate_exact_size(Vec2::splat(48.), egui::Sense::hover());
            ui.painter().rect_filled(r, 14., p.accent);
            ui.painter().text(
                r.center(),
                egui::Align2::CENTER_CENTER,
                "W",
                design::heavy(27.),
                p.on_accent,
            );
            ui.vertical(|ui| {
                ui.label(design::title("Treadmill Wizard", 19.));
                ui.label(
                    design::label("DESKTOP TRAINER  /  macOS")
                        .size(10.)
                        .color(p.muted),
                );
            });
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui
                    .button(labels.t("Workout history", "Historia treningów"))
                    .clicked()
                {
                    self.act(Action::History, ctx);
                }
                if ui.button(labels.t("Settings", "Ustawienia")).clicked() {
                    self.act(Action::Settings, ctx);
                }
                if ui
                    .add_enabled(
                        self.connected || self.busy,
                        egui::Button::new(labels.t("Disconnect", "Rozłącz")),
                    )
                    .clicked()
                {
                    self.act(Action::Disconnect, ctx);
                }
                if ui
                    .add_enabled(
                        !self.connected && !self.busy,
                        egui::Button::new(
                            RichText::new(labels.t("Connect treadmill", "Połącz bieżnię"))
                                .color(p.on_accent),
                        )
                        .fill(p.accent),
                    )
                    .clicked()
                {
                    self.act(Action::Connect, ctx);
                }
            });
        });
        ui.add_space(4.);
        let today = if self.demo {
            Totals {
                steps: 4607.,
                distance: 3315.,
                duration: 4779.,
            }
        } else {
            self.today.clone()
        };
        let session = if self.demo {
            Totals {
                steps: 412.,
                distance: 310.,
                duration: 521.,
            }
        } else {
            self.session()
        };
        let total = ui.available_width() - 30.;
        let small = total * 0.60 / 3.;
        let big = total - small * 3.;
        ui.horizontal_top(|ui| {
            ui.allocate_ui_with_layout(
                Vec2::new(small, 232.),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(small);
                    self.metric_card(
                        ui,
                        p,
                        labels.t("Steps", "Kroki"),
                        (design::steps(today.steps), design::steps(session.steps)),
                        labels.t("steps", "kroków"),
                        true,
                    );
                },
            );
            ui.allocate_ui_with_layout(
                Vec2::new(small, 232.),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(small);
                    self.metric_card(
                        ui,
                        p,
                        labels.t("Distance", "Dystans"),
                        (
                            design::number(today.distance / 1000., 3, pl),
                            design::number(session.distance / 1000., 3, pl),
                        ),
                        labels.t("km · estimated", "km · szacowane"),
                        false,
                    );
                },
            );
            ui.allocate_ui_with_layout(
                Vec2::new(small, 232.),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(small);
                    self.metric_card(
                        ui,
                        p,
                        labels.t("Moving time", "Czas ruchu"),
                        (
                            store::format_time(today.duration),
                            store::format_time(session.duration),
                        ),
                        "h : min : sec",
                        false,
                    );
                },
            );
            ui.allocate_ui_with_layout(
                Vec2::new(big, 232.),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(big);
                    design::panel(p).show(ui, |ui| {
                        ui.set_min_height(202.);
                        ui.spacing_mut().item_spacing.y = 7.;
                        ui.label(design::label(labels.t("SPEED", "PRĘDKOŚĆ")).color(p.muted));
                        let running = self.speed.is_some_and(|v| v > 0.05);
                        let can_adjust = self.connected && self.armed && self.control && running;
                        ui.horizontal(|ui| {
                            if ui
                                .add_enabled(
                                    can_adjust && self.speed.unwrap_or(0.) > self.range.0,
                                    egui::Button::new(design::title("−", 24.))
                                        .min_size(Vec2::new(48., 44.))
                                        .fill(p.inset),
                                )
                                .clicked()
                            {
                                self.act(Action::Minus, ctx);
                            }
                            let center = (ui.available_width() - 58.).max(90.);
                            ui.allocate_ui_with_layout(
                                Vec2::new(center, 44.),
                                egui::Layout::top_down(egui::Align::Center),
                                |ui| {
                                    ui.spacing_mut().item_spacing.y = 0.;
                                    ui.label(design::title(
                                        if self.demo {
                                            design::number(2.5, 1, pl)
                                        } else {
                                            self.speed
                                                .map(|v| design::number(v, 1, pl))
                                                .unwrap_or("—".into())
                                        },
                                        30.,
                                    ));
                                    ui.label(RichText::new("km/h").size(11.).color(p.muted));
                                },
                            );
                            if ui
                                .add_enabled(
                                    can_adjust && self.speed.unwrap_or(0.) < self.range.1,
                                    egui::Button::new(design::title("+", 24.))
                                        .min_size(Vec2::new(48., 44.))
                                        .fill(p.inset),
                                )
                                .clicked()
                            {
                                self.act(Action::Plus, ctx);
                            }
                        });
                        ui.add_space(3.);
                        egui::Frame::new()
                            .fill(p.inset)
                            .stroke(egui::Stroke::new(1_f32, p.line))
                            .corner_radius(12)
                            .inner_margin(10.)
                            .show(ui, |ui| {
                                ui.label(
                                    design::label(labels.t("TARGET SPEED", "PRĘDKOŚĆ DOCELOWA"))
                                        .color(p.muted),
                                );
                                ui.horizontal(|ui| {
                                    let width = (ui.available_width() - 110.).max(60.);
                                    ui.add_sized(
                                        [width, 32.],
                                        egui::DragValue::new(&mut self.target)
                                            .range(self.range.0..=self.range.1)
                                            .speed(self.step)
                                            .fixed_decimals(1)
                                            .suffix(" km/h"),
                                    );
                                    if ui
                                        .add_enabled(
                                            !running || can_adjust,
                                            egui::Button::new(labels.t("Apply", "Zastosuj"))
                                                .min_size(Vec2::new(90., 32.)),
                                        )
                                        .on_hover_text(if running {
                                            labels.t("Apply speed", "Zastosuj prędkość")
                                        } else {
                                            labels.t(
                                                "Set speed for next START",
                                                "Ustaw prędkość następnego START",
                                            )
                                        })
                                        .clicked()
                                    {
                                        self.settings.start_speed_kmh = self.target;
                                        self.save();
                                        if running {
                                            self.send(Command::Speed(self.target));
                                        }
                                    }
                                });
                                ui.columns(3, |cols| {
                                    for (i, v) in [2., 2.5, 3.].iter().enumerate() {
                                        if design::wide_button(
                                            &mut cols[i],
                                            self.connected
                                                && self.armed
                                                && self.control
                                                && *v >= self.range.0
                                                && *v <= self.range.1,
                                            28.,
                                            egui::Button::new(design::number(*v, 1, pl)),
                                        )
                                        .clicked()
                                        {
                                            self.act(Action::Preset(*v), ctx);
                                        }
                                    }
                                });
                            });
                    });
                },
            );
        });
        design::panel(p).inner_margin(12.).show(ui, |ui| {
            design::checkbox(
                ui,
                &mut self.armed,
                labels.t(
                    "Enable computer controls",
                    "Odblokuj sterowanie z komputera",
                ),
            );
            ui.columns(2, |cols| {
                if design::wide_button(
                    &mut cols[0],
                    self.connected
                        && self.armed
                        && self.control
                        && self.speed.is_none_or(|s| s <= 0.05),
                    44.,
                    egui::Button::new(
                        design::label(format!(
                            "▶  START · {} km/h",
                            design::number(self.settings.start_speed_kmh, 1, pl)
                        ))
                        .color(p.on_accent),
                    )
                    .fill(p.accent),
                )
                .clicked()
                {
                    self.act(Action::Start, ctx);
                }
                if design::wide_button(
                    &mut cols[1],
                    self.connected && self.control,
                    44.,
                    egui::Button::new(design::label("■  STOP").color(Color32::WHITE))
                        .fill(p.danger),
                )
                .clicked()
                {
                    self.act(Action::Stop, ctx);
                }
            });
        });
        design::panel(p)
            .fill(p.inset)
            .inner_margin(egui::Margin {
                left: 14,
                right: 14,
                top: 7,
                bottom: 7,
            })
            .show(ui, |ui| {
                ui.spacing_mut().interact_size.y = 20.;
                ui.spacing_mut().button_padding.y = 3.;
                ui.set_width(ui.available_width());
                ui.horizontal(|ui| {
                    let status = if self.busy {
                        match self.stage {
                            1 => labels.t("1 / 3 · Finding treadmill", "1 / 3 · Szukanie bieżni"),
                            2 => labels.t("2 / 3 · Connecting", "2 / 3 · Łączenie"),
                            _ => labels.t("3 / 3 · Preparing", "3 / 3 · Przygotowanie"),
                        }
                    } else if self.connected {
                        if !self.control {
                            labels.t("Connected · read-only", "Połączono · tylko odczyt")
                        } else if self.speed.is_some_and(|v| v > 0.05) {
                            labels.t("Workout in progress", "Trening w toku")
                        } else {
                            labels.t("Belt stopped", "Pas zatrzymany")
                        }
                    } else {
                        labels.t("Treadmill not connected", "Bieżnia niepołączona")
                    };
                    ui.label(design::label(format!("●  {status}")).color(p.muted));
                    if self.busy {
                        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                            if ui.button(labels.t("Cancel", "Anuluj")).clicked() {
                                self.act(Action::Disconnect, ctx);
                            }
                        });
                    }
                });
            });
        if self.demo {
            ui.small("DEMO");
        }
        self.error_banner(ui);
    }
    fn error_banner(&mut self, ui: &mut egui::Ui) {
        if !self.error.is_empty() {
            ui.horizontal_wrapped(|ui| {
                ui.colored_label(Color32::from_rgb(220, 85, 100), &self.error);
                if ui.small_button("×").clicked() {
                    self.error.clear();
                }
            });
        }
    }
    fn settings_window(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let p = self.colors(ctx);
        let labels = self.settings.clone();
        let mut save = false;
        let mut cancel = false;
        ui.horizontal(|ui| {
            if ui.button(labels.t("‹ Back", "‹ Wróć")).clicked() {
                cancel = true;
            }
            ui.heading(labels.t("Settings", "Ustawienia"));
        });
        let available = (ui.available_height() - 65.).max(240.);
        egui::ScrollArea::vertical()
            .id_salt("settings_scroll")
            .max_height(available)
            .show(ui, |ui| {
                ui.spacing_mut().item_spacing.y = 7.;
                ui.spacing_mut().interact_size.y = 26.;
                ui.columns(2, |cols| {
                    design::panel(p).show(&mut cols[0], |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(design::label(labels.t("APPEARANCE", "WYGLĄD")).color(p.muted));
                        egui::Grid::new("appearance")
                            .num_columns(2)
                            .spacing([20., 10.])
                            .show(ui, |ui| {
                                ui.label(labels.t("Language", "Język"));
                                egui::ComboBox::from_id_salt("language")
                                    .width(170.)
                                    .selected_text(if self.draft.language == "pl" {
                                        "Polski"
                                    } else {
                                        "English"
                                    })
                                    .show_ui(ui, |ui| {
                                        ui.selectable_value(
                                            &mut self.draft.language,
                                            "en".into(),
                                            "English",
                                        );
                                        ui.selectable_value(
                                            &mut self.draft.language,
                                            "pl".into(),
                                            "Polski",
                                        );
                                    });
                                ui.end_row();
                                ui.label(labels.t("Theme", "Motyw"));
                                egui::ComboBox::from_id_salt("theme")
                                    .width(170.)
                                    .selected_text(match self.draft.theme.as_str() {
                                        "light" => labels.t("Light", "Jasny"),
                                        "dark" => labels.t("Dark", "Ciemny"),
                                        "system" => labels.t("System", "Systemowy"),
                                        _ => labels.t("Original", "Oryginalny"),
                                    })
                                    .show_ui(ui, |ui| {
                                        for (k, en, pl) in [
                                            ("original", "Original", "Oryginalny"),
                                            ("light", "Light", "Jasny"),
                                            ("dark", "Dark", "Ciemny"),
                                            ("system", "System", "Systemowy"),
                                        ] {
                                            ui.selectable_value(
                                                &mut self.draft.theme,
                                                k.into(),
                                                labels.t(en, pl),
                                            );
                                        }
                                    });
                                ui.end_row();
                            });
                        ui.weak(labels.t(
                            "Language and theme apply when saved.",
                            "Język i motyw zmieniają się po zapisaniu.",
                        ));
                    });
                    cols[0].add_space(2.);
                    design::panel(p).show(&mut cols[0], |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(design::label(labels.t("STARTUP", "URUCHAMIANIE")).color(p.muted));
                        design::checkbox(
                            ui,
                            &mut self.draft.auto_connect,
                            labels.t("Connect automatically", "Połącz automatycznie"),
                        );
                        design::checkbox(
                            ui,
                            &mut self.draft.auto_control,
                            labels.t(
                                "Enable computer controls on startup",
                                "Odblokuj sterowanie przy uruchomieniu",
                            ),
                        );
                        design::checkbox(
                            ui,
                            &mut self.draft.start_minimized,
                            labels.t("Start minimized", "Uruchom zminimalizowane"),
                        );
                    });
                    cols[0].add_space(2.);
                    design::panel(p).show(&mut cols[0], |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(
                            design::label(labels.t("DIAGNOSTICS", "DIAGNOSTYKA")).color(p.muted),
                        );
                        if ui
                            .button(labels.t("Logs and CSV files", "Dzienniki i pliki CSV"))
                            .clicked()
                        {
                            self.diagnostics_open = true;
                        }
                    });
                    design::panel(p).show(&mut cols[1], |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(
                            design::label(labels.t("TREADMILL & WORKOUT", "BIEŻNIA I TRENING"))
                                .color(p.muted),
                        );
                        egui::Grid::new("training")
                            .spacing([14., 9.])
                            .show(ui, |ui| {
                                ui.label(labels.t("Bluetooth name", "Nazwa Bluetooth"));
                                ui.add(
                                    egui::TextEdit::singleline(&mut self.draft.device)
                                        .desired_width(155.)
                                        .min_size(Vec2::new(155., 30.)),
                                );
                                ui.end_row();
                                ui.label(labels.t("Daily step goal", "Dzienny cel kroków"));
                                ui.add(
                                    egui::DragValue::new(&mut self.draft.goal_steps)
                                        .range(100..=100000)
                                        .speed(100),
                                );
                                ui.end_row();
                                ui.label(labels.t("Stride length", "Długość kroku"));
                                ui.add(
                                    egui::DragValue::new(&mut self.draft.stride_cm)
                                        .range(20. ..=200.)
                                        .suffix(" cm"),
                                );
                                ui.end_row();
                                ui.label(labels.t("Start speed", "Prędkość START"));
                                ui.add(
                                    egui::DragValue::new(&mut self.draft.start_speed_kmh)
                                        .range(self.range.0..=self.range.1)
                                        .speed(0.1)
                                        .suffix(" km/h"),
                                );
                                ui.end_row();
                            });
                    });
                    cols[1].add_space(2.);
                    design::panel(p).show(&mut cols[1], |ui| {
                        ui.set_width(ui.available_width());
                        ui.horizontal(|ui| {
                            ui.label(
                                design::label(labels.t("MENU BAR", "PASEK MENU")).color(p.muted),
                            );
                            ui.weak(format!("{} / 3", self.draft.menu_metrics.len()));
                        });
                        egui::Grid::new("metric_selection")
                            .spacing([18., 7.])
                            .show(ui, |ui| {
                                for i in 0..3 {
                                    for j in [i, i + 3] {
                                        let key = METRICS[j];
                                        let mut selected =
                                            self.draft.menu_metrics.iter().any(|m| m == key);
                                        let text = match j {
                                            0 => labels.t("Today · steps", "Dzisiaj · kroki"),
                                            1 => labels.t("Today · distance", "Dzisiaj · dystans"),
                                            2 => labels.t("Today · time", "Dzisiaj · czas"),
                                            3 => labels.t("Session · steps", "Sesja · kroki"),
                                            4 => labels.t("Session · distance", "Sesja · dystans"),
                                            _ => labels.t("Session · time", "Sesja · czas"),
                                        };
                                        if ui
                                            .add_enabled_ui(
                                                selected || self.draft.menu_metrics.len() < 3,
                                                |ui| design::checkbox(ui, &mut selected, text),
                                            )
                                            .inner
                                            .changed()
                                        {
                                            if selected {
                                                self.draft.menu_metrics.push(key.into());
                                            } else {
                                                self.draft.menu_metrics.retain(|m| m != key);
                                            }
                                        }
                                    }
                                    ui.end_row();
                                }
                            });
                        ui.weak(labels.t(
                            "Select up to three values.",
                            "Wybierz maksymalnie trzy wartości.",
                        ));
                    });
                });
            });
        ui.add_space(4.);
        ui.separator();
        ui.horizontal(|ui| {
            save = ui
                .add(
                    egui::Button::new(
                        RichText::new(labels.t("Save settings", "Zapisz ustawienia"))
                            .color(p.on_accent),
                    )
                    .fill(p.accent),
                )
                .clicked();
            if ui.button(labels.t("Cancel", "Anuluj")).clicked() {
                cancel = true;
            }
        });
        self.error_banner(ui);
        if save {
            if self.draft.device.trim().is_empty() {
                self.fail(labels.t("Enter Bluetooth name", "Podaj nazwę Bluetooth"));
            } else {
                self.draft.device = self.draft.device.trim().into();
                self.draft.sanitize();
                let previous = self.settings.clone();
                self.settings = self.draft.clone();
                if self.save() {
                    if previous.auto_control != self.settings.auto_control {
                        self.armed = self.settings.auto_control;
                    }
                    self.target = self.settings.start_speed_kmh;
                    self.settings_open = false;
                    self.theme_key.clear();
                    if previous.language != self.settings.language {
                        self.tray = None;
                        match Tray::new(ctx, &self.settings) {
                            Ok(t) => self.tray = Some(t),
                            Err(e) => self.fail(e),
                        }
                    }
                } else {
                    self.settings = previous;
                }
            }
        }
        if cancel {
            self.settings_open = false;
        }
    }
    fn history_window(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let p = self.colors(ctx);
        let labels = self.settings.clone();
        let pl = labels.language == "pl";
        let mut export_kind = None;
        ui.horizontal(|ui| {
            if ui.button(labels.t("‹ Back", "‹ Wróć")).clicked() {
                self.history_open = false;
            }
            ui.heading(labels.t("Your activity", "Twoja aktywność"));
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.button("Excel").clicked() {
                    export_kind = Some(true);
                }
                if ui.button("CSV").clicked() {
                    export_kind = Some(false);
                }
                let periods = [
                    labels.t("This week", "Ten tydzień"),
                    labels.t("This month", "Ten miesiąc"),
                    labels.t("Last 7 days", "Ostatnie 7 dni"),
                    labels.t("Last 30 days", "Ostatnie 30 dni"),
                    labels.t("All history", "Cała historia"),
                ];
                let old = self.period;
                egui::ComboBox::from_id_salt("period")
                    .width(150.)
                    .selected_text(periods[self.period])
                    .show_ui(ui, |ui| {
                        for (i, title) in periods.iter().enumerate() {
                            ui.selectable_value(&mut self.period, i, *title);
                        }
                    });
                if old != self.period {
                    self.selected = None;
                    self.refresh();
                }
            });
        });
        egui::ScrollArea::vertical()
            .id_salt("history_page")
            .show(ui, |ui| {
                ui.spacing_mut().item_spacing.y = 6.;
                let mut total = Totals::default();
                let mut days = std::collections::BTreeMap::<chrono::NaiveDate, Totals>::new();
                for w in &self.rows {
                    total.add(w);
                    days.entry(store::date(w.started)).or_default().add(w);
                }
                design::panel(p).inner_margin(12.).show(ui, |ui| {
                    ui.spacing_mut().item_spacing.y = 2.;
                    ui.columns(4, |cols| {
                        let captions = [
                            labels.t("SESSIONS", "SESJE"),
                            labels.t("MOVING TIME", "CZAS RUCHU"),
                            labels.t("DISTANCE", "DYSTANS"),
                            labels.t("STEPS", "KROKI"),
                        ];
                        let values = [
                            self.rows.len().to_string(),
                            store::format_time(total.duration),
                            format!("{} km", design::number(total.distance / 1000., 2, pl)),
                            design::steps(total.steps),
                        ];
                        for i in 0..4 {
                            cols[i].label(design::label(captions[i]).color(p.muted));
                            cols[i].label(design::title(&values[i], 21.));
                        }
                    });
                });
                ui.label(design::label(format!("{} · {} {}",
                    labels.t("DAILY ACTIVITY", "DZIENNA AKTYWNOŚĆ"),
                    days.len(), labels.t("active days", "aktywnych dni")
                )).color(p.muted));
                let end = chrono::Local::now().date_naive();
                let start = store::period_start(self.period)
                    .unwrap_or_else(|| days.keys().next().copied().unwrap_or(end))
                    .max(end - chrono::Duration::days(30));
                let count = (end - start).num_days().max(0) + 1;
                // Older sessions outside the visible 31 days must not flatten this chart.
                let max = days.range(start..=end).map(|(_, t)| t.duration).fold(1., f64::max);
                design::panel(p).inner_margin(10.).show(ui, |ui| {
                    egui::ScrollArea::horizontal().id_salt("chart").show(ui, |ui| {
                        let width = (count as f32 * 100.).max(ui.available_width());
                        let (rect, _) = ui.allocate_exact_size(Vec2::new(width, 134.), egui::Sense::hover());
                        let w = width / count as f32;
                        for i in 0..count {
                            let day = start + chrono::Duration::days(i);
                            let t = days.get(&day).cloned().unwrap_or_default();
                            let center = rect.left() + (i as f32 + 0.5) * w;
                            let base = rect.bottom() - 22.;
                            let h = (t.duration / max * 62.) as f32;
                            let bar_width = (w - 14.).min(96.);
                            let bar = egui::Rect::from_min_max(
                                egui::pos2(center - bar_width / 2., base - h.max(2.)),
                                egui::pos2(center + bar_width / 2., base),
                            );
                            ui.painter().rect_filled(bar, 4., if t.duration > 0. { p.accent } else { p.line });
                            if t.duration > 0. {
                                ui.painter().text(
                                    egui::pos2(center, bar.top() - 44.), egui::Align2::CENTER_TOP,
                                    store::format_time(t.duration), design::bold(13.), p.text,
                                );
                                ui.painter().text(
                                    egui::pos2(center, bar.top() - 28.), egui::Align2::CENTER_TOP,
                                    format!("{} km", design::number(t.distance / 1000., 2, pl)),
                                    egui::FontId::proportional(11.), p.muted,
                                );
                                ui.painter().text(
                                    egui::pos2(center, bar.top() - 14.), egui::Align2::CENTER_TOP,
                                    format!("{} {}", design::steps(t.steps), labels.t("steps", "kroków")),
                                    egui::FontId::proportional(11.), p.muted,
                                );
                            }
                            ui.painter().text(
                                egui::pos2(center, base + 9.), egui::Align2::CENTER_TOP,
                                day.format("%d.%m").to_string(), egui::FontId::proportional(11.), p.muted,
                            );
                        }
                    });
                });
                let headers = [
                    labels.t("Date", "Data"), labels.t("Moving time", "Czas ruchu"),
                    labels.t("Distance", "Dystans"), labels.t("Steps", "Kroki"),
                    labels.t("Avg. km/h", "Śr. km/h"), labels.t("Status", "Status"),
                ].map(str::to_owned);
                let widths = [0.25, 0.17, 0.14, 0.13, 0.13, 0.18];
                history_row(ui, p, &headers, &widths, true, false, false);
                if self.rows.is_empty() {
                    design::panel(p).show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(labels.t("No workouts in this period.", "Brak treningów w tym okresie."));
                    });
                }
                egui::ScrollArea::vertical()
                    .id_salt("workouts")
                    .max_height((ctx.content_rect().height() - 340.).max(102.))
                    .show(ui, |ui| {
                        ui.spacing_mut().item_spacing.y = 0.;
                        for (i, w) in self.rows.iter().enumerate() {
                            let date = chrono::DateTime::from_timestamp(w.started as i64, 0).unwrap()
                                .with_timezone(&chrono::Local).format("%d.%m.%Y  %H:%M").to_string();
                            let values = [
                                date, store::format_time(w.duration),
                                format!("{} km", design::number(w.distance / 1000., 2, pl)),
                                design::steps(w.steps),
                                design::number(if w.duration > 0. { w.distance / w.duration * 3.6 } else { 0. }, 1, pl),
                                export::status(&w.status, &labels).into(),
                            ];
                            if history_row(ui, p, &values, &widths, false, self.selected == Some(w.id), i % 2 == 0).clicked() {
                                self.selected = Some(w.id);
                            }
                        }
                    });
                if let Some(w) = self.rows.iter().find(|w| Some(w.id) == self.selected) {
                    design::panel(p).fill(p.inset).show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        ui.label(design::label(format!("{} → {}", store::local_time(w.started), store::local_time(w.ended))));
                        ui.weak(format!("{} · {} · {}: {} km/h", w.device, export::source(&w.source, &labels),
                            labels.t("Maximum speed", "Maksymalna prędkość"), design::number(w.max_speed, 1, pl)));
                    });
                }
                ui.add_space(3.);
                ui.label(RichText::new(labels.t(
                    "Distance estimated · Sessions grouped by start date · Chart shows up to 31 days",
                    "Dystans szacowany · Sesje według daty rozpoczęcia · Wykres obejmuje do 31 dni",
                )).size(11.).color(p.muted));
                self.error_banner(ui);
            });
        if let Some(excel) = export_kind {
            let ext = if excel { "xlsx" } else { "csv" };
            if let Some(path) = rfd::FileDialog::new()
                .set_file_name(format!("gymtek-history.{ext}"))
                .add_filter(ext, &[ext])
                .save_file()
            {
                match export::export(&path, &self.rows, excel, &self.settings) {
                    Ok(()) => self.log(format!("Export: {}", path.display())),
                    Err(e) => self.fail(e),
                }
            }
        }
    }
    fn diagnostics(&mut self, ctx: &egui::Context) {
        if !self.diagnostics_open {
            return;
        }
        let mut open = true;
        egui::Window::new(self.text("Diagnostics", "Diagnostyka"))
            .open(&mut open)
            .default_size([700., 400.])
            .show(ctx, |ui| {
                if ui
                    .button(self.text("Open data folder", "Otwórz folder danych"))
                    .clicked()
                {
                    let _ = std::process::Command::new("/usr/bin/open")
                        .arg(&self.dir)
                        .spawn();
                }
                ui.weak(self.dir.display().to_string());
                egui::ScrollArea::vertical()
                    .stick_to_bottom(true)
                    .show(ui, |ui| {
                        for line in &self.logs {
                            ui.monospace(line);
                        }
                    });
            });
        self.diagnostics_open = open;
    }
}
impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if self.smoke
            && self.born.elapsed() > Duration::from_secs(1)
            && let Ok(path) = std::env::var("GYMTEK_SCREENSHOT")
        {
            if !self.screenshot_requested {
                ctx.send_viewport_cmd(egui::ViewportCommand::Screenshot(Default::default()));
                self.screenshot_requested = true;
            }
            ctx.input(|i| {
                for event in &i.events {
                    if let egui::Event::Screenshot { image, .. } = event {
                        let bytes: Vec<u8> =
                            image.pixels.iter().flat_map(|c| c.to_array()).collect();
                        let _ = image::save_buffer(
                            &path,
                            &bytes,
                            image.size[0] as u32,
                            image.size[1] as u32,
                            image::ColorType::Rgba8,
                        );
                    }
                }
            });
        }
        self.events(ctx);
        self.theme(ctx);
        if self.quitting {
            if self.link.is_none() || self.quit_deadline.is_some_and(|d| Instant::now() >= d) {
                self.link = None;
                self.tray = None;
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            }
            ctx.request_repaint_after(Duration::from_millis(50));
            return;
        }
        ctx.request_repaint_after(Duration::from_millis(250));
        if self.smoke
            && std::env::var_os("GYMTEK_SMOKE_QUIT").is_none()
            && self.born.elapsed() > Duration::from_secs(3)
        {
            self.quitting = true;
            ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            return;
        }
        if ctx.input(|i| i.viewport().close_requested()) && !self.quitting {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            if self.tray.is_some() {
                self.visible = false;
                ctx.send_viewport_cmd(egui::ViewportCommand::Visible(false));
            } else {
                self.act(Action::Quit, ctx);
            }
        }
        if !self.visible {
            return;
        }
        egui::CentralPanel::default()
            .frame(egui::Frame::central_panel(&ctx.style()).inner_margin(20.))
            .show(ctx, |ui| {
                if !self.settings.start_minimized
                    && !self.smoke
                    && !self.demo
                    && self.born.elapsed() < Duration::from_secs(2)
                {
                    ui.vertical_centered(|ui| {
                        ui.add_space(110.);
                        ui.label(
                            RichText::new("Treadmill Wizard")
                                .size(52.)
                                .strong()
                                .color(self.colors(ctx).accent),
                        );
                        ui.label("DESKTOP TRAINER");
                    });
                } else {
                    if self.settings_open {
                        self.settings_window(ui, ctx);
                    } else if self.history_open {
                        self.history_window(ui, ctx);
                    } else {
                        egui::ScrollArea::vertical().show(ui, |ui| self.dashboard(ui, ctx));
                    }
                }
            });

        self.diagnostics(ctx);
        if self.quit_confirm {
            let mut yes = false;
            let mut no = false;
            let p = self.colors(ctx);
            let dialog = egui::Modal::new(egui::Id::new("quit_confirmation"))
                .backdrop_color(Color32::from_black_alpha(if p.dark { 150 } else { 65 }))
                .frame(
                    design::panel(p)
                        .inner_margin(24.)
                        .corner_radius(18)
                        .shadow(egui::epaint::Shadow {
                            offset: [0, 8],
                            blur: 32,
                            spread: 0,
                            color: Color32::from_black_alpha(if p.dark { 80 } else { 35 }),
                        }),
                )
                .show(ctx, |ui| {
                    ui.set_width(390.);
                    ui.spacing_mut().item_spacing = Vec2::new(12., 8.);
                    ui.horizontal(|ui| {
                        let (logo, _) = ui.allocate_exact_size(Vec2::splat(40.), egui::Sense::hover());
                        ui.painter().rect_filled(logo, 12., p.accent);
                        ui.painter().text(
                            logo.center(), egui::Align2::CENTER_CENTER, "W", design::heavy(23.), p.on_accent,
                        );
                        ui.label(design::title(self.text("Quit Treadmill Wizard?", "Zakończyć Treadmill Wizard?"), 18.));
                    });
                    ui.add_space(8.);
                    ui.label(RichText::new(self.text(
                        "Closing the app disconnects the treadmill.\nDisconnecting does not stop the belt.",
                        "Zamknięcie aplikacji rozłączy bieżnię.\nRozłączenie nie zatrzymuje pasa.",
                    )).size(13.).color(p.muted));
                    ui.add_space(12.);
                    ui.columns(2, |cols| {
                        no = design::wide_button(
                            &mut cols[0], true, 40.,
                            egui::Button::new(self.text("Cancel", "Anuluj")).fill(p.inset),
                        ).clicked();
                        yes = design::wide_button(
                            &mut cols[1], true, 40.,
                            egui::Button::new(design::label(self.text("Quit", "Zakończ")).color(Color32::WHITE))
                                .fill(p.danger)
                                .stroke(egui::Stroke::NONE),
                        ).clicked();
                    });
                });
            if yes {
                self.quit_confirm = false;
                self.exit(ctx);
            }
            if no
                || (dialog.is_top_modal
                    && ctx.input_mut(|i| i.consume_key(egui::Modifiers::NONE, egui::Key::Escape)))
            {
                self.quit_confirm = false;
            }
        }
    }
}
fn history_row(
    ui: &mut egui::Ui,
    p: design::Palette,
    values: &[String; 6],
    widths: &[f32; 6],
    header: bool,
    selected: bool,
    stripe: bool,
) -> egui::Response {
    let (rect, response) = ui.allocate_exact_size(
        Vec2::new(ui.available_width(), if header { 30. } else { 34. }),
        if header {
            egui::Sense::hover()
        } else {
            egui::Sense::click()
        },
    );
    let bg = if selected {
        p.selected
    } else if header || stripe || response.hovered() {
        p.panel
    } else {
        p.bg
    };
    ui.painter().rect_filled(rect, 4., bg);
    let mut x = rect.left();
    for (i, value) in values.iter().enumerate() {
        let width = rect.width() * widths[i];
        let cell = egui::Rect::from_min_max(
            egui::pos2(x + 10., rect.top()),
            egui::pos2(x + width - 4., rect.bottom()),
        );
        ui.painter()
            .with_clip_rect(cell.intersect(ui.clip_rect()))
            .text(
                egui::pos2(cell.left(), cell.center().y),
                egui::Align2::LEFT_CENTER,
                value,
                if header {
                    design::bold(11.)
                } else {
                    egui::FontId::proportional(12.)
                },
                if header {
                    p.muted
                } else if selected {
                    p.accent
                } else {
                    p.text
                },
            );
        x += width;
    }
    response
}
