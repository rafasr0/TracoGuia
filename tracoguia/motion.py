"""Prévia de movimento. A guia, as miniaturas e a pose em repouso usam render3d."""
from functools import lru_cache
from math import hypot

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPainterPath, QPen, QPolygonF

from . import body3d, clothes3d


@lru_cache(maxsize=4)
def _pieces(items, shape, measures, top, bottom):
    # As quatro vistas dividem a mesma geometria local. Nos membros pequenos,
    # oito amostras por seção preservam os extremos dos eixos.
    points = dict(items)
    body = body3d.build(points, None, shape, measures)
    outfit = clothes3d.build(points, top, bottom, shape, measures)
    result = []
    for parts, fabric in ((body, False), (outfit, True)):
        for part in parts:
            name, rows = part["name"], part["rings"]
            if name not in ("head", "torso"):
                rows = [row[::2] for row in rows]
            # A cintura, o cotovelo e o joelho precisam dobrar. Um único
            # contorno convexo preencheria o espaço entre dois segmentos.
            if name == "torso":
                groups = (rows[:6], rows[5:])
            elif name.endswith(("sleeve", "leg")) and len(rows) > 5:
                bend = len(rows) - 4
                groups = (rows[:bend+1], rows[bend:])
            elif name == "shirt" and len(rows) > 6:
                groups = (rows[:6], rows[5:])
            else:
                groups = (rows,)
            result.extend((name, group, fabric) for group in groups)
    return result


def _hull(vertices):
    """Fecho convexo no plano da vista, sem rasterizar os triângulos internos."""
    def side(points):
        edge = []
        for p in points:
            while len(edge) > 1:
                a, b = edge[-2], edge[-1]
                if (b[0]-a[0])*(p[1]-a[1]) > (b[1]-a[1])*(p[0]-a[0]):
                    break
                edge.pop()
            edge.append(p)
        return edge

    ordered = sorted(vertices)
    return side(ordered)[:-1] + side(reversed(ordered))[:-1]


def _shade(rows, edge, fabric):
    # Luz do alto à esquerda, perpendicular ao eixo projetado do volume.
    a, b = rows[0], rows[-1]
    i = len(a) // 2
    dx = b[0][0]+b[i][0]-a[0][0]-a[i][0]
    dy = b[0][1]+b[i][1]-a[0][1]-a[i][1]
    length = hypot(dx, dy)
    nx, ny = (dy/length, -dx/length) if length > 2 else (0., 1.)
    if nx*.48 + ny*.6 < 0:
        nx, ny = -nx, -ny
    span = [p[0]*nx+p[1]*ny for p in edge]
    left, right = min(span), max(span)
    brush = QLinearGradient(left*nx, left*ny, right*nx, right*ny)
    colors = (("#c8e3e2", "#d0e6e1", "#b8d7d6", "#91bac1", "#85b0b8") if fabric else
              ("#e7eef3", "#f7f3fb", "#d8dfea", "#bccbdb", "#abbdd0"))
    for pos, color in zip((0., .24, .49, .78, 1.), colors):
        ink = QColor(color)
        if fabric:
            ink.setAlpha(125)
        brush.setColorAt(pos, ink)
    return brush


def _axes(name, rows):
    lines = QPainterPath()
    if name in ("head", "torso"):
        row = rows[4 if name == "head" else 3 if len(rows) == 6 else 2]
        for a, b in zip(row, row[1:]+row[:1]):
            if a[2]+b[2] >= row[0][2]+row[8][2]:
                lines.moveTo(a[0], a[1])
                lines.lineTo(b[0], b[1])
        for i in ((4,) if name == "head" else (4, 12)):
            for a, b in zip(rows, rows[1:]):
                if a[i][2]+b[i][2] >= a[i-8][2]+b[i-8][2]:
                    lines.moveTo(a[i][0], a[i][1])
                    lines.lineTo(b[i][0], b[i][1])
    return lines


def draw(painter, models, cameras):
    shapes = []
    for model, camera in zip(models, cameras):
        items = tuple((key, tuple(xyz)) for key, xyz in model["points"].items())
        shape = tuple(model.get(k, 0) for k in ("base", "fat", "muscle"))
        measures = tuple(sorted(model.get("proportions", {}).items()))
        for name, rings, fabric in _pieces(items, shape, measures, model["top"], model["bottom"]):
            rows = [list(map(camera.project, ring)) for ring in rings]
            vertices = [p for row in rows for p in row]
            depth = max(p[2] for p in vertices) + (9 if fabric else 0)
            edge = _hull(vertices)
            polygon = QPolygonF([QPointF(x, y) for x, y, _ in edge])
            shapes.append((depth, fabric, polygon, _shade(rows, edge, fabric), _axes(name, rows)))
    pens = [QPen(QColor(color), 2.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            for color in ("#4f759b", "#087868")]
    axis = QPen(QColor("#7998b5"), 1.5)
    painter.save()
    try:
        for _, fabric, poly, brush, lines in sorted(shapes, key=lambda item: item[0]):
            painter.setPen(pens[fabric])
            painter.setBrush(brush)
            painter.drawPolygon(poly)
            if not lines.isEmpty():
                painter.strokePath(lines, axis)
    finally:
        painter.restore()
