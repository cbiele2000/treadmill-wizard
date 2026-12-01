use crate::{
    ftms::{Measurement, Tracker},
    store::stamp,
};
use anyhow::{Context, Result, bail};
use btleplug::{
    api::{
        Central, CharPropFlags, Characteristic, Manager as _, Peripheral as _, ScanFilter,
        WriteType,
    },
    platform::{Manager, Peripheral},
};
use futures::StreamExt;
use std::{
    path::PathBuf,
    sync::mpsc::Sender,
    time::{Duration, Instant},
};
use tokio::sync::{mpsc, watch};
use uuid::Uuid;
pub fn uuid(short: u16) -> Uuid {
    Uuid::from_u128(((short as u128) << 96) | 0x00001000800000805f9b34fb)
}
#[derive(Debug, Clone)]
pub enum Command {
    Start(f64),
    Speed(f64),
    Stop,
}
#[derive(Debug)]
pub enum Event {
    Progress(u8),
    Connected(bool),
    Range(f64, f64, f64),
    Data(Measurement),
    Log(String),
    Error(String),
    Disconnected,
}
pub struct Link {
    tx: mpsc::UnboundedSender<Command>,
    cancel: watch::Sender<bool>,
}
impl Link {
    pub fn connect(
        name: String,
        dir: PathBuf,
        events: Sender<Event>,
        ctx: eframe::egui::Context,
    ) -> Self {
        let (tx, rx) = mpsc::unbounded_channel();
        let (cancel, cancel_rx) = watch::channel(false);
        std::thread::spawn(move || {
            let notify = |e| {
                let _ = events.send(e);
                ctx.request_repaint();
            };
            let rt = match tokio::runtime::Builder::new_multi_thread()
                .enable_all()
                .build()
            {
                Ok(r) => r,
                Err(e) => {
                    notify(Event::Error(e.to_string()));
                    notify(Event::Disconnected);
                    return;
                }
            };
            rt.block_on(async {
                let mut peripheral = None;
                let mut cancel_rx = cancel_rx;
                let result = tokio::select! { biased;
                    _=cancel_rx.changed()=>Ok(()),
                    r=run(name,dir,rx,&notify,&mut peripheral)=>r,
                };
                if let Some(p) = peripheral {
                    let _ = tokio::time::timeout(Duration::from_secs(3), p.disconnect()).await;
                }
                if let Err(e) = result {
                    notify(Event::Error(format!("{e:#}")));
                }
                notify(Event::Disconnected);
            });
        });
        Self { tx, cancel }
    }
    pub fn send(&self, c: Command) {
        let _ = self.tx.send(c);
    }
    pub fn disconnect(&self) {
        let _ = self.cancel.send(true);
    }
}
impl Drop for Link {
    fn drop(&mut self) {
        self.disconnect();
    }
}
async fn write(p: &Peripheral, c: &Characteristic, data: &[u8]) -> Result<()> {
    tokio::time::timeout(
        Duration::from_secs(3),
        p.write(c, data, WriteType::WithResponse),
    )
    .await
    .context("Bluetooth write timed out")??;
    Ok(())
}
async fn run(
    name: String,
    dir: PathBuf,
    mut rx: mpsc::UnboundedReceiver<Command>,
    emit: &impl Fn(Event),
    slot: &mut Option<Peripheral>,
) -> Result<()> {
    emit(Event::Progress(1));
    let manager = Manager::new().await?;
    let adapter = manager
        .adapters()
        .await?
        .into_iter()
        .next()
        .context("Bluetooth adapter unavailable")?;
    adapter.start_scan(ScanFilter::default()).await?;
    let start = Instant::now();
    let found = loop {
        let mut found = None;
        for p in adapter.peripherals().await? {
            if p.properties()
                .await?
                .and_then(|p| p.local_name)
                .is_some_and(|n| n.eq_ignore_ascii_case(&name))
            {
                found = Some(p);
                break;
            }
        }
        if found.is_some() || start.elapsed() > Duration::from_secs(10) {
            break found;
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    };
    adapter.stop_scan().await?;
    let p = found
        .context("Treadmill not found. Check power, name and close FitShow / Python Gymtek.")?;
    *slot = Some(p.clone());
    emit(Event::Progress(2));
    tokio::time::timeout(Duration::from_secs(15), p.connect())
        .await
        .context("Connection timeout")??;
    tokio::time::timeout(Duration::from_secs(15), p.discover_services())
        .await
        .context("Service discovery timeout")??;
    let chars = p.characteristics();
    let data = chars
        .iter()
        .find(|c| c.uuid == uuid(0x2acd))
        .context("FTMS treadmill data unavailable")?;
    let control = chars
        .iter()
        .find(|c| {
            c.uuid == uuid(0x2ad9)
                && c.properties.contains(CharPropFlags::WRITE)
                && c.properties
                    .intersects(CharPropFlags::INDICATE | CharPropFlags::NOTIFY)
        })
        .cloned();
    let mut min = 1.;
    let mut max = 8.;
    let mut step = 0.1;
    if let Some(c) = chars.iter().find(|c| c.uuid == uuid(0x2ad4))
        && let Ok(Ok(b)) = tokio::time::timeout(Duration::from_secs(3), p.read(c)).await
        && b.len() >= 6
    {
        min = u16::from_le_bytes([b[0], b[1]]) as f64 / 100.;
        max = u16::from_le_bytes([b[2], b[3]]) as f64 / 100.;
        step = u16::from_le_bytes([b[4], b[5]]) as f64 / 100.;
        if min > max || max == 0. {
            min = 1.;
            max = 8.;
        }
        step = step.max(0.01);
    }
    emit(Event::Range(min, max, step));
    emit(Event::Progress(3));
    let mut notifications = p.notifications().await?;
    tokio::time::timeout(Duration::from_secs(5), p.subscribe(data))
        .await
        .context("Subscription timeout")??;
    if let Some(c) = &control {
        tokio::time::timeout(Duration::from_secs(5), p.subscribe(c))
            .await
            .context("Control subscription timeout")??;
    }
    for c in chars.iter().filter(|c| {
        [
            uuid(0x2ada),
            uuid(0x2ad3),
            uuid(0xffe4),
            uuid(0xfff1),
            uuid(0xb001),
            uuid(0xb002),
        ]
        .contains(&c.uuid)
            && c.properties
                .intersects(CharPropFlags::NOTIFY | CharPropFlags::INDICATE)
    }) {
        let _ = tokio::time::timeout(Duration::from_secs(2), p.subscribe(c)).await;
    }
    emit(Event::Connected(control.is_some()));
    let mut tracker = Tracker::default();
    let origin = Instant::now();
    let mut interval = tokio::time::interval(Duration::from_millis(200));
    let mut controller = crate::control::Control::default();
    let mut commands_done = false;
    let mut log = csv::Writer::from_path(dir.join(format!(
        "telemetry-{}.csv",
        chrono::Local::now().format("%Y%m%d-%H%M%S")
    )))?;
    log.write_record([
        "timestamp",
        "uuid",
        "raw_hex",
        "speed_kmh",
        "distance_m",
        "sensor_steps",
    ])?;
    loop {
        tokio::select! {biased;
            command=rx.recv(), if !commands_done=>{
                let Some(command)=command else {commands_done=true;continue};
                if control.is_none(){emit(Event::Error("FTMS control unavailable".into()));continue;}
                if matches!(command,Command::Stop){while rx.try_recv().is_ok(){}}
                if let Err(e)=controller.command(command,tracker.last.as_ref().and_then(|m|m.speed),(min,max)){emit(Event::Error(e.to_string()));}

            },
            n=notifications.next()=>{
                let Some(n)=n else {bail!("Bluetooth notification stream ended")};
                if n.uuid==uuid(0x2acd){match tracker.update(&n.value,origin.elapsed().as_secs_f64(),stamp()){Ok(m)=>emit(Event::Data(m)),Err(e)=>emit(Event::Log(e.to_string()))}}
                if n.uuid==uuid(0x2ada)&&n.value.first()==Some(&2){controller.machine_stopped();}
                if n.uuid==uuid(0x2ad9)&& let Err(e)=controller.reply(&n.value,origin.elapsed().as_secs_f64()){emit(Event::Error(e.to_string()));}
                let m=tracker.last.clone().unwrap_or_default();
                log.write_record([stamp().to_string(),n.uuid.to_string(),n.value.iter().map(|b|format!("{b:02x}")).collect::<Vec<_>>().join(" "),m.speed.map(|v|v.to_string()).unwrap_or_default(),m.distance.to_string(),m.steps.map(|v|v.to_string()).unwrap_or_default()])?;log.flush()?;
            },
            _=interval.tick()=>{
                if !p.is_connected().await? {bail!("Bluetooth disconnected")}
                if let Err(e)=controller.tick(origin.elapsed().as_secs_f64(),tracker.last.as_ref().and_then(|m|m.speed)){emit(Event::Error(e.to_string()));}
            }
        }
        if let (Some(cmd), Some(c)) = (
            controller.next(origin.elapsed().as_secs_f64()),
            control.as_ref(),
        ) {
            emit(Event::Log(format!("FTMS TX: {cmd:02x?}")));
            write(&p, c, &cmd).await?;
        }
    }
}
