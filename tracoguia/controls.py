"""Ações compactas do painel e do editor. Os ícones acompanham a paleta do Krita."""
from PyQt5.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PyQt5.QtWidgets import QToolButton


def _icon(kind, color):
    pix = QPixmap(48, 48)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(color, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind in ("undo", "redo"):
        if kind == "redo":
            p.translate(24, 0)
            p.scale(-1, 1)
        path = QPainterPath(QPointF(8, 4))
        path.lineTo(3, 9)
        path.lineTo(8, 14)
        path.moveTo(3, 9)
        path.lineTo(13, 9)
        path.cubicTo(20, 9, 21, 13, 21, 19)
        p.drawPath(path)
    elif kind in ("expand", "collapse"):
        for i in range(4):
            corner = 4 if kind == "expand" else 9
            p.drawLine(4, corner, 9, corner)
            p.drawLine(corner, 4, corner, 9)
            p.translate(24, 0)
            p.rotate(90)
    elif kind == "quad":
        for x in (2.5, 13.5):
            for y in (2.5, 13.5):
                p.drawRoundedRect(QRectF(x, y, 8, 8), 1.4, 1.4)
    elif kind == "tools":
        for y, x in ((6, 9), (12, 16), (18, 8)):
            p.drawLine(3, y, x-2, y)
            p.drawLine(x+2, y, 21, y)
            p.drawEllipse(QPointF(x, y), 2, 2)
    elif kind in ("lock", "unlock"):
        path = QPainterPath(QPointF(16, 10))
        path.lineTo(16, 7)
        if kind == "lock":
            path.cubicTo(16, 1, 8, 1, 8, 7)
            path.lineTo(8, 10)
        else:
            path.cubicTo(16, 1, 22, 1, 22, 7)
        p.drawPath(path)
        p.drawRoundedRect(QRectF(5, 10, 14, 11), 2, 2)
        p.drawLine(12, 14, 12, 17)
    elif kind in ("eye", "eye-off"):
        path = QPainterPath(QPointF(2, 12))
        path.cubicTo(7, 3, 17, 3, 22, 12)
        path.cubicTo(17, 21, 7, 21, 2, 12)
        p.drawPath(path)
        p.drawEllipse(QPointF(12, 12), 2.8, 2.8)
        if kind == "eye-off":
            p.drawLine(4, 3, 20, 21)
    elif kind == "more":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for x in (5, 12, 19):
            p.drawEllipse(QPointF(x, 12), 1.7, 1.7)
    p.end()
    return QIcon(pix)


class ToolButton(QToolButton):
    def __init__(self, kind, text, slot=None, *, show_text=False, toggle=False):
        super().__init__()
        self.setAutoRaise(True)
        self.setMinimumSize(34, 32)
        self.setIconSize(QSize(20, 20))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCheckable(toggle)
        if show_text:
            self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setStyleSheet("""
            QToolButton { border: 0; padding: 2px 6px; border-radius: 5px; }
            QToolButton:hover { background: rgba(125,125,125,34); }
            QToolButton:checked { background: rgba(40,160,146,58); }
            QToolButton:pressed { background: rgba(40,160,146,90); }
            QToolButton:focus { border: 1px solid palette(highlight); }
            QToolButton::menu-indicator { image: none; width: 0; }
        """)
        self.set_glyph(kind)
        self.caption(text)
        if slot:
            self.clicked.connect(lambda checked=False: slot())

    def caption(self, text):
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip(text)

    def set_glyph(self, kind):
        if kind == getattr(self, "_kind", None):
            return
        self._kind = kind
        self.setIcon(_icon(kind, self.palette().color(QPalette.ButtonText)))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange and hasattr(self, "_kind"):
            self.setIcon(_icon(self._kind, self.palette().color(QPalette.ButtonText)))
