"""Gymtek macOS Menu Bar integration.

Native status-item with a *real textual title* on macOS (PyObjC/AppKit).
On other systems / if AppKit is unavailable, falls back to Qt tray icon,
with the same metrics and controls in its menu.
All callbacks run on Qt's GUI thread. Bluetooth transport is untouched.
"""
from __future__ import annotations

from i18n import tr, decimal_separator

import sys
from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon


METRIC_OPTIONS = (
    ('today_steps', 'Dzisiaj · kroki'), ('today_distance', 'Dzisiaj · dystans'),
    ('today_time', 'Dzisiaj · czas'), ('session_steps', 'Sesja · kroki'),
    ('session_distance', 'Sesja · dystans'), ('session_time', 'Sesja · czas'),
)
DEFAULT_METRICS = ('session_steps', 'session_distance', 'session_time')


def normalize_metrics(value):
    if not isinstance(value, (list, tuple)):
        return DEFAULT_METRICS
    valid = {key for key, _ in METRIC_OPTIONS}
    return tuple(dict.fromkeys(key for key in value if isinstance(key, str) and key in valid))[:3]


@dataclass(frozen=True)
class MenuBarState:
    connected: bool = False
    scanning: bool = False
    speed: float | None = None
    steps: int = 0
    steps_estimated: bool = False
    distance_m: float = 0.0
    elapsed_s: int = 0
    today_steps: int = 0
    today_distance_m: float = 0.0
    today_elapsed_s: int = 0
    metrics: tuple[str, ...] = DEFAULT_METRICS
    start_speed: float = 1.0
    armed: bool = False
    speed_min: float = 1.0
    speed_max: float = 8.0
    window_visible: bool = True

    @property
    def running(self) -> bool:
        return self.connected and self.speed is not None and self.speed > 0.05

    @property
    def metrics_title(self) -> str:
        parts = []
        for key in normalize_metrics(self.metrics):
            daily = key.startswith('today_')
            if key.endswith('_steps'):
                value = f"{max(0, self.today_steps if daily else self.steps):,}".replace(',', ' ')
                text = value
            elif key.endswith('_distance'):
                distance = self.today_distance_m if daily else self.distance_m
                text = f'{max(0, distance) / 1000:.2f}'.replace('.', decimal_separator()) + ' km'
            else:
                seconds = max(0, int(self.today_elapsed_s if daily else self.elapsed_s))
                hours, seconds = divmod(seconds, 3600)
                minutes, seconds = divmod(seconds, 60)
                text = (f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes:02d}:{seconds:02d}')
            parts.append(text)
        return ' · '.join(parts) or 'Gymtek'

    @property
    def summary(self) -> str:
        speed = '—' if self.speed is None else f'{self.speed:.1f}'
        return (tr('Kroki: {0:,}   •   Dystans: {1:.3f} km\nCzas: {2:02d}:{3:02d}   •   Prędkość: {4} km/h', self.steps, self.distance_m / 1000, self.elapsed_s // 60, self.elapsed_s % 60, speed))


# IDs are shared across native AppKit and Qt fallback implementations.
SHOW = 1
CONNECT = 2
DISCONNECT = 3
ARM = 4
START = 5
STOP = 6
SPEED_DOWN = 7
SPEED_UP = 8
SETTINGS = 9
EXIT = 10
SPEED_PRESETS = {11: 2.0, 12: 2.5, 13: 3.0}


class QtTray:
    """Qt fallback: icon in status area; detailed statistics in menu."""
    def __init__(self, window, on_action: Callable[[int], None]):
        self._handler = on_action
        self._state = MenuBarState()
        self._tray = QSystemTrayIcon(window)
        self._tray.setIcon(self._draw_icon())
        self._menu = QMenu(window)
        self._labels = [self._menu.addAction('Gymtek • offline')]
        self._labels[0].setEnabled(False)
        self._menu.addSeparator()
        self._steps = self._menu.addAction(tr('Kroki: 0'))
        self._distance = self._menu.addAction(tr('Dystans: 0,000 km'))
        self._elapsed = self._menu.addAction(tr('Czas: 00:00'))
        self._speed = self._menu.addAction(tr('Prędkość: —'))
        for item in (self._steps, self._distance, self._elapsed, self._speed):
            item.setEnabled(False)
        self._menu.addSeparator()
        self._actions = {}
        for idx, title in (
            (START, '▶ START'), (STOP, '■ STOP'),
            (SPEED_DOWN, tr('− 0,1 km/h')), (SPEED_UP, tr('+ 0,1 km/h')),
            *((key, f'{speed:g}'.replace('.', decimal_separator()) + ' km/h') for key, speed in SPEED_PRESETS.items()),
            (ARM, tr('Odblokuj sterowanie')),
        ):
            act = self._menu.addAction(title)
            if idx == ARM:
                act.setCheckable(True)
            act.triggered.connect(lambda _checked=False, id_=idx: self._handler(id_))
            self._actions[idx] = act
        self._menu.addSeparator()
        for idx, title in (
            (CONNECT, tr('Połącz bieżnię')), (DISCONNECT, tr('Rozłącz')),
            (SHOW, tr('Ukryj główne okno')), (SETTINGS, tr('Ustawienia')),
        ):
            act = self._menu.addAction(title)
            act.triggered.connect(lambda _checked=False, id_=idx: self._handler(id_))
            self._actions[idx] = act
        self._menu.addSeparator()
        act = self._menu.addAction(tr('Zakończ Gymtek Desktop'))
        act.triggered.connect(lambda _checked=False: self._handler(EXIT))
        self._actions[EXIT] = act
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._activated)
        self._tray.setToolTip('Gymtek Desktop')
        self._tray.show()
        self.update(self._state)

    @staticmethod
    def _draw_icon():
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor('#14D9C1'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(3, 3, 42, 42, 12, 12)
        p.setPen(QColor('#08111C'))
        font = QFont('Arial', 27, QFont.Weight.Black)
        p.setFont(font)
        p.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, 'G')
        p.end()
        return QIcon(pixmap)

    def _activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._handler(SHOW)

    def update(self, s: MenuBarState):
        self._state = s
        self._tray.setToolTip(s.metrics_title + '\n' + s.summary)
        self._labels[0].setText(tr('● Połączono') if s.connected else (tr('◌ Łączenie…') if s.scanning else tr('○ Rozłączono')))
        self._steps.setText(tr('Kroki: ') + ('≈ ' if s.steps_estimated else '') + f'{s.steps:,}'.replace(',', ' '))
        self._distance.setText(tr('Dystans: {0:.3f} km', s.distance_m / 1000).replace('.', decimal_separator()))
        self._elapsed.setText(tr('Czas: {0:02d}:{1:02d}', s.elapsed_s // 60, s.elapsed_s % 60))
        self._speed.setText(tr('Prędkość: ') + ('—' if s.speed is None else f'{s.speed:.1f}'.replace('.', decimal_separator())) + ' km/h')
        self._actions[START].setText('▶ START · ' + f'{s.start_speed:g}'.replace('.', decimal_separator()) + ' km/h')
        for key, speed in SPEED_PRESETS.items():
            self._actions[key].setEnabled(s.connected and s.armed and s.speed_min <= speed <= s.speed_max)
        self._actions[START].setEnabled(s.connected and s.armed and not s.running)
        self._actions[STOP].setEnabled(s.connected)
        self._actions[SPEED_DOWN].setEnabled(s.running and s.armed and s.speed > s.speed_min + .01)
        self._actions[SPEED_UP].setEnabled(s.running and s.armed and s.speed < s.speed_max - .01)
        self._actions[ARM].setEnabled(s.connected)
        self._actions[ARM].setChecked(s.armed)
        self._actions[CONNECT].setEnabled(not s.connected and not s.scanning)
        self._actions[DISCONNECT].setEnabled(s.connected or s.scanning)
        self._actions[SHOW].setText(tr('Ukryj główne okno') if s.window_visible else tr('Pokaż główne okno'))

    def remove(self):
        self._tray.hide()


class NativeMenuBar:
    """AppKit native NSStatusItem with text in the actual macOS menu bar."""
    def __init__(self, window, on_action: Callable[[int], None]):
        import objc
        from Foundation import NSObject
        from AppKit import (NSStatusBar, NSVariableStatusItemLength, NSMenu,
                            NSMenuItem, NSApplication, NSEventMaskLeftMouseUp,
                            NSEventMaskRightMouseUp, NSEventTypeRightMouseUp,
                            NSEventModifierFlagControl)
        self._handler = on_action
        self._state = MenuBarState()
        bridge = self

        class ActionDelegate(NSObject):
            @objc.typedSelector(b'v@:@')
            def handleAction_(self, sender):
                bridge._handler(int(sender.tag()))

            @objc.typedSelector(b'v@:@')
            def handleStatusClick_(self, sender):
                event = NSApplication.sharedApplication().currentEvent()
                context_click = event is not None and (
                    event.type() == NSEventTypeRightMouseUp
                    or event.modifierFlags() & NSEventModifierFlagControl
                )
                if context_click:
                    bridge._open_menu()
                else:
                    bridge._handler(SHOW)

        self._delegate = ActionDelegate.alloc().init()
        self._statusbar = NSStatusBar.systemStatusBar()
        self._item = self._statusbar.statusItemWithLength_(NSVariableStatusItemLength)
        self._item.button().setTitle_('Gymtek · offline')
        self._item.button().setToolTip_('Gymtek Desktop')
        self._menu = NSMenu.alloc().initWithTitle_('Gymtek Desktop')
        self._menu.setAutoenablesItems_(False)
        # An attached menu consumes all clicks, so open it only on right-click.
        status_button = self._item.button()
        status_button.setTarget_(self._delegate)
        status_button.setAction_('handleStatusClick:')
        status_button.sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)
        self._entries = {}

        def add(title, tag, enabled=True):
            entry = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, 'handleAction:', '')
            entry.setTarget_(self._delegate)
            entry.setTag_(tag)
            entry.setEnabled_(enabled)
            self._menu.addItem_(entry)
            if tag:
                self._entries[tag] = entry
            return entry

        self._summary = add('Gymtek · offline', 0, False)
        self._menu.addItem_(NSMenuItem.separatorItem())
        self._steps = add(tr('Kroki: 0'), 0, False)
        self._distance = add(tr('Dystans: 0,000 km'), 0, False)
        self._elapsed = add(tr('Czas: 00:00'), 0, False)
        self._speed = add(tr('Prędkość: — km/h'), 0, False)
        self._menu.addItem_(NSMenuItem.separatorItem())
        add('▶ START', START)
        add('■ STOP', STOP)
        add(tr('− 0,1 km/h'), SPEED_DOWN)
        add(tr('+ 0,1 km/h'), SPEED_UP)
        for key, speed in SPEED_PRESETS.items():
            add(f'{speed:g}'.replace('.', decimal_separator()) + ' km/h', key)
        add(tr('Odblokuj sterowanie'), ARM)
        self._menu.addItem_(NSMenuItem.separatorItem())
        add(tr('Połącz bieżnię'), CONNECT)
        add(tr('Rozłącz'), DISCONNECT)
        add(tr('Ukryj główne okno'), SHOW)
        add(tr('Ustawienia'), SETTINGS)
        self._menu.addItem_(NSMenuItem.separatorItem())
        add(tr('Zakończ Gymtek Desktop'), EXIT)
        self.update(self._state)

    def _open_menu(self):
        # Let NSStatusItem anchor and size its own menu below the menu bar.
        # Detach afterwards so ordinary left-clicks still toggle the window.
        item = self._item
        if item is None:
            return
        item.setMenu_(self._menu)
        try:
            item.button().performClick_(None)
        finally:
            # Quit can remove the status item inside performClick_'s menu loop.
            if self._item is item:
                item.setMenu_(None)

    def update(self, s: MenuBarState):
        self._state = s
        self._item.button().setTitle_(s.metrics_title)
        self._item.button().setToolTip_(s.summary)
        self._summary.setTitle_(tr('● Połączono') if s.connected else (tr('◌ Łączenie…') if s.scanning else tr('○ Rozłączono')))
        self._steps.setTitle_(tr('Kroki: ') + ('≈ ' if s.steps_estimated else '') + f'{s.steps:,}'.replace(',', ' '))
        self._distance.setTitle_(tr('Dystans: {0:.3f} km', s.distance_m / 1000).replace('.', decimal_separator()))
        self._elapsed.setTitle_(tr('Czas: {0:02d}:{1:02d}', s.elapsed_s // 60, s.elapsed_s % 60))
        self._speed.setTitle_(tr('Prędkość: ') + ('—' if s.speed is None else f'{s.speed:.1f}'.replace('.', decimal_separator())) + ' km/h')
        self._entries[START].setTitle_('▶ START · ' + f'{s.start_speed:g}'.replace('.', decimal_separator()) + ' km/h')
        for key, speed in SPEED_PRESETS.items():
            self._entries[key].setEnabled_(s.connected and s.armed and s.speed_min <= speed <= s.speed_max)
        self._entries[START].setEnabled_(s.connected and s.armed and not s.running)
        self._entries[STOP].setEnabled_(s.connected)
        self._entries[SPEED_DOWN].setEnabled_(s.running and s.armed and s.speed > s.speed_min + .01)
        self._entries[SPEED_UP].setEnabled_(s.running and s.armed and s.speed < s.speed_max - .01)
        self._entries[ARM].setEnabled_(s.connected)
        self._entries[ARM].setState_(1 if s.armed else 0)
        self._entries[CONNECT].setEnabled_(not s.connected and not s.scanning)
        self._entries[DISCONNECT].setEnabled_(s.connected or s.scanning)
        self._entries[SHOW].setTitle_(tr('Ukryj główne okno') if s.window_visible else tr('Pokaż główne okno'))

    def remove(self):
        item = self._item
        if item is None:
            return
        self._item = None
        self._statusbar.removeStatusItem_(item)


def make_menu_bar(window, action_handler):
    """Prefer native macOS textual status item, fallback to Qt system tray."""
    if sys.platform == 'darwin':
        try:
            return NativeMenuBar(window, action_handler)
        except ImportError as exc:
            print(tr('[Gymtek] Brak PyObjC ({0}), włączam ikonę Qt.', exc))
        except Exception as exc:
            print(tr('[Gymtek] Nie udało się uruchomić natywnego paska menu: {0!r}', exc))
    return QtTray(window, action_handler)
