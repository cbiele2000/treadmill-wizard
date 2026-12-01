"""FTMS treadmill packet decoding + independent session measurements.

Only a subset of the FTMS characteristics is necessary to read Gymtek data.
Uses the standard Bluetooth SIG format, and the public protocol notes for
FitShow modules: https://github.com/aradix85/fitshow-treadmill-accessible
"""
from __future__ import annotations

from i18n import tr, decimal_separator

import time
from dataclasses import dataclass

BASE = "-0000-1000-8000-00805f9b34fb"

def uuid16(short: str) -> str:
    return "0000" + short.lower() + BASE

SERVICE = uuid16("1826")
TREADMILL_DATA = uuid16("2acd")
CONTROL_POINT = uuid16("2ad9")
MACHINE_STATUS = uuid16("2ada")
TRAINING_STATUS = uuid16("2ad3")
SPEED_RANGE = uuid16("2ad4")

class PacketError(ValueError):
    pass


def decode_treadmill_data(data: bytes) -> dict:
    """Decode 0x2ACD. Flag bit 0 is *More Data*: speed ABSENT if set."""
    b = bytes(data)
    if len(b) < 2:
        raise PacketError(tr('Brak dwubajtowych flag FTMS'))
    flags = int.from_bytes(b[:2], "little")
    idx = 2
    result = {"flags": flags, "speed_kmh": None, "distance_m": None,
              "elapsed_s": None, "incline_percent": None, "energy_kcal": None,
              "device_steps": None}

    def take(n):
        nonlocal idx
        if idx + n > len(b):
            raise PacketError(tr('Niepełny pakiet 2ACD: {0} (flags=0x{1:04x})', b.hex(' '), flags))
        piece = b[idx:idx+n]
        idx += n
        return piece

    if not flags & 1:
        result["speed_kmh"] = int.from_bytes(take(2), "little") / 100.0
    if flags & (1 << 1):
        result["average_speed_kmh"] = int.from_bytes(take(2), "little") / 100.0
    if flags & (1 << 2):
        result["distance_m"] = int.from_bytes(take(3), "little")
    if flags & (1 << 3):
        result["incline_percent"] = int.from_bytes(take(2), "little", signed=True) / 10.0
        take(2)  # ramp angle
    if flags & (1 << 4):
        take(4)  # positive and negative elevation gain
    if flags & (1 << 5):
        take(1)
    if flags & (1 << 6):
        take(1)
    if flags & (1 << 7):
        result["energy_kcal"] = int.from_bytes(take(2), "little")
        take(3)  # calories/hour (2), calories/minute (1)
    if flags & (1 << 8):
        result["heart_rate_bpm"] = take(1)[0]
    if flags & (1 << 9):
        take(1)
    if flags & (1 << 10):
        result["elapsed_s"] = int.from_bytes(take(2), "little")
    if flags & (1 << 11):
        take(2)
    if flags & (1 << 12):
        take(4)
    # Non-standard extension used by this FITSHOW FS-BT-D2.
    # The Gymtek capture has '01 20 NN NN 00' once each second.
    # In a matched empty-belt / walking trial the NN field was constant
    # on an empty belt, increasing 0 -> 20 only during walking.
    # Other FTMS firmwares (e.g. some KingSmith variants) also use bit 13
    # for a uint16 step count plus one reserved byte.
    if flags & (1 << 13):
        result["device_steps"] = int.from_bytes(take(2), "little")
        result["step_extension_reserved"] = take(1)[0]
    return result


@dataclass
class SessionTracker:
    """Calculates session distance from speed when belt reports zero distance.

    The estimate is not an independently measured step count. This class
    never assumes that a missing speed field means zero speed.
    """
    stride_cm: float = 75.0
    estimated_distance_m: float = 0.0
    speed_kmh: float | None = None
    reported_distance_m: int | None = None
    reported_elapsed_s: int | None = None
    device_steps: int | None = None
    last_update: float | None = None
    started_mono: float | None = None

    def update(self, raw: bytes, now: float | None = None) -> dict:
        p = decode_treadmill_data(raw)
        current = time.monotonic() if now is None else now
        incoming_speed = p.get("speed_kmh")
        if self.last_update is not None and self.speed_kmh is not None:
            seconds = current - self.last_update
            if 0 <= seconds <= 2.5:
                v = self.speed_kmh if incoming_speed is None else (self.speed_kmh + incoming_speed) / 2.0
                self.estimated_distance_m += v * seconds / 3.6
        self.last_update = current
        if incoming_speed is not None:
            self.speed_kmh = incoming_speed
            if incoming_speed > 0.05 and self.started_mono is None:
                self.started_mono = current
        if p.get("distance_m") is not None:
            self.reported_distance_m = p["distance_m"]
        if p.get("elapsed_s") is not None:
            self.reported_elapsed_s = p["elapsed_s"]
        if p.get("device_steps") is not None:
            self.device_steps = p["device_steps"]
        elapsed = self.reported_elapsed_s
        if elapsed is None and self.started_mono is not None:
            elapsed = max(0, int(current - self.started_mono))
        steps = int(self.estimated_distance_m / (self.stride_cm / 100.0))
        return {"speed_kmh": self.speed_kmh,
                "device_steps": self.device_steps,
                "steps_source": "sensor" if self.device_steps is not None else "estimated",
                "distance_m": self.estimated_distance_m,
                "steps_estimated": steps,
                "elapsed_s": elapsed,
                "reported_distance_m": self.reported_distance_m,
                "incline_percent": p.get("incline_percent"),
                "energy_kcal": p.get("energy_kcal"),
                "flags": p["flags"], "raw_hex": raw.hex(" ")}


def control_reply(data: bytes) -> tuple[int, int] | None:
    b = bytes(data)
    if len(b) >= 3 and b[0] == 0x80:
        return b[1], b[2]
    return None
