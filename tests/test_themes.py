import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from unittest.mock import patch
from PyQt6.QtCore import QObject, pyqtSignal, Qt
from PyQt6.QtWidgets import QApplication, QLabel
import themes
from main import STYLES


class Appearance(QObject):
    colorSchemeChanged = pyqtSignal(object)
    scheme = Qt.ColorScheme.Light

    def colorScheme(self):
        return self.scheme


def test_live_system_theme_and_original_restoration():
    app = QApplication.instance() or QApplication([])
    hints = Appearance()
    with patch.object(app, 'styleHints', return_value=hints):
        themes.initialize(app, STYLES)
        widget = QLabel('test')
        themes.widget_style(widget, 'color: #6EE7D2;')
        themes.apply_theme(app, selected='system')
        assert '#F3F5F7' in app.styleSheet()
        assert '#007F72' in widget.styleSheet()
        hints.scheme = Qt.ColorScheme.Dark
        hints.colorSchemeChanged.emit(hints.scheme)
        assert '#17191D' in app.styleSheet()
        assert '#76DDC3' in widget.styleSheet()
        themes.apply_theme(app, selected='light')
        hints.colorSchemeChanged.emit(Qt.ColorScheme.Dark)
        assert '#F3F5F7' in app.styleSheet()
        themes.apply_theme(app, selected='original')
        assert app.styleSheet() == STYLES
        assert widget.styleSheet() == 'color: #6EE7D2;'
        widget.deleteLater()


def test_theme_validation():
    assert themes.resolve('system', Qt.ColorScheme.Unknown) == 'light'
    assert themes.resolve('unknown', Qt.ColorScheme.Dark) == 'original'
    assert themes.resolve('original', Qt.ColorScheme.Light) == 'original'
