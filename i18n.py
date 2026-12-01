"""Central translation catalogue; language stays stable for the running session."""
import json
from pathlib import Path

from PyQt6.QtCore import QLocale, QSettings, QTranslator, QLibraryInfo

TRANSLATIONS = json.loads(Path(__file__).with_name('translations.json').read_text(encoding='utf-8'))
_language = 'en'
_qt_translator = None


def language():
    return _language


def tr(source, *args):
    text = TRANSLATIONS.get(source, source) if _language == 'en' else source
    return text.format(*args) if args else text


def decimal_separator():
    return ',' if _language == 'pl' else '.'


def configure(app, selected=None):
    global _language, _qt_translator
    selected = selected or QSettings('GymtekFTMS', 'GymtekDesktop').value('language', 'en')
    _language = selected if selected in ('en', 'pl') else 'en'
    QLocale.setDefault(QLocale('pl_PL' if _language == 'pl' else 'en_GB'))
    if _qt_translator is not None:
        app.removeTranslator(_qt_translator)
    _qt_translator = QTranslator(app)
    if _language == 'pl':
        _qt_translator.load('qtbase_pl', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
        app.installTranslator(_qt_translator)
