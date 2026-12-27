"""Guias de tecido. Os eixos e as costuras acompanham as articulações."""

from math import hypot

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPen


TOPS = ('Sem guia', 'Regata', 'Camiseta', 'Manga longa', 'Jaqueta', 'Maiô', 'Vestido')
BOTTOMS = ('Sem guia', 'Shorts', 'Calça', 'Saia curta', 'Saia longa')


def _unit(v, fallback):
    length = hypot(v.x(), v.y())
    return v / length if length > .001 else fallback


def _right(v):
    return QPointF(v.y(), -v.x())


def _mix(a, b, t=.5):
    return a + (b - a) * t


def _path(start, *steps):
    path = QPainterPath(start)
    for step in steps:
        if isinstance(step, QPointF):
            path.lineTo(step)
        elif len(step) == 2:
            path.quadTo(*step)
        else:
            path.cubicTo(*step)
    return path


def _cloth(p, shape):
    shape.closeSubpath()
    p.fillPath(shape, QColor(35, 170, 136, 29))
    p.strokePath(shape, QPen(QColor('#098172'), 2.35, Qt.SolidLine,
                             Qt.RoundCap, Qt.RoundJoin))


def _seam(p, start, *steps, dashed=True):
    pen = QPen(QColor(9, 129, 114, 208), 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    if dashed:
        pen.setDashPattern([2.3, 3.1])
    p.strokePath(_path(start, *steps), pen)


def _axes(a, b, c, down):
    """As bordas acompanham o giro local, inclusive em membros dobrados."""
    first = _unit(b - a, down)
    last = _unit(c - b, first)
    joint = _unit(first + last, first)
    return _right(first), _right(joint), _right(last)


def _sleeve(p, shoulder, elbow, wrist, down, top):
    u, v, w = _axes(shoulder, elbow, wrist, down)
    short = top == 2
    coat = top == 4
    end = _mix(shoulder, elbow, .49) if short else _mix(elbow, wrist, .98)
    along = _unit(end - (shoulder if short else elbow), down)
    edge = (u * 26 if short else w * (19 if coat else 14))
    width = 30 if coat else 26
    sides = []
    for side in (-1, 1):
        start = shoulder + u * (width * side)
        tip = end + edge * side
        if short:
            sides.append(_path(start, tip))
        else:
            bend = elbow + v * ((24 if coat else 19) * side)
            sides.append(_path(start,
                               (_mix(shoulder, elbow) + u * (width * side), bend),
                               (_mix(elbow, wrist, .38) + w * ((26 if coat else 22) * side), tip)))
    sleeve = sides[0]
    sleeve.quadTo(end + along * 7, end + edge)
    sleeve.connectPath(sides[1].toReversed())
    sleeve.quadTo(shoulder - _unit(elbow - shoulder, down) * (2 * width), shoulder - u * width)
    _cloth(p, sleeve)
    rim = end - along * (14 if coat else 7)
    _seam(p, rim - edge, (rim + along * 7, rim + edge))
    if not short:
        _seam(p, elbow - v * 15, (elbow + along * 9, elbow + v * 7))


class _Pattern:
    def __init__(self, points):
        self.q = {k: QPointF(*xy) for k, xy in points.items()}
        q = self.q
        shoulders = q['r_shoulder'] - q['l_shoulder']
        hips = q['r_hip'] - q['l_hip']
        self.u = _unit(shoulders, QPointF(1, 0))
        self.h = _unit(hips, self.u)
        self.w = _unit(self.u + self.h, self.u)
        self.down = -_right(self.w)
        self.sx = max(.7, min(1.16, hypot(shoulders.x(), shoulders.y()) / 170))
        hx = max(.7, min(1.16, hypot(hips.x(), hips.y()) / 104))
        self.waist = self.w * (26 * (self.sx + hx) + 5)

    def _belt(self, p):
        center = self.q['waist']
        left = center - self.waist
        right = center + self.waist
        band = self.down * 13
        _seam(p, left + band, (center + band * 2, right + band), dashed=False)
        _seam(p, left + band * .68, (center + band * 1.68, right + band * .68))

    def skirt(self, p, long, dress=False):
        q = self.q
        waist = q['waist']
        tips = []
        sides = []
        for key, side in (('l_', -1), ('r_', 1)):
            hip, knee, ankle = (q[key + joint] for joint in ('hip', 'knee', 'ankle'))
            tip = _mix(knee, ankle, .85) if long else _mix(hip, knee, .97 if dress else .66)
            axis = self.h * side
            tip += axis * (90 if long else 70 if dress else 58)
            tips.append(tip)
            edge = _path(waist + self.waist * side)
            if long:
                # A saia passa pelo joelho antes da barra, mesmo na pose sentada.
                fold = knee + axis * 56
                edge.cubicTo(hip + axis * 40, _mix(hip, fold, .78) + axis * 10, fold)
                edge.quadTo(_mix(fold, tip) + axis * 6, tip)
            else:
                edge.cubicTo(hip + axis * 39, _mix(hip, tip) + axis * 22, tip)
            sides.append(edge)
        left, right = tips
        middle = _mix(left, right)
        fall = _unit(middle - waist, self.down)
        shape = sides[0]
        shape.quadTo(middle + fall * 32, right)
        shape.connectPath(sides[1].toReversed())
        shape.quadTo(waist + self.down * 12, waist - self.waist)
        _cloth(p, shape)
        if not dress:
            self._belt(p)
        _seam(p, left - fall * 8, (middle + fall * 24, right - fall * 8))
        for spread in ((-.52, .52) if dress else (-.63, -.21, .21, .63)):
            hem = middle + (right - left) * (.5 * spread) + fall * (16 * (1 - spread**2))
            crease = waist + self.waist * spread
            _seam(p, _mix(crease, hem, .27), (_mix(crease, hem, .8) - self.h * (spread * 11), hem))

    def trousers(self, p, long):
        q, down = self.q, self.down
        waist, crotch = q['waist'], q['pelvis'] + down * 40
        legs = []
        for key, sign in (('l_', -1), ('r_', 1)):
            hip, knee, ankle = (q[key + joint] for joint in ('hip', 'knee', 'ankle'))
            u, v, w = _axes(hip, knee, ankle, down)
            u, v, w = u * sign, v * sign, w * sign
            foot = ankle if long else _mix(hip, knee, .53)
            edge = w * 20 if long else u * 36
            along = _unit(foot - (knee if long else hip), down)
            outer = hip + self.h * (sign * 36)
            outside = _path(waist + self.waist * sign,
                            (_mix(waist, hip) + self.h * (sign * 22), outer))
            inside = _path(crotch)
            if long:
                for path, direction in ((outside, 1), (inside, -1)):
                    path.quadTo(_mix(hip, knee, .41) + u * (direction * 40), knee + v * (direction * 26))
                    path.quadTo(_mix(knee, ankle, .43) + w * (direction * 29), foot + edge * direction)
                _seam(p, knee + v * 24, (knee + along * 8, knee - v * 6))
            else:
                outside.quadTo(_mix(hip, foot) + u * 41, foot + edge)
                inside.lineTo(foot - edge)
            outside.quadTo(foot + along * 9, foot - edge)
            outside.connectPath(inside.toReversed())
            legs.append(outside)
            rim = foot - along * 9
            _seam(p, rim - edge, (rim + along * 9, rim + edge))
            _seam(p, waist + self.waist * (.57 * sign) + down * 17,
                  (outer - down * 21 - self.h * (sign * 15), outer - down * 6))
        shape = legs[0]
        shape.connectPath(legs[1].toReversed())
        shape.quadTo(waist + down * 12, waist - self.waist)
        _cloth(p, shape)
        self._belt(p)
        _seam(p, waist + down * 20, (_mix(waist, crotch) + self.h * 7, crotch))

    def shirt(self, p, top, bottom):
        q, down, u = self.q, self.down, self.u
        chest, waist, neck = q['chest'], q['waist'], q['neck']
        straps = top in (1, 5, 6)
        coat = top == 4
        width = (72 if straps else 83 if coat else 77) * self.sx
        belt = self.waist + self.w * (19 if coat else 0 if straps else 10)
        hem = waist + down * (49 if coat else 0 if top == 6 or bottom else 29)
        inner, edges = [], []
        for key, sign in (('l_', -1), ('r_', 1)):
            shoulder = q[key + 'shoulder']
            if not straps:
                _sleeve(p, shoulder, q[key + 'elbow'], q[key + 'wrist'], down, top)
            axis = u * sign
            start = _mix(neck, shoulder, .46 if straps else .3) - down * 12
            outer = _mix(neck, shoulder, .72 if straps else 1) - down * (13 if straps else 22)
            armpit = chest + axis * width
            inner.append(start)
            edge = _path(start, (_mix(start, outer) - down * 3, outer))
            if straps:
                edge.quadTo(_mix(outer, armpit) - axis * 10 + down * 19, armpit)
            else:
                edge.quadTo(_mix(outer, armpit) + axis * 16, armpit)
            edge.cubicTo(armpit + down * 32, waist + belt * sign - down * 41, waist + belt * sign)
            if top == 5:
                edge.quadTo(_mix(waist, q[key + 'hip']) + self.h * (sign * 19),
                            q[key + 'hip'] + self.h * (sign * 31))
            elif hem != waist:
                edge.lineTo(hem + (belt + self.w * 9) * sign)
            edges.append(edge)
        shirt = edges[0]
        end = edges[1].currentPosition()
        if top == 5:
            center = q['pelvis'] + down * 42
            shirt.quadTo(q['pelvis'] - self.h * 43, center - self.h * 12)
            shirt.quadTo(center + down * 5, center + self.h * 12)
            shirt.quadTo(q['pelvis'] + self.h * 43, end)
        else:
            start = shirt.currentPosition()
            shirt.quadTo(hem + down * 12, end)
            _seam(p, start - down * 7, (hem + down * 5, end - down * 7))
        shirt.connectPath(edges[1].toReversed())
        drop = neck + down * (104 if straps else 54)
        if coat:
            join = _mix(neck, chest, .83)
            shirt.lineTo(join)
            shirt.lineTo(inner[0])
            _seam(p, join, (chest, waist, hem + down * 6), dashed=False)
            for sign, corner in zip((-1, 1), inner):
                _seam(p, corner, corner + u * (sign * 21) + down * 28,
                      corner + u * (sign * 5) + down * 33,
                      corner + u * (sign * 18) + down * 40, join, dashed=False)
        elif top == 6:
            join = _mix(neck, chest, .55)
            shirt.lineTo(join)
            shirt.lineTo(inner[0])
            _seam(p, inner[0] - u * 7, join + down * 10, inner[1] + u * 7)
        else:
            shirt.quadTo(drop, inner[0])
            _seam(p, inner[0] - u * 5, (drop + down * 13, inner[1] + u * 5))
        _cloth(p, shirt)


def draw(p, points, top, bottom):
    """Desenha moldes independentes sem alterar o estado do QPainter."""
    if not top and not bottom:
        return
    pattern = _Pattern(points)
    if top == 6:
        pattern.skirt(p, False, dress=True)
    elif top != 5:
        if bottom in (1, 2):
            pattern.trousers(p, bottom == 2)
        elif bottom in (3, 4):
            pattern.skirt(p, bottom == 4)
    if top:
        pattern.shirt(p, top, bottom)
