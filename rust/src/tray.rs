use crate::{
    config::Settings,
    store::{Totals, format_time},
};
use anyhow::Result;
use tray_icon::{
    MouseButton, MouseButtonState, TrayIcon, TrayIconBuilder, TrayIconEvent,
    menu::{Menu, MenuId, MenuItem, PredefinedMenuItem},
};
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Action {
    Toggle,
    Connect,
    Disconnect,
    Arm,
    Start,
    Stop,
    Minus,
    Plus,
    Preset(f64),
    Settings,
    History,
    Quit,
}
pub struct State {
    pub connected: bool,
    pub busy: bool,
    pub armed: bool,
    pub speed: Option<f64>,
    pub range: (f64, f64),
    pub can_control: bool,
}
pub struct Tray {
    icon: TrayIcon,
    items: Vec<(MenuItem, Action)>,
    status: MenuItem,
}
impl Tray {
    pub fn new(ctx: &eframe::egui::Context, s: &Settings) -> Result<Self> {
        let menu = Menu::new();
        let status = MenuItem::new("Treadmill Wizard", false, None);
        menu.append(&status)?;
        menu.append(&PredefinedMenuItem::separator())?;
        let mut items = Vec::new();
        for (title, action) in [
            ("START", Action::Start),
            ("STOP", Action::Stop),
            ("− 0.1 km/h", Action::Minus),
            ("+ 0.1 km/h", Action::Plus),
            ("2 km/h", Action::Preset(2.)),
            ("2.5 km/h", Action::Preset(2.5)),
            ("3 km/h", Action::Preset(3.)),
            (s.t("Enable controls", "Odblokuj sterowanie"), Action::Arm),
            (s.t("Connect treadmill", "Połącz bieżnię"), Action::Connect),
            (s.t("Disconnect", "Rozłącz"), Action::Disconnect),
            (
                s.t("Show / hide window", "Pokaż / ukryj okno"),
                Action::Toggle,
            ),
            (s.t("Settings", "Ustawienia"), Action::Settings),
            (
                s.t("Workout history", "Historia treningów"),
                Action::History,
            ),
            (
                s.t("Quit Treadmill Wizard", "Zakończ Treadmill Wizard"),
                Action::Quit,
            ),
        ] {
            let item = MenuItem::new(title, true, None);
            menu.append(&item)?;
            items.push((item, action));
        }
        let icon = TrayIconBuilder::new()
            .with_title("Treadmill Wizard")
            .with_tooltip("Treadmill Wizard")
            .with_menu(Box::new(menu))
            .with_menu_on_left_click(false)
            .build()?;
        let c = ctx.clone();
        tray_icon::menu::MenuEvent::set_event_handler(Some(
            move |event: tray_icon::menu::MenuEvent| {
                let _ = MENU_TX.get().map(|tx| tx.send(event.id));
                c.request_repaint();
            },
        ));
        let c = ctx.clone();
        TrayIconEvent::set_event_handler(Some(move |event: TrayIconEvent| {
            if matches!(
                event,
                TrayIconEvent::Click {
                    button: MouseButton::Left,
                    button_state: MouseButtonState::Up,
                    ..
                }
            ) {
                let _ = CLICK_TX.get().map(|tx| tx.send(()));
                c.request_repaint();
            }
        }));
        Ok(Self {
            icon,
            items,
            status,
        })
    }
    /// Exercise menu dispatch in the isolated native smoke test, without Bluetooth.
    pub fn smoke_quit(&self, ctx: &eframe::egui::Context) {
        let ctx = ctx.clone();
        if let Some((item, _)) = self
            .items
            .iter()
            .find(|(_, action)| *action == Action::Quit)
        {
            let id = item.id().clone();
            std::thread::spawn(move || {
                std::thread::sleep(std::time::Duration::from_millis(500));
                if let Some(tx) = MENU_TX.get() {
                    let _ = tx.send(id);
                    ctx.request_repaint();
                }
            });
        }
    }
    pub fn action(&self, id: &MenuId) -> Option<Action> {
        self.items
            .iter()
            .find(|(i, _)| i.id() == id)
            .map(|(_, a)| *a)
    }
    pub fn update(&self, s: &Settings, today: &Totals, session: &Totals, state: State) {
        let State {
            connected,
            busy,
            armed,
            speed,
            range,
            can_control,
        } = state;
        self.icon.set_title(Some(title(s, today, session)));
        let running = speed.is_some_and(|v| v > 0.05);
        self.status.set_text(if connected {
            format!(
                "{} · {:.1} km/h",
                s.t("Connected", "Połączono"),
                speed.unwrap_or(0.)
            )
        } else {
            s.t("Disconnected", "Rozłączono").into()
        });
        for (item, a) in &self.items {
            item.set_enabled(match a {
                Action::Connect => !busy && !connected,
                Action::Disconnect => connected || busy,
                Action::Start => connected && can_control && armed && !running,
                Action::Stop => connected && can_control,
                Action::Minus => {
                    connected && armed && can_control && running && speed.unwrap_or(0.) > range.0
                }
                Action::Plus => {
                    connected && armed && can_control && running && speed.unwrap_or(0.) < range.1
                }
                Action::Preset(v) => {
                    connected && armed && can_control && *v >= range.0 && *v <= range.1
                }
                Action::Arm => true,
                _ => true,
            });
            if *a == Action::Start {
                item.set_text(format!(
                    "START · {:.1} km/h",
                    s.start_speed_kmh.clamp(range.0, range.1)
                ));
            }
            if *a == Action::Arm {
                item.set_text(format!(
                    "{} {}",
                    if armed { "✓" } else { "" },
                    s.t("Enable controls", "Odblokuj sterowanie")
                ));
            }
        }
    }
}
pub fn title(s: &Settings, today: &Totals, session: &Totals) -> String {
    let parts: Vec<String> = s
        .menu_metrics
        .iter()
        .take(3)
        .map(|key| {
            let v = if key.starts_with("today_") {
                today
            } else {
                session
            };
            let text = if key.ends_with("steps") {
                format!("{:.0}", v.steps)
            } else if key.ends_with("distance") {
                format!("{:.2} km", v.distance / 1000.)
            } else {
                format_time(v.duration)
            };
            if s.language == "pl" {
                text.replace('.', ",")
            } else {
                text
            }
        })
        .collect();
    if parts.is_empty() {
        "Treadmill Wizard".into()
    } else {
        parts.join(" · ")
    }
}
use std::sync::{
    OnceLock,
    mpsc::{Receiver, Sender, channel},
};
static MENU_TX: OnceLock<Sender<MenuId>> = OnceLock::new();
static CLICK_TX: OnceLock<Sender<()>> = OnceLock::new();
pub fn channels() -> (Receiver<MenuId>, Receiver<()>) {
    let (tx, rx) = channel();
    let (ct, cr) = channel();
    let _ = MENU_TX.set(tx);
    let _ = CLICK_TX.set(ct);
    (rx, cr)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn compact() {
        let s = Settings::default();
        let t = Totals {
            steps: 42.,
            distance: 1250.,
            duration: 3661.,
        };
        assert_eq!(title(&s, &t, &t), "42 · 1.25 km · 1:01:01");
    }
}
