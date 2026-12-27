"""Controles de prévia e escolha de poses por miniatura no editor."""
from PyQt5.QtCore import QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView, QFrame, QLabel, QListWidget, QSizePolicy, QStyle, QStyledItemDelegate,
)

from . import previews
from .i18n import tr


class Preview(QLabel):
    def __init__(self, name):
        super().__init__()
        self.setAccessibleName(name)
        self.setTextFormat(Qt.PlainText)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(150, 135)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setStyleSheet("background: #fcfbf7; color: #526776; border-radius: 5px;")
        self.setScaledContents(True)
        self.sample = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._draw)

    def display(self, models, index, angles, floor=True):
        self.sample = models, index, angles, floor
        self._draw()

    def empty(self, text):
        self.timer.stop()
        self.sample = None
        self.setText(text)

    def _draw(self):
        self.timer.stop()
        if self.sample is None:
            return
        models, index, angles, floor = self.sample
        size = self.size() * min(2., 1600. / max(1, self.width(), self.height()))
        try:
            image = previews.render(models, index, angles, size, floor)
            self.setPixmap(QPixmap.fromImage(image))
        except (ValueError, ArithmeticError):
            self.empty(tr("Prévia indisponível"))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.sample is not None:
            self.timer.start(70)


class _Tile(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, painter, option, index):
        selected = bool(option.state & QStyle.State_Selected)
        over = bool(option.state & QStyle.State_MouseOver)
        focused = bool(option.state & QStyle.State_HasFocus)
        palette = option.palette
        teal = QColor("#096e68")
        panel = QRectF(option.rect).adjusted(3, 3, -3, -3)
        name = str(index.data())
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setPen(QPen(QColor("#3fb9ae") if selected or over else palette.mid().color(),
                                2 if selected and focused else 1))
            painter.setBrush(teal if selected else palette.button().color())
            painter.drawRoundedRect(panel, 5, 5)
            font = option.font
            font.setBold(selected)
            painter.setFont(font)
            fm = painter.fontMetrics()
            photo = panel.adjusted(3, 3, -3, -fm.height()-9)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(previews.PAPER))
            painter.drawRoundedRect(photo, 3, 3)
            icon = index.data(Qt.DecorationRole)
            if icon and not icon.isNull():
                pixmap = icon.pixmap(previews.THUMB_SIZE)
                size = pixmap.size().scaled(photo.size().toSize(), Qt.KeepAspectRatio)
                target = QRectF(0, 0, size.width(), size.height())
                target.moveCenter(photo.center())
                painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            elif not index.data(Qt.UserRole):
                self.parent().request(index.row())
            if selected:
                x, y = photo.right()-19, photo.top()+3
                painter.setBrush(teal)
                painter.drawEllipse(QRectF(x, y, 16, 16))
                tick = QPainterPath()
                tick.moveTo(x+4, y+8)
                tick.lineTo(x+7, y+11)
                tick.lineTo(x+12, y+5)
                painter.setPen(QPen(Qt.white, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                painter.drawPath(tick)
            painter.setPen(QColor(Qt.white) if selected else palette.buttonText().color())
            text = QRectF(panel.x()+4, photo.bottom()+2, panel.width()-8, fm.height()+4)
            painter.drawText(text, Qt.AlignCenter, fm.elidedText(name, Qt.ElideRight, int(text.width())))
        finally:
            painter.restore()


class PoseStrip(QListWidget):
    """Pinte sob demanda. A biblioteca pode ter centenas de poses de versões antigas."""
    def __init__(self, icon_for_row):
        super().__init__()
        self.icon_for_row = icon_for_row
        self.pending = {}
        self.loaded = {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._next)
        self.setAccessibleName(tr("Galeria de poses"))
        self.setFrameShape(QFrame.NoFrame)
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setResizeMode(QListWidget.Adjust)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.setSelectionRectVisible(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerItem)
        self.setMouseTracking(True)
        self.setItemDelegate(_Tile(self))
        self.setStyleSheet("QListWidget { background: transparent; border: none; }")
        self.setIconSize(QSize(90, 74))
        self.setGridSize(QSize(112, 116))
        self.setMinimumHeight(100)

    def request(self, row):
        self.pending[row] = None
        if not self.timer.isActive():
            self.timer.start(1)

    def _next(self):
        while self.pending:
            row = next(iter(self.pending))
            self.pending.pop(row)
            item = self.item(row)
            if item and self.visualItemRect(item).intersects(self.viewport().rect()):
                self.ensure_icon(row)
                break
        if self.pending:
            self.timer.start(1)

    def ensure_icon(self, row):
        item = self.item(row)
        if item is None or item.data(Qt.UserRole) or not item.icon().isNull():
            return
        image = self.icon_for_row(row)
        if image is not None and not image.isNull():
            item.setIcon(QIcon(QPixmap.fromImage(image)))
            self.loaded[row] = None
            self._trim()
        else:
            item.setData(Qt.UserRole, True)
            item.setToolTip(item.text() + " · " + tr("Prévia indisponível"))

    def _trim(self):
        # Guarde os itens visíveis e alguns vizinhos. Uma rolagem pela
        # biblioteca inteira não precisa manter todos os PNGs descomprimidos.
        if len(self.loaded) <= 24:
            return
        visible = self.viewport().rect()
        for row in tuple(self.loaded):
            item = self.item(row)
            if row != self.currentRow() and not self.visualItemRect(item).intersects(visible):
                item.setData(Qt.DecorationRole, None)
                self.loaded.pop(row)
                if len(self.loaded) <= 24:
                    break

    def populate(self, records, current):
        self.timer.stop()
        self.pending.clear()
        self.loaded.clear()
        self.blockSignals(True)
        try:
            self.clear()
            self.addItems([entry["name"] for _, entry in records])
            for i, (_, entry) in enumerate(records):
                self.item(i).setToolTip(entry["name"])
            self.setCurrentRow(current)
        finally:
            self.blockSignals(False)
        self._grid()
        if self.currentItem():
            self.scrollToItem(self.currentItem())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._grid()
        self._trim()

    def _grid(self):
        # Decidir a rolagem antes de medir a área útil. Usar a largura da
        # viewport aqui fazia a última miniatura oscilar entre duas linhas.
        width = self.width()
        columns = max(1, min(8, width // 108))
        if self.count() <= 6 and width >= 500:
            columns = 6
        rows = (self.count() + columns - 1) // columns
        visible = min(max(1, rows), max(1, self.height() // 103))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn if rows > visible else Qt.ScrollBarAlwaysOff)
        height = max(95, min(148, (self.viewport().height()-1) // visible))
        grid = QSize(max(1, (self.viewport().width()-2) // columns), height)
        if grid != self.gridSize():
            self.setGridSize(grid)
            self.doItemsLayout()
            if self.currentItem():
                self.scrollToItem(self.currentItem())
