"""Resolution-independent startup artwork drawn with Qt."""
from themes import widget_style, colour, apply_theme, initialize
from i18n import tr, decimal_separator
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QSplashScreen


class StartupSplash(QSplashScreen):
    def __init__(self):
        screen = QApplication.primaryScreen()
        ratio = screen.devicePixelRatio() if screen else 1.0
        pixmap = QPixmap(round(640 * ratio), round(380 * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        background = QLinearGradient(0, 0, 640, 380)
        background.setColorAt(0, QColor(colour('#192E49')))
        background.setColorAt(1, QColor(colour('#0B1020')))
        painter.setPen(QPen(QColor(colour('#30445D')), 1))
        painter.setBrush(background)
        painter.drawRoundedRect(QRectF(1, 1, 638, 378), 24, 24)

        # Perspective running track: vector artwork stays crisp on Retina screens.
        painter.save()
        painter.setClipRect(QRectF(320, 20, 319, 290))
        painter.translate(480, 155)
        painter.rotate(-32)
        for index in range(5):
            inset = index * 15
            color = QColor(colour('#6EE7D2'))
            color.setAlpha(35 + index * 25)
            painter.setPen(QPen(color, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(-132 + inset, -178 + inset,
                                          264 - inset * 2, 356 - inset * 2),
                                    100 - inset, 100 - inset)
        painter.setPen(QPen(QColor(colour('#91F1DC')), 6, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # A simple runner at the heart of the track.
        painter.drawEllipse(QPointF(6, -42), 10, 10)
        path = QPainterPath(QPointF(1, -19))
        path.lineTo(-13, 17)
        path.lineTo(12, 42)
        path.moveTo(-13, 17)
        path.lineTo(-43, 42)
        path.moveTo(-27, -8)
        path.lineTo(1, -19)
        path.lineTo(24, 0)
        path.lineTo(44, -7)
        painter.drawPath(path)
        painter.restore()

        def text(x, y, content, size, color, weight=QFont.Weight.Normal):
            font = QFont('Avenir Next')
            font.setPixelSize(size)
            font.setWeight(weight)
            painter.setFont(font)
            painter.setPen(QColor(colour(color)))
            painter.drawText(x, y, content)

        text(40, 59, tr('T W Ó J   R Y T M .   T W Ó J   C E L .'), 11, '#8FAFBD', QFont.Weight.DemiBold)
        text(38, 137, 'GYMTEK', 48, '#F1F5FB', QFont.Weight.Bold)
        text(41, 169, 'D E S K T O P', 14, '#6EE7D2', QFont.Weight.DemiBold)
        text(40, 222, tr('Każdy krok ma znaczenie.'), 18, '#C5D4E3')
        painter.setPen(QPen(QColor(colour('#293A50')), 1))
        painter.drawLine(40, 284, 600, 284)
        painter.end()
        super().__init__(pixmap, Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(tr('Gymtek Desktop · Uruchamianie'))

    def drawContents(self, painter):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont('Avenir Next')
        font.setPixelSize(13)
        painter.setFont(font)
        painter.setPen(QColor(colour('#AFC1D5')))
        painter.drawText(40, 318, tr('Przygotowuję Twój panel treningu…'))

    def mousePressEvent(self, event):
        # QSplashScreen normally dismisses on click; keep it until startup is ready.
        event.accept()
