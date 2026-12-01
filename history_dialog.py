"""Workout history, calendar summaries and individual session details."""
from themes import widget_style, colour, apply_theme, initialize
from i18n import tr, decimal_separator
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout,
                             QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget, QScrollArea, QPushButton, QFileDialog, QMessageBox)
from workout_history import period_start
from history_export import export_history
from pathlib import Path

STATUS = {'active': 'W toku', 'completed': 'Zakończony', 'interrupted': 'Przerwany'}
SOURCE = {'sensor': 'Czujnik bieżni', 'estimated': 'Szacowane', 'mixed': 'Częściowo szacowane'}


def duration(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f'{hours}:{minutes:02}:{seconds:02}' if hours else f'{minutes}:{seconds:02}'


def number(value, digits=1):
    return f'{value:,.{digits}f}'.replace(',', ' ').replace('.', decimal_separator())


class ActivityChart(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(210)
        self.days = []

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.days:
            painter.setPen(QColor(colour('#8FA0B8')))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr('Tutaj pojawi się Twoja aktywność'))
            return
        width = (self.width() - 20) / len(self.days)
        maximum = max(1, max(value['duration'] for _, value in self.days))
        font = painter.font()
        font.setPixelSize(12)
        painter.setFont(font)
        for index, (day, value) in enumerate(self.days):
            x = 10 + index * width
            height = max(2, value['duration'] / maximum * 95)
            top = 180 - height
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colour('#6EE7D2' if value['duration'] else '#29364D')))
            painter.drawRoundedRect(QRectF(x + 4, top, width - 8, height), 3, 3)
            if value['duration'] or value['steps'] or value['distance']:
                painter.setPen(QColor(colour('#C5D4E3')))
                lines = [duration(round(value['duration'])),
                         number(value['distance'] / 1000, 2) + ' km',
                         tr('{0} kroków', number(round(value['steps']), 0))]
                for line, text in enumerate(lines):
                    painter.drawText(QRectF(x, top - 60 + line * 18, width, 18),
                                     Qt.AlignmentFlag.AlignCenter, text)
            painter.setPen(QColor(colour('#8FA0B8')))
            painter.drawText(QRectF(x, 188, width, 18), Qt.AlignmentFlag.AlignCenter, day.strftime('%d.%m'))


class HistoryDialog(QDialog):
    def __init__(self, parent, store):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr('Gymtek · Historia treningów'))
        self.resize(1020, 800)
        self.setMinimumSize(780, 580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(16)
        top = QHBoxLayout()
        title = QLabel(tr('Twoja aktywność'))
        title.setObjectName('section')
        top.addWidget(title)
        top.addStretch()
        self.period = QComboBox()
        for title, key in [(tr('Ten tydzień'), 'week'), (tr('Ten miesiąc'), 'month'),
                           (tr('Ostatnie 7 dni'), '7days'), (tr('Ostatnie 30 dni'), '30days'), (tr('Cała historia'), 'all')]:
            self.period.addItem(title, key)
        widget_style(self.period, 'QComboBox { background: #263650; color: #EAF0FA; padding: 9px; border-radius: 8px; }')
        top.addWidget(self.period)
        self.export_buttons = []
        for title, kind in ((tr('Eksport CSV'), 'csv'), (tr('Eksport XLS'), 'xls')):
            button = QPushButton(title)
            button.setToolTip(tr('Eksportuj wszystkie sesje z wybranego okresu. Wybierz „Cała historia”, aby wyeksportować wszystko.'))
            button.clicked.connect(lambda checked=False, kind=kind: self.export(kind))
            top.addWidget(button)
            self.export_buttons.append(button)
        layout.addLayout(top)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        widget_style(self.summary, 'background: #17283E; padding: 18px; border-radius: 12px; font-size: 16px;')
        layout.addWidget(self.summary)
        layout.addWidget(QLabel(tr('Dziennie: czas ruchu, dystans i kroki · maksymalnie ostatnie 31 dni')))
        self.chart = ActivityChart()
        self.chart_scroll = QScrollArea()
        self.chart_scroll.setWidgetResizable(True)
        self.chart_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chart_scroll.setFixedHeight(232)
        self.chart_scroll.setWidget(self.chart)
        layout.addWidget(self.chart_scroll)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr('Data'), tr('Czas ruchu'), tr('Dystans km ≈'), tr('Kroki'), tr('Śr. km/h ≈'), 'Status'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        widget_style(self.table, 'QTableWidget { background: #101A2A; color: #EDF7FF; gridline-color: #29364D; border: 0; } QHeaderView::section { background: #263650; color: #BDCCDE; padding: 9px; border: 0; } QTableWidget::item:selected { background: #28534F; color: #EDF7FF; }')
        layout.addWidget(self.table, 1)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setMinimumHeight(75)
        layout.addWidget(self.details)
        note = QLabel(tr('Zapis automatyczny od wykrycia ruchu do zatrzymania pasa. Rozłączenie kończy zapis jako przerwany.\n≈ dane szacowane. Podsumowania według daty rozpoczęcia; tydzień od poniedziałku. Dane tylko na tym komputerze.'))
        note.setWordWrap(True)
        note.setMinimumHeight(58)
        note.setObjectName('muted')
        layout.addWidget(note)
        self.period.currentIndexChanged.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.show_details)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        self.refresh()

    def refresh(self):
        from datetime import timedelta
        selected = self.table.currentRow()
        selected_id = self.rows[selected]['id'] if hasattr(self, 'rows') and 0 <= selected < len(self.rows) else None
        now = datetime.now().astimezone()
        start = period_start(self.period.currentData(), now)
        try:
            rows = self.store.rows(start)
        except Exception as error:
            self.details.setText(tr('Nie udało się odczytać historii: {0}', error))
            return
        self.rows = rows
        for button in self.export_buttons:
            button.setEnabled(bool(rows))
        total_time = sum(row['duration'] for row in rows)
        distance = sum(row['distance'] for row in rows)
        steps = sum(round(row['steps']) for row in rows)
        days = {datetime.fromtimestamp(row['started']).date() for row in rows}
        estimated = any(row['source'] != 'sensor' for row in rows)
        self.summary.setText(tr('{0} sesji   ·   {1} aktywnych dni   ·   {2} ruchu\n≈ {3} km   ·   {4}{5} kroków', len(rows), len(days), duration(total_time), number(distance / 1000, 2), '≈ ' if estimated else '', number(steps, 0)))
        chart_start = max(start.date() if start else now.date() - timedelta(days=30),
                          now.date() - timedelta(days=30))
        daily = {}
        for row in rows:
            day = datetime.fromtimestamp(row['started']).date()
            total = daily.setdefault(day, dict(duration=0., distance=0., steps=0))
            for key in total:
                total[key] += row[key]
        self.chart.days = [(chart_start + timedelta(days=i),
                            daily.get(chart_start + timedelta(days=i), dict(duration=0., distance=0., steps=0)))
                           for i in range((now.date() - chart_start).days + 1)]
        self.chart.setMinimumWidth(len(self.chart.days) * 115 + 20)
        self.chart.update()
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            average = row['distance'] / row['duration'] * 3.6 if row['duration'] else 0
            values = [datetime.fromtimestamp(row['started']).strftime('%d.%m.%Y  %H:%M'),
                      duration(row['duration']), number(row['distance'] / 1000, 2),
                      ('≈ ' if row['source'] != 'sensor' else '') + number(round(row['steps']), 0),
                      number(average), tr(STATUS[row['status']])]
            for col, value in enumerate(values):
                self.table.setItem(index, col, QTableWidgetItem(value))
        self.table.blockSignals(False)
        if rows:
            target = next((i for i, row in enumerate(rows) if row['id'] == selected_id), 0)
            self.table.selectRow(target)
            self.show_details()
        else:
            self.details.setText(tr('Brak treningów w tym okresie. Połącz bieżnię i rozpocznij marsz — sesja zapisze się automatycznie.'))

    def export(self, kind):
        # Snapshot all rows in the selected period, not only the selected table row.
        try:
            rows = self.store.rows(period_start(self.period.currentData()))
        except Exception as error:
            QMessageBox.warning(self, tr('Błąd eksportu'), str(error))
            return
        if not rows:
            QMessageBox.information(self, tr('Eksport historii'), tr('Brak sesji do eksportu w wybranym okresie.'))
            return
        filename = f"gymtek-{self.period.currentData()}-{datetime.now():%Y-%m-%d}.{kind}"
        path, _ = QFileDialog.getSaveFileName(self, tr('Eksport historii'),
                                             str(Path.home() / filename),
                                             'CSV (*.csv)' if kind == 'csv' else 'Excel 97–2003 (*.xls)')
        if not path:
            return
        if not Path(path).suffix:
            path += '.' + kind
        try:
            export_history(path, rows, kind)
        except Exception as error:
            QMessageBox.warning(self, tr('Błąd eksportu'), tr('Nie udało się zapisać pliku: {0}', error))
            return
        QMessageBox.information(self, tr('Eksport historii'), tr('Wyeksportowano {0} sesji do pliku:\n{1}', len(rows), path))

    def show_details(self):
        index = self.table.currentRow()
        if not 0 <= index < len(self.rows):
            return
        row = self.rows[index]
        begin = datetime.fromtimestamp(row['started']).strftime('%d.%m.%Y %H:%M:%S')
        end = datetime.fromtimestamp(row['ended']).strftime('%d.%m.%Y %H:%M:%S')
        self.details.setText(tr('{0} → {1}  ·  {2}\nMaksymalna prędkość: {3} km/h  ·  Kroki: {4}\nBieżnia: {5}  ·  Dystans szacowany z prędkości. Zapis obejmuje tylko odebrane dane.', begin, end, tr(STATUS[row['status']]), number(row['max_speed']), tr(SOURCE[row['source']]), row['device']))
