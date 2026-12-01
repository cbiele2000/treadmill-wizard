import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from workout_history import WorkoutStore, WorkoutRecorder, period_start


class WorkoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'history.sqlite3'
        self.store = WorkoutStore(self.path)
        self.recorder = WorkoutRecorder(self.store)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def sample(self, sec, speed, distance, steps=None):
        self.recorder.observe(dict(speed_kmh=speed, distance_m=distance, device_steps=steps),
                              'test', now=1000 + sec, mono=sec)

    def test_idle_does_not_create_workout(self):
        self.sample(0, 0, 0, 100)
        self.sample(1, 0, 0, 100)
        self.assertEqual(self.store.rows(), [])

    def test_stop_and_restart_do_not_duplicate_counters(self):
        self.sample(0, 3.6, 100, 200)
        self.sample(1, 3.6, 101, 202)
        self.sample(2, 0, 101.5, 203)
        self.sample(5, 3.6, 101.5, 203)
        self.sample(6, 0, 102, 204)
        rows = self.store.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(r['steps'] for r in rows), 4)
        self.assertEqual(sum(r['distance'] for r in rows), 2)
        self.assertEqual(sum(r['duration'] for r in rows), 3)
        self.assertTrue(all(r['status'] == 'completed' for r in rows))

    def test_disconnect_and_counter_reset(self):
        self.sample(0, 3, 50, 100)
        self.sample(1, 3, 51, 102)
        self.recorder.finish()
        self.sample(10, 3, 0, 0)
        self.sample(11, 3, 1, 2)
        self.sample(12, 3, 2, 1)
        self.assertEqual(sum(r['steps'] for r in self.store.rows()), 5)
        self.assertEqual(self.store.rows()[1]['status'], 'interrupted')

    def test_crash_preserves_last_checkpoint(self):
        self.sample(0, 3, 0)
        self.sample(1, 3, 1)
        self.store.close()
        self.store = WorkoutStore(self.path)
        row = self.store.rows()[0]
        self.assertEqual(row['status'], 'interrupted')
        self.assertEqual(row['distance'], 1)
        self.assertAlmostEqual(row['steps'], 1 / .75)

    def test_lost_telemetry_is_not_counted(self):
        self.sample(0, 3, 0, 10)
        self.sample(1, 3, 1, 11)
        self.sample(30, 3, 2, 90)
        rows = self.store.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(r['duration'] for r in rows), 1)
        self.assertEqual(sum(r['steps'] for r in rows), 1)

    def test_late_sensor_is_baselined_and_marked_mixed(self):
        self.sample(0, 3, 0)
        self.sample(1, 3, .75)
        self.sample(2, 3, 1.5, 500)
        self.sample(3, 0, 2.25, 501)
        row = self.store.rows()[0]
        self.assertEqual(row['source'], 'mixed')
        self.assertEqual(row['steps'], 3)

    def test_calendar_periods(self):
        now = datetime(2026, 10, 14, 12).astimezone()
        self.assertEqual(period_start('week', now).day, 12)
        self.assertEqual(period_start('month', now).day, 1)
        self.assertEqual(period_start('30days', now).date().isoformat(), '2026-09-15')
        self.assertIsNone(period_start('all', now))
        self.sample(0, 3, 0)
        self.assertEqual(self.store.rows(now), [])


if __name__ == '__main__':
    unittest.main()

class DailyTotalsTests(unittest.TestCase):
    def test_midnight_split_and_repeated_save(self):
        with tempfile.TemporaryDirectory() as folder:
            store = WorkoutStore(Path(folder) / 'history.sqlite3')
            begin = datetime(2026, 10, 15, 23, 59, 59).timestamp()
            ident = store.create(begin, 'test', 'sensor')
            row = dict(id=ident, ended=begin+2, duration=2, distance=2,
                       steps=4, max_speed=3.6, source='sensor', status='active')
            store.save(row)
            store.save(row)
            for day in (datetime(2026,10,15).date(), datetime(2026,10,16).date()):
                total = store.daily_rows(day)[0]
                self.assertEqual(total['steps'], 2)
                self.assertEqual(total['duration'], 1)
            store.close()
