//! Serialized FTMS control: every next opcode requires a successful acknowledgement.
use crate::{ble::Command, ftms::speed_command};
use anyhow::{Result, bail, ensure};
use std::collections::VecDeque;
#[derive(Default)]
pub struct Control {
    queue: VecDeque<Vec<u8>>,
    pending: Option<(u8, f64)>,
    startup: Option<(f64, f64)>,
    start_target: Option<f64>,
}
impl Control {
    pub fn command(&mut self, c: Command, speed: Option<f64>, range: (f64, f64)) -> Result<()> {
        let moving = speed.is_some_and(|s| s > 0.05);
        match c {
            Command::Stop => {
                self.clear();
                self.queue.extend([vec![0], vec![8, 1]]);
            }
            Command::Start(v) => {
                ensure!(
                    !moving
                        && self.pending.is_none()
                        && self.queue.is_empty()
                        && self.startup.is_none(),
                    "Start rejected: belt moving or command pending"
                );
                validate(v, range)?;
                self.queue
                    .extend([vec![0], vec![1], speed_command(v), vec![7]]);
                self.start_target = Some(v);
            }
            Command::Speed(v) => {
                self.startup = None;
                self.start_target = None;
                ensure!(moving, "Start the belt first");
                ensure!(
                    self.pending.is_none() && self.queue.is_empty(),
                    "Previous command pending; try again"
                );
                validate(v, range)?;
                self.queue.extend([vec![0], speed_command(v)]);
            }
        }
        Ok(())
    }
    pub fn next(&mut self, now: f64) -> Option<Vec<u8>> {
        if self.pending.is_some() {
            return None;
        }
        let cmd = self.queue.pop_front()?;
        self.pending = Some((cmd[0], now));
        Some(cmd)
    }
    pub fn reply(&mut self, b: &[u8], now: f64) -> Result<()> {
        if b.len() < 3 || b[0] != 0x80 {
            return Ok(());
        }
        if let Some((op, _)) = self.pending
            && b[1] == op
        {
            self.pending = None;
            if b[2] != 1 {
                self.clear();
                bail!("FTMS rejected opcode 0x{op:02x}, result {}", b[2]);
            }
            if op == 7
                && let Some(v) = self.start_target.take()
            {
                self.startup = Some((v, now));
            }
        }
        Ok(())
    }
    pub fn tick(&mut self, now: f64, speed: Option<f64>) -> Result<()> {
        if self.pending.is_some_and(|(_, t)| now - t > 3.) {
            self.clear();
            bail!("No FTMS acknowledgement; command sequence cancelled");
        }
        if let Some((v, t)) = self.startup {
            if now - t >= 15. {
                self.startup = None;
            } else if let Some(actual) = speed.filter(|v| *v > 0.05) {
                self.startup = None;
                if (actual - v).abs() > 0.05 {
                    self.queue.push_back(speed_command(v));
                }
            }
        }
        Ok(())
    }
    pub fn machine_stopped(&mut self) {
        self.startup = None;
    }
    fn clear(&mut self) {
        self.queue.clear();
        self.pending = None;
        self.startup = None;
        self.start_target = None;
    }
}
fn validate(v: f64, r: (f64, f64)) -> Result<()> {
    ensure!(v.is_finite() && v >= r.0 && v <= r.1, "Speed out of range");
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    fn start(c: &mut Control) {
        c.command(Command::Start(2.5), Some(0.), (1., 8.)).unwrap();
        for cmd in [vec![0], vec![1], vec![2, 250, 0], vec![7]] {
            assert_eq!(c.next(0.), Some(cmd.clone()));
            assert!(c.next(0.).is_none());
            c.reply(&[0x80, cmd[0], 1], 0.).unwrap();
        }
    }
    #[test]
    fn handshake_and_reapply() {
        let mut c = Control::default();
        start(&mut c);
        c.tick(1., Some(0.)).unwrap();
        assert!(c.next(1.).is_none());
        c.tick(2., Some(1.)).unwrap();
        assert_eq!(c.next(2.), Some(vec![2, 250, 0]));
        c.reply(&[128, 2, 1], 2.).unwrap();
        c.tick(3., Some(1.)).unwrap();
        assert!(c.next(3.).is_none());
    }
    #[test]
    fn stop_cancels() {
        let mut c = Control::default();
        start(&mut c);
        c.command(Command::Stop, Some(1.), (1., 8.)).unwrap();
        assert_eq!(c.next(1.), Some(vec![0]));
        c.reply(&[128, 0, 1], 1.).unwrap();
        assert_eq!(c.next(1.), Some(vec![8, 1]));
        c.reply(&[128, 8, 1], 1.).unwrap();
        c.tick(2., Some(1.)).unwrap();
        assert!(c.next(2.).is_none());
    }
    #[test]
    fn failed_ack_aborts() {
        let mut c = Control::default();
        c.command(Command::Start(3.), Some(0.), (1., 8.)).unwrap();
        c.next(0.);
        assert!(c.reply(&[128, 0, 5], 1.).is_err());
        assert!(c.next(1.).is_none());
    }
    #[test]
    fn timeout_aborts() {
        let mut c = Control::default();
        c.command(Command::Start(3.), Some(0.), (1., 8.)).unwrap();
        c.next(0.);
        assert!(c.tick(4., None).is_err());
        assert!(c.next(4.).is_none());
    }
    #[test]
    fn unrelated_ack() {
        let mut c = Control::default();
        c.command(Command::Start(3.), Some(0.), (1., 8.)).unwrap();
        c.next(0.);
        c.reply(&[128, 2, 1], 1.).unwrap();
        assert!(c.next(1.).is_none());
    }
    #[test]
    fn startup_expiry() {
        let mut c = Control::default();
        start(&mut c);
        c.tick(16., Some(1.)).unwrap();
        assert!(c.next(16.).is_none());
    }
    #[test]
    fn invalid_speed_and_double_start() {
        let mut c = Control::default();
        assert!(c.command(Command::Start(f64::NAN), None, (1., 8.)).is_err());
        assert!(c.command(Command::Start(9.), None, (1., 8.)).is_err());
        assert!(c.command(Command::Start(2.), Some(3.), (1., 8.)).is_err());
        assert!(c.command(Command::Speed(2.), Some(0.), (1., 8.)).is_err());
        start(&mut c);
        assert!(c.command(Command::Start(2.), Some(0.), (1., 8.)).is_err());
    }
}
