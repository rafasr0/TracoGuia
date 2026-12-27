"""Manequim de construção em coordenadas locais, com fundo transparente."""

from math import cos, radians, sin

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPen


WIDTH, HEIGHT = 460, 500
_UPPER, _FOREARM = 120, 102
_LEFT = 42  # margem na prancheta de construção antes de enquadrar a figura


def _point(x, y, length, angle):
    """Zero aponta para baixo. O ângulo cresce na direção do braço direito da tela."""
    a = radians(angle)
    return x + length * sin(a), y + length * cos(a)


def _shoulder(angle):
    # O ombro acompanha o braço sem deslocar a base do pescoço.
    lift = (1 - cos(radians(angle))) / 2
    return 271 - 17 * lift, 214 - 48 * lift


def elbow(angle, mirror=False):
    x, y = _point(*_shoulder(angle), _UPPER, angle)
    x -= _LEFT
    return (WIDTH - x if mirror else x), y


def _pen(color, width, dash=None):
    pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    if dash:
        pen.setDashPattern(dash)
    return pen


def _path(start, *segments):
    path = QPainterPath(QPointF(*start))
    for segment in segments:
        if len(segment) == 2:
            path.lineTo(*segment)
        elif len(segment) == 4:
            path.quadTo(*segment)
        else:
            path.cubicTo(*segment)
    return path


def _oval(p, pen, x, y, rx, ry):
    path = QPainterPath()
    path.addEllipse(QPointF(x, y), rx, ry)
    p.strokePath(path, pen)


def _arm(p, pens, x, y, angle, bend):
    line, axis, faint = pens
    for direction, length, w, tip in (
        (angle, _UPPER, 20, 14),
        (bend, _FOREARM, 14, 9),
    ):
        p.save()
        p.translate(x, y)
        p.rotate(-direction)
        p.strokePath(_path((0, 0), (0, length)), axis)
        for side in (-1, 1):
            edge = _path((side * w, 0),
                         (side * (w + 4), 39, side * tip, length))
            p.strokePath(edge, line)
        _oval(p, faint, 0, 36, w + 1, 5)
        _oval(p, line, 0, 0, w, w)
        p.restore()
        x, y = _point(x, y, length, direction)

    p.save()
    p.translate(x, y)
    p.rotate(-bend)
    _oval(p, line, 0, 0, 9, 4)
    hand = _path((-9, 0), (-14, 19, -6, 42), (6, 39), (13, 19, 9, 0))
    p.strokePath(hand, line)
    p.strokePath(_path((-10, 17), (0, 21, 10, 16)), faint)
    p.restore()


def _torso(p, pens, x, y):
    line, axis, faint = pens
    ribs = _path((119, 245), (115, 188, 228, 175, 256, 223),
                 (291, 295, 247, 341, 196, 341), (153, 338, 121, 294, 119, 245))
    p.strokePath(ribs, faint)
    p.strokePath(_path((107, 225), (188, 200, x, y)), axis)
    p.strokePath(_path((189, 190), (205, 267, 194, 323),
                       (188, 359, 202, 402)), axis)
    p.strokePath(_path((123, 266), (185, 296, 269, 253)), axis)
    p.strokePath(_path((134, 311), (195, 334, 260, 298)), axis)
    p.strokePath(_path((130, 395), (193, 368, 266, 388)), axis)
    p.strokePath(_path((130, 395), (197, 414, 266, 388)), line)
    p.strokePath(_path((122, 238), (130, 291, 150, 328, 130, 395)), line)
    p.strokePath(_path((x - 7, y + 17), (285, 272, 238, 327, 266, 388)), line)
    p.strokePath(_path((172, 153), (176, 188, 159, 197), (128, 206)), line)
    p.strokePath(_path((92, 212), (101, 201, 128, 206), (161, 211, 190, 199),
                       (213, 190, x - 12, y + 1)), line)
    p.strokePath(_path((204, 131), (203, y - 14, x - 28, y - 18),
                       (x + 2, y - 24, x + 13, y - 15)), line)


def _strap(p, x, y):
    # As duas bordas partem do ombro móvel e se abrem em direção ao tórax.
    u, v = x - 28, y - 20
    inner = _path((u - 9, v), (u - 21, v - 2, 243, 247, 199, 259))
    outer = _path((u + 12, v), (u + 2, v + 19, 257, 248))
    band = QPainterPath(inner)
    band.quadTo(231, 262, 257, 248)
    band.connectPath(outer.toReversed())
    band.quadTo(u + 1, v - 4, u - 9, v)
    p.fillPath(band, QColor(35, 170, 136, 36))
    edge = _pen("#098172", 2.4)
    fold = _pen("#098172", 1.6, [2, 3])
    p.strokePath(inner, edge)
    p.strokePath(outer, edge)
    p.strokePath(_path((u - 9, v), (u + 1, v - 4, u + 12, v)), fold)
    p.strokePath(_path((u - 10, v + 15), (u, v + 10, u + 10, v + 15)), fold)


def paint(painter, angle, strap, mirror=False):
    """Desenha somente as guias, preservando a transformação e o estilo do chamador."""
    p = painter
    line = _pen("#6088ac", 1.8)
    axis = _pen("#7d9fb9", 1.25, [4.5, 4])
    faint = _pen("#acc5d6", 1.15)
    pens = line, axis, faint
    x, y = _shoulder(angle)
    bend = 18 + 2 * angle if angle < 90 else 198 + .94 * (angle - 90)
    p.save()
    try:
        if mirror:
            p.translate(WIDTH, 0)
            p.scale(-1, 1)
        p.translate(-_LEFT, 0)
        p.translate(174, 113)
        p.rotate(-9)
        p.translate(-174, -113)
        face = _path((119, 110), (115, 72, 137, 46, 174, 46),
                     (221, 46, 243, 87, 226, 126), (217, 147, 171, 176),
                     (161, 181, 153, 176), (127, 150), (119, 134, 119, 110))
        _oval(p, faint, 174, 102, 56, 56)
        p.strokePath(face, line)
        p.strokePath(_path((172, 40), (135, 63, 133, 139, 159, 183)), axis)
        p.strokePath(_path((107, 109), (159, 131, 237, 105)), axis)
        p.strokePath(_path((202, 116), (221, 98, 221, 134, 204, 138)), line)

        # Recorte em vez de preencher a cabeça de branco sobre o desenho.
        outside = QPainterPath(face)
        outside.addRect(-100, -100, WIDTH + 300, HEIGHT + 300)
        p.setClipPath(outside, Qt.IntersectClip)
        p.translate(174, 113)
        p.rotate(9)
        p.translate(-174, -113)
        _arm(p, pens, 107, 225, -16.5, 14)
        _arm(p, pens, x, y, angle, bend)
        _torso(p, pens, x, y)
        if strap:
            _strap(p, x, y)
    finally:
        p.restore()
