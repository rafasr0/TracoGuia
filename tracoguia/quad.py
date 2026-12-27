"""Quatro vistas da mesma cena. Zoom e deslocamento são locais ao editor."""
from math import sqrt

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap

from . import floor3d, scene3d
from .i18n import tr


class QuadViews:
    def __init__(self):
        self.labels = (tr("Câmera"), tr("Frente"), tr("Perfil"), tr("Topo"))
        self.angles = (None, (0, 0), (90, 0), (0, 90))
        self.offset = [QPointF() for _ in self.labels]
        self.zoom = [1.] * 4
        self.views = [None] * 4
        self.keys = [None] * 4
        self.fixed = [None] * 4
        self.frames = [None] * 4
        self.pending = set()

    @staticmethod
    def rect(board, pane):
        w, h = (board.width() - 6) / 2, (board.height() - 6) / 2
        return QRectF((pane % 2) * (w + 6), (pane // 2) * (h + 6), w, h)

    def at(self, board, point):
        return next((i for i in range(4) if self.rect(board, i).contains(point)), None)

    def view(self, board, pane):
        angles = self.angles[pane] or (board.yaw, board.pitch)
        frame = None if pane else board.frame
        camera = self.fixed[pane]
        models = board.members()
        key = (models, angles, frame, camera)
        if self.keys[pane] != key:
            self.views[pane] = scene3d.View(models, *angles, frame=frame, camera=camera,
                                             orthographic=bool(pane))
            self.keys[pane] = key
        return self.views[pane]

    def freeze(self, board):
        # Mantenha o quadro também ao soltar o mouse. Uma mão estendida
        # modifica a silhueta, mas não deve deslocar a imagem toda.
        self.fixed = [self.view(board, i).camera for i in range(4)]

    def unfreeze(self):
        # Desfazer pode trocar uma pose deitada por uma em pé. Recalcular
        # a projeção sem descartar o zoom e o deslocamento feitos pelo usuário.
        self.fixed = [None] * 4

    def transform(self, board, pane):
        rect = self.rect(board, pane)
        left, top, right, bottom = self.view(board, pane).camera.bounds
        width = rect.width() - max(30, .09 * rect.width())
        height = rect.height() - max(36, .09 * rect.height())
        k = min(width / max(1, right-left), height / max(1, bottom-top)) * self.zoom[pane]
        center = rect.center() + self.offset[pane]
        return k, center.x() - k * (left+right)/2, center.y() + 4 - k * (top+bottom)/2

    def magnify(self, board, pane, at, steps):
        old = self.zoom[pane]
        self.zoom[pane] = max(.5, min(6., old * 1.16 ** max(-10., min(10., steps))))
        relative = at - self.rect(board, pane).center() - QPointF(0, 4)
        self.offset[pane] = relative + (self.offset[pane] - relative) * (self.zoom[pane] / old)

    def reset(self, pane):
        self.fixed[pane] = None
        self.zoom[pane] = 1.
        self.offset[pane] = QPointF()

    def fit(self):
        for pane in range(4):
            self.reset(pane)

    def paint(self, painter, board, pane, rect, transform):
        """Guarde as vistas inalteradas. Durante um arraste só a figura ativa
        muda. Ao soltar, recalcule a oclusão de toda a cena."""
        view = self.view(board, pane)
        navigating = pane == board.pane and (board.rotating is not None or board.panning is not None)
        quick = board.figure_moving() or navigating or pane in self.pending
        self.frames[pane] = paint_cached(painter, board, view, rect, transform, quick, self.frames[pane])

    def caption(self, painter, rect, pane, selected):
        painter.save()
        try:
            font = painter.font()
            font.setBold(selected)
            painter.setFont(font)
            fg = QColor("#14655e" if selected else "#465f70")
            if selected:
                painter.setPen(QPen(QColor("#299887"), 2.))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 6, 6)
            text = self.labels[pane]
            metrics = painter.fontMetrics()
            label = QRectF(rect.left()+5, rect.top()+4, metrics.horizontalAdvance(text)+12, metrics.height()+4)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(252, 251, 247, 212))
            painter.drawRoundedRect(label, 4, 4)
            painter.setPen(fg)
            painter.drawText(label, Qt.AlignCenter, text)
        finally:
            painter.restore()


def paint_cached(painter, board, view, rect, transform, quick, previous):
    """Reutilize o fundo e as figuras paradas entre movimentos do mouse."""
    models = board.members()
    separate = len(models) > 1 and board.figure_moving()
    others = tuple(i for i in range(len(models)) if not separate or i != board.index)
    dpr = board.devicePixelRatioF()
    if quick:
        # Limite compartilhado pelas quatro prévias em monitores 4K. As
        # alças e legendas são sempre desenhadas na resolução da tela.
        dpr = min(dpr, sqrt(1920 * 1080 / (board.width() * board.height())))
    key = (view.camera, tuple(models[i] for i in others), others, board.wire,
           board.show_floor, rect, transform, dpr, quick)
    k, x, y = transform
    if previous is not None and previous[0] == key:
        image = previous[1]
    else:
        image = QPixmap((rect.size() * dpr).toSize())
        image.fill(Qt.transparent)
        p = QPainter(image)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            # Use a transformação explícita inclusive abaixo de 1:1. O Qt 5
            # pode ignorar um devicePixelRatio fracionário menor que 1.
            p.scale(image.width()/rect.width(), image.height()/rect.height())
            p.translate(x-rect.x(), y-rect.y())
            p.scale(k, k)
            view.paint(p, models, True, board.wire, board.show_floor, indices=others, moving=quick)
        finally:
            p.end()
    painter.save()
    try:
        if separate:
            painter.setOpacity(.72)
        if dpr < board.devicePixelRatioF():
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(rect, image, QRectF(image.rect()))
        if separate:
            painter.setOpacity(1.)
            painter.translate(x, y)
            painter.scale(k, k)
            if board.show_floor:
                active = view.views[board.index].transform
                shades = floor3d.shadows(board.points, view.floor, active)
                floor3d.draw_common(painter, view.camera, view.floor, shades, shadows_only=True)
            view.paint(painter, models, True, board.wire, False, indices=(board.index,), moving=True)
    finally:
        painter.restore()
    return key, image
