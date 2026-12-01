use crate::{
    config::Settings,
    store::{Workout, local_time},
};
use anyhow::Result;
use std::{io::Write, path::Path};
pub fn export(path: &Path, rows: &[Workout], excel: bool, s: &Settings) -> Result<()> {
    let headers = [
        s.t("Session ID", "ID sesji"),
        s.t("Started", "Początek"),
        s.t("Ended", "Koniec"),
        s.t("Moving time (s)", "Czas ruchu (s)"),
        s.t("Distance (km)", "Dystans (km)"),
        s.t("Steps", "Kroki"),
        s.t("Average km/h", "Średnia km/h"),
        s.t("Max km/h", "Maks. km/h"),
        s.t("Step source", "Źródło kroków"),
        s.t("Status", "Status"),
        s.t("Treadmill", "Bieżnia"),
    ];
    let table: Vec<Vec<String>> = rows
        .iter()
        .map(|w| {
            vec![
                w.id.to_string(),
                local_time(w.started),
                local_time(w.ended),
                format!("{:.3}", w.duration),
                format!("{:.6}", w.distance / 1000.),
                w.steps.round().to_string(),
                format!(
                    "{:.3}",
                    if w.duration > 0. {
                        w.distance / w.duration * 3.6
                    } else {
                        0.
                    }
                ),
                w.max_speed.to_string(),
                source(&w.source, s).into(),
                status(&w.status, s).into(),
                w.device.clone(),
            ]
        })
        .collect();
    let mut tmp = tempfile::NamedTempFile::new_in(path.parent().unwrap_or(Path::new(".")))?;
    if excel {
        let mut book = rust_xlsxwriter::Workbook::new();
        for (index, chunk) in table.chunks(1_048_575).enumerate() {
            let sheet = book.add_worksheet();
            sheet.set_name(format!("History {}", index + 1))?;
            sheet.set_freeze_panes(1, 0)?;
            for (col, h) in headers.iter().enumerate() {
                sheet.write_string(0, col as u16, *h)?;
                sheet.set_column_width(col as u16, 24.)?;
            }
            for (r, row) in chunk.iter().enumerate() {
                for (c, v) in row.iter().enumerate() {
                    if [0, 3, 4, 5, 6, 7].contains(&c) {
                        sheet.write_number((r + 1) as u32, c as u16, v.parse::<f64>()?)?;
                    } else {
                        sheet.write_string((r + 1) as u32, c as u16, v)?;
                    }
                }
            }
        }
        if table.is_empty() {
            let sheet = book.add_worksheet();
            for (c, h) in headers.iter().enumerate() {
                sheet.write_string(0, c as u16, *h)?;
            }
        }
        tmp.write_all(&book.save_to_buffer()?)?;
    } else {
        tmp.write_all(&[0xef, 0xbb, 0xbf])?;
        let mut writer = csv::Writer::from_writer(&mut tmp);
        writer.write_record(headers)?;
        for row in table {
            writer.write_record(row.into_iter().map(|v| {
                if v.trim_start().starts_with(['=', '+', '-', '@']) {
                    format!("'{v}")
                } else {
                    v
                }
            }))?;
        }
        writer.flush()?;
    }
    tmp.as_file().sync_all()?;
    tmp.persist(path)?;
    Ok(())
}
pub fn status<'a>(value: &str, s: &'a Settings) -> &'a str {
    match value {
        "active" => s.t("In progress", "W toku"),
        "completed" => s.t("Completed", "Zakończony"),
        _ => s.t("Interrupted", "Przerwany"),
    }
}
pub fn source<'a>(value: &str, s: &'a Settings) -> &'a str {
    match value {
        "sensor" => s.t("Treadmill sensor", "Czujnik bieżni"),
        "estimated" => s.t("Estimated", "Szacowane"),
        _ => s.t("Partly estimated", "Częściowo szacowane"),
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn files() {
        let dir = tempfile::tempdir().unwrap();
        let row = Workout {
            device: "=malicious()".into(),
            steps: 42.,
            ..Default::default()
        };
        export(
            &dir.path().join("history.csv"),
            std::slice::from_ref(&row),
            false,
            &Settings::default(),
        )
        .unwrap();
        assert!(
            std::fs::read_to_string(dir.path().join("history.csv"))
                .unwrap()
                .contains("'=malicious()")
        );
        export(
            &dir.path().join("history.xlsx"),
            &[row],
            true,
            &Settings::default(),
        )
        .unwrap();
        assert!(
            std::fs::read(dir.path().join("history.xlsx"))
                .unwrap()
                .starts_with(b"PK")
        );
    }
}
