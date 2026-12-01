import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication, QDialog
import main


def test_auto_control_startup_disconnect_and_settings():
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        settings = QSettings(str(Path(folder) / 'settings.ini'), QSettings.Format.IniFormat)
        for enabled in (False, True):
            settings.setValue('auto_control', enabled)
            with patch.object(main, 'QSettings', return_value=settings), patch.object(main, 'LOG_DIR', Path(folder)), patch.object(main.GymtekWindow, 'init_menu_bar'):
                window = main.GymtekWindow()
                assert window.arm.isChecked() == enabled
                assert not window.start_btn.isEnabled()
                window.on_connection(True, 'connected')
                assert window.arm.isChecked() == enabled
                window.arm.setChecked(False)
                window.on_connection(True, 'status update')
                assert not window.arm.isChecked()
                window.on_finished()
                assert window.arm.isChecked() == enabled
                assert not window.start_btn.isEnabled()
                prefs = main.Preferences(window, 'test', 75, 2000, 1, 1, 8, False, enabled)
                prefs.auto_control.setChecked(not enabled)
                with patch.object(main, 'Preferences', return_value=prefs), patch.object(prefs, 'exec', return_value=QDialog.DialogCode.Accepted):
                    window.open_settings()
                assert window.arm.isChecked() == (not enabled)
                assert settings.value('auto_control', type=bool) == (not enabled)
                assert not window.start_btn.isEnabled()
                window.summary_timer.stop()
                window.workout_store.close()
                window.deleteLater()
