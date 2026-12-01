use crate::ftms::Measurement;
use anyhow::Result;
use chrono::{Datelike, Duration, Local, NaiveDate, TimeZone};
use rusqlite::{Connection, params};
use std::path::Path;
#[derive(Clone, Default, Debug)]
pub struct Workout {
    pub id: i64,
    pub started: f64,
    pub ended: f64,
    pub duration: f64,
    pub distance: f64,
    pub steps: f64,
    pub max_speed: f64,
    pub source: String,
    pub status: String,
    pub device: String,
}
#[derive(Clone, Default, Debug)]
pub struct Totals {
    pub duration: f64,
    pub distance: f64,
    pub steps: f64,
}
impl Totals {
    pub fn add(&mut self, w: &Workout) {
        self.duration += w.duration;
        self.distance += w.distance;
        self.steps += w.steps.round();
    }
}
pub fn date(stamp: f64) -> NaiveDate {
    Local.timestamp_opt(stamp as i64, 0).unwrap().date_naive()
}
pub fn stamp() -> f64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
}
pub fn format_time(s: f64) -> String {
    let s = s.max(0.) as u64;
    if s >= 3600 {
        format!("{}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60)
    } else {
        format!("{}:{:02}", s / 60, s % 60)
    }
}
pub fn local_time(s: f64) -> String {
    Local
        .timestamp_opt(s as i64, 0)
        .unwrap()
        .format("%Y-%m-%d %H:%M:%S")
        .to_string()
}
pub fn period_start(index: usize) -> Option<NaiveDate> {
    let d = Local::now().date_naive();
    match index {
        0 => Some(d - Duration::days(d.weekday().num_days_from_monday() as i64)),
        1 => d.with_day(1),
        2 => Some(d - Duration::days(6)),
        3 => Some(d - Duration::days(29)),
        _ => None,
    }
}
pub struct Store {
    pub db: Connection,
}
impl Store {
    pub fn open(path: &Path, import: Option<&Path>) -> Result<Self> {
        if !path.exists()
            && let Some(old) = import.filter(|p| p.exists())
        {
            let source =
                Connection::open_with_flags(old, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
            let tmp = tempfile::NamedTempFile::new_in(path.parent().unwrap_or(Path::new(".")))?;
            {
                let mut dest = Connection::open(tmp.path())?;
                let backup = rusqlite::backup::Backup::new(&source, &mut dest)?;
                backup.run_to_completion(100, std::time::Duration::from_millis(10), None)?;
            }
            tmp.persist(path)?;
        }
        let db = Connection::open(path)?;
        db.busy_timeout(std::time::Duration::from_secs(3))?;
        db.execute_batch("PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS workouts(id INTEGER PRIMARY KEY,started REAL NOT NULL,ended REAL NOT NULL,duration REAL NOT NULL DEFAULT 0,distance REAL NOT NULL DEFAULT 0,steps REAL NOT NULL DEFAULT 0,max_speed REAL NOT NULL DEFAULT 0,source TEXT NOT NULL,status TEXT NOT NULL,device TEXT NOT NULL); CREATE INDEX IF NOT EXISTS workouts_started ON workouts(started); CREATE TABLE IF NOT EXISTS workout_days(workout_id INTEGER NOT NULL,day TEXT NOT NULL,duration REAL NOT NULL,distance REAL NOT NULL,steps REAL NOT NULL,PRIMARY KEY(workout_id,day)); INSERT INTO workout_days SELECT id,date(started,'unixepoch','localtime'),duration,distance,steps FROM workouts WHERE id NOT IN(SELECT workout_id FROM workout_days); UPDATE workouts SET status='interrupted' WHERE status='active';")?;
        Ok(Self { db })
    }
    pub fn create(&self, now: f64, device: &str, source: &str) -> Result<Workout> {
        self.db.execute(
            "INSERT INTO workouts(started,ended,source,status,device) VALUES(?1,?1,?2,'active',?3)",
            params![now, source, device],
        )?;
        Ok(Workout {
            id: self.db.last_insert_rowid(),
            started: now,
            ended: now,
            source: source.into(),
            status: "active".into(),
            device: device.into(),
            ..Default::default()
        })
    }
    pub fn save(&mut self, w: &Workout) -> Result<()> {
        let tx = self.db.transaction()?;
        let old: (f64, f64, f64, f64) = tx.query_row(
            "SELECT ended,duration,distance,steps FROM workouts WHERE id=?",
            [w.id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
        )?;
        let mut cursor = old.0;
        loop {
            let day = date(cursor);
            let next = day.succ_opt().unwrap().and_hms_opt(0, 0, 0).unwrap();
            let midnight = Local
                .from_local_datetime(&next)
                .earliest()
                .map(|d| d.timestamp() as f64)
                .unwrap_or(cursor + 86400.);
            let stop = w.ended.min(midnight);
            let fraction = if w.ended > old.0 {
                (stop - cursor) / (w.ended - old.0)
            } else {
                1.
            };
            tx.execute("INSERT INTO workout_days VALUES(?1,?2,?3,?4,?5) ON CONFLICT(workout_id,day) DO UPDATE SET duration=duration+excluded.duration,distance=distance+excluded.distance,steps=steps+excluded.steps",params![w.id,day.to_string(),(w.duration-old.1).max(0.)*fraction,(w.distance-old.2).max(0.)*fraction,(w.steps-old.3).max(0.)*fraction])?;
            if stop >= w.ended {
                break;
            }
            cursor = stop;
        }
        tx.execute("UPDATE workouts SET ended=?2,duration=?3,distance=?4,steps=?5,max_speed=?6,source=?7,status=?8 WHERE id=?1",params![w.id,w.ended,w.duration,w.distance,w.steps,w.max_speed,w.source,w.status])?;
        tx.commit()?;
        Ok(())
    }
    pub fn rows(&self, since: Option<NaiveDate>) -> Result<Vec<Workout>> {
        let start = since
            .and_then(|d| {
                Local
                    .from_local_datetime(&d.and_hms_opt(0, 0, 0).unwrap())
                    .earliest()
            })
            .map(|d| d.timestamp())
            .unwrap_or(0);
        let mut q=self.db.prepare("SELECT id,started,ended,duration,distance,steps,max_speed,source,status,device FROM workouts WHERE started>=? ORDER BY started DESC,id DESC")?;
        Ok(q.query_map([start], |r| {
            Ok(Workout {
                id: r.get(0)?,
                started: r.get(1)?,
                ended: r.get(2)?,
                duration: r.get(3)?,
                distance: r.get(4)?,
                steps: r.get(5)?,
                max_speed: r.get(6)?,
                source: r.get(7)?,
                status: r.get(8)?,
                device: r.get(9)?,
            })
        })?
        .collect::<rusqlite::Result<_>>()?)
    }
    pub fn daily(&self, day: NaiveDate) -> Result<Totals> {
        Ok(self.db.query_row("SELECT COALESCE(SUM(duration),0),COALESCE(SUM(distance),0),COALESCE(SUM(ROUND(steps)),0) FROM workout_days WHERE day=?",[day.to_string()],|r|Ok(Totals{duration:r.get(0)?,distance:r.get(1)?,steps:r.get(2)?}))?)
    }
}
#[derive(Default)]
pub struct Recorder {
    pub latest: Option<Workout>,
    previous: Option<Measurement>,
}
impl Recorder {
    pub fn active(&self) -> bool {
        self.latest.as_ref().is_some_and(|w| w.status == "active")
    }
    pub fn finish(&mut self, store: &mut Store, status: &str) -> Result<()> {
        if self.active() {
            let w = self.latest.as_mut().unwrap();
            w.status = status.into();
            store.save(w)?;
        }
        self.previous = None;
        Ok(())
    }
    pub fn observe(
        &mut self,
        store: &mut Store,
        m: Measurement,
        device: &str,
        stride: f64,
    ) -> Result<()> {
        let Some(speed) = m.speed else { return Ok(()) };
        let mut elapsed = self
            .previous
            .as_ref()
            .map(|p| m.mono - p.mono)
            .unwrap_or(0.);
        if self.active() && !(0. ..=10.).contains(&elapsed) {
            self.finish(store, "interrupted")?;
        }
        if !self.active() && speed > 0.05 {
            let mut w = store.create(
                m.stamp,
                device,
                if m.steps.is_some() {
                    "sensor"
                } else {
                    "estimated"
                },
            )?;
            w.max_speed = speed;
            self.latest = Some(w);
            self.previous = Some(m.clone());
            elapsed = 0.;
        }
        if self.active() {
            let w = self.latest.as_mut().unwrap();
            w.ended = m.stamp.max(w.ended);
            w.max_speed = w.max_speed.max(speed);
            if let Some(p) = &self.previous {
                if (0. ..=2.5).contains(&elapsed) {
                    w.duration += elapsed;
                }
                let d = (m.distance - p.distance).max(0.);
                w.distance += d;
                let source = if let (Some(a), Some(b)) = (p.steps, m.steps) {
                    w.steps += if b >= a { (b - a) as f64 } else { b as f64 };
                    "sensor"
                } else {
                    w.steps += d / (stride.max(20.) / 100.);
                    "estimated"
                };
                if w.source != source {
                    w.source = "mixed".into();
                }
            }
            store.save(w)?;
            if speed <= 0.05 {
                self.finish(store, "completed")?;
            }
        }
        self.previous = Some(m);
        Ok(())
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn sample(r: &mut Recorder, s: &mut Store, t: f64, v: f64, d: f64, n: u16) {
        r.observe(
            s,
            Measurement {
                speed: Some(v),
                steps: Some(n),
                distance: d,
                mono: t,
                stamp: 1000. + t,
            },
            "test",
            75.,
        )
        .unwrap();
    }
    #[test]
    fn sessions() {
        let mut s = Store::open(Path::new(":memory:"), None).unwrap();
        let mut r = Recorder::default();
        sample(&mut r, &mut s, 0., 3., 100., 200);
        sample(&mut r, &mut s, 1., 3., 101., 202);
        sample(&mut r, &mut s, 2., 0., 102., 204);
        assert_eq!(r.latest.as_ref().unwrap().steps, 4.);
        sample(&mut r, &mut s, 20., 0., 102., 204);
        assert_eq!(r.latest.as_ref().unwrap().duration, 2.);
        sample(&mut r, &mut s, 21., 3., 102., 204);
        assert_eq!(r.latest.as_ref().unwrap().steps, 0.);
        sample(&mut r, &mut s, 22., 0., 103., 205);
        assert_eq!(r.latest.as_ref().unwrap().steps, 1.);
        assert_eq!(s.rows(None).unwrap().len(), 2);
    }
    #[test]
    fn gap() {
        let mut s = Store::open(Path::new(":memory:"), None).unwrap();
        let mut r = Recorder::default();
        sample(&mut r, &mut s, 0., 3., 0., 0);
        sample(&mut r, &mut s, 1., 3., 1., 1);
        sample(&mut r, &mut s, 30., 3., 10., 20);
        let rows = s.rows(None).unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows.iter().map(|r| r.steps).sum::<f64>(), 1.);
    }
    #[test]
    fn midnight() {
        let mut s = Store::open(Path::new(":memory:"), None).unwrap();
        let start = Local
            .with_ymd_and_hms(2026, 10, 15, 23, 59, 59)
            .unwrap()
            .timestamp() as f64;
        let mut w = s.create(start, "test", "sensor").unwrap();
        w.ended = start + 2.;
        w.duration = 2.;
        w.steps = 4.;
        w.distance = 2.;
        s.save(&w).unwrap();
        s.save(&w).unwrap();
        assert_eq!(s.daily(date(start)).unwrap().steps, 2.);
        assert_eq!(s.daily(date(start + 2.)).unwrap().steps, 2.);
    }
    #[test]
    fn import_snapshot_preserves_source_and_recovers_active() {
        let dir = tempfile::tempdir().unwrap();
        let old = dir.path().join("python.sqlite3");
        let new = dir.path().join("rust.sqlite3");
        let mut source = Store::open(&old, None).unwrap();
        let mut w = source.create(1000., "test", "sensor").unwrap();
        w.ended = 1001.;
        w.steps = 12.;
        source.save(&w).unwrap();
        let dest = Store::open(&new, Some(&old)).unwrap();
        assert_eq!(dest.rows(None).unwrap()[0].steps, 12.);
        assert_eq!(dest.rows(None).unwrap()[0].status, "interrupted");
        assert_eq!(source.rows(None).unwrap()[0].status, "active");
        assert_eq!(dest.daily(date(1000.)).unwrap().steps, 12.);
    }
    #[test]
    fn sensor_reset_and_late_sensor() {
        let mut s = Store::open(Path::new(":memory:"), None).unwrap();
        let mut r = Recorder::default();
        sample(&mut r, &mut s, 0., 3., 0., 100);
        sample(&mut r, &mut s, 1., 3., 1., 102);
        sample(&mut r, &mut s, 2., 0., 2., 1);
        assert_eq!(r.latest.as_ref().unwrap().steps, 3.);
        let mut r = Recorder::default();
        for (t, n) in [(0., None), (1., None), (2., Some(500)), (3., Some(501))] {
            r.observe(
                &mut s,
                Measurement {
                    stamp: 2000. + t,
                    mono: t,
                    speed: Some(if t == 3. { 0. } else { 3. }),
                    distance: t * 0.75,
                    steps: n,
                },
                "test",
                75.,
            )
            .unwrap();
        }
        assert_eq!(r.latest.as_ref().unwrap().steps, 3.);
        assert_eq!(r.latest.as_ref().unwrap().source, "mixed");
    }
}
