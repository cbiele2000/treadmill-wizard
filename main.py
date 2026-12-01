#!/usr/bin/env python3
"""Gymtek Desktop – final streamlined PyQt6 dashboard.

FTMS transport / protocol intentionally remains unchanged from the tested v5.
"""
from __future__ import annotations

from themes import widget_style, colour, apply_theme, initialize
from i18n import tr, decimal_separator, configure, language

import sys
from pathlib import Path
from goal_notification import DailyGoalNotification
from datetime import datetime

from PyQt6.QtCore import Qt, QSettings, QUrl, QTimer, QEvent
from PyQt6.QtGui import QDesktopServices, QFont
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from workout_history import WorkoutStore, WorkoutRecorder
from history_dialog import HistoryDialog, duration, number
from ble_worker import BLEWorker, LOG_DIR
from menu_bar import (SPEED_PRESETS, METRIC_OPTIONS, DEFAULT_METRICS, normalize_metrics, make_menu_bar, MenuBarState, SHOW, CONNECT, DISCONNECT, ARM, START, STOP,
                      SPEED_DOWN, SPEED_UP, SETTINGS, EXIT)


STYLES = """
* { font-family: 'Avenir Next', 'SF Pro Display', 'Helvetica Neue', Arial; }
QMainWindow, QWidget#root { background: #0B1020; color: #F1F5FB; }
QLabel { background: transparent; color: #EBF1FA; }
QLabel#brandIcon { font-size: 24px; font-weight: 800; color: #0C1323; background: #6EE7D2;
                   border-radius: 14px; padding: 8px; }
QLabel#brand { font-size: 21px; font-weight: 800; letter-spacing: 1px; }
QLabel#brandSub { color: #77869E; font-size: 11px; font-weight: 600; letter-spacing: 1.4px; }
QLabel#eyebrow { color: #94A9BC; font-size: 12px; font-weight: 700; letter-spacing: 1.0px; }
QLabel#section { color: #F0F6FD; font-size: 19px; font-weight: 800; }
QLabel#muted { color: #8FA0B8; font-size: 12px; }
QLabel#label { color: #B7C6D8; font-size: 13px; }
QLabel#heroValue { color: #FFFFFF; font-size: 64px; font-weight: 800; }
QLabel#heroMeta { color: #A8EADA; font-size: 13px; font-weight: 600; }
QLabel#metricValue { color: #F6F9FD; font-size: 37px; font-weight: 750; }
QLabel#metricUnit { color: #7D8EA7; font-size: 12px; }
QLabel#speedValue { color: #E7F9F4; font-size: 60px; font-weight: 800; }
QLabel#pillDisconnected { color: #E3B0AB; background: #2A1B27; border: 1px solid #573240;
                          border-radius: 15px; padding: 8px 13px; font-size: 12px; font-weight: 700; }
QLabel#pillConnected { color: #8FF1D3; background: #142D2F; border: 1px solid #2B6356;
                       border-radius: 15px; padding: 8px 13px; font-size: 12px; font-weight: 700; }
QLabel#activity { background: #152638; border: 1px solid #2C4257; border-radius: 12px;
                  padding: 11px 14px; color: #9FB5D0; font-weight: 700; font-size: 13px; }
QLabel#activityRunning { background: #10342E; border: 1px solid #1F6758; border-radius: 12px;
                         padding: 11px 14px; color: #95F4D2; font-weight: 700; font-size: 13px; }
QLabel#safety { color: #A9B9CE; font-size: 11px; }
QFrame#hero { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                 stop:0 #1C3353, stop:0.55 #17283E, stop:1 #14243C);
              border: 1px solid #355374; border-radius: 22px; }
QFrame#panel, QFrame#metric { background: #151E30; border: 1px solid #29364D; border-radius: 18px; }
QFrame#statusPanel { background: #152638; border: 1px solid #2C4257; border-radius: 12px; }
QFrame#statusRunning { background: #10342E; border: 1px solid #1F6758; border-radius: 12px; }
QFrame#panelInner { background: #101A2A; border: 1px solid #253448; border-radius: 13px; }
QPushButton { background: #263650; color: #EAF0FA; border: 1px solid #39506D;
              border-radius: 11px; padding: 11px 15px; font-size: 13px; font-weight: 700; }
QPushButton:hover { background: #304865; }
QPushButton:pressed { background: #1A3047; }
QPushButton:disabled { background: #1A2537; border-color: #26344A; color: #637389; }
QPushButton#primary { background: #65DCC5; border-color: #65DCC5; color: #0B1C24; }
QPushButton#primary:hover { background: #91F1DC; }
QPushButton#primary:disabled { background: #1A3A3A; color: #5F8884; border-color: #1E4746; }
QPushButton#danger { background: #7E303A; border-color: #B74A56; color: #FFF5F5; }
QPushButton#danger:hover { background: #A93B4A; }
QPushButton#danger:disabled { background: #31212B; color: #70575F; border-color: #422A35; }
QPushButton#ghost { border: 1px solid #2A3950; background: #151D2D; color: #B2C5DB; }
QPushButton#ghost:hover { background: #202E43; }
QPushButton#preset { background: #172438; border: 1px solid #324560; color: #BDCCDE; }
QPushButton#preset:hover { background: #263955; }
QPushButton#stepper { color: #F4FAFF; background: #1E3049; font-size: 22px; padding: 7px; }
QDoubleSpinBox, QLineEdit, QSpinBox { background: #0E192A; color: #EDF7FF;
    border: 1px solid #384D69; border-radius: 10px; padding: 10px; font-size: 15px; }
QDoubleSpinBox:focus, QSpinBox:focus, QLineEdit:focus { border: 1px solid #6EE7D2; }
QComboBox { background: #263650; color: #EAF0FA; padding: 9px; border: 1px solid #39506D; border-radius: 8px; }
QComboBox QAbstractItemView { background: #152638; color: #EAF0FA; selection-background-color: #28534F; }
QCheckBox { color: #BFCFDE; font-size: 12px; spacing: 10px; }
QCheckBox::indicator { width: 17px; height: 17px; }
QProgressBar { background: #1B3B4D; border: 0; border-radius: 6px; max-height: 12px; min-height: 12px; }
QProgressBar::chunk { background: #6EE7D2; border-radius: 6px; }
QPlainTextEdit { background: #090F1B; color: #B3CCE4; border: 1px solid #354559;
                  border-radius: 12px; padding: 10px; font-family: 'Menlo', monospace; font-size: 11px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QDialog { background: #101727; color: #ECF6FC; }
"""


def label(content: str, kind: str | None = None, word_wrap: bool = False) -> QLabel:
    out = QLabel(content)
    if kind:
        out.setObjectName(kind)
    out.setWordWrap(word_wrap)
    return out


def button(content: str, style: str | None = None) -> QPushButton:
    out = QPushButton(content)
    if style:
        out.setObjectName(style)
    out.setCursor(Qt.CursorShape.PointingHandCursor)
    return out


def panel(name: str = 'panel') -> QFrame:
    out = QFrame()
    out.setObjectName(name)
    return out


class StatCard(QFrame):
    def __init__(self, title: str, unit: str):
        super().__init__()
        self.setObjectName('metric')
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 12, 20, 12)
        box.setSpacing(4)
        box.addWidget(label(title.upper(), 'eyebrow'))
        self.number = label('—', 'metricValue')
        box.addWidget(self.number)
        box.addWidget(label(unit, 'metricUnit'))

    def put(self, text_value):
        self.number.setText(str(text_value))


class Preferences(QDialog):
    def __init__(self, parent, name: str, stride: float, goal: int,
                 start_speed: float, speed_min: float, speed_max: float,
                 auto_connect: bool, auto_control: bool = False):
        super().__init__(parent)
        self.setWindowTitle(tr('Ustawienia Gymtek'))
        self.setMinimumWidth(410)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 25, 26, 25)
        lay.setSpacing(18)
        lay.addWidget(label(tr('USTAWIENIA'), 'eyebrow'))
        lay.addWidget(label(tr('Dopasuj trening do siebie'), 'section'))
        form = QFormLayout()
        form.setVerticalSpacing(17)
        self.language = QComboBox()
        self.language.addItem('English', 'en')
        self.language.addItem('Polski', 'pl')
        saved_language = parent.config.value('language', language())
        self.language.setCurrentIndex(max(0, self.language.findData(saved_language)))
        form.addRow(tr('Język'), self.language)
        self.theme = QComboBox()
        for title, key in ((tr('Jasny'), 'light'), (tr('Ciemny'), 'dark'),
                           (tr('Oryginalny'), 'original'), (tr('Systemowy'), 'system')):
            self.theme.addItem(title, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(parent.config.value('theme', 'original'))))
        form.addRow(tr('Motyw'), self.theme)
        metrics_box = QWidget()
        metrics_layout = QGridLayout(metrics_box)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        selected = normalize_metrics(parent.config.value('menu_metrics', list(DEFAULT_METRICS)))
        self.metric_checks = {}
        for index, (key, title) in enumerate(METRIC_OPTIONS):
            check = QCheckBox(tr(title))
            check.setChecked(key in selected)
            self.metric_checks[key] = check
            metrics_layout.addWidget(check, index % 3, index // 3)
            check.toggled.connect(self.update_metric_limit)
        self.update_metric_limit()
        form.addRow(tr('Pasek menu · maks. 3 statystyki'), metrics_box)
        language_note = label(tr('Zmiana języka obowiązuje po ponownym uruchomieniu aplikacji.'), 'muted', True)
        form.addRow(language_note)
        self.device = QLineEdit(name)
        self.device.setToolTip(tr('Nazwa nadawana przez moduł Bluetooth bieżni'))
        form.addRow(tr('Nazwa Bluetooth'), self.device)
        self.start_minimized = QCheckBox(tr('Uruchom zminimalizowane'))
        self.start_minimized.setChecked(parent.config.value('start_minimized', False, type=bool))
        form.addRow(self.start_minimized)
        self.auto_connect = QCheckBox(tr('Próbuj łączyć się automatycznie po starcie'))
        self.auto_connect.setChecked(auto_connect)
        form.addRow(self.auto_connect)
        self.auto_control = QCheckBox(tr('Odblokuj sterowanie z komputera przy uruchomieniu'))
        self.auto_control.setChecked(auto_control)
        form.addRow(self.auto_control)
        self.goal = QSpinBox()
        self.goal.setRange(100, 100000)
        self.goal.setSingleStep(500)
        self.goal.setSuffix(tr(' kroków'))
        self.goal.setValue(goal)
        form.addRow(tr('Dzienny cel kroków'), self.goal)
        self.stride = QDoubleSpinBox()
        self.stride.setRange(20, 200)
        self.stride.setSingleStep(5)
        self.stride.setDecimals(0)
        self.stride.setSuffix(' cm')
        self.stride.setValue(stride)
        self.stride.setToolTip(tr('Długość kroku służy tylko do oszacowania, gdy brak licznika z bieżni.'))
        form.addRow(tr('Długość kroku'), self.stride)
        self.start_speed = QDoubleSpinBox()
        self.start_speed.setRange(speed_min, speed_max)
        self.start_speed.setDecimals(1)
        self.start_speed.setSingleStep(0.1)
        self.start_speed.setSuffix(' km/h')
        self.start_speed.setValue(start_speed)
        self.start_speed.setToolTip(tr('Prędkość używana po kliknięciu START w oknie lub pasku menu.'))
        form.addRow(tr('Prędkość START'), self.start_speed)
        lay.addLayout(form)
        tip = label(tr('Zmiana nazwy Bluetooth i długości kroku obowiązuje od następnego połączenia. Cel kroków można zmieniać w dowolnym momencie. Prędkość START obowiązuje od następnego uruchomienia pasa.'), 'muted', True)
        lay.addWidget(tip)
        diagnostics_btn = button(tr('Dziennik i pliki CSV ↗'), 'ghost')
        diagnostics_btn.clicked.connect(parent.open_diagnostics)
        lay.addWidget(diagnostics_btn)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        box.button(QDialogButtonBox.StandardButton.Save).setText(tr('Zapisz'))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(tr('Anuluj'))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def update_metric_limit(self):
        full = sum(check.isChecked() for check in self.metric_checks.values()) >= 3
        for check in self.metric_checks.values():
            check.setEnabled(check.isChecked() or not full)


class Diagnostics(QDialog):
    def __init__(self, parent, log_lines: list[str]):
        super().__init__(parent)
        self.setWindowTitle(tr('Gymtek • diagnostyka'))
        self.resize(790, 530)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(13)
        lay.addWidget(label(tr('DIAGNOSTYKA BLUETOOTH'), 'eyebrow'))
        lay.addWidget(label(tr('Dziennik połączenia'), 'section'))
        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setMaximumBlockCount(2000)
        self.logs.setPlainText('\n'.join(log_lines) if log_lines else tr('Brak zapisów z bieżącego połączenia.'))
        lay.addWidget(self.logs, 1)
        footer = QHBoxLayout()
        footer.addWidget(label(tr('Pliki CSV i pełne logi: ~/GymtekFTMS_logs'), 'muted'))
        footer.addStretch()
        open_btn = button(tr('Otwórz folder z plikami ↗'), 'ghost')
        open_btn.clicked.connect(self.open_folder)
        footer.addWidget(open_btn)
        close = button(tr('Zamknij'))
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        lay.addLayout(footer)

    def open_folder(self):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOG_DIR)))


class GymtekWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr('Gymtek Desktop · Trening'))
        self.resize(860, 495)
        self.setMinimumSize(820, 495)
        self.session_steps = 0
        self.today_steps = 0
        self.config = QSettings('GymtekFTMS', 'GymtekDesktop')
        self.menu_metrics = normalize_metrics(self.config.value('menu_metrics', list(DEFAULT_METRICS)))
        self.today_distance_m = 0.0
        self.today_elapsed_s = 0
        self.goal_notification = DailyGoalNotification(self.config, self.play_goal_sound)
        self._goal_sound = None
        self.device_name = str(self.config.value('device', 'FS-23AC47'))
        self.auto_connect = self.config.value('auto_connect', False, type=bool)
        self.auto_control = self.config.value('auto_control', False, type=bool)
        self.stride = float(self.config.value('stride_cm', 75.0))
        self.goal = int(self.config.value('goal_steps', 2000))
        self.start_speed = float(self.config.value('start_speed_kmh', 1.0))
        self.worker: BLEWorker | None = None
        self.connected = False
        self.speed = None
        self.steps = None
        self.speed_min = 1.0
        self.speed_max = 8.0
        self.debug_lines: list[str] = []
        self.diagnostics: Diagnostics | None = None
        self._last_distance_m = 0.0
        self._last_elapsed_s = 0
        self._steps_estimated = False
        self._allow_exit = False
        self._menu_bar = None
        self._connecting = False
        self._connection_cancelled = False
        self._connection_error = ''

        self.workout_store = None
        self.workout_recorder = None
        self.history_dialog = None
        history_error = None
        try:
            self.workout_store = WorkoutStore(LOG_DIR / 'workouts.sqlite3')
            self.workout_recorder = WorkoutRecorder(self.workout_store)
        except Exception as error:
            history_error = str(error)

        root = QWidget()
        root.setObjectName('root')
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(22, 20, 22, 12)
        main.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        logo = label('G', 'brandIcon')
        logo.setFixedSize(50, 50)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(logo)
        identity = QVBoxLayout()
        identity.setSpacing(0)
        identity.addWidget(label('GYMTEK', 'brand'))
        identity.addWidget(label('DESKTOP TRAINER  /  macOS', 'brandSub'))
        header.addLayout(identity)
        header.addStretch(1)
        self.connect_btn = button(tr('Połącz bieżnię'), 'primary')
        self.connect_btn.clicked.connect(self.connect)
        header.addWidget(self.connect_btn)
        self.disconnect_btn = button(tr('Rozłącz'), 'ghost')
        self.disconnect_btn.clicked.connect(self.disconnect)
        header.addWidget(self.disconnect_btn)
        setup = button(tr('Ustawienia'), 'ghost')
        setup.clicked.connect(self.open_settings)
        header.addWidget(setup)
        history_button = button(tr('Historia treningów ↗'), 'ghost')
        history_button.clicked.connect(self.open_history)
        header.addWidget(history_button)
        for header_button in (self.connect_btn, self.disconnect_btn,
                              setup, history_button):
            widget_style(header_button, 'padding: 11px 10px;')
        main.addLayout(header)

        self.connection_panel = panel('statusPanel')
        connection_layout = QVBoxLayout(self.connection_panel)
        connection_layout.setContentsMargins(16, 8, 16, 8)
        connection_layout.setSpacing(4)
        connection_row = QHBoxLayout()
        self.connection_title = label(tr('●  Bieżnia niepołączona'), 'label')
        widget_style(self.connection_title, 'font-weight: 700;')
        connection_row.addWidget(self.connection_title, 1)
        self.connection_action = button(tr('Anuluj'), 'ghost')
        self.connection_action.clicked.connect(self.connection_panel_action)
        connection_row.addWidget(self.connection_action)
        widget_style(self.connection_action, 'padding: 3px 10px;')
        self.connection_action.setFixedHeight(28)
        action_policy = self.connection_action.sizePolicy()
        action_policy.setRetainSizeWhenHidden(True)
        self.connection_action.setSizePolicy(action_policy)
        self.connection_action.hide()
        connection_layout.addLayout(connection_row)
        self.connection_detail = label('', 'label', True)
        self.connection_detail.setTextFormat(Qt.TextFormat.PlainText)
        connection_layout.addWidget(self.connection_detail)
        self.connection_busy = QProgressBar()
        self.connection_busy.setRange(0, 0)
        self.connection_busy.setTextVisible(False)
        widget_style(self.connection_busy, 'min-height: 4px; max-height: 4px; border-radius: 2px;')
        busy_policy = self.connection_busy.sizePolicy()
        busy_policy.setRetainSizeWhenHidden(True)
        self.connection_busy.setSizePolicy(busy_policy)
        connection_layout.addWidget(self.connection_busy)
        self.connection_detail.hide()
        self.connection_busy.hide()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(18)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(content)
        main.addWidget(scroll, 1)

        stats = QVBoxLayout()
        stats.setSpacing(12)
        content_layout.addLayout(stats)
        dashboard_panel = QWidget()
        dashboard_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        dashboard = QGridLayout(dashboard_panel)
        dashboard.setContentsMargins(0, 0, 0, 0)
        dashboard.setColumnStretch(0, 3)
        dashboard.setColumnStretch(1, 2)
        dashboard.setSpacing(14)
        stats.addWidget(dashboard_panel)
        metrics = QHBoxLayout()
        metrics.setSpacing(8)
        dashboard.addLayout(metrics, 0, 0)
        self.today_cards = []
        self.session_cards = []
        self.session_titles = []
        for name, unit in ((tr('Kroki'), tr('kroków')), (tr('Dystans'), tr('km  ·  szacowany')),
                           (tr('Czas ruchu'), tr('min : sek'))):
            card = panel('metric')
            box = QVBoxLayout(card)
            box.setContentsMargins(12, 12, 12, 12)
            box.setSpacing(4)
            box.addWidget(label(name.upper(), 'eyebrow'))
            box.addSpacing(4)
            box.addWidget(label(tr('Dzisiaj').upper(), 'muted'))
            today_value = label('—', 'metricValue')
            widget_style(today_value, 'font-size: 27px; font-weight: 750;')
            box.addWidget(today_value)
            if not self.today_cards:
                self.goal_label = label('', 'metricUnit')
                self.goal_label.setWordWrap(True)
                box.addWidget(self.goal_label)
            else:
                box.addWidget(label(unit, 'metricUnit'))
            box.addSpacing(4)
            divider = QFrame()
            divider.setFixedHeight(1)
            widget_style(divider, 'background: #29364D;')
            box.addWidget(divider)
            box.addSpacing(4)
            session_title = label(tr('Ta sesja').upper(), 'heroMeta')
            self.session_titles.append(session_title)
            box.addWidget(session_title)
            session_value = label('—')
            widget_style(session_value, 'font-size: 23px; font-weight: 700; color: #6EE7D2;')
            session_value.setToolTip(session_title.toolTip())
            box.addWidget(session_value)
            box.addWidget(label(unit, 'metricUnit'))
            box.addStretch(1)
            self.today_cards.append(today_value)
            self.session_cards.append(session_value)
            metrics.addWidget(card, 1)
        right = panel()
        dashboard.addWidget(right, 0, 1)
        controls = QVBoxLayout(right)
        controls.setContentsMargins(12, 12, 12, 12)
        controls.setSpacing(4)
        # Incremental adjustment always uses *measured* speed, never the target value.
        adjust = QHBoxLayout()
        adjust.setSpacing(10)
        controls.addWidget(label(tr('Prędkość').upper(), 'eyebrow'))
        self.minus_btn = button('−', 'stepper')
        self.plus_btn = button('+', 'stepper')
        for b in (self.minus_btn, self.plus_btn):
            b.setFixedWidth(58)
            b.setMinimumHeight(38)
            b.setToolTip(tr('Zmiana prędkości o 0,1 km/h'))
        self.minus_btn.clicked.connect(lambda: self.change_speed(-0.1))
        self.plus_btn.clicked.connect(lambda: self.change_speed(+0.1))
        adjust.addWidget(self.minus_btn)
        measured = QVBoxLayout()
        measured.setSpacing(0)
        self.current_speed = label('—', 'speedValue')
        widget_style(self.current_speed, 'font-size: 32px; font-weight: 800;')
        self.current_speed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        measured.addWidget(self.current_speed)
        speed_unit = label('km/h', 'metricUnit')
        speed_unit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        measured.addWidget(speed_unit)
        adjust.addLayout(measured, 1)
        adjust.addWidget(self.plus_btn)
        controls.addLayout(adjust)

        target_box = panel('panelInner')
        target_box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        target_layout = QVBoxLayout(target_box)
        target_layout.setContentsMargins(10, 8, 10, 8)
        target_layout.setSpacing(6)
        target_layout.addWidget(label(tr('PRĘDKOŚĆ DO USTAWIENIA'), 'eyebrow'))
        self.target_speed = QDoubleSpinBox()
        self.target_speed.setDecimals(1)
        self.target_speed.setRange(1, 8)
        self.target_speed.setSingleStep(0.1)
        self.target_speed.setValue(self.start_speed)
        self.target_speed.setSuffix(' km/h')
        widget_style(self.target_speed, 'padding: 6px 8px; font-size: 14px;')
        target_row = QHBoxLayout()
        target_row.setSpacing(8)
        target_row.addWidget(self.target_speed, 1)
        target_layout.addLayout(target_row)
        presets = QHBoxLayout()
        presets.setSpacing(7)
        for value in (2.0, 2.5, 3.0):
            quick = button(f'{value:.1f}'.replace('.', decimal_separator()), 'preset')
            quick.setToolTip(tr('Wybierz prędkość. Zastosowanie wymaga osobnego kliknięcia.'))
            widget_style(quick, 'padding: 6px 10px;')
            quick.clicked.connect(lambda _, v=value: self.target_speed.setValue(v))
            presets.addWidget(quick)
        target_layout.addLayout(presets)
        self.apply_speed_btn = button(tr('Ustaw tę prędkość'))
        self.apply_speed_btn.clicked.connect(self.apply_speed)
        widget_style(self.apply_speed_btn, 'padding: 9px 8px; font-size: 12px;')
        target_row.addWidget(self.apply_speed_btn)
        controls.addWidget(target_box)

        session_panel = panel()
        session_controls = QVBoxLayout(session_panel)
        session_controls.setContentsMargins(20, 12, 20, 12)
        session_controls.setSpacing(12)
        self.arm = QCheckBox(tr('Odblokuj sterowanie z komputera'))
        self.arm.setChecked(self.auto_control)
        self.arm.setToolTip(tr('Wymagane do START i zmian prędkości. STOP jest zawsze dostępny po połączeniu.'))
        self.arm.stateChanged.connect(self.refresh_controls)
        session_controls.addWidget(self.arm)
        start_stop = QHBoxLayout()
        start_stop.setSpacing(10)
        self.start_btn = button('▶  START', 'primary')
        self.start_btn.clicked.connect(self.start_belt)
        self.stop_btn = button('■  STOP', 'danger')
        self.stop_btn.clicked.connect(self.stop_belt)
        self.start_btn.setMinimumHeight(55)
        self.stop_btn.setMinimumHeight(55)
        start_stop.addWidget(self.start_btn, 1)
        start_stop.addWidget(self.stop_btn, 1)
        session_controls.addLayout(start_stop)
        footer = QVBoxLayout()
        footer.setSpacing(12)
        footer.addWidget(session_panel)
        stats.addLayout(footer)

        self.history_status = label('', 'muted')
        self.history_status.setWordWrap(True)
        self.history_status.hide()
        footer.addWidget(self.history_status)
        footer.addWidget(self.connection_panel)
        if history_error:
            self.history_status.setText(tr('Nie można zapisywać treningów. ') + history_error)
            self.history_status.show()
        self.summary_timer = QTimer(self)
        self.summary_timer.timeout.connect(self.refresh_summaries)
        self.summary_timer.start(1000)
        self.refresh_summaries()
        self.refresh_controls()
        self.init_menu_bar()
        self.ensurePolished()
        scroll.setMinimumHeight(content.minimumSizeHint().height())
        main.activate()
        self.setMinimumHeight(max(self.minimumHeight(), root.minimumSizeHint().height()))
        if self.auto_connect:
            QTimer.singleShot(0, self.connect)

    def open_history(self):
        if self.workout_store is None:
            QMessageBox.warning(self, tr('Historia niedostępna'), self.history_status.text())
            return
        if self.history_dialog is None:
            self.history_dialog = HistoryDialog(self, self.workout_store)
        self.history_dialog.refresh()
        self.history_dialog.show()
        self.history_dialog.raise_()
        self.history_dialog.activateWindow()

    def record_workout(self, data=None):
        if self.workout_recorder is None:
            return
        try:
            if data is None:
                self.workout_recorder.finish()
            else:
                self.workout_recorder.observe(data, self.device_name, self.stride)
        except Exception as error:
            self.history_status.setText(tr('Błąd zapisu treningów. Sprawdź wolne miejsce i uprawnienia do folderu logów.'))
            self.history_status.show()
            self.log_line(tr('Historia treningów: {0}', error))
            self.workout_recorder = None

    def log_line(self, line: str):
        self.debug_lines.append(line)
        if len(self.debug_lines) > 2000:
            del self.debug_lines[:500]
        if self.diagnostics and self.diagnostics.isVisible():
            self.diagnostics.logs.appendPlainText(line)

    def open_diagnostics(self):
        self.diagnostics = Diagnostics(self, self.debug_lines)
        self.diagnostics.exec()
        self.diagnostics = None

    def open_settings(self):
        dlg = Preferences(self, self.device_name, self.stride, self.goal,
                          self.start_speed, self.speed_min, self.speed_max,
                          self.auto_connect, self.auto_control)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_name = dlg.device.text().strip()
        if not new_name:
            QMessageBox.warning(self, tr('Nieprawidłowa nazwa'), tr('Podaj nazwę urządzenia Bluetooth.'))
            return
        self.device_name = new_name
        self.auto_connect = dlg.auto_connect.isChecked()
        control_preference_changed = self.auto_control != dlg.auto_control.isChecked()
        self.auto_control = dlg.auto_control.isChecked()
        if control_preference_changed:
            self.arm.setChecked(self.auto_control)
        self.stride = float(dlg.stride.value())
        self.goal = int(dlg.goal.value())
        self.start_speed = float(dlg.start_speed.value())
        selected_language = dlg.language.currentData()
        language_changed = selected_language != self.config.value('language', language())
        self.config.setValue('language', selected_language)
        self.menu_metrics = tuple(key for key, check in dlg.metric_checks.items() if check.isChecked())
        self.config.setValue('menu_metrics', list(self.menu_metrics))
        self.update_menu_bar()
        self.config.setValue('theme', dlg.theme.currentData())
        apply_theme(QApplication.instance(), STYLES, dlg.theme.currentData())
        self.config.setValue('device', self.device_name)
        self.config.setValue('start_minimized', dlg.start_minimized.isChecked())
        self.config.setValue('auto_connect', self.auto_connect)
        self.config.setValue('auto_control', self.auto_control)
        self.config.setValue('stride_cm', self.stride)
        self.config.setValue('goal_steps', self.goal)
        self.config.setValue('start_speed_kmh', self.start_speed)
        self.update_daily_goal()
        if self.connected:
            self.log_line(tr('Zmieniono ustawienia. Nazwa i długość kroku zostaną użyte przy kolejnym połączeniu.'))
        if language_changed and selected_language != language():
            QMessageBox.information(self, tr('Zmiana języka'),
                                    tr('Język zmieni się po ponownym uruchomieniu aplikacji. Zakończ Gymtek przez menu „Zakończ Gymtek Desktop”, a następnie uruchom ponownie. Samo zamknięcie okna ukrywa aplikację w pasku menu.'))

    def connect(self):
        if self.worker and self.worker.isRunning():
            return
        self._connecting = True
        self._connection_cancelled = False
        self._connection_error = ''
        self.on_connection_progress(0, tr('Szukam {0}. Skanowanie Bluetooth trwa około 10 sekund.', self.device_name))
        self.arm.setChecked(self.auto_control)
        self.speed = None
        self.current_speed.setText('—')
        self.debug_lines.clear()
        self.worker = BLEWorker(device_name=self.device_name, stride_cm=self.stride)
        self.worker.message.connect(self.log_line)
        self.worker.connection_progress.connect(self.on_connection_progress)
        self.worker.connection_failed.connect(self.on_connection_failed)
        self.worker.connection.connect(self.on_connection)
        self.worker.measurement.connect(self.on_measurement)
        self.worker.speed_range.connect(self.on_speed_range)
        self.worker.finished.connect(self.on_finished)
        self.connect_btn.setEnabled(False)
        self.disconnect_btn.setEnabled(True)
        self.worker.start()
        self.update_menu_bar()

    def disconnect(self):
        if self.worker:
            if self._connecting:
                self._connection_cancelled = True
                self.connection_title.setText(tr('Anulowanie połączenia…'))
                self.connection_detail.setText(tr('Zamykam połączenie Bluetooth.'))
                self.connection_action.setEnabled(False)
            self.worker.stop_worker()
            self.refresh_controls()

    def connection_panel_action(self):
        if self._connecting:
            self.disconnect()
        else:
            self.connect()

    def on_connection_progress(self, stage: int, detail: str):
        if self._connection_cancelled:
            return
        if stage == 3:
            self._connecting = False
            self.show_belt_status()
            return
        titles = (tr('1 / 3 · Szukam bieżni'), tr('2 / 3 · Łączę z bieżnią'),
                  tr('3 / 3 · Przygotowuję bieżnię'))
        self.connection_title.setText(titles[stage])
        self.connection_title.setToolTip(detail)
        self.connection_detail.setText(detail)
        self.connection_busy.show()
        self.connection_action.setText(tr('Anuluj'))
        self.connection_action.setEnabled(True)
        self.connection_action.show()
        self.connection_detail.hide()
        self.style_status(False)

    def style_status(self, running: bool):
        self.connection_panel.setObjectName('statusRunning' if running else 'statusPanel')
        self.connection_panel.style().unpolish(self.connection_panel)
        self.connection_panel.style().polish(self.connection_panel)

    def show_belt_status(self, text: str | None = None):
        self.connection_title.setToolTip('')
        running = self.speed is not None and self.speed > 0.05
        self.connection_title.setText(text or (tr('●  Trening w toku') if running else
                                             tr('●  Pas zatrzymany') if self.speed is not None else
                                             tr('●  Połączono · oczekuję na dane')))
        self.connection_detail.hide()
        self.connection_busy.hide()
        self.connection_action.hide()
        self.style_status(running and text is None)

    def on_connection_failed(self, message: str):
        self._connection_error = message

    def on_connection(self, connected: bool, status: str):
        newly_connected = connected and not self.connected
        self.connected = connected
        if newly_connected and self.auto_control:
            self.arm.setChecked(True)
        self.connection_panel.setToolTip(status)
        self.refresh_controls()
        self.update_menu_bar()

    def on_finished(self):
        self.record_workout()
        self.speed = None
        self.current_speed.setText('—')
        self.refresh_summaries()
        was_connecting = self._connecting
        self._connecting = False
        self.connected = False
        self.worker = None
        self.arm.setChecked(self.auto_control)
        self.connect_btn.setEnabled(True)
        self.disconnect_btn.setEnabled(False)
        self.refresh_controls()
        self.update_menu_bar()
        if self._connection_cancelled:
            self.show_belt_status(tr('●  Anulowano połączenie'))
        elif was_connecting or self._connection_error:
            self.connection_title.setText(tr('Nie udało się połączyć'))
            self.connection_detail.setText(self._connection_error or tr('Połączenie zostało przerwane. Sprawdź bieżnię i spróbuj ponownie.'))
            self.connection_busy.hide()
            self.connection_action.setText(tr('Spróbuj ponownie'))
            self.connection_action.setEnabled(True)
            self.connection_action.show()
            self.connection_detail.show()
            self.style_status(False)
        else:
            self.show_belt_status(tr('●  Bieżnia rozłączona'))

    def on_measurement(self, data: dict):
        self.record_workout(data)
        self.speed = data.get('speed_kmh')
        speed = self.speed
        self.current_speed.setText('—' if speed is None else f'{speed:.1f}'.replace('.', decimal_separator()))
        self.refresh_summaries()
        if not self._connecting and not self._connection_cancelled:
            self.show_belt_status()
        self.refresh_controls()
        self.update_menu_bar()

    def refresh_summaries(self):
        if self.workout_store is None:
            return
        try:
            today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
            latest = self.workout_recorder.latest if self.workout_recorder else None
            tooltip = (tr('Ta sesja · od {0}', datetime.fromtimestamp(latest['started']).strftime('%H:%M'))
                       if latest else '')
            for widget in self.session_titles + self.session_cards:
                widget.setToolTip(tooltip)
            for cards, rows in ((self.today_cards, self.workout_store.daily_rows(today.date())),
                                (self.session_cards, [latest] if latest else [])):
                steps = sum(round(row['steps']) for row in rows)
                distance = sum(row['distance'] for row in rows)
                seconds = sum(row['duration'] for row in rows)
                estimated = any(row['source'] != 'sensor' for row in rows)
                cards[0].setText(number(steps, 0))
                cards[1].setText(number(distance / 1000, 3))
                cards[2].setText(duration(seconds))
                if cards is self.today_cards:
                    self.today_steps = steps
                    self.today_distance_m = distance
                    self.today_elapsed_s = int(seconds)
                if cards is self.session_cards:
                    self.session_steps = steps
                    self.steps = steps
                    self._last_distance_m = distance
                    self._last_elapsed_s = int(seconds)
                    self._steps_estimated = estimated
            self.update_daily_goal()
            self.goal_notification.observe(today.date().isoformat(), self.today_steps, self.goal)
            self.update_menu_bar()
        except Exception as error:
            self.history_status.setText(tr('Nie można zapisywać treningów. ') + str(error))
            self.history_status.show()

    def play_goal_sound(self):
        try:
            if self._goal_sound is None:
                from PyQt6.QtMultimedia import QSoundEffect
                self._goal_sound = QSoundEffect(self)
                self._goal_sound.setSource(QUrl.fromLocalFile(str(Path(__file__).parent / 'assets' / 'daily-goal.wav')))
                self._goal_sound.setVolume(0.5)
            self._goal_sound.play()
        except (ImportError, RuntimeError):
            QApplication.beep()

    def update_daily_goal(self):
        self.goal_label.setText(tr('Cel dzienny: {0}', number(self.goal, 0)))
        self.goal_label.setToolTip(tr('Dzisiaj: {0} / {1} kroków',
                                      number(self.today_steps, 0), number(self.goal, 0)))
        widget_style(self.goal_label, 'color: #6EE7D2;' if self.today_steps >= self.goal else '')

    def on_speed_range(self, low: float, high: float, increment: float):
        self.speed_min = max(0.1, low)
        self.speed_max = high
        self.target_speed.setRange(self.speed_min, self.speed_max)
        if increment > 0:
            self.target_speed.setSingleStep(increment)
        self.log_line(tr('Przedział prędkości: {0:.1f}–{1:.1f} km/h', low, high))
        self.update_menu_bar()

    def refresh_controls(self):
        busy = self.worker is not None and self.worker.isRunning()
        armed = self.connected and self.arm.isChecked()
        running = self.speed is not None and self.speed > 0.05
        self.connect_btn.setEnabled(not busy)
        self.disconnect_btn.setEnabled(busy)
        self.start_btn.setEnabled(armed and not running)
        self.apply_speed_btn.setEnabled(armed and running)
        self.plus_btn.setEnabled(armed and running and self.speed < self.speed_max - 0.01)
        self.minus_btn.setEnabled(armed and running and self.speed > self.speed_min + 0.01)
        self.stop_btn.setEnabled(self.connected)
        self.arm.setEnabled(self.connected)
        self.update_menu_bar()

    def start_belt(self):
        if not self.connected or not self.arm.isChecked() or not self.worker:
            return
        desired = min(self.speed_max, max(self.speed_min, self.start_speed))
        self.target_speed.setValue(desired)
        self.log_line(f'UI START => {desired:.1f} km/h')
        self.worker.send('start', desired)

    def change_speed(self, delta: float):
        if not self.connected or not self.arm.isChecked() or not self.worker:
            return
        if self.speed is None or self.speed <= 0.05:
            return
        requested = round(min(self.speed_max, max(self.speed_min, self.speed + delta)), 1)
        if abs(requested - self.speed) < 0.01:
            return
        self.target_speed.setValue(requested)
        self.log_line(tr('UI zmiana względna => {0:.1f} km/h', requested))
        self.worker.send('speed', requested)

    def apply_speed(self):
        if not self.connected or not self.arm.isChecked() or not self.worker:
            return
        if self.speed is None or self.speed <= 0.05:
            return
        desired = float(self.target_speed.value())
        self.log_line(tr('UI ustaw prędkość => {0:.1f} km/h', desired))
        self.worker.send('speed', desired)

    def stop_belt(self):
        if self.connected and self.worker:
            self.log_line('UI STOP')
            self.worker.send('stop')

    def init_menu_bar(self):
        self._menu_bar = make_menu_bar(self, self.menu_action)
        self.update_menu_bar()

    def update_menu_bar(self):
        if self._menu_bar is None:
            return
        worker_busy = bool(self.worker and self.worker.isRunning())
        self._menu_bar.update(MenuBarState(
            connected=self.connected, scanning=worker_busy and not self.connected,
            speed=self.speed, steps=max(0, self.steps or 0),
            steps_estimated=self._steps_estimated,
            distance_m=self._last_distance_m,
            elapsed_s=self._last_elapsed_s,
            today_steps=self.today_steps, today_distance_m=self.today_distance_m,
            today_elapsed_s=self.today_elapsed_s, metrics=self.menu_metrics,
            start_speed=min(self.speed_max, max(self.speed_min, self.start_speed)),
            armed=self.arm.isChecked(), speed_min=self.speed_min,
            speed_max=self.speed_max, window_visible=self.isVisible(),
        ))

    def hide_to_menu_bar(self):
        if self._menu_bar is None:
            QMessageBox.warning(self, tr('Brak paska menu'), tr('Nie udało się utworzyć ikony menu.'))
            return
        self.hide()
        self.update_menu_bar()

    def show_from_menu_bar(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.update_menu_bar()

    def menu_action(self, action_id: int):
        if action_id == SHOW:
            self.hide_to_menu_bar() if self.isVisible() else self.show_from_menu_bar()
        elif action_id == CONNECT:
            self.connect()
        elif action_id == DISCONNECT:
            self.disconnect()
        elif action_id == ARM:
            self.arm.setChecked(not self.arm.isChecked())
        elif action_id == START:
            self.start_belt()
        elif action_id == STOP:
            self.stop_belt()
        elif action_id == SPEED_DOWN:
            self.change_speed(-0.1)
        elif action_id == SPEED_UP:
            self.change_speed(+0.1)
        elif action_id in SPEED_PRESETS:
            desired = SPEED_PRESETS[action_id]
            if not self.connected or not self.arm.isChecked() or not self.worker:
                return
            if not self.speed_min <= desired <= self.speed_max:
                return
            self.start_speed = desired
            self.config.setValue('start_speed_kmh', desired)
            self.target_speed.setValue(desired)
            if self.speed is not None and self.speed > 0.05:
                self.worker.send('speed', desired)
        elif action_id == SETTINGS:
            self.show_from_menu_bar()
            self.open_settings()
        elif action_id == EXIT:
            self.request_exit()
        self.update_menu_bar()

    def request_exit(self):
        self._allow_exit = True
        self.close()

    def changeEvent(self, event):
        # The yellow minimize button also switches to the menu bar rather than Dock.
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized() and self._menu_bar is not None:
            QTimer.singleShot(0, self.hide_to_menu_bar)

    def closeEvent(self, event):
        # Close hides to menu bar; explicit Quit is the only process exit.
        if not self._allow_exit and self._menu_bar is not None:
            event.ignore()
            self.hide_to_menu_bar()
            return
        if self.worker and self.worker.isRunning():
            choice = QMessageBox.question(
                self if self.isVisible() else None, tr('Zakończyć Gymtek Desktop?'),
                tr('Zakończenie aplikacji i rozłączenie Bluetooth NIE zatrzymają bieżni. Jeśli pas jest w ruchu, zatrzymaj go pilotem lub fizycznym STOP.\n\nNa pewno zakończyć program?'),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if choice != QMessageBox.StandardButton.Yes:
                self._allow_exit = False
                event.ignore()
                return
            self.worker.stop_worker()
            if not self.worker.wait(9000):
                QMessageBox.warning(self, tr('Rozłączanie'), tr('Połączenie nadal się zamyka. Spróbuj ponownie.'))
                self._allow_exit = False
                event.ignore()
                return
        self.record_workout()
        if self._menu_bar is not None:
            self._menu_bar.remove()
            self._menu_bar = None
        event.accept()
        QApplication.instance().quit()


def main():
    app = QApplication(sys.argv)
    configure(app)
    app.setApplicationName('Gymtek Desktop')
    app.setQuitOnLastWindowClosed(False)
    app.setOrganizationName('GymtekFTMS')
    app.setStyle('Fusion')
    initialize(app, STYLES)
    from splash import StartupSplash

    minimized = QSettings('GymtekFTMS', 'GymtekDesktop').value('start_minimized', False, type=bool)
    splash = None if minimized else StartupSplash()
    if splash is not None:
        splash.show()
        app.processEvents()
    try:
        window = GymtekWindow()
    except Exception:
        if splash is not None:
            splash.close()
        raise

    if minimized and window._menu_bar is not None:
        window.hide_to_menu_bar()
    else:
        window.show()
        window.update_menu_bar()
    if splash is not None:
        splash.raise_()
        splash.activateWindow()
        QTimer.singleShot(2000, lambda: splash.finish(window))
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
