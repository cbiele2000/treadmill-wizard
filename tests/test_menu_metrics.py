import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from unittest.mock import patch, Mock
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication, QDialog
import main
from menu_bar import MenuBarState, normalize_metrics


def test_metrics_title():
    s = MenuBarState(steps=4, today_steps=1234, today_elapsed_s=3661, distance_m=250,
                     metrics=('today_steps','today_time','session_distance'))
    assert '1 234' in s.metrics_title
    assert '1:01:01' in s.metrics_title
    assert '0.25 km' in s.metrics_title
    assert MenuBarState(metrics=()).metrics_title == 'Gymtek'
    assert normalize_metrics(['today_steps','today_steps','bad']) == ('today_steps',)


def test_settings_limit_save_and_reload(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings=QSettings(str(tmp_path/'settings.ini'), QSettings.Format.IniFormat)
    with patch.object(main,'QSettings',return_value=settings), patch.object(main,'LOG_DIR',tmp_path), patch.object(main.GymtekWindow,'init_menu_bar'):
        w=main.GymtekWindow()
        w._menu_bar=Mock()
        dlg=main.Preferences(w,'test',75,2000,1,1,8,False)
        assert not dlg.metric_checks['today_steps'].isEnabled()
        for check in dlg.metric_checks.values():
            check.setChecked(False)
        for key in ('today_steps','today_time','session_distance'):
            assert dlg.metric_checks[key].isEnabled()
            dlg.metric_checks[key].setChecked(True)
        assert not dlg.metric_checks['session_steps'].isEnabled()
        with patch.object(main,'Preferences',return_value=dlg), patch.object(dlg,'exec',return_value=QDialog.DialogCode.Accepted):
            w.open_settings()
        state=w._menu_bar.update.call_args.args[0]
        assert set(state.metrics)=={'today_steps','today_time','session_distance'}
        assert set(settings.value('menu_metrics'))==set(state.metrics)
        w.summary_timer.stop()
        w.workout_store.close()
        w.deleteLater()
        w2=main.GymtekWindow()
        assert set(w2.menu_metrics)==set(state.metrics)
        w2.summary_timer.stop()
        w2.workout_store.close()
        w2.deleteLater()
