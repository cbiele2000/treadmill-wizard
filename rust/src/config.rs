use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

pub const METRICS: [&str; 6] = [
    "today_steps",
    "today_distance",
    "today_time",
    "session_steps",
    "session_distance",
    "session_time",
];
#[derive(Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct Settings {
    pub device: String,
    pub language: String,
    pub theme: String,
    pub stride_cm: f64,
    pub goal_steps: u64,
    pub start_speed_kmh: f64,
    pub auto_connect: bool,
    pub auto_control: bool,
    pub start_minimized: bool,
    pub menu_metrics: Vec<String>,
    pub daily_goal_sound_date: String,
}
impl Default for Settings {
    fn default() -> Self {
        Self {
            device: "FS-23AC47".into(),
            language: "en".into(),
            theme: "original".into(),
            stride_cm: 75.,
            goal_steps: 2000,
            start_speed_kmh: 2.,
            auto_connect: false,
            auto_control: false,
            start_minimized: false,
            menu_metrics: METRICS[3..].iter().map(|s| s.to_string()).collect(),
            daily_goal_sound_date: String::new(),
        }
    }
}
impl Settings {
    pub fn load(dir: &Path, import: bool) -> Result<Self> {
        let file = dir.join("settings.json");
        let mut s = if file.exists() {
            serde_json::from_slice(&std::fs::read(file)?)?
        } else {
            let mut s = Self::default();
            if import {
                s.import_python();
            }
            s
        };
        s.sanitize();
        Ok(s)
    }
    pub fn sanitize(&mut self) {
        if !["en", "pl"].contains(&self.language.as_str()) {
            self.language = "en".into();
        }
        if !["original", "dark", "light", "system"].contains(&self.theme.as_str()) {
            self.theme = "original".into();
        }
        if !self.stride_cm.is_finite() {
            self.stride_cm = 75.;
        }
        self.stride_cm = self.stride_cm.clamp(20., 200.);
        if !self.start_speed_kmh.is_finite() {
            self.start_speed_kmh = 2.;
        }
        self.start_speed_kmh = self.start_speed_kmh.clamp(1., 8.);
        self.goal_steps = self.goal_steps.clamp(100, 100000);
        let mut seen = Vec::new();
        self.menu_metrics.retain(|m| {
            if METRICS.contains(&m.as_str()) && !seen.contains(m) {
                seen.push(m.clone());
                true
            } else {
                false
            }
        });
        self.menu_metrics.truncate(3);
    }
    pub fn save(&self, dir: &Path) -> Result<()> {
        use std::io::Write;
        let mut f = tempfile::NamedTempFile::new_in(dir)?;
        f.write_all(&serde_json::to_vec_pretty(self)?)?;
        f.as_file().sync_all()?;
        f.persist(dir.join("settings.json"))?;
        Ok(())
    }
    fn import_python(&mut self) {
        let Some(home) = std::env::var_os("HOME") else {
            return;
        };
        let path =
            PathBuf::from(home).join("Library/Preferences/com.gymtekftms.GymtekDesktop.plist");
        let Ok(plist::Value::Dictionary(d)) = plist::Value::from_file(path) else {
            return;
        };
        for (key, target) in [
            ("device", &mut self.device),
            ("language", &mut self.language),
            ("theme", &mut self.theme),
            ("daily_goal_sound_date", &mut self.daily_goal_sound_date),
        ] {
            if let Some(v) = d.get(key).and_then(|v| v.as_string()) {
                *target = v.to_owned();
            }
        }
        for (key, target) in [
            ("auto_connect", &mut self.auto_connect),
            ("auto_control", &mut self.auto_control),
            ("start_minimized", &mut self.start_minimized),
        ] {
            if let Some(v) = d.get(key).and_then(|v| v.as_boolean()) {
                *target = v;
            }
        }
        for (key, target) in [
            ("stride_cm", &mut self.stride_cm),
            ("start_speed_kmh", &mut self.start_speed_kmh),
        ] {
            if let Some(v) = d.get(key)
                && let Some(n) = v
                    .as_real()
                    .or_else(|| v.as_unsigned_integer().map(|n| n as f64))
                    .or_else(|| v.as_string().and_then(|s| s.parse().ok()))
            {
                *target = n;
            }
        }
        if let Some(n) = d.get("goal_steps").and_then(|v| v.as_unsigned_integer()) {
            self.goal_steps = n;
        }
        if let Some(a) = d.get("menu_metrics").and_then(|v| v.as_array()) {
            self.menu_metrics = a
                .iter()
                .filter_map(|v| v.as_string().map(str::to_owned))
                .collect();
        }
    }
    pub fn t<'a>(&self, en: &'a str, pl: &'a str) -> &'a str {
        if self.language == "pl" { pl } else { en }
    }
}
pub fn data_dir() -> PathBuf {
    std::env::var_os("GYMTEK_DATA_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(std::env::var_os("HOME").unwrap_or_default())
                .join("Library/Application Support/Gymtek Rust")
        })
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn all_settings_survive_restart_and_can_be_disabled() {
        let dir = tempfile::tempdir().unwrap();
        let mut s = Settings {
            device: "My treadmill".into(),
            language: "pl".into(),
            theme: "system".into(),
            stride_cm: 68.,
            goal_steps: 7500,
            start_speed_kmh: 2.5,
            auto_connect: true,
            auto_control: true,
            start_minimized: true,
            menu_metrics: vec!["today_steps".into(), "session_time".into()],
            daily_goal_sound_date: "2026-11-25".into(),
        };
        s.save(dir.path()).unwrap();
        let restored = Settings::load(dir.path(), false).unwrap();
        assert_eq!(
            serde_json::to_value(&s).unwrap(),
            serde_json::to_value(&restored).unwrap()
        );
        assert_eq!(restored.t("Settings", "Ustawienia"), "Ustawienia");
        s.auto_connect = false;
        s.auto_control = false;
        s.start_minimized = false;
        s.menu_metrics.clear();
        s.language = "en".into();
        s.theme = "light".into();
        s.save(dir.path()).unwrap();
        let restored = Settings::load(dir.path(), false).unwrap();
        assert_eq!(
            serde_json::to_value(&s).unwrap(),
            serde_json::to_value(&restored).unwrap()
        );
        assert_eq!(restored.t("Settings", "Ustawienia"), "Settings");
    }
    #[test]
    fn selection_limit_and_roundtrip() {
        let dir = tempfile::tempdir().unwrap();
        let mut s = Settings {
            menu_metrics: vec![
                "bad".into(),
                "today_steps".into(),
                "today_steps".into(),
                "today_time".into(),
                "session_steps".into(),
                "session_time".into(),
            ],
            ..Default::default()
        };
        s.sanitize();
        assert_eq!(s.menu_metrics.len(), 3);
        s.start_minimized = true;
        s.save(dir.path()).unwrap();
        assert!(Settings::load(dir.path(), false).unwrap().start_minimized);
    }
}
