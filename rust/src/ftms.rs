use anyhow::{Result, ensure};
#[derive(Default, Debug, Clone)]
pub struct Packet {
    pub speed: Option<f64>,
    pub steps: Option<u16>,
    pub distance: Option<u32>,
    pub elapsed: Option<u16>,
}
pub fn decode(raw: &[u8]) -> Result<Packet> {
    ensure!(raw.len() >= 2, "FTMS: missing flags");
    let flags = u16::from_le_bytes([raw[0], raw[1]]);
    let mut i = 2;
    let mut take = |n: usize| -> Result<&[u8]> {
        ensure!(i + n <= raw.len(), "FTMS: truncated packet");
        let out = &raw[i..i + n];
        i += n;
        Ok(out)
    };
    let mut p = Packet::default();
    if flags & 1 == 0 {
        let b = take(2)?;
        p.speed = Some(u16::from_le_bytes([b[0], b[1]]) as f64 / 100.);
    }
    if flags & 2 != 0 {
        take(2)?;
    }
    if flags & 4 != 0 {
        let b = take(3)?;
        p.distance = Some(u32::from_le_bytes([b[0], b[1], b[2], 0]));
    }
    for (bit, size) in [(3, 4), (4, 4), (5, 1), (6, 1), (7, 5), (8, 1), (9, 1)] {
        if flags & (1 << bit) != 0 {
            take(size)?;
        }
    }
    if flags & (1 << 10) != 0 {
        let b = take(2)?;
        p.elapsed = Some(u16::from_le_bytes([b[0], b[1]]));
    }
    for (bit, size) in [(11, 2), (12, 4)] {
        if flags & (1 << bit) != 0 {
            take(size)?;
        }
    }
    if flags & (1 << 13) != 0 {
        let b = take(3)?;
        p.steps = Some(u16::from_le_bytes([b[0], b[1]]));
    }
    Ok(p)
}
#[derive(Clone, Debug, Default)]
pub struct Measurement {
    pub speed: Option<f64>,
    pub steps: Option<u16>,
    pub distance: f64,
    pub mono: f64,
    pub stamp: f64,
}
#[derive(Default)]
pub struct Tracker {
    pub last: Option<Measurement>,
}
impl Tracker {
    pub fn update(&mut self, raw: &[u8], mono: f64, stamp: f64) -> Result<Measurement> {
        let p = decode(raw)?;
        let mut m = self.last.clone().unwrap_or_default();
        if let Some(old) = &self.last {
            let dt = mono - old.mono;
            if (0. ..=2.5).contains(&dt)
                && let Some(v) = old.speed
            {
                m.distance += (v + p.speed.unwrap_or(v)) * 0.5 * dt / 3.6;
            }
        }
        if p.speed.is_some() {
            m.speed = p.speed;
        }
        if p.steps.is_some() {
            m.steps = p.steps;
        }
        m.mono = mono;
        m.stamp = stamp;
        self.last = Some(m.clone());
        Ok(m)
    }
}
pub fn speed_command(speed: f64) -> Vec<u8> {
    let n = (speed * 100.).round() as u16;
    vec![2, n as u8, (n >> 8) as u8]
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn complementary() {
        let mut t = Tracker::default();
        t.update(&[0, 0, 210, 0], 0., 0.).unwrap();
        let m = t.update(&[1, 32, 11, 0, 0], 1., 1.).unwrap();
        assert_eq!(m.speed, Some(2.1));
        assert_eq!(m.steps, Some(11));
        assert!((m.distance - 2.1 / 3.6).abs() < 1e-8);
    }
    #[test]
    fn truncation() {
        assert!(decode(&[0]).is_err());
        assert!(decode(&[0, 0, 1]).is_err());
        assert!(decode(&[1, 32, 2]).is_err());
    }
    #[test]
    fn gaps() {
        let mut t = Tracker::default();
        t.update(&[0, 0, 100, 0], 0., 0.).unwrap();
        assert_eq!(t.update(&[0, 0, 100, 0], 30., 30.).unwrap().distance, 0.);
    }
    #[test]
    fn captured() {
        let b = [
            0x8c, 5, 0x84, 3, 17, 0, 0, 0, 0, 0, 0, 1, 0, 255, 255, 255, 0, 19, 0,
        ];
        let p = decode(&b).unwrap();
        assert_eq!(p.speed, Some(9.));
        assert_eq!(p.distance, Some(17));
        assert_eq!(p.elapsed, Some(19));
    }
}
