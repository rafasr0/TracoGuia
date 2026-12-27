"""Referências locais para consulta e amostragem de cores."""

import os

from krita import Krita
from PyQt5.QtCore import QEvent, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QImageReader, QPainter, QPalette
from PyQt5.QtWidgets import (
    QComboBox, QFileDialog, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)


class _Preview(QWidget):
    sampled = pyqtSignal(QColor)

    def __init__(self, parent):
        super().__init__(parent)
        self.image = QImage()
        self.setMinimumSize(70, 76)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setBackgroundRole(QPalette.Base)
        self.setAutoFillBackground(True)
        self.setAccessibleName("Imagem de referência")

    def sizeHint(self):
        return QSize(190, 210)

    def set_image(self, image, path):
        self.image = image
        self.setCursor(Qt.ArrowCursor if image.isNull() else Qt.CrossCursor)
        self.setToolTip(os.path.basename(path))
        self.update()

    def image_rect(self):
        if self.image.isNull():
            return QRectF()
        bounds = QRectF(self.contentsRect())
        scale = min(bounds.width() / self.image.width(),
                    bounds.height() / self.image.height())
        target = QRectF(0, 0, self.image.width() * scale, self.image.height() * scale)
        target.moveCenter(bounds.center())
        return target

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.image.isNull():
            painter.setPen(self.palette().color(QPalette.Text))
            painter.drawText(self.rect(), Qt.AlignCenter, "Sem imagem")
        else:
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.drawImage(self.image_rect(), self.image, QRectF(self.image.rect()))
        painter.end()

    def _sample(self, point):
        # Ler o pixel original, sem misturar a interpolação da prévia nem as margens.
        target = self.image_rect()
        if not target.contains(point):
            return
        x = int((point.x() - target.left()) * self.image.width() / target.width())
        y = int((point.y() - target.top()) * self.image.height() / target.height())
        if self.image.valid(x, y):
            self.sampled.emit(self.image.pixelColor(x, y))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._sample(event.localPos())
            event.accept()
        else:
            super().mousePressEvent(event)

    def tabletEvent(self, event):
        if event.type() == QEvent.TabletPress and event.button() == Qt.LeftButton:
            self._sample(event.posF())
        event.accept()


class ReferenceTab(QWidget):
    picked = pyqtSignal(QColor)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.category = QComboBox()
        self.category.setAccessibleName("Tipo de referência")
        self.category.addItems(["Personagem", "Roupa", "Cores"])
        self.preview = _Preview(self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.open_button = QPushButton("Abrir imagem…")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)
        layout.addWidget(self.category)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.status)
        layout.addWidget(self.open_button)

        self._paths = [Krita.instance().readSetting("tracoguia", "ref%d" % i, "")
                       for i in range(self.category.count())]
        self.category.currentIndexChanged.connect(self._show_slot)
        self.preview.sampled.connect(self._picked)
        self.open_button.clicked.connect(self._open)
        self._show_slot(self.category.currentIndex())

    @staticmethod
    def _read(path):
        if not path or not os.path.isfile(path):
            return QImage()
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        return reader.read()

    def _show_slot(self, index):
        path = self._paths[index]
        image = self._read(path)
        self.preview.set_image(image, path)
        if not image.isNull():
            self.status.setText("Toque na imagem para escolher uma cor.")
        elif path:
            self.status.setText("Imagem indisponível. Abra o arquivo novamente.")
        else:
            self.status.setText("Escolha uma referência para esta categoria.")

    def _open(self):
        index = self.category.currentIndex()
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir referência", os.path.dirname(self._paths[index]),
            "Imagens (*.png *.jpg *.jpeg *.webp)",
        )
        if not path:
            return
        image = self._read(path)
        if image.isNull():
            self.status.setText("Não foi possível abrir a imagem.")
            return
        self._paths[index] = path
        Krita.instance().writeSetting("tracoguia", "ref%d" % index, path)
        self.preview.set_image(image, path)
        self.status.setText("Toque na imagem para escolher uma cor.")

    def _picked(self, color):
        self.status.setText("Cor selecionada  " + color.name().upper())
        self.picked.emit(color)
