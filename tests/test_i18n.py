import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import ast
from pathlib import Path
from string import Formatter
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PyQt6.QtCore import QSettings, QLocale
from PyQt6.QtWidgets import QApplication, QDialog, QPushButton
import i18n
import main
from history_dialog import HistoryDialog
from menu_bar import MenuBarState


class LanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        i18n.configure(self.app, 'en')

    def test_catalog_preserves_format_fields(self):
        def fields(text):
            return sorted((name, spec, conversion) for _, name, spec, conversion
                          in Formatter().parse(text) if name is not None)
        for source, translated in i18n.TRANSLATIONS.items():
            with self.subTest(source=source):
                self.assertEqual(fields(source), fields(translated))

    def test_all_literal_translation_keys_are_in_catalog(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('main.py', 'splash.py', 'menu_bar.py', 'history_dialog.py', 'ble_worker.py', 'ftms.py'):
            for node in ast.walk(ast.parse((root / name).read_text())):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == 'tr' and isinstance(node.args[0], ast.Constant)):
                    self.assertIn(node.args[0].value, i18n.TRANSLATIONS, (name, node.lineno))

    def test_default_saved_language_and_fallback(self):
        with TemporaryDirectory() as folder:
            settings = QSettings(str(Path(folder) / 'preferences.ini'), QSettings.Format.IniFormat)
            with patch.object(i18n, 'QSettings', return_value=settings):
                i18n.configure(self.app)
                self.assertEqual(i18n.language(), 'en')
                settings.setValue('language', 'pl')
                i18n.configure(self.app)
                self.assertEqual(i18n.tr('Ustawienia'), 'Ustawienia')
                self.assertEqual(QLocale().decimalPoint(), ',')
                settings.setValue('language', 'unknown')
                i18n.configure(self.app)
                self.assertEqual(i18n.language(), 'en')

    def test_ui_history_menu_and_settings_in_both_languages(self):
        with TemporaryDirectory() as folder:
            for lang, title, status in [('en', 'Workout history ↗', 'Completed'),
                                        ('pl', 'Historia treningów ↗', 'Zakończony')]:
                i18n.configure(self.app, lang)
                with patch.object(main, 'LOG_DIR', Path(folder) / lang), patch.object(main.GymtekWindow, 'init_menu_bar'), patch.object(main.GymtekWindow, 'connect'):
                    window = main.GymtekWindow()
                    window.config = QSettings(str(Path(folder) / (lang + '.ini')), QSettings.Format.IniFormat)
                    self.assertIn(title, [b.text() for b in window.findChildren(QPushButton)])
                    window.on_measurement(dict(speed_kmh=3, distance_m=0, device_steps=100))
                    window.on_measurement(dict(speed_kmh=0, distance_m=1, device_steps=102))
                    history = HistoryDialog(window, window.workout_store)
                    self.assertEqual(history.table.item(0, 5).text(), status)
                    self.assertIn('Steps:' if lang == 'en' else 'Kroki:', MenuBarState().summary)
                    preferences = main.Preferences(window, 'test', 75, 2000, 1, 1, 8, False)
                    other = 'pl' if lang == 'en' else 'en'
                    preferences.language.setCurrentIndex(preferences.language.findData(other))
                    with patch.object(main, 'Preferences', return_value=preferences), patch.object(preferences, 'exec', return_value=QDialog.DialogCode.Accepted), patch.object(main.QMessageBox, 'information') as notice:
                        window.open_settings()
                    notice.assert_called_once()
                    self.assertEqual(window.config.value('language'), other)
                    self.assertEqual(i18n.language(), lang)  # Does not interrupt the running app.
                    preferences.language.setCurrentIndex(preferences.language.findData(lang))
                    with patch.object(main, 'Preferences', return_value=preferences), patch.object(preferences, 'exec', return_value=QDialog.DialogCode.Rejected):
                        window.open_settings()
                    self.assertEqual(window.config.value('language'), other)
                    history.timer.stop()
                    window.workout_store.close()
                    window.deleteLater()
