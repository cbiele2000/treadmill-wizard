"""Local, crash-resilient workout storage and motion-based session recording."""
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import time


def period_start(period, now=None):
    now = now or datetime.now().astimezone()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'week':
        return day - timedelta(days=day.weekday())
    if period == 'month':
        return day.replace(day=1)
    if period == '7days':
        return day - timedelta(days=6)
    if period == '30days':
        return day - timedelta(days=29)
    return None


class WorkoutStore:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('''CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY, started REAL NOT NULL, ended REAL NOT NULL,
            duration REAL NOT NULL DEFAULT 0, distance REAL NOT NULL DEFAULT 0,
            steps REAL NOT NULL DEFAULT 0, max_speed REAL NOT NULL DEFAULT 0,
            source TEXT NOT NULL, status TEXT NOT NULL, device TEXT NOT NULL
        )''')
        self.db.execute('CREATE INDEX IF NOT EXISTS workouts_started ON workouts(started)')
        # An unfinished row survives a crash, but cannot be called a completed workout.
        self.db.execute("UPDATE workouts SET status='interrupted' WHERE status='active'")
        self.db.execute("""CREATE TABLE IF NOT EXISTS workout_days (
            workout_id INTEGER NOT NULL, day TEXT NOT NULL, duration REAL NOT NULL,
            distance REAL NOT NULL, steps REAL NOT NULL,
            PRIMARY KEY (workout_id, day))""")
        # Older recordings have no interval data; preserve their start-date attribution.
        self.db.execute("""INSERT INTO workout_days
            SELECT id, date(started, 'unixepoch', 'localtime'), duration, distance, steps
            FROM workouts WHERE id NOT IN (SELECT workout_id FROM workout_days)""")
        self.db.commit()

    def create(self, stamp, device, source):
        with self.db:
            return self.db.execute('''INSERT INTO workouts
                (started, ended, source, status, device) VALUES (?, ?, ?, 'active', ?)''',
                (stamp, stamp, source, device)).lastrowid

    def save(self, row):
        with self.db:
            old = self.db.execute('SELECT * FROM workouts WHERE id=?', (row['id'],)).fetchone()
            begin, end = old['ended'], row['ended']
            cursor = begin
            while True:
                local = datetime.fromtimestamp(cursor)
                midnight = (local.replace(hour=0, minute=0, second=0, microsecond=0)
                            + timedelta(days=1)).timestamp()
                stop = min(end, midnight)
                fraction = (stop - cursor) / (end - begin) if end > begin else 1
                increments = [max(0, row[key] - old[key]) * fraction
                              for key in ('duration', 'distance', 'steps')]
                self.db.execute("""INSERT INTO workout_days VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(workout_id, day) DO UPDATE SET
                    duration=duration+excluded.duration,
                    distance=distance+excluded.distance, steps=steps+excluded.steps""",
                    (row['id'], local.date().isoformat(), *increments))
                if stop >= end:
                    break
                cursor = stop
            self.db.execute('''UPDATE workouts SET ended=:ended, duration=:duration,
                distance=:distance, steps=:steps, max_speed=:max_speed,
                source=:source, status=:status WHERE id=:id''', row)

    def rows(self, since=None):
        return [dict(row) for row in self.db.execute(
            'SELECT * FROM workouts WHERE started >= ? ORDER BY started DESC, id DESC',
            (since.timestamp() if since else 0,))]

    def daily_rows(self, day):
        return [dict(row) for row in self.db.execute(
            """SELECT d.duration, d.distance, d.steps, w.source
               FROM workout_days d JOIN workouts w ON w.id=d.workout_id
               WHERE d.day=?""", (day.isoformat(),))]

    def close(self):
        self.db.close()


class WorkoutRecorder:
    """Each observed start/stop is one session; never backfill unseen activity.

    Distance uses the app's integrated speed estimate. Sensor steps are deltas,
    not the treadmill's lifetime/session counter. Missing sensor data uses stride.
    """
    def __init__(self, store):
        self.store = store
        self.active = None
        self.latest = None
        self.previous = None
        self.last_mono = None

    def observe(self, data, device, stride_cm=75, now=None, mono=None):
        now = time.time() if now is None else now
        mono = time.monotonic() if mono is None else mono
        speed = data.get('speed_kmh')
        if speed is None:
            return
        speed = max(0, float(speed))
        elapsed = mono - self.last_mono if self.last_mono is not None else 0
        if self.active and (elapsed > 10 or elapsed < 0):
            self.finish('interrupted')
        previous = self.previous
        moving = speed > .05
        if not self.active and moving:
            source = 'sensor' if data.get('device_steps') is not None else 'estimated'
            self.active = dict(id=self.store.create(now, device, source), started=now, ended=now,
                               duration=0., distance=0., steps=0., max_speed=speed,
                               source=source, status='active')
            self.latest = self.active
            # First packet is a baseline, including when connecting mid-workout.
            previous = data
            elapsed = 0
        if self.active:
            row = self.active
            row['ended'] = now
            row['max_speed'] = max(row['max_speed'], speed)
            if previous is not None:
                # Do not extrapolate across missing telemetry; match distance integration.
                row['duration'] += elapsed if 0 <= elapsed <= 2.5 else 0
                distance = max(0., float(data.get('distance_m') or 0) -
                               float(previous.get('distance_m') or 0))
                row['distance'] += distance
                sensor = data.get('device_steps')
                before = previous.get('device_steps')
                if sensor is not None and before is not None:
                    # Counter reset: new count belongs to the current session.
                    delta = sensor - before if sensor >= before else sensor
                    row['steps'] += max(0, delta)
                    source = 'sensor'
                else:
                    row['steps'] += distance / (max(20, stride_cm) / 100)
                    source = 'estimated'
                if source != row['source']:
                    row['source'] = 'mixed'
            self.store.save(row)
            if not moving:
                self.finish('completed')
        self.previous = dict(data)
        self.last_mono = mono

    def finish(self, status='interrupted'):
        if self.active:
            self.active['status'] = status
            self.store.save(self.active)
            self.active = None
        self.previous = None
        self.last_mono = None
