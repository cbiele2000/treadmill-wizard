//! Shared visual system. System fonts are read from macOS, never redistributed.
use eframe::egui::{self, Color32, FontFamily, FontId, RichText, Stroke, Vec2};
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Palette {
    pub bg: Color32,
    pub panel: Color32,
    pub inset: Color32,
    pub line: Color32,
    pub text: Color32,
    pub muted: Color32,
    pub accent: Color32,
    pub on_accent: Color32,
    pub danger: Color32,
    pub selected: Color32,
    pub dark: bool,
}
fn c(hex: u32) -> Color32 {
    Color32::from_rgb((hex >> 16) as u8, (hex >> 8) as u8, hex as u8)
}
pub fn palette(theme: &str, system: Option<egui::Theme>) -> Palette {
    let name = if theme == "system" {
        if system == Some(egui::Theme::Light) {
            "light"
        } else {
            "dark"
        }
    } else {
        theme
    };
    match name {
        "light" => Palette {
            bg: c(0xF0F3F6),
            panel: c(0xFFFFFF),
            inset: c(0xE8EEF2),
            line: c(0xCAD4DD),
            text: c(0x172B3A),
            muted: c(0x526575),
            accent: c(0x007E70),
            on_accent: Color32::WHITE,
            danger: c(0xA32F49),
            selected: c(0xD7EEE8),
            dark: false,
        },
        "dark" => Palette {
            bg: c(0x171A1D),
            panel: c(0x22282E),
            inset: c(0x1B2025),
            line: c(0x3B4651),
            text: c(0xEFF3F7),
            muted: c(0xA4B3C2),
            accent: c(0x78DCC7),
            on_accent: c(0x07372F),
            danger: c(0x9F3A50),
            selected: c(0x28483F),
            dark: true,
        },
        _ => Palette {
            bg: c(0x0B1120),
            panel: c(0x142135),
            inset: c(0x0E1B2C),
            line: c(0x2B435B),
            text: c(0xEDF4FF),
            muted: c(0xA4BBD0),
            accent: c(0x2ADCC0),
            on_accent: c(0x052D29),
            danger: c(0xA1344C),
            selected: c(0x16473F),
            dark: true,
        },
    }
}
pub fn bold(size: f32) -> FontId {
    FontId::new(size, FontFamily::Name("bold".into()))
}
pub fn heavy(size: f32) -> FontId {
    FontId::new(size, FontFamily::Name("heavy".into()))
}
pub fn title(text: impl Into<String>, size: f32) -> RichText {
    RichText::new(text).font(heavy(size))
}
pub fn label(text: impl Into<String>) -> RichText {
    RichText::new(text).font(bold(12.))
}
pub fn fonts(ctx: &egui::Context) {
    let mut f = egui::FontDefinitions::default();
    let fallback = f.families[&FontFamily::Proportional].clone();
    for (key, file, family) in [
        ("regular", "Arial.ttf", FontFamily::Proportional),
        ("bold", "Arial Bold.ttf", FontFamily::Name("bold".into())),
        ("heavy", "Arial Black.ttf", FontFamily::Name("heavy".into())),
    ] {
        let names = f.families.entry(family).or_insert_with(|| fallback.clone());
        if let Ok(bytes) = std::fs::read(format!("/System/Library/Fonts/Supplemental/{file}")) {
            f.font_data
                .insert(key.into(), egui::FontData::from_owned(bytes).into());
            names.insert(0, key.into());
        }
    }
    ctx.set_fonts(f);
}
pub fn apply(ctx: &egui::Context, theme: &str) -> Palette {
    let p = palette(theme, ctx.system_theme());
    ctx.set_theme(if theme == "system" {
        egui::ThemePreference::System
    } else if p.dark {
        egui::ThemePreference::Dark
    } else {
        egui::ThemePreference::Light
    });
    let mut v = if p.dark {
        egui::Visuals::dark()
    } else {
        egui::Visuals::light()
    };
    v.panel_fill = p.bg;
    v.window_fill = p.panel;
    v.faint_bg_color = p.inset;
    v.extreme_bg_color = p.inset;
    v.override_text_color = Some(p.text);
    v.weak_text_color = Some(p.muted);
    v.window_stroke = Stroke::new(1_f32, p.line);
    v.window_corner_radius = 14.into();
    v.selection.bg_fill = p.selected;
    v.selection.stroke = Stroke::new(1_f32, p.accent);
    v.hyperlink_color = p.accent;
    for w in [
        &mut v.widgets.noninteractive,
        &mut v.widgets.inactive,
        &mut v.widgets.hovered,
        &mut v.widgets.active,
        &mut v.widgets.open,
    ] {
        w.bg_fill = p.panel;
        w.weak_bg_fill = p.panel;
        w.bg_stroke = Stroke::new(1_f32, p.line);
        w.fg_stroke = Stroke::new(1_f32, p.text);
        w.corner_radius = 9.into();
    }
    v.widgets.hovered.bg_fill = p.inset;
    v.widgets.hovered.weak_bg_fill = p.inset;
    v.widgets.hovered.bg_stroke = Stroke::new(1_f32, p.accent);
    v.widgets.active.bg_fill = p.selected;
    v.widgets.active.weak_bg_fill = p.selected;
    ctx.set_visuals(v);
    ctx.style_mut(|s| {
        s.spacing.item_spacing = Vec2::new(10., 10.);
        s.spacing.button_padding = Vec2::new(12., 9.);
        s.spacing.interact_size = Vec2::new(36., 32.);
        s.text_styles
            .insert(egui::TextStyle::Body, FontId::proportional(13.));
        s.text_styles
            .insert(egui::TextStyle::Small, FontId::proportional(11.));
        s.text_styles.insert(egui::TextStyle::Button, bold(12.));
        s.text_styles.insert(egui::TextStyle::Heading, heavy(23.));
    });
    p
}
pub fn panel(p: Palette) -> egui::Frame {
    egui::Frame::new()
        .fill(p.panel)
        .stroke(Stroke::new(1_f32, p.line))
        .corner_radius(16)
        .inner_margin(14.)
}
/// Full-width buttons stay centered even inside left-aligned card columns.
pub fn wide_button(
    ui: &mut egui::Ui,
    enabled: bool,
    height: f32,
    button: egui::Button<'_>,
) -> egui::Response {
    ui.add_enabled_ui(enabled, |ui| {
        ui.add_sized([ui.available_width(), height], button)
    })
    .inner
}
pub fn checkbox(ui: &mut egui::Ui, checked: &mut bool, text: &str) -> egui::Response {
    ui.scope(|ui| {
        ui.spacing_mut().interact_size.y = 22.;
        let v = ui.visuals_mut();
        for w in [
            &mut v.widgets.inactive,
            &mut v.widgets.hovered,
            &mut v.widgets.active,
        ] {
            w.corner_radius = 3.into();
        }
        ui.checkbox(checked, text)
    })
    .inner
}
pub fn number(value: f64, digits: usize, pl: bool) -> String {
    let v = format!("{value:.digits$}");
    if pl { v.replace('.', ",") } else { v }
}
pub fn steps(value: f64) -> String {
    let s = format!("{:.0}", value);
    let mut out = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i).is_multiple_of(3) {
            out.push(' ');
        }
        out.push(c);
    }
    out
}
#[cfg(test)]
mod tests {
    use super::*;
    fn lum(c: Color32) -> f64 {
        let v = [c.r(), c.g(), c.b()].map(|v| {
            let x = v as f64 / 255.;
            if x <= 0.04045 {
                x / 12.92
            } else {
                ((x + 0.055) / 1.055).powf(2.4)
            }
        });
        v[0] * 0.2126 + v[1] * 0.7152 + v[2] * 0.0722
    }
    fn contrast(a: Color32, b: Color32) -> f64 {
        let a = lum(a);
        let b = lum(b);
        (a.max(b) + 0.05) / (a.min(b) + 0.05)
    }
    #[test]
    fn themes_contrast() {
        for theme in ["light", "dark", "original"] {
            let p = palette(theme, None);
            assert_ne!(p.panel, p.bg);
            assert!(contrast(p.text, p.panel) > 7.);
            assert!(contrast(p.muted, p.panel) > 4.5);
            assert!(contrast(p.accent, p.panel) > 4.5);
            assert!(contrast(p.on_accent, p.accent) > 4.5);
        }
    }
    #[test]
    fn system_follows_os() {
        assert_eq!(
            palette("system", Some(egui::Theme::Light)),
            palette("light", None)
        );
        assert_eq!(
            palette("system", Some(egui::Theme::Dark)),
            palette("dark", None)
        );
    }
    #[test]
    fn themes_switch_without_restart_and_system_changes_repaint() {
        let ctx = egui::Context::default();
        for (theme, os) in [
            ("original", egui::Theme::Light),
            ("dark", egui::Theme::Light),
            ("light", egui::Theme::Dark),
            ("system", egui::Theme::Light),
            ("system", egui::Theme::Dark),
            ("light", egui::Theme::Dark),
            ("original", egui::Theme::Light),
        ] {
            let _ = ctx.run(
                egui::RawInput {
                    system_theme: Some(os),
                    ..Default::default()
                },
                |ctx| {
                    let p = apply(ctx, theme);
                    assert_eq!(p, palette(theme, Some(os)));
                    let v = ctx.style().visuals.clone();
                    assert_eq!(v.dark_mode, p.dark);
                    assert_eq!(v.panel_fill, p.bg);
                    assert_eq!(v.window_fill, p.panel);
                    assert_eq!(v.override_text_color, Some(p.text));
                    assert_eq!(v.widgets.inactive.bg_stroke.color, p.line);
                },
            );
            // The palette must survive into the following frame, including an OS theme change.
            let _ = ctx.run(
                egui::RawInput {
                    system_theme: Some(os),
                    ..Default::default()
                },
                |ctx| {
                    assert_eq!(ctx.style().visuals.panel_fill, palette(theme, Some(os)).bg);
                },
            );
        }
    }
    #[test]
    fn font_weights_and_local_numbers() {
        let ctx = egui::Context::default();
        fonts(&ctx);
        apply(&ctx, "dark");
        assert_eq!(ctx.style().text_styles[&egui::TextStyle::Button], bold(12.));
        assert_eq!(number(2.5, 1, true), "2,5");
        assert_eq!(steps(12345.), "12 345");
    }
}
