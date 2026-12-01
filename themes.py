"""Shared Qt colour themes, including live system appearance changes."""
import re
from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

_selected = 'original'
_resolved = 'original'
_base_style = ''
PALETTES = {
    'light': dict(background='#F3F5F7', panel='#FFFFFF', inner='#EDF2F5', border='#CBD5DF',
                  text='#182536', muted='#536579', accent='#007F72', button='#E4EBF1',
                  hover='#D5E2EA', disabled='#EDF0F3', disabled_text='#8995A3',
                  primary='#087F70', primary_text='#FFFFFF', success='#DCF3EB',
                  danger='#B23849', danger_text='#FFFFFF', danger_disabled='#F1E5E8'),
    'dark': dict(background='#17191D', panel='#22262C', inner='#1B1F24', border='#3C434D',
                 text='#EFF3F6', muted='#A1ADBA', accent='#76DDC3', button='#343B44',
                 hover='#444E59', disabled='#292E35', disabled_text='#727E8B',
                 primary='#76DDC3', primary_text='#10251F', success='#203B33',
                 danger='#9C394B', danger_text='#FFF5F7', danger_disabled='#35272D'),
}
ROLES = {}
for role, colours in {
    'background': '#0B1020 #101727 #090F1B',
    'panel': '#151E30 #151D2D #17283E #1C3353 #14243C #192E49',
    'inner': '#101A2A #0E192A #152638 #172438 #1E3049',
    'text': '#F1F5FB #EBF1FA #F0F6FD #FFFFFF #F6F9FD #E7F9F4 #EAF0FA #F4FAFF #EDF7FF #ECF6FC',
    'muted': '#77869E #94A9BC #8FA0B8 #B7C6D8 #7D8EA7 #9FB5D0 #A9B9CE #B2C5DB #BDCCDE #BFCFDE #B3CCE4 #8FAFBD #C5D4E3 #AFC1D5',
    'accent': '#6EE7D2 #A8EADA #8FF1D3 #95F4D2 #91F1DC #14D9C1',
    'primary': '#65DCC5', 'primary_text': '#0B1C24 #0C1323 #08111C',
    'success': '#10342E #142D2F #1A3A3A #1B3B4D #28534F',
    'button': '#263650', 'hover': '#304865 #1A3047 #202E43 #263955',
    'disabled': '#1A2537 #26344A', 'disabled_text': '#637389 #5F8884 #70575F',
    'danger': '#7E303A #B74A56 #A93B4A', 'danger_text': '#FFF5F5',
    'danger_disabled': '#31212B #422A35 #2A1B27 #573240',
    'border': '#29364D #253448 #39506D #2A3950 #324560 #384D69 #354559 #355374 #30445D #2C4257 #293A50 #24364B #2B6356 #1F6758 #1E4746',
}.items():
    for value in colours.split():
        ROLES[value] = role


def colour(value):
    if _resolved == 'original':
        return value
    return PALETTES[_resolved].get(ROLES.get(value.upper(), 'muted'), value)


def stylesheet(source):
    return re.sub(r'#[0-9a-fA-F]{6}\b', lambda match: colour(match.group()), source)


def widget_style(widget, source):
    widget.setProperty('_theme_source', source)
    widget.setStyleSheet(stylesheet(source))


def resolve(selected, scheme):
    if selected == 'system':
        return 'dark' if scheme == Qt.ColorScheme.Dark else 'light'
    return selected if selected in ('original', 'light', 'dark') else 'original'


def apply_theme(app, base_style=None, selected=None):
    global _selected, _resolved, _base_style
    if base_style is not None:
        _base_style = base_style
    if selected is not None:
        _selected = selected if selected in ('original', 'light', 'dark', 'system') else 'original'
    _resolved = resolve(_selected, app.styleHints().colorScheme())
    palette = app.style().standardPalette()
    if _resolved != 'original':
        p = PALETTES[_resolved]
        for role, key in ((QPalette.ColorRole.Window, 'background'), (QPalette.ColorRole.Base, 'panel'),
                          (QPalette.ColorRole.AlternateBase, 'inner'), (QPalette.ColorRole.Text, 'text'),
                          (QPalette.ColorRole.WindowText, 'text'), (QPalette.ColorRole.Button, 'button'),
                          (QPalette.ColorRole.ButtonText, 'text'), (QPalette.ColorRole.Highlight, 'primary'),
                          (QPalette.ColorRole.HighlightedText, 'primary_text'),
                          (QPalette.ColorRole.ToolTipBase, 'panel'), (QPalette.ColorRole.ToolTipText, 'text')):
            palette.setColor(role, QColor(p[key]))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(_base_style))
    for widget in app.allWidgets():
        source = widget.property('_theme_source')
        if source is not None:
            widget.setStyleSheet(stylesheet(source))
        widget.update()


def initialize(app, base_style):
    apply_theme(app, base_style, QSettings('GymtekFTMS', 'GymtekDesktop').value('theme', 'original'))
    def system_changed(_scheme):
        if _selected == 'system':
            apply_theme(app)
    app.styleHints().colorSchemeChanged.connect(system_changed)
