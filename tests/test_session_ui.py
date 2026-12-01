import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
from unittest.mock import patch
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication
import main


def test_session_cards_reset_on_next_walk(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat)
    with patch.object(main, 'QSettings', return_value=settings), patch.object(main, 'LOG_DIR', tmp_path), patch.object(main.GymtekWindow, 'init_menu_bar'):
        window = main.GymtekWindow()
        try:
            base = main.datetime.now().replace(hour=12, minute=0, second=0).timestamp()
            def sample(t, speed, distance, steps):
                with patch('workout_history.time.time', return_value=base+t), patch('workout_history.time.monotonic', return_value=t):
                    window.on_measurement(dict(speed_kmh=speed, distance_m=distance, device_steps=steps))
            sample(0, 3, 100, 200)
            sample(1, 3, 101, 202)
            sample(2, 0, 102, 204)
            assert window.session_steps == 4
            assert window._last_elapsed_s == 2
            sample(20, 0, 102, 204)
            assert window.session_steps == 4
            assert window._last_elapsed_s == 2
            sample(21, 3, 102, 204)
            assert window.session_steps == 0
            sample(22, 0, 103, 205)
            assert window.session_steps == 1
            assert window._last_elapsed_s == 1
            assert window._last_distance_m == 1
            assert window.today_steps == 5
            assert window.session_cards[0].text() == '1'
            assert len(window.workout_store.rows()) == 2
        finally:
            window.summary_timer.stop()
            window.workout_store.close()
            window.deleteLater()
