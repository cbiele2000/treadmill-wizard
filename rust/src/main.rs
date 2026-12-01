mod app;
mod ble;
mod config;
mod control;
mod design;
mod export;
mod ftms;
mod store;
mod tray;
use anyhow::{Context, Result};
use fs2::FileExt;
fn launch() -> Result<()> {
    let smoke = std::env::args().any(|s| s == "--smoke-test");
    let demo = std::env::args().any(|s| s == "--demo");
    let temporary = if smoke || demo {
        Some(tempfile::tempdir()?)
    } else {
        None
    };
    let dir = temporary
        .as_ref()
        .map(|t| t.path().to_path_buf())
        .unwrap_or_else(config::data_dir);
    std::fs::create_dir_all(&dir)?;
    let lock = std::fs::OpenOptions::new()
        .create(true)
        .truncate(false)
        .read(true)
        .write(true)
        .open(dir.join("app.lock"))?;
    lock.try_lock_exclusive()
        .context("Treadmill Wizard is already running")?;
    let import = !smoke && !demo && std::env::var_os("GYMTEK_DATA_DIR").is_none();
    let mut settings = config::Settings::load(&dir, import)?;
    if smoke && std::env::var_os("GYMTEK_SMOKE_MINIMIZED").is_some() {
        settings.start_minimized = true;
    }
    if smoke || demo {
        if let Ok(theme) = std::env::var("GYMTEK_PREVIEW_THEME") {
            settings.theme = theme;
        }
        if let Ok(lang) = std::env::var("GYMTEK_PREVIEW_LANGUAGE") {
            settings.language = lang;
        }
    }
    settings.save(&dir)?;
    let old = std::path::PathBuf::from(std::env::var_os("HOME").unwrap_or_default())
        .join("GymtekFTMS_logs/workouts.sqlite3");
    let mut store = store::Store::open(
        &dir.join("workouts.sqlite3"),
        if import { Some(old.as_path()) } else { None },
    )?;
    if demo {
        use chrono::TimeZone;
        for offset in 0..3 {
            let day = chrono::Local::now().date_naive() - chrono::Duration::days(offset);
            let start = chrono::Local
                .from_local_datetime(&day.and_hms_opt(9, 0, 0).unwrap())
                .unwrap()
                .timestamp() as f64;
            let mut w = store.create(start, "DEMO", "sensor")?;
            w.duration = 3690. - offset as f64 * 650.;
            w.ended = start + w.duration;
            w.distance = w.duration * 2. / 3.6;
            w.steps = w.distance / 0.67;
            w.max_speed = 2.;
            w.status = "completed".into();
            store.save(&w)?;
        }
    }
    let options = eframe::NativeOptions {
        viewport: eframe::egui::ViewportBuilder::default()
            .with_title("Treadmill Wizard")
            .with_inner_size([940., 530.])
            .with_min_inner_size([880., 510.])
            .with_visible(!settings.start_minimized || demo),
        ..Default::default()
    };
    eframe::run_native(
        "Treadmill Wizard",
        options,
        Box::new(move |cc| {
            Ok(Box::new(app::App::new(
                cc, dir, settings, store, smoke, demo,
            )))
        }),
    )
    .map_err(|e| anyhow::anyhow!(e.to_string()))?;
    drop(lock);
    drop(temporary);
    Ok(())
}
fn main() {
    if let Err(e) = launch() {
        eprintln!("Treadmill Wizard: {e:#}");
        rfd::MessageDialog::new()
            .set_title("Treadmill Wizard")
            .set_description(format!("{e:#}"))
            .set_level(rfd::MessageLevel::Error)
            .show();
        std::process::exit(1);
    }
}
