from datetime import datetime
from workout_history import WorkoutStore, WorkoutRecorder


def test_current_session_retained_until_next_start(tmp_path):
    store = WorkoutStore(tmp_path / 'history.sqlite3')
    recorder = WorkoutRecorder(store)
    base = datetime.now().replace(hour=12, minute=0, second=0).timestamp()
    def sample(t, speed, distance, steps):
        recorder.observe(dict(speed_kmh=speed, distance_m=distance, device_steps=steps),
                         'test', now=base+t, mono=t)
    try:
        assert recorder.latest is None
        sample(0, 3, 100, 200)
        sample(1, 3, 101, 202)
        sample(2, 0, 102, 204)
        assert recorder.active is None
        assert recorder.latest['steps'] == 4
        assert recorder.latest['duration'] == 2
        sample(20, 0, 102, 204)
        assert recorder.latest['duration'] == 2
        sample(21, 3, 102, 204)
        assert recorder.latest['steps'] == 0
        assert recorder.latest['duration'] == 0
        sample(22, 0, 103, 205)
        assert recorder.latest['steps'] == 1
        assert recorder.latest['duration'] == 1
        assert recorder.latest['distance'] == 1
        assert recorder.latest['started'] == base + 21
        assert sum(r['steps'] for r in store.daily_rows(datetime.fromtimestamp(base).date())) == 5
        recorder.finish()
        assert recorder.latest['steps'] == 1
    finally:
        store.close()
