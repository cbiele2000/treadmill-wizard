"""Bleak worker living in a dedicated QThread, never blocks the Qt GUI."""
from __future__ import annotations

from i18n import tr, decimal_separator

import asyncio
import csv
import datetime as dt
import struct
import time
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from bleak import BleakClient, BleakScanner

from ftms import (SERVICE, TREADMILL_DATA, CONTROL_POINT, SPEED_RANGE, uuid16,
                  MACHINE_STATUS, TRAINING_STATUS, SessionTracker, control_reply)

LOG_DIR = Path.home() / "GymtekFTMS_logs"


class BLEWorker(QThread):
    message = pyqtSignal(str)
    connection = pyqtSignal(bool, str)
    measurement = pyqtSignal(object)
    speed_range = pyqtSignal(float, float, float)
    connection_progress = pyqtSignal(int, str)
    connection_failed = pyqtSignal(str)

    def __init__(self, device_name="FS-23AC47", stride_cm=75.0, parent=None):
        super().__init__(parent)
        self.device_name = device_name.strip()
        self.stride_cm = stride_cm
        self._loop = None
        self._main_task = None
        self._ready = False
        self._startup_speed = None
        self._startup_deadline = 0.0
        self._command_q = None
        self._stop_flag = False
        self._session = SessionTracker(stride_cm=stride_cm)
        self._client = None
        self._pending_op = None
        self._pending_future = None
        self._control_owned = False
        self._csv_writer = None
        self._csv_file = None
        self._log_file = None
        self._max_speed = 8.0
        self._min_speed = 1.0
        self._last_ui_emit = 0.0
        self._last_speed = None
        self._command_seq = 0
        self._probe_phase = "bez_testu"
        self._probe_csv_file = None
        self._probe_writer = None

    def _log(self, msg: str):
        line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
        self.message.emit(line)
        if self._log_file:
            self._log_file.write(line + "\n")
            self._log_file.flush()

    def send(self, action: str, value: float | None = None):
        """Called from GUI thread; asyncio queue is only accessed on worker loop."""
        loop = self._loop
        if loop and loop.is_running() and self._command_q is not None:
            self._command_seq += 1
            priority = -20 if action == "stop" else (-10 if action == "disconnect" else 10)
            item = (priority, self._command_seq, action, value)
            def enqueue():
                if action in ('stop', 'disconnect', 'speed'):
                    self._startup_speed = None
                self._command_q.put_nowait(item)
            loop.call_soon_threadsafe(enqueue)

    def stop_worker(self):
        self._stop_flag = True
        self.send("disconnect")
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._cancel_setup)

    def _cancel_setup(self):
        if not self._ready and self._main_task and not self._main_task.done():
            self._main_task.cancel()

    def run(self):
        try:
            asyncio.run(self._main())
        except asyncio.CancelledError:
            self._log(tr('Anulowano próbę połączenia.'))
        except Exception as exc:
            self._log(tr('BŁĄD: {0}', exc))
            if not self._stop_flag:
                self.connection_failed.emit(tr('Nie udało się połączyć: {0}', exc))
        finally:
            if self._csv_file:
                self._csv_file.close()
                self._csv_file = None
            if self._probe_csv_file:
                self._probe_csv_file.close()
                self._probe_csv_file = None
            if self._log_file:
                self._log_file.close()
                self._log_file = None
            self._loop = None
            self.connection.emit(False, tr('Rozłączono'))

    def _record_probe(self, uuid: str, payload: bytes):
        if not self._probe_writer:
            return
        now = dt.datetime.now().astimezone()
        self._probe_writer.writerow([
            now.isoformat(timespec="milliseconds"), f"{time.time():.3f}",
            self._probe_phase, uuid.lower(), payload.hex(" "),
            "" if self._session.speed_kmh is None else f"{self._session.speed_kmh:.2f}",
        ])
        self._probe_csv_file.flush()

    def _handle_vendor(self, characteristic, payload):
        uid = characteristic.uuid.lower() if hasattr(characteristic, "uuid") else str(characteristic).lower()
        self._record_probe(uid, bytes(payload))
        # The binary payload is deliberately NOT treated as a step counter.

    def _handle_data(self, _char, payload):
        raw = bytes(payload)
        self._record_probe(TREADMILL_DATA, raw)
        try:
            item = self._session.update(raw)
        except Exception as exc:
            self._log(tr('Nie można odczytać 2ACD: {0}', exc))
            return
        if self._csv_writer is not None:
            self._csv_writer.writerow([
                dt.datetime.now().isoformat(timespec="milliseconds"),
                item["speed_kmh"], f'{item["distance_m"]:.3f}',
                item["steps_estimated"], item["device_steps"], item["steps_source"], item["elapsed_s"],
                item["reported_distance_m"], f'0x{item["flags"]:04x}',
                item["raw_hex"]])
            self._csv_file.flush()
        now = time.monotonic()
        # UI only once per 0.4s or after speed changes, even if there are
        # multiple complementary 2ACD packets (some have More Data flag).
        changed = item["speed_kmh"] != self._last_speed
        if changed or now - self._last_ui_emit >= 0.45:
            self.measurement.emit(item)
            self._last_ui_emit = now
            self._last_speed = item["speed_kmh"]

    def _handle_training(self, _char, payload):
        p = bytes(payload)
        self._record_probe(TRAINING_STATUS, p)
        if len(p) >= 2:
            statuses = {0x01:tr('Gotowa'), 0x0d:tr('Trening'), 0x0e:tr('Rozgrzewka'), 0x0f:tr('Schładzanie')}
            self.connection.emit(True, statuses.get(p[1], tr('Status treningu: {0}', p.hex(' '))))
            self._log(f"Training Status: {p.hex(' ')}")

    def _handle_machine(self, _char, payload):
        p = bytes(payload)
        self._record_probe(MACHINE_STATUS, p)
        self._log(f"Machine Status: {p.hex(' ')}")
        if p[:1] == b"\x02":
            self._startup_speed = None
            self.connection.emit(True, tr('Zatrzymano / przycisk bezpieczeństwa'))

    def _handle_control(self, _char, payload):
        p = bytes(payload)
        self._record_probe(CONTROL_POINT, p)
        answer = control_reply(p)
        self._log(f"Control Point: {p.hex(' ')}")
        if answer and self._pending_future is not None and not self._pending_future.done():
            opcode, result = answer
            if opcode == self._pending_op:
                self._pending_future.set_result(result)

    async def _write_control(self, cmd: bytes):
        if self._client is None or not self._client.is_connected:
            raise RuntimeError(tr('Brak połączenia z bieżnią'))
        opcode = cmd[0]
        self._pending_op = opcode
        self._pending_future = asyncio.get_running_loop().create_future()
        try:
            self._log(tr('Wysyłam FTMS: {0}', cmd.hex(' ')))
            await self._client.write_gatt_char(CONTROL_POINT, cmd, response=True)
            try:
                result = await asyncio.wait_for(self._pending_future, timeout=3.0)
            except asyncio.TimeoutError:
                raise RuntimeError(tr('Brak odpowiedzi FTMS na komendę 0x{0:02x}. Nie kontynuuję.', opcode))
            if result != 0x01:
                codes = {2: tr('nieobsługiwane polecenie'), 3: tr('nieprawidłowy parametr'),
                         4: tr('operacja nie powiodła się'), 5: tr('brak uprawnień sterowania')}
                raise RuntimeError(
                    tr('Bieżnia odrzuciła komendę 0x{0:02x}: {1}', opcode, codes.get(result, tr("kod 0x{0:02x}", result))))
            self._log(tr('Odpowiedź FTMS: polecenie 0x{0:02x} zaakceptowane', opcode))
            return True
        finally:
            self._pending_future = None
            self._pending_op = None

    async def _ensure_control(self):
        if not self._control_owned:
            await self._write_control(b"\x00")
            self._control_owned = True
            self._log(tr('FTMS: przejęto sterowanie'))

    async def _command(self, action: str, value):
        self._log(tr('POLECENIE Z INTERFEJSU: {0}, wartość={1}', action, value))
        try:
            if action == "start":
                if self._startup_speed is not None:
                    raise RuntimeError(tr('Rozruch już trwa.'))
                if self._session.speed_kmh is not None and self._session.speed_kmh > 0.05:
                    raise RuntimeError(tr('Pas już pracuje; nie wysyłam ponownego START.'))
                speed = float(value)
                if not self._min_speed <= speed <= self._max_speed:
                    raise RuntimeError(tr('Prędkość poza zakresem obsługiwanym przez bieżnię'))
                await self._ensure_control()
                # Sequence documented by aradix85 for FitShow: reset, speed, start.
                await self._write_control(b"\x01")
                await self._write_control(b"\x02" + struct.pack("<H", round(speed * 100)))
                await self._write_control(b"\x07")
                if not self._stop_flag:
                    self._startup_speed = speed
                    self._startup_deadline = time.monotonic() + 15.0
                self._log(tr('START zaakceptowany przez moduł (zadano {0:.1f} km/h). Sprawdź ruch pasa.', speed))
            elif action == "speed":
                self._startup_speed = None
                speed = float(value)
                if not self._min_speed <= speed <= self._max_speed:
                    raise RuntimeError(tr('Prędkość poza zakresem obsługiwanym przez bieżnię'))
                if self._session.speed_kmh is None or self._session.speed_kmh <= 0.05:
                    raise RuntimeError(tr("Pas nie pracuje; najpierw START lub pilot."))
                await self._ensure_control()
                await self._write_control(b"\x02" + struct.pack("<H", round(speed * 100)))
                self._log(tr('Moduł przyjął żądanie prędkości {0:.1f} km/h; sprawdź odczyt z pasa, bo ACK nie potwierdza ruchu silnika.', speed))
            elif action == "stop":
                self._startup_speed = None
                await self._ensure_control()
                await self._write_control(b"\x08\x01")
                self._log(tr('STOP wysłany. Przycisk w programie NIE zastępuje awaryjnego STOP.'))
        except Exception as exc:
            self._log(tr('BŁĄD STEROWANIA: {0}', exc))

    async def _apply_startup_speed(self):
        """FitShow can reset the target during START; apply it once the belt moves."""
        target = self._startup_speed
        if target is None or self._stop_flag:
            return
        if time.monotonic() >= self._startup_deadline:
            self._startup_speed = None
            self._log(tr('Nie wykryto ruchu po START. Anulowano oczekujące ustawienie prędkości.'))
            return
        actual = self._session.speed_kmh
        if actual is None or actual <= 0.05:
            return
        self._startup_speed = None
        if abs(actual - target) < 0.05:
            return
        self._log(tr('Pas ruszył z {0:.1f} km/h. Ustawiam prędkość START: {1:.1f} km/h.', actual, target))
        await self._command('speed', target)

    async def _main(self):
        self._loop = asyncio.get_running_loop()
        self._main_task = asyncio.current_task()
        if self._stop_flag:
            return
        self._command_q = asyncio.PriorityQueue()
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        probe_path = LOG_DIR / f"test_krokow_ble_{stamp}.csv"
        self._probe_csv_file = probe_path.open("w", encoding="utf-8", newline="")
        self._probe_writer = csv.writer(self._probe_csv_file)
        self._probe_writer.writerow(["timestamp", "unix_s", "etap", "characteristic_uuid", "raw_hex", "speed_kmh"])
        self._log(tr('Zapis testu kroków: {0}', probe_path))
        self._log_file = (LOG_DIR / f"gymtek_{stamp}.log").open("w", encoding="utf-8")
        self._csv_file = (LOG_DIR / f"trening_{stamp}.csv").open("w", encoding="utf-8", newline="")
        self._csv_writer = csv.writer(self._csv_file)
        self._csv_writer.writerow(["timestamp", "speed_kmh", "estimated_distance_m",
                                   "estimated_steps", "steps_from_treadmill", "steps_source",
                                   "treadmill_time_s", "treadmill_distance_m",
                                   "flags", "packet_hex"])
        self._log(tr('Skanuję Bluetooth przez 10 s: {0}', self.device_name))
        self.connection_progress.emit(0, tr('Szukam {0}. Skanowanie Bluetooth trwa około 10 sekund.', self.device_name))
        device = None
        found = await BleakScanner.discover(timeout=10.0)
        for candidate in found:
            if (candidate.name or "").lower() == self.device_name.lower():
                device = candidate
                break
        if device is None:
            self._log(tr('Nie znaleziono bieżni. Wyłącz FitShow i sprawdź zasilanie.'))
            self.connection_failed.emit(tr('Nie znaleziono {0}. Sprawdź zasilanie i nazwę Bluetooth w ustawieniach. Zamknij FitShow, jeśli korzysta z bieżni.', self.device_name))
            return
        if self._stop_flag:
            return
        self._log(tr('Znaleziono: {0} ({1}). Łączenie...', device.name, device.address))
        self.connection.emit(False, tr('Łączenie...'))
        self.connection_progress.emit(1, tr('Znaleziono bieżnię. Nawiązuję połączenie Bluetooth…'))
        disconnected = asyncio.Event()
        loop = asyncio.get_running_loop()

        def on_disconnect(_client):
            loop.call_soon_threadsafe(disconnected.set)

        async with BleakClient(device, disconnected_callback=on_disconnect, timeout=20.0) as client:
            self._client = client
            if self._stop_flag:
                return
            self.connection_progress.emit(2, tr('Połączenie nawiązane. Przygotowuję odczyt danych i sterowanie…'))
            uuids = {s.uuid.lower() for s in client.services}
            if SERVICE not in uuids:
                self._log(tr('Ten moduł nie udostępnia usługi FTMS 1826.'))
                self.connection_failed.emit(tr('To urządzenie nie udostępnia usługi bieżni FTMS. Sprawdź nazwę Bluetooth w ustawieniach.'))
                return
            chars = {ch.uuid.lower(): ch for s in client.services for ch in s.characteristics}
            if TREADMILL_DATA not in chars:
                self._log(tr('Brak charakterystyki FTMS Treadmill Data 2ACD.'))
                self.connection_failed.emit(tr('Urządzenie nie udostępnia danych treningu. Sprawdź, czy wybrano właściwą bieżnię.'))
                return
            self._log(tr('Usługa FTMS 0x1826: OK'))
            for label, uid in (("Treadmill Data",TREADMILL_DATA),
                               ("Control Point",CONTROL_POINT),
                               ("Machine Status",MACHINE_STATUS),
                               ("Training Status",TRAINING_STATUS)):
                self._log(f"  {label}: {'TAK' if uid in chars else 'NIE'}")
            if SPEED_RANGE in chars:
                try:
                    raw = await client.read_gatt_char(SPEED_RANGE)
                    lo, hi, step = struct.unpack_from("<HHH", raw)
                    if 0 < lo <= hi and hi <= 10000:
                        self._min_speed, self._max_speed = lo / 100.0, hi / 100.0
                        self.speed_range.emit(self._min_speed, self._max_speed, step / 100.0)
                        self._log(tr('Prędkość: {0:.1f}–{1:.1f} km/h, krok {2:.1f}', self._min_speed, self._max_speed, step / 100))
                except Exception as exc:
                    self._log(tr('Nie udało się odczytać zakresu prędkości: {0}', exc))
            await client.start_notify(TREADMILL_DATA, self._handle_data)
            # Passive BLE diagnostics for potential manufacturer-specific step sensor.
            # Read only! No vendor writes or guessed control opcodes.
            watched = (
                uuid16("ffe4"), uuid16("fff1"), uuid16("b001"), uuid16("b002"),
            )
            for uid in watched:
                if uid in chars and "notify" in chars[uid].properties:
                    try:
                        await client.start_notify(uid, self._handle_vendor)
                        self._log(tr('Nasłuch kanału dodatkowego: {0}', uid.split('-')[0]))
                    except Exception as exc:
                        self._log(tr('Kanał {0} niedostępny: {1}', uid.split('-')[0], exc))
            for label, short in ((tr('Producent'), "2a29"), (tr('Model modułu'), "2a24"), ("Firmware", "2a26")):
                uid = uuid16(short)
                if uid in chars and "read" in chars[uid].properties:
                    try:
                        raw = await client.read_gatt_char(uid)
                        value = bytes(raw).decode("utf-8", errors="replace").strip("\x00 ")
                        self._log(f"{label}: {value[:100]}")
                    except Exception as exc:
                        self._log(tr('{0}: odczyt niedostępny ({1})', label, exc))
            if MACHINE_STATUS in chars:
                await client.start_notify(MACHINE_STATUS, self._handle_machine)
            if TRAINING_STATUS in chars:
                await client.start_notify(TRAINING_STATUS, self._handle_training)
            has_control = CONTROL_POINT in chars and "write" in chars[CONTROL_POINT].properties
            if has_control and "indicate" in chars[CONTROL_POINT].properties:
                await client.start_notify(CONTROL_POINT, self._handle_control)
            else:
                self._log(tr('UWAGA: FTMS Control Point nie jest dostępny; przyciski sterowania nie zadziałają.'))
            if self._stop_flag:
                return
            self._ready = True
            self.connection_progress.emit(3, tr('Bieżnia jest gotowa.'))
            self.connection.emit(True, tr('Połączono • odbieram FTMS'))
            self._log(tr('Nasłuch uruchomiony. Możesz uruchomić pas pilotem.'))
            while client.is_connected and not self._stop_flag and not disconnected.is_set():
                try:
                    _, _, action, value = await asyncio.wait_for(self._command_q.get(), timeout=0.35)
                except asyncio.TimeoutError:
                    await self._apply_startup_speed()
                    continue
                if action == "disconnect":
                    break
                if action == "probe_phase":
                    if value not in ("pusty_pas", "chodzenie", "bez_testu"):
                        self._log(tr("Nieznany etap testu: {0}", value))
                        continue
                    self._probe_phase = value
                    self._record_probe("MARKER", str(value).encode("ascii"))
                    self._log(tr('TEST KROKÓW — etap: {0}', value))
                    continue
                if not has_control:
                    self._log(tr('Sterowanie FTMS niedostępne w tym module'))
                else:
                    await self._command(action, value)
            self._log(tr('Zamykam połączenie BLE. Rozłączenie NIE zatrzymuje pasa bieżni!'))
            self._client = None
